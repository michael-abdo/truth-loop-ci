# Round 4: audit of reviewer-written claims (gate-phase-r4b)

**What ran.** Step 3c (`claims-recheck`, Fable) read the claim hunks the Sonnet review lanes wrote: 86 hunks, +1426 / -313 in `docs/specs/gate-phase-claims.md`, 18 of them wording only. Read-only; quotes come from spec revision 7.

**Result.** 35 entries: 29 SUPPORTED, 6 INVENTED, 0 CONTRADICTS. Tests can say NO for 33 of 35. Handoff `7e5ec0f` (2151 ids, 515 red by design, `check_handoff.py` ok) carries `independence_ok: false` because of the two entries whose tests cannot say NO.

## Owner decisions (the default stands until the owner answers)

| # | Entry | Question | Default | Why |
|---|---|---|---|---|
| D16 | C-GATE-15 "Consequence for the build" | The claim bans an in-memory database (`:memory:`) and a scratch `Ledger.rebuild` for the record/index check. The spec bans neither, so the claim fixes the build's design; no case plants `:memory:`. | drop the ban; the delta round removes the sentence | claims follow the spec; the ban guards no observable rule |
| D17 | C-GATE-29 e15 | A record line with `"id": true`: JSON types say "no integer" (refuse, `ledger_stale: unreplayable`), while `ledger.py rebuild` binds `true` as id 1. | refuse (JSON-type reading, as claimed) | fails closed; the next spec revision adds the line |
| D18 | C-GATE-02 | The `input_unreadable` detail names the first unreadable input in `inputs` order; the tests check only the prefix and a non-empty detail. | keep the sentence; the delta round pins it in a test | makes the test able to say NO |
| D19 | C-GATE-16, C-GATE-25 | Three reviewer readings: the `report_unreadable` detail equals the path as passed; a CR after `verdict: fail` still refuses; `inspector_model: ""` throws instead of falling back to `opus`. | keep, as claimed | each fails closed and has a red case |

## Weak spots named by the recheck

- The stamp lane (C-GATE-16, 17, 27, 30) reads red today for one shared cause (no `input_stamp`, no `--expect-*` flags), so red alone proves little there; the recheck judged those by reading the assertions. The build's verifier re-runs their mutants once the lane turns green.
- GREEN-today pins (C-GATE-07, 08, 15 text rules, C-GATE-29 `at` cases) rest on mutation runs one reviewer made alone.

## Next

Spec revision 8 (K-1..K-7) changes R-GATE-02, 05, 07 and 09. A small delta truth round amends the claims that cite them, applies D16 and D18, re-pins the claims doc to revision 8, and tests the changed cases before the build.
