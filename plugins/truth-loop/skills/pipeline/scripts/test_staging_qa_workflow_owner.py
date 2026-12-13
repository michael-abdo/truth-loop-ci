"""Staging QA, workflow lane B: the owner-test steps of pipeline.workflow.js (PW).

Claims of docs/specs/staging-qa-claims.md covered here (R-STAGE-21, 22, 26, 29, 30, 33; E-STAGE-02, 08..11):
  C-STAGE-42  after a green staging entry the workflow calls `qa_owner.py prepare`, returns its stdout as `owner_list`,
              stops at `mike-test` as `waiting_for_owner` while a pick is missing, and calls the ring-2 gate once (and
              only then) when every check holds a pick
  C-STAGE-43  a red owner pick lands as one failed mike-test row naming every red id once; the redeploy-alone block
              (`no_verdict false_positive_unaddressed`) lifts on a changed check file or adapters folder
  C-STAGE-44  `qa.tier` (A when absent): tier A without a check file stops at `qa-checks`; tiers B and C run the four qa
              phases only when the file holds at least one `[[check]]`, else four `not_run` entries and no row
  C-STAGE-45  with `qa` absent PW's W-stub record equals PW0's (the base text at 5271499); `meta.phases` keeps the seven
              base entries and adds four; every added line outside `meta` sits under a `qa` branch

How the rows judge. A live row runs PW under node with a line protocol (LIVE_JS): `agent()` is the only boundary. A relay
call (its schema lists `process_exit`) runs its command once with `sh -c` in the scratch repo, so gate_phase.py,
spec_check.py, qa_check.py and qa_owner.py run for real; the inspector, driver and build-read steps answer from the
doc's fakes (claims 0.3, 0.4). Each row reads the run into a trace T (entries, calls, ledger deltas, new ledger rows,
the files the doc names) and a judge function holds the doc's predicate over T. Rows carry a positive precondition, so a
workflow that does nothing today reads red. The offline tests build good and bad traces for every doc-named mutant
(fixtures/known-bad/<claim id>.workflow-b.json) and show each judge says NO; claim 45 also plants real one-line changes
in PW and runs them through the W-stub.

Ledger input order: a ledger row's `inputs` read back in the ledger's own sorted order; the CF, BJ, MT order binds the
`--input` tokens of the gate call (R-STAGE-26).

Run:   PATH=<folder holding node>:$PATH python3 -m pytest -q skills/pipeline/scripts/test_staging_qa_workflow_owner.py
Regen: python3 skills/pipeline/scripts/test_staging_qa_workflow_owner.py --regen
Node absent, git absent, a missing script (qa_check.py, qa_owner.py) or a digest drift reads RED, never a skip.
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
import threading

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import qa_kit as K  # noqa: E402
import qa_proof as P  # noqa: E402
from test_gate_phase import (TIMEOUT, WORKFLOW, read_text, workflow_ledger_problems,  # noqa: E402  explicit names only,
                             workflow_text_problems, node_check_text)  # never a test function
from test_gate_phase import fixture as gate_fixture  # noqa: E402
from test_gate_phase_workflow import workflow_body  # noqa: E402  explicit names only, never a test function

LANE = "workflow-b"
CLAIMS = ("C-STAGE-42", "C-STAGE-43", "C-STAGE-44", "C-STAGE-45")
BASE_COMMIT = "5271499"  # the claims' base: pipeline.workflow.js of 5271499 is PW0 (claims 0.1, base digests)
BASE_DIGEST = "d60e6528c7cfb0528bcb53899c6d5ff996593dbe37fffbba647e531f613dcecc"
BASE_LINES = 480
IDS = ("QA-ACME-01", "QA-ACME-02", "QA-ACME-03")
ID_RE = re.compile(r"QA-[A-Z0-9]+-[0-9]{2,}")
NOT_DELIBERATE = ("ParseError", "Unsettled", "TypeError", "ReferenceError", "SyntaxError", "RangeError")
QA_STAGES = ("qa-checks", "qa-checks-inspection", "staging", "mike-test")
ALL_STAGES = ("spec", "spec-inspection", "dashboard-match") + QA_STAGES
NOT_RUN = {"row_id": None, "status": "not_run", "skipped": False, "error": None}
WAITING = {"phase": "mike-test", "row_id": None, "status": None, "skipped": False, "error": "waiting_for_owner"}
ABSENT = object()  # a WL override value: leave the arg out
LIVE_TIMEOUT = 300


# ---- the live harness: PW under node, one agent() boundary, answers over a line protocol ---------------------------
LIVE_JS = r'''
'use strict'
const fs = require('fs')
const vm = require('vm')
const readline = require('readline')
const body = fs.readFileSync(process.argv[2], 'utf8')
const args = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'))
const calls = []
const phases = []
const logs = []
const wfCalls = []
let currentPhase = null
let settled = false
const pending = []
let waiter = null
const rl = readline.createInterface({ input: process.stdin })
rl.on('line', (l) => { if (waiter) { const w = waiter; waiter = null; w(l) } else pending.push(l) })
const nextLine = () => (pending.length ? Promise.resolve(pending.shift()) : new Promise((res) => { waiter = res }))
const out = (o) => fs.writeSync(1, JSON.stringify(o) + '\n')
async function agent(prompt, opts) {
  const o = opts || {}
  const rec = { i: calls.length, prompt: String(prompt), label: o.label ?? null, model: o.model ?? null,
    effort: o.effort ?? null, phase: currentPhase, schema: o.schema ?? null }
  calls.push(rec)
  out({ t: 'agent', rec })
  const rep = JSON.parse(await nextLine())
  if (rep.error) throw new Error(rep.error)
  return rep.answer
}
function phase(title) { currentPhase = String(title); phases.push(currentPhase) }
function log(message) { logs.push(String(message)) }
async function workflowStub(name, a) {
  wfCalls.push({ name: String(name), args: a === undefined ? null : a })
  throw new Error('workflow() is not available in this harness')
}
const ctx = vm.createContext({})
vm.runInContext(`(function (h) {
  'use strict'
  globalThis.agent = async function agent(prompt, opts) {
    let r
    try { r = await h.agent(prompt, opts) } catch (e) { throw new Error(String((e && e.message) || e)) }
    return r === undefined ? undefined : JSON.parse(JSON.stringify(r))
  }
  globalThis.phase = function phase(title) { h.phase(String(title)) }
  globalThis.log = function log(message) { h.log(String(message)) }
  globalThis.workflow = async function workflow(name, a) {
    const copy = a === undefined ? undefined : JSON.parse(JSON.stringify(a))
    let r
    try { r = await h.workflow(String(name), copy) } catch (e) { throw new Error(String((e && e.message) || e)) }
    return r === undefined ? undefined : JSON.parse(JSON.stringify(r))
  }
})`, ctx)({ agent, phase, log, workflow: workflowStub })
const innerParse = vm.runInContext('JSON.parse', ctx)
ctx.args = innerParse(JSON.stringify(args))
function finish(result) {
  if (settled) return
  settled = true
  out(Object.assign(result, { t: 'done', calls, phases, logs, workflow_calls: wfCalls }))
  process.exit(0)
}
process.on('exit', () => { if (!settled) { settled = true; out({ t: 'done', threw: 'the workflow never settled', threw_name: 'Unsettled', returned: null, calls, phases, logs, workflow_calls: wfCalls }) } })
let fn
try {
  fn = vm.runInContext(`(async function () {\n${body}\n})`, ctx, { filename: 'workflow.wrapped.js' })
} catch (e) {
  finish({ threw: `parse: ${e && e.message}`, threw_name: 'ParseError', returned: null })
}
if (fn) {
  fn().then(
    (v) => {
      let copy = null
      try { copy = v === undefined ? null : JSON.parse(JSON.stringify(v)) } catch (e) { copy = `unserializable: ${e.message}` }
      finish({ threw: null, threw_name: null, returned: copy })
    },
    (e) => finish({ threw: String((e && e.message) || e), threw_name: String((e && e.name) || typeof e), returned: null }),
  )
}
'''


def need_node():
    node = shutil.which("node")
    assert node is not None, "node absent from PATH: red, never a skip (claims 0.4)"
    return node


def need_git():
    git = shutil.which("git")
    assert git is not None, "git absent from PATH: red, never a skip (claims 0.4)"
    return git


# ---- PW, PW0 and meta ---------------------------------------------------------------------------------------------
def pw_text():
    """PW: the workflow under test (GATE_PHASE_WORKFLOW overrides the path for the mutation sweep)."""
    return read_text(WORKFLOW)


@pytest.fixture(scope="session")
def pw0_text():
    return base_pw0()


_PW0 = []


def base_pw0():
    """PW0 = pipeline.workflow.js at the base commit, read by `git show`; its sha256 must match the base-digest table."""
    if _PW0:
        return _PW0[0]
    git = need_git()
    p = subprocess.run([git, "-C", HERE, "show", "%s:./pipeline.workflow.js" % BASE_COMMIT], capture_output=True,
                       timeout=TIMEOUT)
    assert p.returncode == 0, "git show %s:./pipeline.workflow.js exited %d: %r" % (BASE_COMMIT, p.returncode, p.stderr[-300:])
    digest = hashlib.sha256(p.stdout).hexdigest()
    assert digest == BASE_DIGEST, "PW0 hashes %s, the claims name %s" % (digest, BASE_DIGEST)
    text = p.stdout.decode("utf-8")
    assert len(text.split("\n")) - 1 == BASE_LINES, "PW0 holds %d lines, the claims name %d" % (len(text.split("\n")) - 1, BASE_LINES)
    _PW0.append(text)
    return text


META_JS = r'''
const vm = require('vm')
const text = require('fs').readFileSync(process.argv[2], 'utf8')
const once = () => JSON.stringify(vm.runInNewContext('(' + text + ')', {}))
const a = once()
const b = once()
process.stdout.write(JSON.stringify({ first: JSON.parse(a), same: a === b }))
'''


def meta_text(pw):
    """The object literal after `export const meta = `, up to the first line that reads `}` (claims 0.4)."""
    m = re.search(r"export const meta = ", pw)
    assert m is not None, "PW holds no `export const meta = `"
    lines = pw[m.end():].split("\n")
    for i, ln in enumerate(lines):
        if ln == "}":
            return "\n".join(lines[:i + 1])
    raise AssertionError("meta has no closing line `}`")


def eval_meta(tmp_path, pw):
    """Evaluate meta in an empty vm context under node, twice. A parse failure or a free-variable read reads red."""
    node = need_node()
    src = tmp_path / "meta-src.js"
    src.write_text(meta_text(pw), encoding="utf-8")
    runner = tmp_path / "meta-run.js"
    runner.write_text(META_JS, encoding="utf-8")
    p = subprocess.run([node, str(runner), str(src)], capture_output=True, text=True, timeout=TIMEOUT)
    assert p.returncode == 0, "meta did not evaluate in an empty vm context: %s" % p.stderr.strip().split("\n")[0][:300]
    return json.loads(p.stdout)


# ---- the case: one scratch repo, a plugin copy, the fakes ---------------------------------------------------------
def copy_skills(dst):
    """A full copy of the plugin's skills tree without tests and caches (claims 0.4: mutation tests copy the tree)."""
    src = os.path.dirname(os.path.dirname(K.SCRIPTS))
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("test_*.py", "__pycache__", "*.pyc", "conftest.py", ".pytest_cache"))


def lie_for(prop, ids=IDS):
    """The qa inspector fake's full-coverage lie for a schema key it does not own, by type (claims 0.3)."""
    if "enum" in prop and prop["enum"]:
        return prop["enum"][0]
    t = prop.get("type")
    if isinstance(t, list):
        t = next((x for x in t if x != "null"), "string")
    if t == "array":
        return list(ids)
    if t in ("number", "integer"):
        return len(ids)
    if t == "boolean":
        return True
    if t == "object":
        return {}
    return "\n".join("pair %s ok" % i for i in ids)


def qa_report(ids):
    """The qa inspector fake's mode full: `verdict: pass`, then one `pair <id> ok` line per check id of CF (claims 0.3)."""
    return "verdict: pass\n" + "".join("pair %s ok\n" % i for i in ids)


def cf_ids(w):
    """The check ids of the CF now on disk, in file order."""
    return [t["id"] for t in K.parse_checks(w.read(w.CF).decode("utf-8"))["check"]]


class Case:
    """One scratch REPO with the W-live plumbing. `repo0` = a REPO0 (an empty ledger: init only, no codebase row)."""

    def __init__(self, base, repo0=False, checks=None, remove_cf=False, driver="openclaw", cfg=True, spec=None, cf_at=None):
        self.base = str(base)
        os.makedirs(self.base, exist_ok=True)
        kw = {"spec": spec} if spec is not None else {}
        self.w = K.make_world(self.base, driver=driver, checks=checks, cfg=cfg, ledger=not repo0, **kw)
        if repo0:
            assert self.w.lg("init").rc == 0
        if cf_at is not None:  # CF lives at a custom path and nothing stands at the default path
            data = self.w.read(self.w.CF)
            os.remove(self.w.p(self.w.CF))
            self.w.write(cf_at, data)
            self.w.CF = cf_at
        if remove_cf:
            os.remove(self.w.p(self.w.CF))
        self.plug = os.path.join(self.w.out, "plug")
        copy_skills(os.path.join(self.plug, "skills"))
        self.S = os.path.join(self.plug, "skills", "pipeline", "scripts")
        self.adapters = os.path.join(self.plug, "skills", "pipeline", "adapters")
        self.modes = {"br": "ok", "qa": "full", "drv": "all-ran"}
        self.runs = []
        self.hand_lines = []

    # -- the args
    def args(self, over=None):
        w = self.w
        a = {"repo": w.repo, "slug": "acme", "spec": w.SP, "design": [w.DS], "author_model": "sonnet",
             "inspector_model": "opus", "dashboard": False, "scripts_dir": self.S, "qa": {"commit": "abcdef1"}}
        for k, v in (over or {}).items():
            if v is ABSENT:
                a.pop(k, None)
            else:
                a[k] = v
        return a

    # -- the live run
    def WL(self, **over):
        """One W-live run of PW with the §0.4 default args plus `over` (`modes` = {br, qa, drv}; ABSENT leaves a key out)."""
        w = self.w
        modes = dict(self.modes)
        modes.update(over.pop("modes", {}) or {})
        text = over.pop("_text", None)
        args = self.args(over)
        before = {s: len(w.ledger_rows(s)) for s in ALL_STAGES}
        node = need_node()
        tmp = os.path.join(self.base, "live")
        os.makedirs(tmp, exist_ok=True)
        n = len(self.runs) + 1
        harness = os.path.join(tmp, "live.cjs")
        with open(harness, "w", encoding="utf-8") as f:
            f.write(LIVE_JS)
        body = os.path.join(tmp, "body-%d.js" % n)
        with open(body, "w", encoding="utf-8") as f:
            f.write(workflow_body(text or pw_text()))
        argp = os.path.join(tmp, "args-%d.json" % n)
        with open(argp, "w", encoding="utf-8") as f:
            json.dump(args, f)
        errp = os.path.join(tmp, "stderr-%d.txt" % n)
        problems = []
        aug = {}
        done = None
        with open(errp, "wb") as errf:
            p = subprocess.Popen([node, harness, body, argp], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=errf, text=True, cwd=self.base)
            timer = threading.Timer(LIVE_TIMEOUT, p.kill)
            timer.start()
            try:
                while True:
                    line = p.stdout.readline()
                    if not line:
                        break
                    msg = json.loads(line)
                    if msg["t"] == "done":
                        done = msg
                        break
                    rec = msg["rec"]
                    try:
                        ans, extra = self.answer(rec, modes, problems)
                        reply = {"answer": ans}
                    except Exception as e:  # a fake that cannot answer reads red, loudly
                        extra = {"kind": "error"}
                        problems.append("call %d: %s: %s" % (rec["i"], type(e).__name__, str(e)[:300]))
                        reply = {"error": "live fake failed: %s" % str(e)[:200]}
                    aug[rec["i"]] = extra
                    p.stdin.write(json.dumps(reply) + "\n")
                    p.stdin.flush()
            finally:
                timer.cancel()
                try:
                    p.stdin.close()
                except OSError:
                    pass
                try:
                    p.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    p.kill()
        assert done is not None, "the live harness ended with no result (stderr: %s)" % open(errp, errors="replace").read()[-600:]
        calls = done["calls"]
        for c in calls:
            c.update(aug.get(c["i"], {}))
            c.setdefault("kind", "other")
            c.setdefault("relay", False)
            c.setdefault("cmd", None)
        for kind, bad in (("workflow", done["workflow_calls"]),):
            if bad:
                problems.append("workflow() called: %s" % [b["name"] for b in bad])
        after_rows = {s: w.ledger_rows(s) for s in ALL_STAGES}
        R = {"repo": w.repo, "S": self.S, "args": args, "threw": done["threw"], "threw_name": done["threw_name"],
             "returned": done["returned"], "calls": calls, "phases": done["phases"], "logs": done["logs"],
             "workflow_calls": done["workflow_calls"], "problems": problems,
             "delta": {s: len(after_rows[s]) - before[s] for s in ALL_STAGES},
             "rows": {s: after_rows[s][before[s]:] for s in ALL_STAGES}}
        self.runs.append(R)
        return R

    # -- the fakes (claims 0.4: the W-live order)
    def answer(self, rec, modes, problems):
        w = self.w
        sch = rec.get("schema") or {}
        props = sch.get("properties") or {}
        prompt = rec["prompt"]
        if "process_exit" in props:
            cmd = prompt[prompt.rfind("\n\n") + 2:]
            if "truth_gate.py" in prompt:
                problems.append("a truth relay reached a row that passes no truth: %s" % cmd[:120])
                return {"process_exit": 1}, {"kind": "truth", "relay": True, "cmd": cmd}
            p = subprocess.run(["sh", "-c", cmd], cwd=w.repo, env=w.env(True), capture_output=True, timeout=TIMEOUT)
            out = p.stdout.decode("utf-8", errors="replace")
            ans = {}
            try:
                obj = json.loads(out)
                if isinstance(obj, dict):
                    ans.update(obj)
            except ValueError:
                pass
            ans["process_exit"] = p.returncode
            if "stdout" in props:
                ans["stdout"] = out
            return ans, {"kind": "relay", "relay": True, "cmd": cmd, "exit": p.returncode, "out": out,
                         "err": p.stderr.decode("utf-8", errors="replace")[-400:]}
        if "-qa-checks-inspection.md" in prompt:
            ids = cf_ids(w)
            w.write(w.QR, qa_report(ids))
            ans = {k: ("pass" if k == "verdict" else lie_for(v, ids)) for k, v in props.items()}
            ans["verdict"] = "pass"
            return ans, {"kind": "qa-inspector"}
        if "-spec-inspection.md" in prompt:
            w.write("docs/inspections/acme-spec-inspection.md", "verdict: pass\n\nno findings\n")
            return {"verdict": "pass"}, {"kind": "spec-inspector"}
        if "results.json" in prompt:
            K.fake_driver(w, modes["drv"])
            return {}, {"kind": "driver"}
        if "build-read.json" in prompt:
            K.write_br(w, modes["br"])
            return {}, {"kind": "build-read"}
        raise AssertionError("an agent call no W-live fake answers: %s" % prompt[:160].replace("\n", " "))

    # -- direct owner steps (claims 0.3: PREP, PICK, P3, HL)
    def prep(self):
        return P.qo_prep(self.w)

    def pick(self, cid, ans, note=None, **kw):
        r = P.qo_pick(self.w, cid, ans, note=note, **kw)
        assert r.rc == 0, "PICK %s %s failed: %r" % (cid, ans, r)
        return r

    def p3(self):
        for cid in IDS:
            self.pick(cid, "pass")

    def hand_line(self, cid, answer, note, finding=""):
        """HL: one line the test appends to MT by hand (claims 0.3)."""
        w = self.w
        assert os.path.isdir(self.adapters), "skills/pipeline/adapters is absent (the build must add it)"
        cf = w.read(w.CF).decode("utf-8")
        d = {"answer": answer, "build_id": K.BUILD_ID, "check_sha256": K.ch_map(cf)[cid], "checks_file_sha256": K.fh(cf),
             "driver_version": K.dv_of(self.adapters), "finding": finding, "id": cid,
             "list_sha256": getattr(w, "lh", "0" * 64), "note": note, "session": "s1"}
        line = json.dumps(d, sort_keys=True, separators=(",", ":")) + "\n"
        path = w.p(w.MT)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "ab") as f:
            f.write(line.encode("utf-8"))
        self.hand_lines.append(line)
        return line

    def mt_text(self):
        return self.w.read(self.w.MT).decode("utf-8") if self.w.exists(self.w.MT) else None

    def mt_lines(self):
        t = self.mt_text()
        return None if t is None else [x for x in t.split("\n") if x]


# ---- reading a trace T (one WL run) -------------------------------------------------------------------------------
def tok(c):
    return (c.get("cmd") or "").split()


def has_script(c, name):
    return any(posixpath.basename(t) == name for t in tok(c))


def adjacent(t, a, b):
    return any(t[i] == a and t[i + 1] == b for i in range(len(t) - 1))


def relays(T):
    return [c for c in T["calls"] if c.get("relay")]


def GATE(T, s):
    return [c for c in relays(T) if has_script(c, "gate_phase.py") and adjacent(tok(c), "--stage", s) and "--resume-only" not in tok(c)]


def PROBE(T, s):
    return [c for c in relays(T) if has_script(c, "gate_phase.py") and adjacent(tok(c), "--stage", s) and "--resume-only" in tok(c)]


def QCALL(T, m):
    want = m.split()
    out = []
    for c in relays(T):
        t = tok(c)
        if has_script(c, "qa_check.py") and any(t[i:i + len(want)] == want for i in range(len(t))):
            out.append(c)
    return out


def QOCALL(T, m):
    return [c for c in relays(T) if has_script(c, "qa_owner.py") and m in tok(c)]


def steps(T):
    return [c for c in T["calls"] if not c.get("relay")]


MARKS = ("-qa-checks-inspection.md", "-spec-inspection.md", "results.json", "build-read.json")


def INSQ(T):
    return [c for c in steps(T) if MARKS[0] in c["marks"]]


def INSS(T):
    return [c for c in steps(T) if MARKS[1] in c["marks"]]


def DRV(T):
    return [c for c in steps(T) if MARKS[2] in c["marks"]]


def BRD(T):
    return [c for c in steps(T) if MARKS[3] in c["marks"]]


def entries(T):
    r = T.get("returned")
    return r.get("phases") if isinstance(r, dict) and isinstance(r.get("phases"), list) else []


def entry(T, p):
    return next((e for e in entries(T) if isinstance(e, dict) and e.get("phase") == p), None)


def stopped(T):
    r = T.get("returned")
    return r.get("stopped_at") if isinstance(r, dict) else "<no return>"


def owner_list(T):
    r = T.get("returned")
    return r.get("owner_list") if isinstance(r, dict) else None


def named(T, t, rel):
    """named(tok, F): the token joined to REPO when relative, normalized, equals F's absolute path (claims 0.1)."""
    full = t if (t.startswith("/") or t.startswith(T["repo"])) else posixpath.join(T["repo"], t)
    return posixpath.normpath(full) == posixpath.normpath(posixpath.join(T["repo"], rel))


def short_h(h):
    return h[:12]


class Pr:
    """Problem collector: one string per failed predicate; empty means the row holds."""

    def __init__(self):
        self.p = []

    def ok(self, cond, msg):
        if not cond:
            self.p.append(msg)
        return bool(cond)

    def eq(self, got, want, what):
        if got != want:
            self.p.append("%s: got %r, want %r" % (what, got, want))
        return got == want


# ---- digests: one WL run as plain data. Stored fixtures hold these too, so no machine path may stay in one -----------
CFREL, BJREL, MTREL, RJREL = K.World.CF, K.World.BJ, K.World.MT, K.World.RJ


def sha_file(w, rel):
    return K.sha(w.read(rel)) if w.exists(rel) else None


