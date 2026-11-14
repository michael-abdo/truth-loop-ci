# Truth phases — design elements (build step 7, second slice)

Design doc for the second slice of build step 7 (`pipeline.workflow.js`, "each behind `resume`"): the
phases claim → test → review → handoff, the four stages the truth loop
(`skills/truth-telling/scripts/truth-loop.workflow.js`) already runs, joining the spec-box phases of
slice 1 behind the same driver, `gate_phase.py` (`gate-phase-design.md`, gate-phase spec Non-goals).
Each phase leaves one ledger `gate` row whose status comes from its checker's exit code. PIPELINE.md
decisions cited: D-PIPE-STAGES = the stage table (rows "Agents · Claim" and "Agents · Test": gate and
checker), D-PIPE-LEDGER = the ledger section (`resume` skips a box only when its latest gate passed on
the bytes now on disk), D-PIPE-BUILD = build order step 7, D-PIPE-INVARIANTS = I2, I3, I4, M1,
D-PIPE-AGNOSTIC = CLAUDE.md §1. Closes the gaps CONFORMANCE.md names in BOX-05, BOX-06 and
(for claims, tests and review) INV-I2; INV-I3's fixture proof waits for the build slice (E-TRUTH-03). Draft for sign-off; nothing here builds yet.

#### E-TRUTH-01 · One child run, four driver rows, a thin checker script per phase
Cites decision D-PIPE-BUILD (step 7: phases "each behind `resume`") and D-PIPE-STAGES. Decision:
`pipeline.workflow.js` calls `truth-loop.workflow.js` once as a child workflow (the runtime allows one
nesting level), hands it the spec path (`spec_path`), and takes from its result only where the work
sits: the review branch and worktree. It then runs each of the four checkers itself, through
`gate_phase.py`, in order. A phase row is never copied from the child's result: the child's own
checks are advice, the parent's re-run decides (D-PIPE-STAGES: no agent-reported success). One script,
`truth_gate.py <claim|test|review|handoff>`, wraps the existing checkers so each phase has one argv
and one exit code; the existing checkers keep their bytes. Why this one: the truth loop already
carries the stage prompts, the model fallbacks, the lanes, the second judge and 470 + 185 locked
tests, and `truth-telling` must keep working alone (step 8); one copy of those prompts cannot drift.
What the other costs: running each stage inside the pipeline workflow copies about 500 lines of
prompts, lanes and fallbacks into a second file that must change in step with the first, and
two paths to one handoff. What this one costs: the gates run after all four stages, not between
them, so a claim gap costs a test-authoring run before it shows (the child already throws before the
handoff on a spec finding, so the loss stays bounded to one round); and a child that throws hides its
stage (E-TRUTH-08 recovers it from the checkers).

#### E-TRUTH-02 · Claim gate: every requirement has a claim
Amended 2026-11-14 (spec revision 5, finding X-2): through the driver a missing or unreadable spec never reaches `claims_check` (`drive` refuses first, so the run stops at `claim` with no row), so the sentence reads "a fail row or a refusal, never a pass or a skip". Re-sign-off pending.
Cites decision D-PIPE-STAGES (row "Agents · Claim": M1, every requirement ↔ ≥1 claim; checker
`claims_check --spec`) and D-PIPE-INVARIANTS (M1). Checker: `truth_gate.py claim` runs
`claims_check --spec <spec>` and exits 0 only when the four spec findings are all empty
(`uncovered_requirements`, `unknown_covers`, `claims_without_covers`, `unpinned_spec`). A finding
about a test or a fixture does not fail this row: it belongs to the next phase. Exit 2 from
`claims_check` (spec missing, unreadable, binary or id-less) is a fail row or a refusal, never a pass or a skip. Pass/fail:
delete one `Covers` line from the claims doc and the claim row reads `fail` naming the requirement.

