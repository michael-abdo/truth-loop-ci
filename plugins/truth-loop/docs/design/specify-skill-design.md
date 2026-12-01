# The `specify` skill — design elements (build step 8, first wrapper)

Design doc for the `specify` skill, the first of the thin wrappers of build step 8 ("skills `specify`,
`pipeline`, `stage`, `trail` as thin wrappers; `truth-telling` and `execute` keep working alone",
PIPELINE.md:279). It owns the Agents · Spec box (the stage-table row at PIPELINE.md:117) and its
inspection. Signed design docs go in; `docs/specs/<slug>-spec.md` comes out, checked by `spec_check.py`,
inspected by a model that did not write it, and handed to truth-telling.
PIPELINE.md decisions cited: D-PIPE-STAGES (row "Agents · Spec": gates 🟢 validate, I2, M1; checkers
`dashboard_match.py` + `spec_check.py` + spec inspection), D-PIPE-LEDGER (`resume` skips a box only
when its latest gate passed on the bytes now on disk), D-PIPE-BUILD (step 8, "Add at the edges (B):
`specify`", PIPELINE.md:288-289), D-PIPE-INVARIANTS = I2 (PIPELINE.md:88), M1 (every element reaches a
requirement) and V5, D-PIPE-AGNOSTIC = CLAUDE.md §1. Closes the "skill" half of BOX-04 and INV-I2 in
CONFORMANCE.md: the gates run today inside `pipeline.workflow.js`, but nothing writes the spec and no
skill makes the box one act. Nothing here builds yet; this is a draft for the owner.

The skill is a wrapper. It adds no script and no checker. The one thing no existing script does is
write the spec; one agent does that, and every gate after it is a script or a workflow phase that
exists. With any argument absent the skill falls back to a default named below; no element changes a
prompt, a schema or a flag of `pipeline.workflow.js`, `gate_phase.py`, `spec_check.py` or `ledger.py`.

## What exists, what stays, what changes

| Piece | Today | This slice |
|---|---|---|
| `spec_check.py` | `--spec` plus `--design` (repeatable); exit 0 clean, 1 findings, 2 nothing checked; ids `R-<AREA>-NN`, non-goals, open questions with `default:`, one `Pass/fail:` per requirement, every cited `E-` id defined, every design element cited (`spec_check.py:326` `check_design`, `:342` `run`, `:397` `main`) | unchanged; the only spec checker. It has no Method (T/A/I/D) or Why/Asked-by check (PIPELINE.md standards-gap rows 1 and 5 are pending), so the skill claims none |
| `pipeline.workflow.js` | phase 1 `spec` (`:605-609`), phase 2 `spec-inspection` (`:611-628`, resume probe first, then one INSPECT agent on `inspector_model`, then a row through `gate_phase.py --inspection`), then `dashboard-match` (`:640-660`). Required args `repo, slug, spec, design, author_model, scripts_dir` (`:37`); `author_model` has no default (`:21`); `inspector_model` defaults to `opus` (`:44`); no phase writes the spec | unchanged; the skill is its caller for the spec box, with the spec-box args only |
| `gate_phase.py` | one ledger row per call; an inspection by the same model as the author is refused, no row (`gate_phase.py:20-22`); `--resume-only` writes nothing | unchanged |
| `design_check.py` | `--handoff` writes `docs/design/<slug>-design-handoff.json`; `--handoff --check` verifies it against the docs, writes nothing (`design_check.py:8-9`; E-DDS-20, `design-docs-skill-design.md:515-543`) | unchanged; the skill reads it |
| `truth-telling`, `execute` | each a skill with its own `SKILL.md`; `truth-loop.workflow.js` takes `spec_path` | unchanged |
| new | no `specify` skill (README lists it as v2 ⏳) | `skills/specify/SKILL.md` and nothing else |