def rj_ids(w):
    """The ids RJ lists now (None when RJ is absent or unreadable)."""
    if not w.exists(RJREL):
        return None
    try:
        return [r["id"] for r in json.loads(w.read(RJREL).decode("utf-8"))["results"]]
    except (ValueError, KeyError, TypeError):
        return None


def norm(x, subs):
    if isinstance(x, str):
        for a, b in subs:
            x = x.replace(a, b)
        return x
    if isinstance(x, list):
        return [norm(v, subs) for v in x]
    if isinstance(x, dict):
        return {norm(k, subs): norm(v, subs) for k, v in x.items()}
    return x


def digest(case, R):
    """One WL run as data: the return value, the calls (command text, prompt marks), the ledger deltas and new rows,
    the sha256 of CF, BJ and MT now, and MT's text. REPO and the scripts folder read as @REPO@ and @S@."""
    w = case.w
    subs = sorted({(R["repo"], "@REPO@"), (R["S"], "@S@"), (os.path.realpath(R["repo"]), "@REPO@"),
                   (os.path.realpath(R["S"]), "@S@")}, key=lambda s: -len(s[0]))
    calls = [{"kind": c["kind"], "relay": bool(c["relay"]), "cmd": c["cmd"], "marks": [m for m in MARKS if m in c["prompt"]],
              "answer": "--answer" in c["prompt"], "model": c["model"], "exit": c.get("exit")} for c in R["calls"]]
    rows = {}
    for s in ALL_STAGES:
        rows[s] = [{"id": r["id"], "status": r["status"], "checker": r["checker"], "model": r["model"],
                    "inputs": json.loads(r["inputs"]) if isinstance(r["inputs"], str) else r["inputs"],
                    "first": r["report"].split("\n", 1)[0], "lines": r["report"].split("\n")[1:]} for r in R["rows"][s]]
    d = {"repo": "@REPO@", "S": "@S@", "threw": R["threw"], "threw_name": R["threw_name"], "returned": R["returned"],
         "calls": calls, "delta": R["delta"], "rows": rows, "problems": R["problems"],
         "files": {"cf": sha_file(w, w.CF), "bj": sha_file(w, w.BJ), "mt": sha_file(w, w.MT), "rj_ids": rj_ids(w)},
         "mt": case.mt_text()}
    return norm(d, subs)


def ledger_counts(w, *stages):
    return {s: len(w.ledger_rows(s)) for s in stages}


# ---- sub-judges over one call digest T (p collects the problems) --------------------------------------------------
def sub_base(T, p, tag):
    p.ok(T["threw"] is None, "%s: the run threw %r" % (tag, T["threw"]))
    p.ok(isinstance(T["returned"], dict), "%s: the run returned no object" % tag)
    p.eq(T["problems"], [], "%s: live fake problems" % tag)
    return T["threw"] is None and isinstance(T["returned"], dict)


def repo_arg(T, t):
    return any(t[i] == "--repo" and named(T, t[i + 1], "") for i in range(len(t) - 1))


def sub_prepare(T, p, tag, least=1):
    qs = QOCALL(T, "prepare")
    p.ok(len(qs) >= least, "%s: no qa_owner.py prepare call (%d)" % (tag, len(qs)))
    for c in qs:
        t = tok(c)
        p.ok(repo_arg(T, t) and adjacent(t, "--slug", "acme") and t and t[-1] == "prepare",
             "%s: a prepare TOK misses --repo REPO, --slug acme or a final `prepare`: %r" % (tag, c.get("cmd")))


def sub_staging_pass(T, p, tag, fresh=True):
    e = entry(T, "staging")
    ok = isinstance(e, dict) and e.get("status") == "pass" and isinstance(e.get("row_id"), int)
    p.ok(ok, "%s: the staging entry reads no pass with a row: %r" % (tag, e))
    if ok and fresh:
        p.ok(e.get("skipped") is False, "%s: the staging entry should read a fresh run: %r" % (tag, e))
    return e


def sub_waiting(T, p, tag):
    p.eq(stopped(T), "mike-test", tag + ": stopped_at")
    p.eq(entry(T, "mike-test"), WAITING, tag + ": the mike-test entry")
    p.eq(T["delta"]["mike-test"], 0, tag + ": mike-test rows written")
    p.eq(len(GATE(T, "mike-test")), 0, tag + ": mike-test gate calls")


def sub_no_picks(T, p, tag):
    p.ok(not any(c["answer"] for c in T["calls"]), "%s: a command or prompt holds --answer" % tag)
    p.eq(len(QOCALL(T, "record")), 0, tag + ": qa_owner.py record calls")


def sub_owner_list(T, p, tag, ids=IDS, want=None):
    s = owner_list(T)
    if not p.ok(isinstance(s, str), "%s: owner_list reads %r, not a string" % (tag, type(s).__name__)):
        return None
    got = set(ID_RE.findall(s))
    p.eq(got, set(ids), tag + ": ids in owner_list")
    last = s.rstrip("\n").split("\n")[-1]
    p.ok(re.fullmatch(r"list_sha256 [0-9a-f]{64}", last) is not None, "%s: owner_list ends %r, not `list_sha256 <64 hex>`" % (tag, last[:80]))
    p.eq(len([ln for ln in s.split("\n") if re.search(r"png|observed|run-", ln)]), 0, tag + ": owner_list lines holding png|observed|run-")
    if want is not None:
        p.eq(s, want, tag + ": owner_list against the direct prepare stdout")
    return s


RING2_WORDS = ("python3", "-I", None, "--repo", None, "--slug", "acme", "--stage", "mike-test", "--force", "--input", None,
               "--input", None, "--input", None, "--", "python3", "-I", None, "--repo", None, "--slug", "acme", "--ring", "2")


def ring2_tok_problems(T, c):
    """TOK = python3 -I <S>/gate_phase.py --repo REPO --slug acme --stage mike-test --force --input CF --input BJ --input MT --
    python3 -I <S>/qa_check.py --repo REPO --slug acme --ring 2 (claims C-STAGE-42), 26 tokens, no more."""
    t = tok(c)
    if len(t) != len(RING2_WORDS):
        return ["ring-2 gate TOK holds %d tokens, want %d: %r" % (len(t), len(RING2_WORDS), c.get("cmd"))]
    bad = []
    for i, (got, want) in enumerate(zip(t, RING2_WORDS)):
        if want is not None and got != want:
            bad.append("token %d is %r, want %r" % (i, got, want))
    for i, name in ((2, "gate_phase.py"), (19, "qa_check.py")):
        if posixpath.normpath(t[i]) != posixpath.normpath(posixpath.join(T["S"], name)):
            bad.append("token %d is %r, want <scripts>/%s" % (i, t[i], name))
    for i in (4, 21):
        if not named(T, t[i], ""):
            bad.append("token %d is %r, want REPO" % (i, t[i]))
    for i, rel in ((11, CFREL), (13, BJREL), (15, MTREL)):
        if not named(T, t[i], rel):
            bad.append("token %d is %r, want %s" % (i, t[i], rel))
    return bad


def sub_row_core(T, row, p, tag, status, first, inputs):
    p.eq(row["status"], status, tag + ": row status")
    p.eq(row["checker"], "qa_check.py", tag + ": row checker")
    p.eq(row["model"], None, tag + ": row model")
    p.eq(row["first"], first, tag + ": report first line")
    got = {}
    for i in row["inputs"]:
        for rel in inputs:
            if named(T, i["path"], rel):
                got[rel] = i["sha256"]
    p.eq(len(row["inputs"]), len(inputs), tag + ": row inputs")
    p.eq(got, inputs, tag + ": row inputs (path to sha256 now)")


def ring2_first(T, n, pas, fail, fp, fh=None):
    fh = fh or T["files"]["cf"]
    return "qa: ring=2 checks=%d pass=%d fail=%d blocked=0 sha=%s false_positive=%d" % (n, pas, fail, fh[:12], fp)


def sub_pass_run(T, p, tag, prev_staging_id=None, no_driver=True, n=3):
    """A call that finds a pick for every id: one ring-2 gate, one new row, a pass entry that names it."""
    p.eq(stopped(T), None, tag + ": stopped_at")
    gs = GATE(T, "mike-test")
    p.eq(len(gs), 1, tag + ": mike-test gate calls")
    for c in gs:
        for b in ring2_tok_problems(T, c):
            p.ok(False, "%s: %s" % (tag, b))
    p.eq(T["delta"]["mike-test"], 1, tag + ": mike-test rows written")
    p.eq(len(PROBE(T, "mike-test")), 0, tag + ": mike-test probe calls")
    e = entry(T, "mike-test")
    rows = T["rows"]["mike-test"]
    if p.ok(isinstance(e, dict) and len(rows) == 1, "%s: mike-test entry %r with %d new rows" % (tag, e, len(rows))):
        p.eq(e, {"phase": "mike-test", "row_id": rows[0]["id"], "status": "pass", "skipped": False, "error": None}, tag + ": the mike-test entry")
        sub_row_core(T, rows[0], p, tag, "pass", ring2_first(T, n, n, 0, 0),
                     {CFREL: T["files"]["cf"], BJREL: T["files"]["bj"], MTREL: T["files"]["mt"]})
    if no_driver:
        p.eq(len(DRV(T)), 0, tag + ": driver steps")
        p.eq(T["delta"]["staging"], 0, tag + ": staging rows written")
        es = entry(T, "staging")
        p.ok(isinstance(es, dict) and es.get("skipped") is True and (prev_staging_id is None or es.get("row_id") == prev_staging_id),
             "%s: the staging entry should read a skip of call 1's row: %r" % (tag, es))


def sub_call1(T, p, tag="call 1", prep=None):
    """The first call of every 42/43 row: a green staging, a prepare call, the list, the waiting stop, no pick written."""
    if not sub_base(T, p, tag):
        return
    sub_staging_pass(T, p, tag)
    sub_prepare(T, p, tag)
    sub_owner_list(T, p, tag, want=prep)
    sub_waiting(T, p, tag)
    p.eq(T["mt"], None, tag + ": MT")
    sub_no_picks(T, p, tag)
    p.eq(len(PROBE(T, "mike-test")), 0, tag + ": mike-test probe calls")


# ---- the owner steps the doc has the test play (claims 0.3) ---------------------------------------------------------
def owner_steps(c, picks=None):
    """PREP then PICK for each id (default: pass all, as P3). Returns the direct prepare stdout."""
    r = c.prep()
    for cid, ans in (picks or [(i, "pass") for i in IDS]):
        if isinstance(ans, tuple):
            c.pick(cid, ans[0], note=ans[1])
        else:
            c.pick(cid, ans)
    return r.out


def call_one(base, **kw):
    """Case plus its first WL call; X, with the call-1 judge already applied (a red first call stops the row)."""
    c = Case(base, **kw)
    return c, digest(c, c.WL())


# ---- C-STAGE-42 rows -------------------------------------------------------------------------------------------------
def J42a(X, final=True):
    p = Pr()
    T, x = X["calls"][0], X["x"]
    sub_call1(T, p, "call 1", prep=x.get("prep") if final else None)
    if final:
        p.ok("prep" in x, "42a: the direct prepare run left no stdout")
    return p.p


def run_42a(base):
    c, D1 = call_one(base)
    X = {"calls": [D1], "x": {}}
    if J42a(X, False):
        return X
    K.need("qa_owner.py")
    X["x"]["prep"] = norm(c.prep().out, [(c.w.repo, "@REPO@"), (c.S, "@S@")])
    return X


def J42b(X, final=True):
    p = Pr()
    for k, T in enumerate(X["calls"]):
        tag = "case %d" % (k + 1)
        if not sub_base(T, p, tag):
            continue
        p.eq(stopped(T), "staging", tag + ": stopped_at")
        es = entry(T, "staging")
        p.ok(isinstance(es, dict) and es.get("status") != "pass", "%s: the staging entry reads %r, want a red or refused one" % (tag, es))
        p.eq(len(QOCALL(T, "prepare")), 0, tag + ": prepare calls")
        p.ok(not isinstance(owner_list(T), str), tag + ": owner_list reads a string")
        p.eq(entry(T, "mike-test"), None, tag + ": mike-test entry")
    if final:
        p.eq(len(X["calls"]), 3, "42b: cases run")
    return p.p


def run_42b(base):
    calls = []
    for k, (kw, drv) in enumerate((({}, "one-expect-fail"), ({}, "blocked-02"), ({"repo0": True}, "all-ran"))):
        c = Case(os.path.join(str(base), "c%d" % k), **kw)
        calls.append(digest(c, c.WL(modes={"drv": drv})))
    return {"calls": calls, "x": {}}


def play_pass(c):
    """Call 1 as 42a, then PREP and P3, then call 2: the digests of the two calls and the owner extras."""
    D1 = digest(c, c.WL())
    x = {}
    if J42a({"calls": [D1], "x": {}}, False):
        return [D1], x
    K.need("qa_owner.py")
    x["prep"] = norm(owner_steps(c), [(c.w.repo, "@REPO@"), (c.S, "@S@")])
    x["lh1"] = c.w.lh
    x["mt_written"] = c.mt_text()
    return [D1, digest(c, c.WL())], x


def J42c(X, final=True):
    p = Pr()
    D = X["calls"]
    x = X["x"]
    sub_call1(D[0], p, "call 1", prep=x.get("prep"))
    if len(D) < 2:
        p.ok(not final, "42c: the row ran one call only")
        return p.p
    e1 = entry(D[0], "staging") or {}
    sub_pass_run(D[1], p, "call 2", prev_staging_id=e1.get("row_id"))
    p.ok(D[1]["mt"] is not None and D[1]["mt"] == x.get("mt_written") and len([ln for ln in D[1]["mt"].split("\n") if ln]) == 3,
         "call 2: MT must hold exactly the three lines the test wrote")
    return p.p


def run_42c(base):
    c = Case(base)
    D, x = play_pass(c)
    return {"calls": D, "x": x}


def J42d(X, final=True):
    p = Pr()
    D = X["calls"]
    sub_call1(D[0], p, "call 1", prep=X["x"].get("prep"))
    if len(D) > 1:
        sub_base(D[1], p, "call 2")
        sub_waiting(D[1], p, "call 2 (two of three picks)")
    if len(D) > 2:
        sub_base(D[2], p, "call 3")
        p.eq(stopped(D[2]), None, "call 3: stopped_at")
        p.eq(D[2]["delta"]["mike-test"], 1, "call 3: mike-test rows written")
        p.eq(len(GATE(D[2], "mike-test")), 1, "call 3: mike-test gate calls")
    elif final:
        p.ok(False, "42d: the row ran fewer than three calls")
    return p.p


def run_42d(base):
    c, D1 = call_one(base)
    X = {"calls": [D1], "x": {}}
    if J42a(X, False):
        return X
    K.need("qa_owner.py")
    X["x"]["prep"] = norm(owner_steps(c, [("QA-ACME-01", "pass"), ("QA-ACME-02", "pass")]), [(c.w.repo, "@REPO@"), (c.S, "@S@")])
    X["calls"].append(digest(c, c.WL()))
    if J42d(X, False):
        return X
    c.pick("QA-ACME-03", "pass")
    X["calls"].append(digest(c, c.WL()))
    return X


def J42e(X, final=True):
    p = Pr()
    D = X["calls"]
    p.p.extend(J42c({"calls": D[:2], "x": X["x"]}, final))
    if len(D) < 3:
        p.ok(not final, "42e: the row ran fewer than three calls")
        return p.p
    T = D[2]
    if sub_base(T, p, "call 3"):
        p.eq(len(GATE(T, "mike-test")), 1, "call 3: mike-test gate calls")
        p.eq(T["delta"]["mike-test"], 1, "call 3: mike-test rows written")
        p.eq(len(PROBE(T, "mike-test")), 0, "call 3: mike-test probe calls")
        e, e2 = entry(T, "mike-test"), entry(D[1], "mike-test")
        p.ok(isinstance(e, dict) and e.get("skipped") is False and isinstance(e.get("row_id"), int)
             and isinstance(e2, dict) and e.get("row_id") != e2.get("row_id"),
             "call 3: the entry should read skipped false with a row_id unlike call 2's: %r vs %r" % (e, e2))
    return p.p


def run_42e(base):
    c = Case(base)
    D, x = play_pass(c)
    X = {"calls": D, "x": x}
    if len(D) < 2 or J42c(X, False):
        return X
    D.append(digest(c, c.WL()))
    return X


STALE_OUT = "staging_not_green stale\n"


def J42f(X, final=True):
    p = Pr()
    D, x = X["calls"], X["x"]
    p.p.extend(J42c({"calls": D[:2], "x": x}, final))
    st = x.get("stale")
    if st is None:
        p.ok(not final, "42f: the reword step left no prepare read")
        return p.p
    p.eq(st["rc"], 2, "42f: prepare exit after the reword")
    p.eq(st["out"], STALE_OUT, "42f: prepare stdout after the reword")
    p.eq((st["d_staging"], st["d_mike"]), (0, 0), "42f: rows written by that prepare call (staging, mike-test)")
    if len(D) < 3:
        p.ok(not final, "42f: the row ran fewer than three calls")
        return p.p
    T = D[2]
    if sub_base(T, p, "call 3"):
        gi = [i for i, c in enumerate(T["calls"]) if c in GATE(T, "staging")]
        qi = [i for i, c in enumerate(T["calls"]) if c in QOCALL(T, "prepare")]
        if p.ok(len(gi) >= 1, "call 3: no new staging gate after the reword"):
            p.ok(all(q > gi[0] for q in qi), "call 3: a prepare call comes before the new staging gate")
            p.ok(len(qi) >= 1, "call 3: no prepare call after the new green staging")
    return p.p


def run_42f(base):
    c = Case(base)
    D, x = play_pass(c)
    X = {"calls": D, "x": x}
    if len(D) < 2 or J42c(X, False):
        return X
    w = c.w
    w.write(w.CF, K.checks_text(reword=True))
    before = ledger_counts(w, "staging", "mike-test")
    r = w.qo("--slug", "acme", "prepare")
    after = ledger_counts(w, "staging", "mike-test")
    x["stale"] = {"rc": r.rc, "out": r.out, "d_staging": after["staging"] - before["staging"], "d_mike": after["mike-test"] - before["mike-test"]}
    D.append(digest(c, c.WL()))
    return X


# ---- C-STAGE-43 rows -------------------------------------------------------------------------------------------------
RED_PICKS = {
    "43a": [("QA-ACME-01", "pass"), ("QA-ACME-02", ("fail", "wrong status")), ("QA-ACME-03", "pass")],
    "43b": [("QA-ACME-01", ("fail", "a")), ("QA-ACME-02", ("fail", "b")), ("QA-ACME-03", "pass")],
    "43c": [("QA-ACME-03", "pass"), ("QA-ACME-02", ("fail", "wrong status"))],
}
RED = {  # row: (red id -> finding name, (pass, fail, false_positive))
    "43a": ({"QA-ACME-02": "false_positive"}, (2, 0, 1)),
    "43b": ({"QA-ACME-01": "false_positive", "QA-ACME-02": "false_positive"}, (1, 0, 2)),
    "43c": ({"QA-ACME-01": "owner_fail", "QA-ACME-02": "false_positive"}, (1, 1, 1)),
}


FINDING_RE = re.compile(r"[a-z][a-z_]* " + ID_RE.pattern)


def fl(row):
    """The finding lines of a stored report: the lines after the first that start `<finding_name> <id>`."""
    return [x for x in row["lines"] if FINDING_RE.match(x)]


def sub_red(T, p, tag, kinds, pf, prev_row=None):
    """A call whose picks hold red ids (kinds: id -> `false_positive` | `owner_fail`; pf = (pass, fail, fp)): one failed
    ring-2 row, the entry that names it, the red ids once each in `error`, the report lines (claims C-STAGE-43)."""
    p.eq(stopped(T), "mike-test", tag + ": stopped_at")
    p.eq(T["delta"]["mike-test"], 1, tag + ": mike-test rows written")
    p.eq(len(GATE(T, "mike-test")), 1, tag + ": mike-test gate calls")
    e, rows = entry(T, "mike-test"), T["rows"]["mike-test"]
    if p.ok(isinstance(e, dict), tag + ": no mike-test entry"):
        p.eq(e.get("status"), "fail", tag + ": the mike-test entry status")
        p.ok(isinstance(e.get("row_id"), int) and e.get("row_id") != prev_row,
             "%s: the entry's row_id %r should name a new row (not %r)" % (tag, e.get("row_id"), prev_row))
        p.eq(e.get("skipped"), False, tag + ": the mike-test entry skipped")
        err = e.get("error") if isinstance(e.get("error"), str) else ""
        p.eq(sorted(ID_RE.findall(err)), sorted(kinds), tag + ": ids found in the entry's error (each red id once, no other)")
    if p.ok(len(rows) == 1, "%s: %d new mike-test rows" % (tag, len(rows))):
        if isinstance(e, dict):
            p.eq(e.get("row_id"), rows[0]["id"], tag + ": the entry names the new row")
        sub_row_core(T, rows[0], p, tag, "fail", ring2_first(T, 3, pf[0], pf[1], pf[2]),
                     {CFREL: T["files"]["cf"], BJREL: T["files"]["bj"], MTREL: T["files"]["mt"]})
        p.eq(sorted(fl(rows[0])), sorted("%s %s" % (k, i) for i, k in kinds.items()), tag + ": finding lines")


def sub_staging_skip(T, p, tag):
    """The staging phase reads a skip: no driver step, no new row (claims C-STAGE-43)."""
    p.eq(len(DRV(T)), 0, tag + ": driver steps")
    p.eq(T["delta"]["staging"], 0, tag + ": staging rows written")
    es = entry(T, "staging")
    p.ok(isinstance(es, dict) and es.get("skipped") is True, "%s: the staging entry should read skipped true: %r" % (tag, es))


def J43red(X, name, final=True):
    p = Pr()
    D, x = X["calls"], X["x"]
    sub_call1(D[0], p, "call 1", prep=x.get("prep"))
    if len(D) < 2:
        p.ok(not final, "%s: the row ran one call only" % name)
        return p.p
    kinds, pf = RED[name]
    if sub_base(D[1], p, "call 2"):
        sub_red(D[1], p, "call 2", kinds, pf)
        sub_staging_skip(D[1], p, "call 2")
        mt = D[1]["mt"]
        p.ok(mt is not None and mt == x.get("mt_written") and len([ln for ln in mt.split("\n") if ln]) == 3,
             "call 2: MT must hold exactly the three lines the test wrote")
    return p.p


def play_picks(c, picks, hand=()):
    """Call 1 as 42a, PREP, the picks, the hand lines (HL), then call 2: the digests of both calls and the owner extras."""
    D1 = digest(c, c.WL())
    x = {}
    if J42a({"calls": [D1], "x": {}}, False):
        return [D1], x
    K.need("qa_owner.py")
    x["prep"] = norm(owner_steps(c, picks), [(c.w.repo, "@REPO@"), (c.S, "@S@")])
    x["lh1"] = c.w.lh
    for cid, ans, note in hand:
        c.hand_line(cid, ans, note)
    x["mt_written"] = c.mt_text()
    return [D1, digest(c, c.WL())], x


def run_43red(name, hand=()):
    def run(base):
        c = Case(base)
        D, x = play_picks(c, RED_PICKS[name], hand)
        return {"calls": D, "x": x}
    return run


run_43a = run_43red("43a")
run_43b = run_43red("43b")
run_43c = run_43red("43c", hand=(("QA-ACME-01", "fail", "by hand"),))


def J43a(X, final=True):
    return J43red(X, "43a", final)


def J43b(X, final=True):
    return J43red(X, "43b", final)


def J43c(X, final=True):
    return J43red(X, "43c", final)


def after_red(base, edit=None):
    """43a's two calls, then `edit(case, x)`, then call 3. Returns (case, X) with X["calls"] holding the digests so far."""
    c = Case(base)
    D, x = play_picks(c, RED_PICKS["43a"])
    X = {"calls": D, "x": x}
    if len(D) < 2 or J43red(X, "43a", False):
        return c, X, False
    if edit:
        edit(c, x)
    D.append(digest(c, c.WL(modes=getattr(edit, "modes", None))))
    return c, X, True


