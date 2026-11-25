verdict: pass (revision 2, commit a242682)

# Build dashboard spec: inspection

Independent read-only inspection under the I2 severity rule, against the signed design
(revision 8) and the code the spec cites (ledger.py, pipeline_config.py, gate_phase.py,
pipeline.workflow.js).

## Round 1 (revision 1, commit 63bf750): fail, 8 blockers
1. R-DASH-10 escape line named each character as itself (untestable).
2. R-DASH-01 "one file per mode" contradicted R-DASH-14 (folder + ignore file).
3. Lint inputs were the `design` arg entries, not every `docs/design/*.md` (contradicts the design).
4. Fail-open: a non-local runner with no proofs read green; `proven` was ignored.
5. R-DASH-04 reason order had two readings.
6. R-DASH-12 skipped reasons 3-4 for the copy path only by implication.
7. R-DASH-19 one-refresh count failed with `dashboard` true.
8. R-DASH-03 refused a repeated `item_close`, which the ledger and replay allow.

## Round 2 (revision 2, commit a242682): pass
All eight fixed and checked against the code. The lone-`.gitignore` exception covers only an
I/O error after all checks pass. The new refresh and strip answer schemas fail closed;
`RELAY_SCHEMA` stays unchanged.

## Non-blocking (defaults)
- `relay()` takes no schema: add an optional fourth parameter that falls back to `RELAY_SCHEMA`;
  each new schema requires `process_exit` only.
- When `.gitignore` was absent, the exception also covers the file it created.
- A new design doc turns the lint chip amber only on the next lint run (R-DASH-04 says so). Keep.
