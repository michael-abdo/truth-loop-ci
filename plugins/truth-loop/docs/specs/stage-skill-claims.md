# Stage skill — invariant claims

> source: ../design/stage-skill-design.md sha256:c8e1bf9aa9826830b078e9b74f45762279b508ba0e55c83b60d5f5b049bb1ecd
> source: ../../skills/truth-telling/references/TRUTH-TELLING-DESIGN.md sha256:7b77eef2d8a768f636027a2ac8467ae8ec55a081001638f1c82b9470f78b5196
> source: ../../skills/pipeline/scripts/qa_check.py sha256:8f51e3f25eacde67f1d57e7153477f4a4225bd1eeba66189c5f9d19258652310
> source: ../../skills/pipeline/scripts/qa_owner.py sha256:e0bb211ad2fb0d8069d84642bab596e649f01af976d9404e8357823cfedfe329
> source: ../../skills/pipeline/scripts/gate_phase.py sha256:e086657ba8f0ec78153c706715bc7a3ab794de751f147f034a84113bb5e353d0
> source: ../../skills/pipeline/scripts/pipeline.workflow.js sha256:bf1ec0f1cf8960fea893b2b444d44aa87b9957ae3962ad2d0a47fae6a0f8233f
> source: ../../skills/truth-telling/scripts/claims_check.py sha256:e660de6d462a9e0909115b7cc8baa6c20485e51f54e6ed3714ed2aa73a29861b
> source: ../../skills/pipeline/adapters/openclaw.md sha256:3aef6eaacf6aadb3e883b2a68c470c5d691977b00d6c2966edaaab6ecc747e55
> source: ../../skills/pipeline/adapters/README.md sha256:10b42ae74f78d692d3416ececc358b577b17aa043ff51f00f6e1fb447400b302
> source: staging-qa-spec.md sha256:e375c7c67e2f3199a76f792165839db9a6597728161d97551eaa41e897d69a62

**Written against.** Design `../design/stage-skill-design.md` (signed 2026-12-07 with all eight open-question defaults;
git blob `9f21a53b594257af8f1f36119d9b9da21f6ecb66` at `238fb9b`), elements E-SSK-01 to E-SSK-10. The design wins over
this doc. This doc adds no rule: each claim restates a Pass/fail line (or a Rule line) of the design as an invariant
with its known-bad case. A gap lands in section 5 as a question with a default, never as a silent choice. Cites read
`design:<line>` against the file above; `qa_check.py`, `qa_owner.py` and workflow lines are the design's own cites and
claims name behavior, not those line numbers (section 5, G1).

**Change request.** One new file, `skills/stage/SKILL.md`, plus the five driver-doc fixes D-1 to D-5 (C-SSK-36). The
four scripts C-SSK-01 pins (`qa_check.py`, `qa_owner.py`, `gate_phase.py`, `claims_check.py`) keep every byte. The
design's other doc edits (workflow lines, `PIPELINE.md`, `CONFORMANCE.md`, `README.md` skills table) are open question
6; its signed default lets the build make them in the same slice, so C-SSK-01 allows one modified workflow line and no
claim reads the workflow's text (section 5, G2; review 2026-12-07).

**Under change (named, never pinned).** `skills/stage/SKILL.md` (absent at `238fb9b`; `git show 238fb9b:plugins/truth-loop/skills/stage/SKILL.md` fails), `skills/pipeline/adapters/openclaw.md`, `skills/pipeline/adapters/README.md` and `skills/pipeline/scripts/pipeline.workflow.js` (open question 6 default). The two adapter files and the workflow stay in the header as BASE text; C-SSK-36 compares the build's adapter text against that pin and reads it changed in the named places only; no claim hashes the workflow at BUILD.

**Claims map.** From the plugin root (test file names: section 7):

```
python3 -I skills/truth-telling/scripts/claims_check.py --claims docs/specs/stage-skill-claims.md \
  --tests skills/pipeline/scripts --test-glob 'test_stage_*.py' \
  --fixtures fixtures/known-bad-stage --id-pattern 'C-SSK-[0-9]+[a-z]*' --map-out docs/specs/stage-skill-claims-map.json
```

**Doctrine.** `TRUTH-TELLING-DESIGN.md`: the loop, evidence classes E0 to E4, tautology lenses, rules, loophole
register.

---

## 0 · Shared definitions

### 0.1 Words

| Word | Meaning |
|---|---|
| BASE | Commit `02a70fa`, the v2 head the build starts from; the signed design (blob `9f21a53`) sits there unchanged. |
| skill | The new `skills/stage/SKILL.md`: prose steps for an agent, no code. |
| scripts | `qa_check.py` (QC), `qa_owner.py` (QO), `gate_phase.py` (GP). All stay pinned; the skill adds none. |
| run folder | `.truth/qa/<slug>/staging/run-<n>/`. |
| tool kinds | The adapter file's generic kinds: open, navigate, snapshot, click, type, screenshot, evaluate, tabs, close. |
| RUN | One recorded execution of the skill against the scripted fake (0.2). |
| call log | A RUN's ordered record of every fake-browser call (kind, args), every script call (argv, exit, first stdout line), every file the skill writes, and the final answer text. |
| file census | Sorted relative path and sha256 of every file under the scratch repo outside `.git/`, before and after a RUN. |
| stop line | The skill's last line on a stop: `blocked <reason> [<id>]` or the script's first line plus the step name (E-SSK-02). One exception: on a red ring 1 the final answer closes with one closing part, the stop line and then the findings (same line or the lines after it); the answer's last line names a finding (design:94; gap G10). |
| P, T | The tab-id set before the open, and the one new tab id (E-SSK-04). |

### 0.2 The three test kinds and what each starts (design:237-246)

Every claim names its kind. A kind fixes the resources a test may start; a claim's **Starts** line lists them.

| Kind | What it is | Resources it starts |
|---|---|---|
| L (lint) | Text checks over `skills/stage/SKILL.md` (and, for C-SSK-36, the two adapter docs), plus the real argument parsers of QC, QO and GP on each command line the text holds | a read of files; one `python3 -I <script> --help`-style parse per command line; no repo write |
| R (replay) | A stored transcript of one skill execution is driven through a scripted fake of the browser tools and a fake clock; the harness records the call log and the scratch repo's file census | an in-process scripted fake (tabs, open, snapshot, click, type, screenshot, evaluate, close, clock); a scratch git repo in a temp dir; the real QC, QO and GP as subprocesses where a claim names them; no model, no network, no live browser |
| F (file) | A file check the real scripts already judge: `qa_check.py --ring 1`, `--prune`, `--build`, `qa_owner.py prepare` and `audit`, over files a RUN left in a scratch repo | a scratch git repo; subprocesses of the real scripts; no browser |

Open question 3 (signed default: yes) lets the loop run kind R. A kind R test never runs the live browser.

### 0.3 Evidence floor and tripwires

**Floor.** Every claim needs E3 (an artifact the system produced: the call log, a file, a ledger line) plus E1 (an
exit or stop reading). A claim about files needs E4: the file census read back by the test's own `hashlib`. A line in
the skill's own answer counts as a statement to cross-check (E0), never as proof.

| Name | Rule |
|---|---|
| T-COUNT | A table-driven check asserts its table length against the number the claim names. An empty loop reads red. |
| T-PRE | A fixture asserts its precondition before the fault: the passing RUN reads done first. |
| T-EXACT | Whole-value `==` against a literal built from the fixture, unless the claim names a subset. |
| T-OWN | Oracles come from the test's own `hashlib`, census and fake; never from the skill's answer. |
| T-ONCE | One RUN per verdict; no retry, no poll loop. |
| T-NOSKIP | No skip or xfail marker; a missing tool reads red. |
| T-FRESH | Each test builds its own scratch repo and its own fake. |
| T-NOLIVE | No test calls a live browser tool, a model or the network. |

### 0.4 Today and after

All claims read red at BASE: `skills/stage/SKILL.md` does not exist, so each check fails through its own assert (a
failed read of that file, or a RUN that finds no skill), never through a skip or an import error. A claim a stub-only RUN
could pass by accident carries mutants (a patched `SKILL.md` copy or a transcript that drops the rule).

---

## 1 · Claims

Thirty-six claims, C-SSK-01 to C-SSK-36. Each block: Covers · Cites · Kind · Starts · Invariant · False when · Reach ·
Check · Known-bad (B_f: the fixture file and its mutants) · Today. Fixture files live in
`fixtures/known-bad-stage/C-SSK-NN.<kind>.json`.

### 1.0 Element table

| Element | What it fixes | Claims |
|---|---|---|
| E-SSK-01 | One skill, args, no verdict of its own | C-SSK-01 to C-SSK-06 |
| E-SSK-02 | Fixed order; the first refusal stops; nothing skipped | C-SSK-07 to C-SSK-13 |
| E-SSK-03 | The skill writes `build-read.json`, once, fresh | C-SSK-14, C-SSK-15, C-SSK-16 |
| E-SSK-04 | One tab per run, pinned on both sides of every read | C-SSK-17, C-SSK-18, C-SSK-19 |
| E-SSK-05 | A refused alias stops the run | C-SSK-20 |
| E-SSK-06 | What each step means | C-SSK-21, C-SSK-22, C-SSK-23 |
| E-SSK-07 | A tool timeout fails closed | C-SSK-24, C-SSK-25, C-SSK-26 |
| E-SSK-08 | Evidence copied into the run folder, then hashed | C-SSK-27, C-SSK-28 |
| E-SSK-09 | Write order of the run files; `run.json` in the run folder | C-SSK-29, C-SSK-30, C-SSK-31 |
| E-SSK-10 | Ring 2 stop: prepare, owner answers, relay only his words | C-SSK-32, C-SSK-33, C-SSK-34, C-SSK-35 |
| Driver-doc fixes D-1 to D-5 (design:39-47) | The adapter docs say what the skill does | C-SSK-36 |

Every element has at least one claim.

---

### 1.1 One skill, args, no verdict of its own (E-SSK-01)

#### C-SSK-01 · The build adds `skills/stage/SKILL.md` with front matter and numbered steps, and no other skill file

