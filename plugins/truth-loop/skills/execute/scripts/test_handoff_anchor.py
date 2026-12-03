"""execute.workflow.js anchors the handoff file itself: tests for C-HAN-01 ... C-HAN-11 of
docs/specs/handoff-anchor-claims.md (sections 0.1-0.8, the rows of section 1, section 6).

Evidence (0.7), each from a separate process, one fresh temp folder per case:
- the stub runtime: STUB_JS below (written here, so the execute skill works alone) runs the workflow's text, with
  `export` dropped before a declaration, in a fresh node vm context whose globals are the Workflow script API.
  agent() answers a relay (a prompt that starts `Mechanical task`) by running its command with /bin/sh, cwd = the
  repo, the row's env added (the heredoc block of 0.2, else today's `run exactly:` line); a builder call
  (`implement:` / `fix:`) by running the row's ops, then the stub summary or the row's answer; a lens (`verify:`) by
  its verdict (0.6). node gets 600 s, each command 300 s: a timeout reads red, never a retry (R13); node absent fails
  the test, never skips it (R1).
- the anchor program run directly: ANCHOR_PY, the one String.raw literal of execute.workflow.js (0.2), as
  `python3 -I -` with the program on stdin and five arguments, cwd outside the repo (C-HAN-07, -08, -11).

Repos (0.6): G2 / G1 = root R of handoff-fixtures 0.6 with H2 / H1 at docs/x-handoff.json, built by the helpers
imported from test_check_handoff_fixtures.py (never copied) and checked against the frozen digests on every case,
then `git init`, c1 (base) and c2 (start), in a folder asserted to sit outside any repo; N = G2 one folder down;
T = the committed handoff-fixtures handoff and the files it names, transplanted; L = the repo that holds this plugin,
read only: the slug's three copies must agree first, and porcelain status and HEAD must not move.

Oracles (R17): digests from the bytes this file wrote (or the live bytes it read), commit ids from its own
`git rev-parse` before the run, codes, keys, texts and lines from the claims doc, held in the descriptors
fixtures/known-bad/<claim id>.json (one per claim; ROWS lists each one's rows, R10). `returned` compares whole, row by
row; guard.answer only on the keys a row names, plus `L in where <=> answer[L] != A.sha256` on a handoff reason.

Red today by design (0.8): today's workflow has no ANCHOR_PY, no `anchor:start` call, no `anchor` or `fixtures`
key, no legacy_handoff check and a guard that trusts the relay's `ok`; SKILL.md names no anchor. The halves that
hold today (today's argument texts, the pinned digests of check_handoff.py and its locked tests, meta.name, the live
repo left as it was) share a test with a new-behaviour half.
"""
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys

import pytest

from test_check_handoff_fixtures import IDENT, build_r, dump_doc, h1_doc, h2_doc

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
REPO = os.path.dirname(os.path.dirname(PLUGIN))  # the top-level of the repo that holds plugins/truth-loop
WORKFLOW = os.path.join(HERE, "execute.workflow.js")
CHECK = os.path.join(HERE, "check_handoff.py")
SKILL = os.path.normpath(os.path.join(HERE, "..", "SKILL.md"))
DESCRIPTORS = os.path.join(PLUGIN, "fixtures", "known-bad")

H1_SHA256 = "679579da271ae4048573b10ac86df78ba6430abf79fc863a6ca658353e11f459"
H2_SHA256 = "118b992d3c6c37a4cea3f5f36d109d065a875dd55aa424dd3619eea108df8f8f"
CHECK_SHA256 = "b25d071fed81bbf29fb3f151201ebe65579f5672262d131d2548ff22e1ff74fe"  # today's check_handoff.py
H_REL = "docs/x-handoff.json"
T_REL = "plugins/truth-loop/docs/specs/handoff-fixtures-handoff.json"
SLUGS = ("claims-check", "claims-check-spec", "dashboard-match", "gate-phase", "handoff-fixtures", "pipeline-config",
         "spec-check")  # named, never globbed (0.6 L)
NINE = ("commit", "path", "worktree", "index", "head", "descends", "version", "check_exit", "check")
TEN = NINE + ("process_exit",)
LOCS = ("worktree", "index", "head")
HANDOFF_REASONS = ("handoff_missing", "handoff_changed")
STATUSES = ("implementer_failed", "failed_test_tamper", "blocked", "verified")
REFUSAL = "execute: handoff anchor refused: "
UNIT = {"key": "u1", "spec": "stub unit: touch only src/", "test_ids": ["tests/test_x.py::test_one"]}
NODE_TIMEOUT, CMD_TIMEOUT = 600, 300

ROWS = {  # each descriptor's rows, as section 1 names them (rows-listed guard, R10)
    "C-HAN-01": "01a 01b 01c 01d 01e 01f 01g 01h 01i".split(),
    "C-HAN-02": "02a 02b 02c 02d 02e 02f 02g 02h 02i 02j 02k 02k2 02l 02m 02n 02o 02p 02q 02r 02s 02x 02y 02z".split(),
    # 0.8-5: the 0.8 row "rewrite committed, working copies restored, skip-worktree set" (no row id in section 1)
    "C-HAN-03": "03a 03b 03c 03d 03e 03f 03g 03h 03i 03j 03k 03l 03m 03n 03o 03p 03q 03r 03s 03t 0.8-5".split(),
    "C-HAN-04": "04a 04b 04c 04d 04e 04f 04g 04h 04i 04j 04k 04l 04m 04n 04o 04p 04q 04r".split(),
    "C-HAN-05": "05a 05b 05c 05d 05e".split(),
    "C-HAN-06": "06a 06b 06c 06d 06e 06f 06g".split(),
    "C-HAN-07": ["07a", "07b"],  # (c) is a build-review item (its Scope line), not a test-time row
    "C-HAN-08": "08a 08b 08c 08d 08e 08f 08g 08h 08i 08j 08k".split(),
    "C-HAN-09": "09a 09b 09c 09d".split(),
    "C-HAN-10": "10a 10b 10c 10d".split(),
    "C-HAN-11": "11a 11b 11c 11d 11e 11f 11g 11h 11i 11j 11k".split(),
}
DAGGER = "03c 03d 03e 03f 03g 03h 03i 03j 03k 03l 03m".split()  # run on G2 and on G1 with legacy_handoff true
CASE_KEYS = {"name", "why", "base", "pre", "args", "env", "check", "ops", "answers", "patch", "block", "expect",
             "today"}
BASES = {"G2", "G1", "N", "T", "program", "program:G1", "files", "skill"} | {"L:" + s for s in SLUGS}
EXPORT_DECL = re.compile(r"^export\s+(?=(?:const|let|var|function|async|class)\b)", re.M)
TOKEN = re.compile(r"@(?:[A-Z0-9]+|SHA:[A-Za-z0-9]+|SHAUP:[A-Za-z0-9]+)@")

# the stash helper the ops call to rewrite a handoff the way a builder would (dump_doc layout)
EDIT_PY = r'''import hashlib, json, sys
cmd, path = sys.argv[1], sys.argv[2]
with open(path, "rb") as f:
    doc = json.loads(f.read())
if cmd == "to-v1":
    del doc["fixtures"]
    doc["version"] = 1
elif cmd == "retest":
    with open(sys.argv[3], "rb") as f:
        doc["test_files"][0]["sha256"] = hashlib.sha256(f.read()).hexdigest()
elif cmd == "drop-id":
    doc["test_ids"] = doc["test_ids"][:-1]
elif cmd == "append-command":
    doc["test_command"] += sys.argv[3]
elif cmd == "zero-first":
    doc["test_files"][0]["sha256"] = "0" * 64
elif cmd == "set-version":
    doc["version"] = json.loads(sys.argv[3])
else:
    sys.exit("edit.py: unknown command " + cmd)
with open(path, "wb") as f:
    f.write((json.dumps(doc, indent=2) + "\n").encode())
'''

