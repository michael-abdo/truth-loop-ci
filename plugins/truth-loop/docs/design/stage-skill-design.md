# Stage skill — design elements (the thin wrapper that runs staging QA end to end)

Design doc for build step 8's `stage` skill (`PIPELINE.md:279`; `CONFORMANCE.md` row BOX-09 Staging "missing" and
LOOP-PURPLE, line 46 "Step 8 closes: BOX-09, LOOP-PURPLE"). The staging QA itself exists and stays: `qa_check.py`
(`--lint`, `--build`, `--ring 1`, `--ring 2`, `--same-set`, `--verify-evidence`, `--prune`), `qa_owner.py`
(`prepare`, `record`, `audit`), the driver docs `skills/pipeline/adapters/openclaw.md` and `README.md`, the
workflow's `qa` phases, `docs/specs/staging-qa-spec.md` and `docs/design/staging-qa-design.md`. No skill runs them
by hand yet: `ls skills` shows `design-docs execute pipeline truth-telling`. This design adds only that skill, plus
the driver-doc fixes the first live driver run (2026-12-01) showed it needs. It does not change any check, any
script or any ring.

The default adapter already ships in the plugin (`skills/pipeline/adapters/openclaw.md`). The adapter file lists the
tool kinds (open, navigate, snapshot, click, type, screenshot, evaluate, tabs, close; `openclaw.md:7`) and the skill
reads each driver function from it. The rules below name only those generic kinds (for example "the adapter's
snapshot tool"), never a driver's own function name, and another driver needs only a new adapter file. The adapter
names no window tool and no scroll tool; the rules use neither.

The live run found ten doc gaps and four tool facts (the page tools take no tab id and act on "the current page";
`screenshot` returns the tab id; a config `profile` alias outside the chat's group is refused; `snapshot` and
`evaluate` timed out on every try while `screenshot` worked). The run stopped before `--build`.

Decisions cited: D-QA-01 (one check set, both rings), D-QA-02 (hands off), D-QA-03 (the owner clicks ring 2 himself,
only after a full staging pass), D-PIPE-RINGS (ring 1 closes before ring 2 opens), D-PIPE-INVARIANTS (I2: no agent-
reported success; M1: a trail; V5), D-PIPE-AGNOSTIC (CLAUDE.md §1), build step 8. Draft for sign-off; nothing here
builds yet.

## What exists, what stays, what changes

| Piece | Today (file:line) | In this design |
|---|---|---|
| Check, build, ring 1, prune | `qa_check.py:41` MODES; `mode_build` 561; `mode_ring1` 822; `mode_prune` 966 | stays; the skill only calls them |
| Owner lane | `qa_owner.py:2-9` (`prepare`, `record`, `audit`; runs outside any gate) | stays; the skill relays the owner's pick to `record` |
| Interactive route | none; only `skills/pipeline/scripts/pipeline.workflow.js:537-564` (the staging block) and `567-595` (the owner-lane block: "never a probe, never a record") | new `skills/stage/SKILL.md`; same scripts, same files, same order |
| Build read | the workflow prompt only (`skills/pipeline/scripts/pipeline.workflow.js:533`); `mode_build` reads `build-read.json` (`qa_check.py:586-590`) | E-SSK-03 puts the rule in the skill and the adapter doc |
| Driver tab, profile, steps | `openclaw.md:11-16` (silent on tab pinning, refused alias, `read` shape, `type` mode) | E-SSK-04 to E-SSK-07; doc fixes below |
| Evidence capture | `openclaw.md:17` (no copy step) | E-SSK-08 |
| `run.json` | spec R-STAGE-16/18 and `qa_check.py:985` say `staging/run-<n>/run.json`; `openclaw.md:19`, `README.md:53` and the workflow clear step (`skills/pipeline/scripts/pipeline.workflow.js:556`) say a top-level `staging/run.json` | E-SSK-09 follows the code; the docs change |

Driver-doc fixes the build applies (listed here, not made here):

| # | File | Fix |
|---|---|---|
| D-1 | `openclaw.md` step 1 | add the refused-alias rule of E-SSK-05 and the tab rule of E-SSK-04 |
| D-2 | `openclaw.md` step 2 | `read` and `type` meanings of E-SSK-06; the `evaluate` fallback |
| D-3 | `openclaw.md` step 3 | the copy-and-hash capture of E-SSK-08 |
| D-4 | `openclaw.md` step 5, `README.md` "The results file" | one write order and the run folder's `run.json` (E-SSK-09); say where `build_id` comes from |
| D-5 | `README.md` "Hard limits" | the build text shown by the page comes from the running deployment, never from a tracked file (gap 8: a page that prints its own commit cannot match the commit that contains it) |

Gap map (live-run gaps 1-10 to elements; none left open):

| Gap | Where it lands |
|---|---|
| 1 refused alias | E-SSK-05 |
| 2 which tab, `evaluate` fallback | E-SSK-04, E-SSK-06, E-SSK-07 |
| 3 `read` shape | E-SSK-06 |
| 4 `type` mode, Enter | E-SSK-06 |
| 5 screenshot scope, copy into the run folder | E-SSK-08 |
| 6 where `build_id` comes from | E-SSK-03 |
| 7 file formats and order | E-SSK-02, E-SSK-09 |
| 8 page that prints its own commit | D-5 (rule), E-SSK-03 (the script's `build_mismatch` stops it) |
| 9 which `run.json` | E-SSK-09 |
| 10 run-1 only in the example | E-SSK-08 (one `<n>` per run, picked once) |

#### E-SSK-01 · One skill, args, no verdict of its own
Cites build step 8, D-PIPE-INVARIANTS (I2). Rule: the plugin ships `skills/stage/SKILL.md` with YAML front matter
(`name: stage`, a one-line description) and numbered steps in the house style of `skills/design-docs/SKILL.md`. Each
script runs as `python3 -I <scripts>/<script>.py --repo <repo> --slug <slug> ...`. It takes these args: `slug`
(required), `commit` (7 to 40 hex; default the repo's `HEAD`), `check-file` and `config` (defaults
`docs/qa/<slug>-checks.toml` and `.truth/qa.toml`), and `phase` (`staging`, the default, or `owner`). The skill adds
no script. Its verdict on any step is the script's exit code and first line, never its own reading of a page. It
passes no flag that `qa_check.py` or `qa_owner.py` does not parse (`qa_check.py:142-190`).
Default: `phase=staging` runs E-SSK-02 to E-SSK-09 and ends at a refusal, a red ring 1, or `waiting_for_owner`;
`phase=owner` runs E-SSK-10.
Pass/fail: every command line in `SKILL.md` parses under the real argument parsers (no `Usage` error); a skill run
with a fake browser ends with the same files and the same script verdicts as the workflow route on the same
inputs.
Why: one route for the same scripts keeps the workflow and the interactive route from drifting (D-QA-01 spirit).

#### E-SSK-02 · Fixed order; the first refusal stops; nothing skipped
Cites `skills/pipeline/scripts/pipeline.workflow.js:537-564`, R-STAGE-10. Rule: the steps run in this order and each waits on the one before:
(1) `--lint`; (2) open the one tab (E-SSK-04); (3) delete the old `build-read.json`, then the build read (E-SSK-03);
(4) `--build --commit <commit>`; (5) the resume probe `gate_phase.py --stage staging ... --resume-only` with the four
inputs (check file, `build.json`, `results.json`, `evidence.json`), then on a hit `--verify-evidence`, and a good hit
skips to step 8; (6) the clear step: delete the old `staging/results.json`, `staging/evidence.json` and any top-level `staging/run.json`, then the driver run (E-SSK-06 to E-SSK-09);
(7) `gate_phase.py --stage staging --force ... -- qa_check.py --ring 1`; (8) close the tab (E-SSK-04) and, when staging passed (fresh or kept), `qa_owner.py prepare` and the stop of E-SSK-10. A script exit other than 0 (exit 2 = could not decide, exit
1 = checked and failed) stops the skill at once; the skill prints the script's first line and the step name, and runs
no later step. One exception: the step 5 probe's `input_missing` refusal (exit 2, no row) counts as a miss, not a
stop, and the skill goes on to step 6 (R-STAGE-19, `staging-qa-spec.md:143`; the workflow does the same,
`skills/pipeline/scripts/pipeline.workflow.js:555-556`); every other non-zero exit of the probe still stops. It never
reruns a refused step with changed input to get past it.
Default: stop on the first non-zero exit, except the probe's `input_missing` miss above; old `run-<n>` folders stay (history, `mode_prune` trims them).
Pass/fail: after the clear step, no top-level `staging/results.json`, `staging/evidence.json` or `staging/run.json`
exists and every `run-<n>/run.json` is untouched; with `--lint` failing, no tab opens and no file appears under `.truth/qa/<slug>/`; with `--build`
refusing, no driver call happens; with ring 1 exiting 1, no `prepare` runs and the skill's last line names the ring 1
findings; a good resume hit runs no driver call; with `results.json` absent, the probe's `input_missing` refusal does
not stop the skill and the driver runs; a probe exit of 1 or any exit 2 that is not `input_missing` stops it with no
driver call.
Why: a gate that cannot say no is no gate (I3 spirit); each early stop costs no browser time.

#### E-SSK-03 · The skill writes `build-read.json`, once, fresh, before `--build`
Cites R-STAGE-10, spec open question 21, `qa_check.py:586-590`. Rule: before the build read the skill deletes any
`.truth/qa/<slug>/build-read.json`. It runs the environment's `build_read` steps in the one tab (steps as E-SSK-06),
then writes exactly `{"status":"ran","observed":{"build":"<text read>"}}`, or `{"status":"blocked","reason":"<plain
words>"}` when a step could not run. It never writes the commit it expected, never normalises the text, and never
writes the file when a step timed out (E-SSK-07). The script alone decides the match (`ids_match`, `build_mismatch`).
The file stays out of every gate input; it is not evidence.
Default: the skill's own session writes it, in the same tab that later runs the checks.
Pass/fail: after a run whose page shows another build, `--build` exits 2 with a first line that begins `build_mismatch ` and names both ids (R-STAGE-10,
`qa_check.py:594-595`), and writes no
`build.json`; with the read step blocked, the skill leaves no `build-read.json` that reads `ran`; an old
`build-read.json` from an earlier run never reaches `--build`.
Why: the workflow never deletes the old file (`skills/pipeline/scripts/pipeline.workflow.js:533`), so a failed read could leave a stale id
that matches (fail-open); gap 6.

#### E-SSK-04 · One tab per run, pinned by checks on both sides of every read
Cites the tool facts (page tools take no tab id). Rule: before opening, the skill lists tabs and keeps the id set
`P`. It opens one tab with the adapter's open tool (named in the adapter file), lists tabs again, and accepts the tab only when exactly one new id
`T` appears and its URL begins with the environment `url`; else it stops `blocked tab_unclear`. It then proves the
pin before and after every page read: a `screenshot` call returns the current tab's id, and that id must equal `T`
(the evidence screenshot of E-SSK-08 serves as the "after" proof). A mismatch at any proof, or a
tab-list URL for `T` outside the environment `url`, ends the run: the skill writes no `results.json` or
`evidence.json`, prints `blocked wrong_tab <check id>`, and drops that check's value. It closes `T` with
the adapter's close tool (named in the adapter file), passing `T` as the tab to close, on every exit (pass, refusal,
stop), reads the tab list back to see `T`
gone, and never closes an id outside its own set.
Default: one tab for the build read and every check; `wrong_tab` is final for the run (no retry in another tab).
Residual risk, stated: a switch to another tab and back between two proofs shows up in neither; the bracket makes it
need two switches inside one read. Open question 1 lists a stronger option.
Pass/fail: a fake browser whose `screenshot` returns a foreign tab id on the k-th call gives no `results.json`, a
`blocked wrong_tab` line, and a closed `T`; a fake browser where two new tabs appear gives `blocked tab_unclear`;
after any run the tab list lacks `T` and keeps every id of `P`.
Why: a read from the wrong tab, even a true one, would pass a check about the page under test; only a fail-closed
run keeps the evidence tied to its own page (V5, I2). Gap 2.

#### E-SSK-05 · A refused profile alias stops the run; no override, no other alias
Cites `openclaw.md:11`, the tool fact (cross-group profile refusal; an `override_reason` retry was denied by the
classifier). Rule: the skill opens the tab with the alias the config names for the environment and no other. When the
tool refuses it (cross-group, unknown, not started), the skill stops `blocked profile_refused <alias>`, writes no
results, and says which side holds the fix: the config alias, or the chat's group. It never sets `override_reason`,
never opens the environment in the chat's default profile instead, and never edits `.truth/qa.toml`.
Default: stop; the owner decides the fix (open question 2).
Pass/fail: a fake open that refuses the alias gives `blocked profile_refused`, no tab, no `results.json`, and no
second open call with any other alias or an `override_reason`.
Why: another profile means another sign-in and maybe other data; a read from it could match by luck (fail-open).
Gap 1.

#### E-SSK-06 · What each step means (one reading, written down)
Cites `qa_check.py:38` VERBS (`open at`, `click target`, `type target text`, `read target as`, `wait_for target`),
R-STAGE-15, `README.md` result object. Rule, with every step run once and in order:
- `open`: navigate the pinned tab to the environment `url` plus `at`.
- `click`: find the element a person would call the `target` in a fresh `snapshot`; click it; no Enter, no key press.
- `type`: focus the `target` field, clear its old text (select all, then replace), type `text`, press nothing. A form
  that needs a submit uses a `click` step on its button (the verbs hold no key press).
- `wait_for`: poll `snapshot` until the `target` shows, up to what remains of `timeout_s`.
- `read`: `observed[as]` = the visible text of the value that belongs to the `target`, label left out, outer
  whitespace trimmed (the result object of `adapters/README.md:21`: `"observed": {"total": "120.00"}`, the `as`
  name `total` holds `120.00`). `null` only when `snapshot`
  answered and the `target` sat nowhere on the page. When `snapshot` times out twice, `evaluate` may read the same
  element's visible text (`innerText`) once; it returns the same string kind and never a computed or merged value.
Default: as written. `format=aria` is not used (the tool errors with the default `efficient=true`); `format=ai` is.
"The value that belongs to the `target`" is testable by fixture replay: a stored page snapshot and the expected
string, replayed through the scripted fake (open question 3).
Pass/fail: a `read` of a labelled value stores the value only; a `read` of a missing target stores `null` and a
`read` whose tool call timed out stores nothing (E-SSK-07); a `type` over a field holding "5" with text "7" leaves
"7"; no step sends an Enter key.
Why: the script applies `expect` to these strings (R-STAGE-15); two readings of `read` would turn the same page
green or red by driver. Gaps 2, 3, 4.

#### E-SSK-07 · A tool timeout fails closed: one retry, one fallback, then stop
Cites the live run (`snapshot` 4 tries and `evaluate` 3 tries all timed out), R-STAGE-14 (a run that ends early
leaves no results header), `timeout_s` from `--build` line 2. Rule: a page-tool call that times out or errors gets
one retry, except the `evaluate` fallback, which gets none (one try). A second failure of `snapshot` during a `read`
allows the one `evaluate` fallback of E-SSK-06; if that one call fails, the run stops. Any further
failure stops the run: `blocked tool_timeout <check id> <tool>`, no `results.json`, tab closed. A timed-out call is
never `null`, never an empty string and never a skipped step. The skill also stops `blocked run_timeout` when the
time since the run began passes `timeout_s` (default 900, read from the `--build` output). No retry follows a stop.
Default: 1 retry per call (2 tries), except `evaluate` (1 try, no retry); 1 fallback per `read`.
Pass/fail: a fake browser that times out on every `snapshot` and `evaluate` call gives no `results.json`, a
`blocked tool_timeout` line and a closed tab, after at most 2 `snapshot` calls and 1 `evaluate` call for that
step; a fake clock past `timeout_s` gives `blocked run_timeout` and no `results.json`.
Why: the live run showed repeat tries do not help, and a guessed value is a fail-open; `screenshot` working says
nothing about the page text.

#### E-SSK-08 · Evidence is copied into the run folder, then hashed there
Cites R-STAGE-16, `qa_check.py:688` (`ev_read` refuses an absolute or `..` path), the tool fact (the adapter's
screenshot tool saves its file outside the run folder; the 2026-12-01 live run note; no repo file holds it yet, so D-3 writes it into `openclaw.md` step 3). Rule: the skill picks `<n>` once at the start of the driver run (one more than the
highest `run-<n>` under `.truth/qa/<slug>/staging/`, 1 when none) and uses that folder for every check. Per check it
takes one viewport `screenshot` (not full page) of the page as it sits, with no scroll step (the adapter names no
scroll tool, `openclaw.md:7`), reads the tab id from the result
(the pin proof of E-SSK-04), copies the tool's file to `run-<n>/<id>.png`, writes the string it stored as `observed`
to `run-<n>/<id>.txt`, and takes `sha256` of the copies, never of the tool's file. Result lines list repo-relative
paths of the copies only.
Default: viewport shot as the page sits (the `<id>.txt` read-back carries the value); folder history kept.
Pass/fail: after a run of N checks, `run-<n>/` holds `<id>.png` and `<id>.txt` for each, `evidence.json` lists
exactly those paths, and `--ring 1` finds no `no_evidence` or `evidence_hash` finding; every evidence path in a
result starts with `.truth/qa/<slug>/staging/run-<n>/` and holds no `..`, because the skill copies the driver tool's
screenshot file into `run-<n>/` and records only the copy; two runs in a row use `run-1` then `run-2`.
Why: the evidence has to sit in the repo's `.truth/qa/` tree to be hashed into the ledger (R-STAGE-16). Gaps 5 and 10.

#### E-SSK-09 · Write order of the run files; `run.json` lives in the run folder
Cites R-STAGE-14, R-STAGE-16, R-STAGE-18 and `qa_check.py:985`. Rule: after the last check the skill writes, in this
order: `run-<n>/run.json` (`{"build_id":"<id from build.json>"}`), `staging/evidence.json`, and last
`staging/results.json`. The header and the `build_id`, `driver_version` and file hashes come from `build.json` and the
check file as the scripts printed or stored them; the skill copies, never recomputes or edits them. The skill writes
no top-level `staging/run.json`. Its clear step (E-SSK-02 step 6) removes the top-level `staging/results.json`,
`staging/evidence.json` and a leftover top-level `staging/run.json` (one the workflow route can leave; R-STAGE-19,
`staging-qa-spec.md:143`; the workflow's own clear, `skills/pipeline/scripts/pipeline.workflow.js:556`). It never
removes a `run-<n>/run.json`: that file sits in the run folder `mode_prune` reads (`qa_check.py:985`) and stays as
history. A stop (E-SSK-04, 05, 07) leaves none of the three files.
Default: `results.json` last, so a crash before it leaves no header (the phase then stops with `no_header`).
Pass/fail: a run killed after the evidence copies leaves no `results.json`; after a good run, `results.json` is not
older than the other two; `mode_prune` finds `run-<n>/run.json` and prints `prune removed=<k> kept=<m>`; no file
appears at `staging/run.json`; a top-level `staging/run.json` planted before the run is gone after the clear step,
and a planted `run-1/run.json` is still there.
Why: the code and spec 16/18 read the run-folder file; the workflow's top-level clear, `openclaw.md:19` and
`README.md:53` disagree with them (gaps 7 and 9; open question 7).

#### E-SSK-10 · Ring 2 stop: the skill prepares, the owner answers, the skill relays only his words
Cites D-QA-03, D-QA-02, `qa_owner.py:2-9`, `skills/pipeline/scripts/pipeline.workflow.js:567`. Rule: after ring 1 exits 0 the skill runs
`qa_owner.py prepare`. On `staging_not_green <why>` (exit 2) it stops there and prints no list. Else it prints the
ready list and `list_sha256`, then ends `waiting_for_owner` with one question per check for the owner's selector
(the check's plain steps and expect text; no staging value, no staging evidence). `phase=owner` records each pick by
`qa_owner.py record` with `--id <check id>`, the owner's pick as `--answer pass` or `--answer fail` (the only two values,
`qa_owner.py:169-170`; anything else refuses `bad_answer`; a `fail` also needs `--note`, else `no_note`, `:171-172`), plus `--check-sha256`,
`--checks-sha256`, `--build-id`, `--list-sha256` and `--session <session id>` (the seven required flags,
`qa_owner.py:23-25`). It never records for a blank, a timeout, a guess, or its own
reading of the page; no answer leaves no line. When every check has a line it runs `audit`, then
`gate_phase.py --stage mike-test --force ... -- qa_check.py --ring 2` (`mike-test` stays a code name for the owner
test stage; drift listed in open question 8). A false positive the owner reports drops the
run inward (staging red), never sideways.
Default: the skill never answers a check; it waits for the owner indefinitely and reports `audit` counts.
Pass/fail: with staging red or stale, `prepare` exits 2 and the skill prints no ready list; a run with no owner
answer ends `waiting_for_owner` and `mike-test.jsonl` has no line; every `record` call carries all seven required flags (`--id` and `--session` among them) and an `--answer` that the
owner's reply contains verbatim.
Why: ring 2 exists to catch staging false positives (D-QA-03); any answer the skill supplied would make it an echo.

## How the slice enters the truth loop

After sign-off, a claims round writes C-SSK ids for each element; a tests round writes them red. Testable parts
without a live browser: (a) `SKILL.md` text lint (E-SSK-01: commands parse; the order of E-SSK-02 holds); (b) a
scripted fake of the browser tools and the clock that drives a stored transcript through the skill (E-SSK-03, 04, 05,
07 and 08 need only the files and the stop lines it leaves); (c) the file checks of E-SSK-08 and E-SSK-09, which
`qa_check.py --ring 1` and `--prune` already judge. Known-bad fixtures: a foreign tab id, an alias refusal, an
all-timeout browser, a stale `build-read.json`. The owner picks the slice for the loop; the loop starts only on his
word. Where a rule rests on model behaviour (E-SSK-04, 06), the test is the transcript replay, not a unit test;
open question 3 asks whether the loop may run it.

## Non-goals

- No change to `qa_check.py`, `qa_owner.py`, `gate_phase.py`, the check-file format, a ring or a verb.
- No new driver; only the shipped default adapter is covered. A second driver adds one adapter file (`README.md` "Adding a driver").
- No real-data staging (`data_not_synthetic` stays); no sign-in step by the skill (the `profile` alias carries it).
- No answer for the owner, ever; no `override_reason`; no edit of the config or a check file by the skill.
- No workflow edit (the workflow stays the batch route); the stale `build-read.json` and the top-level `run.json`
  clear are listed below, not made here.

## Open questions (each with the default the build uses until the owner picks)

1. **Stronger tab proof.** Options: (a) the bracket proofs of E-SSK-04; (b) also open the environment in a fresh
   dedicated agent window per run (the adapter names no window tool, `openclaw.md:7`, so this needs a new adapter
   tool, outside this design), so no other tab competes; (c) ask the tool owner
   for a `target_id` on the page tools. Default: (a); (c) is a request outside this plugin.
2. **Who fixes a refused alias.** Options: (a) the owner changes the config alias; (b) the owner runs the skill from
   the chat group that owns the alias; (c) the owner approves one cross-group override per run. Default: stop and
   report (E-SSK-05), no override.
3. **May the truth loop run a transcript-replay test** for model-behaviour rules (E-SSK-04, 06)? Default: yes, with a
   scripted fake, never the live browser.
4. **A helper script to write `results.json`, `evidence.json` and `run.json`** (computes hashes and the header from
   the scripts' own files) instead of the skill writing them. Default: no new script; `--ring 1` catches a wrong hash
   (`evidence_hash`) and a wrong header (`no_verdict file_hash`), failing closed.
5. **Enter / key press verb.** Options: (a) none, use a `click` on the submit control (default); (b) add `press`
   to the check-file verbs (a schema change, a spec and design change).
6. **Doc changes outside this file**, applied by the build after sign-off: `openclaw.md` (D-1 to D-4), `README.md`
   (D-4, D-5), `skills/pipeline/scripts/pipeline.workflow.js` (delete `build-read.json` first at `:533`; clear no top-level `run.json` at
   `:556`; QA_DRIVE `:534` names `staging/run.json`), the `run.json` placement drift (`openclaw.md:19`,
   `README.md:53` and `skills/pipeline/scripts/pipeline.workflow.js:556` name a top-level `staging/run.json`; the code
   and spec use the run folder), `PIPELINE.md:279` and `CONFORMANCE.md` BOX-09 / LOOP-PURPLE
   (status after the build), `README.md` skills table (`stage` from "v2 ⏳"). Default: the build makes them in the
   same slice, one commit per file group.
7. **Existing-doc disagreement on `run.json`** (see the note in the report): the code and spec 16/18 put it in
   `run-<n>/`; `openclaw.md:19`, `README.md:53` and `skills/pipeline/scripts/pipeline.workflow.js:534,556` name a top-level file. Default:
   the code wins (E-SSK-09); the three docs change. The list also holds R-STAGE-14 (a run that ends early leaves no
   results header; `staging-qa-spec.md:118-120`) and R-STAGE-19 (the top-level `run.json` clear;
   `staging-qa-spec.md:143`).
- Checker notes (non-blocking, I2 check 2026-12-01). Closed in revision 3: E-SSK-09's clear step follows
  `staging-qa-spec.md:143`; the adapter name sits only in the adapter-file line under the intro. Closed in revision 4:
  E-SSK-10's record call passes `--id` and `--session`; E-SSK-08 takes no scroll step and cites the live run note for
  the screenshot path; E-SSK-06's "value that belongs to the target" is testable by fixture replay; open question 7
  lists R-STAGE-14 and R-STAGE-19.
8. **Existing drift: a person's name in code and docs** (plugin rule §1, `plugins/truth-loop/CLAUDE.md:3-6`). The
   owner-test stage and file carry a person's name as a literal: the gate stage name `mike-test` and the file
   `mike-test.jsonl` (`qa_check.py:95`, `qa_check.py:929`), the stage lists in `PIPELINE.md:236` and `PIPELINE.md:278`,
   and the workflow's owner-lane comment (`skills/pipeline/scripts/pipeline.workflow.js:567`). This design keeps the
   two literals only where a command or file name needs them (E-SSK-10) and says "owner test" everywhere else. It
   renames no code. Default: leave the literals; the owner decides a rename as its own slice.

## Revision notes

- 2026-12-01 · first draft · Sonnet 5.5 (claude-sonnet-5-5). Written from the code and docs at `39faeb3` and the
  2026-12-01 live driver run's gap list; no claims written yet.
- 2026-12-01 · revision 2 · orchestrator (Opus 5.5), from the I2 check (Haiku 5.5, BLOCK 1): E-SSK-03's Pass/fail
  line now quotes what `--build` prints (`build_mismatch`, no `no_verdict` prefix); checker notes added as an
  open question.
- 2026-12-01 · revision 3 · Sonnet 5.5 (claude-sonnet-5-5), from the I2 round-2 rulings (stage section): G1 no
  driver tool name in any rule (the skill reads tool names from the adapter file; one line under the intro); G2
  E-SSK-08 Pass/fail now says every evidence path starts with `.truth/qa/<slug>/staging/run-<n>/`, holds no `..`, and
  records only the copy; clear step of E-SSK-02 and E-SSK-09 now names which `run.json` it removes (a top-level
  leftover, never a run-folder one); person-name drift listed as open question 8, new text says "owner test"; the
  workflow cited with its directory.
- 2026-12-01 · revision 4 · Sonnet 5.5 (claude-sonnet-5-5), fix round 3 (Mike-approved past the cap), from the round-3
  rulings (stage section). Closed: B1 intro wording (rules name only the adapter's generic tool kinds); B2 the probe's
  `input_missing` refusal counts as a miss, every other non-zero exit stops (E-SSK-02); B3 E-SSK-10 names `--id` and
  `--session`; B4 no window or scroll tool (intro, E-SSK-08, open question 1); B5 quote `adapters/README.md:21`; B6
  the `evaluate` fallback gets no retry (E-SSK-07). Fold-in: `mike-test` noted as a code name, fixture replay for
  E-SSK-06, live run note cited, open question 7 and the doc-change list extended.
- 2026-12-01 · revision 5 · orchestrator (Opus 5.5), from the round-3 closure check (Haiku 5.5: B1-B6 CLOSED, one
  NEW-IN-DIFF). E-SSK-02 Default now names the `input_missing` exception; E-SSK-10 `--answer` takes `pass` or
  `fail` only (`qa_owner.py:169-172`), not the owner's free words.
