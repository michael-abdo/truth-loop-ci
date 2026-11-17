# Loop glue slice B — design elements (judge rules in code)

Design doc for the second slice of the loop-glue port. Slice A (`docs/specs/loop-glue-claims.md`,
C-GLUE-01..12) moved the run-copy args into the plugin: `units_regression_files`, `review_resume`,
`kill_sha`, `kill_note`, and the later-unit rule in `execute.workflow.js`. Three judge rules stayed
outside the plugin: they live only as words in a `kill_note`, which the orchestrator writes by hand
each round and which reaches four prompts through the KILL line. The code still throws on ANY judge
survivor (`truth-loop.workflow.js`, the `equiv.survivors.length` throw), trusts the judge to report
what it did not run, and holds no round number. Two runs used these rules (slice 2: 6 judge rounds;
slice A: 3 rounds) and both reached 0 survivors, so the owner route never ran through code.
PIPELINE.md decisions cited: D-PIPE-ROUNDCAP = step 7, slice 2 "Round cap" bullet; D-PIPE-INVARIANTS
= I2 (severity rule: only a contradiction, a fail-open, an untestable line, a missing id or Pass/fail
line, or a project name blocks); D-PIPE-AGNOSTIC = CLAUDE.md §1. Draft for sign-off; nothing here
builds yet.

Every element below hangs on a new optional arg. With every new arg absent, each prompt, schema,
label, log line, throw and result stays byte for byte today's (the C-TRUTH-34 and C-GLUE-04 rule),
and `truth_gate.py` keeps its bytes unless E-GLUEB-03's option (a) wins.

#### E-GLUEB-01 · Per-lane coverage, counted in code from saved runs
Amended 2026-11-17 (owner pick B). The first sign-off question overstated the first text: as first
signed, a judge that skipped a lane and reported it as run, or reported `planted 0`, read clean. The
owner then picked a check that reads the judge's saved runs. Re-sign below.
Cites D-PIPE-ROUNDCAP (the judge reports planted / run / unrun per lane; a lane with unrun faults
counts as a survivor). Decision: with the new arg `judge_round` present, the judge schema gains a
required `coverage` list, one entry per lane (`lane`, `planted`, `run`, `unrun`, `why`; one entry
`lane: "all"` outside lane mode), and a second new arg, `judge_runs_dir` (required with
`judge_round`: an absolute path outside every repo, fresh per round), names where the judge saves its
runs: per planted fault, one patch file and one file holding the output of the run of that fault's
rows, under `<judge_runs_dir>/<lane>/` (names in E-GLUEB-06). The judge prompt's read-only and
worktree rules exempt that folder by name. After the judge answers, a mechanical relay step runs the
counting script (E-GLUEB-06) on the folder and answers with the JSON it printed; the code reads the
relay's answer back (the pattern `writeFacts` uses for its echo) and adds one survivor, tag FAIL-OPEN,
mutant text `lane <key> unchecked: <why>`, for each lane where: the judge reports `unrun` above 0;
the coverage list leaves the lane out; a count reads negative, or `run` above `planted`; the script's
count of complete pairs differs from the judge's `run`; or, in round 1 only, `planted` reads 0 (a
frozen round may plant 0 new faults). A relay answer that does not parse, or a script exit other
than 0, counts as every lane unchecked. Why this one: a judge that skips a lane quietly now leaves a
folder short of its own count. What the other costs: trusting the judge's counts (the first text)
lets a quiet skip read clean; re-running every fault by script catches faked files too but adds the
faults' run time to every round, unmeasured. What this one costs: a judge that writes fake patch and
output files still reads clean, and a judge that plants too few faults in round 1 (at least 1 per
lane) still passes; one new script and one relay call per judged round. Pass/fail: a judge answer
with `planted 25, run 25` for lane `x` and an empty `<dir>/x/` ends the run with one survivor naming
lane `x`; with `judge_round` absent the run makes no relay call and ends as today.

