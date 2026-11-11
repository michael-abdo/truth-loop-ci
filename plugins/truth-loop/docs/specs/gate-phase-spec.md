# Gate phase driver — spec (build step 7, first slice)

Design: `docs/design/gate-phase-design.md` (E-GATE-01…06). Checked by
`skills/pipeline/scripts/spec_check.py --spec <this file> --design <that file>`. Builds one script,
`skills/pipeline/scripts/gate_phase.py`, and binds the first slice of
`skills/pipeline/scripts/pipeline.workflow.js` (phases `spec`, `spec-inspection`, `dashboard-match`).
Conventions mirror `spec_check.py` and `ledger.py`: standard library only, `python3 -I` from any
directory, one JSON object on stdout past argument parsing, free text on stderr. The driver's own exit
code means: 0 = pass or skip, 1 = fail, 2 = refusal (R-GATE-05); the checker's exit code lives in the
JSON, never in the driver's. The plugin names no project.

Revision 2 (2026-11-10) answers the 19 findings of the first spec inspection
(`docs/inspections/gate-phase-spec-inspection.md`); each requirement names the findings it closes as
`(I-n)`. Where a finding asked for a design-level choice, the choice stands here as the rule and the
open-questions section records the default taken.

## Requirements

#### R-GATE-01 · Command line and modes
Elements: E-GATE-01
`gate_phase.py --repo <dir> --slug <slug> --stage <stage> --input <path> [--input <path> …]
[--timeout <seconds>] [--force] <mode>` runs one gate for one stage. The mode is exactly one of:
`-- <checker argv…>` (checker mode, R-GATE-03/04); `--inspection …` (R-GATE-07); `--resume-only`
(R-GATE-02). `<stage>` matches `^[a-z][a-z0-9-]*(:[a-z0-9][a-z0-9._-]*)?$`, so `spec`, `dashboard-match`,
`infra:runner-a` and `tool:spec_check.py` all pass and `Spec`, `spec:` and `:x` fail (I-7). `--timeout`
accepts a positive number (int or float, as typed; default `600`). Everything after `--` is the checker's
argv, run as given, no shell. A usage refusal prints usage and one reason line on stderr, nothing on
stdout, and exits 2 (I-13): no mode or two modes; an empty checker argv; a stage that fails the pattern;
`--repo` that is not a directory; a `--timeout` that is not a positive number; `--input` whose name or
resolved target lies outside `--repo` (stderr names the path); a flag that belongs to another mode
(`--model`, `--independent-of`, `--status`, `--report-file` outside `--inspection`; `--timeout` or `--force`
with `--inspection`; anything but the common flags with `--resume-only`). Input paths follow R-GATE-10.
Pass/fail: run with `--stage Spec` (capital) and a valid checker; stderr shows usage, stdout is empty, exit 2. Run with `--stage infra:runner-a`; stdout is one JSON object. Run with `--input ../outside.md` (a file one level above `--repo`); stderr names `../outside.md`, stdout is empty, exit 2.

#### R-GATE-02 · Resume before a checker run; never before an inspection
Elements: E-GATE-03
In checker mode the driver asks the ledger the same question as `ledger.py --repo R --slug S resume
--stage ST --input …` (same answer for the same ledger and inputs) before running anything. When the
answer is `"skip": true` and `--force` is absent, the driver prints the full R-GATE-05 object with
`skipped: true`, `status: null`, `row_id: null`, `input_hash` and `inputs` filled, `resume` = the answer,
`report_bytes: null`, exits 0, runs no checker and appends no row (I-12). When the answer is `skip: false`,
or `--force` is given, the checker runs. No ledger yet (no `.truth/` in the repo) counts as `skip: false`.
Inspection mode (R-GATE-07) never consults resume: every verdict it receives becomes a row, because the
model has already spent its answer by the time the driver runs (I-1). The caller asks first through
`--resume-only`, which prints the same object with `skipped` = the resume answer's `skip`, `status: null`,
`row_id: null`, writes no row and exits 0; `--force` is not accepted with it. Resume compares the input
bytes only, never the clock, the checker argv or the checker file (I-2); a stage whose checker reads the
clock (dashboard-match, `--max-age`) must run with `--force` (R-GATE-09).
Pass/fail: record a passing gate with `ledger.py gate` on a spec, then run the driver on the same stage and inputs with a checker command that exits 1; stdout shows `"skipped": true`, `"status": null`, exit 0, the ledger line count is unchanged. Run again with `--force`; a new row appears with status `fail`. Record a passing `spec-inspection` row, then run `--inspection … --status fail` on the same bytes; a new row with status `fail` appears, exit 1. Run `--resume-only` on those bytes; `"skipped": false` (the latest row failed), no new line.