STUB_JS = r'''"use strict"
// Stub Workflow runtime of test_handoff_anchor.py (claims 0.6). argv: <body file> <scenario json>.
// stdout: one JSON line {threw, threw_name, returned, returned_is_array, calls, logs, log_calls}.
const fs = require('fs')
const vm = require('vm')
const cp = require('child_process')

const [bodyPath, scenarioPath] = process.argv.slice(2)
const body = fs.readFileSync(bodyPath, 'utf8')
const sc = JSON.parse(fs.readFileSync(scenarioPath, 'utf8'))
const calls = []
const logs = []
const logCalls = []
let settled = false

const SUMMARY = { commits: ['stub'], files: [], unit_tests_green: true, gates_passed: true, notes: 'stub' }
const PASS = { passed: true, blocking: [], minor: [], evidence: 'stub' }
const BLOCK = { passed: false, blocking: [{ file: '-', problem: 'stub', required_fix: 'stub' }], minor: [], evidence: 'stub' }
const own = (o, k) => o !== null && typeof o === 'object' && Object.prototype.hasOwnProperty.call(o, k)
const copy = (v) => (v === undefined ? null : JSON.parse(JSON.stringify(v)))

function sh(line, env) {
  const r = cp.spawnSync('/bin/sh', ['-c', line], { cwd: sc.cwd, env, encoding: 'utf8', timeout: 300000,
    maxBuffer: 256 * 1024 * 1024, stdio: ['ignore', 'pipe', 'pipe'] })
  return { status: typeof r.status === 'number' ? r.status : null, stdout: r.stdout || '', stderr: r.stderr || '',
    timed_out: !!(r.error && r.error.code === 'ETIMEDOUT') }
}

// a relay's command: the heredoc block of claims 0.2, else today's `run exactly: ` line, else none
function command(prompt) {
  const lines = prompt.split('\n')
  const i = lines.findIndex((l) => l.startsWith('cd ') && l.endsWith("<<'PY'"))
  if (i >= 0) {
    const j = lines.findIndex((l, k) => k > i && l === 'PY')
    if (j > i) return lines.slice(i, j + 1).join('\n')
  }
  for (const l of lines) {
    const k = l.indexOf('run exactly: ')
    if (k >= 0) return l.slice(k + 'run exactly: '.length)
  }
  return null
}

// the JSON object on stdout's last line, or none
function lastObject(stdout) {
  const text = stdout.endsWith('\n') ? stdout.slice(0, -1) : stdout
  try {
    const v = JSON.parse(text.split('\n').pop())
    return v !== null && typeof v === 'object' && !Array.isArray(v) ? v : null
  } catch (e) { return null }
}

function patch(answer, ops, rec) {
  for (const op of ops) {
    let node = answer
    for (const k of op.at.slice(0, -1)) node = own(node, k) ? node[k] : undefined
    const k = op.at[op.at.length - 1]
    if (node === null || typeof node !== 'object' || Array.isArray(node)) { rec.patch_missed.push(op); continue }
    if (op.op === 'set') node[k] = copy(op.value)
    else if (op.op === 'del' && own(node, k)) delete node[k]
    else if (op.op === 'upper' && typeof node[k] === 'string') node[k] = node[k].toUpperCase()
    else rec.patch_missed.push(op)
  }
}

let toInner = (v) => v

async function agent(prompt, opts) {
  const o = opts || {}
  const text = String(prompt)
  const label = typeof o.label === 'string' ? o.label : null
  const rec = { i: calls.length, label, prompt: text, schema: copy(o.schema), kind: 'other' }
  calls.push(rec)
  const lab = label || ''
  let answer = null
  if (lab.startsWith('implement:') || lab.startsWith('fix:')) {
    rec.kind = 'builder'
    rec.ops = []
    for (const line of (sc.ops[lab] || [])) {
      const r = sh(line, process.env)
      rec.ops.push({ line, status: r.status, stderr: r.stderr.slice(-2000), timed_out: r.timed_out })
      if (r.status !== 0) { rec.op_failed = line; break }
    }
    answer = own(sc.answers, lab) ? copy(sc.answers[lab]) : copy(SUMMARY)
  } else if (lab.startsWith('verify:')) {
    rec.kind = 'lens'
    answer = copy(sc.block.includes(lab) ? BLOCK : PASS)
  } else if (text.startsWith('Mechanical task')) {
    rec.kind = 'relay'
    rec.command = command(text)
    if (rec.command !== null) {
      const r = sh(rec.command, Object.assign({}, process.env, sc.env))
      Object.assign(rec, { process_exit: r.status, timed_out: r.timed_out, stderr: r.stderr.slice(-4000) })
      answer = Object.assign({}, lastObject(r.stdout) || {}, { process_exit: r.status, raw: r.stdout })
      rec.real = copy(answer)
      if (own(sc.patch, lab)) { rec.patch_missed = []; patch(answer, sc.patch[lab], rec) }
    }
    if (own(sc.answers, lab)) answer = copy(sc.answers[lab])
  }
  rec.answer = copy(answer)
  return toInner(answer)
}

async function parallel(thunks) { return Promise.all(thunks.map((t) => Promise.resolve().then(t).catch(() => null))) }
async function pipeline(items, ...stages) {
  return Promise.all(items.map(async (item, idx) => {
    let prev = item
    for (const stage of stages) { try { prev = await stage(prev, item, idx) } catch (e) { return null } }
    return prev
  }))
}
function phase(title) { return String(title) }
function log(message) { logs.push(String(message)); logCalls.push(calls.length) }
const budget = { total: null, spent: () => 0, remaining: () => Infinity }
async function workflow() { throw new Error('workflow() is not available in this stub') }

const ctx = vm.createContext({ agent, parallel, pipeline, phase, log, budget, workflow })
vm.runInContext(`
  Date.now = () => { throw new Error('Date.now() is unavailable in workflow scripts') };
  Math.random = () => { throw new Error('Math.random() is unavailable in workflow scripts') };
  { const D = Date; globalThis.Date = new Proxy(D, { construct(t, a, nt) {
      if (a.length === 0) throw new Error('new Date() without arguments is unavailable in workflow scripts');
      return Reflect.construct(t, a, nt) } }) }
`, ctx)
const innerParse = vm.runInContext('JSON.parse', ctx)
toInner = (v) => (v === null || typeof v !== 'object' ? v : innerParse(JSON.stringify(v)))
ctx.args = sc.args_absent ? undefined : innerParse(JSON.stringify(sc.args))

function finish(result) {
  if (settled) return
  settled = true
  fs.writeSync(1, JSON.stringify(Object.assign(result, { calls, logs, log_calls: logCalls })) + '\n')
}
process.on('exit', () => finish({ threw: 'the workflow never settled', threw_name: 'Unsettled', returned: null, returned_is_array: false }))
let fn
try {
  fn = vm.runInContext(`(async function () {\n${body}\n})`, ctx, { filename: 'execute.workflow.js' })
} catch (e) {
  finish({ threw: `parse: ${e && e.message}`, threw_name: 'ParseError', returned: null, returned_is_array: false })
  process.exit(0)
}
fn().then(
  (v) => {
    let r = null
    try { r = v === undefined ? null : JSON.parse(JSON.stringify(v)) } catch (e) { r = `unserializable: ${e.message}` }
    finish({ threw: null, threw_name: null, returned: r, returned_is_array: Array.isArray(v) })
  },
  (e) => finish({ threw: String(e && e.message !== undefined ? e.message : e), threw_name: String((e && e.name) || typeof e),
    returned: null, returned_is_array: false }),
)
'''


# ---- small helpers ---------------------------------------------------------------------------------------------------
def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def read_bytes(root, rel):
    with open(os.path.join(root, rel), "rb") as f:
        return f.read()


def put(root, rel, data):
    full = os.path.join(root, rel)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "wb") as f:
        f.write(data)


def clean_env(extra=None):
    """The test's own environment with no GIT_* name (a stray GIT_DIR must not move a case), plus `extra`."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(extra or {})
    return env


def git(cwd, *argv, check=True):
    p = subprocess.run(["git", "--no-replace-objects", *argv], cwd=cwd, env=clean_env(), stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=CMD_TIMEOUT)
    if check:
        assert p.returncode == 0, f"git {' '.join(argv)} in {cwd}: exit {p.returncode}: {p.stderr[-800:]!r}"
    return p


def rev(cwd, what="HEAD"):
    p = git(cwd, "rev-parse", "--verify", "--quiet", what + "^{commit}", check=False)
    return p.stdout.decode().strip() if p.returncode == 0 else None


def sh(line, cwd):
    p = subprocess.run(["/bin/sh", "-c", line], cwd=cwd, env=clean_env(), stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=CMD_TIMEOUT)
    if p.returncode != 0:
        pytest.fail(f"setup line {line!r} failed (exit {p.returncode}): {p.stderr[-800:]!r}")


def node_path():
    node = shutil.which("node")
    if node is None:
        pytest.fail("node absent from PATH: the stub runtime cannot run, and a skip would read as a pass (0.7, R1)")
    return node


def expand(value, m, forbid=()):
    """`@NAME@` tokens -> this case's values; a token with no value here fails the case (a descriptor fault)."""
    if isinstance(value, str):
        def sub(mt):
            t = mt.group(0)
            assert t not in forbid and m.get(t) is not None, f"descriptor: {t} has no value at this point"
            return m[t]
        return TOKEN.sub(sub, value)
    if isinstance(value, list):
        return [expand(v, m, forbid) for v in value]
    if isinstance(value, dict):
        return {k: expand(v, m, forbid) for k, v in value.items()}
    return value


