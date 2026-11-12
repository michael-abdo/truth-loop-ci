export const meta = {
  name: 'pipeline',
  description: 'Product Development Pipeline: the Spec-box gates (spec check, different-model spec inspection, dashboard match), each recorded as one ledger row by the phase driver, gate_phase.py',
  phases: [
    { title: 'Spec', detail: 'the spec checker run through the phase driver (resume skips a passed gate on unchanged bytes)' },
    { title: 'Spec inspection', detail: 'the driver is asked first whether the gate would skip; if not, a different-model reader inspects the spec and the driver records the verdict' },
    { title: 'Dashboard match', detail: 'the dashboard-match checker run through the phase driver, forced past resume, with the pinned pull record joined to the inputs by the driver' },
  ],
}

// ---- inputs -----------------------------------------------------------------------------------
// required: repo (the adopting repo, holds the .truth/ ledger) · slug (the feature slug) · spec (repo-relative path)
//   design (the design docs the spec cites, repo-relative list) · author_model (the model that wrote the spec; no
//   default, so the inspection row never names a model nobody passed)
// optional: scripts_dir (the folder holding the driver and the checkers, default <repo>/skills/pipeline/scripts)
//   inspector_model (default opus) · max_age_hours (default 24) · dashboard (default true; false gives that phase not_run)
//   force_inspection (default false; true inspects again although the gate would skip)
// A failed phase ends the run by a return that names it in stopped_at; only a bad argument throws, before any agent.
const A = args || {}
for (const k of ['repo', 'slug', 'spec', 'design', 'author_model']) if (!A[k]) throw new Error(`pipeline: missing arg ${k}`)
if (!Array.isArray(A.design) || !A.design.length) throw new Error('pipeline: design must be a non-empty list of paths')
const S = A.scripts_dir || `${A.repo}/skills/pipeline/scripts`
const INSPECTOR = A.inspector_model || 'opus'
const AUTHOR = A.author_model
const MAX_AGE = A.max_age_hours == null ? 24 : A.max_age_hours
const FORCE_INSPECTION = A.force_inspection === true
const DASHBOARD = A.dashboard !== false
const REPORT = `${A.repo}/docs/inspections/${A.slug}-spec-inspection.md`
const same = (a, b) => String(a).trim().toLowerCase() === String(b).trim().toLowerCase()
// cheap pre-check before any agent spends effort; the driver stays the authority and refuses the same pair
if (same(INSPECTOR, AUTHOR)) throw new Error(`pipeline: inspector_model equals author_model (${AUTHOR}); I2 needs two models`)

const DRIVER_SCHEMA = {
  type: 'object',
  properties: {
    ok: { type: 'boolean' }, exit: { type: 'number' }, slug: { type: 'string' }, stage: { type: 'string' },
    skipped: { type: 'boolean' }, status: { type: ['string', 'null'] }, row_id: { type: ['number', 'null'] },
    input_hash: { type: ['string', 'null'] }, error: { type: 'string' },
  },
  required: ['ok', 'exit', 'slug', 'stage', 'skipped', 'status', 'row_id'],
}
const INSPECT_SCHEMA = { type: 'object', properties: { verdict: { type: 'string', enum: ['pass', 'fail'] }, report: { type: 'string' } }, required: ['verdict', 'report'] }
const SAFETY = `Mechanical task, no judgment. Run the driver command on the last line EXACTLY as written, in ONE Bash call,
from ${A.repo}. Copy the driver's stdout JSON fields into the structured result (ok, exit, slug, stage, skipped,
status, row_id, input_hash, error if present). Edit no file except where this prompt says to write one. No commits, no pushes.`

