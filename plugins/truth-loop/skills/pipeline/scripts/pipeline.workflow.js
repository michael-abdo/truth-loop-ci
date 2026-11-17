export const meta = {
  name: 'pipeline',
  description: 'Product Development Pipeline: the Spec-box gates (spec check, different-model spec inspection, dashboard match), each recorded as one ledger row by the phase driver, gate_phase.py',
  phases: [
    { title: 'Spec', detail: 'the spec checker run through the phase driver (resume skips a passed gate on unchanged bytes)' },
    { title: 'Spec inspection', detail: 'the driver is asked first whether the gate would skip; if not, a different-model reader inspects the spec, writes its own report file and answers the verdict, and the driver records it' },
    { title: 'Dashboard match', detail: 'the dashboard-match checker run through the phase driver, forced past resume, with the pinned pull record joined to the inputs by the driver' },
    { title: 'Truth', detail: 'only with the truth arg: four resume probes, then at most one truth-telling child run, then the claim, test, review and handoff gates through the truth gate script, each recorded as one ledger row by the phase driver' },
  ],
}

// ---- inputs -----------------------------------------------------------------------------------
// required: repo (the adopting repo, an absolute path, holds the .truth/ ledger) · slug (the feature slug) · spec (repo-relative path)
//   design (the design docs the spec cites, repo-relative list) · author_model (the model that wrote the spec; no
//   default, so the inspection row never names a model nobody passed) · scripts_dir (the folder holding the driver and the
//   checkers; a relative value resolves against repo; no default fits a repo other than the plugin's own)
// optional: inspector_model (default opus) · max_age_hours (default 24; 0 is a value) · dashboard (default true; false gives
//   that phase not_run, after a formula probe) · force_inspection (default false; true inspects again although the gate would skip)
//   truth (default absent; an object: the four truth phases run after dashboard-match) with required target, claims_path, test_command,
//   scripts_dir (the truth-telling scripts folder) and review_model, and optional author_models, map_path, handoff_path, facts_path,
//   fixtures_dir, id_pattern, context_paths and constraints. Absent, the run is the run without it: same phases, same prompts, same keys.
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

// the truth arg (R-TRUTH-11), checked before any agent runs; names only, collapsed as R-GATE-10 does
const HAS_TRUTH = 'truth' in A
const T = HAS_TRUTH ? A.truth : null
const TP = {}
const badTruth = (why) => { throw new Error(`pipeline: truth: ${why}`) }
const foldEqual = (a, b) => { const x = fold(a); const y = fold(b); return x.includes(y) || y.includes(x) }
if (HAS_TRUTH) {
  if (T === null || typeof T !== 'object' || Array.isArray(T)) badTruth('must be a plain object')
  for (const k of ['target', 'claims_path', 'test_command', 'scripts_dir', 'review_model']) if (typeof T[k] !== 'string' || !T[k].trim()) badTruth(`${k} is required: a non-blank string`)
  const blankName = (m) => typeof m !== 'string' || !m.trim()
  const hasMenu = 'author_models' in T
  const menuList = T.author_models
  if (hasMenu && !(Array.isArray(menuList) && !menuList.some(blankName))) badTruth('author_models must be a list of non-blank strings')
  // the child's own menu: author_models when it is a non-empty list, else fable and opus
  const menu = 'author_models' in T && T.author_models.length ? T.author_models : ['fable', 'opus']
  for (const m of menu) if (foldEqual(m, T.review_model)) badTruth(`review_model ${T.review_model} names the same model as the author model ${m}`)
  for (const k of ['id_pattern', 'constraints']) if (k in T && typeof T[k] !== 'string') badTruth(`${k} must be a string`)
  if ('context_paths' in T && (!Array.isArray(T.context_paths) || T.context_paths.some((m) => typeof m !== 'string'))) badTruth('context_paths must be a list of strings')
  TP.map = 'map_path' in T ? T.map_path : `docs/specs/${A.slug}-claims-map.json`
  TP.handoff = 'handoff_path' in T ? T.handoff_path : `docs/specs/${A.slug}-handoff.json`
  TP.facts = 'facts_path' in T ? T.facts_path : `docs/specs/${A.slug}-review-facts.json`
  TP.fixtures = 'fixtures_dir' in T ? T.fixtures_dir : 'fixtures/known-bad'
  const named = [['spec', A.spec], ['claims_path', T.claims_path], ['map_path', TP.map], ['handoff_path', TP.handoff], ['facts_path', TP.facts], ['fixtures_dir', TP.fixtures]]
  for (const [k, p] of named) if (typeof p !== 'string' || !p.trim() || p.startsWith('/')) badTruth(`${k} must be a repo-relative path`)
  for (const [k, p] of named) if (p.split('/').includes('..')) badTruth(`${k} holds a .. segment`)
  if (/[\r\n]/.test(T.test_command)) badTruth('test_command holds a line break')
  const five = named.slice(0, 5).map(([, p]) => collapse(`${A.repo}/${p}`))
  if (new Set(five).size !== five.length) badTruth('two of spec, claims_path, map_path, handoff_path and facts_path name one path')
}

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
const TR = { child_slug: null, child_ran: false, child_error: null }
const done = (stopped_at) => (HAS_TRUTH ? { slug: A.slug, spec: A.spec, stopped_at, phases, models, child_slug: TR.child_slug, child_ran: TR.child_ran, child_error: TR.child_error } : { slug: A.slug, spec: A.spec, stopped_at, phases, models })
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

