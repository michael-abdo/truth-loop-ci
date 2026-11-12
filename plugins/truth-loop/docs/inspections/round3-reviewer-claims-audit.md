# Round 3: audit of reviewer-written claims (2026-11-11)

**Why.** In round 3 (dashboard-match-r3b, gate-phase-r3b) the review lanes added and changed claim
entries, then wrote the tests for them in the same pass. For those parts one model wrote both the
claim and its test, so a misreading of the spec would make the test agree with it. The handoff still
said `independence_ok: true`, because that check compared models per role, not per line.

**What ran.** A model that was neither the reviewer (sonnet) nor the test author audited only the
reviewer-written hunks against the spec: verdict per entry (SUPPORTED, INVENTED, CONTRADICTS), and
whether its test can say NO. Read-only; mutants planted in scratch copies only.

**Loop fix.** `truth-loop.workflow.js` step 3c (`claims-recheck`) now runs this audit in every round
whose review touched the claims doc: CONTRADICTS blocks the handoff, INVENTED entries come back as
owner decisions, a test that cannot say NO turns `independence_ok` false.

## Results

| Round | Claims diff by review | Entries | Supported | Invented | Contradicts | Tests can say NO |
|---|---|---|---|---|---|---|
| dashboard-match-r3b | +374 / -57 | 37 | 32 (24 only through claims §0) | 3 | 0 | all; 49 of 49 planted mutants red |
| gate-phase-r3b | +1360 / -304 | ~49 | 41 | 7 | 1 (wording) | all but one named survivor |

**The one CONTRADICTS (gate).** C-GATE-13 said "a link into a writable folder is no fault: the row
lands in the target". R-GATE-08: the driver "creates or modifies nothing outside `<repo>/.truth/`".
The test covers only a target inside `.truth/`, so the fix narrows the claim text to that; no test
changes.

**Known survivor (gate).** The `missing_input_resume_before` mutant lives: R-GATE-10's
"`input_missing` before resume" cannot be seen from outside while Q3 stands. Named, not closed.

## Owner decisions (the default stands until the owner answers)

| # | Round | Entry | Question | Default |
|---|---|---|---|---|
| D1 | dashboard | C-DASH-10 m | A replace that shortens line 2 can move a NUL from past byte 8192 into the first 8192 bytes of the file the writer would write. The writer now refuses with exit 2 `spec_binary` (also under `--check`); R-DASH-08 names exit 1 for refusals and 0/1 for `--check`. Exit 1 with its own reason, or exit 2? | exit 2 (the file would be binary: the exit-2 class) |
| D2 | dashboard | C-DASH-02 marker | `\s` and `\d` follow Python `re` (tab, no-break space, Arabic-Indic digit count), so more lines get checked; a port to another language would differ. Keep, or ASCII only? | keep |
| D3 | dashboard | C-DASH-05 t | A tolerance `± 1e400` reads as `overflow`, since an infinite tolerance passes every value. | keep |
| D4 | dashboard | claims §0.4 | `sum`, `min`, `max`, `round` are refused as a formula's left side, though R-DASH-01 allows a key with such a name. | refuse; rename the key |
| D5 | gate | C-GATE-16 (m) | Inspection reports have no size cap (R-GATE-03's cap names the checker's stdout); "rows stay readable in `log`" hints a cap is wanted. | no cap |
| D6 | gate | C-GATE-13 known-good (3) | Is a symlinked `.truth/ledger.jsonl` allowed at all (target inside `.truth/`)? | allowed inside `.truth/` |
| D7 | gate | C-GATE-09 (c2)-(c6) | A timeout report's partial-output layout and the `\n` after `TIMEOUT after <n>s` (on top of Q4). | as claimed |
| D8 | gate | C-GATE-08 (v), (v2) | One subprocess call site only, which rules out a `ledger.py resume` child (on top of Q6). | one call site |
| D9 | gate | C-GATE-01 (p6) | `spec\n` refused (fullmatch), where Python's `$` alone would accept it. | refused |
| D10 | gate | C-GATE-12, C-GATE-27 | `input_hash` is null exactly when `inputs == []`; `input_missing` carries null, `ledger_unwritable` the digest. | as claimed |
| D11 | gate | R-GATE-09 wording | "A phase whose driver JSON has `ok: false` ends the run" also catches a resume miss (`ok: false`, exit 0), which the Pass/fail line says must not stop the run. A spec wording fix. | the Pass/fail reading |
| D12 | gate (build review) | R-GATE-05, R-GATE-12 | An input that exists but cannot be read (mode 000), or a pinned pull record that cannot be read, makes the driver die with a traceback: exit 1, no JSON, no row, the checker never runs. R-GATE-05 promises exactly one JSON object; the spec has no token for an unreadable regular file (revision 1 crashed the same way). Add a token such as `input_unreadable`, and where in the order? | none yet: today's crash stands; C-GATE-28 already lists the mode-000 case as untested |
| D13 | gate (build review) | R-GATE-08 | The ledger probe checks every `.truth/ledger*` entry (the driver may not name the two file names, C-GATE-08 (d)), so a foreign read-only `.truth/ledger-notes` stops a good run with `ledger_unwritable`. R-GATE-08 says `.truth/` holds only ledger.py's files. | outside the contract; keep |
| D14 | gate (build review) | R-GATE-09, C-GATE-25 residual | What does the workflow do when an agent answers nothing (null) at the resume question, the inspector verdict or the relay? The code stops the run at that phase, but the spec is silent, so the claims leave it untested (three planted faults survive all 144 workflow tests). | stop at that phase, as built; a claims pass then pins it |
| D15 | gate (build review) | R-GATE-09, C-GATE-25 residual | Is `max_age_hours: 0` a value (`--max-age 0`) or absent (24)? The code passes 0 through; `(A.max_age_hours \|\| 24)` would survive every test. | 0 is a value, as built |

**Build follow-ups (gate).** The workflow unit ended `blocked` on two TEST gaps, not code faults: no scenario has `agent()` return null, and none sets `max_age_hours: 0`. All three fix-round reviewers agreed the code handles both; the builder may not add tests. The test author declined to add them: the C-GATE-25 residual says the spec does not settle either, so no test may assert them yet (D14, D15). Retire commit `94a6e93` (Q18) landed; final gate handoff 939 ids, 0 red, merged into v2 as `a798fed`.

**Also worth a fresh claims pass (not a reviewer issue):** the dashboard spec never settles what claims
§0.1 (binary = a NUL in the first 8192 bytes) and §0.3 (the whole HTML-comment rule) define.
