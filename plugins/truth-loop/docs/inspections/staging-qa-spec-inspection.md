verdict: pass (revision 3, commit 6b3cb5b)

# Staging and owner test spec: inspection

Independent read-only inspection under the I2 severity rule, against the signed design
(docs/design/staging-qa-design.md, revision 3, all 17 defaults), PIPELINE.md, the signed build dashboard
and design-docs specs, and the code the spec cites (ledger.py, gate_phase.py, pipeline_config.py,
pipeline.workflow.js). `spec_check.py` passes on every revision: 33 requirements, 33 definitions,
11 of 11 elements cited, 0 findings.

## Round 1 (revision 1, commit 4d9e2df): fail, 1 blocker
Blocker B1 (fail-open): nothing deleted an old `results.json` and `evidence.json` before a rerun, and the
results header held only the build id and the file hash. A driver that timed out after a driver change left
the old results in place, and `--ring 1` could write a new green row pinned to the new `build.json` although
the new driver never ran. Fix asked: delete the old files before the driver starts, add `driver_version` to the
header with a refusal on mismatch, add a kill-mid-run Pass/fail case.
Nine non-blocking items (each with a default, all taken in revision 2):
1. `--build` second line `timeout_s=<n>`; the first line stays `build ok ...`.
2. Garbled `owner_fail` sentence in R-STAGE-26 and R-STAGE-23 fixed; a false positive prints only `false_positive <id>`.
3. `list_hash` refusal in `record`.
4. The workflow counts the ids in the inspector's report and records `--status fail` when one is missing.
5. `prepare` and `--ring 2` re-hash `evidence.json` only; stated.
6. `meta.phases` stays static and unconditional.
7. R-GATE-08 covers only gate driver scratch repos; stated.
8. The `--same-set` temp folder joins the write exception.
9. `driver_version` covers every file under the adapters folder; accepted.
The nine gap defaults (result keys, `--commit <hex>`, `build-read.json`, `driver_version` scope, pick-line key,
qa-checks inputs, run order, `waiting_for_owner`, OQ12 non-goal) contradict nothing and fail open nowhere.

## Round 2 (revision 2, commit 145b87c): fail, 1 blocker
B1 closed. Blocker B2: `gate_phase.py` refuses with `input_missing` (exit 2, no row) when any `--input` file
is missing, before it launches a checker and in `--resume-only` mode too. The staging gate call and the first
probe could never reach `qa_check.py` after a deletion, so the Pass/fail lines that expected a `no_header`
fail row could not pass. Fix asked: the workflow reads a probe refusal as a miss; a missing results or manifest
file after the driver stops the run with no gate call and no row; reword the Pass/fail lines; keep the direct
`--ring 1` `no_header` exit.
Order note: `record` refusals run in the order written, `list_hash` and `staging_not_green` last.

## Round 3 (revision 3, commit 6b3cb5b): pass
- B2 closed in R-STAGE-14, R-STAGE-19, R-STAGE-20, open question 16 and the "today" text. The workflow treats
  an `input_missing` probe refusal as a miss, stops with `stopped_at: "staging"`, `error: "no_verdict no_header"`
  and no row when results or manifest are absent, and a direct `qa_check.py --ring 1` keeps exit 2 `no_header`.
- The order line in R-STAGE-24 stands.
- Every other gate call in the spec has its inputs on disk when it runs (`qa-checks` and its inspection: check
  file and spec; `mike-test`: check file, `build.json` and `mike-test.jsonl`, called only once picks exist), and
  every Pass/fail that expects a fail row names a call whose inputs exist. A missing check file at tier A is the
  stated no-row usage refusal (R-STAGE-30).
- No new blocker. Non-blocking: if `staging_not_green` would also hold, `list_hash` is computed from the check
  file alone, so the list bytes need no ledger read (default: compute them without the ledger).
Not verified: no Pass/fail line was run; the workflow JS was not read; `dashboard.py` chip output was checked
against the design only.

## Round 4 (revision 4, commit d9553ba): pass
- Inspector: one separate agent that did not write revision 4; its name and model are not recorded here.
- Change: the R-STAGE-33 Pass/fail line names one exception to "the existing workflow tests pass unchanged".
- The inspector reports: `spec_check.py` exit 0, 33 requirements, 0 findings; no other line of the spec or design
  contradicts the new clause (E-STAGE-10's byte list does not name `meta.phases`).
- Scratch run of 11 test files, four titles added and the dashboard test's old body put back: 119 red before, 120 red
  after. Only `test_c_dash_51_meta_gains_exactly_one_entry_at_index_2` counts `meta.phases` entries; 45i turned green;
  45j and the sample-workflow 45 test turned red from the restored old body, not from the titles.
- Non-blocking: (1) the revision note called open question 16 "signed"; the signed design's item 16 covers the driver
  timeout only, and the `meta.phases` sentence stands as the spec's own revision 2 default, with no owner signature;
  (2) "retires" reads stale: the tree has held the retired body since c461a68, and 45j pins it; (3) the dashboard spec
  has its own item 16; (4) the Scope line of C-STAGE-45 sat badly beside the new clause.
- After the inspection, bbcf725 corrected (1) and (3) in the revision note (spec line 22 only; no requirement or
  Pass/fail text changed, so no new inspection) and (4) in the claims. (2) stays as written.
- Later, 2026-11-25: the owner signed the one-test exception (recorded in the revision 4 note). No requirement or Pass/fail
  text changed, so no new inspection.
Not verified: the full skills suite; that the qa build turns the shared reds green; the claims beyond 45i and 45j.
