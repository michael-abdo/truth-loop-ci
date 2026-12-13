# Pipeline gaps (I2 spec, I4 merge run, staging UI check) — design elements

Draft, revision 1 (2026-12-12). Unsigned. Nothing here builds yet.

Closes three gaps that `PIPELINE.md` still lists: I2 "Missing for spec", I4 "Open: no merge gate run", and
the staging box marked new ("Openclaw validate UI", `openclaw run 🆕`). Each element reads what exists first,
names the real remaining hole, gives a pass/fail a person can check, and leaves no open question without a default.

Read for this note: `skills/pipeline/scripts/gate_phase.py` (`--inspection` mode), `pipeline.workflow.js`
(phases `spec`, `spec-inspection`, `dashboard-match`), `codebase_gate.py`, `skills/execute/scripts/check_handoff.py`,
`skills/stage/SKILL.md` with `qa_check.py`, `qa_owner.py`, `qa_kit.py`, `docs/design/staging-qa-design.md`
(signed 2026-11-21), and `ff_gate_junit.py` (the v2 fast-forward gate; it lives in the CI worktrees under
`.github/scripts/`, not in this plugin).

## What exists today (read from the files, 2026-12-12)

| Gap | PIPELINE.md says | The files say |
|---|---|---|
| I2 on spec | "Missing for spec" | Built. `pipeline.workflow.js` runs `spec-inspection` after `spec`; `gate_phase.py --inspection` records a reader's verdict with `--model` and `--independent-of`; dogfood runs 1-12 (`PIPELINE.md:247-254`; `.truth/ledger.jsonl` rows 131-178) failed and passed it. The line is stale. What stays open: nothing stops a later box from starting when a spec has a `spec` pass row but no `spec-inspection` pass row on the same bytes. |
| I4 merge run | "no merge gate run" | `codebase_gate.py drive` gates one commit (proof read, rehash, descent, every id green) and writes a `codebase` row. `ff_gate_junit.py` decides the v2 fast-forward from raw junit. Nothing ties the two: a fast-forward can pass `ff_gate_junit.py` with no `codebase` pass row for that tip, and no step re-runs `check_handoff.py` at the merge commit. |
| Staging UI check | "openclaw run 🆕", CONFORMANCE BOX-09, BOX-10, LOOP-PURPLE "missing" | The design is signed (E-STAGE-01..11) and the scripts exist (`qa_check.py`, `qa_owner.py`, `qa_kit.py`, `stage_*`, skill `stage`). The loop box stays unproven: no recorded run of the skill on a real build. `pipeline.workflow.js` already holds a `Staging` phase (`skills/pipeline/scripts/pipeline.workflow.js:14`) and handles `staging` and `mike-test` behind the `qa` arg (`:187-190`, `:480`, `:551-606`). The 🆕 flag overstates the gap; the missing part sits in the run. |

## Elements

#### E-GAPS-01 · A spec moves on only with an inspection pass on its own bytes
Cites I2 (PIPELINE.md), E-GATE spec rules, the severity rule (block only on contradiction, fail-open,
untestable). Decision: add one read-only check, `spec_inspected`, to the box order. It reads the ledger and
passes only when the newest `spec` row is a pass and a `spec-inspection` pass row exists with the same
`input_hash`, and that row's model differs from its `independent_of` model and both names are non-empty.
Any later box (`dashboard-match`, claim, design sign-off) calls it first and stops on a miss. The same PR that
adds it fixes the stale PIPELINE.md I2 line to "✅ for spec, claims, tests, code". Why this one: the inspection
phase exists, so a second inspector would repeat work; the hole sits between the row and the next box.
What the other costs: a new inspector duplicates the dogfooded one; leaving the line stale hides a built gate.
What this one costs: one more read of the ledger per box start. Pass/fail: the owner runs the check on two
copies of one spec ledger. Copy A holds a `spec` pass and a `spec-inspection` pass on equal hashes: the check
prints `spec_inspected ok` and exits 0. Copy B drops the inspection row (or edits one byte of the spec after
it): the check prints `spec_not_inspected` and exits 1, and the next box does not start. Default: the check
reads `ledger.jsonl` through `ledger.py`, never `ledger.db`.

