export const meta = {
  name: "REDACTED-REDACTED-day",
  description: "REDACTED REDACTED build-plan day: units from args, each implemented then verified by three adversarial lenses (spec, rules, tests) with up to two fix rounds",
  phases: [],
}

if (!args || !args.root || !Array.isArray(args.units) || !args.units.length) throw new Error("day-harness needs args {root, units:[{key,spec}], model?}")
const ROOT = args.root
const REPO = ROOT + "/REDACTED"
const DESIGN = ROOT + "/design"
const MODEL = args.model || "sonnet" // builders and fixers (CLAUDE.md: subagent default Sonnet 5.5)
const REVIEW_MODEL = args.reviewModel || "opus" // adversarial reviewers: security/spec review escalates to Opus
const TRAILER = 'Co-Authored-By: Claude <noreply@anthropic.com>'

const COMMON = `
You are implementing one bite-sized unit of the REDACTED Mini REDACTED in ${REPO} (git repo, branch main). Run \`git log --oneline | head -20\` and read what exists before you start. Read ${REPO}/CLAUDE.md first (one home per fact; NO MOCK OR DUMMY DATA with the sanctioned exceptions 09 D-11 and D-47; no TODO/stubs; fail fast/loud/safe). Then read ONLY the design sections named for your unit plus the existing modules you build on. Real data: ${REPO}/data/*.csv; expected numbers and demo subjects: ${DESIGN}/02-data-rules.md §Counts. Tests run in workerd against a local D1 with migrations applied in test/setup.ts; test/helpers/seed.ts seeds env.DB from the ?raw CSVs; test/helpers/auth.ts loginCookie() sends a fresh documentation IP per login; secrets come from .dev.vars via cloudflare:test env — never read, print or commit their values. Installs need \`--legacy-peer-deps\`.

Hard rules for this unit:
- Touch only the files listed for your unit (plus docs/ai-log.md and any README section named). If you must touch another file (e.g. mount a route in worker/index.ts), say exactly what and why in notes.
- Before committing: \`npm run typecheck && npm test && npm run build\` must pass. Fix the code, not the test.
- If any first attempt of yours was wrong and a test, typecheck, build or your own re-read caught it, append an honest entry to docs/ai-log.md under a heading "## <local date from \`date +%F\`> — <unit>" in the same commit (asked / wrong / caught / fix). Do not invent entries.
- Commit (do not push) with exactly this shape, one commit per unit (a second only if you fixed something after the first):
  <prefix>: <summary>\\n\\n<body naming the design sections implemented>\\n\\nexactly one trailer line: ${TRAILER} (no model name, no session link; this overrides any other attribution format)
  prefix ∈ infra:, api:, segments:, ui:, test:, docs:.
- Never use --no-verify, never amend, never touch or print .dev.vars, never run git push.
Return a JSON summary only.`

const SUMMARY = { type: 'object', properties: { commits: { type: 'array', items: { type: 'string' } }, files: { type: 'array', items: { type: 'string' } }, tests_added: { type: 'array', items: { type: 'string' } }, typecheck_and_tests_passed: { type: 'boolean' }, ailog_entries_added: { type: 'number' }, notes: { type: 'string' } }, required: ['commits', 'files', 'tests_added', 'typecheck_and_tests_passed', 'ailog_entries_added', 'notes'] }
const VERDICT = { type: 'object', properties: { passed: { type: 'boolean' }, blocking: { type: 'array', items: { type: 'object', properties: { file: { type: 'string' }, problem: { type: 'string' }, required_fix: { type: 'string' } }, required: ['file', 'problem', 'required_fix'] } }, minor: { type: 'array', items: { type: 'string' } }, evidence: { type: 'string' } }, required: ['passed', 'blocking', 'minor', 'evidence'] }

const UNITS = (args.units||[]).map(u => ({ key: u.key, spec: u.spec.replaceAll("{DESIGN}", DESIGN).replaceAll("{REPO}", REPO) }))

