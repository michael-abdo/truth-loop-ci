export const meta = {
  name: "execute-against-handoff",
  description: "Execution loop against locked tests from a truth-telling handoff: per unit implement, hash-guard the tests, three adversarial lenses (spec, rules, tests), up to two fix rounds",
  phases: [],
}

// args: { repo, handoff, check_script, units:[{key, spec, files?, test_ids}], legacy_handoff?, model?, reviewModel?, trailer?, build_commands?, blind_lens? }
if (!args || !args.repo || !args.handoff || !args.check_script || !Array.isArray(args.units) || !args.units.length)
  throw new Error("execute needs args {repo, handoff (path relative to repo or absolute), check_script (abs path to check_handoff.py), units:[{key,spec,test_ids}]}")
const REPO = args.repo
const HANDOFF = args.handoff
const MODEL = args.model || "sonnet" // builders and fixers
const REVIEW_MODEL = args.reviewModel || "opus" // spec + tests lenses
const TRAILER = args.trailer || ""
const GATES = args.build_commands || "the repo's typecheck, test and build commands (find them in CLAUDE.md / package.json / Makefile / pyproject)"
const MAX_FIX_ROUNDS = 2
for (const u of args.units) if (!u.key || !u.spec || !Array.isArray(u.test_ids) || !u.test_ids.length) throw new Error(`unit ${u.key}: needs key, spec and a non-empty test_ids list`)
if (args.legacy_handoff !== undefined && args.legacy_handoff !== true && args.legacy_handoff !== false) throw new Error("execute: legacy_handoff must be true or false")
const LEGACY = args.legacy_handoff === true
if (args.blind_lens !== undefined && args.blind_lens !== true && args.blind_lens !== false) throw new Error("execute: blind_lens must be true or false")
const BLIND = args.blind_lens === true

// Units run in order and the handoff's test command runs every test id, so while unit i runs the ids that only later
// units list read red by design. LATER[i] = those ids, by position in args.units, each once in first-seen order; an id
// that unit i or an earlier unit lists stays must-be-green and never joins. An empty list prints no rule line at all.
const UNIT_IDS = args.units.map((u) => u.test_ids)
const LATER = UNIT_IDS.map((_, i) => {
  const held = new Set(UNIT_IDS.slice(0, i + 1).flat()), out = []
  for (const ids of UNIT_IDS.slice(i + 1)) for (const id of ids) if (!held.has(id)) { held.add(id); out.push(id) }
  return out
})
const laterRule = (i) => (LATER[i].length ? `\nLater units: these test ids belong to units that run after this one, so they may read red now: ${JSON.stringify(LATER[i])}. Neither fix them nor block on them. Every test id of this unit and of every earlier unit must stay green.` : '')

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
const RELAY = { type: 'object', properties: { commit: { type: ['string', 'null'] }, path: { type: ['string', 'null'] }, worktree: { type: ['string', 'null'] }, index: { type: ['string', 'null'] }, head: { type: ['string', 'null'] }, descends: { type: ['boolean', 'null'] }, version: { type: ['integer', 'null'] }, check_exit: { type: ['integer', 'null'] }, check: { type: ['object', 'null'] }, process_exit: { type: 'integer' } }, required: ['process_exit'] }

