**Verdict: fail.** Checklist items 2 (precise predicates), 4 (no implementation restated) and 5 (testable, no contradictions) fail. Item 1 holds by id, but one E-GATE-04 clause reaches no requirement. Items 3 and 6 hold. Ranked most severe first. "Proven" = a scratch-fixture run of the built driver showed it.

- **1. R-GATE-02 x R-GATE-07 x R-GATE-09: a fail verdict can vanish.**
  - Fails: the spec never says whether resume runs in inspection mode, or where it sits against `same_model`. With resume first (as built), an older pass on the same bytes turns a fresh `fail` verdict into `ok: true, skipped: true`, no row (proven). The workflow pays for a max-effort inspector, then drops its answer. Open question 1 ("re-asking the model") cannot happen inside the driver: the workflow asks the model before the driver runs.
  - Fix: inspection mode records every verdict it receives. The workflow asks resume first (`ledger.py resume`, or a resume-only driver flag) and spawns the inspector only on `skip: false` or `--force`. State the check order (usage, `same_model`, input and ledger errors, resume). Pass/fail: record `pass`, then send `fail` on the same bytes; a new `fail` row appears, exit 1.

- **2. R-GATE-09 x R-GATE-02: resume ignores the clock and the checker.**
  - Fails: resume compares input bytes only. `dashboard_match.py` fails a pull older than `--max-age` (PULL_STALE), so a pass recorded today still skips next week on a stale record: a false green. A changed `--max-age`, checker argv or checker file never re-runs either, and a checker file outside `--repo` cannot join the input set (R-GATE-01 refuses it).
  - Fix: run dashboard-match with `--force` every time (or mark clock-bound stages "never resume"). Add an open question or non-goal on putting the checker argv and the checker file's sha256 into the resume identity (PIPELINE.md standards gap 2 already pins proofs to the checker's hash).

- **3. R-GATE-09: a spec with no `Formula:` line can never pass.**
  - Fails: `dashboard_match.py` exits 2 with `no_formulas` before any pin check (proven). This spec holds no formula, so its own workflow run stops at dashboard-match every time.
  - Fix: add a rule, or an open question with a default: e.g. arg `dashboard: false` writes no row and the result shows `not run`, never `pass`.

