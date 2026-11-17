# Loop glue — claims (truth-loop v2, build step 7, after slice 2)

> source: ../../skills/truth-telling/references/TRUTH-TELLING-DESIGN.md sha256:7b77eef2d8a768f636027a2ac8467ae8ec55a081001638f1c82b9470f78b5196
> source: handoff-anchor-claims.md sha256:22fe5cd1b4b13c0009c2da5bd27b4d509f009bbcb2fbcee28307621dbb1a9789
> source: truth-phases-claims.md sha256:4e3ed42e7b326a2e2336f981e23e44105fcd3528f5412d59aa441819f1a5b608
> source: ../../skills/truth-telling/scripts/claims_check.py sha256:e660de6d462a9e0909115b7cc8baa6c20485e51f54e6ed3714ed2aa73a29861b
> source: ../../skills/truth-telling/scripts/write_handoff.py sha256:37ecca80bd84c5973dd12c182cedb0230bd07e31c8e81ceae42662a88ffa5035
> source: ../../skills/execute/scripts/check_handoff.py sha256:b25d071fed81bbf29fb3f151201ebe65579f5672262d131d2548ff22e1ff74fe

Written against the change request below (frozen here: it has no file of its own), the doctrine (the Loop; §2.2;
§2.7 T1–T3, T8, T10, T13, T14, T16; R1–R18; §4 rows 3, 5, 10, 26, 28, 30, 31), C-HAN-09 of handoff-anchor-claims.md,
C-TRUTH-32 and C-TRUTH-34 of truth-phases-claims.md, and three tools this build keeps byte for byte. All six carry a
pin: an edit to one reads `source_drift`, and these claims get read again against it.

**The change request, frozen (2026-11-16).** During build step 7 slice 2 the orchestrator ran hand-patched copies of
both workflows (PIPELINE.md step 7: "Loop glue still in a run copy, not in the plugin"). This build moves the generic
part of each patch into the plugin, as optional behaviour whose absence keeps today's behaviour byte for byte. Two
workflow files change, EX = `skills/execute/scripts/execute.workflow.js` and TL =
`skills/truth-telling/scripts/truth-loop.workflow.js` (the version that also serves as the pipeline's truth child,
R-TRUTH-12), plus the args lines of the two SKILL.md files; nothing else.
1. **EX: later units' ids count as expected red.** Units run in order and the handoff's test_command runs every test,
   so while unit i runs, the ids of units i+1… read red by design. Today the implementer rule ("Done means EVERY test
   id listed for your unit is green") and the three lens prompts (spec, rules, tests) treat any red id as a defect, so
   an earlier unit reads blocked on a later unit's ids. New rule: for unit i, the ids of every later unit (from
   args.units, in order) may read red; the implementer and every lens neither fix nor block on them; the unit's own
   ids and every earlier unit's ids must stay green. When no unit follows (one unit, or the last unit), every prompt
   stays today's text byte for byte. Statuses stay exactly implementer_failed, failed_test_tamper, blocked, verified;
   labels, their order and every refusal text stay today's (C-HAN-09). No new status, no orchestrator override.