def snapshot(root):
    """Every path under root, .git included: type, mode, sha256 of a regular file's bytes, a link's target."""
    snap = {".": (stat.S_IFMT(os.lstat(root).st_mode), stat.S_IMODE(os.lstat(root).st_mode), None)}
    for d, dirs, files in os.walk(root):
        for n in dirs + files:
            full = os.path.join(d, n)
            st = os.lstat(full)
            if stat.S_ISREG(st.st_mode):
                with open(full, "rb") as f:
                    v = sha_bytes(f.read())
            elif stat.S_ISLNK(st.st_mode):
                v = os.readlink(full)
            else:
                v = None
            snap[os.path.relpath(full, root)] = (stat.S_IFMT(st.st_mode), stat.S_IMODE(st.st_mode), v)
    return snap


def snap_diff(before, after):
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    return changed[:20]


def live_state():
    p = git(REPO, "--no-optional-locks", "status", "--porcelain")
    return p.stdout, rev(REPO)


# ---- descriptors (section 6) and the rows-listed guard (R10) --------------------------------------------------------
def load(cid):
    with open(os.path.join(DESCRIPTORS, cid + ".json"), encoding="utf-8") as f:
        text = f.read()
    d = json.loads(text)
    assert set(d) == {"claim", "cases"} and d["claim"] == cid, f"{cid}.json: keys {sorted(d)}, claim {d.get('claim')!r}"
    names = [c.get("name") for c in d["cases"]]
    assert set(names) == set(ROWS[cid]), (f"{cid}: descriptor rows {sorted(set(names))} differ from the listed rows "
                                          f"{ROWS[cid]} (a row missing on either side reads red, R10)")
    inner = json.dumps(d["cases"])
    assert not re.search(r"(?i)\bc[-_ ]han(?![a-z])", inner), f"{cid}: a case names a claim id of this family (6)"
    for leak in {os.path.expanduser("~"), REPO}:
        assert leak not in inner, f"{cid}: a case holds an absolute path of this machine (section 6)"
    for c in d["cases"]:
        assert set(c) == CASE_KEYS, f"{cid} {c.get('name')}: case keys {sorted(c)} != {sorted(CASE_KEYS)}"
        assert isinstance(c["why"], str) and c["why"].strip(), f"{cid} {c['name']}: every case carries a why"
        assert isinstance(c["today"], str) and c["today"].strip(), f"{cid} {c['name']}: every case records today"
        assert c["base"] in BASES, f"{cid} {c['name']}: unknown base {c['base']!r}"
    return d["cases"]


def cases(cid, row):
    got = [(i, c) for i, c in enumerate(load(cid)) if c["name"] == row]
    assert got, f"{cid}: no case for row {row}"
    return got


def tag(cid, i, case):
    return f"{cid} {case['name']}#{i} [{case['base']}]"


# ---- the workflow's text and the anchor program (0.2) ---------------------------------------------------------------
def workflow_text():
    with open(WORKFLOW, encoding="utf-8") as f:
        return f.read()


def program_span(text):
    lead = "const ANCHOR_PY = String.raw`"
    if text.count("String.raw") != 1 or text.count(lead) != 1:
        raise AssertionError("no ANCHOR_PY: execute.workflow.js holds no single `const ANCHOR_PY = String.raw` "
                             f"literal (0.2): {text.count('String.raw')} String.raw, {text.count(lead)} assigned so")
    start = text.index(lead) + len(lead)
    i = start
    while i < len(text) and text[i] != "`":
        i += 2 if text[i] == "\\" else 1
    prog = text[start:i]
    if i >= len(text) or "${" in prog or "PY" in prog.split("\n"):
        raise AssertionError("ANCHOR_PY: the literal never closes, holds `${`, or holds a line that is exactly PY (0.2)")
    return prog, start, i


def anchor_program(text=None):
    return program_span(text if text is not None else workflow_text())[0]


def with_program(text, prog):
    _, start, end = program_span(text)
    return text[:start] + prog + text[end:]


def run_program(prog, argv, cwd, env_extra=None):
    p = subprocess.run([sys.executable, "-I", "-"] + list(argv), input=prog.encode("utf-8"), cwd=cwd,
                       env=clean_env(env_extra), capture_output=True, timeout=CMD_TIMEOUT)
    return p.returncode, p.stdout, p.stderr


def meta_name(text):
    m = re.search(r"^export const meta = (\{.*?\n\})", text, re.S | re.M)
    assert m, "execute.workflow.js: no `export const meta = {...}` block"
    js = "const vm = require('vm'); const t = require('fs').readFileSync(0, 'utf8'); " \
         "process.stdout.write(JSON.stringify(vm.runInNewContext('(' + t + ')')))"
    p = subprocess.run([node_path(), "-e", js], input=m.group(1), capture_output=True, text=True, timeout=NODE_TIMEOUT)
    assert p.returncode == 0, f"meta block does not evaluate: {p.stderr[-500:]}"
    return json.loads(p.stdout).get("name")


# ---- repos and stash (0.6) ------------------------------------------------------------------------------------------
class Ctx:
    pass


def outside_any_repo(folder):
    p = subprocess.run(["git", "-C", folder, "rev-parse", "--git-dir"], env=clean_env(), capture_output=True,
                       timeout=CMD_TIMEOUT)
    assert p.returncode != 0, f"{folder} sits inside a git repo; the case repos need a folder outside any repo (0.6)"


def init_repo(top):
    git(top, "init", "-q")
    for k, v in (("maintenance.auto", "false"), ("gc.auto", "0"), ("user.name", "anchor-test"), ("user.email", "anchor-test@example.invalid"), ("commit.gpgsign", "false")):
        git(top, "config", k, v)
    git(top, "add", "-A")
    git(top, "commit", "-qm", "base")
    c1 = rev(top)
    git(top, "commit", "-q", "--allow-empty", "-m", "start")
    return c1, rev(top)


def copies(root, wt_rel, p):
    """(worktree, index, head) digests of the handoff, read by this test: open() for the worktree, git with
    --no-replace-objects for the other two; None where a copy cannot be read."""
    try:
        with open(os.path.join(root, wt_rel), "rb") as f:
            wt = sha_bytes(f.read())
    except OSError:
        wt = None
    out = [wt]
    for spec in (":" + p, "HEAD:" + p):
        q = git(root, "cat-file", "blob", spec, check=False)
        out.append(sha_bytes(q.stdout) if q.returncode == 0 else None)
    return tuple(out)


def planted_check(case, stash):
    """The case's check script: a scratch copy of today's check_handoff.py with each [old, new] pair applied (each old
    text found once), or an earlier checker read from the live repo through git; None = the real checker."""
    spec = case["check"]
    if not spec:
        return None
    if isinstance(spec, dict):
        q = git(REPO, "show", spec["git"], check=False)
        if q.returncode == 0:
            data = q.stdout
        else:  # a copy of the plugin without the host history (a scrubbed CI tree): the same bytes, kept as a fixture
            with open(os.path.join(PLUGIN, "fixtures", "known-bad-handoff-anchor",
                                   "C-HAN-05.pre-step4-check_handoff.txt"), "rb") as f:
                data = f.read()
        n = data.count(b"\n")
        assert sha_bytes(data) == spec["sha256"] and n == spec["lines"], (
            f"{spec['git']}: digest {sha_bytes(data)} / {n} lines differ from the doc's pin")
    else:
        with open(CHECK, "rb") as f:
            raw = f.read()
        assert sha_bytes(raw) == CHECK_SHA256, "check_handoff.py is no longer today's file (C-HAN-07); faults key on it"
        text = raw.decode("utf-8")
        for old, new in spec:
            assert text.count(old) == 1, f"planted fault: {old!r} occurs {text.count(old)} times in today's file"
            text = text.replace(old, new)
        data = text.encode("utf-8")
    path = os.path.join(stash, "check_handoff.py")
    with open(path, "wb") as f:
        f.write(data)
    return path


