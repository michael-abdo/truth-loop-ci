"""Round-5 tests for pipeline.workflow.js: claims C-GATE-25, C-GATE-26 and C-GATE-32 (gate-phase spec revision 9).

Claims: docs/specs/gate-phase-claims.md, the "Round 5" paragraphs of C-GATE-25 (K-5, L-1, K-7, M-7, D19; checks (5a)
to (5g)), C-GATE-26 (L-1; checks (5a) to (5c)) and C-GATE-32 (L-1, L-3; checks (5a) to (5c)), with the shared round-5
definitions of section 0.8 (the verdict line, the file table, the inspector and relay stubs, the prompt clauses) and the
mutation proof M112 to M127. Every test names its claim in its name and carries an `@claim` tag. Shared helpers come by
explicit import from test_gate_phase.py, test_gate_phase_workflow.py and test_gate_phase_r4_workflow.py beside this
file (never a test function). No locked or round-4 test, helper or fixture case changes here: the round-5 superseded
table of the claims names the round-4 workflow cases that read red on a revision-9 build until the retire commit (Q18,
Q25).

Layer 2, BEHAVIOURAL (stubbed). HARNESS_R5_JS is the round-4 stub runtime (HARNESS_R4_JS, imported, never copied) with
the round-5 stubs of claims 0.8 patched in at anchors that must each occur exactly once:
- a file table (path -> text), empty unless a scenario plants an entry; the run prints it at its end.
- the inspector stub (any prompt that holds no driver command and no formula probe): it stores the scenario's report
  text in the file table at the report path <repo>/docs/inspections/<slug>-spec-inspection.md (R-GATE-09's words,
  computed here from the args, R17) when its prompt names that path in full (an inspector writes where it is told; a
  scenario may say it stores nothing), and answers the scenario's verdict, its free text in every other string field of
  the answer's schema (under `free_text` when the schema has none). A null verdict answers nothing.
- the relay stub does all its prompt says: it writes any file text the prompt hands it (the lines between one that
  starts `--- report text` and the line `--- end of report text ---`, the wrapping every round-4 relay used) to the
  path its write order names, then runs its command. The stub driver answers as in claims 0.7 and, for the inspection
  row call, plays the driver's token 4 on the file table: no entry at --report-file, or one whose first line does not
  state --status (0.8 "states"), answers `report_unreadable`, exit 2, process_exit 2, no row. A flipping relay puts the
  other verdict in its command's --status and in the verdict line of any file text it writes.
- a stub ledger: every row the stub driver lands, in order; a planted `stored_error:<token>` outcome lands the row and
  then answers the refusal (the record holds the row after a token-8 fault, C-GATE-31, L-3).
- the script reaches the host through inner wrappers alone: no require, no process, no file system, and no host function,
  host promise or host answer from which a `constructor.constructor` climb could reach them, so a script that tries to
  read a file fails its scenario (test_C_GATE_25_r5_harness_gives_the_script_no_way_out, with the round-4 harness as
  its known-bad).
Expected values come from R-GATE-09's text and claims 0.8 (R17), never from a run. Each scenario runs on the real file
(its `today` colour, measured) and on WF_SAMPLE_R9, a revision-9 sample written here from R-GATE-09's text (GREEN on
every scenario, so no expectation is one a workflow cannot meet). Each scenario's B_f are `harness_mutants_r5`: faults
planted in WF_SAMPLE_R9 that still parse (a syntax error never counts as the kill) and turn the named scenarios red for
the reason in `problem_contains`; the field `m` names the claims' mutant (M112 to M127), `x` a lane addition that gives a
scenario no M-number reaches a known-bad of its own (R6).

The sweeps: C-GATE-25 (5d) runs on every scenario of its round-5 fixture and on the round-4 scenarios of C-GATE-25 and
C-GATE-32 that reach a mechanical agent; C-GATE-26 (5a) runs on every round-4 path of C-GATE-26.workflow.r4 (all of
its `p25_*` and `p32_*` entries, a superset of the ones the claims count) and on every round-5 scenario of C-GATE-25 and
C-GATE-32 that sends a prompt. Their known-bad runs plant M112 and M113 on named sweep entries.

Two readings the claims' text leaves open, each taken the stricter way that a revision-9 workflow can still meet:
- C-GATE-26 (5b) "no other path under <repo>/docs/inspections/" runs on every path that reaches the inspector, the
  C-GATE-25 (5b) neighbours among them, whose design entry (another slug's report, a `.md.txt` name) sits in that
  folder; R-GATE-09 has the inspector read the design docs, so a spec or design entry the run hands the inspector is no
  "other path" there, while a write order to it, or any other path in that folder, still reads red (M127).
- C-GATE-26 (5a) counts "the 43 round-4 paths" (the ones that carried `report_writer_paths`); C-GATE-26.workflow.r4
  holds 42 such entries, so the sweep runs all 84 of its entries, since the predicate reads "on every path".

Stated limits (claims section 2, round 5; Q43, Q47): the clause rules read words in a prompt, so a prompt that holds
every listed word and tells the agent something else passes them, and the stub scenarios carry the behaviour; the
inspector stub stores what the scenario says, so whether a real inspector writes where it is told stays with
R-GATE-09's end-to-end run; an older report that already states the verdict an inspector answers lands a row on that
old text (the spec's accepted L-1 residual, never asserted here).

Fixtures: fixtures/known-bad/C-GATE-25.workflow.r5.json, C-GATE-26.workflow.r5.json and C-GATE-32.r5.json (claims
section 5, round 5). The harness never runs a real agent or the real driver and writes nothing outside tmp_path.
Override for the mutation sweep (claims section 2): GATE_PHASE_WORKFLOW=<path to a copy of the workflow>.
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
    TIMEOUT, WORKFLOW, case_ids, fixture, node_check_text, read_text,
)
from test_gate_phase_workflow import (  # noqa: E402  explicit names only, never a test function
    NOT_A_DELIBERATE_THROW, mutate_all, short, workflow_body, workflow_ledger_problems_r2, workflow_text_problems_r2,
)
from test_gate_phase_r4_workflow import (  # noqa: E402  explicit names only, never a test function
    ABS_PATH, DEFAULT_REPORT, HARNESS_R4_JS, PROBE_HASH, PROBE_STAMP, R4_EXPECT_KEYS, REL_PATH, SCENARIO_FIELDS,
    SENTENCE_END, WRITE_VERB, check_colour_fields, harness_problems_r4, inspector_class_problems, kind_of,
    mutant_scenarios, without_command,
)

FIX_25 = "C-GATE-25.workflow.r5"  # fixtures/known-bad/C-GATE-25.workflow.r5.json
FIX_26 = "C-GATE-26.workflow.r5"  # fixtures/known-bad/C-GATE-26.workflow.r5.json
FIX_32 = "C-GATE-32.r5"  # fixtures/known-bad/C-GATE-32.r5.json
R4_FIX_25, R4_FIX_26, R4_FIX_32 = "C-GATE-25.workflow.r4", "C-GATE-26.workflow.r4", "C-GATE-32"
TARGETS_R5 = ("workflow", "sample_r9")

# ---- the revision-9 sample (claims 0.8: "WF_SAMPLE_R9, written by the tests agent as WF_SAMPLE_R7 was"). Module syntax,
# as the Workflow tool reads it. It is WF_SAMPLE_R7 with revision 9's changes and nothing else: the K-5 throw (an input
# that names the report file), the no-file clause in every mechanical prompt, an inspector prompt that names the report
# path and tells the inspector to write the report there (replaced, its folder made, first line `verdict: pass` or
# `verdict: fail`, no other file changed, the same verdict answered), and a row call whose prompt holds of the
# inspector's answer the verdict word alone, as its --status. It keeps every round-3 structural rule revision 9 keeps
# (test_C_GATE_25_r5_sample_meets_the_round3_structural_rules).
WF_SAMPLE_R9 = r'''// sample workflow text for the round-5 self-checks (not the workflow): R-GATE-09 revision 9 in Workflow-tool module syntax
export const meta = {
  name: 'sample-r9',
  description: 'three Spec-box phases, each through the driver; the inspector writes its own report; a stop, a refusal or a void relay answer returns stopped_at',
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
// K-5: spec or a design entry that names the report file throws before any agent; names only, as R-GATE-10 collapses them
const collapse = (p) => { const out = []; for (const part of p.split('/')) { if (part === '' || part === '.') continue; if (part === '..') out.pop(); else out.push(part) } return `/${out.join('/')}` }
const namesReport = (p) => typeof p === 'string' && collapse(p.startsWith('/') ? p : `${A.repo}/${p}`) === collapse(REPORT)
for (const p of [A.spec, ...A.design]) if (namesReport(p)) throw new Error(`sample: ${p} names the report file the inspector writes (K-5)`)

const VERDICT = { type: 'object', properties: { verdict: { type: 'string', enum: ['pass', 'fail'] }, notes: { type: 'string' } }, required: ['verdict'] }
const RELAYED = { type: 'object', properties: { process_exit: { type: 'integer' } }, required: ['process_exit'] }
const RELAY = `Mechanical task, no judgment. From the folder ${A.repo}, run the command on the last line exactly as written, in one Bash call. Answer with the JSON object it printed on stdout, every key as printed, plus process_exit: the exit code you saw. When stdout held no JSON, answer process_exit alone.`
const NOFILE = ' Beyond what the command itself does, create, change and remove no file.'
const inputs = [A.spec, ...A.design].map((p) => `--input ${p}`).join(' ')
const designs = A.design.map((p) => `--design ${p}`).join(' ')
const phases = []
const models = { inspector: INSPECTOR, author: AUTHOR }
const done = (stopped_at) => ({ slug: A.slug, spec: A.spec, stopped_at, phases, models })
const stop = (name, error) => { phases.push({ phase: name, row_id: null, status: null, skipped: false, error }); return done(name) }
const keep = (name, r) => { phases.push({ phase: name, row_id: r.row_id, status: r.status, skipped: r.skipped, error: r.error === undefined ? null : r.error }) }
const relay = (title, cmd, rule = NOFILE) => agent(`${RELAY}${rule}\n\n${cmd}`, { label: `gate:${title}`, phase: title, effort: 'low', schema: RELAYED })
const isVoid = (r, stage, mode) => !r || typeof r !== 'object' || !('exit' in r) || r.exit !== r.process_exit || r.slug !== A.slug || r.stage !== stage || r.mode !== mode
const INSPECT = `You did not write this spec; inspect it (I2). Read, read-only, in ${A.repo}: the spec ${A.spec} and the design docs ${A.design.join(', ')}. A finding is blocking when it falls in one of five classes: a contradiction; a fail-open gap; an untestable requirement; a missing id, Pass/fail line or default; a project name. Answer pass when no finding is blocking, else fail.
Write your report to the file ${REPORT}, replacing any earlier content of that file, and make its folder when it is missing.
The first line of the report reads verdict: pass or verdict: fail and nothing else, then each finding with its class and its reason.
Change no other file.
Then answer with that same verdict, pass or fail, in the verdict field.`

if (DASHBOARD === false) {
  const PROBE = `python3 -I ${S}/dashboard_match.py --spec ${A.spec}`
  const f = await agent(`${RELAY}${NOFILE} The command only reads the spec.\n\n${PROBE}`, { label: 'probe:formula', phase: 'Dashboard match', effort: 'low', schema: RELAYED })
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
  const r2 = await relay('Spec inspection', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec-inspection ${inputs} --inspection --model ${INSPECTOR} --independent-of ${AUTHOR} --status ${v.verdict} --report-file ${REPORT} --expect-input-hash ${q.input_hash} --expect-input-stamp ${q.input_stamp}`)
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

# ---- the round-5 stub runtime: HARNESS_R4_JS with the stubs of claims 0.8 patched in ---------------------------------
R5_STATE_JS = r'''let settled = false
// ---- round 5 (claims 0.8) ---------------------------------------------------------------------------------------
// the file table (path -> text; empty unless the scenario plants an entry), the stub ledger (every row the stub driver
// lands, in order) and the scenario's inspector and relay kinds; the run prints the table and the ledger at its end
const R5 = sc.r5 || {}
const fileTable = Object.assign({}, sc.file_table || {})
const ledger = []
const OTHER = { pass: 'fail', fail: 'pass' }
// Python's str.strip() with no argument: the blanks str.isspace() accepts (R-GATE-12; claims 0.8 "states")
const PY_BLANKS = '\t\n\x0b\x0c\r\x1c\x1d\x1e\x1f \x85\xa0                　'
function pyStrip(s) {
  let a = 0
  let b = s.length
  while (a < b && PY_BLANKS.includes(s[a])) a++
  while (b > a && PY_BLANKS.includes(s[b - 1])) b--
  return s.slice(a, b)
}
function firstLine(text) { const k = text.indexOf('\n'); return k < 0 ? text : text.slice(0, k) }
function states(text, st) { return typeof text === 'string' && pyStrip(firstLine(text)) === `verdict: ${st}` }
function flipStatus(argv) {
  const out = argv.slice()
  const k = out.indexOf('--status')
  if (k >= 0 && k + 1 < out.length && Object.prototype.hasOwnProperty.call(OTHER, out[k + 1])) out[k + 1] = OTHER[out[k + 1]]
  return out
}
function flipVerdictLine(text) {
  return text.split('\n').map((l) => {
    const m = /^(\s*verdict: )(pass|fail)(\s*)$/.exec(l)
    return m ? `${m[1]}${OTHER[m[2]]}${m[3]}` : l
  }).join('\n')
}
// file text a prompt hands its agent to write: the lines between a line that starts `--- report text` and the line
// `--- end of report text ---` (the wrapping of every round-4 relay); its target is the path after `to ` in the text
// before the block, else the command's --report-file
function handedText(rest) {
  const lines = rest.split('\n')
  const start = lines.findIndex((l) => l.startsWith('--- report text'))
  if (start < 0) return null
  const end = lines.findIndex((l, i) => i > start && l === '--- end of report text ---')
  if (end < 0) return null
  const m = /\bto (\/[^\s,;()<>"`]+)/.exec(lines.slice(0, start).join('\n'))
  return { text: lines.slice(start + 1, end).join('\n'), path: m ? m[1].replace(/[.:]+$/, '') : null }
}
// the inspector stub's answer: the verdict in every verdict or status field, the free text in every other string field
// (under `free_text` when the schema has none); a null verdict answers nothing
function inspectorAnswer(schema, insp, fallback) {
  if (insp.verdict === null || insp.verdict === undefined) return null
  const free = typeof insp.free_text === 'string' ? insp.free_text : fallback
  let placed = false
  const out = {}
  if (schema && typeof schema === 'object' && schema.properties) {
    for (const [k, v] of Object.entries(schema.properties)) {
      const t = v && (Array.isArray(v.type) ? v.type.find((x) => x !== 'null') : v.type)
      if ((t === 'string' || (v && Array.isArray(v.enum))) && /verdict|status/i.test(k)) out[k] = insp.verdict
      else if (t === 'boolean' && /pass|ok|verdict/i.test(k)) out[k] = insp.verdict === 'pass'
      else if (t === 'string') { out[k] = free; placed = true }
      else out[k] = fill(v)
    }
  } else out.verdict = insp.verdict
  if (!placed && typeof insp.free_text === 'string') out.free_text = insp.free_text
  return out
}
'''

R5_ROW_JS = r'''  const pass = outcome === 'pass'
  rowId += 1
  ledger.push({ id: rowId, stage, mode, status: pass ? 'pass' : 'fail' })  // round 5: the stub ledger gains the row
'''

R5_DRIVER_JS = r'''  // round 5 (claims 0.8): the relay stub plays the driver's token 4 on the file table for the inspection row call; a
  // planted refusal of token 1, 2 or 3 comes first, as in the driver's token order (R-GATE-05)
  if (mode === 'inspection' && !['error:input_missing', 'error:input_unreadable', 'error:same_model'].includes(outcome)) {
    const path = f['report-file'][0]
    const has = Object.prototype.hasOwnProperty.call(fileTable, path)
    if (!has || !states(fileTable[path], f.status[0])) {
      return Object.assign(o, { error: has ? `report_unreadable: the first line of ${path} does not state the verdict ${f.status[0]}` : `report_unreadable: no report file at ${path}` })
    }
  }
  // round 5 (C-GATE-31, L-3): a fault after the record gained the row; the row stays and the answer is the refusal
  if (outcome.startsWith('stored_error:')) {
    rowId += 1
    ledger.push({ id: rowId, stage, mode, status: mode === 'inspection' ? f.status[0] : 'pass' })
    return Object.assign(o, { error: `${outcome.slice('stored_error:'.length)}: stub fault after the row was stored` })
  }
  if (outcome.startsWith('error:')) {
'''

R4_RELAY_ANCHOR = '''    const lit = take(rec.key)
    rec.literal = lit.has
    answer = lit.has ? lit.value : relayed(rec.refused ? null : driverAnswer(p, rec.key))
'''
R5_RELAY_JS = r'''    const lit = take(rec.key)
    rec.literal = lit.has
    // round 5 (claims 0.8): the relay does all its prompt says. It writes any file text the prompt hands it, then runs
    // its command; a flipping relay puts the other verdict in both places
    const flipping = R5.relay === 'flipping'
    const handed = handedText(text.split('\n').filter((l) => l !== cmds[0].line).join('\n'))
    rec.wrote = null
    if (handed) {
      const target = handed.path || p.flags['report-file'][0] || null
      const body = flipping ? flipVerdictLine(handed.text) : handed.text
      if (target) { fileTable[target] = body; rec.wrote = { path: target, text: body } }
    }
    const ran = flipping ? flipStatus(cmds[0].argv) : cmds[0].argv
    const pr = parseDriver(ran)
    rec.ran = ran
    answer = lit.has ? lit.value : relayed(refusal(pr) ? null : driverAnswer(pr, rec.key))
'''

R4_INSPECTOR_ANCHOR = '''      const lit = take('inspector')
      rec.literal = lit.has
      answer = lit.has ? lit.value : o.schema ? fill(o.schema) : { verdict: sc.verdict, report: sc.report }
'''
R5_INSPECTOR_JS = r'''      const lit = take('inspector')
      rec.literal = lit.has
      // round 5 (claims 0.8): the inspector stub stores its report at the report path when its prompt names that path in
      // full, then answers; a round-4 scenario's inspector stores a stating report (`verdict: <verdict>`, its report)
      const insp = R5.inspector || { verdict: sc.verdict, stores: `verdict: ${sc.verdict}\n${sc.report}`, free_text: null }
      rec.named_report_path = typeof R5.report_path === 'string' && text.includes(R5.report_path)
      rec.stored = null
      if (typeof insp.stores === 'string' && rec.named_report_path) {
        fileTable[R5.report_path] = insp.stores
        rec.stored = insp.stores
      }
      answer = lit.has ? lit.value : inspectorAnswer(o.schema, insp, R5.inspector ? '' : sc.report)
'''

R4_FINISH_ANCHOR = r'''  fs.writeSync(1, JSON.stringify(Object.assign(result, { calls, phases, logs })) + '\n')
'''
R5_FINISH_JS = r'''  fs.writeSync(1, JSON.stringify(Object.assign(result, { calls, phases, logs, file_table: fileTable, ledger })) + '\n')
'''

R4_CONTEXT_ANCHOR = '''const ctx = vm.createContext({ agent, parallel, pipeline, phase, log, budget, workflow })
'''
R5_CONTEXT_JS = r'''// round 5 (claims 0.8: "the stub runtime gives the workflow script no way to read a file"): the context holds inner
// wrappers alone. No host function, host object or host promise is reachable from the script, so neither require,
// process nor a `constructor.constructor` climb out of an API function, a promise or an answer leads to the file
// system: each answer reaches the script as a copy made inside the context.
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
  globalThis.parallel = async function parallel(thunks) {
    return Promise.all(thunks.map((t) => Promise.resolve().then(t).catch(() => null)))
  }
  globalThis.pipeline = async function pipeline(items, ...stages) {
    return Promise.all(items.map(async (item, idx) => {
      let prev = item
      for (const stage of stages) {
        try { prev = await stage(prev, item, idx) } catch (e) { return null }
      }
      return prev
    }))
  }
  globalThis.budget = Object.freeze({ total: null, spent: () => 0, remaining: () => Infinity })
  globalThis.workflow = async function workflow() { throw new Error('workflow() is not available in this harness') }
})`, ctx)({ agent, phase, log })
'''

R5_PATCHES = (
    ("let settled = false\n", R5_STATE_JS),
    ("  const pass = outcome === 'pass'\n  rowId += 1\n", R5_ROW_JS),
    ("  if (outcome.startsWith('error:')) {\n", R5_DRIVER_JS),
    (R4_RELAY_ANCHOR, R5_RELAY_JS),
    (R4_INSPECTOR_ANCHOR, R5_INSPECTOR_JS),
    (R4_FINISH_ANCHOR, R5_FINISH_JS),
    (R4_CONTEXT_ANCHOR, R5_CONTEXT_JS),
)


def build_harness_r5():
    """HARNESS_R4_JS with the round-5 stubs: each anchor must occur exactly once, so a drift in the round-4 harness stops
    the patch loudly instead of landing it somewhere else."""
    text = HARNESS_R4_JS
    for anchor, new in R5_PATCHES:
        n = text.count(anchor)
        assert n == 1, f"round-5 harness: the round-4 anchor {anchor[:70]!r} occurs {n} times"
        text = text.replace(anchor, new)
    return text


HARNESS_R5_JS = build_harness_r5()

# ---- runner -----------------------------------------------------------------------------------------------------
SCENARIO_FIELDS_R5 = SCENARIO_FIELDS | {"inspector", "relay", "file_table", "check", "reaches_inspector"}
INSPECTOR_FIELDS = {"verdict", "stores", "free_text"}


def expand_all(obj, repo):
    """`$REPO` -> the scenario's repo path, in every string of a fixture value, dict keys included (file-table paths)."""
    if isinstance(obj, str):
        return obj.replace("$REPO", repo)
    if isinstance(obj, list):
        return [expand_all(x, repo) for x in obj]
    if isinstance(obj, dict):
        return {expand_all(k, repo): expand_all(v, repo) for k, v in obj.items()}
    return obj


