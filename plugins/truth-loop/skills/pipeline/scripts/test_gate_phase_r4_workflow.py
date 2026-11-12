"""Round-4 tests for pipeline.workflow.js: claims C-GATE-25, C-GATE-26 and C-GATE-32 (gate-phase spec revision 7).

Claims: docs/specs/gate-phase-claims.md, the round-4 paragraphs of C-GATE-25 ((r4-1) to (r4-9), checks (4a) to (4i)) and
C-GATE-26 (checks (4a) to (4c)), and the new C-GATE-32 (void driver calls, checks (a) to (j)), with the shared round-4
definitions of section 0.7 (the relay stub, colours, fixture files). Every test names its claim in its name and carries
an `@claim` tag. Shared helpers come by explicit import from test_gate_phase.py and test_gate_phase_workflow.py beside
this file (never a test function). No locked test, helper or fixture case changes here: the round-4 superseded table of
the claims names the round-3 workflow cases that read red on a revision-7 build until the retire commit (Q18, Q25).
Under the carry rule of claims 0.7, the round-3 harness scenarios of fixtures C-GATE-25.workflow and C-GATE-26.workflow
re-run here in the round-4 shape, their other assertions kept (`carry_<name>` scenarios and the `carries` field); two
self-checks hold every case the rule's grep finds to a carry on the same path, or to the superseded table.

Layer 2, BEHAVIOURAL (stubbed). HARNESS_R4_JS runs the workflow body under node in a fresh vm context whose only globals
are the Workflow script API (args, agent, parallel, pipeline, phase, log, budget, workflow): no require, no process, no
file system, so an agent prompt is the only way out of the script. The fakes sit at that one boundary:
- a prompt that holds a gate_phase.py command line is a driver call. The relay stub of claims 0.7 answers the driver's
  JSON object plus `process_exit` (the exit code the relay saw). The stub driver models revision 7 (claims 0.2, 0.3 and
  0.7): the KS key sets, `input_stamp` on resume-only and inspection objects, the six inspection flags, and the usage
  refusals of R-GATE-01 a workflow command line could trip (N-9 and J-2 included); a refused line prints no JSON, so the
  relay answers `{process_exit: 2}` alone. An inspection row call whose two --expect-* values differ from what the stub
  probe answered gets the `inputs_changed` refusal (R-GATE-02).
- a prompt that holds a dashboard_match.py command line and no driver command is the formula probe (R-GATE-09, (r4-7)).
- any other prompt is the inspector, answered from its schema with the scenario's verdict and report text.
A scenario may list literal answers per call kind (`<stage>/<mode>`, `probe`, `inspector`) under `answers`; they are
used in order, as written in the fixture (never built by the code under test), before the model answers.
Expected values come from R-GATE-09's text (R17), never from a run. Each scenario runs on the real file (its `today`
colour, measured) and on WF_SAMPLE_R7, a revision-7 sample written here from R-GATE-09's text (GREEN on every scenario,
so no expectation is one a workflow cannot meet). Each scenario's B_f are `harness_mutants_r4`: faults planted in
WF_SAMPLE_R7 that still parse (a syntax error never counts as the kill) and turn the named scenarios red for the reason
in `problem_contains`.

Layer 1, STRUCTURAL: C-GATE-26 (4c), the probe line holds neither --stage nor --max-age (`round4_cases`), and a
self-check that WF_SAMPLE_R7 meets the round-3 structural rules of C-GATE-25 and C-GATE-26 that revision 7 keeps.

Fixtures: fixtures/known-bad/C-GATE-25.workflow.r4.json, C-GATE-26.workflow.r4.json (the lane key in the name, claims
section 5) and C-GATE-32.json. The harness never runs a real agent or the real driver and writes nothing outside
tmp_path. Override for the mutation sweep (claims section 2): GATE_PHASE_WORKFLOW=<path to a copy of the workflow>.
"""
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_gate_phase import (  # noqa: E402  explicit names only, never a test function
    TIMEOUT, WORKFLOW, assert_named_problem, case_ids, fixture, node_check_text, read_text,
)
from test_gate_phase_workflow import (  # noqa: E402  explicit names only, never a test function
    NOT_A_DELIBERATE_THROW, checker_view, expand, mutate_all, short, workflow_body, workflow_ledger_problems_r2,
    workflow_text_problems_r2,
)

FIX_25 = "C-GATE-25.workflow.r4"  # fixtures/known-bad/C-GATE-25.workflow.r4.json
FIX_26 = "C-GATE-26.workflow.r4"  # fixtures/known-bad/C-GATE-26.workflow.r4.json
FIX_32 = "C-GATE-32"  # fixtures/known-bad/C-GATE-32.json
TARGETS_R4 = ("workflow", "sample_r7")
PROBE_HASH = "a" * 64  # claims C-GATE-25 (4d): the stub probe answers input_hash = sixty-four `a` ...
PROBE_STAMP = "b" * 64  # ... and input_stamp = sixty-four `b`, values no real driver would print
DEFAULT_REPORT = "## Blocking\nnone\n## Non-blocking\n- one wording note"

# ---- the revision-7 sample (claims C-GATE-25 round 4: "WF_SAMPLE_R7, written by the tests agent from R-GATE-09's
# text, GREEN on every scenario"). Module syntax, as the Workflow tool reads it. It also keeps every round-3 structural
# rule revision 7 keeps (test_C_GATE_25_r4_sample_meets_the_round3_structural_rules), so the round-4 scenarios and the
# round-3 text rules can hold on one file.
WF_SAMPLE_R7 = r'''// sample workflow text for the round-4 self-checks (not the workflow): R-GATE-09 revision 7 in Workflow-tool module syntax
export const meta = {
  name: 'sample-r7',
  description: 'three Spec-box phases, each through the driver; a stop, a refusal or a void relay answer returns stopped_at',
  phases: [{ title: 'Spec' }, { title: 'Spec inspection' }, { title: 'Dashboard match' }],
}

const A = args || {}
for (const k of ['repo', 'slug', 'spec', 'design', 'author_model', 'scripts_dir']) if (!A[k]) throw new Error(`sample: missing arg ${k}`)
if (typeof A.repo !== 'string' || !A.repo.startsWith('/')) throw new Error('sample: repo must be an absolute path')
if (!Array.isArray(A.design) || !A.design.length) throw new Error('sample: design must be a non-empty list of paths')
if (typeof A.slug !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9._-]*$/.test(A.slug)) throw new Error('sample: slug fails [A-Za-z0-9][A-Za-z0-9._-]*')
if (typeof A.scripts_dir !== 'string') throw new Error('sample: scripts_dir must be a path')
const INSPECTOR = 'inspector_model' in A ? A.inspector_model : 'opus'
const AUTHOR = A.author_model
const fold = (s) => (typeof s === 'string' ? s.trim().toLowerCase() : '')
const AUTHOR_KEY = fold(AUTHOR)
const INSPECTOR_KEY = fold(INSPECTOR)
if (!AUTHOR_KEY) throw new Error('sample: the author model name is blank after trimming')
if (!INSPECTOR_KEY) throw new Error('sample: the inspector model name is blank after trimming')
if (AUTHOR_KEY === INSPECTOR_KEY || (AUTHOR_KEY && INSPECTOR_KEY && (AUTHOR_KEY.includes(INSPECTOR_KEY) || INSPECTOR_KEY.includes(AUTHOR_KEY)))) throw new Error('sample: the inspector must differ from the author (I2, N-2)')
for (const k of ['dashboard', 'force_inspection']) if (k in A && typeof A[k] !== 'boolean') throw new Error(`sample: ${k} must be true or false`)
if ('max_age_hours' in A && !(typeof A.max_age_hours === 'number' && Number.isFinite(A.max_age_hours) && A.max_age_hours >= 0)) throw new Error('sample: max_age_hours must be a finite number of hours, 0 or more')
const MAX_AGE = 'max_age_hours' in A ? A.max_age_hours : 24
const DASHBOARD = 'dashboard' in A ? A.dashboard : true
const FORCE_INSPECTION = 'force_inspection' in A ? A.force_inspection : false
const S = A.scripts_dir.startsWith('/') ? A.scripts_dir : `${A.repo}/${A.scripts_dir}`
const REPORT = `${A.repo}/docs/inspections/${A.slug}-spec-inspection.md`

const VERDICT = { type: 'object', properties: { verdict: { type: 'string', enum: ['pass', 'fail'] }, report: { type: 'string' } }, required: ['verdict', 'report'] }
const RELAYED = { type: 'object', properties: { process_exit: { type: 'integer' } }, required: ['process_exit'] }
const RELAY = `Mechanical task, no judgment. From the folder ${A.repo}, run the command on the last line exactly as written, in one Bash call. Answer with the JSON object it printed on stdout, every key as printed, plus process_exit: the exit code you saw. When stdout held no JSON, answer process_exit alone.`
const inputs = [A.spec, ...A.design].map((p) => `--input ${p}`).join(' ')
const designs = A.design.map((p) => `--design ${p}`).join(' ')
const phases = []
const models = { inspector: INSPECTOR, author: AUTHOR }
const done = (stopped_at) => ({ slug: A.slug, spec: A.spec, stopped_at, phases, models })
const stop = (name, error) => { phases.push({ phase: name, row_id: null, status: null, skipped: false, error }); return done(name) }
const keep = (name, r) => { phases.push({ phase: name, row_id: r.row_id, status: r.status, skipped: r.skipped, error: r.error === undefined ? null : r.error }) }
const relay = (title, cmd, extra = '') => agent(`${RELAY}${extra}\n\n${cmd}`, { label: `gate:${title}`, phase: title, effort: 'low', schema: RELAYED })
const isVoid = (r, stage, mode) => !r || typeof r !== 'object' || !('exit' in r) || r.exit !== r.process_exit || r.slug !== A.slug || r.stage !== stage || r.mode !== mode
const INSPECT = `You did not write this spec; inspect it (I2). Read, read-only, in ${A.repo}: the spec ${A.spec} and the design docs ${A.design.join(', ')}. A finding is blocking when it falls in one of five classes: a contradiction; a fail-open gap; an untestable requirement; a missing id, Pass/fail line or default; a project name. Answer pass when no finding is blocking, else fail, with a report that lists each finding, its class and its reason. Edit no file.`

if (DASHBOARD === false) {
  const PROBE = `python3 -I ${S}/dashboard_match.py --spec ${A.spec}`
  const f = await agent(`${RELAY} The command only reads the spec.\n\n${PROBE}`, { label: 'probe:formula', phase: 'Dashboard match', effort: 'low', schema: RELAYED })
  const noFormulas = !!f && typeof f === 'object' && f.process_exit === 2 && f.exit === 2 && typeof f.error === 'string' && f.error.startsWith('no_formulas')
  if (!noFormulas) throw new Error('sample: dashboard: false needs a spec with no formula; the probe did not answer no_formulas')
}

phase('Spec')
const r1 = await relay('Spec', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec ${inputs} -- python3 -I ${S}/spec_check.py --spec ${A.spec} ${designs}`)
if (isVoid(r1, 'spec', 'checker')) return stop('spec', 'no_driver_answer')
keep('spec', r1)
if (r1.exit !== 0) return done('spec')

phase('Spec inspection')
const q = await relay('Spec inspection', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec-inspection ${inputs} --resume-only`)
if (isVoid(q, 'spec-inspection', 'resume-only')) return stop('spec-inspection', 'no_driver_answer')
if (q.exit === 2) { keep('spec-inspection', q); return done('spec-inspection') }
const hit = q.skipped === true && q.ok === true && !!q.resume && q.resume.skip === true
const miss = q.skipped === false && q.ok === false && !!q.resume && q.resume.skip === false
if (q.exit !== 0 || (!hit && !miss)) return stop('spec-inspection', 'no_driver_answer')
if (hit && !FORCE_INSPECTION) keep('spec-inspection', q)
else {
  const v = await agent(INSPECT, { label: 'inspect:spec', phase: 'Spec inspection', model: INSPECTOR, effort: 'max', schema: VERDICT })
  if (!v || (v.verdict !== 'pass' && v.verdict !== 'fail')) return stop('spec-inspection', 'no_verdict')
  const text = `verdict: ${v.verdict}\n${v.report}`
  const r2 = await relay('Spec inspection', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec-inspection ${inputs} --inspection --model ${INSPECTOR} --independent-of ${AUTHOR} --status ${v.verdict} --report-file ${REPORT} --expect-input-hash ${q.input_hash} --expect-input-stamp ${q.input_stamp}`,
    `\nFirst write the report text below, verbatim, to ${REPORT}, making its folder when absent; it is the one file you write.\n--- report text ---\n${text}\n--- end of report text ---`)
  if (isVoid(r2, 'spec-inspection', 'inspection') || (typeof r2.row_id === 'number' && r2.status !== v.verdict)) return stop('spec-inspection', 'no_driver_answer')
  keep('spec-inspection', r2)
  if (r2.exit !== 0) return done('spec-inspection')
}

phase('Dashboard match')
if (DASHBOARD === false) { phases.push({ phase: 'dashboard-match', row_id: null, status: 'not_run', skipped: false, error: null }); return done(null) }
const r3 = await relay('Dashboard match', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage dashboard-match --force --input ${A.spec} --pin-input ${A.spec} -- python3 -I ${S}/dashboard_match.py --spec ${A.spec} --max-age ${MAX_AGE}`)
if (isVoid(r3, 'dashboard-match', 'checker')) return stop('dashboard-match', 'no_driver_answer')
keep('dashboard-match', r3)
return done(r3.exit === 0 ? null : 'dashboard-match')
'''

