export const meta = {
  name: 'pipeline',
  description: 'Product Development Pipeline: the Spec-box gates (spec check, different-model spec inspection, dashboard match), each recorded as one ledger row by the phase driver, gate_phase.py',
  phases: [
    { title: 'Spec', detail: 'the spec checker run through the phase driver (resume skips a passed gate on unchanged bytes)' },
    { title: 'Spec inspection', detail: 'the driver is asked first whether the gate would skip; if not, a different-model reader inspects the spec, writes its own report file and answers the verdict, and the driver records it' },
    { title: 'Dashboard match', detail: 'the dashboard-match checker run through the phase driver, forced past resume, with the pinned pull record joined to the inputs by the driver' },
  ],
}

// ---- inputs -----------------------------------------------------------------------------------
// required: repo (the adopting repo, an absolute path, holds the .truth/ ledger) · slug (the feature slug) · spec (repo-relative path)
//   design (the design docs the spec cites, repo-relative list) · author_model (the model that wrote the spec; no
//   default, so the inspection row never names a model nobody passed) · scripts_dir (the folder holding the driver and the
//   checkers; a relative value resolves against repo; no default fits a repo other than the plugin's own)
// optional: inspector_model (default opus) · max_age_hours (default 24; 0 is a value) · dashboard (default true; false gives
//   that phase not_run, after a formula probe) · force_inspection (default false; true inspects again although the gate would skip)
// A failed phase ends the run by a return that names it in stopped_at; only a bad argument throws, before any agent.
const A = args || {}
for (const k of ['repo', 'slug', 'spec', 'design', 'author_model', 'scripts_dir']) if (!A[k]) throw new Error(`pipeline: missing arg ${k}`)
if (typeof A.repo !== 'string' || !A.repo.startsWith('/')) throw new Error('pipeline: repo must be an absolute path')
if (!Array.isArray(A.design) || !A.design.length) throw new Error('pipeline: design must be a non-empty list of paths')
if (typeof A.slug !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9._-]*$/.test(A.slug)) throw new Error('pipeline: slug fails [A-Za-z0-9][A-Za-z0-9._-]*')
if (typeof A.scripts_dir !== 'string') throw new Error('pipeline: scripts_dir must be a path')
for (const k of ['dashboard', 'force_inspection']) if (k in A && typeof A[k] !== 'boolean') throw new Error(`pipeline: ${k} must be true or false`)
if ('max_age_hours' in A && !(typeof A.max_age_hours === 'number' && Number.isFinite(A.max_age_hours) && A.max_age_hours >= 0)) throw new Error('pipeline: max_age_hours must be a finite number of hours, 0 or more')
const INSPECTOR = 'inspector_model' in A ? A.inspector_model : 'opus'
const AUTHOR = A.author_model
const fold = (s) => (typeof s === 'string' ? s.trim().toLowerCase() : '')
const AUTHOR_KEY = fold(AUTHOR)
const INSPECTOR_KEY = fold(INSPECTOR)
if (!AUTHOR_KEY) throw new Error('pipeline: the author model name is blank after trimming')
if (!INSPECTOR_KEY) throw new Error('pipeline: the inspector model name is blank after trimming')
// cheap early stop before any agent spends effort; the driver stays the authority and refuses the same pair (R-GATE-07)
if (AUTHOR_KEY.includes(INSPECTOR_KEY) || INSPECTOR_KEY.includes(AUTHOR_KEY)) throw new Error(`pipeline: the inspector model (${INSPECTOR}) and the author model (${AUTHOR}) name one model; I2 needs two models`)
const MAX_AGE = 'max_age_hours' in A ? A.max_age_hours : 24
const DASHBOARD = 'dashboard' in A ? A.dashboard : true
const FORCE_INSPECTION = 'force_inspection' in A ? A.force_inspection : false
const S = A.scripts_dir.startsWith('/') ? A.scripts_dir : `${A.repo}/${A.scripts_dir}`
const REPORT = `${A.repo}/docs/inspections/${A.slug}-spec-inspection.md`
// K-5: a spec or design entry that names the report file the inspector writes throws before any agent; names only, collapsed as R-GATE-10 does
const collapse = (p) => { const out = []; for (const part of p.split('/')) { if (part === '' || part === '.') continue; if (part === '..') out.pop(); else out.push(part) } return `/${out.join('/')}` }
const namesReport = (p) => typeof p === 'string' && collapse(p.startsWith('/') ? p : `${A.repo}/${p}`) === collapse(REPORT)
for (const p of [A.spec, ...A.design]) if (namesReport(p)) throw new Error(`pipeline: ${p} names the report file the inspector writes (K-5)`)

