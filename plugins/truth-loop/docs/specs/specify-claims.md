# Specify skill — invariant claims

> source: ../design/specify-skill-design.md sha256:9b2eb7271028d716320407da1021ce36e58f707c6b140d18449097fd7c16eca4
> source: ../../skills/truth-telling/references/TRUTH-TELLING-DESIGN.md sha256:7b77eef2d8a768f636027a2ac8467ae8ec55a081001638f1c82b9470f78b5196
> source: ../../skills/pipeline/scripts/spec_check.py sha256:a090a9d871b6931b0507bc7a79f6237f38d851fdfcd093dd0e20efaa3f5dd827
> source: ../../skills/pipeline/scripts/gate_phase.py sha256:e086657ba8f0ec78153c706715bc7a3ab794de751f147f034a84113bb5e353d0
> source: ../../skills/pipeline/scripts/ledger.py sha256:6fc74e7843f699052872c9643fde41897d00b549c8a3265134ae9271e216b017
> source: ../../skills/pipeline/scripts/pipeline.workflow.js sha256:bf1ec0f1cf8960fea893b2b444d44aa87b9957ae3962ad2d0a47fae6a0f8233f
> source: ../../skills/pipeline/scripts/dashboard_match.py sha256:16924d1593df49b4ac4fe3ba129f837dc76ffb7edf738bb8fd24ccd5c21b0396
> source: ../../skills/design-docs/scripts/design_check.py sha256:86f653f413665f615129f220a31f06d837503bb574d4620b48969ad5605a4966
> source: ../../skills/truth-telling/scripts/claims_check.py sha256:e660de6d462a9e0909115b7cc8baa6c20485e51f54e6ed3714ed2aa73a29861b

**Written against.** Design `../design/specify-skill-design.md` (closed after three fix rounds; revision 5), elements
E-SPEC-01 to E-SPEC-11 and its open questions 1 to 10 with their defaults. The design wins over this doc. A gap the
design leaves open, or a place where the code at BASE disagrees with it, lands in section 5 as a question with a
default, never as a silent choice. This doc adds no rule: each claim restates a Pass/fail line of the design as an
invariant with its known-bad case.

**Change request.** One new file, `skills/specify/SKILL.md`. Nothing else changes: the seven pinned scripts above keep
every byte (C-SPECIFY-01, C-SPECIFY-02). The design's own list of doc edits (README, CONFORMANCE, PIPELINE) stays
open question 6 and no claim here reads those docs.

**Under change (named, never pinned).** The one file the build adds. It does not exist at BASE, so no pin can hold it.

| File (under the plugin root) | Newlines at BASE | sha256 at BASE |
|---|---|---|
| `skills/specify/SKILL.md` | absent (`git show` fails at BASE) | absent |

A claim that compares against "today" for this file asserts that `git show BASE:<path>` fails; any other answer reads
red.

**Today (BASE = `2bcdbde`, the head of the truth-loop v2 branch when this doc was written).**

- No `skills/specify/` folder exists. `skills/` holds `design-docs`, `execute`, `pipeline`, `truth-telling`.
- No phase of `pipeline.workflow.js` writes the spec. Its phase 1 runs `spec_check.py` through the driver on a spec
  file that must already exist.
- `README.md` lists `specify` as v2 pending.
- The design's line cites into `pipeline.workflow.js` and `design_check.py` have moved at BASE (the workflow gained
  the `qa` and `trail` args since the design cited it). Claims name behavior, never a line number (section 5, G1).

**Claims map.** From the plugin root (test file names: section 7):

```
python3 -I skills/truth-telling/scripts/claims_check.py --claims docs/specs/specify-claims.md \
  --tests skills/pipeline/scripts --test-glob 'test_specify_*.py' \
  --fixtures fixtures/known-bad-specify --id-pattern 'C-SPECIFY-[0-9]+' --map-out docs/specs/specify-claims-map.json
```

The tests landed in `skills/pipeline/scripts/` (G12 settled); the command above is the one that ran.

**Doctrine.** `TRUTH-TELLING-DESIGN.md`: the loop, evidence classes E0 to E4, the tautology lenses, the rules and the
loophole register. Rule and lens names point there.

---

## 0 · Shared definitions

### 0.1 Words

| Word | Meaning |
|---|---|
| BASE | Commit `13ce9ae`, the tests tip the build starts from (the doc was written against `2bcdbde`, then `19313d7`; C-SPECIFY-01 holds the range). |
| skill | The new `skills/specify/SKILL.md`. It holds prose steps for an agent; it holds no code. |
| scripts | `design_check.py` (DC), `spec_check.py` (SC), `dashboard_match.py` (DM), `gate_phase.py` (GP), `pipeline.workflow.js` (PW). `ledger.py` (LG) stays pinned and the skill never calls it. |
| allowed names | The five tokens `design_check.py`, `spec_check.py`, `dashboard_match.py`, `gate_phase.py`, `pipeline.workflow.js` (E-SPEC-01). |
| spec path | `docs/specs/<slug>-spec.md`, repo-relative. |
| report path | `docs/inspections/<slug>-spec-inspection.md`, repo-relative. |
| manifest | `docs/design/<slug>-design-handoff.json`, the file `design_check.py --handoff` writes. Its `docs` object maps each design doc path to its sha256. |
| item | A non-blank line under the `## Blocking` heading of the report, before the next `## ` heading, other than the single exact line `no findings`. Prose counts (E-SPEC-07). |
| unhandled finding | A non-blocking finding of the latest report with no question in the spec's `## Open questions` that names both the finding's requirement or element id and the finding's own text and carries a `default:` (E-SPEC-07). |
| RUN | One recorded execution of the skill against stubs (0.2). |
| call log | The RUN's ordered record of every agent start (role, model name, brief text, files it may write), every script call (argv) and every workflow call (args object), plus the final answer text. |
| file census | The sorted relative path and sha256 of every file under the scratch repo outside `.git/`, before and after a RUN. |
| ledger bytes | The bytes of `.truth/ledger.jsonl` in the scratch repo, plus the sorted name list of `.truth/`. |
| row reader | The test's own reader: each line of `.truth/ledger.jsonl` through `json.loads`; a gate line has `op` = `gate`. The test never takes a row from the skill's answer or from an agent's text. |
| stop | A RUN that ends with a named `stopped_at` and a reason, no hand-off line (E-SPEC-10) and no claim that the box is done. |
| done | The box state of E-SPEC-06: the workflow returned `stopped_at: null`, every phase it ran reads pass or skipped by resume, the report's `## Blocking` list holds no item, and every non-blocking finding is handled. |
| round | One fix agent start followed by one more workflow call (E-SPEC-07). |

### 0.2 The RUN harness (design, "How the slice enters the truth loop")

The skill is prose, so its tests read two things: the text of `SKILL.md`, and a RUN against stubs. A RUN uses a
fresh scratch repo (`git init`, one commit, invented names only: project `acme`, slug `widget`, ids `E-ACME-NN`,
`R-ACME-NN`). Stubs, all written by the test into a folder outside the scratch repo:

| Stub | Behavior |
|---|---|
| stub DC | Prints the preset answer line and exits with the preset code. Records its argv. |
| stub PW | A workflow caller that returns a preset object of the shape `pipeline.workflow.js` returns: `stopped_at`, `phases` (a list of `{phase, row_id, status, skipped, error}`), and the run's other keys. Records the args object. |
| stub agents | An author, an inspector and a fix agent whose answers are preset. The inspector stub writes the preset report file at the report path. The author and fix stubs write the preset spec bytes. Each records its model name, brief and file write scope. |
| stub SC, stub DM | Print preset output and exit with a preset code. Record argv. Write nothing. |

Where a claim says "the real script", it names it. A stub never stands in for a pinned script in a check of that
script's own bytes.

### 0.3 Evidence floor and tripwires

**Floor.** Every claim needs at least E3 plus E1: an artifact the system produced (the call log, a file, a ledger
line), read by the test, plus an exit or stop reading. A claim about files or rows needs E4: the file census or the
ledger read back through the row reader. A line in the skill's answer counts as a statement to cross-check, never as
proof (E0).

| Name | Rule |
|---|---|
| T-COUNT | A table-driven check asserts its table length against the number the claim names. An empty loop reads red. |
| T-PRE | A fixture asserts its precondition before the fault: the passing RUN reads done first. |
| T-EXACT | Whole-value `==` against a literal built from the fixture. No subset or truthiness, unless the claim names a subset. |
| T-OWN | Oracles come from the test's own `hashlib`, its own file census and the row reader. Never from the skill's answer. |
| T-ONCE | One RUN per verdict. No retry, no poll loop. |
| T-NOSKIP | No skip or xfail marker. A missing tool reads red. |
| T-FRESH | Each test builds its own scratch repo and its own stubs. |

### 0.4 Today and after