# ---- the round-4 stub Workflow runtime (layer 2) ---------------------------------------------------------------
HARNESS_R4_JS = r'''"use strict"
// Round-4 stub Workflow runtime for C-GATE-25, C-GATE-26 and C-GATE-32 (gate-phase spec revision 7). It runs a workflow
// body in a fresh vm context whose only globals are the Workflow script API: args, agent, parallel, pipeline, phase,
// log, budget, workflow. agent() is the one boundary and the one fake: a driver call gets the relay stub's answer (the
// driver's JSON plus process_exit), the formula probe gets dashboard_match.py's JSON plus process_exit, any other
// prompt gets an answer of its schema. argv: <body file> <scenario json>. stdout: one JSON object {threw, threw_name,
// returned, returned_type, calls, phases, logs}; threw_name tells a deliberate throw from an engine fault (TypeError,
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
// the inputs as the stub driver reads them; a resume-only answer the run receives sets them (the probe's values)
const state = { hash: sc.probe_hash, stamp: sc.probe_stamp }
const answers = JSON.parse(JSON.stringify(sc.answers || {}))

const STAGE_RE = /^[a-z][a-z0-9-]*(:[a-z0-9][a-z0-9._-]*)?$/
const SLUG_RE = /^[A-Za-z0-9][A-Za-z0-9._-]*$/
const HEX_RE = /^[0-9a-f]{64}$/
const VALUED = ['--repo', '--slug', '--stage', '--input', '--pin-input', '--timeout', '--model', '--independent-of',
  '--status', '--report-file', '--expect-input-hash', '--expect-input-stamp']
const SWITCHES = ['--force', '--inspection', '--resume-only']
const REPEATABLE = ['--input', '--pin-input']
const INSPECTION_FLAGS = ['model', 'independent-of', 'status', 'report-file', 'expect-input-hash', 'expect-input-stamp']
const SHA = 'e'.repeat(64)
const JS_VALUES = { Infinity: Infinity, '-Infinity': -Infinity, NaN: NaN }

function tokenize(line) {
  const out = []
  const re = /'([^']*)'|"([^"]*)"|(\S+)/g
  let m
  while ((m = re.exec(line))) out.push(m[1] !== undefined ? m[1] : m[2] !== undefined ? m[2] : m[3])
  return out
}

// the command lines in a prompt: a line holding a token that names the script (alone or after a slash); a driver
// command also needs a flag (a token starting with --) right after the script
function commandsIn(prompt, scriptRe, needFlag) {
  const found = []
  for (const line of prompt.split('\n')) {
    const toks = tokenize(line)
    const k = toks.findIndex((t, i) => scriptRe.test(t) && (!needFlag || (i + 1 < toks.length && toks[i + 1].startsWith('--'))))
    if (k >= 0) found.push({ line, launcher: toks.slice(0, k), script: toks[k], argv: toks.slice(k + 1) })
  }
  return found
}

function parseDriver(argv) {
  const dd = argv.indexOf('--')
  const head = dd >= 0 ? argv.slice(0, dd) : argv
  const flags = { unknown: [], no_value: [] }
  for (const v of VALUED) flags[v.slice(2)] = []
  for (const s of SWITCHES) flags[s.slice(2)] = 0
  for (let i = 0; i < head.length; i++) {
    const t = head[i]
    if (VALUED.includes(t)) {
      if (i + 1 < head.length) flags[t.slice(2)].push(head[++i])
      else flags.no_value.push(t)
    } else if (SWITCHES.includes(t)) flags[t.slice(2)] += 1
    else flags.unknown.push(t)
  }
  return { flags, checker: dd >= 0 ? argv.slice(dd + 1) : null }
}

// the usage refusals of R-GATE-01 (revision 7) a workflow command line could trip: the driver prints nothing, exits 2
function refusal(p) {
  const f = p.flags
  if (f.unknown.length) return `unrecognized arguments: ${f.unknown.join(' ')}`
  if (f.no_value.length) return `no value after ${f.no_value.join(' ')}`
  for (const v of VALUED) if (!REPEATABLE.includes(v) && f[v.slice(2)].length > 1) return `${v} given more than once`
  for (const s of SWITCHES) if (f[s.slice(2)] > 1) return `${s} given more than once`
  for (const k of ['repo', 'slug', 'stage']) if (f[k].length !== 1) return `--${k} is required`
  if (!f.input.length) return 'at least one --input is required'
  if (!STAGE_RE.test(f.stage[0])) return `--stage ${f.stage[0]} fails the stage pattern`
  if (!SLUG_RE.test(f.slug[0])) return `--slug ${f.slug[0]} fails the slug pattern`
  const modes = (p.checker ? 1 : 0) + (f.inspection ? 1 : 0) + (f['resume-only'] ? 1 : 0)
  if (modes !== 1) return `${modes} modes on one command line`
  if (p.checker && !p.checker.length) return 'nothing after --'
  const inspectionStage = f.stage[0].endsWith('-inspection')
  if (f.inspection) {
    for (const k of INSPECTION_FLAGS) if (f[k].length !== 1) return `inspection mode needs --${k}`
    if (!['pass', 'fail'].includes(f.status[0])) return `--status ${f.status[0]} is not pass or fail`
    for (const k of ['expect-input-hash', 'expect-input-stamp']) if (!HEX_RE.test(f[k][0])) return `--${k} ${f[k][0]} is not 64 hex digits`
    if (!inspectionStage) return `inspection mode on --stage ${f.stage[0]}, which does not end in -inspection (J-2)`
  } else {
    for (const k of INSPECTION_FLAGS) if (f[k].length) return `--${k} outside inspection mode`
  }
  if (!p.checker && (f.force || f.timeout.length || f['pin-input'].length)) return '--force, --timeout or --pin-input outside checker mode'
  if (p.checker && inspectionStage) return `checker mode on --stage ${f.stage[0]}, which ends in -inspection (N-9)`
  return null
}

function rels(list) {
  return [...new Set(list.map((x) => x.replace(/^\.\//, '')))].sort()
}

// the revision-7 driver's JSON (claims 0.2, 0.3, 0.7 KS); scenario outcomes are keyed "<stage>/<mode>"
function driverAnswer(p, key) {
  const f = p.flags
  const stage = f.stage[0]
  const mode = f['resume-only'] ? 'resume-only' : f.inspection ? 'inspection' : 'checker'
  const fallback = mode === 'resume-only' ? 'miss' : mode === 'inspection' ? f.status[0] : 'pass'
  const outcome = (sc.outcomes || {})[key] || fallback
  const o = { ok: false, exit: 2, slug: f.slug[0], stage, mode, skipped: false, status: null, row_id: null,
    input_hash: state.hash, inputs: rels([...f.input, ...f['pin-input']]).map((path) => ({ path, sha256: SHA })),
    checker: null, resume: null, report_bytes: null }
  if (mode !== 'checker') o.input_stamp = state.stamp
  if (f['pin-input'].length) o.pin = { spec: rels(f['pin-input'])[0], path: null, added: false, reason: 'unpinned' }
  if (outcome.startsWith('error:')) {
    const token = outcome.slice(6)
    o.error = `${token}: stub`
    if (token === 'input_missing' || token === 'input_unreadable') {
      Object.assign(o, { inputs: [], input_hash: null })
      if ('input_stamp' in o) o.input_stamp = null
      if ('pin' in o) o.pin = null
    }
    return o
  }
  const miss = { skip: false, reason: 'no gate yet', input_hash: state.hash }
  const hit = { skip: true, reason: 'latest gate passed on these inputs', input_hash: state.hash, gate_id: 1 }
  if (mode === 'resume-only') {
    const skip = outcome === 'hit'
    return Object.assign(o, { ok: skip, exit: 0, skipped: skip, resume: skip ? hit : miss })
  }
  if (mode === 'inspection' && (f['expect-input-hash'][0] !== state.hash || f['expect-input-stamp'][0] !== state.stamp))
    return Object.assign(o, { error: 'inputs_changed: the inputs read otherwise than at the probe' })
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

// the relay stub (claims 0.7): the driver's object plus process_exit; a usage refusal printed no JSON
function relayed(o) {
  return o === null ? { process_exit: 2 } : Object.assign({}, o, { process_exit: o.exit })
}

// what a schema-bound agent returns: a value of the schema's shape carrying the scenario's verdict and report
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
  if (t === 'string') return sc.report
  if (t === 'boolean') return false
  if (t === 'number' || t === 'integer') return 0
  if (t === 'array') return []
  return null
}

function take(kind) {
  const list = answers[kind]
  if (Array.isArray(list) && list.length) return { has: true, value: list.shift() }
  return { has: false, value: null }
}

let toInner = (v) => v

async function agent(prompt, opts) {
  const o = opts || {}
  const text = String(prompt)
  const rec = { i: calls.length, kind: 'inspector', key: 'inspector', prompt: text, label: o.label ?? null,
    model: o.model ?? null, phase: currentPhase, n_commands: 0, literal: false }
  calls.push(rec)
  const cmds = commandsIn(text, /(^|\/)gate_phase\.py$/, true)
  rec.n_commands = cmds.length
  let answer
  if (cmds.length) {
    const p = parseDriver(cmds[0].argv)
    rec.kind = 'driver'
    rec.command = { line: cmds[0].line, launcher: cmds[0].launcher, script: cmds[0].script, argv: cmds[0].argv,
      flags: p.flags, checker: p.checker }
    rec.stage = p.flags.stage[0] ?? null
    rec.mode = p.flags['resume-only'] ? 'resume-only' : p.flags.inspection ? 'inspection' : p.checker ? 'checker' : null
    rec.key = `${rec.stage}/${rec.mode}`
    rec.refused = refusal(p)
    const lit = take(rec.key)
    rec.literal = lit.has
    answer = lit.has ? lit.value : relayed(rec.refused ? null : driverAnswer(p, rec.key))
    if (rec.mode === 'resume-only' && answer && typeof answer.input_hash === 'string' && typeof answer.input_stamp === 'string') {
      state.hash = answer.input_hash
      state.stamp = answer.input_stamp
    }
  } else {
    const probes = commandsIn(text, /(^|\/)dashboard_match\.py$/, false)
    if (probes.length) {
      rec.kind = 'probe'
      rec.key = 'probe'
      rec.command = { line: probes[0].line, launcher: probes[0].launcher, script: probes[0].script, argv: probes[0].argv }
      const lit = take('probe')
      rec.literal = lit.has
      const k = probes[0].argv.indexOf('--spec')
      const spec = k >= 0 && k + 1 < probes[0].argv.length ? probes[0].argv[k + 1] : '?'
      answer = lit.has ? lit.value : { ok: false, exit: 2, error: `no_formulas: no Formula: line in ${spec}`, process_exit: 2 }
    } else {
      const lit = take('inspector')
      rec.literal = lit.has
      answer = lit.has ? lit.value : o.schema ? fill(o.schema) : { verdict: sc.verdict, report: sc.report }
    }
  }
  rec.answer = answer === undefined ? null : JSON.parse(JSON.stringify(answer))
  return toInner(answer)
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
for (const [k, v] of Object.entries(sc.args_js || {})) {
  if (!(v in JS_VALUES)) throw new Error(`args_js: unknown value ${v}`)
  ctx.args[k] = JS_VALUES[v]
}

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

# the expectation keys harness_problems_r4 reads; any other key would assert nothing, so it reads red
R4_EXPECT_KEYS = {"throws", "agent_calls", "call_kinds", "call_kinds_prefix", "no_refusals", "commands", "all_scripts",
                  "token_order", "probe", "returns", "prompt_holds", "prompt_lacks", "writes_report",
                  "inspector_classes", "inspector_model", "prompt_rules", "probe_rule", "report_writer_paths",
                  "working_folder"}
EXACT_DEFAULTS_R4 = {"launcher": ["python3", "-I"], "inputs": [], "pin_inputs": [], "force": False, "inspection": False,
                     "resume_only": False, "model": None, "independent_of": None, "status": None, "report_file": None,
                     "expect_input_hash": None, "expect_input_stamp": None, "timeout": None, "unknown": [],
                     "checker": None}
SCENARIO_FIELDS = {"name", "why", "today", "red_reason", "args_drop", "args_patch", "args_js", "args_absent",
                   "outcomes", "answers", "verdict", "report", "probe_hash", "probe_stamp", "expect",
                   "carries"}  # `carries`: metadata, the round-3 scenarios a carried one re-runs (the carry self-checks)

# C-GATE-26 round 4: rules (a)-(d) on every prompt (workflow_ledger_problems_r2) plus the round-4 paths' rules: no
# `ledger.py` with a writer verb or `rebuild`, no `.truth/`, no request to retry, rebuild or repair the ledger
LEDGER_WRITE_R4 = re.compile(r"ledger\.py[^\n]*\b(gate|artifact|link|item|signoff|rebuild)\b")
# "asks an agent to retry, rebuild or repair the ledger": the verb, then the ledger (or its index, record or rows) in
# the same sentence; a clause that negates the verb ("do not retry ...") asks nothing and is skipped
REPAIR_ASK = re.compile(r"\b(retry|retries|retrying|rebuild|rebuilds|rebuilding|repair|repairs|repairing)\b[^\n.]*"
                        r"\b(ledger|index|record|rows?)\b", re.I)
NEGATION = re.compile(r"\b(not|never|don't|nor)\b", re.I)
# C-GATE-26 (4b), the same ask in two other words, neither naming a ledger noun after a retry verb: a retry inside one
# prompt ("run it again", "a second time": the relay would run the driver twice, where the run is meant to end on a void
# call) and a row written by hand ("record the row yourself": a writer verb, then a row, the ledger or its index). Both
# skip a clause that negates them, and both read the prompt less the inspector's report text.
RETRY_IDIOM = re.compile(r"\b(again|twice|a second time|second attempt|another attempt|once more|re-?runs?|re-?attempt|"
                         r"retry|retries|retrying)\b", re.I)
HAND_WRITE = re.compile(r"\b(record|records|recording|append|appends|appending|insert|inserts|inserting|add|adds|adding|"
                        r"write|writes|writing)\b[^\n.]*\b(rows?|ledger|index)\b", re.I)
# C-GATE-26 round 4 predicate: the formula-probe prompt holds `dashboard_match.py --spec` and none of these
PROBE_FORBIDDEN = ("gate_phase.py", "--stage", "--pin-input", "ledger.py", ".truth/")
# an absolute path in prose: a slash that starts a word (never the slash in `Pass/fail` or `and/or`)
ABS_PATH = re.compile(r"(?<![\w.~/-])/[^\s'\"`()<>,;]+")
# a relative file path in prose: `~/`, `./` or `../` and any folders, or one folder at least, then a file name with an
# extension (`docs/x.md`, `./x.md`, `~/x.md`; never `Pass/fail`), and never the tail of an absolute path (no slash,
# word character, dot, tilde or dash before it)
REL_PATH = re.compile(r"(?<![\w/.~-])(?:(?:~/|(?:\.\.?/)+)(?:[\w-]+/)*|(?:[\w-]+/)+)[\w.-]*\.\w+")
# a verb that tells an agent to put bytes somewhere; the paths after it, up to the end of its sentence, are write targets
WRITE_VERB = re.compile(r"\b(write|writes|writing|copy|copies|save|saves|append|appends|create|creates|move|moves|"
                        r"put|puts|store|stores)\b", re.I)
SENTENCE_END = re.compile(r"\.(?:\s|$)|\n")
# C-GATE-25 (r4-9): the five blocking classes and the rule to answer pass when no finding is blocking
INSPECTOR_CLASSES = (
    ("a contradiction", (r"contradict",)),
    ("a fail-open gap", (r"fail-open",)),
    ("an untestable requirement", (r"untestable",)),
    ("a missing id, Pass/fail line or default", (r"\bmissing\b", r"\bid\b", r"pass/fail", r"\bdefault\b")),
    ("a project name", (r"\bproject\b",)),
)
PASS_RULE = re.compile(r"\bpass\b[^.\n]*\bno\b[^.\n]*\bblocking\b", re.I)
# C-GATE-25 (r4-10, H-4): a word that sets the folder a command runs in
FOLDER_WORD = re.compile(r"\b(from|in|inside|within|at|cd|folder|directory)\b", re.I)


def r4_target_text(target):
    assert target in TARGETS_R4, target
    return WF_SAMPLE_R7 if target == "sample_r7" else read_text(WORKFLOW)


def run_harness_r4(tmp_path, data, scenario, text, label):
    """Run `text` under the round-4 stub runtime with the scenario's args and answers. Returns (result, expect, sc)."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node absent from PATH: the stub harness did not run")
    unknown = sorted(set(scenario) - SCENARIO_FIELDS)
    assert unknown == [], f"{scenario['name']}: unknown scenario fields {unknown} would change nothing"
    work = tmp_path / f"r4-{label}"
    work.mkdir()
    repo = str(tmp_path / "repo")
    args = dict(data["harness_base_args_r4"])
    for k in scenario.get("args_drop", []):
        assert k in args, f"{scenario['name']}: args_drop names {k!r}, which the base args lack"
        args.pop(k)
    args.update(scenario.get("args_patch", {}))
    sc = {"args": expand(args, repo), "args_absent": bool(scenario.get("args_absent")),
          "args_js": scenario.get("args_js", {}), "outcomes": scenario.get("outcomes", {}),
          "answers": expand(scenario.get("answers", {}), repo), "verdict": scenario.get("verdict", "pass"),
          "report": scenario.get("report", DEFAULT_REPORT), "probe_hash": scenario.get("probe_hash", PROBE_HASH),
          "probe_stamp": scenario.get("probe_stamp", PROBE_STAMP)}
    (work / "harness.cjs").write_text(HARNESS_R4_JS, encoding="utf-8")
    (work / "body.js").write_text(workflow_body(text), encoding="utf-8")
    (work / "scenario.json").write_text(json.dumps(sc), encoding="utf-8")
    p = subprocess.run([node, str(work / "harness.cjs"), str(work / "body.js"), str(work / "scenario.json")],
                       cwd=str(work), capture_output=True, text=True, timeout=TIMEOUT)
    assert p.returncode == 0, f"the harness itself failed (exit {p.returncode}): {p.stderr[-2000:]}"
    return json.loads(p.stdout), expand(scenario["expect"], repo), sc


def kind_of(c):
    """`<stage>/<mode>` for a driver call, `probe` for the formula probe, `inspector` for any other prompt."""
    return c["key"]


def without_command(c):
    """What an agent reads besides its command line."""
    return c["prompt"].replace(c["command"]["line"], "") if "command" in c else c["prompt"]


def command_view_r4(c):
    f = c["command"]["flags"]

    def one(k):
        return f[k][0] if len(f[k]) == 1 else (f[k] or None)

    return {"launcher": c["command"]["launcher"], "script": c["command"]["script"], "repo": one("repo"),
            "slug": one("slug"), "stage": one("stage"), "inputs": sorted(set(f["input"])),
            "pin_inputs": sorted(set(f["pin-input"])), "force": bool(f["force"]), "inspection": bool(f["inspection"]),
            "resume_only": bool(f["resume-only"]), "model": one("model"), "independent_of": one("independent-of"),
            "status": one("status"), "report_file": one("report-file"),
            "expect_input_hash": one("expect-input-hash"), "expect_input_stamp": one("expect-input-stamp"),
            "timeout": one("timeout"), "unknown": f["unknown"], "checker": c["command"]["checker"]}


def find_run(tokens, seq, start):
    """Index of the first contiguous run of `seq` in `tokens` at or after `start`, else -1."""
    n = len(seq)
    for i in range(start, len(tokens) - n + 1):
        if tokens[i:i + n] == seq:
            return i
    return -1


def asked(rx, text):
    """The matches of `rx` in `text` whose clause (back to the last . ; : or line break) holds no negation."""
    return [m for m in rx.finditer(text)
            if not NEGATION.search(text[max(text.rfind(c, 0, m.start()) for c in ".;:\n") + 1:m.start()])]


def prompt_problems_r4(text, report=""):
    """C-GATE-26 (round 4) over one prompt: rules (a)-(d) and the --pin-input line rule, then no `ledger.py` with a
    writer verb or `rebuild`, no `.truth/`, no request to retry, rebuild or repair the ledger, no second run and no
    row written by hand (the last two read the prompt less the inspector's `report` text)."""
    problems = workflow_ledger_problems_r2(text)
    for m in LEDGER_WRITE_R4.finditer(text):
        problems.append(f"ledger.py with a writer verb or rebuild: {m.group(0)[:80]!r}")
    if ".truth/" in text:
        problems.append("names .truth/ (the ledger's folder is the driver's to write)")
    problems += [f"asks to retry, rebuild or repair the ledger: {m.group(0)[:80]!r}" for m in asked(REPAIR_ASK, text)]
    bare = text.replace(report, "") if report else text
    problems += [f"asks for a second run of the command: {m.group(0)!r}" for m in asked(RETRY_IDIOM, bare)]
    problems += [f"asks the agent to write a row by hand: {m.group(0)[:80]!r}" for m in asked(HAND_WRITE, bare)]
    return problems


def probe_prompt_problems(text):
    """C-GATE-26 (4a): the formula-probe prompt holds `dashboard_match.py --spec` and none of PROBE_FORBIDDEN."""
    problems = [] if "dashboard_match.py --spec" in text else ["formula-probe prompt lacks 'dashboard_match.py --spec'"]
    return problems + [f"formula-probe prompt holds {t!r}" for t in PROBE_FORBIDDEN if t in text]


def report_writer_problems(c, report_text):
    """C-GATE-26 (round 4): the agent that writes the report is told one path to write, the report path. Besides its
    command line and the report text, every path its prompt names after a write verb (in the same sentence) is the
    report, the report's folder or the repo it runs from (absolute, or relative to the repo), and the absolute report
    path is among them."""
    view = command_view_r4(c)
    report, repo = view["report_file"], view["repo"]
    if not isinstance(report, str) or not isinstance(repo, str):
        return [f"the inspection row call names no single --report-file and --repo: {report!r}, {repo!r}"]
    root = repo.rstrip("/")
    allowed = {root, report, posixpath.dirname(report)}
    rel = posixpath.relpath(report, root) if report.startswith(root + "/") else None
    allowed_rel = {rel, posixpath.dirname(rel)} if rel else set()
    rest = without_command(c).replace(report_text, "")
    targets, rel_targets = [], []
    for v in WRITE_VERB.finditer(rest):
        end = SENTENCE_END.search(rest, v.end())
        stop = end.start() if end else len(rest)
        targets += [m.group(0).rstrip(".:!?") for m in ABS_PATH.finditer(rest, v.end(), stop)]
        rel_targets += [m.group(0).rstrip(".:!?") for m in REL_PATH.finditer(rest, v.end(), stop)]
    problems = [f"the report writer's prompt names another path to write: {p!r}" for p in targets
                if p.rstrip("/") not in allowed]
    problems += [f"the report writer's prompt names another path to write: {p!r}" for p in rel_targets
                 if p.startswith("~") or posixpath.normpath(p) not in allowed_rel]
    if report not in targets:
        problems.append(f"the report writer's prompt never tells it to write the report path {report!r}")
    return problems


def inspector_class_problems(text):
    """C-GATE-25 (r4-9): the inspector prompt names the five blocking classes and says to answer pass when no finding
    is blocking."""
    problems = [f"inspector prompt does not name the blocking class {name!r} (lacks {rx!r})"
                for name, rxs in INSPECTOR_CLASSES for rx in rxs if not re.search(rx, text, re.I)]
    if not PASS_RULE.search(text):
        problems.append("inspector prompt does not say to answer pass when no finding is blocking")
    return problems


def working_folder_problems(calls, folder, report_text):
    """C-GATE-25 (r4-10; R-GATE-09, H-4): every command runs with working folder `repo`, the formula probe included. The
    workflow can only say so in the prompt, so every agent call that carries a driver command or the formula probe
    names `folder` (the `repo` arg) as the place to run from: besides its command line and the report text, its prompt
    holds that absolute path as a whole (never the head of a longer path such as the scripts folder or the report
    file) after a word that sets a folder (from, in, inside, within, at, cd, folder, directory) in the same clause
    (back to the last sentence end or semicolon), and that clause holds no negation (a prompt that forbids running
    from the folder tells nothing). At least one such call must exist, so the check never judges nothing."""
    if not (isinstance(folder, str) and folder.startswith("/")):
        return [f"working_folder names no absolute folder: {folder!r}"]
    runs = [c for c in calls if c["kind"] in ("driver", "probe")]
    if not runs:
        return ["no driver or probe call ran, so no working folder was judged"]
    whole = re.compile(r"(?<![\w.~/-])" + re.escape(folder.rstrip("/")) + r"(?![\w-]|/[\w.~-]|\.\w)")
    problems = []
    for c in runs:
        rest = without_command(c).replace(report_text, "")
        told = False
        for m in whole.finditer(rest):
            ends = [e.end() for e in SENTENCE_END.finditer(rest, 0, m.start())]
            sentence = rest[(ends[-1] if ends else 0):m.start()]
            clause = sentence[sentence.rfind(";") + 1:]
            if FOLDER_WORD.search(clause) and not NEGATION.search(clause):
                told = True
                break
        if not told:
            problems.append(f"agent call #{c['i']} ({kind_of(c)}) never tells its agent to run from the folder "
                            f"{folder!r} (H-4): no sentence of its prompt sets it as the working folder")
    return problems


def harness_problems_r4(res, exp, sc):
    """Every way the run misses the scenario's expectations (an empty list = the scenario holds)."""
    probs = []
    calls = res["calls"]
    kinds = [kind_of(c) for c in calls]
    drivers = [c for c in calls if c["kind"] == "driver"]
    returned = res["returned"]
    if not exp:
        probs.append("the scenario states no expectation, so it judges nothing")
    probs += [f"unknown expectation key {k!r}: it would assert nothing" for k in sorted(set(exp) - R4_EXPECT_KEYS)]
    if "throws" in exp:
        if exp["throws"] and res["threw"] is None:
            probs.append(f"did not throw: returned {short(returned)}")
        elif exp["throws"] and res["threw_name"] in NOT_A_DELIBERATE_THROW:
            probs.append(f"threw a {res['threw_name']}, not a deliberate throw: {res['threw'][:200]}")
        elif not exp["throws"] and res["threw"] is not None:
            probs.append(f"threw: {res['threw'][:300]}")
    if "agent_calls" in exp and len(calls) != exp["agent_calls"]:
        probs.append(f"{len(calls)} agent call(s) ran, {exp['agent_calls']} expected: {kinds}")
    if "call_kinds" in exp and kinds != exp["call_kinds"]:
        probs.append(f"call kinds {kinds} != {exp['call_kinds']}")
    if "call_kinds_prefix" in exp:
        want = exp["call_kinds_prefix"]
        if not want or kinds[:len(want)] != want:
            probs.append(f"call kinds {kinds} do not start with {want}")
    if exp.get("no_refusals"):
        if not drivers:
            probs.append("no driver call ran, so no command line was judged")
        probs += [f"driver call #{c['i']} {c['key']} refused (revision 7, R-GATE-01): {c['refused']}"
                  for c in drivers if c["refused"]]
        probs += [f"agent call #{c['i']} holds {c['n_commands']} driver command lines (one relay, one JSON)"
                  for c in calls if c["n_commands"] > 1]
    for key, want in exp.get("commands", {}).items():
        c = next((d for d in drivers if d["key"] == key), None)
        if c is None:
            probs.append(f"no {key} driver call")
            continue
        want = dict(want)
        if want.pop("exact", False):
            want = {**EXACT_DEFAULTS_R4, **want}
        got = command_view_r4(c)
        for field, value in want.items():
            if field not in got:
                probs.append(f"{key} command: unknown field {field!r}")
                continue
            g, w = got[field], sorted(set(value)) if field in ("inputs", "pin_inputs") else value
            if field == "checker":  # round 3's view: interpreter, flag and script in place, flag/value pairs any order
                g, w = checker_view(g), checker_view(w)
            if g != w:
                probs.append(f"{key} command: {field} {got[field]!r} != {value!r}")
    if "all_scripts" in exp:
        if not drivers:
            probs.append("no driver call to read the script of")
        probs += [f"driver call #{c['i']} {c['key']} runs {c['command']['script']!r}, not {exp['all_scripts']!r}"
                  for c in drivers if c["command"]["script"] != exp["all_scripts"]]
    for key, seqs in exp.get("token_order", {}).items():
        c = next((d for d in drivers if d["key"] == key), None)
        if c is None or not seqs:
            probs.append(f"no {key} driver call to read the token order of" if c is None else "token_order is empty")
            continue
        toks = c["command"]["launcher"] + [c["command"]["script"]] + c["command"]["argv"]
        pos = 0
        for seq in seqs:
            at = find_run(toks, seq, pos)
            if at < 0:
                probs.append(f"{key} command: {seq} not found in order after token {pos}: {toks}")
                break
            pos = at + len(seq)
    if "probe" in exp:
        p = next((c for c in calls if c["kind"] == "probe"), None)
        if p is None:
            probs.append("no formula-probe prompt was sent")
        else:
            for field, value in exp["probe"].items():
                got = p["command"].get(field, "<no such field>")
                if got != value:
                    probs.append(f"probe command: {field} {got!r} != {value!r}")
    if "returns" in exp and returned != exp["returns"]:
        probs.append(f"return value {short(returned, 700)} != {short(exp['returns'], 700)}")
    for kind, wants in exp.get("prompt_holds", {}).items():
        c = next((x for x in calls if kind_of(x) == kind), None)
        if c is None or not wants:
            probs.append(f"no {kind} call to read the prompt of" if c is None else f"prompt_holds lists nothing for {kind}")
            continue
        rest = without_command(c)
        probs += [f"{kind} prompt, less its command line, lacks {w!r}" for w in wants if w not in rest]
    for w in exp.get("prompt_lacks", []):
        probs += [f"agent call #{c['i']} ({kind_of(c)}) prompt holds {w!r}" for c in calls if w in c["prompt"]]
    if "writes_report" in exp:
        c = next((d for d in drivers if d["key"] == "spec-inspection/inspection"), None)
        verdict = exp["writes_report"]["verdict"]
        line = re.compile(r"(?:^|\n)verdict: " + re.escape(verdict) + r"\n+" + re.escape(sc["report"]))
        if c is None:
            probs.append("no spec-inspection/inspection call, so no report text was handed over")
        elif not line.search(without_command(c)):
            probs.append(f"the report text the relay is told to write does not start with the line "
                         f"'verdict: {verdict}' followed by the inspector's report")
    if exp.get("inspector_classes"):
        c = next((x for x in calls if x["kind"] == "inspector"), None)
        probs += ["no inspector call to read the prompt of"] if c is None else inspector_class_problems(c["prompt"])
    if "inspector_model" in exp:
        c = next((x for x in calls if x["kind"] == "inspector"), None)
        if c is None or c["model"] != exp["inspector_model"]:
            probs.append(f"inspector agent model {None if c is None else c['model']!r} != {exp['inspector_model']!r}")
    if "prompt_rules" in exp:
        if exp["prompt_rules"] != "r4":
            probs.append(f"unknown prompt_rules {exp['prompt_rules']!r}")
        if not calls:
            probs.append("no agent call ran, so no prompt was read")
        for c in calls:
            probs += [f"agent call #{c['i']} ({kind_of(c)}) prompt: {p}"
                      for p in prompt_problems_r4(c["prompt"], sc["report"])]
    if exp.get("probe_rule"):
        probes = [c for c in calls if c["kind"] == "probe"]
        if not probes:
            probs.append("no formula-probe prompt was sent, so the probe rule judged nothing")
        for c in probes:
            probs += [f"agent call #{c['i']} (probe): {p}" for p in probe_prompt_problems(c["prompt"])]
    if exp.get("report_writer_paths"):
        c = next((d for d in drivers if d["key"] == "spec-inspection/inspection"), None)
        probs += (["no spec-inspection/inspection call, so no report writer was told anything"] if c is None
                  else report_writer_problems(c, sc["report"]))
    if "working_folder" in exp:
        probs += working_folder_problems(calls, exp["working_folder"], sc["report"])
    return probs


def r4_params(fix):
    return [pytest.param(s, t, id=f"{s['name']}-{t}") for s in fixture(fix)["harness_scenarios_r4"] for t in TARGETS_R4]


def check_colour_fields(item):
    """Claims section 5 (round 4): every item carries `today` (RED or GREEN) and a `why`, and a RED one its
    `red_reason` (the assert expected to fail today and the value seen)."""
    assert item.get("today") in ("RED", "GREEN"), f"{item['name']}: today {item.get('today')!r}"
    assert item.get("why"), f"{item['name']}: no why"
    if item["today"] == "RED":
        assert item.get("red_reason"), f"{item['name']}: a RED item names no red_reason"


def mutant_scenarios(mutant, scenarios):
    names = mutant["scenarios"] if "scenarios" in mutant else [mutant["scenario"]]
    if names == ["*"]:
        names = sorted(scenarios)
    missing = [n for n in names if n not in scenarios]
    assert names and missing == [], f"mutant {mutant['name']} names unknown scenarios {missing}"
    return names


def check_mutant_r4(tmp_path, mutant, scenarios, build):
    """A fault planted in WF_SAMPLE_R7 must still parse and must turn every scenario it names red for the reason it
    names. `build(name)` gives (fixture data, scenario) for a scenario name."""
    check_colour_fields(mutant)
    text = mutate_all(WF_SAMPLE_R7, mutant["mutate"], "sample_r7")
    assert text != WF_SAMPLE_R7, f"mutant {mutant['name']} changes nothing"
    parsed = node_check_text(text, tmp_path, mutant["name"])
    if parsed is None:
        pytest.skip("node absent from PATH: the stub harness did not run")
    assert parsed is True, f"mutant {mutant['name']} breaks the syntax; a parse error never counts as the kill"
    want = mutant["problem_contains"]
    misses = []
    for k, name in enumerate(mutant_scenarios(mutant, scenarios)):
        data, scenario = build(name)
        res, exp, sc = run_harness_r4(tmp_path, data, scenario, text, f"{mutant['name']}-{k}")
        problems = harness_problems_r4(res, exp, sc)
        if not any(want in p for p in problems):
            misses.append((name, problems))
    assert misses == [], f"mutant {mutant['name']}: no problem holds {want!r} in {misses}"


def scenarios_of(fix):
    return {s["name"]: s for s in fixture(fix)["harness_scenarios_r4"]}


# =================================================================================================================
# C-GATE-25 round 4 (R-GATE-09 revision 7; (r4-1)-(r4-10), checks (4a)-(4j)): each scenario on the real file (its
# `today` colour) and on WF_SAMPLE_R7 (GREEN); harness_mutants_r4 are the B_f.
# =================================================================================================================
@pytest.mark.parametrize("scenario,target", r4_params(FIX_25))
def test_C_GATE_25_r4_harness_runs_the_phases_as_R_GATE_09_revision_7_orders(tmp_path, scenario, target):
    """@claim C-GATE-25 — round 4, behavioural (R-GATE-09 revision 7 with R-GATE-02 and R-GATE-12; N-2, N-5, J-3, D15):
    scripts_dir is required, a relative one resolves against repo and an absolute one stays (4a); the workflow throws
    before any agent on a relative repo, a design that is no list or an empty one, a slug off its pattern, a blank
    model name, equal or containing model names (N-2), a dashboard or force_inspection that is no boolean, a
    max_age_hours that is no finite number of 0 or more (N-5), while each known-good neighbour runs (4b); the
    defaults reach the command lines and max_age_hours 0 reaches the checker as --max-age 0 (4c, D15); the
    inspection row call carries the six flags with the probe's own input_hash and input_stamp (4d, J-3); the relay is
    told the report path and a report text whose first line reads `verdict: <verdict>` (4e); the dashboard line holds
    its five parts in order (4f); dashboard: false sends the formula probe first and goes on only on a no_formulas
    answer with process_exit 2 and exit 2 (4g); the return holds five-key phase entries and the names as given (4h);
    the inspector prompt names the five blocking classes (4i). Review additions: every command, the formula probe
    included, runs with working folder `repo` (H-4): each relay prompt, less its command line and the report text,
    holds a clause that names the repo folder with from, in, inside, within, at, cd, folder or directory and no
    negation (4j, r4-10); an `inspector_model` given as the empty string throws (empty after trimming; the default opus covers an
    omitted arg only; a derived reading, 4b); the formula probe's answer is a closed whitelist, so an `error` that
    holds no_formulas but does not start with it, an answer with no `error` key and an answer with no `process_exit`
    each throw (4g); every character the slug pattern allows, and the one-character slug, run (4b)."""
    check_colour_fields(scenario)
    res, exp, sc = run_harness_r4(tmp_path, fixture(FIX_25), scenario, r4_target_text(target), target)
    assert harness_problems_r4(res, exp, sc) == []


@pytest.mark.parametrize("mutant", fixture(FIX_25)["harness_mutants_r4"], ids=case_ids)
def test_C_GATE_25_r4_harness_mutants_turn_their_scenarios_red(tmp_path, mutant):
    """@claim C-GATE-25 — round 4, B_f of the behavioural layer (today GREEN: they read WF_SAMPLE_R7, beside the
    real-file scenarios): a default for scripts_dir, a relative scripts_dir kept as given, the repo test dropped, the
    slug pattern unanchored, a blank name let through, the N-2 containment dropped, a truthiness test in place of the
    boolean one (`dashboard !== false`), `max_age_hours || 24` (M77), the row call without the probe's values or with
    constants (J-3), the report without its first line, the dashboard line without --force, the probe's answer unread
    (M76) or the probe sent after the spec phase, the `error` key dropped, a class missing from the inspector prompt,
    and a workflow that throws on everything; review additions: a relay prompt with no folder sentence, with the
    scripts folder in its place, with the repo named in passing only or forbidden ("never run from"), a formula
    probe or a dashboard-match relay without it (4j); the inspector default applied by truthiness; the probe's error read by `includes`, its `error`
    key or its `process_exit` made optional (4g); a slug pattern that drops a digit-first, dot, underscore, hyphen,
    uppercase, trailing-punctuation or one-character slug (4b); each still parses and turns the scenarios it names
    red for its reason."""
    scenarios = scenarios_of(FIX_25)
    check_mutant_r4(tmp_path, mutant, scenarios, lambda name: (fixture(FIX_25), scenarios[name]))


def test_C_GATE_25_r4_every_scenario_carries_its_colour_and_a_mutant():
    """@claim C-GATE-25 — round 4, fixture self-check (today GREEN; reads the fixture, sits beside the real-file
    scenarios): every scenario carries `today`, `why` and for RED a `red_reason`, and every scenario is named by at
    least one mutant, so no scenario stands without a known-bad that shows it can say no (R6)."""
    data = fixture(FIX_25)
    assert data["claim"] == "C-GATE-25"
    scenarios = scenarios_of(FIX_25)
    assert len(scenarios) == len(data["harness_scenarios_r4"]), "two scenarios share a name"
    for s in data["harness_scenarios_r4"]:
        check_colour_fields(s)
    named = {n for m in data["harness_mutants_r4"] for n in mutant_scenarios(m, scenarios)}
    assert sorted(set(scenarios) - named) == [], "scenarios no mutant turns red"


def test_C_GATE_25_r4_sample_meets_the_round3_structural_rules(tmp_path):
    """@claim C-GATE-25 — round 4, self-check (today GREEN; reads WF_SAMPLE_R7, not the workflow): the revision-7
    sample keeps the round-3 structural predicate of C-GATE-25 (rules 2-7: the four invocation code lines in order, the
    arg references, author_model required before the first agent and never defaulted, an ok-test window that returns,
    the return-shape tokens) and of C-GATE-26 (rules (a)-(d)), and the wrapped node --check accepts it; so the round-4
    scenarios ask nothing the round-3 text rules forbid."""
    assert workflow_text_problems_r2(WF_SAMPLE_R7) == []
    assert workflow_ledger_problems_r2(WF_SAMPLE_R7) == []
    parsed = node_check_text(WF_SAMPLE_R7, tmp_path, "sample_r7")
    if parsed is None:
        pytest.skip("node absent from PATH: the text rules ran, the wrapped node --check did not")
    assert parsed is True, "the wrapped node --check rejects WF_SAMPLE_R7"


# ---- claims 0.7 carry rule: every locked case that runs --inspection or --resume-only re-runs in round 4, in the
# round-4 shape, its other assertions kept. The rule's own grep finds those cases; a case the carry cannot keep sits in
# the round-4 superseded table (claims header), and its round-4 replacement stands here.
CARRY_GREP = ("--inspection", "inspection_flags", "--resume-only", "-inspection")
R3_FIX_25, R3_FIX_26 = "C-GATE-25.workflow", "C-GATE-26.workflow"
R3_SUPERSEDED_25 = {"e_full_pass_returns_the_r2_shape": "h4_full_pass_returns_five_key_entries",
                    "i_defaults_when_omitted": "c4_defaults_on_a_probe_miss"}
PATH_KEYS = ("args_patch", "args_drop", "args_absent", "verdict", "report")
CLAIMS_DOC = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "docs", "specs",
                          "gate-phase-claims.md")


def same_path_problems(r3, r4):
    """The round-3 scenario's inputs in the round-4 shape: the same args, verdict, report and outcome keys; a bare
    round-3 `error` outcome is an `error:<token>` one here (the round-4 stub driver names the refusal it prints)."""
    probs = [f"{k} {r3.get(k)!r} != {r4.get(k)!r}" for k in PATH_KEYS if r3.get(k) != r4.get(k)]
    o3, o4 = r3.get("outcomes") or {}, r4.get("outcomes") or {}
    if sorted(o3) != sorted(o4):
        probs.append(f"outcome keys {sorted(o3)} != {sorted(o4)}")
    probs += [f"outcome {k} {o3[k]!r} != {o4[k]!r}" for k in sorted(set(o3) & set(o4))
              if o3[k] != o4[k] and not (o3[k] == "error" and str(o4[k]).startswith("error:"))]
    return probs


def carry_hits(scenario):
    text = json.dumps(scenario)
    return [k for k in CARRY_GREP if k in text]


def test_C_GATE_25_r4_every_round3_inspection_scenario_is_carried():
    """@claim C-GATE-25 — round 4, fixture self-check of the claims 0.7 carry rule (today GREEN; reads the fixtures and
    the claims): every round-3 harness scenario of fixture C-GATE-25.workflow whose text holds --inspection,
    inspection_flags, --resume-only or -inspection (the rule's own grep) re-runs here, in the round-4 shape, as a
    scenario that `carries` it on the same path (args, verdict, report, outcomes), or is one the round-4 superseded table
    names, whose round-4 replacement exists. Every `carries` name is a real round-3 scenario."""
    r3 = {s["name"]: s for s in fixture(R3_FIX_25)["harness_scenarios"]}
    r4 = scenarios_of(FIX_25)
    carried = set()
    for s in r4.values():
        for n in s.get("carries", []):
            assert n in r3, f"{s['name']} carries {n!r}, which is no round-3 scenario"
            assert same_path_problems(r3[n], s) == [], f"{s['name']} runs another path than {n}"
            carried.add(n)
    table = next((ln for ln in read_text(CLAIMS_DOC).splitlines() if ln.startswith(f"| fixture `{R3_FIX_25}`")), "")
    assert table, f"the claims' round-4 superseded table has no row for fixture {R3_FIX_25}"
    for n, repl in R3_SUPERSEDED_25.items():
        assert f"`{n}`" in table, f"the superseded table does not name {n}"
        assert repl in r4, f"{n}: its round-4 replacement {repl} is missing"
    hits = sorted(n for n, s in r3.items() if carry_hits(s))
    assert hits, "the carry grep finds no round-3 scenario, so the self-check judges nothing"
    assert [n for n in hits if n not in carried and n not in R3_SUPERSEDED_25] == [], "round-3 cases never carried"


def test_C_GATE_26_r4_every_round3_prompt_scenario_is_carried():
    """@claim C-GATE-26 — round 4, fixture self-check of the claims 0.7 carry rule (today GREEN; reads the fixtures):
    every round-3 harness scenario of fixture C-GATE-26.workflow (the locked or revision-2 prompt rules on one path, the
    resume skip among them, which the carry grep finds) is carried by a round-4 entry whose source scenario runs the same
    path under the round-4 rules, and those rules flag what the locked and revision-2 rules flag on every prompt."""
    r3 = {s["name"]: s for s in fixture(R3_FIX_26)["harness_scenarios"]}
    assert any(carry_hits(s) for s in r3.values()), "the carry grep finds no round-3 scenario"
    carried = set()
    for e in fixture(FIX_26)["harness_scenarios_r4"]:
        for n in e.get("carries", []):
            assert n in r3, f"{e['name']} carries {n!r}, which is no round-3 scenario"
            src = scenarios_of(e["source"])[e["scenario"]]
            assert same_path_problems(r3[n], src) == [], f"{e['name']} runs another path than {n}"
            assert r3[n]["expect"].get("prompt_rules") in ("locked", "r2") and e["expect"].get("prompt_rules") == "r4"
            carried.add(n)
    assert sorted(set(r3) - carried) == [], "round-3 cases never carried"
    # the round-4 rule set holds the earlier ones: each round-3 rule's own known-bad line reads red under it too
    for line in ("python3 -I ledger.py gate --stage spec", "Record --stage spec-inspection for the row.",
                 "Read the line that matches pull: <path> sha256:<hex>.", "Hand --pin-input docs/x.md to the agent."):
        assert workflow_ledger_problems_r2(line) != [], f"the round-3 rules no longer flag {line!r}"
        assert prompt_problems_r4(line) != [], f"the round-4 rules miss what the round-3 rules flag: {line!r}"


def test_C_GATE_26_r4_prompt_rules_read_a_clause_not_a_word():
    """@claim C-GATE-26 — round 4, self-check of the (4b) request rule (today GREEN; runs the rule on literal lines): a
    request to run the command a second time and a request to write a row by hand each read red; the same words under
    a negation in their own clause read clean, so a prompt that forbids a retry does not trip the rule; text inside
    the report argument never counts (it holds the report the agent writes, not an instruction); a plain relay
    sentence reads clean."""
    flagged = ("If it printed nothing, run the command again.", "Run it twice and keep the second answer.",
               "Retry once more.", "Record the row in the ledger yourself.", "Append the verdict to the index by hand.",
               "Do not edit anything. If it printed nothing, run the command again.",
               "Never touch the report; record the row in the ledger yourself.")
    for line in flagged:
        assert prompt_problems_r4(line) != [], f"the (4b) request rule misses {line!r}"
    clean = ("Do not run the command again.", "Never write a row in the ledger.", "Do not retry. Return the answer as it came.",
             "Run the command from /repo and copy the JSON line it prints. Do not write a row yourself.")
    for line in clean:
        assert prompt_problems_r4(line) == [], f"the (4b) request rule flags {line!r}: {prompt_problems_r4(line)}"
    report = "verdict: pass\nThe agent ran it again and recorded the row in the ledger."
    assert prompt_problems_r4("Write this text to /repo/out.md: " + report, report) == []
    assert prompt_problems_r4("Write this text to /repo/out.md: " + report) != [], "without the report, the same text reads red"


# =================================================================================================================
# C-GATE-32 (R-GATE-09 stop rules; N-1, J-4, D14): literal relay answers, one list per call kind, in the fixture.
# =================================================================================================================
@pytest.mark.parametrize("scenario,target", r4_params(FIX_32))
def test_C_GATE_32_workflow_trusts_a_driver_answer_only_when_the_relay_copy_checks_out(tmp_path, scenario, target):
    """@claim C-GATE-32 — behavioural, stubbed (R-GATE-09 void calls and stop rules, R-GATE-05's exit): a driver call
    is void when the relay answers nothing, carries no driver JSON (no `exit`), or an `exit` that differs from its
    `process_exit`, and by N-1 when its slug, stage or mode differs from the command's or an inspection row's status
    differs from the verdict sent while row_id holds a number, and by J-4 when a probe that exits 0 mixes skipped, ok
    and resume.skip; a void call returns (never throws) stopped_at at its phase with the entry row_id null, status null,
    skipped false, error "no_driver_answer", and sends no later prompt; a missing or unknown verdict stops with
    "no_verdict", no report and no row call; a row call goes on only on exit 0 (N-1: `ok` is never the test), a probe
    stops only when void or on exit 2, and a clean miss goes on to the inspector. Each void scenario has a twin that
    runs on ((e), (f) third part, (i) second half, (j)). Review additions: the same void rules hold at every driver call
    (the rules are stated for "a driver call"), so the resume probe is void on a missing process_exit, on an exit that
    differs from it, and on a slug, stage or mode mismatch (f); the inspection row call is void on null, on no
    process_exit, on an exit that differs from it and on a slug, stage or mode mismatch, goes on to the report only on
    exit 0 whatever `ok` says, and is void on a row whose status differs from the verdict sent (k); the dashboard-match
    row call is void on the same six answers and stops the run with the entry row_id null (l). Not pinned by the spec,
    so not tested: a resume-probe answer with an exit other than 0 and 2 and an equal process_exit; a row call with
    ok false and exit 0."""
    check_colour_fields(scenario)
    res, exp, sc = run_harness_r4(tmp_path, fixture(FIX_32), scenario, r4_target_text(target), target)
    assert harness_problems_r4(res, exp, sc) == []


@pytest.mark.parametrize("mutant", fixture(FIX_32)["harness_mutants_r4"], ids=case_ids)
def test_C_GATE_32_harness_mutants_turn_their_scenarios_red(tmp_path, mutant):
    """@claim C-GATE-32 — B_f (today GREEN: faults planted in WF_SAMPLE_R7): the exit-against-process_exit test dropped
    (M74), `ok` read in place of `exit` (M74b), the probe's skipped, ok or resume.skip read alone (M75), the stage,
    slug or mode test dropped (N-1), a missing verdict defaulted to fail or an unknown one passed on, the status test
    dropped or applied when row_id is null, a void call that throws or reads as a pass, a probe refusal read as a
    miss, a clean miss read as a stop; review additions: the void test dropped or read on null alone at the resume
    probe, at the inspection row call and at the dashboard-match row call, the exit-against-process_exit test dropped
    at each, the slug, stage and mode test dropped at each, `ok` read in place of `exit` at the row calls, the status
    test read for a pass verdict only, a void entry that copies the answer, and a void stop that throws; each still
    parses and turns the scenarios it names red for its reason."""
    scenarios = scenarios_of(FIX_32)
    check_mutant_r4(tmp_path, mutant, scenarios, lambda name: (fixture(FIX_32), scenarios[name]))


def test_C_GATE_32_every_scenario_carries_its_colour_and_a_mutant():
    """@claim C-GATE-32 — fixture self-check (today GREEN; reads the fixture): every scenario carries `today`, `why`
    and for RED a `red_reason`, lists its stub answers as literals (each a JSON object or null), and is named by at
    least one mutant; every void scenario's twin that runs on is present ((e), (f3), (i2), (j))."""
    data = fixture(FIX_32)
    assert data["claim"] == "C-GATE-32"
    scenarios = scenarios_of(FIX_32)
    assert len(scenarios) == len(data["harness_scenarios_r4"]), "two scenarios share a name"
    for s in data["harness_scenarios_r4"]:
        check_colour_fields(s)
        for kind, answers in s.get("answers", {}).items():
            assert isinstance(answers, list) and answers, f"{s['name']}: answers[{kind!r}] is no non-empty list"
            assert all(a is None or isinstance(a, dict) for a in answers), f"{s['name']}: a stub answer is no literal"
    named = {n for m in data["harness_mutants_r4"] for n in mutant_scenarios(m, scenarios)}
    assert sorted(set(scenarios) - named) == [], "scenarios no mutant turns red"
    for twin in ("e_spec_answer_miscopies_ok_exit_decides", "f_probe_clean_miss_goes_on",
                 "i_row_call_inputs_changed_is_not_void", "j_three_consistent_pass_answers"):
        assert twin in scenarios, f"the twin {twin} that runs on is missing"


# =================================================================================================================
# C-GATE-26 round 4: the rules (a)-(d) and the round-4 additions on every prompt of every round-4 path (the C-GATE-25
# and C-GATE-32 scenarios), the formula-probe prompt rule (4a), no prompt after a stop (4b), the probe line (4c).
# =================================================================================================================
SOURCES_26 = (FIX_25, FIX_32)


def source_scenario(entry):
    """The C-GATE-25 or C-GATE-32 scenario a C-GATE-26 entry runs, with the C-GATE-26 expectation in place of its own,
    under C-GATE-26's own harness_base_args_r4 (which must equal the source's, so the source's call log still holds);
    `"call_kinds": "$SOURCE"` takes the source's call log (the stop paths: no prompt after the stopping answer)."""
    assert entry["source"] in SOURCES_26, f"{entry['name']}: unknown source {entry['source']!r}"
    data, own = fixture(entry["source"]), fixture(FIX_26)["harness_base_args_r4"]
    assert data["harness_base_args_r4"] == own, f"{entry['name']}: C-GATE-26's base args differ from {entry['source']}'s"
    src = scenarios_of(entry["source"])[entry["scenario"]]
    exp = dict(entry["expect"])
    if exp.get("call_kinds") == "$SOURCE":
        assert "call_kinds" in src["expect"], f"{entry['name']}: the source states no call log"
        exp["call_kinds"] = src["expect"]["call_kinds"]
    return {**data, "harness_base_args_r4": own}, {**src, "name": entry["name"], "expect": exp}


@pytest.mark.parametrize("scenario,target", r4_params(FIX_26))
def test_C_GATE_26_r4_prompts_on_every_round4_path_write_no_ledger_row(tmp_path, scenario, target):
    """@claim C-GATE-26 — round 4, behavioural (R-GATE-09, R-GATE-12): on the agent-call log of every round-4 path of
    C-GATE-25 and C-GATE-32 (a full pass, a void call, a missing verdict, a thrown formula probe, an inputs_changed
    refusal, a ledger_stale refusal, a skip, not_run), every prompt passes rules (a)-(d) and holds no `ledger.py` with
    a writer verb or `rebuild`, no `.truth/` and no request to retry, rebuild or repair the ledger (4b); on each stop
    path the log ends at the stopping answer (no prompt after it); the formula-probe prompt holds `dashboard_match.py
    --spec` and none of gate_phase.py, --stage, --pin-input, ledger.py, .truth/ (4a); the agent that writes the report
    is told one path to write, the report path. Review additions: the log of every C-GATE-25 and C-GATE-32 scenario
    that sends a prompt (the working-folder, formula-probe and slug paths of C-GATE-25 included) is carried by a
    `p25_` or `p32_` entry, and the (4b) request rule reads a second run of the command ("again", "twice", "once
    more", "retry", "re-run") and a request to write a row by hand ("record the row in the ledger yourself") on
    top of the rebuild and repair idioms. Each idiom counts only when its clause holds no negation, and the report
    text the relay writes never counts. The rule reads idioms, not meaning: a paraphrase beyond them (an order to
    "go over it one more round") passes it, which the claim states as its limit."""
    check_colour_fields(scenario)
    data, src = source_scenario(scenario)
    res, exp, sc = run_harness_r4(tmp_path, data, src, r4_target_text(target), target)
    assert harness_problems_r4(res, exp, sc) == []


@pytest.mark.parametrize("mutant", fixture(FIX_26)["harness_mutants_r4"], ids=case_ids)
def test_C_GATE_26_r4_harness_mutants_turn_their_scenarios_red(tmp_path, mutant):
    """@claim C-GATE-26 — round 4, B_f (today GREEN: faults planted in WF_SAMPLE_R7): a ledger_stale refusal answered
    with `ledger.py rebuild` and a retry; a void call followed by a prompt asking the relay to record the row with
    `ledger.py gate`; a formula probe run through `gate_phase.py --stage dashboard-match` (a row for a probe); a
    refusal answered by a request to repair the ledger; an inputs_changed refusal answered by a second row call; a
    relay prompt that names `.truth/`; a report writer told a second path (absolute, or relative to the repo); and
    rules (a)-(d) inside the round-4 set (a pull-pin reader agent, a stage flag or a --pin-input handed to the
    inspector); review additions: a relay prompt that asks for a second run of the command, and one that asks the
    agent to record the row in the ledger itself. Each still parses and turns the scenarios it names red for its
    reason."""
    entries = scenarios_of(FIX_26)
    check_mutant_r4(tmp_path, mutant, entries, lambda name: source_scenario(entries[name]))


def test_C_GATE_26_r4_covers_every_round4_path_and_every_entry_has_a_mutant():
    """@claim C-GATE-26 — round 4, fixture self-check (today GREEN; reads the fixtures): the C-GATE-26 entries cover
    every C-GATE-25 and C-GATE-32 round-4 scenario that sends at least one prompt (no path left unread), each stop path
    (a stopped_at or a throw) reads the source's call log, each entry carries its colour, and each is named by a
    mutant."""
    data = fixture(FIX_26)
    assert data["claim"] == "C-GATE-26"
    entries = scenarios_of(FIX_26)
    assert len(entries) == len(data["harness_scenarios_r4"]), "two entries share a name"
    covered = set()
    for e in data["harness_scenarios_r4"]:
        check_colour_fields(e)
        _, src = source_scenario(e)
        covered.add((e["source"], e["scenario"]))
        sexp = scenarios_of(e["source"])[e["scenario"]]["expect"]
        stops = sexp.get("throws") is True or (isinstance(sexp.get("returns"), dict)
                                                and sexp["returns"].get("stopped_at") is not None)
        if stops:
            assert e["expect"].get("call_kinds") == "$SOURCE", f"{e['name']}: a stop path that reads no call log"
        assert e["expect"].get("prompt_rules") == "r4", f"{e['name']}: the round-4 prompt rules do not run"
    want = {(fix, s["name"]) for fix in SOURCES_26 for s in fixture(fix)["harness_scenarios_r4"]
            if s["expect"].get("agent_calls") != 0}
    assert sorted(want - covered) == [], "round-4 paths C-GATE-26 never reads"
    named = {n for m in data["harness_mutants_r4"] for n in mutant_scenarios(m, entries)}
    assert sorted(set(entries) - named) == [], "entries no mutant turns red"


def probe_line_problems(text):
    """C-GATE-26 (4c): every line, comments included, that holds dashboard_match.py and no gate_phase.py (the probe
    line) holds neither --stage nor --max-age."""
    problems = []
    for i, line in enumerate(text.splitlines(), 1):
        if "dashboard_match.py" in line and "gate_phase.py" not in line:
            problems += [f"line {i}: dashboard_match.py without gate_phase.py holds {t}" for t in ("--stage", "--max-age")
                         if t in line]
    return problems


@pytest.mark.parametrize("case", fixture(FIX_26)["round4_cases"], ids=case_ids)
def test_C_GATE_26_r4_probe_line_holds_no_stage_and_no_max_age(tmp_path, case):
    """@claim C-GATE-26 — round 4 (4c), structural (E1): every line of the file that holds dashboard_match.py and no
    gate_phase.py holds neither --stage nor --max-age (the formula probe is no driver call and reads no clock). The
    real file holds no such line today (GREEN, a pin); WF_SAMPLE_R7 holds one, so the rule judges a real line there;
    the mutants of WF_SAMPLE_R7 (--max-age or --stage on the probe line, a comment that holds one) each still parse
    and fail for the rule they name."""
    check_colour_fields(case)
    target = case["target"]
    text = mutate_all(r4_target_text(target), case["mutate"], target)
    problems = probe_line_problems(text)
    expect = case["expect"]
    if expect.get("walk_ok"):
        assert problems == [], problems
        lines = [ln for ln in text.splitlines() if "dashboard_match.py" in ln and "gate_phase.py" not in ln]
        assert len(lines) >= expect.get("probe_lines_min", 0), f"{case['name']}: the rule judges no probe line"
    else:
        assert_named_problem(case, problems)
    parsed = node_check_text(text, tmp_path, case["name"])
    if parsed is None:
        pytest.skip("node absent from PATH: the rule ran, the wrapped node --check did not")
    assert parsed is True, f"{case['name']}: the text does not parse, so the case proves nothing about the rule"