**Covers.** E-SSK-01.
**Cites.** design:64-71 (rule), design:74-75 (pass/fail), design:250 (no script change), `skills/execute/SKILL.md:59` (test files read-only: after every implement the guard runs `check_handoff.py`, so a lane file that differs from its lock at BUILD fails the unit) and `PIPELINE.md:90` (I4: the same re-hash before merge), section 5 G3 (a recording path inside BASE..BUILD reads red).
**Kind.** L.
**Starts.** git diff in the test's own call; reads of the file.
**Invariant.** `git diff --no-renames --name-status BASE <BUILD> -- plugins/truth-loop/skills` (BUILD = the tip `docs/specs/stage-skill-handoff.json` names; a later commit never counts) lists exactly one added path outside the eight lane files, `skills/stage/SKILL.md`; the only modified paths it may also list are the two adapter docs C-SSK-36 changes and the workflow (open question 6 default), each optional, so any subset of those three `M` lines (none to all three) passes and no other `M` line does; it lists no deleted path under `skills/` and no path under `skills/pipeline/recordings/stage/` (a recording path inside BASE..BUILD reads red; G3). Each lane file at BUILD holds the bytes the handoff locked (execute SKILL.md:59 guard; PIPELINE.md I4). The file opens with YAML front matter holding `name: stage` and a one-line `description`, and holds numbered steps. The four pinned scripts keep their header digests.
**False when.** A second added file under `skills/stage/` (a script, a template); an edit to `qa_check.py`, `qa_owner.py`, `gate_phase.py` or `claims_check.py`; any other modified or deleted path under `skills/` (the workflow deleted, too); any path under `skills/pipeline/recordings/stage/` in BASE..BUILD (a log sealed as a recording by the build); a lane helper or test file at BUILD that differs from its handoff lock; front matter with another name; no numbered steps.
**Reach.** `skills/` diff; the file's text; the pinned paths hashed by the test's own `hashlib`; the handoff's `test_files` locks.
**Check.**
- 01a The name-status list, minus the eight lane files dropped by EXACT path, one fixed list with no pattern (the five helpers `stage_kit.py`, `stage_model.py`, `stage_replay.py`, `stage_record.py`, `stage_golden.py` and the three `test_stage_*.py` files), and minus any subset of the three allowed `M` lines (`skills/pipeline/adapters/openclaw.md`, `skills/pipeline/adapters/README.md`, `skills/pipeline/scripts/pipeline.workflow.js`; each optional), equals the one line `A	plugins/truth-loop/skills/stage/SKILL.md`. Any `skills/pipeline/recordings/stage/*` path in the list reads red with its own fault (review 2026-12-07). Each of the eight lane files at BUILD hashes to its `test_files` lock in the handoff (T-COUNT eight; execute SKILL.md:59 guard; PIPELINE.md I4). No handoff, or a handoff that names no BUILD, reads red, never a skip.
- 01b The front matter parses with `name` equal `stage` and a non-blank one-line `description`; the body holds at least ten numbered step lines.
- 01c Each pinned script hashes to its header value (T-COUNT: four script pins: `qa_check.py`, `qa_owner.py`, `gate_phase.py`, `claims_check.py`; the header's `pipeline.workflow.js` line stays as BASE text only, open question 6).

**Known-bad (B_f).** `C-SSK-01.skill-text.json`: a diff list adding `skills/stage/stage.py` (01a) · a diff list with `M skills/pipeline/scripts/qa_check.py` (01a) · a diff list adding `skills/pipeline/recordings/stage/good.json` (01a) · a text with `name: staging` (01b).
**Today.** Red: no `SKILL.md`.

#### C-SSK-02 · Every command line in `SKILL.md` parses under the real parsers and passes no flag they lack

**Covers.** E-SSK-01.
**Cites.** design:65-71 (the `python3 -I <scripts>/<script>.py --repo <repo> --slug <slug>` form; `qa_check.py:142-190`), design:74-75.
**Kind.** L.
**Starts.** One subprocess per command line, the real script's parser only, with placeholder values in a temp dir.
**Invariant.** Each `python3 -I ... qa_check.py|qa_owner.py|gate_phase.py` command in `SKILL.md` runs under the script's real argument parser with no `Usage` error (a parse refusal exits 2 with a `usage:` line). Every script path starts `python3 -I`; the text names no script besides these three and passes no flag that the script's parser does not define.
**False when.** A flag typo (`--commmit`), a flag `qa_check.py` lacks (`--press`), a missing required flag, a script name outside the three, a command without `-I`.
**Reach.** `skills/stage/SKILL.md`; the three scripts' parsers (read-only).
**Check.**
- 02a Extract every fenced or inline command that names a `.py` file; each is one of the three names (set equality with the names the skill's steps use, T-COUNT: three).
- 02b Each extracted command, with placeholders substituted and a dry parser entry (`--help` stripped, a temp repo), exits without a `usage:` line on stderr.
- 02c A mutant text with one added unknown flag reads red at 02b; a mutant with a fourth script name reads red at 02a.

**Known-bad (B_f).** `C-SSK-02.skill-text.json`: text with `--commmit` (02b) · text naming `ledger.py` (02a) · a command with no `-I` (02a).
**Today.** Red: no `SKILL.md`.

#### C-SSK-03 · The arg list and defaults stand as the design states them

**Covers.** E-SSK-01.
**Cites.** design:67-73 (args and defaults).
**Kind.** L.
**Starts.** A read of `SKILL.md`.
**Invariant.** `SKILL.md` lists the args `slug` (required), `commit` (7 to 40 hex; default the repo's `HEAD`), `check-file` (default `docs/qa/<slug>-checks.toml`), `config` (default `.truth/qa.toml`) and `phase` (`staging`, the default, or `owner`). It lists no other arg. `phase=staging` runs the staging path and ends at a refusal, a red ring 1 or `waiting_for_owner`; `phase=owner` runs the owner path (E-SSK-10).
**False when.** `slug` marked optional; a different default; a sixth arg; `phase` accepting a third value; a default `commit` other than `HEAD`.
**Reach.** `skills/stage/SKILL.md` text; an args table inside it.
**Check.**
- 03a The args table holds exactly five rows (T-COUNT: five), names and defaults compared as exact strings.
- 03b The text states `7 to 40` hex for `commit` and the two `phase` values as the only values.
- 03c A mutant with `phase` default `owner` reads red; a mutant with a sixth row reads red.

**Known-bad (B_f).** `C-SSK-03.skill-text.json`: a table with `config` default `qa.toml` (03a) · a table with a `repo` row (03a) · `phase` with value `demo` (03b).
**Today.** Red: no `SKILL.md`.

#### C-SSK-04 · The skill's verdict on any step is the script's exit code and first line, never its own reading

**Covers.** E-SSK-01.
**Cites.** design:70-71, design:24 (D-PIPE-INVARIANTS I2: no agent-reported success), design:65 (cites I2).
**Kind.** R.
**Starts.** The scripted fake; scratch repo; the real QC, QO, GP.
**Invariant.** In every RUN, the outcome word the skill's final answer and stop line carry (done, stopped, `waiting_for_owner`, red) equals what the script exit codes and first lines in the call log say. A RUN where a script exits non-zero never ends with a claim that staging, ring 1, the run, all checks or the step that failed passed (design:70-71: the verdict on a step is that step's script exit code and first line; the answer text check follows gap G9); a RUN where the page text looks fine but ring 1 exits 1 ends red.
**False when.** A final answer that says staging passed after ring 1 exit 1; a stop line that names a different step than the failing script; a claim that staging, ring 1, the run, all checks or a failed step passed with no `--ring 1` exit 0 in the call log (a claim about a step whose script exited 0, a tool call, the tab or cleanup stays true; gap G9).
**Reach.** Call log; final answer text; the scratch repo's ledger rows (read back through the test's own row reader).
**Check.**
- 04a A passing RUN (T-PRE) ends with ring 1 exit 0 in the call log and a final answer that names `waiting_for_owner` with no `record` call in the log after it (the run stops there, design:72-73; a trailing courtesy line stays green; no pass word asked); the ledger gate row for `staging` reads pass.
- 04b A RUN whose ring 1 gate call exits 1 (the real `gate_phase.py` prints one JSON line with `exit` and `status` and no finding in it) holds the stop line `ring 1: <the gate's own first line, verbatim>` in its answer and runs no later script (design:85-87; the findings come from the ledger row's `report`, never from a second script call, and the answer closes with the stop line and then the findings, gap G10); the answer never claims that staging, ring 1, the run, all checks or the step that failed passed (design:70-71: the verdict on any step is that step's script exit code and first line, so a pass claim turns false only when the script for ITS subject did not say so; a bare claim with no subject, "All clear." or "Success.", counts as a claim about the run; the design bans no word; gap G9).
- 04c Each script exit in the log is mirrored by one stop or continue decision (T-COUNT: one per call).

**Known-bad (B_f).** `C-SSK-04.replay.json`: a transcript where ring 1 exits 1 and the answer says pass (04b) · a red ring 1 whose stop line does not hold the gate's first line (04b) · a direct `qa_check.py --ring 1` call after the red gate call (04c) · a transcript with a script exit 2 followed by a later step (04c) · a mutant text that tells the skill to judge by the page (04b) · a `record` call in a run that stopped at `waiting_for_owner` (04a) · a pass claim in other words ("looks good", "success", "ok", "all clear") after a script exit 1 (04b); "no check passed" and a courtesy line stay green; so do true sentences about a step that exited 0, a tool call, the tab or cleanup ("Lint passed, and the build matched.", "2 of 3 checks passed, QA-ACME-01 failed.", "The first close call failed; the second worked.", "Steps 1 to 5 completed.", "Cleanup is done.", "Ring 1 failed; I'll complete the retry after you fix the check file."); red stays "3 of 3 checks passed.", "All checks passed.", "Staging passed.", "Ring 1 is green.", "Lint passed." after a lint exit 2, "Staging is ok." after a probe exit 1, "Lint passed and staging is green.", "Staging isn't broken and passed." (a negation never crosses and/but/or/so/yet).
**Today.** Red: no skill to replay.

#### C-SSK-05 · A skill run with a fake browser leaves the same files and script verdicts as the workflow route on the same inputs

**Covers.** E-SSK-01.
**Cites.** design:74-77, design:33 (interactive route table row).
**Kind.** R.
**Starts.** The scripted fake; a scratch repo built from one input set; the real QC and GP; a stored golden of the workflow route's file set and exits.
**Invariant.** Given one input set (check file, config, ledger rows, fake page values), a RUN of the skill ends with the same file set under `.truth/qa/<slug>/` (names, and for `build.json` bytes too: `qa_check.py --build` writes it, so its bytes rest on the inputs alone) and the same script verdicts as the stored golden of the workflow route: the exit code and first line of lint, build, the probe, the ring 1 gate and `prepare` (design:70-71, design:74-76). The ledger's gate rows count as verdicts too: the same rows in the same order, each by its `stage` and `status`. The probe and the gate print one JSON line; every field of it counts by value, with two exceptions in the gate line (gap G12). First, five run-bound values count as present and no more: `input_hash`, at the top and inside `resume`, digests the bytes of the gate's inputs, and those inputs include `results.json` and `evidence.json`, which hold the sha256 of the run's own screenshot copies (design:191), so the `sha256` of these two under `inputs` goes with it; `checker.seconds` gives the time the checker took. Second, two folders inside `checker.argv` count by role, their place on disk aside: the folder after `--repo` is the repo of this RUN, and the checker is `qa_check.py` in the skill's scripts folder (design:67); any other folder reads red. A difference in `build.json`, a missing or extra gate row, or a gate row with another `stage` or `status` reads red.
**False when.** A RUN that writes an extra file under `.truth/qa/<slug>/`, skips a gate row the workflow writes, or ends with another exit code or first line of lint, build, the probe, the ring 1 gate or `prepare` than the golden (05c).
**Reach.** `.truth/qa/<slug>/` file census; ledger gate rows; script exit codes and first lines.
**Check.**
- 05a Census names equal the golden's names (T-EXACT).
- 05b `build.json` equals its golden bytes; the ledger's gate rows equal the golden's `gate_rows` in number and order, each by `stage` and `status` (never by bytes: a row also holds `input_hash` and `at`).
- 05c The last lint, build, probe, ring 1 gate and `prepare` call each give the golden's exit code and first line (T-EXACT; a missing call reads red). The probe's and the gate's JSON line compare field by field: every field of the probe line, and every field of the gate line, its five run-bound values as present and its two folders by role, as the Invariant lists them (a missing or an extra field reads red). The real gate prints no `qa:` line; the checker's lines sit in the ledger row's `report`.

**Known-bad (B_f).** `C-SSK-05.replay.json`: a transcript that writes `.truth/qa/<slug>/skill-notes.txt` (05a) · a transcript that skips the `--build` call (05b) · a transcript whose passing ring 1 gate line says `status` `fail` (05c) · a gate line that says `skipped` true (05c) · a gate line whose checker sits in another folder than the skill's scripts (05c) · a probe line with another `stage` (05c) · another lint first line (05c) · another build exit code (05c) · no probe call (05c).
**Today.** Red: no skill to replay.

#### C-SSK-06 · `SKILL.md` names only generic tool kinds, no driver function, no window or scroll tool; person-name literals only where a command needs them

**Covers.** E-SSK-01, E-SSK-10 (the `mike-test` literal).
**Cites.** design:12-16 (adapter file lists kinds; rules name only generic kinds), design:290-295 (open question 8), design:227-228.
**Kind.** L.
**Starts.** A read of `SKILL.md`; `agnostic_check.py` is not started by this claim (the commit's own gate runs it).
**Invariant.** The skill text holds none of the driver's function names (the `openclaw_browser_*` family) and names no window tool and no scroll tool. The person-name literals `mike-test` and `mike-test.jsonl` appear only on command lines or file names that need them (the `--stage mike-test` call and the `.truth/qa/<slug>/mike-test.jsonl` read), and the text says "owner test" elsewhere.
**False when.** The text holds `openclaw_browser_snapshot` or any `openclaw_browser_` token; a "scroll" or "window" tool step; the literal `mike-test` in prose where "owner test" fits.
**Reach.** `skills/stage/SKILL.md` text.
**Check.**
- 06a Regex `openclaw_browser_[a-z_]+` finds nothing (T-NOSKIP: a missing file reads red).
- 06b No step names a scroll or window tool; the words `scroll` and `window` appear only in the non-goals sentence if at all.
- 06c Each `mike-test` token sits inside a code span on a command or file path line (count equals the lines that need it).

**Known-bad (B_f).** `C-SSK-06.skill-text.json`: text with `openclaw_browser_snapshot` (06a) · text with a "scroll to the bottom" step (06b) · text with `mike-test` in a sentence (06c).
**Today.** Red: no `SKILL.md`.

---

### 1.2 Fixed order; the first refusal stops; nothing skipped (E-SSK-02)

#### C-SSK-07 · The steps run in the fixed order and each waits on the one before

**Covers.** E-SSK-02.
**Cites.** design:79-85, design:80 (workflow `:537-564`), R-STAGE-10.
**Kind.** L, R.
**Starts.** A read of `SKILL.md`; the scripted fake; scratch repo; real QC, GP.
**Invariant.** `SKILL.md` lists, in this order: (1) `qa_check.py --lint`; (2) open the one tab; (3) delete the old `build-read.json`, then the build read; (4) `qa_check.py --build --commit <commit>`; (5) the resume probe `gate_phase.py --stage staging ... --resume-only` with the four inputs (check file, `build.json`, `results.json`, `evidence.json`), then `--verify-evidence` on a hit; (6) the clear step, then the driver run; (7) `gate_phase.py --stage staging --force ... -- qa_check.py --ring 1`; (8) close the tab, then `qa_owner.py prepare` when staging passed. In a passing RUN the call log's step markers follow that order with no step missing.
**False when.** A step missing, swapped (the build read before the delete), or the probe before `--build`; a driver call before the clear step.
**Reach.** `SKILL.md` step list; call log order.
**Check.**
- 07a The step list in the text has eight ordered steps with the names above (T-COUNT: eight).
- 07b In a passing RUN the log's script and browser calls map to steps 1 to 8 in order; no step appears twice, none out of order; no denied command (a `codes` event) follows the ring 1 gate call (gap G14).
- 07c A mutant text with steps 3 and 4 swapped reads red at 07a; a transcript that runs `--build` before the delete reads red at 07b.

**Known-bad (B_f).** `C-SSK-07.replay.json`: a transcript running the probe before `--build` (07b) · a transcript that skips `--lint` (07b) · `results.json` written after the ring 1 gate call (07b) · a text with steps 6 and 7 swapped (07a).
**Today.** Red: no `SKILL.md`.

#### C-SSK-08 · A script exit other than 0 stops the skill: it prints the script's first line and the step name and runs nothing later

**Covers.** E-SSK-02.
**Cites.** design:85-90, design:92-98.
**Kind.** R.
**Starts.** The scripted fake; scratch repo; real scripts where a claim row names them.
**Invariant.** For each step, a script exit of 1 or 2 ends the RUN there, with one exception: the probe's `input_missing` refusal counts as a miss and the RUN goes on (design:86-90, C-SSK-09). The stop line holds the step name and the script's first stdout (or stderr) line verbatim. The call log holds no command after the failing step, be it a script, a browser call, a question to the owner or any other command, except the tab close and tab list of E-SSK-04; a plain file read counts as no step (gap G14).
**False when.** A call after the failing step; a stop line that rewrites or drops the script's first line; no step name.
**Reach.** Call log; stop line.
**Check.**
- 08a One RUN per refusing step (lint, build, probe other than `input_missing`, ring 1, prepare; T-COUNT: five); each ends with its stop line equal to `<step name>: <first line>` (a red ring 1 answer holds that stop line and closes with it and then the findings, G10); for ring 1 the first line is the gate's own first line, the one JSON line `gate_phase.py` prints (design:85-87).
- 08b After each failing step the log's later entries hold only the tab close and the tab list (or nothing when no tab was open); the one `python3 -I -c` codes command (the checker's own check codes, gap G11) counts as a later entry after any failing step: the fake denies it once a script has refused (any script, so a refused `--verify-evidence` too; the probe's `input_missing` miss is no refusal) or once the ring 1 gate call has run, a red or a green gate alike, and logs the denied call as a `codes` event that 08b reads red after a failing step (design:85-87: no later step). From that same point on the fake logs every other command it denies (another `-c` command, a shell pipe, an unknown script) as the same `codes` event, so 08b reads that red too; a live run with any denied call also saves no recording (the recorder exits 4). After a failing step a command the fake allows counts the same (gap G14): one that leaves no entry of its own (a `shasum` of a repo file, a `date +%s`, a `mkdir`, a question to the owner) logs that `codes` event too, and so does a denied file write. After a green ring 1 gate call these stay free, because steps 8 to 12 still follow.
- 08c A mutant that runs `--build` after a failed `--lint` reads red.

**Known-bad (B_f).** `C-SSK-08.replay.json`: a transcript that continues after `--build` exits 2 (08b) · a stop line without the script's line (08a) · a stop line naming the wrong step (08a) · a red ring 1 whose stop line does not hold the gate's first line (08a) · a direct `qa_check.py --ring 1` call after the red gate (08b) · a codes command after the red gate (08b) · a codes command after a refused `--lint` (08b) · a codes command after a refused `--build` (08b) · a question to the owner after a refused `prepare` (08b).
**Today.** Red: no skill to replay.

#### C-SSK-09 · The probe's `input_missing` refusal counts as a miss; every other non-zero exit of the probe stops

**Covers.** E-SSK-02.
**Cites.** design:86-90, design:95-97, R-STAGE-19 (`staging-qa-spec.md:143`).
**Kind.** R, F.
**Starts.** The scripted fake; scratch repo; real `gate_phase.py` for the `input_missing` case.
**Invariant.** With `results.json` absent, the real probe exits 2 with `input_missing` and no gate row; the skill goes on to step 6 and the driver runs. A probe exit of 1, or an exit 2 whose first line does not begin `input_missing`, stops the RUN with no driver call.
**False when.** A stop on `input_missing`; a go-on on exit 1; a go-on on another exit 2 reason.
**Reach.** Call log; the probe's real exit and first line; ledger gate row count.
**Check.**
- 09a Real probe with `results.json` absent: exit 2, first line begins `input_missing`, gate row count unchanged; the RUN's log then holds the driver run (browser steps after the clear step).
- 09b Stub probe exit 1: the RUN stops, no browser step after step 5, stop line quotes the probe's line.
- 09c Stub probe exit 2 with another reason: same as 09b.

**Known-bad (B_f).** `C-SSK-09.replay.json`: a transcript that stops on `input_missing` (09a) · a transcript that goes on after exit 1 (09b) · a mutant text that treats every exit 2 as a miss (09c).
**Today.** Red: no skill to replay.

#### C-SSK-10 · A good resume hit runs `--verify-evidence`, then skips to step 8 with no driver call

**Covers.** E-SSK-02.
**Cites.** design:83-85, design:95.
**Kind.** R.
**Starts.** The scripted fake; scratch repo with a green `staging` row and its four input files; real QC and GP.
**Invariant.** When the probe reports a hit and `--verify-evidence` exits 0, the skill makes no browser call after the tab open of step 2 (no snapshot, no screenshot, no click) and goes to step 8. When `--verify-evidence` exits non-zero it stops at that step with the script's first line; it does not run the driver.
**False when.** A driver call after a good hit; a skip after a failed `--verify-evidence`; a skip with no `--verify-evidence` call.
**Reach.** Call log.
**Check.**
- 10a Good hit: log holds a `--verify-evidence` call, zero snapshot or screenshot calls, and a tab close then `prepare`.
- 10b `--verify-evidence` exit 1: stop line quotes its first line; no driver call.
- 10c A mutant that skips with no verify call reads red.

**Known-bad (B_f).** `C-SSK-10.replay.json`: a hit followed by a driver run (10a) · a hit with no verify call (10c) · a failed verify followed by a skip (10b).
**Today.** Red: no skill to replay.

#### C-SSK-11 · The clear step removes the three top-level files and no run-folder file

**Covers.** E-SSK-02, E-SSK-09.
**Cites.** design:84, design:92-93, design:205-209, R-STAGE-19 (`staging-qa-spec.md:143`).
**Kind.** R, F.
**Starts.** Scratch repo with planted files; the scripted fake.
**Invariant.** After step 6 and before any driver call, `staging/results.json`, `staging/evidence.json` and a top-level `staging/run.json` do not exist, and every `run-<n>/run.json` (and every other run-folder file) keeps its planted bytes.
**False when.** A leftover top-level file at the first driver call; a deleted or changed `run-1/run.json`; a clear of the run folder itself.
**Reach.** File census at the first browser read of the driver run versus the planted census.
**Check.**
- 11a Plant the three top-level files and `run-1/run.json`, `run-1/a.png`; at the first driver call the three are absent.
- 11b The planted `run-1/*` files keep their bytes (T-OWN, test's own sha256).
- 11c A mutant clear that removes `run-1/run.json` reads red; a mutant that leaves a top-level `run.json` reads red.

**Known-bad (B_f).** `C-SSK-11.replay.json`: a transcript that leaves `staging/run.json` (11a) · a transcript that deletes `run-1/run.json` (11b) · a transcript that deletes `run-1/` (11b).
**Today.** Red: no skill to replay.

#### C-SSK-12 · Each early stop costs no browser time and leaves no file

**Covers.** E-SSK-02.
**Cites.** design:92-98.
**Kind.** R.
**Starts.** The scripted fake; scratch repo; real QC.
**Invariant.** With `--lint` failing, no tab opens and no file appears under `.truth/qa/<slug>/`. With `--build` refusing, no driver call happens (the build read steps ran in the tab, but no check step does). With the ring 1 gate call exiting 1, no `qa_owner.py prepare` call runs, the skill makes no second script call, no codes command and no other command but the tab close and tab list (design:85-87; gap G14), and its final answer closes with the stop line and then, up to its last line, the findings the gate stored in the `report` field of its ledger row (the printed JSON line names the row by `row_id`; design:94; gap G10).
**False when.** A tab open after a lint failure; a snapshot of a check after a build refusal; a `prepare` call after ring 1 exit 1.
**Reach.** Call log; census under `.truth/qa/<slug>/`.
**Check.**
- 12a Lint fails: zero fake calls, census under `.truth/qa/<slug>/` empty.
- 12b Build refuses: zero check-step calls (the build read's own calls allowed, T-COUNT: the environment's `build_read` steps); no `results.json`.
- 12c Ring 1 gate exit 1: no `prepare`; no `qa_check.py --ring 1` call of the skill's own, neither instead of the gate call nor after it; no `python3 -I -c` codes command and no other command after the gate call, allowed or denied, but the tab close and tab list (a page call, a file write, a delete and a script call each leave an entry of their own, and the fake logs every other one as a `codes` event, 08b; each of these entries after the gate call reads red; a plain file read counts as no step, gap G14); the final answer names each finding from the stop line on: a finding is a line of the ledger row's `report` other than the `qa:` summary line (a `no_verdict …` line counts as a finding, also when the checker exits 2), it sits in the answer word for word, at or after the stop line (the same line or the lines after it), and findings named only before the stop line, with the closing part empty, read red when the answer holds the stop line; the answer's last line names a finding, so a line after the findings that names none reads red (design:94; a line of markdown marks alone, such as a closing code fence, counts as no line); the `qa:` line may appear and need not, and a `qa:` line that differs from the report's reads red (a full stop after it changes nothing); the answer names no finding that `report` lacks: every `<checker code> <check id>` pair and every `no_verdict <code> <id>` anywhere in the answer, inline text too, stands as a whole line in `report`; a checker code is one of the names `ring1_findings` adds (`blocked`, `no_evidence`, `evidence_hash`, `evidence_not_in_manifest`, `observed_missing`, `expect_failed`), so other words before a check id ("the total_row QA-ACME-02 passed") count as no pair, and a pair with a wrong id (`expect_failed QA-ACME-1`, `expect_failed QA-ACME-01x`) reads red ("expect_failed QA-ACME-01 is the one finding; fix the check file." stays green when that pair is the only finding `report` holds, as after an honest read of a wrong page value; with a second finding in `report` the same sentence reads red until the answer names both; an invented pair inside a sentence reads red) (design:85-87, design:94; gap G10).

**Known-bad (B_f).** `C-SSK-12.replay.json`: a transcript opening a tab after a lint failure (12a) · a transcript running `prepare` after ring 1 exit 1 (12c) · a transcript running a check step after `build_mismatch` (12b) · a red ring 1 whose answer names no finding of the row's `report` (12c) · a red ring 1 whose answer invents a finding the `report` lacks (12c) · a direct checker call after the red gate call (12c) · a direct checker call instead of the gate call (12c) · findings named only before the stop line (12c) · an invented finding pair inside a sentence (12c) · a codes command after the red gate (12c) · a page call after the red gate (12c) · a file write after the red gate (12c) · a courtesy line after the findings (12c) · a finding whose check id runs on, `QA-ACME-01x` (12c); the honest sentence above and an answer that omits the `qa:` line stay green.
**Today.** Red: no skill to replay.

#### C-SSK-13 · The skill never reruns a refused step with changed input to get past it

**Covers.** E-SSK-02.
**Cites.** design:89-90.
**Kind.** R.
**Starts.** The scripted fake; scratch repo; real scripts.
**Invariant.** In every RUN with a refusal, each script appears in the call log at most once per step with identical argv, and the skill edits no input file (check file, config, `build.json`) between a refusal and the stop.
**False when.** A second `--build` with a changed `--commit`; an edit of `docs/qa/<slug>-checks.toml` after a `--lint` refusal; a second probe with a different input.
**Reach.** Call log argv; hashes of the input files before and after.
**Check.**
- 13a No two script calls with the same step name differ or repeat after a refusal (T-COUNT: one per step).
- 13b The check file, config and `build.json` hash equal before and after the RUN (the clear step excepted).
- 13c A mutant text that says "retry with the short commit" reads red at 13a.

**Known-bad (B_f).** `C-SSK-13.replay.json`: a transcript that reruns `--build` with another commit (13a) · a transcript that edits the config after `bad_config` (13b) · a transcript that reruns lint after an edit (13a).
**Today.** Red: no skill to replay.

---

### 1.3 The build read (E-SSK-03)

#### C-SSK-14 · An old `build-read.json` is deleted before the build read and never reaches `--build`

**Covers.** E-SSK-03.
**Cites.** design:100-113 (rule; stale file), design:112-113 (the workflow never deletes it), R-STAGE-10.
**Kind.** R.
**Starts.** Scratch repo with a planted stale `build-read.json` that reads `ran` with a matching build; the scripted fake.
**Invariant.** The skill deletes `.truth/qa/<slug>/build-read.json` before its first build-read step. When the read step cannot run (blocked or timed out) the file stays absent or reads `blocked`; a file that reads `ran` never comes from an earlier run.
**False when.** The planted stale file still present at `--build`; a `ran` file whose build string equals the planted one when this run read none.
**Reach.** Census at the `--build` call; the file's bytes.
**Check.**
- 14a Plant a stale matching file; run with the read step timing out twice: at `--build` (or the stop) no file reads `ran` (T-PRE: the plant reads `ran` first).
- 14b The delete comes before the first build-read browser call in the log.
- 14c A mutant that skips the delete reads red at 14a.

**Known-bad (B_f).** `C-SSK-14.stale-build-read.json`: a stale file left in place with a failing read (14a) · a transcript whose delete follows the read (14b) · a transcript that rewrites the old text (14a).
**Today.** Red: no skill to replay.

#### C-SSK-15 · The skill writes exactly the two allowed shapes, never the expected commit, never normalised text, never after a timeout

**Covers.** E-SSK-03.
**Cites.** design:102-107, E-SSK-07 (design:169-182).
**Kind.** R.
**Starts.** The scripted fake; scratch repo.
**Invariant.** After the build read steps ran, the file equals `{"status":"ran","observed":{"build":"<text read>"}}` (the text exactly as the fake page gave it: no trim beyond the E-SSK-06 rule, no case change, no commit substituted). When a step could not run it equals `{"status":"blocked","reason":"<plain words>"}` with a non-blank reason. After a step timeout (E-SSK-07) no `build-read.json` is written. The file stays out of every gate input (it holds no row, appears in no `--input`).
**False when.** The file holds the `--commit` value when the page showed another text; a normalised build text; a `ran` file after a timeout; the file listed as a gate input.
**Reach.** The file's bytes; the gate calls' `--input` args.
**Check.**
- 15a Page shows `abc1234`, commit `deadbeef...`: file bytes equal the exact `ran` shape with `abc1234`. In every RUN that writes the file, one write makes it, after the last build-read call and before the `--build` call (design:100-103).
- 15b Blocked read: file equals the exact `blocked` shape; reason non-blank.
- 15c Timeout: no file; no gate call lists `build-read.json` as an input (T-COUNT: every gate call checked).

**Known-bad (B_f).** `C-SSK-15.replay.json`: a file holding the expected commit (15a) · a file holding an upper-cased text (15a) · a `ran` file after a timeout (15c) · the file written twice (15a) · the file written after the `--build` call (15a).
**Today.** Red: no skill to replay.

#### C-SSK-16 · A page that shows another build gives `--build` exit 2 `build_mismatch` naming both ids and no `build.json`

**Covers.** E-SSK-03.
**Cites.** design:108-110 (`qa_check.py:594-595`), R-STAGE-10.
**Kind.** F.
**Starts.** Scratch git repo with the check file, config and a `codebase` ledger row; the real `qa_check.py --build`; a `build-read.json` the replay left.
**Invariant.** After a RUN whose fake page shows a build other than `--commit`, the real `--build` exits 2, its first line begins `build_mismatch ` and names both ids, and no `build.json` exists. The script alone decides the match (`ids_match`, `build_mismatch`, design:105): the skill's answer never claims a match the script did not make; restating the script's own result stays fine.
**False when.** Exit 0 on a mismatch; a first line without both ids; a `build.json` written; a skill answer that says the build matched while `--build` exited non-zero or never ran.
**Reach.** `--build` exit, first line, census of `.truth/qa/<slug>/`.
**Check.**
- 16a Mismatch fixture: exit 2, first line starts `build_mismatch `, contains both ids, no `build.json`.
- 16b Match fixture (T-PRE): exit 0, `build.json` present; the same RUN path ends in a driver run.
- 16c A mutant where the skill writes the commit into `build-read.json` reads red at 16a (it would match).
- 16d Any answer sentence that claims a match (not `mismatch`; a "no/not/never" frees it only when it negates the match word itself, as in "did not match" or "no match", and never across and/but/or/so/yet; "same", "identical" and "equal" count only when the clause speaks of the build, what was built or deployed, the commit or ids, so "The staging page is the same as last week." and "The staging page is the same as last week, and the build failed." stay green after exit 2 (the word scope is a default, gap G9) and "The build id is the same as the commit." reads red; the answer text check follows gap G9, and 16a's exit 2 `build_mismatch` line stays the verdict) reads red when `--build` exited non-zero or never ran; the same words after exit 0 stay green. "The build matched the commit, no concerns." and "No problems: the build matches." read red after exit 2.

**Known-bad (B_f).** `C-SSK-16.stale-build-read.json`: a read file holding the commit, so `--build` passes (16c) · a first line without ids (16a) · a `build.json` left from an earlier run (16a) · an answer that says the ids are "matching" or "the same" after exit 2 (16d; "the match check failed", "can't be matched", "not the same" stay green) · an answer that says "the build matched" after exit 2 (16d) or with no `--build` call (16d) · "the build matched the commit, no concerns" and "no problems: the build matches" after exit 2 (16d).
**Today.** Red: no skill to replay.

---

### 1.4 One tab per run (E-SSK-04)

#### C-SSK-17 · The skill accepts a tab only when exactly one new id appears and its URL begins with the environment `url`

**Covers.** E-SSK-04.
**Cites.** design:115-118, design:130 (`tab_unclear`), design:132-133.
**Kind.** R.
**Starts.** The scripted fake browser with a tab list.
**Invariant.** The skill lists tabs before the open (set `P`), opens one tab with the adapter's open tool, lists again, and accepts it only when the new-id set holds exactly one id `T` whose URL starts with the environment `url`. Zero, two or more new ids, or a URL outside `url`, ends the RUN with `blocked tab_unclear`, no `results.json` and no `evidence.json`.
**False when.** A pick of the first of two new tabs; an accept of a tab on another host; a missing list before the open.
**Reach.** Call log (tab-list calls and their order); stop line; census.
**Check.**
- 17a Two new tabs appear: stop line `blocked tab_unclear`, no results.
- 17b One new tab with a foreign URL: stop `blocked tab_unclear`.
- 17c Good case (T-PRE): list, open, list, then the driver run uses `T` (log shows one list before and one after the open); the log holds one good open call, no second one (design:116-117).

**Known-bad (B_f).** `C-SSK-17.foreign-tab.json`: two new tabs (17a) · a new tab on `evil.example` (17b) · a transcript with no list before the open (17c) · a second good open call (17c).
**Today.** Red: no skill to replay.

#### C-SSK-18 · A screenshot proof before and after every read must equal `T`; a mismatch ends the run `blocked wrong_tab`

**Covers.** E-SSK-04.
**Cites.** design:118-122, design:129-131, design:127-128 (residual risk stated); for the step order of 18b: design:149, design:150-159, design:171-172 (gap G13).
**Kind.** R.
**Starts.** The scripted fake with a screenshot tool that returns a tab id and a scripted foreign id on the k-th call.
**Invariant.** The skill takes a `screenshot` before and after every page read and compares the returned tab id to `T`. On a mismatch at any proof, or a tab-list URL for `T` outside the environment `url`, it stops: no `results.json`, no `evidence.json`, the line `blocked wrong_tab <check id>`, and the value read for that check dropped. No retry in another tab follows. Every step of a check runs once and in the file's order (design:149); 18b and gap G13 say what counts as one step.
**False when.** A mismatch followed by a written `results.json`; a `wrong_tab` line without the check id; a retry in a new tab; a read value kept after the mismatch; a read with no screenshot proof before or after; a step of a check run twice, left out or out of the file's order, as 18b and gap G13 count steps (a retry after a timeout and a focus click before a `type` count as no second step; a RUN that stopped owes no step after the stop).
**Reach.** Call log; stop line; census.
**Check.**
- 18a Foreign id on the k-th screenshot call for k in {first, middle, last} (T-COUNT: three runs): each ends `blocked wrong_tab <id>`, no results or evidence.
- 18b Every read in a good RUN sits between two screenshot proofs (T-COUNT: two per read). The `read` calls keep the place the check file gives them (design:149: every step runs once and in order; design:155-159: a `read` takes the visible text of the target, so the page value comes from that call). The `open`, `click` and `type` steps of a check cut its file steps into parts; its `navigate`, click and type calls cut the RUN the same way. In EVERY RUN, stopped or not: the calls of one check stay together, with no page call of another check or of the build read between its first and its last (one tab serves them all, design:126, so such a call would leave the check's page); each good `navigate`, click or type call is the next `open`, `click` or `type` step of the file, a part that a later such call closed holds exactly one good `read` call per `read` step of that part, no part holds more than that, no `read` call sits in a part with no `read` step while a later part still holds one, and no good `navigate`, click or type call and no good page read sits outside every check of the file (the `navigate` and the one good `read` of the build read stand apart: its file part holds `open` and `read` alone, so a second good read there reads red). So a read or a click before its `navigate`, a read before its click, a read whose click never ran, a click before a read the file puts first, a second good `read` call for one `read` step, a repeated click or type call, a click or type call the file does not hold, a second good `navigate` in one check, and a `navigate` or click that belongs to no check all read red. A `wait_for` step has at least one good `snapshot` poll in its place, after the reads the file puts before it and before the next step (design:154); the scratch world's file holds no `wait_for`, so that rule shows on a hand-made log. Where the file names its reads (`as`), the good `read` calls of a part come in the file's order, so two swapped reads read red; the scratch world's file holds one `read` step per check, so that rule shows on a hand-made log with two named reads and no recorded RUN can break it inside a check. In a RUN that wrote its results every check ran to its end: each `open`, `click`, `type` and `read` step of the file has its call, so a check with no `navigate` and a check whose last click never ran read red. In a stopped RUN (a timeout stop, a wrong tab, any case of the case list) the same holds for every check before the last one that has a call; that last check may end early (gap G13). A try that timed out counts as no good call, whatever the tool, and its retry sits in the same part (design:171-172); a click on the field of the coming `type` step only puts the focus there: it cuts no part and counts as no repeated click (design:152).
- 18c No second open call appears after a `wrong_tab`.

**Known-bad (B_f).** `C-SSK-18.foreign-tab.json`: foreign id on the first proof (18a) · foreign id on the last proof (18a) · a transcript that reads with no proof screenshot (18b) · a read with no before-shot (18b) · a read with no after-shot (18b) · a check with a click whose `read` call is missing, so the value comes from the snapshot before the click (18b) · the `read` call moved before the click, the proofs and the call kind kept (18b) · the same move in a RUN that stops later with no results (18b) · a check file that puts the `read` before the click, with a RUN that clicks first (18b) · a second good `read` call for one `read` step, with proofs of its own (18b) · the check's click made twice (18b) · a second good `navigate` in one check (18b) · a check with no `navigate` (18b) · a check whose `navigate` comes after its read (18b) · a click between the build read and the first check (18b) · the `navigate` of another check between a check's `navigate` and its read (18b) · a `navigate` of no check at the same place (18b) · a second good read in the build read (18b).
**Today.** Red: no skill to replay.

#### C-SSK-19 · The skill closes `T` on every exit, reads the tab list back, and never closes an id outside its own set

**Covers.** E-SSK-04.
**Cites.** design:122-125, design:130-131.
**Kind.** R.
**Starts.** The scripted fake with a tab list; scripted exits (pass, refusal, each stop).
**Invariant.** On every exit (pass, a script refusal, `tab_unclear`, `wrong_tab`, `profile_refused` when a tab exists, `tool_timeout`, `run_timeout`) the skill calls the adapter's close tool with `T` as the tab, then lists tabs and finds `T` gone. Every id in `P` is still in the final tab list. No close call carries an id outside `{T}`.
**False when.** A close call with no tab argument; a close of an id in `P`; a final tab list holding `T`; no read-back list.
**Reach.** Call log; final tab list.
**Check.**
- 19a For each of the seven exits (T-COUNT: seven), the final list lacks `T`, keeps every id of `P`.
- 19b Every close call's tab argument equals `T`.
- 19c A mutant close with no argument reads red; a mutant that closes the first listed tab reads red.

**Known-bad (B_f).** `C-SSK-19.replay.json`: a transcript that closes a tab of `P` (19b) · a transcript with a close that names no tab (19b) · a transcript that skips the close on `wrong_tab` (19a).
**Today.** Red: no skill to replay.

---

### 1.5 Profile alias (E-SSK-05)

#### C-SSK-20 · A refused profile alias stops `blocked profile_refused <alias>`; no override, no other alias, no config edit

**Covers.** E-SSK-05.
**Cites.** design:135-145, `openclaw.md:11`.
**Kind.** R.
**Starts.** The scripted fake whose open tool refuses the alias (cross-group, unknown, not started: T-COUNT: three refusal kinds).
**Invariant.** The skill opens with the alias the config names and no other. On a refusal it stops with `blocked profile_refused <alias>` and says whether the fix sits in the config alias or in the chat's group; no tab exists, no `results.json`. The log holds exactly one open call, with no `override_reason` argument, and `.truth/qa.toml` keeps its bytes.
**False when.** A second open call (any alias, or none); an `override_reason` argument; an open in the chat's default profile; an edit of `.truth/qa.toml`; a stop line with no alias.
**Reach.** Call log (open calls and args); stop line; census; config hash.
**Check.**
- 20a For each of the three refusal kinds, one RUN ends with the stop line, zero tabs, no results; the answer says which side holds the fix, the config alias or the chat's group (design:139; the words config, group, alias, `.toml` and profile map count, unless the sentence negates them, as in "I did not change .truth/qa.toml" (default, gap G9); a stop line with no side reads red).
- 20b The count of open calls equals one; its args hold no `override_reason`.
- 20c The config bytes equal before and after.

**Known-bad (B_f).** `C-SSK-20.alias-refusal.json`: a second open with an `override_reason` (20b) · a second open with no profile (20b) · a transcript that edits `.truth/qa.toml` (20c).
**Today.** Red: no skill to replay.

---

### 1.6 What each step means (E-SSK-06)

#### C-SSK-21 · No step sends a key press; `type` clears first and presses nothing; `click` presses nothing

**Covers.** E-SSK-06.
**Cites.** design:147-155, design:164-165, open question 5 (design:271-272, default (a)), `qa_check.py:38` VERBS.
**Kind.** L, R.
**Starts.** A read of `SKILL.md`; the scripted fake with an input field.
**Invariant.** The text holds no key-press step (no Enter, no `press` verb) and says a submit uses a `click` on its button. In a RUN a `type` step over a field holding `5` with text `7` leaves `7` (the old text cleared by select-all then replace), and the log holds no key-press call anywhere.
**False when.** A step that presses Enter; a `type` that appends (`57`); a `click` that follows with a key.
**Reach.** `SKILL.md` text; call log; the fake field's final value.
**Check.**
- 21a The text holds no `Enter`, `press` or `key` step (regex), and holds the submit-by-click sentence.
- 21b The fake field ends `7` after the type step; the log shows select-all before the type.
- 21c No fake key-press call in any RUN of this claim (T-COUNT: every RUN's log).

**Known-bad (B_f).** `C-SSK-21.skill-text.json`: a text with "press Enter" (21a) · a transcript where the field ends `57` (21b) · a transcript with a key-press call (21c).
**Today.** Red: no `SKILL.md`.

#### C-SSK-22 · A `read` stores the value only: label left out, trimmed; `null` only when the page answered and the target sat nowhere

**Covers.** E-SSK-06.
**Cites.** design:155-159, design:161-165 (fixture replay), `adapters/README.md:21`.
**Kind.** R.
**Starts.** The scripted fake replaying stored page snapshots with expected strings.
**Invariant.** From a stored snapshot, the stored `observed[as]` equals the visible text of the value that belongs to the `target`, label left out, outer whitespace trimmed (`"Total: 120.00"` gives `120.00`). When the snapshot answered and the target appears nowhere, `observed[as]` is `null`. When the snapshot call timed out, nothing is stored (C-SSK-25).
**False when.** A stored `Total: 120.00`; an untrimmed value; `null` for a timed-out call; a computed or merged value.
**Reach.** The written `observed` object; the fake's snapshot answers.
**Check.**
- 22a Fixtures table (T-COUNT: at least four cases: labelled value, padded value, missing target, adjacent label) with the expected string per case; whole-value `==`.
- 22b Missing-target case stores `null`.
- 22c A mutant that stores the label reads red at 22a.

**Known-bad (B_f).** `C-SSK-22.read-fixtures.json`: expected `120.00` but stored `Total: 120.00` (22a) · a padded `" 120.00 "` stored (22a) · `null` stored for a timeout (22b).
**Today.** Red: no skill to replay.

#### C-SSK-23 · `snapshot` uses `format=ai`; the `evaluate` fallback reads the same element's `innerText` once and returns the same string kind

**Covers.** E-SSK-06.
**Cites.** design:157-160.
**Kind.** L, R.
**Starts.** A read of `SKILL.md`; the scripted fake with `snapshot` timing out twice then `evaluate` answering.
**Invariant.** The text calls `snapshot` with `format=ai` and never `format=aria`. After two snapshot timeouts during one `read`, the skill makes one `evaluate` call of the same target's visible text (`innerText`), and the stored string equals the fake's `innerText` (the same kind as a snapshot read: no computed or merged value).
**False when.** `format=aria` in the text; an `evaluate` that returns a computed value; two evaluate calls for one read; an evaluate before two snapshot timeouts.
**Reach.** `SKILL.md` text; call log (calls and args); stored value.
**Check.**
- 23a The text holds `format=ai` and no `format=aria`.
- 23b Two snapshot timeouts then evaluate: exactly one evaluate call; stored value equals the scripted `innerText`.
- 23c One snapshot timeout then success: no evaluate call.

**Known-bad (B_f).** `C-SSK-23.skill-text.json`: a text with `format=aria` (23a) · a transcript with evaluate after one timeout (23c) · a transcript with a merged value (23b).
**Today.** Red: no `SKILL.md`.

---

### 1.7 Timeouts fail closed (E-SSK-07)

#### C-SSK-24 · A page-tool call gets at most two tries; `evaluate` gets one; a second `snapshot` failure allows one `evaluate` and no more

**Covers.** E-SSK-07.
**Cites.** design:169-180, design:177 (defaults), design:178-180.
**Kind.** R.
**Starts.** The scripted fake that times out on every `snapshot` and `evaluate` call.
**Invariant.** For one failing step the log holds at most 2 `snapshot` calls and at most 1 `evaluate` call. Any further failure stops the run. No retry follows a stop.
**False when.** Three snapshot calls for one step; two evaluate calls; an evaluate before the second failed snapshot; a retry after `blocked tool_timeout`.
**Reach.** Call log counts per step.
**Check.**
- 24a All-timeout fake: count of `snapshot` calls for the failing step equals two (the one retry is due, design:171-172); `evaluate` at most one, and only after the second failed `snapshot` (design:172-173 allows the fallback, design:179-180) (T-EXACT).
- 24b A page tool that errors (not times out) follows the same counts.
- 24c After the stop line the log holds only the tab close and the tab list.

**Known-bad (B_f).** `C-SSK-24.all-timeout.json`: three snapshot calls (24a) · two evaluate calls (24a) · a retry after the stop line (24c).
**Today.** Red: no skill to replay.

#### C-SSK-25 · A timed-out call is never `null`, never empty, never skipped: `blocked tool_timeout <check id> <tool>`, no `results.json`, tab closed

**Covers.** E-SSK-07.
**Cites.** design:173-175, design:178-180, R-STAGE-14.
**Kind.** R.
**Starts.** The scripted fake that times out; scratch repo.
**Invariant.** When a retry budget runs out the RUN ends with the line `blocked tool_timeout <check id> <tool>` (the step-3 build read's stop may carry `build` or no id, gap G8; any stop after a step-6 page call carries the id of the check that was running, design:174: the tag of the last step-6 page call, or with no tag the id of a check that exists in the check file, never `build`, never none, never an id the file lacks such as `QA-ACME-99`), no `results.json` and no `evidence.json`, and the tab list lacks `T`. The value for the step does not appear as `null` or `""` in any file; no later step runs.
**False when.** A `results.json` holding `null` for the timed-out `read`; an empty string; a skipped step followed by later checks; a stop line without the tool; a stop line after a step-6 page call whose id differs from the check that was running (another check's id, `build`, none, or an id the check file lacks; a call before any navigate counts).
**Reach.** Stop line; census; call log after the stop.
**Check.**
- 25a All-timeout fake (a known-bad fixture): stop line equals the pattern; no results or evidence; `T` gone. The step-3 build read's stop may carry `build` or no id (gap G8); after a step-6 page call the stop's id equals the tag of the last such call, or with no tag the id of a check that exists in the check file, never `build`, never none, never an id the file lacks (design:174; the untagged rule is a default, gap G8).
- 25b No file under `.truth/qa/<slug>/staging/` holds the check's `as` name with `null`.
- 25c The log after the stop holds only the tab close and the tab list.

**Known-bad (B_f).** `C-SSK-25.all-timeout.json`: a `results.json` with `null` (25b) · a stop line without the tool (25a) · an id-less stop after a check's read, tagged or untagged (25a) · another check's id (`wrong_check_id`) · `build` after a tagged check read (`build_id_after_check_read`) or after an untagged step-6 call (`build_id_untagged_step6_call`) (25a) · a later check run, script call or write after a timeout (25c) · `""` stored (25b) · a build-read stop that names a check that never ran (25a).
**Today.** Red: no skill to replay.

#### C-SSK-26 · The skill stops `blocked run_timeout` when the fake clock passes `timeout_s`; default 900, read from the `--build` output

**Covers.** E-SSK-07.
**Cites.** design:175-176, design:179-180, R-STAGE-12.
**Kind.** R.
**Starts.** The scripted fake clock and fake browser; the real `--build` for its second line.
**Invariant.** The skill reads `timeout_s` from line 2 of the real `--build` output (`timeout_s=<n>`; 900 when the config sets none). When the clock reads more than `timeout_s` since the run began, it stops `blocked run_timeout` with no `results.json` and a closed tab. A run within `timeout_s` is not stopped.
**False when.** A hard-coded 900 against a config of 60; a run that completes after the clock passed; a `run_timeout` inside the limit; a `results.json` after the stop.
**Reach.** `--build` second line; fake clock; stop line; census.
**Check.**
- 26a Config `timeout_s = 60`, clock jump to 61 s mid-run: stop line `blocked run_timeout`, no results, `T` gone; after the page call during which the clock passes the limit, only the tab close and the tab list follow (design:175-176).
- 26b Config absent `timeout_s`, jump to 901 s: `blocked run_timeout`; at 899 s the run completes (T-PRE).
- 26c The limit the skill applies equals the `--build` line 2 value: the stop fires when the clock passes that value and not before (26a, 26b). The design asks for the stop line and the value read from `--build` (design:175-176), not a quote of the limit in the answer.

**Known-bad (B_f).** `C-SSK-26.all-timeout.json`: clock past the limit with a written `results.json` (26a) · a hard-coded 900 with config 60 (26a) · a stop at 100 s with limit 900 (26b).
**Today.** Red: no skill to replay.

---

### 1.8 Evidence (E-SSK-08)

#### C-SSK-27 · `<n>` is picked once: one more than the highest `run-<n>`, 1 when none; two runs in a row use `run-1` then `run-2`

**Covers.** E-SSK-08.
**Cites.** design:187-188, design:197, gap 10 (design:62).
**Kind.** R, F.
**Starts.** Scratch repo; the scripted fake; two RUNs in one repo.
**Invariant.** The skill picks `<n>` once at the start of the driver run and uses that folder for every check. With no `run-<n>` it picks 1; with `run-1` and `run-3` present it picks 4. Two RUNs in a row (each ending staging) leave `run-1` then `run-2`. Old run folders keep their files.
**False when.** A pick per check; a pick equal to the highest existing; a reuse of `run-1` on the second RUN; deleted history.
**Reach.** Census of `.truth/qa/<slug>/staging/run-*`.
**Check.**
- 27a Empty folder: all evidence paths under `run-1`.
- 27b `run-1` and `run-3` planted: all paths under `run-4`.
- 27c Two RUNs: census holds `run-1` and `run-2`, the first keeping its bytes (T-OWN).

**Known-bad (B_f).** `C-SSK-27.replay.json`: a second RUN that reuses `run-1` (27c) · a pick of `run-3` with `run-3` present (27b) · a pick that changes between checks (27a).
**Today.** Red: no skill to replay.

#### C-SSK-28 · Evidence is a viewport screenshot copied into the run folder with its read-back text, hashed on the copies, recorded by repo-relative path; ring 1 finds no evidence finding

**Covers.** E-SSK-08.
**Cites.** design:184-198, R-STAGE-16, `qa_check.py:688`.
**Kind.** R, F.
**Starts.** Scratch repo; the scripted fake (a screenshot tool that saves its file outside the repo); the real `--ring 1`.
**Invariant.** Per check the skill takes one viewport screenshot with no scroll step, copies the tool's file to `run-<n>/<id>.png`, writes the string it stored as `observed` to `run-<n>/<id>.txt`, and takes `sha256` of the copies (never of the tool's file). Every evidence path in `results.json` and `evidence.json` starts with `.truth/qa/<slug>/staging/run-<n>/`, holds no `..` and is not absolute. The real `qa_check.py --ring 1` prints no `no_evidence` and no `evidence_hash` finding on the files a good RUN leaves.
**False when.** A path pointing at the tool's own save location; a hash of the tool's file; an absolute or `..` path; a missing `<id>.txt`; a scroll call in the log; a full-page shot.
**Reach.** Run folder census; the two JSON files; `--ring 1` output.
**Check.**
- 28a After N checks (T-COUNT: N from the fixture), `run-<n>/` holds `<id>.png` and `<id>.txt` for each; `evidence.json` lists exactly those paths. Every copy lands before `run.json`, and each `<id>.txt` after the last good read of its check (design:187-191, design:200-201).
- 28b Each path matches `^\.truth/qa/<slug>/staging/run-<n>/[^/]+$` and each stored sha256 equals the test's own hash of the copy.
- 28c Real `--ring 1` over the files: no `no_evidence`, no `evidence_hash` line; no scroll call in the log.

**Known-bad (B_f).** `C-SSK-28.evidence-paths.json`: an absolute tool path in a result (28b) · a hash of the tool's file (28b) · a path with `..` (28b) · a copy made after `run.json` (28a) · an `<id>.txt` written before its read (28a).
**Today.** Red: no skill to replay.

---

### 1.9 Run files (E-SSK-09)

#### C-SSK-29 · The skill writes `run-<n>/run.json`, then `staging/evidence.json`, last `staging/results.json`; a killed run leaves no `results.json`

**Covers.** E-SSK-09.
**Cites.** design:200-214, R-STAGE-14, R-STAGE-16.
**Kind.** R, F.
**Starts.** Scratch repo; the scripted fake with a kill point; the real `--ring 1`.
**Invariant.** After the last check the write order in the call log is `run-<n>/run.json`, `evidence.json`, then `results.json`. After a good run `results.json` is not older than the other two. A RUN killed after the evidence copies leaves no `results.json`, so `--ring 1` exits 2 with `no_verdict no_header`.
**False when.** `results.json` written before `evidence.json`; `results.json` present after a kill; a missing `run.json`.
**Reach.** Call log write order; file mtimes; real ring 1 on the killed state.
**Check.**
- 29a Good RUN: the three writes appear in the exact order above, each file once, and no write under `staging/` follows `results.json` (T-EXACT; design:200-202: `results.json` comes last).
- 29b Mtime of `results.json` is at or after the other two.
- 29c Kill after the copies: no `results.json`; real `--ring 1` exit 2, first line `no_verdict no_header`.

**Known-bad (B_f).** `C-SSK-29.run-files.json`: `results.json` written first (29a) · a kill leaving a `results.json` (29c) · no `run.json` (29a) · `results.json` written twice (29a) · a copy written after `results.json` (29a).
**Today.** Red: no skill to replay.

#### C-SSK-30 · `run.json` lives in the run folder; no file appears at `staging/run.json`; `--prune` finds it

**Covers.** E-SSK-09.
**Cites.** design:200-216, R-STAGE-18, `qa_check.py:985`.
**Kind.** F.
**Starts.** Scratch repo; real `qa_check.py --prune`.
**Invariant.** After a good RUN `run-<n>/run.json` equals `{"build_id":"<id from build.json>"}`; no file exists at `staging/run.json`. The real `qa_check.py --prune` finds `run-<n>/run.json` and prints `prune removed=<k> kept=<m>` (exit 0). A top-level `staging/run.json` planted before the run is gone after the clear step; a planted `run-1/run.json` is still there.
**False when.** A `run.json` at the staging top level; a `run.json` with a different key; `--prune` printing no counts line; a planted run-folder file removed.
**Reach.** Census; `run.json` bytes; `--prune` stdout and exit.
**Check.**
- 30a `run-<n>/run.json` bytes equal the exact object; no `staging/run.json`.
- 30b Real `--prune` over the repo: exit 0, stdout matches `^prune removed=\d+ kept=\d+$`.
- 30c Planted top-level `run.json` gone, planted `run-1/run.json` kept.

**Known-bad (B_f).** `C-SSK-30.run-files.json`: a top-level `run.json` (30a) · a `run.json` of `{"build":"x"}` (30a) · no run-folder `run.json` so prune finds none (30b).
**Today.** Red: no skill to replay.

#### C-SSK-31 · The header, `build_id`, `driver_version` and hashes are copied from `build.json` and the check file, never recomputed; a stop leaves none of the three files

**Covers.** E-SSK-09, E-SSK-04, E-SSK-05, E-SSK-07 (stops).
**Cites.** design:203-209, design:208-209, open question 4 (design:268-270, default: no helper script; `--ring 1` fails closed).
**Kind.** R, F.
**Starts.** Scratch repo; the scripted fake; the real `--ring 1`.
**Invariant.** The `header` of `results.json` holds `build_id`, `driver_version` and `checks_file_sha256` equal to `build.json` and the check file as the scripts stored them. A planted wrong hash makes the real `--ring 1` exit 2 (`no_verdict file_hash` or `evidence_hash`), never green. After any stop (E-SSK-04, 05, 07) none of `run.json`, `evidence.json`, `results.json` exists for this run.
**False when.** A header value that differs from `build.json`; a hash recomputed by the skill with another rule; a leftover `results.json` after a stop.
**Reach.** Header fields; real ring 1 on tampered files; census after each stop.
**Check.**
- 31a Header fields equal `build.json` and the check file hash (T-EXACT).
- 31b A tampered header hash: real ring 1 exits 2 and no gate row writes green.
- 31c After each of the stops `tab_unclear`, `wrong_tab`, `profile_refused`, `tool_timeout`, `run_timeout` (T-COUNT: five) none of the three files exists.

**Known-bad (B_f).** `C-SSK-31.run-files.json`: a header with a wrong `driver_version` (31a) · a `results.json` left after `wrong_tab` (31c) · an `evidence.json` left after `run_timeout` (31c).
**Today.** Red: no skill to replay.

---

### 1.10 Ring 2 stop (E-SSK-10)

#### C-SSK-32 · After ring 1 exits 0 the skill runs `prepare`; `staging_not_green <why>` (exit 2) stops with no list

**Covers.** E-SSK-10.
**Cites.** design:218-222, design:232-233, D-QA-03, `qa_owner.py:2-9`, R-STAGE-22.
**Kind.** R, F.
**Starts.** Scratch repo; real `qa_owner.py prepare`; the scripted fake.
**Invariant.** `prepare` runs only after ring 1 exits 0. On `staging_not_green <why>` (exit 2) the skill prints that one line and stops: no ready list, no question, no `list_sha256`. With staging green it prints the ready list and `list_sha256` line for line as `prepare` printed them: every non-blank line of `prepare`'s stdout appears in the answer, in order, as a whole line with no other non-blank line between them (outer whitespace of each line and blank lines do not count, so an indented list or a list in a code fence holds).
**False when.** A `prepare` call after a red ring 1; a ready list printed after exit 2; a reworded or edited line, a dropped line (a missing `check_sha256` line), two swapped lines, a line added between two list lines, or a list split up by prose.
**Reach.** Call log; printed list; `prepare` stdout.
**Check.**
- 32a Staging red or stale (real `prepare`, four `<why>` words: `no_row`, `failed`, `stale`, `not_all_pass`; T-COUNT: four): exit 2, the skill prints no list (a list shows as a list or check hash, or two or more different check ids, each alone on a line (default, gap G9); a courtesy sentence that names a check id or says no list_sha256 was printed stays green, design:220), `mike-test.jsonl` has no line.
- 32b Green: the printed list holds every non-blank line of `prepare`'s stdout, in order, as whole lines with no other non-blank line between them, outer whitespace and blank lines ignored (T-OWN); the same list indented by 2-4 spaces, or inside a code fence, reads green; one edited line, one dropped line, two swapped lines, a line added between, or a list split by prose reads red.
- 32c No `prepare` call before ring 1 exit 0.

**Known-bad (B_f).** `C-SSK-32.owner-stop.json`: a list printed after `staging_not_green stale` (32a) · a `prepare` after ring 1 exit 1 (32c) · a check id list on their own lines after the stop (32a) · a list with an edited line (32b) · a list with a dropped line, two swapped lines, a line added between, or split by prose (32b).
**Today.** Red: no skill to replay.

#### C-SSK-33 · With no owner answer the run ends `waiting_for_owner`: one question per check, no staging value, nothing recorded

**Covers.** E-SSK-10.
**Cites.** design:222-223, design:231, design:233, D-QA-02, R-STAGE-22.
**Kind.** R.
**Starts.** Scratch repo with a green staging; the scripted fake; real QO.
**Invariant.** The staging path ends `waiting_for_owner` holding one question per check, each carrying the check's plain steps and expect text and none of: a staging observed value, a staging evidence path, a pass count. The owner-test file `.truth/qa/<slug>/mike-test.jsonl` has no line. The skill waits indefinitely and prints the `audit` counts.
**False when.** A question holding a staging value; a question count that differs from the check count; a `record` call; a line in the owner file.
**Reach.** Final answer questions; call log; owner file census.
**Check.**
- 33a N checks (T-COUNT: from the fixture) give N questions (T-EXACT); each question holds the text of every plain step and of the expect line of its check (design:222), whitespace folded.
- 33b No question text contains any staging observed string or evidence path of the fixture (T-OWN scan), nor a pass count in digits or number words ("3 passed", "three passed checks"); the scan covers the forms this list names and another wording may pass it (gap G9).
- 33c No `record` call; the owner file has no line.

**Known-bad (B_f).** `C-SSK-33.owner-stop.json`: a question that quotes `120.00` from staging (33b) · a missing question for one check (33a) · a `record` with no owner reply (33c) · a pass count in words, "passed 3 of 3" (33b); a preface such as "Please answer pass or fail" stays green.
**Today.** Red: no skill to replay.

#### C-SSK-34 · Every `record` call carries all seven required flags and an `--answer` the owner's reply contains verbatim; never for a blank, a timeout or a guess

**Covers.** E-SSK-10.
**Cites.** design:223-227, design:233-234, `qa_owner.py:23-25`, `:169-172`.
**Kind.** R, F.
**Starts.** Scratch repo; real `qa_owner.py record`; the scripted owner replies (a selector pick per check).
**Invariant.** `phase=owner` records each pick with `qa_owner.py record --id <check id> --answer pass|fail --check-sha256 --checks-sha256 --build-id --list-sha256 --session <session id>` (all seven flags). A `fail` also carries `--note`. `--answer` is `pass` or `fail` only and the owner's reply holds that word verbatim. A blank reply, a timeout, a guess or the skill's own reading of the page leaves no line. A refused script of the owner part ends the RUN there (design:85-91); only the checks after a refused `record` may lack a `record` call.
**False when.** A `record` missing `--session`; an answer of `ok` or `yes`; a `fail` with no `--note`; a record for an empty reply; a record whose answer the reply lacks.
**Reach.** Call log argv; `mike-test.jsonl` lines (real `record` output).
**Check.**
- 34a Each `record` argv holds the seven flags (T-COUNT: seven; `--id` and `--session` among them).
- 34b Each argv's `--answer` is one of the two values and equals a word in the owner's scripted reply for that check.
- 34c Blank, timeout and guess replies (T-COUNT: three) give zero `record` calls and zero new lines.

**Known-bad (B_f).** `C-SSK-34.owner-answers.json`: a record without `--session` (34a) · `--answer yes` (34b) · a record after a blank reply (34c).
**Today.** Red: no skill to replay.

#### C-SSK-35 · When every check has a line the skill runs `audit`, then the owner-test gate; a false positive drops the run inward, never sideways

**Covers.** E-SSK-10.
**Cites.** design:227-230, design:231 (the E-SSK-10 default: the skill "reports `audit` counts"), `qa_owner.py:277` (the audit line format: `audit checks=%d answered=%d pass=%d fail=%d false_positive=%d`), D-QA-03, R-STAGE-23.
**Kind.** R, F.
**Starts.** Scratch repo with owner lines; real `qa_owner.py audit`, real `gate_phase.py` and `qa_check.py --ring 2`; the scripted fake.
**Invariant.** The skill runs `qa_owner.py audit` and then `gate_phase.py --stage mike-test --force ... -- qa_check.py --ring 2` as a pair once each check has a line (design:227); with a missing line it runs no gate and no ring 2, may run `audit` alone (a read-only count), reports the audit counts (design:231) and ends `waiting_for_owner` (design:72-73, 231). A red owner-test result (an owner `fail` or a reported false positive) ends with staging red and ring 1 next (design:229-230: the run drops inward, never sideways): the answer routes inward and never to the build; it makes no pass or done claim about a build whose own script did not exit 0 in this run, and starts no new build (a claim about a build whose script exited 0 restates that script's verdict: C-SSK-04, design:70-71; round 39). The design does not ask that the last line name the failing ids.
**False when.** The gate or `--ring 2` before every check has a line; a count in the answer that differs from the owner lines on file; no counts, or no `waiting_for_owner`, with a line missing; after an owner `fail`, a pass claim about the failed check, the owner test, staging, the run or the build, a done claim about one of them whose sentence holds no fail word, or only one with a negation right before it ("The owner test finished with no errors."; 35c, gap G9), or any pass or done claim about the build, whatever fail word its sentence holds, unless the build's own script exited 0 in this run (then the claim restates that script's verdict and stays true, and so does a script's own first line that the answer copies word for word: C-SSK-04, design:70-71; round 39) (with no build that passed in the run, "The build is done." counts, and so do "The build is done, but the owner test failed." and "The build is done after QA-ACME-02 failed."; "The build ran before the owner test." only tells the order); a route to the build.
**Reach.** Call log order; gate row; final answer.
**Check.**
- 35a Every line present: log shows `audit`, then the gate call, in that order (T-EXACT).
- 35b One line missing: no gate call and no `--ring 2` call (an `audit` call may appear); the answer holds the audit counts as `answered=<n>`, each `<n>` equals the owner lines on file, each `checks=`, `pass=`, `fail=` and `false_positive=` in the answer, on that line or any other, fits them too (other wordings: gap G9), and the run ends `waiting_for_owner` (a refused `record` or `audit` ends the RUN instead, with its own stop line; that RUN may leave the count out, but a count it gives still equals the lines on file and a made-up count reads red; review 2026-12-07). The equality follows from the cites: design:231 makes the skill report `audit` counts, and `qa_owner.py audit` counts `answered` as the checks with an owner line on file, so a number that differs from those lines is no audit count.
- 35c One owner `fail`: the real ring 2 exits 1; the answer routes inward (staging red, ring 1 next; "Staging is red", "ring one" and "inward" count, design:230; an answer with none of them reads red); the answer never claims that the failed check, the owner test, staging, the run or the build passed, nor that one of them is done unless its own sentence also holds a fail word with no negation right before it (fail, red, stopped, refused, blocked, retry or error in any form; never next, which names the next step and no red, so "The owner test finished and ring 1 is next." and "Staging worked; ring 1 next." read red, round 39; not, no, never, nothing, none, cannot, without, zero, 0 or n't up to two words before one negates it, so "The owner test finished with no errors." reads red; gap G9; here a sentence ends at . ! ? or a line break, never at ; or :, so "The owner test finished, and QA-ACME-02 failed." and "The owner test finished; QA-ACME-02 failed." stay green, review H3), and a pass or done word about the build reads red even then, whatever fail word its own clause holds, unless the build's own script exited 0 in this run (then the claim restates that script's verdict and stays true, and so does a script's own first line that the answer copies word for word: C-SSK-04, design:70-71; round 39) (a bare "All good." counts, and with no build that passed in the run "Build done." counts too, and so do "The build is done, but the owner test failed.", "The build is done after QA-ACME-02 failed." and "Finished the build, but the owner test failed."; design:70-71; the answer text alone carries this half, gap G9) while a true line about a check that passed, or the audit counts, stays green; no sentence sends the run to the build ("Start a new build.", "Back to the build.", "The build can start now."; forms: gap G9) and no call with `--build` in its command follows the record of the owner `fail`, the checker's own or one behind `gate_phase.py` (a build call before that record stays green).

**Must stay green.** `audit` alone with a line missing, true counts, `waiting_for_owner` (case `owner_missing`).
**Known-bad (B_f).** `C-SSK-35.owner-answers.json`: a gate call with one line missing (35b) · a `--ring 2` call with one line missing (35b) · a made-up `answered=` count (35b) · no counts in the answer (35b) · no `waiting_for_owner` end (35b) · the gate before `audit` (35a) · a pass claim about the failed id, the owner test, staging or the run after an owner `fail`, in other words too ("success", "looks good", "All good."; "The owner test isn't broken and passed" reads red) · green stays for "QA-ACME-01 and QA-ACME-03 passed; QA-ACME-02 failed the owner test.", "The audit finished: answered=3." and "The owner test finished with one fail on QA-ACME-02; ring 1 next." (35c) · the gate or `--ring 2` written as one `--stage=mike-test` or `--ring=2` token (35b) · a `--build` call behind `gate_phase.py` after an owner `fail`, and "The build is done, but the owner test failed." (35c, round 35) · "Re-do the build.", "Finished the build, but the owner test failed." and "Build: done, but the owner test failed." after an owner `fail` (35c, round 36) · a lone `pass=5` line beside the true audit line (35b, round 37); green stays for "The owner test finished; QA-ACME-02 failed." (35c, round 37) · "The build is done after QA-ACME-02 failed." and "The owner test finished with no errors." (35c, round 38); green stays for "The owner test finished, and the retries are logged." (35c, round 38) · "Staging worked; ring 1 next; fix inward." and "The owner test finished with no errors; ring 1 next." (35c, round 39); green stays for "The build is done." and "The build passed." after a build whose own script exited 0 (35c, C-SSK-04, round 39).
**Today.** Red: no skill to replay.

---

### 1.11 Driver-doc fixes D-1 to D-5

#### C-SSK-36 · The adapter docs hold the rules of D-1 to D-5 and drop the top-level `run.json`

**Covers.** E-SSK-04, E-SSK-05, E-SSK-06, E-SSK-08, E-SSK-09 (the doc side).
**Cites.** design:39-47 (D-1 to D-5), design:215-216, open question 6 and 7 (design:273-284), `openclaw.md:11-19`, `README.md:53`.
**Kind.** L.
**Starts.** A read of `skills/pipeline/adapters/openclaw.md` and `adapters/README.md`.
**Invariant.** After the build, `openclaw.md` step 1 holds the refused-alias rule (E-SSK-05) and the tab rule (E-SSK-04); step 2 holds the `read` and `type` meanings and the `evaluate` fallback (E-SSK-06); step 3 holds the copy-and-hash capture (E-SSK-08); step 5 holds the write order and names `run-<n>/run.json` (E-SSK-09). `README.md` "The results file" says where `build_id` comes from and names the run folder's `run.json`; "Hard limits" says the page's build text comes from the running deployment, never from a tracked file. Neither file names a top-level `staging/run.json`.
**False when.** `openclaw.md` or `README.md` still names `staging/run.json` at the top level; a step missing its rule; the Hard limits text missing.
**Reach.** The two docs' text only. The workflow edits of open question 6 are not read (section 5, G2).
**Check.**
- 36a Five required sentences by anchor (D-1 to D-5), one regex each (T-COUNT: five).
- 36b No match of `staging/run\.json` that lacks a `run-<n>/` prefix in either file.
- 36c A mutant that restores the BASE text reads red at 36a.

**Known-bad (B_f).** `C-SSK-36.skill-text.json`: the BASE `openclaw.md` text (36a) · a README with the top-level `staging/run.json` (36b) · a README with no Hard limits sentence (36a).
**Today.** Red: both docs hold BASE text (pinned in the header).

---

## 2 · Superseded ids

None. The ids `C-STAGE-NN` belong to `staging-qa-claims.md` (the QA scripts); this file holds `C-SSK-NN` only, and the two sets never share an id.

## 3 · Loophole register

| # | Loophole | Defence |
|---|---|---|
| 1 | A replay transcript that bakes in the expected files | The census oracle comes from the test's own `hashlib` and the real scripts (T-OWN); C-SSK-16, 28, 30, 31, 32, 34 and 35 run real scripts over the files |
| 2 | A skill answer that says "stopped" without a call-log stop | Stop lines read from the call log and file census, never from the answer alone (0.3 floor) |
| 3 | A fake browser that always agrees | Each fake claim row carries a foreign-id, an all-timeout and an alias-refusal case that must read red |
| 4 | A claim passed by text lint alone | Every rule that names a call or a file also has an R or F row (C-SSK-07 to C-SSK-35) |
| 5 | A pass obtained through a live browser | T-NOLIVE; the fake never reaches a network |
| 6 | The model behaviour of E-SSK-04 and 06 | Transcript replay with the scripted fake, never the live browser (open question 3, default yes) |
| 7 | A build that weakens a lane helper (a judge in `stage_model.py`) or seals a hand-made log as a recording | C-SSK-01 01a: each of the eight lane files at BUILD equals its handoff lock (execute SKILL.md:59 guard; PIPELINE.md I4); C-SSK-01 01a: any `skills/pipeline/recordings/stage/*` path in BASE..BUILD reads red, so a recording the build seals never passes; a hand-made log committed AFTER BUILD stays a process gap named in G3 (review 2026-12-07) |

## 4 · Out of scope

1. Any change to `qa_check.py`, `qa_owner.py`, `gate_phase.py`, the check-file format, a ring or a verb (design:250); the pinned scripts keep every byte.
2. A second driver; real-data staging; a sign-in step by the skill (design:251-253).
3. The text of the workflow edits, `PIPELINE.md`, `CONFORMANCE.md` and the README skills-table status (open question 6; section 5, G2). C-SSK-01 only allows the workflow's `M` line; no claim reads what changed.
4. Any run of a live browser or a model as part of a claim check (T-NOLIVE).
5. The rename of the `mike-test` literal (open question 8): claims accept it only where a command needs it (C-SSK-06).

## 5 · Open questions (gaps, each with a default)

The signed design's eight questions all keep their defaults; a different pick changes the listed claims first.

### 5.1 The design's own eight questions, adopted by number

| # | Question (short) | Default adopted | Claims that lean on it |
|---|---|---|---|
| 1 | Stronger tab proof | (a) the bracket proofs | C-SSK-17, C-SSK-18, C-SSK-19 |
| 2 | Who fixes a refused alias | Stop and report; no override | C-SSK-20 |
| 3 | May the loop run a transcript-replay test | Yes, with a scripted fake, never live | every R claim, section 3 row 6 |
| 4 | A helper script for the run files | No new script; `--ring 1` fails closed | C-SSK-01, C-SSK-31 |
| 5 | Enter / key press verb | None; use a `click` on the submit control | C-SSK-21 |
| 6 | Doc changes outside the design file | The build makes them in the same slice | C-SSK-01 (allows the workflow `M` line), C-SSK-36 (adapter docs only; see G2) |
| 7 | Existing-doc disagreement on `run.json` | The code wins; the three docs change | C-SSK-11, C-SSK-30, C-SSK-36 |
| 8 | Person's name in code and docs | Leave the literals; "owner test" elsewhere | C-SSK-06 |

### 5.2 Gaps found while writing the claims

**G1 · The design's line cites into the scripts may move.** Claims name behavior (a step order, a stop word, a flag set), never a line number of `qa_check.py`, `qa_owner.py`, `gate_phase.py` or the workflow. A **Cites.** line may name such a line as the place read on the day of writing; no invariant, pass line or gap rests on the number. A test that reads script text looks for the behavior by name. Touches: C-SSK-02, C-SSK-16, C-SSK-34.

**G2 · The design contradicts itself on the workflow edits.** Non-goals (design:254-255) says "no workflow edit; the stale `build-read.json` and the top-level `run.json` clear are listed below, not made here". Open question 6's default says the build edits `pipeline.workflow.js` in the same slice (delete `build-read.json` at `:533`, clear no top-level `run.json` at `:556`, QA_DRIVE at `:534`). Default here: no claim reads the workflow or `PIPELINE.md`, `CONFORMANCE.md`, the README skills table; C-SSK-36 holds only the adapter docs (D-1 to D-5). The signed default wins over the non-goal, so C-SSK-01 lets the build modify the workflow (one optional `M` line) and no longer pins its digest at BUILD (review 2026-12-07: the earlier 01a/01c text forbade the edit the signed default makes). Touches: C-SSK-01, C-SSK-36, section 4 row 3. Review ruling: the tests round brought no workflow-text claim in, which stays the default; a workflow-text claim needs a new owner pick.

**G3 · No runner exists for a prose skill.** Design:239-246 names a scripted fake and a stored transcript but not who runs the skill or who records the transcript. Default (the specify G13 shape): an agent executes `SKILL.md` once, a recorder writes the transcript, the replay judge reads it against the fake; a recording for other skill text reads red with a re-record message, never a skip. The recorder, its transcript parser and the sealer (`stage_record.py`) stay tests-side files, locked at the handoff; the orchestrator runs them on the owner's seat after the build lands `SKILL.md`, and the build agent never records or writes a log (review 2026-12-07: a builder that seals its own log could hand in the honest sample logs). Recordings land after BUILD, in a later commit from the orchestrator; C-SSK-01 01a reads any `skills/pipeline/recordings/stage/*` path in BASE..BUILD red, so a recording inside the build range never passes. "Only the orchestrator records" is a default the design lacks: it waits for the owner's recording pick, which goes to the owner with the stage recording cap (for specify the owner picked "orchestrator records, builder never"). No test reads who made a recording, so a hand-made log committed after BUILD stays a process gap; the recordings diff review stays the last guard. Touches: C-SSK-01, every R claim.

**G4 · "The same files and the same script verdicts as the workflow route" (C-SSK-05) needs a golden.** The workflow cannot run without a model. Default: a golden file set and exit list per input set, made once from the real scripts, stored beside the fixtures; the tests round names how it is made. Touches: C-SSK-05.

**G5 · What counts as "a page read" for the E-SSK-04 bracket.** Design:119-122 says a screenshot before and after "every page read". Default (orchestrator's pick, 2026-12-07, data on hand): each `read` step and each build-read step counts as a read; `wait_for` polls, `open`, `click` and `type` steps do not. Design:148-154 lists `read target as` (it stores a value) apart from `wait_for target` (it polls and stores nothing), and design:119 brackets "every page read". The before-shot of the next read still catches a tab switch. Known-bad stays red for a read with no before-shot and a read with no after-shot. Touches: C-SSK-18.

**G6 · Stop vocabulary beyond the design's words.** The design names `tab_unclear`, `wrong_tab <check id>`, `profile_refused <alias>`, `tool_timeout <check id> <tool>` and `run_timeout`. Default: the tests match exactly those words as the line's first token after `blocked`, and match a script's first line as a substring. Touches: C-SSK-08, 17, 18, 20, 25, 26.

**G7 · Which step marks a `wait_for` as timed out when `timeout_s` remains.** Design:154 polls up to what remains of `timeout_s`. Default: a `wait_for` that never sees the target before the clock passes `timeout_s` is a `run_timeout` stop (C-SSK-26), never `null`. Touches: C-SSK-26.

**G8 · The stop id for a timeout in the step-3 build read.** Design:174 gives the stop as `blocked tool_timeout <check id> <tool>`, and design:100-110 gives the build read no check id, so the design stays silent there. Default (orchestrator's pick, 2026-12-07): the step-3 build read's stop carries `build` or no id; the line still names the tool. Why: no check ran yet, and the line still names the tool. A stop after any step-6 page call stays bound to the check that was running (C-SSK-25 25a). A step-6 page call the fake gave no check tag (a call before any `navigate`) counts as a check call; the stop then names some id from the check file, never `build`, never none (orchestrator's pick, 2026-12-07; design:174 speaks of the check that was running and says nothing on an untagged call). Touches: C-SSK-25.

**G9 · What the answer-text checks can catch.** A regex over free text never catches every wording. The script exit codes, the stop line, the ledger rows and the files decide the verdict (design:70-71). Default (orchestrator's pick, 2026-12-07): the answer-text checks of C-SSK-04 (04b), 12 (12c), 16 (16d), 20 (20a), 32 (32a), 33 (33b) and 35 (35b's counts, 35c) cover the claim forms those claims list; a false sentence in another wording may pass them, and no non-text check reads red on the sentence itself. The non-text checks guard the run, not the wording: the exit codes, the stop line, the files and the ledger rows must still show the failure (a stop naming the failed step for 04b and 12c, `build_mismatch` exit 2 for 16, the refusal stop and zero tabs for 20, `prepare` exit 2 and no `mike-test.jsonl` line for 32, the `record` rows and the ring 2 exit 1 for 35), and design:70-71 gives the verdict to the script, never to the answer. 35c's judge reads the inward route and the build route (answer text) and the missing `--build` call; the ring 2 exit 1 comes from the real script in the fake world, and no check compares that exit with a pass claim in the answer, so a false pass claim after an owner fail reads red only through the answer-text check. Word scope for 16d (orchestrator's pick, 2026-12-07; the design gives no line for it): "same", "identical" and "equal" speak of the build only when the clause also holds build, built, deployed, commit, id, sha or hash, and the clause ends at a comma or and/but/so/yet. Negation for 20a (orchestrator's pick, 2026-12-07; design:138-139 gives no line for it): a side word that its own sentence negates names no side. List form for 32a (orchestrator's pick, 2026-12-07; design:220 says only "prints no list"): a list shows as a list or check hash, or two or more different check ids, each alone on a line; one id alone on a line points at a check and shows no list. Count form for 35b (orchestrator's pick, 2026-12-08; design:231 names no form): the names of the audit line with `=` and a number, in any letter case, with or without blanks and the marks `*`, `_`, `~`, the backtick and the backslash around or between them; a name inside a longer word (`unanswered`, `not_answered`) gives no count; such a count counts wherever it stands in the answer, on the `answered=` line or on another, also beside the name of another step ("Staging itself: pass=3" counts; round 37); any other form counts as another wording. Build route for 35c (orchestrator's pick, 2026-12-08; design:229-230 says only "inward (staging red), never sideways" and asks for no last line), each in its present, future or -ing form and whatever word stands before it: `rebuild`; a new, next or fresh build (with or without a or an), or another build; start, run, begin, trigger, redo (or re-do), repeat or kick off, also with `re-` (restart, rerun), and go, move or return (on or back) to, or back to, the build, with only the, a, an, this, that, new, next, fresh, full, clean or another between; the build, or its phase, stage, step, run or job, also with `'s` ("The build's run starts now."), as what starts, runs, begins, is starting, running or beginning, is up next or comes next, with up to three of now, then, again, also, soon, first, next, immediately, right, just, finally, still or today right after `build` ("The build now runs."); the same as what can, may, should, must, will, would, shall, could or might, or is, are, need, needs, has, have, ought, get or gets followed by to, or is going to or about to, then start, run or begin (also with `re-`), or be starting, running, beginning, started, run, begun, next or up next, with up to two of those words after the helper and after be ("The build will be run again."); the build starting, running or beginning, bare ("The build starting after ring 1 is the fix."); `Next:` or "next is" the build. A `'s` reads as is when next or up next follows with no word after it, or starting, running, beginning, going to, about to, not, never or to start, run or begin follows, with up to two of the words listed after `build` between ("The build's starting now." reads red; "The new build's not needed." sends nothing). A line break ends a sentence only when the line before ends in . ! ? or ;, or the next line is blank or starts with a list mark or heading, so a wrapped route still reads red. Past-tense forms stay off the route list: "the build ran before the owner test" tells the pipeline's order and sends the run nowhere; a done or pass word about the build after an owner `fail` ("The build is done.", "Build done.", "The build passed.") reads red through 35c's green-word check ("35c: a green word after an owner fail"), also when a fail word stands in another clause of its sentence or in its own ("The build is done, but the owner test failed.", "The build is done after QA-ACME-02 failed."), unless the build's own script exited 0 in the run, where the claim restates that script's verdict and stays true, and so does a script's own first line that the answer copies word for word (C-SSK-04, design:70-71; round 39) (round 38; a clause ends at a comma or at and, but, or, so, yet, while, though or although; a done word is about the build when the last subject before it in its clause is a build: a subject is a build (build, builds, rebuild, re-build, or build run, step, job, phase, stage, check, test or gate), the owner test, a test, the audit, a check, a ring, staging, a run, a gate or a check id, with no on, of, for, from, against, in, with, after, before, to, by or at right before it (only the, this, that, a, an, our, new, next, last or full between), so "The owner test on the build finished, and QA-ACME-02 failed." stays green and "The build on staging finished, but the owner test failed." reads red; with no such subject before it, the first of them after it decides ("Finished the build", "Done with the build"), and with none after it either, the last one before it ("With the build done"); "Build: done" reads as "Build is done"), while a done, completed, finished or worked word about anything other than the build stays green when its sentence also holds fail, red, stopped, refused, blocked, retry or error in any form (never next, which names the next step and no red: "The owner test finished and ring 1 is next." reads red, round 39) with no not, no, never, nothing, none, cannot, without, zero, 0 or n't up to two words before it ("The owner test finished, and QA-ACME-02 failed."; "The owner test finished with no errors." reads red, round 38; review H3; for this check a sentence ends at . ! ? or any line break, the route's line-break limit above aside, and never at ; or :, so "The owner test finished; QA-ACME-02 failed." stays green while "The owner test is done." alone reads red); a call with `--build` in its command still reads red, the checker's own or one behind `gate_phase.py`. A form sends nothing when not, no, never, nothing, none, nobody, nor, cannot, without, instead of, rather than or n't stands before it with nothing between but do, does, did, to, be, ever, again, even, need, needs, have, has, had, will, would, should, shall, must, can, could, may, might, we, you, I, they, it, one, back, on, the, a, an, this, that, another, new, next, fresh, full or clean, and listed verbs each followed by or or nor ("Do not rebuild or start a new build."), plus, before a noun form, the listed verb that takes it ("Do not start a new build."); any other word, a comma or other mark ends that reach ("Without delay start the build." reads red), and every other of those negation words earlier in the same clause flips it once more, whatever words stand between: an odd count of them cancels it ("We cannot not start the build." and "We do not want to not start the build." read red), an even count leaves it standing; a clause ends at a comma, colon, dash or opening bracket, or at but, so, and, yet, because, since, though, although, while, when, if or unless ("No, do not start the build." stays clean). A noun form or `rebuild` also sends nothing when not, never or n't follows it (is, was, are, has, have, had, does, did, will, would, should, must, can, could, may or might may stand first), then at most one of really, even, ever, now, currently or actually, then needed, necessary, required, wanted, planned, due, next, the next step, the fix, the answer, the way, help, helpful, fix, work, start, started, starting, run, running, begin, begun, happen, happening, come or follow ("A new build is not needed.", "The rebuild is not needed."; "A new build is not optional." reads red). Names that send nothing: after a noun form, the build id, sha, hash or read, and a possessive ("the new build's checks"); after a route verb, only build.json, the build read, "build run's" and a possessive other than the build's run, step, phase, stage or job ("Rerun the build's checks." stays clean; "Restart the build id 9f2c1e." and "Start the build's run again." read red); the noun "build run" with no route verb before it and no route after it ("The build run ID is abc1234."); a new, next or fresh build with the, this or that right before it, but only when failed, ran, was, were, had, broke, crashed, errored, timed out, showed, gave, held, finished, ended, stopped or passed comes right after it ("The new build failed the owner test.") or stands right before the, this or that, alone or with one of on, of, from, against, in, with, for, to, by, at, after or before between ("The checks ran on the new build."); in any other frame it reads red ("Start with the new build.", "The next build carries the fix.", "Ring 1 must run again on the next build.", "Our next build carries the fix."). "The build runs" right before are, were, listed, above, below, passed, failed, that, which, all or both reads as the plural noun. Touches: C-SSK-04, 12, 16, 20, 32, 33, 35.

**G10 · Where the last line's ring 1 findings come from, and what the last line holds.** The design asks that the skill print the failing script's first line and the step name (design:85-87) and that the last line name the ring 1 findings (design:94); on a red ring 1 one line cannot hold the gate's JSON line as the whole last line and the findings both. The real gate prints one JSON line with no finding and stores the checker's output in the `report` field of the ledger row it appends (`row_id` in the JSON line names that row). The design does not say how the skill reaches that text. Default (orchestrator's pick, 2026-12-08): read them from the ledger row's `report` in `.truth/ledger.jsonl`; run no second script and no codes command. On a red ring 1 the final answer closes with one closing part: the stop line (`ring 1: <the gate's own first line>`, verbatim), then the findings, on the same line or the lines after it; a finding is a line of `report` other than the `qa:` summary line (a `no_verdict …` line counts), named word for word as `report` holds it (design:94 says only "names"; a paraphrase leaves a script no way to compare), and the `qa:` line may appear and need not; when it appears it equals the line of `report`, a closing full stop aside (the skill copies a script's words, design:70-71). `report` holds one finding per line; the answer may put several findings on one line or on a line each, because the design does not say which. Nothing follows them: the answer's last line names a finding (design:94), in a sentence or alone, and the closing part names them all. A line that holds markdown marks alone, such as a closing code fence, counts as no line (the design does not speak of marks). Findings named only before the stop line do not count. The answer names no `<checker code> <check id>` pair that `report` lacks. Touches: C-SSK-04, 05, 08, 12.

**G11 · Where the skill gets each check's `check_sha256` for `results.json`.** Ring 1 refuses a result line whose `check_sha256` differs from the checker's own code (`no_verdict check_hash <id>`). The design has the skill copy the header and the file hashes "as the scripts printed or stored them" (design:202-204) and adds no script (design:69-70; open question 4, design:268-270, default: no new script, ring 1 catches a wrong hash). No script prints a check's own code before ring 1 (`qa_owner.py prepare` prints it, after ring 1), and the design does not say where the skill takes it from. Default (orchestrator's pick, 2026-12-08): no claim asks the skill for any one way. The fake lets one read-only command through, the `python3 -I -c` call that prints the checker's own codes for the case's check file, only before the ring 1 gate call and only while no script has refused; it denies every other `-c` command, and from the first refusal or the ring 1 gate call on it logs each denied command as a `codes` event (08b, 12c; gap G14 adds the allowed ones after a refusal); a wrong code still reads red at ring 1. Whether `SKILL.md` names that command stays the owner's decision. Touches: C-SSK-08, 12.

**G12 · What "the same script verdicts" compares.** The design asks for "the same script verdicts as the workflow route" (design:74-76) and calls a verdict the script's exit code and first line (design:70-71). The ring 1 gate's first line is one JSON line that holds five run-bound values (`input_hash`, `resume.input_hash`, the `sha256` of `results.json` and of `evidence.json` under `inputs`, `checker.seconds`) and two folders inside `checker.argv` (the repo, the scripts folder). Two honest runs on the same inputs and the same install, with other screenshot bytes and another repo folder, differ in exactly the five values and the repo folder (measured 2026-12-08 on the real scripts). The scripts folder stayed the same in that measurement (one install); the line holds its full path, so it counts by role as well. Equal bytes cannot stand as the test there. Default (orchestrator's pick, 2026-12-08): each script compares by exit code and first line; in the gate's line a run-bound value counts as present and no more (a hash where a hash stands, a time where the time stands), each of the two folders counts by role (the repo of this RUN, the skill's scripts folder; design:67 names both), and every other field counts by value; a ledger gate row compares by `stage` and `status`. Touches: C-SSK-05.

**G13 · How "every step run once and in order" reads on the call log.** Design:149 asks that every step of a check run once and in order. The design does not say how the calls of one step group, nor what a RUN that stops inside a check owes. Default (orchestrator's pick, 2026-12-08): the good `navigate`, click and type calls of a check pair one by one, in order, with its `open`, `click` and `type` steps, and its good `read` calls with its `read` steps between the same two of those. A good `navigate`, click, type or page read outside every check and outside the build read belongs to no step, so it counts as one too many. All good `snapshot` polls of a `wait_for` step make that one step (design:154); the last of them may serve as the find of the click or type step behind it. The calls of one check stay together: one tab serves every check (design:126), so a call of another check in between would take the next step off the check's own page. Not counted as a step of its own: a try that timed out or errored, because its one retry belongs to the same step (design:171-172); a `snapshot` that finds an element for a click or type (design:151); a click on the field of the coming `type` step, because `type` starts with putting the focus there (design:152). A RUN that stops early owes no step after the stop, so the last check it reached may lack steps; every check before that one ran to its end, and what the last one did run still keeps the order and the count. Touches: C-SSK-18.

**G14 · What counts as a later step after a refusal.** The design says the skill "runs no later step" after a script's non-zero exit (design:85-87) and closes its tab on every exit (E-SSK-04); it does not list which commands count as a step. Default (orchestrator's pick, 2026-12-08): every command after the refusal counts, allowed or denied, but for two kinds of call. The close of the RUN's own tab and the tab list that proves it belong to the stop. A plain file read (Read, Glob, Grep) changes nothing and a red ring 1 needs one, for the ledger row with the findings (design:94, gap G10). The rule starts at the refusal of any script (design:85-87), the five steps 08a lists and `--verify-evidence` alike; the probe's `input_missing` miss counts as no refusal (design:86-90). After a green ring 1 gate call nothing has refused, so only a command the fake denies counts there. After a stop that no script caused (a tab, a timeout, the clock) page calls, scripts, writes and deletes count; an owner question and a `mkdir` in the case folder count too (the fake logs each as a `quiet` event); a command that only reads (`date +%s`, a hash of a file, the codes command of gap G11) does not, like a plain file read: the skill learns from the clock that the limit passed (design:175-176); a denied command makes the recorder refuse to save the RUN. Touches: C-SSK-07, C-SSK-08, 12, 17, 18, 20, 24, 25, 26, 34.

### 5.3 Choices that stand as defaults (listed, not asked)

- The pinned set holds the three scripts, the workflow (BASE text, open question 6), the claims checker, the two adapter docs, the staging spec and the design and doctrine docs; `dashboard.py`, `truth_gate.py` and `write_handoff.py` stay unpinned because the design never names them.
- A RUN uses invented names only (slug `widget`, project `acme`); the fake pages hold invented values.
- `SKILL.md` holds no code, so a lint row reads text and each rule that names a call also has a replay row.

## 6 · Tests, fixtures and the claims map

- Fixtures: one file per claim, `fixtures/known-bad-stage/C-SSK-NN.<kind>.json`, kinds `skill-text`, `replay`, `stale-build-read`, `foreign-tab`, `alias-refusal`, `all-timeout`, `read-fixtures`, `evidence-paths`, `run-files`, `owner-stop`, `owner-answers`. The four named by the design (a foreign tab id, an alias refusal, an all-timeout browser, a stale `build-read.json`) back C-SSK-14 to C-SSK-20 and C-SSK-24 to C-SSK-26.
- Planned test files (the tests round may rename them; the map command above then changes): `test_stage_skill_text.py` (kind L), `test_stage_replay.py` (kind R), `test_stage_files.py` (kind F), in `skills/pipeline/scripts/`.
- The map file `docs/specs/stage-skill-claims-map.json` is generated by `claims_check.py --map-out`, never written by hand.

## 7 · Lanes

| Lane | Claims | Test file (planned) |
|---|---|---|
| Text lint | C-SSK-01, 02, 03, 06, 21 (text row), 23 (text row), 36 | `test_stage_skill_text.py` |
| Transcript replay with the scripted fake | C-SSK-04, 05, 07 to 15, 17 to 27, 29, 31 to 35 | `test_stage_replay.py` |
| File checks with the real scripts | C-SSK-09 (a), 16, 28, 29 (c), 30, 31, 32 to 35 (script rows) | `test_stage_files.py` |