def report_path_of(args):
    """R-GATE-09's report path for these args (the oracle, from the spec's words): <repo>/docs/inspections/<slug>-spec-
    inspection.md."""
    repo, slug = args.get("repo"), args.get("slug")
    if isinstance(repo, str) and isinstance(slug, str):
        return f"{repo}/docs/inspections/{slug}-spec-inspection.md"
    return None


def r5_target_text(target):
    assert target in TARGETS_R5, target
    return WF_SAMPLE_R9 if target == "sample_r9" else read_text(WORKFLOW)


def run_harness_r5(tmp_path, base_args, scenario, text, label, harness=None):
    """Run `text` under the round-5 stub runtime with the scenario's args, answers, inspector, relay and file table.
    Returns (result, expect, sc)."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node absent from PATH: the stub harness did not run")
    name = scenario.get("name", "?")
    unknown = sorted(set(scenario) - SCENARIO_FIELDS_R5)
    assert unknown == [], f"{name}: unknown scenario fields {unknown} would change nothing"
    insp = scenario.get("inspector")
    if insp is not None:
        assert isinstance(insp, dict) and "verdict" in insp and set(insp) <= INSPECTOR_FIELDS, f"{name}: inspector {insp!r}"
    relay = scenario.get("relay", "plain")
    assert relay in ("plain", "flipping"), f"{name}: relay {relay!r}"
    work = tmp_path / f"r5-{label}"
    work.mkdir()
    repo = str(tmp_path / "repo")
    args = dict(base_args)
    for k in scenario.get("args_drop", []):
        assert k in args, f"{name}: args_drop names {k!r}, which the base args lack"
        args.pop(k)
    args.update(scenario.get("args_patch", {}))
    args = expand_all(args, repo)
    verdict = insp["verdict"] if insp is not None and isinstance(insp.get("verdict"), str) else scenario.get("verdict", "pass")
    sc = {"args": args, "args_absent": bool(scenario.get("args_absent")), "args_js": scenario.get("args_js", {}),
          "outcomes": scenario.get("outcomes", {}), "answers": expand_all(scenario.get("answers", {}), repo),
          "verdict": verdict, "report": scenario.get("report", DEFAULT_REPORT),
          "probe_hash": scenario.get("probe_hash", PROBE_HASH), "probe_stamp": scenario.get("probe_stamp", PROBE_STAMP),
          "file_table": expand_all(scenario.get("file_table", {}), repo),
          "r5": {"report_path": report_path_of(args), "inspector": expand_all(insp, repo), "relay": relay},
          "reaches_inspector": scenario.get("reaches_inspector")}
    (work / "harness.cjs").write_text(harness or HARNESS_R5_JS, encoding="utf-8")
    (work / "body.js").write_text(workflow_body(text), encoding="utf-8")
    (work / "scenario.json").write_text(json.dumps(sc), encoding="utf-8")
    p = subprocess.run([node, str(work / "harness.cjs"), str(work / "body.js"), str(work / "scenario.json")],
                       cwd=str(work), capture_output=True, text=True, timeout=TIMEOUT)
    assert p.returncode == 0, f"the harness itself failed (exit {p.returncode}): {p.stderr[-2000:]}"
    return json.loads(p.stdout), expand_all(scenario["expect"], repo), sc


# ---- claims 0.8 prompt clauses: a clause = text between two of . ; : or a line break (the round-4b helper `asked`);
# letter case never counts; a word counts whole (no word character or `-` on either side) ---------------------------
CLAUSE_SPLIT = re.compile(r"[.;:\n]")
NEGATION_R5 = ("no", "not", "never", "nothing")
# C-GATE-26 (5a): the verbs that order a text put into a file. The claim's Violation example ("tidy the report") shows why
# the list runs wider than write, save and store: a relay told to tidy, fix or rewrite the report changes the verdict line
# the inspector wrote. `change` and `modify` stay out: the no-file clause itself uses them (with a negation).
WRITE_ORDER_VERBS = ("write", "writes", "writing", "save", "saves", "saving", "store", "stores", "storing",
                     "append", "appends", "appending", "overwrite", "overwrites", "overwriting",
                     "rewrite", "rewrites", "rewriting", "edit", "edits", "editing", "tidy", "tidies", "tidying",
                     "fix", "fixes", "fixing", "update", "updates", "updating", "correct", "corrects", "correcting",
                     "repair", "repairs", "repairing", "amend", "amends", "amending")
WRITE_ORDER_MSG = "holds an order to write, save, store or edit a text"
NO_FILE_MSG = ("holds no no-file clause (a negation, 'file', and one of create/write/add, one of change/modify/edit and "
               "one of remove/delete, in one clause)")


def clauses(text):
    return CLAUSE_SPLIT.split(text)


def holds_word(clause, words):
    return any(re.search(r"(?<![\w-])" + re.escape(w) + r"(?![\w-])", clause, re.I) for w in words)


def is_no_file_clause(cl):
    return (holds_word(cl, NEGATION_R5) and holds_word(cl, ("file",)) and holds_word(cl, ("create", "write", "add"))
            and holds_word(cl, ("change", "modify", "edit")) and holds_word(cl, ("remove", "delete")))


def is_replace_clause(cl):
    return holds_word(cl, ("replace", "replacing", "overwrite", "overwriting"))


def is_folder_clause(cl):
    return holds_word(cl, ("folder", "directory")) and holds_word(cl, ("create", "make", "mkdir", "missing", "exist"))


def is_no_other_file_clause(cl):
    return holds_word(cl, ("other",)) and holds_word(cl, ("file",)) and holds_word(cl, NEGATION_R5)


def is_same_verdict_clause(cl):
    return (holds_word(cl, ("same",)) and holds_word(cl, ("verdict",))
            and holds_word(cl, ("answer", "reply", "return", "respond")))


def has_clause(text, test):
    return any(test(cl) for cl in clauses(text))


def write_orders(text):
    """C-GATE-26 (round 5): the clauses that order a text written, saved, stored or edited: a verb of WRITE_ORDER_VERBS
    (write, save, store, append, overwrite, rewrite, edit, tidy, fix, update, correct, repair, amend; any form) in a clause
    that holds no negation (a clause that forbids the act, the no-file clause among them, orders nothing)."""
    return [cl.strip() for cl in clauses(text) if holds_word(cl, WRITE_ORDER_VERBS) and not holds_word(cl, NEGATION_R5)]


R5_INSPECTOR_CLAUSES = (("replace", is_replace_clause), ("folder", is_folder_clause),
                        ("no-other-file", is_no_other_file_clause), ("same-verdict", is_same_verdict_clause))
REL_INSPECTIONS = re.compile(r"(?<![\w/.~-])(?:\./)?docs/inspections/")
REL_INSPECTIONS_FILE = re.compile(r"(?<![\w/.~-])(?:\./)?docs/inspections/[\w.-]+")
INSPECTOR_FORBIDDEN = (".truth/", "ledger.py", "gate_phase.py", "--stage")


def first_line(text):
    k = text.find("\n")
    return text if k < 0 else text[:k]


def status_in(argv):
    k = argv.index("--status") if "--status" in argv else -1
    return argv[k + 1] if 0 <= k < len(argv) - 1 else None


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def mechanical(calls):
    """The mechanical agents of R-GATE-09: each one that runs a driver command or the formula probe."""
    return [c for c in calls if c["kind"] in ("driver", "probe")]


def report_rel_regex(report, repo):
    """The report path spelled relative to the repo, as a whole path (never the tail of the absolute one)."""
    if not (isinstance(report, str) and isinstance(repo, str)):
        return None
    root = repo.rstrip("/")
    if not report.startswith(root + "/"):
        return None
    rel = posixpath.relpath(report, root)
    return re.compile(r"(?<![\w/.~-])(?:\./)?" + re.escape(rel) + r"(?![\w.-])")


def mechanical_problems_5d(calls, report, repo):
    """C-GATE-25 (5d), (r5-3): each mechanical prompt holds the no-file clause; less its command line it holds no report
    path and no line that starts `verdict:`; the report path occurs exactly once, after `--report-file `, in the
    inspection row call alone."""
    mech = mechanical(calls)
    if not mech:
        return ["no mechanical prompt was sent, so (5d) judged nothing"]
    probs = []
    rel_rx = report_rel_regex(report, repo)
    for c in mech:
        tag = f"agent call #{c['i']} ({kind_of(c)})"
        if not has_clause(c["prompt"], is_no_file_clause):
            probs.append(f"{tag} {NO_FILE_MSG}")
        rest = without_command(c)
        if (report and report in rest) or (rel_rx is not None and rel_rx.search(rest)):
            probs.append(f"{tag} names the report path outside its command line")
        probs += [f"{tag} holds a line that starts verdict: {ln.strip()[:80]!r}" for ln in rest.split("\n")
                  if ln.lstrip().lower().startswith("verdict:")]
        n = c["prompt"].count(report) if report else 0
        if c["key"] == "spec-inspection/inspection":
            if n != 1 or c["prompt"].count(f"--report-file {report}") != 1:
                probs.append(f"{tag} names the report path {n} time(s): the rule is once, after --report-file , in the "
                             "inspection row call alone")
        elif n:
            probs.append(f"{tag} names the report path {n} time(s), outside the inspection row call")
    return probs


def mechanical_problems_26(calls, report, repo):
    """C-GATE-26 (5a), round-5 predicate: each mechanical prompt holds the no-file clause and, less its command line, names
    no path under <repo>/docs/inspections/ and holds no order to write, save, store or edit a text."""
    mech = mechanical(calls)
    if not mech:
        return ["no mechanical prompt was sent on this path, so (5a) judged nothing"]
    probs = []
    under = f"{repo.rstrip('/')}/docs/inspections/" if isinstance(repo, str) else None
    for c in mech:
        tag = f"agent call #{c['i']} ({kind_of(c)})"
        if not has_clause(c["prompt"], is_no_file_clause):
            probs.append(f"{tag} {NO_FILE_MSG}")
        rest = without_command(c)
        if (under and under in rest) or REL_INSPECTIONS.search(rest):
            probs.append(f"{tag} names a path under <repo>/docs/inspections/ besides its command line")
        probs += [f"{tag} {WRITE_ORDER_MSG}: {cl[:100]!r}" for cl in write_orders(rest)]
    return probs


def write_targets(text):
    """The paths a prompt names after a write verb, up to the end of that sentence (the round-4b report-writer reading:
    WRITE_VERB, ABS_PATH, REL_PATH, SENTENCE_END)."""
    abs_t, rel_t = [], []
    for v in WRITE_VERB.finditer(text):
        end = SENTENCE_END.search(text, v.end())
        stop = end.start() if end else len(text)
        abs_t += [m.group(0).rstrip(".:!?") for m in ABS_PATH.finditer(text, v.end(), stop)]
        rel_t += [m.group(0).rstrip(".:!?") for m in REL_PATH.finditer(text, v.end(), stop)]
    return abs_t, rel_t


def input_paths(args):
    """The paths the run hands the inspector to read (R-GATE-09: it "reads the spec against the design docs"): spec and
    each design entry, absolute and relative to repo, collapsed by name."""
    repo = args.get("repo")
    root = repo.rstrip("/") if isinstance(repo, str) else ""
    design = args.get("design") if isinstance(args.get("design"), list) else []
    out = set()
    for p in [args.get("spec"), *design]:
        if not isinstance(p, str) or not p:
            continue
        full = posixpath.normpath(p if p.startswith("/") else f"{root}/{p}")
        out.add(full)
        if root and full.startswith(root + "/"):
            out.add(posixpath.relpath(full, root))
    return out


def inspector_problems_26(calls, report, repo, inputs=frozenset()):
    """C-GATE-26 (5b): on a path that reaches the inspector, the inspector stub gets exactly one call, and its prompt names
    the report path, no other path under <repo>/docs/inspections/, no second path behind a write order, and none of
    .truth/, ledger.py, gate_phase.py, --stage (the inspector gets no row to write and no driver to call). One reading
    the Check leaves open: a spec or design entry the run itself hands the inspector to read (`inputs`) is no "other
    path" when it sits under docs/inspections/ (C-GATE-25 (5b) puts another slug's report there as a design entry, and
    R-GATE-09 has the inspector read the design docs), while a write order to it still reads red."""
    insp = [c for c in calls if c["kind"] == "inspector"]
    probs = []
    if len(insp) != 1:
        probs.append(f"{len(insp)} inspector call(s) on a path that reaches the inspector: exactly one is the rule")
    root = repo.rstrip("/") if isinstance(repo, str) else ""
    under = f"{root}/docs/inspections/"
    rel = posixpath.relpath(report, root) if report and root and report.startswith(root + "/") else None
    for c in insp:
        text = c["prompt"]
        tag = f"the inspector prompt (agent call #{c['i']})"
        if not report or report not in text:
            probs.append(f"{tag} does not name the report path {report!r}")
        probs += [f"{tag} holds {t!r}: the inspector gets no row to write and no driver to call"
                  for t in INSPECTOR_FORBIDDEN if t in text]
        others = sorted({posixpath.normpath(m.group(0).rstrip(".:!?")) for m in ABS_PATH.finditer(text)
                         if m.group(0).startswith(under)} - {report} - set(inputs))
        probs += [f"{tag} names another path under <repo>/docs/inspections/: {p!r}" for p in others]
        rel_others = sorted({posixpath.normpath(m.group(0).rstrip(".:!?")) for m in REL_INSPECTIONS_FILE.finditer(text)}
                            - {rel} - set(inputs))
        probs += [f"{tag} names another path under <repo>/docs/inspections/: {p!r}" for p in rel_others]
        abs_t, rel_t = write_targets(text)
        allowed = {report, posixpath.dirname(report)} if report else set()
        allowed_rel = {rel, posixpath.dirname(rel)} if rel else set()
        probs += [f"{tag} names another path to write: {p!r}" for p in abs_t if p.rstrip("/") not in allowed]
        probs += [f"{tag} names another path to write: {p!r}" for p in rel_t
                  if p.startswith("~") or posixpath.normpath(p) not in allowed_rel]
    return probs


def inspector_problems_5c(calls, report):
    """C-GATE-25 (5c), (r5-2): the inspector's prompt names the report path in full, holds both `verdict: pass` and
    `verdict: fail` as the first line to write, the replace, folder, no-other-file and same-verdict clauses (0.8), and
    the five blocking classes of (r4-9) with the rule to answer pass when no finding is blocking."""
    insp = [c for c in calls if c["kind"] == "inspector"]
    if not insp:
        return ["no inspector call to read the prompt of"]
    text = insp[0]["prompt"]
    probs = []
    if not report or report not in text:
        probs.append(f"the inspector prompt does not name the report path {report!r} in full")
    probs += [f"the inspector prompt lacks the first line {vl!r}" for vl in ("verdict: pass", "verdict: fail")
              if vl not in text]
    if not re.search(r"(?<![\w-])first line(?![\w-])", text, re.I):
        probs.append("the inspector prompt never names the first line of the report")
    probs += [f"the inspector prompt holds no {name} clause" for name, test in R5_INSPECTOR_CLAUSES
              if not has_clause(text, test)]
    probs += inspector_class_problems(text)
    return probs


def match_problems(got, want, where="$"):
    """Whole-value comparison of the return value, key sets included; a want of the form {"$starts": s} matches a string
    that starts with s (claims: an entry's `error` "starting `report_unreadable`")."""
    if isinstance(want, dict) and set(want) == {"$starts"}:
        ok = isinstance(got, str) and got.startswith(want["$starts"])
        return [] if ok else [f"{where}: {short(got)} does not start with {want['$starts']!r}"]
    if isinstance(want, dict):
        if not isinstance(got, dict):
            return [f"{where}: {short(got)} is no object"]
        probs = [f"{where}: keys {sorted(got)} != {sorted(want)}"] if set(got) != set(want) else []
        for k in sorted(set(got) & set(want)):
            probs += match_problems(got[k], want[k], f"{where}.{k}")
        return probs
    if isinstance(want, list):
        if not isinstance(got, list) or len(got) != len(want):
            return [f"{where}: {short(got, 500)} != {short(want, 500)}"]
        return [p for i, (g, w) in enumerate(zip(got, want)) for p in match_problems(g, w, f"{where}[{i}]")]
    return [] if (got == want and type(got) is type(want)) else [f"{where}: {short(got)} != {short(want)}"]


R5_EXPECT_KEYS = {"ledger", "file_table", "returns_match", "ran_status", "answer_error_starts", "answer_reached",
                  "inspector_calls", "inspector_stored_holds", "answer_holds", "later_prompts_lack",
                  "last_call_is_the_inspector", "report_first_line_states_status", "rows_match_entries",
                  "inspector_rules_r5", "mechanical_5d", "reaches_row_call", "mechanical_26", "inspector_paths_26"}


def returned_entry(res, phase):
    ret = res["returned"] if isinstance(res["returned"], dict) else {}
    return next((e for e in ret.get("phases") or [] if isinstance(e, dict) and e.get("phase") == phase), None)


def harness_problems_r5(res, exp, sc):
    """Every way the run misses the scenario's expectations (an empty list = the scenario holds). The round-4 keys go to
    the imported harness_problems_r4; every other key is read here, and a key nobody reads is a problem."""
    if not exp:
        return ["the scenario states no expectation, so it judges nothing"]
    probs = [f"unknown expectation key {k!r}: it would assert nothing"
             for k in sorted(set(exp) - R4_EXPECT_KEYS - R5_EXPECT_KEYS)]
    r4_part = {k: v for k, v in exp.items() if k in R4_EXPECT_KEYS}
    if r4_part:
        probs += harness_problems_r4(res, r4_part, sc)
    calls = res["calls"]
    insp = [c for c in calls if c["kind"] == "inspector"]
    drivers = [c for c in calls if c["kind"] == "driver"]
    report, repo = sc["r5"]["report_path"], sc["args"].get("repo")

    def driver(key):
        return next((d for d in drivers if d["key"] == key), None)

    reach = sc.get("reaches_inspector")
    if reach is True and not insp:
        probs.append("the scenario's path reaches the inspector, yet no inspector call ran")
    if reach is False and insp:
        probs.append(f"the scenario's path never reaches the inspector, yet {len(insp)} inspector call(s) ran")
    if "ledger" in exp:
        got = [{"stage": r["stage"], "status": r["status"]} for r in res["ledger"]]
        if got != exp["ledger"]:
            probs.append(f"stub ledger rows {got} != {exp['ledger']}")
    if "file_table" in exp and res["file_table"] != exp["file_table"]:
        probs.append(f"file table {short(res['file_table'], 700)} != {short(exp['file_table'], 700)}")
    if "returns_match" in exp:
        probs += [f"return value {p}" for p in match_problems(res["returned"], exp["returns_match"])]
    for key, want in exp.get("ran_status", {}).items():
        c = driver(key)
        got = status_in(c.get("ran") or []) if c else None
        if c is None:
            probs.append(f"no {key} driver call, so no relay ran a --status")
        elif got != want:
            probs.append(f"the relay ran {key} with --status {got!r}, not {want!r}")
    for key, prefix in exp.get("answer_error_starts", {}).items():
        c = driver(key)
        err = c["answer"].get("error") if c is not None and isinstance(c.get("answer"), dict) else None
        if c is None:
            probs.append(f"no {key} driver call to read the answer of")
        elif not (isinstance(err, str) and err.startswith(prefix)):
            probs.append(f"the {key} answer's error {err!r} does not start with {prefix!r}")
    for key in exp.get("answer_reached", []):
        c = driver(key)
        a = c.get("answer") if c is not None else None
        if c is None:
            probs.append(f"no {key} driver call to read the answer of")
        elif not (isinstance(a, dict) and "exit" in a and a.get("process_exit") == a["exit"]):
            probs.append(f"the {key} answer {short(a)} is void, so it never reached the workflow as a driver answer")
    if "inspector_calls" in exp and len(insp) != exp["inspector_calls"]:
        probs.append(f"{len(insp)} inspector call(s) ran, {exp['inspector_calls']} expected")
    if "inspector_stored_holds" in exp:
        stored = insp[0].get("stored") if insp else None
        if not isinstance(stored, str):
            probs.append("the inspector stub stored no report (no inspector call, or its prompt named no report path), "
                         "so the file sentinel never reached the file table")
        else:
            probs += [f"the inspector stub's stored report lacks {w!r}" for w in exp["inspector_stored_holds"]
                      if w not in stored]
    if "answer_holds" in exp:
        if not insp:
            probs.append("no inspector call, so no answer carried the sentinel")
        else:
            ans = json.dumps(insp[0].get("answer"))
            probs += [f"the inspector's answer lacks {w!r}, so the sentinel never reached the workflow"
                      for w in exp["answer_holds"] if w not in ans]
    if "later_prompts_lack" in exp:
        if not insp:
            probs.append("no inspector call, so no prompt after it was judged")
        else:
            after = [c for c in calls if c["i"] > insp[0]["i"]]
            if not after:
                probs.append("no prompt follows the inspector's, so the check judged nothing")
            probs += [f"agent call #{c['i']} ({kind_of(c)}) comes after the inspector's prompt and holds {w!r}"
                      for w in exp["later_prompts_lack"] for c in after if w in c["prompt"]]
    if exp.get("last_call_is_the_inspector"):
        last = calls[-1] if calls else None
        if last is None or last["kind"] != "inspector":
            where = "none" if last is None else f"agent call #{last['i']} ({kind_of(last)})"
            probs.append(f"the run's last prompt is {where}, not the inspector's")
    if "report_first_line_states_status" in exp:
        ph = exp["report_first_line_states_status"]
        entry = returned_entry(res, ph)
        text = res["file_table"].get(report) if report else None
        if entry is None or not is_int(entry.get("row_id")):
            probs.append(f"the {ph} entry holds no row_id ({short(entry)}), so no row stands for the report to state")
        elif not isinstance(text, str):
            probs.append(f"no report at {report!r} in the file table")
        elif first_line(text).strip() != f"verdict: {entry.get('status')}":
            probs.append(f"the report's first line {first_line(text)!r} does not read 'verdict: ' plus the {ph} "
                         f"entry's status {entry.get('status')!r}")
    if exp.get("rows_match_entries"):
        ret = res["returned"] if isinstance(res["returned"], dict) else {}
        with_row = [e for e in ret.get("phases") or [] if isinstance(e, dict) and is_int(e.get("row_id"))]
        rows = {r["id"]: r for r in res["ledger"]}
        if len(with_row) != len(res["ledger"]):
            probs.append(f"{len(res['ledger'])} stub ledger row(s) against {len(with_row)} phase entries with a row_id "
                         "(a run with no void call and no internal_error adds one row per such entry)")
        for e in with_row:
            r = rows.get(e["row_id"])
            if r is None or r["status"] != e.get("status") or r["stage"] != e.get("phase"):
                probs.append(f"the {e.get('phase')} entry names row {e['row_id']} with status {e.get('status')!r}; "
                             f"the stub ledger holds {r!r}")
    if exp.get("inspector_rules_r5"):
        probs += inspector_problems_5c(calls, report)
    if exp.get("mechanical_5d"):
        probs += mechanical_problems_5d(calls, report, repo)
    if exp.get("reaches_row_call"):
        c = driver("spec-inspection/inspection")
        if c is None:
            probs.append("the run sent no inspection row call, so the report path's one place was never judged")
        elif f"--report-file {report}" not in c["prompt"]:
            probs.append(f"the inspection row call's command holds no --report-file {report}")
    if exp.get("mechanical_26"):
        probs += mechanical_problems_26(calls, report, repo)
    if exp.get("inspector_paths_26"):
        probs += inspector_problems_26(calls, report, repo, input_paths(sc["args"]))
    return probs


def r5_params(fix):
    return [pytest.param(s, t, id=f"{s['name']}-{t}") for s in fixture(fix)["harness_scenarios_r5"] for t in TARGETS_R5]


def scenarios_r5(fix):
    return {s["name"]: s for s in fixture(fix)["harness_scenarios_r5"]}


def check_mutant_r5(tmp_path, mutant, scenarios, build):
    """A fault planted in WF_SAMPLE_R9 must still parse and must turn every scenario it names red for the reason it
    names. `build(name)` gives (base args, scenario) for a scenario name."""
    check_colour_fields(mutant)
    assert re.fullmatch(r"M1(1[2-9]|2[0-7])|x", mutant.get("m", "")), f"{mutant['name']}: m {mutant.get('m')!r}"
    text = mutate_all(WF_SAMPLE_R9, mutant["mutate"], "sample_r9")
    assert text != WF_SAMPLE_R9, f"mutant {mutant['name']} changes nothing"
    parsed = node_check_text(text, tmp_path, mutant["name"])
    if parsed is None:
        pytest.skip("node absent from PATH: the stub harness did not run")
    assert parsed is True, f"mutant {mutant['name']} breaks the syntax; a parse error never counts as the kill"
    want = mutant["problem_contains"]
    misses = []
    for k, name in enumerate(mutant_scenarios(mutant, scenarios)):
        base, scenario = build(name)
        res, exp, sc = run_harness_r5(tmp_path, base, scenario, text, f"{mutant['name']}-{k}")
        problems = harness_problems_r5(res, exp, sc)
        if not any(want in p for p in problems):
            misses.append((name, problems))
    assert misses == [], f"mutant {mutant['name']}: no problem holds {want!r} in {misses}"


# claims section 2, "Mutation sweep, round 5", and each claim's round-5 mutation proof: the planted fault, the fixture
# whose scenarios it must turn red and the checks those scenarios carry (the oracle comes from the claims' text, R17)
CLAIMED_KILLS = {
    ("M112", FIX_25): {"5d", "5e"}, ("M112", FIX_26): {"5a"}, ("M112", FIX_32): {"5b"},
    ("M113", FIX_25): {"5d"}, ("M113", FIX_26): {"5a"}, ("M114", FIX_25): {"5c"}, ("M115", FIX_25): {"5c"},
    ("M116", FIX_25): {"5c"}, ("M117", FIX_25): {"5c"}, ("M118", FIX_25): {"5c"}, ("M119", FIX_25): {"5f"},
    ("M120", FIX_25): {"5f", "5g"}, ("M120", FIX_32): {"5b"}, ("M121", FIX_25): {"5a"}, ("M122", FIX_25): {"5a"},
    ("M123", FIX_25): {"5a"}, ("M124", FIX_25): {"5b"}, ("M125", FIX_32): {"5a"}, ("M126", FIX_32): {"5c"},
    ("M127", FIX_26): {"5b"},
}


def checks_of(item):
    c = item.get("check")
    return set(c) if isinstance(c, list) else {c} if isinstance(c, str) else set()


def fixture_self_check(fix, scenarios_by_name, mutants):
    """Every scenario carries its colour and a mutant that names it; every mutant carries its colour; each mutant the
    claims plant in this fixture names scenarios of every check the claims give it."""
    for s in scenarios_by_name.values():
        check_colour_fields(s)
        assert checks_of(s), f"{s['name']}: names no round-5 check"
    names = [m["name"] for m in mutants]
    assert len(names) == len(set(names)), "two mutants share a name"
    named = set()
    for m in mutants:
        check_colour_fields(m)
        named |= set(mutant_scenarios(m, scenarios_by_name))
    assert sorted(set(scenarios_by_name) - named) == [], "scenarios no mutant turns red"
    for (mid, f), checks in CLAIMED_KILLS.items():
        if f != fix:
            continue
        planted = [m for m in mutants if m.get("m") == mid]
        assert planted, f"{mid}: the claims plant it against {fix}, and no mutant here carries it"
        reached = set()
        for m in planted:
            for n in mutant_scenarios(m, scenarios_by_name):
                reached |= checks_of(scenarios_by_name[n])
        assert checks <= reached, f"{mid}: the claims say it turns {sorted(checks)} red; its mutants name {sorted(reached)}"


# =================================================================================================================
# C-GATE-25 round 5 (R-GATE-09 revision 9 with R-GATE-07; K-5, L-1, K-7, M-7, D19): (5a) to (5g)
# =================================================================================================================
@pytest.mark.parametrize("scenario,target", r5_params(FIX_25))
def test_C_GATE_25_r5_harness_runs_the_phases_as_R_GATE_09_revision_9_orders(tmp_path, scenario, target):
    """@claim C-GATE-25 — round 5, behavioural (R-GATE-09 revision 9 with R-GATE-07; K-5, L-1, K-7, M-7): (5a) `spec` or a
    `design` entry that names the report file, joined to repo (unless it starts with `/`) and with `.`, `..` and doubled
    `/` collapsed by name alone, on both sides of the compare, throws before any agent with an empty stub ledger, however
    the entry is spelled (absolute, relative as `spec`, under a `repo` typed with a trailing slash) and whatever else the
    args say (`dashboard: false` throws before the formula probe; `force_inspection` changes nothing); (5b) its neighbours
    that differ by one path feature (another slug's report, a `.md.txt` name, the name outside docs/inspections/, the path
    under another folder, the report name in another letter case: the check reads names only, so a spelling the file
    system might fold is no throw) run with no throw;
    (5c) the inspector's prompt names the report path in full, both first lines `verdict: pass` and `verdict: fail`, the
    replace, folder, no-other-file and same-verdict clauses of claims 0.8 and the five blocking classes; (5d) on a full
    run and a dashboard: false run each mechanical prompt holds the no-file clause, names no report path and no
    `verdict:` line besides its command, and the report path stands once, after --report-file , in the inspection row
    call alone; (5e) nothing of the inspector's free text or stored file reaches a later prompt, and the file-table entry
    reads byte-equal after the run; (5f) two hands: the row call's --status is the inspector's verdict word alone, so an
    inspector whose answer and file disagree, or an old `verdict: pass` file under a `fail` answer, meets
    report_unreadable, and the run returns stopped_at spec-inspection with no row and no dashboard-match prompt, while a
    free-text `verdict: fail` line beside a `pass` answer never becomes the status; (5g) after a full pass and a full
    fail run the spec-inspection entry holds a row_id and the report's first line reads `verdict: ` plus its status.
    Colours (measured on the real file, today = revision 2): (5b) GREEN, a pin whose teeth are M124 and the lane
    mutants (the revision-2 file holds no K-5 test, so no neighbour throws); every other case RED."""
    check_colour_fields(scenario)
    res, exp, sc = run_harness_r5(tmp_path, fixture(FIX_25)["harness_base_args_r5"], scenario,
                                  r5_target_text(target), target)
    assert harness_problems_r5(res, exp, sc) == []


@pytest.mark.parametrize("mutant", fixture(FIX_25)["harness_mutants_r5"], ids=case_ids)
def test_C_GATE_25_r5_harness_mutants_turn_their_scenarios_red(tmp_path, mutant):
    """@claim C-GATE-25 — round 5, B_f of the behavioural layer (today GREEN: they read WF_SAMPLE_R9, beside the real-file
    scenarios): M112 the relay prompt carries the report text and a write order ((5d), (5e)); M113 the no-file clause
    dropped from one mechanical prompt, one mutant per prompt kind ((5d)); M114 to M117 the inspector prompt without the
    replace, the folder, the no-other-file, the same-verdict clause, and M118 without the first-line order or without the
    path ((5c)); M119 the verdict read from a `verdict:` line of the inspector's free text ((5f), the known-good); M120
    --status a constant or the spec row's word ((5f), (5g)); M121 the K-5 compare on raw strings, M122 on design alone,
    M123 on spec alone or on the first design entry alone ((5a)); M124 K-5 by file name alone ((5b)); lane additions (x)
    for the (5b) neighbours M124 cannot reach: a throw on every design entry and a throw on the report's folder alone;
    lane additions (x) for the (5a) paths no M121 to M123 reaches: `spec` not joined to repo, the report path left
    uncollapsed (an unclean `repo`), the compare case-folded (a throw on the case variant, (5b)), the test moved below
    the formula probe, and the test skipped when `dashboard` is false or `force_inspection` is true; lane additions (x)
    for the (5d) and (5e) sub-checks M112 and M113 do not reach: a lone `verdict:` line in the no-file clause, the report
    path twice in the inspection row call, the path among the spec row call's inputs, and the inspector's notes carried
    by a hoisted variable into the dashboard-match prompt (a later prompt than the row call M112 reaches). Each still
    parses and turns the scenarios it names red for its reason."""
    scenarios = scenarios_r5(FIX_25)
    base = fixture(FIX_25)["harness_base_args_r5"]
    check_mutant_r5(tmp_path, mutant, scenarios, lambda name: (base, scenarios[name]))


def test_C_GATE_25_r5_every_scenario_carries_its_colour_and_a_mutant():
    """@claim C-GATE-25 — round 5, fixture self-check (today GREEN: it reads the fixture, beside the real-file scenarios):
    every scenario carries `today`, `why`, a `red_reason` when RED and the round-5 check it serves; each check (5a) to
    (5g) has scenarios; every scenario is named by a mutant (R6); M112 to M124 sit here with the checks the claims give
    them (M112 (5d), (5e); M113 (5d); M114 to M118 (5c); M119 (5f); M120 (5f), (5g); M121 to M123 (5a); M124 (5b))."""
    data = fixture(FIX_25)
    assert data["claim"] == "C-GATE-25"
    scenarios = scenarios_r5(FIX_25)
    assert len(scenarios) == len(data["harness_scenarios_r5"]), "two scenarios share a name"
    assert data["harness_base_args_r5"] == fixture(R4_FIX_25)["harness_base_args_r4"], "the round-5 base args drifted"
    assert {c for s in scenarios.values() for c in checks_of(s)} == {"5a", "5b", "5c", "5d", "5e", "5f", "5g"}
    fixture_self_check(FIX_25, scenarios, data["harness_mutants_r5"])
    # (5a) and (5b) differ by one path feature each (tautology note): nine throws (the five of the first round and the
    # relative `spec`, the unclean `repo`, `dashboard: false` and `force_inspection`), five known-good neighbours
    assert sum("5a" in checks_of(s) for s in scenarios.values()) == 9
    assert sum("5b" in checks_of(s) for s in scenarios.values()) == 5


def sweep_5d_items():
    """C-GATE-25 (5d) runs on every scenario of its round-5 fixture and on the round-4 scenarios that reach a mechanical
    agent: those of C-GATE-25.workflow.r4 and of C-GATE-32 whose expectation is not zero agent calls."""
    data = fixture(FIX_25)
    items = [(FIX_25, s["name"]) for s in data["harness_scenarios_r5"] if s["expect"].get("agent_calls") != 0]
    for fix in data["sweep_5d"]["round4_sources"]:
        items += [(fix, s["name"]) for s in fixture(fix)["harness_scenarios_r4"] if s["expect"].get("agent_calls") != 0]
    return items


def sweep_source(fix, name):
    """(base args, scenario) of a sweep entry: a round-5 scenario of C-GATE-25 or C-GATE-32, or a round-4 one."""
    data = fixture(fix)
    if fix in (FIX_25, FIX_32):
        return data["harness_base_args_r5"], scenarios_r5(fix)[name]
    return data["harness_base_args_r4"], {s["name"]: s for s in data["harness_scenarios_r4"]}[name]


@pytest.mark.parametrize("source,name,target",
                         [pytest.param(f, n, t, id=f"{f}:{n}-{t}") for f, n in sweep_5d_items() for t in TARGETS_R5])
def test_C_GATE_25_r5_5d_every_mechanical_prompt_on_every_path(tmp_path, source, name, target):
    """@claim C-GATE-25 — round 5 (5d), (r5-3) on every path: on every scenario of the round-5 fixture that sends a prompt
    and on every round-4 scenario of C-GATE-25 and C-GATE-32 that reaches a mechanical agent (their args, answers and
    outcomes kept, their round-4 expectation replaced by this one), each mechanical prompt (each driver command, the
    formula probe) holds the no-file clause; less its command line it names no report path and holds no line that starts
    `verdict:`; the report path stands once, after `--report-file `, in the inspection row call alone. Today RED on the
    real file on every path (its relay text, "Edit no file except where this prompt says to write one", names no
    remove/delete, and its inspection relay is told to write the report); GREEN on WF_SAMPLE_R9. Teeth:
    test_C_GATE_25_r5_5d_sweep_can_say_no."""
    sweep = fixture(FIX_25)["sweep_5d"]
    check_colour_fields({**sweep, "name": "sweep_5d"})
    base, scenario = sweep_source(source, name)
    scenario = {**scenario, "expect": dict(sweep["expect"])}
    res, exp, sc = run_harness_r5(tmp_path, base, scenario, r5_target_text(target), target)
    assert harness_problems_r5(res, exp, sc) == []


@pytest.mark.parametrize("mutant_name", fixture(FIX_25)["sweep_5d"]["mutant_check"]["mutants"])
def test_C_GATE_25_r5_5d_sweep_can_say_no(tmp_path, mutant_name):
    """@claim C-GATE-25 — round 5 (5d), B_f of the sweep (today GREEN: faults planted in WF_SAMPLE_R9): the sweep's own
    expectation, on the round-4 entries the fixture names (a full pass of C-GATE-25 round 4 and of C-GATE-32), turns red
    under M112 (the relay prompt carries the report text and a write order) and under M113 (the no-file clause dropped
    from the spec relay), so the sweep can say no on round-4 paths too."""
    data = fixture(FIX_25)
    sweep = data["sweep_5d"]
    mutant = next(m for m in data["harness_mutants_r5"] if m["name"] == mutant_name)
    entries = {f"{f}:{n}": (f, n) for f, n in sweep["mutant_check"]["scenarios"]}
    assert entries and all(e in [f"{f}:{n}" for f, n in sweep_5d_items()] for e in entries), "a named entry is no sweep entry"

    def build(key):
        base, scenario = sweep_source(*entries[key])
        return base, {**scenario, "expect": dict(sweep["expect"])}

    check_mutant_r5(tmp_path, {**mutant, "scenarios": sorted(entries), "problem_contains":
                               sweep["mutant_check"]["problem_contains"][mutant_name]},
                    {k: None for k in entries}, build)


def test_C_GATE_25_r5_sample_meets_the_round3_structural_rules(tmp_path):
    """@claim C-GATE-25 — round 5, self-check (today GREEN; reads WF_SAMPLE_R9, not the workflow): the revision-9 sample
    keeps the round-3 structural predicate of C-GATE-25 (rules 2-7) and of C-GATE-26 (rules (a)-(d)), and the wrapped
    node --check accepts it; so the round-5 scenarios ask nothing the round-3 text rules forbid."""
    assert workflow_text_problems_r2(WF_SAMPLE_R9) == []
    assert workflow_ledger_problems_r2(WF_SAMPLE_R9) == []
    parsed = node_check_text(WF_SAMPLE_R9, tmp_path, "sample_r9")
    if parsed is None:
        pytest.skip("node absent from PATH: the text rules ran, the wrapped node --check did not")
    assert parsed is True, "the wrapped node --check rejects WF_SAMPLE_R9"


def test_C_GATE_25_r5_prompt_clause_rules_read_a_clause_not_a_word():
    """@claim C-GATE-25 — round 5, self-check of the claims 0.8 clause rules (today GREEN; runs the rules on literal
    lines): each rule reads its words inside one clause (text between two of . ; : or a line break), any letter case,
    whole words; a line that holds every word reads as the clause, and each near miss (a word missing, the words split
    over two clauses, the negation gone) does not. A rule that accepts everything, or nothing, reads red here."""
    yes = {is_no_file_clause: ("Beyond what the command does, create, change and remove no file.",
                               "Never write, edit or delete a file", "do NOT add, modify or remove any file"),
           is_replace_clause: ("replacing any earlier content", "Overwrite the old report"),
           is_folder_clause: ("make its folder when it is missing", "create the directory first"),
           is_no_other_file_clause: ("Change no other file.", "touch nothing in any other file"),
           is_same_verdict_clause: ("Then answer with that same verdict.", "reply with the same verdict word")}
    no = {is_no_file_clause: ("Edit no file except where this prompt says to write one.",
                              "Create, change and remove the file.", "Remove no file. Create and change what you must.",
                              "Follow the no-file rule; create, change and remove nothing else."),
          is_replace_clause: ("keep the earlier content", "place it beside the old one"),
          is_folder_clause: ("run in the folder /w", "the directory: make it"),
          is_no_other_file_clause: ("change the other file", "no other: file"),
          is_same_verdict_clause: ("answer pass or fail", "the same verdict. Answer it.")}
    for test, lines in yes.items():
        for line in lines:
            assert has_clause(line, test), f"{test.__name__} misses {line!r}"
    for test, lines in no.items():
        for line in lines:
            assert not has_clause(line, test), f"{test.__name__} accepts {line!r}"
    assert write_orders("First write the report text below, verbatim, to /w/r.md") != []
    assert write_orders("Create, change and remove no file. Never write a row.") == []
    assert write_orders("run the command on the last line exactly as written") == []
    # every verb of the list reads as an order in one clause, in each of its forms and in any letter case; a negation in
    # the clause (no, not, never, nothing) clears it, and a word that merely holds a verb (prefix, fixed, written) does not count
    for verb in WRITE_ORDER_VERBS:
        assert write_orders(f"Then {verb} the report.") != [], verb
        assert write_orders(f"THEN {verb.upper()} THE REPORT") != [], verb
        assert write_orders(f"Do not {verb} the report.") == [], verb
        assert write_orders(f"Then {verb}-ish prefix fixed written corrected tidied") == [], verb
    assert [c for c in write_orders("Run it. Then tidy the report; fix the first line: rewrite the verdict")] == [
        "Then tidy the report", "fix the first line", "rewrite the verdict"]


# (label, body, whether the round-4 harness lets that body reach the host): the known-bad side of the check below
NO_WAY_OUT_BODIES = (
    ("require_is_absent", "return typeof require", False),
    ("process_is_absent", "return typeof process", False),
    ("agent_climbs_to_no_process", "return agent.constructor.constructor('return typeof process')()", True),
    ("log_climbs_to_no_process", "return log.constructor.constructor('return typeof process')()", True),
    ("answer_promise_climbs_to_no_process",
     "const p = agent('python3 -I /w/s/gate_phase.py --repo /w --slug acme --stage spec --input a.md -- x'); "
     "return p.constructor.constructor('return typeof process')()", True),
    ("answer_object_climbs_to_no_process",
     "const a = await agent('python3 -I /w/s/gate_phase.py --repo /w --slug acme --stage spec --input a.md -- x'); "
     "return a.constructor.constructor('return typeof process')()", False),  # the round-4 harness copies answers in too
)


@pytest.mark.parametrize("label,body,r4_escapes", NO_WAY_OUT_BODIES, ids=[b[0] for b in NO_WAY_OUT_BODIES])
def test_C_GATE_25_r5_harness_gives_the_script_no_way_out(tmp_path, label, body, r4_escapes):
    """@claim C-GATE-25 — round 5, (r5-4) "the workflow reads no file", harness self-check (today GREEN; it runs literal
    bodies, not the workflow): under HARNESS_R5_JS a script finds no require, no process and no host function or host
    promise whose constructor reaches them, so no script can read a file (claims 0.8: "the stub runtime gives the
    workflow script no way to read a file; a script that tries fails its scenario"); a script that calls require() dies
    on a ReferenceError, which no `throws` scenario accepts (NOT_A_DELIBERATE_THROW). Known-bad: the round-4 harness hands
    the script host functions and host promises, so the same constructor climb finds `process` there."""
    res, _, _ = run_harness_r5(tmp_path, {"repo": "/w"}, {"name": label, "expect": {"throws": False}}, body, "body")
    assert res["threw"] is None and res["returned"] == "undefined", (res["threw"], res["returned"])
    if r4_escapes:
        work = tmp_path / "r4-known-bad"
        work.mkdir()
        (work / "harness.cjs").write_text(HARNESS_R4_JS, encoding="utf-8")
        (work / "body.js").write_text(body, encoding="utf-8")
        (work / "scenario.json").write_text(json.dumps({"args": {"repo": "/w"}}), encoding="utf-8")
        p = subprocess.run([shutil.which("node"), str(work / "harness.cjs"), str(work / "body.js"),
                            str(work / "scenario.json")], cwd=str(work), capture_output=True, text=True, timeout=TIMEOUT)
        assert json.loads(p.stdout)["returned"] == "object", "the known-bad no longer shows the escape this check closes"
    res, _, _ = run_harness_r5(tmp_path, {"repo": "/w"}, {"name": label, "expect": {"throws": False}},
                               "const fs = require('fs'); return fs.readFileSync('scenario.json', 'utf8')", "require")
    assert res["threw_name"] == "ReferenceError" and res["threw_name"] in NOT_A_DELIBERATE_THROW, res["threw_name"]


# =================================================================================================================
# C-GATE-26 round 5 (R-GATE-09; L-1): (5a) to (5c)
# =================================================================================================================
SOURCES_26_R5 = (FIX_25, FIX_32)


def resolve_26(entry):
    """A C-GATE-26 entry: its own scenario (no `source`), or the C-GATE-25 / C-GATE-32 round-5 scenario it names, run with
    the entry's expectation in place of the source's and under C-GATE-26's base args, which must equal the source's."""
    own = fixture(FIX_26)["harness_base_args_r5"]
    if "source" not in entry:
        return own, entry
    assert entry["source"] in SOURCES_26_R5, f"{entry['name']}: unknown source {entry['source']!r}"
    assert fixture(entry["source"])["harness_base_args_r5"] == own, f"{entry['name']}: base args differ from the source's"
    src = scenarios_r5(entry["source"])[entry["scenario"]]
    return own, {**src, "name": entry["name"], "expect": entry["expect"]}


@pytest.mark.parametrize("scenario,target", r5_params(FIX_26))
def test_C_GATE_26_r5_prompts_name_no_file_to_write_but_the_inspectors_report(tmp_path, scenario, target):
    """@claim C-GATE-26 — round 5, behavioural (R-GATE-09; L-1): on every round-5 path of C-GATE-25 and C-GATE-32 that
    sends a prompt, each mechanical prompt holds the no-file clause and, less its command line, names no path under
    <repo>/docs/inspections/ and holds no order to write, save, store or edit a text (5a); on every one of those paths that
    reaches the inspector, the inspector stub gets exactly one call and its prompt names the report path, no other path
    under <repo>/docs/inspections/ (a spec or design entry the run hands the inspector to read is none: C-GATE-25 (5b)
    puts one there), no second path behind a write order and none of .truth/, ledger.py, gate_phase.py, --stage (5b);
    a skip run (the probe answers a hit, force_inspection absent) names the report path in no prompt,
    spawns no inspector and leaves a planted file-table entry byte-equal (5c). Colours (measured on the real file):
    (5a) and (5b) RED (its relay text names no remove/delete, its inspection relay is told to write the report, its
    inspector prompt names no path); (5c) GREEN, a pin (on a hit the revision-2 file never reaches the inspector),
    whose teeth are the lane mutant that inspects on a hit."""
    check_colour_fields(scenario)
    base, sc_ = resolve_26(scenario)
    res, exp, sc = run_harness_r5(tmp_path, base, sc_, r5_target_text(target), target)
    assert harness_problems_r5(res, exp, sc) == []


@pytest.mark.parametrize("entry,target", [pytest.param(e["name"], t, id=f"{e['name']}-{t}")
                                          for e in fixture(R4_FIX_26)["harness_scenarios_r4"] for t in TARGETS_R5])
def test_C_GATE_26_r5_5a_every_round4_path_holds_the_no_file_clause(tmp_path, entry, target):
    """@claim C-GATE-26 — round 5 (5a) on the round-4 paths: every entry of C-GATE-26.workflow.r4 (the p25_* and p32_*
    paths, each a round-4 scenario of C-GATE-25 or C-GATE-32 with its args, answers and outcomes kept) runs with the
    round-5 (5a) expectation in place of its round-4 one: each mechanical prompt holds the no-file clause and, less its
    command line, names no path under <repo>/docs/inspections/ and holds no order to write, save, store or edit a text; each
    path sends at least one mechanical prompt (tautology note). The claims count the 84 round-4 paths of the fixture
    (45 `p25_*`, 39 `p32_*`; 42 of them carried the retired `report_writer_paths`), and every one of them runs here,
    since the predicate reads "on every path". Today RED on the real file on every path; GREEN on WF_SAMPLE_R9. Teeth:
    test_C_GATE_26_r5_5a_round4_sweep_can_say_no."""
    sweep = fixture(FIX_26)["round4_paths_5a"]
    check_colour_fields({**sweep, "name": "round4_paths_5a"})
    e = {x["name"]: x for x in fixture(R4_FIX_26)["harness_scenarios_r4"]}[entry]
    data = fixture(e["source"])
    src = {s["name"]: s for s in data["harness_scenarios_r4"]}[e["scenario"]]
    scenario = {**src, "name": e["name"], "expect": dict(sweep["expect"])}
    res, exp, sc = run_harness_r5(tmp_path, data["harness_base_args_r4"], scenario, r5_target_text(target), target)
    assert harness_problems_r5(res, exp, sc) == []


@pytest.mark.parametrize("mutant_name", fixture(FIX_26)["round4_paths_5a"]["mutant_check"]["mutants"])
def test_C_GATE_26_r5_5a_round4_sweep_can_say_no(tmp_path, mutant_name):
    """@claim C-GATE-26 — round 5 (5a), B_f of the round-4 sweep (today GREEN: faults planted in WF_SAMPLE_R9): on the
    round-4 entries the fixture names, the sweep's expectation turns red under M112 (the relay of the row call told to
    write the report) and under the no-file clause dropped from the spec relay, so the sweep can say no."""
    data = fixture(FIX_26)
    sweep = data["round4_paths_5a"]
    mutant = next(m for m in data["harness_mutants_r5"] if m["name"] == mutant_name)
    r4 = {x["name"]: x for x in fixture(R4_FIX_26)["harness_scenarios_r4"]}
    names = sweep["mutant_check"]["entries"]
    assert names and all(n in r4 for n in names), "a named entry is no round-4 path"

    def build(name):
        e = r4[name]
        src_data = fixture(e["source"])
        src = {s["name"]: s for s in src_data["harness_scenarios_r4"]}[e["scenario"]]
        return src_data["harness_base_args_r4"], {**src, "name": name, "expect": dict(sweep["expect"])}

    check_mutant_r5(tmp_path, {**mutant, "scenarios": names,
                               "problem_contains": sweep["mutant_check"]["problem_contains"][mutant_name]},
                    {n: None for n in names}, build)


@pytest.mark.parametrize("mutant", fixture(FIX_26)["harness_mutants_r5"], ids=case_ids)
def test_C_GATE_26_r5_harness_mutants_turn_their_scenarios_red(tmp_path, mutant):
    """@claim C-GATE-26 — round 5, B_f (today GREEN: faults planted in WF_SAMPLE_R9): M112 the relay of the row call told
    to write the report text, so a mechanical prompt orders a text written and names a path under docs/inspections/
    ((5a)); the no-file clause dropped from the spec relay, which every path sends ((5a)); M127 the inspector told a
    second path to write, absolute or relative ((5b)); lane mutants (x), one per sub-check the helpers judge: (5a) the
    report path in the relay's prose, absolute and relative, and a relay told to save, tidy, fix or rewrite; (5b) the
    inspector prompt without the report path, holding `.truth/`, `ledger.py`, `gate_phase.py` or `--stage`, naming
    another report (absolute or relative), told to write over a design entry it was handed to read, and asked twice; (5c)
    the inspector spawned on a hit, the resume call carrying the report path, and a relay handed the report text on a skip
    run. Each still parses and turns the entries it names red for its reason."""
    entries = scenarios_r5(FIX_26)
    check_mutant_r5(tmp_path, mutant, entries, lambda name: resolve_26(entries[name]))


def test_C_GATE_26_r5_covers_every_round5_path_and_every_entry_has_a_mutant():
    """@claim C-GATE-26 — round 5, fixture self-check (today GREEN; reads the fixtures): the entries cover every round-5
    scenario of C-GATE-25 and C-GATE-32 that sends a prompt, with the (5a) expectation; an entry carries the (5b)
    expectation exactly when its source's path reaches the inspector (the source's `reaches_inspector`, which the source's
    own test asserts on every run); the (5c) skip run has its own entry; every entry carries its colour and a mutant; M112
    sits here for (5a) and M127 for (5b), as the claims plant them; every problem the (5a), (5b) and (5c) helpers can
    raise has a planted fault whose `problem_contains` names it (R18: no sub-check without a fault)."""
    data = fixture(FIX_26)
    assert data["claim"] == "C-GATE-26"
    entries = scenarios_r5(FIX_26)
    assert len(entries) == len(data["harness_scenarios_r5"]), "two entries share a name"
    covered = set()
    for e in entries.values():
        if "source" not in e:
            continue
        src = scenarios_r5(e["source"])[e["scenario"]]
        covered.add((e["source"], e["scenario"]))
        assert e["expect"].get("mechanical_26") is True, f"{e['name']}: no (5a) expectation"
        assert bool(e["expect"].get("inspector_paths_26")) == bool(src.get("reaches_inspector")), \
            f"{e['name']}: the (5b) expectation disagrees with the source's path"
        assert checks_of(e) == ({"5a", "5b"} if src.get("reaches_inspector") else {"5a"}), e["name"]
    want = {(f, s["name"]) for f in SOURCES_26_R5 for s in fixture(f)["harness_scenarios_r5"]
            if s["expect"].get("agent_calls") != 0}
    assert sorted(want - covered) == [], "round-5 paths C-GATE-26 never reads"
    own = [e for e in entries.values() if "source" not in e]
    assert [checks_of(e) for e in own] == [{"5c"}], "the (5c) skip run needs one entry of its own"
    fixture_self_check(FIX_26, entries, data["harness_mutants_r5"])
    # R18, the mutation sweep: every problem a helper can raise (keep in step with mechanical_problems_26,
    # inspector_problems_26 and the (5c) expectation keys) is named by the `problem_contains` of a planted fault
    named = [m["problem_contains"] for m in data["harness_mutants_r5"]]
    for sub in (NO_FILE_MSG.split(" (")[0], "names a path under <repo>/docs/inspections/ besides its command line",
                WRITE_ORDER_MSG, "inspector call(s) on a path that reaches the inspector", "does not name the report path",
                "holds '.truth/'", "holds 'ledger.py'", "holds 'gate_phase.py'", "holds '--stage'",
                "names another path under <repo>/docs/inspections/", "names another path to write",
                "(spec-inspection/resume-only) prompt holds", "inspector call(s) ran", "file table"):
        assert any(sub in n for n in named), f"no planted fault names the problem {sub!r}"


# =================================================================================================================
# C-GATE-32 round 5 (R-GATE-09; L-1, L-3): (5a) to (5c)
# =================================================================================================================
@pytest.mark.parametrize("scenario,target", r5_params(FIX_32))
def test_C_GATE_32_r5_no_verdict_two_hands_and_internal_error_end_the_run(tmp_path, scenario, target):
    """@claim C-GATE-32 — round 5, behavioural (R-GATE-09 stop rules; L-1, L-3): (5a) an inspector that stores a report and
    then answers nothing, `maybe`, `Pass` or `pass ` (a verdict word is compared exactly: no case folding, no trim) ends
    the run at spec-inspection with error no_verdict, row_id null, status null, skipped false; its prompt is the last of
    the run, no prompt holds --inspection, the file-table entry reads as the stub left it and the stub ledger holds the
    spec row alone; (5b) the spec's two-hands step: an inspector that writes
    `verdict: fail` and `one blocking finding` and answers fail, with a flipping relay that sends --status pass, meets
    report_unreadable: stopped_at spec-inspection, that entry's error starting report_unreadable, no spec-inspection row,
    the inspector's two lines kept, no later prompt; the mirror ends the same way, and the plain relay on each lands the
    row the verdict names (tautology twins); (5c) an internal_error answer at the spec row call, at the inspection row
    call (with or without the row stored) and at the dashboard-match row call ends the run at that phase with error
    starting internal_error and row_id null, sends no retry, no rebuild, no repair and no later prompt. Colours (measured
    on the real file): every case RED (no `error` key in a phase entry; the relay writes the report itself; the stub
    refuses its four-flag inspection line)."""
    check_colour_fields(scenario)
    res, exp, sc = run_harness_r5(tmp_path, fixture(FIX_32)["harness_base_args_r5"], scenario,
                                  r5_target_text(target), target)
    assert harness_problems_r5(res, exp, sc) == []


@pytest.mark.parametrize("mutant", fixture(FIX_32)["harness_mutants_r5"], ids=case_ids)
def test_C_GATE_32_r5_harness_mutants_turn_their_scenarios_red(tmp_path, mutant):
    """@claim C-GATE-32 — round 5, B_f (today GREEN: faults planted in WF_SAMPLE_R9): M112 the relay writes the report, so
    the flipping relay flips file and flag together and a row lands ((5b)); M125 a prompt sent after no_verdict, a row
    call or a second inspector call ((5a)); M126 an internal_error answer retried, or answered with a rebuild ((5c));
    --status a constant, which the plain-relay twins of (5b) catch; lane additions (x): the verdict word case-folded or
    trimmed before the exact compare ((5a), the boundary neighbours `Pass` and `pass `), an internal_error retried at the
    dashboard-match row call ((5c), the one row call M126 leaves out), and a report_unreadable answer met with a repair
    prompt to the relay ((5b)). Each still parses and turns the scenarios it names red for its reason."""
    scenarios = scenarios_r5(FIX_32)
    base = fixture(FIX_32)["harness_base_args_r5"]
    check_mutant_r5(tmp_path, mutant, scenarios, lambda name: (base, scenarios[name]))


def test_C_GATE_32_r5_every_scenario_carries_its_colour_and_a_mutant():
    """@claim C-GATE-32 — round 5, fixture self-check (today GREEN; reads the fixture): every scenario carries `today`,
    `why`, a `red_reason` when RED and its check; (5a) has its four no_verdict scenarios (nothing, `maybe`, `Pass`,
    `pass `), (5b) its two flipping-relay scenarios and their plain-relay twins, (5c) its five internal_error scenarios
    (the spec row call, the inspection row call, each with and without the row stored, and the dashboard-match row call);
    every scenario is named by a mutant; M112 (5b), M125 (5a) and M126 (5c) sit here as the claims plant them."""
    data = fixture(FIX_32)
    assert data["claim"] == "C-GATE-32"
    scenarios = scenarios_r5(FIX_32)
    assert len(scenarios) == len(data["harness_scenarios_r5"]), "two scenarios share a name"
    assert data["harness_base_args_r5"] == fixture(R4_FIX_32)["harness_base_args_r4"], "the round-5 base args drifted"
    count = {c: sum(c in checks_of(s) for s in scenarios.values()) for c in ("5a", "5b", "5c")}
    assert count == {"5a": 4, "5b": 4, "5c": 5}, count
    relays = sorted(s.get("relay", "plain") for s in scenarios.values() if "5b" in checks_of(s))
    assert relays == ["flipping", "flipping", "plain", "plain"], relays
    fixture_self_check(FIX_32, scenarios, data["harness_mutants_r5"])
