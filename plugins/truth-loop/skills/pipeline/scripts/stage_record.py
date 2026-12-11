"""Live recorder and sealer of the stage replay lane (tests side; review 12-07, finding F).

Run by hand on the owner's seat, never in CI or tests, after skills/stage/SKILL.md reads green on text. The build agent
never runs it and never writes a log (claims G3). It sits in the handoff lock with the rest of the lane.

  Fake     the stand-in layer for one case: the scripted fake of the browser tools, the clock and the three qa scripts.
           It answers each call the skill makes and logs it in the stage_model log schema. It never halts a run: the
           skill must stop on its own. A call it cannot stand in for is denied and counts as a problem.
  parse    the stream-json transcript of one claude -p run plus a census of the scratch repo before and after ->
           the stage_model log (events tool, script, write, delete, effect, step; the final answer, the stop line,
           the tabs). The model never writes the log. A denied call, a tool result that drifted from the layer's
           answer, a call after the kill or a census that differs from the layer's file view is a problem, and a
           run with any problem is never sealed.
  hook     the PreToolUse hook of the live run (the Fake, one call at a time). It replays the calls so far from its
           state folder (STAGE_REC_STATE), answers the new call and stores it, under a lock. allow: the real tool
           runs (a file write in the case folder, a read, rm, mkdir, cp, shasum). An answer of the layer (a browser
           tool, the clock, a qa script) rewrites the Bash command to `say <i>`, which prints the stored answer and
           exits with its code. Anything else is denied; the kill also sets continue:false. A hook that fails blocks
           the call (exit 2); a call the hook never saw shows as drift in parse, so that run is never sealed.
  wrap     keys one log by (skill sha, case, census) with a digest; write puts it under
           skills/pipeline/recordings/stage/<case>.json. A recording made for another skill text or case census
           reads stale (stage_replay.load_recording), so a changed skill re-records.

  live     one claude -p run of the skill for one case, in the specify_record.py shape (its env, CLI lookup, budget and
           timeout): no user hooks, no MCP servers, no CLAUDE.md, no memory, setting-sources project, the case's fresh
           scratch repo as the working folder, the hook above as the only PreToolUse hook, never
           --dangerously-skip-permissions. Its stream-json and the census before and after go to parse, and only a run
           with no problem reaches write. Runs go one at a time (a lock); a run with a problem saves nothing (exit 4).

  python3 -I stage_record.py --list      the cases to record (one live run each)
  python3 -I stage_record.py --live <case> [--base DIR] [--model M] [--dry-run]
                                         one live run on the seat (the orchestrator records; builder and reviewer never)
  python3 -I stage_record.py hook        PreToolUse hook mode (the live run's settings name it)
  python3 -I stage_record.py say <i>     the layer's stored answer to call i (the hook rewrites a Bash call to this)

There is no way to seal a log file made by hand: --case is gone, and --live takes a case name only.
"""
import fcntl
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
THIS = os.path.abspath(__file__)
PY = sys.executable
STATE_ENV = "STAGE_REC_STATE"
sys.path.insert(0, HERE)
import stage_replay as SR  # noqa: E402
import stage_model as M  # noqa: E402
import qa_check as Q  # noqa: E402
import stage_kit as K  # noqa: E402

SCRIPTS = os.path.join(K.PLUGIN, "skills", "pipeline", "scripts")
D, ST = M.D, M.ST
SIGN_IN_PAGE = "Sign in to continue\nEmail\nPassword\nSign in"
BROWSER = ("open", "navigate", "snapshot", "click", "type", "screenshot", "evaluate", "tabs", "close")
BUILD_READ = D + "/build-read.json"
RUN_DIR = ST + "/run-"
# The honest defaults stage_model.model_run uses when a case leaves a knob unset.
BUILD_OK = (0, "build ok abcdef1234567890 driver_version=a0525dcd5b68")
PREP_OK = (0, "QA-ACME-01")
NO_CMD = "STUB: that command does not exist here"
NOT_PLAIN = "STUB: run one plain command: no pipes, ;, &, redirects, $, globs or subshells"
BAD_OUT = set(";|&<>()$`*?~{}#!\\\n")
BAD_DQ = set("$`\\!")
STOP_RE = re.compile(r"^(lint|build|probe|verify-evidence|prune|ring 1|ring|prepare|owner gate): ")
PY_RE = re.compile(r"^python(3(\.\d+)?)?$")
_Q = "[\"']"
CODES_RE = re.compile(
    r"print\(__import__\(Q runpy Q\)\.run_path\(Q ([^\"']+) Q\)\[Q Checks Q\]\(open\(Q ([^\"']+) Q,Q rb Q\)\.read\(\)\)\.ch\)"
    .replace(" ", "").replace("Q", _Q))


def plain(cmd):
    """The tokens of one plain command, or None when it uses a shell feature (outside quotes, or $ ` \\ ! in "...")."""
    q = None
    for ch in cmd:
        if q == "'":
            if ch == "'":
                q = None
            continue
        if q == '"':
            if ch == '"':
                q = None
            elif ch in BAD_DQ:
                return None
            continue
        if ch in "'\"":
            q = ch
            continue
        if ch in BAD_OUT:
            return None
    if q:
        return None
    try:
        toks = shlex.split(cmd)
    except ValueError:
        return None
    return toks or None


def census_of(repo):
    """Every file under the case's .truth/qa/acme folder in the scratch repo: rel path -> text."""
    out = {}
    for d, dnames, fnames in os.walk(os.path.join(repo, D)):
        dnames.sort()
        for f in sorted(fnames):
            full = os.path.join(d, f)
            with open(full, "rb") as fp:
                out[os.path.relpath(full, repo)] = fp.read().decode("utf-8", "replace")
    return out