#### E-TRUTH-03 · Test gate: claim ↔ test, and red today
Amended 2026-11-14 (spec revision 4, finding W-4): the test row cannot see the handoff and, before a build, cannot tell a fixture from missing code, so it checks that each claim has a failing test and the handoff row compares the ids; the fixture-swap proof waits for the build slice. Re-sign-off pending.
Cites decision D-PIPE-STAGES (row "Agents · Test": claim ↔ test, known-bad present) and
D-PIPE-INVARIANTS (I3, M1). Checker: `truth_gate.py test` runs `claims_check` without `--spec` (so
its output keeps today's bytes) and then the red-today proof. The proof runs in a scratch copy: the
locked tests must fail today on the code as it stands, and each claim must have at least one failing
test that cites it; the handoff gate compares the failing ids with the ids the handoff lists. Exit 0
only when both parts pass. A fixture-swap run (each red claim's tests rerun with its known-bad fixture
replaced by a sample the test accepts) joins with the build slice; until then a fixture counts when
its file exists. The ids
come from `pytest --collect-only` and one real run, never from an agent's list (the loop's 2026-11-10
lesson). Pass/fail: replace one known-bad fixture with a file that passes its test and the test row
reads `fail` naming that claim id.

#### E-TRUTH-04 · Review gate: a different model, and a second judge on kept-green mutants
Cites decision D-PIPE-INVARIANTS (I2: the reviewer did not author; R18: a second judge) and
D-PIPE-STAGES. Checker: `truth_gate.py review` reads the facts the child leaves in one file, written
by script from the child's structured answers: the authors' and reviewer's model names, the
re-check record (claims the reviewer added or changed, checked by a model that is neither reviewer nor
test author) and the second-judge record (every mutant the review kept green). Exit 1 when the
reviewer's model equals the claims author's or the tests author's model (the fold slice 1 uses: one
trimmed, lower-cased name inside the other counts as equal), when the re-check found a contradiction,
or when the judge lists a survivor. Today the child falls back to an author's model and only flags
`independence_ok`; here that flag becomes a failed row. Pass/fail: run a round whose reviewer fell
back to the tests author's model and the review row reads `fail`, with both names in its report.

#### E-TRUTH-05 · Handoff gate: written by script, readable, fixtures locked
Cites decision D-PIPE-INVARIANTS (I4: locked tests and fixtures) and D-PIPE-STAGES. Checker:
`truth_gate.py handoff` runs `check_handoff` on the handoff file the child wrote with
`write_handoff.py --fixtures`, and exits 0 only when `check_handoff` reads ok and the file is version 2
(fixtures locked). A version 1 handoff, which `check_handoff` still reads as ok with "fixtures
unlocked", fails this row. The ids and hashes in the file come from the script, never from an agent.
Pass/fail: edit one byte in a locked fixture after the handoff and the handoff row reads `fail`.