// The anchor program: it only reads (git with replace refs off, the three copies of the handoff, the check script run
// isolated) and prints one JSON line. A workflow script has no file, process or hash call, so a mechanical relay runs it.
const ANCHOR_PY = String.raw`import hashlib, json, os, re, subprocess, sys

if len(sys.argv) != 6:
    sys.exit(2)
REPO, H, CHECK, C, Q = sys.argv[1:]
ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def run(argv, limit, cwd=None):
    try:
        return subprocess.run(argv, cwd=cwd, env=ENV, stdin=subprocess.DEVNULL, capture_output=True, timeout=limit)
    except (OSError, subprocess.SubprocessError):
        return None


def git(*argv, opts=()):
    return run(["git", "--no-replace-objects", *opts, "-C", REPO, *argv], 120)


def digest(data):
    return None if data is None else hashlib.sha256(data).hexdigest()


def blob(spec):
    p = git("cat-file", "blob", spec)
    return p.stdout if p is not None and p.returncode == 0 else None


def version_of(data):
    try:
        doc = json.loads(data.decode("utf-8"))
    except (ValueError, RecursionError):
        return None
    if not isinstance(doc, dict):
        return None
    v = doc.get("version", 1)
    return v if type(v) is int and v in (1, 2) else None


commit = None
p = git("rev-parse", "--verify", "--quiet", "HEAD^{commit}")
if p is not None and p.returncode == 0:
    text = p.stdout.decode("ascii", "replace")
    text = text[:-1] if text.endswith("\n") else text
    commit = text if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", text) else None

path = None
if Q != "-":
    path = Q
else:
    p = git("ls-files", "--sparse", "-z", "--full-name", "--error-unmatch", "--", H, opts=("--literal-pathspecs",))
    if p is not None and p.returncode == 0 and p.stdout.endswith(b"\0"):
        entries = p.stdout[:-1].split(b"\0")
        if len(entries) == 1 and entries[0]:
            try:
                path = entries[0].decode("utf-8")
            except UnicodeDecodeError:
                path = None

try:
    with open(os.path.join(REPO, H), "rb") as f:
        wt = f.read()
except OSError:
    wt = None
idx = blob(":0:" + path) if path else None
hd = blob("HEAD:" + path) if path else None

descends = None
if C != "-":
    p = git("merge-base", "--is-ancestor", C, "HEAD")
    if p is not None:
        descends = True if p.returncode == 0 else (False if p.returncode == 1 else None)

check_exit = check = None
p = run([sys.executable, "-I", CHECK, H, "--root", REPO], 300, cwd=REPO)
if p is not None:
    check_exit = p.returncode
    try:
        out = p.stdout.decode("utf-8")
        if out.endswith("\n") and out.count("\n") == 1:
            obj = json.loads(out)
            check = obj if isinstance(obj, dict) else None
    except (ValueError, RecursionError):
        check = None

print(json.dumps({
    "commit": commit,
    "path": path,
    "worktree": digest(wt),
    "index": digest(idx),
    "head": digest(hd),
    "descends": descends,
    "version": None if wt is None else version_of(wt),
    "check_exit": check_exit,
    "check": check,
}))`

// One relay: a mechanical command whose answer the script judges itself. The relay is told to repair nothing.
const relayPrompt = (c, q) => `Mechanical task. Run exactly the command below in one shell call and nothing else. Do not fix anything, do not retry, do not edit any file, do not run git checkout. Your answer is the JSON object the command printed, key by key as printed, plus process_exit = the exit code you saw. If it printed no JSON object, answer with process_exit alone.\n\ncd ${REPO} && python3 -I - ${REPO} ${HANDOFF} ${args.check_script} ${c} ${q} <<'PY'\n${ANCHOR_PY}\nPY`

const isObj = (v) => v !== null && typeof v === 'object' && !Array.isArray(v)
const hasKey = (o, k) => Object.prototype.hasOwnProperty.call(o, k)
const hexOrNull = (v, re) => v === null || (typeof v === 'string' && re.test(v))
const SHA_RE = /^[0-9a-f]{64}$/
const COMMIT_RE = /^(?:[0-9a-f]{40}|[0-9a-f]{64})$/
const RELAY_KEYS = ['commit', 'path', 'worktree', 'index', 'head', 'descends', 'version', 'check_exit', 'check']
// 0.3 item 1: an answer that is no object, did not exit 0, or carries a key of the wrong shape counts as no answer.
function wellFormed(a) {
  if (!isObj(a) || a.process_exit !== 0) return false
  for (const k of RELAY_KEYS) if (!hasKey(a, k)) return false
  return hexOrNull(a.commit, COMMIT_RE) && (a.path === null || (typeof a.path === 'string' && a.path.length > 0)) &&
    hexOrNull(a.worktree, SHA_RE) && hexOrNull(a.index, SHA_RE) && hexOrNull(a.head, SHA_RE) &&
    (a.descends === null || typeof a.descends === 'boolean') && (a.version === null || a.version === 1 || a.version === 2) &&
    (a.check_exit === null || (typeof a.check_exit === 'number' && Number.isInteger(a.check_exit))) && (a.check === null || isObj(a.check))
}
const checkFailed = (a) => a.check_exit !== 0 || a.check === null || a.check.ok !== true
const markerFor = (version) => (version === 2 ? 'ok' : 'unlocked')

