# V-trace view — invariant claims

> source: ../design/v-trace-design.md sha256:f7beeee3e697fb9f9848f692b28a6fe482b82f7a9b7a55978dbd93d486fc1970
> source: ../../skills/truth-telling/references/TRUTH-TELLING-DESIGN.md sha256:7b77eef2d8a768f636027a2ac8467ae8ec55a081001638f1c82b9470f78b5196
> source: ../symmetry/v-fold.md sha256:93d460aabf596585c2040d4d50289a6fb3f42e16ac6ddfc6dc6a160ad82feaab
> source: ../symmetry/rings.md sha256:b6ff7617e7a8b2a087dd5653fd2d76188316ce42756e028c656f13c8c73a74b5
> source: ../design/staging-qa-design.md sha256:b2fa86ad5ae4fa937125e5d2fb7f02a48fa524cd7e589feefff65e56122928d1
> source: ../design/trail-design.md sha256:b4692a760fdd97f2e9a11e55c6f5f514104a978f88b744ddf14cd65cad1b3d39
> source: ../../skills/pipeline/scripts/gate_phase.py sha256:e086657ba8f0ec78153c706715bc7a3ab794de751f147f034a84113bb5e353d0
> source: ../../skills/pipeline/scripts/ledger.py sha256:5bb638888434213731a6e7bfb685abe73b417d1863eca5a81d261fd230d66dcc
> source: ../../skills/pipeline/scripts/qa_check.py sha256:8f51e3f25eacde67f1d57e7153477f4a4225bd1eeba66189c5f9d19258652310
> source: ../../skills/pipeline/scripts/dashboard.py sha256:d60e1111bf867396cdb1573b0416c284feb5777e3d84a000be76f4db897e93e9
> source: ../../skills/pipeline/scripts/spec_check.py sha256:a090a9d871b6931b0507bc7a79f6237f38d851fdfcd093dd0e20efaa3f5dd827
> source: ../../skills/truth-telling/scripts/claims_check.py sha256:e660de6d462a9e0909115b7cc8baa6c20485e51f54e6ed3714ed2aa73a29861b

**Written against.** The V-trace design, revision 2, signed 2026-12-01 (`../design/v-trace-design.md`): elements
E-VTRACE-01 to E-VTRACE-12 and open questions 1 to 10 with their ten signed defaults. The design wins over this doc.
A gap the design leaves open lands in section 6 as a question with a default, never as a silent choice.

**No spec layer.** This feature goes from design to claims with no `-spec.md` (the signed default of open question 5).
So each claim's `Covers:` line names E-VTRACE ids directly. Until a spec lands, the view's own feature (slug
`v-trace`) must read `NO_SPEC_LAYER` (C-VTRACE-26).

**Change request (what the build adds).** Two new scripts beside the pipeline scripts: a read-only view
(`trace_view.py`, name from the design) and a marks writer (`trace_marks.py`, name from the design). One small step
in the codebase gate that keeps the per-id statuses it already reads. Two settable fields on the board tool
(`Ring`, `Targets`) and a machine-readable board list. A `TRACE` block and a "V" tab on the pipeline page.
Nothing else changes (C-VTRACE-48).

**Under change (named, never pinned).** `codebase_gate.py` changes with the build, so a pin would drift. A claim that
compares against "today" takes the base text from git (BASE below) and checks its hash first.

| File | sha256 at BASE |
|---|---|
| `skills/pipeline/scripts/codebase_gate.py` | `fdd2ea467f1363c6a78b1f446461a949f206e294d2d5d7f86abd6a11d9765163` |

BASE = commit `17465bdfdbcae30fa36bc43efacf018bceaa1a38` (the loop-glue pin-resolver commit; the build branch merged it, so it counts as base, not as build).

**Today (at BASE).**

- No `trace_view.py`, no `trace_marks.py`, no `.truth/trace/` folder, no `Ring` or `Targets` board field, no `TRACE`
  block. Every claim below reads red against BASE for the plain reason that the thing does not exist.
- The codebase gate reads the runner's per-id `results` object from a temp file, judges it, and unlinks the file
  (`run_step`). The `codebase` gate row keeps one status and the red ids. No path keeps the per-id object.
- `.truth/.gitignore` holds `ledger.db`; `qa_check.py` appends `qa/`, `dashboard.py` appends `dashboard-lint/`. Nothing
  appends `trace/`.
- `.truth` sits in the codebase gate's owned set, so a file written under `.truth/` never makes the tree dirty.

---

## 0. Shared definitions

### 0.1 Words (used by every claim)

| Word | Meaning |
|---|---|
| F, slug | One feature. Its files: `docs/design/<slug>-design.md`, `docs/specs/<slug>-spec.md`, `docs/specs/<slug>-claims.md`, `docs/specs/<slug>-claims-map.json`, `docs/specs/<slug>-handoff.json` (any may be absent). A feature exists when at least one of the five exists. |
| REPO | A scratch git repo the test builds from fixtures. Never a real project, never this repo. |
| AREA | The code inside an id (`E-<AREA>-NN`). Read from the ids in the feature's own files. Never read from a constant. |
| id kinds | `E` design element (defined by a header line `#### E-<AREA>-NN · ...`), `R` requirement (a header line `#### R-<AREA>-NN · ...`), `C` claim (a header line `#### C-<AREA>-NN · ...`). A strict id matches `(?<![A-Za-z0-9_-])[ERC]-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])`. A mention in prose never defines an id. |
| edge | `R cites E` on the R's `Elements:` line; `C cites R` on the C's `Covers:` line (a line that starts exactly `Covers:`); `C backs tests` through the claims map's `tests` list. |
| grain | `id` when a test id's own name joins it to a claim; `file` when only the claims map joins it (C-VTRACE-17). |
| TV | The read-only view tool (`trace_view.py`). Writes only its per-feature JSON files. |
| TW | The marks writer (`trace_marks.py`). Writes only the marks file and one line in `.truth/.gitignore`. |
| M | The marks file `.truth/trace/<slug>/marks.jsonl`. Gitignored, append-only. |
| KF | The kept per-id file: the codebase gate's per-id statuses for one run, bound to the run's commit and gate row (C-VTRACE-19, 20). |
| GR | A gate row in the ledger (`ledger.jsonl`): fields `id, slug, stage, checker, status, input_hash, inputs, report, model, at`. `input_hash` = sha256 of the newline-joined `<path> <sha256>` lines over the sorted unique `inputs`. |
| packet | `docs/design/review/<slug>-pNN.json`, schema `truth-design-packet/1`: an `elements` list of `{id, sha256, ...}` and optional `withdrawals`. A ledger `signoff` row holds `element_id, owner, decision_id, verdict, at` and no hash. |
| BD | The stub board: a JSON file the test writes, plus a call log. It serves a list read and records every write call. Default shape in open question 11. A test never touches a real board. |
| PG | The page generator that copies TV's JSON into the page's `TRACE` block. It lives outside this plugin (open question 11); its contract here is in words (C-VTRACE-43, 44). |
| PAGE | A stub pipeline page the test writes, holding a `STATUS` block, other tabs, and (when on) the `TRACE` markers. |
| result words | In a mark or on an id: `pass`, `fail`, `stale`, `none`. Per-test statuses from the runner: `pass`, `fail`, `skip`, `error`. |
| gap words | `R_NO_E` `E_NO_R` `R_NO_C` `C_NO_R` `C_NO_TEST` `TEST_NO_C` `R_NO_CHECK` `C_NO_NAMED_TEST` `NO_SPEC_LAYER` `NO_CLAIMS_LAYER` `RING3_NO_IDS` `NO_RESULT`. The set is closed: twelve words, no other. |
| other fixed words | `no sign-off` (ring 3 rung with no packet), `DROP_NO_CLAIM`, `false_positive`, `RED_NO_TASK`, `STUCK`, `ring mismatch`, `target not found <id>`, `ring-only`, `unplaced`, `edges: derived-by-view`, `no demo phase yet` (ring 3's right leg, the design's `demo: no phase yet`). |
| the summary line | `gaps: <n> (R_NO_C <k>, C_NO_TEST <k>, ...)` per feature (C-VTRACE-27). |

### 0.2 Calls (what a test drives; the claims state effects, the builder fixes the command lines, open question 11)

| Call | Effect a test reads |
|---|---|
| `view(REPO, slug or all, board=BD, out=DIR)` | exit code, stdout, the JSON files under DIR, and a before/after snapshot of every file in REPO, in the ledger, and in BD's call log |
| `marks(REPO, slug)` | exit code, stdout (findings with line numbers), and the bytes of M before and after |
| `gate(REPO, slug, ...)` | the codebase gate run as a user runs it; exit code, stdout, ledger row, KF |
| `board_set(BD, key, field, value)` and `board_list(BD)` | the board tool's contract through BD (C-VTRACE-32, 33, 34, 38) |
| `render(PAGE, DIR)` | PG's output page bytes and any backup file |

Exit codes. TW and TV: 0 clean; 1 findings or bad input found (output still written, nothing dropped); 2 a refusal
(usage, missing repo, unknown slug, unreadable board): nothing written. Open question 11 holds this as a default.

### 0.3 Oracles and fixtures (independent of the code under test)

- **Counts come from the test's own grep** over the fixture files (header lines, `Elements:` lines, `Covers:` lines),
  never from TV's output (tripwire T-OWN). A fixture's expected answer is written by hand.
- **Invented names only.** Features `acme-widget` (AREA `WID`) and `acme-gizmo` (AREA `GIZ`); a third, `acme-orb`
  (AREA `ORB`), has no spec layer. Test names `test_c_wid_07_<words>`. A fixture never holds a real project, person,
  account, host path or test command. Two areas are the minimum so a hard-coded area fails (C-VTRACE-49).
- **Fixture size.** `acme-widget`: 3 E, 6 R, 9 C, 11 test ids over 4 test files; every R cites an E, every C cites an R,
  every R is covered; 2 claims have no named test. Expected counts: 3 / 6 / 9.
- **A copy, never the original.** Each mutation (remove a line, edit a byte) happens in a scratch copy of the fixture.

### 0.4 Tripwires (every check obeys these; a check without them reads red)

| Tripwire | Rule |
|---|---|
| T-COUNT | A check that counts asserts the count is exactly the hand-written number, and that it exceeds zero where the fixture holds items. `0 == 0` passes nothing. |
| T-PRE | Before each action the check asserts the fixture holds the precondition (the line exists, the file hashes as written). A guard that skips on a failed precondition reads red. |
| T-EXACT | Equality on whole values (whole JSON documents, whole lines, whole byte strings), never `in` on a substring, unless a claim says "contains". |
| T-OWN | The expected value never comes from the tool under test. |
| T-ONCE | One mutation per case. A case that plants two faults proves neither. (A claim that needs a pair says so.) |
| T-NOSKIP | A skipped or xfail'd case reads red. No retry loop turns a red case green: a case runs once per fixture. |
| T-FRESH | A result read in a check comes from a run the check started, in a clean scratch folder. A leftover file from an earlier case never feeds a later one. |

### 0.5 Ring table (from `../symmetry/rings.md`)

| Ring | Left-leg id kind | Right-leg result sits on | Rolled up from |
|---|---|---|---|
| 0 | C (and tests under it) | C | the test ids under the claim |
| 1 | R | R | the staging checks that cite that R |
| 2 | E | E | the owner-test checks that cite that E |
| 3 | E (with its sign-off mark) | E | the stakeholder sign-offs; later the demo |

---

## 1. Element table (every E-VTRACE id -> claims)

| Element | Title | Claims |
|---|---|---|
| E-VTRACE-01 | One V per feature; each ring holds one id kind; the tree hangs from the spec id | 01, 02, 03, 23, 41, 42, 49 |
| E-VTRACE-02 | Ring 3 left leg cites E ids; no id kind of its own | 04, 05, 15, 29 |
| E-VTRACE-03 | Each ring's result sits on its own level's id and rolls up from finer results | 06, 07, 08, 09, 12, 16, 21 |
| E-VTRACE-04 | One marks file holds every ring's result; the ledger keeps hashes; no hand edit | 07, 08, 09, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 46, 48 |
| E-VTRACE-05 | A gap draws as a hole with a fixed word, both directions | 03, 05, 07, 17, 23, 24, 25, 26, 27, 45 |
| E-VTRACE-06 | Red at an outward ring shows the drop inward on the claims under the red id | 28, 29, 30, 39 |
| E-VTRACE-07 | The board gains `Ring` and `Targets`; every other field keeps its meaning | 32, 33, 34, 48 |
| E-VTRACE-08 | Heartbeat and STUCK come from the board as it stands | 31, 35, 36, 38, 45 |
| E-VTRACE-09 | Per-test rows stay off the board | 37 |
| E-VTRACE-10 | A read-only tool joins three layers and writes one JSON per feature | 13, 26, 31, 38, 39, 40, 41, 42, 48, 49 |
| E-VTRACE-11 | A "V" tab on the pipeline page: a V per feature, drill-down per id, stuck first | 43, 44, 45, 46 |
| E-VTRACE-12 | Keep drafts and add fields now; sub-issues track tasks, not ids | 47 |

Claim numbers drop the `C-VTRACE-` front. Every element has at least one claim. The view's own feature has no spec layer, so each claim's `Covers:` line names E-VTRACE ids directly.

---

## 2. Claims

### 2.1 Left leg: the ids

#### C-VTRACE-01 · The view lists each feature's ids by kind, from its own files, with the area code read and never assumed

Covers: E-VTRACE-01

**Predicate.** For one feature F, TV's JSON holds, per ring, exactly the ids the feature's own files define by a header
line: ring 3 and ring 2 hold the E ids of the design doc; ring 1 holds the R ids of the spec; ring 0 holds the C ids
of the claims doc. Each id appears once, with its title (the text after the `·` of its header) copied byte for byte.
The id sets equal the sets of the test's own grep over the same files (set equality, not just count). The order is
fixed: kind, then area, then the number read as an integer (`C-WID-99` before `C-WID-100`). An id that appears in
prose without a header is no id. A spelling that fails the strict id pattern (`c-wid-07`, `C-WID-7`) is no id. The AREA
comes from the ids in the file, so a second feature with another area (`GIZ`) draws its own ids and nothing of `WID`.
An id defined by two headers in one file shows once and adds one `bad_input` entry with code `duplicate_id` (exit 1).
TV reads the repo's files and its own inputs only: a file already under its output folder never counts as an input.

**Scope.** Every feature in the repo, every run.

