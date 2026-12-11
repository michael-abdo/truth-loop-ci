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

#### C-LEDGER-07 · A promote row appends once, from checked inputs
`ledger.py --repo R promote --sha SHA --run-id ID` writes exactly one `promote` row and one
`ledger.jsonl` line: stage `promote:prod`, the sha, the run id, the time. It needs no `--slug`
(a promote marks the repo). `SHA` must be 7-64 lowercase hex and `ID` non-empty without whitespace;
anything else → exit 2 and no row, no line. A second promote adds a second row; no command updates or
deletes one. `rebuild` replays promote rows, so a dump after rebuild equals the dump before (C-LEDGER-01
holds with the table in the dump). B_f: a promote with sha `zzz`, and one with an empty run id.

#### C-LEDGER-08 · The live word fails closed
`ledger.py --repo R live` prints `{"live": "live"|"unknown", ...}`. `live` needs a readable promote
row; the word carries the latest row's sha, run id and time. Every other case reads `unknown`: no
`.truth` folder, no ledger files, a corrupt db, a corrupt jsonl, a promote row with a malformed sha or
run id, or a valid ledger with no promote row. The word `not live` never appears. Exit 0 on `live`,
1 on `unknown`. The reader writes nothing: it creates no `.truth` folder, db or jsonl and changes no
byte of an existing ledger. B_f: a repo with no ledger; a db file of garbage with no jsonl; a jsonl
holding a promote line with sha `zzz`.

#### C-LEDGER-09 · The live word answers from the jsonl when the db fails
With `ledger.db` missing, unreadable or without a `promote` table, `live` reads `ledger.jsonl` and
gives the same word as the db would (a fresh clone resumes). When the db and jsonl both fail, the
word reads `unknown`. B_f: a clone holding the jsonl alone with a promote line → `live`; the same
clone with that line deleted → `unknown`.

#### C-LEDGER-10 · The live word answers in under 50 ms
`ledger.live_word(repo)` (no `Ledger` object) on a db holding 2000 gate rows and one promote row
returns in under 50 ms (median of five calls, in process). B_f: a reader that rebuilds the db on
every call.

#### C-LEDGER-11 · A promote row is evidence only
A promote row changes no pill, no `resume` answer and no `orphans` answer (C-LEDGER-02, 05, 06 stand
as written). B_f: a promote that flips `verified` or `validated` to true.

Changed claims: none. C-LEDGER-01 to 06 stay as written; C-LEDGER-01's "every table row" now covers
the `promote` table with no text change.
