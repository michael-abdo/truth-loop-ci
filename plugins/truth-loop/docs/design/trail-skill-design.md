# The `trail` skill — design elements (the thin wrapper that runs the trail phase end to end)

Design doc for the `trail` skill, the third thin wrapper of build step 8 ("skills `specify`, `pipeline`, `stage`,
`trail` as thin wrappers", `PIPELINE.md:279`; "Add at the edges (B)", `PIPELINE.md:289`). The trail phase exists and
stays: `trail_gate.py` (verbs `derive` and `drive`), the workflow's `trail` arg and its Trail phase, and
`ledger.py pills --with-trail`. `docs/design/trail-design.md` (E-TRAIL-01 to E-TRAIL-08) lists this skill as a
non-goal, "a separate later row on the board" (`docs/design/trail-design.md:237-238`). This design adds only that
skill. It changes no check, no script, no flag and no workflow.

The skill follows the house shape of the first two wrappers (`docs/design/specify-skill-design.md`, E-SPEC-01 to
E-SPEC-11; `docs/design/stage-skill-design.md`, E-SSK-01 to E-SSK-10): one `SKILL.md`, args in, one fixed order, the
first refusal stops, a ledger that holds all state, one table out, a hand-off that prints and starts nothing.

Decisions cited: M1 Trail (`PIPELINE.md:87`: every link pinned to its upstream hash, pills from test results, never
hand edits), I2 (`PIPELINE.md:88`: no agent-reported success), the ledger paragraph (`PIPELINE.md:203-207`: `resume`
skips only on exact bytes; an empty trail reads `unknown`), build step 7 (`PIPELINE.md:236`: the trail comes last),
build step 8 (`PIPELINE.md:279`, `:289`), D-PIPE-AGNOSTIC (`CLAUDE.md:3-6`). Draft for sign-off; nothing here builds
yet.

## What exists, what stays, what changes

| Piece | Today (file:line) | In this design |
|---|---|---|
| Trail checker | `skills/pipeline/scripts/trail_gate.py:4-5` (`derive`, `drive`); `derive` writes nothing (`:7-9`); a bad call exits 2 with one refusal object (`:16-17`) | stays; the skill calls both verbs as they stand |
| Trail phase | the workflow's `trail` arg (`skills/pipeline/scripts/pipeline.workflow.js:167-177`) and Trail phase (`:683-694`), run after every other phase of a run that has not stopped (`:696-697`) | stays; the skill is its caller |
| Pill read | `skills/pipeline/scripts/ledger.py:282-286` (`pills --with-trail` adds `trail` per element) | stays; the skill reads it for the table |
| Phase rules | `docs/design/trail-design.md:35-227` (E-TRAIL-01 to E-TRAIL-08): seven boxes green first, derived edges, pins, orphans, the arg, the pill | stay; the skill cites them and restates none |
| Resume probe | `skills/pipeline/scripts/gate_phase.py` with `--resume-only` (the workflow runs the same call, `skills/pipeline/scripts/pipeline.workflow.js:628`) | stays byte for byte; the skill calls it read-only and writes no row |
| Interactive route | none; `ls skills` shows `design-docs execute pipeline truth-telling` | new `skills/trail/SKILL.md` and nothing else |

#### E-TSK-01 · One skill, args, no script, no checker, no verdict of its own
Cites build step 8 (`PIPELINE.md:279`), I2 (`PIPELINE.md:88`), E-SPEC-01
(`docs/design/specify-skill-design.md:32-45`), E-SSK-01 (`docs/design/stage-skill-design.md:64-77`). Rule: the build
adds `skills/trail/SKILL.md` and no other file under `skills`. It carries YAML front matter (`name: trail`, a one-line
description) and numbered steps in the house style of `skills/execute/SKILL.md`. It calls `trail_gate.py`,
`ledger.py`, `pipeline.workflow.js` and, for one read-only `--resume-only` probe that writes no row, `gate_phase.py`,
all as they stand, and names no other script. It writes no ledger row, no link
row, no `.truth/` file and no report file; the driver and the workflow write those. Args, all from the workflow's own
names:
- required: `repo` (absolute), `slug`, `spec`, `design` (a non-empty list of repo-relative paths),
  `claims_path`, `map_path`, `handoff_path`. The three trail paths have no default here, because the skill passes no
  `truth` arg for them to default from (`skills/pipeline/scripts/pipeline.workflow.js:176-177`).
- optional, passed through: `dashboard` (default true), `max_age_hours`.
- optional, only to satisfy the workflow's required list: `author_model` (default `sonnet`), `inspector_model`
  (default `opus`), `scripts_dir` (default the plugin's `skills/pipeline/scripts`). The placeholder author never
  reaches a row, because step 0 stops before any inspector would run (E-TSK-02). Open question 3 covers the model pair.
It takes no `truth`, `infra`, `codebase`, `qa`, `build_page` or `force_inspection` arg (E-TSK-03). Its verdict on any
step is a script's exit code and first answer line, never its own reading of a file. A call with a required arg
missing stops before any script runs, naming the arg.
Default: as listed. If a later gap needs a script, that script goes through the truth loop and this doc gets a new
element first.
Pass/fail: `git diff --stat` of the build over the slice shows `skills/trail/SKILL.md` as the only added file under
`skills`; `SKILL.md` names no script outside `trail_gate.py`, `ledger.py`, `pipeline.workflow.js` and `gate_phase.py` (only with
`--resume-only`); every command
line in it parses under the real parsers (no `usage` refusal); a call with `claims_path` absent stops with no row and no
file written.
Why: a second path to the same checker could only drift from the phase (D-QA-01 spirit, as E-SPEC-01 argues). What it
costs: the skill's behaviour lives in prose, so its tests read `SKILL.md` and a recorded run.

#### E-TSK-02 · Step 0: no box above the trail may read red, and no inspector may run; the scripts' own checks say so
Cites E-TRAIL-02 (`docs/design/trail-design.md:71-86`), `skills/pipeline/scripts/trail_gate.py:4` (`derive`) and
`:7-9` (reads, writes nothing). Rule: before any workflow call the skill runs `derive` with the same repo, slug,
spec, design, claims, map and handoff paths it will pass later, and reads the one JSON object it prints. It restates no
stage list and no green rule; E-TRAIL-02 holds both, and `derive` applies them.
- exit 2 (a refusal object: `usage`, `bad_path`, `input_missing`, ...; `trail_gate.py:16-17`): the skill stops at
  `call`, prints the refusal's `error` line, and calls no workflow.
- `token` `UPSTREAM_NOT_GREEN`: the skill stops at `upstream`, prints each `detail` record's `stage` and `reason`
  (the record carries both, `trail_gate.py:186`), and calls no workflow. It starts no box and no agent to turn a red
  box green.
- no answer, an answer it cannot parse, or a `token` outside the nine words of `trail_gate.py:19-21`: stop at
  `unknown`, no workflow call.
- any other word (`TRAIL_OK` or a later finding): go on to the probe below. The finding stays for the phase to record.
Then, only after `derive` let the run on, the skill runs the same read-only probe the workflow runs
(`skills/pipeline/scripts/pipeline.workflow.js:628-632`): `gate_phase.py --repo R --slug S --stage spec-inspection
--input <spec> --input <design> ... --resume-only`, with the workflow's input list (the spec, then each design path). It
writes no row and starts no agent.
- any nonzero exit (exit 2 a refusal included), or an answer that reads neither a hit nor a miss: stop at `inspection`
  and print the refusal or the answer. This matches the workflow, which stops on any nonzero exit
  (`skills/pipeline/scripts/pipeline.workflow.js:631-633`).
- a miss (`resume.skip` false; an open finding or moved bytes blocks resume, `PIPELINE.md:203-207`): stop at
  `inspection`, say the spec-inspection row does not cover these bytes, and call no workflow. A run past this point
  would start an inspector and write a row with `--independent-of` set to a placeholder author that never wrote the
  spec (`skills/pipeline/scripts/pipeline.workflow.js:638-639`), against E-SPEC-05
  (`docs/design/specify-skill-design.md:110-127`). The skill starts no inspection itself; that belongs to `specify`.
- a hit: go to step 1.
Default: a refusal, `UPSTREAM_NOT_GREEN`, an unreadable answer and a spec-inspection resume miss stop at step 0; open
question 1 lists the alternative for the first, open question 3 for the last.
Pass/fail: with no `codebase` row, or one byte of the spec edited after its row, the skill prints `stopped_at:
upstream` naming that stage, the ledger holds no new row and no workflow call or agent call happens; with
`claims_path` naming a missing file the skill stops at `call`; a spec edited after its inspection row makes the skill
stop at `inspection` in step 0, run no inspector (no agent call) and add no new row; with a whole fixture step 1 starts.
Why: the workflow runs the spec-box phases before the trail (`skills/pipeline/scripts/pipeline.workflow.js:617-671`),
so a missing or moved box, or an inspector run under a made-up author, would otherwise show only after agents ran; this stop costs no agent and uses the
phase's own words, so no second reading of "green" can exist.

#### E-TSK-03 · Step 1: one workflow call with the trail arg and nothing for any later box
Cites E-TRAIL-07 (`docs/design/trail-design.md:186-205`), E-SPEC-06
(`docs/design/specify-skill-design.md:129-151`), `skills/pipeline/scripts/pipeline.workflow.js:38` (required args) and
`:167-177`. Rule: after step 0 the skill calls the pipeline workflow once with `repo`, `slug`, `spec`, `design`,
`author_model`, `scripts_dir`, `inspector_model`, the pass-through args of E-TSK-01, and `trail: {claims_path,
map_path, handoff_path}`. It passes none of `truth`, `infra`, `codebase`, `qa`, `build_page`, `force_inspection`. The
run then covers `spec`, `spec-inspection` (a resume probe first), `dashboard-match` (forced past resume,
`pipeline.workflow.js:664-671`) and, only when none of them stopped, the Trail phase
(`skills/pipeline/scripts/pipeline.workflow.js:696-697`), which runs `trail_gate.py drive` through one relay agent.
The skill adds no phase, no prompt and no checker. `dashboard` stays true unless the caller gives false; the
workflow then writes a `not_run` entry and no row (`skills/pipeline/scripts/pipeline.workflow.js:666-669`), and the
skill passes false only when the caller says the spec holds no formula. The workflow runs a formula probe first for a
false (`skills/pipeline/scripts/pipeline.workflow.js:26`); when the probe disagrees the call throws, and the skill
reports a stop at `call` with the thrown line, never a pass.
The skill reads the result from the workflow's return: `stopped_at` and the `phases` list (each entry carries
`phase`, `status`, `skipped`, `error`; the trail entry is built at
`skills/pipeline/scripts/pipeline.workflow.js:692`). The trail box counts as done only when `stopped_at` is null and
the last `phases` entry reads `trail` with status `pass`. A return with `stopped_at` set, no return, or a return it
cannot parse reports a stop at that phase (`trail` with `no_driver_answer` when the relay answer was void,
`pipeline.workflow.js:686-690`) and never a pass. A null `stopped_at` with no `trail` entry reads `unknown`.
Default: as stated.
Pass/fail: the recorded call holds the args above and none of the six named; with a whole fixture and a green step 0,
the return's last `phases` entry reads `trail`, status `pass`; a stub return with `stopped_at: dashboard-match`
leaves the table's `trail` row at `not run (stopped earlier)` and no pass anywhere; a void relay answer gives a stop at
`trail`.
Why: one call keeps the skill and a full pipeline run on one code path (E-SPEC-06 argues the same). What it costs:
the skill cannot reorder phases, and a stop in a spec-box phase blocks the trail even when the seven rows read green
(open question 2).

#### E-TSK-04 · Resume: the ledger decides; the skill keeps no state
Cites E-TRAIL-01 (`docs/design/trail-design.md:46-48`: the phase forces past resume), E-TRAIL-03
(`docs/design/trail-design.md:100-104`: an edge already in the table is skipped), E-SPEC-08
(`docs/design/specify-skill-design.md:218-232`), `PIPELINE.md:203-207`. Rule: the skill stores nothing between runs: no
cache of "done", no copy of a token, no file. A re-run repeats step 0 and step 1. The workflow's spec-box phases skip
on unchanged bytes; the trail never skips, because it reads a commit that no hashed file holds; a second green run adds
no link row, because the phase skips edges already written. A stale or unreadable ledger reads as a stop (the driver's
own answer), never a pass.
Default: as stated.
Pass/fail: two runs on identical bytes leave the second run's `spec` and `spec-inspection` rows unchanged and add one
new `trail` gate row, one new `dashboard-match` row (none with `dashboard: false`) and no new `link` row; after one byte moves in a design doc, step 0 stops at `upstream` and no
row is added; the skill creates no file other than the ones the driver and workflow create.
Why: a skill-side "done" would be a second ledger that can disagree with the real one. What it costs: every run pays
step 0 and the relay agents.

#### E-TSK-05 · The answer: one table, the stop named, never a pass without a row
Cites E-SPEC-11 (`docs/design/specify-skill-design.md:267-283`), E-TRAIL-01
(`docs/design/trail-design.md:35-69`), E-TRAIL-08 (`docs/design/trail-design.md:209-227`),
`skills/pipeline/scripts/ledger.py:282-286`. Rule: the skill ends with one table of rows `step · result · where`, in
this order: step 0, `spec`, `spec-inspection`, `dashboard-match`, `trail`. Each result comes from a script or from the
workflow's `phases` list, never from agent text:
- `spec`, `spec-inspection`, `dashboard-match`: the entry's `status` and `skipped` (a resume hit reads `skipped (same
  bytes)`; a `dashboard: false` run reads `not run (no formula)`).
- `trail`: `pass` only when the `phases` entry has status `pass` and a read-only `derive` run after the workflow
  returns `TRAIL_OK` with an empty `detail`. A `derive` answer that differs from the row (a file moved in between)
  reads `unknown` with both words named. A trail that never ran reads `not run (stopped earlier)`. An unreadable
  result reads `unknown`. No row reads `pass` without a matching gate row.
Below the table: the `token`, then each `detail` record in words (a finding names its edge, stage or orphan: `kind`,
`id`, `missing`, `neighbour`; `docs/design/trail-design.md:161-182`), then, on a pass, the element counts from `ledger.py
--repo R --slug S pills --with-trail` (traced, broken, unknown) and the ids of any element not `traced`. On a stop, the
`stopped_at` stage and its error line. It claims no gate the run did not execute.
Default: as stated; `derive` after the run, not the workflow's return, supplies the token, because the Trail phase
keeps only status and error in `phases` (`skills/pipeline/scripts/pipeline.workflow.js:692`); open question 4.
Pass/fail: for a pass run, a block run (a planted orphan) and a stopped-early run, the answer holds one row per stage
in the order above; no row reads `pass` for a stage whose driver status was not `pass`; a pass `phases` entry beside a
red `derive` reads `unknown`; the pill counts come from the pills output and add up to the elements listed.
Why: the owner reads one answer and acts on it; prose summaries let a red stage hide in a sentence.

#### E-TSK-06 · A red trail is reported, never repaired
Cites E-TRAIL-03 (`docs/design/trail-design.md:102-104`: a hand-written link stays red until explained in a new
slug), E-TRAIL-05 (`docs/design/trail-design.md:144-159`: no `--accept`, no refresh of a stale pin except a new run
after the upstream boxes re-ran), `PIPELINE.md:127-128`. Rule: on any non-pass word the skill prints the finding
(E-TSK-05) and stops. It starts no fix agent, retries nothing, edits no spec, claim, map, test or handoff, writes no
link row by hand, and offers no flag that accepts a pin. For `PIN_STALE` and the other pin words it says what the
phase says: the pin clears after the upstream box re-ran and the trail runs again. For `LINK_HAND_WRITTEN` it says the
row stays red until the row is explained in a new slug. The fix belongs to the box that owns the artifact, started on
its own owner's word.
Default: report only.
Pass/fail: with a planted `PIN_STALE`, `ORPHAN` and `LINK_HAND_WRITTEN` fixture, the run leaves the working tree and
the link table as before (`links_written` zero, no commit, no edit) and starts no agent after the workflow returns.
Why: a trail an agent repaired is the hand edit M1 forbids (`PIPELINE.md:87`).

#### E-TSK-07 · The hand-off: print the facts, start nothing, ship nothing
Cites `PIPELINE.md:236` (the phase list ends `... demo → trail`), E-SPEC-10
(`docs/design/specify-skill-design.md:254-265`), the non-goal of merging and pushing
(`docs/design/trail-design.md:246`). Rule: when the trail box is done (E-TSK-03), the skill prints the trail row id,
the `pills --with-trail` command it ran, and one line saying that the pipeline holds no phase after the trail, so the
next step is the owner's. It starts no other skill, runs no merge, push or deploy, and edits no pill (no command sets
one). When the box is not done it prints no hand-off line.
Default: print only.
Pass/fail: in a recorded run, no call to another skill, to `gh`, or to a git write follows a passing step 1; a stopped
run's answer holds no hand-off line.
Why: the end of the pipeline is the owner's call (the trail stays a gate, never a ship). What it costs: one more
owner word after a green trail.

## How the slice enters the truth loop

After sign-off a claims round writes `C-TSK-NN` ids from each element's Pass/fail line; a tests round writes them red
(the owner's rule of 2026-11-20 holds: no claims before a clean contradiction check, and the loop starts on the
owner's word). Testable parts without a live model: (a) a text lint of `SKILL.md` (E-TSK-01: args, no script outside the four named, `gate_phase.py` only with `--resume-only`,
commands parse; E-TSK-02, -03: the order and the six withheld args); (b) a scripted fake of `trail_gate.py`,
`ledger.py`, `gate_phase.py` and the workflow that returns stored answers (E-TSK-02 stops, E-TSK-03 returns, E-TSK-05 table rows,
E-TSK-06 and -07 "starts nothing"). Known-bad fixtures: a missing box row, a moved design doc, a void relay answer, a
`phases` pass beside a red `derive`, a run stopped at `dashboard-match`, a planted orphan, a hand-written link. The
skill's own first live run is the dogfood proof. A change to `trail_gate.py`, `gate_phase.py`, the workflow or `ledger.py` is a
different slice.

## Non-goals

- No new script, checker, workflow, flag, ledger stage or prompt (E-TSK-01). The trail phase itself (edges, pins,
  orphans, the `trail` arg) belongs to `docs/design/trail-design.md`.
- No repair of a red trail, no `--accept`, no hand-written link row, no waiver of a node (E-TSK-06).
- No change to `PIPELINE.md`, `CONFORMANCE.md`, `README.md`, the dashboard or the workflow; needed edits sit under
  open questions.
- No staging, owner-test or demo step; no `build_page` refresh (open question 5).
- No merge, push or any outward step (E-TSK-07).

## Open questions (each with the default the build uses until the owner picks)

1. **Step 0 versus the phase's own fail row.** E-TRAIL-02 says a run with no `codebase` row makes `drive` write a
   `fail` row (`docs/design/trail-design.md:81-82`); E-TSK-02 stops earlier and writes no row. Options: (a) stop at
   step 0 on `UPSTREAM_NOT_GREEN` and refusals only (default; no agent spent, and with no row the pills read
   `unknown`, which is the honest word); (b) always call the workflow, so a fail row records the red box; (c) also stop
   at step 0 on `EDGE_SOURCE_UNREADABLE` and `TRAIL_EMPTY` (the two other words that derive no edge). Default: (a).
2. **A trail-only call still runs the spec box.** The workflow runs `spec`, `spec-inspection` and a forced
   `dashboard-match` before the Trail phase (`skills/pipeline/scripts/pipeline.workflow.js:617-671`). After a green step
   0 the first two read resume hits, but `dashboard-match` reads the clock and is not one of the trail's seven boxes, so
   a stale pull record stops the trail with `stopped_at: dashboard-match`. Options: (a) accept it and report the stop
   (default; one code path, as E-SPEC-06); (b) call `trail_gate.py drive` directly with no workflow (a thinner call, but
   the phase's `no_driver_answer` cross-check at `pipeline.workflow.js:686-690` would not apply); (c) a workflow slice
   that skips `dashboard-match` for a trail-only call. Default: (a). `E-TRAIL-07` (`docs/design/trail-design.md:196-198`)
   says "The phase needs no same-run `codebase` arg: it reads the ledger, so a later run can add it"; this question asks only whether the spec box in front of it
   should run.
3. **The model pair.** The workflow requires `author_model` and rejects an inspector that names the same model
   (`skills/pipeline/scripts/pipeline.workflow.js:38`, `:53`). E-SPEC-05 says the author name must be a model that
   really ran (`docs/design/specify-skill-design.md:110-127`). A trail run reaches an inspector only when the
   spec-inspection resume probe misses (an open finding blocks resume, `PIPELINE.md:203-207`), and the row would then
   name a placeholder author. Options: (a) pass `sonnet` and `opus`, and report any non-skipped `spec-inspection` entry
   afterward (accepts a row with a false independence claim; fails open); (b) require the caller to name both models;
   (c) step 0 runs the read-only `--resume-only` probe and stops at `inspection` on a miss (E-TSK-02; no new script).
   Default: (c); the placeholder pair then never reaches a row. (b) stays open for the owner. Old default (a) dropped.
4. **The token source.** The workflow's trail entry holds status and error but no `token`
   (`skills/pipeline/scripts/pipeline.workflow.js:692`), while `drive` prints one (`trail_gate.py:12-14`). Options:
   (a) the skill re-runs read-only `derive` after the workflow (default; one more cheap script call, and a file that
   moved in between reads `unknown`); (b) a workflow slice adds `token` to the entry; (c) the skill reads the `trail`
   row's `report` from `.truth/ledger.jsonl`. Default: (a).
5. **`build_page`.** Options: (a) never pass it (default; no `dashboard-lint` phase, no page refresh by this skill);
   (b) pass it when the caller gives one, as `specify` does (`docs/design/specify-skill-design.md:339-341`). The trail
   chip on the page turns on from the row without this skill's help. Default: (a).
6. **Doc drift found while citing (none edited here).** `docs/design/trail-design.md:186-197` cites the workflow's
   `QA_BACK` call at `:664` and `await refresh` at `:665`; at the base commit they sit at
   `skills/pipeline/scripts/pipeline.workflow.js:696-698`. `docs/design/specify-skill-design.md:130` cites the required
   args at `:37` and the spec phases at `:605-628`; they now sit at `:38` and `:617-643`. `PIPELINE.md:279` lists
   `pipeline` among the wrappers while `PIPELINE.md:289` lists `validate` and not `pipeline`. `PIPELINE.md:236` says
   every phase sits behind `resume` while the trail forces past it (`docs/design/trail-design.md:46-48`). Default: the
   orchestrator fixes the cites and lines in the same commit group as the build; the wording of `PIPELINE.md:279` and
   `:289` is the owner's pick.
7. **Doc edits after the build** (listed, not made): `README.md` skills table (`trail` from "v2 ⏳"),
   `CONFORMANCE.md` rows that name the trail skill, `PIPELINE.md:279`. Default: the build makes them in the same slice,
   one commit per file group.

## Revision notes

- 2026-12-04 · first draft · Sonnet 5.5 (claude-sonnet-5-5). Read for it: `CLAUDE.md`, `PIPELINE.md` (M1, I2, ledger
  paragraph, steps 7 and 8), `docs/design/trail-design.md` in full, the specify and stage skill designs,
  `trail_gate.py` (docstring, `upstream_findings`, `do_drive`, `main`), `pipeline.workflow.js` (args, phases, Trail
  phase), `ledger.py` (`pills --with-trail`), the resume probe of `gate_phase.py` and `skills/execute/SKILL.md` for the skill shape. Findings that shaped it:
  a trail-only workflow call still runs the spec box in front (open question 2); the Trail phase keeps no token in
  `phases` (open question 4); the workflow needs an author model nobody used (open question 3). No claims written yet.
- 2026-12-04 · fix round 1 (I2) · B1: step 0 now stops at `inspection` on a spec-inspection resume miss, so no
  placeholder author reaches a row (E-TSK-01, -02, open question 3). N1: the `dashboard-match` row joins E-TSK-04's row
  count. N2: the formula-probe throw reads as a stop at `call`. N3: E-TRAIL-07 quoted as written. N5: a null
  `stopped_at` with no `trail` entry reads `unknown`. N6: line re-wrapped.
- 2026-12-04 · fix round 2 (I2) · B2: `gate_phase.py` (the read-only `--resume-only` probe only) joins every list of
  called scripts (table, E-TSK-01 rule and Pass/fail, text lint, fake, change list). N8: step 0 stops at `inspection`
  on any nonzero exit, as the workflow does.
