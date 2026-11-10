# Gate phase driver — spec (build step 7, first slice)

Design: `docs/design/gate-phase-design.md` (E-GATE-01…06). Checked by
`skills/pipeline/scripts/spec_check.py --spec <this file> --design <that file>`. Builds one script,
`skills/pipeline/scripts/gate_phase.py`, and binds the first slice of
`skills/pipeline/scripts/pipeline.workflow.js` (phases `spec`, `spec-inspection`, `dashboard-match`).
Conventions mirror `spec_check.py` and `ledger.py`: standard library only, `python3 -I` from any
directory, one JSON object on stdout past argument parsing, free text on stderr, exit 0 / 1 / 2.
Example names below (`R-ACME-01`, `acme-spec.md`) are invented; the plugin names no project.

## Requirements

#### R-GATE-01 · Command line
Elements: E-GATE-01
`gate_phase.py --repo <dir> --slug <slug> --stage <stage> --input <path> [--input <path> …]
[--timeout <seconds>] [--force] -- <checker argv…>` runs one checker for one stage. `--input` repeats,
each a path relative to `--repo` (or absolute inside it); the list is the gate's input set, hashed by
`ledger.py` exactly as `ledger.py gate --input` hashes it. `<stage>` matches `^[a-z][a-z0-9-]*$`.
Everything after `--` is the checker's argv, run as given, no shell. A missing `--`, an empty checker
argv, a stage that fails the pattern, or a `--input` outside `--repo` is a usage refusal: usage on
stderr, nothing on stdout, exit 2. `--inspection` (R-GATE-07) replaces the checker argv; passing both
is a usage refusal.
Pass/fail: run with `--stage Spec` (capital) and a valid checker; stderr shows usage, stdout is empty, exit 2. Run with `--stage spec`; stdout is one JSON object.

#### R-GATE-02 · Resume first
Elements: E-GATE-03
Before running the checker the driver calls the same code path as `ledger.py --repo R --slug S resume
--stage ST --input …` (subprocess of `ledger.py` beside it, or its `Ledger` class; both must give the
same answer). When resume answers `"skip": true` and `--force` is absent, the driver prints
`{"ok": true, "exit": 0, "skipped": true, "stage", "slug", "resume": <the resume answer>}` and exits 0,
runs no checker and appends no row. When resume answers `"skip": false`, or `--force` is given, the
checker runs. A ledger that does not exist yet (no `.truth/` in the repo) counts as `skip: false`.
Pass/fail: record a passing gate with `ledger.py gate` on a spec, then run the driver on the same stage and inputs with a checker command that would exit 1; stdout shows `"skipped": true`, exit 0, and the ledger line count is unchanged. Run again with `--force`; a new row appears with status `fail`.

#### R-GATE-03 · Status from the exit code only
Elements: E-GATE-02
After the checker finishes, the driver appends exactly one `gate` row through `ledger.py`'s gate code
path with `checker` = the checker argv's first element's basename, `status` = `pass` when the checker
exited 0 and `fail` for any other exit code (including 2, a signal death, a timeout or a failure to
start), `inputs` = the `--input` set, `report` = the checker's stdout verbatim (truncated to 64 KiB with
a trailing `…[truncated N bytes]` note when longer; stderr's first 4 KiB appended after a
`\n--- stderr ---\n` separator when non-empty). No command-line flag, environment variable, config key
or report field changes the status; `--force` only bypasses resume. The driver's own exit code equals
the checker's exit code (a failure to start, a timeout or a signal death exits 1).
Pass/fail: run with checker `python3 -c "import sys; print('{}'); sys.exit(2)"`; the new row has status `fail`, the driver exits 2. Run with `python3 -c "print('{\"ok\": true}')"`; status `pass`, exit 0.

