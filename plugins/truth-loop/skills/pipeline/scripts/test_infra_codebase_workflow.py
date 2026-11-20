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
the table leaves out answers `miss` for a probe and `pass` otherwise. The live relay (the B_o cases of C-INFRA-13
and C-CODE-09) answers each new label by running the call's command with sh -c in a fresh repo folder, with the
real scripts folder as scripts_dir and a `python3` on PATH that links to the running interpreter.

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
import tempfile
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
PROBE_VALUES = [None, True, False, 0, 1, -1, 1.5, "x", "", [], [1], {}, {"a": 1}]
REPO_W = "/srv/acme-repo"
WORKERS = max(1, min(8, os.cpu_count() or 1))
INTERPRETER_RE = re.compile(r"python(3(\.[0-9]+)?)?(\.exe)?")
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