- **4. R-GATE-09: the pinned pull record has no source.**
  - Fails: the spec never says how the workflow finds `<pinned pull record>`, or what to pass with no pin (the Pass/fail's own case), a malformed or doubled pin, or a pin that names a missing file. A missing file makes `ledger.py` raise, so no row lands and PULL_MISSING never reaches the ledger. The build added a fourth agent call to read the pin, against "each one agent call" and E-GATE-01 (no gate logic in the workflow).
  - Fix: state the rule: inputs = the spec, plus the pinned file only when exactly one well-formed pin names a file that exists. Name who reads the pin (the driver, a checker flag, or a mechanical agent).

- **5. R-GATE-07 / R-GATE-09: I2 rests on an assumed author.**
  - Fails: `author_model`, `inspector_model`, `scripts_dir` and `max_age_hours` carry no defaults. The build assumes author `fable`, so a row can claim an independence nobody checked. A plain string compare lets two names for one model through (`opus` vs its full model id).
  - Fix: require `author_model` (throw when absent) or derive it; state each default; compare canonical model ids, or add an open question on aliases.

- **6. R-GATE-03: every workflow row names its checker `python3`.**
  - Fails: "basename of argv[0]" gives `python3` for both R-GATE-09 checker phases (proven). Ledger rows 129-130 name the spec gate `spec_check.py`. `pipeline_config.py` finds proof rows by `checker`, so later reuse cannot match.
  - Fix: when argv[0] names a Python interpreter, use the first argument after its flags. Pass/fail: the workflow's spec row reads `checker: "spec_check.py"`. Add an open question on names for proof stages.

- **7. R-GATE-01: the stage pattern blocks the promised reuse.**
  - Fails: `^[a-z][a-z0-9-]*$` refuses `infra:<runner>` and `tool:<checker>` (proven), the stage names PIPELINE.md and `pipeline_config.py` use, while the non-goals say later phases reuse this driver.
  - Fix: widen to `^[a-z][a-z0-9-]*(:[a-z0-9][a-z0-9._-]*)?$`, or name the limit in the non-goals.

- **8. R-GATE-04, R-GATE-02, R-GATE-06: requirements restate the implementation (item 4).**
  - Fails: R-GATE-04 quotes a `subprocess.run(...)` call and Python exception names. That list misses other start failures (an exec-format error), and `checker.exit` after a timeout or start failure has no value. R-GATE-02 ("subprocess of `ledger.py` beside it, or its `Ledger` class") and R-GATE-06 ("writes through `ledger.py`'s own code") name mechanisms, not behavior.
  - Fix: state behavior: no shell, cwd = repo, a timeout; any start failure records `CANNOT START: <reason>`; `checker.exit` = null on a timeout or start failure. Test the ledger path by effect: after `ledger.py rebuild`, `ledger.py log` shows the same gate rows. Optional: say whether the timeout also stops the checker's child processes.

- **9. E-GATE-04: the "prints no stdout" clause reaches no requirement.**
  - Fails: E-GATE-04 says a checker that prints no stdout yields a `fail` row; R-GATE-03 records `pass` for exit 0 with empty stdout (proven). E-GATE-02 (exit code only) and E-GATE-04 clash, and the spec picks a side in silence.
  - Fix: either zero stdout bytes give `fail`, a report starting `NO STDOUT`, exit 1 (R-GATE-03 names the exception; Pass/fail: checker `python3 -c "pass"` gives `fail`), or amend E-GATE-04 and log the choice.

- **10. R-GATE-08: the predicate fails against `ledger.py`, and its test cannot see it.**
  - Fails: `ledger.py` also creates `.truth/` and `.truth/.gitignore` (proven); SQLite can add `ledger.db-journal`; importing `ledger.py` writes `__pycache__` unless bytecode stays off. The Pass/fail skips `.truth/` and everything outside the repo, never tests the second sentence (rows differ only in `id` and `at`), and names no checker.
  - Fix: "creates nothing outside `<repo>/.truth/`; inside it only the jsonl, the db (plus its journal) and `.gitignore`; writes no bytecode." Pass/fail: checker `python3 -c "print('{}')"`; hash the repo and the scripts folder; run twice with `--force`; listings match outside `.truth/`, and the two rows differ only in `id` and `at`.

- **11. R-GATE-05: the Pass/fail cannot fail; the exit list falls short.**
  - Fails: `open('/nonexistent/sentinel','w')` always raises (no such folder), so "the sentinel path does not appear" holds even when the checker ran (proven). The predicate never says the ledger check runs before the checker, never names `ledger_unwritable`, and leaves out exit 2 for `same_model` (R-GATE-07) and a missing input. `ledger.py` commits the db row before it appends the jsonl, so a failed append leaves a db row and "no row" turns false. `error` sits outside the listed key set, and "usage refusal (`error` ...)" reads against R-GATE-01's empty stdout. The Pass/fail never checks the key set.
  - Fix: write the sentinel into an existing temp folder and also assert `"checker": null`; require the ledger check before resume and the checker; list every error token (`ledger_unwritable`, `same_model`, `input_missing`, `report_unreadable`); add `error` (exit 2 only) to the key set; compare the key set in the Pass/fail.

- **12. R-GATE-02 vs R-GATE-05: two skip shapes.**
  - Fails: R-GATE-02 lists 6 keys for a skip; R-GATE-05 gives every answer 12. Neither says what `status`, `row_id` or `input_hash` hold on a skip, or what `report_bytes` counts.
  - Fix: a skip prints the full object: `status` null, `row_id` null, `input_hash` and `inputs` filled, `resume` = the answer. `report_bytes` = UTF-8 byte length of the stored report.

- **13. R-GATE-01: input rules leave cases open.**
  - Fails: "hashed exactly as `ledger.py gate --input` hashes it" keeps each path as typed. An absolute `--input` puts a home path into the committed jsonl and breaks resume after a clone; `./docs/x.md` and `docs/x.md` hash as two different inputs. `..` names, symlinks out of the repo, a missing input, `--repo` not a folder, a bad `--timeout`, `--timeout` with `--inspection`, and inspection-only flags on a checker run (`--status pass -- false`) carry no rule. The Pass/fail tests 1 of the 5 refusals listed.
  - Fix: store inputs as normalized repo-relative POSIX paths; refuse a name or symlink target outside the repo; a missing input gives exit 2 JSON `input_missing` before any checker; refuse flags that do not apply to the mode; add an outside-input case to the Pass/fail.

- **14. R-GATE-06: "byte-for-byte at the same moment" admits no test.**
  - Fails: two writes cannot share a moment or an id, and `--report <stdout>` differs from R-GATE-03's report (stderr tail, truncation note). The Pass/fail checks less than the predicate claims.
  - Fix: "equal in every key except `id` and `at`, with `--report` = the R-GATE-03 report text"; the Pass/fail compares every other key.

- **15. R-GATE-03: the Pass/fail misses the key clause; decoding has no rule.**
  - Fails: no case tests "no ... report field changes the status": the `{"ok": true}` case exits 0 and passes under either rule. Stdout bytes need a decode rule, and "64 KiB" needs a unit.
  - Fix: add a checker that prints `{"ok": true, "status": "pass"}` and exits 1; expect `fail`. State: UTF-8 with replacement; the cap counts bytes.

- **16. R-GATE-09: the Pass/fail cannot run as written.**
  - Fails: dashboard-match runs only after a model's verdict passes; the fixture needs a `Formula:` line, or the report shows `no_formulas`, not PULL_UNPINNED; "throws" leaves no workflow result to read; the spec-inspection stage name, input set and report path go unstated; spec-inspection takes two agent calls, not one. The workflow also trusts an agent's relayed `ok`, against E-GATE-04's "no agent-reported success".
  - Fix: a fixture spec that passes `spec_check.py`, holds one formula and no pin, plus a stubbed or pre-recorded inspection verdict; define the thrown error text; state `--stage spec-inspection --input <spec> --input <each design>` and a report path outside `.truth/`; add an open question on re-reading each `row_id` from the ledger before the next phase.

- **17. Preamble: "exit 0 / 1 / 2" vs pass-through.**
  - Fails: R-GATE-03 passes the checker's code through (3, 127 or 255 can appear), and a checker's 2 (row written) looks like a driver refusal's 2 (no row).
  - Fix: map pass/skip 0, fail 1, refusal 2, and keep the checker's code in `checker.exit`; or state the pass-through and tell callers to read `row_id` / `error`, not the code.

- **18. Non-goals: two gaps.**
  - Fails: nothing says whether the workflow honors the tier knob (PIPELINE.md: tier C skips the spec inspection), or whether inspection findings become ledger `item` rows (I2: "every finding closes").
  - Fix: add both, as non-goals or as open questions with defaults.

- **19. Nit, preamble line 9:** the examples `R-ACME-01` and `acme-spec.md` never appear below. Drop the line or use them.

- **Confirmed:**
  - Item 1 by id: E-GATE-01...06 each reach at least one requirement (`spec_check.py`: 6 defined, 6 cited, 0 findings).
  - Item 2, structure: 9 requirements, each with an id and exactly one Pass/fail line.
  - Item 3: 4 non-goals; 4 open questions, each with a Default.
  - Item 6: `agnostic_check.py` on a copy: 0 hits; example names invented; only the model names `opus` / `fable` appear.

- **Fix order:** 1-5 first (false greens, or a workflow that cannot finish), then 6, 7, 9, then the rest.
