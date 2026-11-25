export const meta = {
  name: 'truth-telling-loop',
  description: 'Truth-Telling loop: Fable-max claims -> NEW Fable-max tests -> different-model review + fix (Opus fallback)',
  whenToUse: 'Invariant claims + tests that only pass when the claims hold, per TRUTH-TELLING-DESIGN.md',
  phases: [
    { title: 'Claims', detail: 'Fable max (Opus fallback) writes the invariant claims doc' },
    { title: 'Tests', detail: 'a NEW Fable max agent (Opus fallback) writes tests from the claims' },
    { title: 'Review', detail: 'a different-model agent reviews claims + tests and fixes problems' },
    { title: 'Handoff', detail: 'claims_check.py map (orphans block) + docs/specs/<slug>-handoff.json (hashes computed by script, not by an agent)' },
  ],
}

// ---- inputs ------------------------------------------------------------------------------------
const A = args || {}
// R-TRUTH-12 change 5: with gate_scripts_dir, every throw names the facts file the last write committed
const GATE = A.gate_scripts_dir || null
let factsSha = null
const Fail = (m) => new Error(m + (GATE ? ` [facts-sha256: ${factsSha || 'none'}]` : ''))
const need = ['target', 'repo', 'base', 'claims_path', 'slug']
const missing = need.filter((k) => !A[k])
if (missing.length) throw Fail(`truth-telling-loop: missing args ${missing.join(', ')}`)
if (GATE && !A.facts_path) throw Fail('truth-telling-loop: gate_scripts_dir needs facts_path (R-TRUTH-12 change 1)')
// doctrine ships with the skill at references/TRUTH-TELLING-DESIGN.md; no home-directory default
const DOCTRINE = A.doctrine || (A.scripts_dir ? `${A.scripts_dir}/../references/TRUTH-TELLING-DESIGN.md` : null)
if (!DOCTRINE) throw Fail('truth-telling-loop: pass doctrine (a path) or scripts_dir (this skill\'s scripts/ folder)')
// ---- loop-glue args: all four optional, all checked here, before any agent call. A bad value throws and names the
// arg; nothing bad gets dropped, coerced or guessed (a silently ignored kill_sha would replay every cached verdict).
// Absent = the key missing or its value undefined; null and '' count as present and must pass.
// Lane mode is read here by the same rule UNITS uses below; the lane list itself stays checked where it was.
const LANE_UNITS = Array.isArray(A.test_units) && A.test_units.length ? A.test_units : null
const URF_ARG = A.units_regression_files, RESUME_ARG = A.review_resume, KILL_SHA_ARG = A.kill_sha, KILL_NOTE_ARG = A.kill_note
const BAD = (m) => Fail(`truth-telling-loop: ${m}`)
const TEST_PATH = /(^|\/)test_[^/]*\.py$|\.(test|spec)\.(ts|js)$/
const urfWhy = (e) => {
  if (typeof e !== 'string' || !e) return 'must be a non-empty string'
  if (/[\s()]/.test(e)) return 'must hold no whitespace and no parenthesis'
  if (e.startsWith('/') || e.startsWith('~')) return 'must be repo-relative'
  if (e.split('/').some((w) => w === '' || w === '.' || w === '..')) return 'must be a plain relative path (no ./, //, trailing /, . or .. part)'
  if (!TEST_PATH.test(e)) return 'must name a test file'
  if (LANE_UNITS && LANE_UNITS.some((u) => u && u.new_test_file === e)) return 'must not be the new_test_file of a test_units entry'
  if (LANE_UNITS && !(Array.isArray(A.units_test_files) && A.units_test_files.includes(e))) return 'must be one of units_test_files in lane mode'
  return ''
}
if (URF_ARG !== undefined) {
  if (!Array.isArray(URF_ARG)) throw BAD(`units_regression_files must be an array of test file paths (got ${JSON.stringify(URF_ARG)})`)
  for (const e of URF_ARG) { const why = urfWhy(e); if (why) throw BAD(`units_regression_files entry ${JSON.stringify(e)} ${why}`) }
}
if (RESUME_ARG !== undefined) {
  if (typeof RESUME_ARG !== 'boolean') throw BAD(`review_resume must be true or false (got ${JSON.stringify(RESUME_ARG)})`)
  if (RESUME_ARG && !LANE_UNITS) throw BAD('review_resume true needs lane mode (test_units, a non-empty array)')
  if (RESUME_ARG && KILL_SHA_ARG !== undefined) throw BAD('review_resume true and kill_sha cannot go together: a kill re-run starts the review again')
}
if (KILL_SHA_ARG !== undefined && !(typeof KILL_SHA_ARG === 'string' && /^[0-9a-f]{7,40}$/.test(KILL_SHA_ARG))) throw BAD(`kill_sha must be 7 to 40 lower-case hex characters (got ${JSON.stringify(KILL_SHA_ARG)})`)
if (KILL_NOTE_ARG !== undefined) {
  if (KILL_SHA_ARG === undefined) throw BAD('kill_note rides on kill_sha: pass kill_sha too')
  if (typeof KILL_NOTE_ARG !== 'string' || !KILL_NOTE_ARG || /[\r\n]/.test(KILL_NOTE_ARG)) throw BAD('kill_note must be a non-empty string on one line (no line break)')
}
// ---- judge-round args: round mode = judge_round present. All four args are checked here, before any agent call, and a
// bad value names its arg. Absent = the key missing or its value undefined; null and '' count as present and must pass.
const JR_ARG = A.judge_round, JC_ARG = A.judge_cap, JBS_ARG = A.judge_base_sha, JD_ARG = A.judge_runs_dir
const ROUND_MODE = JR_ARG !== undefined
const JCAP = JC_ARG === undefined ? 3 : JC_ARG
if (ROUND_MODE) {
  if (!(Number.isInteger(JR_ARG) && JR_ARG >= 1)) throw BAD(`judge_round must be a whole number of 1 or more (got ${JSON.stringify(JR_ARG)})`)
  if (JC_ARG !== undefined && !(Number.isInteger(JC_ARG) && JC_ARG >= 2)) throw BAD(`judge_cap must be a whole number of 2 or more (got ${JSON.stringify(JC_ARG)})`)
  if (JR_ARG > JCAP) throw BAD(`judge_round ${JR_ARG} is above judge_cap ${JCAP} (judge_cap is 3 when absent)`)
  if (JR_ARG >= 2 && JBS_ARG === undefined) throw BAD(`judge_base_sha is required from judge_round 2 (judge_round ${JR_ARG} was given without it)`)
  if (JR_ARG === 1 && JBS_ARG !== undefined) throw BAD('judge_base_sha must be absent in judge_round 1: round 1 plants fresh and reads no diff')
  if (JBS_ARG !== undefined && !(typeof JBS_ARG === 'string' && /^[0-9a-f]{7,40}$/.test(JBS_ARG))) throw BAD(`judge_base_sha must be 7 to 40 lower-case hex characters (got ${JSON.stringify(JBS_ARG)})`)
  if (JR_ARG >= 2 && KILL_SHA_ARG === undefined) throw BAD(`judge_round ${JR_ARG} needs kill_sha: the frozen diff ends at it`)
  if (JD_ARG === undefined) throw BAD('judge_runs_dir is required with judge_round')
  const rp = String(A.repo).replace(/\/+$/, '')
  if (typeof JD_ARG !== 'string' || !JD_ARG.startsWith('/') || /\s/.test(JD_ARG) || JD_ARG.slice(1).split('/').some((w) => w === '' || w === '.' || w === '..')) throw BAD(`judge_runs_dir must be an absolute path with no white space and no empty, . or .. part (got ${JSON.stringify(JD_ARG)})`)
  if (JD_ARG === rp || JD_ARG.startsWith(rp + '/') || rp.startsWith(JD_ARG + '/')) throw BAD(`judge_runs_dir must sit outside the repo, neither the repo, inside it nor above it (got ${JSON.stringify(JD_ARG)})`)
} else {
  if (JC_ARG !== undefined) throw BAD('judge_cap needs judge_round')
  if (JBS_ARG !== undefined) throw BAD('judge_base_sha needs judge_round')
  if (JD_ARG !== undefined) throw BAD('judge_runs_dir needs judge_round')
}
const URF = new Set(URF_ARG || [])
const dropURF = (xs) => (URF.size ? xs.filter((x) => !URF.has(x)) : xs) // rel() already ran; no dedupe, no sort, no normalising
// K ends the four kill prompts (final check, spec check, re-check, judge) so those answers never replay from the cache
const KILL = KILL_SHA_ARG === undefined ? '' : `\nKILL ${KILL_SHA_ARG}${KILL_NOTE_ARG === undefined ? '' : ` ${KILL_NOTE_ARG}`}`
const CTX = (A.context_paths || []).map((p) => `  - ${p}`).join('\n') || '  - (find the relevant code yourself)'
const CONSTRAINTS = A.constraints || '(read the repo CLAUDE.md files; they bind)'
const TEST_HINT = A.test_hint || "(use the repo's existing test runner and conventions)"
const WT = (step) => `${A.repo}/.claude/worktrees/truth-${A.slug}-${step}`
const BR = (step) => `truth/${A.slug}-${step}`