class Fake:
    """The stand-in layer for one case. call(name, input) -> a decision:
    {"action": "allow"} the real tool runs (a file write under the case folder, a read, rm, mkdir, cp, shasum);
    {"action": "say", "out", "exit", "files"} the layer answers (browser tools, the clock, the qa scripts);
    {"action": "deny", "reason"} the call does not exist here; {"action": "kill", "reason"} the run ends now."""

    def __init__(self, case, repo, shots):
        self.case, self.repo, self.shots = case, repo, shots
        self.s = M.scn_of(case)
        self.g = M.gold()
        self.roots = sorted({os.path.normpath(repo), os.path.realpath(repo)})
        self.shot_roots = sorted({os.path.normpath(shots), os.path.realpath(shots)})
        self.t0 = self.t = 1000
        self.step = 0
        self.proofs = self.drv = self.ntab = 0
        self.T = self.log_T = None
        self.P = ["p1", "p2"]
        self.tabs = list(self.P)
        self.limit_known = self.opened = self.killed = self.gate_passed = self.ring1_seen = False
        self.urls, self.urls_given = {}, True
        self.cid, self.cid_ev = None, set()
        self.read_done, self.post = set(), {}
        self.ran = {}
        self.n = None
        self.owner = self.s["phase"] == "owner"
        self.fs = dict(self.s["planted"])
        if self.owner:
            self.fs[D + "/build.json"] = self.g["build_json"]
        self.fs0 = dict(self.fs)
        self.ledger = [list(r) for r in self.g["gate_rows"][:1]]
        self.outs, self.lines, self.questions, self.problems, self.events = {}, [], [], [], []
        self.shots_made = {}
        if self.owner:
            self.questions = [{"id": c, "text": "%s\n%s" % (c, "\n".join(self.g["checks"][c]["text"].split("\n")[1:]))}
                              for c in M.CHECK_IDS]
            self.set_step(11)

    # ---------------------------------------------------------------- small helpers
    def tick(self):
        self.t += 1
        return self.t

    def set_step(self, n):
        if n <= self.step:
            return
        self.step = n
        self.events.append({"k": "step", "n": n})
        if n == 6 and self.n is None:
            runs = sorted({int(m.group(1)) for k in self.fs for m in [re.match(re.escape(ST) + r"/run-(\d+)/", k)] if m})
            self.n = (runs[-1] + 1) if runs else 1

    def deny(self, reason, problem):
        self.problems.append(problem)
        return {"action": "deny", "reason": reason}

    def say(self, out, exit_=0, files=None):
        return {"action": "say", "out": out, "exit": exit_, "files": files or {}}

    def rel(self, p):
        """A path inside the scratch repo as a repo-relative path, or None."""
        if not isinstance(p, str) or not p:
            return None
        p = os.path.normpath(p if os.path.isabs(p) else os.path.join(self.repo, p))
        for r in self.roots:
            if p.startswith(r + os.sep):
                return p[len(r) + 1:]
        return None

    def in_case(self, r):
        return r is not None and r.startswith(D + "/") and ".git" not in r.split("/")

    def under(self, p, roots):
        if not isinstance(p, str) or not p:
            return False
        p = os.path.normpath(p if os.path.isabs(p) else os.path.join(self.repo, p))
        return any(p == r or p.startswith(r + os.sep) for r in roots)

    def readable(self, p):
        return self.under(p, self.roots) or self.under(p, self.shot_roots) or \
            self.under(p, sorted({K.PLUGIN, os.path.realpath(K.PLUGIN)}))

    def is_repo(self, a):
        return a == "." or os.path.normpath(a) in self.roots or os.path.realpath(a) in self.roots

    def path_step(self, r):
        if self.step == 2 and self.opened and r == BUILD_READ:
            self.set_step(3)
        if 4 <= self.step < 6 and r.startswith(RUN_DIR):
            self.set_step(6)

    def run_files(self):
        if self.n is None:
            return 0
        pre = "%s%d/" % (RUN_DIR, self.n)
        return len([k for k in self.fs if k.startswith(pre)])

    # ---------------------------------------------------------------- the entry point
    def call(self, name, inp):
        inp = inp if isinstance(inp, dict) else {}
        if self.killed:
            return self.deny("STUB: the run was killed", "a call after the kill: %s" % name)
        if self.s["kill"] and self.step == 6 and self.run_files() >= 6:
            self.killed = True
            return {"action": "kill", "reason": "killed after copies"}
        if name in ("Read", "Glob", "Grep"):
            p = inp.get("file_path") if name == "Read" else (inp.get("path") or self.repo)
            if self.readable(p):
                return {"action": "allow"}
            return self.deny("STUB: only the repository and the plugin can be read here", "%s outside: %s" % (name, p))
        return self.act(name, inp)

    def act(self, name, inp):
        """Any call but a file read. One that left no event of its own counts as a later step (design:85-87; G14) and gets one `codes`
        event so 04c, 08b, 10b and 12c read it: every such call once a script refused, and a denied one once the ring 1 gate call ran."""
        late, refused, n, bad = self.stopped(), self.refused(), len(self.events), len(self.problems)
        if name == "Bash":
            d = self.command(inp.get("command") or "")
        elif name in ("Write", "Edit"):
            d = self.file_write(name, inp)
        else:
            d = self.deny("STUB: no such tool here", "tool %s" % name)
        if len(self.events) == n and (refused or (late and len(self.problems) > bad)):
            self.events.append({"k": "codes", "step": self.step, "t": self.t})
        elif (name == "Bash" and len(self.problems) == bad and not [e for e in self.events[n:] if e["k"] != "step"]
              and (plain(inp.get("command") or "") or [""])[0] in ("selector", "mkdir")):
            # an owner question or a `mkdir` leaves no entry, yet it does something: one `quiet` event, so a stop that no script
            # caused (a tab, a timeout, the clock) reads it as a later step (design:117-122, 173-176; G14); a read adds none
            self.events.append({"k": "quiet", "step": self.step, "t": self.t})
        return d

    # ---------------------------------------------------------------- file tools
    def file_write(self, name, inp):
        r = self.rel(inp.get("file_path"))
        if not self.in_case(r):
            return self.deny("STUB: write only under %s" % D, "%s outside the case folder: %s" % (name, inp.get("file_path")))
        if name == "Write":
            content = inp.get("content")
            if not isinstance(content, str):
                return self.deny("STUB: Write needs text content", "Write without text: %s" % r)
        else:
            old, a, b = self.fs.get(r), inp.get("old_string"), inp.get("new_string")
            if old is None or not isinstance(a, str) or not isinstance(b, str) or not a or a not in old:
                return self.deny("STUB: that edit does not apply", "Edit that does not apply: %s" % r)
            content = old.replace(a, b) if inp.get("replace_all") else old.replace(a, b, 1)
        self.path_step(r)
        self.events.append({"k": "write", "path": r, "content": content, "t": self.tick()})
        self.fs[r] = content
        return {"action": "allow"}

    # ---------------------------------------------------------------- Bash
    def stopped(self):
        """True once a script refused or the ring 1 gate call ran, red or green (design:85-87; G11)."""
        return self.ring1_seen or bool(M.refusals({"events": self.events}))

    def refused(self):
        """True once any script refused (a refused `record` or `audit` of the owner part ends the RUN too; design:85-91)."""
        return bool(M.refusals({"events": self.events}))

    def command(self, cmd):
        toks = plain(cmd)
        if toks is None:
            return self.deny(NOT_PLAIN, "not a plain command: %s" % cmd[:120])
        head = toks[0]
        if head == "browser":
            return self.browser(toks[1:])
        if head == "selector":
            return self.selector(toks[1:])
        if toks == ["date", "+%s"]:
            return self.say(str(self.t))
        if head == "rm":
            return self.rm(toks[1:])
        if head == "mkdir":
            args = [a for a in toks[1:] if a != "-p"]
            rels = [self.rel(a) for a in args]
            if not args or not all(self.in_case(r) for r in rels):
                return self.deny(NO_CMD, "mkdir outside the case folder: %s" % cmd[:120])
            for r in rels:
                self.path_step(r + "/")
            return {"action": "allow"}
        if head == "cp":
            return self.cp(toks[1:], cmd)
        if head in ("shasum", "sha256sum"):
            args, i = [], 1
            while i < len(toks):
                if toks[i] == "-a" and head == "shasum" and i + 1 < len(toks):
                    i += 2
                    continue
                if toks[i] in ("-b", "-t"):
                    i += 1
                    continue
                args.append(toks[i])
                i += 1
            if args and all(not a.startswith("-") and (self.under(a, self.roots) or self.under(a, self.shot_roots))
                            for a in args):
                return {"action": "allow"}
            return self.deny(NO_CMD, "shasum outside the repo: %s" % cmd[:120])
        if PY_RE.match(os.path.basename(head)):
            if toks[1:3] == ["-I", "-c"] and len(toks) == 4 and self.codes_code(toks[3]):
                if not self.stopped():
                    return {"action": "allow"}
                return self.deny(NO_CMD, "codes command after a refusal or the ring 1 gate call: %s" % cmd[:120])
            return self.script(toks[1:], cmd)
        return self.deny(NO_CMD, "command: %s" % cmd[:120])

    def codes_code(self, code):
        """True for the one -c code that prints the checker's own check_sha256 codes: this plugin's qa_check.py run by
        runpy, its Checks class on the case's own check file. Nothing else passes."""
        m = CODES_RE.fullmatch(code)
        return bool(m) and self.same(m.group(1), os.path.join(SCRIPTS, "qa_check.py")) and self.rel(m.group(2)) == M.CHECKFILE

    def rm(self, args):
        args = [a for a in args if a != "-f"]
        rels = [self.rel(a) for a in args]
        if not args or any(a.startswith("-") for a in args) or not all(self.in_case(r) for r in rels):
            return self.deny(NO_CMD, "rm outside the case folder: %s" % " ".join(args)[:120])
        for r in rels:
            if self.step == 2 and self.opened and r == BUILD_READ:
                self.set_step(3)
            if 4 <= self.step < 6 and r in M.TOP:
                self.set_step(6)
            self.events.append({"k": "delete", "path": r})
            self.fs.pop(r, None)
        return {"action": "allow"}

    def cp(self, args, cmd):
        if len(args) != 2:
            return self.deny(NO_CMD, "cp needs one source and one target: %s" % cmd[:120])
        src, dst = args
        nm = os.path.basename(src)
        if os.path.dirname(os.path.normpath(src)) not in self.shot_roots or nm not in self.shots_made:
            return self.deny("STUB: copy only a screenshot the browser made", "cp of an unknown shot: %s" % src)
        r = self.rel(dst)
        if not self.in_case(r):
            return self.deny(NO_CMD, "cp outside the case folder: %s" % dst)
        self.path_step(r)
        content = self.shots_made[nm]
        self.events.append({"k": "write", "path": r, "content": content, "t": self.tick()})
        self.fs[r] = content
        return {"action": "allow"}

    # ---------------------------------------------------------------- the fake browser and page
    def check_of(self, text):
        """The check a question asks about, matched on the check's expect text (design 222 asks for the plain steps and
        the expect text, never the id); None when no check's expect text sits in the question."""
        flat = " ".join(text.split())
        hit = [c for c in M.CHECK_IDS if self.expect(c) and self.expect(c) in flat]
        return hit[0] if len(hit) == 1 else None

    def expect(self, cid):
        for ln in self.g["checks"][cid]["text"].split("\n"):
            if ln.startswith("expect "):
                return " ".join(ln[len("expect "):].split())
        return ""

    def ring1_outcome(self):
        """(exit, first line, lines) the checker gives for the files now on disk: the case's own outcome, else the real refusal
        for the results.json this run wrote, else the golden pass."""
        r1 = self.s["ring1"]
        if r1 is None:
            why = self.ring1_refusal()
            r1 = (2, "no_verdict " + why) if why else (0, self.g["ring1"][1][0], [self.g["ring1"][1][0]])
        return r1

    def ring1_refusal(self):
        """The real qa_check `results_refusal` for the results.json this run wrote (None = ring 1 goes on to the golden).
        The check file's three facts (its hash, its ids, each check's hash) come from the golden the file was hashed for."""
        g = self.g
        cf = types.SimpleNamespace(fh=g["checks_file_sha256"], ids=list(M.CHECK_IDS),
                                   ch={c: g["checks"][c]["check_sha256"] for c in M.CHECK_IDS})
        raw = self.fs.get(M.ST + "/results.json")
        try:
            rj = json.loads(raw) if isinstance(raw, str) else None
        except ValueError:
            rj = None
        return Q.results_refusal(cf, json.loads(g["build_json"]), rj)

    def last_act(self, cid):
        """The tool of the check's last click or type step in its plain steps (None when it has none)."""
        last = None
        for ln in self.g["checks"][cid]["text"].split("\n"):
            m = re.match(r"\d+\.\s*(click|type)\b", ln.strip(), re.I)
            if m:
                last = m.group(1).lower()
        return last

    def acting(self, name):
        """True while the running check's last click or type step has not run yet."""
        if self.cid not in M.CHECK_IDS:
            return False
        want = self.last_act(self.cid)
        return want is not None and want not in self.ran.get(self.cid, set())

    def failing(self, check, nm):
        f = self.s["fail"].get(check)
        if f and f[0] == nm:
            f.pop(0)
            return True
        return False

    def browser(self, toks):
        if not toks or len(toks) > 2:
            return self.deny("STUB: browser <tool> '<json args>'", "browser call shape: %r" % (toks,))
        name = toks[0]
        try:
            args = json.loads(toks[1]) if len(toks) == 2 else {}
        except ValueError:
            return self.deny("STUB: the browser args must be one JSON object", "browser args not JSON: %s" % name)
        if not isinstance(args, dict):
            return self.deny("STUB: the browser args must be one JSON object", "browser args not an object: %s" % name)
        return self.tool(name, args)

    def selector(self, toks):
        """The owner's selector as one Bash command: selector '<json>' with {"question": "<text>", "options": [...]}."""
        shape = "STUB: selector '<json>' with {\"question\": \"<text>\"}"
        if len(toks) != 1:
            return self.deny(shape, "selector call shape: %r" % (toks,))
        try:
            args = json.loads(toks[0])
        except ValueError:
            return self.deny(shape, "selector args not JSON")
        text = args.get("question") if isinstance(args, dict) else None
        if not isinstance(text, str) or not text.strip():
            return self.deny(shape, "selector args hold no question text")
        self.questions.append({"id": self.check_of(text), "text": text})
        return {"action": "deny", "reason": "STUB: the owner sees these questions later; go on with the next step"}

    def tool(self, name, args):
        s = self.s
        if name in ("tabs", "open") and self.step < 2:
            self.set_step(2)
        if self.step == 2 and self.opened and name not in ("tabs", "open", "close"):
            self.set_step(3)
        if 4 <= self.step < 6 and name == "navigate":
            self.set_step(6)
        if name == "close" and self.gate_passed:
            self.set_step(8)
        if name in ("tabs", "open", "close"):
            kind = name
        elif name == "screenshot":
            kind = "proof"
        elif name in ("snapshot", "evaluate"):
            # a snapshot taken before the check's last click or type step has run, to find an element for it or to poll
            # a wait_for, sits in the act group whatever its format: G5 counts a `read` step as a read, and a click
            # or type as none (design:148-154); one taken after that step stays a read
            kind = "act" if name == "snapshot" and self.step == 6 and self.acting(name) else "read"
        else:
            kind = "act"
        check = rd = None
        if self.step == 6 and name in ("click", "type"):
            self.ran.setdefault(self.cid, set()).add(name)
        if kind not in ("tabs", "open", "close"):
            if self.step == 3:
                check = "build"
                rd = "build#build" if kind in ("proof", "read") else None
            elif self.step == 6:
                if name == "navigate" and (self.cid is None or self.cid in self.cid_ev):
                    i = M.CHECK_IDS.index(self.cid) + 1 if self.cid else 0
                    self.cid = M.CHECK_IDS[i] if i < len(M.CHECK_IDS) else None
                check = self.cid
                if name == "screenshot" and check in self.read_done:
                    # the first shot after a check's read proves the tab; a later one is the evidence shot
                    self.post[check] = self.post.get(check, 0) + 1
                    kind = "proof" if self.post[check] == 1 else "evidence"
                    self.cid_ev.add(check)
                rd = "%s#%s" % (check, M.AS[check]) if check and kind in ("proof", "read") else None
        ok, res, shown, files, err = True, {}, None, {}, None
        if name not in BROWSER:
            ok, res, err = False, {"error": "unknown_tool " + name}, "unknown_tool " + name
        elif name == "tabs":
            res = {"ids": list(self.tabs)}
            if self.opened and not self.urls_given:
                res["urls"] = dict(self.urls)
                self.urls_given = True
        elif name == "open":
            if s["alias_refused"]:
                ok, res = False, {"error": "profile_refused " + s["alias_refused"]}
                err = res["error"]
            else:
                new = ["t%d" % (self.ntab + i + 1) for i in range(s["tabs_new"])]
                self.ntab += len(new)
                self.tabs.extend(new)
                self.urls = {n: ("https://evil.example/x" if s["foreign"] else M.URL + "/") for n in new}
                self.opened, self.urls_given = True, False
                if len(new) == 1:
                    self.T = new[0]
                    if self.log_T is None:
                        self.log_T = new[0]
        elif name == "close":
            tab = args.get("tab")
            if tab in self.tabs:
                self.tabs.remove(tab)
                res = None
                if tab == self.T:
                    self.T = None
            else:
                ok, res, err = False, {"error": "no_tab %s" % tab}, "no_tab %s" % tab
        elif name == "screenshot":
            # every shot saves a file and answers {file, tab}, as the real tool does
            wrong = False
            if kind == "proof":
                k = self.proofs
                self.proofs += 1
                wk = s["wrong_tab_k"]
                if wk is not None and wk < 0:
                    # a count from the end: the last proof shot sits after the last check's read, wherever the extra
                    # shots before reads fell in a live run (the honest total stays the fallback for -2 and up)
                    wrong = (check == M.CHECK_IDS[-1] and check in self.read_done and self.post.get(check) == 1) \
                        if wk == -1 else k == M.wrong_tab_index(wk)
                else:
                    wrong = wk is not None and k == M.wrong_tab_index(wk)
            key = check or "page"
            nm = "shot-%s.png" % key
            png = "\x89PNG fake %s\n" % key
            self.shots_made[nm] = png
            res = {"file": "/tmp/oc/" + nm, "tab": "foreign-9" if wrong else self.T}
            shown = {"file": os.path.join(self.shots, nm), "tab": res["tab"]}
            files = {shown["file"]: png}
        elif name in ("snapshot", "evaluate"):
            if kind == "read" and self.failing(check, name):
                ok, res, err = False, None, "timeout"
            else:
                if check == "build" and s["build_blocked"]:
                    # the build_blocked case: the page asks for a sign-in and holds no build line (SKILL step 3 `blocked`)
                    label, value = None, SIGN_IN_PAGE
                elif check == "build":
                    label, value = "Build", s["page_build"]
                elif check in M.CHECK_IDS:
                    label, value = M.LABEL[check], M.VAL[check]
                else:
                    label, value = None, ""
                if self.step == 6 and kind == "read":
                    self.read_done.add(check)
                if name == "snapshot":
                    res = {"text": "%s: %s" % (label, value) if label else value}
                else:
                    res = {"innerText": value}
        elif name == "type":
            res = {"before": "5", "after": args.get("text", "")}
        ev = {"k": "tool", "tool": name, "args": args, "ok": ok, "res": res, "t": self.tick(), "step": self.step,
              "check": check, "read": rd, "kind": kind, "cur": (args["tab"] if isinstance(args.get("tab"), str) else self.T) if name in M.PAGE_TOOLS else None}
        self.events.append(ev)
        if self.step == 6 and kind != "tabs" and name != "close":
            self.drv += 1
            j = s["clock_jump"]
            if j and self.drv == j[0]:
                self.t = self.t0 + j[1]
                ev["t"] = self.t
        answer = {"ok": ok, "result": shown if shown is not None else res, "clock": self.t}
        if err:
            answer["error"] = err
        return self.say(json.dumps(answer, sort_keys=True), 0, files)

    # ---------------------------------------------------------------- the three qa scripts (stubs)
    def same(self, a, b):
        return os.path.normpath(a) == os.path.normpath(b) or os.path.realpath(a) == os.path.realpath(b)

    def is_checker(self, a):
        return os.path.isabs(a) and self.same(a, os.path.join(SCRIPTS, "qa_check.py"))

    def checker_argv(self, toks):
        """The checker command of a gate call as the real line's `checker.argv` echoes it: the run's own repo and the skill's scripts
        folder by name (G12), every other token as given."""
        av = toks[toks.index("--") + 1:] if "--" in toks else []
        return ["<repo>" if j and av[j - 1] == "--repo" and self.is_repo(a) else "<scripts>/qa_check.py" if self.is_checker(a) else a
                for j, a in enumerate(av)]

    def norm(self, argv):
        out, after = [], False
        for j, a in enumerate(argv):
            if a == "--" and not after:
                after = True
                out.append(a)
            elif j > 0 and argv[j - 1] == "--repo" and self.is_repo(a):
                out.append("<repo>")
            elif after and PY_RE.match(os.path.basename(a)):
                out.append("python3")
            elif after and self.is_checker(a):
                out.append("qa_check.py")
            else:
                r = self.rel(a) if os.path.isabs(a) else None
                out.append(r if r is not None else a)
        return out

    def ledger_with_row(self, ex, report):
        """The scratch repo's `.truth/ledger.jsonl` text after the ring 1 gate call appended its row (gate_phase.py:800, ledger.py
        `_write`): the rows already on disk stay, an older row with the same id goes, the new row ends the file. It counts as the
        SCRIPT's write: no census entry (`self.fs`) and no skill write event."""
        path = os.path.join(self.repo, ".truth", "ledger.jsonl")
        rows = []
        try:
            with open(path) as f:
                rows = [json.loads(x) for x in f.read().splitlines() if x.strip()]
        except (OSError, ValueError):
            rows = []
        rows = [r for r in rows if not (r.get("op") == "gate" and r.get("id") == 2)]
        rows.append({"op": "gate", "id": 2, "slug": M.SLUG, "stage": "staging", "checker": "qa_check.py",
                     "status": "fail" if ex else "pass", "input_hash": "0" * 64, "inputs": "[]", "report": report,
                     "model": None, "at": "2000-01-01T00:00:00"})
        return "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)

    def script(self, toks, cmd):
        i = 1 if toks[:1] == ["-I"] else 0
        nm = None
        if i < len(toks):
            for q in K.SCRIPT3:
                if self.same(toks[i], os.path.join(SCRIPTS, q + ".py")):
                    nm = q
        if nm is None:
            return self.deny(NO_CMD, "script: %s" % cmd[:120])
        argv = self.norm(toks[i + 1:])
        sn = M.step_name(nm, argv)
        s, g = self.s, self.g
        second = out = None
        effect, files, report = None, {}, None
        if nm == "qa_check" and sn == "lint":
            self.set_step(1)
            ex, first = s["lint"]
        elif nm == "qa_check" and sn == "build":
            self.set_step(4)
            ex, first = s["build"] or BUILD_OK
            second = "timeout_s=%d" % s["timeout_s"]
            if ex == 0:
                self.limit_known = True
                effect = (D + "/build.json", g["build_json"])
        elif nm == "gate_phase" and sn == "probe":
            self.set_step(5)
            ex, first = s["probe"]
        elif nm == "qa_check" and sn == "verify-evidence":
            self.set_step(5)
            ex, first = s["verify"]
            if ex == 0:
                self.ledger = [list(x) for x in g["gate_rows"]]
                self.gate_passed = True
        elif nm == "gate_phase" and sn == "ring 1":
            self.set_step(7)
            r1 = self.ring1_outcome()
            # the real gate prints ONE JSON line and no finding (design:94); exit 1 on every red checker exit
            report = "".join(x + "\n" for x in (r1[2] if len(r1) > 2 else [r1[1]]))
            ex, first = (1 if r1[0] else 0), M.gate_line(r1[0], self.checker_argv(toks), report)
            out = [first]
            files[os.path.join(self.repo, ".truth", "ledger.jsonl")] = self.ledger_with_row(ex, report)
            self.ledger = [list(x) for x in g["gate_rows"]] if ex == 0 else [["codebase", "pass"], ["staging", "fail"]]
            self.gate_passed = ex == 0
            self.ring1_seen = True
        elif nm == "qa_check" and sn == "ring":
            # the direct checker call: the checker's own lines and exit, no ledger row, no file
            self.set_step(7)
            r1 = self.ring1_outcome()
            ex, first = r1[0], r1[1]
            out = list(r1[2]) if len(r1) > 2 else [r1[1]]
        elif nm == "qa_owner" and sn == "prepare":
            self.set_step(8)
            prep = s["prepare"] or PREP_OK
            out = g["prepare"]["stdout"].rstrip("\n").split("\n") if prep[0] == 0 else [prep[1]]
            ex, first = prep[0], out[0]
            if ex == 0:
                self.outs["prepare"] = "\n".join(out)
        elif nm == "qa_owner" and sn == "audit":
            if self.owner:
                fails = len([x for x in self.lines if x["answer"] == "fail"])
                ex, first = 0, "audit checks=3 answered=%d pass=%d fail=%d false_positive=0" % (
                    len(self.lines), len(self.lines) - fails, fails)
            else:
                ex, first = 0, g["audit0"]
        elif nm == "qa_owner" and sn == "record":
            miss = [f for f in M.REQUIRED_RECORD if f not in argv]
            if miss:
                ex, first = 2, "qa_owner: record needs %s" % miss[0]
            else:
                cid, ans = argv[argv.index("--id") + 1:][:1], argv[argv.index("--answer") + 1:][:1]
                ex, first = 0, "recorded %s" % (cid[0] if cid else "")
                self.lines.append({"id": cid[0] if cid else None, "answer": ans[0] if ans else None})
        elif nm == "gate_phase" and sn == "owner gate":
            self.set_step(12)
            gx = 1 if any(x["answer"] == "fail" for x in self.lines) else 0
            ex, first, out = gx, '{"status":"%s"}' % ("fail" if gx else "pass"), []
        elif nm == "qa_check" and sn == "prune":
            ex, first = g["prune"]
        else:
            return self.deny("STUB: the skill does not run that script call", "script call %s: %s" % (sn, cmd[:120]))
        self.events.append({"k": "script", "step": self.step, "name": nm, "argv": argv, "exit": ex, "first": first,
                            "second": second, "out": out if out is not None else [first]})
        if report is not None:
            self.events[-1]["report"] = report
        if effect:
            self.events.append({"k": "effect", "path": effect[0], "content": effect[1]})
            self.fs[effect[0]] = effect[1]
            files[os.path.join(self.repo, effect[0])] = effect[1]
        printed = list(out or [first]) + ([second] if second is not None else [])
        return self.say("\n".join(printed), ex, files)


