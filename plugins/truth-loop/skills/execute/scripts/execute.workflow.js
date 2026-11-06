export const meta = {
  name: "execute-against-handoff",
  description: "Execution loop against locked tests from a truth-telling handoff: per unit implement, hash-guard the tests, three adversarial lenses (spec, rules, tests), up to two fix rounds",
  phases: [],
}

// args: { repo, handoff, check_script, units:[{key, spec, files?, test_ids}], model?, reviewModel?, trailer?, build_commands? }
if (!args || !args.repo || !args.handoff || !args.check_script || !Array.isArray(args.units) || !args.units.length)
  throw new Error("execute needs args {repo, handoff (path relative to repo or absolute), check_script (abs path to check_handoff.py), units:[{key,spec,test_ids}]}")
const REPO = args.repo
const HANDOFF = args.handoff
const CHECK = `python3 ${args.check_script} ${HANDOFF} --root ${REPO}`
const MODEL = args.model || "sonnet" // builders and fixers
const REVIEW_MODEL = args.reviewModel || "opus" // spec + tests lenses
const TRAILER = args.trailer || ""
const GATES = args.build_commands || "the repo's typecheck, test and build commands (find them in CLAUDE.md / package.json / Makefile / pyproject)"
const MAX_FIX_ROUNDS = 2
for (const u of args.units) if (!u.key || !u.spec || !Array.isArray(u.test_ids) || !u.test_ids.length) throw new Error(`unit ${u.key}: needs key, spec and a non-empty test_ids list`)

const COMMON = `
You are implementing one unit in ${REPO} (git repo). Run \`git log --oneline | head -20\` and read what exists first. Read the repo's CLAUDE.md files; they bind.
The locked contract is ${HANDOFF} (read it): it lists the test files (with sha256), the test command, and the test ids. The tests were written by other agents BEFORE the code and are READ-ONLY for you.

Hard rules for this unit:
- NEVER create, edit, delete, rename, move, skip, xfail or re-parametrize any file listed in the handoff's test_files, and never change the test command's config to hide a test. An orchestrator re-hashes them after you; any change fails the unit. Fix the code, never the test. If you believe a test is wrong, say so in notes with evidence and leave it alone.
- Touch only the files named for your unit (say why in notes if you must touch another).
- Done means EVERY test id listed for your unit is green when you run the handoff's test_command. Show the run. Also run ${GATES}.
- No invented data, no TODO/stubs, no secrets in code, logs or notes. Never read or print .env values.
- One commit per unit (a second only for a fix). Commit, do NOT push. Never --no-verify, never amend. ${TRAILER ? `Commit message ends with exactly this trailer: ${TRAILER}` : "Follow the repo's commit conventions."}
- Never send email or any outward message. Draft only.
Return a JSON summary only.`

const SUMMARY = { type: 'object', properties: { commits: { type: 'array', items: { type: 'string' } }, files: { type: 'array', items: { type: 'string' } }, unit_tests_green: { type: 'boolean' }, gates_passed: { type: 'boolean' }, notes: { type: 'string' } }, required: ['commits', 'files', 'unit_tests_green', 'gates_passed', 'notes'] }
const VERDICT = { type: 'object', properties: { passed: { type: 'boolean' }, blocking: { type: 'array', items: { type: 'object', properties: { file: { type: 'string' }, problem: { type: 'string' }, required_fix: { type: 'string' } }, required: ['file', 'problem', 'required_fix'] } }, minor: { type: 'array', items: { type: 'string' } }, evidence: { type: 'string' } }, required: ['passed', 'blocking', 'minor', 'evidence'] }
const GUARD = { type: 'object', properties: { ok: { type: 'boolean' }, edited: { type: 'array', items: { type: 'string' } }, missing: { type: 'array', items: { type: 'string' } }, raw: { type: 'string' } }, required: ['ok', 'edited', 'missing', 'raw'] }

// The tamper guard: a mechanical script run, not a judgment. Fails closed (no answer = not ok).
async function guard(u, tag) {
  const g = await agent(`Mechanical task. In ${REPO} run exactly: ${CHECK}\nReport ok/edited/missing from its JSON output (exit 0 = ok) and the raw output. Do not fix anything, do not run git checkout. If the script cannot run, ok=false.`, { label: `guard:${tag}:${u.key}`, phase: u.key, schema: GUARD, model: 'sonnet', effort: 'low' })
  return g && g.ok ? { ok: true } : { ok: false, detail: g || 'guard agent returned nothing' }
}

