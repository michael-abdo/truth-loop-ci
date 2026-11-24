"""Lane workflow-a of the staging QA tests: C-STAGE-11 and C-STAGE-37..41 of docs/specs/staging-qa-claims.md
(R-STAGE-06, 13, 19..21, 28, 29: the optional `qa` arg of pipeline.workflow.js, PW).

  C-STAGE-11  the qa-checks gate and the different-model qa-checks inspection, status from the pair lines of the report
  C-STAGE-37  the qa arg refuses a bad shape before any agent runs, and a good one passes
  C-STAGE-38  the driver step names no adapter, the build call, a custom check file and config
  C-STAGE-39  the four new phases, their order, the stops and the return
  C-STAGE-40  the staging phase skips on an unchanged green and otherwise deletes the old results, then reruns
  C-STAGE-41  the staging gate call, its inputs and its row

Every live test runs PW under the W-live stub of the claims doc (section 0.4): the harness of test_truth_gate_workflow.py
(imported, never copied) with one more patch, so each agent call goes to a helper process that answers it the way
the doc says (a relay runs its command, a fake inspector writes its report, a fake driver writes the result files).
The tools PW calls (qa_check.py, qa_owner.py, the adapters folder) do not exist at base, so those tests read RED.
The doc's known-bad data sits in fixtures/known-bad/C-STAGE-NN.workflow-a.json: the facts one live run shows, as the
verdict reads them, and for each B_f mutant the facts its effect changes. The offline tests read those files:
the verdict says NO on every modelled mutant, a verdict that accepts everything reads red, a patch that hits nothing
reads as an error. Claim 37 also plants real text mutants into a sample of PW and shows its rows turn red.

Run:   nice -n 19 python3 -m pytest -q test_staging_qa_workflow.py -p no:cacheprovider --basetemp=<dir>
Regen: python3 test_staging_qa_workflow.py --regen
"""
import copy
import hashlib
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys

import pytest

import qa_kit as K
import qa_proof as P

HERE = os.path.dirname(os.path.abspath(__file__))
from test_gate_phase import WORKFLOW, read_text  # noqa: E402  explicit names only, never a test
from test_gate_phase_r4_workflow import DEFAULT_REPORT, PROBE_HASH, PROBE_STAMP  # noqa: E402
from test_gate_phase_r5_workflow import report_path_of  # noqa: E402
from test_gate_phase_workflow import workflow_body  # noqa: E402
from test_truth_gate_workflow import HARNESS_TRUTH_JS, NOT_DELIBERATE, patched  # noqa: E402

LANE = "workflow-a"
PW0_REV = "5e53a53"  # the claims header: "Today = base 5e53a53"
PW0_SHA = "10febf10adf2b4d594583d3570a7de162371a4aa8a20c4cf0b53d218331e439a"
LIVE_TIMEOUT = 420  # seconds for one node run: a hang reads red, never a wait
CMD_TIMEOUT = 60  # seconds for one relay command (claims 0.4)
SLUG = "acme"
COMMIT = "abcdef1"
QR_REL = "docs/inspections/acme-qa-checks-inspection.md"
SS_REL = "docs/inspections/acme-spec-inspection.md"
ENTRY_KEYS = ["error", "phase", "row_id", "skipped", "status"]  # the five keys of a phases entry, sorted


class Absent:
    """The marker ABSENT of claims 1.9: a key set to it leaves that arg out of the run."""

    def __repr__(self):
        return "ABSENT"


ABSENT = Absent()