2. **TL `units_regression_files`** (default none): repo-relative test files that cite another claims family (for
   example earlier slices' tests the lanes run beside their own). Each drops out of the test files the workflow hands
   to claims_check (map, spec check) and out of the handoff's test files on the branch that takes no test_command.
   Absent or empty: everything stays today's.
3. **TL `review_resume`** (default false): a lane reviewer died mid-review (a usage limit, say), so its worktree and
   branch exist. With true, the lane review prompt tells the reviewer: do not recreate or reset the worktree or
   branch; read its commits and diff first; keep good commits; finish and commit good edits; restore the rest with
   `git checkout -- <file>` (never stash); then finish the whole review. Absent or false: today's line byte for byte.
4. **TL `kill_sha`, `kill_note`** (default none): after a judge round's survivors got kill rows merged into the review
   branch, the orchestrator re-runs the loop from the review step. kill_sha = that merge head: the handoff's claims
   commit pins it (review.sha takes kill_sha), and a KILL line naming kill_sha, then kill_note, rides at the end of
   four prompts (the final claims_check prompt, the spec-check prompt, the re-check prompt, the equivalents-judge
   prompt) so the workflow cache misses on purpose and the re-run judges the new tree live. The KILL line sits after
   any carried-names text the child already appends (C-TRUTH-32's order). A kill_sha that is not 7 to 40 lowercase
   hex, or a kill_note without kill_sha, throws before any agent. Absent: every prompt and the claims commit stay
   today's.

Tripwires after the build: C-TRUTH-34, C-HAN-09 and every existing test of both files. Never port: a pasted copy of a
run's args, any project's slug, paths, claim ids or run ids, the text of any kill note, a fifth execute status. The
judge rules (per-lane coverage, round cap, FAIL-OPEN / FAIL-CLOSED tag, the owner route) stay out of this build.

**Today** = base `09ee981b3116bc5b6eb94227a89be8586c3dd5c4` of `truth-loop/v2`. Under change, named, not pinned: EX
(240 lines, sha256 `20a00d881b2224b660c876cc6be643f83e802c75e961c15a783069d76b3a8878`), TL (581 lines,
`c4fc69e97b61b1728b35235d810b123bcbc5c1d870ea319cbc129b0307e19a3b`), `skills/execute/SKILL.md`
(`65d6224baff16f6321ffb3b17ca3af884155c560d830dd989a23f607a6f387d9`) and `skills/truth-telling/SKILL.md`
(`5621ebfe8c6c924c1fc4f7a0ab2672576d67e97efde3d4e00e163c58084c81c7`). Seen 2026-11-16 on scratch runs under the house
stubs (§0.3): today's TL gives the same record with or without the four new args in plain, gate, test_command and
lane mode (10, 15, 10 and 13 calls); today's EX with three units sends unit 1's ten builder, fixer and lens prompts no
id of units 2 and 3.

Paths start at the plugin root unless they start with `plugins/`. Row names (`01a`) stay stable. Examples use
invented names (`acme`, `lane-a`, `tests/test_old.py`; models `model-c`, `model-t`, `model-r`). The claims_check id
pattern: `C-GLUE-[0-9]+`.

---

## 0 · Shared definitions (every claim uses these words with exactly these meanings)

### 0.1 Words
- **EX₀, TL₀** (today's text): the file at the base commit, read by `git show 09ee981b…:<path>`; the test checks the
  full sha256 above on what git prints before it uses the text. **EX, TL** (the build): the files beside the tests;
  an environment variable may point a test at a scratch copy (the mutation sweep; house pattern
  `TRUTH_CHILD_WORKFLOW`).
- **Record:** one stub run's output: `calls` in order, each `{label, model, effort, phase, prompt, schema}` (the
  schema's top-level keys suffice), `threw` and `threw_name`, `logs`, `returned`. **Same row:** the same args and the
  same stub answers, run once on the build and once on the base text. The base reads none of the four new args, so
  both runs may get the same args.
- **Line:** a prompt split on `\n`. **J(x):** `JSON.stringify(x)` (no spaces; a Python test writes
  `json.dumps(x, separators=(",", ":"), ensure_ascii=False)`).
- **Absent** arg: its key missing, or its value `undefined`. Any other value, `null` and `""` included, counts as
  present and must pass §0.2. **Neutral** values: `units_regression_files: []`, `review_resume: false`; kill_sha and
  kill_note have none.

**EX words.**
- u_0 … u_{n-1}: `args.units` in order. **E_i**: every id in the `test_ids` of u_0 … u_i. **L_i** (u_i's later list):
  walk u_{i+1} … u_{n-1} in order, and each unit's `test_ids` in order; keep an id when E_i lacks it and L_i does not
  hold it yet. Green wins: an id that u_i or an earlier unit lists never joins L_i.
- **The five kinds** of u_i's calls: `implement:<key>`, `fix:<key>:r<r>`, `verify:spec:<key>[:r<r>]`,
  `verify:rules:<key>[:r<r>]`, `verify:tests:<key>[:r<r>]`. **Relay calls:** `anchor:start` and every
  `guard:<tag>:<key>`.
- **RULE(L)**, exactly one line (`${…}` marks a value; every other character stays literal):
  ```text
  Later units: these test ids belong to units that run after this one, so they may read red now: ${J(L)}. Neither fix them nor block on them. Every test id of this unit and of every earlier unit must stay green.
  ```
- **Insert(T, P, X):** some index k has lines(P)[k] = X, and lines(P) without index k = lines(T). P keeps every line
  of T, unchanged and in order, and adds the one line X.

**TL words.**
- **WT(s), BR(s):** TL's own `${repo}/.claude/worktrees/truth-${slug}-${s}` and `truth/${slug}-${s}`. **TB:** the run's
  tests branch (the last word of today's lane Worktree line; `truth/<slug>-tests` in lane mode).
- **The check prompts:** calls labelled `claims-check`, `claims-check-final`, `claims-check-spec`. Each holds one
  **command line**, the line holding `claims_check.py`; its **words** = that line split on single spaces.
- **S:** the set of `units_regression_files` entries. **rel(x):** x after TL's own prefix strip (the review, tests or
  claims worktree, or the repo, each followed by `/`). **drop(X):** X without every entry x whose rel(x) ∈ S; the other
  entries keep their order and their repeats.
- **The handoff line:** the line of the `handoff` prompt that starts `cd ` and ends `<<'PY'`. Its POSIX shell words
  before `<<'PY'`: `cd`, W, `&&`, `python3`, `-`, W, **RUN**, **CFG**. RUN = the run command; CFG = the handoff config
  as JSON text. A primed name (RUN′, CFG′) means the build's value, the plain name TL₀'s value for the same row.
- **relF₀:** the files of TL₀'s `claims-check-final` command line (each `--tests` value without its `WT('review')/`
  prefix), in order: the list TL₀ hands the final claims check.
- **WTLINE_k:** TL₀'s lane line for lane k, one line:
  ```text
  Worktree: git -C ${repo} worktree add -b ${BR('review-' + k)} ${WT('review-' + k)} ${TB}
  ```
- **RESUME_k**, exactly one line:
  ```text
  Worktree (resume): ${WT('review-' + k)} on branch ${BR('review-' + k)} already exists from a review that stopped part way. Do not recreate or reset the worktree or the branch. First read its commits since ${TB} and its uncommitted diff. Keep the good commits; finish and commit the good edits; restore the rest with `git checkout -- <file>` (never stash). Then finish the whole review.
  ```
- **K** (the KILL line): `KILL ${kill_sha}` with kill_note absent; `KILL ${kill_sha} ${kill_note}` with it present
  (one space each; the note verbatim).
- **The four kill prompts:** calls labelled `claims-check-final`, `claims-check-spec`, `claims-recheck`,
  `equivalents-judge`, each fallback call of the same label included.

### 0.2 The values the new TL args accept
- `units_regression_files`: absent, or an array (empty allowed) of strings, each: not empty; no whitespace, `(` or
  `)`; not starting with `/` or `~`; equal to its POSIX normal form (`posixpath.normpath(e) == e`: no `./`, `//`,
  trailing `/` or `.` part) and holding no `..` part; a test file by TL's own rule (`(^|/)test_[^/]*\.py$` or
  `\.(test|spec)\.(ts|js)$`); never the `new_test_file` of a `test_units` entry; in lane mode (`test_units` a non-empty
  array) an element of `units_test_files`. A repeat counts once.
- `review_resume`: absent, `true` or `false`; `true` only in lane mode, and never with kill_sha present.
- `kill_sha`: absent, or a string the pattern `^[0-9a-f]{7,40}$` matches whole.
- `kill_note`: absent, or, with kill_sha present, a non-empty string holding no `\n` and no `\r`.

Every other value throws before any agent call (C-GLUE-05).

### 0.3 Stub runtimes (no real agent runs)
- **EX stub:** the house runtime of `test_handoff_anchor.py` (handoff-anchor claims 0.6): the text runs in a fresh `vm`
  context whose globals form the Workflow script API; `Date.now()`, `Math.random()` and `new Date()` throw. A row may
  answer the relay labels itself, so no repo needs to exist: `anchor:start` → `{commit: <40 hex>, path:
  "docs/x-handoff.json", worktree, index and head: one 64-hex digest, descends: null, version: 2, check_exit: 0,
  check: {ok: true, fixtures: "ok"}, process_exit: 0}`; each `guard:<tag>:<key>` → the same with descends true. A
  builder answers the stub summary or the row's answer; a lens answers PASS, BLOCK for a label in the row's block list,
  or the row's own verdict for a label it names. A test that needs more (opts in the record, a row verdict) patches the
  imported stub text at an anchor that occurs once, the way `test_truth_child_changes.py` cuts the house harness;
  never a pasted copy.
- **TL stub:** the C-stub of `test_truth_child_changes.py` (truth-phases claims 0.3): labels answered from the row (a
  re-check or judge answer chosen by model; null: that model answers nothing); lane labels (`tests:<key>`,
  `tests-merge`, `review:<key>`, `review-merge`) schema-filled unless the row names them; writer, commit and base-read
  prompts by content.

### 0.4 Evidence floor for every test
- Minimum evidence E3 + E1: the stub record from a separate `node` process (prompts give a workflow its only way out);
  SKILL.md and the added-lines rule read file bytes (E3). E4 stays out of reach here (§3): no test runs a real agent,
  so B_o for a prompt claim means the first real run that uses the arg, read by the orchestrator in its transcript.
- Oracle (R17): EX₀ and TL₀ read by `git show` and checked against the digests above (the differential); this doc's
  texts and definitions (RULE, RESUME_k, K, L_i, drop, relF₀); the args the test chose. Never the build's own output;
  never a sample the test wrote (a sample serves the mutation sweep only).
- Whole values: a row compares whole records and allows exactly the change its claim names. Every "each call
  labelled X" check first asserts that both records hold the same number of such calls, at least one, so a missing
  call never passes (T2).
- One run per case, a fresh temp folder per case; 60 s per stub run; a timeout reads red, never a retry (R13); node or
  git absent reads red, never a skip (R1).
- Red today: each test pairs a half that holds today (a byte-for-byte half) with a half that needs the build.
- Mutation proof (R18): the faults each claim names, planted in a reference build (a sample written from this doc as
  patches over the base text; test-only, never shipped; house pattern `SAMPLE_PATCHES`), and the null-target (EX₀ or
  TL₀ itself) must turn the named rows red. Null-oracle: one expected value perturbed (one word of RULE, RESUME_k or K,
  one id of L_i, one file of S) must turn its row red.

### 0.5 Today versus after
| # | Run (stub) | Today (seen 2026-11-16) | After the build |
|---|---|---|---|
| T1 | EX, units u1 [a1], u2 [b2, b1], u3 [c1] | u1's prompts hold no id of u2 or u3 | u1's five-kind prompts gain RULE([b2, b1, c1]); u2's gain RULE([c1]); u3's stay |
| T2 | EX, one unit, or the last unit | — | byte for byte EX₀ |
| T3 | TL plain, gate, test_command, lanes, each with the four new args | the same record as without them (10, 15, 10, 13 calls) | C-GLUE-06 to -10 change exactly their prompts |
| T4 | TL lanes, `units_test_files` holds tests/test_old.py, listed | the three checks get `--tests …/tests/test_old.py`; the handoff locks it | dropped from the three checks and the handoff; the lanes still run it |
| T5 | TL lanes, review_resume true | each lane prompt says `worktree add -b` | each says RESUME_k instead |
| T6 | TL, kill_sha abc1234 | claims commit = review.sha; no KILL line | claims commit abc1234; four prompts end with K |
| T7 | TL, kill_sha `"ABC"` | runs on | throws before any agent |

### 0.6 Tripwires (existing tests; they keep their own claims, and the plugin gate runs them before every commit)
- `skills/execute/scripts/test_handoff_anchor.py` (C-HAN-01…11). C-HAN-09 pins EX's labels, order, statuses, row
  keys and refusal texts; the file also reads EX's text: exactly one `String.raw` literal (ANCHOR_PY) and `meta.name`
  `execute-against-handoff`; C-HAN-01 (d): no prompt after `anchor:start` holds the anchor digest.
- `skills/execute/scripts/test_check_handoff_fixtures.py` (its guard rows run the guard command as EX runs it).
- `skills/truth-telling/scripts/test_truth_child_changes.py` (C-TRUTH-29…34; C-TRUTH-34: the child without
  `gate_scripts_dir` and `test_command` against base `b1de320`).
- `skills/truth-telling/scripts/test_write_handoff_fixtures.py` (C-HFX-11 (a) reads TL's text: one
  `const handoffCfg = {` literal holding `fixtures: FIXTURES` once, one
  `const FIXTURES = A.fixtures_dir || 'fixtures/known-bad'`, and the text `--fixtures ${wt}/${FIXTURES}` exactly
  twice).
- `skills/pipeline/scripts/test_truth_gate_loop.py` (C-TRUTH-37 runs a temp copy of TL as the child).

---

## 1 · Claims

Each claim gives its predicate, scope, evidence, rows, violation, known-bad cases (B_f), live faults (B_o) where any
exist, mutants, tautology notes and today. Coverage: backward compatibility C-GLUE-02, -03, -04 and §0.6; bad input
C-GLUE-05 (each bad value throws; none gets dropped, coerced or guessed); idempotency C-GLUE-04 (a repeat run gives the
same record, the workflow cache's key), 06f, 09d, 09i; merge-safety C-GLUE-08 (no reset, no stash, good commits kept),
C-GLUE-09 (no call up to the review's end changes, so a kill re-run replays the review and never rewrites the merged
kill rows), C-GLUE-10; audit trail: the prompts themselves (K names kill_sha and the note; RESUME_k names the worktree
and branch; each check line names exactly the files checked; CFG names the files locked and the claims commit) and
`returned.review.sha`; isolation §3; metric honesty: an empty later list prints no rule (C-GLUE-02), and a filter that
leaves no file stops the run before any claims check (06g).

#### C-GLUE-01 · An earlier unit's builder, fixer and lens prompts gain one rule line naming exactly the later units' ids

**Predicate.** For every unit u_i with L_i ≠ ∅ and every call c of u_i of the five kinds (every round, every fix):
Insert(T_c, P_c, RULE(L_i)), where T_c = EX₀'s prompt for the call with the same label in the same row and P_c = EX's.
**Scope** EX, rows with two or more units: 01a–01k, and the same Insert on every row of C-GLUE-02 and C-GLUE-03 that
runs a unit with later ids (03b–03e, 03g: the fix and re-verify prompts there carry verdicts and summaries that name
later ids, and the unit keys and args there differ from 01a's). **Evidence** E3 (the prompts).
**Rows.** Ids read `tests/test_acme.py::test_<x>`; a row names only `<x>`. Every row but 01j and 01k uses distinct unit keys;
01j and 01k repeat one (EX₀ takes a repeated key and its labels then repeat, but the stub record keeps the calls in order, so
they pair the n-th call of EX with the n-th call of EX₀, not call to call by label).
- 01a: u1 [a1], u2 [b2, b1], u3 [c1], no block → u1's implement call and three lens calls gain RULE([b2, b1, c1]);
  u2's four gain RULE([c1]); u3's stay EX₀'s (C-GLUE-02).
- 01b: 01a with block `verify:spec:u1`, `verify:spec:u1:r1`, `verify:spec:u1:r2` → all 12 u1 calls of the five kinds
  (implement, fix r1, fix r2, nine lens calls) gain RULE(L_0); u1 ends blocked; no u2 or u3 call (C-GLUE-03).
- 01c green wins: u1 [a1, s1], u2 [s1, b1], u3 [b1, a1, c1] → L_0 = [b1, c1]; L_1 = [c1]; u3 stays EX₀'s.
- 01d J: u1 [a1], u2 [`tests/test_q.py::test_x[a"b]`, `tests/test_q.py::test_y[c\d]`, `tests/test_q.py::test_ü`] →
  u1's line holds J of those three exactly (quote and backslash escaped, ü kept).
- 01e: u1 [a1], u2 [b1], u3 [c1], u4 [d1], block `verify:tests:u2` → u1's four gain RULE([b1, c1, d1]); u2's
  implement, fix r1 and six lens calls gain RULE([c1, d1]) (every later unit, not only the next); u3's gain
  RULE([d1]); u4's stay.
- 01f: 01a with args `model: "acme-small"`, `reviewModel: "acme-large"`, `trailer: "Co-authored-by: Acme Bot
  <bot@acme.test>"`, `build_commands: "make acme-check"` and block `verify:spec:u1` (round 0 only) → 21 calls; u1's
  eight and u2's four calls of the five kinds gain RULE([b2, b1, c1]) and RULE([c1]); the trailer clause, the gates text
  and every call's model stay EX₀'s, so the line stays the only change.
- 01g: u1 [a1], u2 [a10, a, a10], u3 [a, b, A10, a100] → L_0 = [a10, a, b, A10, a100] (a repeat inside u2 goes, u3's
  `a` goes, ids that prefix, contain or case-differ from each other stay apart); L_1 = [b, A10, a100]; u3's stay EX₀'s.
- 01h: u1 [a1], u2 [t001 … t120] → u1's four calls gain RULE with all 120 ids, in order (no cap on the list, no cut of
  the line); u2's stay EX₀'s.
- 01i: six units with the keys s9, s10, s2, s11, s3, s12 (the units run in array order, whatever their keys) and the ids
  [a1], [b1], [c1], [d1], [e1], [a1, b1, f1] → L_0 = [b1, c1, d1, e1, f1] (b1 keeps its first place although the last
  unit repeats it); L_1 = [c1, d1, e1, f1]; L_2 = [d1, e1, f1]; L_3 = [e1, f1]; L_4 = [f1] (the last unit's a1 and b1
  sit four and three units back and stay green); the last unit's calls stay EX₀'s.
- 01j: a repeated unit key: u1 [a1], u1 [b1], u2 [c1, a1] (EX₀ takes it: 16 calls, all three units verified) → L by
  position = [b1, c1], [c1], [] (u2's a1 sits in the first u1 too: green wins, so it stays out of both lists); the first
  u1's four calls gain RULE([b1, c1]), the second u1's four gain RULE([c1])
  (its own id b1 stays green, so never RULE([b1, c1])), u2's four stay EX₀'s; L_i goes by the position of u_i, never by
  the first unit that holds its key.
- 01k: 01j with block `verify:spec:u1` (both u1 units block once in round 0 and pass at r1; EX₀ takes it: 26 calls, all
  three units verified) → the same L by position; each u1's eight five-kind calls (implement, three lens calls, the fix
  call, three re-verify lens calls) gain the rule of its own position, so the first u1's gain RULE([b1, c1]) and the
  second u1's, its fix call included, gain RULE([c1]) (the fixer never hears that its own id b1 may stay red); u2's four
  stay EX₀'s.

**Violation.** A five-kind prompt of u_i without the line; a line whose list holds an own or earlier id (however far
back), misses a later id (however far ahead), changes the order (a repeat keeps its first place), repeats an id (also a
repeat inside one unit) or joins ids without J; a list decided by the order of the unit keys, not the order of the
units, or found by the unit key, not the position (a repeated key); an id read as text (a prefix, a part of another id, another case) so it goes or stays wrongly; a cap on the list
or a cut of the line; the line twice; a line of T_c changed or gone (also the trailer clause, the gates text or a call's
model); a verdict item, or a note of the implementer or a fixer, left out of a prompt because it names a later id.
**B_f.** Rows 01a–01k on EX₀ (the null-target: no RULE line anywhere) → red. Null-oracle: one id dropped from the
expected L_0, or one word of RULE changed, or one row dropped from (or made up in) the row list this claim's test holds,
or one swept row dropped from its sweep list → red.
**B_o.** None live (a lens makes an LLM call; no test runs one). The fault class comes from a real run: in build step 7
slice 2 the child unit read blocked only on ids of the later pipeline unit (PIPELINE.md step 7); 01a has that shape.
**Mutants.** the line in the implementer prompt only; no line in fix prompts; no line in one lens (spec, rules, tests:
three mutants); no line from round 1 on; L_i = every unit's ids; L_i = own and later ids; L_i = the next unit's ids only
(01e); L_i sorted (01a); repeats kept (01c); a repeat inside one unit kept (01g); an earlier unit's id kept when a later
unit repeats it (01c); ids matched as text: a green id found inside a longer one, a later id found inside a kept one, a
prefix match in both directions, a match without case, a new id dropped because it contains a kept id (01g); L_i capped
at 100 ids and the line cut at 2,000 characters (01h); the earlier ids reaching back one unit only, the later units
looked at three ahead only, L_i decided by the string order or the natural order of the keys, a repeat that moves to its
last place (01i); the later ids found by the unit key, not the position (01j), and in the fix prompt only (01k); ids joined with `, ` (01d); the rule written into COMMON's `Done means` line instead of beside it
(Insert fails); the line twice; the trailer clause dropped from the builder and fixer prompts or from the rules lens,
the gates text hard-coded in the builder and fixer prompts or in the tests lens (01f); a fix prompt that leaves out the
blocking items, the minor notes or the implementer's notes that name a later id, a lens prompt that leaves out the
implementer's notes that name one, and a re-verify text that leaves out the prior blocking items that name one (the
sweep on 03b).
**Tautology.** T_c comes from EX₀ by git show, never from EX, so the build cannot set its own baseline (T10). Each row
first asserts equal label lists on both sides (01b: 16 calls, 12 of the five kinds), so a missing call reads red (T2); with
equal lists, call n of EX pairs with call n of EX₀ (01j repeats a label, so a pairing by label would hold the second u1's
calls against the first's). A
"contains the ids" check would pass a line with extra or wrong ids (T3); Insert needs the exact line. L_i comes from
args, never from a lens or the builder, so nobody picks which ids may read red (T14). The sweep runs the same Insert on
the rows whose lens verdicts and summaries name later ids and whose args and unit keys differ from 01a's, so a build
that filters what the fix and re-verify prompts carry cannot hide in rows with no such verdict (T14), and a registry
check makes every row of the other two claims that runs a unit with later ids either sit in the sweep or repeat a setup
of 01a–01k (R10). Row 01f sets the four args that reach the prompts, so a hard-coded trailer clause, gates text or model
reads red (R9). The test reads this claim's row list from this section, so a row added or dropped here reads red until
the test follows (R10).
**Today.** EX₀ adds no line: 01a–01k red, and so does the sweep on 03b–03e and 03g.

#### C-GLUE-02 · With no later id to name, every execute call stays byte for byte today's

**Predicate.** In every row, P_c = T_c byte for byte for each call of a unit u_i with L_i = ∅ (the only unit; the last
unit; a unit whose later units list only its own or earlier ids) and for each relay call of every unit; both records
hold the same labels in the same order.
**Scope** EX, every row. **Evidence** E3.
**Rows.** 02a: C-HAN-09's 09b shape (u1 alone, spec blocked in three rounds; 16 calls) → all equal; 02b: 01a's u3
calls; 02c: u1 [a1, b1], u2 [b1], u3 [a1] → every call equal (L_0 = L_1 = L_2 = ∅); 02d: 01b's four relay calls;
02e: 01e's u4 calls.
**Violation.** A rule line with `[]`; any changed byte (a blank, a newline) in a unit with L_i = ∅; anything added to
a relay prompt.
**B_f.** A sample that adds RULE([]) for every unit → red in 02a, 02b, 02c; one that rebuilds the shared builder text
per unit with one blank changed → red in 02a.
**Mutants.** RULE([]) for the last unit; RULE in guard prompts (02d); the leading newline of the shared builder text
dropped; one row dropped from the row list this claim's test holds (null-oracle).
**Tautology.** These halves hold today (EX₀ against EX₀), so each test pairs them with 01a (red today). Metric honesty:
an empty later list means no rule at all, never a rule that names nothing. The test reads this claim's row list from
this section, so a row added or dropped here reads red until the test follows (R10).
**Today.** Holds; paired with 01a.

#### C-GLUE-03 · Execute statuses, labels, order, options, rows, logs and refusals stay today's; no verdict gets filtered and no new arg gets read

**Predicate.** For every row: (a) the labels in order, and each call's model, effort, phase and schema, equal EX₀'s;
(b) `returned` equals EX₀'s whole: statuses only `implementer_failed`, `failed_test_tamper`, `blocked`, `verified`,
today's keys, the `blocking` and `minor` lists whole, also when an item names an id of L_i; (c) `logs` and the titles
passed to `phase()` equal EX₀'s; (d) a throw equals EX₀'s message (C-HAN-09 (a)); (e) EX's text reads from `args` only
`repo`, `handoff`, `check_script`, `units`, `legacy_handoff`, `model`, `reviewModel`, `trailer` and `build_commands`
(each `args.<name>` or `args[<quoted name>]`; no destructuring of `args`), a run reads from a unit only `key`, `spec`
and `test_ids` (a read of any other key, a copy or a spread of a unit counts as a read), and extra keys in `args` or
in a unit change no part of the record.
**Scope** EX. **Evidence** E3 + E1; (e) also the text.
**Rows.** 03a = 01b. 03b: 01a, every `verify:tests:u1` round answers `{passed: false, blocking: [{file: "-", problem:
"<b2's id> reads red", required_fix: "make it green"}], minor: ["<c1's id> is not wired yet"], evidence: "stub"}`, and
`implement:u1`, `fix:u1:r1` and `fix:u1:r2` answer summaries whose `notes` name a later id each (b2, c1, b1) → u1
`blocked` with that item in `blocking`, that note in `minor` and the three notes in `notes`, joined as EX₀ joins them,
and the run stops after u1, as on EX₀. 03c: 01a, `implement:u1` answers null → `implementer_failed`, the run stops. 03d:
01a, `guard:impl:u1` answers another worktree digest → `failed_test_tamper`, the run stops. 03e: 01a plus args
`expected_red: ["<b2's id>"]`, `allow_red: true`, `override_status: "verified"` and, on every unit, the keys `files`,
`later_red`, `depends_on`, `later` and `ids` → the record equals 01a's on EX, prompts included, and the run reads from a
unit only `key`, `spec` and `test_ids`. 03f: args without `repo` → today's text; units [u1, u2 with `test_ids: []`] →
`unit u2: needs key, spec and a non-empty test_ids list`; zero calls, on both. 03g: 01a, every `verify:rules:u1` round
answers null → the fail-closed item `rules reviewer returned nothing` counts as blocking: u1 ends `blocked` after two
fix rounds and the run stops, as on EX₀ (a null verdict never reads as a pass).
**Violation.** A fifth status; a blocking item, a minor note or a note of the implementer or a fixer dropped or edited;
a run that goes on after `blocked`; a null verdict read as a pass; a changed label, model, effort, phase, schema or
`phase()` title; a log line added; a new key read (from `args` or from a unit, also read and dropped, copied or spread).
**B_f.** 03b on a sample that drops blocking items naming an L_i id → `verified` → red; 03b on a sample that drops the
notes naming an L_i id from `returned` → red; 03e on a sample that reads `args.allow_red` → red; 03e on a sample that
reads a unit's `files` (used or not), copies a unit or writes its `files` into a prompt → red; 03g on a sample that
reads a null verdict as a pass → red; 01f on a sample that hard-codes a call's model → red. Null-oracle: one status of
the expected row changed, or one row dropped from the row list this claim's test holds → red.
**Mutants.** that filter; a status `blocked_on_later`; the stop after `blocked` removed; the tests lens on `sonnet`; a
read of `args.expected_red`; one new log line; a null verdict read as a pass (03g); the returned `minor` list filtered
(03b); the returned `notes` text dropped when it names a later id (03b); a unit key read and never used, a unit copied
by spread or through JSON, a unit's `files` written into the builder prompt (03e); a changed `phase()` title (03a); the
builder, fixer, spec lens or tests lens model hard-coded (01f, swept).
**Tautology.** (a)–(d) hold today, so they pair with 01a. 03b's item, its note and the three summary notes name later
ids on purpose: a build that "helps" the rule by filtering verdicts would turn a real block into a pass, the false
positive this change must never cause (A7), and one that filters summaries drops what the implementer said (a summary
reaches the lens prompts, the fix prompt and `returned.notes`). The rule lives in the prompts only; the workflow judges
nothing about ids. 03e puts the extra keys on every unit and the run records each read of a unit (get, has, descriptor,
the `toJSON` read of a JSON copy), so a read that changes nothing still reads red (T14: not one invented key on one
unit). The test reads this claim's row list from this section, so a row added or dropped here reads red until the test
follows (R10).
**Today.** Holds; paired with 01a.

#### C-GLUE-04 · Without the new args, or with `[]` and `false`, the child runs exactly as today in every mode

**Predicate.** For each row, TL run four times gives four records, each equal to TL₀'s record for the same row,
whole: calls (label, model, effort, phase, prompt, the whole schema text), threw and threw_name, logs, returned. The
schema goes in whole, not by its top-level keys (§0.1 lets a record carry the keys alone): TL₀'s TESTS_SCHEMA holds a
nested `pattern` (the 2026-11-10 fix) that a build must not touch while the new args stay absent. The four runs:
`absent` (none of the four new args); `neutral` (`units_regression_files: []`, `review_resume: false`); `absent again`
(the first run's args); `undefined` (all four keys present, each with the value `undefined`, which §0.1 counts as
absent).
**Scope** TL, every mode. **Evidence** E3 + E1 (TL₀ as the oracle).
**Rows.** 04a plain with spec_path; 04b gate_scripts_dir and facts_path, base facts holding carried names (C-TRUTH-32's
32a); 04c test_command; 04d gate_scripts_dir and test_command (the pipeline's child args); 04e lanes (two lanes,
units_test_files holding one existing file, one lane with edit_files); 04f resumed claims (claims_branch,
claims_sha); 04g a CONTRADICTS throw; 04h a survivors throw; 04i the re-check's and the judge's first models answer
nothing (fallback); 04j no test_command, final_test_files [tests/test_acme.py, tests/test_acme.py,
fixtures/known-bad/C-ACME-01.json]; 04k no spec_path.
**Violation.** Any difference in any of the four runs.
**B_f.** Samples that: dedupe a file list while they filter (04j, every run); dedupe only while the arg is listed, as
`[]` is (04j, the neutral run alone); sort the list while they filter (04j); append `\nKILL undefined` or a bare `\n`
without kill_sha (04a, and every other row: all eleven reach a claims-check prompt); set the claims commit from
kill_sha alone, so J drops the key (04a, and every row that reaches the handoff: all but 04g and 04h, which throw
first); read `false` as resume (04e, the neutral run alone: only it holds `false`); default units_regression_files to
a pasted list (04e, every run but the neutral one: its `[]` overrides the default); read an arg's presence from its
key alone, so `undefined` counts as present (every row, the undefined run alone); read the clock for a prompt (04a);
drop the nested `pattern` of TESTS_SCHEMA's test_files items, which leaves the top-level keys as they were (every
row, every run: only the whole schema text turns red); and three faults bound to one mode, each a catch the plain row
04a lacks: `KILL undefined` in the one prompt only the gate runs, facts-write (04b, 04d); `KILL undefined` on the
fallback calls of the re-check and the judge only (04i); the glue prefix on the CONTRADICTS and the survivors throw
messages (04g, 04h). A sample that names runs turns its rows red in exactly those runs and in no other. Every row
stands in at least one sample's list (the rows-covered guard): a row no planted fault names has never shown it can
say NO.
**Tautology.** TL₀ comes by git show at the pinned digest. The stub starts a fresh node process per run and throws on
the clock and on random numbers, so a changing value in a prompt reads red in every run, and the `absent again` run
equals the first by construction: it adds no catch of its own and stays as a cheap guard against state a build keeps
outside the process. The `neutral` and `undefined` runs carry the weight: a build that reads `[]`, `false` or a bare
key as a value differs from TL₀ only there, which the run-bound samples above prove. C-TRUTH-34's rows (§0.6) stay
green beside these. The rows hold today, so each test pairs with 06a.
**Today.** Holds; paired with 06a.

#### C-GLUE-05 · Every bad value of a new arg throws before any agent call and names the arg; nothing bad gets dropped, coerced or guessed

**Predicate.** A row valid in every other way, with one value from outside §0.2: the run throws a deliberate Error
(`threw_name` none of ParseError, Unsettled, TypeError, ReferenceError, SyntaxError, RangeError); the message starts
`truth-telling-loop: ` and holds the bad arg's name (for a forbidden pair, both names) and no other new arg's name (a
bad kill_note may also name kill_sha, which it rides on); the record holds zero calls. With gate_scripts_dir and
facts_path the message ends ` [facts-sha256: none]` (C-TRUTH-33's rule); without gate_scripts_dir it holds no
`[facts-sha256:`. A row that also fails one of today's checks that run before the first agent call (missing args,
gate_scripts_dir without facts_path, no doctrine) throws today's message, as TL₀ throws it for that row. Each value
§0.2 accepts passes these checks: the run reaches its first agent call. A bad row holds exactly one bad value, so the
order of the new checks never decides which name the message holds; the `today` rows (05ak and its two siblings) hold
two failures on purpose, one bad value and one of today's.
**Scope** TL. **Evidence** E1 + E3.
**Rows (bad).** units_regression_files: 05a `"tests/test_old.py"` (a string); 05b `[""]`;
05c `["/acme/tests/test_old.py"]`; 05d `["~/tests/test_old.py"]`; 05e `["../tests/test_old.py"]`;
05f `["./tests/test_old.py"]`; 05g `["tests//test_old.py"]`; 05h `["tests/test old.py"]`; 05i `["tests/helper.py"]`;
05j `[7]`; 05k `null`; 05l lanes, `["tests/test_lane_a.py"]`, lane-a's new_test_file; 05m lanes,
`["tests/test_gone.py"]`, missing from units_test_files. review_resume: 05n `"true"`; 05o `1`; 05p `null`; 05q `true` without test_units; 05r `true` with
lanes and kill_sha `abc1234`. kill_sha: 05s `"abc123"`; 05t `"ABC1234"`; 05u `"abc123g"`; 05v 41 hex; 05w 64 hex;
05x `" abc1234"`; 05y `"abc1234\n"`; 05z `1234567` (a number); 05aa `""`; 05ab `null`. kill_note: 05ac `"acme"`
without kill_sha; with kill_sha `abc1234`: 05ad `""`; 05ae `"one\ntwo"`; 05af `"one\rtwo"`; 05ag `42`; 05ah `null`.
Order and tail: 05ai kill_sha `"XYZ"` with gate_scripts_dir and facts_path → the message ends
` [facts-sha256: none]`; 05aj the same without gate_scripts_dir → no tail; 05ak `target` missing and kill_sha
`"XYZ"` → TL₀'s message for the missing target; 05al resumed claims with kill_sha `"XYZ"` → zero calls.
**Rows (good: these checks let them through).** 05am `units_regression_files: []`; 05an non-lane
`["tests/test_old.py"]`; 05ao lanes, an entry of units_test_files that a lane also names in edit_files; 05ap one entry
twice; 05aq `review_resume: false` in a non-lane row; 05ar `review_resume: true` with lanes; 05as kill_sha
`abc1234`; 05at kill_sha 40 hex; 05au kill_note `acme rows: M7 'x' "y" $z ü` with kill_sha.
**Rows (extensions).** Each holds one bad value and isolates one check, so a check removed or narrowed turns exactly
its row red. Bad, units_regression_files: 05f-mid `["tests/./test_old.py"]` (a `.` part inside the path: 05f holds a
leading `./` and 05g a `//`, so a hand-rolled check of those two lets it through); 05h-space `["tests/test_old two.py"]`,
05h-tab `["tests/test_old\tx.py"]`, 05h-newline `["tests/test_old\nx.py"]`, 05h-paren `["tests/test_old(1).py"]`,
05h-open `["tests/test_old(1.py"]`, 05h-close `["tests/test_old1).py"]` (each a name that starts `test_` and ends
`.py`, so only the whitespace and parenthesis check refuses it; 05h also fails the test-file check); 05i-prefix
`["tests/mytest_old.py"]` (`test_` not at the start of the file name), 05i-suffix `["tests/test_old.py.bak"]` (`.py`
not at the end), 05i-tsx `["web/acme.test.tsx"]` (`.test.ts` plus one more letter): one anchor of the test-file rule
each. Bad, units_regression_files in lane mode: 05m-absent `["tests/test_old.py"]` with units_test_files absent (05m
holds a present list that lacks the entry; this row holds no list at all, so a member check that reads only a present
list lets it through). Bad, review_resume: 05q-empty `test_units: []` with `true` (an empty list is no lane mode).
Bad, kill_sha:
05s-pipeline `"abc123"` in the pipeline's child args (test_command, with and without gate_scripts_dir): the check holds
in every mode. Today rows, paired as 05ak: 05ak-facts (gate_scripts_dir without facts_path) and 05ak-doctrine (no
doctrine, no scripts_dir), each with kill_sha `"XYZ"` → TL₀'s message for that failure. Good: 05an-ts
`["web/acme.test.ts"]`; 05an-chars `["tests/test_a+b[1]@é.py"]` (§0.2 refuses whitespace and parentheses only);
05aq-kill `review_resume: false` with kill_sha `abc1234` in a non-lane row; 05au-blank kill_sha `abc1234` with
kill_note `"   "` (non-empty is not non-blank); 05au-combined, lane mode: `["tests/test_old.py"]`,
`review_resume: false`, kill_sha `abc1234`, kill_note `acme` (all four args valid together: the real kill re-run).
**Violation.** A bad value that reaches an agent call, gets ignored, coerced (`"true"` read as true, a trimmed or
lower-cased sha, a string split into a list, `null` read as absent) or refused only after an agent call; a message
without the name, with another new arg's name beside it, or without the tail under the gate; a good value refused.
**B_f.** The bad rows; a sample with one check removed per check.
**Mutants.** each check removed (one mutant per check; the normal-form, whitespace, parenthesis and test-file checks
also lose one part each, so each part has its own row: a hand-rolled normal-form check that misses a mid-path `.`; a
space-only whitespace check; no `(`; no `)`; the test-file rule without its start anchor, without its end anchors); the
checks moved after the claims call (zero calls fails in every bad row) or after the tests call; the sha pattern without
anchors, case-blind, `{7,64}`, `{8,40}` or `{7,39}`; the sha check skipped when test_command is given; the member check read only while units_test_files
is present (05m-absent); a throw that skips TL's own throw helper (no tail: 05ai); one generic message that lists every new arg for every bad value; a sample
that refuses a good value (every new arg, a repeat, an edit file, a note's characters, a blank note, a path with
`+ [ ] @ é`, an empty list, `false` with kill_sha or outside lanes, the four args together).
**Tautology.** Zero calls separates "before any agent" from "later": a check placed after the claims call reads red.
Each bad row differs from a good row by one value, so a check that throws on everything reads red in the good rows
(T1). A silently ignored kill_sha would let the re-run replay every cached answer and ship stale verdicts (T8): the
reason a bad value throws instead of reading as absent. The same T8 lens bars one message for every bad value: a
message that lists all four arg names holds the bad arg's name too, and points at none, so the name check also bars
every other new arg's name. Each extension row turns red under the one mutant that removes or narrows its own check
(the reference sample's other checks let the row through), so no extension row leans on a second check to refuse it.
**Today.** TL₀ reads none of the four args: every bad row runs to its end → red; the good rows hold, each paired with
a bad row of the same check.

#### C-GLUE-06 · A listed regression file drops out of all three claims_check calls, word pair by word pair

**Predicate.** With S ≠ ∅, for each check prompt a run reaches (equal counts on both sides): P's command line = T's
command line with each adjacent word pair (`--tests`, `<wt>/<f>`) removed where f ∈ S, <wt> being the worktree the
line names; every other line of P equals T's. The pairs left keep their order and their repeats. A drop that leaves a
check no file stops the run instead, because claims_check.py requires `--tests` and a run that goes on would die only
after the whole review phase: the tests answer's list emptied → the child's existing no-file throw, before any claims
check (06g); the review's final list emptied while the first check kept a file → a deliberate throw before the first
`claims-check-final` call (06h): no final check, no spec check, no handoff and no result, the calls before it and the
log lines before it TL₀'s (the run-command line aside), the first check's line following the drop. The wording of
that throw is not pinned.
**Scope** TL, the three check prompts. **Evidence** E3.
**Rows.**
- 06a lanes: units_test_files [tests/test_base.py, tests/test_old.py], lane-a (new file tests/test_lane_a.py), lane-b
  (tests/test_lane_b.py), S = {tests/test_old.py} → the three command lines lose the test_old pair and keep
  test_base, test_lane_a, test_lane_b in that order.
- 06b non-lane: the tests answer `test_files` [tests/test_acme.py, tests/test_old.py]; the review answers
  `final_test_files` [tests/test_old.py, tests/test_acme.py, tests/test_more.py]; S = {tests/test_old.py} →
  claims-check names [test_acme]; the other two [test_acme, test_more]. These also equal TL₀'s prompts for the same row
  with test_old left out of both answers.
- 06c near names: the review lists tests/test_old.py, pkg/tests/test_old.py, tests/test_old_two.py,
  tests/test_acme.py; S = {pkg/tests/test_old.py} → only that pair goes.
- 06d an absolute answer: the tests answer `test_files` [`<WT('tests')>/tests/test_old.py`, tests/test_acme.py],
  S = {tests/test_old.py} → claims-check loses the pair (matched after TL's own prefix strip).
- 06e S names a file no list holds (non-lane) → the record equals TL₀'s; no throw.
- 06f S = [tests/test_old.py, tests/test_old.py] on 06a → the record equals 06a's with the entry once.
- 06g non-lane, the tests answer `test_files` [tests/test_old.py] only, S = {tests/test_old.py} → the run throws the
  child's existing no-file throw (its message starts `claims-check: the Tests agent returned no test file path`) with
  no claims-check call: no claims check over zero files.
- 06h non-lane, the tests answer `test_files` [tests/test_acme.py, tests/test_old.py], the review answers
  `final_test_files` [tests/test_old.py], S = {tests/test_old.py} → claims-check names [test_acme]; the run throws
  before any `claims-check-final` call: no final check, no spec check, no handoff, no result.
- Extension rows (a `-` in the fixture id; each adds a case the rows above cannot see):
  - 06b-repeats = 06b with repeats and a review list out of sort order: the tests answer [acme, old, acme], the review
    [more, old, acme, more] → claims-check [acme, acme]; the other two [more, acme, more].
  - 06b-fallback: the review answers no file (`final_test_files` []), so TL₀ hands the final and spec checks the tests
    answer's list [acme, old] → all three checks name [acme].
  - 06c-short = 06c with S = {tests/test_old.py}: tests/test_old.py goes; pkg/tests/test_old.py and
    tests/test_old_two.py stay (the other direction of a near name).
  - 06d-review = 06d on the review's list: it holds `<WT('review')>/tests/test_old.py` and tests/test_acme.py →
    claims-check-final and claims-check-spec lose the pair.
  - 06e-dot = 06e's pair partner for the letter of §0.1: non-lane, S = {tests/test_old.py}, the tests answer
    `test_files` [tests/test_acme.py, ./tests/test_old.py], the review's `final_test_files` [./tests/test_old.py,
    tests/test_acme.py, tests/test_more.py] → rel strips only its four prefixes, so no entry's rel sits in S and the
    record equals TL₀'s whole; no throw. A build that also strips a leading `./` from each list entry before the
    match drops a pair for a file outside S.
  - 06e-slash = 06e-dot's shape for the other two spellings: the tests answer `test_files` [tests/test_acme.py,
    tests//test_old.py, tests/./test_old.py], the review's `final_test_files` [tests//test_old.py,
    tests/./test_old.py, tests/test_acme.py, tests/test_more.py], S = {tests/test_old.py} → no entry's rel sits in S,
    so the record equals TL₀'s whole; no throw. A build that normalizes only a doubled slash, or only an inner `/./`,
    before the match drops a pair for a file outside S.
  - 06d-prefixes = the other two prefixes of rel: the tests answer [`<repo>/tests/test_old.py`,
    `<WT('claims')>/tests/test_old.py`, tests/test_acme.py] and the review's list [`<WT('claims')>/tests/test_old.py`,
    `<repo>/tests/test_old.py`, tests/test_acme.py] → all three checks name [tests/test_acme.py] (both entries match
    after the full strip).

**Violation.** A pair left in one check; a pair removed for a file outside S (a base-name, suffix or substring match,
in either direction); a pair left for a file in S (a match before the prefix strip, on any of the three lists, or a
strip that knows fewer than rel's four prefixes); the order or the repeats changed; a claims check, a spec check or the
handoff run with no `--tests` (a list the filter emptied that does not stop the run).
**B_f.** Rows 06a–06d, 06f–06h and the extension rows on TL₀ → red, each for the reason its row names (06e, 06e-dot and
06e-slash hold on TL₀ and pair with 06a).
**Mutants.** only claims-check-final filtered (06a); claims-check unfiltered (06a, 06b, 06d; 06g sees it as a check
run on the listed file); claims-check-spec unfiltered (06a–06c); claims-check-final unfiltered (06a–06c); a base-name
match (06c, 06c-short); a suffix match (06c; the other direction 06c-short); a substring match on the stem
(06c-short); the match before the prefix strip (06d; on the review's list 06d-review); a strip that knows only the
review and tests worktrees (06d-prefixes); the list sorted after the filter (06c, 06c-short: 06a's kept files already
sort that way); the check lines also deduped (06b-repeats); only the review's own list filtered (06b-fallback); the
no-file check read before the filter (06g); the emptied-list throw removed, or made after the first final check (06h);
a repeat refused instead of counted once (06f); a prompt outside the three naming the listed files (06e); each list entry normalized before the match (06e-dot, 06e-slash), or only for a doubled slash, or only for an inner `/./` (06e-slash).
Null-oracles: one file of S, one file of 06a's list, TL₀'s result perturbed (06a, 06e).
**Tautology.** T comes from TL₀. The S file sits in the middle of 06a's list, so a filter that cuts the first or the
last file reads red; 06e shows that an S matching nothing changes nothing, 06e-dot that a ./ spelling of the listed file matches nothing
either, and 06e-slash the same for a doubled slash and an inner /./ (the letter of §0.1; the owners' other reading is §4's pick); 06d-prefixes lists the file under the repo
root and under the claims worktree in both answers, so a strip short of either prefix leaves a pair. 06h takes the
calls and the log lines before the throw from TL₀'s own record up to its first `claims-check-final`, so a throw
placed earlier (a call missing) or later (a final check made) reads red.
**Today.** TL₀ keeps every pair, and for 06g and 06h it runs the checks (and the handoff) over the listed file and
goes on: 06a–06d, 06f–06h and every extension row but 06e-dot and 06e-slash red; 06e, 06e-dot and 06e-slash hold today and pair with 06a (the descriptor guard needs that pair: a holds-today row names a pair that reads red today, §0.4).

#### C-GLUE-07 · A listed regression file drops out of the handoff's test files and its derived run command; test_command, the lanes and the returned lists stay today's

**Predicate.** With S ≠ ∅, for a run that reaches the handoff (06g and 06h stop earlier): (a) CFG′, parsed, equals
CFG, parsed, except `test_files` = drop(CFG.test_files); the keys keep TL₀'s order and CFG′ = J of that object; (b)
RUN′ = test_command byte for byte when the row gives one; without one, RUN′ = `python3 -m pytest -q ` followed by
drop(relF₀) joined by single spaces when drop(relF₀) is non-empty and every entry ends `.py`, else RUN′ = RUN (an
empty drop(relF₀) never gets here: 06h throws); (c) the handoff line's other words and every other line of the
handoff prompt equal TL₀'s; (d) the log line starting `run command (repo root): ` reads that prefix plus RUN′, and
every other log line equals TL₀'s; (e) every call other than the three check prompts and `handoff` equals TL₀'s;
(f) `returned` equals TL₀'s whole (`tests.test_files` and `review.final_test_files` keep S's files).
**Scope** TL, the handoff step and every call around it. **Evidence** E3 (CFG and RUN read as POSIX shell words of the
handoff line).
**Rows.**
- 07a = 06a (no test_command) → CFG′.test_files [tests/test_base.py, tests/test_lane_a.py, tests/test_lane_b.py];
  RUN′ `python3 -m pytest -q tests/test_base.py tests/test_lane_a.py tests/test_lane_b.py`; the lane, merge and
  review prompts equal TL₀'s (the lanes still run test_old).
- 07b non-lane, test_command `pytest -q tests/test_acme.py tests/test_old.py`, final_test_files
  [tests/test_acme.py, tests/test_old.py], S = {tests/test_old.py} → RUN′ = that command, byte for byte;
  CFG′.test_files [tests/test_acme.py] (with test_command the handoff's files follow the claims_check list, as in TL₀).
- 07c non-lane, no test_command, final_test_files [tests/test_acme.py, tests/test_old.py,
  fixtures/known-bad/C-ACME-01.json], S = {tests/test_old.py} → CFG′.test_files [tests/test_acme.py,
  fixtures/known-bad/C-ACME-01.json] (that branch keeps the fixture as today; only S goes); RUN′
  `python3 -m pytest -q tests/test_acme.py`.
- 07d C-TRUTH-31's 31b-files review list with test_command, S = {tests/test_review.py} → CFG′.test_files
  [tests/test_acme.py, web/acme.test.js].
- 07e non-lane, no test_command, the tests author's run_command `npm test`, final_test_files [tests/test_acme.py,
  web/acme.test.js], S = {web/acme.test.js} → TL₀'s RUN = `npm test` (the fallback: not every file ends `.py`); TL's
  RUN′ = `python3 -m pytest -q tests/test_acme.py` and CFG′.test_files [tests/test_acme.py].
- Extension rows (a `-` in the fixture id):
  - 07a-pipe = 07a under the pipeline's child args (`gate_scripts_dir`, `facts_path`, a given test_command naming all
    four files) → CFG′.test_files [test_base, test_lane_a, test_lane_b]; RUN′ = the given command byte for byte (it
    still runs test_old: R5); the facts writes and the commits equal TL₀'s.
  - 07c-repeats = 07c with the review list [acme, acme, old, C-ACME-01.json] → CFG′.test_files [acme, acme,
    C-ACME-01.json]; RUN′ `python3 -m pytest -q tests/test_acme.py tests/test_acme.py` (drop keeps repeats).
  - 07c-abs = 07c with the review list [`<WT('review')>/tests/test_old.py`, tests/test_acme.py] → CFG′.test_files
    [tests/test_acme.py]; RUN′ `python3 -m pytest -q tests/test_acme.py` (the file leaves after TL's prefix strip).
  - 07c-prefixes = 07c-abs with the other two prefixes of rel (= 06d-prefixes: the review's list holds
    `<WT('claims')>/tests/test_old.py` and `<repo>/tests/test_old.py` beside tests/test_acme.py) → CFG′.test_files
    [tests/test_acme.py]; RUN′ `python3 -m pytest -q tests/test_acme.py`.
  - 07c-dot = 07c's twin for the letter of §0.1, on the handoff: the review list [tests/test_old.py,
    ./tests/test_old.py, tests/test_acme.py], S = {tests/test_old.py} → only the plain entry goes: CFG′.test_files
    [./tests/test_old.py, tests/test_acme.py]; RUN′ `python3 -m pytest -q ./tests/test_old.py tests/test_acme.py`
    (rel strips only its four prefixes; a build that also normalizes each list entry before the match drops both).
  - 07c-slash = 07c-dot's shape for the other two spellings: the review list [tests/test_old.py, tests//test_old.py,
    tests/./test_old.py, tests/test_acme.py], S = {tests/test_old.py} → only the plain entry goes: CFG′.test_files
    [tests//test_old.py, tests/./test_old.py, tests/test_acme.py]; RUN′ `python3 -m pytest -q tests//test_old.py
    tests/./test_old.py tests/test_acme.py` (a build that normalizes only a doubled slash, or only an inner `/./`,
    before the match drops one of them).
  - 07c-fallback = 07c on the fallback arm of the handoff's test files (no test_command, the review lists no file:
    `final_test_files` []): the tests answer `test_files` [tests/test_acme.py, tests/test_old.py], S =
    {tests/test_old.py} → TL₀ hands the handoff the tests answer's list; CFG′.test_files [tests/test_acme.py]; RUN′
    `python3 -m pytest -q tests/test_acme.py` (a build that filters the review's list but leaves this arm whole locks
    the listed file; (a) covers the arm through CFG.test_files, whichever list TL₀ fills it from).
  - 07e-fallback = the else arm of (b): the tests author's run_command `pytest -q tests/test_acme.py tests/test_old.py
    && npx jest web/acme.test.js`, no test_command, final_test_files [acme, old, web/acme.test.js], S =
    {tests/test_old.py} → a kept file ends `.js`, so RUN′ = RUN = that command byte for byte (it still names test_old:
    R5's twin for the fallback command); CFG′.test_files [tests/test_acme.py, web/acme.test.js].

**Violation.** CFG′ keeps an S file; RUN′ keeps one where TL derives it; test_command changed; a lane prompt or the
lanes' run command loses the file; the returned lists filtered; another CFG key moved or added; the filter also
dedupes, matches before the prefix strip or strips fewer than rel's four prefixes; the run-command log or the handoff
line changes beyond RUN′ and CFG′.
**B_f.** Rows 07a–07e and the extension rows on TL₀ → red (07c-dot, 07c-slash and 07c-fallback included: TL₀ locks and runs tests/test_old.py).
**Mutants.** the no-test_command branch unfiltered (07a, 07c); the test_command branch unfiltered (07b, 07d, 07a-pipe);
RUN derived from the unfiltered list (07a, 07c, 07e); RUN derived even where TL₀ falls back to the author's command
(07e-fallback); test_command rebuilt without the S file (07b); the lanes' file list filtered (07a: the lane prompts
change); the returned lists filtered (07a); CFG keys reordered (07a); a CFG key added (07a); the filter also dedupes
(07c-repeats); the handoff's list also sorted, or cut to its test files, after the filter (07c, 07c-repeats: 07a's kept
files already sort that way and all are tests); the match before the prefix strip on the handoff's list (07c-abs); a
strip that knows only the review and tests worktrees (07c-prefixes); the run-command log from the unfiltered command
(07a); a word added to the handoff line (07a); each list entry normalized before the match (07c-dot, 07c-slash), or only for a doubled slash, or only for an inner `/./` (07c-slash); the fallback arm of the handoff's list left unfiltered (07c-fallback). Null-oracles: one file of S, of the doc's run command or of its CFG′
list (07a, 07c).
**Tautology.** CFG and RUN come from shell words, never from a substring search, so an S path inside another word
cannot fake a drop; CFG gets compared both parsed and as J text. 07c keeps a fixture behind a test file, so a handoff
list sorted or cut to its test files reads red; 07c-prefixes lists the file under the repo root and under the claims
worktree, so a strip short of either prefix reads red. 07a-pipe and 07e-fallback keep the listed file in RUN′ on
purpose (R5 and its twin), so only CFG′ may lose it there; a build that also cuts RUN′ reads red.
**Today.** TL₀ keeps S's files: every row red.

#### C-GLUE-08 · review_resume swaps each lane's Worktree line for the resume line, in place, and changes nothing else

**Predicate.** With review_resume true (lane mode), for every call labelled `review:<k>` (each lane, each fallback
call; equal counts on both sides): T holds WTLINE_k exactly once (asserted on T), and P = T with that line replaced by
RESUME_k at the same index. Every other call, the logs, the throw and `returned` equal TL₀'s.
**Scope** TL, lane mode. **Evidence** E3 + E1.
**Rows.** 08a two lanes, lane-a and lane-b; 08b lane-a's first review model answers nothing (the row names
`review:lane-a` with a by-model answer) → both lane-a calls carry RESUME_lane-a; 08c lanes `lane-a` and `lane-ab`
(one key a prefix of the other) → each prompt holds its own RESUME line exactly; 08d 08a with gate_scripts_dir and
facts_path → the facts prompts equal TL₀'s.
**Violation.** RESUME_k missing; WTLINE_k kept beside it; a resume line naming another lane's worktree or branch, or
the merged review's (WT('review')); a word changed; the line moved; a `tests:<k>` prompt changed.
**B_f.** Rows 08a–08d on TL₀ → red.
**Mutants.** RESUME_k added after WTLINE_k (kept); WT('review') for WT('review-k'); the first lane only;
`(never stash)` read `(stash if you must)`; the resume line in `tests:<k>` prompts; RESUME on `false` (C-GLUE-04's
04e); a lane found by key prefix (08c).
**Tautology.** WTLINE_k comes from TL₀'s prompt and must occur there once, so a row whose TL₀ prompt holds no such line
reads red rather than passing a replace-nothing check. Isolation: RESUME_k names only lane k's own worktree and
branch.
**Today.** TL₀ ignores review_resume: red.

#### C-GLUE-09 · kill_sha ends exactly the four kill prompts with K, on every call, and changes no other prompt but the handoff's

**Predicate.** With kill_sha present, for each of the four kill prompts (equal counts on both sides, fallback calls
included): P = T + `\n` + K. Every other call except `handoff` (C-GLUE-10) equals TL₀'s, so every call up to the
review's end (`review`, or `review-merge` in lane mode) and `claims-check` replays from the workflow cache. The logs
equal TL₀'s; a throw equals TL₀'s message.
**Scope** TL. **Evidence** E3 + E1.
**Rows.**
- 09a plain with spec_path, kill_sha `abc1234`, kill_note `acme kill rows: M7, M9` → the four prompts end
  `\nKILL abc1234 acme kill rows: M7, M9`.
- 09b kill_sha `0123456789abcdef0123456789abcdef01234567`, no note → each ends `\nKILL ` plus that sha, nothing after.
- 09c gate mode, base facts carrying names (C-TRUTH-32's 32a) → the re-check and judge prompts hold the carried text,
  then the hard rules, then K as the last line.
- 09d the re-check's and the judge's first models answer nothing → each of the two calls per label ends with one K.
- 09e no spec_path → three prompts end with K; no claims-check-spec call.
- 09f lanes → claims-check, `tests:<k>`, tests-merge, `review:<k>` and review-merge equal TL₀'s.
- 09g note ``it's "quoted" $HOME `x` ü`` → verbatim.
- 09h the final claims check answers findings → the throw equals TL₀'s; that prompt ends with K.
- 09i 09a run twice → identical records.
- 09j a note of 200,000 characters → verbatim, uncut (§0.2 sets no maximum length).
- 09k a note holding a tab, two spaces in a row, a backslash and `n`, the four `$` patterns (`$&`, `$$`, ``$` ``,
  `$'`), the text `${kill_sha}`, `e` followed by U+0301, U+FB01, U+001B and U+2028 → verbatim.
