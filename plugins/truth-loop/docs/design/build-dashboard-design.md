# Build dashboard — design elements (each project's own visuals, colored by the ledger)

Signed off by the owner 2026-11-21 on revision 8 (commit 4c06181), all 15 open-question defaults as written. Scope: the last part of the Design Docs phase (signed pictures become tagged visuals that track status); the skill that pulls sources, runs the owner's revision loop and the stakeholder loop gets its own design (design-docs skill).
Revision 8 (2026-11-21): a workflow step writes the stripped copy before the lint gate call.
Revision 7 (2026-11-21): the lint's stripped page becomes a real file the row hashes, and the chip re-strips the live page.
Revision 6 (2026-11-21): closes revision 5's 3 inspection findings (the lint gets its own gate row, a shape across slugs takes the worst color plus a `data-ring` tag, design docs and element ids defined).
Revision 5 (2026-11-21): the owner's intent made explicit: the Design Docs step makes each project's OWN visuals, which become the build's pictures for the whole build, with the status toggle. Revision 4's sign-off (e14a3bb) covered the fixed-pictures version; revision 5 needs a new sign-off.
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
| dashboard-lint | gate, stage `dashboard-lint` (E-DASH-06; written only when `build_page` is set) | 1 |
| trail | gate, stage `trail` (none yet: grey) | 3 |

A stage the table does not name never colors a shape; the page lists it under "other rows" by name.

#### E-DASH-01 · The Design Docs step makes the project's own visuals; they serve the whole build
Cites D-PIPE-PHASES. Decision: while writing the design docs, the design author also writes one
self-contained HTML file, `docs/design/build-dashboard.html` in the adopting repo, committed with the
design docs and signed off with them. It holds the pictures that explain THIS project (its flow, its
parts, its rings, whatever the design needs), started from the plugin's starter template (E-DASH-05).
Every shape that stands for a pipeline phase carries `data-phase="<phase>"` (a name from the phase
table); every shape that stands for a design element carries `data-element="<element id>"` (an id as E-DASH-06
defines it); a shape that stands for a ring carries `data-ring="0"`..`"3"`. A toggle shows (a) the pictures as drawn, uncolored, or (b) the build
status as colors on those same shapes; the page remembers the pick per viewer and works without that
memory. A table under the legend lists one row per slug, one chip per phase. The pictures stay the
author's for the whole build; only the status data block (E-DASH-02) ever changes by script. Why this
one: the pictures made to explain the design are the ones people already read, so coloring them
answers "where are we" in the project's own terms. What the other costs: one fixed set of pipeline
pictures for every project (says nothing about the project's own parts); a page drawn after the build
(too late to guide it). What this one costs: the design author draws and tags the pictures, and a tag
can drift from the docs (E-DASH-06 checks it). Pass/fail: a repo whose design docs hold a tagged page
renders status colors on its own shapes; the uncolored view equals the page as the author wrote it,
byte for byte outside the data block.

#### E-DASH-02 · Status comes only from the committed ledger; no command sets a color
Cites D-PIPE-M1. Decision: `dashboard.py --repo R [--slug S ...] --page P` rewrites only the status data
block of the page at `P` (between two fixed marker comments), never the pictures; a page with no
markers, or two pairs, exits 2 and writes nothing. The script replays `.truth/ledger.jsonl` in memory and reads the files the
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
green if all are green; else grey. One page serves every slug in view (all slugs, or the `--slug` list): a shape tagged
`data-phase` takes the worst of that phase's colors across those slugs, by the ring rule (any red →
red; else any amber, or green mixed with grey → amber; all green → green; all grey → grey); a shape
tagged `data-ring` takes that ring's color the same way; the slug table keeps one row per slug. A shape tagged `data-element` takes that
element's latest sign-off verdict: yes → green, no → red, none → grey; an id no link row names → grey. Why this one: the same
derived-only rule as `ledger.py pills`, so the page cannot say more than the ledger, and a fresh clone
renders the same page as the machine that ran the build. What the other costs: a status list a person
edits (stale without warning, the reason for this design); reading `ledger.db` (gitignored, missing
on a clone, stale after a pull). What this one costs: phases with no gate row stay grey even when work
on them has started. Pass/fail: a slug whose `handoff` row passed shows green; after one stored input
is edited it shows amber naming that file; after that file is deleted it still shows amber, never
green; with the edit undone it shows green; a slug with no element links shows design-signoff grey; a two-slug page where slug A passed `review` and slug B failed it colors the `review` shape red; a `DEMO-` yes leaves design-signoff unchanged; an `infra:<runner>` stage whose canary failed and whose later lint passed reads red; a runner with a passing canary row and a required lint proof with no row is not green. A failed latest `spec-inspection` row without a model reads red (a failed latest row wins). Ring rule: a ring with one red and one amber phase reads red, one green and one grey reads amber, all grey reads grey.

#### E-DASH-03 · The page can prove it is current
Cites D-PIPE-M1. Decision: `dashboard.py --repo R [--slug S ...] --check --page P` renders in memory and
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
or the run stops, and once more at the end of the run (so a run where every phase resumes still writes the page), a mechanical step runs `dashboard.py --repo <repo> --page <build_page>`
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