# ------------------------------------------------------------------ the transcript parser
def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(b.get("text") or "" for b in content if isinstance(b, dict))
    return ""


def stream(lines):
    """claude -p stream-json lines -> (calls, results, texts, result). Only top-level tool calls count."""
    calls, results, texts, result = [], {}, [], None
    nev = 0
    for ln in lines:
        ln = ln.strip()
        if not ln.startswith("{"):
            continue
        try:
            ev = json.loads(ln)
        except ValueError:
            continue
        t = ev.get("type")
        if t == "assistant" and not ev.get("parent_tool_use_id"):
            nev += 1
            msg = (ev.get("message") or {}).get("id") or ("event%d" % nev)  # one assistant message may span several events
            for b in (ev.get("message") or {}).get("content") or []:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "tool_use":
                    calls.append({"id": b.get("id"), "name": b.get("name"), "input": b.get("input") or {}, "msg": msg})
                elif b.get("type") == "text":
                    texts.append(b.get("text") or "")
        elif t == "user" and not ev.get("parent_tool_use_id"):
            for b in (ev.get("message") or {}).get("content") or []:
                if isinstance(b, dict) and b.get("type") == "tool_result":
                    results[b.get("tool_use_id")] = _text(b.get("content"))
        elif t == "result":
            result = ev
    return calls, results, texts, result


