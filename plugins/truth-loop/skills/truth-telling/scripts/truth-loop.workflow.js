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
const need = ['target', 'repo', 'base', 'claims_path', 'slug']
const missing = need.filter((k) => !A[k])
if (missing.length) throw new Error(`truth-telling-loop: missing args ${missing.join(', ')}`)
// doctrine ships with the skill at references/TRUTH-TELLING-DESIGN.md; no home-directory default
const DOCTRINE = A.doctrine || (A.scripts_dir ? `${A.scripts_dir}/../references/TRUTH-TELLING-DESIGN.md` : null)
if (!DOCTRINE) throw new Error('truth-telling-loop: pass doctrine (a path) or scripts_dir (this skill\'s scripts/ folder)')
const CTX = (A.context_paths || []).map((p) => `  - ${p}`).join('\n') || '  - (find the relevant code yourself)'
const CONSTRAINTS = A.constraints || '(read the repo CLAUDE.md files; they bind)'
const TEST_HINT = A.test_hint || "(use the repo's existing test runner and conventions)"
const WT = (step) => `${A.repo}/.claude/worktrees/truth-${A.slug}-${step}`
const BR = (step) => `truth/${A.slug}-${step}`

const SAFETY = `Hard rules: work ONLY in your own git worktree; never touch the main checkout, running services,
launchd jobs, or prod config; no DB writes (SELECT is fine); no merges; no pushes; commit with no
attribution lines. If the network/API blips, retry instead of stopping.`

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
async function authored(prompt, opts) {
  let r = await agent(prompt, { ...opts, model: 'fable', effort: 'max' })
  if (r) return { r, model: 'fable' }
  log(`${opts.label}: Fable unavailable (quota/credits/error) — falling back to Opus`)
  r = await agent(prompt, { ...opts, model: 'opus', effort: 'max' })
  if (r) return { r, model: 'opus' }
  throw new Error(`${opts.label}: both Fable and Opus failed — stop and tell Mike`)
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
For EACH claim (id C-<AREA>-NN, defined ONCE, as a markdown header \`#### C-<AREA>-NN · <title>\`):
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
const tests = await authored(testsPrompt, { label: 'tests', phase: 'Tests', schema: TESTS_SCHEMA })
log(`tests: ${tests.r.test_files.length} files · red today ${tests.r.red_today.length} · green today ${tests.r.green_today.length} (model ${tests.model})`)

// ---- 2b. claims_check: the claim↔test map, computed by a tool, never taken from the author -------
const scriptDirEarly = A.scripts_dir || '~/.claude/skills/truth-telling/scripts'
const FIXTURES = A.fixtures_dir || 'fixtures/known-bad'
const MAP = A.map_path || `docs/specs/${A.slug}-claims-map.json` // repo-relative; a plugin inside a bigger repo passes its own
const CHECK_SCHEMA = { type: 'object', properties: { ok: { type: 'boolean' }, exit: { type: 'number' }, report: { type: 'string' } }, required: ['ok', 'exit', 'report'] }
// Paths the authors return may be absolute (any worktree prefix) and may list non-test files; both checks
// use the same repo-relative, test-file-only list (fix 2026-11-10: check1 used the raw list before).
const rel = (f) => { let s = String(f); for (const p of [WT('review'), WT('tests'), WT('claims'), A.repo]) { if (s.startsWith(p + '/')) s = s.slice(p.length + 1) } return s }
const isTestFile = (f) => /(^|\/)test_[^/]*\.py$|\.(test|spec)\.(ts|js)$/.test(f)
const shq = (s) => "'" + String(s).replace(/'/g, "'\\''") + "'" // one POSIX shell word, whatever the text holds
// Fix 2026-11-10 (run wf_5a413cc2-13b): the Claims agent returned its claims_path ABSOLUTE (claims-worktree prefix),
// both claims-check commands glued `${wt}/` in front of it (a doubled path, exit 2) and the round died at the handoff.
// The claims path is the orchestrator's arg; the agent's copy only confirms it.
const CLAIMS_REL = rel(claims.r.claims_path || A.claims_path)
const idPattern = A.id_pattern ? ` --id-pattern '${A.id_pattern}'` : ''
const testFiles1 = (tests.r.test_files || []).map(rel).filter(isTestFile)
if (!testFiles1.length) throw new Error(`claims-check: the Tests agent returned no test file path (got ${JSON.stringify(tests.r.test_files)}) — nothing to check, no review`)
const claimsCheckPrompt = (wt, branch) => `Mechanical task, no judgment. In the worktree ${wt} (branch ${branch}), run EXACTLY:
python3 ${scriptDirEarly}/claims_check.py --root ${wt} --claims ${wt}/${CLAIMS_REL} ${testFiles1.map((f) => `--tests ${wt}/${f}`).join(' ')} --fixtures ${wt}/${FIXTURES}${idPattern} --map-out ${wt}/${MAP}
Return ok (true only when the exit code is 0), exit, and the printed JSON verbatim in report. Do not edit any file.
${SAFETY}`
const check1 = await agent(claimsCheckPrompt(WT('tests'), tests.r.branch), { label: 'claims-check', phase: 'Tests', model: 'sonnet', effort: 'low', schema: CHECK_SCHEMA })
if (!check1) throw new Error('claims-check: agent failed to run claims_check.py after the tests phase')
log(`claims-check after tests: ${check1.ok ? 'ok' : 'FINDINGS'} — ${check1.report.slice(0, 400)}`)
// Exit 1 = findings: real input for the reviewer, who must fix them. Exit 2 (or anything else) = the tool
// never ran (usage error, missing file): the review would start blind, so stop here (fix 2026-11-10: a run
// once went on to Review after "unrecognized arguments").
if (!check1.ok && check1.exit !== 1) throw new Error(`claims-check did not run (exit ${check1.exit}) — fix the command, no review. Report: ${check1.report.slice(0, 1200)}`)

// ---- 3. Review + fix on a DIFFERENT model -----------------------------------------------------
phase('Review')
// Prefer a model neither author used. Both Fable -> Opus; both Opus -> Fable; mixed -> Opus (flagged below).
const reviewerModel = claims.model === 'opus' && tests.model === 'opus' ? 'fable' : 'opus'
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
let review = await agent(reviewPrompt, { label: 'review', phase: 'Review', model: reviewerModel, effort: 'max', schema: REVIEW_SCHEMA })
let reviewModelUsed = reviewerModel
if (!review) {
  const alt = reviewerModel === 'fable' ? 'opus' : 'fable'
  log(`review: ${reviewerModel} unavailable — falling back to ${alt}${alt === claims.model ? ' (same model as an author: weaker independence, flagged)' : ''}`)
  review = await agent(reviewPrompt, { label: 'review', phase: 'Review', model: alt, effort: 'max', schema: REVIEW_SCHEMA })
  reviewModelUsed = alt
}
if (!review) throw new Error('review: no model answered — stop and tell Mike')

// ---- 3b. claims_check again, on the reviewed tree; findings block the handoff ------------------
// Fix 2026-11-09: authors may return absolute paths and a `cd <abs> &&` run command; check1's prompt stays as it
// was (cached), check2 and the handoff use repo-relative paths, a test-file filter, and the slug's id pattern so
// other claim families' fixtures never read as unknown ids.
const relTestFiles = ((review.final_test_files && review.final_test_files.length ? review.final_test_files : tests.r.test_files) || []).map(rel).filter(isTestFile)
const runCmd = String(tests.r.run_command || '').replace(/^cd\s+\S+\s*&&\s*/, '')
const claimsCheckPromptFixed = (wt, branch) => `Mechanical task, no judgment. In the worktree ${wt} (branch ${branch}), run EXACTLY:
python3 ${scriptDirEarly}/claims_check.py --root ${wt} --claims ${wt}/${CLAIMS_REL} ${relTestFiles.map((f) => `--tests ${wt}/${f}`).join(' ')} --fixtures ${wt}/${FIXTURES}${idPattern} --map-out ${wt}/${MAP}
Return ok (true only when the exit code is 0), exit, and the printed JSON verbatim in report. Do not edit any file.
${SAFETY}`
const check2 = await agent(claimsCheckPromptFixed(WT('review'), review.branch), { label: 'claims-check-final', phase: 'Review', model: 'sonnet', effort: 'low', schema: CHECK_SCHEMA })
if (!check2) throw new Error('claims-check: agent failed to run claims_check.py after review')
log(`claims-check after review: ${check2.ok ? 'ok' : 'FINDINGS'} — ${check2.report.slice(0, 400)}`)
if (!check2.ok) throw new Error(`claims-check still reports findings after review — no handoff. Report: ${check2.report.slice(0, 1500)}`)

// ---- 4. Handoff file (the contract the `execute` skill runs against) ---------------------------
phase('Handoff')
const HANDOFF = A.handoff_path || `docs/specs/${A.slug}-handoff.json`
const scriptDir = A.scripts_dir || '~/.claude/skills/truth-telling/scripts'
const authoredBy = { claims: claims.model, tests: tests.model, review: reviewModelUsed }
// Fix 2026-11-10: the id list comes from `pytest --collect-only` and the failing set from one real run, never from
// the review agent's summary (two rounds died here: a tightening round listed only its new ids, and bare, without
// `file::`). The Python below builds write_handoff.py's argv as a list, so no shell ever sees the ids. The review's
// own red list is reported beside the measured one for the record; the measured one is what the handoff pins.
const handoffTestFiles = (review.final_test_files && review.final_test_files.length ? review.final_test_files : relTestFiles).map(rel)
const PY = String.raw`import json, os, re, shlex, subprocess, sys
root = sys.argv[1]; run_cmd = sys.argv[2]; cfg = json.loads(sys.argv[3])
argv = shlex.split(run_cmd)
# one -q exactly: a second -q (-qq) makes collect-only print per-file counts instead of ids
argv = [a for a in argv if not re.fullmatch(r"-q+|--quiet", a)]
col = subprocess.run(argv + ["--collect-only", "-q", "-p", "no:cacheprovider"], cwd=root, capture_output=True, text=True)
ids = []
for line in col.stdout.splitlines():
    if re.match(r"^\S+::\S", line) and line not in ids:
        ids.append(line)
if not ids:
    sys.exit("collect-only found no test ids\n" + col.stdout[-2000:] + col.stderr[-2000:])
run = subprocess.run(argv + ["--tb=no", "-rfE", "-q", "-p", "no:cacheprovider"], cwd=root, capture_output=True, text=True)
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
cmd += ["--authored-by", json.dumps(cfg["authored_by"]), "--claims-map", cfg["map"], "--expect-count", str(len(ids)), "--out", cfg["out"]]
w = subprocess.run(cmd, cwd=root)
review_red = cfg.get("review_red") or []
print(json.dumps({"collected": len(ids), "failing": len(failing), "write_handoff_exit": w.returncode,
                  "review_red_not_failing": [i for i in review_red if i not in failing],
                  "failing_not_in_review_red": [i for i in failing if i not in review_red]}))
sys.exit(w.returncode)`
const handoffCfg = {
  script: `${scriptDir}/write_handoff.py`, slug: A.slug, claims_path: CLAIMS_REL, claims_commit: review.sha || claims.r.sha,
  test_files: handoffTestFiles, authored_by: authoredBy, map: MAP, out: `${WT('review')}/${HANDOFF}`, review_red: review.final_red_today || [],
}
const handoffPrompt = `Mechanical task, no judgment. In the review worktree ${WT('review')} (branch ${review.branch}), run EXACTLY the command below, copied byte for byte into ONE Bash call: the heredoc included, the quoted PY delimiters included. Never retype or shorten it, never move the ids into shell words: zsh expands unquoted [...] and drops parametrized ids (observed: 115 ids became 12). The script collects the test ids itself, runs the tests once, and refuses the file unless every collected id is well formed.
cd ${WT('review')} && python3 - ${shq(WT('review'))} ${shq(runCmd)} ${shq(JSON.stringify(handoffCfg))} <<'PY'
${PY}
PY
The last stdout line is a JSON summary (collected, failing, write_handoff_exit, review_red_not_failing, failing_not_in_review_red). Copy review_red_not_failing and failing_not_in_review_red into mismatch (empty lists = "none"). Exit 0 = the handoff file exists at ${WT('review')}/${HANDOFF}; then git add ${HANDOFF} ${MAP} and commit both ("docs: truth-loop handoff + claims map for ${A.slug}"). No push. A non-zero exit = report its stderr in mismatch and commit nothing.
${SAFETY}
Return the structured result.`
const handoff = await agent(handoffPrompt, { label: 'handoff', phase: 'Handoff', model: 'sonnet', effort: 'medium', schema: { type: 'object', properties: { sha: { type: 'string' }, handoff_path: { type: 'string' }, mismatch: { type: 'string' } }, required: ['sha', 'handoff_path', 'mismatch'] } })
if (!handoff) throw new Error('handoff: agent failed — write the file by hand with write_handoff.py')

return {
  handoff,
  target: A.target,
  models: { claims: claims.model, tests: tests.model, review: reviewModelUsed },
  independence_ok: reviewModelUsed !== claims.model && reviewModelUsed !== tests.model,
  claims: claims.r,
  tests: tests.r,
  review,
  claims_check: { after_tests: check1.ok, after_review: check2.ok, final_report: check2.report },
}