const SAFETY = `Hard rules: work ONLY in your own git worktree; never touch the main checkout, running services,
launchd jobs, or prod config; no DB writes (SELECT is fine); no merges; no pushes; commit with no
attribution lines. If the network/API blips, retry instead of stopping.
Context rule: never Read a file over 40 KB in one call (claims docs and big test files run 80-210 KB; one whole
read fills your context and forces a restart that loses your place). Find your part with grep -n, then Read it
with offset/limit. Commit finished pieces early so a restart never loses them.`

// ---- structured returns -------------------------------------------------------------------------
const CLAIMS_SCHEMA = {
  type: 'object',
  properties: {
    sha: { type: 'string' }, branch: { type: 'string' }, claims_path: { type: 'string' },
    claim_count: { type: 'number' }, claim_ids: { type: 'array', items: { type: 'string' } },
    top_claims: { type: 'array', items: { type: 'string' } },
    open_questions: { type: 'array', items: { type: 'object', properties: { question: { type: 'string' }, default: { type: 'string' } }, required: ['question', 'default'] } },
  },
  required: ['sha', 'branch', 'claims_path', 'claim_count', 'claim_ids', 'open_questions'],
}
const TESTS_SCHEMA = {
  type: 'object',
  properties: {
    sha: { type: 'string' }, branch: { type: 'string' },
    // Fix 2026-11-10: one path per item, no spaces/parens — a Tests agent once returned prose here
    // ("…C-DASH-01.json .. C-DASH-12.json (12 fixtures, 139 cases)") and the claims-check command built
    // from it died with a usage error.
    test_files: { type: 'array', items: { type: 'string', pattern: '^[^\\s()]+$' }, description: 'repo-relative test file paths only, one per item; no prose, no fixture lists' },
    claims_covered: { type: 'array', items: { type: 'string' } },
    uncovered_claims: { type: 'array', items: { type: 'string' } },
    red_today: { type: 'array', items: { type: 'string' } },
    green_today: { type: 'array', items: { type: 'string' } },
    can_say_no_proof: { type: 'string' },
    run_command: { type: 'string' },
  },
  required: ['sha', 'branch', 'test_files', 'claims_covered', 'uncovered_claims', 'red_today', 'green_today', 'can_say_no_proof', 'run_command'],
}
const REVIEW_SCHEMA = {
  type: 'object',
  properties: {
    sha: { type: 'string' }, branch: { type: 'string' },
    problems: { type: 'array', items: { type: 'object', properties: { area: { type: 'string' }, problem: { type: 'string' }, fix: { type: 'string' }, fixed: { type: 'boolean' } }, required: ['area', 'problem', 'fix', 'fixed'] } },
    final_test_files: { type: 'array', items: { type: 'string' } },
    final_red_today: { type: 'array', items: { type: 'string' } },
    final_green_today: { type: 'array', items: { type: 'string' } },
    verdict: { type: 'string' },
  },
  required: ['sha', 'branch', 'problems', 'verdict', 'final_test_files', 'final_red_today', 'final_green_today'],
}

// ---- Fable first, Opus when Fable can't answer ------------------------------------------------
// `author_models` (default ['fable', 'opus']) lets a run skip a model whose limit is known to be hit
// (fix 2026-11-11: every author first spent its turn on Fable's limit message before falling back).
const AUTHOR_MODELS = Array.isArray(A.author_models) && A.author_models.length ? A.author_models : ['fable', 'opus']
async function authored(prompt, opts) {
  for (const model of AUTHOR_MODELS) {
    const r = await agent(prompt, { ...opts, model, effort: 'max' })
    if (r) return { r, model }
    log(`${opts.label}: ${model} unavailable (quota/credits/error)`)
  }
  throw Fail(`${opts.label}: every author model failed (${AUTHOR_MODELS.join(', ')}) — stop and tell Mike`)
}

// ---- 1. Claims ----------------------------------------------------------------------------------
phase('Claims')
const claimsPrompt = `Use your maximum reasoning depth. Think exhaustively before you write.

TASK: write the INVARIANT CLAIMS (a spec, not code) for: ${A.target}
A different agent will write tests from your doc alone, so make every claim precise enough that a test can FAIL when reality is bad.

READ FIRST: the doctrine ${DOCTRINE} — ★ The Loop, §2 (evidence classes, tautology lens), §3 rules R1–R18, §4 loophole register, §7. Apply it.
Context to read (read-only):
${CTX}
Repo: ${A.repo} (base branch ${A.base}). Binding constraints: ${CONSTRAINTS}

WRITE ${A.claims_path}. Header: one line per source document the claims were written against, exactly
\`> source: <path relative to the claims file> sha256:<hex>\` (a frozen spec, page snapshot or design doc; never a live URL) — claims_check.py verifies the pin on every run, so the words can't drift under the claims.
For EACH claim (id C-<AREA>-NN${A.id_pattern ? ` that matches the regex ${A.id_pattern} exactly: claims_check counts only ids of that shape` : ''}, defined ONCE, as a markdown header \`#### C-<AREA>-NN · <title>\`):
- predicate in precise English (formal sketch if it helps) · scope rule · minimum evidence class
- observable violation · the check that detects it
- B_f: concrete known-bad fixture data that MUST turn the check red · B_o (live known-bad) where possible
- tautology notes: how the check could pass vacuously (empty sets, guarded asserts, retries, self-reported success) and how you closed it
Then: a loophole section (how an implementation could fake green → which claim stops it) · out of scope · ≤5 open questions for Mike, each with a recommended default (doctrine step 2: "Mike confirms").
Cover backward compatibility, validation of bad input (rejected or quarantined, never silently dropped or stored), idempotency, merge-safety of existing data, audit trail, tenant/user isolation, and metric honesty (empty set ⇒ UNKNOWN, never 0% or 100%) wherever they apply.

Work in a worktree: git -C ${A.repo} worktree add -b ${BR('claims')} ${WT('claims')} ${A.base}
Spec only — no code, no tests. One commit.
${SAFETY}
Return the structured result.`
// Resume mode: claims already written (e.g. by an earlier run) — skip straight to tests.
const claims = A.claims_branch && A.claims_sha
  ? { r: { sha: A.claims_sha, branch: A.claims_branch, claims_path: A.claims_path, claim_count: A.claim_count || 0, claim_ids: A.claim_ids || [], open_questions: [] }, model: A.claims_model || 'fable' }
  : await authored(claimsPrompt, { label: 'claims', phase: 'Claims', schema: CLAIMS_SCHEMA })
log(`claims: ${claims.r.claim_count} claims on ${claims.r.branch} @ ${claims.r.sha} (model ${claims.model})`)