#### E-GAPS-02 · A merge gate run: re-run the locked tests at the merge commit and bind it to the fast-forward
Cites I4 (PIPELINE.md), E-CODE-01..06, `ff_gate_junit.py`. Decision: add a `merge-gate` mode to the existing
fast-forward flow, not a new gate. Before `ff_gate_junit.py` may exit 0 for a tip, a fresh run at that exact
tip must hold: `check_handoff.py` exits 0 (locked tests, claims map and known-bad fixtures re-hashed), and
`codebase_gate.py drive` holds a pass row whose `commit` equals the tip sha. `ff_gate_junit.py` gains one
refusal reason, `no_codebase_row_for_tip`, and keeps every refusal it has. It stays the only script that may
allow a fast-forward. Why this one: both halves exist, so this joins them with one equality (row commit =
tip); a second gate would split the verdict. What the other costs: a separate merge script makes two gates
that can disagree; leaving it open keeps I4 as a claim with no merge-time run. What this one costs: one more
refusal in a script the CI shards already depend on, so its tests need a new known-red case first. Pass/fail:
the owner picks a tip with a `codebase` pass row: `ff_gate_junit.py` exits 0. He then edits one byte of one
locked test on a copy and asks again: `check_handoff.py` exits 1 and the gate exits 1 naming the drift. A third
copy has no row for the tip: exit 1 with `no_codebase_row_for_tip`. Default: the run uses the runner
`.truth/pipeline.toml` names for the tier (sharded runs count only as the merge check, never one shard).
Default: this design touches no CI file; the CI hook-up goes in the build step as its own reviewed PR.

#### E-GAPS-03 · Staging: one recorded real run of the stage skill
Cites E-STAGE-01..11 (signed 2026-11-21, not reopened), LOOP-PURPLE, BOX-09, BOX-10, V5. Decision: no new
design for the checks; two steps close the gap. (1) Pick one small slug with a check file of 3 to 5 checks
and a deployed build in a non-prod environment the config names. (2) Run the `stage` skill once end to end
through openclaw: lint, build read, ring 1 gate row `staging`, ready list. After one clean recorded run, PIPELINE.md drops the 🆕 flag on that box and
CONFORMANCE rates BOX-09 and LOOP-PURPLE from the run, not from the words. Why this one: the design and the
scripts already passed their own reviews; the missing proof is one real run. What the other costs: a fresh
design repeats 11 signed elements; more wiring adds nothing, since the phases already exist. What this one costs: one
openclaw run on a real UI and a test slug's check file. Pass/fail: the owner reads the ledger and sees a
`staging` row with `status=pass`, a `build_id` equal to the deployed build's id, and one screenshot plus one
text file per check under `.truth/qa/<slug>/staging/run-<n>/`. He then edits one expected value in the check
file and re-runs: the `staging` row turns red or stale (hash changed), never a silent pass. A tab that stays
open after the run, or a run in a profile the config does not name, fails the check. Default: the first slug
is the plugin's own dashboard page, not a customer product. Default: the owner test (ring 2) stays out of the
first run; ring 1 alone proves the loop box, and the owner test gets its own first run after.

## Non-goals
- No code in this slice; each element names what the build step adds.
- No change to a signed design (staging-qa, gate-phase, infra-codebase). A fix to those goes through re-sign.
- No new inspector model rule; I2 keeps its severity rule as written.
- No CI file, no deploy, no touch of prod.

## Open questions (each with the default this design assumes)
1. **Where `spec_inspected` lives (E-GAPS-01):** Default: a subcommand of `gate_phase.py`, since it already owns
   the inspection row shape; no new script.
2. **Stale PIPELINE.md lines (E-GAPS-01, E-GAPS-03):** Default: fix the text in the same PR as the check or the
   run that earns it, never earlier.
3. **Which tier the merge run uses (E-GAPS-02):** Default: the tier of the handoff; a tier with no runner
   proof refuses, as `codebase_gate.py` does today.
4. **Where `ff_gate_junit.py` gets the `codebase` row (E-GAPS-02):** Default: it reads `ledger.jsonl` through
   `ledger.py`; the ledger path is a new required arg, and a missing one exits 2.
5. **Which environment the first staging run uses (E-GAPS-03):** Default: the one the config names as
   non-prod; no run when none exists (report it, never fall back to prod).
6. **Retry on a failed first staging run (E-GAPS-03):** Default: one fresh run after a fix; a second red goes
   to the owner as a pick, never a third silent run.
7. **This design's own elements:** the dashboard lint wants a shape per element, E-GAPS-01..03 here. Default:
   yes, tracked with the build dashboard design's open question 13.
