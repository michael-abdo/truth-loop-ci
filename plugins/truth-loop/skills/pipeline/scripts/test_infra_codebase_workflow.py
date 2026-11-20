"""Workflow-lane tests for the Infra proof and Codebase phases of the pipeline workflow (PW).

Claims (docs/specs/infra-codebase-claims.md): C-INFRA-13 (a bad `infra` arg throws before any agent, phase or log
call), C-INFRA-14 (one Infra proof phase: probe, then drive, under the void rule), C-INFRA-15 (with neither new arg
the record equals today's), C-CODE-09 (a bad `codebase` arg throws first), C-CODE-10 (the optional build_branch
fast-forward adopt), C-CODE-11 (one Codebase phase: probe, then drive, under the void rule), C-CODE-12 (the phase
order spec, truth, infra-proof, codebase).

How a case runs (claims 0.4). The W-stub of test_truth_gate_workflow.py runs a workflow text under node with a stub
agent, phase and log. This module extends its answer table with one key per new label (the `nl` table:
infra-proof:probe, infra-proof:drive, codebase:probe, codebase:adopt, codebase:drive). An `nl` entry is an outcome
word, or {"outcome", "merge"} laid on that outcome's answer ($DROP deletes a key), or {"literal": answer}; a label
the table leaves out answers `miss` for a probe and `pass` otherwise. The B_o cases of C-INFRA-13 and C-CODE-09 lay
the bad arg on every live run of a truth table (a run whose base record holds calls and no throw). The live relay
of claims 0.4 (the B_o of C-CODE-10, C-CODE-11 and C-CODE-12) needs the built gates, git and the ledger, so this
module leaves it out.

Each case reads three texts: the workflow under test (red today where the claims mark it red), the test-only
sample (SAMPLE_PATCHES laid on the base text a142b02; it must read green) and the sample with each mutant that
lists the case planted (each must read red; a ParseError or another non-deliberate throw never counts as a kill).
A null oracle runs beside them: a swapped or blunted expectation must read red on the sample's record. Problems
come back with the SELF-CHECK lines first. node or git absent reads red, never a skip; a run past 60 s reads red,
never a retry. The base text's record stands in for the workflow's when their bytes are equal.

Override for the mutation sweep of a built workflow (claims 0.5): GATE_PHASE_WORKFLOW=<path to a copy>.
Run: python3 -m pytest -q plugins/truth-loop/skills/pipeline/scripts/test_infra_codebase_workflow.py
"""
import copy
import functools
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_gate_phase import FIX, TIMEOUT, WORKFLOW, fixture, read_text  # noqa: E402
from test_gate_phase_workflow import NOT_A_DELIBERATE_THROW, short, workflow_body  # noqa: E402
from test_gate_phase_r5_workflow import SCENARIO_FIELDS_R5, run_harness_r5  # noqa: E402
from test_truth_gate_workflow import (BASE_ARGS, BASE_TRUTH, HARNESS_TRUTH_JS, Stub, expand, patched,  # noqa: E402
                                      plant, runs_of, scenario)

PLUGIN = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
DOC = "docs/specs/infra-codebase-claims.md"
CLAIMS = ("C-INFRA-13", "C-INFRA-14", "C-INFRA-15", "C-CODE-09", "C-CODE-10", "C-CODE-11", "C-CODE-12")
PW0_COMMIT = "a142b02"
PW0_DIGEST = "10febf10adf2b4d594583d3570a7de162371a4aa8a20c4cf0b53d218331e439a"
PW0_NEWLINES = 272
CFG_DEFAULT = ".truth/pipeline.toml"
INFRA_TITLE = "Infra proof"
CODE_TITLE = "Codebase"
L_IP, L_ID = "infra-proof:probe", "infra-proof:drive"
L_CP, L_CA, L_CD = "codebase:probe", "codebase:adopt", "codebase:drive"
NEW_LABELS = (L_IP, L_ID, L_CP, L_CA, L_CD)
LOCAL_LOG = "infra-proof: runner: local, proofs: none; no row written"
INFRA_PREFIX = "pipeline: infra: "
CODE_PREFIX = "pipeline: codebase: "
RELAY_NAMES = ("process_exit", "ok", "exit", "slug", "stage", "mode", "skipped", "status", "row_id", "input_hash",
               "input_stamp", "resume", "error")
CG_EXTRA = ("verdict_before", "proof_ok", "commit_ok", "step", "token", "detail", "commit", "tree")
INFRA_EXTRA = ("phase", "gate", "tier", "runner", "kind", "proofs")
INFRA_NULLABLE = ("slug", "stage", "mode", "error", "gate", "tier", "runner", "kind", "proofs")
CODE_PROPS = frozenset(RELAY_NAMES + ("phase", "adopted") + CG_EXTRA)
TITLE_ORDER = ("Spec", "Spec inspection", "Dashboard match", "Truth", INFRA_TITLE, CODE_TITLE)
CYCLE = (None, "spec", "spec-inspection", "dashboard-match", "claim", "test", "review", "handoff", "infra-proof",
         "codebase")
NEW_ARGS = ("infra", "codebase")
REPO_W = "/srv/acme-repo"
WORKERS = max(1, min(8, os.cpu_count() or 1))
# the B_f mutant names each claim lists (backticks dropped); every one must name a mutant in its fixture
B_F = {
    "C-INFRA-13": ["the check moved after phase('Spec')", "tier: 'a' accepted"],
    "C-INFRA-14": ["the void rule skips the mode check", "the drive runs after a hit", "the entry drops proofs"],
    "C-INFRA-15": ["RELAY_SCHEMA gains a key", "four truth hits stop returning done(null) without infra"],
    "C-CODE-09": ["the agreement check dropped", "code_paths: [] accepted", "the check moved after phase('Spec')",
                  "tier: 'a' accepted", "config paths compared as raw strings"],
    "C-CODE-10": ["--allow-missing added", "no adopt after a hit", "the drive runs after an adopt failure",
                  "adopted: false read as adopted"],
    "C-CODE-11": ["the hit ignores proof_ok", "--timeout added to the command",
                  "the owned list drops the inspection report", "the void rule skips the mode check",
                  "commit and tree added on a skip"],
    "C-CODE-12": ["infra-proof placed before truth", "four truth hits end the run while codebase is present",
                  "codebase runs after an infra-proof stop", "codebase skipped when infra is absent"],
}


# ---- the texts: PW (under test), PW0 (the base text, digest-checked) and the test-only sample ---------------------
def git_exe():
    g = shutil.which("git")
    assert g is not None, "git absent from PATH: red, never a skip (claims 0.4)"
    return g