const VERDICT_SCHEMA = { type: 'object', properties: { verdict: { type: 'string', enum: ['pass', 'fail'] } }, required: ['verdict'] }
const RELAY_SCHEMA = {
  type: 'object',
  properties: {
    process_exit: { type: 'integer' },
    ok: { type: 'boolean' }, exit: { type: 'number' }, slug: { type: 'string' }, stage: { type: 'string' }, mode: { type: 'string' },
    skipped: { type: 'boolean' }, status: { type: ['string', 'null'] }, row_id: { type: ['number', 'null'] },
    input_hash: { type: ['string', 'null'] }, input_stamp: { type: ['string', 'null'] },
    resume: { type: 'object' }, error: { type: 'string' },
  },
  required: ['process_exit'],
}
// a mechanical agent runs one command and nothing else; it holds no file text, so no mechanical agent writes the report (L-1)
const RELAY = `Mechanical task, no judgment. From the folder ${A.repo}, run the command on the last line exactly as written, in ONE Bash call.
Answer with the JSON object the command printed on stdout, every key as printed (ok, exit, slug, stage, mode, skipped, status, row_id,
input_hash, input_stamp, resume, error when present), plus process_exit: the exit code you saw. When stdout held no JSON, answer process_exit alone.
Beyond what the command itself does, create, change and remove no file. No commits, no pushes.`

// every gate goes through the driver, which holds the gate logic; the workflow only orders the phases
const inputs = [A.spec, ...A.design].map((p) => `--input ${p}`).join(' ')
const designs = A.design.map((p) => `--design ${p}`).join(' ')
const relay = (title, cmd, note = '') => agent(`${RELAY}${note}\n\n${cmd}`, { label: `gate:${title}`, phase: title, model: 'sonnet', effort: 'low', schema: RELAY_SCHEMA })
const phases = []
const models = { inspector: INSPECTOR, author: AUTHOR }
const done = (stopped_at) => ({ slug: A.slug, spec: A.spec, stopped_at, phases, models })
const stop = (name, error) => { phases.push({ phase: name, row_id: null, status: null, skipped: false, error }); return done(name) }
const keep = (name, r) => { phases.push({ phase: name, row_id: r.row_id, status: r.status, skipped: r.skipped, error: r.error === undefined ? null : r.error }) }
// a driver call is void when the relay answers nothing, carries no driver JSON, or its exit differs from process_exit; the slug, stage and mode must match the command
const isVoid = (r, stage, mode) => !r || typeof r !== 'object' || !('exit' in r) || r.exit !== r.process_exit || r.slug !== A.slug || r.stage !== stage || r.mode !== mode

// the inspector reads the spec (I2) and writes its own report file at the one path it is told; the workflow reads no file
const INSPECT = `Use your maximum reasoning depth. You did NOT write this spec; inspect it (I2).
Read, read-only, in ${A.repo}: the spec ${A.spec} and the design docs it cites: ${A.design.join(', ')}.
Checklist (the Spec box): every design element reaches at least one requirement that names it; every requirement
has an id, a precise predicate and one human-verifiable Pass/fail line; non-goals and open questions (each with a
default) are present; no requirement restates an implementation; no requirement is untestable or contradicts another;
the spec names no company, repo, cloud account or person (project-agnostic). Severity rule (PIPELINE.md I2): a finding
is BLOCKING when it falls in one of five classes: a contradiction (two rules, or the spec and a design element, cannot both hold);
a fail-open gap (a rule lets a gate pass, skip or record a verdict it should not); an untestable requirement (no test could check it);
a missing id, Pass/fail line or open-question default; a project name. Every other finding (wording, an undefined term,
an edge case the spec leaves open) is NON-BLOCKING. Answer pass when no finding is blocking, else fail.
Write your report to the file ${REPORT}, replacing any earlier content of that file, and make its folder when it is missing.
The first line of the report reads verdict: pass or verdict: fail and nothing else. After it, a markdown list under "## Blocking" then
"## Non-blocking": each finding with the requirement or element id, what fails, and the fix (for a non-blocking one, the default an open
question should carry); or "no findings" plus the checklist items you confirmed.
Change no other file.
Then answer with that same verdict, pass or fail, in the verdict field.`

