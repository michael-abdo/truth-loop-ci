# Truth phases — spec (build step 7, second slice)

Design: `docs/design/truth-phases-design.md` (E-TRUTH-01…08). Checked by
`skills/pipeline/scripts/spec_check.py --spec <this file> --design <that file>`. Builds one script in
`skills/pipeline/scripts/`, `truth_gate.py`, with nine subcommands (four checkers, `drive`, `inputs`,
`facts`, `plan`, `adopt`); adds one optional flag, `--model`, to checker runs of `gate_phase.py`; appends
four phases (`claim`, `test`, `review`, `handoff`) to `pipeline.workflow.js`; and makes two small,
backward-compatible changes to `truth-loop.workflow.js` (R-TRUTH-12). Conventions mirror the other
checkers: standard library only, `python3 -I` from any directory, exactly one JSON object on stdout past
argument parsing, free text on stderr, exit 0 / 1 / 2, nothing written into the tree under gate except
by the two writers named below (`facts`, `adopt`). Example ids below are invented (`R-ACME-01`,
`C-ACME-01`, `model-a`); the plugin names no project, company, account or person.

Revision 3 (2026-11-14) folds in the second spec inspection (`docs/inspections/truth-phases-spec-inspection.md`
at commit 88ee471; the first report sits at commit 17c2837): verdict fail, 2 blocking findings and 17
non-blocking, tagged `(P-n)`. P-1 (a second locked case pins the `--model` refusal) → R-TRUTH-14 (the class and
both cases), R-TRUTH-09. P-2 (carry-forward matched free-text names) → R-TRUTH-06, R-TRUTH-12 change 4,
R-TRUTH-13 Pass/fail. P-3, P-4, P-16, P-18 → R-TRUTH-11 (`plan`, `adopt`). P-5 → R-TRUTH-04, R-TRUTH-05.
P-6 → R-TRUTH-02, R-TRUTH-10. P-7 → R-TRUTH-13. P-8, P-17 → open question and Non-goals. P-9, P-11 →
Non-goals. P-10 → R-TRUTH-11 step 4. P-12 → R-TRUTH-11, open question 12. P-13 → R-TRUTH-02. P-14 →
R-TRUTH-03. P-15 → R-TRUTH-07, R-TRUTH-08. P-19 → Terms, R-TRUTH-05, R-TRUTH-12.

Revision 2 (2026-11-14) folds in the first spec inspection (`docs/inspections/truth-phases-spec-inspection.md`):
verdict fail, 4 blocking findings and 16 non-blocking, tagged `(B-n)` / `(N-n)` as that report numbers them,
each with that report's default. B-1 (red counted per file) → R-TRUTH-05 step 5 and the `unattributed_claims`
finding. B-2 (a re-check finding died with its run) → R-TRUTH-06 carry-forward, R-TRUTH-07 `carried_findings`,
R-TRUTH-11 step 4, R-TRUTH-13 Pass/fail. B-3 (R-TRUTH-09 against locked tests) → R-TRUTH-14's one exception.
B-4 (`drive` printed no JSON on a usage refusal) → R-TRUTH-01, R-TRUTH-10. N-1 → R-TRUTH-12 change 3, open
question 8. N-2, N-5 → R-TRUTH-11 (`plan`, `adopt`). N-3 → R-TRUTH-11 (`review_model` required), open question 12.
N-4, N-11 → Non-goals. N-6 → R-TRUTH-06, 07, 10, 12. N-7, N-13 → R-TRUTH-02. N-8 → R-TRUTH-01. N-9, N-10 →
R-TRUTH-03. N-11 → also R-TRUTH-05 step 3. N-12 → R-TRUTH-05, R-TRUTH-08. N-14 → R-TRUTH-09. N-15 → R-TRUTH-11,
R-TRUTH-12. N-16 → wording in R-TRUTH-01, 05, 06, 12.

## Terms
- **Root**: the adopting repo's absolute path (`--root`, the driver's `--repo`). Every other path is
  repo-relative, POSIX-spelled, with no `..` segment and no leading `/`, except `--scripts-dir` and `--protect`
  (R-TRUTH-11), which may be absolute and are skipped when they lie outside the root.
- **Map**: the generated claims map `claims_check.py --map-out` writes (`claims` object keyed by claim
  id, each with `tests` and `known_bad`; plus `hash`).
- **Facts file**: the one JSON file R-TRUTH-06 defines; it carries what the review gate needs and no
  agent writes it by hand.
