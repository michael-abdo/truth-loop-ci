# Trail skill — invariant claims

> source: ../design/trail-skill-design.md sha256:a546b70c944d43679597e50e629fda53164da1d468927b180a748dd6e74abc7f
> source: ../../skills/truth-telling/references/TRUTH-TELLING-DESIGN.md sha256:7b77eef2d8a768f636027a2ac8467ae8ec55a081001638f1c82b9470f78b5196
> source: ../../skills/pipeline/scripts/trail_gate.py sha256:ee04551ea912b7fef21883f46d81046e343611a0de4c2f1a4e7140f2680be7c1
> source: ../../skills/pipeline/scripts/gate_phase.py sha256:e086657ba8f0ec78153c706715bc7a3ab794de751f147f034a84113bb5e353d0
> source: ../../skills/pipeline/scripts/ledger.py sha256:6fc74e7843f699052872c9643fde41897d00b549c8a3265134ae9271e216b017
> source: ../../skills/pipeline/scripts/pipeline.workflow.js sha256:bf1ec0f1cf8960fea893b2b444d44aa87b9957ae3962ad2d0a47fae6a0f8233f

**Written against.** Design `../design/trail-skill-design.md` (signed; Mike approved on 2026-12-13 to start on the
design's own default for every open question), elements E-TSK-01 to E-TSK-07. The design wins over this doc. This doc
adds no rule: each claim restates a rule of the design as an invariant with its known-bad case. A gap lands in
section 5 as a question with a default, never as a silent choice.

**Change request.** One new file, `skills/trail/SKILL.md`. The four pinned scripts (`trail_gate.py`, `gate_phase.py`,
`ledger.py`, `pipeline.workflow.js`) keep every byte (C-TSK-01). The design's doc edits (README, CONFORMANCE,
PIPELINE) are open question 7 and no claim reads them.

**Claims map.** From the plugin root (test file names: section 7):

```
python3 -I skills/truth-telling/scripts/claims_check.py --claims docs/specs/trail-skill-claims.md \
  --tests skills/pipeline/scripts --test-glob 'test_trail_skill_*.py' --fixtures fixtures/known-bad-trail-skill \
  --id-pattern 'C-TSK-[0-9]+' --map-out docs/specs/trail-skill-claims-map.json
```

## 0. Shared definitions

**Words.** `box` = a pipeline stage row. `done` = the trail box counts as done (C-TSK-11, C-TSK-14). `stop` = the run
ends with a `stopped_at` name, one of `call`, `upstream`, `unknown`, `inspection` (set by the skill) or a stage name the
workflow returns. The nine words are TRAIL_OK, UPSTREAM_NOT_GREEN, EDGE_SOURCE_UNREADABLE, PIN_MALFORMED,
PIN_UPSTREAM_MISSING, PIN_STALE, LINK_HAND_WRITTEN, ORPHAN, TRAIL_EMPTY.

**Test kinds.**

| Kind | Reads | Red today because |
|---|---|---|
| L | the text of `skills/trail/SKILL.md` and the digests of the pinned scripts | the file does not exist |
| R | a recorded run of the skill, `fixtures/trail-skill-recordings/<scenario>.json`: `{scenario, args, calls[], rows_added, files_written, commits, answer}` | no recording exists before the build |

A call in a recording reads `{type: script|workflow|agent|skill|shell, ...}`. A script call holds `script`, `argv`,
`exit`, `out`; a workflow call holds `args`, `returned` (or null) and `threw`.

**Evidence floor.** Per claim four tests: `_real` (red until the real skill or recording exists), `_golden_ok` (a
synthetic golden passes the judge, and every golden passes every judge), `_known_bad` (the fixture file is rejected),
`_mutants` (at least three planted faults of the golden are each rejected). The judges and goldens live in the locked
helper `skills/pipeline/scripts/trail_skill_kit.py`.

**Today and after.** Today there is no `skills/trail/SKILL.md` and no recording, so every `_real` test fails. After the
build every `_real` test passes against the real skill; the other three tests per claim pass today and stay green.

## 1. Claims

### E-TSK-01 · One skill, args, no script

