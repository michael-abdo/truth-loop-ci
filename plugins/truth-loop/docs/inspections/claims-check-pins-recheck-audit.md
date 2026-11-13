# claims-check pins: audit of reviewer-written claims

**What ran.** Step 3c (`claims-recheck`, Fable) read the claim hunks the Sonnet review lane wrote in `docs/specs/claims-check-claims.md`: 17 hunks, +138 / -21, 3 of them bookkeeping only. Read-only; the spec is the change request in the claims doc header plus today's `claims_check.py`.

**Result.** 28 entries: 25 SUPPORTED, 3 INVENTED, 0 CONTRADICTS. Tests can say NO for 22 of 28 (the other 6 hold records, notes or declared gaps). A prototype fix written from claims 0.2-0.5 passes 244 of 244; today's script fails 188 of them, as designed.

## Owner decisions (the default stands until the owner answers)

| # | Entry | Question | Default | Why |
|---|---|---|---|---|
| D20 | C-PIN-01 candidate rule | Any line that starts `source:` and holds no full pin becomes a finding. A scan of 935 claims files outside the plugin found 159 such lines (prose `Source:` lines, code like `source: string \| null`); 0 in the plugin's own docs. | narrow the candidate: a line counts only when it starts with `>` or `sha256` sits on it or the next line (0 of the 159 trip; 1015 good pins still parse) | keeps the drift check closed for real pins without failing other projects' docs |
| D21 | C-PIN-01 (z) | A first line of U+FEFF (byte-order mark) plus a full pin stays no candidate: the pin drops in silence, exit 0. The test also forbids every fail-closed fix. | reverse: a leading U+FEFF counts as a blank, so the pin parses and its drift gets checked | the bound behaviour equals the failure the change request exists to stop; exposure today 0 of 7 real docs |
| D22 | Q6 | Upper- or mixed-case hex: today `re.I` admits it and the compare then reports a false `changed`; the claims read it as a malformed pin. | keep the claims' reading (malformed pin) | both fail closed; the finding names the real cause |
| D23 | 0.7, section 4 | Two-claims-file cases run once with no variant; stderr sits outside the contract. | keep | sensible defaults; no observable rule depends on them |

## Defects the recheck found in the reviewer's own parts

1. C-PIN-04 "Mutants" line says NFKC kills row (c2). False: only C-PIN-01 (x) kills it. Fix the line.
2. C-PIN-03 (o) "no cap" and C-PIN-04 (k) "never a cut" hold only up to 60 entries / 1,110 characters; a cap of 100 or a cut at 2,000 passes. Raise both rows past those sizes.
3. `ſource:` (long s, which `re.I` folds to `s`) counts as a candidate today; no test pins it, and a lower()-then-match build passes every test. Add a row.
4. The review's mutant sweep (147 / 144) ran in scratch copies only and cannot replay from the repo (R18). The recheck's own 35-mutant run agrees row by row.
5. Nit: the C-PIN-01 test docstring names rows x and y, not z.

## Next

A small delta truth round applies D20 and D21, fixes defects 1-3 and 5, and tests the changed cases, then the build runs through the execute loop. Before any plugin reinstall, the 935-file scan must show 0 lines that trip.
