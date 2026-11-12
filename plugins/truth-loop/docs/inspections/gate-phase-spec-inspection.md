verdict: pass

Inspects revision 9 (commit `497e7f0`, sha256 `b0490e08…`) of `docs/specs/gate-phase-spec.md` against `docs/design/gate-phase-design.md`. Result: 0 blocking findings and 9 non-blocking ones (M-1…M-9). Paths start at the plugin root. I edited no file; scratch runs used copies in the session scratchpad.

## Blocking

- None.
  - No two rules clash on a path a normal build takes. M-2 needs a token-8 fault, the family J-9 and L-3 logged as wording.
  - No rule by itself lets the driver or the workflow pass, skip or record a wrong verdict. M-1 fails open only through a hand-written ledger row, the class N-9 and L-2 logged as non-blocking.
  - Every requirement has an id, one Pass/fail line and a test. Every open question has a default. The spec names no project.

## Non-blocking

Each item ends with the default an open question should carry, or the wording fix.

- **M-1 · R-GATE-02 and E-GATE-03 read as absolute against N-9's default.**
  - R-GATE-02: "a `pass` row that no inspection made … never lets the caller skip the inspector". E-GATE-03: "a hit only for a row an inspection wrote … any other pass row reads as a miss".
  - N-9's default: a hand-written `ledger.py gate --stage spec-inspection --checker inspection --model opus --status pass` "still reads as a hit", so phase 2 skips I2 on it.
  - A claim written from either sentence expects a miss there; the L-2 test gives a hit. Same class as K-3 and L-5.
  - Default: R-GATE-02 reads "a `pass` row that names no model, or another checker, never lets the caller skip"; E-GATE-03 reads "a hit only for a row that reads as an inspection's (checker `inspection`, a model named); the same row written by hand stays the spec's open question (N-9)".

- **M-2 · R-GATE-04 and R-GATE-07 state exits with no token-8 exception.**
  - R-GATE-04: "Both record status `fail` and exit 1". R-GATE-07: "the driver exits 1 on `fail` and 0 on `pass`". Design: E-GATE-03 "still records a row", E-GATE-04 "still yields a row".
  - Revision 9 put the exception in R-GATE-03 ("unless a fault after the child started …") and R-GATE-05, but "Token 8 alone bends these two clauses" bends only R-GATE-05's own two.
  - Case: a timeout run, or an inspection call, whose append raises after the record gained the whole line. Token 8 answers exit 2 with the row stored; R-GATE-04 or R-GATE-07 asks for 1 (or 0).
  - No wrong verdict follows: the run stops, and the row holds a real exit code or the given verdict.
  - Default: each sentence adds "unless token 8 stops the run (R-GATE-05)", as R-GATE-03 now does.

- **M-3 · R-GATE-13 (D17): "a record line never matches an index row through a value that is no number".**
  - Read alone, the clause covers every column; `slug` and `status` hold text, and the rule above compares text columns as text.
  - Default: "through an `id` that is no number".

- **M-4 · R-GATE-02, the L-6 note: "since no outcome depends on it".**
  - One case shows two outcomes: a `touch` (or a same-bytes write) lands inside the probe's own pass. Stamp read first: the probe keeps the old stamp, and the row call refuses with `inputs_changed`. Bytes read first: the probe keeps the new stamp, and the row lands on the bytes the inspector read.
  - Neither outcome gives a wrong row.
  - Default: "since either order fails closed: no order lands a row on bytes the inspector did not read".

- **M-5 · Token 8 for a fault while the child still runs (R-GATE-03's new "unless", L-3 (a)).**
  - Token 8 fills `checker` "as for a run that reached its row". A run that faults while it buffers stdout (a `MemoryError`) never learns `exit`, `stdout_bytes`, `stderr_bytes` or `seconds`. Nothing says the driver kills the child before it answers.
  - Default: the driver kills the child; `checker` then holds `name`, `argv`, `exit` when it reaped the child, and `null` for each value the run did not learn.

- **M-6 · R-GATE-02's Pass/fail line: two gaps.**
  - (a) The first step names no stage. Its later steps run on `spec-inspection`, and N-9's default refuses checker mode on that stage, so a tester who reuses it gets a usage refusal from a correct build.
  - (b) No step plants a `model` of blanks only. A build that tests "`model` not null" instead of "at least one non-blank character" passes every step.
  - Default: the first step names `--stage spec`; one more step records `ledger.py gate --stage spec-inspection --checker inspection --model " " --status pass` and expects `"skipped": false`.

- **M-7 · R-GATE-09's reading step leaves four inspector-prompt clauses unchecked.**
  - The rule lists: the path, the `verdict:` first line, "any earlier content replaced and the folder made when missing", "to change no other file", "to answer with that same verdict". The step checks the severity classes, the path and the first line only.
  - A prompt without "any earlier content replaced" passes every step and widens the L-1 residual (an old `verdict: pass` file stays).
  - Default: the reading step also finds the replace, the folder, the no-other-file and the same-verdict clauses.

- **M-8 · R-GATE-07 (L-4) states the mechanism: "reads and decodes the report file once" (checklist item 4).**
  - Observable core: in every inspection row, the report's second line (the file's first), trimmed, reads `verdict: ` plus the row's status. A scan of any ledger can check that.
  - Default: R-GATE-07 states that line rule as its predicate; "one reading, at token 4" stays the reading check of the L-4 open question.

