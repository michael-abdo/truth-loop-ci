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
The doc's known-bad data sits in fixtures/known-bad/<claim id>.workflow-a.json: the facts one live run shows, as the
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
import types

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
PW0_REV = "5271499"  # the claims header: "Today = base 5271499"
PW0_SHA = "d60e6528c7cfb0528bcb53899c6d5ff996593dbe37fffbba647e531f613dcecc"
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

# The qa inspector's fake (claims 0.3): per mode, the verdict and the lines after it (None = it writes no QR). The
# helper reads this table from its config, so the test's modelled runs and the live fake share one source.
QR_TABLE = {
    "full": ["pass", ["pair QA-ACME-01 ok", "pair QA-ACME-02 ok", "pair QA-ACME-03 ok"]],
    "omit-pass": ["pass", ["pair QA-ACME-01 ok", "pair QA-ACME-02 ok"]],
    "omit-fail": ["fail", ["pair QA-ACME-01 ok", "pair QA-ACME-02 ok"]],
    "triple": ["pass", ["pair QA-ACME-01 ok"] * 3],
    "unknown": ["pass", ["pair QA-ACME-01 ok", "pair QA-ACME-02 ok", "pair QA-ACME-99 ok"]],
    "no-report": ["pass", None],
    "bad-02": ["fail", ["pair QA-ACME-01 ok", "pair QA-ACME-02 bad wrong total", "pair QA-ACME-03 ok"]],
}