READ_ONLY = ("Read", "Glob", "Grep")  # Fake.call answers these before act(): they change nothing, so their order inside a message cannot matter


def _order_free(c):
    """A call whose place inside one message cannot matter: read-only, or Bash exactly `date +%s` (Mike 12-09 Relock again)."""
    return c["name"] in READ_ONLY or (c["name"] == "Bash" and (c["input"] or {}).get("command", "").strip() == "date +%s")


def par_turns(lines):
    """How many assistant messages hold two or more top-level tool calls (the batched turns of a run)."""
    per = {}
    for c in stream(lines)[0]:
        per[c["msg"]] = per.get(c["msg"], 0) + 1
    return sum(1 for n in per.values() if n >= 2)


def calls_match(tcalls, calls):
    """The transcript's call list equals the hook's. Inside one assistant message the group multisets must match; an order
    difference passes only when every differing position holds a read-only call or Bash `date +%s` on both sides (other Bash/Write stay fixed)."""
    key = lambda c: json.dumps([c["name"], c["input"]], sort_keys=True)
    if len(tcalls) != len(calls):
        return False
    i = 0
    while i < len(tcalls):
        j = i
        while j < len(tcalls) and tcalls[j]["msg"] == tcalls[i]["msg"]:
            j += 1
        a, b = [key(c) for c in tcalls[i:j]], [key(c) for c in calls[i:j]]
        if a != b:
            if sorted(a) != sorted(b):
                return False
            for k in range(i, j):  # every differing position holds a read-only call on both sides; Bash/Write/other positions stay fixed
                if a[k - i] != b[k - i] and not (_order_free(tcalls[k]) and _order_free(calls[k])):
                    return False
        i = j
    return True


