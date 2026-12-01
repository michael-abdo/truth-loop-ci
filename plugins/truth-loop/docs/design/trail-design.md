# Trail phase — design elements (M1: every link pinned, every pill derived)

Design doc for the `trail` workflow phase (build step 7, the last phase of the list at PIPELINE.md:236).
Today the trail exists only as two pieces: `ledger.py orphans()` walks element, requirement, claim, test and
commit in both directions (`ledger.py:169-185`, exit 1 on findings at `:259-260`), and `claims_check --spec`
joins requirement to claim to test. Nothing writes the `link` rows, nothing checks a pin, and no phase puts
the walk behind a gate: `link()` takes `--pin` as free text and checks only the two kinds (`ledger.py:107-113`),
and a ledger with no links reads `unknown` and still exits 0 (`ledger.py:173-174`, `:259-260`). This slice
closes that gap with one phase that derives the edges from the artifacts, pins each one, walks both
directions and writes one gate row.
PIPELINE.md decisions cited: M1 Trail (`PIPELINE.md:87`: every link pinned to its upstream hash, pills from
test results, never hand edits) · the trail lint line (`:127-128`: any orphan or stale hash = red) · the data
model rows artifact, gate and link (`:213-216`) · the ledger paragraph (`:203-207`: an empty trail reads
`unknown`, never zero) · build step 7 (`:236`, `:278-279`) · D-PIPE-M1 as the dashboard design names it
(`docs/design/build-dashboard-design.md:18`) · D-PIPE-AGNOSTIC (CLAUDE.md §1). Draft for sign-off; nothing
here builds yet.

With the new optional `trail` arg absent, `pipeline.workflow.js` keeps every prompt, schema, label, log
line, throw and result byte for byte (the rule of C-TRUTH-34 and C-GLUE-04). `ledger.py`, `gate_phase.py`,
`claims_check.py`, `codebase_gate.py` and `dashboard.py` keep their bytes unless an element says so.

## What exists, what stays, what changes

| Piece | Today | This slice |
|---|---|---|
| `ledger.py` `link()` / `orphans()` | free-text pin; orphan walk over every `link` row of a slug; `unknown` on an empty table exits 0 (`:107-113`, `:169-185`, `:259-260`) | stays; the phase never calls `orphans()` as its verdict (E-TRAIL-06) and never hands it a pin it did not derive |
| `ledger.py` `pills()` | reads stage `codebase` and the latest signoff; elements come from `link` rows (`:154-167`) | stays; gains an opt-in read, `pills --with-trail` (E-TRAIL-08) |
| `gate_phase.py` | one checker, one row, status from the exit code, `--force`, `--checker-name` | stays; the phase is one more caller (E-TRAIL-01) |
| `spec_check.py` | checks that every element is cited and every citation resolves (`:296-370`: `no_element_cited`, `unknown_element`, `uncited_element`) but prints no element-to-requirement list | gains an optional `--edges` flag that adds that list to its report; absent, today's bytes (E-TRAIL-03) |
| `claims_check.py` `--spec` | prints `covered_by` and `uncovered_requirements` (`:317-334`, `:442-447`); the map claims gain `covers` (`claims_check.py:456-458`) and hold each claim's `tests` | stays; the phase reads the map it writes |
| `write_handoff.py` / `codebase_gate.py` | the handoff holds each locked test file's sha256 and `tests_worktree_head`; the codebase row's report carries `commit` and `tree` (`codebase_gate.py:14-24`, `:68`) | stay; the phase reads them |
| `dashboard.py` | `trail` is already a phase chip, ring 3, read from stage `trail` (`:48-51`; `build-dashboard-design.md:43`: "none yet: grey") | unchanged; the chip turns on when the first row lands |
| new | none | `trail_gate.py` (verbs `derive`, `drive`), one workflow arg, one optional flag on `spec_check.py` |

