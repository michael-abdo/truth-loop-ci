**Verdict: fail.** Items 2 (precise predicates and Pass/fail lines) and 5 (no contradictions) fail. Items 1, 3, 4 and 6 hold. Findings run most severe first. Paths start at the plugin root. I changed no file. Scratch tests ran only in the session scratchpad.

- **1. R-GATE-13 (with R-GATE-05 token 7): the repair it names cannot fix a record that will not replay (items 2, 5).**
  - Fails: the `ledger_stale` detail names `ledger.py rebuild` for every record that will not replay, except a duplicate id, "because a rebuild cannot replay such a record". That reason holds for every case in the list. On scratch repos:
    - Half-written last line (the full-disk append that token 7 predicts): `rebuild` deletes `ledger.db`, replays the good lines, then stops on `JSONDecodeError`. The bad line stays, so the next run refuses again.
    - `item_close` without `closed_by`: `KeyError` traceback. A key that names no column: `OperationalError` traceback.
    - A line with no `id`: `rebuild` succeeds and gives the row a new id. The record keeps the bad line, so the driver refuses again. The loop never ends.
  - Also: `rebuild` stamps its own clock on an `at` that reads `null` or `""`, not only on a missing one. Such a line never comes back in step.
  - Fix: name `ledger.py rebuild` only for "not in step" and "no readable database". For a record that will not replay, name the line and the reason (`unreplayable line <n>: <why>`), as the duplicate-id detail does. Log the half-written line in the open question for `ledger.py`'s own spec. Widen the `at` exception to "missing, null or empty".

- **2. R-GATE-03: "an empty report" clashes with the report rule (item 5).**
  - Fails: "A checker that exits 0 with empty stdout records `pass` and an empty report." Under the rule just above (and E-GATE-02), an exit-0 checker with empty stdout and some stderr gets `\n--- stderr ---\n<head>`, not an empty report. The built driver follows the rule. A test could follow either sentence.
  - Fix: "A checker that exits 0 and writes nothing on either stream records `pass` and an empty report". That matches E-GATE-04's own words, "prints nothing".

- **3. E-GATE-03 × R-GATE-09: `force_inspection` starts the inspector on a hit (item 5, spec vs design).**
  - Fails: E-GATE-03 says the caller "spawns the inspector only on a miss". R-GATE-09 spawns it on a hit when `force_inspection` holds true, its Pass/fail checks exactly that, and an open question adopts it.
  - Fix: amend E-GATE-03 to read "only on a miss, or when the caller asks for a fresh inspection (`force_inspection`)".

- **4. R-GATE-09: the formula probe has no fixed working folder (item 2).**
  - Fails: the driver runs checkers with cwd = `repo` (R-GATE-04). The probe runs `dashboard_match.py --spec <spec>` with no cwd stated, and the checker opens `--spec` against its own cwd. Take a repo-relative `spec` and an agent outside `repo`: the probe answers `spec_missing` and the run throws. That fails closed, but the Pass/fail step for `dashboard: false` → `not_run` then depends on where the agent runs.
  - Same step: "no `dashboard-match` row exists" fails if the second fixture shares the repo and slug with the first, since step C wrote one. The step also needs the second fixture to pass `spec_check.py`, and the line never says so.
  - Minor: `models: {inspector, author}` never says whether it holds the names as given or trimmed.
  - Fix: "the probe runs with working folder `repo`" (or pass `<repo>/<spec>`). In the Pass/fail, say the second fixture passes `spec_check.py`, and write "no new `dashboard-match` row appears". State the `models` values.

- **5. R-GATE-03 Pass/fail: resume skips runs 4 and 5 (item 2).**
  - Fails: on one fixture, run 3 (`python3 -c "pass"`) records a pass. Runs 4 and 5 then hit resume (`skipped: true`, no row, `report_bytes: null`), so a correct driver fails the `196633` and `4` checks. The same flaw hit R-GATE-10 (F-12).
  - R-GATE-11's line has the same risk when `<spec>` passes `spec_check.py` with no `--design`. This spec exits 1 that way, so the line works today by luck.
  - Fix: add `--force` to each run in both lines, as R-GATE-08 and R-GATE-10 do.

- **6. R-GATE-09: "never admits a name the driver refuses" reads false (item 5).**
  - Fails: the spec's own example breaks it. `ß` against `ss` passes JS `toLowerCase()` but matches under Python `casefold()`. `\x1c` survives JS `trim()` but trims to empty in Python (checked in node and in Python). The workflow lets both through, the driver refuses both, and the closing open question says the same.
  - Fix: "every name it admits still meets the driver's rule, so no name the driver refuses reaches a row".