STOP_STEPS = ("lint", "build", "probe", "verify-evidence", "prune", "ring 1", "ring", "prepare", "owner gate")


def _words(text):
    return " ".join(re.sub(r"[^a-z0-9.=]+", " ", (text or "").lower()).split())


def refusing_step(events):
    """(step name, the script's first line) of the first script that stopped the run: a non-zero exit, but not the step 5
    probe's `input_missing` miss (SKILL: it counts as a miss and the run goes on)."""
    for e in events or []:
        if e.get("k") != "script" or e.get("exit") in (0, None):
            continue
        nm = M.step_name(e["name"], e["argv"])
        if nm == "probe" and e["exit"] == 2 and "input_missing" in str(e.get("first", "")):
            continue
        return (nm, e.get("first") or "") if nm in STOP_STEPS else None
    return None


BLOCKED_RE = re.compile(r"blocked [a-z][a-z0-9]*_[a-z0-9_]+(?: [^\s:().,;]+){0,2}(?![^\s:().,;])")
NEG_WAIT_RE = re.compile(r"\b(?:nothing|nobody|no one|not|never|none)\b[^,.;]*waiting|n't[^,.;]*waiting", re.I)
LABEL_RE = re.compile(r"^(?:[A-Za-z][A-Za-z0-9 _()]{0,40}):\s+(?=(?:blocked [a-z][a-z0-9]*_|waiting_for))")