#### R-GATE-03 · Status from the exit code only
Elements: E-GATE-02
After the checker finishes, the driver appends exactly one `gate` row with `checker` = the checker's
name (R-GATE-11), `status` = `pass` when the checker exited 0 and `fail` for any other outcome (a
non-zero code including 2, a signal death, a timeout, a failure to start), `inputs` = the input set,
`report` = the checker's stdout decoded as UTF-8 with replacement, capped at 65 536 bytes with a trailing
`…[truncated N bytes]` note when longer; the first 4 096 bytes of stderr, decoded the same way, follow
after a `\n--- stderr ---\n` separator when stderr is non-empty (I-15). A checker that exits 0 with empty
stdout records `pass` and an empty report (I-9; E-GATE-04 amended to match). No command-line flag,
environment variable, config key or report field changes the status; `--force` only bypasses resume.
Pass/fail: run with checker `python3 -c "import sys; print('{}'); sys.exit(2)"`; the new row has status `fail`, the driver's JSON shows `checker.exit: 2`, the driver exits 1. Run with `python3 -c "print('{\"ok\": true, \"status\": \"pass\"}'); raise SystemExit(1)"`; status `fail`, exit 1. Run with `python3 -c "pass"`; status `pass`, report empty, exit 0.

#### R-GATE-04 · The checker runs as a sandboxed subprocess
Elements: E-GATE-04
The checker runs as a child process with the argv as given, no shell, working directory = `--repo`,
stdout and stderr captured apart, and the `--timeout` applied (I-8). The driver never imports, execs in
place or evaluates the checker. When the timeout passes the driver kills the child, the row's report
starts with `TIMEOUT after <n>s` where `<n>` is the `--timeout` value as typed (`1`, `1.5`, `1e0`) or
`600` for the default, and `checker.exit` is `null`. When the child cannot start for any reason (missing
file, no permission, bad executable format, a directory) the report starts with `CANNOT START: <reason>`
and `checker.exit` is `null`. Both record status `fail` and exit 1. The driver's JSON carries
`checker: {name, argv, exit, stdout_bytes, stderr_bytes, seconds}` with `seconds` = wall time to 3
decimals and `name` per R-GATE-11.
Pass/fail: run with checker `sleep 5` and `--timeout 1`; the new row's report starts with `TIMEOUT after 1s`, status `fail`, `checker.exit` is `null`, exit 1, and the run finishes in under 3 seconds. Run with checker `./no-such-file`; the report starts with `CANNOT START:`, status `fail`, exit 1.

#### R-GATE-05 · Driver JSON and exit contract
Elements: E-GATE-01, E-GATE-02
Past argument parsing the driver prints exactly one JSON object on stdout and nothing else, with exactly
these keys: `ok: bool`, `exit: int`, `slug`, `stage`, `mode: "checker"|"inspection"|"resume-only"`,
`skipped: bool`, `status: "pass"|"fail"|null`, `row_id: int|null`, `input_hash: hex|null`,
`inputs: [{"path","sha256"}]`, `checker: {…}|null`, `resume: {…}|null`, `report_bytes: int|null`
(the UTF-8 byte length of the stored report), plus `error: "<token>: <detail>"` on exit 2 only (I-11,
I-12). `ok` is true only when `skipped` is true or `status` is `pass`; a run that printed `"ok": true`
never has `status: "fail"`. Exit 0 on skip or pass; exit 1 on fail; exit 2 on a refusal, with no row
written (I-17). Refusals past argument parsing print the JSON (`ok: false`, `exit: 2`, `checker: null`,
`row_id: null`) with one of these tokens, checked in this order before anything else runs:
`input_missing` (an input path that does not exist or is not a regular file), `same_model` (R-GATE-07),
`report_unreadable` (R-GATE-07), `ledger_unwritable` (the ledger folder or files cannot be created,
opened or written; probed before resume and before any checker). `exit` in the JSON always equals the
process exit code.
Pass/fail: run the driver against a `--repo` whose `.truth/ledger.jsonl` is a directory, with checker `python3 -c "open('<an existing temp folder>/sentinel','w')"`; stdout is one JSON object with `"exit": 2`, `"checker": null`, an `"error"` starting `ledger_unwritable`, the key set equals the list above plus `error`, and no `sentinel` file exists afterwards. Run a passing checker; the key set equals the list above without `error`.

#### R-GATE-06 · Row equivalence with ledger.py
Elements: E-GATE-02, E-GATE-03
A row the driver writes equals, in every key except `id` and `at`, the row `ledger.py --repo R --slug S
gate --stage ST --checker <name> --status <s> --input … --report <text> [--model M]` writes for the same
inputs, status and report text, where `<text>` is the R-GATE-03 report (stdout plus the stderr tail and
truncation note) (I-14). The driver reaches the ledger only through `ledger.py`'s own write path, so
`resume`, `orphans`, `log` and `rebuild` read its rows without a special case; after `ledger.py rebuild`,
`ledger.py log` shows the same gate rows it showed before (I-8).
Pass/fail: write one row with the driver and one with `ledger.py gate` for the same inputs, status and report text; `python3 -c` loading both jsonl lines shows equal values for every key except `id` and `at`. Run `ledger.py rebuild`; `ledger.py log` lists both rows unchanged.

#### R-GATE-07 · Inspection rows name two models
Elements: E-GATE-05
`gate_phase.py … --inspection --model <inspector> --independent-of <author> --status pass|fail
--report-file <path>` records an I2 inspection gate without running a checker: the row's `checker` is
`inspection`, `model` is `<inspector>` as typed after trimming, and the report is the file's text (read as
UTF-8 with replacement) prefixed with one line `independent_of: <author>`. The two names compare after
trimming and case-folding; when equal the driver refuses with exit 2, `"error": "same_model: …"`, no row
(I-5; aliases of one model are the caller's duty, see open questions). An unreadable or missing report
file refuses with `report_unreadable`, no row. `--status` is the inspector's verdict as the workflow
relays it; the driver exits 1 on `fail` and 0 on `pass`, and never consults resume (R-GATE-02). The
inspection stage name, inputs and report path the workflow uses are fixed in R-GATE-09.
Pass/fail: run with `--model opus --independent-of " OPUS "` `--status pass`; stdout `"error"` starts `same_model`, exit 2, ledger line count unchanged. Run with `--model opus --independent-of fable --status fail`; a row appears with `model: "opus"`, `checker: "inspection"`, status `fail`, the report's first line `independent_of: fable`, exit 1.

#### R-GATE-08 · Read-only except the ledger
Elements: E-GATE-04
The driver creates or modifies nothing outside `<repo>/.truth/`, and inside it only what `ledger.py`
itself writes: `ledger.jsonl`, `ledger.db` (plus its SQLite journal while open) and `.gitignore` (I-10).
It writes no bytecode beside itself or beside `ledger.py` (bytecode writing off before any import). It
never touches the input files, the checker, or the report file; a checker that writes files is the
checker's own business and outside this requirement. Two runs with the same inputs and the same checker
output produce rows that differ only in `id` and `at`.
Pass/fail: hash every file under `--repo` except `.truth/`, and every file in the scripts folder, before and after two driver runs with `--force` and checker `python3 -c "print('{}')"`; both listings are identical, `.truth/` holds only `ledger.jsonl`, `ledger.db` and `.gitignore`, and the two new rows differ only in `id` and `at`.

#### R-GATE-09 · The Spec-box phases in `pipeline.workflow.js`
Elements: E-GATE-06
`skills/pipeline/scripts/pipeline.workflow.js` takes args `repo, slug, spec, design[], author_model`
(required; a missing one throws before any agent runs, I-5) and `scripts_dir` (default
`<repo>/skills/pipeline/scripts`), `inspector_model` (default `opus`), `max_age_hours` (default `24`),
`dashboard` (default `true`), `force_inspection` (default `false`). It runs three phases in order; every
ledger row goes through the driver, and the workflow holds no gate logic of its own (I-4): `spec` →
`gate_phase.py --stage spec --input <spec> --input <each design> -- python3 -I <scripts>/spec_check.py
--spec <spec> --design <each design>` (one mechanical agent); `spec-inspection` → first `--resume-only
--stage spec-inspection --input <spec> --input <each design>`; on `skipped: true` without
`force_inspection` the phase records `skipped` and spawns no inspector; otherwise a model ≠ `author_model`
(compared trimmed and case-folded; equal names throw) reads the spec against the design docs and answers
pass/fail with reasons, a mechanical agent writes the report to `<repo>/docs/inspections/<slug>-spec-inspection.md`
and runs `--inspection --model <inspector> --independent-of <author> --status <verdict> --report-file
<that path>` on the same stage and inputs (I-16); `dashboard-match` → when `dashboard` is `false` the
phase is `not_run` and writes no row (I-3); otherwise `gate_phase.py --stage dashboard-match --force
--input <spec> --pin-input <spec> -- python3 -I <scripts>/dashboard_match.py --spec <spec> --max-age <N>`,
where `--pin-input` (R-GATE-12) adds the pinned pull record to the inputs and `--force` keeps a stale
record from hiding behind an old pass (I-2). A phase whose driver JSON has `ok: false` ends the run: no
later phase starts, and the workflow returns `{slug, spec, stopped_at: <phase name>|null,
phases: [{phase, row_id, status, skipped}…], models: {inspector, author}}` instead of throwing (I-16); a
`not_run` phase appears with `status: "not_run"` and `row_id: null`, never as `pass`.
Pass/fail: run the workflow with `author_model` omitted; it throws before any ledger row appears. Run it on a fixture spec that passes `spec_check.py`, holds one `Formula:` line and no pull pin; `ledger.py log` then shows a `spec` row `pass`, a `spec-inspection` row naming `model` and `independent_of`, and, when that verdict was `pass`, a `dashboard-match` row `fail` whose report holds `PULL_UNPINNED`; the result's `stopped_at` names the first failed phase. Run with `dashboard: false`; the result's third phase reads `not_run`, `row_id: null`, and no `dashboard-match` row exists.

#### R-GATE-10 · Input paths
Elements: E-GATE-01, E-GATE-03
Each `--input` is a path relative to `--repo`, or absolute and inside it. The driver stores and hashes
each as its normalized repo-relative POSIX form (`./docs/x.md`, `docs//x.md`, `<repo>/docs/x.md` and
`../<repo basename>/docs/x.md` all become `docs/x.md`, `/` separators), so a clone on another machine
resumes the same rows and no home path reaches the committed jsonl (I-13). A name that normalizes outside
the repo, or a symlink whose resolved target lies outside it, is a usage refusal (R-GATE-01); a symlink
inside the repo is stored under the link's own normalized name and hashed through the link. The same
file named twice counts once. An input that does not exist, or is not a regular file after following
links, refuses with `input_missing` (R-GATE-05) before resume and before any checker. The stored
`inputs` list is sorted by path, and `input_hash` is what `ledger.py gate --input` computes for the same
normalized paths.
Pass/fail: run twice on one file, once as `./docs/x.md` and once as `<repo>/docs/x.md`; both rows show `inputs[0].path` = `docs/x.md` and the same `input_hash`. Run with `--input docs/missing.md`; stdout JSON has `"error"` starting `input_missing`, exit 2, no new row.

