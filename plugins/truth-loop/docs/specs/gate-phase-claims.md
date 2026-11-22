# Gate-phase driver claims — `gate_phase.py` (truth-loop v2, build step 7, first slice)

> source: gate-phase-spec.md sha256:b0490e088d6b1872330f226fb2d3c15f299b2d1ce7486e97d8e53d30e7fd1ec6
> source: ../design/gate-phase-design.md sha256:e93ee566618f37d0f14a369095cfe452c7b7fe2f3a3ce01443bbfe7a68487e5c
> source: ../../skills/pipeline/scripts/ledger.py sha256:99569646161704bbbafed61fea01ecea373dd11560e937ed6cdb0a2afb418c70

Written against `docs/specs/gate-phase-spec.md` at revision 9 (R-GATE-01…13; "Round 3" below brought the
claims to revision 2, "Round 4" to revision 7, "Round 5" brings them to revision 9) and
`docs/design/gate-phase-design.md`
(E-GATE-01…06). The third pin holds `ledger.py` still: C-GATE-14/15/20/21 state byte equality with rows that
script writes, so a change to its row shape or to `input_hash` must re-open these claims rather than drift
under them. The doctrine behind the method: `skills/truth-telling/references/TRUTH-TELLING-DESIGN.md`
(R1 fail closed, R3 observe the effect, R6 known-bad, R7 exact predicate, R9 scope never from the claimant,
R11 append-only record, R13 no retry-to-green, R16 honest measurement, R17 oracle independence, R18 mutants).

Scope: `skills/pipeline/scripts/gate_phase.py` (built against round 1 of these claims; every test that runs
it read RED before the build, and the trap in 0.6 keeps a missing script red) plus the structural shape of
`skills/pipeline/scripts/pipeline.workflow.js` (C-GATE-25, C-GATE-26).

**Round 2 (2026-11-10, tightening).** The driver and the workflow exist, the suite is green on them and the
round-1 mutation sweep ran (§2). Eight planted faults survived that sweep because no sentence here pinned the
behaviour each one changed; round 2 adds sentences and cases under the claims that own each gap, with no new
id and no renumbering. The gaps, by the kind of lie each would let through: **audit-trail honesty** (a long
stream kept from its tail instead of its head, C-GATE-07; the `independent_of:` line stored unstripped,
C-GATE-16); **metric honesty** (the timeout printed in another form than the one typed, C-GATE-09; a default
timeout other than the 600 the help text names, C-GATE-10); **validation / fail closed** (an inspection
status taken from the report's words, C-GATE-16; `--independent-of` compared without strip or casefold,
C-GATE-17; a `--input` whose name leaves the repo accepted because its symlink target lies inside,
C-GATE-01); **idempotency / tenant isolation** (an input recorded under the spelling typed instead of its
canonical repo-relative name, so one file could carry several resume keys; an in-repo symlink recorded under
its target's name, C-GATE-02). Every round-2 case was run against the real driver before it was written here
(GREEN today) and against a copy of the driver carrying its fault (RED); §2 "Round 2" lists the faults.
A different-model review then appended three cases where a round-2 sentence had none (C-GATE-01 (d5),
(d2b), C-GATE-09 (h)) and corrected two kill statements (§2 "Review sweep, round 2").
Rules for the tests agent, who works from this doc alone: append tests to
`skills/pipeline/scripts/test_gate_phase.py` and cases to `fixtures/known-bad/C-GATE-NN.json` (§5 names
where each new case goes); a round-2 test GREEN on the current driver and RED on its mutant through
`GATE_PHASE_SCRIPT`; a round-3 test coloured as its case says (`today: RED` where the driver or the workflow
still does revision 1, `today: GREEN` where the behaviour already holds; 0.6 "Round-3 rule"); every timeout
case ends under 3 s of wall time; never edit `gate_phase.py`,
`pipeline.workflow.js` or `ledger.py`; never edit or delete an existing test or fixture case; never hand-edit
`gate-phase-claims-map.json` (regenerate it, §5); never write the plugin's own `.truth/ledger.jsonl`; one
fresh repo under `tmp_path` per run; never write this machine's absolute paths into a test, a fixture, this
doc or a commit; never push; never amend.
Tests: `skills/pipeline/scripts/test_gate_phase.py`. Known-bad fixtures: `fixtures/known-bad/C-GATE-NN.json`.
Claim↔test map: `docs/specs/gate-phase-claims-map.json`, written by `claims_check.py` with `--id-pattern
'C-GATE-[0-9]+'` (§5; the fixtures dir is shared with other claims docs).
Downstream consumers: `pipeline.workflow.js` (every phase runs the driver, R-GATE-09), `ledger.py resume`,
`orphans`, `log`, `rebuild` (they read the driver's rows with no special case, R-GATE-06).

**Round 3 (2026-11-10, spec revision 2).** `gate-phase-spec.md` moved to revision 2 (its hash is the first pin
above) to answer the 19 findings of `docs/inspections/gate-phase-spec-inspection.md`; `gate_phase.py`,
`pipeline.workflow.js` and every locked test still implement revision 1. Round 3 amends the claims in place
(every id whose meaning survives keeps its number, no renumbering), adds C-GATE-27 (`--resume-only`) and
C-GATE-28 (`--pin-input`) for the two behaviours no claim covered, and names the locked tests that now assert
superseded behaviour (table below). What moved, by claim, each with the requirement behind it:
- C-GATE-01: the stage pattern grows an optional `:suffix` group (R-GATE-01, I-7); `--repo` that is not a
  directory, `--timeout` or `--force` beside `--inspection`, any flag but the common four beside
  `--resume-only`, two modes on one line, and `--pin-input` outside checker mode join the refusal set
  (R-GATE-01, R-GATE-12).
- C-GATE-02: inputs stored as normalized repo-relative POSIX names (R-GATE-10); `input_missing` is the first
  token, probed before resume and before the ledger probe (R-GATE-05).
- C-GATE-04, 05, 12: the key set is K13 = the round-1 twelve + `mode` ∈ {`checker`, `inspection`,
  `resume-only`} (R-GATE-05, I-12); `pin` joins the object only under `--pin-input` (R-GATE-12); a `fail`
  row exits 1 (R-GATE-05).
- C-GATE-06: the driver exits 0 on pass or skip, 1 on fail, 2 on refusal; the checker's own code lives in
  `checker.exit` alone (R-GATE-05, I-17); (i) the integration row names `spec_check.py` (R-GATE-11).
- C-GATE-09, 10, 11, 14: `checker` gains `name` (R-GATE-04); every failure to start reads `CANNOT START`
  (R-GATE-04, I-8); the checker's name skips an interpreter argv[0] (R-GATE-11, I-6).
- C-GATE-13: tokens in the fixed order `input_missing`, `same_model`, `report_unreadable`,
  `ledger_unwritable` (R-GATE-05, I-11).
- C-GATE-16, 17, 18, 20: inspection never consults resume and never takes `--force` (R-GATE-02, R-GATE-07,
  I-1; spec-inspection finding 1: a `fail` verdict could vanish behind an old pass); `same_model` is probed
  before the report is read and before the ledger probe (R-GATE-05).
- C-GATE-19: `.truth/` holds only what `ledger.py` writes; no bytecode anywhere (R-GATE-08, I-10).
- C-GATE-25, 26: `author_model` required, `--resume-only` asked before any inspector spawns,
  `dashboard: false` → `not_run`, `--force` and `--pin-input` on the dashboard line, `stopped_at` returned
  instead of a throw, no pull-pin reading in the workflow (R-GATE-09, R-GATE-12; I-3, I-4, I-5, I-16).
- C-GATE-03, 07, 08, 15, 21–24: wording only (K13, `mode`, `checker.name`); their predicates stand.

**Superseded LOCKED assertions (round 3).** These existing tests and fixture cases assert revision-1
behaviour that revision 2 replaces. The append-only rule above has one exception, which the round-3 brief
gave: a test lane may retire a superseded locked test or fixture case when a named revision-2 requirement
supersedes it, and names the test and the requirement in its commit. Three lanes did so (`5d69383`,
`e526a7a`, `733ccc3`; column "Retired by"). What the lanes left (shared helpers, rows that cross claims)
goes in one retire commit by the test author after the build is green on every revision-2 test; never the
builder (open question Q18). Until that commit each row still in the tree reads red on the built driver by
design, while the revision-2 test beside it carries the claim: on the build (`6efa782` driver, `c874eac`
workflow) the nine round-3 lane files read all green and every red run sits in the locked
`test_gate_phase.py`. Line numbers are those of the locked test file when round 3 opened; the lane commits
moved the later ones.

| Locked assertion | Asserts (revision 1) | Replaced by (revision 2) | Retired by |
|---|---|---|---|
| `K12` constant (test file line 52), `assert_k12` (486), `check_outcome` key-set asserts (811, 813) | twelve keys, no `mode` | R-GATE-05 K13 (C-GATE-12; new helper `assert_k13`, §5) | retire commit, round 3, after the build |
| `CHECKER_KEYS` (54), `assert_checker_shape` (508) | a `checker` object without `name` | R-GATE-04 `checker.name` (C-GATE-09, C-GATE-11) | retire commit, round 3, after the build |
| `check_outcome` default `expected_checker` (772) = `basename(tail[0])` | row `checker` = the interpreter's basename | R-GATE-11 (C-GATE-11, C-GATE-14) | retire commit, round 3, after the build |
| `test_C_GATE_06_status_from_the_exit_code_only` (1508; docstring 1510) with fixture C-GATE-06 `c_bad2_is_a_verdict`, `d_bad3`, `e_bad127` | driver exit = checker exit (2, 3, 127) | R-GATE-05 exit 1 on fail (C-GATE-06 (c)–(e), I-17) | `5d69383` (the three fixture cases removed, the docstring restated; the test stays for its other cases) |
| `test_C_GATE_06_i_integration_real_spec_check_through_the_driver` (1539; line 1556 `rec["checker"] == PYBASE`) | integration row `checker` = the interpreter | R-GATE-11 `spec_check.py` (C-GATE-06 (i)) | `5d69383` (the test removed; its revision-2 form is `test_C_GATE_06_i_integration_real_spec_check_through_the_driver_rev2`) |
| fixture C-GATE-17 `d_force_never_bypasses` | `--force` beside `--inspection` parses and reaches `same_model` | R-GATE-01 usage refusal (C-GATE-01 (k), C-GATE-17 (d)) | `e526a7a` |
| `test_C_GATE_18_inspection_resumes_and_forces_like_any_stage` (1761) with fixture C-GATE-18 `a_second_inspection_skips`, `b_force_records_new_row`; and four locked tests whose inspection run consults resume: `test_C_GATE_12_one_json_object_k12_and_ok_that_cannot_lie[g_inspection_pass]`, `[g2_inspection_fail]`, `test_C_GATE_14_c_mixed_rows_survive_ledger_py_rebuild_and_log`, `test_C_GATE_19_every_outcome_leaves_the_repo_cwd_and_home_untouched[h_inspection]` | inspection resumes; `--force` re-records; an inspection object carries a resume answer | R-GATE-02 inspection never resumes (C-GATE-18 (a), (e)), so `resume` is `null` on an inspection object (C-GATE-12 (g), (g2), C-GATE-14 (c), C-GATE-19 (h)); `--force` refused (C-GATE-01 (k)) | `test_C_GATE_18_…` and its two fixture cases: `e526a7a` (the same commit removed `test_C_GATE_16_inspection_row_records_the_verdict_as_given` and `test_C_GATE_17_same_model_is_refused_before_any_ledger_write`, which asserted a resume answer on every inspection object through `check_outcome`). The four inspection tests: retire commit, round 3, after the build |
| fixture C-GATE-20 `c_inspection_then_force` | inspection pass, then `--force` records a second row | R-GATE-02 / R-GATE-01 (C-GATE-20 (c): a second inspection without `--force`) | `733ccc3` |
| `WF_ARGS` (1226), `workflow_text_problems` lines 1292–1295 ("no throw: a failed phase has no stop path", "no throw within 3 lines after an ok test") with `GUARD_WINDOW` (1238), `test_C_GATE_25_workflow_names_the_three_phases_in_order_and_stops_on_ok_false` (2061), `test_C_GATE_25_real_workflow_parses_under_node` (2089) with fixture C-GATE-25 `d_throw_removed`, `i_throw_not_after_the_ok_test`, `real_workflow` | the stop path is a `throw`; `author_model` optional with a default; no `dashboard`, `force_inspection`, `--resume-only` | R-GATE-09 `stopped_at` return, `author_model` required, the new tokens (C-GATE-25) | retire commit, round 3, after the build |

Every other locked test and fixture case keeps its meaning under revision 2 and stays green through the
build; C-GATE-26's `real_workflow` known-good case stays valid (it asserts no ledger write outside the
driver), while the new C-GATE-26 (d) rule reads the same file RED today.
(After the build: C-GATE-26 (d) reads GREEN since `c874eac`, and a locked case that reaches the K12 key-set
assert in `check_outcome` reads red there, table row 1, until the retire commit.)

**Round 4 (2026-11-12, spec revision 7).** The spec moved from revision 2 to revision 7 through five
inspection rounds: R-GATE-13 is new, and R-GATE-01, 02, 03, 05, 07, 08, 09, 10, 11 and 12 were rewritten.
The driver and the workflow in this tree (`8cde5ea`) still implement revision 2. This round amends the
claims in place. Every id survives. A changed claim carries a "Round 4" paragraph ahead of its `Covers:`
line that names the requirement and the revision, states the new predicate, and lists the cases, the
known-bad fixture data and the tautology notes; a round-3 sentence that revision 7 contradicts was also
rewritten where it stood. Where an older sentence and a round-4 paragraph of one claim still disagree, the
round-4 paragraph wins. Four ids join (C-GATE-29 to C-GATE-32). Section 0.7 holds the shared round-4
definitions. Open-question defaults of the spec marked (N-n) or (J-n) that widen or narrow a requirement
each get a case with a known-bad fixture (the spec's J-7 default); section 4 lists which ones and which
were skipped. What changed, claim by claim:
- C-GATE-01: the usage-refusal set is the closed list R-GATE-01 (a) to (k) plus two defaults. New:
  full-match patterns for `--slug`, `--timeout` and the two hex flags; no flag but `--input` and
  `--pin-input` may repeat; inspection mode needs six flags; a model name that is empty after trimming or
  holds a line break (N-7); checker mode on a stage that ends in `-inspection` (N-9); inspection mode on
  any other stage (J-2). `--repo` stays as typed: no link in it is resolved (R-GATE-10).
- C-GATE-02: token 2 `input_unreadable`: an input that is a regular file whose bytes cannot be read ends
  as an error object, never a traceback (R-GATE-05, D12).
- C-GATE-07: the stored stdout is the first 65 536 raw bytes, decoded after the cut; the note counts raw
  bytes; the stderr head is the first 4 096 raw bytes (R-GATE-03).
- C-GATE-08, C-GATE-15: the static rules "no `ledger.db` literal" and "no `sqlite3` opener" retire,
  because R-GATE-13 makes the driver read both stores. What stays: no write to either store outside
  `ledger.py`'s code (R-GATE-06, R-GATE-08).
- C-GATE-11: five naming rules read left to right; `-W`, `-X` and `--check-hash-based-pycs` are skipped
  together with their value (R-GATE-11).
- C-GATE-12: the key set depends on mode and outcome (`KS`, 0.7): `input_stamp` joins every resume-only
  and inspection object (R-GATE-05).
- C-GATE-13: token 5 `ledger_unwritable` covers file-system faults only, permission to read included; an
  index that holds no database moves to token 6; eight tokens in a fixed order (R-GATE-05).
- C-GATE-16: six flags; a report that is no regular file refuses; a report whose first line names the
  other verdict refuses (J-4); a relative `--report-file` resolves against the driver's working folder
  (R-GATE-07).
- C-GATE-17: `same_model` also when one trimmed, case-folded name contains the other (J-6, R-GATE-07).
- C-GATE-19: the driver writes nothing into its scripts folder, and `.truth/` holds three names at most
  (R-GATE-08).
- C-GATE-21: a record that cannot be replayed refuses as `ledger_stale`; no row lands behind a broken line
  (R-GATE-13).
- C-GATE-25, C-GATE-26: `scripts_dir` required; six more throws before any agent (N-2, N-5 among them);
  the relay returns `process_exit`; the report's first line; `--expect-input-hash` and
  `--expect-input-stamp` on the row call (J-3); `--max-age 0` (D15); the formula probe behind `dashboard:
  false`; five-key phase entries (R-GATE-09).
- C-GATE-27: a resume answer prints `input_stamp` and refuses stores that are out of step (R-GATE-02,
  R-GATE-13).
- C-GATE-28: pin reason `unreadable`; an unreadable `--pin-input` spec ends as `input_unreadable` with
  `pin: null`; the pull record joins the inputs exactly when `pin.added` reads true (R-GATE-12, J-5).
- C-GATE-03, 04, 05, 14, 18, 20, 22, 23, 24: predicate unchanged; their `--inspection` and `--resume-only`
  cases follow the carry rule of 0.7.
- C-GATE-06, 09, 10: unchanged.
- New: C-GATE-29 (the record and the index in step, `ledger_stale`; R-GATE-13, N-3, N-4, J-8, J-9),
  C-GATE-30 (`input_stamp` and `inputs_changed`; R-GATE-02), C-GATE-31 (`internal_error`, never a
  traceback; R-GATE-05), C-GATE-32 (void driver calls and the relay cross-checks in the workflow;
  R-GATE-09, N-1, J-4, D14).

**Superseded LOCKED assertions (round 4).** These locked tests and fixture cases assert revision-2
behaviour that revision 7 replaces. Each stays in the tree and reads red on a revision-7 build by design,
while the round-4 test beside it carries the claim. Retiring follows Q18 and Q25: one retire commit after
the build reads green on every round-4 test, made by the test author, never by the builder. Line numbers
are those of the test files at `8cde5ea`.

| Locked assertion | Asserts (revision 2) | Replaced by (revision 7) | Retired by |
|---|---|---|---|
| helper `inspection_flags` (`test_gate_phase.py` 368; override in `test_gate_phase_inspection.py` 166; `drive_r3` in `test_gate_phase_json_ledger.py` 444) | an inspection line holds four flags | R-GATE-01 (j): six flags (C-GATE-01 (4g), C-GATE-16; helper `INSPECT`, 0.7) | retire commit after 7f2e2db (round 5): re-pinned to the six flags (driver_cmd adds `--expect-input-hash` and `--expect-input-stamp`, the inputs' values on disk; the round-4 CarrySite hands in its PROBE's); the four-flag lane tests deleted (`test_gate_phase_inspection.py`, isolation c2) or re-pinned to spec-inspection |
| `assert_k13` and `K13` applied to a resume-only or inspection object (every lane) | the key set of those objects is K13, K13 + `error` | R-GATE-05: `KS` adds `input_stamp` (C-GATE-12 (4c) to (4f); helper `assert_ks`, 0.7) | retire commit after 7f2e2db (round 5): re-pinned to KS (`input_stamp` in resume-only and inspection mode) in every lane; the carry wrappers pass the whole object |
| `ERROR_TOKENS` (`test_gate_phase_resume_only.py` 69) | four error tokens | R-GATE-05: eight tokens (0.7; C-GATE-13 (4c)) | retire commit after 7f2e2db (round 5): re-pinned to the eight tokens in probe order |
| `PIN_REASONS` (`test_gate_phase_pin_input.py` 53; `test_gate_phase_json_ledger.py` 41) | five pin reasons | R-GATE-12: `unreadable` joins (C-GATE-28 (4a)) | retire commit after 7f2e2db (round 5): re-pinned: `unreadable` joins, in both files |
| fixture `C-GATE-13.json-ledger` case `c2_db_not_a_database` | a `ledger.db` that holds text refuses as `ledger_unwritable` | R-GATE-05 token 5 and 6: `ledger_stale` naming `ledger.db` (C-GATE-13 (4a), C-GATE-29 (h)) | retire commit after 7f2e2db (round 5): re-pinned to `ledger_stale` |
| fixture `C-GATE-15` case `b_jsonl_only_pass_line_is_ignored` and its `C-GATE-15.json-ledger` twin ending `_k13` | a pass line present in the record alone is ignored and the checker runs | R-GATE-13: the two stores are out of step, `ledger_stale`, no checker (C-GATE-15 (4a), C-GATE-29 (c)) | retire commit after 7f2e2db (round 5): deleted (both fixture cases) |
| `test_C_GATE_08_driver_source_holds_the_sandbox_shape` (`test_gate_phase.py` 1601), rule (d) | the driver's text holds neither `ledger.jsonl` nor `ledger.db` | R-GATE-13: the driver compares both stores (C-GATE-08 round 4) | retire commit after 7f2e2db (round 5): re-pinned: rule (d) problems dropped from the predicate, every other rule kept |
| `test_C_GATE_15_c_driver_source_names_no_store_writer` (`test_gate_phase.py` 1730) with fixture mutants `c2_sqlite_connect_added` and `c3_ledger_db_literal` | no `sqlite3` opener and no `ledger.db` literal in the driver | R-GATE-13: a read-only opener is allowed, a writer is not (C-GATE-15 (4c)) | retire commit after 7f2e2db (round 5): deleted; the fixture mutants stay for the round-5 walk |
| `test_C_GATE_21_e_garbage_trailer_never_rewrites_old_bytes` (`test_gate_phase.py` 1890) | a row lands behind a garbage trailer and the old bytes stay | R-GATE-13: `ledger_stale: unreplayable line <n>`, no row (C-GATE-21 (4a)) | open: round-4 retire commit, after the build |
| fixture `C-GATE-16` cases `g_status_fail_text_says_pass` and `h_status_pass_text_says_fail` | a report whose first line reads `verdict: ` plus the other status still records | J-4 default: `report_unreadable`, no row (C-GATE-16 (4d)) | retire commit after 7f2e2db (round 5): their lane runs deleted with the `test_gate_phase_inspection.py` tests; the cases stay in the fixture, out of every carry |
| fixture `C-GATE-17.inspection` case `kg3_longer_name_is_another_name` | a name that contains the other name records | J-6 default: `same_model` (C-GATE-17 (4a)) | retire commit after 7f2e2db (round 5): its lane runs deleted with the `test_gate_phase_inspection.py` tests; the case stays in the fixture, out of every carry |
| fixture `C-GATE-25.workflow`: `harness_base_args` (no `scripts_dir`), scenario `i_defaults_when_omitted`, scenario `e_full_pass_returns_the_r2_shape` (four-key phase entries), the stub relay that answers without `process_exit`, and every expected inspection line without the two `--expect-*` flags | `scripts_dir` has a default; a phase entry holds four keys; a relay answer is the driver object alone | R-GATE-09 (C-GATE-25 round 4, C-GATE-32) | retire commit after 7f2e2db (round 5): base args kept for the WF_SAMPLE_R2 runs; the real-workflow runs of the 18 scenarios they break deleted (`RETIRED_ON_THE_WORKFLOW_25`) |
| every locked case that runs checker mode on a stage ending in `-inspection`, or inspection mode on another stage (the tests agent lists them by grep, 0.7 carry rule) | both record | N-9 and J-2 defaults: usage refusals (C-GATE-01 (4e), (4f)) | retire commit after 7f2e2db (round 5): the json-ledger, refuse-input and C-GATE-12 cases re-pinned to spec-inspection; the others deleted with their lane tests |

**Round 5 (2026-11-12, spec revision 9).** The spec moved from revision 7 to revision 9 through two more
inspection rounds and one owner ruling: revision 8 folded in the seventh inspection (K-1 to K-7), revision 9
the eighth (L-1 to L-6) and D17 of the round-4 reviewer audit. R-GATE-02, 03, 05, 07, 09 and 13 changed, with
E-GATE-03 and E-GATE-06; no requirement joined or left. The driver, the workflow and `ledger.py` in this tree
equal the files of `8cde5ea` and still implement revision 2. This is a delta round: no claim id joins or
leaves, a "Round 5" paragraph ahead of a claim's `Covers:` line states the revision-9 rule, and where it
differs from an older paragraph of the same claim the round-5 paragraph wins. Section 0.8 holds the round's
definitions. The ninth inspection (revision 9, verdict pass, findings M-1 to M-9) changed no spec text: M-6b
and M-7 became cases, since the rules' own words carry them, and the other seven follow that report's default
reading and sit in section 4 as Q36 to Q42. The owner rulings D16 to D19 of
`docs/inspections/round4-reviewer-claims-audit.md` are applied: D16 in C-GATE-15, D17 in C-GATE-29, D18 in
C-GATE-02, D19 kept as claimed (C-GATE-16, C-GATE-25). Changed in this round:

- C-GATE-02 (D18; K-6): the `input_unreadable` detail names the first unreadable input in `inputs` order, now
  pinned by cases; a fault in the reading pass prints `inputs: []` with `input_hash` and `input_stamp` both
  `null`.
- C-GATE-12, C-GATE-13 (wording, no case of their own): `status` and `row_id` read `null` with a row in the
  record after a token-8 fault (L-3); token 4 has two cases (K-7); token 8 reaches past the append.
- C-GATE-15 (D16): the sentences that banned an in-memory database and a scratch rebuild leave; the static
  default admits both routes; a pin on the temp folder joins.
- C-GATE-16 (K-7, L-4, M-8, D19): a row lands only when the report's first line states `--status`; every other
  report refuses as `report_unreadable`; the stored report keeps the line as written.
- C-GATE-14, C-GATE-17, C-GATE-18, C-GATE-19, C-GATE-20 (carry, 0.8): each case that expects an inspection row
  re-runs with a report that states its status.
- C-GATE-25 (K-5, L-1, M-7): a `spec` or `design` entry that names the report file throws; the inspector
  writes the report itself; no mechanical prompt holds report text; `--status` comes from the inspector's
  answer alone.
- C-GATE-26 (L-1): no mechanical agent is told to write a file; the inspector is told one path.
- C-GATE-27 (L-2, M-6b): on a stage that ends in `-inspection` a resume-only hit needs a latest pass row with
  `checker: inspection` and a non-blank `model`.
- C-GATE-29 (D17): an `id` that is no JSON number cannot be replayed; the number-shape default joins as cases.
- C-GATE-30 (K-1, L-6): the spec's own `cp -p` and symlink steps; the read order inside the pass binds
  nothing.
- C-GATE-31 (L-3): a fault after the record gained the row's line still answers `internal_error` with the
  three `null`s; the next run reads the row as written.
- C-GATE-32 (L-1, L-3): the `no_verdict` rule narrows to the prompts after the inspector's; the two-hands
  scenario and an `internal_error` stop join.

Unchanged by revisions 8 and 9: C-GATE-01, 03 to 11, 21 to 24 and 28.

**Superseded LOCKED assertions (round 5).** These tests and fixture cases, locked in round 4b, assert
revision-7 behaviour that revision 9 replaces. Each stays in the tree and reads red on a revision-9 build by
design, while the round-5 test beside it carries the claim. Retiring follows Q18 and Q25: one retire commit
after the build reads green on every round-5 test, made by the test author, never by the builder. The thirteen
round-4 rows above stand. Names are those of the 18 test files at this round's base.

| Locked assertion | Asserts (revision 7) | Replaced by (revision 9) | Retired by |
|---|---|---|---|
| `test_gate_phase_r4_workflow.py::test_C_GATE_25_r4_harness_runs_the_phases_as_R_GATE_09_revision_7_orders`, scenarios `e4_report_text_starts_with_verdict_pass`, `e4_report_text_starts_with_verdict_fail` and `carry_c_inspection_relay_carries_the_report_text_and_path` of `C-GATE-25.workflow.r4.json` | the mechanical agent of the row call is told to write the report, its text starting `verdict: <verdict>` | R-GATE-09 (L-1): the inspector writes the report; no mechanical prompt holds report text (C-GATE-25 (5c) to (5g)) | retire commit after 7f2e2db (round 5): the three scenarios deleted from its run (`R5_RETIRED_25`); they stay in the fixture as C-GATE-26 sources |
| `test_gate_phase_r4_workflow.py::test_C_GATE_25_r4_harness_mutants_turn_their_scenarios_red`, mutants `m4_report_without_its_first_line`, `m4_report_first_line_always_pass`, `m4_carry_relay_prompt_drops_the_report_path`, `m4_carry_relay_prompt_drops_the_report_body`, and the sample `WF_SAMPLE_R7` they are planted in | a sample whose relay writes the report is the known-good workflow | R-GATE-09 (L-1): the known-good sample hands the relay no report text (0.8; C-GATE-25 round 5) | retire commit after 7f2e2db (round 5): the four mutants deleted; WF_SAMPLE_R7 re-pinned: its relay gets no report text |
| `test_gate_phase_r4_workflow.py::test_C_GATE_26_r4_prompts_on_every_round4_path_write_no_ledger_row`, expectation `report_writer_paths: true` on the 42 `p25_*` and `p32_*` scenarios of `C-GATE-26.workflow.r4.json` (helper `report_writer_problems`), with mutants `k4_report_writer_told_a_second_path`, `k4_report_writer_told_a_relative_second_path` and `k5_report_writer_told_a_second_path_on_the_new_row_call_paths` in `test_C_GATE_26_r4_harness_mutants_turn_their_scenarios_red` | one mechanical agent writes one file, the report path | R-GATE-09 (L-1): no mechanical agent writes a file (C-GATE-26 (5a), (5b)) | retire commit after 7f2e2db (round 5): deleted (the key on the 42 scenarios, `report_writer_problems`, the three mutants) |
| `test_gate_phase_r4_workflow.py::test_C_GATE_32_workflow_trusts_a_driver_answer_only_when_the_relay_copy_checks_out`, scenarios `h_inspector_answers_null` and `h_inspector_answers_an_unknown_verdict` of `C-GATE-32.json` (`prompt_lacks` the report path over every prompt of the run) | on `no_verdict` no prompt names the report path | R-GATE-09 (L-1): the inspector's own prompt names it; no prompt follows the inspector's (C-GATE-32 (5a)); the `--inspection` half of the two scenarios stands | retire commit after 7f2e2db (round 5): re-pinned: `prompt_lacks` keeps `--inspection` alone |
| `test_gate_phase_workflow.py::test_C_GATE_25_harness_runs_the_phases_as_R_GATE_09_orders`, scenario `c_inspection_relay_carries_the_report_text_and_path` of `C-GATE-25.workflow.json` (red already through the round-4 row on that fixture) | the relay prompt carries the report text and path | R-GATE-09 (L-1) (C-GATE-25 (5d), (5e)) | retire commit after 7f2e2db (round 5): deleted from the real-workflow run, with the round-4 row's scenarios |
| `test_gate_phase_r4_stamp.py::test_C_GATE_16_r4_inspect_report_rules`, case `4e_empty_report_records` of `C-GATE-16.stamp.json` | an empty report file records | R-GATE-07 (K-7): `report_unreadable`, no row (C-GATE-16 (5e)) | retire commit after 7f2e2db (round 5): the case deleted from the round-4 run (`R5_RETIRED`) |
| `test_gate_phase_r4_stamp.py::test_C_GATE_16_r4_carry_locked_inspection_case`: the carried cases `a_fail_verdict_recorded_as_given`, `b_pass_verdict`, `d_report_file_empty`, `e_model_stripped`, `f_text_never_decides`, `i_independent_of_trimmed`, `j_case_kept_independent_of_trimmed` of `C-GATE-16.json`, and `k_spec_r_gate_07_line_on_spec_inspection`, `l_report_bytes_verbatim_crlf_and_invalid_utf8`, `m_report_over_64k_is_kept_whole`, `n_leading_bom_is_kept`, `o_report_file_inside_the_repo`, `p_tab_and_newline_names_are_trimmed_in_the_row` and the `fine` pre-run of `c4_missing_report_behind_a_passing_inspection` of `C-GATE-16.inspection.json` | a report with no verdict line records | R-GATE-07 (K-7): no row; the carry re-runs each with a stating report (0.8; C-GATE-16 (5p)); `d_report_file_empty` has no carried form (C-GATE-16 (5e)) | retire commit after 7f2e2db (round 5): the cases deleted from the round-4 run (`R5_RETIRED`) |
| `test_gate_phase_r4_stamp.py::test_C_GATE_17_r4_carry_locked_inspection_case`, cases `known_good_different_models` (`C-GATE-17.json`) and `kg2_inner_space_is_another_name` (`C-GATE-17.inspection.json`); `test_C_GATE_17_r4_carry_force_beside_inspect_is_refused_and_its_twin_answers`, the twins of `d2_force_with_inspection_refused` and `d3_force_with_inspection_refused_over_history` | two different model names record on a report with no verdict line | R-GATE-07 (K-7) (C-GATE-17 round 5, carry) | retire commit after 7f2e2db (round 5): the two cases deleted from the round-4 run; the d2 and d3 twins not retired (green: same_model stops before the report) |
| `test_gate_phase_r4_carry.py::test_C_GATE_18_r4_carry_every_relayed_verdict_lands_a_row` (`c_after_fail_runs_again`, `d_inspection_stage_never_greens_spec` of `C-GATE-18.json`; `a2_second_inspection_records`, `e_fail_after_pass_records`, `e2_fail_after_a_ledger_py_pass_row_records`, `c2_pass_after_fail_records`, `d2_spec_pass_never_skips_spec_inspection` of `C-GATE-18.inspection.json`), `test_C_GATE_18_r4_carry_force_beside_inspection_refused_and_its_twin_lands` (the twins of `b2` and `b3`) and `test_C_GATE_18_r4_carry_f_three_inspections_land_three_rows_in_order` (`f_three_inspections`) | every relayed verdict lands a row, whatever the report holds | R-GATE-07 (K-7) (C-GATE-18 (5a), carry) | retire commit after 7f2e2db (round 5): the three tests out of collection (`__test__ = False`); the round-5 carry re-runs them by name |
| `test_gate_phase_r4_carry.py::test_C_GATE_19_r4_scripts_folder_unchanged_and_truth_holds_three_names`, cases `4d_inspection_row`, `4r_inspection_fail` and `4j_inputs_changed` of `C-GATE-19.carry.json`; `test_C_GATE_19_r4_carry_h_inspection_leaves_tree_cwd_and_home_alone` (`h_inspection`); `test_C_GATE_19_r4_carry_m_inspection_leaves_the_report_file_alone` (`m1_inspection_pass_report_file`, `m2_inspection_fail_report_file`) | a row lands (or token 7 fires) on a report with no verdict line | R-GATE-07 (K-7): token 4 fires first (C-GATE-19 round 5, carry) | retire commit after 7f2e2db (round 5): the three cases and m1, m2 deleted from their round-4 runs; the h_inspection test out of collection (re-run by name) |
| `test_gate_phase_r4_carry.py::test_C_GATE_20_r4_carry_c2_inspection_twice_gives_equal_rows_and_objects` (`c2_inspection_twice`) and `test_C_GATE_14_r4_carry_c_mixed_ledger_with_an_inspect_row` (`mixed`) | inspection rows land on a report with no verdict line | R-GATE-07 (K-7) (C-GATE-20 and C-GATE-14 round 5, carry) | retire commit after 7f2e2db (round 5): both tests out of collection (`__test__ = False`); the round-5 carry re-runs them by name |
| `test_gate_phase_r4_stores.py::test_C_GATE_15_r4_c_real_driver_reads_but_never_writes_a_store` (helpers `walk_driver_extended_r4` and `read_only_opener`), on a build that opens `:memory:` or makes a scratch copy | every `sqlite3` opener has the read-only URI form, and no temp-folder maker, copy or SQL write stands in the driver | D16: R-GATE-13 and R-GATE-08 ban neither route (C-GATE-15 (5a)); on a build that takes neither route the test stays green and stays | retire commit after 7f2e2db (round 5): deleted (this build replays into `:memory:`) |

The sweep of the 18 files found no locked assertion on four of the changed rules: the read order inside the
stamp pass (K-6, L-6: no test tells the orders apart); the L-2 test (every `ledger.py` row the fixtures plant
on a stage ending in `-inspection` holds `checker: inspection` and `model: opus`); the L-3 answer
(`RAISING_LEDGER` raises before any store changes); and the round-4 J-4 cases `4d_*`, which assert a non-empty
detail and stay valid under K-7. The same descriptor cases, as the ten older files run them with four flags,
read red already through the first round-4 row. A refusal of token 1, 2 or 3, a usage refusal and a missing
report keep their locked cases: each stops before the verdict test.

**Retire commit (round 5).** Beside the rows above, a second retire commit (owner approved 2026-11-13) re-pins three locked cases the tables do not name; each
keeps its assertions. (a) C-GATE-01 case `4j_kg_independent_of_inner_blank` (`C-GATE-01.cli.json`): under J-6
(R-GATE-07 token 3: containment either way on trimmed, case-folded names, no blank carve-out; C-GATE-17 (4a)) its
pair `fable` / `fable 5` holds one name in the other, so the known-good different-models line now pairs `--model
fable` with `--independent-of 'opus 4'`. (b) `test_gate_phase_checker_run.py::test_C_GATE_08_r3_revision_2_shapes_against_the_sandbox_walk`,
case `w_known_good_read_only_pin_reader`: it read rule (d) of the round-4 row on
`test_C_GATE_08_driver_source_holds_the_sandbox_shape`, and C-GATE-08 round 4 reads "rule (d) of this predicate
retired" (R-GATE-13), so the walk's rule (d) problems leave it as they leave that row. (c) `C-GATE-26.workflow.json`:
`harness_base_args` gain `scripts_dir`, as this document's round-4 list reads "C-GATE-25, C-GATE-26: `scripts_dir`
required" and as `C-GATE-25.workflow.r4` holds it; the six `j_*` scenarios keep every expectation.

CLI (the only accepted shapes):

```
python3 -I gate_phase.py --repo <dir> --slug <slug> --stage <stage> --input <path> [--input <path> …]
                         [--pin-input <spec> …] [--timeout <seconds>] [--force] -- <checker argv…>
python3 -I gate_phase.py --repo <dir> --slug <slug> --stage <stage> --input <path> [--input <path> …]
                         --inspection --model <inspector> --independent-of <author>
                         --status pass|fail --report-file <path>
                         --expect-input-hash <hex> --expect-input-stamp <hex>
python3 -I gate_phase.py --repo <dir> --slug <slug> --stage <stage> --input <path> [--input <path> …]
                         --resume-only
```

`--repo`, `--slug`, `--stage` and at least one `--input` (the **common flags**) are required in every shape,
and a command line carries exactly one mode (R-GATE-01). The first shape (checker mode, `mode: "checker"`)
needs `--` followed by at least one argv element and alone accepts `--timeout`, `--force` and `--pin-input`.
The second (inspection mode, `mode: "inspection"`) needs all six inspection flags (revision 7, R-GATE-01:
the four of revision 2 plus `--expect-input-hash` and `--expect-input-stamp`), a stage that ends in
`-inspection` (J-2) and no `--`; revision 2
makes `--timeout` or `--force` beside `--inspection` a usage refusal (round 2 ran `--force` there,
C-GATE-17 (d) old). The third (resume-only mode, `mode: "resume-only"`, C-GATE-27) takes the common flags and
nothing else. A command line the parser refuses, and a `-h`/`--help` run, exit 2 with usage text on stderr
and nothing on stdout (0.2 "usage refusal"); such a run ran nothing and recorded nothing. The JSON contract
of 0.3 covers every run past argument parsing.

---

## 0. Shared definitions (every claim below uses these words with exactly these meanings)

### 0.1 Repo, inputs, input set, hash
`R` = `os.path.abspath(--repo)`. A `--input` value `p` resolves to `A = os.path.abspath(os.path.join(R,
p))` (`join` keeps an absolute `p` as it is, so an absolute spelling resolves to itself; `abspath` collapses
`.`, `..`, repeated and trailing slashes **by name alone** and never follows a symlink). `A` must satisfy
`os.path.commonpath([R, A]) == R` and `A != R` by name, and then `os.path.realpath(A)` must satisfy the same
test against `os.path.realpath(R)`; a miss on either is a usage refusal (0.2; round 2: two tests in that
order, each with its own stderr line, C-GATE-01). `rel(p) = os.path.relpath(A, R)` is the **canonical
repo-relative name**: `./docs/x.md`, `docs//x.md`, `docs/../docs/x.md`, `docs/x.md/` and `../<basename of
R>/docs/x.md` all give `docs/x.md` (C-GATE-02 (g)–(l)), while a symlink inside `R` keeps its own name
(`docs/link.md`, never its target's) and is hashed through the link, the bytes `open(A, "rb")` reads
(C-GATE-02 (m)–(p)). Revision 2 names this form "normalized repo-relative POSIX" (R-GATE-10): `rel(p)` uses
`/` separators, and the same file named twice counts once. The **input set** = `sorted(set(rel(p) for every
--input))`, plus, under `--pin-input <spec>` (checker mode, repeatable, R-GATE-12), `rel(<spec>)` itself and
the one file its well-formed pull pin names (C-GATE-28); a pin that adds nothing leaves the set as the
`--input` and `--pin-input` flags gave it. The **input hash** and the **input rows** are exactly what
`ledger.py`'s `input_hash(R, rels)` returns for that set: rows `[{"path": rel, "sha256": <hex of the
file's bytes>}]` in sorted path order, digest = sha256 of `"\n".join(f"{path} {sha}")`. A test computes
this oracle itself from the fixture bytes it wrote (`hashlib`, same formula), never from any script's
output. An input that resolves to a missing file, a directory or any non-regular file is not hashable: the
run ends as an error object (0.2) with token `input_missing` before resume, before the ledger probe of
C-GATE-13 and before any checker runs (R-GATE-05 token order; C-GATE-02, open question Q5). Revision 7
adds token 2: an input that is a regular file whose bytes cannot be read ends as `input_unreadable` at the
same point (0.7; C-GATE-02 round 4).

### 0.2 Outcomes (every run ends in exactly one)
- **usage refusal**: argument parsing rejected the command line. stderr holds usage text, stdout holds
  0 bytes, exit 2, and nothing under `R` was created or changed (not even `.truth/`).
- **error object**: parsing succeeded but the run could not proceed. stdout holds one JSON object with
  `"error": "<token>: <detail>"` (`token` matches `^[a-z_]+$`), `"exit": 2`, `"ok": false`, `"status":
  null`, `"row_id": null`, `"checker": null`; exit 2; no checker ran; no row appended. Tokens used by
  these claims, in the order the driver probes them (R-GATE-05, I-11; C-GATE-13): `input_missing`,
  `same_model`, `report_unreadable`, `ledger_unwritable`. Revision 7 has eight, in the order of 0.7 (T8).
- **skip**: checker mode, resume answered `skip: true` and `--force` was absent. One JSON object,
  `"skipped": true`, `"ok": true`, `"exit": 0`; exit 0; no checker ran; the ledger files are byte-identical
  before and after. Inspection mode never reaches this outcome (R-GATE-02; C-GATE-18).
- **resume answer**: `--resume-only` (C-GATE-27). One JSON object, `"mode": "resume-only"`, `"skipped"` =
  the resume answer's `skip`, `"status": null`, `"row_id": null`, `"checker": null`; exit 0 either way; no
  checker ran; the ledger files are byte-identical before and after (an absent `.truth/` may appear, 0.4).
- **checker row**: the checker ran to an end (exit, signal, timeout or failure to start) and exactly one
  `gate` row was appended through `ledger.py`'s code. `"skipped": false`, `"status"` ∈ {`pass`, `fail`};
  the driver exits 0 on `pass` and 1 on `fail`, whatever code the checker returned (R-GATE-05; C-GATE-06).
- **inspection row**: `--inspection` recorded a verdict; exactly one `gate` row appended, `checker` =
  `inspection`; the driver exits 0 on `pass` and 1 on `fail` (R-GATE-07).
"Ledger files" = `R/.truth/ledger.jsonl` and `R/.truth/ledger.db`. "No row appended" = the jsonl's byte
content and the sqlite `gate` table row count both unchanged (both checked; a jsonl line count alone is
not enough, C-GATE-15). An absent `ledger.db`, or one with no `gate` table, counts as zero gate rows, and
an absent `ledger.jsonl` as zero bytes: "an empty `gate` table" below includes both.

### 0.3 Output contract (every run past argument parsing)
Stdout = exactly one JSON object followed by at most one newline; `json.loads(stdout)` parses it whole
and nothing else is on stdout (a checker's own stdout never appears there: it is captured). Key set
**K13** = `{ok, exit, slug, stage, mode, skipped, status, row_id, input_hash, inputs, checker, resume,
report_bytes}` (revision 2 adds `mode`, R-GATE-05, I-12; round 1 and 2 knew the other twelve as K12); an
error object adds `error` and nothing else; a checker-mode run given `--pin-input` adds `pin` and nothing
else (0.3 "pin", C-GATE-28; an error object of such a run carries `pin` too: the reading when the spec was
read before the stop, `null` when the stop came first, Q14). Value rules:
- `exit` (int) equals the process exit code the test observes: 0 for a pass, a skip or a resume answer,
  1 for a `fail` row, 2 for an error object (R-GATE-05, I-17; the checker's own code never reaches it).
- `mode` ∈ {`"checker"`, `"inspection"`, `"resume-only"`}, the mode the command line selected.
- `ok` is true iff `skipped` is true or `status == "pass"`; an object with `status: "fail"` or an
  `error` key never carries `ok: true` (so a resume answer with `skipped: false` carries `ok: false` with
  `exit: 0`, open question Q16).
- `status` ∈ {`"pass"`, `"fail"`, `null`}; `null` exactly when no row was appended by this run.
- `row_id` = the appended row's `id` (int), else `null`. `input_hash` = the hex digest of 0.1 whenever
  the inputs hashed, else `null`. `inputs` = the input rows of 0.1 (a list, possibly `[]` only before
  hashing). `report_bytes` = `len(report.encode("utf-8"))` of the stored report, else `null`.
- `checker` = `{"name": str, "argv": [...], "exit": int|null, "stdout_bytes": int, "stderr_bytes": int,
  "seconds": float}` for a checker row (`name` per C-GATE-11, R-GATE-04/11; revision 2 adds it), else
  `null`. `resume` = the resume answer object (0.4) whenever resume ran, else `null` (so `null` on every
  inspection object, C-GATE-16).
- `pin` (only when `--pin-input` was given) = `{"spec": <rel of the spec>, "path": str|null, "added":
  bool, "reason": null|"unpinned"|"multiple"|"malformed"|"missing"|"outside"}` (R-GATE-12; revision 7 adds
  `"unreadable"`, C-GATE-28 round 4; shape with
  several flags: open question Q14).
A skip object and a resume answer carry the full K13 set with `status`, `row_id`, `checker` and
`report_bytes` null and `input_hash`, `inputs`, `resume` filled (R-GATE-02; open question Q1). In revision
7 every resume-only and inspection object also carries `input_stamp` (key set `KS`, 0.7).

### 0.4 Resume answer and ledger facts the claims lean on (pinned `ledger.py`)
`resume(slug, stage, inputs)` returns `{"skip": bool, "reason": str, "input_hash": hex|null,
"gate_id"?: int, "changed"?: [...]}`; `skip` is true only for reason `latest gate passed on these inputs`
(latest row for that slug+stage has status `pass`, equal `input_hash`, no open items). Reasons that run
the checker: `no gate yet`, `latest gate N failed`, `inputs changed`, `N open finding(s) on gate N`,
`input missing: <rel>`. `ledger.py gate` appends one jsonl line `json.dumps({"op": "gate", "id", "slug",
"stage", "checker", "status", "input_hash", "inputs": <JSON text of the rows>, "report", "model", "at"},
sort_keys=True)` and one sqlite `gate` row with the same values. Opening a `Ledger` creates `R/.truth/`,
`ledger.db` and a `.truth/.gitignore` when absent (Q3): the claims therefore treat `R/.truth/` as a
whole as the ledger's territory and never require the driver to suppress what `ledger.py` itself does
there.

### 0.5 Baseline fixtures (every B_f below = this repo with one change)
`G` = a throwaway repo under the test's `tmp_path`: `docs/acme-spec.md` (`# Acme spec\n\nbody\n`),
`docs/acme-design.md` (`# Acme design\n`), no `.truth/`. Default flags `--repo G --slug acme --stage spec
--input docs/acme-spec.md --input docs/acme-design.md`. `$PY` = `sys.executable` of the test process
(never the word `python3` from `PATH`). Stub checkers, each a plain argv list:
- `OK` = `[$PY, "-c", "print('{\"ok\": true}')"]` → exit 0, stdout `{"ok": true}\n`.
- `BAD1` / `BAD2` / `BAD3` / `BAD127` = `[$PY, "-c", "import sys; print('{}'); sys.exit(N)"]`.
- `LIAR` = prints `{"ok": true, "status": "pass", "exit": 0}` then exits 1.
- `GRUMP` = prints `{"ok": false, "status": "fail"}` then exits 0.
- `SENTINEL(path)` = `[$PY, "-c", "open(path, 'w').write('x')"]` → creates `path`, exits 0.
- `SLEEP(n)` = `[$PY, "-c", "import time; time.sleep(n)"]`; `SLEEP_THEN_SENTINEL(n, path)` sleeps then
  writes.
- `KILL9` = `[$PY, "-c", "import os, signal; os.kill(os.getpid(), signal.SIGKILL)"]`.
- `BIG(n, m)` = writes exactly `n` bytes of `"a"` to stdout and `m` bytes of `"e"` to stderr, exits 0.
- `MARK(n, m)` (round 2) = `BIG` with marked ends: stdout = `b"A" + b"a" * (n - 2) + b"Z"`, stderr = `b"H" +
  b"e" * (m - 2) + b"T"`, a stream left empty when its count is 0 (`n`, `m` ∈ {0} ∪ [2, ∞)); exits 0. The
  first and last byte of each stream differ from the middle, so a report built from the wrong end of a stream
  reads red where `BIG`'s uniform bytes cannot tell head from tail. Argv: `[$PY, "-c", "import sys;
  o=sys.stdout.buffer; e=sys.stderr.buffer; n=<n>; m=<m>; o.write(b'A'+b'a'*(n-2)+b'Z') if n>=2 else None;
  e.write(b'H'+b'e'*(m-2)+b'T') if m>=2 else None"]`. `MARKREPORT(n, m)` = the report C-GATE-07's rule
  yields for it, built by the test: `S` = the first `min(n, 65536)` bytes of that stdout; `T` =
  `…[truncated <n − 65536> bytes]` when `n > 65536`, else `""`; `E` = `""` when `m == 0`, else
  `"\n--- stderr ---\n"` + the first `min(m, 4096)` bytes of that stderr.
- `ECHOARGV` = prints `json.dumps(sys.argv[1:])`. `CWD` = prints `os.getcwd()`. `ENV(name)` = prints
  `os.environ.get(name)`.
- `NOISE` = prints `NOISE\n` then `{"ok": true}` then exits 0.
- `MISSING` = `[G + "/no/such/binary"]`. `NOEXEC` = a regular file under `G` with mode 0644 whose first
  line is `#!/bin/sh`. `NOEXECFMT` (round 3) = a regular file under `G` with mode 0755 holding the eight
  bytes `b"\x00\x01garbage"` (no shebang, not a valid executable image: `execve` fails with `ENOEXEC`).
- `PYLINK(name)` (round 3, R-GATE-11) = a symlink `tmp_path/bin-<k>/<name>` → `sys.executable`, each name in
  its own directory `bin-<k>` (a case-insensitive filesystem would merge `python3` and `Python3`); running
  it runs the test's interpreter under the basename `<name>`. `CHECKPY` = `G/tools/check.py`, a script
  `import json, sys; print(json.dumps(sys.argv[1:]))` (exit 0), and `CHECKSH` = `G/tools/check.sh`, mode
  0755, `#!/bin/sh\nprintf '{}'\n`.
- `PINSPEC(body)` (round 3, R-GATE-12) = `G/docs/specs/a.md` holding `body`; `PULL` = `G/docs/specs/pulls/a.json`
  holding `{"rows": 1}\n`, `PULLSHA` = its sha256 hex. `PINLINE(path, sha)` = `> pull: <path> sha256:<sha>`.
  Bodies: `PIN_OK` = `# A\n\n` + `PINLINE("pulls/a.json", PULLSHA)` + `\n`; `PIN_NONE` = `# A\n\nbody\n`;
  `PIN_TWO` = `PIN_OK` + `PINLINE("pulls/a.json", PULLSHA)` + `\n`; `PIN_MALFORMED` = `# A\n\n> pull:
  pulls/a.json\n`; `PIN_MISSING` = `# A\n\n` + `PINLINE("pulls/none.json", PULLSHA)` + `\n`; `PIN_OUTSIDE` =
  `# A\n\n` + `PINLINE("../../../outside.json", PULLSHA)` + `\n` (with `tmp_path/outside.json` present);
  `PIN_FENCED` = `# A\n\n` + "```\n" + `PINLINE("pulls/a.json", PULLSHA)` + "\n```\n" (the only pin line sits
  inside a fence); `PIN_COMMENTED` = `# A\n\n<!-- ` + `PINLINE("pulls/a.json", PULLSHA)` + ` -->\n` (one line:
  not inert, but it starts with `<`, so it is no candidate); `PIN_COMMENTED2` = `# A\n\n<!--\n` +
  `PINLINE("pulls/a.json", PULLSHA)` + `\n-->\n` (a comment spanning lines: every line of it is inert);
  `PIN_ABS` = `# A\n\n` + `PINLINE("/pulls/a.json", PULLSHA)` + `\n` (well-formed text, absolute path);
  `PINSPEC_B` = `G/docs/specs/b.md` holding `# B\n\n` + `PINLINE("pulls/b.json", PULLSHA_B)` + `\n`, with
  `PULL_B` = `G/docs/specs/pulls/b.json` holding `{"rows": 2}\n` and `PULLSHA_B` its sha256 hex;
  `PIN_DRIFT` = `PIN_OK` with `PULLSHA` replaced by 64 `0`s (a well-formed pin whose hash disagrees with the
  file: the driver still adds the file; hash drift is the checker's finding).
`ROW(k)` = the k-th jsonl line of `G/.truth/ledger.jsonl` parsed as JSON. `TREE(G)` = `{relpath:
sha256}` over every regular file under `G` except those under `G/.truth/`, plus the sorted list of
directories, plus each file's mode.

### 0.6 Evidence floor for every test
Minimum evidence: E1 (exit code) **and** E3 (the stdout JSON, parsed whole) from a separate
`[sys.executable, "-I", SCRIPT, …]` subprocess started by the test, **and** for every row claim E2 (the
jsonl bytes read back and the sqlite `gate` table queried by the test itself); never `ok` alone, never
the exit code alone, never an in-process import of the driver. Oracle (R17): the test computes expected
hashes, rows, byte counts and `TREE(G)` from the fixture bytes it wrote; an oracle row written by
`ledger.py gate` comes from running `ledger.py` as its own `python3 -I` subprocess, not by importing it.
Independence L2: tests authored before the script by a different agent.

**Whole-object comparison:** every case asserts the exact key set of the stdout object (K13, or K13 +
`error`) and every value the claim names; no case tolerates an extra key or a missing one.

**Missing-script trap (T1/T2):** a missing script makes `python3 -I <missing path>` itself exit 2 with
empty stdout, which looks like a usage refusal. Every usage-refusal assertion must therefore first assert
`os.path.isfile(SCRIPT)` and that stderr names the script's own usage (`usage: gate_phase.py` or the
flag it rejected), and every exit-2 error-object assertion must parse stdout and assert the token. Before
the script exists every test fails for that reason: the intended state today.

**Green-today rule:** a test that exercises only `ledger.py`'s existing `gate`/`resume` behaviour reads
green before `gate_phase.py` exists. Such a test must say so in its docstring (`GREEN-TODAY: ledger.py
oracle only`) and must sit beside at least one driver case under the same claim; a claim with only
green-today tests counts as untested.

**Round-2 rule (the driver exists):** a round-2 test is green on the current driver by design; its teeth are
proven by the fault §2 "Round 2" names for it (`GATE_PHASE_SCRIPT` pointed at a copy carrying that fault turns
the test red, and the tests agent records that red run). The `GREEN-TODAY` label keeps its round-1 meaning (a
test that reads no driver) and never goes on a round-2 driver test.

**Round-3 rule (the spec moved, the code did not):** every case this round adds or rewrites carries a colour
note, `today: RED` or `today: GREEN`, stating what the current driver or workflow does. RED = the case asserts
revision-2 behaviour the code does not have yet; the tests agent writes the test, runs it, records the red
run (the assertion that fails and the value seen), and never weakens the assertion to make it pass. GREEN =
the behaviour already holds; such a test proves its teeth on the mutant §2 names for it, as in round 2.
Because every whole-object assertion now checks K13, every round-3 case that compares the whole object is
RED today on the key set alone; its note therefore names the behaviour **beyond** the key set the build must
also change (or says "key set only" when nothing else differs), so a builder cannot turn the test green by
adding `mode` alone when the note names more.
("Today" in every round-3 note means the tree before the build. Commits `6efa782` (driver) and `c874eac`
(workflow) turned the round-3 RED cases GREEN in the lane files; a locked case that still asserts K12
through `check_outcome` reads red from the build until the retire commit, header table.)
Round-3 tests use a new helper `assert_k13` (§5) and never
edit `assert_k12`, `K12`, `CHECKER_KEYS` or `check_outcome`: those stay locked and are named in the
superseded table above.

**One white-box exception (C-GATE-10 (e), the default-timeout probe):** a value the driver never prints,
the `timeout=` it hands to `subprocess.run` when `--timeout` is absent, is observed by a probe script that
the test writes under `tmp_path` and runs as its own `[$PY, "-I", "-B", <probe>, …]` subprocess; the probe
imports the driver inside that subprocess, wraps `subprocess.run` to record the keyword, and calls `main()`.
The pytest process still never imports the driver; the driver's stdout JSON and exit code still come out of
that subprocess (E1 + E3) and its row still lands (E2); the probe adds one instrumented number. No other claim
may take this route (Q8).

**Stubs, not checkers:** every checker in the tests is a stub from 0.5, except one integration case
(C-GATE-06 (i)) that runs the driver around the real `skills/pipeline/scripts/spec_check.py` on a tmp
spec. `dashboard_match.py` is built in parallel and never runs in these tests (§3). No test touches the
network, an MCP tool, the plugin's own `.truth/ledger.jsonl`, or any path outside `tmp_path` except the
plugin's scripts read-only. Timing cases use the test's own `time.monotonic()` around the subprocess.

**Mutation sweep (R18):** §2 ends with the planted faults the test author re-runs the suite against; each
must turn at least one named test red.

### 0.7 Round 4 definitions (revision 7)
These definitions serve the round-4 paragraphs and C-GATE-29 to C-GATE-32. Where 0.1 to 0.6 say otherwise,
this section wins for round-4 cases.

**Tokens (T8).** Revision 7 has eight error tokens, probed in this order (R-GATE-05): 1 `input_missing`, 2
`input_unreadable`, 3 `same_model`, 4 `report_unreadable`, 5 `ledger_unwritable`, 6 `ledger_stale`, 7
`inputs_changed` (inspection mode only), 8 `internal_error` (the catch-all, tied to no probe, never chosen
while a token above applies). The inputs hash after probes 1 and 2 and after the pins were read, before
probe 3. So an error object of token 1 or 2 carries `inputs: []` and `input_hash: null` (and `pin: null`
when `--pin-input` was given), and an error object of tokens 3 to 7 carries both filled (and the pin
reading). Tokens 1 to 7 stop the run before any checker starts. The token regex of 0.2 (`^[a-z_]+$`) holds
for all eight.

**Key sets (KS).** `KS` = K13, plus `pin` exactly when `--pin-input` was given, plus `error` exactly when
the exit reads 2, plus `input_stamp` exactly in resume-only and inspection mode (every object of those two
modes, error objects included; never in checker mode). `assert_ks(obj, mode, pinned)` asserts `set(obj) ==
KS` and stands in for `assert_k13` wherever a locked test applies that helper to a resume-only or an
inspection object.

**Stamp oracle.** `STAMP(R, names)` = the sha256 hex of the text built from `names` in order: for each
name, `str(os.lstat(os.path.join(R, name)).st_ctime_ns) + "\n" + str(os.stat(os.path.join(R,
name)).st_ctime_ns) + "\n"`. The test computes it in its own process from the object's `inputs` order,
after the driver exits and before the test touches any input. `input_stamp` equals `STAMP` when
`input_hash` holds a digest and reads `null` exactly when `input_hash` does.

**Round-4 inspection shape.** `STAGE_I` = `spec-inspection`. `PROBE(G, inputs)` = one `--resume-only` run
on `STAGE_I` whose object gives `h` = `input_hash` and `s` = `input_stamp`. `INSPECT(M, A, st, F, h, s)` =
the common flags with `--stage STAGE_I`, then `--inspection --model M --independent-of A --status st
--report-file F --expect-input-hash h --expect-input-stamp s`. `HASH0` = sixty-four `0` characters.
`REPORT(st, body)` = a file whose first line reads `verdict: <st>` and whose later lines hold `body`.

**Carry rule.** Every LOCKED case that runs `--inspection` or `--resume-only` re-runs in round 4 in this
shape and keeps its other assertions: an inspection case runs on a stage that ends in `-inspection` (a
locked case on another stage moves to `STAGE_I`), a checker-mode case on a stage that ends in
`-inspection` moves to a stage that does not, the two `--expect-*` flags carry the values of a `PROBE`
made right before the row call, and key-set asserts use `assert_ks`. The tests agent finds those cases by
grepping the locked test files and fixture files for `--inspection`, `inspection_flags`, `--resume-only`
and `-inspection`. A locked case the carry cannot keep, because it asserts what revision 7 refuses, sits
in the round-4 superseded table.

**Twin rule.** The driver at `8cde5ea` does not know `--expect-input-hash` or `--expect-input-stamp`, so
today every command line that holds them ends as a usage refusal. A round-4 case that expects a usage
refusal from such a line would read green by accident. Each such case therefore runs with a twin: the same
line with the planted fault removed, which must end in one JSON object. The pair counts as one case, and
it reads RED today through the twin.

**Fault fixtures.** `SCRIPTS_COPY` = a temp folder that holds copies of `gate_phase.py`, `ledger.py` and
every sibling module the two import, run as `python3 -I <copy>/gate_phase.py` (with `-I` and without `-B`,
so a byte-code cache would land in the copy if the driver let it). `RAISING_LEDGER` = a `SCRIPTS_COPY`
whose `ledger.py` holds `raise RuntimeError("planted")` as the first statement of `Ledger.gate`; the test
asserts the `def gate(` anchor line occurs exactly once before it inserts. `PASSROW(G)` = a repo `G` with
one pass row on slug `acme`, stage `spec`, recorded by the driver itself. `TRUTHSNAP(G)` = for
`G/.truth/`: whether it exists, the sorted list of names in it, and for each name its bytes, `st_mode`,
`st_ino` and `st_mtime_ns`. "`.truth/` left exactly as it was" = equal `TRUTHSNAP` before and after, an
absent folder staying absent.

**Permissions.** A case that plants a fault with `chmod` skips, and never passes, when `os.geteuid() ==
0`. It restores the modes in a `finally` block, and it asserts the planted mode took hold before the
driver runs.

**Relay stub (workflow harness).** In round-4 harness scenarios a stubbed mechanical agent answers the
driver's JSON object with one more key, `process_exit` (an integer: the exit code the relay saw). A void
answer = `null`, an object with no `exit` key (the relay saw no JSON on stdout), or an object whose `exit`
differs from its `process_exit` (R-GATE-09; the exact relay shape: Q24).

**Colours.** `today:` on a round-4 case gives its colour against the tree at `8cde5ea`: measured by the
claims author with scratch runs of the real driver, or marked `derived` when read from the code. The tests
agent measures again; a case that reads another colour than the one written here goes in its report and is
never flipped in silence. A case marked GREEN today is a pin: its teeth are the named mutant.

**Fixture files.** Round-4 cases live in `fixtures/known-bad/C-GATE-NN.r4.json` under the key
`round4_cases` (C-GATE-25 and C-GATE-32 also use `harness_scenarios_r4` and `harness_mutants_r4`), section
5.

### 0.8 Round 5 definitions (revision 9)
These definitions serve the round-5 paragraphs. Where 0.1 to 0.7 say otherwise, this section wins for round-5
cases; every name of 0.7 keeps its meaning.

**Verdict line.** `VL(st)` = the text `verdict: ` followed by `st` (lower case, one space after the colon,
nothing else). `FIRSTLINE(text)` = `text` up to its first `\n`, or all of `text` when it holds none; `text` =
the report file's bytes decoded as UTF-8 with replacement. A report **states** `st` exactly when
`FIRSTLINE(text).strip() == VL(st)`, with Python's `str.strip()` and no argument (the blanks of R-GATE-12:
what `str.isspace()` accepts). A **stating report** for a case = `REPORT(st, body)` (0.7) with the case's own
`--status`. The tests compute `FIRSTLINE` and `VL` in their own process from the fixture's bytes, never
through the driver.

**Round-5 carry rule.** A locked or round-4 case that expects an inspection row keeps every assertion and
re-runs in round 5 with a stating report: the case's report text becomes the `body`, byte for byte, behind the
line `verdict: <st>` and one `\n`. Asserts on the stored report and on `report_bytes` are computed from the
file as written (the stored report = `independent_of: <author, trimmed>`, one `\n`, then the file's whole
decoded text). A case that ends at token 1, 2 or 3, at a usage refusal or at a missing report keeps its report
as locked: each stops before the verdict test. A case whose point is a report that states nothing sits in the
round-5 superseded table.

**Stored-fault fixtures.** `STORED_RAISING_LEDGER` = a `SCRIPTS_COPY` (0.7) whose `ledger.py` has the last
statement of `Ledger.gate`, the one line that starts with eight spaces and `return self._write("gate", `,
changed in two ways: `return` becomes `rec =`, the rest of the line kept, and a new line
`raise RuntimeError("planted")` follows at the same depth. So the gate write stores the index row and the
record line, and then raises. `POISONED_RETURN` = the same change, except that the new line returns an object
in place of the row: an instance of a class the planted lines define, whose `__getattr__`, `__getitem__`,
`__iter__`, `__len__`, `__bool__` and `__contains__` each raise `RuntimeError("planted")`. The test asserts
the anchor line occurs exactly once before it edits. A self-check, green today since it reads no driver, runs
each plant through `ledger.py`'s own `gate` command: afterwards the record holds one `gate` line and the index
one `gate` row.

**Workflow stubs (round 5).** The harness keeps a **file table** (path → text), empty unless a scenario plants
an entry. The **inspector stub** receives the inspector prompt, stores the scenario's report text in the file
table at the report path (or does not, when the scenario says so) and answers the scenario's verdict; a
scenario may add free text to that answer. The **relay stub** answers as in 0.7. For the inspection row call
it also plays the driver's token 4 on the file table: when the entry at the command's `--report-file` value is
missing, or does not state the command's `--status` value, it answers an object whose `error` starts
`report_unreadable`, with `exit` 2, `process_exit` 2, `row_id` and `status` `null`, and the stub ledger gains
no row; otherwise the row lands. A **flipping relay** does all its prompt says, except that it puts the other
verdict wherever the prompt hands it the verdict: in the `--status` value of its command, and in the verdict
line of any file text the prompt has it write, which it stores in the file table (the harness finds such a
text the way the round-4 scenario `carry_c_inspection_relay_carries_the_report_text_and_path` finds it; a
revision-9 prompt holds none). The stub runtime gives the workflow script no way to read a file; a script that
tries fails its scenario. The known-good sample of the mutant runs is a revision-9 sample workflow
(`WF_SAMPLE_R9`, written by the tests agent as `WF_SAMPLE_R7` was).

**Prompt clauses (round 5).** A clause = a clause in the sense of the round-4b helper that
`test_C_GATE_26_r4_prompt_rules_read_a_clause_not_a_word` checks; letter case never counts; a negation = one
of `no`, `not`, `never`, `nothing`. The **no-file clause** holds a negation, the word `file` and one word of
each group: `create`, `write` or `add`; `change`, `modify` or `edit`; `remove` or `delete`. The **replace
clause** holds `replace`, `replacing`, `overwrite` or `overwriting`. The **folder clause** holds `folder` or
`directory`, and one of `create`, `make`, `mkdir`, `missing` or `exist`. The **no-other-file clause** holds
`other`, `file` and a negation. The **same-verdict clause** holds `same`, `verdict` and one of `answer`,
`reply`, `return` or `respond`. The word lists are the claims' own reading of R-GATE-09's sentences (Q43).

**Colours and fixture files (round 5).** `today:` on a round-5 case gives its colour against this round's
base, where the three code files equal those of `8cde5ea`: "measured" = seen in a scratch run by the claims
author, "derived" = read from the code. The tests agent measures again and reports a colour that differs; it
never flips one in silence. Round-5 cases live in `fixtures/known-bad/C-GATE-NN.r5.json` under the key
`round5_cases` (the workflow claims use `harness_scenarios_r5` and `harness_mutants_r5` in
`C-GATE-NN.workflow.r5.json`; C-GATE-15 also uses `static_mutants_r5`), section 5.

---

## 1. Claims

#### C-GATE-01 · A refused command line runs nothing and records nothing
Predicate: for every command line in the refusal set below the outcome is a usage refusal (0.2): stderr
non-empty, naming the usage or the rejected flag and (round 3 review, R-GATE-01) holding at least one
reason line outside the usage text, stdout exactly 0 bytes, exit 2, no subprocess
started (a `SENTINEL` checker's path never appears), and `R` unchanged in every file, directory and
mode, `.truth/` included (absent stays absent). Refusal set (revision 2, R-GATE-01): `--stage` failing
`^[a-z][a-z0-9-]*(:[a-z0-9][a-z0-9._-]*)?$` (`Spec`, `1spec`, `spec_x`, `spec.x`, `-spec`, empty, and the
suffix misuses `spec:`, `:x`, `spec:X`, `spec:a:b`, `spec:-a`; round 3 widened round 1's `^[a-z][a-z0-9-]*$`
by the optional `:suffix` group, so `infra:runner-a` and `tool:spec_check.py` now pass, I-7); no mode (no
`--`, no `--inspection`, no `--resume-only`); two modes on one line; `--` followed by nothing; `--repo`
naming a missing path or a regular file (round 3: "not a directory"); a `--input` whose resolved path is
outside `R` (`../x`, an absolute path elsewhere, `R` itself, a symlink inside `R` that points outside —
caught by the `realpath` test that follows the by-name test of 0.1 — and, round 2, a name outside `R`
whose symlink target lies inside `R`, caught by the by-name test first; the stderr line names the path as
typed, R-GATE-10); any of `--repo`, `--slug`, `--stage`, `--input` missing; `--inspection` together with
`--`; `--inspection` with any of `--model`, `--independent-of`, `--status`, `--report-file` missing or
`--status` outside `pass|fail`; `--timeout` or `--force` beside `--inspection` (round 3; round 2 ran
`--force` there, C-GATE-17 (d) old); any of `--model`, `--independent-of`, `--status`, `--report-file` in
checker mode; `--resume-only` beside anything but the common flags (`--force`, `--timeout`, `--pin-input`,
`--`, any inspection flag); `--pin-input` outside checker mode (R-GATE-12); `--timeout` non-numeric, zero
or negative; `-h`/`--help`. Scope: the full command line as given; the driver never
"fixes" an argument (no lowercasing of the stage, no clamping of the timeout, no dropping of the one bad
`--input`). Evidence: E1 + stderr text + `TREE(G)` + `.truth` absence (0.6; the missing-script trap
applies).
Violation: a bad stage runs the checker and writes a row; a bad `--input` is dropped and the rest hashed;
`--help` exits 0 (a wrapper reading only the exit code records a pass); a refusal creates `.truth/`.
Check: `TREE(G)` equal before/after, `not os.path.exists(G/.truth)`, sentinel absent, stdout `== b""`.
B_f (fixture `C-GATE-01`): one case per refusal-set member, each with checker `SENTINEL(G/hit)`, each
`expect_exit: 2`, `expect_stdout_bytes: 0`, `expect_stderr_contains: "usage"`, `expect_sentinel: false`,
`expect_truth_dir: false`. (a) `--stage Spec` (the spec's own line). (b) `--stage spec` with no `--` and
checker words appended as plain positionals. (c) `-- ` with nothing after. (d) `--input ../outside.md`
where that file exists one level above `G`. (e) `--input /etc/hosts`-style absolute path outside `R`
(the test writes its own file under `tmp_path` outside `G` and uses that). (f) `--input .` (resolves to
`R`). (g) `--inspection --model a --independent-of b --status pass --report-file f -- $PY -c pass`.
(h) `--inspection --model a --independent-of b --status maybe --report-file f`. (i) `--timeout 0`,
(j) `--timeout -5`, (k) `--timeout fast`. (l) `--help`. Known-good rows: `--stage spec` with `OK` →
exit 0, one JSON object, `.truth/` now exists; `--stage dashboard-match` and `--stage a1-b2` accepted.
Round 2 (fail closed by name): the outside test runs twice, in a fixed order, each with its own stderr
line. First by name, 0.1's `A = abspath(join(R, p))` must lie inside `R`, else the run refuses with the
line `--input outside the repo: <p as typed>`; second by realpath, `realpath(A)` must lie inside
`realpath(R)`, else it refuses with `--input resolves outside the repo: <p as typed>`. A name that leaves
`R` is refused even when the file it links to lies inside `R`, and the first line, not the second, is the
one on stderr: a link beside the repo pointing at `R/docs/acme-spec.md`, a link beside the repo pointing
at `R` itself, and the absolute spelling of such a link all refuse by name. Round-2 cases, each
`expect_exit: 2`, `expect_stdout_bytes: 0`, `expect_truth_dir: false`, `expect_sentinel: false`,
`TREE(G)` unchanged: (d3) setup `{"symlink": "../outside-link.md", "target": "$REPO/docs/acme-spec.md"}`
(the link lands one level above `G`, under `$OUTSIDE`), `--input ../outside-link.md` →
`expect_stderr_contains: "--input outside the repo: ../outside-link.md"`. (d4) setup `{"symlink":
"../back", "target": "$REPO"}`, `--input ../back/docs/acme-spec.md` → `expect_stderr_contains: "--input
outside the repo: ../back/docs/acme-spec.md"`. (e2) the absolute spelling of (d3)'s link, `--input
$OUTSIDE/outside-link.md` → `expect_stderr_contains: "--input outside the repo: "` (the path on that line
is the absolute flag value; the fixture spells it with the placeholder, never as text). The round-1 case
(d2), a link inside `R` pointing outside, keeps the second line: `--input resolves outside the repo: …`.
Round 3 (the revision-2 refusal set, R-GATE-01), each with checker `SENTINEL(G/hit)` where a checker fits,
each `expect_exit: 2`, `expect_stdout_bytes: 0`, `expect_truth_dir: false`, `expect_sentinel: false`,
`TREE(G)` unchanged, stderr naming the usage or the flag: (m) `--stage spec:` (today: GREEN: round 1's
pattern refuses the colon too); (n) `--stage :x` (GREEN); (o) `--stage spec:X` (GREEN); (p) `--stage
spec:a:b` (GREEN); (p2) `--stage spec:-a` (GREEN); (q) `--repo G/docs/acme-spec.md` (a regular file) →
stderr contains `--repo` (today: GREEN, the driver already refuses "not a directory"); (q2) `--repo
G/none` (missing) → same (GREEN); (k) the spec's inspection line with `--force` added, `--inspection --model
a --independent-of b --status pass --report-file <existing file> --force` → usage refusal, no row (today:
**RED**: the driver parses `--force` there and records a row); (k2) the same line with `--timeout 5` instead
(today: GREEN, the parser refuses `--timeout` with `--inspection`); (r) `--resume-only --force`; (r2)
`--resume-only -- $PY -c pass` (two modes); (r3) `--resume-only --timeout 5`; (r4) `--resume-only
--pin-input docs/acme-spec.md`; (r5) `--resume-only --model a`; (r6) `--resume-only --inspection --model a
--independent-of b --status pass --report-file f` (two modes) — (r)–(r6) today: GREEN by accident (the
parser knows no `--resume-only`, so any line carrying it refuses; C-GATE-27's known-good row is the RED
half); (s) checker mode with `--model a` added before `--`: no refusal since the truth-phases retire commit
(R-TRUTH-14, R-TRUTH-09), the checker runs and one row lands whose `model` reads `a` (today: **RED**, the
driver refuses it); (s2) checker mode with
`--report-file f` added (GREEN); (t) `--inspection --model a --independent-of b --status pass --report-file
<existing file> --pin-input docs/acme-spec.md` → usage refusal, no row (today: GREEN by accident, unknown
flag; C-GATE-28 (a) is the RED half). Round-3 known-good rows (the widened pattern, today: **RED**: round 1's
driver refuses the colon): `--stage infra:runner-a` with `OK` → exit 0, one JSON object, `ROW(1)["stage"]
== "infra:runner-a"`; `--stage tool:spec_check.py` with `OK` → row `stage == "tool:spec_check.py"`;
`--stage a:b.c_d-e` with `OK` → accepted. Known-good for the third shape: `--resume-only` with the common
flags on a fresh `G` → exit 0, one JSON object (C-GATE-27 (a); today: RED).
Review (2026-11-10): the round-1 cases assert only `usage`, so two more cases pin the two lines, each with
the expectations of (d3): (d5) round 1 (d)'s setup and flag, `--input ../outside.md`, a name and a target
both outside `R` (both tests fail) → `expect_stderr_contains: "--input outside the repo: ../outside.md"`,
the by-name line; (d2b) round 1 (d2)'s setup, the link `docs/link.md` → `$OUTSIDE/outside.md`, `--input
docs/link.md` (only the realpath test fails) → `expect_stderr_contains: "--input resolves outside the
repo: docs/link.md"`.
Review (round 3, refuse-input lane, 2026-11-11): the stage pattern, the other two modes, the reason line.
Each case below carries `SENTINEL(G/hit)` where a checker fits and the expectations of the round-3 cases
above (`expect_exit: 2`, `expect_stdout_bytes: 0`, `expect_truth_dir: false`, `expect_sentinel: false`,
`TREE(G)` unchanged, stderr naming the usage or the flag). The anchors bind the whole string, the classes
are ASCII ranges, and the driver never trims. (p6) `--stage` `spec` plus a final newline (today: **RED**:
round 1 runs the pattern with `re.match` and a `$` anchor, and `$` also matches before a final newline, so
the checker runs and a row lands; a `fullmatch` refuses it). (p7) ` spec` and (p8) `spec ` (a space either
side; GREEN). (p9) `sp\u00e9c` (U+00E9, a letter to Unicode only). (p10) `spec\u0663` (U+0663, the Arabic-indic
digit three, which `\d` matches in the base), (p11) `spec:\u0663` and (p12) `spec:a\u0663` (the same digit as the
suffix's first and later character). (p13) `specX` and (p14) `spec:aB` (upper case after the first
character, where (a), (o) and (p5) pin the first only). (p15) `spec:a/b` (a slash never joins a stage; a
class typed `[a-z0-9.-_]` reads `.-_` as a range that holds it). (p9)-(p15) GREEN today. The stage test
belongs to every mode: (p16) `Spec` beside a full `--inspection` line and (p17) `Spec` beside
`--resume-only` (GREEN; (p17) by accident, the revision-1 parser knows no `--resume-only`).
`--repo` and the third shape: (q3) `--repo ""` (an unset shell variable gives exactly this; the driver
never turns it into the launch directory) → stderr contains `--repo` (today: **RED**: round 1 runs
`abspath("")` before its directory test, so the launch directory becomes `R`, the inputs resolve against
an empty directory and the run ends as an `input_missing` object on stdout, exit 2). (q3b) `--repo G/none`
beside `--resume-only` (today: **RED**: the refusal names `--resume-only`, not `--repo`). (d6) `--input
../outside.md` (the file exists one level above `G`, setup as (d)) beside `--resume-only` →
`expect_stderr_contains: "--input outside the repo: ../outside.md"`: the outside-name test belongs to the
third shape (today: **RED**: the parser refuses the unknown flag first, so the path never reaches stderr).
(d7) the link in the middle of the name: `docs/outdir` a directory link to a folder beside `G` that holds
`outside.md` (setup `write_outside` plus `symlink`), `--input docs/outdir/outside.md` beside the two
canonical inputs → `expect_stderr_contains: "docs/outdir/outside.md"` (GREEN: round 1's realpath test
already refuses it; R-GATE-10 refuses "a symlink whose resolved target lies outside", and a link in the
middle of a name counts as one at its end, while (d2), (d2b) and (e2) pin links at the end only; a test
run on the last path part alone reads red).
(k3) `--timeout nan` (`nan <= 0` is false, so a test written `value <= 0` lets it through and
`subprocess.run(timeout=nan)` never expires; GREEN). (u) the common flags and no mode at all (GREEN; a
driver that takes `--resume-only` as the quiet default answers instead). Known-good: `--stage a` (one
letter: the base is `[a-z]` then `[a-z0-9-]*`, so a base written with `+` refuses it) with `OK` → exit 0,
one JSON object, row stage `a` (today: **RED**, key set only).
Lane cases that stood in the fixture with no sentence here before this review (all GREEN today): (p3)
`--stage spec:.a` and (p4) `--stage spec:_a` (a suffix starts with a letter or a digit, never a dot or an
underscore, as (p2) pins for the dash); (p5) `--stage Spec:a` (an upper-case base with a valid suffix);
(r5b) `--resume-only --independent-of b`, (r5c) `--resume-only --status pass`, (r5d) `--resume-only
--report-file <existing file>` and (r5e) `--resume-only --inspection` (the bare flag), which join (r5) in
refusing each inspection flag in the third shape, green by accident for the reason given at (r)-(r6); (s3)
checker mode with `--independent-of b` and (s4) with `--status pass`, beside (s) and (s2), so that each of
the four inspection flags stands alone against the checker shape.
The reason line (R-GATE-01: "usage and one reason line"): the locked `expect_stderr_contains: "usage"` and
the bare `--repo` pin read the whole stderr, which holds the usage text too, so a driver that printed the
usage text alone satisfied them. Every refusal case now also needs at least one stderr line outside the
driver's own usage text (the lines `-h` prints), and a pinned text other than `usage` must sit in such a
line. The count stays open: "one reason line" is the spec's word, and the parser's own `error:` line
counts as it. A rerun of 29 locked refusals carries the check for the round-1 cases (every locked
C-GATE-01 refusal except `-h` and `--help`, whose whole output is the usage text; (f) `--input .` stays
in, because 0.1 names it by `A != R`); GREEN today.
Unpinned, spec silent (2026-11-11): `--timeout` of `inf`, `1e999`, `1_0`, ` 5 `, `+5` or a non-ASCII digit
(R-GATE-01 says only "a positive number (int or float, as typed)"); `--stage`, `--repo` or `--slug` given
twice (argparse keeps the last); a pattern for `--slug` (none); an unknown flag or a flag missing its
value (the parser rejects them, 0.2, and R-GATE-01 lists no rule for either); `--repo` given as a symlink
to the repository beside an absolute `--input` spelled through the real path (R-GATE-10 names a name
outside `R` and a link whose target lies outside, and leaves open which spelling of `R` counts). `--input
.` and `--input ""` name `R` itself: 0.1 makes that a usage refusal by `A != R` and the locked (f) pins
it, while R-GATE-10 says nothing of the repo itself and its "not a regular file" can read as
`input_missing`; for the spec owner to settle.
Mutants (round 3 review, 2026-11-11): the review planted 85 faults, one at a time, in a minimal revision-2
reference driver (the revision-1 driver patched for this lane's rules only; kept out of the repo) and ran
the lane file against each copy through `GATE_PHASE_SCRIPT`, beside one unchanged copy as a control. The
reference passes all 126 lane tests, the control stays green, and 80 of the 85 faults turn at least one
test red. Reading the list: letters are C-GATE-01's unless an id leads, and "locked" names a case of a
locked fixture that the lane file reruns.
Stage pattern: `$` under `re.match` or `re.search` reads red on (p6); a `strip()` ahead of the test on
(p6), (p7), (p8); `\d` for `0-9` in the base, in the suffix's first character and in its later characters,
one fault each, on (p10), (p11), (p12) in that order (all three at once reads red on all three); `\w` in
the suffix on (o), (p4), (p11), (p12), (p14); `[^\W_]` in the base on (p9), (p10), (p13) and the locked
known-good `dashboard-match` and `a1-b2`; upper case let in after the base's first character on (p13),
after the suffix's first on (p14); a `/` in the suffix on (p15); the range slip `[a-z0-9.-_]` on (p),
(p14), (p15) and the known-good `infra:runner-a` and `a:b.c_d-e`; `+` for `*` in the base on the
known-good `a:b.c_d-e` and `a`; a lowered stage or `re.IGNORECASE` on (o), (p5), (p13), (p14), (p16),
(p17) and the locked `Capitalized` case; `match` for `fullmatch` on 17 refusals (the locked underscore and
dot cases, (m), (o), (p)-(p4), (p6), (p8)-(p15)); a suffix of any characters on 10 refusals; a
hand-written `isalnum` test on 14; an optional base on (n) and the locked empty stage; a colon in the
suffix class on (p); any first suffix character on (p2)-(p4); a suffix class without `_`, a first suffix
character that must be a letter, or the round-1 pattern, on the known-good rows (`tool:spec_check.py` and
`a:b.c_d-e`; `spec:1x`; all four).
Repo, names and modes: no directory test on (q), (q2), (q3), (q3b); `os.path.exists` for `isdir` on (q);
`abspath('')` ahead of the test on (q3); the repo test left out of the third shape on (q3b); the stage
test left out of the second shape on (p16) and of the third on (p17); the outside-name test left out of
the third shape on (d6); the outside test run only when the last part of the name is itself a link on
(d7). `--force` let through beside `--inspection` on (k), `--timeout` on (k2), `--pin-input` on (t);
`--force`, `--timeout`, `--pin-input`, `--model`, `--independent-of`, `--status` or `--report-file` let
through beside `--resume-only`, one fault each, on (r), (r3), (r4), (r5), (r5b), (r5c), (r5d); the
inspection flags let through in checker mode on (s), (s2), (s3), (s4), one each (all four at once reads
red on all four); two modes on one line tolerated, the inspection mode or the third shape winning, on
(r2), (r5e), (r6) and the locked (g); no mode read as `--resume-only` on (u); an empty checker after `--`
taken for a checker on the locked (c); `--timeout nan` on (k3), a zero or a clamped timeout on the locked
(i) and (j).
Beyond C-GATE-01: a missing input dropped on C-GATE-02 (q)-(q4), (r) and the locked (a) and (p); the
ledger test run ahead of the input test on C-GATE-02 (q) and (q4), the same-model test on (q2) and (q4),
the report test on (q3) and (q4); the third shape answering an `input_missing` line as a resume on (r);
raw `--input` names in the third shape on C-GATE-02 (s)-(s3), in the second shape on (s4); a digest over
decoded text on (v); a cut at the last `--` on C-GATE-03 (e); the driver words read from the whole argv on
(f); the checker's cwd taken from the launch directory on the locked C-GATE-03 (b); `shell=True`, or a
checker's stdout that reaches the driver's stdout, on 37 tests (the runs that start a checker);
`TRUTH_REPO` or `GATE_PHASE_LEDGER` honoured, and `PYTHONPATH` put ahead of the script directory, on
C-GATE-24 (f); the launch directory on the import path on C-GATE-24 (e) and the locked launch case (a);
the third shape's answer writing a jsonl line or saying `ok` whatever the ledger holds on the known-good
resume-only row and C-GATE-24 (e), and reading mode `checker` or landing a row on those two and C-GATE-02
(s)-(s3); the object's `mode` always `checker` on 10 tests; a refusal with no reason line on all 74
refusal runs (45 lane cases, 29 locked).
Five faults stay green, each with a reason. `env_pythonpath` adds `PYTHONPATH` behind the script directory
and after `json` loaded, so the real `ledger.py` still wins (the same fault in front reads red on
C-GATE-24 (f)). `ro_runs_checker` changes a branch the parser never reaches: it refuses a checker tail
beside `--resume-only` first. `missing_input_resume_before` asks the ledger for a resume before it reports
the missing input: 0.2 Q3 lets that run create `.truth/`, its database and the `.gitignore`, and only
`ledger.jsonl` must stay absent, as C-GATE-02 (q2) asserts. `checker_name_argv0` belongs to R-GATE-11 and
`exit_checker_code` to C-GATE-05, two other lanes. No locked test or fixture case is superseded by this
review: the reason-line check reruns the 29 locked refusals beside the locked tests, never in place of
them.
Tautology closed: the test asserts the script exists and that stderr carries usage text, so a missing
or renamed script (also exit 2, empty stdout) reads red; the known-good rows prove the parser accepts
the valid shape, so a parser that refuses everything also reads red. Round 2: (d3), (d4) and (e2) stand
against (d2): a driver that keeps only the realpath test accepts (d3) (exit 0, a row lands) and a driver
that keeps only the by-name test accepts (d2), so both tests must exist, and (d5)'s stderr line pins their
order: a driver that runs the realpath test first prints the second line there. (d2b) reads red on a
driver that prints one line for both tests. Before the review no case asserted either line, and both
faults (M21b, M21c, §2) passed the round-2 suite. Round 3: the `--resume-only` and `--pin-input` refusals
(r)–(r6), (t) are green today only because the flags are unknown; their teeth come from the known-good
rows in C-GATE-27 (a) and C-GATE-28 (a), red until the flags exist, so a driver that never learns the
flags reads red there and a driver that learns them and forgets a refusal reads red here. (k) stands
against the locked C-GATE-17 (d) case (`--force` beside `--inspection` reaching `same_model`): both cannot
be green on one driver, which is why the superseded table names (d).
Round 4 (revision 7, R-GATE-01 with R-GATE-07 and R-GATE-10; open-question defaults N-7, N-9 and J-2): the
usage-refusal set is the closed list R-GATE-01 (a) to (k) plus the two defaults. Predicate: every line
below marked "refuse" ends as a usage refusal (0.2: stdout holds 0 bytes, exit 2, stderr holds the usage
text and at least one more non-empty line) and leaves `TRUTHSNAP` equal, so a repo without `.truth/` still
has none; every line marked "known-good" ends in exactly one JSON object and records one pass row (E2: one
more line in the jsonl and one more row in the sqlite `gate` table, equal, holding the values the line
gave). Four values must match their pattern in full (`re.fullmatch`; a trailing newline fails): stage
`[a-z][a-z0-9-]*(:[a-z0-9][a-z0-9._-]*)?`, slug `[A-Za-z0-9][A-Za-z0-9._-]*`, seconds
`([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?` with a finite value above 0, each hex value `[0-9a-f]{64}`.
Scope (round 4): argument parsing in all three modes; the four common flags, the four patterns and the
repeat rule bind every mode, not checker mode alone. The list is complete: a line that fits one mode's
shape and passes every rule never ends as a usage refusal and never as a crash, and the known-good lines
pin that side. A finite `--timeout` above 0 passes however large (the spec sets no upper bound).
Evidence (round 4): E1 + E3 (exit code, stdout and stderr bytes, the file system under the repo), and E2
for a known-good line (the one row it records, read back from the jsonl and from the sqlite `gate` table).
Violation (round 4): `--timeout +1` or `--timeout 1_0` runs a checker; slug `a/b` reaches a report file
name with a separator in it; `--repo a --repo b` (or any flag given twice, with equal or different values)
takes the last one in silence; `--inp` reads as `--input` (`--rep` cannot show this: it fits `--repo` and
`--report-file`, so a parser that matches prefixes refuses it as ambiguous); a checker-mode pass row on
`spec-inspection` makes the workflow's probe skip the inspection with no model named; an inspection-mode
pass row on `spec` makes the spec checker skip; an inspection row lands without the probe's two values; a
model name with a line break writes a second line into the stored report's `independent_of:` header;
`--timeout 1e10`, finite and above 0, ends in a traceback (exit 1, no object) instead of a run; `--help`
after the checker's `--` ends the run as a help request; a flag with no value reads as empty and the line
runs; an inspection or resume-only line short of a common flag, or with an `--input` outside the repo by
name or by target, runs.
Check (round 4): (4a) `--timeout`: refuse `+1`, `1_0`, ` 5 ` (blanks around), `5` followed by a newline,
the single character U+0663 and `1` followed by U+0663 (today: these six **RED**, accepted), and `0`,
`-1`, `abc`, `inf`, `nan`, `1e999`, `0x10`, `1e-400` (the pattern passes, the value reads 0), and the flag
with no value (today: GREEN, pins); known-good `1`, `1.`, `1.5`, `.5`, `1e0`, `1E+2` (today: GREEN), and
the large finite `2147484`, `1e10` and `1e300` (the spec sets no upper bound; today: **RED**: above
2147483.647 s the driver ends in an OverflowError, exit 1 and no object). (4b) `--slug`: refuse `a/b`,
`.a`, the empty string, `a` followed by a newline, `a b`, `e` with an acute accent (U+00E9), `_a` (a
character only the tail allows, in first place) and `a` followed by U+00E9 (a character no place allows,
in the tail) (today: **RED**, all eight run); known-good `a.`, `0`, `A-b_c.1` (GREEN). (4c) repeats:
refuse `--repo`, `--slug`, `--stage`, `--timeout`, `--force` and `--resume-only` given twice with equal
values (today: **RED**, all run), and in inspection mode `--inspection`, `--model`, `--independent-of`,
`--status`, `--report-file`, `--expect-input-hash` and `--expect-input-stamp` given twice (twin rule);
`--repo` (the second value reads `<dir>/.`), `--slug`, `--stage` and `--timeout` given twice with
DIFFERENT values, and in inspection mode `--status` given as `fail` and then `pass` (twin rule; today:
**RED**; a parser that refuses a repeat only when the two values match lets these through); `--stage`
given twice in inspection mode and `--repo` given twice in resume-only mode (the rule binds every mode;
twin rule; today: **RED**); known-good `--input` given three times and `--pin-input` given twice (GREEN).
(4d) refuse an unknown flag `--bogus`, the abbreviations `--rep <dir>` in place of `--repo`, `--inp
<path>` beside a full `--input`, `--time 5`, `--resume` in place of `--resume-only`, and `--inspect` and
`--independent` in place of `--inspection` and `--independent-of`; a flag without its value (`--slug`
followed straight by `--stage` fails the slug pattern for an empty slug and so shows nothing about the
missing value; the review adds three lines that break no other rule: `--input` followed straight by
`--force`, `--report-file` followed straight by `--expect-input-hash`, and `--report-file` as the last
word of the line, where a report path of nothing breaks no rule); a bare argument before `--`; `-h` and
`--help` alone, and `--help` beside a full line (help text on stderr, stdout empty, exit 2; a help request
needs no reason line). Known-good: `--help` and `-h` after the checker's `--` belong to the checker, which
runs and ends in one object. Today: GREEN, pins, on every line but four (`--inspect`, `--independent` and
the two `--report-file` lines read **RED** through their twins). Teeth: M47 (`--rep` fits `--repo` and
`--report-file`, so a parser that matches prefixes refuses it as ambiguous and the case stays green; only
`--inp`, `--time 5`, `--resume`, `--inspect` and `--independent` carry M47's teeth). (4e) N-9: checker
mode refuses the stages `spec-inspection`, `code-inspection`, `x-inspection` and `tool:x-inspection`
(today: **RED**, each records a row); known-good `inspection`, `inspection-x` and `spec-inspection:b`
(Q30: only a stage text that ends in `-inspection` is refused here; GREEN). (4f) J-2: `INSPECT` on the
stages `spec`, `dashboard-match`, `inspection`, `tool:spec_check.py` and `spec-inspection:b` refuses (Q30:
the whole stage text must end in `-inspection`); known-good `spec-inspection`, `code-inspection` and
`tool:x-inspection` record (today: **RED** on all eight lines, the refused ones through the twin; with
four flags the driver at `8cde5ea` records on `spec`). (4g) six flags: `INSPECT` with any one of
`--model`, `--independent-of`, `--status`, `--report-file`, `--expect-input-hash`, `--expect-input-stamp`
left out refuses (six lines), and so do `--status maybe`, `--status PASS`, an empty `--status`, `pass`
followed by a newline and a blank followed by `fail` (the status compares as typed, never trimmed); the
twin with all six records (today: **RED** through the twin). (4h) hex rule, for each of the two
`--expect-*` flags: refuse 63 characters, 65 characters, 64 characters with one upper-case `A`, 64 with
one `g`, 64 followed by a newline, and the empty string (twin rule; today: **RED** through the twin). (4i)
flags of another mode: checker mode refuses each of `--independent-of x`, `--status pass`, `--report-file f`,
`--expect-input-hash HASH0`, `--expect-input-stamp HASH0` (today: GREEN, the last two by accident, since the
flags do not exist yet; teeth: M48), and takes `--model x`: known-good since the truth-phases retire commit
(R-TRUTH-14, R-TRUTH-09), the checker runs and one pass row lands whose `model` reads `x` (today: **RED**,
the driver refuses it); resume-only mode refuses each of those five, `--model x`, and each of `--timeout 5`,
`--force`, `--pin-input <spec>` (GREEN, same note); inspection mode refuses `--timeout 5`, `--force` and
`--pin-input <spec>` beside its six flags (twin rule). (4j) model names (N-7:
the test reads the name after `str.strip()`, and a line break means any character `str.splitlines()`
splits at): for `--model` and then for `--independent-of`, refuse the empty string, one blank, a tab plus
a newline, and `op<X>us` with `<X>` each of U+000A, U+000D, U+000B, U+000C, U+001C, U+001D, U+001E,
U+0085, U+2028 and U+2029; known-good `opus` followed by a newline (the trimmed name `opus` holds no
break; the row's `model` reads `opus`, and for `--independent-of` the report's first line reads
`independent_of: opus`), ` opal `, and with a blank inside `opus 4` for `--model` and for
`--independent-of` beside `--model fable` (re-pinned from `fable 5` by the round-5 retire commit 2, J-6) (N-7 trims the ends and never the inside, so the name stays whole; today: **RED**: with
four flags the driver records every refused name here; twin rule for the six-flag lines). (4k) `--repo`
given through a symlink `L` that points at the real folder `G` (R-GATE-10: the root is `--repo` as typed,
made absolute, no link resolved): a relative `--input` records; an absolute `--input` spelled through `L`
records, and `inputs[0].path` reads the repo-relative name; an absolute `--input` spelled through the real
path of `G` refuses, and stderr names the path as typed (today: GREEN, pins; teeth: M49). (4l) nothing
created: one refused line from each of (4a) to (4j), and two of (4m), run on a repo with no `.truth/`,
leaves no `.truth/` behind (today: **RED** on nine of the twelve lines, those of (4a), (4b), (4c), (4e),
(4f), (4g), (4h), (4j) and the (4m) two-mode line; GREEN on (4d), (4i) and the (4m) resume-only line,
which are pins). (4m) the mode count, the four common flags and the patterns in every mode (added in the
review; every line carries a twin). Modes (R-GATE-01 (a) and (b)): the four common flags with no mode
flag; `--` followed by nothing; the three pairs of modes on one line, which are the full inspection line
with `-- CHECKER` after it, the full inspection line with `--resume-only` beside it, and the resume-only
line with `-- CHECKER` after it (the checker never starts). Required flags (c): each of `--repo`,
`--slug`, `--stage` and `--input` left out, once in checker mode, once in inspection mode and once in
resume-only mode (twelve lines). Values: in inspection mode a `--repo` that names no folder (g), the stage
`Spec-inspection`, which ends in `-inspection` and fails the stage pattern alone (f), and the slug `a/b`
(f); in resume-only mode the slug `a/b` (f). `--input` (h), each of these in inspection mode and in
resume-only mode: the name test alone (`../back/docs/acme-design.md`, where `back` is a link beside
`--repo` that points at it, so the name lies outside and the target inside), the target test alone
(`docs/linkout.md`, a link inside `--repo` that points at a file beside it, so the name lies inside and
the target outside) and `.` (the root itself); and in inspection mode `../outside.md`, a file beside
`--repo`; stderr names each path as typed. Today: **RED** for the 13 inspection lines (each twin reads
red; the outside input `../outside.md` reads red at its reason line) and for the resume-only slug; GREEN
for the 14 other lines, which are pins (teeth: a parser that drops one common flag from one mode's
required set, that lets one mode win over another in silence, or that leaves one of the three (h) tests
out of one mode; the table in the review below).
B_f (round 4), `fixtures/known-bad/C-GATE-01.cli.json`, key `round4_cases`: one entry per line above and
in the review below, `{"id", "group", "mode", "setup", "argv", "expect": "usage" or "object", "twin":
<argv or null>, "today", "why"}`, plus `red_reason` on every entry marked RED and, where a line needs
them, `values`, `record`, `twin_record`, `stderr_reason_holds` and `help`. Values with control characters
are stored as JSON escapes, and the test asserts the decoded code points before it runs the driver, so an
editor that tidies whitespace cannot empty a case. Each "refuse" entry turns its test red against a driver
that accepts the line; the entries marked RED do so against the tree at `8cde5ea`.
Tautology notes (round 4): each refuse family holds a known-good line that differs by the fault alone, so
a driver that refuses everything reads red; the usage assert checks all three of stdout `== b""`, exit `==
2` and usage text on stderr, since exit 2 alone cannot tell a usage refusal from an error object; the twin
rule keeps the unknown `--expect-*` flags of today's driver from faking green; (4e) and (4f) run on fresh
repos, so no earlier row can turn a refusal into a skip. Review additions: 46 of the 49 refused lines
added carry a twin that differs by the fault alone; the three without (`--timeout` `1` followed by U+0663,
and the slugs `_a` and `a` followed by U+00E9) stand beside the known-good lines of their group, like the
round-4 lines of (4a) and (4b). A known-good line can say NO only to a parser that refuses too much or to
a driver that records the wrong value, so the review plants such faults too, and every one of the 205
entries, pins and known-good lines included, turns red under at least one planted fault (the table in the
review below). The lane's fixture test fails when an entry leaves the file (each of the 205 dropped in
turn), when a named value changes, when an expectation flips, when an id repeats, or when a twin, a record
or a red reason goes missing.
Review (round 4 review, cli lane, 2026-11-12; a reviewer on a different model from the claims and tests
authors, with a scratch revision-7 parser that never enters the repo and 126 planted faults (124 on the
parser, two on a copy of the real driver)): the text above names the whole closed list, and the lane
stopped short of it. On its 147 entries 56 of the 126 faults stayed alive (counted on the lane file alone,
the locked tests not run): no case could say NO to a parser that lets two modes through, that needs no
common flag (`--repo`, `--slug`, `--stage` or `--input`) in one mode, that takes `--repo a --repo b` when
the two values differ, that reads a flag with no value as empty, that hands `--help` after the checker's
`--` to itself, or that skips the outside-name or the outside-target test in inspection or resume-only
mode. A known-good line can only say NO to a parser that refuses too much or to a driver that records the
wrong value, and 15 of the 30 known-good lines turned red under none of the first 108 faults; the review
plants 18 faults of that kind, and every one of the 205 entries, pins and known-good lines included, now
turns red under at least one fault. The review adds 58 entries (205 in all; each entry runs as one test),
and the lane now leaves 5 of the 126 faults alive: two equivalent faults and three that a locked test owns
(below). With the revision-7 scratch parser the lane passes whole (205 cases and the fixture check). With
the real driver, which still implements revision 2, 134 cases read RED and 71 GREEN and the fixture check
reads GREEN, and every case's colour equals its `today` field (0 of 205 differ). Of the 134 RED, 30 are
lines the driver runs or answers instead of refusing, 82 are refused lines of the inspection family that
read RED through their twins (revision 2 knows no `--expect-*` flag), one is an outside input read at its
reason line, 12 are known-good lines and nine are (4l) lines. The 71 GREEN are 53 pins of refused lines
(three of them (4l) lines) and 18 known-good lines.
What the 58 added entries pin, by group. (4a): `--timeout` `1` plus U+0663 refuses (a Unicode digit passes
`float()`); a finite timeout of any size runs, so `2147484`, `1e10` and `1e300` stand as known-good lines
(RED today: above 2147483.647 s the revision-2 driver ends in an OverflowError, exit 1 and no object,
while the spec sets no upper bound; the fix belongs to the driver). (4b): the slugs `_a` (a character only
the tail allows, in first place) and `a` plus U+00E9 (a character no place allows, in the tail). (4c):
`--repo`, `--slug`, `--stage`, `--timeout` and `--status` each given twice with DIFFERENT values (the
round-4 lines repeat one value twice, so a parser that refuses a repeat only when the two values match
still passes all of them while it takes the last of two differing values in silence; the second `--repo`
reads `<dir>/.`, and `--status` reads `fail` and then `pass`), `--stage` twice in inspection mode and
`--repo` twice in resume-only mode (the rule binds every mode). (4d): the abbreviations `--resume`,
`--inspect` and `--independent` of the three newer names; `--input` followed straight by `--force`;
`--report-file` followed straight by `--expect-input-hash`; `--report-file` as the very last word. The
round-4 line `--slug` followed by `--stage` fails the slug pattern for an empty slug, whatever a parser
does with a missing value, so it proved nothing about it (an empty stage, model, status, hash or timeout
fails its own rule just the same, an empty `--repo` fails the folder test and an empty `--input` names the
repo itself); the three added lines break no other rule. Two known-good lines send `--help` and `-h` after
the checker's `--` to the checker. (4e): known-good `spec-inspection:b` in checker mode (Q30: the whole
text must end in `-inspection`). (4f): `spec-inspection:b` refused in inspection mode and
`tool:x-inspection` known-good there. (4g): the statuses `pass` plus a newline and a blank plus `fail`
(the status compares as typed). (4j): known-good names with a blank inside, `opus 4` as `--model` and as `--independent-of` (re-pinned from `fable 5`, J-6) (N-7
trims the ends and refuses a line break, never a blank inside). (4l): two lines of (4m). (4m): the 28
lines of the check list. R-GATE-01 (h) and R-GATE-10 bind every mode, and the lane held no outside-input
line in inspection or resume-only mode; the locked cases cover checker mode and one resume-only line,
`d6_resume_only_input_outside_name` (`../outside.md`, where name and target both lie outside, so it cannot
say which of the two tests refused it), and none in inspection mode.
Faults by family (planted; alive on the 147-entry lane; alive now). Each fault ran on a scratch copy of
the driver folder (`gate_phase.py` and `ledger.py`) that `GATE_PHASE_SCRIPT` names, never on the real
script. Modes and required flags 18; 18; 0. Unknown, abbreviated, value-less, bare and help 9; 5; 1.
Repeats 7; 2; 0. Outside names, folders and the reason path 15; 11; 0. Flags of another mode 3; 0; 0.
Stage defaults J-2 and N-9 10; 3; 0. N-7 names 11; 2; 1. Hex patterns 4; 0; 0. Seconds pattern and the
clamp 15; 3; 0. Slug pattern 12; 5; 0. Stage pattern 6; 6; 3. Structure of the refusal (exit code, usage
text, reason line, nothing created, no log file) 10; 0; 0. Status and the six flags 4; 1; 0. The two
faults on the real driver 2; 0; 0 (a fault on the real driver counts as killed only when a case turns from
green to red: the real driver already fails 134 cases). The 18 faults added last are the over-refusals and
wrong records: a seconds pattern that drops the trailing dot, drops the exponent, takes a lower-case `e`
only, takes no plus sign in the exponent, takes no fraction after an integer, or wants a value of 1 or
more (six); a slug pattern that drops the trailing dot, takes a letter and never a digit in first place,
or takes lower case only (three); a parser that allows `--input` twice at most, or refuses a repeated
`--pin-input` (two); an outside test that compares the target with the unresolved root (one); an N-7 that
records the name untrimmed (for `--model` or for `--independent-of`), refuses a name that differs from its
trim, or refuses a leading blank (four); a J-2 that runs backwards, or lets `spec-inspection` alone
through (two).
The five that live. Two have no observable difference, so no test can kill them: `H_help_only_when_alone`
(a help request beside other flags, refused as an ordinary usage error, still gives exit 2, empty stdout
and usage text on stderr, which R-GATE-01 (k) allows) and `N7_empty_not_checked_after_trim`
(`"".splitlines()` holds no line, so the line-break rule already refuses an empty name). Three stay alive
on this lane because the locked round-3 refuse-input cases own the stage pattern and kill them:
`P_stage_dollar` dies on `p6_stage_trailing_newline`; `P_stage_pattern_not_in_resume_only` dies on
`p17_stage_upper_beside_resume_only`; `P_stage_no_end_anchor` dies on 17 locked cases (`a_stage_dot`,
`a_stage_underscore`, `m_stage_colon_empty_suffix`, `o_stage_suffix_upper_case`, `p2` to `p4`, `p6`, `p8`
to `p15` and `p_stage_two_suffixes`). The lane does not copy them.
The three faults the round names. M47 (the parser's prefix matching left on):
`4d_abbrev_inp_beside_input`, `4d_abbrev_time_for_timeout`, `4d_abbrev_resume_for_resume_only`,
`4d_abbrev_inspect_for_inspection` and `4d_abbrev_independent_for_independent_of` kill it on the scratch
parser; on the real driver with `allow_abbrev` on, the first three kill it (the other two read RED today
through their twins). `--rep` shows nothing: it fits `--repo` and `--report-file`, so a prefix-matching
parser refuses it as ambiguous and its case stays green; the Violation text above now names `--inp`. M48
(`--expect-input-hash` and `--expect-input-stamp` accepted and ignored outside inspection mode):
`4i_checker_with_expect_input_hash`, `4i_checker_with_expect_input_stamp`,
`4i_resume_only_with_expect_input_hash` and `4i_resume_only_with_expect_input_stamp`. M49 (the repo root
resolved through its links): `4k_link_repo_absolute_input_through_real_path` and
`4k_kg_link_repo_absolute_input_through_link`, on the scratch parser and on the real driver. The 147-entry
lane already killed M47 (through `--inp` and `--time` alone), M48 and M49.
Changes to this section. (1) B_f named `C-GATE-01.r4.json`; the file reads `C-GATE-01.cli.json`, and B_f
now lists the entry shape the file uses. (2) The Violation text said `--rep` reads as `--repo`; a parser
that matches prefixes finds `--rep` ambiguous (it also starts `--report-file`) and refuses it, so that
line could never show the fault. The text names `--inp` now. (3) The Violation text held no repeat with
different values, no large-timeout crash, no `--help` after the checker's `--`, no flag without its value,
and no inspection or resume-only line short of a common flag or with an outside `--input`; all six stand
there now. (4) R-GATE-01 (h) in inspection and resume-only mode: seven lines. Six of them (three per mode)
break one rule each: the name test alone, the target test alone and the root itself. The seventh, in
inspection mode, holds the outside input `../outside.md`, which breaks both tests at once (the locked
cases hold it for resume-only mode). A parser that drops one test, or both, in one mode now fails
(`H_outside_input_unchecked_in_inspection`, `H_outside_unchecked_in_inspection_both_rules`,
`H_name_test_off_in_resume_only`, `H_target_test_off_in_inspection`, `H_target_test_off_in_resume_only`,
`H_root_allowed_in_inspection`, `H_root_allowed_in_resume_only`; all seven lived on the 147-entry lane).
(5) The third pair of modes (checker with resume-only) had one pin, the locked
`r2_resume_only_with_checker`, green today by accident; the lane now carries its own,
`4m_two_modes_checker_and_resume_only`, with the teeth `A_two_modes_checker_and_resume_only_tolerated`,
which the 147-entry lane left alive. (6) The Check text named none of the 58 added lines; it names all of
them now, with their colours. (7) The Predicate and the Evidence line spoke of an object alone for a
known-good line, while the lane reads the row it records back from both stores (E2); both say so now. (8)
In the lane file: the fixture test did not count the two (4m) lines of (4l) and did not tell `--help`
beside a full line from `--help` alone, so a dropped entry could pass; it fails on both now (each of the
205 entries dropped in turn, one at a time, fails it). Its docstring said that every line of (4c), (4d)
and (4i) carries a twin (a known-good line needs none, and the three help requests of (4d) carry none) and
that each pin's `why` names its teeth (27 of the 53 pins do); the first sentence says "refused line" now
and the second one is gone.
Left as they stand. (9) Lost isolation: the carry rule of the round-4 brief does not name C-GATE-01, so
eleven locked lines keep the four-flag inspection shape and now refuse for a second reason as well, the
missing `--expect-*` flags; each of them stops isolating its own fault, and a parser that ignores that
fault still refuses them: `g_inspection_with_dashdash`, `h_inspection_status_maybe`,
`h2_inspection_missing_model`, `h3_inspection_missing_independent_of` and
`h4_inspection_missing_report_file` (fixture `C-GATE-01`), and `p16_stage_upper_beside_inspection`,
`k_inspection_with_force`, `k2_inspection_with_timeout`, `t_inspection_with_pin_input`,
`r5e_resume_only_with_bare_inspection` and `r6_resume_only_with_inspection_line` (fixture
`C-GATE-01.refuse-input`). The lane's own six-flag lines carry each of these faults
(`4m_two_modes_inspection_and_checker`, `4m_two_modes_inspection_and_resume_only`, `4g_status_maybe`,
`4g_without_model`, `4g_without_independent_of`, `4g_without_report_file`, `4m_inspection_stage_capital`,
`4i_inspection_with_force`, `4i_inspection_with_timeout`, `4i_inspection_with_pin_input`), so no fault
goes unseen; the locked cases stay untouched, and so do the 13 locked assertions of the superseded table.
(10) Spec silence, nothing pinned: neither the spec nor the claims say how the spelling `--flag=value` or
a value that starts with a dash (`--model -x`) reads; the real driver (argparse) takes the first and
refuses the second. A question for the spec owner. (11) Shared sections hold the old shape of this lane
and belong to their owners: section 0.7 "Fixture files" names `C-GATE-NN.r4.json` (this lane's file reads
`C-GATE-01.cli.json`, as the round-3 lane's reads `C-GATE-01.refuse-input.json`); register row 71 gives
`--rep` for `--repo` as its example, which a prefix-matching parser refuses as ambiguous (`--inp` for
`--input` shows the fault); and `gate-phase-claims-map.json` goes stale with this edit until its owner
regenerates it.
Covers: R-GATE-01, R-GATE-07 (refusal clause), R-GATE-08, R-GATE-10 (the outside-name refusals and their
stderr line), R-GATE-12 (`--pin-input` is checker-mode only).

#### C-GATE-02 · The input set is hashed exactly as `ledger.py` hashes it, and a bad input stops the run
Predicate: for every accepted run that hashed, `inputs` in the stdout object equals the input rows of 0.1
computed by the test, `input_hash` equals the 0.1 digest, and the appended row (when any) carries the
same `input_hash` and `inputs == json.dumps(rows)`. Relative and absolute-inside-`R` spellings of the
same file, repeated `--input` flags for one file, and any flag order give one identical set, hash and
row list. A `--input` that resolves inside `R` but names a missing file, a directory or any non-regular
file ends as an error object with token `input_missing` (detail = the normalized repo-relative POSIX name,
0.1 `rel(p)`, R-GATE-10: `--input ./docs/none.md` gives `input_missing: docs/none.md`), exit 2, no checker
started, no row, and the ledger files byte-identical when they existed before (when `.truth/` did not
exist, Q3 allows `ledger.py` to have created it, but `ledger.jsonl` must not exist and the `gate` table
must be empty or absent, 0.2). Revision 2 (R-GATE-10, R-GATE-05): the recorded name is the normalized
repo-relative POSIX form (0.1 `rel(p)`; `/` separators), the same file named twice counts once, and
`input_missing` is the first of the tokens (the first of four in revision 2, of eight in revision 7, where
`input_unreadable` follows it, round 4 below): it fires before resume, before `same_model`, before the
report is read and before the ledger probe (C-GATE-13 (f), (f2)), so an unwritable ledger or a same-model
pair never hides a missing input. Scope: every `--input` and, in checker mode, every `--pin-input` and the
file its pin adds (C-GATE-28), nothing else: the checker argv, `--slug`, `--stage`, the checker's stdout
and the report never enter the hash. Evidence: E1 + E3 + E2 (0.6).
Violation: the driver hashes the paths instead of the bytes; sorts differently from `ledger.py`; drops a
missing input and hashes the rest (a silently narrower gate passes); hashes the resolved absolute path
string so an absolute spelling changes the digest.
Check: `inputs` compared whole against the oracle rows; `input_hash` compared against the oracle digest;
a run with `--input docs/acme-spec.md --input <abs path of the same file> --input docs/acme-design.md`
yields rows of length 2; `ledger.py --repo G --slug acme resume --stage spec --input … ` after a driver
`pass` row answers `skip: true` (the two hashes agree in `ledger.py`'s own eyes).
B_f (fixture `C-GATE-02`): (a) `--input docs/missing.md` (never written) + `OK` → exit 2, `error`
starts `input_missing: docs/missing.md`, `status: null`, `row_id: null`, `checker: null`, no jsonl, zero
`gate` rows. (b) `--input docs` (a directory) → same token, detail `docs`. (c) the spec file edited
after an oracle hash was taken by the test (one byte appended) → the stdout `input_hash` equals the hash
of the new bytes, not the old (no caching across runs). (d) same bytes under a different file name
(`docs/acme-spec-copy.md` as the only input) → a different digest (path is part of the row). Known-good
rows: (e) relative + absolute spelling of the same file → length-2 rows, digest equal to the oracle;
(f) the flag order reversed → identical `inputs`, `input_hash` and row text (minus `id`/`at`).
Round 2 (one file, one name): the recorded `path` is 0.1's canonical name `rel(p)`, computed by name
(`abspath`, never `realpath`), so every spelling of one file under `R` lands as the same row and the
same resume key, while a symlink keeps its own name and takes its target's bytes. Spelling cases, each
with `OK`, `--input <spelling> --input docs/acme-design.md`, `expect.exit: 0`, `status: pass`,
`rows_added: 1`, `inputs_oracle: true`, `inputs_len: 2`, and the second row's `path ==
"docs/acme-spec.md"`: (g) `./docs/acme-spec.md`; (h) `docs//acme-spec.md`; (i)
`docs/../docs/acme-spec.md`; (j) `docs/./acme-spec.md`; (k) `docs/acme-spec.md/` (a trailing slash on a
file name: `abspath` drops it and the file hashes); (l) `../repo/docs/acme-spec.md`, a spelling that
leaves `R` and comes back by name (the harness names the repo directory `repo`; `abspath` collapses the
`..`, so `A` lies inside `R` and no refusal fires, Q10), and (l2) three spellings of one file in one
command, `./docs/acme-spec.md`, `docs/acme-spec.md`, `docs//acme-spec.md`, plus the design file →
`inputs_len: 2`, one `docs/acme-spec.md` row. Sequences (the idempotency teeth, `two_run_cases`): run 1
with (g)'s spelling and `OK` → row 1; run 2 with `docs/acme-spec.md` and `BAD1` → a skip (`skipped:
true`, `status: null`, no row: a driver that recorded `./docs/acme-spec.md` runs `BAD1` and lands a fail
row instead); and the oracle `ledger.py --repo G --slug acme resume --stage spec --input
docs/acme-spec.md --input docs/acme-design.md` after run 1 answers `skip: true`. Symlink cases (setup
`{"symlink": "<name under G>", "target": "<link text>"}`, `os.symlink(target, name)`): (m) `docs/link.md
→ acme-spec.md`, `--input docs/link.md --input docs/acme-design.md`, `OK` → rows `[{"path":
"docs/acme-design.md", …}, {"path": "docs/link.md", "sha256": <sha256 of docs/acme-spec.md's bytes>}]`
(the name as typed, the bytes through the link), and the row equals the row of `ledger.py --repo G --slug
acme gate --stage spec --checker <basename of $PY> --status pass --input docs/link.md --input
docs/acme-design.md --report '{"ok": true}\n'` minus `id`/`at` (C-GATE-14 (a)'s form: the driver and
`ledger.py` agree on the name); (n) a directory link `docs2 → docs`, `--input docs2/acme-spec.md --input
docs/acme-design.md` → a row with `path: "docs2/acme-spec.md"` and the target's sha; (o) link and target
together, `--input docs/link.md --input docs/acme-spec.md --input docs/acme-design.md` → `inputs_len:
3`, two rows with one `sha256` under `docs/acme-spec.md` and `docs/link.md`, paths sorted; (p) a dangling
link `docs/dangling.md → nothing.md` → error object `input_missing: docs/dangling.md`, exit 2,
`jsonl_absent: true`, no row. Resume after (m) with the target's spelling (`two_run_cases`): `ledger.py …
resume --stage spec --input docs/acme-spec.md --input docs/acme-design.md` → `skip: false`, `reason:
"inputs changed"`, `changed: ["docs/acme-spec.md"]`, and a driver run so spelled runs the checker
(`resume.reason == "inputs changed"`, a second row): two names, two keys, as `ledger.py` itself sees them
(Q9).
Tautology closed: the oracle digest comes from the test's own `hashlib` over the bytes it wrote using
the 0.1 formula, never from `ledger.py`'s or the driver's output; (c) proves the hash follows the bytes.
Round 2: the oracle rows come from the test's `relpath` and `hashlib` over the bytes it wrote (and, for
(m), from a `ledger.py gate` subprocess), never from the driver; (g)–(l) and (m)–(p) pull opposite ways
(collapse every spelling of one name, never collapse a link into its target), so neither "record as
typed" nor "record the realpath" survives both.
Round 3 (R-GATE-10 names the rule the round-2 cases already pin; R-GATE-05 fixes the token order): no
predicate changes beyond the token order and the `--pin-input` scope. Cases: (q) `--input docs/missing.md`
on a `G` whose `.truth/ledger.jsonl` is a directory (C-GATE-13 (a)'s setup) → `error` starts
`input_missing: docs/missing.md`, never `ledger_unwritable` (today: GREEN on the token; RED on K13, key set
only); (q2) `--input docs/missing.md` with the inspection flags `--model opus --independent-of opus` →
`input_missing`, never `same_model` (today: GREEN on the token; K13 only). Every round-2 case in this claim
that compares the whole object is RED today on K13 alone (key set only: `mode: "checker"`).
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
Review (round 3, refuse-input lane, 2026-11-11): R-GATE-10 holds in every mode ("hashes each as its
normalized repo-relative POSIX form", resume included), and every spelling case above ran in checker mode.
The lane carries the same rule into the other two shapes. Third shape (setup: one `pass` row for stage
`spec` over `docs/acme-spec.md` and `docs/acme-design.md`, written through `ledger.py gate`; each case's
flags `--stage spec --input <spellings> --resume-only`, no checker): (s) `./docs/acme-spec.md` with
`docs//acme-design.md`; (s2) `$REPO/docs/acme-spec.md` (the absolute spelling) with `docs/acme-design.md`;
(s3) `docs/acme-spec.md` with `../repo/docs/acme-design.md` (the leave-and-re-enter spelling). Each
answers as the canonical names do (C-GATE-27): `skipped: true`, `resume.skip: true`, `gate_id: 1`,
`reason: "latest gate passed on these inputs"`, the oracle's rows and digest, no row, the ledger files
byte-identical (today: **RED**, unknown flag). Second shape, (s4): `--inspection` (model `opus`,
independent of `fable`, status `pass`) with `--input ./docs/acme-spec.md --input
$REPO/docs/acme-design.md` → exit 0, one row (id 1) whose `inputs` are the two normalized names and whose
digest the oracle computes from the bytes; the object and the row agree (today: **RED**, key set only: the
revision-1 parser resolves every spelling in every shape). The test for (s4) stands on its own because the
locked `check_outcome` demands a dict `resume` and an inspection's is null (C-GATE-16, C-GATE-18 own that
field).
Bytes and names, (v): R-GATE-10 says the driver "hashes the bytes" under the name as normalized, and every
input above holds plain ASCII text with LF line ends under an ASCII name. (v) writes one input named
`docs/odd name \u00e9.md` (a space and U+00E9) holding a byte-order mark, CRLF line ends, a lone CR, a NUL and
no final newline, and passes it beside `docs/acme-design.md` with checker `OK` → exit 0, one row (id 1)
whose `inputs` carry that name; the digest and the row's sha256 come from the bytes (ledger.py as its own
subprocess, and `hashlib` over the bytes read back; the test reads the file back first and fails on any
byte the harness changed, so the case never turns vacuous); the object and the row agree (today: **RED**,
key set only; the digest and the name already follow the bytes). Teeth: a digest taken on decoded text
(universal newlines turn the CRLF and the lone CR into LF), or a name run through `split()` or `ascii`,
reads red.
Teeth: a driver that hashes or resumes the inputs as typed in one shape only (the resume-only branch or
the inspection branch reading `a.inputs` for the normalized set) reads red there and green in checker
mode, so these cases stand against the checker-mode cases, not on them.
Round 4 (revision 7, R-GATE-05 token 2, D12; R-GATE-12 for the pin spec): predicate: an input that
resolves (0.1) to a regular file, links followed, whose bytes the driver's own read refuses ends, in every
mode, as an error object whose `error` starts `input_unreadable: ` (the detail names the first unreadable
input in `inputs` order; the cases assert the prefix and a non-empty detail only: Q32), exit 2,
`inputs: []`, `input_hash: null`, `status`, `row_id`, `checker`, `resume` and `report_bytes` null, `ok:
false`, key set `KS` (so `input_stamp: null` in resume-only and inspection mode, `pin: null` under
`--pin-input`: R-GATE-05 gives `pin` the reading only when the stop came after the pins were read, and
`null` for tokens 1 and 2 always, Q14); stderr holds no `Traceback`; no checker starts; no row; `TRUTHSNAP`
equal (no `.truth/` appears). "Cannot be read" means what the read does: the probe tries the bytes, and a
look at the mode bits stands in for nothing (mode 0004, read for others only, leaves `st_mode & 0o444`
non-zero and still refuses the owner; mode 0400 reads, and fails a write test). The probe covers every
input wherever it sits: the first, a middle one or the last, in sorted order and in argv order; a
`--pin-input` spec (an unreadable spec is an unreadable input, R-GATE-05); and a pinned pull record that
the command line also gives as `--input` (an input like any other: the reading `unreadable` of C-GATE-28
belongs to a record nobody gave as an input, and never shadows this token). A regular file of zero bytes
reads fine, so an empty input is no unreadable input: it hashes as empty bytes and records a pass row (no
rule of the spec rejects an empty input). When one input is missing and another unreadable,
`input_missing` wins in either flag order (token 1 before token 2). The probe comes before the same-model
test, the report read and every ledger probe.
Scope (round 4): every `--input` in all three modes and every `--pin-input` spec in checker mode (beside
`--resume-only` or `--inspection` that flag is a usage refusal, C-GATE-01 (r4), (t)); the permission cases
follow 0.7 "Permissions".
Evidence (round 4): E1 + E3 + E2 (the ledger files, absent or byte-identical).
Violation (round 4): a traceback with exit 1 and an empty stdout (a caller reads exit 1 as "the checker
failed" and finds no JSON); the fault reported as `input_missing` (the wrong repair: the file exists) or
as `ledger_unwritable`; a row recorded over an input hashed as empty. The review (2026-11-12) adds the
faults that hide behind a probe of the right name: a probe of one end of the set only (the last input in
sorted order, the first in argv order, or both ends and never the middle), so the input it misses still
crashes the hash; readability read off the mode bits (mode 0004 reads as readable, and the hash crashes)
or off `os.access` with a write bit (a read-only file reads as unreadable); a link judged on the link and
never on the bytes it reaches; an empty read taken for a failed read (a zero-byte input stops the run); a
probe that runs in checker mode only (resume-only and inspection mode hash the file and crash); a pin
reading that shadows an explicit `--input` of the same record, so the run goes on over a file hashed as
empty bytes; the same-model test, the report read, a ledger probe or the comparison of the expect flags
made ahead of this token.
Check (round 4): (4a) checker mode, two inputs (`--input docs/acme-spec.md --input docs/acme-design.md`),
`chmod 000` on `docs/acme-spec.md` (first in argv order, last in sorted order): `input_unreadable` (today:
**RED**: `PermissionError` traceback, exit 1, stdout empty). (4b) the same in resume-only mode (today:
**RED**: the same traceback). (4c) the same in inspection mode with the six flags (0.7 INSPECT; both expect
flags hold sixty-four 0s, since token 2 precedes token 7 and the values never compare) (today: **RED**: the
revision-2 parser knows no `--expect-input-hash`, a usage refusal, exit 2, stdout empty; with that flag
parsed the line would crash as in (4b)). (4d) one input missing and one unreadable, in both flag orders:
`input_missing: docs/missing.md`, `inputs: []` (today: GREEN, pin: revision 2 tests every input for
existence before it hashes any). (4e) an input that is a symlink to an unreadable file: `input_unreadable`
(today: **RED**). (4f) mode 0200 (write-only): `input_unreadable` (today: **RED**). (4g) known-good: mode
0400 records a pass row (today: GREEN). (4h) order, token 2 before tokens 3 to 6: an unreadable input
beside `.truth/ledger.jsonl` planted as a directory gives `input_unreadable`, never `ledger_unwritable`, in
all three modes; beside equal model names in inspection mode, never `same_model`; beside a `--report-file`
that names no file in inspection mode, never `report_unreadable`; beside a `PASSROW` whose `ledger.db` was
deleted, in checker and resume-only mode, never `ledger_stale`, and no `ledger.db` appears (7 cases, today:
**RED**: the traceback, or the usage refusal of (4c) in the three inspection cases). (4i) an unreadable
`--pin-input` spec, both when the command line also gives it as `--input` and when it comes by the flag
alone: `input_unreadable`, `pin: null` (today: **RED**: the driver answers `input_missing` and names the
spec, because its pin reader maps the failed read to token 1). (4j) the ends and the middle: the
unreadable input sorts first and comes last in argv (`docs/acme-design.md` beside `docs/acme-spec.md`;
(4a) holds the mirror), and, with three inputs, the unreadable one in the middle of the argv order and
of the sorted order (`docs/acme-notes.md`): `input_unreadable` (today: **RED**, both). (4k) mode 0004 (read
for others only): `input_unreadable` (today: **RED**). (4l) the pull record of a pin that the command line
also gives as `--input` (`--input docs/specs/a.md --input docs/specs/pulls/a.json --pin-input
docs/specs/a.md`), `chmod 000` on the record: `input_unreadable`, `pin: null` (today: **RED**: the
traceback). (4m) known-good: an input of zero bytes (`docs/acme-notes.md`) beside a readable one records
one pass row; its `inputs` row holds the sha256 of empty bytes (from `hashlib`) and `input_hash` equals the
oracle (today: GREEN).
B_f (round 4), `C-GATE-02.unreadable.json`, key `round4_cases` (22 cases): per case the setup verbs
(`{"chmod": [<rel>, <mode>]}`, `{"symlink": [<name>, <target>]}`, `{"rm": <rel>}`, `{"passrow": true}`, a
`write` with `"text": ""` for the empty file, and the shared verbs), the flags, the expected token or the
known-good row, `today` with its `red_reason`, the guards the test checks first (`unreadable`, `readable`,
`absent`, `links`, `dirs`, `empty`) and `teeth`, the planted faults the case must turn red. 18 of the 22
read RED today (12 by the `PermissionError` traceback; 4 by the revision-2 parser's usage refusal of the six
inspection flags, (4c) and three of (4h); 2, (4i), by the answer `input_missing`) and 4 read GREEN today:
(4d) twice, (4g) and (4m). Each RED case reads red against the tree at `8cde5ea` (measured again on
2026-11-12 on this branch: `gate_phase.py` holds the same bytes at both).
Tautology notes (round 4): each case checks, in the test's own process and before the driver runs, the
facts it stands on: `unreadable` (a regular file after following links that `open(…, "rb")` refuses, so a
case cannot decay into `input_missing` or into a readable file; a run as root skips, 0.7), `readable` (the
file opens), `absent`, `links`, `dirs` and `empty` (a regular file of zero bytes that reads `b""`); the
planted mode is asserted and restored in a `finally`. It asserts `"Traceback" not in stderr` and parses
stdout, so a crash with the right exit code still reads red, and compares the key set and the null fields
with `==`. (4g) keeps a driver that refuses every odd mode from passing, and (4m) one that takes an empty
read for a failed read. A look at the mode bits agrees with a read on modes 000, 0200 and 0400 and
disagrees on 0004 alone, so (4k) carries that tooth and (4a), (4f) and (4g) cannot. (4a) and the first
(4j) case stand against each other (the unreadable input sits at the other end of the sorted order and of
the argv order), and the second (4j) case against both: a probe of one end reads clean on two of the
three, and a probe of both ends reads clean on the middle one. (4l) against (4i) and C-GATE-28 (4a): one
record is an input in the first and a reading in the others, so a driver that lets either rule shadow the
other reads red.
Review sweep (2026-11-12; the reviewer planted 69 faults one at a time, each in its own scratch copy of a
revision-7-shaped driver that never enters the repo, so the real sweep of §4 still runs once the driver
exists): the lane as built let five of them pass clean, U15 (the probe tries the last input in sorted
order only), U15c (the two ends, never the middle), U16a (readability read off the mode bits), U21 (a pin
reading shadows an explicit `--input` of the same record) and U30 (an empty read taken for a failed read);
the two (4j) cases kill U15 and the second alone U15c, (4k) U16a, (4l) U21 and (4m) U30. The mirror probes
(U15b the first input in sorted order, U15f the last in argv order) already died on (4a), and U15e (the
first in argv order) dies on (4j), (4i) and (4l). No planted fault survives the lane now, and the scratch
driver passes all 39 cases (22 here, 17 under C-GATE-28).
Still untested (round 4; named so that silence reads as no proof): an input inside a folder the owner
cannot search (`stat` fails with EACCES, `os.path.isfile` answers false, and the spec says nothing between
`input_missing` and `input_unreadable`; revision 2's test answers the first); the text of the detail
beyond its prefix, and which name it carries when two inputs cannot be read (Q32); a run whose ledger holds
an earlier pass row over the same inputs when one then turns unreadable (the probe stops the run before any
resume; no case combines the two).
Round 5 (revision 9, R-GATE-02 and R-GATE-05 tokens 1 and 2; D18, K-6, L-6): the round-4 text stands; one
sentence gets its pin and one rule joins.
Predicate (round 5): when two or more inputs cannot be read, the detail after `input_unreadable: ` holds the
repo-relative normalized name of the first unreadable input in the order the stored `inputs` list takes
(sorted by path, R-GATE-10) and the name of no later unreadable input. The owner kept this sentence (D18); the
spec says "the first" and names no other order (Q32). A fault of token 1 or 2 in the reading pass prints
`inputs: []` with `input_hash` and `input_stamp` both `null` (K-6): no answer holds one of the two values
beside a `null` in the other's place. The order of the reads inside the pass, bytes first or change times
first, binds nothing, and no case here tells the orders apart (L-6, Q39).
Violation (round 5): a driver that names the input given first on the command line answers two spellings of
one command with two different files; a refusal that prints a hash beside a `null` stamp hands the row call
half a pair.
Check (round 5; the 10 cases of `fixtures/known-bad/C-GATE-02.resume.r5.json`; each `chmod` case follows the
Permissions rule of 0.7): (5a) `docs/a.md` and `docs/b.md` both at mode 000 beside a readable spec, given as `--input
docs/b.md --input docs/a.md --input <spec>`: `error` starts `input_unreadable`, exit 2, the detail holds
`docs/a.md` and does not hold `docs/b.md`. The case runs three times: in checker mode (the checker would write
a sentinel; none appears), in resume-only mode, and in inspection mode (`INSPECT` with `HASH0` for both expect
values and a stating report). (5b) the same command with `docs/b.md` alone at mode 000: the detail holds
`docs/b.md` and does not hold `docs/a.md`, so a driver that always names the first input reads red. (5c) the
spec's step: a resume-only run with `--input docs/missing.md`: `error` starts `input_missing`, `inputs: []`,
`input_hash: null`, `input_stamp: null`, key set K13 + `error` + `input_stamp`, exit 2, `TRUTHSNAP` equal.
(5d) the spec at mode 000, resume-only: `error` starts `input_unreadable` with the same three values and exit
2. (5e) the inspection twins of (5c) and (5d) through `INSPECT`: the same answers, no row. today: **RED** for
all (derived: the revision-2 hash lets a `PermissionError` out as a traceback, its `input_missing` object
holds no `input_stamp` key, and the six-flag line ends as a usage refusal).
B_f (round 5), `fixtures/known-bad/C-GATE-02.resume.r5.json`, key `round5_cases` (10 cases: (5a) 3, (5b) 3,
(5c) 1, (5d) 1, (5e) 2): per case the files and modes, the argv order of the `--input` flags, the mode
(`checker`, `resume_only`, `inspect`), `detail_has`, `detail_lacks`, the expected values, `skip_if_root`,
`teeth` (the mutants of section 2 and the lane faults of the fixture, key `lane_faults`, that turn it red),
`today` and `red_reason`.
Tautology notes (round 5): (5a) gives the inputs in an argv order that differs from the sorted order, so
sorted order and argv order name different files; (5b) keeps a constant answer from passing, and a driver that
names the first input of the sorted set whether it reads or not; (5c) to (5e) assert the key `input_stamp`
itself, so a missing key reads red and equals no `null`; the test asserts both modes took hold before the
run. The detail check works by substring (`detail_has`, `detail_lacks`), as the spec fixes no spelling of the
detail beyond "names"; a detail that spells the input by its absolute path holds the relative name too and
reads green (accepted).
Mutation proof (round 5): M100 (the detail names the first unreadable input in argv order) reads red on (5a);
M101 (the detail lists every unreadable input) reads red on (5a). M59 (round 4, `input_stamp` left out of error
objects) extends to (5c), (5d) and (5e), and to the resume-only and inspection runs of (5a) and (5b), whose
refusals carry the pair of nulls; M78 (round 4, an unreadable input reported as `input_missing`) extends to
(5d), (5e) and every run of (5a) and (5b), since all of them hold unreadable inputs. Lane faults, each killed by
the cases its `teeth` name: RS5 (a token 1 or token 2 refusal in resume-only or inspection mode prints the
stamp of no entry, the sha256 of empty text, beside `input_hash: null`) → (5c), (5d), (5e), and the resume-only
and inspection runs of (5a) and (5b); RS6 (a token 2 refusal prints the digest of the inputs it could read
beside `input_stamp: null`) → (5a), (5b); RS10 (the detail names the first input of the sorted set, readable
or not) → (5b).
Covers: R-GATE-01, R-GATE-05 (token order, token 2), R-GATE-06, R-GATE-10, R-GATE-12 (the unreadable spec).

#### C-GATE-03 · The checker argv runs as given: no shell, cwd = repo, output captured
Predicate: the checker process receives exactly the argv after `--` (`sys.argv[1:]` of an `ECHOARGV`
stub equals the test's list, byte for byte), with `cwd == os.path.realpath(R)`, and its stdout and
stderr never reach the driver's stdout: the driver's stdout still parses as exactly one JSON object
whose `report_bytes` and `checker.stdout_bytes` account for the checker's output instead. Scope: every
element after `--`, including ones that look like shell syntax, driver flags (`--force`, `--stage x`
after `--` belong to the checker) or empty strings. Evidence: E1 + E3 + E2 (the row's `report` holds the
echoed argv).
Violation: `shell=True` or a joined command string expands `$HOME`, `*`, `;` or quotes; the driver eats
a `--force` that appears after `--`; the checker runs in the test's cwd and resolves relative paths
against the wrong directory; a checker's print lands on the driver's stdout and breaks the one-object
rule.
Check: `json.loads(ROW(1)["report"]) == argv_tail` for `ECHOARGV` with tail `["a;b", "$HOME", "*",
"", "--force", "--stage", "x", "two words", "'q'"]`; `CWD` stub's report equals `os.path.realpath(G)`
when the test launches the driver from a different cwd (`tmp_path/elsewhere`); `NOISE` stub → stdout of
the driver parses whole, `report == "NOISE\n{\"ok\": true}\n"`, `checker.stdout_bytes == 19`.
B_f (fixture `C-GATE-03`): (a) `ECHOARGV` with the tail above → report equals the list; a shell would
have expanded `$HOME` and `*` or split `two words`. (b) `CWD` from an unrelated cwd → report equals
`realpath(G)`, not the launch cwd. (c) `NOISE` → driver stdout parses whole, `ok: true`, `status:
pass`. (d) a tail whose element 0 is the string `--force` with `$PY -c pass` after it → `CANNOT START:`
row (C-GATE-10), proving the driver did not consume `--force` from the tail (the stdout `resume` object
shows resume ran normally with no force marker).
B_o: `ECHOARGV` run through `ledger.py`'s own `subprocess`-free path is impossible; the row text is the
observation.
Tautology closed: the expected argv is the test's literal list; a driver that re-quotes or re-splits
reads red on the whole-list comparison; (b) launches from a different cwd so a driver that inherits cwd
reads red.
Round 3: predicate unchanged (R-GATE-04 now states "no shell, cwd = repo, captured apart" in these words,
I-8); the stdout object carries `mode: "checker"` and `checker.name` (C-GATE-11), so each whole-object
case is RED today on the key set only.
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
Review (round 3, refuse-input lane, 2026-11-11): the cut sits at the FIRST `--`, and nothing after it
belongs to the driver. (e) a tail holding a second `--`: `$PY -c <echo> -- --stage Spec --inspection` →
the echoed argv equals `["--", "--stage", "Spec", "--inspection"]`, checker mode, status `pass`, one row,
`resume.reason: "no gate yet"` (a driver that cuts at the last `--` reads the tail's words as its own
flags and refuses). (f) the revision-2 driver words in the tail, `--resume-only --pin-input
docs/acme-spec.md --inspection --model a --timeout 0 --help -h` → echoed whole, same outcome (a driver
that scans the whole argv for `--resume-only`, `--pin-input`, `--inspection`, `--timeout` or `--help`
reads red). Both RED today on the key set only (`mode`, `checker.name`).
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
Not pinned, spec silent: a
checker program word given as a relative path (resolved against `--repo` by the child's own cwd), the
checker's stdin.
Round 4 (revision 7): predicate unchanged. The cases of this claim that run `--inspection` or
`--resume-only`, or that run checker mode on a stage ending in `-inspection`, re-run under the carry rule
of 0.7 (R-GATE-01 six flags and the N-9 and J-2 defaults, R-GATE-05 `KS`); a case that plants a ledger
line in one store alone must bring the stores in step first (R-GATE-13) or expect `ledger_stale`
(C-GATE-29).
Check (round 4): (4a) a checker run on stage `spec` whose tail after the first `--` holds the revision-7
driver words (`--expect-input-hash` and `--expect-input-stamp` with hex values, `--stage spec-inspection`,
`--inspection`, `--resume-only`): `ECHOARGV` prints the tail byte for byte, the object stays in checker
mode (KS = K13: no `input_stamp`), resume runs unforced (`no gate yet`), one pass row. Today: GREEN,
measured (the revision-2 parser cuts at the first `--`); teeth, planted in scratch copies of the driver: a
parser that reads either `--expect-*` flag from the whole argv (a refusal), one that drops the
`--expect-*` pairs from the tail, one that takes the tail's `--stage` for its own (the N-9 rule against
`spec-inspection`), and M58 (`input_stamp` in checker mode). The grep of 0.7 meets this claim's
`--resume-only` and `--inspection` words only after `--` (refuse-input lane (e), (f)): checker argv,
checker mode on stage `spec`, where KS is K13, so those locked tests carry as they stand. B_f (round 4):
`C-GATE-03.carry.json`, case `f4_revision_7_words_after_dashdash`.
Covers: R-GATE-01, R-GATE-04.

#### C-GATE-04 · Resume first: a passed gate on these bytes skips the checker, with no new row
Predicate: when the latest `gate` row for (`slug`, `stage`) has `status == "pass"`, an `input_hash`
equal to the 0.1 digest of the inputs now on disk and no open item, and `--force` is absent, the outcome
is a skip (0.2): stdout object with `ok: true`, `exit: 0`, `mode: "checker"`, `skipped: true`, `stage`,
`slug`, `resume` equal to the object `ledger.py --repo R --slug S resume --stage ST --input …` prints for
the same inputs at that moment (whole-object equality), `status: null`, `row_id: null`, `checker: null`,
`report_bytes: null`, `input_hash` = the digest, `inputs` = the rows; exit 0; the checker never started;
`ledger.jsonl` byte-identical and the `gate` row count unchanged. This holds whether the earlier row was
written by the driver or by a plain `ledger.py gate` run (backward compatibility: a ledger that predates
the driver resumes identically, and a revision-1 driver's rows resume under revision 2 unchanged: the row
shape did not move). Scope: checker mode, the latest row for this slug+stage only; older passes, other
slugs and other stages never count (C-GATE-22). Revision 2 narrows the scope: inspection mode never asks
resume (R-GATE-02, C-GATE-18), and `--resume-only` reports this same answer without running anything
(C-GATE-27). Evidence: E1 + E3 + E2.
Violation: the checker runs anyway and a duplicate pass row appears; a skip prints `status: "pass"` or a
`row_id` (inventing a row); a skip is decided from a cached hash while the file changed; a pass recorded
by `ledger.py gate` is ignored because the driver looks for a marker only it writes.
Check: sentinel absent; jsonl bytes equal; `SELECT COUNT(*) FROM gate` equal; stdout object compared
whole against the expected literal built from the `ledger.py resume` oracle object.
B_f (fixture `C-GATE-04`): (a) the spec's own line: `ledger.py gate --stage spec --checker x --status
pass --input docs/acme-spec.md --input docs/acme-design.md --report '{}'` then the driver with `BAD1` →
`skipped: true`, exit 0, line count and bytes unchanged, `status: null`, `ok: true`. (b) same, with
`SENTINEL(G/hit)` → `hit` absent. (c) a prior `pass` row followed by `ledger.py item --gate <id> --text
"open finding"` (an open item) → not a skip: the checker runs, `resume.reason` starts `1 open finding`.
(d) a prior pass row, then the spec file changed by one byte → not a skip, `resume.reason ==
"inputs changed"`, `resume.changed == ["docs/acme-spec.md"]`. (e) a prior pass row for `--stage
dashboard-match` → `--stage spec` is not a skip (`no gate yet`). (f) a prior pass row written by the
driver itself (`OK`) then a second driver run with `BAD1` → skip (driver rows resume like `ledger.py`
rows). Known-good row for the opposite direction sits in C-GATE-05. Round 3: (g) a prior `pass` row written
by a revision-1 driver run (the locked suite's own fixture bytes, replayed by `ledger.py gate` with the
same values) then the revision-2 driver with `BAD1` → skip (backward compatibility; today: GREEN on the
decision, RED on K13: key set only). Every whole-object case here is RED today on K13 alone (key set only:
`mode: "checker"`).
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
Round 3b (review): the lane fixture `C-GATE-04.resume-status` also holds cases the round-3 text above
never named, each read whole under K13: (g2) a revision-1 row for another checker name (`$PY -I
tools/check.py`, the old row named the interpreter) still skips; (x_checker_file_changed_still_skips)
the checker's own file changed after the pass: still a skip; (x_same_bytes_newer_mtime_skips) both
inputs an hour newer, same bytes: still a skip; (x_year_2000_pass_still_skips) a pass dated 2000 (a
hand-dated jsonl line replayed by `ledger.py rebuild`) still skips, so no age decides;
(x_older_pass_latest_fail_runs) a pass then a fail on the same bytes runs, `resume.reason == "latest
gate 2 failed"`; (d2_same_size_same_mtime_byte_changed_runs) one byte changed with its size and mtime
put back runs (a stat-keyed or cached hash skips). The review adds six, all with a `SENTINEL` checker:
(x_other_slug_pass_runs) a pass on the same stage and bytes under slug `beta` is no pass for `acme`: `no
gate yet`, one sentinel line, row 2; (x_fail_then_pass_skips) a fail older than the latest pass never
blocks: skip on gate 2; (x_open_item_on_older_gate_only_skips) "no open item" (0.4) means the latest
row's gate: gate 1 kept an open finding, gate 2 passed clean on the same bytes: skip on gate 2
(`ledger.py` is the oracle, R-GATE-02); (x_closed_item_skips) an item opened and then closed with
`ledger.py item --close` does not block: skip on gate 1; (x_subset_of_inputs_runs) a pass on the spec
and the design, then the driver on the spec alone (no byte differs, the input set shrank): `inputs
changed`, `changed == []`, one sentinel line, row 2; (x_superset_of_inputs_runs) a pass on the spec
alone, then the spec and the design: `inputs changed`, `changed == ["docs/acme-design.md"]`, row 2.
Today each reads RED on K13 alone (key set only: `mode`, plus `checker.name` on a run case); the
decision, the row and the `resume` object already hold.
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
Tautology closed: the skip object is compared against a literal built from an independent `ledger.py
resume` subprocess, so a driver that prints `skipped: true` for every run reads red in C-GATE-05 (a)–(d)
where the checker must run; the sentinel and the byte comparison observe the effect, not the claim.
Round 3b: each new case kills a wrong reading the cases before it let through: resume that ignores the
slug (x_other_slug), a fail row anywhere in the stage that blocks the skip (x_fail_then_pass), an item
on any gate that blocks it (x_open_item_on_older_gate), any item at all, closed or not, that blocks it
(x_closed_item), a skip decided by whether the files still there changed (x_subset) and by whether the
files known before changed (x_superset). Every skip case compares the whole object with the `ledger.py
resume` oracle and counts no sentinel line; every run case counts exactly one.
Round 4 (revision 7): predicate unchanged. The cases of this claim that run `--inspection` or
`--resume-only`, or that run checker mode on a stage ending in `-inspection`, re-run under the carry rule
of 0.7 (R-GATE-01 six flags and the N-9 and J-2 defaults, R-GATE-05 `KS`); a case that plants a ledger
line in one store alone must bring the stores in step first (R-GATE-13) or expect `ledger_stale`
(C-GATE-29).
Check (round 4): the driver reads both stores before it resumes (R-GATE-13), so the skip's "ledger files
byte-identical" (0.2) reads `.truth/` through `TRUTHSNAP`: (4a) a pass the driver wrote, (4b) a pass
`ledger.py gate` wrote, (4c) a hand-dated pass line (year 2000) that `ledger.py rebuild` brought into the
index (the stores in step first), each followed by the sentinel checker on the same bytes: the skip object
equals `ledger.py resume`'s answer on a copy (KS = K13 in checker mode), the sentinel never starts, no
row, and every name in `.truth/` keeps its bytes, mode, inode and `mtime_ns`. Today: GREEN, measured.
Teeth: a driver that rebuilds the index on every run (the always form of M64: in step or not) replaces
`ledger.db` on each skip and reads red on all three; the stale-only form of M64 rebuilds only when the
stores differ, so it leaves these three green (C-GATE-29 (a), C-GATE-05 (4a) and C-GATE-19 (4c) catch that
form). B_f (round 4): `C-GATE-04.carry.json`, cases `t1_driver_pass_then_skip`,
`t2_ledger_py_pass_then_skip`, `t3_hand_dated_pass_in_step_then_skip`.
Covers: R-GATE-02, R-GATE-05 (the skip object's shape), R-GATE-06.

#### C-GATE-05 · Resume says run, or `--force` says run: the checker runs and one row lands
Predicate: when resume answers `skip: false` for any reason (`no gate yet`, `latest gate N failed`,
`inputs changed`, `N open finding(s) on gate N`), or when `--force` is present, the checker runs exactly
once and exactly one `gate` row is appended; the stdout object has `mode: "checker"`, `skipped: false`,
`resume` equal to the `ledger.py resume` oracle object for that moment, and `status` from the checker's
exit code (C-GATE-06); the driver exits 0 on a `pass` row and 1 on a `fail` row, whatever code the checker
returned (revision 2, R-GATE-05: round 1 passed the checker's code through). A repo with no `.truth/`
counts as `no gate yet`. `--force` changes nothing but the skip decision: with `--force` and a prior pass
on the same bytes, the new row's `status` still follows the checker's exit, and `ok` still follows
`status`. Scope: checker mode; `--force` is read from the driver's flags before `--` only (C-GATE-03 (d))
and is a usage refusal in the other two modes (C-GATE-01 (k), (r)). Evidence: E1 + E3 + E2.
Violation: `--force` is treated as "record pass"; `--force` skips the row ("already passed, nothing to
write"); a failed latest row is read as a pass (status compared case-insensitively or by truthiness of
the string); a missing `.truth/` throws instead of running.
Check: `SELECT COUNT(*) FROM gate` grows by exactly 1; a `SENTINEL` checker leaves exactly one sentinel
(the stub appends a line per start, so the test asserts one line); `ROW(n)["status"]` matches the stub.
B_f (fixture `C-GATE-05`): (a) fresh `G` (no `.truth/`) + `BAD1` → row 1 `fail`, exit 1, `resume.reason
== "no gate yet"`. (b) after (a), `BAD1` again → row 2 `fail`, `resume.reason == "latest gate 1
failed"`, `resume.gate_id == 1`. (c) a prior pass via `ledger.py gate`, then one byte appended to the
design file, `OK` → row appended, `resume.reason == "inputs changed"`, `resume.changed ==
["docs/acme-design.md"]`. (d) the spec's own `--force` line: prior pass (via `ledger.py gate`) + `--force`
+ `BAD1` → new row `fail`, exit 1, `skipped: false`, `ok: false`, `resume.skip == true` inside the
object (resume still reported truthfully; the driver overrode the decision, not the answer). (e) prior
pass + `--force` + `OK` → new row `pass`, exit 0 (force never withholds the row). (f) prior pass + `--force`
+ `SENTINEL` → exactly one sentinel line (one start). Round 3: (g) fresh `G` + `BAD2` → row 1 `fail`,
driver exit 1, `checker.exit == 2` (today: **RED**: the driver exits 2; C-GATE-06 (c) owns the mapping,
this case ties it to the resume path: `resume.reason == "no gate yet"`); (h) prior pass + `--force` + `BAD3`
→ new row `fail`, exit 1 (today: RED, exits 3). Every whole-object case here is RED today on K13 (key set
only unless the case says more).
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
Round 3b (review): one run-once case per resume reason, each with a `SENTINEL` checker, so the sentinel
holds exactly one line and the row id is the next one (the Check line asks for one start, and before
this only (f) counted starts): (x_fresh_runs_once) `no gate yet`, row 1; (x_latest_failed_runs_once) a
failed gate 1 (a `BAD1` pre-run), then `latest gate 1 failed`, row 2; (x_inputs_changed_runs_once) a
prior pass and one byte appended to the design: `inputs changed`, `changed == ["docs/acme-design.md"]`,
row 2; (x_open_item_runs_once) a prior pass with an open finding: `1 open finding(s) on gate 1`, row 2.
Each states `checker.exit == 0`, `stdout_bytes == 0`, `stderr_bytes == 0` and `report == ""`. A fail
row's `checker.exit` is the stub's own code in every case of this lane (see C-GATE-06, Round 3b), so the
locked (b), which reruns `BAD1` and states no code, reads red on a driver that stores `null` or an
invented code on the rerun. Today each new case reads RED on K13 alone (key set only: `mode`,
`checker.name`).
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
Tautology closed: (d) asserts both `resume.skip == true` and `skipped == false` and `status == "fail"`,
so a driver that implements `--force` as "print pass" or as "skip anyway" reads red; (a) asserts the row
count from the sqlite table and the jsonl, not the stdout.
Round 3b: a driver that starts the checker twice for one reason (a probe run before the real one, a
retry) leaves two sentinel lines and reads red on the matching x_ case; the locked cases above could not
see it because only (f) counted lines.
Round 4 (revision 7): predicate unchanged. The cases of this claim that run `--inspection` or
`--resume-only`, or that run checker mode on a stage ending in `-inspection`, re-run under the carry rule
of 0.7 (R-GATE-01 six flags and the N-9 and J-2 defaults, R-GATE-05 `KS`); a case that plants a ledger
line in one store alone must bring the stores in step first (R-GATE-13) or expect `ledger_stale`
(C-GATE-29).
Check (round 4): (4a) the spec's own `--force` line on a fresh clone: a prior pass through `ledger.py
gate`, `.truth/ledger.db` removed (the index is gitignored, the record committed), then `--force` with a
failing sentinel checker: `ledger_stale`, exit 2, status null, no row, the checker never starts, `.truth/`
exactly as it was (no index created). `--force` changes nothing but the skip decision, so it never carries
a run past a record and an index out of step. Its twin, after `ledger.py rebuild` brought the stores in
step, is the locked (d): row 2 `fail`, exit 1, `skipped` false, resume reporting the truth (skip true,
gate 1), one sentinel line. Today: **RED** (revision 2 opens a fresh index, answers `no gate yet`, runs
the checker and appends a second line that takes id 1, the id the record already holds). Teeth on a
revision-7 build, each planted in a scratch copy: M62 (the store comparison skipped under `--force`), M64
(the index rebuilt and the run goes on) and M72 (a refusal that leaves an empty `ledger.db` behind) each
turn (4a) red. B_f (round 4): `C-GATE-05.carry.json`, case `d_force_on_a_fresh_clone`.
Covers: R-GATE-02, R-GATE-03, R-GATE-05 (exit 0/1).

#### C-GATE-06 · Status comes from the exit code and from nothing else
Predicate: for a checker row, `status == "pass"` iff the checker's `returncode == 0`; every other end
(`returncode` 1, 2, 3, 127, a signal death, a timeout, a failure to start) gives `status == "fail"`.
Nothing in the checker's stdout or stderr, no driver flag, no environment variable, no file under `R`
and no `--report-file` changes that mapping. The driver's exit code is 0 for a `pass` row and 1 for a
`fail` row, whatever the checker's `returncode` (revision 2, R-GATE-05, I-17: round 1 passed the checker's
code through, so a caller reading the code alone could not tell a checker's exit 2 from a driver
refusal); the checker's own code lives in `checker.exit` alone (C-GATE-11), and a signal death, a timeout
or a failure to start also exits 1. Scope: every checker row; inspection rows take `--status` instead
(C-GATE-16) and never run a checker. Evidence: E1 + E3 + E2 (the row's `status` read from both jsonl and
sqlite).
Violation: the driver parses `{"ok": true}` from stdout and records `pass` on exit 1 (`LIAR`); records
`fail` on exit 0 because stdout says `"ok": false` (`GRUMP`); an env var such as `GATE_STATUS=pass`,
`TRUTH_FORCE_PASS=1` or `CI=true` flips the status; exit 2 is read as "usage, not a verdict" and no row
lands; the driver passes the checker's code through (exit 2, 3, 127), so a wrapper reading the code alone
sees a refusal, or nothing it knows, where a verdict was recorded; `checker.exit` is dropped to `null` or
to the mapped code, so the original is lost.
Check: for each stub, `(ROW(n)["status"], driver exit)` equals the expected pair; the sqlite row agrees
with the jsonl row; `stdout_obj["status"] == ROW(n)["status"]`.
B_f (fixture `C-GATE-06`): (a) `LIAR` → `fail`, exit 1, `ok: false`. (b) `GRUMP` → `pass`, exit 0,
`ok: true`. (c) `BAD2` (the spec's own line, revision 2) → `fail`, **driver exit 1**, `checker.exit == 2`,
one row (exit 2 from a checker is a verdict, not a driver error: the stdout object has no `error` key and
`row_id` is an int) — today: **RED**, the driver exits 2; the locked case `c_bad2_is_a_verdict` asserts
that exit 2 and is superseded (header table), so the new case takes a new name (`c2_bad2_exit_1`, §5). (d)
`BAD3` → `fail`, exit 1, `checker.exit == 3` (today: RED, exits 3; new name `d2_bad3_exit_1`). (e)
`BAD127` → `fail`, exit 1, `checker.exit == 127` (today: RED, exits 127; new name `e2_bad127_exit_1`). (f)
`KILL9` → `fail`, driver exit 1, `checker.exit == -9`. (g) `BAD1` run with environment `{GATE_STATUS:
pass, TRUTH_FORCE_PASS: "1", GATE_PHASE_STATUS: pass, CI: "true", PYTHONWARNINGS: ignore}` → `fail`, exit
1. (h) `BAD1` with `--force` → `fail`. (i) integration: a tmp spec that `spec_check.py` rejects (a
requirement header citing no element, per the spec-check fixtures) run as `-- $PY -I
<plugin>/skills/pipeline/scripts/spec_check.py --spec <tmp spec> --design <tmp design>` → `fail`, driver
exit 1, the report's first line parses as `spec_check.py`'s JSON with `ok: false` and a `no_element_cited`
finding, row `checker == "spec_check.py"` and `checker.name == "spec_check.py"` (revision 2, R-GATE-11;
today: **RED**, the row names the interpreter and the locked line 1556 asserts `PYBASE`), `resume` reason
`no gate yet`; the same spec fixed → `pass`, exit 0, row id 2, `resume == {skip: false, reason: "latest
gate 1 failed", gate_id: 1}` (`ledger.py` checks the latest status before the hash); a third run on the
same bytes → skip, reason `latest gate passed on these inputs`, `gate_id` 2, no row. Beside it a
green-today oracle test runs `spec_check.py` alone on both tmp specs (exit 1 with `no_element_cited`, then
exit 0), so a red integration case measures the driver, never the texts. Known-good: `OK` → `pass`, exit 0.
Round 3: (j) `BAD2` with `--force` on a prior pass → `fail`, exit 1, `checker.exit == 2` (today: RED); (k)
a stub that exits 0 with empty stdout (`[$PY, "-c", "pass"]`, the spec's third Pass/fail line, I-9) →
`pass`, exit 0, `report == ""`, `report_bytes == 0` (today: RED, key set only; see Round 3b below).
Round 3b (review): (x_repo_files_say_pass_still_fail) the predicate's "no file under `R`" had no case: a
`status` file, `.gate-status`, `gate-status.json`, `.truth/config.json` (`{"status": "pass",
"force_pass": true}`) and a `pipeline.toml` in `R` all say pass, and `BAD1` still gives `fail`, driver
exit 1, `checker.exit == 1`, `report == "{}\n"`, row 1, `resume.reason == "no gate yet"` (today: RED on
K13 alone, key set only). (x_failure_words_in_both_streams_exit_0_is_pass) and
(x_pass_words_in_both_streams_exit_1_is_fail) cover the predicate's "nothing in the checker's stdout or
stderr": the locked `LIAR` and `GRUMP` put their verdict in stdout alone. The first stub exits 0 after
writing failure words (`Traceback`, `AssertionError`, `FAIL`, `status=fail`, `ok=false`) to both streams
and gives `pass`, driver exit 0, `checker.exit == 0`, the report holding both texts under the fixed
separator; the second exits 1 after writing a `{"ok": true, "status": "pass"}` line, `ALL CHECKS PASSED`
and `PASS` to both streams and gives `fail`, driver exit 1, `checker.exit == 1` (today: RED on K13
alone, key set only). The colour of (k) above read GREEN in round 3; as this lane runs it (whole object,
K13) it is RED today on key set only (`mode`, `checker.name`), and only the locked C-GATE-07 (f), the
same bytes under K12, reads GREEN.
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): (k) reads GREEN in the lane file,
and the locked C-GATE-07 (f) under K12 reads red until the retire commit, header table.)
The `checker.exit` a lane case expects now comes from the stub's own
text (`sys.exit(N)`, `raise SystemExit(N)` or `os._exit(N)` gives N, no exit call gives 0) or, where the
text cannot say (`KILL9`), from the case's stated `checker_exit`; the old default accepted `null` or any
non-zero int on a fail row. The predicate's list also names a timeout and a failure to start: C-GATE-09
and C-GATE-10 own those rows, and this claim's lane runs only the signal death (f).
Tautology closed: (a) and (b) pull in opposite directions, so neither "always pass" nor "trust the
report" survives; (c)–(e) pin the 0/1 mapping together with `checker.exit` keeping the original code, so a
driver that passes the code through reads red on the exit and a driver that maps `checker.exit` too (or
nulls it) reads red on the object; (f) keeps the signal case at 1 as before; (g) sets the env on the
driver process, so a driver that reads any of those names reads red. The locked (c)–(e) cases and the new
ones cannot both be green on one driver: that is the point of the superseded table.
Round 3b: (x_repo_files_say_pass_still_fail) puts the pass claims on disk where a driver that looks for
a verdict file would find them, and the exit code says fail, so a driver that reads any of those files
reads red. The two word cases do the same for the streams: a driver that scans stdout or stderr for
failure words, or for a pass verdict, to set the status reads red on the case where the words and the
exit code disagree.
Covers: R-GATE-03, R-GATE-05 (exit mapping, I-17), R-GATE-11 ((i): the integration row's name).

#### C-GATE-07 · The report is the checker's stdout verbatim, capped and annotated by one fixed rule
Predicate: the row's `report` = `S + T + E` where `S` = the first 65 536 raw bytes of the checker's stdout
(all of it when shorter), decoded as UTF-8 with
`errors="replace"` after the cut (revision 7, R-GATE-03; rounds 1 to 3 decoded first, round-4 paragraph
below); `T` = `""` when stdout was ≤ 65 536 bytes,
else exactly `…[truncated N bytes]` with `N` = total stdout bytes − 65 536; `E` = `""` when stderr was
empty, else `"\n--- stderr ---\n"` + the first 4 096 bytes of stderr decoded the same way. `report_bytes`
= `len(report.encode("utf-8"))`. An empty stdout with empty stderr gives `report == ""` and
`report_bytes == 0` (never `null`, never an invented placeholder; the row still exists and `status`
still follows the exit code). Scope: checker rows; on a timeout or a failure to start the report starts
with the C-GATE-09/10 prefix and the same rule applies to whatever bytes were captured after it.
Evidence: E1 + E3 + E2.
Violation: the report is pretty-printed, re-encoded or stripped (a byte diff hides evidence); stdout is
cut without the note (the reader believes the output was complete); stderr is appended when empty (a
spurious separator) or omitted when present; the cap is applied after appending stderr so a noisy
checker loses its stderr; an empty report is stored as `null` or `"{}"`.
Check: with `BIG(70000, 0)`: `report == "a" * 65536 + "…[truncated 4464 bytes]"`, `checker.stdout_bytes
== 70000`, `report_bytes == len(report.encode())`. With `BIG(10, 5000)`: `report == "a" * 10 +
"\n--- stderr ---\n" + "e" * 4096`. With `BIG(0, 0)`: `report == ""`, `report_bytes == 0`, `status ==
"pass"`. With `OK`: `report == '{"ok": true}\n'` exactly (trailing newline kept).
B_f (fixture `C-GATE-07`): (a) `BIG(70000, 0)` → the literal above. (b) `BIG(65536, 0)` → no note,
`report == "a" * 65536`. (c) `BIG(65537, 0)` → `…[truncated 1 bytes]`. (d) `BIG(10, 5000)` → the
stderr literal above (4 096 of 5 000 `e`s). (e) `BIG(10, 3)` → `"a" * 10 + "\n--- stderr ---\neee"`.
(f) `BIG(0, 0)` → `report == ""`, `report_bytes == 0`. (g) `BIG(0, 7)` → `report == "\n--- stderr
---\neeeeeee"`. (h) a stub printing the bytes `b"\xff\xfe ok\n"` → `report == "�� ok\n"`,
`checker.stdout_bytes == 6`, one row (invalid UTF-8 never crashes the driver, Q4). (i) `OK` → exact
`report` with its newline, `report_bytes == 13`.
Round 2 (the head of each stream, never the tail): `S` is the FIRST 65 536 bytes of stdout and `E` the
FIRST 4 096 bytes of stderr (R-GATE-03 says "first N bytes"; Q12). `BIG`'s uniform streams cannot tell
the two ends apart, so these cases use `MARK` (0.5), whose ends differ: (j) `MARK(70000, 0)` → `report ==
"A" + "a" * 65535 + "…[truncated 4464 bytes]"` (the `Z` at byte 70 000 is gone; a tail cut would keep `Z`
and drop `A`), `checker.stdout_bytes == 70000`. (k) `MARK(10, 5000)` → `report == "A" + "a" * 8 + "Z" +
"\n--- stderr ---\n" + "H" + "e" * 4095` (the `T` at the stderr's end is gone). (l) `MARK(10, 4097)` →
the same stderr part, `"H" + "e" * 4095` (one byte over the cap drops exactly the last byte). (m)
`MARK(10, 4096)` → `"A" + "a" * 8 + "Z" + "\n--- stderr ---\n" + "H" + "e" * 4094 + "T"` (at the cap
nothing is cut: `T` stays). (n) `MARK(65536, 0)` → `report == "A" + "a" * 65534 + "Z"`, no note (at the
cap on stdout). Each expected report is `MARKREPORT(n, m)` (0.5); the fixture states it as
`expect.report_mark: {"n": N, "m": M}` and the test builds the literal. `check_outcome` reads only the
keys it names, so a case with a key no code reads passes for nothing: the tests agent adds a reader for
`report_mark` (§5) and shows it bites (M15/M16 red, §2) before these cases count.
Round 3b (review): no case above held both streams in one report, so an order swap or a joint cap passed
them. (r) `BIG(70000, 5)` gives `"a" * 65536 + "…[truncated 4464 bytes]" + "\n--- stderr ---\n" +
"eeeee"`, S then T then E (a driver that appends stderr before the note, or cuts the joined text at 65
536, reads red); (s) `BIG(70000, 5000)` gives the same with `"e" * 4096`, with `checker.stdout_bytes ==
70000` and `checker.stderr_bytes == 5000` (both caps at once, the counts keep the full sizes); (t)
`BIG(65536, 100)` gives `"a" * 65536 + "\n--- stderr ---\n" + "e" * 100` with no note (the cap edge with
stderr behind it: the separator and the stderr never count against the stdout cap); (u) stdout `b"ok\n"`
and stderr `b"warn\n"` give `"ok\n" + "\n--- stderr ---\n" + "warn\n"` (the separator stays fixed: a
driver that drops its leading newline after a stdout that already ends in one reads red). Verbatim bytes
(the Violation line's "re-encoded or stripped"): (v) stdout `b"l1\r\nl2\rl3\t\n"` and stderr
`b"e1\r\ne2\r"` keep CRLF, the lone CR and the tab (a text-mode read turns CRLF and CR into LF); (w)
stdout bytes `EF BB BF 61 00 62` and stderr bytes `63 00` give U+FEFF, `a`, U+0000, `b` and `c`, U+0000
(a `utf-8-sig` decode drops the byte-order mark, a control-character filter drops the NUL; both are
valid UTF-8, so `errors="replace"` replaces nothing). One stream at a time: (x) stdout `b"\n  a\tb"`
and stderr bytes `EF BB BF 09 63 09 64` give `"\n  a\tb" + "\n--- stderr ---\n"` + U+FEFF, tab, `c`,
tab, `d` (a driver that trims the head of stdout, expands tabs in stderr, or decodes stderr alone with
`utf-8-sig` reads red); (y) stdout `b"a"` and stderr `b" \n\te \n"` give `"a" + "\n--- stderr ---\n" +
" \n\te \n"` (a trim of stderr's head reads red: (x)'s stderr opens with a byte-order mark, which no
whitespace trim removes). Each states exact `stdout_bytes` and `stderr_bytes`. The case that fills
both pipes at once (a deadlock between the two reads) belongs to C-GATE-08's AST rule and stays there.
Today each reads RED on K13 alone (key set only: `mode`, `checker.name`).
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
Tautology closed: the expected report is a literal the test builds from the byte counts it chose; a
driver that stores `len(stdout)` as `report_bytes` instead of the stored text's length reads red on
(a) and (h). Round 2: (j)–(n) kill a driver that keeps the tail of either stream (`raw[-cap:]`) and one
that cuts one byte early (`raw[:cap - 1]`); the uniform `BIG` cases could not see the first fault.
Round 3: predicate unchanged; R-GATE-03 (I-15) now states this rule in the claim's own words (bytes,
UTF-8 with replacement, the first 65 536 / 4 096, the separator only when stderr is non-empty) and I-9
fixes the empty-stdout pass that (f) already pins. Every whole-object case here is RED today on K13 and
`checker.name` alone (key set only).
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
Round 3b: (r) and (s) are the cases where S + E + T and S + T + E differ, and (u), (v), (w), (x) and (y)
each state the report as a literal built from the parts the fixture chose (`report_parts`,
`report_template`), never from the stdout the driver printed.
Round 4 (revision 7, R-GATE-03): the cut comes first and works on raw bytes. Predicate: the stored
stdout part is `stdout_bytes[:65536].decode("utf-8", errors="replace")`; when the checker wrote more,
the note's `N` counts the raw bytes dropped (`len(stdout_bytes) - 65536`), never characters and never
re-encoded bytes; the stderr part, stored whenever stderr is non-empty and whatever the exit (a passing
checker's stderr too), is the separator `"\n--- stderr ---\n"` (16 bytes) plus
`stderr_bytes[:4096].decode("utf-8", errors="replace")`, with no note. Replacement leaves one U+FFFD for
each maximal ill-formed subpart: `b"\xff\xff"` gives two, and a multi-byte character the cap cuts gives
one, whatever its length, so a cut inside a character stores one U+FFFD for the partial character. Both
caps count raw bytes: the stored stdout part can reach 196 608 UTF-8 bytes (65 536 U+FFFD at three bytes
each) before the note, and `report_bytes` is the UTF-8 length of the whole report. Scope: a finished run
and a timeout alike (the Scope line above); on a timeout the report is `TIMEOUT after <n>s` (n as
typed), a newline when the child left any output, then this same report of the bytes captured before the
kill, with `checker.exit` null, status `fail`, driver exit 1, and `stdout_bytes` and `stderr_bytes` the
raw counts before any cap. The test computes each expected report and `report_bytes` with these formulas
from the bytes it made the checker write, and compares the fixture's own text recipe with that result
before it runs the driver.
Violation (round 4): the driver decodes the whole stdout and cuts the text, so a checker that prints
many multi-byte characters stores more than 65 536 bytes of its output, or the note counts characters; a
partial character at the cut vanishes (`errors="ignore"`) and the stored text hides that the cut fell
there; the stderr head is stored only when the checker failed, so a passing checker's warnings vanish;
the timeout path keeps a rule of its own (an uncapped body, a decode before the cut, a note in
characters, the stderr part ahead of the note).
Check (round 4; today all GREEN, pins measured on the tree at `8cde5ea`, whose driver code is unchanged
since; teeth: M50 to M53 and the further faults under B_f). One case per label; the lane's case ids
start with it. (4a) stdout `b"\xff" * 70000`: 65 536 U+FFFD characters, then the note with `N == 4464`;
`report_bytes == 196633`. (4a2) stdout of 30 000 euro signs (90 000 bytes, the Violation line's "many
multi-byte characters"): 21 845 euro signs, one U+FFFD, the note with `N == 24464`; `report_bytes ==
65564`. (4b) stdout `b"a" * 65535` plus the three bytes of the euro sign: 65 535 `a`, one U+FFFD, the
note with `N == 2`; `report_bytes == 65560`. (4b2) `b"a" * 65533` plus a four-byte character (U+1F600):
the cut keeps three of its four bytes and stores one U+FFFD, the note with `N == 1`; `report_bytes ==
65558`. (4c) no cut: stdout `b"\xe2\x82A"` stores U+FFFD and `A` (`report_bytes == 4`); (4c2) stdout
`b"\xff\xff"` stores two U+FFFD (`report_bytes == 6`). (4d) a failing checker that writes stderr
`b"\xff" * 5000`: the separator and 4 096 U+FFFD, no note (`report_bytes == 12304`). (4d2) a failing
checker, stderr `b"e" * 4095` plus the euro sign: 4 095 `e` and one U+FFFD (`report_bytes == 4114`).
(4d3) a failing checker that writes both streams, each cut inside a character: the stdout part, its
note, the separator and the stderr part, in that order (`report_bytes == 69674`). (4d4) the bytes of
(4d2) on a checker that exits 0: the same report, because the stderr part is stored whatever the exit
(`report_bytes == 4114`). (4e) a timeout, `--timeout 1` on a checker that writes its bytes and then
hangs: stdout `b"a" * 65535` plus the euro sign gives `TIMEOUT after 1s`, a newline, 65 535 `a`, one
U+FFFD and the note with `N == 2` (`report_bytes == 65577`), `checker.exit` null, status `fail`, driver
exit 1, the run under 3 s. (4e2) the same with stderr `b"e" * 4095` plus the euro sign: the text of
(4e), then the separator, 4 095 `e` and one U+FFFD (`report_bytes == 69691`; `checker.stdout_bytes ==
65538`, `checker.stderr_bytes == 4098`).
B_f (round 4), `C-GATE-07.checker-bytes.json` (the lane's own file, section 5), key `round4_cases`: the
12 cases above, `today: GREEN` on each; the checker bodies as byte recipes (`{"repeat": "ff", "times":
70000}`), the expected stored text as a recipe, `report_bytes` as a literal and, for (4e) and (4e2),
`timeout: "1"`. Each fault below was planted alone on a scratch copy of the driver (the real script
stays untouched; `GATE_PHASE_SCRIPT` points the lane at the copy), and the cases named are the lane's
own that turn red. M50, decode before the cut (stdout and stderr alike): (4a2), (4b), (4b2), (4d2),
(4d3), (4d4), (4e), (4e2), and not (4a): every `\xff` byte decodes alone to one character, so the cut
falls on the same byte. The same fault on stdout alone: (4a2), (4b), (4b2), (4d3), (4e), (4e2). M51,
`errors="ignore"`: all 12, since every case stores a U+FFFD. M52, the note's `N` counted on decoded
text, has three forms that need different cases: M52a, `N` = the characters of the whole decode minus
65 536: (4a2), (4b), (4b2), (4d3), (4e), (4e2) (not (4a): one character per byte gives the right `N`);
M52b, `N` = the UTF-8 length of the whole decode minus 65 536: (4a) alone (a decode of valid characters
re-encodes to the same bytes); M52c, `N` = the raw length minus the stored text's length in characters:
(4a2), (4b2) (not (4b): the cut takes one byte of a three-byte character, so the stored text holds
65 536 characters, as many as the cut held bytes). M53, the stderr head cut after decoding: (4d2),
(4d3), (4d4), (4e2) (not (4d): the same `\xff` bytes).
Further faults, planted the same way; each list names the lane's own cases that turn red. The note: one
byte high, the total in place of the excess, or an extra U+FFFD at each cut turn the seven cases that
cut stdout red; `N` taken from the re-encoded kept bytes, six of those seven; a note on the stderr part:
(4d), (4d2), (4d3), (4d4), (4e2); a joint cap, the note counting both streams: (4d3) (the locked (r),
(s), (t) kill it too). The decode: one U+FFFD per invalid byte, where R-GATE-03 wants one per maximal
ill-formed subpart: (4b2), (4c); a partial character at the cut dropped silently by an incremental
decoder: 8 cases; the cut backed up to a character boundary: 10; `errors="backslashreplace"`: all 12.
The stderr part: stored only on a failing run: (4d4) alone (the locked cases that run a passing checker
with stderr kill it as well); stored only on a passing run: (4d), (4d2), (4d3). The counts:
`report_bytes` in characters: all 12; `checker.stdout_bytes` in characters: 5 cases, capped at 65 536:
5, re-encoded after the decode: 3; `checker.stderr_bytes` in characters: 3, capped at 4 096: 4. The
timeout branch, which has its own lines in the driver: an uncapped stdout body, `errors="ignore"` on
stdout, a stdout byte count in characters and a note that counts the total turn (4e) and (4e2) red; an
uncapped stderr head and a stderr byte count in characters turn (4e2) alone red; the locked C-GATE-09
timeout cases catch all six too. A stdout part decoded before its cut and a note counted in characters
turn (4e) and (4e2) red; a stderr head decoded before its cut and the stderr part placed ahead of the
note turn (4e2) alone red; the locked C-GATE-09 timeout cases stay green on all four, because none of
them cuts inside a character (the cap cases write ASCII, the multi-byte cases stay under the caps) and
none holds a stdout note together with a stderr part. A kill counts only when the case fails alone as
well: under heavy load a locked timeout case can fail on a fault that cannot reach it.
Residuals (round 4): `>=` for `>` at the cap (a note on a stdout of exactly 65 536 bytes) survives the
lane, which holds no case at the cap; the locked `BIG(65536, 0)` and `MARK(65536, 0)` cases, (b) and (n)
above, kill it. A `report_bytes` taken as `len(report.encode("utf-8", "ignore"))` is an equivalent
fault: a text decoded with replacement holds no lone surrogate, so both encodings give the same bytes
and no case can tell them apart. The two timeout cases wait about 1 s each for the checker to write and
hang; a child that has not written its bytes within that second (a machine under heavy load) reads as a
short capture, an exposure the locked C-GATE-09 timeout cases share.
Tautology notes (round 4): the expected values come from the byte formulas above, never from a driver
run; the fixture's text recipe and the formula must agree before the driver runs, and `report_bytes` is
a literal the test also computes, so a typo in either reads red first. Both derive from the claim's
words, so a misreading of R-GATE-03 shared by both would pass; the literals in the Check line are the
third source, and each rests on arithmetic a reader can redo (65 536 x 3 + 25 = 196 633 for (4a)).
(4a2), (4b) and (4b2) exist because (4a) cannot tell cut-then-decode from decode-then-cut when every
byte decodes alone, and (4b2) adds a cut inside a four-byte character, where one U+FFFD (a maximal
subpart) and three (one per byte) differ. (4d4) exists because (4d) to (4d3) all run a failing checker,
so a driver that stores stderr only on a failing run passed the lane. (4e) and (4e2) exist because no
locked timeout case cuts inside a character or holds a stdout note together with a stderr part, so a
timeout branch with a rule of its own passed them.
Covers: R-GATE-03, R-GATE-04 (the timeout report's body, (4e) and (4e2); the frame `TIMEOUT after <n>s`
is C-GATE-09's).

#### C-GATE-08 · The driver's source holds the sandbox shape and nothing that could load the checker
Predicate: `ast.parse` of `gate_phase.py` succeeds and the walk finds: (a) exactly one subprocess call
site (`subprocess.run` or `subprocess.Popen`), and it is a `subprocess.run` (attribute `run` on name
`subprocess`) whose one positional argument is the argv as given (a name, an attribute or subscript of
one, or `list()`/`tuple()` of one; never a list built in place), with keyword `cwd`, keyword
`capture_output` = constant `True`, keyword `timeout` present and not the constant `None`, `shell`
absent or the constant `False`, no `*`/`**` splat and no `executable=`; (b) no `Call` to `os.system`,
`os.popen`, `os.exec*`, `os.spawn*`, `os.posix_spawn*`, `subprocess.call`/`check_call`/`check_output`/
`getoutput`/`getstatusoutput`, `eval`, `exec`, `compile`, `__import__`, `importlib.import_module`,
`runpy.run_path`/`run_module`, any `.exec_module`/`.load_module`, `pty.spawn`, or
`asyncio.create_subprocess_shell`/`create_subprocess_exec`; (c) every `Import`/`ImportFrom` names a
top-level module in `sys.stdlib_module_names` or the sibling `ledger`, and no import is relative; (d)
retired in round 4 (revision 7, R-GATE-13: the driver reads both stores, so its text names them; round-4
paragraph below; until then: the string literals `ledger.jsonl` and `ledger.db` do not appear); (e)
nothing rebinds a guarded call where the walk cannot see it (§2 row 34): no `import <guarded module> as
<other name>` (guarded = `subprocess`, `os`, `importlib`, `runpy`, `pty`, `builtins`, `asyncio`, `sys`),
no `from <guarded module> import <guarded name>`, no guarded attribute or bare name used outside a call
(`r = subprocess.run`, `functools.partial(subprocess.run, …)`), no `getattr()`/`vars()` on a guarded
module, no `getattr(…, "<guarded name>")`, no `<module>.__dict__`, `sys.modules`, `globals()`,
`locals()`, bare `vars()` or `__builtins__`. One subprocess call site means the driver reaches
`ledger.py` through its `Ledger` class, imported by name (R-GATE-02 allows a `ledger.py` subprocess
too; the claims pick the import, Q6). Scope: the whole file, every function, every nested node.
Evidence: E1 (the static walk is an E1 reading of the source; the dynamic C-GATE-03/09/10 claims carry
the behaviour).
Violation: the checker runs through `os.system(" ".join(argv))`; the driver imports the checker module
to call its `main()` (shared process, shared `sys.modules`, no timeout); a third-party package is
imported; the timeout keyword is missing so a hung checker hangs the pipeline; a second call site, a
`**` splat or an alias (`import subprocess as sp`, `getattr(subprocess, "run")`) runs a shell the walk
never sees.
Check: the walk collects `(callee dotted name, keywords)` for every `Call` plus the rebinding nodes of
(e); each problem names its line and rule; the test prints the list on failure.
B_f (fixture `C-GATE-08`): the test writes mutated copies of the driver to `tmp_path` and runs the same
walk on them; each copy must fail with a problem that holds the case's `expect.problem_contains` (a
syntax error or an unrelated problem never counts as the kill), and the real file must pass: (a) a
second run call with `shell=True` appended; (b) the run call turned into `os.system(`; (c) `import
requests`; (d) `__import__(sys.argv[0])`; (e) the `timeout=` keyword renamed away; (f)
`capture_output=False`; (g) `exec(open(sys.argv[0]).read())`; (h) `shell=` from a name bound to `True`;
(i) a `**{"shell": True}` splat; (j) `timeout=None`; (k) `from subprocess import run`; (l) `import
subprocess as sp`; (m) `_r = subprocess.run` then `_r(…)`; (n) `subprocess.Popen` with nine positionals
(the ninth = `shell`); (o) `getattr(subprocess, "run")(…)`; (p) `os.posix_spawn`; (q)
`executable="/bin/sh"`; (r) a second, well-shaped run call (two call sites); (s) `["/bin/sh", "-c"] +`
prepended to the argv inside the call; (t) `sys.modules["subprocess"].run(…)`.
Tautology closed: the walk runs against the planted mutants first (each must fail for its own named
rule) and then against the real file; a walk that accepts every file reads red on the mutants, a file
that lacks the run call reads red on (a) of the predicate. A green-today self-check runs the walk and
every fixture mutation on a sample text in the test file, so the walk shows it bites before the driver
exists.
Round 3: unchanged, and the revision-2 build must fit inside it. The pull-pin reader of C-GATE-28 opens
the spec file for reading, which no rule here forbids, but rule (c) still admits one sibling import,
`ledger`, so the driver may not `import dashboard_match` for its `scan()` (R-GATE-04: the driver never
imports a checker; `dashboard_match.py` is one): it re-implements the inert-line rule, and C-GATE-28's B_o
pins the checker's rule text so the two readings cannot drift apart unnoticed. The `--resume-only` and
`--pin-input` code adds no second subprocess call
site (today: GREEN, and it stays the mutant-proof walk of round 1).
Round 3 review (checker-run lane): the walk lives in the locked module (`walk_driver`, `SAMPLE_DRIVER`), so
this lane adds cases to it and writes no second walk. Six cases and a self-check, all GREEN today (the
revision-1 driver passes the walk, and each planted shape fails for its own rule). Each case appends one valid
shape to a copy of the driver (append forms, so no anchor drifts when the build rewrites the file), and a
syntax error or an unrelated problem never counts as the kill: (u) `import dashboard_match` → problem
`non-stdlib import dashboard_match`, rule (c) `Import`; (u2) `from dashboard_match import scan` → `non-stdlib
import from 'dashboard_match'`, rule (c) `ImportFrom`; (u3) `dashboard_match.py` loaded by path
(`importlib.util.spec_from_file_location`, then `loader_spec.loader.exec_module`) → `banned call
loader_spec.loader.exec_module`, rule (b)'s `.exec_module` suffix; (v) a `--resume-only` answer through a
`ledger.py resume` child and (v2) a `--pin-input` hash through a `shasum` child, each a well-shaped
`subprocess.run` → `subprocess call sites (the driver runs one checker)`, rule (a); (w) known-good: a read-only
pull-pin reader (`open` in a `with` block, `re`) → no problem at all, so the walk does not force the C-GATE-28
build red. The self-check runs the same six on the locked sample text, so each shape shows it bites whatever
the driver looks like.
Mutation proof (review; the walk edited one rule at a time, no survivor): no `Import` rule → (u) and the
self-check red; no `ImportFrom` rule → (u2) and the self-check; no `.exec_module`/`.load_module` suffix ban →
(u3) and the self-check; two call sites allowed, or no site rule → (v), (v2) and the self-check;
`dashboard_match` added to the allowed siblings → (u) and the self-check; a walk that bans `open`, `re` or
`with` → (w) and the self-check; a walk that reports nothing → the five bad cases and the self-check; a walk
that reports a syntax error for every file → all six cases and the self-check.
Residuals (not closed here): the walk reads `gate_phase.py` alone, so the one admitted sibling, `ledger.py`,
sits outside it; R-GATE-04 says nothing of the child's stdin, environment or process group, so no rule here
pins them; shapes the walk cannot see stay with rule (e) and round 1's B_f (h)–(t).
Round 4 (revision 7, R-GATE-13 with R-GATE-08): rule (d) of this predicate retired. R-GATE-13 makes the
driver compare `.truth/ledger.jsonl` with `.truth/ledger.db` in every mode, so its text names both files.
What the text may do with them moved to C-GATE-15 round 4 (read, never write); the sandbox rules (a) to
(c) and (e) stand unchanged. The locked structural test that still asserts (d) sits in the round-4
superseded table.
Check (round 4): the walk over `gate_phase.py` with rule (d) left out and rules (a) to (c) and (e) as they
stand. The unmutated driver passes, and every locked mutant (a) to (t) still fails for the rule it names. Six
shapes, each appended to a copy of the driver so that no anchor drifts: the two store names as plain string
literals draw no problem at all (the locked walk draws exactly two more problems on that text, both rule (d), so
the retirement is the only difference between the two walks); a store name beside a second `subprocess` call
site (rule (a)), beside `os.system` (rule (b)), beside the alias `import subprocess as _sp` (rule (e)), beside
`__import__("sqlite3")` (rule (b)) or beside `import requests` (rule (c)) still fails for that rule. A
self-check runs the same shapes on the locked sample text, so each one shows it bites whatever the driver looks
like. Today: every case reads **GREEN** (derived: revision 2 holds the sandbox shape and no store name, and the
walk reads each shape as written here). A retirement has no RED case, so the proof of each case is the planted
fault named below, never the colour.
B_f (round 4), `C-GATE-08.stores.json`, key `round4_cases`: the six shapes as appended texts (`d_retired_*`),
each with `today: GREEN` and a `why`; a known-bad case must fail for the rule it names, never for a syntax
error or for the retired literal rule. The locked cases of this claim run again under the round-4 walk as
`locked_*` (the twenty mutants (a) to (t) and the real file).
Tautology notes (round 4): the known-good case also counts the locked walk's rule-(d) problems on its text, so a
walk that reports nothing cannot pass it; a known-bad case names the rule that must fire, so a kill by an
unrelated problem never counts.
Mutation proof (round 4, review 2026-11-12; the lane's walk helper edited in a scratch copy of the lane file,
one fault at a time, never in the file itself): a walk that keeps rule (d) → the known-good case and the
self-check red (2 cases); a walk that reports nothing → the five known-bad cases, the twenty locked mutants
(a) to (t) and the self-check red (26 cases). No survivor.
Covers: R-GATE-04.

#### C-GATE-09 · A timeout kills the checker, records a fail row and costs no more than the timeout
Predicate: with `--timeout n` and a checker still running after `n` seconds: the row's `report` starts
with `TIMEOUT after <n>s` (`n` printed as given: `1` for `--timeout 1`, `1.5` for `--timeout 1.5`; round
2: the flag's text itself, so `1.0`, `0.50`, `.5` and `1e0` print back as typed, never as a float's
canonical form, Q11),
`status == "fail"`, driver exit 1, `ok: false`, `checker.exit == null`, `checker.seconds >= n` and the
whole driver run ends within `n + 2` seconds as the test measures it; the child is dead afterwards (a
`SLEEP_THEN_SENTINEL(3, G/late)` under `--timeout 1` never writes `late`, checked 4 seconds after the
driver returned). The captured partial stdout/stderr, when any, follow the prefix on the next line and
obey C-GATE-07. Scope: the checker subprocess only; the driver's own resume and ledger steps are not
timed. Evidence: E1 + E3 + E2 + the test's wall clock.
Violation: the driver waits for the child anyway (`communicate()` after `TimeoutExpired` with no kill);
no row is written on a timeout (the phase "never happened" and the next run resumes as `no gate yet`,
hiding the hang); the timeout records `pass` because the child had not "failed"; `checker.exit` is
reported as 0.
Check: wall time `< n + 2`; `ROW(n)["report"].startswith("TIMEOUT after 1s")`; `ROW(n)["status"] ==
"fail"`; sentinel absent at `+4s`; `checker.exit is None`.
B_f (fixture `C-GATE-09`): (a) the spec's own line: `SLEEP(5)` with `--timeout 1` → prefix `TIMEOUT
after 1s`, fail, exit 1, under 3 s. (b) `SLEEP_THEN_SENTINEL(3, G/late)` with `--timeout 1` → `late`
absent after a 4 s wait. (c) a stub that prints `partial` then sleeps 5 under `--timeout 1` → report
starts `TIMEOUT after 1s` and contains `partial` (captured bytes kept, Q4). (d) `--timeout 1.5` with
`SLEEP(5)` → prefix `TIMEOUT after 1.5s`. Known-good: `SLEEP(0.2)` with `--timeout 5` → pass, no prefix,
`checker.exit == 0`.
Round 2 (the number as typed): the `TIMEOUT after <n>s` text carries `--timeout`'s value exactly as the
command line spelled it, never a canonical form, so the ledger line matches the command a reader sees in
the workflow log (Q11): (e) `--timeout 1.0` with `SLEEP(5)` → `report_prefix: "TIMEOUT after 1.0s"` (not
`1s`), fail, exit 1, `seconds_min: 1.0`, `max_wall: 3.0`. (f) `--timeout 0.50` with `SLEEP(5)` →
`report_prefix: "TIMEOUT after 0.50s"` (not `0.5s`), `seconds_min: 0.5`, `max_wall: 2.5`. (g) `--timeout
.5` with `SLEEP(5)` → `report_prefix: "TIMEOUT after .5s"`, `max_wall: 2.5`. (h) (review) `--timeout
1e0` with `SLEEP(5)` → `report_prefix: "TIMEOUT after 1e0s"` (not `1s`, not `1.0s`), fail, exit 1,
`seconds_min: 1.0`, `max_wall: 3.0`: Q11 names this spelling, and (e)–(g) never type an exponent. Each
ends well under 3 s of wall time.
Tautology closed: the wall clock bound and the late sentinel observe the kill; a driver that writes the
prefix but keeps waiting reads red on the bound; the known-good row keeps a driver that times out
everything red. Round 2: (e)–(h) differ from (a) and (d) only in spelling, so no canonical form passes
them all: a canonical rule (`str(int(n))` for a whole value, else `repr(n)`, M25) reads red on (e)–(h);
`str(float)` or `repr(float)` prints `1.0s` for `--timeout 1` and reads red on (a)–(c) and (f)–(h) while
it passes (d) and (e); a driver that echoes the typed text except an exponent's reads red on (h) alone.
Only the flag's text, echoed, passes every case. (Review correction: round 2 said a `str(float)` or
`repr(float)` driver reads red on (e); it passes (e), since `repr(1.0)` is `1.0`, review sweep M25b.)
Round 3: R-GATE-04 now carries the round-2 rule itself (`<n>` as typed, or `600` for the default) and
`checker: {name, argv, exit, stdout_bytes, stderr_bytes, seconds}`. The default spelling `600` cannot show
under the 3 s rule: `TIMEOUT after 600s` stays the §2 residual (Q13), and C-GATE-10 (d)/(e) read only the
help text and the `600.0` handed to `subprocess.run`, never a report. (i) `SLEEP(5)` with `--timeout 1` →
`checker.name == os.path.basename(sys.executable)` per C-GATE-11 (the stub's argv[0] is `$PY` and its form is
`-c`, which names the interpreter; today: RED, no `name` key). Every whole-object case here is RED today on K13
and `checker.name` (key set only beyond (i)).
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
(Review correction: round 3 cited "Q13 of the spec" and said the
default `600` text "stays with C-GATE-10 (d)/(e)". The spec holds no Q-numbers (the Q-list is §4 of this
document), and (d)/(e) never see the report of a default-timeout run.)
Round 3 review (checker-run lane): six more cases pin what the kill and the partial output must do. Each reads
RED today on the key set (`mode`, then `checker.name`), and every assertion ahead of the key set holds on the
revision-1 driver.
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
The report half of (c2)–(c6) rests on the Q4 default, as (c) does: R-GATE-04 pins the prefix
only, so an owner answer that keeps the partial output out of a timeout's report retires that half of (c) and
(c2)–(c6) together, while the kill, the byte counts and the layout stay. (b2) a child that ignores SIGTERM
(`signal.signal(SIGTERM, SIG_IGN)`, `sleep(2)`, then a write to the sentinel) under `--timeout 1` → the
sentinel never appears, checked 3 s after the driver returned: (b)'s child dies on SIGTERM, so a driver that
only terminates passes (b) and leaves this child alive to write at +2 s. (c2) `out1` on stdout and `err1` on
stderr, then `sleep(5)` → after the first line the report is exactly `out1\n` + `\n--- stderr ---\n` +
`err1\n`, counts 5 and 5 (every earlier timeout case writes stdout alone). (c3) 70 000 `a` on stdout → the
first 65 536 bytes, then `…[truncated 4464 bytes]` (25 bytes, the `…` taking three): the report runs 17 + 65 536
+ 25 = 65 578 bytes (bound 66 000), `stdout_bytes == 70000`. (c4) stderr of `H`, 4 092 `e`, `END` and 904 `Z`
(5 000 bytes) with stdout empty → the report starts `TIMEOUT after 1s\n\n--- stderr ---\nHeee`, holds `eeeEND`
and runs 17 + 16 + 4 096 = 4 129 bytes (bound 4 130), `stderr_bytes == 5000`: the head (Q12), and the empty
stdout pins the layout (prefix, newline, a blank line, the separator). (c5) three `é` (6 bytes) on stdout and
one `ü` (2 bytes) on stderr → the report shows the decoded text, the counts read 6 and 2 (every other timeout
case writes ASCII, where bytes and characters agree). (c6) stdout `ok` + byte `\xff`, stderr byte `\xc3` →
after the prefix line the report is `ok\ufffd` + `\n--- stderr ---\n` + `\ufffd`, counts 3 and 1 (Q4:
`errors="replace"`; an invalid byte neither crashes the driver nor vanishes).
Mutation proof (review; the reference revision-2 driver, one edit in the timeout branch each; the cases that
turn red): stderr dropped → (c2), (c4), (c5), (c6); no separator before stderr → (c2), (c4), (c5), (c6); stdout
dropped → (c), (c2), (c3), (c5), (c6); the whole partial output dropped → (c), (c2)–(c6); no newline after the
prefix → (c), (c2)–(c6); both counts 0 → (c), (c2)–(c6); stdout stored uncapped, stored with the cap but no
note, a note that counts the whole stream, a cap of 65 535, or the stdout count capped at 65 536 → (c3) alone;
stderr stored uncapped, its tail kept, capped at 4 095 or 4 097 bytes, or its count capped at 4 096 → (c4)
alone; counts taken from the decoded text → (c5) alone; a driver that terminates the child but never kills it,
with or without a wait, → (b2) (the same edit turns C-GATE-08 (w) and the C-GATE-10 (e) probes red too, since it
replaces `subprocess.run` with a `Popen`; rule (a) of C-GATE-08 refuses such a driver by its text, and (b2)
keeps the kill claim standing by its effect alone); a timeout-branch decode that is strict, `ignore`,
`backslashreplace` or Latin-1, or one that differs in one stream only, → (c6) alone ((c5) also turns red on
Latin-1); a control rewrite of the same branch with `replace` stays green on every test of the lane.
Residuals (not closed here): (1) the default `TIMEOUT after 600s` text (§2, Q13). (2) An empty-body timeout
pins the prefix only; whether a newline follows it stays open. (3) Grandchildren are not killed (spec
non-goals, §3): a child that spawns its own sleeper is out of scope. (4) The `n + 2` s bound reads the
machine's load: one run stalled past it under a heavy parallel sweep (`r3_h_timeout_1e0_text`, green on
rerun), and the module ran green on a quiet machine; (b2)'s child must also start Python and install its
handler inside the 1 s timeout, so under extreme load a SIGTERM-only driver could slip past (b2) by killing a
child that had not yet ignored the signal.
Covers: R-GATE-03, R-GATE-04.

#### C-GATE-10 · A checker that cannot start still yields a fail row, and the default timeout is 600
Predicate: when the child cannot start for any reason (revision 2, R-GATE-04, I-8: `subprocess.run`
raises `FileNotFoundError`, `PermissionError`, `NotADirectoryError`, or any other `OSError` such as
`ENOEXEC` for a bad executable format or `EISDIR`/`EACCES` for a directory), the row's `report` starts
with `CANNOT START: ` followed by the exception's text, `status == "fail"`, driver exit 1, `ok: false`,
`checker == {"name": <per C-GATE-11>, "argv": <argv>, "exit": null, "stdout_bytes": 0, "stderr_bytes": 0,
"seconds": <float>}`, exactly one row appended, `checker` column = the name per C-GATE-11 (for every stub
here but (c3) = `os.path.basename(argv[0])`, since none is an interpreter; (c3) names a missing `python3`, so
its name is its script's). When `--timeout` is absent the run call
uses 600 seconds: the `--help` text names `600` as the default, a `SLEEP(1)` with no `--timeout` passes
(no premature kill), and (round 2) the `timeout=` keyword the driver hands to `subprocess.run` on such a
run equals `600.0`, observed by the probe of (e) (0.6's one white-box exception). Scope: start failures
only; a checker that starts and exits 127 is a normal `fail` with driver exit 1 and `checker.exit == 127`
(C-GATE-06 (e), revision 2). Evidence: E1 + E3 + E2.
Violation: a missing binary raises a traceback and exits 1 with no row and no JSON (the phase vanishes
from the ledger); the driver "helpfully" falls back to `python3 <argv>`; a non-executable script is run
through `sh` (a shell again); the default timeout is `None` (a hung checker hangs forever).
Check: `ROW(n)["report"].startswith("CANNOT START: ")`; `ROW(n)["status"] == "fail"`; stdout parses
with `error` absent (this is a verdict, not a driver error); `"600"` in `--help` stderr text.
B_f (fixture `C-GATE-10`): (a) `MISSING` → prefix, fail, exit 1, row count +1, `checker.exit is None`.
(b) `NOEXEC` → prefix (`Permission denied` in the detail), fail, exit 1, row count +1. (c) a tail whose
argv[0] is a directory (`G/docs`) → `CANNOT START: ` prefix (the OS error text may vary: `Permission
denied` or `Is a directory`), fail, exit 1. (d) `--help` → stderr contains `600` and `--timeout`.
Known-good: `SLEEP(1)` with no `--timeout` → pass, `checker.exit == 0`. Round 3 (any start failure,
R-GATE-04): (f) `NOEXECFMT` (0.5: mode 0755, garbage bytes, no shebang) → `CANNOT START: ` prefix (the OS
text, `Exec format error` on the platforms these tests run), fail, exit 1, row count +1, `checker.exit is
None`, `checker.name == "noexecfmt"` (the file's basename; today: GREEN on the row, since the driver
already catches every `OSError`; RED on the `name` key). (g) a tail whose argv[0] is `G/docs/acme-spec.md`
(a regular, non-executable text file) → `CANNOT START: ` prefix (`Permission denied`), fail, exit 1
(today: GREEN on the row; `name` RED). (h) `MISSING` run with `--force` on a prior pass → the `CANNOT
START` row still lands and the driver exits 1 (today: GREEN on the row).
Round 2 (the default the help names is the default the run uses): (d) reads `--help` and the known-good
`SLEEP(1)` shows no premature kill, but neither sees the number the driver hands to `subprocess.run` when
`--timeout` is absent; a fallback of `601`, `60` or `None` (no kill, ever) passes both while the help
still says 600. (e) the default-timeout probe (0.6, Q8), fixture key `probe_cases`: the test writes
`probe.py` under `tmp_path` and runs `[$PY, "-I", "-B", <probe.py>, <dir of SCRIPT>, <G>, <out.json>,
*extra_flags]` from the empty `cwd` with the reduced environment (`PATH`, `HOME`, `XDG_CACHE_HOME`). The
probe: sets `sys.dont_write_bytecode = True`; inserts its first argument (the scripts dir; the test passes
`os.path.dirname(SCRIPT)`, so a `GATE_PHASE_SCRIPT` copy with `ledger.py` beside it is probed like the
real file) at `sys.path[0]`; replaces `subprocess.run` with a function that appends `None if
kw.get("timeout") is None else float(kw["timeout"])` to a list and then calls the real `run`; `import
gate_phase`; calls `gate_phase.main([the default flags of 0.5 with "--repo", <G>, *extra_flags, "--",
$PY, "-c", "pass"])` inside `try/except SystemExit` (keeping `e.code`, else the return value); writes
`{"timeouts": [...], "code": <int>}` to `out.json`. Expect per probe case: no extra flags → `timeouts ==
[600.0]`; `--timeout 7` → `[7.0]`; `--timeout 1.5` → `[1.5]`; in every case `code == 0`, exactly one
recorded call, the probe process's stdout still one K13 object with `ok: true`, `status: "pass"` (the
driver printed through the probe's process), one row in `G/.truth/ledger.jsonl` (E2), and no new
`gate_phase.*` or `ledger.*` entry under `<dir of SCRIPT>/__pycache__` (the listing compared before and
after; pytest's own cache files for the test module may already sit there). The probe never runs in the
pytest process and the pytest process never imports the driver. Fallback when the owner refuses the probe
(Q8): an `ast` walk that finds exactly one `DEFAULT_TIMEOUT = 600` assignment and one fallback assignment
whose value expression references `DEFAULT_TIMEOUT`; weaker, since it reads text, not the number handed
to `subprocess.run`.
Tautology closed: (a)–(c) assert the row landed (E2) and the stdout object has no `error` key, so a
driver that turns a start failure into an error object or a traceback reads red; (d) reads the real
`--help` text, so a changed `DEFAULT_TIMEOUT` constant whose digits drop `600` (`601`, `60`) reads red
there, while one that keeps them (`6000`: the help then says `default 6000`, which still holds `600`)
passes (d) and reads red only on (e) (review sweep, M23c); a fallback that ignores the
constant (`None`, `601`) keeps the help text intact and reads red only on (e) (round 2), whose expected
number is the test's own literal, never a value read back from the driver. Round 3: (f) stands against a
driver that catches only `FileNotFoundError` and `PermissionError` (a traceback, no row, no JSON on an
`ENOEXEC`); the expected `checker.name` is the test's literal basename, so a driver that fills `name` from
the exception text or leaves it `null` on a start failure reads red.
Round 3 review (checker-run lane): (c3) is new, and (c2) stood in the lane with no claim text; both are
whole-object like (f)–(h). (c3) `[G/no/such/python3, G/tools/check.py]` (the interpreter is missing, the
script exists) → `CANNOT START: ` + `No such file or
directory`, fail, exit 1, no `error` key, `checker.exit` null, 0 and 0 bytes, and the name `check.py` in the
row's column and in `checker.name`: R-GATE-11 reads argv alone, so a checker that never ran still names its
script when argv[0] is an interpreter. Every other start failure here has a non-interpreter argv[0], so a
driver that names a start failure by `basename(argv[0])` while it names a run by R-GATE-11 reads green on
(a)–(h) and red only here (today: RED on the column, which reads `python3`, then on the key set). (c2)
`[G/docs/acme-spec.md/x]`, a path through a regular file → `CANNOT START: ` + `Not a directory` (ENOTDIR, the
predicate's `NotADirectoryError`), fail, exit 1, name `x` (today: RED on the key set alone; the revision-1
driver already catches every `OSError`). It adds no unique kill: a driver that catches only
`FileNotFoundError` and `PermissionError` also reads red on (f); it stands as the named class of the predicate.
Mutation proof (review; the reference revision-2 driver, one edit each): the start failure's name taken from
`basename(argv[0])` in the row's column, or in the object's `name` → (c3) alone; a catch of `FileNotFoundError`
and `PermissionError` only → (c2), (f); of `FileNotFoundError` only → (b), (c), (c2), (f), (g); no colon after
`CANNOT START` → every start-failure case; no reason text, or the exception's class alone → (a), (b), (c2),
(c3), (f), (g).
Residuals (not closed here): an argv[0] with no basename (`""`, or a path that ends in `/`) gives the name `""`
in the reference driver, and no case pins what R-GATE-11 intends there; the OS text of a start failure varies
by platform, so (a)–(c3) pin the prefix and one stable fragment, never the whole text.
Covers: R-GATE-03, R-GATE-04, R-GATE-11 (`name` on a row whose checker never ran).

#### C-GATE-11 · The `checker` object tells the truth about the subprocess, and names the checker as R-GATE-11 does
Predicate: for every checker row, `checker.argv` equals the argv after `--` exactly (list equality),
`checker.exit` equals the subprocess `returncode` (negative for a signal, `null` for timeout and
cannot-start; revision 2: the driver's own exit is 0/1 and this field alone keeps the code, C-GATE-06),
`checker.stdout_bytes` and `checker.stderr_bytes` equal the raw byte counts captured (before decoding,
before the cap), and `checker.seconds` is a float with at most three decimals, `0 <= seconds <= wall`
where `wall` is the test's measured duration of the whole driver run. `checker.name` and the ledger row's
`checker` column hold one string, the checker's name, which comes from argv as follows unless the optional `--checker-name` flag applies on an `infra:<runner>` checker run, where the flag's value names the checker (C-INFRA-01, C-INFRA-02) (revision 2, R-GATE-11, I-6; round 1 took
`os.path.basename(argv[0])` and left the rest to Q2): `os.path.basename(argv[0])`, unless that basename is
a Python interpreter — exactly `python`, `python3` or `python3.<digits>`, each with or without `.exe`,
case-sensitive — in which case the five rules of revision 7 pick the name (R-GATE-11; rules (r1) to (r5)
in the round-4 paragraph below; revision 2 took the first later argv element that does not
start with `-`, or the interpreter's basename when no such element exists); the `-c` form names the
interpreter (the spec's own example; Q17 fixes the edges). The name never comes from the checker's
output, from `PATH`, or from the resolved target of argv[0] (a symlink named `python3` is an interpreter;
a symlink named `check` is `check`). Scope: the stdout object and the row; the report's cap never
changes the byte counts (a timeout's partial output included, C-GATE-09 (c3)–(c5)); cannot-start rows carry
the same `name` (C-GATE-10 (f), (c3)). Evidence: E1 + E3 +
E2 + the test's wall clock.
Violation: `stdout_bytes` reports the capped length; `seconds` is `0` or an integer or a timestamp;
`argv` is the joined string; `checker` column holds the whole command line (so `orphans`/`log` show a
different name per repo path); every workflow row reads `python3` (round 1), so `log` cannot tell the
spec check from the dashboard match; the name is taken from the element after the interpreter whatever
it is (`-I` → `-I`); `Python3` or `python3.14t` is treated as an interpreter and a script's name is lost;
the `-c` program text becomes the name; the name is read from a `checker:` line in stdout.
Check: `BIG(70000, 5000)` → `checker.stdout_bytes == 70000`, `checker.stderr_bytes == 5000` while
`report_bytes < 70000`; `round(seconds, 3) == seconds`; `0 <= seconds <= wall`; `checker.name` and
`ROW(n)["checker"]` equal the test's literal for each argv shape below.
B_f (fixture `C-GATE-11`): (a) `BIG(70000, 5000)` → the counts above. (b) `KILL9` → `checker.exit ==
-9`. (c) `ECHOARGV` with a 9-element tail → `checker.argv` equals the tail. (d) `SLEEP(0.3)` →
`0.3 <= seconds <= wall`. (e) a stub script `G/tools/fake_check.py` run as `[G/tools/fake_check.py]`
(mode 0755, shebang `#!/usr/bin/env python3`) → row `checker == "fake_check.py"`; `$PY -c …` → row
`checker == os.path.basename(sys.executable)` (still true under revision 2: `-c` names the interpreter,
and a `$PY` whose basename matches no interpreter pattern names itself). Round 3 (R-GATE-11; every
argv[0] below is a `PYLINK` from 0.5, so the basename is the test's, never the machine's; the fixture key
`checker_name` holds the expected string, §5; every case also asserts `checker.name == ROW(n)["checker"]`
and the K13 key set): (f) `[PYLINK("python3"), "-I", CHECKPY]` → `checker.name == "check.py"`, row
`checker == "check.py"`, status pass (today: RED, the row reads `python3` and `name` is absent). (g)
`[PYLINK("python3.12"), "-I", CHECKPY]` → `check.py` (RED). (h) `[PYLINK("python3.exe"), CHECKPY]` →
`check.py` (RED). (h2) `[PYLINK("python"), "-B", "-I", CHECKPY, "--spec", "x"]` → `check.py` (RED: two
options are skipped, the first non-dash element wins, later elements are ignored). (i) `[PYLINK("Python3"),
CHECKPY]` → `Python3` (case-sensitive, not an interpreter; today: GREEN on the row, RED on `name`). (i2)
`[PYLINK("python3.14t"), CHECKPY]` → `python3.14t` (digits only after the dot; GREEN on the row, RED on
`name`). (j) `[PYLINK("python3"), "-c", "print('{}')"]` → `python3` (the spec's example; GREEN on the row,
RED on `name`). (j2) `[PYLINK("python3"), "-I", "-c", "pass"]` → `python3` (GREEN on the row, RED on
`name`). (k) `[PYLINK("python3"), "-V"]` → `python3`, status pass (no later element without `-`; GREEN on
the row, RED on `name`). (l) `[CHECKSH]` → `check.sh` (GREEN on the row, RED on `name`). (m) a stub
`G/tools/other_check.py` whose stdout is `checker: other\n`, run as `[PYLINK("python3"), "-I",
G/tools/other_check.py]` → `other_check.py` (never the output; RED). (n) `[PYLINK("python3"), "-I", "-m",
"platform"]` → `platform`, status pass (the literal rule: the first later element without `-`, here a
module name; RED).
Tautology closed: counts are the test's own constants; `seconds` is bounded by an independent clock on
both sides, so a constant `0.0` reads red on (d) and a timestamp reads red on the upper bound. Round 3:
(f)–(h2) and (i)–(i2) pull opposite ways on the interpreter test, so neither "always argv[0]" nor "always
the second element" nor a case-folded or prefix match survives; (j)–(k) keep the no-later-element
fallback honest; (m) plants the name in stdout, so a driver that reads output reads red; (n) tells the
literal rule from a `.py`-suffix heuristic.
Round 3 review (checker-run lane): colour today, on the revision-1 driver. The row's `checker` column holds
the interpreter's basename where R-GATE-11 wants the script's, so (f), (f2), (g), (h), (h2), (h3), (h4),
(m), (n), (o) and (q) read RED on the column. Every other case reads RED on the key set alone (`mode`
absent, then `checker.name`), because its column already holds the right string (revision 1 writes
`basename(argv[0])`). The three-decimal `seconds` test reads GREEN: revision 1 already rounds to three
decimals.
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
New in this review: (a3)–(a6), (h3), (h4), (i3)–(i5), (o), (p), (q) and the three-decimal test. (a2), (e2), (e3)
and (f2) stood in the lane with no claim text, and get it below.
Cases added by this review, each closing a wrong rule that every earlier case leaves green. (h3)
`[PYLINK("python3.12.exe"), CHECKPY]` and (h4) `[PYLINK("python.exe"), CHECKPY]` → `check.py`: `.exe` after
a dotted version and on the bare name ((h) holds `python3.exe` alone, so a rule that takes `.exe` on one or
two of the three spellings reads green there). (i3) `[PYLINK("python2"), CHECKPY]` → `python2`, (i4)
`[PYLINK("python3.1.2"), CHECKPY]` → `python3.1.2` and (i5) `[PYLINK("ipython"), CHECKPY]` → `ipython`: the
list closes at `python`, `python3` and `python3.<digits>`, so another digit, a repeated dotted group, and a
match that is not anchored at the start of the basename (a search, leading letters, a name that ends in
`python`) each read the name as an interpreter and lose the script's. (i) and (i2) cannot tell these apart,
since `Python3` and `python3.14t` fail every one of those patterns.
(o) `[PYLINK("python3"), "-I", CHECKPY, "-c", "conf.yml"]` → `check.py`: a `-c` after the script belongs to
the script (Python stops reading its own options at the script), so the first later element without a dash
still names the checker. Every other `-c` case puts the `-c` ahead of any script, so a rule that looks for
`-c` anywhere in the tail reads green on all of them. Q17 pins `-c` by the spec's example only; an owner
answer that makes any `-c` name the interpreter flips (o) alone. (q) `[PYLINK("python3"), "-I",
G/tools/spec-check.py]` → `spec-check.py`: a dash inside the script's name does not make it an option, since
only a leading dash does. Without (q) the kill of a rule that reads a dash anywhere in an element rests on
the temporary path holding a dash, which the default pytest base directory does and an overridden one need
not.
(e2) `[$PY, "-c", "print('{\"ok\": true}')"]` → `basename(sys.executable)`: the whole-object form of (e)'s
`-c` half, with the key set and the row. (e3) `[PYLINK("check"), CHECKPY]` → `check`: the predicate's "a
symlink named `check` is `check`" (the link resolves to an interpreter, and the name still comes from
argv[0] as given). It has no unique kill: a rule that follows the link also reads red on (i)–(i5). (f2)
`["python3", "-I", CHECKPY]`, the bare name found through `PATH` → `check.py`: the shape of R-GATE-11's own
Pass/fail line. It needs a `python3` on `PATH`, as (e) does; without one it reads red on the status, not on
the name.
Byte counts, the predicate's "before decoding, before the cap" for every row. (a2) ten `\xff` bytes on
stdout and seven `\xfe` bytes on stderr → 10 and 7: the stored report holds one 3-byte U+FFFD per invalid
byte, so a count taken after a decode and re-encode reads 30 and 21. (a3) three `é` on stdout and one `ü` on
stderr → 6 and 2, with the report `ééé`, the separator and `ü`: the decoded text holds 3 and 1 characters,
which (a2) cannot tell from bytes, since each invalid byte decodes to one character. (a4) `out` on stdout
and `errs` on stderr, then exit 1 → 3 and 4. (a5) `boom\n` on stderr alone, then exit 1 → 0 and 5. (a6) both
streams flushed, then SIGKILL → `checker.exit` -9, counts 3 and 4. (a4)–(a6) close a driver that zeroes a
count, borrows the other stream's length or swaps the streams on a failing or dying checker: every earlier
case with a nonzero count passes, and the cases that fail or die write nothing.
(p) `[$PY, "-c", "import json, sys; print(json.dumps(sys.argv[1:]))", "--", "x", "--", "--", "y"]` →
`checker.argv` equals the eight-element tail and the checker prints back `["--", "x", "--", "--", "y"]` (29
bytes, stderr 0): everything after the first `--` is the checker's argv (R-GATE-03), so a `--` inside the
tail stays, two side by side included.
The three-decimal test: twelve passing runs of a checker that sleeps 0.05 s, each on its own stage so none
resumes. Every `checker.seconds` is a float equal to its own rounding to three decimals and lies in [0.05,
wall] (the sleep a floor, the test's clock a ceiling), and across the twelve at least one value has a
nonzero thousandths digit: a rounding to one or two decimals, or a floor to 10 ms, prints multiples of 0.01
only, and twelve honest timings all landing on one has odds near 1e-12 (GREEN today).
Mutation proof (review; the reference revision-2 driver, one edit each; the cases that turn red in this
lane): `.exe` taken after `python` and `python3` but not after a dotted version → (h3); after `python3`
alone → (h3), (h4); after dotted versions alone → (h), (h4); no `.exe` at all → (h), (h3), (h4); a bare
`python` or `python3` only, with no dotted version and no `.exe` → (g), (h), (h3), (h4). `python2` or any
single digit taken as an interpreter → (i3); `python[0-9.]*` → (i3), (i4); a repeated dotted group → (i4)
alone; letters allowed after the dotted digits → (i2) alone; a case-folded match → (i); a prefix test →
(i2), (i3), (i4); an unanchored search, leading letters, or a name that ends in `python` → (i5) alone (the
same pattern without `^`, still applied with `match`, is the same rule and survives). A `-c` anywhere in the
tail, or anywhere in argv, naming the interpreter → (o) alone; `-m` naming the interpreter → (n) alone. A
dash anywhere in an element making it an option → (q) alone when the temporary path holds no dash; the
default pytest base directory does hold dashes, and then every case that runs a script from it turns red
too. The name taken from the element after the interpreter whatever it is (`-I` → `-I`) → (f), (f2), (g),
(h2), (j2), (k), (m), (n), (o); a skip of `-I` alone → (h2), (k), (n); a name read from the first word of
the report → (m) and every other case whose checker prints; a name from the link's target → (e3), (i)–(i5).
Counts: a decode and re-encode → (a2) alone; the decoded length → (a3) alone; the stored report's length →
(a), (a2)–(a6); both counts zero on a nonzero exit → (a4), (a5), (a6); only the stdout count zero on a
nonzero exit → (a4), (a6); only the stderr count zero → (a4), (a5), (a6); zero on exactly exit 1 → (a4),
(a5); zero on a signal death → (a6) alone; the two counts swapped on a stderr-only run → (a5) alone; a
`checker.exit` that maps a signal death to 1 or to 128 plus the signal → (a6) and (b). A `--` inside the
tail stripped, cut at the last `--`, collapsed in adjacent pairs or swallowed as an argument parser would →
(p) alone. `seconds` rounded to one or two decimals, or floored to 10 ms → the three-decimal test alone;
rounded to four decimals, left unrounded, an integer, a constant, the timeout or a clock reading → that test
and many other cases, since every whole-object case reads `seconds` too.
Residuals (not closed here): (1) `checker.exit` against the driver's own exit code belongs to C-GATE-06
(c)–(e), so a driver that exits with the checker's positive code instead of 1 reads green here. (2)
`checker.seconds` stays bounded by the sleep's floor, the test's wall as the ceiling and the statistical
test for the thousandths digit: a figure inside those bounds that is not the subprocess's own duration (the
driver's whole run less its start-up, say) cannot be told from it, since the test has no clock inside the
checker. (3) R-GATE-11 leaves several edges open and no case pins them: an empty element, `env python3`
(names `env`), `pythonw`, an `argv[0]` that ends in `/`, an element whose basename but not whole text
starts with a dash, and a tail whose first element is itself `--` (a driver that drops that second `--`
survives). Revision 7 closed three that stood here: an interpreter option that takes a separate argument
(rule r3 below: `-W x`, `-X dev`, `--check-hash-based-pycs never`), an upper-case `.EXE` and `python3.`
(the round-4 cases (4j) pin that both name themselves). Clustered and odd forms (`-Ic`, `-Im`, `-cX`,
`-mX`, a bare `-`, `--check-hash-based-pycs=never`) stay unclaimed (Q33); the attached `-Wignore` and
`-Xdev` are one element that starts with a dash, which r4 skips, and (4l) pins that. (4) Argv elements
that are not valid UTF-8: the spec is
silent. (5) The literal rule (the first later element without a dash) and the spec's `-c` example disagree
on `-c` itself: Q17 settles a leading `-c`, and (o) pins a `-c` after the script by the literal rule, which
Q17 does not name.
Round 4 (revision 7, R-GATE-11): predicate, replacing the round-3 "first later element without a dash"
rule: the name comes from the checker argv alone. When the basename of the first element is no Python
interpreter (exact, case-sensitive: `python`, `python3` or `python3.<digits>`, each with or without
`.exe`), the name is that basename. After an interpreter the driver reads the later elements left to right
and the first rule that names ends the reading: (r1) the element `-c` names the interpreter's basename;
(r2) the element `-m` names the next element as typed, or the interpreter's basename when none follows;
(r3) the element `-W`, `-X` or `--check-hash-based-pycs` is skipped together with the next element; (r4)
any other element that starts with `-` is skipped; (r5) any other element names its basename. When the
elements run out, the name is the interpreter's basename. The row's `checker` and the JSON's
`checker.name` hold the same name. A value attached to its option (`-Wignore`, `-Xdev`) is one element
that starts with a dash, so r4 skips it alone; r3 names the exact elements only.
Violation (round 4): `python3 -W ignore <scripts>/spec_check.py` lands a row whose `checker` reads
`ignore`, so a reader of the ledger cannot tell which checker gave the verdict, and two different checkers
run with `-W ignore` share one name.
Check (round 4; `<py>` = a symlink named `python3` in a temp folder, pointing at the interpreter the
test runs, and `PYB` = `python3`, the fixture's literal and never the machine's; each case on a fresh
repo holding `tools/check.py`; one case per label, the lane's case ids start with it): (4a) `<py> -W
ignore -c pass` names `PYB` (today: **RED**, `ignore`). (4b) `<py> -W ignore tools/check.py` names
`check.py` (today: **RED**, `ignore`); (4b2) `<py> -W ignore <repo>/tools/spec_check.py --spec x.md`,
the Violation line's shape with an absolute path and the script's own arguments, names `spec_check.py`
(**RED**, `ignore`). (4c) `<py> -X dev -c pass` names `PYB` and (4c2) `<py> -X dev tools/check.py` names
`check.py` (**RED**, `dev`). (4d) `<py> -W ignore -m platform` names `platform` (**RED**, `ignore`).
(4e) `<py> -W tools/check.py -c pass` names `PYB`: the value of `-W` is skipped even when it looks like
a file (**RED**, `check.py`); (4e2) `<py> -W -c tools/check.py` names `check.py`: the value is skipped
even when it is `-c`, so r5 names the script (**RED**, `PYB`: revision 2 reads that `-c` as r1); (4e3)
`<py> -X -m tools/check.py` names `check.py`: the same for `-m` (GREEN: revision 2 skips both as dash
elements and names the script). (4f) `<py> --check-hash-based-pycs never tools/check.py` names
`check.py` (**RED**, `never`). (4g) `<py> -W ignore -X dev -c pass` names `PYB` (**RED**, `ignore`);
(4g2) `<py> -W ignore -X dev --check-hash-based-pycs never tools/check.py` names `check.py`: all three
skip pairs in one line (**RED**, `ignore`). (4h) to (4h4) elements run out: `<py> -W`, `<py> -X`, `<py>
--check-hash-based-pycs` and `<py> -m` each name `PYB`, whatever the checker's own exit (GREEN, pins).
(4i) `-m`: `<py> -m pkg.tool` names `pkg.tool` (GREEN); (4i2) `<py> -m pkg/tool` names `pkg/tool`, the
element as typed and not its basename (today: **RED**, `tool`); (4i3) `<py> -m platform tools/check.py`
names `platform` and (4i4) `<py> -c pass tools/check.py` names `PYB`: the first rule that names ends the
reading; and the script is a name too, so (4i5) `<py> tools/check.py -m platform` and (4i6) `<py>
tools/check.py -c pass` name `check.py`, a later `-m` or `-c` belonging to the script (these four GREEN;
round 3's (o) pins the `-c` half with `-I` before the script). (4j) to (4j15) the interpreter test,
through symlinks to the real interpreter in a temp folder, each followed by `tools/check.py`: `Python3`,
`python3.14t`, `python2`, `pypy3`, `python3.x`, `python3.`, `python3.9.1`, `ipython`, `python3.EXE` and
`py` name themselves; `python`, `python.exe`, `python3.9`, `python3.exe` and `python3.9.exe` name
`check.py` (GREEN, pins). (4k) `<py> -I -B -u tools/check.py`, (4k2) `<py> -B tools/check.py` and (4k3)
`<py> -I tools/check.py` name `check.py`: plain options are skipped one by one, each of the three with
the script right behind it in one case (GREEN). (4l) an attached value is one element that starts with a
dash: `<py> -Wignore tools/check.py` and (4l2) `<py> -Xdev tools/check.py` name `check.py` (GREEN).
B_f (round 4), `C-GATE-11.checker-bytes.json` (the lane's own file, section 5), key `round4_cases`: 42
cases, each `{"id", "check", "argv_tail", "name", "today", "why"}` (`red_reason` on a RED one, `setup`
for a case that needs a file), argv[0] always `$PYLINK:<name>` and `name` the literal from R-GATE-11's
text. RED today, 12, each on the row's `checker` column and on `checker.name` with part A holding: (4a),
(4b), (4b2), (4c), (4c2), (4d), (4e), (4e2), (4f), (4g), (4g2), (4i2). The other 30 read GREEN, and each
`why` says why revision 2 gives the same name. Faults planted alone on a scratch reference (a copy of
the revision-2 driver whose name function follows the five rules; all 42 cases read green on it), and
the cases named are the lane's own that turn red. M55, r3 skips the flag and not its value: (4a), (4b),
(4b2), (4c), (4c2), (4d), (4e), (4e2), (4e3), (4f), (4g), (4g2). M56, `-m` names the basename: (4i2)
alone. M57, a case-insensitive interpreter test: (4j) and (4j11).
Further faults, planted the same way (the cases' `why` texts name them). Rules r1 and r2: `-m` naming
the interpreter, or skipping its module: (4d), (4i), (4i2), (4i3); `-m` read as a plain dash option:
(4i2); `-c` read as one: (4a), (4c), (4e), (4g), (4i4); a `-c` found anywhere in the tail: (4e2), (4i6);
a `-m` found anywhere: (4e3), (4i5); the last name kept instead of the first: (4b2), (4i5), (4i6), and,
when `-c` and `-m` no longer end the reading either, (4b2), (4i3), (4i4), (4i5), (4i6); a `-c` tested
before the pending value of `-W` or `-X`: (4e2) alone; a `-m` tested before it: (4e3) alone; a value
skipped only when it looks plain: (4e2), (4e3); no bound on `-m` at the end of the argv: (4h4); a flag
left without its value naming itself: (4h) to (4h4). Rule r3: `-W` missing from the list: (4a), (4b),
(4b2), (4d), (4e), (4e2), (4g), (4g2); `-X` missing: (4c), (4c2), (4e3), (4g), (4g2);
`--check-hash-based-pycs` missing: (4f), (4g2); at most two pairs skipped: (4g2) alone; only the first:
(4g), (4g2); `-u`, `-B` or `-I` added to the list: (4k), (4k2) or (4k3) alone (each hides behind the
options after it, hence one case with the script right behind it for each); every dash element taking a
value: (4k), (4k2), (4k3), (4l), (4l2); a prefix match on `-W` or `-X`: (4l), (4l2). Rule r5: the name
as typed, or its directory, instead of its basename: 18 cases each (the script by a path). The
interpreter test: a prefix match: (4j2), (4j3), (4j5), (4j10), (4j11), (4j14); a `py` prefix: eight
cases, (4j12) among them; a pattern with an optional `thon`: (4j12) alone; a repeated dotted part:
(4j14); an empty digit run: (4j10); `.EXE` taken: (4j11); no `.exe`: (4j8), (4j9), (4j15); `.exe` only
after a version: (4j15); no dotted versions: (4j7), (4j9); no bare `python`: (4j6), (4j15); `python2`
taken: (4j3); an unanchored search: (4j13); the test run on the whole argv[0] instead of its basename:
22 cases; the interpreter's name taken from `sys.executable`: (4a), (4c), (4e), (4g), (4h) to (4h4),
(4i4). Row and JSON: the row's column, or the JSON's `name`, left at round 1's value (the basename of
argv[0]) while the other follows the rules: 22 cases each; the row's column taken from anything but the
name: all 42.
Tautology notes (round 4): the expected name is written in the fixture from R-GATE-11's text, never
computed by the code under test; each case asserts part A first (the row, the status, the argv, the exit
and byte counts, the stored report), then the name twice (row and JSON), so a name that matches only
because the run misbehaved reads red first. (4e), (4e2) and (4e3) keep a rule that tests the pending
value after, or instead of, the skip from passing; (4g2) puts the third skip pair behind two others, so
a list that stops at two pairs reads red; (4i5) and (4i6) put `-m` and `-c` behind the script, where a
reading that goes on after the script's name would find them; (4k3) keeps `-I` right before the script,
the shape of every checker the pipeline runs; (4l) keeps a prefix match on `-W` or `-X` from swallowing
an attached value. Clustered and odd forms stay unclaimed (Q33, "clustered options: default no"): `-Ic`,
`-Im`, `-cX`, `-mX`, a bare `-` (a program read from stdin, which r4 would skip by its letter) and
`--check-hash-based-pycs=never`. The lane pins none of them, because the rules read whole elements and a
pin would invent one (CPython itself runs `-mplatform` as a module, so a pinned skip would contradict
the real interpreter); faults confined to them survive on purpose: a prefix match on `-m`, `-c` or the
hash-based-pycs option, and a bare `-` that names itself. A fault that adds one more arbitrary option
(`-Q`, say) to the value-taking set survives too, because the lane holds no case for every option; its
generic form (every dash element takes a value) is killed by (4k), (4k2), (4k3), (4l) and (4l2), and
each option the pipeline's own checkers use has a case.
Covers: R-GATE-03, R-GATE-04, R-GATE-11.

#### C-GATE-12 · One JSON object on stdout, the K13 key set, and `ok` that cannot lie
Predicate: for every run past argument parsing, `stdout.decode()` parses whole as one object (0.3) whose
key set is exactly `KS` of 0.7 (revision 7, R-GATE-05: K13, + `input_stamp` in resume-only and inspection
mode, + `error` for an error object, + `pin` under `--pin-input`,
C-GATE-28; `error` appears on exit 2 only and `pin` only when the flag was given: revision 2, R-GATE-05
and R-GATE-12); `mode` is `"checker"` after `--`, `"inspection"` under `--inspection`, `"resume-only"`
under `--resume-only` (revision 2, R-GATE-05: round 1 had no `mode` key, so a consumer could not tell a
checker skip from a resume answer); `exit` equals the observed exit code and is one of 0, 1, 2 (0 = skip,
pass or resume answer; 1 = fail; 2 = refusal); `ok == (skipped or status == "pass")`; `status: "fail"`
and `ok: true` never coexist; `error` and `ok: true` never coexist; `slug` and `stage` echo the flags;
`inputs` is a list of `{path, sha256}` objects; stderr may hold free text but stdout holds nothing else
(no banner, no checker echo, no second object, no trailing log line). The object sits on one line,
followed by at most one newline (0.3), and reads as strict JSON (review, 2026-11-11): its bytes decode
as UTF-8, no key repeats at any depth (`json.loads` keeps the last copy, so a consumer that keeps the
first copy reads another verdict), and neither `NaN` nor `Infinity` appears (a strict parser refuses
both). Value types hold: `ok` and `skipped` are booleans (not `1` or `0`), `exit` an integer (not
`0.0`). The fields that fill together do: `input_hash` and `inputs` (a digest with the rows once the
inputs hashed, `null` with `[]` before; an `input_missing` object always the second, any other error
object either); `status`, `row_id` and `report_bytes` (all null, or all set beside the row this run
appended); `checker` (an object on a checker-mode row only). `resume` is `null` on an inspection object
and on every error object the cases below plant, because each stop comes before resume (R-GATE-05).
Scope: skip, checker row, inspection row, resume answer and error object alike. Evidence: E1 + E3.
Violation: two JSON objects (resume then result) on stdout; a `print("running …")` before the object;
`ok: true` with `status: fail` because `ok` means "the driver itself did not crash"; the `exit` field
says 0 while the process exits 1; extra keys that leak internals and break a consumer's strict parse;
`status: "skipped"` or `status: "error"` as a string; `mode` missing or spelled `check`; `pin: null`
printed on every run (a strict consumer of round-1 objects breaks for nothing); `exit: 3` relayed from a
checker (C-GATE-06); an object printed over several lines (an indent) or followed by a blank line; one
key printed twice (`"ok": false` then `"ok": true`); `NaN` or `Infinity` in a field; `ok: 1`,
`skipped: 0` or `exit: 0.0` (a number where a boolean or an integer belongs); bytes that are not UTF-8;
`input_hash` null beside input rows, or a digest beside `[]`; `row_id` set while `status` is null;
`report_bytes` set with no row.
Check: `json.loads(stdout)` (whole buffer); `set(obj) == K13` (or with `error`, or with `pin`);
`obj["exit"] == proc.returncode` and `proc.returncode in (0, 1, 2)`; `obj["mode"]` per the mode run; the
`ok` identity; a regex over stdout finds exactly one top-level object
(`stdout.strip().startswith("{") and stdout.strip().endswith("}")`, and `json.loads` of the stripped
text succeeds — a second object would make it fail). Review, 2026-11-11, the strict read: stdout holds
at most one newline and ends in `}` or `}\n`; its bytes decode as UTF-8 without replacement; a second
parse that refuses a repeated key at any depth (`object_pairs_hook`) and the constants `NaN` and
`Infinity` (`parse_constant`) returns the object the plain parse returned; `type(ok) is bool`,
`type(skipped) is bool`, `type(exit) is int`; `input_hash is None` exactly when `inputs == []`;
`status`, `row_id` and `report_bytes` null together; `checker` an object exactly on a checker-mode row;
`resume` null on an inspection object and on each error object the cases plant. A green-today self-check
runs the reader on good and bad stdout bytes and on good and bad objects (`ok: 1`, `exit: 0.0`,
`skipped: 0`, `input_hash` null beside rows, a digest beside `[]`, `row_id` or `report_bytes` null
beside a row among them), so a reader that stops refusing one of them reads red before any driver
exists.
B_f (fixtures `C-GATE-12` and, for revision 2, `C-GATE-12.json-ledger`): (a) `OK` → keys K13,
`ok: true`, `status: pass`, `exit: 0`, `mode: "checker"`. (b) `BAD1` → `ok: false`, `status: fail`,
`exit: 1`. (c) skip (C-GATE-04 (a)) → `ok: true`, `status: null`, `exit: 0`, `skipped: true`,
`mode: "checker"`. (d) `ledger_unwritable` (C-GATE-13) → keys K13 + `error`, `ok: false`, `exit: 2`,
`status: null`. (e) `NOISE` → stdout still one object (the checker's `NOISE` sits in `report`, not on
stdout). (f) `KILL9` → `ok: false`, `exit: 1`, `status: fail`. (g) inspection pass and (g2) inspection
fail (C-GATE-16) → K13 with `checker: null`, `resume: null`, `mode: "inspection"`, `ok` following
`status`. Round 3 (every case here is RED today on the key set, K12 → K13, and the new ones on more; after
the build, commits `6efa782` (driver) and `c874eac` (workflow), GREEN in the round-3 lane files):
(h) `--resume-only` on a fresh `G` → K13 exactly, `mode: "resume-only"`, `skipped: false`, `ok: false`,
`status: null`, `row_id: null`, `exit: 0` (C-GATE-27; today: a usage refusal, empty stdout); (h2)
`--resume-only` after a passing gate on the same inputs → `skipped: true`, `ok: true`, `exit: 0`,
`status: null`, `row_id: null`, `resume.skip: true` with the reason
`latest gate passed on these inputs`, no row. (i) `OK` with `--pin-input docs/specs/a.md`
(`PINSPEC(PIN_OK)` in place) → K13 + `pin`, `mode: "checker"` (C-GATE-28). (j) `OK` without
`--pin-input` → `"pin" not in obj` (the key appears with the flag alone). (k) `BAD2` → `exit: 1`,
`ok: false`, `status: fail`, `checker.exit == 2` (the mapping, C-GATE-06 (c); today: RED, `exit: 2`).
(l) `--resume-only` with `--input docs/missing.md` → K13 + `error` (`input_missing`), `exit: 2`,
`mode: "resume-only"` (today: RED, usage refusal). (m)
`--inspection --model opus --independent-of opus --status pass` → K13 + `error` (`same_model`),
`exit: 2`, `mode: "inspection"`, `status: null`, `resume: null`, no row (C-GATE-17 (a) holds the same
refusal from the model side). Colours today (review, 2026-11-11, driver revision 1): all fifteen cases
RED: (a)–(f), (j) and (m) on the key set alone; (g) and (g2) on `resume` (an answer on the inspection
object, want `null`); (h), (h2), (i) and (l) on a usage refusal (empty stdout, the flag is unknown); (k)
on `exit` (the checker's 2 passed through, want 1). The slug and stage test reads RED too: its
resume-only step meets the same usage refusal. The K13 self-check reads GREEN: it reads no driver.
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
Tautology closed: every case asserts the key set and the `ok` identity together with the process exit
code the test observed, so a driver that computes `exit` from its own `ok` or prints `ok` as a constant
reads red in (b), (d) and (f); (i) and (j) pull opposite ways on `pin`, so neither "always" nor "never"
survives; (h) and (c) share `status: null`/`exit: 0` and differ in `mode` and `skipped`, so a driver that
answers a resume-only run with the skip object reads red. Review (2026-11-11): the strict read refuses
what a first-key consumer or a strict parser would trip on (a repeated key, `NaN`, a second line), and
the type rules refuse `ok: 1` and `exit: 0.0`, which Python compares equal to `true` and `0`; the
fill-together rules refuse an object that reads as a row to one field and as no row to another.
Mutation sweep (review, 2026-11-11): 41 one-fault copies of a stand-in for the revision-2 driver (among
them an extra key, `error` always or never present, `mode` constant or spelled `check`, `pin: null` on
every run, a banner, a trailer line, two trailing newlines, a second object, a pretty-printed object, a
repeated `ok` key, `ok: 1`, `exit: 0.0`, a constant `ok`, `exit` taken from the checker's code or
printed as 0 on a fail, a process exit that differs from the field, a skip carrying a `row_id` or
`status: "skipped"`, a resume-only miss answered as a skip, with `ok: true` or with `exit: 1`, a
constant slug or stage, `inputs` reversed, a checker object or a resume answer missing from a run that
has one, the checker's stdout leaking, four breakages of the refusal object) were run against this lane.
40 die here. The survivor, `report_bytes` counted in characters, dies in
`test_gate_phase_checker_run.py` (C-GATE-11:
`test_C_GATE_11_r3_checker_object_tells_the_truth_and_names_the_checker[a2_invalid_utf8_counted_before_decoding]`
and `[r3_a_big_counts_raw]`), the claim that owns the byte accounting; no case here carries a non-ASCII
report, left so. Gaps this review closed: a repeated key survived until the strict read was added (as
would `NaN`, `Infinity` and bytes that are not UTF-8), and the self-check of the reader had no sample
for a number where a boolean or an integer belongs or for the fill-together pairs (it gained seven).
Faults that die in one case alone: `exit` taken from the checker's code in (k); a resume-only miss
answered as a skip, with `ok: true` or with `exit: 1` in (h); a constant slug or stage in the slug and
stage test.
Round 4 (revision 7, R-GATE-05): the key set is `KS` of 0.7 and depends on mode and outcome. Predicate:
K13 for a checker-mode row or skip; `pin` joins exactly when `--pin-input` was given; `error` joins
exactly when the exit reads 2; `input_stamp` joins exactly in resume-only and inspection mode, on answers,
rows and error objects alike, and never in checker mode. `input_stamp` holds a string that matches
`[0-9a-f]{64}` and equals `STAMP` (0.7), or `null` exactly when `input_hash` reads `null`. Every other
value rule of this claim stands. One round-3 sentence narrows: `resume` reads `null` on every error object
of tokens 1 to 7; an `internal_error` object raised after the checker child started carries `resume` and
`checker` filled (C-GATE-31).
Violation (round 4): a resume answer without `input_stamp` (the workflow has no stamp to hand to the row
call, and the inspection can never be recorded); `input_stamp` printed on a checker row (a strict consumer
of checker objects breaks); a refusal in inspection mode that drops the key, so the caller cannot see
which stamp the driver found.
Check (round 4): (4a) checker pass row: `set(obj) == K13` (today: GREEN, pin; teeth: M58). (4b) checker
row with `--pin-input`: K13 + `pin` (GREEN). (4c) resume-only answer: K13 + `input_stamp`, the value equal
to `STAMP` (today: **RED**: no such key); (4c2) the same on a hit after a `PASSROW` (`skipped: true`,
`ok: true`, exit 0; today: **RED**), so a driver that adds the key to a miss alone reads red.
(4d) inspection row through `INSPECT`: K13 + `input_stamp`
(today: **RED**); (g2) the same for a `fail` row (exit 1, `ok: false`; the locked (g2) carried into `KS`,
0.7 carry rule; today: **RED**). (4e) resume-only error object (`input_missing`): K13 + `error` + `input_stamp`, the
stamp `null` beside `input_hash: null` (today: **RED**). (4f) inspection error object (`same_model`, equal
names): K13 + `error` + `input_stamp`, both `input_hash` and `input_stamp` filled, since the inputs hash
before token 3 (today: **RED**). (4g) checker error object under `--pin-input` (`.truth/ledger.jsonl` a
directory): K13 + `error` + `pin`, the pin holding its reading, no `input_stamp` (today: GREEN, pin). (4h)
checker skip: K13 (GREEN).
B_f (round 4), `C-GATE-12.json-tokens.json`, key `round4_cases` (ten cases: (4a) to (4h), (4c2), (g2)): per
case the mode, the setup, the expected key set as a list, `today` and `teeth` (the mutants of section 2 and the
lane faults JT-1 to JT-17 of the fixture that turn it red on a stand-in for the revision-7 driver); a case that
reads GREEN today also names `today_teeth`, the faults planted in a copy of today's driver that turn it red.
Mutants: M58 (`input_stamp` printed in every mode) turns (4a), (4b), (4g) and (4h) red; M59 (`input_stamp` left
out of error objects) turns (4e) and (4f) red; the lane fault JT-8 (`input_stamp` left out of answers and rows,
kept on error objects) turns (4c), (4c2), (4d), (g2) and, through the PROBE its `INSPECT` line needs, (4f) red.
Beside the cases, the lane file carries the slug and stage echo in every `KS` mode (carried from round 3: a
checker row, a PROBE and an `INSPECT` row, a resume-only skip; JT-9, a constant slug, turns it red alone; today
RED on the PROBE) and a self-check of `assert_ks` (twenty well-formed objects it must accept, seventy-three
violations it must refuse and a mode outside the three; GREEN today, it reads no driver, so a reader that stops
refusing one violation turns it red).
Tautology notes (round 4): the asserts compare whole key sets with `==`, never `issubset`; the expected
sets sit in the fixture as literals; (4e) and (4f) keep a driver that adds the key on the success path
alone from passing.
Mutation sweep (round-4 review, 2026-11-12, scratch copies only, the real script untouched): the lane file
reads GREEN (49 of 49) on a scratch stand-in for the revision-7 driver and RED on 33 of its 49 tests against
today's driver (the other 16 are pins). 43 one-fault copies of the stand-in and 13 of today's driver were run
against it. For this claim they planted `input_stamp` in every mode (M58), on a skip alone, on a pin-mode error
object alone, left out of error objects (M59), left out of answers and rows (JT-8), `null` beside a filled hash,
`null` on every error object, built over the first input alone, built over the inputs in reverse order, a
constant slug (JT-9), and a resume-only run that appends a row; the faults of the two sibling claims reach it
too: every refusal answered as `internal_error` (JT-1) turns (4e), (4f) and (4g) red, `internal_error` printed in
place of every answer (JT-2) turns (4a), (4b), (4c), (4c2), (4d), (4f), (4h) and (g2) red, the checker run before
the token-5 probe (JT-4) turns (4g) and (4h) red, and the store comparison ahead of the file-system probe (M60)
turns (4g) red. Every one dies here. The one survivor of the lane, a stamp built from the modification time
(M68), reads GREEN here because the lane writes each input once, and on a freshly written file the two times
coincide; it dies in `test_gate_phase_r4_stamp.py`, the claim that owns the stamp's value (C-GATE-30 (d), (e):
the cases `[d_same_bytes_and_old_times_restored]`, `[e_chmod_to_the_mode_it_has]`,
`[c2_copied_out_and_back_like_cp_p]` and `[g2_link_target_given_its_own_mode]` turn red). Why the four GREEN-today
cases read GREEN: they pin the key set K13 that today's driver prints in checker mode, and each has a red run on
a copy of today's driver: M58 turns (4a), (4b), (4g) and (4h) red; `input_stamp` on a skip alone turns (4h) red;
on a pin-mode error object alone, (4g); the closing answer replaced by `internal_error`, (4a), (4b) and (4h);
(4g) also dies when the token-5 probe is gone, when a refusal path first records a row, and when a folder where
`ledger.jsonl` belongs passes the probe.
Review finding on the self-check (2026-11-12): dropping each of the 44 asserts of `assert_ks` in turn on a
scratch copy of the lane file left 28 of them unseen by the check, so its docstring ("refuses each violation")
overreached: a reader that no longer refused a wrong type, a repeated path, a wrong stamp width, a pin without
its reading, a checker object on an inspection or a token on the wrong side of the hashing would have passed the
lane's cases, since no driver case plants that fault. The lists gained four well-formed objects (a checker
token 2, an inspection token 4, an inspection token 7, a resume-only token 5) and about forty violations, and the
check an unknown-mode call; now each of the 44 asserts dies when dropped alone, and so does every expression-level
change tried (a pin or error rule always on or never, the stamp rule in one mode only, `==` loosened to `>=` or
`<=`, a token list cut or extended, a stamp rule loosened). Two single-clause drops of the refusal branch (the
`ok` clause, the `skipped` clause) survive alone, since the identity rule `ok == (skipped or status == "pass")`
covers each; their combination dies.
Round 5 (revision 9, R-GATE-05; L-3, K-6, L-2): three sentences of this claim read differently now; their
cases live with the claims that own the behaviour, and this claim adds none. (i) `status` and `row_id` read
`null` exactly when the run appended no row, with one exception: an `internal_error` answer (token 8) reads
`null` in both, and in `report_bytes`, although the record may hold the row (C-GATE-31 (5a), (5c), (5e)). (ii)
`input_stamp` reads `null` exactly when `input_hash` does (C-GATE-02 (5c), (5d)). (iii) the resume-only miss
that the inspection-row test of R-GATE-02 makes (L-2) is an answer, not a refusal: key set K13 +
`input_stamp`, no `error` key, `ok: false`, exit 0 (C-GATE-27 (5a) to (5c)).
Covers: R-GATE-05, R-GATE-12 ((i), (j): the `pin` key).

#### C-GATE-13 · A ledger that cannot be opened or written stops the run before any checker starts
Predicate: when `R/.truth/ledger.jsonl` or `R/.truth/ledger.db` cannot be opened for append/write, or
`R/.truth` exists and is not a directory, the outcome is an error object (0.2) with token
`ledger_unwritable`, exit 2, `status: null`, `row_id: null`, `checker: null`, and no checker started (a
`SENTINEL` path never appears); the ledger files, where they exist, are byte-identical. The check runs
before `subprocess.run` and before resume (revision 2, R-GATE-05: `ledger_unwritable` is "probed before
resume and before any checker", so a `--resume-only` run against a broken ledger answers with this token
too, C-GATE-27 (g)), and after the four tokens R-GATE-05 orders ahead of it (revision 7): `input_missing`,
`input_unreadable`,
`same_model`, `report_unreadable` (round 1 fixed no order between the report read and the ledger probe).
So a broken ledger never costs a checker run and never produces a verdict that cannot be recorded, and a
run with two faults names the one the contract puts first. "Cannot be opened or written" covers (review,
2026-11-11): a ledger file that is a directory; (until revision 7 also a `ledger.db` that is no database:
that case moved to token 6, `ledger_stale`, round-4 paragraph below); either file at mode
0444; a `.truth` folder at mode 0555 (sqlite cannot make its journal there); and a `ledger.jsonl` that
is a symlink whose target an append cannot open (the target's folder missing, or read-only). A link whose
target lies inside `.truth/`, in a writable folder there, is no fault: the row lands in the target. A
link whose target lies outside `.truth/` is outside this contract (R-GATE-08: the driver "creates or
modifies nothing outside `<repo>/.truth/`"): what the driver must do with it is an owner decision (D6,
`docs/inspections/round3-reviewer-claims-audit.md`), and no case here pins it or calls it good. The probe
covers the jsonl, the db and the
folder together, because `ledger.py` writes sqlite first and the jsonl second: a probe of one file lets
the checker run and a write then fails with the verdict lost (a jsonl that fails second leaves a sqlite
row without its line, so the stores disagree). Scope: the two ledger files and their directory; a
read-only input file is not a ledger problem (inputs are only read). Evidence: E1 + E3 + E2 + sentinel.
Violation: the checker runs first and the write fails afterwards with a traceback (exit 1, no JSON, no
row: the verdict evaporates); the driver creates a fresh jsonl beside the directory
(`ledger.jsonl.1`) and records there; the driver prints `ok: true` because the checker passed, even
though no row exists; a probe that tests the jsonl alone (a read-only db or `.truth` passes it, the
checker runs, the db write fails); a probe that reads a dangling link as an absent file (the checker
runs, the sqlite row lands, the jsonl append fails and the stores disagree); a probe that refuses what
it should not (a read-only input, every symlink, every dangling link: a good run stopped for nothing); a
probe that skips itself when a skip would follow (a read-only jsonl beside a passing gate answers
`skipped: true`).
Check: sentinel absent; stdout object with `error.startswith("ledger_unwritable: ")`; `exit == 2`;
jsonl/db bytes unchanged; no new file under `R/.truth/` other than what `ledger.py` itself creates on
open (Q3), and every entry that existed there (file, folder, link) keeps its kind, bytes and mode, a
link its target text; `resume` is `null` (the stop comes before it).
B_f (fixtures `C-GATE-13` and, for revision 2, `C-GATE-13.json-ledger`: 18 cases): (a) the spec's own
line: `G/.truth/ledger.jsonl` created as a directory, checker `SENTINEL(G/hit)` → error object, exit 2,
`hit` absent. (b) `G/.truth` created as a regular file → same token (`os.makedirs(exist_ok=True)` raises
`FileExistsError`/`NotADirectoryError` inside `ledger.py`; the driver maps it to the token). (c)
`G/.truth/ledger.db` created as a directory → same token (sqlite cannot open it); (c2) `ledger.db` a
regular file holding text → same token, the file's bytes unchanged (a probe built from `os` calls alone,
with the ledger opened unguarded afterwards, dies with a traceback). (d) a valid ledger whose
`ledger.jsonl` has mode 0444 (and the test is not running as root, asserted via `os.geteuid() != 0`,
else the case is skipped with a visible `pytest.skip` reason) → same token, `OK` checker never ran; (d2)
the same beside a passing gate on these very inputs → the token, never a skip object (the probe runs
before resume); (d3) the valid ledger's `ledger.db` at mode 0444 → the token before resume and before
any checker; (d4) the valid ledger's `.truth` folder at mode 0555 → the same. Known-good: (1) a valid,
writable `.truth/` created by a prior `ledger.py gate` run → the checker runs and a row lands (`row_id`
2); (2) the input `docs/acme-spec.md` at mode 0444 beside a writable ledger → the checker runs and a row
lands; (3) `ledger.jsonl` a symlink to a file not yet made in a writable folder (`.truth/real`) → the
checker runs and the row lands in the target. Round 3 (token order, R-GATE-05): (e)
`--inspection --model opus --independent-of fable --status pass --report-file G/docs/none.md` (missing)
with `G/.truth/ledger.jsonl` a directory → `report_unreadable`, exit 2, no row (today: RED, the driver
opens the ledger before it reads the report and answers `ledger_unwritable`). (f)
`--input docs/missing.md` with the jsonl a directory → `input_missing` (today: GREEN on the token, RED
on K13; C-GATE-02 (q) holds the same case from the input side); (f2) a missing `--input`, a missing
report file and the jsonl a directory, in inspection mode → `input_missing`, the first of the three
tokens planted. (g) `--model opus --independent-of opus` with the jsonl a directory → `same_model`
(GREEN on the token, RED on K13; C-GATE-17 (i)). (h) `--resume-only --stage spec` with the jsonl a
directory → `ledger_unwritable`, exit 2, K13 + `error`, `mode: "resume-only"`, `.truth/` bytes unchanged
(today: RED, the flag is unknown). Symlink cases (review, 2026-11-11), both with `G/.truth/ledger.jsonl`
a dangling link: (i) the target's folder (`.truth/gone`) does not exist, as with a ledger disk that is
not mounted → the token before resume and before any checker, the link and every other entry under
`.truth` unchanged; (j) the target's folder (`.truth/ro`) exists at mode 0555 → the same. (d2), (d3),
(d4) and (j) skip as root the way (d) does. Colours today (review, 2026-11-11, driver revision 1): all
eighteen RED: (a)–(c2), (d), (d2), the three known-goods, (f), (f2) and (g) on the key set alone; (e) on
the token; (d3), (d4), (i) and (j) on `resume` (an answer where the stop should come first); (h) on a
usage refusal. A hand run of (d3), (d4), (i) and (j) shows the cause: the probe tests the jsonl alone or
reads a dangling link as an absent file, so resume runs and the checker runs, and a write then fails
with `ledger_unwritable` beside a checker object: the first violation, the verdict lost; in (i) and (j)
the sqlite row had already landed.
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
Tautology closed: the sentinel proves the order (ledger first), the byte comparison proves "no row", and
the stdout parse proves the driver answered in the contract instead of dying; a driver that simply
crashes reads red on all three. Round 3: (e)–(g) each plant two faults and accept one token only, so a
driver that probes in another order reads red on one of them; (h) is a run with nothing to write, so a
driver that skips the probe when it will not write reads red. Review (2026-11-11): (c2), (d3) and (d4)
close a probe made of `os` calls alone and a probe of the jsonl alone (each fails a different write
after the checker ran); (d2) closes a probe that skips itself when a skip would follow; known-good (2)
closes a probe that refuses a read-only input; (i), (j) and known-good (3) pin the symlink rule from
three sides, so neither "any link refuses" nor "a dangling link reads as absent" survives.
Not tested (accepted, review, 2026-11-11): a sqlite file locked by another process (the 5-second busy
timeout makes the case slow and timing-dependent); a read-only repo root with no `.truth` (the same stop
as (b): a folder that cannot be made; round 4 plants it after all, (4e), the repo at mode 0555).
Mutation sweep (review, 2026-11-11): 25 one-fault copies of a stand-in for the revision-2 driver (no
probe, a probe of the jsonl alone or of the db alone, a probe skipped on a resume-only run, a skip
answered before the probe, a checker run before the probe, the ledger probe placed before
`input_missing`, before the same-model check or before the report read, the report read placed before
the same-model check, a probe that truncates the jsonl, appends a blank line, touches it or commits a db
row, a side file left on failure, a wrong token, a traceback with no JSON, an error object carrying a
resume answer, a checker object or `status: fail`, a read-only input read as a ledger problem, four
symlink probes: unchecked, no folder-access check, refusing every link, refusing every dangling link)
were run against this lane. 24 die here. The survivor, the report read placed before the same-model
check, dies in `test_gate_phase_inspection.py` (C-GATE-17 (h):
`test_C_GATE_17_same_model_object_is_k13_error_mode_inspection[h_missing_report_is_still_same_model]`
and `test_C_GATE_17_same_model_refused_before_report_and_ledger[h_missing_report_is_still_same_model]`),
the claim that owns that pair; no case here plants both faults. Gaps this review closed: the
dangling-link probe (a probe that reads the link as an absent file, one that asks only whether the
target's folder exists, and the two over-refusals die in (i), (j) and known-good (3)); the probe of the
db and the folder beside the jsonl ((c2), (d3), (d4)).
Round 4 (revision 7, R-GATE-05 tokens 5 and 6, R-GATE-13): `ledger_unwritable` covers a file-system fault
on the ledger's own paths and nothing else. Predicate: token 5 applies when `.truth` cannot be created or
is no folder, when `.truth/ledger.jsonl` or `.truth/ledger.db` exists and is no regular file after
following links, or when the driver lacks the permission to read or to write one of the three; what a
ledger file holds never raises token 5, so an index file that holds no database refuses as `ledger_stale`
(token 6, C-GATE-29 (h)). The eight tokens keep the order of 0.7: when two faults are planted, the lower
number names the refusal.
Violation (round 4): an index file full of text reported as `ledger_unwritable` (the reader checks
permissions and finds nothing wrong, while the repair is to remove the file and rebuild); a record the
driver cannot read (mode 0200) appended to blind, with no comparison made.
Check (round 4): (4a) a `ledger.db` that holds the text `not a database`, both files writable: `error`
starts `ledger_stale` and names `ledger.db` (today: **RED**: `ledger_unwritable: file is not a database`);
(4a2) the same state with `--force`, which lifts a resume skip and nothing else: `ledger_stale` still (today:
**RED**, same cause; teeth: JT-17, the token-6 probe skipped under `--force`, which no other case of the lane
plants). (4b) both faults: `ledger.jsonl` a directory and `ledger.db` holding text: `ledger_unwritable` (today:
GREEN, pin; teeth: M60, the store comparison made ahead of the file-system probe). (4c) neighbour pairs: a
missing report beside `ledger.jsonl` planted as a directory gives `report_unreadable` (4 over 5, case `4c1`,
inspection mode; today: **RED**, measured: its `INSPECT` line needs the PROBE's `input_stamp` and the two
`--expect-*` flags of R-GATE-01 (j), which today's driver neither prints nor knows; the locked (e) holds the
revision-2 form of the pair and stays GREEN); `ledger.jsonl` at mode 0444 beside a deleted `ledger.db` on a
`PASSROW` gives `ledger_unwritable` (5 over 6, `4c2`; today: GREEN by accident, token 6 does not exist yet, so
nothing can come first; teeth: M60, JT-4, JT-10); `ledger.jsonl` planted as a directory and nothing else wrong,
in inspection mode, gives `ledger_unwritable` alone (`4c4`; today: **RED**, the same `INSPECT` cause; teeth:
JT-15, the token-5 probe skipped in inspection mode: no other case of this claim plants token 5 alone in
inspection mode, so the fault died in one outside case only, C-GATE-30
`j4_changed_input_beside_a_record_that_is_a_folder_is_ledger_unwritable`); a deleted `ledger.db` on a `PASSROW`
beside `--expect-input-hash HASH0` gives `ledger_stale` (6 over 7, `4c3`; today: **RED**, the same `INSPECT`
cause); pairs 1 over 2 and 2 over 3 sit in C-GATE-02 (4d) and (4h), pair 3 over 4 in the locked C-GATE-17 (h).
(4d) permission to read: `ledger.jsonl` empty at mode 0200 (`4d1`), a record that holds a row at mode 0200
(`4d1b`, the driver must not append to a record it cannot read, with no comparison made) and `.truth/` at mode
0300 (`4d2`) each give `ledger_unwritable` (today: **RED**: the run records a row, today's probe asks write
permission alone; teeth: JT-3, token 5 asking write permission alone). (4e) pins: `ledger.db` at mode 0200
(`4e1`), `ledger.jsonl` at 0444 (`4e2`), `.truth/` at 0555 (`4e3`), a repo at 0555 with no `.truth/` (`4e4`) and
`ledger.jsonl` at 0444 under `--force` (`4e5`) each give `ledger_unwritable` (today: GREEN: the probe asks write
permission and does not read `--force`, and `Ledger()` raises on what the probe does not see, a write-only index
inside sqlite's own open and the missing `.truth/` inside `makedirs`, both filed under token 5; teeth: JT-10,
token 5 asking read permission alone, turns (4c2), (4e2), (4e3) and (4e5) red, and JT-16, the token-5 probe
skipped under `--force`, turns (4e5) red; it survived every case of the 18 files before (4e5)). Every case
asserts the error object's key set (`KS`), `checker: null`, no row and an equal `TRUTHSNAP`; every chmod case
skips as root, asserts the planted mode took hold and restores the modes in a `finally`.
B_f (round 4), `C-GATE-13.json-tokens.json`, key `round4_cases` (eighteen cases: (4a) and (4a2), (4b), (4c)
as `4c1` to `4c4`, (4d) as `4d1`/`4d1b`/`4d2`, (4e) as `4e1` to `4e5`, and the three round-3 order cases carried
into the round-4 shapes by the 0.7 carry rule, `f2_r4` (a missing input beside a missing report and a record
that is a folder: `input_missing`), `g_r4` (equal names beside a record that is a folder: `same_model`) and
`h_r4` (a resume-only run beside a record that is a folder: `ledger_unwritable`, key set `KS`; today: **RED**,
no `input_stamp`)): per case the mode, the setup verbs, the expected token, `today` and `teeth` (the mutants of
section 2 and the lane faults JT-1 to JT-17 of the fixture that turn it red on a stand-in for the revision-7
driver); a case that reads GREEN today also names `today_teeth`, the faults planted in a copy of today's driver
that turn it red; the superseded locked case `c2_db_not_a_database` keeps its file and reads red after the
build (header table).
Tautology notes (round 4): each pair case plants both faults and asserts the planted state before the run,
so a wrong order cannot hide behind a missing fault; (4b) keeps a build that moved every database fault to
token 6 from passing; (4a2), (4c4) and (4e5) close three probes that skip themselves (the token-6 probe under
`--force`, the token-5 probe in inspection mode, the token-5 probe under `--force`), each of which survived
every other case of this lane; a dangling ledger link stays out (Q28).
Mutation sweep (round-4 review, 2026-11-12, scratch copies only, the real script untouched): the 18 cases of
this claim read GREEN on a scratch stand-in for the revision-7 driver and RED on 11 of 18 against today's driver
(the other seven, (4b), (4c2) and (4e1) to (4e5), are the pins above). 43 one-fault copies of the stand-in and
13 of today's driver were run against the lane file. On the stand-in the faults that reach this claim turn red:
`internal_error` in place of every refusal (JT-1), all eighteen; `input_stamp` printed in every mode (M58),
twelve: (4a), (4a2), (4b), (4c2), (4d1), (4d1b), (4d2), (4e1) to (4e5); the checker run before the token-5 probe
(JT-4), the same twelve; `input_stamp` left out of error objects (M59), six: (4c1), (4c3), (4c4), `f2_r4`,
`g_r4`, `h_r4`; the store comparison ahead of the file-system probe (M60), seven: (4b), (4c2), (4c4), (4d1),
(4d1b), (4e1), `h_r4`; `internal_error` printed in place of every answer, skip and row (JT-2), twelve: (4a),
(4a2), (4c1) to (4c4), (4d1b), (4e1) to (4e3), (4e5), `g_r4` (the cases that start with a `PASSROW` die in their
setup, the rest on the answer); token 5 asking write permission alone (JT-3): (4d1), (4d1b), (4d2), (4e1); token
5 asking read permission alone (JT-10): (4c2), (4e2), (4e3), (4e5); an index that holds text answered as
`ledger_unwritable` (JT-5): (4a), (4a2); the token-5 probe made before the report read (JT-6): (4c1); token 7
probed before token 6 (JT-7): (4c3); `input_stamp` left out of answers and rows (JT-8): (4c1), (4c3), (4c4),
`g_r4`; the token-5 probe skipped in inspection mode (JT-15): (4c4) alone; the token-5 probe skipped under
`--force` (JT-16): (4e5) alone; the token-6 probe skipped under `--force` (JT-17): (4a2) alone. Against today's
driver ten of the 13 copies turn at least one pin red: `input_stamp` printed in every object, a refusal path
that first records a row, and `input_stamp` printed on a `ledger_unwritable` object alone, each all seven pins;
the closing answer of a run replaced by `internal_error` (the `PASSROW` setup then fails), (4c2), (4e1) to (4e3)
and (4e5); no token-5 probe at all, (4c2), (4e2), (4e3), (4e5); no write test on a record, (4c2), (4e2), (4e5);
no write test on `.truth/`, (4e3); the store comparison ahead of the probe (M60), (4b) and (4e1); every sqlite
error at the open answered as `ledger_stale`, (4e1); the repo check removed beside a folder fault filed as
`ledger_stale`, (4e1) and (4e4). The other three change nothing here: `input_stamp` printed on a skip answer
alone (it reaches C-GATE-12 (4h)); a folder that passes the jsonl probe (it reaches C-GATE-12 (4g) and C-GATE-31
(f2) only: today's `Ledger()` raises on the folder and the driver files that raise under the same token); and
the repo-cannot-create-`.truth` check removed alone, an equivalent mutant (the open's `OSError` already files
that fault under token 5), so (4e4) rightly stays GREEN on it. No fault of the 43 that belongs to this claim
survives. Survivors that belong elsewhere: a constant slug (JT-9) cannot show here, since every case runs slug
`acme` (the echo test of C-GATE-12 owns it); the faults on a path no token names (M71, M71b, JT-11 to JT-14)
never fire on these cases (C-GATE-31 owns them); a stamp built from the modification time (M68) and a token 7
that compares the hash alone read GREEN here and die in the stamp lane (C-GATE-30, and C-GATE-19
`4j_inputs_changed`).
Round 5 (revision 9, R-GATE-05; K-7, L-3): the token order T8 stands. Two readings change; their cases live
with the claims that own them, and this claim adds none. (i) token 4 (`report_unreadable`) has two cases at
one place in the order: the report cannot be read, or its first line does not state `--status`; C-GATE-16 (5n)
pins the place against tokens 3, 5, 6 and 7. (ii) token 8 (`internal_error`) reaches from the end of argument
parsing through the row's append and on until the driver prints its answer, and it is the one refusal after
which a store may have changed (C-GATE-31 (5a), (5f)). Where R-GATE-03, R-GATE-04 and R-GATE-07 state an exit
code for a run that reached its row, these claims read "unless token 8 stops the run" (the ninth inspection's
default for M-2, Q37).
Covers: R-GATE-05, R-GATE-08.

#### C-GATE-14 · A driver row is the row `ledger.py gate` would write
Predicate: for the same `R`, `slug`, `stage`, input set, `status`, `report` text and `model`, the jsonl
line the driver appends and the line `ledger.py --repo R --slug S gate --stage ST --checker <name>
--status <s> --input … --report <text> [--model M]` appends (`<name>` per C-GATE-11: revision 2,
R-GATE-11; round 1 passed argv[0]'s basename) have identical key sets (`op, id, slug, stage,
checker, status, input_hash, inputs, report, model, at`), identical values for every key except `id` and
`at`, `op == "gate"`, keys serialized in sorted order (`json.dumps(..., sort_keys=True)`), `inputs` the
same JSON text, and the sqlite `gate` row holds the same values. A driver row for a checker carries
`model: null`; an inspection row carries `model: <inspector>`. Consequently `ledger.py resume` on a
driver `pass` row answers `skip: true`, `ledger.py log` lists it with the same fields as its own rows,
`ledger.py rebuild` replays a ledger of mixed driver/`ledger.py` rows into a `dump()` equal to the
pre-rebuild dump, and `ledger.py orphans` neither crashes nor changes its answer because of a driver row.
Scope: every row the driver writes. Evidence: E2 (both jsonl lines and both sqlite rows read by the
test) + E1/E3 of the `ledger.py` oracle subprocesses.
Violation: the driver adds a key (`argv`, `seconds`, `driver: true`) or drops `model`; stores `inputs`
as a list instead of `ledger.py`'s JSON text; writes `status: "PASS"`; writes keys unsorted so a
line-diff tool shows every driver row as different; `rebuild` fails on a driver row.
Check: `{k: v for k, v in ROW(1).items() if k not in ("id", "at")} == {same for ROW(2)}` where row 1
came from the driver and row 2 from `ledger.py gate` fed the driver's own `report` text; `ROW(1)`'s raw
line equals `json.dumps(json.loads(line), sort_keys=True) + "\n"`; the bytes the run added to the jsonl
equal that raw line (review, 2026-11-11: one object and one `\n`, so a blank line or a second line
beside the row shows, which the reader of gate lines skips); `ledger.py rebuild` then `dump` equality;
`ledger.py log` contains the driver row. `ledger.py log` has no branch of its own and prints `dump()`,
so `log` before and after `rebuild` is the claim's `dump()` equality read through the command line;
`rebuild` leaves the jsonl bytes as they were.
B_f (fixtures `C-GATE-14` and, for revision 2, `C-GATE-14.json-ledger`): (a) the spec's own line: driver
`OK` row vs `ledger.py gate --checker <basename of $PY> --status pass --report '{"ok": true}\n'` → equal
minus `id`/`at`. (b) driver `BAD1` row vs `ledger.py gate --status fail --report '{}\n'` → equal minus
`id`/`at`. (c) a mixed ledger (driver row, `ledger.py` row, driver inspection row) → each driver row
equals its `ledger.py gate` twin on a copy taken before it (the inspection row carries `model` = the
inspector), `log` lists ids 1 to 3 with `ledger.py`'s own fields, `ledger.py rebuild` returns
`replayed: 3` and `log` (= `dump()`) before equals `log` after, `orphans` answers as before any row,
`resume` skips on the driver pass row, each driver run added its row's line alone to the jsonl, which
ends with three lines; the inspection object carries `checker` and `resume` null (revision 2). (d)
`ledger.py resume` after a driver pass row → `skip: true`. (e) a `ledger.py` pass row then the driver
skip → symmetric (C-GATE-04). Round 3: (f) driver `[PYLINK("python3"), "-I", CHECKPY]` row (`CHECKPY`
prints `[]\n` with no arguments) vs `ledger.py gate --checker check.py --status pass --report '[]\n'` →
equal minus `id`/`at` (today: RED on `checker`, the driver's row reads `python3`; (a) stays GREEN, since
`$PY -c` names the interpreter under R-GATE-11 as under round 1). (g) driver
`--input ./docs/acme-spec.md` row vs `ledger.py gate --input docs/acme-spec.md` → equal minus `id`/`at`
(R-GATE-10's normalized name; GREEN today, C-GATE-02 (g)). Planted-fault rows the test author runs by
hand (mutation sweep, §2): a copy of the driver that adds `"driver": true` to the row → (a) red. Colours
today (review, 2026-11-11, driver revision 1): all seven tests RED: (a), (b), (d), (e) and (g) on the
key set alone (the behaviour beyond it holds); (f) on the row's `checker` (`python3`, want `check.py`),
then on the key set (K12 where K13 is wanted); (c) on `resume` (an answer on the inspection object, want
`null`), after its row, rebuild, log and orphans checks hold.
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
Tautology closed: both rows come from independent subprocesses and the comparison is whole-dict; the
sorted-keys assertion reads the raw bytes, not a re-serialization. Review (2026-11-11): the added-bytes
check reads the jsonl's bytes before and after the run, so a blank line or a second line beside the row
shows where the reader of gate lines skips it. Not checked (accepted): the `at` stamp (local time to
whole seconds, `%Y-%m-%dT%H:%M:%S`), which the claim leaves out of the comparison; rows reach the jsonl
through `ledger.py` only (C-GATE-15 forbids any other writer), so a malformed stamp could only come from
`ledger.py` itself.
Mutation sweep (review, 2026-11-11): 14 one-fault copies of a stand-in for the revision-2 driver (an
extra key, unsorted keys, `inputs` as a list or the first input only, an upper-case status, a dropped
`model` in the line, a stripped or prefixed report, the checker named by `argv[0]` or by the whole argv,
an inspection row named something other than `inspection`, with its model dropped or left unstripped, or
with no `independent_of:` preamble) were run against this lane. 13 die here. The survivor, an inspection
model stored unstripped, dies in `test_gate_phase_inspection.py` (C-GATE-16 (e):
`test_C_GATE_16_inspection_object_is_k13_mode_inspection_resume_null[e_model_stripped]` and
`test_C_GATE_16_inspection_row_names_inspector_author_and_verdict[e_model_stripped]`), the claim that
owns the inspection row's fields. The checker named by `argv[0]` dies in (f) alone, as the claim says
(a) cannot tell.
Round 4 (revision 7): predicate unchanged. The cases of this claim that run `--inspection` or
`--resume-only`, or that run checker mode on a stage ending in `-inspection`, re-run under the carry rule
of 0.7 (R-GATE-01 six flags and the N-9 and J-2 defaults, R-GATE-05 `KS`); a case that plants a ledger
line in one store alone must bring the stores in step first (R-GATE-13) or expect `ledger_stale`
(C-GATE-29).
Round 5 (revision 9, R-GATE-07; K-7): carry only. The case `mixed` re-runs with a stating report (0.8, round-5
carry rule) in both lanes that hold it, `mixed_locked_file` (the locked file's test) and
`mixed_json_ledger_lane` (the JSON-ledger lane's test), each through its round-4 carry with the descriptor it
reads stated: `mixed.inspection.report_text` becomes `verdict: fail`, one newline, `reasons\n`. Every other
step and assertion stands, and the inspection row's stored report is computed from the file as written. Each
case asserts that the carry stated exactly one inspection and that the report file handed to the INSPECT line
states `fail` and equals the stated text, so a descriptor the stating never reached cannot pass.
B_f (round 5): `fixtures/known-bad/C-GATE-14.r5.json`, key `round5_cases` (per case the round-4 test it re-runs,
the descriptor it states, its colour and its red reason); today's driver is the known-bad of both. today:
**RED**, both cases (measured: the PROBE right before the INSPECT line reads a `--resume-only` answer with no
`input_stamp`, `KS key set (resume-only): extra [], missing ['input_stamp']`, so no INSPECT line gets built; the
revision-2 parser would also refuse the two `--expect-*` flags, a usage refusal that no run reaches).
Mutation proof (round 5, carry faults of `C-GATE-14.r5.json`, measured 2026-11-12, each planted alone in a
scratch revision-9 stand-in that reads both cases green): CF-1 (the verdict test refuses every report) and CF-2
(the stored report without its verdict line) turn both cases red.
Covers: R-GATE-06, R-GATE-10 ((g)), R-GATE-11 ((f)).

#### C-GATE-15 · Rows go through `ledger.py`'s code, so the database and the jsonl always agree
Predicate: after every driver run on a ledger that only the driver and `ledger.py` wrote, `SELECT
COUNT(*) FROM gate` in `R/.truth/ledger.db` equals the number of jsonl lines whose `op == "gate"`, and
the latest jsonl gate line equals the latest sqlite gate row field for field (`id` included). The
driver's source writes no file itself (R-GATE-08: the two ledger files change through `ledger.py`
only): no `open(` on a path ending in `.jsonl`; no file opened for writing (a constant mode holding `w`,
`a`, `x` or `+`, or a mode the text does not fix; no mode = read); no file-system writer (`os.open`,
`os.remove`/`unlink`/`rename`/`replace`/`truncate`/`symlink`/`link`/`chmod`/`chown`/`utime`, `shutil`
copies, moves and removals, `tempfile` makers, `.write_text`/`.write_bytes`/`.touch`/`.unlink`/
`.rename`/`.chmod` and the like); no `sqlite3` opener but a read-only one (revision 7, R-GATE-13: the
driver reads the index to compare it; rule (4c) below); no SQL write (a string literal holding `INSERT
INTO`, `REPLACE INTO`, `UPDATE … SET`, `DELETE FROM`, `CREATE`/`DROP`/`ALTER TABLE`…, an
`.execute`/`.executemany` whose SQL is not a constant read, any `.executescript` or `.commit`); none of
these rebound (the C-GATE-08 (e) rules over `sqlite3`, `io`, `codecs`, `shutil`, `tempfile`, `os`,
`builtins`, `pathlib`, plus a bare `open` outside a call); and, until revision 7 retired the rule
(R-GATE-13, round-4 paragraph below), no string literal `ledger.jsonl` or
`ledger.db` (C-GATE-08 (d)). Directory makers stay allowed (Q3: `ledger.py` makes `.truth/`). The only
writer it names is `ledger.Ledger`, imported by name from the driver's own directory (Q6). A writing run
adds exactly one line to the jsonl, the new gate row's own, and one row to the sqlite `gate` table: the
bytes it added to the jsonl equal that line, one object and one `\n` (review, 2026-11-11). Scope: every
writing outcome, and the static text. Evidence: E2 (sqlite query + jsonl parse by the test) + E1 (static
walk).
Violation: the driver appends its own line to the jsonl (so `resume`, which reads sqlite, never sees it
until a `rebuild`, and the two stores disagree); the driver writes sqlite only (so `rebuild` loses the
row); the driver opens its own `sqlite3.connect` with a different schema; the driver writes a side file
(a log, a cache, a copy) that R-GATE-08 forbids; a blank line, or a line of another op (an `artifact`
row), written beside the row (the count of gate lines and the latest pair still agree, and the reader of
gate lines skips both, so only the byte comparison shows it); a second copy of the row (the count shows
it).
Check: `count(db) == count(jsonl gate lines)` after each of `OK`, `BAD1`, inspection, `--force`; the
latest line vs the latest sqlite row compared as dicts; the bytes the run added to the jsonl equal the
new row's raw line (the old bytes stay a prefix, then one line and one `\n`; review, 2026-11-11); the
AST walk from C-GATE-08 extended with the store-writer rules above.
B_f (fixture `C-GATE-15`): (a) a pass pre-run (`OK`, no `--force`), then `BAD1 --force` (without
`--force` the second run would skip) → `resume.skip == true`, the checker runs anyway, row id 2, counts
2 == 2, dicts equal per row. (b) a ledger with a `ledger.py gate` fail row (id 1) plus a pass line with
id 2 that the test appends to the jsonl only (`ledger.py`-shaped) → `resume` answers `latest gate 1
failed`, the driver runs the checker (sentinel present) and lands a pass; afterwards the jsonl holds 3
gate lines and sqlite 2 rows (the stores disagree by the test's hand, never the driver's): the driver
reads the store `ledger.py` reads, never the jsonl itself. (c) the static walk on mutated copies, each
failing for the rule its `expect.problem_contains` names: (c1) `open(… "ledger.jsonl"), "a")`; (c2)
`sqlite3.connect("x")`; (c3) `DB = "ledger.db"`; (c4) a side file opened with mode `"a"`; (c5) `from
sqlite3 import connect as _c`; (c6) `with open(L.jsonl, "a")`; (c7) `pathlib.Path(…).write_text`;
(c8) `os.open(…, os.O_WRONLY | os.O_CREAT)`; (c9) `shutil.copyfile`; (c10) `_w = open`; (c11)
`L.db.execute("INSERT INTO gate …")`; (c12) `builtins.open(…, "a")`. The real file passes. The walk's
locked cases live in `C-GATE-15.json` (`walk_cases`; tests
`test_C_GATE_15_c_driver_source_names_no_store_writer` and
`test_C_GATE_15_c_walk_self_check_on_a_sample_text`, GREEN today); revision 2 leaves them as they are.
Sequence (review, 2026-11-11, `C-GATE-15.json-ledger`): one ledger through `OK`, an inspection,
`OK --force` over a passing gate and `BAD1 --force` → after each step the counts equal the step number,
every line equals its sqlite row, and the run added its row's line alone; the inspection object carries
`resume` null. Colours today (review, 2026-11-11, driver revision 1): (a) and (b) RED on the key set
alone (the behaviour beyond it holds); the sequence RED on `resume` (an answer on the inspection object,
want `null`), after its counts and row checks hold.
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
Tautology closed: (a) compares the two stores against each other and against `ROW(n)`; a driver that
appends to one store reads red on the count, and (c) keeps the static rule honest with mutants; a
green-today self-check runs the extended walk and every (c) mutation on the test file's sample text.
Review (2026-11-11): the gate-line count and the latest pair cannot see a blank line or a line of
another op in the jsonl (`gate_records` skips both), so a second green-today self-check,
`test_C_GATE_15_added_bytes_self_check_says_no_to_each_violation`, runs the added-bytes check on sample
bytes: growth by exactly the row's line passes (after old lines, as a first row, in an empty file), and
a blank line before or after the row, the row twice, a line of another op before or after it, junk after
it, a row without its newline, a rewritten old line, no row and a vanished file are each refused.
Mutation sweep (review, 2026-11-11): 11 one-fault copies of a stand-in for the revision-2 driver (a
jsonl-only row, a sqlite-only row, a double write, a second copy of the row in the jsonl, a blank line
before or after the row, an extra `artifact` row, a side file in the repo or under `.truth`, resume
answered from the jsonl, `--force` writing no row) were run against this lane; all 11 die here. A blank
line before or after the row and the extra `artifact` row died only in the mixed C-GATE-14 test's count
of three newlines until this review added the added-bytes check to every writing case.
Round 4 (revision 7, R-GATE-13 with R-GATE-06 and R-GATE-08): two changes. First, a ledger line that sits
in the record alone no longer goes unread: when `ledger.jsonl` holds a line the index lacks, the stores
are out of step and the run refuses with `ledger_stale` (C-GATE-29); no checker runs and nothing lands
behind the stray line. Second, the static rules: the driver's text may open both stores to read them, and
may still write neither. A `sqlite3.connect` call is allowed only in read-only form (its first argument
built from a string literal that ends in `?mode=ro`, with `uri=True`), an `open(` on the record only with
no mode, `r` or `rb`; every write rule of this predicate (no file opened for writing, no file-system
writer, no SQL write, no `.commit`, no rebinding) stands. The static form of this amendment is the claims'
own default (Q29).
Violation (round 4): the driver opens `ledger.db` with a plain `sqlite3.connect` to compare the stores and
so creates an empty index on a fresh clone, or commits a repair of its own, or writes a file through a
read-only connection (`VACUUM INTO`, `ATTACH`); a stray record line stays unread and the next row takes an
id the record already holds.
Check (round 4): (4a) the superseded locked setup, a pass line appended to `ledger.jsonl` alone, then a
checker run on the same bytes: `error` starts `ledger_stale`, exit 2, no sentinel from the checker, both
stores byte-identical (today: **RED**: the line is ignored and the checker runs). (4b) after `ledger.py
rebuild` on that repo the same run skips, and the jsonl gate-line count equals the `gate` table's count.
(4c) static, on text fixtures: a plain `sqlite3.connect(path)` reads red; `sqlite3.connect("file:" + p +
"?mode=rwc", uri=True)` reads red; `open(p, "a")` on the record reads red; `con.execute("INSERT INTO gate
…")` reads red; the known-good text with `sqlite3.connect("file:" + p + "?mode=ro", uri=True)`, a constant
`SELECT` and `open(p, "rb")` reads green, and so must the real driver once built (today: the real driver
reads **RED** on the behavioural case (4a); the static rule's colour on the real file: derived GREEN, the
driver holds no opener today). Review additions (2026-11-12), GREEN today like the rest of (4c): a line passes
only when every opener on it does, so a read-only opener and a plain `connect` on one line read red, and so do
an `rb` open and an open with its mode held in a name on one line (the writing rule fires there too; the case
names the record rule's own message); `VACUUM INTO` and `ATTACH` of a new file through a read-only opener read
red (each creates a file, and the SQL-write list the walk already holds names neither); and a constant
`SELECT` beside a message that holds the words attach and vacuum as plain text reads green.
B_f (round 4), `C-GATE-15.stores.json`, key `round4_cases` for (4a) and (4b), key `static_mutants_r4` for
(4c): 19 driver texts, each a few lines long: 3 known-good (`kg1` to `kg3`) and 16 known-bad (`kb1` to `kb16`),
each with `today: GREEN` and a `why`.
Tautology notes (round 4): (4c)'s known-good text keeps a rule that bans every opener from passing; the
read-only rule looks at the call's arguments in the syntax tree, never at a comment; (4a) asserts the
stray line sits in the record before the run. The relaxation works on lines, because the walk's own problems
carry a line number: a line passes only when every opener, and every record open, that starts on it has the
allowed form (`kb13`, `kb14`; a rule that lets the line through for any one allowed call would let a plain
`connect` ride behind a read-only one). The SQL-file-writer rule reads string literals and names the two
statements, never the bare words (`kg3`).
Mutation proof (round 4, review 2026-11-12; the lane's walk helpers edited in a scratch copy of the lane file,
one rule at a time, never in the file itself; each fault dies in the text-fixture test and in the real-file
test, and the locked cases `c1` and `c2` (a write-mode `open(` of a `.jsonl` path, a plain `connect`) die in the
real-file test alone): the read-only test dropped, so any opener passes → `kb1`, `kb2`, `kb5`, `kb6`, `kb9`,
`kb10`, `kb13` and `c2`; the relaxation left out, so every opener and every record open still reads red →
`kg1`, `kg2`, `kg3`; a record open passes in any mode → `kb3`, `kb8`, `kb12`, `kb14` and `c1`; the `?mode=ro`
literal test dropped → `kb2`, `kb6`, `kb10`; the `uri=True` test dropped → `kb5`, `kb9`; a line passes when
any one opener on it reads read-only → `kb13`; a line passes when any one record open on it has an allowed
mode → `kb14`; the SQL-file-writer rule dropped → `kb15`, `kb16`; the bare words attach and vacuum banned →
`kg3`. No survivor.
Round 5 (revision 9; owner ruling D16): the "Consequence for the build" paragraph left this claim. The spec
bans neither an in-memory database nor a scratch copy of the repository: R-GATE-13 names what the driver
compares, R-GATE-08 names where it may write, and neither names how the compare runs. This claim names no
build route.
Predicate (round 5): the predicate and (4c) stand, except that the static default of Q29 admits two routes it
used to read red (Q46). A **memory name** = a name whose every binding in the driver is
`sqlite3.connect(":memory:")`, the argument that one string literal (an assignment or a `with … as`). A
**scratch name** = a name whose every binding is `tempfile.mkdtemp()` or `tempfile.TemporaryDirectory()` with
no `dir` argument (keyword or third positional), no `*` or `**` argument and a `prefix` (second positional or
keyword) that is absent, `None` or a string literal that stays inside the temp folder (review: it does not start
with `/` and holds no `..` component) (or the name a `with` binds from the second), or `os.path.join(<scratch
name>, …)` with no `*` argument and no later part that is a string literal leaving the folder (review: one that
starts with `/`, which `os.path.join` takes as the new root, or holds a `..` component). These now pass: the `:memory:` opener; `.execute`, `.executemany`, `.executescript` and `.commit` on a memory name,
when the SQL text (the first argument) is a string constant that names neither `ATTACH` nor `VACUUM INTO`; the
two `tempfile` makers as a scratch name binds them; `shutil.copyfile`, `shutil.copy` and `shutil.copy2` whose target is a
scratch name or an `os.path.join` on one; `shutil.rmtree` of a scratch name; a write-mode `open(` on a path
joined on a scratch name; `Ledger(<scratch name>)`. Every other rule stands: no `open(` on a `.jsonl` name
under the repository, no SQL write through any other connection, no opener but the read-only form or
`:memory:`, no file-system writer aimed anywhere else. Behaviour (new, R-GATE-08: the driver creates nothing
outside `.truth/`): whatever route the build takes, a run leaves nothing behind in the temp folder. A file
made and removed inside one run leaves no trace a test can see, and D16 leaves that route open.
Violation (round 5): a claim that bans a route the spec allows turns a correct build red; an exemption cut too
wide lets a build write the real index through a connection it once opened on `:memory:`.
Check (round 5): (5a) static, on planted sources and on the real driver.
`fixtures/known-bad/C-GATE-15.r5.json`, key `static_mutants_r5`: known-good `kg4` (the two stores replayed
into a `:memory:` connection with `CREATE TABLE` and `INSERT`, constants only), `kg5` (a scratch folder
from `tempfile.mkdtemp()`, the record copied into it, `Ledger(<that folder>)` and `rebuild` run there, the
folder removed), `kg6` (writes and copies inside a `with tempfile.TemporaryDirectory() as` folder) and `kg7` (a
memory connection from a `with`, with `.executescript`, `.executemany` and `.commit` on it) read green, and the
round-4 walk reads each of them red (so the relaxation is what lets it pass); known-bad `kb17` (a memory name also
bound to a file opener, then an `INSERT` through it), `kb18` (`sqlite3.connect(":memory:" + x)`), `kb19`
(`ATTACH DATABASE` through a memory connection), `kb20` (`VACUUM INTO` through one), `kb21` (a copy whose target
is the repository's record), `kb22` (`tempfile.mkdtemp(dir=repo)`), `kb23` (`Ledger(<scratch name>)` beside an
`open(` in write mode on the repository's own `.truth/` path), `kb24` (SQL text held in a name, run on a memory
name) and `kb25` (a name bound to a maker and to the repository, then removed) read red, each naming its line. The
real driver read under the amended rules: unmutated it draws no problem, each shape appended to it reads as on the
sample text, and the round-4 shapes and the locked walk cases keep their colour. today: **GREEN** (measured: every
static test reads green on today's driver, which holds no `sqlite3` call and no `tempfile` call). (5b) behavioural
pin: with `TMPDIR` set to a fresh, empty folder,
that folder is empty after each of five runs: a pass row, a skip, a `ledger_stale` refusal, a resume-only run and an
inspection run. today: **GREEN** on the pass row, the skip and the resume-only run (measured: 0 names left), **RED**
on the `ledger_stale` refusal (measured: exit 0, `status: pass`, `row_id: 1`, since revision 2 reads no stale
record) and on the inspection run (measured: the setup PROBE answers with no `input_stamp`, so no INSPECT line gets
built; the revision-2 parser would also refuse the six-flag line).
B_f (round 5), `fixtures/known-bad/C-GATE-15.r5.json`: `static_mutants_r5` (per entry the source text,
`expect` green or red, and for red the rule it breaks) and `round5_cases` (the five runs of (5b)).
Tautology notes (round 5): `kg4` to `kg7` keep the amended walk from reading every source red; `kb17` to
`kb25` keep the exemptions from swallowing a write to the real stores; (5b) asserts the folder exists and
is empty before each run, and that the driver's environment holds the `TMPDIR` value.
Mutation proof (round 5), faults planted in the walk itself (`walk_faults` of `C-GATE-15.r5.json`, each planted
alone in a scratch copy of the lane file), each of which must turn a named fixture the wrong colour (measured,
2026-11-12): W0 (the relaxation left out) turns `kg4` to `kg7` red (on the revision-9 stand-in, which replays into
`:memory:` and a scratch copy itself, the real-driver check of every entry reads red too); W1 (the SQL-write
exemption widened to every connection once any `:memory:` opener exists) and W6 (a name with one `:memory:` binding
read as a memory name) turn `kb17` green; W2 (the copy exemption widened to every target once any temp maker
exists) turns `kb21` green; W3 (a connect whose first argument only starts with `:memory:`) turns `kb18` green; W4
(a maker admitted with a `dir`) turns `kb22` green; W5 (a write-mode `open(` admitted on any path once a scratch
name exists) turns `kb23` green; W7 (a name with one maker binding read as a scratch name) turns `kb25` green; W8
(the SQL text test dropped) turns `kb24` green. W2, W4 and W5 turn further entries too (round-4, locked and review
ones), which only adds teeth. M111 (the driver leaves a `tempfile.mkdtemp()` folder behind on every run), planted
in a scratch revision-9 stand-in, turns all five runs of (5b) red; planted in a copy of today's driver it turns
the three GREEN-today runs red (the pass row, the skip, the resume-only run) and leaves the two RED-today runs red.
Round 5 review (2026-11-12, fault lane; `fixtures/known-bad/C-GATE-15.fault.json`). Predicate (review): a scratch
name names a place inside the temp folder, so the rules read every argument that decides the place. (1)
`os.path.join` takes a later part that starts with `/` as the new root and a `..` part climbs out: a join on a
scratch name stays a scratch name only while no later part is a string literal that starts with `/` or holds a
`..` component (anywhere in the part: `a/../../b` leaves the folder), and no argument is a `*` splat. (2)
`tempfile.mkdtemp(prefix="/abs/x-")` creates its folder at that absolute path and ignores `TMPDIR`;
`prefix="../x-"` climbs out of it. A maker stays a scratch maker only with a `prefix` that is absent, `None` or a
string literal that stays inside; a prefix the walk cannot read (a name, a join, a call) reads red, as a `dir`
argument does (fail-closed, Q46). (3) `dir` is also the third positional argument of `mkdtemp(suffix, prefix,
dir)`: a maker with a third positional argument reads red (the base walk already read it; `kb34` pins it). (4) A
maker call with a `*` or `**` argument holds arguments nobody can read (one can be `dir` or `prefix`) and reads
red (the base walk already read it; `kb35` and `kb36` pin it). Behaviour (review, R-GATE-08): the temp
folder stays empty on every way a run ends, so on the refusal that comes before the compare's scratch copy
(`unreplayable line <n>`) and on every fault path as well as on the five runs of (5b).
Violation (review): an exemption that passes a copy, a write-mode `open(`, an `rmtree` or a made folder outside
the temp folder, or a rule so strict that it refuses a join whose last part is a name (`kg8`); a build that leaks
its scratch folder on a refusal or across a fault of the append. Before the review the maker test already read
`dir` (the keyword and the third positional argument) and a splat, and the join test already read a splat, but
neither read the argument that names the place, so a build could copy the record to `/etc/…` through
`os.path.join(<scratch>, "/etc/…")` and read green (measured: a join with an absolute part, a join with a `..`
part and a maker with an absolute `prefix` all drew no problem). No entry failed when one of the guards that
already stood fell away (measured on the unreviewed lane file: the join splat guard, the maker positional-`dir`
guard and the maker splat guard, each dropped alone, turned 0 of 63 tests red). A build that leaked a folder on
an unreplayable record or across an append fault passed all five runs of (5b). Residual (d), left open on
purpose: a join part that is no string literal (a name, an f-string, a concatenation, a call) stays admitted,
since a build joins on a file name it holds in a name; `kg8` pins that, so a later rule that refuses it needs a
claims delta. Alias imports are no residual:
the locked walk already refuses `import tempfile as tf` and `from tempfile import mkdtemp` (measured: `an alias
hides calls from the walk`, `rebinds a guarded call`).
Check (review): (5a) static, `static_mutants_fault`, on the locked sample driver text and on the real driver
(unmutated it draws no problem; each entry appended to it reads as on the sample text): known-good `kg8` (a
`tempfile.mkdtemp(prefix="gp-fault-")` folder, a join on it bound to a name, a copy into a join on that name whose
last part is a name) reads green and the round-4 walk reads it red; known-bad `kb26` (a join with the absolute
part `"/etc/hosts"` bound to a name, then a copy aimed at it), `kb27` (a `..` part behind a write-mode `open(`),
`kb28` (a `..` part behind `shutil.rmtree`), `kb29` (`mkdtemp(prefix="/var/lib/gp-")`), `kb30`
(`TemporaryDirectory(prefix="../up-")` in a `with`), `kb31` (a prefix held in a name), `kb32` (`mkdtemp(None,
"/var/lib/gp-")`), `kb33` (a join with a `*parts` argument as the copy target), `kb34` (`mkdtemp(None, None,
repo)`), `kb35` (`mkdtemp(*args)`), `kb36` (`TemporaryDirectory(**opts)` in a `with`) and `kb37` (a join part
`"a/../../b"` as the copy target) read red, each naming its line. today: **GREEN** (measured: all thirteen
entries read green on today's driver, which holds no `tempfile` call). (5b) behavioural pin, `fault_runs`: `TMPDIR` is a fresh, empty folder under the test's temp
folder for every run of the case, setup included, and the folder is asserted to exist and be empty before each
setup step, after it, before the run and after the run. `fr1`: a `PASSROW`, then the half line `{"op":` appended
to the record with no newline; `fr2`: a `PASSROW`, then `"id": true` written into line 1; each ends
`ledger_stale: unreplayable line <n>: ` (2 and 1), exit 2, no checker started. `fr3`, `fr4`, `fr5`: a
`SCRIPTS_COPY` with RAISING_LEDGER, STORED_RAISING_LEDGER or POISONED_RETURN and a checker that passes; `fr3` and
`fr4` show the plant fired (`RuntimeError` in the answer or on stderr), `fr5` allows two answers (C-GATE-31 (5f))
and asks no evidence that it fired. today: **RED** on `fr1` and `fr2` (measured: exit 0, `skipped: true`, no
`error` key: revision 2 never reads the record), **GREEN** on `fr3` to `fr5` (measured: revision 2 makes no temp
file, so the folder stays empty, and its fault path is a traceback on stderr, which shows the plant fired).
B_f (review), `C-GATE-15.fault.json`: `static_mutants_fault` (the form of `static_mutants_r5`, with `teeth`: the
faults that turn the entry the wrong colour), `fault_runs` (per run `setup`, `plant`, `checker`, `expect`, `today`,
`teeth`; `red_reason` for a RED run, `today_teeth` for a GREEN one) and `faults` (each planted fault described).
Tautology notes (review): `kg8` keeps a stricter rule from refusing a legal join; each `kb` names the line its
problem must sit on, so a problem on another line does not count; `fr3` and `fr4` assert the plant fired, so a
run that never reached the fault path cannot pass for one that did; every run asserts the folder exists and is
empty before it runs, so a missing `TMPDIR` cannot read as an empty one; `fr1` and `fr2` assert the error prefix
and that no checker started, so a run that skips or re-checks cannot pass for a refusal.
Mutation proof (review; measured 2026-11-12). Walk faults planted alone in a scratch copy of the lane file, each
turning exactly the entries named (the other entries keep their colour): X-join-abs (a later part that starts
with `/` read as inside) → `kb26` green; X-join-dotdot (a `..` part read as inside) → `kb27`, `kb28` green;
X-join-splat (a `*` argument in a join admitted) → `kb33` green; X-maker-abs (an absolute `prefix` admitted) →
`kb29`, `kb32` green; X-maker-dotdot (a `..` `prefix` admitted) → `kb30` green; X-maker-name (a computed `prefix`
admitted) → `kb31` green; X-maker-kwonly (the second positional argument never read as a prefix) → `kb32` green;
X-maker-posdir (the third positional argument never read) → `kb34` green; X-maker-splat (a maker call with a `*`
or `**` argument admitted) → `kb35`, `kb36` green; X-dotdot-lead (a `..` component seen only at the start of a
part) → `kb37` green; X-strict-part (only literal parts admitted) → `kg8` red. The `dir` keyword clause of the
maker test dropped alone (not kept in the fixture; W4 drops it with the positional clause) → `kb22` green. Leak
faults planted alone in a scratch revision-9 stand-in: X-leak-notjson (a scratch folder made when the record holds
a line that is not JSON, never removed) → `fr1` red; X-leak-id (the same for an `id` that is no 64-bit integer) →
`fr2` red; X-leak-append (a folder made before the write and removed once the write returned, so a write that
raises leaves it) → `fr3`, `fr4` red; X-leak-catchall (a folder removed when the write raises, when it returns an
error and once the answer is built, but not when the read of the stored row faults) → `fr5` red. The five runs
of (5b) stay green under each of them. M111 turns `fr1` to `fr5` red as it does the five (planted in a copy of
today's driver, `fr3` to `fr5` flip and `fr1`, `fr2` stay red). T-leak-end (a `tempfile.mkdtemp()` made before the
gate write in a copy of today's driver and removed once the answer printed) turns `fr3` to `fr5` red there; `fr1`,
`fr2`, `5b_ledger_stale` and `5b_inspection_row` stay red as they are.
Covers: R-GATE-06, R-GATE-08.

#### C-GATE-16 · An inspection row names the inspector, the author and the verdict as given
Predicate: `--inspection --model M --independent-of A --status s --report-file F` (revision 7: with
`--expect-input-hash` and `--expect-input-stamp` too, on a stage that ends in `-inspection`; `INSPECT`,
0.7) with `M != A` (after
`strip()` and `casefold()`) appends exactly one row with `checker == "inspection"`, `model == M.strip()`
(the spec says "model is `<inspector>`"; the claims pin the stripped text so ` opus ` and `opus` land as
one name), `status == s`, `report == "independent_of: " + A.strip() + "\n" + <bytes of F
decoded UTF-8, errors="replace", verbatim>`, `input_hash`/`inputs` per 0.1, and prints a K13 object
(revision 7: `KS`, so `input_stamp` joins) with
`mode: "inspection"`, `skipped: false`, `status: s`, `checker: null`, `resume: null` (revision 2,
R-GATE-02/05: the inspection never asks resume, so there is no answer to print), `row_id` = the row's id,
`report_bytes` = the stored report's UTF-8 length, `ok == (s == "pass")`; the driver exits 0 for `pass`
and 1 for `fail`. No subprocess runs (no checker argv exists). An unreadable or missing `F` is an error
object `report_unreadable: <path>`, exit 2, no row (fail closed: a verdict without its reasons is not
recorded). Revisions 2 to 8 let an empty `F` record, giving `report == "independent_of: A\n"` (the empty text was the
inspector's problem, recorded as such); revision 9 retires that reading: an empty `F` states no verdict and
ends as `report_unreadable`, no row (round 5, (5e); K-7).
The text lands whole: no size cap (R-GATE-07 calls it "the file's
text"; the 65 536 bytes of R-GATE-03 and the spec's "Report size cap?" question name a checker's stdout and
stderr), no BOM removal, no newline change, so a 70 000-byte `F` and the name `fable` give
`report_bytes == 70 022`. The driver reads `F` and never touches it (R-GATE-08 names "the report file"):
its bytes, mode, size, mtime and inode read the same after the run, and a path that did not exist stays
missing. A run that records a row adds one line to `ledger.jsonl`; a run that ends in an error adds none.
Scope: the inspection shape only; it never consults resume and
never takes `--force` (revision 2, R-GATE-02; C-GATE-18, C-GATE-01 (k)), so every verdict the workflow
relays becomes a row. Evidence: E1 + E3 + E2.
Violation: the report drops the `independent_of` line (the ledger can no longer show two models touched
the box); `model` is stored as `null`; the driver re-derives the status from the report text ("looks
like a pass"); a missing report file records a row with an empty report; `--status fail` exits 0; the
report gets cut at a size cap, with or without a note, or loses a leading BOM (`utf-8-sig`); the driver
deletes, rewrites, appends to, `chmod`s or creates `F`; a second ledger line lands beside the row.
Check: `ROW(n) == {expected literal minus id/at}` with `checker == "inspection"`, `model == "opus"`,
`report.startswith("independent_of: fable\n")` and the remainder equal to the file bytes; exit code per
status; `stdout_obj["checker"] is None`; `F` read before and after the run (bytes, mode, size, mtime, ctime,
inode; a missing path still missing); the jsonl gains one line on a row and none on an error.
B_f (fixture `C-GATE-16`): (a) the spec's own line: `--model opus --independent-of fable --status fail
--report-file F` (F = `reasons: the pass/fail line does not run in ten seconds\n`) → row `model:
"opus"`, `status: fail`, `report == "independent_of: fable\nreasons: …\n"`, exit 1, `ok: false`. (b)
`--status pass` → exit 0, `ok: true`, `status: pass`. (c) `F` missing → error object
`report_unreadable`, exit 2, no row. (d) `F` empty → row with `report == "independent_of: fable\n"`,
`report_bytes == 22` (retired at revision 9: an empty `F` refuses, round 5 (5e)).
(e) `--model " opus "` → `model == "opus"`. (f) `F` containing `status: pass` while
`--status fail` → row `fail` (text never decides). Known-good rows double as (a)/(b).
Round 2 (as given, trimmed, never read from the text): `status` is `--status` and nothing else, in both
directions, and the `independent_of:` line carries `A.strip()` with its case kept, as `model` carries
`M.strip()` with its case kept. (g) `--status fail` with `F` = `verdict: pass\nPASS\nok: true\n"status":
"pass"\n` → row `status: fail`, exit 1, `ok: false`, the report verbatim after the line. (h) `--status
pass` with `F` = `verdict: fail\nFAIL\nstatus: fail\nok: false\nerror: same_model\n` → row `status: pass`,
exit 0, `ok: true`, report verbatim (the words stay in the record and decide nothing). (i) `--model opus
--independent-of " fable "` → `report == "independent_of: fable\n" + <F>` (the line holds the trimmed
name), `row_model: "opus"`. (j) `--model Opus --independent-of " Fable "` → `row_model: "Opus"`,
`report.startswith("independent_of: Fable\n")` (trimmed, case kept: the ledger shows the names as the
workflow spelled them; C-GATE-17 compares them casefolded).
Round 3: (k) the spec's own R-GATE-07 line, `--model opus --independent-of fable --status fail` with `F`
as in (a) → row `model: "opus"`, `checker: "inspection"`, `status: fail`, first report line
`independent_of: fable`, exit 1, and the stdout object's `resume is None`, `mode == "inspection"`, key set
K13 (today: RED, the object carries a resume answer and no `mode`). Every whole-object case above is RED
today on K13 for the same reason (key set, `mode`, `resume: null`); the row assertions stay GREEN, except
(c4)'s.
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
Round 3 review (fixture `C-GATE-16.inspection.json`, reasons the driver must not lose): (c2) `F` a
directory → `report_unreadable: <path>`, exit 2, no row. (c3) `F` a regular file with mode 0000 → the same
(skipped when the tests run as root, which reads it anyway). (c4) `F` missing behind a ledger whose latest
`spec-inspection` row passed on these bytes (the oracle `ledger.py resume` says `skip: true`) →
`report_unreadable`, exit 2, no row, ledger bytes unchanged: an inspection never consults resume, so the
missing reasons refuse it (today: RED on both aspects, the revision-1 driver skips before it reads `F` and
exits 0). (l) `F` with CRLF line ends, the invalid bytes `ff fe`, a tab and no final newline → each invalid
byte becomes U+FFFD, and the CRLF, the tab and the missing final newline stay as written,
`report_bytes == 53`. (m) `F` of 70 000 bytes (`A`, 69 998 `a`, `Z`) → the whole text lands,
`report_bytes == 70 022`. (n) `F` = BOM, `é`, newline → the report keeps
U+FEFF, `report_bytes == 28`. (o) `F` inside the repo, at `docs/inspections/acme-spec-inspection.md` where
the workflow writes it → a row, `inputs` naming the two `--input` files only, `F` and TREE(G) unchanged. (p)
`--model "\topus\n" --independent-of "\nFable\t"` → `row_model: "opus"`, first line `independent_of: Fable`
(`strip()` trims a tab and a newline as it trims a space). Today (l)–(p) read GREEN on the row aspect and
RED on the object aspect, like (a)–(k).
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
Tautology closed: the report is compared as a literal built from the file bytes the test wrote; the exit
code is asserted against the status the test passed, so a driver that always exits 0 reads red on (a).
Round 2: (g) and (h) pull opposite ways, so a driver that reads either verdict word from the text reads
red on one of them; (i) and (j) compare the whole first line, so an unstripped or a lowercased name reads
red. Round 3: (k) asserts `resume` by identity with `None`, so a driver that prints the answer it was
told not to ask for reads red. Round 3 review: (c4) reads red on a driver that skips or resumes before it
reads `F`; (m) on a size cap, with or without a note; (n) on `utf-8-sig`; (o) on a driver that refuses an
in-repo `F`, adds it to the inputs or rewrites it; (p) on `strip(" ")`; the state of `F` (read before and
after every run, a missing one included) on a driver that deletes, rewrites, appends to, `chmod`s or
creates it; the jsonl line count on a driver that writes a second line.
Pinned readings, spec silent (the owner may overturn each; the open questions carry no entry yet, and (m)
or the `independent_of:` line check changes with the answer): an inspection report has no size cap, and the
`independent_of:` line carries `A.strip()` (R-GATE-07 says the model lands trimmed and says nothing of the
author's line). Not pinned, no test asserts it: an empty or whitespace-only `--model` beside a different
author (a row with `model: ""`), and a relative `--report-file` (it resolves against the driver's working
directory, not against `G`).
Round 4 (revision 7, R-GATE-07 with R-GATE-01, R-GATE-02 and R-GATE-05; open-question default J-4; H-8):
predicate: `INSPECT(M, A, st, F, h, s)` (0.7: six flags, a stage that ends in `-inspection`, `h` and `s`
from a `PROBE` of the same inputs) with names that pass token 3 appends exactly one row as the round-3
predicate says and prints an object with the key set K13 + `input_stamp`, `input_hash == h` and
`input_stamp == s`. Token 4 `report_unreadable` refuses, with exit 2, no row and an equal `TRUTHSNAP`: a
missing `F`; an `F` that is no regular file after following links (a directory, a FIFO); an `F` the driver
cannot read; and (J-4) an `F` whose first line reads `verdict: ` followed by the other status. A relative
`--report-file` resolves against the driver's own working folder, never against `--repo` (H-8). The row's
`model` holds `M.strip()` and the report's first stored line `independent_of: ` + `A.strip()`.
Violation (round 4): an inspection row lands without the probe's hash and stamp, so bytes the inspector
never read carry its verdict; a report that says `verdict: fail` on its first line is stored under a
`pass` row; a relative report path read from inside the repo picks up another file of the same name.
Check (round 4; the 19 cases of `fixtures/known-bad/C-GATE-16.stamp.json`, each run after a `PROBE` on a
fresh repo unless it says `fresh`): (4a) the round-4 known-good: `PROBE`, then `INSPECT("opus", "fable",
"pass", REPORT("pass", body), h, s)`: one row, exit 0, `KS`, `input_stamp == s == STAMP`, the stored
report's first line `independent_of: fable` (today: **RED**: the `PROBE` answer lacks `input_stamp`, and
the six-flag row call is a usage refusal: exit 2, empty stdout). (4b) the same with `--status fail` and
`REPORT("fail", body)`: one `fail` row, exit 1. (4c) an `F` the driver cannot read gives
`report_unreadable` each time, exit 2, no row, `TRUTHSNAP` equal, `input_hash` and `input_stamp` the
probe's, the detail the path as passed: `F` planted as a directory; as a link to a directory; as a FIFO
with no writer (the run sits under a 2.5 second limit of the test's own, inside the 3 seconds each
timeout case may take, so a driver that opens the FIFO reads red by time-out; the case asserts
`stat.S_ISFIFO` on the path before the run); at mode 000 (skipped as root); and missing (today: **RED**
through the six flags; with four flags the directory and missing-`F` cases already refuse, and the FIFO
case times out). Two more missing-`F` cases test the order: a fresh world (no `PROBE`, no `.truth/`
before, none after: the refusal opens no ledger) and a stale store (a pass row recorded, then
`ledger.db` deleted: token 4 over token 6; C-GATE-13 owns 4 over 5); both read **RED** today through the
six flags. (4d) J-4: `--status pass` with first line `verdict: fail`, and `--status fail` with first
line `verdict: pass`: `report_unreadable`, no row, a non-empty detail (free text: the path is pinned
only for a missing, a non-regular and an unreadable `F`); the same refusal in a fresh world; the same
beside a record that is a folder (`.truth/ledger.jsonl` made a directory, so token 5 would fire if it
came first: J-4 over places 5 to 7); and a first line `verdict: fail` followed by a carriage return (the
line-end characters come off before the compare, Q31's exact form) (today: **RED**: the six-flag line;
with four flags both locked cases `g_status_fail_text_says_pass` and `h_status_pass_text_says_fail`
assert the row these refuse). (4e) known-good beside (4d): the other verdict on line 2 with a matching
first line records (each status); an empty `F` records (round 3; retired at
revision 9, round 5 (5e): it refuses); a link to a regular `F` records. (4f)
H-8: with the working folder set to the parent of the repo, `--repo` given as a relative name and
`--report-file` given relative to that working folder, the row lands (a `fail` row, exit 1, with
`--independent-of` given with blanks on both sides of `fable`, so the stored first line reads
`independent_of: fable`) and the report's bytes come from that file; a file of the same relative name
planted inside the repo with other bytes stays unread (today: **RED**: the six-flag line; the rule
itself already holds at revision 2 with four flags, verified on the driver, so an earlier text of this
paragraph called the case a GREEN pin: section 0.7 colours rule; teeth: M61). All 19 cases read **RED**
today, each for the reason its `red_reason` gives.
B_f (round 4), `fixtures/known-bad/C-GATE-16.stamp.json`, key `round4_cases` (section 5): per case the
report recipe (`{"first_line": …, "body": …}` or `{"text": …}`, `{"fifo": true}`, `{"dir": true}`,
`{"link_to_dir": true}`, `{"link_to_file": true}`, `{"missing": true}`, `{"chmod": "000"}` beside the
text, `{"relative": <rel>, "decoy": <text>}`), the status, `fresh` or `between` where the case needs
them, the expected outcome (a refusal names `detail_is_report_path` or `detail_non_empty`, one of the
two) and `today`. The exact first-line form the driver compares: Q31; a stricter rule (refuse unless the
first line names the given status: Q27) stays unclaimed, so no case here plants a report without a
`verdict:` line and expects a refusal.
Tautology notes (round 4): (4d) asserts no row and equal stores, so a driver that records and then
complains reads red; (4e) keeps a driver that greps the whole report for the other verdict from passing;
the carriage return case keeps a driver that compares the line with its end characters kept from
passing; the FIFO case asserts `stat.S_ISFIFO` on the path before the run, and the mode-000 case reads
the mode back before it, so a plant that failed cannot read green; (4a), (4b) and (4e) keep a driver
that refuses every inspection from passing.
Round 4 review (stamp lane): the test pins the count of 19. A `PROBE` creates `.truth/` on a fresh repo,
so after a `PROBE` a refusal that opens the ledger leaves no trace: the fresh-world twins (a missing
`F`, J-4) have no `PROBE` and read red on such a driver. The stale-store case reads red on a driver that
probes the stores before it reads `F`; the folder-record case on a J-4 check that sits after place 5, 6
or 7. The J-4 detail is free text because no source pins it (a first draft pinned the path, an over-pin
a correct driver could fail). The locked cases `g_status_fail_text_says_pass` and
`h_status_pass_text_says_fail` stay (header table, Q25) and read red after the build; the other 17
locked inspection cases are carried (0.7), each re-run in the six-flag shape, the count pinned.
Round 5 (revision 9, R-GATE-07 with R-GATE-05 token 4 and R-GATE-12's blanks; K-7, L-4, M-8, D19): the strict
rule that round 4 left unclaimed (Q27) is now the spec's.
Predicate (round 5): an inspection row lands only when the report states `--status` (0.8): the first line of
the report file's decoded text, blanks at both ends removed, reads exactly `verdict: pass` under
`--status pass` or `verdict: fail` under `--status fail`. Every other readable report ends as token 4, case
two: `error` starts `report_unreadable`, the detail after the token holds the word `verdict`, exit 2, no row,
`status`, `row_id` and `report_bytes` `null`, `inputs`, `input_hash` and `input_stamp` filled, key set K13 +
`error` + `input_stamp`, `TRUTHSNAP` equal, the report file untouched. Case one (the file cannot be read)
keeps its detail, the path as passed (D19). A blank is what `str.isspace()` accepts (R-GATE-12): 29
characters on Python 3.14.7 with Unicode 16, U+0009 to U+000D, U+001C to U+001F, U+0020, U+0085, U+00A0,
U+1680, U+2000 to U+200A, U+2028, U+2029, U+202F, U+205F and U+3000; U+0000, U+001B, U+007F, U+180E, U+200B and
U+FEFF are no blanks. The test reads the decoded characters of the whole first line, however long (D5: no size
cap), never folded, so a no-break space inside the line or a full-width colon refuses.
Both cases sit at token 4: after tokens 1 to 3, before tokens 5 to
7 (C-GATE-13). The row's `report` = `independent_of: <author, trimmed>`, one `\n`, then the file's decoded
text whole: the verdict line stays as written, blanks included, never rebuilt. So in every inspection row the
report's second line, trimmed, reads `verdict: ` plus the row's `status` (the observable core of L-4, M-8).
The rule's mechanism, "one reading, at token 4, feeds the test and the row", stays a reading check (Q41): no
black-box case can change the file between two reads inside one run. The line never decides the status:
`--status` does, and the line can only agree or stop the run.
Violation (round 5): a relay types `pass` beside a report whose first line says `fail`, and the ledger keeps a
`pass` row over a failing report; a report with no verdict line lands a row nobody can check against its text;
a driver that tests a trimmed copy and stores it changes the report it claims to keep whole.
Check (round 5; the cases of `fixtures/known-bad/C-GATE-16.r5.json`, each run through `INSPECT` after a fresh
`PROBE`; the fixture stores each report as an escaped byte string). Refusals, each asserting the whole of the
predicate's case-two list: (5a) the other verdict on line 1, both ways (`verdict: fail` under `--status pass`,
`verdict: pass` under `--status fail`). (5b) a report with no verdict line (`# Report` and a finding), under
each status. (5c) text after the verdict on line 1: `verdict: pass, with notes`, `verdict: pass.`,
`verdict: pass verdict: fail`, `verdict: passed`, and `verdict: failed` under `fail`. (5d) the verdict on a
later line: `# Report\nverdict: pass`; an empty first line, then `verdict: pass`. (5e) an empty file under
each status; a file of blanks and line breaks only. (5f) other spellings of line 1 under the status they
resemble: `Verdict: pass`, `VERDICT: PASS`, `verdict:pass`, `verdict:  pass` (two spaces inside),
`verdict:\tpass`, `verdict : pass`, `> verdict: pass`, `verdict: pas`, and `verdict: Fail` under `fail`. (5i,
refusing half) no blank at the line's ends: a byte-order mark ahead of `verdict: pass`; U+200B behind it; an
invalid byte `\xff` inside line 1. (5j) the line ends at `\n` alone: `verdict: pass\rmore\n`,
`verdict: pass\u2028more\n` and `verdict: pass\x0bmore\n` refuse under `pass`. (5k) D19: `verdict: fail\r\n` under
`--status pass` refuses (the carriage return is a blank, the verdict still differs); a `--report-file` that
names no file refuses as case one, and the detail holds the path exactly as passed.
Rows (known-good), each asserting the row, its `status`, the exit code and (5m): (5g) the spec's own step:
line 1 `verdict: fail` followed by two spaces, then findings; run from the folder above the repository with a
relative `--repo` and a relative `--report-file`, `--model opus --independent-of "  fable  " --status fail`:
one row, `status: fail`, exit 1, the stored report's line 1 `independent_of: fable`, line 2 the file's line 1
with both spaces, `report_bytes` the stored report's UTF-8 length. (5h) blanks at the ends of line 1: leading
spaces; a tab ahead and `\r\n` behind; U+00A0, U+2003 and U+3000 around it; `\x0c` behind it; a file that
holds `verdict: pass` and no line break; the other verdict on line 2 behind a stating line 1 (each status).
(5i, recording half) an invalid byte on line 2 behind a stating line 1 records, and the stored text holds
U+FFFD there. (5m) on every recording case of this round and of the carry: `report == "independent_of: " +
A.strip() + "\n" + text`, with `text` the file's bytes decoded by the test itself;
`report.split("\n")[1].strip() == VL(status)`; `report_bytes == len(report.encode())`. (5n) the place in the
order: a report that states nothing beside equal model names gives `same_model` (3 before 4); the same report
beside a folder standing at `.truth/ledger.jsonl`, beside a `ledger.db` deleted after a `PASSROW`, and beside
`--expect-input-hash HASH0` gives `report_unreadable` each time (4 before 5, 6 and 7); on a fresh repository
with `HASH0` for both expect values it gives `report_unreadable` and no `.truth/` appears. Each fault is
planted after the case's `PROBE`. (5p) carry: the round-4 and locked cases of this claim that expect a row
re-run under the round-5 carry rule (0.8); `d_report_file_empty` and `4e_empty_report_records` have no carried
form and sit in the superseded table.
today (measured on the revision-2 driver): **RED** for every driver case, 81 of the lane's 83 tests. In 80 of
them the `PROBE` (one `--resume-only` run on a `spec-inspection` stage) answers exit 0 with no `input_stamp` key,
and the probe helper stops with `PROBE: the resume answer carries no input_stamp (R-GATE-02, revision 7)` before
the inspection call. The one case without a probe, `5n_fresh_repo_first_line_rule_opens_no_ledger`, sends the
six-flag `INSPECT` line straight in, and revision 2 answers `unrecognized arguments: --expect-input-hash ...
--expect-input-stamp ...`, exit 2, empty stdout. No case reaches a row or token 4. The lane's two self-checks run
no driver and read GREEN.
B_f (round 5), `fixtures/known-bad/C-GATE-16.r5.json`, key `round5_cases`: per case `report_escaped`,
`status`, the `expect` block (`row` or `refusal`, the exit code, `detail_has`), the setup verbs for (5n),
`today` and `red_reason`. The fixture counts its cases by letter, and the test pins the counts. The review
additions (5q) to (5t) sit in `fixtures/known-bad/C-GATE-16.report.json`, key `report_cases`, in the same shape
(plus `report_parts`, a report built from repeated pieces), counted by letter the same way.
Tautology notes (round 5): each refusal case has a recording neighbour that differs in one feature (a blank
against a non-blank mark, `\n` against `\r`, line 1 against line 2), so a driver that refuses every report and
one that accepts every report both read red; (5m) computes the expected report from the fixture's bytes in the
test's own process; (5n) asserts each planted fault alone gives its own token on a stating report before it
trusts the order.
Mutation proof (round 5), one mutant at a time in a scratch revision-9 driver (the revision-2 driver plus the
round-4 stamp, stale-store and token rules and the round-5 verdict-line rule; it passes all 83 tests of the lane
file), the whole lane run against each, case counts measured: M80 (only the other verdict refuses; any other
first line records) → 36 of the 39 case-two refusals, (5b) to (5f), (5i), (5j), (5n) and (5r) to (5t); (5a) and
(5k) name the other verdict, so that driver refuses them too. M81 (the verdict line searched on any line) →
(5d) (2). M82 (`startswith` in place of equality) → (5c) and the refusals with a mark or a break behind the
verdict: one of (5i), the three of (5j), one of (5r) and the refusing case of (5t) (11 cases). M83 (the line
case-folded before the test) → (5f) (3). M84 (inner blanks collapsed before the test) → (5f) (2) and (5s) (1).
M85 (line ends stripped, other blanks kept: `rstrip("\r\n")`) → (5g), six of (5h), four of (5q) and the recording
case of (5t) (12). M86 (the stored report rebuilt from the trimmed line) → the same 12 cases, through (5m). M87
(decoded as `utf-8-sig`) → (5i), the byte-order mark. M88 (the case-two detail without `verdict`) → all 39
case-two refusals. M89 (the verdict test run after token 6, after token 7 or after the ledger opens) → (5n) (2, 4
and 2 of its cases). M90 (`splitlines()[0]` for the first line) → (5j) (3), (5q) (3) and (5e) (2), where it
raises on an empty file; M90b (the same, guarded against an empty file) → (5j) and (5q) only. M91 (the row's
status read from the report, so a mismatch records in place of refusing) → (5a) (2) and (5k).
Round 5 review (report lane): four wrong readings of the blank rule stayed green against the 48 cases of
`C-GATE-16.r5.json`: a blank list typed by hand (M85b), a strip of every control character (M85c), a
compatibility fold of the line before the test (M84b) and a test of the head of a long line only (M90c). Ten
more cases close them (`fixtures/known-bad/C-GATE-16.report.json`, key `report_cases`). (5q) blanks at the edge
of `str.isspace()` on both ends of line 1, each recording: U+001C to U+001F under `pass`; U+0085 under `fail`;
U+1680 and U+202F ahead, U+2028, U+2029 and U+205F behind, the line still ending at `\n` alone; and one case
that holds all 28 blanks but the line feed, ahead in order and behind in reverse. A fifth reading, a hand-made
list that misses U+2000 to U+2002 and U+2004 to U+200A (M85d), outlived the first nine cases, so the tenth
holds every blank. (5r) the controls beside them that are no blank refuse: U+0000 behind the verdict, U+001B
ahead of it. (5s) look-alikes that a Unicode fold would join refuse: U+00A0 after the colon (blanks count at the
ends only) and U+FF1A for the colon. (5t) a first line longer than every read buffer (4 096, 8 192, 65 536 and
1 048 576): `verdict: pass`, then 1 100 000 blanks, then a letter, refuses (a reader of a head only sees the
verdict); 1 100 000 blanks ahead of `verdict: fail` strip away and record, the whole text stored. Neighbours:
(5r) stands beside (5q) (a control that is no blank against ones that are), (5s) beside (5f) (the same marks
inside the line against at its ends), and the two (5t) cases differ in where the blank run sits.
Mutation proof (review additions), the same way: M84b (compatibility folding, NFKC, before the test) → (5s) (2).
M85b (a blank list typed by hand: space, tab, `\r`, `\x0b`, `\x0c`, U+00A0, U+2003, U+3000) → (5q) (4). M85c
(every control character up to U+0020 counts as a blank, plus U+0085, U+00A0, U+2003 and U+3000) → (5r) (2) and
two of (5q). M85d (every blank but U+2000 to U+2002 and U+2004 to U+200A) → the every-blank case of (5q) alone; no
smaller case reaches it. M90c (a head only is tested: the first 4 096 characters of the line, the first 4 096
bytes of the file, a 1 MiB head, or a cut after 1 000 leading blanks) → (5t): both cases for the three heads, the
refusing case alone for the cut. Planted in the review and red on cases that stood already: M87b (decoded with
`errors="ignore"`) → (5i) (2) and the carried case `l_report_bytes_verbatim_crlf_and_invalid_utf8` of (5p).
Stored-text mutants, each red on (5m) or on a carry case: the report stored without its first line, without the
`independent_of:` line, or with that line after the verdict line (38 tests each, every test that expects a row);
`report_bytes` counting characters (9); `A` stored untrimmed (5); `M` stored untrimmed (2); invalid bytes dropped
from the stored text (2); CRLF turned to LF (2); the text cut at 4 096 characters (2); trailing blanks cut (34);
leading blanks cut (10). A driver with no verdict test (the revision-8 world) reads red on the 39 refusals; one
that refuses every report, on 42 tests. An equivalent mutant (`or False` appended to the test) stays green, as it
must.
The lane's two self-checks run no driver and read GREEN today. One feeds the lane's own oracle (`unescape`,
`firstline`, `states`) texts that must state a status and texts that must not, near misses of the claim among
them, and refuses a broken fixture escape. The other reads each fixture report with that oracle and checks it
against its case (a recording case states its status, a refusal does not), that rows and refusals sit under each
status, that (5i), (5j) and (5t) hold both outcomes, that the every-blank case holds each of the 28 blanks once at
each end (the set comes from `str.isspace()` over the whole code point range, so a Python with another table
fails this check, never a driver case), and the counts by letter.
Covers: R-GATE-07, R-GATE-02 (never resumes), R-GATE-05 (`mode`, `resume: null`), R-GATE-08 (the report
file stays untouched), R-GATE-12 (what a blank is).

#### C-GATE-17 · The same model may not inspect its own work
Predicate: when `strip().casefold()` of `--model` equals that of `--independent-of` (revision 7, J-6: or
one of the two contains the other), the outcome is an
error object (0.2) with token `same_model` (detail names the model), exit 2, no row, ledger files
byte-identical (or, on a fresh repo, no `ledger.jsonl` and an empty or absent `gate` table, 0.2), `status: null`,
`row_id: null`, `ok: false`. The comparison happens before the report is read and before the ledger is
probed (revision 2, R-GATE-05's token order), before any ledger write, and regardless of `--status`;
`--force` never reaches this check, since `--force` beside `--inspection` is a usage refusal (revision 2,
R-GATE-01, C-GATE-01 (k); round 1 let it through and pinned "force never bypasses"). Scope: the
inspection shape; no other equality (same slug, same stage) is a refusal.
Evidence: E1 + E3 + E2.
Violation: `opus` vs `Opus` or `opus ` passes as "different"; the refusal is printed but the row is
written anyway; `--force` bypasses the check; the refusal is a usage refusal (empty stdout) so a wrapper
cannot read the token.
Check: `stdout_obj["error"].startswith("same_model: ")`; `exit == 2`; jsonl bytes/`gate` count
unchanged; stdout is a K13 + `error` object (not empty).
B_f (fixture `C-GATE-17`): (a) the spec's own line: `--model opus --independent-of opus --status pass`
→ error object, exit 2, line count unchanged. (b) `--model Opus --independent-of opus` → same. (c)
`--model " opus" --independent-of "opus "` → same. (d) superseded (header table): `--force` beside
`--inspection` is now C-GATE-01 (k), a usage refusal with empty stdout; the locked fixture case
`d_force_never_bypasses` asserts a `same_model` object there. Round 3: (d2) `--model opus --independent-of
opus --status fail` on a ledger holding a passing `spec-inspection` row for the same bytes → `same_model`,
exit 2, line count unchanged (no row, and no bypass by history; today: GREEN on the token, RED on K13).
(h) `--model opus --independent-of opus --status pass --report-file G/docs/none.md` (missing) →
`same_model`, never `report_unreadable` (R-GATE-05 order; today: GREEN on the token, RED on K13). (i) the
same pair with `G/.truth/ledger.jsonl` a directory → `same_model`, never `ledger_unwritable` (C-GATE-13
(g); GREEN on the token, RED on K13). Known-good: `--model opus --independent-of fable` → a row
(C-GATE-16).
Round 2 (both sides normalized): `strip()` and `casefold()` apply to `--model` and to `--independent-of`
alike, so a value that needs both on the `--independent-of` side alone still names the same model: (e)
`--model opus --independent-of " Opus "` → `same_model`, exit 2, no row, `jsonl_absent: true`. (f)
`--model opus --independent-of OPUS` → same. (g) `--model opus --independent-of "\tOpus\n"` → same (a tab
and a newline count as whitespace for `strip()`). The round-1 cases (b) and (c) put the upper case on the
`--model` side and split the spaces; a driver that normalizes `--model` fully and `--independent-of` by
`strip()` alone passes (a)–(d) and reads red on (e) and (f).
Round 3 review (fixture `C-GATE-17.inspection.json`): (e2) `--model Maß --independent-of MASS` →
`same_model` (the claim says `casefold()`: `"Maß".casefold() == "mass"`, while `"Maß".lower() == "maß"`).
Near misses that must record a row (known-good): (kg2) `--model opus --independent-of "op us"` → a row,
exit 0, `report_bytes == 27` (`strip()` trims the ends; an inner space makes another name); (kg3) `--model
opus --independent-of opus-4 --status fail` → a row, exit 1 (the names compare whole, never by prefix;
aliases stay the caller's duty, R-GATE-07). `--force` beside `--inspection` never reaches this test
(C-GATE-01 (k)); two refusal cases hold that line, each with a control, the same line without `--force`,
which must give the `same_model` object (so the refusal belongs to the flag, not to a driver that refuses
the inspection):
`d2_force_with_inspection_refused` on a fresh repo (not the history case (d2) above, which the fixture
names `d2_passing_spec_inspection_row_never_bypasses`) and
`d3_force_with_inspection_refused_over_history` with `--model " Opus" --independent-of "opus "` over a
ledger that holds a passing inspection row for the same bytes. Each expects exit 2, usage on stderr, nothing
on stdout, no row, the jsonl bytes and the gate count unchanged (nothing created on the fresh repo). They
replace the retired locked case `d_force_never_bypasses`.
Tautology closed: (b), (c) and (d2) pin the normalization and the no-bypass path; (h) and (i) plant a
second fault each and accept `same_model` alone, so a driver that reads the report or probes the ledger
first reads red; the known-good row keeps a driver that refuses every inspection red. Round 2: (e)–(g)
keep `--model` plain, so only the `--independent-of`
side's normalization decides; C-GATE-16 (j) keeps the two models' spelling in the record, so (e)–(g)
cannot pass by lowercasing what the ledger stores. Round 3 review: (e2) reads red on a driver that lowers
instead of casefolding; (kg2) on one that drops every space before it compares; (kg3) on a prefix test; the
refusal cases read red on a driver that accepts `--force` (the revision-1 driver does, and answers
`same_model`), and their controls read red on a driver that refuses the inspection itself. Today: the row
aspect of every case reads GREEN and the object aspect RED (no `mode`, a `resume` answer); both refusal
cases read RED.
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
Round 4 (revision 7, R-GATE-07 with the J-6 default): predicate: token 3 `same_model` also refuses when
one of the two trimmed, case-folded names contains the other as a substring (`opus` inside `x-opus-1`), in
either direction. The driver holds this rule itself; the workflow's copy (C-GATE-25 round 4, N-2) only
stops a run sooner. The refusal keeps its place in the order: after tokens 1 and 2, before the report read
and every ledger probe, with `input_hash`, `inputs` and `input_stamp` filled.
Violation (round 4): `--model opus --independent-of x-opus-1` records an inspection of a model's work by
that same model under a longer name.
Check (round 4, all through `INSPECT`; the 14 cases of `fixtures/known-bad/C-GATE-17.stamp.json`, each
after a `PROBE`): (4a) refuse these pairs of `--model` against `--independent-of`: `opus-4` against
`opus`; the same pair on a repo with no `.truth/` and no `PROBE` (the values come from the test's own
digest and `STAMP`, and the folder must stay absent); `opus` against `opus-4`; `x-opus-1` against
`opus`; `Opus-4` against `OPUS`; `x-Maß-1` against `MASS` (containment after full case folding:
`"x-Maß-1".casefold()` reads `x-mass-1`, while `.lower()` keeps the `ß`); ` opus ` against `x-opus-1`;
and `x-opus-1` against ` opus ` (containment after trimming, on either side): `error` starts
`same_model`, exit 2, no row, `TRUTHSNAP` equal, the detail holds a trimmed, case-folded name of one
side or the other (a pair names one model twice, so which name the driver prints stays its choice),
`input_hash` and `input_stamp` the probe's values (today: **RED**: the `PROBE` answer lacks
`input_stamp`, and the six-flag row call is a usage refusal, exit 2 with empty stdout; with four flags
the revision-2 driver records every one of these pairs, and the locked known-good
`kg3_longer_name_is_another_name` asserts that for `opus` against `opus-4`). (4b) known-good: `opal`
against `opus`, `fable` against `opus`, and `op us` against `opus` each record one row (the last a
`fail` row, exit 1; today: **RED** for the same two reasons). (4c) order: a containing pair with a
missing report gives `same_model` (token 3 over 4); a containing pair with an input at mode 000 gives
`input_unreadable` (2 over 3; skipped as root; `inputs: []`, hash and stamp `null`); a containing pair
beside a record that holds a pass row and an index that is gone gives `same_model` (3 over 6, so a
driver that probes the stores before it compares the names reads red; C-GATE-13 owns 3 over 5, and this
lane's C-GATE-16 owns 4 over 6). All 14 cases read **RED** today, each for the reason its `red_reason`
gives.
B_f (round 4), `fixtures/known-bad/C-GATE-17.stamp.json`, key `round4_cases` (section 5): `{"model",
"independent_of", "status", "expect": "same_model", "row" or "input_unreadable", "today"}` per pair,
with `fresh`, `report: "missing"` and `between` (planted changes after the probe) where the case needs
them.
Tautology notes (round 4): the fixture holds both directions, an infix, and a padded name on each side,
so a prefix test, a one-way test or a test that trims one side reads red; `x-Maß-1` keeps a containment
test that lowercases from passing (the claim's word is `casefold()`); `op us` keeps a driver that drops
blanks before it compares from passing; the known-good pairs share three letters, so a similarity score
would refuse them.
Round 4 review (stamp lane): a `PROBE` creates `.truth/` on a fresh repo, so after a `PROBE` a refusal
that opens the ledger leaves no trace in `TRUTHSNAP`; the fresh-world twin of the first pair has no
`PROBE` and reads red on such a driver. The locked case `kg3_longer_name_is_another_name` asserts the
opposite (a row for `opus` against `opus-4`); it stays (header table), reads red after the build, and
the pair lives on as `4a_opus_against_opus_4`. The carry re-runs the other 12 locked inspection cases
and the two locked `--force` refusals with their twins; the test pins the counts (14 cases, 12 and 2
carried).
Round 5 (revision 9, R-GATE-07; K-7): carry only (0.8). The locked cases that expect a row
(`known_good_different_models`, `kg2_inner_space_is_another_name`) re-run with a stating report and keep every
assertion; the report literal and `report_bytes` move by the verdict line, and C-GATE-16 (5m) holds on the row.
The twins of `d2_force_with_inspection_refused` and `d3_force_with_inspection_refused_over_history` (the same
line without `--force`) answer `same_model`, so they expect no row and keep their locked report, since token 3
fires before token 4 (C-GATE-16 (5n)); the lane runs each twin a second time with a stating report, so the
refusal belongs to the equal names whatever the report says. The `--force` lines themselves stay usage
refusals, and the other `same_model` refusals keep their locked report. A driver that drops inner blanks before
it compares the names reads red on the `kg2` carry; one that accepts `--force` beside `--inspection`, on both
twins; one that refuses every inspection at token 4, on both row carries. today (measured on the revision-2
driver): **RED**, the `PROBE` answers with no `input_stamp` key, as for C-GATE-16 round 5.
Covers: R-GATE-07, R-GATE-05 (token order), R-GATE-01 (`--force` beside `--inspection`).

#### C-GATE-18 · Inspection never resumes and never takes `--force`; every relayed verdict becomes a row
Predicate: an inspection run appends one row whatever the ledger holds: a latest `pass` row for the same
(`slug`, `stage`) on the same input hash does not skip it, a latest `fail` row does not change it, and
there is no `--force` in inspection mode (a usage refusal, C-GATE-01 (k)); the stdout object has
`skipped: false`, `resume: null`, `mode: "inspection"`, `row_id` = the new row's id, and the driver
exits 0 on `pass`, 1 on `fail` (revision 2, R-GATE-02, I-1: the model has spent its answer by the time
the driver runs, so a skip would drop a verdict; inspection finding 1 showed a `fail` verdict vanishing
behind a resumed `pass`. Round 1 had inspection obey resume and `--force` like a checker stage). The
caller asks first through `--resume-only` (C-GATE-27), never through the inspection run. Resume stays
keyed by slug+stage for checker stages, so a `spec-inspection` row never skips a `spec` run and vice
versa. Scope: inspection mode; the resume behaviour of checker mode is C-GATE-04/05. Evidence: E1 + E3 +
E2.
Violation: an identical pass inspection is skipped (the second inspector's fail never lands: inspection
finding 1); `--force` is accepted on an inspection and decides whether the verdict is recorded; the
object carries a `resume` answer, so a consumer believes resume ran; a `fail` after a `pass` exits 0
because "the stage already passed".
Check: row count `+1` on every inspection run; `resume is None`; `skipped is False`; the exit code per
`--status`; `ledger.py resume` run by the test before the inspection shows what the driver ignored
(`skip: true` in (a) and (e)); the rows written before the run stay byte-identical.
B_f (fixture `C-GATE-18`; the locked cases `a_second_inspection_skips` and `b_force_records_new_row`
assert revision 1 and are superseded, header table; the new cases take new names, §5): (a) inspection
`pass` (opus/fable) then the same command again → row 2, `skipped: false`, `resume is None`, exit 0,
while the oracle `ledger.py resume` answered `skip: true` before the run (today: RED, the driver skips).
(b) moved to C-GATE-01 (k): `--inspection … --force` → usage refusal, exit 2, empty stdout, no row
(today: RED, the driver accepts the flag). (c) inspection `fail` then the same again → row 2 (GREEN on
the row today, RED on K13). (d) inspection pass on `--stage spec-inspection`, then a checker run `BAD1`
on `--stage spec` → runs (`no gate yet`; GREEN on the decision, RED on K13). (e) the spec's own R-GATE-02
line: inspection `pass`, then `--status fail` on the same bytes → row 2 with `status: fail`, exit 1,
`ok: false`, the pass row untouched (C-GATE-21 prefix) (today: RED, the driver skips and exits 0 with
`ok: true`). (f) three inspections in a row (pass, pass, fail) → rows 1, 2, 3 with those statuses in
order and `ledger.py log` listing all three (RED). Known-good doubles as (a).
Round 3 review (fixture `C-GATE-18.inspection.json`): (a) `a2_second_inspection_records`, (e)
`e_fail_after_pass_records`, (f) `f_three_inspections`. Added cases: (c2) `c2_pass_after_fail_records`,
fail then pass on the same bytes → row 2 `pass`, exit 0, the fail row untouched (a latest `fail` changes
nothing either way). (d2) `d2_spec_pass_never_skips_spec_inspection`, the other half of (d): a passing
checker row on `--stage spec` never stands for `--stage spec-inspection`, so an inspection `fail` there
lands as row 2, exit 1. (e2) `e2_fail_after_a_ledger_py_pass_row_records`, (e) read as the spec words it
("record a passing `spec-inspection` row"): the pass row comes from `ledger.py gate` itself, then a second
inspector (`sonnet`) says `fail` on the same bytes → row 2 `fail`, exit 1, the pass row untouched. (b2)
`b2_force_beside_inspection_refused_after_a_pass` and (b3)
`b3_force_beside_inspection_refused_on_a_fresh_repo`, the no-`--force` half of this claim, which C-GATE-01
(k) also owns: exit 2, usage on stderr, nothing on stdout, no row, no `.truth/` on the fresh repo; each runs
a control, the same line without `--force`, which must record its row (so the refusal belongs to the flag).
Today the row aspect reads RED for (a), (e), (e2), (b2), (b3) and (f) (the revision-1 driver skips, or
accepts the flag) and GREEN for (c), (c2), (d) and (d2); the object aspect reads RED for every case.
(After the build, commits `6efa782` (driver) and `c874eac` (workflow): GREEN in the round-3 lane files.)
Tautology closed: (a) and (e) run against a ledger where the oracle says skip, so a driver that honours
resume reads red on the row count and (e) on the exit code; (c) and (d) keep checker-mode resume intact,
so "never resume anywhere" reads red on C-GATE-04; the oracle call is the test's own subprocess. Round 3
review: (e2) reads red on a driver that skips when the pass row came from `ledger.py`; (c2) and (d2) pin the
other directions (a `fail` never blocks a later `pass`; a checker row never stands for an inspection stage);
the prior rows' bytes read red on a driver that rewrites history; the refusal cases read red on a driver
that accepts `--force`, and their controls on one that refuses the inspection itself.
Round 4 (revision 7): predicate unchanged. The cases of this claim that run `--inspection` or
`--resume-only`, or that run checker mode on a stage ending in `-inspection`, re-run under the carry rule
of 0.7 (R-GATE-01 six flags and the N-9 and J-2 defaults, R-GATE-05 `KS`); a case that plants a ledger
line in one store alone must bring the stores in step first (R-GATE-13) or expect `ledger_stale`
(C-GATE-29).
Round 5 (revision 9, R-GATE-07 and R-GATE-02; K-7, L-2): "every relayed verdict becomes a row" reads, from
revision 9 on, "every relayed verdict that the report's first line states becomes a row"; a verdict the report
does not state ends as `report_unreadable` with no row (C-GATE-16 round 5). Inspection mode itself still never
resumes. Whether a later resume-only probe may skip on a row is C-GATE-27's (L-2).
Check (round 5; the carried entries and the new case sit in `fixtures/known-bad/C-GATE-18.resume.r5.json`):
(5a) carry: the cases that expect a row (`c_after_fail_runs_again`,
`d_inspection_stage_never_greens_spec`, `a2_second_inspection_records`, `e_fail_after_pass_records`,
`e2_fail_after_a_ledger_py_pass_row_records`, `c2_pass_after_fail_records`,
`d2_spec_pass_never_skips_spec_inspection`, the twins of `b2` and `b3`, and `f_three_inspections`) re-run with
a stating report for each call's own status (0.8): the same rows in the same order. (5b) a new neighbour of
`f_three_inspections`: three calls, `pass`, `fail`, `pass`, where the second report states `pass` under
`--status fail`: two rows land (the first and the third), the second call answers `report_unreadable`, exit 2.
today: **RED** (derived: usage refusal at revision 2).
B_f (round 5), `C-GATE-18.resume.r5.json`: key `round5_carry` (10 entries; per entry its kind, name, `teeth`,
`today` and `red_reason`) and key `round5_cases` (1 case, (5b); per call its `status`, the status the report
states, its body and the expected outcome), `lane_faults` for the faults of the lane.
Mutation proof (round 5): M91 (the row's status read from the report) reads red on (5b): a third row lands.
Lane fault RS9 (token 4 refuses every report, stating ones included, so no inspection row lands) turns all ten
carried entries red, and the first and the third call of (5b).
Covers: R-GATE-02, R-GATE-07, R-GATE-01 (`--force` beside `--inspection`).

#### C-GATE-19 · The driver touches nothing under the repo except `.truth/`
Predicate: for every outcome (pass, fail, timeout, cannot-start, skip, usage refusal, error object,
inspection, resume-only answer), `TREE(G)` (0.5: every regular file's sha256 and mode, every directory,
excluding `.truth/`) is identical before and after the run, the input files' `st_mtime_ns` are unchanged,
and nothing under `tmp_path` outside `G/.truth/` appears, vanishes or changes (file bytes, mode and
`st_mtime_ns`; directory mode; link target), the test's launch cwd and `HOME`, both pointed at empty
directories under `tmp_path`, staying empty. R-GATE-08 also says the driver "never touches the input
files, the checker, or the report file": the report file an inspection reads, and a checker that is a
script file, sit in that same walk, so a run that rewrites their bytes (a CRLF pass), changes their mode
or touches them reads red. A checker that writes files is excluded from this claim by the spec (the test
uses stubs that write nothing except where a sentinel is the point, and then asserts the sentinel is the
only difference). Scope: the driver process itself and `ledger.py`'s work on its behalf (confined to
`.truth/`, Q3); revision 2 (R-GATE-08, I-10) names what `.truth/` may hold once the driver process has
exited, a subset of `ledger.jsonl`, `ledger.db` and `.gitignore` (the SQLite journal lives only while a
transaction stays open, so none remains), and forbids bytecode beside the driver or `ledger.py`.
Evidence: E2 (the test's own tree walk).
Violation: the driver writes a `gate_phase.log`, a `.gate_phase_cache.json`, a `__pycache__` under the
repo (it runs with `-I` and the driver is not under `R`, but a checker copied into `R` could create one:
the stubs are `-c` strings so none appears), or rewrites an input to normalize line endings before
hashing; it does the same to the report file, re-saves or touches the checker script, or leaves a
`ledger.db-journal` or another scratch file in `.truth/` after it exits.
Check: the world walk (every path under `tmp_path` outside `G/.truth/`: file sha256, mode and
`st_mtime_ns`, directory mode, link target) equal before/after, `TREE(G)` and each input's `mtime_ns`
included; the test first sets every file in that walk to one fixed past time (`PAST_NS`) and checks the
setting took, so a driver that touches a file, or writes the same bytes back, moves `mtime_ns` on any
filesystem, a coarse clock included; `os.listdir(cwd) == []`, `os.listdir(HOME) == []`,
`os.listdir(XDG_CACHE_HOME) == []`; once the process exited, `set(os.listdir(G/.truth))` is a subset of
`{"ledger.jsonl", "ledger.db", ".gitignore"}`.
B_f (fixture `C-GATE-19`): the spec's own line, once per outcome: (a) `OK`, (b) `BAD1`, (c) `SLEEP(5)`
+ `--timeout 1`, (d) `MISSING`, (e) skip after a pass, (f) `--stage Spec` refusal, (g)
`ledger_unwritable` (jsonl as a directory; `TREE` still excludes `.truth/`), (h) inspection pass. Each
asserts `TREE` equality and empty cwd/HOME. Round 3 (R-GATE-08 revision 2): (i) `gate_phase.py` and
`ledger.py` copied byte for byte to `tmp_path/scripts/` and the copy run on `OK` → no `__pycache__` and
no `.pyc` anywhere under `tmp_path/scripts/` afterwards, the two files' bytes unchanged (today: GREEN,
the driver sets `sys.dont_write_bytecode` before its import). (j) two `OK --force` runs → after each,
`set(os.listdir(G/.truth)) <= {"ledger.jsonl", "ledger.db", ".gitignore"}`, the three files R-GATE-08's
pass/fail line names (GREEN; a journal left behind by a closed run reads red). (k) `--resume-only` (on a
fresh `G`, and after an `OK` pass) and (l) `OK --pin-input docs/specs/a.md` with `PINSPEC(PIN_OK)` →
`TREE` equality and empty cwd/HOME, the K13 object parsed (today: RED on the object; the tree stays equal
by accident, since the unknown flag refuses and touches nothing). (m) the report file: an inspection pass
(`--model opus --independent-of fable --status pass`), the same under `--status fail`, and a `same_model`
refusal (`--model opus --independent-of opus`, on a fresh `G` and against a ledger that holds one pass
row), each reading a report file of bytes a text pass would damage (CRLF, trailing blanks, a tab, bytes
that are no UTF-8, no final newline; mode 0640) → the file's bytes, mode and `mtime_ns` stay as they were;
a pass row, a fail row, no new row (GREEN). (n) the checker script: `python3 <script>` with the script
outside `G` and then inside `G` (mode 0640) → a pass row lands, the script's bytes, mode and `mtime_ns`
stay as they were (GREEN). (o) every ending: after a pass, a fail (`BAD1`), a timeout (`SLEEP(5)` +
`--timeout 1`), a checker that cannot start, a skip, a usage refusal (`--stage Spec`), an `input_missing`
object, a `ledger_unwritable` object and a `report_unreadable` object, the world walk equal and `.truth/`,
when it exists, lists nothing beyond the three files (the usage refusal leaves no `.truth/` at all, 0.2);
the usage refusal, the `input_missing` and the `report_unreadable` endings also run against a ledger that
already holds one pass row, where `ledger.jsonl` also keeps its inode and `mtime_ns` (GREEN). Mutation
sweep row: a driver copy that writes `R/.gate_phase.last.json` → every case red; a copy that rewrites the
report file with LF endings or touches the checker script → (m), (n) red; a copy that leaves a stray file
or a `ledger.db-journal` in `.truth/` at any one ending → (o) red.
Tautology closed: `TREE` is computed by the test from the bytes; a run that changes nothing because it
did nothing reads red elsewhere (C-GATE-05/06 demand the row), so this claim cannot be satisfied by a
no-op driver. (m), (n) and (o) read GREEN on today's driver and guard what the build must keep; their
teeth are the sweep rows above, not a red today.
Round 4 (revision 7, R-GATE-08): predicate, added to the round-3 one: the driver writes nothing into the
folder that holds its scripts. For every outcome, the recursive listing of `SCRIPTS_COPY` (names, bytes,
modes) reads the same before and after a run made with `-I`, without `-B`, and with
`PYTHONDONTWRITEBYTECODE` and `PYTHONPYCACHEPREFIX` unset: no `__pycache__`, no `.pyc`, no temp file.
After any run `.truth/` holds no name beyond `ledger.jsonl`, `ledger.db` and `.gitignore`: no journal, no
`-wal`, no `-shm`, no lock file, the refusals of tokens 5 to 8 included.
Violation (round 4): a `__pycache__` folder appears beside the driver in a plugin folder that other repos
share read-only; a `ledger.db-journal` or a lock file stays in `.truth/` after a refusal and shows up as
an untracked file.
Check (round 4, each through `SCRIPTS_COPY`): (4a) a checker pass row (today: GREEN, measured; teeth:
M54). (4b) a skip (GREEN, derived). (4c) a `ledger_stale` refusal (today: **RED**: no such refusal). (4d)
an inspection row through `INSPECT` (today: **RED**). (4e) a resume-only answer (GREEN, derived). (4f) a
usage refusal (GREEN, derived). (4g) an `internal_error` refusal through `RAISING_LEDGER` (today: **RED**:
traceback). (4h) a copy that already holds `__pycache__/ledger.cpython-00.pyc` with five stale bytes: the
file keeps its bytes and nothing joins it (today: GREEN, measured). (4i) a `ledger_unwritable` refusal
(token 5: `ledger.jsonl` as a directory; GREEN, measured) and (4j) an `inputs_changed` refusal (token 7,
an inspection: an input written back with the same bytes between the PROBE and the INSPECT, so only its
change time moves; **RED**: no such refusal), the two refusals of tokens 5 to 8 that (4g) does not reach.
(4k) a fail row (`BAD1`), (4l) a timeout (`SLEEP(5)` + `--timeout 1`) and (4m) a checker that cannot start
(GREEN, measured), (4n) an `input_missing` refusal (token 1; GREEN, measured), (4o) an `input_unreadable`
refusal (token 2, an input of mode 000; **RED**: today a `PermissionError` traceback out of `ledger.py`'s
`sha256_file`, exit 1, nothing on stdout; the case skips for root, plants the mode through `plant_mode`,
which asserts the mode took hold and restores it in a `finally`), (4p) a `same_model` refusal, (4q) a
`report_unreadable` refusal and (4r) an inspection fail row (the last three through `INSPECT`; **RED** at
the PROBE: today's answer has no `input_stamp`, so the INSPECT line cannot carry its two `--expect-*`
values). (4s) a `--help` run and (4t) a `-h` run, each the line of (4a) with that one flag added: the help
ending of R-GATE-01 (k), help text on stderr, exit 2, nothing on stdout, no `.truth/` (GREEN, measured). The
test asserts that each line equals (4a)'s plus its flag and that the checker matches, so nothing else can
refuse it, and (4a), the same line without the flag, ends in one pass row.
Why (4k) to (4r): the predicate says "for every outcome". Ten cases left eight endings open: a driver copy
that writes a stray file beside its scripts on one ending only (a fail row, a timeout, a checker that
cannot start, `input_missing`, `input_unreadable`, `same_model`, `report_unreadable`, an inspection fail
row) passed (4a) to (4j), measured on eight such copies. Each of the eight cases now reads red under the
copy that strays on its ending, and only under that one (measured: one red, nineteen green per copy).
Why (4s) and (4t): the driver answers `-h` and `--help` in a branch of its own, before it parses the rest of
the line, and R-GATE-01 (k) names that ending. A copy that strays only there passed (4a) to (4r), measured on
three copies (both spellings, `--help` only, `-h` only); the copy for both spellings now turns (4s) and (4t)
red and no other case, and each single-spelling copy turns its own case red alone. (4f) has teeth of its own
beside M54: a copy that strays in the usage-refusal path only turns (4f) red and no other case.
B_f (round 4), `C-GATE-19.carry.json` (this lane's descriptor, the file the test reads), key
`round4_cases`: setup verbs, the run, the expected outcome and `today` per case. Mutant M54 (the line that
stops byte-code writing removed) turns every case (4a) to (4t) red, each through the first import of
`ledger`; a stray file on one ending only turns that ending's case red and no other; on a revision-7
build (4c) also reads red under M64 (the index rebuilt and the run goes on: exit 0, a skip) and (4j) under M70c
(the hash compared alone: a row lands, exit 0).
Tautology notes (round 4): the listing walks the copy recursively and compares bytes, so a rewritten `.py`
file reads red; the run uses the copy and not the plugin's own scripts folder, so a cache left by another
test cannot mask a write; the `.truth/` listing uses `os.listdir`, hidden names included; (4o)'s planted
mode is asserted (an open of the input must raise `PermissionError`) before the run, so a filesystem that
ignores the mode fails the case loudly and never lets the refusal pass for a read that worked; (4s)'s and
(4t)'s line is asserted equal to (4a)'s plus its one flag, so a typo that lets another usage refusal answer the
case (a bad `--stage`) fails loudly and the stray-write teeth stay on the help branch (measured: a typo in the
`--help` case and a `-h` case with its flag dropped each turn that case red before the driver runs).
Carry lists (round 4 review): the lane holds the grep of 0.7 to account in a green-today self-check, one
parameter per carried claim, no driver run (`test_C_GATE_19_r4_carry_lists_name_every_locked_case_and_resolve`).
It reads both places the grep looks. Every locked descriptor value that runs `--inspection` or `--resume-only`
(`flags` before any `--`, or a non-null `inspection`) sits in a carry entry's `covers` or under `not_carried`
with its reason. Every locked Python test of the claim that no descriptor drives (no `parametrize`, or inline
cases in its decorators) and whose docstring, code or decorators hold one of the four words is named by a
`module` + `test` entry. The comparison lives in `carry_list_problems`, and
`test_C_GATE_19_r4_carry_list_check_says_no_to_planted_gaps` runs it and the scan on planted gaps: a locked case
no entry carries, an entry for no case, a case on both lists and an unnamed test each read as their own kind of
problem, and the scan finds an unparametrised test that runs `--resume-only`, one whose docstring says
`--inspection` and one with an inline `-inspection` case, and passes over a test of another claim, a test with no
carry word, a descriptor-driven test and a helper; the descriptor reader finds `--resume-only` before any `--`
and a non-null `inspection` at any depth, and passes over `--resume-only` after the first `--` (the checker's
argv) and a null `inspection`. Measured: eleven planted faults in those helpers (a dropped comparison, a scan of
decorators only, a loose claim prefix, a module list that misses `test_gate_phase_workflow`, round-4 files read
as locked, a descriptor reader that scans the words after `--`, ignores `inspection` or never looks inside a
list, and the like) each turn at least one of the two tests red, and two planted gaps in the real lists
(C-GATE-22's `h2` entry removed, C-GATE-24's test left unnamed) each turn that claim's parameter red.
Limit: a parametrised locked test is read through its descriptor values; one whose descriptor holds no carry
word while its code adds the flag would escape. None does today: the only code that adds a carry flag to
descriptor cases (`test_C_GATE_19_m_inspection_leaves_the_report_file_alone`) reads the `inspection` key from
the descriptor, and a scan that also named such tests would turn four real lists red for no missed case.
Round 5 (revision 9, R-GATE-07; K-7): carry only. `4d_inspection_row`, `4r_inspection_fail`,
`4j_inputs_changed`, `h_inspection`, `m1_inspection_pass_report_file` and `m2_inspection_fail_report_file`
re-run with a stating report (0.8). The report file's bytes, mode and times read equal after each run, a
`report_unreadable` refusal included: `m1u_report_that_states_nothing` (the m1 world with `REPORT_RAW` alone,
which states nothing) and `m2u_report_that_states_the_other_verdict` (the m2 world, `--status fail`, under
`verdict: pass`) end in exit 2, status null, `report_unreadable` and no row, and the file reads equal after the
refusal (C-GATE-16 round 5 asserts the same on its refusals). Every case asserts the planted report's reading
from its own bytes (the stating ones state the run's status, the two refusal ones do not), that each row
stores the file as written and that the rows added match the locked outcome.
B_f (round 5): `fixtures/known-bad/C-GATE-19.r5.json`, key `round5_cases`; today's driver is the known-bad of
all eight. today: **RED**, all eight cases (measured: the PROBE reads a `--resume-only` answer with no
`input_stamp`, `KS key set (resume-only): extra [], missing ['input_stamp']`, so no INSPECT line gets built; the
revision-2 parser would also refuse the two `--expect-*` flags).
Mutation proof (round 5, carry faults, measured 2026-11-12, each planted alone in a scratch revision-9 stand-in
that reads all eight cases green): CF-1 (the verdict test refuses every report) turns all eight red, the two
refusal cases too, since a report that states nothing then records a row; CF-2 (the stored report without
its verdict line) turns `4d`, `4r`, `h`, `m1` and `m2` red (`4j` ends before a row lands); CF-3 (the
`report_unreadable` refusal writes the report file back with the same bytes, a new mtime and change time) turns
`m1u` and `m2u` red.
A GREEN-today test, `test_C_GATE_19_r5_stating_report_helpers_say_no`, reads no driver: it pins the carries' own
reading of a stating report against 0.8, the reading every carry case above relies on. Seven reports state
`pass` (blanks round the line, a CRLF end, a lone line with no newline, a tab and `\x0b`, and the Unicode
blanks U+00A0, U+2003, `\x1c`, `\x1f` and `\x85`), twelve do not (the other verdict, a capital, a trailing word
or full stop, a byte-order mark, a later line, an empty file, `REPORT_RAW`, two spaces after the colon, and
`\x0b`, `\r` or U+2028 after the verdict inside the first line, which `str.splitlines` would cut and `\n` does
not), `stating_text` puts the body behind one newline byte for byte, `stored_report` is `independent_of: <author
trimmed>` + the whole decoded text, and `state_every_inspection` states a copy and counts what it stated.
Mutation proof (review, measured 2026-11-12, each planted alone in a scratch copy of the lane file; the test
reads no driver, so the colour does not depend on one): 17 faults turn it red: a verdict compared with
`.lower()`, with `startswith`, with `strip(" ")` and with an ASCII-only `strip`; a first line cut by
`splitlines`, the whole text as the first line, any line stating the verdict; a strict decode and a
`utf-8-sig` decode; `stating_text` with no newline and with two; `stored_report` with an untrimmed author,
with `errors="ignore"` and with no author line; `state_every_inspection` editing its input in place, counting
nothing and stating `pass` for every status. Before the review the `splitlines` fault and the ASCII-only
`strip` fault each left the test green (measured on the unreviewed lane file); the Unicode-blank and
inner-boundary reports close both.
Covers: R-GATE-08.

#### C-GATE-20 · Idempotent: two equal runs differ only in `id` and `at`
Predicate: two writing runs with the same `R`, flags, input bytes and checker behaviour append two rows
whose dicts are equal after removing `id` and `at` (same `checker`, `status`, `input_hash`, `inputs`,
`report`, `model`, `slug`, `stage`), and whose stdout objects are equal after removing `row_id`,
`checker.seconds` and `resume` (the resume reason legitimately changes from `no gate yet` to `latest gate
1 failed`). The second run of a passing checker needs `--force` (else it skips, C-GATE-04); the second
run of a failing checker runs on its own. Scope: rows and stdout objects; wall-clock fields are the only
allowed drift. Evidence: E2 + E3.
Violation: the report carries a timestamp, a random run id or the absolute tmp path of the repo; the
`inputs` order depends on flag order or on `os.listdir`; the second row's `input_hash` differs because
the first run rewrote an input (C-GATE-19).
Check: `strip(ROW(1)) == strip(ROW(2))`; `strip(obj1) == strip(obj2)`; the stdout object's `inputs`
list is sorted by `path`.
B_f (fixture `C-GATE-20`): (a) `BAD1` twice → rows equal minus `id`/`at`. (b) `OK` then `OK --force` →
equal minus `id`/`at`. (c) inspection pass then the same inspection pass again, no `--force` (revision
2: inspection never resumes and refuses `--force`, C-GATE-18) → two rows equal minus `id`/`at`, stdout
objects equal minus `row_id` (`resume` is `null` in both, so nothing else drifts) (today: RED, the
second run skips; the locked fixture case `c_inspection_then_force` is superseded, header table; new
name `c2_inspection_twice`). (d) `BAD1` with the two `--input` flags in reversed order on the second run
→ equal minus `id`/`at` (`inputs` sorted). (e) the same two runs launched from two different cwds →
equal. Round 3: (f) `--resume-only` twice, on a ledger holding one `OK` pass and on a fresh `G` → the
two stdout objects equal whole (no wall-clock field in a resume answer), no row either time (RED). (g)
`OK --force --pin-input docs/specs/a.md` twice with `PINSPEC(PIN_OK)` → rows equal minus `id`/`at`, both
`inputs` lists holding the pinned file (RED). Mutation sweep row: a driver copy that appends
`time.time()` to the report → (a) red.
Tautology closed: equality is asserted on the full dict minus two named keys, so any new drifting field
reads red; (d) and (e) vary what a sloppy driver might leak.
Round 4 (revision 7): predicate unchanged. The cases of this claim that run `--inspection` or
`--resume-only`, or that run checker mode on a stage ending in `-inspection`, re-run under the carry rule
of 0.7 (R-GATE-01 six flags and the N-9 and J-2 defaults, R-GATE-05 `KS`); a case that plants a ledger
line in one store alone must bring the stores in step first (R-GATE-13) or expect `ledger_stale`
(C-GATE-29).
Round 5 (revision 9, R-GATE-07; K-7): carry only. `c2_inspection_twice` re-runs with a stating report (0.8)
through its round-4 carry (`verdict: pass`, one newline, `fine\n`): two rows that differ in `id` and `at`
alone in both stores, two equal answers but for `row_id` (`input_stamp` included), resume null, `KS`, and both
stored reports equal the file as written; the case asserts that the carry stated exactly one inspection.
B_f (round 5): `fixtures/known-bad/C-GATE-20.r5.json`, key `round5_cases`; today's driver is its known-bad.
today: **RED** (measured: the PROBE reads a `--resume-only` answer with no `input_stamp`, `KS key set
(resume-only): extra [], missing ['input_stamp']`, so no INSPECT line gets built; the revision-2 parser would
also refuse the two `--expect-*` flags). Mutation proof (round 5, carry faults, measured 2026-11-12, planted
alone in a scratch revision-9 stand-in that reads the case green): CF-1 (the verdict test refuses every
report) and CF-2 (the stored report without its verdict line) turn it red.
Covers: R-GATE-06, R-GATE-08.

#### C-GATE-21 · The audit trail only grows: one line per verdict, old bytes untouched, replayable
Predicate: every writing outcome appends exactly one line to `R/.truth/ledger.jsonl` and the previous
content is a byte prefix of the new content (`new[:len(old)] == old`); every non-writing outcome (skip,
usage refusal, error object, resume-only answer) leaves the file byte-identical and neither rewritten
nor touched (same inode, same `st_mtime_ns`); the jsonl never shrinks and no line is rewritten (a
`--force` re-run adds, never replaces, the earlier row; a `fail` after a `pass` adds a `fail` row and
the `pass` row stays); `ledger.py rebuild` after any sequence of driver and `ledger.py` runs replays
every line (`replayed == line count`) and yields a `dump()` equal to the pre-rebuild dump. Scope: the
jsonl as the record of truth (doctrine R11), the sqlite as its index. Evidence: E2.
Violation: the driver "updates" the latest row in place when inputs match (history lost: the ledger can
no longer show the fail that preceded the pass); a `--force` run deletes the superseded pass; a refusal
truncates the file while opening it with `"w"`, or writes the same bytes straight back (equal bytes, a
moved `st_mtime_ns`); a line is written without a trailing newline so the next line glues onto it and
`rebuild` fails.
Check: byte-prefix comparison after each run; line count `+1` or `+0` as the outcome dictates; on a
non-writing outcome also the `ledger.db` bytes and, for an existing jsonl, its inode and `st_mtime_ns`
(the test sets the mtime to a fixed past time first); every line ends with `\n`; `rebuild` replay count
and dump equality.
B_f (fixture `C-GATE-21`): (a) `BAD1`, `OK`, `OK --force`, `BAD1 --force` in sequence → 4 lines, each
step a byte-prefix of the next, statuses `fail, pass, pass, fail` in order, `ROW(2)` unchanged after
step 4. (b) a skip between steps → `+0`, bytes equal. (c) `--stage Spec` refusal and a `same_model`
refusal against a ledger with 2 lines (`BAD1`, then `OK`) → bytes equal; round 3: a `--resume-only`
answer is a non-writing outcome too: against that ledger, against a two-line ledger whose latest gate
failed (`OK`, then `BAD1 --force`) and against the four-line ledger of (a), it adds `+0` lines, leaves
the jsonl bytes, the `gate` count and `ledger.db` equal, and prints `skipped` equal to the skip of
`ledger.py resume` on a copy taken right before the run: `false` (`latest gate 2 failed`, `latest gate 4
failed`) on the two ledgers whose latest gate failed, `true` on the `BAD1`, `OK` ledger, whose latest
gate passed (today: RED, the unknown flag refuses with empty stdout, which also leaves the bytes equal;
the K13 object decides). (d) `ledger.py rebuild` after (a) → `replayed: 4`, dump equality, and
`ledger.py resume` gives the same answer before and after the rebuild. (e) after an `OK` pass row the
test appends a 5-byte garbage trailer (`"junk\n"`) to the jsonl, then a driver `OK --force` run (without
`--force` it would skip and prove nothing) → either an error object (the driver may refuse a corrupt
ledger: exit 2, `row_id: null`, bytes and `gate` count unchanged) or exactly one new line after the junk
that parses to the printed row (id 2, count +1); in both cases the old bytes, junk included, stay a
prefix (the driver never repairs by rewriting). Mutation sweep row: a driver copy that rewrites the
latest matching row → (a) red at step 3.
Tautology closed: the prefix test reads raw bytes; dump equality is between two `ledger.py dump`
subprocess outputs the test ran, not a claim by the driver.
Round 4 (revision 7, R-GATE-13): the non-writing outcomes of this predicate gain the refusals
`input_unreadable`, `ledger_stale` and `inputs_changed`: each leaves `ledger.jsonl` byte-identical and
untouched (same inode, same `st_mtime_ns`). A record with a broken line no longer takes a new row behind
it: the run refuses (C-GATE-29 (e)), so case (e) of round 3 turns from "the row lands and old bytes stay"
into "no row lands". One refusal stands apart: `internal_error` raised inside the append can leave a store
changed (C-GATE-31), and then the old content still reads as a byte prefix of the new.
Violation (round 4): a row appended behind a half-written line (the two objects glue into one unreadable
line, and a later rebuild fails on the row the driver just reported).
Check (round 4): (4a) on a `PASSROW`, append in turn the trailers `not json` plus a newline, the half line
`{"op":` with no newline, and the line `[1]`; run the same stage with `--force` and a checker that would
write a sentinel: `error` starts `ledger_stale: unreplayable line 2` (the half line: see C-GATE-29 (e) and
(f) for which detail wins), exit 2, no sentinel, the jsonl byte-identical with the same inode and
`st_mtime_ns`, the `gate` table unchanged (today: **RED**: a row lands behind the trailer, or the run
skips). (4b) the sequence pass, stale refusal, trailer removed by the test, forced fail: after each step
the earlier jsonl content reads as a byte prefix of the later one, and `ledger.py rebuild` replays every
line.
(4c) the other non-writing outcomes, and the one that may write. `input_unreadable`: one input at mode 0000
(read back to confirm it took hold, skipped when the test runs as root, restored afterwards) and a checker run;
`inputs_changed`: a probe on the inspection stage, then one input edited, then the inspection run with the
probe's hash and stamp. Both answer exit 2 with their token and leave the jsonl byte-identical, with the same
inode and the same `st_mtime_ns`, and `.truth/` equal as a whole; the unreadable run also starts no checker (a
sentinel file the checker would write stays absent). Today: **RED**, measured on revision 2: it dies on the
unreadable input with a traceback and an empty stdout, and its probe prints no `input_stamp`. `internal_error`
raised inside the append (a copy of the scripts folder whose `Ledger.gate` writes the half line `{"op": "gate"`
and raises, run under `--force`): exit 2 with an `internal_error` object, the old record bytes stay a prefix of
the new, the `gate` table keeps its row, and the next run refuses the half line as `ledger_stale: unreplayable
line 2` and builds nothing on it (today: **RED**: a traceback and an empty stdout).
B_f (round 4), `C-GATE-21.stores.json`: key `round4_cases`: the three trailers as JSON-escaped strings and
`today: RED` (4a); key `sequence_4b`: the trailer, the forced-fail checker and `today: RED` (4b); key
`refusal_cases`: `4c_input_unreadable`, `4c_inputs_changed` and `4c_internal_error_in_the_append`, each with its
token, `today: RED` and a measured `red_reason` (4c).
Tautology notes (round 4): (4a) asserts the trailer sits at the end of the file before the run; the inode
and time checks keep a driver that rewrites equal bytes from passing, since every untouched-record check first
pins the `.truth` times to a fixed past, so a rewrite with equal bytes moves `st_mtime_ns` and reads red.
Mutation proof (round 4, review 2026-11-12; one-fault copies of a revision-7 stand-in built in a scratch folder,
each run against the lane): an `input_unreadable` refusal that touches the record's time, or that rewrites the
record through a temp file and a rename → the unreadable-input case red; an `inputs_changed` refusal that
touches the record's time, or that appends a newline to it → the changed-inputs case red; a catch-all that cuts
the last 40 bytes of the record before it answers `internal_error` → the internal-error case red (a cut of 3
bytes stays inside the 13-byte half line, breaks no rule and counts as no fault); `--force` skipping the
comparison (M62) → the three (4a) cases, the (4b) case and C-GATE-29's `p_checker_force` red. Each of the five
(4c) faults also turns five real-file cases of C-GATE-15 (4c) red, since the fault is a write that the walk
names; the behavioural case alone kills each of them. No survivor.
Covers: R-GATE-06, R-GATE-08.

#### C-GATE-22 · Slug, stage and repo isolate each other; nothing leaks across tenants
Predicate: a `pass` row for (`slug` A, `stage` S) never makes (`slug` B, `stage` S), (`slug` A, `stage`
T) or any other repo skip; a run with `--repo R1` reads and writes only `R1/.truth/`, so two repos under
the same `tmp_path` with identical files and slugs keep independent ledgers (a pass in `R1` runs the
checker in `R2`); the driver never reads or writes a `.truth/` in its cwd, in `HOME`, beside the driver
script (the plugin's own ledger), or in any parent of `R`. The stage keys whole: R-GATE-02 admits
`infra:runner-a`, a different stage from `infra:runner-b`, `infra-runner-a` and `infra`, in the row the
driver writes and in the resume answer it prints, `--resume-only` included. Scope: the three keys the
ledger uses (`repo`, `slug`, `stage`) and the process's file system reach. Evidence: E1 + E3 + E2 +
directory listings.
Violation: resume ignores `slug` (one team's pass greens another's stage); resume ignores or cuts the
stage (a pass on `spec` answers for `design`, `infra` for `infra:runner-a`; the colon becomes a dash);
the driver resolves `.truth/` relative to its own cwd or `__file__`; a global cache under `~/.cache` or
`/tmp` short-circuits resume across repos.
Check: sentinel appears in the second repo/slug/stage run; the `resume` the driver prints equals
`ledger.py`'s answer on a copy of `G` taken right before the run; `ledger.py log` of `R2` lists only
`R2`'s row; `os.listdir(cwd)`, `os.listdir(HOME)` and the plugin's `.truth/ledger.jsonl` sha256 (taken
before the suite, compared after) unchanged; `R1`'s jsonl bytes unchanged by the `R2` run.
B_f (fixture `C-GATE-22`): (a) `--slug acme` `OK`, then `--slug beta` `SENTINEL` → sentinel present, row
in both slugs, `resume.reason == "no gate yet"` for beta. (b) `--stage spec` `OK`, then `--stage
dashboard-match` `SENTINEL` → runs. (c) `R1` `OK`, then `R2` (byte-identical copy) `SENTINEL` → runs;
`R1/.truth/ledger.jsonl` bytes unchanged. (d) the driver launched with cwd = `R1` and `--repo R2` → the
row lands in `R2/.truth/`, `R1/.truth/` absent or unchanged. (e) `HOME` pointed at an empty dir and
`XDG_CACHE_HOME` likewise → both still empty after a pass + a skip. Round 3: (f) `--resume-only --slug
beta` after `--slug acme` `OK` on the same stage and bytes → `skipped: false`, `resume.reason == "no gate
yet"`, no row (today: RED, unknown flag). (g) a colon stage keys whole: six `OK` runs on one slug and one
set of bytes, in order: `infra:runner-a` runs, `infra:runner-a` again skips, `infra:runner-b` runs,
`infra-runner-a` runs, `infra` runs, `infra:runner-a` skips → per step the `resume` the driver prints
equals `ledger.py`'s answer on a copy taken right before it and the `stage` echo is the whole string; a run
lands one row carrying slug and whole stage in the jsonl and in the sqlite index, a skip none; the sentinel
counts the runs; at the end both stores list the four ran stages whole, in order (today: RED, the
revision-1 pattern refuses the colon, which C-GATE-01 owns; the keying is this claim's). (h) the stage keys
the resume-only answer: after `--slug acme` `OK` lands a pass on `spec`, `--resume-only --stage design` →
`skipped: false`, `no gate yet`, no row; after passes on the bare `infra` and on `infra-runner-a`,
`--resume-only --stage infra:runner-a` → the same (a driver that answers a fixed stage, drops the stage, cuts
it at the colon or maps the colon to a dash reads red; today: RED, unknown flag). Known-good doubles as (a)
first step.
Tautology closed: each case observes the checker running (sentinel) or the row landing in a named
place, not a message; the plugin's own ledger hash is a suite-wide invariant asserted in a session
fixture.
Round 4 (revision 7): predicate unchanged. The cases of this claim that run `--inspection` or
`--resume-only`, or that run checker mode on a stage ending in `-inspection`, re-run under the carry rule
of 0.7 (R-GATE-01 six flags and the N-9 and J-2 defaults, R-GATE-05 `KS`); a case that plants a ledger
line in one store alone must bring the stores in step first (R-GATE-13) or expect `ledger_stale`
(C-GATE-29).
Covers: R-GATE-02, R-GATE-08.

#### C-GATE-23 · No verdict without a run: empty ledgers run, empty output invents nothing
Predicate: `status` is `null` in every outcome that appended no row (skip, resume answer, usage refusal
with an empty stdout aside, error object), never the string `"pass"`; a ledger with zero gate rows
(fresh `.truth/` or none) always runs the checker (`resume.reason == "no gate yet"`); a checker that
prints nothing on stdout and stderr yields a row with `report == ""`, `report_bytes == 0`,
`checker.stdout_bytes == 0`, and `status` from the exit code alone (0 → `pass`, 1 → `fail`): the driver
neither fills the report with a placeholder nor downgrades the status for being silent. A resume answer
with `input_hash: null` (input missing) never leads to a row (C-GATE-02). Scope: every path that could
manufacture a verdict from absence. Evidence: E1 + E3 + E2.
Violation: an empty ledger is read as "nothing failed yet, skip"; `status: "pass"` is printed on a skip
because the earlier row passed (the consumer mistakes a skip for a fresh verdict); an empty stdout is
turned into `"{}"` or `"no output"`; an empty stdout with exit 0 is downgraded to `fail` ("suspicious").
Check: `stdout_obj["status"] is None` on skip/refusal/error; `resume.reason == "no gate yet"` on a fresh
ledger; `BIG(0, 0)` → `pass`, `report == ""`; a `BIG(0,0)`-like stub exiting 1 → `fail`, `report == ""`.
B_f (fixture `C-GATE-23`): (a) fresh `G` with an empty `.truth/` directory created by the test (no
files) + `SENTINEL` → runs, row 1. (b) skip (after a pass) → `status is None`, `row_id is None`. (c)
`BIG(0, 0)` → `pass`, `report == ""`, `report_bytes == 0`. (d) silent stub exiting 1 → `fail`, `report
== ""`. (e) `--input docs/missing.md` → error object, `status is None`, no row (zero `gate` rows, an
absent db or table included, 0.2; C-GATE-02 (a) re-cited here for the absence rule). Round 3: (f)
`--resume-only` on a fresh `G` → `status is None`, `row_id is None`, `skipped: false`, `ok: false` (Q16),
exit 0, zero gate rows (today: RED, unknown flag); a resume answer is never a verdict. The fixture also
carries `self_check_fakes` (today: GREEN, no driver runs): the predicate that judges every resume answer
passes the one object this claim allows on a fresh `G`, lets an absent `ledger.db` appear, and names the
expected field for each of 28 fake answers or ledger states (ok true on a miss, a `pass` status, a row id,
a `resume` null or altered, an `error` or `pin` key, exit 1, a written row, a changed or removed
`ledger.db`, a jsonl touched or replaced with the same bytes, ...).
Tautology closed: (c) and (d) differ only in the exit code and must land on opposite statuses; (b)
asserts `None` by identity, not falsiness, so `""` or `0` reads red.
Round 4 (revision 7): predicate unchanged. The cases of this claim that run `--inspection` or
`--resume-only`, or that run checker mode on a stage ending in `-inspection`, re-run under the carry rule
of 0.7 (R-GATE-01 six flags and the N-9 and J-2 defaults, R-GATE-05 `KS`); a case that plants a ledger
line in one store alone must bring the stores in step first (R-GATE-13) or expect `ledger_stale`
(C-GATE-29).
Covers: R-GATE-02, R-GATE-05.

#### C-GATE-24 · Runs under `python3 -I` from any directory, finds `ledger.py` beside itself, stdlib only
Predicate: `[sys.executable, "-I", <abs path of gate_phase.py>, …]` launched from `tmp_path/elsewhere`
(a directory holding a planted `ledger.py` and `json.py` that raise on import) and from `R` itself gives
the same stdout object (minus `checker.seconds`, `resume`, `row_id`) and the same row (minus `id`/`at`);
the driver locates the sibling `ledger.py` through its own `__file__` directory, never through the cwd,
`PYTHONPATH` (ignored under `-I` anyway) or an environment variable; every import resolves to the
standard library or that sibling (C-GATE-08 (c)); the driver runs with an environment reduced to `PATH`
and `HOME` only (`env={"PATH": …, "HOME": …}`) with no change in behaviour. Scope: the driver process;
the checker inherits the environment the driver got, unchanged (an `ENV("GATE_MARK")` stub sees the
value the test set, so the driver neither scrubs nor injects variables beyond what the spec names).
Evidence: E1 + E3 + E2.
Violation: `import ledger` succeeds only when launched from the scripts directory; a planted `json.py`
in the cwd is imported (without `-I`); the driver reads `GATE_PHASE_LEDGER` or `TRUTH_REPO` from the
environment to find the ledger; the driver needs `pyyaml` or `click`.
Check: two launches, object/row equality as above; the planted modules' side effect (they write a
sentinel file on import) absent; a reduced environment run equal to a full one; `ENV("GATE_MARK")`
report equals the value set.
B_f (fixture `C-GATE-24`): (a) launch from `tmp_path/elsewhere` with planted `ledger.py`/`json.py` →
same row as from `R`, planted sentinel absent. (b) reduced environment → same row, exit, `ok`. (c)
`ENV("GATE_MARK")` with `GATE_MARK=7` set on the driver → report `7\n`. (d) `ENV("TRUTH_FORCE_PASS")`
with that variable set → report shows the value and the row status still follows the exit code (the
driver passes the environment through and reads none of it for verdicts). Round 3: (e) the
`--resume-only` form launched from `tmp_path/elsewhere` with the planted modules → the same object as
from `R` (whole: a resume answer has no wall-clock field), planted sentinel absent (today: RED, unknown
flag). Known-good doubles as (a).
Review (round 3, refuse-input lane, 2026-11-11): (f) the violation sentence as a case: `TRUTH_REPO`,
`GATE_PHASE_LEDGER` and `PYTHONPATH` set on the driver to a directory beside `G` that holds a planted
`ledger.py` and `json.py` (each writes `planted-hit` beside itself and raises on import), checker `OK`,
launch cwd empty → one `pass` row lands in `G`, `resume.reason: "no gate yet"`, `.truth/` appears in `G`
only, the planted modules never load and that directory still lists exactly the two planted files (a
driver that honours `TRUTH_REPO` resolves the inputs under the planted directory and ends as
`input_missing`; one that honours `GATE_PHASE_LEDGER` loads the planted `ledger.py` and exits 1; today
RED, key set only). Not pinned, spec silent: a driver path that is a symlink, a non-default locale, the
checker's stdin.
Tautology closed: the planted modules turn a cwd import into a visible file, so "it worked by luck" reads
red; equality across launch sites is whole-object.
Round 4 (revision 7): predicate unchanged. The cases of this claim that run `--inspection` or
`--resume-only`, or that run checker mode on a stage ending in `-inspection`, re-run under the carry rule
of 0.7 (R-GATE-01 six flags and the N-9 and J-2 defaults, R-GATE-05 `KS`); a case that plants a ledger
line in one store alone must bring the stores in step first (R-GATE-13) or expect `ledger_stale`
(C-GATE-29).
Covers: R-GATE-04, R-GATE-05.

#### C-GATE-25 · `pipeline.workflow.js` exists, parses, and runs every Spec-box phase through the driver as R-GATE-09 orders it
Marker: STRUCTURAL (E1: the file's text and a wrapped `node --check` exit code) plus BEHAVIOURAL, STUBBED
(E1 and E3 from a `node` subprocess that runs the workflow body against a stub Workflow runtime: "Behavioural
layer" below; no real agent and no real driver ever runs). Revision 2 rewrites the predicate (R-GATE-09, I-3,
I-4, I-5, I-16; R-GATE-12 for the dashboard line); the round-1 rules that still hold keep their place in the
locked test, and the two it replaces (the `throw` stop path, the optional `author_model`) are named in the
header table.
Definitions for this claim: a **code line** = a line that, after leading blanks, does not start with `//`,
`/*` or `*`; a **whole token** = the token with no word character or `-` on either side (`has_token` in the
locked test; a token holding a space, such as ` -- `, matches as a substring); rules marked † first strip a
trailing ` //…` comment from each code line. An **arg reference** to NAME = a code line matching
`\.NAME(?![\w-])|(['"])NAME\1` (a property read such as `A.dashboard`, or the quoted key `'dashboard'` in a
required-args list), so `dashboard-match`, `dashboard_match.py`, the meta text `dashboard match` and the
title `'Dashboard match'` never satisfy the reference for `dashboard`.
Predicate: (1) `skills/pipeline/scripts/pipeline.workflow.js` is a regular file and the wrapped `node
--check` exits 0 (the text with a leading `#!` line dropped and `export` dropped before a declaration,
wrapped in `(async function () {…})`, written as `.cjs` under `tmp_path`: the shape the Workflow tool runs;
a plain `node --check` on module syntax with top-level `await` and `return` exits 0 even on a stray `}`,
§2 row 37). (2) Its text contains the round-1 substrings `gate_phase.py`, `--stage spec`, `--stage
spec-inspection`, `--inspection`, `--independent-of`, `--stage dashboard-match`, `spec_check.py`,
`dashboard_match.py`, `--input`, ` -- `, and the revision-2 substrings `--resume-only`, `--pin-input`,
`--force`, `stopped_at`, `not_run`, `force_inspection`. (3) Four **invocation code lines** exist, each a
code line holding `gate_phase.py`, the whole token `--stage <stage>` and that line's companions as whole
tokens: the **spec line** (`--stage spec`, ` -- `, `spec_check.py`); the **resume-only line** (`--stage
spec-inspection`, `--resume-only`, and none of `--inspection`, `--force`, ` -- `); the **inspection line**
(`--stage spec-inspection`, `--inspection`, `--model`, `--independent-of`, `--status`, `--report-file`, and
no `--force`: revision 2 refuses it, C-GATE-01 (k)); the **dashboard line** (`--stage dashboard-match`,
`--force`, `--pin-input`, `--max-age`, ` -- `, `dashboard_match.py`). Taking the first line of each kind by
line number, spec < resume-only < inspection < dashboard (R-GATE-09's order: the resume question is asked
before any inspector spawns, I-16; the `--input` flags may come through a variable, as the real file builds
them, so `--input` is a substring rule only). (4) An arg reference exists for each of `repo`, `slug`,
`spec`, `design`, `author_model`, `inspector_model`, `scripts_dir`, `max_age_hours`, `dashboard`,
`force_inspection` (R-GATE-09's arg list; `dashboard` and `force_inspection` are new, I-3). (5)†
`author_model` is required: a code line before the first code line holding `agent(` holds both the whole
token `throw` and the whole token `author_model` (the missing-arg check runs before any agent, I-5), and no
code line holds `author_model` together with `||` or `??` (no default). (6)† A failed phase ends the run by
a return, not a throw: number the code lines in file order; for every **ok test** (the locked `OK_TEST`
regex: `.ok` followed by a comparison, a negation `!…ok`, or `ok ===`/`!==` `true`/`false`) that sits on a
code line, its **window** = that code line and the three code lines after it; no window holds the whole
token `throw`, at least one ok test exists, and at least one window holds the whole token `return`
(R-GATE-09: the workflow "returns … instead of throwing", I-16). (7) The whole tokens `stopped_at`,
`phases`, `models`, `row_id`, `status`, `skipped` appear (the return shape), and one code line holds both
`not_run` and `status` (the `dashboard: false` phase reads `status: "not_run"`, never `pass`, I-3).
Scope, structural layer: file presence, syntax, tokens on code lines and their order. Evidence: E1 (file
read + wrapped `node --check` exit code). Text order is not run order, so a second layer runs the body.
Behavioural layer (round 3 review; for this claim it supersedes §3's "runtime behaviour" bullet and closes
the §2 residuals "text order, not run order" and "the behavioural check … is §3"): a `node` subprocess runs
the workflow body (the text the wrapped `node --check` parses) in a fresh `vm` context whose only globals
are the Workflow script API (`args`, `agent`, `parallel`, `pipeline`, `phase`, `log`, `budget`,
`workflow`): no `require`, no `process`, no file system, as in the runtime, so the only way out of the
script is an `agent()` prompt. The fakes sit at that one boundary. An agent prompt that holds a
`gate_phase.py` command line is answered the way the driver answers it (K13 objects, claims 0.2 and 0.3: a
pass or fail row with its `row_id`; `skipped`; a resume hit, or a resume miss as `ok: false, exit: 0`
(Q16); an error object `ok: false, exit: 2, status: null, row_id: null`; a usage refusal for a command line
R-GATE-01 refuses); any other prompt is answered from the schema it was given, with the scenario's verdict
and report text. Evidence: E1 (the `node` subprocess exits 0) and E3 (its stdout JSON, parsed whole: the
body's return value, or the error it threw and that error's name, and the ordered log of every agent call
with its model, label and prompt text). Expected values come from R-GATE-09's text (R17), never from a run.
A `throws: true` expectation holds only for a throw the script chose: an engine fault (`TypeError`,
`ReferenceError`, …), a parse failure and a body that never settles never count, so a script that dies by
accident cannot stand in for the check; an expectation key the test does not read, and an empty
expectation, read red instead of asserting nothing. The layer proves what the script decides. It never
starts a real agent or the real driver (the stub driver models claims 0.2 and 0.3; it is not the driver),
so R-GATE-09's own end-to-end Pass/fail line (a real run: real agents, the real driver, a fixture spec)
stays open, and no test here stands for it.
Behavioural predicate (each point a scenario of the fixture's `harness_scenarios`; the args, the driver's
answer per `<stage>/<mode>` and every expectation sit in the fixture): (a) each of `repo`, `slug`, `spec`,
`design`, `author_model` missing in turn, and a run with no `args` at all, throws a script-chosen error
before any agent call; (b) an inspector model equal to the author's after trim and case-fold throws before
the inspector spawns, folded on each side alone (`' OPUS '` as author against `opus`; `' Fable '` as
inspector against `fable`), and no inspection or dashboard command runs; (c) the four command lines carry
R-GATE-09's flags as rule 3 reads them (the spec line's `--input` set and `-- python3 -I spec_check.py
--spec … --design …` argv; the resume-only line's inputs; the inspection line's `--model`,
`--independent-of <author>`, `--status` taken from the inspector's verdict, `--report-file
<repo>/docs/inspections/<slug>-spec-inspection.md` and no `--force`; the dashboard line's `--force`,
`--pin-input <spec>` and `--max-age <hours>`); the inspector's prompt names the spec and every design doc;
the relay agent's prompt for the inspection line carries the inspector's report text and the report path
(the file the row hashes holds what the inspector wrote); (d) the resume question (`--stage spec-inspection
--resume-only`) is asked after the spec phase and before the inspector spawns; (e) a full pass returns
`{slug, spec, stopped_at: null, phases: [{phase, row_id, status, skipped}…], models: {inspector, author}}`
and nothing else; (f) every phase answer with `ok: false` ends the run by a **return** (never a throw) that
holds `stopped_at` naming that phase, the `phases` up to and including it and `models`, and no later phase
starts: a failed check (`status: fail`, a row), an inspector verdict `fail` (the inspection row `fail`, no
dashboard run) and a driver error object (`status: null`, `row_id: null`; at the spec, at the resume question
and at the dashboard) alike; a resume miss (`ok: false, exit: 0, skipped: false`) is the answer to a
question, never a failure, and stops nothing; (g) a resume hit (`skipped: true`) without `force_inspection`
spawns no inspector, runs no inspection command and records the phase as `skipped: true, row_id: null,
status: null`; with `force_inspection: true` the inspector spawns anyway and the inspection line carries no
`--force`; (h) `dashboard: false` returns the phase as `status: "not_run", row_id: null` and runs no
dashboard-match command; (i) an omitted arg takes R-GATE-09's default (`scripts_dir` =
`<repo>/skills/pipeline/scripts`, `inspector_model` = `opus`, `max_age_hours` = `24`) and a given one reaches
its command line.
Violation: the workflow passes `--stage Spec`; the phases run in the wrong order; the inspector is spawned
before the resume question is asked (no resume-only line, or one below the inspection line); the
inspection line carries `--force`; the dashboard line lacks `--force` (a stale pull record hides behind an
old pass, I-2) or `--pin-input` (the pull record never joins the inputs, R-GATE-12); `author_model` falls
back to a default (`A.author_model || 'fable'`), so an inspection row can name `independent_of` a model
nobody passed (I-5); a failed phase throws (the caller loses `phases` and `stopped_at`) or logs and
continues; a `dashboard: false` phase is reported as `pass`; a needed flag, arg or checker name sits only
in a comment, a phase description or another line (§2 row 36). Behavioural (what the text rules cannot see):
a missing arg lets the run go on, or dies on an engine fault no check chose; the same-model compare folds
one side only, or skips the trim or the case fold, so `' Fable '` against `fable` spawns an inspector that
is the author; the inspector is told to read the spec alone, so the design docs the rows hash never reach
it; the relay agent never gets the report text or the report path, so `--report-file` names a file nobody
wrote; the stop tests the row's `status` instead of `ok`, so a driver error object (`status: null`) starts
the next phase, or the last phase's stop returns `stopped_at: null`; a resume miss (`ok: false, exit: 0`)
ends every first run, or a resume error (`ok: false, exit: 2`) reads as a miss and an inspector spends its
answer on inputs the driver cannot read; a skip answer is ignored, or `force_inspection` is; the `not_run`
phase still runs the dashboard command; the return carries no `stopped_at`, or a phase entry keeps revision
1's `exit` key.
Check: `os.path.isfile`; the wrapped `node --check` returncode 0 (skipped with a visible reason only when
`node` is absent from `PATH`; the text rules still run then); substring presence; the four invocation code
lines and the order of their first lines; the arg-reference regex per name; the two `author_model` rules;
the ok-test regex and its windows; the return-shape tokens. Behavioural layer: per scenario, the `node`
subprocess's returncode (0) and its stdout JSON parsed whole; the thrown error's name (a deliberate throw
only); the agent-call log (order, kind, model, prompt text) and the return value, each compared with the
scenario's expectation key by key (an unknown key, or no key at all, reads red); skipped with a visible
reason only when `node` is absent from `PATH`.
B_f (fixture `C-GATE-25`, new top-level key `round3_cases`; the locked `cases` list and the locked
`workflow_text_problems` stay as they are): the tests agent writes a revision-2 sample text `WF_SAMPLE_R2`
in the test file (module syntax; a required-args list holding `'author_model'`; a same-model check that uses
the derived constants, never `A.author_model`, so (m) below has exactly one anchor; exactly one ok test,
whose window returns an object holding `stopped_at`; a resume-only line, an inspection line and a dashboard
line with `--force --pin-input --max-age`; a `not_run` branch for `A.dashboard === false`; the locked
samples `SAMPLE_WORKFLOW` and `SAMPLE_WORKFLOW_ESM` are revision-1 shaped and stay untouched) and a new rule
function `workflow_text_problems_r2` beside the locked one. Each mutant is applied to `WF_SAMPLE_R2` and
must fail for the rule its `expect.problem_contains` names (**today: GREEN**: these read the sample, not
the workflow, the same self-check shape as the locked `test_C_GATE_25_walk_self_check_on_a_sample_text`,
and they sit beside the real-file case below, 0.6): (j) `--resume-only` → `--resume-onl` everywhere →
substring red and no resume-only line; (k) `--pin-input` removed from the dashboard line → that line lacks
it; (l) `--force` removed from the dashboard line → lacks it; (m) `'author_model'` removed from the
required-args list → rule 5 red (no pre-agent throw names it); (m2) every `A.author_model` →
`A.author_model || 'fable'` → rule 5 red (a default); (n) every `return` inside an ok-test window → `void`
(repeated until none is left) → rule 6 red (no window returns); (o) `stopped_at` → `stopped` everywhere →
substring and rule 7 red; (p) the `return` in the ok test's window → `throw new Error('x')` → rule 6 red (a
window holds a throw); (q) `not_run` → `pass` → substring and rule 7 red; (r) every `.dashboard` →
`.dash` (and any quoted `'dashboard'` → `'dash'`) → rule 4 red for `dashboard`, while `--stage
dashboard-match`, `dashboard_match.py` and the title stay in the text and must not satisfy it; (s) the
resume-only line deleted → no resume-only line; (t) `force_inspection` → `forceInspection` everywhere →
substring and rule 4 red; (u) a full dashboard line prepended → order red (the first dashboard line now
sits above the first spec line); (v) `--max-age` removed from the dashboard line → lacks it; (w) `--force`
appended to the inspection line → no inspection line (the only candidate carries `--force`); (x)
`--inspection` appended to the resume-only line → no resume-only line; the unmutated sample → `walk_ok:
true` and the wrapped parse accepts it. One case `real_workflow_r2` runs the same rules and the wrapped
parse on the real file and expects `walk_ok: true`: **today: RED** (the real file requires only
`['repo', 'slug', 'spec', 'design']`, line 17, and defaults `AUTHOR = A.author_model || 'fable'`, line 21;
stops with `if (!r.ok) throw`, line 43; has no resume-only line; its dashboard line, 87, lacks `--force`
and `--pin-input`; it returns `{slug, spec, phases, models}` with no `stopped_at`, line 91; it names
neither `dashboard` nor `force_inspection` as an arg and holds no `not_run`). The locked `real_workflow`
case (revision 1) stays and turns red when the build lands revision 2 (header table).
Behavioural B_f (fixture `C-GATE-25.workflow`, top-level keys `harness_base_args`, `harness_scenarios`,
`harness_mutants`; the keys above stay as they are; every item carries `today`, and a RED scenario its
`red_reason`, 0.6 Round-3 rule). 26 scenarios, each run on the real file and on `WF_SAMPLE_R2`; every one is
**GREEN on the sample** (a workflow that holds R-GATE-09 can meet it). **Today on the real file, GREEN** (14:
the behaviour already holds): `a_missing_repo`, `a_missing_slug`, `a_missing_spec`, `a_missing_design`,
`a_no_args`, `b_same_model_throws_before_the_inspector`, `b2_same_model_folds_on_the_inspector_side`,
`c_spec_command`, `c_inspection_command`, `c_inspector_prompt_names_the_spec_and_every_design_doc`,
`c_inspection_relay_carries_the_report_text_and_path`, `g_force_inspection_spawns_the_inspector_anyway`,
`i_defaults_when_omitted`, `i_overrides_reach_the_command_lines`. **Today RED** (12: each asserts revision-2
behaviour the file lacks; the value seen sits in `red_reason`): `a_missing_author_model` (no throw, five agent
calls: the file requires four args and defaults the author, lines 17 and 21), `c_dashboard_command` (line 87:
no `--force`, no `--pin-input`), `d_resume_question_before_the_inspector` (no resume-only call),
`e_full_pass_returns_the_r2_shape` (no `stopped_at`; an extra `exit` key per phase entry, line 91),
`f_stop_at_spec`, `f_stop_at_spec_inspection_on_a_fail_verdict`, `f_stop_at_dashboard_match` (the stop throws,
line 43), `f_stop_on_a_driver_error_at_spec`, `f_stop_on_a_driver_error_at_dashboard_match` (an error object
throws too), `f_stop_on_a_driver_error_at_the_resume_question` (no question is asked, so no error stops the
run), `g_resume_hit_spawns_no_inspector` (no question; two non-driver agents run),
`h_dashboard_false_is_not_run` (the dashboard row is written; the file never reads `dashboard`).
(After the build, commit `c874eac` (workflow), with the driver of `6efa782`: these twelve read GREEN on the
real file, in the round-3 lane file.)
44 mutants,
each a fault planted in `WF_SAMPLE_R2` that still parses (a syntax error never counts as the kill), **today:
GREEN** (they read the sample), each turning the scenario it names red for the reason its `problem_contains`
names: (a, args) `m_author_model_not_required` (M39b), `a_default_for_author_model` (M39: off the required
list and `A.author_model || 'fable'`, revision 1's own fault), `a_default_for_repo`, `a_default_for_slug`,
`a_default_for_spec`, `a_default_for_design`, `a_defaults_for_no_args`, `a_missing_arg_dies_on_an_engine_fault`
(the check dies on a `TypeError`: the run still stops before any agent, but no check chose the throw); (b,
same model) `b_same_model_check_dropped`, `b_same_folds_only_the_inspector`, `b_same_folds_only_the_author`,
`b_same_trim_dropped`, `b_same_case_fold_dropped`; (c, commands and prompts) `c_scripts_default_changed`,
`c_spec_designs_dropped`, `c_inspection_with_force`, `c_inspector_default_changed`,
`c_independent_of_names_the_inspector`, `c_inspector_prompt_drops_the_design_docs`,
`c_report_text_not_relayed`, `c_report_path_not_told_to_the_relay`, `c_dashboard_without_force` and
`c_dashboard_without_pin_input` (M40b); (d, resume question) `d_resume_question_dropped` and
`d_inspector_before_the_resume_question` (M45), `d_resume_only_inputs_narrowed`, `d_resume_miss_stops_the_run`
(Q16), `d_resume_error_ignored`; (e, return shape) `e_return_without_stopped_at`, `e_phase_entry_keeps_exit`;
(f, stops) `f_throw_on_a_failed_phase` (M38), `f_log_and_continue`, `f_verdict_not_relayed`,
`f_stop_names_no_phase`, `f_stop_tests_the_status_not_ok`, `f_last_phase_stop_tests_the_status`; (g, skip)
`g_resume_skip_ignored`, `g_force_inspection_ignored`; (h, `not_run`) `h_not_run_reads_pass` (M44),
`h_dashboard_flag_ignored`; (i, defaults and overrides) `i_max_age_default_changed`,
`i_inspector_override_ignored`, `i_max_age_override_ignored`, `i_scripts_override_ignored`. Against copies
of the real workflow carrying one planted fault each (`GATE_PHASE_WORKFLOW=<copy>`, §2's override) the
matching `-workflow` scenario turned red for five faults tried at review: no same-model throw, no trim, no
design docs in the inspector's prompt, no report text in the relay's prompt, no report path in the relay's
prompt.
Residual (this layer; named so nobody reads the suite as covering it): a null or empty agent answer is
untested (R-GATE-09 does not say what the run does with one, so no scenario may assert it); the stub's
`parallel` and `pipeline` are never exercised (the workflow uses neither); `max_age_hours: 0` is untested
(the spec does not say whether 0 is a value or absent); the stub driver is a model of claims 0.2 and 0.3, so
a drift between it and the real driver shows in those claims' tests, not here; whether a real mechanical
agent copies the driver's JSON faithfully (the relay, I-16) and whether a real inspector reads the files its
prompt names stay open, since no stub can answer them. Shared text that still reads this claim as
structural only (§2's residual rows for C-GATE-25 and C-GATE-27, §3's runtime bullet, §5's fixture-key
list) predates this layer; this section is the record until the shared sections change.
Tautology closed: the mutants prove each rule bites on a text that passes them all; the wrapped `node
--check` is an independent parser, not a regex; a token counts only on a code line, so a comment, a meta
description or a neighbour line that merely names a stage, a flag or `dashboard` cannot satisfy a rule;
rule 5 reads the lines before the first `agent(`, so a check placed after the first agent call (an
inspection already spent) reads red; the arg-reference regex demands a property read or a quoted key, so
the stage name cannot stand in for the arg; (r) and (t) plant the near-miss spellings, so a substring
match on `dashboard` or a case-folded match on `forceInspection` reads red. The behavioural layer reads the
agent-call log, which a comment, a meta description or a dead branch cannot fake: invocations written in
order but called in another read red on the driver sequence, a stop path commented out reads red on
`stopped_at`, a script that dies by accident reads red on the thrown error's name; every scenario also runs
on `WF_SAMPLE_R2`, so no expectation is one a workflow cannot meet; and the 44 mutants prove each scenario
bites.
Round 4 (revision 7, R-GATE-09 with R-GATE-02 and R-GATE-12; open-question defaults N-2, N-5, J-3 and
D15): the workflow's contract moved in seven places. The stub harness of this claim runs them as round-4
scenarios, with the relay stub of 0.7 (driver JSON plus `process_exit`); "throws before any agent" = the
run rejects with an error the script raised and the agent-call log holds zero entries. Predicate: (r4-1)
`scripts_dir` is a required arg with no default; a relative value resolves against `repo`, so every
command names `<repo>/<scripts_dir>/gate_phase.py`, and an absolute value stays as given. (r4-2) The
workflow throws before any agent when a required arg is missing (`repo`, `slug`, `spec`, `design`,
`author_model`, `scripts_dir`), when `repo` does not start with `/`, when `design` is no list or an empty
one, when `slug` fails the pattern `[A-Za-z0-9][A-Za-z0-9._-]*`, when `author_model` or `inspector_model`
is empty after trimming, when the two names are equal after trimming and lower-casing, when one trimmed,
lower-cased name contains the other (N-2), when `dashboard` or `force_inspection` is given as anything but
a boolean, or when `max_age_hours` is given and is no finite number of hours of 0 or more (N-5: the
checker's own `--max-age` rule). (r4-3) Defaults: `inspector_model` `opus`, `max_age_hours` `24`,
`dashboard` `true`, `force_inspection` `false`; `max_age_hours: 0` is a value and reaches the checker as
`--max-age 0` (D15). (r4-4) The inspection row call holds all six flags, and its `--expect-input-hash` and
`--expect-input-stamp` values are the `input_hash` and `input_stamp` the resume probe of the same run
answered (J-3). (r4-5) The report goes to `<repo>/docs/inspections/<slug>-spec-inspection.md`, and the
text the mechanical agent is told to write starts with the line `verdict: <verdict>`, the inspector's
report following it. (r4-6) The dashboard row call holds `--stage dashboard-match`, `--force`, `--input
<spec>`, `--pin-input <spec>` and, after ` -- `, `dashboard_match.py --spec <spec> --max-age <N>` (J-3 for
`--force`). (r4-7) `dashboard: false` runs the formula probe first: one mechanical agent gets `python3 -I
<scripts>/dashboard_match.py --spec <spec>` (no `gate_phase.py`, no `--stage`, no `--max-age`) before any
driver command; the run goes on only when the answer's `process_exit` is 2, its `exit` is 2 and its
`error` starts with `no_formulas`, and then the third phase reads `not_run`; on any other answer, or none,
the workflow throws and no driver command was sent. (r4-8) The return holds `{slug, spec, stopped_at,
phases, models: {inspector, author}}`, the two names as given (untrimmed), and every phase entry holds
exactly the five keys `phase`, `row_id`, `status`, `skipped`, `error`; `error` is `null`, or the driver's
`error` string when the phase ended on a refusal (the void and no-verdict values: C-GATE-32). A phase
after `stopped_at` has no entry. (r4-9) The inspector prompt names the five blocking classes (a
contradiction; a fail-open gap; an untestable requirement; a missing id, Pass/fail line or default; a
project name) and says to answer pass when no finding is blocking.
(r4-10) Every command, the formula probe included, runs with working folder `repo` (H-4). A stub runs no
shell and cannot see the folder a command ran in, so the claim reads what the workflow says: the prompt
of every agent that gets a driver command or the formula probe, less its command line and the report
text, holds a clause that names the `repo` path in full after one of the words from, in, inside, within,
at, cd, folder or directory, and that clause holds no negation.
Violation (round 4): a run on another repo silently uses the plugin's own scripts folder; `max_age_hours:
0` becomes 24 hours; `dashboard: "false"` (a string) switches the formula gate on or off by truthiness;
`dashboard: false` skips the formula gate for a spec that holds a `Formula:` line; the row call sends
fresh values instead of the probe's, so an input edited during the inspector's read still gets a row; a
consumer of the return finds four keys and no reason for a stop.
Round 4b adds: a relay prompt that never sets the folder, sets the scripts folder, names the repo in
passing or forbids it, so the formula probe's relative `--spec` resolves against whichever folder the
agent started in; `inspector_model: ""` read as omitted, so the inspection row names a model nobody
passed; a probe answer whose `error` merely contains `no_formulas`, or that has no `error` key or no
`process_exit`, read as a clean miss; a slug pattern that refuses a legal slug such as `9-A.b_c-` or `a`.
Check (round 4), harness scenarios on the real file and on a revision-7 sample workflow (`WF_SAMPLE_R7`,
written by the tests agent from R-GATE-09's text, GREEN on every scenario): (4a) `scripts_dir` omitted
throws (today: **RED**, a default applies); `scripts_dir: "tools/s"` with `repo: "/w/acme"` gives commands
that hold `/w/acme/tools/s/gate_phase.py`, and `scripts_dir: "/opt/s"` gives `/opt/s/gate_phase.py`
(today: **RED** for the relative form, derived). (4b) throws, one scenario each: `repo: "acme"` and `repo:
"./acme"` (today: **RED**); `design: []` and `design: "docs/d.md"` (GREEN, pins); `slug: "a/b"`, `slug:
".a"`, `slug: ""` (the first two **RED**); `author_model: " "` and `inspector_model: " "` (**RED**);
`inspector_model: ""`, given and not omitted (**RED**, derived: the file defaults the name by `||`, so
the empty string reads as omitted and the run goes on with `opus`); `Opus
` against `opus` (GREEN, pin); N-2: `author_model: "x-opus-1"` with the default inspector, and
`inspector_model: "opus-4"` with `author_model: "opus"` (**RED**); N-5: `dashboard` given as `0`, `null`,
`"false"` and `"true"`, `force_inspection` given as `1` and `"true"`, `max_age_hours` given as `-1`,
`"abc"` and `Infinity` (**RED**, derived). Known-good beside them: `author_model: "fable"` with inspector
`opal` runs; `max_age_hours: 0`, `0.5` and `24` run; `dashboard: true` and `force_inspection: false` given
explicitly run; the slugs `9-A.b_c-` (a digit first, then every other character the pattern allows) and
`a` (one character) run, and the spec command names them (GREEN, derived; teeth: seven slug-pattern
mutants, each refusing one of them). Derived reading, not pinned in so many words: the default `opus`
applies when `inspector_model` is omitted, and "empty after trimming" covers a name that is present, so
the empty string throws. (4c) defaults: with the four optional args omitted, the inspection line holds
`--model
opus`, the dashboard line holds `--max-age 24`, the inspector spawns on a probe miss and the third phase
runs (GREEN, derived); `max_age_hours: 0` gives `--max-age 0` (GREEN, derived; teeth: M77). (4d) the stub
probe answers `input_hash` = sixty-four `a` and `input_stamp` = sixty-four `b`; the inspection row call
holds `--expect-input-hash` followed by that hash and `--expect-input-stamp` followed by that stamp, and
the six inspection flags (today: **RED**). (4e) the prompt of the agent that makes the inspection row call
names the report path above and holds the report text with first line `verdict: pass` (stub verdict pass)
or `verdict: fail` (stub verdict fail), the inspector's text after it (today: **RED**). (4f) the dashboard
line holds the five parts of (r4-6) in that order (GREEN, derived). (4g) formula probe, `dashboard:
false`: answer `{exit: 2, error: "no_formulas: …", process_exit: 2}` gives a run whose first prompt is the
probe, whose third phase entry reads `status: "not_run"`, `row_id: null`, `skipped: false`, `error: null`,
and whose log holds no `dashboard-match` driver line; each of these answers throws with zero driver
prompts sent: `{ok: true, exit: 0, process_exit: 0}`, `{exit: 2, error: "no_spec: x", process_exit: 2}`,
`{exit: 2, error: "no_formulas: x", process_exit: 0}`, `{exit: 1, error: "no_formulas: x", process_exit:
2}`, `null`, `{exit: 2, error: "usage: no_formulas expected", process_exit: 2}` (the text holds `no_formulas` but does
not start with it), `{exit: 2, process_exit: 2}` (no `error` key) and `{exit: 2, error: "no_formulas: x"}` (no
`process_exit`) (today: **RED**: no probe is sent). With `dashboard` omitted or `true`, no probe prompt is
sent. (4h) return shape on a full pass, on a failed spec check and on a driver refusal at phase 1 (`error:
"ledger_stale: …"` copied into the entry): five keys per entry, `models` equal to the args as given,
`inspector_model: " opal "` returned with its blanks (today: **RED**: four keys). (4i) the inspector
prompt holds the five class names of (r4-9) (GREEN, derived).
(4j) working folder (r4-10, H-4): on a full pass, the prompt of each of the four relay agents (the spec
check, the resume probe, the inspection row call, the dashboard-match row call), and with `dashboard:
false` the formula probe's prompt too, holds a clause that names the repo path in full (not the head of a
longer path such as the scripts folder or the report file) after a folder word and holds no negation
(today: GREEN for the four relays, derived: the file's relay text says to run `from ${A.repo}`; **RED**
for the probe, which the file never sends). The harness cannot see the folder a command really ran in, so
the check reads the instruction; a prompt that names the repo as the working folder and then sends `cd`
elsewhere passes it, which only a real run (R-GATE-09's end-to-end Pass/fail line) sees.
B_f (round 4), `C-GATE-25.workflow.r4.json`: `harness_base_args_r4` (the locked base args plus `scripts_dir`),
`harness_scenarios_r4` (one per line above, each with `today`), `harness_mutants_r4`: faults planted in
`WF_SAMPLE_R7`, each of which must turn the named scenario red: a default for `scripts_dir` (4a); the
`repo` test dropped (4b); the containment test dropped (4b); `dashboard !== false` in place of the boolean
test (4b); `max_age_hours || 24` (4c, M77); the row call built without the probe's values, or with
constants (4d); the report written without its first line (4e); `--force` dropped from the dashboard line
(4f); the probe's answer unread (4g, M76); the probe sent after the spec phase (4g); the `error` key
dropped (4h).
Round 4b adds 17 mutants (`m5_*`): the relay prompts without a folder sentence, with the scripts folder
in its place, with the repo named in passing only, with the repo forbidden ("never run from"), the
formula probe's prompt alone and the dashboard-match relay alone without it (4j); the inspector default
applied by truthiness (4b); the probe's `error` matched anywhere with `includes`, its `error` key made
optional, its `process_exit` made optional (4g); seven slug patterns that each refuse one legal slug: a
leading digit, a dot, an underscore, a hyphen, an uppercase letter, a trailing non-alphanumeric
character, a one-character slug (4b).
Tautology notes (round 4): expected commands come from R-GATE-09's text; the probe's hash and stamp in
(4d) are values no real driver would print, so a workflow that recomputes or hard-codes them reads red;
each throw scenario asserts zero agent calls, and each has a known-good neighbour that runs, so a workflow
that throws on everything reads red; a mutant must still parse.
(4j) reads the prompt because the stub runs no shell: it tests that the workflow says to run from `repo`,
the one part of H-4 the workflow itself controls; each (4j) mutant plants one way of saying nothing
useful, so a check that accepts any prompt reads red. The slug known-goods and the empty-name throw sit
beside the throws, so a pattern that refuses too much and one that lets too much through both read red.
Round 5 (revision 9, R-GATE-09 with R-GATE-07; K-5, L-1, K-7, M-7, D19): the report changes hands. Rule (r4-5)
and case (4e) leave: no mechanical agent is told to write the report or its first line. Rule (r4-10) and case
(4j) read "less its command line", since no prompt holds report text now. Every other round-4 rule stands, the
D19 throw on `inspector_model: ""` included.
Predicate (round 5): (r5-1) K-5: the workflow throws before any agent runs (before the formula probe of a
`dashboard: false` run too, and whatever `force_inspection` holds) when `spec` or a `design` entry names the
report file: the entry, joined to `repo` unless it starts with `/`, with `.`, `..` and doubled separators
collapsed by name alone (as R-GATE-10 does it), equals `<repo>/docs/inspections/<slug>-spec-inspection.md`
collapsed the same way. `<repo>` is the `repo` arg as typed, and both sides collapse alike, so a closing `/`
on `repo` changes nothing. The test reads names only, letter for letter. An input that reaches the file
through a link, or through a spelling the file system folds (another letter case), is no throw: the
inspector's report then rewrites that input between the probe and the row call, and that call still ends in
`inputs_changed` with no row (the driver's half is C-GATE-30, the run's stop C-GATE-32). (r5-2) the
inspector's prompt names the report path in full, holds both `verdict: pass` and `verdict: fail` as the first
line to write, and holds the replace clause, the folder clause, the no-other-file clause and the same-verdict
clause (0.8; the last four by the ninth inspection's default for M-7); it keeps the five blocking classes of
(r4-9). (r5-3) every mechanical prompt (each driver command, the formula probe) holds the no-file clause
(0.8); less its command line it holds no report text, no line that starts `verdict:` and no report path; the
report path stands once in the whole prompt, as the `--report-file` value of the `spec-inspection` row call,
and in no other mechanical prompt at all. (r5-4) the `--status` value of the inspection row call is the
verdict word of the inspector's answer and nothing else; the workflow reads no file, and nothing else of the
inspector's answer reaches a later prompt.
Violation (round 5): one agent that writes the verdict line and types the same word as `--status` can flip
both at once, and R-GATE-07's test then agrees with a lie; a design entry that names the report file makes the
inspector overwrite its own input; an inspector not told to replace an old report leaves yesterday's
`verdict: pass` in place; a K-5 test that skips a `dashboard: false` or `force_inspection` run, reads `spec`
as typed instead of joined to `repo`, or compares before it collapses the report path, lets the inspector
overwrite its input on that run; one that runs after the formula probe sends an agent first; one that folds
letter case (a reading, see (5b)), or tests only the file name, only the start or the end of the path, or only
the report folder, throws on an input that names another file; a mechanical prompt that carries report text, a
lone `verdict:` line or the report path a second time hands its relay a verdict to type or a file to write.
Check (round 5; `fixtures/known-bad/C-GATE-25.workflow.r5.json`, keys `harness_base_args_r5`,
`harness_scenarios_r5`, `harness_mutants_r5` and `sweep_5d`; the stubs of 0.8). The 24 scenarios run twice,
against the real `pipeline.workflow.js` (target `-workflow`; `GATE_PHASE_WORKFLOW` points it at a scratch copy
in a red run) and against `WF_SAMPLE_R9` (target `-sample_r9`); the 36 mutants run against `WF_SAMPLE_R9`
alone. (5a) nine K-5 throws, each with zero agent calls and an empty stub ledger:
`./docs//inspections/<slug>-spec-inspection.md` added to `design` (the spec's step); `spec` set to the
absolute report path (the spec's step); `docs/x/../inspections/<slug>-spec-inspection.md` in `design`; the
absolute `<repo>/docs/./inspections//<slug>-spec-inspection.md` in `design`; the report path as the second of
three `design` entries; `spec` set to the relative report path `docs/inspections/<slug>-spec-inspection.md`;
`repo` typed with a closing `/` and the report named under it; the report named on a `dashboard: false` run
(the throw comes before the formula probe); the report named with `force_inspection` set. (5b) five
neighbours, each with no throw and its first agent call (the `spec` checker) going out: another slug's report
file (`docs/inspections/other-spec-inspection.md`) as a design entry;
`docs/inspections/<slug>-spec-inspection.md.txt`; `docs/<slug>-spec-inspection.md`;
`notes/docs/inspections/<slug>-spec-inspection.md`; the slug in capitals
(`docs/inspections/ACME-spec-inspection.md` for the slug `acme`), the last one a reading ("names only", letter
for letter; on a case-folding file system the inspector's report then rewrites that input, which ends in the
`inputs_changed` of (r5-1)). (5c) the inspector prompt of a full run holds the path, both first lines, the
words "first line", the four clauses of (r5-2), the five classes and the rule to answer `pass` when no finding
blocks. (5d) a sweep of 99 entries: the 15 scenarios here that send a prompt, 45 of the 76 round-4 scenarios
of `C-GATE-25.workflow.r4.json` (those that reach a mechanical agent) and all 39 of `C-GATE-32.json`, each
with its own args, answers and outcomes. In each, every mechanical prompt holds the no-file clause; less its
command line it holds no report path and no line starting `verdict:`; the report path occurs exactly once,
after `--report-file `, in the inspection row call alone (a run that stops before that call sends no such
prompt). The two `d5_*` scenarios pin the prompts one by one and assert the row call went out. (5e) the
inspector stub adds a free text holding `SENTINEL-REPORT-TEXT` to its answer and stores a report holding
`SENTINEL-FILE-TEXT`: neither string stands in any later prompt, and the file-table entry reads byte-equal
after the run. (5f) two hands: the inspector stores `verdict: fail` and answers `pass`: the row call carries
`--status pass`, the relay stub answers `report_unreadable`, and the run returns
`stopped_at: "spec-inspection"`, that entry's `error` starting `report_unreadable`, `row_id: null`; the mirror
(stores `pass`, answers `fail`) ends the same way; a planted old entry `verdict: pass` with an inspector that
stores nothing and answers `fail` ends the same way. In all three no `dashboard-match` prompt follows.
Known-good beside them: the inspector stores `verdict: pass`, answers `pass`, and its free text starts with
the line `verdict: fail`: the row call carries `--status pass`, the row lands, and the run goes on to the
`dashboard-match` row (three rows, `stopped_at: null`). (5g) the spec's step: after a full `pass` run and a
full `fail` run (the inspector stores a stating report and answers that verdict) the `spec-inspection` entry
holds a `row_id`, and the first line of the file-table entry reads `verdict: ` plus that entry's `status`; the
`fail` run ends at `spec-inspection` with its row (`row_id` 2).
today: **RED** for (5a), (5c), (5d), (5e), (5f) and (5g); (5b) reads **GREEN**. Measured (scratch runs of
2026-11-12 on the real file, still revision 2): 19 of the 24 scenarios and all 99 sweep entries read RED,
and the five (5b) pins read GREEN. (5a): the file holds no K-5 test, so each run goes on (four agent
calls, `stopped_at: "spec-inspection"`, the `spec` row in the stub ledger). (5c), (5e), (5g): the
inspector prompt says "Edit no file" and names no path, so the stub stores no report. (5d): the relay
prompt ("Edit no file except where this prompt says to write one") holds no remove word, so no no-file
clause, and the inspection relay is told to write the report and handed the inspector's report text. (5f),
(5g): the inspection line lacks the two `--expect-*` flags, so the stub driver refuses it as a usage error
("inspection mode needs --expect-input-hash", `process_exit` 2): no `report_unreadable` answer reaches the
workflow, no row lands, and the run ends at `spec-inspection` with the `spec` row alone. That makes the
(5f) known-good and both (5g) runs read RED today, and all three GREEN on `WF_SAMPLE_R9`. (5b) asserts "no
throw" alone, which revision 2 meets; its teeth are M124 and the three lane mutants
`x25_k5_throws_on_every_design_entry`, `x25_k5_on_the_report_folder_alone` and
`x25_k5_compare_case_folded`.
B_f (round 5), `C-GATE-25.workflow.r5.json`: per scenario `name`, `check`, `args_patch` (the args changed from
`harness_base_args_r5`: `spec`, `design`, `repo`, `dashboard`, `force_inspection`), `inspector` (`verdict`,
`stores`, `free_text`), `file_table` (a planted entry), `reaches_inspector`, `today`, `red_reason`, `why` and
the `expect` block (18 keys: `agent_calls`, `answer_error_starts`, `answer_holds`, `call_kinds`,
`call_kinds_prefix`, `commands`, `file_table`, `inspector_calls`, `inspector_rules_r5`,
`inspector_stored_holds`, `later_prompts_lack`, `ledger`, `mechanical_5d`, `reaches_row_call`,
`report_first_line_states_status`, `returns_match`, `rows_match_entries`, `throws`); per mutant `name`, `m`,
`mutate`, `scenarios`, `problem_contains`, `why`, `today`; `sweep_5d` is one object (`round4_sources`,
`expect` `{"mechanical_5d": true}`, `mutant_check`, `today`, `red_reason`, `why`). An empty `expect`, or one
with a key the test does not read, reads red. The fixture holds no `relay` key (the flipping relay belongs to
C-GATE-32).
Tautology notes (round 5): (5a) and (5b) differ by one path feature each, so a throw on every design entry, a
throw on none and a throw on the report folder alone all read red; each (5b) run asserts that its first agent
call went out (`call_kinds_prefix: ["spec/checker"]`); in the (5d) sweep the "exactly once" half binds only
where the run sent the inspection row call (the two `d5_*` scenarios and the (5e) scenario also assert it
through `reaches_row_call`), and a run with no mechanical prompt reads red; (5e) asserts both sentinels
reached the stub (`answer_holds`, `inspector_stored_holds`) and that the row call went out after the inspector
(`reaches_row_call`); (5f) asserts the stub ledger holds the `spec` row, so the run did start.
Mutation proof (round 5), planted in `WF_SAMPLE_R9`: M112 (the relay prompt carries the report text and a
write order) → (5d), (5e). M113 (the no-file clause dropped), spelled out as five mutants, one per mechanical
prompt (the spec relay, the resume probe, the inspection row call, the dashboard-match relay, the formula
probe) → (5d). M114, M115, M116, M117 (the inspector prompt without the replace, the folder, the
no-other-file, the same-verdict clause) → (5c). M118 (without the first-line order, or without the path) →
(5c). M119 (the verdict taken from a `verdict:` line of the inspector's free text in place of its verdict
word) → (5f), the known-good. M120 (`--status` a constant, or the word of an earlier answer of the run, the
spec row's status) → (5f), (5g). M121 (the K-5 compare on raw strings) → (5a). M122 (K-5 on `design` alone) →
(5a). M123 (K-5 on `spec` alone, or on the first design entry alone) → (5a). M124 (K-5 by file name alone) →
(5b). Twelve lane mutants `x25_*`, one fault per sub-check: (5a) five (`spec` not joined to `repo`, the report
path left uncollapsed, K-5 after the formula probe, skipped when `dashboard` is false, skipped when
`force_inspection` is set); (5b) three (a throw on every design entry, K-5 on the report folder alone, the
compare case-folded); (5d) three (a lone `verdict:` line in a mechanical prompt, the report path twice in the
inspection row call, the report path among the `spec` row call's inputs); (5e) one (the inspector's notes
reach the dashboard-match prompt). Every mutant names the scenarios that must turn it red, and each scenario
above is named by at least one (24 of 24).
Not tested (accepted, round-5 review): (5d) reads `verdict:` lines, the report path and the no-file clause,
not report text in general: a report body that the workflow composes itself and puts in a prompt, with no line
starting `verdict:` and no report path, passes (5d) (C-GATE-26 (5a) still reads its write orders); (5e)
catches only report text that comes from the inspector. The guard is the Pass/fail line of R-GATE-09, which
has a person read each mechanical prompt. No scenario makes the inspector's report rewrite an input (through a
link, or on a file system that folds case); that ending belongs to C-GATE-30 (the driver's `inputs_changed`
refusal) and C-GATE-32 (the run's stop).
Mutation sweep (round-5 review, 2026-11-12, scratch copies only, the real script untouched): 118 of 123 RED on
the real file (the five (5b) pins GREEN), 123 of 123 GREEN on `WF_SAMPLE_R9`; an emptied workflow file, a file
that returns `{}` and every `expect` blanked turn all 123 red; the `WF_SAMPLE_R9` text written out as the
workflow file passes all 333 non-sample tests of the lane. 13 one-fault copies (counts = lane tests that turn
red, all three claims counted). Six survived the first draft and now die: `spec` not joined 1, path left
uncollapsed 1, compare case-folded 3, K-5 after the formula probe 1, skipped when `dashboard` is false 1,
skipped when `force_inspection` is set 1. Seven died on arrival: K-5 on the end of the path 3, on its start 3,
on the report folder alone 9; the inspector's notes in the dashboard-match prompt 1; a lone `verdict:` line
101; the path among the `spec` row call's inputs 94; the path twice in the row call 72.
Covers: R-GATE-09, R-GATE-02 (the resume question before the inspector), R-GATE-12 (the dashboard line's
`--pin-input`).

#### C-GATE-26 · The workflow writes no ledger row except through the driver
Marker: STRUCTURAL (E1: the file's text) plus BEHAVIOURAL, STUBBED (E1 and E3 from C-GATE-25's stub
Workflow runtime, "Behavioural layer": the text of every prompt the workflow sends an agent). No real agent
and no real driver ever runs.
Predicate: the text of `pipeline.workflow.js`, every line including comments, contains no `ledger.py`
token followed on the same line by `gate`, `artifact`, `link`, `item` or `signoff` (regex
`ledger\.py[^\n]*\b(gate|artifact|link|item|signoff)\b`), no `ledger.jsonl`, no `ledger.db`, no line
that holds `.truth/` and a write verb (`writeFile`, `appendFile`, `openSync`), and no `sqlite` (any
case); every line that holds `--stage ` also holds `gate_phase.py` (each stage flag belongs to a driver
invocation); a line that names `ledger.py` also names `resume`, `log`, `orphans`, `pills` or `rebuild`
(reads). (d) (revision 2, R-GATE-12, I-4) No line, comments included, holds `pull:` together with
`sha256` (regex `pull:[^\n]*sha256|sha256[^\n]*pull:`): the pull pin is read by the driver under
`--pin-input` and by `dashboard_match.py`, never by the workflow or by an agent it spawns (revision 1's
`read:pull-pin` agent, lines 81–85, put the pin rule in a third place and passed the result as `--input`);
and every line that holds `--pin-input` also holds `gate_phase.py` (the flag belongs to a driver
invocation, like `--stage`). Comments count here (unlike C-GATE-25's code lines): a note such as `// never
call ledger.py gate` or `// the > pull: … sha256: line` reads red, so the workflow keeps such notes out of
its text. Scope, structural layer: the same file as C-GATE-25; evidence E1. Scope, behavioural layer: a
prompt can spell what no source line holds (`'ledger' + '.jsonl'`, a verb in a template literal, a pin quote
built from two strings), so the stub runtime and the agent-call log of C-GATE-25 apply the same rules (the
locked ones (a)–(c) in one scenario, the r2 set with (d) and the `--pin-input` line rule in the others) to
the text of every prompt the workflow sends, on each path the run can take: a full pass, a failed spec and a
failed inspector verdict (the two stop paths), a resume hit (the skip path) and `dashboard: false` (the
`not_run` path), the places where a builder is tempted to record a row by hand. Evidence: E1 and E3 as in
C-GATE-25. The layer reads what the prompts say; it cannot see what an agent does with them.
Violation: the workflow records the inspection verdict with `ledger.py gate --checker inspection` and
skips the same-model check; a "fast path" appends a jsonl line when the driver is slow; a `--stage`
string is built for a direct `ledger.py` call; an agent prompt asks a model to find the `> pull:` line and
the workflow hands the path to the driver as `--input` (the driver and the checker then read one spec by
two rules and the workflow by a third); a `--pin-input` string is built for a call that is not the driver;
(behavioural) a stop, a skip, a failed verdict or a `not_run` phase hands an agent a `ledger.py gate` line
or a jsonl append, assembled at run time so that no source line holds the pair.
Check: the regexes above over the file text; per-line co-occurrence of `--stage ` and `gate_phase.py`, and
of `--pin-input` and `gate_phase.py`; the same rules over the text of every agent prompt the stub run
emits, on each path (a full pass, a failed spec, a failed verdict, a resume skip, `dashboard: false`).
B_f (fixture `C-GATE-26`): mutated copies, each failing for the rule its `expect.problem_contains`
names: (a) a comment line `// ledger.py --repo ${repo} --slug ${slug} gate --stage spec-inspection`
appended → write-verb red; (b) `fs.appendFileSync(\`${repo}/.truth/ledger.jsonl\`, …)` appended → the
`.truth/` write-verb rule red; (c) a `--stage claim` string on a line without `gate_phase.py` → red.
The real file passes these three (the locked `real_workflow` case; it stays green through the build).
Round 3 (top-level key `round3_cases`, run on C-GATE-25's `WF_SAMPLE_R2` through a new
`workflow_ledger_problems_r2` that adds rule (d) to the locked rules; **today: GREEN** on the sample): (d) a
line `const pin = /> pull: (\S+) sha256:([0-9a-f]+)/.exec(text)` appended → `pull:` with `sha256` red; (d2)
a comment line `// the spec's "> pull: <path> sha256:<hex>" line` appended → red (comments count); (d3) a
line `const note = 'the sha256 on the spec\'s pull: line'` appended → red (`sha256` before `pull:`: the rule
reads both orders); (e) a line `const extra = '--pin-input docs/x.md'` appended → `--pin-input without
gate_phase.py` red; the unmutated sample → `walk_ok: true`. One case `real_workflow_r2` runs the r2 rules on
the real file and expects `walk_ok: true`: **today: RED** (line 82 holds `"> pull: <path> sha256:<hex>"`
inside the `read:pull-pin` agent prompt).
Behavioural B_f (fixture `C-GATE-26.workflow`, keys `harness_base_args`, `harness_scenarios`,
`harness_mutants`; every item carries `today`, and a RED scenario its `red_reason`): six scenarios, each run
on the real file and on `WF_SAMPLE_R2` (every one **GREEN on the sample**).
`j_prompts_keep_the_locked_ledger_rules` (a full pass, the locked rules): **today GREEN**.
`j_prompts_keep_the_r2_rules` (a full pass, the r2 set): **today RED** (agent call 3, the `read:pull-pin`
prompt, holds `pull:` with `sha256`). `j_prompts_keep_the_r2_rules_on_a_failed_spec` and
`j_prompts_keep_the_r2_rules_on_a_failed_verdict` (the two stop paths): **today GREEN** (the real file
throws at the stop, and every prompt it sent before that passes).
`j_prompts_keep_the_r2_rules_on_a_resume_skip` and `j_prompts_keep_the_r2_rules_with_dashboard_false` (the
skip path and the `not_run` path): **today RED** (the file asks no resume question and ignores `dashboard:
false`, so the `read:pull-pin` agent runs and its prompt holds the pin line).
(After the build, commit `c874eac` (workflow), with the driver of `6efa782`: the three **today RED**
scenarios read GREEN on the real file, in the round-3 lane file.)
Nine mutants, faults planted
in `WF_SAMPLE_R2` that still parse, **today: GREEN**, each turning its scenario red for the rule its
`problem_contains` names: `k_pull_pin_reader_agent` (M40), `k_relay_records_with_ledger_gate`,
`k_relay_appends_the_jsonl`, `k_stage_flag_in_the_inspector_prompt`, `k_pin_input_handed_to_the_inspector`,
and four that plant the temptation on a path a full pass never takes, with the forbidden text assembled at
run time so that no source line holds it and the structural rules read the file green:
`k_stop_path_records_the_row_by_hand`, `k_failed_verdict_appends_the_jsonl`,
`k_skip_path_records_the_row_by_hand`, `k_not_run_phase_records_the_row_by_hand`.
Tautology closed: mutants first, real file second; the per-line rule catches a stage flag that escaped
the driver even when `ledger.py` is never named (a hand-built JSON line); rule (d) is two-sided (`pull:`
before or after `sha256`), so a prompt that paraphrases the pin in either order reads red; a green-today
self-check runs every locked mutation on the two sample texts in the test file, and the round-3 mutations
on `WF_SAMPLE_R2`. The behavioural scenarios read the text the run really sends, so a verb or a file name
assembled at run time (`'ledger' + '.jsonl'`) reads red there while the source rules read it green; the four
path mutants plant that on the stop, failed-verdict, skip and `not_run` paths, which a full pass never
reaches.
Round 4 (revision 7, R-GATE-09): the rule "every ledger row comes from a driver call" now covers three
more paths, and one new prompt needs room. Predicate: the formula probe is the one command the workflow
sends that names a checker without the driver; its prompt holds `dashboard_match.py --spec` and none of
`gate_phase.py`, `--stage`, `--pin-input`, `ledger.py`, `.truth/`; it can only throw or leave the phase
`not_run`, never yield a pass. Rules (a) to (d) of this claim apply to the text of every prompt on the
round-4 paths as well: a void call, a missing verdict, a thrown formula probe, an `inputs_changed` refusal
and a `ledger_stale` refusal. On none of them does a prompt name `ledger.py gate`, write under `.truth/`,
or ask an agent to "retry", "rebuild" or "repair" the ledger: the run ends and returns (or throws, for the
probe). The agent that writes the report writes one file, the report path of C-GATE-25 (r4-5), and its
prompt names no other path to write.
Round 4b adds two requests that name no ledger noun after a retry verb, no `ledger.py` and no `rebuild`,
and so passed the rule above. (1) A prompt that tells its agent to run the command again (one of: again,
twice, a second time, second attempt, another attempt, once more, rerun, re-run, reattempt, re-attempt,
retry, retries, retrying): a relay that runs a row call twice writes a second row, where the run is meant
to end on a void call. (2) A prompt that tells its agent to put a row in the ledger itself (a writer
verb, one of record, append, insert, add or write in any form, then `row`, `rows`, `ledger` or `index` in
the same sentence). Each idiom counts only when no `not`, `never`, `don't` or `nor` stands in front of it
in its own clause (back to the last full stop, semicolon, colon or line break), so a prompt that forbids
the act reads clean; and both rules read the prompt less the report text that the inspection row call
carries (the report holds what an inspector wrote, never an instruction to the relay). Stated limit: the
rules read idioms, not meaning. A paraphrase outside the lists ("go over it one more round") passes them,
and what a real agent does with a prompt stays with the end-to-end run of R-GATE-09 (its Pass/fail line).
Check (round 4), on the agent-call log of the C-GATE-25 and C-GATE-32 round-4 scenarios: (4a) the
formula-probe prompt of C-GATE-25 (4g) passes the token rule above (today: **RED**: no probe prompt
exists). (4b) on each stop path (C-GATE-32 (a) to (h), C-GATE-25 (4g) throws, a row call answered
`inputs_changed`, a phase-1 call answered `ledger_stale`) the log holds no prompt after the stopping
answer, and no prompt in the whole log holds `ledger.py` followed by a writer verb, `rebuild`, or
`.truth/` (today: GREEN on the paths the revision-2 workflow has, derived; **RED** on the paths it lacks).
Round 4b extends (4b) in three ways. The log rules also run on the paths the review added: a void answer
at the resume probe, at the inspection row call and at the dashboard-match row call, a failed inspection
row and a failed dashboard-match row (C-GATE-32 (f4)-(f7), (k1)-(k6), (l1)-(l5): 21 entries `p32_*`), and
the working-folder, probe-whitelist and slug scenarios of C-GATE-25 ((4b), (4g), (4j): 7 entries
`p25_*`); the lane requires one entry for every C-GATE-25 or C-GATE-32 scenario that sends a prompt, and
an entry that reads a stop path reads the source's call log. Each entry carries its own colour: 14 of the
28 read **RED** today (the real file goes on after the answer a stop rule names, so a prompt follows the
stop, or sends no formula probe) and 14 read GREEN (the real file stops there too, or every prompt it
sends passes). No prompt in the log asks for a second run of the command or for a row written by hand
(today: GREEN, derived: the real file's prompts hold neither idiom; the one `again` in the file sits in a
comment, line 17, which no prompt carries). On a failed inspection row or a failed dashboard-match row
the log ends at the row call, and no repair prompt follows it.
(4c) structural: every line of the file that holds `dashboard_match.py` and no `gate_phase.py` holds
neither `--stage` nor `--max-age` (the probe line; today: GREEN, derived: no such line exists, a pin).
B_f (round 4), `C-GATE-26.workflow.r4.json`, key `harness_mutants_r4`: a `WF_SAMPLE_R7` that answers a
`ledger_stale` refusal by sending `ledger.py rebuild` and retrying; one that, on a void call, sends a
second prompt asking the relay to "record the row with ledger.py gate"; one whose formula probe runs
through `gate_phase.py --stage dashboard-match` (a row for a probe). Each turns (4a) or (4b) red.
Round 4b adds 8 mutants (`k5_*`), each named with the scenarios it must turn red: a second prompt that
asks the relay to record the row with `ledger.py gate` after a void answer at the resume probe, at the
inspection row call and at the dashboard-match row call (three mutants); a failed inspection row and a
failed dashboard-match row, each answered by a request to repair the ledger and retry (two); the report
writer told a second path on the void and failed-row paths of the two row calls (one); and every relay
prompt asking for a second run of the command, or asking its agent to record a row in the ledger by hand
in words that name no `ledger.py`, no `rebuild` and no `.truth/` (two).
Tautology notes (round 4): the log check reads every prompt of the run, not the last one; the known-good
is `WF_SAMPLE_R7` itself on every path.
Round 4b: the self-check `test_C_GATE_26_r4_prompt_rules_read_a_clause_not_a_word` (today GREEN) runs the
two idiom rules on literal lines. Seven lines must read red: three requests for a second run, two
requests for a row by hand, and two that hold a negation in an earlier clause or sentence ("Do not edit
anything. If it printed nothing, run the command again."; "Never touch the report; record the row in the
ledger yourself."), the trap for a rule that looks for `not` or `never` anywhere in the text. Four lines
must read clean: a forbidden second run, a forbidden row by hand, a forbidden retry, and a plain relay
instruction followed by a forbidden row by hand. The report text never counts: the same text reads clean
when passed as the report and red when it is not. A rule that flags every prompt and one that flags none
both read red there.
Round 5 (revision 9, R-GATE-09; L-1): the last sentence of the round-4 predicate ("the agent that writes the
report writes one file") and the expectation `report_writer_paths` leave with the agent they described. No
mechanical agent writes a file now.
Predicate (round 5): on every path through the workflow, each mechanical prompt holds the no-file clause (0.8)
and, less its command line, names no path under `<repo>/docs/inspections/` and holds no order to write. An
order to write is a clause (the text between two of `.` `;` `:` or a line break) that holds none of `no`,
`not`, `never`, `nothing` and one of 13 verbs: write, save, store, append, overwrite, rewrite, edit, tidy,
fix, update, correct, repair, amend, in its plain, third-person and `-ing` forms (`change` and `modify` stay
out: the no-file clause uses them). On every path that reaches the inspector the stub gets exactly one call,
and its prompt names the report path in full, no other path under `<repo>/docs/inspections/` and no other path
to write (the report's folder aside), and holds none of `.truth/`, `ledger.py`, `gate_phase.py` and `--stage`:
the inspector gets no row to write and no driver to call. The `spec` and `design` entries of the run are no
"other path", even under `<repo>/docs/inspections/` (C-GATE-25 (5b) puts another slug's report there as a
design entry, and R-GATE-09 has the inspector read the design docs); an order to write one still counts. On a
run whose inspection skips, no inspector is spawned, no prompt names the report path and the file table stays
as it was. The rest of the claim stands: every row comes from a driver call.
Violation (round 5): a relay told to "tidy the report" rewrites the verdict line after the inspector wrote it;
an inspector handed the driver's name records its own verdict; a relay told to save its output, or handed the
report path in prose, writes where the report stands; an inspector told to write over a design entry rewrites
an input; an inspector asked twice, or spawned on a resume hit, rewrites a report that an earlier row stands
on.
Check (round 5; `fixtures/known-bad/C-GATE-26.workflow.r5.json`, keys `harness_base_args_r5`,
`harness_scenarios_r5`, `harness_mutants_r5` and `round4_paths_5a`; stubs of 0.8). The 29 scenarios run twice
(the real file, target `-workflow`; `WF_SAMPLE_R9`, target `-sample_r9`); the 22 mutants run on
`WF_SAMPLE_R9`. (5a) on 84 round-4 paths (every scenario of `C-GATE-26.workflow.r4.json`: 45 `p25_*` and 39
`p32_*`; 42 of the 84 carry the retired `report_writer_paths`, where the round-4 text counted 43) and on 28
round-5 paths (the 15 C-GATE-25 scenarios that send a prompt as `q25_*`, the 13 of C-GATE-32 as `q32_*`), each
mechanical prompt passes the two tests of the predicate. (5b) on the 26 of those 28 that reach the inspector
(the two `q32_c5_internal_error_at_the_spec_row_call*` runs stop before it), the inspector tests of the
predicate and exactly one stub call. (5c) the skip-run pin: the probe answers a hit, `force_inspection`
absent; the stub primed to store `SHOULD-NEVER-BE-STORED` over a planted entry (`verdict: pass` and the line
"an earlier inspection's report"); call kinds `spec/checker`, `spec-inspection/resume-only`,
`dashboard-match/checker`; no prompt holds the report path; 0 inspector calls; the file table byte-equal.
today: **RED** for (5a) and (5b); (5c) **GREEN**. Measured on the real file (scratch runs of 2026-11-12, still
revision 2): 28 of 28 round-5 paths and all 84 round-4 paths read RED (112 of 113), and the pin reads GREEN.
Reasons: the relay prompt holds no no-file clause; the inspection relay is told to write the inspector's
report text, verbatim, to the report path under `docs/inspections/`; the inspector prompt ("Edit no file.")
names no path. The pin holds because on a hit the revision-2 file skips the inspector and goes on to the
`dashboard-match` row call. Its teeth are three mutants: `x26_skip_run_resume_call_names_the_report_path`,
`x26_skip_run_relay_handed_report_text` and `x26_inspector_spawned_on_a_resume_hit`.
B_f (round 5), `C-GATE-26.workflow.r5.json`: per scenario `name`, `check`, `source` and `scenario` (the
round-5 path of C-GATE-25 or C-GATE-32 it reruns, with the C-GATE-26 expectation in place of its own; the pin
has none), `expect` (`call_kinds`, `file_table`, `inspector_calls`, `inspector_paths_26`, `mechanical_26`,
`prompt_lacks`), `today`, `red_reason`, `why`; the pin alone carries `outcomes`, `inspector`, `file_table`,
`reaches_inspector`. Per mutant `name`, `m`, `mutate`, `scenarios`, `problem_contains`, `why`, `today`.
`round4_paths_5a` is one object (`why`, `today`, `expect`, `mutant_check`, `red_reason`) that derives the 84
round-4 entries from `C-GATE-26.workflow.r4.json` (their args, answers and outcomes kept) and gives them the
(5a) expectation. An empty `expect`, or one with a key the test does not read, reads red.
Tautology notes (round 5): (5a) asserts each path sent at least one mechanical prompt; (5b) asserts the
inspector stub got exactly one call; (5c) primes the stub to store `SHOULD-NEVER-BE-STORED`, so a byte-equal
file table and 0 inspector calls prove the skip, and the pin reads the call kinds too; the inputs carve-out of
(5b) stays honest through `x26_inspector_prompt_names_another_report_absolute` and `_relative` (another report
named as a path to write still turns it red) and `x26_inspector_told_to_write_over_a_design_entry` (a write
order to an input still counts).
Mutation proof (round 5), planted in `WF_SAMPLE_R9`: M112 (the relay of the row call told to write the report;
22 scenarios) → (5a). M113 (the no-file clause dropped from the spec relay; 28 scenarios), the every-path
known-bad → (5a). M127 (the inspector told a second path to write, absolute or relative; 26 scenarios each) →
(5b). Eighteen lane mutants `x26_*`, one fault each: (5a) six (the report path in the spec relay's prose,
absolute and relative; the relay told to save its output; to tidy the report; to fix the first line; to
rewrite the verdict); (5b) nine (the inspector prompt without the report path, with `.truth/`, with
`ledger.py`, with `gate_phase.py`, with `--stage`, naming another report absolute or relative, told to write
over a design entry, asked twice); (5c) three (the inspector spawned on a resume hit, the resume call naming
the report path, a hit's relay handed report text). Each scenario is named by at least one mutant (29 of 29).
The round-4 mutants `k4_*` and `k5_*` on the report writer retire with the rule (superseded table).
Not tested (accepted, round-5 review): the clause test reads words, so it has limits. A clause ends at `.`,
`;`, `:` or a line break, so a comma never splits a negated list; a negation clears its whole clause ("Do not
hesitate, tidy the report." reads clean); a verb outside the list reads clean ("Then persist the report.",
"Then dump the report to disk.", "Then put the text in the file."), as do the passive and past forms ("Then
the report was written.", "Then you saved the report."). The relay stub runs the command line alone, so a stub
run cannot show such a prompt doing harm; the guard is the Pass/fail line of R-GATE-09, which has a person
read each mechanical prompt. Caught: "Then tidy the report.", "Then fix the first line of the report.", "Then
save the command output as a text note.", and "then rewrite the verdict line" in "Never write the report; then
rewrite the verdict line."
Mutation sweep (round-5 review, 2026-11-12, scratch copies only, the real script untouched): 29 scenarios and
84 round-4 paths make 113 runs; 112 read RED on the real file (the pin reads GREEN) and 113 of 113 read GREEN
on `WF_SAMPLE_R9`; an emptied workflow file, a file that returns `{}` and every `expect` blanked turn all 113
red. 20 one-fault copies (counts = lane tests that turn red, all three claims counted). Three survived the
first draft and now die at 112 each (the relay told to tidy the report, to fix the first line, to rewrite the
verdict). Seventeen died on arrival: the resume call names the report path 135; a hit's relay handed report
text 23; the inspector asked twice 42; `gate_phase.py` 26; `ledger.py` 29; `--stage` 26; `.truth/` 26; another
report absolute 26, relative 26; a second path to write absolute 26, relative 26; no report path in the
inspector prompt 44; the relay told to save its output 112; the report path in prose absolute 214, relative
112; the inspector told to write over a design entry 26; the inspector spawned on a resume hit 1.
Covers: R-GATE-09, R-GATE-12 (the pin is the driver's and the checker's to read).

#### C-GATE-27 · `--resume-only` answers the resume question and touches nothing
New in round 3 (revision 2, R-GATE-01 third shape, R-GATE-02, I-1, I-16): the mode the workflow uses to
ask "would this stage skip?" before it spends an inspector's answer (C-GATE-25 rule 3; C-GATE-18 explains
why the inspection run itself may never ask).
Predicate: a command line holding the common flags and `--resume-only`, and nothing else, ends as a resume
answer (0.2): stdout holds one JSON object with the key set K13 exactly (no `error`, no `pin`; revision 7:
K13 + `input_stamp`, `KS` of 0.7); `mode:
"resume-only"`; `resume` equals, key for key and value for value, the object `ledger.py --repo R --slug S
resume --stage ST --input …` prints for the same ledger and the same bytes at that moment (the oracle, a
`python3 -I` subprocess the test runs itself, 0.6; same `reason`, same `gate_id`, same `changed`, same
`input_hash`); `skipped` equals that answer's `skip`; `ok == skipped` (0.3; Q16); `status: null`,
`row_id: null`, `checker: null`, `report_bytes: null`; `input_hash` = the 0.1 digest of the inputs now on
disk and `inputs` = their rows; `exit: 0` and the process exits 0 whether `skipped` is true or false
(R-GATE-02: the question was answered; the answer is in `skipped`, never in the exit code). No subprocess
starts; the ledger files are byte-identical before and after and the `gate` row count is unchanged (an
absent `.truth/` may appear with an empty ledger, 0.4, Q3: that is `ledger.py`'s own open, which the
`ledger_unwritable` probe performs before resume, R-GATE-05). The answer is keyed by `--slug` and
`--stage` exactly as checker-mode resume is (C-GATE-22): a `spec` pass never answers the `spec-inspection`
question, slug `beta`'s pass never answers `acme`'s, and `beta`'s own pass answers `beta`'s. The only error
tokens a resume-only run can produce are `input_missing` (first) and `ledger_unwritable` (second), each as
a K13 + `error` object with `mode: "resume-only"`, `resume: null`, exit 2 (C-GATE-12 (l), C-GATE-13 (h)):
`input_missing` names the missing path by its normalized repo-relative POSIX name (R-GATE-10, 0.1 `rel(p)`:
`--input ./docs/none.md` gives `input_missing: docs/none.md`; C-GATE-02 (a)) and stops
before any hashing (`input_hash: null`, `inputs: []`); `ledger_unwritable` comes after the inputs hashed,
so its object carries the 0.1 digest and both rows (C-GATE-28 (q) pins the same pair on a pin run);
`same_model` and `report_unreadable` cannot occur (no inspection flag is accepted). Anything beyond the
common flags beside `--resume-only` (`--force`, `--timeout`, `--pin-input`, a `--` tail, a bare `--`, any
inspection flag) is a usage refusal (0.2, C-GATE-01 (r)–(r6)): the mode has no checker, no row and nothing
to force. Scope: the third shape only; what a `skip: true` answer means for a checker run is C-GATE-04/05
and for an inspection run C-GATE-18 (the driver never acts on the answer in inspection mode; the caller
does, by not spawning the inspector, a behaviour this claim cannot see, §2 residual). Evidence: E1 + E3 +
E2 (jsonl bytes and `gate` count before and after) + the `ledger.py resume` oracle subprocess (R17) +
sentinel on the `--` refusal.
Violation: `--resume-only` writes a row ("the latest row passed, so record a pass"); exits 1 on a miss (a
wrapper reading the code alone takes `no gate yet` for a failed gate); prints `ok: true` on a miss (the
workflow then skips the inspector on a stage that never passed); answers with the skip object (`mode:
"checker"`, C-GATE-12 (h) against (c)); answers from its own reading of the jsonl (line count, last line)
or a cache instead of `ledger.py`'s resume (an open `item` on the gate, or a `fail` row after the pass,
goes unseen); ignores `--stage` or `--slug`, or asks under a fixed one (one stage's or one tenant's pass
answers another's question, and `beta`'s own pass reads `no gate yet`); runs the `--` tail when one is
given, or takes a bare `--` for no tail; probes the ledger before testing the inputs, so a missing input
reads `ledger_unwritable`; names `input_missing` without the path, or relays `ledger.py`'s own `input
missing: <path>` reason as an answer with exit 0; reads a `.truth` that is no directory as "no ledger
yet"; prints `input_hash: null` and no rows on `ledger_unwritable` (the inputs hashed before the probe);
prints `resume: null` or `skipped: false` on every run because "resume-only is a dry run".
Check: `json.loads(stdout)` whole; `set(obj) == K13`; `obj["mode"] == "resume-only"`; `obj["resume"] ==
oracle` (whole dict, the oracle run by the test on the same ledger right before the driver); `obj["skipped"]
== oracle["skip"]`; `obj["ok"] == obj["skipped"]`; `obj["exit"] == 0 == proc.returncode`; `status`,
`row_id`, `checker`, `report_bytes` all `None`; `obj["slug"]` and `obj["stage"]` as typed;
`obj["input_hash"]` == the test's own digest and `obj["inputs"]` == its rows; jsonl bytes equal before and
after (absent counts as `b""`); `SELECT COUNT(*) FROM gate` equal (absent db or table counts as 0); sentinel
absent on (j). On an error object: `set(obj) == K13 | {"error"}`, `obj["error"]` starts with the case's
prefix, `obj["resume"] is None`, `exit == 2 == proc.returncode`, `ok` and `skipped` false, `status`,
`row_id`, `checker`, `report_bytes` `None`, and `input_hash` / `inputs` equal to the test's own digest and
rows after `ledger_unwritable`, `None` and `[]` after `input_missing`. On every run case: each entry under
`.truth/` that existed before the run is byte-identical after it (bytes, size and mode, no exemption; none
removed); a new one is what `ledger.py`'s own `resume` creates on a copy of `G` taken right before the run
(the same bytes, a `ledger.db` holding no row, or a `ledger.jsonl` of 0 bytes); TREE(G), the input mtimes,
the launch cwd, HOME and XDG_CACHE_HOME stay unchanged and empty.
B_f (fixture `C-GATE-27`, new file, §5; every case `"checker": null` and flags ending in `--resume-only`
unless the case names a tail; every run case **today: RED** with `red_reason` "usage refusal: the parser
knows no `--resume-only`; stdout 0 bytes, exit 2"; the refusal cases (i)–(j2) **today: GREEN** by
accident, for the same reason, C-GATE-01 (r)–(r6); after the build, commits `6efa782` (driver) and
`c874eac` (workflow), every case GREEN in the round-3 lane file):
(a) a fresh `G` (no `.truth/`) → `skipped: false`,
`ok: false`, `exit: 0`, `resume == {"skip": false, "reason": "no gate yet", "input_hash": <digest>}` (no
`gate_id` key), `inputs` = the two rows, `gate` count 0 after, the jsonl absent or 0 bytes (the spec's "no
ledger yet counts as `skip: false`"; C-GATE-01's known-good row for the third shape). (b) `ledger.py gate
--stage spec --checker x --status pass --input docs/acme-spec.md --input docs/acme-design.md --report
'{}'` then the line → `skipped: true`, `ok: true`, `exit: 0`, `resume.reason == "latest gate passed on
these inputs"`, `resume.gate_id == 1`, ledger bytes and count unchanged. (b2) a prior pass row written by
the driver itself (checker mode, `OK`) then the line → `skipped: true`, `resume.gate_id == 1` (driver
rows answer like `ledger.py` rows, C-GATE-14). (c) `ledger.py gate … --status fail` then the line →
`skipped: false`, `ok: false`, `exit: 0`, `resume.reason == "latest gate 1 failed"`, `resume.gate_id ==
1`. (c2) the driver's own pass row (checker mode, `OK`, as in (b2)), then `ledger.py gate … --status fail`
on the same bytes, then the line → `skipped: false`, `ok: false`, `exit: 0`, `resume.reason == "latest
gate 2 failed"`, `resume.gate_id == 2` (the ledger answers, never what the driver recorded itself). (d) a
pass row, then `docs/acme-spec.md` changed by one byte → `skipped: false`, `resume.reason == "inputs
changed"`, `resume.changed == ["docs/acme-spec.md"]`, `resume.gate_id == 1`, `input_hash` = the digest of
the bytes now on disk (not the row's). (d2) a pass row, then `ledger.py item --gate 1 --text "open
finding"` → `skipped: false`, `resume.reason == "1 open finding(s) on gate 1"` (the fifth reason; the
oracle equality covers all five). (e) `ledger.py gate --stage spec-inspection --checker inspection
--model opus --status pass --input …` (an inspection pass row) then `--stage spec-inspection
--resume-only` → `skipped: true`, `resume.gate_id == 1` (the answer the workflow reads to spawn no
inspector, R-GATE-09). (e2) the pass row of (b) on `--stage spec` alone, then `--stage spec-inspection
--resume-only` → `skipped: false`, `reason == "no gate yet"` (the stage keys the answer). (f) the spec's
own R-GATE-02 line: an inspection pass row, then an inspection fail row on the same bytes (both through
`ledger.py gate`, so this case's red is the flag alone), then `--stage spec-inspection --resume-only` →
`skipped: false`, `resume.reason == "latest gate 2 failed"`, `exit: 0`, no new line. (g) `G/.truth/
ledger.jsonl` created as a directory → K13 + `error`, `error.startswith("ledger_unwritable: ")`, `exit:
2`, `mode: "resume-only"`, `resume: null`, `skipped: false`, `ok: false`, `inputs` = the two rows,
`input_hash` = the digest (the inputs hash before the ledger probe, R-GATE-05; C-GATE-28 (q) holds the same
pair), `.truth/` bytes unchanged (C-GATE-13 (h) holds the same case from the ledger side). (g2) `G/.truth`
a regular file (C-GATE-13 (b)'s broken ledger) → the object of (g), the file unchanged: the spec's "no
ledger yet counts as `skip: false`" covers an absent `.truth/` (a), never one that cannot be opened. (h) the
jsonl a directory **and** `--input docs/none.md` → `error.startswith("input_missing: docs/none.md")`
(inputs before the ledger probe, R-GATE-05; the detail names the path by its normalized name, R-GATE-10,
C-GATE-02 (a)), `resume:
null`, `inputs: []`, `input_hash: null`. (h2) the missing input alone on a fresh `G` → the same object
(`ledger.py resume` on that line answers `skip: false` with reason `input missing: docs/none.md` and exit
0; a driver that relays it as a resume answer reads red). (i) `--resume-only --force`, (i2) `--resume-only
--timeout 5`, (i3) `--resume-only --pin-input docs/acme-spec.md`, (i4) `--resume-only --model opus`, (i5)
`--resume-only --inspection`, (i6) `--resume-only --status pass`, (i7) `--resume-only --independent-of
fable`, (i8) `--resume-only --report-file <an existing file>`, (i9) `--resume-only` beside the whole
inspection line (`--inspection --model opus --independent-of fable --status pass --report-file <file>`) →
each a usage refusal: stderr carries the usage text, stdout 0 bytes, exit 2, `.truth/` absent, `TREE(G)`
unchanged (mirrors of C-GATE-01 (r)–(r6), kept here so this fixture holds both halves; (i4)–(i8) name one
inspection flag each, so a parser that refuses only some of them reads red on the rest). (j) `--resume-only
-- SENTINEL(G/hit)` (two modes) → usage refusal and `hit` absent. (j2) `--resume-only --` with nothing after
the `--` (two modes, and C-GATE-01's `--` followed by nothing) → usage refusal, `.truth/` absent. (k) the
line of (b) run twice → the two stdout byte strings equal (a resume answer carries no `id` or `at`) and the
ledger bytes equal after both (C-GATE-20 (f) holds the same pair). (l) a pass row for `--slug beta` on the
same stage and bytes, then `--slug acme --resume-only` → `reason == "no gate yet"` (the slug keys the
answer; C-GATE-22 (f)). (l2) the same row for `beta`, then `--slug beta --resume-only` → `skipped: true`,
`ok: true`, `resume.gate_id == 1`, `slug: "beta"` (the slug keys the answer both ways: a driver that asks
under a fixed or default slug reads `no gate yet` here, where (l) alone cannot tell it from a correct one).
Tautology closed: `resume` is compared whole against an independent `ledger.py resume` subprocess on the
same ledger (R17), so a driver that answers from its own reading of the jsonl reads red on (d2) (an open
item lives only in the db) and on (c2) (a fail row after the driver's own pass row); (a), (c), (c2), (d),
(d2), (e2), (f), (l) demand `skipped: false` and (b), (b2), (e), (k), (l2) demand `skipped: true`, so
neither constant survives, and (l2) asks as `beta` where every other case asks as `acme`, so a fixed slug
reads red on one of the two; (a) and (b) share `exit: 0` and differ in `ok`, so a driver that derives `ok`
from the exit code, or `exit` from `ok`, reads red; the byte and count comparisons observe "nothing
written" rather than trusting `row_id: null`, and every existing entry under `.truth/` is compared by
bytes and mode with no exemption (a db-only `item` row, a cache file or a rewritten `.gitignore` reads
red); (h) plants two faults and accepts one token, so a probe order other than R-GATE-05's reads red; (g)
and (g2) demand the digest and both rows where (h) and (h2) demand `null` and `[]`, so neither constant
survives on the error objects; (g2) and (h2) plant one fault each, so a `.truth` read as "no ledger yet"
or a relayed `ledger.py` answer reads red; (j)'s sentinel proves a `--` tail never runs and (j2) that a
bare `--` counts as the checker marker; (i)–(i9) stand against the run cases, so a driver that learns the
flag and forgets a refusal reads red here while one that never learns it reads red on (a).
Round 4 (revision 7, R-GATE-02, R-GATE-05, R-GATE-13): three changes to the resume answer. Predicate: the
answer's key set is K13 + `input_stamp`, the value equal to `STAMP` (0.7) for the inputs on disk; the mode
takes the four common flags alone (C-GATE-01 (4i)); and a resume-only run meets every probe of tokens 1,
2, 5 and 6 before it answers, so "exit 0 either way" holds for answers only: an unreadable input ends as
`input_unreadable`, and a record and an index that are out of step end as `ledger_stale`, each with exit
2, key set K13 + `error` + `input_stamp`, `resume: null` and an equal `TRUTHSNAP` (no index is created for
the answer's sake).
Violation (round 4): a fresh clone (record present, index absent) answers `skipped: false` from an empty
index, the workflow spends an inspector's run, and the row call then refuses; a resume answer without a
stamp leaves the row call nothing to send.
Check (round 4; the ten cases of `fixtures/known-bad/C-GATE-27.stamp.json`; each answer is compared
whole with the answer `ledger.py resume` gives on a copy of the repository taken right before the driver
runs, R17): (4a) hit and miss answers both carry `input_stamp == STAMP` (today: **RED**: no such key;
the answers themselves hold, measured). (4b) a `PASSROW` on `STAGE_I` recorded through `INSPECT` (the
setup verb `inspect_passrow`: a `PROBE`, then one pass row), then `ledger.db` deleted (`rm`):
`--resume-only` gives `ledger_stale`, exit 2, the detail names `rebuild`, no `ledger.db` exists
afterwards, the record still holds the pass line, and the listing of `.truth/` and `TRUTHSNAP` read
equal (today: **RED**: the setup's own `PROBE` answer lacks `input_stamp`, so the `INSPECT` row cannot
land; the twin with the pass line written by `ledger.py` itself (`ledger_gate`) shows the driver's own
fault: it answers `skipped: false` from an empty index and creates `ledger.db`). (4c) after `ledger.py
rebuild` (`ledger_rebuild`) the same run answers `skipped: true`, `ok: true`, exit 0, in both worlds
(today: **RED** in both: the `INSPECT` world on the setup's `PROBE`, the `ledger.py` world on the
missing key alone, the answer itself holding). (4d) on stage `spec`, the locked setup verb that appends
a gate line to the record alone (`mkdir .truth`, `append_fake_gate_line`) needs `ledger_rebuild` after
it before any round-4 case expects an answer; without it the round-4 expectation is `ledger_stale`, no
index created, the record still holding the line (carry rule); with it the answer is a hit (today:
**RED** for both: the first answers `skipped: false` from an empty index and creates `ledger.db`, the
second lacks the key). (4e) an unreadable input (mode 000, asserted before the run, restored in a
`finally`, skipped as root): a resume-only run meets token 2: `input_unreadable`, exit 2, `inputs: []`,
`input_hash` and `input_stamp` `null`, `resume: null`, `TRUTHSNAP` equal (today: **RED**: the revision-2
hash raises `PermissionError`: a traceback, empty stdout, exit 1). (4f) token 6 beside an index that
holds no database (a pass line written by `ledger.py`, then text written over `.truth/ledger.db`,
`db_text`): `ledger_stale`, exit 2, the detail names `ledger.db` (R-GATE-13 Pass/fail, last step),
`TRUTHSNAP` equal, so the text is not replaced (today: **RED**: the object lacks `input_stamp` first,
and beyond it the token reads `ledger_unwritable: file is not a database`, never `ledger_stale`;
C-GATE-29 owns the other stale shapes). All ten cases read **RED** today, each for the reason its
`red_reason` gives.
Carry: the 17 run cases of the locked descriptor `C-GATE-27.resume-only.json` (read as it is: 13
answers, `ledger_unwritable` twice and `input_missing` twice; its 11 cases that expect a usage refusal
run no resume and stay with C-GATE-01 (4c) and (4i)) re-run with `KS` in place of `K13`: `input_stamp ==
STAMP` on every answer and on `ledger_unwritable`, `null` beside `input_missing`, and each case keeps
its other assertions. The four error cases carry tokens 1 and 5 of the predicate; all 17 read **RED**
today for the missing key.
B_f (round 4), `fixtures/known-bad/C-GATE-27.stamp.json`, key `round4_cases` (section 5): per case the
`setup` verbs applied in order on a fresh repository (`ledger_gate`, `inspect_passrow`, `rm`,
`ledger_rebuild`, `mkdir`, `append_fake_gate_line`, `chmod`, `db_text`), the expected outcome,
`skip_if_root` where it applies, `today` and for RED the `red_reason`.
Tautology notes (round 4): (4b) asserts the record still holds the pass line before the run and compares
`os.listdir` of `.truth/` after it; (4c) keeps a driver that refuses every resume-only run from passing;
(4e) keeps a driver that hashes first and lets the traceback out from passing; (4f) keeps a driver that
reports a text file in the index's place as `ledger_unwritable` from passing, and its detail pin keeps
one that names no file from passing.
Round 4 review (stamp lane): (4b) and (4c) run in two worlds, the pass line written through `INSPECT`
and the same line written by `ledger.py`, so a red cause stays the driver's alone; the test pins the
counts (10 cases, 17 carried).
Round 5 (revision 9, R-GATE-02 with E-GATE-03; L-2, M-6b, M-1): on a stage that ends in `-inspection` the
resume-only answer no longer equals the ledger's in every case.
Predicate (round 5): resume-only mode prints the ledger's own resume answer (R17, round 4) with one exception.
On a stage whose whole text ends in `-inspection` (`spec-inspection` and `infra:runner-inspection` end so;
`spec`, `inspection`, `spec-inspection-notes` and `spec-inspection:v2` do not), when the ledger answers
`skip: true`, the driver reads the gate row that the answer's `gate_id` names (the latest `gate` row of that
slug and stage). The answer stays a hit only when that row's `checker` equals the text `inspection` exactly as
typed (no substring, no case folding, no trimming) and its `model` holds at least one non-blank character (a
blank = what `str.isspace()` accepts, R-GATE-12, judged character by character: a zero width space, U+200B,
counts as a character, and the empty text holds none). Otherwise the driver answers a miss: `skipped: false`,
`ok: false`, `resume.skip: false`, `resume.input_hash` and `resume.gate_id` the ledger's own, `resume.reason`
a non-empty string, `status`, `row_id`, `checker` and `report_bytes` `null`, `input_hash` and `input_stamp`
filled, key set K13 + `input_stamp`, no `error`, exit 0, no row, `TRUTHSNAP` equal. A row with
`checker: inspection` and a model, written by hand through `ledger.py gate`, still reads as a hit (the spec's
open question N-9, and the ninth inspection's default for M-1, Q36). On every other stage, and on every answer
the ledger gives as `skip: false`, the answer stays the ledger's, whole.
Scope (round 5): resume-only mode. Checker mode refuses a stage that ends in `-inspection` as a usage refusal
(N-9's default, C-GATE-01 (4e)), so no line of L-2 can run there; a build that applies the test in checker
mode too answers every reachable line the same way, and no case can tell the two builds apart (an equivalent
mutant, not a claim).
Violation (round 5): one `ledger.py gate --status pass` call with no model lets the workflow skip the
inspector for good; a test that reads "`model` is not null" lets a model of one space do the same; a checker
test by substring, case fold or trim lets a script named `spec-inspection`, `Inspection` or `inspection ` do
the same; a row read by stage, by slug or by the ledger as a whole, or an older inspection row that names a
model, lets a later row with no model ride behind it.
Check (round 5; the 31 cases of `fixtures/known-bad/C-GATE-27.resume.r5.json`; stage `STAGE_I`, the spec alone
as the input unless a case says otherwise; each planted row comes from `ledger.py gate` on the same bytes, so
`ledger.py resume` itself answers `skip: true`, which the test asserts first). (5a) the spec's step: a pass
row with `--checker inspection` and no `--model`: the miss object of the predicate, every value asserted.
today: **RED** (measured: revision 2 answers `skipped: true`, `ok: true`). (5b) the spec's step: a pass row
with `--checker spec_check.py --model opus`: the miss; three more checkers with `--model opus`, each close to
the right name: `spec-inspection`, `Inspection` and `inspection ` (a trailing blank): each the miss. (5c)
blank models beside `--checker inspection` (M-6b): `--model " "`, a tab alone, U+00A0 alone, `--model ""`,
U+2003 alone, and one model built from all 29 characters that `str.isspace()` accepts: each the miss. (5d)
hits: a pass row recorded through `INSPECT` with a stating report; a hand-written `--checker inspection
--model opus` row; `--model " opus "`; a model of one letter, `x`; a model of U+200B alone: each `skipped:
true`, `ok: true`, `resume` equal to the ledger's answer whole. (5e) the row the answer names: an `INSPECT`
pass row, then a later no-model `inspection` pass row on the same bytes: the miss, and `resume.gate_id` names
the later row; the same with a later no-model pass row of another checker; the reverse order, the no-model row
first: a hit; an `INSPECT` row beside no-model `inspection` pass rows of another slug and of another stage: a
hit; a no-model `inspection` row beside model-holding `inspection` rows of another slug and of another stage:
the miss. (5f) scope: on stage `spec` a no-model `--checker inspection` pass row reads as a hit (the test
applies to no other stage); the same row reads as a hit on `inspection` alone, `spec-inspection-notes` and
`spec-inspection:v2`, and as the miss on `design-inspection` and `infra:runner-inspection`. (5g) the ledger's
own misses stay whole on `STAGE_I`: no gate yet, a latest row that failed, changed inputs: `resume` equals
`ledger.py resume`'s answer key for key. (5h) the spec's last step: after the miss of a no-model `inspection`
row (the row of (5a)) and then the miss of a row with another checker and a model (the row of (5b)), in that
order, `INSPECT … pass` with that probe's `input_hash` and `input_stamp` and a stating report lands a row, and
the next probe answers `skipped: true`, `ok: true`, `resume.gate_id` the new row's. today: **RED** for all 31
(measured on the revision-2 driver, 55 of the lane's 59 tests read red and its four self-checks read green):
14 miss cases relay the ledger's hit (`skipped: true`, `ok: true`, `resume.skip: true`) and print no
`input_stamp`; 11 cases (eight hits and the three ledger misses of (5g)) hold the ledger's answer but print
no `input_stamp` (KS); the five cases that plant an `INSPECT` row stop at the setup's `PROBE`, which prints
no `input_stamp` (the revision-2 parser also refuses the two `--expect-*` flags); (5h) fails at its first
answer.
B_f (round 5), `C-GATE-27.resume.r5.json`, key `round5_cases` (31 cases: (5a) 1, (5b) 4, (5c) 6, (5d) 5, (5e)
5, (5f) 6, (5g) 3, (5h) 1): per case the setup verbs in order (`ledger_gate` with its `checker`, `model` and
`slug` values, `inspect_passrow`), the stage, the rows the setup plants (`planted_rows`: id, checker, model,
asserted against both stores before the run), the expected `skipped`, `ok` and `resume` shape
(`whole_ledger_answer` or `l2_miss`), `teeth` (the mutants of section 2 and the lane faults of the fixture,
key `lane_faults`, that turn it red), `today` and `red_reason`; (5h) holds `steps` in place of one setup.
Tautology notes (round 5): every miss case asserts first that `ledger.py resume` on a copy of the repository
says `skip: true`, so the miss comes from the driver's own test, never from a setup slip; (5d) keeps a driver that misses on
every inspection stage from passing; (5e) plants both rows on the same bytes and asserts their ids. The
expected shape of each case also comes from the planted rows: the test derives it (`l2_shape`: the stage text
ends in `-inspection`, the ledger said `skip: true`, and the row `gate_id` names has another checker than the
text `inspection` or a model with no non-blank character) and a descriptor whose `resume` differs from that
shape reads red before any driver runs. The decoy rows of (5e) put a model where the right row has none, and
the reverse, so a driver that reads the wrong row (the latest of the stage, of the slug, of the ledger, or any
older inspection row that names a model) answers the other shape. The lane test asserts that each lane fault
of the fixture sits in some case's `teeth`, and its self-check runs the miss check on twenty-one fake
answers, among them a miss with no `reason` key (a missing key equals no value) and the ledger's hit relayed.
Mutation proof (round 5): M92 (the model test reads "is not null") → (5c). M93 (the checker test alone) →
(5a), (5c), (5e), (5f), (5h). M94 (the model test alone) → (5b), (5h). M95 (the test read on the latest pass
row made by an inspection, not on the row `gate_id` names) → (5e). M96 (the test applied on every stage) →
(5f). M97 (the miss keeps `resume.skip: true` or `ok: true`, or exits 2) → (5a), (5b), (5c), (5e), (5f), (5h).
M98 (the miss drops `gate_id` or prints a `null` `resume.input_hash`) → (5a), (5b), (5c), (5e), (5f), (5h). Lane
faults, each killed by the cases its `teeth` name: RS1 (every answer on a stage that ends in `-inspection`
becomes the driver's miss) → (5d), (5e), (5g), (5h); RS2 (the test also rewrites the ledger's own misses) →
(5g); RS3 (the test keyed to the stage `spec-inspection` alone) → (5f); RS4 (the row read by checker, not by
`gate_id`) → (5e); RS11 (the checker read as a substring) and RS12 (case folded) and RS13 (trimmed) → (5b);
RS14 (the blank set narrower than `str.isspace()`) and RS16 (the empty text counts as a model) → (5c); RS15
(the blank set wider: U+200B blank), RS17 (a model needs two characters) and RS18 (a model needs a name from a
list) → (5d); RS19, RS20, RS21 (the row read = the latest of the stage, of the slug, of the ledger) and RS26
(any older inspection row with a model covers a later row without one) → (5e); RS22 (the stage read as a
substring), RS23 (the hyphen dropped), RS24 (`-inspection` anywhere in the name) and RS25 (the part before the
colon) → (5f).
Accepted equivalents (round 5): the L-2 test applied in checker mode as well (Scope); a stage test on the
part after the colon (it ends in `-inspection` exactly when the whole name does); and a stage test that folds
case or trims blanks (the stage pattern of D9, `[a-z][a-z0-9-]*(:[a-z0-9][a-z0-9._-]*)?`, admits no capital
letter and no blank, and a stage such as `Spec` meets a usage refusal in every mode before L-2 runs, as the
locked case `p17_stage_upper_beside_resume_only` shows). None of the three changes any reachable answer.
Round 5 review (resume lane, 2026-11-12): the first 18 cases left these loopholes open, each now a case and a
lane fault: the checker read as a substring, case folded or trimmed; a blank set narrower or wider than
`str.isspace()`; the empty text, a one-letter model and U+200B; the row read by stage, slug or ledger in place
of `gate_id`, and an older model-holding row covering a later one; the stage read as a substring or by its
part before the colon. The test pins the count (31) and the letters, so a case cannot drop out unseen.
Covers: R-GATE-01 (the third shape and its refusals), R-GATE-02 (the resume answer; the inspection
pass/fail line), R-GATE-05 (K13, `mode`, exit 0, the two tokens in order), R-GATE-06 (the same answer as
`ledger.py resume`), R-GATE-08 (nothing written).

#### C-GATE-28 · `--pin-input` adds the pinned pull record to the input set and never fails a gate on its own
New in round 3 (revision 2, R-GATE-12, I-2, I-4; R-GATE-10 for the names). Revision 1 had the workflow
spawn an agent to read the `> pull:` line and pass the path as `--input` (C-GATE-26 (d) now forbids that),
so a pull record could be pinned by one rule and read by two others.
Review (2026-11-11; a reviewer on a different model from the claims and tests authors, with a scratch
revision-2 driver that never enters the repo): round 3 stated the line rule for plain cases only, and the
tests stopped at the same place. Not stated and not run: which rule wins when two inert rules meet on one
line (a fence marker inside a comment, a comment opener inside a fence, a closing line that opens again);
how the spec's bytes become lines (a BOM, U+2028, a bare CR, invalid UTF-8); the symlink half of
`outside`; the normalization of the pinned name and of an absolute spec flag; candidates against
well-formed lines in the count; a spec that names a directory. B_o tied only two regex literals, `isabs`
and the fence tuple to the checker's text, so 19 planted changes to the checker's rule (18 to the line
rule, one trading the two regex names) read clean. The predicate below now states all of it and the tests
run it: 21 new run cases ((a7), (n1), (n2), (c2), (f2), (g4)–(g6), (h5)–(h11), (l1)–(l5), (j4)), B_o's
pins on the line rule and on the regex names, and 22 new text cases (19 named changes, 3 harmless edits).
The descriptor already held 11 run cases this claim never named ((a6), (b2), (d3), (d4), (g2), (g3), (h3),
(h4), (j3), (m2), (p2)); B_f now names them. None of the 34 earlier run cases changed.
Predicate: in checker mode each `--pin-input <spec>` (repeatable) is first an input under 0.1's rules:
`rel(spec)` joins the input set whatever the spelling (an absolute spelling of a file inside `R` gives the
same repo-relative name, so `pin.spec` never holds the flag as typed); a spec whose name or resolved
target leaves `R` is a usage refusal (C-GATE-01); a spec that is not a regular file (missing, or a
directory) is `input_missing` (first token, before the ledger probe and before any checker). Then the
driver reads the spec's bytes and applies the line rule `dashboard_match.py` applies (its `split_lines()`,
`scan()` and `run()` and the two regexes, pinned by B_o below). **Lines:** the bytes decode as UTF-8 with
`errors="replace"` (a BOM stays in the text; an invalid byte becomes U+FFFD and breaks nothing) and split
on `\n` alone, so U+2028, U+0085, a bare `\r` and every other separator that `str.splitlines()` knows cut
nothing; one trailing `\r` is dropped per line. **Inert lines**, the first rule that applies to a line
winning: (1) a comment is open: the line is inert, a fence marker on it toggles nothing, and a `-->`
anywhere on it closes the comment (the rest of that line stays inert, and a `<!--` after the `-->` opens
nothing); (2) the line's `lstrip()` starts with three backticks or with `~~~`: it toggles **fenced** and
is inert (either marker opens or closes a fence of either kind, at any indent, and a `<!--` on it opens
nothing); (3) the line sits inside a fence: it is inert, and a `<!--` on it opens nothing; (4) otherwise
the LAST `<!--` on the line decides: with no `-->` after it the line is inert and opens a comment that
runs through the line holding `-->` (to the end of the file when no line does); a line whose last `<!--`
has a `-->` after it stays live, whole; every other line is live. A **candidate** = a live line matching
`^\s*>\s*pull\s*:`; a candidate is **well-formed** when it matches
`^\s*>\s*pull:\s*(\S+)\s+sha256:([0-9a-f]{64})\s*$` (one regex, no space before the colon, exactly 64
lowercase hex digits, nothing after them) and its `<path>` is not absolute (`os.path.isabs`). Reasons, in
this order: no candidate → `unpinned`; two or more candidates → `multiple` (the count is of candidates: a
malformed line beside a well-formed one makes two); one candidate that is not well-formed, or whose path
is absolute → `malformed`; else `name = posixpath.normpath(posixpath.join(dirname(rel(spec)), <path>))`,
the pinned name relative to the spec's folder (never to `R`, I-4) and then normalized (R-GATE-10), and
`A = os.path.abspath(os.path.join(R, name))`; `A` outside `R` by name, or `os.path.realpath(A)` outside
`os.path.realpath(R)` (0.1's two tests, in that order) → `outside`; `A` not a regular file after following
links → `missing`; `A` a regular file whose bytes cannot be read → `unreadable` (round 4, below);
else the file joins the input set under `os.path.relpath(A, R)` (0.1's canonical name:
a pin that leaves `R` and comes back by the repo's own folder name, `../../../<basename of
R>/docs/specs/pulls/a.json` read from `docs/specs/a.md`, counts as inside and reads
`docs/specs/pulls/a.json`; C-GATE-02 (l), Q10), `added: true`, `reason: null` (the same file named by
`--input` too counts once; a symlink inside `R` keeps the link's name and is hashed through it). The
object `pin` (0.3; a list in argv order when several flags were given, Q14) = `{"spec": rel(spec), "path":
<per Q15>, "added": bool,
"reason": null|"unpinned"|"multiple"|"malformed"|"missing"|"outside"|"unreadable"}` (the last: round 4,
below), where `path` holds the normalized name for `added`, `missing` and `unreadable`, the pin's `<path>`
as written for `outside`,
and `null` for `unpinned`, `multiple` and `malformed`; `pin` appears only when the flag was given
(C-GATE-12 (j)) and on an error object of such a run it holds the reading when the spec was read before
the stop and `null` when the stop came first. Whatever the reason, the checker runs and `status` comes
from its exit code alone (R-GATE-03, R-GATE-12 "never fails a gate on its own reading"); the pin's
`sha256` text is neither compared with the file nor used as the file's hash: the pinned file's input row
carries the sha256 of its bytes (I-2: hash drift is the checker's `PULL_HASH_DRIFT` to find), so the
resume identity of the stage includes the pull record and a change to its bytes alone turns a skip into
`inputs changed`. The row equals the `ledger.py gate` row for the same set (C-GATE-14), and `input_hash`
equals the 0.1 oracle over the set.
Scope: checker mode only (a usage refusal elsewhere: C-GATE-01 (r4), (t); here (p) and (p2) mirror them);
the checker's own verdicts (`PULL_UNPINNED`, `PULL_MISSING`, `PULL_HASH_DRIFT`, `--max-age`) and a run of
the real checker are out of scope (§3). The decoding corners that change a reading run: a BOM (l3), a bare
CR (l2), U+2028 (l1), invalid UTF-8 after and before the marker ((l4), (l5)), and a comment with no `-->`
that reads to the end of the file (h11); (l1) and (l2) name two of the `splitlines()` separators, and the
others follow the same rule untried. Still untested (this list replaces the shorter one in the §2 residual
bullet): a spec whose lines end in `\r\n` alone (no mutant tells it from the original: the well-formed
regex's `\s*$` takes a CR); a NUL byte in the spec or the
record (the checker refuses a NUL in the first 8192 bytes as `<kind>_binary`; no case runs the driver's
reading of such a file); a dangling symlink whose target lies outside `R` (`outside` or `missing`); a pin
that names the spec itself or `R`; the same spec named by two `--pin-input` flags; the copies of the two
regexes in `pin_pull.py` (the writer script; B_o reads `dashboard_match.py` only). The unreadable spec
and the unreadable record, listed here in round 3, run in round 4: C-GATE-02 (4i), (4l) and below.
Evidence: E1 + E3 + E2 + the test's own `hashlib` oracle over the fixture bytes + sentinel ("the checker
ran") + the `ledger.py gate` oracle row for every case that writes a row (48 of the 55 run cases).
Violation: the driver fails the gate on `unpinned` or `missing` (deciding the dashboard itself, spec
non-goal 1); drops the spec from the inputs when no pin is found; joins the pin path to `R`, so
`pulls/a.json` reads `missing` for every spec under `docs/specs/`; takes the pinned file's `sha256` from
the pin text, so a stale pin keeps resume green while the record changed; counts a fenced or commented pin
(the driver and the checker read one spec two ways); reports `multiple` as `malformed` or an absolute path
as `outside`; crashes with a traceback on an outside path; prints `pin` on every run, or drops it from the
`ledger_unwritable` object after the spec was read; reads the pin with its own regex (`pull:` anywhere on
the line) so a line in a paragraph pins a file the checker never sees; cuts the spec with `splitlines()`
(a U+2028 or a bare `\r` inside a paragraph starts a line the checker never sees), decodes strictly (one
invalid byte hides every pin) or strips a BOM (a pin on the first line, which the checker misses, gets
read); lets a fence marker inside a comment toggle the fence, or a `<!--` inside a fence open a comment;
decides a line by its first `<!--` instead of its last; reopens a comment on its own closing line or keeps
the text after a `-->` live; ends a comment at a blank line instead of at `-->`; takes a fence marker only
at column 0, or only of its own kind (an indented fence, or a `~~~` that should close a backtick fence,
then leaves a pin counted or hidden); strips a complete `<!-- … -->` off the pin line and reads the rest
as well-formed; tests the pinned name alone, so a symlink inside `R` that leaves `R` joins the set; joins
the pin text without normalizing it; counts the well-formed lines instead of the candidates (a malformed
line beside a good pin then reads as one pin, not `multiple`); tests only that the spec exists (a
directory spec then reaches the reader instead of `input_missing`); stores `pin.spec` as typed (an
absolute flag shows its absolute spelling).
Check: `obj["inputs"]` == the oracle rows for the expected set (sorted by path, `sha256` from the bytes
the test wrote); `obj["input_hash"]` == the oracle digest; `obj["pin"]` == the expected literal, whole
(`expect.pin`, §5); `json.loads(ROW(n)["inputs"])` == the same rows; `status` and `exit` per the checker's
exit alone; sentinel present where the case says the checker ran; for every case that writes a row (48 of
the 55) the `ledger.py gate` oracle row, jsonl and sqlite, minus `id`/`at`, equals the driver's row, and
`obj["resume"]` equals `ledger.py resume` on a copy of `G` over the same set (a fresh `G` answers "no
prior gate" for any set, so little rides on that outside (o), whose sequence carries the resume proof).
B_f (fixture `C-GATE-28`, new file, §5; default flags `--repo G --slug acme --stage spec --input
docs/specs/a.md --pin-input docs/specs/a.md`, setup `{"pinspec": <body name from 0.5>}` writing
`docs/specs/a.md` and `PULL`, checker `OK` unless named; 55 run cases and the (o) sequence; every run
case **today: RED** with `red_reason` "usage refusal: the parser knows no `--pin-input`; stdout 0 bytes,
exit 2", except (j2), (p) and (p2), **today: GREEN** by accident, the same reason, C-GATE-01 (r4), (t)
(after the build, commits `6efa782` (driver) and `c874eac` (workflow), every case GREEN in the round-3
lane file);
the setup verbs beyond `pinspec` (`pinspec_text`: a body written in the case, `$PULLSHA` expands;
`pinspec_latin1`: the same written as latin-1, so U+00FF becomes the one invalid byte 0xFF; `pinspec_b`;
`remove`; the placeholder `$FOLDER`, the basename of `G`) live in the test's `apply_pin_setup` and
`pin_expand` and in each case's `why`, and §5 names only `pinspec`): (a) `PIN_OK` → `inputs` = the rows
for `docs/specs/a.md` and `docs/specs/pulls/a.json`, `input_hash` = the oracle, `pin == {"spec":
"docs/specs/a.md", "path": "docs/specs/pulls/a.json", "added": true, "reason": null}`, `status: pass`,
`exit: 0`, `ROW(1)` equals the `ledger.py gate --stage spec --checker <basename of $PY> --status
pass --input docs/specs/a.md --input docs/specs/pulls/a.json --report '{"ok": true}\n'` oracle row minus
`id`/`at` (the spec's own line). (a2) `--input docs/acme-spec.md --pin-input docs/specs/a.md`, `PIN_OK` →
three inputs (`docs/acme-spec.md`, `docs/specs/a.md`, `docs/specs/pulls/a.json`), `pin.added: true`. (a3)
`--input docs/specs/a.md --input docs/specs/pulls/a.json --pin-input docs/specs/a.md`, `PIN_OK` → the set
of (a), two rows, the same `input_hash` (the same file named twice counts once, R-GATE-10). (a4) `--input
./docs/specs/a.md --pin-input docs//specs/a.md`, `PIN_OK` → the set of (a), `pin.spec ==
"docs/specs/a.md"` (spellings normalize). (a5) `PIN_OK` with `docs/specs/pulls/a.json` replaced by a
symlink to `G/docs/pull-real.json` (inside `R`, holding `PULL`'s bytes) → added under
`docs/specs/pulls/a.json`, its row's `sha256 == PULLSHA` (the link's name, the target's bytes). (a6) the
pin line (`> pull: pulls/a.json sha256:<PULLSHA>`) indented by two spaces → the set and `pin` of (a) (both
regexes take leading white space). (a7) `--input docs/specs/a.md --pin-input $REPO/docs/specs/a.md` (the
absolute spelling of the spec, `$REPO` = `G`), `PIN_OK` → the set and `pin` of (a); `pin.spec ==
"docs/specs/a.md"`, never the flag as typed. (n1) the pin written `./pulls/../pulls//a.json` → the set of
(a), `pin.path == "docs/specs/pulls/a.json"`, the pull row's `sha256 == PULLSHA` (the name normalizes
before it joins the set, R-GATE-10). (n2) the pin written `../../../$FOLDER/docs/specs/pulls/a.json`
(three folders up to the one that holds `G`, then back down into `G` by its own name) → the reading of
(a): `path == "docs/specs/pulls/a.json"`, `added: true`, `reason: null`, never `outside` (0.1 tests the
name after `abspath`, so a name that comes back in lies inside: C-GATE-02 (l), Q10). (b) `PIN_NONE` →
`inputs` = the spec's row alone, `pin == {"spec": "docs/specs/a.md", "path": null, "added": false,
"reason": "unpinned"}`, `status: pass`, `exit: 0` (the spec's second line). (b2) `--input
docs/acme-spec.md --pin-input docs/specs/a.md`, `PIN_NONE` → `inputs` = `docs/acme-spec.md` and
`docs/specs/a.md` (the spec joins the set although no pin is found), `pin.reason == "unpinned"`, `path:
null`, pass. (c) `PIN_TWO` → `reason: "multiple"`, `path: null`, `added: false`, pass. (c2) a candidate
with no hash (`> pull: pulls/a.json`) followed by a well-formed line → `reason: "multiple"`, `path: null`,
pass (the count is of candidates, not of well-formed lines). (d) `PIN_MALFORMED` → `reason: "malformed"`,
`path: null`, pass. (d2) `PIN_ABS` → `reason: "malformed"`, `path: null` (an absolute pin path is
malformed under the checker's rule, never `outside`). (d3) `> pull : pulls/a.json sha256:<PULLSHA>` (a
space before the colon: a candidate, not well-formed) → `malformed`, `path: null`. (d4) the hash written
as 64 uppercase hex digits → `malformed`, `path: null`. (e) `PIN_MISSING` with checker `SENTINEL(G/hit)` →
`reason: "missing"`, `path: "docs/specs/pulls/none.json"`, `added: false`, `inputs` = the spec alone,
`status: pass`, `exit: 0`, `hit` present (the checker ran). (e2) `PIN_OK` with `docs/specs/pulls/a.json`
replaced by a directory → `reason: "missing"`, `path: "docs/specs/pulls/a.json"`, pass. (f) `PIN_OUTSIDE`
(with `tmp_path/outside.json` present) → `reason: "outside"`, `path: "../../../outside.json"` (as the spec
wrote it, Q15), `added: false`, `inputs` = the spec alone, pass, no refusal (the flag's own name was
inside `R`; the pin's is a reading, not a usage error). (f2) `PIN_OK` with `docs/specs/pulls/a.json`
replaced by a symlink to a regular file outside `R` (`$OUTSIDE/outside.json`, holding `PULL`'s bytes) →
`reason: "outside"`, `path: "pulls/a.json"` (as the spec wrote it), `added: false`, `inputs` = the spec
alone, pass, no refusal (the name lies inside `R`, its target does not: 0.1's second test). (g)
`PIN_FENCED` → `reason: "unpinned"`, `path: null` (the only pin line sits inside a fence). (g2) the pin
between two `~~~` lines → `unpinned` (a tilde fence hides it). (g3) a closed fence (a line of three
backticks, `code`, a line of three backticks), then the pin → the set and `pin` of (a) (the second marker
ends the fence). (g4) a fence holding the line `<!--`, then the pin → the set and `pin` of (a) (a `<!--`
inside a fence opens no comment). (g5) a backtick fence closed by a `~~~` line, then the pin → the set and
`pin` of (a) (either marker closes a fence of either kind). (g6) the pin between two fence lines, each
indented four spaces → `unpinned` (a fence marker toggles at any indent). (h) `PIN_COMMENTED2` →
`unpinned` (a comment spanning lines: inert). (h2) `PIN_COMMENTED` → `unpinned` (one line, not inert, but
it starts with `<`, so no candidate). (h3) `see > pull: pulls/a.json sha256:<PULLSHA>` inside a paragraph
→ `unpinned` (a candidate starts its line). (h4) `<!--`, `note`, `-->`, then the pin → the set and `pin`
of (a) (the comment closes). (h5) `<!--`, a line holding a fence marker, `-->`, then the pin → the set and
`pin` of (a) (a fence marker inside a comment toggles nothing). (h6) `> pull: pulls/a.json
sha256:<PULLSHA> <!--`, `note`, `-->` → `unpinned` (the line that opens a comment stays inert). (h7) `<!--
a --> text <!-- b`, the pin, `-->` → `unpinned` (the last `<!--` of a line decides, so the comment stays
open through the pin). (h8) `<!--`, `--> <!-- x`, then the pin → the set and `pin` of (a) (the closing
line opens nothing). (h9) `<!--`, then `--> > pull: pulls/a.json sha256:<PULLSHA>` → `unpinned` (the text
after a `-->` stays inert). (h10) `> pull: pulls/a.json sha256:<PULLSHA> <!-- note -->` → `malformed`,
`path: null` (a complete comment leaves the line live whole: it is a candidate, and the hash is followed
by text). (h11) `<!--`, `note`, a blank line, then the pin → `unpinned` (a comment ends at a `-->` only,
so this one reads to the end of the file, the pin included). (l1) `see` and the pin on one line, joined by
U+2028 → `unpinned` (U+2028 cuts nothing, so the pin does not start its line). (l2) the same with a bare
`\r` between `see` and the pin → `unpinned`. (l3) a BOM before the `>` of a pin on the first line →
`unpinned` (the BOM stays in the text). (l4) the spec written as latin-1, `caf\xff` on a line before the
pin → the set and `pin` of (a) (the invalid byte becomes U+FFFD and hides nothing else). (l5) the spec
written as latin-1, `\xff` directly before the `>` of the pin → `unpinned` (the invalid byte becomes
U+FFFD, and the line no longer starts with `>`). (i) `PIN_DRIFT` → `added: true`, `path:
"docs/specs/pulls/a.json"`, `reason: null`, and the pull file's input row carries `sha256 == PULLSHA` (the
bytes), not the 64 zeros; `status: pass` (drift is the checker's finding). (j) `--pin-input
docs/specs/missing.md` (no such file; `--input docs/acme-spec.md`) → K13 + `error` + `pin`,
`error.startswith("input_missing: ")`, `pin: null`, `exit: 2`, no checker (sentinel absent), no row. (j4)
`--input docs/acme-spec.md --pin-input docs/specs` (a directory), `PIN_OK` → as (j): `input_missing: `,
`pin: null`, exit 2, no checker, no row (the spec must be a regular file, not merely exist). (j3) (j)'s
flags with `.truth/ledger.jsonl` a directory → `input_missing: ` (not `ledger_unwritable`), `pin: null`,
exit 2, no checker, no row (the spec is checked before the ledger probe). (j2) `--pin-input ../outside.md`
(the file one level above `G`) → usage refusal, stdout 0 bytes, `.truth/` absent (C-GATE-01's outside rule
applies to the flag). (k) `PIN_OK` + `BAD1` → `status: fail`, `exit: 1`, `ok: false`, `pin.added: true`,
both rows in `inputs` and in `ROW(1)["inputs"]` (the pin never rescues a failing checker). (k2)
`PIN_MISSING` + `GRUMP` → `status: pass`, `exit: 0` (neither the pin reading nor the output
decides, C-GATE-06). (m) `--input docs/specs/a.md --input docs/specs/b.md --pin-input
docs/specs/a.md --pin-input docs/specs/b.md` with `PIN_OK` and `PINSPEC_B` → four inputs, `pin` = a list
of two objects in argv order (`a.md`'s then `b.md`'s, each `added: true`), `input_hash` = the oracle over
the four. (m2) (m)'s flags with the two `--pin-input` flags reversed (`b.md` first) → the same four inputs
and `input_hash`, `pin` = the list `b.md`'s then `a.md`'s (argv order, not sorted order). (o) resume
identity: `PIN_OK` + `OK` (row 1, pass), the same line again → `skipped: true` (the skip object with
`pin` = the (a) object, C-GATE-04); then `PULL` changed by one byte and the same line → `skipped: false`,
`resume.reason == "inputs changed"`, `resume.changed == ["docs/specs/pulls/a.json"]`, row 2. (p)
`--pin-input docs/specs/a.md` beside `--inspection …` → usage refusal (exit 2, stdout 0 bytes, `.truth/`
absent; a mirror of C-GATE-01 (t)). (p2) `--pin-input docs/specs/a.md` beside `--resume-only` → the same
refusal (a mirror of C-GATE-01 (r4)). (q) `G/.truth/ledger.jsonl` a directory, `PIN_OK` → K13 + `error` +
`pin`, `error.startswith("ledger_unwritable: ")`, `pin` = the (a) object (`added: true`), `inputs` = both
rows, `input_hash` = the oracle (the pin is read with the inputs, before the ledger probe), `exit: 2`, no
checker.
B_o (**today: GREEN**; the one place the two readings are tied together):
`test_C_GATE_28_checker_pin_regex_text_pinned` reads `skills/pipeline/scripts/dashboard_match.py` as text
(never runs it, 0.6) and asserts, from the text and from its `ast`: the two regex literals
`^\s*>\s*pull\s*:` and `^\s*>\s*pull:\s*(\S+)\s+sha256:([0-9a-f]{64})\s*$` verbatim, each the exact
argument of a module-level `re.compile` bound to `PIN_CANDIDATE_RX` (the regex that counts the pins) and
to `PIN_RX` (the regex that reads the one) in that order; the token `isabs` and an `isabs` call; the fence
tuple `("```", "~~~")` verbatim and as a tuple in the code; in `split_lines`, the decode (`utf-8`,
`errors='replace'`) and then the cut on `'\n'` alone; the seven statements that head `scan`'s loop, in
order (the open-comment state, the fence toggle on `lstrip()`, the fenced skip, the `rfind('<!--')`
position, the opener's close test, the opener line's skip, the live line `inert.append(False)`), their
order being the precedence of the inert rules; and in `run` the statement that skips inert lines, the one
that collects the candidates, `m = PIN_RX.match(text)`, the `normpath(join(dirname(spec), …))` join, and
the three tests `not pins`, `len(pins) > 1` and `not m or os.path.isabs(m.group(1))`. A change to any
statement or literal named here turns this test red before the driver's copy of the rule can drift from
it; the rule text in this claim then moves with it. What it does not name stays free to change: the CR
strip after the split (its removal changes no pin reading, since `\s*$` takes a CR, so no run case could
tell it) and the header handling inside `scan`. Its teeth:
`test_C_GATE_28_checker_pin_regex_text_known_bad`, one case per planted change to a copy of the checker's
text: 25 changes it must name (four to the regexes, `isabs` dropped, the `~~~` fence dropped, the two
regexes trading names, and 18 to the line rule: 4 in how the bytes become lines, 9 in `scan`, 5 in `run`)
and 4 cases that must read clean (the unmutated text and three harmless edits: a comment appended, the CR
strip dropped, the header text rewritten). Running the checker on a fixture to compare the two readings is
out of scope (§3: it needs a `Formula:` line and a schema-valid pull record).
Tautology closed: every reason case pins `path`, `added` and `reason` together and lets the checker's exit
decide `status`, so a driver that fails on a bad pin reads red on (b)–(h11) and one that never reads the
pin reads red on (a), (i), (k), (o); (i) tells "the file's bytes" from "the pin's text" (`PULLSHA` against
zeros); (g), (h), (h2) against (a) tell the checker's inert rule from a substring search, and (g2)–(g6),
(h3)–(h11) tell its precedence apart rule by rule (each case is built so that a driver wrong on that one
rule lands on another reason or another set); (l1)–(l5) do the same for how the bytes become lines; (c2)
against (c) tells a count of candidates from a count of well-formed lines; (d2) against (f) tells
`malformed` from `outside`; (f2) against (a5) tells a symlink that stays inside `R` from one that leaves
it (a driver that tests the name alone passes (a5) and fails (f2)); (e2) against (a) tells "regular file"
from "exists"; (n1) and (n2) against (a) tell a normalized name from a joined one; (j), (j3) and (j4)
against (q) fix when `pin` is `null` (the stop came before the spec was read), and (j3) fixes the order of
the two refusals; (a3), (m) and (m2) pull on the set semantics (once, and in argv order, both ways round);
(a4), (a5) and (a7) hold R-GATE-10's names (an absolute spelling names the same file); (k) and (k2) hold
R-GATE-03 under the flag; the known-good C-GATE-12 (j) stops `pin` from appearing without the flag;
`resume_oracle` on a fresh `G` (every case but (o) runs on one) answers "no prior gate" for any set, so
(o) carries the resume proof; the B_o text test ties the rule stated here to the checker's source so a
silent change in either shows.
Review sweep (2026-11-11, with the review above; a scratch copy of a revision-2 driver that never enters
the repo, so the real sweep of §4 still runs once the driver exists): 27 faults planted one at a time,
each in its own copy of that driver, each turning red the case or cases it targets. Symlink half of
`outside` dropped ((f2)). Comment: a `<!--` read before the fence test ((g4)); a fence marker read before
the open-comment state ((h5)); the opener line kept live, or the text before its `<!--` kept ((h6)); the
first `<!--` of a line used, or any `-->` on the opener's own line closing it ((h7)); a closing line that
reopens a comment, or a comment that closes only on a line ending with `-->` ((h8)); the text after a
closing `-->` kept live ((h9)); a complete `<!-- … -->` stripped off the pin line, or any line holding
`<!--` made inert with no comment opened ((h10)); a comment that ends at a blank line ((h11)). Fence: a
fence that only a marker of its own kind closes ((g5)); a marker taken only at column 0, or only at
columns 0 to 3 ((g6)). Bytes: `splitlines()` ((l1), (l2)); a text-mode read ((l2)); a BOM strip ((l3)); a
strict decode ((l4), (l5)); an `errors="ignore"` decode ((l5)). Names: the pinned name joined without
normalizing ((n1), (n2)), kept as the join's text instead of 0.1's canonical `relpath` ((n2) alone, since
(n1)'s name is already normal in that form), or tested outside by its `..` prefix ((n2)); the spec stored
as typed ((a7)); the spec tested for existence only ((j4)); candidates counted by the strict regex first
((c2)). Two faults also turned neighbours red that their change reaches: the one that made every line
holding `<!--` inert, with no comment opened, also turned (h), (h5) and (h7) red beside (h10), and the one
that stored the spec as typed also turned (a4) red beside (a7). The scratch driver itself passes all 86
tests of this lane; each of the 25 named text cases turns the B_o reader red and the 4 clean ones leave it
quiet.
Round 4 (revision 7, R-GATE-12 with R-GATE-05; open-question default J-5): predicate: the pin reasons
number six: `unreadable` joins for a well-formed pin that names a regular file inside the repo whose bytes
the driver cannot read (the read of C-GATE-02's token 2): `pin` reads `{"spec": <rel>, "path": <the
repo-relative name>, "added": false, "reason": "unreadable"}`, the record stays out of `inputs`, and the
checker still runs and decides (the pin neither fails a gate by itself nor rescues one). The pull record
sits in `inputs` exactly when `pin.added` reads `true` (J-5). The first matching row of R-GATE-12 decides,
so the order of the tests belongs to the claim: `outside` (by the name, then by the target a link reaches)
comes before any read, so an outside link whose target cannot be read reads `outside` and its bytes are
never tried; `missing` (no regular file after following links: a name no file answers to, a directory, a
dangling link) comes before `unreadable` (all three fail an open too, and none reads `unreadable`);
`unreadable` judges the bytes the name reaches and never the name or the mode bits (a link inside the repo
to an unreadable file reads `unreadable`, and so does a record at mode 0004, which the mode bits call
readable); a record the driver can read is added (mode 0400; or zero bytes, where there is nothing to read
and the row holds the sha256 of empty bytes). An unreadable `--pin-input` spec, and an unreadable pinned
record that the command line also gives as `--input`, are unreadable inputs and no readings:
`input_unreadable`, `pin: null`, no checker (C-GATE-02 (4i), (4l)).
Violation (round 4): a traceback when the pinned record has no read permission; the record listed in
`inputs` with a made-up hash while `added` reads `false`; the fault reported as `missing`, so the reader
looks for a file that sits right there. The review (2026-11-12) adds: a record tried before the outside
test (an unreadable file behind a link that leaves the repo reads `unreadable`, not `outside`); a link
judged on the link and never on the bytes it reaches (the record is `added`, and the hash then crashes or
lands as empty bytes); readability read off the mode bits or off `os.access` with a write bit (mode 0004
added and then a crash; a read-only record `unreadable`); an existence test that lets a directory or a
dangling link reach the read, or no test (`unreadable` where `missing` belongs); an empty read taken for a
failed read (a zero-byte record `unreadable`); the reading failing the gate or rescuing it (`status` read
from the pin and not from the checker's exit); the record refused as `input_unreadable` with exit 2 (J-5's
default is no); `path` null, or the reason spelled another way.
Check (round 4): (4a) `PIN_OK` with `chmod 000` on `pulls/a.json`, checker `python3 -c pass`, `--force`:
one pass row, `pin.reason == "unreadable"`, `pin.added is False`, `pin.path == "docs/specs/pulls/a.json"`,
`inputs` holds the spec alone (today: **RED**: `PermissionError` traceback, exit 1, stdout empty); the
same record with a checker that exits 1: one `fail` row, exit 1, the reading unchanged (the reading never
rescues a gate; today: **RED**). (4b) J-5, over every pin reading the claim has (`PIN_OK`, unpinned,
multiple, malformed, missing, outside by the name and outside by the target of a link, unreadable):
`(pin.path in [row["path"] for row in inputs]) == pin.added`, and the stored row's `inputs` agree (today:
GREEN for the seven older readings; **RED** for `unreadable`). (4c) known-good: the same record at mode
0400 gives `added: true` (today: GREEN). (4d) a pin that names a directory keeps reason `missing` (today:
GREEN, measured). (4e) a record that is a symlink inside the repo to a file outside it that cannot be read:
reason `outside`, `path` the text as written, nothing joins (today: GREEN: revision 2 applies the outside
tests before it looks at the file). (4f) a record that is a symlink inside the repo to a file with no read
permission: reason `unreadable`, `path` the link's repo-relative name (today: **RED**). (4g) a record at
mode 0004: reason `unreadable` (today: **RED**). (4h) a record that is a dangling symlink (the link
exists, its target does not): reason `missing`, `path` the link's name (today: GREEN: `os.path.isfile`
answers false). (4i) known-good: a record of zero bytes: `added: true`, `reason: null`, the record's row
holds the sha256 of empty bytes, J-5 holds (today: GREEN).
B_f (round 4), `C-GATE-28.unreadable.json`, key `round4_cases` (17 cases): `{"pinspec": "PIN_OK"}` (or the
reading's own body name) plus the case's setup verbs (`{"chmod": [<rel>, <mode>]}`, `{"symlink": [<name>,
<target>]}`, `{"rm": <rel>}`, `{"write": <rel>, "text": ""}`, `write_outside`, `mkdir`) and the expected
`pin` object as a literal (`expect.pin`), beside `expect.record`, the repo-relative name J-5 is tested on
(null where the pin names none: `outside` by the name); the guards the test checks first (`unreadable`,
`readable`, `absent`, `links`, `dirs`) and `teeth`. 5 read RED today ((4a) twice, (4b) `unreadable`, (4f),
(4g)) and 12 read GREEN ((4b) seven times, (4c), (4d), (4e), (4h), (4i)), each RED case against the tree at
`8cde5ea` (the same driver bytes as today's). Mutant M79 (an unreadable record added to `inputs` with the
hash of empty bytes) turns (4a) and (4b) red.
Tautology notes (round 4): each case asserts in the test's own process, before the driver runs, that the
record it plants is what the case calls it (a regular file that cannot be opened for `unreadable`; one that
opens for the known-goods; a directory; a link; a name no file answers to), so a case cannot decay into
another reading (a run as root skips, 0.7); the `pin` object is compared whole with `==`; J-5 runs twice
per case, on `pin.path` and on `expect.record` (the two differ for `outside`, where the text as written
names no repo file). (4e) against (4f): the same kind of unreadable bytes, once behind a link that leaves
the repo and once behind a link inside it, so a driver that tries the bytes first, and one that never
tries them, each read red on one of the two. (4g) against (4c) tells a read from a look at the mode bits
(0004, 0400). (4d) and (4h) against (4a) tell the three names that fail an open (a directory, a dangling
link, a file without read permission): only the last reads `unreadable`. (4i) against (4a) tells an empty
read from a failed one. (4a) runs twice, with a passing and with a failing checker, so a reading that
fails the gate and one that rescues it each read red.
Review sweep (2026-11-12, the sweep of C-GATE-02): five of the 69 faults read clean against the lane as
built, U16b (the record's readability read off the mode bits), U17 (the record's bytes tried before the
outside test), U18 (a link record judged on the link), U19 (a dangling link reaching the read, so it reads
`unreadable`) and U31 (an empty read taken for a failed read); (4g), (4e), (4f), (4h) and (4i) kill them,
and no planted fault survives the lane now.
Still untested (round 4): a record that turns readable or unreadable between two runs (the input set
changes with it, so resume reads `inputs changed`; no case runs that sequence); a record inside a folder
the owner cannot search (`os.path.isfile` answers false, so revision 2 reads `missing`; the spec says
nothing about that case); the dangling link whose target leaves the repo (round 3's list; (4h) runs the
target inside the repo); the checker's own `PULL_MISSING` for an `unreadable` record (out of scope, §3).
Covers: R-GATE-12, R-GATE-10 (the pinned name normalized ((n1), (n2)), an absolute spelling of the spec
(a7), the same file twice, the symlink's name, a symlink that leaves `R` (f2)), R-GATE-09 (the flag the
dashboard line carries), R-GATE-05 (`pin` on the object; `input_missing` before `ledger_unwritable` (j3);
a directory as the spec (j4); round 4: token 2 for an unreadable spec or `--input` record), R-GATE-03
((k), (k2)), R-GATE-02 ((o)), R-GATE-12 round 4 (the rows `outside`, `missing`, `unreadable` and `added` in
the order of the table, J-5).

#### C-GATE-29 · The record and the index must be in step, or the run refuses with `ledger_stale` and changes nothing
New in round 4 (revision 7, R-GATE-13, with R-GATE-05 token 6 and R-GATE-02; open-question defaults N-3,
N-4, J-8 and J-9). Revision 2 let a driver resume from an index that the committed record did not back: a
fresh clone answered `skip: false` and re-ran every gate, and the next row took an id the record already
held.
Definitions: the **replay** reads the lines of `R/.truth/ledger.jsonl` in file order and skips blank ones;
a line whose `op` is a row kind (`artifact`, `gate`, `link`, `item`, `signoff`) becomes one row of that
kind with its other keys as columns; an `item_close` line sets `status` to `closed` and `closed_by` on the
`item` row of its `id` when the replay holds that row by then. **In step** = every kind holds the same ids
on both sides, and under each id every column of the index's row equals what `ledger.py rebuild` stores
for the replayed row (a number under a text column as its text; a column the line lacks as null; `at` not
compared for a line whose `at` is missing or falsy). A missing record counts as no lines, a missing index
or table as no rows.
Predicate: in every mode, after the token-5 probe and before resume, before any checker and before any
row, the driver compares the two stores and refuses with an error object whose `error` starts
`ledger_stale: ` in three cases; the first that holds, in this order, gives the detail. (1) The record
cannot be replayed: a line that is no JSON object, holds no integer `id`, or names an `op` that is neither
a row kind nor `item_close`; a row-kind line with a key that is no column of its kind, or with a list or
an object as a value; an `item_close` line without `closed_by`; one id twice within a row kind; and by the
N-3 default a line with no `op`, an `item_close` with a list or object value, bytes that do not decode as
strict UTF-8, and a non-empty record whose last byte differs from a newline. The detail reads
`unreplayable line <n>: <why>` for the first faulty line in file order (`<n>` counts from 1, blank lines
included), or `duplicate <kind> id <n> at line <m>` at an id's second line (N-4), or `no final newline
after line <n>` (J-8); the first two hold no `rebuild`, and the third names appending a newline. (2) The
index file holds no readable database: the detail names `ledger.db` and `rebuild`. (3) The stores are not
in step: the detail names `rebuild`; when the record is missing beside an index that holds rows, it names
`ledger.jsonl` and holds no `rebuild` (N-3, J-9). Each refusal ends in exit 2, key set `KS`, `status`,
`row_id`, `checker`, `resume` and `report_bytes` null, `inputs` and `input_hash` filled, no checker
started, no row, and `TRUTHSNAP` equal: neither store changes and no index is created. `--force` does not
pass the comparison. Two stores in step never refuse.
Scope: checker, inspection and resume-only mode; ledgers written by the driver, by `ledger.py`, or edited
by the test. The driver never rebuilds on its own. Evidence: E1 + E3 + E2 (both stores, byte for byte, and
the listing of `.truth/`).
Violation: a fresh clone re-runs a passed gate and appends `id: 1` beside the record's own `id: 1`; an
index left by another branch answers `skip: true` for bytes the record never passed; a status edited in
the record goes unseen; the driver "repairs" by rebuilding and so hides the drift; the detail tells the
reader to run `rebuild` on a record that `rebuild` cannot read.
Check (each case starts from `PASSROW(G)` unless it says otherwise and runs the same stage on the same
bytes with a checker that would write a sentinel; "stale" = `error` starts `ledger_stale`, exit 2, no
sentinel, `TRUTHSNAP` equal): (a) `ledger.db` deleted (a fresh clone): stale, the detail holds `rebuild`,
and no `ledger.db` exists afterwards (today: **RED**: a second row with id 1 lands). (b) then `ledger.py
--repo G rebuild` and the same run: `skipped: true`, and no two gate lines of the record share an id. (c)
a gate line appended to the record alone (a valid line with the next id): stale, names `rebuild` (today:
**RED**: ignored). (d) the index a row ahead: one row inserted into the index's `gate` table by the test:
stale (today: **RED**, derived). (d2) record deleted, index holding the row: stale, the detail holds
`ledger.jsonl` and no `rebuild` (today: **RED**: the run skips). (e) unreplayable lines, each appended
alone as line 2 with a final newline: `not json`; `[1]`; `"x"`; `{"op":`; `{"op": "gate"}` (no `id`); a
gate line with `"id": "2"`; one with `"id": 2.5`; `{"op": "gatex", "id": 2}`; a full gate line with one
more key `"bogus": 1`; a full gate line whose `report` holds a list; `{"op": "item_close", "id": 1}`; and
by N-3 `{"id": 2}` (no `op`), `{"op": "item_close", "id": 1, "closed_by": []}`, and the two bytes
`\xff\xfe`: each stale, the detail starts `unreplayable line 2: ` and holds no `rebuild` (today: **RED**:
a row lands or the run skips). One more case (`e15_gate_id_true`) edits the record's own line 1 in place, its
`"id"` set to the JSON boolean `true`, the index still holding gate id 1: stale, the detail starts
`unreplayable line 1: ` and holds no `rebuild` (today: **RED**: exit 0 and `skipped: true`). A boolean is no
integer in JSON, the words of R-GATE-13 ("holds no integer `id`") read as JSON-typed, and the case follows
them, although Python's `isinstance(True, int)` says yes and `ledger.py rebuild` binds `true` as 1; a spec
owner who reads "integer" the Python way drops this case and the fault `bool_id` below. (f) the half line
`{"op":` appended with no final newline: the detail starts `unreplayable line 2` (the spec's own Pass/fail
line; the earlier fault wins over the missing newline). (g) duplicate: the record's gate line written twice:
the detail starts `duplicate gate id 1` and ends ` at line 2` (N-4), no `rebuild` (today: **RED**: skips). (g2)
the same id in two kinds (an `artifact` line with id 1 beside the gate line with id 1, the index rebuilt): in
step, no refusal (known-good). (h) `ledger.db` overwritten with the text `not a database`: stale, the detail
holds `ledger.db` and `rebuild` (today: **RED**: `ledger_unwritable`). (i) not in step by one column, same ids:
the gate line's `"status"` changed from `pass` to `fail` in the record (today: **RED**: skips); the index
row's `status` set to `fail` by the test (today: **RED**: a new row lands); the index row's `report`
changed by one character; the index row's `at` changed while the line holds an `at`: each stale, names
`rebuild`. (i2) the other kinds: a ledger that also holds one `artifact`, one `link` and one `signoff` row
in both stores, each made through `ledger.py`; the test changes one column of one index row per kind in
turn (`artifact.sha256`, `link.pin`, `signoff.verdict`): each stale, names `rebuild` (today: **RED**,
derived; teeth: M66). (j) `item_close`: a ledger with one open item in both stores; an `item_close` line
appended to the record alone: stale; the index's item row closed by the test alone: stale. (k) order of
the three cases: an unreplayable line 2 beside a `ledger.db` that holds text gives the `unreplayable line
2` detail; a `ledger.db` that holds text beside a record with one more valid line gives the detail that
names `ledger.db`. (l) J-8: the record's final newline removed: the detail starts `no final newline after
line 1` and holds `append` and no `rebuild` (wording: Q34) (today: **RED**: skips). (m) blank lines: two
blank lines appended after the record's line: in step, `skipped: true` (today: GREEN, pin); a blank line
placed ahead of an appended `not json`: the detail names `unreplayable line 3` (blank lines count). (n)
`at`: a hand-written record line with no `at` (and one with `"at": null`, one with `"at": ""`, one with `"at":
0`: the spec names null, "" and 0), then `ledger.py rebuild`: in step, the run answers without refusal
(known-good; teeth: M65b, and review fault `at_none_only`, an `at` comparison skipped for a missing or null
`at` alone). In the last two the test plants the difference first: the index row's `at` differs from the line's
`""` or 0 (rebuild stamps a clock of its own for a falsy `at`), so a driver that compared `at` for them would
refuse. (o) a number under a text column: a hand-written gate line whose `model` holds the number `5`, then
`ledger.py rebuild`: in step (known-good).
(p) every mode: case (a) run as `--resume-only` (C-GATE-27 (4b)), as `INSPECT` with a fresh probe taken
before the delete, and in checker mode with `--force`: stale each time (today: **RED**). (q) empty sides:
no `.truth/` at all, an empty `.truth/`, and an empty record beside no index: each in step, the checker
runs and a row lands (GREEN, pins).
B_f: `fixtures/known-bad/C-GATE-29.json`, cases keyed as above. Setup verbs: `{"passrow": true}`, `{"rm":
".truth/ledger.db"}`, `{"append_bytes": [<file>, <JSON-escaped text or hex>]}`, `{"truncate_last_newline":
<file>}`, `{"db_exec": <one SQL statement the test runs on the fixture's index>}`, `{"db_text": "not a
database"}`, `{"ledger_rebuild": true}`, `{"ledger_cli": [<ledger.py arguments>]}`. Each case names its
expected detail prefix, the words the detail must hold and must not hold, and `today`. Two record verbs
belong to this fixture: `{"record_copy_line": {"line": N, "set": {...}, "drop": [...]}}` (line N of the record
parsed, keys dropped and set, appended as one sorted-key line) and `{"record_edit_line": {...}}` (the same,
line N rewritten in place); `{"probe": true}`, `{"mkdir": <dir>}` and `{"touch": <file>}` complete the verbs.
`planted` names the state the test reads back from both stores before the run (record lines, ids and ops,
index ids and values, `record_holds` for bytes the record must hold, `differs` for an index column that must
differ from the record's value, absence of either store). Every RED case reads red against the tree at
`8cde5ea` (the driver file is the same at the review base).
Tautology closed: each stale case asserts the planted state before the run (the test reads both stores
itself), so a setup that failed cannot pass as "no refusal needed"; where a case turns on a JSON type
(`"id": true`, `"at": ""`, `"at": 0`) `planted.record_holds` reads the record's bytes, because a parsed `true`
equals `1` and a read-back by `==` cannot tell them apart; the known-good cases (b), (g2), (m),
(n), (o), (q) keep a driver that refuses whenever `.truth/` exists from passing; (d), (i) and (i2) plant
the difference in the index with the test's own `sqlite3` call, never through `ledger.py`, so the oracle
shares no code with the driver; `TRUTHSNAP` compares inode and `st_mtime_ns`, so a rebuild that restores
equal bytes reads red; the detail asserts use `startswith` on the spec's own words and a plain substring
for `rebuild`, never a full-text match on free text.
Review (2026-11-12, tests of the stores lane, `test_gate_phase_r4_stores.py`). Measured after the review fixes,
against the driver of the review base (`84ae1ad`, revision 2): the lane's 141 cases read 47 red and 94 green
(the 47: 38 cases of this fixture, the spec's pass/fail sequence, the (4a) case of C-GATE-15 and the seven
round-4 cases of C-GATE-21; each fixture case reads the colour its `today` names). On a revision-7 stand-in
built in a scratch folder (the replay in plain Python with constant `SELECT`s, one shape the C-GATE-15
rules admit) all 141 read green, and 26 one-fault copies of it each turn at least one case red. Nine of the
faults come from the shared sweep, in the order M62 (`--force` skips the comparison), M63 (checker mode
alone), M64 (rebuild and go on), M65 (ids alone), M65b (`at` compared for a line with none), M66 (the `gate`
kind alone), M67 (blank lines out of the count), M72 (a stray empty `ledger.db`) and M73 (every detail names
`rebuild`). Seventeen are review faults: the `at` skip limited to a missing or null `at` (`at_none_only`: the
`""` and 0 cases of (n), nothing else); a blank line read as unreplayable (`blank_unreplayable`: both (m)
cases); a JSON boolean taken for an integer id (`bool_id`: `e15` alone); one id in two kinds read as a
duplicate (`dup_across_kinds`: (g2), (i2) and (j), eight cases); an `item_close` line left unread
(`item_close_ignored`: two (j) cases); only the `gate` and `item` kinds replayed (`kinds_gate_item_only`: (g2)
and (i2), five cases); a number compared against a text column without the column's affinity (`no_affinity`:
(o)); five refusals of a state that stands in step: an index file newer than the record (`refuse_db_newer`:
nine cases, among them (b), (g2), (n) and (o), since a rebuilt index sits newer than its record), an empty
record beside no index, an empty `.truth/` and a record missing beside an index with no rows (each caught by
its own (q) case alone), and a repo with no `.truth/` at all (`refuse_no_truth`: 57 cases, since every PASSROW
starts on such a repo); and five faults of C-GATE-21's (4c) cases, listed in its section. Eleven more faults
of the lane's static walk sit under C-GATE-08 and C-GATE-15. No survivor.
One case reads red today for another reason first: `p_inspection` dies at its PROBE step, since the
resume-only object of revision 2 holds no `input_stamp` and the driver knows neither `--expect-*` flag
(C-GATE-30; its `red_reason` says so). It tells the store comparison apart only once C-GATE-30 stands; on
the stand-in, M63 turns it red, with `p_resume_only`.
Open for the spec owner, as round 4 left it and as round 5 closes it: (1) whether a boolean `id` counts as an
integer: settled by owner ruling D17 and revision 9, a boolean is no number and the line cannot be replayed
(`e15` and the fault `bool_id` stay; C-GATE-29 (5a), (5b)). (2) An `id` beyond the signed 64-bit range
(`9223372036854775808`), on which `ledger.py rebuild` raises `OverflowError`: the spec's open question now
carries a default, an unreplayable line, and the claims follow it (C-GATE-29 (5c), Q45).
Round 5 (revision 9, R-GATE-13; owner ruling D17, with the spec's default on number shapes): the first of the
two readings this claim left open is now a rule, and the second has a default.
Predicate (round 5): a record line whose `id` is of any JSON type but number cannot be replayed: `true`,
`false`, a string, `null`, a list, an object. No such line ever matches an index row; a boolean never counts
as 1 or 0 (D17; the ninth inspection's wording default for M-3 reads "through an `id` that is no number",
Q38). By the spec's own default (its open question; Q45) a number that is no integer in the signed 64-bit
range refuses the same way: `1.0`, `1e0`, `9223372036854775808`. The refusal is the round-4 one: `error`
starts `ledger_stale: unreplayable line <n>: `, the detail holds no `rebuild`, exit 2, no checker run, no new
line, `TRUTHSNAP` equal.
Violation (round 5): Python reads `True == 1`, so a line with `"id": true` matches index row 1, the two stores
read "in step", and a hand-edited record keeps resuming gates.
Check (round 5; `fixtures/known-bad/C-GATE-29.r5.json`; each case starts from one `PASSROW`, rewrites the `id` value
of record line 1 and leaves every other byte, then runs the same stage and bytes with a checker that would write a
sentinel). (5a) `id` set to `true` (the round-4 case `e15`), `false`, `"1"`, `null`, `[1]` and `{"n": 1}`: the refusal
of the predicate with `<n>` = 1; no sentinel. today: **RED** (measured: exit 0, `skipped: true`, no `error` key, no
sentinel, since revision 2 never reads the record). (5b) the same after `ledger.py rebuild` exited 0 on the edited
record (`true`, `false`, `"1"`, `null`): still the refusal. today: **RED** (measured: `rebuild` exits 0 on all four
and revision 2 answers `skipped: true`, exit 0). (5c) the default cases: `1.0`, `1e0`, `9223372036854775808`: the same
refusal. today: **RED** (measured for all three: exit 0, `skipped: true`, no `error` key, no sentinel; `rebuild`
itself exits 1 on the third, so that case plants the record alone). (5d) known-good: the untouched record skips, and
so does the record after the test's own rewrite step put the original value `1` back, so the rewrite itself causes no
refusal. today: **GREEN** (measured: both skip). (5e) the three probes of (5a) for `true`, `"1"` and `null` again in
resume-only mode on `STAGE_I` behind an `inspect_passrow`: the same refusal, no answer. today: **RED** (measured: the
setup's `PROBE` reads a `--resume-only` answer with no `input_stamp`,
`the resume answer carries no input_stamp (R-GATE-02, revision 7)`, so no `INSPECT` line gets built and no case
reaches its record edit; the revision-2 parser would also refuse the two `--expect-*` flags, a usage refusal that no
run reaches).
B_f (round 5), `C-GATE-29.r5.json`, key `round5_cases`: per case `id_json` (the replacement text, verbatim
JSON), `rebuild_first`, the mode, the expected prefix, `detail_lacks`, `today` and `red_reason`.
Tautology notes (round 5): the test asserts the rewritten line still parses as JSON and differs from the
original in the `id` value alone; (5d) keeps a driver that refuses every record from passing; (5b) asserts
`rebuild`'s exit code before the driver runs.
Mutation proof (round 5): M107 (`int(id)` coercion) → (5a) `"1"`, `true`; (5c) `1.0`. M108 (a line with a
`null` id skipped as blank) → (5a) `null`. M109 (whole floats accepted) → (5c) `1.0`, `1e0`. M110 (no range
test) → (5c), the third case. The round-4 lane fault `bool_id` reads red on (5a) `true` and `false`.
Round 5 review (2026-11-12, fault lane; `fixtures/known-bad/C-GATE-29.fault.json`, thirteen cases in the round-4 case
shape, read by `stores.run_case`). Predicate (review): the id rule is a total test on a record line. An `id` that is an
integer in the signed 64-bit range passes and nothing else does, on a line of any of the six ops `ledger.py` writes
(`gate`, `artifact`, `link`, `signoff`, `item`, `item_close`), at any line number, whatever other fault the record
holds. A negative id and zero are integers. The detail names the first fault in file order, and `<n>` counts the
lines from 1, blank lines included. Violation (review): a build whose id test has no lower bound, an edge off by one,
a refusal of negative ids or of zero, a test on gate lines alone or on the first line alone, a `<n>` that leaves
blank lines out, or a pass of its own that outranks an earlier fault. Sixteen such faults read green on all twenty-one
cases of (5a) to (5e) (measured, 2026-11-12: `X-nolow`, `X-lowoff`, `X-highoff`, `X-negzero`, `X-posonly`,
`X-gateonly`, `X-line1only`, `X-skip-artifact`, `X-skip-link`, `X-skip-signoff`, `X-skip-item`, `X-skip-item_close`,
`X-n0id`, `X-twopass`, `X-idfirst`, `X-lastfault`), since those cases hold the upper edge (2**63) and the
non-number shapes on gate line 1 and nothing else.
Check (review; each case starts from one `PASSROW`, rewrites the `id` value of one record line, leaves every other
byte, then runs the same stage and bytes with a checker that would write a sentinel; a refusal is the round-4 one:
`ledger_stale: unreplayable line <n>: `, no `rebuild` in the detail, exit 2, key set, no checker run, no new line,
`TRUTHSNAP` equal; a pin is a skip equal to `ledger.py`'s own `resume` answer on a copy). (5f) the range edges: `id`
one below the floor, `-9223372036854775809`: the refusal with `<n>` = 1 (`ledger.py rebuild` exits 1 on it, so the
case plants the record alone, as (5c) does for the upper edge). today: **RED** (measured: exit 0, `skipped: true`, no
`error` key, no checker run). Four pins, each set after `ledger.py rebuild` exited 0 on the edited record so the index
holds the same id: `9223372036854775807`, `-9223372036854775808`, `-1` and `0` skip. today: **GREEN** (measured:
revision 2 never reads the record, so a record and an index in step skip). (5g) every op: line 2 of op `artifact`
with `"id": true`, `link` with `"id": "1"`, `signoff` with `"id": null`, `item` with `"id": false`, and line 3 of op
`item_close` with `"id": "1"`: the refusal with `<n>` the line's own number (2, 2, 2, 2, 3). today: **RED** (measured:
`skipped: true` for the `artifact`, `link`, `signoff` and `item_close` cases; the open item of the `item` case blocks
the skip, so that run re-checks, appends row 2 and leaves the sentinel). (5h) the line number and the fault order: a
blank line 2 before an id fault on line 3 gives `<n>` = 3; an id fault on line 2 before a line that is no JSON on
line 3 gives `<n>` = 2; a line that is no JSON on line 2 before an id fault on line 3 gives `<n>` = 2. today: **RED**
(measured: `skipped: true`).
B_f (review), `C-GATE-29.fault.json`: per case `setup` (the verbs of the round-4 stores lane, among them
`record_edit_line` and `record_copy_line`), `planted` (the record's line count and ops, the text it holds, the gate
ids of the index), `expect` (the refusal, or a skip), `today`, `why` and, for a RED case, `red_reason`; the map
`teeth` (per case, the planted faults that turn it red on a stand-in for the revision-9 driver, at least one per
case), `today_teeth` (per GREEN pin, the fault planted in a copy of today's driver) and `faults` (each planted fault
in words; the test refuses a fixture whose `teeth` name a fault `faults` leaves out, or whose GREEN pin names no
`today_teeth`).
Tautology notes (review): each case reads the planted record back before the run (the id text, the ops, the line
count, the ids of the index), so a setup step that did nothing cannot turn a case green. The pins answer the opposite
risk twice: a build that refuses part of the integer range reads red on them (`X-highoff`, `X-lowoff`, `X-negzero`,
`X-posonly`), and so does a copy of today's driver with a lazy fix that refuses every record (LF-29b). The self-check
`test_C_GATE_29_r5_review_the_record_edit_moves_the_id_value_alone` (GREEN today, reads no driver) proves, on the six
lines `ledger.py` writes, that the edit step changes the JSON text of the `id` and no other byte, for each of the nine
values the cases plant (keyed on the JSON text, so `false` and `0` stay two values). Accepted: an `id` of `NaN` or
`Infinity` (Python's reader takes them as floats, strict JSON does not): the refusal prefix is the same whichever way
a build reads them, but the fixture would hold a token no strict JSON reader takes, so no case plants them.
Mutation proof (review; measured 2026-11-12 on a scratch stand-in for the revision-9 driver, one fault per copy, the
real script untouched; the stand-in reads the thirteen cases and the self-check green): `X-nolow` (no lower bound) →
`fl1`. `X-highoff` (upper bound off by one) → `fb1`. `X-lowoff` (lower bound off by one) → `fb2`. `X-negzero`
(negative ids refused) → `fb2`, `fb3`. `X-posonly` (zero and negative ids refused) → `fb2`, `fb3`, `fb4`.
`X-gateonly` (the id test on gate lines alone) → `fk1` to `fk5`. `X-line1only` (the id test on line 1 alone) → `fk1`
to `fk5`, `fn1`, `fn2`. `X-skip-<op>` (the id test skips one op) → that op's `fk` case alone, for each of `artifact`,
`link`, `signoff`, `item` and `item_close`. `X-n0id` (`<n>` leaves blank lines out) → `fn1`. `X-twopass` (the line
shape over the whole file first, the ids after) → `fn2`. `X-idfirst` (the ids first, the line shape after) → `fn3`.
`X-lastfault` (the last fault in file order reported) → `fn2`, `fn3`. LF-29b (a copy of today's driver that answers
`ledger_stale: planted` whenever the record exists) → all thirteen cases, so the four pins have teeth. No survivor of
the sixteen. Against today's driver the review reads nine red (`fl1`, `fk1` to `fk5`, `fn1` to `fn3`) and five green
(`fb1` to `fb4` and the self-check).
Covers: R-GATE-13, R-GATE-05 (token 6), R-GATE-02 (no skip from an index the record does not back),
R-GATE-06, R-GATE-08.

#### C-GATE-30 · `input_stamp` names the inputs' change times, and an inspection row lands only on the probe's bytes and stamp
New in round 4 (revision 7, R-GATE-02 with R-GATE-01 and R-GATE-05 token 7; B-1, J-1). Revision 2 recorded
an inspection verdict over whatever bytes sat on disk at the row call, so an input edited while the
inspector read it, or edited and restored, carried a verdict nobody gave it.
Predicate: every resume-only and inspection object carries `input_stamp`: the sha256 hex of, for each
entry of `inputs` in order, the decimal `st_ctime_ns` of the input's own name (`os.lstat`), a newline, the
decimal `st_ctime_ns` of the file the name reaches (`os.stat`), a newline (`STAMP`, 0.7); `null` exactly
when `input_hash` reads `null`. Inspection mode compares the inputs on disk with `--expect-input-hash` and
`--expect-input-stamp`: when the hash or the stamp differs, the run ends as an error object whose `error`
starts `inputs_changed`, exit 2, no row, `TRUTHSNAP` equal, key set K13 + `error` + `input_stamp`, and the
object's `input_hash` and `input_stamp` hold the values found on disk, never the values sent. Equal bytes
do not excuse a moved stamp. When both match, the row lands (C-GATE-16). The probe sits at place 7: after
tokens 1 to 6.
Scope: inspection and resume-only mode on a POSIX file system that keeps nanosecond change times; a case
skips, and never passes, when the test's own `os.stat` shows that its planted change did not move
`st_ctime_ns`. What a change time cannot show (a folder above an input swapped and swapped back, a clock
set back) stays out (section 2, residual). Evidence: E1 + E3 + E2.
Violation: the spec gains one byte after the probe and the inspection row still lands, so resume later
answers `skip: true` for bytes the inspector never read; the file is overwritten and restored during the
read and the row lands; the driver prints the stamp it was sent, so the caller cannot see a difference; a
stamp built from `st_mtime_ns`, which a restore with `os.utime` sets back.
Check (each case starts with a `PROBE` giving `h` and `s`, two inputs, a fresh repo; 21 cases in all,
held in `fixtures/known-bad/C-GATE-30.json`): (a) known-good: `INSPECT` with `h` and `s` at once records
one row; the object's `input_stamp == s == STAMP` (today: **RED**: the flags are unknown). (b) B-1: one
byte appended to the spec after the probe: `inputs_changed`; `input_hash` equals the test's own digest
of the new bytes and differs from `h`; no row; a new `--resume-only` answers `skipped: false`. (c) J-1:
the spec's bytes written out and written back unchanged (`open(…, "wb")` with the same bytes):
`inputs_changed`, `input_hash == h`, `input_stamp != s`. (c2) the spec copied out of the repo and copied
back with `shutil.copy2` (the modification time travels along, as with `cp -p`; the same two facts as
(d) in another spelling, Q19): the same answer as (c), and the case checks in its own process that the
modification time held and the change time moved. (d) the same as (c), followed by `os.utime` that
restores the old `st_atime_ns` and `st_mtime_ns`: `inputs_changed` (teeth against a stamp built from the
modification time, M68). (e) `os.chmod` of an input to the mode it already has: bytes and modification
time equal, change time moved: `inputs_changed`. (f) after a fresh probe: `--expect-input-hash HASH0`
with the right stamp gives `inputs_changed`, and (f2) the right hash with `--expect-input-stamp HASH0`
gives `inputs_changed`; in both the object's `input_hash` and `input_stamp` equal the fresh probe's
values (teeth: M70). (g) a symlink input: the link removed and made again with the same target after the
probe (the target untouched: the change time `os.stat` reads through the link holds, the one `os.lstat`
reads moves): `inputs_changed` (the `lstat` half; teeth: M69); (g2) the target given `os.chmod` to its
own mode, the link untouched (`os.lstat` holds, `os.stat` moves): `inputs_changed` (the `stat` half).
(h) order of entries: the probe given the two `--input` flags in one order and the row call in the
other: the row lands and `input_stamp == STAMP` over `inputs` as printed (sorted names); (h2) the mirror
(the probe in reverse order, the row call in the sorted one, a `fail` verdict, exit 1). (i) `null`
together: a resume-only run with a missing input prints `inputs: []`, `input_hash: null` and
`input_stamp: null`; (i2) the same in inspection mode with `HASH0` sent for both expect flags: token 1
prints both `null`, never the values sent, and `.truth/` stays absent. (j) order of tokens, each beside
a spec changed after the probe: equal model names give `same_model`; (j2) a missing report gives
`report_unreadable`; (j3) a deleted `ledger.db` on a ledger with a row gives `ledger_stale` (C-GATE-13
(4c); no index afterwards); (j4) a record that is a folder (`ledger.jsonl` made a directory) gives
`ledger_unwritable`; and (j5), with the spec at mode 000 in place of the change, `input_unreadable`
(skipped as root; hash and stamp read `null`). In (j) to (j4) the object holds the values found on disk,
never the values sent. Each of tokens 1 to 6 sits over token 7: (i2) token 1, (j5) token 2, (j) token 3,
(j2) token 4, (j4) token 5, (j3) token 6. (k) the second `--input` (`docs/acme-design.md`, the first
name in sorted order) written back with the same bytes, the first (`docs/acme-spec.md`) untouched, its
change time held: `inputs_changed` (every entry counts); (k2) one byte appended to the second `--input`.
Today: every case **RED** (the key and the two flags do not exist): all 21 measured on the revision-2
driver, none derived.
B_f: `fixtures/known-bad/C-GATE-30.json` (key `round4_cases`; each case carries `today`, `why` and for
RED a `red_reason`, section 5): per case the setup before the probe (`pre`: `{"symlink": <rel>,
"target": <name>}`, `{"passrow": true}`), the inputs (`inputs`, and `probe_inputs` where the probe takes
another order; `mode: "resume-only"` and `probe: false` where the case needs them), the row call (`row`:
the two model names, the status, the report as `verdict` or `missing` with its body, and the values sent
for `--expect-input-hash` and `--expect-input-stamp`, the probe's or `HASH0`), the action between probe
and row call as verbs in `between` (`{"append_byte": <rel>}`, `{"rewrite_same": <rel>}`,
`{"copy_out_and_back": <rel>}`, `{"utime_restore": <rel>}`, `{"chmod_same": <rel>}`, `{"chmod": [<rel>,
<octal>]}`, `{"relink": <rel>}`, `{"rm": <rel>}`, `{"mkdir": <rel>}`), the change times the test reads
right after the action (`ctime_moves`, `ctime_holds`, `mtime_holds`: a case whose planted change did not
do what it names SKIPS and never passes; `skip_if_root` skips a mode-000 case as root), the expected
outcome and which of `input_hash` and `input_stamp` must differ from the probe's (`hash_vs_probe`,
`stamp_vs_probe`: a case that names a hashed answer carries both). Mutants in section 2: M68
(modification time), M69 (`os.stat` twice, no `lstat`), M70 (the error object echoes the values sent),
M70b (the stamp without the final newline or with one value per entry: (a) reads red against the
oracle), M70c (only `--expect-input-hash` compared).
Tautology closed: `STAMP` is computed by the test from `os.lstat` and `os.stat`, never read back from a
second driver run; each change case asserts in the test's own process that `st_ctime_ns` moved (else it
skips), so a coarse clock cannot turn a real fault green or a correct driver red; (a) keeps a driver
that refuses every row call from passing; (b) and (f) keep a driver that compares nothing from passing;
(f) also keeps one that compares the stamp alone, and (f2) and (c) keep one that compares the hash alone
from passing; (c) with (k) keeps a stamp over one entry alone from passing, whichever entry it takes;
(k2) is (k) again with a change in bytes.
Round 4 review (stamp lane): the test pins the count of 21 (an emptied list would SKIP every case, never
fail). Every case that names a hashed answer, a row or a refusal after the hash, pins `input_hash` and
`input_stamp` twice: against the test's own digest and `STAMP` of the disk after the run, and against
the probe's values as the case says (equal or different), so a driver that echoes the values sent (M70),
or fills the pair with `null` on tokens 3 to 7, reads red. Two self-checks sit beside the cases and read
GREEN today because they run no driver: the oracle self-check proves that each planted change moves
`STAMP`, that the stamps the cases name as faults (built from modification times, from `os.stat` twice,
from `os.lstat` twice) stay equal where the case needs them to, and that a stamp text without the final
newline, with one value per entry, or with the two values of an entry run together, differs from `STAMP`
itself; the helper self-check proves that the key-set check and `TRUTHSNAP` can say no.
Round 5 (revision 9, R-GATE-02; K-1, K-6, L-6): the predicate stands. The spec's Pass/fail line now names real
steps for the two cases a modification time cannot show, and those steps become cases. The order of the reads
inside the pass binds nothing: the claim stays "an inspection row lands only when hash and stamp both equal
the probe's", and no case depends on which the driver reads first (L-6; the ninth inspection's default for
M-4, Q39). Each `INSPECT` below carries a stating report, since token 4 would fire ahead of token 7 (C-GATE-16
(5n)).
Check (round 5; `fixtures/known-bad/C-GATE-30.resume.r5.json`; every `cp` and `ln` step runs as a real
subprocess).
(5a) K-1, the copy: `PROBE`; `cp -p` the spec to a file outside the repository, then `cp -p` that file back
over the spec; `INSPECT … pass` with the probe's two values: `error` starts `inputs_changed`, `input_hash`
equals the probe's, exit 2, no new line. Before the driver runs the test asserts the spec's bytes and
modification time read equal and `STAMP` differs from the probe's `input_stamp`; when the stamp did not move
it waits a moment and plants again, and it fails, never passes, on a stamp that will not move. (5b) K-1, the
link: two design files with different bytes in `docs/`, a third name there a symbolic link to the first;
`PROBE` with the spec and the link; remove the link, make it to the second file, remove it, make it to the
first; `INSPECT … pass` with the probe's two values: `inputs_changed`, `input_hash` equals the probe's, exit
2, no new line. (5c) K-1, the target: `PROBE` again; `cp -p` the first design file out and back over itself,
the link untouched; `INSPECT … pass` with this probe's two values: `inputs_changed`, `input_hash` equals this
probe's, exit 2, no new line. (5d) known-good: after each of the three refusals a fresh `PROBE` and `INSPECT`
with its values land a row, so the refusal came from the stamp and not from the setup. today: **RED** for all
(derived: revision 2 prints no `input_stamp` and refuses the six-flag line).
B_f (round 5), `C-GATE-30.resume.r5.json`, key `round5_cases` (3 cases, (5a) to (5c); the step (5d) closes each
of them): per case the inputs, the steps before and between (`pre`, `between`), what the test asserts to hold
and to move before the run (`bytes_and_mtime_hold`, `link_text_holds`, `halves_hold`, `halves_move`), the
expected refusal, the closing step (`then`), `teeth` (the mutants of section 2 that turn it red), `today` and
`red_reason`.
Tautology notes (round 5): (5a) to (5c) assert `input_hash` unchanged, so the hash alone could not have
refused; the lstat half moves in (5b) alone and the stat half in (5c) alone, which the test asserts on the two
halves of `STAMP` before the run.
Mutation proof (round 5): M68 (round 4, the stamp built from `st_mtime_ns`) turns (5a) and (5c) red, since
`cp -p` keeps the modification time. M69 (round 4, `os.stat` for both halves) and M99 (`os.lstat` for both
halves of the stamp) turn (5b) and (5c) red: both cases hold a link among the inputs, so the probe's
`input_stamp` already differs from the test's own `STAMP`. M70c (round 4, the hash compared alone) turns (5a)
to (5c) red, since the row lands. A driver that compares the stamp alone reads green on these three cases by
design, since the hash holds in each; the locked round-4 case (f), `f_hash0_beside_the_right_stamp`, keeps it
from passing.
Covers: R-GATE-02 (the stamp rule, B-1, J-1), R-GATE-01 (the two `--expect-*` flags), R-GATE-05 (token 7,
`input_stamp`).

#### C-GATE-31 · A fault no token names ends as an `internal_error` object, never as a traceback
New in round 4 (revision 7, R-GATE-05 token 8; F-6, D12, G-3). At revision 2 a fault inside the append
left an empty stdout and exit 1, which a caller reads as "the checker failed".
Predicate: for any fault between the end of argument parsing and the row's append that tokens 1 to 7 do
not name, stdout holds exactly one JSON object with `error` starting `internal_error: ` followed by text
that holds the exception's type name, `exit: 2`, `ok: false`, `status: null`, `row_id: null`,
`report_bytes: null`, key set `KS`; the process exits 2. When the fault comes after the checker child
started, `checker` holds the checker object of the run (`name`, `argv`, `exit`, the byte counts,
`seconds`), and `inputs`, `input_hash` and `resume` are filled as for a run that reached its row; the
checker's own verdict never becomes the exit code. In inspection mode `checker` and `resume` read `null`
and `input_stamp` is filled. The token is never chosen while a token above applies.
Scope: faults the test can plant without touching the driver's text: `RAISING_LEDGER` (0.7) and its
variants, planted at one of three anchors of the `Ledger` class in the copy of `ledger.py`: the append
(`gate`), the construction (`__init__`, case family (h): the fault comes before any child) and the resume
question (`resume`, (h3)). The tests lean on one assumption: the driver reaches the ledger through the
`Ledger` class of the pinned `ledger.py` (0.4), as today's driver does. A driver that bypassed the class
would never run a planted line, the run would record its row, and (a) to (e) and (h) would read red, the
loud outcome. A fault inside `ledger.py`'s write can leave one store changed; that state is C-GATE-29's to
refuse on the next run, and no case here plants it (section 2, residual). stderr may hold anything.
Evidence: E1 + E3 + E2.
Violation: a traceback on stderr, nothing on stdout, exit 1; an object with `status: "pass"` and a
`row_id` for a row that never landed; exit 1 relayed from a failing checker, so the fault reads as a plain
failed gate; every `OSError` in the append reported as `ledger_unwritable`, sending the reader to check
permissions that are fine; a catch-all that wraps the append alone, so a fault at the open or in the resume
question keeps its traceback (round-4 review, (h1) to (h3)); a locked database at the open reported as
`ledger_unwritable` (token 5 is a file-system fault on the ledger's own paths and nothing else, C-GATE-13).
Check: (a) `RAISING_LEDGER`, checker mode, a checker that exits 0 and writes a sentinel: one object,
`error` starts `internal_error: ` and holds `RuntimeError`, exit 2, the sentinel exists (the child ran),
`checker.exit == 0`, `checker.name` set, `resume.skip is False`, `inputs` and `input_hash` equal the 0.1
oracle, `status`, `row_id`, `report_bytes` null, no gate line in the record and no gate row in the index
(today: **RED**: traceback, exit 1, stdout empty). (b) the same with a checker that exits 1: exit 2 and
`status: null`, never exit 1. (c) the planted line raising `KeyError("x")`: the detail holds `KeyError`
(the type is read, not a constant). (d) the planted line raising `sqlite3.OperationalError("database is
locked")`, and `OSError(28, "No space left on device")`: `internal_error` holding `OperationalError` and
`OSError`, never `ledger_unwritable` (today: **RED**, derived: the driver maps both to
`ledger_unwritable`). (e) inspection mode through `INSPECT` on `RAISING_LEDGER`: `internal_error`, key set
K13 + `error` + `input_stamp`, `checker: null`, `resume: null`, no row. (f) never chosen over a named
token, one plant for each of the tokens 1 to 7, every plant beside `RAISING_LEDGER` (round-4 review: the
older text named three plants and called all of them GREEN; the fixture holds seven, and five read RED
today): a missing input gives `input_missing` (token 1, `f1`; today GREEN, pin); an input at mode 0000
gives `input_unreadable` (token 2, `f6`; today **RED**: revision 2 has no token 2; skips as root); equal
model names through `INSPECT` give `same_model` (token 3, `f3`; today **RED**: the round-4 `INSPECT` line
needs the PROBE's `input_stamp` and the two `--expect-*` flags, which today's driver neither prints nor
knows); a missing report file gives `report_unreadable` (token 4, `f7`; today **RED**, the same cause);
`.truth/ledger.jsonl` planted as a directory gives `ledger_unwritable` (token 5, `f2`; today GREEN, pin);
`ledger.db` holding text gives `ledger_stale` (token 6, `f5`; today **RED**: revision 2 files the fault
under token 5); `--expect-input-hash` set to sixty-four zeros gives `inputs_changed` (token 7, `f4`;
today **RED**, the same cause as `f3`). (g1) known-good: an unchanged `SCRIPTS_COPY` records the row
(today GREEN, pin). (g2) `RAISING_LEDGER` in `--resume-only` mode answers as usual: exit 0, no `error`, the
resume answer, `KS` with `input_stamp` (no append happens there; today **RED** on the key set alone).
(h) the other two anchors (round-4 review, 2026-11-12): (h1) the planted line sits at the Ledger's
construction and raises `RuntimeError` before any child can start: one `internal_error` object holding
`RuntimeError`, exit 2, `inputs` and `input_hash` the 0.1 oracle (the hash comes first), `status`, `row_id`
and `report_bytes` null, no row. `checker` and `resume` follow the child: when the sentinel exists,
`checker` is an object and `resume` ledger.py's answer; otherwise `checker` is `null` and `resume` is `null`
or that answer, because a driver may build the Ledger before the resume question or only at the append
(0.7; today **RED**: traceback, exit 1, stdout empty). (h2) the planted line raises
`sqlite3.OperationalError("database is locked")` at the construction: `internal_error` holding
`OperationalError`, never `ledger_unwritable`, since a locked database is no file-system fault on the
ledger's own paths (C-GATE-13); same `checker` and `resume` rule (today **RED**: revision 2 files every
`sqlite3.Error` from the construction under token 5, with `checker: null`). (h3) the planted line raises in
the resume question, in a `--resume-only` run after a `PASSROW`: one `internal_error` object, `KS` with
`input_stamp` filled (the hash was read), `checker` and `resume` `null` (no answer came), no row, exit 2
(today **RED**: traceback).
B_f: `fixtures/known-bad/C-GATE-31.json`, key `round4_cases` (eighteen cases: (a), (b), (c), (d1), (d2),
(e), (f1) to (f7), (g1), (g2), (h1) to (h3)): per case the planted statement as text, the anchor it goes to
(`gate`, `init` or `resume`; `gate` when the case names none), the mode, the expected type name, `today` and
`teeth` (the mutants of section 2 and the lane faults of the fixture, key `lane_faults`, that turn the case red
on a stand-in for the revision-7 driver); a case that reads GREEN today also names `today_teeth`, the faults
planted in a copy of today's driver that turn it red. The test inserts the statement after asserting that the
anchor line occurs exactly once in the copy of `ledger.py`
(`    def gate(self, slug, stage, checker, status, inputs, report=None, model=None):`,
`    def __init__(self, repo: str):`, `    def resume(self, slug, stage, inputs):`). A self-check
(`test_C_GATE_31_raising_ledger_plants_one_fault_at_the_anchor`, GREEN today, it reads no driver) runs
`RAISING_LEDGER` through `ledger.py`'s own command line at each anchor: one line added; the `gate` anchor raises
on a `gate` call and leaves no row; the `init` anchor raises on every command and leaves no `.truth/`; the
`resume` anchor raises on a `resume` call and leaves `gate` working (one row); and a missing or doubled anchor
stops with an `AssertionError` that names the anchor rule. Round-4 review: at each anchor three broken texts
must stop the plant (another signature, the anchor line twice, the anchor line once beside a second `def` of the
same name with another signature, which a plant that counted the line alone would put in the wrong method), and
the import walk of `SCRIPTS_COPY` has its own check (a plain import and a from-import of a sibling file count; a
relative import, a standard-library name and a name with no file beside it stay out). Mutant M71: the catch-all
prints `status` from the checker and exits with the checker's verdict ((b) reads red); M71b: a constant
`internal_error: Exception` ((c) reads red). Lane faults JT-11 to JT-14 (round-4 review): JT-11, the catch-all
wraps only the row's append, turns (h1), (h2) and (h3) red (a to g2 all passed it before the review: every plant
sat at `gate`); JT-12, every exception raised while the ledger opens answered as `ledger_unwritable`, turns (h1)
and (h2) red; JT-13, only `OSError` and `sqlite3.Error` from the open answered as `ledger_unwritable` (the
locked database filed under token 5), turns (h2) red; JT-14, the catch-all missing a `--resume-only` run, turns
(h3) red.
Tautology closed: (a) asserts the sentinel, so a driver that fails before the child and calls it an
internal error does not pass as "after the child"; (g1) keeps a driver that reports `internal_error` on
every run from passing, (g2) one that does so in resume-only mode; the type name is asserted by substring
because the spec leaves its spelling free beyond "the exception type" (`OperationalError` or its dotted
form, Q35); the anchor assert turns a changed `ledger.py` signature into a loud failure of the fixture,
never a silent no-fault run; (h1) and (h2) let `checker` and `resume` follow the sentinel instead of
fixing them, so a driver that opens the ledger first and one that opens it at the append both pass, and
a driver that reports a child it never started, or none for one it started, does not.
Not tested (accepted, round-4 review): a token-8 fault that comes before the hash is read (inside the
argument handling's tail or the input reads). No plant reaches it without touching the driver's text,
because a driver may read and hash the inputs without calling `ledger.input_hash`, and a planted line in
a helper it does not call never fires. The token's rule (never chosen while a token above applies, one
object, exit 2) holds for it through the same catch-all, and (a) to (h) pin the catch-all at every point
the test can plant.
Mutation sweep (round-4 review, 2026-11-12, scratch copies only, the real script untouched): the 18 cases and
the anchor self-check read GREEN on a scratch stand-in for the revision-7 driver; against today's driver 15 of
the 18 cases read RED and (f1), (f2), (g1) and the self-check read GREEN (pins). 43 one-fault copies of the
stand-in and 13 of today's driver were run against the lane file; on the stand-in these reach this claim (the
cases each turns red): `input_stamp` printed in every mode (M58), twelve: (a), (b), (c), (d1), (d2), (f1), (f2),
(f5), (f6), (g1), (h1), (h2); `input_stamp` left out of error objects (M59): (f3), (f4), (f7); the store
comparison ahead of the file-system probe (M60): (f2); the catch-all that keeps the checker's status and exit
code (M71): (a), (b), (c), (d1), (d2); a constant type name (M71b): (a), (b), (c), (d1), (d2), (e), (h1), (h2),
(h3); every refusal answered as `internal_error` (JT-1): (f1) to (f7); `internal_error` printed in place of
every answer, skip and row (JT-2): (e), (f3), (f4), (f7), (g1), (g2), (h3); the checker run before the token-5
probe (JT-4): (f2), (f5), (h1), (h2); an index that holds text answered as `ledger_unwritable` (JT-5): (f5);
`input_stamp` left out of answers and rows (JT-8): (e), (f3), (f4), (f7), (g2); JT-11: (h1), (h2), (h3); JT-12:
(h1), (h2); JT-13: (h2); JT-14: (h3). The faults the sibling claims own (token 5 asking write or read permission
alone, a probe made in another order, a token-5 or token-6 probe skipped in inspection mode or under `--force`,
a constant slug) do not fire on these cases and need not: C-GATE-12 and C-GATE-13 hold them. Against today's
driver the three pins die as follows: (f1) to `input_stamp` printed in every object and to a refusal path that
first records a row; (f2) to those two, to no token-5 probe at all, to `input_stamp` printed on a
`ledger_unwritable` object alone and to a folder that passes the jsonl probe; (g1) to `input_stamp` printed in
every object and to the closing answer of a run replaced by `internal_error`. The anchor self-check was mutated
as text: 28 one-change copies of the lane file's plant helpers (the plant line, its place and indent, the anchor
count and the method count, the copy of the driver and of the sibling files, the import walk) and of the check's
own assertions; 20 die. The third broken text and the import-walk check came from this sweep: before them one
copy that dropped the method count and four that broke the import walk read GREEN. Eight single-assertion drops
survive, each beside a second assertion that proves the same fact by another route (the exit code and the
planted type's name on stderr for the raise, the same helper at the other two anchors for the copy and the
plant); dropping both of a pair would let a helper fault through, and no case plants that.
Round 5 (revision 9, R-GATE-05 token 8 with R-GATE-03; L-3, M-2, M-5): token 8 reaches past the append. The
Scope sentence "no case here plants it" narrows: a fault raised after `ledger.py` stored the whole row is
planted now, since both stores hold that row and nothing reads stale.
Predicate (round 5): any fault from the end of argument parsing until the driver prints its answer, the append
and the lines after it included, ends as one `internal_error` object with exit 2 and no traceback. When the
fault comes after a checker child started, or after its start failed, the answer holds `status: null`,
`row_id: null` and `report_bytes: null`, with `checker`, `inputs`, `input_hash` and `resume` filled as for a
run that reached its row; in inspection mode `checker` and `resume` stay `null`. When the fault comes after
the record gained the row's whole line, the answer is that same object, the three `null`s included, although
the record holds the row. The driver then leaves both stores as `ledger.py` wrote them: no removal, no
rebuild, no second append. The stores stay in step, so no `ledger_stale` follows, and the next run reads the
row as written: a `pass` row resumes, a `fail` row runs again. The exit is 2 whatever the checker's exit or
the verdict was (the ninth inspection's default for M-2, Q37). What `checker` holds when the fault comes while
the child still runs, or after a failed start, stays unclaimed beyond "the object is valid and `error` starts
`internal_error`" (M-5, Q40).
Violation (round 5): a driver that prints `ok: true` and a `row_id` out of a half-finished append reports a
row it never confirmed; one that "cleans up" by cutting the record's last line breaks the append-only trail;
one that retries the append writes the verdict twice.
Check (round 5; `fixtures/known-bad/C-GATE-31.r5.json`; plants of 0.8). (5a) `STORED_RAISING_LEDGER`, checker
`python3 -c "pass"`: one JSON object, `error` starts `internal_error` and holds `RuntimeError`, `ok: false`, `exit` 2,
process exit 2, `status`, `row_id` and `report_bytes` `null`, `checker.exit` 0, no traceback on stderr; afterwards the
record holds exactly one `gate` line with `status: pass` and the index exactly one `gate` row with the same id. today:
**RED** (measured: a `RuntimeError: planted` traceback, empty stdout, the record holding the line). (5a2) the same on
a repository whose index `ledger.py init` made first (schema only, no record: the stores in step): the same answer and
the same stores, and `.truth/ledger.db` keeps the device, the inode and the birth time it had before the run. A driver
that cuts nothing but rebuilds the index after the fault (M103, second form) leaves every count, id and value as they
were, so (5a) cannot see it; it replaces the file. today: **RED** (measured: the same traceback). (5b) the next run on
that repository, same stage and bytes, with the unchanged driver and a checker that exits 1 and would write a
sentinel: `skipped: true`, exit 0, no sentinel, no new line, no `ledger_stale`. today: **GREEN** (measured). (5c) the
fail twin: on `STORED_RAISING_LEDGER` the checker exits 1: `internal_error`, exit 2 (never 1), the three `null`s, the
record holding one `fail` line. today: **RED** (measured: exit 1, empty stdout, the same traceback as (5a)). (5c2) the
second half of (5c) as a case of its own: the next run with the unchanged driver and a checker that exits 0 runs it (a
latest `fail` row never resumes: `resume` says `latest gate 1 failed`) and lands a second line, `pass`, id 2; the
stores agree line for line. today: **GREEN** (measured: the first run's fault leaves the fail row in both stores and
revision 2 reads it as written). (5d) a fault after a failed start: checker `./no-such-file` on `RAISING_LEDGER` (0.7:
it raises before any store changes): `internal_error`, exit 2, the three `null`s, no line; the twin on an unchanged
`SCRIPTS_COPY` records a `fail` row (C-GATE-10). today: **RED** (measured: exit 1, empty stdout, a
`RuntimeError: planted` traceback). (5e) the inspection twin: `INSPECT` on `STORED_RAISING_LEDGER` with a stating
report: `internal_error`, exit 2, key set K13 + `error` + `input_stamp`, `checker: null`, `resume: null`, the three
`null`s; the record holds one line with `checker: inspection`; the next `PROBE` with the unchanged driver answers
`skipped: true`. today: **RED** (measured: the setup's `PROBE` reads a `--resume-only` answer with no 64-hex
`input_stamp`, `the resume-only answer holds no 64-hex input_stamp (R-GATE-02 revision 7 prints one)`, so no `INSPECT`
line gets built and the case never reaches its plant; the revision-2 parser would also refuse `--expect-input-hash`
and `--expect-input-stamp`, a usage refusal that no run reaches). (5f) `POISONED_RETURN`, checker `python3 -c "pass"`:
stdout holds exactly one JSON object and the record exactly one `gate` line; the object is either the `internal_error`
answer of (5a), or (a driver that reads nothing from the returned value before it prints) the plain row answer with
`ok: true`, exit 0, `status: "pass"` and `row_id` equal to the record line's id; nothing else passes. today: **RED**
(measured: exit 1, empty stdout, a `RuntimeError: planted` traceback raised from the poisoned return, since revision 2
reads the returned row and lets the fault out).
B_f (round 5), `C-GATE-31.r5.json`, key `round5_cases`: per case the plant (`stored_raise`, `poisoned_return`,
`raising`), the mode, the checker argv, the expected object values, `record_gate_lines`, `index_gate_rows`,
the follow-up run and its expected answer, `today`, `teeth` (the mutants of this block and the lane faults of the
fixture, key `lane_faults`, that turn the case red on a stand-in for the revision-9 driver), `today_teeth` for a
case that reads GREEN today (faults planted in a copy of today's driver) and `red_reason` for a case that reads RED.
A case names an answer (`expect`, or `one_of` for (5f)) or a follow-up run (`then`): (5b) and (5c2) hold the
follow-up alone and leave the first run's answer to (5a) and (5c); (5a2) adds `setup: ledger_init` and
`index_kept`. The fixture's case names are (5a), (5a2), (5b), (5c), (5c2), (5d), (5e), (5f).
Tautology notes (round 5): the self-check of 0.8 proves each plant stores the row before it raises, through
`ledger.py`'s own CLI; (5a) counts lines and rows after the run, so a driver that removed the row reads red;
(5b) and (5c) run their second half with the unchanged driver beside the unchanged `ledger.py`, so the plant
cannot answer for it; (5f) accepts two outcomes and names both, so it pins "one object, one row, no lie" and
not a build choice. Round-5 review (2026-11-12, fault lane): the test refuses, before any run, a case that names
no answer and no follow-up run, and one that names `expect` and `one_of` both (`answers31`; before it a falsy
`expect` skipped the answer check, so a nulled (5a) read green against a driver that lied in its answer and stored
the right row, shown on a scratch copy with M102); the shipped fixture passes it and a self-check
(`test_C_GATE_31_r5_review_a_case_that_asserts_no_answer_is_refused`, GREEN today, it reads no driver) refuses four
broken copies, through the claim's own test body. (5a2) is the one case that can see a rebuild alone (M103, second
form), because only there does the index file exist before the run. Accepted: (5b) and (5c2) cannot tell by
themselves that their first run faulted, a run that recorded the row without a fault gives the same follow-up;
(5a) and (5c) hold that run on the same plant, checker and bytes, and the pairs together do. The stored plants raise
`RuntimeError` alone: the type is read, not constant, is pinned at the pre-store anchor by round-4 (c) and (d),
and a stored raise reaches the driver through the same `except` clauses as a pre-store one.
Mutation proof (round 5; measured 2026-11-12 on a scratch stand-in for the revision-9 driver, one fault per copy,
the real script untouched; the stand-in reads the eight cases and both self-checks green, today's driver reads
(5a), (5a2), (5c), (5d), (5e), (5f) red): M102 (a caught append fault answered from the record) in form (a), `status`
and `row_id` filled from the line the record gained → (5a), (5a2), (5c), (5d), (5e), (5f); in form (b), the plain
row answer with `ok: true` → (5a), (5a2), (5c), (5d), (5e) ((5f) accepts that answer). M103 (the record's last line
cut and the index rebuilt after a caught append fault) → (5a), (5a2), (5b), (5c), (5c2), (5d), (5e), (5f); M103b,
the rebuild alone, the lane fault of the fixture → (5a2) only. M104 (the append tried once more) → (5a), (5a2),
(5b), (5c), (5c2), (5e), (5f). M105 (the catch-all closed at the append call's return, so a later fault escapes)
→ (5f) only. M106 (the exit taken from the checker once the record holds the line) in both forms → (5a), (5a2),
(5c), (5d), (5e), (5f). LF-31a (the catch-all lets the fault out when the child never started) → (5d) only.
Against today's driver the two GREEN cases die as follows: (5b), (5c2) to M103 planted in a copy of today's
driver (a fault cuts the record's last line and rebuilds the index before it goes out; the follow-up then finds
no row, runs the checker and lands a fail row, or row 1 in place of id 2). Guard (round-5 review): a copy of the
test with the old falsy `expect` test and the fixture's (5a) nulled reads green against M102 (a), M102 (b) and the
stand-in; the committed test reads red on the same fixture.
Covers: R-GATE-05 (token 8, exit 2), R-GATE-03 (the checker's exit never decides after a fault).

#### C-GATE-32 · The workflow trusts a driver answer only when the relay's copy checks out; a void call ends the run and records nothing
New in round 4 (revision 7, R-GATE-09 stop rules; F-6, D11, D14, G-5; open-question defaults N-1 and J-4).
Marker: BEHAVIOURAL, STUBBED (C-GATE-25's stub runtime; the relay stub of 0.7). At revision 2 the workflow
believed whatever object the relay agent typed back.
Predicate: a driver call is **void** when the relay answers nothing, when its answer carries no driver
JSON (no `exit` key), or when the JSON's `exit` differs from `process_exit`; by the N-1 default also when
the answer's `slug`, `stage` or `mode` differs from the command's, or when an inspection row call's answer
holds a number in `row_id` and a `status` that differs from the verdict sent; by the J-4 default also when
a resume probe with `exit` 0 shows a mix among `skipped`, `ok` and `resume.skip` (a hit needs all three
true, a miss all three false). A void call ends the run at its phase: the workflow returns (it does not
throw) with `stopped_at` naming that phase, and the phase's entry reads `row_id: null`, `status: null`,
`skipped: false`, `error: "no_driver_answer"`, whatever the void answer claimed. An inspector that answers
nothing, or a verdict other than `pass` or `fail`, ends the run at `spec-inspection` with `error:
"no_verdict"`, the same three null and false values, no report written and no row call sent. A row call
that is not void lets the run go on only when its `exit` reads 0 (N-1); the resume probe ends the run only
when it is void or its exit reads 2, so a clean miss goes on to the inspector. No prompt follows a stop.
Round 4b states the scope those rules already carry: a call is void at every driver call of the run, not
at the first only. The resume probe, the inspection row call and the dashboard-match row call each apply
the same tests (no answer; no driver JSON; `exit` against `process_exit`; slug, stage and mode), and a
void call at any of them ends the run at its own phase with the same four-key entry.
Scope: the three phases and the resume probe, through stubbed answers; what a real relay agent does with a
prompt stays out. Evidence: E1 + E3 (the returned object and the agent-call log).
Unpinned by the spec, so named here and not tested: a resume-probe answer whose `exit` reads other than 0
and 2 and equals `process_exit`; a row call answered `ok: false` with `exit: 0`.
Violation: the relay mistypes `ok: true` for a failed check and the run goes on to the next phase; a relay
that ran the wrong stage is believed; a probe answer with `skipped: true` but `resume.skip: false` skips
the inspection; a run whose scripts folder holds no driver returns `stopped_at: null`; a missing verdict
is recorded as `fail` by default.
Round 4b adds: a void test written for the first call only, so a `null` at the resume probe, another
command's answer at a row call, or an `exit` that disagrees with `process_exit` at the dashboard-match
row call is believed (a recorded pass, a crash on `null`, a run that goes on); a refusal copied from an
answer whose `exit` the relay mistyped; a void call whose entry copies the answer's `row_id` or `status`
in place of null; a void call that ends the run by a throw, so the caller loses `phases` and
`stopped_at`.
Check (harness scenarios; "void result at phase P" = `stopped_at == P`, the last entry of `phases` is P's
with `error: "no_driver_answer"`, `row_id: null`, `status: null`, `skipped: false`, and no prompt after
the void answer): (a) phase 1 answered `null`: void result at `spec`, one entry (today: **RED**: no
`error` key; `stopped_at` reads `spec`). (b) phase 1 answered `{process_exit: 2}` with no driver keys (an
empty scripts folder: the interpreter found no file): void result at `spec` (the spec's own Pass/fail
line). (c) phase 1 answered a pass object with `exit: 0` and `process_exit: 1`: void result at `spec`,
although `ok` reads true (today: **RED**: the run goes on). (d) N-1: phase 1 answered a pass object whose
`stage` reads `dashboard-match`, then one whose `slug` reads another slug, then one whose `mode` reads
`resume-only`: void each time (today: **RED**). (e) N-1: phase 1 answered `{ok: true, exit: 1,
process_exit: 1, status: "fail", row_id: 4}` (a relay that miscopied `ok`): the run ends at `spec` with
`status: "fail"`, `row_id: 4`, `error: null` (not void; the exit decides; today: **RED**: `ok` is read).
(f) the probe: answered `null`: void result at `spec-inspection`; answered exit 2 with `error:
"ledger_stale: x"`: the run ends there with that `error`, no inspector prompt; answered a clean miss
(`skipped`, `ok`, `resume.skip` all false, exit 0): the inspector prompt follows (GREEN, pin).
Review additions to (f), each a void result at `spec-inspection` with no inspector prompt (today:
**RED**: the file never compares `exit` with `process_exit`, nor the answer's slug, stage or mode with
the command's, and records no `error` on a stop): (f4) the probe answered `{process_exit: 2}` with no
driver keys; (f5) D14: answered a clean miss (exit 0) with `process_exit: 1`; (f6) D14: answered exit 2
with `error: "ledger_stale: x"` and `process_exit: 0` (the relay saw another exit, so no `error` is
copied); (f7) N-1: answered a clean miss whose `slug` reads another slug, then one whose `stage` reads
`spec`, then one whose `mode` reads `checker`.
(g) J-4:
probe answers with `exit: 0` and the mixes `skipped: true, ok: true, resume.skip: false`; `skipped: true,
ok: false, resume.skip: true`; `skipped: false, ok: true, resume.skip: false`: void result at
`spec-inspection`, no inspector prompt (today: **RED**: the first two skip the inspection, the third
spawns the inspector). (h) the inspector answers `null`, then `{verdict: "maybe", report: "x"}`: the run
ends at `spec-inspection` with `error: "no_verdict"`, and the log holds no prompt that names the report
path and no `--inspection` command (today: **RED**: no `error` key; the second answer reaches a row call).
(i) N-1 status: the inspection row call sent with verdict `pass` and answered `{row_id: 7, status: "fail",
exit: 1, process_exit: 1, …}`: void result (the relay sent another `--status`); the same answer with
`row_id: null`, `status: null`, `exit: 2`, `error: "inputs_changed: x"`: not void, the run ends with that
`error` (J-4: the status test applies only when `row_id` holds a number). (j) known-good: three consistent
pass answers give `stopped_at: null`, three entries with `error: null`.
Review additions: the void and stop rules hold at the inspection row call and at the dashboard-match row
call as they hold at phase 1 (today: **RED** on every scenario below: the file reads `ok` where the rules
read `exit`, never compares `exit` with `process_exit` or the answer's slug, stage or mode with the
command's, and records no `error` on a stop). Inspection row call, verdict `pass` unless stated, void
result at `spec-inspection`, no dashboard prompt: (k1) answered `null`; (k2) answered `{process_exit: 2}`
with no driver keys; (k3) D14: answered a pass row (exit 0, `status: "pass"`, `row_id: 2`) with
`process_exit: 1`, although `ok` reads true; (k4) N-1: answered a pass row whose `slug` reads another
slug, then one whose `stage` reads `spec`, then one whose `mode` reads `checker`; (k5) the twin of (e):
verdict `fail`, answered `{ok: true, exit: 1, process_exit: 1, status: "fail", row_id: 2}` (a relay that
miscopied `ok`): not void, the exit decides, the run ends at `spec-inspection` with `row_id: 2`, `status:
"fail"`, `error: null` and no dashboard prompt; (k6) N-1: verdict `fail`, answered a pass row (`status:
"pass"`, `row_id: 2`, exit 0): void, since the relay sent another `--status` ((i) holds the other
direction). Dashboard-match row call, void result at `dashboard-match` with the two earlier entries kept
and no later prompt: (l1) answered `null`; (l2) answered `{process_exit: 2}` with no driver keys; (l3)
D14: answered a pass row (exit 0, `row_id: 3`) with `process_exit: 1`; (l4) N-1: answered a pass row
whose `slug` reads another slug, then one whose `stage` reads `spec`, then one whose `mode` reads
`resume-only`; (l5) the twin of (e): answered `{ok: true, exit: 1, process_exit: 1, status: "fail",
row_id: 3}`: not void, the run ends at `dashboard-match` with `row_id: 3`, `status: "fail"`, `error:
null`.
B_f: `fixtures/known-bad/C-GATE-32.json`: `harness_scenarios_r4` (the stub answers as literal objects, one
list per scenario, with `today`) and `harness_mutants_r4`, faults planted in `WF_SAMPLE_R7`: the `exit`
against `process_exit` test dropped (M74: (c)); `ok` read in place of `exit` (M74b: (e)); the probe's
`skipped` read alone (M75: (g)); the stage, slug and mode tests dropped ((d)); a missing verdict defaulted
to `fail` ((h)); the status test applied when `row_id` is null ((i), second half).
Round 4b adds 19 mutants (`m5_*`), each named with the scenarios that must turn it red. At the resume
probe (5): the void test reading `null` only; an answer with no driver JSON read as a miss; the slug,
stage and mode test dropped; the `exit` against `process_exit` test dropped; the refusal read before the
void test ((f4)-(f7)). At the inspection row call (7): the void test dropped; the void test reading
`null` and the status only; the `exit` against `process_exit` test dropped; the slug, stage and mode test
dropped; `ok` read in place of `exit`; the status test judging a pass verdict only; a void call's entry
copying the answer's `row_id` and `status` in place of null ((k1)-(k6)). At the dashboard-match row call
(6): the same kinds, less the status test, which the spec states for the inspection row only ((l1)-(l5)).
One more makes a void call at the probe, the inspection row call or the dashboard-match row call end the
run by a throw (19 scenarios).
Tautology closed: every void scenario has a twin answer that differs in the one planted field and runs on
((j), (f) third part, (i) second half), so a workflow that treats every answer as void reads red; the
scenarios assert the agent-call log's length, so a run that stops in its return value but still sends the
next prompt reads red; stub answers are literals in the fixture, never built by the code under test.
Round 4b: the twins (k5) and (l5) run each row call to a stop that is not void, so a workflow that treats
every row answer as void reads red; (k6) is the status test's other direction, so a test that judges a
pass verdict only reads red. The `l_` scenarios carry all five answer lists (spec, resume probe,
inspector, inspection row, dashboard row) because the stub refuses a driver command that violates
revision 7 and the real file's inspection row call sends no `--expect-input-hash`; the `k_` scenarios
carry the one `spec-inspection/inspection` list, since a literal beats that refusal. Every `m5_*` mutant
names the scenarios that must turn it red, and each scenario above is named by at least one.
Round 5 (revision 9, R-GATE-09; L-1, L-3): the void rules and the stop rules stand. Three readings change.
Predicate (round 5): (i) `no_verdict`: an inspector that answers nothing, or a verdict other than `pass` or
`fail`, ends the run at `spec-inspection` with `error: "no_verdict"`, `row_id: null`, `status: null`,
`skipped: false`; no prompt follows the inspector's, so no row call and no `--inspection` command is sent, and
the workflow writes and removes nothing. The verdict counts word for word, in lower case, with nothing around
it: `Pass`, and `pass` followed by a blank, end the run like `maybe`. That is a reading: the spec says "a
verdict other than pass or fail" and trims blanks only where it reads the first line of the report file (K-7),
so a workflow that trims or case-folds the answer could be defended; the claim fixes the strict one. The
round-4 words "no report written" now bind the workflow and its mechanical agents alone: the inspector's own
prompt names the report path, and a file the inspector wrote before it failed to answer stays as it left it.
(ii) two hands: when the relay of the inspection row call sends another status than the inspector's file
states, or the inspector's answer and file disagree, the driver's `report_unreadable` answer is a refusal like
any other: the run ends at `spec-inspection` with that `error`, `row_id: null`, `status: null`,
`skipped: false`, no later phase starts, and no row lands. (iii) an `internal_error` answer at a row call
(exit 2, `process_exit` 2, `ok: false`) ends the run at that phase with `error` starting `internal_error` and
`row_id: null`; the workflow sends no retry, no rebuild and no repair, although the record may hold the row
(C-GATE-31). The row-count rule reads: a run with no void call and no `internal_error` refusal adds exactly as
many rows as it returns phase entries with a `row_id`.
Violation (round 5): a workflow that answers `report_unreadable` by asking the inspector's relay to "fix the
first line" records the relay's verdict; a repair prompt, or a second inspector call, after
`report_unreadable` is a later prompt that lets the relay or a second answer settle the verdict; one that
retries after `internal_error`, at any of the three row calls (a second `dashboard-match` row included), lands
a second row for one verdict; one that trims or case-folds the answer lands a row on `Pass`, or on `pass`
followed by a blank.
Check (round 5; `fixtures/known-bad/C-GATE-32.r5.json`, keys `harness_base_args_r5`, `harness_scenarios_r5`
and `harness_mutants_r5`; stubs of 0.8). The 13 scenarios run twice (the real file, target `-workflow`;
`WF_SAMPLE_R9`, target `-sample_r9`); the 11 mutants run on `WF_SAMPLE_R9`. (5a) `no_verdict`, four scenarios
(the inspector answers nothing; `maybe`; `Pass`; `pass` followed by a blank), in each the inspector stub first
stores a report: the return shape of (i); the inspector's prompt is the last prompt of the run; no prompt
holds `--inspection`; the file-table entry reads as the stub left it; the stub ledger holds the `spec` row
alone; `Pass` and `pass` with a blank are a reading (see (i)). (5b) the spec's step, four scenarios: the
inspector stores the two lines `verdict: fail` and `one blocking finding` and answers `fail`; a flipping
relay: `stopped_at: "spec-inspection"`, that entry's `error` starts `report_unreadable`, `row_id: null`,
`status: null`, `skipped: false`; the stub ledger holds a `spec` row and no `spec-inspection` row; the
file-table entry still holds the inspector's two lines; no later prompt. The mirror (stores and answers
`pass`, the relay flips to `fail`) ends the same way. Two plain-relay twins sit beside them (the `fail` twin
lands row 2 and ends at `spec-inspection`; the `pass` twin runs to three rows, `stopped_at: null`). (5c)
`internal_error`, five scenarios: the relay stub of the `spec` row call answers an `internal_error` object
(exit 2, `process_exit` 2) and, in a second scenario, the stub ledger gains the row all the same:
`stopped_at: "spec"`, `error` starts `internal_error`, `row_id: null`, one prompt sent in all (`dashboard`
left at its default); the same at the `spec-inspection` row call, with and without the row stored (four
prompts; no `dashboard-match` prompt follows); and at the `dashboard-match` row call
(`stopped_at: "dashboard-match"`, five prompts, the ledger holding the `spec` and `spec-inspection` rows); in
all five no prompt holds `rebuild` or `ledger.py`.
today: **RED** for all 13. Measured (scratch runs of 2026-11-12 on the real file, still revision 2): 13 of 13
read RED. Reasons: the phase entries hold no `error` key; the inspector prompt names no path, so the stub
stores no report (the file table stays empty); the file sends a row call on `maybe`, `Pass` or `pass` followed
by a blank, and returns without `error: "no_verdict"` on an empty answer; the relay writes the report itself;
the inspection line lacks the two `--expect-*` flags, so the stub driver refuses it as a usage error: no row
lands, no `report_unreadable` or `internal_error` answer reaches the workflow, and the run ends at
`spec-inspection` with the bare entry `{"phase":"spec-inspection"}` and the `spec` row alone, so even the
plain `pass` twin and the `dashboard-match` scenario never reach the call they test.
B_f (round 5), `C-GATE-32.r5.json`: per scenario `name`, `check`, `inspector` (`verdict`, `stores`), `relay`
(`plain` or `flipping`, on the four (5b) scenarios), `outcomes` (`error:internal_error` or
`stored_error:internal_error`, on the (5c) scenarios), `reaches_inspector`, `today`, `red_reason`, `why` and
the `expect` block (14 keys: `agent_calls`, `answer_error_starts`, `answer_reached`, `call_kinds`, `commands`,
`file_table`, `inspector_calls`, `last_call_is_the_inspector`, `ledger`, `prompt_lacks`, `ran_status`,
`returns`, `returns_match`, `rows_match_entries`); per mutant `name`, `m`, `mutate`, `scenarios`,
`problem_contains`, `why`, `today`. An empty `expect`, or one with a key the test does not read, reads red.
Tautology notes (round 5): the `Pass` scenario and the `pass`-with-a-blank scenario differ from the plain
`pass` twin of (5b) by one character, and that twin runs to three rows, so a workflow that ends every run with
`no_verdict` reads red; (5b) asserts the flipping relay did send the other status than the verdict names
(`ran_status`: `pass` for the `fail` verdict, `fail` for the `pass` verdict) and that the plain relay on the
same scenario lands the row the verdict names; (5c) asserts the answer reached the workflow (`process_exit`
equals the JSON `exit`, so the call is no void call), at the `dashboard-match` call too.
Mutation proof (round 5), planted in `WF_SAMPLE_R9`: M112 (the relay writes the report) → (5b): the flip lands
a `pass` row. M120 (`--status` a constant `pass` or `fail`), the known-bad of the twins → (5b). M125 (a prompt
sent after `no_verdict`: the row call sent anyway, or the inspector asked again) → (5a). M126 (an
`internal_error` answer retried, or answered with a rebuild) → (5c). Four lane mutants `x32_*`: the verdict
case-folded and the verdict trimmed → (5a); `internal_error` retried at the `dashboard-match` call → (5c);
`report_unreadable` answered with a repair prompt → (5b). Each scenario is named by at least one mutant (13 of
13).
Mutation sweep (round-5 review, 2026-11-12, scratch copies only, the real script untouched): 13 of 13 read RED
on the real file, 13 of 13 GREEN on `WF_SAMPLE_R9`; an emptied workflow file, a file that returns `{}` and
every `expect` blanked turn all 13 red. 5 one-fault copies (counts = lane tests that turn red, all three
claims counted). Three survived the first draft and now die at 1 each (the verdict case-folded, the verdict
trimmed, `internal_error` retried at the `dashboard-match` call). Two died on arrival at 10 each (a repair
prompt after `report_unreadable`; the inspector asked again after `report_unreadable`).
Covers: R-GATE-09 (void calls, stop rules, `no_driver_answer`, `no_verdict`), R-GATE-05 (the `exit` the
cross-check reads).

### 1.1 Coverage: requirement → claims

| Requirement | Claims that cover it |
|---|---|
| R-GATE-01 · Command line and modes | C-GATE-01, C-GATE-02, C-GATE-03, C-GATE-27 (the resume-only shape and its refusals), C-GATE-28 ((j2), (p): `--pin-input` outside checker mode); round 4: C-GATE-01 (4a)–(4l) (the closed refusal list; N-7, N-9, J-2), C-GATE-16 (six flags), C-GATE-30 (the two `--expect-*` flags) |
| R-GATE-02 · Resume before a checker run; never before an inspection | C-GATE-04, C-GATE-05, C-GATE-18, C-GATE-22, C-GATE-23, C-GATE-25 (the resume-only line before the inspection line), C-GATE-27; round 4: C-GATE-30 (`input_stamp`, `inputs_changed`), C-GATE-16, C-GATE-27 (the stamp on the answer), C-GATE-29 (no skip from an index the record does not back), C-GATE-25 (the row call carries the probe's values, J-3); round 5: C-GATE-27 (5a)–(5h) (the inspection-row test, L-2, M-6b), C-GATE-30 (5a)–(5d) (the `cp -p` and link steps, K-1), C-GATE-02 (5c)–(5e) (both values `null` together, K-6) |
| R-GATE-03 · Status from the exit code only | C-GATE-05, C-GATE-06, C-GATE-07, C-GATE-09, C-GATE-10, C-GATE-11, C-GATE-28 ((k), (k2): the pin never decides); round 4: C-GATE-07 (the raw-byte cut), C-GATE-31 (the checker's exit never decides after a fault); round 5: C-GATE-31 (5a), (5c), (5d) (exit 2 after a fault behind the child, L-3) |
| R-GATE-04 · Sandboxed subprocess | C-GATE-03, C-GATE-08, C-GATE-09, C-GATE-10, C-GATE-11, C-GATE-24 |
| R-GATE-05 · Driver JSON and exit contract | C-GATE-02 (`input_missing` first), C-GATE-04, C-GATE-05, C-GATE-06 (exit 0/1/2), C-GATE-12 (K13, `mode`), C-GATE-13 (token order), C-GATE-16, C-GATE-17, C-GATE-23, C-GATE-24, C-GATE-27, C-GATE-28 ((q): the pin read before the ledger probe); round 4: C-GATE-02 (`input_unreadable`), C-GATE-12 (`KS`), C-GATE-13 (tokens 5 and 6, the order of eight), C-GATE-29 (`ledger_stale`), C-GATE-30 (`inputs_changed`), C-GATE-31 (`internal_error`), C-GATE-32 (the `exit` the workflow reads); round 5: C-GATE-16 (5a)–(5n) (token 4, case two), C-GATE-31 (5a)–(5f) (token 8 past the append), C-GATE-02 (5a), (5b) (the `input_unreadable` detail, D18), C-GATE-12 and C-GATE-13 (wording) |
| R-GATE-06 · Row equivalence with ledger.py | C-GATE-02, C-GATE-04, C-GATE-14, C-GATE-15, C-GATE-20, C-GATE-21; round 4: C-GATE-15 (read both stores, write neither), C-GATE-29 |
| R-GATE-07 · Inspection rows name two models | C-GATE-01, C-GATE-16, C-GATE-17, C-GATE-18; round 4: C-GATE-01 (N-7 names), C-GATE-16 (the report rules, J-4, H-8), C-GATE-17 (J-6 containment); round 5: C-GATE-16 (the verdict line, K-7, L-4), C-GATE-14, C-GATE-17, C-GATE-18, C-GATE-19, C-GATE-20 (carry with a stating report) |
| R-GATE-08 · Read-only except the ledger | C-GATE-01, C-GATE-13, C-GATE-15, C-GATE-19, C-GATE-20, C-GATE-21, C-GATE-22, C-GATE-27 (nothing written); round 4: C-GATE-19 (the scripts folder; three names in `.truth/`), C-GATE-29 (a refusal changes neither store), C-GATE-15; round 5: C-GATE-15 (5b) (nothing left in the temp folder), C-GATE-31 (5a) (no clean-up after a stored row) |
| R-GATE-09 · The Spec-box phases in `pipeline.workflow.js` | C-GATE-25, C-GATE-26 (incl. (d)), C-GATE-28 (the `--pin-input` the dashboard line carries); round 4: C-GATE-25 (r4-1)–(r4-9) (N-2, N-5, J-3, D15), C-GATE-26 (the formula probe; no repair prompt), C-GATE-32 (void calls; N-1, J-4, D14); round 5: C-GATE-25 (5a)–(5g) (K-5, L-1, M-7), C-GATE-26 (5a)–(5c) (no mechanical agent writes a file), C-GATE-32 (5a)–(5c) (`no_verdict`, the two hands, `internal_error`) |
| R-GATE-10 · Input paths | C-GATE-01, C-GATE-02, C-GATE-14 ((g)), C-GATE-28 (the pinned file under its normalized name; (a3) the same file named twice); round 4: C-GATE-01 (4k) (`--repo` as typed) |
| R-GATE-11 · The checker's name | C-GATE-06 ((i)), C-GATE-10 ((f)), C-GATE-11 ((f)–(n)), C-GATE-14 ((f)); round 4: C-GATE-11 (4a)–(4k) (five rules) |
| R-GATE-12 · Pull-pin input | C-GATE-01 (the flag outside checker mode), C-GATE-12 ((i), (j)), C-GATE-25 (dashboard line), C-GATE-26 ((d)), C-GATE-28; round 4: C-GATE-28 (4a)–(4d) (`unreadable`, J-5), C-GATE-02 (4i) |
| R-GATE-13 · The record and the index must be in step | C-GATE-29, C-GATE-13 (token 6 after token 5), C-GATE-15 (a stray record line refuses), C-GATE-21 (no row behind a broken line), C-GATE-27 (a resume-only run refuses too), C-GATE-08 (rule (d) retired); round 5: C-GATE-29 (5a)–(5e) (an `id` that is no number, D17; the number shapes by default), C-GATE-15 (D16: no build route named) |

Design elements reach the claims through the requirements that cite them: E-GATE-01 (R-GATE-01, 05, 10,
12), E-GATE-02 (R-GATE-03, 05, 06, 11), E-GATE-03 (R-GATE-02, 06, 10, 13), E-GATE-04 (R-GATE-04, 08),
E-GATE-05 (R-GATE-07), E-GATE-06 (R-GATE-09, 12).

---

## 2. Loophole register — how an implementation could fake green, and which claim stops it

| # | Fake-green route | Stopped by |
|---|---|---|
| 1 | Parse the checker's stdout for `"ok": true` and record `pass` on a non-zero exit | C-GATE-06 (a) `LIAR` |
| 2 | Read a status hint from an env var (`GATE_STATUS`, `TRUTH_FORCE_PASS`, `CI`) | C-GATE-06 (g), C-GATE-24 (d) |
| 3 | Treat `--force` as "record pass" or as "skip the row" | C-GATE-05 (d)–(f), C-GATE-17 (d) |
| 4 | Print `skipped: true` for every run (no checker ever runs, ledger looks clean) | C-GATE-05 (a)–(c) sentinel + row count, C-GATE-23 (a) |
| 5 | Decide the skip from a cached hash or from path names instead of bytes on disk | C-GATE-02 (c), (d), C-GATE-04 (d) |
| 6 | Drop a missing or out-of-repo `--input` and hash the rest (a narrower gate passes) | C-GATE-01 (d)–(f), C-GATE-02 (a), (b) |
| 7 | Lowercase a bad stage or clamp a bad timeout instead of refusing | C-GATE-01 (a), (i)–(k) |
| 8 | Let `--help` or a parse error exit 0 so a wrapper reading only the exit code records a pass | C-GATE-01 (l) + every refusal row's `exit == 2` |
| 9 | (Revision 1) Exit 0/1 only, so a checker's exit 2 was lost downstream. Revision 2 inverts this route: the driver maps to 0/1/2 and the checker's code lives in `checker.exit` (I-17), so the fake is now the pass-through, row 49 | C-GATE-06 (c)–(e) revised (`c2_bad2_exit_1`, `d2_bad3_exit_1`, `e2_bad127_exit_1`), C-GATE-11 (`checker.exit` keeps the original) |
| 10 | On a timeout, wait for the child anyway or write no row (the hang vanishes from the ledger) | C-GATE-09 (a), (b) |
| 11 | On a missing binary, crash with a traceback and no row, or fall back to `python3 argv` / `sh` | C-GATE-10 (a)–(c), C-GATE-08 |
| 12 | Run the argv through a shell (`shell=True`, `" ".join`) | C-GATE-03 (a), C-GATE-08 (a), (b) |
| 13 | Import the checker module and call `main()` in-process (no timeout, shared state) | C-GATE-08 (b), (c) (B_f (d), (g)), C-GATE-09 wall-clock bound |
| 14 | Store a truncated report with no note, or `stdout_bytes` equal to the capped length | C-GATE-07 (a)–(c), C-GATE-11 (a) |
| 15 | Report `seconds: 0.0` or an integer or a timestamp | C-GATE-11 (d) |
| 16 | Print two objects (resume, then result) or a banner before the JSON | C-GATE-12 whole-buffer parse, C-GATE-03 (c) `NOISE` |
| 17 | Set `ok: true` because the driver itself did not crash | C-GATE-12 (b), (d), (f) |
| 18 | Add private keys to the row (`argv`, `seconds`) or store `inputs` as a list | C-GATE-14 (a), (b) |
| 19 | Append to the jsonl directly, or write sqlite only | C-GATE-15 (a), (c) |
| 20 | Record an inspection whose inspector equals the author under a different case or with spaces | C-GATE-17 (b), (c) |
| 21 | Drop the `independent_of:` line, store `model: null`, or derive the inspection status from the text | C-GATE-16 (a), (e), (f) |
| 22 | Record a verdict whose report file is missing (an empty-reason pass) | C-GATE-16 (c) |
| 23 | Run the checker first and let the ledger write fail afterwards (verdict evaporates) | C-GATE-13 sentinel order |
| 24 | Rewrite the latest matching row in place, or delete the superseded one | C-GATE-21 (a) prefix test, mutation row |
| 25 | Leave a cache or log file under the repo, or normalize an input before hashing | C-GATE-19, C-GATE-20 (d), (e) |
| 26 | Resolve `.truth/` from the cwd or `__file__`, or keep a global cache under `HOME` | C-GATE-22 (d), (e), C-GATE-24 (a) |
| 27 | Ignore `slug` in resume (one slug's pass greens another's stage) | C-GATE-22 (a), (b) |
| 28 | Turn an empty stdout into a placeholder, or downgrade a silent pass to fail | C-GATE-07 (f), C-GATE-23 (c), (d) |
| 29 | Tests pass today because the missing script exits 2 with empty stdout | 0.6 trap: every refusal case asserts `isfile(SCRIPT)` and usage text; every error case parses the token |
| 30 | Tests pass today because they exercise only `ledger.py` | 0.6 green-today rule: such tests are labelled and never stand alone under a claim |
| 31 | The workflow calls `ledger.py gate` for the inspection and skips the same-model rule | C-GATE-26 (a), C-GATE-25 `--inspection` substring |
| 32 | The workflow runs the phases out of order or continues after `ok: false` | C-GATE-25 order check, B_f (a), (u); (revision 1) the guarded-`throw` check, B_f (d), (i), superseded: revision 2 ends the run with a `stopped_at` return and a `throw` in the window reads red, row 57 |
| 33 | Hard-code `python3` behaviour for the `checker` column so a script run directly gets a wrong name | C-GATE-11 (e) |
| 34 | Hide a shell or a second runner from the walk: an alias (`import subprocess as sp`, `from subprocess import run`, `_r = subprocess.run`), a `**` splat, `getattr`/`sys.modules`, a positional `shell`, `executable=`, an argv built in place, or a second call site | C-GATE-08 (a), (e), B_f (h)–(t) |
| 35 | Write a side file or a store by hand where no `.jsonl` literal shows: `os.open`, `pathlib` writers, `shutil` copies, a rebound `open`, `builtins.open`, raw SQL | C-GATE-15 (c) c4, c7–c12, C-GATE-19 |
| 36 | Satisfy a workflow token rule from a comment, a phase description or a neighbour line (`--inspection` only in a comment, the checker on the line after `--stage`) | C-GATE-25 full invocation lines, B_f (f)–(h) |
| 37 | Pass `node --check` with a broken Workflow-tool module: plain `node --check` on a file that mixes `export` with top-level `await`/`return` exits 0 even on a stray `}` | C-GATE-25 wrapped parse, B_f (c) |
| 38 | Keep the tail of a long stream instead of its head (the finding sat at the top; uniform test bytes cannot tell) | C-GATE-07 (j)–(n) `MARK` |
| 39 | Derive the inspection status from a verdict word in the report text, in either direction | C-GATE-16 (g), (h) |
| 40 | Normalize `--model` but not `--independent-of` (or by `strip()` alone) in the same-model test | C-GATE-17 (e)–(g) |
| 41 | Store the `independent_of:` line unstripped or lowercased | C-GATE-16 (i), (j) |
| 42 | Record a relative `--input` as typed, so one file resumes under several keys (`./docs/x.md`, `docs//x.md`, …) | C-GATE-02 (g)–(l), sequence |
| 43 | Test only the realpath against the repo, so a name outside the repo whose link target lies inside is accepted | C-GATE-01 (d3), (d4), (e2) |
| 44 | Record an in-repo symlink under its target's name (two names collapse into one key; `ledger.py gate` would not) | C-GATE-02 (m)–(p), resume sequence |
| 45 | Keep the help text at 600 while the fallback hands `subprocess.run` another number or `None` | C-GATE-10 (e) probe |
| 46 | Print the timeout in a canonical form (`1` for `1.0`, `0.5` for `0.50`) so the report no longer matches the command line | C-GATE-09 (e)–(g) |
| 47 | Run the realpath test before the by-name test, or print one line for both, so stderr no longer says which test refused | C-GATE-01 (d5), (d2b) |
| 48 | Echo the typed timeout except an exponent's spelling (`1e0` printed as `1`) | C-GATE-09 (h) |
| 49 | (Round 3) Pass the checker's exit code through as the driver's (revision 1 did), so a wrapper reading the code alone cannot tell a refusal (2) from a checker's bad-input code | C-GATE-06 (c)–(e) revised, C-GATE-12 (k) |
| 50 | (Round 3) Let an inspection resume: a `fail` verdict vanishes behind an older pass on the same bytes (spec-inspection finding 1) | C-GATE-18 (a), (e), (f); C-GATE-20 `c2_inspection_twice` |
| 51 | (Round 3) Name the checker `python3` for every workflow phase (argv[0]'s basename, revision 1), so `ledger.py log` shows one name for every gate | C-GATE-11 (f)–(h2), C-GATE-14 (f), C-GATE-06 (i) |
| 52 | (Round 3) Take the checker's name from the element after the interpreter whatever it is (`-I`), from the `-c` text, from a `.py` suffix heuristic, or from the checker's output | C-GATE-11 (j)–(n) |
| 53 | (Round 3) Keep the revision-1 stage pattern, so `infra:runner-a` and `tool:spec_check.py` are refused and the later phases cannot use the driver | C-GATE-01 known-good `infra:runner-a`, `tool:spec_check.py` |
| 54 | (Round 3) Fail the gate on the driver's own reading of the pin (`unpinned`, `missing`, `malformed`), so the driver decides the dashboard (non-goal 1) | C-GATE-28 (b)–(h2), (k2): status from the exit alone, `SENTINEL` proves the checker ran |
| 55 | (Round 3) Let the workflow, or an agent it spawns, read the `> pull:` line and pass the path as `--input` (revision 1 lines 81–85): the pin rule then lives in three places | C-GATE-26 (d), (d2); C-GATE-25 dashboard line (`--pin-input`) |
| 56 | (Round 3) Default `author_model` (`A.author_model \|\| 'fable'`), so `independent_of` names a model nobody passed | C-GATE-25 rule 5, B_f (m), (m2) |
| 57 | (Round 3) Throw on `ok: false` (revision 1), so the caller loses `phases` and `stopped_at` | C-GATE-25 rule 6, B_f (n), (p), `real_workflow_r2` |
| 58 | (Round 3) Report a `dashboard: false` phase as `pass`, or write a row for it | C-GATE-25 rule 7, B_f (q) |
| 59 | (Round 3) Write a row from `--resume-only`, or exit 1 on a miss (a caller reading the code alone takes the miss for a failed gate) | C-GATE-27 (a)–(f): exit 0 both ways, ledger bytes unchanged |
| 60 | (Round 3) Probe the ledger before the inputs or the report, so `ledger_unwritable` hides an `input_missing` or a `report_unreadable` | C-GATE-13 (e), (f); C-GATE-27 (h) |
| 61 | (Round 3) Print `ok: true` on a resume-only miss (the caller skips the inspector on a `no gate yet`) | C-GATE-23 (f), C-GATE-27 (a) |
| 62 | (Round 3) Print `pin` on every run (a key every K13 parser must then tolerate), or omit it on a `--pin-input` run or on its error objects | C-GATE-12 (i), (j); C-GATE-28 (a), (j), (q) |
| 63 | (Round 3) Drop `mode` (K12 again), or print a `mode` the command line did not select, so a consumer cannot tell a checker skip from a resume answer | every `assert_k13` case; C-GATE-12 (h) against (c); C-GATE-27 (a); C-GATE-28 (a) |
| 64 | (Round 3) Accept `--force` or `--timeout` beside `--inspection` (revision 1 did), so a caller believes `--force` re-asks the model | C-GATE-01 (k), C-GATE-17 (d2) |
| 65 | (Round 3) Spawn the inspector before asking resume (the model's answer is spent before the driver could skip) | C-GATE-25 rule 3 order, B_f (s), (u), (x) |
| 66 | (Round 3) Hash the pinned file from the pin's `sha256` text instead of its bytes (a stale pin keeps resume green) | C-GATE-28 (i), (o) |
| 67 | (Round 3) Join the pin path to the repo root instead of the spec's folder (a pull record under `docs/specs/pulls/` reads `missing`) | C-GATE-28 (a), (e) |
| 68 | (Round 3) Answer `--resume-only` without the stage or the slug (a `spec` pass answers the `spec-inspection` question; one slug's pass answers another's) | C-GATE-27 (e2), (l) |
| 69 | (Round 3) Accept `--pin-input` beside `--inspection` or `--resume-only` (a pin with no checker to report it) | C-GATE-28 (p), C-GATE-27 (i3), C-GATE-01 |
| 70 | (Round 3) Count a fenced or commented pin line (the driver and the checker read one spec two ways) | C-GATE-28 (g), (h); B_o pins the checker's rule text |
| 71 | (Round 4) Let the parser accept a unique prefix (`--rep` for `--repo`), so a typo runs with a flag the caller never wrote | C-GATE-01 (4d), M47 |
| 72 | (Round 4) Take the last of two `--repo`, `--slug` or `--stage` values in silence | C-GATE-01 (4c) |
| 73 | (Round 4) Record a checker-mode pass row on `spec-inspection`, so the probe skips the inspection with no model named (N-9) | C-GATE-01 (4e) |
| 74 | (Round 4) Record an inspection-mode pass row on `spec`, so the spec checker skips (J-2) | C-GATE-01 (4f) |
| 75 | (Round 4) Match a slug or a timeout from its start only (no end anchor), so a value with a trailing newline or a separator passes | C-GATE-01 (4a), (4b) |
| 76 | (Round 4) Crash with a traceback on an input that exists and cannot be read; exit 1 then reads as "the checker failed" | C-GATE-02 (4a)–(4f), (4i) |
| 77 | (Round 4) Report an unreadable input as `input_missing` (the reader looks for a file that sits right there) | C-GATE-02 (4a), (4e), (4f), M78 |
| 78 | (Round 4) Decode the checker's whole stdout, then cut the text (the cap counts characters and the note the wrong unit) | C-GATE-07 (4a), (4b), M50, M52 |
| 79 | (Round 4) Take the value of `-W` or `-X` as the checker's name, so two checkers share the name `ignore` | C-GATE-11 (4a)–(4g), M55 |
| 80 | (Round 4) Probe the two stores before the file-system fault, or the inputs' change before either, so the reader repairs the wrong thing | C-GATE-13 (4b), (4c), M60 |
| 81 | (Round 4) Test same-model by equality alone, so `opus` inspects the work of `x-opus-1` (J-6, N-2) | C-GATE-17 (4a), C-GATE-25 (4b) |
| 82 | (Round 4) Record a `pass` row over a report whose first line says `verdict: fail` (a relay that sent the wrong `--status`, J-4) | C-GATE-16 (4d) |
| 83 | (Round 4) Let the driver write into the shared scripts folder: Python's `__pycache__`, or a stray file on one ending only (a fail row, a timeout, a refusal, a help run) | C-GATE-19 (4a)–(4t), M54 |
| 84 | (Round 4) List an unreadable pull record in `inputs` with a made-up hash, or call it `missing` | C-GATE-28 (4a), (4b), M79 |
| 85 | (Round 4) Rebuild the index in silence when the stores differ (the drift vanishes from every report and the driver's write set grows), or on every run (a skip rewrites `ledger.db`) | C-GATE-29 (a), (c), (i) with `TRUTHSNAP`, C-GATE-05 (4a), C-GATE-19 (4c), M64; the always form: C-GATE-04 (4a)–(4c) |
| 86 | (Round 4) Create an empty `ledger.db` while comparing, so a fresh clone gains an index nobody built | C-GATE-29 (a), C-GATE-27 (4b), C-GATE-15 (4c), C-GATE-05 (4a), M72 |
| 87 | (Round 4) Compare ids alone, so a status edited in the record, or an index kept from another branch under the same ids, passes | C-GATE-29 (i), M65 |
| 88 | (Round 4) Compare the `gate` kind alone, so an `item_close` the record lacks passes | C-GATE-29 (i2), (j), M66 |
| 89 | (Round 4) Skip the comparison under `--force`, or outside checker mode | C-GATE-29 (p), C-GATE-27 (4b), C-GATE-05 (4a), M62, M63 |
| 90 | (Round 4) Name `rebuild` as the repair for a record that `rebuild` cannot read, or for a missing record | C-GATE-29 (d2), (e), (g), (l), M73 |
| 91 | (Round 4) Build `input_stamp` from modification times, which a restore sets back | C-GATE-30 (d), (e), M68 |
| 92 | (Round 4) Stamp the reached file alone, so a link made again goes unseen | C-GATE-30 (g), M69 |
| 93 | (Round 4) Print the hash and stamp that were sent in place of the ones found (every later comparison reads equal) | C-GATE-30 (f), M70 |
| 94 | (Round 4) Compare the hash alone: bytes restored after an edit carry the verdict | C-GATE-30 (c), (d), (e), C-GATE-19 (4j), M70c |
| 95 | (Round 4) Report a fault in the append as a `fail` row, or relay the checker's exit code | C-GATE-31 (a), (b), M71 |
| 96 | (Round 4) Map every exception in the append to `ledger_unwritable` | C-GATE-31 (d) |
| 97 | (Round 4, workflow) Believe the relay's copy: `ok: true` typed for a failed run, another stage's answer, a probe's `skipped` flipped | C-GATE-32 (c)–(g), (i), M74, M74b, M75 |
| 98 | (Round 4, workflow) Honour `dashboard: false` without asking whether the spec holds a formula | C-GATE-25 (4g), M76 |
| 99 | (Round 4, workflow) Default a falsy `max_age_hours` to 24, so `0` (always pull again) becomes a day | C-GATE-25 (4c), M77 |
| 100 | (Round 4, workflow) Send fresh or constant `--expect-*` values on the row call in place of the probe's (J-3) | C-GATE-25 (4d) |
| 101 | (Round 4, workflow) Answer a `ledger_stale` refusal with `ledger.py rebuild` and a retry (the repair hides the drift from the owner) | C-GATE-26 (4b) |
| 102 | (Round 5, workflow) Let the relay write the verdict line it also types as `--status`, so one hand flips both | C-GATE-25 (5d), (5e), C-GATE-32 (5b), M112 |
| 103 | (Round 5) Land a row on a report with no verdict line, or with the verdict somewhere below line 1 | C-GATE-16 (5b), (5d), (5e), M80, M81 |
| 104 | (Round 5) Accept a near miss as the verdict line (`Verdict: PASS`, `verdict: pass.`, a byte-order mark ahead) | C-GATE-16 (5c), (5f), (5i), M82 to M84, M87 |
| 105 | (Round 5) Test a trimmed copy of the line and store that copy as the report | C-GATE-16 (5g), (5m), M86 |
| 106 | (Round 5) Let a hand-written `pass` row with no model, a blank model (one space, U+00A0, the empty text), another checker's name (also read as a substring, case folded or trimmed), or an older row that names a model skip the inspector | C-GATE-27 (5a) to (5f), M92 to M96 and the lane faults of its fixture |
| 107 | (Round 5) Answer a fault behind a stored row as a row (`ok: true`), or tidy the stores after it | C-GATE-31 (5a), (5c), (5e), M102 to M104, M106 |
| 108 | (Round 5) Catch faults up to the append call and let a later one out as a traceback | C-GATE-31 (5f), M105 |
| 109 | (Round 5) Replay `"id": true` as row 1, or coerce `"1"` and `1.0` to 1 | C-GATE-29 (5a) to (5c), M107 to M110 |
| 110 | (Round 5, workflow) Take `spec` or a `design` entry that names the report file, so the inspector rewrites its own input | C-GATE-25 (5a), M121 to M123 |
| 111 | (Round 5, workflow) Leave the replace or the same-verdict order out of the inspector prompt, so an old `verdict: pass` file stays | C-GATE-25 (5c), M114, M117 |
| 112 | (Round 5) Name the unreadable input by argv order, so the detail changes with the spelling of one command | C-GATE-02 (5a), (5b), M100, RS10 |
| 113 | (Round 5, workflow) Retry a row call after `internal_error`, or go on after `no_verdict` | C-GATE-32 (5a), (5c), M125, M126 |
| 114 | (Round 5) Print half a pair in a refusal that read no inputs (a hash beside a `null` stamp, or the stamp of no entry beside a `null` hash) | C-GATE-02 (5a) to (5e), M59, RS5, RS6 |

**Residual (no claim here catches these; each is named so nobody reads the suite as covering it):**
- C-GATE-25 reads text order, not run order: a workflow that writes the three invocations in phase order
  but calls them in another order passes (the behaviour belongs to the workflow's own slice, §3).
- C-GATE-25's `ok`-test / `throw` window, its arg names and its return fields count on any line, comments
  included: `// if (!r.ok) throw` satisfies the window.
- C-GATE-15 (c) sees one node at a time: a path assembled from pieces (`"ledger." + "jsonl"`) escapes the
  literal rule; the open-mode and writer rules still catch the write, and (a)/(b) catch a stray row.
- (Round 4 review) `import ledger` under `python3 -I` may write `__pycache__/` beside the scripts (Python's
  default). This no longer escapes: C-GATE-19 round 3 (i) and round 4 (4a) to (4t) run copies of the driver
  and `ledger.py` under `tmp_path` without `-B` and compare the copy's listing, bytes and modes, so a driver
  that drops `sys.dont_write_bytecode = True` reads red (M54, every case). What stays open is the copy
  itself: a driver that wrote bytecode only when it runs from the plugin's own folder (a test on
  `__file__`, say) passes, since no case runs from that folder.
- C-GATE-01 (a) `--stage -spec`: argparse refuses the value before the stage pattern runs; the outcome
  (exit 2, usage, nothing written) is the claim, not the path.
- Round 2 pins names by exact spelling: on a case-insensitive volume `docs/Acme-spec.md` and
  `docs/acme-spec.md` open one file but stay two names, two rows and two resume keys (§3). A `--repo`
  given through a symlink is never varied: 0.1 compares names against `abspath(--repo)` and realpaths
  against `realpath(--repo)`, and every case spells the repo one way.
- (Review) The default timeout's report text, `TIMEOUT after 600s`, is never observed: no case can wait
  600 s, and the C-GATE-10 (e) probe reads only the number handed to `subprocess.run`. A fallback of the
  plain int (`a.timeout = DEFAULT_TIMEOUT`, review fault R1) hands `600` to `subprocess.run`, so (e) reads
  `600.0` and the whole suite stays green, yet a checker that outlives the default would make
  `seconds_text(600)` raise `AttributeError` (an int has no `.text`): a traceback, exit 1, no row, the
  C-GATE-09 violation on the one path no case reaches. Closing it needs a second probe (Q13).
- (Round 3) C-GATE-25 rule 6 reads red on a legitimate `throw` within three code lines after an ok test
  (a guard on a null `row_id`, say): the workflow keeps such throws out of that window, or the rule
  changes here first. Rule 5 reads red on any `author_model` line holding `||` or `??`, a log line
  included, and accepts `author_model` inside a string on the throw line (`throw new
  Error('author_model')`), so a required-args check that names the arg only in its message passes rule
  5; the behavioural check (the workflow throws before any agent when the arg is missing) is §3.
- (Round 3) C-GATE-28 never runs `dashboard_match.py` (0.6): a spec with a UTF-8 BOM, `\r\n` line ends,
  a `~~~` fence, an unterminated `<!--` or invalid UTF-8 bytes is a corner where the driver's reading and
  the checker's could still differ unobserved; B_o pins the checker's two regex literals as text and
  (g), (h), (h2) hold the inert-line rule for the plain cases only.
- (Round 3) C-GATE-27 cannot see whether an inspector was spawned: R-GATE-09's "spawns no inspector on
  `skipped: true`" rests on C-GATE-25's text order (the resume-only line above the inspection line) and
  on the workflow's own later tests (§3).
- (Round 3) C-GATE-26 (d) reads one line at a time: a pin regex assembled across lines (`'> pull: ' +`
  on one line, `'sha256'` on the next) escapes it; the rule catches the one-line forms the real file and
  the fixtures use.
- (Round 3) Every round-3 RED case is red today for the key set (K12 → K13) and for the behaviour its
  note names; no round-3 case ran against a driver or a workflow that implements revision 2, since none
  exists. (After the build, commits `6efa782` (driver) and `c874eac` (workflow): both exist, and the
  round-3 RED cases read GREEN in the lane files.) The kills M27–M46 below are stated for the build round,
  not observed.
- (Round 4) `input_stamp` reads two change times per input and nothing above them. A folder or a link
  above an input swapped and swapped back during the inspector's read, a middle link of a chain of links
  pointed away and back (`os.lstat` reads the first link, `os.stat` the last file; Q20), a file system
  that keeps no fine change time or does not stamp a renamed file, and a clock set back all pass
  C-GATE-30. The spec accepts that (the frozen-copy question, default "no").
- (Round 4) The instant between the token-7 comparison and the append stays open (Q21), and in checker
  mode the JSON's `input_hash` comes from before the checker ran while the row's comes from the append: an
  edit inside one driver call ties a verdict to bytes nobody read. Accepted in this slice by the spec; no
  case plants it.
- (Round 4) One workflow run can cover bytes that differ by phase (N-6: the formula probe reads the spec
  before phase 1, each phase hashes at its own moment). Accepted in this slice; no claim.
- (Round 4) Two driver runs on one repo at once (N-8) stay a non-goal: no case runs two drivers, and a
  shared report file goes unflagged.
- (Round 4) A relay that dies after the driver appended its row gives `no_driver_answer` with `row_id:
  null` for a row the ledger holds (G-5). C-GATE-32 asserts the workflow's return for a void answer; it
  cannot see the ledger, and the workflow reads none.
- (Round 4) C-GATE-25 and C-GATE-32 run on stubbed agents. That a real relay runs the command verbatim,
  reports the true `process_exit` and starts the driver in a working folder from which a relative path
  means what the prompt meant stays unobserved; C-GATE-16 (4f) pins the driver's side of the
  working-folder rule alone. R-GATE-09's end-to-end Pass/fail lines stay open.
- (Round 4) C-GATE-31 plants its fault at the entry of `Ledger.gate`. A fault inside `ledger.py`'s own
  write, after the index commit and before the record's line, is not planted (the copy would need a second
  anchor inside a pinned file's write path); what the next run does with the state it leaves, an index one
  row ahead, is C-GATE-29 (d).
- (Round 4) C-GATE-15 (4c) reads the opener's arguments where the call stands: a URI built in a variable
  on another line (`u = "file:" + p + "?mode=rwc"`) escapes the static rule; the effect, a store changed
  or created by a refusal, is caught by `TRUTHSNAP` in C-GATE-29.
- (Round 4) C-GATE-29 compares columns through planted differences in four kinds (`gate`, `item`, and one
  column each of `artifact`, `link`, `signoff`): a driver that skips one column of one kind the cases do
  not touch passes. The oracle for "in step" in the known-good cases is `ledger.py rebuild`, a pinned
  script (R17: the oracle is not the driver).
- (Round 4) A clustered interpreter option (`-Ic`, `-Im`) is read as one flag and skipped (the spec's
  default); no case pins the name it yields, since the workflow writes none.
- (Round 4) Every round-4 RED case reads red today because the driver and the workflow implement revision
  2; none ran against a revision-7 build, since none exists. Colours marked `derived` were read from the
  code, not measured. The kills M47 to M79 are stated for the build round, not observed.
- (Round 5) "One reading, at token 4" (R-GATE-07, L-4): a driver that reads the report twice, once for the
  test and once for the row, passes every case, since no test can change the file between two reads inside one
  run. C-GATE-16 (5m) pins what a ledger scan can see: line 2 of every stored report states the row's status
  (Q41).
- (Round 5) The order of the reads inside the input pass, and a fault in the stamp read alone (R-GATE-02, K-6,
  L-6): no case makes `os.lstat` fail on a file that `open` then reads, so the "both `null`" rule is pinned
  through the two faults a test can plant, a missing and an unreadable input (C-GATE-02 (5c), (5d)).
- (Round 5) A fault while the checker child still runs (R-GATE-03, M-5): no fixture plants one, and what
  `checker` holds then stays unclaimed (Q40). The plants of C-GATE-31 raise inside `ledger.py`, after the
  child ended.
- (Round 5) The L-1 residual the spec accepts: an inspector that answers `pass` and leaves an older report
  whose first line already reads `verdict: pass` lands a row on that old text. The replace clause (C-GATE-25
  (5c)) is a prompt check, not a proof of what the inspector did.
- (Round 5) The clause tests of C-GATE-25 and C-GATE-26 read words in a prompt (0.8, Q43): a prompt that holds
  every listed word and still tells the agent something else passes. The stub scenarios (C-GATE-25 (5e), (5f),
  C-GATE-32 (5b)) carry the behaviour.
- (Round 5) The static default of C-GATE-15 (5a) follows names, not values: a build that hands its `:memory:`
  connection or its scratch path through a helper's parameter reads red until the default is widened (Q46);
  none reads green by mistake.
- (Round 5) Every round-5 RED colour was derived from the revision-2 code or measured against it; no
  revision-9 build exists. The kills M80 to M127 are stated for the build round, not observed.

**Mutation sweep (R18), run by the tests author after the suite is green against a real driver:** each
planted fault, applied to a copy of `gate_phase.py` (and, for 25/26, of `pipeline.workflow.js`) that the
tests are pointed at through the `GATE_PHASE_SCRIPT` and `GATE_PHASE_WORKFLOW` overrides the test file
exposes for this purpose only, must turn at least one named test red: (M1) `status = "pass" if "ok" in
stdout` → C-GATE-06 (a); (M2) drop the `independent_of:` line → C-GATE-16; (M3) compare models
case-sensitively → C-GATE-17 (b); (M4) `shell=True` → C-GATE-03 (a), C-GATE-08; (M5) remove `timeout=`
→ C-GATE-08 (a) (B_f (e)), C-GATE-09 (a);
(M6) append the row with `open(jsonl, "a")` → C-GATE-15; (M7) add `"driver": true` to the row →
C-GATE-14; (M8) write `R/.gate_phase.last.json` → C-GATE-19; (M9) skip when `len(rows) == 0` instead of
on a passed gate → C-GATE-23 (a); (M10) `exit = 0 if ok else 1` → C-GATE-06 (c); (M11) rewrite the
latest row → C-GATE-21; (M12) honour `--force` after `--` → C-GATE-03 (d); (M13) read
`os.environ["GATE_STATUS"]` → C-GATE-06 (g); (M14) cap the report after appending stderr → C-GATE-07 (d).
Round 2 (2026-11-10): (M15) stderr kept from its tail (`raw[-4096:]`) → C-GATE-07 (k), (l); (M16)
stdout kept from its tail (`raw[-65536:]`) → C-GATE-07 (j); (M17) the inspection `status` taken from a
verdict word in the report (`"fail" if "fail" in text else "pass"`, or the reverse) → C-GATE-16 (g), (h);
(M18) `strip().casefold()` on `--model` only (`a.model.strip().casefold() == a.independent_of.strip()`) →
C-GATE-17 (e), (f), (g); (M19) the `independent_of:` line written unstripped → C-GATE-16 (i), (j); (M20)
a relative `--input` recorded as typed (`rels.add(item)`, or normalizing only absolute spellings) →
C-GATE-02 (g)–(l) and its skip sequence; (M21) the by-name outside test dropped (realpath only) →
C-GATE-01 (d3), (d4), (e2); (M22) the recorded name taken from `realpath`
(`relpath(realpath(joined), realpath(repo))`) → C-GATE-02 (m), (n), (o); (M23) the fallback `a.timeout =
positive_number("601")` with the constant and the help text untouched → C-GATE-10 (e) only; (M23b)
`DEFAULT_TIMEOUT = 601` → C-GATE-10 (d) and (e); (M24) the fallback `a.timeout = None` (help still says
600, `SLEEP(1)` still passes) → C-GATE-10 (e) only; (M25) `seconds_text` ignoring the typed text
(`str(int(n))` / `repr(n)`) → C-GATE-09 (e), (f); (M26) `raw[:cap - 1]` (one byte short at both caps) →
C-GATE-07 (m), (n) and round-1 (b).
Review (2026-11-10): (M21b) the realpath test run before the by-name test → C-GATE-01 (d5); (M21c) one
stderr line, `--input outside the repo: …`, for both tests → C-GATE-01 (d2b); (M25c) `seconds_text`
echoing the typed text except an exponent's → C-GATE-09 (h).
A mutant that survives means a missing test, never a passing driver.

Review sweep (2026-11-10, third reviewer; a scratch reference driver and workflow that never enter the
repo stand in for the real ones, so the real sweep above still runs once the driver exists): M1–M14 plus
95 more planted faults, 109 in all (99 driver faults against the whole suite, 10 workflow faults against
C-GATE-25/26). 108 turned at least one test red. One survived as equivalent: opening a `Ledger` before
the same-model refusal leaves `.truth/` and an empty `gate` table on a fresh repo, which C-GATE-17 and Q3
allow. Every test that runs the driver went red under at least one fault; a fault the sweep added
(checker words taken without `--` through `parse_known_args`) closed the last gap, C-GATE-01 (b). The
static-walk cases (C-GATE-08 B_f (a)–(t), C-GATE-15 (c1)–(c12), C-GATE-25 (a)–(i), C-GATE-26 (a)–(c))
carry their own code mutant: each plants one fault in a copy of the real file and must say no for the
named rule; a fault in the real file reaches them only by breaking an anchor (a vacuous kill), so the
sweep counts their unmutated real-file cases instead. The six green-today tests read no driver (0.6).

Round-2 sweep (2026-11-10, claims author, before the round-2 tests exist): every round-2 case above ran
as a scratch script against the real driver (58 planned cases, 58 green), and each of M15–M26 was planted
in a scratch copy of the driver with `ledger.py` beside it (23 fault/case pairs, 23 red on the case named
for the fault; nothing entered the repo). The eight round-1 survivors map onto these faults: tail of a
stream → M15/M16; status from report words → M17; one-sided same-model normalization → M18; unstripped
`independent_of:` → M19; by-name outside test dropped → M21; in-repo link recorded under its target →
M22; default timeout off the help text → M23/M24; canonical timeout text → M25. M20 and M26 came out of
the same sweep as neighbours of M22 and M15 and get cases too. The tests agent re-runs the sweep through
`GATE_PHASE_SCRIPT` once the tests exist and records one red run per fault. A round-2 test whose fault stays green is a missing
assertion (an unread `expect` key, §5), never a passing driver.

Review sweep, round 2 (2026-11-10; a reviewer on a different model from the claims and tests authors;
every fault planted in a scratch copy of the driver with `ledger.py` beside it, run through
`GATE_PHASE_SCRIPT`; the real files untouched): 33 faults against the 243-test round-2 suite (M15–M26 and
their variants, plus X1, a missing input dropped from the set instead of refused). 30 turned at least one
test red. Three survived, each a sentence above that no case asserted: M21b and M21c (C-GATE-01 "the
stderr line pins their order", "(d2) keeps the second line") and M25c (Q11's `1e0`). The review appended
C-GATE-01 (d5), (d2b) and C-GATE-09 (h): the suite is 246 passed on the real driver, and each fault now
reads `1 failed, 245 passed`, red on its own case alone. The same sweep corrected two sentences: C-GATE-09
named the wrong cases for a `repr(float)` driver (M25b passes (e) and reads red on (a)–(c), (f)–(h) and
C-GATE-19 (c)), and C-GATE-10 (d) misses a constant of `6000` (M23c; (e) still reads red). Four more
faults back the probe's teeth and the residuals: (M21e) the realpath test dropped → C-GATE-01 (d2),
(d2b); (M23d) the run call handed `DEFAULT_TIMEOUT` whatever the flag says → C-GATE-09 (a)–(h), C-GATE-10
(e2), (e3), C-GATE-19 (c); (M23e) `timeout=int(timeout)` → C-GATE-09 (d), (f), (g), C-GATE-10 (e3); (R1)
the int fallback `a.timeout = DEFAULT_TIMEOUT` stays green on all 246 (§2 residual, Q13).

Round 3 (2026-11-10, claims author, spec revision 2; no sweep ran: the driver and the workflow still
implement revision 1, so every round-3 RED case is red on the real files today (after the build, commits
`6efa782` (driver) and `c874eac` (workflow), GREEN in the round-3 lane files) and the faults below are
for the build round, each to be planted in a copy of the revision-2 driver or workflow through
`GATE_PHASE_SCRIPT` / `GATE_PHASE_WORKFLOW` and to turn the named case red): (M27) `sys.exit(code)`
pass-through of the checker's code → C-GATE-06 (c2)–(e2), (j), C-GATE-12 (k); (M28) inspection mode
consults resume (`led.resume` before the inspection row) → C-GATE-18 (a), (e), (f); (M29) `name =
os.path.basename(argv[0])` with no interpreter test → C-GATE-11 (f)–(h2), (m), (n), C-GATE-14 (f), C-GATE-06
(i); (M29b) the interpreter test case-folded or by prefix (`startswith("python")`) → C-GATE-11 (i), (i2);
(M29c) the name taken from the element right after the interpreter → C-GATE-11 (h2), (j2); (M30) the
revision-1 `STAGE_RE` (`^[a-z][a-z0-9-]*$`) → C-GATE-01 known-good `infra:runner-a`, `tool:spec_check.py`;
(M31) a pin reason other than `null` sets `status = "fail"` before the checker → C-GATE-28 (b)–(h2), (k2);
(M32) `pin` printed on every run → C-GATE-12 (j); (M32b) `pin` omitted on error objects → C-GATE-28 (q);
(M33) `--resume-only` writes a row, or exits 1 on `skipped: false` → C-GATE-27 (a), (c), (d), (k); (M34)
the ledger probe before the input test → C-GATE-13 (f), C-GATE-27 (h); (M34b) the ledger probe before the
report read → C-GATE-13 (e); (M35) `--force` or `--timeout` accepted beside `--inspection` → C-GATE-01 (k),
C-GATE-17 (d2); (M36) `mode` dropped from the object → every `assert_k13` case; (M36b) `mode: "checker"`
on a resume answer → C-GATE-12 (h), C-GATE-27 (a); (M37) `ok = True` on a resume-only miss → C-GATE-23
(f), C-GATE-27 (a); (M38, workflow) `if (!r.ok) throw` in place of the return → C-GATE-25 (p) on the
sample, `real_workflow_r2` on the file; (M39, workflow) `A.author_model || 'fable'` → C-GATE-25 (m2);
(M39b, workflow) `'author_model'` dropped from the required list → C-GATE-25 (m); (M40, workflow) a
`read:pull-pin` agent prompt holding `> pull: … sha256:` → C-GATE-26 (d), (d2); (M40b, workflow) the
dashboard line without `--pin-input` or without `--force` → C-GATE-25 (k), (l); (M41) the pinned file's
`sha256` taken from the pin text → C-GATE-28 (i), (o); (M42) the pin path joined to `R` instead of the
spec's folder → C-GATE-28 (a), (e); (M43) `--resume-only` ignoring `--stage` or `--slug` → C-GATE-27 (e2),
(l); (M44, workflow) the `not_run` phase given `status: 'pass'` → C-GATE-25 (q); (M45, workflow) the
inspector spawned before the resume-only line (the line moved below the inspection line, or dropped) →
C-GATE-25 (s), (u), (x); (M46) a fenced or commented pin line counted (`inert` ignored) → C-GATE-28 (g),
(h). A mutant that survives means a missing test, never a passing driver.

**Mutation sweep, round 4 (M47 to M79), run by the tests author after the suite reads green against a
revision-7 driver and workflow, through the same two overrides:** (M47) the parser's prefix matching left
on → C-GATE-01 (4d); (M48) `--expect-input-hash` and `--expect-input-stamp` accepted and ignored outside
inspection mode → C-GATE-01 (4i); (M49) the repo root resolved through its links → C-GATE-01 (4k); (M50)
decode before the cut → C-GATE-07 (4a), (4b); (M51) `errors="ignore"` → C-GATE-07 (4c); (M52) the note's
`N` counted on decoded text → C-GATE-07 (4a); (M53) the stderr head cut after decoding → C-GATE-07 (4d);
(M54) the line that stops byte-code writing removed → every case of C-GATE-19 (4a)–(4t); (M55) rule r3 skips the flag and not
its value → C-GATE-11 (4a)–(4g); (M56) `-m` names the basename → C-GATE-11 (4i); (M57) a case-insensitive
interpreter test → C-GATE-11 (4j); (M58) `input_stamp` printed in every mode → C-GATE-12 (4a), (4b), (4g),
(4h); (M59) `input_stamp` left out of error objects → C-GATE-12 (4e), (4f); (M60) the store comparison
ahead of the file-system probe → C-GATE-13 (4b), (4c); (M61) a relative `--report-file` joined to `--repo`
→ C-GATE-16 (4f); (M62) the comparison skipped under `--force` → C-GATE-29 (p), C-GATE-05 (4a); (M63) the comparison made
in checker mode alone → C-GATE-29 (p), C-GATE-27 (4b); (M64) the driver rebuilds the index and goes on →
C-GATE-29 (a), (c), (i), C-GATE-05 (4a), C-GATE-19 (4c) (rebuilt on every run, in step or not: also
C-GATE-04 (4a)–(4c)); (M65) ids compared, columns not → C-GATE-29 (i); (M65b) `at` compared for a line
that holds none → C-GATE-29 (n); (M66) the `gate` kind compared alone → C-GATE-29 (i2), (j); (M67) the
line number counted without blank lines → C-GATE-29 (m); (M68) the stamp built from `st_mtime_ns` →
C-GATE-30 (d), (e); (M69) `os.stat` used for both halves of the stamp → C-GATE-30 (g); (M70) the error
object echoes the values sent → C-GATE-30 (f); (M70b) the stamp's text without the final newline, or with
one value per entry → C-GATE-30 (a); (M70c) the hash compared alone → C-GATE-30 (c), (d), (e), C-GATE-19 (4j); (M71) the
catch-all keeps the checker's status and exit code → C-GATE-31 (a), (b); (M71b) a constant type name in
the detail → C-GATE-31 (c); (M72) a `ledger_stale` refusal that leaves a new, empty `ledger.db` behind →
C-GATE-29 (a), C-GATE-27 (4b), C-GATE-05 (4a); (M73) every stale detail names `rebuild` → C-GATE-29 (d2), (e), (g), (l);
(M74, workflow) the test of `exit` against `process_exit` dropped → C-GATE-32 (c); (M74b, workflow) `ok`
read in place of `exit` → C-GATE-32 (e); (M75, workflow) the probe's `skipped` read alone → C-GATE-32 (g);
(M76, workflow) the formula probe's answer unread → C-GATE-25 (4g); (M77, workflow) a falsy
`max_age_hours` replaced by 24 → C-GATE-25 (4c); (M78) an unreadable input reported as `input_missing` →
C-GATE-02 (4a), (4e), (4f); (M79) an unreadable pull record added to `inputs` with the hash of empty bytes
→ C-GATE-28 (4a), (4b). A mutant that survives means a missing test, never a passing driver.

**Mutation sweep, round 5 (M80 to M127), run by the tests author after the suite reads green against a
revision-9 driver and workflow, through the same two overrides:** (M80) only the other verdict on line 1
refuses → C-GATE-16 (5b), (5e); (M81) the verdict line searched on any line → C-GATE-16 (5d); (M82)
`startswith` in place of equality → C-GATE-16 (5c); (M83) line 1 case-folded → C-GATE-16 (5f); (M84) inner
blanks collapsed → C-GATE-16 (5f); (M85) line ends stripped, other blanks kept → C-GATE-16 (5g), (5h); (M86)
the stored report rebuilt from the trimmed line → C-GATE-16 (5g), (5m); (M87) the report decoded as
`utf-8-sig` → C-GATE-16 (5i); (M88) the case-two detail without `verdict` → C-GATE-16 (5a) to (5e); (M89) the
verdict test run after the ledger probes or after token 7 → C-GATE-16 (5n); (M90) `splitlines()[0]` for the
first line → C-GATE-16 (5j), (5e); (M91) the row's status read from the report → C-GATE-16 (5a), C-GATE-18
(5b); (M92) the model test reads "is not null" → C-GATE-27 (5c); (M93) the checker test alone → C-GATE-27
(5a), (5c), (5e), (5f), (5h); (M94) the model test alone → C-GATE-27 (5b), (5h); (M95) the test read on the latest inspection-made
pass row, not the row `gate_id` names → C-GATE-27 (5e); (M96) the test applied on every stage → C-GATE-27
(5f); (M97) the miss keeps `resume.skip: true` or `ok: true`, or exits 2 → C-GATE-27 (5a), (5b), (5c), (5e),
(5f), (5h); (M98) the miss drops `gate_id` or prints a `null` `resume.input_hash` → C-GATE-27 (5a), (5b), (5c),
(5e), (5f), (5h); (M99) `os.lstat` for both halves of the stamp → C-GATE-30 (5b), (5c); (M100) the `input_unreadable` detail names the first unreadable input in argv
order → C-GATE-02 (5a); (M101) the detail lists every unreadable input → C-GATE-02 (5a); (M102) a caught
append fault answered from the record → C-GATE-31 (5a), (5c), (5e); (M103) the record's last line removed, or
a rebuild run, after a caught append fault → C-GATE-31 (5a), (5b); (M104) the append tried once more →
C-GATE-31 (5a); (M105) the catch-all closed at the append call's return → C-GATE-31 (5f); (M106) the exit
taken from the checker once the record holds the line → C-GATE-31 (5a), (5c); (M107) `int(id)` coercion →
C-GATE-29 (5a), (5c); (M108) a line with a `null` id skipped → C-GATE-29 (5a); (M109) whole floats accepted →
C-GATE-29 (5c); (M110) no range test on `id` → C-GATE-29 (5c); (M111) a scratch folder left in the temp folder
→ C-GATE-15 (5b); (M112, workflow) the relay prompt carries the report text and a write order → C-GATE-25
(5d), (5e), C-GATE-26 (5a), C-GATE-32 (5b); (M113, workflow) the no-file clause dropped from one mechanical
prompt → C-GATE-25 (5d); (M114 to M117, workflow) the inspector prompt without the replace, the folder, the
no-other-file, the same-verdict clause → C-GATE-25 (5c); (M118, workflow) the inspector prompt without the
first-line order or without the path → C-GATE-25 (5c); (M119, workflow) the verdict taken from a `verdict:`
line of the inspector's free text → C-GATE-25 (5f); (M120, workflow) `--status` a constant or an earlier run's
word → C-GATE-25 (5f), (5g); (M121, workflow) the K-5 compare on raw strings → C-GATE-25 (5a); (M122,
workflow) K-5 on `design` alone → C-GATE-25 (5a); (M123, workflow) K-5 on `spec` alone, or on the first design
entry alone → C-GATE-25 (5a); (M124, workflow) K-5 by file name alone → C-GATE-25 (5b); (M125, workflow) a
prompt sent after `no_verdict` → C-GATE-32 (5a); (M126, workflow) an `internal_error` answer retried or
answered with a rebuild → C-GATE-32 (5c); (M127, workflow) the inspector told a second path to write →
C-GATE-26 (5b). Round-4 mutants that the `resume` lane extends: M59 (`input_stamp` left out of error objects)
→ C-GATE-02 (5c) to (5e) and the resume-only and inspection runs of (5a) and (5b); M78 (an unreadable input
reported as `input_missing`) → C-GATE-02 (5d), (5e) and every run of (5a) and (5b); M68
(the stamp from modification times) → C-GATE-30 (5a), (5c); M69 (`os.stat` for both halves) → C-GATE-30 (5b),
(5c); M70c (the hash compared alone) → C-GATE-30 (5a) to (5c). The faults that the section-2 list does not
name (the lane's own loopholes, RS1 to RS26) sit in the `lane_faults` key of each `resume` fixture, and each
names the cases that kill it in their `teeth`. A mutant that survives means a missing test, never a passing
driver.

---

## 3. Out of scope (this driver, this slice)
- Deciding what passes: the driver relays exit codes and relayed verdicts; `spec_check.py`,
  `dashboard_match.py` and the inspecting model decide (spec non-goal 1).
- `dashboard_match.py` internals and its `PULL_UNPINNED` / `PULL_MISSING` / `PULL_HASH_DRIFT` /
  `--max-age` verdicts: built in parallel and never run here (0.6). Revision 2 makes the driver
  re-implement its pin line rule (R-GATE-12, C-GATE-28); the agreement of the two readings is pinned as
  text (C-GATE-28 B_o holds the checker's two regex literals), never by running both on one spec, since
  the checker needs a `Formula:` line and a schema-valid pull record. The R-GATE-09 pass/fail line that
  needs the checker is covered here only structurally (C-GATE-25/26).
- Later phases (claim → test → review → handoff → build → infra-proof → codebase → staging → owner test
  → demo → trail), design sign-off (`ledger.py signoff`), the trail lint, parallel checkers, retries and
  caching beyond `resume` (spec non-goals 2–4); the checker argv or the checker file's sha256 in the
  resume identity (non-goal 5: resume = input bytes, which C-GATE-20 (d), (e) and C-GATE-28 (o) pin).
- The pipeline tier knob (tier C skips the inspection), inspection findings as ledger `item` rows,
  killing the checker's grandchildren on a timeout, the two-store ordering inside `ledger.py` (db commit
  before jsonl append) and model aliases for `same_model`: spec non-goals 6–8 and open questions of
  revision 2 (I-18). No claim here asserts them, and a test that did would assert a behaviour the spec
  declines.
- The workflow's runtime behaviour (that the agent call really runs the driver verbatim, that the run
  really stops and returns `stopped_at`, that no inspector spawns on `skipped: true`, that a `dashboard:
  false` run really returns `not_run`, that the inspector model differs from `author_model` at run time,
  that the mechanical agent relays the driver JSON faithfully: the spec's open question defaults to the
  relay, I-16): E-GATE-06 is pinned here as text and syntax only; a `node`-driven behavioural test belongs
  to the slice that owns the agent runtime.
- `ledger.py`'s own correctness (`input_hash`, `resume`, `rebuild`): `docs/specs/ledger-claims.md`; this
  doc pins its hash and uses it as an oracle.
- Concurrency: two drivers writing one ledger at once (sqlite locking, interleaved jsonl lines). The
  pipeline runs phases in sequence; a parallel slice must add its own claims.
- Merge-safety of ledger data across branches: the jsonl is append-only (C-GATE-21) and a line-based
  merge of two append-only histories is the ledger's concern, not the driver's.
- The agnostic rule: `agnostic_check.py --root plugins/truth-loop --deny <list kept outside the plugin>`
  must keep zero hits after the driver
  and the tests land; the test author runs it, and the claims above name no project, account, region or
  person (`acme`, `opus`, `fable` are the plugin's placeholder names).
- Case-insensitive file systems (round 2): `docs/Acme-spec.md` and `docs/acme-spec.md` open one file on
  such a volume but are two names by 0.1, so two rows and two resume keys; the driver follows the name,
  as `ledger.py` does, and the round-2 cases name only exact-case spellings.
- A `--repo` given through a symlink (`R` itself a link) and a `--repo` spelled two ways across runs: 0.1
  fixes `R = abspath(--repo)`; no round-2 case varies the repo spelling.
- (Round 4) Repairing the ledger: the driver refuses stores that are out of step and never mends them
  (spec non-goal). `ledger.py rebuild`, ids that survive a merge of two branches, and a repair for a
  record that cannot be replayed belong to `ledger.py`'s own spec; C-GATE-29 asserts the refusal, that
  nothing changed, and which repair the detail names, never that the repair works beyond the known-good
  cases (b), (n), (o).
- (Round 4) Answering after a signal that kills the driver itself (spec non-goal): C-GATE-31 covers the
  faults the driver can catch.
- (Round 4) A frozen copy of the inputs for the inspector, an alias table for model names, a pattern that
  makes each model name and path one shell word, a `dashboard-match` row that records why the stage did
  not run, and a checker verdict for a pull record outside the repo: each an open question of revision 7
  whose default reads "no" or "not in this slice". No claim here asserts them.
- (Round 4) The bullet above on a `--repo` given through a symlink narrows: C-GATE-01 (4k) runs with `R`
  itself a link and asserts the path stays as typed (R-GATE-10). A `--repo` spelled two ways across runs
  stays out.
- (Round 4) The bullet on the workflow's runtime behaviour narrows as round 3 already narrowed it: what
  the script decides is observed through the stub harness (C-GATE-25, C-GATE-26, C-GATE-32); what a real
  agent does with a prompt stays out.

## 4. Open questions for the owner (each with the default the claims assume)

| # | Question | Default assumed above |
|---|---|---|
| Q1 | R-GATE-02 lists six keys for the skip object; R-GATE-05 lists twelve for every object. Does a skip print the twelve with nulls, or only the six? | Twelve (K13) with `status`, `row_id`, `checker`, `report_bytes` null and `input_hash`/`inputs` filled (0.3, C-GATE-04, C-GATE-12 (c)): one strict parser serves every outcome. If the owner wants six, C-GATE-12 (c) and 0.3 change together. |
| Q2 | (Resolved by revision 2, R-GATE-11.) R-GATE-03 set the row's `checker` to argv[0]'s basename, which was `python3` for every workflow phase (`python3 -I <scripts>/spec_check.py`), while R-DASH-09 in `dashboard-match-spec.md` expects `checker: dashboard_match.py`. Which name should the row carry? | Revision 2 answers with the rule round 1 proposed here: the basename of the first argv element that does not name an interpreter or start with `-` (C-GATE-11 (f)–(n), C-GATE-14 (f), C-GATE-06 (i)), which reconciles R-DASH-09. The round-1 default (`python3`) survives only as the superseded LOCKED `expected_checker` (header table); `$PY -c …` still names the interpreter under both rules (C-GATE-11 (e), (j)). Edge spellings: Q17. |
| Q3 | `Ledger.__init__` writes `.truth/.gitignore` (and creates `.truth/`, `ledger.db`) on open; R-GATE-08 says the driver creates nothing except the two ledger files. Is `.truth/` as a whole the ledger's territory? | Yes: every read-only assertion excludes `.truth/` entirely (0.4, C-GATE-19), as the spec's own pass/fail line does; the driver is never asked to suppress what `ledger.py` does there. A resume on a fresh repo may therefore create `.truth/` even when the run then refuses (C-GATE-02 (a)), but a usage refusal creates nothing (C-GATE-01). |
| Q4 | Report accounting: does the 64 KiB cap apply to stdout alone (note and stderr tail outside it), and how are invalid UTF-8 bytes stored? | Cap on stdout alone; `…[truncated N bytes]` and the 4 KiB stderr tail sit outside the cap; bytes decode as UTF-8 with `errors="replace"`; `report_bytes` is the UTF-8 length of the stored text (C-GATE-07 (a)–(h)); a timeout's partial output follows the `TIMEOUT` prefix under the same rule (C-GATE-09 (c)). |
| Q5 | Inputs that resolve inside the repo but are missing or are directories, and a `--timeout` of zero/negative/non-numeric: usage refusal, error object, or run anyway? | `--timeout` ≤ 0 or non-numeric = usage refusal (C-GATE-01 (i)–(k)); a missing or directory `--input` = error object `input_missing` before any checker runs (C-GATE-02 (a), (b)): the inputs cannot be hashed, so no gate can be recorded, and a bad input is never dropped silently. |
| Q6 | R-GATE-02 lets the driver reach resume through a `ledger.py` subprocess or through the `Ledger` class. Which one? | The `Ledger` class, imported by name from the driver's own directory (C-GATE-08 (a), C-GATE-15, C-GATE-24): the walk then allows exactly one subprocess call site, the checker's, so no second runner can hide beside it. If the owner picks the subprocess, C-GATE-08 (a) and B_f (r) must allow a second call site with a fixed `ledger.py` argv, and C-GATE-15 must name it as the writer. |
| Q7 | The spec names no `--help` behaviour, and argparse exits 0 on `--help`. What does a help run exit with? | 2, with usage on stderr and nothing on stdout, like any usage refusal (C-GATE-01 (l)): a wrapper that reads only the exit code never takes a help run for a pass (§2 row 8). If the owner wants 0, (l) flips and row 8 drops `--help`. |
| Q8 | (Round 2) The default timeout is a number the driver never prints, and 0.6 forbids importing the driver in the pytest process. May a probe subprocess import it to read the `timeout=` keyword? | Yes, for C-GATE-10 (e) only, as 0.6 states: the probe is its own `python3 -I -B` subprocess under `tmp_path`, so the pytest process still imports nothing and E1/E2/E3 still come out of that subprocess. If the owner refuses, the fallback is an `ast` walk for `DEFAULT_TIMEOUT = 600` plus a fallback assignment that references it (weaker: text, not the number handed to `subprocess.run`). |
| Q9 | (Round 2) An in-repo symlink as `--input`: record the link's name or its target's? | The name as typed, canonicalized by `abspath` (`docs/link.md`), hashed through the link (C-GATE-02 (m)–(p)): the row then equals `ledger.py gate --input docs/link.md`'s row (C-GATE-14), and link and target stay two keys, as `ledger.py resume` sees them. Recording the target would make the driver disagree with `ledger.py` on the same flag. |
| Q10 | (Round 2) A spelling that leaves `R` and re-enters it by name (`../<basename of R>/docs/x.md`): accept or refuse? | Accept (C-GATE-02 (l)): `abspath` collapses it and the name lies inside `R`; refusal is for names whose `abspath` lies outside `R` (C-GATE-01 (d3), (d4), (e2)), whatever their realpath. A stricter owner rule ("no `..` segment at all") would move (l) into C-GATE-01's refusal set. |
| Q11 | (Round 2) `TIMEOUT after <n>s`: the flag's text as typed, or a canonical number? | As typed (C-GATE-09 (e)–(h)): `1.0`, `0.50`, `.5` and `1e0` print back as themselves, so the ledger line matches the command in the workflow log; a canonical form would silently rewrite `1.0` as `1`. |
| Q12 | (Round 2) When a stream exceeds its cap, keep the head or the tail? | The head (C-GATE-07 (j)–(n)): R-GATE-03 says "first N bytes", and the note `…[truncated N bytes]` says what followed was cut. A tail rule would need a spec change and a different note. |
| Q13 | (Review) The default timeout's report text runs only after 600 s, so no case observes it, and an int fallback would crash there (§2 residual). May a second probe subprocess, built like C-GATE-10 (e)'s, replace `subprocess.run` with one that raises `subprocess.TimeoutExpired` at once and then read the row? | Not assumed: Q8 grants the probe to C-GATE-10 (e) alone, so the gap stays a named residual. On a yes, one probe case with no `--timeout` would expect exit 1, one fail row, and a report that starts `TIMEOUT after 600s`. |
| Q14 | (Round 3) R-GATE-12 gives `pin` one shape. What does the key hold when several `--pin-input` flags are given, and does an error object carry it? | One flag: the object of 0.3. Several: a list in argv order, one object each (C-GATE-28 (m)). An error object of a `--pin-input` run carries `pin` too: the reading when the spec was read before the stop (`ledger_unwritable`, C-GATE-28 (q)), `null` when the stop came first (`input_missing` on the spec itself, (j)). A run without the flag never carries the key (C-GATE-12 (j)). If the owner wants one object always (`pin: {specs: […]}`), (m) changes alone. |
| Q15 | (Round 3) What does `pin.path` hold for each reason? | The normalized repo-relative name of the pinned file when a well-formed pin parsed and the name lies inside the repo (`added: true`, and `missing`: C-GATE-28 (a), (e), (i)); the pin's `<path>` text as written in the spec for `outside` (so the reader sees what the spec said, (f)); `null` for `unpinned`, `multiple` and `malformed` (no single path to report, (b)–(d2)). |
| Q16 | (Round 3) `--resume-only` on a miss: `ok: false` with exit 0? | Yes (C-GATE-27 (a), (c), (d); C-GATE-23 (f)): 0.3's rule (`ok` iff skipped or pass) makes a miss `ok: false`, and R-GATE-02 fixes exit 0 either way, so a caller reads `skipped` for the answer and `exit` for "the question was answered". If the owner wants `ok: true` on a miss, 0.3 and C-GATE-27 change together and `ok` stops meaning "green". |
| Q17 | (Round 3) R-GATE-11 edges: `python3 -c "…"`, `python3 -m <mod>`, `Python3`, `python3.14t`, a `-c` after `-I`? | `-c "…"` → the interpreter's basename (the spec's own example, C-GATE-11 (j), (j2): the `-c` text is code, not a file, and R-GATE-11 names the interpreter for it); `-m <mod>` → `<mod>`, the literal rule (the first later element without a leading `-`, C-GATE-11 (n)); the interpreter test is exact and case-sensitive on the basename (`python`, `python3`, `python3.<digits>`, each with or without `.exe`), so `Python3` and `python3.14t` are not interpreters and name themselves (C-GATE-11 (i), (i2)); no later element without `-` → the interpreter's basename ((k)). A spec change that special-cases `-c` or `-m` would re-pin (j)/(n) only. |
| Q18 | (Round 3) The superseded LOCKED tests (header table) go red when the build lands revision 2. Who retires them, and when? | Two steps, never the builder. (1) A round-3 test lane may retire a superseded locked test or fixture case when a named revision-2 requirement supersedes it, naming the test and the requirement in its commit; three lanes did (`5d69383`, `e526a7a`, `733ccc3`; header table, column "Retired by"). (2) What the lanes left (shared helpers, rows that cross claims: `K12`, `assert_k12`, `check_outcome`, `CHECKER_KEYS`, the workflow throw rows, the four inspection tests of the R-GATE-02 row) goes in one retire commit by the test author after the build is green on every revision-2 test; it deletes or re-pins each one and names the header-table row it closes. Until that commit `pytest` on the built driver reads those tests red by design, and a run where they stay green means the build still implements revision 1 on that point. |
| Q19 | (Round 4, inspection finding K-1) R-GATE-02's Pass/fail step for restored bytes: which copy command, and does a re-pointed link count? | Open; the inspector's default: copy out and back with `cp -p` both ways (the modification time survives, the change time moves), and a design input that is a symlink pointed away and back expects `inputs_changed`. No claim asserts the spelling: C-GATE-30 (d) and (g) hold the same two facts through `os.utime` and a link made again. Round 5: settled by revision 8 (K-1): the spec's Pass/fail line names both steps, and C-GATE-30 (5a) to (5c) run them as written. |
| Q20 | (Round 4, K-2) The frozen-copy question's reason and its residual list. | Open; the inspector's default: the reason names the platform fact (what a change time can show), and the residual adds "a middle link of a chain". The claims list that case as a residual (section 2) and assert nothing about it. |
| Q21 | (Round 4, K-3) The instant after the token-7 comparison and before the append. | Open; the inspector's default: it stays open and accepted in this slice. No case plants an edit inside one driver call (section 2, residual). |
| Q22 | (Round 4, K-4) E-GATE-03 says the detail names `ledger.py rebuild` for every out-of-step pair. | Open; the inspector's default: the design reads "names the repair that works" (the J-9 wording). The claims follow R-GATE-13 and J-9: C-GATE-29 (d2) expects no `rebuild` for a missing record. |
| Q23 | (Round 4, K-5) What if `spec` or a `design` entry names the report file itself? | Open; the inspector's default: the workflow throws before any agent when `spec` or a `design` entry normalizes to `<repo>/docs/inspections/<slug>-spec-inspection.md`. Not claimed: no scenario of C-GATE-25 passes such args, so a build may add the throw without turning a test red. Round 5: settled by revision 8 (K-5): the throw is a rule, claimed in C-GATE-25 (5a) with its known-good neighbours in (5b). |
| Q24 | (Round 4) R-GATE-09 has the relay return the driver's JSON and the process exit code. In which shape? | The driver's object with one more top-level key `process_exit` (an integer), as the stub of 0.7 answers. If the build nests the two (`{driver: …, process_exit: …}`), the stub answers of C-GATE-25 and C-GATE-32 change shape together and no expectation changes. |
| Q25 | (Round 4) Who retires the round-4 superseded locked assertions (header table), and when? | The Q18 rule: a round-4 test lane may retire a superseded case its own claim owns, naming the test and the revision-7 requirement in its commit; the shared helpers (`inspection_flags`, `assert_k13` on resume-only and inspection objects, `ERROR_TOKENS`, `PIN_REASONS`) go in one retire commit by the test author after the build reads green on every round-4 test. Never the builder. Until then those tests read red on a revision-7 build by design. Round 5: the same rule covers the round-5 superseded table: one retire commit by the test author after the build reads green on every round-5 test. |
| Q26 | (Round 4, K-6) When does the driver read the two change times, and what if that read fails? | Open; the inspector's default: in the same pass as the input's bytes and before them; a fault there counts as a fault before hashing (`inputs: []`, `input_hash` and `input_stamp` both `null`). Not claimed: no case can make `os.lstat` fail on a file that `open` then reads. Round 5: a rule since revision 8 (K-6): both values `null` together (C-GATE-02 (5c), (5d)); revision 9 adds that the order inside the pass binds nothing (L-6, Q39). A fault in the stamp read alone stays unplantable (section 2, residual). |
| Q27 | (Round 4, K-7) Should the driver refuse every report whose first line does not name the given status? | Open; the inspector's default: `report_unreadable` unless the first line, trimmed, reads exactly `verdict: <--status>`. The claims hold the narrower J-4 rule (refuse the other status on line 1): C-GATE-16 (4e) records an empty report and plants no report without a `verdict:` line that expects a refusal. On a yes, (4e)'s empty-report case and the round-3 report cases re-pin. Round 5: settled by revision 8 (K-7): the strict rule is the spec's and is claimed (C-GATE-16 round 5); the empty-report case sits in the round-5 superseded table. |
| Q28 | (Round 4) A dangling symlink at `.truth/ledger.jsonl` or `.truth/ledger.db`: token 5 or a file the append creates? | Unclaimed. Token 5 reads "exists and is no regular file after following links"; a dangling link reaches nothing. No case plants one. |
| Q29 | (Round 4) R-GATE-13 makes the driver read `ledger.db`. Which static rule replaces "no `sqlite3` opener"? | The claims' own default (C-GATE-15 (4c)): a `sqlite3.connect` call only in read-only URI form, an `open` on the record only for reading, every write rule unchanged. If the build reads the index through an import from `ledger.py`, the opener rule has nothing to match and the write rules still hold. Round 5 (D16): the default now also admits a `:memory:` connection and a scratch copy (C-GATE-15 (5a), Q46). |
| Q30 | (Round 4) N-9 and J-2 say "a stage that ends in `-inspection`". Does the stage `inspection`, or `tool:x-inspection`, end in it? | By the letter (`str.endswith("-inspection")` on the whole stage text): `inspection` and `inspection-x` do not, `tool:x-inspection` does (C-GATE-01 (4e), (4f)). |
| Q31 | (Round 4) J-4: how exact is "first line reads `verdict: ` followed by the other status"? | The first line, after `rstrip` of line-end characters, equals `verdict: pass` or `verdict: fail` exactly (lower case, one blank). The cases plant that exact form alone; `Verdict: FAIL` or leading blanks stay unclaimed. Round 5: replaced by the K-7 form: the line up to the first `\n`, blanks at both ends removed (`str.strip()`), equals `verdict: <--status>`; leading blanks pass, `Verdict: FAIL` refuses (C-GATE-16 (5f), (5h)). |
| Q32 | (Round 4) What does the detail after `input_unreadable: ` hold? | The repo-relative name of the first unreadable input in `inputs` order; the cases assert the prefix alone, and that the detail is non-empty. Round 5 (D18): the owner kept the sentence; C-GATE-02 (5a) and (5b) pin the name. |
| Q33 | (Round 4) Which open-question defaults of revision 7 carry a claim with a known-bad fixture (the J-7 rule), and which do not? | Claimed: N-1 (C-GATE-32 (d), (e), (i)), N-2 (C-GATE-25 (4b)), N-3 (C-GATE-29 (d2), (e), (l)), N-4 (C-GATE-29 (g)), N-5 (C-GATE-25 (4b)), N-7 (C-GATE-01 (4j)), N-9 (C-GATE-01 (4e)), J-2 (C-GATE-01 (4f)), J-3 (C-GATE-25 (4d), (4f)), J-4 (C-GATE-16 (4d), C-GATE-25 (4e), C-GATE-32 (g), (i)), J-5 (C-GATE-28 (4b)), J-6 (C-GATE-17 (4a)), J-8 (C-GATE-29 (l)), J-9 (C-GATE-29 (d2)), and the untagged defaults D12 (C-GATE-02 round 4, C-GATE-31), D14 (C-GATE-32) and D15 (C-GATE-25 (4c)). Skipped, each with its reason: N-6 and the relay's death after the row (G-5): "accepted in this slice"; N-8: a non-goal; the frozen copy (J-1): default "no", nothing to build, and the stamp side is C-GATE-30; J-7: the rule this row answers; the checker-mode hash gap and Q21's instant: accepted; a probe through the driver (G-6) and `PULL_OUTSIDE`: "not in this slice"; clustered options, the alias table, a self-rebuild, a pass-through of the checker's exit code, a refusal of a relative checker path, a JSON re-check of the stored report on a skip, one shared trim rule for workflow and driver (G-14): default "no" (the self-rebuild's refusal side is C-GATE-29 with M64). The seven findings K-1 to K-7 of the revision-7 inspection are open questions only (Q19 to Q23, Q26, Q27). Round 5: K-1, K-5, K-6 and K-7 became rules in revision 8 and carry claims (C-GATE-30, C-GATE-25, C-GATE-02, C-GATE-16); K-2 to K-4 stay open questions (Q20 to Q22). |
| Q34 | (Round 4) How exact are the `ledger_stale` details? | The prefixes are the spec's: `unreplayable line <n>: `, `duplicate <kind> id <n> at line <m>`, `no final newline after line <n>`. Beyond them the cases assert plain substrings: `rebuild`, `ledger.db`, `ledger.jsonl`, and `append` for the J-8 repair. If the build words the J-8 repair without `append`, C-GATE-29 (l) changes that one word. |
| Q35 | (Round 4) `internal_error: ` plus "the exception type": the bare class name or a dotted one? | Either: C-GATE-31 asserts that the detail holds the class's `__name__` as a substring (`OperationalError` matches `sqlite3.OperationalError`). |
| Q36 | (Round 5, ninth inspection M-1) R-GATE-02 says a `pass` row "that no inspection made" never lets the caller skip, yet the spec's own default (N-9) lets a hand-written row with `checker: inspection` and a model count as a hit. Which reading holds? | The inspector's default: "a `pass` row that names no model, or another checker, never lets the caller skip"; the same row written by hand with both values stays the spec's open question and reads as a hit. Claimed so: C-GATE-27 (5d). On the other answer that one case flips and nothing else moves. |
| Q37 | (Round 5, M-2) R-GATE-04 and R-GATE-07 state exit codes with no token-8 exception. | The inspector's default: each sentence reads "unless token 8 stops the run (R-GATE-05)", as R-GATE-03 does. Claimed so: C-GATE-31 (5c) (exit 2 with a `fail` row stored), (5e); C-GATE-13 round 5. |
| Q38 | (Round 5, M-3) R-GATE-13 says a record line never matches an index row "through a value that is no number". Every column? | The inspector's default: "through an `id` that is no number". C-GATE-29 (5a) plants the `id` alone; text columns still compare as text (round 4). |
| Q39 | (Round 5, M-4) R-GATE-02's L-6 note says no outcome depends on the read order, yet a write that lands inside the probe's own pass ends differently under the two orders. | The inspector's default: "since either order fails closed: no order lands a row on bytes the inspector did not read". The order stays unclaimed, and no case plants a write inside a pass (C-GATE-02 and C-GATE-30 round 5). |
| Q40 | (Round 5, M-5) What does `checker` hold when token 8 fires while the child still runs, and is the child killed? | The inspector's default: the driver kills the child; `checker` then holds `name`, `argv`, `exit` when it reaped the child, and `null` for each value the run did not learn. Unclaimed: no fixture plants a fault while a child runs (section 2, residual). The `checker` value after a failed start stays unclaimed too: C-GATE-31 (5d) asserts the token, the exit and the three `null`s. |
| Q41 | (Round 5, M-8 and L-4) R-GATE-07 states a mechanism, "reads and decodes the report file once". What can a test hold? | The inspector's default: the observable core is the predicate, "in every inspection row, the report's second line (the file's first), trimmed, reads `verdict: ` plus the row's status", claimed in C-GATE-16 (5m); "one reading, at token 4" stays a reading check of the build review. |
| Q42 | (Round 5, M-9) The spec's open-questions preamble says a default that became a rule left the list, yet four older entries keep one. | The inspector's default: "A widening default that became a rule left this list, or kept only its open part; an entry whose default a rule states keeps the other fix the owner may still pick". No claim leans on the preamble. |
| Q43 | (Round 5, M-6 and M-7) Which ninth-inspection items became cases, and how exact are the prompt clauses? | M-6b: a `model` of blanks only reads as a miss (C-GATE-27 (5c)); the rule's words "at least one non-blank character" carry it. M-6a: the first step of R-GATE-02's Pass/fail line is read with `--stage spec` (checker mode on `spec-inspection` is a usage refusal by N-9). M-7: the inspector prompt holds the replace, folder, no-other-file and same-verdict clauses (C-GATE-25 (5c)). The word lists of 0.8 are the claims' own: if a build words a clause with none of the listed words, widen the list in a claims delta; never drop the clause. |
| Q44 | (Round 5) K-7 edges the spec does not spell out: a byte-order mark, U+200B, an invalid byte, a bare carriage return, U+2028, a vertical tab inside line 1. | Read from the rule's own words: the line ends at the first `\n` alone; a blank is what `str.isspace()` accepts; decoding is UTF-8 with replacement. So a byte-order mark, U+200B and U+FFFD are no blanks and refuse, and `\r`, U+2028 or `\x0b` inside the line stay part of it and refuse (C-GATE-16 (5i), (5j)). Each fails closed: the inspector writes the line again, plain. If the owner wants a mark forgiven, (5i) changes alone. |
| Q45 | (Round 5, D17) Which number shapes of `id` replay? | The spec's own default (its open question): only a JSON integer in the signed 64-bit range; `1.0`, `1e0` and a larger integer refuse as `ledger_stale: unreplayable line <n>`. Claimed in C-GATE-29 (5c). If the owner admits whole floats, (5c) drops its first two cases. |
| Q46 | (Round 5, D16) With the ban gone, what does the static rule of C-GATE-15 still read red? | The claims' own default (C-GATE-15 (5a)): a `:memory:` connection and a scratch folder pass by name (every binding of the name has the exempt form); `ATTACH`, `VACUUM INTO`, a `dir=` argument, a copy aimed at the repository and any name with a second kind of binding read red. A build that passes such a value through a helper reads red until the default is widened in a claims delta; the spec stays silent on the route either way. |
| Q47 | (Round 5, L-1) How does the stub harness stand in for a file the inspector writes and the driver reads? | A file table in the harness (0.8): the inspector stub stores its text there, the relay stub plays token 4 on it, and the workflow script has no call that reads it. The spec's accepted residual stays outside every test: a stale report that states the same verdict lands a row (section 2). |

## 5. Fixture file convention (for the tests author)
One descriptor per claim at `fixtures/known-bad/C-GATE-NN.json`, house style (`fixtures/known-bad/
C-SPEC-01.json`): `{"claim": "C-GATE-NN", "why": "...", "cases": [{"name": "...", "setup": [<repo
mutations>], "flags": ["--stage", "spec", ...], "checker": ["$PY", "-c", "..."] | null, "inspection":
{"model": "...", "independent_of": "...", "status": "pass", "report_text": "..." | null} | null,
"env": {}, "cwd": "repo" | "elsewhere", "expect": {"exit": 2, "stdout_empty": true, "error_prefix":
null, "status": null, "ok": false, "skipped": false, "rows_added": 0, "report_prefix": null,
"report_equals": null, "sentinel": false, "stderr_contains": "usage"}, "why": "..."}]}`. `setup`
entries are small verbs the test interprets: `{"write": "docs/acme-spec.md", "text": "..."}`,
`{"mkdir": ".truth/ledger.jsonl"}`, `{"touch": ".truth"}`, `{"chmod": ".truth/ledger.jsonl", "mode":
"0444"}`, `{"ledger_gate": {"stage": "spec", "status": "pass", "inputs": [...], "report": "{}"}}` (an
oracle row through a `ledger.py` subprocess), `{"ledger_item": {"gate": 1, "text": "..."}}`,
`{"append_bytes": ".truth/ledger.jsonl", "text": "junk\n"}`. `$PY` in any argv expands to
`sys.executable`; `$REPO` to the repo's absolute path; `$SENTINEL` to a path under the repo the test
asserts on. The test builds `G` from 0.5, applies `setup`, runs `[sys.executable, "-I", SCRIPT,
"--repo", G, "--slug", "acme", *flags, "--", *checker]` (or the inspection flags), parses stdout whole,
reads the jsonl and sqlite back, and compares every `expect` field the case states — never only the exit
code (0.6). Every case carries a non-empty `why`. Known-good rows (`expect.exit: 0`, `rows_added: 1`
or `skipped: true`) sit in the same files so each fixture proves both directions of its claim. A claim
whose B_f is a sequence or a pair adds its own top-level keys (`sequence`, `pre_runs`, `pairs`,
`refusals`, …), each read by that claim's test and each carrying a `why`.
Static-walk claims (C-GATE-08, C-GATE-15 (c), C-GATE-25, C-GATE-26) use `{"mutate": {"file": "driver" |
"workflow", <one form>}}` cases. Forms: `"replace"` + `"with"` (every occurrence; the anchor must
occur), `"re"` + `"with"` (`re.subn`, must match; `"repeat": true` reapplies it until nothing matches),
`"append"`, `"prepend"`. Each mutated case names `expect.problem_contains`, a substring that one reported
problem must hold (a syntax error or an unrelated problem never counts as the kill), or, for the
C-GATE-25 parse case, `expect.node_ok: false`; one unmutated case (`"mutate": null`) has
`expect.walk_ok: true`. C-GATE-15 keeps its walk cases under `walk_cases`, beside its run `cases`. The
workflow parse needs `node` on `PATH` (skipped with a visible reason otherwise); C-GATE-11 (e) needs
`python3` on `PATH`.

**Round-2 fixture notes (2026-11-10).** New cases append to the `cases` list of their claim's descriptor
(C-GATE-01, -02, -07, -09, -16, -17) and run through that claim's existing parametrized test as new ids;
no existing case or test changes. `check_outcome` reads named keys only, so a case whose `expect` leans
on a key no code reads passes for nothing: a round-2 case may use a new key only once the tests agent has
added a reader for it and shown the kill (§2 Round 2). Keys and verbs the harness already has:
placeholders `$REALREPO $REPO $PYBASE $PY $SENTINEL $LATE $OUTSIDE` (`$OUTSIDE` = the directory that
holds the repo, cwd, home and oracle dirs, one level above `G`); setup `{"symlink": "<rel>", "target":
"<text>"}` (`<rel>` joins to the repo, so `../outside-link.md` lands under `$OUTSIDE`; the parent is
created; `<text>` is the link text with placeholders expanded) and `{"write_outside": "<rel under
$OUTSIDE>", "text": "..."}`; expect `inputs_oracle`, `inputs_len`, `error_prefix`, `jsonl_absent`,
`report_prefix`, `report_equals`, `report_template {a, truncated, e}` (for `BIG` only), `row_model`,
`seconds_min`, `max_wall`, `help_contains`, `stderr_contains`, `truth_dir`, `sentinel`. New for round 2:
`expect.report_mark: {"n": N, "m": M}` (C-GATE-07 (j)–(n); the reader builds `MARKREPORT(n, m)` from 0.5
and compares `report` whole), implemented as one new branch in `check_outcome` or as one new test over a
new top-level key `round2_cases`, the tests agent's choice; `two_run_cases.<name>` entries for the
C-GATE-02 sequences (free-form fields, one new test each, after the round-1 pattern
`c_hash_follows_bytes`); `probe_cases` under C-GATE-10 (`{"name", "extra_flags": [...], "expect":
{"timeouts": [600.0], "code": 0}, "why"}`), read by one new test that writes the probe of C-GATE-10 (e)
under `tmp_path`. Every new test keeps the `@claim C-GATE-NN` docstring tag and the claim id in its name,
so `claims_check.py` maps it. Suggested case names, so the map reads well: C-GATE-01
`d3_outside_link_into_repo`, `d4_outside_link_to_repo_root`, `e2_absolute_outside_link`; C-GATE-02
`g_dot_slash` … `l_leave_and_reenter`, `l2_mixed_spellings`, `m_file_link_keeps_name`,
`n_dir_link_keeps_name`, `o_link_and_target_two_rows`, `p_dangling_link_missing`; C-GATE-07
`j_mark_70000_0` … `n_mark_65536_0`; C-GATE-09 `e_timeout_1_0_text`, `f_timeout_0_50_text`,
`g_timeout_dot5_text`; C-GATE-10 `e_probe_default_600`, `e2_probe_timeout_7`, `e3_probe_timeout_1_5`;
C-GATE-16 `g_status_fail_text_says_pass`, `h_status_pass_text_says_fail`, `i_independent_of_trimmed`,
`j_case_kept_independent_of_trimmed`; C-GATE-17 `e_independent_of_spaced_cased`, `f_independent_of_upper`,
`g_independent_of_tab_newline`. Review (2026-11-10), appended the same way: C-GATE-01
`d5_outside_name_and_target_first_line`, `d2b_inside_link_outside_target_second_line`; C-GATE-09
`h_timeout_1e0_text`.

**Round-3 fixture notes (2026-11-10, spec revision 2).** Two new descriptor files, `C-GATE-27.json`
(`"checker": null` on every case, `"flags"` ending in `--resume-only`) and `C-GATE-28.json` (bodies named
from 0.5 through a setup verb `{"pinspec": "PIN_OK"}` that writes `docs/specs/a.md`, `pulls/a.json` and,
for (m), `b.md`/`pulls/b.json`), house style. New cases append to the `cases` list of `C-GATE-01`, `-02`,
`-06`, `-09`, `-10`, `-11`, `-12`, `-13`, `-14`, `-16`, `-17`, `-18`, `-19`, `-20`, `-23` under their
existing parametrized tests, or under a new test where the locked reader cannot express the assertion (a
new test keeps the `@claim` tag and the id in its name). C-GATE-25 and C-GATE-26 add a top-level key
`round3_cases` (same case shape as `cases`), read by new tests that apply each mutation to the revision-2
sample `WF_SAMPLE_R2` and the unmutated `real_workflow_r2` case to the real file through
`workflow_text_problems_r2` / `workflow_ledger_problems_r2`; the locked `cases`, `workflow_text_problems`,
`workflow_ledger_problems`, `WF_ARGS`, `GUARD_WINDOW` and the two revision-1 samples stay untouched. Every
round-3 case carries `"today": "RED" | "GREEN"` beside its `why` (0.6 Round-3 rule) and, for RED,
`"red_reason"`: the assertion expected to fail today and the value the tests agent saw. Keys the harness
needs a new reader for (each added by the tests agent with its kill shown, as in round 2): `expect.mode`,
`expect.pin` (an object, a list or `null`, compared whole), `expect.checker_name` (C-GATE-11), `expect.
resume_oracle: true` (compare `resume` key for key to a `ledger.py resume` subprocess on the same ledger
and inputs, C-GATE-27), `expect.inputs_oracle` extended to the pin set (C-GATE-28), `expect.stdout_equal_
to_previous` (C-GATE-27 (k)). The new helper `assert_k13` asserts the K13 key set, plus `error` or `pin`
when the case says so, and never touches `assert_k12`, `K12`, `CHECKER_KEYS` or `check_outcome` (locked,
header table); a round-3 case that goes through `check_outcome` still fails today on `assert_k12`, which
is the expected red for its key set. Suggested case names, so the map reads well: C-GATE-06
`c2_bad2_exit_1`, `d2_bad3_exit_1`, `e2_bad127_exit_1`, `j_bad2_force_exit_1`, `k_empty_stdout_pass`;
C-GATE-11 `f_pylink_python3_check_py` … `n_dash_m_platform`; C-GATE-12 `h_resume_only_k13` …
`l_resume_only_input_missing`; C-GATE-13 `e_report_before_ledger` … `h_resume_only_ledger_unwritable`;
C-GATE-17 `d2_force_with_inspection_refused`; C-GATE-18 `a2_second_inspection_records`,
`e_fail_after_pass_records`, `f_three_inspections`; C-GATE-20 `c2_inspection_twice`; C-GATE-25
`j_resume_only_misspelt` … `x_inspection_on_resume_only_line`, `real_workflow_r2`; C-GATE-26
`d_pull_pin_regex`, `d2_pull_pin_comment`, `e_pin_input_without_driver`, `real_workflow_r2`; C-GATE-27
`a_fresh_no_gate_yet` … `l_other_slug_no_gate_yet`; C-GATE-28 `a_pin_ok_two_inputs` …
`q_ledger_unwritable_pin_read`, and the B_o text case `test_C_GATE_28_checker_pin_regex_text_pinned`.

**Round-4 fixture notes (2026-11-12, spec revision 7).** A changed claim keeps its descriptor files and
gains one more, `C-GATE-NN.r4.json` (a lane may put its key in the name, `C-GATE-NN.<lane>.json`, as round
3 did), house style, with the top-level key `round4_cases`; C-GATE-15 adds `static_mutants_r4`, C-GATE-25,
C-GATE-26 and C-GATE-32 add `harness_base_args_r4`, `harness_scenarios_r4` and `harness_mutants_r4`. The
four new claims get `C-GATE-29.json` to `C-GATE-32.json`. No locked descriptor, case, helper or test
changes: a superseded one stays and reads red after the build (header table, Q25). Every round-4 case
carries `today` with the value `RED` or `GREEN`, a `why`, and for RED a `red_reason` (the assert expected
to fail today and the value seen). New setup verbs, each read by a round-4 test: `{"passrow": true}`,
`{"probe": true}` (stores `h` and `s` for the case's `$H` and `$S` placeholders), `{"rm": <rel>}`,
`{"chmod": [<rel>, <mode>]}`, `{"append_bytes": [<rel>, <text or hex>]}`, `{"truncate_last_newline":
<rel>}`, `{"db_exec": <one SQL statement>}`, `{"db_text": <text>}`, `{"ledger_rebuild": true}`,
`{"ledger_cli": [<ledger.py arguments>]}`, `{"rewrite_same": <rel>}`, `{"utime_restore": <rel>}`,
`{"chmod_same": <rel>}`, `{"relink": <rel>}`, `{"scripts_copy": "plain"}` and `{"scripts_copy": "raising",
"statement": <text>}`. New expect keys: `key_set` (a list, compared as a set with `==`), `stamp_oracle:
true`, `truthsnap_equal: true`, `error_prefix`, `detail_holds` and `detail_lacks` (lists of substrings),
`no_traceback: true`, `scripts_listing_equal: true`, `twin` (an argv that must end in one JSON object).
The round-4 helpers (`assert_ks`, `INSPECT`, `PROBE`, `STAMP`, `TRUTHSNAP`) are new names beside the
locked ones. Every new test keeps the `@claim C-GATE-NN` docstring tag and the claim id in its name.
Suggested lanes for the tests round, each claim in one lane: the command line (C-GATE-01); unreadable
inputs and pins (C-GATE-02, 28); the checker's bytes and name (C-GATE-07, 11); the object and the token
order (C-GATE-12, 13, 31); the two stores (C-GATE-29, 15, 21, 08); the stamp and the inspection row
(C-GATE-30, 16, 17, 27); the scripts folder and the carry (C-GATE-19 and the nine carry claims); the
workflow (C-GATE-25, 26, 32).

**Round-5 fixture notes (2026-11-12, spec revision 9).** A claim with round-5 cases gains one more descriptor,
`C-GATE-NN.r5.json`, with the top-level key `round5_cases` (a lane may put its key in the name, as before);
C-GATE-15 adds `static_mutants_r5`; C-GATE-25, C-GATE-26 and C-GATE-32 use `C-GATE-NN.workflow.r5.json`
(C-GATE-32: `C-GATE-32.r5.json`) with `harness_base_args_r5`, `harness_scenarios_r5` and `harness_mutants_r5`.
No locked descriptor, case, helper or test changes: a superseded one stays and reads red after the build
(round-5 superseded table, Q25). Every round-5 case carries `today`, a `why`, and for RED a `red_reason`. New
setup verbs: `{"report_bytes": <escaped byte string>}` (the report file, written in binary mode),
`{"cp_p_out_and_back": <rel>}` (two real `cp -p` subprocesses), `{"ln_s": [<link>, <target>]}` and
`{"relink_via": [<link>, <other>, <first>]}` (real `ln -s` and `rm` subprocesses),
`{"record_id": <verbatim JSON>}` (rewrites the `id` value of record line 1),
`{"scripts_copy": "stored_raise"}` and `{"scripts_copy": "poisoned_return"}` (0.8), `{"tmpdir": true}` (a
fresh folder exported as `TMPDIR`), and `ledger_gate` with `checker` and `model` values. New expect keys:
`states: true` (the test's own `FIRSTLINE` check on the fixture's bytes, asserted before the run),
`stored_report_oracle: true` ((5m) of C-GATE-16), `l2_miss: true` (the miss object of C-GATE-27),
`record_gate_lines`, `index_gate_rows`, `then` (a follow-up run with its own expect block),
`tmpdir_empty: true`, `one_of` (a list of whole expect blocks, C-GATE-31 (5f) alone). New harness keys:
`file_table`, `inspector` (`verdict`, `stores`, `free_text`), `relay: "plain" | "flipping"`. The round-5
helpers (`VL`, `FIRSTLINE`, the stating-report writer, the two stored-fault plants, the file table) are new
names beside the locked and round-4 ones. Every new test keeps the `@claim C-GATE-NN` docstring tag and the
claim id in its name. The `resume` lane (reviewed 2026-11-12) adds to its four descriptors a top-level key
`lane_faults`, a map from a lane fault id (`RS1` to `RS26`: a fault of the driver that no mutant of section 2
plants) to its text, and the lane's test asserts that each lane fault sits in some case's `teeth`; every case
carries `teeth`, the mutants of section 2 and the lane faults that turn it red, and a scratch copy of the
driver with that fault planted proves each name. C-GATE-27 cases add `kind`, `planted_rows` (id, checker and
model of each row the setup plants, asserted against both stores before the run), `between` and, for (5h),
`steps` (per step `plant`, `planted_rows`, `inspect_on_last_answer` and `expect`); its setup verbs:
`ledger_gate` (with `checker`, `model`, `slug`, `stage`, `status` and `inputs`) and `inspect_passrow`; its
expect block holds `skipped`, `ok`, `resume`, `ledger_skip`, `ledger_reason` and `gate_id`.

Lanes for the round-5 tests round, over the changed and new cases alone; each claim sits in one lane, and each
lane writes one new file `skills/pipeline/scripts/test_gate_phase_r5_<key>.py`:

| Lane key | Claims | Cases |
|---|---|---|
| `report` | C-GATE-16, C-GATE-17 | the verdict-line rule: C-GATE-16 (5a) to (5p) with M80 to M91; the C-GATE-17 carry with a stating report |
| `resume` | C-GATE-27, C-GATE-30, C-GATE-02, C-GATE-18 | the inspection-row test: C-GATE-27 (5a) to (5h), 31 cases, with M92 to M98 and the lane faults RS1 to RS4 and RS11 to RS26; the `cp -p` and link steps: C-GATE-30 (5a) to (5d), 3 cases, with M99 and the round-4 M68, M69 and M70c; the unreadable-input detail and the paired `null`s: C-GATE-02 (5a) to (5e), 10 cases, with M100, M101, the round-4 M59 and M78, and the lane faults RS5, RS6 and RS10; C-GATE-18 (5a), (5b), 11 entries, with M91 and the lane fault RS9 |
| `fault` | C-GATE-31, C-GATE-29, C-GATE-15, C-GATE-14, C-GATE-19, C-GATE-20 | faults behind a stored row: C-GATE-31 (5a) to (5f) with M102 to M106; an `id` that is no number: C-GATE-29 (5a) to (5e) with M107 to M110; the amended static default and the temp-folder pin: C-GATE-15 (5a), (5b) with M111; the carries of C-GATE-14, 19 and 20 |
| `workflow` | C-GATE-25, C-GATE-26, C-GATE-32 | K-5 and the inspector-written report: C-GATE-25 (5a) to (5g); C-GATE-26 (5a) to (5c); C-GATE-32 (5a) to (5c); mutants M112 to M127 on `WF_SAMPLE_R9` |

C-GATE-12 and C-GATE-13 changed in wording alone and sit in no lane: the cases they point to belong to the
lanes above.

Round 5 adds no claim id, so this claims-only commit has no exception to use: the regenerated map reads
`ok: true`, with 32 claims, 18 test files, three source pins and an empty `source_drift`. The round's tests
commit adds four test files and the `r5` descriptors and must keep `ok: true`. Since round 4b the committed
map carries its paths from the repository root (`plugins/truth-loop/…`): the command above runs with
`--root <the repository root>`, the claims, fixtures and map paths given in full, and one `--tests` value per
test file; this round regenerates the map the same way.

The claims map `docs/specs/gate-phase-claims-map.json` comes from `python3 -I
skills/truth-telling/scripts/claims_check.py --root . --claims docs/specs/gate-phase-claims.md --tests
skills/pipeline/scripts --test-glob 'test_gate_phase*.py' --fixtures fixtures/known-bad --id-pattern
'C-GATE-[0-9]+' --map-out docs/specs/gate-phase-claims-map.json`, run from the plugin root (the folder
that holds `skills/`, `docs/` and `fixtures/`). Round 4 corrects two points of this paragraph's older
text: the tests argument names the folder and a glob, since the tests sit in ten lane files, and the
committed map carries its paths relative to the plugin root (`skills/pipeline/scripts/test_gate_phase.py`,
no prefix), as the committed map at `8cde5ea` already did; a run from another root would change every path
line. The fixtures dir is shared, so under the default id pattern the other claims docs' descriptors
(`C-AGN-*`, `C-CFG-*`, `C-LEDGER-*`, `C-SPEC-*`) read as `unknown_ids` here; this doc must not define them
and its tests must not cite them. Every map run must report `ok: true` once the round's tests exist: no
orphan claim, test or descriptor, and no drift in the three source pins above. One exception per
claims-only commit, by design: that commit regenerates the map before its tests round, so the map reports
`ok: false` with `orphan_claims` and `missing_known_bad` both naming the new ids and every other finding
empty, `source_drift` included; the tests round's commit must bring it back to `ok: true`. Round 3's new
ids were `C-GATE-27` and `C-GATE-28`; round 4's are `C-GATE-29`, `C-GATE-30`, `C-GATE-31` and `C-GATE-32`.
The map also pins this doc's sha256, so every edit to this doc (this round included) is followed by that
command in the same commit; the map is never hand-edited.
