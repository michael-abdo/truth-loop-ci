# Gate phase driver — spec (build step 7, first slice)

Design: `docs/design/gate-phase-design.md` (E-GATE-01…06). Checked by
`skills/pipeline/scripts/spec_check.py --spec <this file> --design <that file>`. Builds one script,
`skills/pipeline/scripts/gate_phase.py`, and binds the first slice of
`skills/pipeline/scripts/pipeline.workflow.js` (phases `spec`, `spec-inspection`, `dashboard-match`).
Conventions mirror `spec_check.py` and `ledger.py`: standard library only, `python3 -I` from any
directory, one JSON object on stdout past argument parsing, free text on stderr. The driver's own exit
code means: 0 = a pass, a skip or a resume-only answer (hit or miss; only `skipped` tells those two
apart), 1 = this run wrote a `fail` row, 2 = refusal, no row (R-GATE-05); the checker's exit code lives
in the JSON, never in the driver's. The plugin names no project.

Revision 3 (2026-11-11) answers the 14 findings of the second spec inspection
(`docs/inspections/gate-phase-spec-inspection.md`, numbered F-1…F-14 here in that report's order);
each requirement names the findings it closes as `(F-n)`. F-1 (a fresh clone cannot resume or rebuild)
→ R-GATE-13 (new), with R-GATE-05, R-GATE-06 and R-GATE-10. F-2 (a resume-only miss read as "green"
or "stop") → R-GATE-05, R-GATE-02, R-GATE-09. F-3 (blank model names) → R-GATE-07, R-GATE-01,
R-GATE-09. F-4 (`pin` and `checker` in the key set) → R-GATE-05, R-GATE-12. F-5 (the checker's name)
→ R-GATE-11. F-6 (no outcome for a run that prints no JSON) → R-GATE-05, R-GATE-09, with R-GATE-10 and
R-GATE-12 for the unreadable file. F-7 ("verbatim" against a capped report) → R-GATE-03, R-GATE-06;
E-GATE-02 and R-DASH-09 amended. F-8 (`dashboard: false` on any spec) → R-GATE-09 and the tier
non-goal. F-9 (open cases on the command line) → R-GATE-01, R-GATE-09. F-10 (bytecode check) →
R-GATE-08. F-11 (the pin line rule) → R-GATE-12; R-DASH-03 amended. F-12 → R-GATE-10. F-13 and F-14 →
R-GATE-09. Owner decisions D5, D7, D9, D10, D11, D12, D14 and D15 of
`docs/inspections/round3-reviewer-claims-audit.md` keep their defaults and are cited as `(D-n)`; the
defaults the claims doc assumed in its questions Q1, Q4 and Q14–Q17 become rules here, cited as
`(claims Q-n)`. Where a finding offered two fixes, the rule takes the one that fails closed and is
simplest to check, and the open-questions section keeps the other with its default.

Revision 2 (2026-11-10) answered the 19 findings of the first spec inspection (the earlier content of
that same inspection file, kept in git history); requirements name those findings as `(I-n)`.

## Requirements

#### R-GATE-01 · Command line and modes
Elements: E-GATE-01
The driver runs one gate for one stage, in exactly one of three modes:
- checker mode: `gate_phase.py <common> [--pin-input <spec path> …] [--timeout <seconds>] [--force]
  -- <checker argv…>` (R-GATE-03, R-GATE-04, R-GATE-12);
- inspection mode: `gate_phase.py <common> --inspection --model <inspector> --independent-of <author>
  --status pass|fail --report-file <path>` (R-GATE-07);
- resume-only mode: `gate_phase.py <common> --resume-only` (R-GATE-02).

`<common>` is the four common flags, all required: `--repo <dir> --slug <slug> --stage <stage>
--input <path> [--input <path> …]`. The first `--` ends the driver's flags; everything after it is the
checker's argv, run as given, no shell. Three values must match a pattern in full (a trailing newline
fails, D9): `<stage>` matches `[a-z][a-z0-9-]*(:[a-z0-9][a-z0-9._-]*)?`, so `spec`, `dashboard-match`,
`infra:runner-a` and `tool:spec_check.py` pass and `Spec`, `spec:` and `:x` fail (I-7); `<slug>` matches
`[A-Za-z0-9][A-Za-z0-9._-]*`, so it holds no path separator and is safe inside a file name (R-GATE-09);
`<seconds>` matches `([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?` and its value is finite and greater
than 0 (default `600`), so `1`, `1.5`, `.5` and `1e0` pass and `0`, `-1`, `+1`, `inf`, `nan`, `1e999`
and `abc` fail.

A usage refusal prints usage and one reason line on stderr, nothing on stdout, exits 2, and creates or
changes nothing under `--repo`, not even `.truth/` (I-13). This is the complete list (F-9):
- (a) no mode, or more than one mode;
- (b) checker mode with nothing after `--`;
- (c) a missing common flag: no `--repo`, no `--slug`, no `--stage`, or no `--input`;
- (d) an unknown flag (an abbreviation such as `--rep` is unknown), a flag without its value, or a
  bare argument before `--`;
- (e) any flag other than `--input` and `--pin-input` given more than once;
- (f) a `--stage`, `--slug` or `--timeout` value that fails its rule above;
- (g) a `--repo` that is not a directory;
- (h) an `--input` or `--pin-input` whose name or resolved target lies outside `--repo`, or that names
  `--repo` itself; stderr names the path as typed (R-GATE-10);
- (i) a flag of another mode: `--model`, `--independent-of`, `--status` or `--report-file` outside
  inspection mode; `--timeout`, `--force` or `--pin-input` outside checker mode (so resume-only mode
  takes the four common flags alone);
- (j) inspection mode without all four of its flags, a `--status` other than `pass` or `fail`, or a
  model name R-GATE-07 refuses (F-3);
- (k) `-h` or `--help`: the help text goes to stderr and the exit is 2, so a help run never reads as a
  pass.
Pass/fail: run with `--stage Spec` (capital) and a valid checker; stderr shows usage, stdout is empty, exit 2. Run with `--stage infra:runner-a`; stdout is one JSON object. Run with `--input ../outside.md` (a file one level above `--repo`); stderr names `../outside.md`, stdout is empty, exit 2. In a repo with no `.truth/` folder, run each of `--timeout inf`, `--slug a/b`, `--repo` given twice, `--bogus`, and `--resume-only --timeout 5`; each exits 2 with empty stdout, and no `.truth/` folder appears.

#### R-GATE-02 · Resume before a checker run; never before an inspection
Elements: E-GATE-03
In checker mode the driver asks the ledger the same question as `ledger.py --repo R --slug S resume
--stage ST --input …` (same answer for the same ledger and inputs, the two stores being in step,
R-GATE-13) before running anything. When the answer is `"skip": true` and `--force` is absent, the
driver prints the full R-GATE-05 object with `skipped: true`, `ok: true`, `status: null`,
`row_id: null`, `checker: null`, `input_hash` and `inputs` filled, `resume` = the answer,
`report_bytes: null`, exits 0, runs no checker and appends no row (I-12). When the answer is
`skip: false`, or `--force` is given, the checker runs. No ledger yet (no `.truth/` in the repo, or one
with no rows) counts as `skip: false`. Inspection mode (R-GATE-07) never consults resume: every verdict
it receives becomes a row, because the model has already spent its answer by the time the driver runs
(I-1). The caller asks first through resume-only mode, which prints the same object with `skipped` =
the resume answer's `skip`, `ok` = that same value, `status: null`, `row_id: null`, `checker: null`,
writes no row, and exits 0 on a hit and on a miss alike: exit 0 there means "the question was
answered", and only `skipped` tells a hit from a miss (F-2, claims Q16). Resume compares the input
bytes only, never the clock, the checker argv or the checker file (I-2); a stage whose checker reads
the clock (dashboard-match, `--max-age`) must run with `--force` (R-GATE-09).
Pass/fail: record a passing gate with `ledger.py gate` on a spec, then run the driver on the same stage and inputs with a checker command that exits 1; stdout shows `"skipped": true`, `"status": null`, exit 0, the ledger line count is unchanged. Run again with `--force`; a new row appears with status `fail`. Record a passing `spec-inspection` row, then run `--inspection … --status fail` on the same bytes; a new row with status `fail` appears, exit 1. Run `--resume-only` on those bytes; stdout shows `"skipped": false`, `"ok": false`, `"exit": 0` (the latest row failed), the process exits 0, no new line.

#### R-GATE-03 · Status from the exit code only
Elements: E-GATE-02
After the checker finishes, the driver appends exactly one `gate` row with `checker` = the checker's
name (R-GATE-11), `status` = `pass` when the checker exited 0 and `fail` for any other outcome (a
non-zero code including 2, a signal death, a timeout, a failure to start), `inputs` = the input set,
and `report` built from the checker's raw output by one fixed rule (I-15, F-7, claims Q4):
- the stdout part: the first 65 536 raw bytes of stdout, decoded as UTF-8 with replacement (each byte
  that does not decode, and a character the cap cuts, becomes U+FFFD), then the note
  `…[truncated N bytes]` when stdout was longer, where N counts the raw bytes dropped (the raw length
  minus 65 536);
- the stderr part, only when stderr is non-empty: the separator `\n--- stderr ---\n`, then the stderr
  head, which is its first 4 096 raw bytes decoded the same way, with no note.

The report is the stdout part followed by the stderr part, and nothing else is added or removed. Both
caps count raw bytes, not stored bytes: a replaced byte is stored as three bytes, so the stored stdout
part can reach 196 608 bytes before the note, and `report_bytes` (R-GATE-05) counts the stored text.
This rule is what E-GATE-02's "verbatim" means (design amended). A checker that exits 0 with empty
stdout records `pass` and an empty report (I-9; E-GATE-04 amended to match). No command-line flag,
environment variable, config key or report field changes the status; `--force` only bypasses resume.
Pass/fail: run with checker `python3 -c "import sys; print('{}'); sys.exit(2)"`; the new row has status `fail`, the driver's JSON shows `checker.exit: 2`, the driver exits 1. Run with `python3 -c "print('{\"ok\": true, \"status\": \"pass\"}'); raise SystemExit(1)"`; status `fail`, exit 1. Run with `python3 -c "pass"`; status `pass`, report empty, exit 0. Run with `python3 -c "import sys; sys.stdout.buffer.write(b'\xff'*70000)"`; the row's report ends with `…[truncated 4464 bytes]` and the JSON shows `report_bytes: 196633`.

#### R-GATE-04 · The checker runs as a sandboxed subprocess
Elements: E-GATE-04
The checker runs as a child process with the argv as given, no shell, working directory = `--repo`,
stdout and stderr captured apart, and the `--timeout` applied (I-8). The driver never imports, execs in
place or evaluates the checker. When the timeout passes the driver kills the child, the row's report
starts with `TIMEOUT after <n>s` where `<n>` is the `--timeout` value as typed (`1`, `1.5`, `1e0`) or
`600` for the default, followed, when the child left any output, by `\n` and the R-GATE-03 report of
that partial output (D7); `checker.exit` is `null`. When the child cannot start for any reason (missing
file, no permission, bad executable format, a directory) the report starts with `CANNOT START: <reason>`
and `checker.exit` is `null`. Both record status `fail` and exit 1. The driver's JSON carries
`checker: {name, argv, exit, stdout_bytes, stderr_bytes, seconds}` with `stdout_bytes` and
`stderr_bytes` = the raw byte counts before any cap, `seconds` = wall time to 3 decimals and `name` per
R-GATE-11.
Pass/fail: run with checker `sleep 5` and `--timeout 1`; the new row's report starts with `TIMEOUT after 1s`, status `fail`, `checker.exit` is `null`, exit 1, and the run finishes in under 3 seconds. Run with checker `./no-such-file`; the report starts with `CANNOT START:`, status `fail`, exit 1.

#### R-GATE-05 · Driver JSON and exit contract
Elements: E-GATE-01, E-GATE-02
Past argument parsing the driver prints exactly one JSON object on stdout and nothing else. Its keys
are exactly the thirteen base keys below, plus `pin` exactly when `--pin-input` was given (R-GATE-12),
plus `error` exactly when the exit is 2 (I-11, I-12, F-4):
- `ok: bool`: true if and only if `skipped` is true or `status` is `"pass"` (F-2, claims Q16); a fail
  row, a resume-only miss and every refusal carry `ok: false`;
- `exit: int`: always equal to the process exit code;
- `slug`, `stage`: as given; `mode`: `"checker"`, `"inspection"` or `"resume-only"`;
- `skipped: bool`: true only on a checker-mode skip and a resume-only hit (R-GATE-02);
- `status: "pass"|"fail"|null` and `row_id: int|null`: the status and id of the row this run appended,
  both `null` exactly when it appended none;
- `inputs: [{"path","sha256"}]` and `input_hash: hex|null`: the hashed input set (R-GATE-10);
  `input_hash` is `null` exactly when `inputs` is `[]`, which happens only when a refusal stopped the
  run before the inputs hashed (D10);
- `checker: {…}|null`: the R-GATE-04 object exactly when this run started, or tried to start, a checker
  child; `null` on a skip, a resume-only answer, an inspection and every refusal (F-4);
- `resume: {…}|null`: the resume answer whenever resume was asked, else `null` (inspection mode, and a
  refusal that stopped before resume);
- `report_bytes: int|null`: the UTF-8 byte length of the stored report, `null` when no row was
  appended.

A skip and a resume-only answer print all thirteen base keys, nulls included, never a shorter object
(claims Q1). Exit 0 on a pass row, a skip or a resume-only answer; exit 1 exactly when this run
appended a `fail` row; exit 2 on a refusal, with no row appended (I-17). No run past argument parsing
leaves stdout empty, and none exits 1 without a `fail` row (F-6).

A refusal past argument parsing prints the object (`ok: false`, `exit: 2`, `skipped: false`,
`status: null`, `row_id: null`, `checker: null`, `report_bytes: null`) with
`error: "<token>: <detail>"`. The token is the first of these that applies, probed in this order,
before resume and before any checker:
1. `input_missing`: an input that does not exist, or is not a regular file after following links
   (R-GATE-10; a `--pin-input` spec counts as an input);
2. `input_unreadable`: an input that is a regular file whose bytes cannot be read, such as one with no
   read permission (D12);
3. `same_model` (R-GATE-07);
4. `report_unreadable` (R-GATE-07);
5. `ledger_unwritable`: the ledger folder or files cannot be created, opened, read or written;
6. `ledger_stale` (R-GATE-13, F-1);
7. `internal_error`, the catch-all, always last: any other fault between argument parsing and the
   row's append prints the object with `error: "internal_error: <exception type>"`, exits 2 and
   appends no row, instead of a traceback with an empty stdout (F-6, D12).

Tokens 1 to 6 stop the run before any checker starts. On a run given `--pin-input`, an error object
carries `pin` too: the reading or readings when the stop came after the pins were read, `null` when it
came before (tokens 1 and 2) (claims Q14).
Pass/fail: run the driver against a `--repo` whose `.truth/ledger.jsonl` is a directory, with checker `python3 -c "open('<an existing temp folder>/sentinel','w')"`; stdout is one JSON object with `"exit": 2`, `"checker": null`, an `"error"` starting `ledger_unwritable`, the key set equals the thirteen base keys plus `error`, and no `sentinel` file exists afterwards. As a non-root user, take read permission off one input (`chmod 000`) and run the same checker; `"error"` starts `input_unreadable`, exit 2, no new row, no `sentinel`. In a scratch copy of the scripts folder, change the copy's `ledger.py` so `resume` raises `RuntimeError` and run the copy's driver; stdout is one JSON object whose `"error"` starts `internal_error: RuntimeError`, exit 2, no new row. Run a passing checker; the key set equals the thirteen base keys, without `error` or `pin`.

#### R-GATE-06 · Row equivalence with ledger.py
Elements: E-GATE-02, E-GATE-03
A row the driver writes equals, in every key except `id` and `at`, the row `ledger.py --repo R --slug S
gate --stage ST --checker <name> --status <s> --input … --report <text> [--model M]` writes for the same
inputs, status and report text, where `<text>` is the R-GATE-03 report (the stdout part with its
truncation note, then the stderr head; F-7) (I-14). The driver reaches the ledger only through
`ledger.py`'s own write path, so `resume`, `orphans`, `log` and `rebuild` read its rows without a
special case. It writes a row only when the two stores are in step (R-GATE-13), so it never appends a
row whose id the record already holds; after `ledger.py rebuild`, `ledger.py log` shows the same gate
rows it showed before (I-8, F-1).
Pass/fail: write one row with the driver and one with `ledger.py gate` for the same inputs, status and report text; `python3 -c` loading both jsonl lines shows equal values for every key except `id` and `at`. Run `ledger.py rebuild`; `ledger.py log` lists both rows unchanged.

#### R-GATE-07 · Inspection rows name two models
Elements: E-GATE-05
`gate_phase.py … --inspection --model <inspector> --independent-of <author> --status pass|fail
--report-file <path>` records an I2 inspection gate without running a checker. Both names are trimmed
(leading and trailing whitespace removed) before any use. A name that is empty after trimming, or that
holds a line break, is a usage refusal (R-GATE-01): exit 2, nothing on stdout, no row, so an unset
shell variable never yields a row that names no model (F-3). The row's `checker` is `inspection`,
`model` is the trimmed `<inspector>`, and the report is one line `independent_of: <author>` holding the
trimmed author name, a newline, then the file's text (read as UTF-8 with replacement, with no size cap,
D5). The two trimmed names compare after case-folding; when equal the driver refuses with exit 2,
`"error": "same_model: …"`, no row (I-5; aliases of one model are the caller's duty, see open
questions). A report file that is missing, not a regular file or unreadable refuses with
`report_unreadable`, no row. `--status` is the inspector's verdict as the workflow relays it; the
driver exits 1 on `fail` and 0 on `pass`, and never consults resume (R-GATE-02). The inspection stage
name, inputs and report path the workflow uses are fixed in R-GATE-09.
Pass/fail: run with `--model opus --independent-of " OPUS "` `--status pass`; stdout `"error"` starts `same_model`, exit 2, ledger line count unchanged. Run with `--model opus --independent-of ""`; stdout is empty, exit 2, ledger line count unchanged. Run with `--model opus --independent-of "  fable  " --status fail`; a row appears with `model: "opus"`, `checker: "inspection"`, status `fail`, the report's first line exactly `independent_of: fable`, exit 1.

#### R-GATE-08 · Read-only except the ledger
Elements: E-GATE-04
The driver creates or modifies nothing outside `<repo>/.truth/`, and inside it only what `ledger.py`
itself writes: `ledger.jsonl`, `ledger.db` (plus its SQLite journal while open) and `.gitignore` (I-10).
It writes nothing into the folder that holds the driver and `ledger.py`, at any depth: no bytecode file
and no `__pycache__` folder appears there, whether or not one existed before the run (F-10). It never
touches the input files, the checker, or the report file; a checker that writes files is the checker's
own business and outside this requirement. Two runs with the same inputs and the same checker output
produce rows that differ only in `id` and `at`.
Pass/fail: copy the scripts folder to a fresh folder that holds no `__pycache__`; hash every file under `--repo` except `.truth/` and list the copy recursively; run the copy's driver twice with `--force` and checker `python3 -c "print('{}')"`; the hashes and the recursive listing are unchanged, the copy holds no `__pycache__` at any depth, `.truth/` holds only `ledger.jsonl`, `ledger.db` and `.gitignore`, and the two new rows differ only in `id` and `at`.

#### R-GATE-09 · The Spec-box phases in `pipeline.workflow.js`
Elements: E-GATE-06
`skills/pipeline/scripts/pipeline.workflow.js` takes the required args `repo`, `slug`, `spec`,
`design[]` (a non-empty list), `author_model` and `scripts_dir` (the folder that holds `gate_phase.py`
and the checkers; a relative value resolves against `repo`; required because no default fits a repo
other than the plugin's own, F-14), and the optional args `inspector_model` (default `opus`),
`max_age_hours` (default `24`; `0` is a value and reaches the checker as `--max-age 0`, D15),
`dashboard` (default `true`) and `force_inspection` (default `false`). It throws before any agent runs
when a required arg is missing, when `slug` fails R-GATE-01's slug pattern, when `author_model` or
`inspector_model` is empty after trimming, or when the two names are equal after trimming and
case-folding (I-5, F-3, F-9).

Every ledger row comes from a driver call: one mechanical agent runs one `gate_phase.py` command and
relays the driver's stdout JSON together with the process exit code it saw (`process_exit`). The
workflow never calls `ledger.py` and never writes under `.truth/` (I-4). A driver call is void when the
relay answers nothing, carries no driver JSON (stdout was empty or did not parse), or carries a JSON
`exit` that differs from `process_exit` (F-6, D14). The phases run in this order:
1. `spec`. Row call: `gate_phase.py --stage spec --input <spec> --input <each design> -- python3 -I
   <scripts>/spec_check.py --spec <spec> --design <each design>`.
2. `spec-inspection`. First the resume probe: `gate_phase.py --resume-only --stage spec-inspection
   --input <spec> --input <each design>`. On `skipped: true` without `force_inspection` the phase is
   recorded as skipped and no inspector spawns. Otherwise a model other than `author_model` reads the
   spec against the design docs and answers pass or fail with reasons; a mechanical agent writes that
   report to `<repo>/docs/inspections/<slug>-spec-inspection.md` and makes the row call `gate_phase.py
   --inspection --model <inspector> --independent-of <author> --status <verdict> --report-file <that
   path>` on the same stage and inputs (I-16).
3. `dashboard-match`. Row call: `gate_phase.py --stage dashboard-match --force --input <spec>
   --pin-input <spec> -- python3 -I <scripts>/dashboard_match.py --spec <spec> --max-age <N>`, where
   `--pin-input` (R-GATE-12) adds the pinned pull record to the inputs and `--force` keeps a stale
   record from hiding behind an old pass (I-2). When `dashboard` is `false` the phase is `not_run` and
   writes no row (I-3).

`dashboard: false` is allowed only for a spec that holds no formula (F-8). When it is given, before
the `spec` phase, one mechanical agent runs the formula probe `python3 -I
<scripts>/dashboard_match.py --spec <spec>` (read-only, no row) and relays its JSON; the workflow goes
on only when that JSON's `error` starts with `no_formulas` (R-DASH-06), and on any other answer, or
none, it throws before any ledger row appears. A caller therefore cannot switch the formula gate off
for a spec with a `Formula:` line; refusing fails closed and is one run to check.

Stop rules (F-2, F-6, D11, D14). A void call ends the run at its phase. A row call that is not void
ends the run unless its `ok` is true. The resume probe ends the run only when it is void or its exit is
2; its `ok` is never read, so a miss (`ok: false`, exit 0) goes on to the inspector. An inspector that
answers nothing, or a verdict other than pass or fail, ends the run at `spec-inspection` with no row.
A run that ends starts no later phase and returns, instead of throwing (I-16), the same shape as a full
run: `{slug, spec, stopped_at: <phase name>|null, phases: [{phase, row_id, status, skipped, error}…],
models: {inspector, author}}`. A phase entry copies `row_id`, `status` and `skipped` from the row call;
a skipped inspection reads `skipped: true`, `status: null`, `row_id: null`; a `not_run` phase reads
`status: "not_run"`, `row_id: null`, never `pass`. `error` is `null`, or the driver's `error` string on
a refusal, or `no_driver_answer` on a void call, or `no_verdict` on a missing inspector verdict. For
every phase entry with a `row_id`, its `status` equals the status of the ledger row with that id, and a
run adds exactly as many ledger rows as it returns phase entries with a `row_id`.
Pass/fail: run the workflow with `author_model` omitted, then with `scripts_dir` omitted, then with `inspector_model: " "`; each throws and no ledger row appears. Take a fixture spec that passes `spec_check.py`, holds one `Formula:` line and no pull pin, start from an empty ledger and run; `ledger.py log` shows a `spec` row `pass` and a `spec-inspection` row naming `model` and `independent_of` (the probe's miss did not stop the run). Record a passing `spec-inspection` row on the same bytes with the driver's `--inspection … --status pass` and run again; the second phase reads `skipped: true`, a `dashboard-match` row `fail` whose report holds `PULL_UNPINNED` appears, `stopped_at` is `dashboard-match`, and each phase `status` equals the status of the row its `row_id` names. Run with `force_inspection: true`; a new `spec-inspection` row appears. Run with `dashboard: false`; it throws and no new row appears. On a second fixture with no `Formula:` line and a passing `spec-inspection` row recorded the same way, run with `dashboard: false`; the third phase reads `not_run`, `row_id: null`, and no `dashboard-match` row exists. Run with `scripts_dir` set to an empty folder; `stopped_at` is `spec`, that phase's `error` is `no_driver_answer`, and no row appears.

#### R-GATE-10 · Input paths
Elements: E-GATE-01, E-GATE-03
Each `--input` is a path relative to `--repo`, or absolute and inside it. The driver stores and hashes
each as its normalized repo-relative POSIX form (`./docs/x.md`, `docs//x.md`, `<repo>/docs/x.md` and
`../<repo basename>/docs/x.md` all become `docs/x.md`, `/` separators), so no home path reaches the
committed jsonl and a clone on another machine, once `ledger.py rebuild` has rebuilt its index
(R-GATE-13), resumes the same rows (I-13, F-1). A name that normalizes outside the repo or to the repo
itself, or a symlink whose resolved target lies outside it, is a usage refusal (R-GATE-01); a symlink
inside the repo is stored under the link's own normalized name and hashed through the link. The same
file named twice counts once. An input that does not exist, or is not a regular file after following
links, refuses with `input_missing`; a regular file whose bytes cannot be read refuses with
`input_unreadable` (F-6, D12); both come before resume and before any checker (R-GATE-05). The stored
`inputs` list is sorted by path, and `input_hash` is what `ledger.py gate --input` computes for the same
normalized paths.
Pass/fail: run twice on one file with `--force` and checker `python3 -c "pass"`, once as `./docs/x.md` and once as `<repo>/docs/x.md`; two rows exist, both show `inputs[0].path` = `docs/x.md` and the same `input_hash`. Run with `--input docs/missing.md`; stdout JSON has `"error"` starting `input_missing`, exit 2, no new row.

#### R-GATE-11 · The checker's name
Elements: E-GATE-02
The row's `checker` and the JSON's `checker.name` hold the checker's name, taken from the checker argv
alone, never from the checker's output. When the basename of the first argv element is not a Python
interpreter, the name is that basename (`./check.sh` names `check.sh`). The interpreter test is exact
and case-sensitive: `python`, `python3` or `python3.<digits>`, each with or without `.exe`, so `Python3`
and `python3.14t` name themselves. After an interpreter the driver reads the later elements left to
right, and the first rule that names ends the reading (I-6, F-5, claims Q17):
- the element `-c`: the name is the interpreter's basename (what follows is code, not a file);
- the element `-m`: the name is the next element as typed (the module), or the interpreter's basename
  when none follows;
- the element `-W`, `-X` or `--check-hash-based-pycs`: skipped together with the next element, which
  is its value;
- any other element that starts with `-`: skipped;
- any other element: the name is its basename.

When the elements run out, the name is the interpreter's basename. So `python3 -I
<scripts>/spec_check.py --spec x.md` names `spec_check.py`, `python3 -c "…"` and `python3 -W ignore -c
pass` name `python3`, `python3 -m pkg.tool` names `pkg.tool`, and `python3 -W ignore
<scripts>/spec_check.py` names `spec_check.py`.
Pass/fail: run with checker `python3 -I <scripts>/spec_check.py --spec <spec>`; the new row's `checker` reads `spec_check.py`. Run with `python3 -W ignore <scripts>/spec_check.py --spec <spec>`; `checker` reads `spec_check.py`. Run with `python3 -c "print('{}')"`; `checker` reads `python3`.

#### R-GATE-12 · Pull-pin input
Elements: E-GATE-01, E-GATE-06
`--pin-input <spec path>` (checker mode only, repeatable) makes the driver read the named spec (an
input under R-GATE-10's rules, added to the input set itself) and look for its pull pin by the line
rule written here, which is also R-DASH-03's (I-4, F-11). The driver decodes the spec as UTF-8 with
replacement and splits it at `\n`, dropping one trailing `\r` per line. A line is inert when its first
non-blank characters are three backticks or three tildes (a fence marker; each marker flips the fenced
state), when it lies between two fence markers, or when it lies in an HTML comment (opener `<!--`, closer `-->`):
a line whose last opener has no closer after it starts a comment, and every line after it is inert
through the first line that holds a closer. Among the other lines, a pin line starts, after optional
blanks, with `>`, optional blanks, `pull`, optional blanks and `:`. A pin line is well-formed when the
whole line reads `> pull: <path> sha256:<hex>`: blanks are allowed before `>`, after `>`, after `pull:`
and at the line end; `<path>` holds no blank, is not absolute and holds no control character; at least
one blank separates it from `sha256:`; `<hex>` is 64 lower-case hex digits. `<path>` resolves against
the spec's folder by name (`.` and `..` collapsed) to a repo-relative name.

The driver puts one reading per flag into its JSON as `pin`: `{"spec", "path", "added", "reason"}`,
with `spec` = the spec's normalized name; one object for one flag, a list in argv order for several,
and no `pin` key without the flag (F-4, claims Q14). The first matching row decides (claims Q15):

| The spec holds | `added` | `reason` | `path` |
|---|---|---|---|
| no pin line | `false` | `unpinned` | `null` |
| two or more pin lines | `false` | `multiple` | `null` |
| one pin line, not well-formed | `false` | `malformed` | `null` |
| a pin whose name, or the target of a link at that name, lies outside the repo | `false` | `outside` | the `<path>` text as written |
| a pin naming no regular file | `false` | `missing` | the repo-relative name |
| a pin naming a regular file whose bytes cannot be read | `false` | `unreadable` | the repo-relative name |
| a pin naming a readable regular file | `true` | `null` | the repo-relative name |

Only the last row adds a file to the input set. In every other row nothing joins and the checker still
runs; it reports `PULL_UNPINNED` or `PULL_MISSING` itself. The driver never fails or refuses a gate on
its own reading of the pin (F-6, D12): an unreadable `--pin-input` spec is an unreadable input
(R-GATE-05), an unreadable pinned record is only a reading.
Pass/fail: run with `--pin-input docs/specs/a.md` where `a.md` pins an existing `pulls/a.json`; the row's `inputs` holds `docs/specs/a.md` and `docs/specs/pulls/a.json`, JSON `pin.added` is `true` and `pin.path` is `docs/specs/pulls/a.json`. Run on a spec with no pin and checker `python3 -c "print('{}')"`; `pin.added` is `false`, `pin.reason` is `unpinned`, `pin.path` is `null`, the row holds the spec alone, status `pass`. Move the pin line of `a.md` inside an HTML comment and run again; `pin.reason` is `unpinned`. Run with two `--pin-input` flags; `pin` is a list of two objects in the order typed.

#### R-GATE-13 · The record and the index must be in step
Elements: E-GATE-03
`.truth/ledger.jsonl` is the committed record; `.truth/ledger.db` is the gitignored index that resume
reads. The two are in step when, for each of the ledger's row kinds (`artifact`, `gate`, `link`, `item`,
`signoff`), the ids of the record's lines whose `op` is that kind, sorted with repeats kept, equal the
ids of the index's table of that name, sorted. A missing record counts as no lines, a missing index or
table as no rows, and blank record lines are skipped. In every mode, after the `ledger_unwritable`
probe and before resume, before any checker and before any row, the driver compares the two without
changing either. It refuses with `ledger_stale` (R-GATE-05) when they are not in step, when a record
line is not a JSON object with an `op` and an integer `id`, or when the index cannot be read as a
database: exit 2, no checker, no row, and `.truth/` left exactly as it was (no index is created). The
detail names `ledger.py rebuild` as the repair, except when the record holds one id twice within a
kind: then it reads `duplicate <kind> id <n>`, because a rebuild cannot replay such a record. So a
fresh clone (record present, index absent) never gets `skip: false` from an empty index, and the
driver never appends a row whose id the record already holds (F-1). The driver refuses and does not
rebuild on its own: a refusal fails closed, leaves R-GATE-08's write set alone, and is one command to
check.
Pass/fail: record a pass with the driver, delete `.truth/ledger.db`, and rerun the same stage on the same bytes with checker `python3 -c "open('<an existing temp folder>/sentinel','w')"`; stdout `"error"` starts `ledger_stale` and names `rebuild`, exit 2, no `sentinel`, `ledger.jsonl` is byte-identical and no `ledger.db` exists. Run `ledger.py --repo <repo> rebuild`, then rerun; stdout shows `"skipped": true`, and no two `gate` lines of `ledger.jsonl` share an `id`.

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
- Honoring the pipeline tier knob (tier C skips the spec inspection). This slice starts the `spec` and
  `spec-inspection` phases on every run, and the `dashboard-match` phase on every spec that holds a
  formula (R-GATE-09); the tier knob joins with the later phases (I-18, F-8).
- Turning inspection findings into ledger `item` rows ("every finding closes", I2). The report file
  holds the findings; the item rows join in a later slice (I-18).
- Killing the checker's grandchildren on timeout. The driver kills the child it started.
- Repairing the ledger. The driver refuses a record and an index that are out of step (R-GATE-13);
  `ledger.py rebuild` repairs the index, and a record with a duplicated id belongs to `ledger.py`'s own
  spec.
- Answering after a signal that kills the driver itself. The catch-all of R-GATE-05 covers the faults
  the driver can catch.

## Open questions
- Should `--force` re-ask the inspecting model on `spec-inspection`? Default: yes, through the workflow
  arg `force_inspection`; the driver itself never resumes an inspection (R-GATE-02).
- Report size cap, and in which unit? Default: 65 536 raw bytes of stdout + 4 096 raw bytes of stderr,
  as R-GATE-03 states, so a report of undecodable bytes can store about three times the cap; the other
  fix F-7 offered (cut the decoded text at a character boundary within 65 536 stored bytes) is not
  taken, because the raw rule is one slice to check and the claims doc already assumes it.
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
  record, the relay only orders the phases (I-16), and revision 3 adds the cross-check of the JSON
  `exit` against `process_exit` (R-GATE-09).
- Should the driver pass through the checker's exit code instead of mapping to 0/1/2? Default: no; in
  checker and inspection mode a caller can read the code alone, a resume-only caller must read
  `skipped` as well (R-GATE-02, F-2), and `checker.exit` keeps the original (I-17).
- `ledger.py` commits the db row before it appends the jsonl line; a failed append after a successful
  commit leaves one store ahead. Default: the repair stays out of scope here and belongs to
  `ledger.py`'s own spec; the driver probes `ledger_unwritable` before running anything, and the next
  run now refuses with `ledger_stale` (R-GATE-13) instead of building on the gap.
- Should the driver run `ledger.py rebuild` by itself when the index lags the record, instead of
  refusing with `ledger_stale` (the other fix F-1 offered)? Default: no; the refusal fails closed, is
  one command to check, keeps the driver's write set and its single subprocess call site (D8), and a
  record with a duplicated id could not be rebuilt anyway.
- Two branches that each append rows give the merged record two lines with one id, which
  `ledger.py rebuild` cannot replay; an `item_close` line the index has not applied leaves a finding
  open there. Default: out of scope here and logged for `ledger.py`'s own spec (ids that survive a
  merge, a repair command); the driver refuses the duplicate with `ledger_stale`, and the unapplied
  close only makes resume answer `skip: false`, an extra run and never a false skip.
- Should `dashboard: false` be allowed on a spec with `Formula:` lines, say with a ledger row that
  records the skip (the other fix F-8 offered)? Default: no; the workflow throws (R-GATE-09), and a
  caller who wants no formula gate removes the formulas from the spec.
- Should `scripts_dir` default to the folder that holds `pipeline.workflow.js` (the other fix F-14
  offered)? Default: no, the arg is required; a missing arg is one throw to check, and whether a
  workflow script can learn its own folder is a property of the runner, not of this plugin.
- Should R-GATE-11 parse clustered interpreter options such as `-Ic` or `-Im`? Default: no; a cluster
  is skipped as one flag and the next element names the checker, and the workflow never writes one.
- Should model names and paths follow a pattern so that each reaches the driver as one shell word?
  Default: not in this slice beyond the slug pattern and the blank-name refusal; callers pass plain
  model names and repo-relative paths without blanks.
- The pin line rule now stands in two specs (R-GATE-12 here, R-DASH-03 in the dashboard-match spec).
  Which governs when they drift? Default: each tool follows its own spec, and a change to the line
  rule must change both specs in one commit; R-GATE-12 alone also calls a control character in
  `<path>` malformed, a case where nothing joins and the checker decides either way.
- Should a pinned pull record that exists but cannot be read refuse the run (`input_unreadable`)
  instead of giving the reading `unreadable`? Default: no; R-GATE-12 never refuses on a pin, the
  checker runs and reports the unreadable record itself.
