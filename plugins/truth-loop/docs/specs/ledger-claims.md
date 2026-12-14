# Ledger claims — the resumable pipeline's record (truth-loop v2)

Written against this plugin's `PIPELINE.md` → "The ledger" (draft 2026-11-09; pin it once that
section freezes). Scope: `skills/pipeline/scripts/ledger.py`. Tests: `skills/pipeline/scripts/test_ledger.py`.
Known-bad fixtures: `fixtures/known-bad/C-LEDGER-NN.json`.

#### C-LEDGER-01 · Replay fidelity
Every write appends exactly one line to `.truth/ledger.jsonl`. `rebuild` from that file alone
reproduces every table row. Violation: a dump after rebuild differs from the dump before.
B_f: a jsonl missing one line → dumps differ. Tautology closed: the test compares full dumps, not counts.

#### C-LEDGER-02 · Resume skips only on identical bytes
`resume` returns `skip: true` only when the latest gate for (slug, stage) passed AND the sha256 of
every input file on disk matches the gate's recorded inputs. Any changed byte, missing file, or open
finding on that gate → `skip: false` with a reason. B_f: one input edited after a pass.

#### C-LEDGER-03 · Hashes come from disk, never from a caller
`gate` and `resume` accept paths only; no flag or field takes a hash. A missing input → exit 2, no row
written. B_f: a gate call on a path that does not exist.

#### C-LEDGER-04 · Latest gate wins
A `fail` gate recorded after a `pass` on the same inputs makes `resume` say `skip: false`.
B_f: pass then fail, same inputs.

#### C-LEDGER-05 · Pills derive, never set
`verified` = latest `codebase` gate for the slug passed (C-CODE-08 of `infra-codebase-claims.md` superseded the earlier `ship` reading). `validated` = latest signoff for the element says
yes. No command sets a pill; the CLI rejects an unknown `set-pill` command (exit 2). B_f: a signoff
`no` after a `yes` → validated false.

#### C-LEDGER-06 · Empty trail reads unknown
`orphans` with zero links returns `status: unknown`, never `ok` with zero orphans. With links, every
trail node lacking its upstream or downstream neighbour appears once per missing side. B_f: an
element linked to a requirement that reaches no claim.