// ---- 2. Tests (a NEW agent; derives from the claims doc, not from the claims author) -----------
phase('Tests')
const testsPrompt = `Use your maximum reasoning depth.

TASK: write TESTS for the claims in ${claims.r.claims_path} (branch ${claims.r.branch} @ ${claims.r.sha}). You did NOT write those claims — derive the tests from the doc, not from guesses about the intended code.
Doctrine: ${DOCTRINE} (R5 check-before-code / different author, R6 known-bad fixtures, R17 oracle independence, R18 mutation sweep, §2 tautology lens).
Target: ${A.target}. Repo: ${A.repo}. Test runner / location: ${TEST_HINT}. Binding constraints: ${CONSTRAINTS}

REQUIREMENTS:
1. Every claim id gets ≥1 test, and every test file cites its claim ids literally (the id string in the test name, a docstring tag \`@claim C-<AREA>-NN\`, or the id passed to the runner). Store each B_f under \`fixtures/known-bad/<claim-id>.<ext>\`. A tool (claims_check.py) computes the claim↔test map from these files — an id you forget to cite reads as an orphan, not as covered. List any claim you can't test and why — don't silently skip one.
2. Each test asserts the claim's predicate against the real code path (the same functions/routes production uses), using fakes only at the system boundary (DB/network) and never faking the unit under test.
3. "Can say NO" proof per test: its B_f fixture makes it FAIL, and a mutant of the code (e.g. drop the write, return early, swallow the error) makes it FAIL. Show the red output.
4. Run the suite: report which tests are RED today (expected wherever the feature isn't built) and which are GREEN — and for each green one explain why that claim already holds (vacuous greens are a defect: empty-set ∀, guarded asserts, retries-until-true).
5. No implementation code. Don't weaken or reinterpret a claim to make a test pass — if a claim seems wrong, note it for the reviewer.

Work in a worktree off the claims branch: git -C ${A.repo} worktree add -b ${BR('tests')} ${WT('tests')} ${claims.r.branch}
${SAFETY}
Return the structured result, including the exact command to run the tests.`
// ---- 2'. Lanes (fix 2026-11-11) -----------------------------------------------------------------
// One Tests agent over a 210 KB claims doc and a 128 KB test file restarted (context full) 142 times in 8.6 h
// and committed nothing; the test runs were 5 minutes of it. `test_units` splits the claims into lanes with
// disjoint claim ids: one author per lane, all at once, each in its own worktree, reading only its sections
// and writing only its own files; a mechanical merge joins the lanes. Review splits the same way.
// Each unit: { key, claim_ids: [...], brief, new_test_file (repo-relative), edit_files?: [...] }.
// Also needed: `units_test_files` (every existing repo-relative test file the round covers);
// optional `units_runner` (default 'python3 -m pytest -q', run from the repo root).
const UNITS = Array.isArray(A.test_units) && A.test_units.length ? A.test_units : null
const uniq = (xs) => [...new Set(xs)]
if (UNITS) {
  const keys = new Set(), ids = new Set(), files = new Set()
  for (const u of UNITS) {
    if (!/^[a-z0-9][a-z0-9-]*$/.test(u.key || '') || keys.has(u.key)) throw Fail(`test_units: bad or duplicate key ${JSON.stringify(u.key)}`)
    if (!/(^|\/)test_[^/\s]*\.py$|\.(test|spec)\.(ts|js)$/.test(u.new_test_file || '') || files.has(u.new_test_file)) throw Fail(`test_units ${u.key}: new_test_file must be a unique test file path`)
    if (!Array.isArray(u.claim_ids) || !u.claim_ids.length) throw Fail(`test_units ${u.key}: claim_ids empty`)
    for (const i of u.claim_ids) { if (ids.has(i)) throw Fail(`test_units: claim ${i} sits in two lanes`); ids.add(i) }
    keys.add(u.key); files.add(u.new_test_file)
  }
  if (!Array.isArray(A.units_test_files)) throw Fail('test_units needs units_test_files (the existing test files the round covers)')
}
const UNIT_FILES = UNITS ? uniq([...A.units_test_files, ...UNITS.map((u) => u.new_test_file)]) : []
const UNIT_RUN = UNITS ? `${A.units_runner || 'python3 -m pytest -q'} ${UNIT_FILES.join(' ')}` : ''
const laneWrites = (u) => `WRITE ONLY (other lanes run at the same time on the other claims; a script merges every lane afterwards, so stay in yours):
- ${u.new_test_file} (create it; import shared helpers from the existing test module beside it instead of copying them).
- In ${(u.edit_files || []).join(', ') || '(no existing test file)'}: only tests that cite only your ids, and only where a requirement your claims name supersedes them or the brief says so; name each changed or removed test in the commit message.
- Fixture files whose name starts with one of your ids (new cases go in ${A.fixtures_dir || 'fixtures/known-bad'}/<claim-id>.${u.key}.<ext>).
Nothing else: no other claim's section, no shared section, no code under test, no other lane's file.`
const MERGE_SCHEMA = {
  type: 'object',
  properties: { sha: { type: 'string' }, merged: { type: 'array', items: { type: 'string' } }, conflicts: { type: 'array', items: { type: 'string' } }, red_today: { type: 'array', items: { type: 'string' } }, passed: { type: 'number' } },
  required: ['sha', 'merged', 'conflicts', 'red_today', 'passed'],
}
const mergePrompt = (base, step, branches) => `Mechanical task, no judgment. Run:
git -C ${A.repo} worktree add -b ${BR(step)} ${WT(step)} ${base}
Then in ${WT(step)}, for each branch in this order: ${branches.join(' ')}
  git merge --no-ff --no-edit <branch>
Each lane wrote its own files, so merges should be clean. The claims map (${A.map_path || 'the *-claims-map.json file'}) is GENERATED: lanes that ran claims_check with --map-out each rewrote it, so when the only conflicting file is that map, run git checkout --ours -- <map>, git add <map>, git commit --no-edit (claims_check rewrites it after the merge; fix 2026-11-12, gate-phase-r4b). On any other conflict: when every conflict hunk only ADDS lines on both sides (no side deletes or changes a line), keep both sides (ours first), git add, git commit --no-edit; otherwise git merge --abort, record "<branch>: <files>" in conflicts, and go on with the next branch.
Then from ${WT(step)} run: ${UNIT_RUN} --tb=no -rfE -p no:cacheprovider
red_today = every id after "FAILED " or "ERROR " (up to " - "), exactly as printed; passed = the passed count; sha = HEAD.
Merges happen ONLY in ${WT(step)}. Never edit a file; never touch another worktree, the main checkout, or a remote; no pushes; no attribution lines.`
async function laneTests() {
  const lanes = await parallel(UNITS.map((u) => () => authored(`Use your maximum reasoning depth.

TASK: write TESTS for ONLY these claims: ${u.claim_ids.join(', ')} in ${A.claims_path} (branch ${claims.r.branch} @ ${claims.r.sha}). You did NOT write those claims; derive the tests from the doc, not from guesses about the code.
Your lane (${u.key}): ${u.brief}
Doctrine: ${DOCTRINE} (R5, R6 known-bad fixtures, R17 oracle independence, R18 mutation sweep, §2 tautology lens).
Target: ${A.target}. Test runner: ${TEST_HINT}. Binding constraints: ${CONSTRAINTS}
READ ONLY WHAT YOUR LANE NEEDS: the claims doc header and shared definitions (grep -n '^## '), your claims' sections (grep -n '^#### '), the code under test, and in the existing tests only what your claims need (grep -n for your ids and helper names).
${laneWrites(u)}
REQUIREMENTS: every test cites its claim id literally; each asserts the claim's predicate on the real code path (fakes only at the system boundary); each can say NO (its B_f and a code mutant turn it red: show the red output); report red today and green today, explaining each green; no implementation code; never weaken a claim.
While you work, run only your lane's tests; run the binding gate commands once before you commit.
Worktree: git -C ${A.repo} worktree add -b ${BR('tests-' + u.key)} ${WT('tests-' + u.key)} ${claims.r.branch}
${SAFETY}
Return the structured result; test_files = only files you wrote or edited; run_command = the command that runs your lane's tests.`, { label: `tests:${u.key}`, phase: 'Tests', schema: TESTS_SCHEMA })))
  const lost = UNITS.filter((u, i) => !lanes[i]).map((u) => u.key)
  if (lost.length) throw Fail(`tests lanes failed: ${lost.join(', ')} — resume after fixing`)
  const m = await agent(mergePrompt(claims.r.branch, 'tests', UNITS.map((u) => BR('tests-' + u.key))), { label: 'tests-merge', phase: 'Tests', model: 'sonnet', effort: 'low', schema: MERGE_SCHEMA })
  if (!m) throw Fail('tests-merge: agent failed')
  // Fix 2026-11-13: a merge agent may put a 'NOTE: …' line in conflicts (gate-phase-r5: "none of the four merges conflicted"); notes never block.
  const testsConflicts = (m.conflicts || []).filter((c) => !/^\s*(NOTE:\s*)?(none of the \w+ merges conflicted|no conflicts?|0 conflicts)\b/i.test(c))
  if (testsConflicts.length) throw Fail(`tests-merge conflicts: ${testsConflicts.join('; ')} — fix by hand, then resume`)
  return {
    model: lanes.some((l) => l.model === 'opus') ? 'opus' : 'fable',
    r: {
      sha: m.sha, branch: BR('tests'), test_files: UNIT_FILES,
      claims_covered: uniq(lanes.flatMap((l) => l.r.claims_covered)), uncovered_claims: uniq(lanes.flatMap((l) => l.r.uncovered_claims)),
      red_today: m.red_today, green_today: [], can_say_no_proof: lanes.map((l, i) => `[${UNITS[i].key}] ${l.r.can_say_no_proof}`).join('\n'),
      run_command: UNIT_RUN,
    },
  }
}
const tests = UNITS ? await laneTests() : await authored(testsPrompt, { label: 'tests', phase: 'Tests', schema: TESTS_SCHEMA })
log(`tests: ${tests.r.test_files.length} files · red today ${tests.r.red_today.length} · green today ${tests.r.green_today.length} (model ${tests.model})`)

