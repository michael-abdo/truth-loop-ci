# Build dashboard — design elements (a picture of the pipeline, colored by the ledger)

Signed off by the owner 2026-11-21 on revision 4 (commit e14a3bb), all 11 open-question defaults as written.
Revision 4 (2026-11-21): infra-proof reads the required proof list from the project config, so a missing proof never reads green.
Revision 3 (2026-11-21): closed the second inspection's 2 findings (infra-proof read per proof; design-signoff excludes demo rows) and takes its 5 suggested defaults.
Revision 2 (2026-11-21): closed the 8 blocking findings of the first inspection (arg name clash, the
store read, the green rule, empty sign-offs, the missing phase and ring tables, cost bars with no data,
`--check` wording, the refresh command). Draft for sign-off; nothing here builds yet.

Design doc for a generated build dashboard that every project gets as part of its design docs. Today
a run leaves its state in `.truth/ledger.jsonl` and in prose (PIPELINE.md, CONFORMANCE.md). A person
who wants "where does this build stand" reads rows or prose. A hand-made page with the pipeline's
pictures fixes the reading, but a hand-set status goes stale the minute a phase lands or breaks, with
no warning. PIPELINE.md decisions cited: D-PIPE-M1 = the M1 Trail row (status comes from test results,
never from hand edits); D-PIPE-PHASES = build order step 7 (the phase list and order); D-PIPE-RINGS =
`docs/symmetry/rings.md` (rings 0–3); D-PIPE-AGNOSTIC = CLAUDE.md §1.

Every element hangs on a new script and a new optional workflow arg, `build_page` (the existing
`dashboard` arg keeps its meaning: a boolean that turns dashboard-match on or off). With `build_page`
absent, every prompt, schema, label, log line, throw, row and result of `pipeline.workflow.js` stays
byte for byte today's (the C-TRUTH-34 and C-GLUE-04 rule).

## Phase table (used by E-DASH-02)