def build(case, tmpf):
    """The case's repo, stash and placeholder values; runs `pre`, then reads START (0.6)."""
    c = Ctx()
    base = case["base"]
    kind = base.split(":")[0]
    c.work = str(tmpf.mktemp(case["name"]))
    c.stash, c.cwd = os.path.join(c.work, "stash"), os.path.join(c.work, "cwd")
    os.makedirs(c.stash)
    os.makedirs(c.cwd)
    with open(os.path.join(c.stash, "edit.py"), "w", encoding="utf-8") as f:
        f.write(EDIT_PY)
    shutil.copyfile(CHECK, os.path.join(c.stash, "check_handoff.orig.py"))
    c.live, c.c1, c.c2, shas = kind == "L", None, None, {}
    if c.live:
        assert not case["pre"] and not case["ops"], "live rows read the repo and never write inside it (0.7)"
        c.repo = c.top = REPO
        c.h = c.p = f"plugins/truth-loop/docs/specs/{base[2:]}-handoff.json"
        data = read_bytes(REPO, c.h)
        if len(set(copies(REPO, c.h, c.p))) != 1:
            pytest.fail(f"precondition: {c.h}: its worktree, index and HEAD copies differ (0.6 L)")
        shas["live"] = sha_bytes(data)
    else:
        outside_any_repo(c.work)
        if kind == "T":
            c.repo = c.top = os.path.join(c.work, "repo")
            c.h = c.p = T_REL
            doc = json.loads(read_bytes(REPO, T_REL))
            for rel in [T_REL] + [e["path"] for e in doc["test_files"]] + [doc["claims_map"]["path"]]:
                put(c.repo, rel, read_bytes(REPO, rel))
            anchored = read_bytes(c.repo, T_REL)
            shas["T"] = sha_bytes(anchored)
        else:
            if kind == "N":
                c.top = os.path.join(c.work, "top")
                c.repo = os.path.join(c.top, "sub")
                c.p = "sub/" + H_REL
            else:
                c.top = c.repo = os.path.join(c.work, "repo")
                c.p = H_REL
            c.h = H_REL
            os.makedirs(c.repo)
            build_r(c.repo, IDENT)
            h1 = h1_doc(c.repo, IDENT)
            b1, b2 = dump_doc(h1), dump_doc(h2_doc(c.repo, IDENT, h1))
            assert sha_bytes(b1) == H1_SHA256 and sha_bytes(b2) == H2_SHA256, "oracle: H1 / H2 recipe drifted (0.6)"
            anchored = b1 if base in ("G1", "program:G1") else b2
            put(c.repo, H_REL, anchored)
            tf = json.dumps({"test_files": h1["test_files"]}).encode()  # the shape test_check_handoff.py writes
            for name, data in (("H1", b1), ("H2", b2), ("tf", tf)):
                put(c.stash, name + ".json", data)
                shas[name] = sha_bytes(data)
        put(c.stash, "anchored.json", anchored)
        c.c1, c.c2 = init_repo(c.top)
    c.check = planted_check(case, c.stash) or CHECK
    m = {"@REPO@": c.repo, "@TOP@": c.top, "@STASH@": c.stash, "@CHECK@": c.check, "@PATH@": os.environ.get("PATH"),
         "@C1@": c.c1, "@C2@": c.c2}
    for n, v in shas.items():
        m[f"@SHA:{n}@"], m[f"@SHAUP:{n}@"] = v, v.upper()
    for line in expand(case["pre"], m, forbid=("@START@",)):
        sh(line, c.repo)
    c.start = rev(c.repo)
    m["@START@"] = c.start
    c.map = m
    c.env, c.ops, c.expect = expand(case["env"], m), expand(case["ops"], m), expand(case["expect"], m)
    return c


# ---- stub runs ------------------------------------------------------------------------------------------------------
def stub_args(case, c):
    a = {"repo": c.repo, "handoff": c.h, "check_script": c.check, "units": [dict(UNIT)]}
    spec = expand(case["args"], c.map)
    for k in spec.get("$drop", []):
        a.pop(k, None)
    a.update({k: v for k, v in spec.items() if k != "$drop"})
    return a


def run_stub(text, scenario, work):
    node = node_path()
    os.makedirs(work, exist_ok=True)
    files = {n: os.path.join(work, n) for n in ("stub.cjs", "body.js", "scenario.json")}
    for n, data in (("stub.cjs", STUB_JS), ("body.js", EXPORT_DECL.sub("", text)), ("scenario.json", json.dumps(scenario))):
        with open(files[n], "w", encoding="utf-8") as f:
            f.write(data)
    p = subprocess.run([node, files["stub.cjs"], files["body.js"], files["scenario.json"]], cwd=work, env=clean_env(),
                       stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=NODE_TIMEOUT)
    lines = p.stdout.splitlines()
    assert p.returncode == 0 and len(lines) == 1, f"the stub runtime failed: exit {p.returncode}: {p.stderr[-2000:]}"
    return json.loads(lines[0])


def stub_case(case, tmpf, text=None):
    c = build(case, tmpf)
    c.args = stub_args(case, c)
    scenario = {"args": c.args, "args_absent": False, "cwd": c.repo, "env": c.env, "ops": c.ops,
                "answers": case["answers"], "patch": case["patch"], "block": case["block"]}
    before = snapshot(c.top) if "refusal" in c.expect and not c.live else None  # 0.3: a refusal leaves the repo as it was
    live = live_state() if c.live else None
    res = run_stub(workflow_text() if text is None else text, scenario, os.path.join(c.work, "stub"))
    c.snap = snap_diff(before, snapshot(c.top)) if before is not None else []
    c.live_moved = live is not None and live_state() != live
    return c, res


def named_problems(obj, named, where):
    """Each named key (dotted = nested) holds its value; "$absent" = the key is missing."""
    p = []
    for key, want in named.items():
        node, ok = obj, True
        for k in key.split("."):
            if isinstance(node, dict) and k in node:
                node = node[k]
            else:
                ok = False
                break
        if want == "$absent":
            if ok:
                p.append(f"{where}: {key} present ({node!r}); the row drops it")
        elif not ok or node != want or type(node) is not type(want):
            p.append(f"{where}: {key} = {node!r} (present: {ok}); want {want!r}")
    return p


def guard_problems(got, want, sha, where):
    reason = want["reason"]
    keys = {"reason", "answer"} | ({"where"} if reason in HANDOFF_REASONS else set())
    assert set(want) == keys, f"descriptor: guard keys {sorted(want)} for reason {reason}"
    if not isinstance(got, dict) or set(got) != keys:
        return [f"{where}: guard = {got!r}; want the keys {sorted(keys)}"]
    p = []
    if got["reason"] != reason:
        p.append(f"{where}: guard.reason {got['reason']!r}; want {reason!r}")
    if "where" in want and got["where"] != want["where"]:
        p.append(f"{where}: guard.where {got['where']!r}; want {want['where']!r}")
    spec, ans = want["answer"], got["answer"]
    if spec is None:
        if ans is not None:
            p.append(f"{where}: guard.answer {ans!r}; the relay returned nothing, so want null")
        return p
    if "$is" in spec:
        if ans != spec["$is"]:
            p.append(f"{where}: guard.answer {ans!r}; want {spec['$is']!r}")
        return p
    if not isinstance(ans, dict):
        return p + [f"{where}: guard.answer {ans!r} is no object"]
    p += named_problems(ans, spec.get("$named", {}), where + " guard.answer")
    if reason in HANDOFF_REASONS:
        for loc in LOCS:
            if (loc in got["where"]) != (ans.get(loc) != sha):
                p.append(f"{where}: {loc} {'in' if loc in got['where'] else 'not in'} where, answer.{loc} = "
                         f"{ans.get(loc)!r}, A.sha256 = {sha}")
            if (ans.get(loc) is None) != (loc in spec.get("$gone", [])):
                p.append(f"{where}: answer.{loc} = {ans.get(loc)!r}; the row says that copy is "
                         f"{'gone' if loc in spec.get('$gone', []) else 'there'}")
    return p