#### E-DASH-05 · A starter template; the page stays self-contained and agnostic
Cites D-PIPE-AGNOSTIC. Decision: the plugin ships a starter at
`skills/pipeline/templates/build-dashboard.html`: the marker comments with an empty data block, the
toggle, the legend, the slug table and the fixed coloring script, plus the pipeline pictures as an
example the author may keep, change or replace. The script that colors shapes reads only the data
block and the tags. The page holds no network call, no external script, font or style, and no machine
path; the colors meet contrast in light and dark modes. Python stays stdlib. Why this one: a page a
person can open from a clone, on any machine, with nothing running. What the other costs: a chart
library (a download, a version to pin). What this one costs: pictures drawn in plain SVG. Pass/fail:
`agnostic_check` passes on the starter and on a filled page; the filled page loads with the network
off.

#### E-DASH-06 · A lint gate checks the visuals against the design docs
Cites D-PIPE-PHASES. Decision: design docs = every `docs/design/*.md` file in the adopting repo; a
design element id = the `<ID>` of a heading line `#### <ID> · <title>`, where `<ID>` matches
`[A-Z][A-Z0-9]*(-[A-Z0-9]+)+`. `dashboard.py --repo R --page P --lint` exits 0 when the page has one
marker pair, at least one `data-phase` shape, every `data-phase` names a phase in the table, every
`data-ring` is 0–3, every `data-element` names a design element id, and every design element id has at
least one shape; else exit 1 with one line per fault; exit 2 when `P` or a design doc cannot be read.
With `build_page` set, the workflow runs it through `gate_phase.py` as its own checker, stage
`dashboard-lint`, right after `spec-inspection`; a failed row stops the run like any failed gate. Before the
gate call, a mechanical workflow step runs `dashboard.py --repo R --page P --emit-stripped`, which
writes the page with the data block stripped to `.truth/dashboard-lint/page-stripped.html`
(gitignored; exit 2 when `P` has no single marker pair, and the run stops). The gate call then names
that fresh copy and the design docs as `--input`s, so `gate_phase.py` hashes real files as it does
today and the copy always exists; a picture edit changes the copy's hash, so resume re-runs the lint,
and an unchanged picture resumes as any gate does. For this
stage only, the E-DASH-02 green rule does not trust the copy on disk: it strips the live page in memory
and compares that hash, with the design docs' hashes, against the row; a picture edit with no new lint
run reads amber, a data-block refresh stays green. The page is never an input of the `spec` or `spec-inspection` rows. With
`build_page` absent, no lint runs and no row is written. Why this one: the pictures only help if each
tag points at something real, and only a gate row makes a drifted page stop the run. What the other
costs: no check (a renamed element stays grey forever); asking the inspection model to check tags (its
verdict never carries the lint's exit). What this one costs: one more short gate, and the author tags
every element. Pass/fail: a page tagging `E-X-09` that no design doc holds exits 1 naming it, and the
run stops at `dashboard-lint`; a design element with no shape exits 1 naming it; a page with no marker
exits 1; a first run with no copy on disk still writes a row; a picture edit makes the gate re-run
(no resume); a refresh that changes only the data block leaves the `dashboard-lint` chip green; a
picture edit after the last lint reads amber even when the stale copy on disk still matches the row.

## Non-goals
- No change to any existing gate's verdict; the page only shows what rows already say. The one new
  gate, `dashboard-lint`, runs only with `build_page` set.
- No hosted or published page; a project may publish the file itself.
- No status for work outside the ledger (a project's own build-order list, its prose plans).
- No edit to any existing script (`ledger.py`, `gate_phase.py`, `truth_gate.py`); the workflow change
  is the `build_page` arg only (the refresh and the `dashboard-lint` gate run only with it, so with it
  absent every output stays byte for byte today's).

## Open questions (each with the default this design assumes)
1. **Where the page lives (E-DASH-01):** committed, or gitignored and rebuilt on demand? Default:
   committed, so a clone shows it and `--check` can compare.
2. **Four colors or three (E-DASH-02):** keep red for a failed latest row? Default: four; a fail must
   not look like work in progress.
3. **"Building now" (E-DASH-02):** the ledger holds no row while a phase runs. Default: no such
   color; amber means stale or partly done only. A later slice may add a start row.
4. **The plugin's own 2.0.0 tracker:** the hand-made local page already has a STATUS block and the
   pictures; once built, it moves into `docs/design/build-dashboard.html` with tags, and its data
   block fills from the ledger. Default: yes, with no hand-set marks (one would break the
   ledger-only rule); a step with no ledger row reads grey.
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
12. **Refresh scope (E-DASH-04):** the refresh fills the block for every slug in the ledger, never one
    slug, so a shared page never drops a slug. Default: yes.
13. **Lint scope (E-DASH-06):** every `docs/design/*.md` element needs a shape. Default: keep it; an
    exclusion list only if a project asks.
14. **`.truth/` creation (E-DASH-02, -06):** "never creates `.truth/`" covers `--page` and `--check`;
    `--emit-stripped` writes only when `.truth/` exists, else exit 2. Default: yes.
15. **Ignoring the copy (E-DASH-06):** `--emit-stripped` adds `dashboard-lint/` to `.truth/.gitignore`
    when missing. Default: yes.