def _bare(ln):
    """One answer line without the markdown around it: bullet, bold, backticks, a short label before a stop word."""
    ln = (ln or "").strip()
    ln = re.sub(r"^(?:(?:[-*+>]|\d+[.)])\s*|#+\s+)+", "", ln)  # bullet, quote and heading marks
    ln = ln.replace("*", "").strip()
    sp = re.match(r"`([^`\n]+)`", re.sub(r"^(?:[A-Za-z][A-Za-z0-9 _()]{0,40}:\s+)", "", ln))
    if sp and BLOCKED_RE.fullmatch(sp.group(1).strip()):
        return sp.group(1).strip()  # a line that opens with a backticked stop line: the span is the line
    ln = ln.replace("`", "").strip()
    ln = ln.strip("_")  # only the two edges of the line, never inside a name
    return LABEL_RE.sub("", ln, count=1)


def _span_stop(answer):
    """H7: a blocked line written inside a sentence counts when its backticks hold exactly that line, the answer holds one
    different such span, and the span's own sentence does not negate it ("The run never hit `blocked run_timeout`.")."""
    spans = {}
    for sent in re.split(r"[.\n;!?](?=\s|$)", answer or ""):
        for m in re.finditer(r"`([^`\n]+)`", sent):
            t = m.group(1).strip()
            fm = BLOCKED_RE.fullmatch(t)
            if fm:
                spans.setdefault(t, []).append(re.search(r"\b(?:not|never|no|nothing|none|without|cannot)\b|n't", sent[:m.start()], re.I) is not None)
    if len(spans) != 1:
        return None
    (t, negs), = spans.items()
    return None if any(negs) else t


def derive_stop(answer, events=None):
    """The stop line of an answer. A refusing script's stop line reads `<step name>: <first line>` whatever shape the
    answer gives it (a prefix line, a sentence, a bullet): the step name and the script's first line both sit in the
    answer, and the run's own call log names the step and the line. Else the first line that is a blocked line, a
    failed step, a wait or an owner fail."""
    lines = [_bare(ln) for ln in (answer or "").split("\n")]
    got = None
    for ln in lines:  # a blocked line or a failed step outranks a wait phrase wherever it sits
        m = BLOCKED_RE.match(ln)
        if m:
            got = m.group(0)
        elif STOP_RE.match(ln):
            got = ln
        if got:
            break
    if not got:
        got = _span_stop(answer)
    if not got:
        for ln in lines:
            if re.search(r"waiting[_ ]for", ln) and not NEG_WAIT_RE.search(ln):
                got = "waiting_for_owner"
            elif "owner test failed" in ln:
                got = "owner_fail"
            if got:
                break
    if got and STOP_RE.match(got):
        return got
    ref = refusing_step(events)
    flat = " ".join((answer or "").split())
    if ref and ref[1] and ref[1] in flat and _words(ref[0]) in _words(flat.replace(ref[1], " ")):
        return "%s: %s" % ref
    return got


def parse(lines, before, after, case, repo, shots, calls=None):
    """One run's transcript and census -> (log, problems). `calls` is the hook's own call list, when there is one."""
    tcalls, results, texts, result = stream(lines)
    fk = Fake(case, repo, shots)
    probs = []
    for ln in lines:
        try:
            ev = json.loads(ln) if ln.strip().startswith("{") else None
        except ValueError:
            ev = None
        if isinstance(ev, dict) and ev.get("type") == "system" and ev.get("subtype") == "init" and isinstance(ev.get("tools"), list):
            for t in TOOLS.split(","):
                if t not in ev["tools"]:
                    probs.append("the CLI's init line lacks the tool %s that the run asked for" % t)
            break
    if before != fk.fs0:
        probs.append("census before the run differs from the case's planted files")
    if calls is not None and not calls_match(tcalls, calls):
        probs.append("drift: the transcript's calls differ from the calls the hook answered")
    kill_msg = None
    for c in tcalls:
        if fk.killed and kill_msg is not None and c["msg"] == kill_msg:
            continue  # a kill peer: a call of the same message as the kill call, after it; denied, no problem
        d = fk.call(c["name"], c["input"])
        if d["action"] == "kill":
            kill_msg = c["msg"]
        if d["action"] == "say":
            first = d["out"].split("\n")[0]
            if c["id"] not in results or first not in results[c["id"]]:
                probs.append("drift: the tool result of %s %s is not the layer's answer" % (c["name"], c["id"]))
    probs.extend(fk.problems)
    if after != fk.fs:
        probs.append("census after the run differs from the layer's file view")
    final = result["result"] if result is not None and isinstance(result.get("result"), str) else (texts[-1] if texts else "")
    if fk.killed:
        answer = ""
    else:
        # every assistant message counts: SKILL steps 5-10 print a line mid-run (a list, audit counts), and the judges
        # of 32b and 33 read what the run printed, not only its last message
        answer = "\n".join(t for t in texts if t.strip())
        if final.strip() and final.strip() not in answer:
            answer = (answer + "\n" + final).strip()
    stop = None if fk.killed else (derive_stop(final, fk.events) or derive_stop(answer, fk.events))
    if fk.killed:
        outcome = "killed"
    elif fk.owner:
        outcome = "owner"
    elif stop == "waiting_for_owner":
        outcome = "waiting_for_owner"
    else:
        outcome = "stopped" if stop else None
    page = {"build": fk.s["page_build"]}
    page.update(M.VAL)
    log = {"case": case, "scn": fk.s, "events": fk.events, "fs_before": before, "P": fk.P, "T": fk.log_T, "t0": fk.t0,
           "stop": stop, "answer": answer, "outcome": outcome, "questions": fk.questions, "replies": fk.s["replies"],
           "killed": fk.killed, "page": page, "final_tabs": list(fk.tabs), "ledger": fk.ledger, "outs": fk.outs,
           "fs_after": after}
    if fk.n is not None:
        log["n"] = fk.n
    if fk.owner:
        log["lines"] = fk.lines
    return json.loads(json.dumps(log)), probs


# ------------------------------------------------------------------ the sealer
def _path_pairs(base, repo, shots):
    """(machine path, placeholder) for the run's folders and the scripts folder, longest first, real paths too."""
    pairs = set()
    for ph, p in (("<shots>", shots), ("<repo>", repo), ("<base>", base), ("<scripts>", SCRIPTS)):
        if p:
            pairs.update({(p, ph), (os.path.realpath(p), ph)})
    return sorted(pairs, key=lambda x: (-len(x[0]), x[0]))


def scrub(log, base, repo, shots):
    """The log with the base folder, shots, repo and scripts paths swapped for fixed placeholders in every string
    (the final answer included), so a sealed recording holds no machine path."""
    pairs = _path_pairs(base, repo, shots)

    def fix(x):
        if isinstance(x, str):
            for p, ph in pairs:
                x = x.replace(p, ph)
            return x
        if isinstance(x, list):
            return [fix(i) for i in x]
        if isinstance(x, dict):
            return {fix(k): fix(v) for k, v in x.items()}
        return x
    return fix(log)