#### E-SPEC-01 · The skill is a wrapper: one `SKILL.md`, no script, no checker, no new workflow
Cites D-PIPE-BUILD (step 8, "thin wrappers") and the plugin CLAUDE.md rule that a new script comes
through the truth loop. Decision: the build adds `skills/specify/SKILL.md` and no other file. Its steps
call `design_check.py`, `spec_check.py`, `dashboard_match.py` (E-SPEC-07 re-run only), `gate_phase.py` and
`pipeline.workflow.js` as they stand. The
skill writes no ledger row, no `.truth/` file and no report file; the workflow and the inspector write
those. If a later gap needs a script, that script goes through the truth loop and this doc gets a new
element first. Default: no new script. Why this one: every gate of the box already runs behind one
driver, so a second path to the same gate could only drift from it. What the other costs: a
`specify.py` that re-checks the spec would hold a second copy of `spec_check.py`'s rules. What this
one costs: the skill's behaviour lives in prose, so its tests read `SKILL.md` and a recorded run, not a
function. Pass/fail: `git diff --stat` of the build over the slice shows `skills/specify/SKILL.md` as the
only added file under `plugins/truth-loop/skills`; `SKILL.md` names no script outside
`design_check.py`, `spec_check.py`, `dashboard_match.py`, `gate_phase.py` and `pipeline.workflow.js`.

#### E-SPEC-02 · Args in, files out
Cites D-PIPE-STAGES (row "Agents · Spec"). Decision: the skill takes `repo` (absolute) and `slug`
(required), `design` (required: the repo-relative design docs the spec cites; at least one), and
optional `author_model` (default `sonnet`), `inspector_model` (default `opus`, see E-SPEC-05),
`rewrite` (default false, E-SPEC-04), `force_inspection` (default false, passed through),
`max_age_hours` (passed through; the workflow's own default stays) and `build_page` (passed through
only when the caller gives one). It takes no `truth`, `infra`, `codebase` or `qa` arg (E-SPEC-10). Its
outputs, in this order: `docs/specs/<slug>-spec.md` (written by the author agent, or kept),
`docs/inspections/<slug>-spec-inspection.md` (written by the inspector, the workflow's `REPORT`
path, `pipeline.workflow.js:57`), the ledger rows for stages `spec`, `spec-inspection` and
`dashboard-match` (with `build_page`, also `dashboard-lint` and the file
`.truth/dashboard-lint/page-stripped.html`, E-SPEC-08) (written by the driver), and one answer to the owner (E-SPEC-11). The spec path is fixed
as `docs/specs/<slug>-spec.md` so the next box finds it without a lookup. Default: as listed. Why this
one: the workflow already needs exactly these args; a skill that renamed them would add a mapping to
test. What the other costs: a default `design` read from the manifest ties the skill to the manifest's `docs` key
(`design_check.py:2043-2050`); E-DDS-20 says only that the manifest holds "the hash of every design doc"
and does not name that key (open question 2). What this one costs: the caller names the
design list once. Pass/fail: `SKILL.md` lists the args above with these defaults; a run with `repo`,
`slug` or `design` missing, or `design` empty, stops before any agent call, naming the missing arg and
writing no file and no row.

#### E-SPEC-03 · Step 0: the design must be signed and unchanged, or nothing starts
Cites E-DDS-20 and D-PIPE-LEDGER. Decision: before any agent runs, the skill runs
`design_check.py --repo R --slug S --handoff --check` and reads its exit code and answer line. Exit 0
reads as go. A missing handoff file, a missing script, a nonzero exit, an answer it cannot read or no
answer at all reads as stop: the skill reports `stopped_at: design` with the reason and starts no
author. The same step confirms every path in `design` is a key of the manifest's `docs` object (`design_check.py:2043-2050`: every `.md` file directly under `docs/design`, with its sha256), which `--check` has just matched against the disk (`:2116-2126`); a `design` path the manifest does not list (an unsigned doc, or a file outside `docs/design`) stops at `design`. The skill never runs
`design_check.py --handoff` (the writing form) itself; the owner's sign-off writes that file. Default:
a handoff manifest is required (open question 1). Why this one: the manifest is the only record that
the owner signed the design, and a spec written against an unsigned design would carry the
unsigned claims forward. What the other costs: starting on any docs the caller names would let an
edited-after-signing design through (fail-open). What this one costs: a project that wrote its
design docs by hand must run the sign-off first. Pass/fail: with the manifest absent, with one design doc
changed by one byte after the manifest was written, with `design` naming a doc the manifest's `docs` does not list, and with `design_check.py` exiting 2, the skill
stops at `design`, no file under `docs/specs` or `docs/inspections` is written, and the ledger gains no
row; with the manifest current, step 1 starts.

