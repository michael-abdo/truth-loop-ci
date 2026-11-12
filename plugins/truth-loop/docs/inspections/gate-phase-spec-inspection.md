**Verdict: fail.** 1 blocking finding and 8 non-blocking, numbered J-1…J-9 (only J-1 blocks). Paths start at the plugin root. I edited no file. Scratch runs used copies in the session scratchpad.

## Blocking

- **J-1 · R-GATE-02 and R-GATE-09 phase 2, the open question "In checker mode the JSON's `input_hash`…", E-GATE-03. Fail-open: an edit that gets undone before the row call still lands a verdict on bytes no model read.**
  - What fails: `--expect-input-hash` compares content only. The probe hashes the inputs as A. While the inspector reads, someone changes the spec to B, and the inspector reads B. Before the row call the file goes back to A, for example through `git stash` then `git stash pop`, a branch switch and back, or an author agent that drops a draft. The row call hashes A, gets a match, and records the verdict on B as a row on A. The next probe answers `skipped: true` on A, so I2 never runs on A. This is the same failure B-1 named.
  - Proof on scratch copies of `ledger.py` (the built driver does not have the flag yet): the probe's `input_hash` was 8742ac…. I rewrote the spec to B and then restored it. The hash at the row call also came out 8742ac…, so token 7 would not fire. After a `pass` row on those bytes, the next `resume` answered `"skip": true`.
  - The open question accepts "an edit undone before the row call" for one reason: "both checkers finish in under a second". That reason covers the checker-mode window and the instant between token 7 and the append. It does not cover this window, which lasts the inspector's whole read (minutes). Under the severity rule, an open question can only settle non-blocking findings (the reasoning the fifth report used for B-2).
  - The text also contradicts itself. R-GATE-09 says "an input edited after the probe ends the run on the refusal `inputs_changed`", but the open question accepts an edited-then-restored input that does not end the run. E-GATE-03's promise ("no later resume skips on bytes edited while the inspector read") breaks the same way when the restore happens during the read.
  - Fix (either option fails closed):
    - Driver option, which keeps all gate logic in the driver (E-GATE-01): the resume-only answer also prints each input's `ctime_ns`, and the row call passes them back (for example as one more hex flag). Inspection mode then refuses with `inputs_changed` when any `ctime_ns` moved, even when the bytes match. Every write moves `ctime_ns`, and common tools cannot set it back. On scratch: after a byte-identical restore plus `touch -r`, `mtime_ns` showed the reference file's older value, but `ctime_ns` had moved. Pass/fail: run the probe, rewrite the spec with its own bytes (`cp s.md t && cp t s.md`), then run the row call with the probe's values. Expect `"error"` to start with `inputs_changed`, exit 2, and no new line.
    - Workflow-only option, with no driver change: before the inspector starts, a mechanical agent copies the inputs, at their repo-relative paths, into a fresh scratch folder. A second `--resume-only` call with `--repo <that folder>` must print the probe's `input_hash`, or the run ends at `spec-inspection` with no row. The inspector's prompt names only the copy. Pass/fail: change one byte of the spec between the probe and the copy. Expect the run to end at `spec-inspection` with no row, and the prompt to name only copy paths.
    - Either way, narrow R-GATE-09's sentence to what the rule actually guarantees, and keep the "under a second" reason for the checker-mode half only. The owner could accept the residual instead, but only with a reason of its own.

## Non-blocking

Each item ends with the default an open question should carry.

- **J-2 · R-GATE-07 and R-GATE-01 (the mirror of N-9).** Inspection mode accepts any stage, and `resume` looks only at slug and stage, never at `checker`. So an inspection-mode `pass` row on stage `spec` makes the `spec` phase skip `spec_check.py` on those bytes. On scratch, `ledger.py resume --stage spec` answered `"skip": true` on a row with `checker: inspection`. Only a stray caller would write such a row. Default: "inspection mode refuses (usage refusal) a stage that does not end in `-inspection`, so the two modes write to separate stages."
- **J-3 · R-GATE-09 Pass/fail.** No step checks two wiring rules.
  - (1) The row call must carry the probe's `input_hash`. A workflow that probes again just before the row call undoes the B-1 fix and still passes every step.
  - (2) `dashboard-match` must run with `--force`. Every step that reaches it ends on a `fail` row, which resume never skips, so a workflow without `--force` passes too.
  - Fix: add two steps. First, an edit between the probe and the row call: expect `stopped_at: spec-inspection`, an `error` starting with `inputs_changed`, and no new line. Second, two runs on a fixture whose pin matches a passing record: expect two `dashboard-match` rows.
  - Default if logged: "a reading check stands in: the row call in `pipeline.workflow.js` passes the probe's `input_hash`, and the `dashboard-match` command includes `--force`."
- **J-4 · R-GATE-09, N-1's default.** Two relay mistakes still get through.
  - (1) The probe exits 0 on both a hit and a miss. A relay that flips `skipped` to `true` passes every void test, and no inspector runs.
  - (2) The void case "an inspection row's `status` differs from the verdict sent" only fires after the driver has appended that row. G-5's default then lets the next probe skip on a `pass` row that carries the wrong status.
  - Also, `status` reads `null` on a refusal. Read literally, the void case turns every inspection refusal into `no_driver_answer`.
  - Default: "a probe counts as a hit only when `skipped`, `ok` and `resume.skip` all read true; otherwise the call is void. The status test applies only when `row_id` holds a number. The workflow writes `verdict: <v>` as the report file's first line, and the driver refuses, before writing any row, a `--status` that differs from it."