// dashboard: false is allowed only for a spec that holds no formula: one read-only probe before any row, the one check made outside the driver (G-6)
if (!DASHBOARD) {
  const f = await relay('formula-probe', `python3 -I ${S}/dashboard_match.py --spec ${A.spec}`, ' The command only reads the spec.')
  const noFormulas = !!f && typeof f === 'object' && f.process_exit === 2 && f.exit === 2 && typeof f.error === 'string' && f.error.startsWith('no_formulas')
  if (!noFormulas) throw new Error('pipeline: dashboard: false needs a spec with no formula; the formula probe did not answer no_formulas')
}

// 1. spec
phase('Spec')
const r1 = await relay('spec', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec ${inputs} -- python3 -I ${S}/spec_check.py --spec ${A.spec} ${designs}`)
if (isVoid(r1, 'spec', 'checker')) return stop('spec', 'no_driver_answer')
keep('spec', r1)
if (r1.exit !== 0) return done('spec')

// 2. spec-inspection (I2: a model that did not write the spec reads it); the resume question comes first, because
// an inspection run never consults resume and the inspector's answer costs a model run
phase('Spec inspection')
const q = await relay('spec-inspection:resume', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec-inspection ${inputs} --resume-only`)
if (isVoid(q, 'spec-inspection', 'resume-only')) return stop('spec-inspection', 'no_driver_answer')
if (q.exit === 2) { keep('spec-inspection', q); return done('spec-inspection') }
const hit = q.skipped === true && q.ok === true && !!q.resume && q.resume.skip === true
const miss = q.skipped === false && q.ok === false && !!q.resume && q.resume.skip === false
if (q.exit !== 0 || (!hit && !miss)) return stop('spec-inspection', 'no_driver_answer')
if (hit && !FORCE_INSPECTION) keep('spec-inspection', q)
else {
  const v = await agent(INSPECT, { label: 'inspect:spec', phase: 'Spec inspection', model: INSPECTOR, effort: 'max', schema: VERDICT_SCHEMA })
  if (!v || (v.verdict !== 'pass' && v.verdict !== 'fail')) return stop('spec-inspection', 'no_verdict')
  // the verdict line in the file comes from the inspector, the --status flag from its answer: two hands (R-GATE-07 refuses a mismatch)
  const r2 = await relay('spec-inspection', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec-inspection ${inputs} --inspection --model ${INSPECTOR} --independent-of ${AUTHOR} --status ${v.verdict} --report-file ${REPORT} --expect-input-hash ${q.input_hash} --expect-input-stamp ${q.input_stamp}`)
  if (isVoid(r2, 'spec-inspection', 'inspection') || (typeof r2.row_id === 'number' && r2.status !== v.verdict)) return stop('spec-inspection', 'no_driver_answer')
  keep('spec-inspection', r2)
  if (r2.exit !== 0) return done('spec-inspection')
}

// 3. dashboard-match: forced past resume (the checker reads the clock); the driver adds the pinned pull record
phase('Dashboard match')
if (!DASHBOARD) {
  phases.push({ phase: 'dashboard-match', row_id: null, status: 'not_run', skipped: false, error: null })
  log('dashboard-match: not run (dashboard false); no row written')
  return done(null)
}
const r3 = await relay('dashboard-match', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage dashboard-match --force --input ${A.spec} --pin-input ${A.spec} -- python3 -I ${S}/dashboard_match.py --spec ${A.spec} --max-age ${MAX_AGE}`)
if (isVoid(r3, 'dashboard-match', 'checker')) return stop('dashboard-match', 'no_driver_answer')
keep('dashboard-match', r3)
return done(r3.exit === 0 ? null : 'dashboard-match')