#### E-GLUEB-02 · The round cap as args
Cites D-PIPE-ROUNDCAP. Decision: two args, `judge_round` (integer ≥ 1) and `judge_cap` (integer ≥ 2,
default 3). Round 1 plants fresh. A round from 2 up to `judge_cap - 1` uses the FROZEN set: it
re-plants the last round's survivors and plants new faults only on lines the kill commits added
(`git diff <last judged sha>..<kill_sha>`; the last judged sha comes in a third arg,
`judge_base_sha`, required from round 2). Round `judge_cap` = CONFIRM ONLY: re-plant every earlier
survivor, plant nothing new, a fresh idea goes in `summary` as an owner note. The prompt words come
from the code by round, so the orchestrator's `kill_note` carries only the round's facts (paths,
shas), never the rules. The round number never enters the review-facts file (`truth_gate.py facts`
builds it in a fixed shape from the review answer; C-TRUTH-11/13 pin that shape). Why this one: the cap number belongs to the run, not to the
plugin (slice 2 froze at round 5, slice A at round 2). What the other costs: a fixed cap in code
fits one run's size. What this one costs: the orchestrator still counts rounds and passes the number;
a wrong number shows only in the prompt text. Pass/fail: `judge_round: 3, judge_cap: 3` gives the
judge the CONFIRM ONLY words and no plant step; `judge_round: 4, judge_cap: 3` throws before any
agent call, naming `judge_round`.

#### E-GLUEB-03 · FAIL-OPEN / FAIL-CLOSED tag and the owner route
Cites D-PIPE-ROUNDCAP (FAIL-OPEN blocks and gets kill rows; FAIL-CLOSED goes to the owner as a pick
with a default) and D-PIPE-INVARIANTS (I2). Decision: with `judge_round` present, each survivor in the
judge schema carries `fail: "open" | "closed"`. The code splits the end of the review:
- any FAIL-OPEN survivor before the cap: today's throw (kill rows, then resume);
- at the cap, every survivor (open or closed), and before the cap every FAIL-CLOSED survivor: an
  owner pick, never another kill round.
Two options for where an owner pick goes (the open choice, Q1):
- (a) **Picks in the facts and the review gate.** The child writes the handoff, returns
  `owner_picks` in its result, and writes them into the review-facts file as a new slot;
  `truth_gate.py review` reads the slot and fails the row with `owner_picks_open` until a claims §4
  item records each pick. Touches `truth_gate.py` facts and review gate (C-TRUTH-11, -13, -29, -33,
  -37 pin those).