// 0.3: the anchor or a refusal code (the first item that holds), checked on the start relay's answer.
function startRefusal(a) {
  if (!wellFormed(a)) return 'no_answer'
  if (a.commit === null) return 'no_head'
  if (a.path === null) return 'handoff_untracked'
  if (a.worktree === null || a.index === null || a.head === null) return 'handoff_missing'
  if (a.worktree !== a.index || a.index !== a.head) return 'handoff_dirty'
  if (a.version === null) return 'bad_version'
  if (a.version === 1 && !LEGACY) return 'legacy_handoff'
  if (a.version === 2 && LEGACY) return 'legacy_flag_on_v2'
  if (checkFailed(a)) return 'check_failed'
  if (a.check.fixtures !== markerFor(a.version)) return 'fixtures_marker'
  return null
}

const startAnswer = await agent(relayPrompt('-', '-'), { label: 'anchor:start', schema: RELAY, model: 'sonnet', effort: 'low' })
const refusal = startRefusal(startAnswer)
if (refusal) throw new Error(`execute: handoff anchor refused: ${refusal}`)
const ANCHOR = { commit: startAnswer.commit, path: startAnswer.path, sha256: startAnswer.worktree, version: startAnswer.version }
const FIXTURES = ANCHOR.version === 2 ? 'locked' : 'unlocked'
const anchored = () => ({ anchor: { ...ANCHOR }, fixtures: FIXTURES })
log(`handoff anchored: ${ANCHOR.path} at ${ANCHOR.commit}${ANCHOR.version === 1 ? ' (legacy handoff, fixtures unlocked)' : ''}`)

// Blind lens (opt-in): one relay reads the handoff's authored_by from the anchored commit, and the fourth lens runs on a
// model that no test author names. The program only reads: it prints one JSON line and writes nothing.
const AUTHORS_SCHEMA = { type: 'object', properties: { authored_by: { type: ['object', 'null'] }, process_exit: { type: 'integer' } }, required: ['process_exit'] }
const AUTHORS_PY = `import json, os, subprocess, sys

ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
authored = None
try:
    p = subprocess.run(["git", "--no-replace-objects", "show", sys.argv[1] + ":" + sys.argv[2]], env=ENV, stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
    if p.returncode == 0:
        doc = json.loads(p.stdout.decode("utf-8"))
        if isinstance(doc, dict) and isinstance(doc.get("authored_by"), dict):
            authored = doc["authored_by"]
except (OSError, subprocess.SubprocessError, ValueError, RecursionError):
    authored = None
print(json.dumps({"authored_by": authored}))`
const BLIND_CANDIDATES = ['opus', 'fable', 'sonnet']
let BLIND_MODEL = null
if (BLIND) {
  const a = await agent(`${relayPrompt('-', '-').split('\n\ncd ')[0]}\n\ncd ${REPO} && python3 -I - ${ANCHOR.commit} ${ANCHOR.path} <<'PY'\n${AUTHORS_PY}\nPY`, { label: 'blind:authors', schema: AUTHORS_SCHEMA, model: 'sonnet', effort: 'low' })
  if (!isObj(a) || a.process_exit !== 0 || !hasKey(a, 'authored_by')) throw new Error('execute: blind lens refused: no_answer')
  const authored = a.authored_by
  if (!isObj(authored) || typeof authored.tests !== 'string' || !/\S/.test(authored.tests)) throw new Error('execute: blind lens refused: no_authors')
  // Every string value except claims and review names a test author; a part matches a candidate when either holds the other.
  const taken = []
  for (const k of Object.keys(authored)) {
    if (k === 'claims' || k === 'review' || typeof authored[k] !== 'string') continue
    for (const part of authored[k].toLowerCase().split(/[^a-z0-9._-]/)) if (part) taken.push(part)
  }
  BLIND_MODEL = BLIND_CANDIDATES.find((c) => !taken.some((part) => part.includes(c) || c.includes(part))) || null
  if (BLIND_MODEL === null) throw new Error('execute: blind lens refused: no_model')
  log(`blind lens on ${BLIND_MODEL}`)
}

