"""Round-3 tests for pipeline.workflow.js: claims C-GATE-25 and C-GATE-26 (gate-phase spec revision 2).

Claims: docs/specs/gate-phase-claims.md, C-GATE-25 (the workflow exists, parses, and runs every Spec-box phase
through the driver as R-GATE-09 orders it) and C-GATE-26 (the workflow writes no ledger row except through the
driver), as round 3 amended them for spec revision 2 (R-GATE-09, R-GATE-12). Every test names its claim in its name
and carries an `@claim` tag. Shared helpers come from test_gate_phase.py beside this file by explicit import (never
a test function). The locked C-GATE-25/26 tests there stay as they are: the claims' header table names the ones that
assert revision-1 behaviour, and Q18 leaves their retirement to a human-approved commit after the build.

Layer 1, STRUCTURAL (the claims' predicate, evidence E1). `workflow_text_problems_r2` holds C-GATE-25 rules 2-7,
`workflow_ledger_problems_r2` the locked C-GATE-26 rules plus rule (d); rule 1 is the locked wrapped `node --check`.
B_f: key `round3_cases` of fixtures/known-bad/C-GATE-25.workflow.json and C-GATE-26.workflow.json, mutants of the
revision-2 sample WF_SAMPLE_R2 below (today GREEN: each rule bites on a text that passes them all), plus one
`real_workflow_r2` case per claim that runs the same rules on the real file (today RED: it still does revision 1).

Layer 2, BEHAVIOURAL (the lane's stub harness). HARNESS_JS runs the workflow body under node in a fresh vm context
whose only globals are the Workflow script API (args, agent, parallel, pipeline, phase, log, budget, workflow): no
require, no process, no file system, as in the runtime, so the only way out of the script is an agent prompt. The
fakes sit at that boundary alone. agent() answers a prompt that holds a gate_phase.py command line the way the
driver would (claims 0.2/0.3: K13 objects; a resume answer is `ok: false, exit: 0` on a miss; a command line that
R-GATE-01 refuses gets a usage refusal), and any other prompt from the schema it was given. `harness_scenarios`
assert R-GATE-09's run: the required args (a throw the script chose, not an engine fault), the same-model fold on
both sides, the four driver command lines, the resume question before the inspector, the inspector prompt (the spec
and every design doc), the report text and path the relay agent gets, the stop by a return that carries `stopped_at`
(for a failed check and for a driver error object, never for a resume miss), `not_run`, the defaults, and
(C-GATE-26) that no prompt the workflow emits, the stop, skip and not_run paths included, writes a ledger row or reads
the pull pin. Expected values come from R-GATE-09's text (R17), never from a run. Each scenario runs on the real
file (colour in its `today` field) and on WF_SAMPLE_R2 (GREEN: the expectations can be met). Its B_f are
`harness_mutants`: faults planted in WF_SAMPLE_R2, each of which must turn the named scenario red for the named
reason; a mutant must still parse, so a syntax error never counts as the kill.
The harness never runs a real workflow, never spawns an agent and writes nothing outside tmp_path.

Override for the mutation sweep (claims §2): GATE_PHASE_WORKFLOW=<path to a mutated copy of the workflow>.
"""
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_gate_phase import (  # noqa: E402  explicit names only, never a test function
    COMMENT_LINE, EXPORT_DECL, OK_TEST, TIMEOUT, WF_SUBSTRINGS, WORKFLOW, assert_named_problem, case_ids, fixture,
    has_token, mutate_text, node_check_text, read_text, workflow_ledger_problems,
)

FIX_25 = "C-GATE-25.workflow"  # fixtures/known-bad/C-GATE-25.workflow.json
FIX_26 = "C-GATE-26.workflow"  # fixtures/known-bad/C-GATE-26.workflow.json

# ---- the revision-2 sample (claims C-GATE-25 B_f): module syntax; a required-args list holding 'author_model'; a
# same-model check on the derived constants (never A.author_model, so rule 5 has one anchor); exactly one ok test,
# whose window returns an object holding stopped_at; the four invocation lines in R-GATE-09's order; a not_run
# branch for A.dashboard === false. It also runs under the stub harness, as the known-good side of every scenario.
WF_SAMPLE_R2 = r'''// sample workflow text for the round-3 self-checks (not the workflow): R-GATE-09 revision 2 in Workflow-tool module syntax
export const meta = {
  name: 'sample-r2',
  description: 'three Spec-box phases, each through the driver; a failed phase ends the run with a return',
  phases: [{ title: 'Spec' }, { title: 'Spec inspection' }, { title: 'Dashboard match' }],
}

const A = args || {}
for (const k of ['repo', 'slug', 'spec', 'design', 'author_model']) if (!A[k]) throw new Error(`sample: missing arg ${k}`)
if (!Array.isArray(A.design) || !A.design.length) throw new Error('sample: design must be a non-empty list of paths')
const S = A.scripts_dir || `${A.repo}/skills/pipeline/scripts`
const INSPECTOR = A.inspector_model || 'opus'
const AUTHOR = A.author_model
const MAX_AGE = A.max_age_hours == null ? 24 : A.max_age_hours
const FORCE_INSPECTION = A.force_inspection === true
const same = (a, b) => String(a).trim().toLowerCase() === String(b).trim().toLowerCase()
if (same(INSPECTOR, AUTHOR)) throw new Error('sample: the inspector must differ from the author (I2)')

const SCHEMA = { type: 'object', properties: { ok: { type: 'boolean' }, exit: { type: 'number' }, skipped: { type: 'boolean' }, status: { type: ['string', 'null'] }, row_id: { type: ['number', 'null'] } }, required: ['ok', 'exit', 'skipped', 'status', 'row_id'] }
const VERDICT = { type: 'object', properties: { verdict: { type: 'string', enum: ['pass', 'fail'] }, report: { type: 'string' } }, required: ['verdict', 'report'] }
const RELAY = 'Mechanical task, no judgment. Run the command on the last line exactly as written, in one Bash call, and copy the JSON it prints into the result.'
const inputs = [A.spec, ...A.design].map((p) => `--input ${p}`).join(' ')
const designs = A.design.map((p) => `--design ${p}`).join(' ')
const REPORT = `${A.repo}/docs/inspections/${A.slug}-spec-inspection.md`
const phases = []
const models = { inspector: INSPECTOR, author: AUTHOR }
const done = (stopped_at) => ({ slug: A.slug, spec: A.spec, stopped_at, phases, models })
const relay = (title, cmd, extra = '') => agent(`${RELAY}${extra}\n\n${cmd}`, { label: `gate:${title}`, phase: title, effort: 'low', schema: SCHEMA })

const steps = [
  ['spec', 'Spec', () => relay('Spec', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec ${inputs} -- python3 -I ${S}/spec_check.py --spec ${A.spec} ${designs}`)],
  ['spec-inspection', 'Spec inspection', async () => {
    const q = await relay('Spec inspection', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec-inspection ${inputs} --resume-only`)
    if (!q || q.exit !== 0 || (q.skipped === true && !FORCE_INSPECTION)) return q
    const v = await agent(`You did not write this spec; inspect it (I2). Read, read-only, in ${A.repo}: the spec ${A.spec} and the design docs ${A.design.join(', ')}. Answer verdict pass or fail, and a report that lists each finding with its reason. Edit no file.`, { label: 'inspect:spec', phase: 'Spec inspection', model: INSPECTOR, effort: 'max', schema: VERDICT })
    if (!v) return null
    return relay('Spec inspection', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec-inspection ${inputs} --inspection --model ${INSPECTOR} --independent-of ${AUTHOR} --status ${v.verdict} --report-file ${REPORT}`, `\nFirst write the report text below, verbatim, to ${REPORT}.\nReport text:\n${v.report}`)
  }],
  ['dashboard-match', 'Dashboard match', () => relay('Dashboard match', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage dashboard-match --force --input ${A.spec} --pin-input ${A.spec} -- python3 -I ${S}/dashboard_match.py --spec ${A.spec} --max-age ${MAX_AGE}`)],
]

for (const [name, title, run] of steps) {
  phase(title)
  if (name === 'dashboard-match' && A.dashboard === false) { phases.push({ phase: name, row_id: null, status: 'not_run', skipped: false }); continue }
  const r = (await run()) || { ok: false, row_id: null, status: null, skipped: false }
  phases.push({ phase: name, row_id: r.row_id, status: r.status, skipped: r.skipped })
  if (r.ok !== true) return done(name)
}
return done(null)
'''