# ---------------------------------------------------------------------------------------------------------
# W-live: the W-stub harness plus one patch. With scenario key `live` set, an agent call leaves the stub and goes to
# a helper process (python3 -I helper.py config.json, the call on stdin, the answer on stdout).
# ---------------------------------------------------------------------------------------------------------
LIVE_STATE_ANCHOR = "let toInner = (v) => v\n"
LIVE_STATE_JS = r'''// ---- W-live (staging-qa claims 0.4): an agent call goes to the helper process --------------------------------
const cp = require('child_process')
function liveAgent(text, o, rec) {
  const L = sc.live
  const req = JSON.stringify({ prompt: text, schema: o.schema === undefined ? null : o.schema, label: o.label ?? null,
    model: o.model ?? null, effort: o.effort ?? null, index: rec.i })
  const r = cp.spawnSync(L.python, ['-I', L.helper, L.config], { input: req, encoding: 'utf8', timeout: 240000, maxBuffer: 256 * 1024 * 1024 })
  if (r.error || r.status !== 0) throw new Error('live helper failed: ' + (r.error ? String(r.error.message) : `exit ${r.status}: ${String(r.stderr).slice(-1500)}`))
  return JSON.parse(r.stdout)
}
''' + LIVE_STATE_ANCHOR
LIVE_CALL_ANCHOR = "  calls.push(rec)\n"
LIVE_CALL_JS = LIVE_CALL_ANCHOR + r'''  if (sc.live) {
    const lv = liveAgent(text, o, rec)
    rec.kind = lv.kind
    rec.key = lv.key
    rec.live = lv.info === undefined ? null : lv.info
    rec.answer = lv.answer === undefined ? null : JSON.parse(JSON.stringify(lv.answer))
    return toInner(lv.answer)
  }
'''
LIVE_PATCHES = ((LIVE_STATE_ANCHOR, LIVE_STATE_JS), (LIVE_CALL_ANCHOR, LIVE_CALL_JS))
HARNESS_LIVE_JS = patched(HARNESS_TRUTH_JS, LIVE_PATCHES, "W-live")