// The tamper guard (0.4): a mechanical run of the anchor program, judged here. Fails closed, first item that holds names the reason.
async function guard(u, tag) {
  if (!ANCHOR) return { ok: false, detail: { reason: 'no_anchor', answer: null } }
  const a = await agent(relayPrompt(ANCHOR.commit, ANCHOR.path), { label: `guard:${tag}:${u.key}`, phase: u.key, schema: RELAY, model: 'sonnet', effort: 'low' })
  const fail = (reason, where) => ({ ok: false, detail: where ? { reason, where, answer: a === undefined ? null : a } : { reason, answer: a === undefined ? null : a } })
  if (!wellFormed(a) || a.path !== ANCHOR.path) return fail('no_answer')
  const where = ['worktree', 'index', 'head'].filter((k) => a[k] !== ANCHOR.sha256)
  if (where.length) return fail(where.some((k) => a[k] === null) ? 'handoff_missing' : 'handoff_changed', where)
  if (a.descends !== true) return fail('history')
  if (checkFailed(a)) return fail('check_failed')
  if (a.check.fixtures !== markerFor(ANCHOR.version)) return fail('fixtures_marker')
  return { ok: true }
}

const LENSES = [
  { id: 'spec', model: REVIEW_MODEL, effort: 'high', prompt: (u, s) => `Adversarial reviewer, lens = SPEC ADHERENCE. Unit: ${u.key}. Implementer summary: ${JSON.stringify(s)}. In ${REPO}, read the commit(s) (git show), the handoff ${HANDOFF}, and its claims doc (claims_path at claims_commit_sha), and the unit spec:\n${u.spec}\nTry to REFUTE that the code satisfies the cited claims: a claim not implemented, behavior that goes beyond the unit (scope creep), code that special-cases test inputs or fixtures to look green, numbers that disagree with the data rules. Verify by reading files, not by trusting the summary. Default to passed=false on any deviation that would change behaviour.` },
  { id: 'rules', model: 'sonnet', effort: 'medium', prompt: (u, s) => `Adversarial reviewer, lens = PROCESS RULES. Unit: ${u.key}. Implementer summary: ${JSON.stringify(s)}. In ${REPO}, read CLAUDE.md files and the commit(s) (git show, git log -3 --format=full). Try to REFUTE compliance: invented business data; TODO/FIXME/stubs; silent catch blocks or retries that hide failure; any secret or .env content in the diff, logs or notes; files touched outside the unit's list without a reason in notes; any edit to a handoff test file (run \`git diff --stat <base>..HEAD -- <each test file>\`); commit shape${TRAILER ? ` and the trailer ${TRAILER}` : ''}; any email-sending call or outward message; a push. Run \`git status --porcelain\`: uncommitted changes are blocking. Default to passed=false on any hit.` },
  { id: 'tests', model: REVIEW_MODEL, effort: 'high', prompt: (u, s) => `Adversarial reviewer, lens = TESTS AND BEHAVIOUR. Unit: ${u.key}. Implementer summary: ${JSON.stringify(s)}. In ${REPO}: read ${HANDOFF}, run its test_command yourself once, and confirm EVERY one of these test ids is green: ${JSON.stringify(u.test_ids)}. Also run ${GATES}; paste only the last 40 lines of each in evidence. The tests are locked; do not edit them. Try to REFUTE that the code earns the green: hard-coded returns keyed on fixture values, tests passing for the wrong reason, a test id absent from the run output (counts as NOT green). Reason concretely about two plausible mutations per test id and run them ONLY in a separate git worktree (git worktree add <tmp> HEAD; run only the affected test file; remove the worktree after). A mutation that leaves its test green is blocking. Default to passed=false on a non-green id or a surviving mutation.` },
]