#### R-GATE-11 · The checker's name
Elements: E-GATE-02
The row's `checker` and the JSON's `checker.name` hold the checker's name: the basename of the checker
argv's first element, except when that basename is a Python interpreter (`python`, `python3`, or
`python3.<digits>`, with or without `.exe`), in which case the name is the basename of the first later
argv element that does not start with `-`, or the interpreter's basename when no such element exists
(I-6). So `python3 -I <scripts>/spec_check.py --spec x.md` names `spec_check.py`, `python3 -c "…"` names
`python3`, and `./check.sh` names `check.sh`. The name never comes from the checker's output.
Pass/fail: run with checker `python3 -I <scripts>/spec_check.py --spec <spec>`; the new row's `checker` reads `spec_check.py`. Run with `python3 -c "print('{}')"`; `checker` reads `python3`.

#### R-GATE-12 · Pull-pin input
Elements: E-GATE-01, E-GATE-06
`--pin-input <spec path>` (checker mode only, repeatable) makes the driver read the named spec (an input
path under R-GATE-10 rules, added to the input set itself) and look for its pull pin: exactly one line
matching `> pull: <path> sha256:<hex>`, the path relative to the spec's folder, under the same line rule
`dashboard_match.py` applies (I-4). When exactly one well-formed pin names a regular file inside the repo,
that file joins the input set under its normalized name; when the spec has no pin, two pins, a malformed
pin, or a pin naming a missing or outside file, nothing joins, the driver writes `pin: {"spec", "path"|null,
"added": bool, "reason": null|"unpinned"|"multiple"|"malformed"|"missing"|"outside"}` into its JSON and
the checker still runs (it reports `PULL_UNPINNED` / `PULL_MISSING` itself). The driver never fails a gate
on its own reading of the pin.
Pass/fail: run with `--pin-input docs/specs/a.md` where `a.md` pins an existing `pulls/a.json`; the row's `inputs` holds `docs/specs/a.md` and `docs/specs/pulls/a.json`, JSON `pin.added` is `true`. Run on a spec with no pin and checker `python3 -c "print('{}')"`; `pin.added` is `false`, `pin.reason` is `unpinned`, the row holds the spec alone, status `pass`.