#### E-SPEC-04 · Step 1: one author agent writes the spec in the checker's shape, and never overwrites
Cites `spec_check.py` (ids, non-goals, open questions, one `Pass/fail:` per requirement) and
E-DDS-20 (the Spec phase reads the manifest and the design docs, "one or more requirements per
element", `Why:` and `Asked by:` informational). Decision: when `docs/specs/<slug>-spec.md` does not
exist, the skill starts one author agent on `author_model` with read access to the manifest and the
`design` docs and write access to that one file. The brief states the shape `spec_check.py` reads: a
title, a `## Requirements` section of `#### R-<AREA>-NN · <title>` blocks, each with an `Elements:`
line naming at least one design element, a precise predicate that restates no implementation, and
exactly one human-verifiable `Pass/fail:` line (taken from the element's own Pass/fail or draft
`Confirms` line, never invented); a `## Non-goals` section; a `## Open questions` section, each question
with a `default:`. A parked concern or an unresolved conflict in the manifest becomes an open question
with a default. A `Why:` or `Asked by:` line may carry the manifest's ids and handles and never text from
a register. A `Formula:` line is written only when a design element states a rule and the repo already
holds a hash-pinned pull record the spec cites; the author never writes a pull record. The brief names no
company, repo, account or person (the spec stays agnostic). When the spec file exists and `rewrite` is
false, step 1 is skipped and the existing bytes go to the gates unchanged; `rewrite: true` replaces it by
a new author run. Outside step 1 and the fix rounds of E-SPEC-07 the skill never edits the spec. Default: author
only when the file is absent. Why this one: a re-run must not lose a spec the owner or an earlier
round already shaped, and an author that edits in place would hide what it changed from the
inspector's hash. What the other costs: always re-authoring burns a run to reach a different spec each
time. What this one costs: a stale spec stays until `rewrite` or a hand edit; the gates still read its
bytes and say so (E-SPEC-08). Pass/fail: with the file absent, one author run starts and the file
exists afterward; with the file present and `rewrite` false, no author run starts and the file's sha256
equals its value before; the author brief holds the strings `Pass/fail:`, `Non-goals`, `Open questions`
and `default:` and holds no word from the deny list `agnostic_check.py` reads.

#### E-SPEC-05 · The model pair: the author's model is passed as run, the inspector differs
Cites I2 (PIPELINE.md:88), `gate_phase.py:20-22` (same-model reader refused), and
`pipeline.workflow.js:21,44` (`author_model` has no default, `inspector_model` defaults to `opus`).
Decision: `author_model` is the model the author agent ran on, as the agent call named it; the skill
never passes a name it did not use and never leaves it to the workflow. Default author `sonnet`
(ordinary build work; Fable only when the owner names it). `inspector_model` is the caller's value when
given, else the first of `opus`, `sonnet` that neither equals nor contains the author's name (and the
reverse), and a name the owner passes outside that list is kept as given. When a caller-given
`inspector_model` relates to the author's name, the skill stops with `same_model` before any agent
runs; it never swaps a named choice. When no default differs, it stops the same way. A fix agent
(E-SPEC-07) runs on `author_model`, so every hand that wrote the spec shares the one name on the row.
Why this one: the row's `model` and `--independent-of` fields come from these two names, so one
honest pair keeps the driver's refusal meaningful. What the other costs: letting the workflow pick the
author would record a model nobody passed. What this one costs: with an `opus` author the default
inspector falls to `sonnet`, a weaker reader (open question 3). Pass/fail: with the default author, the
workflow call carries `author_model: sonnet` and `inspector_model: opus`; with author `opus` and no
inspector, it carries `inspector_model: sonnet`; with author `opus` and inspector `opus`, the skill stops
with `same_model`, spawns no agent and writes no row.