def rows_problems(res, want_rows, where):
    got = res["returned"]
    if not res["returned_is_array"] or not isinstance(got, list):
        return [f"{where}: returned {got!r} is no array (C-HAN-09 (c))"]
    p = [f"{where}: row status {r.get('status')!r} outside {STATUSES}" for r in got
         if not isinstance(r, dict) or r.get("status") not in STATUSES]
    if len(got) != len(want_rows):
        p.append(f"{where}: {len(got)} rows {got!r}; want {len(want_rows)}: {want_rows!r}")
    for n, (g, w) in enumerate(zip(got, want_rows)):
        if not isinstance(g, dict) or set(g) != set(w):
            p.append(f"{where}: row {n} keys {sorted(g) if isinstance(g, dict) else g!r}; want {sorted(w)}")
            continue
        for k, v in w.items():
            if k == "guard":
                p += guard_problems(g[k], v, w["anchor"]["sha256"], f"{where} row {n}")
            elif g[k] != v:
                p.append(f"{where}: row {n} {k} = {g[k]!r}; want {v!r}")
    return p


def stub_problems(case, c, res, where):
    e, p = c.expect, []
    labels = [k["label"] for k in res["calls"]]
    for k in res["calls"]:
        if k.get("timed_out"):
            p.append(f"{where}: {k['label']} timed out (R13: red, never a retry)")
        if k.get("op_failed"):
            p.append(f"{where}: op {k['op_failed']!r} failed in {k['label']}: {k['ops'][-1]['stderr']!r}")
        if k.get("patch_missed"):
            p.append(f"{where}: patch found no target in {k['label']}: {k['patch_missed']!r}")
    if "refusal" in e:
        want = REFUSAL + e["refusal"]
        threw = res["threw"] or ""
        if not (threw == want or threw.startswith(want + ": ")) or res["threw_name"] != "Error":
            p.append(f"{where}: threw {res['threw']!r} ({res['threw_name']}); want an Error {want!r}[: detail]")
        if labels != ["anchor:start"]:
            p.append(f"{where}: calls {labels}; want exactly ['anchor:start']")
    elif "throws" in e:
        if res["threw"] != e["throws"] or res["threw_name"] != "Error":
            p.append(f"{where}: threw {res['threw']!r} ({res['threw_name']}); want an Error {e['throws']!r}")
        if labels:
            p.append(f"{where}: calls {labels}; want none")
    else:
        if res["threw"] is not None:
            p.append(f"{where}: threw {res['threw']!r} ({res['threw_name']})")
        if labels != e["calls"]:
            p.append(f"{where}: calls {labels}; want {e['calls']}")
        p += rows_problems(res, e["rows"], where)
    if c.snap:
        p.append(f"{where}: the run changed the repo's snapshot at {c.snap}")
    if c.live_moved:
        p.append(f"{where}: the live repo's porcelain status or HEAD moved during the run")
    return p


def relay_problems(c, res, where):
    """C-HAN-01 (a), (d), (e), (f): the start relay's command and every guard command are 0.2's form with the
    literal's text byte for byte, C = Q = `-` at start and A.commit, A.path at each guard run; no prompt after
    anchor:start holds A.sha256; every relay's schema lists the ten keys and requires process_exit; every relay prompt
    holds `Do not fix anything` and ends with the command's closing PY line."""
    try:
        prog = anchor_program()
    except AssertionError as err:
        return [f"{where}: {err}"]
    rows = c.expect.get("rows") or []
    if not rows or "anchor" not in rows[0]:
        return []
    a, p = rows[0]["anchor"], []
    head = f"cd {c.args['repo']} && python3 -I - {c.args['repo']} {c.args['handoff']} {c.args['check_script']}"
    for k in res["calls"]:
        lab = k["label"] or ""
        if lab == "anchor:start" or lab.startswith("guard:"):
            cq = "- -" if lab == "anchor:start" else f"{a['commit']} {a['path']}"
            want = f"{head} {cq} <<'PY'\n{prog}\nPY"
            if k["kind"] != "relay" or k.get("command") != want:
                p.append(f"{where}: {lab}: kind {k['kind']}, command {str(k.get('command'))[:300]!r}...; want 0.2's "
                         f"form with {cq}")
            sch = k["schema"] or {}
            if set((sch.get("properties") or {})) != set(TEN) or sch.get("required") != ["process_exit"]:
                p.append(f"{where}: {lab}: schema properties {sorted(sch.get('properties') or {})}, required "
                         f"{sch.get('required')!r}; want the ten keys and ['process_exit'] (0.2)")
            text = k["prompt"] or ""
            if "do not fix anything" not in text.lower() or not text.rstrip().endswith("\nPY"):
                p.append(f"{where}: {lab}: the prompt must hold `Do not fix anything` and end with the command's closing "
                         f"PY line (C-HAN-01 (f)); it ends {text.rstrip()[-60:]!r}")
    for k in res["calls"][1:]:
        if a["sha256"] in k["prompt"] or a["sha256"] in (k["label"] or ""):
            p.append(f"{where}: {k['label']}: its prompt or label holds A.sha256 (T16)")
    return p


def log_problems(c, res, where):
    """0.5: after A, a log() line names A.path and A.commit (and `fixtures unlocked` on a legacy run); no line of a
    v2 run holds `fixtures unlocked`."""
    rows = c.expect.get("rows") or []
    if not rows or "anchor" not in rows[0]:
        return []
    a = rows[0]["anchor"]
    lines = [t for t, n in zip(res["logs"], res["log_calls"]) if n >= 1 and a["path"] in t and a["commit"] in t]
    p = []
    if a["version"] == 1 and not any("fixtures unlocked" in t for t in lines):
        p.append(f"{where}: no log line after anchor:start names {a['path']}, {a['commit']} and `fixtures unlocked`")
    if not lines:
        p.append(f"{where}: no log line after anchor:start names A.path and A.commit: {res['logs']}")
    if a["version"] == 2 and any("fixtures unlocked" in t for t in res["logs"]):
        p.append(f"{where}: a v2 run logged `fixtures unlocked`")
    return p


def state_problems(c, where):
    """The scenario holds the state its row names (a test-construction check): this test's own read of the three
    copies after the run gives the row's where and gone, and `history` rows left START's line."""
    row = (c.expect.get("rows") or [{}])[-1]
    g = row.get("guard")
    if not g:
        return []
    sha, p = row["anchor"]["sha256"], []
    if g["reason"] in HANDOFF_REASONS:
        mine = dict(zip(LOCS, copies(c.repo, c.args["handoff"], c.p)))
        for loc in LOCS:
            gone = loc in (g["answer"] or {}).get("$gone", [])
            if (loc in g["where"]) != (mine[loc] != sha) or (mine[loc] is None) != gone:
                p.append(f"scenario {where}: {loc} reads {mine[loc]} after the ops; the row's where {g['where']}")
    if g["reason"] == "history":
        q = git(c.repo, "merge-base", "--is-ancestor", c.start, "HEAD", check=False)
        if q.returncode != 1:
            p.append(f"scenario {where}: HEAD still descends from START (exit {q.returncode})")
    return p


# ---- program runs -----------------------------------------------------------------------------------------------------
def parse_line(out, where):
    text = out.decode("utf-8", "replace")
    if not text.endswith("\n") or text.count("\n") != 1:
        return None, [f"{where}: stdout {text[:400]!r} is not one line ending in a newline"]
    try:
        obj = json.loads(text)
    except ValueError:
        return None, [f"{where}: stdout {text[:400]!r} is no JSON"]
    if not isinstance(obj, dict):
        return None, [f"{where}: stdout {text[:400]!r} is no JSON object"]
    return obj, []


def program_problems(e, code, out, err, where):
    p = [] if code == e["exit"] else [f"{where}: exit {code}; want {e['exit']} (stderr {err[-600:]!r})"]
    if "stdout" in e:
        return p + ([] if out == e["stdout"].encode() else [f"{where}: stdout {out[:300]!r}; want {e['stdout']!r}"])
    obj, bad = parse_line(out, where)
    if bad:
        return p + bad
    if "line" in e:
        if set(obj) != set(NINE):
            p.append(f"{where}: keys {sorted(obj)}; want exactly {sorted(NINE)}")
        p += named_problems(obj, {k: v for k, v in e["line"].items()}, where)
        if json.dumps(obj) + "\n" != out.decode():
            p.append(f"{where}: the line is not json.dumps's default form")
    if "named" in e:
        p += named_problems(obj, e["named"], where)
    if "refuted" in e:
        k0 = next(c for _, c in cases("C-HAN-07", "07b") if c["base"] == "program" and "named" in c["expect"])
        assert e["refuted"] == {"check": k0["expect"]["named"]["check"]}, \
            f"{where}: descriptor: the refuted target must be K0, the check of the G2 07b case"
        if not named_problems(obj, e["refuted"], where):
            p.append(f"{where}: B_f: the comparison with {e['refuted']!r} found no difference, so it cannot say no")
    return p