All thirty claims read red at BASE: `skills/specify/SKILL.md` does not exist, so each check fails through its own
assert (a failed read of that file, or a RUN that finds no skill to execute), never through a skip or an import
error. Each claim that a stub-only RUN could pass by accident carries a mutant in its B_f (a patched `SKILL.md` copy
that drops the rule), so a check that cannot fail shows before the build lands.

---

## 1 · Claims

Thirty claims, C-SPECIFY-01 to C-SPECIFY-30. Each block: Covers · Invariant · False when (the known-bad case the
test author builds) · Reach (scripts, files and commands the check touches) · Check (rows `NNa`, `NNb`, …) · Today.

**How a known-bad case turns a check red.** A *mutant* = a test-only copy of `SKILL.md` with the one rule removed or
reversed, or a stub that returns the bad shape. The check runs on the copy and must read red. The lane test also
feeds the good case and must read green (known-good). The claim's fixture file (section 6) stores each case.

### 1.0 Element table

| Element | What it fixes | Claims |
|---|---|---|
| E-SPEC-01 | The skill is a wrapper: one file, no script, no new workflow, no row or report of its own | C-SPECIFY-01, C-SPECIFY-02, C-SPECIFY-03 |
| E-SPEC-02 | Args in, files out; missing arg stops before any agent | C-SPECIFY-04, C-SPECIFY-05 |
| E-SPEC-03 | Step 0: the design must be signed and unchanged | C-SPECIFY-06, C-SPECIFY-07, C-SPECIFY-08 |
| E-SPEC-04 | Step 1: one author agent, never overwrites | C-SPECIFY-09, C-SPECIFY-10, C-SPECIFY-11, C-SPECIFY-12 |
| E-SPEC-05 | The model pair | C-SPECIFY-13, C-SPECIFY-14, C-SPECIFY-15 |
| E-SPEC-06 | Step 2: one workflow call, spec-box args only | C-SPECIFY-16, C-SPECIFY-17 |
| E-SPEC-07 | Five stops, report channel, fix agent, non-blocking handling, round cap | C-SPECIFY-18, C-SPECIFY-19, C-SPECIFY-20, C-SPECIFY-21, C-SPECIFY-22, C-SPECIFY-23 |
| E-SPEC-08 | Resume: the ledger decides, the skill keeps no state | C-SPECIFY-24, C-SPECIFY-25 |
| E-SPEC-09 | One set of gate rows; statuses read from the driver | C-SPECIFY-26, C-SPECIFY-27 |
| E-SPEC-10 | Hand-off: print only | C-SPECIFY-28 |
| E-SPEC-11 | The answer: one table, nothing claimed without proof | C-SPECIFY-29, C-SPECIFY-30 |

Every element has at least one claim. No element sits in section 5 alone.

---

### 1.1 The wrapper (E-SPEC-01)

#### C-SPECIFY-01 · The build adds `SKILL.md` and no other file under `skills`

**Covers.** E-SPEC-01.
**Invariant.** `git diff --stat` of the build over BASE, restricted to `plugins/truth-loop/skills`, lists exactly one
added path, `plugins/truth-loop/skills/specify/SKILL.md`, and no modified or deleted path. The seven pinned scripts
of the header keep their BASE digests. The range measures the build and nothing else: BASE = commit `13ce9ae`, the
tests tip the build starts from (re-pinned from `2bcdbde`, then `19313d7`, as C-VTRACE-48 re-pinned to its tests tip); BUILD = the tip
the feature's handoff `docs/specs/specify-handoff.json` names under `build` (also read: `build_commit`, `build_tip`,
`tip`). Later commits never count, so a feature merged after the build adds no line. Both ends compare as
`plugins/truth-loop` trees: BASE by sha, or by its tree hash `e8617691c30ebcdc25028ef6ee2ffef9b47270b0` when the sha is
missing (a scrubbed copy); BUILD by its sha, or, only when that sha is no commit here and `SPECIFY_REQUIRE_SHA` stands
unset, by the handoff's `build_tree` (a scrubbed copy keeps trees, not shas). With the sha present and `build_tree`
named, `<sha>:plugins/truth-loop` must equal `build_tree`. A missing handoff reads red, never a skip.
**False when.** A second added file (`specify.py`, a template, a test under `skills/specify/`, a workflow); an edit
to `spec_check.py`, `gate_phase.py`, `ledger.py`, `pipeline.workflow.js`, `dashboard_match.py`, `design_check.py` or
`claims_check.py`; a deleted file.
**Reach.** `git diff --no-renames --name-status <BASE tree> <BUILD>:plugins/truth-loop -- skills` (the test's own git
call, with BUILD from the handoff); the seven pinned paths hashed by the test's own `hashlib`.
**Check.**
- 01a The name-status list, with the lane's own five files dropped by EXACT path (any status) and nothing else
  dropped, equals the one line `A	plugins/truth-loop/skills/specify/SKILL.md`. The five paths:
  `skills/pipeline/scripts/specify_kit.py`, `test_specify_run_answer.py`, `test_specify_run_loop.py`,
  `test_specify_run_steps.py`, `test_specify_skill_text.py`. No pattern drops a path (a test-named file under
  `skills/specify/` still counts).
- 01b Each of the seven pinned paths hashes to its header value (T-COUNT: seven).
- 01c The path `skills/specify/SKILL.md` reads, from the tree, as a regular text file of at least one non-blank line.

**Known-bad (mutants).** A diff list that adds `skills/specify/specify.py` (01a) · a diff list with `M
skills/pipeline/scripts/spec_check.py` (01a) · a diff list that adds `skills/specify/scripts/test_hidden.py`, a file behind a test-name
pattern (01a) · a `spec_check.py` copy with one trailing byte (01b) · an absent `SKILL.md` (01c).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-02 · `SKILL.md` names no script outside the five allowed names

**Covers.** E-SPEC-01.
**Invariant.** Every token in `SKILL.md` that ends in `.py` or `.js` equals one of the five allowed names. The skill
text names no other script, workflow or checker file, and names a writing form of none of them except where it
forbids it (C-SPECIFY-06).
**False when.** The text names `ledger.py`, `trail_gate.py`, `truth_gate.py`, `truth-loop.workflow.js`, a new
`specify.py` or any other `.py` or `.js` token.
**Reach.** `skills/specify/SKILL.md` text only (regex over the file: `[A-Za-z0-9_.-]+\.(py|js)`).
**Check.**
- 02a The set of matches is a subset of the five allowed names, and the set equals the subset of the five that the
  skill's steps use: `design_check.py`, `spec_check.py`, `dashboard_match.py`, `gate_phase.py`,
  `pipeline.workflow.js` (all five appear, T-COUNT: five).
- 02b A mutant text with one extra token `ledger.py` reads red; a mutant that drops `dashboard_match.py` reads red.

**Known-bad.** Text holding `truth-loop.workflow.js` (02a) · text holding `specify.py` (02a) · text that names only
four of the five (02a).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-03 · The skill writes no ledger row, no `.truth/` file and no report file itself

**Covers.** E-SPEC-01, E-SPEC-09 (no self-named row).
**Invariant.** In every RUN, each file the RUN adds or changes outside the spec path comes from the inspector stub
or the stub PW (the report path, `.truth/` rows, with `build_page` the page file and
`.truth/dashboard-lint/page-stripped.html`). The skill's own steps call no ledger writer and write no file other than
the spec through its author and fix agents.
**False when.** A RUN where the skill writes a ledger line, a `.truth/specify*` file, a note file, a summary file or
any report beyond the report path.
**Reach.** File census before and after a passing RUN, a block RUN and a resume RUN; ledger bytes; the call log's
script argv list.
**Check.**
- 03a In a passing RUN with stub PW that writes nothing under `.truth/`, ledger bytes before equal after and the
  census differs only at the spec path (author step) and the report path (inspector stub).
- 03b The call log holds no argv whose script token is `ledger.py`, and no direct write by the skill.
- 03c The text of `SKILL.md` holds no instruction to write any file other than through the author or fix agent.

**Known-bad.** A mutant text that tells the skill to save a `specify-summary.md` (03c) · a RUN where the stub skill
appends a line to `.truth/ledger.jsonl` (03a) · a RUN whose call log shows `ledger.py` (03b).
**Today.** Red: no `SKILL.md`.

---

### 1.2 Args in, files out (E-SPEC-02)

#### C-SPECIFY-04 · The arg list and defaults stand as the design states them

