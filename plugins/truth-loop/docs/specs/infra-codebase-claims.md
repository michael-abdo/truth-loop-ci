# Infra-proof and codebase phases — claims (truth-loop v2, build step 7, third slice)

> source: ../design/infra-codebase-design.md sha256:77dee56d5011a49a4f42d67325cbe05aca37f666b9813a6085775871701dba86
> source: ../../skills/truth-telling/references/TRUTH-TELLING-DESIGN.md sha256:7b77eef2d8a768f636027a2ac8467ae8ec55a081001638f1c82b9470f78b5196
> source: ledger-claims.md sha256:a078f11446ff268166b299e32aac44a311fed73bce5ea68fafcdb15817cda3f6
> source: pipeline-config-claims.md sha256:77358f175565d8ab965ada8b5a4a061743042632975386050d435441e986626c
> source: gate-phase-claims.md sha256:e3baa9577d6170754557500047dfdc7a6c2088d8f16e50d544051b467162ef33
> source: truth-phases-claims.md sha256:7e9c1ea650f121a013e3fe352599d3d54cf0ec07bc5a9b1de729526261c7b959
> source: ../../skills/pipeline/scripts/truth_gate.py sha256:7e644d323346693bbe2cef88fa6a6f4edf72056f6d8bf3095da6a3ea9ec6578b
> source: ../../skills/execute/scripts/check_handoff.py sha256:b25d071fed81bbf29fb3f151201ebe65579f5672262d131d2548ff22e1ff74fe
> source: ../../skills/truth-telling/scripts/write_handoff.py sha256:37ecca80bd84c5973dd12c182cedb0230bd07e31c8e81ceae42662a88ffa5035
> source: ../../skills/truth-telling/scripts/claims_check.py sha256:e660de6d462a9e0909115b7cc8baa6c20485e51f54e6ed3714ed2aa73a29861b
> source: ../pipeline-config.example.toml sha256:946c70aef5b719a7614ef9414140e21735a7bb57c20cb6ba42781b819eef2a1b

> Written against the signed design (E-INFRA-01..07 and E-CODE-01..08; signed by the owner 2026-11-18 with all ten open-question defaults; the pinned design bytes are revision 3, 2026-11-21, the owner's strict E-CODE-04 pick), the truth-telling doctrine, the ledger claims (C-LEDGER-05), the pipeline-config claims (§0.6, §0.7, C-CFG-01, -05, -06), the gate-phase claims (C-GATE-01, -09, -10, -11, -12, -19, -27, -31, -32), the truth-phases claims (C-TRUTH-21, -23, -34), the callee tools `truth_gate.py`, `check_handoff.py`, `write_handoff.py` and `claims_check.py`, and the example config. All eleven carry a pin: an edit to one reads `source_drift`, and these claims get read again against it. Where the change request and the design differ, the design wins.

The change request asks for the third slice of build step 7: an infra-proof phase (each runner proves its proofs before anyone trusts its results) and a codebase phase (the handoff's tests, run on the gated commit, all green), wired into the pipeline workflow after the truth phases, with every old run byte for byte the same when no new arg, flag or key is given. These claims pin that slice so a test can fail when the build gets it wrong. They hold no code and no tests.

**Under change (named, not pinned; the build edits them).** `gate_phase.py`, `pipeline_config.py`, `ledger.py`, `pipeline.workflow.js` and `test_ledger.py`. Tests read their base text through `git show` plus the digests in §0.1, never through the working tree. The new files `infra_gate.py` and `codebase_gate.py` live in `skills/pipeline/scripts/` and do not exist at base.

**Today** = base `a142b02` (read 2026-11-18).
- `gate_phase.py` refuses `--checker-name`: usage text, then `gate_phase.py: error: unrecognized arguments: --checker-name red-canary`, exit 2, nothing written.
- `pipeline_config.py` reads `adapter` as `UNKNOWN_KEY`: exit 1, message `key 'adapter' is not a key of runner kind 'ci-hosted'`.
- `pipeline.workflow.js` never reads `args.infra` or `args.codebase`.
- `ledger.py` `pills()` reads stage `ship` (line 164).
- `infra_gate.py` and `codebase_gate.py` do not exist.
- Only `test_ledger.py` line 120 writes a `ship` row. No test or fixture names `adapter` or `--checker-name`.
- The fixtures' `checker_name` keys (C-GATE-01/03/04/06/09/10/11/24) hold the expected names of runs without the flag, and stay true.

**Paths and names.**
- Paths start at the plugin root unless they start with `plugins/`. A bare script name lives in `skills/pipeline/scripts/`.
- Invented names only: acme, widget, runner-a, red-canary, kill-shard.
- Placeholders `@REPO@` (the scratch repo), `@OUT@` (a stub log folder outside the repo) and `@PY@` (the running `sys.executable`) get filled by exact whole-token replace at test time. No fixture holds a machine path.

**Claims map.** From the plugin root:

```
python3 -I skills/truth-telling/scripts/claims_check.py --root . \
  --claims docs/specs/infra-codebase-claims.md \
  --tests skills/pipeline/scripts/test_gate_phase_checker_name.py \
  --tests skills/pipeline/scripts/test_pipeline_config_adapter.py \
  --tests skills/pipeline/scripts/test_infra_gate.py \
  --tests skills/pipeline/scripts/test_codebase_gate.py \
  --tests skills/pipeline/scripts/test_ledger_pill_codebase.py \
  --tests skills/pipeline/scripts/test_infra_codebase_workflow.py \
  --fixtures fixtures/known-bad --id-pattern 'C-(?:INFRA|CODE)-[0-9]+' \
  --map-out docs/specs/infra-codebase-claims-map.json
```

**Doctrine.** Verdicts read PASS, FAIL or UNKNOWN, and UNKNOWN never greens (R1, R2). E0 evidence never counts; E1 never counts alone. Exact predicates (R7), B_f plus B_o per claim (R6), no retry to green (R13), an oracle independent of the code under test (R17), a mutation sweep (R18). Only the test author retires a locked id (R-TRUTH-14).

**Superseded.** Each row stays in the tree, red by design once the build lands, until one retire commit by the test author (never the builder). Total: 1 test id, 0 fixture cases. The design names "one fixture" for the pill; the C-LEDGER-05 fixture file holds no `ship` text at base, so no fixture case changes.

| Locked assertion | Asserts (old) | Replaced by (new) | Retired by |
|---|---|---|---|
| C-LEDGER-05 `ship` sentence and `test_C_LEDGER_05_pills_from_gate_and_signoff` (`test_ledger.py` 116–123; the row at line 120) | verified = the latest `ship` row passed | C-CODE-08 | the retire commit re-pins the test to `codebase` |
| C-CFG-01 and C-CFG-05 text | `adapter` reads UNKNOWN_KEY; the hashed set holds workflow, shards, merge, infra | C-INFRA-04, C-INFRA-05 | text only, no test changes |
| C-GATE-11 naming rule | the checker name always comes from argv | C-INFRA-01, C-INFRA-02 | text only; the C-GATE-11 text stays unchanged because C-TRUTH-36e locks `gate-phase-claims.md` byte for byte, and C-INFRA-01 and C-INFRA-02 govern `--checker-name` |
| C-TRUTH-21 text | base equality holds when truth is absent | C-INFRA-15 | text only |
| C-TRUTH-23 text | four truth hits end the run | C-CODE-12 (only when neither new arg is present) | text only |

---

## 0 · Shared definitions

### 0.1 Words

| Short | Meaning |
|---|---|
| GP | `gate_phase.py` |
| PC | `pipeline_config.py` |
| LG | `ledger.py` |
| PW | `pipeline.workflow.js` |
| TG | `truth_gate.py` |
| CH | `skills/execute/scripts/check_handoff.py` |
| WH | `skills/truth-telling/scripts/write_handoff.py` |
| CC | `skills/truth-telling/scripts/claims_check.py` |
| IG | `infra_gate.py` (new) |
| CG | `codebase_gate.py` (new) |
| X₀ | the base text of X: `git show a142b02:plugins/truth-loop/skills/pipeline/scripts/<name>`, written into one fresh temp folder that holds GP₀, PC₀ and LG₀ together; a failed `git show` or a digest mismatch reads red |
| NAME_RE | `[a-z0-9][a-z0-9._-]*`, full match (runner and proof names) |
| SLUG_RE | `[A-Za-z0-9][A-Za-z0-9._-]*`, full match |
| P4 | {PROOF_MISSING, PROOF_FAILED, PROOF_STALE, PROOF_OPEN_FINDING} |
| under P | equals P, or starts with `P/` |
| present | for a workflow arg k: `'k' in args` (`undefined` and `null` count as present) |
| row | one record with `op` = `gate` in `.truth/ledger.jsonl` |
| ledger bytes | the bytes of `.truth/ledger.jsonl` and `.truth/ledger.db` plus the sorted name list of `.truth/`; a missing file counts as its own value |
| no-spawn marker | `@OUT@/spawned`; every stub (adapter, local test command) appends one line to it as its first act |
| TOK(e) | the text of an error string before its first `:`, trimmed |
| SH(s) | PW's `sh`: `s` bare when it matches `^[A-Za-z0-9_@%+=:,./-]+$`, else `'…'` with each `'` written `'"'"'` |
| collapse(p) | PW's `collapse`: drop empty and `.` parts, pop on `..`, return `/` plus the parts joined by `/` |
| current_hash | PC's hash of a runner's file set: `LG.input_hash(repo, files)[0]` when the set is complete, nothing is missing and the list is non-empty; else none |
| F′ | the gate tier's findings minus the P4 codes; for a `local` runner also minus ADVISORY_RUNNER |
| O | CG's owned set: {`.truth`, the handoff path H, the handoff's `claims_map.path` when present} ∪ every `--owned` path |
| KEYS_IG | IG's answer keys: ok, exit, phase, mode, slug, stage, gate, tier, runner, kind, proofs, row_id, status, skipped, error |
| K13 | GP's answer keys: ok, exit, slug, stage, mode, skipped, status, row_id, input_hash, inputs, checker, resume, report_bytes |
| CG_EXTRA | the keys CG adds to K13: verdict_before, proof_ok, commit_ok, step, token, detail, commit, tree |

Base digests (sha256 of the `git show` text at `a142b02`; a mismatch reads red, never a skip):

| File | Lines | sha256 |
|---|---|---|
| `gate_phase.py` | 812 | `a1f2f8f885492925ac56391cbb3a5fdd27287c29ebcebae610bda6a956360f42` |
| `pipeline_config.py` | 634 | `ed84a37e45616b5fdc9557c41e85f29cc6cbf42ac86ef211cf533e1b0c3791b6` |
| `ledger.py` | 265 | `99569646161704bbbafed61fea01ecea373dd11560e937ed6cdb0a2afb418c70` |
| `pipeline.workflow.js` | 272 | `10febf10adf2b4d594583d3570a7de162371a4aa8a20c4cf0b53d218331e439a` |
| `test_ledger.py` | 161 | `e087eff8e0e5b31a9cbd080988c5afe565a17d69b01d69d257c4101c893c54f5` |

### 0.2 The scratch repo REPO and the config CFG_A

A fresh REPO per case:
1. A new temp folder outside any repo; `git init -q -b main`; `user.name` acme, `user.email` acme@example.invalid, `commit.gpgsign` false.
2. Files:
   - `.truth/pipeline.toml` = CFG_A (committed in commit 1; it sits under `.truth`, which CG owns, so a later edit never dirties the tree for CG)
   - `ci/runner-a.yml` = `name: runner-a` plus a newline
   - `ci/adapter-a.py` (the stub of §0.3, mode 0755, first line `#!@PY@`)
   - `src/widget.py` = a `widget()` that returns 1
   - `tests/test_widget.py`: `test_C_ACME_01_widget` (widget() ≥ 1, tagged `# @claim C-ACME-01`) and `test_C_ACME_02_widget` (widget() < 10, tagged `# @claim C-ACME-02`)
   - `tools/run-tests.py` (the local stub of §0.3)
   - `fixtures/known-bad/C-ACME-01.json` and `C-ACME-02.json`, each `{"claim": "<id>"}` plus a newline
   - `docs/specs/widget-claims.md` with two `####` headers, one per id
3. Every stub mode token (`@CANARY@`, `@RUN@`, `@LOCAL@`) gets chosen when the case builds REPO, before commit 1. The adapter and the runner file stay tracked and hashed.
4. Commit 1.
5. CC (`--id-pattern 'C-ACME-[0-9]+'`, exit 0) writes `docs/specs/widget-claims-map.json`.
6. WH writes a v2 handoff `docs/specs/widget-handoff.json`: slug `widget`, test command `python3 tools/run-tests.py`, both test ids, the map and `fixtures/known-bad`; `tests_worktree_head` = commit 1.
7. Commit 2 = the map, the handoff, and `widget()` changed to return 2.
8. Precondition: CH on the handoff exits 0 with `claims_map` = `ok` and `fixtures` = `ok`. Anything else reads red, never a skip.

Feature slug `widget`; project slug `acme`. No seed rows: a tier A or B codebase case runs IG first (canary mode yes), which proves the runner and creates the ledger. A tier C case starts with no ledger.

CFG_A:

```toml
schema = "truth-pipeline-config/1"
[project]
slug = "acme"
tiers = { A = ["core"], B = ["collection"], C = ["interfaces"] }
[tests]
command = "python3 -m pytest -q tests"
[runners.local]
kind = "local"
data = "synthetic"
proof = []
[runners.runner-a]
kind = "ci-hosted"
data = "synthetic"
workflow = "ci/runner-a.yml"
adapter = "ci/adapter-a.py"
proof = ["red-canary", "kill-shard"]
[gates]
codebase = { A = "runner-a", B = "runner-a", C = "local" }
```

`[tests].command` differs from the handoff's command on purpose (a run of the config's command reads red). The proof order is not alphabetical on purpose (a sorted walk reads red).

### 0.3 Stubs

The stub adapter `ci/adapter-a.py` appends one JSON line per call to `@OUT@/adapter.log`: `{argv, cwd, ids, git_env}` (`ids` = the test ids it got; `git_env` = every env var whose name starts with `GIT_`).

Canary modes (`@CANARY@`):

| Mode | Behavior |
|---|---|
| yes | prints `canary <proof>: ok`, exit 0 |
| no-red | for red-canary prints `canary red-canary: runner said no`, exit 1; other proofs as yes |
| hang | sleeps 30 s |
| silent | exit 0, no output |
| edit-during | for red-canary appends one newline to `ci/runner-a.yml`, then exit 0 |