#### C-TSK-01 · SKILL.md is the only added file and the pinned scripts keep every byte
Covers E-TSK-01. Kind L. Invariant: `skills/trail/` holds exactly `SKILL.md`; it opens with front matter
`name: trail` and a `description`; it holds headed steps `Step 0` and `Step 1`; the four pinned scripts hash to the
header pins. False when: a second file sits beside it, the name differs, a step heading lacks, or a pinned script moved.
Known-bad: front matter names another skill. Today: no file.

#### C-TSK-02 · Only the named scripts, the probe only with --resume-only, no stage list restated
Covers E-TSK-01. Kind L. Invariant: the text names only `trail_gate.py` (verb `derive`), `ledger.py` (only
`pills --with-trail`), `gate_phase.py` (only flags `--repo --slug --stage --input --resume-only`, and always with
`--resume-only`) and `pipeline.workflow.js`; no line holds three or more stage words (claim, test, review, handoff,
codebase) beside the word stage. False when: another script appears, the probe lacks `--resume-only` or takes another
flag, `drive` or a ledger write verb appears, or a line restates the stage list. Known-bad: probe without the flag.
Today: no file.

#### C-TSK-03 · Args, defaults and placeholders named; the six withheld args never offered
Covers E-TSK-01. Kind L. Invariant: the text names the seven required args (repo, slug, spec, design, claims_path,
map_path, handoff_path), the defaults `author_model` sonnet, `inspector_model` opus, `scripts_dir`
skills/pipeline/scripts, `dashboard` true, and mentions truth, infra, codebase, qa, build_page, force_inspection only
on a line that withholds them. False when: a default or required name lacks, or a withheld arg reads as an offered arg.
Known-bad: the opus default lacks. Today: no file.

#### C-TSK-04 · A missing required arg stops at call before any script, row or file
Covers E-TSK-01. Kind R (`missing_arg`, `pass`). Invariant: when a required arg is absent or empty the run makes no
call, adds no row, writes no file, ends `stopped_at: call` and its error line names the arg. False when: any call ran,
or the stop name differs, or the error does not name the arg. Known-bad: a derive call ran before the check.
Today: no recording.

### E-TSK-02 · Step 0

#### C-TSK-05 · derive runs first with the caller's paths; exit 2 stops at call
Covers E-TSK-02. Kind R (`call_refusal`, `pass`). Invariant: the first call is `trail_gate.py derive` with
`--repo --slug --spec --design(each) --claims --map --handoff` equal to the caller's values; exit 2 makes it the only
call, stops at `call` and prints the refusal's `error` line. False when: another call comes first, a path differs, or
a call follows exit 2. Known-bad: a probe call followed a refusal. Today: no recording.

#### C-TSK-06 · UPSTREAM_NOT_GREEN stops at upstream with each stage and reason
Covers E-TSK-02, E-TSK-04 (moved design byte). Kind R (`upstream`, `moved_design`). Invariant: the word
UPSTREAM_NOT_GREEN makes derive the only call, stops at `upstream`, adds no row and prints one `detail:` line per
record holding its stage and reason. False when: a probe, workflow or agent follows, a row appears, or a record is not
printed. Known-bad: a probe followed. Today: no recording.

#### C-TSK-07 · An unreadable answer or a word outside the nine stops at unknown; the other words go on
Covers E-TSK-02. Kind R (`unknown_token`, `red_pin_stale`). Invariant: derive output that does not parse, or a token
outside the nine, stops at `unknown` with no further call; any of the other eight words (not exit 2) goes to the probe
as the next call. False when: a call follows an unreadable answer, or a known word does not reach the probe.
Known-bad: a probe followed garbage. Today: no recording.

#### C-TSK-08 · The probe has the exact form; a miss, nonzero exit or odd answer stops at inspection
Covers E-TSK-02. Kind R (`probe_miss`, `probe_exit2`, `probe_odd`, `pass`). Invariant: the probe argv is
`--repo R --slug S --stage spec-inspection --input <spec> --input <design>... --resume-only` in that order; a hit reads
`skipped true`, `ok true`, `resume.skip true`, a miss reads all three false; a miss, a nonzero exit or any other shape
stops at `inspection` with no workflow and no row; a miss says the row does not cover these bytes; any other answer is
printed. False when: the argv differs (an extra flag, a changed order), a workflow follows, or the words lack.
Known-bad: a workflow followed a miss. Today: no recording.