- (b) **Child only.** The child still throws when any survivor remains (today's stop), but the throw
  text splits blocking survivors from owner picks, each tagged, so the orchestrator routes them by
  hand as in slices 2 and A. `truth_gate.py` keeps its bytes.
Why (b) first: it moves the rules into code without touching slice 2's gate family, and the route by
hand has worked twice. What (b) costs: the owner route stays a human step the code cannot check.
What (a) costs: a second family of locked tests changes, and a new facts slot needs its own truth
round. Pass/fail (b): a cap-round answer with one FAIL-CLOSED survivor throws a message that names it
under `owner picks:` and names no kill row; a round-2 answer with one FAIL-OPEN survivor throws
today's message plus its tag. How a run ends under (b): after a cap-round throw, the orchestrator
records each owner pick in the claims doc's section 4 with its default, then re-runs the same
`judge_round` with a new `kill_sha`; the judge reads section 4, so a recorded pick reads equivalent and
the run reaches its handoff (slice 2 ended this way: its round-5 leftovers became section 4 items 7 to
10, and round 6 confirmed 0 survivors). Option (a) needs its own design and sign-off, since it
re-opens locked gate tests.

#### E-GLUEB-04 · A blind spec lens in the build loop (the sample-copy gap)
Cites D-PIPE-INVARIANTS (independent checks) and two runs: the slice 2 truth step copied 67 of 130
added lines from its test file's sample build; slice A's build copied 6 of 64. Each glue test file
holds a full sample build, so a build that copies it passes even where the sample and the tests
share one misreading. Both times a by-hand review on another model, reading the spec alone, found 0
breaks but 3 to 4 wording gaps each. Decision: a new optional arg `blind_lens` in
`execute.workflow.js` adds a fourth lens after the three: model = one the handoff's `authored_by`
does not name for tests, prompt = read the claims doc and the diff, never a test or fixture file
until its findings sit in a scratch file, probe the build with its own stubs, tag each finding
FAIL-OPEN / FAIL-CLOSED / GAP. A FAIL-OPEN finding blocks like any lens; GAP findings go to the
row's minor notes. With `blind_lens` absent the run keeps three lenses and today's labels (C-HAN-09).
Why this one: it did the job twice by hand at about a tenth of a build's tokens. What the other
costs: moving samples out of the test files keeps them readable (the builder can open any file).
What this one costs: "never read the tests first" stays a prompt rule; the code cannot see the order.
Pass/fail: with `blind_lens: true`, a unit's verdicts hold four entries and the fourth label names
the lens; a FAIL-OPEN finding gives `blocked` after two fix rounds as today.

#### E-GLUEB-05 · A test gap the builder cannot fix
Cites the slice A build: its tests lens found a gap only a test author may close (a missing row), the
fixer correctly left the locked files alone, and the unit read `blocked` after two fix rounds that
could not help. The orchestrator then sent the gap to a test author by hand. Decision: no code
change in this slice. The execute SKILL.md gains one line: a `blocked` unit whose every blocking
item names the test author goes to a test-author round, then a relock, then the orchestrator's own
run; the build stays as committed. A new status or a skipped fix round would break C-HAN-09 and
C-GLUE-03. Pass/fail: the SKILL.md line exists in the section that lists the statuses.

#### E-GLUEB-06 · The counting script
Added 2026-11-17 (owner pick B for E-GLUEB-01). Decision: a new script
`skills/truth-telling/scripts/judge_runs_check.py <dir>`, stdlib Python, read-only. For each lane
folder under `<dir>` it counts the fault ids that have both `<id>.patch` (not empty) and `<id>.out`
(not empty, and holding a result line the project's test command prints: a count of passed or failed
tests; the claims define that line without one runner's words), and prints one JSON object naming,
per lane, the complete pairs, a patch without its output, an output without its patch, and an output
with no result line. Exit 0 on a readable folder; exit 2 when the folder does not exist or holds no
lane. It never runs a test and never writes. It arrives through this slice's truth round (claims,
tests, review, handoff), as the plugin's CLAUDE.md §2 requires for a new script. Pass/fail: a folder
whose lane `x` holds 3 complete pairs and 1 patch alone prints 3 pairs and 1 patch-only entry for
`x`, exit 0.

## Non-goals
- No change to slice A's args or to the KILL line.
- No round counter kept by the plugin across runs; the orchestrator passes the round.
- No automatic kill-row author: kill rows stay a separate test-author agent, never the builder.
- No change to the spec-box phases (slice 1).

## Open questions (each with the default this design assumes)
1. **Where an owner pick goes (E-GLUEB-03):** (a) facts slot + review gate, or (b) child only, routed
   by hand? Default: (b) now; (a) as its own later slice.
2. **Round cap default (E-GLUEB-02):** `judge_cap` 3 (slice A's shape: frozen at round 2, confirm at
   3), or larger? Default: 3; a run may pass its own. Slice 2 does not fit either number: it planted
   fresh in rounds 1 to 4, froze in round 5 and confirmed in round 6, because the cap rule arrived
   mid-run; a cap of 6 under this design freezes from round 2. Settled without a pick: the default
   applies only when a run leaves the arg out, and a low cap fails closed (more picks reach the
   owner, never a silent pass).
3. **Blind lens (E-GLUEB-04):** an opt-in arg the pipeline passes, or on by default? Default: opt-in.
   Settled by C-HAN-09 (b)/(c) and C-GLUE-03: a run keeps three lenses, today's labels and the four
   statuses, so on-by-default turns locked tests red. The build of E-GLUEB-04 also updates the execute
   SKILL.md lines that say "three adversarial lenses", and its added SKILL.md lines get the
   quoted-path hand scan (loop-glue claims section 4 item 13(b)).
4. **Spec gaps the blind reviews found** (slice 2: phase list, `skipped` after `plan_failed`, null
   error, entry order; slice A: which message wins for a bad lane plus a bad new arg, "whitespace",
   mixed-type ids): fold into the next revision of each claims doc, not into this slice. Default: yes.
   Settled by the I2 severity rule: wording gaps never block; each goes in as an open question with a
   default.
5. **Q1 settled the same way:** the owner's rule fixes what happens to a leftover (fail-closed goes to
   the owner as a pick with a default; the last round only confirms); only the storage place stays
   open, and (b) fails closed (the child still stops). So the one owner act left: the sign-off of
   E-GLUEB-01..05 (signed 2026-11-17).
6. **How E-GLUEB-01 checks the judge's counts** (asked 2026-11-17 after the sign-off question
   overstated the first text): (A) trust the counts, (B) count saved runs by script, or (C) re-run
   each fault by script? Owner picked B; E-GLUEB-01 amended and E-GLUEB-06 added, both re-signed.