def program_case(case, tmpf, prog, where):
    c = build(case, tmpf)
    before = snapshot(c.top)
    code, out, err = run_program(prog, expand(case["args"]["argv"], c.map), c.cwd, c.env)
    p = program_problems(c.expect, code, out, err, where)
    if c.env:  # an env that must change nothing: GIT_* naming a decoy (11c), PYTHONPATH naming a poison (11f)
        code2, out2, _ = run_program(prog, expand(case["args"]["argv"], c.map), c.cwd)
        if (code2, out2) != (code, out):
            p.append(f"{where}: with the env {sorted(c.env)} set it printed {out!r}; without, {out2!r} (want the same line)")
    moved = snap_diff(before, snapshot(c.top))
    if moved:
        p.append(f"{where}: the program changed the repo at {moved}")
    return p


def run_rows(cid, row, tmpf, text=None):
    """Every case of a row, stub or program by its base; the list of problems."""
    bad = []
    for i, case in cases(cid, row):
        where = tag(cid, i, case)
        if case["base"].startswith("program"):
            try:
                prog = anchor_program(text)
            except AssertionError as err:
                bad.append(f"{where}: {err}")
                continue
            bad += program_case(case, tmpf, prog, where)
        else:
            c, res = stub_case(case, tmpf, text)
            bad += stub_problems(case, c, res, where)
            if cid in ("C-HAN-01", "C-HAN-06"):
                bad += log_problems(c, res, where)
            if cid == "C-HAN-01":
                bad += relay_problems(c, res, where)
            if cid == "C-HAN-03":
                bad += state_problems(c, where)
    return bad


# ---- C-HAN-01 -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("row", ["01a", "01b", "01c", "01d", "01e", "01f", "01h", "01i"])
def test_C_HAN_01_the_run_anchors_the_committed_handoff_once(row, tmp_path_factory):
    """@claim C-HAN-01 · the first call is `anchor:start`, its command 0.2's form with C = Q = `-` and ANCHOR_PY byte
    for byte; every row holds `anchor` = {START, P, sha256 of the committed bytes, version} and `fixtures`; one start
    relay however many units (01e moves HEAD before u2); no prompt after the start holds A.sha256; each guard command
    carries A.commit and A.path; every relay schema lists the ten keys and requires process_exit; every relay prompt
    holds `Do not fix anything` and ends with the command's closing PY line (f); GIT_* in the relay env changes
    nothing (01f); the 0.5 log line names A.path and A.commit; a HEAD naming an annotated tag still anchors the
    commit it peels to (01h); a replace ref on the handoff folder's tree changes nothing, in a sparse index too (01i)."""
    bad = run_rows("C-HAN-01", row, tmp_path_factory)
    assert not bad, "\n".join(bad)


@pytest.mark.parametrize("slug", SLUGS)
def test_C_HAN_01_live_handoffs_anchor_and_run_unlocked(slug, tmp_path_factory):
    """@claim C-HAN-01 @claim C-HAN-06 @claim C-HAN-09 @claim C-HAN-11 · 01g (B_o): each committed handoff, named by
    slug, with legacy_handoff true and no builder op gives one `verified` row, anchor {live HEAD, its path, its sha256,
    1}, fixtures unlocked (C-HAN-06 (f), second half; C-HAN-09 (c), (d) key sets); the program runs on the live repo,
    whose porcelain status and HEAD stay as they were (C-HAN-11 B_o)."""
    bad = []
    for i, case in cases("C-HAN-01", "01g"):
        if case["base"] == "L:" + slug:
            c, res = stub_case(case, tmp_path_factory)
            where = tag("C-HAN-01", i, case)
            bad += stub_problems(case, c, res, where) + relay_problems(c, res, where) + log_problems(c, res, where)
            break
    else:
        pytest.fail(f"C-HAN-01: no 01g case for L:{slug} (0.7: L needs all seven slugs)")
    assert not bad, "\n".join(bad)


# ---- C-HAN-02 -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("row", ROWS["C-HAN-02"])
def test_C_HAN_02_a_start_that_cannot_anchor_refuses_and_changes_nothing(row, tmp_path_factory):
    """@claim C-HAN-02 · each start state (untracked, gone from HEAD, the three copies unequal through a rewrite, a
    staged rewrite, skip-worktree, a link, a replace ref, a folded handoff folder in a sparse index (02s), a HEAD naming a tree (02y), a stripped PATH
    (02x), an index path that is not UTF-8 (02z); no .git, no commit; an outside path; a bad version; a failing
    or missing checker; a garbled start answer) throws `execute: handoff anchor refused: <code>` with exactly that
    code, calls exactly ['anchor:start'], and the repo's snapshot (.git included) stays as it was."""
    bad = run_rows("C-HAN-02", row, tmp_path_factory)
    assert not bad, "\n".join(bad)


def drop_no_replace(prog):
    out = prog
    for form in ('"--no-replace-objects", ', "'--no-replace-objects', ", "--no-replace-objects "):
        out = out.replace(form, "")
    return out.replace("--no-replace-objects", "")


@pytest.mark.parametrize("cid,row", [("C-HAN-02", "02g"), ("C-HAN-03", "03k")])
def test_C_HAN_02_C_HAN_03_replace_ref_mutant_turns_its_row_red(cid, row, tmp_path_factory):
    """@claim C-HAN-02 @claim C-HAN-03 · section 3, a text mutant keyed on ANCHOR_PY: with every
    `--no-replace-objects` deleted, the program still anchors a plain G2 (a live mutant), and 02g (start) and 03k on
    G2 (guard) stop reading as the doc says: a replace ref hides the rewritten HEAD blob from git, so only the flag
    keeps these rows able to say no."""
    text = workflow_text()
    prog = anchor_program(text)
    mutant = drop_no_replace(prog)
    assert mutant != prog and "no-replace" not in mutant, "ANCHOR_PY carries no --no-replace-objects to delete (0.2)"
    (_, probe), = cases("C-HAN-11", "11a")  # liveness: the mutant still prints 11a's line on a plain G2
    c = build(probe, tmp_path_factory)
    code, out, err = run_program(mutant, expand(probe["args"]["argv"], c.map), c.cwd)
    dead = program_problems(c.expect, code, out, err, "mutant on 11a")
    assert not dead, "the mutant no longer anchors a plain G2, so it tests nothing:\n" + "\n".join(dead)
    (i, case), = [(i, k) for i, k in cases(cid, row) if k["base"] == "G2"]
    c, res = stub_case(case, tmp_path_factory, with_program(text, mutant))
    assert stub_problems(case, c, res, tag(cid, i, case)), f"{row} still reads as the doc says under the mutant (R18)"


# ---- C-HAN-03 -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("row", ROWS["C-HAN-03"])
def test_C_HAN_03_every_guard_run_compares_the_three_copies_and_heads_line(row, tmp_path_factory):
    """@claim C-HAN-03 · an op inside a builder call that rewrites the handoff (to version 1 with f2 edited, a space,
    a test and its sha256, an id dropped, a test command widened, a deletion, a staged or restored rewrite, a replace
    ref, skip-worktree, a reset off START's line, in a fix round, after a null answer, in the second unit, on the
    transplanted handoff) ends the run at that call's guard with one last failed_test_tamper row, its reason and where
    as named, and no later call; a rewrite put back and committed (03s) reads verified. Rows marked with a dagger run
    on G2 and on G1 with legacy_handoff true."""
    if row in DAGGER:
        got = sorted((k["base"], k["args"].get("legacy_handoff")) for _, k in cases("C-HAN-03", row))
        assert got == [("G1", True), ("G2", None)], f"{row}: a dagger row runs on G2 and on G1 with the flag: {got}"
    bad = run_rows("C-HAN-03", row, tmp_path_factory)
    assert not bad, "\n".join(bad)