// ---- 2b. claims_check: the claim↔test map, computed by a tool, never taken from the author -------
const scriptDirEarly = A.scripts_dir || '~/.claude/skills/truth-telling/scripts'
const FIXTURES = A.fixtures_dir || 'fixtures/known-bad'
const MAP = A.map_path || `docs/specs/${A.slug}-claims-map.json` // repo-relative; a plugin inside a bigger repo passes its own
const CHECK_SCHEMA = { type: 'object', properties: { ok: { type: 'boolean' }, exit: { type: 'number' }, report: { type: 'string' } }, required: ['ok', 'exit', 'report'] }
// Paths the authors return may be absolute (any worktree prefix) and may list non-test files; both checks
// use the same repo-relative, test-file-only list (fix 2026-11-10: check1 used the raw list before).
const rel = (f) => { let s = String(f); for (const p of [WT('review'), WT('tests'), WT('claims'), A.repo]) { if (s.startsWith(p + '/')) s = s.slice(p.length + 1) } return s }
const isTestFile = (f) => TEST_PATH.test(f)
const shq = (s) => "'" + String(s).replace(/'/g, "'\\''") + "'" // one POSIX shell word, whatever the text holds
// Fix 2026-11-10 (run wf_5a413cc2-13b): the Claims agent returned its claims_path ABSOLUTE (claims-worktree prefix),
// both claims-check commands glued `${wt}/` in front of it (a doubled path, exit 2) and the round died at the handoff.
// The claims path is the orchestrator's arg; the agent's copy only confirms it.
const CLAIMS_REL = rel(claims.r.claims_path || A.claims_path)
const idPattern = A.id_pattern ? ` --id-pattern '${A.id_pattern}'` : ''
const testFiles1 = dropURF((tests.r.test_files || []).map(rel).filter(isTestFile))
if (!testFiles1.length) throw Fail(`claims-check: the Tests agent returned no test file path (got ${JSON.stringify(tests.r.test_files)}) — nothing to check, no review`)
const claimsCheckPrompt = (wt, branch) => `Mechanical task, no judgment. In the worktree ${wt} (branch ${branch}), run EXACTLY:
python3 ${scriptDirEarly}/claims_check.py --root ${wt} --claims ${wt}/${CLAIMS_REL} ${testFiles1.map((f) => `--tests ${wt}/${f}`).join(' ')} --fixtures ${wt}/${FIXTURES}${idPattern} --map-out ${wt}/${MAP}
Return ok (true only when the exit code is 0), exit, and the printed JSON verbatim in report. Do not edit any file.
${SAFETY}`
const check1 = await agent(claimsCheckPrompt(WT('tests'), tests.r.branch), { label: 'claims-check', phase: 'Tests', model: 'sonnet', effort: 'low', schema: CHECK_SCHEMA })
if (!check1) throw Fail('claims-check: agent failed to run claims_check.py after the tests phase')
log(`claims-check after tests: ${check1.ok ? 'ok' : 'FINDINGS'} — ${check1.report.slice(0, 400)}`)
// Exit 1 = findings: real input for the reviewer, who must fix them. Exit 2 (or anything else) = the tool
// never ran (usage error, missing file): the review would start blind, so stop here (fix 2026-11-10: a run
// once went on to Review after "unrecognized arguments").
if (!check1.ok && check1.exit !== 1) throw Fail(`claims-check did not run (exit ${check1.exit}) — fix the command, no review. Report: ${check1.report.slice(0, 1200)}`)
// Fix 2026-11-12 (claims-check-pins): the claims author named its ids C-PIN-nn while id_pattern said C-CCK-nn, so
// claims_check counted 0 claims and the round only died after review, hours later. Zero claims = stop here.
const check1Claims = (() => { try { return JSON.parse(check1.report).counts.claims } catch (e) { return null } })()
if (check1Claims === 0) throw Fail(`claims-check counted 0 claims${A.id_pattern ? ` matching id_pattern ${A.id_pattern}` : ''} — the claims ids and the pattern disagree; fix the args or the ids, no review`)

// ---- 3. Review + fix on a DIFFERENT model -----------------------------------------------------
phase('Review')
// Prefer a model neither author used. Both Fable -> Opus; both Opus -> Fable; mixed -> Opus (flagged below).
// `review_model` overrides the pick (e.g. 'sonnet' when Fable's limit is hit and Opus wrote the tests).
const reviewerModel = A.review_model || (claims.model === 'opus' && tests.model === 'opus' ? 'fable' : 'opus')
const reviewPrompt = `Use your maximum reasoning depth.

TASK: independently REVIEW the claims and tests for: ${A.target}, then FIX the problems you find (in the claims doc and/or the tests — never by writing the feature itself).
Claims: ${claims.r.claims_path} @ ${claims.r.sha} (author model: ${claims.model}). Tests: ${tests.r.test_files.join(', ')} on ${tests.r.branch} @ ${tests.r.sha} (author model: ${tests.model}). Run: ${tests.r.run_command}
Doctrine: ${DOCTRINE} — use §2 (tautology lens), §3 (R1–R18), §4 (loophole register), §6 compliance ideas.

TOOL REPORT (claims_check.py, computed from the files — not the test author's word). Fix every finding, then re-run the same command until it prints "ok": true:
${check1.report}

CHECK, at minimum:
- Each claim: has predicate + scope + evidence class + observable violation + B_f; is falsifiable; isn't a restatement of the implementation; closes its tautology holes.
- Coverage: the tool report above is the floor — every orphan claim, orphan test, unknown id, missing known-bad, duplicate id and source drift gets fixed, never justified away. Then judge what the tool can't: a cited id whose test doesn't actually assert that claim.
- Each test can say NO: run its B_f and at least one code mutant yourself — a test that stays green under the mutant is a defect.
- Vacuity: empty-set ∀, assertions behind guards, retry loops, mocks of the unit under test, self-reported success, snapshot tests that bless current output.
- Red/green today matches reality (expected red where the feature is missing; each green explained).
- Gaps: loopholes the claims miss (how could an implementation fake green and still pass every test?).
FIX each problem on a branch off the tests branch, re-run, and show the before/after.
Worktree: git -C ${A.repo} worktree add -b ${BR('review')} ${WT('review')} ${tests.r.branch}
${SAFETY}
Return the structured result: every problem (area, problem, fix, fixed?), final_test_files (repo-relative, after your fixes), final red/green test-id lists (ids exactly as the runner prints them), and a one-line verdict.`
async function reviewOnce(prompt, label) {
  let r = await agent(prompt, { label, phase: 'Review', model: reviewerModel, effort: 'max', schema: REVIEW_SCHEMA })
  if (r) return { r, model: reviewerModel }
  const alt = reviewerModel === 'fable' ? 'opus' : 'fable'
  log(`${label}: ${reviewerModel} unavailable — falling back to ${alt}${alt === claims.model || alt === tests.model ? ' (same model as an author: weaker independence, flagged)' : ''}`)
  r = await agent(prompt, { label, phase: 'Review', model: alt, effort: 'max', schema: REVIEW_SCHEMA })
  if (r) return { r, model: alt }
  throw Fail(`${label}: no model answered — stop and tell Mike`)
}
let review, reviewModelUsed
if (UNITS) {
  const lanes = await parallel(UNITS.map((u) => () => reviewOnce(`Use your maximum reasoning depth.

TASK: independently REVIEW the claims ${u.claim_ids.join(', ')} and their tests for: ${A.target}, then FIX the problems you find (in your claims' sections and your lane's tests, never by writing the feature).
Lane ${u.key}: ${u.brief}
Claims: ${A.claims_path} @ ${claims.r.sha} (author model ${claims.model}). Tests: merged lanes on ${tests.r.branch} @ ${tests.r.sha} (author model ${tests.model}). Your lane's test file: ${u.new_test_file}. Run all: ${tests.r.run_command}
Doctrine: ${DOCTRINE} — §2 tautology lens, §3 R1–R18, §4 loophole register.
TOOL REPORT (claims_check.py over the merged tree). Fix the findings that name your ids or your lane's files; leave the rest to their lanes:
${check1.report}
CHECK for your claims: predicate + scope + evidence class + violation + B_f; each test can say NO (run its B_f and one code mutant yourself); vacuity (empty-set ∀, guarded asserts, retries, mocks of the unit under test); red/green matches reality; loopholes your claims miss.
READ ONLY WHAT YOUR LANE NEEDS (grep -n, then Read with offset/limit).
${laneWrites(u).replace('- ' + u.new_test_file, `- Your claims' own sections in ${A.claims_path} (never a shared section).\n- ${u.new_test_file}`)}
${RESUME_ARG === true ? `Worktree (resume): ${WT('review-' + u.key)} on branch ${BR('review-' + u.key)} already exists from a review that stopped part way. Do not recreate or reset the worktree or the branch. First read its commits since ${tests.r.branch} and its uncommitted diff. Keep the good commits; finish and commit the good edits; restore the rest with \`git checkout -- <file>\` (never stash). Then finish the whole review.` : `Worktree: git -C ${A.repo} worktree add -b ${BR('review-' + u.key)} ${WT('review-' + u.key)} ${tests.r.branch}`}
${SAFETY}
Return the structured result: every problem (area, problem, fix, fixed?), final_test_files = files you changed, final red/green ids for your lane, a one-line verdict.`, `review:${u.key}`)))
  const lost = UNITS.filter((u, i) => !lanes[i]).map((u) => u.key)
  if (lost.length) throw Fail(`review lanes failed: ${lost.join(', ')} — resume after fixing`)
  const m = await agent(mergePrompt(tests.r.branch, 'review', UNITS.map((u) => BR('review-' + u.key))), { label: 'review-merge', phase: 'Review', model: 'sonnet', effort: 'low', schema: MERGE_SCHEMA })
  if (!m) throw Fail('review-merge: agent failed')
  // Fix 2026-11-13: a merge agent may put a 'NOTE: …' line in conflicts (gate-phase-r5: "none of the four merges conflicted"); notes never block.
  const reviewConflicts = (m.conflicts || []).filter((c) => !/^\s*(NOTE:\s*)?(none of the \w+ merges conflicted|no conflicts?|0 conflicts)\b/i.test(c))
  if (reviewConflicts.length) throw Fail(`review-merge conflicts: ${reviewConflicts.join('; ')} — fix by hand, then resume`)
  const used = uniq(lanes.map((l) => l.model))
  reviewModelUsed = used.length === 1 ? used[0] : used.join('+')
  review = {
    sha: m.sha, branch: BR('review'), problems: lanes.flatMap((l, i) => l.r.problems.map((p) => ({ ...p, area: `[${UNITS[i].key}] ${p.area}` }))),
    final_test_files: UNIT_FILES, final_red_today: m.red_today, final_green_today: [],
    verdict: lanes.map((l, i) => `[${UNITS[i].key}] ${l.r.verdict}`).join(' · '),
  }
} else {
  const one = await reviewOnce(reviewPrompt, 'review')
  review = one.r
  reviewModelUsed = one.model
}

// ---- 3b. claims_check again, on the reviewed tree; findings block the handoff ------------------
// Fix 2026-11-09: authors may return absolute paths and a `cd <abs> &&` run command; check1's prompt stays as it
// was (cached), check2 and the handoff use repo-relative paths, a test-file filter, and the slug's id pattern so
// other claim families' fixtures never read as unknown ids.
const relTestFilesAll = ((review.final_test_files && review.final_test_files.length ? review.final_test_files : tests.r.test_files) || []).map(rel).filter(isTestFile)
const relTestFiles = dropURF(relTestFilesAll)
// a drop that leaves the final and spec checks no file stops here: claims_check.py needs --tests, and a run that went on
// would die only after the whole review phase
if (relTestFilesAll.length && !relTestFiles.length) throw Fail('units_regression_files: the final claims check would keep no test file — nothing left to check, no handoff')
// Fix 2026-11-13 (run wf_5d9f0ee6-0fa): the tests author returned `cd plugins/truth-loop && … pytest -q skills/…`;
// dropping the `cd` left paths that only hold inside that folder, collect-only found no ids from the repo root and
// the round died at the handoff. The run command now runs from the repo root: a relative (or in-worktree absolute)
// `cd <dir>` moves into each test-path word (one holding `/` or ending .py/.ts/.js, optional `::id`) as a prefix.
const repoRunCmd = (raw) => {
  let s = String(raw || '').replace(/\s+#[^\n]*$/, '')
  const m = /^cd\s+(\S+)\s*&&\s*/.exec(s)
  if (!m) return s
  s = s.slice(m[0].length)
  let dir = m[1].replace(/^['"]|['"]$/g, '').replace(/\/+$/, '')
  if ([WT('review'), WT('tests'), WT('claims'), A.repo].includes(dir)) dir = ''
  else dir = rel(dir).replace(/^\.\//, '')
  if (dir === '.' || !dir) return s
  if (/^[\/~]/.test(dir)) throw Fail(`run command cds outside every worktree (${m[1]}); give a repo-relative command`)
  return s.split(' ').map((w) => (/^[A-Za-z0-9_.][\w.\/-]*(\.(py|ts|js)(::\S*)?)?$/.test(w) && (w.includes('/') || /\.(py|ts|js)(::|$)/.test(w)) && !w.startsWith(dir + '/') ? `${dir}/${w}` : w)).join(' ')
}
// Fix 2026-11-14 (run wf_6502ef7f-1e8): the tests author ended its run command with a bracketed note
// "(run from the repo root, …)", which no comment rule strips, and every word of it would reach pytest. When every
// test file is a pytest file, the handoff command now comes from the file list alone (the shape every committed
// handoff carries); an agent's own string stays the fallback for other runners.
const runCmd = A.test_command ? String(A.test_command) : relTestFiles.length && relTestFiles.every((f) => /\.py$/.test(f))
  ? `python3 -m pytest -q ${relTestFiles.join(' ')}`
  : repoRunCmd(tests.r.run_command)
log(`run command (repo root): ${runCmd}`)
const claimsCheckPromptFixed = (wt, branch) => `Mechanical task, no judgment. In the worktree ${wt} (branch ${branch}), run EXACTLY:
python3 ${scriptDirEarly}/claims_check.py --root ${wt} --claims ${wt}/${CLAIMS_REL} ${relTestFiles.map((f) => `--tests ${wt}/${f}`).join(' ')} --fixtures ${wt}/${FIXTURES}${idPattern} --map-out ${wt}/${MAP}
Return ok (true only when the exit code is 0), exit, and the printed JSON verbatim in report. Do not edit any file.
${SAFETY}${KILL}`
const check2 = await agent(claimsCheckPromptFixed(WT('review'), review.branch), { label: 'claims-check-final', phase: 'Review', model: 'sonnet', effort: 'low', schema: CHECK_SCHEMA })
if (!check2) throw Fail('claims-check: agent failed to run claims_check.py after review')
log(`claims-check after review: ${check2.ok ? 'ok' : 'FINDINGS'} — ${check2.report.slice(0, 400)}`)
if (!check2.ok) throw Fail(`claims-check still reports findings after review — no handoff. Report: ${check2.report.slice(0, 1500)}`)
// Fix 2026-11-14 (PIPELINE build step 3 "built, not wired"): a round that names its spec (`spec_path`, repo-relative,
// e.g. a *-spec.md) gets the M1 gate: claims_check --spec on the reviewed tree, no map written, every requirement
// covered by a claim and every Covers id defined, or no handoff. A round without spec_path runs as before.
let specCheck = null
if (A.spec_path) {
  const specCmd = `python3 ${scriptDirEarly}/claims_check.py --root ${WT('review')} --claims ${WT('review')}/${CLAIMS_REL} ${relTestFiles.map((f) => `--tests ${WT('review')}/${f}`).join(' ')} --fixtures ${WT('review')}/${FIXTURES}${idPattern} --spec ${WT('review')}/${rel(A.spec_path)}`
  specCheck = await agent(`Mechanical task, no judgment. In the worktree ${WT('review')} (branch ${review.branch}), run EXACTLY:
${specCmd}
Return ok (true only when the exit code is 0), exit, and the printed JSON verbatim in report. Do not edit any file.
${SAFETY}${KILL}`, { label: 'claims-check-spec', phase: 'Review', model: 'sonnet', effort: 'low', schema: CHECK_SCHEMA })
  if (!specCheck) throw Fail('claims-check --spec: agent failed to run it after review')
  log(`claims-check --spec (M1): ${specCheck.ok ? 'ok' : 'FINDINGS'} — ${specCheck.report.slice(0, 400)}`)
  if (!specCheck.ok) throw Fail(`claims-check --spec reports findings (M1: a requirement with no claim, a Covers id the spec lacks, a claim with no Covers line, or no pin to the spec) — no handoff. Report: ${specCheck.report.slice(0, 1500)}`)
}

// ---- 3c. Reviewer-written claims get a second model (fix 2026-11-11) ------------------------------
// A reviewer that adds or changes claim entries and then writes their tests in the same pass is the sole author of
// both: a misreading of the spec makes its test agree with it, and the role-level model check cannot see that.
// So when the claims doc moved between the tests merge and the review merge, a model that is neither the reviewer
// nor the test author audits ONLY those hunks against the spec. CONTRADICTS blocks the handoff; INVENTED entries
// travel in the result as owner decisions; independence_ok accounts for this step.
const reviewModels = String(reviewModelUsed).split('+')
// change 4: the facts file at the base commit, never the branch's copy; absent means none
let BASEF = null
if (GATE) {
  const got = await agent(`Mechanical task, no judgment. In ${A.repo}, run: git show ${A.base}:${A.facts_path}
Return its stdout verbatim in text, or an empty text when that path does not exist at that commit. Do not edit any file.
${SAFETY}`, { label: 'facts-base', phase: 'Review', model: 'sonnet', effort: 'low', schema: { type: 'object', properties: { text: { type: 'string' } }, required: ['text'] } })
  if (!got || typeof got.text !== 'string') throw Fail('facts: the base facts read answered nothing')
  const raw = got.text.trim()
  if (raw) { try { BASEF = JSON.parse(raw) } catch (e) { throw Fail('facts: the base facts file does not parse') } }
}
const listAt = (o, a, b) => (o && o[a] && Array.isArray(o[a][b]) ? o[a][b] : [])
const detailAt = (o, a, n) => (o && o[a] && o[a].details && o[a].details[n]) || {}
const CARRIED_CLAIMS = uniq([...listAt(BASEF, 'recheck', 'contradicts'), ...listAt(BASEF, 'recheck', 'toothless'), ...listAt(BASEF, 'carried', 'contradicts'), ...listAt(BASEF, 'carried', 'toothless')])
const CARRIED_MUTANTS = [...listAt(BASEF, 'equivalents', 'survivors').map((n) => [n, detailAt(BASEF, 'equivalents', n)]), ...listAt(BASEF, 'carried', 'survivors').map((n) => [n, detailAt(BASEF, 'carried', n)])]
const CARRIED_CLAIMS_TEXT = CARRIED_CLAIMS.length ? `\nALSO judge again, as entries, every name below carried from the facts file at ${A.base}, also when the diff prints nothing (then on these names alone):\n${CARRIED_CLAIMS.map((n) => `- ${n}`).join('\n')}` : ''
const CARRIED_MUTANTS_TEXT = CARRIED_MUTANTS.length ? `\nALSO judge again every mutant below carried from the facts file at ${A.base}, also when nothing is kept green (then on these alone):\n${CARRIED_MUTANTS.map(([n, d]) => `- ${n}: input ${d.input}; breaks ${d.breaks}; kill row ${d.kill_row}`).join('\n')}` : ''
// change 1: the writer's echo must match the child's own models and lists, before any commit
function echoDiff(echo, J, eq) {
  const listOf = (x) => (Array.isArray(x) ? JSON.stringify(x.map(String).sort()) : 'missing')
  const own = {
    contradicts: J.recheck.entries.filter((e) => e.verdict === 'CONTRADICTS').map((e) => e.claim),
    invented: J.recheck.entries.filter((e) => e.verdict === 'INVENTED').map((e) => e.claim),
    toothless: J.recheck.entries.filter((e) => e.test_can_say_no === false).map((e) => e.claim),
    survivors: eq ? eq.survivors.map((s) => s.mutant) : [],
  }
  for (const k of Object.keys(own)) if (listOf(echo[k]) !== listOf(own[k])) return `the writer's ${k} differ from the child's`
  const m = echo.models && typeof echo.models === 'object' ? echo.models : {}
  if (JSON.stringify(Object.keys(m).sort()) !== JSON.stringify(Object.keys(J.models).sort()) || Object.keys(J.models).some((k) => m[k] !== J.models[k])) return "the writer's models differ from the child's"
  return ''
}
const FACTS_ECHO_SCHEMA = {
  type: 'object',
  properties: {
    ok: { type: 'boolean' }, exit: { type: 'number' }, phase: { type: 'string' }, path: { type: 'string' }, error: { type: 'string' },
    models: { type: 'object' },
    contradicts: { type: 'array', items: { type: 'string' } }, invented: { type: 'array', items: { type: 'string' } },
    toothless: { type: 'array', items: { type: 'string' } }, survivors: { type: 'array', items: { type: 'string' } },
    sha256: { type: 'string' },
  },
  required: ['ok', 'exit'],
}
async function writeFacts(eq, eqBy) {
  const J = {
    models: { claims: claims.model, tests: tests.model, review: reviewModelUsed, recheck: recheckBy, equivalents: eq ? eqBy : null },
    independence_ok: independenceOk,
    recheck: { changed: recheck.changed, entries: recheck.entries.map((e) => ({ claim: e.claim, verdict: e.verdict, test_can_say_no: e.test_can_say_no })) },
    equivalents: eq ? { checked: eq.checked, survivors: eq.survivors.map((s) => ({ mutant: s.mutant, input: s.input, breaks: s.breaks, kill_row: s.kill_row })), equivalent: eq.equivalent.map((e) => ({ mutant: e.mutant })) } : null,
  }
  const w = await agent(`Mechanical task, no judgment. In the review worktree ${WT('review')} (branch ${review.branch}), run EXACTLY:
python3 -I ${GATE}/truth_gate.py facts --root ${WT('review')} --facts ${A.facts_path} --slug ${A.slug} --claims ${CLAIMS_REL} --map ${MAP} --base ${A.base} --facts-json ${shq(JSON.stringify(J))}
Copy the printed JSON's fields into the answer as they stand, and the process exit code into exit. Do not edit any file.
${SAFETY}`, { label: 'facts-write', phase: 'Review', model: 'sonnet', effort: 'low', schema: FACTS_ECHO_SCHEMA })
  const echo = w && typeof w === 'object' ? w : null
  const bad = !w ? 'the writer relay answered nothing'
    : (w.exit !== 0) ? `the writer failed (exit ${w.exit}): ${String(echo.error || '').slice(0, 300)}`
    : echoDiff(echo, J, eq)
  if (bad) throw Fail(`facts: ${bad}`)
  const c = await agent(`Mechanical task, no judgment. In the review worktree ${WT('review')} (branch ${review.branch}), run:
git -C ${WT('review')} add ${A.facts_path} && git -C ${WT('review')} commit -m "docs: review facts for ${A.slug}"
Return facts_sha256: the sha256 of ${A.facts_path} as committed. No push.
${SAFETY}`, { label: 'facts-commit', phase: 'Review', model: 'sonnet', effort: 'low', schema: { type: 'object', properties: { facts_sha256: { type: 'string' } }, required: ['facts_sha256'] } })
  if (!c || c.facts_sha256 !== echo.sha256) throw Fail('facts: the commit did not confirm the file the writer wrote')
  factsSha = echo.sha256
}
const recheckModel = [claims.model, 'fable', 'opus'].find((m) => !reviewModels.includes(m) && m !== tests.model) ||
  [claims.model, 'fable', 'opus'].find((m) => !reviewModels.includes(m))
const RECHECK_SCHEMA = { type: 'object', properties: {
  changed: { type: 'boolean' }, diff_stat: { type: 'string' },
  entries: { type: 'array', items: { type: 'object', properties: {
    claim: { type: 'string' }, verdict: { type: 'string', enum: ['SUPPORTED', 'INVENTED', 'CONTRADICTS'] },
    spec_quote: { type: 'string' }, test_can_say_no: { type: 'boolean' }, note: { type: 'string' } },
    required: ['claim', 'verdict', 'spec_quote', 'test_can_say_no', 'note'] } },
  wording_only_hunks: { type: 'number' }, summary: { type: 'string' } },
  required: ['changed', 'diff_stat', 'entries', 'wording_only_hunks', 'summary'] }
const recheckPrompt = `READ-ONLY independent audit. Write no file in any repo; no git command that changes state.
In ${A.repo}, run: git diff --stat ${tests.r.branch} ${review.branch} -- ${CLAIMS_REL}
If it prints nothing, return changed=false, entries [] and stop. Otherwise the reviewer (model ${reviewModelUsed}) changed the claims doc AND wrote the tests for its own changes, so no second model has checked those parts. Check ONLY those hunks (git diff ${tests.r.branch} ${review.branch} -- ${CLAIMS_REL}, read in pieces) against the spec, the source of truth: find it in the claims doc header or in these context paths: ${(A.context_paths || []).join('; ') || '(see the claims doc header)'}.
For each claim entry or case the reviewer ADDED or whose MEANING it changed: verdict SUPPORTED (the spec says it or it follows directly), INVENTED (the spec is silent; the reviewer chose a behaviour) or CONTRADICTS (the spec says otherwise), with the spec line quoted ('none' if silent); then read its test and fixture rows (git diff --stat ${tests.r.branch} ${review.branch}) and say whether the test asserts the entry and can say NO. Count wording-only hunks instead of listing them. For INVENTED, say in note whether it is a sensible default or a risk an owner should decide.${CARRIED_CLAIMS_TEXT}
${SAFETY}${KILL}`
let recheck = await agent(recheckPrompt, { label: 'claims-recheck', phase: 'Review', model: recheckModel, effort: 'high', schema: RECHECK_SCHEMA })
let recheckBy = recheckModel
const recheckAlt = recheckModel !== 'opus' && !reviewModels.includes('opus') ? 'opus' : null
if (!recheck && recheckAlt) {
  log(`claims-recheck: ${recheckModel} unavailable — falling back to ${recheckAlt}`)
  recheck = await agent(recheckPrompt, { label: 'claims-recheck', phase: 'Review', model: recheckAlt, effort: 'high', schema: RECHECK_SCHEMA })
  if (recheck) recheckBy = recheckAlt
}
if (!recheck) throw Fail(`claims-recheck: no model answered — reviewer-written claims unchecked; stop and tell Mike`)
const contradicts = recheck.entries.filter((e) => e.verdict === 'CONTRADICTS')
const toothless = recheck.entries.filter((e) => !e.test_can_say_no)
log(`claims-recheck (${recheckBy}): ${recheck.changed ? `${recheck.entries.length} entries, ${contradicts.length} contradict, ${toothless.length} toothless` : 'claims doc unchanged by review'}`)
const independenceOk = !reviewModels.includes(claims.model) && !reviewModels.includes(tests.model) && toothless.length === 0
if (GATE) await writeFacts(null, null)
if (contradicts.length) throw Fail(`claims-recheck: reviewer-written claims contradict the spec — no handoff: ${contradicts.map((e) => `${e.claim}: ${e.note}`).join(' | ').slice(0, 1500)}`)

// ---- 3d. A second judge for the mutants the reviewer kept green (fix 2026-11-14, run wf_5ad5a095-dd0) ----------
// R18 asks for a second judge on every planted fault called equivalent. The reviewer judged its own 20; a second model
// found 8 that were not, two of them safety holes (a HEAD naming no commit let a builder run; a PATH python3 faked a
// pass). So the recheck model re-judges every mutant the claims doc or the review leaves green, before any handoff.
const EQUIV_SCHEMA = { type: 'object', properties: {
  checked: { type: 'number' },
  survivors: { type: 'array', items: { type: 'object', properties: {
    mutant: { type: 'string' }, input: { type: 'string' }, breaks: { type: 'string' }, kill_row: { type: 'string' } },
    required: ['mutant', 'input', 'breaks', 'kill_row'] } },
  equivalent: { type: 'array', items: { type: 'object', properties: { mutant: { type: 'string' }, reason: { type: 'string' } }, required: ['mutant', 'reason'] } },
  summary: { type: 'string' } }, required: ['checked', 'survivors', 'equivalent', 'summary'] }
// Round mode adds a coverage list and a fail tag on each survivor; every other judge call keeps the schema above.
const EQUIV_ROUND_SCHEMA = { ...EQUIV_SCHEMA, properties: { ...EQUIV_SCHEMA.properties,
  survivors: { ...EQUIV_SCHEMA.properties.survivors, items: { ...EQUIV_SCHEMA.properties.survivors.items,
    properties: { ...EQUIV_SCHEMA.properties.survivors.items.properties, fail: { type: 'string', enum: ['open', 'closed'] } },
    required: [...EQUIV_SCHEMA.properties.survivors.items.required, 'fail'] } },
  coverage: { type: 'array', items: { type: 'object', properties: { lane: { type: 'string' }, planted: { type: 'integer' }, run: { type: 'integer' }, unrun: { type: 'integer' }, why: { type: 'string' } }, required: ['lane', 'planted', 'run', 'unrun', 'why'] } } },
  required: [...EQUIV_SCHEMA.required, 'coverage'] }
const LANES = UNITS ? UNITS.map((u) => u.key) : ['all']
// The round block: the round kind comes from the round number and the cap alone.
const ROUND_BLOCK = !ROUND_MODE ? '' : '\n' + [
  JR_ARG === 1 ? `Judge round ${JR_ARG} of ${JCAP} (FRESH): beyond the faults listed above, plant fresh faults of your own where the claims say a build can go wrong, at least one per lane.`
    : JR_ARG < JCAP ? `Judge round ${JR_ARG} of ${JCAP} (FROZEN): re-plant every survivor the last judged round reported, and plant new faults only on the lines that git diff ${JBS_ARG}..${KILL_SHA_ARG} adds, nowhere else.`
    : `Judge round ${JR_ARG} of ${JCAP} (CONFIRM ONLY): re-plant every survivor of every earlier round and plant nothing new; put any fresh fault idea in summary as an owner note, never in survivors.`,
  `Runs folder: save your runs in ${JD_ARG}, outside every repo; the read-only rule and the worktree rule above do not cover ${JD_ARG}. Make ${JD_ARG}/<lane>/ for each lane of ${JSON.stringify(LANES)}, also where you plant nothing. For each fault you plant, pick an id of letters, digits, dots, dashes or underscores that starts with a letter or digit, and save ${JD_ARG}/<lane>/<id>.patch (the fault as a patch) and ${JD_ARG}/<lane>/<id>.out (the whole output of the run of that fault's rows, the test command's result line included).`,
  `In coverage give one entry per lane of ${JSON.stringify(LANES)}, in that order: lane; planted, the faults you planted there this round; run, those whose rows you ran with both files saved; unrun, planted minus run; why, the reason any planted fault stayed unrun ("" when none did).`,
  'Give each survivor fail "open" when its fault lets a wrong build pass, skip or record a verdict the claims forbid (it needs a kill row), or fail "closed" when it can only make a build refuse or read red more often than the claims ask (an owner pick with a default).',
].join('\n')
const equivPrompt = `READ-ONLY second judge (R18). Write no file in any repo; no git command that changes state; scratch work only in a fresh temp folder.
In the review worktree ${WT('review')} (branch ${review.branch}), read the mutation-sweep section of ${CLAIMS_REL} (grep -n 'Mutation sweep\\|equivalent\\|stay green\\|survivor' first; read by line range) and the review's own record: ${String(review.verdict || '').slice(0, 1500)}
List EVERY planted fault the doc or the review leaves green (called equivalent, kept on purpose, a no-op control, a survivor left as is). For each, judge on your own: EQUIVALENT (no input the claims allow tells the two builds apart; give the reason in your own words) or SURVIVOR (name the input, what each build does, which claim or definition it breaks, and the smallest test row that would kill it, in the descriptor shape the doc uses). Where a cheap run settles it, plant the fault in a scratch COPY of whatever reference build the review left (the doc or the review names it) and run the rows that matter with nice -n 19. A no-op control counts as EQUIVALENT by design. Never take the reviewer's reason as given: today's run found 8 of 20 such calls wrong.${CARRIED_MUTANTS_TEXT}
${SAFETY}${ROUND_BLOCK}${KILL}`
const EQUIV_USED = ROUND_MODE ? EQUIV_ROUND_SCHEMA : EQUIV_SCHEMA
let equiv = await agent(equivPrompt, { label: 'equivalents-judge', phase: 'Review', model: recheckModel, effort: 'high', schema: EQUIV_USED })
let equivBy = recheckModel
if (!equiv && recheckAlt) {
  equiv = await agent(equivPrompt, { label: 'equivalents-judge', phase: 'Review', model: recheckAlt, effort: 'high', schema: EQUIV_USED })
  if (equiv) equivBy = recheckAlt
}
if (!equiv) throw Fail('equivalents-judge: no model answered — the mutants the review kept green stay unjudged; stop and tell Mike')
// Round mode: one count relay right after the answering judge, then the code's own survivors per unchecked lane.
// SURV = the judge's survivors, then one open survivor per lane whose coverage or saved runs do not check out.
const isObj = (x) => x !== null && typeof x === 'object' && !Array.isArray(x)
const ownKey = (o, k) => Object.prototype.hasOwnProperty.call(o, k)
const strList = (x) => Array.isArray(x) && x.every((t) => typeof t === 'string')
let SURV = equiv.survivors
if (ROUND_MODE) {
  const countAnswer = await agent(`Mechanical task, no judgment. Run EXACTLY:
python3 -I ${scriptDirEarly}/judge_runs_check.py ${shq(JD_ARG)}
Return ok (true only when the exit code is 0), exit, and the printed JSON verbatim in report. Do not edit any file.
${SAFETY}${KILL}`, { label: 'judge-runs-check', phase: 'Review', model: 'sonnet', effort: 'low', schema: CHECK_SCHEMA })
  let counted = null, notCounted = ''
  if (!isObj(countAnswer)) notCounted = 'no answer'
  else if (countAnswer.exit !== 0) notCounted = `exit ${JSON.stringify(countAnswer.exit)}`
  else if (countAnswer.ok !== true) notCounted = `ok ${JSON.stringify(countAnswer.ok)}`
  else {
    let v = null
    try { v = typeof countAnswer.report === 'string' ? JSON.parse(countAnswer.report) : null } catch (e) { v = null }
    const laneOk = (k) => !ownKey(v.lanes, k) || (isObj(v.lanes[k]) && ['pairs', 'patch_only', 'out_only', 'no_result'].every((f) => strList(v.lanes[k][f])) && (!ownKey(v.lanes[k], 'controls') || strList(v.lanes[k].controls)))
    if (isObj(v) && v.ok === true && isObj(v.lanes) && LANES.every(laneOk)) counted = v.lanes
    else notCounted = 'report unreadable'
  }
  const laneSurvivors = []
  for (const k of LANES) {
    const entries = (Array.isArray(equiv.coverage) ? equiv.coverage : []).filter((e) => isObj(e) && e.lane === k)
    const why = []
    if (entries.length === 0) why.push('no coverage entry')
    if (entries.length >= 2) why.push(`${entries.length} coverage entries`)
    let possible = false, p, r, u
    if (entries.length === 1) {
      ;({ planted: p, run: r, unrun: u } = entries[0])
      possible = [p, r, u].every((n) => Number.isInteger(n) && n >= 0) && r <= p && r + u === p
      if (!possible) why.push(`impossible counts (planted ${JSON.stringify(p)}, run ${JSON.stringify(r)}, unrun ${JSON.stringify(u)})`)
      else if (u > 0) why.push(`${u} planted faults unrun (${typeof entries[0].why === 'string' && /\S/.test(entries[0].why) ? entries[0].why : 'no why given'})`)
      if (possible && JR_ARG === 1 && p === 0) why.push('planted 0 in round 1')
    }
    if (!counted) why.push(`saved runs not counted (${notCounted})`)
    else {
      const lane = ownKey(counted, k) ? counted[k] : null
      // pairs_k = complete pairs plus unmutated control runs (a report without `controls` counts 0); m_k leaves controls out.
      const pairs = lane ? lane.pairs.length + (ownKey(lane, 'controls') ? lane.controls.length : 0) : 0
      const missing = lane ? lane.patch_only.length + lane.out_only.length + lane.no_result.length : 0
      if (entries.length === 1 && possible && pairs !== r) why.push(`${pairs} saved runs counted, ${r} reported run`)
      if (missing > 0) why.push(`${missing} saved faults without a complete run`)
    }
    if (why.length) laneSurvivors.push({ mutant: `lane ${k} unchecked: ${why.join('; ')}`, input: `lane ${k}`, breaks: 'the judge must run and save every fault it plants', kill_row: `none: re-run the judge with every planted fault of lane ${k} run and saved`, fail: 'open' })
  }
  SURV = [...equiv.survivors, ...laneSurvivors]
}
log(`equivalents-judge (${equivBy}): ${equiv.checked} checked, ${SURV.length} survivors`)
if (GATE) await writeFacts(ROUND_MODE ? { ...equiv, survivors: SURV } : equiv, equivBy)
if (!ROUND_MODE) {
  if (equiv.survivors.length) throw Fail(`equivalents-judge: ${equiv.survivors.length} mutant(s) the review called equivalent tell the builds apart — no handoff; add the kill rows, then resume: ${equiv.survivors.map((s) => `${s.mutant}: ${s.breaks} (row: ${s.kill_row})`).join(' | ').slice(0, 2500)}`)
} else if (SURV.length) {
  // Before the cap a fail-open survivor needs a kill row and a fail-closed one is an owner pick; at the cap every survivor is a pick.
  const tag = (s) => (s.fail === 'closed' ? 'FAIL-CLOSED' : 'FAIL-OPEN')
  const atCap = JR_ARG === JCAP
  const kill = atCap ? [] : SURV.filter((s) => tag(s) === 'FAIL-OPEN')
  const picks = atCap ? SURV : SURV.filter((s) => tag(s) === 'FAIL-CLOSED')
  const picksText = picks.map((s) => `${s.mutant}: ${s.breaks} [${tag(s)}]`).join(' | ').slice(0, 2500)
  if (kill.length) throw Fail(`equivalents-judge: ${kill.length} mutant(s) the review called equivalent tell the builds apart — no handoff; add the kill rows, then resume: ${kill.map((s) => `${s.mutant}: ${s.breaks} (row: ${s.kill_row}) [${tag(s)}]`).join(' | ').slice(0, 2500)}${picks.length ? ` · owner picks: ${picksText}` : ''}`)
  throw Fail(`equivalents-judge: ${picks.length} owner pick(s) — no handoff; record each pick with its default in the claims doc's section 4, then re-run judge round ${JR_ARG} with a new kill_sha: owner picks: ${picksText}`)
}

// ---- 4. Handoff file (the contract the `execute` skill runs against) ---------------------------
phase('Handoff')
const HANDOFF = A.handoff_path || `docs/specs/${A.slug}-handoff.json`
const scriptDir = A.scripts_dir || '~/.claude/skills/truth-telling/scripts'
const authoredBy = { claims: claims.model, tests: tests.model, review: reviewModelUsed }
// Fix 2026-11-10: the id list comes from `pytest --collect-only` and the failing set from one real run, never from
// the review agent's summary (two rounds died here: a tightening round listed only its new ids, and bare, without
// `file::`). The Python below builds write_handoff.py's argv as a list, so no shell ever sees the ids. The review's
// own red list is reported beside the measured one for the record; the measured one is what the handoff pins.
const handoffTestFiles = A.test_command ? relTestFiles : dropURF((review.final_test_files && review.final_test_files.length ? review.final_test_files : relTestFiles).map(rel))
const PY = String.raw`import json, os, re, shlex, subprocess, sys
root = sys.argv[1]; run_cmd = sys.argv[2]; cfg = json.loads(sys.argv[3])
import tempfile
# Fix 2026-11-12: a trailing "# ..." note and --basetemp="$(mktemp -d)" reached pytest as literal words (no shell
# here); drop comments, drop any --basetemp word and pass a real temp folder to each pytest call instead.
argv = [a for a in shlex.split(run_cmd, comments=True) if not a.startswith("--basetemp")]
# one -q exactly: a second -q (-qq) makes collect-only print per-file counts instead of ids
argv = [a for a in argv if not re.fullmatch(r"-q+|--quiet", a)]
col = subprocess.run(argv + ["--collect-only", "-q", "-p", "no:cacheprovider", "--basetemp=" + tempfile.mkdtemp(prefix="ho-col-")], cwd=root, capture_output=True, text=True)
ids = []
for line in col.stdout.splitlines():
    if re.match(r"^\S+::\S", line) and line not in ids:
        ids.append(line)
if not ids:
    sys.exit("collect-only found no test ids\n" + col.stdout[-2000:] + col.stderr[-2000:])
run = subprocess.run(argv + ["--tb=no", "-rfE", "-q", "-p", "no:cacheprovider", "--basetemp=" + tempfile.mkdtemp(prefix="ho-run-")], cwd=root, capture_output=True, text=True)
by_len = sorted(ids, key=len, reverse=True)
failing = []
for line in run.stdout.splitlines():
    if line.startswith(("FAILED ", "ERROR ")):
        rest = line.split(" ", 1)[1]
        hit = next((i for i in by_len if rest == i or rest.startswith(i + " - ")), None)
        if hit and hit not in failing:
            failing.append(hit)
cmd = [sys.executable, os.path.expanduser(cfg["script"]), "--root", root, "--slug", cfg["slug"], "--claims-path", cfg["claims_path"],
       "--claims-commit", cfg["claims_commit"], "--test-command", run_cmd]
for f in cfg["test_files"]:
    cmd += ["--test-file", f]
for i in ids:
    cmd += ["--test-id", i]
for i in failing:
    cmd += ["--failing", i]
cmd += ["--authored-by", json.dumps(cfg["authored_by"]), "--claims-map", cfg["map"], "--fixtures", cfg["fixtures"], "--expect-count", str(len(ids)), "--out", cfg["out"]]
w = subprocess.run(cmd, cwd=root)
review_red = cfg.get("review_red") or []
def _k(i):
    f, _, fn = i.partition("::")
    return os.path.basename(f) + "::" + fn.split("[", 1)[0]
rk, fk = {_k(i) for i in review_red}, {_k(i) for i in failing}
print(json.dumps({"collected": len(ids), "failing": len(failing), "write_handoff_exit": w.returncode,
                  "review_red_not_failing": sorted(rk - fk), "failing_not_in_review_red": sorted(fk - rk)}))
sys.exit(w.returncode)`
const ROOTDIR = (s) => s.split('argv + ["--collect-only"').join('argv + ["--rootdir", root, "--collect-only"').split('argv + ["--tb=no"').join('argv + ["--rootdir", root, "--tb=no"')
const PY_RUN = A.test_command ? ROOTDIR(PY) : PY
// a kill re-run pins the handoff to the kill commit, whatever the review answered
const CLAIMS_COMMIT = KILL_SHA_ARG !== undefined ? KILL_SHA_ARG : review.sha || claims.r.sha
const handoffCfg = {
  script: `${scriptDir}/write_handoff.py`, slug: A.slug, claims_path: CLAIMS_REL, claims_commit: CLAIMS_COMMIT,
  test_files: handoffTestFiles, authored_by: authoredBy, map: MAP, fixtures: FIXTURES, out: `${WT('review')}/${HANDOFF}`, review_red: review.final_red_today || [],
}
const handoffPrompt = `Mechanical task, no judgment. In the review worktree ${WT('review')} (branch ${review.branch}), run EXACTLY the command below, copied byte for byte into ONE Bash call: the heredoc included, the quoted PY delimiters included. Never retype or shorten it, never move the ids into shell words: zsh expands unquoted [...] and drops parametrized ids (observed: 115 ids became 12). The script collects the test ids itself, runs the tests once, and refuses the file unless every collected id is well formed.
cd ${WT('review')} && python3 - ${shq(WT('review'))} ${shq(runCmd)} ${shq(JSON.stringify(handoffCfg))} <<'PY'
${PY_RUN}
PY
The last stdout line is a JSON summary (collected, failing, write_handoff_exit, review_red_not_failing, failing_not_in_review_red). Copy review_red_not_failing and failing_not_in_review_red into mismatch (empty lists = "none"). Exit 0 = the handoff file exists at ${WT('review')}/${HANDOFF}; then git add ${HANDOFF} ${MAP} and commit both ("docs: truth-loop handoff + claims map for ${A.slug}"). No push. A non-zero exit = report its stderr in mismatch and commit nothing.
${SAFETY}
Return the structured result.`
const handoff = await agent(handoffPrompt, { label: 'handoff', phase: 'Handoff', model: 'sonnet', effort: 'medium', schema: { type: 'object', properties: { sha: { type: 'string' }, handoff_path: { type: 'string' }, mismatch: { type: 'string' } }, required: ['sha', 'handoff_path', 'mismatch'] } })
if (!handoff) throw Fail('handoff: agent failed — write the file by hand with write_handoff.py')

return {
  handoff,
  target: A.target,
  models: { claims: claims.model, tests: tests.model, review: reviewModelUsed },
  // role-level: no reviewer model wrote claims or tests; line-level: reviewer-written claims passed a second model
  independence_ok: independenceOk,
  claims_recheck: { model: recheckBy, ...recheck, owner_decisions: recheck.entries.filter((e) => e.verdict === 'INVENTED') },
  equivalents_judge: { ...equiv, model: equivBy },
  claims: claims.r,
  tests: tests.r,
  review: KILL_SHA_ARG !== undefined ? { ...review, sha: KILL_SHA_ARG } : review,
  claims_check: { after_tests: check1.ok, after_review: check2.ok, final_report: check2.report, spec: specCheck ? { ok: specCheck.ok, report: specCheck.report } : 'no spec_path: M1 not checked' },
}