#### E-SPEC-06 · Step 2: the gates run through one workflow call with the spec-box args only
Cites `pipeline.workflow.js:37` (required args), `:605-628`, `:640-660` and D-PIPE-STAGES. Decision:
after step 1 the skill calls the pipeline workflow once with `repo`, `slug`, `spec`, `design`,
`author_model`, `scripts_dir` (the plugin's `skills/pipeline/scripts`), `inspector_model`, and the
pass-through args of E-SPEC-02. `dashboard` is false only when the spec holds no `Formula:` line; the
workflow's own probe must then answer `no_formulas` (`:246-247`) or the call throws, and the skill
reports that throw as a stop, never a skip. The skill passes no `truth`, `infra`, `codebase` or `qa`,
so the run covers exactly the stages `spec`, `spec-inspection` and (with a formula)
`dashboard-match`, in the workflow's order, each behind the driver. With `build_page` the run also holds
the `dashboard-lint` stage after `spec-inspection` (`pipeline.workflow.js:29-30`, `:631-641`) and writes
`.truth/dashboard-lint/page-stripped.html` and the page refresh. The skill adds no phase, no prompt
and no inspector of its own: the inspector is the workflow's INSPECT agent. The spec box is done when
the workflow returns `stopped_at: null`, every phase it ran has status pass or skipped-by-resume,
the inspection report's `## Blocking` list holds no item (E-SPEC-07), and every non-blocking finding
in that report is handled (E-SPEC-07); `not_run` for `dashboard-match` counts only with `dashboard: false`
and the probe. Default: as stated.
Why this one: one call keeps the skill and a later full pipeline run on the same code path. What
the other costs: a skill that ran `spec_check.py` and an inspector agent itself would need its
own prompt, its own row writer and its own resume question. What this one costs: the skill cannot
change the INSPECT prompt; a change goes through the workflow's own slice. Pass/fail: the recorded call
holds the args above and none of `truth`, `infra`, `codebase`, `qa`; its three stages (four with
`build_page`: `dashboard-lint` after `spec-inspection`) appear in the ledger in that order; a workflow return with `stopped_at` set, no return, or a return the skill cannot
parse makes the skill report a stop at that stage and never a pass.

#### E-SPEC-07 · What blocks: five stops, the inspector on the I2 list only; at most two fix rounds per run
Cites I2's severity rule (PIPELINE.md:88, the severity rule of 2026-11-12) and the INSPECT prompt
(`pipeline.workflow.js:226-241`). Decision: the box blocks on exactly five things: (1) a `spec_check.py`
finding (exit 1) or refusal (exit 2: `spec_check.py:393-394` returns an error and no finding); (2) an
inspection that fails: a verdict `fail`, a non-empty `## Blocking` list, or a report the skill cannot read
(the inspector fails only on a contradiction, a fail-open gap, an untestable requirement, a missing id,
Pass/fail line or default, or a project name); (3) a `dashboard-match` mismatch; (4) a stop of the
workflow; (5) a step 0 stop. An exit 2 and the two stops (4) and (5) have nothing to fix: the skill
reports the stop with its error line and starts no fix agent.

The report channel. After the workflow returns, the skill reads `docs/inspections/<slug>-spec-inspection.md`
itself. The ledger row's `report` column holds the report text too (`gate_phase.py:109`, `:490`), but
`gate_phase.py` prints one JSON object on stdout whose `report_bytes` key holds a byte count, not the text
(`gate_phase.py:35`, `:284-285`), so the file is the one channel.
A report that is missing, unreadable, or has no `## Blocking` heading means the box is NOT done: the skill
stops at `spec-inspection` and names which of the three. An item is any non-blank line under `## Blocking`
before the next `## ` heading, other than one exact marker line, `no findings` (the INSPECT prompt's own
words, `pipeline.workflow.js:239`; INSPECT asks for a markdown list there, `:237`). Prose under the heading
counts as an item (fail-closed); an "empty" list below means no item, or only that marker. A report whose `## Blocking` list holds an item
counts as a fail whatever its verdict line says: the workflow records the row's status from the
inspector's answer alone (`pipeline.workflow.js:623-626`), so the skill never reports the box done over a
blocking item. A `verdict: fail` report with an empty `## Blocking` list also counts as a fail.

The fix agent and what it receives. On a fail the skill starts one fix agent on `author_model` that edits
the spec for the named items only, then re-runs step 2. Inspection fail: the skill passes the report
file's `## Blocking` items (the whole report file when the list is empty). `spec_check.py` exit 1 or a
`dashboard-match` mismatch: the skill re-runs that checker read-only on the same spec and passes its
stdout, because `gate_phase.py` prints only a JSON object with a `report_bytes` count: `python3 -I <scripts_dir>/spec_check.py --spec
<spec> --design <doc> ...` (`spec_check.py:4`) or `python3 -I <scripts_dir>/dashboard_match.py --spec
<spec>` (`dashboard_match.py:4`, with `--max-age` when `max_age_hours` was given). Both checkers write
nothing but stdout and stderr.

Non-blocking findings (PIPELINE.md:88: the author fixes it or logs it as an open question with a default
before the next box). The inspection report alone does not count as that log. A non-blocking finding never
fails the inspection row. Before the skill moves to the claims hand-off (E-SPEC-10), each non-blocking
finding in the latest report must be handled: the fix agent either fixes it in the spec or adds it to the
spec's `## Open questions` with a `default:`. A finding counts as already handled when the spec's `## Open
questions` section holds a question that names both the finding's requirement or element id and the
finding's own text (its quoted words or the words of its fix) and carries a `default:`.
When a latest report holds an unhandled non-blocking finding, the skill starts one fix agent with those
findings, then re-runs step 2 (a spec edit voids the pass rows, E-SPEC-08, so `spec_check.py` and one more
inspection run). Rounds of both kinds count toward the cap: at most two fix rounds per run. A third round
needed (for any finding, blocking or not) ends the run with the findings quoted for the owner, `stopped_at` set to
the stage that still holds them and reason `round_cap`. At the cap, findings still unhandled stop the run
and the box stays not done (fail-closed); no hand-off line prints.

Default: as stated. Why this one: this is the rule the owner set so a wording nit never fails the inspection row and never loops
past the cap, and it keeps PIPELINE.md:88's own duty (log it before the next box) true. What the other costs: blocking
on wording makes the loop open-ended; leaving the findings in the report alone lets a gap ride forward
unlogged (open question 4). What this one costs: one more inspector run when a pass leaves a non-blocking
finding unlogged, and a run that keeps finding new ones ends at the cap. Pass/fail: a fixture report
whose `## Blocking` holds no item (or only the `no findings` marker), whose verdict line reads `verdict: pass` and whose non-blocking findings
all sit in the spec's open questions leaves the box done with no fix agent; one `## Blocking` item starts
exactly one fix agent and one re-run under either verdict line (a `verdict: pass` report with one
`## Blocking` item never leaves the box done; a prose line there counts as an item); a `verdict: fail` report with an empty `## Blocking` list
starts one fix agent that receives the whole report file; a report that is missing, unreadable, or has no
`## Blocking` heading ends the run at `spec-inspection` with that reason and starts no fix agent; a pass
report with one unhandled non-blocking finding starts one fix agent that receives that finding, the
next run re-runs `spec_check.py` and one inspection, and the box reads done only after a latest report
whose non-blocking findings are all handled; a `spec_check.py` exit 1 starts a fix agent whose input
equals a read-only re-run of `spec_check.py` on the same spec; a `dashboard-match` mismatch starts one
whose input equals a read-only re-run of `dashboard_match.py`; a `spec_check.py` exit 2 starts no fix
agent and ends the run at `spec` with its error line; a third round needed ends the run with reason `round_cap`, the latest findings
quoted and no third fix agent or fourth workflow call.

#### E-SPEC-08 · Resume on a re-run: the ledger decides, the skill keeps no state
Cites D-PIPE-LEDGER (`resume` skips only on exactly the bytes on disk) and
`pipeline.workflow.js:611-628` (probe first). Decision: the skill stores nothing between runs. A re-run
repeats step 0, skips step 1 when the spec exists (E-SPEC-04), and calls the workflow, whose driver
skips a stage only when its latest row passed on the current hash of the spec and the design docs it
lists. Same bytes: `spec` and `spec-inspection` skip and the inspector does not run. One byte edited in
the spec or a design doc: both re-run. `dashboard-match` always re-runs (it reads the clock and is
forced past resume, `:657`). `force_inspection: true` re-inspects on the same bytes. A stale or
unreadable ledger is the driver's `ledger_stale` and reads as a stop. Default: as stated. Why this one:
a skill-side cache of "done" would be a second ledger that can disagree with the real one. What the
other costs: that cache. What this one costs: every re-run pays step 0 and the driver's probe calls.
Pass/fail: two runs on identical bytes leave the second run's ledger with the first run's `spec` and
`spec-inspection` rows unchanged and no new inspector call; after a one-byte spec edit the next run adds a
`spec` row and a `spec-inspection` row; no file other than the ones in E-SPEC-02 appears (with
`build_page`, also `.truth/dashboard-lint/page-stripped.html` and the page refresh, E-SPEC-06).

#### E-SPEC-09 · One set of gate rows: the skill writes none and reads them the way the pipeline does
Cites `gate_phase.py` (writes through `ledger.py` only) and D-PIPE-LEDGER. Decision: the rows a skill
run leaves are the workflow's own, in the stages `spec`, `spec-inspection` and `dashboard-match` (with
`build_page`, also `dashboard-lint`), so a
later full pipeline run on the same bytes resumes past them, and the skill's answer reads each
stage's result from the workflow's `phases` list (each entry carries `status` and `skipped`,
`pipeline.workflow.js:221`) or from `gate_phase.py --resume-only` (writes nothing), whose answer carries
`ok`, `exit`, `skipped` and `resume` but no `status` (`gate_phase.py:288-295`, `:775-787`): a hit
(`skipped: true`) means a pass row with these inputs exists, and any other answer reads as no pass row.
It never reads from an agent's report text and never from a file the skill wrote. Where a test needs the
row set, it reads the ledger file `.truth/ledger.jsonl` (`ledger.py:5`; `ledger.py` has no list verb, its
`log` verb dumps the whole record). The skill creates no row
named for itself. A status it cannot read from the driver is `unknown` and reads as a stop. Default: no
`specify` stage. Why this one: one row set means the skill and the pipeline cannot report two results
for one box. What the other costs: a `specify` stage would let a skill run pass while the pipeline's
stages sat red or absent. What this one costs: nothing the box does not already pay. Pass/fail: after a
skill run, `.truth/ledger.jsonl` holds no row whose stage name holds `specify`; a pipeline workflow run with the same
args on the same bytes returns `skipped: true` for `spec` and `spec-inspection`; with the ledger file
unreadable the skill's answer names `unknown` for the stages and no pass.