# ---- C-GATE-25 rules 2-7 (round 3). A code line = after leading blanks, not `//`, `/*` or `*` (the locked
# COMMENT_LINE); a whole token = the locked has_token (a word character, `-` or `.` beside it breaks the token; a token
# with an outer space such as " -- " matches as a substring); rules 5 and 6 (the claims' †) first drop a trailing
# ` //…` comment from each code line. ------------------------------------------------------------------------------
WF_SUBSTRINGS_R2 = WF_SUBSTRINGS + ["--resume-only", "--pin-input", "--force", "stopped_at", "not_run",
                                    "force_inspection"]
WF_ARGS_R2 = ["repo", "slug", "spec", "design", "author_model", "inspector_model", "scripts_dir", "max_age_hours",
              "dashboard", "force_inspection"]
WF_RETURN_TOKENS = ["stopped_at", "phases", "models", "row_id", "status", "skipped"]
# rule 3: (kind, stage, the companions the line must hold, the tokens it must not hold), in R-GATE-09's order
WF_KINDS_R2 = (
    ("spec", "spec", (" -- ", "spec_check.py"), ()),
    ("resume-only", "spec-inspection", ("--resume-only",), ("--inspection", "--force", " -- ")),
    ("inspection", "spec-inspection", ("--inspection", "--model", "--independent-of", "--status", "--report-file"),
     ("--force",)),
    ("dashboard", "dashboard-match", ("--force", "--pin-input", "--max-age", " -- ", "dashboard_match.py"), ()),
)
TRAILING_COMMENT = re.compile(r"[ \t]//.*$")
OK_WINDOW = 3  # rule 6: the code line of an ok test and the three code lines after it


def code_lines(text, strip=False):
    """(line number, line) for every code line; strip=True drops a trailing ` //…` comment (the rules marked †)."""
    out = []
    for i, ln in enumerate(text.splitlines(), 1):
        if COMMENT_LINE.match(ln):
            continue
        out.append((i, TRAILING_COMMENT.sub("", ln) if strip else ln))
    return out


def arg_reference(name):
    """Claims C-GATE-25: a property read `.NAME` or the quoted key 'NAME' (never `dashboard-match`, `dashboard_match.py`
    or a title)."""
    n = re.escape(name)
    return re.compile(r"\." + n + r"(?![\w-])|(['\"])" + n + r"\1")


def workflow_text_problems_r2(text):
    """C-GATE-25 rules 2-7 over the workflow text (rule 1, the wrapped node --check, runs apart)."""
    problems = [f"missing substring {s!r}" for s in WF_SUBSTRINGS_R2 if s not in text]
    lines = code_lines(text)
    first = {}
    for kind, stage, needs, banned in WF_KINDS_R2:  # rule 3
        cands = [(i, ln) for i, ln in lines if "gate_phase.py" in ln and has_token(ln, f"--stage {stage}")]
        good = [i for i, ln in cands
                if all(has_token(ln, t) for t in needs) and not any(has_token(ln, t) for t in banned)]
        if good:
            first[kind] = good[0]
            continue
        if not cands:
            problems.append(f"no {kind} line: no gate_phase.py line runs --stage {stage}")
            continue
        problems.append(f"no {kind} line")
        for i, ln in cands:
            missing = [t for t in needs if not has_token(ln, t)]
            extra = [t for t in banned if has_token(ln, t)]
            where = f"(--stage {stage} line {i}: {ln.strip()[:100]!r})"
            if missing:
                problems.append(f"{kind} line lacks {missing} {where}")
            if extra:
                problems.append(f"{kind} line carries {extra} {where}")
    if len(first) == len(WF_KINDS_R2):
        order = [first[k[0]] for k in WF_KINDS_R2]
        if not all(a < b for a, b in zip(order, order[1:])):
            problems.append("phase order wrong: first lines " + " ".join(f"{k[0]}@{first[k[0]]}" for k in WF_KINDS_R2))
    for name in WF_ARGS_R2:  # rule 4
        rx = arg_reference(name)
        if not any(rx.search(ln) for _, ln in lines):
            problems.append(f"missing arg reference {name!r}")
    stripped = code_lines(text, strip=True)
    first_agent = next((k for k, (_, ln) in enumerate(stripped) if "agent(" in ln), len(stripped))
    if not any(has_token(ln, "throw") and has_token(ln, "author_model") for _, ln in stripped[:first_agent]):  # rule 5
        problems.append("author_model is not required: "
                        "no code line before the first agent( holds throw and author_model")
    for i, ln in stripped:
        if "author_model" in ln and ("||" in ln or "??" in ln):
            problems.append(f"author_model has a default (|| or ??) on line {i}: {ln.strip()[:100]!r}")
    tests = [k for k, (_, ln) in enumerate(stripped) if OK_TEST.search(ln)]  # rule 6
    if not tests:
        problems.append("no test on ok")
    returns = False
    for k in tests:
        window = stripped[k:k + OK_WINDOW + 1]
        if any(has_token(ln, "throw") for _, ln in window):
            problems.append(f"ok-test window holds throw (ok test on line {stripped[k][0]}): "
                            "a failed phase must return")
        returns = returns or any(has_token(ln, "return") for _, ln in window)
    if tests and not returns:
        problems.append("no ok-test window returns: a failed phase has no return path")
    problems += [f"missing return field {t!r}" for t in WF_RETURN_TOKENS if not has_token(text, t)]  # rule 7
    if not any("not_run" in ln and "status" in ln for _, ln in lines):
        problems.append("no code line holds not_run and status: a dashboard: false phase must read not_run")
    return problems


