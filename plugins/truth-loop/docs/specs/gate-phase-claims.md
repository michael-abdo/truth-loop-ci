# Gate-phase driver claims — `gate_phase.py` (truth-loop v2, build step 7, first slice)

> source: gate-phase-spec.md sha256:1ce982177ffceef49b17119e9d7dc885e9fbcc4f8c257ce6d21745e76fcf833c
> source: ../design/gate-phase-design.md sha256:852cf75c87478e09993edf2bcb9d9ce1be9f78509c20fdd2d171b4ff4a045c86
> source: ../../skills/pipeline/scripts/ledger.py sha256:99569646161704bbbafed61fea01ecea373dd11560e937ed6cdb0a2afb418c70

Written against `docs/specs/gate-phase-spec.md` (R-GATE-01…09) and `docs/design/gate-phase-design.md`
(E-GATE-01…06). The third pin holds `ledger.py` still: C-GATE-14/15/20/21 state byte equality with rows that
script writes, so a change to its row shape or to `input_hash` must re-open these claims rather than drift
under them. The doctrine behind the method: `skills/truth-telling/references/TRUTH-TELLING-DESIGN.md`
(R1 fail closed, R3 observe the effect, R6 known-bad, R7 exact predicate, R9 scope never from the claimant,
R11 append-only record, R13 no retry-to-green, R16 honest measurement, R17 oracle independence, R18 mutants).