- 09l a note of one space → K is `KILL abc1234` + two spaces (§0.2: a non-empty string).
- 09m a note with two leading and two trailing spaces → verbatim, untrimmed.

**Violation.** K missing in one of the four; K before the carried text or before the hard rules; K twice; K in
claims-check or a review prompt; the note before the sha; a note trimmed, escaped, cut at any length, tidied (a tab,
runs of spaces, a backslash and `n`, a `$` pattern, a Unicode form, a control character or a line separator) or read as
none because it holds only a space; a placeholder in the note filled.
**B_f.** The rows on TL₀ → red.
**Mutants.** each of the four without K (four mutants); K before the hard rules (09c); K on the base-read prompt; K
added inside the fallback, so twice on the second call (09d); the note cut at 200 characters (09j); the note cut at
65,536 characters (09j); the note cut at 100,000 characters (09j); the note escaped through J (09g); the note trimmed
(09m); a tab turned into a space (09k); two spaces in a row squeezed to one (09k); a backslash and `n` turned into a
line break (09k); the note passed through `String.replace`, so `$&` and `$$` expand (09k); the note normalized to NFC
(09k); the note normalized to NFKC (09k); control characters other than the tab stripped (09k); the line separator
U+2028 stripped (09k); `${kill_sha}` inside the note filled with the sha (09k); a note of one space read as no note
(09l).
**Tautology.** T comes from TL₀. A suffix test, not "contains", so K anywhere else reads red; 09c fills the carried
names, so "after the carried text" gets tested where carried text exists. K on fewer prompts would let a cached
verdict stand in for a live one (T8).
**Today.** red.