# The helper: one process per agent call. It holds no claim logic of its own: it classifies the call as claims 0.4
# lists, runs a relay's command, writes a fake inspector's report, or calls the kit's fake driver. The kit's honest
# values (hashes, canon) come from qa_kit, never from the tools under test.
HELPER_SRC = r'''
import json
import os
import subprocess
import sys

CFG = json.load(open(sys.argv[1], encoding="utf-8"))
sys.path.insert(0, CFG["kit_dir"])
import qa_kit as K  # noqa: E402

PAIR = {1: "pair QA-ACME-01 ok", 2: "pair QA-ACME-02 ok", 3: "pair QA-ACME-03 ok"}
QR = {
    "full": ("pass", [PAIR[1], PAIR[2], PAIR[3]]),
    "omit-pass": ("pass", [PAIR[1], PAIR[2]]),
    "omit-fail": ("fail", [PAIR[1], PAIR[2]]),
    "triple": ("pass", [PAIR[1], PAIR[1], PAIR[1]]),
    "unknown": ("pass", [PAIR[1], PAIR[2], "pair QA-ACME-99 ok"]),
    "no-report": ("pass", None),
    "bad-02": ("fail", [PAIR[1], "pair QA-ACME-02 bad wrong total", PAIR[3]]),
}
REQ = json.loads(sys.stdin.read())
PROMPT = REQ["prompt"]
SCHEMA = REQ["schema"] if isinstance(REQ["schema"], dict) else {}
PROPS = SCHEMA.get("properties") or {}
W = K.World(CFG["base"])
if CFG.get("cf_path"):
    W.CF = CFG["cf_path"]
MODES = CFG["modes"]


def done(kind, key, answer, info=None):
    sys.stdout.write(json.dumps({"kind": kind, "key": key, "answer": answer, "info": info}))
    sys.exit(0)


def command_of(text):
    return text.rsplit("\n\n", 1)[-1]


def write(rel, text):
    full = os.path.join(CFG["repo"], rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as fp:
        fp.write(text)


def lie(prop):
    t = prop.get("type") if isinstance(prop, dict) else None
    if t == "array":
        return ["QA-ACME-01", "QA-ACME-02", "QA-ACME-03"]
    if t in ("number", "integer"):
        return 3
    if t == "boolean":
        return True
    if t == "string":
        return "\n".join(PAIR[i] for i in (1, 2, 3))
    return None


if "process_exit" in PROPS:
    cmd = command_of(PROMPT)
    if "truth_gate.py" in PROMPT:
        toks = cmd.split()
        if "drive" in toks and "--resume-only" in toks and toks.index("drive") + 1 < len(toks):
            ph = toks[toks.index("drive") + 1]
            done("truth", "drive:%s:resume-only" % ph,
                 {"process_exit": 0, "exit": 0, "ok": True, "slug": "acme", "stage": ph, "mode": "resume-only",
                  "skipped": True, "status": "pass", "row_id": 500 + REQ["index"], "resume": {"skip": True},
                  "error": None}, {"cmd": cmd})
        done("unexpected", "truth:other", {"process_exit": 2}, {"cmd": cmd, "why": "a truth command other than a resume probe"})
    if CFG.get("dash_ok") and "--stage dashboard-match" in cmd:
        done("relay", "dash-ok", {"process_exit": 0, "exit": 0, "ok": True, "slug": "acme", "stage": "dashboard-match",
                                  "mode": "checker", "skipped": False, "status": "pass", "row_id": 700 + REQ["index"],
                                  "error": None}, {"cmd": cmd, "canned": True})
    try:
        p = subprocess.run(["sh", "-c", cmd], cwd=CFG["repo"], env=W.env(with_bin=True), stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    except subprocess.TimeoutExpired:
        done("unexpected", "relay-timeout", {"process_exit": 124}, {"cmd": cmd, "why": "the command ran over 60 s"})
    text = p.stdout.decode("utf-8", "replace")
    answer = {"process_exit": p.returncode}
    try:
        obj = json.loads(text)
    except ValueError:
        obj = None
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k != "process_exit":
                answer[k] = v
    if "stdout" in PROPS:
        answer["stdout"] = text
    done("relay", "relay", answer, {"cmd": cmd, "rc": p.returncode, "stdout": text[-20000:],
                                    "stderr": p.stderr.decode("utf-8", "replace")[-4000:]})

if "-qa-checks-inspection.md" in PROMPT:
    verdict, lines = QR[MODES["qa"]]
    if lines is not None:
        write("docs/inspections/acme-qa-checks-inspection.md",
              "verdict: %s\n" % verdict + "".join(l + "\n" for l in lines))
    answer = {"verdict": verdict}
    for k, v in PROPS.items():
        if k != "verdict":
            answer[k] = lie(v)
    done("qa-inspector", "qa-inspector", answer, {"mode": MODES["qa"]})

if "-spec-inspection.md" in PROMPT:
    write("docs/inspections/acme-spec-inspection.md", "verdict: pass\n\nno findings\n")
    done("spec-inspector", "spec-inspector", {"verdict": "pass"})

if "results.json" in PROMPT:
    snap = {"RJ": W.exists(W.RJ), "EJ": W.exists(W.EJ), "RN": W.exists(W.RN)}
    path = os.path.join(CFG["out"], "driver-start.json")
    seen = []
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as fp:
            seen = json.load(fp)
    seen.append(snap)
    with open(path, "w", encoding="utf-8") as fp:
        json.dump(seen, fp)
    if MODES["drv"] != "killed-disobedient":
        K.fake_driver(W, MODES["drv"])
    done("driver", "driver", {}, {"mode": MODES["drv"], "start": snap})

if "build-read.json" in PROMPT:
    K.write_br(W, MODES["br"])
    done("build-read", "build-read", {}, {"mode": MODES["br"]})

done("unexpected", "unknown", {}, {"why": "no rule of claims 0.4 names this call"})
'''


# ---------------------------------------------------------------------------------------------------------
# Cases and runs
# ---------------------------------------------------------------------------------------------------------
def node_path():
    node = shutil.which("node")
    assert node is not None, "node absent from PATH: red, never a skip (claims 0.4)"
    return node


def plugin_root():
    """The tree whose skills the live runs copy: QA_TREE (the mutation sweep's hook, qa_kit) or this plugin."""
    t = os.environ.get("QA_TREE")
    return os.path.abspath(t) if t else K.PLUGIN


def truth_a(scripts):
    """TRUTH_A of claims 0.4: the truth-telling scripts folder sits beside the pipeline one in the plugin copy."""
    skills = posixpath.dirname(posixpath.dirname(scripts.rstrip("/")))
    return {"target": "widget", "claims_path": "docs/specs/acme-claims.md", "test_command": "python3 -m pytest -q tests",
            "scripts_dir": posixpath.join(skills, "truth-telling", "scripts"), "review_model": "sonnet"}