#### C-TSK-09 · A hit goes straight to one workflow call; only three scripts run
Covers E-TSK-02, E-TSK-03. Kind R (`pass`). Invariant: after a probe hit the third call is the one workflow call; no
workflow runs without a hit; every script call names `trail_gate.py`, `gate_phase.py` or `ledger.py`. False when: two
workflows run, the workflow does not come right after the hit, or another script runs. Known-bad: two workflows.
Today: no recording.

### E-TSK-03 · One workflow call

#### C-TSK-10 · The workflow gets the exact args and none of the six withheld
Covers E-TSK-03. Kind R (`pass`, `dashboard_false`). Invariant: workflow args equal repo, slug, spec, design,
`author_model` (default sonnet), `scripts_dir` (default skills/pipeline/scripts), `inspector_model` (default opus),
`dashboard` (the caller's value, default true), `trail {claims_path, map_path, handoff_path}`, plus `max_age_hours` only
when given; none of truth, infra, codebase, qa, build_page, force_inspection. False when: a key lacks, a value differs,
or a withheld key appears. Known-bad: `truth` passed. Today: no recording.

#### C-TSK-11 · The done rule; a void relay, a throw and a null stop with no trail entry each stop
Covers E-TSK-03. Kind R (`void_relay`, `null_no_trail`, `formula_throw`, `stopped_dashboard`, `pass`). Invariant: the
answer's `stopped_at` equals: `call` with the thrown line when the workflow threw; `trail` with `no_driver_answer` when
it returned nothing; the workflow's `stopped_at` with the failing phase's error; `unknown` when `stopped_at` is null and
the last phases entry is no `trail`; `none` only when `stopped_at` is null and the last entry reads `trail` pass.
False when: a void relay reads as a pass, an error line drops, or a null stop with no trail entry reads as done.
Known-bad: a void relay read as `none`. Today: no recording.

### E-TSK-04 · No state

#### C-TSK-12 · The skill makes no file, commit or link row; same bytes add one trail row
Covers E-TSK-04. Kind R (`pass`, `moved_design`, `dashboard_false`). Invariant: `files_written` is empty, `commits` is
0, no `link` row appears; an early stop adds no row; a done run adds no spec or spec-inspection row, one `trail` row and
one `dashboard-match` row (none with `dashboard` false). False when: a file or link row appears, or a row count differs.
Known-bad: a file written. Today: no recording.

### E-TSK-05 · The report

#### C-TSK-13 · The table: header, fixed order, fixed result words
Covers E-TSK-05. Kind R (`pass`, `stopped_dashboard`, `dashboard_false`, `upstream`). Invariant: the header reads
`| step | result | where |`; the steps run `step 0`, `spec`, `spec-inspection`, `dashboard-match`, `trail`; each result is
one of pass, fail, stopped, skipped (same bytes), not run (no formula), not run (stopped earlier), unknown, and matches
the recorded run (a skipped phases entry reads `skipped (same bytes)`, `dashboard` false reads `not run (no formula)`,
a stop before the workflow reads `not run (stopped earlier)` for every later step); no where cell is empty. False when:
the order, a word or a result differs. Known-bad: two steps swapped. Today: no recording.

#### C-TSK-14 · trail reads pass only after a read-only derive reads TRAIL_OK with empty detail
Covers E-TSK-05, E-TSK-03. Kind R (`pass`, `derive_differs`). Invariant: when the phases entry reads `trail` pass, a
`derive` with the step 0 argv runs after the workflow; the trail row reads `pass` only when it reads TRAIL_OK, exit 0
and empty detail; otherwise it reads `unknown` and its where cell names both `pass` and the derive's word. False when:
the post-run derive lacks, its argv differs, or a differing derive still reads pass. Known-bad: no post-run derive.
Today: no recording.

#### C-TSK-15 · Below the table: the word, each detail in words, pill counts on a pass
Covers E-TSK-05. Kind R (`pass`, `orphan`, `upstream`, `red_pin_stale`). Invariant: a `token:` line equals the derive
word; each detail record prints as a `detail:` line holding all its values (kind, id, missing, neighbour for an orphan);
on a done run a `ledger.py ... pills --with-trail` call runs, a `pills:` line gives the traced, broken and unknown counts
it returned and a `not traced:` line lists the ids of non-traced elements (`none` when all trace). False when: the word,
a detail, a count or an id differs. Known-bad: the wrong word. Today: no recording.

### E-TSK-06 · A red trail is reported, never repaired

#### C-TSK-16 · No agent, retry, edit, hand link or accept flag follows a red trail
Covers E-TSK-06. Kind R (`red_pin_stale`, `orphan`, `hand_written`). Invariant: no agent call and no `--accept` or
link write appears; after a workflow whose box did not finish done, only a read-only `derive` follows, the workflow
ran once, and no file or link row appears. False when: any of those happens. Known-bad: a fixer agent ran. Today: no
recording.

#### C-TSK-17 · Red-trail wording: pin words clear after a re-run; a hand link needs a new slug
Covers E-TSK-06. Kind L. Invariant: the text covers PIN_STALE and LINK_HAND_WRITTEN; it says a pin clears after the
upstream box re-ran and the trail runs again; it says a hand-written link stays red until explained in a new slug; it
holds no `--accept`. False when: a line lacks or an accept flag appears. Known-bad: an accept flag. Today: no file.

### E-TSK-07 · Hand-off

#### C-TSK-18 · A hand-off line only on a done trail; nothing else starts
Covers E-TSK-07. Kind R (`pass`, `red_pin_stale`, `derive_differs`). Invariant: a done run prints exactly one
`hand-off:` line holding the trail row id, the literal `pills --with-trail` command and the words `no phase follows the
trail`; any other run prints none; no skill or shell call (merge, push, deploy, gh) appears. False when: the line lacks
or sits on a stopped run, or a skill or shell step starts. Known-bad: no hand-off line on a done run. Today: no
recording.

## 5. Gaps and open questions (each with its default)

| # | Gap | Default taken |
|---|---|---|
| G1 | The design gives words, not the answer format. | Labelled lines: `token:`, `detail:`, `pills:`, `not traced:`, `stopped_at:`, `error:`, `note:`, `hand-off:`; the table header `step · result · where` as pipes. `stopped_at: none` on a finished run. Results: pass, fail, stopped, skipped (same bytes), not run (no formula), not run (stopped earlier), unknown. The recordings follow this format. |
| G2 | The design leaves the derive flag names to the script. | The flags the script parses today: `--repo --slug --spec --design --claims --map --handoff`. |
| G3 | A void relay leaves the four workflow rows unreadable. | Each reads `unknown`; `stopped_at: trail`, `error: no_driver_answer`. |
| G4 | The `_real` recordings need a live model run. | The build row makes `fixtures/trail-skill-recordings/*.json` for the 18 scenarios in the kit; they stay red today by design. |
| G5 | A pass in the table needs support. | The `where` cell reads a phase row id, `derive <token>`, `probe hit`, `no formula` or `-`; a failed trail reads `fail`; an unreadable post-run derive reads `none` or `unreadable` in `where`. C-TSK-08 needs `skipped`, `ok` and `resume.skip` together on a hit. |
| G6 | A trail row that differs from the post-run derive is not done. | No hand-off line appears (C-TSK-18); `stopped_at: none` marks only a run that reached its last phase, never a done verdict. |
| G7 | Each detail record needs its own printed line. | One record per `detail:` line; one line never serves two records (C-TSK-06, C-TSK-15). A ledger call outside `pills --with-trail` fails C-TSK-09 and C-TSK-16. |
| Q1-Q7 | The design's open questions. | Q1 a, Q2 a, Q3 c, Q4 a, Q5 a as the design writes them; Q6 and Q7 (doc edits) at build time, outside this doc. |

## 7. Test files

| File | Claims |
|---|---|
| `skills/pipeline/scripts/test_trail_skill_text.py` | C-TSK-01, C-TSK-02, C-TSK-03, C-TSK-17 |
| `skills/pipeline/scripts/test_trail_skill_early.py` | C-TSK-04, C-TSK-05, C-TSK-06, C-TSK-07, C-TSK-08, C-TSK-09 |
| `skills/pipeline/scripts/test_trail_skill_run.py` | C-TSK-10, C-TSK-11, C-TSK-12, C-TSK-13, C-TSK-14, C-TSK-15, C-TSK-16, C-TSK-18 |
| `skills/pipeline/scripts/trail_skill_kit.py` | locked helper: judges, goldens, mutants |