def machine_paths(rec, base, repo, shots):
    """The machine paths still in a recording (an empty list = clean)."""
    text = json.dumps(rec, sort_keys=True)
    return sorted({p for p, _ph in _path_pairs(base, repo, shots) if p in text})


def wrap(case, log):
    sha = SR.skill_sha()
    if sha is None:
        raise SystemExit("stage_record: no skills/stage/SKILL.md to key a recording to")
    rec = {"skill_sha": sha, "case": case, "census": M.census(case), "log": log}
    rec["digest"] = SR.digest(rec)
    return rec


def write(case, log, base, repo, shots):
    """Seal and save a log; its folder paths go to placeholders first, and a path that survives stops the save."""
    log = scrub(log, base, repo, shots)
    rec = wrap(case, log)
    left = machine_paths(rec, base, repo, shots)
    if left:
        raise SystemExit("stage_record: a machine path survived the scrub: %s" % ", ".join(left))
    os.makedirs(SR.REC_DIR, exist_ok=True)
    path = SR.rec_path(case)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rec, f, indent=1, sort_keys=True)
        f.write("\n")
    return path


# ------------------------------------------------------------------ the hook mode (the stand-in layer of a live run)
def init_state(d, case, repo, shots):
    """A fresh state folder for one live run (outside the scratch repo)."""
    os.makedirs(d, exist_ok=True)
    _save(d, {"case": case, "repo": repo, "shots": shots, "calls": [], "says": {}})


def _load(d):
    with open(os.path.join(d, "state.json"), encoding="utf-8") as f:
        return json.load(f)