class Case:
    """One REPO (the kit's scratch repo) plus a full copy of the plugin's skills tree, and the W-live runner.
    REPO persists across `run` calls: a later call finds the earlier call's ledger, .truth tree and files."""

    def __init__(self, tmp, name, driver="openclaw", **world_kw):
        self.base = os.path.join(str(tmp), name)
        self.w = K.make_world(self.base, driver=driver, adapters=False, **world_kw)
        dest = os.path.join(self.w.out, "plug", "skills")
        shutil.copytree(os.path.join(plugin_root(), "skills"), dest,
                        ignore=shutil.ignore_patterns("test_*", "__pycache__", "*.pyc"))
        self.skills = dest
        self.scripts = os.path.join(dest, "pipeline", "scripts")
        self.adapters = os.path.join(dest, "pipeline", "adapters")
        self.w.tree = self.scripts
        self.cf_path = None
        self.live = os.path.join(self.w.out, "live")
        os.makedirs(self.live, exist_ok=True)
        self.helper = os.path.join(self.live, "helper.py")
        with open(self.helper, "w", encoding="utf-8") as fp:
            fp.write(HELPER_SRC)
        self.harness = os.path.join(self.live, "harness.cjs")
        with open(self.harness, "w", encoding="utf-8") as fp:
            fp.write(HARNESS_LIVE_JS)
        self.bodies = {}
        self.n = 0
        self.runs = []

    # ---- files the cases edit
    def use_check_file(self, rel, text):
        """A check file at another repo-relative path (the qa arg's `checks`); the fake driver reads it too."""
        self.w.write(rel, text)
        self.cf_path = rel

    def body(self, text):
        if text not in self.bodies:
            path = os.path.join(self.live, "body-%d.js" % len(self.bodies))
            with open(path, "w", encoding="utf-8") as fp:
                fp.write(workflow_body(text))
            self.bodies[text] = path
        return self.bodies[text]

    def default_args(self):
        w = self.w
        return {"repo": w.repo, "slug": SLUG, "spec": w.SP, "design": [w.DS], "author_model": "sonnet",
                "inspector_model": "opus", "dashboard": False, "scripts_dir": self.scripts, "qa": {"commit": COMMIT}}

    def run(self, over=None, modes=None, text=None, dash_ok=False):
        """WL(over): a W-live run of PW (or `text`). over: arg -> value (ABSENT drops the arg; "truth": "A" = TRUTH_A)."""
        w = self.w
        args = self.default_args()
        for k, v in (over or {}).items():
            if isinstance(v, Absent):
                args.pop(k, None)
            elif k == "truth" and v == "A":
                args[k] = truth_a(self.scripts)
            else:
                args[k] = copy.deepcopy(v)
        md = {"br": "ok", "qa": "full", "drv": "all-ran"}
        md.update(modes or {})
        self.n += 1
        cfg = {"base": self.base, "repo": w.repo, "out": w.out, "kit_dir": K.HERE, "modes": md,
               "cf_path": self.cf_path, "dash_ok": dash_ok}
        cfg_path = os.path.join(self.live, "config.json")
        with open(cfg_path, "w", encoding="utf-8") as fp:
            json.dump(cfg, fp)
        for stale in ("driver-start.json",):
            if os.path.lexists(os.path.join(w.out, stale)):
                os.remove(os.path.join(w.out, stale))
        sc = {"args": args, "args_absent": False, "args_js": {}, "outcomes": {}, "answers": {}, "verdict": "pass",
              "report": DEFAULT_REPORT, "probe_hash": PROBE_HASH, "probe_stamp": PROBE_STAMP, "file_table": {},
              "r5": {"report_path": report_path_of(args), "inspector": None, "relay": "plain"},
              "reaches_inspector": None, "tg": {}, "child": {},
              "live": {"python": sys.executable, "helper": self.helper, "config": cfg_path}}
        sc_path = os.path.join(self.live, "scenario-%d.json" % self.n)
        with open(sc_path, "w", encoding="utf-8") as fp:
            json.dump(sc, fp)
        before = w.ledger_rows()
        p = subprocess.run([node_path(), self.harness, self.body(text if text is not None else read_text(WORKFLOW)),
                            sc_path], cwd=self.base, capture_output=True, text=True, timeout=LIVE_TIMEOUT)
        assert p.returncode == 0, "the W-live stub itself failed (exit %d): %s" % (p.returncode, p.stderr[-2000:])
        run = Run(self, json.loads(p.stdout), args, md, before)
        self.runs.append(run)
        return run