#### C-GLUE-10 · kill_sha becomes the handoff's claims commit and the returned review.sha; nothing else in the handoff prompt or the result moves

**Predicate.** With kill_sha present: CFG′, parsed, equals CFG, parsed, except `claims_commit` = kill_sha (same keys,
same order; CFG′ = J of it); RUN′ = RUN; the handoff line's other words and every other line of the handoff prompt
equal TL₀'s; `returned.review.sha` = kill_sha, and every other part of `returned` equals TL₀'s whole.
**Scope** TL. **Evidence** E3 + E1.
**Rows.** 10a = 09a (the review answers sha `c3`×20, so TL₀'s claims commit differs from kill_sha); 10b the review
answers sha `""` (TL₀ falls back to the claims sha) → claims commit = kill_sha; 10c lanes (TL₀ takes the review
merge's sha) → kill_sha; 10d kill_sha with 06a's S → CFG′ holds both changes; the check prompts: claims-check minus
the pair; claims-check-final and claims-check-spec minus the pair, then K; 10e a kill_sha of 40 characters
(`9f8e7d6c5b4a39281706f5e4d3c2b1a098765432`), no note → the claims commit and `returned.review.sha` hold all 40; 10f
10d with the kept files out of sorted order (`tests/test_zed.py` first, though it sorts after `tests/test_lane_a.py`) →
`test_files` keeps TL₀'s order.
**Violation.** The claims commit left as review.sha; review.sha left in `returned`; another CFG key or RUN changed;
kill_sha cut or changed on the way in; `test_files` reordered.
**B_f.** The rows on TL₀ → red.
**Mutants.** the claims commit untouched; only CFG changed, `returned.review.sha` untouched; kill_sha used only when
review.sha holds nothing (10a); kill_sha cut to its first 7 characters (10e); test_files reordered (10d); test_files
sorted (10f).
**Tautology.** CFG gets read as JSON from its shell word; review.sha and kill_sha differ in every row, so equality
cannot hold by chance.
**Today.** red.

#### C-GLUE-11 · The lines the build adds hold no run's data

**Predicate.** ADD(f) = the lines of f on the new side of every `insert` and `replace` opcode of
`difflib.SequenceMatcher(None, f₀ lines, f lines, autojunk=False)` (a line = the text split on `\n` only, never
`splitlines()`; f₀ as §0.1 reads it). A replaced line counts whole, except a hit that the old lines it replaces already
held (same class, same matched text): a rewritten base line keeps its old text. Row 11a reads f = EX and TL. Row 11b
reads f = `skills/truth-telling/SKILL.md` and `skills/execute/SKILL.md` (register row 14: run data stays out of the
plugin) and reads class (d) without its quote rule (the form that starts at a quote), because their prose quotes
placeholders such as `/path/to/the/repo` and `/loop`. Each ADD set of the row holds at least one line, and no line of
any holds: (a) a claim id other than `C-GLUE-<digits>`: a match of `\bC-[A-Z]+-[0-9]+\b` outside that family; (b) a run
id `\bwf_[0-9a-f]{6,}`; (c) a commit-like word: a whole word (a maximal run of word characters) of 7–64 characters from
`[0-9a-f]` with at least one digit and one letter; (d) a path of this machine, found by three rules. The quote rule: a
quote (`'`, `"` or a backtick) directly followed by `/` and a letter, or by `~/` (read wide, so a closing quote counts
too; a quote alone in a regex literal such as `/'/g` starts nothing: the character before the quote is `/`, and the one
before that slash is absent or no operand end, an operand end being a word character, a dollar sign or a closing
bracket: `[\w$)\]}]`). The home rule: `~/` anywhere. The root rule: one of the fourteen machine roots (a first folder
name between two slashes: `Users`, `home`, `root`, `Volumes`, `private`, `tmp`, `var`, `opt`, `etc`, `usr`, `mnt`,
`srv`, `Library` and `Applications`) anywhere except right after a word character, a dot or `}`. Each path start counts
one hit, and a hit's length runs from the first character of its match to the last (a path: to the next space, quote or
backtick, or the line's end); (e) the base name of a file that `git ls-files` lists under the plugin and that matches
`test_*.py`, `*.test.js`, `*.test.ts`, `*.spec.js`, `*.spec.ts`, `*-claims.md`, `*-claims-map.json`, `*-handoff.json`,
`*-spec.md` or `*-design.md`, this doc's own name `loop-glue-claims.md` excepted (like a `C-GLUE` id, a comment may
cite this build's own spec). Row 11a also runs the agnostic check
(`agnostic_check.py --root . --deny <the user's list>`, from the plugin root, as the plugin gate runs it): exit 0 with
no hit; a missing list exits 2 and reads red, never a skip. A failure names the file, line, class and length of a hit,
never the matched text, a deny-list entry or a line.
**Scope** the build's EX and TL text (11a) and the two SKILL.md files (11b). **Evidence** E3 (file bytes, git); the
agnostic check adds E1 (its own process).
**Rows.**
- 11a EX and TL: both ADD sets hold a line, no hit of the classes (a), (b), (c), (d) and (e), and the agnostic check
  exits 0.
- 11b the two SKILL.md files: both ADD sets hold a line, no hit of the classes (a), (b), (c), (d) without its quote
  rule and (e).

**Violation.** An empty ADD set (the build added nothing to that file, and a check over zero lines proves nothing, T2); a
line of an ADD set that holds a hit of a class its row reads; the agnostic check exiting with any code but 0.
**B_f.** Scratch copies of TL with one planted added line each → each red: `// carried from run wf_0a1b2c3d-4e5` (b);
`const KILL_DEFAULT = '0badc0de1'` (c); `units_regression_files: ['skills/execute/scripts/test_handoff_anchor.py']` (e);
`// keeps the C-TRUTH-32 order` (a); `const R = '/acme/home/run'` (d). Each of the five lines gives exactly one hit, of
10 (a), 11 (b), 9 (c), 14 (d) and 22 (e) characters. The lines of (a), (b), (c) and (e) planted in a scratch copy of a
SKILL.md → the SKILL.md row red. A home path, an unquoted root path and a quoted root path planted there → the SKILL.md
row red, class (d) only; a quoted placeholder path there (single, double or back quotes) and a slash command stay
green. EX₀, TL₀ and both SKILL.md files at base (ADD empty) → red.
**Mutants.** the five planted lines above; the same four classes in a SKILL.md (four mutants); in a SKILL.md a home
path, an unquoted root path and a quoted root path (three mutants, each red as class (d) alone); a run id planted in
EX; (a) a lookalike family id (red) and an own-family id of three digits (green); (c) at its bounds (a 7-character and
a 64-character word); (d) in each form (`~/` in double quotes, a backtick quote, a double quote, a capital after the
slash, an unquoted `~/`, an unquoted path under the first root and one under the `tmp` root, each in a comment); (e) one
synthetic name per glob (ten mutants); the replace branch (an existing EX line rewritten with a run id; an existing TL
line rewritten with a new `~/` path; the same TL line given a run id after its old path, where only the new hit counts;
the same line with its old path changed to another, which counts); null target (EX₀, TL₀, each SKILL.md at base); null
oracle (the base taken from the build's own text, for EX and TL and for the two SKILL.md files; a pinned digest
perturbed by one digit; the diff itself: one repeated line 250 times beside an inserted line, a pair of 100 repeated
lines on both sides of an edit, which gives one added line with autojunk off and 101 with it on, a form feed inside a
line, and each hit's 1-based line number); a probe deny list that must make the agnostic check exit 1 with hits in EX
and TL. Five case lists, each exact down to the class and length of every hit: the fourteen roots (a lower-case root
name, or one with no closing slash, starts none); the quote rule's lookahead (a slash with a digit or an underscore
after it starts none); the character before a regex literal's slash (a space, an opening bracket, an equals sign, a
comma or a double quote makes a literal; a word character, a dollar sign or a closing bracket makes a division, so the
quote starts a path); where a path token ends; and for a SKILL.md the path rules without the quote rule. Controls, each
green: an id of this family, this doc's own name, a 6-character and a 65-character hex word, a hex word without a
digit, one without a letter, one with capitals, a hex run inside a longer word, a relative path, a URL, a `${…}/tmp/`
template, `../tmp/`, `skills/tmp/notes`, a quote in a regex literal (inline, after a space, at a line's start), a base
name in capitals that no glob matches, a SKILL.md line that quotes `/path/to/the/repo` in single, double and back
quotes beside a `/loop` command, and a rewritten TL line that keeps its old `~/` path. The helpers that judge these
mutants have mutants of their own (see Tautology).
**Tautology.** A non-empty ADD keeps the check from passing over zero lines today (T2); each class has its own planted
line, and each glob its own synthetic name (four of the ten match no listed file today, so names taken from the listing
alone would leave them unchecked). Each bound and each exemption has a control that stays green beside a neighbour that
goes red, so no class reads wider or narrower than this text; the replace exemption has a control whose old text really
holds the hit (the test asserts that the exemption acts), so it cannot pass by matching nothing. The base text comes
from `git show` at the pinned digest, never from the build; the diff engine has its own probe (the pair of 100 repeated
lines on both sides of an edit). A hit prints as file, line, class and length, so a failing run never copies run data
into a log, and a runner refuses a failure output that holds a matched text. Row 11b reads the path class without its
quote rule, so a home or root path in a SKILL.md reads red while the quoted placeholders of its prose stay green. The
constants of this test (rows, plant lines and their lengths, roots, globs, class patterns, word range, the class letters
of each row) each have a pin against this section, so a doc edit the test does not follow reads red (R10). The helpers
that judge a mutant (the two runners, the diff reader, the name lister, the doc and descriptor readers) have faults
planted in them, and each fault must turn its helper red for its own named reason: a runner refuses a mutant that
changes nothing, one that fails for another reason, a changed entry or sample, and a dirty original. A pasted kill note
has no shape a pattern can catch: C-GLUE-09's 09b (K holds nothing after the sha when the note stays absent) catches a
built-in note.
**Residual (open).** A file the build adds reaches only the agnostic check (it scans the plugin tree against the user's
list); a hex word in capitals or glued to an underscore is no whole word of (c); an unquoted absolute path under a
folder outside the fourteen roots escapes (d), and in a SKILL.md a quoted one escapes too (no quote rule there, by
design: the prose quotes placeholders); a regex literal spelled like a root (`/tmp/g`) reads as a path (a false red,
never a false pass); (a) reads letter families only and flags the plugin's own families too (a false red); (e) reads a
base name as a substring, so a line that merely holds one reads red (a false red); a base line that the build moves to
another place counts as added, so a moved line that already holds a hit reads red (a false red: the exemption covers a
rewrite, never a move; today's TL holds such lines); the register rows 14 and 16 stay shared and this claim only reads
the lines.
**Today.** ADD empty in all four files: red.

#### C-GLUE-12 · Both SKILL.md files name the change where their args sit

**Predicate.** (a) In `skills/truth-telling/SKILL.md`, in the one section from `## Step 1` to the next `## ` heading
(none or two such sections read red), the first fenced block that holds `truth-loop.workflow.js` holds, on its lines
from the first one holding `args:` to the block's end, each of `units_regression_files`, `review_resume`, `kill_sha` and
`kill_note` as a whole word (no word character on either side, so kill_sha never passes on kill_shas), and still each
word today's args line names (target, repo, base, context_paths, claims_path, test_hint, constraints, slug,
scripts_dir). (b) In `skills/execute/SKILL.md`, one line of the one `## Step 1` section, or of the first fenced block of
the one `## Step 2` section from its first `args:` line to the block's end, holds `later`, `red` and `unit` as whole
words in any case (units counts as unit, so red never passes on required, unit on community or later on laterals), and
those args lines still name repo, handoff, check_script, units, key, spec, test_ids, legacy_handoff, model, reviewModel,
trailer and build_commands.
**Scope** the two SKILL.md files. **Evidence** E3.
**Rows.**
- 12a the live files after the build: (a) and (b) both hold.
- 12b today's files (`git show` at the base, full sha256 checked): the checks say NO for exactly the four names and the
  line missing, every old name present. It holds today, so it pairs with the live-files row and reads red until that
  row holds.
- 12c a copy of the built truth-telling SKILL.md with `kill_note` renamed `kill_notes` (whole word, every occurrence):
  the built file passes (a), the copy misses exactly `kill_note`.

**Violation.** A new name missing from the block's args lines, or only in the prose around them; an old name dropped;
the line of three words missing, outside its sections, or holding one of them only inside a longer word; a second
`## Step 1` section.
**B_f.** The rows on today's files → red (the four names and the line missing, every old name present).
**Mutants.** each of the four names missing (four mutants); the execute line without `red`, without `later`, with `red`
only inside required, with `unit` only inside community, with `later` only inside laterals; a plural (kill_shas); the
four names only outside the block, and only in a comment line above the first `args:` line of the block; the line moved
to the `## Step 3` section; an old name dropped from each file's args lines (scripts_dir, build_commands), and `key`
dropped from the execute args lines while the Step 1 prose still names it; the first block that names the workflow
holding no `args:` line while a later block holds every name (red: the first such block is the one read); a second
`## Step 1` heading, or none, in the truth-telling file, and a second `## Step 2` heading, or no `## Step 1`, in the
execute file (each reads red, never a pick); the rename of the third row, and the same rename with the name also in
prose before the block (every whole-word occurrence changes); null oracle: one expected name or word perturbed
(kill_notez, laterz). Controls, each green: the line written in capitals; a later `args:` line in the same block; a
second block that names the workflow after the first; a block that does not name the workflow before it; `## Step 10`
and `## Step 20` headings (a digit after the number ends the match); the line in the Step 2 block instead of Step 1; a
second block of Step 2 after the first.
**Tautology.** A whole-word match, so `kill_sha` never passes on kill_shas nor `red` on required; the block scope keeps
a name in another section or in the prose from counting, and the names are read from the args lines, never from the
whole file. The sections and the fenced blocks come from test_handoff_anchor.py's own readers (imported, never
copied). The row on today's files (12b) holds today, so it pairs with the row on the live files (12a) and reads red
until 12a holds. Each name, each word, each old name and each section rule has a mutant that turns the row red for
exactly its own reason (the full result must equal the mutant's expect) and a control beside it that stays green.
C-HAN-10 (§0.6) keeps the execute words it pins.
**Residual (open).** An earlier fenced block that holds `truth-loop.workflow.js` and the four names, ahead of the real
call block, passes (the first such block is the one read); three words in one line prove no meaning (E4, §3); the
execute table row "Done = every id green" sits outside the checked region and may keep today's text.
**Today.** red.

---

## 2 · Loophole register (how a build could fake green, and which claim stops it)

| # | Fake-green route | Stopped by |
|---|---|---|
| 1 | A rule that says "later units" with no list, or with own or earlier ids in it, so a unit leaves its own id red | C-GLUE-01 (exact J(L_i)); 01c |
| 2 | The rule in round 0 only, or the fixer told nothing | 01b |
| 3 | The workflow filters verdicts, adds a status or reads an override flag, so a blocked unit reads verified | C-GLUE-03 (b), (e); 03b, 03e |
| 4 | Absent args change a prompt (a default list, a stray K, a dedupe), so cached steps re-run or drift | C-GLUE-02, C-GLUE-04 |
| 5 | A bad kill_sha read as absent: the re-run replays every cached answer, no judge runs live, the handoff ships stale verdicts (T8) | C-GLUE-05 |
| 6 | K on fewer than four prompts: a cached judge or re-check verdict stands in for a live one | C-GLUE-09 |
| 7 | K on a prompt before the review's end: the review re-runs and a lane reviewer rewrites the merged kill rows | C-GLUE-09 (every other call equal) |
| 8 | The handoff pins the pre-kill head: the execute loop works from claims without the kill rows | C-GLUE-10 |
| 9 | A file dropped by base name or suffix: a same-named file of this family leaves claims_check and the lock | 06c |
| 10 | The filter also cuts the lanes' run: an earlier slice's regression goes unseen | C-GLUE-07 (e); 07a |
| 11 | A lane's own new test file listed as regression: its tests leave claims_check and the lock | C-GLUE-05 (05l) |
| 12 | The resume line beside the old creation line: a reviewer recreates or resets and loses the dead reviewer's work | C-GLUE-08 |
| 13 | A resume line that allows stash: edits hide and the review "finishes" on a clean tree | C-GLUE-08 (exact RESUME_k) |
| 14 | Run data pasted into the plugin (a file list, a sha, a run id, a note) | C-GLUE-11; 09b |
| 15 | Tests take the build's own prompts as the expected value | §0.4 (EX₀ and TL₀ by git show at the pinned digests) |
| 16 | A check over zero calls or zero lines passes | §0.4 counts; C-GLUE-11 (non-empty ADD) |
| R1 | Residual: a real lens ignores the rule and blocks on a later id anyway | open; fails closed (a false block, not a false pass); the orchestrator reads `blocking` |
| R2 | Residual: a real lens calls an own red id "later" | narrowed: the list stays closed and exact, and the tests lens still names the unit's own ids; open (no E4 here) |
| R3 | Residual: a listed file in fact holds this family's tests (a workflow script cannot read files) | in part: 05l, 05m; a file a lane edits stays allowed (Q4) |
| R4 | Residual: kill_sha names a commit other than the review branch head | open: the child runs no git of its own here; write_handoff stores the value as given (Q5) |
| R5 | Residual: a given test_command still runs the listed files, so the handoff lists their ids while their files go unhashed | open: the orchestrator's command; C-TRUTH-31 keeps it byte for byte |
| R6 | Residual: in resume mode a lane whose worktree never got made cannot follow "already exists" | open: review_resume assumes every lane started |

---

## 3 · Out of scope
- The judge rules (per-lane coverage, round cap, FAIL-OPEN / FAIL-CLOSED tag, the owner route): their own design.
- Any edit to truth_gate.py, gate_phase.py, pipeline.workflow.js, claims_check.py, write_handoff.py or check_handoff.py
  (the last three carry pins above). The build's diff touches only EX, TL and the two SKILL.md files: a build-review
  item (the rules lens and the orchestrator read `git diff --stat`), not a test-time row. The pipeline passes none of
  the new args, so its child call keeps the C-TRUTH-31 and C-TRUTH-34 shapes.
- What a real agent does with RULE, RESUME_k or K (E4); the workflow cache's own rules (these claims pin the prompt
  bytes, the cache's key).
- Checking kill_sha against git (R4) or a file's claims family (R3).
- review_resume for the single (non-lane) reviewer: refused (05q); it needs its own design.
- Tenant and user isolation: one local user. The analogs here: a unit's rule names only later units' ids; a lane's
  resume line names only its own worktree and branch; K reaches only the four kill prompts.
- handoff-fixtures-claims.md already pins an older EX; its `source_drift` predates this build.

---

## 4 · Open questions for Mike (doctrine step 2: "Mike confirms"; each with the default these claims assume)
1. **Word for word:** pin RULE, RESUME_k and K exactly, so tests compare whole lines, or pin key words only?
   Default: word for word (§0.1).
2. **Ids on both sides:** an id that an earlier and a later unit both list stays must-be-green (green wins), and the
   fixer gets the rule like the builder? Default: yes to both (C-GLUE-01).
3. **Strict values:** throw before any agent on `null`, `""`, a non-boolean review_resume, an empty kill_note or one
   with a line break, review_resume without lanes, and review_resume together with kill_sha? Default: throw
   (C-GLUE-05).
4. **units_regression_files reach:** the files leave the handoff's test files on both branches (with test_command they
   follow the claims_check list, as TL₀'s handoff does) and the derived run command; the arg also works outside lane
   mode; a file a lane edits may be listed? Default: yes to all four (C-GLUE-07; R3 stays open).
5. **kill_sha against git:** check it against the review worktree's HEAD with one more mechanical relay before the
   handoff? Default: not now; it adds a call, and R4 stays open.

Items 6 to 12 come from the review, its re-checks and the equivalents judge: each names a choice the change request leaves
open. Each default below stands in these claims and goes to the owner as a pick; a pick other than the default flips
the rows named.

6. **A `./` spelling of a listed file:** an agent answer that spells a listed file `./tests/test_old.py` keeps it in
   the three checks and the handoff (the letter of §0.1: rel strips only TL's four prefixes; the same holds for
   `tests//test_old.py` and `tests/./test_old.py`), so the checks then read that file's tests beside this family's; or
   the filter also normalizes each answer entry and drops it? Default: the letter (06e-dot, 06e-slash, 07c-dot,
   07c-slash; the other reading flips them to drops).
7. **The review's final list emptied by the filter:** a deliberate throw before the first final check (06h), or a
   fall-back to the tests answer's filtered list? Default: the throw.
8. **A kill_note of spaces only:** passes, and K ends in those spaces (§0.2 asks only for a non-empty string; 05au-blank,
   09l), or throws like an empty note? Default: passes.
9. **kill_note length:** no cap (09j carries 200,000 characters on four prompts), or a cap? Default: no cap.
10. **A moved base line (C-GLUE-11):** counts as added, so a moved line that already holds a hit reads red (a false red,
    never a false pass), or the old-hit exemption also covers a move? Default: counts as added.
11. **The execute SKILL.md table row "Done = every id green" (C-GLUE-12):** stays outside the checked region, so it may
    keep today's text, or the check reads it too? Default: outside.
12. **A quoted path in a SKILL.md (C-GLUE-11, row 11b):** class (d) reads a SKILL.md without its quote rule (the
    prose quotes placeholders), so a quoted absolute path under a folder outside the fourteen roots escapes this check
    (a false pass; a path under the fourteen roots still reads red, and the agnostic check still scans the tree
    against the deny list), or the quote rule reads a SKILL.md too, with a placeholder exemption? Default: no quote
    rule in a SKILL.md.
13. **Owner picks after the truth loop** (2026-11-17: the owner picked items 6 and 12 in one selector, with a
    before/after example each; both picks equal the defaults above, so no row changes): (a) item 6, the letter: an
    answer entry spelled `./x`, `x//y` or `x/./y` stays in the list (rows 06e-dot, 06e-slash, 07c-dot, 07c-slash);
    (b) item 12, no quote rule in a SKILL.md, plus a hand scan of each build's added SKILL.md lines for a quoted
    absolute path before the build ships. Items 1 to 5 and 7 to 11 keep their defaults without a pick: the change
    request, a loophole line or a row settles each one, or its fail side holds no false pass.

Review choices that stand as defaults, listed for the owner, who may reopen any (the re-check marked them INVENTED;
each fails closed): a run reads from a unit only key, spec and test_ids, a copy or spread included (C-GLUE-03 (e)); a
refusal names the bad arg and no other new arg (C-GLUE-05); class (d)'s fourteen roots, the rewrite exemption, and no
matched text in a failure output (C-GLUE-11); one Step 1 and one Step 2 section, whole-word names (C-GLUE-12).

---

## 5 · Tests, fixtures and the claims map
- **Fixtures:** one descriptor per claim at `fixtures/known-bad/C-GLUE-NN.<lane key>.json` holding every row this doc
  names (a rows-listed guard, R10: a row the list lacks, or a listed row the descriptor lacks, reads red), each with
  `why`, `setup`, `expect` and `today`, plus the claim's mutants. No absolute path of any machine; inner ids use
  invented families (`C-ACME-…`), never another id of this family.
- **Tests** cite `@claim C-GLUE-NN` and carry the id in the test name; they import the stubs from
  `test_handoff_anchor.py` and `test_truth_child_changes.py` (never a pasted copy).
- **Claims map**, run from the repo root: `python3 -I plugins/truth-loop/skills/truth-telling/scripts/claims_check.py
  --root . --claims plugins/truth-loop/docs/specs/loop-glue-claims.md --tests <each new test file> --fixtures
  plugins/truth-loop/fixtures/known-bad --id-pattern 'C-GLUE-[0-9]+' --map-out
  plugins/truth-loop/docs/specs/loop-glue-claims-map.json`. Without tests it reports the 12 claims as orphans without
  known-bad files (exit 1, expected).
- **The build edits EX:** the round's execute loop runs from a copy of EX₀ kept outside the repo (as handoff-anchor §6
  did), so no builder edit reaches the run that judges it. The round's lanes run the §0.6 files beside their own.

## 6 · Lane split (test lanes run at the same time, one author each; claim ids disjoint)
| Lane key | Claims | New test file |
|---|---|---|
| execute | C-GLUE-01, -02, -03 | `skills/execute/scripts/test_loop_glue_execute.py` |
| child-args | C-GLUE-04, -05 | `skills/truth-telling/scripts/test_loop_glue_child_args.py` |
| child-files | C-GLUE-06, -07 | `skills/truth-telling/scripts/test_loop_glue_child_files.py` |
| child-kill | C-GLUE-08, -09, -10 | `skills/truth-telling/scripts/test_loop_glue_child_kill.py` |
| static | C-GLUE-11, -12 | `skills/truth-telling/scripts/test_loop_glue_static.py` |
