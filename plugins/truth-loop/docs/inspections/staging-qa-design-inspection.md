verdict: pass (revision 3, commit 690f9f2)

# Staging and owner test design: inspection

Independent read-only inspection under the I2 severity rule, against PIPELINE.md (box table, V5, M1,
build order step 7), docs/symmetry/rings.md, the signed build dashboard and design-docs skill designs,
the build dashboard spec, and the code the design cites (ledger.py, gate_phase.py, pipeline_config.py,
pipeline.workflow.js). Owner decision held: the owner sees nothing until staging passes every check,
then clicks through the same checks himself to catch false positives.

## Round 1 (revision 1, commit 7968a57): fail, 4 blockers
1. Untestable resume: the probe hashed 3 inputs while the row also pinned per-run evidence paths, so a skip could never happen.
2. Contradiction: new chip text broke the signed dashboard rule (one stage's latest row decides a chip) and the design's own non-goal.
3. Contradiction with the owner decision: a staging chip with per-check counts showed a partial result before staging passed all.
4. Contradiction with the code: "exit 2, no row" cannot hold for a gate checker; the phase driver writes a fail row on any non-zero exit.

## Round 2 (revision 2, commit a2b80c8): pass
All four fixed: one fixed-path evidence manifest and the same four inputs in probe and row; chips on the
plain latest-row rule with richer text moved to a follow-up (open question 17); the staging chip shows
state only; a gate exit rule (exit 2 records a fail row with `no_verdict` first; checks outside the gate
write no row). No new contradiction or fail-open.

## Non-blocking (defaults, applied in revision 3, commit 690f9f2)
- The `mike-test` chip reads grey only with no staging pass and no earlier `mike-test` row.
- `driver_version` is the script's sha256 of the adapter files, never the driver's word.
- E-STAGE-03 refusals: "exits 2, a fail row with `no_verdict` first".
- E-STAGE-06: `blocked=1` in the `qa:` line.
- A red staging chip still tells the owner staging failed (not which check); kept, per the signed dashboard rule.
