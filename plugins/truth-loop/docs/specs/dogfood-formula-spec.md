# Weekly numbers page — spec (dogfood fixture)
> pull: ../../fixtures/dogfood/pull.json sha256:18c3559adecdc4a51212402980be831e89636f2ba649fc6fe28e58ab753a3dc4

Design: `docs/design/dogfood-formula-design.md` (E-NEWS-01, E-NEWS-02). A fixture: an invented weekly
numbers page for an invented newsletter that mails a Tuesday and a Friday edition. It exists so the
Spec-box gates run on a spec that carries formulas. Every name and number here and in the pull
record is made up; no real system was read.

Terms. For one week the mail tool gives three counts, each a whole number, 0 or more: `opens_tue` and
`opens_fri` (the opens of that week's Tuesday and Friday edition) and `delivered_total` (the copies
delivered that week, both editions together). The page derives two numbers from them: `opens_total`
and `open_rate_pct`. The pinned pull record holds the three counts, plus the `opens_total` and the
`open_rate_pct` that the mail tool's own weekly screen shows for the same week. The dashboard-match
gate checks each `Formula:` line against that record: the rule must reproduce the number the screen
shows. The Pass/fail lines check the page.

## Requirements

#### R-NEWS-01 · Total opens
Elements: E-NEWS-01
For one week the page shows `opens_total`: the whole number `opens_tue + opens_fri`, with no rounding.
Formula: opens_total = opens_tue + opens_fri
Pass/fail: set the week's counts to `opens_tue` 1200 and `opens_fri` 800; the page shows 2000 as total opens (any other number fails).

#### R-NEWS-02 · Open rate
Elements: E-NEWS-02
For one week with `delivered_total` above 0 the page shows `open_rate_pct`: a number written with
exactly one decimal place that lies at most 0.05 from `opens_total / delivered_total × 100`. A rate
that falls exactly halfway between two such numbers (a tie) may show as either one. For one week with
`delivered_total` equal to 0 the page shows the text `n/a` in place of the rate.
Formula: open_rate_pct = opens_total / delivered_total * 100 ± 0.05
Pass/fail: set the week's counts three ways. `opens_tue` 1, `opens_fri` 0, `delivered_total` 3: the page shows 33.3 as the rate (33.4 fails). `opens_tue` 49, `opens_fri` 0, `delivered_total` 400: it shows 12.2 or 12.3 (12.4 fails). `opens_tue` 5, `opens_fri` 0, `delivered_total` 0: it shows `n/a` (0.0 fails).

## Non-goals
- Counting. What counts as an open or a delivered copy, where a week starts and ends, and which week
  the page shows all come from the mail tool as they stand.
- Per-edition rates, clicks, trends or a week-over-week comparison.
- Layout, colours or wording of the page beyond the two numbers and the `n/a` text.

## Open questions
- What if the mail tool gives no count for an edition that was not sent? Default: the page treats the
  missing count as 0 and still shows the total.
- Should the rate stop at 100.0 when `opens_total` exceeds `delivered_total`? Default: no; the page
  shows the computed rate (150.0 for 3 opens on 2 delivered copies).
- Should a tie be forced one way, say up? Default: no; either neighbour passes, since the mail tool's
  screen states no tie rule.
- On a tie the dashboard-match checker's double arithmetic can put a correct screen number a hair
  outside `± 0.05` and report `MISMATCH`. Should the tolerance widen? Default: no; 0.05 stays (half a
  unit of the last shown place), the gate fails closed on such a week, and a wider tolerance would
  also pass a wrongly rounded number.
- A pull for a week with `delivered_total` 0 makes the checker report `FORMULA_ERROR` (division by
  zero), although the page rule for that week is the `n/a` text. Should the formula guard against it?
  Default: no; the formula grammar has no conditional, the gate fails closed, and the Pass/fail line
  of R-NEWS-02 checks the zero week.
- The formula of R-NEWS-02 checks how far the pulled rate lies from the rule, not how many decimal
  places the screen wrote. Should the gate check the written form too? Default: no; a JSON number
  carries no written form, and the Pass/fail line of R-NEWS-02 checks the page's one decimal place.