- **7. R-GATE-03: "one U+FFFD for each maximal ill-formed byte sequence" (item 2).**
  - Fails: read literally, `\xff\xff` makes one maximal ill-formed sequence, so one U+FFFD. Python gives two (checked), and the `\xff`×70000 numbers need one per byte. The phrase fights its own parenthetical.
  - Fix: use the Unicode term ("one U+FFFD per maximal subpart of an ill-formed subsequence"), or keep only the Python reference.

- **8. R-GATE-07: a relative `--report-file` has no stated base (item 2).**
  - Fails: R-GATE-10 resolves `--input` against `--repo`, but R-GATE-07 says nothing about `--report-file`. The built driver opens it against its cwd. R-GATE-09 passes `<repo>/docs/inspections/…`. With a relative `repo`, a driver that resolves against `--repo` reads `<repo>/<repo>/…` and refuses with `report_unreadable`.
  - Fix: state the base (the driver's working folder, as built). Add one relative-path case to the Pass/fail.

- **9. R-GATE-05: "appended" has two meanings (item 2).**
  - Fails: `status` and `row_id` read null "exactly when it appended none", and exit 1 comes "exactly when this run appended a `fail` row". Yet the exit-2 sentence says a refusal appended none, "token 7's half-written write aside". After that write the index can hold a row the record lacks, with `row_id: null` and exit 2. Under one reading, the "exactly when" bullets break.
  - Fix: define "appended" as "the record (`ledger.jsonl`) gained the row's line". Word the exception as "the index may hold a row the record lacks".

- **10. E-GATE-01 × R-GATE-09: the probe puts gate logic in the workflow (item 5, spec vs design).**
  - Fails: E-GATE-01 still says "the workflow JS holds no gate logic of its own". Revision 4 amended E-GATE-06 to allow "its one check outside the driver", but left E-GATE-01 alone.
  - Fix: amend E-GATE-01 to read "no gate logic of its own beyond the formula probe of E-GATE-06".

- **11. R-GATE-12 × R-DASH-03: the shared words stop before the path step (item 5, minor).**
  - Fails: R-GATE-12 claims "the same rule in the same words, so the driver and the checker read every spec alike". The line rule does match word for word (diffed). But R-GATE-12 resolves `<path>` "by name (`.` and `..` collapsed)", while R-DASH-03 says only "relative to the spec file's directory". Behind a symlinked spec folder, `..` by name and `..` through the link pick different records. Both built tools collapse by name today, so the code keeps them alike, not the two specs.
  - Fix: add R-GATE-12's by-name sentence to R-DASH-03 in the same commit.

- **12. R-GATE-02: "every verdict it receives becomes a row" (item 5, wording).**
  - Fails: R-GATE-07 (`same_model`, `report_unreadable`) and R-GATE-13 (`ledger_stale`) refuse an inspection and write no row.
  - Fix: "every verdict that clears the R-GATE-05 probes becomes a row".

- **Confirmed:**
  - Item 1: each of E-GATE-01…06 reaches a requirement whose `Elements:` line names it (01 → R-GATE-01/05/10/12; 02 → 03/05/06/11; 03 → 02/06/10/13; 04 → 04/08; 05 → 07; 06 → 09/12). `spec_check.py --spec docs/specs/gate-phase-spec.md --design docs/design/gate-phase-design.md` exits 0: 13 requirements, 6 elements defined, 6 cited, 0 findings.
  - Item 2, structure: 13 ids with one `Pass/fail:` line each. R-GATE-03's numbers check out: 65 536 × U+FFFD plus the 25-byte note makes 196 633 bytes, and 70 000 − 65 536 = 4 464. `\xe2\x82A` gives U+FFFD then `A`, 4 bytes. `str.isspace()` and `str.strip()` cover the same set (checked over every code point).
  - Item 3: 10 non-goals, and 21 open questions, each with a Default.
  - Item 4: the rules state behavior. The Python and JS function names and the `ledger.py` commands serve as definitions, not copied code.
  - Item 6: `agnostic_check.py` on copies of the spec and the design found 0 hits against 26 deny entries. The only names: the model names `opus` and `fable`, and the file name `CLAUDE.md` in the design.
  - Revision 4 places each G-1…G-14 answer where its preamble says. The line rule matches word for word in R-GATE-12 and R-DASH-03, and matches both tools' scans. `ledger.py --repo R rebuild` and `log` run without `--slug`, and `log` prints every column, the report included, so the R-GATE-09 and R-GATE-13 commands run as written.
  - Side note (no checklist item): the built `gate_phase.py` has no `ledger_stale` code yet, so the build lags revision 4.

- **Fix order:** 1 first (the wrong repair on the full-disk path the spec itself predicts). Then 2–4, then 5–9, then 10–12. Each fix edits text only in `docs/specs/gate-phase-spec.md`, `docs/design/gate-phase-design.md` and, for 11, `docs/specs/dashboard-match-spec.md`. Risk 1 = U1 (each finding quotes the exact text) × I1 × D1 (`spec_check.py` and the next inspection catch a slip) × T1 (git reverts it).