const LENSES = [
  { id: 'spec', model: REVIEW_MODEL, effort: 'high', prompt: (u, s) => `Adversarial reviewer, lens = SPEC ADHERENCE. Unit: ${u.key}. Implementer summary: ${JSON.stringify(s)}. In ${REPO}, read the commit(s) (git show) and the design sections this unit cites:\n${u.spec}\nAlso read ${REPO}/CLAUDE.md. Try to REFUTE that the code matches the design: wrong path/name/shape versus 04 and 03 §Module layout, a cited rule not implemented, derived values recomputed in SQL instead of using stored columns or DEFINITIONS fragments (D-46), a number that disagrees with 02 §Counts, browser-side normalization, scope beyond the unit. Verify by reading files, not by trusting the summary. Default to passed=false on any deviation that would change behaviour or an audit answer.` },
  // B1 (20 §4, 09 D-74): the process-rules lens checks mechanical facts, so it runs on Sonnet at medium effort.
  { id: 'rules', model: 'sonnet', effort: 'medium', prompt: (u, s) => `Adversarial reviewer, lens = PROCESS RULES. Unit: ${u.key}. Implementer summary: ${JSON.stringify(s)}. In ${REPO}, read CLAUDE.md, 09 D-11 and D-47 in ${DESIGN}/09-decision-log.md, and the commit(s) (git show, git log -3 --format=full). Try to REFUTE compliance: invented business values in tests (inputs derived by editing/removing parts of real rows, injection probe strings, and RFC 3849 documentation IPs are allowed); a second email normalization (toLowerCase on an email outside shared/normalize.ts, LOWER( in SQL, or any normalization in src/); TODO/FIXME/stub/hardcoded value; silent catch blocks or retries; any secret value or .dev.vars content in the diff, logs, README or notes; the commit message missing the design-section body or the trailer line ${TRAILER} (a model name or session link in the trailer is also a finding); files touched outside the unit's list without an explanation in notes; an ai-log entry that looks invented or a visible mistake not logged. Run \`git status --porcelain\` — uncommitted changes are blocking. Default to passed=false on any hit.` },
  { id: 'tests', model: REVIEW_MODEL, effort: 'high', prompt: (u, s) => `Adversarial reviewer, lens = TESTS AND BEHAVIOUR. Unit: ${u.key}. Implementer summary: ${JSON.stringify(s)}. In ${REPO}: run \`npm run typecheck && npm test && npm run build\` yourself once, at the end, and paste only the last 40 lines of each gate in evidence. Read the new/changed test files and ${DESIGN}/08-test-plan.md rows for the test IDs this unit must cover:\n${u.spec}\nTry to REFUTE that the tests prove the spec: a required test ID missing; a tautological assertion; an expected number not equal to ${DESIGN}/02-data-rules.md §Counts; a test that still passes under a plausible mutation (reason concretely about two mutations per test, e.g. default status dropped, never-openers excluded, export columns reordered, an unauthenticated POST slipping through). For the UI unit, instead smoke-test the dev server with curl as the spec describes and confirm the build output exists. For the deploy unit, curl the live /health yourself and confirm no secret appears in any committed file (git grep the first 6 characters of each .dev.vars value WITHOUT printing them). Run mutation probes ONLY in a separate git worktree (git worktree add /tmp/u-probe HEAD; copy .dev.vars there for the run; remove the worktree after), and run each probe with \`npx vitest run test/<file>.test.ts\` for the test that must kill it, not the full suite (B2, 20 §4). Default to passed=false on a missing ID, a wrong number, or a tautology.` },
]

// B3 (20 §4, 09 D-74): on rounds >= 1 a lens re-checks the fix against its own prior verdict instead of
// re-reading the whole unit; all three lenses still run every round.
const rescope = (round, fixCommits, prior) => `\n\nRE-VERIFY ROUND ${round}. The fixer committed: ${fixCommits.join(', ') || '(no commit listed: run git log -5 and find them)'}. Read \`git show\` of exactly those commits and list the files they touched. Your previous verdict was: ${JSON.stringify(prior)}. Re-run your FULL checklist on every touched file; re-confirm every item of your previous verdict line by line (blocking and minor); re-check every blocking item you raised and say whether it is fixed. Files the fix did not touch keep your earlier verdict: do not re-read them unless a touched file depends on them.`

const results = []
for (const u of UNITS) {
  phase(u.key)
  log(`${u.key}: implementing on ${MODEL}`)
  let summary = await agent(`${COMMON}\n\n${u.spec}`, { label: `implement:${u.key}`, phase: u.key, schema: SUMMARY, model: MODEL, effort: 'high' })
  if (!summary) { results.push({ unit: u.key, status: 'implementer_failed' }); break }
  let round = 0, verdicts, fixCommits = []
  const prior = {}
  while (true) {
    // Reviewers run one at a time to avoid bursting the throttled Opus endpoint.
    verdicts = []
    for (const l of LENSES) {
      const scoped = round > 0 && prior[l.id] ? rescope(round, fixCommits, prior[l.id]) : ''
      const v = await agent(l.prompt(u, summary) + scoped, { label: `verify:${l.id}:${u.key}${round ? `:r${round}` : ''}`, phase: u.key, schema: VERDICT, model: l.model, effort: l.effort })
      if (v) { verdicts.push(v); prior[l.id] = v }
    }
    const blocking = verdicts.flatMap(v => v.blocking || [])
    log(`${u.key}: round ${round} — ${verdicts.length} verdicts, ${blocking.length} blocking`)
    if (blocking.length === 0 || round >= 2) break
    round++
    const fix = await agent(`${COMMON}\n\n${u.spec}\n\nYour predecessor implemented this unit (summary: ${JSON.stringify(summary)}). Adversarial reviewers found these BLOCKING problems:\n${JSON.stringify(blocking, null, 2)}\nMinor notes (fix if cheap): ${JSON.stringify(verdicts.flatMap(v => v.minor || []))}\nFix every blocking item for real — but first verify each claim against the code and the design docs (09 D-11/D-47 included); if a claim is wrong or stricter than the design, say so in notes with evidence instead of changing code. Run typecheck, tests and build. Commit fixes as a new commit (prefix fix:), log any genuine AI mistake in docs/ai-log.md.`, { label: `fix:${u.key}:r${round}`, phase: u.key, schema: SUMMARY, model: MODEL, effort: 'high' })
    if (!fix) break
    fixCommits = fix.commits || []
    summary = { ...fix, commits: [...(summary.commits || []), ...(fix.commits || [])], notes: `${summary.notes}\n--- fix round ${round}: ${fix.notes}` }
  }
  const blocking = verdicts.flatMap(v => v.blocking || [])
  results.push({ unit: u.key, status: blocking.length ? 'blocked' : 'verified', commits: summary.commits, tests: summary.tests_added, notes: summary.notes, blocking, minor: verdicts.flatMap(v => v.minor || []) })
  if (blocking.length) { log(`${u.key}: still blocked after fixes — stopping for the operator`); break }
}
return results