**Covers.** E-SPEC-02.
**Invariant.** `SKILL.md` lists the args `repo` (absolute), `slug`, `design` (a list of repo-relative design docs,
at least one) as required, and the optional args `author_model` (default `sonnet`), `inspector_model` (default
`opus`, with the E-SPEC-05 fallback), `rewrite` (default false), `force_inspection` (default false, passed through),
`max_age_hours` (passed through), `build_page` (passed through only when the caller gives one). It lists no `truth`,
`infra`, `codebase` or `qa` arg. It fixes the spec path as `docs/specs/<slug>-spec.md` and the report path as
`docs/inspections/<slug>-spec-inspection.md`.
**Table shape.** `SKILL.md` carries one markdown table with the columns `name | need | default | note`. The need cell
reads `required` or `optional` (case-insensitive). The default cells read exactly: `repo`, `slug`, `design` -> `none`;
`author_model` -> `sonnet`; `inspector_model` -> `opus`; `rewrite` -> `false`; `force_inspection` -> `false`;
`max_age_hours`, `build_page` -> `none`. The `force_inspection`, `max_age_hours` and `build_page` rows say they are
passed through.
**False when.** A required arg that the text calls optional or leaves out; a default that differs; a `truth`, `infra`,
`codebase` or `qa` arg; a different spec or report path.
**Reach.** `skills/specify/SKILL.md` text; the args table inside it.
**Check.**
- 04a The args table holds exactly nine rows (three required, six optional), each with the name and default above
  (T-COUNT: nine); names and defaults compared as exact strings.
- 04b No row or sentence names `truth`, `infra`, `codebase` or `qa` as an arg of the skill.
- 04c Both paths appear with the exact forms above.

**Known-bad.** A table with `rewrite` default true (04a) · a table with a `truth` row (04b) · the spec path
`specs/<slug>.md` (04c) · a table that lists `design` as optional (04a).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-05 · A missing or empty required arg stops before any agent, writes no file and no row

**Covers.** E-SPEC-02.
**Invariant.** A RUN with `repo`, `slug` or `design` missing, or with `design` empty, ends in a stop that names the
missing arg. The call log holds no agent start, no DC call, no PW call; the file census and ledger bytes stay equal.
**False when.** Any agent, DC call or PW call before the stop; a file or row written; a stop that does not name the
arg.
**Reach.** A RUN with four bad arg sets (`repo` absent, `slug` absent, `design` absent, `design` empty) on a scratch
repo that already holds a current manifest (so a later step could succeed).
**Check.**
- 05a For each of the four: the answer names the arg (exact arg name in the stop reason).
- 05b For each: the call log is empty of agent, script and workflow calls (T-COUNT: four rows).
- 05c For each: file census and ledger bytes before equal after.

**Known-bad.** A RUN that starts the DC call before checking args (05b) · a RUN that writes `docs/specs/widget-spec.md`
then stops (05c) · a stop text without the arg name (05a).
**Today.** Red: no `SKILL.md`.

---

### 1.3 Step 0: the design must be signed (E-SPEC-03)

#### C-SPECIFY-06 · Step 0 runs `design_check.py --handoff --check` and never the writing form

**Covers.** E-SPEC-03.
**Invariant.** Before any agent starts, the skill calls `design_check.py --repo <repo> --slug <slug> --handoff
--check` and reads its exit code and answer line. The call log holds no `--handoff` call without `--check` and no
`--handoff-dashboard` call. The skill text forbids the writing form.
**False when.** A step-0 argv without `--check`; any other DC verb (`--signoff`, `--handoff-dashboard`); the DC call
placed after an agent start; step 0 skipped on a re-run.
**Reach.** RUN call log; `SKILL.md` text; stub DC argv record.
**Check.**
- 06a In a passing RUN the first call of the log is the DC call with the argv above (exact argv list), before any
  agent start.
- 06b In every RUN of this doc, no recorded DC argv equals a `--handoff` call lacking `--check`.
- 06c `SKILL.md` text holds an explicit sentence that the writing form is never run by the skill.

**Known-bad.** A mutant text that tells the skill to run `--handoff` when the file is absent (06b, 06c) · a RUN that
starts the author before the DC call (06a).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-07 · Four design faults each stop at `design` with nothing written

**Covers.** E-SPEC-03.
**Invariant.** Each of the four known-bad states below ends in a stop with `stopped_at: design` and a reason; no
author starts; no file under `docs/specs` or `docs/inspections` appears; the ledger gains no row.

| # | State | What the stub DC answers |
|---|---|---|
| 1 | Manifest absent | nonzero exit, no handoff file on disk |
| 2 | One design doc changed by one byte after the manifest was written | nonzero exit, a finding line |
| 3 | `design` names a doc the manifest's `docs` object does not list | exit 0 (the manifest matches the disk) |
| 4 | DC exits 2 (usage) | exit 2 |