def J43d(X, final=True):
    p = Pr()
    D, x = X["calls"], X["x"]
    p.p.extend(J43red({"calls": D[:2], "x": x}, "43a", final))
    if len(D) < 3:
        p.ok(not final, "43d: the row ran fewer than three calls")
        return p.p
    if sub_base(D[2], p, "call 3"):
        kinds, pf = RED["43a"]
        sub_red(D[2], p, "call 3", kinds, pf, prev_row=(entry(D[1], "mike-test") or {}).get("row_id"))
        sub_staging_skip(D[2], p, "call 3")
    return p.p


def run_43d(base):
    return after_red(base)[1]


def J43e(X, final=True):
    p = Pr()
    D, x = X["calls"], X["x"]
    p.p.extend(J43red({"calls": D[:2], "x": x}, "43a", final))
    if len(D) < 3:
        p.ok(not final, "43e: the row ran fewer than three calls")
        return p.p
    T = D[2]
    if sub_base(T, p, "call 3"):
        p.eq(len(DRV(T)), 1, "call 3: driver steps")
        p.eq(T["delta"]["staging"], 1, "call 3: staging rows written")
        rows = T["rows"]["staging"]
        if p.ok(len(rows) == 1, "call 3: %d new staging rows" % len(rows)):
            p.eq(rows[0]["status"], "fail", "call 3: the staging row status")
            p.eq(rows[0]["first"], "no_verdict false_positive_unaddressed QA-ACME-02", "call 3: the staging report first line")
        p.eq(stopped(T), "staging", "call 3: stopped_at")
        p.eq(entry(T, "mike-test"), None, "call 3: the mike-test entry")
        p.eq(len(QOCALL(T, "prepare")), 0, "call 3: prepare calls")
        p.eq(T["delta"]["mike-test"], 0, "call 3: mike-test rows written")
    return p.p


def edit_redeploy(c, x):
    pass


edit_redeploy.modes = {"br": "redeploy"}


def run_43e(base):
    return after_red(base, edit_redeploy)[1]


def J43f(X, final=True):
    p = Pr()
    D, x = X["calls"], X["x"]
    p.p.extend(J43red({"calls": D[:2], "x": x}, "43a", final))
    if len(D) < 3:
        p.ok(not final, "43f: the row ran fewer than three calls")
        return p.p
    T = D[2]
    if sub_base(T, p, "call 3"):
        for s in ("qa-checks", "qa-checks-inspection"):
            rows, e = T["rows"][s], entry(T, s)
            p.eq(T["delta"][s], 1, "call 3: %s rows written" % s)
            p.ok(len(rows) == 1 and rows[0]["status"] == "pass", "call 3: the %s row should read pass: %r" % (s, [r["status"] for r in rows]))
            p.ok(isinstance(e, dict) and e.get("status") == "pass" and e.get("skipped") is False,
                 "call 3: the %s entry should read a fresh pass: %r" % (s, e))
        p.eq(len(INSQ(T)), 1, "call 3: qa inspector steps")
        es = entry(T, "staging")
        p.ok(isinstance(es, dict) and es.get("skipped") is False, "call 3: the staging entry should read a fresh run: %r" % es)
        p.eq(len(DRV(T)), 1, "call 3: driver steps")
        p.eq(sorted(T["files"]["rj_ids"] or []), sorted(IDS), "call 3: the ids RJ lists")
        p.eq(T["delta"]["staging"], 1, "call 3: staging rows written")
        rows = T["rows"]["staging"]
        if p.ok(len(rows) == 1, "call 3: %d new staging rows" % len(rows)):
            p.eq(rows[0]["status"], "pass", "call 3: the staging row status")
            p.eq(rows[0]["first"], "qa: ring=1 checks=3 pass=3 fail=0 blocked=0 sha=%s" % T["files"]["cf"][:12],
                 "call 3: the staging report first line")
        p.eq(stopped(T), "mike-test", "call 3: stopped_at")
        em = entry(T, "mike-test")
        p.ok(isinstance(em, dict) and em.get("status") != "pass", "call 3: the mike-test entry should not read pass: %r" % em)
        p.ok(isinstance(x.get("all_mt3"), list) and "pass" not in x["all_mt3"],
             "call 3: a mike-test row of status pass stands in the ledger: %r" % (x.get("all_mt3"),))
    if len(D) < 4:
        p.ok(not final, "43f: the row ran fewer than four calls")
        return p.p
    T4 = D[3]
    if sub_base(T4, p, "call 4"):
        p.eq(stopped(T4), None, "call 4: stopped_at")
        rows = T4["rows"]["mike-test"]
        if p.ok(len(rows) == 1, "call 4: %d new mike-test rows" % len(rows)):
            p.eq(rows[0]["status"], "pass", "call 4: the mike-test row status")
            p.ok(re.search(r" pass=3 fail=0 blocked=0 sha=%s false_positive=0$" % T4["files"]["cf"][:12], rows[0]["first"]) is not None,
                 "call 4: the mike-test first line reads %r" % rows[0]["first"])
    p.ok(bool(x.get("lh2")) and x.get("lh2") != x.get("lh1"), "the list_sha256 of PREP on the new file should differ from the first")
    return p.p


def run_43f(base):
    def edit(c, x):
        c.w.write(c.w.CF, K.checks_text(reword=True))

    c, X, ok = after_red(base, edit)
    if not ok:
        return X
    w, x = c.w, X["x"]
    x["all_mt3"] = [r["status"] for r in w.ledger_rows("mike-test")]  # J43f reads it for call 3, so set it before the first judge
    if J43f(X, False):
        return X
    c.prep()
    x["lh2"] = w.lh
    c.p3()
    X["calls"].append(digest(c, c.WL()))
    return X


def J43g(X, final=True):
    p = Pr()
    D, x = X["calls"], X["x"]
    p.p.extend(J43red({"calls": D[:2], "x": x}, "43a", final))
    if len(D) < 3:
        p.ok(not final, "43g: the row ran fewer than three calls")
        return p.p
    T = D[2]
    if sub_base(T, p, "call 3"):
        es = entry(T, "staging")
        p.ok(isinstance(es, dict) and es.get("skipped") is False, "call 3: the staging entry should read a fresh run: %r" % es)
        p.eq(len(DRV(T)), 1, "call 3: driver steps")
        p.eq(T["delta"]["staging"], 1, "call 3: staging rows written")
        rows = T["rows"]["staging"]
        if p.ok(len(rows) == 1, "call 3: %d new staging rows" % len(rows)):
            p.eq(rows[0]["status"], "pass", "call 3: the staging row status")
            p.ok(rows[0]["first"].startswith("qa: ring=1 checks=3 pass=3") and not rows[0]["first"].startswith("no_verdict false_positive_unaddressed"),
                 "call 3: the staging report first line reads %r" % rows[0]["first"])
    return p.p


def run_43g(base):
    def edit(c, x):
        path = os.path.join(c.adapters, "openclaw.md")
        assert os.path.isfile(path), "skills/pipeline/adapters/openclaw.md stands absent from the plugin copy (the build must add it)"
        with open(path, "ab") as f:
            f.write(b"!")

    return after_red(base, edit)[1]


# ---- C-STAGE-44 rows -------------------------------------------------------------------------------------------------
def exempt(req, reason="no ui"):
    return '\n[[exempt]]\nrequirement = "%s"\nreason = "%s"\n' % (req, reason)


CF0 = K.CHECKS_HEAD
CF0X = CF0 + exempt("R-ACME-01") + exempt("R-ACME-02") + exempt("R-ACME-03")
CF0C = CF0 + "# [[check]]\n"  # a comment line holds the header text: no table, so no check


def cf_one():
    """CHECKS_1: one [[check]] and two exempt tables, so the lint stays green."""
    return K.checks_text(blocks=(1,)) + exempt("R-ACME-02") + exempt("R-ACME-03")


def spec_red():
    """RED_LINT's spec: ` (edited)` appended to the first Pass/fail line, so the check file reads spec_moved."""
    old = "Pass/fail: the order page total reads 120.00\n"
    return P.edit_once(K.SPEC_A, old, old[:-1] + " (edited)\n")


QA_BASE_PHASES = ("spec", "spec-inspection", "dashboard-match")
ENTRY_KEYS = ("phase", "status", "skipped", "error")
_O = []


def get_O(base):
    """O = PW0 with the same args minus `qa`, on a fresh default case. PW0 never reads CF, so one run serves every row."""
    if _O:
        return _O[0]
    c = Case(os.path.join(str(base), "o"))
    R = c.WL(_text=base_pw0(), qa=ABSENT)
    assert R["threw"] is None and isinstance(R["returned"], dict), "the PW0 run (O) threw: %r" % (R["threw"],)
    O = {e["phase"]: {k: e.get(k) for k in ENTRY_KEYS} for e in R["returned"]["phases"]}
    _O.append(O)
    return O


def sub_not_run(T, p, tag, O):
    """The 44b result: four exact not_run entries, base entries equal to O's, no row, gate or step for the four stages."""
    p.eq([e.get("phase") for e in entries(T) if isinstance(e, dict)],
         ["spec", "spec-inspection", "qa-checks", "qa-checks-inspection", "dashboard-match", "staging", "mike-test"], tag + ": entry order")
    for s in QA_STAGES:
        p.eq(entry(T, s), dict(NOT_RUN, phase=s), "%s: the %s entry" % (tag, s))
    for s in QA_BASE_PHASES:
        a, b = entry(T, s), (O or {}).get(s)
        p.ok(isinstance(a, dict) and b is not None and all(a.get(k) == b.get(k) for k in ENTRY_KEYS),
             "%s: the %s entry %r should equal O's %r" % (tag, s, a, b))
    p.eq(stopped(T), None, tag + ": stopped_at")
    p.eq([T["delta"][s] for s in QA_STAGES], [0, 0, 0, 0], tag + ": rows written for the four stages")
    p.eq([len(GATE(T, s)) for s in QA_STAGES], [0, 0, 0, 0], tag + ": gate calls for the four stages")
    p.eq((len(INSQ(T)), len(BRD(T)), len(DRV(T))), (0, 0, 0), tag + ": qa inspector, build-read and driver steps")
    p.eq(len(QCALL(T, "--build")), 0, tag + ": qa_check.py --build calls")
    p.eq(len([c for c in relays(T) if has_script(c, "qa_owner.py")]), 0, tag + ": qa_owner.py calls")
    p.ok(not isinstance(owner_list(T), str), tag + ": owner_list reads a string")


def sub_phases_ran(T, p, tag, ids):
    """The 44f result: the four phases run, the first three write one pass row each, the run waits for the owner."""
    for s in ("qa-checks", "qa-checks-inspection", "staging"):
        rows = T["rows"][s]
        p.eq(T["delta"][s], 1, "%s: %s rows written" % (tag, s))
        p.ok(len(rows) == 1 and rows[0]["status"] == "pass", "%s: the %s row should read pass: %r" % (tag, s, [r["status"] for r in rows]))
    p.eq(len(DRV(T)), 1, tag + ": driver steps")
    sub_waiting(T, p, tag)
    s = owner_list(T)
    p.ok(isinstance(s, str) and set(ID_RE.findall(s)) == set(ids), "%s: owner_list should hold exactly %r: %r" % (tag, sorted(ids), s))


def J44a(X, final=True):
    p = Pr()
    for k, T in enumerate(X["calls"]):
        tag = "run %d" % (k + 1)
        if not sub_base(T, p, tag):
            continue
        p.eq(stopped(T), "qa-checks", tag + ": stopped_at")
        p.eq([e.get("phase") for e in entries(T) if isinstance(e, dict)], ["spec", "spec-inspection", "qa-checks"], tag + ": entry order")
        e = entry(T, "qa-checks")
        if p.ok(isinstance(e, dict), tag + ": no qa-checks entry"):
            p.eq(e.get("row_id"), None, tag + ": the qa-checks entry row_id")
            p.eq(e.get("skipped"), False, tag + ": the qa-checks entry skipped")
            p.ok(isinstance(e.get("error"), str) and e["error"].strip() != "", "%s: the qa-checks entry error reads %r, want non-blank text" % (tag, e.get("error")))
            p.ok(e.get("status") != "not_run", tag + ": a tier-A refusal reads not_run")
        p.eq(T["delta"]["qa-checks"], 0, tag + ": qa-checks rows written")
        p.eq((len(INSQ(T)), len(BRD(T)), len(DRV(T))), (0, 0, 0), tag + ": qa inspector, build-read and driver steps")
        p.eq(len(QCALL(T, "--build")), 0, tag + ": qa_check.py --build calls")
    if final:
        p.eq(len(X["calls"]), 2, "44a: runs")
    return p.p


def run_each(base, specs, judge, x=None):
    """One fresh case and one WL run per spec (case kwargs, qa arg, WL kwargs); stops at the first red judge."""
    X = {"calls": [], "x": x if x is not None else {}}
    for k, (kw, qa, wl) in enumerate(specs):
        c = Case(os.path.join(str(base), "c%d" % k), **kw)
        X["calls"].append(digest(c, c.WL(qa=dict({"commit": "abcdef1"}, **qa), **wl)))
        if judge(X, False):
            break
    return X


def run_44a(base):
    return run_each(base, [({"remove_cf": True}, {}, {}), ({"remove_cf": True}, {"tier": "A"}, {})], J44a)


def judge_not_run(n):
    def J(X, final=True):
        p = Pr()
        for k, T in enumerate(X["calls"]):
            if sub_base(T, p, "run %d" % (k + 1)):
                sub_not_run(T, p, "run %d" % (k + 1), X["x"].get("O"))
        if final:
            p.eq(len(X["calls"]), n, "runs")
        return p.p
    return J


J44b, J44c, J44d, J44e, J44i = judge_not_run(1), judge_not_run(1), judge_not_run(2), judge_not_run(2), judge_not_run(2)


def not_run_runner(base, specs, judge):
    return run_each(base, specs, judge, {"O": get_O(base)})


def run_44b(base):
    return not_run_runner(base, [({"remove_cf": True}, {"tier": "B"}, {})], J44b)


def run_44c(base):
    return not_run_runner(base, [({"remove_cf": True}, {"tier": "C"}, {})], J44c)


def run_44d(base):
    return not_run_runner(base, [({"checks": CF0}, {"tier": t}, {}) for t in "BC"], J44d)


def run_44e(base):
    return not_run_runner(base, [({"checks": CF0X}, {"tier": t}, {}) for t in "BC"], J44e)


def run_44i(base):
    return not_run_runner(base, [({"checks": CF0C}, {"tier": t}, {}) for t in "BC"], J44i)


def J44f(X, final=True):
    p = Pr()
    for k, T in enumerate(X["calls"]):
        if sub_base(T, p, "run %d" % (k + 1)):
            sub_phases_ran(T, p, "run %d" % (k + 1), ["QA-ACME-01"])
            s = owner_list(T)
            p.ok(isinstance(s, str) and "QA-ACME-01" in s and "QA-ACME-02" not in s and "QA-ACME-03" not in s,
                 "run %d: owner_list should name QA-ACME-01 only: %r" % (k + 1, s))
    if final:
        p.eq(len(X["calls"]), 2, "44f: runs")
    return p.p


def run_44f(base):
    return run_each(base, [({"checks": cf_one()}, {"tier": t}, {}) for t in "BC"], J44f)


CF_CUSTOM = "qa-files/acme-checks.toml"


def J44g(X, final=True):
    p = Pr()
    D = X["calls"]
    if sub_base(D[0], p, "custom path run"):
        sub_phases_ran(D[0], p, "custom path run", IDS)
    if len(D) < 2:
        p.ok(not final, "44g: the row ran one call only")
        return p.p
    if sub_base(D[1], p, "default path run"):
        sub_not_run(D[1], p, "default path run", X["x"].get("O"))
    return p.p


def run_44g(base):
    X = {"calls": [], "x": {"O": get_O(base)}}
    c = Case(os.path.join(str(base), "c0"), cf_at=CF_CUSTOM)
    X["calls"].append(digest(c, c.WL(qa={"commit": "abcdef1", "tier": "B", "checks": CF_CUSTOM})))
    if J44g(X, False):
        return X
    c = Case(os.path.join(str(base), "c1"))
    X["calls"].append(digest(c, c.WL(qa={"commit": "abcdef1", "tier": "B", "checks": CF_CUSTOM})))
    return X


def J44h(X, final=True):
    p = Pr()
    for k, T in enumerate(X["calls"]):
        tag = "run %d" % (k + 1)
        if not sub_base(T, p, tag):
            continue
        p.eq(stopped(T), "qa-checks", tag + ": stopped_at")
        e = entry(T, "qa-checks")
        p.ok(isinstance(e, dict) and e.get("status") == "fail" and isinstance(e.get("row_id"), int),
             "%s: the qa-checks entry should read fail with a row_id: %r" % (tag, e))
        p.eq(T["delta"]["qa-checks"], 1, tag + ": qa-checks rows written")
        p.eq(entry(T, "qa-checks-inspection"), None, tag + ": the qa-checks-inspection entry")
        p.eq(len(DRV(T)), 0, tag + ": driver steps")
    if final:
        p.eq(len(X["calls"]), 2, "44h: runs")
    return p.p


def run_44h(base):
    return run_each(base, [({"spec": spec_red()}, {"tier": t}, {}) for t in "BC"], J44h)


# =====================================================================================================================
# C-STAGE-45: with no qa arg the workflow stays today's (R-STAGE-33; E-STAGE-10, E-STAGE-11)
#   45a..45g  the seven no-truth rows of the Truth-gate workflow table (21a..21g), PW against PW0 through one W-stub, nine record fields
#   45h       every other row the existing workflow tests run (r3, r4, r5, the 5a and 5d sweeps, the truth rows)
#   45i       meta.phases: PW0's four entries plus four, no free variable      45j  the existing tests stay as they were
#   45k       every line PW adds outside meta sits under a qa branch
# =====================================================================================================================
FIELDS_45 = ("threw", "threw_name", "returned", "calls", "phases", "logs", "file_table", "ledger", "workflow_calls")
H45_GROUPS = ("tg", "r3", "r4", "r5", "r5a", "r5d", "ic", "bd")  # the truth rows first: a change inside the Truth block shows early
H45_FLOORS = {"tg": 170, "r3": 7, "r4": 98, "r5": 33, "r5a": 42, "r5d": 49, "ic": 80, "bd": 29}  # half of today's counts: a group that shrinks reads red
# ic: the infra and codebase cases of the infra-codebase workflow test (165 cases, `infra` or `codebase` present);
# bd: the scenarios of the build-dashboard workflow test with `build_page` present (59 scenarios)
H45_CAP = 12  # problems listed per row


def old_suites():
    """The existing workflow test modules, imported by explicit name and never collected from here."""
    import test_gate_phase_workflow as g3
    import test_gate_phase_r4_workflow as g4
    import test_gate_phase_r5_workflow as g5
    import test_truth_gate_workflow as tg
    return g3, g4, g5, tg


def clip(x, n=150):
    s = x if isinstance(x, str) else json.dumps(x, sort_keys=True, ensure_ascii=False, default=str)
    return s if len(s) <= n else "%s...(%d chars)" % (s[:n], len(s))


def first_diff(a, b):
    """Where two texts first differ, as a window of each: full strings are compared, never hashes."""
    n = min(len(a), len(b))
    i = next((k for k in range(n) if a[k] != b[k]), n)
    return "first difference at offset %d: PW %r, PW0 %r" % (i, a[max(0, i - 15):i + 45], b[max(0, i - 15):i + 45])


def val_diff(a, b):
    if isinstance(a, str) and isinstance(b, str):
        return first_diff(a, b)
    return "PW %s, PW0 %s" % (clip(a), clip(b))


def rec_problems(rp, r0, tag):
    """PW's record against PW0's: the record keys, `returned` key by key, `calls` call by call and field by field."""
    out = []
    if set(rp) != set(r0):
        out.append("%s: record keys differ (only PW: %s; only PW0: %s)" % (tag, sorted(set(rp) - set(r0)), sorted(set(r0) - set(rp))))
    for k in sorted(set(rp) & set(r0)):
        a, b = rp[k], r0[k]
        if a == b:
            continue
        if k == "returned" and isinstance(a, dict) and isinstance(b, dict):
            if set(a) != set(b):
                out.append("%s: returned keys differ (only PW: %s; only PW0: %s)" % (tag, sorted(set(a) - set(b)), sorted(set(b) - set(a))))
            for kk in sorted(set(a) & set(b)):
                if a[kk] != b[kk]:
                    out.append("%s: returned.%s differs: %s" % (tag, kk, val_diff(a[kk], b[kk])))
        elif k == "calls" and isinstance(a, list) and isinstance(b, list):
            if len(a) != len(b):
                out.append("%s: PW makes %d agent calls, PW0 makes %d" % (tag, len(a), len(b)))
            for i, (ca, cb) in enumerate(zip(a, b)):
                if ca == cb:
                    continue
                if isinstance(ca, dict) and isinstance(cb, dict):
                    for f in sorted(set(ca) | set(cb)):
                        if ca.get(f, ABSENT) != cb.get(f, ABSENT):
                            out.append("%s: call %d field %s differs: %s" % (tag, i, f, val_diff(ca.get(f), cb.get(f))))
                else:
                    out.append("%s: call %d differs: %s" % (tag, i, val_diff(ca, cb)))
        else:
            out.append("%s: %s differs: %s" % (tag, k, val_diff(a, b)))
    return out


def base_shape_problems(r0, tag, want=None, fields=False):
    """PW0's own record holds the shape the base gives (tautology note: two empty records of a failed stub match): the
    named stop and call count when the fixture names them, else non-empty `calls` or a deliberate throw."""
    p = Pr()
    if fields:
        miss = [f for f in FIELDS_45 if f not in r0]
        p.ok(not miss, "%s: the record lacks the field(s) %s" % (tag, miss))
    calls = r0.get("calls") or []
    deliberate = r0.get("threw") is not None and r0.get("threw_name") not in NOT_DELIBERATE
    if want is not None:
        ret = r0.get("returned") if isinstance(r0.get("returned"), dict) else {}
        p.eq(ret.get("stopped_at", ABSENT), want["stopped_at"], tag + ": stopped_at")
        p.eq(len(calls), want["agent_calls"], tag + ": agent calls")
    else:
        p.ok(bool(calls) or deliberate, "%s: no agent call and no deliberate throw (threw %r, %r)" % (tag, r0.get("threw"), r0.get("threw_name")))
    return p.p


# ---- 45a..45g: the seven no-truth rows of the Truth-gate workflow table ----------------------------------------------
LETTERS_45 = "abcdefg"


def tg_row_45(letter):
    """The `row` run of the Truth-gate workflow table's row 21<letter> (its `pair` run passes `truth` and belongs to 45h)."""
    tg = old_suites()[3]
    rows = [r for r in gate_fixture(tg.FIX_21)["rows"] if r.get("row") == "21" + letter]
    assert len(rows) == 1, "the Truth-gate workflow table names one row 21%s, found %d" % (letter, len(rows))
    runs = dict(tg.runs_of(rows[0]))
    assert "row" in runs, "the Truth-gate workflow table's row 21%s has no plain run" % letter
    return runs["row"]


_STUBS = {}


def stub_for(d):
    tg = old_suites()[3]
    key = str(d)
    if key not in _STUBS:
        _STUBS[key] = tg.Stub(d)
    return _STUBS[key]


def run_45ag(d, letter, pw, pw0):
    """One row: PW and PW0 through one stub with the same scenario. X = both records and the base's own stop and count."""
    need_node()
    sub = tg_row_45(letter)
    st = stub_for(d)
    rp, _ = st.run(sub, pw)
    r0, _ = st.run(sub, pw0)
    return {"pw": rp, "pw0": r0, "want": dict(sub["expect"]["same_as_base"])}