#### R-GATE-04 · Sandboxed subprocess
Elements: E-GATE-04
The checker runs with `subprocess.run(argv, cwd=<repo>, shell=False, capture_output=True,
timeout=<--timeout, default 600>)`. The driver never imports, execs or evaluates the checker, and
never passes its argv through a shell. On `TimeoutExpired` the row's report starts with
`TIMEOUT after <n>s`; on `FileNotFoundError` / `PermissionError` it starts with `CANNOT START: <reason>`;
both record status `fail` and exit 1. The checker's exit code, stdout byte count, stderr byte count
and wall time (seconds, 3 decimals) appear in the driver's JSON as `checker: {argv, exit, stdout_bytes,
stderr_bytes, seconds}`.
Pass/fail: run with checker `sleep 5` and `--timeout 1`; the new row's report starts with `TIMEOUT after 1s`, status `fail`, exit 1, and the run finishes in under 3 seconds.

#### R-GATE-05 · Driver JSON and exit contract
Elements: E-GATE-01, E-GATE-02
Past argument parsing the driver prints exactly one JSON object on stdout and nothing else:
`{"ok": bool, "exit": int, "slug", "stage", "skipped": bool, "status": "pass"|"fail"|null,
"row_id": int|null, "input_hash": hex|null, "inputs": [{"path","sha256"}], "checker": {…}|null,
"resume": {…}|null, "report_bytes": int|null}`. `ok` is true only when `skipped` is true or `status`
is `pass`. The exit code is 0 on skip or pass, the checker's code on fail (R-GATE-03), 2 on a usage
refusal or when the ledger cannot be opened or written (`"error": "<token>: <detail>"`, no row). A
run that printed `"ok": true` never has `status: "fail"`.
Pass/fail: run the driver against a `--repo` whose `.truth/ledger.jsonl` is a directory; stdout is one JSON object with `"exit": 2` and an `"error"` starting `ledger_unwritable`; no checker ran (the checker argv is `python3 -c "open('/nonexistent/sentinel','w')"` and the sentinel path does not appear).

#### R-GATE-06 · Row equivalence with ledger.py
Elements: E-GATE-02, E-GATE-03
A row the driver writes is byte-for-byte what `ledger.py --repo R --slug S gate --stage ST --checker
<basename> --status <s> --input … --report <stdout> [--model M]` would write at the same moment
(same keys, same `input_hash`, same `inputs` JSON), so `ledger.py resume`, `orphans`, `log` and
`rebuild` read it without a special case. The driver writes through `ledger.py`'s own code, never by
appending to the jsonl itself.
Pass/fail: write one row with the driver and one with `ledger.py gate` for the same inputs and status; `python3 -c` loading both jsonl lines shows identical key sets and identical `input_hash` and `inputs` values.

#### R-GATE-07 · Inspection rows name two models
Elements: E-GATE-05
`gate_phase.py … --inspection --model <inspector> --independent-of <author> --status pass|fail
--report-file <path>` records an I2 inspection gate without running a checker: the row's `checker`
is `inspection`, `model` is `<inspector>`, and the report is the file's text prefixed with one line
`independent_of: <author>`. When `<inspector>` equals `<author>` (case-insensitive, after trimming),
the driver refuses with exit 2, `"error": "same_model: …"`, and writes no row. `--status` is the
inspector's verdict as the workflow relays it; the driver still exits 1 on `fail` and 0 on `pass`.
`--inspection` with a checker argv after `--` is a usage refusal (R-GATE-01).
Pass/fail: run with `--model opus --independent-of opus --status pass`; stdout `"error"` starts `same_model`, exit 2, ledger line count unchanged. Run with `--model opus --independent-of fable --status fail`; a row appears with `model: "opus"`, status `fail`, exit 1.

#### R-GATE-08 · Read-only except the ledger
Elements: E-GATE-04
The driver creates or modifies nothing except `<repo>/.truth/ledger.jsonl` and `<repo>/.truth/ledger.db`
(both through `ledger.py`). It does not touch the input files, the checker, or any other path; a
checker that writes files is the checker's own business and outside this requirement. Two runs with
the same inputs and the same checker output produce rows that differ only in `id` and `at`.
Pass/fail: hash every file under `--repo` except `.truth/` before and after a driver run; the two listings are identical.

#### R-GATE-09 · The Spec-box phases in `pipeline.workflow.js`
Elements: E-GATE-06
`skills/pipeline/scripts/pipeline.workflow.js` takes args `repo, slug, spec, design[]` (plus optional
`scripts_dir`, `inspector_model`, `author_model`, `max_age_hours`) and runs three phases, each one
agent call that executes the driver verbatim and returns the driver's JSON: `spec` → `gate_phase.py
--stage spec --input <spec> --input <each design> -- python3 -I <scripts>/spec_check.py --spec <spec>
--design <each design>`; `spec-inspection` → a different-model agent (model ≠ `author_model`) reads the
spec against the design docs, answers pass/fail with reasons, and a mechanical agent records it via
`--inspection --model <inspector> --independent-of <author>`; `dashboard-match` → `gate_phase.py
--stage dashboard-match --input <spec> --input <pinned pull record> -- python3 -I
<scripts>/dashboard_match.py --spec <spec> [--max-age N]`. A phase whose driver JSON has `ok: false`
stops the workflow (throws) before the next phase; the return value lists each phase's `row_id`,
`status` and `skipped`. The workflow never writes a ledger row except through the driver.
Pass/fail: run the workflow on a spec whose pull pin is missing; the `spec` phase row reads `pass`, the `dashboard-match` row reads `fail` with `PULL_UNPINNED` in its report, and the workflow result shows the stop at `dashboard-match`.

## Non-goals
- Deciding what passes. The driver relays exit codes and verdicts; the checkers and the inspecting
  model decide.
- The later phases (claim → test → review → handoff → build → infra-proof → codebase → staging →
  owner test → demo → trail). They join `pipeline.workflow.js` in later slices and reuse this driver.
- Design sign-off (`ledger.py signoff`) and the trail lint (every element reaches a requirement then a
  claim): separate slices of step 7 and build step 3.
- Running checkers in parallel, retries, or caching beyond `resume`.

## Open questions
- Should `--force` be allowed on `spec-inspection`, re-asking the model? Default: yes; a human may
  want a fresh independent read after a spec edit even if the hash matches.
- Report size cap? Default: 64 KiB stdout + 4 KiB stderr; ledger rows stay readable in `log`.
- Should the driver refuse a checker argv whose first element is not an absolute path or `python3`?
  Default: no; the workflow passes `python3 -I <abs path>` and tests pass stub commands.
- Should a `skip` answer also re-verify that the recorded row's report parses as JSON? Default: no;
  `resume` already compares input hashes and status, and the report is for humans.