const rescope = (round, fixCommits, prior) => `\n\nRE-VERIFY ROUND ${round}. The fixer committed: ${fixCommits.join(', ') || '(none listed: run git log -5)'}. Read \`git show\` of exactly those commits. Your previous verdict was: ${JSON.stringify(prior)}. Re-run your FULL checklist on every touched file, re-check each blocking item you raised, and say whether it is fixed. Untouched files keep your earlier verdict.`

const BLIND_SCHEMA = { type: 'object', properties: { findings: { type: 'array', items: { type: 'object', properties: { tag: { type: 'string', enum: ['FAIL-OPEN', 'FAIL-CLOSED', 'GAP'] }, file: { type: 'string' }, problem: { type: 'string' }, required_fix: { type: 'string' } }, required: ['tag', 'file', 'problem', 'required_fix'] } }, evidence: { type: 'string' } }, required: ['findings', 'evidence'] }
const BLIND_TAGS = BLIND_SCHEMA.properties.findings.items.properties.tag.enum
const blindPrompt = (u, s) => `Adversarial reviewer, lens = BLIND SPEC. Unit: ${u.key}. Implementer summary: ${JSON.stringify(s)}. In ${REPO}, read the handoff ${HANDOFF} only for its claims_path and claims_commit_sha, then that claims doc as of that commit (git show, read by line range) and the unit spec:
${u.spec}
Then read the unit's commit(s) (git show). Until your findings sit in a scratch file in a fresh temp folder outside the repo, do NOT open, grep or run any test file, fixture or known-bad file, nor any file the handoff lists in test_files; name that scratch file in evidence. Probe the build with stubs and inputs of your own, written in that temp folder only. Judge only what the unit spec and the claims it cites name; behaviour that only later units build is no finding. Tag each finding FAIL-OPEN (the build lets through, passes, skips or records something the claims forbid), FAIL-CLOSED (the build refuses or blocks something the claims allow) or GAP (the claims leave the case open). When unsure between FAIL-OPEN and another tag, use FAIL-OPEN.`
// One bad entry spoils the whole answer; an answer in the old verdict shape (no findings list) never reads as a pass.
const blindReadable = (v) => isObj(v) && Array.isArray(v.findings) && v.findings.every((f) => isObj(f) && BLIND_TAGS.includes(f.tag) && typeof f.file === 'string' && typeof f.problem === 'string' && typeof f.required_fix === 'string')
function blindVerdict(v) {
  if (v === null || v === undefined || !blindReadable(v)) {
    const problem = v === null || v === undefined ? 'blind reviewer returned nothing' : 'blind reviewer answer unreadable'
    return { passed: false, blocking: [{ file: '-', problem, required_fix: 're-run the lens' }], minor: [], evidence: '' }
  }
  const blocking = v.findings.filter((f) => f.tag === 'FAIL-OPEN').map((f) => ({ file: f.file, problem: 'FAIL-OPEN: ' + f.problem, required_fix: f.required_fix }))
  return { passed: blocking.length === 0, blocking, minor: v.findings.filter((f) => f.tag !== 'FAIL-OPEN').map((f) => `${f.tag}: ${f.file}: ${f.problem}`), evidence: '' }
}

