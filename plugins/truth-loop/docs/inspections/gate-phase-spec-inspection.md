**Verdict: fail.** 2 blocking findings, 9 non-blocking. Paths start at the plugin root. I changed no file. Scratch runs used copies in the session scratchpad.

## Blocking

- **B-1 · R-GATE-09 phase 2, with R-GATE-05, R-GATE-06, R-GATE-07 and R-GATE-02; E-GATE-03. Fail-open: an inspection verdict lands on bytes no model read.**
  - Fails: the resume probe hashes the inputs. Then the inspector reads them, which takes minutes or hours. Then the row call hashes them again (R-GATE-05), and the row takes `ledger.py`'s own hash from disk at write time (R-GATE-06). No rule ties the row to the bytes the probe saw. So if someone edits the spec or a design doc while the inspector works (say an author starting the next revision), the new bytes get the old verdict. After a pass, the next run's probe answers `skipped: true` on bytes no inspector read, so I2 never runs on them. That goes against E-GATE-03 and D-PIPE-LEDGER: skip only on a gate that passed on those bytes.
  - Proof on scratch copies. The built driver is still at revision 2, but revision 5 keeps both modes working the same way here. The probe showed `input_hash` 9ad1…. I changed one line of `docs/s.md`. `--inspection --status pass` wrote row 1 with `input_hash` 435e…. The next probe answered `skipped: true` on 435e….
  - Same problem, smaller window: in checker mode the JSON's `input_hash` comes from before the checker runs (R-GATE-05), and the row's comes from `ledger.py` after it. An edit during the run ties the exit code to bytes the checker never saw. The window lasts under a second for `spec_check.py`, but minutes for the long checkers later phases bring (E-GATE-01).
  - Fix: inspection mode takes a required `--expect-input-hash <hex>`. R-GATE-09 passes the probe's `input_hash` to the row call. When the inputs now on disk hash to anything else, the driver refuses with a new probe token, `inputs_changed` (exit 2, no row), and the run ends at `spec-inspection` like any refusal. Amend E-GATE-03 to match.
    - Pass/fail: run the probe, change one byte of the spec, then run the row call with the probe's hash. Expect exit 2, an `error` that starts `inputs_changed`, no new line, and a next probe that still answers `skipped: false`.
    - Lighter fallback: the workflow runs the probe again just before the row call and ends the run when the two `input_hash` values differ. A few seconds of window remain.
    - Checker mode: hash the inputs again just before the append and refuse `inputs_changed` on a change. Or log an open question with the default "accepted in this slice: both checkers finish in under a second".

- **B-2 · R-GATE-12 (`outside` row) against R-DASH-09 and E-DASH-06. Contradiction.**
  - Fails: a pin whose record sits outside the repo reads `outside` and adds nothing to the inputs. The checker can still pass on that record, so the driver writes a `pass` row whose inputs hold the spec alone. R-DASH-09, which governs the step-7 phase, says a match enters the ledger "only through `… --input <spec> --input <record>`". E-DASH-06 says "inputs = the spec and the pull record". Both cannot hold. The spec's own open question names this clash (G-4) and accepts it. But under the I2 severity rule, an open question can settle only non-blocking findings.
  - Fix, text only, in the same commit (as revision 5 did for R-DASH-03):
    - R-DASH-09 reads "`--input <spec>`, plus `--input <record>` exactly when the driver adds it (R-GATE-12 `pin.added: true`)".
    - E-DASH-06 reads "inputs = the spec and, when it lies inside the repo, the pull record (the pin's sha256 in the spec fixes the record's bytes either way)".
    - Fail-closed choice instead: R-DASH-03 reports `PULL_OUTSIDE` for a record outside the checker's working folder (the driver runs it with cwd = repo), so no pass row ever lacks its record.

## Non-blocking

Each item ends with the default an open question should carry.

- **N-1 · R-GATE-09 stop rules.** The relay cross-check covers `exit` alone, yet the decision to go on reads `ok` (row calls) and `skipped` (probe). A relay that miscopies `ok`, or that runs another stage or mode, passes the void test and carries the run past a `fail` row. Default: "a row call goes on only when its `exit` reads 0 (the same fact as `ok: true` under R-GATE-05); a call counts as void when its `slug`, `stage` or `mode` differs from the command's, or when an inspection row's `status` differs from the verdict sent."
- **N-2 · R-GATE-07, R-GATE-09, open question "Model aliases".** That default relies on "the workflow passes both names in one spelling family", and no rule enforces it. A full model id as `author_model`, next to the default `inspector_model: opus`, passes both checks and records an inspection by the author's own model. Default: "the workflow throws when one trimmed, lower-cased name contains the other (`opus` inside `x-opus-1`); still no alias table."
- **N-3 · R-GATE-13 details.** The unreplayable list misses three record shapes that `ledger.py rebuild` fails on (checked on scratch copies):
  - a line with no `op` at all, since the list only names a wrong `op` (`KeyError`);
  - an `item_close` whose `closed_by` holds a list or object (`ProgrammingError`);
  - a record that does not decode as UTF-8 (`UnicodeDecodeError`).
  - The first two would get the `ledger.py rebuild` hint, which then fails.
  - Also, a missing record next to a full index gets the same hint, and `rebuild` then wipes the index's rows.
  - Default: "unreplayable also covers a line with no `op`, an `item_close` with a list or object value, bytes that do not decode as strict UTF-8, and a non-empty record whose last byte differs from `\n` (a write cut just before the newline leaves a valid last line, and the next append glues a second object onto it); a missing record next to a non-empty index names restoring `ledger.jsonl`, not `rebuild`."
