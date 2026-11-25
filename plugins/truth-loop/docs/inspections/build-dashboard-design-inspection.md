verdict: pass (revision 8)

Inspects `docs/design/build-dashboard-design.md` through 4 rounds by a second model, read-only, under the I2 severity rule (only a contradiction, a fail-open, an untestable line, a missing id or Pass/fail line, or a project name blocks).

## Rounds

- **Revision 1 (a8bc028): fail, 8 blocking.** Arg name clashed with `dashboard`; read the gitignored `ledger.db`; green rule ignored open items, deleted and unparseable inputs; empty sign-off read green; no phase or ring table, no color order; cost bars had no data; `--check` wording contradicted itself; refresh command lacked `--repo`, and "never stops the run" had no Pass/fail line.
- **Revision 2 (902d2b6): fail, 2 blocking.** All 8 closed. N1: `infra-proof` read latest per stage, so a later passing proof hid a failed canary. N2: `design-signoff` also counted `DEMO-` rows.
- **Revision 3 (c5bfe8d): fail, 1 blocking.** N1 and N2 closed. A required proof with no row could read green; the page did not read the project config.
- **Revision 4 (b1baf95): pass, 0 blocking.** Required proofs come from the config; a missing proof reads amber, no config caps the phase at amber.

## Non-blocking, taken as open questions with defaults
- How the page reads the config: import `evaluate_runner` and pass it the replayed rows (open question 11, added at e14a3bb).

## Revisions 5–8 (2026-11-21, owner's intent: each project's own visuals made at Design Docs)
- Revision 5 (a332940): fail, 3 blockers: lint had no gate row (fail-open); colour across slugs undefined, no ring tag; design docs and ids undefined.
- Revision 6 (ed3d17a): fail, 1 blocker: a stripped-page hash had no real file behind it.
- Revision 7 (b5e2145): fail, 1 blocker: the copy was written inside the checker, after the gate's input check (first run refuses; stale copy resumes).
- Revision 8 (8913b0c): **verdict: pass.** Non-blocking: `.truth/` creation and ignoring the copy, recorded as open questions 14 and 15.