#### E-SPEC-10 · The hand-off to truth-telling: print the args, never start the loop
Cites the owner's rule of 2026-11-20 (no claims before a clean design; the truth loop starts only on the
owner's word), `truth-telling/SKILL.md` and the pipeline workflow's `truth` arg. Decision: when step 2
ends with the box done, the skill prints, as text, the two hand-off facts truth-telling needs from this
box: the spec path (`docs/specs/<slug>-spec.md`) and the inspection report path.
It names the next step as `truth-telling` (or the pipeline workflow with a `truth` arg) and says it
starts only on the owner's word. The skill calls neither. When the box is not done, it prints no hand-off
line. Default: print only. Why this one: the owner holds the start of the claims box. What the other
costs: starting the truth loop from the skill would spend a Fable or Opus run the owner has not asked
for. What this one costs: one more owner word per slice. Pass/fail: in a recorded run, no call to
`truth-telling`, `truth-loop.workflow.js`, or a pipeline call holding `truth` follows a passing step 2;
the answer holds the spec path; a failed box's answer holds no such line.

#### E-SPEC-11 · The answer to the owner: one table, the stop named, nothing about passing without proof
Cites the owner's reply style (plain short words, short tables) and
E-SPEC-09. Decision: the skill ends with one table of rows `step · result · where` for step 0, step 1,
`spec`, `spec-inspection` and `dashboard-match` (with `build_page`, also `dashboard-lint`, after
`spec-inspection`), each result drawn from the driver per E-SPEC-09, except that the `spec-inspection` row
shows the report-based result (E-SPEC-07: `fail`, naming the blocking count, when the report holds an
item or is unreadable) whenever it differs from the driver's row, with both results named; then
the non-blocking findings with their defaults and how each was handled (fixed, or logged as an open
question), then the hand-off line (E-SPEC-10) or the stop
(`stopped_at`, the reason and the findings quoted). It claims no gate the run did not execute: a
skipped stage reads `skipped (same bytes)`, a not-run dashboard reads `not run (no formula)`, an
unreadable result reads `unknown`. Default: as stated. Why this one: the owner reads one answer and acts on
it. What the other costs: prose summaries let a red stage hide in a sentence. What this one costs: a
fixed layout. Pass/fail: for each of a pass run, a block run and a resume run, the answer holds one row
per stage in the order above; no row reads `pass` for a stage whose driver status was not pass, and the
`spec-inspection` row never reads `pass` over a report whose `## Blocking` list holds an item (it reads
`fail`, with the driver's `pass` named beside it).

## How the slice enters the truth loop
This design is the input of the Claim box for the `specify` skill. The owner's rule (2026-11-20) holds: no
claims until a contradiction check comes back clean, and the truth loop starts on the owner's word. The
claims would be negations of each element's Pass/fail line (the skill never writes a row of its own,
never starts a truth run, never overwrites a spec, never passes a block). The tests are checks on
`SKILL.md` text and on a recorded run against stub scripts (a stub `design_check.py`, a stub workflow
that returns the shapes `pipeline.workflow.js` returns), plus known-bad fixtures: an absent manifest, a
changed design doc, a same-model pair, a report with a blocking item, a missing report, an unhandled non-blocking finding, an unreadable driver
answer. The
skill itself goes through the box it wraps: its first real spec run is the dogfood proof. A change to
`pipeline.workflow.js`, `gate_phase.py` or `spec_check.py` is a different slice.