- **N-4 · E-GATE-03 vs R-GATE-13.** The design says the driver "names the bad line". The duplicate-id detail `duplicate <kind> id <n>` names the id but no line. Default: "`duplicate <kind> id <n> at line <m>`."
- **N-5 · R-GATE-09 arg types.** No rule says what happens when `dashboard` or `force_inspection` comes as a non-boolean (`0`, `null`, `"false"`), or when `max_age_hours` comes as a non-number. The `not_run` branch and the probe trigger must use the same test, or a spec with a formula skips dashboard-match without a probe. Default: "a `dashboard` or `force_inspection` given as anything but a boolean, or a `max_age_hours` that fails the checker's own `--max-age` rule, throws before any agent runs."
- **N-6 · R-GATE-09 formula probe and phase timing.** The probe reads the spec once, before phase 1, and each phase hashes the inputs at its own moment. So one run can report the box done over bytes that differ by phase. For example, with `dashboard: false`, a `Formula:` line added mid-run leaves dashboard-match `not_run`. No row records a pass for those unseen bytes, and the next run's probe throws. Default: "accepted in this slice; the next run re-checks every phase whose bytes moved."
- **N-7 · R-GATE-01 (j) and R-GATE-07.** "Holds a line break" has two readings: check the raw name (`opus\n` refused), or check the trimmed one (`opus\n` stored as `opus`). Also, a U+2028 or U+0085 inside a name passes the `\n`/`\r` test, yet `str.splitlines()` splits the report's first line there. Default: "the test runs on the trimmed name, and a line break means any character `str.splitlines()` splits at."
- **N-8 · Concurrency (no rule, no non-goal).** Two driver runs on one repo can overlap. The in-step check happens before a checker that can run for minutes, and the append comes after. A concurrent append, or a `git checkout` of `ledger.jsonl` mid-run, can give the next append an id the new record already holds. Two runs on one slug also overwrite each other's `<slug>-spec-inspection.md` before the driver reads it. Default (a non-goal): "one driver run per repo at a time; a clash shows up as `ledger_stale` or `internal_error` on the next run."
- **N-9 · R-GATE-02 resume-only on an inspection stage.** Any `pass` row on stage `spec-inspection` makes the probe skip I2. That includes a checker-mode row (`--stage spec-inspection -- python3 -c pass`) or a `ledger.py gate` row with no model, even though E-GATE-05 requires inspection rows to name two models. The workflow never writes such rows (R-GATE-09), so only a stray caller can trigger this. Default: "checker mode refuses (usage refusal) a stage that ends in `-inspection`, so only inspection mode writes those rows."

## Confirmed

- Item 1: each of E-GATE-01…06 reaches a requirement whose `Elements:` line names it (01 → R-GATE-01/05/10/12; 02 → 03/05/06/11; 03 → 02/06/10/13; 04 → 04/08; 05 → 07; 06 → 09/12). `spec_check.py` on scratch copies: exit 0, 13 requirements, 6 elements defined and cited, 0 findings.
- Item 2: 13 ids, each with one `Pass/fail:` line. I traced every line by hand under the fresh-repo rule (H-5) and found no step where resume skips by mistake. R-GATE-03's numbers hold (196 633 bytes and 4 bytes, recomputed). `str.isspace()` and `str.strip()` agree on every code point. Two R-GATE-09 steps need a live inspector verdict.
- Item 3: 10 non-goals; 21 open questions, each with a default.
- Item 4: the rules state behavior. R-GATE-11, -12 and -13 spell out algorithms as checks a test can run, not as code.
- Item 5: every requirement has a way to test it; the only contradictions I found appear above.
- Item 6: `agnostic_check.py` on copies of the spec and the design: 0 hits on 26 entries. The only names in them: models (`opus`, `fable`) and files.
- Also: the pin line rule in R-GATE-12 and R-DASH-03 matches word for word (19 lines, diffed). The plugin's own ledger (165 gate rows) replays in step under R-GATE-13's rule, so the rule works on a real record. JS `trim()` vs Python `strip()` gaps (U+FEFF, U+001C) end in a throw or a driver refusal, as R-GATE-09 says.

## Next steps

| Step | Risk (U×I×D×T) | Who |
|---|---|---|
| Fix B-1 (the I2 bypass) in the spec and E-GATE-03 | 1 = U1 (reproduced on scratch copies) × I1 (text) × D1 (`spec_check.py` and the next inspection catch a slip) × T1 (git revert) | spec author |
| Fix B-2 (one clause each in R-DASH-09 and E-DASH-06) | 1 = U1 (quoted text) × I1 × D1 × T1 | spec author |
| Log N-1…N-9 with the defaults above, or fix them | 1 = U1 × I1 × D1 × T1 | spec author |

Stop-rule fit: only B-1 and B-2 block. Each N-item default fits in one sentence.