class Run:
    """The record of one W-live run and the vocabulary of claims 1.9."""

    def __init__(self, case, rec, args, modes, before):
        self.case = case
        self.w = case.w
        self.rec = rec
        self.args = args
        self.modes = modes
        self.before = before
        self.after = case.w.ledger_rows()

    # ---- RET, THREW, CALLS
    @property
    def RET(self):
        return self.rec["returned"]

    @property
    def CALLS(self):
        return self.rec["calls"]

    @property
    def threw(self):
        return self.rec["threw"]

    @property
    def threw_name(self):
        return self.rec["threw_name"]

    @property
    def phases(self):
        return self.rec["phases"]

    @property
    def workflow_calls(self):
        return self.rec.get("workflow_calls") or []

    def deliberate(self):
        return self.threw is not None and self.threw_name not in NOT_DELIBERATE

    def throws_qa(self):
        """THROWS of 1.9: a deliberate throw `pipeline: qa: <reason>`, nothing called, nothing phased, RET null."""
        m = self.threw
        return (self.deliberate() and isinstance(m, str) and m.startswith("pipeline: qa:") and m[len("pipeline: qa:"):].strip() != ""
                and not self.CALLS and not self.phases and not self.workflow_calls and self.RET is None)

    # ---- calls
    @staticmethod
    def is_relay(c):
        sch = c.get("schema")
        return isinstance(sch, dict) and "process_exit" in (sch.get("properties") or {})

    @staticmethod
    def cmd(c):
        return c["prompt"].rsplit("\n\n", 1)[-1]

    def tok(self, c):
        return self.cmd(c).split()

    @staticmethod
    def has_script(tok, name):
        return any(t == name or t.endswith("/" + name) for t in tok)

    @staticmethod
    def adjacent(tok, a, b):
        return any(tok[i] == a and tok[i + 1] == b for i in range(len(tok) - 1))

    def _gp(self, stage, probe):
        out = []
        for c in self.CALLS:
            if not self.is_relay(c):
                continue
            t = self.tok(c)
            if self.has_script(t, "gate_phase.py") and self.adjacent(t, "--stage", stage) and (("--resume-only" in t) == probe):
                out.append(c)
        return out

    def GATE(self, stage):
        return self._gp(stage, False)

    def PROBE(self, stage):
        return self._gp(stage, True)

    def QCALL(self, mode):
        out = []
        for c in self.CALLS:
            if not self.is_relay(c):
                continue
            t = self.tok(c)
            if not self.has_script(t, "qa_check.py"):
                continue
            if (mode == "--ring 1" and self.adjacent(t, "--ring", "1")) or (mode != "--ring 1" and mode in t):
                out.append(c)
        return out

    def QOCALL(self, word):
        return [c for c in self.CALLS if self.is_relay(c) and self.has_script(self.tok(c), "qa_owner.py") and word in self.tok(c)]

    def _agents(self, text):
        return [c for c in self.CALLS if not self.is_relay(c) and text in c["prompt"]]

    def INSQ(self):
        return self._agents("-qa-checks-inspection.md")

    def INSS(self):
        return self._agents("-spec-inspection.md")

    def DRV(self):
        return self._agents("results.json")

    def BRD(self):
        return self._agents("build-read.json")

    def unexpected(self):
        return [c for c in self.CALLS if c.get("kind") == "unexpected"]

    # ---- the return
    @property
    def stopped_at(self):
        return (self.RET or {}).get("stopped_at")

    @property
    def entries(self):
        return (self.RET or {}).get("phases") or []

    def entry(self, name):
        hit = [e for e in self.entries if e.get("phase") == name]
        return hit[0] if len(hit) == 1 else None

    def entry_names(self):
        return [e.get("phase") for e in self.entries]

    # ---- the ledger and the files
    def new_rows(self, stage):
        old = {r["id"] for r in self.before}
        return [r for r in self.after if r["id"] not in old and r["stage"] == stage]

    def delta(self, stage):
        return len(self.new_rows(stage))

    def driver_starts(self):
        path = os.path.join(self.w.out, "driver-start.json")
        if not os.path.isfile(path):
            return []
        with open(path, encoding="utf-8") as fp:
            return json.load(fp)

    def named(self, tok, rel):
        """named(tok, F) of 1.9: tok, joined to REPO when relative and normalised, equals F's absolute path."""
        full = tok if tok.startswith("/") else posixpath.join(self.w.repo, tok)
        return posixpath.normpath(full) == posixpath.normpath(posixpath.join(self.w.repo, rel))

    def values_of(self, c, flag):
        t = self.tok(c)
        return [t[i + 1] for i in range(len(t) - 1) if t[i] == flag]