#### E-TRUTH-06 · Resume on agent-made bytes
Amended 2026-11-14 (spec revision 5, finding X-2): a `claim` pass row with a blank `model` makes `claim` a hit while no claims author can be named (E-TRUTH-07), so a miss below claim resumes the child at tests only when the claim row names the claims author, else the whole child. Re-sign-off pending.
Amended 2026-11-14 (spec revision 4, finding W-4): the claims map is not a pure function of the claims doc and the test files (an id pattern and the files a `source:` pin names also feed it, and a hand edit can keep its `hash`), so a resume must see its bytes. Re-sign-off pending.
Cites decision D-PIPE-LEDGER. A phase skips only when its latest gate passed on exactly these input
files, as slice 1 does (E-GATE-03). The input lists, all repo-relative and all expanded by a script
(sorted, never an agent's list):

| Phase | Input bytes |
|---|---|
| claim | the spec, the claims doc |
| test | the claim inputs, the claims map, every test file the claims map names, every fixture file |
| review | the test inputs, the review-facts file |
| handoff | the review inputs, the handoff file |

Each row's inputs hold the rows above, as D-PIPE-LEDGER asks, so one edit re-runs that phase and every
one below it: a spec edit re-runs the spec-box phases of slice 1, then all four; a test edit re-runs
test, review and handoff and leaves claim alone; a fixture edit the same. The parent asks
`--resume-only` for all four first; four hits end the run with no child call. A miss at claim runs the
whole child; a miss below claim runs the child resumed at tests when the claim row names the claims author (E-TRUTH-07), else the whole child (its `claims_branch` and `claims_sha`
arguments). A review that edited claims or tests means the claim and test rows hold the reviewed
bytes: a reader cannot see the pre-review state, and does not need to, since the bytes shipped are the
bytes gated.

#### E-TRUTH-07 · The authors' models sit in the rows
Cites decision D-PIPE-INVARIANTS (I2) and D-PIPE-LEDGER (the gate row's `model` column). Slice 1's
`--inspection` rows name two models (E-GATE-05). Here each checker row names the model that made its
inputs: claim = the claims author, test = the tests author, review = the reviewer, handoff = blank (a
script wrote it). The driver gains one optional `--model` for checker rows; status stays the exit
code (E-GATE-02), and the I2 refusal of E-GATE-05 stays on `--inspection` rows only. The review row's
report prints all three names and the re-check model, so `ledger.py log` shows on its own that claims,
tests and review ran on different models, or shows the row that did not.

#### E-TRUTH-08 · The first failing phase ends the run
Cites decision D-PIPE-STAGES ("a red gate blocks the next box") and E-GATE-06's stop rule. The
workflow runs claim, test, review, handoff in order; the first row whose exit is not 0 ends the run and
the result names it in `stopped_at`; no later phase writes a row, even when the child produced its
files. A driver refusal, a void relay answer, or a child that throws ends the run the same way, and
the child's error text travels in the result as `child_error`. After a throw the workflow probes the
four checkers in order and names the first that does not pass (a missing file counts as not passing),
so `stopped_at` still names a phase. The workflow never throws past `stopped_at`; only a bad
argument throws, before any agent runs. A fail leaves the earlier passes in the ledger, so the next
run resumes at the failed phase.

## Non-goals
- Everything after the handoff: build, infra-proof, codebase, staging, owner test, demo, trail.
- The tier knob: every run starts all four phases; tier C's lighter path joins later (gate-phase spec,
  same non-goal).
- Design sign-off and the trail lint (separate slices).
- Turning review findings into ledger `item` rows (I2's "every finding closes"); the review-facts file
  holds them for now.
- Running the stages inside `pipeline.workflow.js` (the option E-TRUTH-01 rejects), or a stop between
  stages of the child (a `stop_after` argument).
- Changing `claims_check`, `write_handoff` or `check_handoff` output; the new script only wraps them.

## Open questions
Each default states what the build does until the owner decides.

- Where do the gates read the bytes, and where do the rows land? The child leaves its work on its own
  branches. Default: after the child returns, the workflow fast-forwards the feature branch to the
  review branch with one mechanical `--ff-only` step and runs the driver on that tree; it merges
  nothing else and refuses when a fast-forward is impossible. Alternative: gate inside the review
  worktree, which holds its own ledger copy and splits the record.
- Should the child get a `stop_after` argument so a claim gap stops before tests are authored?
  Default: no in this slice; the cost is one round (E-TRUTH-01). Revisit when a real gap wastes one.
- Should the tests author have to differ from the claims author? Default: no; the doctrine asks for a
  separate agent, and only the reviewer must differ in model (E-TRUTH-04).
- Should the driver take a folder as an input? Default: no; a script expands fixtures and tests to
  files (E-TRUTH-06).
- Does a handoff-only miss rerun the child? Default: it reruns the child resumed at tests; a
  handoff-only start waits until the child offers one.
- Where does the red-today proof run? Default: a scratch copy under the system temp folder, deleted
  after, so the tree under gate never changes during the check.