**Min class.** E3 (a run on fixtures plus the test's own grep). Plus E4 in B_o: the plugin's own `staging-qa` feature
copied into a scratch repo.

**Violation.** A missing id; an extra id; an id on the wrong ring; a prose mention shown as an id; a duplicate shown
twice or shown with no `bad_input`; an area code held as a constant; ids sorted as text; a title cut or changed; an
id taken from an earlier output file.

**Check.** 01a: `acme-widget`: the id sets per ring equal the grep sets (3 E, 6 R, 9 C), titles equal. 01b:
`acme-gizmo` beside it: each feature holds only its own area. 01c: add 100 claims `C-WID-90..189` to a copy: `C-WID-99`
sorts before `C-WID-100`. 01d: a prose line in the claims doc names `C-WID-77`: not in the output. 01e: a header
`#### c-wid-07 · x` and `#### C-WID-7 · x`: neither appears. 01f: a copy where `C-WID-03` has two headers: one
entry, one `duplicate_id`, exit 1. 01g: a stale output folder already holds a JSON for `acme-widget` that lists
`C-WID-77`: after the run it is gone. 01h (B_o): the plugin's own `staging-qa` files copied: 11 E, 33 R, 48 C, the
grep counts of the design's "what exists today" table.

**B_f.** `C-VTRACE-01.fixtures/`: the 01c, 01d, 01e, 01f and 01g copies, each with its expected whole JSON. Mutants
that must turn it red: area `STAGE` held as a constant; ids sorted as strings; a prose id counted; the first of
two duplicate headers dropped with no `bad_input`; the output folder read as an input.

**B_o.** 01h, the plugin's own feature, with counts from the design's own table.

**Tautology notes.** T2: a fixture with zero ids passes a count of `0 == 0`; closed by T-COUNT and a hand-written
non-zero count. T5 (a view that reads its own output): 01g seeds a wrong output first and shows it never feeds the
next run. T13 (scope from the sink): the id sets come from the test's grep over source files, never from TV's JSON.
A second area (`GIZ`) in the same repo closes the hard-coded area (T12 echo).

**Today.** Red: TV does not exist.

#### C-VTRACE-02 · Edges come from three citation lines; the output says where they came from, and a pinned trail wins

Covers: E-VTRACE-01

**Predicate.** The edge set in TV's JSON holds exactly three kinds: R to E (each id on the R's `Elements:` line, a line
that starts exactly `Elements:` plus the lines after it up to the next blank line); C to R (each id on the C's `Covers:`
line, read the same way); C to tests (each file in the claims map's `tests` list for that claim). The edge sets equal
the test's own grep and map read, as sets. The JSON key `edges` reads exactly `derived-by-view` when TV derived
them. When the ledger holds the pinned link rows of the trail phase for the feature, TV uses exactly those edges, the
key reads `trail`, and TV builds no second set: when the two disagree, the output shows the pinned set and none of the
disagreeing citation edges. An edge never appears twice. A citation line inside a fenced code block counts for no edge.

**Scope.** Every feature, every run.

**Min class.** E3. The trail half waits on the trail phase's link format (design E-TRAIL-03): its fixture rows come
from the ledger's own `link` verb, never from rows the test invents.

**Violation.** An edge missing or extra; `edges` reading anything else when derived; a derived set shown as pinned; a
second edge set merged with the pinned one; a fenced example read as a citation; an edge counted twice.

**Check.** 02a: `acme-widget`: R to E, C to R, C to tests equal the grep sets; `edges` reads `derived-by-view`. 02b: a
claim section that holds `Covers: R-WID-01` inside a fenced block and no real `Covers:` line: no edge. 02c: a
two-line `Covers:` block (`Covers: R-WID-01,` then `R-WID-02` on the next line): both edges. 02d: a map entry that
lists a test file twice: one edge. 02e (after the trail phase): link rows that put C-WID-04 under R-WID-05 while its
`Covers:` line says R-WID-02: the output holds the R-WID-05 edge only and `edges` reads `trail`.

**B_f.** 02b, 02c, 02d, 02e fixtures with whole expected JSON. Mutants: fenced lines read; `edges` fixed to
`trail`; the two edge sets merged; the second line of a block dropped; the edge list not deduplicated.

**B_o.** The design's own pass line: for `staging-qa`, every C sits under at least one R and every R under at least one E
(counts 48 and 33 from the grep).

**Tautology notes.** T10 (same-source oracle): the expected edges come from the test's own regex over the fixture, a
regex written apart from TV's. A fixture whose every edge connects passes a "no orphan" check vacuously, so 02b and
02c each include one id that connects only through the rule under test.

**Today.** Red: TV does not exist.

#### C-VTRACE-03 · A citation that points nowhere or reads wrong lists itself; no citation is dropped quietly

Covers: E-VTRACE-01, E-VTRACE-05

**Predicate.** TV's JSON holds a `bad_input` list. Each entry holds `file`, `line`, `code`, and the id or text at fault.
The codes, a closed set for this claim: `unknown_target` (a `Covers:` id that no claims-side file defines as R, or an
`Elements:` id that no design header defines as E; never fired when the cited layer has no file at all, so a `Covers:` id
goes unflagged with no spec file and an `Elements:` id goes unflagged with no design file, C-VTRACE-26; a file that
exists but holds no id of that kind still lists each citation), `wrong_kind` (any strict id of a kind other than the one
the line takes: an `Elements:` line that cites an R or C id; a `Covers:` line that cites an E or C id), `loose_id` (a token that reads like an id but fails the strict pattern), `duplicate_id`
(C-VTRACE-01), `bad_marks_line` (C-VTRACE-10), `bad_map` (a claims map that does not parse or lacks `tests`). A
citation that points at an unknown id adds no edge. The claim that holds only unknown citations reads `C_NO_R`
(C-VTRACE-23). Any `bad_input` entry makes TV exit 1; the JSON is still written whole; every other id still renders.

**Scope.** Every input file TV reads.

**Min class.** E3.

**Violation.** A bad citation that vanishes from the output; a bad citation that adds an edge; exit 0 with a
`bad_input` entry; a run that stops at the first bad entry and leaves the rest unread; a bad line that blanks the feature.

**Check.** 03a: `Covers: R-WID-99` (no such R): `unknown_target`, no edge, claim reads `C_NO_R`, exit 1. 03b: an
`Elements:` line citing `C-WID-01`: `wrong_kind`. 03c: `Covers: R-wid-02`: `loose_id`. 03d: a claims map with a
claim entry holding no `tests` key: `bad_map`, the claim reads `C_NO_TEST`. 03e: three bad lines in one file: three
entries, every other id present. Each case asserts the whole `bad_input` list.

**B_f.** 03a..03e copies. Mutants: unknown citation skipped with no entry; unknown citation added as an edge; stop at
the first bad entry; exit 0 with entries; a `wrong_kind` read as an edge.

**B_o.** none (no outside tool lists bad citations).

**Tautology notes.** T4 (guarded assert): each case first asserts the fault line sits in the copy (T-PRE). A view that
swallows an exception and prints an empty list passes "no bad lines" on a clean fixture, so 03e proves a non-empty
list for a known-bad input and an empty list for the clean `acme-widget`.

**Today.** Red: TV does not exist.

#### C-VTRACE-04 · Ring 3 on the left leg shows, for each design element, the stakeholders' answer at the hash they saw

Covers: E-VTRACE-02

**Predicate.** For each E, ring 3 shows one sign-off word: `yes`, `no` or `none`, plus the packet id it stands on. It
reads the latest packet (highest `pNN` of the feature, schema `truth-design-packet/1`) whose `elements` entry for E
holds a `sha256` equal to the hash of E's block now on disk, computed by the design-docs skill's own block hash
(never a second rule). The search covers every packet, so an older packet whose hash equals the bytes now on disk
stands even when a newer packet holds other bytes for E (the skill's own rule: `latest_holder` in `design_review.py`,
the `held` set in `design_check.py` `signoff_gate`). When no packet's entry for E holds that hash but some packet holds
a live entry for E, the word is `stale` (C-VTRACE-05). Otherwise the word is `yes` only when every stakeholder in that entry's `signers` list holds a latest ledger
`signoff` verdict of `yes` for E; `no` when any signer's latest verdict is `no`; `none` otherwise (some signer has
no row). An E with no `elements` entry in any packet reads `none` with the gap `RING3_NO_IDS` only when the feature
has no packet at all (C-VTRACE-26); with a packet that omits E, the E reads `none` and carries no gap word of its own.
No `S-` id and no new link kind appear in the output.

**Scope.** Every E of every feature that has a design doc.