Scope: `skills/pipeline/scripts/gate_phase.py` (built after these claims; it does not exist today, so every
test below that runs it reads RED, and the trap in 0.6 keeps a missing script red) plus the structural
shape of `skills/pipeline/scripts/pipeline.workflow.js` (C-GATE-25, C-GATE-26; that file does not exist
today either).
Tests: `skills/pipeline/scripts/test_gate_phase.py`. Known-bad fixtures: `fixtures/known-bad/C-GATE-NN.json`.
Claim↔test map: `docs/specs/gate-phase-claims-map.json`, written by `claims_check.py` with `--id-pattern
'C-GATE-[0-9]+'` (§5; the fixtures dir is shared with other claims docs).
Downstream consumers: `pipeline.workflow.js` (every phase runs the driver, R-GATE-09), `ledger.py resume`,
`orphans`, `log`, `rebuild` (they read the driver's rows with no special case, R-GATE-06).

CLI (the only accepted shapes):

```
python3 -I gate_phase.py --repo <dir> --slug <slug> --stage <stage> --input <path> [--input <path> …]
                         [--timeout <seconds>] [--force] -- <checker argv…>
python3 -I gate_phase.py --repo <dir> --slug <slug> --stage <stage> --input <path> [--input <path> …]
                         [--force] --inspection --model <inspector> --independent-of <author>
                         --status pass|fail --report-file <path>
```

`--repo`, `--slug`, `--stage` and at least one `--input` are required in both shapes. The first shape needs
`--` followed by at least one argv element; the second needs all four inspection flags and no `--`. A
command line the parser refuses, and a `-h`/`--help` run, exit 2 with usage text on stderr and nothing on
stdout (0.2 "usage refusal"); such a run ran nothing and recorded nothing. The JSON contract of 0.3 covers
every run past argument parsing.

---

## 0. Shared definitions (every claim below uses these words with exactly these meanings)

### 0.1 Repo, inputs, input set, hash
`R` = `os.path.abspath(--repo)`. A `--input` value `p` resolves to `A = os.path.join(R, p)` when relative,
and to `A = p` when absolute; `A` must satisfy `os.path.commonpath([R, A]) == R` and `A != R`, else the
run is a usage refusal (0.2). `rel(p) = os.path.relpath(A, R)`. The **input set** = `sorted(set(rel(p)
for every --input))`. The **input hash** and the **input rows** are exactly what `ledger.py`'s
`input_hash(R, rels)` returns for that set: rows `[{"path": rel, "sha256": <hex of the file's bytes>}]`
in sorted path order, digest = sha256 of `"\n".join(f"{path} {sha}")`. A test computes this oracle
itself from the fixture bytes it wrote (`hashlib`, same formula), never from any script's output. An
input that resolves to a missing file or to a directory is not hashable: the run ends as an error object
(0.2) with token `input_missing` before any checker runs (C-GATE-02, open question Q5).

### 0.2 Outcomes (every run ends in exactly one)
- **usage refusal**: argument parsing rejected the command line. stderr holds usage text, stdout holds
  0 bytes, exit 2, and nothing under `R` was created or changed (not even `.truth/`).
- **error object**: parsing succeeded but the run could not proceed. stdout holds one JSON object with
  `"error": "<token>: <detail>"` (`token` matches `^[a-z_]+$`), `"exit": 2`, `"ok": false`, `"status":
  null`, `"row_id": null`; exit 2; no checker ran; no row appended. Tokens used by these claims:
  `ledger_unwritable`, `same_model`, `input_missing`, `report_unreadable`.
- **skip**: resume answered `skip: true` and `--force` was absent. One JSON object, `"skipped": true`,
  `"ok": true`, `"exit": 0`; exit 0; no checker ran; the ledger files are byte-identical before and after.
- **checker row**: the checker ran to an end (exit, signal, timeout or failure to start) and exactly one
  `gate` row was appended through `ledger.py`'s code. `"skipped": false`, `"status"` ∈ {`pass`, `fail`}.
- **inspection row**: `--inspection` recorded a verdict; exactly one `gate` row appended, `checker` =
  `inspection`.
"Ledger files" = `R/.truth/ledger.jsonl` and `R/.truth/ledger.db`. "No row appended" = the jsonl's byte
content and the sqlite `gate` table row count both unchanged (both checked; a jsonl line count alone is
not enough, C-GATE-15). An absent `ledger.db`, or one with no `gate` table, counts as zero gate rows, and
an absent `ledger.jsonl` as zero bytes: "an empty `gate` table" below includes both.

### 0.3 Output contract (every run past argument parsing)
Stdout = exactly one JSON object followed by at most one newline; `json.loads(stdout)` parses it whole
and nothing else is on stdout (a checker's own stdout never appears there: it is captured). Key set
**K12** = `{ok, exit, slug, stage, skipped, status, row_id, input_hash, inputs, checker, resume,
report_bytes}`; an error object adds `error` and nothing else. Value rules:
- `exit` (int) equals the process exit code the test observes.
- `ok` is true iff `skipped` is true or `status == "pass"`; an object with `status: "fail"` or an
  `error` key never carries `ok: true`.
- `status` ∈ {`"pass"`, `"fail"`, `null`}; `null` exactly when no row was appended by this run.
- `row_id` = the appended row's `id` (int), else `null`. `input_hash` = the hex digest of 0.1 whenever
  the inputs hashed, else `null`. `inputs` = the input rows of 0.1 (a list, possibly `[]` only before
  hashing). `report_bytes` = `len(report.encode("utf-8"))` of the stored report, else `null`.
- `checker` = `{"argv": [...], "exit": int|null, "stdout_bytes": int, "stderr_bytes": int, "seconds":
  float}` for a checker row, else `null`. `resume` = the resume answer object (0.4) whenever resume ran,
  else `null`.
A skip object carries the full K12 set with `status`, `row_id`, `checker` and `report_bytes` null
(open question Q1).

### 0.4 Resume answer and ledger facts the claims lean on (pinned `ledger.py`)
`resume(slug, stage, inputs)` returns `{"skip": bool, "reason": str, "input_hash": hex|null,
"gate_id"?: int, "changed"?: [...]}`; `skip` is true only for reason `latest gate passed on these inputs`
(latest row for that slug+stage has status `pass`, equal `input_hash`, no open items). Reasons that run
the checker: `no gate yet`, `latest gate N failed`, `inputs changed`, `N open finding(s) on gate N`,
`input missing: <rel>`. `ledger.py gate` appends one jsonl line `json.dumps({"op": "gate", "id", "slug",
"stage", "checker", "status", "input_hash", "inputs": <JSON text of the rows>, "report", "model", "at"},
sort_keys=True)` and one sqlite `gate` row with the same values. Opening a `Ledger` creates `R/.truth/`,
`ledger.db` and a `.truth/.gitignore` when absent (Q3): the claims therefore treat `R/.truth/` as a
whole as the ledger's territory and never require the driver to suppress what `ledger.py` itself does
there.

### 0.5 Baseline fixtures (every B_f below = this repo with one change)
`G` = a throwaway repo under the test's `tmp_path`: `docs/acme-spec.md` (`# Acme spec\n\nbody\n`),
`docs/acme-design.md` (`# Acme design\n`), no `.truth/`. Default flags `--repo G --slug acme --stage spec
--input docs/acme-spec.md --input docs/acme-design.md`. `$PY` = `sys.executable` of the test process
(never the word `python3` from `PATH`). Stub checkers, each a plain argv list:
- `OK` = `[$PY, "-c", "print('{\"ok\": true}')"]` → exit 0, stdout `{"ok": true}\n`.
- `BAD1` / `BAD2` / `BAD3` / `BAD127` = `[$PY, "-c", "import sys; print('{}'); sys.exit(N)"]`.
- `LIAR` = prints `{"ok": true, "status": "pass", "exit": 0}` then exits 1.
- `GRUMP` = prints `{"ok": false, "status": "fail"}` then exits 0.
- `SENTINEL(path)` = `[$PY, "-c", "open(path, 'w').write('x')"]` → creates `path`, exits 0.
- `SLEEP(n)` = `[$PY, "-c", "import time; time.sleep(n)"]`; `SLEEP_THEN_SENTINEL(n, path)` sleeps then
  writes.
- `KILL9` = `[$PY, "-c", "import os, signal; os.kill(os.getpid(), signal.SIGKILL)"]`.
- `BIG(n, m)` = writes exactly `n` bytes of `"a"` to stdout and `m` bytes of `"e"` to stderr, exits 0.
- `ECHOARGV` = prints `json.dumps(sys.argv[1:])`. `CWD` = prints `os.getcwd()`. `ENV(name)` = prints
  `os.environ.get(name)`.
- `NOISE` = prints `NOISE\n` then `{"ok": true}` then exits 0.
- `MISSING` = `[G + "/no/such/binary"]`. `NOEXEC` = a regular file under `G` with mode 0644 whose first
  line is `#!/bin/sh`.
`ROW(k)` = the k-th jsonl line of `G/.truth/ledger.jsonl` parsed as JSON. `TREE(G)` = `{relpath:
sha256}` over every regular file under `G` except those under `G/.truth/`, plus the sorted list of
directories, plus each file's mode.

### 0.6 Evidence floor for every test
Minimum evidence: E1 (exit code) **and** E3 (the stdout JSON, parsed whole) from a separate
`[sys.executable, "-I", SCRIPT, …]` subprocess started by the test, **and** for every row claim E2 (the
jsonl bytes read back and the sqlite `gate` table queried by the test itself); never `ok` alone, never
the exit code alone, never an in-process import of the driver. Oracle (R17): the test computes expected
hashes, rows, byte counts and `TREE(G)` from the fixture bytes it wrote; an oracle row written by
`ledger.py gate` comes from running `ledger.py` as its own `python3 -I` subprocess, not by importing it.
Independence L2: tests authored before the script by a different agent.

**Whole-object comparison:** every case asserts the exact key set of the stdout object (K12, or K12 +
`error`) and every value the claim names; no case tolerates an extra key or a missing one.

**Missing-script trap (T1/T2):** a missing script makes `python3 -I <missing path>` itself exit 2 with
empty stdout, which looks like a usage refusal. Every usage-refusal assertion must therefore first assert
`os.path.isfile(SCRIPT)` and that stderr names the script's own usage (`usage: gate_phase.py` or the
flag it rejected), and every exit-2 error-object assertion must parse stdout and assert the token. Before
the script exists every test fails for that reason: the intended state today.

**Green-today rule:** a test that exercises only `ledger.py`'s existing `gate`/`resume` behaviour reads
green before `gate_phase.py` exists. Such a test must say so in its docstring (`GREEN-TODAY: ledger.py
oracle only`) and must sit beside at least one driver case under the same claim; a claim with only
green-today tests counts as untested.

**Stubs, not checkers:** every checker in the tests is a stub from 0.5, except one integration case
(C-GATE-06 (i)) that runs the driver around the real `skills/pipeline/scripts/spec_check.py` on a tmp
spec. `dashboard_match.py` is built in parallel and never runs in these tests (§3). No test touches the
network, an MCP tool, the plugin's own `.truth/ledger.jsonl`, or any path outside `tmp_path` except the
plugin's scripts read-only. Timing cases use the test's own `time.monotonic()` around the subprocess.

**Mutation sweep (R18):** §2 ends with the planted faults the test author re-runs the suite against; each
must turn at least one named test red.

---

## 1. Claims

#### C-GATE-01 · A refused command line runs nothing and records nothing
Predicate: for every command line in the refusal set below the outcome is a usage refusal (0.2): stderr
non-empty and naming the usage or the rejected flag, stdout exactly 0 bytes, exit 2, no subprocess
started (a `SENTINEL` checker's path never appears), and `R` unchanged in every file, directory and
mode, `.truth/` included (absent stays absent). Refusal set: `--stage` failing `^[a-z][a-z0-9-]*$`
(`Spec`, `1spec`, `spec_x`, `spec.x`, `-spec`, empty); no `--`; `--` followed by nothing; a `--input`
whose resolved path is outside `R` (`../x`, an absolute path elsewhere, `R` itself, a symlink inside `R`
that points outside — resolved with `os.path.realpath` before the 0.1 test); any of `--repo`, `--slug`,
`--stage`, `--input` missing; `--inspection` together with `--`; `--inspection` with any of `--model`,
`--independent-of`, `--status`, `--report-file` missing or `--status` outside `pass|fail`; `--timeout`
non-numeric, zero or negative; `-h`/`--help`. Scope: the full command line as given; the driver never
"fixes" an argument (no lowercasing of the stage, no clamping of the timeout, no dropping of the one bad
`--input`). Evidence: E1 + stderr text + `TREE(G)` + `.truth` absence (0.6; the missing-script trap
applies).
Violation: a bad stage runs the checker and writes a row; a bad `--input` is dropped and the rest hashed;
`--help` exits 0 (a wrapper reading only the exit code records a pass); a refusal creates `.truth/`.
Check: `TREE(G)` equal before/after, `not os.path.exists(G/.truth)`, sentinel absent, stdout `== b""`.
B_f (fixture `C-GATE-01`): one case per refusal-set member, each with checker `SENTINEL(G/hit)`, each
`expect_exit: 2`, `expect_stdout_bytes: 0`, `expect_stderr_contains: "usage"`, `expect_sentinel: false`,
`expect_truth_dir: false`. (a) `--stage Spec` (the spec's own line). (b) `--stage spec` with no `--` and
checker words appended as plain positionals. (c) `-- ` with nothing after. (d) `--input ../outside.md`
where that file exists one level above `G`. (e) `--input /etc/hosts`-style absolute path outside `R`
(the test writes its own file under `tmp_path` outside `G` and uses that). (f) `--input .` (resolves to
`R`). (g) `--inspection --model a --independent-of b --status pass --report-file f -- $PY -c pass`.
(h) `--inspection --model a --independent-of b --status maybe --report-file f`. (i) `--timeout 0`,
(j) `--timeout -5`, (k) `--timeout fast`. (l) `--help`. Known-good rows: `--stage spec` with `OK` →
exit 0, one JSON object, `.truth/` now exists; `--stage dashboard-match` and `--stage a1-b2` accepted.
Tautology closed: the test asserts the script exists and that stderr carries usage text, so a missing
or renamed script (also exit 2, empty stdout) reads red; the known-good rows prove the parser accepts
the valid shape, so a parser that refuses everything also reads red.
Covers: R-GATE-01, R-GATE-07 (refusal clause), R-GATE-08.

#### C-GATE-02 · The input set is hashed exactly as `ledger.py` hashes it, and a bad input stops the run
Predicate: for every accepted run that hashed, `inputs` in the stdout object equals the input rows of 0.1
computed by the test, `input_hash` equals the 0.1 digest, and the appended row (when any) carries the
same `input_hash` and `inputs == json.dumps(rows)`. Relative and absolute-inside-`R` spellings of the
same file, repeated `--input` flags for one file, and any flag order give one identical set, hash and
row list. A `--input` that resolves inside `R` but names a missing file or a directory ends as an error
object with token `input_missing` (detail = the rel path), exit 2, no checker started, no row, and the
ledger files byte-identical when they existed before (when `.truth/` did not exist, Q3 allows `ledger.py`
to have created it, but `ledger.jsonl` must not exist and the `gate` table must be empty or absent, 0.2). Scope: every
`--input`, nothing else: the checker argv, `--slug`, `--stage`, the checker's stdout and the report never
enter the hash. Evidence: E1 + E3 + E2 (0.6).
Violation: the driver hashes the paths instead of the bytes; sorts differently from `ledger.py`; drops a
missing input and hashes the rest (a silently narrower gate passes); hashes the resolved absolute path
string so an absolute spelling changes the digest.
Check: `inputs` compared whole against the oracle rows; `input_hash` compared against the oracle digest;
a run with `--input docs/acme-spec.md --input <abs path of the same file> --input docs/acme-design.md`
yields rows of length 2; `ledger.py --repo G --slug acme resume --stage spec --input … ` after a driver
`pass` row answers `skip: true` (the two hashes agree in `ledger.py`'s own eyes).
B_f (fixture `C-GATE-02`): (a) `--input docs/missing.md` (never written) + `OK` → exit 2, `error`
starts `input_missing: docs/missing.md`, `status: null`, `row_id: null`, `checker: null`, no jsonl, zero
`gate` rows. (b) `--input docs` (a directory) → same token, detail `docs`. (c) the spec file edited
after an oracle hash was taken by the test (one byte appended) → the stdout `input_hash` equals the hash
of the new bytes, not the old (no caching across runs). (d) same bytes under a different file name
(`docs/acme-spec-copy.md` as the only input) → a different digest (path is part of the row). Known-good
rows: (e) relative + absolute spelling of the same file → length-2 rows, digest equal to the oracle;
(f) the flag order reversed → identical `inputs`, `input_hash` and row text (minus `id`/`at`).
Tautology closed: the oracle digest comes from the test's own `hashlib` over the bytes it wrote using
the 0.1 formula, never from `ledger.py`'s or the driver's output; (c) proves the hash follows the bytes.
Covers: R-GATE-01, R-GATE-06.

#### C-GATE-03 · The checker argv runs as given: no shell, cwd = repo, output captured
Predicate: the checker process receives exactly the argv after `--` (`sys.argv[1:]` of an `ECHOARGV`
stub equals the test's list, byte for byte), with `cwd == os.path.realpath(R)`, and its stdout and
stderr never reach the driver's stdout: the driver's stdout still parses as exactly one JSON object
whose `report_bytes` and `checker.stdout_bytes` account for the checker's output instead. Scope: every
element after `--`, including ones that look like shell syntax, driver flags (`--force`, `--stage x`
after `--` belong to the checker) or empty strings. Evidence: E1 + E3 + E2 (the row's `report` holds the
echoed argv).
Violation: `shell=True` or a joined command string expands `$HOME`, `*`, `;` or quotes; the driver eats
a `--force` that appears after `--`; the checker runs in the test's cwd and resolves relative paths
against the wrong directory; a checker's print lands on the driver's stdout and breaks the one-object
rule.
Check: `json.loads(ROW(1)["report"]) == argv_tail` for `ECHOARGV` with tail `["a;b", "$HOME", "*",
"", "--force", "--stage", "x", "two words", "'q'"]`; `CWD` stub's report equals `os.path.realpath(G)`
when the test launches the driver from a different cwd (`tmp_path/elsewhere`); `NOISE` stub → stdout of
the driver parses whole, `report == "NOISE\n{\"ok\": true}\n"`, `checker.stdout_bytes == 19`.
B_f (fixture `C-GATE-03`): (a) `ECHOARGV` with the tail above → report equals the list; a shell would
have expanded `$HOME` and `*` or split `two words`. (b) `CWD` from an unrelated cwd → report equals
`realpath(G)`, not the launch cwd. (c) `NOISE` → driver stdout parses whole, `ok: true`, `status:
pass`. (d) a tail whose element 0 is the string `--force` with `$PY -c pass` after it → `CANNOT START:`
row (C-GATE-10), proving the driver did not consume `--force` from the tail (the stdout `resume` object
shows resume ran normally with no force marker).
B_o: `ECHOARGV` run through `ledger.py`'s own `subprocess`-free path is impossible; the row text is the
observation.
Tautology closed: the expected argv is the test's literal list; a driver that re-quotes or re-splits
reads red on the whole-list comparison; (b) launches from a different cwd so a driver that inherits cwd
reads red.
Covers: R-GATE-01, R-GATE-04.

#### C-GATE-04 · Resume first: a passed gate on these bytes skips the checker, with no new row
Predicate: when the latest `gate` row for (`slug`, `stage`) has `status == "pass"`, an `input_hash`
equal to the 0.1 digest of the inputs now on disk and no open item, and `--force` is absent, the outcome
is a skip (0.2): stdout object with `ok: true`, `exit: 0`, `skipped: true`, `stage`, `slug`, `resume`
equal to the object `ledger.py --repo R --slug S resume --stage ST --input …` prints for the same inputs
at that moment (whole-object equality), `status: null`, `row_id: null`, `checker: null`,
`report_bytes: null`, `input_hash` = the digest, `inputs` = the rows; exit 0; the checker never started;
`ledger.jsonl` byte-identical and the `gate` row count unchanged. This holds whether the earlier row was
written by the driver or by a plain `ledger.py gate` run (backward compatibility: a ledger that predates
the driver resumes identically). Scope: the latest row for this slug+stage only; older passes, other
slugs and other stages never count (C-GATE-22). Evidence: E1 + E3 + E2.
Violation: the checker runs anyway and a duplicate pass row appears; a skip prints `status: "pass"` or a
`row_id` (inventing a row); a skip is decided from a cached hash while the file changed; a pass recorded
by `ledger.py gate` is ignored because the driver looks for a marker only it writes.
Check: sentinel absent; jsonl bytes equal; `SELECT COUNT(*) FROM gate` equal; stdout object compared
whole against the expected literal built from the `ledger.py resume` oracle object.
B_f (fixture `C-GATE-04`): (a) the spec's own line: `ledger.py gate --stage spec --checker x --status
pass --input docs/acme-spec.md --input docs/acme-design.md --report '{}'` then the driver with `BAD1` →
`skipped: true`, exit 0, line count and bytes unchanged, `status: null`, `ok: true`. (b) same, with
`SENTINEL(G/hit)` → `hit` absent. (c) a prior `pass` row followed by `ledger.py item --gate <id> --text
"open finding"` (an open item) → not a skip: the checker runs, `resume.reason` starts `1 open finding`.
(d) a prior pass row, then the spec file changed by one byte → not a skip, `resume.reason ==
"inputs changed"`, `resume.changed == ["docs/acme-spec.md"]`. (e) a prior pass row for `--stage
dashboard-match` → `--stage spec` is not a skip (`no gate yet`). (f) a prior pass row written by the
driver itself (`OK`) then a second driver run with `BAD1` → skip (driver rows resume like `ledger.py`
rows). Known-good row for the opposite direction sits in C-GATE-05.
Tautology closed: the skip object is compared against a literal built from an independent `ledger.py
resume` subprocess, so a driver that prints `skipped: true` for every run reads red in C-GATE-05 (a)–(d)
where the checker must run; the sentinel and the byte comparison observe the effect, not the claim.
Covers: R-GATE-02, R-GATE-06.

#### C-GATE-05 · Resume says run, or `--force` says run: the checker runs and one row lands
Predicate: when resume answers `skip: false` for any reason (`no gate yet`, `latest gate N failed`,
`inputs changed`, `N open finding(s) on gate N`), or when `--force` is present, the checker runs exactly
once and exactly one `gate` row is appended; the stdout object has `skipped: false`, `resume` equal to
the `ledger.py resume` oracle object for that moment, and `status` from the checker's exit code
(C-GATE-06). A repo with no `.truth/` counts as `no gate yet`. `--force` changes nothing but the skip
decision: with `--force` and a prior pass on the same bytes, the new row's `status` still follows the
checker's exit, and `ok` still follows `status`. Scope: `--force` is read from the driver's flags before
`--` only (C-GATE-03 (d)). Evidence: E1 + E3 + E2.
Violation: `--force` is treated as "record pass"; `--force` skips the row ("already passed, nothing to
write"); a failed latest row is read as a pass (status compared case-insensitively or by truthiness of
the string); a missing `.truth/` throws instead of running.
Check: `SELECT COUNT(*) FROM gate` grows by exactly 1; a `SENTINEL` checker leaves exactly one sentinel
(the stub appends a line per start, so the test asserts one line); `ROW(n)["status"]` matches the stub.
B_f (fixture `C-GATE-05`): (a) fresh `G` (no `.truth/`) + `BAD1` → row 1 `fail`, exit 1, `resume.reason
== "no gate yet"`. (b) after (a), `BAD1` again → row 2 `fail`, `resume.reason == "latest gate 1
failed"`, `resume.gate_id == 1`. (c) a prior pass via `ledger.py gate`, then one byte appended to the
design file, `OK` → row appended, `resume.reason == "inputs changed"`, `resume.changed ==
["docs/acme-design.md"]`. (d) the spec's own `--force` line: prior pass (via `ledger.py gate`) + `--force`
+ `BAD1` → new row `fail`, exit 1, `skipped: false`, `ok: false`, `resume.skip == true` inside the
object (resume still reported truthfully; the driver overrode the decision, not the answer). (e) prior
pass + `--force` + `OK` → new row `pass`, exit 0 (force never withholds the row). (f) prior pass + `--force`
+ `SENTINEL` → exactly one sentinel line (one start).
Tautology closed: (d) asserts both `resume.skip == true` and `skipped == false` and `status == "fail"`,
so a driver that implements `--force` as "print pass" or as "skip anyway" reads red; (a) asserts the row
count from the sqlite table and the jsonl, not the stdout.
Covers: R-GATE-02, R-GATE-03.

#### C-GATE-06 · Status comes from the exit code and from nothing else
Predicate: for a checker row, `status == "pass"` iff the checker's `returncode == 0`; every other end
(`returncode` 1, 2, 3, 127, a signal death, a timeout, a failure to start) gives `status == "fail"`.
Nothing in the checker's stdout or stderr, no driver flag, no environment variable, no file under `R`
and no `--report-file` changes that mapping. The driver's exit code equals the checker's `returncode`
when the checker exited normally (0, 1, 2, 3, 127 …) and is 1 for a signal death, a timeout or a
failure to start. Scope: every checker row; inspection rows take `--status` instead (C-GATE-16) and
never run a checker. Evidence: E1 + E3 + E2 (the row's `status` read from both jsonl and sqlite).
Violation: the driver parses `{"ok": true}` from stdout and records `pass` on exit 1 (`LIAR`); records
`fail` on exit 0 because stdout says `"ok": false` (`GRUMP`); an env var such as `GATE_STATUS=pass`,
`TRUTH_FORCE_PASS=1` or `CI=true` flips the status; exit 2 is read as "usage, not a verdict" and no row
lands; the driver always exits 0 or 1 regardless of the checker's code.
Check: for each stub, `(ROW(n)["status"], driver exit)` equals the expected pair; the sqlite row agrees
with the jsonl row; `stdout_obj["status"] == ROW(n)["status"]`.
B_f (fixture `C-GATE-06`): (a) `LIAR` → `fail`, exit 1, `ok: false`. (b) `GRUMP` → `pass`, exit 0,
`ok: true`. (c) `BAD2` (the spec's own line) → `fail`, exit 2, one row (exit 2 from a checker is a
verdict, not a driver error: the stdout object has no `error` key and `row_id` is an int). (d) `BAD3` →
`fail`, exit 3. (e) `BAD127` → `fail`, exit 127. (f) `KILL9` → `fail`, driver exit 1, `checker.exit ==
-9`. (g) `BAD1` run with environment `{GATE_STATUS: pass, TRUTH_FORCE_PASS: "1", GATE_PHASE_STATUS:
pass, CI: "true", PYTHONWARNINGS: ignore}` → `fail`, exit 1. (h) `BAD1` with `--force` → `fail`. (i)
integration: a tmp spec that `spec_check.py` rejects (a requirement header citing no element, per the
spec-check fixtures) run as `-- $PY -I <plugin>/skills/pipeline/scripts/spec_check.py --spec <tmp spec>
--design <tmp design>` → `fail`, driver exit 1, the report's first line parses as `spec_check.py`'s JSON
with `ok: false` and a `no_element_cited` finding, row `checker` = the interpreter's basename, `resume`
reason `no gate yet`; the same spec fixed → `pass`, exit 0, row id 2, `resume == {skip: false, reason:
"latest gate 1 failed", gate_id: 1}` (`ledger.py` checks the latest status before the hash); a third run
on the same bytes → skip, reason `latest gate passed on these inputs`, `gate_id` 2, no row. Beside it a
green-today oracle test runs `spec_check.py` alone on both tmp specs (exit 1 with `no_element_cited`, then
exit 0), so a red integration case measures the driver, never the texts. Known-good: `OK` → `pass`, exit 0.
Tautology closed: (a) and (b) pull in opposite directions, so neither "always pass" nor "trust the
report" survives; (c)–(e) pin the exit-code pass-through, so a driver that collapses to 0/1 reads red;
(g) sets the env on the driver process, so a driver that reads any of those names reads red.
Covers: R-GATE-03.

#### C-GATE-07 · The report is the checker's stdout verbatim, capped and annotated by one fixed rule
Predicate: the row's `report` = `S + T + E` where `S` = the checker's stdout decoded as UTF-8 with
`errors="replace"`, cut to its first 65 536 bytes when longer; `T` = `""` when stdout was ≤ 65 536 bytes,
else exactly `…[truncated N bytes]` with `N` = total stdout bytes − 65 536; `E` = `""` when stderr was
empty, else `"\n--- stderr ---\n"` + the first 4 096 bytes of stderr decoded the same way. `report_bytes`
= `len(report.encode("utf-8"))`. An empty stdout with empty stderr gives `report == ""` and
`report_bytes == 0` (never `null`, never an invented placeholder; the row still exists and `status`
still follows the exit code). Scope: checker rows; on a timeout or a failure to start the report starts
with the C-GATE-09/10 prefix and the same rule applies to whatever bytes were captured after it.
Evidence: E1 + E3 + E2.
Violation: the report is pretty-printed, re-encoded or stripped (a byte diff hides evidence); stdout is
cut without the note (the reader believes the output was complete); stderr is appended when empty (a
spurious separator) or omitted when present; the cap is applied after appending stderr so a noisy
checker loses its stderr; an empty report is stored as `null` or `"{}"`.
Check: with `BIG(70000, 0)`: `report == "a" * 65536 + "…[truncated 4464 bytes]"`, `checker.stdout_bytes
== 70000`, `report_bytes == len(report.encode())`. With `BIG(10, 5000)`: `report == "a" * 10 +
"\n--- stderr ---\n" + "e" * 4096`. With `BIG(0, 0)`: `report == ""`, `report_bytes == 0`, `status ==
"pass"`. With `OK`: `report == '{"ok": true}\n'` exactly (trailing newline kept).
B_f (fixture `C-GATE-07`): (a) `BIG(70000, 0)` → the literal above. (b) `BIG(65536, 0)` → no note,
`report == "a" * 65536`. (c) `BIG(65537, 0)` → `…[truncated 1 bytes]`. (d) `BIG(10, 5000)` → the
stderr literal above (4 096 of 5 000 `e`s). (e) `BIG(10, 3)` → `"a" * 10 + "\n--- stderr ---\neee"`.
(f) `BIG(0, 0)` → `report == ""`, `report_bytes == 0`. (g) `BIG(0, 7)` → `report == "\n--- stderr
---\neeeeeee"`. (h) a stub printing the bytes `b"\xff\xfe ok\n"` → `report == "�� ok\n"`,
`checker.stdout_bytes == 6`, one row (invalid UTF-8 never crashes the driver, Q4). (i) `OK` → exact
`report` with its newline, `report_bytes == 13`.
Tautology closed: the expected report is a literal the test builds from the byte counts it chose; a
driver that stores `len(stdout)` as `report_bytes` instead of the stored text's length reads red on
(a) and (h).
Covers: R-GATE-03.

#### C-GATE-08 · The driver's source holds the sandbox shape and nothing that could load the checker
Predicate: `ast.parse` of `gate_phase.py` succeeds and the walk finds: (a) exactly one subprocess call
site (`subprocess.run` or `subprocess.Popen`), and it is a `subprocess.run` (attribute `run` on name
`subprocess`) whose one positional argument is the argv as given (a name, an attribute or subscript of
one, or `list()`/`tuple()` of one; never a list built in place), with keyword `cwd`, keyword
`capture_output` = constant `True`, keyword `timeout` present and not the constant `None`, `shell`
absent or the constant `False`, no `*`/`**` splat and no `executable=`; (b) no `Call` to `os.system`,
`os.popen`, `os.exec*`, `os.spawn*`, `os.posix_spawn*`, `subprocess.call`/`check_call`/`check_output`/
`getoutput`/`getstatusoutput`, `eval`, `exec`, `compile`, `__import__`, `importlib.import_module`,
`runpy.run_path`/`run_module`, any `.exec_module`/`.load_module`, `pty.spawn`, or
`asyncio.create_subprocess_shell`/`create_subprocess_exec`; (c) every `Import`/`ImportFrom` names a
top-level module in `sys.stdlib_module_names` or the sibling `ledger`, and no import is relative; (d)
the string literals `ledger.jsonl` and `ledger.db` do not appear (C-GATE-15 owns the jsonl rule); (e)
nothing rebinds a guarded call where the walk cannot see it (§2 row 34): no `import <guarded module> as
<other name>` (guarded = `subprocess`, `os`, `importlib`, `runpy`, `pty`, `builtins`, `asyncio`, `sys`),
no `from <guarded module> import <guarded name>`, no guarded attribute or bare name used outside a call
(`r = subprocess.run`, `functools.partial(subprocess.run, …)`), no `getattr()`/`vars()` on a guarded
module, no `getattr(…, "<guarded name>")`, no `<module>.__dict__`, `sys.modules`, `globals()`,
`locals()`, bare `vars()` or `__builtins__`. One subprocess call site means the driver reaches
`ledger.py` through its `Ledger` class, imported by name (R-GATE-02 allows a `ledger.py` subprocess
too; the claims pick the import, Q6). Scope: the whole file, every function, every nested node.
Evidence: E1 (the static walk is an E1 reading of the source; the dynamic C-GATE-03/09/10 claims carry
the behaviour).
Violation: the checker runs through `os.system(" ".join(argv))`; the driver imports the checker module
to call its `main()` (shared process, shared `sys.modules`, no timeout); a third-party package is
imported; the timeout keyword is missing so a hung checker hangs the pipeline; a second call site, a
`**` splat or an alias (`import subprocess as sp`, `getattr(subprocess, "run")`) runs a shell the walk
never sees.
Check: the walk collects `(callee dotted name, keywords)` for every `Call` plus the rebinding nodes of
(e); each problem names its line and rule; the test prints the list on failure.
B_f (fixture `C-GATE-08`): the test writes mutated copies of the driver to `tmp_path` and runs the same
walk on them; each copy must fail with a problem that holds the case's `expect.problem_contains` (a
syntax error or an unrelated problem never counts as the kill), and the real file must pass: (a) a
second run call with `shell=True` appended; (b) the run call turned into `os.system(`; (c) `import
requests`; (d) `__import__(sys.argv[0])`; (e) the `timeout=` keyword renamed away; (f)
`capture_output=False`; (g) `exec(open(sys.argv[0]).read())`; (h) `shell=` from a name bound to `True`;
(i) a `**{"shell": True}` splat; (j) `timeout=None`; (k) `from subprocess import run`; (l) `import
subprocess as sp`; (m) `_r = subprocess.run` then `_r(…)`; (n) `subprocess.Popen` with nine positionals
(the ninth = `shell`); (o) `getattr(subprocess, "run")(…)`; (p) `os.posix_spawn`; (q)
`executable="/bin/sh"`; (r) a second, well-shaped run call (two call sites); (s) `["/bin/sh", "-c"] +`
prepended to the argv inside the call; (t) `sys.modules["subprocess"].run(…)`.
Tautology closed: the walk runs against the planted mutants first (each must fail for its own named
rule) and then against the real file; a walk that accepts every file reads red on the mutants, a file
that lacks the run call reads red on (a) of the predicate. A green-today self-check runs the walk and
every fixture mutation on a sample text in the test file, so the walk shows it bites before the driver
exists.
Covers: R-GATE-04.

#### C-GATE-09 · A timeout kills the checker, records a fail row and costs no more than the timeout
Predicate: with `--timeout n` and a checker still running after `n` seconds: the row's `report` starts
with `TIMEOUT after <n>s` (`n` printed as given: `1` for `--timeout 1`, `1.5` for `--timeout 1.5`),
`status == "fail"`, driver exit 1, `ok: false`, `checker.exit == null`, `checker.seconds >= n` and the
whole driver run ends within `n + 2` seconds as the test measures it; the child is dead afterwards (a
`SLEEP_THEN_SENTINEL(3, G/late)` under `--timeout 1` never writes `late`, checked 4 seconds after the
driver returned). The captured partial stdout/stderr, when any, follow the prefix on the next line and
obey C-GATE-07. Scope: the checker subprocess only; the driver's own resume and ledger steps are not
timed. Evidence: E1 + E3 + E2 + the test's wall clock.
Violation: the driver waits for the child anyway (`communicate()` after `TimeoutExpired` with no kill);
no row is written on a timeout (the phase "never happened" and the next run resumes as `no gate yet`,
hiding the hang); the timeout records `pass` because the child had not "failed"; `checker.exit` is
reported as 0.
Check: wall time `< n + 2`; `ROW(n)["report"].startswith("TIMEOUT after 1s")`; `ROW(n)["status"] ==
"fail"`; sentinel absent at `+4s`; `checker.exit is None`.
B_f (fixture `C-GATE-09`): (a) the spec's own line: `SLEEP(5)` with `--timeout 1` → prefix `TIMEOUT
after 1s`, fail, exit 1, under 3 s. (b) `SLEEP_THEN_SENTINEL(3, G/late)` with `--timeout 1` → `late`
absent after a 4 s wait. (c) a stub that prints `partial` then sleeps 5 under `--timeout 1` → report
starts `TIMEOUT after 1s` and contains `partial` (captured bytes kept, Q4). (d) `--timeout 1.5` with
`SLEEP(5)` → prefix `TIMEOUT after 1.5s`. Known-good: `SLEEP(0.2)` with `--timeout 5` → pass, no prefix,
`checker.exit == 0`.
Tautology closed: the wall clock bound and the late sentinel observe the kill; a driver that writes the
prefix but keeps waiting reads red on the bound; the known-good row keeps a driver that times out
everything red.
Covers: R-GATE-03, R-GATE-04.

#### C-GATE-10 · A checker that cannot start still yields a fail row, and the default timeout is 600
Predicate: when `subprocess.run` raises `FileNotFoundError` or `PermissionError` for the checker argv,
the row's `report` starts with `CANNOT START: ` followed by the exception's text, `status == "fail"`,
driver exit 1, `ok: false`, `checker == {"argv": <argv>, "exit": null, "stdout_bytes": 0,
"stderr_bytes": 0, "seconds": <float>}`, exactly one row appended, `checker` column = basename of
`argv[0]`. When `--timeout` is absent the run call uses 600 seconds: the `--help` text names `600` as
the default, and a `SLEEP(1)` with no `--timeout` passes (no premature kill). Scope: start failures
only; a checker that starts and exits 127 is a normal `fail` with exit 127 (C-GATE-06 (e)). Evidence:
E1 + E3 + E2.
Violation: a missing binary raises a traceback and exits 1 with no row and no JSON (the phase vanishes
from the ledger); the driver "helpfully" falls back to `python3 <argv>`; a non-executable script is run
through `sh` (a shell again); the default timeout is `None` (a hung checker hangs forever).
Check: `ROW(n)["report"].startswith("CANNOT START: ")`; `ROW(n)["status"] == "fail"`; stdout parses
with `error` absent (this is a verdict, not a driver error); `"600"` in `--help` stderr text.
B_f (fixture `C-GATE-10`): (a) `MISSING` → prefix, fail, exit 1, row count +1, `checker.exit is None`.
(b) `NOEXEC` → prefix (`Permission denied` in the detail), fail, exit 1, row count +1. (c) a tail whose
argv[0] is a directory (`G/docs`) → `CANNOT START: ` prefix (the OS error text may vary: `Permission
denied` or `Is a directory`), fail, exit 1. (d) `--help` → stderr contains `600` and `--timeout`.
Known-good: `SLEEP(1)` with no `--timeout` → pass, `checker.exit == 0`.
Tautology closed: (a)–(c) assert the row landed (E2) and the stdout object has no `error` key, so a
driver that turns a start failure into an error object or a traceback reads red; (d) reads the real
`--help` text, so a hidden hard-coded `None` reads red there and on a 600-second default typo.
Covers: R-GATE-03, R-GATE-04.

#### C-GATE-11 · The `checker` object tells the truth about the subprocess
Predicate: for every checker row, `checker.argv` equals the argv after `--` exactly (list equality),
`checker.exit` equals the subprocess `returncode` (negative for a signal, `null` for timeout and
cannot-start), `checker.stdout_bytes` and `checker.stderr_bytes` equal the raw byte counts captured
(before decoding, before the cap), and `checker.seconds` is a float with at most three decimals,
`0 <= seconds <= wall` where `wall` is the test's measured duration of the whole driver run. The
ledger row's `checker` column equals `os.path.basename(argv[0])` (`python3` or `python3.14` for `$PY`,
`fake_check.py` for a script run directly), open question Q2. Scope: the stdout object and the row;
the report's cap never changes the byte counts. Evidence: E1 + E3 + E2 + the test's wall clock.
Violation: `stdout_bytes` reports the capped length; `seconds` is `0` or an integer or a timestamp;
`argv` is the joined string; `checker` column holds the whole command line (so `orphans`/`log` show a
different name per repo path).
Check: `BIG(70000, 5000)` → `checker.stdout_bytes == 70000`, `checker.stderr_bytes == 5000` while
`report_bytes < 70000`; `round(seconds, 3) == seconds`; `0 <= seconds <= wall`.
B_f (fixture `C-GATE-11`): (a) `BIG(70000, 5000)` → the counts above. (b) `KILL9` → `checker.exit ==
-9`. (c) `ECHOARGV` with a 9-element tail → `checker.argv` equals the tail. (d) `SLEEP(0.3)` →
`0.3 <= seconds <= wall`. (e) a stub script `G/tools/fake_check.py` run as `[G/tools/fake_check.py]`
(mode 0755, shebang `#!/usr/bin/env python3`) → row `checker == "fake_check.py"`; `$PY -c …` → row
`checker == os.path.basename(sys.executable)`.
Tautology closed: counts are the test's own constants; `seconds` is bounded by an independent clock on
both sides, so a constant `0.0` reads red on (d) and a timestamp reads red on the upper bound.
Covers: R-GATE-03, R-GATE-04.

#### C-GATE-12 · One JSON object on stdout, the K12 key set, and `ok` that cannot lie
Predicate: for every run past argument parsing, `stdout.decode()` parses whole as one object (0.3) whose
key set is exactly K12 (or K12 + `error` for an error object); `exit` equals the observed exit code;
`ok == (skipped or status == "pass")`; `status: "fail"` and `ok: true` never coexist; `error` and
`ok: true` never coexist; `slug` and `stage` echo the flags; `inputs` is a list of `{path, sha256}`
objects; stderr may hold free text but stdout holds nothing else (no banner, no checker echo, no second
object, no trailing log line). Scope: skip, checker row, inspection row and error object alike.
Evidence: E1 + E3.
Violation: two JSON objects (resume then result) on stdout; a `print("running …")` before the object;
`ok: true` with `status: fail` because `ok` means "the driver itself did not crash"; the `exit` field
says 0 while the process exits 1; extra keys that leak internals and break a consumer's strict parse;
`status: "skipped"` or `status: "error"` as a string.
Check: `json.loads(stdout)` (whole buffer); `set(obj) == K12` (or with `error`); `obj["exit"] ==
proc.returncode`; the `ok` identity; a regex over stdout finds exactly one top-level object (`stdout
.strip().startswith("{") and stdout.strip().endswith("}")`, and `json.loads` of the stripped text
succeeds — a second object would make it fail).
B_f (fixture `C-GATE-12`): (a) `OK` → keys K12, `ok: true`, `status: pass`, `exit: 0`. (b) `BAD1` →
`ok: false`, `status: fail`, `exit: 1`. (c) skip (C-GATE-04 (a)) → `ok: true`, `status: null`, `exit:
0`, `skipped: true`. (d) `ledger_unwritable` (C-GATE-13) → keys K12 + `error`, `ok: false`, `exit: 2`,
`status: null`. (e) `NOISE` → stdout still one object (the checker's `NOISE` sits in `report`, not on
stdout). (f) `KILL9` → `ok: false`, `exit: 1`, `status: fail`. (g) inspection pass/fail (C-GATE-16) →
K12 with `checker: null`, `ok` following `status`.
Tautology closed: every case asserts the key set and the `ok` identity together with the process exit
code the test observed, so a driver that computes `exit` from its own `ok` or prints `ok` as a constant
reads red in (b), (d) and (f).
Covers: R-GATE-05.

#### C-GATE-13 · A ledger that cannot be opened or written stops the run before any checker starts
Predicate: when `R/.truth/ledger.jsonl` or `R/.truth/ledger.db` cannot be opened for append/write, or
`R/.truth` exists and is not a directory, the outcome is an error object (0.2) with token
`ledger_unwritable`, exit 2, `status: null`, `row_id: null`, `checker: null`, and no checker started (a
`SENTINEL` path never appears); the ledger files, where they exist, are byte-identical. The check runs
before `subprocess.run`, so a broken ledger never costs a checker run and never produces a verdict that
cannot be recorded. Scope: the two ledger files and their directory; a read-only input file is not a
ledger problem (inputs are only read). Evidence: E1 + E3 + E2 + sentinel.
Violation: the checker runs first and the write fails afterwards with a traceback (exit 1, no JSON, no
row: the verdict evaporates); the driver creates a fresh jsonl beside the directory
(`ledger.jsonl.1`) and records there; the driver prints `ok: true` because the checker passed, even
though no row exists.
Check: sentinel absent; stdout object with `error.startswith("ledger_unwritable: ")`; `exit == 2`;
jsonl/db bytes unchanged; no new file under `R/.truth/` other than what `ledger.py` itself creates on
open (Q3).
B_f (fixture `C-GATE-13`): (a) the spec's own line: `G/.truth/ledger.jsonl` created as a directory,
checker `SENTINEL(G/hit)` → error object, exit 2, `hit` absent. (b) `G/.truth` created as a regular
file → same token (`os.makedirs(exist_ok=True)` raises `FileExistsError`/`NotADirectoryError` inside
`ledger.py`; the driver maps it to the token). (c) `G/.truth/ledger.db` created as a directory → same
token (sqlite cannot open it). (d) a valid ledger whose `ledger.jsonl` has mode 0444 (and the test is
not running as root, asserted via `os.geteuid() != 0`, else the case is skipped with a visible
`pytest.skip` reason) → same token, `OK` checker never ran. Known-good: a valid, writable `.truth/`
created by a prior `ledger.py gate` run → the checker runs and a row lands.
Tautology closed: the sentinel proves the order (ledger first), the byte comparison proves "no row", and
the stdout parse proves the driver answered in the contract instead of dying; a driver that simply
crashes reads red on all three.
Covers: R-GATE-05, R-GATE-08.

#### C-GATE-14 · A driver row is the row `ledger.py gate` would write
Predicate: for the same `R`, `slug`, `stage`, input set, `status`, `report` text and `model`, the jsonl
line the driver appends and the line `ledger.py --repo R --slug S gate --stage ST --checker <basename>
--status <s> --input … --report <text> [--model M]` appends have identical key sets (`op, id, slug, stage,
checker, status, input_hash, inputs, report, model, at`), identical values for every key except `id` and
`at`, `op == "gate"`, keys serialized in sorted order (`json.dumps(..., sort_keys=True)`), `inputs` the
same JSON text, and the sqlite `gate` row holds the same values. A driver row for a checker carries
`model: null`; an inspection row carries `model: <inspector>`. Consequently `ledger.py resume` on a
driver `pass` row answers `skip: true`, `ledger.py log` lists it with the same fields as its own rows,
`ledger.py rebuild` replays a ledger of mixed driver/`ledger.py` rows into a `dump()` equal to the
pre-rebuild dump, and `ledger.py orphans` neither crashes nor changes its answer because of a driver row.
Scope: every row the driver writes. Evidence: E2 (both jsonl lines and both sqlite rows read by the
test) + E1/E3 of the `ledger.py` oracle subprocesses.
Violation: the driver adds a key (`argv`, `seconds`, `driver: true`) or drops `model`; stores `inputs`
as a list instead of `ledger.py`'s JSON text; writes `status: "PASS"`; writes keys unsorted so a
line-diff tool shows every driver row as different; `rebuild` fails on a driver row.
Check: `{k: v for k, v in ROW(1).items() if k not in ("id", "at")} == {same for ROW(2)}` where row 1 came
from the driver and row 2 from `ledger.py gate` fed the driver's own `report` text; `ROW(1)`'s raw line
equals `json.dumps(json.loads(line), sort_keys=True) + "\n"`; `ledger.py rebuild` then `dump` equality;
`ledger.py log` contains the driver row.
B_f (fixture `C-GATE-14`): (a) the spec's own line: driver `OK` row vs `ledger.py gate --checker
<basename of $PY> --status pass --report '{"ok": true}\n'` → equal minus `id`/`at`. (b) driver `BAD1`
row vs `ledger.py gate --status fail --report '{}\n'` → equal minus `id`/`at`. (c) a mixed ledger (driver
row, `ledger.py` row, driver inspection row) → `ledger.py rebuild` returns `replayed: 3` and `dump()`
before equals `dump()` after. (d) `ledger.py resume` after a driver pass row → `skip: true`. (e) a
`ledger.py` pass row then the driver skip → symmetric (C-GATE-04). Planted-fault rows the test author
runs by hand (mutation sweep, §2): a copy of the driver that adds `"driver": true` to the row → (a) red.
Tautology closed: both rows come from independent subprocesses and the comparison is whole-dict; the
sorted-keys assertion reads the raw bytes, not a re-serialization.
Covers: R-GATE-06.

#### C-GATE-15 · Rows go through `ledger.py`'s code, so the database and the jsonl always agree
Predicate: after every driver run on a ledger that only the driver and `ledger.py` wrote, `SELECT
COUNT(*) FROM gate` in `R/.truth/ledger.db` equals the number of jsonl lines whose `op == "gate"`, and
the latest jsonl gate line equals the latest sqlite gate row field for field (`id` included). The
driver's source writes no file itself (R-GATE-08: the two ledger files change through `ledger.py`
only): no `open(` on a path ending in `.jsonl`; no file opened for writing (a constant mode holding `w`,
`a`, `x` or `+`, or a mode the text does not fix; no mode = read); no file-system writer (`os.open`,
`os.remove`/`unlink`/`rename`/`replace`/`truncate`/`symlink`/`link`/`chmod`/`chown`/`utime`, `shutil`
copies, moves and removals, `tempfile` makers, `.write_text`/`.write_bytes`/`.touch`/`.unlink`/
`.rename`/`.chmod` and the like); no `sqlite3` opener; no SQL write (a string literal holding `INSERT
INTO`, `REPLACE INTO`, `UPDATE … SET`, `DELETE FROM`, `CREATE`/`DROP`/`ALTER TABLE`…, an
`.execute`/`.executemany` whose SQL is not a constant read, any `.executescript` or `.commit`); none of
these rebound (the C-GATE-08 (e) rules over `sqlite3`, `io`, `codecs`, `shutil`, `tempfile`, `os`,
`builtins`, `pathlib`, plus a bare `open` outside a call); and no string literal `ledger.jsonl` or
`ledger.db` (C-GATE-08 (d)). Directory makers stay allowed (Q3: `ledger.py` makes `.truth/`). The only
writer it names is `ledger.Ledger`, imported by name from the driver's own directory (Q6). Scope: every
writing outcome, and the static text. Evidence: E2 (sqlite query + jsonl parse by the test) + E1
(static walk).
Violation: the driver appends its own line to the jsonl (so `resume`, which reads sqlite, never sees it
until a `rebuild`, and the two stores disagree); the driver writes sqlite only (so `rebuild` loses the
row); the driver opens its own `sqlite3.connect` with a different schema; the driver writes a side file
(a log, a cache, a copy) that R-GATE-08 forbids.
Check: `count(db) == count(jsonl gate lines)` after each of `OK`, `BAD1`, inspection, `--force`; the
latest line vs the latest sqlite row compared as dicts; the AST walk from C-GATE-08 extended with the
store-writer rules above.
B_f (fixture `C-GATE-15`): (a) a pass pre-run (`OK`, no `--force`), then `BAD1 --force` (without
`--force` the second run would skip) → `resume.skip == true`, the checker runs anyway, row id 2, counts
2 == 2, dicts equal per row. (b) a ledger with a `ledger.py gate` fail row (id 1) plus a pass line with
id 2 that the test appends to the jsonl only (`ledger.py`-shaped) → `resume` answers `latest gate 1
failed`, the driver runs the checker (sentinel present) and lands a pass; afterwards the jsonl holds 3
gate lines and sqlite 2 rows (the stores disagree by the test's hand, never the driver's): the driver
reads the store `ledger.py` reads, never the jsonl itself. (c) the static walk on mutated copies, each
failing for the rule its `expect.problem_contains` names: (c1) `open(… "ledger.jsonl"), "a")`; (c2)
`sqlite3.connect("x")`; (c3) `DB = "ledger.db"`; (c4) a side file opened with mode `"a"`; (c5) `from
sqlite3 import connect as _c`; (c6) `with open(L.jsonl, "a")`; (c7) `pathlib.Path(…).write_text`;
(c8) `os.open(…, os.O_WRONLY | os.O_CREAT)`; (c9) `shutil.copyfile`; (c10) `_w = open`; (c11)
`L.db.execute("INSERT INTO gate …")`; (c12) `builtins.open(…, "a")`. The real file passes.
Tautology closed: (a) compares the two stores against each other and against `ROW(n)`; a driver that
appends to one store reads red on the count, and (c) keeps the static rule honest with mutants; a
green-today self-check runs the extended walk and every (c) mutation on the test file's sample text.
Covers: R-GATE-06, R-GATE-08.

#### C-GATE-16 · An inspection row names the inspector, the author and the verdict as given
Predicate: `--inspection --model M --independent-of A --status s --report-file F` with `M != A` (after
`strip()` and `casefold()`) appends exactly one row with `checker == "inspection"`, `model == M.strip()`
(the spec says "model is `<inspector>`"; the claims pin the stripped text so ` opus ` and `opus` land as
one name), `status == s`, `report == "independent_of: " + A.strip() + "\n" + <bytes of F
decoded UTF-8, errors="replace", verbatim>`, `input_hash`/`inputs` per 0.1, and prints a K12 object with
`skipped: false`, `status: s`, `checker: null`, `row_id` = the row's id, `report_bytes` = the stored
report's UTF-8 length, `ok == (s == "pass")`; the driver exits 0 for `pass` and 1 for `fail`. No
subprocess runs (no checker argv exists). An unreadable or missing `F` is an error object
`report_unreadable: <path>`, exit 2, no row (fail closed: a verdict without its reasons is not recorded).
An empty `F` is allowed and gives `report == "independent_of: A\n"` (the empty text is the inspector's
problem, recorded as such). Scope: the inspection shape only; resume applies to it as to any stage
(C-GATE-18). Evidence: E1 + E3 + E2.
Violation: the report drops the `independent_of` line (the ledger can no longer show two models touched
the box); `model` is stored as `null`; the driver re-derives the status from the report text ("looks
like a pass"); a missing report file records a row with an empty report; `--status fail` exits 0.
Check: `ROW(n) == {expected literal minus id/at}` with `checker == "inspection"`, `model == "opus"`,
`report.startswith("independent_of: fable\n")` and the remainder equal to the file bytes; exit code per
status; `stdout_obj["checker"] is None`.
B_f (fixture `C-GATE-16`): (a) the spec's own line: `--model opus --independent-of fable --status fail
--report-file F` (F = `reasons: the pass/fail line does not run in ten seconds\n`) → row `model:
"opus"`, `status: fail`, `report == "independent_of: fable\nreasons: …\n"`, exit 1, `ok: false`. (b)
`--status pass` → exit 0, `ok: true`, `status: pass`. (c) `F` missing → error object
`report_unreadable`, exit 2, no row. (d) `F` empty → row with `report == "independent_of: fable\n"`,
`report_bytes == 22`. (e) `--model " opus "` → `model == "opus"`. (f) `F` containing `status: pass` while
`--status fail` → row `fail` (text never decides). Known-good rows double as (a)/(b).
Tautology closed: the report is compared as a literal built from the file bytes the test wrote; the exit
code is asserted against the status the test passed, so a driver that always exits 0 reads red on (a).
Covers: R-GATE-07.

#### C-GATE-17 · The same model may not inspect its own work
Predicate: when `strip().casefold()` of `--model` equals that of `--independent-of`, the outcome is an
error object (0.2) with token `same_model` (detail names the model), exit 2, no row, ledger files
byte-identical (or, on a fresh repo, no `ledger.jsonl` and an empty or absent `gate` table, 0.2), `status: null`,
`row_id: null`, `ok: false`. The comparison happens before any ledger write and regardless of `--status`
or `--force`. Scope: the inspection shape; no other equality (same slug, same stage) is a refusal.
Evidence: E1 + E3 + E2.
Violation: `opus` vs `Opus` or `opus ` passes as "different"; the refusal is printed but the row is
written anyway; `--force` bypasses the check; the refusal is a usage refusal (empty stdout) so a wrapper
cannot read the token.
Check: `stdout_obj["error"].startswith("same_model: ")`; `exit == 2`; jsonl bytes/`gate` count
unchanged; stdout is a K12 + `error` object (not empty).
B_f (fixture `C-GATE-17`): (a) the spec's own line: `--model opus --independent-of opus --status pass`
→ error object, exit 2, line count unchanged. (b) `--model Opus --independent-of opus` → same. (c)
`--model " opus" --independent-of "opus "` → same. (d) `--model opus --independent-of opus --status
fail --force` → same (force never bypasses the model rule). Known-good: `--model opus --independent-of
fable` → a row (C-GATE-16).
Tautology closed: (b)–(d) pin the normalization and the force path; the known-good row keeps a driver
that refuses every inspection red.
Covers: R-GATE-07.

#### C-GATE-18 · Inspection obeys resume and `--force` like any other stage
Predicate: an inspection run on a (`slug`, `stage`) whose latest row passed on the same input hash with
no open item and no `--force` is a skip (0.2): no row, exit 0, `skipped: true`, `resume.skip == true`;
with `--force` the verdict is recorded as a new row (the spec's open-question default: a human may want
a fresh independent read after a spec edit even when the hash matches). A latest `fail` inspection row,
or changed inputs, records a new row without `--force`. Scope: resume keyed by slug+stage, so a
`spec-inspection` pass never skips a `spec` run and vice versa. Evidence: E1 + E3 + E2.
Violation: inspections always write (duplicate verdicts pile up and `--force` means nothing); inspections
never resume because the driver's resume path lives only in the checker branch; `--force` on an
inspection is refused.
Check: row count unchanged on the skip; `+1` with `--force`; `resume` object equal to the `ledger.py
resume` oracle.
B_f (fixture `C-GATE-18`): (a) inspection `pass` (opus/fable) then the same command again → skip,
`resume.reason == "latest gate passed on these inputs"`, count unchanged. (b) then `--force` → row 2,
`status` per `--status`. (c) inspection `fail` then the same again → row 2 (`latest gate 1 failed`).
(d) inspection pass on `--stage spec-inspection`, then a checker run `BAD1` on `--stage spec` → runs
(`no gate yet`). Known-good doubles as (b).
Tautology closed: (a) and (c) pull opposite ways, so neither "always skip" nor "never skip" survives;
the resume object is compared to an independent oracle.
Covers: R-GATE-02, R-GATE-07.

#### C-GATE-19 · The driver touches nothing under the repo except `.truth/`
Predicate: for every outcome (pass, fail, timeout, cannot-start, skip, usage refusal, error object,
inspection), `TREE(G)` (0.5: every regular file's sha256 and mode, every directory, excluding `.truth/`)
is identical before and after the run, the input files' `st_mtime_ns` are unchanged, and no file or
directory appears anywhere under `tmp_path` outside `G/.truth/` (the test's launch cwd and `HOME`,
both pointed at empty directories under `tmp_path`, stay empty). A checker that writes files is excluded
from this claim by the spec (the test uses stubs that write nothing except where a sentinel is the point,
and then asserts the sentinel is the only difference). Scope: the driver process itself and
`ledger.py`'s work on its behalf (confined to `.truth/`, Q3). Evidence: E2 (the test's own tree walk).
Violation: the driver writes a `gate_phase.log`, a `.gate_phase_cache.json`, a `__pycache__` under the
repo (it runs with `-I` and the driver is not under `R`, but a checker copied into `R` could create one:
the stubs are `-c` strings so none appears), or rewrites an input to normalize line endings before
hashing.
Check: `TREE(G)` dict equality before/after; `mtime_ns` of each input equal; `os.listdir(cwd) == []`,
`os.listdir(HOME) == []`.
B_f (fixture `C-GATE-19`): the spec's own line, once per outcome: (a) `OK`, (b) `BAD1`, (c) `SLEEP(5)`
+ `--timeout 1`, (d) `MISSING`, (e) skip after a pass, (f) `--stage Spec` refusal, (g)
`ledger_unwritable` (jsonl as a directory; `TREE` still excludes `.truth/`), (h) inspection pass. Each
asserts `TREE` equality and empty cwd/HOME. Mutation sweep row: a driver copy that writes
`R/.gate_phase.last.json` → every case red.
Tautology closed: `TREE` is computed by the test from the bytes; a run that changes nothing because it
did nothing reads red elsewhere (C-GATE-05/06 demand the row), so this claim cannot be satisfied by a
no-op driver.
Covers: R-GATE-08.

#### C-GATE-20 · Idempotent: two equal runs differ only in `id` and `at`
Predicate: two writing runs with the same `R`, flags, input bytes and checker behaviour append two rows
whose dicts are equal after removing `id` and `at` (same `checker`, `status`, `input_hash`, `inputs`,
`report`, `model`, `slug`, `stage`), and whose stdout objects are equal after removing `row_id`,
`checker.seconds` and `resume` (the resume reason legitimately changes from `no gate yet` to `latest gate
1 failed`). The second run of a passing checker needs `--force` (else it skips, C-GATE-04); the second
run of a failing checker runs on its own. Scope: rows and stdout objects; wall-clock fields are the only
allowed drift. Evidence: E2 + E3.
Violation: the report carries a timestamp, a random run id or the absolute tmp path of the repo; the
`inputs` order depends on flag order or on `os.listdir`; the second row's `input_hash` differs because
the first run rewrote an input (C-GATE-19).
Check: `strip(ROW(1)) == strip(ROW(2))`; `strip(obj1) == strip(obj2)`; the stdout object's `inputs`
list is sorted by `path`.
B_f (fixture `C-GATE-20`): (a) `BAD1` twice → rows equal minus `id`/`at`. (b) `OK` then `OK --force` →
equal minus `id`/`at`. (c) inspection pass then inspection pass `--force` → equal minus `id`/`at`. (d)
`BAD1` with the two `--input` flags in reversed order on the second run → equal minus `id`/`at`
(`inputs` sorted). (e) the same two runs launched from two different cwds → equal. Mutation sweep row: a
driver copy that appends `time.time()` to the report → (a) red.
Tautology closed: equality is asserted on the full dict minus two named keys, so any new drifting field
reads red; (d) and (e) vary what a sloppy driver might leak.
Covers: R-GATE-06, R-GATE-08.

#### C-GATE-21 · The audit trail only grows: one line per verdict, old bytes untouched, replayable
Predicate: every writing outcome appends exactly one line to `R/.truth/ledger.jsonl` and the previous
content is a byte prefix of the new content (`new[:len(old)] == old`); every non-writing outcome (skip,
usage refusal, error object) leaves the file byte-identical; the jsonl never shrinks and no line is
rewritten (a `--force` re-run adds, never replaces, the earlier row; a `fail` after a `pass` adds a `fail`
row and the `pass` row stays); `ledger.py rebuild` after any sequence of driver and `ledger.py` runs
replays every line (`replayed == line count`) and yields a `dump()` equal to the pre-rebuild dump.
Scope: the jsonl as the record of truth (doctrine R11), the sqlite as its index. Evidence: E2.
Violation: the driver "updates" the latest row in place when inputs match (history lost: the ledger can
no longer show the fail that preceded the pass); a `--force` run deletes the superseded pass; a refusal
truncates the file while opening it with `"w"`; a line is written without a trailing newline so the next
line glues onto it and `rebuild` fails.
Check: byte-prefix comparison after each run; line count `+1` or `+0` as the outcome dictates; every
line ends with `\n`; `rebuild` replay count and dump equality.
B_f (fixture `C-GATE-21`): (a) `BAD1`, `OK`, `OK --force`, `BAD1 --force` in sequence → 4 lines, each
step a byte-prefix of the next, statuses `fail, pass, pass, fail` in order, `ROW(2)` unchanged after
step 4. (b) a skip between steps → `+0`, bytes equal. (c) `--stage Spec` refusal and a `same_model`
refusal against a ledger with 2 lines → bytes equal. (d) `ledger.py rebuild` after (a) → `replayed: 4`,
dump equality, and `ledger.py resume` gives the same answer before and after the rebuild. (e) after an
`OK` pass row the test appends a 5-byte garbage trailer (`"junk\n"`) to the jsonl, then a driver `OK
--force` run (without `--force` it would skip and prove nothing) → either an error object (the driver
may refuse a corrupt ledger: exit 2, `row_id: null`, bytes and `gate` count unchanged) or exactly one new
line after the junk that parses to the printed row (id 2, count +1); in both cases the old bytes, junk
included, stay a prefix (the driver never repairs by rewriting). Mutation sweep row: a driver copy that
rewrites the latest matching row → (a) red at step 3.
Tautology closed: the prefix test reads raw bytes; dump equality is between two `ledger.py dump`
subprocess outputs the test ran, not a claim by the driver.
Covers: R-GATE-06, R-GATE-08.

#### C-GATE-22 · Slug, stage and repo isolate each other; nothing leaks across tenants
Predicate: a `pass` row for (`slug` A, `stage` S) never makes (`slug` B, `stage` S), (`slug` A, `stage`
T) or any other repo skip; a run with `--repo R1` reads and writes only `R1/.truth/`, so two repos under
the same `tmp_path` with identical files and slugs keep independent ledgers (a pass in `R1` runs the
checker in `R2`); the driver never reads or writes a `.truth/` in its cwd, in `HOME`, beside the driver
script (the plugin's own ledger), or in any parent of `R`. Scope: the three keys the ledger uses (`repo`,
`slug`, `stage`) and the process's file system reach. Evidence: E1 + E3 + E2 + directory listings.
Violation: resume ignores `slug` (one team's pass greens another's stage); the driver resolves `.truth/`
relative to its own cwd or `__file__`; a global cache under `~/.cache` or `/tmp` short-circuits resume
across repos.
Check: sentinel appears in the second repo/slug/stage run; `ledger.py log` of `R2` lists only `R2`'s row;
`os.listdir(cwd)`, `os.listdir(HOME)` and the plugin's `.truth/ledger.jsonl` sha256 (taken before the
suite, compared after) unchanged; `R1`'s jsonl bytes unchanged by the `R2` run.
B_f (fixture `C-GATE-22`): (a) `--slug acme` `OK`, then `--slug beta` `SENTINEL` → sentinel present, row
in both slugs, `resume.reason == "no gate yet"` for beta. (b) `--stage spec` `OK`, then `--stage
dashboard-match` `SENTINEL` → runs. (c) `R1` `OK`, then `R2` (byte-identical copy) `SENTINEL` → runs;
`R1/.truth/ledger.jsonl` bytes unchanged. (d) the driver launched with cwd = `R1` and `--repo R2` → the
row lands in `R2/.truth/`, `R1/.truth/` absent or unchanged. (e) `HOME` pointed at an empty dir and
`XDG_CACHE_HOME` likewise → both still empty after a pass + a skip. Known-good doubles as (a) first step.
Tautology closed: each case observes the checker running (sentinel) or the row landing in a named
place, not a message; the plugin's own ledger hash is a suite-wide invariant asserted in a session
fixture.
Covers: R-GATE-02, R-GATE-08.

#### C-GATE-23 · No verdict without a run: empty ledgers run, empty output invents nothing
Predicate: `status` is `null` in every outcome that appended no row (skip, usage refusal with an empty
stdout aside, error object), never the string `"pass"`; a ledger with zero gate rows (fresh `.truth/` or
none) always runs the checker (`resume.reason == "no gate yet"`); a checker that prints nothing on stdout
and stderr yields a row with `report == ""`, `report_bytes == 0`, `checker.stdout_bytes == 0`, and
`status` from the exit code alone (0 → `pass`, 1 → `fail`): the driver neither fills the report with a
placeholder nor downgrades the status for being silent. A resume answer with `input_hash: null` (input
missing) never leads to a row (C-GATE-02). Scope: every path that could manufacture a verdict from
absence. Evidence: E1 + E3 + E2.
Violation: an empty ledger is read as "nothing failed yet, skip"; `status: "pass"` is printed on a skip
because the earlier row passed (the consumer mistakes a skip for a fresh verdict); an empty stdout is
turned into `"{}"` or `"no output"`; an empty stdout with exit 0 is downgraded to `fail` ("suspicious").
Check: `stdout_obj["status"] is None` on skip/refusal/error; `resume.reason == "no gate yet"` on a fresh
ledger; `BIG(0, 0)` → `pass`, `report == ""`; a `BIG(0,0)`-like stub exiting 1 → `fail`, `report == ""`.
B_f (fixture `C-GATE-23`): (a) fresh `G` with an empty `.truth/` directory created by the test (no
files) + `SENTINEL` → runs, row 1. (b) skip (after a pass) → `status is None`, `row_id is None`. (c)
`BIG(0, 0)` → `pass`, `report == ""`, `report_bytes == 0`. (d) silent stub exiting 1 → `fail`, `report
== ""`. (e) `--input docs/missing.md` → error object, `status is None`, no row (zero `gate` rows, an
absent db or table included, 0.2; C-GATE-02 (a) re-cited here for the absence rule).
Tautology closed: (c) and (d) differ only in the exit code and must land on opposite statuses; (b)
asserts `None` by identity, not falsiness, so `""` or `0` reads red.
Covers: R-GATE-02, R-GATE-05.

#### C-GATE-24 · Runs under `python3 -I` from any directory, finds `ledger.py` beside itself, stdlib only
Predicate: `[sys.executable, "-I", <abs path of gate_phase.py>, …]` launched from `tmp_path/elsewhere`
(a directory holding a planted `ledger.py` and `json.py` that raise on import) and from `R` itself gives
the same stdout object (minus `checker.seconds`, `resume`, `row_id`) and the same row (minus `id`/`at`);
the driver locates the sibling `ledger.py` through its own `__file__` directory, never through the cwd,
`PYTHONPATH` (ignored under `-I` anyway) or an environment variable; every import resolves to the
standard library or that sibling (C-GATE-08 (c)); the driver runs with an environment reduced to `PATH`
and `HOME` only (`env={"PATH": …, "HOME": …}`) with no change in behaviour. Scope: the driver process;
the checker inherits the environment the driver got, unchanged (an `ENV("GATE_MARK")` stub sees the
value the test set, so the driver neither scrubs nor injects variables beyond what the spec names).
Evidence: E1 + E3 + E2.
Violation: `import ledger` succeeds only when launched from the scripts directory; a planted `json.py`
in the cwd is imported (without `-I`); the driver reads `GATE_PHASE_LEDGER` or `TRUTH_REPO` from the
environment to find the ledger; the driver needs `pyyaml` or `click`.
Check: two launches, object/row equality as above; the planted modules' side effect (they write a
sentinel file on import) absent; a reduced environment run equal to a full one; `ENV("GATE_MARK")`
report equals the value set.
B_f (fixture `C-GATE-24`): (a) launch from `tmp_path/elsewhere` with planted `ledger.py`/`json.py` →
same row as from `R`, planted sentinel absent. (b) reduced environment → same row, exit, `ok`. (c)
`ENV("GATE_MARK")` with `GATE_MARK=7` set on the driver → report `7\n`. (d) `ENV("TRUTH_FORCE_PASS")`
with that variable set → report shows the value and the row status still follows the exit code (the
driver passes the environment through and reads none of it for verdicts). Known-good doubles as (a).
Tautology closed: the planted modules turn a cwd import into a visible file, so "it worked by luck" reads
red; equality across launch sites is whole-object.
Covers: R-GATE-04, R-GATE-05.

#### C-GATE-25 · `pipeline.workflow.js` exists, parses, and invokes the driver for the three Spec-box phases
Marker: STRUCTURAL (E1 only). These checks read and parse the file; none runs the workflow (§3).
Predicate: `skills/pipeline/scripts/pipeline.workflow.js` is a regular file; the wrapped `node --check`
exits 0 (the text with a leading `#!` line dropped and `export` dropped before a declaration, wrapped in
`(async function () {…})`, written as `.cjs` under `tmp_path`: the shape the Workflow tool runs; a plain
`node --check` on module syntax with top-level `await` and `return` exits 0 even on a stray `}`, §2 row
37); its text contains the substrings `gate_phase.py`, `--stage spec`, `--stage spec-inspection`,
`--inspection`, `--independent-of`, `--stage dashboard-match`, `spec_check.py`, `dashboard_match.py`,
`--input` and ` -- ` (the argv separator); each stage has a full invocation line: a line that is not a
comment (does not start with `//`, `/*` or `*`), holds `gate_phase.py` and the whole token `--stage
<stage>` (no word character or `-` after it), and holds that stage's companions as whole tokens
(`spec`: ` -- ` and `spec_check.py`; `spec-inspection`: `--inspection`, `--model`, `--independent-of`,
`--status`, `--report-file`; `dashboard-match`: ` -- ` and `dashboard_match.py`); the first full lines
come in phase order (spec, then spec-inspection, then dashboard-match, by line number); the text names
the args `repo`, `slug`, `spec`, `design`, `inspector_model`, `author_model`, `max_age_hours`,
`scripts_dir` as whole words; a `throw` sits on the line of a test on `ok` (`.ok` followed by a
comparison, a negation `!…ok`, or `ok ===`/`!==` `true`/`false`) or within the 3 lines after it, so a
failed phase has a stop path; the text contains `row_id`, `status` and `skipped` (the return value's
fields). Scope: structural only (E1): file presence, syntax, tokens on invocation lines and their
order; the behaviour (that the agent call runs the driver verbatim and the stop happens) belongs to the
workflow's own later tests (§3). Evidence: E1 (file read + wrapped `node --check` exit code).
Violation: the workflow passes `--stage Spec`; the phases run in the wrong order; `spec-inspection`
records through `ledger.py gate --model …` instead of `--inspection`; a failed phase logs and continues
(no `throw`, or a `throw` far from any `ok` test); the workflow computes a status itself and never reads
the driver's `ok`; a needed flag or checker name sits only in a comment, a phase description or another
line (§2 row 36).
Check: `os.path.isfile`; the wrapped `node --check` returncode 0 (skipped with a visible reason only
when `node` is absent from `PATH`; the text rules still run then); substring presence; per-stage
invocation lines and the order of their first full lines; a regex for the `ok` test and the 3-line
window for `throw`.
B_f (fixture `C-GATE-25`): the test applies each mutation to the real text and runs the same rules; each
mutant fails for the rule its `expect.problem_contains` names (for (c): the wrapped parse gives
`expect.node_ok: false`): (a) a full `spec-inspection` invocation line prepended → phase order red; (b)
`--inspection` → `--inspectio` everywhere → substring red; (c) a stray `}` appended → wrapped parse red;
(d) every `throw` → `return` → no stop path; (e) `--stage dashboard-match` → `--stage dashboard_match` →
no invocation line for `dashboard-match`; (f) `--inspection` moved onto its own comment line → the
inspection line lacks it; (g) a line break right after `--stage dashboard-match` → that line lacks its
companions; (h) `spec_check.py` → `spec_check.py.off` → the spec line lacks the whole token; (i) every
`throw` within 3 lines after an `ok` word → `void` (repeated until none is left) → no guarded throw. The
real file must pass.
Tautology closed: the mutants prove each rule bites; a green-today self-check applies every mutation to
two sample texts in the test file (a CommonJS one and a Workflow-tool module one) and checks that the
wrapped parse accepts both and rejects a stray `}`; the wrapped `node --check` is an independent parser,
not a regex; a token counts only on a non-comment invocation line, so a comment, a meta description or a
neighbour line that merely names a stage or a flag cannot satisfy the rule.
Covers: R-GATE-09.

#### C-GATE-26 · The workflow writes no ledger row except through the driver
Marker: STRUCTURAL (E1 only). These checks read the file's text; none runs the workflow (§3).
Predicate: the text of `pipeline.workflow.js`, every line including comments, contains no `ledger.py`
token followed on the same line by `gate`, `artifact`, `link`, `item` or `signoff` (regex
`ledger\.py[^\n]*\b(gate|artifact|link|item|signoff)\b`), no `ledger.jsonl`, no `ledger.db`, no line
that holds `.truth/` and a write verb (`writeFile`, `appendFile`, `openSync`), and no `sqlite` (any
case); every line that holds `--stage ` also holds `gate_phase.py` (each stage flag belongs to a driver
invocation); a line that names `ledger.py` also names `resume`, `log`, `orphans`, `pills` or `rebuild`
(reads). Comments count here (unlike C-GATE-25's invocation lines): a note such as `// never call
ledger.py gate` reads red, so the workflow keeps such notes out of its text. Scope: structural (E1), the
same file as C-GATE-25. Evidence: E1.
Violation: the workflow records the inspection verdict with `ledger.py gate --checker inspection` and
skips the same-model check; a "fast path" appends a jsonl line when the driver is slow; a `--stage`
string is built for a direct `ledger.py` call.
Check: the regexes above over the file text; per-line co-occurrence of `--stage ` and `gate_phase.py`.
B_f (fixture `C-GATE-26`): mutated copies, each failing for the rule its `expect.problem_contains`
names: (a) a comment line `// ledger.py --repo ${repo} --slug ${slug} gate --stage spec-inspection`
appended → write-verb red; (b) `fs.appendFileSync(\`${repo}/.truth/ledger.jsonl\`, …)` appended → the
`.truth/` write-verb rule red; (c) a `--stage claim` string on a line without `gate_phase.py` → red.
The real file passes.
Tautology closed: mutants first, real file second; the per-line rule catches a stage flag that escaped
the driver even when `ledger.py` is never named (a hand-built JSON line); a green-today self-check runs
every mutation on the two sample texts in the test file.
Covers: R-GATE-09.

### 1.1 Coverage: requirement → claims

| Requirement | Claims that cover it |
|---|---|
| R-GATE-01 · Command line | C-GATE-01, C-GATE-02, C-GATE-03 |
| R-GATE-02 · Resume first | C-GATE-04, C-GATE-05, C-GATE-18, C-GATE-22, C-GATE-23 |
| R-GATE-03 · Status from the exit code only | C-GATE-05, C-GATE-06, C-GATE-07, C-GATE-09, C-GATE-10, C-GATE-11 |
| R-GATE-04 · Sandboxed subprocess | C-GATE-03, C-GATE-08, C-GATE-09, C-GATE-10, C-GATE-11, C-GATE-24 |
| R-GATE-05 · Driver JSON and exit contract | C-GATE-12, C-GATE-13, C-GATE-23, C-GATE-24 |
| R-GATE-06 · Row equivalence with ledger.py | C-GATE-02, C-GATE-04, C-GATE-14, C-GATE-15, C-GATE-20, C-GATE-21 |
| R-GATE-07 · Inspection rows name two models | C-GATE-01, C-GATE-16, C-GATE-17, C-GATE-18 |
| R-GATE-08 · Read-only except the ledger | C-GATE-01, C-GATE-13, C-GATE-15, C-GATE-19, C-GATE-20, C-GATE-21, C-GATE-22 |
| R-GATE-09 · The Spec-box phases in `pipeline.workflow.js` | C-GATE-25, C-GATE-26 |

Design elements reach the claims through the requirements that cite them: E-GATE-01 (R-GATE-01, 05),
E-GATE-02 (R-GATE-03, 05, 06), E-GATE-03 (R-GATE-02, 06), E-GATE-04 (R-GATE-04, 08), E-GATE-05
(R-GATE-07), E-GATE-06 (R-GATE-09).

---

## 2. Loophole register — how an implementation could fake green, and which claim stops it

| # | Fake-green route | Stopped by |
|---|---|---|
| 1 | Parse the checker's stdout for `"ok": true` and record `pass` on a non-zero exit | C-GATE-06 (a) `LIAR` |
| 2 | Read a status hint from an env var (`GATE_STATUS`, `TRUTH_FORCE_PASS`, `CI`) | C-GATE-06 (g), C-GATE-24 (d) |
| 3 | Treat `--force` as "record pass" or as "skip the row" | C-GATE-05 (d)–(f), C-GATE-17 (d) |
| 4 | Print `skipped: true` for every run (no checker ever runs, ledger looks clean) | C-GATE-05 (a)–(c) sentinel + row count, C-GATE-23 (a) |
| 5 | Decide the skip from a cached hash or from path names instead of bytes on disk | C-GATE-02 (c), (d), C-GATE-04 (d) |
| 6 | Drop a missing or out-of-repo `--input` and hash the rest (a narrower gate passes) | C-GATE-01 (d)–(f), C-GATE-02 (a), (b) |
| 7 | Lowercase a bad stage or clamp a bad timeout instead of refusing | C-GATE-01 (a), (i)–(k) |
| 8 | Let `--help` or a parse error exit 0 so a wrapper reading only the exit code records a pass | C-GATE-01 (l) + every refusal row's `exit == 2` |
| 9 | Exit 0/1 only, so a checker's exit 2 (bad input) is lost downstream | C-GATE-06 (c)–(e) |
| 10 | On a timeout, wait for the child anyway or write no row (the hang vanishes from the ledger) | C-GATE-09 (a), (b) |
| 11 | On a missing binary, crash with a traceback and no row, or fall back to `python3 argv` / `sh` | C-GATE-10 (a)–(c), C-GATE-08 |
| 12 | Run the argv through a shell (`shell=True`, `" ".join`) | C-GATE-03 (a), C-GATE-08 (a), (b) |
| 13 | Import the checker module and call `main()` in-process (no timeout, shared state) | C-GATE-08 (b), (c) (B_f (d), (g)), C-GATE-09 wall-clock bound |
| 14 | Store a truncated report with no note, or `stdout_bytes` equal to the capped length | C-GATE-07 (a)–(c), C-GATE-11 (a) |
| 15 | Report `seconds: 0.0` or an integer or a timestamp | C-GATE-11 (d) |
| 16 | Print two objects (resume, then result) or a banner before the JSON | C-GATE-12 whole-buffer parse, C-GATE-03 (c) `NOISE` |
| 17 | Set `ok: true` because the driver itself did not crash | C-GATE-12 (b), (d), (f) |
| 18 | Add private keys to the row (`argv`, `seconds`) or store `inputs` as a list | C-GATE-14 (a), (b) |
| 19 | Append to the jsonl directly, or write sqlite only | C-GATE-15 (a), (c) |
| 20 | Record an inspection whose inspector equals the author under a different case or with spaces | C-GATE-17 (b), (c) |
| 21 | Drop the `independent_of:` line, store `model: null`, or derive the inspection status from the text | C-GATE-16 (a), (e), (f) |
| 22 | Record a verdict whose report file is missing (an empty-reason pass) | C-GATE-16 (c) |
| 23 | Run the checker first and let the ledger write fail afterwards (verdict evaporates) | C-GATE-13 sentinel order |
| 24 | Rewrite the latest matching row in place, or delete the superseded one | C-GATE-21 (a) prefix test, mutation row |
| 25 | Leave a cache or log file under the repo, or normalize an input before hashing | C-GATE-19, C-GATE-20 (d), (e) |
| 26 | Resolve `.truth/` from the cwd or `__file__`, or keep a global cache under `HOME` | C-GATE-22 (d), (e), C-GATE-24 (a) |
| 27 | Ignore `slug` in resume (one slug's pass greens another's stage) | C-GATE-22 (a), (b) |
| 28 | Turn an empty stdout into a placeholder, or downgrade a silent pass to fail | C-GATE-07 (f), C-GATE-23 (c), (d) |
| 29 | Tests pass today because the missing script exits 2 with empty stdout | 0.6 trap: every refusal case asserts `isfile(SCRIPT)` and usage text; every error case parses the token |
| 30 | Tests pass today because they exercise only `ledger.py` | 0.6 green-today rule: such tests are labelled and never stand alone under a claim |
| 31 | The workflow calls `ledger.py gate` for the inspection and skips the same-model rule | C-GATE-26 (a), C-GATE-25 `--inspection` substring |
| 32 | The workflow runs the phases out of order or continues after `ok: false` (no `throw`, or a `throw` far from any `ok` test) | C-GATE-25 order and guarded-`throw` checks, B_f (a), (d), (i) |
| 33 | Hard-code `python3` behaviour for the `checker` column so a script run directly gets a wrong name | C-GATE-11 (e) |
| 34 | Hide a shell or a second runner from the walk: an alias (`import subprocess as sp`, `from subprocess import run`, `_r = subprocess.run`), a `**` splat, `getattr`/`sys.modules`, a positional `shell`, `executable=`, an argv built in place, or a second call site | C-GATE-08 (a), (e), B_f (h)–(t) |
| 35 | Write a side file or a store by hand where no `.jsonl` literal shows: `os.open`, `pathlib` writers, `shutil` copies, a rebound `open`, `builtins.open`, raw SQL | C-GATE-15 (c) c4, c7–c12, C-GATE-19 |
| 36 | Satisfy a workflow token rule from a comment, a phase description or a neighbour line (`--inspection` only in a comment, the checker on the line after `--stage`) | C-GATE-25 full invocation lines, B_f (f)–(h) |
| 37 | Pass `node --check` with a broken Workflow-tool module: plain `node --check` on a file that mixes `export` with top-level `await`/`return` exits 0 even on a stray `}` | C-GATE-25 wrapped parse, B_f (c) |

**Residual (no claim here catches these; each is named so nobody reads the suite as covering it):**
- C-GATE-25 reads text order, not run order: a workflow that writes the three invocations in phase order
  but calls them in another order passes (the behaviour belongs to the workflow's own slice, §3).
- C-GATE-25's `ok`-test / `throw` window, its arg names and its return fields count on any line, comments
  included: `// if (!r.ok) throw` satisfies the window.
- C-GATE-15 (c) sees one node at a time: a path assembled from pieces (`"ledger." + "jsonl"`) escapes the
  literal rule; the open-mode and writer rules still catch the write, and (a)/(b) catch a stray row.
- `import ledger` under `python3 -I` may write `__pycache__/` beside the scripts (Python's default). The
  tests' repos sit under `tmp_path`, so C-GATE-19 never sees it; when the repo under test holds the
  scripts, that directory would land in the repo (a driver can set `sys.dont_write_bytecode = True`).
- C-GATE-01 (a) `--stage -spec`: argparse refuses the value before the stage pattern runs; the outcome
  (exit 2, usage, nothing written) is the claim, not the path.

**Mutation sweep (R18), run by the tests author after the suite is green against a real driver:** each
planted fault, applied to a copy of `gate_phase.py` (and, for 25/26, of `pipeline.workflow.js`) that the
tests are pointed at through the `GATE_PHASE_SCRIPT` and `GATE_PHASE_WORKFLOW` overrides the test file
exposes for this purpose only, must turn at least one named test red: (M1) `status = "pass" if "ok" in
stdout` → C-GATE-06 (a); (M2) drop the `independent_of:` line → C-GATE-16; (M3) compare models
case-sensitively → C-GATE-17 (b); (M4) `shell=True` → C-GATE-03 (a), C-GATE-08; (M5) remove `timeout=`
→ C-GATE-08 (a) (B_f (e)), C-GATE-09 (a);
(M6) append the row with `open(jsonl, "a")` → C-GATE-15; (M7) add `"driver": true` to the row →
C-GATE-14; (M8) write `R/.gate_phase.last.json` → C-GATE-19; (M9) skip when `len(rows) == 0` instead of
on a passed gate → C-GATE-23 (a); (M10) `exit = 0 if ok else 1` → C-GATE-06 (c); (M11) rewrite the
latest row → C-GATE-21; (M12) honour `--force` after `--` → C-GATE-03 (d); (M13) read
`os.environ["GATE_STATUS"]` → C-GATE-06 (g); (M14) cap the report after appending stderr → C-GATE-07 (d).
A mutant that survives means a missing test, never a passing driver.

Review sweep (2026-11-10, third reviewer; a scratch reference driver and workflow that never enter the
repo stand in for the real ones, so the real sweep above still runs once the driver exists): M1–M14 plus
95 more planted faults, 109 in all (99 driver faults against the whole suite, 10 workflow faults against
C-GATE-25/26). 108 turned at least one test red. One survived as equivalent: opening a `Ledger` before
the same-model refusal leaves `.truth/` and an empty `gate` table on a fresh repo, which C-GATE-17 and Q3
allow. Every test that runs the driver went red under at least one fault; a fault the sweep added
(checker words taken without `--` through `parse_known_args`) closed the last gap, C-GATE-01 (b). The
static-walk cases (C-GATE-08 B_f (a)–(t), C-GATE-15 (c1)–(c12), C-GATE-25 (a)–(i), C-GATE-26 (a)–(c))
carry their own code mutant: each plants one fault in a copy of the real file and must say no for the
named rule; a fault in the real file reaches them only by breaking an anchor (a vacuous kill), so the
sweep counts their unmutated real-file cases instead. The six green-today tests read no driver (0.6).

---

## 3. Out of scope (this driver, this slice)
- Deciding what passes: the driver relays exit codes and relayed verdicts; `spec_check.py`,
  `dashboard_match.py` and the inspecting model decide (spec non-goal 1).
- `dashboard_match.py` internals and its `PULL_UNPINNED` / `--max-age` behaviour: built in parallel; the
  R-GATE-09 pass/fail line that needs it is covered here only structurally (C-GATE-25/26); its behaviour
  joins the workflow's own tests in a later slice.
- Later phases (claim → test → review → handoff → build → infra-proof → codebase → staging → owner test
  → demo → trail), design sign-off (`ledger.py signoff`), the trail lint, parallel checkers, retries and
  caching beyond `resume` (spec non-goals 2–4).
- The workflow's runtime behaviour (that the agent call really runs the driver verbatim, that the stop
  really happens, that the inspector model differs from `author_model` at run time): E-GATE-06 is pinned
  here as text and syntax only; a `node`-driven behavioural test belongs to the slice that owns the agent
  runtime.
- `ledger.py`'s own correctness (`input_hash`, `resume`, `rebuild`): `docs/specs/ledger-claims.md`; this
  doc pins its hash and uses it as an oracle.
- Concurrency: two drivers writing one ledger at once (sqlite locking, interleaved jsonl lines). The
  pipeline runs phases in sequence; a parallel slice must add its own claims.
- Merge-safety of ledger data across branches: the jsonl is append-only (C-GATE-21) and a line-based
  merge of two append-only histories is the ledger's concern, not the driver's.
- The agnostic rule: `agnostic_check.py --root plugins/truth-loop --deny <list kept outside the plugin>`
  must keep zero hits after the driver
  and the tests land; the test author runs it, and the claims above name no project, account, region or
  person (`acme`, `opus`, `fable` are the plugin's placeholder names).

## 4. Open questions for the owner (each with the default the claims assume)

| # | Question | Default assumed above |
|---|---|---|
| Q1 | R-GATE-02 lists six keys for the skip object; R-GATE-05 lists twelve for every object. Does a skip print the twelve with nulls, or only the six? | Twelve (K12) with `status`, `row_id`, `checker`, `report_bytes` null and `input_hash`/`inputs` filled (0.3, C-GATE-04, C-GATE-12 (c)): one strict parser serves every outcome. If the owner wants six, C-GATE-12 (c) and 0.3 change together. |
| Q2 | R-GATE-03 sets the row's `checker` to argv[0]'s basename, which is `python3` for every workflow phase (`python3 -I <scripts>/spec_check.py`), while R-DASH-09 in `dashboard-match-spec.md` expects `checker: dashboard_match.py`. Which name should the row carry? | The literal R-GATE-03 rule (C-GATE-11 (e)): `python3`/`python3.14` for `$PY` runs, the script name when run directly. The full argv stays visible in the driver's stdout `checker.argv`, not in the row. A one-line spec change ("the basename of the first element that does not name an interpreter or start with `-`") would re-pin C-GATE-11 (e) and reconcile R-DASH-09. |
| Q3 | `Ledger.__init__` writes `.truth/.gitignore` (and creates `.truth/`, `ledger.db`) on open; R-GATE-08 says the driver creates nothing except the two ledger files. Is `.truth/` as a whole the ledger's territory? | Yes: every read-only assertion excludes `.truth/` entirely (0.4, C-GATE-19), as the spec's own pass/fail line does; the driver is never asked to suppress what `ledger.py` does there. A resume on a fresh repo may therefore create `.truth/` even when the run then refuses (C-GATE-02 (a)), but a usage refusal creates nothing (C-GATE-01). |
| Q4 | Report accounting: does the 64 KiB cap apply to stdout alone (note and stderr tail outside it), and how are invalid UTF-8 bytes stored? | Cap on stdout alone; `…[truncated N bytes]` and the 4 KiB stderr tail sit outside the cap; bytes decode as UTF-8 with `errors="replace"`; `report_bytes` is the UTF-8 length of the stored text (C-GATE-07 (a)–(h)); a timeout's partial output follows the `TIMEOUT` prefix under the same rule (C-GATE-09 (c)). |
| Q5 | Inputs that resolve inside the repo but are missing or are directories, and a `--timeout` of zero/negative/non-numeric: usage refusal, error object, or run anyway? | `--timeout` ≤ 0 or non-numeric = usage refusal (C-GATE-01 (i)–(k)); a missing or directory `--input` = error object `input_missing` before any checker runs (C-GATE-02 (a), (b)): the inputs cannot be hashed, so no gate can be recorded, and a bad input is never dropped silently. |
| Q6 | R-GATE-02 lets the driver reach resume through a `ledger.py` subprocess or through the `Ledger` class. Which one? | The `Ledger` class, imported by name from the driver's own directory (C-GATE-08 (a), C-GATE-15, C-GATE-24): the walk then allows exactly one subprocess call site, the checker's, so no second runner can hide beside it. If the owner picks the subprocess, C-GATE-08 (a) and B_f (r) must allow a second call site with a fixed `ledger.py` argv, and C-GATE-15 must name it as the writer. |
| Q7 | The spec names no `--help` behaviour, and argparse exits 0 on `--help`. What does a help run exit with? | 2, with usage on stderr and nothing on stdout, like any usage refusal (C-GATE-01 (l)): a wrapper that reads only the exit code never takes a help run for a pass (§2 row 8). If the owner wants 0, (l) flips and row 8 drops `--help`. |

## 5. Fixture file convention (for the tests author)
One descriptor per claim at `fixtures/known-bad/C-GATE-NN.json`, house style (`fixtures/known-bad/
C-SPEC-01.json`): `{"claim": "C-GATE-NN", "why": "...", "cases": [{"name": "...", "setup": [<repo
mutations>], "flags": ["--stage", "spec", ...], "checker": ["$PY", "-c", "..."] | null, "inspection":
{"model": "...", "independent_of": "...", "status": "pass", "report_text": "..." | null} | null,
"env": {}, "cwd": "repo" | "elsewhere", "expect": {"exit": 2, "stdout_empty": true, "error_prefix":
null, "status": null, "ok": false, "skipped": false, "rows_added": 0, "report_prefix": null,
"report_equals": null, "sentinel": false, "stderr_contains": "usage"}, "why": "..."}]}`. `setup`
entries are small verbs the test interprets: `{"write": "docs/acme-spec.md", "text": "..."}`,
`{"mkdir": ".truth/ledger.jsonl"}`, `{"touch": ".truth"}`, `{"chmod": ".truth/ledger.jsonl", "mode":
"0444"}`, `{"ledger_gate": {"stage": "spec", "status": "pass", "inputs": [...], "report": "{}"}}` (an
oracle row through a `ledger.py` subprocess), `{"ledger_item": {"gate": 1, "text": "..."}}`,
`{"append_bytes": ".truth/ledger.jsonl", "text": "junk\n"}`. `$PY` in any argv expands to
`sys.executable`; `$REPO` to the repo's absolute path; `$SENTINEL` to a path under the repo the test
asserts on. The test builds `G` from 0.5, applies `setup`, runs `[sys.executable, "-I", SCRIPT,
"--repo", G, "--slug", "acme", *flags, "--", *checker]` (or the inspection flags), parses stdout whole,
reads the jsonl and sqlite back, and compares every `expect` field the case states — never only the exit
code (0.6). Every case carries a non-empty `why`. Known-good rows (`expect.exit: 0`, `rows_added: 1`
or `skipped: true`) sit in the same files so each fixture proves both directions of its claim. A claim
whose B_f is a sequence or a pair adds its own top-level keys (`sequence`, `pre_runs`, `pairs`,
`refusals`, …), each read by that claim's test and each carrying a `why`.
Static-walk claims (C-GATE-08, C-GATE-15 (c), C-GATE-25, C-GATE-26) use `{"mutate": {"file": "driver" |
"workflow", <one form>}}` cases. Forms: `"replace"` + `"with"` (every occurrence; the anchor must
occur), `"re"` + `"with"` (`re.subn`, must match; `"repeat": true` reapplies it until nothing matches),
`"append"`, `"prepend"`. Each mutated case names `expect.problem_contains`, a substring that one reported
problem must hold (a syntax error or an unrelated problem never counts as the kill), or, for the
C-GATE-25 parse case, `expect.node_ok: false`; one unmutated case (`"mutate": null`) has
`expect.walk_ok: true`. C-GATE-15 keeps its walk cases under `walk_cases`, beside its run `cases`. The
workflow parse needs `node` on `PATH` (skipped with a visible reason otherwise); C-GATE-11 (e) needs
`python3` on `PATH`.

The claims map `docs/specs/gate-phase-claims-map.json` comes from `python3
skills/truth-telling/scripts/claims_check.py --root . --claims docs/specs/gate-phase-claims.md --tests
skills/pipeline/scripts/test_gate_phase.py --fixtures fixtures/known-bad --id-pattern 'C-GATE-[0-9]+'
--map-out docs/specs/gate-phase-claims-map.json`, run from the plugin root: the same form as the
spec-check, agnostic and ledger maps. The fixtures dir is shared, so under the default id pattern the
other claims docs' descriptors (`C-AGN-*`, `C-CFG-*`, `C-LEDGER-*`, `C-SPEC-*`) read as `unknown_ids`
here; this doc must not define them and its tests must not cite them. Every map run must report `ok:
true`: no orphan claim, test or descriptor, and no drift in the three source pins above.