// ---- the four truth phases (R-TRUTH-11, R-TRUTH-13): after dashboard-match, only with the truth arg ----------------------------
// Every command goes to one mechanical relay agent and nothing else; the truth gate script holds the gate logic, the driver
// writes the rows, and this function only orders the calls: resume probes, plan, one child run, adopt, then the checker rows.
const TRUTH_SCHEMA = {
  type: 'object',
  properties: Object.assign({}, RELAY_SCHEMA.properties, {
    phase: { type: 'string' }, branch: { type: 'string' }, head: { type: 'string' }, child_slug: { type: 'string' },
    claims_model: { type: ['string', 'null'] }, adopted: { type: 'boolean' },
  }),
  required: ['process_exit'],
}
const WHOLE = ' Answer with the whole stdout object: every key as printed, phase and exit included.'
const truthPhases = async () => {
  phase('Truth')
  const PH = ['claim', 'test', 'review', 'handoff']
  const TGS = `python3 -I ${S}/truth_gate.py`
  const call = (title, cmd) => agent(`${RELAY}${WHOLE}\n\n${cmd}`, { label: `truth:${title}`, phase: 'Truth', model: 'sonnet', effort: 'low', schema: TRUTH_SCHEMA })
  // a value the relay's shell reads as one word, byte for byte: bare when it holds only safe characters, else in single quotes
  const sh = (s) => (/^[A-Za-z0-9_@%+=:,./-]+$/.test(s) ? s : `'${s.split("'").join(`'"'"'`)}'`)
  const idp = typeof T.id_pattern === 'string' ? ` --id-pattern ${sh(T.id_pattern)}` : ''
  const FL = {
    claim: `--spec ${sh(A.spec)} --claims ${sh(T.claims_path)}${idp}`,
    test: `--spec ${sh(A.spec)} --claims ${sh(T.claims_path)} --fixtures ${sh(TP.fixtures)} --test-command ${sh(T.test_command)}${idp}`,
    review: `--spec ${sh(A.spec)} --claims ${sh(T.claims_path)} --fixtures ${sh(TP.fixtures)}`,
    handoff: `--spec ${sh(A.spec)} --claims ${sh(T.claims_path)} --fixtures ${sh(TP.fixtures)} --handoff ${sh(TP.handoff)} --test-command ${sh(T.test_command)}`,
  }
  const drive = (ph, probe) => call(probe ? `${ph}:probe` : ph, `${TGS} drive ${ph}${probe ? ' --resume-only' : ''} --root ${sh(A.repo)} --slug ${A.slug} --facts ${sh(TP.facts)} --map ${sh(TP.map)} ${FL[ph]}`)
  const tok = (e) => (typeof e === 'string' ? e.split(':')[0].trim() : 'unknown')
  // a drive answer is void unless it is the driver's JSON for this slug, stage and mode, or the script's own refusal (exit 2)
  const voidDrive = (r, ph, mode) => !r || typeof r !== 'object' || !('exit' in r) || r.exit !== r.process_exit || (r.phase === 'drive' ? r.exit !== 2 : (r.slug !== A.slug || r.stage !== ph || r.mode !== mode))
  const voidSub = (r, sub, keys) => !r || typeof r !== 'object' || r.phase !== sub || !('exit' in r) || r.exit !== r.process_exit || (r.exit === 0 && keys.some((k) => !(k in r)))
  // one entry per phase: the last answer for it
  const entry = (ph, e) => { const i = phases.findIndex((x) => x.phase === ph); if (i >= 0) phases.splice(i, 1, e); else phases.push(e) }
  const keepT = (ph, r) => entry(ph, { phase: ph, row_id: r.row_id === undefined ? null : r.row_id, status: r.status === undefined ? null : r.status, skipped: r.skipped === true, error: r.error === undefined ? null : r.error })
  const stopT = (ph, error) => { entry(ph, { phase: ph, row_id: null, status: null, skipped: false, error }); return done(ph) }

  // step 1: all four resume probes, in order (they write nothing), then act on the answers in order
  const probes = []
  for (const ph of PH) probes.push(await drive(ph, true))
  const hit = {}
  for (let i = 0; i < PH.length; i++) {
    const ph = PH[i]
    const r = probes[i]
    if (voidDrive(r, ph, 'resume-only')) return stopT(ph, 'no_driver_answer')
    if (r.exit === 2) {
      if (typeof r.error === 'string' && (r.error.startsWith('inputs_missing:') || r.error.startsWith('map_invalid:'))) { hit[ph] = false; continue }
      keepT(ph, r)
      return done(ph)
    }
    const h = r.exit === 0 && r.skipped === true && r.ok === true && !!r.resume && r.resume.skip === true
    const m = r.exit === 0 && r.skipped === false && r.ok === false && !!r.resume && r.resume.skip === false
    if (!h && !m) return stopT(ph, 'no_driver_answer')
    hit[ph] = h
    if (h) keepT(ph, r)
  }
  // step 2: four hits end the run with no child
  if (PH.every((ph) => hit[ph])) return done(null)

  // step 3: plan; its answer names the branch, the head, a free child slug and the claims author the ledger proves
  const pl = await call('plan', `${TGS} plan --root ${sh(A.repo)} --slug ${A.slug} --spec ${sh(A.spec)} --claims ${sh(T.claims_path)}`)
  if (voidSub(pl, 'plan', ['branch', 'head', 'child_slug', 'claims_model'])) return stopT('claim', 'no_driver_answer')
  if (pl.exit !== 0) return stopT('claim', `plan_failed: ${tok(pl.error)}`)
  TR.child_slug = pl.child_slug

  // step 4: one child call; it resumes at tests only when claim hit and the plan names the claims author
  const childArgs = {
    target: T.target, repo: A.repo, slug: pl.child_slug, base: pl.head, claims_path: T.claims_path, spec_path: A.spec,
    scripts_dir: T.scripts_dir, map_path: TP.map, handoff_path: TP.handoff, facts_path: TP.facts, fixtures_dir: TP.fixtures,
    review_model: T.review_model, gate_scripts_dir: S, test_command: T.test_command,
  }
  childArgs.test_hint = `Run the tests with ${T.test_command}; they must collect without error on today's code. Every claim needs a test that fails on today's code. A test cites a claim through the id after its file part (path::test_name) or an @claim <id> docstring tag, never through an id passed to the runner.`
  for (const k of ['id_pattern', 'context_paths', 'constraints', 'author_models']) if (k in T) childArgs[k] = T[k]
  if (hit.claim && pl.claims_model !== null) Object.assign(childArgs, { claims_branch: pl.branch, claims_sha: pl.head, claims_model: pl.claims_model })
  let thrown = null
  try { await workflow('truth-telling-loop', childArgs) } catch (e) { thrown = (e !== null && typeof e === 'object' && typeof e.message === 'string') ? e.message : String(e) }
  TR.child_ran = true
  TR.child_error = thrown === null ? null : thrown.slice(0, 2000)
  // the facts digest the child's throw names (R-TRUTH-12), read before the cut; lower-case hex only, else none
  const tail = thrown === null ? null : / \[facts-sha256: ([0-9a-f]{64})\]$/.exec(thrown)

  // step 5: adopt the review branch by fast-forward; after a throw a missing branch is no error and the facts must match the digest
  const post = thrown === null ? '' : ` --allow-missing --facts ${sh(TP.facts)} --facts-sha ${tail ? tail[1] : 'none'}`
  const protect = [A.spec, ...A.design].map((d) => ` --protect ${sh(d)}`).join('')
  const ad = await call('adopt', `${TGS} adopt --root ${sh(A.repo)} --branch truth/${pl.child_slug}-review --scripts-dir ${sh(T.scripts_dir)} --scripts-dir ${sh(S)}${protect}${post}`)
  if (voidSub(ad, 'adopt', ['adopted'])) return stopT('claim', 'no_driver_answer')
  if (ad.exit !== 0) return stopT('claim', `adopt_failed: ${tok(ad.error)}`)

  // step 6: the four checker rows in order, no --force; the first answer whose exit is not 0 ends the run
  for (const ph of PH) {
    const r = await drive(ph, false)
    if (voidDrive(r, ph, 'checker')) return stopT(ph, 'no_driver_answer')
    keepT(ph, r)
    if (r.exit !== 0) return done(ph)
  }
  // a throw never reads as a clean run: the run fails closed once, and the next run finds four hits
  return done(thrown === null ? null : 'handoff')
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
  return HAS_TRUTH ? await truthPhases() : done(null)
}
const r3 = await relay('dashboard-match', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage dashboard-match --force --input ${A.spec} --pin-input ${A.spec} -- python3 -I ${S}/dashboard_match.py --spec ${A.spec} --max-age ${MAX_AGE}`)
if (isVoid(r3, 'dashboard-match', 'checker')) return stop('dashboard-match', 'no_driver_answer')
keep('dashboard-match', r3)
if (r3.exit !== 0 || !HAS_TRUTH) return done(r3.exit === 0 ? null : 'dashboard-match')
return await truthPhases()