const LENSES = [
  { id: 'spec', model: REVIEW_MODEL, effort: 'high', prompt: (u, s) => `Adversarial reviewer, lens = SPEC ADHERENCE. Unit: ${u.key}. Implementer summary: ${JSON.stringify(s)}. In ${REPO}, read the commit(s) (git show), the handoff ${HANDOFF}, and its claims doc (claims_path at claims_commit_sha), and the unit spec:\n${u.spec}\nTry to REFUTE that the code satisfies the cited claims: a claim not implemented, behavior that goes beyond the unit (scope creep), code that special-cases test inputs or fixtures to look green, numbers that disagree with the data rules. Verify by reading files, not by trusting the summary. Default to passed=false on any deviation that would change behaviour.` },
  { id: 'rules', model: 'sonnet', effort: 'medium', prompt: (u, s) => `Adversarial reviewer, lens = PROCESS RULES. Unit: ${u.key}. Implementer summary: ${JSON.stringify(s)}. In ${REPO}, read CLAUDE.md files and the commit(s) (git show, git log -3 --format=full). Try to REFUTE compliance: invented business data; TODO/FIXME/stubs; silent catch blocks or retries that hide failure; any secret or .env content in the diff, logs or notes; files touched outside the unit's list without a reason in notes; any edit to a handoff test file (run \`git diff --stat <base>..HEAD -- <each test file>\`); commit shape${TRAILER ? ` and the trailer ${TRAILER}` : ''}; any email-sending call or outward message; a push. Run \`git status --porcelain\`: uncommitted changes are blocking. Default to passed=false on any hit.` },
  { id: 'tests', model: REVIEW_MODEL, effort: 'high', prompt: (u, s) => `Adversarial reviewer, lens = TESTS AND BEHAVIOUR. Unit: ${u.key}. Implementer summary: ${JSON.stringify(s)}. In ${REPO}: read ${HANDOFF}, run its test_command yourself once, and confirm EVERY one of these test ids is green: ${JSON.stringify(u.test_ids)}. Also run ${GATES}; paste only the last 40 lines of each in evidence. The tests are locked; do not edit them. Try to REFUTE that the code earns the green: hard-coded returns keyed on fixture values, tests passing for the wrong reason, a test id absent from the run output (counts as NOT green). Reason concretely about two plausible mutations per test id and run them ONLY in a separate git worktree (git worktree add <tmp> HEAD; run only the affected test file; remove the worktree after). A mutation that leaves its test green is blocking. Default to passed=false on a non-green id or a surviving mutation.` },
]

const rescope = (round, fixCommits, prior) => `\n\nRE-VERIFY ROUND ${round}. The fixer committed: ${fixCommits.join(', ') || '(none listed: run git log -5)'}. Read \`git show\` of exactly those commits. Your previous verdict was: ${JSON.stringify(prior)}. Re-run your FULL checklist on every touched file, re-check each blocking item you raised, and say whether it is fixed. Untouched files keep your earlier verdict.`

const results = []
for (const u of args.units) {
  phase(u.key)
  log(`${u.key}: implementing on ${MODEL}`)
  let summary = await agent(`${COMMON}\n\nUNIT ${u.key}\n${u.spec}\nTest ids that must be green: ${JSON.stringify(u.test_ids)}`, { label: `implement:${u.key}`, phase: u.key, schema: SUMMARY, model: MODEL, effort: 'high' })
  if (!summary) { results.push({ unit: u.key, status: 'implementer_failed' }); break }
  let g = await guard(u, 'impl')
  if (!g.ok) { results.push({ unit: u.key, status: 'failed_test_tamper', guard: g.detail, commits: summary.commits }); log(`${u.key}: TEST FILES CHANGED — unit failed`); break }

  let round = 0, verdicts, fixCommits = [], tamper = null
  const prior = {}
  while (true) {
    verdicts = []
    for (const l of LENSES) {
      const scoped = round > 0 && prior[l.id] ? rescope(round, fixCommits, prior[l.id]) : ''
      const v = await agent(l.prompt(u, summary) + scoped, { label: `verify:${l.id}:${u.key}${round ? `:r${round}` : ''}`, phase: u.key, schema: VERDICT, model: l.model, effort: l.effort })
      verdicts.push(v || { passed: false, blocking: [{ file: '-', problem: `${l.id} reviewer returned nothing`, required_fix: 're-run the lens' }], minor: [], evidence: '' }) // fail closed
      if (v) prior[l.id] = v
    }
    const blocking = verdicts.flatMap(v => v.blocking || [])
    log(`${u.key}: round ${round} — ${verdicts.length} verdicts, ${blocking.length} blocking`)
    if (blocking.length === 0 || round >= MAX_FIX_ROUNDS) break
    round++
    const fix = await agent(`${COMMON}\n\nUNIT ${u.key}\n${u.spec}\nTest ids that must be green: ${JSON.stringify(u.test_ids)}\n\nYour predecessor implemented this unit (summary: ${JSON.stringify(summary)}). Adversarial reviewers found these BLOCKING problems:\n${JSON.stringify(blocking, null, 2)}\nMinor notes (fix if cheap): ${JSON.stringify(verdicts.flatMap(v => v.minor || []))}\nVerify each claim against the code first; if a finding is wrong or asks you to touch a locked test, say so in notes with evidence instead. Fix real problems in CODE ONLY, run the test command and gates, commit as a new commit.`, { label: `fix:${u.key}:r${round}`, phase: u.key, schema: SUMMARY, model: MODEL, effort: 'high' })
    if (!fix) break
    fixCommits = fix.commits || []
    summary = { ...fix, commits: [...(summary.commits || []), ...(fix.commits || [])], notes: `${summary.notes}\n--- fix round ${round}: ${fix.notes}` }
    g = await guard(u, `fix${round}`)
    if (!g.ok) { tamper = g.detail; break }
  }
  if (tamper) { results.push({ unit: u.key, status: 'failed_test_tamper', guard: tamper, commits: summary.commits }); log(`${u.key}: TEST FILES CHANGED by fixer — unit failed`); break }
  const blocking = verdicts.flatMap(v => v.blocking || [])
  results.push({ unit: u.key, status: blocking.length ? 'blocked' : 'verified', commits: summary.commits, notes: summary.notes, blocking, minor: verdicts.flatMap(v => v.minor || []) })
  if (blocking.length) { log(`${u.key}: still blocked after ${MAX_FIX_ROUNDS} fix rounds — stopping for the orchestrator`); break }
}
return results