# ---- C-GATE-26 rule (d) and the --pin-input line rule (round 3), on top of the locked rules; comments count ------
PULL_PIN = re.compile(r"pull:[^\n]*sha256|sha256[^\n]*pull:")


def workflow_ledger_problems_r2(text):
    """C-GATE-26 (revision 2): the locked rules, no line holding `pull:` with `sha256` (either order), and every
    line that holds --pin-input also holds gate_phase.py."""
    problems = workflow_ledger_problems(text)
    for i, line in enumerate(text.splitlines(), 1):
        if PULL_PIN.search(line):
            problems.append(f"line {i}: pull: with sha256 (the pull pin is the driver's and the checker's to read)")
        if "--pin-input" in line and "gate_phase.py" not in line:
            problems.append(f"line {i}: --pin-input without gate_phase.py")
    return problems


def mutate_all(text, mutate, target):
    """Apply one fixture mutation form, or a list of forms in order (claims §5 forms; each must change the text)."""
    forms = [] if mutate is None else mutate if isinstance(mutate, list) else [mutate]
    for form in forms:
        assert form.get("file") == target, f"mutation aimed at {form.get('file')!r}, applied to {target!r}"
        text = mutate_text(text, form)
    return text


def r3_text(case):
    """The text a round-3 case reads: WF_SAMPLE_R2 or the real file, after the case's mutation."""
    target = case["target"]
    assert target in ("sample_r2", "workflow"), case["name"]
    text = mutate_all(WF_SAMPLE_R2 if target == "sample_r2" else read_text(WORKFLOW), case["mutate"], target)
    for near in case["expect"].get("still_holds", []):
        assert near in text, f"{case['name']}: the near miss {near!r} left the text, so the case proves nothing"
    return text


def walk_case(tmp_path, case, problems, text):
    expect = case["expect"]
    if expect["walk_ok"]:
        assert problems == [], problems
        node = node_check_text(text, tmp_path, case["name"])
        if node is None:
            pytest.skip("node absent from PATH: the text rules passed, the wrapped node --check did not run")
        assert node is True, f"{case['name']}: the wrapped node --check rejects the text"
    elif "node_ok" in expect:
        assert problems == [], f"{case['name']} must fail the parse alone: {problems}"
        node = node_check_text(text, tmp_path, case["name"])
        if node is None:
            pytest.skip(f"node absent from PATH: mutant {case['name']} is caught by the wrapped node --check only")
        assert node is expect["node_ok"], f"mutant {case['name']}: the wrapped node --check gave {node}"
    else:
        assert_named_problem(case, problems)