// every gate goes through the driver, which holds the gate logic; the workflow only orders the phases
const inputs = [A.spec, ...A.design].map((p) => `--input ${p}`).join(' ')
const designs = A.design.map((p) => `--design ${p}`).join(' ')
const relay = (title, cmd, before = '') => agent(`${SAFETY}${before}\n\n${cmd}`, { label: `gate:${title}`, phase: title, model: 'sonnet', effort: 'low', schema: DRIVER_SCHEMA })
const phases = []
const done = (stopped_at) => ({ slug: A.slug, spec: A.spec, stopped_at, phases, models: { inspector: INSPECTOR, author: AUTHOR } })

const steps = [
  // 1. spec
  ['spec', 'Spec', () => relay('spec', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec ${inputs} -- python3 -I ${S}/spec_check.py --spec ${A.spec} ${designs}`)],
  // 2. spec-inspection (I2: a model that did not write the spec reads it); the resume question comes first, because
  // an inspection run never consults resume and the inspector's answer costs a model run
  ['spec-inspection', 'Spec inspection', async () => {
    const q = await relay('spec-inspection:resume', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec-inspection ${inputs} --resume-only`)
    if (!q || q.exit !== 0 || (q.skipped === true && !FORCE_INSPECTION)) return q
    const v = await agent(`Use your maximum reasoning depth. You did NOT write this spec; inspect it (I2).
Read, read-only, in ${A.repo}: the spec ${A.spec} and the design docs it cites: ${A.design.join(', ')}.
Checklist (the Spec box): every design element reaches at least one requirement that names it; every requirement
has an id, a precise predicate and one human-verifiable Pass/fail line; non-goals and open questions (each with a
default) are present; no requirement restates an implementation; no requirement is untestable or contradicts another;
the spec names no company, repo, cloud account or person (project-agnostic). Severity rule (PIPELINE.md I2): a finding
is BLOCKING when two rules (or the spec and a design element) cannot both hold, when a rule lets a gate pass, skip or
record a verdict it should not (fail-open), when no test could check a requirement, when an id, a Pass/fail line or an
open question's default is missing, or when the spec names a project; every other finding (wording, an undefined term,
an edge case the spec leaves open) is NON-BLOCKING. Answer verdict pass when no finding is blocking. report = a
markdown list under "## Blocking" then "## Non-blocking": each finding with the requirement or element id, what fails,
and the fix (for a non-blocking one, the default an open question should carry); or "no findings" plus the checklist
items you confirmed. Edit no file.`, { label: 'inspect:spec', phase: 'Spec inspection', model: INSPECTOR, effort: 'max', schema: INSPECT_SCHEMA })
    if (!v) return null
    return relay('spec-inspection', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec-inspection ${inputs} --inspection --model ${INSPECTOR} --independent-of ${AUTHOR} --status ${v.verdict} --report-file ${REPORT}`,
      `\nFirst write the inspector's report text below, verbatim, to ${REPORT} (mkdir -p its folder). Then run the command on the last line.\n--- report text (write exactly this) ---\n${v.report}\n--- end of report text ---`)
  }],
  // 3. dashboard-match: forced past resume (the checker reads the clock); the driver adds the pinned pull record
  ['dashboard-match', 'Dashboard match', () => relay('dashboard-match', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage dashboard-match --force --input ${A.spec} --pin-input ${A.spec} -- python3 -I ${S}/dashboard_match.py --spec ${A.spec} --max-age ${MAX_AGE}`)],
]

for (const [name, title, run] of steps) {
  phase(title)
  if (name === 'dashboard-match' && !DASHBOARD) {
    phases.push({ phase: name, row_id: null, status: 'not_run', skipped: false })
    log('dashboard-match: not run (dashboard false); no row written')
    continue
  }
  const r = (await run()) || { ok: false, row_id: null, status: null, skipped: false }
  phases.push({ phase: name, row_id: r.row_id, status: r.status, skipped: r.skipped })
  log(`${name}: row ${r.row_id} ${r.skipped ? 'skipped (resume)' : r.status}`)
  if (r.ok !== true) return done(name)
}
return done(null)