**Min class.** E3 (the packet and ledger rows made by the design-docs skill's own verbs in the scratch repo) + E4 in B_o.

**Violation.** A `yes` with one signer missing or one `no`; a `yes` read from a packet on other bytes (C-VTRACE-05); a
verdict read from a withdrawn entry; a word for E taken from another E's rows; an `S-` id or a new link kind in the
output.

**Check.** Signed fixture `acme-widget` (3 E, two signers each). 04a: all six rows `yes`: each E reads `yes` at the
packet's hash. 04b: one signer's latest row for E-WID-02 is `no` after an earlier `yes`: E-WID-02 reads `no`, the others
`yes`. 04c: one signer has no row for E-WID-03: `none`. 04d: signer A answers `yes`, then a later row says `no` (the
reopen-scan row): `no`. 04e: grep the output for `S-` ids and for any link kind other than the pipeline's own: none.
04g: sign `p01` (all `yes`), edit E-WID-01, release `p02` (new hash), then restore E-WID-01's `p01` bytes on disk: no
packet holds the current bytes in `p02` but `p01` does, so E-WID-01 reads the word from the `p01` rows (`yes`) and
names `p01`, never `stale`; change one more byte (no packet holds it): `stale`.

**B_f.** 04b, 04c, 04d, 04g. Mutants: `yes` on a majority; `yes` when any signer says yes; the earliest row wins; a
withdrawn entry read as live; the verdict taken per packet and not per element; only the newest packet searched (04g
reads `stale`).

**B_o.** The design-docs skill's own `design_check.py --signoff` on the same scratch repo: it exits 0 exactly when
every E reads `yes` in TV (and not otherwise). The skill is the independent oracle.

**Tautology notes.** T5/T10: the test builds packets and rows with the design-docs skill's own commands, not with
fixture bytes it computes from TV's rule. T2: the signed fixture has non-empty `signers`; an entry with an empty
`signers` list must read `none`, never `yes` (a vacuous "every signer said yes"); 04f covers it: empty `signers` reads `none`.

**Today.** Red: TV does not exist.

#### C-VTRACE-05 · A sign-off on old bytes reads stale; with no packet the rung reads `no sign-off` and holds no green

Covers: E-VTRACE-02, E-VTRACE-05

**Predicate.** When E's block on disk now hashes differently from the `sha256` for E in every packet that holds a live
entry for E (the newest and every older one), ring 3 for E reads `stale` (never `yes`, whatever the ledger rows say).
When any packet's entry for E holds the hash on disk, E does not read `stale`: C-VTRACE-04 gives its word from the
latest such packet (an older packet counts when a newer one holds other bytes). A feature with a design doc and no packet: its ring 3 rung reads
the words `no sign-off`, each E on it reads `none`, the gap `RING3_NO_IDS` fires once for the feature (C-VTRACE-26),
and no chip on that rung and none of its children draws green. A withdrawn element (an entry under `withdrawals`) reads
`none`. A packet that does not parse, or has another schema, is `bad_input` (`bad_packet`) and counts as absent for the
elements it would have held (exit 1).

**Scope.** Every ring 3 rung.

**Min class.** E3.

**Violation.** A `yes` on edited bytes; a `stale` for E while an older packet holds the hash now on disk (C-VTRACE-04);
a green chip on a rung with no packet; `no sign-off` missing; `RING3_NO_IDS`
missing or fired for a feature that has a packet; a withdrawn element read as signed.

**Check.** 05a: sign a fixture, then change one byte of E-WID-01's block in a copy: E-WID-01 reads `stale`, the
other two `yes`. 05b: delete the packet files: the rung reads `no sign-off`, every E `none`, `RING3_NO_IDS` 1, and a
walk over the output finds no green token under ring 3. 05c: withdraw E-WID-03 through the skill's verb: `none`. 05d: a
packet file that holds `{}`: `bad_packet`, exit 1. 05e: the 04g fixture after a further byte change (no packet holds
the bytes on disk, two packets hold E): `stale`; with the `p01` bytes restored it does not read `stale` (04g).

**B_f.** 05a, 05b, 05c, 05d, 05e. Mutants: `stale` judged against the newest packet only; hash compared on the file and not the element block; `no sign-off` printed with a
green chip; the ledger row read alone; a withdrawn entry treated as live.

**B_o.** `design_check.py --signoff` exits non-zero in 05a (an edited element at its current hash holds no yes), the same
verdict TV gives.

**Tautology notes.** T2 vacuous "all stale": 05a keeps two E on `yes` so a view that stales everything fails. The
no-green walk (05b) reads the whole JSON for the green token and for any `pass`/`yes` value on ring 3.

**Today.** Red: TV does not exist.


### 2.2 Right leg: the results

#### C-VTRACE-06 · An id's result rolls up from the finer results under it by one fixed rule

Covers: E-VTRACE-03

**Predicate.** Let S be the finer results under one id on its ring: for a C, the test ids under it; for an R, the staging
checks that cite it; for an E at ring 2, the owner-test checks that cite it. Each member reads `pass`, `fail` (a runner
`fail` or `error` counts here), `stale` (it stands on bytes that changed, C-VTRACE-21) or `other` (a runner `skip`,
a check that did not run, a missing result). The id reads, first rule that applies:
1. `fail` when any member reads `fail`;
2. `stale` when no member reads `fail` and any member reads `stale`;
3. `pass` when S holds at least one member and every member reads `pass`;
4. `none` in every other case (S empty; any `other` member with no fail or stale).

Rule 1 beats rule 2 (default, open question 15). A `skip` never reads as pass. An `error` never reads as pass. The rule is
the same at rings 0, 1 and 2. It runs in one place and one direction: from members to the id, never from an id to its
members.

**Scope.** Every id on rings 0, 1, 2.

**Min class.** E3.

**Violation.** A pass with any member not pass; a pass over an empty set; a skip or error read as pass; a fail hidden
by a stale or a pass; a stale hidden by a pass; a `none` that should read fail.

**Check.** A table of cases, each in its own fixture (T-ONCE), asserting the whole mark line the writer appends and the
id's word in the view: 06a `[pass,pass]` → pass; 06b `[pass]` → pass; 06c `[pass,fail]` → fail; 06d `[pass,skip]` → none;
06e `[pass,error]` → fail; 06f `[]` → none; 06g `[skip]` → none; 06h `[stale,pass]` → stale; 06i `[stale,fail]` → fail;
06j `[stale,skip]` → stale; 06k `[error]` → fail; 06l `[skip,skip,pass]` → none. The same table runs on ring 0 (test
ids), ring 1 (staging checks) and ring 2 (owner checks).

**B_f.** `C-VTRACE-06.fixtures/` holds the 12 rows on three rings (36 cases) with the expected word. Mutants: skip
counted as pass; error counted as pass; empty set counted as pass; any-pass counted as pass; stale beats fail; a
single member decides.

**B_o.** A hand-checked boolean oracle written in the test as a literal truth table (not a function of TW), reviewed
against the design's pass/fail line: 2 staging checks on one R, one pass and one fail → R `fail` and the E above it
unmarked at ring 2.

**Tautology notes.** T10: the expected words come from the literal table above, never from running the rule. T2: rows 06f
and 06g prove the empty and skip-only sets; a rule that says `pass` on `all([])` fails 06f. T4: each case asserts S's
members first (T-PRE), so a run that never reads them reads red.

**Today.** Red: TW does not exist.

#### C-VTRACE-07 · Nothing turns green from an empty set, a missing store or a zero count

Covers: E-VTRACE-03, E-VTRACE-04, E-VTRACE-05

**Predicate.** Every route to an empty set reads `none` and draws grey, never `pass` and never green: no marks file; an
empty marks file; a ring with zero ids (ring 1 of a feature with no spec); an id with no finer result; an id whose
finer results are all `skip`; an R exempted from QA (it reads `none`, and `R_NO_CHECK` does not fire for it); a ring 2
with no picks file; a ring 1 with no results file. A rung that holds zero ids shows the count `0/0` and a hole, never
a full bar. The per-ring count reads `<ids with pass>/<ids>`; a count of `n/n` with `n = 0` is a hole, not a pass. No
feature-level or ring-level word reads `pass` or `closed` unless at least one id on it reads `pass`.

**Scope.** Every ring, every feature, the JSON and the page chips (C-VTRACE-45).

**Min class.** E3.

**Violation.** A `pass` word, a green token or a `closed` flag anywhere in the output of a feature whose marks hold no
`pass` line; a `0/0` shown as full; an exempt R shown green.

**Check.** 07a: `acme-widget` with no `.truth/trace` folder at all: a walk over the output finds no `pass` value and no green
token; every id `none`; counts `0/9`, `0/6`, `0/3`, `0/3`. 07b: M exists and holds zero bytes: same. 07c: `acme-orb` (no spec):
ring 1 holds zero ids, shows `0/0`, a hole, no green. 07d: a checks file that exempts R-WID-04 with a reason: R-WID-04
reads `none`, no `R_NO_CHECK` for it. 07e: a runner result where every test of a claim reads `skip`: the claim reads
`none`. 07f: delete `staging/results.json` of a feature whose M holds an earlier ring 1 `pass`: the writer's next
line for each R is `none`, never a carried `pass`.

**B_f.** 07a..07f. Mutants: `all([])` read as true; `0/0` read as 100 percent; a missing store read as pass; an exempt R
read as pass; a skip read as pass; an old mark carried after its source vanished.

**B_o.** Walk the real output with a recursive check for the tokens `pass`, `yes` and any hue in the green family
(C-VTRACE-45's table); the test holds its own list of those tokens, apart from TV's palette.

**Tautology notes.** T2 is the centre of this claim. The walk must count what it walked (T-COUNT: at least the ids of the
fixture) so an empty output cannot pass "no green found". T5: 07f proves the file TW reads is not the file TW wrote.

**Today.** Red: TV and TW do not exist.

#### C-VTRACE-08 · Each ring's result sits on its own ring's id kind, and a result never crosses a ring

Covers: E-VTRACE-03, E-VTRACE-04

**Predicate.** Ring 0 marks name a C id; ring 1 marks an R id; ring 2 and ring 3 marks an E id. A mark whose id kind does not
match its ring is `bad_marks_line` (reader: listed, ignored for results, exit 1; writer: never written). An id's word
at one ring never sets its word at another: an R reading `fail` at ring 1 leaves the E above it at ring 2 as it stood
(`none` when no ring 2 mark exists), neither `pass` nor `fail`; an R reading `pass` does not make its E pass at ring 2; a ring 0
`pass` on every claim under an R does not make the R pass at ring 1. A ring opens only after the ring inside it
closes green (`../symmetry/rings.md`): a ring 1 mark on R where any claim under R has no ring 0 `pass` is shown, with
the note `inner ring not green`, and never reads green on the page.

**Scope.** Marks and view output.

**Min class.** E3.

**Violation.** A cross-kind mark accepted; a ring 2 word derived from ring 1; a ring 1 `pass` shown green over a red or
missing ring 0; a ring 0 pass lifted to its R.

**Check.** 08a: staging-qa-like fixture: 2 staging checks on R-WID-03, one pass, one fail: R-WID-03 ring 1 `fail`; E above (E-WID-02)
ring 2 `none`; its claims drop (C-VTRACE-28). 08b: both pass: R-WID-03 ring 1 `pass`; E-WID-02 ring 2 still `none`. 08c: a
hand line `{"ring":0,"id":"R-WID-03",...}`: `bad_marks_line`. 08d: a ring 1 `pass` on R-WID-03 while one claim under it holds ring 0 `fail`:
the page chip for R-WID-03 is not green and carries `inner ring not green`.

**B_f.** 08a..08d. Mutants: ring 2 word copied from ring 1; ring 1 lifted from ring 0; no ring check on the id kind;
`inner ring not green` never printed.

**B_o.** `../symmetry/rings.md` and `../symmetry/v-fold.md`, read as text by the test: the sentence on "a ring opens only
after the ring inside it closes green" is grepped to show the claim cites a rule the repo states.

**Tautology notes.** T2: 08b proves the unmarked E is `none` and not absent; the view output must contain the E with
word `none`. T13: the ring of a mark comes from the mark's own key, checked against the id's kind.

**Today.** Red: TV and TW do not exist.

#### C-VTRACE-09 · Rings 1 and 2 roll up from checks that cite the id; the per-check word comes from the ring's own checker

Covers: E-VTRACE-03, E-VTRACE-04

**Predicate.** Ring 1: each check in `docs/qa/<slug>-checks.toml` cites a `requirement` (R) and an `element` (E). R's
members are the checks that cite R. A check's word comes from the ring 1 checker's own verdict for that check
(`qa_check.py --ring 1`, the same checker the gate row's status comes from), never from a verdict word on a
`results.json` line (those lines hold `status` `ran` or `blocked` only; the checker refuses a verdict word there). A
`blocked` check reads `other`. Ring 2: E's members are the picks (`mike-test.jsonl`, latest line per check id) of
checks that cite E; a pick reads `pass` when `answer` is `pass` and `finding` is absent or empty; `fail` when `answer`
is anything else; `fail` too when `finding` is `false_positive`. A check that cites an id the repo does not define is
`bad_input` (`unknown_target`) and joins no member set. An R with no check reads `none` (and `R_NO_CHECK` when it has a
`Pass/fail:` line and no exemption, C-VTRACE-25).

**Scope.** Writer's ring 1 and ring 2 marks.

**Min class.** E3 + E4 (the ring's own checker is the outside oracle).

**Violation.** A word read from a results line; a blocked check read as pass; a pick with a finding read as pass; a check
joined to an id it does not cite; a false positive read as pass; an unknown id joined silently.

**Check.** 09a: 2 checks on R-WID-03, checker says pass / fail: ring 1 `fail`; both pass: `pass`. 09b: a check whose
results line says `blocked`: member `other` → R reads `none` (when alone). 09c: picks `answer: pass` plus `finding:
false_positive`: ring 2 `fail`; `answer: pass`, no finding: `pass`; `answer: fail`: `fail`. 09d: a check citing `R-WID-99`:
`unknown_target`, no member. 09e (B_o): the ring's own checker exit for the same checks matches the writer's words:
checker exit 0 on all checks ⇔ every R with a check reads `pass`.

**B_f.** 09a..09e. Mutants: a verdict word read from the results line; blocked read as pass; finding ignored; checks joined
by the E to the R; the unknown id joined to a default R.

**B_o.** 09e: `qa_check.py --ring 1` and `--ring 2` run on the same scratch files (the existing checker is the
independent oracle).

**Tautology notes.** T10: expected words are written by hand per case; the check never asks TW what a check reads. T4: each
case first asserts the checker's own exit (a stub checker that always says pass would read `pass` for 09a's failing check,
so 09a runs the real checker).

**Today.** Red: TW does not exist.

### 2.3 The marks file

#### C-VTRACE-10 · A mark line has one exact shape; any other line is refused, never dropped

Covers: E-VTRACE-04

**Predicate.** M holds one JSON object per LF-ended line, UTF-8. Keys, exactly: `schema` (the string `truth-trace-mark/1`),
`ring` (the integer 0, 1, 2 or 3; a boolean, a string or a float refuses), `id` (a strict id of the kind the ring takes,
see C-VTRACE-08), `result` (one of `pass`, `fail`, `stale`, `none`), `from` (a non-empty string: a gate row id, or the packet id at
ring 3), `input_sha256` (64 lower-case hex characters), `commit` (40 lower-case hex characters), `at` (UTC time
`YYYY-MM-DDTHH:MM:SSZ`). One optional key: `grain`, only at ring 0, value `id` or `file`. Any other key, a repeated key,
a missing key, a wrong type, a non-object line, a blank line, a line with no LF at end of file and a line over 4096 bytes
is `bad_marks_line` with its 1-based line number. The reader lists it, takes no result from it, and goes on (the
view exits 1). The writer never appends such a line. A `grain: file` mark exists only for a claim whose result came
from files (C-VTRACE-17).

**Scope.** M, read by TV and by TW; written by TW.

**Min class.** E3.

**Violation.** A bad line accepted; a bad line that blanks the file; a bad line with no entry; the writer appending a line
outside the shape; `ring: true` read as 1; `grain` on a ring above 0.

**Check.** One case per fault, on an M that holds three good lines and one bad line at line 2: 10a extra key; 10b missing
`commit`; 10c `ring: "1"`; 10d `ring: true`; 10e `result: "green"`; 10f `input_sha256` of 63 characters; 10g `at` with an offset
(`+01:00`); 10h repeated key (`"id"` twice); 10i a blank line; 10j `grain` at ring 1; 10k a JSON array; 10l no LF at the end.
Each case asserts the entry `bad_marks_line` with the right number, the other lines still read, and (writer) the bytes of
M unchanged by the run or only extended with good lines.

**B_f.** 10a..10l. Mutants: unknown keys allowed; `bool` read as int; `at` not checked; repeated key last-wins; a blank
line skipped silently.

**B_o.** none (the shape is this design's own).

**Tautology notes.** T4: each case plants one fault in an otherwise good file and asserts the good lines still read, so a
reader that rejects the whole file fails. T2: a fixture with a bad line only (no good line) must give every id `none` and a
non-empty `bad_input`.

**Today.** Red: TV and TW do not exist.

#### C-VTRACE-11 · The marks file only grows, and the folder stays out of git

Covers: E-VTRACE-04

**Predicate.** For every writer run in every scenario (first run, an unchanged re-run, a run with a changed result, a run
that finds a fault, a run that refuses), the bytes of M before the run are a prefix of the bytes after it. A run appends
whole lines only, each LF-ended. If the existing file does not end with LF, the writer refuses (exit 1, finding
`no_final_lf`) and appends nothing; it never joins a new line onto an old partial one. No code path opens M in a mode that
truncates or rewrites it; the writer never deletes M. After the first writer run for a slug, `.truth/.gitignore` holds the
line `trace/` exactly once; its other lines stay in their order; a missing `.gitignore` is created holding `trace/`; a
second run adds nothing. `git check-ignore` reports `.truth/trace/<slug>/marks.jsonl` as ignored. Retention: no
line is ever pruned (open question 9, default).

**Scope.** TW.

**Min class.** E3 + E4 (git itself decides the ignore).

**Violation.** Old bytes changed, reordered or removed; a truncating open; a joined line; the ignore line missing, doubled
or placed with the other lines changed; a prune.

**Check.** 11a: run TW 3 times with a changed source between runs: after each, `before` is a byte prefix of `after`
(T-EXACT: compare `after[:len(before)] == before`). 11b: a run with a planted fault: bytes unchanged. 11c: M with its
last LF cut by hand: refusal `no_final_lf`, bytes unchanged. 11d: `.truth/.gitignore` holding `ledger.db` and `qa/`: after the
run holds `ledger.db`, `qa/`, `trace/` in that order; run again: byte-identical. 11e: no `.gitignore`: created with
`trace/`. 11f (B_o): `git check-ignore -q` exit 0 on the marks path; `git status --porcelain` lists no `.truth/trace` path.
11g: a static read: no call that opens M with `w`, `w+`, `r+` or `truncate`.

**B_f.** 11a..11g. Mutants: M rewritten whole each run (same final bytes, but a rewrite when the content differs by
order); an open with `w`; the ignore line appended twice; the existing ignore lines reordered; no ignore line.

**B_o.** 11f: git decides.

**Tautology notes.** T2: 11a needs a non-empty before. The prefix compare uses the saved bytes, not TW's own claim.
11g reads source text, a weak check by itself (grep can be dodged), so 11a through 11f stay the proof.

**Today.** Red: TW does not exist.

#### C-VTRACE-12 · The latest line per ring and id decides; position decides, not time

Covers: E-VTRACE-04, E-VTRACE-03

**Predicate.** For each `(ring, id)` the view takes the last good line of M in file order. The `at` field never orders
lines. A later `none` line overrides an earlier `pass`. A later `pass` overrides an earlier `fail`. Lines for the same id at
another ring stay apart. History (all lines, latest first) shows in the drill-down (C-VTRACE-46).

**Scope.** View's read of M.

**Min class.** E3.

**Violation.** The first line wins; the latest `at` wins; a `fail` sticks; rings mix.

**Check.** 12a: lines `[pass, fail]` for (0, C-WID-01): `fail`. 12b: `[fail, pass]`: `pass`. 12c: `[pass, none]`: `none`. 12d: the
later line carries an older `at` than the earlier: the later line still wins. 12e: (2, E-WID-01) `pass` and (3, E-WID-01) `fail`
keep their own words. Each asserts the whole JSON entry.

**B_f.** 12a..12e. Mutants: first wins; max `at` wins; any `fail` wins; ring ignored.

**B_o.** none.

**Tautology notes.** T2: every case holds at least two lines for one key (a single line passes any rule).

**Today.** Red: TV does not exist.

#### C-VTRACE-13 · A writer run on unchanged inputs appends nothing; a changed input appends exactly the lines it moved

Covers: E-VTRACE-04, E-VTRACE-10

**Predicate.** The writer builds the line it would write for each `(ring, id)` from the inputs now on disk. It appends a
line only when that line differs from the latest line for that key in any field except `at`; `from` also does not count
when `input_sha256` holds the same value. Run twice on unchanged
inputs and no new gate row, the second run appends 0 bytes and exits 0. When one test file's result flips, the gate runs
again and writes a new gate row; then exactly the claims that file backs (by the join, C-VTRACE-17) get one new line
each, its `from` naming that new row; every other claim gets none, unless the gate row's `input_hash` moved (any
input byte moved), in which case every ring 0 claim gets a line because its `input_sha256` moved. No line is written for a
key the writer has no source for (a ring 1 mark with no staging results; a ring 3 id with no packet).

**Scope.** TW, all rings.

**Min class.** E3.

**Violation.** A second run that appends; a changed input that appends too many or too few lines; a line for an id with
no source.

**Check.** 13a: run, run: bytes equal, exit 0, both. 13b: flip one test result with the code files unchanged (a
stub runner result differing in one test id), rerun the gate so it writes a new gate row, then run the writer: exactly the
backed claims get one line each, its `from` the new row's id. The test reads the new row from the ledger file; no file
time enters. 13c: edit one tracked source file
(the gate row's input hash moves, rerun the gate): one new line for each of the 9 claims. 13d: no staging results: zero ring 1
lines.

**B_f.** 13a..13d. Mutants: append every run; append only passes; append no line when only the hash moved.

**B_o.** The ledger's own `input_hash` for the gate row, read by the test from the ledger file.

**Tautology notes.** T2: 13a runs on a non-empty M (a first run that writes nothing would pass "no append").

**Today.** Red: TW does not exist.

#### C-VTRACE-14 · A hand-edited ring 0, 1 or 2 line fails the next writer run, and the finding names the line

Covers: E-VTRACE-04

**Predicate.** At each writer run TW checks every line of M at rings 0, 1 and 2 against the ledger: (a) `from` names a gate row of
this slug whose stage fits the ring (0: `codebase`, 1: `staging`, 2: `mike-test`), else finding `no_row`; (b) the line's
`input_sha256` equals that row's `input_hash`, else `hash_mismatch`; (c) at ring 0 the line's `commit` equals the `commit` in
that row's report, else `commit_mismatch`; (d) for the latest line of each key, when its `from` names the latest gate row of that
slug and stage (the row last in `ledger.jsonl` order, never decided by a file time), the line's `result` equals the result
TW recomputes now from that row's run, else `result_mismatch`. When a newer gate row exists, `from` names an older row and (d)
does not apply; the writer then appends a fresh line citing the newer row (C-VTRACE-13). At rings 0, 1 and 2, a recomputed `none` (the source
vanished) never counts as `result_mismatch`; the writer appends it as a fresh line (C-VTRACE-13, 16). TW prints one finding per fault as
`marks_line <n> <code> <id>`, covers every line (never only the first), exits 1, and appends nothing in that run. A
clean M passes with exit 0. After the fault is repaired by the owner of the file (the line removed by a new file, or a
new gate run), the next run exits 0 again. TW never "fixes" a faulty line.

**Scope.** TW, rings 0 to 2.

**Min class.** E4 (the ledger rows are written by the gate tools, not by the test).

**Violation.** A tampered line that passes; a finding without the line number; only the first fault printed; an append
in the same run; a clean M that fails.

**Check.** On a good M (from a real gate run in a scratch repo): 14a flip one hex character of `input_sha256` in one line:
exit 1, `marks_line <n> hash_mismatch`. 14b change `result` of a latest line from `fail` to `pass`, with no gate rerun so its `from` still names the latest gate row: `result_mismatch`.
14c change `from` to a row id of another slug: `no_row`. 14d change `from` to a `staging` row on a ring 0 line: `no_row`. 14e change `commit`: `commit_mismatch`.
14f plant faults on lines 2 and 5: both findings. 14g untouched M: exit 0.
14h on a good M at ring 0, and again at ring 2, remove the source a latest line cites so the recompute gives `none`, then run TW: exit 0, no
`result_mismatch`, and the writer's next run appends a fresh line for that id (C-VTRACE-13, 16). In each failing case assert the bytes
of M unchanged.

**B_f.** 14a..14h. Mutants: only hashes checked; only the first fault printed; findings with no line number; a
fault repaired by appending a fixed line; the stage not checked.

**B_o.** The ledger rows and `input_hash` come from the gate tools' real output.

**Tautology notes.** T5: the writer must not trust M for anything but the line under test; the expected `input_hash` is read
from the ledger file by the test, not from TW. T4: 14g exists so a writer that always exits 1 reads red.

**Today.** Red: TW does not exist.

#### C-VTRACE-15 · A ring 3 line checks against the sign-off packet, not the ledger

Covers: E-VTRACE-04, E-VTRACE-02

**Predicate.** A ring 3 line's `from` names a packet id (`P-<slug>-NN`), and its `input_sha256` equals the `sha256` of that packet's
`elements` entry for the line's id (ledger `signoff` rows hold no hash, so the ledger cannot vouch for it). TW's findings at ring 3:
`no_packet` (no packet with that id in this slug), `hash_mismatch` (hash differs from the entry's), `result_mismatch` (the latest
line's result differs from the C-VTRACE-04 rule when the entry's hash is still the hash of E now, where sign-off `yes` maps to result
`pass`, `no` to `fail`, `none` to `none`, and a changed block to `stale`). Same output form as that of C-VTRACE-14;
exit 1; nothing appended in that run.

**Scope.** TW, ring 3.

**Min class.** E3 + E4 (the design-docs skill's own verbs make the packet and rows).

**Violation.** A ring 3 line vouched by a ledger row; a mismatch that passes; a line naming a packet the slug lacks.

**Check.** 15a: good M after a signed fixture: exit 0. 15b: flip one hex of the ring 3 line's hash: `hash_mismatch`. 15c: `from` set to
a packet id that does not exist: `no_packet`. 15d: line says `pass` while one signer's row is `no` and the hash is current:
`result_mismatch`. 15e: a ring 3 line that names a ledger row id in `from`: `no_packet`.

**B_f.** 15b..15e. Mutants: ring 3 checked against the ledger; the hash not compared; the packet id ignored.

**B_o.** `design_check.py --signoff` exit agrees with the words in 15a and 15d.

**Tautology notes.** T10: the packet and rows come from the design-docs skill's verbs. T4: 15a keeps the clean pass.

**Today.** Red: TW does not exist.

#### C-VTRACE-16 · A missing, empty or unreadable marks file reads every id `none`, never green

Covers: E-VTRACE-04, E-VTRACE-03

**Predicate.** With no M for a slug, TV exits 0 and shows every id on rings 0 to 3 as `none`, with the gap `NO_RESULT` for each id that holds a left-leg
id (C-VTRACE-26). An empty M reads the same. An M that exists and cannot be read (permission, not a regular file) adds
`bad_input` code `marks_unreadable`, exits 1, and reads every id `none`. A symbolic link in place of M reads as unreadable. A fresh
clone (the folder is gitignored) is the first case. Nothing is written to M by TV in any of these.

**Scope.** TV, every feature.

**Min class.** E3.

**Violation.** A `pass` from no file; an exit 2 for a missing file; a missing file creating an empty M; an unreadable file read as empty with exit 0.

**Check.** 16a: no folder: exit 0, nine claims `none`, `NO_RESULT` 9 on ring 0, 6 on ring 1, 3 on ring 2 and 3 on ring 3 (the counts by the
fixture's id counts), no file created. 16b: empty file: same. 16c: M a directory: `marks_unreadable`, exit 1. 16d: M a symlink to a good file:
`marks_unreadable`. 16e: the same fixture with a good M beside it proves `none` is the word for absence and not for everything (a
view that always says `none` fails).

**B_f.** 16a..16e. Mutants: a missing file creates M; an unreadable file read as empty; a symlink followed.

**B_o.** none.

**Tautology notes.** T2 is the target: absence must read `none`, never pass. 16e blocks "always none".

**Today.** Red: TV does not exist.


### 2.4 Ring 0: from the test run to the claim

#### C-VTRACE-17 · A test joins a claim by the claims map, and a test named for the claim narrows it; a claim with no named test says so

Covers: E-VTRACE-04, E-VTRACE-05

**Predicate.** Ring 0's members for claim C are decided in this order, and by nothing else:
1. **Named.** A test id (a runner node id `<file>::<name>`) joins C when the digits run between `test_c_<area>_` and the
   next `_` (or the end of the name), with at most one lowercase letter right after the digits, equal C's number as a digit
   string and `<area>` equals C's area in lower case. `test_c_wid_07_x` joins `C-WID-07`; so does `test_c_wid_07a_x`, and
   `test_c_stage_11a_x` joins `C-STAGE-11`; `test_c_wid_7_x`, `test_c_wid_070_x` and `test_c_giz_07_x` do not join `C-WID-07`. A named test joins whatever file it sits in.
2. **Map.** When C has at least one named test, C's members are its named tests alone and its mark carries `grain: id`
   (or no `grain` key). When C has none, C's members are every test id in the files its claims-map entry lists under
   `tests`, and its mark carries `grain: file`, and the gap `C_NO_NAMED_TEST` fires for C (C-VTRACE-24).
3. A claim with no named test and no listed file has no member: it reads `none`, with the gap `C_NO_TEST`.
The result word is the C-VTRACE-06 roll-up over those members. The key `grain` appears on a ring 0 mark only for
`file`; a `grain: file` result shows in the view as coarse (the JSON field `grain` reads `file`). A test id named for a
claim id that no claims doc defines joins nothing and fires `TEST_NO_C` (C-VTRACE-24).

**Scope.** Every claim of every feature, ring 0 only.

**Min class.** E3.

**Violation.** A named test of another claim joined; `test_c_wid_7_` joined to C-WID-07; a claim read from files when it
has a named test; a claim with a named test and a `grain: file` mark; a `grain: file` mark missing on a files-only claim;
a claim with no test read `pass`.

**Check.** Fixture `acme-widget` (9 claims; 11 test ids over 4 files; claims C-WID-08 and C-WID-09 have no named test, one
lists a file and one lists none). Hand-written expected joins, each asserted whole: 17a every named id joins exactly its
claim. 17b `test_c_wid_7_x`, `test_c_wid_070_x`, `test_c_giz_07_x` join nothing. 17c C-WID-08 reads from every test id in its
listed file and its mark holds `grain: file`. 17d C-WID-09 (no test) reads `none`, no `grain`. 17e a claim that has one
named test in file A and an unnamed failing test in file A: reads from the named test only (`pass`), the unnamed test
joins nothing (see the loophole register). 17f a named test that sits in a file the claim does not list still joins.

**B_f.** `C-VTRACE-17.fixtures/` with the 17a..17f runner results and expected whole mark lines. Mutants: prefix match
without the digit boundary; area ignored; named test and map both used; `grain` never set; a claim with no member read `pass`.

**B_o.** The design's staging-qa counts (named tests cover 44 of 48 claims; C-STAGE-19, 20, 46, 47 fall back) re-counted by a
plain grep over a scratch copy of the plugin's own `staging-qa` feature and its handoff; the view's `grain: file` set equals that
set.

**Tautology notes.** T10: expected joins come from the test's own regex, written apart from the writer's. T2: 17c and 17d keep
a files-only claim in the fixture so a join that always uses names reads red.

**Today.** Red: TW does not exist.

#### C-VTRACE-18 · One red test file turns red only the claims it backs

Covers: E-VTRACE-04

**Predicate.** After a codebase run, for each claim C the ring 0 result depends only on C's own members (C-VTRACE-17).
When one test file goes red (one test id of it reads `fail` or `error`), exactly the claims that have a member in that
file read `fail`; every claim whose members all sit in other files keeps its word. A claim that has a named test in the
red file but also a named test in a green file reads `fail` (one fail is enough, C-VTRACE-06). The writer appends one
mark per claim whose line differs from its latest (C-VTRACE-13), so the claims in other files add no line.

**Scope.** Ring 0, any feature.

**Min class.** E3 + E4 (the real codebase gate runs the real runner on the scratch repo).

**Violation.** Every claim of the feature red because one file is red; a claim in a green file marked fail; a red file whose
claims stay `pass`; a claim in two files read from only one.

**Check.** On `acme-widget` with a real runner: 18a all green: 9 claims `pass`. 18b mutate one test body in file A so one test
fails (planted by editing the copy): the claims with a member in A read `fail` (hand-listed: C-WID-01, 02, 03), the other six read `pass`.
18c fix the file, run again: all `pass`. 18d the two-file claim: fail in either file reads `fail`.

**B_f.** The 18b copy and its expected whole JSON. Mutants: the whole feature red on any red; the red test joined to claims
by file name text; a fail ignored when another test of the claim passes.

**B_o.** The codebase gate's own judgement of the same run: red ids it names equal the failing test ids the writer joins
(the two lists compared by id).

**Tautology notes.** T4: 18a is the clean run. T10: expected claim lists come from the hand-written join of 17, never from
running TW twice. T-ONCE: one planted failure per case.

**Today.** Red: TW and the keep step do not exist.

#### C-VTRACE-19 · The codebase gate keeps the per-test statuses it already reads, bound to the run

Covers: E-VTRACE-04

**Predicate.** After each codebase gate run for slug S in which the runner's per-id result parsed, a file KF exists
under `.truth/trace/<S>/` (the folder the marks live in, so the same ignore rule covers it), holding as JSON: the schema
string `truth-trace-run/1`, the run's `commit`, the gate row's `id`, the gate row's `input_hash`, and for every test id the
runner reported its status word (`pass`, `fail`, `skip`, `error`). The set of ids in KF equals the set the runner reported;
no id is added, merged or dropped; the statuses equal the runner's. KF is written when the gate's verdict is red as well
as green. The step that keeps it adds `trace/` to `.truth/.gitignore` once if absent (the same rule as C-VTRACE-11) and
creates no other file. KF is replaced by the next run of the same slug (it holds one run; the marks hold history).
The temp file the gate reads is still removed after use, as before.

**Scope.** The codebase gate, every run that parses a result.

**Min class.** E3 + E4 (the real gate and a real runner in a scratch repo).

**Violation.** KF missing after a green run; KF missing after a red run; an id of the runner missing from KF; an id invented;
a status changed (skip read as pass); KF holding another run's commit; the temp file left behind; `trace/` missing from the
ignore file after the run; a KF written when the result did not parse.

**Check.** 19a: a real gate run, 11 test ids, 2 skip, 1 fail: KF holds 11 ids, statuses equal the runner's (compared by id, set
equality plus value equality), `commit` equals `git rev-parse HEAD`, `gate_row` equals the new row's id, `input_hash` equals
the row's. 19b: a green run: KF holds all `pass` and `skip` as the runner said. 19c: a run whose runner exits before writing
a result (RESULT_UNREADABLE): no KF is written and an older KF is not left claiming this run (the old KF is removed or still
names its own older commit; the test checks `commit` differs from the new run's). 19d: two runs: KF names the second.
19e: the temp result file path from the run no longer exists. 19f: `.truth/.gitignore` holds `trace/` once after two runs.

**B_f.** 19a..19f. Mutants: KF written from the verdict (red ids only); `skip` folded into `pass`; KF written before the
verdict and left on a failed run; KF holding the previous commit; temp file kept; ignore line added twice.

**B_o.** The runner's own result file, captured by the test through a runner wrapper it controls (the id and status sets
compared to KF).

**Tautology notes.** T5: the expected sets come from the wrapper's own record of what it sent, not from KF. T2: 19a includes a
fail and a skip so a KF of only passes reads red.

**Today.** Red: no step keeps the per-id object (`run_step` reads it and deletes the file).

#### C-VTRACE-20 · The keep step changes nothing the codebase gate says or does

Covers: E-VTRACE-04

**Predicate.** For the same repo state and the same runner behaviour, the codebase gate with the keep step and the gate at
BASE (the text from git at the commit named in the header, hash `fdd2ea46...` checked first) produce the same: exit code,
stdout, ledger row (every field except `at` and `id`), report keys and values, tokens, the red ids, and the clean/dirty
answer for the work tree. This holds for each of: a green run; a red run; RESULT_UNREADABLE; RUN_OF_OTHER_COMMIT;
ENV_ERROR; EMPTY_RESULT; ID_MISSING; ID_NOT_GREEN; UNMERGED_SHARD_RESULT. A failure to write KF (a read-only folder) leaves
every item above as it would have been and prints one line to the error stream; it adds no token to the report and no
failure to the verdict. The tree stays clean: no path the keep step writes shows in the gate's dirty check.

**Scope.** `codebase_gate.py` after the build. The gate's other files (`gate_phase.py`, `ledger.py`) stay as they are (C-VTRACE-48).

**Min class.** E3 + E4 (BASE text as an oracle).

**Violation.** A changed verdict, token, exit code or report key; a dirty-tree token caused by KF; a KF write failure that
fails or flips the gate; a new token.

**Check.** Run both gates on the nine scenarios above in separate scratch copies of one repo; compare the tuple. 20a the
nine tuples equal (T-EXACT on the whole tuple). 20b make the KF folder read-only: both tuples equal apart from one extra
error-stream line; no new token. 20c `git status --porcelain` after the run lists no new path outside `.truth/`.

**B_f.** The nine scenario copies and their BASE outputs saved before the build begins (the "golden" tuples). Mutants: the
step raises on a parse failure; the step adds a token; the step makes the tree dirty; the step changes the order of the
report keys.

**B_o.** The BASE gate, run from git text on the same repo.

**Tautology notes.** T5: the BASE gate must run from git text at BASE and hash-check first; a gate "compared to itself" is
no oracle. T-NOSKIP: a missing BASE text makes the case red, never a skip.

**Today.** Red: no step to compare (the claim passes only once the step exists and equals BASE).

#### C-VTRACE-21 · A result reads `stale` when the bytes it stood on have changed

Covers: E-VTRACE-03, E-VTRACE-04

**Predicate.** Every mark line records the hash it stood on (`input_sha256`). The view shows an id's latest `pass` or `fail`
as `stale` when that hash no longer equals the hash of the same inputs now on disk: at rings 0 to 2 the hash is the ledger's
own rule (sha256 of the newline-joined `<path> <sha256>` lines over the sorted unique `inputs` of the gate row named in
`from`, read from the files now); at ring 3 the hash is that of E's block now, by the design-docs skill's own block hash.
A `none` line stays `none`. A `stale` line reads `stale`. The word flips when one input byte changes and flips back when the
byte is restored (the hash is a function of bytes, never of time). The view writes nothing to compute it. A gate row whose
inputs list names a file that is gone reads `stale`. The `stale` word never reads as `pass` anywhere, and the rung's chip
draws amber (C-VTRACE-45), never green.

**Scope.** Rings 0 to 3.

**Min class.** E3 + E4 (the ledger's own `input_hash` is the oracle).

**Violation.** A pass on edited bytes; a stale that stays after the byte returns; a stale word computed from a clock; a stale
that blanks a fail into `none`; a missing input read as unchanged.

**Check.** 21a: after a green run, change one byte of a tracked input (one that the gate row lists): all nine claims `stale`.
21b: restore the byte: `pass`. 21c: change a file that the gate row does not list: still `pass`. 21d: delete a listed input:
`stale`. 21e: change the clock (touch the file, same bytes): still `pass` (T-EXACT on word). 21f: a `fail` line plus a changed
input: `stale`, and its drop stays (C-VTRACE-30).

**B_f.** 21a..21f. Mutants: mtime used; every id stale after any change in the repo; stale only for pass; a deleted input
skipped.

**B_o.** The ledger's `input_hash` recomputed by the test with its own few lines of hashing over the row's `inputs`.

**Tautology notes.** T5: the current hash comes from the test's own recomputation. 21c proves the rule has a reach (a view that
stales everything fails). 21e proves bytes, not time.

**Today.** Red: TV does not exist.

#### C-VTRACE-22 · A run that cannot be trusted writes no mark

Covers: E-VTRACE-04

**Predicate.** The codebase gate's refusal tokens (RESULT_UNREADABLE, RUN_OF_OTHER_COMMIT, ENV_ERROR, EMPTY_RESULT,
ID_MISSING, ID_NOT_GREEN, UNMERGED_SHARD_RESULT) mark a run whose per-id statuses do not describe the current commit's code or
do not exist. For a gate row that carries any of them, the writer appends no ring 0 line from that row (neither `pass`,
`fail` nor `none`) and prints `skipped <row id> <token>` (exit 0, default of open question 14). Marks from an earlier
trusted run stay as they were, and read `stale` when their inputs moved (C-VTRACE-21). A row with status green and no token
writes its lines as usual. The writer never makes a `pass` mark from a row whose `commit` differs from the working tree's
HEAD at write time.

**Scope.** TW, ring 0.

**Min class.** E3 + E4 (the gate produces the tokens).

**Violation.** A pass mark from an ENV_ERROR run; a `none` line that erases an earlier real `pass`; a mark from another
commit's run; a token row skipped silently (no `skipped` line); a green row refused.

**Check.** 22a: for each token, produce the row with the real gate and run TW: M's bytes unchanged, one `skipped` line, exit 0.
22b: a green row at HEAD: lines written. 22c: a green row, then a new commit, TW again before a new gate run: no new `pass`
(commit differs), one `skipped` line `commit`. 22d: an earlier good M, then a token row: the earlier lines still read (as
`stale` when inputs moved).

**B_f.** The seven token rows, each from a real gate failure planted in a copy. Mutants: a token row writes `none`; a token
row writes `fail`; the HEAD check dropped; the `skipped` line never printed.

**B_o.** The gate's own tokens, read from the row's report by the test.

**Tautology notes.** T4: 22b keeps the clean row so a writer that always skips reads red. T2: 22d proves the earlier marks
survive (a writer that wipes M on a token run reads red through the prefix rule of C-VTRACE-11).

**Today.** Red: TW does not exist.

### 2.5 Gaps: a hole with a fixed word, both directions

#### C-VTRACE-23 · Requirement, element and claim links: each gap word fires when the link breaks, and only then

Covers: E-VTRACE-05, E-VTRACE-01

**Predicate.** The gap list of a feature holds one entry per fault, `{word, id}`, with these words and definitions:
`R_NO_E`: an R whose `Elements:` line yields no valid E (the line is absent, empty, or every id on it fails C-VTRACE-03);
`E_NO_R`: an E that no R's valid edge cites; `R_NO_C`: an R that no claim's valid edge covers; `C_NO_R`: a claim whose `Covers:`
line yields no valid R. Each word fires for exactly the ids that match, never for another id; clean features give 0 for each.
The view also holds, per feature, `connected` counts: the number of C that sit under at least one R, of R that sit under at
least one E, of E that have an R above them. A single removed citation changes exactly one gap and one count.

**Scope.** Every feature with the layers it concerns.

**Min class.** E3.

**Violation.** A word missing for a broken link; a word fired on a sound link; a word fired for the wrong id; a count not
moving by exactly one; one id counted in two words for one fault.

**Check.** Each case plants one fault in a copy of the clean `acme-widget`: 23a delete C-WID-04's `Covers:` line: `C_NO_R` 1
(C-WID-04), `connected` C 9 to 8, every other word 0. 23b delete every `Covers:` that names R-WID-03: `R_NO_C` 1 (R-WID-03). 23c delete
R-WID-02's `Elements:` line: `R_NO_E` 1. 23d add `E-WID-04` that no R cites: `E_NO_R` 1. 23e clean copy: all four 0. 23f the other
direction: a `Covers:` line citing a real R (`R-WID-02`) and an unknown (`R-WID-99`): no `C_NO_R` (one valid edge), plus
`unknown_target` (C-VTRACE-03).

**B_f.** 23a..23f. Mutants: `R_NO_C` computed from E; `C_NO_R` fired when any citation is unknown; counts not
recomputed; both words fired for one fault.

**B_o.** The design's own pass lines for staging-qa (every R under an E, every C under an R: 33 and 48), counted by the test's
grep, equal the view's `connected` counts on the scratch copy of the plugin's own feature.

**Tautology notes.** T2: 23e must show four zeros AND non-zero id counts (T-COUNT). T-ONCE: one planted fault per case.

**Today.** Red: TV does not exist.

#### C-VTRACE-24 · Claim and test links: no test, no named test, a test with no claim

Covers: E-VTRACE-05

**Predicate.** `C_NO_TEST`: a claim whose claims-map entry is absent or lists no test file and that has no named test
(C-VTRACE-17). `C_NO_NAMED_TEST`: a claim with at least one listed test file and no named test; its mark carries `grain: file`.
`TEST_NO_C`: a test file in the handoff's test ids that no claim's map entry lists and in which no test name carries a claim
id of this feature, or a test id named `test_c_<area>_<NN>` for a claim the claims doc does not define. With no handoff file,
`TEST_NO_C` cannot be computed: it reads 0 and the JSON key `test_source` reads `map-only` (never `handoff`). The three words
never fire together for one claim: a claim with no test file and no named test gets `C_NO_TEST` only.

**Scope.** Features with a claims layer.

**Min class.** E3.

**Violation.** `C_NO_TEST` missing on a bare claim; `C_NO_NAMED_TEST` fired for a claim that has a named test;
`TEST_NO_C` missing for an orphan test file; a ghost claim name unreported; `test_source` reading `handoff` with no handoff.

**Check.** On `acme-widget`: 24a clean: `C_NO_TEST` 1 (C-WID-09), `C_NO_NAMED_TEST` 1 (C-WID-08), `TEST_NO_C` 0 (the fixture is built
with these two on purpose, hand-written). 24b remove a claim's tests from the map: that claim fires `C_NO_TEST` (+1), not
`C_NO_NAMED_TEST`. 24c add a test file nobody lists, with no named test, to the handoff: `TEST_NO_C` 1. 24d add `test_c_wid_88_x`
to a listed file: `TEST_NO_C` 1 (ghost claim). 24e no handoff file: `test_source` `map-only`. 24f the plugin's own `staging-qa`
copy: `C_NO_NAMED_TEST` is 4 (C-STAGE-19, 20, 46, 47), counted by grep.

**B_f.** 24a..24f. Mutants: `C_NO_TEST` also fired for a files-only claim; `TEST_NO_C` skipped; `C_NO_NAMED_TEST`
fired for every claim; the handoff read as a source of claims.

**B_o.** 24f, counts from the design's own table.

**Tautology notes.** T2: 24a holds one of each so a view that fires nothing, or everything, reads red.

**Today.** Red: TV does not exist.

#### C-VTRACE-25 · `R_NO_CHECK`: a requirement that states a pass or fail line must have a check or a reason

Covers: E-VTRACE-05

**Predicate.** An R whose block holds a line that starts exactly `Pass/fail:` fires `R_NO_CHECK` when the feature's QA checks
file (`docs/qa/<slug>-checks.toml`) holds no check that cites it under `requirement` and no entry for it in the `exempt`
list. An R with no `Pass/fail:` line never fires it. An R with a check, or an exemption (with a reason string), never fires
it. An exempt R reads `none` on ring 1 and draws no green (C-VTRACE-07). A feature with no checks file at all fires the word
for every R that holds a `Pass/fail:` line. An exemption for an unknown R, or a check citing an unknown R, is `bad_input`
(`unknown_target`). The word never fires for a check that names the R but sits in a feature of another slug.

**Scope.** Features with a spec layer.

**Min class.** E3.

**Violation.** Fired on an R with no `Pass/fail:`; missing on an R with a line and no check; fired on an exempt R; fired on
an R that has a check; a missing checks file reading as zero gaps.

**Check.** On a spec of six R with `Pass/fail:` on R-WID-01..04: 25a checks cover 01 and 02, exempt 03 with a reason: `R_NO_CHECK`
1 (R-WID-04). 25b delete the checks file: 4. 25c add a check for 04: 0. 25d an R with no `Pass/fail:` and no check:
not fired. 25e an exemption of `R-WID-99`: `unknown_target`.

**B_f.** 25a..25e. Mutants: fired on every R with no check; exemptions ignored; a missing file read as zero; fired without
a `Pass/fail:` line.

**B_o.** `qa_check.py --ring 1` on the same files reports the same R as unchecked (its own `R_NO_CHECK`-like finding; the
test compares sets).

**Tautology notes.** T2: 25a holds a covered R, an exempt R and an uncovered R, so a rule that fires on all or on none reads red.

**Today.** Red: TV does not exist.

#### C-VTRACE-26 · A missing layer reads as a hole with its own word, and the V still draws

Covers: E-VTRACE-05, E-VTRACE-10

**Predicate.** `NO_SPEC_LAYER` fires once for a feature that has at least one other layer and no spec file holding an R
header. `NO_CLAIMS_LAYER` fires once for a feature that has at least one other layer and no claims doc holding a C header.
`RING3_NO_IDS` fires once for a feature with a design doc and no sign-off packet. `NO_RESULT` fires for every id that has a
left-leg id and no mark line at its ring (a missing or empty marks file counts as no mark). A feature with no
design doc has zero ids on rings 2 and 3 (drawn as a hole, `0/0`) and no word of its own, because the set is closed. With no
spec layer the view exits 0 (unless `bad_input`), renders ring 0 with whatever claims exist, ring 1 as a hole, and every
claim reads `C_NO_R`. The view's own feature (design and claims, no spec) reads `NO_SPEC_LAYER` until a spec file lands. The
right leg of ring 3 has no demo source: each E's demo result reads `none` and the page names it `no demo phase yet`
(never a blank, never green).

**Scope.** Every feature, every run.

**Min class.** E3.

**Violation.** A layer word missing; a layer word fired for a present layer; a missing layer hiding the feature; a `Covers:`-
less claims doc drawn without `C_NO_R`; an exit 2 for a missing layer; a demo result drawn green or blank.

**Check.** A scratch repo with the seven shapes of the design's table: full; design+spec; design+claims; design only;
spec only; claims only; handoff only (names invented, one feature each): 26a words per feature exactly as hand-written: `NO_SPEC_LAYER`
on design+claims, design only, claims only, handoff only; `NO_CLAIMS_LAYER` on design+spec, design only, spec only, handoff only; the full
feature none; `RING3_NO_IDS` on every shape that has a design doc and no packet. 26b `acme-orb`: exit 0, ring 1 hole, claims on
ring 0, `C_NO_R` for each. 26c a scratch copy of this feature's own design and claims under their file stems, no spec:
`NO_SPEC_LAYER` 1. 26d add a spec file with one R header: the word is gone. 26e `NO_RESULT` count equals the id count when M is missing
(C-VTRACE-16). 26f the demo result of every E reads `none` with the note.

**B_f.** The seven shapes. Mutants: a missing layer hides the feature; the layer word fires for a layer with ids; `NO_RESULT`
fired for ids with marks; the exit 2 on a missing layer.

**B_o.** The design's own counts: five designs with `NO_SPEC_LAYER` of twelve; the test rebuilds the twelve-design table
(6 full, 1 design+spec, 2 design+claims, 3 design only) in a scratch repo and counts 5 and 4.

**Tautology notes.** T2: a repo of full features gives all zeros (26a's full feature) and a repo of empty shapes gives the
full counts, so neither a constant `0` nor a constant `1` passes.

**Today.** Red: TV does not exist.

#### C-VTRACE-27 · The summary line counts every gap and never reads `gaps: 0` over a hole

Covers: E-VTRACE-05

**Predicate.** Each feature's JSON holds the line `gaps: <n> (<WORD> <k>, ...)` where the parenthesis lists all twelve gap
words in the fixed order of section 0.1 (zero counts included), `<k>` is the number of entries in the gap list with that
word, and `<n>` is the sum of the `<k>`. The `<n>` equals the length of the gap list. The line exists for every feature, clean
ones included (`gaps: 0 (R_NO_E 0, ...)`). `<n>` is 0 only when the gap list is empty, which can hold only when every layer
word is absent and every id has a mark result of any word. The line is a string identical in the JSON and on the page
(C-VTRACE-45).

**Scope.** Every feature.

**Min class.** E3.

**Violation.** A wrong `<n>`; a word dropped from the list; a different order; `gaps: 0` for a feature with any layer word,
a bad citation (C-VTRACE-03) or an id with no mark; a line absent on a clean feature.

**Check.** 27a: the 23a..26 faults each yield one gap, and the line's `<n>` equals the planted count. 27b: the clean
variant of the fixture (every claim has a named test, a signed packet exists, every id marked): `gaps: 0 (…)` with twelve
zeros. 27c: the same variant, no M: `<n>` 21 (`NO_RESULT 21`). 27d: parse the
line with the test's own regex and compare each `<k>` to the list. 27e: no feature in the seven-shape repo reads `gaps: 0`
except one fully marked.

**B_f.** 27a..27e. Mutants: the sum counts distinct ids; a word missing from the parenthesis; zeros omitted; `<n>` fixed at 0
when the list holds only `NO_RESULT`.

**B_o.** none (this line is the design's own format).

**Tautology notes.** T2: 27b holds a real zero and 27c a real non-zero; a constant line cannot pass both.

**Today.** Red: TV does not exist.


### 2.6 Drops: a red at an outward ring lights the claims under it

#### C-VTRACE-28 · A fail at ring 1 or ring 2 puts a drop mark on the claims under the failed id, inward only

Covers: E-VTRACE-06

**Predicate.** The view carries a `drops` list. Each entry holds `{claim, from_ring, from_id}`. Two rules:
- A ring 1 latest result `fail` for R adds one drop entry for every claim whose valid edge covers R (`from_ring` 1,
  `from_id` R). R's ring 1 rung reads red. A claim covering two R's, one failed, carries one drop (from the failed R).
- A ring 2 latest result `fail` for E adds one drop entry for every claim that covers an R that cites E (`from_ring` 2,
  `from_id` E). When R reads ring 1 `pass` and an E it cites reads ring 2 `fail`, R's ring 1 entry carries the flag
  `false_positive` (the staging pass the owner failed). A claim under another R, or under an R that cites another E, gets no drop.
A drop goes inward only: no id on ring 1, 2 or 3 gains a drop from a red at ring 0, and no id gains one from a sibling. When the
failed id has no claim under it, the entry is `{claim: null, from_ring, from_id, word: "DROP_NO_CLAIM"}` and the page text
reads "write a claim". A drop never turns a claim's own result word; it sits beside it (a claim can read `pass` on ring 0 and carry a drop).

**Scope.** Every feature, every run.

**Min class.** E3.

**Violation.** A claim under a failed R with no drop; a drop on a claim of an unrelated R; a drop outward or sideways; a
claim with a drop drawn plain green; `DROP_NO_CLAIM` missing for a failed id with no claim, or fired when a claim exists; a
`false_positive` flag on an R that never passed; a drop that rewrites the claim's own word.

**Check.** Fixture `acme-widget` with edges R-WID-03 covered by C-WID-04 and C-WID-05; R-WID-04 covered by none (hand-listed).
28a: ring 1 `fail` on R-WID-03: drops on exactly C-WID-04 and C-WID-05 (`from_ring` 1). 28b: ring 1 `fail` on R-WID-04: one entry with
`DROP_NO_CLAIM`, no claim lit. 28c: ring 2 `fail` on E-WID-02 (cited by R-WID-03 and R-WID-05): drops on the claims covering those two R
and none elsewhere; both R's ring 1 entries read `false_positive` when they read `pass`. 28d: a ring 0 `fail`: no drop entry
anywhere. 28e: the claim's own word stays as marked.

**B_f.** 28a..28e, expected whole `drops` lists. Mutants: drop to every claim of the feature; drop to the siblings of the
failed R; `false_positive` always set; `DROP_NO_CLAIM` never fired; a ring 0 fail producing a drop.

**B_o.** `../symmetry/rings.md` and `v-fold.md` red-routing lines, read as text by the test (the drop is inward, never
sideways); and the staging design's E-STAGE-09 and E-STAGE-10 (a staging pass the owner fails files a false positive, red
drops inward), quoted by grep.

**Tautology notes.** T2: 28a keeps unrelated claims in the fixture so a "mark everything" view fails. T13: the claims under R
come from the test's hand-listed edges, never from the view's output.

**Today.** Red: TV does not exist.

#### C-VTRACE-29 · A fail or a no at ring 3 marks the element's own two rungs, then the claims below

Covers: E-VTRACE-06, E-VTRACE-02

**Predicate.** A ring 3 latest result `fail` (a stakeholder `no`) for E marks: the ring 2 rung of E and the ring 3 rung of E
with the words `back to the design revision loop` (a `drops` entry with `to: ["ring2","ring3"]` and `from_ring` 3), and then
every claim under every R that cites E gets the ring 2 style drop (C-VTRACE-28) with `from_ring` 3. A `stale` ring 3 line
adds no drop. A ring 3 `none` adds no drop. A ring 3 `fail` for an E that no R cites adds the two rung marks and
`DROP_NO_CLAIM`.

**Scope.** Ring 3, every feature with a packet.

**Min class.** E3.

**Violation.** A no that marks nothing; a no that marks only the claims; a no that marks E's neighbours; a stale read as a
no; the rung words missing.

**Check.** 29a: E-WID-02 signed `no`: its two rungs carry the words; the claims under R-WID-03 and R-WID-05 carry drops with
`from_ring` 3; E-WID-01 and E-WID-03 carry nothing. 29b: the same E after its text changed (stale): no drop. 29c: E with no R:
two rung marks plus `DROP_NO_CLAIM`. 29d: one signer `no`, another `yes`: the E reads `no` (C-VTRACE-04) and drops.

**B_f.** 29a..29d. Mutants: only the claims marked; only the rungs marked; stale treated as no; all E marked.

**B_o.** `v-fold.md`'s line "back to the design revision loop" for a ring 3 red, grepped by the test.

**Tautology notes.** T2: 29a keeps two E untouched so a "mark all E" view fails.

**Today.** Red: TV does not exist.

#### C-VTRACE-30 · A drop clears only when a newer ring 0 pass on changed bytes and a newer outward pass both exist

Covers: E-VTRACE-06

**Predicate.** A drop entry stays on its claim until both hold, each judged by the marks file only: (a) a ring 0 line `pass` for
that claim sits after (later in file order than) the outward `fail` line and its `input_sha256` differs from the one the outward
`fail` line recorded (the claim passed on changed bytes); and (b) the outward ring's latest line for `from_id` is a `pass`
that sits after that ring 0 line. Time, a flip of the failed line to `stale` (C-VTRACE-21), a ring 0 pass on the same bytes, a
ring 0 pass before the outward fail, and a restart of the view never clear it. When both hold the entry is gone and the view prints no
trace of it except the marks history. The outward ring running again with a `fail` keeps the drop (a new `fail` line later
than the ring 0 pass restores the entry).

**Scope.** Every drop.

**Min class.** E3.

**Violation.** A drop that clears with time; with a ring 0 pass on the same bytes; with only one of the two passes; a drop
that survives both passes; a drop that vanishes when the failed line goes stale.

**Check.** Marks written by hand-built lines (a test fixture; the writer is not under test here): 30a fail at ring 1, nothing
more: drop. 30b ring 0 `pass` on new hash, no new ring 1 line: drop. 30c ring 0 `pass` on the same hash, then ring 1 `pass`: drop
stays. 30d ring 0 `pass` on a new hash then ring 1 `pass`: cleared. 30e ring 1 `pass` first, ring 0 `pass` after it: drop stays
(the outward pass must come after). 30f cleared, then a new ring 1 `fail`: back. 30g the `fail` line goes stale: drop stays.

**B_f.** 30a..30g marks files with expected `drops`. Mutants: clear on any ring 0 pass; clear on the outward pass alone; clear
on same bytes; compare by `at` time; stale clears.

**B_o.** none (the clear rule is this design's own).

**Tautology notes.** T2: 30d is the only clear case so a view that never clears reads red at 30d, and a view that always
clears reads red at 30a, 30b, 30c, 30e, 30g.

**Today.** Red: TV does not exist.

### 2.7 Tasks: board fields and the join

#### C-VTRACE-31 · Board rows join by id and by `Feature`; a result never depends on the board

Covers: E-VTRACE-10, E-VTRACE-08

**Predicate.** The view joins a board row to an id when the row's `Feature` equals the slug and the id sits in the row's
placed ids (the expanded `Targets`, C-VTRACE-33). A row of another `Feature` marks none of this feature's ids even when its
`Targets` text names one. A row with an empty `Feature` marks nothing. Every result word, gap, drop and count in a feature's JSON
equals what the same run yields with an empty board list (T-ONCE: the board changes only the `tasks` fields).

**Scope.** Every feature, every run.

**Min class.** E3.

**Violation.** A row of another feature marking an id; a result word that moves with the board; a count that moves with the
board; a row joined by title.

**Check.** 31a: a row with `Feature: acme-gizmo` and `Targets: C-WID-01`: no task mark on `acme-widget`'s C-WID-01. 31b: the same
row with `Feature: acme-widget`: marked. 31c: the full JSON of `acme-widget` with a busy board equals the JSON with an empty board
after dropping the `tasks`-typed fields and `board_read_at` (T-EXACT on the rest). 31d: a row with no `Feature`: unmarked.

**B_f.** 31a..31d. Mutants: join by id only; join by title; board status folded into results; `Feature` compared by prefix.

**B_o.** none.

**Tautology notes.** T2: 31b proves the join works at all.

**Today.** Red: TV does not exist.

#### C-VTRACE-32 · The board tool gains `Ring` and `Targets`; both set, both read back, and no old field moves

Covers: E-VTRACE-07

**Predicate.** Through the stub board (BD): `set <key> Ring <0|1|2|3>` stores the value and a following list read returns it. `set <key>
Targets <text>` stores a valid text and a following list read returns it byte for byte. `Ring` accepts exactly the four values
`0`, `1`, `2`, `3` (a single select); any other value (`4`, `-1`, `x`, empty, `1.0`) is refused with a non-zero exit and nothing stored. After the two
fields exist, for every row that existed before, every field it had keeps its value (Key, Status, Step, Phase, Progress, Run id, Model, Last
heartbeat, Proof, Waits on, Tests, Feature): the list read before and after differ only by the two new fields, which read empty for
old rows. The board tool's old `Phase` values (including the word `rings`) never feed `Ring`.

**Scope.** The board tool, through BD.

**Min class.** E3.

**Violation.** A value not read back; `Ring 4` accepted; an old field changed; `Ring` filled from `Phase`; the 12 old fields reading
different.

**Check.** BD holds 48 rows (the design's count) with the old fields. 32a: set `Ring 1` on one row, list: `1` there, the other rows'
`Ring` empty. 32b: set `Targets C-WID-01..03` on it (valid per C-VTRACE-33): read back equal. 32c: `Ring 4`, `Ring x`: refused, list unchanged.
32d: compare the old-field values of all 48 rows before and after: equal. 32e: a row whose `Phase` is `rings` has an empty `Ring`.

**B_f.** The BD fixture, built from the board tool's own `show` output shape. Mutants: `Ring` free text; `Ring` default from `Phase`;
a set that rewrites other fields; no read-back.

**B_o.** none (the stub board stands in for the real one; this claim states the contract and does not touch the real board).

**Tautology notes.** T2: 32d compares 12 fields on 48 rows (T-COUNT). T5: the test reads the list, never the tool's reply to `set`.

**Today.** Red: the fields do not exist.

#### C-VTRACE-33 · `Targets` takes ids that exist, in one fixed grammar; anything else is refused whole

Covers: E-VTRACE-07

**Predicate.** The text grammar: a list of items separated by a comma (and optional single spaces after it); an item is a
strict id or a range `<id>..<id>`. A range has both ends of the same kind and the same area, the first not above the second
(by integer), and expands to the ids of that kind and area that the feature's files define between them, in order (a hole in
the numbers makes no entry). The write is refused whole (non-zero exit, nothing stored) when: an item is empty (`C-WID-01,,C-WID-02`); an
item fails the id pattern; a range spans two kinds (`C-WID-01..R-WID-05`) or two areas; a range is reversed; or an end of a
range or a single id does not exist: the tool prints `target not found <id>` for each missing id (all of them, not just the first).
A range row counts as one board row and one item (C-VTRACE-37). A previously valid id that later disappears from the repo
prints `target not found <id>` at the tool's next check, and the view drops the join for that id (C-VTRACE-31) and lists the
fault in `bad_input` (`unknown_target`, file `board`).

**Scope.** `Targets` writes and reads.

**Min class.** E3.

**Violation.** A bad text stored; a partial store; a missing id stored with only a note; the first missing id printed and the rest
hidden; a range that crosses kinds accepted; an id kept joined after it left the repo.

**Check.** 33a: `R-WID-99` : refused, `target not found R-WID-99`, list unchanged. 33b: `C-WID-01,C-WID-99,R-WID-99`: refused, both
missing ids printed. 33c: `C-WID-01..R-WID-05`: refused (kinds). 33d: `C-WID-05..C-WID-01`: refused (reversed). 33e: `C-WID-01..C-GIZ-03`:
refused (areas). 33f: `C-WID-01..C-WID-03` stored and expands to the three ids that exist; `C-WID-01 ,C-WID-02` (a space before the
comma) refused. 33g: store a valid id, then delete its header in the repo: the tool's check prints `target not found`; the view drops the
join and lists `unknown_target`.

**B_f.** 33a..33g. Mutants: unknown id stored with a note; first error only; range across kinds accepted; reversed range
accepted; deleted id still joined.

**B_o.** none.

**Tautology notes.** T2: 33f is the one good write among six bad ones so a tool that refuses everything reads red. T-ONCE:
one fault per write.

**Today.** Red: the validation step does not exist.

#### C-VTRACE-34 · `Ring` must agree with the kinds in `Targets`; a row without a place reads as a fixed word

Covers: E-VTRACE-07

**Predicate.** The kind-to-ring rule: a C id places on ring 0; an R id on ring 1; an E id on ring 2 or 3 (`Ring` picks which). A
row's ring set is the set of rings its targets place on; the row's `Ring` must equal the innermost (lowest) ring that set can
hold, and for E-only targets must be 2 or 3. Anything else reads `ring mismatch` (a refused write at `set`; a note at `check`).
Examples: `Targets` = C ids and R ids: `Ring` must be 0. `Targets` = R ids and E ids: 1. `Targets` = E ids only: 2 or 3. A row with
`Ring` and an empty `Targets` reads `ring-only`. A row with neither reads `unplaced`. A row with `Targets` and no `Ring` reads `ring mismatch`.
The view prints the word on the row, draws the row on its ring (ring-only rows on their rung with no id; unplaced rows in a separate
list), and joins ids as usual unless the row reads `ring mismatch` (it joins none, so a bad place never marks the wrong rung).

**Scope.** `Ring` and `Targets` pairs, every row.

**Min class.** E3.

**Violation.** A mismatch accepted; the innermost rule inverted; `ring-only` or `unplaced` missing or swapped; a row with
`ring mismatch` still marking ids; an `E` row accepted on ring 0 or 1.

**Check.** 34a: Targets `C-WID-01`, Ring 1: `ring mismatch`. 34b: `C-WID-01,R-WID-02`, Ring 0: accepted; Ring 1: `ring mismatch`. 34c: `R-WID-02,E-WID-01`,
Ring 1 accepted; Ring 2: `ring mismatch`. 34d: `E-WID-01`, Ring 2 and Ring 3 accepted; Ring 0 `ring mismatch`. 34e: Ring only: `ring-only`. 34f: neither:
`unplaced`. 34g: Targets and no Ring: `ring mismatch`. 34h: a mismatched row joins no id.

**B_f.** 34a..34h. Mutants: outermost wins; any ring accepted for E; `ring-only` and `unplaced` merged; a mismatched row
joins.

**B_o.** none.

**Tautology notes.** T2: 34b and 34c each hold an accepted and a refused pair so a rule that rejects every span reads red.

**Today.** Red: the validation step does not exist.


#### C-VTRACE-35 · STUCK and heartbeat come from the board as it stands; the view reads no clock and no transcript

Covers: E-VTRACE-08

**Predicate.** For each board row joined to an id (C-VTRACE-31) the view prints, copied from the row: `Step`, `Status`, `Last heartbeat`
(the text the board holds) and the age, which is `board_read_at` minus `Last heartbeat`, both taken from the board read (the list
carries its own `read_at`; the view copies it into `board_read_at`). A row whose `Status` equals `STUCK` draws the tag `stuck`
on every id it targets, and the feature's strip lists every stuck row before any other row (the rest by `Key`, ascending). A row
whose `Status` reads `running` with an old heartbeat draws no `stuck` tag: only the board's own word moves a row to STUCK. The view
never reads the system clock, a transcript or any file outside the repo, the marks, the ledger and the board list. When the list
carries no `read_at`, `board_read_at` is `null`, the age is not shown, and the page says `board read time unknown`. Run twice
at two different system times, the output bytes are equal.

**Scope.** Task marks, every feature.

**Min class.** E3 (a stub board; a faked system clock).

**Violation.** A `stuck` tag on a running row from age alone; a missing tag on a STUCK row; a stuck row not first; an age taken
from the system clock; a read of a transcript; output that moves with the date.

**Check.** 35a: BD holds one STUCK row targeting `R-WID-03` and one running row (heartbeat 10 hours old) targeting `R-WID-04`: tag on R-WID-03
only; strip order: the STUCK row first. 35b: no `read_at` in the list: `board_read_at: null`, no age. 35c: run the view with the system date
set to two different days (a shim the test controls, for example a changed `TZ` and a faked time function through the
environment): equal bytes. 35d: a grep over the view's imports (T-GREP, a weak check by itself): no `time`, `datetime` now-call
and no path under a transcript folder. 35e: with the heartbeat field empty, the tag still reads from `Status`.

**B_f.** 35a..35e. Mutants: stuck derived from age and a constant; the age from `now()`; the tag drawn for running rows; the
strip sorted by key only.

**B_o.** none (the board tool's own `check --apply` is the one mover to STUCK; the claim asserts the view never does).

**Tautology notes.** T4: 35c is the real check, 35d the cheap one; a clock read buried in a helper passes the grep and fails 35c.
T2: 35a holds both a stuck and a running-and-old row so "tag every old row" fails.

**Today.** Red: TV does not exist.

#### C-VTRACE-36 · Task marks use the board's five words; a failed id with no task reads `RED_NO_TASK`

Covers: E-VTRACE-08

**Predicate.** A task mark shows one of the board's five states and no other: `queued` (drawn as waiting; no heartbeat shown),
`running` (heartbeat shown), `blocked` (the row's `Waits on` text shown), `STUCK` (C-VTRACE-35), `done`. A `Status` outside the five is
`bad_input` (`bad_board_row`) and the row joins nothing. The view adds no state of its own (no `planned`, `late`, `idle`). An id whose latest
result is `fail` and that no row in `queued`, `running`, `blocked` or `STUCK` targets reads `RED_NO_TASK`, shown after the `stuck` tag in loudness (strip
order: stuck rows, then `RED_NO_TASK` ids, then the rest); a `done` row does not cover a red id. An id that reads `pass`, `stale` or `none`
never reads `RED_NO_TASK`. `RED_NO_TASK` is not a gap word: it sits in a separate list and the summary line does not count it.

**Scope.** Task marks, every feature.

**Min class.** E3.

**Violation.** A sixth state drawn; `queued` shown with a heartbeat; `blocked` with no `Waits on`; `RED_NO_TASK` missing for a
red id with no task, or fired for a red id that has a running row, or for a non-red id; the word counted in the gap summary.

**Check.** 36a: one row per status on five distinct ids, each shown by its word. 36b: a `Status: planned` row: `bad_board_row`, no
join. 36c: R-WID-03 `fail`, no row: `RED_NO_TASK`. 36d: the same with a `running` row: none. 36e: the same with only a `done` row:
`RED_NO_TASK`. 36f: C-WID-01 `pass`, no row: no word. 36g: the gap summary line's `<n>` unchanged by `RED_NO_TASK`.

**B_f.** 36a..36g. Mutants: a `planned` state; `done` counts as covered; any id without a row flagged; `RED_NO_TASK` in the gap
count.

**B_o.** none.

**Tautology notes.** T2: 36c and 36d are a pair on one id so the word is not constant. 36e pins the `done` default.

**Today.** Red: TV does not exist.

#### C-VTRACE-37 · No board row exists for a test, a claim or a requirement

Covers: E-VTRACE-09

**Predicate.** After a full cycle (a codebase gate run of a feature holding at least 1,000 test ids; the marks writer; the view), the count of
items on BD equals the count before, and BD's call log holds no create, add or delete call from any of the three. A board row whose
`Targets` is a range of 48 claims counts as one item and the view draws one task mark set on 48 ids from that single row. The
view's JSON holds no key whose value stands for a per-test row. The view and the writer never write the board at all (C-VTRACE-38, 39).

**Scope.** The three new tools and the keep step, any feature.

**Min class.** E3.

**Violation.** A row created per test, claim or requirement; an item count that moves; a range row counted as 48 items; a board
call from the view or writer.

**Check.** 37a: BD with 48 rows; run the cycle on a 1,000-test fixture (11 ids stand in for the count; the test uses a generated 1,000-id
result so T-COUNT holds): item count 48 before, 48 after; the call log holds zero non-read calls. 37b: a row with `Targets: C-WID-01..09` plus a
second row: items 2, id marks on nine ids from the one row. 37c: walk the JSON for any row-like object keyed by a test id: none.

**B_f.** 37a..37c. Mutants: a row per red test; a row per claim; a range row expanded into nine rows.

**B_o.** none.

**Tautology notes.** T2: 37a runs a real thousand-id result; a cycle on 11 ids would pass any per-test rule only by size.

**Today.** Red: TV and TW do not exist.

#### C-VTRACE-38 · The view reads the board only through one list call, and calls nothing else

Covers: E-VTRACE-10, E-VTRACE-08

**Predicate.** The board read is one machine-readable list returning rows with `Key`, `Ring`, `Targets`, `Step`, `Status`, `Last heartbeat`, `Feature`
(and `Waits on`, `Run id` when set) plus `read_at`. The list returns every item, across pages (a stub of 250 rows in pages of 100 returns 250).
The view calls no other board operation: not `set`, not `check`, not `tick`, not `dashboard`, no create, no delete (BD's call log shows only the list
call). Faults, each with its own result: a configured board that cannot be read or does not parse as the list shape: exit 2, nothing
written (C-VTRACE-41); no board configured: an empty list, `board_read_at: null`, a note `board: none`, exit 0; one row with a missing `Key`, a non-object row or a bad field: `bad_board_row`, exit 1, other rows used. A row's order does not matter.

**Scope.** The view's board read, with BD.

**Min class.** E3.

**Violation.** A second page missed; a write call; a bad list that blanks the rest; a missing board that fails the run; a bad row that
stops the read.

**Check.** 38a: 250 rows in 3 pages: all 250 reach the join (a task mark on an id from row 250). 38b: BD's call log after any run: one
list call per run, no other. 38c: an empty list: ids render, task marks empty, exit 0. 38d: the board source points at a file of garbage:
exit 2, no JSON written (the output folder holds the files it held before). 38e: no board configured: exit 0, `board: none`. 38f: row 3 missing `Key`: one `bad_board_row`, rows 1,2,4.. joined.

**B_f.** BD fixtures for 38a..38f. Mutants: first page only; a `set` after reading; garbage list read as empty; a bad row
aborts the read.

**B_o.** none.

**Tautology notes.** T4: 38c and 38e prove "no board" differs from "bad board": a view that treats both alike reads red on 38d.

**Today.** Red: the list call does not exist (the board tool today prints a table).

### 2.8 The view as a whole

#### C-VTRACE-39 · The view writes only its per-feature JSON files; nothing else in the world changes

Covers: E-VTRACE-10, E-VTRACE-06

**Predicate.** For any run of TV, whatever the exit code: the repo's files, the ledger, the marks file, every gate row, the board
(its call log) and every file outside the output folder equal their state before the run, byte for byte; the only files created or
changed are `<slug>.json` for each feature the run covered, under the output folder the caller named. A refusal (exit 2) changes nothing at all,
the output folder included. The view takes no lock, opens the marks file read-only, and creates no temp file outside the output folder.

**Scope.** TV, every run.

**Min class.** E3 + E4 (a before/after file-system snapshot).

**Violation.** A changed repo file; a marks line written; a ledger row; a board call other than the list; a file created outside
the output folder; a changed output on a refusal.

**Check.** 39a: snapshot (path, size, sha256, mode) of the whole scratch tree, the ledger folder and BD's log; run `view all`; diff: only the per-feature JSON paths
differ. 39b: same on a run with `bad_input` (exit 1): same. 39c: a run that refuses (unknown slug, exit 2): the snapshot is equal in full. 39d: a
read-only marks file (mode 0444): the run succeeds. 39e: a run with a marks file as the only non-readable file: no write.

**B_f.** 39a..39e. Mutants: the view creates M when missing; the view appends `trace/` to the ignore file; a lock file; a
temp file in the repo.

**B_o.** The operating system's own file listing and hashes, taken by the test before and after.

**Tautology notes.** T2: the snapshot covers at least the number of files the fixture holds (T-COUNT). T4: 39d and 39e prove the
view works with read-only inputs, so an accidental write would raise.

**Today.** Red: TV does not exist.

#### C-VTRACE-40 · The same inputs give the same bytes, in any file order, with any board row order

Covers: E-VTRACE-10

**Predicate.** Two runs of TV on the same inputs write byte-identical JSON. The bytes do not depend on: the order the files were created in the folder; the
order of rows in the board list; the order of lines in the claims map; the clock; the machine's time zone or locale; the path of the
repo or the output folder (no path appears in the JSON); the earlier content of the output folder. Keys sit in a fixed order, lists in a fixed
sort (C-VTRACE-01). The only time in the JSON is `board_read_at`, copied from the board read, and the `at` of marks. An empty board list changes only the task fields.

**Scope.** Every feature.

**Min class.** E3.

**Violation.** Any byte difference between two runs; a path or host name in the JSON; an order that follows the folder listing.

**Check.** 40a: run twice: equal bytes (T-EXACT; with a non-empty output the equality holds). 40b: copy the fixture into a folder created in the
reverse file order and with the board rows reversed, a different `TZ`, a different locale and a longer path: equal bytes. 40c: grep the
JSON for the scratch path and the host name: none. 40d: a seeded stale output folder (C-VTRACE-01): same bytes as a clean run.

**B_f.** 40a..40d. Mutants: a dict with set-order keys; timestamps of "now"; an absolute path in the JSON; unsorted board rows.

**B_o.** none.

**Tautology notes.** T2: 40a reads non-empty bytes with the expected feature ids (T-COUNT); two empty files would be equal.

**Today.** Red: TV does not exist.

#### C-VTRACE-41 · Bad input is listed and exits 1; a refusal exits 2; nothing is dropped quietly

Covers: E-VTRACE-10, E-VTRACE-01

**Predicate.** The `bad_input` list holds one entry per fault, each with `file`, `line` (1-based, or `null`), `code` and the text at fault. The codes
(closed): `unknown_target`, `wrong_kind`, `loose_id`, `duplicate_id`, `bad_marks_line`, `bad_map`, `bad_packet`, `marks_unreadable`,
`bad_board_row`, `bad_check`. A fault never removes a good item: ids, edges, marks and rows around it still render. The count of entries equals the
count of planted faults (one entry per fault, never two for one fault). Exit codes: 0 only with an empty list; 1 with any entry (all output
written); 2 for a refusal (an unknown slug, a missing repo folder, an unwritable output folder, an unreadable configured board) with nothing written
and one line on the error stream naming the cause. A usage error (no arguments, a flag the tool does not know) exits 2.

**Scope.** Every input; every run.

**Min class.** E3.

**Violation.** A fault swallowed; two entries for one fault; a fault that hides the items around it; exit 0 with an entry; exit 1 for a
refusal; a refusal that writes.

**Check.** 41a: one planted fault of each code (10 faults, in ten copies): one entry each, exit 1, the whole expected `bad_input` per copy. 41b: all ten
planted in one copy: ten entries; all good ids render. 41c: the clean fixture: empty list, exit 0. 41d: unknown slug, missing repo, unwritable output folder, unreadable board, no arguments, unknown flag: exit 2 each, the output folder unchanged. 41e: `bad_check` is a QA check line that
does not parse or lacks `requirement` or `element`.

**B_f.** The ten one-fault copies. Mutants: code `bad_check` swallowed; exit 0 with entries; first fault only; exit 1 on a refusal; the faulty file skipped
whole.

**B_o.** none.

**Tautology notes.** T2: 41c is the clean control; 41b proves the list is not just "the first".

**Today.** Red: TV does not exist.

#### C-VTRACE-42 · A feature is named by its file stems; features never read each other's files

Covers: E-VTRACE-01, E-VTRACE-10

**Predicate.** A feature exists when at least one of `<slug>-design.md`, `<slug>-spec.md`, `<slug>-claims.md`, `<slug>-claims-map.json`,
`<slug>-handoff.json` sits in the repo's design or specs folder; the slug is the stem with that exact suffix removed. `view all` writes one JSON per feature found.
`view <slug>` covers that feature alone. A feature whose slug is the front of another (`acme-widget` and `acme-widget-pro`) never reads the other's
files: `acme-widget-pro-design.md` belongs to `acme-widget-pro` only. The sign-off packets `<slug>-pNN.json` and the checks file `<slug>-checks.toml` follow
the same rule. A slug named but with no file: exit 2, nothing written (C-VTRACE-41). Every slug in `view all` appears in the list printed on stdout, one line each,
sorted.

**Scope.** Every repo.

**Min class.** E3.

**Violation.** A feature missing from `all`; two features' ids mixed; a suffix match that takes `acme-widget-pro-design.md` for `acme-widget`; a
feature created from a stray file.

**Check.** 42a: repo with `acme-widget`, `acme-widget-pro`, `acme-gizmo`: three JSON files; ids of each only its own. 42b: a design file only: one feature, with its gap words. 42c: a stray file `notes.md` in the specs
folder: no feature. 42d: `view acme-widget` alone: one JSON. 42e: `view acme-nothing`: exit 2. 42f: stdout lists the three slugs sorted.

**B_f.** 42a..42f. Mutants: prefix matching on the slug; a stray file creating a feature; `all` skipping design-only features.

**B_o.** The plugin's own twelve design docs, counted by a plain `ls` over a scratch copy (12 features with a design).

**Tautology notes.** T12: the prefix pair in 42a is the case a lazy `startswith` passes by luck on a one-feature repo.

**Today.** Red: TV does not exist.


### 2.9 The page

#### C-VTRACE-43 · The `TRACE` block is rewritten between its two markers only, with a backup first

Covers: E-VTRACE-11

**Predicate.** The page generator (PG) takes PAGE and the view's JSON files and writes the `TRACE` block between a fixed pair of
markers (the marker text is open question 11). After a render: (a) every byte of PAGE outside the two markers equals its byte
before, the `STATUS` block and every other tab included; (b) the block holds, for each feature in the JSON folder, that
feature's JSON, one entry per feature, sorted by slug; (c) a backup of PAGE as it stood sits on disk and is complete before PAGE
changes (a backup that cannot be written means PAGE stays as it was); (d) the render refuses (exit 2, PAGE unchanged, no backup
needed) when the start marker or the end marker is missing, appears twice, or the end marker comes before the start marker, and
when the render would change a byte outside the markers; (e) text a person typed inside the block vanishes at the next render
(nobody types into the block); (f) two renders from the same JSON write the same bytes; (g) a feature text that holds marker
text (an id title that reads like the end marker) never ends the block early: PAGE still holds exactly one pair of markers.

**Scope.** PG, every render with trace data.

**Min class.** E3 (a stub page).

**Violation.** A changed byte outside the block; a `STATUS` block touched; a backup written after the edit; a half-written PAGE
after a failed backup; a render that guesses between two markers; a marker injected through feature text.

**Check.** 43a: render onto PAGE with the `STATUS` block, three other tabs and the markers: the byte ranges outside the markers
equal (whole-slice equality, T-EXACT); the three tabs and `STATUS` read the same bytes. 43b: the backup holds the full old
bytes and its mtime is not later than PAGE's. 43c: the backup folder is read-only: exit 2, PAGE equal to before. 43d: no end
marker: exit 2, PAGE unchanged. 43e: two start markers: exit 2. 43f: end before start: exit 2. 43g: a hand edit inside the
block: gone after render, the rest equal. 43h: render twice: equal bytes. 43i: a feature whose id title holds the end marker
text: PAGE holds exactly one start and one end marker, and the outside slices equal.

**B_f.** 43a..43i. Mutants: a greedy pattern that eats the `STATUS` block; no backup; the backup written after the edit; a failed
backup that still writes; a first-marker-wins guess; no escape of marker text.

**B_o.** The test's own byte slicing of PAGE by its own known marker offsets, apart from PG's logic.

**Tautology notes.** T2: 43a asserts the outside slices are non-empty and include `STATUS` (T-COUNT). T4: 43g shows that the block
really is generated, so a generator that never writes the block fails 43b..43h too. T-ONCE: one planted marker fault per case.

**Today.** Red: PG has no `TRACE` block and the page has no "V" tab.

#### C-VTRACE-44 · With no trace data given, the page keeps its bytes

Covers: E-VTRACE-11

**Predicate.** When PG runs without the argument that names the trace JSON folder, PAGE is not written at all: the bytes, the
size and the mtime equal their values before, no backup file appears, no marker is added, and the run exits 0 with one line
`trace: skipped (no trace data)`. A page with no markers and no argument stays a page the generator handles as it did at BASE
(its `STATUS` output equals the output of the recorded BASE generator on the same inputs, byte for byte). With the argument
present and naming a folder that holds no JSON file: the block is written with zero features and the "V" tab reads
`no features` (a hole, never a green word). With the argument present and naming a folder that does not exist: exit 2, PAGE
unchanged.

**Scope.** PG, the three argument states (absent, empty folder, missing folder).

**Min class.** E3 + E4 (a recorded BASE page as an oracle).

**Violation.** Any change to PAGE on a run with no argument; a backup made for a run that writes nothing; a `STATUS` change from
the new code path; an empty folder that reads as a pass; a missing folder that exits 0.

**Check.** 44a: PAGE (with and without markers), no argument: snapshot (bytes, size, mtime) equal, no new file in the page folder,
one `skipped` line, exit 0. 44b: the recorded BASE output for the same `STATUS` inputs equals the new output. 44c: an empty
JSON folder: zero features, the text `no features`, no green token (C-VTRACE-07's walk). 44d: a missing folder: exit 2,
PAGE equal.

**B_f.** 44a..44d. Mutants: the block cleared when the argument is absent; a backup always made; a default folder guessed when
the argument is absent; an empty folder drawn as a full bar.

**B_o.** The recorded BASE page and BASE generator output, kept as fixture bytes in the test folder, written before the build.

**Tautology notes.** T4: 44c and 44d keep the empty and missing folders apart, so a generator that treats both as "absent" fails.
T6: the BASE output is a recording, never a re-run of the new code.

**Today.** Red: no argument exists. The BASE page output is the oracle for 44b.

#### C-VTRACE-45 · The page's top level: one row per feature, counts, the gap line, the stuck strip, and a fixed chip palette

Covers: E-VTRACE-11, E-VTRACE-05, E-VTRACE-08

**Predicate.** The "V" tab holds one row per feature in the `TRACE` block (so one for every feature the view covered, a feature with
no design doc included), sorted by slug. Each row shows: the slug; for each ring 0 to 3, the count `<ids with pass>/<ids>` and its
chips; the gap summary line, equal as a string to the JSON's (C-VTRACE-27); the stuck strip (stuck rows first, then
`RED_NO_TASK` ids, C-VTRACE-36); and the board read time (`board_read_at`, or `board read time unknown`). A rung with a gap draws as
an empty slot carrying its gap word, never a shade of green. A ring whose count reads `0/0` shows a hole word, never `pass`.
Chip table (closed):

| Result word | Chip class | Hue family |
|---|---|---|
| `pass` | `chip-pass` | green |
| `stale` | `chip-stale` | amber |
| `fail` | `chip-fail` | red |
| `none` | `chip-none` | grey |
| a gap (hole) | `slot-hole` | no fill, outline only |

Each chip carries its result word as text, so colour never carries the meaning alone. No hue of the green family appears on any
element whose result word is not `pass`. The page loads no script, style or image from another host (C-VTRACE-46).

**Scope.** The page's top level for every feature.

**Min class.** E3 (stub page, parsed with a plain HTML parser).

**Violation.** A row missing for a feature; a count that differs from the JSON; a gap line that differs from the JSON's; a stuck row
not first; a green hue on a `stale`, `fail`, `none` or hole element; a chip with no word; a feature with no design doc left out.

**Check.** 45a: render three features (`acme-widget`, `acme-orb` with no spec layer, `acme-gizmo` with claims and no design doc):
three rows, sorted; each row's counts equal the hand-written counts (3/6/9 for `acme-widget` on rungs 2, 1, 0; the T-COUNT
numbers). 45b: `acme-orb` shows a hole slot on ring 1 with `NO_SPEC_LAYER`. 45c: BD with one STUCK row: its row is first in the strip. 45d: the
gap line string on the page equals the JSON's. 45e: walk every element: the pair (class, word) matches the chip table; a green
hue (the test's own list: the class `chip-pass` and the hue family green) sits only where the word is `pass`. 45f: `board_read_at` absent:
`board read time unknown` on the page.

**B_f.** 45a..45f. Mutants: a feature with no design doc dropped; counts recomputed in the page from a different source; `stale`
drawn green; a hole drawn as `none` chip; a stuck row sorted by key.

**B_o.** The test's own HTML walk with the standard parser, and its own list of the five (class, word) pairs.

**Tautology notes.** T2: 45e checks the negative direction (no green off `pass`), not only that `pass` draws green. T-COUNT: three
rows, exact counts.

**Today.** Red: no "V" tab exists.

#### C-VTRACE-46 · The drill-downs read from the block alone: titles, parents and children, history, tasks, gaps; no outside data

Covers: E-VTRACE-11, E-VTRACE-04

**Predicate.** From the `TRACE` block's JSON alone (no other file, no request), the page draws: (a) per feature, the V at full size, each rung a
list of ids with the chip and the id's own title (the text after the `·` on its header line); (b) per id, its parents and
children in the tree (the edges of C-VTRACE-02), its result history from M with the latest line first (position order, see C-VTRACE-12),
its task rows (C-VTRACE-31) and its gaps. So the JSON holds titles, edges, history and rows (a JSON that omits
one of them while the page shows it means the page read something else). The page holds no `src`, `href`, stylesheet link,
import, `fetch` or XHR that names another host or a path outside the page; a saved copy of the page's bytes shows the same
text as the original.

**Scope.** The page, every feature and id.

**Min class.** E3 (stub page, parsed). The page's rendering in a real browser sits outside E3 (residual 2 in section 4).

**Violation.** An id with no title; a history in time order or oldest first; a parent or child that differs from the edges; a task row
missing for an id that holds one; a page that reads a file or a host at view time.

**Check.** 46a: each id of `acme-widget` shows its hand-written title. 46b: an id with 3 mark lines (`pass`, then `fail`, then
`none` in file order) shows `none`, `fail`, `pass`. 46c: one claim shows its R as parent and its test files as children, equal
to the hand-written edges. 46d: a claim with 1 task row shows the row's `Step` and `Status`. 46e: the page holds zero absolute URLs
and zero `fetch`/XHR calls (a plain scan: a weak check by itself, T-GREP); the page's other tabs stay as they were. 46f: the page
text with the JSON file deleted from disk after the render equals the text before (the page needs nothing outside itself).

**B_f.** 46a..46f. Mutants: history sorted by `at`; titles read from a side file; a `fetch` of the marks file; children read from the
claims map by the page.

**B_o.** The test's own parse of the page and its own list of the hand-written edges and titles.

**Tautology notes.** T4: 46b uses file order unlike clock order (the `at` fields run backwards in the fixture) so an `at` sort fails.
T-GREP: 46e alone proves little; 46f is the stronger check.

**Today.** Red: no "V" tab exists.

#### C-VTRACE-47 · Drafts and issues both join; the view calls no sub-issue endpoint

Covers: E-VTRACE-12

**Predicate.** A board item joins the same way whether it is a draft or an issue: BD serves each row with an item kind (`draft` or
`issue`; the key is open question 11), and the join (C-VTRACE-31), the task marks (C-VTRACE-35, 36) and the tag set depend only on
`Ring`, `Targets`, `Feature`, `Step`, `Status` and `Last heartbeat`, never on the kind. A row converted from draft to issue keeps its `Ring` and `Targets` and
still joins. The view's board calls (BD's log) are the one list call and nothing else; no call names a sub-issue, parent or hierarchy
operation. The tool never needs a parent or a child link to draw a tree: the tree comes from the repo's ids.

**Scope.** TV's board read, BD with both item kinds.

**Min class.** E3.

**Violation.** A row dropped for its kind; a different task mark for the same row as an issue; a call to a sub-issue, parent or
hierarchy operation; a tree drawn from board parents.

**Check.** 47a: BD with 2 draft rows and 2 issue rows with equal `Ring`, `Targets`, `Step`, `Status`, `Feature`: the four task marks
equal except the kind field. 47b: the same row as draft, then as issue: same marks. 47c: BD's call log holds exactly one call, the list. 47d: BD's
issue rows carry a `parent` key pointing at another row: the output does not change when the `parent` keys are removed.

**B_f.** 47a..47d. Mutants: drafts only; issues only; a children read through the parent key.

**B_o.** none (the hand-written equal pairs are the oracle).

**Tautology notes.** T2: 47d proves the `parent` key is never read, so a view that joins by parent differs.

**Today.** Red: the view does not exist.

### 2.10 Boundaries

#### C-VTRACE-48 · The build changes only what the design names

Covers: E-VTRACE-04, E-VTRACE-07, E-VTRACE-10

**Predicate.** Let BUILD be the build's tip commit named in the feature's handoff (later commits never count). BUILD resolves by the handoff's commit sha. Only when that sha's object does not exist in the repo and the environment variable `VTRACE_REQUIRE_SHA` stands unset (empty counts as unset) may it resolve by the handoff's `build_tree` (the `plugins/truth-loop` tree hash); with the sha present and `build_tree` named, `<sha>:plugins/truth-loop` must equal `build_tree`; in tree mode the BASE..BUILD diffs limit themselves to `plugins/truth-loop`. Over BASE..BUILD: (a) the
bytes of `ledger.py`, `gate_phase.py`, `spec_check.py`, `claims_check.py`, `qa_check.py` and `dashboard.py` equal the hashes pinned in this
doc's header; the trail phase's edge-format file (when present) equals its BASE bytes; (b) every changed or added path sits in
the allow list: `trace_view.py`, `trace_marks.py`, `codebase_gate.py`, the board tool, the page generator (when it sits in
the repo), this feature's own tests, handoff, claims map and docs; (c) the ledger written by a full run holds only the row kinds
it held at BASE (no new table, no new row kind); (d) no new link kind and no new pill word: the set of pill words the
dashboard draws equals its BASE set; (e) nothing under `.truth/` is tracked by git.

**Scope.** The build range, in a scratch clone of the repo.

**Min class.** E4 (git's own diff, the repo's own hashes).

**Violation.** A byte changed in a pinned script; a path outside the allow list; a new ledger row kind; a new pill word; a tracked file
under `.truth/`.

**Check.** 48a: the six hashes equal the pins. 48b: `git diff --name-only BASE..BUILD` is a subset of the allow list (T-COUNT: the
diff holds at least the two new scripts). 48c: run a full cycle on the fixture and list the row kinds in the ledger: equal to BASE's
list. 48d: the pill words of `dashboard.py`'s own output on a fixture equal the BASE words. 48e: `git ls-files .truth` is empty. 48f
(negative control in a copy): add one byte to `ledger.py`: 48a reads red.

**B_f.** 48a..48f with the 48f copy. Mutants: a new ledger table; an edit to `gate_phase.py`; a tracked marks file; a new pill.

**B_o.** `git` and the sha256 tool; the pins in the header of this doc.

**Tautology notes.** T4: 48f proves the check can fail. T-COUNT: 48b needs the two new scripts in the diff, so an empty build reads red.

**Today.** Red: BUILD does not exist. The pins hold at BASE.

#### C-VTRACE-49 · The plugin names no project, and a new area code gives the same shape

Covers: E-VTRACE-01, E-VTRACE-10

**Predicate.** (a) The plugin's own agnostic check, run on the plugin root after the build, exits 0 with no hit. (b) Rename-equivalence:
copy the fixture feature `acme-widget` with area code `WID` to area codes `GIZ` and `QRZ` (a code no other fixture holds; ids,
test names and files renamed together). The view's JSON for each copy equals the JSON of the `WID` original after the test replaces the
code in the original's text, byte for byte. (c) The new scripts hold no literal id with a concrete area code (no
`[ERC]-<LETTERS>-<digits>` text, comments included) and no absolute machine path (any path that starts at a home folder, a mounted volume or a drive letter);
the board's and the page's locations come from config or arguments.

**Scope.** `trace_view.py`, `trace_marks.py`, the keep step, the board changes.

**Min class.** E3 + E4 (the plugin's own check; the test's own rename).

**Violation.** A hit from the agnostic check; a JSON that changes shape under a new code; a literal area code or path in the new
files; an area list inside the tool.

**Check.** 49a: the agnostic check exits 0, hit count 0 (T-COUNT: the check ran over at least the two new scripts). 49b: the two
renamed copies equal the renamed original. 49c: a plain scan of the new files for the id pattern with a concrete area and for those path starts:
zero hits (a weak check by itself, T-GREP; 49b is the real one). 49d: a copy with a code of one letter or lowercase
(`E-w-01`): each id lands in `bad_input` (`loose_id`), no crash.

**B_f.** 49a..49d. Mutants: a tool that knows `WID`; a tool that reads only two-letter codes; a tool that folds case.

**B_o.** The plugin's agnostic check, read as a black box.

**Tautology notes.** T4: 49b uses a code (`QRZ`) that no fixture or doc holds, so a list of known codes fails. T-GREP: 49c is weak by
itself.

**Today.** Red: the new scripts do not exist. The agnostic check passes at BASE.

---

## 3. Superseded ids

None. The doc defines C-VTRACE-01 to C-VTRACE-49 and replaces no earlier claim. Proof, read from the work tree at BASE: no
file under `plugins/` or `docs/` holds the text `C-VTRACE`, and no file named `v-trace-claims*` exists (a plain grep and a
listing; both empty).

## 4. Loophole register

Each row names a cheap way to make a test read green and the claim that shuts it. Residuals follow.

| # | The loophole | What a lazy build or test does | Shut by |
|---|---|---|---|
| 1 | Prefix join | `test_c_wid_1` takes `test_c_wid_12`'s claim | C-VTRACE-17 (exact digit string) |
| 2 | The view writes the marks | A view that creates or fixes M passes any view test | C-VTRACE-39 (file snapshot), C-VTRACE-11 |
| 3 | Rewrite instead of append | The writer rebuilds M each run | C-VTRACE-11 (old bytes stay a prefix), C-VTRACE-13 |
| 4 | Green over nothing | An empty set, a zero count or a missing store reads green | C-VTRACE-07, C-VTRACE-16 |
| 5 | Skip counts as pass | A runner `skip` or `error` reads as pass | C-VTRACE-06 |
| 6 | First-fault-only check | The tamper check stops at the first bad line | C-VTRACE-14 (14f plants two faults) |
| 7 | Stale from a clock | `stale` reads mtime or age | C-VTRACE-21 (bytes, not time), C-VTRACE-35 |
| 8 | A hard-coded area | The tool knows `WID` or two letters | C-VTRACE-01, C-VTRACE-49 (a code no fixture holds) |
| 9 | The expected value comes from the tool | The test asks the view for the count it then asserts | tripwire T-OWN; every check names its hand-written count |
| 10 | One gap word covers both directions | `C_NO_R` fires but `R_NO_C` never does | C-VTRACE-23, C-VTRACE-24 (each word both ways) |
| 11 | `gaps: 0` over a hole | The summary skips a missing layer | C-VTRACE-27 |
| 12 | The drop leaks outward | A red at ring 1 reds ring 3 | C-VTRACE-28 (inward only) |
| 13 | The keep step changes the gate | The new step alters a verdict, a token or a row | C-VTRACE-20 (BASE text as an oracle) |
| 14 | An untrusted run writes a mark | ENV_ERROR or another commit's run marks green | C-VTRACE-22 |
| 15 | The page edit escapes its block | A greedy pattern eats `STATUS` | C-VTRACE-43 |
| 16 | The absent argument rewrites the page | No data given, the page still changes | C-VTRACE-44 |
| 17 | The page reads outside itself | A `fetch` of the marks file at view time | C-VTRACE-46 (46f deletes the JSON after render) |
| 18 | A per-test row on the board | A row per red test | C-VTRACE-37 |
| 19 | The board decides the result | A done task turns an id green | C-VTRACE-31 (result independent of board), C-VTRACE-36 |
| 20 | A lone `in` check | `"pass" in output` passes any line | tripwire T-EXACT |
| 21 | The test never ran the thing | A skipped or retried case reads green | tripwire T-NOSKIP |
| 22 | A pinned file moved quietly | A build edits `ledger.py` or `dashboard.py` | C-VTRACE-48 |

**Residuals (what these claims do not prove).**

1. A real board (GitHub's own API) is never called; BD stands in. The list call's shape holds only as far as BD's (open question 11).
2. The page renders in a real browser nowhere here; the checks parse the page text. A broken style or script reads as green on
   these claims.
3. The per-id keep step is proven on a runner the test builds; a different runner's result shape needs its own fixture.
4. The design's GitHub limits (50,000 items; sub-issues need real issues) stay unverified, as the design says. Nothing here depends on them.
5. The demo phase has no result yet; ring 3's right leg reads `none` (C-VTRACE-04) until it exists.
6. A builder who reads a fixture's names (`acme-widget`) can still special-case it; C-VTRACE-49's unseen area code narrows that and cannot close it.

## 5. Out of scope

Copied from the design's non-goals:

- No per-test or per-claim board rows (E-VTRACE-09).
- No edit to `ledger.py`, `gate_phase.py`, `spec_check.py`, `claims_check.py`, `dashboard.py` or the trail phase's edge format. New code stands beside them:
  `trace_view.py` (read only), `trace_marks.py` (the marks writer), a keep-per-id step in the codebase phase (the one small change,
  E-VTRACE-04), two fields in the board tool. Each arrives through claims, tests, review and handoff.
- No new link kind, no new ledger table, no new pill. The pills keep their meaning (`verified` and `validated`); the view's marks come from the marks file, not the pills.
- No write from the view to the board, the ledger or any artifact.
- No Demo phase here. Ring 3's right leg stays a gap until the Demo slice lands, and the view says so.
- No project names, people, accounts or host paths in the plugin. The board tool's location and the page's location live in config, not in this design's code.
- No judgement of what a task should target. A person or a task's author sets `Targets`; the tool only checks that each id exists.

Also out of scope here: the trail phase's own edge format (this doc reads it when present), and the design-docs skill's own sign-off flow.

## 6. Open questions

**Design questions 1 to 10.** The owner signed all ten defaults on 2026-12-01 (design header). These claims adopt each by its number.

| # | Adopted default (design, signed) | Claims that rest on it |
|---|---|---|
| 1 | The spec id on top (E, then R, C under it); tasks hang on ids | C-VTRACE-01, 02, 31 |
| 2 | A "V" tab in the pipeline page | C-VTRACE-43 to 46 |
| 3 | Keep the draft items and add `Ring` and `Targets` | C-VTRACE-32, 47 |
| 4 | One gitignored marks file per feature, written by the marks writer | C-VTRACE-10 to 16 |
| 5 | A feature with no spec layer shows `NO_SPEC_LAYER` and keeps its claims | C-VTRACE-26 |
| 6 | Ring 3 cites E ids; no `S-` id | C-VTRACE-04, 05, 15 |
| 7 | The claims map decides; a named test refines; a claim with no named test keeps `grain: file` | C-VTRACE-17, 24 |
| 8 | The board tool's own stuck limits; no page-level clock | C-VTRACE-35 |
| 9 | Keep every mark line; no prune | C-VTRACE-11, 12 |
| 10 | `Ring` must agree with the id kinds in `Targets`; a row spanning two rings sets the innermost | C-VTRACE-34 |

**New questions (11 to 15).** Questions 11 and 13 carry the **owner's signature (2026-12-03)**. Questions 12, 14 and 15 stay a **Default, not signed by the owner**.
A claim built on one of those holds only as far as the owner confirms it.

**11. Names and shapes the design leaves open** (C-VTRACE-38, 41, 43, 47, 48; and where `Targets` meets an unknown id, C-VTRACE-33).
Signed by the owner 2026-12-03 (refuse at set): the claims fix effects, never command lines; exit codes are 0 clean, 1 findings or bad input, 2 refusal;
the board list is one JSON object `{"read_at": <text or null>, "items": [ {Key, kind, Ring, Targets, Step, Status, "Last heartbeat",
Feature, "Waits on", "Run id"} ]}` served in pages of at most 100; the page markers are one invented pair of comment lines; BUILD is the
tip named in the handoff; and `set` of a `Targets` value with an id that does not exist is refused whole (`target not found <id>`), with a
later-vanished id read as a note at the next check and dropped from the join.
- Option B: follow the design's words only (store the value, read a PROTOCOL note, drop the join). Trade-off: closer to the design, but a typo sits in
  the board until the next check.
- Option C: both (refuse at `set`, note at check). Trade-off: the most protection, one more path to test (this is the default's behavior for a vanished id).

**12. What `from` and `input_sha256` hold at rings 1 and 2.** Default, not signed by the owner: `from` is the id of the `staging` or
`mike-test` gate row, and `input_sha256` is that row's `input_hash` (C-VTRACE-14 checks them against the ledger).
- Option B: `from` is the results file's path and `input_sha256` is that file's own hash. Trade-off: the mark names the real source, but the file sits outside the ledger,
  so the ledger cannot confirm it.
- Option C: both fields, row and file. Trade-off: the strongest tamper check, a longer mark line, and a change to the line shape the design shows.

**13. Who writes the `TRACE` block** (C-VTRACE-43, 44). Signed by the owner 2026-12-03 (page generator): the page generator that already rewrites the page's `STATUS` block
does it; it sits outside the plugin, and `dashboard.py` stays untouched (a design non-goal). The claims drive it through a stub page.
- Option B: a new plugin script writes the block. Trade-off: the plugin owns the test seam, and the page gains a second writer.
- Option C: the view writes the block itself. Trade-off: one tool less, but it breaks the read-only rule (E-VTRACE-10).

**14. Rows from an untrusted run** (C-VTRACE-22). Default, not signed by the owner: the writer skips the row, prints `skipped <row id> <token>`,
exits 0, and the earlier marks stand (read as `stale` when their inputs move). The view alone computes `stale`, from hashes and never a clock.
- Option B: exit 1 on a skipped row. Trade-off: a loud signal, but one ENV_ERROR run would fail every later writer call until fixed.
- Option C: write a `none` line. Trade-off: the view reads the untrusted run at once, but it erases a good earlier `pass`.

**15. Which word wins when finer results disagree** (C-VTRACE-06). Default, not signed by the owner: `fail` over `stale` over `none` over `pass`.
- Option B: `stale` over `fail`. Trade-off: a fail on changed bytes hides until a rerun, so the drop (C-VTRACE-28) waits.
- Option C: show both words on the id. Trade-off: no hidden fact, but a two-word chip breaks the closed chip table (C-VTRACE-45).