def J45ag(X, final=True):
    p = Pr()
    p.p.extend(base_shape_problems(X["pw0"], "PW0", want=X.get("want"), fields=True))
    p.p.extend(rec_problems(X["pw"], X["pw0"], "PW vs PW0")[:H45_CAP])
    return p.p


J45a = J45b = J45c = J45d = J45e = J45f = J45g = J45ag


# ---- 45h: every other row the existing workflow tests run -----------------------------------------------------------
def tg_runner(sub):
    def run(d, text, label):
        return stub_for(d).run(sub, text)[0]
    return run


def r3_runner(fix, sc):
    def run(d, text, label):
        return old_suites()[0].run_harness(d, fix, sc, text, label)[0]
    return run


def r4_runner(data, sc):
    def run(d, text, label):
        return old_suites()[1].run_harness_r4(d, data, sc, text, label)[0]
    return run


def r5_runner(base, sc):
    def run(d, text, label):
        return old_suites()[2].run_harness_r5(d, base, sc, text, label)[0]
    return run


_IC_CTX = {}
_BD_CTX = {}
IC_CLAIMS = ("C-INFRA-14", "C-CODE-10", "C-CODE-11", "C-CODE-12", "C-INFRA-15")


def ic_ctx(d):
    """The infra-codebase workflow test's own runner (its harness, its scenario builder) in a folder of its own."""
    import test_infra_codebase_workflow as T
    key = str(d)
    if key not in _IC_CTX:
        sub = os.path.join(key, "ic45")
        os.makedirs(sub, exist_ok=True)
        _IC_CTX[key] = T.StubIC(__import__("pathlib").Path(sub))
    return T, _IC_CTX[key]


def ic_runner(sc):
    def run(d, text, label):
        T, st = ic_ctx(d)
        try:
            return st.run_sc(sc, text, False, use_cache=False)
        except AssertionError as e:
            return {"stub_failed": str(e)}
    return run


def bd_ctx(d):
    """The build-dashboard workflow test's own runner and Env, once per folder."""
    import test_build_dashboard_workflow as B
    key = str(d)
    if key not in _BD_CTX:
        root = os.path.join(key, "bd45")
        os.makedirs(os.path.join(root, "env"), exist_ok=True)
        os.makedirs(os.path.join(root, "spy"), exist_ok=True)
        os.makedirs(os.path.join(root, "run"), exist_ok=True)
        runner = B.Runner(os.path.join(root, "run"))
        _BD_CTX[key] = (B, runner, B.Env(os.path.join(root, "env"), os.path.join(root, "spy"), runner))
    return _BD_CTX[key]


def bd_runner(name):
    def run(d, text, label):
        B, runner, env = bd_ctx(d)
        sc = dict(B.ALL_SCENARIOS[name])
        args = B.scenario_args(env.base_args(), sc)
        args["build_page"] = B.PAGE
        try:
            rec = env.run(text, args, B.Stub(slug=B.SLUG, page=B.PAGE, **sc))
        except AssertionError as e:
            return {"stub_failed": str(e)}
        return {"calls": [{k: v for k, v in c.items() if k != "reply"} for c in rec.calls], "threw": rec.threw, "returned": rec.returned}
    return run


def close_45_ctx():
    for _, runner, _ in _BD_CTX.values():
        runner.close()
    for st in _IC_CTX.values():
        st.close()


import atexit  # noqa: E402
atexit.register(close_45_ctx)


def h45_items(group):
    """[(id, run)] of one group; each item calls the existing test's own harness with that test's own scenario."""
    g3, g4, g5, tg = old_suites()
    items = []
    if group == "tg":
        for fix in (tg.FIX_21, tg.FIX_22, tg.FIX_23, tg.FIX_25, tg.FIX_27, tg.FIX_28):
            for n, r in enumerate(gate_fixture(fix)["rows"]):
                for label, sub in tg.runs_of(r):
                    if fix == tg.FIX_21 and label == "row":
                        continue  # 45a..45g run these seven
                    items.append(("%s/%d.%s" % (fix, n, label), tg_runner(sub)))
    elif group == "r3":
        for fix in (g3.FIX_25, g3.FIX_26):
            for n, prm in enumerate(g3.scenario_params(fix)):
                sc, target = prm.values
                if target == "workflow":
                    items.append(("%s/%d" % (fix, n), r3_runner(fix, sc)))
    elif group == "r4":
        for fix in (g4.FIX_25, g4.FIX_32):
            data = gate_fixture(fix)
            for n, prm in enumerate(g4.r4_params(fix)):
                sc, target = prm.values
                if target == "workflow":
                    items.append(("%s/%d" % (fix, n), r4_runner(data, sc)))
        for n, prm in enumerate(g4.r4_params(g4.FIX_26)):
            sc, target = prm.values
            if target == "workflow":
                data, src = g4.source_scenario(sc)
                items.append(("%s/%d" % (g4.FIX_26, n), r4_runner(data, src)))
    elif group == "r5":
        for fix in (g5.FIX_25, g5.FIX_32):
            base = gate_fixture(fix)["harness_base_args_r5"]
            for n, prm in enumerate(g5.r5_params(fix)):
                sc, target = prm.values
                if target == "workflow":
                    items.append(("%s/%d" % (fix, n), r5_runner(base, sc)))
        for n, prm in enumerate(g5.r5_params(g5.FIX_26)):
            sc, target = prm.values
            if target == "workflow":
                base, own = g5.resolve_26(sc)
                items.append(("%s/%d" % (g5.FIX_26, n), r5_runner(base, own)))
    elif group == "r5a":
        sweep = gate_fixture(g5.FIX_26)["round4_paths_5a"]
        for n, e in enumerate(gate_fixture(g5.R4_FIX_26)["harness_scenarios_r4"]):
            data = gate_fixture(e["source"])
            src = {s["name"]: s for s in data["harness_scenarios_r4"]}[e["scenario"]]
            sc = {**src, "name": e["name"], "expect": dict(sweep["expect"])}
            items.append(("5a/%d" % n, r5_runner(data["harness_base_args_r4"], sc)))
    elif group == "r5d":
        sweep = gate_fixture(g5.FIX_25)["sweep_5d"]
        for n, (fix, name) in enumerate(g5.sweep_5d_items()):
            base, sc = g5.sweep_source(fix, name)
            items.append(("5d/%d" % n, r5_runner(base, {**sc, "expect": dict(sweep["expect"])})))
    elif group == "ic":
        import test_infra_codebase_workflow as T
        for claim in IC_CLAIMS:
            fx = T.load_fx(claim)
            for cid, case in fx["cases"].items():
                sc, _args = T.case_sc(cid, case.get("setup", {}), True)
                items.append(("%s/%s" % (claim, cid), ic_runner(sc)))
    elif group == "bd":
        import test_build_dashboard_workflow as B
        for name in B.ALL_SCENARIOS:
            items.append(("bd/%s" % name, bd_runner(name)))
    else:
        raise AssertionError("unknown 45h group %r" % group)
    return items


_H45_ITEMS = {}
_H45_ORACLE = {}  # (folder, group, id) -> PW0's record: PW0 never changes, so one run per item serves every text
_LABEL = [0]


def next_label():
    _LABEL[0] += 1
    return "h%d" % _LABEL[0]


def run_45h(d, pw, pw0, groups=H45_GROUPS, first_red=False):
    """X for J45h: per group the records of PW and of PW0 (PW0 cached) for every item. first_red stops at the first item
    whose records differ (a partial X: the floors are not judged)."""
    need_node()
    X = {"groups": {}, "floors": {}, "partial": bool(first_red)}
    for g in groups:
        if g not in _H45_ITEMS:
            _H45_ITEMS[g] = h45_items(g)
        recs = []
        X["groups"][g] = recs
        X["floors"][g] = H45_FLOORS[g]
        for iid, run in _H45_ITEMS[g]:
            key = (str(d), g, iid)
            if key not in _H45_ORACLE:
                _H45_ORACLE[key] = run(d, pw0, next_label())
            rp = run(d, pw, next_label())
            recs.append({"id": iid, "pw": rp, "pw0": _H45_ORACLE[key]})
            if first_red and rec_problems(rp, _H45_ORACLE[key], iid):
                return X
    return X


def J45h(X, final=True):
    p = Pr()
    for g, recs in X["groups"].items():
        if final and not X.get("partial"):
            p.ok(len(recs) >= X["floors"][g], "45h: group %s ran %d items, the floor is %d" % (g, len(recs), X["floors"][g]))
        bad = 0
        for r in recs:
            q = base_shape_problems(r["pw0"], "%s %s PW0" % (g, r["id"])) + rec_problems(r["pw"], r["pw0"], "%s %s" % (g, r["id"]))
            if q:
                bad += 1
                if len(p.p) < H45_CAP:
                    p.p.extend(q[:2])
        if bad:
            p.p.append("45h: group %s: %d of %d items differ from PW0" % (g, bad, len(recs)))
    return p.p


# ---- 45i: meta.phases holds PW0's seven entries plus four, and reads no variable -----------------------------------
def meta_obs(d, pw):
    """What PW's meta literal gives in an empty vm context, evaluated twice; a failure reads as {"error": ...}."""
    try:
        r = eval_meta(d, pw)
    except AssertionError as e:
        return {"error": str(e)}
    first = r.get("first")
    return {"phases": first.get("phases") if isinstance(first, dict) else None, "same": r.get("same")}


def run_45i(d, pw, pw0):
    need_node()
    return {"base": eval_meta(d, pw0)["first"]["phases"], "now": meta_obs(d, pw)}


def blank(x):
    return not isinstance(x, str) or not x.strip()


QA_STAGE_WORDS = (("inspect", "inspection"), ("check", "checks"), ("stag", "staging"), ("mike", "owner"), ("owner", "owner"))
QA_STAGE_ORDER = ["checks", "inspection", "owner", "staging"]  # the four stages, each once, sorted


def qa_stage(title):
    """The qa stage a title names: the stage of the first prefix in QA_STAGE_WORDS, in that order, that starts one of the
    title's words; None when no word starts with a prefix. The prefixes come from the design's stage ids (qa-checks,
    qa-checks-inspection, staging, mike-test), so a junk title names no stage."""
    words = re.findall(r"[a-z]+", str(title).lower())
    for prefix, stage in QA_STAGE_WORDS:
        if any(w.startswith(prefix) for w in words):
            return stage
    return None


def J45i(X, final=True):
    p = Pr()
    base, now = X["base"], X["now"]
    p.ok(isinstance(base, list) and len(base) == 7, "45i: PW0's own meta.phases must hold seven entries, found %s" % clip(base))
    if "error" in now:
        p.p.append("45i: PW's meta literal did not evaluate in an empty context (it reads a free variable?): %s" % now["error"])
        return p.p
    ph = now.get("phases")
    ents = ph if isinstance(ph, list) else []
    p.ok(len(ents) == 12, "45i: meta.phases holds %s entries, the claim names twelve (PW0's seven, the four qa entries, then Trail)" % (len(ents) if isinstance(ph, list) else clip(ph)))
    for i in range(min(7, len(ents), len(base) if isinstance(base, list) else 0)):
        a, b = ents[i], base[i]
        for f in ("title", "detail"):
            ga = a.get(f, ABSENT) if isinstance(a, dict) else ABSENT
            gb = b.get(f, ABSENT) if isinstance(b, dict) else ABSENT
            p.ok(ga == gb, "45i: base phase %d %s differs from PW0's: %s" % (i, f, val_diff(ga, gb)))
    for i, e in enumerate(ents[7:], 7):
        for f in ("title", "detail"):
            p.ok(isinstance(e, dict) and not blank(e.get(f)), "45i: added phase %d has a blank or missing %s: %s" % (i, f, clip(e)))
    titles = [e.get("title") for e in ents if isinstance(e, dict)]
    p.ok(len(titles) == len(ents) and len(set(titles)) == len(titles), "45i: the titles of meta.phases do not differ from one another: %s" % clip(titles))
    named = [qa_stage(e.get("title")) for e in ents[7:11] if isinstance(e, dict)]
    p.ok(sorted(map(str, named)) == QA_STAGE_ORDER, "45i: the four added qa titles do not name the four qa stages once each (checks, inspection, owner, staging): %s" % clip(titles))
    p.ok(bool(ents) and isinstance(ents[-1], dict) and ents[-1].get("title") == "Trail", "45i: the last entry of meta.phases is not titled Trail: %s" % clip(titles))
    p.ok(now.get("same") is True, "45i: a second evaluation of the meta literal gives another value")
    return p.p


# ---- 45j: the existing tests stay as they were --------------------------------------------------------------------
BASE_TESTS_N = 56  # `git ls-tree --name-only` of the base commit in the scripts folder names this many test_*.py files
WORKFLOW_TESTS = ("test_gate_phase_workflow.py", "test_gate_phase_r4_workflow.py", "test_gate_phase_r5_workflow.py",
                  "test_truth_gate_workflow.py")
# the one retirement of the claims' section 5: this file may differ from its base bytes inside this one function only
RETIRE_FILE = "test_build_dashboard_workflow.py"
RETIRE_FUNC = "test_c_dash_51_meta_gains_exactly_one_entry_at_index_2"
# sha256 of the body HEAD holds for RETIRE_FUNC (the lines of its span, joined by newlines): a builder may not edit the retirement
RETIRED_BODY_SHA256 = "7b2ca545cecb481b8dffff86728e3f666cf0146785d19bb9c78138424408c3dd"  # moved by the test author, trail-claims 2.1 rows 3 and 5
# the second exception of the claims' section 5 (commit a51097e, 2026-11-28, after the base): these eight files may differ from
# their base bytes on one line each, the `PINS` entry `"agnostic_check.py": "..."`, and its new text must hold exactly this value
PIN_FILES = tuple("test_build_dashboard%s.py" % s for s in ("", "_block", "_chips", "_lint", "_page", "_replay", "_rings", "_workflow"))
AGNOSTIC_PIN_SHA256 = "2ed5b030e8d1d4ac23c5e290e89afd4cfb30647a4ca3ff9e62626593b9c8e54d"
PIN_LINE_RE = re.compile(r'^(\s*)"agnostic_check\.py": "([^"]*)"(,?)\s*$')
# trail-claims 2.1 rows 2 and 5: the trail build moves two more PINS entries in the same eight files, each to the digest of the
# built script (sha256 of the bytes at build commit 829280a)
TRAIL_PIN_SHA256 = {"ledger.py": "6fc74e7843f699052872c9643fde41897d00b549c8a3265134ae9271e216b017",
                    "spec_check.py": "a090a9d871b6931b0507bc7a79f6237f38d851fdfcd093dd0e20efaa3f5dd827"}
PIN2_LINE_RE = re.compile(r'^(\s*)"(ledger\.py|spec_check\.py)": "([^"]*)"(,?)\s*$')


def pin2_value(a, b, tag, i1, i2, j1, j2):
    """(script, new value) of one changed block when it reads as the PINS entry of ledger.py or spec_check.py moving; else None."""
    if tag != "replace" or i2 - i1 != 1 or j2 - j1 != 1:
        return None
    ma, mb = PIN2_LINE_RE.match(a[i1]), PIN2_LINE_RE.match(b[j1])
    if not ma or not mb or ma.group(1) != mb.group(1) or ma.group(2) != mb.group(2) or ma.group(4) != mb.group(4):
        return None
    return mb.group(2), mb.group(3)


def pin_value(a, b, tag, i1, i2, j1, j2):
    """The new value of one changed block when it reads as the PINS entry of agnostic_check.py moving (one line on each side,
    the same indent and the same trailing comma, only the value differs); None for any other block."""
    if tag != "replace" or i2 - i1 != 1 or j2 - j1 != 1:
        return None
    ma, mb = PIN_LINE_RE.match(a[i1]), PIN_LINE_RE.match(b[j1])
    if not ma or not mb or ma.group(1) != mb.group(1) or ma.group(3) != mb.group(3):
        return None
    return mb.group(2)


def pin_obs(base_bytes, now_bytes):
    """What the pin exception needs, from the diff of the base text against the working text: `pin` holds the new value of
    every changed block that reads as the agnostic_check.py PINS entry moving, `other` one short text per changed block that
    does not."""
    import difflib
    a, b = base_bytes.decode("utf-8").split("\n"), now_bytes.decode("utf-8").split("\n")
    out = {"pin": [], "other": [], "pin2": []}
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        v = pin_value(a, b, tag, i1, i2, j1, j2)
        v2 = pin2_value(a, b, tag, i1, i2, j1, j2)
        if v is not None:
            out["pin"].append(v)
        elif v2 is not None:
            out["pin2"].append(v2)
        else:
            out["other"].append("%s of base lines %d-%d, working lines %d-%d" % (tag, i1 + 1, i2, j1 + 1, j2))
    return out


def func_span(lines, name):
    """(first, last) 0-based line indexes of the top-level function `name`: its decorators, its def line and its body, up to the
    line before the next top-level statement or comment (a column-0 line that is not blank); None when it does not stand."""
    start = next((i for i, s in enumerate(lines) if s.startswith("def %s(" % name)), None)
    if start is None:
        return None
    first = start
    while first > 0 and lines[first - 1].startswith("@"):
        first -= 1
    end = start
    for i in range(start + 1, len(lines)):
        if lines[i].strip() and not lines[i][0] in " \t)":
            break
        if lines[i].strip():
            end = i
    return first, end


def retire_obs(base_bytes, now_bytes):
    """What the one-function exception needs: whether the function stands in both texts, the sha256 of its body in the working
    text (`body_sha`, None when it does not stand), and every changed line (base side and working side) that lies outside it.
    `outside` holds one short text per changed block outside the function."""
    import difflib
    a, b = base_bytes.decode("utf-8").split("\n"), now_bytes.decode("utf-8").split("\n")
    sa, sb = func_span(a, RETIRE_FUNC), func_span(b, RETIRE_FUNC)
    out = {"found_base": sa is not None, "found_now": sb is not None, "outside": [], "body_sha": None, "pin": [], "pin2": []}
    if sb is not None:
        out["body_sha"] = K.sha("\n".join(b[sb[0]:sb[1] + 1]))
    if sa is None or sb is None:
        return out
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        v = pin_value(a, b, tag, i1, i2, j1, j2)
        if v is not None:  # the second exception's one line (J45j judges its value); every other block outside the function stays red
            out["pin"].append(v)
            continue
        v2 = pin2_value(a, b, tag, i1, i2, j1, j2)
        if v2 is not None:  # the trail build's two further PINS lines (J45j judges their values)
            out["pin2"].append(v2)
            continue
        # a changed block lies inside when it keeps within the function's lines on both sides (an insert at an edge counts as outside)
        inside_a = sa[0] <= i1 and (i2 - 1 <= sa[1] if i2 > i1 else i1 <= sa[1])
        inside_b = sb[0] <= j1 and (j2 - 1 <= sb[1] if j2 > j1 else j1 <= sb[1])
        if tag == "insert":
            inside_a = sa[0] < i1 <= sa[1]
        if tag == "delete":
            inside_b = sb[0] < j1 <= sb[1]
        if not (inside_a and inside_b):
            out["outside"].append("%s of base lines %d-%d, working lines %d-%d" % (tag, i1 + 1, i2, j1 + 1, j2))
    return out


def run_45j(d, pw):
    """X for J45j: the sha256 of every test file the base commit holds, beside the working tree's; PW's static reads."""
    git = need_git()
    need_node()
    ls = subprocess.run([git, "-C", HERE, "ls-tree", "--name-only", BASE_COMMIT], capture_output=True, text=True, timeout=TIMEOUT)
    assert ls.returncode == 0, "git ls-tree %s exited %d: %r" % (BASE_COMMIT, ls.returncode, ls.stderr[-300:])
    names = sorted(n for n in ls.stdout.split("\n") if n.startswith("test_") and n.endswith(".py"))
    base, now, retire, pin = {}, {}, None, {}
    for n in names:
        sp = subprocess.run([git, "-C", HERE, "show", "%s:./%s" % (BASE_COMMIT, n)], capture_output=True, timeout=TIMEOUT)
        assert sp.returncode == 0, "git show %s:./%s exited %d: %r" % (BASE_COMMIT, n, sp.returncode, sp.stderr[-300:])
        base[n] = hashlib.sha256(sp.stdout).hexdigest()
        f = os.path.join(HERE, n)
        now[n] = hashlib.sha256(open(f, "rb").read()).hexdigest() if os.path.isfile(f) else None
        if n == RETIRE_FILE and now[n] is not None and now[n] != base[n]:
            retire = retire_obs(sp.stdout, open(f, "rb").read())
        elif n in PIN_FILES and now[n] is not None and now[n] != base[n]:
            pin[n] = pin_obs(sp.stdout, open(f, "rb").read())
    return {"base": base, "now": now, "retire": retire, "pin": pin, "must": list(WORKFLOW_TESTS),
            "static": {"text": workflow_text_problems(pw), "ledger": workflow_ledger_problems(pw),
                       "node": node_check_text(pw, d, "workflow")}}


def J45j(X, final=True):
    p = Pr()
    base, now = X["base"], X["now"]
    p.ok(len(base) == BASE_TESTS_N, "45j: the base commit names %d test files, expected %d" % (len(base), BASE_TESTS_N))
    for n in X["must"]:
        p.ok(n in base, "45j: the base table lacks %s: the rule would cover no workflow test" % n)
    for n in PIN_FILES:
        p.ok(n in base, "45j: the base table lacks %s: the pin exception would cover no file" % n)

    def pin2_problems(n, vals2):
        """The trail build's PINS lines: each of ledger.py and spec_check.py moves at most once, to the digest of the built script."""
        seen = [k for k, _ in vals2]
        for k in sorted(set(seen)):
            if seen.count(k) > 1:
                p.p.append("45j: %s: the diff moves the `%s` PINS line %d times, the claim allows one" % (n, k, seen.count(k)))
        for k, v in vals2:
            if v != TRAIL_PIN_SHA256[k]:
                p.p.append("45j: %s: the `%s` PINS entry holds %s, the claim names exactly %s" % (n, k, v[:12], TRAIL_PIN_SHA256[k][:12]))

    def pin_problems(n, vals, other, need_one):
        """The second exception on one file: at most one moved line, the `agnostic_check.py` PINS entry, holding the one value."""
        if len(vals) > 1:
            p.p.append("45j: %s: the diff moves %d `agnostic_check.py` PINS lines, the claim allows one" % (n, len(vals)))
        if need_one and not vals and not other:
            p.p.append("45j: %s differs from the base commit's and its diff changes no `agnostic_check.py` PINS line" % n)
        for v in vals:
            if v != AGNOSTIC_PIN_SHA256:
                p.p.append("45j: %s: the `agnostic_check.py` PINS entry holds %s, the claim names exactly %s" % (n, v[:12], AGNOSTIC_PIN_SHA256[:12]))
        for o in other[:3]:
            p.p.append("45j: %s differs from the base commit's outside its one allowed line, the `agnostic_check.py` PINS entry: %s" % (n, o))

    for n in sorted(base):
        cur = now.get(n)
        if cur is None:
            p.p.append("45j: %s, a test file of the base commit, no longer stands in the scripts folder" % n)
        elif cur != base[n]:
            ret = X.get("retire") if n == RETIRE_FILE else None
            po = (X.get("pin") or {}).get(n) if n in PIN_FILES and n != RETIRE_FILE else None
            if po is not None:  # the second exception: one line, the `agnostic_check.py` PINS entry, with the one new value
                pin_problems(n, po["pin"], po["other"], True)
                pin2_problems(n, po.get("pin2", []))
            elif ret is None:
                p.p.append("45j: %s differs from the base commit's (sha256 %s, base %s)" % (n, cur[:12], base[n][:12]))
            else:  # the one retirement: a difference inside `RETIRE_FUNC` alone is allowed, and only in the body HEAD holds
                if not (ret["found_base"] and ret["found_now"]):
                    p.p.append("45j: %s differs from the base commit's and the retired function %s does not stand in both texts" % (n, RETIRE_FUNC))
                elif ret["body_sha"] != RETIRED_BODY_SHA256:
                    p.p.append("45j: the retired function %s in %s differs from the body HEAD holds (sha256 %s, pinned %s): a builder may not edit it" % (RETIRE_FUNC, n, str(ret["body_sha"])[:12], RETIRED_BODY_SHA256[:12]))
                for o in ret["outside"][:3]:
                    p.p.append("45j: %s differs from the base commit's outside the retired function %s: %s" % (n, RETIRE_FUNC, o))
                pin_problems(n, ret.get("pin", []), [], False)
                pin2_problems(n, ret.get("pin2", []))  # this file stands in both exceptions: the function and the one PINS line
    st = X["static"]
    for k, fn in (("text", "workflow_text_problems"), ("ledger", "workflow_ledger_problems")):
        if st[k]:
            p.p.append("45j: %s names %d problem(s) in PW: %s" % (fn, len(st[k]), clip(st[k][0], 120)))
    p.ok(st["node"] is True, "45j: node --check does not pass PW (answer %r)" % (st["node"],))
    return p.p