- **M-9 · Open-questions preamble: "A default that became a rule left this list".**
  - Four older entries keep a default a rule already states: the exit-0 checker and the report cap (R-GATE-03), the exit pass-through (R-GATE-05), rebuild by itself (R-GATE-13). Each keeps the other fix an earlier finding offered, as revision 3's note says.
  - Default: "A widening default that became a rule left this list, or kept only its open part; an entry whose default a rule states keeps the other fix the owner may still pick".

## Confirmed

- **Item 1:** each of E-GATE-01…06 reaches a requirement whose `Elements:` line names it.
  - 01 → R-GATE-01/05/10/12; 02 → 03/05/06/11; 03 → 02/06/10/13; 04 → 04/08; 05 → 07; 06 → 09/12.
  - `spec_check.py` on scratch copies: exit 0, 13 requirements, 6 elements defined and cited, 0 findings.
- **Item 2:** 13 ids, each with exactly one `Pass/fail:` line. Each new step fails a build that skips its rule: the L-1 stand-in run (a flipped `--status` meets `report_unreadable`), the L-2 probes, the L-3 planted fault, the D17 `"id": true` line.
- **Item 3:** 10 non-goals and 41 open questions, each with a `Default:`.
- **Item 4:** rules state behaviour a test can observe, except M-8 (and the L-6 note, which binds nothing).
- **Item 5:** every requirement has a test; the workflow steps can run under the stub harness in `skills/pipeline/scripts/test_gate_phase_workflow.py` (node vm, fake `agent()`). No clash a normal build must hit.
- **Item 6:** `agnostic_check.py` on copies of the two files: exit 0, 26 entries, 0 hits. Names: models (`opus`, `fable`), tool and file names, one file-system type (APFS).
- L-1…L-6 and D17 each landed with the eighth report's default.
- The new rules fit each other:
  - L-2's miss prints `skipped`, `ok` and `resume.skip` all `false`, so J-4's three-way test reads a miss, not a void call.
  - In the L-1 stand-in step the entry's `error` reads `report_unreadable`, not `no_driver_answer`, because J-4's default runs N-1's status test only on a numeric `row_id`.
  - L-3's fault after the store leaves both stores in step, so the rerun skips, as the step expects.
- The built `ledger.py` matches the spec's "as built" claims:
  - `resume` names `gate_id` = the latest gate row of that slug and stage, with `input_hash` and `reason`;
  - `_write` commits the db row before it appends the jsonl line;
  - `rebuild` binds `true` as id 1, replays explicit ids and stamps a falsy `at`;
  - `Ledger()` runs the schema on open, so it cannot open a file that holds no database.
- The shared pin rule still matches R-DASH-03 word for word (1 405 characters, blanks folded). R-DASH-06 still answers `no_formulas` with exit 2.
- Note: this run's prompt still comes from the revision-2 workflow build ("Edit no file"; a relay writes the report), so this report's first line carries the `verdict:` line R-GATE-07 asks for.

## Next steps

| Step | Risk (U×I×D×T) | Who |
|---|---|---|
| Log M-1…M-9 with the defaults above, or fix them | 1 = U1 (each checked against quoted text, the built `ledger.py`, or a scratch run) × I1 (spec and design text only) × D1 (`spec_check.py` and the next inspection catch a slip) × T1 (git revert) | spec author |
| Next box: truth round on revision 9, then the build to match | 1 = U1 (PIPELINE.md step 7 names this order) × I1 (worktree only) × D1 (locked tests turn red on a slip) × T1 (git revert) | pipeline workflow |

Nothing blocking you now: 9 open items, all non-blocking, all with the spec author.