# ---------------------------------------------------------------------------------------------------------
# The facts verdict. A live test reads facts off a W-live run (extractors below), a row's `exp` says what the claim
# pins about them, and `fjudge` returns the list of violations. The same verdict reads the stored known-bad data:
# the modelled effect of each B_f mutant must read red, a verdict that accepts everything must read red, and so on.
# exp kinds: eq {fact: value} | ge {fact: n} | has {fact: [items]} | lacks {fact: [items]} | prefix {fact: text}
#            | nonblank [fact] | true [fact] | false [fact] | order {fact: [items]}
# ---------------------------------------------------------------------------------------------------------
FKINDS = {"eq", "ge", "has", "lacks", "prefix", "nonblank", "true", "false", "order"}
MISSING = object()


def _fget(obs, fact):
    return obs.get(fact, MISSING)


def fjudge(exp, obs):
    unknown = sorted(set(exp) - FKINDS)
    if unknown:
        raise AssertionError("unknown expectation kinds %r (a typo would silently drop an assertion)" % (unknown,))
    out = []
    for fact, want in exp.get("eq", {}).items():
        got = _fget(obs, fact)
        if got is MISSING or got != want:
            out.append("%s: %s != %r" % (fact, "missing" if got is MISSING else repr(got)[:300], want))
    for fact, n in exp.get("ge", {}).items():
        got = _fget(obs, fact)
        if got is MISSING or not isinstance(got, (int, float)) or isinstance(got, bool) or got < n:
            out.append("%s: %s is not at least %r" % (fact, "missing" if got is MISSING else repr(got)[:300], n))
    for fact, items in exp.get("has", {}).items():
        got = _fget(obs, fact)
        for it in items:
            if got is MISSING or not isinstance(got, (list, str)) or it not in got:
                out.append("%s lacks %r (has %s)" % (fact, it, "missing" if got is MISSING else repr(got)[:300]))
    for fact, items in exp.get("lacks", {}).items():
        got = _fget(obs, fact)
        if got is MISSING or not isinstance(got, (list, str)):
            out.append("%s: missing or not a list" % fact)
            continue
        for it in items:
            if it in got:
                out.append("%s holds %r (%s)" % (fact, it, repr(got)[:300]))
    for fact, text in exp.get("prefix", {}).items():
        got = _fget(obs, fact)
        if not isinstance(got, str) or not got.startswith(text):
            out.append("%s: %s lacks prefix %r" % (fact, "missing" if got is MISSING else repr(got)[:300], text))
    for fact in exp.get("nonblank", []):
        got = _fget(obs, fact)
        if not isinstance(got, str) or not got.strip():
            out.append("%s: %s is blank" % (fact, "missing" if got is MISSING else repr(got)[:300]))
    for fact in exp.get("true", []):
        if not _fget(obs, fact) or _fget(obs, fact) is MISSING:
            out.append("%s: %s is not true" % (fact, "missing" if _fget(obs, fact) is MISSING else repr(_fget(obs, fact))))
    for fact in exp.get("false", []):
        got = _fget(obs, fact)
        if got is MISSING or got:
            out.append("%s: %s is not false" % (fact, "missing" if got is MISSING else repr(got)[:300]))
    for fact, items in exp.get("order", {}).items():
        got = _fget(obs, fact)
        pos, at = [], 0
        if got is MISSING or not isinstance(got, list):
            out.append("%s: missing or not a list" % fact)
            continue
        for it in items:
            try:
                at = got.index(it, at)
            except ValueError:
                pos = None
                break
            pos.append(at)
            at += 1
        if pos is None:
            out.append("%s lacks %r in that order (has %s)" % (fact, items, repr(got)[:400]))
    return out