const results = []
for (let i = 0; i < args.units.length; i++) {
  const u = args.units[i]
  const later = laterRule(i)
  phase(u.key)
  log(`${u.key}: implementing on ${MODEL}`)
  let summary = await agent(`${COMMON}\n\nUNIT ${u.key}\n${u.spec}\nTest ids that must be green: ${JSON.stringify(u.test_ids)}${later}`, { label: `implement:${u.key}`, phase: u.key, schema: SUMMARY, model: MODEL, effort: 'high' })
  let g = await guard(u, 'impl')
  if (!g.ok) { results.push({ unit: u.key, status: 'failed_test_tamper', guard: g.detail, commits: summary ? summary.commits : [], ...anchored() }); log(`${u.key}: TEST FILES CHANGED — unit failed`); break }
  if (!summary) { results.push({ unit: u.key, status: 'implementer_failed', ...anchored() }); break }

  let round = 0, verdicts, fixCommits = [], tamper = null
  const prior = {}
  while (true) {
    verdicts = []
    // the lenses only read (the tests lens mutates in its own temp worktree), so they run at once; verdict order stays LENSES order
    const lensResults = await Promise.all(LENSES.map(l => {
      const scoped = round > 0 && prior[l.id] ? rescope(round, fixCommits, prior[l.id]) : ''
      return agent(l.prompt(u, summary) + later + scoped, { label: `verify:${l.id}:${u.key}${round ? `:r${round}` : ''}`, phase: u.key, schema: VERDICT, model: l.model, effort: l.effort }).catch(() => null)
    }))
    LENSES.forEach((l, i) => {
      const v = lensResults[i]
      verdicts.push(v || { passed: false, blocking: [{ file: '-', problem: `${l.id} reviewer returned nothing`, required_fix: 're-run the lens' }], minor: [], evidence: '' }) // fail closed
      if (v) prior[l.id] = v
    })
    if (BLIND) {
      const scoped = round > 0 && prior.blind !== undefined ? rescope(round, fixCommits, prior.blind) : ''
      const v = await agent(blindPrompt(u, summary) + later + scoped, { label: `verify:blind:${u.key}${round ? `:r${round}` : ''}`, phase: u.key, schema: BLIND_SCHEMA, model: BLIND_MODEL, effort: 'high' })
      verdicts.push(blindVerdict(v))
      if (v !== null && v !== undefined) prior.blind = v
    }
    const blocking = verdicts.flatMap(v => v.blocking || [])
    log(`${u.key}: round ${round} — ${verdicts.length} verdicts, ${blocking.length} blocking`)
    if (blocking.length === 0 || round >= MAX_FIX_ROUNDS) break
    round++
    const fix = await agent(`${COMMON}\n\nUNIT ${u.key}\n${u.spec}\nTest ids that must be green: ${JSON.stringify(u.test_ids)}\n\nYour predecessor implemented this unit (summary: ${JSON.stringify(summary)}). Adversarial reviewers found these BLOCKING problems:\n${JSON.stringify(blocking, null, 2)}\nMinor notes (fix if cheap): ${JSON.stringify(verdicts.flatMap(v => v.minor || []))}\nVerify each claim against the code first; if a finding is wrong or asks you to touch a locked test, say so in notes with evidence instead. Fix real problems in CODE ONLY, run the test command and gates, commit as a new commit.${later}`, { label: `fix:${u.key}:r${round}`, phase: u.key, schema: SUMMARY, model: MODEL, effort: 'high' })
    if (fix) {
      fixCommits = fix.commits || []
      summary = { ...fix, commits: [...(summary.commits || []), ...(fix.commits || [])], notes: `${summary.notes}\n--- fix round ${round}: ${fix.notes}` }
    }
    g = await guard(u, `fix${round}`)
    if (!g.ok) { tamper = g.detail; break }
    if (!fix) break
  }
  if (tamper) { results.push({ unit: u.key, status: 'failed_test_tamper', guard: tamper, commits: summary.commits, ...anchored() }); log(`${u.key}: TEST FILES CHANGED by fixer — unit failed`); break }
  const blocking = verdicts.flatMap(v => v.blocking || [])
  results.push({ unit: u.key, status: blocking.length ? 'blocked' : 'verified', commits: summary.commits, notes: summary.notes, blocking, minor: verdicts.flatMap(v => v.minor || []), ...anchored() })
  if (blocking.length) { log(`${u.key}: still blocked after ${MAX_FIX_ROUNDS} fix rounds — stopping for the orchestrator`); break }
}
return results
