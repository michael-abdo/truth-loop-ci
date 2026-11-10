export const meta = {
  name: 'pipeline',
  description: 'Product Development Pipeline: the Spec-box gates (spec check, different-model spec inspection, dashboard match), each recorded as one ledger row by the phase driver, gate_phase.py',
  phases: [
    { title: 'Spec', detail: 'the spec checker run through the phase driver (resume skips a passed gate on unchanged bytes)' },
    { title: 'Spec inspection', detail: 'a different-model agent reads the spec against the design docs; the phase driver records the verdict' },
    { title: 'Dashboard match', detail: 'the dashboard-match checker run through the phase driver (the pinned pull record)' },
  ],
}

// ---- inputs -----------------------------------------------------------------------------------
// repo: the adopting repo (its .truth/ ledger) · slug: the feature slug · spec: the spec path, repo-relative
// design: the design docs the spec cites, repo-relative · scripts_dir (optional): the folder holding the driver and
// the checkers, default <repo>/skills/pipeline/scripts · inspector_model / author_model (optional, defaults opus /
// fable; the default is logged): the two models I2 needs to differ · max_age_hours (optional): dashboard_match --max-age
const A = args || {}
for (const k of ['repo', 'slug', 'spec', 'design']) if (!A[k]) throw new Error(`pipeline: missing arg ${k}`)
if (!Array.isArray(A.design) || !A.design.length) throw new Error('pipeline: design must be a non-empty list of paths')
const S = A.scripts_dir || `${A.repo}/skills/pipeline/scripts`
const INSPECTOR = A.inspector_model || 'opus'
const AUTHOR = A.author_model || 'fable'
const MAX_AGE = A.max_age_hours == null ? 24 : A.max_age_hours
const REPORT_DIR = `${A.repo}/docs/inspections`

const DRIVER_SCHEMA = {
  type: 'object',
  properties: {
    ok: { type: 'boolean' }, exit: { type: 'number' }, slug: { type: 'string' }, stage: { type: 'string' },
    skipped: { type: 'boolean' }, status: { type: ['string', 'null'] }, row_id: { type: ['number', 'null'] },
    input_hash: { type: ['string', 'null'] }, error: { type: 'string' },
  },
  required: ['ok', 'exit', 'slug', 'stage', 'skipped', 'status', 'row_id'],
}
const SAFETY = `Mechanical task, no judgment. Run the command EXACTLY as written, in ONE Bash call, from ${A.repo}.
Copy the driver's stdout JSON fields into the structured result (ok, exit, slug, stage, skipped, status, row_id,
input_hash, error if present). Edit no file. No commits, no pushes.`

// every gate goes through the driver, which holds the gate logic; the workflow only orders the phases
const inputs = [A.spec, ...A.design].map((p) => `--input ${p}`).join(' ')
const designs = A.design.map((p) => `--design ${p}`).join(' ')
const stop = (name, r) => {
  if (!r) throw new Error(`pipeline: the ${name} phase agent returned nothing`)
  if (!r.ok) throw new Error(`pipeline stopped at ${name}: status ${r.status} exit ${r.exit} row ${r.row_id}${r.error ? ' error ' + r.error : ''}`.slice(0, 2000))
  return { phase: name, row_id: r.row_id, status: r.status, skipped: r.skipped, exit: r.exit }
}

// ---- 1. spec -------------------------------------------------------------------------------------
phase('Spec')
const specCmd = `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec ${inputs} -- python3 -I ${S}/spec_check.py --spec ${A.spec} ${designs}`
const specRow = stop('spec', await agent(`${SAFETY}\n\n${specCmd}`, { label: 'gate:spec', phase: 'Spec', model: 'sonnet', effort: 'low', schema: DRIVER_SCHEMA }))
log(`spec: row ${specRow.row_id} ${specRow.skipped ? 'skipped (resume)' : specRow.status}`)