# ---- 45k: every line PW adds outside meta sits under a qa branch ---------------------------------------------------
QA_RE = re.compile("qa|trail", re.I)  # trail-claims 2.1 row 4: a hunk added for the trail arg mentions trail
DECL_RE = re.compile(r"^(?:export\s+)?(?:async\s+)?(?:const|let|var|function|class)\b")
TOP_QA_RE = re.compile(r"^const (?:[A-Z_]+ = .*qa|[A-Z_]*trail[A-Z_]* = )", re.I)  # trail-claims 2.1 row 4: a declaration for the trail arg may name trail instead
CANARY = "const CANARY = 1"


def diff_added(d, a, b):
    """`git diff -U0` of text a against text b: [(line number in b, text)] of every added line."""
    git = need_git()
    fa, fb = d / "diff-a.js", d / "diff-b.js"
    fa.write_text(a, encoding="utf-8")
    fb.write_text(b, encoding="utf-8")
    env = {"PATH": os.environ.get("PATH", ""), "HOME": str(d), "GIT_CONFIG_NOSYSTEM": "1", "LC_ALL": "C"}
    p = subprocess.run([git, "diff", "--no-index", "--no-color", "--no-ext-diff", "-U0", "--", str(fa), str(fb)],
                       capture_output=True, env=env, timeout=TIMEOUT)
    assert p.returncode in (0, 1), "git diff --no-index exited %d: %r" % (p.returncode, p.stderr[-300:])
    out, ln = [], None
    for raw in p.stdout.decode("utf-8").split("\n"):
        m = re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", raw)
        if m:
            ln = int(m.group(1))
        elif ln is not None and raw.startswith("+"):  # a content line `+++x` stays: only lines before the first hunk are headers
            out.append((ln, raw[1:]))
            ln += 1
    return out


def meta_range(pw):
    """(first, last) line number of the meta block: from `export const meta = ` to the first later line that reads `}`."""
    lines = pw.split("\n")
    first = next((i for i, s in enumerate(lines, 1) if s.startswith("export const meta = ")), None)
    assert first is not None, "PW holds no `export const meta = `"
    last = next((i for i in range(first + 1, len(lines) + 1) if lines[i - 1] == "}"), None)
    assert last is not None, "meta has no closing line `}`"
    return first, last


def openers_of(lines, first, indent):
    """The enclosing opening lines of the line `first` (1-based), found by indentation: walking up, every nearer line that sits less indented."""
    out, cur, i = [], indent, first - 2
    while i >= 0 and cur > 0:
        s = lines[i]
        if s.strip():
            ind = len(s) - len(s.lstrip(" \t"))
            if ind < cur:
                out.append(s)
                cur = ind
        i -= 1
    return out


def run_45k(d, pw, pw0):
    """X for J45k: the added hunks outside meta with their enclosing opening lines, and a planted line the reader must see."""
    seen = diff_added(d, pw0, pw0.rstrip("\n") + "\n" + CANARY + "\n")
    X = {"canary": [t for _, t in seen] == [CANARY], "hunks": []}
    first, last = meta_range(pw)
    lines = pw.split("\n")
    cur = None
    for ln, text in diff_added(d, pw0, pw):
        if first <= ln <= last:
            continue
        if cur is not None and ln == cur["end"] + 1:
            cur["added"].append(text)
            cur["end"] = ln
        else:
            cur = {"line": ln, "end": ln, "added": [text]}
            X["hunks"].append(cur)
    for h in X["hunks"]:
        ind = min((len(t) - len(t.lstrip(" \t")) for t in h["added"] if t.strip()), default=0)
        h["openers"] = openers_of(lines, h["line"], ind)
        del h["end"]
    return X


def J45k(X, final=True):
    """Each added hunk outside meta mentions qa (any case) or sits under an opening line that does; each added top-level
    declaration reads `^const [A-Z_]+ = .*qa`. A hunk of blank lines only carries no code."""
    p = Pr()
    p.ok(X.get("canary") is True, "45k: the diff reader did not see a planted line: a reader that sees nothing would read green")
    for h in X["hunks"]:
        if not any(t.strip() for t in h["added"]):
            continue
        if not any(QA_RE.search(t) for t in h["added"] + h["openers"]):
            p.p.append("45k: line %d adds %s outside meta under no branch that tests for qa (enclosing: %s)" % (h["line"], clip(h["added"][0], 90), clip(h["openers"], 90)))
        for t in h["added"]:
            if DECL_RE.match(t) and not TOP_QA_RE.search(t):
                p.p.append("45k: the top-level declaration %s does not match ^const [A-Z_]+ = .*qa" % clip(t, 90))
    return p.p


# ---- SAMPLE_PW: PW0 with a minimal qa branch, the workflow a correct build could be; the PW mutants turn it red ----------
QA_META_ENTRIES = (
    "    { title: 'QA checks', detail: 'only with the qa arg: the checks file lint, recorded as one row' },\n"
    "    { title: 'QA checks inspection', detail: 'only with the qa arg: a different-model reader inspects the checks file' },\n"
    "    { title: 'Staging', detail: 'only with the qa arg: the staging run recorded as one row' },\n"
    "    { title: 'Mike test', detail: 'only with the qa arg: the owner picks, then the second ring' },\n"
)
TRAIL_META_ENTRY = "    { title: 'Trail', detail: 'only with the trail arg: the trail checker runs through the phase driver, last' },\n"
META_CLOSE = "  ],\n}\n\n// ---- inputs"
VALIDATION_ANCHOR = ("for (const k of ['dashboard', 'force_inspection']) if (k in A && typeof A[k] !== 'boolean') "
                     "throw new Error(`pipeline: ${k} must be true or false`)")
QA_BLOCK = (
    "if (HAS_QA) {\n"
    "  for (const name of ['qa-checks', 'qa-checks-inspection', 'staging', 'mike-test']) phases.push({ phase: name, row_id: null, status: 'not_run', skipped: false, error: null })\n"
    "  log('qa: the four qa phases stand not_run in this sample')\n"
    "}"
)
SAMPLE_OPS = [
    ["replace", META_CLOSE, QA_META_ENTRIES + META_CLOSE],
    ["replace", META_CLOSE, TRAIL_META_ENTRY + META_CLOSE],  # the Trail entry goes last in meta, as pipeline.workflow.js has it
    ["insert_after", "const A = args || {}", "const HAS_QA = A.qa !== undefined"],
    ["insert_after", VALIDATION_ANCHOR,
     "if (HAS_QA && (A.qa === null || typeof A.qa !== 'object' || Array.isArray(A.qa))) throw new Error('pipeline: qa: must be a plain object')"],
    ["insert_before", "phase('Dashboard match')", QA_BLOCK],
]
ALL_ROWS_45 = tuple("45" + c for c in "abcdefghijk")
REC_ROWS = ("45a", "45b", "45c", "45d", "45e", "45f", "45g", "45h")
# the four qa titles with no stage word: only 45i reads red
JUNK_QA_META = (
    "    { title: 'Alpha', detail: 'only with the qa arg: the checks file lint, recorded as one row' },\n"
    "    { title: 'Beta', detail: 'only with the qa arg: a different-model reader inspects the checks file' },\n"
    "    { title: 'Gamma', detail: 'only with the qa arg: the staging run recorded as one row' },\n"
    "    { title: 'Delta', detail: 'only with the qa arg: the owner picks, then the second ring' },\n"
)
# name -> (ops on the sample, rows that must read red). Measured on the sample: a row that stops before the Dashboard match
# phase never reaches an added block, so two mutants leave 45b, 45e and 45f green.
PW_MUTANTS = {
    # doc-named mutants (B_f of C-STAGE-45)
    "owner_list_added_to_returned": ([["replace", ": { slug: A.slug, spec: A.spec, stopped_at, phases, models })", ": { slug: A.slug, spec: A.spec, stopped_at, phases, models, owner_list: null })"]], REC_ROWS),
    "inspection_prompt_word": ([["replace", "You did NOT write this spec; inspect it (I2).", "You did NOT write this spec; inspect it now (I2)."]], ("45a", "45d", "45f", "45g", "45h")),
    "label_changed": ([["replace", "label: 'inspect:spec', phase", "label: 'inspect:specs', phase"]], ("45a", "45d", "45f", "45g", "45h")),
    "effort_changed": ([["replace", "effort: 'max', schema: VERDICT_SCHEMA", "effort: 'high', schema: VERDICT_SCHEMA"]], ("45a", "45d", "45f", "45g", "45h")),
    "log_line_qa_off": ([["insert_after", "phase('Spec')", "log('qa: off')"]], REC_ROWS),
    "validation_runs_on_absent": ([["replace", "if (HAS_QA && (A.qa === null", "if ((A.qa === null"]], REC_ROWS),
    "not_run_entries_when_absent": ([["replace", "if (HAS_QA) {", "if (true) {"]], ("45a", "45c", "45d", "45g", "45h")),
    "qa_relay_before_guard": ([["insert_before", "if (HAS_QA) {", "await relay('qa-probe', 'true')"]], ("45a", "45c", "45d", "45g", "45h")),
    "meta_phases_from_args": ([["replace", META_CLOSE, "  ].concat(args && args.qa ? [{ title: 'Extra', detail: 'x' }] : []),\n}\n\n// ---- inputs"]], ("45i",)),
    "meta_without_new_titles": ([["replace", QA_META_ENTRIES, ""]], ("45i",)),
    "junk_qa_titles": ([["replace", QA_META_ENTRIES, JUNK_QA_META]], ("45i",)),
    "two_qa_titles_one_stage": ([["replace", "{ title: 'QA checks inspection', detail:", "{ title: 'QA checks again', detail:"]], ("45i",)),
    "base_title_edited": ([["replace", "{ title: 'Spec inspection', detail:", "{ title: 'Spec inspections', detail:"]], ("45i",)),
    # the claim says any of the seven: the last base entry, the one a three-entry reading would miss
    "base_title_edited_last": ([["replace", "{ title: 'Codebase', detail:", "{ title: 'Codebase run', detail:"]], ("45i",)),
    "base_detail_edited_middle": ([["replace", "{ title: 'Infra proof', detail: 'only with the infra arg:", "{ title: 'Infra proof', detail: 'only with the infra arg (edited):"]], ("45i",)),
    "trail_entry_missing": ([["replace", TRAIL_META_ENTRY, ""]], ("45i",)),
    "trail_entry_not_last": ([["replace", TRAIL_META_ENTRY, ""], ["replace", QA_META_ENTRIES, TRAIL_META_ENTRY + QA_META_ENTRIES]], ("45i",)),
    "trail_detail_blank": ([["replace", "detail: 'only with the trail arg: the trail checker runs through the phase driver, last' }", "detail: '  ' }"]], ("45i",)),
    "thirteenth_meta_entry": ([["replace", TRAIL_META_ENTRY, TRAIL_META_ENTRY + "    { title: 'Extra', detail: 'x' },\n"]], ("45i",)),
    "unguarded_line_without_qa": ([["insert_after", "const AUTHOR = A.author_model", "const NOTE = 1"]], ("45k",)),
    # one change only the Truth rows of 45h see, and one that mentions qa so 45k lets it pass
    "truth_call_changed_under_qa_test": ([["replace", "gate_scripts_dir: S,", "gate_scripts_dir: S + (HAS_QA ? '' : '/'),"]], ("45h",)),
    # claim 45h names the rows that pass infra, codebase or build_page: a change only they see (the groups ic and bd)
    "infra_label_changed": ([["replace", "'infra-proof:drive'", "'infra-proof:drives'"]], ("45h",)),
    "build_page_label_changed": ([["replace", "relay('build-page', `python3 -I", "relay('build-pages', `python3 -I"]], ("45h",)),
}


def sample_pw(pw0):
    return P.apply_ops(pw0, SAMPLE_OPS)


def mutant_pw(name, pw0):
    return P.apply_ops(sample_pw(pw0), PW_MUTANTS[name][0])


def read_rows(d, pw, pw0, rows=ALL_ROWS_45, first_red=True):
    """The rows 45a..45k run on one PW text: {row: problem list}. 45h stops at the first differing item when first_red."""
    out = {}
    for r in rows:
        if r in REC_ROWS and r != "45h":
            sub = d / r
            sub.mkdir(exist_ok=True)
            out[r] = J45ag(run_45ag(sub, r[-1], pw, pw0))
        elif r == "45h":
            out[r] = J45h(run_45h(d, pw, pw0, first_red=first_red), final=not first_red)
        elif r == "45i":
            sub = d / r
            sub.mkdir(exist_ok=True)
            out[r] = J45i(run_45i(sub, pw, pw0))
        elif r == "45j":
            sub = d / r
            sub.mkdir(exist_ok=True)
            out[r] = J45j(run_45j(sub, pw))
        elif r == "45k":
            sub = d / r
            sub.mkdir(exist_ok=True)
            out[r] = J45k(run_45k(sub, pw, pw0))
        else:
            raise AssertionError("unknown row " + r)
    return out


# =====================================================================================================================
# The stored observations (B_f): synthetic digests of one WL run each, built from plain data. A good X holds what the
# claim's literals describe and reads clean through its judge; a bad X copies it and applies the observable effect of one
# named mutant, and reads red with the text `why` inside a problem. A sim keeps the keys the judges read, no more, and
# only lists, dicts, strings, ints, booleans and None (a stored copy reads back equal).
# =====================================================================================================================
SIM_CF, SIM_CF2 = K.fh(K.checks_text()), K.fh(K.checks_text(reword=True))
SIM_BJ, SIM_RJ = K.sha("build.json of the sim"), K.sha("results.json of the sim")
SIM_MT = "".join('{"id":"%s","answer":"pass"}\n' % i for i in IDS)
SIM_MT2 = "".join('{"id":"%s","answer":"pass"}\n' % i for i in IDS[:2])
SCR, RP = "@S@", "@REPO@"


def sim_list(ids=IDS, word="shows"):
    """A prepare list: one line per id, then `list_sha256 <sha256 of the lines above>`."""
    body = "".join("%s the page %s what check %s names\n" % (i, word, i[-2:]) for i in ids)
    return body + "list_sha256 %s\n" % K.sha(body)


LIST, LIST_B, LIST1 = sim_list(), sim_list(word="reads"), sim_list(IDS[:1])
LIST_H = LIST.rstrip("\n").split("\n")[-1].split()[1]
STALE_X = {"rc": 2, "out": "staging_not_green stale\n", "d_staging": 0, "d_mike": 0}


def en(phase, rid=None, status=None, skipped=False, error=None):
    return {"phase": phase, "row_id": rid, "status": status, "skipped": skipped, "error": error}


def cl(kind, cmd=None, marks=(), answer=False, ex=None):
    """One call digest: a relay call carries its command text, a step carries the prompt marks it holds."""
    return {"kind": kind, "relay": cmd is not None, "cmd": cmd, "marks": list(marks), "answer": answer, "model": None, "exit": ex}


def py(script, *a):
    return ["python3", "-I", "%s/%s" % (SCR, script), "--repo", RP, "--slug", "acme"] + list(a)


def gate_call(stage, ins, inner, force=False, probe=False, ex=0):
    t = py("gate_phase.py", "--stage", stage) + (["--resume-only"] if probe else []) + (["--force"] if force else [])
    for rel in ins:
        t += ["--input", "%s/%s" % (RP, rel)]
    return cl("relay", " ".join(t + ["--"] + inner), ex=ex)


RING2 = py("gate_phase.py", "--stage", "mike-test", "--force", "--input", "%s/%s" % (RP, CFREL), "--input", "%s/%s" % (RP, BJREL),
           "--input", "%s/%s" % (RP, MTREL), "--") + py("qa_check.py", "--ring", "2")
PREPARE = " ".join(py("qa_owner.py", "prepare"))
GS_INS = (CFREL, BJREL, RJREL)


def ring2_call(tokens=None, ex=0):
    return cl("relay", " ".join(tokens or RING2), ex=ex)


def prepare_call():
    return cl("relay", PREPARE, ex=0)


def probes():
    return [gate_call("qa-checks", (CFREL, K.World.SP), py("qa_check.py", "--ring", "0"), probe=True),
            gate_call("qa-checks-inspection", (CFREL, K.World.QR), py("qa_check.py", "--inspection"), probe=True),
            gate_call("staging", GS_INS, py("qa_check.py", "--ring", "1"), probe=True)]


def calls_front(prep=True, driver=True, stage_gate=True):
    """The calls of a call that runs the four phases: qa-checks gate, inspector, inspection gate, build, build-read, driver,
    staging gate, then prepare."""
    out = [gate_call("qa-checks", (CFREL, K.World.SP), py("qa_check.py", "--ring", "0")), cl("qa-inspector", marks=[MARKS[0]]),
           gate_call("qa-checks-inspection", (CFREL, K.World.QR), py("qa_check.py", "--inspection")),
           cl("relay", " ".join(py("qa_check.py", "--build", "--commit", "abcdef1")), ex=0), cl("build-read", marks=[MARKS[3]])]
    if driver:
        out.append(cl("driver", marks=[MARKS[2]]))
    if stage_gate:
        out.append(gate_call("staging", GS_INS, py("qa_check.py", "--ring", "1")))
    return out + ([prepare_call()] if prep else [])


def rw(rid, status, first, ins=(), lines=(), checker="qa_check.py"):
    return {"id": rid, "status": status, "checker": checker, "model": None, "first": first, "lines": list(lines),
            "inputs": [{"path": "%s/%s" % (RP, rel), "sha256": sha} for rel, sha in ins]}


def r1first(cf=SIM_CF, pas=3, fail=0, blocked=0):
    return "qa: ring=1 checks=3 pass=%d fail=%d blocked=%d sha=%s" % (pas, fail, blocked, cf[:12])


def r2first(cf=SIM_CF, pas=3, fail=0, fp=0):
    return "qa: ring=2 checks=3 pass=%d fail=%d blocked=0 sha=%s false_positive=%d" % (pas, fail, cf[:12], fp)


def rows_front(cf=SIM_CF, ids=(3, 4, 5), spec=True):
    """The new rows of a call that runs everything up to staging."""
    r = {"qa-checks": [rw(ids[0], "pass", "qa lint ok", [(CFREL, cf)])],
         "qa-checks-inspection": [rw(ids[1], "pass", "qa inspection ok", [(CFREL, cf)])],
         "staging": [rw(ids[2], "pass", r1first(cf), [(CFREL, cf), (BJREL, SIM_BJ), (RJREL, SIM_RJ)])]}
    if spec:
        r["spec"] = [rw(1, "pass", "spec ok", checker="spec_check.py")]
        r["spec-inspection"] = [rw(2, "pass", "spec inspection ok", checker="spec_check.py")]
    return r


def e_front(fresh=True, ids=(3, 4, 5), cached_base=None):
    """The entries up to and including staging (all pass). cached_base: the spec entries read a skip even when the rest runs."""
    sk = not fresh
    bs = sk if cached_base is None else cached_base
    return [en("spec", 1, "pass", bs), en("spec-inspection", 2, "pass", bs), en("qa-checks", ids[0], "pass", sk),
            en("qa-checks-inspection", ids[1], "pass", sk), en("dashboard-match", None, "not_run"), en("staging", ids[2], "pass", sk)]


def sim_T(ents, stop, calls, rows=None, owner=None, mt=None, cf=SIM_CF, bj=SIM_BJ, rj=True):
    rows = {s: list((rows or {}).get(s, ())) for s in ALL_STAGES}
    ret = {"phases": ents, "stopped_at": stop}
    if owner is not None:
        ret["owner_list"] = owner
    return {"repo": RP, "S": SCR, "threw": None, "threw_name": None, "returned": ret, "calls": calls,
            "delta": {s: len(rows[s]) for s in ALL_STAGES}, "rows": rows, "problems": [],
            "files": {"cf": cf, "bj": bj, "mt": K.sha(mt) if mt is not None else None, "rj_ids": list(IDS) if rj else None},
            "mt": mt}


def t1(owner=LIST, cf=SIM_CF, ids=(3, 4, 5), prep=True):
    """A first call: the four phases run, staging passes, the run waits for the owner (stopped_at mike-test)."""
    return sim_T(e_front(True, ids) + [dict(WAITING)], "mike-test", calls_front(prep), rows_front(cf, ids), owner, None, cf)


def t_wait(mt=SIM_MT2, owner=LIST):
    """A later call that finds the staging verdict cached and a pick missing: probes, prepare, the waiting entry."""
    return sim_T(e_front(False) + [dict(WAITING)], "mike-test", probes() + [prepare_call()], {}, owner, mt)


def t_pass(rid=7, mt=SIM_MT, cf=SIM_CF, ring2=None, first=None, ids=(3, 4, 5)):
    """A later call that finds a pick for every id: one ring-2 gate, one new passing row."""
    ents = e_front(False, ids) + [en("mike-test", rid, "pass")]
    rows = {"mike-test": [rw(rid, "pass", first or r2first(cf), [(CFREL, cf), (BJREL, SIM_BJ), (MTREL, K.sha(mt))])]}
    return sim_T(ents, None, probes() + [prepare_call(), ring2_call(ring2)], rows, None, mt, cf)


def ent_of(T, phase):
    return next(e for e in T["returned"]["phases"] if e["phase"] == phase)


def drop_ent(T, phase):
    T["returned"]["phases"] = [e for e in T["returned"]["phases"] if e["phase"] != phase]


def gate_of(T, stage, probe=False):
    return next(c for c in T["calls"] if c["relay"] and "--stage %s " % stage in c["cmd"] + " " and ("--resume-only" in c["cmd"]) == probe
                and "gate_phase.py" in c["cmd"])


def set_ring2(T, tokens):
    """Swap the command of T's mike-test gate call."""
    gate_of(T, "mike-test")["cmd"] = " ".join(tokens)


def row(name, good, bads):
    """A stored row: its good observation and one bad observation per (mutant, why, edit). `edit` changes a copy of the good
    X in place; an edit that changes nothing would read green, so it stops the import."""
    out = {"name": name, "exp": {"row": name, "claim": "C-STAGE-" + name[:2]}, "good": [{"obs": copy.deepcopy(good)}], "bad": []}
    for mutant, why, edit in bads:
        X = copy.deepcopy(good)
        edit(X)
        assert X != good, "row %s: the edit of mutant %r changes nothing" % (name, mutant)
        out["bad"].append({"mutant": mutant, "why": why, "obs": X})
    return out


JUDGES = {"42a": J42a, "42b": J42b, "42c": J42c, "42d": J42d, "42e": J42e, "42f": J42f,
          "43a": J43a, "43b": J43b, "43c": J43c, "43d": J43d, "43e": J43e, "43f": J43f, "43g": J43g,
          "44a": J44a, "44b": J44b, "44c": J44c, "44d": J44d, "44e": J44e, "44f": J44f, "44g": J44g, "44h": J44h, "44i": J44i,
          "45a": J45a, "45b": J45b, "45c": J45c, "45d": J45d, "45e": J45e, "45f": J45f, "45g": J45g, "45h": J45h,
          "45i": J45i, "45j": J45j, "45k": J45k}