## Non-goals
- No new script, checker, workflow, ledger stage or prompt (E-SPEC-01, E-SPEC-09). A Method (T/A/I/D) or
  Why/Asked-by check in `spec_check.py` is the loop's pending gap work, not this skill's.
- The design box: signing design docs, writing the manifest (`design-docs` skill).
- The truth box and later: claims, tests, build, infra proof, staging, trail. The `pipeline`, `stage` and
  `trail` wrappers are their own designs.
- A tier C skip of the spec inspection (PIPELINE.md:102). The workflow has no arg for it and the skill
  adds none; it always inspects (open question 5).
- Editing `PIPELINE.md`, `CONFORMANCE.md` or `README.md`; the changes are listed under open questions.
- Choosing wording for the spec's prose beyond the shape `spec_check.py` reads.

## Open questions
1. Must a handoff manifest exist? Options: (a) yes, E-SPEC-03 stops without it; (b) a `--no-handoff`
   arg lets a hand-written design list run with a printed warning. Default: (a). The design-docs
   skill is the way a design gets signed, and (b) opens a fail-open path.
2. Should `design` default to the list of docs the manifest records? Options: (a) required arg;
   (b) read from the manifest's `docs` object (`design_check.py:2043-2050`). E-DDS-20 says only that the
   manifest holds the hash of every design doc; the key name comes from the code, and the list holds every
   design doc, so a spec that cites only some of them needs (a). Default: (a); step 0 checks each named
   path against `docs` (E-SPEC-03).