// ---- 2. spec-inspection (I2: a model that did not write the spec reads it) ----------------------
phase('Spec inspection')
if (!A.author_model) log(`spec-inspection: author_model not passed; the inspection row will record independent_of ${AUTHOR}, an assumption`)
// cheap pre-check before the costly inspector runs; the driver stays the authority and refuses the same pair
if (String(INSPECTOR).trim().toLowerCase() === String(AUTHOR).trim().toLowerCase()) throw new Error(`pipeline: inspector_model equals author_model (${AUTHOR}); I2 needs two models`)
const INSPECT_SCHEMA = { type: 'object', properties: { verdict: { type: 'string', enum: ['pass', 'fail'] }, report: { type: 'string' } }, required: ['verdict', 'report'] }
const inspection = await agent(`Use your maximum reasoning depth. You did NOT write this spec; inspect it (I2).
Read, read-only, in ${A.repo}: the spec ${A.spec} and the design docs it cites: ${A.design.join(', ')}.
Checklist (the Spec box): every design element reaches at least one requirement that names it; every requirement
has an id, a precise predicate and one human-verifiable Pass/fail line; non-goals and open questions (each with a
default) are present; no requirement restates an implementation; no requirement is untestable or contradicts another;
the spec names no company, repo, cloud account or person (project-agnostic). Answer verdict pass only when every
item holds. report = a markdown list: each finding with the requirement or element id, what fails, and the fix;
or "no findings" plus the checklist items you confirmed. Edit no file.`, { label: 'inspect:spec', phase: 'Spec inspection', model: INSPECTOR, effort: 'max', schema: INSPECT_SCHEMA })
if (!inspection) throw new Error('pipeline: the spec inspector returned nothing')
const reportFile = `${REPORT_DIR}/${A.slug}-spec-inspection.md`
const inspCmd = `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec-inspection ${inputs} --inspection --model ${INSPECTOR} --independent-of ${AUTHOR} --status ${inspection.verdict} --report-file ${reportFile}`
const inspRow = stop('spec-inspection', await agent(`${SAFETY}
First write the inspector's report text below, verbatim, to ${reportFile} (mkdir -p its folder). Then run:

${inspCmd}

--- report text (write exactly this) ---
${inspection.report}`, { label: 'gate:spec-inspection', phase: 'Spec inspection', model: 'sonnet', effort: 'low', schema: DRIVER_SCHEMA }))
log(`spec-inspection: row ${inspRow.row_id} ${inspRow.status} (${INSPECTOR} independent of ${AUTHOR})`)

// ---- 3. dashboard-match (the 🟢 loop: formulas reproduce the pinned pull record) -----------------
phase('Dashboard match')
const pullAgent = await agent(`Read-only. Open ${A.repo}/${A.spec} and return the path on the single line matching
"> pull: <path> sha256:<hex>" (the path exactly as written, relative to the spec's folder), or an empty string when
the spec has no such line. Edit no file.`, { label: 'read:pull-pin', phase: 'Dashboard match', model: 'sonnet', effort: 'low', schema: { type: 'object', properties: { pull_path: { type: 'string' } }, required: ['pull_path'] } })
const specDir = A.spec.includes('/') ? A.spec.slice(0, A.spec.lastIndexOf('/')) : '.'
const pullInput = pullAgent && pullAgent.pull_path ? ` --input ${specDir}/${pullAgent.pull_path}` : ''
if (!pullInput) log('dashboard-match: the spec carries no pull pin; the checker will report PULL_UNPINNED and the gate reads fail')
const dashCmd = `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage dashboard-match --input ${A.spec}${pullInput} -- python3 -I ${S}/dashboard_match.py --spec ${A.spec} --max-age ${MAX_AGE}`
const dashRow = stop('dashboard-match', await agent(`${SAFETY}\n\n${dashCmd}`, { label: 'gate:dashboard-match', phase: 'Dashboard match', model: 'sonnet', effort: 'low', schema: DRIVER_SCHEMA }))
log(`dashboard-match: row ${dashRow.row_id} ${dashRow.skipped ? 'skipped (resume)' : dashRow.status}`)

return { slug: A.slug, spec: A.spec, phases: [specRow, inspRow, dashRow], models: { inspector: INSPECTOR, author: AUTHOR } }
