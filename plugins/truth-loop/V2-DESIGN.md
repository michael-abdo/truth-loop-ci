# truth-loop v2 — the resumable pipeline

Branch `truth-loop/v2`, worktree `.claude/worktrees/truth-loop-v2`. v1 (`main`) stays installed
and runs Thursday 2026-11-12. Nothing here touches `main` or the installed cache until Mike says so.

Spine: `REDACTEDprojects/REDACTED/PIPELINE.md` (REDACTED tree). Five invariants: Trail · Inspect · Red ·
Gate · Validate. Deep doctrine stays in `skills/truth-telling/references/TRUTH-TELLING-DESIGN.md`.

## Shape

```
conversation → decision → element → spec → claims → tests+handoff → code → merged → sign-off → pills
                                   ▲ new    ▲ v1    ▲ v1            ▲ v1    ▲ v1      ▲ new      ▲ new
```

- **A, grow in place:** `claims_check --spec` (requirement ↔ claim), fixtures join the handoff hash
  set, tests lens gets the "test-gaming" line, review checklist gets the spec checklist.
- **B, add stages at the edges:** `specify` (spec writer + different-model spec inspection),
  `validate` (owner sign-off row), `trail` (orphans + pills, generated).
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
2. `spec_check.py`: requirement ids (`R-<AREA>-NN`), non-goals, open questions, element ids cited
3. `claims_check --spec`: every requirement ↔ ≥1 claim
4. `write_handoff` hashes `fixtures/known-bad/**`; `check_handoff` re-checks them
5. `pipeline.workflow.js`: phases specify → claims → tests → review → handoff → build → ship → validate → trail, each behind `resume`
6. skills `specify`, `pipeline`, `trail` as thin wrappers; `truth-telling` and `execute` keep working alone
7. dogfood: run the pipeline on the pipeline; `plugin.json` → 2.0.0; README = spine