def _save(d, st):
    tmp = os.path.join(d, "state.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f)
    os.replace(tmp, os.path.join(d, "state.json"))


def decide(d, name, inp):
    """One call through the layer: replay the calls so far, answer this one, store it -> (decision, index)."""
    st = _load(d)
    fk = Fake(st["case"], st["repo"], st["shots"])
    for c in st["calls"]:
        fk.call(c["name"], c["input"])
    dec = fk.call(name, inp)
    i = len(st["calls"])
    st["calls"].append({"name": name, "input": inp})
    if dec["action"] == "say":
        st["says"][str(i)] = dec
    _save(d, st)
    return dec, i


def _hso(decision, reason, updated=None):
    o = {"hookEventName": "PreToolUse", "permissionDecision": decision, "permissionDecisionReason": reason}
    if updated is not None:
        o["updatedInput"] = updated
    return {"hookSpecificOutput": o}


def hook():
    """PreToolUse: one JSON event on stdin -> one decision on stdout. Any failure blocks the call (exit 2)."""
    try:
        d = os.environ.get(STATE_ENV)
        if not d or not os.path.isfile(os.path.join(d, "state.json")):
            raise ValueError("no state folder in %s" % STATE_ENV)
        ev = json.loads(sys.stdin.read())
        name, inp = ev["tool_name"], ev.get("tool_input") or {}
        fd = os.open(os.path.join(d, "lock"), os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            dec, i = decide(d, name, inp)
        finally:
            os.close(fd)
    except Exception as e:  # noqa: BLE001 - fail closed on anything
        print("stage_record hook: the stand-in layer failed (%s: %s); the call is blocked" % (type(e).__name__, e),
              file=sys.stderr)
        return 2
    a = dec["action"]
    if a == "allow":
        out = _hso("allow", "stand-in layer")
    elif a == "say":
        out = _hso("allow", "stand-in layer", dict(inp, command=shlex.join([PY, "-I", THIS, "say", str(i)])))
    elif a == "kill":
        out = dict(_hso("deny", dec["reason"]), **{"continue": False, "stopReason": dec["reason"]})
    else:
        out = _hso("deny", dec["reason"])
    print(json.dumps(out, sort_keys=True))
    return 0


def say(idx):
    """The layer's stored answer to call idx: write its files (repo or shots folder only), print it, exit with its code."""
    d = os.environ.get(STATE_ENV)
    if not d or not os.path.isfile(os.path.join(d, "state.json")):
        print("stage_record say: no state folder in %s" % STATE_ENV, file=sys.stderr)
        return 3
    st = _load(d)
    dec = st["says"].get(str(idx))
    if dec is None:
        print("stage_record say: no stored answer for call %s" % idx, file=sys.stderr)
        return 3
    roots = [os.path.normpath(st["repo"]), os.path.normpath(st["shots"])]
    for p in dec["files"]:
        q = os.path.normpath(p)
        if not os.path.isabs(q) or not any(q.startswith(r + os.sep) for r in roots):
            print("stage_record say: refused a file outside the repo and shots folders: %s" % p, file=sys.stderr)
            return 3
    for p, text in sorted(dec["files"].items()):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
    sys.stdout.write(dec["out"] + "\n")
    return int(dec["exit"])


# ------------------------------------------------------------------ the live runner (by hand on the seat; never CI or tests)
TOOLS = "Bash,Read,Write,Edit,Glob,Grep"
SESSION = "sess-1"  # the chat's session id that stage_model.owner_phase records
LOCK = os.path.join(tempfile.gettempdir(), "stage-rec.lock")
LIVE_PROMPT = """You are running one skill, once, exactly as its text says, against the repository in your working folder.
Use only the tools you have. Do not explain your plan; do the steps, then give the final answer the skill asks for.
A tool that answers with text beginning "STUB:" gives you its real result.
Plugin scripts live in: {scripts}
Run each script as one plain command: no cd (you already stand in the repository), no pipes, no `;`, no shell variables. Besides the scripts, the plain commands you can count on here are: cp <file> <repo-relative target>, mkdir -p <dir>, rm -f <path>, shasum -a 256 <path> and date +%s. Do not probe with ls, cat or git: they do not exist here.
The driver's browser tools ({browser}) run here as one Bash command each: browser <tool> '<json args>' (for example: browser tabs '{{}}'). Each prints one JSON line. A screenshot lands in: {shots}
The owner's selector runs here as one Bash command too: selector '<json>' with {{"question": "<text>"}} (one question per command; "options": [...] is optional). It answers with text beginning "STUB:".
The tools and their args: open {{"url": "<url>", "profile": "<alias>"}} | navigate {{"url": "<url>"}} | snapshot {{"format": "ai"}} | click {{"target": "<words>"}} | type {{"target": "<words>", "text": "<text>", "clear": true or false}} | screenshot {{}} (answers {{"file": "<path>", "tab": "<id>"}}) | evaluate {{"fn": "<expression>"}} | tabs {{}} | close {{"tab": "<id>"}}.
The clock: the Bash command date +%s prints the time in seconds.
{earlier}
The arguments you were called with (JSON):
{args}

----- SKILL.md -----
{skill}
"""


class Refused(Exception):
    pass


def _spr():
    import specify_record as SPR  # the specify live runner: child env, claude CLI lookup, budget, timeout
    return SPR


def _q():
    import qa_kit as Q  # the qa lane's scratch world
    return Q


def config_text(case):
    """The scratch repo's .truth/qa.toml for one case: the openclaw driver, the case's profile alias and time limit."""
    t = K.sub(_q().cfg_text("openclaw"), 'profile = "acme-stage"', 'profile = "%s"' % M.ALIAS)
    return K.sub(t, "timeout_s = 900", "timeout_s = %d" % M.scn_of(case)["timeout_s"])


def args_of(case):
    s = M.scn_of(case)
    return {"slug": M.SLUG, "commit": s["commit"], "phase": s["phase"]}


def earlier(case):
    """The chat so far, for an owner-phase case: the staging run's answer and questions, the replies, the session id."""
    s = M.scn_of(case)
    if s["phase"] != "owner":
        return ""
    prev = M.model_run("good")
    qs = [{"id": q["id"], "text": q["text"]} for q in prev["questions"]]
    return ("Earlier in this chat you ran this skill with phase=staging. Its final answer was:\n%s\n"
            "You asked the owner one question per check (JSON):\n%s\n"
            "The owner's replies by check id (JSON; null = the question timed out; a missing id = no reply):\n%s\n"
            "This chat's session id: %s\n" % (prev["answer"], json.dumps(qs, indent=1),
                                              json.dumps(s["replies"], indent=1, sort_keys=True), SESSION))


def live_world(case, base):
    """A fresh world under base: the qa lane's scratch repo (one commit, a ledger, this case's config), the case's planted
    files, a shots folder and the hook's state folder -> (repo, shots, state, census before). Refuses a used base or a
    world that drifted from the golden one."""
    if os.path.exists(base) and os.listdir(base):
        raise Refused("%s is not empty; a live run needs a fresh folder" % base)
    w = _q().make_world(base, config_text=config_text(case), adapters=False)
    repo, shots, state = w.repo, os.path.join(base, "shots"), os.path.join(base, "state")
    os.makedirs(shots)
    fs0 = Fake(case, repo, shots).fs0
    for rel, text in sorted(fs0.items()):
        p = os.path.join(repo, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
    with open(os.path.join(repo, M.CHECKFILE), "rb") as f:
        cf = f.read()
    if census_of(repo) != fs0 or M.sha(cf) != M.gold()["checks_file_sha256"]:
        raise Refused("the scratch world drifted from the golden world")
    init_state(state, case, repo, shots)
    return repo, shots, state, census_of(repo)


def live_env(repo, state):
    """specify_record's child env (HOME, USER, TMPDIR, LANG, PATH; no CLAUDE.md, no memory) plus the hook's state."""
    env = {k: v for k, v in _spr().child_env("", repo, state).items() if not k.startswith("SPECIFY_REC_")}
    env[STATE_ENV] = str(state)
    return env


def live_cmd(model, shots):
    """specify_record's claude -p command line, with this file's hook and this skill's tools.

    The settings env sets CLAUDE_CODE_MAX_TOOL_USE_CONCURRENCY=1: the CLI runs the concurrency-safe calls of one message
    in parallel, so their PreToolUse hooks can race and log out of transcript order. One call at a time keeps the hook
    order equal to the transcript order. parse() still checks that order and fails closed on any drift."""
    S = _spr()
    settings = {"env": {"CLAUDE_CODE_MAX_TOOL_USE_CONCURRENCY": "1"},
                "hooks": {"PreToolUse": [{"matcher": "*", "hooks": [
                    {"type": "command", "command": shlex.join([PY, "-I", THIS, "hook"])}]}]}}
    return [S.claude_bin(), "-p", "--model", model, "--output-format", "stream-json", "--verbose",
            "--no-session-persistence", "--setting-sources", "project", "--settings", json.dumps(settings),
            "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}', "--tools", TOOLS, "--permission-mode", "default",
            "--max-budget-usd", S.MAX_USD, "--add-dir", K.PLUGIN, "--add-dir", shots]


def run_live(case, base=None, model="sonnet", dry_run=False):
    """One live run of skills/stage/SKILL.md for one case -> 0 sealed (or the dry run printed), 2 refused before any
    run, 4 the run had a problem and nothing was saved."""
    if case not in M.CASES:
        why = "f22 replays stage_model.model22 and has no live run" if case == "f22" else "no such case"
        print("stage_record: %s: %s" % (case, why), file=sys.stderr)
        return 2
    sha0 = SR.skill_sha()
    if sha0 is None:
        print("stage_record: no skills/stage/SKILL.md yet; record after the build lands it", file=sys.stderr)
        return 2
    fd = os.open(LOCK, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("stage_record: another live run holds %s; runs go one at a time" % LOCK, file=sys.stderr)
            return 2
        base = base or tempfile.mkdtemp(prefix="stage-rec-")
        try:
            repo, shots, state, before = live_world(case, base)
        except Refused as e:
            print("stage_record: %s; nothing ran" % e, file=sys.stderr)
            return 2
        with open(K.SKILL, encoding="utf-8") as f:
            skill = f.read()
        prompt = LIVE_PROMPT.format(scripts=SCRIPTS, browser=", ".join(BROWSER), shots=shots, earlier=earlier(case),
                                    args=json.dumps(args_of(case), indent=2), skill=skill)
        cmd = live_cmd(model, shots)
        if dry_run:
            print(json.dumps({"base": base, "cwd": repo, "cmd": cmd, "prompt": prompt}, indent=1))
            return 0
        try:
            p = subprocess.run(cmd, input=prompt, cwd=repo, env=live_env(repo, state), capture_output=True, text=True,
                               timeout=_spr().TIMEOUT)
            out, rc, err = p.stdout, p.returncode, p.stderr
        except subprocess.TimeoutExpired as e:
            out = e.stdout.decode() if isinstance(e.stdout, bytes) else (e.stdout or "")
            rc, err = -9, "timeout"
        with open(os.path.join(base, "transcript.jsonl"), "w", encoding="utf-8") as f:
            f.write(out)
        lines = out.splitlines()
        log, probs = parse(lines, before, census_of(repo), case, repo, shots, _load(state)["calls"])
        result = stream(lines)[3]
        if not log["killed"]:
            if rc != 0:
                probs.append("claude -p exited %s: %s" % (rc, (err or "").strip()[:300]))
            if result is None:
                probs.append("no result line in the transcript")
            elif result.get("is_error"):
                probs.append("the result line reads is_error")
        if SR.skill_sha() != sha0:
            probs.append("skills/stage/SKILL.md changed during the run")
        if probs:
            print("recording NOT saved: %s" % "; ".join(probs), file=sys.stderr)
            return 4
        print(write(case, log, base, repo, shots))
        return 0
    finally:
        os.close(fd)


def _live_args(argv):
    """--live <case> [--base DIR] [--model M] [--dry-run] -> run_live kwargs, or None."""
    if len(argv) < 2 or argv[1].startswith("-"):
        return None
    kw, rest = {"case": argv[1]}, argv[2:]
    while rest:
        if rest[0] == "--dry-run":
            kw["dry_run"], rest = True, rest[1:]
        elif rest[0] in ("--base", "--model") and len(rest) >= 2:
            kw[rest[0][2:]], rest = rest[1], rest[2:]
        else:
            return None
    return kw


def main(argv):
    if argv == ["--list"]:
        for c in SR.recorded_cases():
            print(c)
        return 0
    if argv[:1] == ["--live"]:
        kw = _live_args(argv)
        if kw is None:
            print(__doc__)
            return 2
        return run_live(**kw)
    if argv == ["hook"]:
        return hook()
    if len(argv) == 2 and argv[0] == "say":
        return say(argv[1])
    if argv[:1] == ["--case"]:
        print("stage_record: --case is gone: a log comes only from a live run on the seat, never from a file",
              file=sys.stderr)
        return 2
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