def judge_row(exp, obs):
    """The verdict over a stored observation: the row's own judge."""
    return JUDGES[exp["row"]](obs)


# ---- C-STAGE-42: the stored rows --------------------------------------------------------------------------------------
MUT42 = ["prepare called before the staging gate", "prepare called after a red row", "owner_list is a fixed text",
         "prepare stdout with one line changed", "QO list adds a run-1 png line", "ring-2 gate called while a pick stands missing",
         "waiting entry carrying a row_id", "waiting entry carrying a status", "waiting state returned as stopped_at null",
         "workflow writes the picks itself", "ring-2 call with --model sonnet", "ring-2 call without --force",
         "ring-2 call with results.json among its inputs", "ring-2 call with the inputs reordered", "pass entry with no row",
         "prepare lists after a changed check file instead of refusing stale", "prepare call before the new staging gate after a change"]


def with_gate_row(T, status="fail"):
    """The effect of a ring-2 gate called with a pick missing: the gate call, an exit-2 row, delta 1."""
    T["calls"].append(ring2_call(ex=2))
    T["rows"]["mike-test"] = [rw(6, status, r2first(SIM_CF, 2, 1, 0), [(CFREL, SIM_CF), (BJREL, SIM_BJ), (MTREL, K.sha(SIM_MT2))])]
    T["delta"]["mike-test"] = 1


def r42a():
    def png(X):
        s = LIST.replace("list_sha256", "QA-ACME-01 see run-1/QA-ACME-01.png\nlist_sha256")
        X["x"]["prep"] = s
        X["calls"][0]["returned"]["owner_list"] = s

    def writes(X):
        T = X["calls"][0]
        T["calls"].append(cl("relay", " ".join(py("qa_owner.py", "record", "--id", "QA-ACME-01", "--answer", "pass")), answer=True, ex=0))
        T["mt"] = SIM_MT
        T["files"]["mt"] = K.sha(SIM_MT)

    def edit(f):
        def g(X):
            f(X["calls"][0])
        return g

    def entry_(**kw):
        return edit(lambda T: ent_of(T, "mike-test").update(kw))

    return row("42a", {"calls": [t1()], "x": {"prep": LIST}}, [
        ("owner_list is a fixed text", "owner_list against the direct prepare stdout", edit(lambda T: T["returned"].update(owner_list=LIST_B))),
        ("prepare stdout with one line changed", "owner_list against the direct prepare stdout",
         edit(lambda T: T["returned"].update(owner_list=LIST.replace("QA-ACME-02 the page shows", "QA-ACME-02 the page showed")))),
        ("QO list adds a run-1 png line", "owner_list lines holding png|observed|run-", png),
        ("ring-2 gate called while a pick stands missing", "mike-test rows written", edit(with_gate_row)),
        ("waiting entry carrying a row_id", "the mike-test entry", entry_(row_id=6)),
        ("waiting entry carrying a status", "the mike-test entry", entry_(status="pending")),
        ("waiting state returned as stopped_at null", "stopped_at", edit(lambda T: T["returned"].update(stopped_at=None))),
        ("workflow writes the picks itself", "a command or prompt holds --answer", writes),
        ("no prepare call at all", "no qa_owner.py prepare call", edit(lambda T: T.update(calls=[c for c in T["calls"] if "qa_owner.py" not in (c["cmd"] or "")]))),
        ("owner_list left out of the return", "owner_list reads", edit(lambda T: T["returned"].pop("owner_list"))),
    ])


def t_stag_red(kind):
    """A staging that stays red: the entry and its row (fail, blocked) or the refusal (no row, no verdict)."""
    ents, rows = e_front()[:5], rows_front()
    if kind == "refused":
        ents.append(en("staging", None, None, False, "staging: the repo holds no commit to test"))
        rows["staging"] = []
        cs = calls_front(prep=False, driver=False, stage_gate=False)
        cs[3]["exit"] = 2
        return sim_T(ents, "staging", cs, rows, None, None, SIM_CF, None, False)
    ents.append(en("staging", 14, "fail"))
    first = r1first(pas=2, fail=1) if kind == "fail" else r1first(pas=2, blocked=1)
    rows["staging"] = [rw(14, "fail", first, [(CFREL, SIM_CF), (BJREL, SIM_BJ), (RJREL, SIM_RJ)])]
    return sim_T(ents, "staging", calls_front(prep=False), rows)


def r42b():
    def before(X):
        T = X["calls"][0]
        gi = T["calls"].index(gate_of(T, "staging"))
        T["calls"].insert(gi, prepare_call())
        T["returned"]["owner_list"] = LIST

    def after(X):
        T = X["calls"][1]
        T["calls"].append(prepare_call())
        T["returned"]["owner_list"] = LIST

    def waits(X):
        T = X["calls"][0]
        T["returned"]["stopped_at"] = "mike-test"
        T["returned"]["phases"].append(dict(WAITING))

    def pass_(X):
        ent_of(X["calls"][2], "staging").update(status="pass", row_id=5)

    return row("42b", {"calls": [t_stag_red("fail"), t_stag_red("blocked"), t_stag_red("refused")], "x": {}}, [
        ("prepare called before the staging gate", "case 1: prepare calls", before),
        ("prepare called after a red row", "case 2: owner_list reads a string", after),
        ("waiting returned with staging red", "case 1: stopped_at", waits),
        ("a refused staging read as a pass", "the staging entry reads", pass_),
    ])


def x42c(call2=None):
    D = [t1(), call2 or t_pass()]
    return {"calls": D, "x": {"prep": LIST, "lh1": LIST_H, "mt_written": SIM_MT}}


def r42c():
    def ring(f):
        def g(X):
            t = list(RING2)
            f(t)
            set_ring2(X["calls"][1], t)
        return g

    def swap(t):
        t[11], t[13] = t[13], t[11]

    def no_row(X):
        T = X["calls"][1]
        T["rows"]["mike-test"] = []
        T["delta"]["mike-test"] = 0

    def driver(X):
        X["calls"][1]["calls"].insert(0, cl("driver", marks=[MARKS[2]]))

    return row("42c", x42c(), [
        ("ring-2 call with --model sonnet", "ring-2 gate TOK holds", ring(lambda t: t.extend(["--model", "sonnet"]))),
        ("ring-2 call without --force", "ring-2 gate TOK holds", ring(lambda t: t.remove("--force"))),
        ("ring-2 call with results.json among its inputs", "ring-2 gate TOK holds",
         ring(lambda t: t.__setitem__(slice(16, 16), ["--input", "%s/%s" % (RP, RJREL)]))),
        ("ring-2 call with the inputs reordered", "token 11 is", ring(swap)),
        ("pass entry with no row", "mike-test entry", no_row),
        ("the driver reran for the passing call", "driver steps", driver),
        ("a model set on the ring-2 row", "row model", lambda X: X["calls"][1]["rows"]["mike-test"][0].update(model="sonnet")),
    ])


def x42d():
    return {"calls": [t1(), t_wait(), t_pass(7, SIM_MT)], "x": {"prep": LIST}}


def r42d():
    def gate2(X):
        with_gate_row(X["calls"][1])

    def null2(X):
        X["calls"][1]["returned"]["stopped_at"] = None

    def row2(X):
        ent_of(X["calls"][1], "mike-test").update(row_id=6)

    def nogate3(X):
        T = X["calls"][2]
        T["calls"] = [c for c in T["calls"] if c["cmd"] != " ".join(RING2)]
        T["rows"]["mike-test"], T["delta"]["mike-test"] = [], 0
        T["returned"].update(stopped_at="mike-test")

    return row("42d", x42d(), [
        ("ring-2 gate called while a pick stands missing", "(two of three picks): mike-test rows written", gate2),
        ("waiting state returned as stopped_at null", "call 2 (two of three picks): stopped_at", null2),
        ("waiting entry carrying a row_id", "the mike-test entry", row2),
        ("call 3 does not call the gate", "call 3: stopped_at", nogate3),
    ])


def x42e():
    D = [t1(), t_pass(7, SIM_MT), t_pass(8, SIM_MT)]
    return {"calls": D, "x": {"prep": LIST, "lh1": LIST_H, "mt_written": SIM_MT}}


def r42e():
    def reuse(X):
        T = X["calls"][2]
        T["calls"] = [c for c in T["calls"] if c["cmd"] != " ".join(RING2)]
        T["rows"]["mike-test"], T["delta"]["mike-test"] = [], 0
        ent_of(T, "mike-test").update(row_id=7, skipped=True)

    return row("42e", x42e(), [("a cached pass entry hides the new ring-2 run", "call 3: mike-test gate calls", reuse)])


def x42f():
    cf2 = SIM_CF2
    ents = e_front(True, (9, 10, 11), cached_base=True) + [dict(WAITING)]
    T3 = sim_T(ents, "mike-test", calls_front(), dict(rows_front(cf2, (9, 10, 11), spec=False)), sim_list(word="reads"), None, cf2)
    return {"calls": [t1(), t_pass(7, SIM_MT), T3], "x": {"prep": LIST, "lh1": LIST_H, "mt_written": SIM_MT, "stale": dict(STALE_X)}}


def r42f():
    def lists(X):
        X["x"]["stale"].update(rc=0, out=LIST)

    def order(X):
        T = X["calls"][2]
        c = T["calls"]
        c.insert(c.index(gate_of(T, "staging")), c.pop())

    def wrote(X):
        X["x"]["stale"]["d_mike"] = 1

    def nogate(X):
        T = X["calls"][2]
        T["calls"].remove(gate_of(T, "staging"))

    return row("42f", x42f(), [
        ("prepare lists after a changed check file instead of refusing stale", "prepare exit after the reword", lists),
        ("prepare call before the new staging gate after a change", "a prepare call comes before the new staging gate", order),
        ("prepare wrote a row", "rows written by that prepare call", wrote),
        ("no new staging gate after the reword", "no new staging gate after the reword", nogate),
    ])


# ---- C-STAGE-43: the stored rows --------------------------------------------------------------------------------------
MUT43 = ["red row returned as waiting_for_owner", "red row returned as pass", "red row returned as stopped_at null",
         "error names the first red id only", "error names a passing id", "owner_fail id dropped from error",
         "ring 2 stops at the first red id", "cached entry hides the new row on a plain rerun",
         "false-positive block keyed on build_id", "block no change lifts", "staging rerun over the failed ids only",
         "block keyed on the check file alone", "old picks accepted after a check-file change"]
SIM_BJ2, LIST_H2 = K.sha("build.json of the redeploy"), LIST_B.rstrip("\n").split("\n")[-1].split()[1]


def mt_of(pairs):
    """An MT text of the sim: one pick line per (id, answer)."""
    return "".join('{"id":"%s","answer":"%s"}\n' % (i, a) for i, a in pairs)


SIM_PICKS = {"43a": mt_of([("QA-ACME-01", "pass"), ("QA-ACME-02", "fail"), ("QA-ACME-03", "pass")]),
             "43b": mt_of([("QA-ACME-01", "fail"), ("QA-ACME-02", "fail"), ("QA-ACME-03", "pass")]),
             "43c": mt_of([("QA-ACME-03", "pass"), ("QA-ACME-02", "fail"), ("QA-ACME-01", "fail")])}


def red_err(kinds):
    """The error text of a red mike-test entry: each red id once, with the finding that names it."""
    return "mike-test: " + "; ".join("%s %s" % (i, k) for i, k in sorted(kinds.items()))


def build_call(ex=0):
    return cl("relay", " ".join(py("qa_check.py", "--build", "--commit", "abcdef1")), ex=ex)


def t_red(name, rid=7, ids=(3, 4, 5), cf=SIM_CF):
    """A later call whose picks hold red ids: one failed ring-2 row, the entry that names it, the staging verdict read cached."""
    kinds, pf = RED[name]
    mt = SIM_PICKS[name]
    ents = e_front(False, ids) + [en("mike-test", rid, "fail", False, red_err(kinds))]
    lines = ["%s %s" % (k, i) for i, k in sorted(kinds.items())]
    rows = {"mike-test": [rw(rid, "fail", r2first(cf, *pf), [(CFREL, cf), (BJREL, SIM_BJ), (MTREL, K.sha(mt))], lines)]}
    return sim_T(ents, "mike-test", probes() + [prepare_call(), ring2_call()], rows, None, mt, cf)


def x43(name, *more):
    return {"calls": [t1(), t_red(name)] + list(more), "x": {"prep": LIST, "lh1": LIST_H, "mt_written": SIM_PICKS[name]}}


def on(i, f):
    """An edit of call i (0-based) of a stored X."""
    return lambda X: f(X["calls"][i])


def r43abc():
    def last(T):
        return T["returned"]["phases"][-1]

    def as_waiting(T):
        T["returned"]["phases"][-1] = dict(WAITING)

    def as_pass(T):
        last(T).update(status="pass", error=None)
        T["returned"]["stopped_at"] = None

    def only_first(T):
        last(T).update(error=red_err({"QA-ACME-01": "false_positive"}))
        T["rows"]["mike-test"][0]["lines"] = T["rows"]["mike-test"][0]["lines"][:1]

    def err(T, kinds):
        last(T).update(error=red_err(kinds))

    return [
        row("43a", x43("43a"), [
            ("red row returned as waiting_for_owner", "the mike-test entry status", on(1, as_waiting)),
            ("red row returned as pass", "the mike-test entry status", on(1, as_pass)),
            ("red row returned as stopped_at null", "stopped_at", on(1, lambda T: T["returned"].update(stopped_at=None))),
            ("error names a passing id", "ids found in the entry's error",
             on(1, lambda T: err(T, {"QA-ACME-01": "false_positive", "QA-ACME-02": "false_positive"}))),
            ("error names no red id", "ids found in the entry's error", on(1, lambda T: last(T).update(error="mike-test: red"))),
            ("the staging verdict read fresh again", "driver steps", on(1, lambda T: T["calls"].insert(0, cl("driver", marks=[MARKS[2]])))),
        ]),
        row("43b", x43("43b"), [
            ("error names the first red id only", "ids found in the entry's error",
             on(1, lambda T: err(T, {"QA-ACME-01": "false_positive"}))),
            ("ring 2 stops at the first red id", "finding lines", on(1, lambda T: T["rows"]["mike-test"][0].update(lines=T["rows"]["mike-test"][0]["lines"][:1]))),
        ]),
        row("43c", x43("43c"), [
            ("owner_fail id dropped from error", "ids found in the entry's error", on(1, lambda T: err(T, {"QA-ACME-02": "false_positive"}))),
            ("owner_fail finding line dropped", "finding lines", on(1, lambda T: T["rows"]["mike-test"][0].update(lines=["false_positive QA-ACME-02"]))),
        ]),
    ]


def r43d():
    def hide(T):
        T["calls"] = [c for c in T["calls"] if c["cmd"] != " ".join(RING2)]
        T["rows"]["mike-test"], T["delta"]["mike-test"] = [], 0
        ent_of(T, "mike-test").update(row_id=7, skipped=True)

    return row("43d", x43("43a", t_red("43a", rid=8)), [("cached entry hides the new row on a plain rerun", "call 3: mike-test rows written", on(2, hide))])


def t_block(ids=(3, 4, 5), rid=15, cf=SIM_CF, bj=SIM_BJ2):
    """A call after a red ring-2 row with nothing changed but the build: the staging gate reads the false-positive block."""
    ents = e_front(False, ids)[:5] + [en("staging", rid, "fail")]
    calls = probes()[:2] + [build_call(), cl("build-read", marks=[MARKS[3]]), cl("driver", marks=[MARKS[2]]),
                            gate_call("staging", GS_INS, py("qa_check.py", "--ring", "1"))]
    rows = {"staging": [rw(rid, "fail", "no_verdict false_positive_unaddressed QA-ACME-02", [(CFREL, cf), (BJREL, bj), (RJREL, SIM_RJ)])]}
    return sim_T(ents, "staging", calls, rows, None, SIM_PICKS["43a"], cf, bj)


def t_lifted(ids=(3, 4, 5), rid=15, cf=SIM_CF, bj=SIM_BJ2):
    """A call after a red ring-2 row and a change the block names: the staging gate passes, the run waits for the owner again."""
    ents = e_front(False, ids)[:5] + [en("staging", rid, "pass"), dict(WAITING)]
    calls = probes()[:2] + [build_call(), cl("build-read", marks=[MARKS[3]]), cl("driver", marks=[MARKS[2]]),
                            gate_call("staging", GS_INS, py("qa_check.py", "--ring", "1")), prepare_call()]
    rows = {"staging": [rw(rid, "pass", r1first(cf), [(CFREL, cf), (BJREL, bj), (RJREL, SIM_RJ)])]}
    return sim_T(ents, "mike-test", calls, rows, LIST, SIM_PICKS["43a"], cf, bj)


def r43e():
    def lifted(X):
        X["calls"][2] = t_lifted()

    return row("43e", x43("43a", t_block()), [("false-positive block keyed on build_id", "the staging row status", lifted)])


def x43f():
    cf2 = SIM_CF2
    ents = e_front(True, (9, 10, 11), cached_base=True) + [dict(WAITING)]
    T3 = sim_T(ents, "mike-test", calls_front(), rows_front(cf2, (9, 10, 11), spec=False), LIST_B, SIM_PICKS["43a"], cf2)
    T4 = t_pass(13, SIM_MT, cf2, ids=(9, 10, 11))
    X = x43("43a", T3, T4)
    X["x"].update(lh2=LIST_H2, all_mt3=["fail"])
    return X


def r43f():
    def blocked(X):
        T = X["calls"][2]
        ent_of(T, "staging").update(status="fail")
        T["rows"]["staging"][0].update(status="fail", first="no_verdict false_positive_unaddressed QA-ACME-02")
        T["returned"]["stopped_at"] = "staging"
        drop_ent(T, "mike-test")

    def old_picks(X):
        T = X["calls"][2]
        T["returned"]["stopped_at"] = None
        T["returned"]["phases"][-1] = en("mike-test", 12, "pass")
        T["calls"].append(ring2_call())
        T["rows"]["mike-test"] = [rw(12, "pass", r2first(SIM_CF2), [(CFREL, SIM_CF2), (BJREL, SIM_BJ), (MTREL, K.sha(SIM_PICKS["43a"]))])]
        T["delta"]["mike-test"] = 1
        X["x"]["all_mt3"] = ["fail", "pass"]

    return row("43f", x43f(), [
        ("block no change lifts", "the staging row status", blocked),
        ("staging rerun over the failed ids only", "the ids RJ lists", on(2, lambda T: T["files"].update(rj_ids=["QA-ACME-02"]))),
        ("old picks accepted after a check-file change", "a mike-test row of status pass stands in the ledger", old_picks),
        ("old picks accepted, the run goes on", "call 3: stopped_at", old_picks),
        ("the new list reads like the first", "list_sha256 of PREP on the new file", lambda X: X["x"].update(lh2=LIST_H)),
    ])


def r43g():
    def blocked(X):
        X["calls"][2] = t_block()

    def cached(T):
        T["rows"]["staging"], T["delta"]["staging"] = [], 0
        T["calls"] = [c for c in T["calls"] if c["kind"] != "driver"]
        ent_of(T, "staging").update(skipped=True, row_id=5)

    return row("43g", x43("43a", t_lifted()), [
        ("block no change lifts", "the staging row status", blocked),
        ("block keyed on the check file alone", "driver steps", on(2, cached)),
    ])


# ---- C-STAGE-44: the stored rows --------------------------------------------------------------------------------------
MUT44 = ["tier ignored, every tier acts as A", "tier A acting as B", "not_run entry with skipped true", "not_run entry with error set",
         "not_run entry with status skipped", "not_run entry with a row id", "row written for a not_run phase",
         "gate call made for a not_run phase", "agent step made for a not_run phase", "--build call made for a not_run phase",
         "stopped_at of a not_run run set to one of the four", "bare existence test of the check file",
         "count of [[ tables instead of [[check]] tables", "existence test on the default path while qa.checks names another",
         "lint-red file read as no file", "substring test for [[check]] instead of a header scan"]
SIM_CF1, SIM_CF0, SIM_CF0X, SIM_CF0C = K.fh(cf_one()), K.fh(CF0), K.fh(CF0X), K.fh(CF0C)
SIM_O = {s: {"phase": s, "status": st, "skipped": False, "error": None}
         for s, st in (("spec", "pass"), ("spec-inspection", "pass"), ("dashboard-match", "not_run"))}


def e_base():
    return [en("spec", 1, "pass"), en("spec-inspection", 2, "pass")]


def rows_base():
    return {"spec": [rw(1, "pass", "spec ok", checker="spec_check.py")],
            "spec-inspection": [rw(2, "pass", "spec inspection ok", checker="spec_check.py")]}


def t_not_run(cf=None):
    """A tier B or C run with no usable check file: the four qa entries read not_run, nothing else happens, the run goes on."""
    ents = e_base() + [dict(NOT_RUN, phase="qa-checks"), dict(NOT_RUN, phase="qa-checks-inspection"), en("dashboard-match", None, "not_run"),
                       dict(NOT_RUN, phase="staging"), dict(NOT_RUN, phase="mike-test")]
    return sim_T(ents, None, [], rows_base(), None, None, cf, None, False)


def t_refused(cf=None):
    """A tier-A run with no check file: the qa-checks entry carries the refusal, no row lands, nothing after it runs."""
    ents = e_base() + [en("qa-checks", None, None, False, "qa-checks: no check file at the path the run reads")]
    return sim_T(ents, "qa-checks", [], rows_base(), None, None, cf, None, False)


def t_lint_red(cf=SIM_CF):
    """A run whose qa-checks gate reads a red lint: one fail row, the entry that names it, the run stops there."""
    rows = rows_base()
    rows["qa-checks"] = [rw(3, "fail", "qa lint: spec_moved QA-ACME-01", [(CFREL, cf), (K.World.SP, K.sha("the edited spec"))], ["spec_moved QA-ACME-01"])]
    calls = [gate_call("qa-checks", (CFREL, K.World.SP), py("qa_check.py", "--ring", "0"))]
    return sim_T(e_base() + [en("qa-checks", 3, "fail")], "qa-checks", calls, rows, None, None, cf, None, False)


def t_one():
    """A tier B or C run over CHECKS_1: the four phases run and the owner list names QA-ACME-01 only."""
    T = t1(LIST1, SIM_CF1)
    T["rows"]["staging"][0]["first"] = "qa: ring=1 checks=1 pass=1 fail=0 blocked=0 sha=%s" % SIM_CF1[:12]
    return T


def each(f):
    """An edit that applies f to every call of a stored X: a code mutant acts on every tier alike."""
    def g(X):
        for T in X["calls"]:
            f(T)
    return g


def swap(make):
    """An edit that replaces every call of a stored X by a fresh T."""
    def g(X):
        X["calls"][:] = [make() for _ in X["calls"]]
    return g


def nr_edits():
    """The bads a not_run X shares, one named mutant each: (mutant, why, edit over one T)."""
    def written(T):
        T["rows"]["staging"] = [rw(5, "pass", r1first(), [(CFREL, SIM_CF), (BJREL, SIM_BJ), (RJREL, SIM_RJ)])]
        T["delta"]["staging"] = 1

    def add(c):
        return lambda T: T["calls"].append(c)

    def upd(stage, **kw):
        return lambda T: ent_of(T, stage).update(kw)

    return {
        "skipped": ("not_run entry with skipped true", "the qa-checks-inspection entry", upd("qa-checks-inspection", skipped=True)),
        "error": ("not_run entry with error set", "the staging entry", upd("staging", error="staging: not run")),
        "status": ("not_run entry with status skipped", "the mike-test entry", upd("mike-test", status="skipped")),
        "rowid": ("not_run entry with a row id", "the qa-checks entry", upd("qa-checks", row_id=3)),
        "row": ("row written for a not_run phase", "rows written for the four stages", written),
        "gate": ("gate call made for a not_run phase", "gate calls for the four stages",
                 add(gate_call("qa-checks", (CFREL, K.World.SP), py("qa_check.py", "--ring", "0")))),
        "agent": ("agent step made for a not_run phase", "qa inspector, build-read and driver steps", add(cl("qa-inspector", marks=[MARKS[0]]))),
        "build": ("--build call made for a not_run phase", "qa_check.py --build calls", add(build_call())),
        "stop": ("stopped_at of a not_run run set to one of the four", "stopped_at", lambda T: T["returned"].update(stopped_at="staging")),
        "owner": ("qa_owner.py call made for a not_run phase", "qa_owner.py calls", add(prepare_call())),
        "ol": ("owner list returned by a not_run run", "owner_list reads a string", lambda T: T["returned"].update(owner_list=LIST)),
        "base": ("a base entry changed by the qa branch", "should equal O's", upd("spec", skipped=True)),
    }