@functools.lru_cache(maxsize=None)
def pw0_bytes():
    try:
        p = subprocess.run([git_exe(), "-C", HERE, "show", f"{PW0_COMMIT}:./pipeline.workflow.js"],
                           capture_output=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        raise AssertionError(f"git show {PW0_COMMIT} passed {TIMEOUT} s: red, never a retry (claims 0.5)")
    assert p.returncode == 0, f"git show {PW0_COMMIT}:pipeline.workflow.js failed: {p.stderr[-400:]!r}"
    return p.stdout


def pw0_byte_problems(data):
    out = []
    got = hashlib.sha256(data).hexdigest()
    if got != PW0_DIGEST:
        out.append(f"the base text {PW0_COMMIT} has sha256 {got}, want {PW0_DIGEST}")
    lines = data.count(b"\n")
    if lines != PW0_NEWLINES:
        out.append(f"the base text {PW0_COMMIT} has {lines} newlines, want {PW0_NEWLINES}")
    return out


@functools.lru_cache(maxsize=None)
def pw0_text():
    data = pw0_bytes()
    problems = pw0_byte_problems(data)
    assert not problems, "SELF-CHECK: " + "; ".join(problems)
    return data.decode("utf-8")


def pw_text():
    return read_text(WORKFLOW)


@functools.lru_cache(maxsize=None)
def relay_whole_parts():
    t = pw0_text()
    m = re.search(r"const RELAY = `(.*?)`\n", t, re.S)
    w = re.search(r"const WHOLE = '([^'\\]*)'", t)
    assert m is not None and w is not None, "SELF-CHECK: RELAY or WHOLE not found in the base text"
    return m.group(1), w.group(1)


def relay_whole(repo):
    """`${RELAY}${WHOLE}` as the base text builds it for `repo` (the prompt prefix of every new call)."""
    relay, whole = relay_whole_parts()
    text = relay.replace("${A.repo}", repo)
    assert "${" not in text and "\\" not in text, "SELF-CHECK: RELAY holds a placeholder or escape this oracle skips"
    return text + whole


# ---- the oracles: the claims' formulas, written from the claims text ------------------------------------------------
SAFE = re.compile(r"[A-Za-z0-9_@%+=:,./-]+")


def sh(s):
    """SH(s) of claims 0.1: the bare text when it is all safe characters, else single-quoted."""
    return s if SAFE.fullmatch(s) else "'" + s.replace("'", "'\"'\"'") + "'"


def tok(e):
    """TOK(e) of claims 0.1: the text before the first colon, trimmed; 'unknown' for a non-string."""
    return e.split(":")[0].strip() if isinstance(e, str) else "unknown"


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def collapse(p):
    out = []
    for seg in p.split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            if out:
                out.pop()
            continue
        out.append(seg)
    return "/" + "/".join(out)


def S_of(args):
    sd = args["scripts_dir"]
    return sd if sd.startswith("/") else f"{args['repo']}/{sd}"


def cfg_of(d):
    return d["config_path"] if "config_path" in d else CFG_DEFAULT


def truth_paths(args):
    t, slug = args["truth"], args["slug"]
    return (t.get("facts_path", f"docs/specs/{slug}-review-facts.json"),
            t.get("handoff_path", f"docs/specs/{slug}-handoff.json"),
            t.get("map_path", f"docs/specs/{slug}-claims-map.json"))


def owned_of(args):
    return [f"docs/inspections/{args['slug']}-spec-inspection.md"] + (list(truth_paths(args)) if "truth" in args else [])


def cmd_infra(args, probe):
    ia = args["infra"]
    return (f"python3 -I {S_of(args)}/infra_gate.py drive{' --resume-only' if probe else ''} --repo {sh(args['repo'])}"
            f" --config {sh(cfg_of(ia))} --gate codebase --tier {ia['tier']}")


def cmd_code(args, probe):
    cb = args["codebase"]
    out = (f"python3 -I {S_of(args)}/codebase_gate.py drive{' --resume-only' if probe else ''}"
           f" --repo {sh(args['repo'])} --slug {args['slug']} --handoff {sh(cb['handoff_path'])}"
           f" --config {sh(cfg_of(cb))} --tier {cb['tier']}")
    out += "".join(f" --code-path {sh(p)}" for p in cb.get("code_paths", []))
    return out + "".join(f" --owned {sh(o)}" for o in owned_of(args))


def cmd_adopt(args):
    cb = args["codebase"]
    out = f"python3 -I {S_of(args)}/truth_gate.py adopt --root {sh(args['repo'])} --branch {sh(cb['build_branch'])}"
    if "truth" in args:
        out += f" --scripts-dir {sh(args['truth']['scripts_dir'])}"
    out += f" --scripts-dir {sh(S_of(args))}"
    return out + "".join(f" --protect {sh(d)}" for d in [args["spec"], *args["design"]])


def command_of(args, label):
    return {L_IP: lambda: cmd_infra(args, True), L_ID: lambda: cmd_infra(args, False),
            L_CP: lambda: cmd_code(args, True), L_CA: lambda: cmd_adopt(args),
            L_CD: lambda: cmd_code(args, False)}[label]()


def entry_infra(r):
    r = r if isinstance(r, dict) else {}
    return {"phase": "infra-proof", "row_id": r.get("row_id"), "status": r.get("status"),
            "skipped": r.get("skipped") is True, "error": r["error"] if isinstance(r.get("error"), str) else None,
            "proofs": r.get("proofs")}


def entry_code(r):
    r = r if isinstance(r, dict) else {}
    e = {"phase": "codebase", "row_id": r.get("row_id"), "status": r.get("status"),
         "skipped": r.get("skipped") is True, "error": r["error"] if isinstance(r.get("error"), str) else None}
    if is_num(r.get("row_id")):
        e["commit"] = r["commit"] if isinstance(r.get("commit"), str) else None
        e["tree"] = r["tree"] if isinstance(r.get("tree"), str) else None
    return e


VOID_INFRA = {"phase": "infra-proof", "row_id": None, "status": None, "skipped": False, "error": "no_driver_answer",
              "proofs": None}
VOID_CODE = {"phase": "codebase", "row_id": None, "status": None, "skipped": False, "error": "no_driver_answer"}


def adopt_failed(a):
    return {**VOID_CODE, "error": f"adopt_failed: {tok(a.get('error') if isinstance(a, dict) else None)}"}


# ---- a minimal JSON-schema reader (admission only: does this schema let this value through?) ----------------------
def type_ok(t, v):
    if t == "null":
        return v is None
    if t == "boolean":
        return isinstance(v, bool)
    if t == "integer":
        return (isinstance(v, int) and not isinstance(v, bool)) or (isinstance(v, float) and v.is_integer())
    if t == "number":
        return is_num(v)
    if t == "string":
        return isinstance(v, str)
    if t == "array":
        return isinstance(v, list)
    if t == "object":
        return isinstance(v, dict)
    return False


def validates(schema, v):
    if not isinstance(schema, dict):
        return False
    if "anyOf" in schema and not any(validates(s, v) for s in schema["anyOf"]):
        return False
    if "enum" in schema and not any(v == e and isinstance(v, bool) == isinstance(e, bool) for e in schema["enum"]):
        return False
    if "type" in schema:
        ts = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(type_ok(t, v) for t in ts):
            return False
    if isinstance(v, dict):
        props = schema.get("properties", {})
        if not isinstance(props, dict):
            return False
        if any(k not in v for k in schema.get("required", [])):
            return False
        extra = schema.get("additionalProperties", True)
        for k, x in v.items():
            if k in props:
                if not validates(props[k], x):
                    return False
            elif extra is False or (isinstance(extra, dict) and not validates(extra, x)):
                return False
    if isinstance(v, list) and "items" in schema and not all(validates(schema["items"], x) for x in v):
        return False
    return True


# ---- the W-stub extension: answers for the five new labels (claims 0.4) --------------------------------------------
NL_STATE_JS = r"""// the new labels (infra-proof:*, codebase:*) answer from the row's table sc.nl: an outcome word, or
// {outcome, merge} laid on that outcome's answer, or {literal}; a label the table leaves out answers miss (probe) or pass
const NL_LABELS = ['infra-proof:probe', 'infra-proof:drive', 'codebase:probe', 'codebase:adopt', 'codebase:drive']
const NL_TABLE = sc.nl || {}
const NL_COMMIT = 'c'.repeat(40); const NL_TREE = 'd'.repeat(40); const NL_HASH = 'a'.repeat(64)
function nlFlag(words, name) { const k = words.indexOf(name); return k >= 0 && k + 1 < words.length ? words[k + 1] : null }
function infraBase(outcome, mode, words) {
  const pf = (proof, verdict_before, row_id, status, skipped) => ({ proof, verdict_before, row_id, status, skipped })
  const o = { ok: true, exit: 0, phase: 'drive', mode, slug: 'widget', stage: 'infra:runner-a', gate: nlFlag(words, '--gate'), tier: nlFlag(words, '--tier'),
    runner: 'runner-a', kind: 'ci-hosted', proofs: [], row_id: null, status: null, skipped: false, error: null }
  const open2 = () => [pf('red-canary', 'unknown', null, null, false), pf('kill-shard', 'unknown', null, null, false)]
  if (outcome.startsWith('refuse:')) return Object.assign(o, { ok: false, exit: 2, slug: null, stage: null, runner: null, kind: null, proofs: null, error: outcome.slice(7) })
  if (outcome.startsWith('refuse-late:')) return Object.assign(o, { ok: false, exit: 2, proofs: open2(), error: outcome.slice(12) })
  if (outcome === 'local') return Object.assign(o, { runner: 'local', kind: 'local', stage: 'infra:local', proofs: [] })
  if (outcome === 'hit') return Object.assign(o, { skipped: true, proofs: [pf('red-canary', 'pass', null, null, true), pf('kill-shard', 'pass', null, null, true)] })
  if (outcome === 'miss') return Object.assign(o, { proofs: open2() })
  if (outcome === 'pass') return Object.assign(o, { proofs: [pf('red-canary', 'unknown', 1, 'pass', false), pf('kill-shard', 'unknown', 2, 'pass', false)], row_id: 2, status: 'pass' })
  if (outcome === 'fail') return mode === 'resume-only'
    ? Object.assign(o, { ok: false, exit: 1, proofs: open2(), error: 'ADAPTER_MISSING: ci/adapter-a.py' })
    : Object.assign(o, { ok: false, exit: 1, proofs: [pf('red-canary', 'unknown', 1, 'fail', false), pf('kill-shard', 'unknown', null, null, false)], row_id: 1, status: 'fail', error: 'PROOF_FAILED: red-canary' })
  return { process_exit: 2 }
}
function codeBase(outcome, mode, words) {
  if (outcome.startsWith('refuse:')) return { ok: false, exit: 2, phase: 'drive', error: outcome.slice(7) }
  const o = { ok: false, exit: 0, slug: nlFlag(words, '--slug'), stage: 'codebase', mode, skipped: false, status: null, row_id: null,
    input_hash: NL_HASH, inputs: [], checker: null, resume: { skip: false, reason: 'no gate yet', input_hash: NL_HASH }, report_bytes: null,
    verdict_before: 'pass', proof_ok: true, commit_ok: true, step: null, token: null, detail: null, commit: null, tree: null }
  if (mode !== 'checker') o.input_stamp = 'b'.repeat(64)
  if (outcome.startsWith('gp-refuse:')) return Object.assign(o, { exit: 2, input_hash: null, resume: null, verdict_before: null, proof_ok: false, commit_ok: false, error: outcome.slice(10) })
  if (outcome === 'hit') return Object.assign(o, { ok: true, skipped: true, resume: { skip: true, reason: 'latest gate passed on these inputs', input_hash: NL_HASH, gate_id: 1 } })
  if (outcome === 'miss') return o
  if (outcome === 'pass') return Object.assign(o, { ok: true, status: 'pass', row_id: 7, report_bytes: 3, checker: { exit: 0 }, detail: [], commit: NL_COMMIT, tree: NL_TREE })
  if (outcome === 'fail') return Object.assign(o, { exit: 1, status: 'fail', row_id: 8, report_bytes: 3, checker: { exit: 1 }, step: 'run', token: 'ID_NOT_GREEN', detail: ['tests/test_widget.py::test_two'], commit: NL_COMMIT, tree: NL_TREE })
  return { process_exit: 2 }
}
function nlAnswer(rec, text) {
  const spec = NL_TABLE[rec.label]
  const outcome = typeof spec === 'string' ? spec : spec !== null && typeof spec === 'object' && typeof spec.outcome === 'string' ? spec.outcome : rec.label.endsWith(':probe') ? 'miss' : 'pass'
  const cmd = text.slice(text.lastIndexOf('\n\n') + 2)
  const words = wordsOf(cmd)
  const mode = words.includes('--resume-only') ? 'resume-only' : 'checker'
  rec.nl_command = cmd; rec.nl_outcome = outcome
  const base = rec.label === 'codebase:adopt' ? { ok: true, exit: 0, phase: 'adopt', adopted: true }
    : rec.label.startsWith('infra-proof:') ? infraBase(outcome, mode, words) : codeBase(outcome, mode, words)
  return tgMerge(base, typeof spec === 'string' ? undefined : spec)
}
"""

NEW_BRANCH_JS = r"""  try { rec.opts = opts === undefined ? null : JSON.parse(JSON.stringify(opts)) } catch (e) { rec.opts = 'unserializable' }
  let answer
  if (NL_LABELS.includes(rec.label)) {
    rec.kind = 'nl'
    rec.key = rec.label
    answer = nlAnswer(rec, text)
    rec.nl_answer = answer === undefined ? null : JSON.parse(JSON.stringify(answer))
  } else if (tgs.length) {
"""

HARNESS_IC_JS = patched(HARNESS_TRUTH_JS, [
    ("let toInner = (v) => v\n", NL_STATE_JS + "let toInner = (v) => v\n"),
    ("  let answer\n  if (tgs.length) {\n", NEW_BRANCH_JS),
    ("ctx.args = sc.args_absent ? undefined : innerParse(JSON.stringify(sc.args))\n",
     "ctx.args = sc.args_absent ? undefined : innerParse(JSON.stringify(sc.args))\n"
     "for (const k of (sc.args_undefined || [])) if (ctx.args) ctx.args[k] = undefined\n")], "IC W-stub")


# ---- the test-only sample: SAMPLE_PATCHES laid on the base text (claims 0.5); never the build -----------------------
SAMPLE_ARGS_JS = r"""const HAS_INFRA = 'infra' in A
const HAS_CODE = 'codebase' in A
const IA = HAS_INFRA ? A.infra : null
const CB = HAS_CODE ? A.codebase : null
const isPlainIC = (v) => v !== null && typeof v === 'object' && !Array.isArray(v)
const goodPathIC = (p) => typeof p === 'string' && p.trim() !== '' && !p.startsWith('/') && !p.split('/').includes('..') && !/[\r\n]/.test(p)
const badInfra = (why) => { throw new Error(`pipeline: infra: ${why}`) }
const badCode = (why) => { throw new Error(`pipeline: codebase: ${why}`) }
const TIERS_IC = ['A', 'B', 'C']
const infraChecks = () => {
  if (!isPlainIC(IA)) badInfra('must be a plain object')
  for (const k of Object.keys(IA)) if (!['tier', 'config_path'].includes(k)) badInfra(`unknown key ${k}`)
  if (!TIERS_IC.includes(IA.tier)) badInfra('tier must be A, B or C')
  if ('config_path' in IA && !goodPathIC(IA.config_path)) badInfra('config_path must be a repo-relative path')
}
const codeChecks = () => {
  if (!isPlainIC(CB)) badCode('must be a plain object')
  for (const k of Object.keys(CB)) if (!['handoff_path', 'tier', 'config_path', 'code_paths', 'build_branch'].includes(k)) badCode(`unknown key ${k}`)
  if (!goodPathIC(CB.handoff_path)) badCode('handoff_path must be a repo-relative path')
  if (!TIERS_IC.includes(CB.tier)) badCode('tier must be A, B or C')
  if ('config_path' in CB && !goodPathIC(CB.config_path)) badCode('config_path must be a repo-relative path')
  if ('code_paths' in CB && !(Array.isArray(CB.code_paths) && CB.code_paths.length && CB.code_paths.every(goodPathIC))) badCode('code_paths must be a non-empty list of repo-relative paths')
  if ('build_branch' in CB && !(typeof CB.build_branch === 'string' && CB.build_branch.trim() !== '' && !/[\r\n]/.test(CB.build_branch) && !CB.build_branch.startsWith('/') && !CB.build_branch.split('/').includes('..'))) badCode('build_branch must be a branch name')
  if (HAS_INFRA) {
    if (CB.tier !== IA.tier) badCode(`tier ${CB.tier} differs from the infra tier ${IA.tier}`)
    const ci = 'config_path' in IA ? IA.config_path : '.truth/pipeline.toml'
    const cc = 'config_path' in CB ? CB.config_path : '.truth/pipeline.toml'
    if (collapse(`${A.repo}/${cc}`) !== collapse(`${A.repo}/${ci}`)) badCode('config_path names another file than the infra config_path')
  }
}
if (HAS_INFRA) infraChecks()
if (HAS_CODE) codeChecks()
"""

SAMPLE_PHASES_JS = r"""const INFRA_SCHEMA = { type: 'object', properties: Object.assign({}, RELAY_SCHEMA.properties, {
  slug: { type: ['string', 'null'] }, stage: { type: ['string', 'null'] }, mode: { type: ['string', 'null'] }, error: { type: ['string', 'null'] },
  phase: { type: 'string' }, gate: { type: ['string', 'null'] }, tier: { type: ['string', 'null'] }, runner: { type: ['string', 'null'] },
  kind: { type: ['string', 'null'] }, proofs: { type: ['array', 'null'] } }), required: ['process_exit'] }
const CODE_SCHEMA = { type: 'object', properties: Object.assign({}, RELAY_SCHEMA.properties, {
  resume: { type: ['object', 'null'] }, phase: { type: 'string' }, adopted: { type: 'boolean' },
  verdict_before: { type: ['string', 'null'] }, proof_ok: { type: 'boolean' }, commit_ok: { type: 'boolean' },
  step: { type: ['string', 'null'] }, token: { type: ['string', 'null'] }, detail: { type: ['array', 'null'] },
  commit: { type: ['string', 'null'] }, tree: { type: ['string', 'null'] } }), required: ['process_exit'] }
const shq = (s) => (/^[A-Za-z0-9_@%+=:,./-]+$/.test(s) ? s : `'${s.split("'").join(`'"'"'`)}'`)
const tokq = (e) => (typeof e === 'string' ? e.split(':')[0].trim() : 'unknown')
const nlv = (v) => (v === undefined ? null : v)
const CFG_I = HAS_INFRA && 'config_path' in IA ? IA.config_path : '.truth/pipeline.toml'
const CFG_C = HAS_CODE && 'config_path' in CB ? CB.config_path : '.truth/pipeline.toml'
const BBQ = HAS_CODE && 'build_branch' in CB ? CB.build_branch : null
const cmdI = (probe) => `python3 -I ${S}/infra_gate.py drive${probe ? ' --resume-only' : ''} --repo ${shq(A.repo)} --config ${shq(CFG_I)} --gate codebase --tier ${IA.tier}`
const OWNED_IC = () => [`docs/inspections/${A.slug}-spec-inspection.md`, ...(HAS_TRUTH ? [TP.facts, TP.handoff, TP.map] : [])]
const cmdC = (probe) => `python3 -I ${S}/codebase_gate.py drive${probe ? ' --resume-only' : ''} --repo ${shq(A.repo)} --slug ${A.slug} --handoff ${shq(CB.handoff_path)} --config ${shq(CFG_C)} --tier ${CB.tier}` + (CB.code_paths || []).map((p) => ` --code-path ${shq(p)}`).join('') + OWNED_IC().map((o) => ` --owned ${shq(o)}`).join('')
const adoptCmd = () => `python3 -I ${S}/truth_gate.py adopt --root ${shq(A.repo)} --branch ${shq(BBQ)}` + (HAS_TRUTH ? ` --scripts-dir ${shq(T.scripts_dir)}` : '') + ` --scripts-dir ${shq(S)}` + [A.spec, ...A.design].map((d) => ` --protect ${shq(d)}`).join('')
const callI = (label, cmd) => agent(`${RELAY}${WHOLE}\n\n${cmd}`, { label, phase: 'Infra proof', model: 'sonnet', effort: 'low', schema: INFRA_SCHEMA })
const callC = (label, cmd) => agent(`${RELAY}${WHOLE}\n\n${cmd}`, { label, phase: 'Codebase', model: 'sonnet', effort: 'low', schema: CODE_SCHEMA })
const keepI = (r) => { phases.push({ phase: 'infra-proof', row_id: nlv(r.row_id), status: nlv(r.status), skipped: r.skipped === true, error: typeof r.error === 'string' ? r.error : null, proofs: nlv(r.proofs) }); if (r.kind === 'local') log('infra-proof: runner: local, proofs: none; no row written') }
const stopI = () => { phases.push({ phase: 'infra-proof', row_id: null, status: null, skipped: false, error: 'no_driver_answer', proofs: null }); return done('infra-proof') }
const voidI = (r, mode, pr) => {
  if (r === null || typeof r !== 'object' || Array.isArray(r) || !('exit' in r) || r.exit !== r.process_exit) return true
  if (r.phase !== 'drive') return true
  if (r.mode !== mode && !(r.mode === null && r.exit === 2)) return true
  if (![0, 1, 2].includes(r.exit)) return true
  if (r.exit === 0 || r.exit === 1) {
    if (typeof r.slug !== 'string') return true
    if (typeof r.stage !== 'string' || !r.stage.startsWith('infra:')) return true
    if (!Array.isArray(r.proofs)) return true
    if (r.tier !== IA.tier) return true
    if (r.gate !== 'codebase') return true
  }
  if (pr !== null && (r.slug !== pr.slug || r.stage !== pr.stage)) return true
  return false
}
const infraPhase = async () => {
  phase('Infra proof')
  const pr = await callI('infra-proof:probe', cmdI(true))
  if (voidI(pr, 'resume-only', null)) return stopI()
  if (pr.exit !== 0) { keepI(pr); return done('infra-proof') }
  if (pr.skipped === true || (Array.isArray(pr.proofs) && pr.proofs.length === 0)) { keepI(pr); return done(null) }
  const dr = await callI('infra-proof:drive', cmdI(false))
  if (voidI(dr, 'checker', pr)) return stopI()
  keepI(dr)
  return done(dr.exit === 0 ? null : 'infra-proof')
}
const entryC = (r) => { const e = { phase: 'codebase', row_id: nlv(r.row_id), status: nlv(r.status), skipped: r.skipped === true, error: typeof r.error === 'string' ? r.error : null }; if (typeof r.row_id === 'number') { e.commit = typeof r.commit === 'string' ? r.commit : null; e.tree = typeof r.tree === 'string' ? r.tree : null } return e }
const keepC = (r) => { phases.push(entryC(r)) }
const stopC = (error) => { phases.push({ phase: 'codebase', row_id: null, status: null, skipped: false, error }); return done('codebase') }
const isObjIC = (v) => v !== null && typeof v === 'object' && !Array.isArray(v)
const gpHit = (r) => r.skipped === true && r.ok === true && isObjIC(r.resume) && r.resume.skip === true
const gpMiss = (r) => r.skipped === false && r.ok === false && isObjIC(r.resume) && r.resume.skip === false
const hitC = (r) => gpHit(r) && r.proof_ok === true && r.commit_ok === true
const voidC = (r, mode) => {
  if (!isObjIC(r) || !('exit' in r) || r.exit !== r.process_exit) return true
  if (r.phase === 'drive' && r.exit !== 2) return true
  if (r.phase !== 'drive' && (r.slug !== A.slug || r.stage !== 'codebase' || r.mode !== mode)) return true
  if (mode === 'resume-only' ? ![0, 2].includes(r.exit) : ![0, 1, 2].includes(r.exit)) return true
  if (mode === 'resume-only' && r.exit === 0 && !gpHit(r) && !gpMiss(r)) return true
  return false
}
const voidAdopt = (r) => !isObjIC(r) || r.phase !== 'adopt' || !('exit' in r) || r.exit !== r.process_exit || (r.exit === 0 && r.adopted !== true)
const codePhase = async () => {
  phase('Codebase')
  const pr = await callC('codebase:probe', cmdC(true))
  if (voidC(pr, 'resume-only')) return stopC('no_driver_answer')
  if (pr.exit === 2) { keepC(pr); return done('codebase') }
  if (BBQ !== null) {
    const ad = await callC('codebase:adopt', adoptCmd())
    if (voidAdopt(ad)) return stopC('no_driver_answer')
    if (ad.exit !== 0) return stopC(`adopt_failed: ${tokq(ad.error)}`)
  } else if (hitC(pr)) { keepC(pr); return done(null) }
  const dr = await callC('codebase:drive', cmdC(false))
  if (voidC(dr, 'checker')) return stopC('no_driver_answer')
  keepC(dr)
  return done(dr.exit === 0 ? null : 'codebase')
}
const newPhases = async () => {
  if (HAS_INFRA) {
    const si = await infraPhase()
    if (si.stopped_at !== null) return si
  }
  return HAS_CODE ? await codePhase() : done(null)
}
const rest = async (t) => (t.stopped_at !== null || (!HAS_INFRA && !HAS_CODE) ? t : await newPhases())
"""

SAMPLE_PATCHES = [
    ("const VERDICT_SCHEMA = ", SAMPLE_ARGS_JS + "const VERDICT_SCHEMA = "),
    ("phase('Spec')\n", SAMPLE_PHASES_JS + "phase('Spec')\n"),
    ("  return HAS_TRUTH ? await truthPhases() : done(null)\n",
     "  return await rest(HAS_TRUTH ? await truthPhases() : done(null))\n"),
    ("if (r3.exit !== 0 || !HAS_TRUTH) return done(r3.exit === 0 ? null : 'dashboard-match')\nreturn await truthPhases()",
     "if (r3.exit !== 0) return done('dashboard-match')\nreturn await rest(HAS_TRUTH ? await truthPhases() : done(null))"),
]


@functools.lru_cache(maxsize=None)
def sample_text():
    return patched(pw0_text(), SAMPLE_PATCHES, "IC sample")


# ---- the runner: one W-stub run per (text, scenario); runs fan out on a small pool ----------------------------------
RUN_FIELDS = SCENARIO_FIELDS_R5 - {"name", "why", "today", "red_reason", "expect", "carries", "check"}


class StubIC:
    """The W-stub of test_truth_gate_workflow.py (its Stub asserts node: node absent reads red, never a skip), its
    harness swapped for HARNESS_IC_JS; the native truth harness and the round-5 gate runner sit beside it for the
    C-INFRA-15 tables. Runs are cached by (harness, text digest, scenario) unless a caller opts out."""

    def __init__(self, tmp):
        self.st = Stub(tmp)
        self.st.harness.write_text(HARNESS_IC_JS, encoding="utf-8")
        self.truth_harness = tmp / "harness-truth.cjs"
        self.truth_harness.write_text(HARNESS_TRUTH_JS, encoding="utf-8")
        self.node, self.dir = self.st.node, tmp
        self.gate_dir = tmp / "gate"
        self.gate_dir.mkdir()
        self.lock = threading.Lock()
        self.cache, self.bodies, self.n, self.table_memo = {}, {}, 0, {}
        self.pool = ThreadPoolExecutor(max_workers=WORKERS)

    def body(self, text):
        d = hashlib.sha256(text.encode("utf-8")).hexdigest()
        with self.lock:
            path = self.bodies.get(d)
            if path is None:
                path = self.dir / f"body-{d[:20]}.js"
                path.write_text(workflow_body(text), encoding="utf-8")
                self.bodies[d] = path
        return d, path

    def next_n(self):
        with self.lock:
            self.n += 1
            return self.n

    def cached(self, key, make, use_cache=True):
        if use_cache:
            with self.lock:
                hit = self.cache.get(key)
            if hit is not None:
                return json.loads(hit)
        out = make()
        if use_cache:
            with self.lock:
                out = self.cache.setdefault(key, out)
        return json.loads(out)

    def run_sc(self, sc, text, native=False, use_cache=True):
        """One W-stub run of `text` on the scenario `sc` (the IC harness, or the native truth harness)."""
        d, body = self.body(text)
        blob = json.dumps(sc)
        harness = self.truth_harness if native else self.st.harness

        def make():
            p = self.dir / f"scenario-ic-{self.next_n()}.json"
            p.write_text(blob, encoding="utf-8")
            try:
                r = subprocess.run([self.node, str(harness), str(body), str(p)], cwd=str(self.dir),
                                   capture_output=True, text=True, timeout=TIMEOUT)
            except subprocess.TimeoutExpired:
                raise AssertionError(f"a W-stub run passed {TIMEOUT} s: red, never a retry (claims 0.5)") from None
            finally:
                p.unlink(missing_ok=True)
            assert r.returncode == 0, f"the W-stub itself failed (exit {r.returncode}): {r.stderr[-2000:]}"
            return r.stdout

        return self.cached(("truth" if native else "ic", d, blob), make, use_cache)

    def run_gate(self, base_args, scen, text, native=False, use_cache=True):
        """One round-5 gate-phase run (run_harness_r5) of a gate table scenario: its own harness, or HARNESS_IC_JS."""
        d, _ = self.body(text)
        run = {k: copy.deepcopy(scen[k]) for k in sorted(scen) if k in RUN_FIELDS}
        key = ("gate-r5" if native else "gate-ic", d, json.dumps([base_args, run], sort_keys=True))

        def make():
            label = f"g{self.next_n()}"
            try:
                rec = run_harness_r5(self.gate_dir, base_args, {**run, "name": scen.get("name", "?"), "expect": {}},
                                     text, label, harness=None if native else HARNESS_IC_JS)[0]
            except subprocess.TimeoutExpired:
                raise AssertionError(f"a gate-phase stub run passed {TIMEOUT} s: red, never a retry (claims 0.5)") from None
            finally:
                shutil.rmtree(self.gate_dir / f"r5-{label}", ignore_errors=True)
            return json.dumps(rec)

        return self.cached(key, make, use_cache)

    def map(self, fn, items):
        """Fan out at the top level only (a job that maps again would wait on its own pool)."""
        return list(self.pool.map(fn, items))

    def close(self):
        self.pool.shutdown(wait=True)


@pytest.fixture(scope="module")
def ic(tmp_path_factory):
    runner = StubIC(tmp_path_factory.mktemp("ic"))
    yield runner
    runner.close()


# ---- records: what a case reads -------------------------------------------------------------------------------------
CALL_KEYS = ("label", "prompt", "phase", "model", "effort", "schema", "opts")  # PW against PW0, both under HARNESS_IC_JS
TRUTH_KEYS = ("label", "prompt", "phase", "model", "effort", "schema", "answer")  # HARNESS_IC_JS against the truth one
GATE_KEYS = ("label", "prompt", "phase", "model", "answer")  # HARNESS_IC_JS against the round-5 gate harness


def record(rec, keys=CALL_KEYS):
    """C-INFRA-15's fields: the agent calls (label, prompt, options, schema), the phase calls, the logs, the throw (or
    none) and the returned value; never workflow_calls or meta."""
    return {"calls": [{k: c.get(k) for k in keys} for c in rec.get("calls", [])], "phases": rec.get("phases"),
            "logs": rec.get("logs"), "threw": rec.get("threw"), "threw_name": rec.get("threw_name"),
            "returned": rec.get("returned"), "returned_type": rec.get("returned_type")}


def first_diff(a, b, path="record"):
    """The first place two JSON values differ, or None."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k not in a or k not in b:
                return (f"{path}.{k}: {'absent' if k not in a else short(a[k], 160)} vs "
                        f"{'absent' if k not in b else short(b[k], 160)}")
            d = first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list) and isinstance(b, list):
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None if len(a) == len(b) else f"{path}: {len(a)} items vs {len(b)}"
    if is_num(a) and is_num(b):
        return None if a == b else f"{path}: {a!r} vs {b!r}"
    if type(a) is not type(b) or a != b:
        return f"{path}: {short(a, 160)} vs {short(b, 160)}"
    return None


def ret_of(rec):
    r = rec.get("returned")
    return r if isinstance(r, dict) else {}


def throw_problems(rec, exp):
    """C-INFRA-13 / C-CODE-09: `threw` starts with the prefix and names a bad key (a case with two bad keys accepts
    either name), the throw is deliberate, and the stub's own logs hold no call, phase, log or workflow call."""
    pre, keys = exp["prefix"], exp["keys"]
    t, name = rec.get("threw"), rec.get("threw_name")
    out = []
    if not isinstance(t, str) or not t.startswith(pre):
        out.append(f"no throw that starts {pre!r} (threw {short(t, 160)}, {name})")
    elif keys and not any(re.search(rf"(?<![A-Za-z0-9_]){re.escape(k)}(?![A-Za-z0-9_])", t[len(pre):]) for k in keys):
        out.append(f"the message names none of {keys}: {short(t, 160)}")
    if t is not None and name in NOT_A_DELIBERATE_THROW:
        out.append(f"threw_name {name!r} is an engine error, never a deliberate throw")
    for field in ("calls", "phases", "logs", "workflow_calls"):
        v = rec.get(field)
        if v:
            shown = [c.get("label") for c in v if isinstance(c, dict)] if field == "calls" else v
            out.append(f"{len(v)} {field} before the throw: {short(shown, 200)}")
    return out


def no_throw_problems(rec, exp):
    out = []
    if rec.get("threw") is not None or rec.get("threw_name") is not None:
        out.append(f"a control threw {short(rec.get('threw'), 160)} ({rec.get('threw_name')})")
    if exp.get("spec_in_phases") and "Spec" not in (rec.get("phases") or []):
        out.append(f"'Spec' is not among the phase calls {short(rec.get('phases'), 200)}")
    return out


# ---- the schema checks (C-INFRA-14, C-CODE-11) ----------------------------------------------------------------------
PROBES = (None, True, False, 0, 1, 1.5, "x", "", [], {})
PROOF_SAMPLE = {"proof": "red-canary", "verdict_before": "unknown", "row_id": None, "status": None, "skipped": False}
CODE_ADMITS = {"resume": ({}, None), "verdict_before": ("x", None), "step": ("x", None), "token": ("x", None),
               "commit": ("x", None), "tree": ("x", None), "proof_ok": (True, False), "commit_ok": (True, False),
               "adopted": (True, False), "detail": ([], None)}


def props_of(s):
    p = s.get("properties") if isinstance(s, dict) else None
    return p if isinstance(p, dict) else {}


def relay_props(base):
    """RELAY_SCHEMA's properties as the base run's own gate relay calls carry them: the oracle for 'every other
    RELAY_SCHEMA name keeps its RELAY_SCHEMA type'. None when no call carries exactly the RELAY names."""
    for c in base.get("calls", []):
        p = props_of(c.get("schema"))
        if str(c.get("label", "")).startswith("gate:") and set(p) == set(RELAY_NAMES):
            return p
    return None


def infra_schema_problems(s):
    if not isinstance(s, dict):
        return [f"the schema is not an object: {short(s, 120)}"]
    out = []
    if s.get("required") != ["process_exit"]:
        out.append(f"schema required {s.get('required')!r}, not exactly ['process_exit']")
    p = props_of(s)
    miss = [n for n in RELAY_NAMES + INFRA_EXTRA if n not in p]
    if miss:
        out.append(f"schema properties lack {miss}")
    for n in INFRA_NULLABLE:
        if n in p and not validates(p[n], None):
            out.append(f"schema: {n} does not admit null")
    for v in ([], [PROOF_SAMPLE]):
        if "proofs" in p and not validates(p["proofs"], v):
            out.append(f"schema: proofs does not admit {short(v, 80)}")
    return out


def code_schema_problems(s, rt):
    if not isinstance(s, dict):
        return [f"the schema is not an object: {short(s, 120)}"]
    out = []
    if s.get("type") != "object":
        out.append(f"schema type {s.get('type')!r}, not 'object'")
    if s.get("required") != ["process_exit"]:
        out.append(f"schema required {s.get('required')!r}, not exactly ['process_exit']")
    p = props_of(s)
    extra, miss = sorted(set(p) - set(CODE_PROPS)), sorted(set(CODE_PROPS) - set(p))
    if extra or miss:
        out.append(f"schema properties: extra {extra}, missing {miss}")
    for n, vs in CODE_ADMITS.items():
        for v in vs:
            if n in p and not validates(p[n], v):
                out.append(f"schema: {n} does not admit {v!r}")
    if rt is None:
        out.append("SELF-CHECK: no gate call of the base run carries RELAY_SCHEMA to read its types from")
        return out
    for n in RELAY_NAMES:
        if n != "resume" and n in p:
            got, want = [validates(p[n], v) for v in PROBES], [validates(rt[n], v) for v in PROBES]
            if got != want:
                out.append(f"schema: {n} admits {got} over {list(PROBES)!r}; RELAY_SCHEMA's {n} admits {want}")
    return out


# ---- the fixtures: fixtures/known-bad/<claim>.workflow.json (claims 0.5) ---------------------------------------------
FX_KEYS = {"claim", "lane", "doc", "why", "cases", "mutants"}
FX_EXTRA = {"C-INFRA-13": {"live_tables", "live_arg"}, "C-CODE-09": {"live_tables", "live_arg"},
            "C-INFRA-15": {"tables", "covered", "excluded", "table_mutants"},
            "C-CODE-11": {"schema_cases", "schema_mutants"}}
CASE_KEYS = {"why", "today", "setup", "base_stop", "expect"}
MUTANT_KEYS = {"name", "bf", "why", "plant", "cases"}
SETUP_FIELDS = {"with_truth", "args_patch", "args_undefined", "truth_patch", "truth_drop", "outcomes", "answers",
                "verdict", "tg", "child", "nl"}
FLOW_KEYS = {"labels", "titles", "entries", "stopped_at", "local_log"}


@functools.lru_cache(maxsize=None)
def _load_fx(cid):
    try:
        return fixture(f"{cid}.workflow")
    except (OSError, ValueError):
        return None


def load_fx(cid):
    fx = _load_fx(cid)
    assert isinstance(fx, dict), f"fixture {cid}.workflow.json missing or unreadable: red (claims 0.5)"
    return copy.deepcopy(fx)


def case_params(cid):
    fx = _load_fx(cid)
    cases = fx.get("cases") if isinstance(fx, dict) else None
    if not isinstance(cases, dict) or not cases:
        return [pytest.param(None, id="fixture-missing")]
    return [pytest.param(k, id=k) for k in cases]


def case_row(name, setup, with_new=True):
    """A row of the truth W-stub table (scenario() of test_truth_gate_workflow.py) for a case's setup; without
    `with_new` the new args (infra, codebase) are left out: the base run every new call is laid on."""
    unknown = set(setup) - SETUP_FIELDS
    assert not unknown, f"SELF-CHECK: case {name}: unknown setup fields {sorted(unknown)} change nothing"
    row = {"name": name}
    if not setup.get("with_truth"):
        row["no_truth"] = True
    for k in ("truth_patch", "truth_drop", "outcomes", "answers", "verdict", "tg", "child"):
        if k in setup:
            row[k] = copy.deepcopy(setup[k])
    ap = copy.deepcopy(setup.get("args_patch", {}))
    if not with_new:
        ap = {k: v for k, v in ap.items() if k not in NEW_ARGS}
    if ap:
        row["args_patch"] = ap
    return row


def case_sc(name, setup, with_new=True):
    sc, ctx = scenario(case_row(name, setup, with_new), REPO_W)
    sc["nl"] = expand(copy.deepcopy(setup.get("nl", {})), REPO_W) if with_new else {}
    und = [k for k in setup.get("args_undefined", []) if with_new or k not in NEW_ARGS]
    if und:
        sc["args_undefined"] = und
    return sc, ctx["args"]


# ---- the flow check (C-INFRA-14, C-CODE-10, C-CODE-11, C-CODE-12, the C-INFRA-15 pair) -------------------------------
CLAIM_FLOW = {
    "C-INFRA-14": {"own": (L_IP, L_ID), "schema": "infra", "keys": True, "base_schemas": True, "entries": "exact",
                   "local_log": True},
    "C-CODE-10": {"own": (L_CA,), "schema": "code", "one_schema": True, "entries": "exact"},
    "C-CODE-11": {"own": (L_CP, L_CD), "schema": "code", "keys": True, "base_schemas": True, "one_schema": True,
                  "entries": "exact"},
    "C-CODE-12": {"own": (), "entries": "phase"},
    "C-INFRA-15": {"own": (), "entries": None},
}


def last_answers(rec):
    out = {}
    for c in rec.get("calls", []):
        if c.get("label") in NEW_LABELS:
            out[c["label"]] = c.get("nl_answer")
    return out


def want_entries(specs, rec):
    """The expected new `phases` entries: a phase name (C-CODE-12), or the oracle's entry from the stub answer a label
    got ({"from": label}), the void entry ({"void": "infra" | "codebase"}), the adopt failure ({"adopt_failed": true})
    or a literal ({"literal": entry})."""
    ans, out, probs = last_answers(rec), [], []
    for e in specs:
        if isinstance(e, str):
            out.append(e)
        elif "from" in e:
            if e["from"] not in ans:
                probs.append(f"the expected entry reads the {e['from']} answer, but no {e['from']} call ran")
                out.append({"missing": e["from"]})
            else:
                out.append((entry_infra if e["from"].startswith("infra-proof:") else entry_code)(ans[e["from"]]))
        elif "void" in e:
            out.append(copy.deepcopy(VOID_INFRA if e["void"] == "infra" else VOID_CODE))
        elif e.get("adopt_failed") is True:
            if L_CA not in ans:
                probs.append(f"the expected entry reads the {L_CA} answer, but no {L_CA} call ran")
                out.append({"missing": L_CA})
            else:
                out.append(adopt_failed(ans[L_CA]))
        elif "literal" in e:
            out.append(copy.deepcopy(e["literal"]))
        else:
            raise AssertionError(f"SELF-CHECK: entry form {e!r} unknown")
    return out, probs


def flow_problems(rec, base, exp, args, claim):
    """The new calls laid on the base run (the same args less the new ones, on PW0): the base calls unchanged, the new
    labels, the phase calls, each own call's prompt, options and schema, the new entries and stopped_at."""
    cf = CLAIM_FLOW[claim]
    out = []

    def add(m):
        if m not in out:
            out.append(m)

    if rec.get("threw") is not None or rec.get("threw_name") is not None:
        return [f"threw {short(rec.get('threw'), 200)} ({rec.get('threw_name')}): no flow to read"]
    bc, rc = base.get("calls", []), rec.get("calls", [])

    def sig(c):
        return (c.get("label"), c.get("phase")) + ((json.dumps(c.get("schema"), sort_keys=True),) if cf.get("base_schemas") else ())

    if [sig(c) for c in bc] != [sig(c) for c in rc[:len(bc)]]:
        i = next((i for i, (x, y) in enumerate(zip(bc, rc)) if sig(x) != sig(y)), min(len(bc), len(rc)))
        add(f"the calls before the new phases differ from the base run at call {i}: "
            f"{short(sig(bc[i]) if i < len(bc) else None, 200)} vs {short(sig(rc[i]) if i < len(rc) else None, 200)}")
    new = rc[len(bc):]
    labels = [c.get("label") for c in new]
    if labels != exp["labels"]:
        add(f"new calls {labels}, want {exp['labels']}")
    want_t = (base.get("phases") or []) + exp["titles"]
    if (rec.get("phases") or []) != want_t:
        add(f"phase calls {rec.get('phases')}, want {want_t}")
    prefix = relay_whole(REPO_W)
    for c in new:
        lab = c.get("label")
        if lab not in cf["own"]:
            continue
        title = INFRA_TITLE if lab.startswith("infra-proof:") else CODE_TITLE
        prompt = c.get("prompt") if isinstance(c.get("prompt"), str) else ""
        want_cmd = command_of(args, lab)
        if not prompt.startswith(prefix + "\n\n"):
            add(f"{lab}: the prompt does not start with RELAY + WHOLE and two newlines")
        elif prompt[len(prefix) + 2:] != want_cmd:
            add(f"{lab}: command {short(prompt[len(prefix) + 2:], 400)}, want {short(want_cmd, 400)}")
        if c.get("phase") != title:
            add(f"{lab}: runs under the phase {c.get('phase')!r}, want {title!r}")
        o = c.get("opts") if isinstance(c.get("opts"), dict) else {}
        for k, v in (("label", lab), ("phase", title), ("model", "sonnet"), ("effort", "low")):
            if o.get(k) != v:
                add(f"{lab}: option {k} {o.get(k)!r}, want {v!r}")
        sp = (infra_schema_problems(c.get("schema")) if cf.get("schema") == "infra"
              else code_schema_problems(c.get("schema"), relay_props(base)) if cf.get("schema") == "code" else [])
        for p in sp:
            add(p if p.startswith("SELF-CHECK") else f"{lab}: {p}")
    if cf.get("one_schema"):
        ss = {json.dumps(c.get("schema"), sort_keys=True) for c in new if str(c.get("label")).startswith("codebase:")}
        if len(ss) > 1:
            add(f"the codebase calls carry {len(ss)} different schemas, want one")
    mode = cf.get("entries")
    if mode is not None and "entries" in exp:
        bp = ret_of(base).get("phases") or []
        rp = ret_of(rec).get("phases") or []
        if rp[:len(bp)] != bp:
            add(f"returned phases do not start with the base run's entries: {short(rp, 300)}")
        got = rp[len(bp):]
        want, wp = want_entries(exp["entries"], rec)
        for p in wp:
            add(p)
        if mode == "phase":
            got = [e.get("phase") if isinstance(e, dict) else e for e in got]
        if got != want:
            add(f"new entries {short(got, 500)}, want {short(want, 500)}")
    rs = ret_of(rec).get("stopped_at", "absent")
    if rs != exp["stopped_at"]:
        add(f"stopped_at {rs!r}, want {exp['stopped_at']!r}")
    if cf.get("keys"):
        if sorted(ret_of(rec)) != sorted(ret_of(base)):
            add(f"returned keys {sorted(ret_of(rec))}, the base run's {sorted(ret_of(base))}")
        mk = ret_of(rec).get("models")
        if not isinstance(mk, dict) or set(mk) != {"inspector", "author"}:
            add(f"models keys {sorted(mk) if isinstance(mk, dict) else mk!r}, want exactly author and inspector")
    if cf.get("local_log"):
        n = (rec.get("logs") or []).count(LOCAL_LOG)
        if n != exp.get("local_log", 0):
            add(f"the local runner log line shows {n} times, want {exp.get('local_log', 0)}")
    return out


def case_problems(claim, case, rec, base, args):
    exp = case["expect"]
    if "throws" in exp:
        return throw_problems(rec, exp["throws"])
    if "no_throw" in exp:
        return no_throw_problems(rec, exp["no_throw"])
    if "flow" in exp:
        return flow_problems(rec, base, exp["flow"], args, claim)
    raise AssertionError(f"SELF-CHECK: expect form {sorted(exp)} unknown")


def wrong_expects(exp, claim):
    """Null oracles: a swapped or blunted expectation, each of which must read red on the sample's record."""
    out = []
    if "throws" in exp:
        t = exp["throws"]
        out.append({"throws": {"prefix": CODE_PREFIX if t["prefix"] == INFRA_PREFIX else INFRA_PREFIX, "keys": t["keys"]}})
        if t["keys"]:
            out.append({"throws": {"prefix": t["prefix"], "keys": ["no_such_key"]}})
        out.append({"no_throw": {}})
    elif "no_throw" in exp:
        out.append({"throws": {"prefix": INFRA_PREFIX, "keys": []}})
    else:
        f = exp["flow"]
        out.append({"flow": {**f, "stopped_at": CYCLE[(CYCLE.index(f["stopped_at"]) + 1) % len(CYCLE)]}})
        out.append({"flow": {**f, "labels": f["labels"] + [L_CD]}})
        if f["labels"]:
            out.append({"flow": {**f, "labels": f["labels"][:-1]}})
        out.append({"flow": {**f, "titles": f["titles"] + [CODE_TITLE]}})
        mode = CLAIM_FLOW[claim]["entries"]
        if mode is not None and "entries" in f:
            e = f["entries"]
            if len(e) >= 2 and list(reversed(e)) != e:
                out.append({"flow": {**f, "entries": list(reversed(e))}})
            if e:
                out.append({"flow": {**f, "entries": e[:-1]}})
            out.append({"flow": {**f, "entries": e + (["codebase"] if mode == "phase" else [{"void": "codebase"}])}})
        if "local_log" in f:
            out.append({"flow": {**f, "local_log": f["local_log"] + 1}})
    return out
