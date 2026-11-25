export const meta = {
  name: 'pipeline',
  description: 'Product Development Pipeline: the Spec-box gates (spec check, different-model spec inspection, dashboard match), each recorded as one ledger row by the phase driver, gate_phase.py',
  phases: [
    { title: 'Spec', detail: 'the spec checker run through the phase driver (resume skips a passed gate on unchanged bytes)' },
    { title: 'Spec inspection', detail: 'the driver is asked first whether the gate would skip; if not, a different-model reader inspects the spec, writes its own report file and answers the verdict, and the driver records it' },
    { title: 'Dashboard lint', detail: 'only with the build_page arg: the page is stripped of its data block, then the dashboard lint gate runs on the copy and every design doc through the phase driver (resume skips a passed gate on unchanged bytes)' },
    { title: 'Dashboard match', detail: 'the dashboard-match checker run through the phase driver, forced past resume, with the pinned pull record joined to the inputs by the driver' },
    { title: 'Truth', detail: 'only with the truth arg: four resume probes, then at most one truth-telling child run, then the claim, test, review and handoff gates through the truth gate script, each recorded as one ledger row by the phase driver' },
    { title: 'Infra proof', detail: 'only with the infra arg: the infra-proof script is asked first whether the proofs would skip; if not, it proves the mapped runner\'s proofs one by one through the phase driver' },
    { title: 'Codebase', detail: 'only with the codebase arg: a resume probe, an optional fast-forward adopt of the build branch, then the codebase script runs the handoff tests on the gated commit and the phase driver records one row' },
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
//   build_page (default absent; a repo-relative path of the build dashboard page): adds the Dashboard lint phase after spec-inspection and a
//   refresh of the page after each phase that wrote a row and at every return. The page is a view, never a gate. Absent, nothing below changes.
//   infra (default absent; an object: the infra-proof phase runs after the truth phases, or after dashboard-match without truth) with required
//   tier (A, B or C) and optional config_path (repo-relative). codebase (default absent; an object: the codebase phase runs last) with required
//   handoff_path and tier, and optional config_path, code_paths (a non-empty list) and build_branch. With both present the tiers agree and
//   the config paths name one file. With neither, the run is the run without them: same phases, same prompts, same keys, same return.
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

// the build_page arg (R-DASH-18), checked before any agent, phase or log call; names only, collapsed as R-GATE-10 does
const HAS_PAGE = 'build_page' in A
const PAGE = HAS_PAGE ? A.build_page : null
if (HAS_PAGE) {
  const base = collapse(A.repo)
  const q = typeof PAGE === 'string' ? collapse(`${A.repo}/${PAGE}`) : ''
  const named = [A.spec, ...A.design].some((p) => typeof p === 'string' && collapse(p.startsWith('/') ? p : `${A.repo}/${p}`) === q) || q === collapse(REPORT)
  if (typeof PAGE !== 'string' || !PAGE.trim() || PAGE.startsWith('/') || !q.startsWith(`${base}/`) || q === `${base}/.truth` || q.startsWith(`${base}/.truth/`) || named) {
    throw new Error('pipeline: build_page must be a repo-relative path inside the repo, not under .truth, and not the spec, a design doc or the report file')
  }
}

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

// a value the relay's shell reads as one word, byte for byte: bare when it holds only safe characters, else in single quotes
const sh = (s) => (/^[A-Za-z0-9_@%+=:,./-]+$/.test(s) ? s : `'${s.split("'").join(`'"'"'`)}'`)

// the infra and codebase args, checked before any agent; presence reads as `in`, so null and undefined count as present
const HAS_INFRA = 'infra' in A
const HAS_CODE = 'codebase' in A
const IA = HAS_INFRA ? A.infra : null
const CB = HAS_CODE ? A.codebase : null
const isObj = (v) => v !== null && typeof v === 'object' && !Array.isArray(v)
const goodPath = (p) => typeof p === 'string' && p.trim() !== '' && !p.startsWith('/') && !p.split('/').includes('..') && !/[\r\n]/.test(p)
const TIERS = ['A', 'B', 'C']
const DEFAULT_CONFIG = '.truth/pipeline.toml'
const badInfra = (why) => { throw new Error(`pipeline: infra: ${why}`) }
const badCode = (why) => { throw new Error(`pipeline: codebase: ${why}`) }
if (HAS_INFRA) {
  if (!isObj(IA)) badInfra('must be a plain object')
  for (const k of Object.keys(IA)) if (k !== 'tier' && k !== 'config_path') badInfra(`unknown key ${k}`)
  if (!TIERS.includes(IA.tier)) badInfra('tier must be A, B or C')
  if ('config_path' in IA && !goodPath(IA.config_path)) badInfra('config_path must be a repo-relative path without .. or line breaks')
}
if (HAS_CODE) {
  if (!isObj(CB)) badCode('must be a plain object')
  for (const k of Object.keys(CB)) if (!['handoff_path', 'tier', 'config_path', 'code_paths', 'build_branch'].includes(k)) badCode(`unknown key ${k}`)
  if (!goodPath(CB.handoff_path)) badCode('handoff_path must be a repo-relative path without .. or line breaks')
  if (!TIERS.includes(CB.tier)) badCode('tier must be A, B or C')
  if ('config_path' in CB && !goodPath(CB.config_path)) badCode('config_path must be a repo-relative path without .. or line breaks')
  if ('code_paths' in CB && !(Array.isArray(CB.code_paths) && CB.code_paths.length > 0 && CB.code_paths.every(goodPath))) badCode('code_paths must be a non-empty list of repo-relative paths')
  if ('build_branch' in CB && !(typeof CB.build_branch === 'string' && CB.build_branch.trim() !== '' && !/[\r\n]/.test(CB.build_branch) && !CB.build_branch.startsWith('/') && !CB.build_branch.split('/').includes('..'))) badCode('build_branch must be a branch name without .. or line breaks')
  if (HAS_INFRA) {
    if (CB.tier !== IA.tier) badCode(`tier ${CB.tier} differs from the infra tier ${IA.tier}`)
    const ci = 'config_path' in IA ? IA.config_path : DEFAULT_CONFIG
    const cc = 'config_path' in CB ? CB.config_path : DEFAULT_CONFIG
    if (collapse(`${A.repo}/${cc}`) !== collapse(`${A.repo}/${ci}`)) badCode('config_path names another file than the infra config_path')
  }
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
const relay = (title, cmd, note = '', schema = RELAY_SCHEMA) => agent(`${RELAY}${note}\n\n${cmd}`, { label: `gate:${title}`, phase: title, model: 'sonnet', effort: 'low', schema })
const phases = []
const models = { inspector: INSPECTOR, author: AUTHOR }
const TR = { child_slug: null, child_ran: false, child_error: null }
const done = (stopped_at) => (HAS_TRUTH ? { slug: A.slug, spec: A.spec, stopped_at, phases, models, child_slug: TR.child_slug, child_ran: TR.child_ran, child_error: TR.child_error } : { slug: A.slug, spec: A.spec, stopped_at, phases, models })
const stop = (name, error) => { phases.push({ phase: name, row_id: null, status: null, skipped: false, error }); return done(name) }
// the build page (R-DASH-19, R-DASH-20): its own answer schemas, because RELAY_SCHEMA lists no out or changed and stays as it is
const REFRESH_SCHEMA = { type: 'object', properties: { process_exit: { type: 'integer' }, ok: { type: 'boolean' }, out: { type: 'string' }, changed: { type: 'boolean' } }, required: ['process_exit'] }
const STRIP_SCHEMA = { type: 'object', properties: { process_exit: { type: 'integer' }, ok: { type: 'boolean' }, out: { type: 'string' } }, required: ['process_exit'] }
// a refresh never gates: a bad answer, a void one or a throw writes one log line and changes nothing else
const refresh = async (after) => {
  if (!HAS_PAGE) return
  let r = null
  try { r = await relay('build-page', `python3 -I ${S}/dashboard.py --repo ${A.repo} --page ${sh(PAGE)}`, '', REFRESH_SCHEMA) } catch (e) { r = null }
  const good = !!r && typeof r === 'object' && r.process_exit === 0 && r.ok === true && typeof r.out === 'string' && typeof r.changed === 'boolean'
  if (good) return
  const n = !!r && typeof r === 'object' && Number.isInteger(r.process_exit) ? String(r.process_exit) : 'unknown'
  log(`build_page: exit ${n} after ${after}`)
}
// one refresh right after each phase whose recorded answer carries a row id
const refreshAfter = async (name, r) => { if (typeof r.row_id === 'number') await refresh(name) }
const keep = async (name, r) => { phases.push({ phase: name, row_id: r.row_id, status: r.status, skipped: r.skipped, error: r.error === undefined ? null : r.error }); await refreshAfter(name, r) }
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
  const keepT = async (ph, r) => { entry(ph, { phase: ph, row_id: r.row_id === undefined ? null : r.row_id, status: r.status === undefined ? null : r.status, skipped: r.skipped === true, error: r.error === undefined ? null : r.error }); await refreshAfter(ph, r) }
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
      await keepT(ph, r)
      return done(ph)
    }
    const h = r.exit === 0 && r.skipped === true && r.ok === true && !!r.resume && r.resume.skip === true
    const m = r.exit === 0 && r.skipped === false && r.ok === false && !!r.resume && r.resume.skip === false
    if (!h && !m) return stopT(ph, 'no_driver_answer')
    hit[ph] = h
    if (h) await keepT(ph, r)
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
    await keepT(ph, r)
    if (r.exit !== 0) return done(ph)
  }
  // a throw never reads as a clean run: the run fails closed once, and the next run finds four hits
  return done(thrown === null ? null : 'handoff')
}

// ---- the infra-proof and codebase phases: after the truth phases, only with the infra or codebase arg ---------------------------
// Every command goes to one mechanical relay agent; infra_gate.py and codebase_gate.py hold the gate logic and the phase driver
// writes the rows. This code orders the calls, voids an answer that does not match its call, and stops on the first failure.
const shq = (s) => (/^[A-Za-z0-9_@%+=:,./-]+$/.test(s) ? s : `'${s.split("'").join(`'"'"'`)}'`)
const tokOf = (e) => (typeof e === 'string' ? e.split(':')[0].trim() : 'unknown')
const orNull = (v) => (v === undefined ? null : v)
const INFRA_SCHEMA = {
  type: 'object',
  properties: Object.assign({}, RELAY_SCHEMA.properties, {
    slug: { type: ['string', 'null'] }, stage: { type: ['string', 'null'] }, mode: { type: ['string', 'null'] }, error: { type: ['string', 'null'] },
    phase: { type: 'string' }, gate: { type: ['string', 'null'] }, tier: { type: ['string', 'null'] }, runner: { type: ['string', 'null'] },
    kind: { type: ['string', 'null'] }, proofs: { type: ['array', 'null'] },
  }),
  required: ['process_exit'],
}
const CODE_SCHEMA = {
  type: 'object',
  properties: Object.assign({}, RELAY_SCHEMA.properties, {
    resume: { type: ['object', 'null'] }, phase: { type: 'string' }, adopted: { type: 'boolean' },
    verdict_before: { type: ['string', 'null'] }, proof_ok: { type: 'boolean' }, commit_ok: { type: 'boolean' },
    step: { type: ['string', 'null'] }, token: { type: ['string', 'null'] }, detail: { type: ['array', 'null'] },
    commit: { type: ['string', 'null'] }, tree: { type: ['string', 'null'] },
  }),
  required: ['process_exit'],
}
const CFG_INFRA = HAS_INFRA && 'config_path' in IA ? IA.config_path : DEFAULT_CONFIG
const CFG_CODE = HAS_CODE && 'config_path' in CB ? CB.config_path : DEFAULT_CONFIG
const BUILD_BRANCH = HAS_CODE && 'build_branch' in CB ? CB.build_branch : null
const infraCmd = (probe) => `python3 -I ${S}/infra_gate.py drive${probe ? ' --resume-only' : ''} --repo ${shq(A.repo)} --config ${shq(CFG_INFRA)} --gate codebase --tier ${IA.tier}`
const ownedPaths = () => [`docs/inspections/${A.slug}-spec-inspection.md`, ...(HAS_TRUTH ? [TP.facts, TP.handoff, TP.map] : [])]
const codeCmd = (probe) => `python3 -I ${S}/codebase_gate.py drive${probe ? ' --resume-only' : ''} --repo ${shq(A.repo)} --slug ${A.slug} --handoff ${shq(CB.handoff_path)} --config ${shq(CFG_CODE)} --tier ${CB.tier}`
  + (CB.code_paths || []).map((p) => ` --code-path ${shq(p)}`).join('')
  + ownedPaths().map((o) => ` --owned ${shq(o)}`).join('')
const adoptCmd = () => `python3 -I ${S}/truth_gate.py adopt --root ${shq(A.repo)} --branch ${shq(BUILD_BRANCH)}`
  + (HAS_TRUTH ? ` --scripts-dir ${shq(T.scripts_dir)}` : '') + ` --scripts-dir ${shq(S)}`
  + [A.spec, ...A.design].map((d) => ` --protect ${shq(d)}`).join('')
const WHOLE_OBJECT = ' Answer with the whole stdout object: every key as printed, phase and exit included.'
const relayWith = (label, title, schema, cmd) => agent(`${RELAY}${WHOLE_OBJECT}\n\n${cmd}`, { label, phase: title, model: 'sonnet', effort: 'low', schema })

// these two entries go to phases directly, so each refreshes itself after a numeric row id (R-DASH-19); never inside done()
const infraEntry = async (r) => {
  phases.push({ phase: 'infra-proof', row_id: orNull(r.row_id), status: orNull(r.status), skipped: r.skipped === true, error: typeof r.error === 'string' ? r.error : null, proofs: orNull(r.proofs) })
  if (r.kind === 'local') log('infra-proof: runner: local, proofs: none; no row written')
  await refreshAfter('infra-proof', r)
}
const infraVoid = () => { phases.push({ phase: 'infra-proof', row_id: null, status: null, skipped: false, error: 'no_driver_answer', proofs: null }); return done('infra-proof') }
// void unless the answer is the script's JSON for this call; the drive must also name the probe's slug and stage, at every exit
const isInfraVoid = (r, mode, probe) => {
  if (!isObj(r) || !('exit' in r) || r.exit !== r.process_exit) return true
  if (r.phase !== 'drive') return true
  if (r.mode !== mode && !(r.mode === null && r.exit === 2)) return true
  if (r.exit !== 0 && r.exit !== 1 && r.exit !== 2) return true
  if (r.exit !== 2) {
    if (typeof r.slug !== 'string' || typeof r.stage !== 'string' || !r.stage.startsWith('infra:')) return true
    if (!Array.isArray(r.proofs) || r.tier !== IA.tier || r.gate !== 'codebase') return true
  }
  if (probe !== null && (r.slug !== probe.slug || r.stage !== probe.stage)) return true
  return false
}
const infraPhase = async () => {
  phase('Infra proof')
  const probe = await relayWith('infra-proof:probe', 'Infra proof', INFRA_SCHEMA, infraCmd(true))
  if (isInfraVoid(probe, 'resume-only', null)) return infraVoid()
  if (probe.exit !== 0) { await infraEntry(probe); return done('infra-proof') }
  if (probe.skipped === true || (Array.isArray(probe.proofs) && probe.proofs.length === 0)) { await infraEntry(probe); return done(null) }
  const drv = await relayWith('infra-proof:drive', 'Infra proof', INFRA_SCHEMA, infraCmd(false))
  if (isInfraVoid(drv, 'checker', probe)) return infraVoid()
  await infraEntry(drv)
  return done(drv.exit === 0 ? null : 'infra-proof')
}

const codeEntry = async (r) => {
  const e = { phase: 'codebase', row_id: orNull(r.row_id), status: orNull(r.status), skipped: r.skipped === true, error: typeof r.error === 'string' ? r.error : null }
  if (typeof r.row_id === 'number') { e.commit = typeof r.commit === 'string' ? r.commit : null; e.tree = typeof r.tree === 'string' ? r.tree : null }
  phases.push(e)
  await refreshAfter('codebase', r)
}
const codeStop = (error) => { phases.push({ phase: 'codebase', row_id: null, status: null, skipped: false, error }); return done('codebase') }
const gpHit = (r) => r.skipped === true && r.ok === true && isObj(r.resume) && r.resume.skip === true
const gpMiss = (r) => r.skipped === false && r.ok === false && isObj(r.resume) && r.resume.skip === false
const isCodeVoid = (r, mode) => {
  if (!isObj(r) || !('exit' in r) || r.exit !== r.process_exit) return true
  if (r.phase === 'drive' && r.exit !== 2) return true
  if (r.phase !== 'drive' && (r.slug !== A.slug || r.stage !== 'codebase' || r.mode !== mode)) return true
  if (mode === 'resume-only' ? (r.exit !== 0 && r.exit !== 2) : (r.exit !== 0 && r.exit !== 1 && r.exit !== 2)) return true
  if (mode === 'resume-only' && r.exit === 0 && !gpHit(r) && !gpMiss(r)) return true
  return false
}
const isAdoptVoid = (r) => !isObj(r) || r.phase !== 'adopt' || !('exit' in r) || r.exit !== r.process_exit || (r.exit === 0 && r.adopted !== true)
const codePhase = async () => {
  phase('Codebase')
  const probe = await relayWith('codebase:probe', 'Codebase', CODE_SCHEMA, codeCmd(true))
  if (isCodeVoid(probe, 'resume-only')) return codeStop('no_driver_answer')
  if (probe.exit === 2) { await codeEntry(probe); return done('codebase') }
  if (BUILD_BRANCH !== null) {
    // the branch moves HEAD, so the drive runs after it even when the probe hit
    const ad = await relayWith('codebase:adopt', 'Codebase', CODE_SCHEMA, adoptCmd())
    if (isAdoptVoid(ad)) return codeStop('no_driver_answer')
    if (ad.exit !== 0) return codeStop(`adopt_failed: ${tokOf(ad.error)}`)
  } else if (gpHit(probe) && probe.proof_ok === true && probe.commit_ok === true) {
    await codeEntry(probe)
    return done(null)
  }
  const drv = await relayWith('codebase:drive', 'Codebase', CODE_SCHEMA, codeCmd(false))
  if (isCodeVoid(drv, 'checker')) return codeStop('no_driver_answer')
  await codeEntry(drv)
  return done(drv.exit === 0 ? null : 'codebase')
}
// a stopped run stays stopped; else the infra phase, then the codebase phase, each only when its arg is present
const afterTruth = async (res) => {
  if (!HAS_INFRA && !HAS_CODE) return res
  if (res.stopped_at !== null) return res
  if (HAS_INFRA) {
    const si = await infraPhase()
    if (si.stopped_at !== null) return si
  }
  return HAS_CODE ? await codePhase() : done(null)
}

// the run proper; the end refresh follows every return of it (R-DASH-19 b)
const main = async () => {
// 1. spec
phase('Spec')
const r1 = await relay('spec', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec ${inputs} -- python3 -I ${S}/spec_check.py --spec ${A.spec} ${designs}`)
if (isVoid(r1, 'spec', 'checker')) return stop('spec', 'no_driver_answer')
await keep('spec', r1)
if (r1.exit !== 0) return done('spec')

// 2. spec-inspection (I2: a model that did not write the spec reads it); the resume question comes first, because
// an inspection run never consults resume and the inspector's answer costs a model run
phase('Spec inspection')
const q = await relay('spec-inspection:resume', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec-inspection ${inputs} --resume-only`)
if (isVoid(q, 'spec-inspection', 'resume-only')) return stop('spec-inspection', 'no_driver_answer')
if (q.exit === 2) { await keep('spec-inspection', q); return done('spec-inspection') }
const hit = q.skipped === true && q.ok === true && !!q.resume && q.resume.skip === true
const miss = q.skipped === false && q.ok === false && !!q.resume && q.resume.skip === false
if (q.exit !== 0 || (!hit && !miss)) return stop('spec-inspection', 'no_driver_answer')
if (hit && !FORCE_INSPECTION) await keep('spec-inspection', q)
else {
  const v = await agent(INSPECT, { label: 'inspect:spec', phase: 'Spec inspection', model: INSPECTOR, effort: 'max', schema: VERDICT_SCHEMA })
  if (!v || (v.verdict !== 'pass' && v.verdict !== 'fail')) return stop('spec-inspection', 'no_verdict')
  // the verdict line in the file comes from the inspector, the --status flag from its answer: two hands (R-GATE-07 refuses a mismatch)
  const r2 = await relay('spec-inspection', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec-inspection ${inputs} --inspection --model ${INSPECTOR} --independent-of ${AUTHOR} --status ${v.verdict} --report-file ${REPORT} --expect-input-hash ${q.input_hash} --expect-input-stamp ${q.input_stamp}`)
  if (isVoid(r2, 'spec-inspection', 'inspection') || (typeof r2.row_id === 'number' && r2.status !== v.verdict)) return stop('spec-inspection', 'no_driver_answer')
  await keep('spec-inspection', r2)
  if (r2.exit !== 0) return done('spec-inspection')
}

// 2b. dashboard-lint (R-DASH-20): only with build_page; the strip of the page first, then the gate on the copy and the design docs
if (HAS_PAGE) {
  phase('Dashboard lint')
  const st = await relay('dashboard-lint:strip', `python3 -I ${S}/dashboard.py --repo ${A.repo} --page ${sh(PAGE)} --emit-stripped`, '', STRIP_SCHEMA)
  if (!st || typeof st !== 'object' || st.process_exit !== 0 || st.ok !== true || st.out !== '.truth/dashboard-lint/page-stripped.html') return stop('dashboard-lint', 'strip_failed')
  // the relay shell expands the design inputs itself, in the folder of the repo, in file-name order
  const designInputs = '$(for f in docs/design/*.md; do [ -f "$f" ] && printf \'%s \' "--input $f"; done)'
  const rl = await relay('dashboard-lint', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage dashboard-lint --input .truth/dashboard-lint/page-stripped.html ${designInputs} -- python3 -I ${S}/dashboard.py --repo ${A.repo} --page ${sh(PAGE)} --lint`)
  if (isVoid(rl, 'dashboard-lint', 'checker')) return stop('dashboard-lint', 'no_driver_answer')
  await keep('dashboard-lint', rl)
  if (rl.exit !== 0) return done('dashboard-lint')
}

// 3. dashboard-match: forced past resume (the checker reads the clock); the driver adds the pinned pull record
phase('Dashboard match')
if (!DASHBOARD) {
  phases.push({ phase: 'dashboard-match', row_id: null, status: 'not_run', skipped: false, error: null })
  log('dashboard-match: not run (dashboard false); no row written')
  return await afterTruth(HAS_TRUTH ? await truthPhases() : done(null))
}
const r3 = await relay('dashboard-match', `python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage dashboard-match --force --input ${A.spec} --pin-input ${A.spec} -- python3 -I ${S}/dashboard_match.py --spec ${A.spec} --max-age ${MAX_AGE}`)
if (isVoid(r3, 'dashboard-match', 'checker')) return stop('dashboard-match', 'no_driver_answer')
await keep('dashboard-match', r3)
if (r3.exit !== 0) return done('dashboard-match')
return await afterTruth(HAS_TRUTH ? await truthPhases() : done(null))
}
const result = await main()
await refresh('run end')
return result