# ---- the stub Workflow runtime (layer 2) -----------------------------------------------------------------------
HARNESS_JS = r'''"use strict"
// Stub Workflow runtime for the C-GATE-25/26 behavioural companion. Runs a workflow body in a fresh vm context whose
// only globals are the Workflow script API: args, agent, parallel, pipeline, phase, log, budget, workflow. agent()
// answers a prompt that holds a gate_phase.py command line as the driver would and any other prompt from its schema.
// argv: <body file> <scenario json>. stdout: one JSON object {threw, threw_name, returned, returned_type, calls,
// phases, logs}; threw_name tells a deliberate throw (Error or any other value) from an engine fault (TypeError,
// ReferenceError, ...), a parse failure (ParseError) and a body that never settled (Unsettled).
const fs = require('fs')
const vm = require('vm')

const [bodyPath, scenarioPath] = process.argv.slice(2)
const body = fs.readFileSync(bodyPath, 'utf8')
const sc = JSON.parse(fs.readFileSync(scenarioPath, 'utf8'))
const calls = []
const phases = []
const logs = []
let currentPhase = null
let rowId = 0
let settled = false

const STAGE_RE = /^[a-z][a-z0-9-]*(:[a-z0-9][a-z0-9._-]*)?$/
const VALUED = ['--repo', '--slug', '--stage', '--input', '--pin-input', '--timeout', '--model', '--independent-of',
  '--status', '--report-file']
const SWITCHES = ['--force', '--inspection', '--resume-only']
const INSPECTION_FLAGS = ['model', 'independent-of', 'status', 'report-file']

function tokenize(line) {
  const out = []
  const re = /'([^']*)'|"([^"]*)"|(\S+)/g
  let m
  while ((m = re.exec(line))) out.push(m[1] !== undefined ? m[1] : m[2] !== undefined ? m[2] : m[3])
  return out
}

// a command line = a prompt line holding a token that ends in gate_phase.py, followed by a token that starts with --
function commandsIn(prompt) {
  const found = []
  for (const line of prompt.split('\n')) {
    const toks = tokenize(line)
    const k = toks.findIndex((t, i) => /(^|\/)gate_phase\.py$/.test(t) && i + 1 < toks.length && toks[i + 1].startsWith('--'))
    if (k >= 0) found.push({ line, launcher: toks.slice(0, k), script: toks[k], argv: toks.slice(k + 1) })
  }
  return found
}

function parseDriver(argv) {
  const dd = argv.indexOf('--')
  const head = dd >= 0 ? argv.slice(0, dd) : argv
  const flags = { unknown: [] }
  for (const v of VALUED) flags[v.slice(2)] = []
  for (const s of SWITCHES) flags[s.slice(2)] = 0
  for (let i = 0; i < head.length; i++) {
    const t = head[i]
    if (VALUED.includes(t) && i + 1 < head.length) flags[t.slice(2)].push(head[++i])
    else if (SWITCHES.includes(t)) flags[t.slice(2)] += 1
    else flags.unknown.push(t)
  }
  return { flags, checker: dd >= 0 ? argv.slice(dd + 1) : null }
}

// the usage refusals of R-GATE-01 a workflow command line could trip: the driver prints nothing and exits 2
function refusal(p) {
  const f = p.flags
  if (f.unknown.length) return `unrecognized arguments: ${f.unknown.join(' ')}`
  for (const k of ['repo', 'slug', 'stage']) if (f[k].length !== 1) return `--${k} must be given once`
  if (!f.input.length) return 'at least one --input is required'
  if (!STAGE_RE.test(f.stage[0])) return `--stage ${f.stage[0]} fails the stage pattern`
  const modes = (p.checker ? 1 : 0) + (f.inspection ? 1 : 0) + (f['resume-only'] ? 1 : 0)
  if (modes !== 1) return `${modes} modes on one command line`
  if (p.checker && !p.checker.length) return 'empty checker argv after --'
  if (f.inspection) {
    for (const k of INSPECTION_FLAGS) if (f[k].length !== 1) return `--inspection needs --${k} once`
    if (!['pass', 'fail'].includes(f.status[0])) return `--status ${f.status[0]} is not pass or fail`
  } else {
    for (const k of INSPECTION_FLAGS) if (f[k].length) return `--${k} outside --inspection`
  }
  if (!p.checker && (f.force || f.timeout.length || f['pin-input'].length)) return '--force, --timeout or --pin-input outside checker mode'
  return null
}

function rels(list) {
  return [...new Set(list.map((p) => p.replace(/^\.\//, '')))].sort()
}

// the driver's JSON (claims 0.2/0.3); scenario outcomes are keyed "<stage>/<mode>"
function driverAnswer(p) {
  const f = p.flags
  const stage = f.stage[0]
  const mode = f['resume-only'] ? 'resume-only' : f.inspection ? 'inspection' : 'checker'
  const fallback = mode === 'resume-only' ? 'miss' : mode === 'inspection' ? f.status[0] : 'pass'
  const outcome = (sc.outcomes || {})[`${stage}/${mode}`] || fallback
  const hash = 'b'.repeat(64)
  const inputs = rels([...f.input, ...f['pin-input']]).map((path) => ({ path, sha256: 'a'.repeat(64) }))
  const o = { ok: false, exit: 2, slug: f.slug[0], stage, mode, skipped: false, status: null, row_id: null,
    input_hash: hash, inputs, checker: null, resume: null, report_bytes: null }
  if (f['pin-input'].length) o.pin = { spec: rels(f['pin-input'])[0], path: null, added: false, reason: 'unpinned' }
  if (outcome === 'error') return Object.assign(o, { input_hash: null, inputs: [], error: 'input_missing: stub' })
  const miss = { skip: false, reason: 'no gate yet', input_hash: hash }
  const hit = { skip: true, reason: 'latest gate passed on these inputs', input_hash: hash, gate_id: 1 }
  if (mode === 'resume-only') {
    const skip = outcome === 'hit'
    return Object.assign(o, { ok: skip, exit: 0, skipped: skip, resume: skip ? hit : miss })
  }
  if (mode === 'checker' && outcome === 'skip') return Object.assign(o, { ok: true, exit: 0, skipped: true, resume: hit })
  const pass = outcome === 'pass'
  rowId += 1
  Object.assign(o, { ok: pass, exit: pass ? 0 : 1, status: pass ? 'pass' : 'fail', row_id: rowId, report_bytes: 3 })
  if (mode === 'checker') {
    o.resume = miss
    const named = p.checker.find((t, i) => i > 0 && !t.startsWith('-')) || p.checker[0]
    o.checker = { name: named.split('/').pop(), argv: p.checker, exit: pass ? 0 : 1, stdout_bytes: 3, stderr_bytes: 0, seconds: 0.01 }
  }
  return o
}

// what a schema-bound agent returns: a value of the schema's shape; an enum holding the scenario's verdict, a
// string property named like a verdict and a pass/ok boolean carry the verdict; other strings carry one word
function fill(schema) {
  if (!schema || typeof schema !== 'object') return null
  if (Array.isArray(schema.enum)) return schema.enum.includes(sc.verdict) ? sc.verdict : schema.enum[0]
  const t = Array.isArray(schema.type) ? schema.type.find((x) => x !== 'null') : schema.type
  if (t === 'object' || schema.properties) {
    const out = {}
    for (const [k, v] of Object.entries(schema.properties || {})) {
      if (v && v.type === 'string' && !v.enum && /verdict|status/i.test(k)) out[k] = sc.verdict
      else if (v && v.type === 'boolean' && /pass|ok|verdict/i.test(k)) out[k] = sc.verdict === 'pass'
      else out[k] = fill(v)
    }
    return out
  }
  if (t === 'string') return sc.report || 'stub-report'
  if (t === 'boolean') return false
  if (t === 'number' || t === 'integer') return 0
  if (t === 'array') return []
  return null
}

// the mechanical relay copies the driver's JSON fields into the schema it was given (all of them, or the declared
// properties when the schema closes additionalProperties); with no schema it answers with the JSON text
function relay(obj, schema) {
  if (!schema) return JSON.stringify(obj)
  let out = Object.assign({}, obj)
  if (schema.additionalProperties === false && schema.properties) {
    out = {}
    for (const k of Object.keys(schema.properties)) if (k in obj) out[k] = obj[k]
  }
  for (const k of schema.required || []) if (!(k in out)) out[k] = fill((schema.properties || {})[k])
  return out
}

let toInner = (v) => v

async function agent(prompt, opts) {
  const o = opts || {}
  const text = String(prompt)
  const rec = { i: calls.length, kind: 'other', prompt: text, label: o.label ?? null, model: o.model ?? null,
    phase: currentPhase, schema_keys: o.schema && o.schema.properties ? Object.keys(o.schema.properties) : null }
  calls.push(rec)
  const cmds = commandsIn(text)
  rec.n_commands = cmds.length
  if (!cmds.length) {
    const answer = fill(o.schema)
    return toInner(answer === null ? (sc.verdict || 'pass') : answer)
  }
  const p = parseDriver(cmds[0].argv)
  rec.kind = 'driver'
  rec.command = { line: cmds[0].line, launcher: cmds[0].launcher, script: cmds[0].script, flags: p.flags, checker: p.checker }
  rec.stage = p.flags.stage[0] ?? null
  rec.mode = p.flags['resume-only'] ? 'resume-only' : p.flags.inspection ? 'inspection' : p.checker ? 'checker' : null
  rec.refused = refusal(p)
  if (rec.refused) {
    rec.answer = null
    return toInner(relay({ ok: false, exit: 2, slug: p.flags.slug[0] ?? null, stage: rec.stage, skipped: false,
      status: null, row_id: null, error: `usage: ${rec.refused}` }, o.schema))
  }
  rec.answer = driverAnswer(p)
  return toInner(relay(rec.answer, o.schema))
}

async function parallel(thunks) {
  return Promise.all(thunks.map((t) => Promise.resolve().then(t).catch(() => null)))
}

async function pipeline(items, ...stages) {
  return Promise.all(items.map(async (item, idx) => {
    let prev = item
    for (const stage of stages) {
      try { prev = await stage(prev, item, idx) } catch (e) { return null }
    }
    return prev
  }))
}

function phase(title) { currentPhase = String(title); phases.push(currentPhase) }
function log(message) { logs.push(String(message)) }
const budget = { total: null, spent: () => 0, remaining: () => Infinity }
async function workflow() { throw new Error('workflow() is not available in this harness') }

const ctx = vm.createContext({ agent, parallel, pipeline, phase, log, budget, workflow })
vm.runInContext(`
  Date.now = () => { throw new Error('Date.now() is unavailable in workflow scripts') };
  Math.random = () => { throw new Error('Math.random() is unavailable in workflow scripts') };
  { const D = Date; globalThis.Date = new Proxy(D, { construct(t, a, nt) {
      if (a.length === 0) throw new Error('new Date() without arguments is unavailable in workflow scripts');
      return Reflect.construct(t, a, nt) } }) }
`, ctx)
const innerParse = vm.runInContext('JSON.parse', ctx)
toInner = (v) => (v === null || v === undefined || typeof v !== 'object' ? v : innerParse(JSON.stringify(v)))
ctx.args = sc.args_absent ? undefined : innerParse(JSON.stringify(sc.args))

function finish(result) {
  if (settled) return
  settled = true
  fs.writeSync(1, JSON.stringify(Object.assign(result, { calls, phases, logs })) + '\n')
}
process.on('exit', () => finish({ threw: 'the workflow never settled', threw_name: 'Unsettled', returned: null, returned_type: 'none' }))

let fn
try {
  fn = vm.runInContext(`(async function () {\n${body}\n})`, ctx, { filename: 'workflow.wrapped.js' })
} catch (e) {
  finish({ threw: `parse: ${e && e.message}`, threw_name: 'ParseError', returned: null, returned_type: 'none' })
  process.exit(0)
}
fn().then(
  (v) => {
    let copy = null
    try { copy = v === undefined ? null : JSON.parse(JSON.stringify(v)) } catch (e) { copy = `unserializable: ${e.message}` }
    finish({ threw: null, threw_name: null, returned: copy, returned_type: typeof v })
  },
  (e) => finish({ threw: String((e && e.message) || e), threw_name: String((e && e.name) || typeof e), returned: null, returned_type: 'none' }),
)
'''