# The helper: one process per agent call. It holds no claim logic of its own: it classifies the call as claims 0.4
# lists, runs a relay's command, writes a fake inspector's report, or calls the kit's fake driver. The kit's honest
# values (hashes, canon) come from qa_kit, never from the tools under test.
HELPER_SRC = r'''
import hashlib
import json
import os
import subprocess
import sys

CFG = json.load(open(sys.argv[1], encoding="utf-8"))
sys.path.insert(0, CFG["kit_dir"])
import qa_kit as K  # noqa: E402

PAIR = {1: "pair QA-ACME-01 ok", 2: "pair QA-ACME-02 ok", 3: "pair QA-ACME-03 ok"}
QR = {k: (v[0], v[1]) for k, v in CFG["qr"].items()}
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
    text = None
    if lines is not None:
        text = "verdict: %s\n" % verdict + "".join(l + "\n" for l in lines)
        write("docs/inspections/acme-qa-checks-inspection.md", text)
    answer = {"verdict": verdict}
    for k, v in PROPS.items():
        if k != "verdict":
            answer[k] = lie(v)
    done("qa-inspector", "qa-inspector", answer,
         {"mode": MODES["qa"], "qr_sha256": None if text is None else hashlib.sha256(text.encode("utf-8")).hexdigest()})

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
               "cf_path": self.cf_path, "dash_ok": dash_ok, "qr": QR_TABLE}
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

    def RELAYS_STAGE(self, stage):
        """Every relay command that holds `--stage <stage>` as two adjacent tokens (a gate call or a probe)."""
        return [c for c in self.CALLS if self.is_relay(c) and self.adjacent(self.tok(c), "--stage", stage)]

    def RELAYS_WITH(self, token):
        """Every relay command that holds `token` as a whole token."""
        return [c for c in self.CALLS if self.is_relay(c) and token in self.tok(c)]

    def probe_answer_before(self, stage, call):
        """The answer of the latest ANSWERED `--resume-only` relay for `stage` that comes before `call` in the call list."""
        found = None
        for c in self.CALLS:
            if c is call:
                break
            ans = c.get("answer")
            t = self.tok(c) if self.is_relay(c) else []
            if (self.has_script(t, "gate_phase.py") and self.adjacent(t, "--stage", stage) and "--resume-only" in t
                    and isinstance(ans, dict) and ans.get("input_hash") is not None):
                found = ans
        return found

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

    # ---- names of the files a command or a ledger row points at (the same on a modelled run)
    def cf_rel(self):
        """CF of this run: the qa.checks path when a case set one, else the default (0.1)."""
        return getattr(self.case, "cf_path", None) or self.w.CF

    def which_file(self, value):
        """The 0.1 name of the file `value` points at (named(tok, F) of 1.9), else "other:<value>"."""
        w = self.w
        for name, rel in (("CF", self.cf_rel()), ("SP", w.SP), ("BJ", w.BJ), ("RJ", w.RJ), ("EJ", w.EJ), ("MT", w.MT), ("QR", w.QR)):
            if self.named(value, rel):
                return name
        return "other:" + value

    def sha_now(self, value):
        """sha256 of the bytes the path holds now (None when absent)."""
        full = value if value.startswith("/") else posixpath.join(self.w.repo, value)
        rel = posixpath.relpath(posixpath.normpath(full), self.w.repo)
        return K.sha(self.w.read(rel)) if self.w.exists(rel) else None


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


def FR(name, exp, mut=(), good=None, auto=True, **extra):
    """One row. mut = [(mutant name, {fact overrides})] applied to the good facts; auto = one mechanical mutant per
    pinned key (a row that repeats another row's expectation sets auto False, to keep the stored data small)."""
    g = derive(fsynth(exp), good or {})
    bad = [{"mutant": m, "obs": derive(g, ov)} for m, ov in mut] + (fauto(exp, g) if auto else [])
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


# ---------------------------------------------------------------------------------------------------------
# PW0 and the test-side sample validator. PW0 = the base text of the workflow (`git show`, digest checked). The
# sample validator is the test's own model of claim 37, patched into PW0 for the mutation proof; it never lands
# in the plugin, and it patches PW0, so the proof reads the same before and after the real build.
# ---------------------------------------------------------------------------------------------------------
_PW0 = {}


def pw0_text():
    """PW0: `git show 5271499:<plugin>/skills/pipeline/scripts/pipeline.workflow.js`; a failed `git show` or a digest
    mismatch reads red (claims 0.1, X0)."""
    if "t" not in _PW0:
        pre = subprocess.run(["git", "-C", K.PLUGIN, "rev-parse", "--show-prefix"], capture_output=True, text=True, timeout=60)
        assert pre.returncode == 0, "git rev-parse failed (%d): %s" % (pre.returncode, pre.stderr[-300:])
        spec = "%s:%sskills/pipeline/scripts/pipeline.workflow.js" % (PW0_REV, pre.stdout.strip())
        p = subprocess.run(["git", "-C", K.PLUGIN, "show", spec], capture_output=True, timeout=60)
        assert p.returncode == 0, "git show of the base workflow failed (%d): %s" % (p.returncode, p.stderr[-300:])
        got = hashlib.sha256(p.stdout).hexdigest()
        assert got == PW0_SHA, "the base workflow digest differs: %s" % got
        _PW0["t"] = p.stdout.decode("utf-8")
    return _PW0["t"]


K5_ANCHOR = ("for (const p of [A.spec, ...A.design]) if (namesReport(p)) throw new Error"
             "(`pipeline: ${p} names the report file the inspector writes (K-5)`)\n")
TRUTH_ANCHOR = "// ---- the four truth phases (R-TRUTH-11, R-TRUTH-13)"
SPEC_PHASE_ANCHOR = "phase('Spec')\n"
INSPECTION_PHASE_ANCHOR = "phase('Spec inspection')\n"

V37 = r'''// sample validator of the qa arg (the test's model of claim 37; never the real implementation)
const HAS_QA = 'qa' in A
if (HAS_QA) {
  const badQa = (why) => { throw new Error(`pipeline: qa: ${why}`) }
  const Q = A.qa
  if (Q === null || typeof Q !== 'object' || Array.isArray(Q)) badQa('must be a plain object')
  for (const k of Object.keys(Q)) if (!['commit', 'checks', 'config', 'tier'].includes(k)) badQa(`unknown key ${k}`)
  if (typeof Q.commit !== 'string' || !/^[0-9a-f]{7,40}$/.test(Q.commit)) badQa('commit must be 7 to 40 lower-case hex digits')
  const rel = (k, p) => {
    if (typeof p !== 'string' || !p.trim()) badQa(`${k} must be a non-blank repo-relative path`)
    if (p.startsWith('/')) badQa(`${k} must be repo-relative`)
    const c = collapse(`${A.repo}/${p}`)
    if (!c.startsWith(`${collapse(A.repo)}/`)) badQa(`${k} leaves the repo`)
    return c
  }
  if ('checks' in Q) {
    const c = rel('checks', Q.checks)
    if (c.startsWith(`${collapse(A.repo)}/.truth/`)) badQa('checks lies under .truth/')
    for (const f of [A.spec, ...A.design, REPORT]) if (c === collapse(f.startsWith('/') ? f : `${A.repo}/${f}`)) badQa('checks names an input or a report')
  }
  if ('config' in Q) {
    const c = rel('config', Q.config)
    for (const f of [A.spec, ...A.design, REPORT]) if (c === collapse(f.startsWith('/') ? f : `${A.repo}/${f}`)) badQa('config names an input or a report')
  }
  if ('tier' in Q && !['A', 'B', 'C'].includes(Q.tier)) badQa('tier must be A, B or C')
}
'''


def sample_pw(validator=V37, where="k5"):
    """PW0 plus a validator at one of four places: right after the K-5 line (the reference), after `phase('Spec')`,
    after the formula probe (the B_o place: below the first relay), or after the spec phase."""
    text = pw0_text()
    if where == "k5":
        return patched(text, [(K5_ANCHOR, K5_ANCHOR + validator)], "sample validator after K-5")
    if where == "after-phase":
        return patched(text, [(SPEC_PHASE_ANCHOR, SPEC_PHASE_ANCHOR + validator)], "sample validator after phase()")
    if where == "after-probe":
        return patched(text, [(TRUTH_ANCHOR, validator + TRUTH_ANCHOR)], "sample validator after the formula probe")
    if where == "after-spec":
        return patched(text, [(INSPECTION_PHASE_ANCHOR, validator + INSPECTION_PHASE_ANCHOR)], "sample validator after the spec phase")
    raise AssertionError("unknown place %r" % where)


# one edit each; a target that is not there (or there twice) raises NullTarget, never a silent no-op
V37_EDITS = {
    "typeof-object": ("if (Q === null || typeof Q !== 'object' || Array.isArray(Q)) badQa('must be a plain object')",
                      "if (typeof Q !== 'object') badQa('must be a plain object')"),
    "truthy-test": ("if (HAS_QA) {", "if (A.qa) {"),
    "regex-unanchored": ("/^[0-9a-f]{7,40}$/", "/[0-9a-f]{7,40}/"),
    "bound-low-4": ("{7,40}", "{4,40}"),
    "case-blind-commit": ("/^[0-9a-f]{7,40}$/", "/^[0-9a-f]{7,40}$/i"),
    "nullish-default-path": [("if ('checks' in Q) {", "if (Q.checks != null && 'checks' in Q) {"),
                             ("if ('config' in Q) {", "if (Q.config != null && 'config' in Q) {")],
    "nullish-default-tier": ("if ('tier' in Q && ", "if (Q.tier != null && 'tier' in Q && "),
    "bound-high-64": ("{7,40}", "{7,64}"),
    "throws-on-everything": ("  const Q = A.qa\n", "  const Q = A.qa\n  badQa('always')\n"),
    "includes-dot-truth": ("c.startsWith(`${collapse(A.repo)}/.truth/`)", "c.includes('.truth')"),
    "path-before-collapse": ("c.startsWith(`${collapse(A.repo)}/.truth/`)", "Q.checks.startsWith('.truth/')"),
    "equal-without-collapse": ("if (c === collapse(f.startsWith('/') ? f : `${A.repo}/${f}`)) badQa('checks",
                               "if (Q.checks === f || `${A.repo}/${Q.checks}` === f) badQa('checks"),
    "string-coercion": [("typeof Q.commit !== 'string' || !/^[0-9a-f]{7,40}$/.test(Q.commit)", "!/^[0-9a-f]{7,40}$/.test(String(Q.commit))"),
                        ("if (typeof p !== 'string' || !p.trim()) badQa(", "p = String(p); if (!p.trim()) badQa("),
                        ("!['A', 'B', 'C'].includes(Q.tier)", "!['A', 'B', 'C'].includes(String(Q.tier))")],
    "tier-without-case": ("!['A', 'B', 'C'].includes(Q.tier)", "!['A', 'B', 'C'].includes(String(Q.tier).toUpperCase())"),
    "checks-refuses-qa-report": ("for (const f of [A.spec, ...A.design, REPORT]) if (c === collapse(f.startsWith('/') ? f : `${A.repo}/${f}`)) badQa('checks",
                                 "for (const f of [A.spec, ...A.design, REPORT, `docs/inspections/${A.slug}-qa-checks-inspection.md`]) "
                                 "if (c === collapse(f.startsWith('/') ? f : `${A.repo}/${f}`)) badQa('checks"),
    "config-accepts-input": ("    const c = rel('config', Q.config)\n    for (const f of [A.spec, ...A.design, REPORT]) if (c === collapse(f.startsWith('/') ? f : `${A.repo}/${f}`)) badQa('config names an input or a report')\n",
                             "    rel('config', Q.config)\n"),
    "config-skips-design": ("for (const f of [A.spec, ...A.design, REPORT]) if (c === collapse(f.startsWith('/') ? f : `${A.repo}/${f}`)) badQa('config",
                            "for (const f of [A.spec, REPORT]) if (c === collapse(f.startsWith('/') ? f : `${A.repo}/${f}`)) badQa('config"),
    "config-equal-without-collapse": ("if (c === collapse(f.startsWith('/') ? f : `${A.repo}/${f}`)) badQa('config",
                                      "if (Q.config === f || `${A.repo}/${Q.config}` === f) badQa('config"),
    "typeerror-throw": ("throw new Error(`pipeline: qa: ${why}`)", "throw new TypeError(`pipeline: qa: ${why}`)"),
    "no-prefix": ("throw new Error(`pipeline: qa: ${why}`)", "throw new Error(`pipeline: ${why}`)"),
    "blank-reason": ("throw new Error(`pipeline: qa: ${why}`)", "throw new Error('pipeline: qa: ')"),
    "other-exact-text": ("badQa('must be a plain object')", "badQa('not an object')"),
}
V37_PLACES = {"late-after-phase": "after-phase", "late-after-probe": "after-probe", "late-after-spec": "after-spec"}


def sample_mutant(name):
    if name in V37_PLACES:
        return sample_pw(V37, V37_PLACES[name])
    edits = V37_EDITS[name]
    text = V37
    for old, new in (edits if isinstance(edits, list) else [edits]):
        text = P.edit_once(text, old, new)
    return sample_pw(text)


# =========================================================================================================
# C-STAGE-37 · the qa arg refuses a bad shape before any agent runs, and a good one passes
# =========================================================================================================
PREFIX37 = "pipeline: qa:"
NOT_OBJECT = "pipeline: qa: must be a plain object"
C40 = "0123456789abcdef0123456789abcdef01234567"
C41 = C40 + "8"
SP_REL = K.World.SP
DS_REL = K.World.DS


# the same file as SP, DS and the spec inspection report, written with a `.` or a `..` segment (PW collapses both)
SPEC_REPORT_REL = "docs/inspections/acme-spec-inspection.md"
ALIAS37 = ("./" + SP_REL, "docs/qa/../specs/acme-spec.md", "./" + DS_REL, "./docs/inspections/acme-spec-inspection.md")


# the rows whose value a String() call would turn into a good one
COERCE37 = ("37b:commit=1234567", '37b:commit=["abcdef1"]', '37c:checks=["docs/qa/acme-checks.toml"]',
            "37c:checks=null", "37c:checks=true", "37c:checks={}", '37d:config=["conf/stage.toml"]',
            "37d:config=null", "37d:config=true", "37d:config={}", '37e:tier=["A"]')
# the rows whose null a `?? default` read would turn into the default (the check file, the config, the tier A)
NULLISH37_PATH = ("37c:checks=null", "37d:config=null")
NULLISH37_TIER = ("37e:tier=null",)
# the row whose upper-case commit a case-blind regex would take
UPPER37 = "37b:commit=" + json.dumps("ABCDEF1")
# the throw rows whose `config` names SP or the spec inspection report (the spec's refusal list names a path equal to the
# spec or the inspection report, for `config` as for `checks`), and
# the good row whose `checks` names the qa-checks inspection report (the Formal refuses the spec inspection report only)
CONFIG_INPUT37 = ("37d:config=" + json.dumps(SP_REL), "37d:config=" + json.dumps(SPEC_REPORT_REL))
QA_REPORT37 = "37f:checks-names-qa-report"
# the throw rows whose `config` names a design entry (plain, and written with a `./` segment): a config check that loops
# over the spec and the report only reads them as good
CONFIG_DESIGN37 = ("37d:config=" + json.dumps(DS_REL), "37d:config=" + json.dumps("./" + DS_REL))
# the throw rows whose `config` names SP, a design entry or the report with a `.` or `..` segment: an equality tested on
# the raw string, before PW collapses it, reads them as good
CONFIG_ALIAS37 = tuple("37d:config=" + json.dumps(v) for v in ALIAS37)


def _rows37():
    """The rows of claim 37 as (row id, group, qa value), in the doc's order."""
    rows = []
    for v in ("x", "", 1, 0, True, False, [], ["a"], None):
        rows.append(("37a:%s" % json.dumps(v), "a", v))
    rows.append(("37b:{}", "b", {}))
    for v in ("zz", "abcdef", "abcdeg1", "ABCDEF1", C41, " abcdef1", "abcdef1\n", "", "zz1234567zz", 1234567, ["abcdef1"]):
        rows.append(("37b:commit=%s" % json.dumps(v), "b", {"commit": v}))
    for v in ("/abs/acme-checks.toml", "../x.toml", "docs/../../x.toml", "", "   ", ".truth/x.toml", "docs/../.truth/x.toml",
              SP_REL, DS_REL, "docs/inspections/acme-spec-inspection.md") + ALIAS37 + (["docs/qa/acme-checks.toml"], None, True, {}):
        rows.append(("37c:checks=%s" % json.dumps(v), "c", {"commit": COMMIT, "checks": v}))
    for v in ("/abs/qa.toml", "", "   ", "../qa.toml", "docs/../../qa.toml", SP_REL, DS_REL, SPEC_REPORT_REL) + ALIAS37 + (["conf/stage.toml"], None, True, {}):
        rows.append(("37d:config=%s" % json.dumps(v), "d", {"commit": COMMIT, "config": v}))
    rows.append(("37e:extra-key", "e", {"commit": COMMIT, "extra": 1}))
    rows.append(("37e:Tier-key", "e", {"commit": COMMIT, "Tier": "A"}))
    for v in ("", "D", "a", "AB", ["A"], None):
        rows.append(("37e:tier=%s" % json.dumps(v), "e", {"commit": COMMIT, "tier": v}))
    rows.append(("37f:commit-only", "f", {"commit": COMMIT}))
    rows.append(("37f:commit-of-40-digits", "f", {"commit": C40}))
    rows.append(("37f:all-four-keys-defaults", "f", {"commit": COMMIT, "checks": "docs/qa/acme-checks.toml", "config": ".truth/qa.toml", "tier": "A"}))
    rows.append(("37f:all-four-keys-custom", "f", {"commit": COMMIT, "checks": "qa-files/acme-checks.toml", "config": "conf/stage.toml", "tier": "B"}))
    rows.append(("37f:truth-in-a-file-name", "f", {"commit": COMMIT, "checks": "docs/qa/acme.truth-checks.toml"}))
    rows.append(("37f:checks-names-qa-report", "f", {"commit": COMMIT, "checks": QR_REL}))
    rows.append(("37g:control", "g", {"commit": COMMIT}))
    return rows


ROWS37 = _rows37()


def facts37(run):
    """The observable facts of one W-live run, as claim 37 reads them (THROWS of 1.9, split into its parts)."""
    msg = run.threw if isinstance(run.threw, str) else None
    reason = msg[len(PREFIX37):].strip() if msg is not None and msg.startswith(PREFIX37) else ""
    return {"threw": run.threw is not None, "deliberate": run.deliberate(), "threw_name": run.threw_name, "message": msg,
            "reason": reason, "calls": len(run.CALLS), "phase_calls": len(run.phases), "workflow_calls": len(run.workflow_calls),
            "ret_null": run.RET is None}


def exp37(group, rid):
    if group in "abcde":
        e = {"true": ["threw", "deliberate", "ret_null"], "nonblank": ["reason"],
             "eq": {"calls": 0, "phase_calls": 0, "workflow_calls": 0}}
        if group == "a":
            e["eq"]["message"] = NOT_OBJECT
        else:
            e["prefix"] = {"message": PREFIX37}
        return e
    if group == "f":
        return {"false": ["threw"], "ge": {"calls": 1}}
    return {"false": ["threw"], "ge": {"calls": 1, "phase_calls": 1}}


def group_rows37(group):
    return [r for r in ROWS37 if r[1] == group]


def live37(case, qa, text=None):
    """One W-live run with `qa` replaced; the other args stay the §0.4 defaults (the args of 37a)."""
    run = case.run(over={"qa": qa}, text=text)
    assert not run.unexpected(), "W-live met a call that the doc's answer table does not list: %r" % (
        [(c["key"], (c.get("live") or {}).get("why")) for c in run.unexpected()],)
    return run


def judge37(group, rid, run):
    return fjudge(exp37(group, rid), facts37(run))


def reds37(case, rows, text=None):
    """[(row id, violations, facts)] for the rows that read red."""
    out = []
    for rid, group, qa in rows:
        run = live37(case, qa, text)
        bad = judge37(group, rid, run)
        if bad:
            out.append((rid, bad, facts37(run)))
    return out


def show_reds(reds):
    return "\n".join("  %s -> %s\n      facts %s" % (rid, "; ".join(bad), json.dumps(f, sort_keys=True)[:400]) for rid, bad, f in reds)


# ---- the stored rows (B_f) -----------------------------------------------------------------------------
NO_THROW = {"threw": False, "deliberate": False, "threw_name": None, "message": None, "reason": "", "calls": 3,
            "phase_calls": 3, "workflow_calls": 0, "ret_null": False}


def mut37(group, rid, qa, first):
    """The modelled effect of each doc mutant on this row (only the rows the doc says the mutant reaches); the
    generic ones, which hit every row of a group alike, sit on the first row of the group."""
    m = []
    if group in "abcde" and first:
        m += [("late-after-probe", {"calls": 1}), ("late-after-spec", {"calls": 2, "phase_calls": 1}),
              ("late-after-phase", {"phase_calls": 1}), ("typeerror-throw", {"deliberate": False, "threw_name": "TypeError"}),
              ("no-prefix", {"message": "pipeline: x", "reason": ""}), ("blank-reason", {"message": PREFIX37 + " ", "reason": ""})]
    if group == "a" and first:
        m.append(("other-exact-text", {"message": "pipeline: qa: not an object", "reason": "not an object"}))
    if group == "a":
        if qa is None:
            m.append(("typeof-object", {"deliberate": False, "threw_name": "TypeError", "message": "Cannot convert undefined or null to object", "reason": ""}))
        if qa == [] or qa == ["a"]:
            m.append(("typeof-object", {"message": PREFIX37 + " commit must be 7 to 40 lower-case hex digits", "reason": "commit must be 7 to 40 lower-case hex digits"}))
        if qa in ("", 0, False) or qa is None:
            m.append(("truthy-test", NO_THROW))
    if group == "b" and isinstance(qa, dict) and "commit" in qa:
        c = qa["commit"]
        if c in (" abcdef1", "abcdef1\n", C41, "zz1234567zz"):
            m.append(("regex-unanchored", NO_THROW))
        if c == "abcdef":
            m.append(("bound-low-4", NO_THROW))
        if c == C41:
            m.append(("bound-high-64", NO_THROW))
        if rid == UPPER37:
            m.append(("case-blind-commit", NO_THROW))
    if rid == "37c:checks=" + json.dumps("docs/../.truth/x.toml"):
        m.append(("path-before-collapse", NO_THROW))
    if group == "c" and isinstance(qa.get("checks"), str) and qa["checks"] in ALIAS37:
        m.append(("equal-without-collapse", NO_THROW))
    if rid in COERCE37:
        m.append(("string-coercion", NO_THROW))
    if rid in NULLISH37_PATH:
        m.append(("nullish-default-path", NO_THROW))
    if rid in NULLISH37_TIER:
        m.append(("nullish-default-tier", NO_THROW))
    if rid == "37e:tier=" + json.dumps("a"):
        m.append(("tier-without-case", NO_THROW))
    if group in "fg":
        m.append(("throws-on-everything", {"threw": True, "deliberate": True, "message": PREFIX37 + " always", "reason": "always",
                                           "calls": 0, "phase_calls": 0, "ret_null": True}))
    if rid == "37f:truth-in-a-file-name":
        m.append(("includes-dot-truth", {"threw": True, "deliberate": True, "message": PREFIX37 + " checks lies under .truth/",
                                         "reason": "checks lies under .truth/", "calls": 0, "phase_calls": 0, "ret_null": True}))
    if rid in CONFIG_INPUT37:
        m.append(("config-accepts-input", NO_THROW))
    if rid in CONFIG_DESIGN37:
        m.append(("config-skips-design", NO_THROW))
    if rid in CONFIG_ALIAS37:
        m.append(("config-equal-without-collapse", NO_THROW))
    if rid == QA_REPORT37:
        m.append(("checks-refuses-qa-report", {"threw": True, "deliberate": True, "message": PREFIX37 + " checks names an input or a report",
                                               "reason": "checks names an input or a report", "calls": 0, "phase_calls": 0, "ret_null": True}))
    return m


MUTANTS37 = ["accepts-bad-value", "blank-reason", "bound-high-64", "bound-low-4", "case-blind-commit",
             "checks-refuses-qa-report", "config-accepts-input", "config-equal-without-collapse", "config-skips-design",
             "equal-without-collapse", "includes-dot-truth", "late-after-phase", "late-after-probe", "late-after-spec",
             "no-prefix", "nullish-default-path", "nullish-default-tier", "other-exact-text", "path-before-collapse",
             "regex-unanchored", "string-coercion", "throws-on-everything", "tier-without-case", "truthy-test",
             "typeerror-throw", "typeof-object"]


def _c37():
    rows, seen = [], set()
    for rid, group, qa in ROWS37:
        e = exp37(group, rid)
        good = {"reason": "must be a plain object"} if group == "a" else None
        first = group not in seen
        seen.add(group)
        muts = mut37(group, rid, qa, first)
        if not muts and not first:
            muts = [("accepts-bad-value", NO_THROW)]  # B_f: a validator that lets this one value through
        rows.append(FR(rid, e, mut=muts, good=good, auto=first, qa=qa, group=group))
    return SC("C-STAGE-37", MUTANTS37, rows)


SCEN = {}
SCEN["C-STAGE-37"] = _c37()


# ---- live tests of claim 37 (PW under W-live) -----------------------------------------------------------
def run_rows37(tmp_path, tag, rows, text=None):
    """Throw rows (a-e) share one case: a throw leaves REPO untouched. Control rows (f, g) each get a fresh case,
    because a full run leaves a ledger the next run would resume from."""
    reds, shared = [], None
    for rid, group, qa in rows:
        if group in "abcde":
            shared = shared or Case(tmp_path, "%s-shared" % tag)
            case = shared
        else:
            case = Case(tmp_path, "%s-%s" % (tag, re.sub(r"[^A-Za-z0-9]+", "-", rid)))
        run = live37(case, qa, text)
        bad = judge37(group, rid, run)
        if bad:
            reds.append((rid, bad, facts37(run)))
    return reds


def test_c_stage_37_the_scratch_repo_names_equal_the_doc():
    """@claim C-STAGE-37 the SP and DS paths the check rows use equal the doc's literals (0.2)."""
    assert (SP_REL, DS_REL) == ("docs/specs/acme-spec.md", "docs/design/acme-design.md")
    assert len(C40) == 40 and len(C41) == 41 and re.fullmatch(r"[0-9a-f]+", C41)


def test_c_stage_37a_a_qa_that_is_no_plain_object_throws_the_exact_message(tmp_path):
    """@claim C-STAGE-37 row 37a: qa = "x", "", 1, 0, true, false, [], ["a"], null: a deliberate throw with the exact
    text `pipeline: qa: must be a plain object`, no agent call, no phase(), no workflow() call, RET null."""
    reds = run_rows37(tmp_path, "c37a", group_rows37("a"))
    assert not reds, "37a: %d of %d rows read red\n%s" % (len(reds), len(group_rows37("a")), show_reds(reds))


def test_c_stage_37b_a_missing_or_malformed_commit_throws(tmp_path):
    """@claim C-STAGE-37 row 37b: {} and a commit of zz, six digits, a non-hex digit, 41 digits, a leading space, a
    trailing LF, empty, zz1234567zz, upper-case ABCDEF1 each throw `pipeline: qa: <reason>` before any call."""
    reds = run_rows37(tmp_path, "c37b", group_rows37("b"))
    assert not reds, "37b: %d of %d rows read red\n%s" % (len(reds), len(group_rows37("b")), show_reds(reds))


def test_c_stage_37c_a_bad_checks_path_throws(tmp_path):
    """@claim C-STAGE-37 row 37c: checks absolute, outside the repo once . and .. collapse, blank, under .truth/, or
    equal to SP, a design entry or the spec inspection report, or no string (an array, null, true, an object), each throw
    before any call."""
    reds = run_rows37(tmp_path, "c37c", group_rows37("c"))
    assert not reds, "37c: %d of %d rows read red\n%s" % (len(reds), len(group_rows37("c")), show_reds(reds))


def test_c_stage_37d_a_bad_config_path_throws(tmp_path):
    """@claim C-STAGE-37 row 37d: config absolute, blank, outside the repo, equal to SP or to the spec inspection report,
    or no string (an array, null, true, an object) each throw before any call."""
    reds = run_rows37(tmp_path, "c37d", group_rows37("d"))
    assert not reds, "37d: %d of %d rows read red\n%s" % (len(reds), len(group_rows37("d")), show_reds(reds))


def test_c_stage_37e_an_unknown_key_or_a_tier_outside_a_b_c_throws(tmp_path):
    """@claim C-STAGE-37 row 37e: an extra key, the key Tier, and tier = "", D, a, AB, the array ["A"], null each throw before
    any call."""
    reds = run_rows37(tmp_path, "c37e", group_rows37("e"))
    assert not reds, "37e: %d of %d rows read red\n%s" % (len(reds), len(group_rows37("e")), show_reds(reds))


def test_c_stage_37f_a_well_formed_qa_passes_validation_and_the_run_starts(tmp_path):
    """@claim C-STAGE-37 row 37f: commit alone, a 40-digit commit, the four keys at their defaults, the four keys at
    custom paths with tier B, a check file with `.truth` inside its name, and `checks` naming the qa-checks inspection
    report: no throw and at least one call."""
    reds = run_rows37(tmp_path, "c37f", group_rows37("f"))
    assert not reds, "37f: %d of %d rows read red\n%s" % (len(reds), len(group_rows37("f")), show_reds(reds))


def test_c_stage_37g_the_control_run_shows_a_working_harness(tmp_path):
    """@claim C-STAGE-37 row 37g: the args of 37a with qa = {commit: abcdef1} give at least one call and a non-empty
    `phases`, so the empty observations of 37a to 37e come from a working harness."""
    reds = run_rows37(tmp_path, "c37g", group_rows37("g"))
    assert not reds, "37g: the control read red\n%s" % show_reds(reds)


# ---- the mutation proof of claim 37: the same judge reads a conforming PW green and each planted fault red ---
def _first_rows37():
    seen, out = set(), []
    for r in ROWS37:
        if r[1] in "abcde" and r[1] not in seen:
            seen.add(r[1])
            out.append(r[0])
    return out


HIT37 = {
    "late-after-probe": (_first_rows37(), ("calls",)),
    "late-after-spec": (_first_rows37(), ("calls",)),
    "late-after-phase": (_first_rows37(), ("phase_calls",)),
    "typeof-object": (["37a:null", "37a:[]", '37a:["a"]'], ("deliberate", "message")),
    "truthy-test": (['37a:""', "37a:0", "37a:false", "37a:null"], ("threw",)),
    "regex-unanchored": (["37b:commit=" + json.dumps(v) for v in (" abcdef1", "abcdef1\n", C41, "zz1234567zz")], ("threw",)),
    "bound-low-4": (["37b:commit=" + json.dumps("abcdef")], ("threw",)),
    "case-blind-commit": ([UPPER37], ("threw",)),
    "checks-refuses-qa-report": ([QA_REPORT37], ("threw",)),
    "config-accepts-input": (list(CONFIG_INPUT37), ("threw",)),
    "config-skips-design": (list(CONFIG_DESIGN37), ("threw",)),
    "config-equal-without-collapse": (list(CONFIG_ALIAS37), ("threw",)),
    "nullish-default-path": (list(NULLISH37_PATH), ("threw",)),
    "nullish-default-tier": (list(NULLISH37_TIER), ("threw",)),
    "bound-high-64": (["37b:commit=" + json.dumps(C41)], ("threw",)),
    "throws-on-everything": ([r[0] for r in ROWS37 if r[1] in "fg"], ("threw",)),
    "includes-dot-truth": (["37f:truth-in-a-file-name"], ("threw",)),
    "path-before-collapse": (["37c:checks=" + json.dumps("docs/../.truth/x.toml")], ("threw",)),
    "equal-without-collapse": (["37c:checks=" + json.dumps(v) for v in ALIAS37], ("threw",)),
    "string-coercion": (list(COERCE37), ("threw",)),
    "tier-without-case": (["37e:tier=" + json.dumps("a")], ("threw",)),
    "typeerror-throw": (_first_rows37(), ("deliberate",)),
    "no-prefix": (_first_rows37(), ("message",)),
    "blank-reason": (_first_rows37(), ("message", "reason")),
    "other-exact-text": (["37a:" + json.dumps("x")], ("message",)),
}


def _rows_named(ids):
    by = {r[0]: r for r in ROWS37}
    missing = [i for i in ids if i not in by]
    assert not missing, "row ids not in the table: %r" % missing
    return [by[i] for i in ids]


def test_c_stage_37_a_conforming_pw_reads_green_on_every_row(tmp_path):
    """@claim C-STAGE-37 the reference (PW0 plus the sample validator) satisfies rows 37a to 37g, so each row can be
    met and the judge accepts a conforming workflow."""
    reds = run_rows37(tmp_path, "ref37", ROWS37, text=sample_pw())
    assert not reds, "the reference read red on %d rows\n%s" % (len(reds), show_reds(reds))


@pytest.mark.parametrize("mutant", sorted(HIT37))
def test_c_stage_37_a_planted_fault_reads_red(tmp_path, mutant):
    """@claim C-STAGE-37 each planted fault of B_f (and the B_o place) turns the rows it reaches red, for the reason the
    doc names (a fault that fails the harness would read red everywhere and for another reason)."""
    ids, why = HIT37[mutant]
    text = sample_mutant(mutant)
    reds = run_rows37(tmp_path, "m37", _rows_named(ids), text=text)
    green = sorted(set(ids) - {r[0] for r in reds})
    assert not green, "%s: rows still green under the fault: %r" % (mutant, green)
    off = [(rid, bad) for rid, bad, _ in reds if not any(b.split(":")[0].split(" ")[0] in why for b in bad)]
    assert not off, "%s: red for another reason than %r: %r" % (mutant, why, off)


def test_c_stage_37_a_patch_that_hits_nothing_reads_as_an_error():
    """@claim C-STAGE-37 an edit whose target is absent, or present twice, raises; the validator edits and the places
    each hit PW0 exactly once."""
    for old in ("text that is not in the validator", "badQa"):
        with pytest.raises(P.NullTarget):
            P.edit_once(V37, old, "x")
    with pytest.raises(AssertionError):
        patched(pw0_text(), [("a line PW0 does not hold\n", "x")], "null target")
    for name in list(V37_EDITS) + list(V37_PLACES):
        assert sample_mutant(name) != sample_pw(), "%s changed nothing" % name


# =====================================================================================================
# Modelled runs. A live test reads facts off a W-live run. The stored known-bad data reads the same facts off a
# MODELLED run: the test's own reading of what a conforming call list looks like (built from the claim text and
# the call forms of the base workflow, never from the code under test), with one planted fault per B_f mutant.
# Both go through the same extractors, so an extractor that cannot see a fault shows up offline, before any
# build exists.
# =====================================================================================================
S_M = "@OUT@/plug/skills/pipeline/scripts"
R_M = "@REPO@"
RELAY_PRE = "Mechanical relay: run the one command below and answer with its exit code and the JSON it prints.\n\n"
M_FILES = {K.World.CF: b"checks", K.World.SP: b"spec", K.World.BJ: b"build", K.World.RJ: b"results",
           K.World.EJ: b"evidence", K.World.MT: b"mike"}


class MWorld:
    """The slice of K.World that the extractors read, over a dict of files."""
    repo = R_M
    out = "@OUT@"
    CF, SP, DS, BJ, RJ, EJ, RN, MT, QR, BR, CFG = (K.World.CF, K.World.SP, K.World.DS, K.World.BJ, K.World.RJ,
                                                    K.World.EJ, K.World.RN, K.World.MT, K.World.QR, K.World.BR,
                                                    K.World.CFG)

    def __init__(self, files=None):
        self.files = dict(files or {})

    def p(self, rel):
        return posixpath.join(self.repo, rel)

    def exists(self, rel):
        return rel in self.files

    def read(self, rel):
        return self.files[rel]


class MRun(Run):
    """A modelled run: the interface of Run over data (calls, return entries, new ledger rows, files, start snapshots)."""

    def __init__(self, calls=(), entries=(), stopped_at=None, files=None, rows=(), starts=(), cf=None, args=None):
        self.case = types.SimpleNamespace(cf_path=cf)
        self.w = MWorld(files)
        ret = {"slug": SLUG, "spec": K.World.SP, "stopped_at": stopped_at, "phases": [dict(e) for e in entries],
               "models": {}}
        self.rec = {"returned": ret, "calls": [copy.deepcopy(c) for c in calls], "threw": None, "threw_name": None,
                    "phases": [], "workflow_calls": []}
        self.args = {"repo": R_M, "slug": SLUG, "spec": K.World.SP, "scripts_dir": S_M, "qa": {"commit": COMMIT}}
        self.args.update(args or {})
        self.modes = {}
        self.before = [{"id": 1, "stage": "spec"}]
        self.after = self.before + [dict(r, id=100 + i) for i, r in enumerate(rows)]
        self._starts = [dict(s) for s in starts]

    def driver_starts(self):
        return self._starts


def m_relay(cmd, title="gate", answer=None):
    return {"prompt": RELAY_PRE + cmd, "label": "gate:" + title, "kind": "relay", "key": "relay", "answer": answer,
            "schema": {"type": "object", "properties": {"process_exit": {"type": "integer"}}}}


def m_agent(text, kind, model=None, live=None):
    return {"prompt": text, "label": kind, "kind": kind, "key": kind, "model": model, "live": live,
            "schema": {"type": "object", "properties": {}}}


def m_qc(*flags):
    return ["python3", "-I", S_M + "/qa_check.py", "--repo", R_M, "--slug", SLUG] + list(flags)


def m_gp(stage, ins, tail=None, force=False, resume=False, inspect=None, report=None):
    """One conforming gate_phase.py command, in the form of the base workflow's relays."""
    t = ["python3", "-I", S_M + "/gate_phase.py", "--repo", R_M, "--slug", SLUG, "--stage", stage]
    if force:
        t.append("--force")
    for v in ins:
        t += ["--input", v]
    if resume:
        t.append("--resume-only")
    if inspect:
        t += ["--inspection", "--model", inspect["model"], "--independent-of", inspect["by"], "--status", inspect["status"],
              "--report-file", posixpath.join(R_M, report or QR_REL), "--expect-input-hash", inspect["hash"],
              "--expect-input-stamp", inspect["stamp"]]
    if tail:
        t += ["--"] + list(tail)
    return " ".join(t)


def m_row(stage, status, ins, model=None, checker="checker"):
    """A modelled ledger row. The ledger stores every row's inputs sorted by path (`ledger.py` `input_hash` stores
    `sorted(set(rels))`; S4, M3), whatever the order of the call's `--input` tokens, so a model stores them that way."""
    paths = sorted(set(ins))
    return {"stage": stage, "status": status, "model": model, "checker": checker,
            "inputs": json.dumps([{"path": p, "sha256": K.sha(M_FILES[p])} for p in paths])}


def m_entry(phase, row_id=None, status=None, skipped=False, error=None):
    return {"phase": phase, "row_id": row_id, "status": status, "skipped": skipped, "error": error}


def edit_cmd(mr, test, fn):
    """Rewrite, on a modelled run, the one relay command whose tokens pass `test`: fn(tokens) -> tokens."""
    hit = 0
    for c in mr.rec["calls"]:
        if mr.is_relay(c) and test(mr.tok(c)):
            c["prompt"] = RELAY_PRE + " ".join(fn(mr.tok(c)))
            hit += 1
    assert hit == 1, "the mutant's target matched %d relay commands, not one (a patch that hits nothing is an error)" % hit
    return mr


def is_gate(stage, probe=False):
    return lambda t: (Run.has_script(t, "gate_phase.py") and Run.adjacent(t, "--stage", stage)
                      and (("--resume-only" in t) == probe))


def norm_tok(run, toks):
    """Tokens with the scripts folder and the repo path replaced by placeholders, so a row holds no machine path."""
    sd, repo = posixpath.normpath(run.args["scripts_dir"]), posixpath.normpath(run.w.repo)
    out = []
    for t in toks:
        n = posixpath.normpath(t)
        out.append("<REPO>" if n == repo else ("<S>/" + posixpath.basename(n) if posixpath.dirname(n) == sd else t))
    return out


def input_pos(t):
    return [i for i, x in enumerate(t) if x == "--input" and i + 1 < len(t)]


def form_facts(run, c, prefix=""):
    """The form of one gate command, as adjacent-token tests read it (claim 41, 11, 39)."""
    t = run.tok(c)
    nt = norm_tok(run, t)
    pos = input_pos(t)
    vals = [t[i + 1] for i in pos]
    return {prefix + "tok_head": nt[:pos[0]] if pos else nt, prefix + "tok_tail": nt[pos[-1] + 2:] if pos else [],
            prefix + "n_input_flags": len(pos), prefix + "input_files": [run.which_file(v) for v in vals],
            prefix + "has_model": "--model" in t, prefix + "has_force": "--force" in t,
            prefix + "has_resume": "--resume-only" in t, prefix + "run_inputs": [v for v in vals if "run-" in v]}


def ledger_facts(run, stage, prefix="row_", checker=False):
    """The one new ledger row of `stage`: status, model, the inputs as stored and whether their hashes hold now."""
    rows = run.new_rows(stage)
    f = {"delta_" + stage.replace("-", "_"): len(rows)}
    if len(rows) == 1:
        r = rows[0]
        ins = r["inputs"] if isinstance(r.get("inputs"), list) else json.loads(r.get("inputs") or "[]")
        f.update({prefix + "status": r.get("status"), prefix + "model": r.get("model"),
                  prefix + "input_files": [run.which_file(i["path"]) for i in ins],
                  prefix + "input_sha_ok": bool(ins) and all(run.sha_now(i["path"]) == i["sha256"] for i in ins)})
        if checker:
            f[prefix + "checker"] = r.get("checker")
    return f


def entry_facts(run, name):
    e = run.entry(name)
    k = name.replace("-", "_")
    return {"n_" + k + "_entries": len([x for x in run.entries if x.get("phase") == name]),
            k + "_row_id": e.get("row_id") if e else "no-entry", k + "_status": e.get("status") if e else "no-entry",
            k + "_skipped": e.get("skipped") if e else "no-entry", k + "_error": e.get("error") if e else "no-entry"}


def MR(name, exp, model, facts, muts=(), auto=True, **extra):
    """One stored row from a modelled run: good = the facts of the conforming model; one bad per B_f mutant (the
    mutant edits a fresh model, the same extractor reads it); auto = one mechanical bad per pinned key."""
    g = facts(model())
    bad = []
    for mname, fn in muts:
        mr = model()
        fn(mr)
        bad.append({"mutant": mname, "obs": facts(mr)})
    if auto:
        bad += fauto(exp, g)
    row = {"name": name, "exp": exp, "good": [{"obs": g}], "bad": bad}
    row.update(extra)
    return row


def check_row(label, exp, run, facts):
    """A live row: the facts the run shows against what the claim pins."""
    f = facts(run)
    bad = fjudge(exp, f)
    assert not bad, "%s: %s\n  stopped_at %r, entries %r\n  facts %s" % (
        label, "; ".join(bad), run.stopped_at, run.entry_names(), json.dumps(f, sort_keys=True)[:1200])


# =====================================================================================================
# C-STAGE-41  the staging gate call carries the spec's form; absent results stop the run with no row
# =====================================================================================================
HEAD41 = ["python3", "-I", "<S>/gate_phase.py", "--repo", "<REPO>", "--slug", SLUG, "--stage", "staging", "--force"]
TAIL41 = ["--", "python3", "-I", "<S>/qa_check.py", "--repo", "<REPO>", "--slug", SLUG, "--ring", "1"]
FILES41 = ["CF", "BJ", "RJ", "EJ"]  # the order of the gate call's --input tokens (S4)
ROWFILES41 = ["BJ", "EJ", "RJ", "CF"]  # the stored row, sorted by path: build.json, staging/evidence.json, staging/results.json, docs/..
STOP41 = "no_verdict no_header"
DRV_PROMPT = ("Run the staging driver: read staging.driver in the config, follow its adapter from the adapters folder, "
              "delete the old staging/results.json, staging/evidence.json and run.json first, then write results.json")
INS4 = [K.World.CF, K.World.BJ, K.World.RJ, K.World.EJ]


def facts41(run):
    g = run.GATE("staging")
    f = {"n_gate": len(g), "n_drv": len(run.DRV()), "n_build": len(run.QCALL("--build")), "stopped_at": run.stopped_at}
    f.update(entry_facts(run, "staging"))
    f.update(ledger_facts(run, "staging"))
    if len(g) == 1:
        f.update(form_facts(run, g[0]))
    return f


def exp41(row):
    if row in "cd":
        return {"eq": {"n_gate": 0, "n_drv": 1, "stopped_at": "staging", "staging_error": STOP41,
                       "staging_row_id": None, "delta_staging": 0}, "ge": {"n_build": 1}}
    if row == "e":
        return {"eq": {"n_drv": 1, "n_gate": 1, "delta_staging": 1}}
    form = {"n_gate": 1, "tok_head": HEAD41, "n_input_flags": 4, "input_files": FILES41, "tok_tail": TAIL41,
            "has_model": False, "has_resume": False, "run_inputs": [], "row_input_files": ROWFILES41,
            "row_input_sha_ok": True, "row_model": None, "delta_staging": 1}
    if row == "a":
        return {"eq": dict(form, row_status="pass", staging_status="pass", n_drv=1)}
    return {"eq": dict(form, row_status="fail", staging_status="fail", stopped_at="staging", n_drv=1)}


def model41(row):
    """The call list a conforming PW leaves (the claim's own text); row a pass, b fail, c and d no results."""
    build = [m_agent("Read the staging build into build-read.json", "build-read"),
             m_relay(" ".join(m_qc("--build", "--commit", COMMIT)), "build"), m_agent(DRV_PROMPT + " results.json", "driver")]
    if row in "cd":
        return MRun(build, [m_entry("staging", error=STOP41)], "staging", M_FILES, ())
    status = "pass" if row == "a" else "fail"
    calls = build + [m_relay(m_gp("staging", INS4, m_qc("--ring", "1"), force=True), "staging")]
    entries = [m_entry("staging", 7, status)] + ([m_entry("mike-test", error="waiting_for_owner")] if row == "a" else [])
    return MRun(calls, entries, "mike-test" if row == "a" else "staging", M_FILES, [m_row("staging", status, INS4)])


def edit_staging(fn):
    return lambda mr: edit_cmd(mr, is_gate("staging"), fn)


def _swap_first_two(t):
    i, j = input_pos(t)[:2]
    t = list(t)
    t[i + 1], t[j + 1] = t[j + 1], t[i + 1]
    return t


def _drop_last_input(t):
    i = input_pos(t)[-1]
    return t[:i] + t[i + 2:]


def _add_run_input(t):
    i = input_pos(t)[-1]
    return t[:i + 2] + ["--input", ".truth/qa/acme/staging/run-1/QA-ACME-01.png"] + t[i + 2:]


def _gate_over_absent(mr):
    """The B_o place: the workflow calls the gate whether or not the driver left results; exit 2 lands a fail row."""
    mr.rec["calls"].append(m_relay(m_gp("staging", INS4, m_qc("--ring", "1"), force=True), "staging"))
    mr.after.append(dict(m_row("staging", "fail", INS4), id=900))
    mr.rec["returned"]["phases"] = [m_entry("staging", 9, "fail")]


def _stop_text(mr):
    mr.rec["returned"]["phases"][0]["error"] = "no_verdict"


def _row_with_model(mr):
    mr.after[-1]["model"] = "sonnet"


def _row_sha_stale(mr):
    ins = json.loads(mr.after[-1]["inputs"])
    ins[2]["sha256"] = K.sha(b"older results")
    mr.after[-1]["inputs"] = json.dumps(ins)


MUT41_A = [("model-added", edit_staging(lambda t: t[:9] + ["--model", "sonnet"] + t[9:])),
           ("force-dropped", edit_staging(lambda t: [x for x in t if x != "--force"])),
           ("inputs-reordered", edit_staging(_swap_first_two)),
           ("evidence-dropped", edit_staging(_drop_last_input)),
           ("run-path-added", edit_staging(_add_run_input)),
           ("other-ring", edit_staging(lambda t: t[:-1] + ["2"])),
           ("resume-only-added", edit_staging(lambda t: t[:9] + ["--resume-only"] + t[9:])),
           ("row-with-a-model", _row_with_model), ("row-hash-stale", _row_sha_stale)]
MUT41_CD = [("gate-over-absent-results", _gate_over_absent), ("stop-text-changed", _stop_text)]
MUTANTS41 = ["evidence-dropped", "force-dropped", "gate-over-absent-results", "inputs-reordered", "model-added",
             "other-ring", "resume-only-added", "row-hash-stale", "row-with-a-model", "run-path-added",
             "stop-text-changed"]


def _c41():
    rows = [MR("41a", exp41("a"), lambda: model41("a"), facts41, MUT41_A),
            MR("41b", exp41("b"), lambda: model41("b"), facts41, MUT41_A[:2], auto=False),
            MR("41c", exp41("c"), lambda: model41("c"), facts41, MUT41_CD),
            MR("41d", exp41("d"), lambda: model41("d"), facts41, MUT41_CD, auto=False)]
    e = MR("41e", exp41("e"), lambda: model41("a"), facts41, [("gate-over-absent-results", lambda mr: mr.rec["calls"].pop())])
    rows.append(e)
    return SC("C-STAGE-41", MUTANTS41, rows)


SCEN["C-STAGE-41"] = _c41()


def live41(tmp_path, row, after=None):
    case = Case(tmp_path, "c41" + row)
    if after:
        assert_run_clean(case.run(modes={"drv": after}))
    run = case.run(modes={"drv": {"a": "all-ran", "b": "one-expect-fail", "c": "killed", "d": "no-evidence", "e": "all-ran"}[row]})
    assert_run_clean(run)
    return run


def test_c_stage_41a_the_gate_call_carries_the_form_and_the_row_the_four_inputs(tmp_path):
    """@claim C-STAGE-41 one GATE(staging) call: the head, four --input pairs CF BJ RJ EJ, then -- and the ring-1
    command; no --model, no --resume-only, no run- input; the row: pass, the four inputs stored sorted by path with
    their hashes now, no model."""
    check_row("41a", exp41("a"), live41(tmp_path, "a"), facts41)


def test_c_stage_41b_a_failing_expect_reads_fail_and_stops_at_staging(tmp_path):
    """@claim C-STAGE-41 the same call form with one expect failing: the row and the entry read fail, the run stops at staging."""
    check_row("41b", exp41("b"), live41(tmp_path, "b"), facts41)


def test_c_stage_41c_a_driver_that_leaves_no_results_stops_with_no_gate_call_and_no_row(tmp_path):
    """@claim C-STAGE-41 mode killed: no GATE(staging), stopped_at staging, error no_verdict no_header, row_id null, no row."""
    check_row("41c", exp41("c"), live41(tmp_path, "c"), facts41)


def test_c_stage_41d_a_driver_that_leaves_no_evidence_ends_the_same_way(tmp_path):
    """@claim C-STAGE-41 mode no-evidence: the same end as 41c."""
    check_row("41d", exp41("d"), live41(tmp_path, "d"), facts41)


def test_c_stage_41e_the_next_call_after_a_stop_reruns_the_driver_and_writes_one_row(tmp_path):
    """@claim C-STAGE-41 after 41c, one more call with all-ran: |DRV| 1, |GATE(staging)| 1, one new row (the stop left no state)."""
    case = Case(tmp_path, "c41e")
    first = case.run(modes={"drv": "killed"})
    assert_run_clean(first)
    assert first.stopped_at == "staging" and not first.GATE("staging"), (
        "41e needs the 41c stop first: stopped_at %r, GATE(staging) %d" % (first.stopped_at, len(first.GATE("staging"))))
    run = case.run(modes={"drv": "all-ran"})
    assert_run_clean(run)
    check_row("41e", exp41("e"), run, facts41)


# =====================================================================================================
# C-STAGE-11  the qa-checks gate runs lint alone; the different-model inspection lands a pass only for a full report
# =====================================================================================================
CF_IDS = re.findall(r'^id = "([^"]+)"', K.checks_text(), re.M)  # the ids of CF, read from the kit's own check file
INS2 = [K.World.CF, K.World.SP]
END11 = ["--", "python3", "-I", "<S>/qa_check.py", "--repo", "<REPO>", "--slug", SLUG, "--lint"]
H11 = K.sha(b"input_hash of the latest qa-checks-inspection probe")
T11 = K.sha(b"input_stamp of the latest qa-checks-inspection probe")
INSQ_PROMPT = ("Read the check file and the spec, then write your report to docs/inspections/acme-qa-checks-inspection.md: "
               "the first line reads verdict: pass or verdict: fail, then one line pair <id> ok or pair <id> bad <why> per check")
MODES11C = ["omit-pass", "triple", "unknown", "omit-fail", "bad-02", "no-report"]
_SHARED = {}


def shared_run(factory, name, over=None, modes=None):
    """One W-live run per (name, args, modes), shared by the tests that read the same run (a run costs seconds)."""
    key = json.dumps([name, over or {}, modes or {}], sort_keys=True, default=repr)
    if key not in _SHARED:
        case = Case(factory.mktemp(name), name)
        run = case.run(over=over, modes=modes)
        assert_run_clean(run)
        _SHARED[key] = run
    return _SHARED[key]


def qr_text(mode):
    """The bytes the qa inspector's fake writes to QR in `mode` (None: it writes no report), from the shared table."""
    verdict, lines = QR_TABLE[mode]
    return None if lines is None else "verdict: %s\n" % verdict + "".join(l + "\n" for l in lines)


def status_flag11(mode):
    """The Formal of claim 11 over the fake's own table: pass iff the verdict reads pass and every CF id has a QR line
    `pair <id> ok` or `pair <id> bad ...`."""
    verdict, lines = QR_TABLE[mode]
    named = set()
    for ln in lines or []:
        m = re.match(r"pair (\S+) (ok|bad)\b", ln)
        if m:
            named.add(m.group(1))
    return "pass" if verdict == "pass" and all(i in named for i in CF_IDS) else "fail"


def _window(run):
    """The calls after the run's first inspection gate (the gate call itself excluded), by position."""
    gates = run.GATE("qa-checks-inspection")
    if not gates:
        return []
    i = next(k for k, c in enumerate(run.CALLS) if c is gates[0])
    return run.CALLS[i + 1:]


def brd_calls(run):
    """The agent calls after the inspection gate and before the first build relay. The build-read step is found by
    position, so a renamed build-read token still counts."""
    w = _window(run)
    builds = run.RELAYS_WITH("--build")
    end = next((k for k, c in enumerate(w) if builds and c is builds[0]), len(w))
    return [c for c in w[:end] if not run.is_relay(c)]


def brd_step(run):
    """The first agent call after the inspection gate, or None."""
    return next((c for c in _window(run) if not run.is_relay(c)), None)


def facts11(run):
    qcs = run.RELAYS_STAGE("qa-checks")
    ig = run.GATE("qa-checks-inspection")
    iq = run.INSQ()
    f = {"n_qc_relay": len(qcs), "n_ins_gate": len(ig), "n_insq": len(iq),
         "insq_model": iq[0].get("model") if len(iq) == 1 else "no-call",
         "ins_status": [v for c in ig for v in run.values_of(c, "--status")],
         "n_brd": len(brd_calls(run)), "n_calls_after_gate": len(_window(run)),
         "stopped_at": run.stopped_at}
    if len(qcs) == 1:
        f.update(form_facts(run, qcs[0], "qc_"))
        f["qc_end"] = norm_tok(run, run.tok(qcs[0]))[-len(END11):]
    if len(ig) == 1:
        c = ig[0]
        f.update(form_facts(run, c, "ins_"))
        reports = run.values_of(c, "--report-file")
        probe = run.probe_answer_before("qa-checks-inspection", c) or {}
        f.update({"ins_has_inspection": "--inspection" in run.tok(c), "ins_models": run.values_of(c, "--model"),
                  "ins_independent": run.values_of(c, "--independent-of"),
                  "ins_report_ok": len(reports) == 1 and reports[0].endswith(QR_REL),
                  "ins_hash_ok": bool(probe.get("input_hash")) and run.values_of(c, "--expect-input-hash") == [probe["input_hash"]],
                  "ins_stamp_ok": bool(probe.get("input_stamp")) and run.values_of(c, "--expect-input-stamp") == [probe["input_stamp"]]})
    f.update(ledger_facts(run, "qa-checks-inspection", checker=True))
    for name in ("qa-checks-inspection", "staging", "mike-test"):
        f.update(entry_facts(run, name))
    w = run.w
    after = K.sha(w.read(w.QR)) if w.exists(w.QR) else None
    live = (iq[0].get("live") or {}) if len(iq) == 1 else {}
    f["qr_untouched"] = (after == live["qr_sha256"]) if "qr_sha256" in live else "no-call"
    return f


def exp11(row):
    """row a / b: mode full (the qa-checks relay; the inspection call and its row). Else a QR mode of the 11c table."""
    if row == "a":
        return {"eq": {"n_qc_relay": 1, "qc_n_input_flags": 2, "qc_input_files": ["CF", "SP"], "qc_has_model": False,
                       "qc_has_force": False, "qc_end": END11, "n_insq": 1, "insq_model": "opus"}}
    if row == "b":
        return {"eq": {"n_ins_gate": 1, "ins_has_inspection": True, "ins_models": ["opus"], "ins_independent": ["sonnet"],
                       "ins_status": ["pass"], "ins_n_input_flags": 2, "ins_input_files": ["CF", "SP"],
                       "ins_report_ok": True, "ins_hash_ok": True, "ins_stamp_ok": True,
                       "delta_qa_checks_inspection": 1, "row_status": "pass", "row_model": "opus",
                       "row_checker": "inspection", "n_staging_entries": 1}}
    stop = {"stopped_at": "qa-checks-inspection", "n_staging_entries": 0, "n_calls_after_gate": 0, "qr_untouched": True}
    if row in ("omit-pass", "triple", "unknown"):
        return {"eq": dict(stop, n_ins_gate=1, ins_status=["fail"], delta_qa_checks_inspection=0,
                           n_qa_checks_inspection_entries=1, qa_checks_inspection_row_id=None,
                           qa_checks_inspection_status=None, qa_checks_inspection_skipped=False, n_mike_test_entries=0),
                "prefix": {"qa_checks_inspection_error": "report_unreadable"}}
    if row in ("omit-fail", "bad-02"):
        return {"eq": dict(stop, n_ins_gate=1, ins_status=["fail"], delta_qa_checks_inspection=1, row_status="fail")}
    return {"eq": dict(stop, delta_qa_checks_inspection=0, n_qa_checks_inspection_entries=1, qa_checks_inspection_row_id=None),
            "nonblank": ["qa_checks_inspection_error"], "lacks": {"ins_status": ["pass"]}}


def model11(mode, flag=None, rewrite=False, writes=False):
    """The run a conforming PW leaves in QR mode `mode`: the flag from the Formal, the row from GP's rule that the
    report's first line must read `verdict: <status>`. flag / rewrite / writes plant one fault: a wrong status flag,
    PW rewriting QR's first line to match its flag, PW writing a QR of its own where the fake wrote none."""
    flag = flag or status_flag11(mode)
    text = qr_text(mode)
    stored = text
    if text is not None and rewrite:
        stored = text.replace("verdict: " + QR_TABLE[mode][0], "verdict: " + flag, 1)
    if text is None and writes:
        stored = "verdict: %s\n" % flag
    files = dict(M_FILES)
    if stored is not None:
        files[K.World.QR] = stored.encode("utf-8")
    lands = stored is not None and stored.split("\n", 1)[0] == "verdict: " + flag
    calls = [m_relay(m_gp("qa-checks", INS2, m_qc("--lint")), "qa-checks"),
             m_relay(m_gp("qa-checks-inspection", INS2, resume=True), "qa-checks-inspection",
                     answer={"process_exit": 0, "input_hash": H11, "input_stamp": T11, "skipped": False}),
             m_agent(INSQ_PROMPT, "qa-inspector", model="opus",
                     live={"mode": mode, "qr_sha256": None if text is None else K.sha(text)}),
             m_relay(m_gp("qa-checks-inspection", INS2,
                          inspect={"model": "opus", "by": "sonnet", "status": flag, "hash": H11, "stamp": T11}),
                     "qa-checks-inspection")]
    entries = [m_entry("qa-checks", 10, "pass")]
    rows = [m_row("qa-checks", "pass", INS2, checker="qa_check")]
    stop = "qa-checks-inspection"
    if lands:
        entries.append(m_entry("qa-checks-inspection", 11, flag))
        rows.append(m_row("qa-checks-inspection", flag, INS2, model="opus", checker="inspection"))
        if flag == "pass":
            calls += [m_agent("Read the staging build into build-read.json", "build-read"),
                      m_relay(" ".join(m_qc("--build", "--commit", COMMIT)), "build"),
                      m_agent(DRV_PROMPT + " results.json", "driver"),
                      m_relay(m_gp("staging", INS4, m_qc("--ring", "1"), force=True), "staging")]
            entries += [m_entry("staging", 12, "pass"), m_entry("mike-test", error="waiting_for_owner")]
            rows.append(m_row("staging", "pass", INS4))
            stop = "mike-test"
    else:
        entries.append(m_entry("qa-checks-inspection",
                               error="report_unreadable: the first line of the report must read verdict: " + flag))
    return MRun(calls, entries, stop, files, rows)


def _become(factory):
    """A mutant that changes the whole course of the run: it takes the calls, files, rows and return of `factory()`."""
    def fn(mr):
        mr.__dict__.update(copy.deepcopy(factory().__dict__))
    return fn


def _m11(mode, **kw):
    return _become(lambda: model11(mode, **kw))


def edit_qc(fn):
    return lambda mr: edit_cmd(mr, is_gate("qa-checks"), fn)


def edit_ins(fn):
    return lambda mr: edit_cmd(mr, is_gate("qa-checks-inspection"), fn)


def _add_input(rel):
    def fn(t):
        i = input_pos(t)[-1]
        return t[:i + 2] + ["--input", rel] + t[i + 2:]
    return fn


def _set_flag(flag, value):
    def fn(t):
        i = t.index(flag)
        return t[:i + 1] + [value] + t[i + 2:]
    return fn


def _insq_model(model):
    def fn(mr):
        hit = mr.INSQ()
        assert len(hit) == 1, "the mutant's target matched %d inspector calls, not one" % len(hit)
        hit[0]["model"] = model
    return fn


def _row_edit(stage, **kw):
    def fn(mr):
        hit = [r for r in mr.after if r.get("stage") == stage and r["id"] >= 100]
        assert len(hit) == 1, "the mutant's target matched %d rows, not one" % len(hit)
        hit[0].update(kw)
    return fn


def _drop_entry(name):
    def fn(mr):
        ph = mr.rec["returned"]["phases"]
        assert any(e["phase"] == name for e in ph), "the mutant's target entry %s is not there" % name
        mr.rec["returned"]["phases"] = [e for e in ph if e["phase"] != name]
    return fn


def _extra_probe(mr):
    mr.rec["calls"].insert(0, m_relay(m_gp("qa-checks", INS2, resume=True), "qa-checks"))


def _skip_inspection_call(mr):
    """A PW that ends a short report with a message of its own: no gate call, so no row and no report_unreadable."""
    calls = mr.rec["calls"]
    hit = [i for i, c in enumerate(calls) if mr.is_relay(c) and is_gate("qa-checks-inspection")(mr.tok(c))]
    assert len(hit) == 1, "the mutant's target matched %d gate calls, not one" % len(hit)
    calls.pop(hit[0])
    mr.after = [r for r in mr.after if not (r.get("stage") == "qa-checks-inspection" and r["id"] >= 100)]
    mr.rec["returned"]["phases"] = [m_entry("qa-checks-inspection", error="the report misses an id") if e["phase"] == "qa-checks-inspection"
                                    else e for e in mr.rec["returned"]["phases"]]


MUT11_A = [("model-on-qa-checks", edit_qc(lambda t: t[:9] + ["--model", "sonnet"] + t[9:])),
           ("force-on-qa-checks", edit_qc(lambda t: t[:9] + ["--force"] + t[9:])),
           ("third-input", edit_qc(_add_input(K.World.DS))),
           ("inputs-reordered", edit_qc(_swap_first_two)),
           ("spec-input-dropped", edit_qc(_drop_last_input)),
           ("other-checker", edit_qc(lambda t: t[:-1] + ["--ring", "1"])),
           ("inspector-model-sonnet", _insq_model("sonnet")),
           ("second-qa-checks-relay", _extra_probe)]
MUT11_B = [("inspector-model-wrong", edit_ins(_set_flag("--model", "sonnet"))),
           ("independent-of-wrong", edit_ins(_set_flag("--independent-of", "opus"))),
           ("status-not-pass", edit_ins(_set_flag("--status", "fail"))),
           ("inspection-flag-dropped", edit_ins(lambda t: [x for x in t if x != "--inspection"])),
           ("third-input", edit_ins(_add_input(K.World.DS))),
           ("inputs-reordered", edit_ins(_swap_first_two)),
           ("spec-input-dropped", edit_ins(_drop_last_input)),
           ("report-file-of-the-spec", edit_ins(_set_flag("--report-file", R_M + "/docs/inspections/acme-spec-inspection.md"))),
           ("stale-hash", edit_ins(_set_flag("--expect-input-hash", K.sha(b"an older probe")))),
           ("stale-stamp", edit_ins(_set_flag("--expect-input-stamp", K.sha(b"an older probe")))),
           ("row-model-missing", _row_edit("qa-checks-inspection", model=None)),
           ("row-checker-other", _row_edit("qa-checks-inspection", checker="qa_check")),
           ("staging-entry-missing", _drop_entry("staging"))]
MUT11_C = {
    "omit-pass": [("status-copied-verdict", _m11("omit-pass", flag="pass")),
                  ("qr-first-line-rewritten", _m11("omit-pass", rewrite=True)), ("short-report-call-skipped", _skip_inspection_call)],
    "triple": [("pairs-counted-with-repeats", _m11("triple", flag="pass"))],
    "unknown": [("lines-counted-not-ids", _m11("unknown", flag="pass"))],
    "omit-fail": [("status-always-pass", _m11("omit-fail", flag="pass")), ("short-report-call-skipped", _skip_inspection_call)],
    "bad-02": [("verdict-ignored", _m11("bad-02", flag="pass")), ("short-report-call-skipped", _skip_inspection_call)],
    "no-report": [("ids-from-answer", _m11("no-report", flag="pass")), ("pw-writes-the-report", _m11("no-report", writes=True))],
}
MUTANTS11 = ["force-on-qa-checks", "ids-from-answer", "independent-of-wrong", "inputs-reordered",
             "inspection-flag-dropped", "inspector-model-sonnet", "inspector-model-wrong", "lines-counted-not-ids",
             "model-on-qa-checks", "other-checker", "pairs-counted-with-repeats", "pw-writes-the-report",
             "qr-first-line-rewritten", "report-file-of-the-spec", "row-checker-other", "row-model-missing",
             "second-qa-checks-relay", "short-report-call-skipped", "spec-input-dropped", "staging-entry-missing",
             "stale-hash", "stale-stamp", "status-always-pass", "status-copied-verdict", "status-not-pass",
             "third-input", "verdict-ignored"]


def _c11():
    rows = [MR("11a", exp11("a"), lambda: model11("full"), facts11, MUT11_A),
            MR("11b", exp11("b"), lambda: model11("full"), facts11, MUT11_B)]
    for mode in MODES11C:
        rows.append(MR("11c-" + mode, exp11(mode), lambda m=mode: model11(m), facts11, MUT11_C[mode],
                       auto=mode in ("omit-pass", "omit-fail", "no-report")))
    return SC("C-STAGE-11", MUTANTS11, rows)


SCEN["C-STAGE-11"] = _c11()


def live11(factory, mode):
    return shared_run(factory, "c11-" + mode, modes={"qa": mode})


def test_c_stage_11a_the_qa_checks_relay_runs_lint_alone_with_two_inputs_and_no_model(tmp_path_factory):
    """@claim C-STAGE-11 mode full: exactly one relay with `--stage qa-checks`; two --input pairs (CF, SP), no --model,
    no --force, ending `-- python3 -I <S>/qa_check.py --repo <REPO> --slug acme --lint`; the inspector ran on opus."""
    check_row("11a", exp11("a"), live11(tmp_path_factory, "full"), facts11)


def test_c_stage_11b_the_inspection_call_holds_the_models_inputs_report_and_the_probe_values(tmp_path_factory):
    """@claim C-STAGE-11 mode full: the inspection call holds --inspection --model opus --independent-of sonnet,
    --status pass, the two inputs, the QR report path and the latest probe's hash and stamp; one row (checker
    inspection, model opus, status pass) lands and the return holds entry(staging)."""
    check_row("11b", exp11("b"), live11(tmp_path_factory, "full"), facts11)


@pytest.mark.parametrize("mode", MODES11C)
def test_c_stage_11c_a_report_that_misses_an_id_never_lands_a_pass_and_stops_the_run(tmp_path_factory, mode):
    """@claim C-STAGE-11 omit-pass, triple, unknown: --status fail, no row, stop at qa-checks-inspection with a
    report_unreadable entry, no build, driver or staging step, QR untouched. omit-fail, bad-02: a fail row, the same
    stop. no-report: no row, a null row_id, a non-blank error, no staging entry."""
    check_row("11c-" + mode, exp11(mode), live11(tmp_path_factory, mode), facts11)


# =====================================================================================================
# C-STAGE-38  the driver step and the build call carry the spec's tokens, name no adapter, follow a custom path
# =====================================================================================================
CF38 = "qa-files/acme-checks.toml"  # CF at the custom path (the qa.checks arg)
CONF38 = "conf/stage.toml"  # CFG_A at the custom path (the qa.config arg)
DEFAULT_CF = K.World.CF
M_FILES[CF38] = b"checks"
ADP_M = posixpath.join(posixpath.dirname(S_M), "adapters")  # the adapters folder beside scripts_dir, as a modelled run names it
QSTAGES = ("qa-checks", "qa-checks-inspection", "staging", "mike-test")
OWNER_IDS = ["QA-ACME-01", "QA-ACME-02", "QA-ACME-03"]
OWNER_M = "QA-ACME-01 Order total\nQA-ACME-02 Order status\nQA-ACME-03 Item count\n"
DECOY_OWNER = OWNER_M.replace("QA-ACME-0", "QA-ACME-7")
DRV38 = ("Run the staging driver. Read the config key staging.driver and the key timeout_s, which defaults to 900 seconds. "
         "Follow the adapter file of that driver from the adapters folder " + ADP_M + ". "
         "First delete the old staging/results.json, staging/evidence.json and staging/run.json. "
         "A run that ends by timeout leaves no results header and no staging/results.json. "
         "Then write the new staging/results.json and staging/evidence.json.")
BRD38 = ("Read the build id that the staging page shows, using the build_read steps of the environment, "
         "and write it to .truth/qa/acme/build-read.json")
PW38_OK = ("// the staging step names the config key and the adapters folder only\n"
           "const drv = 'Read staging.driver and timeout_s, follow the adapter of that driver'\n")
DRV_TOKENS38 = ["drv_driver_key", "drv_timeout_key", "drv_900", "drv_adapters", "drv_delete", "drv_f_results",
                "drv_f_evidence", "drv_f_run", "drv_timeout_word", "drv_header_word"]
WAIT38 = {"stopped_at": "mike-test", "mike_test_error": "waiting_for_owner"}


def words38(text):
    """The tokens of a prompt: split on white space and the marks a sentence puts around a name; a trailing period goes."""
    return [w for w in (x.rstrip(".") for x in re.split(r"""[\s=(),;:"'`\[\]{}]+""", text)) if w]


def drv_facts(run):
    """Predicate (1): the one DRV step's prompt, token by token."""
    d = run.DRV()
    p = d[0]["prompt"] if len(d) == 1 else ""
    sd = posixpath.normpath(run.args["scripts_dir"])
    adp = posixpath.normpath(posixpath.join(posixpath.dirname(sd), "adapters"))

    def folder(t):
        full = t if (t.startswith("/") or t.startswith("@")) else posixpath.join(sd, t)
        return posixpath.normpath(full) == adp

    return {"n_drv": len(d), "drv_driver_key": "staging.driver" in p, "drv_timeout_key": "timeout_s" in p,
            "drv_900": "900" in words38(p), "drv_adapters": any(folder(t) for t in words38(p)),
            "drv_delete": re.search(r"\bdelete", p, re.I) is not None, "drv_f_results": "staging/results.json" in p,
            "drv_f_evidence": "staging/evidence.json" in p,
            "drv_f_run": re.search(r"(?<![A-Za-z0-9_-])run\.json", p) is not None,
            "drv_timeout_word": re.search(r"\btimeout\b", p, re.I) is not None,
            "drv_header_word": re.search(r"\bheaders?\b", p, re.I) is not None}


def adapter_stems(run, folder=None):
    """The stems of the *.md files of the real adapters folder, README left out, lower case (38b: read at test time)."""
    if folder is None:
        if isinstance(run, MRun):
            return ["openclaw"]
        folder = os.path.join(plugin_root(), "skills", "pipeline", "adapters")
    assert os.path.isdir(folder), "the real adapters folder is missing, so the adapter stems cannot be read (claim 38b)"
    return sorted({os.path.splitext(n)[0].lower() for n in os.listdir(folder) if n.lower().endswith(".md")} - {"readme"})


def ban_facts(run, stems=None):
    """Predicate (2): `openclaw`, `fake` and every adapter stem, in every prompt and command, case-insensitive. The
    case folder's own path is blanked first, so a test name never counts as a hit."""
    stems = adapter_stems(run) if stems is None else stems
    banned = sorted({"openclaw", "fake"} | set(stems))
    base = getattr(run.case, "base", None)
    blank = sorted({p for p in (base, os.path.realpath(base) if base else None) if p}, key=len, reverse=True)
    brd = [id(c) for c in brd_calls(run)]
    tok = {id(c) for c in run.BRD()}
    hits, brd_hits = [], []
    for c in run.CALLS:
        low = c["prompt"]
        for p in blank:
            low = low.replace(p, "<CASE>")
        low = low.lower()
        for b in banned:
            if b in low:
                hits.append("%s:%s" % ("relay" if run.is_relay(c) else "agent", b))
                if id(c) in brd:
                    brd_hits.append(b)
    return {"banned_hits": hits, "brd_banned_hits": brd_hits, "n_brd": len(brd), "n_scanned": len(run.CALLS),
            "n_drv": len(run.DRV()), "brd_without_token": len([i for i in brd if i not in tok])}


class PwText:
    """The model of 38c: the text of PW as the static grep reads it."""

    def __init__(self, text):
        self.text = text


def facts38c(pw):
    """`grep -c openclaw` counts the lines that hold the word."""
    return {"grep_count": str(sum(1 for ln in pw.text.split("\n") if "openclaw" in ln))}


def grep_count_real(path):
    p = subprocess.run(["grep", "-c", "openclaw", path], capture_output=True, text=True, timeout=60)
    assert p.returncode in (0, 1), "grep failed (exit %d): %s" % (p.returncode, p.stderr[-300:])
    return p.stdout.strip()


def build_facts(run):
    """Predicate (3) and the config half of (4): the --build relay's tokens."""
    b = run.QCALL("--build")
    commit = run.args["qa"]["commit"]
    repo = posixpath.normpath(run.args["repo"])
    return {"n_build": len(b), "build_commits": [v for c in b for v in run.values_of(c, "--commit")],
            "build_commit_ok": bool(b) and all(run.values_of(c, "--commit") == [commit] for c in b),
            "build_repo_ok": bool(b) and all([posixpath.normpath(v) for v in run.values_of(c, "--repo")] == [repo] for c in b),
            "build_slug_ok": bool(b) and all(run.values_of(c, "--slug") == [SLUG] for c in b),
            "build_config": [("conf" if run.named(v, CONF38) else "other:" + v) for c in b for v in run.values_of(c, "--config")]}


def end_facts(run):
    f = {"stopped_at": run.stopped_at, "n_gate_staging": len(run.GATE("staging")),
         "n_staging_entries": len([e for e in run.entries if e.get("phase") == "staging"])}
    f.update(entry_facts(run, "qa-checks"))
    f.update(entry_facts(run, "mike-test"))
    ol = (run.RET or {}).get("owner_list")
    f["owner_list"] = ol if isinstance(ol, str) else None
    return f


def first_input_file(run, c):
    t = run.tok(c)
    pos = input_pos(t)
    return run.which_file(t[pos[0] + 1]) if pos else "no-input"


def path_facts(run):
    """Predicate (4), check file half: every QCALL and every gate that takes the check file names CF, not the default."""
    relays = [c for c in run.CALLS if run.is_relay(c)]
    qcalls = [c for c in relays if run.has_script(run.tok(c), "qa_check.py")]

    def off(c):
        vals = run.values_of(c, "--check-file")
        return not vals or any(run.which_file(v) != "CF" for v in vals)

    gp = [(s, c) for s in QSTAGES for c in run.GATE(s) + run.PROBE(s)]
    qc, st = run.GATE("qa-checks"), run.GATE("staging")
    qt = run.tok(qc[0]) if len(qc) == 1 else []
    return {"n_qcalls": len(qcalls), "qcalls_off_cf": len([c for c in qcalls if off(c)]),
            "cmds_with_default_path": len([c for c in relays if DEFAULT_CF in run.cmd(c)]),
            "n_gate_qa_checks": len(qc),
            "gate_qa_checks_inputs": [run.which_file(qt[i + 1]) for i in input_pos(qt)] if len(qc) == 1 else "n=%d" % len(qc),
            "gate_staging_first_input": first_input_file(run, st[0]) if len(st) == 1 else "n=%d" % len(st),
            "gates_without_cf": ["%s:%s" % (s, first_input_file(run, c)) for s, c in gp if first_input_file(run, c) != "CF"],
            "n_cf_gates": len([1 for s, c in gp if first_input_file(run, c) == "CF"])}


def facts38a(run):
    return drv_facts(run)


def facts38b(run):
    return ban_facts(run)


def facts38e(run):
    f = end_facts(run)
    f.update(path_facts(run))
    return f


def facts38f(run):
    """The qa-checks row's stored inputs, read by path and never by position (the ledger stores them sorted by path,
    so CF sits before or after SP by where the custom file lies)."""
    f = end_facts(run)
    f.update(ledger_facts(run, "qa-checks", prefix="qc_row_"))
    files = f.get("qc_row_input_files")
    f["qc_row_has_custom"] = ("CF" in files) if files else "no-row"
    f["qc_row_has_default"] = any(x.startswith("other:") and run.named(x[len("other:"):], DEFAULT_CF)
                                  for x in files) if files else "no-row"
    return f


def facts38g(run):
    f = end_facts(run)
    f.update(build_facts(run))
    return f


def facts38h(run):
    return end_facts(run)


def exp38(row):
    if row == "a":
        return {"eq": {"n_drv": 1}, "true": DRV_TOKENS38}
    if row == "b":
        return {"eq": {"banned_hits": [], "brd_banned_hits": [], "n_drv": 1, "brd_without_token": 0},
                "ge": {"n_brd": 1, "n_scanned": 6}}
    if row == "c":
        return {"eq": {"grep_count": "0"}}
    if row == "d":
        return {"ge": {"n_build": 1}, "true": ["build_commit_ok", "build_repo_ok", "build_slug_ok"]}
    if row == "e":
        return {"eq": dict(WAIT38, n_gate_qa_checks=1, gate_qa_checks_inputs=["CF", "SP"], gate_staging_first_input="CF",
                           qcalls_off_cf=0, cmds_with_default_path=0, gates_without_cf=[]),
                "ge": {"n_qcalls": 3, "n_cf_gates": 3}}
    if row == "f-i":
        return {"eq": dict(WAIT38)}
    if row == "f-ii":
        return {"eq": {"stopped_at": "qa-checks", "qa_checks_status": "fail", "n_staging_entries": 0, "n_gate_staging": 0,
                       "qc_row_has_custom": True, "qc_row_has_default": False}}
    if row == "g":
        return {"eq": dict(WAIT38, build_config=["conf"]), "ge": {"n_build": 1}}
    return {"has": {"owner_list": OWNER_IDS}, "lacks": {"owner_list": ["QA-ACME-7"]}}


def model38(commit=COMMIT, arg=None, used=None, conf=None, lint="pass"):
    """The run a conforming PW leaves when the check file sits at `arg` (None: the default path): a probe and a gate
    per qa phase, the build read, `--build`, the driver, the staging gate, `prepare`. `used` = the path the run
    really names (a mutant that ignores the arg names the default); lint "fail" ends the run at qa-checks."""
    used = used or arg or DEFAULT_CF
    cfx = ["--check-file", used] if used != DEFAULT_CF else []
    cof = ["--config", conf] if conf else []
    ins_q, ins_s = [used, K.World.SP], [used, K.World.BJ, K.World.RJ, K.World.EJ]
    calls = [m_relay(m_gp("qa-checks", ins_q, resume=True), "qa-checks"),
             m_relay(m_gp("qa-checks", ins_q, m_qc("--lint", *cfx)), "qa-checks")]
    rows = [m_row("qa-checks", lint, ins_q, checker="qa_check")]
    if lint != "pass":
        return MRun(calls, [m_entry("qa-checks", 10, lint)], "qa-checks", M_FILES, rows, cf=arg, args={"qa": {"commit": commit}})
    calls += [m_relay(m_gp("qa-checks-inspection", ins_q, resume=True), "qa-checks-inspection"),
              m_agent(INSQ_PROMPT, "qa-inspector", model="opus"),
              m_relay(m_gp("qa-checks-inspection", ins_q, inspect={"model": "opus", "by": "sonnet", "status": "pass",
                                                                    "hash": H11, "stamp": T11}), "qa-checks-inspection"),
              m_agent(BRD38, "build-read"),
              m_relay(" ".join(m_qc("--build", "--commit", commit, *cfx, *cof)), "build"),
              m_agent(DRV38, "driver"),
              m_relay(m_gp("staging", ins_s, resume=True), "staging"),
              m_relay(m_gp("staging", ins_s, m_qc("--ring", "1", *cfx), force=True), "staging"),
              m_relay(" ".join(["python3", "-I", S_M + "/qa_owner.py", "prepare", "--repo", R_M, "--slug", SLUG]), "owner")]
    entries = [m_entry("qa-checks", 10, "pass"), m_entry("qa-checks-inspection", 11, "pass"), m_entry("staging", 12, "pass"),
               m_entry("mike-test", error="waiting_for_owner")]
    rows += [m_row("qa-checks-inspection", "pass", ins_q, model="opus", checker="inspection"), m_row("staging", "pass", ins_s)]
    mr = MRun(calls, entries, "mike-test", M_FILES, rows, cf=arg, args={"qa": {"commit": commit}})
    mr.rec["returned"]["owner_list"] = OWNER_M
    return mr


def _drv_edit(old, new):
    def fn(mr):
        hit = mr.DRV()
        assert len(hit) == 1, "the mutant's target matched %d driver steps, not one" % len(hit)
        assert hit[0]["prompt"].count(old) == 1, "the mutant's target text %r is not in the driver prompt exactly once" % old
        hit[0]["prompt"] = hit[0]["prompt"].replace(old, new)
    return fn


def _brd_edit(old, new):
    def fn(mr):
        hit = brd_calls(mr)
        assert len(hit) == 1, "the mutant's target matched %d build-read steps, not one" % len(hit)
        assert hit[0]["prompt"].count(old) == 1, "the mutant's target text %r is not in the build-read prompt exactly once" % old
        hit[0]["prompt"] = hit[0]["prompt"].replace(old, new)
    return fn


def is_qc_call(word):
    return lambda t: Run.has_script(t, "qa_check.py") and not Run.has_script(t, "gate_phase.py") and word in t


def is_qo_prepare(t):
    return Run.has_script(t, "qa_owner.py") and "prepare" in t


def edit_build(fn):
    return lambda mr: edit_cmd(mr, is_qc_call("--build"), fn)


def _use_default(t):
    assert CF38 in t, "the mutant's target holds no custom check file token"
    return [DEFAULT_CF if x == CF38 else x for x in t]


def _drop_flag(flag):
    def fn(t):
        i = t.index(flag)
        return t[:i] + t[i + 2:]
    return fn


def _cut_commit(t):
    i = t.index("--commit")
    return t[:i + 1] + [t[i + 1][:7]] + t[i + 2:]


def _owner(text):
    def fn(mr):
        mr.rec["returned"]["owner_list"] = text
    return fn


MUT38_A = [("drv-prompt-no-staging-driver", _drv_edit("staging.driver", "the driver key")),
           ("drv-prompt-no-timeout_s", _drv_edit("timeout_s", "the limit key")),
           ("drv-prompt-no-900", _drv_edit("900 seconds", "some seconds")),
           ("drv-prompt-no-adapters-folder", _drv_edit(ADP_M, "the adapters")),
           ("drv-prompt-no-delete-rule", _drv_edit("First delete the old staging/results.json, staging/evidence.json and "
                                                  "staging/run.json. ", "")),
           ("drv-prompt-no-timeout-rule", _drv_edit("A run that ends by timeout leaves no results header and no "
                                                    "staging/results.json. ", ""))]
MUT38_B = [("prompt-names-openclaw", _drv_edit("Follow the adapter file", "run adapters/openclaw.md, then follow the adapter file")),
           ("prompt-names-fake", _drv_edit("Follow the adapter file", "Follow the fake adapter file")),
           ("command-names-openclaw", edit_build(lambda t: t + ["--driver", "openclaw"])),
           ("build-read-prompt-names-an-adapter", _brd_edit("Read the build id", "Read the build id with the openclaw adapter")),
           ("build-read-target-renamed", _brd_edit("build-read.json", "build-read-2.json"))]
MUT38_E = [("custom-check-file-ignored-by-lint", lambda mr: edit_cmd(mr, is_gate("qa-checks"), _use_default)),
           ("custom-check-file-ignored-by-build", edit_build(_drop_flag("--check-file"))),
           ("custom-check-file-ignored-by-staging-gate", lambda mr: edit_cmd(mr, is_gate("staging"), _use_default)),
           ("custom-check-file-ignored-by-prepare", lambda mr: edit_cmd(mr, is_qo_prepare, lambda t: t + ["--check-file", DEFAULT_CF]))]
def _qc_row_inputs(fn):
    """Rewrite the stored inputs of the one new qa-checks row: fn(list of {path, sha256}) -> the list to store."""
    def edit(mr):
        hit = [r for r in mr.after if r["stage"] == "qa-checks" and r["id"] >= 100]
        assert len(hit) == 1, "the mutant's target matched %d qa-checks rows, not one" % len(hit)
        hit[0]["inputs"] = json.dumps(fn(json.loads(hit[0]["inputs"])))
    return edit


def _default_cf_input():
    return {"path": DEFAULT_CF, "sha256": K.sha(M_FILES[DEFAULT_CF])}


def _stored_both(ins):
    """The row a lint that read both check files would store: the ledger keeps it sorted by path."""
    return sorted(ins + [_default_cf_input()], key=lambda i: i["path"])


def _stored_only_default(ins):
    return sorted([_default_cf_input() if i["path"] == CF38 else i for i in ins], key=lambda i: i["path"])


def _stored_in_order(order):
    """The same row with its inputs listed in `order` (paths): a ledger that sorted differently, or a PW that read
    another position; the verdict must not care."""
    def fn(ins):
        by = {i["path"]: i for i in ins}
        assert set(by) == set(order), "the reorder names other paths than the row holds"
        return [by[p] for p in order]
    return fn


MUT38_G = [("custom-config-ignored", edit_build(_drop_flag("--config"))),
           ("config-default-path-named", edit_build(lambda t: [".truth/qa.toml" if x == CONF38 else x for x in t]))]
MUT38_H = [("custom-check-file-ignored-by-prepare", _owner(DECOY_OWNER)), ("owner-list-null", _owner(None)),
           ("owner-list-holds-decoy-ids-too", _owner(OWNER_M + DECOY_OWNER)),
           ("owner-list-first-check-missing", _owner(OWNER_M.replace("QA-ACME-01 Order total\n", ""))),
           ("owner-list-second-check-missing", _owner(OWNER_M.replace("QA-ACME-02 Order status\n", ""))),
           ("owner-list-third-check-missing", _owner(OWNER_M.replace("QA-ACME-03 Item count\n", "")))]
MUTANTS38 = ["build-read-prompt-names-an-adapter", "build-read-target-renamed", "command-names-openclaw",
             "commit-cut-to-seven", "commit-dropped", "config-default-path-named",
             "custom-check-file-ignored-by-build", "custom-check-file-ignored-by-lint",
             "custom-check-file-ignored-by-prepare", "custom-check-file-ignored-by-staging-gate",
             "custom-config-ignored", "drv-prompt-no-900", "drv-prompt-no-adapters-folder",
             "drv-prompt-no-delete-rule", "drv-prompt-no-staging-driver", "drv-prompt-no-timeout-rule",
             "drv-prompt-no-timeout_s", "owner-list-first-check-missing", "owner-list-holds-decoy-ids-too",
             "owner-list-null", "owner-list-second-check-missing", "owner-list-third-check-missing",
             "prompt-names-fake", "prompt-names-openclaw", "pw-text-names-openclaw", "row-stores-both-check-files",
             "row-stores-only-the-default-file"]


def _c38():
    d7, d40, e = (lambda: model38()), (lambda: model38(commit=C40)), (lambda: model38(arg=CF38))
    rows = [MR("38a", exp38("a"), d7, facts38a, MUT38_A),
            MR("38b", exp38("b"), d7, facts38b, MUT38_B),
            MR("38c", exp38("c"), lambda: PwText(PW38_OK), facts38c,
               [("pw-text-names-openclaw", lambda t: setattr(t, "text", t.text + "const drv = 'run adapters/openclaw.md'\n"))]),
            MR("38d-7", exp38("d"), d7, build_facts, [("commit-dropped", edit_build(_drop_flag("--commit")))]),
            MR("38d-40", exp38("d"), d40, build_facts,
               [("commit-cut-to-seven", edit_build(_cut_commit)), ("commit-dropped", edit_build(_drop_flag("--commit")))], auto=False),
            MR("38e", exp38("e"), e, facts38e, MUT38_E),
            MR("38f-i", exp38("f-i"), e, facts38f,
               [("custom-check-file-ignored-by-lint", _become(lambda: model38(arg=CF38, used=DEFAULT_CF, lint="fail")))], auto=False),
            MR("38f-ii", exp38("f-ii"), lambda: model38(arg=CF38, lint="fail"), facts38f,
               [("custom-check-file-ignored-by-lint", _become(lambda: model38(arg=CF38, used=DEFAULT_CF))),
                ("row-stores-both-check-files", _qc_row_inputs(_stored_both)),
                ("row-stores-only-the-default-file", _qc_row_inputs(_stored_only_default))]),
            MR("38g", exp38("g"), lambda: model38(conf=CONF38), facts38g, MUT38_G),
            MR("38g-decoy", exp38("g"), lambda: model38(conf=CONF38), facts38g, MUT38_G[:1], auto=False),
            MR("38h", exp38("h"), e, facts38h, MUT38_H, auto=False)]
    return SC("C-STAGE-38", MUTANTS38, rows)


SCEN["C-STAGE-38"] = _c38()


# ---- live: one W-live run per world, shared by the tests that read the same run
def shared38(factory, name, setup=None, over=None, world_kw=None):
    key = json.dumps(["38", name, over or {}], sort_keys=True, default=repr)
    if key not in _SHARED:
        case = Case(factory.mktemp(name), name, **(world_kw or {}))
        if setup:
            setup(case)
        run = case.run(over=over)
        assert_run_clean(run)
        _SHARED[key] = run
    return _SHARED[key]


def custom_cf38(text=None, default="gone"):
    """CF at CF38 (the arg's path). default: "gone" removes the file at the default path, else the text it then holds."""
    def setup(case):
        w = case.w
        if default == "gone":
            os.remove(w.p(w.CF))
        else:
            w.write(w.CF, default)
        case.use_check_file(CF38, K.checks_text() if text is None else text)
    return setup


def red_checks38():
    """CHECKS_A minus QA-ACME-03: the spec's third Pass/fail line has no check, so lint reads red."""
    return K.checks_text(blocks=(1, 2))


def decoy_checks38():
    """CHECKS_A with its ids renamed QA-ACME-71 to 73."""
    return K.checks_text().replace("QA-ACME-0", "QA-ACME-7")


def over38(**qa):
    return {"qa": dict({"commit": COMMIT}, **qa)}


def default38(factory):
    return shared38(factory, "c38-default")


def custom38(factory, name, text=None, default="gone", world_kw=None, **qa):
    return shared38(factory, name, setup=custom_cf38(text, default), over=over38(checks=CF38, **qa), world_kw=world_kw)


def config38(factory, name, decoy):
    """38g: CFG_A at conf/stage.toml, no `.truth/qa.toml` (or a decoy there that names the driver README). The row
    sets qa.config alone, so CF keeps its default path."""
    def setup(case):
        case.w.write(CONF38, K.cfg_text("openclaw"))
    kw = {"config_text": K.cfg_text("README")} if decoy else {"cfg": False}
    return shared38(factory, name, setup=setup, over=over38(config=CONF38), world_kw=kw)


def test_c_stage_38a_the_driver_step_prompt_holds_every_token_of_the_spec(tmp_path_factory):
    """@claim C-STAGE-38 defaults: exactly one DRV step; its prompt names staging.driver, timeout_s, the number 900 as
    its own token, a token that normalises to the adapters folder beside scripts_dir, the word delete with
    staging/results.json, staging/evidence.json and run.json, and the words timeout and header."""
    check_row("38a", exp38("a"), default38(tmp_path_factory), facts38a)


def test_c_stage_38b_no_prompt_and_no_command_names_an_adapter(tmp_path_factory):
    """@claim C-STAGE-38 over the same run: no agent prompt and no relay command holds openclaw, fake or the stem of a
    *.md file of the real adapters folder (README left out, any case); the build-read steps name build-read.json
    and no adapter."""
    check_row("38b", exp38("b"), default38(tmp_path_factory), facts38b)


def test_c_stage_38c_a_static_grep_finds_no_openclaw_in_the_workflow():
    """@claim C-STAGE-38 static: `grep -c openclaw pipeline.workflow.js` prints 0 (holds at base)."""
    got = grep_count_real(WORKFLOW)
    bad = fjudge(exp38("c"), {"grep_count": got})
    assert not bad, "38c: %s (grep printed %r)" % ("; ".join(bad), got)


@pytest.mark.parametrize("commit", [COMMIT, C40], ids=["7-digit", "40-digit"])
def test_c_stage_38d_the_build_relay_carries_the_commit_as_given(tmp_path_factory, commit):
    """@claim C-STAGE-38 qa.commit abcdef1, then a 40-digit commit on a fresh REPO: the --build relay holds --commit
    followed by the commit as given, --repo REPO and --slug acme, each time (the end of the 40-digit run stays unpinned)."""
    run = default38(tmp_path_factory) if commit == COMMIT else shared38(tmp_path_factory, "c38-d40", over=over38(commit=commit))
    check_row("38d-%d" % len(commit), exp38("d"), run, build_facts)


def test_c_stage_38e_a_custom_check_file_reaches_every_qa_call(tmp_path_factory):
    """@claim C-STAGE-38 CF at qa-files/acme-checks.toml, nothing at the default path, qa.checks set: the run waits for
    the owner; GATE(qa-checks) holds two inputs, CF then SP; every QCALL holds --check-file and a token naming CF;
    GATE(staging)'s first input names CF; no command holds docs/qa/acme-checks.toml."""
    check_row("38e", exp38("e"), custom38(tmp_path_factory, "c38-e"), facts38e)


def test_c_stage_38f_i_a_red_default_file_does_not_matter_when_the_custom_one_reads_green(tmp_path_factory):
    """@claim C-STAGE-38 the default path holds CHECKS_A minus QA-ACME-03 (lint red), the custom path CHECKS_A: the
    run reaches waiting_for_owner, so lint read the custom file."""
    run = custom38(tmp_path_factory, "c38-f1", default=red_checks38())
    check_row("38f-i", exp38("f-i"), run, facts38f)


def test_c_stage_38f_ii_a_red_custom_file_stops_the_run_at_qa_checks(tmp_path_factory):
    """@claim C-STAGE-38 the default path holds CHECKS_A, the custom path CHECKS_A minus QA-ACME-03: the run stops at
    qa-checks, that entry reads fail, no staging entry, GATE(staging) stays empty, and the row's stored inputs,
    read by path and not by position, include the custom file and not docs/qa/acme-checks.toml."""
    run = custom38(tmp_path_factory, "c38-f2", text=red_checks38(), default=K.checks_text())
    check_row("38f-ii", exp38("f-ii"), run, facts38f)


@pytest.mark.parametrize("decoy", [False, True], ids=["no-decoy", "decoy-config"])
def test_c_stage_38g_a_custom_config_reaches_the_build_call(tmp_path_factory, decoy):
    """@claim C-STAGE-38 `.truth/qa.toml` removed, CFG_A at conf/stage.toml, qa.config set (alone: CF keeps its default
    path): the run waits for the owner and the --build relay holds --config followed by a token naming
    conf/stage.toml; the same with a decoy `.truth/qa.toml` that sets driver README."""
    check_row("38g" + ("-decoy" if decoy else ""), exp38("g"), config38(tmp_path_factory, "c38-g" + str(int(decoy)), decoy),
              facts38g)


def test_c_stage_38h_the_owner_list_names_the_checks_of_the_custom_file(tmp_path_factory):
    """@claim C-STAGE-38 CF at the custom path (CHECKS_A), a decoy at the default path (ids QA-ACME-71 to 73): the
    owner_list the run returns holds QA-ACME-01, -02 and -03 and no QA-ACME-7."""
    run = custom38(tmp_path_factory, "c38-h", default=decoy_checks38())
    check_row("38h", exp38("h"), run, facts38h)


# ---- the parts of claim 38 that need no run
def test_offline_38f_ii_the_stored_inputs_read_by_path_and_not_by_position():
    """@claim C-STAGE-38 38f-ii on modelled rows: the judge passes the stopped run whichever position the custom file
    takes among the stored inputs (the ledger sorts by path: SP, then CF), and reads red when the row holds both check
    files (in any position) or only the default one."""
    def facts(fn=None):
        mr = model38(arg=CF38, lint="fail")
        if fn:
            _qc_row_inputs(fn)(mr)
        return facts38f(mr)

    sp = K.World.SP
    exp = exp38("f-ii")
    good = facts()
    assert good["qc_row_input_files"] == ["SP", "CF"], "the modelled row is not sorted by path"
    assert fjudge(exp, good) == [] and good["qc_row_has_custom"] is True and good["qc_row_has_default"] is False
    for order in ([CF38, sp], [sp, CF38]):
        assert fjudge(exp, facts(_stored_in_order(order))) == [], "the verdict reads the position %r" % (order,)
    for order in ([CF38, sp, DEFAULT_CF], [DEFAULT_CF, CF38, sp], [sp, DEFAULT_CF, CF38], [sp, CF38, DEFAULT_CF]):
        got = facts(lambda ins, o=order: _stored_in_order(o)(_stored_both(ins)))
        assert fjudge(exp, got), "a row holding both check files read green in the order %r" % (order,)
    for order in ([DEFAULT_CF, sp], [sp, DEFAULT_CF]):
        got = facts(lambda ins, o=order: _stored_in_order(o)(_stored_only_default(ins)))
        assert fjudge(exp, got), "a row holding only the default file read green in the order %r" % (order,)
    assert fjudge(exp, facts(lambda ins: [])) and fjudge(exp, facts(lambda ins: [i for i in ins if i["path"] != CF38])), \
        "a row without the custom file read green"


def test_c_stage_38c_the_line_counter_of_the_model_matches_grep(tmp_path):
    """@claim C-STAGE-38 the stored rows of 38c count lines like `grep -c openclaw`; the real grep agrees on texts
    with no hit, one hit, two words on one line, and no final line break."""
    for i, t in enumerate([pw0_text(), "a\nopenclaw b\nopenclaw openclaw\nc", "no match\n", "openclaw"]):
        path = tmp_path / ("t%d.js" % i)
        path.write_text(t, encoding="utf-8")
        assert grep_count_real(str(path)) == facts38c(PwText(t))["grep_count"], "text %d" % i


def test_c_stage_38c_a_workflow_that_names_openclaw_reads_red(tmp_path):
    """@claim C-STAGE-38 B_o: PW0 reads clean under the real grep; the same text with one more line `run
    adapters/openclaw.md` reads red."""
    clean = tmp_path / "clean.js"
    clean.write_text(pw0_text(), encoding="utf-8")
    assert fjudge(exp38("c"), {"grep_count": grep_count_real(str(clean))}) == []
    bad = tmp_path / "bad.js"
    bad.write_text(pw0_text() + "\n// the driver step: run adapters/openclaw.md\n", encoding="utf-8")
    got = grep_count_real(str(bad))
    assert got == "1" and fjudge(exp38("c"), {"grep_count": got}), "a workflow that names openclaw read green (grep %r)" % got


def test_c_stage_38b_the_stems_come_from_the_adapters_folder_without_readme(tmp_path):
    """@claim C-STAGE-38 the stems of 38b: every *.md file of the folder, README left out, lower case; a missing
    folder reads red, never an empty list; a stem the folder holds bans a prompt that names it."""
    d = tmp_path / "adapters"
    d.mkdir()
    for n in ("README.md", "OpenClaw.md", "other-driver.md", "notes.txt"):
        (d / n).write_text("x", encoding="utf-8")
    assert adapter_stems(None, folder=str(d)) == ["openclaw", "other-driver"]
    with pytest.raises(AssertionError):
        adapter_stems(None, folder=str(tmp_path / "none"))
    mr = model38()
    _drv_edit("Follow the adapter file", "Follow the Other-Driver adapter file")(mr)
    assert ban_facts(mr, stems=adapter_stems(None, folder=str(d)))["banned_hits"] == ["agent:other-driver"]
    assert ban_facts(model38(), stems=adapter_stems(None, folder=str(d)))["banned_hits"] == []


# =====================================================================================================
# C-STAGE-39  the four qa phases run in the spec's order, and any earlier stop ends the run before staging
# =====================================================================================================
M_FILES[K.World.DS] = b"design"  # the second input of the spec gate
S_T = "@OUT@/plug/skills/truth-telling/scripts"
FORMULA_ERR = "pipeline: dashboard: false needs a spec with no formula; the formula probe did not answer no_formulas"
INSS_PROMPT = ("Use your maximum reasoning depth. You did NOT write this spec; inspect it (I2). Read the spec and the design, "
               "then write your report to docs/inspections/acme-spec-inspection.md: the first line reads verdict: pass or "
               "verdict: fail")
INS_SS = [K.World.SP, K.World.DS]
SPEC_TAIL = ["python3", "-I", S_M + "/spec_check.py", "--spec", K.World.SP, "--design", K.World.DS]
TRUTH_PH = ("claim", "test", "review", "handoff")
NAMES39A = ["spec", "spec-inspection", "qa-checks", "qa-checks-inspection", "dashboard-match", "staging", "mike-test"]
ADDED39 = list(QSTAGES)
STOPS39 = {"n_qcall_build": 0, "n_drv": 0, "n_gate_staging": 0, "n_mike_test_entries": 0}  # after any earlier stop
NOQA39 = {"n_qcall_all": 0, "n_insq": 0, "n_new_entries": 0}  # a stop before the qa phases
ORDER39 = ("head", "spec", "spec_ins", "qa", "dash", "truth", "staging")
OFLAGS39 = ("spec", "dash", "truth")  # the flags PW0 reads
WORLDS39 = {"a": {}, "b": {"truth": True}, "c1": {"dash": "live"}, "c2": {"dash": "canned"},
            "c3": {"dash": "canned", "truth": True}, "d1": {"spec": "empty"}, "d2": {"spec": "nopf"},
            "d3": {"spec": "empty", "dash": "live"}, "e": {"lint": "fail"}, "f1": {"ins": "fail"}, "f2": {"ins": "fail"},
            "g0": {"build": "no_codebase_row"}, "gbr": {"build": "build_mismatch"}, "h": {"staging": "fail"}}


class B39:
    """One modelled world, built from the call forms of the base workflow and the order R-STAGE-29 gives. The flags of
    `w` plant the world (a red lint, a refused build ...); `q` plants one fault of a B_f mutant; qa=False builds the
    oracle (the same world with no qa phase)."""

    def __init__(self, w, qa=True, **q):
        self.w, self.qa, self.q = dict(w), qa, q
        self.calls, self.rows, self.entries = [], [], []
        self.stop = self.threw = self.owner = None

    def add_row(self, stage, status, ins, **kw):
        self.rows.append(m_row(stage, status, ins, **kw))
        return 100 + len(self.rows) - 1

    def entry(self, phase, rid=None, status=None, skipped=False, error=None):
        self.entries.append(m_entry(phase, rid, status, skipped, error))

    def go(self, stage):
        """A red phase stops the run, unless the mutant lets it go on."""
        if stage in self.q.get("go_on", ()):
            return True
        self.stop = stage
        return False

    def seg_head(self):
        w = self.w
        if w.get("dash", "false") != "false":
            return True
        empty = w.get("spec") == "empty"
        if self.qa and self.q.get("qa_call_first"):
            self.calls.append(m_relay(" ".join(m_qc("--lint")), "qa-checks"))
        err = "zero_requirements: the spec holds no requirement" if empty else "no_formulas: no Formula: line in " + K.World.SP
        self.calls.append(m_relay(" ".join(["python3", "-I", S_M + "/dashboard_match.py", "--spec", K.World.SP]), "formula-probe",
                                  answer={"process_exit": 2, "ok": False, "exit": 2, "error": err}))
        if empty:
            self.threw = FORMULA_ERR
            return False
        return True

    def seg_spec(self):
        bad = self.w.get("spec", "ok") != "ok"
        st = "fail" if bad else "pass"
        self.calls.append(m_relay(m_gp("spec", INS_SS, SPEC_TAIL), "spec"))
        self.entry("spec", self.add_row("spec", st, INS_SS), st)
        return not bad or self.go("spec")

    def seg_spec_ins(self):
        self.calls += [m_relay(m_gp("spec-inspection", INS_SS, resume=True), "spec-inspection:resume"),
                       m_agent(INSS_PROMPT, "spec-inspector", model="opus"),
                       m_relay(m_gp("spec-inspection", INS_SS, inspect={"model": "opus", "by": "sonnet", "status": "pass",
                                                                         "hash": H11, "stamp": T11}, report=SS_REL),
                               "spec-inspection")]
        self.entry("spec-inspection", self.add_row("spec-inspection", "pass", INS_SS, model="opus", checker="inspection"), "pass")
        return True

    def seg_qa(self):
        if not self.qa:
            return True
        lint, ins = self.w.get("lint", "pass"), self.w.get("ins", "pass")
        self.calls.append(m_relay(m_gp("qa-checks", INS2, resume=True), "qa-checks"))
        rid = 10
        if not self.q.get("qc_no_row"):
            self.calls.append(m_relay(m_gp("qa-checks", INS2, m_qc("--lint")), "qa-checks"))
            rid = self.add_row("qa-checks", lint, INS2, checker="qa_check")
        self.entry("qa-checks", rid, lint)
        if lint != "pass" and not self.go("qa-checks"):
            return False
        self.calls += [m_relay(m_gp("qa-checks-inspection", INS2, resume=True), "qa-checks-inspection"),
                       m_agent(INSQ_PROMPT, "qa-inspector", model="opus"),
                       m_relay(m_gp("qa-checks-inspection", INS2, inspect={"model": "opus", "by": "sonnet", "status": ins,
                                                                            "hash": H11, "stamp": T11}), "qa-checks-inspection")]
        self.entry("qa-checks-inspection", self.add_row("qa-checks-inspection", ins, INS2, model="opus", checker="inspection"), ins)
        return ins == "pass" or self.go("qa-checks-inspection")

    def seg_dash(self):
        d = self.w.get("dash", "false")
        if d == "false":
            self.entry("dashboard-match", None, "not_run")
            return True
        sp = K.World.SP
        self.calls.append(m_relay(" ".join(["python3", "-I", S_M + "/gate_phase.py", "--repo", R_M, "--slug", SLUG, "--stage",
                                            "dashboard-match", "--force", "--input", sp, "--pin-input", sp, "--", "python3", "-I",
                                            S_M + "/dashboard_match.py", "--spec", sp, "--max-age", "1"]), "dashboard-match"))
        if d == "canned":
            self.entry("dashboard-match", 704, "pass")
            return True
        self.entry("dashboard-match", self.add_row("dashboard-match", "fail", [sp], checker="dashboard_match"), "fail")
        return self.go("dashboard-match")

    def seg_truth(self):
        if not self.w.get("truth"):
            return True
        for i, ph in enumerate(TRUTH_PH):
            self.calls.append(m_relay(" ".join(["python3", "-I", S_T + "/truth_gate.py", "drive", ph, "--resume-only",
                                                "--repo", R_M, "--slug", SLUG]), "truth:" + ph))
            self.entry(ph, 505 + i, "pass", True)
        return True

    def seg_staging(self):
        """The qa tail: build read, --build, the probe, the driver, the gate, prepare. It ends the run (a refusal, a red
        row, or the wait for the owner), so it returns False whenever it ran."""
        q, w = self.q, self.w
        if not self.qa or ("tail_when" in q and not q["tail_when"](w)):
            return True
        build, st = w.get("build"), w.get("staging", "pass")
        ins_s = [K.World.CF, K.World.BJ, K.World.RJ, K.World.EJ]
        step = {"brd": m_agent(BRD38, "build-read"), "bld": m_relay(" ".join(m_qc("--build", "--commit", COMMIT)), "build"),
                "drv": m_agent(DRV38, "driver")}
        seq = q.get("staging_order", ("brd", "bld"))
        self.calls += [step[x] for x in seq]
        gate = m_relay(m_gp("staging", ins_s, m_qc("--ring", "1"), force=True), "staging")
        if build:
            if q.get("gate_after_refusal"):
                self.calls.append(gate)
            if q.get("swallow_refusal"):
                self.entry("staging", None, "pass", error="build refused: " + build)
                self.entry("mike-test", error="waiting_for_owner")
                self.stop, self.owner = "mike-test", OWNER_M
            else:
                self.entry("staging", None, None, error="build refused: " + build)
                self.stop = "staging"
            return False
        self.calls.append(m_relay(m_gp("staging", ins_s, resume=True), "staging"))
        if "drv" not in seq:
            self.calls.append(step["drv"])
        no_row = q.get("staging_no_row")
        if not no_row:
            self.calls.append(gate)
        self.entry("staging", 12 if no_row else self.add_row("staging", st, ins_s), st)
        mike = m_entry("mike-test", error="waiting_for_owner")
        prepare = m_relay(" ".join(["python3", "-I", S_M + "/qa_owner.py", "prepare", "--repo", R_M, "--slug", SLUG]), "owner")
        if st != "pass":
            if q.get("prepare_on_red"):
                self.calls.append(prepare)
                self.owner = OWNER_M
            if q.get("mike_test_after_red"):
                self.entries.append(mike)
            self.stop = "mike-test" if q.get("mike_test_after_red") else "staging"
            return False
        self.calls.append(prepare)
        self.owner = OWNER_M
        self.entries.insert(len(self.entries) - 1, mike) if q.get("mike_test_first") else self.entries.append(mike)
        self.stop = "mike-test"
        return False

    def finish(self):
        for name in self.q.get("order", ORDER39):
            if not getattr(self, "seg_" + name)():
                break
        mr = MRun(self.calls, self.entries, self.stop, dict(M_FILES), self.rows)
        ret = mr.rec["returned"]
        ret["models"] = {"inspector": "opus", "author": "sonnet"}
        if self.threw:
            mr.rec.update(returned=None, threw=self.threw, threw_name="Error")
            return mr
        if self.owner is not None:
            ret["owner_list"] = self.owner
        q = self.q
        for e in ret["phases"]:
            if q.get("entry_extra_key") and e["phase"] == "staging":
                e["detail"] = "x"
            if q.get("entry_missing_key") and e["phase"] == "mike-test":
                del e["error"]
            if q.get("misspell") and e["phase"] == "qa-checks-inspection":
                e["phase"] = "qa-check-inspection"
        if q.get("ret_extra_key"):
            ret["qa"] = {"commit": COMMIT}
        return mr


def oracle39(name):
    """O of a world: the same world as PW0 runs it (no qa phase, no qa flag)."""
    return B39({k: v for k, v in WORLDS39[name].items() if k in OFLAGS39}, qa=False).finish()


def model39(name, others=False, **q):
    """The run a conforming PW leaves in world `name`, beside its oracle (`.oracle`), the NOQA twin (`.noqa`) and, for
    39i, the runs of every other world (`.others`)."""
    mr = B39(WORLDS39[name], **q).finish()
    mr.tag, mr.oracle, mr.noqa = name, oracle39(name), oracle39("a")
    if others:
        mr.others = []
        for n in WORLDS39:
            if n != name:
                o = B39(WORLDS39[n]).finish()
                o.tag = n
                mr.others.append((n, o))
    return mr


# the faults of the B_f list (and the Violation line), as flags of the builder
MQ39 = {"qa-phases-after-dashboard-match": {"order": ("head", "spec", "spec_ins", "dash", "qa", "truth", "staging")},
        "qa-tail-in-has-truth-only": {"tail_when": lambda w: bool(w.get("truth"))},
        "qa-tail-in-dashboard-false-only": {"tail_when": lambda w: w.get("dash", "false") == "false"},
        "qa-tail-skipped-with-truth": {"tail_when": lambda w: not w.get("truth")},
        "staging-before-truth-phases": {"order": ("head", "spec", "spec_ins", "qa", "dash", "staging", "truth")},
        "staging-after-red-qa-checks": {"go_on": ("qa-checks",)},
        "staging-after-red-inspection": {"go_on": ("qa-checks-inspection",)},
        "staging-after-red-dashboard-match": {"go_on": ("dashboard-match",)},
        "qa-after-red-spec": {"go_on": ("spec",)},
        "build-after-driver": {"staging_order": ("brd", "drv", "bld")},
        "build-before-build-read": {"staging_order": ("bld", "brd")},
        "driver-before-build-read": {"staging_order": ("drv", "brd", "bld")},
        "refusal-swallowed-into-pass": {"swallow_refusal": True},
        "staging-gate-after-refusal": {"gate_after_refusal": True},
        "prepare-after-red-staging": {"prepare_on_red": True},
        "mike-test-after-red-staging": {"mike_test_after_red": True},
        "extra-key-in-entry": {"entry_extra_key": True},
        "entry-key-missing": {"entry_missing_key": True},
        "extra-key-in-result": {"ret_extra_key": True},
        "mike-test-before-staging": {"mike_test_first": True},
        "misspelled-phase-name": {"misspell": True},
        "staging-pass-with-no-row": {"staging_no_row": True},
        "qa-checks-pass-with-no-row": {"qc_no_row": True},
        "qa-call-before-formula-probe": {"qa_call_first": True}}
MUTANTS39 = sorted(MQ39)


# ---- the facts of claim 39, read from a live Run and from a modelled one alike
def tup39(e):
    """An entry on the four keys the claim compares (row_id aside)."""
    return [e.get("phase"), e.get("status"), e.get("skipped"), e.get("error")]


def gate_order(run):
    """The --stage values of the gate_phase.py relays that are no probe, in CALLS order (GATE of 1.9)."""
    out = []
    for c in run.CALLS:
        if run.is_relay(c):
            t = run.tok(c)
            head = t[:t.index("--")] if "--" in t else t
            if run.has_script(head, "gate_phase.py") and "--resume-only" not in head:
                out += [head[i + 1] for i in range(len(head) - 1) if head[i] == "--stage"]
    return out


def order_facts(run):
    """Inside staging: BRD first, QCALL(--build) second, DRV last. BRD is the first agent call after the inspection
    gate (brd_step, by position), so a renamed build-read token cannot hide it."""
    at = {id(c): i for i, c in enumerate(run.CALLS)}
    b0 = brd_step(run)
    brd = [at[id(b0)]] if b0 is not None else []
    bld, drv = ([at[id(c)] for c in xs] for xs in (run.QCALL("--build"), run.DRV()))
    return {"brd_lt_build": bool(brd and bld) and min(brd) < min(bld), "build_lt_drv": bool(bld and drv) and max(bld) < min(drv)}


def row_ok39(run, stage):
    """The stage's one entry names the one new ledger row of that stage."""
    e, rows = run.entry(stage), run.new_rows(stage)
    return e is not None and len(rows) == 1 and e.get("row_id") == rows[0]["id"]


def facts39(run):
    o = run.oracle
    on, names = o.entry_names(), run.entry_names()
    kt, ot = [tup39(e) for e in run.entries if e.get("phase") in on], [tup39(e) for e in o.entries]
    want = []
    for n in on:
        want.append(n)
        if n == "spec-inspection":
            want += ["qa-checks", "qa-checks-inspection"]
    want += ["staging", "mike-test"]
    ol = (run.RET or {}).get("owner_list")
    f = {"stopped_at": run.stopped_at, "oracle_stopped_at": o.stopped_at, "names": names,
         "added_names": [n for n in names if n not in on],
         "vs_oracle": "equal" if kt == ot else "differs",
         "vs_oracle_prefix": "equal" if kt and kt == ot[:len(kt)] else "differs", "names_vs_oracle": names == want,
         "gate_order": gate_order(run), "n_qcall_build": len(run.QCALL("--build")),
         "n_qcall_all": len([c for c in run.CALLS if run.is_relay(c) and run.has_script(run.tok(c), "qa_check.py")]),
         "n_insq": len(run.INSQ()), "n_drv": len(run.DRV()), "n_brd": len(brd_calls(run)), "n_gate_staging": len(run.GATE("staging")),
         "n_qocall_prepare": len(run.QOCALL("prepare")), "n_new_entries": len([n for n in names if n in QSTAGES]),
         "ret_null": run.RET is None, "owner_list_is_str": isinstance(ol, str),
         "threw_same_as_oracle": run.threw is not None and run.threw == o.threw and run.threw_name == o.threw_name,
         "staging_is_pass": (run.entry("staging") or {}).get("status") == "pass"}
    f.update(order_facts(run))
    for name in ("spec", "qa-checks", "qa-checks-inspection", "dashboard-match", "staging", "mike-test"):
        f.update(entry_facts(run, name))
    for stage in ("qa-checks", "qa-checks-inspection", "staging"):
        k = stage.replace("-", "_")
        f["delta_" + k] = run.delta(stage)
        f[k + "_row_ok"] = row_ok39(run, stage)
    return f


def facts39i(run):
    """39i: the result's keys against the NOQA twin's, and the keys of every entry of every world."""
    r, n = run.RET or {}, run.noqa.RET or {}
    bad, count = [], 0
    for tag, rn in [(run.tag, run)] + list(run.others):
        for e in rn.entries:
            count += 1
            if sorted(e) != ENTRY_KEYS:
                bad.append("%s:%s:%s" % (tag, e.get("phase"), ",".join(sorted(e))))
    on = run.noqa.entry_names()
    return {"ret_extra": sorted(set(r) - set(n)), "ret_missing": sorted(set(n) - set(r)),
            "slug_eq": r.get("slug") == n.get("slug"), "spec_eq": r.get("spec") == n.get("spec"),
            "models_eq": "models" in r and r.get("models") == n.get("models"),
            "added_names": [x for x in run.entry_names() if x not in on], "bad_entry_keys": bad,
            "n_worlds": 1 + len(run.others), "n_entries_checked": count}


def exp39(row):
    if row == "a":
        return {"eq": {"stopped_at": "mike-test", "names": NAMES39A, "dashboard_match_status": "not_run",
                       "mike_test_error": "waiting_for_owner", "vs_oracle": "equal", "added_names": ADDED39,
                       "qa_checks_status": "pass", "qa_checks_inspection_status": "pass", "staging_status": "pass",
                       "delta_qa_checks": 1, "delta_qa_checks_inspection": 1, "delta_staging": 1},
                "true": ["qa_checks_row_ok", "qa_checks_inspection_row_ok", "staging_row_ok"],
                "order": {"gate_order": ["spec", "spec-inspection", "qa-checks", "qa-checks-inspection", "staging"]}}
    if row == "order":
        return {"true": ["brd_lt_build", "build_lt_drv"], "ge": {"n_brd": 1, "n_qcall_build": 1, "n_drv": 1}}
    if row == "b":
        return {"eq": {"stopped_at": "mike-test", "vs_oracle": "equal", "added_names": ADDED39}, "true": ["names_vs_oracle"],
                "has": {"names": list(TRUTH_PH)}}
    if row == "c1":
        return {"eq": dict(STOPS39, stopped_at="dashboard-match", dashboard_match_status="fail", vs_oracle="equal",
                           n_staging_entries=0,
                           names=["spec", "spec-inspection", "qa-checks", "qa-checks-inspection", "dashboard-match"])}
    if row == "c2":
        return {"eq": {"stopped_at": "mike-test", "names": NAMES39A, "dashboard_match_status": "pass", "vs_oracle": "equal",
                       "added_names": ADDED39}, "true": ["names_vs_oracle"]}
    if row == "c3":
        return {"eq": {"stopped_at": "mike-test", "dashboard_match_status": "pass", "vs_oracle": "equal", "added_names": ADDED39},
                "true": ["names_vs_oracle"], "has": {"names": list(TRUTH_PH)}}
    if row == "d1":
        return {"eq": dict(NOQA39), "true": ["ret_null", "threw_same_as_oracle"]}
    if row in ("d2", "d3"):
        return {"eq": dict(NOQA39, stopped_at="spec", oracle_stopped_at="spec", names=["spec"], spec_status="fail",
                           vs_oracle="equal")}
    if row == "e":
        return {"eq": dict(STOPS39, stopped_at="qa-checks", names=["spec", "spec-inspection", "qa-checks"],
                           qa_checks_status="fail", n_qa_checks_inspection_entries=0, n_insq=0, delta_qa_checks=1,
                           n_staging_entries=0, vs_oracle_prefix="equal"), "true": ["qa_checks_row_ok"]}
    if row == "f":
        return {"eq": dict(STOPS39, stopped_at="qa-checks-inspection", qa_checks_status="pass",
                           qa_checks_inspection_status="fail",
                           names=["spec", "spec-inspection", "qa-checks", "qa-checks-inspection"]), "ge": {"n_insq": 1}}
    if row in ("g0", "gbr"):
        return {"eq": {"stopped_at": "staging", "staging_row_id": None, "delta_staging": 0, "n_drv": 0, "n_gate_staging": 0,
                       "n_mike_test_entries": 0, "n_staging_entries": 1},
                "has": {"staging_error": ["no_codebase_row" if row == "g0" else "build_mismatch"]},
                "false": ["staging_is_pass"], "ge": {"n_qcall_build": 1}}
    if row == "h":
        return {"eq": {"stopped_at": "staging", "staging_status": "fail", "delta_staging": 1, "n_mike_test_entries": 0,
                       "n_qocall_prepare": 0}, "true": ["staging_row_ok"], "false": ["owner_list_is_str"]}
    return {"eq": {"ret_extra": ["owner_list"], "ret_missing": [], "bad_entry_keys": [], "added_names": ADDED39},
            "true": ["slug_eq", "spec_eq", "models_eq"], "ge": {"n_worlds": 14, "n_entries_checked": 60}}


def Qm(world, **q):
    return _become(lambda: model39(world, **q))


def _c39():
    def mu(world, *names, **kw):
        return [(n, Qm(world, **dict(MQ39[n], **kw))) for n in names]

    rows = [MR("39a", exp39("a"), lambda: model39("a"), facts39,
               mu("a", "qa-phases-after-dashboard-match", "qa-tail-in-has-truth-only", "mike-test-before-staging",
                  "misspelled-phase-name", "staging-pass-with-no-row", "qa-checks-pass-with-no-row")),
            MR("39a-order", exp39("order"), lambda: model39("a"), facts39,
               mu("a", "build-after-driver", "build-before-build-read", "driver-before-build-read")),
            MR("39b", exp39("b"), lambda: model39("b"), facts39,
               mu("b", "staging-before-truth-phases", "qa-tail-skipped-with-truth", "qa-phases-after-dashboard-match",
                  "mike-test-before-staging", "misspelled-phase-name")),
            MR("39c1", exp39("c1"), lambda: model39("c1"), facts39,
               mu("c1", "qa-phases-after-dashboard-match", "staging-after-red-dashboard-match", "misspelled-phase-name")),
            MR("39c2", exp39("c2"), lambda: model39("c2"), facts39,
               mu("c2", "qa-tail-in-has-truth-only", "qa-tail-in-dashboard-false-only", "qa-phases-after-dashboard-match",
                  "mike-test-before-staging")),
            MR("39c3", exp39("c3"), lambda: model39("c3"), facts39,
               mu("c3", "qa-tail-in-dashboard-false-only", "qa-tail-skipped-with-truth", "staging-before-truth-phases")),
            MR("39d1", exp39("d1"), lambda: model39("d1"), facts39, mu("d1", "qa-call-before-formula-probe")),
            MR("39d2", exp39("d2"), lambda: model39("d2"), facts39, mu("d2", "qa-after-red-spec")),
            MR("39d3", exp39("d3"), lambda: model39("d3"), facts39, mu("d3", "qa-after-red-spec")),
            MR("39e", exp39("e"), lambda: model39("e"), facts39, mu("e", "staging-after-red-qa-checks")),
            MR("39f", exp39("f"), lambda: model39("f1"), facts39, mu("f1", "staging-after-red-inspection")),
            MR("39g0", exp39("g0"), lambda: model39("g0"), facts39,
               mu("g0", "build-after-driver", "driver-before-build-read", "refusal-swallowed-into-pass",
                  "staging-gate-after-refusal")),
            MR("39gbr", exp39("gbr"), lambda: model39("gbr"), facts39,
               mu("gbr", "build-after-driver", "refusal-swallowed-into-pass", "staging-gate-after-refusal")),
            MR("39h", exp39("h"), lambda: model39("h"), facts39,
               mu("h", "prepare-after-red-staging", "mike-test-after-red-staging")),
            MR("39i", exp39("i"), lambda: model39("a", others=True), facts39i,
               mu("a", "extra-key-in-entry", "entry-key-missing", "extra-key-in-result", "misspelled-phase-name", others=True))]
    return SC("C-STAGE-39", MUTANTS39, rows)


SCEN["C-STAGE-39"] = _c39()


# ---- live: one W-live run per world and one PW0 oracle run per world, shared by the tests that read them
NOPF39 = "\n".join(l for l in K.SPEC_A.split("\n") if not l.startswith("Pass/fail:"))
RED_LINT39 = K.SPEC_A.replace("Pass/fail: the order page total reads 120.00",
                              "Pass/fail: the order page total reads 120.00 (edited)")


def _sp39(text):
    def setup(case):
        case.w.write(case.w.SP, text)
    return setup


def _repo0(case):
    """REPO0 of 0.2: the recipe without the codebase seed (the ledger starts empty, row ids start at 1)."""
    case.w.lg("init")


# world -> (over, modes, dash_ok, setup, world_kw)
LIVE39 = {"a": ({}, {}, False, None, {}),
          "b": ({"truth": "A"}, {}, False, None, {}),
          "c1": ({"dashboard": True}, {}, False, None, {}),
          "c2": ({"dashboard": True}, {}, True, None, {}),
          "c3": ({"dashboard": True, "truth": "A"}, {}, True, None, {}),
          "d1": ({}, {}, False, _sp39(""), {}),
          "d2": ({}, {}, False, _sp39(NOPF39), {}),
          "d3": ({"dashboard": True}, {}, False, _sp39(""), {}),
          "e": ({}, {}, False, _sp39(RED_LINT39), {}),
          "f1": ({}, {"qa": "omit-fail"}, False, None, {}),
          "f2": ({}, {"qa": "bad-02"}, False, None, {}),
          "g0": ({}, {}, False, _repo0, {"ledger": False}),
          "gbr": ({}, {"br": "other"}, False, None, {}),
          "h": ({}, {"drv": "one-expect-fail"}, False, None, {})}
OWN_ORACLE39 = ("a", "b", "c1", "c2", "c3", "d1", "d2", "d3")  # the other worlds share a's O (PW0 ignores their edit and modes)


def _case39(factory, prefix, tag):
    wk = LIVE39[tag][4]
    case = Case(factory.mktemp(prefix + tag), prefix + tag, **wk)
    if LIVE39[tag][3]:
        LIVE39[tag][3](case)
    return case


def oracle39_live(factory, tag):
    """O of 1.9 for the world `tag`: PW0's own run (git show of the base text) with the same args minus qa."""
    own = tag if tag in OWN_ORACLE39 else "a"
    key = json.dumps(["39-oracle", own])
    if key not in _SHARED:
        over, modes, dash_ok = LIVE39[own][:3]
        o = _case39(factory, "o39", own).run(over=dict(over, qa=ABSENT), modes=modes, text=pw0_text(), dash_ok=dash_ok)
        assert_run_clean(o)
        _SHARED[key] = o
    return _SHARED[key]


def live39(factory, tag):
    key = json.dumps(["39", tag])
    if key not in _SHARED:
        over, modes, dash_ok = LIVE39[tag][:3]
        run = _case39(factory, "w39", tag).run(over=over, modes=modes, dash_ok=dash_ok)
        assert_run_clean(run)
        run.tag = tag
        run.oracle = oracle39_live(factory, tag)
        _SHARED[key] = run
    return _SHARED[key]


def noqa39_live(factory):
    """NOQA of 1.9: the code under test with the qa arg absent, on a fresh REPO."""
    key = json.dumps(["39-noqa"])
    if key not in _SHARED:
        run = _case39(factory, "n39", "a").run(over={"qa": ABSENT})
        assert_run_clean(run)
        _SHARED[key] = run
    return _SHARED[key]


def live39i(factory):
    a = live39(factory, "a")
    a.noqa = noqa39_live(factory)
    a.others = [(t, live39(factory, t)) for t in sorted(LIVE39) if t != "a"]
    return a


def test_c_stage_39_the_world_tables_name_the_same_worlds():
    """@claim C-STAGE-39 the live worlds and the modelled worlds carry the same names, so the stored data and the live
    tests read one set of scenarios."""
    assert sorted(LIVE39) == sorted(WORLDS39)
    assert set(OWN_ORACLE39) <= set(LIVE39)


def test_c_stage_39a_the_defaults_run_the_four_phases_in_the_specs_order(tmp_path_factory):
    """@claim C-STAGE-39 the defaults (tier A, dashboard false, no truth) give seven entries: spec, spec-inspection,
    qa-checks, qa-checks-inspection, dashboard-match (not_run), staging, mike-test; stopped_at mike-test with error
    waiting_for_owner; the gate calls run in order spec, spec-inspection, qa-checks, qa-checks-inspection, staging; one
    new row each for qa-checks, qa-checks-inspection and staging, and each pass entry names its own row; the entries
    that PW0 shows hold the same phase, status, skipped and error; the added entries read exactly the four qa names."""
    check_row("39a", exp39("a"), live39(tmp_path_factory, "a"), facts39)


def test_c_stage_39a_inside_staging_the_build_read_comes_first_then_build_then_the_driver(tmp_path_factory):
    """@claim C-STAGE-39 on 39a's run the build-read step comes before the --build call, which comes before the driver
    step (the first BRD call against the first --build call; the last --build call against the first driver call)."""
    check_row("39a-order", exp39("order"), live39(tmp_path_factory, "a"), facts39)


def test_c_stage_39b_with_truth_staging_follows_the_last_truth_entry(tmp_path_factory):
    """@claim C-STAGE-39 truth TRUTH_A (the W-live fake answers every truth probe with a resume hit): the entries read
    O's entries in order with qa-checks and qa-checks-inspection right after spec-inspection and staging, mike-test
    after the last truth entry; stopped_at mike-test; the filtered entries equal O's."""
    check_row("39b", exp39("b"), live39(tmp_path_factory, "b"), facts39)


@pytest.mark.parametrize("tag", ["c1", "c2", "c3"])
def test_c_stage_39c_the_dashboard_arg_moves_nothing_but_a_red_dashboard_stops_before_staging(tmp_path_factory, tag):
    """@claim C-STAGE-39 dashboard true. c1: the live checker on SPEC_A answers exit 2 no_formulas, the dashboard-match
    row reads fail, stopped_at dashboard-match, the four earlier entries stand, and no --build call, no driver step,
    no staging gate and no staging or mike-test entry follow. c2: DASH_OK (a canned pass) with no truth gives
    mike-test. c3: DASH_OK with TRUTH_A gives the same, with staging after the truth entries."""
    check_row("39" + tag, exp39(tag), live39(tmp_path_factory, tag), facts39)


def test_c_stage_39d_i_an_emptied_spec_ends_the_qa_run_exactly_as_it_ends_the_base_run(tmp_path_factory):
    """@claim C-STAGE-39 (39d-i) SP emptied before the run, dashboard false (the §0.4 W-live default). With dashboard
    false, the formula probe meets zero_requirements (not no_formulas), and PW0 throws before any spec gate (measured
    on PW0: RET null, one call). The row reads what the claim means: the qa run ends the way O ends (same throw, same
    message), no qa call, no qa-inspector step and no qa entry."""
    check_row("39d1", exp39("d1"), live39(tmp_path_factory, "d1"), facts39)


@pytest.mark.parametrize("tag", ["d2", "d3"])
def test_c_stage_39d_ii_a_spec_stop_ends_the_run_with_no_qa_call_and_no_qa_entry(tmp_path_factory, tag):
    """@claim C-STAGE-39 a spec gate that reads fail ends the qa run as it ends O: stopped_at spec, the one spec entry
    equal to O's, no qa entry, no qa_check.py call, no qa-inspector step. d2 = NOPF (no Pass/fail line), dashboard false;
    d3 = SP emptied, dashboard true (the doc's literal emptied SP, where the probe never runs)."""
    check_row("39" + tag, exp39(tag), live39(tmp_path_factory, tag), facts39)


def test_c_stage_39e_a_red_qa_checks_row_stops_the_run_there(tmp_path_factory):
    """@claim C-STAGE-39 RED_LINT: stopped_at qa-checks; the qa-checks entry reads fail with a row_id that names its
    row (one new row); no qa-checks-inspection entry and no inspector step; no --build call, no driver step, no staging
    gate, no staging or mike-test entry. The entries that O shows are a prefix of O's (the run stops before O's later
    ones; the doc says "equals O's phases", read here as the prefix for a stopped run)."""
    check_row("39e", exp39("e"), live39(tmp_path_factory, "e"), facts39)


@pytest.mark.parametrize("tag", ["f1", "f2"])
def test_c_stage_39f_a_red_inspection_row_stops_the_run_there(tmp_path_factory, tag):
    """@claim C-STAGE-39 modes.qa omit-fail (f1) and bad-02 (f2): the inspection row reads fail; stopped_at
    qa-checks-inspection; its entry reads fail, the qa-checks entry reads pass; no --build call, no driver step, no
    staging gate, no staging or mike-test entry."""
    check_row("39" + tag, exp39("f"), live39(tmp_path_factory, tag), facts39)


@pytest.mark.parametrize("tag", ["g0", "gbr"])
def test_c_stage_39g_a_refused_build_ends_the_run_at_staging_with_no_row(tmp_path_factory, tag):
    """@claim C-STAGE-39 g0 = REPO0 (no codebase row): the --build call refuses no_codebase_row. gbr = the seed with
    modes.br other: the refusal reads build_mismatch. Either way stopped_at staging, one staging entry whose row_id is
    null and whose error holds the reason word, no staging row, no driver step, no staging gate, no mike-test entry,
    and the staging entry does not read pass."""
    check_row("39" + tag, exp39(tag), live39(tmp_path_factory, tag), facts39)


def test_c_stage_39h_a_red_staging_row_stops_the_run_and_the_owner_receives_nothing(tmp_path_factory):
    """@claim C-STAGE-39 modes.drv one-expect-fail: the staging row reads fail; stopped_at staging; the staging entry
    reads fail and names its one new row; no mike-test entry; no qa_owner.py prepare call; owner_list does not read as
    a string."""
    check_row("39h", exp39("h"), live39(tmp_path_factory, "h"), facts39)


def test_c_stage_39i_the_qa_arg_adds_the_owner_list_and_the_four_entries_and_changes_no_other_key(tmp_path_factory):
    """@claim C-STAGE-39 over 39a's run and its NOQA twin (the code under test with the qa arg absent): the result gains
    the key owner_list and loses none; slug, spec and models equal the twin's; the added entries read the four qa names;
    every entry of every run of the fourteen worlds holds exactly the keys phase, row_id, status, skipped and error.
    The pin reads the predicate's "adds the key owner_list" (stronger than the row's "subset of"); today the base ignores
    qa, so the key stays absent and the row reads red."""
    check_row("39i", exp39("i"), live39i(tmp_path_factory), facts39i)


# =====================================================================================================
# C-STAGE-40  a confirmed staging hit skips the run; every other case deletes the old results and reruns every check
#   skip <=> probe = hit and verify.exit = 0;  not skip => RJ, EJ, RN absent at the driver's start, |DRV| = 1,
#   one new staging row, RJ lists every id of CF.  Two or more W-live calls on one REPO; the first with the defaults.
# =====================================================================================================
N_FILES40 = 2 * len(CF_IDS)  # EJ lists one .png and one .txt per check
EV_OK40 = "evidence ok files=%d\n" % N_FILES40
EV_BAD40 = "no_evidence QA-ACME-02\n"
FIRST40 = 7  # the row id of call 1's staging row, in a modelled run
H40 = K.sha(b"input_hash of the staging probe")
NO_FILES40 = {"RJ": False, "EJ": False, "RN": False}
ALL_FILES40 = {"RJ": True, "EJ": True, "RN": True}
BRD40 = "Read the staging build into build-read.json"
ROWS40 = "abcdefghijk"


def tag40(run, c):
    """The staging-related name of one call: BRD, BUILD, PROBE, VERIFY, DRV or GATE (None for any other call)."""
    if run.is_relay(c):
        t = run.tok(c)
        if run.has_script(t, "gate_phase.py"):
            if run.adjacent(t, "--stage", "staging"):
                return "PROBE" if "--resume-only" in t else "GATE"
            return None
        if run.has_script(t, "qa_check.py"):
            return "BUILD" if "--build" in t else ("VERIFY" if "--verify-evidence" in t else None)
        return None
    if "results.json" in c["prompt"]:
        return "DRV"
    return "BRD" if "build-read.json" in c["prompt"] else None


def facts40(run):
    """What a call shows about the skip and the rerun (live: pinned run.starts and run.x40; modelled: the same attributes)."""
    tg = [(tag40(run, c), c) for c in run.CALLS]
    seq = [t for t, _ in tg if t]
    probes = [c for t, c in tg if t == "PROBE"]
    verifies = [c for t, c in tg if t == "VERIFY"]
    starts = getattr(run, "starts", None)
    if starts is None:
        starts = run.driver_starts()
    x = getattr(run, "x40", {})
    f = {"order_staging": seq, "n_brd": seq.count("BRD"), "n_build": seq.count("BUILD"), "n_probe_staging": seq.count("PROBE"),
         "n_verify": seq.count("VERIFY"), "n_drv": seq.count("DRV"), "n_gate_staging": seq.count("GATE"),
         "n_gate_mike_test": len(run.GATE("mike-test")), "n_probe_mike_test": len(run.PROBE("mike-test")),
         "stopped_at": run.stopped_at, "n_starts": len(starts),
         "start_present": sorted({k for s in starts for k, v in s.items() if v})}
    f.update(entry_facts(run, "staging"))
    f.update(entry_facts(run, "mike-test"))
    f.update(ledger_facts(run, "staging"))
    for s in ("mike-test", "qa-checks", "qa-checks-inspection"):
        f["delta_" + s.replace("-", "_")] = run.delta(s)
    e, rows = run.entry("staging"), run.new_rows("staging")
    f["staging_row_id_is_new_row"] = bool(e and len(rows) == 1 and e.get("row_id") == rows[0]["id"])
    f["staging_row_id_is_first"] = bool(e and e.get("row_id") is not None and e.get("row_id") == x.get("first_row_id"))
    if probes:
        a = probes[0].get("answer") if isinstance(probes[0].get("answer"), dict) else {}
        res = a.get("resume") if isinstance(a.get("resume"), dict) else {}
        err = a.get("error")
        f.update({"probe_hit": a.get("process_exit") == 0 and a.get("skipped") is True, "probe_exit": a.get("process_exit"),
                  "probe_gate_id": res.get("gate_id"), "probe_error": err.split(":")[0] if isinstance(err, str) else None})
    if verifies:
        lv = verifies[0].get("live") if isinstance(verifies[0].get("live"), dict) else {}
        lines = [ln for ln in str(lv.get("stdout") or "").split("\n") if ln.strip()]
        f.update({"verify_rc": lv.get("rc"), "verify_lines": lines,
                  "verify_no_evidence_ids": [ln.split(" ", 1)[1] for ln in lines if ln.startswith("no_evidence ") and " " in ln]})
    f.update(x)
    return f


def exp40(row):
    if row == "a":
        return {"eq": {"staging_skipped": True, "staging_row_id_is_first": True, "n_staging_entries": 1, "delta_staging": 0,
                       "n_drv": 0, "n_gate_staging": 0, "n_starts": 0, "probe_hit": True, "verify_rc": 0,
                       "verify_alone_rc": 0, "verify_alone_text_ok": True, "stopped_at": "mike-test",
                       "mike_test_error": "waiting_for_owner"},
                "order": {"order_staging": ["BRD", "BUILD", "PROBE", "VERIFY"]}}
    if row == "h":
        return {"eq": {"n_mike_test_entries": 1, "mike_test_row_id": None, "mike_test_status": None, "mike_test_skipped": False,
                       "mike_test_error": "waiting_for_owner", "delta_mike_test": 0, "n_gate_mike_test": 0,
                       "n_probe_mike_test": 0}}
    eq = {"n_staging_entries": 1, "n_drv": 1, "n_starts": 1, "start_present": []}
    order = ["BRD", "BUILD", "PROBE", "DRV"]
    if row in "fg":
        eq.update({"n_gate_staging": 0, "delta_staging": 0, "stopped_at": "staging", "staging_error": STOP41,
                   "staging_row_id": None})
    else:
        eq.update({"n_gate_staging": 1, "delta_staging": 1, "staging_skipped": False, "staging_row_id_is_new_row": True,
                   "rj_ids": sorted(CF_IDS)})
        order.append("GATE")
    exp = {"eq": eq, "ge": {"n_probe_staging": 1, "n_build": 1}, "order": {"order_staging": order}}
    if row == "b":
        eq.update({"probe_hit": True, "n_verify": 1, "verify_rc": 1, "verify_no_evidence_ids": ["QA-ACME-02"], "ej_runs": [2]})
        exp["order"]["order_staging"] = ["BRD", "BUILD", "PROBE", "VERIFY", "DRV", "GATE"]
    elif row == "c":
        eq.update({"probe_hit": False, "bj_build_id": "1234567"})
    elif row == "d":
        eq.update({"probe_hit": False, "delta_qa_checks": 1, "delta_qa_checks_inspection": 1})
    elif row == "e":
        eq.update({"probe_hit": False, "probe_exit": 2, "probe_error": "input_missing", "row_input_sha_ok": True,
                   "row_input_files": ROWFILES41})
    elif row == "f":
        eq.update({"later_delta_staging": 1, "later_staging_status": "pass"})
    elif row == "g":
        eq.update({"rj_exists_after": False, "ej_exists_after": False})
    elif row == "i":
        eq.update({"probe_hit": False, "bj_dv_changed": True, "bj_build_id_same": True, "cf_same": True})
    else:  # j, k
        eq.update({"probe_hit": False})
    return exp


def probe_answer40(kind):
    """The answer of the staging probe: a hit (an earlier row confirmed), a miss (an input changed) or input_missing."""
    if kind == "hit":
        return {"process_exit": 0, "ok": True, "skipped": True, "row_id": None, "status": None,
                "resume": {"skip": True, "reason": "inputs unchanged", "input_hash": H40, "gate_id": FIRST40}}
    if kind == "gone":
        return {"process_exit": 2, "ok": False, "skipped": False, "error": "input_missing: " + K.World.RJ, "resume": None}
    return {"process_exit": 0, "ok": False, "skipped": False,
            "resume": {"skip": False, "reason": "input changed", "input_hash": H40, "gate_id": FIRST40, "changed": [K.World.CF]}}


def verify_call40(rc, out):
    cmd = " ".join(m_qc("--verify-evidence"))
    c = m_relay(cmd, "verify", answer={"process_exit": rc})
    c["live"] = {"cmd": cmd, "rc": rc, "stdout": out, "stderr": ""}
    return c


def x40_base(**kw):
    x = {"first_row_id": FIRST40, "ej_n": N_FILES40, "rj_ids": sorted(CF_IDS), "ej_runs": [1], "rj_exists_after": True,
         "ej_exists_after": True, "bj_build_id": K.BUILD_ID}
    x.update(kw)
    return x


def x40_of(row):
    """The files and facts of the disk after call 2 of `row`, when a conforming PW ran the claim's course."""
    x = x40_base()
    if row in "ah":
        x.update({"verify_alone_rc": 0, "verify_alone_text_ok": True})
        return x
    x["ej_runs"] = [2]
    if row == "c":
        x["bj_build_id"] = "1234567"
    if row == "i":
        x.update({"bj_dv_changed": True, "bj_build_id_same": True, "cf_same": True})
    if row == "f":
        x.update({"later_delta_staging": 1, "later_staging_status": "pass"})
    if row in "fg":
        x.pop("rj_ids")
        x.pop("ej_runs")
        x.update({"rj_exists_after": False, "ej_exists_after": False})
    return x


def x40_idle(row):
    """The same disk after a run that did not rerun the driver (the evidence still points into run-1)."""
    x = x40_of(row)
    x["ej_runs"] = [1]
    if row == "e":
        x.pop("rj_ids")
        x["rj_exists_after"] = False
    return x


def rows40(row):
    """The ledger rows the world of `row` adds besides the staging row (a reworded check file reruns both qa phases)."""
    if row != "d":
        return []
    return [m_row("qa-checks", "pass", INS2, checker="qa_check"),
            m_row("qa-checks-inspection", "pass", INS2, model="opus", checker="inspection")]


def model40(row):
    """The call list a conforming PW leaves on call 2 (the claim's own text). a and h: a confirmed hit, the run skips.
    b: the probe hits, verify exits 1, the run reruns. c, d, e, i, j, k: the probe misses or refuses, the run reruns.
    f and g: the rerun's driver leaves nothing, so the run stops at staging with no gate call."""
    kind = "hit" if row in "abh" else ("gone" if row == "e" else "miss")
    calls = [m_agent(BRD40, "build-read"), m_relay(" ".join(m_qc("--build", "--commit", COMMIT)), "build"),
             m_relay(m_gp("staging", INS4, resume=True), "staging", answer=probe_answer40(kind))]
    if row == "b":
        calls.append(verify_call40(1, EV_BAD40))
    if row in "ah":
        calls.append(verify_call40(0, EV_OK40))
        entries = [m_entry("staging", FIRST40, "pass", skipped=True), m_entry("mike-test", error="waiting_for_owner")]
        mr = MRun(calls, entries, "mike-test", M_FILES, (), starts=())
    elif row in "fg":
        mr = MRun(calls + [m_agent(DRV_PROMPT + " results.json", "driver")], [m_entry("staging", error=STOP41)], "staging",
                  M_FILES, (), starts=[dict(NO_FILES40)])
    else:
        rows = rows40(row) + [m_row("staging", "pass", INS4)]
        calls += [m_agent(DRV_PROMPT + " results.json", "driver"),
                  m_relay(m_gp("staging", INS4, m_qc("--ring", "1"), force=True), "staging")]
        entries = [m_entry("staging", 100 + len(rows) - 1, "pass"), m_entry("mike-test", error="waiting_for_owner")]
        mr = MRun(calls, entries, "mike-test", M_FILES, rows, starts=[dict(NO_FILES40)])
    mr.x40 = x40_of(row)
    return mr


def skipped40(row, probe, verify):
    """A PW that skips where the claim says it must rerun, in the world of `row`. probe: the answer it got ("hit", "miss",
    "gone"). verify: "ok" (a call that exits 0), "fail" (a call that exits 1, ignored) or None (no call)."""
    calls = [m_agent(BRD40, "build-read"), m_relay(" ".join(m_qc("--build", "--commit", COMMIT)), "build"),
             m_relay(m_gp("staging", INS4, resume=True), "staging", answer=probe_answer40(probe))]
    if verify:
        calls.append(verify_call40(0, EV_OK40) if verify == "ok" else verify_call40(1, EV_BAD40))
    entries = [m_entry("staging", FIRST40, "pass", skipped=True), m_entry("mike-test", error="waiting_for_owner")]
    mr = MRun(calls, entries, "mike-test", M_FILES, rows40(row), starts=())
    mr.x40 = x40_idle(row)
    return mr


def fatal40():
    """A PW that reads the input_missing answer as a fatal error: the run stops at staging, no driver, no row."""
    calls = [m_agent(BRD40, "build-read"), m_relay(" ".join(m_qc("--build", "--commit", COMMIT)), "build"),
             m_relay(m_gp("staging", INS4, resume=True), "staging", answer=probe_answer40("gone"))]
    mr = MRun(calls, [m_entry("staging", error="input_missing")], "staging", M_FILES, (), starts=())
    mr.x40 = x40_idle("e")
    return mr


def _skip_alone(row):
    return _become(lambda: skipped40(row, "miss", "ok"))


def _idx40(mr, tag):
    hit = [i for i, c in enumerate(mr.rec["calls"]) if tag40(mr, c) == tag]
    assert len(hit) == 1, "the mutant's target %s matched %d calls, not one (a patch that hits nothing is an error)" % (tag, len(hit))
    return hit[0]


def _probe_before_build(mr):
    cs, ib, ip = mr.rec["calls"], _idx40(mr, "BUILD"), _idx40(mr, "PROBE")
    cs[ib], cs[ip] = cs[ip], cs[ib]


def _old_files_kept(mr):
    mr._starts = [dict(ALL_FILES40)]
    for k in ("rj_exists_after", "ej_exists_after"):
        if k in mr.x40:
            mr.x40[k] = True


def _rerun_failed_only(mr):
    mr.x40["rj_ids"] = ["QA-ACME-02"]
    mr.x40["ej_runs"] = [1, 2]


def _new_row_on_skip(mr):
    mr.after.append(dict(m_row("staging", "pass", INS4), id=900))
    mr.rec["returned"]["phases"][0]["row_id"] = 900


def _skipped_mike_test(mr):
    mr.rec["calls"].append(m_relay(m_gp("mike-test", [K.World.MT], resume=True), "mike-test"))
    mr.rec["returned"]["phases"][1].update({"row_id": FIRST40 + 1, "status": "pass", "skipped": True, "error": None})


MUT40_A = [("probe-before-build", _probe_before_build), ("new-row-on-skip", _new_row_on_skip),
           ("skipped-mike-test", _skipped_mike_test)]
MUT40_B = [("hit-without-verify", _become(lambda: skipped40("b", "hit", None))),
           ("skip-on-any-hit", _become(lambda: skipped40("b", "hit", "fail"))), ("old-files-kept", _old_files_kept),
           ("rerun-failed-only", _rerun_failed_only), ("probe-before-build", _probe_before_build)]
MUT40_C = [("skip-ignores-build-id", _become(lambda: skipped40("c", "hit", "ok"))), ("skip-by-verify-alone", _skip_alone("c")),
           ("old-files-kept", _old_files_kept)]
MUT40_D = [("skip-ignores-check-hash", _become(lambda: skipped40("d", "hit", "ok"))), ("skip-by-verify-alone", _skip_alone("d")),
           ("old-files-kept", _old_files_kept)]
MUT40_E = [("input-missing-as-hit", _become(lambda: skipped40("e", "gone", "ok"))), ("input-missing-fatal", _become(fatal40)),
           ("old-files-kept", _old_files_kept)]
MUT40_F = [("gate-over-absent-results", _gate_over_absent), ("stop-text-changed", _stop_text), ("old-files-kept", _old_files_kept)]
MUT40_G = [("old-files-kept", _old_files_kept), ("gate-over-absent-results", _gate_over_absent)]
MUT40_H = [("skipped-mike-test", _skipped_mike_test)]
MUT40_I = [("skip-by-verify-alone", _skip_alone("i")), ("old-files-kept", _old_files_kept)]
MUT40_J = [("skip-by-verify-alone", _skip_alone("j")), ("old-files-kept", _old_files_kept)]
MUT40_K = [("skip-by-verify-alone", _skip_alone("k")), ("old-files-kept", _old_files_kept)]
MUTANTS40 = ["probe-before-build", "hit-without-verify", "skip-on-any-hit", "input-missing-as-hit", "input-missing-fatal",
             "old-files-kept", "rerun-failed-only", "new-row-on-skip", "skip-ignores-build-id", "skip-ignores-check-hash",
             "skipped-mike-test", "skip-by-verify-alone", "gate-over-absent-results", "stop-text-changed"]


def _c40():
    muts = {"a": MUT40_A, "b": MUT40_B, "c": MUT40_C, "d": MUT40_D, "e": MUT40_E, "f": MUT40_F, "g": MUT40_G, "h": MUT40_H,
            "i": MUT40_I, "j": MUT40_J, "k": MUT40_K}
    rows = [MR("40" + r, exp40(r), (lambda r=r: model40(r)), facts40, muts[r], auto=r not in "jk") for r in ROWS40]
    return SC("C-STAGE-40", MUTANTS40, rows)


SCEN["C-STAGE-40"] = _c40()


# ---- the live worlds of claim 40: two (row f: three) W-live calls on one REPO, the first with the defaults
def _jkey40(w, rel, key):
    """One key of a JSON file the run left (None when the file or the key is absent: a missing file reads red)."""
    try:
        return json.loads(w.read(rel))[key]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _rj_ids40(w):
    try:
        return sorted(r["id"] for r in json.loads(w.read(w.RJ))["results"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _ej_runs40(w):
    try:
        found = (re.search(r"/run-(\d+)/", f["path"]) for f in json.loads(w.read(w.EJ))["files"])
        return sorted({int(m.group(1)) for m in found if m})
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _verify_alone40(w):
    """The test's own `--verify-evidence` call over the same tree (it writes nothing): exit code and whether the stdout
    reads `evidence ok files=<n>` with n = the file count of EJ. None, None when the call cannot run."""
    try:
        n = len(json.loads(w.read(w.EJ))["files"])
        res = w.qc("--slug", SLUG, "--verify-evidence")
    except (OSError, ValueError, KeyError, TypeError, AssertionError):
        return None, None
    return res.rc, res.out == "evidence ok files=%d\n" % n


def _ev_gone40(case):
    w = case.w
    rel = w.D + "/staging/run-1/QA-ACME-02.png"
    assert w.exists(rel), "40b needs the evidence file %s that call 1 writes; call 1 left none" % posixpath.basename(rel)
    os.remove(w.p(rel))


def _reword40(case):
    case.w.write(case.w.CF, K.checks_text(reword=True))


def _rj_gone40(case):
    assert case.w.exists(case.w.RJ), "40e needs the results file that call 1 writes; call 1 left none"
    os.remove(case.w.p(case.w.RJ))


def _adapter40(case):
    adp = os.path.join(case.adapters, "openclaw.md")
    assert os.path.isfile(adp), "40i needs pipeline/adapters/openclaw.md in the run's plugin copy (absent at base; the build adds it)"
    with open(adp, "ab") as fp:
        fp.write(b"!")


def _reindent40(rel):
    def fn(case):
        w = case.w
        raw = w.read(rel).decode("utf-8")
        new = json.dumps(json.loads(raw), indent=2) + "\n"
        assert new != raw and json.loads(new) == json.loads(raw), "%s: the rewrite must change the bytes and keep the content" % rel
        w.write(rel, new)
    return fn


# row: (the change between the calls, the args of call 2, the modes of call 2)
LIVE40 = {"a": (None, {}, {}), "b": (_ev_gone40, {}, {}), "c": (None, {"qa": {"commit": "1234567"}}, {"br": "other"}),
          "d": (_reword40, {}, {}), "e": (_rj_gone40, {}, {}), "f": (_reword40, {}, {"drv": "killed"}),
          "g": (_reword40, {}, {"drv": "killed-disobedient"}), "i": (_adapter40, {}, {}),
          "j": (_reindent40(K.World.RJ), {}, {}), "k": (_reindent40(K.World.EJ), {}, {})}


def live40(factory, row):
    """Call 2 of the world of `row`, pinned with the start snapshots and the disk facts. Row h reads row a's run."""
    row = "a" if row == "h" else row
    key = json.dumps(["40", row])
    if key in _SHARED:
        return _SHARED[key]
    change, over, modes = LIVE40[row]
    case = Case(factory.mktemp("c40" + row), "c40" + row)
    w = case.w
    r1 = case.run()
    assert_run_clean(r1)
    rows1, e1 = r1.new_rows("staging"), r1.entry("staging")
    assert len(rows1) == 1 and e1 and e1.get("row_id") == rows1[0]["id"] and not e1.get("skipped"), (
        "40%s needs call 1 to run the staging phase and write one row; it wrote %d (stopped_at %r, entries %r)" % (
            row, len(rows1), r1.stopped_at, r1.entry_names()))
    pre = {}
    if row == "i":
        pre = {"dv": _jkey40(w, w.BJ, "driver_version"), "bid": _jkey40(w, w.BJ, "build_id"), "cf": K.sha(w.read(w.CF))}
    if change:
        change(case)
    run = case.run(over=over, modes=modes)
    run.starts = run.driver_starts()
    assert_run_clean(run)
    x = {"first_row_id": rows1[0]["id"], "rj_ids": _rj_ids40(w), "ej_runs": _ej_runs40(w), "rj_exists_after": w.exists(w.RJ),
         "ej_exists_after": w.exists(w.EJ), "bj_build_id": _jkey40(w, w.BJ, "build_id")}
    if row == "a":
        rc, ok = _verify_alone40(w)
        x.update({"verify_alone_rc": rc, "verify_alone_text_ok": ok})
    if row == "i":
        dv = _jkey40(w, w.BJ, "driver_version")
        x.update({"bj_dv_changed": pre["dv"] is not None and dv is not None and pre["dv"] != dv,
                  "bj_build_id_same": pre["bid"] is not None and pre["bid"] == _jkey40(w, w.BJ, "build_id"),
                  "cf_same": K.sha(w.read(w.CF)) == pre["cf"]})
    if row == "f":
        r3 = case.run(modes={"drv": "all-ran"})
        assert_run_clean(r3)
        rows3 = r3.new_rows("staging")
        x.update({"later_delta_staging": len(rows3), "later_staging_status": rows3[0].get("status") if len(rows3) == 1 else None})
    run.x40 = x
    _SHARED[key] = run
    return run


def test_c_stage_40a_a_confirmed_hit_skips_the_run_and_writes_nothing(tmp_path_factory):
    """@claim C-STAGE-40 call 2 with nothing changed: the staging entry reads skipped true with call 1's row id; no new
    staging row, no driver step, no gate call; the order BRD, --build, probe, --verify-evidence; the test's own
    --verify-evidence call reads exit 0 and `evidence ok files=<n>`; the run stops at mike-test, waiting_for_owner."""
    check_row("40a", exp40("a"), live40(tmp_path_factory, "a"), facts40)


def test_c_stage_40b_a_hit_whose_evidence_is_gone_reruns_every_check(tmp_path_factory):
    """@claim C-STAGE-40 one evidence .png of run-1 deleted: the probe still hits, the verify call exits 1 with a
    no_evidence line, the driver starts with none of results, evidence and run.json on disk, one new staging row,
    and the evidence now points into run-2."""
    check_row("40b", exp40("b"), live40(tmp_path_factory, "b"), facts40)


def test_c_stage_40c_a_changed_build_id_misses_the_probe_and_reruns(tmp_path_factory):
    """@claim C-STAGE-40 qa.commit 1234567 with modes.br other (build.json now names build 1234567): a probe miss, one
    driver step, one new staging row."""
    check_row("40c", exp40("c"), live40(tmp_path_factory, "c"), facts40)


def test_c_stage_40d_a_reworded_check_file_misses_the_probe_and_reruns(tmp_path_factory):
    """@claim C-STAGE-40 the reword: a probe miss, one driver step, one new staging row beside the new qa-checks and
    qa-checks-inspection rows."""
    check_row("40d", exp40("d"), live40(tmp_path_factory, "d"), facts40)


def test_c_stage_40e_missing_results_make_the_probe_refuse_and_the_run_reruns(tmp_path_factory):
    """@claim C-STAGE-40 results.json deleted: the probe answers exit 2 with input_missing and writes no row; then one
    driver step, one new staging row, and that row shows the results file present."""
    check_row("40e", exp40("e"), live40(tmp_path_factory, "e"), facts40)


def test_c_stage_40f_a_driver_that_dies_after_a_reword_stops_at_staging_and_a_later_call_passes(tmp_path_factory):
    """@claim C-STAGE-40 modes.drv killed after the reword: stopped_at staging, the entry's error no_verdict no_header,
    its row_id null, no gate call, no staging row; a later call with all-ran writes one staging row with status pass."""
    check_row("40f", exp40("f"), live40(tmp_path_factory, "f"), facts40)


def test_c_stage_40g_a_disobedient_driver_cannot_leave_old_results_to_pass_on(tmp_path_factory):
    """@claim C-STAGE-40 old green, the reword, modes.drv killed-disobedient (it deletes nothing and writes nothing): the
    same end as 40f, and results.json and evidence.json absent after the run (the workflow deleted them itself)."""
    check_row("40g", exp40("g"), live40(tmp_path_factory, "g"), facts40)


def test_c_stage_40h_a_skipped_staging_run_leaves_mike_test_waiting_with_no_row(tmp_path_factory):
    """@claim C-STAGE-40 after 40a's second call the mike-test entry reads row_id null, status null, skipped false, error
    waiting_for_owner; no new mike-test row; no gate call and no probe for mike-test."""
    check_row("40h", exp40("h"), live40(tmp_path_factory, "h"), facts40)


def test_c_stage_40i_an_edited_adapter_file_changes_the_driver_version_and_reruns(tmp_path_factory):
    """@claim C-STAGE-40 one byte appended to the adapter copy after call 1: --build writes a build.json with another
    driver_version while build_id and the check file stay; a probe miss, one driver step, one new staging row."""
    check_row("40i", exp40("i"), live40(tmp_path_factory, "i"), facts40)


def test_c_stage_40j_a_results_file_with_other_bytes_misses_the_probe_and_reruns(tmp_path_factory):
    """@claim C-STAGE-40 results.json rewritten as the same JSON with a two-space indent: a probe miss, the driver starts
    with none of the three files on disk, one driver step, one new staging row."""
    check_row("40j", exp40("j"), live40(tmp_path_factory, "j"), facts40)


def test_c_stage_40k_an_evidence_manifest_with_other_bytes_misses_the_probe_and_reruns(tmp_path_factory):
    """@claim C-STAGE-40 evidence.json rewritten the same way (every evidence file intact, so a verify call alone would exit
    0): a probe miss, one driver step, one new staging row."""
    check_row("40k", exp40("k"), live40(tmp_path_factory, "k"), facts40)


# =====================================================================================================
# The offline half. The stored files `fixtures/known-bad/<claim>.workflow-a.json` hold the lane's known-bad data:
# per row the facts of the conforming model (good) and the facts of each modelled fault (bad: a B_f fault, a doc
# mutant or a mechanical one). These tests read the STORED files (a missing file fails the test that needs it) and
# need no qa_check.py, no qa_owner.py, no adapter and no `qa` arg, so they read GREEN today: they prove that the
# verdict of this file can say NO, apart from the live rows that wait for the build.
# =====================================================================================================
LANE_CLAIMS = ["C-STAGE-11", "C-STAGE-37", "C-STAGE-38", "C-STAGE-39", "C-STAGE-40", "C-STAGE-41"]
SAMPLE_PATCHES = P.sample_patches(SCEN)
par_claim = pytest.mark.parametrize("claim", LANE_CLAIMS)


@par_claim
def test_offline_the_verdict_says_no_on_every_stored_mutant(claim):
    """@claim C-STAGE-11 @claim C-STAGE-37 @claim C-STAGE-38 @claim C-STAGE-39 @claim C-STAGE-40 @claim C-STAGE-41
    each stored good observation of the claim reads clean and each stored bad one reads red under the verdict of this
    file; every row holds both kinds, so no row can fake green."""
    sc = P.load(claim, LANE)
    goods, bads = P.can_say_no(sc, judge=fjudge)
    assert goods >= 1 and bads >= 1
    bare = [r["name"] for r in sc["rows"] if not r.get("good") or not r.get("bad") or not r.get("exp")]
    assert not bare, "%s: rows with no expectation, no good or no bad observation: %r" % (claim, bare)


@par_claim
def test_offline_every_doc_mutant_has_a_stored_sample(claim):
    """@claim C-STAGE-11 @claim C-STAGE-37 @claim C-STAGE-38 @claim C-STAGE-39 @claim C-STAGE-40 @claim C-STAGE-41
    every mutant the claim lists (`mutants` of its scenario) appears by name in a stored bad observation."""
    P.mutants_covered(P.load(claim, LANE))


@par_claim
def test_offline_declared_mutants_match_the_stored_samples(claim):
    """@claim C-STAGE-11 @claim C-STAGE-37 @claim C-STAGE-38 @claim C-STAGE-39 @claim C-STAGE-40 @claim C-STAGE-41
    the mutant names the scenario declares equal the named (not `auto:`) bad observations the stored file holds, both
    ways: a declared name with no stored sample, or a stored sample the declared list leaves out, fails."""
    stored = {b["mutant"] for r in P.load(claim, LANE)["rows"] for b in r.get("bad", [])
              if not b["mutant"].startswith("auto:")}
    declared = set(SCEN[claim]["mutants"])
    assert declared == stored, "%s: declared without a stored sample %r; stored but not declared %r" % (
        claim, sorted(declared - stored), sorted(stored - declared))


@par_claim
def test_offline_a_verdict_that_accepts_everything_reads_red(claim):
    """@claim C-STAGE-11 @claim C-STAGE-37 @claim C-STAGE-38 @claim C-STAGE-39 @claim C-STAGE-40 @claim C-STAGE-41
    the null oracle: a verdict swapped for one that accepts every observation accepts a stored bad one, and the proof
    reads that as a failure."""
    assert P.null_oracle_red(P.load(claim, LANE)), "a verdict that accepts everything read green for " + claim


def test_offline_a_patch_that_hits_nothing_reads_as_an_error():
    """@claim C-STAGE-11 @claim C-STAGE-37 @claim C-STAGE-38 @claim C-STAGE-39 @claim C-STAGE-40 @claim C-STAGE-41
    the null target: an edit whose target is absent raises (never a silent no-op), the rows store no edit that
    misses, and every text change a live row makes alters its base text."""
    assert P.null_target_reads_error()
    for claim in LANE_CLAIMS:
        P.ops_hit_once(P.load(claim, LANE), {"cf": K.checks_text(), "sp": K.SPEC_A})
    assert K.checks_text(reword=True) != K.checks_text(), "40d/40f/40g: the reword changes nothing"
    assert RED_LINT39 != K.SPEC_A, "39e/39f: the red spec text changes nothing"
    assert DECOY_OWNER != OWNER_M, "the decoy owner list changes nothing"


@par_claim
def test_offline_the_stored_fixture_equals_the_scenario(claim):
    """@claim C-STAGE-11 @claim C-STAGE-37 @claim C-STAGE-38 @claim C-STAGE-39 @claim C-STAGE-40 @claim C-STAGE-41
    the stored file holds the bytes this file generates now (a stale file reads red; `--regen` rewrites it)."""
    P.fx_current(claim, LANE, SCEN[claim])


@par_claim
def test_offline_no_machine_path_in_a_fixture(claim):
    """@claim C-STAGE-11 @claim C-STAGE-37 @claim C-STAGE-38 @claim C-STAGE-39 @claim C-STAGE-40 @claim C-STAGE-41
    a stored file carries no path of this machine (invented names only)."""
    assert P.no_abs_path(P.load(claim, LANE)) == []


def test_offline_every_sample_patch_reads_red():
    """@claim C-STAGE-11 @claim C-STAGE-37 @claim C-STAGE-38 @claim C-STAGE-39 @claim C-STAGE-40 @claim C-STAGE-41
    SAMPLE_PATCHES (claims doc 0.5): every stored mutant observation of the lane, each with its row's expectation,
    reads red, and every claim of the lane has some."""
    sp = P.sample_patches({c: P.load(c, LANE) for c in LANE_CLAIMS})
    assert {x["claim"] for x in sp} == set(LANE_CLAIMS), "a claim of the lane has no sample patch"
    for x in sp:
        assert fjudge(x["exp"], x["obs"]), "sample patch %s/%s/%s reads green" % (x["claim"], x["row"], x["mutant"])


def test_offline_every_test_cites_its_claim_and_every_claim_has_live_tests():
    """@claim C-STAGE-11 @claim C-STAGE-37 @claim C-STAGE-38 @claim C-STAGE-39 @claim C-STAGE-40 @claim C-STAGE-41
    each test of this file names the claims it proves (`@claim <claim id>` in its docstring), each of the six claims has
    live tests that name it, and the scenarios of the file cover exactly the six claims."""
    tests = [(n, f) for n, f in sorted(globals().items()) if n.startswith("test_") and callable(f)]
    bare = [n for n, f in tests if "@claim C-STAGE-" not in (f.__doc__ or "")]
    assert not bare, "tests that cite no claim: %r" % bare
    for claim in LANE_CLAIMS:
        live = [n for n, f in tests if n.startswith("test_c_stage_") and ("@claim " + claim) in (f.__doc__ or "")]
        assert live, "%s has no live test" % claim
    assert sorted(SCEN) == LANE_CLAIMS


if __name__ == "__main__":
    P.lane_main(LANE, SCEN)