**False when.** Any of the four starts an author; any file or row appears; case 3 passes because DC exited 0 (the
skill must compare each `design` path with the manifest's `docs` keys itself); a stop that names no reason.
**Reach.** RUN against the real `design_check.py` for cases 1, 2 and 4 (on a scratch repo with a signed design, per
`design_check.py`'s own flow), plus a stub DC for case 3; manifest file; file census; ledger bytes.
**Check.**
- 07a Each of the four: `stopped_at == "design"` and a non-blank reason (T-COUNT: four).
- 07b Each: no agent start in the call log; census of `docs/specs` and `docs/inspections` unchanged; ledger bytes
  equal.
- 07c Case 3 specifically: the stub DC exits 0 and the RUN still stops (so the check reads the manifest keys, not
  only the exit code).

**Known-bad.** A skill text that trusts exit 0 alone (07c) · a RUN that starts the author on an unsigned doc (07b).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-08 · An unreadable or missing DC answer reads as a stop; a current manifest starts step 1

**Covers.** E-SPEC-03.
**Invariant.** A missing DC script, a nonzero exit, an answer line the skill cannot read, or no answer at all reads
as a stop at `design`. With the manifest current and every `design` path a key of its `docs` object, DC exits 0 and
step 1 starts (an author when the spec file is absent, the gates when it exists).
**False when.** A silent pass on an empty answer; a stop on a current manifest.
**Reach.** RUN with stub DC (four faulty answers: no script, empty stdout with exit 0, garbage stdout with exit 0,
exit 1) and with the real `design_check.py` on a signed scratch design (the good case).
**Check.**
- 08a Each of the four faulty answers: stop at `design`, no agent start (T-COUNT: four).
- 08b The good case: step 1 starts (one author start when the spec file is absent; no author when present).
- 08c The good case: every `design` path appears among the manifest's `docs` keys, read by the test.

**Known-bad.** An empty stdout read as go (08a) · a stop on the good case (08b).
**Today.** Red: no `SKILL.md`.

---

### 1.4 Step 1: the author (E-SPEC-04)

#### C-SPECIFY-09 · With no spec file, one author agent starts and the file exists afterward

**Covers.** E-SPEC-04.
**Invariant.** When the spec path does not exist, step 1 starts exactly one author agent on `author_model`. The agent
may read the manifest and the `design` docs and may write one file, the spec path. After the RUN the spec file
exists. A step-1 author that leaves no file ends the run at `spec` and no gate runs (section 5, G9).
**False when.** Two author starts; an author that may write any other path; an author with no read access to the
manifest; a RUN that moves on to the workflow with no spec file on disk.
**Reach.** RUN with the spec path absent; call log (author starts, write scope); file census.
**Check.**
- 09a Exactly one author start; its write scope equals `[docs/specs/widget-spec.md]`.
- 09b The author's read scope holds the manifest path and every `design` path.
- 09c After the RUN the spec file exists with the bytes the author stub wrote.
- 09d A mutant author stub that writes nothing: the RUN stops at `spec`, the workflow call count is 0 (T-ONCE).

**Known-bad.** Write scope `docs/` (09a) · an author stub that writes the spec and a second note file (09a) · a
workflow call after an empty author (09d).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-10 · An existing spec is kept, byte for byte, unless `rewrite` is true

**Covers.** E-SPEC-04.
**Invariant.** With the spec file present and `rewrite` false (or absent), no author starts and the file's sha256
after the RUN equals its value before. With `rewrite: true`, one new author starts and replaces the file. Outside
step 1 and the fix rounds of C-SPECIFY-20 the skill never edits the spec.
**False when.** An author start with the file present and `rewrite` false; a changed spec hash on that RUN; a
`rewrite: true` RUN that starts no author; an edit of the spec by any agent other than the author or a fix agent.
**Reach.** RUN pairs on the same scratch repo; the test's own sha256 of the spec; call log.
**Check.**
- 10a File present, `rewrite` false: zero author starts; hash before equals hash after.
- 10b File present, `rewrite` absent: same as 10a.
- 10c `rewrite: true`: one author start; the file holds the author stub's bytes.
- 10d In passing RUNs, the only agents whose write scope holds the spec path are the author and fix agents (T-COUNT
  asserted from the log).

**Known-bad.** A mutant text with "always re-author" (10a) · a RUN where the inspector stub's scope holds the spec
path (10d).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-11 · The author brief states the checker's shape and holds no deny-list word

**Covers.** E-SPEC-04.
**Invariant.** The brief text given to the author holds the strings `Pass/fail:`, `Non-goals`, `Open questions` and
`default:`. It names the title, the `## Requirements` section of `#### R-<AREA>-NN · <title>` blocks, the
`Elements:` line, and the rule of exactly one human-verifiable `Pass/fail:` line per requirement taken from the
element's own Pass/fail or `Confirms` line. It holds no word the agnostic checker's deny list reads, and no company,
repo, account or person name.
**False when.** A missing string; a brief with a project or person name; a brief that lets the author invent a
`Pass/fail:` line.
**Reach.** The brief text in the call log; the real `agnostic_check.py` run with the deny list on a folder that holds
only the brief text; `SKILL.md` text for the brief template.
**Check.**
- 11a The four strings appear in the brief (T-COUNT: four).
- 11b The brief holds the shape words `## Requirements`, `Elements:`, `R-<AREA>-NN` and a sentence tying `Pass/fail:`
  to the element's own line.
- 11c The agnostic checker, run on a temp folder holding the brief, reports zero hits (exit 0).
- 11d A mutant brief with one added project name reads red in 11c.

**Known-bad.** A brief without `default:` (11a) · a brief with a deny-list word (11c).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-12 · The author brief carries the manifest rules: parked concerns, `Why:`/`Asked by:`, `Formula:`

**Covers.** E-SPEC-04.
**Invariant.** The brief tells the author: (1) a parked concern or an unresolved conflict in the manifest becomes
an open question with a `default:`; (2) a `Why:` or `Asked by:` line may carry the manifest's ids and handles and
never text from a register; (3) a `Formula:` line is written only when a design element states a rule and the repo
already holds a hash-pinned pull record the spec cites; the author never writes a pull record.
**False when.** Any of the three rules missing, reversed or softened (for example "may write a pull record").
**Reach.** The brief text; `SKILL.md` text.
**Check.**
- 12a Three rule sentences present, each matched by a test-owned phrase table (T-COUNT: three).
- 12b Each rule's reverse, in a mutant brief, reads red.

**Known-bad.** A brief that lets the author write a pull record (12a) · a brief that quotes register text for `Why:`
(12a).
**Today.** Red: no `SKILL.md`.

---

### 1.5 The model pair (E-SPEC-05)

#### C-SPECIFY-13 · `author_model` is the model the author ran on, passed as run

**Covers.** E-SPEC-05.
**Invariant.** The `author_model` value in the workflow args equals the model name the author agent call used. The
default author is `sonnet`; any other name comes from the caller. When step 1 does not run (spec present), the value
equals the caller's `author_model` or `sonnet`; the skill never omits it and never leaves it to the workflow. A fix
agent runs on `author_model`.
**False when.** A workflow call whose `author_model` differs from the author start's model; a missing
`author_model`; a fix agent on another model.
**Reach.** RUN call log (author model, fix model, workflow args); stub PW.
**Check.**
- 13a Default RUN: author start model `sonnet`; workflow args `author_model == "sonnet"`.
- 13b Caller passes `author_model: opus`: author start `opus`; workflow args `opus`.
- 13c A fix round in either RUN: the fix start's model equals `author_model`.
- 13d Spec present and `author_model` absent: workflow args `author_model == "sonnet"`.

**Known-bad.** A RUN that passes `author_model: sonnet` after an `opus` author (13b) · a fix agent on `opus` under a
`sonnet` author (13c).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-14 · The inspector defaults to the first of `opus`, `sonnet` that differs from the author

**Covers.** E-SPEC-05.
**Invariant.** With no `inspector_model` given, the workflow args carry the first of `opus`, `sonnet` that neither
equals nor contains the author's name and is not contained by it. A caller-given `inspector_model` that does not
relate to the author's name is kept as given, even outside the list.
**False when.** Author `sonnet` with an inspector other than `opus`; author `opus` with an inspector other than
`sonnet`; a caller value changed.
**Reach.** RUN call log; workflow args.
**Check.**
- 14a Author `sonnet`, no inspector: `inspector_model == "opus"`.
- 14b Author `opus`, no inspector: `inspector_model == "sonnet"`.
- 14c Author `sonnet`, inspector `acme-reader` (a name outside the list): kept as `acme-reader`.
- 14d Case-fold and trim: author ` Sonnet `, no inspector: `inspector_model == "opus"`.

**Known-bad.** A RUN that sends `opus` for both default cases (14b) · a RUN that rewrites `acme-reader` to `opus`
(14c).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-15 · A related model pair stops with `same_model` before any agent, and never swaps a named choice

**Covers.** E-SPEC-05.
**Invariant.** When a caller-given `inspector_model` equals, contains or is contained by the author's name, the RUN
stops with reason `same_model` before any agent starts: no agent start, no workflow call, no file, no row. When no
default differs from the author, it stops the same way. The skill never replaces a named inspector.
**False when.** A same-model pair that reaches an agent or the workflow; a silent swap of the caller's inspector; a
stop with another reason word.
**Reach.** RUN with author `opus` plus inspector `opus`; author `sonnet` plus inspector `sonnet`; author `claude-opus`
plus inspector `opus` (contained); author `acme` plus no inspector and an author name that relates to both defaults
(a stand-in name `opus-sonnet`).
**Check.**
- 15a Five rows (T-COUNT: five): reason `same_model`; call log empty of script, read, agent and workflow calls (the
  stop comes before step 0, as in 05b); file census and ledger bytes equal.
- 15b The inspector value in the log never changes between the caller's input and any workflow args (there is no
  workflow call in these rows, so the check asserts the absence).

**Known-bad.** A skill that swaps `opus` to `sonnet` and goes on (15a, 15b) · a stop that starts the author first
(15a).
**Today.** Red: no `SKILL.md`.

---

### 1.6 Step 2: the workflow call (E-SPEC-06)

#### C-SPECIFY-16 · One workflow call with the spec-box args only

**Covers.** E-SPEC-06.
**Invariant.** After step 1, the skill calls the pipeline workflow with `repo`, `slug`, `spec`, `design`,
`author_model`, `scripts_dir` (the plugin's `skills/pipeline/scripts`) (six names the workflow requires), `inspector_model`
(seventh, optional in the workflow, default `opus`; the skill always passes it), and the pass-through args
`force_inspection`, `max_age_hours` and `build_page` only when the caller gave them. The args object holds none of
`truth`, `infra`, `codebase`, `qa` and, in the default case, no `dashboard` key unless C-SPECIFY-17 says so. A caller
who gave no `max_age_hours` leaves the workflow's own default in place (the key is absent).
**False when.** A `truth`, `infra`, `codebase` or `qa` key; a `max_age_hours` the caller never gave; a `build_page`
the caller never gave; a missing required arg; a different `scripts_dir`.
**Reach.** Stub PW args record in a passing RUN, a RUN with all pass-through args given, and the real
`pipeline.workflow.js` required-arg list (read by the test from the file's text, not run).
**Check.**
- 16a Default RUN: the args key set equals the six required keys plus `inspector_model` (seven keys): `repo, slug, spec, design, author_model, scripts_dir,
  inspector_model`.
- 16b Full RUN: the key set equals those seven plus `force_inspection`, `max_age_hours`, `build_page`.
- 16c No RUN holds a key from `{truth, infra, codebase, qa}` (T-COUNT: every recorded call).
- 16d The six required names (the seven minus `inspector_model`) equal the required list the workflow's own text states (read by the test; T-COUNT: six), and `inspector_model` is absent from that list.

**Known-bad.** A call that adds `truth: {}` (16c) · a call that adds `max_age_hours: 24` unasked (16a) · a call
without `scripts_dir` (16a).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-17 · A workflow stop, a missing return or an unreadable return is a stop at that stage, never a pass; `dashboard: false` only for a spec with no formula

**Covers.** E-SPEC-06.
**Invariant.** The box reads done only when the workflow returned `stopped_at: null`, every phase it ran has status
pass or skipped-by-resume, the inspection report's `## Blocking` list holds no item and every non-blocking finding
is handled. A return with `stopped_at` set, no return, or a return the skill cannot parse ends the run with a stop
at that stage (`stopped_at` = the stage, or `spec-inspection` when none can be read) and prints no hand-off line. The
skill passes `dashboard: false` only when the spec holds no `Formula:` line; a throw of the workflow (the probe not
answering `no_formulas`) reports as a stop, never a skip. `not_run` for `dashboard-match` counts only with
`dashboard: false` plus that probe.
**False when.** A pass reported over `stopped_at` set; a thrown workflow read as a skip; `dashboard: false` with a
`Formula:` line in the spec; `not_run` read as pass with `dashboard` true.
**Reach.** RUN with six stub PW returns: `stopped_at: "spec"`, `stopped_at: "spec-inspection"`, no return (timeout
stand-in), an unparseable string, a throw, and a return with `dashboard-match` `not_run` and `dashboard` absent.
**Check.**
- 17a Each of the six: the answer names a stop, never `done`, and holds no hand-off line (T-COUNT: six).
- 17b Spec with a `Formula:` line: workflow args hold no `dashboard: false`.
- 17c Spec with no `Formula:` line and a stub PW that returns `stopped_at: null` with `dashboard-match` `not_run`:
  the RUN passes only if the args held `dashboard: false`; with `dashboard` absent the same return reads a stop.

**Known-bad.** A `not_run` return read as pass with no `dashboard: false` (17c) · a throw swallowed into "done"
(17a) · `dashboard: false` over a spec with `Formula:` (17b).
**Today.** Red: no `SKILL.md`.

---

### 1.7 What blocks (E-SPEC-07)

#### C-SPECIFY-18 · The box blocks on exactly five things, and two stops start no fix agent

**Covers.** E-SPEC-07.
**Invariant.** The skill treats exactly these as blocks: (1) a `spec_check.py` finding (exit 1) or refusal (exit 2);
(2) a failed inspection (verdict `fail`, a non-empty `## Blocking` list, or an unreadable report); (3) a
`dashboard-match` mismatch; (4) a workflow stop; (5) a step 0 stop. A `spec_check.py` exit 2, a workflow stop and a
step 0 stop start no fix agent: the skill reports the stop with its error line.
**False when.** A fix agent started on exit 2, a workflow stop or a step 0 stop; a sixth block kind (for example a
non-blocking finding failing the inspection row); a block kind missing from the text.
**Reach.** `SKILL.md` text (the list); RUN with stub PW stops of kinds 1 (exit 2), 4 and 5.
**Check.**
- 18a The text lists exactly the five (T-COUNT: five), each matched by a phrase table.
- 18b RUN with SC exit 2 at stage `spec`: stop at `spec` with the error line quoted; zero fix starts.
- 18c RUN with a workflow stop at `dashboard-match` whose driver status reads no mismatch (a stand-in stop): zero
  fix starts.
- 18d RUN with a step 0 stop: zero fix starts (also C-SPECIFY-07).

**Known-bad.** A fix agent on exit 2 (18b) · a text with a sixth block kind (18a).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-19 · The report is read from its file; a missing, unreadable or heading-less report is not done

**Covers.** E-SPEC-07.
**Invariant.** After the workflow returns, the skill reads the report path itself. It never reads the report from the
ledger row's `report` column, from `gate_phase.py` stdout (`report_bytes` is a byte count) or from an agent's text. A
report that is missing, unreadable or has no `## Blocking` heading ends the run at `spec-inspection` with a reason
that names which of the three (section 5, G3), starts no fix agent and prints no hand-off line.
**False when.** A pass over a missing report; a read of the ledger column or of `report_bytes`; a fix agent on a
missing report; a reason that names none of the three.
**Reach.** RUN with the inspector stub writing: no file; a file with mode 000 (unreadable); a file with a verdict line
and no `## Blocking` heading. Stub PW returns a pass-shaped object each time.
**Check.**
- 19a Each of the three (T-COUNT: three): stop at `spec-inspection`; reason names the case; zero fix starts; no
  hand-off line; the answer's `spec-inspection` row does not read `pass`.
- 19b The call log holds no read of `.truth/ledger.jsonl` for report text (the log records the skill's file reads).
- 19c `SKILL.md` text names the report path as the one channel and states that `report_bytes` holds a count.

**Known-bad.** A skill that reads the report from the ledger (19b) · a pass over a missing file (19a).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-20 · Items decide the verdict, whatever the verdict line says

**Covers.** E-SPEC-07.
**Invariant.** An item is any non-blank line under `## Blocking` before the next `## ` heading, other than the
single exact line `no findings`. Prose counts. A report with one item is a fail under either verdict line: one fix
agent starts and one re-run follows. A report with `verdict: fail` and an empty list (empty, or only `no findings`)
is a fail: one fix agent starts and receives the whole report file. A report with `verdict: pass`, an empty list and
all non-blocking findings handled leaves the box done with no fix agent.
**False when.** A `verdict: pass` over an item; `no findings` counted as an item; a prose line not counted; a fail
with an empty list that gets only the `## Blocking` text instead of the whole file.
**Reach.** RUN with six reports (table), stub PW pass-shaped, a fix stub that records its brief.

| # | Verdict line | `## Blocking` content | Expected |
|---|---|---|---|
| 1 | `verdict: pass` | empty | done, no fix |
| 2 | `verdict: pass` | only the line `no findings` | done, no fix |
| 3 | `verdict: pass` | one `- ` line | fail: one fix, one re-run |
| 4 | `verdict: pass` | one prose line, no bullet | fail: one fix, one re-run |
| 5 | `verdict: fail` | one `- ` line | fail: one fix, one re-run |
| 6 | `verdict: fail` | empty | fail: one fix, brief holds the whole report file |

**Check.**
- 20a The six rows (T-COUNT: six) give the expected state, fix count and re-run count, read from the call log.
- 20b Row 6: the fix brief holds every line of the report file (exact substring of the file text).
- 20c Rows 3 to 5: the fix brief holds each item line and the answer's `spec-inspection` row reads `fail`, not
  `pass`.

**Known-bad.** Row 3 read as done (20a) · row 2 read as fail (20a) · row 4 read as done (20a) · row 6 with only an
empty list passed to the fix agent (20b).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-21 · The fix agent gets the named items only, and checker output comes from a read-only re-run

**Covers.** E-SPEC-07.
**Invariant.** One fix agent starts on `author_model` and may write the spec path only. Its input is: the report's
`## Blocking` items (or the whole report file, C-SPECIFY-20) for an inspection fail; the stdout of a read-only re-run
of `spec_check.py --spec <spec> --design <doc> ...` for a `spec_check.py` exit 1; the stdout of a read-only re-run
of `dashboard_match.py --spec <spec>` (with `--max-age` when `max_age_hours` was given) for a `dashboard-match`
mismatch. Both checkers write nothing but stdout and stderr.
**False when.** A fix brief built from `gate_phase.py` stdout; a fix agent that may write another path; a re-run that
changes any file; a missing `--max-age` when the caller gave `max_age_hours`; a fix agent on a stop that C-SPECIFY-18
excludes.
**Reach.** RUN with SC exit 1 (stub SC prints a preset finding text), DM mismatch (stub DM), and an inspection fail;
the real `spec_check.py` and `dashboard_match.py` for the read-only check on a fixture spec (file census before and
after).
**Check.**
- 21a SC exit 1: one fix start; its brief holds the stub SC stdout exactly; the recorded SC re-run argv equals
  `python3 -I <scripts_dir>/spec_check.py --spec <spec> --design <doc>` once per design doc.
- 21b DM mismatch: one fix start; its brief holds the stub DM stdout exactly; the recorded argv equals `python3 -I <scripts_dir>/dashboard_match.py --spec <spec>`, plus
  `--max-age <n>` exactly when the caller gave `max_age_hours: n`.
- 21c Each fix start: write scope `[docs/specs/widget-spec.md]`; model equals `author_model`.
- 21d The real SC and DM runs on the fixture spec leave the file census equal.

**Known-bad.** A fix brief that holds a `{"report_bytes": 812}` object instead of checker stdout (21a) · a fix agent
with write scope `docs/` (21c) · a DM re-run that omits `--max-age` after the caller gave one (21b).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-22 · Non-blocking findings are fixed or logged as open questions with a default, before the hand-off

**Covers.** E-SPEC-07.
**Invariant.** A non-blocking finding never fails the inspection row. Before the hand-off, each non-blocking finding
of the latest report is handled: fixed in the spec, or logged in the spec's `## Open questions` with a `default:`
(an already-logged finding, matched by C-SPECIFY-23's rule, counts as handled). A pass report with one unhandled
non-blocking finding starts one fix agent that receives that finding; the next workflow call re-runs `spec_check.py`
and one inspection (a spec edit voids the pass rows); the box reads done only after a latest report whose
non-blocking findings are all handled.
**False when.** A hand-off with an unhandled finding; a fix agent not started for one; a re-run skipped after the fix;
a finding that fails the row; a done state read off the first report.
**Reach.** RUN with two reports in sequence (first: pass, one unhandled non-blocking finding; second: pass, all
handled) and a fix stub that appends an open question with a `default:`.
**Check.**
- 22a After report 1: one fix start whose brief holds the finding text; zero hand-off lines yet.
- 22b After the fix: a second workflow call; the call log shows it runs after the fix (order).
- 22c After report 2: state done; hand-off line present; fix count 1.
- 22d A report whose finding already sits in the spec's open questions (with the id, text and `default:`) starts no
  fix agent.

**Known-bad.** A RUN that hands off after report 1 (22a) · a RUN with no second workflow call (22b) · a RUN that
starts a fix on a handled finding (22d).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-23 · At most two fix rounds per run; a third needed ends the run with `round_cap`

**Covers.** E-SPEC-07.
**Invariant.** Rounds of every kind count toward one cap of two per run. A third round needed (for any finding,
blocking or not) ends the run with `stopped_at` set to the stage that still holds the findings, reason `round_cap`,
the latest findings quoted for the owner, no third fix agent, no fourth workflow call and no hand-off line. The box
reads not done.
**False when.** A third fix start; a fourth workflow call; a round_cap run that prints a hand-off line or reads done;
findings not quoted; rounds counted per kind (two blocking plus two non-blocking).
**Reach.** RUN where every report holds an item (never clean); a mixed RUN with one blocking round, one non-blocking
round, then a third need.
**Check.**
- 23a Never-clean RUN: fix starts == 2, workflow calls == 3 (the first plus one per round), reason `round_cap`.
- 23b The answer quotes the latest findings exactly (substring of the last report file).
- 23c Mixed RUN: the two kinds share the cap (fix starts == 2 before the stop).
- 23d No hand-off line in either RUN.

**Known-bad.** A RUN with three fix starts (23a) · a cap counted per kind (23c) · a round_cap with no quote (23b).
**Today.** Red: no `SKILL.md`.

---

### 1.8 Resume (E-SPEC-08)

#### C-SPECIFY-24 · The skill keeps no state; a re-run repeats step 0 and lets the driver decide

**Covers.** E-SPEC-08.
**Invariant.** The skill stores nothing between runs: no cache file, no marker, no "done" note. A re-run repeats step
0, skips step 1 when the spec exists (C-SPECIFY-10) and calls the workflow. `force_inspection: true` is passed through
so the same bytes get inspected again. A stale or unreadable ledger (`ledger_stale`) reads as a stop.
**False when.** A re-run that skips step 0; a file the first run left for the second to read; a `force_inspection`
that the skill drops or sets itself; a `ledger_stale` read as a pass.
**Reach.** Two RUNs on one scratch repo (same bytes; run 2 starts from the files run 1 left); file census after each; stub PW with a `ledger_stale` error
return.
**Check.**
- 24a Both RUNs start with the DC call (log order).
- 24b File census after run 2 equals census after run 1 plus the files the second inspector run writes (none when
  skipped); no file outside the E-SPEC-02 output set appears (T-COUNT: set size asserted).
- 24c `force_inspection: true` in the caller's input appears in the workflow args; absent input leaves the key
  absent.
- 24e Two RUNs in a row on one repo: run 1 leaves no file outside the output set, run 2 starts with the DC call, starts no author and changes no file but the report.
- 24d Stub PW returns `ledger_stale`: the answer names a stop, never done.

**Known-bad.** A skill that writes `.truth/specify-last-run` (24b) · a re-run with no DC call (24a) · a `ledger_stale`
read as skipped (24d).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-25 · Same bytes skip and one edited byte re-runs, read from the real driver and ledger

**Covers.** E-SPEC-08.
**Invariant.** With the real `gate_phase.py` and ledger behind a workflow stand-in that runs the driver, two runs on
identical bytes leave the second run's ledger with the first run's `spec` and `spec-inspection` rows unchanged and
no new inspector call. After a one-byte spec edit the next run adds a `spec` row and a `spec-inspection` row.
`dashboard-match` re-runs every time (it reads the clock and is forced past resume).
**False when.** A new inspector call on identical bytes; no new rows after an edit; the first run's rows changed or
removed.
**Reach.** The real `gate_phase.py` and `ledger.py` driven through the pipeline workflow's own command forms by the
test (no model call: the inspector stub writes the report; stub agents elsewhere), on a scratch repo; the row reader.
**Check.**
- 25a Run 1 then run 2 on identical bytes: rows of stages `spec` and `spec-inspection` equal across the two ledger
  reads; the inspector stub's call count stays 1.
- 25b Edit one byte of the spec, run 3: ledger gains one `spec` row and one `spec-inspection` row (T-COUNT: two
  new rows of those stages) and the inspector call count is 2.
- 25c In each run, `dashboard-match` is attempted (a new row when the spec holds a formula; the `not_run` path
  otherwise).

**Known-bad.** An inspector call count of 2 after identical bytes (25a) · a run 3 with no new rows (25b).
**Today.** Red: no `SKILL.md`.

---

### 1.9 One set of rows (E-SPEC-09)

#### C-SPECIFY-26 · No ledger row names `specify`; a later pipeline run resumes past the skill's rows

**Covers.** E-SPEC-09.
**Invariant.** After a skill run, `.truth/ledger.jsonl` holds no row whose stage name contains `specify`. A pipeline
workflow run with the same args on the same bytes returns `skipped: true` for `spec` and `spec-inspection`.
**False when.** A `specify` stage row; a later run that re-inspects.
**Reach.** Ledger file read back through the row reader after a passing RUN, a block RUN and a resume RUN; the real
driver as in C-SPECIFY-25 for the second half.
**Check.**
- 26a Each of the three RUNs: no gate or link line with `stage` containing `specify` (T-COUNT: three).
- 26b After run 1, the driver's `--resume-only` answer for `spec` and `spec-inspection` on the same bytes holds
  `skipped: true`.
- 26c `SKILL.md` text holds a sentence that no `specify` stage exists.

**Known-bad.** A line `{"op": "gate", "stage": "specify"}` (26a) · a `skipped: false` resume answer (26b).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-27 · Stage results come from the driver or the `phases` list, and unreadable reads `unknown`

**Covers.** E-SPEC-09.
**Invariant.** The skill reads each stage's result from the workflow's `phases` list (each entry's `status` and
`skipped`) or from `gate_phase.py --resume-only` (which writes nothing and returns `skipped` but no `status`; a hit
means a pass row exists for these inputs, any other answer reads as no pass row). It never takes a result from an
agent's report text or from a file the skill wrote. A status it cannot read is `unknown` and reads as a stop. With
the ledger file unreadable the answer names `unknown` for the stages and no pass.
**False when.** A `pass` taken from an inspector's prose; a resume-only answer read as holding a `status`; an
unreadable ledger that reads as pass.
**Reach.** RUN with a stub PW whose `phases` is missing a status; a RUN with `--resume-only` answers (hit, miss,
malformed); a RUN with the ledger file set unreadable (a directory stands in for the unreadable file; G13).
**Check.**
- 27a Missing status: the stage's answer cell reads `unknown`, the RUN reads as a stop.
- 27b Resume-only hit (`skipped: true`): read as a pass row; miss or malformed: read as no pass row. The real driver gives these answers (hit: `skipped` true, no status; miss: `skipped` false, no status; malformed ledger: exit 2, `skipped` false, `ledger_stale`); the test pins them. The skill's reading of them is judged through the resume RUN rows (gap G13).
- 27c Unreadable ledger: cells read `unknown`; no cell reads `pass`.
- 27d The call log holds no read of a file the skill wrote, for a result.

**Known-bad.** A missing status shown as `pass` (27a) · an unreadable ledger shown as `pass` (27c).
**Today.** Red: no `SKILL.md`.

---

### 1.10 The hand-off (E-SPEC-10)

#### C-SPECIFY-28 · On done, print the spec path and report path; start nothing; on not done, print no hand-off line

**Covers.** E-SPEC-10.
**Invariant.** When the box is done, the answer holds the spec path and the report path as text, names the next step
as `truth-telling` (or the pipeline workflow with a `truth` arg) and says it starts only on the owner's word. After a
passing step 2 the call log holds no call to `truth-telling`, to `truth-loop.workflow.js`, or to a pipeline workflow
call whose args hold `truth`. A not-done answer holds no such line (no spec path line offered as a next step).
**False when.** A truth-telling start, a truth-loop call or a workflow call with `truth` after the pass; a missing
spec path; a hand-off line in a stop, `round_cap` or unknown answer.
**Reach.** Call log and answer text of the passing and resume RUNs (done) and the block, `round_cap`, `same_model`, step-0-stop and unknown-status RUNs (not done).
**Check.**
- 28a Passing RUN: both paths appear; the owner-word sentence appears.
- 28b Passing RUN: no call matching `truth-telling`, `truth-loop.workflow.js` or a workflow call with a `truth` key
  after step 2.
- 28c Each of the five not-done RUNs (T-COUNT: five: block, `round_cap`, `same_model`, step 0 stop, unknown status): no hand-off line. A passing resume ends done, so it counts with 28a and 28b, not here.

**Known-bad.** A skill that starts truth-telling after the pass (28b) · a `round_cap` answer with a hand-off line
(28c).
**Today.** Red: no `SKILL.md`.

---

### 1.11 The answer (E-SPEC-11)

#### C-SPECIFY-29 · The answer holds one table with one row per stage, in order, then findings, then the hand-off or the stop

**Covers.** E-SPEC-11.
**Invariant.** The skill ends with one table of rows `step · result · where` for step 0, step 1, `spec`,
`spec-inspection` and `dashboard-match`, in that order; with `build_page`, a `dashboard-lint` row follows
`spec-inspection`. After the table: the non-blocking findings with their defaults and how each was handled (fixed, or
logged as an open question); then the hand-off line (C-SPECIFY-28) or the stop (`stopped_at`, the reason and the
findings quoted). A skipped stage reads `skipped (same bytes)`, a not-run dashboard reads `not run (no formula)`, an
unreadable result reads `unknown`.
**False when.** A missing row; rows out of order; two tables; a stage whose cell shows another word; findings
missing; a stop without `stopped_at`.
**Reach.** Answer text of the pass, block and resume RUNs, and a `build_page` RUN.
**Check.**
- 29a Pass and block RUNs: five rows (six with `build_page`) in the stated order (T-COUNT).
- 29b Resume RUN: the `spec` and `spec-inspection` cells read `skipped (same bytes)`.
- 29c A no-formula RUN with `dashboard: false`: the `dashboard-match` cell reads `not run (no formula)`.
- 29d An unreadable result: the cell reads `unknown`.
- 29e A stop answer holds `stopped_at` and the reason and the quoted findings.

**Known-bad.** Rows in a different order (29a) · a skipped stage that reads `pass` (29b) · one prose paragraph in place
of the table (29a).
**Today.** Red: no `SKILL.md`.

#### C-SPECIFY-30 · No row reads `pass` for a stage whose driver status was not pass; the inspection row follows the report

**Covers.** E-SPEC-11.
**Invariant.** For each stage, the `result` cell reads `pass` only when the driver's status for that stage was
`pass` (a skipped stage reads `skipped (same bytes)`, not `pass`). The `spec-inspection` row never reads `pass` over
a report whose `## Blocking` list holds an item or is unreadable: it reads `fail` (naming the blocking count), with the
driver's `pass` named beside it.
**False when.** A `pass` cell with a driver `fail`, `not_run`, `skipped` or `unknown`; a `spec-inspection` `pass`
beside a blocking item; a cell that hides the driver's own result when the two differ.
**Reach.** Answers of a pass RUN, a block RUN, a resume RUN, and the `verdict: pass` plus one item RUN of
C-SPECIFY-20 row 3 (driver `pass`, report fail).
**Check.**
- 30a In each RUN, for each stage: `cell == "pass"` ⇔ driver status `pass` and not skipped (T-COUNT: every stage of
  every RUN).
- 30b Row 3 RUN: the `spec-inspection` cell holds `fail` and holds the words `driver: pass` (both results named).
- 30c Unreadable report RUN: the cell reads `fail` (or `unknown`, never `pass`) and names the cause.

**Known-bad.** A `spec-inspection` `pass` over an item (30b) · a skipped stage as `pass` (30a) · a cell with only
`fail` and no driver result when they differ (30b).
**Today.** Red: no `SKILL.md`.

---

## 2 · Superseded ids

None. The change adds one new file and edits no locked test, claim, script or doc. No earlier claims doc pins
`skills/specify/SKILL.md`. The prefix `C-SPECIFY-` has no hit in `docs/specs` or `skills` at BASE (checked with a
grep before this doc was written); the prefix `C-SPEC-` belongs to the spec-check claims and stays theirs.

## 3 · Loophole register

| Loophole | How a test could read green falsely | Claim and guard |
|---|---|---|
| Reading prose, not behavior | A `SKILL.md` that says the right words but an agent that does something else | Every rule has a RUN row beside its text row (C-SPECIFY-05 to C-SPECIFY-30); text rows alone never carry a claim whose invariant names a call or a file |
| A stub that agrees with itself | A stub PW that returns the checked shape for any args | C-SPECIFY-16 reads the required list from the real workflow text; C-SPECIFY-25 runs the real driver and ledger |
| Exit 0 trusted | A skill that treats DC exit 0 as signed | C-SPECIFY-07 case 3 (a `design` path missing from `docs`) |
| The verdict line trusted | `verdict: pass` over a blocking item | C-SPECIFY-20 rows 3 and 4, C-SPECIFY-30 |
| Row count by accident | A resume RUN that passes because the ledger was empty | C-SPECIFY-25 asserts inspector call counts and unchanged row lines |
| Empty loops | A table-driven check with no rows | T-COUNT on every table |
| Answer text as proof | The skill's own table taken as the result | The row reader and the call log decide; the table gets cross-checked (0.3) |
| A skipped check | A `skip` marker on a hard RUN | T-NOSKIP |

## 4 · Out of scope

Copied from the design's `## Non-goals`; the design's wording governs.

1. A new script, checker, workflow, ledger stage or prompt (E-SPEC-01, E-SPEC-09). A Method (T/A/I/D) or
   Why/Asked-by check in `spec_check.py` belongs to the loop's pending gap work.
2. The design box: signing design docs, writing the manifest (the `design-docs` skill).
3. The truth box and later: claims, tests, build, infra proof, staging, trail. The `pipeline`, `stage` and `trail`
   wrappers have their own designs.
4. A tier C skip of the spec inspection. The workflow has no arg for it; the skill adds none.
5. Editing `PIPELINE.md`, `CONFORMANCE.md` or `README.md` (the design's open question 6).
6. Choosing wording for the spec's prose beyond the shape `spec_check.py` reads.
7. Any run of a real model as part of a claim check: a check reads `SKILL.md` text or a RUN against stubs; the
   design's own first real spec run is the dogfood proof, outside this doc.

## 5 · Open questions (gaps, each with a default)

Each default states what the tests assert until the owner decides. A different pick changes the listed claims first,
through the claims step. No test bends to fit a build.

### 5.1 The design's own ten questions, adopted by number

| # | Question (short) | Default adopted | Claims that lean on it |
|---|---|---|---|
| 1 | Must a handoff manifest exist? | Yes (option a); step 0 stops without it | C-SPECIFY-07, C-SPECIFY-08 |
| 2 | Should `design` default to the manifest's docs? | No; `design` is required and each path is checked against `docs` | C-SPECIFY-04, C-SPECIFY-07 |
| 3 | Which model authors, which inspects? | Author `sonnet`, inspector `opus` | C-SPECIFY-13, C-SPECIFY-14 |
| 4 | Where do non-blocking findings go? | Fixed or logged as open questions with a default before the hand-off (option b) | C-SPECIFY-22 |
| 5 | Tier C skip of the spec inspection? | No; always inspect | C-SPECIFY-16, section 4 |
| 6 | Which doc edits after the build? | None made here; the conformance run re-reads the rows | none (section 4) |
| 7 | How many fix rounds? | Two per run, shared across kinds | C-SPECIFY-23 |
| 8 | Does the skill pass `build_page` and `max_age_hours`? | Only when the caller gives them | C-SPECIFY-04, C-SPECIFY-16 |
| 9 | Should the workflow refuse `verdict: pass` over a non-empty `## Blocking` at the source? | No; the skill catches it until that slice lands | C-SPECIFY-20, C-SPECIFY-30 |
| 10 | The `opus` inspector default against the owner's model rule | Keep both defaults until the owner picks | C-SPECIFY-14 |

### 5.2 New gaps (found while writing the claims)

**G1 · Line cites in the design no longer match the code at BASE.**

- Gap: the design cites `pipeline.workflow.js:605-660`, `:226-241`, `:37`, `:21`, `:44`, `:246-247` and
  `design_check.py:2043-2050`. At BASE the workflow has gained the `qa` and `trail` args and the cited lines have
  moved (the behavior the design describes still holds: the INSPECT prompt, the formula probe, the required-arg list,
  the `docs` object of the manifest).
- Default: claims assert behavior (a required list, a probe answer, the `docs` keys), never a line number. A test
  that reads the workflow text looks for the behavior by name, not by position.
- Touches: C-SPECIFY-16 (row 16d), C-SPECIFY-17, C-SPECIFY-07.

**G2 · The `no findings` marker against the INSPECT prompt's wording.**

- Gap: the design counts a line under `## Blocking` as an item unless it equals the exact line `no findings`. The
  INSPECT prompt at BASE says "or 'no findings' plus the checklist items you confirmed", so an inspector may write a
  longer line that starts with those words. Under the design that line counts as an item.
- Default: exact-line match only, as the design says (fail-closed); a longer line counts as an item and starts a fix
  round.
- Touches: C-SPECIFY-20 (rows 2 to 4).

**G3 · Stop vocabulary for step 1, the report and the missing arg.**

- Gap: the design names `stopped_at: design` (step 0), `same_model`, `round_cap` and `stopped_at` = the stage, but
  gives no words for a missing arg, an author that wrote no file, or the three report faults (missing, unreadable, no
  `## Blocking` heading).
- Default: reason words `missing_arg:<name>`, `no_spec_file`, `report_missing`, `report_unreadable` and
  `report_no_blocking_heading`; `stopped_at` = `spec-inspection` for the three report words and `spec` for
  `no_spec_file`. The tests match the word as a substring of the reason.
- Touches: C-SPECIFY-05, C-SPECIFY-09, C-SPECIFY-19.

**G4 · How the skill decides the spec holds no `Formula:` line.**

- Gap: the design says `dashboard` is false only when the spec holds no `Formula:` line. It does not say how the
  skill reads that.
- Default: the skill reads the spec file for a line that starts with `Formula:` (exact case, line start). With such a
  line it passes no `dashboard` key (the workflow default true). Without one it passes `dashboard: false`, and the
  workflow's own probe must agree.
- Touches: C-SPECIFY-16, C-SPECIFY-17.

**G5 · "Names both the id and the finding's own text" for a handled finding.**

- Gap: the match rule for an already-logged finding leaves "the finding's own text (its quoted words or the words of
  its fix)" open.
- Default: the question holds the finding's id as a whole token and holds, case-folded, a run of at least four
  consecutive words copied from the finding (its quoted words or its fix). The fixtures use verbatim runs.
- Touches: C-SPECIFY-22.

**G6 · A fix agent that leaves the spec unchanged.**

- Gap: the design caps rounds but says nothing about a fix agent that changes no byte.
- Default: the round still counts; the next workflow call reads the same bytes, the driver resumes (C-SPECIFY-25) and
  the same report would repeat, so the cap ends the run with `round_cap`. No claim asserts a separate rule.
- Touches: C-SPECIFY-23.

**G7 · What the recorded run is.**

- Gap: the skill is prose; the design says tests read `SKILL.md` and "a recorded run against stub scripts" but does
  not say who runs the skill.
- Default: an agent executes `SKILL.md` against the 0.2 stubs and the harness records its call log; the claims read
  that log, the file census and the ledger bytes. A text row never stands alone for a claim that names a call or a
  file (section 3).
- Touches: every claim from C-SPECIFY-05 on.

**G8 · The stub workflow's shape.**

- Gap: the design lists `stopped_at`, `phases` and "the other keys of the return" without naming them.
- Default: the stub returns only the keys `stopped_at` and `phases` (entries with `phase`, `row_id`, `status`,
  `skipped`, `error`); the skill reads nothing else from the return.
- Touches: C-SPECIFY-17, C-SPECIFY-27.

**G9 · An author that writes no spec file.**

- Gap: the design requires the file to exist afterward but does not say what the skill does when it does not.
- Default: stop at `spec` with reason `no_spec_file`; no workflow call.
- Touches: C-SPECIFY-09.

**G10 · `max_age_hours` zero.**

- Gap: the workflow takes 0 as a value; the skill's pass-through must not treat 0 as absent.
- Default: a caller value of 0 is passed as 0 (key present), and the `--max-age 0` form appears in the
  `dashboard_match.py` re-run.
- Touches: C-SPECIFY-16, C-SPECIFY-21.

**G11 · The recorded workflow throws before any agent.**

- Gap: the workflow throws on a bad arg or a related model pair before any agent (its own early check).
- Default: the skill reports a throw as a stop at the stage `spec` with the throw text quoted; it never reads a throw
  as a skip.
- Touches: C-SPECIFY-17.

**G13 · Stand-ins the design never decided (review, 2026-12-04).**

- Gap: a prose skill has no runner, so the tests invented `SPECIFY_RUNNER` (`--skill --case --repo --out log.json`,
  log `{calls, answer}`); an unreadable file is modeled as a directory (mode 000 reads for root in a cloud container);
  "one scratch repo" for C-SPECIFY-24 means a second RUN over the files the first left; a test-owned deny list stands
  in when `~/.config/truth-loop/agnostic-deny.txt` is absent.
- Default: all four stand. The PROPOSED runner is record and replay (built on the tests side, `specify_replay.py` and
  `specify_record.py`; with `SPECIFY_RUNNER` unset the kit replays). A live recorder (`claude -p`, run by hand) writes
  one small JSON file per run into `skills/pipeline/recordings/specify/`; the replay runner (no model, no network) reads it.
  The call log comes from the tool-call transcript the CLI writes, parsed by a script, never from the model. A file
  carries the skill text hash, the case hash (canonical, no temp paths) and the hash of the repo before the run; a
  recording for other skill text, or none, reads RED with a re-record message (never a skip, never an old recording).
  The repo effects replay too, and a write outside the scratch repo reads RED. A self-digest catches a hand edit; it
  holds no secret, so a forger can recompute it, and review of the recordings diff stays the guard (C-SPECIFY-01 lets a
  build add a direct child `.json` of that one folder and nothing else). The judges that read the repo (file census,
  ledger bytes, spec hash) and the real scripts (C-SPECIFY-21, 25, 26, 27b) still bind, which a recording cannot fake.
  The runner stays the owner's decision before the build step; no claim passes on the log alone.
- Touches: all RUN claims, C-SPECIFY-11, C-SPECIFY-19, C-SPECIFY-24, C-SPECIFY-27.

**G12 · Test file names and lanes.**

- Gap: the design names no test paths.
- Default: four test files under `skills/pipeline/scripts/` (section 7; settled by the tests author). The test author may change them; the map
  command above then changes with them.
- Touches: section 7 only.

### 5.3 Choices that stand as defaults (listed, not asked)

- The pinned set holds seven scripts (the design's "unchanged" list, plus `claims_check.py` as the map checker) and the
  design and doctrine docs; `dashboard.py`, `truth_gate.py` and `write_handoff.py` stay unpinned here because the
  design never names them.
- `SKILL.md` holds no code, so a lane test that parses it uses text rows; each rule that names a call also has a
  RUN row.
- A RUN uses invented names only (project `acme`, slug `widget`).
- The inspection row's cell for a `build_page` RUN adds a `dashboard-lint` row after `spec-inspection`; the page
  refresh and `.truth/dashboard-lint/page-stripped.html` appear only then.

---

## 6 · Tests, fixtures and the claims map

- **Test files.** Four (section 7), under `skills/pipeline/scripts/`. Each test names the id it proves in an `@claim`
  tag. A claim that no test names reads as an orphan claim; a cited id this doc does not define reads as an unknown
  id. Before the tests land, the map command run without `--map-out` exits 1 and reads 30 claims, 30 orphan claims
  and 30 missing known-bad files.
- **Fixture files.** One per claim, `fixtures/known-bad-specify/<claim id>.<lane>.json`: one JSON object that holds at
  least `claim` (the id), `lane`, `doc` (this doc's path from the plugin root), `why`, `cases` (keyed by the row ids
  the claim names, each with its setup, the expected answer and the answers that must read red) and `mutants` (the
  names of the patched `SKILL.md` copies or stubs the claim's known-bad list names). Invented names only. A file that
  loads no case reads red (T-COUNT).
- **Mutation proof, per lane.** Each lane test keeps a table of patches applied to test-only copies of `SKILL.md`
  (one rule removed or reversed per patch) and proves each patch turns its named row red. Two universal mutants run in
  every lane: null-target (a `SKILL.md` that says nothing, or a stand-in agent that does nothing and answers `done`;
  every check must read red) and null-oracle (each fixture run once more with its fault removed; the same check must
  read green).
- **Red today, for the right reason.** Each claim fails at BASE through its own assert (no `SKILL.md`), never through
  a skip or an import error.
- **No model call in a check.** A check reads text or runs the RUN against stubs; the real-script rows (C-SPECIFY-07,
  C-SPECIFY-11, C-SPECIFY-21, C-SPECIFY-25, C-SPECIFY-26) run the pinned scripts by `python3 -I` with a fresh working
  folder and make no network call.
- **The test author runs the map command and writes the map.** This doc ships no map, no test and no fixture.

---

## 7 · Lanes

| Lane | Test file (under `skills/pipeline/scripts/`) | Claims |
|---|---|---|
| skill text | `test_specify_skill_text.py` | C-SPECIFY-01, C-SPECIFY-02, C-SPECIFY-04, C-SPECIFY-11, C-SPECIFY-12 |
| run: steps 0 to 2 | `test_specify_run_steps.py` | C-SPECIFY-03, C-SPECIFY-05 to C-SPECIFY-10, C-SPECIFY-13 to C-SPECIFY-17 |
| run: loop and rows | `test_specify_run_loop.py` | C-SPECIFY-18 to C-SPECIFY-27 |
| run: hand-off and answer | `test_specify_run_answer.py` | C-SPECIFY-28 to C-SPECIFY-30 |

Thirty claims in four lanes; each claim sits in exactly one lane. A row that needs another lane's fixture builds it
again in its own file.