HARNESS_TARGETS = ("workflow", "sample_r2")
# the expectation keys harness_problems reads; any other key would assert nothing (a misspelt key reads red)
HARNESS_EXPECT_KEYS = {"throws", "max_agent_calls", "driver_sequence", "forbid_driver", "inspector", "no_refusals",
                       "commands", "returns", "returns_stop", "phase_entries", "stopped_at", "prompt_rules",
                       "prompt_holds"}
INSPECTOR_KEYS = {"calls", "model", "after", "before", "prompt_has"}
# a `throws: true` scenario holds only for a throw the script chose: an engine fault, a parse failure or a body that
# never settles would otherwise pass it (a vacuous pass)
NOT_A_DELIBERATE_THROW = ("ParseError", "Unsettled", "TypeError", "ReferenceError", "SyntaxError", "RangeError",
                          "EvalError", "URIError")
EXACT_DEFAULTS = {"inputs": [], "pin_inputs": [], "force": False, "inspection": False, "resume_only": False,
                  "model": None, "independent_of": None, "status": None, "report_file": None, "timeout": None,
                  "unknown": [], "checker": None}


def workflow_body(text):
    """The body the Workflow tool runs: a leading #! line dropped and `export` dropped before a declaration (the same
    transform as the locked wrapped node --check, claims §2 row 37)."""
    if text.startswith("#!"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
    return EXPORT_DECL.sub("", text)


def expand(obj, repo):
    """`$REPO` → the scenario's repo path, in every string of a fixture value."""
    if isinstance(obj, str):
        return obj.replace("$REPO", repo)
    if isinstance(obj, list):
        return [expand(x, repo) for x in obj]
    if isinstance(obj, dict):
        return {k: expand(v, repo) for k, v in obj.items()}
    return obj


def run_harness(tmp_path, fix, scenario, text, label):
    """Run `text` under the stub runtime with the scenario's args and outcomes. Returns (result, expectations)."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node absent from PATH: the stub harness did not run")
    data = fixture(fix)
    work = tmp_path / f"harness-{label}"
    work.mkdir()
    repo = str(tmp_path / "repo")
    args = dict(data["harness_base_args"])
    for k in scenario.get("args_drop", []):
        args.pop(k, None)
    args.update(scenario.get("args_patch", {}))
    sc = {"args": expand(args, repo), "args_absent": bool(scenario.get("args_absent")),
          "outcomes": scenario.get("outcomes", {}), "verdict": scenario.get("verdict", "pass"),
          "report": scenario.get("report")}
    (work / "harness.cjs").write_text(HARNESS_JS, encoding="utf-8")
    (work / "body.js").write_text(workflow_body(text), encoding="utf-8")
    (work / "scenario.json").write_text(json.dumps(sc), encoding="utf-8")
    p = subprocess.run([node, str(work / "harness.cjs"), str(work / "body.js"), str(work / "scenario.json")],
                       cwd=str(work), capture_output=True, text=True, timeout=TIMEOUT)
    assert p.returncode == 0, f"the harness itself failed (exit {p.returncode}): {p.stderr[-2000:]}"
    return json.loads(p.stdout), expand(scenario["expect"], repo)


def call_key(c):
    return f"{c['stage']}/{c['mode']}"


def checker_view(argv):
    """The checker argv as R-GATE-09 pins it: interpreter, flag and script in place, then its flag/value pairs in any
    order (a pair rule only when the tail pairs up)."""
    if argv is None:
        return None
    tail = argv[3:]
    if len(tail) % 2:
        return ("exact", tuple(argv))
    return (tuple(argv[:3]), tuple(sorted(zip(tail[0::2], tail[1::2]))))


def command_view(c):
    f = c["command"]["flags"]

    def one(k):
        return f[k][0] if len(f[k]) == 1 else (f[k] or None)

    return {"script": c["command"]["script"], "repo": one("repo"), "slug": one("slug"), "stage": one("stage"),
            "inputs": sorted(set(f["input"])), "pin_inputs": sorted(set(f["pin-input"])), "force": bool(f["force"]),
            "inspection": bool(f["inspection"]), "resume_only": bool(f["resume-only"]), "model": one("model"),
            "independent_of": one("independent-of"), "status": one("status"), "report_file": one("report-file"),
            "timeout": one("timeout"), "unknown": f["unknown"], "checker": c["command"]["checker"]}


def short(v, n=400):
    s = json.dumps(v, sort_keys=True)
    return s if len(s) <= n else s[:n] + "…"


def harness_problems(res, exp):
    """Every way the run misses the scenario's expectations (an empty list = the scenario holds)."""
    probs = []
    calls = res["calls"]
    drivers = [c for c in calls if c["kind"] == "driver"]
    others = [c for c in calls if c["kind"] != "driver"]
    returned = res["returned"]
    if not exp:
        probs.append("the scenario states no expectation, so it judges nothing")
    probs += [f"unknown expectation key {k!r}: it would assert nothing" for k in sorted(set(exp) - HARNESS_EXPECT_KEYS)]
    probs += [f"unknown inspector key {k!r}: it would assert nothing"
              for k in sorted(set(exp.get("inspector", {})) - INSPECTOR_KEYS)]
    if "throws" in exp:
        if exp["throws"] and res["threw"] is None:
            probs.append(f"did not throw: returned {short(returned)}")
        if exp["throws"] and res["threw"] is not None and res["threw_name"] in NOT_A_DELIBERATE_THROW:
            probs.append(f"threw a {res['threw_name']}, not a deliberate throw: {res['threw'][:200]}")
        if not exp["throws"] and res["threw"] is not None:
            probs.append(f"threw: {res['threw'][:300]}")
    if "max_agent_calls" in exp and len(calls) > exp["max_agent_calls"]:
        names = [call_key(c) if c["kind"] == "driver" else f"agent({c['label']})" for c in calls]
        probs.append(f"{len(calls)} agent call(s) ran, at most {exp['max_agent_calls']} allowed: {names}")
    if "driver_sequence" in exp:
        seq = [call_key(c) for c in drivers]
        if seq != exp["driver_sequence"]:
            probs.append(f"driver sequence {seq} != {exp['driver_sequence']}")
    for key in exp.get("forbid_driver", []):
        if any(call_key(c) == key for c in drivers):
            probs.append(f"forbidden driver call {key} ran")
    if "inspector" in exp:
        want = exp["inspector"]
        model = want.get("model")
        insp = [c for c in others if model is None or c["model"] == model]
        if len(insp) != want["calls"]:
            what = "non-driver" if model is None else f"inspector ({model})"
            seen = [(c["label"], c["model"]) for c in insp]
            probs.append(f"{what} agent calls {len(insp)} != {want['calls']}: {seen}")
        for c in insp[:1]:
            probs += [f"inspector prompt lacks {w!r}" for w in want.get("prompt_has", []) if w not in c["prompt"]]
            for side, key in (("after", want.get("after")), ("before", want.get("before"))):
                if key is None:
                    continue
                idx = next((d["i"] for d in drivers if call_key(d) == key), None)
                if idx is None:
                    probs.append(f"no {key} driver call to order the inspector {side}")
                elif (side == "after" and c["i"] < idx) or (side == "before" and c["i"] > idx):
                    wrong = "before" if side == "after" else "after"
                    probs.append(f"inspector call #{c['i']} comes {wrong} the {key} call #{idx}")
    if exp.get("no_refusals"):
        for c in drivers:
            if c["refused"]:
                probs.append(f"driver call #{c['i']} {call_key(c)} refused: {c['refused']}")
        for c in calls:
            if c["n_commands"] > 1:
                probs.append(f"agent call #{c['i']} holds {c['n_commands']} driver command lines (one relay, one JSON)")
    for key, want in exp.get("commands", {}).items():
        c = next((d for d in drivers if call_key(d) == key), None)
        if c is None:
            probs.append(f"no {key} driver call")
            continue
        if c["refused"]:
            probs.append(f"{key} command refused: {c['refused']}")
        want = dict(want)
        if want.pop("exact", False):
            want = {**EXACT_DEFAULTS, **want}
        got = command_view(c)
        for field, value in want.items():
            g, w = got[field], value
            if field in ("inputs", "pin_inputs"):
                w = sorted(set(w))
            if field == "checker":
                g, w = checker_view(g), checker_view(w)
            if g != w:
                probs.append(f"{key} command: {field} {got[field]!r} != {value!r}")
    for key, wants in exp.get("prompt_holds", {}).items():
        c = next((d for d in drivers if call_key(d) == key), None)
        if c is None:
            probs.append(f"no {key} driver call to read the prompt of")
            continue
        if not wants:
            probs.append(f"prompt_holds lists nothing for {key}")
        rest = c["prompt"].replace(c["command"]["line"], "")  # what the relay agent reads besides its command line
        probs += [f"{key} prompt, less its command line, lacks {w!r}" for w in wants if w not in rest]
    if "returns" in exp and returned != exp["returns"]:
        probs.append(f"return value {short(returned)} != {short(exp['returns'])}")
    if "returns_stop" in exp:
        want = exp["returns_stop"]
        if not isinstance(returned, dict):
            probs.append(f"no return value to read stopped_at from: {short(returned)}")
        else:
            keys = sorted(returned)
            if keys != sorted(["slug", "spec", "stopped_at", "phases", "models"]):
                probs.append(f"return keys {keys} != ['models', 'phases', 'slug', 'spec', 'stopped_at']")
            for k in ("slug", "spec", "stopped_at", "models"):
                if returned.get(k, "<absent>") != want[k]:
                    probs.append(f"return {k} {returned.get(k, '<absent>')!r} != {want[k]!r}")
            got = returned.get("phases") if isinstance(returned.get("phases"), list) else []
            n = len(want["phases_prefix"])
            if got[:n] != want["phases_prefix"]:
                probs.append(f"phases up to the stop {short(got[:n])} != {short(want['phases_prefix'])}")
            for e in got[n:]:
                if not isinstance(e, dict) or e.get("row_id") is not None or e.get("status") in ("pass", "fail") \
                        or e.get("skipped") is True:
                    probs.append(f"a phase after the stop claims a run: {short(e)}")
    for name, fields in exp.get("phase_entries", {}).items():
        listed = isinstance(returned, dict) and isinstance(returned.get("phases"), list)
        entries = returned["phases"] if listed else []
        e = next((x for x in entries if isinstance(x, dict) and x.get("phase") == name), None)
        if e is None:
            probs.append(f"no phases entry for {name}: {short(entries)}")
            continue
        for k, v in fields.items():
            if e.get(k, "<absent>") != v:
                probs.append(f"phases entry {name}: {k} {e.get(k, '<absent>')!r} != {v!r}")
    if "stopped_at" in exp:
        if not isinstance(returned, dict) or "stopped_at" not in returned:
            probs.append(f"no stopped_at in the return value: {short(returned)}")
        elif returned["stopped_at"] != exp["stopped_at"]:
            probs.append(f"stopped_at {returned['stopped_at']!r} != {exp['stopped_at']!r}")
    rules = {"locked": workflow_ledger_problems, "r2": workflow_ledger_problems_r2}.get(exp.get("prompt_rules"))
    if exp.get("prompt_rules") and rules is None:
        probs.append(f"unknown prompt_rules {exp['prompt_rules']!r}")
    for c in calls if rules else []:
        probs += [f"agent call #{c['i']} ({c['label']}) prompt: {p}" for p in rules(c["prompt"])]
    if exp.get("prompt_rules") and not calls:
        probs.append("no agent call ran, so no prompt was read")
    return probs


# Retire commit (round 5), claims round-4 row "fixture `C-GATE-25.workflow`" (R-GATE-09 revision 7: `scripts_dir`
# required, five-key phase entries, a relay answer that carries `process_exit`, the two --expect-* flags on the row
# call) and round-5 row 5 (`c_inspection_relay_carries_the_report_text_and_path`, R-GATE-09 L-1): on the real workflow
# these scenarios assert the revision-2 shape, which revision 9 replaces. Their run on the real file is retired; each
# runs on in the round-4 shape (C-GATE-25.workflow.r4: the `carry_<name>` scenario, or h4_full_pass_returns_five_key_
# entries, c4_defaults_on_a_probe_miss, f4_dashboard_line_parts_in_order, h4_failed_spec_check_returns_five_keys,
# h4_refusal_at_phase_1_copies_the_error, g4_probe_no_formulas_goes_on) and, for the relay's report text, in the
# round-5 scenarios of C-GATE-25.workflow.r5. Their WF_SAMPLE_R2 run stays: it proves the stub harness itself.
RETIRED_ON_THE_WORKFLOW_25 = frozenset({
    "c_spec_command", "c_inspection_command", "c_dashboard_command",
    "c_inspector_prompt_names_the_spec_and_every_design_doc", "c_inspection_relay_carries_the_report_text_and_path",
    "d_resume_question_before_the_inspector", "e_full_pass_returns_the_r2_shape", "f_stop_at_spec",
    "f_stop_at_spec_inspection_on_a_fail_verdict", "f_stop_at_dashboard_match", "f_stop_on_a_driver_error_at_spec",
    "f_stop_on_a_driver_error_at_the_resume_question", "f_stop_on_a_driver_error_at_dashboard_match",
    "g_resume_hit_spawns_no_inspector", "g_force_inspection_spawns_the_inspector_anyway",
    "h_dashboard_false_is_not_run", "i_defaults_when_omitted", "i_overrides_reach_the_command_lines"})


def scenario_params(fix):
    names = {s["name"] for s in fixture(fix)["harness_scenarios"]}
    retired = RETIRED_ON_THE_WORKFLOW_25 if fix == FIX_25 else frozenset()
    assert retired <= names, sorted(retired - names)
    return [pytest.param(s, t, id=f"{s['name']}-{t}")
            for s in fixture(fix)["harness_scenarios"] for t in HARNESS_TARGETS
            if not (t == "workflow" and s["name"] in retired)]


def harness_target_text(target):
    return WF_SAMPLE_R2 if target == "sample_r2" else read_text(WORKFLOW)


def check_harness_mutant(tmp_path, fix, mutant):
    """A fault planted in WF_SAMPLE_R2 must still parse and must turn its scenario red for the named reason."""
    scenarios = {s["name"]: s for s in fixture(fix)["harness_scenarios"]}
    assert mutant["scenario"] in scenarios, mutant["name"]
    text = mutate_all(WF_SAMPLE_R2, mutant["mutate"], "sample_r2")
    parsed = node_check_text(text, tmp_path, mutant["name"])
    if parsed is None:
        pytest.skip("node absent from PATH: the stub harness did not run")
    assert parsed is True, f"mutant {mutant['name']} breaks the syntax; a parse error never counts as the kill"
    res, exp = run_harness(tmp_path, fix, scenarios[mutant["scenario"]], text, mutant["name"])
    problems = harness_problems(res, exp)
    want = mutant["problem_contains"]
    assert any(want in p for p in problems), f"mutant {mutant['name']}: no problem holds {want!r}: {problems}"


# =================================================================================================================
# Layer 1: structural (the claims' predicate). Round-3 rule: the sample cases are GREEN today, real_workflow_r2 is RED.
# =================================================================================================================
@pytest.mark.parametrize("case", fixture(FIX_25)["round3_cases"], ids=case_ids)
def test_C_GATE_25_r2_rules_on_the_sample_and_the_real_workflow(tmp_path, case):
    """@claim C-GATE-25 — STRUCTURAL (E1; R-GATE-09, R-GATE-02, R-GATE-12; round 3). Rules 2-7 of the revision-2
    predicate (the substrings, the four invocation code lines spec < resume-only < inspection < dashboard, the ten arg
    references, author_model required before the first agent( and never defaulted, the ok-test windows that return and
    never throw, the return-shape tokens and the not_run status line) plus the wrapped node --check (rule 1). Mutants
    (j)-(x) and (y) of WF_SAMPLE_R2 each fail for the rule they name, the unmutated sample passes (today GREEN);
    `real_workflow_r2` runs the same rules and the parse on pipeline.workflow.js (today RED: revision 1)."""
    text = r3_text(case)
    walk_case(tmp_path, case, workflow_text_problems_r2(text), text)


@pytest.mark.parametrize("case", fixture(FIX_26)["round3_cases"], ids=case_ids)
def test_C_GATE_26_r2_rules_on_the_sample_and_the_real_workflow(tmp_path, case):
    """@claim C-GATE-26 — STRUCTURAL (E1; R-GATE-09, R-GATE-12; round 3). The locked rules plus (d): no line,
    comments included, holds `pull:` with `sha256` in either order, and every line that holds --pin-input holds
    gate_phase.py. Mutants (d), (d2), (d3) and (e) of WF_SAMPLE_R2 fail for the rule they name, the unmutated sample
    passes (today GREEN); `real_workflow_r2` runs the r2 rules on pipeline.workflow.js (today RED: the read:pull-pin
    agent prompt holds the pin line). Every rule here forbids, so an empty file would pass them all (a vacuous pass,
    tautology type T2): a known-good case must first hold at least one driver line that carries `--stage `."""
    text = r3_text(case)
    if case["expect"]["walk_ok"]:
        assert any("--stage " in ln and "gate_phase.py" in ln for ln in text.splitlines()), \
            f"{case['name']}: no gate_phase.py line carries --stage, so the per-line rules judge nothing"
    walk_case(tmp_path, case, workflow_ledger_problems_r2(text), text)


R1_KEPT = ("a_inspection_phase_before_spec", "b_inspection_flag_removed", "e_dashboard_stage_misspelt",
           "f_inspection_flag_only_in_a_comment", "g_dashboard_companions_on_the_next_line", "h_spec_checker_renamed")
R1_PARSE = ("c_stray_brace",)
R1_SUPERSEDED = ("d_throw_removed", "i_throw_not_after_the_ok_test", "real_workflow")  # claims header table


def test_C_GATE_25_r2_rules_keep_the_round1_rules_that_still_hold(tmp_path):
    """@claim C-GATE-25 — STRUCTURAL self-check (today GREEN; reads WF_SAMPLE_R2, not the workflow, and sits beside
    `real_workflow_r2`). Every locked C-GATE-25 mutant whose rule revision 2 keeps, applied to WF_SAMPLE_R2, fails
    workflow_text_problems_r2 for the rule it names, and the stray brace fails the wrapped parse; the three cases the
    header table supersedes (the throw stop path) are the only ones left out, by name."""
    locked = {c["name"]: c for c in fixture("C-GATE-25")["cases"]}
    assert sorted(locked) == sorted(R1_KEPT + R1_PARSE + R1_SUPERSEDED), sorted(locked)
    assert workflow_text_problems_r2(WF_SAMPLE_R2) == [], workflow_text_problems_r2(WF_SAMPLE_R2)
    misses = []
    for name in R1_KEPT:
        case = locked[name]
        problems = workflow_text_problems_r2(mutate_text(WF_SAMPLE_R2, case["mutate"]))
        if not any(case["expect"]["problem_contains"] in p for p in problems):
            misses.append((name, case["expect"]["problem_contains"], problems))
    assert misses == [], misses
    for name in R1_PARSE:
        mutated = mutate_text(WF_SAMPLE_R2, locked[name]["mutate"])
        node = node_check_text(mutated, tmp_path, f"r1_{name}")
        if node is None:
            pytest.skip("node absent from PATH: the text rules ran, the wrapped node --check did not")
        assert node is False, f"{name}: the wrapped node --check accepts a stray closing brace on WF_SAMPLE_R2"


def test_C_GATE_26_r2_rules_keep_the_locked_rules():
    """@claim C-GATE-26 — STRUCTURAL self-check (today GREEN; reads WF_SAMPLE_R2, sits beside `real_workflow_r2`).
    Every locked C-GATE-26 mutant (a direct ledger.py gate line, a jsonl fast path, a --stage string off the driver),
    applied to WF_SAMPLE_R2, fails workflow_ledger_problems_r2 for the rule it names: rule (d) adds to the locked
    rules and drops none."""
    assert workflow_ledger_problems_r2(WF_SAMPLE_R2) == [], workflow_ledger_problems_r2(WF_SAMPLE_R2)
    misses = []
    for case in fixture("C-GATE-26")["cases"]:
        if case["mutate"] is None:
            continue
        problems = workflow_ledger_problems_r2(mutate_text(WF_SAMPLE_R2, case["mutate"]))
        if not any(case["expect"]["problem_contains"] in p for p in problems):
            misses.append((case["name"], case["expect"]["problem_contains"], problems))
    assert misses == [], misses


# =================================================================================================================
# Layer 2: behavioural, through the stub Workflow runtime. Each scenario runs on the real file (its `today` colour)
# and on WF_SAMPLE_R2 (GREEN); `harness_mutants` are the B_f that prove each scenario can say no.
# =================================================================================================================
@pytest.mark.parametrize("scenario,target", scenario_params(FIX_25))
def test_C_GATE_25_harness_runs_the_phases_as_R_GATE_09_orders(tmp_path, scenario, target):
    """@claim C-GATE-25 — behavioural companion (R-GATE-09, R-GATE-02, R-GATE-12): the workflow body runs under the
    stub Workflow runtime with the scenario's args and driver outcomes. Per scenario: a missing required arg
    (author_model included) throws before any agent, by a throw the script chose (an engine fault never counts);
    equal model names throw before any inspector, whichever side carries the spaces or capitals; the spec,
    resume-only, inspection and dashboard command lines are R-GATE-09's (the dashboard line with --force and
    --pin-input <spec>); the resume question comes before the inspector, and a skip answer without force_inspection
    spawns none; the inspector prompt names the spec and every design doc, and the agent that runs --inspection gets
    the report text and the path it goes to; a phase whose driver answer reads ok: false (a failed check, or an
    error object with status null and row_id null) returns {slug, spec, stopped_at, phases, models} instead of
    throwing and starts no later phase, while a resume-only miss (ok: false, exit 0) stops nothing; dashboard: false
    reads not_run with no row; the defaults (opus, 24, <repo>/skills/pipeline/scripts) and their overrides reach the
    command lines."""
    res, exp = run_harness(tmp_path, FIX_25, scenario, harness_target_text(target), target)
    assert harness_problems(res, exp) == []


@pytest.mark.parametrize("mutant", fixture(FIX_25)["harness_mutants"], ids=case_ids)
def test_C_GATE_25_harness_mutants_turn_their_scenario_red(tmp_path, mutant):
    """@claim C-GATE-25 — B_f of the behavioural companion (today GREEN; reads WF_SAMPLE_R2, sits beside the real-file
    scenarios): each planted fault (a default for a required arg, an engine fault in place of the throw, a same-model
    compare that folds one side only or drops the trim or the case-fold, a throw or a log in place of the stop, a stop
    that tests the status instead of ok, a resume miss read as a stop, a resume error read as a miss, the resume
    question dropped or moved after the inspector, an inspector told to read the spec alone, a relay without the
    report text or the report path, the dashboard line without --force or --pin-input, not_run read as pass, a
    default or an override ignored, ...) still parses and turns its scenario red for the reason it names."""
    check_harness_mutant(tmp_path, FIX_25, mutant)


@pytest.mark.parametrize("scenario,target", scenario_params(FIX_26))
def test_C_GATE_26_harness_prompts_write_no_ledger_row_except_through_the_driver(tmp_path, scenario, target):
    """@claim C-GATE-26 — behavioural companion (R-GATE-09, R-GATE-12): every prompt the workflow emits in the
    scenario's run passes the C-GATE-26 line rules (locked, or revision 2 with rule (d)): no ledger.py write verb, no
    ledger.jsonl / ledger.db / sqlite, no .truth/ write, no --stage or --pin-input off a gate_phase.py line, no prompt
    that holds `pull:` with `sha256` (no agent reads the pull pin). The scenarios run the full pass and the paths where a
    builder is tempted to write a row by hand: a failed spec and a failed verdict (the stop), a resume-hit skip, and
    dashboard: false (not_run). The prompts are the assembled text the runtime would send, so a rule split across
    source lines is still read on one prompt line. The stub runtime gives the script no file system, so an agent
    prompt is the only way a row could be written."""
    res, exp = run_harness(tmp_path, FIX_26, scenario, harness_target_text(target), target)
    assert harness_problems(res, exp) == []


@pytest.mark.parametrize("mutant", fixture(FIX_26)["harness_mutants"], ids=case_ids)
def test_C_GATE_26_harness_mutants_turn_their_scenario_red(tmp_path, mutant):
    """@claim C-GATE-26 — B_f of the behavioural companion (today GREEN; reads WF_SAMPLE_R2): a read:pull-pin agent, a
    relay that also runs `ledger.py gate`, a jsonl fast path in a prompt, a --pin-input handed to a non-driver agent, and
    a stop, a failed verdict, a skip and a not_run path that each hand the row to an agent; each still parses and turns
    its scenario red for the reason it names."""
    check_harness_mutant(tmp_path, FIX_26, mutant)