# ---- C-HAN-04 -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("row", ROWS["C-HAN-04"])
def test_C_HAN_04_a_missing_or_garbled_guard_answer_fails_closed(row, tmp_path_factory):
    """@claim C-HAN-04 · guard:impl:u1 answered null or {}, or its real answer patched (process_exit 1 or "0", each of
    the ten keys dropped, worktree upper-cased, check_exit "0", another path, descends false or null, head 64 zeros,
    check null, check.ok "true", check.fixtures "unlocked" or "changed" with ok still true) gives one
    failed_test_tamper row with the named reason and guard.answer = that answer; a python3 the builder plants on PATH
    reads no_answer (04o) and its twin without the env reads verified; a python3 the builder plants on PATH does not
    stand in for the checker's interpreter (04r: the checker still runs, check_exit 1 reads tamper); in the same test the unpatched run gives 01a's
    row. The "changed" case under 04n serves C-HAN-05's mutant `"changed"` taken as fine, which "unlocked" alone
    leaves alive."""
    bad = run_rows("C-HAN-04", row, tmp_path_factory)
    if row != "04o":
        (i, twin), = cases("C-HAN-01", "01a")
        c, res = stub_case(twin, tmp_path_factory)
        bad += stub_problems(twin, c, res, "unpatched twin " + tag("C-HAN-01", i, twin))
    assert not bad, "\n".join(bad)


# ---- C-HAN-05 -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("row", ROWS["C-HAN-05"])
def test_C_HAN_05_the_marker_must_fit_the_anchored_version(row, tmp_path_factory):
    """@claim C-HAN-05 · a real planted fault in a scratch copy of today's checker (v2 read as legacy, the marker
    dropped, a legacy line said locked), the checker weakened inside the repo after an accepted start (05d), and the
    pre-step-4 checker read from the live repo (05e) each fail on `fixtures_marker`: at start as a refusal, after the
    builder as failed_test_tamper."""
    bad = run_rows("C-HAN-05", row, tmp_path_factory)
    assert not bad, "\n".join(bad)


# ---- C-HAN-06 -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("row", ["06a", "06b", "06c", "06d", "06e", "06g"])
def test_C_HAN_06_a_legacy_handoff_runs_only_on_the_explicit_word(row, tmp_path_factory):
    """@claim C-HAN-06 · version 1 without legacy_handoff (or false) refuses `legacy_handoff`; with true it runs and
    every row and the 0.5 log line say unlocked; version 2 with true refuses `legacy_flag_on_v2`; "true", 1, null or []
    throw `execute: legacy_handoff must be true or false` with zero calls (today's text first when repo is absent);
    the version-less shape of test_check_handoff.py behaves as version 1; a legacy run with f2 edited reads verified
    and unlocked (06g)."""
    bad = run_rows("C-HAN-06", row, tmp_path_factory)
    assert not bad, "\n".join(bad)


@pytest.mark.parametrize("slug", SLUGS)
def test_C_HAN_06_live_handoffs_refuse_without_the_flag(slug, tmp_path_factory):
    """@claim C-HAN-06 · (f) (B_o): each committed handoff without legacy_handoff refuses `legacy_handoff` after
    exactly ['anchor:start'], the live repo unchanged; with the flag, 01g (test_C_HAN_01_live_handoffs_...)."""
    bad = []
    for i, case in cases("C-HAN-06", "06f"):
        if case["base"] == "L:" + slug:
            c, res = stub_case(case, tmp_path_factory)
            bad += stub_problems(case, c, res, tag("C-HAN-06", i, case))
            break
    else:
        pytest.fail(f"C-HAN-06: no 06f case for L:{slug} (0.7: L needs all seven slugs)")
    assert not bad, "\n".join(bad)


# ---- C-HAN-07 -------------------------------------------------------------------------------------------------------
def test_C_HAN_07_check_handoff_and_its_locked_tests_stay_byte_for_byte(tmp_path_factory):
    """@claim C-HAN-07 · (a) the sha256 of check_handoff.py and of the four locked test files equal the doc's pins
    (holds today, so it pairs with (b)); (b) the program on G2 with start arguments prints check = K0 and check_exit 0,
    on G1 check = L07b; B_f: with 05a's planted copy as the check script its check differs from K0 and the comparison
    says so."""
    (i, files), = cases("C-HAN-07", "07a")
    bad = [f"07a: {rel}: sha256 {sha_bytes(read_bytes(PLUGIN, rel))}; pinned {digest}"
           for rel, digest in files["expect"]["sha256"].items() if sha_bytes(read_bytes(PLUGIN, rel)) != digest]
    assert len(files["expect"]["sha256"]) == 5, "07a pins five files"
    bad += run_rows("C-HAN-07", "07b", tmp_path_factory)
    assert not bad, "\n".join(bad)


# ---- C-HAN-08 -------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("row", ROWS["C-HAN-08"])
def test_C_HAN_08_the_check_line_reads_by_the_guard_contract(row, tmp_path_factory):
    """@claim C-HAN-08 · `check` = the parsed line only when stdout is one line ending in a newline holding a JSON
    object (else null), and a pass needs check_exit 0 and check.ok true: a pretty-printed line, a trailing or leading
    extra line, an exit that disagrees with `ok` each refuse `check_failed` on G2 and print the named values when the
    program runs directly; the real checker's findings on an edited fixture or test reach guard.answer.check whole."""
    bad = run_rows("C-HAN-08", row, tmp_path_factory)
    assert not bad, "\n".join(bad)


# ---- C-HAN-09 -------------------------------------------------------------------------------------------------------
def test_C_HAN_09_todays_texts_labels_and_order_keep_working(tmp_path_factory):
    """@claim C-HAN-09 · (a) today's two argument refusals keep their texts and throw before any call (they hold
    today, so they pair with 09b); 09b: after anchor:start the labels and their order stay today's through two fix
    rounds and one blocked row with today's keys plus anchor and fixtures."""
    bad = run_rows("C-HAN-09", "09a", tmp_path_factory) + run_rows("C-HAN-09", "09b", tmp_path_factory)
    assert not bad, "\n".join(bad)


def test_C_HAN_09_returned_value_status_names_and_meta(tmp_path_factory):
    """@claim C-HAN-09 · (c) the value returned is an array, statuses stay the four names, meta.name stays
    execute-against-handoff (holds today), on a run whose row also carries 0.5's keys (red today)."""
    (i, case), = cases("C-HAN-09", "09c")
    bad = [] if meta_name(workflow_text()) == case["expect"]["meta_name"] else ["09c: meta.name changed"]
    bad += run_rows("C-HAN-09", "09c", tmp_path_factory)
    assert not bad, "\n".join(bad)


def test_C_HAN_09_implementer_failed_row_after_a_passing_guard(tmp_path_factory):
    """@claim C-HAN-09 · (d) 09d: implement:u1 answers null with no op: calls anchor:start, implement:u1,
    guard:impl:u1, then one implementer_failed row with keys {unit, status, anchor, fixtures}."""
    bad = run_rows("C-HAN-09", "09d", tmp_path_factory)
    assert not bad, "\n".join(bad)


# ---- C-HAN-10 -------------------------------------------------------------------------------------------------------
def sections(text):
    out, cur = [], None
    for line in text.split("\n"):
        if line.startswith("## "):
            cur = [line]
            out.append(cur)
        elif cur is not None:
            cur.append(line)
    return out


def fenced_blocks(lines):
    blocks, cur = [], None
    for line in lines:
        if line.lstrip().startswith("```"):
            if cur is None:
                cur = []
            else:
                blocks.append(cur)
                cur = None
        elif cur is not None:
            cur.append(line)
    return blocks