| Phase | Ledger source | Ring |
|---|---|---|
| design-signoff | signoff rows whose decision id does not start `DEMO-` | 3 |
| spec | gate, stage `spec` | 1 |
| spec-inspection | gate, stage `spec-inspection`, counted only with checker `inspection` and a model named (as `resume` counts it); a latest row without them reads amber, reason `not an inspection row` | 1 |
| dashboard-match | gate, stage `dashboard-match` | 1 |
| claim · test · review · handoff | gate, stage of the same name | 0 |
| build | gate, stage `build` (no phase writes it yet: grey) | 0 |
| infra-proof | gate, every stage `infra:<runner>`, latest row per (stage, checker), as `pipeline_config.py` reads a proof; the required proofs per runner come from `.truth/pipeline.toml` through `pipeline_config.py` (`evaluate_runner`); any red proof → red, any amber → amber, a required proof with no row → amber (reason `proof missing`), green only when every required proof is green; no config readable → at most amber (reason `no config`); no row at all → grey | 0 |
| codebase | gate, stage `codebase` (no phase writes it yet: grey) | 0 |
| staging | gate, stage `staging` (none yet: grey) | 1 |
| mike-test | gate, stage `mike-test` (none yet: grey) | 2 |
| demo | signoff rows whose decision id starts `DEMO-` (a new convention: the demo sign-off writer must use it; the pipeline's demo phase, not built yet, adopts it) | 3 |
| trail | gate, stage `trail` (none yet: grey) | 3 |

A stage the table does not name never colors a shape; the page lists it under "other rows" by name.

#### E-DASH-01 · One generated page per project, kept beside the design docs
Cites D-PIPE-PHASES. Decision: a new script `dashboard.py --repo R [--slug S ...] --out P` writes one
self-contained HTML file; the default path is `docs/design/build-dashboard.html` in the adopting repo,
committed with the design docs. With no `--slug`, the page covers every slug in the ledger. The page
holds the same five pictures for every project: the pipeline flow (phases in the table's order, with
its three validation loops), the rings, the same cycle as a line, the V-fold, and the per-ring bars of
the cost thesis. The bars' heights are part of the drawing (the thesis picture), not data; only their
color comes from rows, one bar per ring. A toggle shows (a) the pictures as drawn, uncolored, or (b)
the build status as colors on those same shapes; the page remembers the pick per viewer and works
without that memory. A table under the legend lists one row per slug (a slice of work), with one
colored chip per phase. Why this one: the pictures already explain the pipeline; coloring them answers
"where are we" without new reading. What the other costs: a text report (one more thing to read); a
hosted page (a server to run, and private data leaves the repo). What this one costs: one more
committed file that changes with each run. Pass/fail: running the script on a repo with two slugs
writes one file that opens offline and shows five pictures and a two-row table.

#### E-DASH-02 · Status comes only from the committed ledger; no command sets a color
Cites D-PIPE-M1. Decision: the script replays `.truth/ledger.jsonl` in memory and reads the files the
rows name. It never opens or writes `ledger.db`, never creates `.truth/`, takes no status flag and
reads no hand-kept list. A replay fault (a line that does not parse, a row missing a needed field)
exits 2 and writes no page. Per slug and gate phase, the latest row for that stage decides the color:
- **green · passed**: the latest row passed, its gate has no open item, and the hash of the files in
  the row's stored `inputs`, as they sit on disk now, equals the row's input hash;
- **amber · stale**: the latest row passed, but a stored input changed, went missing or cannot be
  read, the stored `inputs` cannot be parsed, or the gate has an open item; the chip names the reason;
- **red · failed**: the latest row failed;
- **grey · not run**: no row.
The file list is the row's stored `inputs` only, so an input a later run would add cannot show; the
legend says so. Sign-off phases read the slug's elements from link rows with `from_kind='element'`:
no element → grey; any element whose latest verdict says no → red; any element with no verdict → grey;
every element's latest verdict yes → green. A ring (and its bar) takes: red if any of its phases is
red; else amber if any is amber, or if it mixes green with grey (work started, not finished); else
green if all are green; else grey. A picture shape takes its phase's color. Why this one: the same
derived-only rule as `ledger.py pills`, so the page cannot say more than the ledger, and a fresh clone
renders the same page as the machine that ran the build. What the other costs: a status list a person
edits (stale without warning, the reason for this design); reading `ledger.db` (gitignored, missing
on a clone, stale after a pull). What this one costs: phases with no gate row stay grey even when work
on them has started. Pass/fail: a slug whose `handoff` row passed shows green; after one stored input
is edited it shows amber naming that file; after that file is deleted it still shows amber, never
green; with the edit undone it shows green; a slug with no element links shows design-signoff grey; a `DEMO-` yes leaves design-signoff unchanged; an `infra:<runner>` stage whose canary failed and whose later lint passed reads red; a runner with a passing canary row and a required lint proof with no row is not green. A failed latest `spec-inspection` row without a model reads red (a failed latest row wins). Ring rule: a ring with one red and one amber phase reads red, one green and one grey reads amber, all grey reads grey.

#### E-DASH-03 · The page can prove it is current
Cites D-PIPE-M1. Decision: `dashboard.py --repo R [--slug S ...] --check --out P` renders in memory and
compares with the file at `P`: exit 0 when the bytes match; exit 1 when they differ, with one line
naming the first phase whose color changed, or `text only` when colors match but a chip's text differs, or `time only` when only the ledger time differs; exit 2 on bad inputs
or when `P` does not exist. The page prints the `at` of the newest ledger row it read, labeled "ledger
time", never the clock at render time, so the same ledger and the same files render the same bytes.
Why this one: a committed page can still go stale between runs; `--check` turns staleness into a red
gate a project can run in CI or before a merge. What the other costs: render on open in the browser
(needs the ledger shipped next to the page and a script in the page that reads files). What this one
costs: one more check to wire. Pass/fail: after a new `review` row that fails, `--check` on the old
page exits 1 and names `review`; after a re-render it exits 0; with `P` deleted it exits 2.

#### E-DASH-04 · The workflow refreshes the page after each phase
Cites D-PIPE-PHASES. Decision: the new optional workflow arg `build_page` (a repo-relative path). With
it present, after each phase that writes a ledger row (pass or fail) and before the next phase starts
or the run stops, and once more at the end of the run (so a run where every phase resumes still writes the page), a mechanical step runs `dashboard.py --repo <repo> --slug <slug> --out <build_page>`
and reads back the JSON it printed (keys `ok`, `out`, `changed`). A non-zero exit or an answer that
does not parse writes one log line naming the exit and never changes the run's result (the page is a
view, never a gate). With the arg absent, nothing runs. A bad `build_page` (not a string, absolute, or
leaving the repo) throws before any agent, phase or log call, like the other args. Why this one: the
person watching a run sees each phase turn color as it lands, with no hand step. What the other costs:
refresh only at the end (the page lies for the whole run); refresh as a gate (a view breaking a
build). What this one costs: one short script call per phase. Pass/fail: a run with `build_page` set
that stops at a failed `review` leaves a page showing spec, spec-inspection, dashboard-match, claim and
test green, review red, later phases grey; the same run with a script that always exits 1 returns the
same `stopped_at` and logs one line per phase; a run where every phase resumes still writes the page.

