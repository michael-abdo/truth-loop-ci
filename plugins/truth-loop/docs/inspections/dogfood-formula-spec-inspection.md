**Verdict: pass.** 0 blocking findings, 9 non-blocking. Paths start at the plugin root. I changed no file. The project-name check ran on copies in the session scratchpad. `spec_check.py` and `dashboard_match.py` ran read-only, and the worktree status and file hashes matched before and after.

## Blocking

No findings. The checklist items I confirmed appear under Confirmed.

## Non-blocking

Each item ends with the default an open question should carry.

- **N-1 · R-NEWS-02 Pass/fail: a page that cuts off the rate's extra digits instead of rounding passes all three cases.** Cutting 1/3 gives 33.3. Cutting 49/400 gives 12.2, a tie the rule allows. The zero week shows `n/a`. Yet the predicate fails that page on 2/3: 66.6 lies 0.067 from 66.667. I checked this with exact fractions. Not blocking: the line still says no to 33.4, 12.4 and 0.0, and the predicate binds the claims and tests. Default: "add a fourth case: `opens_tue` 2, `opens_fri` 0, `delivered_total` 3: the page shows 66.7 (66.6 fails)."
- **N-2 · R-NEWS-01 Pass/fail: the sum comes out round.** 1200 + 800 = 2000, so a page that rounds the total to tens, hundreds or thousands still shows 2000. The line never tests the "no rounding" its predicate names. Default: "use `opens_tue` 1234 and `opens_fri` 567: the page shows 1801 (1800 or 1.8K fails)."
- **N-3 · R-NEWS-02 predicate: "at most 0.05" names no arithmetic.** In exact arithmetic 49/400 × 100 = 12.25, so 12.2 and 12.3 both lie 0.05 away and pass, as the Pass/fail line says. In doubles both lie 0.05000000000000071 away. A test that codes the predicate in doubles fails every correct page on that case, so it contradicts the Pass/fail line. Default: "the page rule measures the 0.05 in exact decimal arithmetic (fractions), never in doubles."
- **N-4 · Open question 4: the reason overstates the trade.** It says a wider tolerance "would also pass a wrongly rounded number". That fails for a tiny widening. I checked every week with `delivered_total` 1 to 1500 and every opens count up to it, in the gate's own double arithmetic. At `± 0.05`, 417 of the 1800 tie weeks fail both neighbours (49/400 among them) and 132 fail one. At `± 0.050000001`, all 1800 pass and no wrong number passes. A wrong one-decimal number lies at least 0.05 + 1/(20 × `delivered_total`) from the rate. So that tolerance stays safe while `delivered_total` stays under 5 × 10^7. Default: "0.05 stays, and the reason reads: tie weeks fail closed by choice; `± 0.050000001` would pass them and still refuse every wrong rate under 5 × 10^7 delivered copies."
- **N-5 · R-NEWS-01 Formula: no tolerance means 1e-9 relative (R-DASH-02), not exact.** Once the total reaches 10^9, a screen total off by one passes: `math.isclose(1e9, 1e9 + 1, rel_tol=1e-9)` returns True. The prose says "no rounding". The fixture's 3450 sits far below that, so today's check stays exact. Default: "write `± 0`. Whole counts under 2^53 add exactly in doubles, so a correct total still passes and an off-by-one total fails."
- **N-6 · The pin: the fixture goes stale after one day.** R-DASH-04 caps the record's age at `--max-age` (24 h by default). The workflow forces dashboard-match past resume (`skills/pipeline/scripts/pipeline.workflow.js`, `--force`). After 2026-11-13 15:35:13 UTC the same bytes give `PULL_STALE` (`--now` 25 h after `pulled_at`: exit 1). So the fixture serves its stated purpose, "so the Spec-box gates run", for one day only. It fails closed. Default: "a dogfood run on this fixture passes a `max_age_hours` that covers the record's age, since an invented record has no real age; without it the run stops at dashboard-match with `PULL_STALE`."
- **N-7 · Both Pass/fail lines: "set the week's counts" names no way to set them.** The counts come from the mail tool, and a tester can't set those on a live page. So the ten-second check needs a test source the spec never names. Default (an assumption line): "on staging the page reads its three counts from a stand-in for the mail tool that a tester fills."
- **N-8 · Open question 1: the page can't tell "not sent" from "count missing".** The default turns a missing edition count into 0. If a count goes missing for another reason (the tool skips an edition it did send), the page shows a total that runs too low, with no sign. The question also leaves out the pull record. Default: "a missing count counts as 0 only when the mail tool marks that edition not sent; any other gap shows `n/a` for both numbers; the pull record leaves out a count no screen showed, so dashboard-match fails closed with `UNKNOWN_KEY`."
- **N-9 · E-NEWS-01 and D-NEWS-01: "last week's" reaches no requirement.** The decision asks "each Monday, show me last week's", and E-NEWS-01 quotes "last week's opens". No requirement says which week shows, and Non-goal 1 hands that to the mail tool. So a page that shows the current, half-done week meets the spec but not the decision. Both can hold, so not blocking. Default: "the page shows the latest week the mail tool has closed."

## Confirmed

- Item 1: E-NEWS-01 → R-NEWS-01 and E-NEWS-02 → R-NEWS-02, each through its `Elements:` line. `spec_check.py`: exit 0, 2 requirements, 2 elements defined and cited, 3 non-goals, 6 open questions, 0 findings.
- Item 2: 2 ids, each with one predicate and one `Pass/fail:` line. Every number in the lines checks out: 1200 + 800 = 2000; 1/3 gives 33.3 (33.4 lies 0.067 away); 49/400 gives 12.25, a true tie; 0 delivered gives `n/a`; open question 2's 3 on 2 gives 150.0.
- Item 3: 3 non-goals; 6 open questions, each with a default.
- Item 4: both rules state what the page shows, never how to compute it.
- Item 5: a test can check each rule, and no two rules clash. The design agrees: one whole number per week, a rate to one decimal place, and no rate for a week with no delivered copy. Open questions 4 and 5 describe gates that fail closed (a tie week or a zero week can't pass dashboard-match), never open. Open question 3 matches the tie sentence of R-NEWS-02.
- Item 6: `agnostic_check.py` on copies of the spec, the design and the pull record: 0 hits on 26 entries, 3 files. The only names: invented ones, ids and plugin paths.
- Also: the pin line resolves to `fixtures/dogfood/pull.json`, and its sha256 matches (`c15dc8f7…`). The record sits inside the repo, so R-GATE-12 adds it to the row's inputs (`added: true`), and B-2 of the gate-phase inspection does not reach it. `dashboard_match.py` today: exit 0, 2 formulas, 0 findings (1840 + 1610 = 3450; 46.1 lies 0.023 from 46.123).

## Next steps

| Step | Risk (U×I×D×T) | Who |
|---|---|---|
| Log N-1…N-9 with the defaults above, or fix them (N-1, N-2 and N-5 take one edit each) | 1 = U1 (each one checked on the numbers above) × I1 (spec text only) × D1 (`spec_check.py` and the next inspection read it) × T1 (git revert) | spec author |
| Before a dogfood run after 2026-11-13 15:35 UTC: pass `max_age_hours` or re-pin the record (N-6) | 1 = U1 (`PULL_STALE` reproduced with `--now`) × I1 (fixture only) × D1 (the gate fails closed at once) × T1 (nothing to undo) | pipeline caller |

Stop-rule fit: nothing blocks, so the spec can go on to dashboard-match. 9 items stay open, none blocking, and each default fits in one sentence.