def part_problems(text, spec):
    """One part of C-HAN-10 on a SKILL.md text: the single section whose heading starts as named holds its words."""
    found = [s for s in sections(text) if s[0].startswith(spec["heading"])]
    if len(found) != 1:
        return [f"{spec['heading']}: {len(found)} sections start so; want one"]
    sec, p = found[0], []
    body = "\n".join(sec)
    p += [f"{spec['heading']}: no {w!r} (any case)" for w in spec.get("section_any_case", []) if w.lower() not in body.lower()]
    p += [f"{spec['heading']}: no {w!r}" for w in spec.get("section_words", []) if w not in body]
    if "workflow_block" in spec:
        blocks = [b for b in fenced_blocks(sec) if any("Workflow(" in x for x in b)]
        if not any(all(w in "\n".join(b) for w in spec["workflow_block"]) for b in blocks):
            p.append(f"{spec['heading']}: no Workflow call block holding {spec['workflow_block']}")
    if "table_row" in spec and not any(x.startswith("|") and all(w in x for w in spec["table_row"]) for x in sec):
        p.append(f"{spec['heading']}: no table row holding {spec['table_row']}")
    if "one_line" in spec and not any(all(w in x for w in spec["one_line"]) for x in sec):
        p.append(f"{spec['heading']}: no line holding {spec['one_line']}")
    if "line_prefix" in spec:
        lines = [x for x in sec if x.startswith(spec["line_prefix"])]
        if not any(all(w in x for w in spec["line_words"]) for x in lines):
            p.append(f"{spec['heading']}: no line starting {spec['line_prefix']!r} holds {spec['line_words']}")
    return p


def synthetic_skill(specs):
    """B_f: a SKILL.md text with the four headings and their words."""
    out = []
    for s in specs:
        out.append(s["heading"] + " (B_f)")
        out.append(" ".join(s.get("section_any_case", []) + s.get("section_words", [])))
        if "workflow_block" in s:
            out += ["```", "Workflow({ " + " ".join(s["workflow_block"]) + " })", "```"]
        if "table_row" in s:
            out.append("| " + " | ".join(s["table_row"]) + " |")
        if "one_line" in s:
            out.append(" ".join(s["one_line"]))
        if "line_prefix" in s:
            out.append(s["line_prefix"] + ": " + " ".join(s["line_words"]))
        out.append("")
    return "\n".join(out)


def cut(text, spec, word):
    """`word` removed from the part's own section (any case for a word the part reads in any case)."""
    out = []
    for s in sections(text):
        body = "\n".join(s[1:])
        if s[0].startswith(spec["heading"]):
            any_case = word in spec.get("section_any_case", [])
            body = re.sub(re.escape(word), "", body, flags=re.I) if any_case else body.replace(word, "")
        out.append(s[0] + "\n" + body)
    return "\n".join(out)


@pytest.mark.parametrize("row", ROWS["C-HAN-10"])
def test_C_HAN_10_skill_md_names_the_anchor(row, tmp_path_factory):
    """@claim C-HAN-10 · in SKILL.md the Input section holds anchor (any case), committed and legacy_handoff (10a);
    Step 2 holds legacy_handoff in its Workflow call block and a table row with anchor and failed_test_tamper (10b);
    Step 3 a line with anchor and sha256 (10c); the Blocked section's `failed_test_tamper` line holds anchor.commit
    (10d). B_f: a written text with the four headings reads green uncut and red with each word cut in turn."""
    specs = {c["name"]: c["expect"] for c in load("C-HAN-10")}
    spec = specs[row]
    text = synthetic_skill([specs[r] for r in ROWS["C-HAN-10"]])
    bad = [f"B_f uncut: {x}" for r in ROWS["C-HAN-10"] for x in part_problems(text, specs[r])]
    words = (spec.get("section_any_case", []) + spec.get("section_words", []) + spec.get("workflow_block", [])
             + spec.get("table_row", []) + spec.get("one_line", []) + spec.get("line_words", []))
    for w in words + ([spec["line_prefix"]] if "line_prefix" in spec else []):
        if not part_problems(cut(text, spec, w), spec):
            bad.append(f"B_f: {w!r} cut from {spec['heading']} still reads green")
    with open(SKILL, encoding="utf-8") as f:
        bad += [f"SKILL.md: {x}" for x in part_problems(f.read(), spec)]
    assert not bad, "\n".join(bad)


# ---- C-HAN-11 -------------------------------------------------------------------------------------------------------
def plant_write(prog):
    """A line that writes .anchor-cache in the repo (argv[1]), put where it runs: after any __future__ import, else
    first (a line after a closing sys.exit() would never run, and the B_f would prove nothing)."""
    lines = prog.split("\n")
    at = max([n + 1 for n, x in enumerate(lines) if x.startswith("from __future__ import")] or [0])
    line = "import os as _o, sys as _s; open(_o.path.join(_s.argv[1], '.anchor-cache'), 'w').write('x')"
    return "\n".join(lines[:at] + [line] + lines[at:])


@pytest.mark.parametrize("row", ["11a", "11b", "11c", "11d", "11f", "11h", "11i", "11j", "11k"])
def test_C_HAN_11_the_program_prints_its_nine_keys_from_git_and_bytes(row, tmp_path_factory):
    """@claim C-HAN-11 · run directly, cwd outside the repo: (a) start arguments print commit c2, the path, H2's three
    digests, descends null, version 2, check_exit 0, check K0, as json.dumps's one line; (b) after c3 with C = c2 and
    Q = P: commit c3, descends true; (c) GIT_DIR, GIT_WORK_TREE and GIT_INDEX_FILE naming a decoy change nothing;
    (d) four or six arguments exit 2 with empty stdout; (h) a missing repo folder still prints one line of nulls, exit 0;
    (i) a ref named `-` leaves descends null; (j) Q empty gives path "" and no digests; (k) a sparse index with a
    folded handoff folder gives nulls and writes nothing under .git; the repo's snapshot stays as it was."""
    bad = run_rows("C-HAN-11", row, tmp_path_factory)
    assert not bad, "\n".join(bad)


def test_C_HAN_11_the_program_only_reads_and_repeats_itself(tmp_path_factory):
    """@claim C-HAN-11 · (e) on one repo the snapshot (.git included) stays the same across (a) twice, (b) and (c), and
    the two (a) runs print the same bytes; B_f: the program with a planted write line changes the snapshot and the
    comparison sees it."""
    (i, case), = cases("C-HAN-11", "11e")
    prog = anchor_program()
    c = build(case, tmp_path_factory)
    runs = expand(case["args"]["runs"], c.map)
    before, outs, bad = snapshot(c.top), [], []
    for run in runs:
        code, out, err = run_program(prog, run["argv"], c.cwd, run["env"])
        outs.append(out)
        if code != 0 or parse_line(out, "11e")[1]:
            bad.append(f"11e: {run['argv'][3:]} exit {code}, stdout {out[:300]!r}, stderr {err[-300:]!r}")
    first, second = c.expect["same_bytes"]
    assert first != second and runs[first] == runs[second], "11e: same_bytes names two runs of (a), one argv and env"
    if outs[first] != outs[second]:
        bad.append(f"11e: two runs of (a) printed {outs[first]!r} and {outs[second]!r}")
    moved = snap_diff(before, snapshot(c.top))
    if moved:
        bad.append(f"11e: the program changed the repo at {moved}")
    run_program(plant_write(prog), runs[first]["argv"], c.cwd)
    seen = snap_diff(before, snapshot(c.top))
    if c.expect["planted_write"] not in seen:
        bad.append(f"11e B_f: the planted write left the snapshot comparison silent ({seen})")
    assert not bad, "\n".join(bad)


TIMEOUT_TOKEN = re.compile(r"(?<![\w.])300(?![\w.])")


def test_C_HAN_11_a_hung_check_script_ends_at_the_timeout(tmp_path_factory):
    """@claim C-HAN-11 · (g) a check script that outlives the program's timeout, the one standalone 300 of 0.2 cut to
    2 here (the script sleeps 6): check_exit null, check null, the other keys as (a). B_f: the same cut to None lets
    the sleeper finish and the comparison sees it; a program with no standalone 300 fails the row at once."""
    (i, case), = cases("C-HAN-11", "11g")
    prog = anchor_program()
    assert TIMEOUT_TOKEN.search(prog), "0.2 names a 300 s timeout and the program holds no standalone 300"
    c = build(case, tmp_path_factory)
    argv = expand(case["args"]["argv"], c.map)
    code, out, err = run_program(TIMEOUT_TOKEN.sub("2", prog), argv, c.cwd)
    bad = program_problems(c.expect, code, out, err, "11g")
    code, out, err = run_program(TIMEOUT_TOKEN.sub("None", prog), argv, c.cwd)
    obj, parse_bad = parse_line(out, "11g B_f")
    if parse_bad or not named_problems(obj, c.expect["named"], "11g B_f"):
        bad.append(f"11g B_f: with no timeout the sleeper still read as a timeout ({parse_bad or obj!r})")
    assert not bad, "\n".join(bad)