3. Which model authors, and which inspects? Options: (a) author `sonnet`, inspector `opus`; (b) author
   `opus`, inspector `sonnet`; (c) author `fable` with an `opus` fallback, as truth-telling does.
   Default: (a). It matches the workflow's own `opus` default and the owner's rule that Fable runs only
   when asked.
4. Where do non-blocking findings go? Options: (a) they stay in the inspection report and the answer
   (an edit to a passed spec voids its row); (b) the fix agent fixes each one or adds it to the spec's
   open questions with a default before the skill moves to claims, then `spec_check.py` and one more
   inspection run (E-SPEC-07). Default: (b), because PIPELINE.md:88 says the author fixes it or logs it as
   an open question with a default before the next box, and a report file alone is no such log; a finding
   already logged as an open question counts as handled. Option (b) costs one more inspector run per spec
   that leaves one unhandled.
5. Should tier C skip the spec inspection as PIPELINE.md:102 says? Options: (a) no, always inspect;
   (b) add a `tier` arg to the workflow and the skill. Default: (a); (b) is a change to the workflow in
   its own slice, and the doc today lets the skill promise only what the workflow does.
6. Which of these doc edits does the owner want, once the build lands (none made here)?
   `README.md` skills table (`specify` v2 ⏳ to done); `CONFORMANCE.md` rows BOX-04 and INV-I2 (their
   text predates slice 2; its line 44 already says the next conformance run re-reads them) and the
   "Step 8 closes" list (`CONFORMANCE.md`, step 8 names BOX-09 and LOOP-PURPLE only, not the spec box);
   `PIPELINE.md:285` (the design-docs line says "spec next"). Default: the conformance run re-reads
   the rows; the README and PIPELINE lines change when the skill passes its own spec box.
7. How many fix rounds? Options: 1, 2, 3. Default: 2 per run (E-SPEC-07; fold-in rounds for non-blocking
   findings count toward the same cap), so the loop ends and the owner sees the findings.
8. Does the skill pass `build_page` and `max_age_hours`? Options: pass only when the caller gives them;
   always pass the project's page. Default: pass only when given, so a project without a page never
   gets a lint phase.