## Non-goals
- Deciding what passes. The driver relays exit codes and verdicts; the checkers and the inspecting
  model decide.
- The later phases (claim → test → review → handoff → build → infra-proof → codebase → staging →
  owner test → demo → trail). They join `pipeline.workflow.js` in later slices and reuse this driver;
  the stage pattern already admits their `infra:<runner>` / `tool:<checker>` names.
- Design sign-off (`ledger.py signoff`) and the trail lint (every element reaches a requirement then a
  claim): separate slices of step 7 and build step 3.
- Running checkers in parallel, retries, or caching beyond `resume`.
- Putting the checker argv or the checker file's sha256 into the resume identity. This slice keeps
  resume = input bytes; a clock-bound stage runs with `--force` (R-GATE-02).
- Honoring the pipeline tier knob (tier C skips the spec inspection). This slice always runs all three
  phases; the tier knob joins with the later phases (I-18).
- Turning inspection findings into ledger `item` rows ("every finding closes", I2). The report file
  holds the findings; the item rows join in a later slice (I-18).
- Killing the checker's grandchildren on timeout. The driver kills the child it started.

## Open questions
- Should `--force` re-ask the inspecting model on `spec-inspection`? Default: yes, through the workflow
  arg `force_inspection`; the driver itself never resumes an inspection (R-GATE-02).