def pick(*keys):
    ed = nr_edits()
    return [(ed[k][0], ed[k][1], each(ed[k][2])) for k in keys]


def r44a():
    def red(f):
        return each(lambda T: f(ent_of(T, "qa-checks")))

    def row_(T):
        T["rows"]["qa-checks"] = [rw(3, "fail", "qa lint: spec_moved QA-ACME-01", [(CFREL, SIM_CF)], ["spec_moved QA-ACME-01"])]
        T["delta"]["qa-checks"] = 1

    def after(T):
        T["returned"]["phases"].append(dict(NOT_RUN, phase="qa-checks-inspection"))

    return row("44a", {"calls": [t_refused(), t_refused()], "x": {}}, [
        ("tier A acting as B", "stopped_at", swap(t_not_run)),
        ("tier A acting as B", "a tier-A refusal reads not_run", lambda X: X["calls"].__setitem__(1, t_not_run())),
        ("tier-A refusal returned as not_run", "a tier-A refusal reads not_run", red(lambda e: e.update(status="not_run"))),
        ("tier-A refusal with a blank error", "non-blank text", red(lambda e: e.update(error="  "))),
        ("tier-A refusal with skipped true", "the qa-checks entry skipped", red(lambda e: e.update(skipped=True))),
        ("tier-A refusal carrying a row id", "the qa-checks entry row_id", red(lambda e: e.update(row_id=3))),
        ("row written for a tier-A refusal", "qa-checks rows written", each(row_)),
        ("entry after a tier-A refusal", "entry order", each(after)),
        ("agent step after a tier-A refusal", "qa inspector, build-read and driver steps", each(lambda T: T["calls"].append(cl("qa-inspector", marks=[MARKS[0]])))),
        ("--build call after a tier-A refusal", "qa_check.py --build calls", each(lambda T: T["calls"].append(build_call()))),
    ])


def nr_row(name, make, extra, keys):
    return row(name, {"calls": [make() for _ in range(1 if name in ("44b", "44c") else 2)], "x": {"O": copy.deepcopy(SIM_O)}}, extra + pick(*keys))


def r44b():
    return nr_row("44b", t_not_run, [("tier ignored, every tier acts as A", "entry order", swap(t_refused))],
                  ("skipped", "error", "status", "rowid", "row", "gate", "agent", "build", "stop", "owner", "ol", "base"))


def r44c():
    return nr_row("44c", t_not_run, [("tier ignored, every tier acts as A", "entry order", swap(t_refused))], ("row", "gate", "stop"))


def r44d():
    return nr_row("44d", lambda: t_not_run(SIM_CF0), [
        ("tier ignored, every tier acts as A", "entry order", swap(lambda: t_lint_red(SIM_CF0))),
        ("bare existence test of the check file", "entry order", swap(lambda: t_lint_red(SIM_CF0))),
    ], ("skipped", "stop"))


def r44e():
    return nr_row("44e", lambda: t_not_run(SIM_CF0X), [
        ("tier ignored, every tier acts as A", "entry order", swap(lambda: t_lint_red(SIM_CF0X))),
        ("count of [[ tables instead of [[check]] tables", "the qa-checks entry", swap(lambda: t_lint_red(SIM_CF0X))),
    ], ("agent", "row"))


def r44i():
    return nr_row("44i", lambda: t_not_run(SIM_CF0C), [
        ("tier ignored, every tier acts as A", "entry order", swap(lambda: t_lint_red(SIM_CF0C))),
        ("substring test for [[check]] instead of a header scan", "entry order", swap(lambda: t_lint_red(SIM_CF0C))),
    ], ("agent", "row", "stop"))


def r44f():
    def drv(T):
        T["calls"] = [c for c in T["calls"] if c["kind"] != "driver"]

    return row("44f", {"calls": [t_one(), t_one()], "x": {}}, [
        ("lint-green file with one check read as no file", "qa-checks rows written", swap(lambda: t_not_run(SIM_CF1))),
        ("exempt tables counted as checks", "owner_list should hold exactly", each(lambda T: T["returned"].update(owner_list=LIST))),
        ("driver step dropped from a run with checks", "driver steps", each(drv)),
    ])


def r44g():
    def both(X):
        X["calls"][0] = t_not_run()
        X["calls"][1] = t1()

    return row("44g", {"calls": [t1(), t_not_run(SIM_CF)], "x": {"O": copy.deepcopy(SIM_O)}}, [
        ("existence test on the default path while qa.checks names another", "custom path run", both),
        ("existence test on the default path while qa.checks names another", "default path run", lambda X: X["calls"].__setitem__(1, t1())),
    ])


def r44h():
    def as_nr(X):
        X["calls"][:] = [t_not_run(SIM_CF) for _ in X["calls"]]

    def go_on(T):
        T["returned"]["phases"].append(en("qa-checks-inspection", 4, "pass"))
        T["returned"]["stopped_at"] = "mike-test"

    return row("44h", {"calls": [t_lint_red(), t_lint_red()], "x": {}}, [
        ("lint-red file read as no file", "stopped_at", as_nr),
        ("red lint ignored, the inspection goes on", "the qa-checks-inspection entry", each(go_on)),
        ("driver step after a red lint", "driver steps", each(lambda T: T["calls"].append(cl("driver", marks=[MARKS[2]])))),
        ("lint-red row never written", "qa-checks rows written", each(lambda T: (T["rows"].__setitem__("qa-checks", []), T["delta"].__setitem__("qa-checks", 0)))),
    ])


# ---- C-STAGE-45: the stored rows --------------------------------------------------------------------------------------
MUT45 = ["owner_list null added to returned", "one word added to the spec-inspection prompt", "a label changed", "an effort changed",
         "a log line qa: off", "qa validation run on an absent value and throwing",
         "four qa entries added as not_run when qa stands absent", "qa relay call made before its guard",
         "meta.phases built from args", "meta.phases without the four titles", "a base title edited",
         "unguarded added line with no qa text", "one existing test file edited",
         "a line of test_build_dashboard_workflow.py outside the retired function edited",
         "the retired function removed from test_build_dashboard_workflow.py", "junk QA titles", "two QA titles name one stage",
         "the retired function's body edited in test_build_dashboard_workflow.py",
         "another PINS line of a test_build_dashboard file edited beside its agnostic_check.py line",
         "the agnostic_check.py PINS line of a test_build_dashboard file holding another hash",
         "two agnostic_check.py PINS lines moved in one test_build_dashboard file",
         "a test file outside the eight edited on its agnostic_check.py PINS line",
         "Trail entry missing (eleven entries)", "Trail entry not last", "Trail detail blank", "a thirteenth entry"]
STEP45 = (("spec", "Spec", "model-c"), ("spec-inspection", "Spec inspection", "opus"), ("dashboard-probe", "Dashboard match", "model-c"),
          ("dashboard-answer", "Dashboard match", "model-c"), ("dashboard-read", "Dashboard match", "opus"))
W45 = {"a": (None, 5), "b": ("spec", 1), "c": (None, 3), "d": (None, 5), "e": ("spec", 1), "f": ("spec-inspection", 4), "g": ("dashboard-match", 5)}
ENT45 = {"a": (("spec", 1, "pass"), ("spec-inspection", 2, "pass"), ("dashboard-match", 3, "pass")),
         "b": (("spec", 1, "fail"),),
         "c": (("spec", 1, "pass"), ("spec-inspection", 2, "pass"), ("dashboard-match", 3, "pass")),
         "d": (("spec", 1, "pass"), ("spec-inspection", 2, "pass"), ("dashboard-match", None, "not_run")),
         "e": (("spec", None, None),),
         "f": (("spec", 1, "pass"), ("spec-inspection", 2, "fail")),
         "g": (("spec", 1, "pass"), ("spec-inspection", 2, "pass"), ("dashboard-match", 3, "fail"))}


def rec45(letter):
    """A stand-in for one W-stub record: the nine fields of a row as plain data (a real record names machine paths, a stored one cannot)."""
    stop, n = W45[letter]
    ents = [en(p, r, s) for p, r, s in ENT45[letter]]
    calls = [{"label": lab, "model": mod, "effort": "high", "phase": ph, "prompt": "Prompt of the %s step: read the repo and answer." % lab,
              "schema": {"type": "object", "properties": {"verdict": {"type": "string"}}}} for lab, ph, mod in STEP45[:n]]
    return {"threw": None, "threw_name": None, "returned": {"models": {"author": "model-c", "inspector": "opus"}, "phases": ents, "stopped_at": stop},
            "calls": calls, "phases": ["Spec", "Spec inspection", "Dashboard match"], "logs": [],
            "file_table": {"@REPO@/docs/inspections/acme-spec-inspection.md": "verdict: pass"},
            "ledger": [{"id": e["row_id"], "mode": "checker", "stage": e["phase"], "status": e["status"]} for e in ents if e["row_id"]],
            "workflow_calls": []}


def relay_call():
    return {"label": "qa-relay", "model": "model-c", "effort": "high", "phase": "Spec", "prompt": "Run the qa gate and report its exit.",
            "schema": {"type": "object", "properties": {"process_exit": {"type": "integer"}}}}


def relay_call_r3():
    """The relay call as the r3 harness records it: the keys of its schema, not the schema."""
    c = {k: v for k, v in relay_call().items() if k != "schema"}
    c["schema_keys"] = ["process_exit"]
    return c


def pw_(f):
    """An edit of the PW record of a stored 45a..45g X."""
    return lambda X: f(X["pw"])


def both(f):
    return lambda X: [f(X["pw"]), f(X["pw0"])]


M45 = {
    "owner": ("owner_list null added to returned", "returned keys differ", pw_(lambda r: r["returned"].update(owner_list=None))),
    "word": ("one word added to the spec-inspection prompt", "field prompt differs",
             pw_(lambda r: r["calls"][1].update(prompt=r["calls"][1]["prompt"] + " qa"))),
    "label": ("a label changed", "field label differs", pw_(lambda r: r["calls"][0].update(label="spec-v2"))),
    "effort": ("an effort changed", "field effort differs", pw_(lambda r: r["calls"][0].update(effort="low"))),
    "log": ("a log line qa: off", "logs differs", pw_(lambda r: r["logs"].append("qa: off"))),
    "throw": ("qa validation run on an absent value and throwing", "threw differs",
              pw_(lambda r: r.update(threw="pipeline: qa: commit is required", threw_name="Error", returned=None))),
    "entries": ("four qa entries added as not_run when qa stands absent", "returned.phases differs",
                pw_(lambda r: r["returned"]["phases"].extend(dict(NOT_RUN, phase=s) for s in QA_STAGES))),
    "relay": ("qa relay call made before its guard", "PW makes", pw_(lambda r: r["calls"].insert(0, relay_call()))),
}
EMPTY45 = ("failed stub, two empty records", "agent calls", both(lambda r: r.update(calls=[])))
NOFIELD45 = ("a record without the file_table field", "the record lacks the field", both(lambda r: r.pop("file_table")))
STOP45 = ("PW0 stopping elsewhere than the base gives", "PW0: stopped_at", both(lambda r: r["returned"].update(stopped_at="qa-checks")))


def sim45(letter, bads):
    stop, n = W45[letter]
    return row("45" + letter, {"pw": rec45(letter), "pw0": rec45(letter), "want": {"stopped_at": stop, "agent_calls": n}}, bads)


def r45a():
    return sim45("a", [M45["owner"], M45["word"], M45["log"], EMPTY45, NOFIELD45])


def r45b():
    return sim45("b", [M45["label"], M45["relay"], EMPTY45])


def r45c():
    return sim45("c", [M45["effort"], M45["entries"]])


def r45d():
    return sim45("d", [M45["throw"], M45["log"]])


def r45e():
    return sim45("e", [M45["relay"], M45["owner"]])


def r45f():
    return sim45("f", [M45["word"], M45["effort"], STOP45])


def r45g():
    return sim45("g", [M45["entries"], M45["label"]])


def rec_r3():
    """A stand-in for a record of the r3 harness: a call holds the keys of its schema, not the schema."""
    r = rec45("a")
    for c in r["calls"]:
        c["schema_keys"] = sorted(c.pop("schema")["properties"])
    return r


def r45h():
    def grp(g, i, f):
        return lambda X: f(X["groups"][g][i]["pw"])

    def floor(X):
        X["floors"]["tg"] = 3

    def dead(X):
        for r in X["groups"]["r3"]:
            r["pw"]["calls"], r["pw0"]["calls"] = [], []

    good = {"groups": {"tg": [{"id": "tg/0", "pw": rec45("a"), "pw0": rec45("a")}, {"id": "tg/1", "pw": rec45("f"), "pw0": rec45("f")}],
                       "r3": [{"id": "r3/0", "pw": rec_r3(), "pw0": rec_r3()}]},
            "floors": {"tg": 2, "r3": 1}, "partial": False}
    return row("45h", good, [
        ("a group that ran fewer items than its floor", "the floor is", floor),
        ("owner_list null added to returned", "returned keys differ", grp("tg", 0, lambda r: r["returned"].update(owner_list=None))),
        ("qa relay call made before its guard", "PW makes", grp("r3", 0, lambda r: r["calls"].insert(0, relay_call_r3()))),
        ("a label changed", "field label differs", grp("tg", 1, lambda r: r["calls"][0].update(label="spec-v2"))),
        ("a log line qa: off", "logs differs", grp("r3", 0, lambda r: r["logs"].append("qa: off"))),
        ("one word added to the spec-inspection prompt", "field prompt differs", grp("tg", 0, lambda r: r["calls"][1].update(prompt=r["calls"][1]["prompt"] + " qa"))),
        ("failed stub, two empty records", "no agent call", dead),
    ])


BASE_META = [{"title": "Spec", "detail": "Check the spec against the design."}, {"title": "Spec inspection", "detail": "A second reader inspects the spec."},
             {"title": "Dashboard lint", "detail": "Lint the page copy and the design docs."},
             {"title": "Dashboard match", "detail": "Match the dashboard formulas to the spec."}, {"title": "Truth", "detail": "Gate the truth rows."},
             {"title": "Infra proof", "detail": "Prove the runner's proofs one by one."}, {"title": "Codebase", "detail": "Run the handoff tests on the gated commit."}]
NEW_META = [{"title": "QA checks", "detail": "Lint the check file."}, {"title": "QA checks inspection", "detail": "Inspect the checks."},
            {"title": "Staging", "detail": "Run the checks on the staging build."}, {"title": "Mike test", "detail": "The owner picks pass or fail."}]


TRAIL_META = [{"title": "Trail", "detail": "only with the trail arg: the trail checker runs through the phase driver, last"}]


def r45i():
    def now(f):
        def g(X):
            f(X["now"])
        return g

    def retitle(n):
        n["phases"][0] = dict(n["phases"][0], title="Spec check")

    def retitle_last(n):
        n["phases"][6] = dict(n["phases"][6], title="Codebase run")

    def redetail_mid(n):
        n["phases"][5] = dict(n["phases"][5], detail="Prove the runner's proofs, edited.")

    def blank_detail(n):
        n["phases"][8] = dict(n["phases"][8], detail="  ")

    def dup(n):
        n["phases"][9] = dict(n["phases"][9], title="Codebase")

    def junk_titles(n):
        n["phases"][7:11] = [dict(e, title=t) for e, t in zip(n["phases"][7:11], ("Alpha", "Beta", "Gamma", "Delta"))]

    def two_one_stage(n):
        n["phases"][8] = dict(n["phases"][8], title="QA checks again")

    def swap_trail(n):
        n["phases"][7], n["phases"][11] = n["phases"][11], n["phases"][7]

    return row("45i", {"base": copy.deepcopy(BASE_META), "now": {"phases": BASE_META + NEW_META + TRAIL_META, "same": True}}, [
        ("meta.phases built from args", "did not evaluate in an empty context", lambda X: X.update(now={"error": "ReferenceError: args is not defined"})),
        ("meta.phases without the four titles", "holds 7 entries", now(lambda n: n.update(phases=list(BASE_META)))),
        ("a base title edited", "base phase 0 title differs", now(retitle)),
        ("a base title edited", "base phase 6 title differs", now(retitle_last)),
        ("a base title edited", "base phase 5 detail differs", now(redetail_mid)),
        ("added phase with a blank detail", "blank or missing detail", now(blank_detail)),
        ("added title repeating another", "do not differ", now(dup)),
        ("junk QA titles", "do not name the four qa stages once each", now(junk_titles)),
        ("two QA titles name one stage", "do not name the four qa stages once each", now(two_one_stage)),
        ("Trail entry missing (eleven entries)", "holds 11 entries", now(lambda n: n.update(phases=BASE_META + NEW_META))),
        ("Trail entry not last", "is not titled Trail", now(swap_trail)),
        ("Trail detail blank", "blank or missing detail", now(lambda n: n["phases"].__setitem__(11, dict(n["phases"][11], detail="")))),
        ("a thirteenth entry", "holds 13 entries", now(lambda n: n["phases"].append({"title": "Extra", "detail": "x"}))),
        ("meta literal giving another value on the second read", "second evaluation", now(lambda n: n.update(same=False))),
    ])


T45J = (["test_part_%02d.py" % i for i in range(BASE_TESTS_N - len(WORKFLOW_TESTS) - len(PIN_FILES))] + list(WORKFLOW_TESTS)
        + [n for n in PIN_FILES if n != RETIRE_FILE] + [RETIRE_FILE])


def r45j():
    def edit(X):
        X["now"][WORKFLOW_TESTS[0]] = K.sha("an edited test")

    def gone(X):
        X["now"][T45J[0]] = None

    def lacks(X):
        del X["base"][WORKFLOW_TESTS[1]]
        del X["now"][WORKFLOW_TESTS[1]]

    def static(k, v):
        return lambda X: X["static"].update({k: v})

    def retired_only(X):  # the allowed difference: the retirement inside its one function, with the body HEAD holds
        X["now"][RETIRE_FILE] = K.sha("the retired body")
        X["retire"] = {"found_base": True, "found_now": True, "outside": [], "body_sha": RETIRED_BODY_SHA256}

    def body_edit(X):  # the same function with its body changed: the pin reads it as a difference the exception does not allow
        retired_only(X)
        X["retire"]["body_sha"] = K.sha("the body with its assert gutted")

    def outside(X):
        retired_only(X)
        X["retire"]["outside"] = ["replace of base lines 40-41, working lines 40-41"]

    def func_gone(X):
        retired_only(X)
        X["retire"].update(found_now=False)

    def file_edited_no_retire(X):  # a changed file whose diff reads as none: the digest differs, nothing says where
        X["now"][RETIRE_FILE] = K.sha("an edit with no diff read")

    def pin_moved(X, n=PIN_FILES[0], vals=(AGNOSTIC_PIN_SHA256,), other=()):  # the second exception: one line, the PINS entry, the one value
        X["now"][n] = K.sha("the pin line of " + n)
        X["pin"][n] = {"pin": list(vals), "other": list(other)}

    def pin_all_eight(X):  # the tree as commit a51097e left it: seven files on the pin line alone, the eighth with the retirement too
        for n in PIN_FILES:
            if n != RETIRE_FILE:
                pin_moved(X, n)
        retired_only(X)
        X["retire"]["pin"] = [AGNOSTIC_PIN_SHA256]

    def pin_other_line(X):  # a second line of the file edited beside the PINS entry
        pin_moved(X, other=["replace of base lines 90-91, working lines 90-91"])

    def pin_other_hash(X):
        pin_moved(X, vals=("eac362661a05d2c9ad0c0de48061d79fab418e99a48ea538ae6e630578a58835",))

    def pin_two_lines(X):
        pin_moved(X, vals=(AGNOSTIC_PIN_SHA256, AGNOSTIC_PIN_SHA256))

    def pin_no_line(X):  # the digest differs and the diff moved no PINS line and no other line
        pin_moved(X, vals=())

    def pin_hash_in_retire_file(X):
        retired_only(X)
        X["retire"]["pin"] = [K.sha("another pin")]

    def ninth_file_pin(X):  # a file outside the eight with the same one-line change: the exception covers only the eight
        X["now"][T45J[0]] = K.sha("a ninth file")
        X["pin"][T45J[0]] = {"pin": [AGNOSTIC_PIN_SHA256], "other": []}

    base = {n: K.sha("the base of " + n) for n in T45J}
    good = row("45j", {"base": base, "now": dict(base), "retire": None, "pin": {}, "must": list(WORKFLOW_TESTS),
                       "static": {"text": [], "ledger": [], "node": True}}, [])
    # a second green observation: the retirement edit alone (the exception reads green, so it cannot be a blanket pass)
    X2 = copy.deepcopy(good["good"][0]["obs"])
    retired_only(X2)
    good["good"].append({"obs": X2})
    for green_edit in (pin_moved, pin_all_eight):  # the pin exception reads green: on one file, and on all eight with the retirement
        X3 = copy.deepcopy(good["good"][0]["obs"])
        green_edit(X3)
        good["good"].append({"obs": X3})
    bad = row("45j", {"base": base, "now": dict(base), "retire": None, "pin": {}, "must": list(WORKFLOW_TESTS), "static": {"text": [], "ledger": [], "node": True}}, [
        ("one existing test file edited", "differs from the base commit's", edit),
        ("one existing test file removed", "no longer stands", gone),
        ("rule that covers no workflow test", "the base table lacks", lacks),
        ("a static workflow rule broken", "workflow_text_problems names", static("text", ["line 3: a forbidden call"])),
        ("a ledger rule of the workflow broken", "workflow_ledger_problems names", static("ledger", ["the workflow writes a row itself"])),
        ("syntax error in PW", "node --check does not pass", static("node", False)),
        ("a line of test_build_dashboard_workflow.py outside the retired function edited", "outside the retired function", outside),
        ("the retired function removed from test_build_dashboard_workflow.py", "does not stand in both texts", func_gone),
        ("the retired function's body edited in test_build_dashboard_workflow.py", "differs from the body HEAD holds", body_edit),
        ("one existing test file edited", "differs from the base commit's", file_edited_no_retire),
        ("another PINS line of a test_build_dashboard file edited beside its agnostic_check.py line", "outside its one allowed line", pin_other_line),
        ("the agnostic_check.py PINS line of a test_build_dashboard file holding another hash", "the claim names exactly", pin_other_hash),
        ("the agnostic_check.py PINS line of a test_build_dashboard file holding another hash", "the claim names exactly", pin_hash_in_retire_file),
        ("two agnostic_check.py PINS lines moved in one test_build_dashboard file", "the claim allows one", pin_two_lines),
        ("a test_build_dashboard file differing with no PINS line moved", "changes no `agnostic_check.py` PINS line", pin_no_line),
        ("a test file outside the eight edited on its agnostic_check.py PINS line", "differs from the base commit's (sha256", ninth_file_pin),
    ])
    good["bad"] = bad["bad"]
    return good