9. Should the workflow refuse a `verdict: pass` report with a non-empty `## Blocking` list at the source,
   as its QA inspection does with `missing` lines (`pipeline.workflow.js:526`)? Options: (a) the skill
   catches it (E-SPEC-07); (b) the workflow's own slice adds the check. Default: (a) until that slice lands.
10. Checker notes (non-blocking, I2 check 2026-12-01): the `opus` inspector default (E-SPEC-05, open
   question 3) differs from the owner's model rule (no `opus` for read-only checks); the owner picks in
   open question 3 and the default stays until then. E-SPEC-07 restates the I2 list, so a change to
   `PIPELINE.md:88` needs the same change here. Default: keep both until the owner picks.

## Revision notes
- Revision 1, 2026-12-01, Sonnet 5.5 (claude-sonnet-5-5): first draft. Read for it: PIPELINE.md (I2 at
  :88, stage row :117, tier row :102, step 8 :279, "Add at the edges" :288-289), CONFORMANCE.md (BOX-03,
  BOX-04, INV-I2, the step 7 and step 8 close lists), `spec_check.py`, `pipeline.workflow.js` (args
  `:20-37`, INSPECT prompt `:226-241`, phases `:605-660`), `gate_phase.py` (docstring), `design_check.py`
  (usage lines 8-9), `design-docs-skill-design.md` (E-DDS-20), the `design-docs`, `truth-telling` and
  `execute` skills for the house skill shape, and one fixture spec for the spec shape. Findings that
  shaped it: no phase authors the spec (the workflow assumes the file exists), so the author step is
  the one new act; the inspection edit loop would void its own pass row if the skill folded wording
  findings into a passed spec (E-SPEC-07); `author_model` has no workflow default, so the skill must pass
  the model it really used (E-SPEC-05); the workflow has no tier arg, so the tier C skip is out of
  reach (open question 5). Nothing built.
- Revision 2, 2026-12-01, orchestrator (Opus 5.5), from the I2 check (Haiku 5.5, BLOCK 4): step 0 checks
  each `design` path against the manifest's `docs` (B-D); E-SPEC-07 heading names the five stops (B-A);
  `spec_check.py` exit 2 stops with no fix agent (B-B); a non-empty `## Blocking` list fails under either
  verdict line (B-C); open questions 2 (cites `docs`), 7 and 8 (numbered 9 and 10 since revision 3).
- Revision 3, 2026-12-01, Sonnet 5.5 (claude-sonnet-5-5), from the round-2 I2 rulings. Closed: S1 open
  questions renumbered 7-10, no repeat id; S2 E-SPEC-06 done rule holds the empty `## Blocking` list; S3
  a missing, unreadable or heading-less report is not done, and a `fail` with an empty list is a fail (whole
  report file to the fix agent); S4 fix agent input channel stated (report file's `## Blocking` items, or a
  read-only re-run of `spec_check.py` / `dashboard_match.py`); S5 non-blocking findings fixed or logged as
  open questions before claims, one more inspection, shared round cap, open question 4 default (b); S6
  `build_page` passes only when the caller gives one; folded in: INSPECT cite `:226-241`, E-SPEC-10 count,
  open question 10 on the model rule, E-SPEC-09 ledger file, open question 2 trimmed to E-DDS-20.
- Revision 4, 2026-12-01, Sonnet 5.5 (claude-sonnet-5-5), fix round 3 (Mike-approved past the cap), from the
  round-3 rulings. Closed: F1 non-blocking never fails the inspection row, round-cap stop leaves the box
  not done; F2 `build_page` adds `dashboard-lint` and `page-stripped.html` (E-SPEC-06, -08, -09, -11); F3
  item defined (any non-blank line under `## Blocking`, except the `no findings` marker; prose counts); F4
  status read from `phases` or from `skipped` in the resume-only answer; F5 `spec-inspection` row shows the
  report-based result; F6 cite `spec_check.py:4`. Folded in: `report_bytes` wording; open-question match
  names the finding's text too.
- Revision 5, 2026-12-01, orchestrator (Opus 5.5), from the round-3 closure check (Haiku 5.5: F1-F6 CLOSED, one
  NEW-IN-DIFF). E-SPEC-02 outputs now list the `dashboard-lint` row and `page-stripped.html` with `build_page`
  (matches E-SPEC-08, E-SPEC-09); INSPECT marker cite `:240` -> `:239`.