#### E-DASH-05 · Self-contained and project-agnostic
Cites D-PIPE-AGNOSTIC. Decision: the page template lives in the plugin
(`skills/pipeline/templates/build-dashboard.html`); the script fills one data block in it and writes
the result. The output holds no network call, no external script, font or style, and no machine path;
labels come from the plugin's own phase names plus the slug names in the ledger. The colors meet
contrast in light and dark modes. Python stays stdlib. Why this one: a page a person can open from a
clone, on any machine, with nothing running. What the other costs: a chart library (a download, a
version to pin). What this one costs: the five pictures drawn in plain SVG by the template. Pass/fail:
`agnostic_check` passes on the template and on a rendered page; the rendered page loads with the
network off.

## Non-goals
- No new phase and no change to any gate's verdict; the page only shows what rows already say.
- No hosted or published page; a project may publish the file itself.
- No status for work outside the ledger (a project's own build-order list, its prose plans).
- No edit to any existing script (`ledger.py`, `gate_phase.py`, `truth_gate.py`); the workflow change
  is the `build_page` arg only.

## Open questions (each with the default this design assumes)
1. **Where the page lives (E-DASH-01):** committed, or gitignored and rebuilt on demand? Default:
   committed, so a clone shows it and `--check` can compare.
2. **Four colors or three (E-DASH-02):** keep red for a failed latest row? Default: four; a fail must
   not look like work in progress.
3. **"Building now" (E-DASH-02):** the ledger holds no row while a phase runs. Default: no such
   color; amber means stale or partly done only. A later slice may add a start row.
4. **The plugin's own 2.0.0 tracker:** once built, does the hand-made local page give way to the
   rendered one (one row per slice slug)? Default: yes; the build-order table stays prose in
   PIPELINE.md.
5. **Clock-bound passes:** a `dashboard-match` pass depends on the pull's age. Default: the chip shows
   the row's age; a pass older than 24 h reads amber.
6. **`dashboard: false`:** leaves no dashboard-match row, so the chip reads grey. Default: label it
   "skipped" on the chip, still grey.
7. **Sign-off after a design edit:** a sign-off is not pinned to the design's bytes yet (PIPELINE.md
   decision row 6 pending). Default: the legend says so.
8. **Refusals:** a refusal writes no row, so the page shows the phase unchanged. Default: yes.
9. **Rings read amber for now:** build, codebase, staging, mike-test and trail write no rows yet,
   so rings 0, 1 and 3 cannot read green. Default: the legend says so.
10. **Phase → ring map (table above):** dashboard-match sits in ring 1 with the spec box, though its
   loop reaches outside systems. Default: ring 1.
11. **How the page reads the config (E-DASH-02):** Default: import `pipeline_config.py`'s
    `evaluate_runner` and pass it the replayed rows; the claims pin the call.