- **Child**: `truth-loop.workflow.js`, called once by `pipeline.workflow.js`.
- **Fold**: trim, then case-fold (R-GATE-07's rule); two names are equal when one folded name sits
  inside the other.

## Requirements

#### R-TRUTH-01 · The script's surface and contract
Elements: E-TRUTH-01
`truth_gate.py <sub> [flags]` has nine subcommands: the checkers `claim`, `test`, `review`, `handoff`
and the helpers `drive`, `inputs`, `facts`, `plan`, `adopt`. Flags all take one value unless noted:
`--root R` (absolute directory, required everywhere), `--slug S` (R-GATE-01's slug pattern),
`--spec P`, `--claims P`, `--map P`, `--facts P`, `--handoff P`, `--fixtures P` (default
`fixtures/known-bad`), `--id-pattern RX` (optional), `--test-command CMD`, `--facts-json J`, `--branch B`,
`--scripts-dir D` and `--protect P` (both repeatable), `--timeout N`, the switches `--allow-missing`, `--resume-only`, `--force`,
and `--input P` (repeatable, checkers only, R-TRUTH-02). A subcommand takes every flag its own requirement
names, and each checker takes every flag its phase's input list needs (R-TRUTH-02's table), so it can
re-expand that list. A missing or unknown flag, or `--input` without one of those flags, is exit 2 with
`error` starting `usage:`. Stdout is one JSON object with at least `ok`, `exit` and `phase` (the
subcommand's name) for every subcommand but `drive`, whose stdout and exit stay the driver's (R-TRUTH-10);
exit 2 adds `error`, a token then `: ` then detail.
Exit 0 = the phase holds; 1 = it has findings; 2 = bad input, a missing sibling tool, or a tool that
printed no usable JSON. A checker never writes into the tree under gate (scratch folders under the
system temp folder only, and none outlives a run that exits, R-TRUTH-05); it finds `claims_check.py` and
`check_handoff.py` beside its own real path (`../../truth-telling/scripts`, `../../execute/scripts`) and
exits 2 `tool_missing` when one is absent. The script runs the existing tools with absolute paths:
`claims_check --spec` resolves a relative `source:` pin as `missing`.
Pass/fail: run `python3 -I truth_gate.py claim` with no flags, and `test` with `--input x` and no `--map`; each prints one JSON object with `"exit": 2` and an `error` that starts `usage:`, and the process exit is 2.

#### R-TRUTH-02 · Input lists come from a script, and each checker checks its own
Elements: E-TRUTH-06
`truth_gate.py inputs <phase> [flags]` prints `{"ok": true, "exit": 0, "phase": "inputs", "for": <phase>,
"inputs": [...]}`, the list sorted by code point and without duplicates. The lists, all regular readable
files inside the root:

| Phase | Input files |
|---|---|
| `claim` | `--spec`, `--claims` |
| `test` | the claim inputs; `--map`; every test file the map names (the union of every claim's `tests`); every regular file under `--fixtures`, recursively |
| `review` | the test inputs; `--facts` |
| `handoff` | the review inputs; `--handoff` |

A file that is named and absent (a map-named file too) is exit 2 `inputs_missing: <path>`. A map that is not
a JSON object with a `claims` object, or that names a path outside the root, or a present path that is not a
regular file, is exit 2 `map_invalid: <detail>`. A listed name that is a link whose target lies outside the
root is exit 2 `inputs_outside: <path>` (the driver would refuse it with no stdout). Each checker called with one or more `--input P` flags re-expands its own list
and compares it with the flags as sets; any difference is exit 2 `inputs_differ: <first differing
path>`, with no other check run. Without `--input` the comparison is skipped (a person running the
checker alone). The re-expansion runs before any other read, so an absent facts file given with `--input`
is `inputs_missing` (exit 2), never `facts_missing`. A caller cannot shorten a list by hand: through
`drive` (R-TRUTH-10) the list that reaches the driver is the script's, the workflow runs the driver
through nothing else, and a checker handed another list refuses.
Pass/fail: call `gate_phase.py` with the `test` checker and every `--input` the `inputs` subcommand printed except one test file; the checker exits 2 with `inputs_differ` naming that file, and the driver writes one `fail` row.

#### R-TRUTH-03 · Claim gate
Elements: E-TRUTH-02
`truth_gate.py claim --root R --spec S --claims C [--id-pattern RX] [--input P ...]` makes an empty scratch
folder and runs `claims_check.py --root R --claims <abs C> --tests <empty folder> --no-fixtures --spec <abs S>
[--id-pattern RX]`, so no
finding about fixtures can arise (`orphan_claims` lists every claim and is ignored). It parses the JSON. Exit 2 from `claims_check`, output that
is not one JSON object, or a `findings` object lacking any of the four keys below is exit 2
`claims_check_failed: <detail>`. Otherwise exit 0 exactly when `uncovered_requirements` (list),
`unknown_covers` (object), `claims_without_covers` (object) and `unpinned_spec` (list) are all empty
and no `source_drift` entry names a path that resolves to `--spec` (a pin resolves against the claims doc's folder); such entries form the fifth finding,
`spec_drift` (as printed), since a claims doc pinned to an older spec has no claim for what changed. Else
exit 1. Stdout holds `ok`, `exit`, `phase` and `findings` with the four keys above (each as `claims_check`
printed it, so a failed row names the requirement ids) plus `spec_drift` when non-empty. No other
`claims_check` finding (orphans, duplicate ids, drift of other pins) fails this row; the test gate sees them
(R-TRUTH-04).
Pass/fail: delete one `Covers:` line from the claims doc of a scratch repo whose spec holds `R-ACME-01`; the claim checker exits 1 and `findings.uncovered_requirements` lists `R-ACME-01`; edit that spec after the claims doc, kept in a subfolder, pinned it, and the checker exits 1 with `findings.spec_drift`.

#### R-TRUTH-04 · Test gate, part one: the claim ↔ test map
Elements: E-TRUTH-03
`truth_gate.py test --root R --claims C --map M --fixtures F [--id-pattern RX] --test-command CMD
[--input P ...]` first reads the map (R-TRUTH-02's errors apply). It runs `claims_check.py --root R
--claims <abs C> --tests <abs file> (once per test file the map names, in sorted order) --fixtures <abs F>
[--id-pattern RX] --map-out <scratch>/map.json` without `--spec`, so its output keeps today's bytes. Exit 2
passes through as `claims_check_failed`. The row carries a finding for each non-empty one of:
`orphan_claims`, `orphan_tests`, `unknown_ids`, `missing_known_bad`, `duplicate_ids`, `malformed_ids`,
`source_drift`, `malformed_pins` (copied as printed); `map_stale` when the regenerated map's `hash`
differs from the committed map's `hash`; and `unmapped_test_files` and `unattributed_claims` (R-TRUTH-05). The `known_bad` of a
claim is the fixture file `claims_check` assigns to that claim id (name starts with the id, then end of
name or one of `. _ -`), the same rule `check_handoff.py` applies. Part two (R-TRUTH-05) runs even when
part one has findings, so one report holds both; the exit is 0 only when both parts are clean.
Pass/fail: remove the citation of `C-ACME-01` from its only test file in a scratch repo; the test checker exits 1 and `findings.orphan_claims` lists `C-ACME-01`.

#### R-TRUTH-05 · Test gate, part two: red today, measured in a scratch copy
Elements: E-TRUTH-03
The proof never takes an id from an agent. Steps, in this order:
1. **Runner.** Split `--test-command` with shell word rules (comments dropped); drop words starting
   `--basetemp` and every `--quiet` word and every word of `-` then only `q`s. The first words must be `pytest`, `py.test`, or
   `python`/`python3` followed by `-m pytest`; anything else is exit 2 `unsupported_runner: <word>`.
2. **Scratch copy.** Copy every tracked file and every untracked file git does not ignore in the root
   (regular files, and links only when they resolve inside the root; never `.git` or `.truth`) into a new
   folder under the system temp folder, keeping paths. A root that is not a git work tree is exit 2
   `not_a_repo`. No scratch folder outlives a run that exits; one the driver kills at its timeout may
   remain, and nothing reads it.
3. **Collect.** In the copy, run the command plus `--rootdir <copy root> --collect-only -q -p
   no:cacheprovider` with `PYTHONDONTWRITEBYTECODE=1`. The ids are the stdout lines matching `^\S+::\S`, in
   order, without duplicates. A non-zero collect exit is the finding `collect_failed`; no id is
   `no_tests_collected`.
4. **Run.** In the copy, run the command plus `--rootdir <copy root> --tb=no -rfE -q -p no:cacheprovider`.
   `failing` is the list of collected ids matched by a stdout line starting `FAILED ` or `ERROR ` (the
   longest id that equals the rest of the line or prefixes it before ` - `). A run exit other than 0 or 1
   is the finding `run_failed`.
5. **Compare, per claim.** A failing id *cites* a claim when the claim id appears in the id after its file
   part (any letter case, `-` or `_` between its parts), or when the docstring of the test
   function the id names, found by parsing the file in the copy, holds the tag `@claim <id>`. The match is of the whole id: no letter or digit may stand on either side of it (`C-ACME-1` does not cite inside `C_ACME_10`). A claim is
   *red* when at least one failing id cites it and has one of the claim's mapped test files as its file
   part. A file shared by two claims therefore makes only the claim whose test failed red. A claim that no
   collected id cites is listed in `unattributed_claims`, a finding that fails the row (never red through its file); every other claim
   that is not red is listed in `no_red_test`. Each collected id whose file part is not in the map's file
   set adds its file to `unmapped_test_files`.

"Red today" compares the tests with the code as it stands in the tree under gate: no earlier record is
read. The failing ids in the handoff come from the child's own run (R-TRUTH-12); the handoff gate runs steps
1 to 4 again and compares (R-TRUTH-08). Stdout keeps `findings` and `counts` (`collected`, `failing`) before the
two id lists, each list cut at its first 50 ids with a `…[+N]` marker, so the 65,536-byte report cap
(R-GATE-03) cannot hide the findings. A claim whose tests already pass has no red test, so the row
fails: such a test cannot say no (I3). In this slice red today stands for the fixture proof (Non-goals).
Pass/fail: replace a known-bad fixture in a scratch repo with a file its test accepts, so the test passes; the test checker exits 1 and `findings.no_red_test` lists that claim id, while `git status --porcelain` in the repo reads the same before and after. In a scratch repo whose one test file holds a failing test named for `C-ACME-01` and a passing test named for `C-ACME-02`, `no_red_test` lists `C-ACME-02` alone, and a repo whose only fault is one claim no test id cites exits 1 with that claim in `findings.unattributed_claims`.

#### R-TRUTH-06 · The review-facts file and its writer
Elements: E-TRUTH-04, E-TRUTH-07
The file lives at the repo-relative `--facts` path (the workflow default is
`docs/specs/<slug>-review-facts.json`). It is one UTF-8 JSON object, written by
`truth_gate.py facts --root R --facts P --slug S --claims C --map M --facts-json J`, where `J` is one JSON
object the child builds from its structured answers (shell-quoted as one word). Keys of the file:

| Key | Value |
|---|---|
| `schema` | `"truth-review-facts/1"` |
| `slug` | the `--slug` |
| `models` | `claims`, `tests`, `review`, `recheck`: non-empty single-line strings; `equivalents`: such a string or `null` |
| `recheck` | `changed` (bool), `entries` (count), `contradicts`, `invented`, `toothless` (lists of claim names) |
| `equivalents` | `{"checked": n, "survivors": [names]}` or `null` (judge not run) |
| `independence_ok` | the child's own flag, recorded and not trusted |
| `bound` | `claims`: sha256 (hex) of the claims doc; `tests`: path to sha256 of each test file the map names; both read from disk at write time |
| `carried` | `contradicts`, `toothless`, `survivors`: lists of names carried from an earlier run |

`J` holds `models`, `independence_ok`, `recheck` (`changed` and the raw `entries`, each with `claim`,
`verdict` in `SUPPORTED|INVENTED|CONTRADICTS` and `test_can_say_no`) and `equivalents` (`checked` and
the raw `survivors`, each with a `mutant` name, or `null`); the script derives the three lists and the
counts, so no agent chooses a list. **Carry-forward:** the writer first reads the facts file already at
`--facts` (the one an earlier run left on the branch; absent means nothing to carry). From it, each
`recheck.contradicts` and `recheck.toothless` name, each `equivalents.survivors` name, and its own earlier
`carried` names go into `carried`, with two exceptions: (1) the name equals a claim id that `--map` no longer lists; (2) the new `J` judged it
again, i.e. `recheck.entries` holds an entry whose `claim` string equals the name (for survivors:
`equivalents` is not `null`). A name is an entry's `claim` string, compared exactly, with no case fold; one
like `C-ACME-09 e15` or `claims §0.4` equals no claim id, so only (2) drops it. R-TRUTH-12 change 4 hands
every carried name to the re-check, so a finding the reviewer never touches is judged again, not kept for
ever. A later run that leaves the claims doc alone therefore cannot lose a finding
it did not judge again. The writer validates `J` (a bad shape is exit 2 `facts_invalid: <key>`), writes the
canonical form (sorted keys, two-space indent, one trailing newline), leaves no reader a partial file, and
prints `{"ok": true, "exit": 0, "phase": "facts", "path": P, "contradicts": [...], "invented": [...],
"toothless": [...], "survivors": [...]}`, the derived lists echoed so the child can compare them with its
own. The child runs it (R-TRUTH-12); the review checker re-validates the same shape and never trusts a
derived list it could recompute.
Pass/fail: run `facts` with a `J` whose entry has `"verdict": "MAYBE"`; the exit is 2 with `facts_invalid`, and no file exists at `--facts`. With a facts file on disk whose `recheck.contradicts` lists `C-ACME-09 e15` and `claims §0.4`, run `facts` with a `J` whose only entry is `SUPPORTED` for `C-ACME-09 e16`: the new `carried.contradicts` lists both names; with a `SUPPORTED` entry named `C-ACME-09 e15` instead, only `claims §0.4` stays.

#### R-TRUTH-07 · Review gate: three models, a second judge, no survivors
Elements: E-TRUTH-04, E-TRUTH-07
`truth_gate.py review --root R --facts P --claims C --map M [--input ...]` reads the facts file (absent or
unreadable: exit 1 with finding `facts_missing`; invalid shape: exit 1 with `facts_invalid`). The claims doc
or a map-named test file whose sha256 differs from `bound`, or is missing from it (a `bound` file the map no
longer names counts too), is the finding `facts_stale` (the paths are listed). The reviewer name splits
at `+` into parts (a two-lane review names both). Findings, each a token with the names that caused it:
- `review_equals_claims`, `review_equals_tests`: a reviewer part equals the claims or tests author (Fold);
- `recheck_equals_review`, `recheck_equals_tests`: the re-check model equals a reviewer part or the
  tests author (it may equal the claims author, the child's first choice);
- `judge_equals_review`, `judge_equals_tests`: the same two tests for `models.equivalents`, when set;
- `judge_missing`: `equivalents` is `null`;
- `recheck_contradicts`: `recheck.contradicts` is non-empty (the claim names are listed);
- `recheck_toothless`: `recheck.toothless` is non-empty (turns the child's `independence_ok` false today);
- `judge_survivors`: `equivalents.survivors` is non-empty (the mutants are listed);
- `carried_findings`: any list in `carried` is non-empty (the three lists are printed): a finding from an earlier run that this run did not judge again.
Exit 0 only with no finding. `recheck.invented` never fails the row; it is an owner decision and travels
in the report. Stdout order is `ok`, `exit`, `phase`, `models` (all five names), then `findings`, then
`invented`, so the ledger row's report text carries the three authoring models and the re-check model
before anything long; `ledger.py log` shows on its own that the models differ, or which row they did not.
Pass/fail: write a facts file whose `models.review` is `model-a` and `models.tests` is `model-a`; the review checker exits 1 with `findings.review_equals_tests` and both names printed in `models`; a facts file with `carried.contradicts` naming `C-ACME-09` fails with `carried_findings`, and one written before a claims-doc byte changed fails with `facts_stale`.

#### R-TRUTH-08 · Handoff gate: written by script, readable, fixtures locked, ids measured
Elements: E-TRUTH-05, E-TRUTH-03
`truth_gate.py handoff --root R --handoff H --facts P --map M --claims C --test-command CMD
[--input ...]` runs `check_handoff.py --root R <H>` and requires, in this order (all findings are
collected, none stops the others except exit 2 from `check_handoff`, which is exit 2
`check_handoff_failed`):
- `check_handoff` exits 0 with `"ok": true`, `claims_map` `"ok"` and `fixtures` `"ok"`; a handoff with
  `"fixtures": "unlocked"`, or without `"version": 2`, is the finding `handoff_unlocked`; any other
  `check_handoff` finding is `handoff_changed` with its lists;
- `claims_path` equals `--claims` and `claims_map.path` equals `--map` (else `handoff_paths`);
- `test_command` equals `--test-command` after trim (else `test_command_mismatch`);
- `authored_by.claims`, `.tests`, `.review` equal the facts file's `models` of the same names after trim
  (else `authored_by_mismatch`, naming both values);
- the scratch measurement of R-TRUTH-05 (steps 1 to 4, fresh) gives a collected set equal to
  `test_ids` and a failing set equal to `baseline.failing` (else `ids_differ`, with `only_in_handoff` and
  `only_in_run` lists, each cut at 50). The measurement's own exit 2 tokens (`unsupported_runner`,
  `not_a_repo`) are this checker's exit 2 with that token; `collect_failed`, `no_tests_collected` and `run_failed` are findings of the handoff row.
Exit 0 only with no finding. The ids and hashes in the file stay the script's: the checker only
compares them.
Pass/fail: change one byte of a locked known-bad fixture after the handoff was written; the handoff checker exits 1 with `findings.handoff_changed` naming that fixture path.

#### R-TRUTH-09 · The driver takes `--model` on checker rows
Elements: E-TRUTH-07
`gate_phase.py` accepts `--model M` (at most once) in checker mode. M is stripped, must not be empty and
must not hold a line break (a usage refusal otherwise); it becomes the gate row's `model`, through the
`--model` flag `ledger.py gate` already has. The row's `status` still comes from the checker's exit code
alone (R-GATE-03). In checker mode `--independent-of`, `--status`, `--report-file` and the two
`--expect-input-*` flags stay refused, and no same-model refusal applies: the I2 refusal of R-GATE-07
stays on `--inspection` rows. `--inspection` still requires `--model`; `--resume-only` still refuses it. A
checker run without `--model` writes a row with a blank `model`, as today. The driver's JSON gains no key.
This amends R-GATE-01's refusal (i), "a flag of another mode", only for `--model` in checker mode;
R-TRUTH-14 names the locked cases that pin the old refusal.
Pass/fail: run `gate_phase.py ... --stage review --model acme-m1 -- python3 -c pass`, then `ledger.py --repo R log`; the review row shows `acme-m1` in its model column, a second run on the same inputs with `--force` and without `--model` writes a row whose model column reads blank, and `--resume-only --model x` exits 2 with no row.

#### R-TRUTH-10 · `drive`: one command per phase, the list never in an agent's hands
Elements: E-TRUTH-06, E-TRUTH-07, E-TRUTH-01
`truth_gate.py drive <phase> [--resume-only] [--force] [--timeout N] --root R --slug S --facts P --map M
<phase flags>` (it takes `--facts` and `--map` for every phase as its own, for the model and the staleness
check, and forwards to the checker only the flags that checker's requirement and input list name) expands the phase's inputs (R-TRUTH-02) and runs the driver with exactly them, `--repo R`, `--stage
<phase>`, and in checker mode `-- python3 -I <absolute path of truth_gate.py> <phase flags> --input ...` (the same
list again, for R-TRUTH-02's comparison). `--timeout` defaults to 1200 seconds for `test` and `handoff`,
600 for the others, and is not passed with `--resume-only`. In checker mode it adds `--model M` for the
phases whose facts name an author: `claim` takes `models.claims`, `test` takes `models.tests`, `review`
takes `models.review`, `handoff` none; M comes from the facts file and is omitted when the file is absent,
invalid or stale (its `bound` hashes differ from the bytes on disk; the review checker fails such a file
itself). `drive` checks each value it hands the driver (the slug against R-GATE-01's pattern, `--timeout` a
positive integer) and answers a bad one itself: one object with `ok: false`, `exit: 2`, `phase: "drive"` and
`error` starting `usage:`, exit 2; no driver usage refusal, which prints nothing, reaches a relay. Otherwise
the driver's stdout and exit code pass through unchanged, so a relay agent reports the driver's JSON as
today. When an input is missing or the map is invalid, `drive` runs no driver and prints one object with
`ok: false`, `exit: 2`, `phase: "drive"`, `slug`, `stage` (the phase), `mode` (`checker` or `resume-only`)
and `error` (`inputs_missing: ...` or `map_invalid: ...`), and exits 2. `drive` writes no file itself; rows
come from the driver and the ledger.
Pass/fail: with the test files absent, `drive test --resume-only` exits 2 with `error` starting `inputs_missing:` and `.truth/ledger.jsonl` keeps its byte length; `drive test --timeout 0` prints one object with `phase: "drive"` and `error` starting `usage:`.

#### R-TRUTH-11 · The four phases in `pipeline.workflow.js`
Elements: E-TRUTH-01, E-TRUTH-06
New optional arg `truth`, an object. Absent, the workflow is byte-for-byte today's: same phases, same
result keys, no new agent. Present, its keys are `target`, `claims_path`, `test_command`, `scripts_dir`
(the truth-telling scripts folder, the child's `scripts_dir`) and `review_model`, all required non-empty
strings (the child's own model menu could pick a re-check model that equals a reviewer or the tests author,
so the review model is named, and the workflow throws before any agent runs when it folds equal to a model of
the child's author menu: its `author_models` arg when given, else its built-in menu), and the optional `map_path`, `handoff_path`, `facts_path` (defaults
`docs/specs/<slug>-claims-map.json`, `...-handoff.json`, `...-review-facts.json`), `fixtures_dir` (default
`fixtures/known-bad`), `id_pattern`, `context_paths` (list), `constraints`. Before any agent runs the
workflow throws when `truth` is not a plain object; a required key is missing or blank; `spec` or any of
the five paths (`claims_path`, `map_path`, `handoff_path`, `facts_path`, `fixtures_dir`) is absolute, has a
`..` segment, or is not repo-relative; `test_command` holds a line break; or two of `spec`,
`claims_path`, `map_path`, `handoff_path`, `facts_path` collapse to one path (names only, R-GATE-10's
collapse). After the dashboard phase passes (or reads `not_run`), the workflow runs the commands below,
one mechanical relay agent per command, with the relay text of the Spec-box phases. A `plan` or `adopt`
answer is void unless it is a JSON object whose `phase` names that subcommand and whose `exit` equals
`process_exit` and which holds every key the relay text lists for that subcommand (a `plan` answer without
`branch`, `head`, `child_slug` and `claims_model` reads void); a `drive` answer is checked by `slug`, `stage`
and `mode` as in R-GATE-09, or, when its `phase` is `"drive"` (its own refusal, R-TRUTH-10), by `exit`:
1. `drive claim|test|review|handoff --resume-only` in order, stopping at the first that is not a hit;
   `inputs_missing` and `map_invalid` count as a miss, any other exit 2 or a void answer ends the run.
   A hit becomes a kept phase entry. The result holds one entry per phase: the last answer for it.
2. All four hit: the run returns with `stopped_at: null`, no child call, no `plan`.
3. Otherwise `plan --root R --slug S --facts P`, which prints `branch`, `head`, `child_slug` and
   `claims_model` (the facts file's `models.claims`, or `null` when the file is absent or invalid). `child_slug` is `<slug>-<n>`, the smallest positive `n` for which no branch
   `truth/<slug>-<n>-{claims,tests,review}` and no folder `<root>/.claude/worktrees/truth-<slug>-<n>-{claims,tests,review}`
   exists; a detached HEAD, or a modified tracked file outside `.truth/` (the ledger changes on every row), is exit 2
   (`detached_head`, `tree_not_clean`), which ends the run with `stopped_at: 'claim'`: the name of the first
   phase, even when step 1 found `claim` a hit, since no phase was gated; the kept `claim` entry then
   carries `plan_failed: <token>`. `.truth/` and the spec-inspection report (`docs/inspections/<slug>-spec-inspection.md`,
   rewritten by the phase just before) are ignored. A root that is not the work tree's top level is exit 2
   `not_top_level`, since the child joins repo-relative paths to worktrees of the whole repo.
4. One child call with `workflow('truth-telling-loop', childArgs)`; `childArgs` holds `target`, `repo`,
   `slug` (= `child_slug`), `base` (= `head`), `claims_path`, `spec_path`, `scripts_dir`, `map_path`,
   `handoff_path`, `facts_path`, `fixtures_dir`, `id_pattern`, `review_model`, `context_paths`,
   `constraints`, `gate_scripts_dir` (this folder), `test_command` and `test_hint` naming it and saying the tests must collect without error on today's code. When the
   first miss was `claim`, or `claims_model` is null, the child starts at claims. When `claim` hit and a
   later phase missed, the child resumes at tests with `claims_branch` = `branch`, `claims_sha` = `head`
   and `claims_model` = the plan's. The child's facts writer carries earlier findings forward
   (R-TRUTH-06), so a resumed run cannot drop a finding it did not judge again.
5. `adopt --root R --branch truth/<child_slug>-review --scripts-dir <truth.scripts_dir> --scripts-dir <gate_scripts_dir> --protect <spec> ...`
   (`--protect` once for the spec and once for each design doc the Spec-box phase read; R-TRUTH-13 states the failure and throw cases).
6. All four phases through `drive` in checker mode, in order, no `--force`; the driver's own resume
   skips a phase whose bytes did not move. Each answer becomes a phase entry; the first non-zero exit
   ends the run (R-TRUTH-13).
`adopt --root R --branch B [--scripts-dir D ...] [--protect P ...] [--allow-missing]` fast-forwards the checked-out feature
branch to the named branch (`git merge --ff-only`) and nothing else: no merge commit, no other branch, no
push. It ignores changes under `.truth/` and the spec-inspection report, and exits 2 `tree_not_clean` for any other modified tracked file,
`not_fast_forward`, `branch_missing`, or `scripts_changed` when the fast-forward would change a file under
a `--scripts-dir` folder or under the folder of any tool a checker runs (`../../truth-telling/scripts` and
`../../execute/scripts` beside the script's real path, and its own folder), since the gates run those scripts
in that tree, and `spec_changed` when it would change a `--protect` file: a child edit to the spec would
reach the truth gates after the Spec-box gates read other bytes. With `--allow-missing`, a
missing branch is exit 0 with `"adopted": false`.
The result gains `child_slug`, `child_ran` (bool) and `child_error` (string or `null`).
Pass/fail: run the workflow under the stub harness of `test_gate_phase_workflow.py` with `truth` present and every `--resume-only` answer a hit; the run makes no `workflow` call, its result has `stopped_at: null`, and the prompts hold no `plan` command; with `truth.review_model` absent the run throws before any agent runs. In a scratch repo, `adopt` of a branch that edits a file under the given `--scripts-dir` exits 2 `scripts_changed`, and a run whose only modified tracked file lies under `.truth/` passes `plan`.

#### R-TRUTH-12 · The child writes the facts before it throws, and names who answered
Elements: E-TRUTH-04, E-TRUTH-08
Four additive changes to `truth-loop.workflow.js`; with no `gate_scripts_dir` arg changes 1 and 4 do not
apply (change 2 always applies, change 3 only with `test_command`), and every result key it prints stays,
with the values below corrected.
1. **Facts before the throws.** With `gate_scripts_dir` set, `facts_path` is required, and the child runs the
   facts writer (R-TRUTH-06) in the review worktree (its own slug goes into the file), then commits the file on the review
   branch ("docs: review facts for <slug>"), at two points: right after the re-check answers and before
   the `CONTRADICTS` throw (with `equivalents` null), and right after the equivalents judge answers and
   before the survivors throw (full). The later write replaces the earlier. If the writer fails, or the lists it echoes differ from the
   child's own, the child throws `facts: <detail>` before it evaluates the other throws, and no commit
   holds a file the child did not check. The `J` object comes from the structured answers the workflow
   already holds; no prompt asks an agent to write the file.
2. **The model that answered.** The re-check and the judge fall back from `recheckModel` to
   `recheckAlt` when the first returns nothing. Today the result still prints `claims_recheck.model` and
   the log line with the first choice. The child records `recheckUsed` and `equivUsed`, the model that
   returned the answer, in the facts, in `claims_recheck.model`, in a new `equivalents_judge.model`, and in
   the log lines.
3. **The test command.** With the arg `test_command` given, the child collects, runs and writes the
   handoff with that exact command, so `test_command_mismatch` (R-TRUTH-08) cannot arise from the child's
   own choice; without it the child behaves as today.
4. **Carried names judged again.** With `gate_scripts_dir` set, the child reads the facts file already at
   `facts_path` and hands every name in its `recheck.contradicts`, `recheck.toothless` and `carried.*` lists
   to the re-check as an entry to judge again, also when the diff prints nothing (the re-check then runs on
   those names alone).
Pass/fail: run the child under a stub in which the first re-check model returns nothing and the alternate answers with a `CONTRADICTS` entry; the run throws, and the facts file on the review branch lists the alternate's name in `models.recheck` and the entry in `recheck.contradicts`; a child run given `test_command` writes a handoff whose `test_command` equals it byte for byte.

#### R-TRUTH-13 · The first failing phase ends the run
Elements: E-TRUTH-08
In step 6 of R-TRUTH-11 the first phase whose `drive` exit is not 0 ends the run: the result names it in
`stopped_at`, and no later phase writes a row or runs a command. Exit 1 (a fail row), exit 2 (a driver
refusal or `inputs_missing`), and a void answer (no JSON, `exit` different from `process_exit`, or a
`slug`/`stage`/`mode` that does not match the command, except `drive`'s own refusal) all do; a void answer gives the phase entry the
error `no_driver_answer`. A failed `adopt` ends the run with `stopped_at: 'claim'` and the phase entry
`adopt_failed: <token>`: nothing was gated.
A throw from the child is caught. `child_error` is its message cut at 2000 characters, the phase
loop still runs, in the same order, with `adopt --allow-missing` first, so a missing review branch
(a throw before review) is not an error by itself. That loop is the post-throw probe: the first phase
that does not pass names `stopped_at`, a missing file counts as not passing, and every earlier pass stays
as a ledger row. A finding the child's throw hid is not lost: the facts writer carried it forward
(R-TRUTH-06), so the review row fails on `carried_findings` (R-TRUTH-07). If all four pass after a throw, `stopped_at` is `null` and `child_error` stays set: the
checkers decide, not the child. Only a bad argument throws out of the workflow, before any agent runs.
The next run resumes at the failed phase: the ledger holds the earlier passes on the bytes now on disk.
Pass/fail: run the workflow under the stub harness with a driver stub that answers `fail` for `test`; the result has `stopped_at: 'test'`, the prompts hold a `drive claim` command and a `drive test` command and no `drive review` command, and a child stub that throws leaves `child_error` set while the same probe order holds. Five-step case: (1) run N's stub re-check rules `C-ACME-09 e15` and `claims §0.4` CONTRADICTS; the child writes the facts and throws; (2) the probe's `adopt --allow-missing` fast-forwards and stops at `test`; (3) run N+1 resumes at tests, its reviewer leaves the claims doc alone, the diff prints nothing, and its re-check prompt still holds both names; (4) the stub answers with no entry for them, so the new facts read `recheck.contradicts: []` and `carried.contradicts` lists both; (5) `claim` (a skip) and `test` pass, `review` fails with `carried_findings`, the prompts hold no `drive handoff` command, and `stopped_at` is `'review'`.

#### R-TRUTH-14 · The existing tools keep their bytes, and the plugin stays agnostic
Elements: E-TRUTH-01
`claims_check.py`, `write_handoff.py` and `check_handoff.py` are not edited by this slice: the checkers
call them and read their output. The built files add no company, repo, account, person, cloud account or
absolute machine path to the plugin tree, and `agnostic_check.py` over the plugin root exits 0 with the
repo's deny list. Every test file that exists before the build still passes, with one class of exception: every locked case
that expects a usage refusal for `--model` in checker mode, which R-TRUTH-09 removes. A search of `skills/`
and `fixtures/` (every JSON fixture case with `--model` before `--` and neither `--inspection` nor
`--resume-only`; every `--model` in the test files, all other uses being inspection or resume-only runs or
`ledger.py gate` rows) finds two: `4i_checker_with_model` in `skills/pipeline/scripts/test_gate_phase_r4_cli.py`
(`fixtures/known-bad/C-GATE-01.cli.json`) and `s_checker_mode_with_model` in
`skills/pipeline/scripts/test_gate_phase_refuse_input.py` (`fixtures/known-bad/C-GATE-01.refuse-input.json`).
The gate-phase test author re-pins both in a retire commit before the build, to "checker mode with
`--model x` writes a row whose `model` reads `x`", with every list that copies them: the `checker --model`
element of the `("4i", "usage")` entry of `CLAIM_LIST` in the r4 test, and the (s) and (4i) text of C-GATE-01
(`docs/specs/gate-phase-claims.md`). `4i_resume_only_with_model`, C-GATE-01 (r5) and C-GATE-27's resume-only
case stay refusals. This spec does not edit the gate-phase spec or claims.
Pass/fail: `sha256sum` of the three tools before and after the build lists the same hashes, and `nice -n 19 python3 -I skills/pipeline/scripts/agnostic_check.py --root . --deny <deny list>` exits 0; after the build and the retire commit every test file passes, both named cases assert that `model` reads `x`, and `4i_resume_only_with_model` still asserts exit 2.

## Non-goals
- Everything after the handoff: build, infra-proof, codebase, staging, owner test, demo, trail.
- The tier knob: every run starts all four phases.
- Design sign-off, the trail lint, and turning review findings into ledger `item` rows (the facts
  file holds them for now).
- Running the stages inside `pipeline.workflow.js`, a `stop_after` argument on the child, or lane
  arguments (`test_units`, `units_runner`, `units_test_files`) through the pipeline; a lane run uses the
  child alone.
- Changing the output of `claims_check`, `write_handoff` or `check_handoff`.
- Running tests other than a pytest-shaped runner (R-TRUTH-05 step 1): any other runner is exit 2.
- A slug whose tests already pass: the code under test is no input, so after a build the four rows resume
  as hits until a test input changes, and then `test` fails with `no_red_test` for every claim; the build
  slice decides which commit "red today" reads.
- Proving that a known-bad fixture turns its test red: before a build every test of a missing module reads
  red whatever its fixture holds, so red today stands for that proof here; a fixture-swap run (each red
  claim's ids rerun with its fixture replaced by a sample the test accepts) joins with the build slice.
- Which checker wrote a resumable pass row: resume on a truth stage takes a `pass` row on the same bytes from
  any checker (R-GATE-02 compares bytes alone, outside `--inspection`); slice 1's resume-identity non-goal.
- Tests that read the repo's own git state or an ignored file: the scratch copy has no `.git` and no
  ignored file (R-TRUTH-05), so such a test is outside the proof.
- Judging whether a test asserts its claim. That stays with the reviewer and the second judge.

## Open questions
Each default states what the build does until the owner decides. Choices where the design left a gap are
marked **gap**.
- Where do the gates read the bytes? **Default:** after the child, `adopt` fast-forwards the feature
  branch to the review branch and the driver runs on that tree (the design's default, R-TRUTH-11 step 5).
- Should the child get a `stop_after` argument? **Default:** no; the cost is one round.
- Should the tests author have to differ from the claims author? **Default:** no; only the reviewer,
  the re-check and the judge must differ (R-TRUTH-07).
- Does a handoff-only miss rerun the child? **Default:** it reruns the child resumed at tests.
- Where does the red-today proof run? **Default:** a scratch copy under the system temp folder.
- **gap** What is "red today" compared against? **Default:** the live code in the scratch copy; no
  stored record. The handoff gate re-measures and compares with the handoff (R-TRUTH-05, R-TRUTH-08).
- **gap** Does a claim whose tests already pass fail the test row? **Default:** yes (`no_red_test`);
  a claim that holds today needs a test that the known-bad fixture turns red, or the claim leaves.
- **gap** Does a change to `--test-command` alone (same file bytes) re-run the test phase?
  **Default:** no; resume compares bytes only (R-GATE-02). The handoff phase sees the command through the
  handoff file and the `test_command_mismatch` finding, which arises only when the command changed after
  the child wrote the handoff with the exact command it was given (R-TRUTH-12).
- **gap** Are the files a claims doc's `source:` pins name (other than the spec) inputs of the claim
  phase? **Default:** no; the claim inputs stay spec and claims doc (E-TRUTH-06's table). A drifted
  pin shows as `source_drift` in the next test run.
- **gap** What is the signature of the runtime's child-workflow call? **Default:** `workflow(name,
  args)` with the child's `meta.name`; the build confirms it against the runtime's reference before
  coding, and a failed call is a throw, hence `child_error`.
- **gap** Does a child throw force `stopped_at` when all four checkers pass? **Default:** no
  (R-TRUTH-13).
- **gap** Are `recheck_toothless` and a re-check or judge model that equals the tests author failed
  rows? **Default:** yes; the design's re-check record names a model that is neither reviewer nor test
  author, and `truth.review_model` is required and must fold unequal to the child's author menu, so the re-check
  fallback cannot land on the tests author. The child's `independence_ok` flag covers only `toothless`.
- **gap** Which timeout do the test and handoff phases get? **Default:** 1200 seconds, overridable with
  `drive --timeout`.
- **gap** Does a lane run (`test_units`) join the pipeline? **Default:** no; see Non-goals.
- **gap** Where does the spec differ from the design? **Default:** the next design revision amends E-TRUTH-06
  and E-TRUTH-08, as the gate-phase slice did. The spec starts the child at claims when `claim` hit but the
  claims model is unknown (a guessed author would hide `review_equals_claims`); step 1 of R-TRUTH-11 stops at
  the first miss, not all four; the test inputs add `--map`; `stopped_at` reads `null` when all four checkers
  pass after a throw.