- **J-5 · E-DASH-06 (amended) against R-DASH-09 and R-GATE-12.** E-DASH-06 now adds the record "when it lies inside the repo". But a record inside the repo that the driver cannot read gets `unreadable` and is not added, so that row holds the spec alone. The result is always a `fail` row (`PULL_MISSING`), so no pass row lacks its record. Default: "E-DASH-06 uses R-DASH-09's own words: 'the pull record exactly when the driver adds it (`pin.added: true`)'."
- **J-6 · R-GATE-07, E-GATE-05, N-2's default.** Only the workflow runs the containment test. A direct driver call with `--model opus --independent-of x-opus-1` still records an inspection, even though R-GATE-09 calls the driver the authority and E-GATE-01 keeps gate logic out of the workflow. Default: "token 3 `same_model` applies the same containment test, and the workflow keeps its copy as an early stop."
- **J-7 · Open-questions intro ("Each default states what the build does").** Seven defaults widen a requirement (N-1, N-2, N-3, N-4, N-5, N-7, N-9), but no Pass/fail step checks any of them. A build that skips them still passes every line. Default: "the Claim box writes one claim, with a known-bad fixture, for each `(N-n)` default that widens a requirement."
- **J-8 · R-GATE-13, N-3's default.** A record whose last byte is not `\n` still replays. On scratch, `ledger.py rebuild` answered `{"replayed": 1}`; the next append then glued two objects onto one line, and rebuild failed with `Extra data`. Refusing that record fails closed, which is what the default wants. But the default files it under "unreplayable", whose detail names no repair, even though appending one newline repairs it. Default: "that detail reads `no final newline after line <n>` and names appending one newline as the repair."
- **J-9 · Wording.**
  - R-GATE-03 promises one row per checker run "unless the append itself faults", but token 8 covers any fault after the child ends, such as a `MemoryError` while building the report. Default: "unless a fault after the child ended stops the run as `internal_error`."
  - E-GATE-03 names `ledger.py rebuild` for every out-of-step pair, while N-3's default names restoring `ledger.jsonl` when the record is missing and the index still has rows. Default: E-GATE-03 says "names the repair that works", as its own last sentence already does for a record that will not replay.
  - N-8's default says a clash "shows up as `ledger_stale` or `internal_error` on the next run". But when two runs write the same `<slug>-spec-inspection.md`, one row can end up holding the other run's report, and nothing flags it. Default: add "a shared report file goes unflagged; each row's status still comes from its own run's verdict."
  - R-GATE-09's Pass/fail says "five blocking classes". The list only adds up to five if "a missing id, Pass/fail line or default" counts as one class. Default: the rule says so.

## Confirmed

- Item 1: each of E-GATE-01…06 reaches a requirement whose `Elements:` line names it (01 → R-GATE-01/05/10/12; 02 → 03/05/06/11; 03 → 02/06/10/13; 04 → 04/08; 05 → 07; 06 → 09/12). `spec_check.py` on scratch copies: exit 0, 13 requirements, 6 elements defined and cited, 0 findings.
- Item 2: 13 ids, each with exactly one `Pass/fail:` line. The new R-GATE-02 steps can tell a correct build from a wrong one: without token 7, the `--status pass` call would write a row and the next probe would skip.
- Item 3: 10 non-goals and 30 open questions, each with a default.
- Item 4: the rules describe behavior. R-GATE-11, -12 and -13 spell out algorithms as checks a test can run.
- Item 5: every requirement can be tested. The only contradiction I found is the one inside J-1.
- Item 6: `agnostic_check.py` on copies of the spec and the design gave exit 0, 26 entries, 0 hits. The only names in them are models (`opus`, `fable`) and file names.
- B-2 is closed. R-DASH-09 and E-DASH-06 now allow the spec-only row, and R-DASH-03 checks the record's sha256 (`PULL_HASH_DRIFT`), so the spec's pin really does fix the record's bytes. The shared line rule still matches R-DASH-03 word for word (19 lines, diffed).
- The token renumbering is consistent: `internal_error` is token 8 everywhere, and the `input_hash`, `checker` and `pin` rules list token 7 correctly.
- The formula probe works without `--max-age` (the default is 24). The checker's line match is loose and ignores case, so any live `Formula:` line rules out `no_formulas`. That means `dashboard: false` cannot switch the formula gate off for a spec with a live formula.
- The built `pipeline.workflow.js` already includes R-GATE-09's new prompt rule.

## Next steps

| Step | Risk (U×I×D×T) | Who |
|---|---|---|
| Close J-1: add the `ctime_ns` stamp to R-GATE-02/05 (or the scratch copy to R-GATE-09), narrow R-GATE-09's sentence, amend E-GATE-03 | 1 = U1 (reproduced on scratch copies) × I1 (spec text only) × D1 (`spec_check.py` and the next inspection catch a slip) × T1 (git revert) | spec author |
| Log J-2…J-9 with the defaults above, or fix them | 1 = U1 (each checked on scratch copies or against quoted text) × I1 × D1 × T1 | spec author |

Stop-rule fit: only J-1 blocks, and each other default fits in one sentence. Nothing blocking you now: the 9 open items (1 that blocks the pipeline, 8 non-blocking) are with the spec author.