- Report size cap? Default: 65 536 bytes of stdout + 4 096 bytes of stderr; ledger rows stay readable
  in `log`.
- Should the driver refuse a checker argv whose first element is not an absolute path or `python3`?
  Default: no; the workflow passes `python3 -I <abs path>` and tests pass stub commands.
- Should a `skip` answer also re-verify that the recorded row's report parses as JSON? Default: no;
  `resume` already compares input hashes and status, and the report is for humans.
- Model aliases (`opus` vs a full model id) for `same_model`? Default: no alias table in the driver;
  the names compare trimmed and case-folded, and the workflow passes both names in one spelling family.
- Should an exit-0 checker with empty stdout record `fail` (E-GATE-04's old wording) or `pass`
  (E-GATE-02)? Default: `pass` with an empty report; the exit code stays the only status source and
  E-GATE-04 now says so (I-9).
- Should the workflow re-read each `row_id` from the ledger before the next phase, instead of trusting
  the mechanical agent's relay of the driver JSON? Default: not in this slice; `ledger.py log` is the
  record and the relay only orders the phases (I-16).
- Should the driver pass through the checker's exit code instead of mapping to 0/1/2? Default: no; the
  mapping lets callers read the code alone, and `checker.exit` keeps the original (I-17).
- `ledger.py` commits the db row before it appends the jsonl line; a failed append after a successful
  commit leaves one store ahead. Default: out of scope here; the driver probes `ledger_unwritable` before
  running anything, and the two-store ordering belongs to `ledger.py`'s own spec.