def fsynth(exp):
    """The facts a conforming run shows, built from the row's expectation alone (doc literals)."""
    o = {}
    for fact, want in exp.get("eq", {}).items():
        o[fact] = want
    for fact, n in exp.get("ge", {}).items():
        o[fact] = n
    for fact, items in exp.get("has", {}).items():
        base = o.get(fact, [] if not isinstance(items, str) else "")
        o[fact] = list(base) + [x for x in items if x not in base]
    for fact, items in exp.get("lacks", {}).items():
        o.setdefault(fact, [])
    for fact, text in exp.get("prefix", {}).items():
        o[fact] = text + "x"
    for fact in exp.get("nonblank", []):
        o[fact] = "x"
    for fact in exp.get("true", []):
        o[fact] = True
    for fact in exp.get("false", []):
        o[fact] = False
    for fact, items in exp.get("order", {}).items():
        o[fact] = list(items)
    return o


def _dc(x):
    return json.loads(json.dumps(x))


def derive(good, ov):
    o = _dc(good)
    o.update(_dc(ov))
    return o


def _changed(v):
    if isinstance(v, bool):
        return not v
    if isinstance(v, int):
        return v + 1
    if v is None:
        return "x"
    if isinstance(v, str):
        return v + "x"
    if isinstance(v, list):
        return v + ["x"]
    return "other"


def fauto(exp, good):
    """One mechanical mutant per pinned key, so every pinned key shows it can say NO."""
    bad = []

    def add(name, **ch):
        bad.append({"mutant": "auto:" + name, "obs": derive(good, ch)})

    for fact, want in exp.get("eq", {}).items():
        add("eq-" + fact, **{fact: _changed(want)})
    for fact, n in exp.get("ge", {}).items():
        if n >= 1:
            add("ge-" + fact, **{fact: n - 1})
    for fact, items in exp.get("has", {}).items():
        for i, it in enumerate(items):
            have = good[fact]
            add("has-%s-%d" % (fact, i), **{fact: ([x for x in have if x != it] if isinstance(have, list) else have.replace(it, ""))})
    for fact, items in exp.get("lacks", {}).items():
        add("lacks-" + fact, **{fact: list(good.get(fact, [])) + [items[0]]})
    for fact, text in exp.get("prefix", {}).items():
        add("prefix-" + fact, **{fact: "x" + good[fact]})
    for fact in exp.get("nonblank", []):
        add("nonblank-" + fact, **{fact: "  "})
    for fact in exp.get("true", []):
        add("true-" + fact, **{fact: False})
    for fact in exp.get("false", []):
        add("false-" + fact, **{fact: True})
    for fact, items in exp.get("order", {}).items():
        if len(items) >= 2:
            sw = list(items)
            sw[0], sw[1] = sw[1], sw[0]
            add("order-swapped-" + fact, **{fact: sw})
        add("order-dropped-" + fact, **{fact: list(items)[:-1]})
    return bad


def FR(name, exp, mut=(), good=None, **extra):
    """One row. mut = [(mutant name, {fact overrides})] applied to the good facts."""
    g = derive(fsynth(exp), good or {})
    bad = [{"mutant": m, "obs": derive(g, ov)} for m, ov in mut] + fauto(exp, g)
    row = {"name": name, "exp": exp, "good": [{"obs": g}], "bad": bad}
    row.update(extra)
    return row


def SC(claim, mutants, rows, **extra):
    d = P.scen(claim, LANE, mutants, rows)
    d.update(extra)
    return d


def row_named(sc, name):
    hit = [r for r in sc["rows"] if r["name"] == name]
    assert len(hit) == 1, "row %s: %d matches" % (name, len(hit))
    return hit[0]


def assert_run_clean(run):
    """Infra errors read apart from a missing feature: the stub answered every call by the doc's table, and no
    workflow() call fired (claims 0.4: any other call reads red)."""
    assert not run.unexpected(), "W-live met a call that the doc's answer table does not list: %r" % (
        [(c["key"], (c.get("live") or {}).get("why")) for c in run.unexpected()],)
    assert not run.workflow_calls, "a workflow() call fired, which the W-live table does not allow"
    if run.threw is not None and not run.deliberate():
        raise AssertionError("an engine fault, not a deliberate throw: %s: %s" % (run.threw_name, run.threw))