#### E-TRAIL-01 · One phase, one script, one row, status from the exit code
Cites M1 (`PIPELINE.md:87`) and the phase pattern (E-GATE-02: status from the checker's exit code only).
A new script `trail_gate.py` holds two verbs. `derive` reads the files and the ledger, prints one JSON
report `{schema: "truth-trail-report/1", token, detail, nodes, edges, orphans, elements, commit}` and
writes nothing. `elements` reads `{<element id>: "traced" | "broken"}`: an element reads `broken` when it,
or any node it reaches downward through the edges, sits in `orphans`, or any edge on those chains has a pin
finding (a `PIN_*` token); every other element reads `traced`. A run that derives no edge (token
`UPSTREAM_NOT_GREEN`, `EDGE_SOURCE_UNREADABLE` or `TRAIL_EMPTY`) reports `elements` as `{}`. `drive` runs `gate_phase.py --stage trail --force` around `derive` (no `--checker-name`: `gate_phase.py:256-258` refuses it outside an `infra:<runner>` stage, so the checker name comes from the argv, `trail_gate.py`, per `:795`);
the row's status comes from the exit code and no model writes it (`drive` passes no `--model`, so the
`model` column stays blank, as in E-TRUTH-07; a caller who passes `--model` to `gate_phase.py` records it, and
it never changes the status). The row's `inputs` list the spec, every design doc, the claims doc, the claims map and the
handoff. The phase forces past resume: it reads the git commit, which no hashed file holds, so an old
pass must never hide a moved commit. This overrides `PIPELINE.md:236` ("each behind `resume`") for `trail`
alone; every other phase keeps its resume. Open question 6 lists the line for the doc change. Exit codes: 0 every chain whole and every pin current; 1 any finding;
2 a bad call. The report names one fixed word in `token`: `TRAIL_OK`, `UPSTREAM_NOT_GREEN`,
`EDGE_SOURCE_UNREADABLE`, `PIN_MALFORMED`, `PIN_UPSTREAM_MISSING`, `PIN_STALE`, `LINK_HAND_WRITTEN`,
`ORPHAN`, `TRAIL_EMPTY`. When several findings hold, the token is the first in that order and `detail`
lists them all. Default: as written.
Pass/fail: run `drive` on a fixture repo whose chains are whole: the row reads `pass`, token `TRAIL_OK`.
Plant a fault per token in a copy: each gives a `fail` row with that word. No run writes a row whose
status disagrees with the exit code.
Fixture rule (one method for every Pass/fail in this doc): the spec, the design docs, the claims doc, the
map and the locked test files are inputs of the gate rows (the design docs enter the spec row through
`pipeline.workflow.js:198`, `[A.spec, ...A.design]` passed as `--input`, used at `:606`; the claims doc, map, map
tests and fixtures through `truth_gate.py:321-333`; `codebase_gate.py:403-406` adds the locked test files to
the codebase row), so an edit alone trips
E-TRAIL-02. A fixture aimed at any token after `UPSTREAM_NOT_GREEN` therefore puts the fault in place and
then records fresh `pass` rows for the seven stages over the edited files (one stub checker per stage, and an
`--inspection` record for `spec-inspection` with `--model`, `--independent-of`, `--status pass`,
`--report-file`, `--expect-input-hash` and `--expect-input-stamp`, as the workflow records it at
`pipeline.workflow.js:625`; all recorded through `gate_phase.py`; the codebase stub printing the fixture's `commit` and `tree`), so
E-TRAIL-02 reads green and the target token shows. A fixture aimed at `UPSTREAM_NOT_GREEN`, or at a
`pills --with-trail` read of `unknown`, skips that step on purpose. The pin fixtures of E-TRAIL-05 name
their own setup, because a fresh row would record the new hash and no pin could read stale.
Why: the doctrine rule "no agent-reported success"; a trail an agent reports is the hand edit M1 forbids.

#### E-TRAIL-02 · The trail reads nothing until every box above it reads green
Cites M1 and the resume rule (`PIPELINE.md:203-207`: each box's inputs include the artifacts above it).
`derive` first checks seven stages, each by its latest gate row for the slug: `spec`, `spec-inspection`,
`claim`, `test`, `review`, `handoff`, `codebase`. A stage reads green only when the latest row has status
`pass` and every `{path, sha256}` in that row's recorded `inputs` still hashes to the same value on disk
now. Any stage with no row, a `fail` row, or a moved input gives token `UPSTREAM_NOT_GREEN` naming the
stage; no edge is derived and no link row is written. The recorded inputs reach the files the later
edges read: the spec row holds the design docs (`pipeline.workflow.js:198`, used at `:606`), the codebase
row holds every locked test file (`codebase_gate.py:403-406`) and the handoff row holds the map, the map's
tests and the fixtures (`truth_gate.py:321-333`). Default: as written, with no skip list.
Pass/fail: with no `codebase` row, `drive` writes a `fail` row, token `UPSTREAM_NOT_GREEN`, detail naming
`codebase`, and the link table holds the same rows as before. Edit the spec by one byte after its row:
the same token names `spec`. Delete a recorded input file: the token holds (a missing file never reads
as unchanged).
Why: a trail over a red or moved box would stamp a chain that no gate proved; fail-closed (I2 list,
`PIPELINE.md:88`).

#### E-TRAIL-03 · Edges come from the artifacts; a hand-written link turns the row red
Cites M1 and the data model row `link` (`PIPELINE.md:215`). `derive` builds the edge set from four files
and no caller value:
- element to requirement: the spec's element citations, through `spec_check.py --edges` (the element
  ids come from the design docs; the requirement ids from the spec);
- requirement to claim: `covers` of each claim in the claims map (`claims_check --spec` writes it into
  the map, `claims_check.py:456-458`);
- claim to test: `tests` of each claim in the map, at file granularity (the repo-relative path is the
  test node's id);
- test to commit: each locked test file in the handoff, joined to the one commit the latest passed
  `codebase` row names in its report (`commit`).
`--edges` adds `elements` (`{element id: design doc path}`) and `cites` (`{requirement id: [element ids]}`)
to the `spec_check` report; absent, the report is today's bytes. On a green run `drive` writes one `link`
row per edge, with `slug`, both kinds and ids, and the pin of E-TRAIL-04, and skips an edge whose slug,
ends and pin already sit in the table. Any `link` row of the slug whose pin lacks the prefix `trail/1:`
gives token `LINK_HAND_WRITTEN`: the ledger is append-only, so the red stays until the row is explained
in a new slug; the walk of E-TRAIL-06 never counts such a row. A source that hashes green but cannot be read as data
gives token `EDGE_SOURCE_UNREADABLE`: the seven gate rows read green (a missing or moved file trips
E-TRAIL-02 first, as `UPSTREAM_NOT_GREEN`), and then one source fails to read: the `spec_check.py --edges`
output, the map or the handoff does not parse, or `git show <commit>:<path>` fails because the commit lacks
the path. The run derives no edge, writes no link row, and exits 1. Default: derive from files, write rows
only on green, hand rows red, an unreadable source red.
Pass/fail: run `drive` on a whole fixture: `link` rows exist for every derived edge, each pin starting
`trail/1:`, and a second run adds none. Add `ledger.py link` by hand with pin `deadbeef`: the next run
reads `fail`, token `LINK_HAND_WRITTEN`. Break one source (remove a `Covers:` line, under the fixture rule of E-TRAIL-01): that edge
is not derived and E-TRAIL-06 reports the orphan, even though an older link row for that edge exists.
`EDGE_SOURCE_UNREADABLE`: keep the seven gate rows green (fresh `pass` rows, as the fixture rule says) and
make one source unreadable, either with the stub reader for that source raising, or with a codebase stub whose
`commit` lacks a locked test path. The row reads `fail`, the token shows, no link row is added, and the row
never reads `pass`.
Why: `ledger.py` accepts any pin and any edge today (`INV-M1` row in CONFORMANCE.md:28); derived edges
leave the files as the one truth, and the ledger rows as their record.

#### E-TRAIL-04 · A pin holds the sha256 of the upstream file the downstream gate recorded
Cites M1 ("each link pinned to its upstream hash"). Format: `trail/1:<64 lowercase hex>`. The hex is the
sha256 that the latest passed gate row of the edge's downstream stage recorded for the upstream file in
its `inputs`, never a value from the caller. All four edges take the pin from one source, a gate row's
`inputs` entry:

| Edge | Upstream file | Downstream stage whose row records it |
|---|---|---|
| element to requirement | the design doc that holds the element | `spec` |
| requirement to claim | the spec | `claim` |
| claim to test | the claims doc | `test` |
| test to commit | the locked test file | `handoff` |

For test to commit the pin also meets a second read: `git show <commit>:<path>` hashed must equal the
handoff gate row's recorded sha256. The handoff file's own `test_files` sha256 plays no part in the pin.
Why this source: it pins to the exact bytes a gate read when it passed, and it needs no
new hashing rule; the gate rows already hold the hash per file (`gate_phase.py` writes `inputs` as
`[{path, sha256}]`). Default: as written; one pin per edge.
Pass/fail: for each of the four edge kinds, the pin on the written row equals the sha256 in the named
downstream gate row's `inputs` entry for that upstream path. A pin in any other shape reads
`PIN_MALFORMED`.
Why: the same hash the box already trusted; a second hashing path could disagree with it.

#### E-TRAIL-05 · A stale, missing or malformed pin is red, never pass
Cites `PIPELINE.md:127-128` ("any orphan or stale hash = red") and the fail-closed rule. For every edge,
`derive` compares the pin with the sha256 of the upstream file on disk now (for test to commit, the file
inside the commit). Different: `PIN_STALE`, naming the edge and both hashes. The downstream row holds no
`inputs` entry for that upstream path: `PIN_UPSTREAM_MISSING`. The pin does not match `trail/1:` plus 64
hex: `PIN_MALFORMED`. The phase offers no `--accept` flag and no way to refresh a stale pin except a new
run after the upstream boxes re-ran. Default: as written.
Pass/fail: editing a locked test file on disk after the handoff gives `UPSTREAM_NOT_GREEN` first
(E-TRAIL-02: the codebase row's inputs hold the test files), so that is not the pin fixture. Test to commit:
the commit's copy (`git show <commit>:<path>`) differs from the handoff gate row's recorded sha256 while the
working copy still matches it; the edge reads `PIN_STALE`, and E-TRAIL-02 reads green with no stub. For the
other three edges, `PIN_STALE` is reached with E-TRAIL-02 stubbed to green (the stage-green check replaced by
a stub that reports all seven stages green): one edit to a design doc (element to requirement), to the spec
(requirement to claim) or to the claims doc (claim to test) reads `PIN_STALE` on that edge. A `spec` row whose recorded `inputs` omit the design doc reads
`PIN_UPSTREAM_MISSING`. A pin of `trail/1:abc` reads `PIN_MALFORMED`. None of the four ever yields exit 0.
Why: a pin that cannot go stale proves nothing; M1 wants the link tied to an upstream hash.

#### E-TRAIL-06 · Orphans are read both ways from the derived set; an empty trail fails
Cites M1 ("both directions") and `ledger.py:169-185`, whose kind order this keeps
(`TRAIL_KINDS = element, requirement, claim, test, commit`). The walk runs over the derived edge set, not
over the ledger table, so an old link row for a removed edge cannot hide an orphan. The nodes: every
element id of every design doc, every requirement id of the spec, every claim and test of the map, every
locked test file of the handoff, and the one commit. A node of kind K, except `commit`, with no edge to
K+1 is an orphan with `missing: "down"`; a node of kind K, except `element`, with no edge from K-1 is an
orphan with `missing: "up"`. Each orphan reads `{kind, id, missing: "down" | "up", neighbour: <kind name>}`; `neighbour` carries
what `ledger.py:182-184` calls `missing` (the kind name of the neighbour), while `missing` here names the
direction. Any orphan gives token `ORPHAN` and exit 1. A set with no
element at all gives `TRAIL_EMPTY` and exit 1: the ledger's `unknown` (`ledger.py:173-174`) stays the
word for a ledger with no links, and this phase maps it to a failing row. A locked test that no claim
names, a claim with no `covers`, and a commit with no test each read as orphans. Default: no
exemptions; a node cannot be waived.
Pass/fail: on a whole fixture, orphans is `[]`. Every fault below follows the fixture rule of
E-TRAIL-01 (fault in place, then fresh green rows over the edited files; the added test file has no
handoff entry in a real run, since the handoff gate refuses a test list that differs from the map's,
`truth_gate.py:1101-1105`, so the stub rows carry it). Drop a claim's `tests` line: that claim reads
`missing: "down"`, the test file it named reads `missing: "up"` at kind `test` when no other claim lists
it, its requirement reads nothing new, and exit is 1. Add a design element no requirement
cites: `missing: "down"` at kind `element`. Add a locked test file no claim lists: `missing: "up"` at kind
`test`. A fixture with a spec and no design doc gives `TRAIL_EMPTY`.
Why: M1 says both directions; the ledger walk already has the shape, but it reads a table that nothing
fills and exits 0 on an empty one, which would read as a pass in a gate.

#### E-TRAIL-07 · Where the phase sits in the workflow, and the arg that turns it on
Cites `PIPELINE.md:236` (the list ends `… → demo → trail`) and the byte-identical rule above. A new
optional arg `trail`, an object, turns the phase on; its paths default to the names the `truth` arg
already holds (`claims_path`, the map, the handoff; `pipeline.workflow.js:97`) and are required inside
`trail` when `truth` is absent. The phase runs after the last of the phases already there: after the
infra and codebase steps (`:346-460`) and after the qa tail (`:465-664`). `QA_BACK` sits at `:596` and its call at
`:664`, outside `main()`; the trail call goes right after that call and before `await refresh('run end')`
(`:665`), only when the run has not stopped (`result.stopped_at === null`, read after `QA_BACK`, which sets
`stopped_at` on a qa stop: `:539`, `:563`, `:592`). One mechanical relay agent runs one
command, `trail_gate.py drive`, and answers with the whole stdout object; the code cross-checks the
answer's `exit` against `process_exit`, the slug and the stage, as the other relay phases do
(`isVoid`, `:223`), and a void answer stops the run with `no_driver_answer`. The phase needs no
same-run `codebase` arg: it reads the ledger, so a later run can add it. A failing row ends the run with
`stopped_at: 'trail'`. Default: last, behind its own arg, no model. A run with `trail` absent writes no
`trail` row and logs nothing for it.
Pass/fail: run the stub workflow twice, once without `trail` (output equals the saved baseline byte for
byte) and once with it (the last entry of `phases` is `trail`). A relay answer whose `exit` differs from
`process_exit` stops with `no_driver_answer` and writes no row. A run stopped earlier (a failed
`codebase` row) never calls the trail relay. (No fixture here edits a gated file, so the fixture rule of
E-TRAIL-01 adds nothing to this element.)
Why: the trail needs every box above it green (E-TRAIL-02); running it last keeps one order and keeps
runs without the arg untouched.

#### E-TRAIL-08 · The per-element pill reads the trail row; the default pill read stays
Cites M1 ("status pills come from test results, never from hand edits") and BOX-12 (CONFORMANCE.md:20).
`ledger.py pills` keeps its fields and its bytes. A new opt-in flag, `pills --with-trail`, adds one field
per element, `trail`, with one of three words, read from the `elements` map of E-TRAIL-01 in the latest
`trail` gate row's report, and only while every path in that row's recorded `inputs` still hashes the same
on disk now: `traced` when the row has status `pass` and `elements[<id>]` reads `traced`; `broken` when
`elements[<id>]` reads `broken`; `unknown` in every other case (no row, a moved input, an element the map
does not name, an unreadable report). No command sets the field. The `pills` output lists only elements that have a link
row (`ledger.py:156`), which the phase writes on a green run, so before the first green run the list is
empty and every read stays `unknown`. Default: opt-in flag; the dashboard chip keeps reading the stage
row (`dashboard.py:48-51`).
Pass/fail: after a green run, `pills --with-trail` gives every element `trail: traced`. Edit one design
doc by one byte, with no fresh rows: every element reads `unknown` (a moved input). After a green run, plant
a dropped `Covers:` line under the fixture rule and run `drive` again: the row reads `fail`, and the
element whose chain lost the edge reads `broken` while the others read `traced`. With the `trail` row deleted from the
ledger copy, all read `unknown`. A call `pills --set-trail ...` exits 2 (no setter). `pills` without the
flag prints today's fields and no `trail` key.
Why: a pill must be derived and must go stale with its inputs; the locked ledger tests pin the default
output, so the new read sits behind a flag.

## How the slice enters the truth loop
`CLAUDE.md` §2 asks for claims, locked tests, a different-model review, a handoff and the execute loop.
The owner's rule (2026-11-20) holds: no claims until this design reads clean in the contradiction check, and
the loop starts on the owner's word. The claims then arrive in one truth round (ids `C-TRAIL-NN`, one known-bad
fixture per fixed word of E-TRAIL-01, a stub repo with a whole chain), with the test author retiring any
ledger or spec_check claim the flag changes (R-TRUTH-14). This doc cites no claim id yet.

## Non-goals
- The `trail` skill, the thin wrapper that calls this phase (`PIPELINE.md:279`, `:289`): a separate later
  row on the board, not designed here.
- Writing or editing PIPELINE.md, CONFORMANCE.md, README, the dashboard or any other file; needed
  changes go in the open questions.
- Qa checks as a trail kind: they join through the requirement id (`staging-qa-design.md:166`), so no new
  ledger link kind exists, and none is added here.
- A freshness gate inside default `pills()`; changing the locked ledger tests; changing `orphans()`.
- Demo and design sign-off rows (V5): `validated` stays the signoff read.
- Test granularity below the file, and any parser of a runner's output.
- Merging, pushing and any outward step.

## Open questions
Each default states what the build does until the owner decides.

1. **Source of element-to-requirement edges (E-TRAIL-03):** add the optional `--edges` flag to
   `spec_check.py` (default), or let `trail_gate.py` re-read the spec's citations with a copy of the
   parsing? Default: the flag; a second parser could disagree with the spec gate. Cost: one retire commit
   on the spec_check claims.
2. **Hand-written link rows (E-TRAIL-03):** red on any row without the `trail/1:` prefix (default), or
   report-only? Default: red. The ledger is append-only, so a stray row needs a new slug to clear; report-only
   would let a hand edit sit beside the derived trail.
3. **Pill default (E-TRAIL-08):** keep `pills` as is and add `--with-trail` (default), or make the trail
   field part of the default output? Default: the flag; the second changes locked ledger tests.
4. **Always force (E-TRAIL-01):** force every run (default), or add the codebase row's id to the trail
   row's `inputs` so resume can skip? Default: force; `gate_phase.py` hashes paths only, so the id needs a
   new input kind.
5. **Claim-to-test grain (E-TRAIL-03):** file (default; the map's `tests`) or test id (the handoff's
   `test_ids`)? Default: file; it matches the map and the handoff pin.
6. **Doc edits wanted after sign-off (existing drift, not edited here):** CONFORMANCE.md:20 and :28 still
   say pills read stage `ship`, while CONFORMANCE.md:45 records the move to `codebase`; PIPELINE.md:87
   reads "Extend" for M1; `PIPELINE.md:236` says every phase sits "behind `resume`", while the trail
   forces past it (E-TRAIL-01), so the line needs "except `trail`, which always runs". Default: the orchestrator edits them with the build; this slice edits none.
7. **Empty-ledger exit (E-TRAIL-06):** leave `ledger.py orphans` exit 0 on `unknown` (default; the phase
   maps it to a failing row), or change it to exit 1? Default: leave; its tests (`test_ledger.py:139-141`)
   pin it.
8. **Test-to-commit node set (E-TRAIL-06):** the handoff's `test_files` list (default), or the claims map's
   `tests` list? The handoff gate already fails when the two path sets differ (`truth_gate.py:1101-1105`),
   so on a green handoff row they match. Default: the handoff's `test_files`; a listed file with no claim
   edge reads as an orphan with `missing: "up"` (E-TRAIL-06), so a file outside the map never passes
   silently. The pin itself comes from the handoff gate row's `inputs` (E-TRAIL-04), not from this list.
   This question sets only the node set. The claim-to-test edges (E-TRAIL-03) always come from the map's
   `tests`.

## Revision notes
- Revision 1, 2026-12-01, Sonnet 5.5: first draft for sign-off. Read: PIPELINE.md (M1 row, trail lint
  line, ledger paragraph, data model, build step 7 and 8), CONFORMANCE.md (BOX-05, BOX-06, BOX-12,
  INV-M1), `ledger.py`, `gate_phase.py`, `spec_check.py`, `claims_check.py`, `write_handoff.py`,
  `codebase_gate.py`, `pipeline.workflow.js`, `dashboard.py`, and the infra-codebase, gate-phase,
  truth-phases, staging-qa and build-dashboard designs. Findings that shaped the draft: nothing writes
  `link` rows and `link()` accepts any pin (INV-M1 row), `spec_check` prints no element-to-requirement
  list, the ledger exits 0 on an empty trail, and an old link row would hide a removed edge in a walk over
  the table. Nothing built.
- Revision 2, 2026-12-01, orchestrator (Opus 5.5), from the I2 check (Haiku 5.5, BLOCK 2): dropped
  `--checker-name` from the `drive` command (gate_phase refuses it on a non-infra stage); `ledger.py:155` cite
  moved to `:156`; open question 8 added from a non-blocking note.
- Revision 3, 2026-12-01, Sonnet 5.5 (round 2 fix, rulings T1-T5 and three folded notes):
  - T1: orphan record is `{kind, id, missing: "down"|"up", neighbour}`; `neighbour` carries the ledger's `missing`.
  - T2: test-to-commit `PIN_STALE` fixture rewritten (commit copy differs from the handoff row's hash); other three edges name the E-TRAIL-02 stub.
  - T3: one fixture method (fault, then fresh green rows), stated once in E-TRAIL-01 and cited by E-TRAIL-03, -06, -07, -08.
  - T4: the test-to-commit pin comes from the handoff gate row's `inputs`, same as the other edges.
  - T5: `elements` defined as `{<id>: "traced"|"broken"}`; E-TRAIL-08 reads that map.
  - Folded: open question 8 cites `truth_gate.py:1101-1105`; blank `model` holds only without `--model`; open question 6 lists CONFORMANCE.md:20/:28/:45 and PIPELINE.md:87.
- Revision 4, 2026-12-01, Sonnet 5.5 (fix round 3, Mike-approved past the cap; rulings T-r3-1 to T-r3-3 and the fold-in):
  - T-r3-1: design docs cited to `pipeline.workflow.js:198` / `:606`; `truth_gate.py:321-333` for the rest (fixture rule, E-TRAIL-02).
  - T-r3-2: `EDGE_SOURCE_UNREADABLE` gets a trigger (gate rows green, one source unparseable or `git show` fails) and a fixture (E-TRAIL-03).
  - T-r3-3: E-TRAIL-01 names `PIPELINE.md:236` as overridden for `trail`; the line joins the doc-change list (open question 6).
  - Folded: N1 test up-orphan in the dropped-tests fixture; N2 `claims_check.py:456-458`; N4 trail placement after `:664`; N5 open question 8 scope; N6 inspection record flags.