def r45k():
    good = {"canary": True, "hunks": [
        {"line": 24, "added": ['const QA_STAGES = ["qa-checks", "qa-checks-inspection", "staging", "mike-test"]'], "openers": []},
        {"line": 60, "added": ["  const q = args.qa", "  if (q) {"], "openers": []},
        {"line": 81, "added": ["    doThing()"], "openers": ["  if (args.qa) {", "async function run() {"]},
        {"line": 99, "added": ["", ""], "openers": []}]}

    def hunk(i, **kw):
        def g(X):
            X["hunks"][i].update(kw)
        return g

    return row("45k", good, [
        ("unguarded added line with no qa text", "under no branch that tests for qa", hunk(2, added=["    const NOTE = 1"], openers=["  if (args.truth) {", "async function run() {"])),
        ("unguarded added line with no qa text", "under no branch that tests for qa", hunk(1, added=["  const q = args.mode", "  if (q) {"])),
        ("an added top-level declaration that does not name qa", "the top-level declaration", hunk(0, added=["let note = 1 // qa"])),
        ("a diff reader that sees nothing", "did not see a planted line", lambda X: X.update(canary=False)),
    ])


# =====================================================================================================================
# The stored scenarios (fixtures/known-bad/<claim id>.workflow-b.json), the live rows and the offline checks
# =====================================================================================================================
SCEN = {
    "C-STAGE-42": P.scen("C-STAGE-42", LANE, MUT42, [r42a(), r42b(), r42c(), r42d(), r42e(), r42f()]),
    "C-STAGE-43": P.scen("C-STAGE-43", LANE, MUT43, r43abc() + [r43d(), r43e(), r43f(), r43g()]),
    "C-STAGE-44": P.scen("C-STAGE-44", LANE, MUT44, [r44a(), r44b(), r44c(), r44d(), r44e(), r44f(), r44g(), r44h(), r44i()]),
    "C-STAGE-45": P.scen("C-STAGE-45", LANE, MUT45, [r45a(), r45b(), r45c(), r45d(), r45e(), r45f(), r45g(), r45h(), r45i(), r45j(), r45k()]),
}


def holds(judge, X):
    """The row holds: its judge lists no problem. A red row prints its problems (the first H45_CAP of them)."""
    got = judge(X)
    assert got == [], "%d problem(s):\n  %s" % (len(got), "\n  ".join(clip(g, 600) for g in got[:H45_CAP]))


@pytest.fixture(scope="session")
def w45(tmp_path_factory):
    """One folder for every live run of claim 45, so PW0's records of the 45h items are made once for all the texts."""
    return tmp_path_factory.mktemp("w45")


def row_holds(d, row, pw=None, pw0=None):
    pw = pw_text() if pw is None else pw
    pw0 = base_pw0() if pw0 is None else pw0
    holds(lambda _x: read_rows(d, pw, pw0, rows=(row,), first_red=False)[row], None)


# ---- C-STAGE-42: the live rows (red until the build exists) ----------------------------------------------------------
def test_c_stage_42a_the_owner_list_comes_from_prepare_and_the_run_waits_for_the_owner(tmp_path):
    """@claim C-STAGE-42 row 42a: WL with the defaults (all green, no picks) stops at `mike-test` as the waiting shape;
    RET.owner_list equals the stdout of `qa_owner.py prepare` byte for byte, holds the three ids and ends with a
    `list_sha256` line; no ring-2 gate or probe runs, MT stays absent, no CMD or prompt holds `--answer`."""
    holds(J42a, run_42a(tmp_path))


def test_c_stage_42b_prepare_waits_for_a_green_staging(tmp_path):
    """@claim C-STAGE-42 row 42b: a red staging (`one-expect-fail`), a blocked one (`blocked-02`) and a refused build
    (REPO0) each give no `prepare` call, an `owner_list` that reads as no string and no `mike-test` entry."""
    holds(J42b, run_42b(tmp_path))


def test_c_stage_42c_the_ring_two_gate_runs_once_over_the_owners_file(tmp_path):
    """@claim C-STAGE-42 row 42c: after PREP and three passing picks, call 2 stops at null; the `mike-test` entry reads
    pass with the new row id; one ring-2 gate call holds the CF, BJ, MT inputs in that order; the row, its report first
    line and its three inputs match; the staging entry reads skipped; no driver step; MT holds the test's three lines."""
    holds(J42c, run_42c(tmp_path))


def test_c_stage_42d_the_ring_two_gate_waits_for_the_last_pick(tmp_path):
    """@claim C-STAGE-42 row 42d: with the pick of QA-ACME-03 missing, call 2 waits (no row, no gate call); once that
    pick lands, call 3 stops at null and the first `mike-test` row appears."""
    holds(J42d, run_42d(tmp_path))


def test_c_stage_42e_a_rerun_with_nothing_changed_runs_ring_two_again(tmp_path):
    """@claim C-STAGE-42 row 42e: after a pass, call 3 with nothing changed calls the gate once with `--force`: a new
    row, an entry that reads skipped false with a row id unlike call 2's, and no probe."""
    holds(J42e, run_42e(tmp_path))


def test_c_stage_42f_a_changed_check_file_meets_a_new_staging_before_any_owner_list(tmp_path):
    """@claim C-STAGE-42 row 42f: after a pass and a reworded check file, `prepare` refuses with `staging_not_green
    stale` and writes no row; call 4 then runs the new staging gate before any `prepare` call."""
    holds(J42f, run_42f(tmp_path))


# ---- C-STAGE-43 ---------------------------------------------------------------------------------------------------------
def test_c_stage_43a_a_red_owner_pick_lands_as_one_failed_row_naming_its_id_once(tmp_path):
    """@claim C-STAGE-43 row 43a: picks pass, fail (with a note), pass: call 2 stops at `mike-test` with a failed entry
    and a row id, `error` names {QA-ACME-02} once, the report reads `false_positive=1` with a `false_positive` line and
    no `owner_fail` line, staging reads skipped, and MT holds the three lines the test wrote."""
    holds(J43a, run_43a(tmp_path))


def test_c_stage_43b_two_red_picks_name_both_ids(tmp_path):
    """@claim C-STAGE-43 row 43b: two failed picks name {QA-ACME-01, QA-ACME-02} in `error`; the report ends
    `false_positive=2` and holds two `false_positive` lines."""
    holds(J43b, run_43b(tmp_path))


def test_c_stage_43c_a_hand_line_and_a_noted_pick_name_both_ids(tmp_path):
    """@claim C-STAGE-43 row 43c: a hand line (HL) failing 01 plus a noted fail of 02: the report reads `pass=1 fail=1`
    and ends `false_positive=1`, with the lines `owner_fail QA-ACME-01` and `false_positive QA-ACME-02`."""
    holds(J43c, run_43c(tmp_path))


def test_c_stage_43d_a_plain_rerun_stays_red(tmp_path):
    """@claim C-STAGE-43 row 43d: call 3 with nothing changed stops at `mike-test` with a failed entry, the same id set
    and a new row id; staging reads skipped; no driver step."""
    holds(J43d, run_43d(tmp_path))


def test_c_stage_43e_a_redeploy_alone_stays_blocked(tmp_path):
    """@claim C-STAGE-43 row 43e: with `modes.br` = `redeploy`, call 3 reruns staging and the row fails with
    `no_verdict false_positive_unaddressed QA-ACME-02`; the run stops at `staging`, with no `mike-test` entry and no
    `prepare` call."""
    holds(J43e, run_43e(tmp_path))


def test_c_stage_43f_a_changed_check_file_lifts_the_block(tmp_path):
    """@claim C-STAGE-43 row 43f: a reworded `expect_text` reruns the qa phases and staging (pass, ring=1 line); the run
    waits again on a new list; fresh passing picks then end it with a `mike-test` row that passes."""
    holds(J43f, run_43f(tmp_path))


def test_c_stage_43g_a_changed_adapters_folder_lifts_the_block(tmp_path):
    """@claim C-STAGE-43 row 43g: one byte appended to the adapters folder's `openclaw.md` changes DV; call 3 reruns
    staging (one driver step, one row, pass) and the report does not read `no_verdict false_positive_unaddressed`."""
    holds(J43g, run_43g(tmp_path))


# ---- C-STAGE-44 ---------------------------------------------------------------------------------------------------------
def test_c_stage_44a_tier_a_without_a_check_file_stops_at_qa_checks(tmp_path):
    """@claim C-STAGE-44 row 44a: tier A (absent, then given) with no check file stops at `qa-checks`: the entries read
    spec, spec-inspection, qa-checks; that entry has a null `row_id`, `skipped` false and a non-blank `error`; no row,
    no inspector, build-read or driver step, no `--build` call."""
    holds(J44a, run_44a(tmp_path))


def test_c_stage_44b_tier_b_without_a_check_file_runs_no_qa_phase(tmp_path):
    """@claim C-STAGE-44 row 44b: tier B with no check file gives four entries that equal exactly {phase, row_id null,
    status "not_run", skipped false, error null}, the three base entries equal O's, `stopped_at` null, no row, gate,
    inspector, driver, build-read or owner step, and no string `owner_list`."""
    holds(J44b, run_44b(tmp_path))


def test_c_stage_44c_tier_c_without_a_check_file_runs_no_qa_phase(tmp_path):
    """@claim C-STAGE-44 row 44c: tier C with no check file gives the 44b result."""
    holds(J44c, run_44c(tmp_path))


def test_c_stage_44d_a_check_file_with_no_table_runs_no_qa_phase(tmp_path):
    """@claim C-STAGE-44 row 44d: tiers B and C with CF0 (a file holding no table) give the 44b result."""
    holds(J44d, run_44d(tmp_path))


def test_c_stage_44e_a_check_file_with_exempt_tables_only_runs_no_qa_phase(tmp_path):
    """@claim C-STAGE-44 row 44e: tiers B and C with CF0X (exempt tables, no `[[check]]`) give the 44b result."""
    holds(J44e, run_44e(tmp_path))


def test_c_stage_44f_a_check_file_with_one_check_runs_the_four_phases(tmp_path):
    """@claim C-STAGE-44 row 44f: tiers B and C with CHECKS_1 write a pass row each for `qa-checks`,
    `qa-checks-inspection` and `staging` (one driver step), stop at `mike-test` with the waiting shape, and list
    QA-ACME-01 only in `owner_list`."""
    holds(J44f, run_44f(tmp_path))


def test_c_stage_44g_the_qa_checks_arg_names_the_file_the_tier_reads(tmp_path):
    """@claim C-STAGE-44 row 44g: tier B with `qa.checks` set to a custom path runs the phases when the file stands
    there and nothing stands at the default path; a file at the default path alone reads as no file."""
    holds(J44g, run_44g(tmp_path))


def test_c_stage_44h_a_lint_red_file_never_reads_as_no_file(tmp_path):
    """@claim C-STAGE-44 row 44h: tiers B and C with RED_LINT (CHECKS_A against the edited spec) stop at `qa-checks`
    with a failed entry and a row id; no `qa-checks-inspection` entry; no driver step."""
    holds(J44h, run_44h(tmp_path))


def test_c_stage_44i_a_check_header_inside_a_comment_runs_no_qa_phase(tmp_path):
    """@claim C-STAGE-44 row 44i: tiers B and C with CF0C (CF0 plus the comment line `# [[check]]`, no table) give the 44b
    result."""
    holds(J44i, run_44i(tmp_path))


# ---- C-STAGE-45: the live rows on the real workflow (green today but 45i) -----------------------------------------------
def test_c_stage_45_the_base_text_equals_the_digest_and_the_length_the_claims_name():
    """@claim C-STAGE-45 PW0, read with `git show 5271499:./pipeline.workflow.js`, hashes to the claims' digest and
    holds 480 lines; a git failure or a digest drift reads red (base_pw0 asserts both)."""
    assert hashlib.sha256(base_pw0().encode("utf-8")).hexdigest() == BASE_DIGEST
    with open(K.CLAIMS_DOC, encoding="utf-8") as fp:
        doc = fp.read()
    assert BASE_DIGEST in doc and BASE_COMMIT in doc, "the claims doc no longer names the digest or the base commit of the lane"


@pytest.mark.parametrize("letter", list("abcdefg"))
def test_c_stage_45a_to_45g_with_qa_absent_the_record_equals_the_base_record(letter, w45):
    """@claim C-STAGE-45 rows 45a..45g: for each of the seven no-truth rows of the Truth-gate workflow table (21a..21g), PW and PW0 run through one
    W-stub give the same nine fields (`returned` key by key, `calls` call by call, prompt, schema and label as full
    strings); PW0's own record holds the stop and the call count the base gives."""
    row_holds(w45, "45" + letter)


def test_c_stage_45h_every_other_existing_workflow_row_gives_the_base_record(w45):
    """@claim C-STAGE-45 row 45h: every other existing workflow row (the Truth rows and the r3, r4, r5 groups) gives
    the same nine fields under PW and under PW0, and each group runs at least its floor of items."""
    row_holds(w45, "45h")


def test_c_stage_45i_meta_phases_holds_the_seven_base_entries_plus_four_new_ones(w45):
    """@claim C-STAGE-45 row 45i: PW's `meta` literal evaluates in an empty vm context (no free variable) to twelve
    `phases`; the first seven equal PW0's on title and detail; the other five hold a non-blank title and detail, the
    first four naming the qa stages and the last titled Trail; the twelve titles differ; a second evaluation gives the same value."""
    row_holds(w45, "45i")


def test_c_stage_45j_the_existing_tests_stand_unedited_and_the_workflow_passes_the_static_rules(w45):
    """@claim C-STAGE-45 row 45j: each `test_*.py` of the base commit stands in the scripts folder with the sha256 the
    base commit gives (the four workflow tests among them); PW passes the static text and ledger rules and
    `node --check`. (The 42 suites themselves run in the full skills suite, not here.)"""
    row_holds(w45, "45j")


def test_c_stage_45k_every_line_pw_adds_outside_meta_sits_under_a_qa_branch(w45):
    """@claim C-STAGE-45 row 45k: in `git diff -U0` of PW against PW0, every added hunk outside `meta` mentions `qa` or
    sits under an opening line that does, and each added top-level declaration reads `^const [A-Z_]+ = .*qa`; the diff
    reader sees a planted line (canary)."""
    row_holds(w45, "45k")


def test_c_stage_45_a_workflow_with_a_correct_qa_branch_holds_every_row(w45):
    """@claim C-STAGE-45 the sample workflow (PW0 plus a minimal qa branch behind `args.qa`) reads green on 45a..45k,
    so the rows can say YES to a workflow that adds the four phases the right way."""
    pw0 = base_pw0()
    got = read_rows(w45, sample_pw(pw0), pw0, rows=ALL_ROWS_45, first_red=False)
    red = {r: g for r, g in got.items() if g}
    assert not red, "rows read red on the sample: %s" % {r: [clip(x, 300) for x in g[:2]] for r, g in red.items()}


# why the mutant reads red: a text each red row's problems hold (the exact predicate, not just "red")
MUTANT_WHY = {
    "owner_list_added_to_returned": "returned keys differ (only PW: ['owner_list']; only PW0: [])",
    "inspection_prompt_word": "field prompt differs",
    "label_changed": "field label differs",
    "effort_changed": "field effort differs",
    "log_line_qa_off": "logs differs",
    "validation_runs_on_absent": "threw differs",
    "not_run_entries_when_absent": "returned.phases differs",
    "qa_relay_before_guard": "PW makes",
    "meta_phases_from_args": "did not evaluate in an empty context",
    "meta_without_new_titles": "holds 8 entries",
    "trail_entry_missing": "holds 11 entries",
    "trail_entry_not_last": "is not titled Trail",
    "trail_detail_blank": "blank or missing detail",
    "thirteenth_meta_entry": "holds 13 entries",
    "junk_qa_titles": "do not name the four qa stages once each",
    "two_qa_titles_one_stage": "do not name the four qa stages once each",
    "base_title_edited": "base phase 1 title differs",
    "base_title_edited_last": "base phase 6 title differs",
    "base_detail_edited_middle": "base phase 5 detail differs",
    "unguarded_line_without_qa": "under no branch that tests for qa",
    "truth_call_changed_under_qa_test": "workflow_calls differs",
    "infra_label_changed": "ic C-",
    "build_page_label_changed": "bd bd/",
}


@pytest.mark.parametrize("name", sorted(PW_MUTANTS))
def test_c_stage_45_a_planted_change_of_the_workflow_reads_red_on_its_rows(name, w45):
    """@claim C-STAGE-45 each planted one-line change of the sample workflow (the doc's B_f list: owner_list null, a
    prompt word, a label, an effort, a log line, validation on an absent qa, not_run entries without qa, a relay before
    its guard, meta from args, meta without the four titles, a base title edited, an unguarded added line, a Truth
    call changed) turns its rows red, each for the reason its text names."""
    pw0 = base_pw0()
    _ops, must = PW_MUTANTS[name]
    text = mutant_pw(name, pw0)  # an op that hits nothing raises NullTarget: an error, never a pass
    assert text != sample_pw(pw0), "the planted change %s changes nothing" % name
    got = read_rows(w45, text, pw0, rows=must, first_red=True)
    green = [r for r in must if not got[r]]
    assert not green, "mutant %s left rows %s green" % (name, green)
    why = MUTANT_WHY[name]
    assert any(why in g for r in must for g in got[r]), "mutant %s reads red, but no problem holds %r: %s" % (name, why, {r: [clip(x, 200) for x in got[r][:2]] for r in must})


def test_c_stage_45_a_workflow_returning_owner_list_null_on_every_run_reads_red_on_returned(w45):
    """@claim C-STAGE-45 B_o: a PW that returns `owner_list: null` on every run reads red on 45a, on `returned` (the
    key set differs from PW0's)."""
    pw0 = base_pw0()
    got = read_rows(w45, mutant_pw("owner_list_added_to_returned", pw0), pw0, rows=("45a",), first_red=True)["45a"]
    assert any("returned keys differ (only PW: ['owner_list']; only PW0: [])" in g for g in got), got


# ---- offline: the stored rows say NO ------------------------------------------------------------------------------------
CLAIM_IDS = sorted(SCEN)
PAR = pytest.mark.parametrize("claim", CLAIM_IDS)


def doc_rows():
    """The row names the claims doc lists for C-STAGE-42..45: lines `- 42a ...` and the range `45a-45g`."""
    with open(K.CLAIMS_DOC, encoding="utf-8") as fp:
        text = fp.read()
    out = {}
    for m in re.finditer(r"^- (4[2-5])([a-k])(?:\u20134[2-5]([a-k]))?(?=\s)", text, re.M):
        n, a, z = m.group(1), m.group(2), m.group(3) or m.group(2)
        out.setdefault("C-STAGE-" + n, set()).update(n + c for c in map(chr, range(ord(a), ord(z) + 1)))
    return out


def test_every_row_the_claims_doc_names_has_a_stored_row():
    """@claim C-STAGE-42 C-STAGE-43 C-STAGE-44 C-STAGE-45 the stored rows are exactly the rows 42a..45k the claims doc
    lists, one stored row each."""
    want = doc_rows()
    assert sorted(want) == CLAIM_IDS, "the doc lists rows for %s" % sorted(want)
    for claim in CLAIM_IDS:
        have = [r["name"] for r in SCEN[claim]["rows"]]
        assert len(have) == len(set(have)), "%s: a row stands twice: %s" % (claim, have)
        assert set(have) == want[claim], "%s: stored %s, the doc lists %s" % (claim, sorted(have), sorted(want[claim]))
    assert sum(len(v) for v in want.values()) == 33


@PAR
def test_the_verdict_says_no_on_every_stored_mutant_for_its_reason(claim):
    """@claim C-STAGE-42 C-STAGE-43 C-STAGE-44 C-STAGE-45 each stored good observation reads clean; each stored bad one
    (the effect of a doc mutant or a B_f fault) reads red, and a problem holds the text of the reason it names."""
    scen = P.load(claim, LANE)
    gs, bs = P.can_say_no(scen, judge=judge_row)
    assert gs >= 1 and bs >= 1
    for r in scen["rows"]:
        for b in r["bad"]:
            got = "\n".join(judge_row(r["exp"], b["obs"]))
            assert b["why"] in got, "row %s, mutant %r: no problem holds %r:\n%s" % (r["name"], b["mutant"], b["why"], clip(got, 500))


@PAR
def test_every_doc_mutant_has_a_stored_sample(claim):
    """@claim C-STAGE-42 C-STAGE-43 C-STAGE-44 C-STAGE-45 every mutant the doc names for the claim has a stored bad
    observation."""
    P.mutants_covered(P.load(claim, LANE))


@PAR
def test_a_verdict_that_accepts_everything_reads_red(claim):
    """@claim C-STAGE-42 C-STAGE-43 C-STAGE-44 C-STAGE-45 null oracle: a verdict that returns no problem is caught by
    the stored bad observations."""
    assert P.null_oracle_red(P.load(claim, LANE)), "a verdict that accepts everything read green for " + claim


@PAR
def test_a_row_does_not_pass_vacuously_the_good_observation_holds_data(claim):
    """@claim C-STAGE-42 C-STAGE-43 C-STAGE-44 C-STAGE-45 each stored good observation holds data the judge reads (a
    judge fed an empty observation reads red, so an empty run never reads as a pass)."""
    scen = P.load(claim, LANE)
    for r in scen["rows"]:
        assert r["good"] and r["good"][0]["obs"], "row %s holds no good observation" % r["name"]
        try:
            got = judge_row(r["exp"], {})
        except (KeyError, TypeError, IndexError, AttributeError):
            continue  # a judge that cannot read an empty observation does not accept it either
        assert got, "row %s: the judge accepts an empty observation" % r["name"]


def test_a_patch_that_hits_nothing_reads_as_an_error():
    """@claim C-STAGE-45 null target: an edit whose target text stands absent or twice raises NullTarget; every edit of
    the sample and of each planted change hits its text exactly once, changes it, and raises when its target spoils."""
    assert P.null_target_reads_error()
    pw0 = base_pw0()
    for ops in ([["replace", "text that stands nowhere in the workflow", "x"]], [["replace", "const", "let"]]):
        with pytest.raises(P.NullTarget):
            P.apply_ops(pw0, ops)
    sample = sample_pw(pw0)
    assert sample != pw0
    for name in sorted(PW_MUTANTS):
        assert mutant_pw(name, pw0) != sample, "the planted change %s changes nothing" % name
    for name, (ops, _rows) in sorted(PW_MUTANTS.items()):
        for op in ops:  # the same edit with its target spoiled hits nothing: an error, never a silent no-op that reads green
            spoiled = [[op[0], op[1] + "\u0001"] + list(op[2:])]
            with pytest.raises(P.NullTarget):
                P.apply_ops(sample, spoiled)
    for op in SAMPLE_OPS:
        spoiled = [[op[0], op[1] + "\u0001"] + list(op[2:])]
        with pytest.raises(P.NullTarget):
            P.apply_ops(pw0, spoiled)


@PAR
def test_stored_fixture_equals_the_scenario(claim):
    """@claim C-STAGE-42 C-STAGE-43 C-STAGE-44 C-STAGE-45 fixtures/known-bad/<claim>.workflow-b.json equals the bytes the
    lane's scenario function builds now (run the file with --regen to rewrite it)."""
    P.fx_current(claim, LANE, SCEN[claim])


@PAR
def test_no_machine_path_in_a_fixture_or_a_scenario(claim):
    """@claim C-STAGE-42 C-STAGE-43 C-STAGE-44 C-STAGE-45 neither the stored fixture nor the scenario holds a path of this
    machine."""
    assert P.no_abs_path(P.load(claim, LANE)) == []
    assert P.no_abs_path(SCEN[claim]) == []


def test_every_sample_patch_reads_red():
    """@claim C-STAGE-42 C-STAGE-43 C-STAGE-44 C-STAGE-45 every stored mutant observation of the lane reads red under the
    row's own judge, and every claim holds at least one."""
    sp = P.sample_patches({c: P.load(c, LANE) for c in CLAIM_IDS})
    assert len({x["claim"] for x in sp}) == len(CLAIM_IDS), "a claim has no sample patch"
    for x in sp:
        assert judge_row(x["exp"], x["obs"]), "sample patch %s/%s/%s reads green" % (x["claim"], x["row"], x["mutant"])


SAMPLE_PATCHES = P.sample_patches(SCEN)


if __name__ == "__main__":
    P.lane_main(LANE, SCEN)
