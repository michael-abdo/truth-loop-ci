# Build dashboard — design elements (a picture of the pipeline, colored by the ledger)

Design doc for a generated build dashboard that every project gets as part of its design docs. Today
a run leaves its state in `.truth/ledger.jsonl` and in prose (PIPELINE.md, CONFORMANCE.md). A person
who wants "where does this build stand" reads rows or prose. A hand-made page with the pipeline's
pictures fixes the reading, but a hand-set status goes stale the minute a phase lands or breaks, with
no warning. PIPELINE.md decisions cited: D-PIPE-M1 = the M1 Trail row (status comes from test results,
never from hand edits); D-PIPE-PHASES = build order step 7 (the phase list and order); D-PIPE-RINGS =
`docs/symmetry/rings.md` (rings 0–3); D-PIPE-AGNOSTIC = CLAUDE.md §1. Draft for sign-off; nothing here
builds yet.

Every element hangs on a new script and a new optional workflow arg. With the arg absent, every
prompt, schema, label, log line, throw, row and result of `pipeline.workflow.js` stays byte for byte
today's (the C-TRUTH-34 and C-GLUE-04 rule).

#### E-DASH-01 · One generated page per project, kept beside the design docs
Cites D-PIPE-PHASES. Decision: a new script `dashboard.py --repo R [--slug S ...] --out P` writes one
self-contained HTML file; the default path is `docs/design/build-dashboard.html` in the adopting repo,
committed with the design docs. The page holds the same five pictures for every project: the pipeline
flow (phases in D-PIPE-PHASES order, with its three loops), the rings, the same cycle as a line, the
V-fold, and the cost-per-ring bars. A toggle shows (a) the pictures as drawn, uncolored, or (b) the
build status as colors on those same shapes; the page remembers the pick per viewer and works without
that memory. A table under the legend lists one row per slug (a slice of work), with one colored chip
per phase. Why this one: the pictures already explain the pipeline; coloring them answers "where are
we" without new reading. What the other costs: a text report (one more thing to read); a hosted page
(a server to run, and private data leaves the repo). What this one costs: one more committed file
that changes with each run. Pass/fail: running the script on a repo with two slugs writes one file
that opens offline and shows five pictures and a two-row table.

#### E-DASH-02 · Status comes only from ledger rows; no command sets a color
Cites D-PIPE-M1. Decision: the script reads only the ledger (gate and signoff rows) and the files on
disk; it takes no status flag and reads no hand-kept list. Per slug and phase, the latest gate row for
that stage decides the color:
- **green · passed**: the latest row passed AND the hash of its inputs as they sit on disk now equals
  the row's input hash (the rule `resume` already uses);
- **amber · stale**: the latest row passed on inputs that have since changed;
- **red · failed**: the latest row failed;
- **grey · not run**: no row.
Sign-off phases (design-signoff, demo) read signoff rows instead: green when every element of the slug
has a latest verdict yes, red when any latest verdict says no, grey when none exists. A ring takes the
worst color of the phases in it (D-PIPE-RINGS map, fixed in the script); a picture shape takes its
phase's color. Why this one: the same derived-only rule as `ledger.py pills`, so the page cannot say
more than the ledger. What the other costs: a status list a person edits (stale without warning, the
reason for this design). What this one costs: phases the ledger cannot see yet (a phase with no gate
row) stay grey even when work on them has started. Pass/fail: a slug whose `codebase` row passed, then
had one input file edited, shows `codebase` amber; the same slug with the edit undone shows green.

#### E-DASH-03 · The page can prove it is current
Cites D-PIPE-M1. Decision: `dashboard.py --check --out P` renders in memory and compares with the file
at `P`; exit 0 when the bytes match, exit 1 when they differ (one line naming the first phase whose
color changed), exit 2 on bad inputs. The page prints the time of the newest ledger row it read, never
the clock at render time, so the same ledger renders the same bytes. Why this one: a committed page
can still go stale between runs; `--check` turns staleness into a red gate a project can run in CI or
before a merge. What the other costs: render on open in the browser (needs the ledger shipped next to
the page and a script in the page that reads files). What this one costs: one more check to wire.
Pass/fail: after one new gate row, `--check` on the old page exits 1 and names that phase; after a
re-render it exits 0.

#### E-DASH-04 · The workflow refreshes the page after each phase
Cites D-PIPE-PHASES. Decision: a new optional workflow arg `dashboard` (a repo-relative path). With it
present, after each phase writes its ledger row (pass, fail or refusal) and before the next phase
starts or the run stops, a mechanical step runs `dashboard.py --out <path>` and reads back the JSON it
printed; a non-zero exit or an answer that does not parse is logged and never stops the run (the page
is a view, never a gate). With the arg absent, nothing runs. Why this one: the person watching a run
sees each phase turn color as it lands, with no hand step. What the other costs: refresh only at the
end (the page lies for the whole run); refresh as a gate (a view breaking a build). What this one
costs: one short script call per phase. Pass/fail: a run with `dashboard` set that stops at a failed
`review` leaves a page showing spec green, claim and test green, review red, later phases grey.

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
- No edit to any existing script (`ledger.py`, `gate_phase.py`, `truth_gate.py`) beyond what the
  workflow arg needs.

## Open questions (each with the default this design assumes)
1. **Where the page lives (E-DASH-01):** `docs/design/build-dashboard.html` committed, or gitignored
   and rebuilt on demand? Default: committed, so a clone shows it and `--check` can compare.
2. **Four colors or three (E-DASH-02):** keep red for a failed latest row, or fold failed into amber?
   Default: four; a fail must not look like work in progress.
3. **"Building now" (E-DASH-02):** the ledger holds no row for a phase while it runs, so no color
   means "running". Default: none; amber means stale only. A later slice may add a start row.
4. **The plugin's own 2.0.0 tracker:** once built, does the hand-made local page give way to the
   rendered one (one row per slice slug)? Default: yes; the build-order table stays prose in
   PIPELINE.md.
