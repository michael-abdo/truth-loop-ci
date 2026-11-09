# Product Development Pipeline (truth-loop v2) — the resumable pipeline

Branch `truth-loop/v2`, worktree `.claude/worktrees/truth-loop-v2`. v1 (`main`, "Truth-Telling")
stays installed and runs Thursday 2026-11-12. Nothing here touches `main` or the installed cache
until Mike says so. The plugin takes the name **Product Development Pipeline** at merge.

Spine: `REDACTEDprojects/REDACTED/PIPELINE.md` (REDACTED tree; Mike's "Master" sketch, 2026-11-09). Five
invariants: Trail · Inspect · Red · Gate · Validate. Deep doctrine stays in
`skills/truth-telling/references/TRUTH-TELLING-DESIGN.md`.

## Shape (Mike's wording)

```
Stakeholders/MCPs (Read) → Mike (Process, Research) → Design Docs → Agents: Spec → Agents: Claim
→ Agents: Test → Agents: Build → Codebase → Staging → Mike Test → Demo to stakeholders
   loops:  Design Docs ⟲ Sign-off from stakeholders
           Spec ⟲ Validate formulas match current dashboards
           Staging ⟲ Openclaw validate UI
   v1 covers Claim → Test → Build → Codebase; everything else = v2
```

- **A, grow in place:** `claims_check --spec` (requirement ↔ claim), fixtures join the handoff hash
  set, tests lens gets the "test-gaming" line, review checklist gets the spec checklist.
- **B, add stages at the edges:** `specify` (spec writer + human-verifiable pass/fail per element +
  different-model inspection + dashboard-match check), `stage` (deploy + openclaw runs the pass/fail
  checks), `validate` (sign-off rows at Design Docs and Demo), `trail` (orphans + pills, generated).
- **Resumable:** one workflow, `skills/pipeline/scripts/pipeline.workflow.js`, one phase per stage.
  Before each phase it asks the ledger `resume --stage S --input <every upstream artifact>`.
  `skip: true` → the phase's prior result stands. Any upstream byte change re-runs that stage and
  every stage below it, because each stage's inputs include the artifacts above it.

## The ledger (`skills/pipeline/scripts/ledger.py`)

| Where | What | Git |
|---|---|---|
| `<repo>/.truth/ledger.db` | SQLite index: artifact, gate, link, item, signoff | ignored |
| `<repo>/.truth/ledger.jsonl` | append-only record of every write; `rebuild` replays it | committed |

Why both: SQLite answers questions fast (resume point, orphans, pills); the jsonl survives clones,
merges cleanly, and makes the db disposable. Claims: `docs/specs/ledger-claims.md` (C-LEDGER-01…06),
tests `skills/pipeline/scripts/test_ledger.py`, fixtures `fixtures/known-bad/`.

| Table | Row = | Serves |
|---|---|---|
| artifact | a file at a sha at a stage | Trail |
| gate | one checker run: stage, pass/fail, hash of inputs on disk, model | Gate, Inspect, resume |
| link | element→requirement→claim→test→commit edge, pinned | Trail |
| item | one inspection finding, open/closed | Inspect (open items block resume) |
| signoff | owner verdict on an element against its decision | Validate |

Derived, never stored: `pills` (verified = ship gate passed · validated = latest signoff yes) and
`orphans` (empty trail → `unknown`, never zero).

## Build order
1. ✅ ledger.py + claims + tests + fixtures (13 tests, claims_check ok, 4 planted faults go red)
2. `spec_check.py`: requirement ids (`R-<AREA>-NN`), non-goals, open questions, element ids cited, one human-verifiable pass/fail per element
3. `claims_check --spec`: every requirement ↔ ≥1 claim
4. `write_handoff` hashes `fixtures/known-bad/**`; `check_handoff` re-checks them
5. `dashboard_match.py`: MCP (Read) pulls today's numbers into a hash-pinned fixture; spec formulas must reproduce them
6. `pipeline.workflow.js`: phases design-signoff → spec → dashboard-match → claim → test → review → handoff → build → codebase → staging (openclaw) → mike-test → demo → trail, each behind `resume`
7. skills `specify`, `pipeline`, `stage`, `trail` as thin wrappers; `truth-telling` and `execute` keep working alone
8. dogfood: run the pipeline on the pipeline; rename plugin → Product Development Pipeline, `plugin.json` 2.0.0; README = spine