Run modes (`@RUN@`; C = the gated commit's full 40-hex id):

| Mode | Result file |
|---|---|
| all-pass | `{"schema":"truth-run-result/1","commit":C,"results":{<each id>:"pass"},"env_error":false,"merged":true,"shards":2}` |
| one-fail / one-skip / one-missing | the second handoff id reads `fail` / `skip` / is absent |
| other-commit / short-commit | `commit` = C with its last hex digit flipped / `C[:12]` |
| env-error / empty | `env_error` true / `results` = `{}` |
| no-merged / merged-false / merged-string | no `merged` key / `false` / `"true"` |
| bad-json / bad-schema / bad-status | the text `not json` / schema `truth-run-result/2` / a status `passed` |
| missing-key / env-error-string | no `env_error` key / `env_error` = `"false"` |
| exit-3 | a valid all-pass object, then exit 3 |
| extra-id | all-pass plus `tests/test_widget.py::test_extra` = `fail` |
| two-objects | two all-pass objects back to back |

The local stub `tools/run-tests.py` (`@LOCAL@`) reads env `TRUTH_RUN_RESULT` (the result file path), `TRUTH_RUN_IDS` and `TRUTH_RUN_COMMIT`, logs one line per call to `@OUT@/local.log`, and runs one of: all-pass (no `merged` key), one-fail, no-file (writes nothing, exit 0), exit-1 (writes all-pass, then exit 1), hang (sleeps 30 s).

### 0.4 Runtimes

- The workflow stub (W-stub) = the `Stub` class of `test_truth_gate_workflow.py` (built on the round-5 stub runtime of `test_gate_phase_r5_workflow.py`, imported, never copied). `Stub(tmp_path).run(row, text)` runs `text` (PW, PW₀ from `git show`, or a mutant) in a fresh vm context; its only ways out are an agent prompt and the `workflow()` call, both fakes answered from the row's scenario table. It returns `(record, ctx)`; the record holds `threw`, `threw_name`, `returned`, `calls` (each agent call's label, model, effort, prompt and schema), `phases`, `logs`, `file_table`, `ledger` and `workflow_calls`. The test author extends its answer table with one key per new agent label (`infra-proof:probe`, `infra-proof:drive`, `codebase:probe`, `codebase:adopt`, `codebase:drive`), each defaulting to a miss or a pass the way the existing keys do. Node absent reads red. The W-stub runs no script, so it never shows a real ledger row: a row claim pairs it with the live relay below.
- The live relay = a W-stub run whose answer for a new label (`infra-proof:*`, `codebase:*`) comes from running that call's recorded command (the prompt's text after its last blank line) with `sh -c`, cwd REPO; the answer = the parsed stdout object plus `process_exit` (the shell's exit code), and stdout with no JSON object answers `{process_exit}` alone. The run sets `repo` to REPO and `scripts_dir` to the real scripts folder (absolute, computed at test time), and PATH starts with a folder whose `python3` links to the running interpreter. Earlier labels answer from the scenario table. A test may build it by replay: run the W-stub, run the newest recorded command live once, add its answer to the table, and run again until no new label appears; each live command runs exactly once, in call order.
- Scripts run as `python3 -I` with a fresh cwd and HOME, `TMPDIR` set, and a 60 s limit.
- IG and CG find PC, GP and LG (their own folder) and CH (`../../execute/scripts/check_handoff.py` from their own folder) by their own file location, never through PATH, the cwd or env. Mutation tests copy the whole skills tree.
- The running interpreter's basename must match GP's `INTERPRETER_RE` (`python(3(\.[0-9]+)?)?(\.exe)?`), else the case reads red.

### 0.5 Evidence floor

- E3 (a fresh run of the real script or workflow) plus E1 (the test's own read of stdout); E4 (the ledger bytes read back) for every row claim. Whole values, never a substring, unless a claim says so; every count ≥ 1.
- One run per case in a fresh temp folder, 60 s. A timeout reads red, never a retry. A missing tool reads red, never a skip.
- Red-today pairs: a claim whose predicate already holds at base (C-INFRA-01, -03, -05, -15) carries one named new-behavior case that fails at base. For C-INFRA-01 and -03: the flag on `infra:runner-a` writes a row with checker red-canary. For -05: PC on CFG_A reads no UNKNOWN_KEY. For -15: with `infra` present, the record shows the infra calls.
- Mutation proof: each lane ships SAMPLE_PATCHES that must turn its tests red, test-only samples, a null-target run (the patch hits nothing, so it must read as an error) and a null-oracle run (the oracle swapped for the code under test must read red).

### 0.6 Today vs after

| # | Run | Today | After |
|---|---|---|---|
| T1 | GP without the flag | GP₀ | byte for byte GP₀ |
| T2 | the flag on `infra:runner-a` | refusal | a row with checker red-canary |
| T3 | the flag on stage `spec` | refusal | a refusal naming `--checker-name` |
| T4 | PC on CFG_A | UNKNOWN_KEY, exit 1 | the adapter in the runner's files |
| T5 | PC on a config without the adapter | PC₀ | byte for byte PC₀ |
| T6 | IG drive, tier A, no ledger | no such file | 2 rows, exit 0 |
| T7 | CG, all green | no such file | one pass row |
| T8 | pills after a codebase pass | verified false | verified true |
| T9 | PW with neither new arg | PW₀ | PW₀ |
| T10 | PW with infra and codebase, one failing id (tier A, canary yes, run mode one-fail) | args ignored | stopped_at `codebase` (W-stub); one codebase fail row, `ID_NOT_GREEN` (the live relay on REPO) |

### 0.7 Tripwires

These existing tests in `skills/pipeline/scripts` must stay green after the build (except the one superseded id above): `test_agnostic_check`, `test_claims_check_spec_parity`, `test_dashboard_match` (and `_binary`, `_formula`, `_scan`), `test_gate_phase` (and `_checker_run`, `_inspection`, `_isolation`, `_json_ledger`, `_pin_input`, `_r4_carry`, `_r4_checker_bytes`, `_r4_cli`, `_r4_json_tokens`, `_r4_stamp`, `_r4_stores`, `_r4_unreadable`, `_r4_workflow`, `_r5_fault`, `_r5_report`, `_r5_resume`, `_r5_workflow`, `_refuse_input`, `_resume_only`, `_resume_status`, `_workflow`), `test_handoff_fixtures_roundtrip`, `test_ledger`, `test_pin_pull` (and `_order`, `_scan`), `test_pipeline_config`, `test_spec_check`, `test_truth_gate_cli`, `_drive`, `_facts`, `_gates`, `_handoff`, `_loop`, `_workflow`.

---

## 1 · Claims

Each claim block reads: **Covers** (design ids), **Predicate**, **Formal** (when it helps), **Scope**, **Min class**, **Violation**, **Check**, **B_f** (fixture data, file `fixtures/known-bad/<id>.<lane>.json`), **B_o** (a live case), **Tautology notes**, **Today**.

Coverage of the required dimensions:
- backward compatibility: C-INFRA-01, C-INFRA-05, C-INFRA-15, and C-CODE-12 when neither new arg is present;
- bad input: C-INFRA-03, C-INFRA-06, C-INFRA-13; C-CODE-01, C-CODE-09;
- idempotency: C-INFRA-08 (an all-pass rerun writes no row); C-CODE-07 (a resume hit writes no row);
- merge-safety: C-CODE-05 (a clean tree descended from the tests head), C-CODE-10 (ff-only adopt);
- audit trail: every row names its proof or step, its input hash, and (for the codebase row) the commit and tree; every refusal names a token (C-INFRA-12, C-CODE-02);
- tenant and user isolation: each script reads and writes the one `--repo` ledger only, touches only the mapped runner (C-INFRA-07), drops `GIT_*` env vars before every child (C-INFRA-10, C-CODE-06), and finds its helpers by its own file location, never by PATH or the cwd (§0.4);
- metric honesty: an empty proof list never reads skipped true (C-INFRA-12); an empty result set reads `EMPTY_RESULT`, never a pass (C-CODE-06); an unread proof reads `PROOF_UNREAD`, never a pass (C-CODE-03).

### 1.1 The driver flag (`gate_phase.py --checker-name`)

#### C-INFRA-01 · GP without `--checker-name` is byte for byte GP₀

**Covers.** E-INFRA-03 (the driver flag that sets the row's checker); the backward-compatibility rule.

**Predicate.** For every argv A that holds no `--checker-name` token and no token starting `--checker-name=` before its first `--`, GP and GP₀, each run on its own twin REPO built the same way, give equal stdout bytes, stderr bytes, exit code and `.truth/ledger.jsonl` bytes after masks, and leave the same file names under `.truth/`. Masks: the row field `at`, `checker.seconds`, `input_stamp`, and the twin's repo path replaced by `@REPO@`. Nothing else gets masked, and the file names never do. GP's usage text and its `-h` text stay exactly GP₀'s.

**Formal.** ∀ A ∈ Corpus01: mask(run(GP, A, REPO₁)) = mask(run(GP₀, A, REPO₂)), where run returns (stdout, stderr, exit, jsonl, names), names is the sorted list of file names under `.truth/`, and mask leaves names alone.

**Scope.** GP's CLI in every mode (checker, inspection, resume-only), pass and fail paths, refusals and help.

**Min class.** E3 + E1; E4 for the jsonl bytes and the file names under `.truth/`.

**Violation.** Any masked byte differs in any corpus row; a file name under `.truth/` differs from the one GP₀'s run leaves; or the usage or help text names `--checker-name`.

**Check.** Corpus01, each row on fresh twins:
- 01a checker passes; 01b checker exits 3 (fail row); 01c resume skip (the latest stage row passed on the same inputs); 01d `--force`;
- 01e stage `infra:runner-a` with no flag (the row's checker = `adapter-a.py`, the argv rule of C-GATE-11);
- 01f `--resume-only`; 01g inspection mode; 01h `--timeout 1` on a hanging checker;
- 01i `--stage BAD`; 01j `-h`;
- 01k `--checker x` (an abbreviation must stay unrecognized, as GP₀ has it);
- 01l `--checker-name red-canary` after `--` (it belongs to the checker's argv and reaches the checker unchanged).

**B_f.** `C-INFRA-01.gate-flag.json`: rows 01a–01l, each with its argv, the masks, and `today` = `holds`; mutants: USAGE gains the flag; a token starting --checker dropped with its value; argparse abbreviations on; the help text names the flag; the name read from the flag only; a new answer key; the resume skip lost without the flag; the flag stolen from the checker's tail; the timeout report reworded; an infra: stage names the row after its runner when the flag is absent; a stray file in the .truth folder.

**B_o.** The tripwire suites `test_gate_phase*` (§0.7) stay green against the built GP.

**Tautology notes.** GP₀ comes from `git show a142b02` plus the digest, never from the working tree (else the claim compares GP with itself); the test also checks that the oracle script is the one in that folder, that the folder sits outside the working tree, and that GP₀'s usage and `-h` text never name the flag. The mask list stays exact: a mask that blanks all of stderr or the whole answer makes the claim vacuous. The mask test feeds each mask pairs that differ only in the four fields (they must compare equal) and pairs that differ anywhere else (they must stay different); a mask that blanks a whole stream, blanks `exit`, `input_hash` or `status`, or blanks nothing reads red. File names under `.truth/` stay unmasked, so a stray file reads red. Null-oracle run (§0.5): the lane's SAMPLE swapped in where GP₀ belongs reads red with ORACLE problems only, because a SAMPLE compared with a SAMPLE reads clean and only the oracle guard names the swap.

**Today.** Holds (GP = GP₀). Red-today pair: T2, the flag on `infra:runner-a` writes a row whose checker reads `red-canary` (base refuses).

#### C-INFRA-02 · The flag on an `infra:` checker run names the row

**Covers.** E-INFRA-03.

**Predicate.** For a checker-mode GP run with `--stage infra:<r>` (r full-matches NAME_RE) and `--checker-name N` (N full-matches NAME_RE): the written row's `checker` = N; the answer's `checker.name` = N; the argv the checker gets, and `checker.argv`, equal the tail after the first `--`, unchanged. Every other answer key and row field equals the GP₀ twin run without the flag, after the C-INFRA-01 masks plus `checker.name` and the row's `checker`.

**Scope.** Checker mode on `infra:` stages only.

**Min class.** E3 + E1; E4 for the row.

**Violation.** The row or the answer names anything but N; the checker gets an argv other than the tail; any other field differs from the twin.

**Check.** Rows:
- 02a pass; 02b fail (exit 3); 02c the form `--checker-name=red-canary`; 02d the flag after `--input`; 02e `--force`;
- 02f no `--force` while the latest `infra:runner-a` row passed on the same inputs: a skip (ok true, exit 0, skipped true) and no row;
- 02g timeout: a fail row whose report starts `TIMEOUT after ` and whose checker = N;
- 02h a checker that cannot start: a fail row whose report starts `CANNOT START: ` and whose checker = N;
- 02i a name that uses every character class NAME_RE allows after its first character (`0a.1_-z`: a digit, a dot, an underscore, a dash); 02j a runner name with a digit, a dot and an underscore (stage `infra:0r.2_x`; the row's stage keeps all of it).
After 02a, PC on REPO reads proof red-canary as `pass` at current_hash (the row carries the right slug, stage, checker and inputs).

**B_f.** `C-INFRA-02.gate-flag.json`: rows 02a–02j; mutants: the name from argv[0] despite the flag; the flag consumed from the tail; the row written with stage infra without the runner; the resume skip lost under the flag; the answer keeps the argv name; the name must start with a letter; no digit allowed after the first character of the name; no dot allowed in the name; no underscore allowed in the name; the runner part of the stage narrowed to letters and dashes.

**B_o.** A live IG drive on REPO (C-INFRA-08 case T6) whose rows read checker red-canary and kill-shard.

**Tautology notes.** The twin comparison must use GP₀ with no flag, not GP with the flag (else equal by construction). The names vary on purpose: rows 02i and 02j put every character NAME_RE allows after the first one into the name and into the runner part of the stage, so a build that narrows either pattern, drops the runner from the row's stage, or names the row from argv[0] reads red. PC's read after 02a uses PC from the built tree, so it adds a second reader of the row; it also needs the adapter key of section 1.2, so that one test stays red until the adapter lane is built too and never turns green from the flag alone. So the lane's SAMPLE (§0.5), built from GP alone, covers rows 02a–02j; that read stays outside the sweep.

**Today.** Red: GP₀ refuses the flag (exit 2), and PC₀ reads the adapter key as UNKNOWN_KEY (§0.6 T4).

#### C-INFRA-03 · Misuse of `--checker-name` refuses and writes nothing

**Covers.** E-INFRA-03 (the flag works on `infra:` stages only; design default 10).

**Predicate.** Each misuse row exits 2, prints nothing on stdout, prints GP₀'s usage text as the start of stderr, and puts exactly one line after it, a line that starts `gate_phase.py: error: `. A value that holds a newline never reaches that line raw (GP₀'s own refusal of an unknown flag echoes it raw, so the build writes it escaped or leaves it out). Rows 03a–03p, forms included, name `--checker-name` in that last line. Ledger bytes (§0.1: the jsonl, the db and the file names under `.truth/`) stay unchanged and the no-spawn marker stays absent.

**Scope.** GP's argument checks.

**Min class.** E3 + E1; E4 for the ledger bytes.

**Violation.** Any exit other than 2; any stdout byte; stderr that does not start with GP₀'s usage text; more or fewer than one line after it; a changed ledger byte or file name (a row, a new db, a stray file); a spawned checker; a last line without the prefix or (03a–03p) without the flag's name.

**Check.** Rows:
- with another mode: 03a `--resume-only`; 03b inspection mode;
- on a stage outside `infra:<r>`: 03c `spec`, 03d `infra`, 03e `infrastructure:x`;
- bad values: 03f empty, 03g `A`, 03h `-x`, 03i `.x`, 03j `a b`, 03k `a/b`, 03l `a:b`, 03m `é`, 03n `a` plus a newline;
- the same bad values in another place or form: 03g-mid `aB` (an upper-case letter after the first character), 03h-eq `--checker-name=-x`, 03i-us `_x`, 03m-mid `aé`;
- 03o the flag twice; 03p the flag with no value; 03q `--checker red-canary` (no abbreviation).
Each row also runs a control: the same argv without the misuse tokens exits 0, so the refusal comes from the misuse alone.

**B_f.** `C-INFRA-03.gate-flag.json`: rows 03a–03q; mutants: the stage check dropped; NAME_RE matched as a prefix instead of whole; the last of a repeated flag accepted; the mode check dropped; the stage checked as a prefix; NAME_RE matched with a dollar; the name check dropped; an empty value taken as no flag; the value made optional; argparse abbreviations on; the usage text changed; an upper-case letter allowed after the first character; the name checked with the word class after the first character; an underscore allowed as the first character; the refusal comes after the checker ran; the refusal comes after the ledger store was opened.

**B_o.** A live GP run in REPO after one `spec` run: the flag on stage `spec`, with `--force`, exits 2 with the shape above (usage, then one line that names the flag) and leaves the ledger bytes as they were (§0.6 T3).

**Tautology notes.** "Exit 2" alone holds at base for an unknown flag, so the check also demands the named flag, the one line and the unchanged ledger, and pairs with the red-today case. GP₀ makes `.truth/ledger.db` only when it opens the store to write a row, so the db and the file names under `.truth/` count as ledger bytes: a build that opens the store before it refuses, or that refuses after the checker ran, reads red. Row 03n has no clean side in GP₀ (its refusal spans two lines), so its B_f runs on GP₀'s own refusal with that one value written escaped, made test-only, and reads clean there; the row itself reads red at base.

**Today.** Holds for every row but 03n (base refuses every unknown flag, but it echoes the raw value, so 03n's text after the usage spans two lines and the row reads red). Red-today pair: T2.

### 1.2 The adapter key (`pipeline_config.py`)

#### C-INFRA-04 · The optional `adapter` key joins the runner's hashed files

**Covers.** E-INFRA-02 (one adapter file per runner, in the hash, so an adapter edit counts as an infra edit).

**Predicate.** For every runner kind, PC reads `runners.<r>.adapter` as follows:
- (a) no `UNKNOWN_KEY` for `adapter` on any kind, nor on a runner whose kind is missing or unknown;
- (b) a non-string value (1, true, an array, an inline table, or a falsy one: 0, false, [], {}) gives exactly one `BAD_TYPE` at path `runners.<r>.adapter`, message `adapter must be a string`, expected `string`, scoped to the runner; the value joins no `files` list; current_hash none;
- (c) a blank string (empty, or only whitespace such as spaces or a tab, as PC₀ reads `workflow`) joins no `files` list on any kind, gives current_hash none, and gives exactly one `RUNNER_FILE_MISSING` at `runners.<r>.adapter` if and only if a gate uses the runner (an unused runner reports none, as PC₀ does for `workflow`);
- (d) a path to a regular file gets listed once in the runner's sorted `files`, as spelled (like `workflow`: no trimming, no normalizing), and current_hash = LG₀.input_hash(repo, files)[0];
- (e) a missing path, or a path that is not a regular file, gets listed in `files`, gives current_hash none, and gives exactly one `RUNNER_FILE_MISSING` (with runner and file fields) at `runners.<r>.adapter` if and only if a gate uses the runner;
- (f) adding the key to a proven runner flips each `pass` proof to `stale`; removing it again restores `pass`; editing the adapter's bytes after a proof passed flips each `pass` proof to `stale`, with `proof_hash` and `current_hash` both shown;
- (g) a `local` runner with an adapter: files = [adapter] (empty for a blank or non-string value), current_hash none, proofs {}, proven none, no `PROOF_VACUOUS`; advisory on tiers B and C; tier A reads `ADVISORY_RUNNER`; a missing adapter gives exactly one `RUNNER_FILE_MISSING` if and only if a gate uses the runner; rules (b) and (c) apply;
- (h) the schema id stays `truth-pipeline-config/1`.

**Formal.** Mirror oracle for (b), (c), (e): for V ∈ {1, true, ["a"], {x=1}, "", "  ", "\t", "ci/none.py", "ci", 0, false, [], {}, " ci/adapter-a.py "}, report(PC, `adapter = V`) = rename(report(PC₀, `merge = V`)) on a ci-hosted runner, where rename maps the path `runners.runner-a.merge` to `runners.runner-a.adapter` and the message `merge must be a string` to `adapter must be a string`.

**Scope.** PC's runner checks and its hash input set; every kind.

**Min class.** E3 + E1.

**Violation.** Any (a)–(h) clause fails; the mirror differs after the rename.

**Check.** One PC run per value and kind on REPO variants, one for a path spelled `./ci/adapter-a.py` (listed as spelled), and per missing-path value once more with the runner used by no gate; (f) runs IG first (canary yes), then PC with and without the key; a second (f) row seeds LG₀ proof rows, runs PC, edits the adapter's bytes and runs PC again.

**B_f.** `C-INFRA-04.config-adapter.json`: one row per value and kind; mutants: the adapter left out of `files`; a blank adapter read as absent; `UNKNOWN_KEY` kept for `local`; a missing adapter reported though no gate uses the runner; a blank adapter listed in `files`; a falsy non-string adapter read as absent.

**B_o.** PC on CFG_A in a live REPO lists `ci/adapter-a.py` in `runners.runner-a.files`.

**Tautology notes.** The mirror uses PC₀'s `merge` handling as an independent oracle; a mirror of PC with itself reads red in the null-oracle run. The mirror covers the ci-hosted kind only, so the self-hosted and local rows carry their own pins (`files`, exact counts, the unused runner, each falsy non-string).

**Today.** Red: `adapter` reads `UNKNOWN_KEY` (exit 1).

#### C-INFRA-05 · PC on a config without the key is byte for byte PC₀

**Covers.** E-INFRA-02; the backward-compatibility rule for PC.

**Predicate.** For every config in which no runner table holds an `adapter` key, PC and PC₀ run one after the other on the same repo give equal stdout bytes, stderr bytes and exit code. No masks. An `adapter` key outside every runner table (at the top level, under `project`, `tests` or `gates`, or under `runners` itself) belongs to this set: it names no runner's adapter, so it reads as at base.

**Scope.** PC's whole report, every finding family.

**Min class.** E3 + E1.

**Violation.** Any byte or exit differs.

**Check.** Corpus05: the example config with planted runner files, with and without LG₀ proof rows; CFG_A minus the adapter line, with and without rows; the typo `adaptor` (still `UNKNOWN_KEY`, same bytes); the key `adapter` outside every runner table (at the top level, under each of `project`, `tests` and `gates`, and under `runners` itself); one config per finding family; a usage error; a missing config; a config that does not parse.

**B_f.** `C-INFRA-05.config-adapter.json`: one row per corpus entry; mutants: `adaptor` accepted as an alias; `adapter` accepted at the top level; `adapter` accepted under `project`.

**B_o.** The tripwire `test_pipeline_config` stays green against the built PC.

**Tautology notes.** PC₀ from `git show` plus the digest, never the working tree.

**Today.** Holds. Red-today pair: PC on CFG_A reads no `UNKNOWN_KEY` (fails at base).

### 1.3 The infra-proof script (`infra_gate.py`)

#### C-INFRA-06 · IG's CLI, its helper calls and its refusal order

**Covers.** E-INFRA-01, E-INFRA-03 (the slug), E-INFRA-05; open question 1.

**Predicate.**
- CLI: `infra_gate.py drive --repo R --tier T [--config P] [--gate G] [--timeout N] [--resume-only]`. `drive` stays the only subcommand. R names an existing folder. T ∈ {A, B, C}. P stays repo-relative: non-blank, no leading `/`, no `..` segment, no CR or LF; default `.truth/pipeline.toml`. G full-matches SLUG_RE; default `codebase`. N holds only the ASCII digits 0-9 and reads ≥ 1 (an Arabic-Indic digit, a superscript digit, a sign, a dot, a space and a trailing newline each refuse); IG passes it to GP as `--timeout N`, and without it passes no `--timeout` (GP's default 600 applies). Each flag at most once. Anything else refuses `usage`.
- Helpers: both helpers run with every env var whose name starts `GIT_` removed. PC runs as `[sys.executable, "-I", <IG folder>/pipeline_config.py, "--repo", <abs R>, "--config", <abs R/P>]`; GP runs as `[sys.executable, "-I", <IG folder>/gate_phase.py, …]`. The project slug comes from the same config bytes through `tomllib` (`project.slug`), never from an arg. The proof list = the runner's `proof` array, in config order; a name repeated later counts once, at its first place (C-INFRA-07).
- A refusal prints one KEYS_IG object: ok false, exit 2, phase `drive`, error `<token>: <detail>`; mode null only for `usage`; gate and tier echo the args (null for `usage`); slug, stage, runner and kind hold their value once read, else null; proofs null except for `driver_refused` and `driver_void` (C-INFRA-10), which carry the full list; skipped false. A refusal before the first GP call writes no row and makes no adapter call.
- Token order (the first that applies names the error):
  1. `usage`
  2. `no_config` (P names no file: a missing path, or a folder)
  3. `config_check_failed`, when any of: PC's stdout holds not exactly one JSON object; PC's exit lies outside {0, 1, 2} or differs from the report's `exit`; an exit 2 whose `reason` does not start `no ledger: ` (a reason starting `zero gates: ` maps to `no_gate_mapping` instead; `ledger replay failed (` and `N mapping(s) read unknown` refuse here); `tomllib` fails on the bytes; the config bytes differ before and after the PC call (detail `config changed during the read`)
  4. `no_gate_mapping` (no gate G, no entry for T, a null runner, or zero gates)
  5. `unknown_runner` (the mapped name holds no runner table)
  6. `bad_runner_name` (the mapped name fails NAME_RE, whatever its kind)
  7. `bad_proof_name` (a proof name fails NAME_RE)
  8. `bad_slug` (`project.slug` missing, not a string, or not a SLUG_RE full match)

**Scope.** IG's CLI and everything before its first GP call.

**Min class.** E3 + E1; E4 for the ledger bytes.

**Violation.** A refusal with another exit, token or key set; a later token winning over an earlier one; a row or an adapter call after a refusal; a helper found through PATH or the cwd; a `GIT_*` var reaching PC or GP.

**Check.** One case per token; pairs of faults where the earlier token must win (a bad `--tier` plus a missing config gives `usage`; zero gates plus an unknown runner gives `no_gate_mapping`; a bad runner name plus a bad slug gives `bad_runner_name`). A `--config` naming a folder gives `no_config`; a `--timeout` of an Arabic-Indic digit, of a superscript two or of `5` plus a newline gives `usage`. A mapped runner named `runnerA`, or `runner-a` plus a newline (a quoted TOML key), gives `bad_runner_name`. The config-change case uses a copied skills tree whose PC appends a comment line to the config, then runs the real PC. The env case sets `GIT_DIR` to a bogus path and reads PC's and GP's env through logging helpers in a copied tree.

**B_f.** `C-INFRA-06.infra-script.json`: one row per token and per pair; mutants: the token order swapped; the slug read from `--slug`; `--config` with `..` accepted; a folder read as a config file; `--timeout` read with `isdigit` (a Unicode digit passes); `--timeout` read with a `$` anchor (a trailing newline passes); the runner name matched at its start only (`runnerA` passes); the runner name matched with a `$` anchor (a trailing newline passes); PC run with the `GIT_*` vars kept.

**B_o.** IG with `--config missing.toml` on a live REPO: exit 2, `no_config`, ledger bytes unchanged.

**Tautology notes.** The refusal token gets compared by TOK, never by a substring search over the whole answer.

**Today.** Red: IG does not exist.

#### C-INFRA-07 · Runner selection, and a phase with nothing to prove

**Covers.** E-INFRA-05; open question 3.

**Predicate.** Let r = `report.gates[G][T].runner` and F′ as §0.1 defines it over `report.gates[G][T].findings`.
- A `local` runner: F′ non-empty gives exit 1, error `<codes[0]>: <codes joined by ", ">` (sorted). Else exit 0 with kind `local`, stage `infra:<r>`, proofs [], no row, no adapter call, skipped false.
- Any other kind: F′ non-empty gives exit 1 with the same error form (`PROOF_VACUOUS` lands here, with no row; `adapter = 1` gives `BAD_TYPE: BAD_TYPE`). Then a runner with no `adapter` key gives `ADAPTER_MISSING: <r>`, exit 1, with `--resume-only` too. Then a guard: a current_hash that is not 64 lowercase hex, or an empty `files` list, gives exit 2 `config_check_failed: no current hash for <r>`.
- On an exit-1 stop before any run, proofs = the full list (each name once, at its first place: PC raises `BAD_VALUE` on a repeated name, so a repeat always stops here), and each entry has row_id null, status null, skipped = (verdict_before == `pass`). A name that PC's report holds no state for reads `unknown`, as does every name on a local runner.
- IG reads, runs and writes for r only: no other runner's proof gets a row or an adapter call.

**Scope.** IG between the PC read and the first GP call.

**Min class.** E3 + E1; E4 for the ledger bytes.

**Violation.** A row or an adapter call for a local runner, a runner with F′ non-empty, a runner with no adapter, or another runner; an empty proof list reading skipped true; a repeated name listed twice on a stop.

**Check.** CFG_A variants: tier C (local); `proof = []` on runner-a (PROOF_VACUOUS); `adapter = 1`; no adapter line; a second ci-hosted runner `runner-b` with its own broken workflow path while tier A maps to runner-a (runner-a still runs); `proof = [red-canary, kill-shard, red-canary]` (exit 1 `BAD_VALUE: BAD_VALUE`, two entries, no call, no row); a local runner with `proof = [x]` (entry `x` reads `unknown`, skipped false); no adapter line plus an unreadable runner file (`ADAPTER_MISSING` first). A copied tree whose PC doctors the report (an upper-case `current_hash`, one of 65 hex digits, one of 64 hex digits and a newline, an empty `files`) gives exit 2 `config_check_failed: no current hash for runner-a`, no call, no row. A copied tree whose PC puts `ADVISORY_RUNNER` into a hosted runner's findings gives exit 1 `ADVISORY_RUNNER: ADVISORY_RUNNER`, no call, no row.

**B_f.** `C-INFRA-07.infra-script.json`; mutants: the local path calls the adapter; P4 codes left in F′ (so a stale proof stops the run); ADAPTER_MISSING checked before F′; a repeated proof name listed twice; the hash guard checked before ADAPTER_MISSING; the hash guard matched at its start only (a 65-character hash passes); the hash guard matched with a `$` anchor (a trailing newline passes); ADVISORY_RUNNER dropped for a hosted runner as well.

**B_o.** IG on tier C of a live REPO: exit 0, proofs [], ledger bytes unchanged.

**Tautology notes.** "No row" gets read from the ledger bytes, never from the answer's `row_id` alone.

**Today.** Red: IG does not exist.

#### C-INFRA-08 · Resume per proof, in config order, stop at the first fail

**Covers.** E-INFRA-04; design defaults 1 and 9.

**Predicate.** For each proof p in config order, the verdict comes from the PC report read at the start. A `pass` verdict skips p (no row, no adapter call). Any other verdict (missing, failed, stale, open, unknown) runs p through GP with `--force`. After an edit of any runner file (the adapter included), every proof runs again, in order, on the new hash. The first proof whose run does not pass stops the run (exit 1 `PROOF_FAILED: <p>`; a run on changed bytes reads `HASH_MISMATCH` first, C-INFRA-09): later proofs keep their old verdicts and get no adapter call. A rerun when every proof reads `pass` writes no row and calls no adapter.

**Formal.** calls = [p ∈ proof order | v(p) ≠ pass] cut after the first p whose row status ≠ pass.

**Scope.** IG drive, non-local runners.

**Min class.** E3 + E1; E4 for the rows.

**Violation.** A pass proof run again; a non-pass proof skipped; a run past the first fail; a sorted order (kill-shard before red-canary).

**Check.** T6 (no ledger: 2 rows, red-canary then kill-shard); a second drive (no row, no adapter line); an adapter edit plus a drive (2 new rows in config order); canary no-red (1 row, kill-shard no call, exit 1 `PROOF_FAILED: red-canary`); one proof pass plus one missing (1 row).

**B_f.** `C-INFRA-08.infra-script.json`; mutants: a stage-level resume (skip all when the latest stage row passed); sorted proof order; no stop after a fail.

**B_o.** T6 in a live REPO, then the second drive.

**Tautology notes.** The order check reads the adapter log and the row order in the jsonl, two readers the script does not write through its answer.

**Today.** Red: IG does not exist.

#### C-INFRA-09 · Each proof row, read back and hash-checked

**Covers.** E-INFRA-03; open question 1.

**Predicate.** Each run writes one row with stage `infra:<r>`, checker = the proof name, slug = `project.slug`, inputs = the runner's report `files`, and model null. IG reads the row back by `row_id` from `.truth/ledger.jsonl`: it must exist with op `gate` and the same slug, stage, checker and status as the GP answer, else `driver_void: <proof>`, exit 2. The GP answer's `input_hash` and the row's `input_hash` must both equal the current_hash of the first PC read, else `HASH_MISMATCH: <proof>`, exit 1, and the run stops. The hash check comes before the fail stop: a run that changed the runner's bytes and also failed reads `HASH_MISMATCH: <proof>`, and its entry still shows status `fail` (so the answer loses neither fact).

**Scope.** IG drive, each GP call.

**Min class.** E4 (the jsonl) + E3.

**Violation.** A row with another stage, checker, slug, inputs or a model; a missing read-back; a hash change that reads as a pass; a failed run on changed bytes that reads `PROOF_FAILED` and hides the change.

**Check.** Canary edit-during: exit 1, `HASH_MISMATCH: red-canary`, kill-shard gets no call, exactly 1 row; a fresh PC then reads red-canary `pass` at the new hash (a labeled residual, §2) and kill-shard `missing`. The same edit with a canary that then fails: exit 1, `HASH_MISMATCH: red-canary`, the red-canary entry status `fail`, exactly 1 row, kill-shard no call; a fresh PC then reads red-canary `failed`. A copied tree whose GP prints a `row_id` that the jsonl lacks gives `driver_void: red-canary`. An id clash: red-canary seeded `fail` with two open items, so the new row's id equals an earlier item record's id; the run reads back its own gate row and exits 0 with two rows.

**B_f.** `C-INFRA-09.infra-script.json`; mutants: the hash check against the answer only; the hash check against the row only; the read-back skipped; the slug taken from the feature slug; the fail stop checked before the hash check; the read-back taking any record with the row's id (an item record wins over the gate row).

**B_o.** T6's two rows in a live REPO hold the four fields and one hash each.

**Tautology notes.** The read-back reads the jsonl bytes, never GP's answer a second time.

**Today.** Red: IG does not exist.

#### C-INFRA-10 · The canary call, through GP, with no shell

**Covers.** E-INFRA-02 (the adapter contract), E-INFRA-07 (stub runner only); design default 4.

**Predicate.** For proof p, IG calls GP once. Before the `--` the flags form exactly this set of (flag, value) pairs, in any order: `--repo` <abs R>, `--slug` <project slug>, `--stage` `infra:<r>`, `--force`, `--checker-name` p, one `--input` per file in the runner's report `files`, and `--timeout` N only when given. No `--model`. The tail after `--` equals exactly [<abs adapter path>, `canary`, p]. The adapter starts with that argv, cwd = R, no shell, and no `GIT_*` env var. Results:

| Case | Result |
|---|---|
| canary hangs past N | a fail row whose report starts `TIMEOUT after `; IG exit 1, `PROOF_FAILED: <p>` |
| adapter not executable | a fail row whose report starts `CANNOT START: `; `PROOF_FAILED: <p>` |
| silent, exit 0 | pass (the E-INFRA-07 limit, kept on purpose) |
| GP exits 2 and prints one JSON object whose `error` holds a string | `driver_refused: <p>: <that error>`, exit 2 |
| GP answer void: not one JSON object, or no `row_id` on a run. GP's exit 2 with nothing on stdout belongs here: a usage refusal prints its reason on stderr only, and a runner file that links outside R causes one | `driver_void: <p>`, exit 2 |

**Scope.** IG's GP call and the adapter's start.

**Min class.** E3 + E1; E4 for the rows.

**Violation.** Any other argv, a shell, a `GIT_*` var, a `--model`, or a result row that differs.

**Check.** A copied tree whose GP logs its argv; a copied tree whose GP prints its answer twice (`driver_void: red-canary`); the adapter log (§0.3); `--timeout 1` with canary hang; mode 0644 on the adapter; canary silent; a runner file that links outside R, with the first proof already passed (GP's usage refusal: exit 2, nothing on stdout, no row, no adapter call; `driver_void: kill-shard`, the first proof skipped).

**B_f.** `C-INFRA-10.infra-script.json`; mutants: `shell=True`; a relative adapter path; the proof name missing from the tail; a GP answer with trailing text read as valid; a GP usage refusal (exit 2, nothing on stdout) read as a refusal that quotes stderr; an empty GP answer that crashes the reader.

**B_o.** T6's adapter log in a live REPO: two lines, `canary red-canary` then `canary kill-shard`.

**Tautology notes.** Canaries run against the stub only (E-INFRA-07); a test that runs a real runner reads out of scope, and a canary that proves nothing (silent) passing stays a named limit, not a claim of teeth.

**Today.** Red: IG does not exist.

#### C-INFRA-11 · `--resume-only` writes nothing and calls nothing

**Covers.** E-INFRA-04.

**Predicate.** With `--resume-only`: nothing under R changes (every folder and file under R but `.git` reads the same before and after, the ledger bytes included); no adapter log line and no no-spawn marker; mode `resume-only`; each entry = {proof, verdict_before, row_id null, status null, skipped = (verdict_before == `pass`)}; exit 0, except F′ non-empty or `ADAPTER_MISSING` (exit 1) or a refusal (exit 2).

**Scope.** IG with the flag.

**Min class.** E4 (ledger bytes and the repo tree) + E3.

**Violation.** Any ledger byte change, a file or folder created, changed or removed under R, an adapter call, a non-null row_id, skipped true on a non-pass verdict (a `failed` proof included), or one skipped flag shared by the whole stage.

**Check.** After T6 (all pass): skipped true for both; after an adapter edit: both stale, skipped false, exit 0; with no ledger: both unknown; tier C: proofs []. With one proof passed and one failed: skipped true for the passing proof only (each entry reads its own verdict), exit 0, no call, no row. On every `--resume-only` run, refusals included, a digest of R's tree (path, kind, sha256 of each file, `.git` left out) matches before and after.

**B_f.** `C-INFRA-11.infra-script.json`; mutants: the flag ignored (a drive runs); one skipped flag for the whole stage (the first proof's); a failed proof counted as skipped; a state file written into the repo.

**B_o.** The workflow probe of C-INFRA-14 on a live REPO.

**Tautology notes.** "Unchanged" compares bytes taken before and after, never the answer's claims. Limits, kept: a write outside R goes unseen, and so does a rewrite with the same bytes (the digest holds content, not the time).

**Today.** Red: IG does not exist.

#### C-INFRA-12 · The IG answer cannot lie

**Covers.** E-INFRA-01.

**Predicate.** stdout holds exactly one line: a JSON object with exactly the KEYS_IG keys. The process exit equals `exit`; ok == (exit == 0); error is null iff exit is 0. Each proofs entry holds exactly {proof, verdict_before, row_id, status, skipped}. An entry without a row: skipped = (verdict_before == `pass`); an entry with a row: skipped false; a non-pass proof not reached: row_id null, status null, skipped false. Top-level row_id and status come from the last proof that ran (null when none ran). Top-level skipped reads true iff exit is 0, proofs is non-empty, and every entry reads skipped. An exception gives exit 2 `internal_error: <Type>` and no traceback on stdout. On `driver_void` and `driver_refused` (C-INFRA-10) the stopping entry holds GP's row_id and status, or null, with skipped false; the top-level row_id and status equal the stopping entry's pair there (null on a void), never an earlier proof's: the stopping proof is the last one that ran, through the gate driver, so a stop never shows a `pass` beside an error.

**Formal.** skipped_top ⇔ exit = 0 ∧ proofs ≠ [] ∧ ∀e ∈ proofs: e.skipped.

**Scope.** Every IG answer.

**Min class.** E3 + E1.

**Violation.** An extra or missing key; ok and exit that disagree; skipped true on an empty list; an error on exit 0; a second stdout line or a traceback; on a driver stop, a top-level pair that differs from the stopping entry's.

**Check.** Every IG case in this doc asserts the key set and the three equalities. A copied tree whose PC raises gives `config_check_failed` (C-INFRA-06, token 3: PC's stdout holds no JSON object), exit 2, one KEYS_IG line, never a traceback and never `internal_error`. IG's own catch-all holds only what IG itself raises, and no black-box case forces that; so `findings-5` accepts either token, and the `no-catch` sample proves that case can read red. On every `driver_void` and `driver_refused` answer the top-level row_id and status must equal the stopping entry's pair; the `void-after-row` case plants a row from the first proof and a void on the second, so a top-level pair copied from the last row-writing proof reads red.

**B_f.** `C-INFRA-12.infra-script.json`; mutants: skipped true on an empty list; ok true with exit 1; top-level pair taken from the last row-writing proof.

**B_o.** T6's answer in a live REPO.

**Tautology notes.** An empty proofs list reading skipped true would count a phase that proved nothing as fresh; the claim forbids it by name (metric honesty).

**Today.** Red: IG does not exist.

### 1.4 The workflow: the `infra` arg

#### C-INFRA-13 · A bad `infra` arg throws before any agent, phase or log call

**Covers.** E-INFRA-06.

**Predicate.** When `infra` is present and bad, PW throws before its first `agent`, `phase` or `log` call, with a message that starts `pipeline: infra: ` and, for a bad key, names that key. It throws when: the value is not a plain object (`undefined`, `null`, an array, a string, a number); it holds a key other than `tier` and `config_path` (the keys of the other args count as unknown here: `slug`, `handoff_path`, `code_paths`, `build_branch`); `tier` is absent or not exactly `A`, `B` or `C` (`['A']`, `' A'` and `'AB'` throw); `config_path` is present but not a non-blank string, or starts with `/`, or holds a `..` segment (split on `/`), or holds CR or LF. Presence reads as in 0.1, for the nested key too: `config_path` set to `null` or `undefined` is present, so it throws. A `..` inside a longer part (`ci/a..b.toml`) is no segment and passes. The throw comes whatever else the args hold (`dashboard: false`, `truth` present, a good `codebase` present).

**Scope.** PW's arg checks.

**Min class.** E3 (the W-stub run) + E1.

**Violation.** No throw; a throw after any call; a message without the prefix or the key.

**Check.** One W-stub case per bad shape; the record's `threw` starts `pipeline: infra: ` and names the key, `threw_name` is none of the engine error names (`NOT_A_DELIBERATE_THROW` of `test_gate_phase_workflow.py`), and `calls`, `phases`, `logs` and `workflow_calls` are all empty. Bad shapes: the value `undefined`, `null`, `[]`, `'x'`, `1`; `{}`; tier `'a'`, `'D'`, `''`, `['A']`, `' A'`, `'AB'`; an extra key `owner`, `slug`, `handoff_path`, `code_paths` or `build_branch`; config_path `''`, `'  '`, `'/x.toml'`, `'a/../b'`, `'..'`, `'a\nb.toml'`, `'a\rb.toml'`, `5`, `null`, `undefined`; and a bad tier or a bad key laid on `dashboard: false`, on `truth` present and on a good `codebase` present (tier `'D'`, config_path `5` and an extra key `owner`, each with `codebase: {handoff_path: 'docs/specs/widget-handoff.json', tier: 'A'}`). Controls (no throw, `Spec` among the phases): `{tier: 'A'}`; `{tier: 'C', config_path: 'ci/pipeline.toml'}`; `{tier: 'B', config_path: 'ci/a..b.toml'}`.

**B_f.** `C-INFRA-13.workflow.json`; mutants: the check moved after `phase('Spec')`; `tier: 'a'` accepted.

**B_o.** A W-stub run with `infra: {tier: 'D'}` on a live scenario.

**Tautology notes.** The zero-call count reads the stub's call log, never the thrown text. Each bad value has its own case, so one shared refusal cannot pass them all; the controls (the `a..b` one included) prove the checks refuse no good arg. A bad infra beside a good codebase pins the order of the two arg checks: a build that runs the codebase checks first throws with the codebase prefix (the tier agreement or the config_path agreement reads an infra that never passed), so the case reads red on it.

**Today.** Red: PW ignores `args.infra` (no throw).

#### C-INFRA-14 · The infra phase in PW: probe, then drive, void answers stop

**Covers.** E-INFRA-01, E-INFRA-04, E-INFRA-06.

**Predicate.**
- Shape: one `phase('Infra proof')`; agent labels `infra-proof:probe` and `infra-proof:drive`; options `phase: 'Infra proof'`, model `sonnet`, effort `low` (the W-stub record shows both calls under the current phase `Infra proof`); prompt `${RELAY}${WHOLE}` + two newlines + the command. A new schema: `required` exactly [`process_exit`]; its properties hold every RELAY_SCHEMA name plus `phase`, `gate`, `tier`, `runner`, `kind`, `proofs`; `slug`, `stage`, `mode`, `error`, `gate`, `tier`, `runner`, `kind` and `proofs` admit null; `proofs` admits an array. RELAY_SCHEMA and TRUTH_SCHEMA stay unchanged.
- Command: `python3 -I ${S}/infra_gate.py drive[ --resume-only] --repo ${SH(A.repo)} --config ${SH(CFG)} --gate codebase --tier ${TIER}`, with CFG = `infra.config_path` when present, else `.truth/pipeline.toml`, and no `--timeout`. The probe carries `--resume-only`; the drive does not.
- Void rule: an answer reads void unless all hold: `exit` === `process_exit`; `phase` === `'drive'`; `mode` === the call's mode (`'resume-only'` for the probe, `'checker'` for the drive; null allowed only with exit 2); exit ∈ {0, 1, 2}; for exit 0 or 1: `slug` a string, `stage` a string starting `infra:`, `proofs` an array, `tier` === TIER, `gate` === `'codebase'`. For the drive, at every exit, the match with the probe holds too: `slug` and `stage` equal the probe's, so a refusal with exit 2 whose slug or stage differs (a null slug included) reads void. (The design says only "slug, stage and mode match"; this strict reading is the claim's pin.) A void answer pushes `{phase: 'infra-proof', row_id: null, status: null, skipped: false, error: 'no_driver_answer', proofs: null}` and returns done(`'infra-proof'`).
- Flow: a probe exit 1 or 2 pushes its entry and returns done(`'infra-proof'`). A probe hit (exit 0 and `skipped === true`; `skipped: 1` is no hit) or a probe with proofs [] pushes the probe's entry and runs no drive. Else the drive runs; a drive exit other than 0 pushes its entry and returns done(`'infra-proof'`).
- Entry: `{phase: 'infra-proof', row_id, status, skipped, error, proofs}` from the deciding answer (the probe's when it stops the run, else the drive's): row_id, status and proofs as the answer gives them (undefined reads null), skipped = (the answer's `skipped` === true), error = the answer's `error` when it is a string, else null. When the deciding answer's `kind` reads `local`, PW logs `infra-proof: runner: local, proofs: none; no row written` once, whatever its proofs hold.
- Placement: after the truth phases when truth is present, else after dashboard-match on both of its paths, and only while stopped_at is null. No new top-level key in the returned value, and `models` keeps exactly its two keys (`inspector`, `author`). With `infra` present, four truth hits continue the run instead of ending it.

**Scope.** PW with `infra` present.

**Min class.** E3 (the W-stub run) + E1.

**Violation.** A drive after a probe stop or a hit; a void answer read as a pass; a phase placed before dashboard-match; a new top-level key.

**Check.** W-stub scenarios, each asserting the labels, the commands, the entry, the logs and stopped_at:
- flow: probe hit (no drive); probe proofs [] with kind `local` (no drive, the log line once) and with a hosted kind (no drive, no log line); probe `skipped: 1` with open proofs (the drive runs); probe exit 1; probe exit 1 that also carries `skipped: true`, and probe exit 1 with proofs [] (each stops: the exit decides, never the hit or the empty list); probe exit 2, a refusal with `mode` null stays valid, and a refusal that also carries `skipped: true` still stops; drive exit 0, exit 1, and a late refusal with exit 2; a drive answer with kind `local` (the log line once);
- each void clause broken once, on the probe (exit 0) and on the drive (exit 0): `exit` ≠ `process_exit`; `phase` not `'drive'`; `mode` wrong, and `mode` null with exit 0; exit 3; `stage` `'spec'`; `slug` not a string; `proofs` null; `tier` `'B'` for TIER A; `gate` other. The exit 0-or-1 clauses again on a failed probe (exit 1) and on a failed drive. A drive whose `slug` or `stage` differs from the probe's, on exit 0, on exit 1, and on exit 2 (a late refusal, and an early refusal that carries a null slug);
- the entry readings: `skipped: 1` reads false; `error: 5` reads null; a refusal with no `row_id`, `status` or `proofs` key reads each as null;
- the command quoting: a repo with an accented letter and a `config_path` with a space (both single-quoted); a config of safe characters only (left bare); a `config_path` holding `'`; the default config;
- placement: four truth hits, passing truth phases and `dashboard: false`, each with infra present (the run goes on to `Infra proof`); with codebase present too, `codebase:drive` after `infra-proof:drive`.

**B_f.** `C-INFRA-14.workflow.json`; mutants: the void rule skips the mode check; the drive runs after a hit; the entry drops `proofs`.

**B_o.** T10 in the W-stub (infra plus codebase, the codebase drive answering one fail): the `infra-proof` entry comes before the `codebase` entry, and stopped_at reads `codebase`.

**Tautology notes.** The stub answers come from the scenario table, never from PW's own text; each void clause gets its own case, so one shared check cannot pass them all by accident. Mutant sweep (R18): each void clause, command flag, quote rule, call option and entry key planted missing or changed turns the lane red, bar two that read equal to the base: the drive's own `slug` string and `stage` prefix clauses (the probe match implies them). The order twins are no equal plants: the hit test, or the empty-proofs test, run ahead of the probe's exit check read a failed or refused probe as a hit or as nothing to prove, so the exit 1 and exit 2 cases that carry `skipped: true` or proofs [] turn them red.

**Today.** Red: PW never reads `args.infra`.

#### C-INFRA-15 · With neither new arg, the W-stub record equals PW₀'s in every mode

**Covers.** The backward-compatibility rule for PW; E-INFRA-06, E-CODE-08.

**Predicate.** For every W-stub scenario with neither `infra` nor `codebase` present, PW and PW₀ give equal records: the agent calls (label, prompt, options, schema), the `phase` calls, the logs, the throw (or none) and the returned value. The workflow `meta` stays unpinned.

**Formal.** ∀ s ∈ Scenarios, `'infra' ∉ s.args ∧ 'codebase' ∉ s.args`: record(PW, s) = record(PW₀, s).

**Scope.** PW in every mode: the Spec box alone, truth present, the not_run path, each stop.

**Min class.** E3 + E1.

**Violation.** Any record field differs.

**Check.** Every scenario table the truth and gate-phase workflow tests read (the `FIX_*` fixtures of `test_truth_gate_workflow.py`, `test_gate_phase_workflow.py`, `test_gate_phase_r4_workflow.py` and `test_gate_phase_r5_workflow.py`), each scenario run with neither new arg on PW and on PW₀ from `git show` plus the digest. The fixture's table list must equal the set of those `FIX_*` constants, so a table added later turns the lane red until it gets listed. One red-today pair row (`15a_infra_present`): the same kind of run with `infra` present shows the infra calls.

**B_f.** `C-INFRA-15.workflow.json`; mutants: RELAY_SCHEMA gains a key; four truth hits stop returning done(null) without infra.

**B_o.** The tripwires `test_truth_gate_workflow` and `test_gate_phase_workflow` stay green.

**Tautology notes.** PW₀ from `git show`, never the working tree; the base text's sha256 and newline count get checked. A table whose runs all give one record says nothing, so it reads red unless it states why every run throws. Mutant sweep (R18): the two table plants (a key added to RELAY_SCHEMA; four truth hits that stop returning done(null) without infra) each make some table run differ from PW₀'s, and a stub failure or an engine throw never counts as the kill.

**Today.** Holds. Red-today pair: with `infra` present, the record shows the infra calls (base ignores the arg).

### 1.5 The codebase script (`codebase_gate.py`)

#### C-CODE-01 · CG's CLI and its refusal order

**Covers.** E-CODE-01 (exit 0 pass, 1 findings, 2 refusal; a refusal writes no row), E-CODE-05 (`head_unknown`).

**Predicate.**
- CLI: `codebase_gate.py drive --repo R --slug S --handoff H --tier T [--config P] [--code-path C]… [--owned O]… [--resume-only] [--timeout N]`. A flag value that breaks its rule below fails as `usage`, and the detail names the flag:
  - S full-matches SLUG_RE (not a prefix match; a space inside or a trailing line break fails).
  - T is exactly `A`, `B` or `C` (case counts: `c` fails).
  - N holds ASCII digits 0-9 only and reads ≥ 1 (default 540). A sign, an underscore, a space, a trailing line break, a non-ASCII digit or an empty value fails; leading zeros pass (`0030` reads as 30).
  - R names an existing folder.
  - H, P, each C and each O (every flag on its own, every repeat) are non-blank, have no leading `/`, no `..` segment and no CR or LF. A `..` inside a name (`a..b`) stays valid. Default P is `.truth/pipeline.toml`.
  - `--code-path` and `--owned` may repeat; each other flag appears at most once; an unknown flag, a flag with no value and a missing required flag (R, S, H, T) fail.
- An internal `check` subcommand takes the same flags minus `--resume-only` and always gets `--timeout N` from the drive. It prints one JSON line on stdout and nothing on stderr, and exits 0 (pass) or 1 (findings); 2 only for its own usage error.
- A drive refusal prints exactly `{"ok": false, "exit": 2, "phase": "drive", "error": "<token>: <detail>"}` (these four keys), exits 2, writes no row, and starts no GP, adapter or test command.
- Token order (the first that applies names the error):
  1. `usage` (SLUG_RE included)
  2. `no_config` (P names no regular file under R: it holds nothing, or it names a folder)
  3. `config_check_failed`: PC's stdout holds not exactly one JSON object; PC's exit lies outside {0, 1, 2} or differs from the report's `exit`; or PC exits 2 with a reason that starts neither `no ledger: ` nor `zero gates: ` (detail = PC's reason)
  4. `no_gate_mapping` (no gate `codebase`, no entry for T, a null runner, or a reason starting `zero gates: `)
  5. `no_handoff`, when any of: H names no regular file or not exactly one JSON object (a second object after the first refuses); `test_ids` not a non-empty list of non-empty strings; `test_command` not a string, blank, or holding LF or CR; `test_files` not a non-empty list of objects with a string `path`; `fixtures` present but malformed; `claims_map` present, not null, and not an object with a string `path`; an absolute path or a `..` segment in any path field of the handoff
     - Present means the key exists, so `fixtures: null` counts as present. Malformed = not an object that holds a string `dir` and a non-empty `files` list of objects that each hold a string `path` (so `null`, `{}`, an empty `files`, a number `dir` and an entry with no `path` all refuse). `claims_map: {}` and `claims_map: false` refuse too: only null or an absent key skips the check.
     - The path fields are `test_files[].path`, `fixtures.dir`, `fixtures.files[].path`, `claims_map.path` and `claims_path` (when a string).
  6. `head_unknown` (`tests_worktree_head` null, missing, or not exactly 40 lowercase hex: upper case, a letter outside a-f, a short or long value, a number and a trailing line break all fail; no fail-open default)
  7. `code_path_empty` (any one `--code-path`, whether first, last or between others, that holds zero tracked regular files once O gets removed; with no `--code-path`, a tracked tree with zero regular files outside O)
- A null or absent `claims_map` does not refuse: it fails at the re-hash (C-CODE-04). Neither does an absent `fixtures`, a bad `id_pattern` (not a string, or one that does not compile) or bad `claim_ids` (for example an empty list): CH exits 2 on these, and the re-hash gives `HANDOFF_CHECK_FAILED` with one non-empty detail string (C-CODE-04). An unknown runner does not refuse: it gives a fail row (C-CODE-03).
- After the refusals, the drive pre-reads: verdict_before = `report.gates.codebase[T].verdict`; proof_ok = (verdict_before == `pass`) or (verdict_before == `advisory` and T == `C`); commit_ok = clean and descended (C-CODE-05). GP runs with `--force` unless proof_ok and commit_ok both hold.
- The drive answer = GP's printed answer (no `phase` key) plus the CG_EXTRA keys. step, token, detail, commit and tree come from the report of the row that an integer `row_id` names, read back from the jsonl; else null. A report that does not parse gives token `CHECK_UNREADABLE`. The process exit equals GP's exit. No JSON from GP gives the refusal `driver_void` (exit 2).
- With `--resume-only` the drive passes `--resume-only` to GP, never forces, exits 0 or 2, and writes nothing.

**Scope.** CG's CLI, its refusals and its drive wrapper.

**Min class.** E3 + E1; E4 for the ledger bytes.

**Violation.** A refusal with another shape, token or exit; a later token winning; a row, a GP run or a test run after a refusal; a forced run skipped while a pre-read fails; a value that breaks a rule above and still runs (a loose slug, tier, timeout, path, head or handoff field); a good value refused (`--timeout 0030`, `--owned a..b`, a `..` inside a name).

**Check.** One case per token; pairs where the earlier token must win (a bad slug plus a missing handoff gives `usage`; zero gates plus a bad handoff gives `no_gate_mapping`; a v2 handoff with head null gives `head_unknown`; `--code-path docs/none` gives `code_path_empty`). One case per value rule: a slug with a space and one with a trailing line break; `--tier c`; `--timeout` `+5`, `5_0`, `5` plus a line break and a non-ASCII digit; a `--repo` that names no folder; every path flag with a blank, a leading `/`, a `..` segment, a CR and an LF; `--config` naming a folder; a second JSON object after the handoff; every malformed `fixtures` form and `claims_map` as `{}` and `false`; each path field absolute or with a `..` segment; a head of 40 `g` and a head of 40 hex plus a line break; two `--code-path` flags with the empty one first and with it last. Each refusal pairs with a pass case on the nearest good value (`--timeout 0030`, `--owned a..b`, a `claims_path` with `..` inside a name), and an absent `fixtures`, a number `id_pattern`, an `id_pattern` that does not compile and an empty `claim_ids` give the `HANDOFF_CHECK_FAILED` row at the re-hash.

**B_f.** `C-CODE-01.codebase-script.json`; mutants: head null read as "any head"; the token order swapped; `claims_map: null` refused; the slug matched as a prefix; the slug anchored with a dollar sign; the tier folded to upper case; the timeout read as a loose integer; the timeout checked with isdigit; the timeout anchored with a dollar sign; a leading zero in the timeout refused; the repo folder left unchecked; a carriage return allowed in a flag path; the blank and line-break checks kept for --handoff only; the .. check kept for --handoff only; the absolute check kept for --handoff only; a .. inside a name refused in a flag path; a .. inside a name refused in a handoff path; a folder accepted as the config; only the first JSON object of the handoff read; a number allowed among the test ids; a carriage return allowed in test_command; fixtures read by truthiness; absent fixtures refused as no_handoff; an empty fixtures file list accepted; fixtures checked as an object only; claims_map read by truthiness; the claims_map path left unchecked; the fixtures dir left unchecked; claims_path left unchecked; id_pattern and claim_ids checked before the re-hash; an id_pattern that does not compile refused as no_handoff; any letter accepted in the head; the head anchored with a dollar sign; a code path read as one pool; only the first --code-path checked; only the last --code-path checked.

**B_o.** CG with `--handoff missing.json` on a live REPO: exit 2, `no_handoff`, ledger bytes unchanged.

**Tautology notes.** The four-key refusal gets compared as a whole object, never by `ok` alone. A check that refuses every odd value fails the pass cases next to the refusal cases.

**Today.** Red: CG does not exist.

#### C-CODE-02 · The steps run in a fixed order, and the report says which one failed

**Covers.** E-CODE-01.

**Predicate.** The check runs four steps in this order and stops at the first failure: `proof_read` (C-CODE-03), `rehash` (C-CODE-04), `commit` (C-CODE-05), `run` (C-CODE-06). It exits 0 on a pass and 1 on a failed step, never 2 (GP turns its own exit into 0 or 1, so a 2 shows only as `checker.exit` in GP's answer). Its report (the row's report and its stdout line) holds exactly these keys: `gate` (`"codebase"`), `tier`, `runner`, `kind`, `verdict_before`, `advisory` (= verdict_before == `advisory`), `step` (one of the four names, or null), `token`, `detail` (sorted strings, cut as below), `detail_count` (the count before any cut, whatever the cut), `commit`, `tree`, `handoff_check` (CH's answer, or null when the re-hash did not run), `run_exit` (an integer, or null). commit and tree (HEAD and `HEAD^{tree}`, as full ids) get read first, so every report carries them, a failed proof read included. A pass row: step null, token null, detail []. The cut holds for every step, not only the re-hash: `detail` and each list inside `handoff_check` keep their first k sorted entries, with one k for all of them. k = 100, unless 100 entries would push the line over GP's 65,536-byte stdout cap (paths of about 400 bytes do); then k is the largest count under 100 that keeps the line, with its newline, under 65,536 bytes. Every report parses with `json.loads`.

**Scope.** Every check report.

**Min class.** E4 (the row's report) + E3.

**Violation.** A later step's token while an earlier step fails; a key missing or extra; a report that does not parse; a line at or over the cap; a cut that differs between `detail` and a `handoff_check` list, that holds for one step only, or that sits below what the cap forces; a `detail_count` that counts the cut list; a check exit of 2.

**Check.** Each failure planted alone and in pairs (a red proof plus a dirty tree reads `proof_read`; an edited fixture plus a failing id reads `rehash`; a dirty tree plus a failing id reads `commit`); a handoff with 150 edited files parses, with `detail_count` 150 and 100 entries in `detail` and in each `handoff_check` list; 150 edited files with paths of about 414 bytes, and again with paths of about 514 bytes (two lists of 100 would pass 65,536 bytes either way) get one shared cut, the largest that fits, with `detail_count` still 150 (the two widths give two different cuts, so a cut fixed at one count fails the other); 120 dirty files (`commit`) and 150 ids the runner never reports (`run`) get the cut of 100 as well; the check's exit reads 0 on a pass and 1 on every failed step.

**B_f.** `C-CODE-02.codebase-script.json`; mutants: the commit step before the re-hash; the cap dropped; the check exits 2 on a failed step; the byte cap dropped; only the detail cut to fit the byte cap; the line cut to a margin under the byte cap; detail_count taken after the byte-cap trim; the detail cut only for the re-hash step; the detail left uncut for the commit step; the detail left uncut for the run step; commit and tree left null on a failed proof read; the cut fixed at the count that fits one width.

**B_o.** T7's pass row in a live REPO.

**Tautology notes.** The order gets proven by pairs, since a single fault cannot tell an order apart. The long-name cases compute the largest cut that fits from the report's own entries and refuse a smaller one, at two widths so that no single fixed count fits both; a guard refuses the case itself when two lists of 100 would fit anyway, so the trim never goes untested. The exit reads from `checker.exit` in GP's answer, the one place a 2 would show. `commit` and `tree` get compared with the test's own `git rev-parse`, never with anything CG prints. A git failure inside the check (a null commit or tree) has no case, since it needs a repo that breaks after the drive's own HEAD read; the claim leaves that edge unspecified.

**Today.** Red: CG does not exist.

#### C-CODE-03 · The proof read comes first, before resume, and a stale proof makes the green red

**Covers.** E-CODE-02; design defaults 6 and 8; open question 4.

**Predicate.** The check reads PC's answer and takes the mapping verdict v = `report.gates.codebase[T].verdict` before anything else. v alone decides, on every tier:
- `pass`: go on.
- `advisory`: tier B gives token `ADVISORY_RUNNER` with detail = the mapping's findings; tier C goes on with advisory true (a pass row may follow); tier A never reads advisory (PC reads it `fail` with `ADVISORY_RUNNER`).
- `fail`: token = the first sorted code; detail = all the mapping's codes, sorted, from `PROOF_MISSING` (a proof with no row), `PROOF_FAILED`, `PROOF_STALE`, `PROOF_OPEN_FINDING` and `UNKNOWN_RUNNER`. One mapping can hold two codes (a proof row red at the current hash plus a stale proof; a proof with no row plus a stale one): the token names the first, the detail lists both. Tier B and tier C read `fail` like tier A: tier C on an undefined runner gives `UNKNOWN_RUNNER` and runs nothing.
- `unknown`: token `PROOF_UNREAD`, detail [], on every tier, tier C included (tier C on the CI runner with no ledger yet). This covers PC exit 1 with an unknown mapping (for example `slug = 1`) and PC exit 2 `no ledger: ` on tier A or B before any proof row.
- An answer the check cannot use reads like `unknown` too (token `PROOF_UNREAD`, detail [], no run): PC exit 2 for any reason other than `no ledger: ` (for example `ledger replay failed (...)` on a read inside the check, after the drive's own read went fine), or no mapping object for the tier. The report then holds no mapping: `runner`, `kind` and `verdict_before` null, `advisory` false. A `no ledger: ` exit 2 on tier C comes from the other tiers' mappings and leaves tier C's own verdict standing.
- A failing proof read makes proof_ok false, so the drive forces: an old codebase pass never hides a red proof. An old pass followed by a proof re-run red on the same hash gives a fail row and no adapter `run` call. A runner-file edit gives `PROOF_STALE` on tier A with no run. Findings of other runners, other gates, and global findings outside the mapping leave the row green.

**Scope.** The proof-read step and the drive's force rule.

**Min class.** E4 (rows) + E3.

**Violation.** A pass row while the mapping reads fail or unknown on any tier, or advisory on tier A or B; a run after a failing read; a resume skip that hides a red proof; the token or detail naming fewer or other codes than the mapping holds; a report that names a runner, kind or verdict PC's answer never gave.

**Check.** IG then CG on tier A (pass); an adapter edit then CG (`PROOF_STALE`, no `run` line in the adapter log); canary no-red after an old pass (fail row); tier B on `local` (`ADVISORY_RUNNER`); tier C on `local` with no ledger (goes on, advisory true); tier A with no ledger (`PROOF_UNREAD`); an unknown runner name on tier A, B and C (`UNKNOWN_RUNNER`); a second runner's broken file (row stays green). Two codes in one mapping: a red proof row at the current hash after an adapter edit (token `PROOF_FAILED`, detail `PROOF_FAILED` and `PROOF_STALE`), a proof with no row alone (`PROOF_MISSING`) and with an adapter edit (token `PROOF_MISSING`, both codes in the detail). Tier C on the CI runner with no ledger (`PROOF_UNREAD`, no run). PC answering exit 2 `ledger replay failed` to the read inside the check, on tier A, B and C, while the drive's own read went fine (`PROOF_UNREAD`, no run, no mapping in the report).

**B_f.** `C-CODE-03.codebase-script.json`; mutants: resume read before the proof; `unknown` read as pass; advisory read as pass on tier B; the token taken from the last sorted code; the detail cut to the first code; the token taken from a fixed list of codes; tier C read as proven whatever the verdict; `fail` read as proven on tier B; an exit 2 inside the check read by its body on tier B; an exit 2 inside the check read by its body on tier C; any exit 2 inside the check read by its body.

**B_o.** T7 then an adapter edit in a live REPO: a second row reading `PROOF_STALE`.

**Tautology notes.** "No run" gets read from the adapter log, never from the report's `step`. The token order gets proven by mappings with two codes, since with one code the first and the last sorted code look alike. The exit-2 fault fires only for the PC call made inside the check (its parent process runs `codebase_gate.py check`), so the drive's own reads stay true and the fixture does not depend on how often the drive reads the config. The unusable-answer cases pin the report's `runner`, `kind`, `verdict_before` and `advisory` against the real PC mapping (null when PC's answer did not reach the check).

**Today.** Red: CG does not exist.

#### C-CODE-04 · The re-hash: CH on the merged bytes, before any test runs

**Covers.** E-CODE-03.

**Predicate.** CG calls CH once, as `[sys.executable, "-I", <CG folder>/../../execute/scripts/check_handoff.py, <abs H>, "--root", <abs R>]`. CH's answer is its whole stdout read as one JSON object (white space around it allowed); two objects, a JSON list, a bare value or any other text do not count as one object. Tokens, the first that applies:
1. `HANDOFF_CHECK_FAILED` when CH's stdout holds not exactly one JSON object, its exit lies outside {0, 1} (an exit 2 `bad handoff` included), `ok` is not a boolean equal to (exit == 0) (the number 1 does not count as `true`), or `edited`, `missing` or `added` is non-empty, whatever the exit and `ok` say; detail = the sorted union of those three lists (a deleted locked file lands in `missing`, a new fixture file in `added`), or exactly one non-empty string naming the fault. When a fault and a non-empty list both apply, either detail meets the claim.
2. `CLAIMS_MAP_NOT_OK` when `claims_map` ≠ `"ok"`; detail [].
3. `FIXTURES_NOT_LOCKED` when `fixtures` ≠ `"ok"`; detail [].
4. `HANDOFF_CHECK_FAILED` when CH exited 1 for any other reason; detail []. A real CH exits 1 only with a list non-empty, so this token needs a faulted CH, and it comes after tokens 2 and 3.
A pass needs exit 0, `claims_map` `ok` and `fixtures` `ok`. The tokens apply on every tier (the proof read comes first, C-CODE-03). A re-hash failure stops the check: the commit step and the test run never start. The detail follows the sort, cut and count rules of C-CODE-02. `handoff_check` in the report holds CH's answer: the one printed object with every list inside it sorted and cut to its first 100 entries (the cut of C-CODE-02); it reads null when stdout holds no such object, and also when the re-hash did not run.

**Scope.** The re-hash step.

**Min class.** E4 + E3.

**Violation.** A pass after any locked byte changed, a locked file deleted or a fixture file added; a token out of order (token 2 or 3 before the lists, token 4 before the locks); a CH answer that does not hold (two objects, a list, no JSON, an exit outside {0, 1}, `ok` against the exit) read as a pass or as a plain answer; the re-hash skipped on any tier; the test run reached after a re-hash failure; a report whose `handoff_check` differs from the answer CG read (a null, an unsorted list, a list past 100).

**Check.** Real CH on tier C: a fixture byte edit (the B_o case): `HANDOFF_CHECK_FAILED`, the path in detail and in `handoff_check.edited`; a locked test edit; a claims-map edit (CH lists the map in `edited`); a locked test deleted, a locked fixture deleted, the claims map deleted and the whole fixtures folder deleted (all `missing`); a test, the map and a fixture all edited (the detail holds the three paths sorted, `handoff_check.edited` sorted); an edited test, a deleted fixture and a new fixture file together (the detail holds all three); 105 new fixture files (the first 100 sorted paths in the detail with `detail_count` 105, and the first 100 in `handoff_check.added`); a new fixture file for a handoff id (`added`); a handoff with `version` 3 (CH exits 2: `HANDOFF_CHECK_FAILED`, one string, CH's error object in `handoff_check`); a v1 handoff naming a good map: `FIXTURES_NOT_LOCKED`; a v1 handoff with no map: `CLAIMS_MAP_NOT_OK`; a v2 handoff with `claims_map` null: `CLAIMS_MAP_NOT_OK`. A fixture edit on tier A and a test edit on tier B (`HANDOFF_CHECK_FAILED`, no run). A faulted CH on a clean repo (a spy changes the real answer, and CG reads the spy's): two objects, no JSON and a JSON list (each `HANDOFF_CHECK_FAILED` with one string and `handoff_check` null); exit 3 with `ok` false and nothing listed, `ok` true with exit 1, `ok` false with exit 0 and `ok` the number 1 with exit 0 (each `HANDOFF_CHECK_FAILED` with one string); `ok` true and exit 0 with a changed file listed (`HANDOFF_CHECK_FAILED` with that path); exit 1 with `ok` false and nothing listed (`HANDOFF_CHECK_FAILED`, detail []), and the same fault on a handoff with `claims_map` null (`CLAIMS_MAP_NOT_OK`) or no locked fixtures (`FIXTURES_NOT_LOCKED`).

**B_f.** `C-CODE-04.codebase-script.json`; mutants: `fixtures: "unlocked"` accepted; `added` ignored; CH found through PATH; `edited` ignored; `missing` ignored; the union read from the first non-empty list only; the detail left in CH's order; the claims map token checked before the lists; the fixtures token checked before the lists; the fixtures token checked before the claims map token; the exit-1 token checked before the two locks; claims_map not ok passes; CH run without `-I`; CH given a relative handoff path; handoff_check left null; handoff_check lists left in CH's order; handoff_check `added` not cut; CH exit 2 read as a plain answer; a CH exit outside 0 and 1 accepted; CH's stdout read by its first JSON object; handoff_check holding any JSON value CH printed; an unreadable CH answer given an empty detail; ok and the exit code not compared; ok compared by equality, a number 1 read as true; an exit 1 with nothing listed read as a pass; the lists read only after an exit 1; the re-hash left out on tiers A and B; the test run reached after a re-hash failure.

**B_o.** A fixture edit committed in a live REPO, then CG: a fail row at step `rehash`.

**Tautology notes.** CH runs as a separate process from its own file. The B_o case and every real-CH case run the real CH on the repo bytes, and the expected detail comes from the oracle's own run of the real CH on the same bytes, or from fixed paths, never from CG; a stubbed CH answer reads out of scope for those. The faulted-CH cases wrap the real CH in a spy that changes one field of its answer, or prints something else. They pin `handoff_check` against what the spy handed to CG (the spy's log of CH's stdout), never against the real-CH oracle, and each runs on a clean repo, or on a handoff that fixes the lock values, so the fault is the only reason to fail. Token 4 needs that fault, since a real CH never exits 1 with empty lists. The tier A and tier B cases read "no run" from the adapter log, never from the report's `step`.

**Today.** Red: CG does not exist.

#### C-CODE-05 · The commit under gate: clean, descended from the tests, never merged by the phase

**Covers.** E-CODE-05; design defaults 2 and 7; open question 5.

**Predicate.**
- `tree_dirty`: from `git status --porcelain=v1 -z --untracked-files=all`, read with `--no-optional-locks` and split on NUL. Every entry counts: a tracked edit, a deletion, a staged or unstaged add, a rename or copy, an untracked file. A new file in a new nested directory counts as the file, never as its directory. Each path stays raw, as git wrote it (a space or a double quote stays in the name; never git's quoted form).
- A path counts when it lies under a code path (any one of several `--code-path` values; anywhere when none is given) and not under O. "Under" is the §0 rule, whole segments only: equals P, or starts with `P/`. So `src-old/x.py` lies outside `src`, and `.truth-notes/x.txt` lies outside `.truth`.
- O holds the file or the directory: `.truth`, the handoff path, the handoff's `claims_map.path`, and every `--owned` path. A path equal to an owned path reads owned, so a handoff or a map that git shows as modified, deleted or untracked does not count.
- Ignored files do not count. Both paths of a rename count, each judged by itself: with `--code-path src`, a rename of `src/extra.py` to `docs/extra.py` counts one path, the old one. Detail = the counted paths, sorted.
- A `git status` that fails never reads clean: the step fails `tree_dirty` with a detail of one non-empty message (its wording free), and the pre-read gives `commit_ok` false.
- Then `not_descended`, only when the tree reads clean (a dirty tree with an unknown head fails `tree_dirty`, with the paths): `git merge-base --is-ancestor <head> HEAD` fails, or git does not know the head; detail [head]. A head equal to HEAD descends (git counts a commit as its own ancestor), so a handoff that names the current HEAD passes.
- commit = the full 40-hex `HEAD`; tree = the full `HEAD^{tree}`.
- The pre-read runs before resume, applies the same rules and sets `commit_ok`; `--force` goes on exactly when the proof or the commit does not read ok (C-CODE-01). So a dirty tree or a HEAD not descended from the head gives a fail row even when the inputs match an old pass: after a pass at the tests' head, a new orphan commit with the same tree fails `not_descended`, and the old pass never resumes.
- CG never merges, pushes, commits, stages, checks out or resets.

**Scope.** The commit step and the drive's pre-read.

**Min class.** E3 + E4.

**Violation.** A pass row with a counted dirty path, or with a HEAD that does not descend from the head; a failing `git status` read as clean; an old pass that resumes on a dirty tree or a HEAD not descended (the force flag missing); a path counted outside the code paths, or one under O or ignored; a counted path left out (a tracked change, a deletion, a staged entry, one path of a rename, a file in a new nested directory); a detail in git's quoted form, in git's order, or with a directory in place of its files; a change to HEAD, the index or a ref by CG.

**Check.** Each item runs as its own case in a scratch REPO. Counted (a fail row, step `commit`, token `tree_dirty`): an untracked file in `src/` after a pass (the path in detail); a new file in a new nested directory under `src/` (the file named); a file named with a space and double quotes (the raw path); a changed tracked file and a new file, both under `src` (both named, sorted); a deleted tracked file; a new file staged with `git add`; a staged rename of `src/widget.py` (both paths in detail); a committed `src/extra.py` renamed to `docs/extra.py` with `--code-path src` (the old path only); a new file under `.truth-notes/`; two `--code-path` values with a new file under each and a third under neither (the first two, sorted); a dirty tree with a well-formed head that names no commit (`tree_dirty`, the path); `git status` failing (a bad `status.renames` value, set as the last step: one message, and `commit_ok` false in the pre-read). Not counted (a pass row): a new file under `.truth/`; a file ignored through `.git/info/exclude`; `--code-path src` with an untracked file under `docs/`, and one under `src-old/`; the handoff, then the claims map, each taken out of the index with `git rm --cached` (git shows a staged deletion and an untracked file at the same path, the bytes stay); a new file at an `--owned` file path and one under an `--owned` directory; a bare remote named `origin` (no push); a clean tree whose tracked file got a new mtime after the index refresh (git holds old stat data for it, and a git read that refreshes the index on its own would rewrite it). Heads: a HEAD on an orphan branch whose one commit holds the same tree (`not_descended`, detail [commit 1]), with no earlier pass, and after a pass at the tests' head (a forced fail row, never a resume); a head that names no commit (`not_descended`, detail [that head]); a handoff that names the current HEAD (a pass row). Refs, index and HEAD bytes equal before and after every case.

**B_f.** `C-CODE-05.codebase-script.json`; mutants: untracked files ignored; `--is-ancestor` arguments swapped; the pre-read after resume; an owned path matched as a string prefix; a code path matched as a string prefix; a path equal to an owned path not read as owned; `.truth` left out of the owned set; the handoff left out of the owned set; the claims map left out of the owned set; the --owned values left out of the owned set; only the first --code-path used; only the last --code-path used; untracked files listed one directory deep; only untracked files counted; deleted files not counted; staged-only entries not counted; the status read as lines, without -z; a rename counted as a pair; the descent checked before the tree; a head equal to HEAD read as not descended; the force flag leaving out the descent; a failing git status read as clean in the check; a failing git status read as clean in the pre-read; the tree staged with git add -A; an empty commit made on a pass; HEAD reset to the tests' head; the tests' head checked out; the tests' head merged in; HEAD pushed to origin; ignored files counted; the old path of a rename left out; a path outside the code paths counted; owned paths counted; the head left out of the detail; the pre-read leaving out the descent; the pre-read leaving out the tree; the pre-read counting owned paths; the pre-read ignoring the code paths; git run without --no-optional-locks.

**B_o.** T7 in a live REPO: `commit` and `tree` equal `git rev-parse HEAD` and `HEAD^{tree}`.

**Tautology notes.** git gets read by the test itself, never through CG's report. Every expected detail comes from paths the case writes itself. The pre-read's `commit_ok` and the force flag come from the oracle's own `git status` and `merge-base` runs on the same repo bytes, never from CG. The failing-status case breaks `git status` alone (the bad config value goes in last, so every earlier setup git call works), and the oracle reads the same failure on the same repo. The handoff and map cases leave the bytes alone (`git rm --cached`), so CH's hash and the claims map's `edited` flag stay quiet and the commit step is the only reason to fail. The stale-index case sets the mtime after the harness's own index refresh, so a git read without `--no-optional-locks` shows as an index byte change. The rename case commits a second tracked file first, so `src` never goes empty (that would refuse `code_path_empty`).

**Today.** Red: CG does not exist.

#### C-CODE-06 · Every handoff test id reads green, by script, on the gated commit

**Covers.** E-CODE-04; design default 3.

**Predicate.**
- An ids file holds the handoff's `test_ids` as LF-ended lines in handoff order, under `tempfile.gettempdir()`, removed after the run.
- With an `adapter` key on the mapped runner: argv `[<abs adapter>, "run", "--commit", <HEAD>, "--test-command", <handoff test_command>, "--ids-file", <path>]`, no shell, cwd R, no `GIT_*` env var; the stripped stdout must hold one JSON object; the adapter gets N seconds and GP gets N + 60. An adapter exit other than 0, or a timeout, gives `RESULT_UNREADABLE`.
- With no `adapter` key: `shlex.split(test_command)` (a shell word such as `$HOME` stays a literal argument), no shell, cwd R, env `TRUTH_RUN_RESULT` (a fresh temp path), `TRUTH_RUN_IDS` (the ids file) and `TRUTH_RUN_COMMIT` (HEAD); the command gets N seconds; CG reads the result file and records `run_exit`. An exit other than 0, a timeout, or no file gives `RESULT_UNREADABLE`.
- The handoff's `test_command` gets used, never `[tests].command`.
- Tokens, the first that applies:
  1. `RESULT_UNREADABLE`: not exactly one object, schema ≠ `truth-run-result/1`, a missing key among `schema`, `commit`, `results`, `env_error`, a non-boolean `env_error`, `results` not an object (a list reads here), or a status outside pass, fail, skip, error on any `results` entry, an id the handoff does not list included; detail = exactly one non-empty string
  2. `RUN_OF_OTHER_COMMIT`: `commit` ≠ HEAD as an exact string (a short id fails, and so does the same id in upper case); detail [the result's commit]
  3. `ENV_ERROR`: `env_error` true
  4. `EMPTY_RESULT`: `results` holds no entry
  5. `ID_MISSING`: a handoff id absent from `results`; detail = the missing ids, sorted
  6. `ID_NOT_GREEN`: a handoff id reading skip, fail or error; detail = those ids, sorted (the handoff's own order never shows in a detail)
  7. `UNMERGED_SHARD_RESULT`: kind `ci-hosted` and `merged` not exactly true (`shards` stays unchecked)
- Extra ids in `results` with a valid status change nothing.
- Each adjacent pair in the token list has its own case where both tokens apply, and the first of the pair wins.

**Scope.** The run step.

**Min class.** E3 + E4.

**Violation.** A pass with any id not green, a skip or an error read as green, a result for another commit (under any spelling), an env error, an empty set, an unmerged ci-hosted result, or the config's command used; a token out of order; a detail not sorted; a run that gets more than N seconds; the local command run through a shell; an ids file not in handoff order.

**Check.** Each run mode of §0.3 on tier A, and each local mode on tier C; the adapter log shows argv and no `GIT_*`; the local log shows the handoff's command ran (a run of `[tests].command` writes no result file, so it reads red); extra-id reads pass. The test's stub adds these modes: `upper-commit` (C in upper case), `two-fail` and `two-missing` (both handoff ids; the cases reverse the handoff's id order so a detail left unsorted differs from a sorted one), `fail-missing`, `error-status`, `merged-one` (`merged` the number 1), `results-list`, `extra-bad-status`, and `hang` (past a short `--timeout`); a run mode name joined with `+` applies each part in order, so one result can break two rules at once. A local command with a shell word (`$HOME`) and a local `hang` under `--timeout 2` read the no-shell and N-second rules.

**B_f.** `C-CODE-06.codebase-script.json`; mutants: skip read as green; a prefix match on commit; `[tests].command` used; `merged` read as truthy; a case-folded match on commit; the detail left in handoff order; error read as green; `merged` compared with equals; a results list read as empty; status read for the handoff ids only; the adapter given N plus 60 seconds; the ids file written sorted; the local command run through a shell; the local command given N plus 60 seconds; the commit checked before the status; env_error checked before the commit; the empty set checked before env_error; a failing id checked before a missing id; the merge flag checked before the ids.

**B_o.** T10's failing id in a live REPO: `ID_NOT_GREEN` with that id.

**Tautology notes.** The stub writes what the case asks; the check never reads its own expected value from the stub. An empty result set reads `EMPTY_RESULT`, never a pass (metric honesty).

**Today.** Red: CG does not exist.

#### C-CODE-07 · The row's inputs, one row per change, and resume

**Covers.** E-CODE-06; design default 7.

**Predicate.**
- Inputs, sorted and unique, each file named once under its normal name (`./tests/x` and `tests/x` give one entry): H; the claims map path when present; every `test_files` path and every `fixtures.files` path; the config path (the `--config` value, also when it names a file outside `.truth`); `report.runners[r].files`; the code files = `git ls-files -z` (tracked files only, never an untracked one; limited to the code paths when given) minus O. O always holds `.truth`, H, the claims map path (when present) and every `--owned` value, and it matches whole path segments: an owned file drops that file, an owned folder drops its whole subtree, and a sibling that shares only the first letters of a name (`x.md.orig`, `.truth-notes.md`, `ci.txt`) stays. Tracked names stay raw, a non-ASCII or quoted name included (read with `-z`, never in git's quoted form). A path that is no regular file drops out of the inputs: a symlink, a tracked file deleted from the working tree, a missing path, a folder.
- GP runs as `gate_phase.py --repo R --slug S --stage codebase [--force] --timeout <N+60> --input … -- <sys.executable> -I <abs CG> check …` (`--force` as C-CODE-01 sets it). The check gets the drive's own `--repo`, `--slug`, `--handoff`, `--tier`, `--config` (when given), every `--code-path`, every `--owned` and `--timeout N`. The probe carries `--resume-only`, no `--force`, no `--timeout` and no `--` tail. The row's checker reads `codebase_gate.py`; model null.
- Unchanged bytes after a pass give no second row (a resume hit: skipped true). A code, fixture, test, map, config or adapter edit gives a new row. An edit to an owned file changes nothing: the second drive skips. The row T7 wrote under `.truth` never enters the inputs, even when the ledger file is tracked.
- `--resume-only` writes nothing and never forces, an untracked file in the tree included (the hit stays a hit).

**Scope.** The drive's GP call and the row.

**Min class.** E4 + E3.

**Violation.** A second row on unchanged bytes; no row after an input edit; a new row after an edit to an owned file; an owned path in the inputs, or a sibling dropped because its name starts like an owned one; a symlink, a deleted or missing path, or an untracked file in the inputs; inputs unsorted, listed twice, absolute or named in two ways; a quoted tracked name; a check that gets other flags than the drive; a probe that forces or carries a timeout.

**Check.** T7 then the same drive (no new row, skipped true); a committed edit to `src/widget.py`, to a fixture, to the adapter, to the claims map, to a locked test and to the config (each a new pass row: the input hash moved); a committed symlink under `src/` and a tracked file deleted from the working tree (both absent from the inputs); `--config ci/pipeline.toml` after a move (the config stays an input and the check gets the same flag); an `--owned` file plus an `--owned` folder next to siblings that stay (`x.md.orig`, `.truth-notes.md`, `ci.txt`); an edit to an owned file after a pass and a tracked ledger (the second drive skips both times); tracked files named `src/café notes.py` and `src/odd name "q".py` (raw names); a handoff that names `./tests/test_widget.py` (one entry); an untracked file under `--resume-only` (still a hit); the row's input paths equal the oracle list built by the test from git and the config, and the cases pin that list as a literal.

**B_f.** `C-CODE-07.codebase-script.json`; mutants: owned paths left in; the runner files left out; the fixture files left out of the inputs; the test files left out of the inputs; the claims map left out of the inputs; the config left out of the inputs; the handoff left out of the inputs; the code files left out of the inputs; the code paths ignored in the inputs; the regular-file filter dropped from the inputs; a tracked symlink read as a regular file; the inputs not sorted; the inputs listed twice; an owned path matched as a string prefix in the inputs; the config folder matched as a string prefix in the inputs; an owned file read as a folder in the inputs; an owned folder read as a plain file in the inputs; `.truth` left out of the owned set of the inputs; the stage named wrong; every run forced; no run forced; the resume probe carries a timeout; the resume probe forced like a run; the check command without the config; the check command without the code paths; the check command without the owned paths; the check run without -I; the runner files taken from another tier; the runner files made absolute; the GP timeout without its 60 s margin; the check timeout with a 60 s margin; an untracked file read as a code file; git ls-files read without -z; the input names not normalized.

**B_o.** T7 twice in a live REPO: one row.

**Tautology notes.** The oracle list gets built from `git ls-files` by the test, never from CG's own list; the pinned literal lists keep the oracle from drifting with the sample.

**Today.** Red: CG does not exist.

### 1.6 The pill (`ledger.py pills`)

#### C-CODE-08 · `pills` reads stage `codebase`

**Covers.** E-CODE-07; design default 5.

**Predicate.** For each element e that `pills(slug, element)` lists (the element set and its slug es keep LG₀'s rule), `verified` = the gate row with the highest id among rows with slug = es and stage exactly `codebase` exists and has status exactly `pass`. `element`, `slug`, `validated` and `owner` keep LG₀'s rule. Each pill keeps LG₀'s key order (`element`, `slug`, `verified`, `validated`, `owner`), and the CLI `ledger.py --repo R [--slug S] pills [--element ID]` keeps printing one object `{"pills": [...]}` in LG₀'s bytes. No other stage feeds `verified`: not `ship`, not `Codebase`, not `infra:<r>`, and no name that only starts or ends with `codebase` or qualifies it (`codebase-old`, `precodebase`, `codebase:A`). A gate row at another stage neither lifts nor lowers `verified`.

**Formal.** For every write sequence W through LG's API or CLI (a hand edit of one ledger line, replayed by `rebuild()`, counts as a write): pills(LG, W) = pills(LG₀, W′), where W′ = W with each gate row's stage `codebase` written as `ship` and each `ship` written as `ship-old`. Equal means equal values and equal printed bytes: the API driver's stdout and the stdout of each CLI run.

**Scope.** LG `pills()` and its CLI.

**Min class.** E3 (LG in a fresh temp repo, one run per row, 60 s limit; a timeout or a missing tool reads red) + E1 (the test's own read of stdout); E4 (the `.truth/ledger.jsonl` lines read back) for the rows written.

**Violation.** verified true with no latest `codebase` pass for es; verified false with one; a row at another stage, or a stage name that only contains `codebase`, moves `verified`; a status other than exactly `pass` (a hand-edited `PASS`, `passed` or `pass `) reads as a pass; `validated` or `owner` stops following the latest signoff of the element when that signoff sits under another slug; an element linked twice answers with a slug other than its first link's; an unlinked element answers a slug other than the slug argument; an older row with a later `at` stamp answers instead of the highest id; any other key, the key order, or the CLI shape or bytes differ from LG₀ under the mirror.

**Check.** A fresh repo per row; `link(s, "element:E-1", "requirement:R-1")` under slug `s`; gate rows written through `Ledger.gate` (any checker, inputs []), except rows 08o, 08p, 08q and 08r (a hand edit of one ledger line, then `rebuild()`), 08s (a `signoff` written under slug `t`) and 08t (a second `link` under slug `t`). Row 08u reads `pills("s", "E-9")` only, for an element with no link, instead of the four reads. Hand-written expected values for E-1:

| Row | Gate rows, in write order | Expected |
|---|---|---|
| 08a | `codebase` pass | verified true |
| 08b | `codebase` pass, then `codebase` fail | verified false |
| 08c | `codebase` fail, then `codebase` pass | verified true |
| 08d | `ship` pass only (a hand-written row) | verified false |
| 08e | `codebase` pass under slug `t` only | verified false |
| 08f | none | verified false, validated false, owner null |
| 08g | `codebase` pass, plus `signoff(s, "E-1", "acme-owner", "D-1", "yes")` | verified true, validated true, owner `acme-owner` |
| 08h | 08a, read through the CLI: `ledger.py --repo R --slug s pills` and `ledger.py --repo R pills --element E-1` | each prints one object `{"pills": [...]}` whose E-1 entry reads verified true |
| 08i | stage `Codebase` pass | verified false |
| 08j | stage `infra:runner-a` pass | verified false |
| 08k | `codebase` pass, then fails at `ship`, `infra:runner-a` and `Codebase` | verified true |
| 08l | `codebase` fail, then passes at `ship`, `infra:runner-a` and `Codebase` | verified false |
| 08m | passes at `codebase-old`, `precodebase` and `codebase:A` | verified false |
| 08n | `codebase` pass, plus two signoffs on E-1: `("acme-owner", "D-1", "yes")`, then `("acme-other", "D-2", "no")` | verified true, validated false, owner `acme-other` |
| 08o | `codebase` pass, then a second `codebase` row whose ledger line a hand edit sets to status `PASS`, replayed by `rebuild()` (the API takes only `pass` and `fail`, so only a hand edit plus a replay writes it) | verified false |
| 08p | `codebase` pass whose ledger line a hand edit stamps `at` 2999-12-31T23:59:59 (replayed by `rebuild()`), then `codebase` fail | verified false (the highest id answers, whatever the stamps say) |
| 08q | `codebase` pass, then a second `codebase` row whose ledger line a hand edit sets to status `passed`, replayed by `rebuild()` | verified false (the status compares exactly: no prefix match) |
| 08r | the same with status `pass ` (a trailing space) | verified false (no trimming either) |
| 08s | `codebase` pass, plus `signoff("t", "E-1", "acme-owner", "D-1", "yes")` written under another slug `t` | verified true, validated true, owner `acme-owner` (the latest signoff of the element answers whatever its slug, LG₀'s rule) |
| 08t | `link("t", "element:E-1", "claim:C-2")` after the first link under `s`, then `codebase` pass under slug `t` only | verified false, slug `s` (the element keeps its first link's slug, so the pass under `t` feeds nothing) |
| 08u | `codebase` pass under `s`, read through `pills("s", "E-9")` for E-9, an element with no link | element E-9, slug `s`, verified true (an unlinked element keeps the slug argument, LG₀'s fallback) |

Each row also runs the mirror: LG on W and LG₀ on W′ give equal lists and equal bytes (the API driver's stdout and the stdout of each CLI run), and an oracle that printed other bytes, answered fewer reads or ran fewer CLI calls reads red.

**B_f.** `C-CODE-08.ledger-pill.json`: rows 08a–08u, each with its writes, the expected entry, the wrong answers that must read red, and `today` (08a, 08c, 08d, 08g, 08h, 08k, 08l, 08n, 08s and 08u read red at base; 08b, 08e, 08f, 08i, 08j, 08m, 08o, 08p, 08q, 08r and 08t hold); row 08u also carries its own `reads` list (E-9 under slug `s`). Mutants (`mutants`): the read left at `ship`; any stage read; the slug filter dropped; the stage compared without case. Test-only mutants (`test_only_mutants`): the oldest row read; no row reads verified true; owner dropped; slug taken from the arg; CLI key renamed; CLI prints a bare list; key order changed; CLI output sorted; stage prefix match; stage suffix match; a fail at another stage demotes; a `ship` pass also counts; signoff read oldest first; any status but `fail` reads as a pass; status compared without case; rows ordered by `at` instead of id; status read by `startswith("pass")`; status read after `strip()`; status read against a set of pass words (`pass`, `passed`, `ok`); signoff read with a slug filter; link read taking the last link; an unlinked element answering no slug instead of the slug argument. Each plants on the sample (LG₀ with the one-line stage patch), which must hold every row, and each reads red on the rows it names.

**B_o.** T7 then T8 in a live REPO: after CG's pass row for slug `widget`, with E-1 linked under `widget`, `ledger.py --repo REPO --slug widget pills` reads verified true; before CG it reads false, and LG₀ on the same REPO still reads false. The live check proves its own machinery apart from the build: with stub IG and CG that write their rows through the base ledger, it reads green for the sample, and red for the base ledger, for a pill left at `ship` (at T8) and for a fail-open pill (before CG).

**Tautology notes.** The expected values stay hand-written per row, never computed by LG. The mirror runs LG₀ from `git show` plus the digest, an oracle the build cannot edit; a mirror of LG with itself reads red in the null-oracle run (08a differs), and a patch anchor that hits nothing, or twice, errors in the null-target run. The row test reads the target only; a second test per row proves the checker apart from the target (sample, wrong answers, mutants), so a red row never hides a broken checker. Row 08p pins the highest-id rule with no clock: a hand edit gives the older row a far-future `at`, so a read ordered by `at` answers the old row and reads red, and no test waits for a clock tick (R13). Residuals, named and not pinned: freshness against the bytes on disk stays out (BOX-12); the other `ledger.py` commands keep their bytes under the C-LEDGER claims of `ledger-claims.md` only; `validated` and `owner` follow the latest signoff of the element whatever its slug (LG₀'s rule), and rows 08q and 08r pin the hand-edited statuses `passed` and `pass ` (a prefix, a trim or a set of pass words reads red), 08s a signoff under another slug, 08t an element with two links and 08u an unlinked element; the B_o compares parsed values, so the unit rows carry the byte rule.

**Today.** Red: base reads `ship` (line 164), so 08a, 08c, 08d, 08g, 08h, 08k, 08l, 08n, 08s, 08u and B_o read red, and 08b, 08e, 08f, 08i, 08j, 08m, 08o, 08p, 08q, 08r and 08t hold. Supersedes the C-LEDGER-05 `ship` sentence (the superseded table): `test_C_LEDGER_05_pills_from_gate_and_signoff` (`test_ledger.py` 116–123, the `ship` row at line 120) reads red once the build lands, and the test author's retire commit re-pins it to `codebase`; this claim's lane never edits it. Freshness against the bytes on disk stays out (BOX-12).

### 1.7 The workflow: the `codebase` arg

#### C-CODE-09 · A bad `codebase` arg throws before any agent, phase or log call

**Covers.** E-CODE-08 (the arg checks and the agreement rule).

**Predicate.** A good path = a string that is not blank, does not start with `/`, holds no `..` segment (split on `/`), and holds no CR or LF. When `codebase` is present and bad, PW throws before its first `agent`, `phase` or `log` call, with a message that starts `pipeline: codebase: ` and, for a bad key, names that key. It throws when:
- the value is not a plain object (`undefined`, `null`, an array, a string, a number, `true`);
- it holds a key other than `handoff_path`, `tier`, `config_path`, `code_paths` and `build_branch`;
- `handoff_path` is absent or not a good path;
- `tier` is absent or not exactly `A`, `B` or `C`;
- `config_path` is present and not a good path;
- `code_paths` is present and not a non-empty array of good paths (`[]` throws);
- `build_branch` is present and not a non-blank string, or holds CR or LF, or starts with `/`, or holds a `..` segment.

When `infra` is present too (and passes C-INFRA-13), PW also throws, with the same prefix, when `codebase.tier` !== `infra.tier` (naming `tier`), or when collapse(`${A.repo}/${c}`) !== collapse(`${A.repo}/${i}`) (naming `config_path`), where c and i = each arg's `config_path`, or `.truth/pipeline.toml` when absent. Every check runs before PW's first `agent`, `phase` or `log` call, whatever else the args hold (`dashboard: false`, `truth` present). Presence reads as in 0.1, for each nested key too: `config_path`, `code_paths` or `build_branch` set to `null` or `undefined` is present, so it throws. A `..` inside a longer part (`docs/a..b.json`, `src/a..b`) is no segment and passes; for `build_branch` only the segment rule is pinned, so a name such as `a..b` stays unpinned (git refuses it later, at adopt). Every entry of `code_paths` gets checked: a bad first, middle or last entry throws. The order among several bad keys stays unpinned: a case with two bad keys accepts either name, and with `infra` and `codebase` both bad either prefix may win; with only `infra` bad (a good `codebase` beside it), the throw carries the infra prefix and names the infra key, never the agreement.

**Formal.** bad(codebase) ⇒ threw ∧ prefix(threw) = `pipeline: codebase: ` ∧ calls = phases = logs = workflow_calls = [].

**Scope.** PW's arg checks.

**Min class.** E3 (the W-stub run) + E1.

**Violation.** No throw for a bad shape; a throw for a good one; a throw after any call; a message without the prefix or the key.

**Check.** One W-stub case per bad shape: the record's `threw` starts `pipeline: codebase: ` and holds the key name; `threw_name` is none of the engine error names; `calls`, `phases`, `logs` and `workflow_calls` are all empty. Bad shapes:
- the value: `undefined`, `null`, `[]`, `'x'`, `1`, `true`; `{}`; `{handoff_path: 'docs/specs/widget-handoff.json'}` (no tier);
- tier `'a'`, `'D'`, `''`, `['A']`, `' A'`, `'AB'`;
- handoff_path `''`, `'  '`, `'/abs.json'`, `'docs/../x.json'`, `'..'`, `'a\nb.json'`, `'a\rb.json'`, `5`;
- config_path `''`, `'  '`, `'/x.toml'`, `'..'`, `'ci/../x.toml'`, `'../x.toml'`, `'a\nb.toml'`, `'a\rb.toml'`, `5`, `null`, `undefined`;
- code_paths `[]`, `'src'`, `''`, `null`, `undefined`, and an array with one bad entry: `''` (first or last), `'  '`, `5`, `'../src'`, `'src/../x'`, `'/src'`, `'a\nb'`, `'a\rb'`;
- build_branch `''`, `'  '`, `'a\nb'`, `'a\rb'`, `'/x'`, `'a/../b'`, `'..'`, `7`, `null`, `undefined`;
- an extra key `owner`, `slug`, `repo`, `infra`, `dashboard`, `truth`, `spec` or `design`;
- with infra `{tier: 'A'}`: codebase tier `'B'` (names `tier`) and codebase config_path `ci/other.toml` (names `config_path`); with infra `{tier: 'B'}`: codebase tier `'C'`; with infra config_path `ci/p.toml`: no codebase config_path (the default `.truth/pipeline.toml` differs); with infra config_path `ci/pipeline.toml`: codebase `other/pipeline.toml` (same file name, other folder); with infra config_path `ci/Pipeline.toml`: codebase `ci/pipeline.toml` (case differs);
- a bad tier laid on `dashboard: false`, and on `truth` present;
- a good codebase beside a bad infra `{tier: 'D'}`: the throw carries `pipeline: infra: ` and names `tier` (the agreement check never reads an infra that failed C-INFRA-13).

Controls, each with no throw and `Spec` in `phases`: `{handoff_path: 'docs/specs/widget-handoff.json', tier: 'A'}`; the same with every optional key good (`config_path: 'ci/p.toml'`, `code_paths: ['src']`, `build_branch: 'build/widget'`); handoff_path `docs/a..b.json`; config_path `ci/a..b.toml`; code_paths `['src', 'lib']` and `['src/a..b']`; infra `{tier: 'A'}` with codebase config_path `./.truth/pipeline.toml`; infra config_path `.truth//pipeline.toml` with codebase config_path absent.

**B_f.** `C-CODE-09.workflow.json`; mutants: the agreement check dropped; `code_paths: []` accepted; the check moved after `phase('Spec')`; `tier: 'a'` accepted; config paths compared as raw strings (the `./` control throws).

**B_o.** A W-stub run with `codebase: {handoff_path: 'docs/../x.json', tier: 'A'}` on a live scenario: a throw naming `handoff_path`, zero calls.

**Tautology notes.** The zero-call count reads the stub's call log, never the thrown text. Each bad shape gets its own case, so one shared refusal cannot pass them all by accident, and the controls (the `a..b` names and the `./` and `//` same-file pairs included) prove the checks refuse no good arg. Mutant sweep (R18): each check planted missing, loosened or moved turns the lane red. Four plants stay labeled: a `..` inside a `build_branch` name (only the segment rule is pinned); the order of the `infra` and `codebase` checks; the type of the thrown value (a plain string reads as deliberate under the shared doctrine); and the array test on `code_paths`, which red-lines through an engine `TypeError` only (an engine error never counts as a deliberate kill).

**Today.** Red: PW ignores `args.codebase` (no throw).

#### C-CODE-10 · The optional build branch: one fast-forward adopt between the probe and the drive

**Covers.** E-CODE-05, E-CODE-08; design default 2; open question 2.

**Predicate.** Let BB = `codebase.build_branch` when present.
- When BB is present and the probe answer is not void (C-CODE-11) and exits 0 (a hit or a miss), PW makes exactly one call between the probe and the drive: label `codebase:adopt`; options phase `Codebase`, model `sonnet`, effort `low`, schema = the C-CODE-11 schema; prompt `${RELAY}${WHOLE}` + two newlines + the command.
- Command: `python3 -I ${S}/truth_gate.py adopt --root ${SH(A.repo)} --branch ${SH(BB)}`, then ` --scripts-dir ${SH(T.scripts_dir)}` only when `truth` is present, then ` --scripts-dir ${SH(S)}`, then ` --protect ${SH(d)}` for each d of [A.spec, ...A.design], in that order. Never `--allow-missing`, `--facts` or `--facts-sha`.
- No adopt call without BB, after a void probe, or after a probe exit 2.
- The adopt answer reads void when it is not an object, its `phase` !== `'adopt'`, it has no `exit` key, `exit` !== `process_exit`, or `exit` is 0 and `adopted` !== true: entry error `no_driver_answer`. A non-void answer with exit ≠ 0: entry error `adopt_failed: ${TOK(error)}` (`unknown` when `error` is not a string). Either way the `codebase` entry = `{phase: 'codebase', row_id: null, status: null, skipped: false, error}`, the run returns done(`'codebase'`), and no drive call follows.
- An adopt with exit 0 and adopted true leads to the drive (C-CODE-11), after a probe hit too: the hit was read before HEAD moved.

**Formal.** adopt_called ⇔ BB present ∧ ¬void(probe) ∧ probe.exit = 0; drive_called after an adopt ⇔ ¬void(adopt) ∧ adopt.exit = 0 ∧ adopt.adopted = true.

**Scope.** PW's codebase phase with `build_branch` present.

**Min class.** E3 (the W-stub run) + E1; E4 (git refs and the jsonl read back) for the live case.

**Violation.** An adopt without BB, after a probe stop, or with a flag outside the list; a drive after an adopt failure or a void adopt; no adopt after a probe hit while BB is present.

**Check.** W-stub scenarios, each asserting the label list, the adopt command, the entry and stopped_at:
- BB with a probe miss: labels probe, adopt, drive in that order; BB with a probe hit: probe, adopt, drive; BB with `infra` present: the two infra-proof calls, then probe, adopt, drive; no BB with a hit: probe only; BB with a probe exit 2: probe only; BB with a void probe (an exit 2 answer whose stage reads `spec`; an answer whose `process_exit` differs from `exit`): probe only, one void entry;
- BB `feat/a b`: the command holds `--branch 'feat/a b'`; a repo, a scripts folder, a truth scripts folder, a spec and a design file that each hold a non-ASCII letter: `--root`, both `--scripts-dir` values and each `--protect` come single-quoted; truth absent: one `--scripts-dir` (S); truth present: two, `T.scripts_dir` first; `design: ['docs/d1.md', 'docs/d2.md']`: three `--protect` (the spec, then d1, then d2); `code_paths` present: no `--protect` for them;
- an adopt answering `{phase: 'adopt', ok: false, exit: 2, process_exit: 2, error: 'not_fast_forward: build/widget'}`: entry error `adopt_failed: not_fast_forward`, no drive; error `5`: `adopt_failed: unknown`; exit 1 with `adopted: false` and exit 3 (each with `process_exit` equal): `adopt_failed`, never void; a token holding spaces, dots, capitals and underscores (kept; the first colon splits, the token is trimmed); an error with no colon (the whole text);
- void adopts, one each: phase `'drive'`; `exit` ≠ `process_exit`; no `exit` key; exit 0 without `adopted`; exit 0 with `adopted: false`; exit 0 with `adopted: 1`. Each gives `no_driver_answer` and no drive.

**B_f.** `C-CODE-10.workflow.json`; mutants: `--allow-missing` added; no adopt after a hit; the drive runs after an adopt failure; `adopted: false` read as adopted.

**B_o.** The live relay on REPO, tier C, codebase `{handoff_path: 'docs/specs/widget-handoff.json', tier: 'C', build_branch: 'build/widget'}`, where `build/widget` holds one commit on top of HEAD (an edit to `src/widget.py`): after the run, `git rev-parse HEAD` = that branch tip, and the `codebase` row's report `commit` = the tip. A second REPO whose `build/widget` forks from commit 1 with a commit of its own: entry error `adopt_failed: not_fast_forward`, HEAD unchanged, the ledger bytes equal the bytes before the run, and no `codebase:drive` call.

**Tautology notes.** TG's own refusals come from the live branch shapes in the B_o, never from a stub; the W-stub cases pin only what PW does with each answer. The flag list gets compared as a whole command string, so an added flag reads red. Mutant sweep (R18): each adopt flag, quote rule, void clause, token rule and entry key planted missing or changed turns the lane red; the probe and drive commands and the probe void rule belong to C-CODE-11, whose cases kill their plants.

**Today.** Red: PW never reads `args.codebase`.

#### C-CODE-11 · The codebase phase in PW: probe, drive, and the void rule

**Covers.** E-CODE-08 (the calls, the cross-check, the entry), E-CODE-01, E-CODE-05; open question 5.

**Predicate.**
- Shape: one `phase('Codebase')`; labels `codebase:probe`, `codebase:adopt` (C-CODE-10) and `codebase:drive`; options phase `Codebase`, model `sonnet`, effort `low`; prompt `${RELAY}${WHOLE}` + two newlines + the command. One new schema object serves the three labels: `type` object, `required` exactly [`process_exit`], properties = every RELAY_SCHEMA name plus `phase`, `adopted` (boolean) and the CG_EXTRA names, where `resume` admits object or null; `verdict_before`, `step`, `token`, `commit` and `tree` admit string or null; `proof_ok` and `commit_ok` admit boolean; `detail` admits array or null; every other RELAY_SCHEMA name keeps its RELAY_SCHEMA type. RELAY_SCHEMA and TRUTH_SCHEMA stay unchanged.
- Command: `python3 -I ${S}/codebase_gate.py drive`, then ` --resume-only` on the probe only, then ` --repo ${SH(A.repo)} --slug ${A.slug} --handoff ${SH(H)} --config ${SH(CFG)} --tier ${TIER}`, then ` --code-path ${SH(p)}` for each p of `code_paths` in array order, then ` --owned ${SH(o)}` for o = `docs/inspections/${A.slug}-spec-inspection.md`, then (only when `truth` is present) TP.facts, TP.handoff and TP.map, in that order. H = `codebase.handoff_path`; CFG = `codebase.config_path`, else `.truth/pipeline.toml`; TIER = `codebase.tier`. No `--timeout`.
- Void rule: an answer r reads void when any of these holds:
  1. r is not an object, has no `exit` key, or r.exit !== r.process_exit;
  2. r.phase === `'drive'` and r.exit !== 2;
  3. r.phase !== `'drive'` and (r.slug !== A.slug, or r.stage !== `'codebase'`, or r.mode !== the call's mode: `'resume-only'` for the probe, `'checker'` for the drive);
  4. a probe exit outside {0, 2}, or a drive exit outside {0, 1, 2};
  5. a probe exit 0 that is neither GPhit nor GPmiss, where GPhit = (skipped === true ∧ ok === true ∧ resume is an object with skip === true) and GPmiss = (skipped === false ∧ ok === false ∧ resume is an object with skip === false).
- hit = GPhit ∧ r.proof_ok === true ∧ r.commit_ok === true.
- Flow:
  - a void probe, drive or adopt: the entry `{phase: 'codebase', row_id: null, status: null, skipped: false, error: 'no_driver_answer'}`, then done(`'codebase'`);
  - probe exit 2: the entry from the probe, then done(`'codebase'`);
  - BB present: the adopt of C-CODE-10, then (on its success) the drive;
  - BB absent and a hit: the entry from the probe, then done(null), with no drive call;
  - else the drive: the entry from the drive; a drive exit other than 0 gives done(`'codebase'`), else done(null).
- The entry from an answer r: `{phase: 'codebase', row_id, status, skipped, error}`, with row_id and status as r gives them (undefined reads null), skipped = (r.skipped === true), error = r.error when it is a string, else null. Only when row_id is a number does the entry also hold `commit` and `tree` (each r's value when a string, else null). `phases` holds at most one `codebase` entry, the last one written. The returned value gains no new top-level key, and `models` keeps exactly its two keys (`inspector`, `author`).

**Formal.** labels(Codebase) = [probe] ++ (BB ∧ P ? [adopt] : []) ++ (D ? [drive] : []), where P = ¬void(probe) ∧ probe.exit = 0, and D = P ∧ (BB ? adopt succeeded : ¬hit).

**Scope.** PW with `codebase` present, from `phase('Codebase')` to the return.

**Min class.** E3 (the W-stub run) + E1; E4 (the jsonl) for the live relay case.

**Violation.** A drive after a probe stop, or after a hit with no BB; a void answer read as a pass or as a row; a second `codebase` entry; `commit` or `tree` on an entry with no numeric row_id; a command with another flag or order; a new top-level key.

**Check.** W-stub scenarios, each asserting the labels, the commands, the entry and stopped_at:
- flow: probe miss, drive pass (row_id 7): stopped_at null; the entry holds commit and tree; probe miss, drive fail (exit 1, status fail): stopped_at `codebase`; drive exit 2 (a GP refusal through CG, mode `checker`): stopped_at `codebase`, entry error = the answer's error; the exit decides, never the status (a drive exit 0 with status fail goes on; a drive exit 1 with status pass stops);
- the hit: a probe hit with no BB: no drive call; the entry reads skipped true and holds no `commit` or `tree` key; stopped_at null; a GPhit whose `proof_ok` or `commit_ok` reads false, `1` or absent: the drive runs;
- probe exit 2 (a CG refusal `{ok: false, exit: 2, process_exit: 2, phase: 'drive', error: 'no_handoff: docs/specs/widget-handoff.json'}`): entry error = that error, stopped_at `codebase`, no drive; the same exit 2 on an answer that carries every hit flag (`skipped`, `ok`, `resume.skip`, `proof_ok`, `commit_ok` all true): the exit decides, so no hit, stopped_at `codebase`;
- each void clause broken once, on the probe and (where it applies) on the drive: `exit` ≠ `process_exit` (also on a probe answering exit 2); stage `'spec'` (also on a probe answering exit 2) and, on the probe, `'codebase-x'`; mode `'checker'` on the probe, `'resume-only'` on the drive, null on each; slug `'other'`; phase `'drive'` with exit 0 (probe and drive) and with exit 1 (drive); a probe exit 1 and exit 3; a drive exit 3; a probe exit 0 that reads neither GPhit nor GPmiss: each of the three tests of each shape broken once (`skipped`, `ok` and `resume.skip` flipped; `1` for `true` and `0` for `false`; `resume` null; `resume` with no `skip` key);
- the entry readings: `skipped: 1` reads false; `error: 5` reads null; `error: ''` stays; `row_id: 0` keeps 0 and holds commit and tree; row_id `'7'` holds no commit or tree key; `status: ''` stays; commit `5` and tree `false` read null; a numeric row_id with no commit or tree key holds both as null; a probe hit with a numeric row_id holds them too (the rule reads row_id, never the call);
- the command: `code_paths: ['src', 'lib x']`: two `--code-path`, the second quoted `'lib x'`; one code path per shell-special or non-ASCII character, each single-quoted; paths of letters, digits and `_ @ % + = : , . / -` only, left bare; a repo with an accented letter and a handoff, config and code path with a space, single-quoted in both calls; truth present: four `--owned`, in order, quoted; `config_path: 'ci/p.toml'`: `--config ci/p.toml`; infra naming `./.truth/pipeline.toml` with no codebase config_path: `--config .truth/pipeline.toml`;
- the schema validates every live answer shape (a drive pass, a drive fail, a probe hit, a CG refusal, a GP refusal through CG, an adopt answer) under the test's minimal validator; two planted schema edits (`resume` no longer admits null; `detail` no longer admits null) turn it red.

**B_f.** `C-CODE-11.workflow.json`; mutants: the hit ignores proof_ok; `--timeout` added to the command; the owned list drops the inspection report (the B_o reads `tree_dirty`); the void rule skips the mode check; commit and tree added on a skip.

**B_o.** The live relay on REPO, tier A, run mode all-pass, infra `{tier: 'A'}` and codebase `{handoff_path: 'docs/specs/widget-handoff.json', tier: 'A'}`, with an untracked `docs/inspections/widget-spec-inspection.md` present: each recorded codebase answer validates against the schema; the `codebase` entry reads status pass; its row_id names the jsonl's last row (stage `codebase`, slug `widget`); its commit and tree equal `git rev-parse HEAD` and `git rev-parse HEAD^{tree}` read by the test.

**Tautology notes.** The stub answers come from the scenario table, never from PW's text; each void clause gets its own case; the B_o reads git and the jsonl itself, never through PW's entry. Mutant sweep (R18): each clause, flag, quote rule, hit conjunct, call option and entry key planted missing or changed turns the lane red, bar three equivalent plants: the `has no exit key` half of void clause 1 (an answer with no `exit` key reads void by clause 4 as well); the identity of the schema object (the stub records each call's schema by value, so one object and three copies read the same); and a hit read from `skipped === true` alone, placed after the exit 2 return (once the void rule has run, an exit 0 probe reads GPhit or GPmiss, and `skipped` tells the two apart). A hit test placed ahead of the exit 2 return is no equal plant: a refusal that carries the hit flags reads as a hit and ends the run green, so the exit 2 case with the hit flags turns it red.

**Today.** Red: PW never reads `args.codebase`.

#### C-CODE-12 · The order spec → truth → infra-proof → codebase, and the stop rule

**Covers.** E-CODE-08 (the order, the stop rule, its pass/fail case), E-INFRA-06.

**Predicate.**
- The `phase()` titles of a run appear in this relative order: `Spec`, `Spec inspection`, `Dashboard match`, `Truth`, `Infra proof`, `Codebase`. Agent labels: the existing ones, then `infra-proof:probe`, `infra-proof:drive`, `codebase:probe`, `codebase:adopt`, `codebase:drive`, each only when its rule calls it.
- A new phase starts only while stopped_at is null. A stop in any earlier phase (spec, spec-inspection, dashboard-match, a truth phase, infra-proof) means no `phase()` call and no agent call of any later new phase, and the returned stopped_at names that earlier phase.
- With `infra` or `codebase` present, four truth hits go on to the new phases instead of returning done(null), and so does a clean truth run (no throw, four checker exits 0). A thrown child still returns done(`'handoff'`), and no new phase runs.
- `codebase` without `infra`: no `Infra proof` phase and no `infra-proof:*` call, while the codebase phase runs (CG still reads the proof, C-CODE-03). `infra` without `codebase`: no `Codebase` phase and no `codebase:*` call.
- On the dashboard-false path, the new phases follow the `not_run` entry (and the truth phases, when present).
- In the returned `phases`, the `infra-proof` entry comes before the `codebase` entry. With neither new arg, C-INFRA-15 governs.

**Formal.** run = Spec · Insp · Dash · [Truth] · [Infra] · [Code], where each bracketed part runs iff its arg is present (`truth`, `infra`, `codebase`) and stopped_at = null after the part before it.

**Scope.** PW's top-level flow with `infra` or `codebase` present.

**Min class.** E3 (the W-stub run) + E1; E4 (the jsonl) for the live relay case.

**Violation.** A new phase before the truth phases or before dashboard-match; a new phase after a stop; four truth hits that end the run while a new arg is present; an `Infra proof` phase without `infra`; a codebase phase skipped because `infra` is absent.

**Check.** W-stub scenarios:
- each of the 8 combinations of `truth`, `infra` and `codebase` present, with all-pass answers: the phase and label order above (the two with neither new arg read as today);
- with both new args present, one stop planted per case (spec, inspection, dashboard-match, a truth checker drive, a truth throw, an infra-proof probe exit 1, an infra-proof drive exit 1): no later new-phase call, and stopped_at names the planted stop;
- four truth hits with `codebase` present: the codebase phase runs;
- dashboard false with both new args, without and with `truth`: the `not_run` entry, then `infra-proof`, then `codebase`;
- `codebase` alone with a failing drive: stopped_at `codebase`; infra passing, then the codebase drive failing: stopped_at `codebase`, the entries in the order infra-proof, codebase.

**B_f.** `C-CODE-12.workflow.json`; mutants: infra-proof placed before truth; four truth hits end the run while `codebase` is present; codebase runs after an infra-proof stop; codebase skipped when `infra` is absent.

**B_o.** T10 through the live relay on REPO (tier A, canary yes, run mode one-fail, infra `{tier: 'A'}`, codebase `{handoff_path: 'docs/specs/widget-handoff.json', tier: 'A'}`): stopped_at `codebase`; the jsonl holds the two `infra:runner-a` rows, then exactly one `codebase` row, which is its last row; that row reads status fail, with token `ID_NOT_GREEN` and the second handoff id in its report's detail; its id equals the `codebase` entry's row_id; no agent call follows `codebase:drive`.

**Tautology notes.** The order reads the stub's phase and call logs. Each stop case plants one stop, so a run that never reaches the new phases cannot pass the all-pass cases. The B_o reads the jsonl rows, never PW's entries. Mutant sweep (R18): each placement, stop rule, order, phase title and result-handling plant turns the lane red; the plants that run the infra-proof phase without `infra`, or the codebase phase without `codebase`, end in an engine `TypeError` (never a deliberate kill), and the fixture's plant `an infra-proof phase call with neither arg` covers the same rule.

**Today.** Red: PW runs no infra-proof or codebase phase.

---

## 2 · Loophole register

Each row names a way a run could read green while reality is bad, and what stops it. "Labeled" means the doc names the limit and a report, log line or this section shows it; no claim closes it.

### 2.1 Stopped or labeled

| Loophole | Stopped by | How |
|---|---|---|
| A canary that always exits 0 | labeled: E-INFRA-07, design default 4 | The phase passes it; the doc says so and no test claims otherwise. Canaries run against the stub only (C-INFRA-10). |
| A stage-wide resume hiding a proof that never ran | C-INFRA-08 | Resume reads one verdict per proof, in config order. |
| Proof rows under the wrong slug | C-INFRA-06, C-INFRA-09; open question 1 | The slug comes from the config bytes; each row gets read back by `row_id` with slug, stage, checker and status matched. |
| A proof row written on other bytes | C-INFRA-09 | `HASH_MISMATCH`, exit 1, and the run stops. |
| An old codebase pass after a proof turns red | C-CODE-03 | The proof read comes before resume; a stale proof forces a run, and the run fails. |
| A file left untracked or edited after a pass | C-CODE-05 | The commit pre-read forces a fresh run, and `tree_dirty` fails it. |
| An adapter edited after its proof passed | C-INFRA-04, C-CODE-03 | The adapter joins the runner's hashed files, so the hash moves, the proof reads stale, and CG fails with `PROOF_STALE` before any test runs. |
| A skip read as green; a result for another commit; an env error; an empty result; an unmerged shard result | C-CODE-06 | `ID_NOT_GREEN`, `RUN_OF_OTHER_COMMIT`, `ENV_ERROR`, `EMPTY_RESULT`, `UNMERGED_SHARD_RESULT`. |
| The config's `[tests].command` run in place of the handoff's | C-CODE-06 | Only the handoff's command runs; a run of the other writes no result file and reads red. |
| A phase with no proofs read as proven; skipped true on an empty proof list | C-INFRA-07, C-INFRA-12 | `proof = []` reads `PROOF_VACUOUS`, exit 1; an empty list never reads skipped true; a local runner writes no row and says so in a log line (C-INFRA-14). |
| An agent answer that does not match its call | C-INFRA-14, C-CODE-10, C-CODE-11 | The void rule stops the run with `no_driver_answer`. |
| An agent's own report of a pass | the cross-check, plus the live relay (§0.4) | Every row claim's live case reads the rows back from the jsonl and git, never from an answer. |
| A W-stub test that never sees a real row | the live relay (§0.4) | The B_o of C-CODE-10, C-CODE-11 and C-CODE-12 runs the recorded commands on REPO. |
| A hand-written `ship` row turning the pill | C-CODE-08 | The pill reads stage `codebase` only. |
| `--checker-name` forging a row at another stage | C-INFRA-03 | Outside `infra:` stages the flag refuses and writes nothing. |
| A probe hit read before the build branch moves HEAD | C-CODE-10 | With `build_branch`, the adopt and the drive run after a hit too. |
| A ci-hosted result made by a local command | labeled | `UNMERGED_SHARD_RESULT` trusts the adapter's JSON; the sharded merge check stays out (§3). |

### 2.2 Residuals (labeled, not closed)

- A handoff rewritten by hand with new hashes: CG re-hashes the bytes against whatever the handoff says (C-CODE-04), so the rewrite passes.
- Tier C advisory greens: a tier C `local` run writes a `pass` row that turns verified true, with `advisory` in the report (design default 6).
- Config findings on runners the codebase gate does not use leave its row green (design default 8); `pipeline_config.py` run alone stays the whole-config check.
- An open item on an older proof row: the latest row per proof decides (PC's read), so a later pass leaves the old item open without blocking.
- Proof rows written by a hand-run GP: a person who runs `gate_phase.py` at stage `infra:<r>` writes a row IG and CG then read as proof; the ledger names no author.
- An adapter that edits its own files during a canary: GP writes the row on the new bytes, so IG fails that run with `HASH_MISMATCH`, but the next run reads the row as proven and skips that proof.
- A test command that edits its own inputs: the row's inputs hold the bytes after the run; the next pre-read sees the dirty tree and forces a run.
- HEAD moved with the tracked bytes unchanged: whole-tree hashing (design default 7) gives a resume hit, so the old row stands and names the older commit.
- `codebase.handoff_path` unlike the truth phase's handoff: no claim asks them to match; CG re-hashes whatever handoff it gets.
- A non-local runner with no adapter: no row and a fail (open question 3), never a pass.
- The pill keeps LG₀'s boolean shape: with no `codebase` row, verified reads false, never true. It cannot say UNKNOWN, so false means "not proven", never "proven wrong".

### 2.3 Isolation

- Proof rows live under the project slug, codebase rows under the feature slug; the pill reads only the element's own slug (C-CODE-08).
- One runner never reads another's rows: each proof row sits at stage `infra:<r>` for its own runner (C-INFRA-09).
- The owned paths (O) stay out of the codebase hash, so earlier phases' files never move it (C-CODE-07).
- Every child process runs with each `GIT_*` env var removed (C-INFRA-10, C-CODE-06).
- IG and CG find their helpers by their own file location, never by PATH, the cwd or env (§0.4, C-INFRA-06, C-CODE-04).

---

## 3 · Out of scope

- The design's non-goals: staging, the owner-test stage, demo, trail, design-signoff, a build phase, real runner bring-up, the sharded merge check (merging shard results into one; `shards` stays unchecked), merge or push to trunk, approvals rows and the admin read-back.
- Any change to CH, WH, CC or TG output: CG and the codebase adopt call them as they stand.
- Pill freshness against the bytes on disk (BOX-12): the pill reads the latest row only.
- Canaries with teeth (design default 4): no run breaks the runner on purpose to prove a canary can say no.
- A reference adapter for any runner (design default 3).
- Real-data runners, and any runner beyond the stub in a canary test.

---

## 4 · Open questions

Only where the signed design leaves a real gap. Each default holds in the claims above until the owner picks otherwise; another pick changes the named claims and their fixtures.

1. **The proof rows' slug (E-INFRA-03; C-INFRA-06, C-INFRA-09).** The design says to take the slug from the config report, but PC's report holds no slug (its keys: ok, exit, schema, repo, config, ledger, runners, gates, tier_moves, counts, findings, reason). Default: IG reads `project.slug` with `tomllib` from the same config bytes PC read, never from an arg; a missing or bad slug refuses `bad_slug`; bytes that change across the PC call refuse `config_check_failed` (detail `config changed during the read`). Alternative: PC adds `slug` to its report, which changes PC's output.
2. **A probe hit with a build branch (E-CODE-05, E-CODE-08; C-CODE-10).** The design adopts the branch before the codebase step but says nothing of a hit read before HEAD moves. Default: probe, then always adopt, then always the drive. Alternative: a hit skips the adopt and the drive.
3. **A non-local runner with no adapter, at the infra phase (E-INFRA-02, E-INFRA-05; C-INFRA-07).** Design default 3 covers a `local` runner with no adapter only. Default: `ADAPTER_MISSING: <runner>`, exit 1, no row, and no later phase runs. Alternative: a refusal, exit 2.
4. **No ledger at the codebase phase (E-CODE-01, E-CODE-02; C-CODE-03).** PC exits 2 with a reason starting `no ledger: ` when `.truth/ledger.jsonl` does not exist; the E-CODE-02 table reads that as unread, while E-CODE-01 calls a config-checker exit 2 a refusal. Default: the table governs `no ledger: ` only, giving a `PROOF_UNREAD` fail row (exit 1) on tier A and B, while tier C goes on as advisory; every other PC exit 2 refuses (`config_check_failed`, or `no_gate_mapping` for a reason starting `zero gates: `). Alternative: every PC exit 2 refuses.
5. **A dirty tree and resume (E-CODE-05, E-CODE-06; C-CODE-05, C-CODE-11).** The design checks the commit inside the steps, while resume runs first in every phase. Default: the commit pre-read runs before resume and forces a run when it fails, and a hit needs `commit_ok`. Alternative: resume first, so a hit on a dirty tree stands.
6. **Owner's pick, 2026-11-21: a refusal at the infra drive (strict reading, option A).** A drive answer of exit 2 must still match the probe's slug and stage; a refusal raised before the slug is read reads void as `no_driver_answer`. The claim already says this; no test or fixture changes.

**Choices that stand as defaults (listed, not asked).** Each sits in the claim named; the design leaves it open, and a test pins it.
- An `adapter` key on a `local` runner: listed in the runner's `files`, current_hash none, advisory on tiers B and C (C-INFRA-04).
- GP's USAGE and help text stay unchanged (C-INFRA-01); `--gate` defaults to `codebase` (C-INFRA-06); the detail list caps at 100 (C-CODE-02).
- The owned set O; the token orders; `ok` equals (exit = 0) (C-CODE-01, C-CODE-02, C-CODE-07).
- A `local` infra runner: exit 0, no row, skipped false, plus one log line (C-INFRA-07, C-INFRA-14).
- Missing inputs dropped, symlinks left out of the hash, the workflow `meta` unpinned (C-CODE-07, C-INFRA-15).
- Unknown arg keys throw; presence tested with `in`; throw wording free beyond the prefix and the key (C-INFRA-13, C-CODE-09).
- The refusal key sets and the ids file format (C-INFRA-06, C-CODE-01, C-CODE-06).
- `PROOF_FAILED`, `HASH_MISMATCH`, `driver_refused` and `driver_void` (C-INFRA-08, C-INFRA-09, C-INFRA-10).
- `RESULT_UNREADABLE` on a nonzero exit or a timeout; the adapter gets N seconds and GP N + 60 (C-CODE-06).
- The env names `TRUTH_RUN_RESULT`, `TRUTH_RUN_IDS` and `TRUTH_RUN_COMMIT` (C-CODE-06).
- step and token come from the row's report; a report that does not parse reads `CHECK_UNREADABLE` (C-CODE-01).
- `proofs` in the infra entry; an infra probe hit skips the drive (C-INFRA-14).
- `not_descended` checked after `tree_dirty`; `PROOF_UNREAD` inside the check step (C-CODE-03, C-CODE-05).
- A failing `git status` fails the commit step `tree_dirty` with one message and reads `commit_ok` false, never clean; each path of a rename is judged alone against the code paths and O; the counted paths sort; a head equal to HEAD descends (C-CODE-05).
- The handoff's test command, never the config's (C-CODE-06).
- The no-current-hash guard and `bad_runner_name` on the mapped runner (C-INFRA-06, C-INFRA-07).
- IG goes on past a PC exit 2 only for `no ledger: ` (C-INFRA-06).
- The mode-null rule for refusals (C-INFRA-06, C-INFRA-14).
- Each phase passes its own `config_path`, compared after collapse (C-CODE-09, C-CODE-11, C-INFRA-14).
- The proof list in config order; F′ from the gate's own findings (C-INFRA-07, C-INFRA-08).
- Labels `infra-proof:probe`, `infra-proof:drive`, `codebase:probe`, `codebase:adopt`, `codebase:drive`, the phase titles `Infra proof` and `Codebase`, and one new schema object per phase (the codebase one holds `adopted`) (C-INFRA-14, C-CODE-11).
- `code_paths: []` throws (C-CODE-09).
- The codebase adopt passes `--scripts-dir`, so a build that changes a protected scripts file other than a `test_*.py` refuses `scripts_changed`, and the caller merges it first (C-CODE-10).
- The codebase adopt reads void on exit 0 unless `adopted` is true, a stricter rule than the truth phase's (C-CODE-10).
- An entry's `error` = the answer's `error` when a string, else null; the fail token lives in the row's report (C-INFRA-14, C-CODE-11).
- `commit` and `tree` in the codebase entry only with a numeric `row_id`; PW's `--owned` list in a fixed order (C-CODE-11).

---

## 5 · Tests, fixtures and the claims map

- Tests: the six files the header's claims map command lists, all in `skills/pipeline/scripts`; each test names the id it proves in an `@claim` tag (two tags when it proves two claims).
- Known-bad fixtures: one file per claim, `fixtures/known-bad/<id>.<lane>.json`: one JSON object holding at least `claim` (the id), `lane`, `doc` (this doc's path from the plugin root), `why`, `cases` (keyed by the row ids the claim names, such as 08a to 08j, each with its setup, the expected answer and the answers that must read red) and `mutants` (the names the claim's B_f lists). Invented names only (acme, widget).
- The claims map comes from CC with the header's command and `--id-pattern 'C-(?:INFRA|CODE)-[0-9]+'`; nobody edits it by hand. Before the tests land it reads 27 claims, 27 orphan claims and 27 missing known-bad files.
- Mutation sweep per lane (§0.5): the SAMPLE_PATCHES cover every mutant a B_f names, plus test-only samples, a null-target run and a null-oracle run.
- Every claim marked red reads red at base a142b02 on at least one row; the claims that already hold carry their red-today pairs (§0.5).
- Canary tests use the stub runner only; a test that brings up a real runner falls out of scope.
- The tripwires of §0.7 stay green, except the one superseded id.

---

## 6 · Lanes

| Lane | Claims | Test file |
|---|---|---|
| gate-flag | INFRA 01 to 03 | `test_gate_phase_checker_name.py` |
| config-adapter | INFRA 04 to 05 | `test_pipeline_config_adapter.py` |
| infra-script | INFRA 06 to 12 | `test_infra_gate.py` |
| codebase-script | CODE 01 to 07 | `test_codebase_gate.py` |
| ledger-pill | CODE 08 | `test_ledger_pill_codebase.py` |
| workflow | INFRA 13 to 15, CODE 09 to 12 | `test_infra_codebase_workflow.py` |
