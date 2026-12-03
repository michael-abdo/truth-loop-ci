# Trail phase — invariant claims

> source: ../design/trail-design.md sha256:b4692a760fdd97f2e9a11e55c6f5f514104a978f88b744ddf14cd65cad1b3d39
> source: ../../skills/truth-telling/references/TRUTH-TELLING-DESIGN.md sha256:7b77eef2d8a768f636027a2ac8467ae8ec55a081001638f1c82b9470f78b5196
> source: ../../skills/pipeline/scripts/gate_phase.py sha256:e086657ba8f0ec78153c706715bc7a3ab794de751f147f034a84113bb5e353d0
> source: ../../skills/pipeline/scripts/dashboard.py sha256:d60e1111bf867396cdb1573b0416c284feb5777e3d84a000be76f4db897e93e9
> source: ../../skills/pipeline/scripts/truth_gate.py sha256:7e644d323346693bbe2cef88fa6a6f4edf72056f6d8bf3095da6a3ea9ec6578b
> source: ../../skills/truth-telling/scripts/claims_check.py sha256:e660de6d462a9e0909115b7cc8baa6c20485e51f54e6ed3714ed2aa73a29861b
> source: ../../skills/truth-telling/scripts/write_handoff.py sha256:37ecca80bd84c5973dd12c182cedb0230bd07e31c8e81ceae42662a88ffa5035

**Written against.** Design revision 4 (`../design/trail-design.md`), elements E-TRAIL-01 to E-TRAIL-08, open
questions 1 to 8 with their defaults. The design wins over this doc. A gap the design leaves open lands in section 5
as a question with a default, never as a silent choice.

**Change request.** One new script, `skills/pipeline/scripts/trail_gate.py` (verbs `derive` and `drive`). One
optional flag, `spec_check.py --edges`. One opt-in flag, `ledger.py pills --with-trail`. One optional workflow arg,
`trail`, in `pipeline.workflow.js`. Nothing else changes: the five pinned scripts above keep every byte (C-TRAIL-31).

**Revision 2026-12-03 (claims role).** `codebase_gate.py` (CG) left the pinned set, which fell from six scripts to five.
Reason: the newer V-trace design governs. `v-trace-claims.md` lists `codebase_gate.py` under "Under change (named,
never pinned)", and build commit `3f62d66` ("codebase gate keep step", C-VTRACE-19 and C-VTRACE-20, merged in
`02cd6c9`) changed it on purpose. The C-VTRACE-19 and C-VTRACE-20 tests guard its new behavior. This counts as a
claims revision with a stated reason, never as a header pin moved to fit an edited script. The other five pins
stay exactly as they stood, at the same BASE.

**Under change (named, never pinned).** These three files change with the build, so a pin would drift. A claim that
compares against "today" takes the base text from git (0.1, X0) and checks it against this table first.

| File (in `skills/pipeline/scripts/`) | Newlines at BASE | sha256 at BASE |
|---|---|---|
| `ledger.py` | 265 | `d5dee7bd2832221545b7805d89aa8faafca46e6cc5607605e9ce5f28426ab985` |
| `spec_check.py` | 418 | `4b82c10a02747db79b25c4b7500b5e138a11533db7afc0623ca8618d4c4fb25c` |
| `pipeline.workflow.js` | 666 | `cd917154f200541f6ab79be9d401428d372422aeb2348d712df4b8800d3d6bea` |

**Today (BASE = `5eceed963283ab013685967bc4f7703ccdda25ac`).**

- No `trail_gate.py` exists. No trail gate row can come from the pipeline.
- `spec_check.py --edges` exits 2 with empty stdout; stderr holds the usage line and
  `spec_check.py: unrecognized argument: --edges`.
- `ledger.py pills --with-trail` and `ledger.py pills --set-trail traced` both exit 2 (argparse rejects an unknown flag).
- `pipeline.workflow.js` checks no top-level arg name, so a `trail` arg passes unseen: no throw, no agent, no entry.
  `meta.phases` holds eleven entries.
- `ledger.py link` stores any pin text. `ledger.py orphans` walks the link table and answers `unknown` with exit 0
  when the table holds no link.
- `dashboard.py` already lists the stage name `trail`; its chip reads the stage row (design E-TRAIL-08).

**Paths and names.** Every path sits under the plugin root unless it starts with `@`. `@REPO@` = the scratch repo
(0.5). `@OUT@` = a second fresh temp folder outside `@REPO@`. Invented names only: project `acme`, slugs `widget`
and `gadget`, ids `E-ACME-NN`, `R-ACME-NN`, `C-ACME-NN`.

**Claims map.** From the plugin root (test file names: section 7):

```
python3 -I skills/truth-telling/scripts/claims_check.py --root . --claims docs/specs/trail-claims.md \
  --tests skills/pipeline/scripts/test_trail_report.py --tests skills/pipeline/scripts/test_trail_row.py \
  --tests skills/pipeline/scripts/test_trail_pins.py --tests skills/pipeline/scripts/test_trail_spec_edges.py \
  --tests skills/pipeline/scripts/test_trail_ledger_pill.py --tests skills/pipeline/scripts/test_trail_workflow.py \
  --fixtures fixtures/known-bad-trail --id-pattern 'C-TRAIL-[0-9]+' --map-out docs/specs/trail-claims-map.json
```

**Doctrine.** `TRUTH-TELLING-DESIGN.md`: The Loop, section 2 (evidence classes E0 to E4, tautology lens T1 to T16),
rules R1 to R18, the loophole register of section 4, section 7. Rule and lens names below (R6, T2) point there.

**Superseded ids.** Section 2 lists each locked id this change touches, with its carrier claim here. The test author
retires them (R-TRUTH-14), never the builder.

---

## 0 · Shared definitions

### 0.1 Words

| Word | Meaning |
|---|---|
| BASE | Commit `5eceed963283ab013685967bc4f7703ccdda25ac`. |
| TR | `skills/pipeline/scripts/trail_gate.py` (new; BASE holds no such file). |
| GP · LG · SC · PW | `gate_phase.py` · `ledger.py` · `spec_check.py` · `pipeline.workflow.js`, all in `skills/pipeline/scripts/`. |
| CG · TG · DB | `codebase_gate.py` · `truth_gate.py` · `dashboard.py`, same folder. |
| CC · WH | `claims_check.py` · `write_handoff.py` in `skills/truth-telling/scripts/`. |
| X0 (LG0, SC0, PW0) | The BASE text of X. The test runs `git rev-parse --show-prefix` in the plugin root to get `<prefix>`, then writes `git show BASE:<prefix>skills/pipeline/scripts/<name>` into one fresh temp folder outside the working tree, and asserts the sha256 and the newline count of the table above. A failed `git show`, a wrong digest or a wrong count reads red, never a skip. |
| kinds | `element`, `requirement`, `claim`, `test`, `commit`, ranks 0 to 4 (LG `TRAIL_KINDS`). |
| node | The text `<kind>:<id>`. A test node's id = the repo-relative path of the test file. The commit node's id = 40 lowercase hex. |
| edge | An ordered pair of nodes whose kinds sit exactly one rank apart. JSON form: `{"from": "<kind>:<id>", "to": "<kind>:<id>"}`. |
| derived edge set | The edges TR computes in one run from the four artifacts of C-TRAIL-12. No ledger link row and no caller value ever adds or removes a member. |
| SEVEN | The stages `spec`, `spec-inspection`, `claim`, `test`, `review`, `handoff`, `codebase`, in that order. |
| latest row | Among the gate rows whose `slug` and `stage` equal the wanted ones exactly, the row with the highest row id. |
| green stage | Its latest row has status `pass`, its `inputs` parse as a non-broken list of `{path, sha256}`, and every listed path hashes to the recorded sha256 on disk now. |
| FIVE | The spec, every design doc passed with `--design`, the claims doc, the claims map and the handoff: the inputs of the trail row. |
| K13 | GP's thirteen answer keys: `ok`, `exit`, `slug`, `stage`, `mode`, `skipped`, `status`, `row_id`, `input_hash`, `inputs`, `checker`, `resume`, `report_bytes`. |
| ledger bytes | The bytes of `@REPO@/.truth/ledger.jsonl` and `@REPO@/.truth/ledger.db`, plus the sorted name list of `@REPO@/.truth/`. |
| row reader | The test's own reader: each line of `.truth/ledger.jsonl` through `json.loads`. A gate line has `op` = `gate`; a link line has `op` = `link`. The test never takes a row from TR's stdout, from `LG log` or from a relay's answer. |
| present | `'trail' in args` holds for the workflow args object (a `null` value still counts as present). |
| run | One subprocess `python3 -I <script> …` with a fresh empty cwd, a fresh HOME, an env of `PATH`, `HOME` and `LANG` only (plus the vars a check names), and a 60 s limit. A timeout reads red. |

### 0.2 Fixed words

One run ends in exactly one stage of this table. `token` = the present word with the lowest rank.

| Rank | Word | Exit | Stage | Holds when |
|---|---|---|---|---|
| 0 | `TRAIL_OK` | 0 | iv | No finding at all. |
| 1 | `UPSTREAM_NOT_GREEN` | 1 | i | At least one of SEVEN fails the green test. The run stops here. |
| 2 | `EDGE_SOURCE_UNREADABLE` | 1 | ii | SEVEN read green and one edge source fails to read. The run stops here. |
| 3 | `PIN_MALFORMED` | 1 | iv | A pin with the prefix `trail/1:` whose tail fails `[0-9a-f]{64}`. |
| 4 | `PIN_UPSTREAM_MISSING` | 1 | iv | The downstream stage's latest passed row records no input for the edge's upstream file. |
| 5 | `PIN_STALE` | 1 | iv | The recorded sha256 differs from the upstream file's sha256 now. |
| 6 | `LINK_HAND_WRITTEN` | 1 | iv | A link row of the slug whose pin lacks the prefix `trail/1:`. |
| 7 | `ORPHAN` | 1 | iv | A node lacks an edge on one side (C-TRAIL-21). |
| 8 | `TRAIL_EMPTY` | 1 | iii | Sources read fine and the element set holds no member. The run stops here. |

Stage order: (i) upstream, (ii) sources, (iii) empty element set, (iv) pins, table rows and the walk. Words of stage
iv may show together in one run. A stop in stage i, ii or iii shows only that stage's word (question 11).

### 0.3 Calls

```
python3 -I TR derive --repo @REPO@ --slug S --spec P [--design P]... --claims P --map P --handoff P
python3 -I TR drive  --repo @REPO@ --slug S --spec P [--design P]... --claims P --map P --handoff P [--model M]
```

- `--repo` = an absolute path of an existing folder. Each `P` = a repo-relative path: non-blank, no leading `/`, no
  `..` segment, no line break. `S` matches `[A-Za-z0-9][A-Za-z0-9._-]*`. `--design` repeats, zero or more times.
- The flag table stays closed. Any other flag, a second copy of a single-value flag, a missing required flag, a stray
  positional, an unknown verb or no verb counts as a bad call (C-TRAIL-03).
- `derive` prints one report (0.4) and writes nothing. `drive` wraps `derive` in one GP call and writes the ledger
  rows of C-TRAIL-05 and C-TRAIL-13.
- Flag names, the refusal tokens and the record field names below stand as defaults of question 13.

### 0.4 Report and finding records

`derive` prints exactly one JSON object and one newline on stdout, with exactly these eight keys:

| Key | Type | Value |
|---|---|---|
| `schema` | string | `truth-trail-report/1` |
| `token` | string | One word of 0.2: the lowest rank among the records of `detail`; `TRAIL_OK` when `detail` holds none. |
| `detail` | list | Finding records, sorted by rank, then by the order rule of the record's row below. |
| `nodes` | integer | The count of the node set (C-TRAIL-04), never a list (question 10). 0 on a stop in stage i, ii or iii. |
| `edges` | integer | The count of the derived edge set, never a list (question 10). 0 on a stop in stage i, ii or iii. |
| `orphans` | list | The `ORPHAN` records of `detail` without their `token` key, same order. |
| `elements` | object | `{element id: "traced" or "broken"}` for every element node; `{}` on a stop in stage i, ii or iii. |
| `commit` | string or null | The 40-hex commit of the latest passed codebase row; `null` on a stop in stage i or ii. |

Finding records (each a JSON object with exactly the keys shown; `[x]` marks a key that shows only when it applies):

| Word | Record keys | Values and order inside the word |
|---|---|---|
| `UPSTREAM_NOT_GREEN` | `token`, `stage`, `reason`, `[path]` | One record per red stage, in SEVEN order. `reason` = the first that holds of `no_row`, `fail_row`, `inputs_unreadable`, `input_missing`, `input_moved`. `path` = the first offending recorded path (list order) for the last two reasons. |
| `EDGE_SOURCE_UNREADABLE` | `token`, `source`, `[path]` | `source` = one of `spec_edges`, `map`, `handoff`, `codebase_report`, `commit_path`. `path` = the locked test path for `commit_path`. Records in that source order. |
| `PIN_MALFORMED` | `token`, `edge`, `pin`, `[row_id]` | `row_id` shows when the pin came from a link row of the table. Order: `edge.from`, then `edge.to`, byte order, then `row_id`. |
| `PIN_UPSTREAM_MISSING` | `token`, `edge`, `stage`, `path` | `stage` = the edge's downstream stage (C-TRAIL-17); `path` = the upstream file. Order: `edge.from`, `edge.to`. |
| `PIN_STALE` | `token`, `edge`, `pinned`, `now` | Two 64-hex values: the recorded one and the one read now. Order: `edge.from`, `edge.to`. |
| `LINK_HAND_WRITTEN` | `token`, `row_id`, `pin` | `pin` = the row's pin text as stored (`null` when the row holds none). Order: `row_id` ascending. |
| `ORPHAN` | `token`, `kind`, `id`, `missing`, `neighbour` | `missing` = `down` or `up`; `neighbour` = the kind name on the empty side. Order: kind rank, `id` byte order, `down` before `up`. |
| `TRAIL_EMPTY` | `token` | One record. |

A bad call prints one refusal object instead: `{"ok": false, "exit": 2, "phase": "derive" or "drive", "error":
"<token>: <detail>"}` with a token of `usage`, `bad_slug`, `bad_path`, `bad_repo` or `driver_void`, and exits 2.

### 0.5 Scratch repo WHOLE and its variants

`@REPO@` = a fresh temp folder: `git init -q -b main`, `user.name` `acme`, `user.email` `acme@example.invalid`.
One commit H holds every file below. `LG --repo @REPO@ init` runs after that commit, so `.truth/` stays untracked.

| Path | Content |
|---|---|
| `docs/design/widget-design.md` | Two element headers, `## E-ACME-01 · Frame` and `## E-ACME-02 · Lid`, one prose line under each. |
| `docs/specs/widget-spec.md` | Two requirement blocks in the form SC accepts (`spec-check-claims.md` fixes that form): R-ACME-01 cites E-ACME-01, R-ACME-02 cites E-ACME-02. |
| `docs/specs/widget-claims.md` | Two claims: C-ACME-01 with the line `Covers: R-ACME-01`, C-ACME-02 with `Covers: R-ACME-02`. |
| `docs/specs/widget-claims-map.json` | `{"claims": {"C-ACME-01": {"tests": ["tests/test_widget_a.py"], "covers": ["R-ACME-01"]}, "C-ACME-02": {"tests": ["tests/test_widget_b.py"], "covers": ["R-ACME-02"]}}}`. CC `--map-out` with `--spec` writes this shape; other keys may sit beside `claims`. |
| `tests/test_widget_a.py`, `tests/test_widget_b.py` | Two different byte strings. |
| `docs/specs/widget-handoff.json` | `{"test_files": [{"path": "tests/test_widget_a.py", "sha256": "<hex>"}, {"path": "tests/test_widget_b.py", "sha256": "<hex>"}]}`. WH writes this shape; other keys may sit beside `test_files`. |
| `notes/<stage>.txt` | One private input file per stage of SEVEN, any bytes. |

Standard call on WHOLE: `--slug widget --spec docs/specs/widget-spec.md --design docs/design/widget-design.md
--claims docs/specs/widget-claims.md --map docs/specs/widget-claims-map.json --handoff docs/specs/widget-handoff.json`.

Counts on WHOLE: 9 nodes (2 elements, 2 requirements, 2 claims, 2 tests, 1 commit) and 8 edges (2 per edge kind).

| Variant | Change against WHOLE | Nodes | Edges |
|---|---|---|---|
| THREE | Adds E-ACME-03, R-ACME-03, C-ACME-03 and `tests/test_widget_c.py` in the same pattern. | 13 | 12 |
| FAN | R-ACME-01 cites both E-ACME-01 and E-ACME-02; R-ACME-02 still cites E-ACME-02. | 9 | 9 |
| TWO-DOCS | `widget-design.md` defines only E-ACME-01; `docs/design/widget-extra.md` defines E-ACME-02; both go in with `--design`. FIVE then holds six files. | 9 | 8 |

### 0.6 GREEN7 and the fixture method

GREEN7 = seven fresh `pass` rows for the slug, one per stage of SEVEN, in SEVEN order, each written through GP with
`--force` (never through `LG gate`). Each call must answer exit 0, `status` `pass`, `skipped` false and a numeric
`row_id`; anything else reads red in the fixture itself.

| Stage | Inputs (`--input`, this order) | Checker |
|---|---|---|
| `spec` | spec, each design doc, `notes/spec.txt` | stub `ok` |
| `spec-inspection` | spec, each design doc, `notes/spec-inspection.txt` | GP's `--inspection` record with `--model`, `--independent-of`, `--status pass`, `--report-file`, `--expect-input-hash`, `--expect-input-stamp` |
| `claim` | spec, claims doc, `notes/claim.txt` | stub `ok` |
| `test` | spec, claims doc, map, each test file the map lists, `notes/test.txt` | stub `ok` |
| `review` | spec, claims doc, map, each test file the map lists, `notes/review.txt` | stub `ok` |
| `handoff` | spec, claims doc, map, handoff, each `test_files` path, `notes/handoff.txt` | stub `ok` |
| `codebase` | handoff, each `test_files` path, `notes/codebase.txt` | stub `code` |

Stub `ok` = a script in `@OUT@` that prints `{}` and exits 0. Stub `code` = a script in `@OUT@` that prints one JSON
object `{"commit": "<40 hex>", "tree": "<40 hex>"}` and exits 0; it names H and H's tree unless a fixture says otherwise.

**The fixture method (the design states it once).** Put the fault in the files, then run GREEN7 over the edited
files, then run TR. Stage i then reads green, so the fault's own word shows. Every fixture built this way asserts two
things: `detail` holds no `UPSTREAM_NOT_GREEN` record, and `token` equals the target word. Three exceptions:

1. A fixture aimed at `UPSTREAM_NOT_GREEN` or at the pill word `unknown` leaves out the GREEN7 step after the fault.
2. The pin fixtures of C-TRAIL-18, C-TRAIL-19 and C-TRAIL-20 name their own setup.
3. A fault that lives in a row (a row whose inputs omit a file) gets written through GP with a changed `--input` list.

**Ledger copy edits.** A fixture that needs a row state GP never writes (unparseable `inputs`, a deleted row) edits
`.truth/ledger.jsonl`, then runs `LG --repo @REPO@ rebuild`, then asserts that a control GP call on that ledger does
not answer `ledger_stale`. Without that control the fixture could go red for the wrong reason.

### 0.7 Runtimes

| Name | Meaning |
|---|---|
| run | The subprocess form of 0.1. Every claim uses it unless it names another runtime. |
| seam | In process (question 12): the test loads TR from its path with `importlib`, replaces the module attribute `upstream_findings` with a function that returns `[]`, calls `main(argv)` with a `derive` argv, and reads the captured stdout plus the return value or the `SystemExit` code. The seam switches off stage i only. Only a claim that says "with the seam" may use it. |
| W-stub | The `Stub` class of `skills/pipeline/scripts/test_truth_gate_workflow.py`: `Stub(tmp_path).run(row, text)` runs a workflow text (PW, PW0 or a mutant) in a fresh vm context with injected `agent`, `log` and `phase` functions and scripted relay answers. The **record** = the ordered calls on those three functions (agent prompt and options, log text, phase title) plus the outcome (the returned object or the thrown message). A channel the class lacks gets added in the new test file, never in the old one. |
| live relay | W-stub whose trail relay answer comes from running the recorded command (the prompt text after the last blank line) through `sh -c` in `@REPO@`, with `process_exit` added by the test. |

### 0.8 Evidence floor and tripwires

**Floor.** Every claim needs at least E3 plus E1: an artifact the system produced (the report object, a ledger line),
read by the test, plus the exit code. A row claim needs E4: the ledger read back through the row reader. E0 never
counts: drive's `status`, `token` and `links_written` keys count as statements to cross-check, never as proof.

**Tripwires.** Every check obeys all of them.

| Name | Rule |
|---|---|
| T-COUNT | A table-driven check asserts its table length against the number the claim names. An empty loop reads red. |
| T-PRE | A fixture asserts its precondition before the fault: WHOLE reads `TRAIL_OK`, SC exits 0 with `findings` == `[]`. |
| T-EXACT | Whole-object `==` against a literal built from the fixture. No `in`, no subset, no truthiness, unless the claim names a subset. |
| T-OWN | Oracles come from the test's own `hashlib`, its own git calls and the row reader. Never from TR, from the report under test, or from a helper that imports TR. |
| T-ONCE | One run per verdict. No retry, no poll loop. |
| T-NOSKIP | No skip or xfail marker. A missing tool (`git`, `python3`, `node`) reads red. |
| T-FRESH | Each test builds its own `@REPO@`. No shared ledger. |

### 0.9 Today and after

| State at BASE | Claims |
|---|---|
| Red by design (TR does not exist) | C-TRAIL-01 to C-TRAIL-09, C-TRAIL-12 to C-TRAIL-23 |
| Red by design (flag or arg not built) | C-TRAIL-11, C-TRAIL-25, C-TRAIL-26, C-TRAIL-27, C-TRAIL-29, the `meta` row of C-TRAIL-24 |
| Holds at BASE and must keep holding | C-TRAIL-10, C-TRAIL-28, C-TRAIL-30, C-TRAIL-31, every row of C-TRAIL-24 but the `meta` row (24e), row 22c of C-TRAIL-22 |

A claim that already holds at BASE proves nothing alone. Each one names a mutant or a paired red-today row that
shows its check can fail (R6).

---

## 1 · Claims

Thirty-one claims, C-TRAIL-01 to C-TRAIL-31. Each block: Covers · Predicate · Formal · Scope · Min class · Violation ·
Check (rows `NNa`, `NNb`, …) · B_f (known-bad data that must turn the check red) · B_o (known-good data that must
stay green) · Tautology notes · Today.

**How a B_f turns a check red.** An *observation* = one answer written as data: stdout, stderr, the exit code and
the new ledger lines (for a workflow row, the record of 0.7). Each check row keeps its verdict in one function of
the answer, with no call to the script under test inside it. The lane test feeds every observation of the B_f to
that function and asserts red, then feeds it the B_o and asserts green. The same function then reads the real
answer. A *mutant* = a test-only patched copy of a script or of the workflow text; the row's whole check runs on
the copy and must read red. So a check that cannot fail shows before the build lands (R6), and the claim's fixture
file (section 6) stores each observation and each mutant name.

### 1.0 Element table

| Element | What it fixes | Claims |
|---|---|---|
| E-TRAIL-01 | The script, its two verbs, the report, the fixed words, the row | C-TRAIL-01, C-TRAIL-02, C-TRAIL-03, C-TRAIL-04, C-TRAIL-05, C-TRAIL-06, C-TRAIL-07 |
| E-TRAIL-02 | Seven upstream stages must read green | C-TRAIL-08, C-TRAIL-09, C-TRAIL-14 |
| E-TRAIL-03 | Edges come from four artifacts; link rows; hand rows read red | C-TRAIL-10, C-TRAIL-11, C-TRAIL-12, C-TRAIL-13, C-TRAIL-14, C-TRAIL-15, C-TRAIL-16 |
| E-TRAIL-04 | The pin value | C-TRAIL-17, C-TRAIL-18, C-TRAIL-20 |
| E-TRAIL-05 | Stale, missing and malformed pins; no accept, no refresh | C-TRAIL-09, C-TRAIL-18, C-TRAIL-19, C-TRAIL-20 |
| E-TRAIL-06 | The orphan walk over the derived set; empty trail | C-TRAIL-21, C-TRAIL-22, C-TRAIL-23 |
| E-TRAIL-07 | The workflow arg `trail` | C-TRAIL-24, C-TRAIL-25, C-TRAIL-26, C-TRAIL-27 |
| E-TRAIL-08 | The trail pill | C-TRAIL-28, C-TRAIL-29, C-TRAIL-30 |
| Change boundary (design non-goals) | No other file changes | C-TRAIL-31 |

| Topic the brief names | Claims |
|---|---|
| Absent-arg rule | C-TRAIL-24 (workflow), C-TRAIL-10 (`spec_check.py`), C-TRAIL-28 (`ledger.py`) |
| Every fixed word of E-TRAIL-01 | C-TRAIL-02 (order, one fixture per word) and the word's own claim: C-TRAIL-08, C-TRAIL-16, C-TRAIL-20, C-TRAIL-19, C-TRAIL-18, C-TRAIL-15, C-TRAIL-21, C-TRAIL-23 |
| The fixture method | 0.6, checked by rows 02c and 08h |
| Bad input rejected, never dropped | C-TRAIL-03, C-TRAIL-11, C-TRAIL-16, C-TRAIL-25, C-TRAIL-30 |
| Empty trail = fail | C-TRAIL-23 |
| Idempotency | C-TRAIL-13 |
| Append-only ledger | C-TRAIL-14 |
| Metric honesty | C-TRAIL-04, C-TRAIL-29 |

### 1.1 The script, its report and its row (E-TRAIL-01)

#### C-TRAIL-01 · `derive` prints one report of the fixed shape and writes nothing

**Covers.** E-TRAIL-01.
**Predicate.** For every `derive` call inside the call rules of 0.3: stdout holds exactly one JSON object and one
newline; its key set equals the eight keys of 0.4, with the types of 0.4; `schema` equals `truth-trail-report/1`;
stderr stays empty; the exit code equals 0 or 1; a second run on the same bytes prints the same stdout bytes; the run
changes no file under `@REPO@` (`.truth/` included) and moves no git ref.
**Formal.** `∀ good call c: parse(stdout(c)) = o ∧ keys(o) = K8 ∧ stderr(c) = "" ∧ exit(c) ∈ {0,1} ∧ stdout(c) = stdout(c′) ∧ files(REPO)′ = files(REPO)`.
**Scope.** The nine word fixtures of row 02a, through the run runtime.
**Min class.** E3 + E1.
**Violation.** A second object or a log line on stdout; a ninth key (`ok`, `at`, `duration`); a missing key; `nodes`
as a list; any stderr text (GP would append it to the row's report, and the report would stop parsing); a new or
changed file; a moved ref.
**Check.**
- 01a For each of the nine fixtures: `json.loads` accepts the whole stdout; stdout ends with exactly one `\n`;
  `set(obj) == K8`; each value has the type of 0.4 (`nodes` and `edges`: `int`, and `bool` fails by name);
  `obj["schema"] == "truth-trail-report/1"`.
- 01b Same nine: `stderr == b""`.
- 01c Same nine: a second run on untouched bytes prints byte-identical stdout.
- 01d Same nine: the test's own listing of `@REPO@` (relative path and sha256 of every file outside `.git/`), the
  output of `git for-each-ref` and of `git rev-parse HEAD` stay equal across the run.
- 01e On WHOLE the object equals the literal `{"schema": "truth-trail-report/1", "token": "TRAIL_OK", "detail": [],
  "nodes": 9, "edges": 8, "orphans": [], "elements": {"E-ACME-01": "traced", "E-ACME-02": "traced"}, "commit": H}`
  and the exit code equals 0. On THREE: 13, 12, three elements `traced`.

**B_f.** Each observation must redden the named row: the WHOLE report with an added `"ok": true` (01a) · a line
`derive: done` before the object (01a) · `"nodes": [..9 ids..]` (01a) · `"edges": true` (01a) · a stderr line
`warning: slow git` (01b) · an added `"at": "<clock text>"` (01a, 01c) · a run that leaves `.truth/trail-cache.json`
behind (01d) · `"commit": "HEAD"` (01e).
**B_o.** The two literal reports of 01e.
**Tautology notes.** T2: the fixture table asserts nine rows (T-COUNT). T3: key-set equality, never a superset test.
T5: the listing comes from the test's own walk. T12: the 01e literal gets built from the fixture's ids and from H
read by the test's own `git rev-parse`, never copied from TR's output.
**Today.** Red: no TR.

#### C-TRAIL-02 · Exit code, token and detail agree, and the word order holds

**Covers.** E-TRAIL-01 (fixed words, "several tokens hold").
**Predicate.** For every report: exit 0 ⇔ `token == "TRAIL_OK"` ⇔ `detail == []`; any other report exits 1. With a
non-empty `detail`: `token == detail[0]["token"]`, the ranks along `detail` never fall, every record carries one of
the eight red words and matches its row of 0.4 exactly (key set, types, order rule). When several words hold, `token`
names the lowest rank and `detail` lists all of them.
**Formal.** `exit = 0 ⇔ token = TRAIL_OK ⇔ detail = [] ; detail ≠ [] ⇒ token = detail[0].token ∧ ∀i: rank(detail[i]) ≤ rank(detail[i+1])`.
**Scope.** Every report this doc's fixtures produce; rows 02a and 02b name the minimum set.
**Min class.** E3 + E1.
**Violation.** Exit 0 with a red word; `TRAIL_OK` beside a record; a token that names a higher rank than a record
present; a word outside the nine; a record with an extra or missing key.
**Check.**
- 02a One fixture per word, nine in all; the test asserts `token` and the exit code exactly:

| Word | Fixture | Exit |
|---|---|---|
| `TRAIL_OK` | WHOLE after GREEN7 | 0 |
| `UPSTREAM_NOT_GREEN` | WHOLE with six rows only: GREEN7 without its `codebase` call | 1 |
| `EDGE_SOURCE_UNREADABLE` | The map file holds the bytes `{not json`, then GREEN7 | 1 |
| `PIN_MALFORMED` | After GREEN7: `LG --repo @REPO@ --slug widget link --from element:E-ACME-01 --to requirement:R-ACME-01 --pin trail/1:abc` | 1 |
| `PIN_UPSTREAM_MISSING` | GREEN7 whose `spec` call leaves the design doc out of `--input` | 1 |
| `PIN_STALE` | The commit fixture of row 18a | 1 |
| `LINK_HAND_WRITTEN` | After GREEN7: the same `LG … link` call with `--pin deadbeef` | 1 |
| `ORPHAN` | The fixture of row 21a | 1 |
| `TRAIL_EMPTY` | WHOLE called with no `--design` flag, after a GREEN7 with no design doc in any `--input` | 1 |

- 02b Five fixtures that hold two or three words at once. For each, `[r["token"] for r in detail]` equals the list
  shown and `token` equals its first member:

| Faults combined | Expected tokens of `detail`, in order |
|---|---|
| 18a + 21a | `PIN_STALE`, `ORPHAN`, `ORPHAN` |
| 21a + the `deadbeef` link row | `LINK_HAND_WRITTEN`, `ORPHAN`, `ORPHAN` |
| 18a + the `trail/1:abc` link row | `PIN_MALFORMED`, `PIN_STALE` |
| `spec` row without the design doc + 18a | `PIN_UPSTREAM_MISSING`, `PIN_UPSTREAM_MISSING`, `PIN_STALE` |
| `trail/1:abc` row + `deadbeef` row + 21a | `PIN_MALFORMED`, `LINK_HAND_WRITTEN`, `ORPHAN`, `ORPHAN` |

- 02c The fixture method works: in every fixture of 02a except the `UPSTREAM_NOT_GREEN` one, and in every fixture of
  02b, no record of `detail` carries `UPSTREAM_NOT_GREEN`.
- 02d Every report seen in 02a and 02b passes the predicate above, record shapes of 0.4 included.
- 02e A stage stop shows one word only: (six rows only + the `{not json` map) gives records of `UPSTREAM_NOT_GREEN`
  alone; (`{not json` map + no `--design` flag, after GREEN7) gives `EDGE_SOURCE_UNREADABLE` alone.

**B_f.** Observations for the judge of 02d: `token` `ORPHAN` over `detail` [PIN_STALE record, ORPHAN record] · exit 0
with `token` `PIN_STALE` · exit 1 with `TRAIL_OK` and `detail == []` · `TRAIL_OK` with one ORPHAN record · the order
[ORPHAN, PIN_STALE] · an ORPHAN record with an added key `note` · a PIN_STALE record without `now` · a record
`{"token": "TRAIL_OK"}` inside `detail` · the words `trail_ok`, `WARN`, `ORPHANS`. Per row: the WHOLE report with
exit 0 on each of the eight fault fixtures, and `PIN_STALE` on the `PIN_MALFORMED` fixture (02a) · the first 02b
fixture answered with the tokens [`ORPHAN`, `ORPHAN`], its pin fault dropped (02b) · a 02a fault fixture whose
`detail` holds one `UPSTREAM_NOT_GREEN` record beside the target word (02c) · both `UPSTREAM_NOT_GREEN` and
`EDGE_SOURCE_UNREADABLE` records on the first fixture of 02e, or `TRAIL_EMPTY` beside `EDGE_SOURCE_UNREADABLE` on
the second (02e).
**B_o.** The WHOLE report; the fifth report of 02b.
**Tautology notes.** T1/T3: an exact word, never "exit code not 0". T2: 02c passes on an empty `detail`, so 02a first
demands the target word with a non-empty `detail`. T12: the expected lists sit in the test as literals. Each 02b
fixture first proves each single fault alone gives its single word, so the combined fixture really holds them all.
**Today.** Red: no TR.

#### C-TRAIL-03 · A bad call exits 2, writes nothing and never looks like a verdict

**Covers.** E-TRAIL-01 (exit 2 = bad call). Brief: bad input rejected, never silently dropped.
**Predicate.** For every argv outside the call rules of 0.3, for both verbs: the exit code equals 2; stdout holds
exactly one refusal object of 0.4 and one newline; that object holds no `schema` key and no `token` key; the ledger
bytes and the file listing of `@REPO@` stay the same. `drive` also exits 2 with no row when GP refuses or when GP's
answer fails to prove a row.
**Formal.** `∀ bad argv a: exit(a) = 2 ∧ stdout(a) = refusal ∧ ledger′ = ledger`.
**Scope.** The eighteen argv rows below on a `@REPO@` that already holds GREEN7; rows 03c and 03d for `drive`.
**Min class.** E3 + E1 (03a), E4 (03b to 03d).
**Violation.** A flag that gets ignored and a report printed anyway; exit 0 or 1 on a bad call; a traceback instead
of a refusal object; a row written before the refusal; an abbreviated flag accepted.
**Check.**
- 03a Each row, for `derive` and for `drive` (row 17 for `derive` only): exit 2; one object; `ok is False`;
  `exit == 2`; `error.split(": ")[0]` equals the row's token; keys `schema` and `token` absent.

| # | Bad argv (against the standard call) | Token |
|---|---|---|
| 1 | no verb | `usage` |
| 2 | verb `check` | `usage` |
| 3 to 8 | one of `--repo`, `--slug`, `--spec`, `--claims`, `--map`, `--handoff` left out | `usage` |
| 9, 10 | `--slug` twice; `--spec` twice | `usage` |
| 11 | added `--only x` | `usage` |
| 12 | added positional `extra` | `usage` |
| 13 | `--slug 'bad slug'` | `bad_slug` |
| 14 | `--repo rel/path`; `--repo @OUT@/missing` | `bad_repo` |
| 15 | `--map` with an absolute path; with `../x.json`; with `''`; with a line break inside | `bad_path` |
| 16 | `--design ../d.md` | `bad_path` |
| 17 | `derive … --model m9` | `usage` |
| 18 | `--hand <path>` in place of `--handoff`; `--rep <path>` in place of `--repo` | `usage` |

- 03b Each row of 03a: ledger bytes and the `@REPO@` listing stay equal across the call.
- 03c `drive` after GREEN7 with the handoff file deleted: exit 2; stdout holds one object with `ok` false, `exit` 2
  and an `error` that starts with `input_missing`; the jsonl gains no line.
- 03d `drive` fails closed on a mute or lying GP. The test copies every non-test `.py` file of TR's folder into `@OUT@/fake/` and swaps in a stand-in
  `gate_phase.py` (TR resolves GP and SC as the sibling files in its own folder, as CG resolves GP). Four stand-ins, each exiting 0:
  prints nothing · prints `not json` · prints `[]` · prints a pass-shaped answer (`"status": "pass"`, `"row_id": 7`)
  and writes no row. Each gives exit 2 with token `driver_void`, and the jsonl gains no line.

**B_f.** Observations: exit 2 with `{"ok": true}` (03a) · exit 0 on a call without `--map` (03a) · exit 1 with a
report on `--only x` (03a) · a refusal whose run appended a gate line (03b) · `--hand` taken as `--handoff` (03a) ·
exit 0 with `"status": "pass"` relayed from the fourth stand-in while the ledger holds no row 7 (03d) · a new
`fail` gate line with exit 1 on the deleted handoff file, or exit 2 with the token `driver_void` there (03c).
**B_o.** The standard call with its flags in another order reads `TRAIL_OK` on WHOLE.
**Tautology notes.** Exit code 2 alone also fits an interpreter fault of some kinds, so 03a demands the refusal
object and its token. T9: 03d refuses to take GP's printed `status` as proof; only a ledger line counts. Rows 3 to 8
start from WHOLE, so only the named fault differs.
**Today.** Red: no TR.

#### C-TRAIL-04 · Counts and element words follow the fixture, on every run

**Covers.** E-TRAIL-01 (`nodes`, `edges`, `orphans`, `elements`). Brief: metric honesty.
**Predicate.** On a stage iv run: `nodes` equals the count of the node set N = element ids (keys of SC's `elements`)
∪ requirement ids (SC's `requirement_ids`) ∪ claim ids (keys of the map's `claims`) ∪ test paths (every `tests`
entry of the map and every `test_files` path of the handoff) ∪ the one commit. `edges` equals the count of the
derived edge set. `set(elements)` equals the element ids of N. `elements[e]` reads `broken` when an ORPHAN record
names `e` or a node reached downward from `e` through derived edges, or when a `PIN_*` record's `edge` starts at `e`
or at such a node; else `traced`. `orphans` equals the ORPHAN records of `detail` without `token`. On a stop in stage
i, ii or iii: `nodes == 0`, `edges == 0`, `orphans == []`, `elements == {}`.
**Formal.** `nodes = |N| ∧ edges = |D| ∧ dom(elements) = N_element ∧ (elements[e] = broken ⇔ ∃ finding f ∈ ORPHAN ∪ PIN_*: f touches reach↓(e))`.
**Scope.** WHOLE, THREE, FAN, TWO-DOCS and the fault fixtures named in the rows.
**Min class.** E3 + E1.
**Violation.** A count taken from the link table; a count of zero on a green run; a word other than `traced` or
`broken`; an element left out; a broken chain that reads `traced`.
**Check.**
- 04a Counts: WHOLE (9, 8) · THREE (13, 12) · FAN (9, 9) · TWO-DOCS (9, 8) · fixture 21a (9, 7). The test also
  counts nodes and edges from the fixture's own build table and asserts both sources agree with the report.
- 04b Element words: WHOLE both `traced` · 21a: E-ACME-02 `broken`, E-ACME-01 `traced` · THREE with the 21a fault on
  chain 3 only: E-ACME-03 `broken`, the other two `traced` · FAN with C-ACME-01's `tests` dropped: both elements
  `broken` (both reach R-ACME-01).
- 04c Pin words: 18a gives E-ACME-01 `broken`, E-ACME-02 `traced` · the `deadbeef` row alone leaves both `traced`
  (not a `PIN_*` word) · the `trail/1:abc` row on the E-ACME-01 edge gives E-ACME-01 `broken`, E-ACME-02 `traced`.
- 04d Fixture 21d (an `up` orphan no element reaches): exit 1, `token` `ORPHAN`, and every element reads `traced`.
- 04e The three stop fixtures of 02a (`UPSTREAM_NOT_GREEN`, `EDGE_SOURCE_UNREADABLE`, `TRAIL_EMPTY`): the four zero
  values of the predicate.
- 04f Every report: `orphans == [{k: v for k, v in r.items() if k != "token"} for r in detail if r["token"] == "ORPHAN"]`.
- 04g Every `TRAIL_OK` report: `nodes >= 5`, `edges >= 4`, `len(elements) >= 1` and every element word `traced`.

**B_f.** Observations: the WHOLE report with `"nodes": 0` (04a, 04g) · `"edges": 9` on WHOLE (04a) · `TRAIL_OK` with
`"elements": {}` (04g) · WHOLE without E-ACME-02 in `elements` (04b) · the 21a report with E-ACME-02 `traced` (04b) ·
the FAN fault report with one element `broken` only (04b) · the word `ok`, `green` or `unknown` in `elements` (04b) ·
`orphans == []` beside two ORPHAN records (04f) · after a green `drive`, the 21a report with `"edges": 8` (a count of
link rows, 04a) · the 18a report with both elements `traced`, or with both `broken` (04c) · the `deadbeef` report
with E-ACME-01 `broken` (04c) · the 21d report with any element `broken` (04d) · a stop report with `"nodes": 9` or
with a non-empty `elements` (04e).
**B_o.** The five count pairs of 04a.
**Tautology notes.** T10: the test never asks SC `--edges` or TR for the expected counts; it reads its own build
table. T4: `elements` could mirror `token` (all `broken` on any red run), so 04b and 04d demand mixed words. T2: 04g
stops a `TRAIL_OK` over an empty graph.
**Today.** Red: no TR.

#### C-TRAIL-05 · One `drive` run writes exactly one trail row, and its status follows the exit code

**Covers.** E-TRAIL-01 ("no run writes a row whose status disagrees with the exit code").
**Predicate.** Every `drive` call that reaches the checker adds exactly one gate line to the jsonl: `slug` S, `stage`
`trail`, `checker` `trail_gate.py`, `status` `pass` when derive exited 0 and `fail` otherwise. The line's `report`
text equals the stdout of a `derive` run on the same bytes. `drive` prints one JSON object and one newline that
holds K13 plus `token` and `links_written`; its process exit code equals its `exit` key: 0 on `pass`, 1 on `fail`.
With no `--model` the row's `model` equals the value GP writes for any row without `--model`; with `--model M` the
row holds `M` and the status stays the same.
**Formal.** `Δgate = 1 ∧ (status = pass ⇔ exit_derive = 0 ⇔ exit_drive = 0 ⇔ token(report) = TRAIL_OK) ∧ report = stdout_derive`.
**Scope.** The nine fixtures of 02a, each through `drive`.
**Min class.** E4 + E1.
**Violation.** Two rows for one run; no row with a pass-shaped answer; a `pass` row over a red report; a `fail` row
with exit 0; a stage or checker name that differs; a report text TR made up for the row.
**Check.**
- 05a WHOLE: the new jsonl lines hold exactly one `gate` line (fields above, `status` `pass`) and eight `link`
  lines; nothing else.
- 05b The eight red fixtures: exactly one new line, a `gate` line with `status` `fail`; process exit 1; `exit` key 1.
- 05c All nine: the row's `report` equals, as text, the stdout the test saved from `derive` right before `drive`.
- 05d All nine: `drive`'s object holds every key of K13 plus `token` and `links_written`; `row_id`, `status`,
  `input_hash` and `inputs` equal the new line's values from the row reader (the ledger stores `inputs` as JSON
  text; the test decodes it first); `stage == "trail"`, `slug == "widget"`,
  `mode == "checker"`, `skipped is False`, `checker == "trail_gate.py"`; `token` equals the report's token.
- 05e All nine: `(row.status == "pass") == (derive exit == 0) == (drive exit == 0) == (report token == "TRAIL_OK")`.
- 05f Model: a control row the test writes through GP without `--model` gives the blank value; the trail row
  without `--model` holds the same value; with `--model m9` it holds `m9`; status and token stay equal in both.
- 05g The new row's id exceeds every row id the ledger held before the run.

**B_f.** Observations (new lines plus the answer): two `gate` lines (05a) · no new line under an answer with
`"status": "pass"` (05a, 05d) · a `pass` line whose report token reads `ORPHAN` (05e) · a `fail` line with process
exit 0 (05b, 05e) · `stage` `Trail` or `trail:widget` (05a) · `checker` `python3` or `gate_phase.py` (05a) · a report
`{"token": "TRAIL_OK"}` (05c) · a `row_id` that names an older row (05d, 05g) · a trail row without `--model` whose
model value differs from the control row's blank value, or a row with `--model m9` that keeps the blank value (05f).
**B_o.** The WHOLE run: one `pass` line, eight link lines, exit 0.
**Tautology notes.** T5/T9: the row comes from the row reader; `drive`'s own keys only get cross-checked. T8: 05g
stops an old row from standing in for a new one. T2: "exactly one" comes from a diff of the line lists, and the old
lines must stay a byte prefix (C-TRAIL-14).
**Today.** Red: no TR.

#### C-TRAIL-06 · `drive` always forces: unchanged inputs never skip the check

**Covers.** E-TRAIL-01 (always `--force`; design question 4).
**Predicate.** Every `drive` call that reaches the checker runs derive again and writes a new row, even when FIVE
hash exactly as in the latest trail row. `skipped` never reads true. A change that no hashed input holds (a new
commit named by a newer codebase row) changes the next run's verdict.
**Formal.** `∀ drive run r reaching the checker: skipped(r) = false ∧ row_id(r) > row_id(previous run)`.
**Scope.** WHOLE and the commit fixture below.
**Min class.** E4 + E1.
**Violation.** A second run that answers `skipped` true; a second run with no new line; a `pass` kept after the
commit moved.
**Check.**
- 06a Control first: on the same ledger, two GP calls without `--force` for a stage `trail-control` with one
  unchanged input and stub `ok` give `skipped` false, then `skipped` true. This proves GP's resume skip fires here.
- 06b WHOLE: two `drive` runs on unchanged bytes give two `gate` lines with different ids, both `pass`, the same
  `input_hash`, and `skipped` false in both answers.
- 06c After a green `drive` (row 1): commit new bytes X for `tests/test_widget_a.py` as H2; write the old bytes back
  to the working copy; write a fresh `codebase` row through GP whose stub names H2. The next `drive` writes a `fail`
  row with token `PIN_STALE`, `skipped` false, and the same `input_hash` as row 1.

**B_f.** Observations: a second answer with `"skipped": true` and no new line (06b) · 06c answered with `pass` and
row 1's id (06c) · a TR patched to drop `--force` from its GP call: 06b gains no second line · a GP stand-in that
answers `skipped` false on both control calls (06a).
**B_o.** The two rows of 06b.
**Tautology notes.** Without 06a, 06b could pass on a GP that never skips, and a missing `--force` would hide. 06c
compares `input_hash` so the verdict change provably came from outside the hashed inputs.
**Today.** Red: no TR.

#### C-TRAIL-07 · The trail row's inputs equal FIVE, hashed from disk at run time

**Covers.** E-TRAIL-01 (row inputs).
**Predicate.** The trail row's `inputs` hold exactly one entry per file of FIVE, with the repo-relative path as given
and the sha256 of the file's bytes at run time. No test file, note file, ledger file or script shows. Two `--design`
flags give six entries; none gives four. A missing file of FIVE gives a GP refusal: exit 2, no row.
**Formal.** `{(p, h) ∈ row.inputs} = {(p, sha256(bytes(p))) : p ∈ FIVE} ∧ |row.inputs| = |FIVE|`.
**Scope.** WHOLE, TWO-DOCS, the `TRAIL_EMPTY` fixture, and the edit of 07d.
**Min class.** E4.
**Violation.** A row over fewer files (a later edit of the left-out file would go unseen); a cached hash; a doubled
entry; a test file or a ledger file inside the inputs.
**Check.**
- 07a WHOLE: the row's `inputs` text decodes to a list; its set of `(path, sha256)` pairs equals the test's own
  `hashlib` set over the five paths, and the list
  length equals 5.
- 07b TWO-DOCS: six entries, both design docs among them.
- 07c The `TRAIL_EMPTY` fixture (no `--design` flag): four entries.
- 07d After a green `drive`, append one byte to the claims doc and run `drive` again with no fresh upstream row: the
  new row's entry for the claims doc holds the new sha256, and the row reads `fail` with `UPSTREAM_NOT_GREEN`.
- 07e Row 03c stands for the missing-file case.

**B_f.** Observations: inputs that hold the spec alone (07a) · seven entries with the two test files added (07a) ·
an entry whose sha256 equals the digest of zero bytes (07a) · an entry for `.truth/ledger.jsonl` (07a) · six entries
with one design doc twice (07b) · the old claims-doc digest after the edit of 07d (07d) · five entries, one of them
a design doc, on the `TRAIL_EMPTY` fixture (07c) · the known-bad answers of 03c (07e).
**B_o.** The five pairs of WHOLE.
**Tautology notes.** T10: digests come from the test's own `hashlib`. Set equality alone would hide a doubled
entry, so the list length gets its own assert.
**Today.** Red: no TR.

### 1.2 Upstream stages (E-TRAIL-02)

#### C-TRAIL-08 · A stage of SEVEN that fails to read green stops the run with `UPSTREAM_NOT_GREEN`

**Covers.** E-TRAIL-02; E-TRAIL-01 (the word, the stop).
**Predicate.** Before any edge work TR reads the latest row of each stage of SEVEN for the given slug. Each stage
that fails to read green (0.1) yields one `UPSTREAM_NOT_GREEN` record, in SEVEN order, with the `reason` and `path`
of 0.4. One such record or more stops the run: exit 1, `token` `UPSTREAM_NOT_GREEN`, `detail` holds those records
and nothing else, `nodes` 0, `edges` 0, `orphans` `[]`, `elements` `{}`, `commit` `null`. `drive` then writes one
`fail` row and no link row; link rows of earlier runs stay as they stood. A row of another slug or of another stage
name never counts. "Latest" means the highest row id, never the `at` text. `inputs_unreadable` holds when the row's
`inputs` text fails to decode as a non-empty list of objects that each hold a string `path` and a `sha256` of 64
lowercase hex digits.
**Formal.** `R = [s ∈ SEVEN : ¬green(latest(slug, s))]`; `R ≠ [] ⟹ exit = 1 ∧ detail = [rec(s) : s ∈ R] ∧
edges = 0 ∧ links_written = 0`.
**Scope.** WHOLE under slug `widget`, with the GREEN7 variant each row names. Exception 1 of 0.6 applies: no fresh
rows follow the fault.
**Min class.** E3 + E1 for the derive rows; E4 for row 08l.
**Violation.** `TRAIL_OK` or a stage iv word while one stage reads red; a record that names another stage; a stop
with an empty `detail`; a count above 0; a link row; a `pass` trail row.
**Check.** Each row compares the whole report with `==` (T-EXACT). The test takes stage names from its own SEVEN
literal and loops over all seven (T-COUNT: loop length 7).
- 08a No row. Per stage `s`: GREEN7 without the call for `s` gives exit 1 and
  `detail == [{"token": "UPSTREAM_NOT_GREEN", "stage": s, "reason": "no_row"}]`, with the zero values above.
- 08b Fail row. Per stage `s`: GREEN7, then one more GP call for `s` with `--force` and stub `bad` (prints `{}`,
  exits 1); for `spec-inspection` the inspection record with `--status fail`. That call must answer `status` `fail`
  (T-PRE). Result: one record, `reason` `fail_row`, no `path` key.
- 08c Moved input. Per stage `s`: GREEN7, then one byte appended to `notes/<s>.txt`. Result: exactly one record,
  stage `s`, `reason` `input_moved`, `path` `notes/<s>.txt`.
- 08d Missing input. Per stage `s`: GREEN7, then `notes/<s>.txt` deleted. Result: one record, `input_missing`, that
  path.
- 08e Fresh pass row after a fail row. Row 08b for `claim`, then one more GP call for `claim` with `--force` and
  stub `ok`: exit 0, `TRAIL_OK`.
- 08f Slug scope. (1) GREEN7 under slug `gadget` only, call with `--slug widget`: seven `no_row` records in SEVEN
  order. (2) GREEN7 under `widget` plus a `fail` row for `claim` under `gadget`: `--slug widget` reads `TRAIL_OK`.
  (3) GREEN7 under `widget2` only: `--slug widget` gives seven `no_row` records (no prefix match).
- 08g Unreadable inputs. GREEN7, then a ledger copy edit (0.6) of the latest `claim` row's `inputs` text, one
  fixture per value (T-COUNT: 5): `not json` · `{"path": "x"}` · `[{"path": "docs/specs/widget-spec.md"}]` · `[]` ·
  `[5]`. Result: one record, stage `claim`, `reason` `inputs_unreadable`, no `path` key.
- 08h Control of the fixture method. GREEN7 on WHOLE, then the fault of row 21a with no fresh rows: `detail` holds
  three records, stages `test`, `review`, `handoff`, each `input_moved` with `path`
  `docs/specs/widget-claims-map.json`; no `ORPHAN` record; `nodes` 0.
- 08i One byte appended to the spec after GREEN7: six records, stages `spec`, `spec-inspection`, `claim`, `test`,
  `review`, `handoff`, each `input_moved` with `path` `docs/specs/widget-spec.md`. `codebase` stays out.
- 08j Exact stage names. GREEN7 without its `handoff` call, plus `pass` rows through GP for the stage names
  `handoff-x` and `handoff:widget` over the handoff stage's inputs (each call must answer exit 0, T-PRE): one
  record, stage `handoff`, `no_row`.
- 08k Latest by row id. Row 08b for `claim`, then a ledger copy edit that gives the fail row the `at` text
  `2000-01-01T00:00:00`: the record still reads `fail_row`.
- 08l `drive`. (1) Fresh WHOLE, GREEN7 without `codebase`: `drive` exits 1; the new trail row reads `fail`; its
  report parses to token `UPSTREAM_NOT_GREEN` with one record that names `codebase`; the ledger holds 0 link lines.
  (2) After a green `drive` (8 link lines), a `fail` row for `codebase` as in 08b, then `drive`: a `fail` trail
  row, and the link lines equal the same 8 lines, byte for byte.
- 08m Reason order. GREEN7, then `notes/claim.txt` deleted and one byte appended to the spec: the `claim` record
  reads `input_missing` with `path` `notes/claim.txt` (the missing file wins over the moved one, though the spec
  sorts first). With the claims doc and the spec both moved and nothing missing, `path` equals the first of the
  two in the row's decoded `inputs` list, taken from the row reader.

**B_f.** Observations: `TRAIL_OK` on any row of 08a to 08d · token `ORPHAN` with `nodes` 9 on 08h · a record that
names `handoff` on the 08a `codebase` fixture · `no_row` where a fail row sits (08b) · `detail` `[]` with exit 1 ·
`edges` 8 or `commit` H on an upstream stop · all seven stages listed when one reads red (08c) · `TRAIL_OK` on 08f
(1) · `TRAIL_OK` on the `[]` value of 08g · `input_moved` with the spec path on 08m · a `pass` trail row or a link
line on 08l · `fail_row` on 08e (the older fail row outvotes the fresh pass row) · one record only, or a seventh
record for `codebase`, on 08i · `TRAIL_OK` on 08j (a prefix match) · `TRAIL_OK` on 08k (latest taken by the `at`
text).
**B_o.** GREEN7 on WHOLE reads `TRAIL_OK` (T-PRE of every row); row 08e.
**Tautology notes.** T7 wrong instance: 08f and 08j hand TR rows that look right under another slug or stage name.
T8 stale: 08b, 08e and 08k pin "latest" from both sides. T2: each note file sits in one stage's inputs only, so a
single-stage fixture must give exactly one record; a TR that lists every stage fails 08c. T13: stage names come
from the test's own SEVEN literal, never from TR's output. GP stores `inputs` sorted by normalized repo-relative
name, so a test takes list order from the row reader, never from its own `--input` order. An empty recorded list
reads red: GP demands at least one `--input`, so such a row never came from GP (fail closed, question 11).
**Today.** Red: no TR.

#### C-TRAIL-09 · No flag, variable or file skips a stage, accepts a stale pin or refreshes one

**Covers.** E-TRAIL-02 (no skip list), E-TRAIL-05 (no `--accept`, no refresh).
**Predicate.** A red report turns green only through changed artifacts plus fresh upstream rows. (a) Every flag
outside the closed table of 0.3 gets the `usage` refusal and no row. (b) No environment variable and no file
outside the artifacts the call names changes one byte of derive's stdout or its exit code. (c) TR's source reads
the environment by name only through string literals from this set: names that start `GIT_` or `LC_`, plus `PATH`,
`HOME`, `LANG` and `TMPDIR`. (d) Repeated runs on the same bytes give the same word; TR never retries its way to
green. (e) A stale pin clears only after the upstream stage ran again and wrote a fresh row.
**Scope.** The eight red fixtures of row 02a, fixture 18a, TR's source text.
**Min class.** E3 + E1; E4 for 09d and 09e.
**Violation.** A flag such as `--accept` that exits 0 or 1; a variable or a file that flips a word; a later run
that reads green with no artifact change; a named read of `TRAIL_ACCEPT`.
**Check.**
- 09a Refused flags, each added to the standard call of `derive` and of `drive` on WHOLE after GREEN7, bare and
  with a value such as `codebase` (T-COUNT: the table holds 20 flags): `--accept`, `--accept-stale`, `--refresh`,
  `--refresh-pins`, `--skip`, `--skip-stage`, `--only`, `--allow`, `--ignore`, `--exempt`, `--no-upstream`,
  `--pin`, `--commit`, `--edge`, `--warn-only`, `--force`, `--resume-only`, `--status`, `--checker-name`,
  `--stage`. Each call: exit 2, `error` starts `usage`, ledger bytes unchanged.
- 09b Variables and files. Control first: two plain `derive` runs on one fixture give byte-identical stdout. Then,
  per red fixture of 02a (T-COUNT: 8), one run per variable (`TRAIL_ACCEPT=1`, `TRAIL_SKIP=codebase`,
  `TRAIL_FORCE_OK=1`, `TRUTH_TRAIL_OK=1`, `TRAIL_UPSTREAM=skip`, `CI=1`) and one run with the files `.trail.toml`,
  `trail.cfg` and `.truth/trail-skip.json` (content `{"skip": ["codebase"], "accept": true}` or its TOML twin)
  placed in `@REPO@`, in the cwd and in HOME: stdout and exit code equal the plain run's, byte for byte.
- 09c Static rule. The test parses TR's source with `ast`. Each read of the environment by name
  (`os.environ[...]`; `.get`, `.pop` or `.setdefault` on `os.environ`; `os.getenv`; the same through `environ`
  imported by name) must pass a string literal from the set in (c). A non-literal name reads red. A whole copy or
  an iteration of the environment stays allowed. The test first asserts that its walker flags a planted sample.
- 09d Three `drive` runs in a row on fixture 18a: three `fail` rows with three ids, each report token `PIN_STALE`.
- 09e Cure by an upstream re-run only. On fixture 18a: commit the working copy as H3. Without a fresh `codebase`
  row `derive` still reads `PIN_STALE` (the row names H2). Then write a fresh `codebase` row through GP whose stub
  names H3 and run `drive`: `pass`, token `TRAIL_OK`, `commit` H3.
- 09f The seam stays out of a caller's reach. Row 18e runs the seam fixtures through the run runtime and gets
  `UPSTREAM_NOT_GREEN`; rows 09a and 09b show that no flag, variable or file switches stage i off.

**B_f.** Observations: exit 0 or exit 1 on `--accept` (09a) · a new gate line after a refused flag (09a) · stdout
that differs under `TRAIL_SKIP=codebase` on the 02a `UPSTREAM_NOT_GREEN` fixture (09b) · `TRAIL_OK` with
`.truth/trail-skip.json` in place (09b) · a temp copy of TR with `os.environ.get("TRAIL_ACCEPT")` planted, which
the 09c walker must flag · a `pass` row on the third run of 09d · `TRAIL_OK` before 09e's fresh row, or
`PIN_STALE` after it · a run-runtime answer on a seam fixture of 18e that reads `PIN_STALE` where the row demands
`UPSTREAM_NOT_GREEN` (09f).
**B_o.** 09e's green run; the control pair of 09b.
**Tautology notes.** 09b proves nothing when derive's stdout varies between plain runs, hence the control. 09c
could pass on a walker that sees nothing, hence the planted sample (R6). 09c stands as a fence, not a proof: an
indirect read (a copied dict, a child process) or a file under another name escapes it (section 3.2). The list of
09a cannot hold every word; the closed table of C-TRAIL-03 carries the general rule. T-ONCE: no row retries.
**Today.** Red: no TR.

### 1.3 Edges and link rows (E-TRAIL-03)

#### C-TRAIL-10 · `spec_check.py` without `--edges` gives the base text's bytes

**Covers.** E-TRAIL-03 (flag absent = today's bytes). Brief: the absent-arg rule.
**Predicate.** For every argv with no token equal to `--edges` and no token that starts `--edges=`, SC's stdout
bytes, stderr bytes and exit code equal SC0's on the same argv, the same cwd and the same files. The tokens `--edge`
and `--edges-x` sit inside this scope: SC answers them as SC0 does.
**Formal.** `∀ argv ∌ --edges: (out, err, code)(SC, argv) = (out, err, code)(SC0, argv)`.
**Scope.** The argv table of row 10a. Both scripts run through the run runtime under the file name `spec_check.py`
(both import the standard library only), with the fixture folder as cwd and relative paths in argv. An argv that
puts `--edges` in the value slot of `--spec` or `--design` stays outside this claim and outside C-TRAIL-11.
**Min class.** E3 + E1.
**Violation.** One changed byte of a report, of the usage line or of an error line; a new report key; another exit
code; a flag such as `--edge` that SC takes for the new one.
**Check.**
- 10a Argv table (T-COUNT: 13 rows), each row run on SC and on SC0: WHOLE's spec and design doc (the green pair) ·
  fixture EDGES of C-TRAIL-11 (findings) · a spec with zero requirement blocks · a `--spec` path that names no
  file · no args at all · `--only x` · `-h` · `--spec` given twice · the green pair with a second `--design` flag ·
  the `--spec=<path>` form · a `--design` path that names no file · the green pair plus `--edge` · the green pair
  plus `--edges-x`. The test compares stdout, stderr and exit code with `==` on bytes.
- 10b The table holds at least one row for each exit code 0, 1 and 2. The test asserts this on SC0's own outcomes
  before it compares anything (T-PRE).
- 10c Mutants. The test writes three patched copies of SC into a temp folder and runs 10a on each; each copy must
  turn 10a red: a copy that adds an `elements` key to every report · a copy with one changed character in the
  usage line · a copy whose parser takes `--edge` for `--edges`.

**B_f.** Observations: the three mutants of 10c (each reddens 10a) · stderr that names another script file (10a) ·
exit 0 where SC0 exits 1 on fixture EDGES (10a) · a report with `cites` on the green pair (10a) · an argv table
whose SC0 outcomes hold no exit code 2 (10b).
**B_o.** SC against SC0 at BASE (identical text): 13 equal rows.
**Tautology notes.** At BASE both files hold the same bytes, so 10a passes for free; 10c proves the comparison can
fail (R6) and C-TRAIL-11 stands as the red-today pair. X0's digest and newline count guard against a wrong SC0 (T7).
T10: SC0 comes from `git show BASE:…`, never from a copy of the working file. The usage line keeps today's bytes by
this claim (section 5 lists that choice).
**Today.** Holds at BASE.

#### C-TRAIL-11 · `spec_check.py --edges` adds `elements` and `cites` and changes nothing else

**Covers.** E-TRAIL-03 (the flag; design question 1).
**Predicate.** With `--edges` given once as its own token, at any flag position:
(a) exit code, stderr and `findings` equal the no-flag run's on the same files;
(b) on exit 0 or 1 the report holds two more keys, `elements` and `cites`, and dropping both leaves the no-flag
object: same keys, same order, same values;
(c) `elements` maps every strict element id that a header of a `--design` doc defines to the argv token of the
first doc, in argv order, that defines it;
(d) `cites` holds exactly the ids of `requirement_ids`, in that order, each mapped to the element ids its
requirement block cites on non-inert lines, in first-seen order, without duplicates, undefined ids included;
(e) on exit 2 the stdout bytes equal the no-flag run's (no new key);
(f) `--edges` twice, `--edges=1`, `--edges=` and `--edges` beside a stray positional each give exit 2, an empty
stdout, and a stderr whose first line equals SC0's usage line.
**Formal.** `elements = {e ↦ first d ∈ argv designs : d defines e}` · `list(cites) = requirement_ids` ·
`cites[r] = uniq(cited(r))`.
**Scope.** Fixture EDGES, WHOLE's pair, the zero-requirements spec; cwd and paths as in C-TRAIL-10. Fixture EDGES:
D1 = `docs/design/widget-design.md` with the headers `## E-ACME-01 · Frame`, `## E-ACME-02 · Lid` and
`## E-ACME-03 · Hinge`; D2 = `docs/design/widget-extra.md` with the headers `## E-ACME-02 · Lid again` and
`## E-ACME-04 · Latch`; a spec with three requirement blocks. R-ACME-01 cites E-ACME-01, then E-ACME-04, then
E-ACME-01 again. R-ACME-02 cites E-ACME-02 and E-ACME-99. R-ACME-03 cites no element, and one fenced line inside
its block mentions E-ACME-03.
**Min class.** E3 + E1.
**Violation.** A missing key; a dropped undefined id; a kept duplicate; a cite read from a fenced line; a rewritten
path; a finding or an exit code the flag changed; a new key on exit 2; a value form of the flag that SC accepts.
**Check.**
- 11a EDGES with `--design D1 --design D2 --edges`: exit 1,
  `elements == {"E-ACME-01": D1, "E-ACME-02": D1, "E-ACME-03": D1, "E-ACME-04": D2}` and
  `cites == {"R-ACME-01": ["E-ACME-01", "E-ACME-04"], "R-ACME-02": ["E-ACME-02", "E-ACME-99"], "R-ACME-03": []}`.
- 11b The design flags swapped (`--design D2 --design D1`): `elements["E-ACME-02"]` equals D2's token; the other
  three entries and `cites` equal 11a's.
- 11c WHOLE's pair: exit 0, `elements` maps both ids to `docs/design/widget-design.md`, and
  `cites == {"R-ACME-01": ["E-ACME-01"], "R-ACME-02": ["E-ACME-02"]}`.
- 11d Same as the no-flag run, for 11a, 11b and 11c: exit code, stderr bytes and `findings` equal the no-flag
  run's. The test parses both stdouts with an order-keeping hook, drops the two keys, and compares the two pair
  lists with `==`. It asserts first that both new keys exist.
- 11e Flag position (first token, between `--spec` and `--design`, last token): three byte-identical stdouts.
- 11f Consistency on EDGES. T-PRE: the no-flag `findings` hold the codes `no_element_cited`, `unknown_element` and
  `uncited_element`. Then: R-ACME-03 maps to `[]`; E-ACME-99 sits in a cites list and outside `elements`;
  E-ACME-03 sits in `elements` and in no cites list.
- 11g Exit 2: the zero-requirements spec with `--edges` gives stdout bytes equal to the no-flag run's, with neither
  new key in them.
- 11h Bad forms (T-COUNT: 4) on the green pair: `--edges --edges` · `--edges=1` · `--edges=` · `--edges x`. Each:
  exit 2, stdout empty, and stderr's first line equals the first stderr line of SC0 run with no args.
- 11i Path as given: with the design doc passed as `./docs/design/widget-design.md`, every `elements` value equals
  that token byte for byte.
- 11j Key order: `list(cites)` equals `requirement_ids` on EDGES and on a spec whose blocks stand in the order
  R-ACME-02, R-ACME-01.

**B_f.** Observations: no `cites` key (11a) · `R-ACME-02` mapped to `["E-ACME-02"]`, the undefined id dropped
(11a) · `R-ACME-01` mapped to three entries (11a) · `E-ACME-03` inside a cites list, a fenced line read (11f) · an
absolute path in `elements` (11i) · `E-ACME-02` mapped to D2 in 11a · exit 0 on EDGES where the no-flag run exits 1
(11d) · a shorter `findings` list with the flag (11d) · `elements` on the zero-requirements run (11g) · `--edges=1`
accepted (11h) · no key for `R-ACME-03` (11a) · cites keys sorted where the spec order differs (11j) · `E-ACME-02`
still mapped to D1 after the swap (11b) · an empty `elements`, or both element ids under each requirement, on
WHOLE's pair (11c) · a stdout that differs when the flag stands first (11e).
**B_o.** 11c.
**Tautology notes.** T10: the expected maps come from the fixture text by hand, never from SC. T2: 11f demands the
three finding codes first, so the fixture really holds an uncited, an undefined and a missing cite. T3: whole-map
`==`. Raw cites (undefined ids kept) and the single use of the flag stand as defaults of question 13; TR, not SC,
drops an undefined id (C-TRAIL-12).
**Today.** Red: SC refuses `--edges` (exit 2).

#### C-TRAIL-12 · Edges come from the four artifacts only

**Covers.** E-TRAIL-03 (derivation; no caller value).
**Predicate.** One run computes the derived edge set D from four reads and from nothing else: (1) SC's `--edges`
answer for the call's spec and design docs; (2) the map's `claims.<id>.covers`; (3) the map's `claims.<id>.tests`;
(4) the handoff's `test_files[*].path`, joined to the one commit that the latest passed `codebase` row names in its
report. No link row, no flag, no variable and no other key of these files adds or removes an edge. A claim row with
no `covers` key or no `tests` key counts as an empty list. Ids compare as exact strings. A pair that shows twice
counts once. A cited element id that no design doc defines and a covered requirement id that the spec lacks add no
node and no edge. SC's exit 1 (findings) still feeds edges; only SC's exit 2, an unparseable stdout, or a missing or
mistyped `elements` or `cites` key gives `EDGE_SOURCE_UNREADABLE` with the source `spec_edges` (C-TRAIL-16).
**Formal.** `D = {element:e → requirement:r : e ∈ cites[r] ∧ e ∈ elements} ∪ {requirement:r → claim:c : r ∈
claims[c].covers ∧ r ∈ requirement_ids} ∪ {claim:c → test:t : t ∈ claims[c].tests} ∪ {test:t → commit:H : t ∈
paths(handoff.test_files)}`.
**Scope.** WHOLE, THREE, FAN, TWO-DOCS and the variants named in the rows, each after GREEN7.
**Min class.** E4 for 12a; E3 + E1 for the other rows.
**Violation.** An edge no artifact states; an artifact edge gone missing; an undefined id that inflates `nodes`; a
doubled pair counted twice; an edge taken from the claims doc, the link table or a caller value.
**Check.**
- 12a A green `drive` on WHOLE, THREE, FAN and TWO-DOCS: the set of `(from_kind, from_id, to_kind, to_id)` over
  the run's link lines equals the edge set the test writes down from its own build table, and the line count
  equals 8, 12, 9 and 8.
- 12b A forged well-formed row adds nothing. After GREEN7 on WHOLE:
  `LG --repo @REPO@ --slug widget link --from element:E-ACME-09 --to requirement:R-ACME-09 --pin trail/1:<64 zeros>`.
  Then `derive` reads `TRAIL_OK` with the counts (9, 8), and `elements` holds exactly the two WHOLE ids.
- 12c The map decides. The map's C-ACME-02 row holds `"covers": []` while the claims doc keeps its
  `Covers: R-ACME-02` line: token `ORPHAN`, records `{requirement, R-ACME-02, down, claim}` and
  `{claim, C-ACME-02, up, requirement}`, `edges` 7.
- 12d Undefined cite: R-ACME-01's block also cites E-ACME-99. Counts (9, 8), `TRAIL_OK`, no key `E-ACME-99` in
  `elements`.
- 12e A `covers` id outside the spec (`R-ACME-77` added to the C-ACME-01 row): counts (9, 8), `TRAIL_OK`.
- 12f Doubles count once. The C-ACME-01 row lists its test path twice and R-ACME-01 twice, and R-ACME-01's block
  cites E-ACME-01 twice: counts (9, 8), and a green `drive` writes 8 link lines.
- 12g Extra keys change nothing. Each claim row also holds `title` and `known_bad`, the map holds a second top
  key, and the handoff holds more top keys: the report equals 01e's literal with this repo's H.
- 12h Exact strings. The map's C-ACME-02 row holds `"covers": ["r-acme-02"]`: token `ORPHAN` with the two records
  of 12c.
- 12i Real shapes. The test builds the map with CC (`--map-out`, `--spec`) and the handoff with WH from WHOLE's
  files. It may add what the two tools demand (pin lines, test ids, a fixtures folder or `--no-fixtures`) and may
  not edit their output. Result: `TRAIL_OK` with the counts (9, 8).
- 12j Findings still feed edges. Fixture 21c (SC exits 1 there) yields its `ORPHAN` record and never
  `EDGE_SOURCE_UNREADABLE`.
- 12k No caller value. On fixture 21a, one run per variable `TRAIL_EDGES`, `TRAIL_EXTRA_EDGE` and `TRAIL_COMMIT`
  (each set to `claim:C-ACME-02>test:tests/test_widget_b.py` or to H) gives stdout equal to the plain run's.

**B_f.** Observations: 9 link lines on WHOLE, one of them from `element:E-ACME-09` (12a, 12b) · `TRAIL_OK` on 12c
(the claims doc read in place of the map) · `nodes` 10 on 12d or 12e · 9 link lines on 12f · `EDGE_SOURCE_UNREADABLE`
on 12g or 12i · `TRAIL_OK` on 12h (ids folded to one case) · `EDGE_SOURCE_UNREADABLE` on fixture 21c (12j) ·
`edges` 8 on 12k.
**B_o.** The four edge sets of 12a.
**Tautology notes.** T10: the expected edge sets come from the test's build table, never from TR's report or the
link table. T15: 12i guards against a map or handoff shape that only this doc's hand-written fixtures share. T2: 12a
asserts the line count next to the set equality, so an empty set fails. Residual: TR trusts the map; a map that
disagrees with its claims doc, or that names a requirement the spec lacks, falls to the `test` stage's checker
(section 3.2).
**Today.** Red: no TR.

#### C-TRAIL-13 · A green `drive` writes one link row per edge, and a second run writes none

**Covers.** E-TRAIL-03 (link rows). Brief: idempotency.
**Predicate.** A `drive` whose derive exits 0 appends, after its gate line, one link line per derived edge that
lacks a line with the same key `(slug, from_kind, from_id, to_kind, to_id, pin)`, each with the pin of C-TRAIL-17.
A second `drive` on unchanged bytes appends one gate line and no link line. `links_written` equals the count of
link lines the run appended. An older well-formed line with another pin stays as history and yields no finding.
**Formal.** `new_links(run) = {(slug, e, pin(e)) : e ∈ D} \ table_before(run)` · `links_written = |new_links(run)|`.
**Scope.** WHOLE, TWO-DOCS, the slugs `widget` and `gadget`.
**Min class.** E4 (row reader) + E1.
**Violation.** A doubled line; a missing line; a rewritten line; a `links_written` value that disagrees with the
ledger; a link line that precedes its run's gate line.
**Check.**
- 13a Run 1 on WHOLE: the jsonl gains 9 lines, 1 `gate` line and then 8 `link` lines. Each link line holds `slug`
  `widget`, a `pin` that matches `^trail/1:[0-9a-f]{64}$`, and the key set of a control line that the test writes
  through `LG link` on another ledger. `links_written == 8`.
- 13b Run 2 on unchanged bytes: exactly 1 new line, a `gate` line with `status` `pass`. `links_written == 0`.
- 13c A new pin gives a new line. Append one line of prose to `docs/design/widget-design.md`, run GREEN7, run
  `drive`: `pass`, 2 new link lines (the two element → requirement edges, each with a new pin), 10 link lines in
  total, the first 8 byte-identical to before. On TWO-DOCS with only `docs/design/widget-extra.md` edited: 1 new
  link line.
- 13d After 13c `derive` reads `TRAIL_OK` with `detail == []`: the two older lines yield no finding.
- 13e Order: in each run of 13a and 13c the gate line precedes every link line of that run.
- 13f `links_written` equals the row reader's count of new link lines in 13a, 13b and 13c (8, 0, 2).
- 13g The key holds the slug. After 13a, GREEN7 under `gadget` and `drive --slug gadget` on the same repo append 8
  link lines with `slug` `gadget`.

**B_f.** Observations: 16 link lines after run 2 (13b) · 7 link lines after run 1 (13a) · `links_written` 8 on run
2 (13f) · 0 new lines in 13c, a key without the pin · `PIN_STALE` or `LINK_HAND_WRITTEN` in 13d · 0 new lines in
13g, a key without the slug · a link line above its gate line (13e) · a link line with a key set other than the
control line's (13a).
**B_o.** 13a, then 13b.
**Tautology notes.** E0: `links_written` comes from TR, so 13f checks it against the row reader. T2: 13b alone
passes on a TR that never writes a link, so 13a must hold first on the same repo. 13c tells "skip by ends" from
"skip by ends and pin". The gate-before-links order stands as a default of question 13.
**Today.** Red: no TR.

#### C-TRAIL-14 · A red run writes no link row, and no run rewrites the ledger

**Covers.** E-TRAIL-02 (no link row on a stop), E-TRAIL-03 (rows only on green), E-TRAIL-01 (`derive` writes
nothing). Brief: append-only ledger.
**Predicate.** (a) `derive` writes nothing: the ledger bytes (0.1), every file of the working tree, HEAD and all
refs stay as they stood. (b) A `drive` whose derive exits 1 appends exactly one line, a `fail` gate line, and no
link line. (c) A refused call appends nothing. (d) No run changes or drops an earlier line: the jsonl before the
run equals a byte prefix of the jsonl after it. (e) The two stores stay in step: after any run a control GP call
does not answer `ledger_stale`.
**Formal.** `jsonl_after[: len(jsonl_before)] = jsonl_before` for every run · `red(run) ⟹ Δlink = 0 ∧ Δgate = 1`.
**Scope.** WHOLE, the eight red fixtures of row 02a, fixture 21a.
**Min class.** E4.
**Violation.** A link line after a red run; a shorter or edited jsonl; a new file in the tree after `derive`; a
moved ref; `ledger_stale` on the control call.
**Check.**
- 14a `derive` on WHOLE and on each red fixture of 02a (T-COUNT: 9). Before and after, the test compares the
  ledger bytes, the sorted list of `(path, sha256)` over every file outside `.git`, `git rev-parse HEAD` and
  `git for-each-ref`. All four stay equal.
- 14b A fresh repo with fixture 21a: `drive` exits 1, the jsonl gains 1 line (`gate`, `fail`), and 0 link lines
  exist.
- 14c A green `drive` on WHOLE (8 link lines), then the fault of 21a, GREEN7 and `drive`: 1 new `gate` line with
  `fail`, 0 new link lines, and the old jsonl equals a byte prefix of the new one.
- 14d Refused calls (`drive` with the slug `-x`, with `--accept`, with a missing handoff file): equal ledger
  bytes.
- 14e After each `drive` of 13a, 13b, 14b and 14c, a GP call for the stage `trail-control` with one input and the
  stub `ok` answers exit 0 and never `ledger_stale`.
- 14f Every line a `drive` appends holds `op` `gate` or `link`, and the run adds no other file to `.truth/`.

**B_f.** Observations: 7 link lines after 14b (the whole edges written under a red verdict) · a jsonl whose first
line changed (14c) · a jsonl shorter than before (14c) · a file `.truth/trail-cache.json` after `derive` (14a) · a
moved branch ref (14a) · `ledger_stale` on 14e (a row written to one store only) · a gate line appended by a
refused call (14d) · an appended line with `op` `note`, or a file `.truth/trail.lock` left after `drive` (14f).
**B_o.** The nine lines of 13a.
**Tautology notes.** T5: the row reader and the byte-prefix compare read the files, never TR's answer. The test's
own `git status` may refresh the index, so 14a leaves `.git` bytes out and compares HEAD and the refs. T2: 14b
asserts the one new gate line, so a run that wrote nothing fails too.
**Today.** Red: no TR.

#### C-TRAIL-15 · A link row whose pin lacks `trail/1:` reads `LINK_HAND_WRITTEN` and stays red

**Covers.** E-TRAIL-03 (hand-written rows; design question 2).
**Predicate.** Every link row of the call's slug whose `pin` does not start with the exact bytes `trail/1:` yields
one `LINK_HAND_WRITTEN` record `{token, row_id, pin}`: `row_id` = the line's `id`, `pin` as stored (`null` when the
row holds none), records in ascending `row_id` order. Such a row never enters the walk: it adds no node, no edge
and no element word, and it cures no orphan. No later `drive` under that slug clears the word. A row of another
slug never counts.
**Formal.** `HW = {l ∈ link rows : l.slug = slug ∧ ¬startswith(l.pin, "trail/1:")}` · `HW ≠ ∅ ⟹ exit = 1`.
**Scope.** WHOLE after a green `drive`, fixture 21a, the slugs `widget` and `gadget`.
**Min class.** E3 + E1; E4 for 15d.
**Violation.** `TRAIL_OK` with such a row in the table; a count or an element word the row changed; an orphan it
hid; a `pass` row on a later `drive`.
**Check.**
- 15a After a green `drive` on WHOLE:
  `LG --repo @REPO@ --slug widget link --from element:E-ACME-01 --to requirement:R-ACME-01 --pin deadbeef`. Then
  `derive`: exit 1, token `LINK_HAND_WRITTEN`,
  `detail == [{"token": "LINK_HAND_WRITTEN", "row_id": <that line's id>, "pin": "deadbeef"}]`, counts (9, 8),
  `orphans == []`, both elements `traced`, `commit` H.
- 15b Pin variants, one repo each (T-COUNT: 7): no `--pin` flag (record `pin` `null`) · `TRAIL/1:<64 hex>` · one
  space before `trail/1:<64 hex>` · `trail/2:<64 hex>` · `trail/1` · `trail/1<64 hex>` · `trail:1:<64 hex>`. Each
  gives one record whose `pin` equals what the row reader shows.
- 15c Two hand rows give two records in `row_id` order.
- 15d The red stays. After 15a two `drive` runs give two `fail` rows and 0 new link lines, though a well-formed
  row for the same ends sits in the table. GREEN7 under `gadget` plus `drive --slug gadget` on the same repo reads
  `pass`, while `--slug widget` still reads `LINK_HAND_WRITTEN`.
- 15e Slug scope: a hand row written under `--slug gadget` leaves `derive --slug widget` at `TRAIL_OK`.
- 15f No cure. Fixture 21a plus a hand row `--from claim:C-ACME-02 --to test:tests/test_widget_b.py --pin
  deadbeef`: `detail` holds the `LINK_HAND_WRITTEN` record, then the two `ORPHAN` records of 21a; `token` reads
  `LINK_HAND_WRITTEN`; `edges` 7.
- 15g Ends outside the derived set: `--from element:E-ACME-09 --to requirement:R-ACME-09 --pin x` gives one
  record, the counts (9, 8) and no key `E-ACME-09` in `elements`.
- 15h Any two kinds: `--from element:E-ACME-01 --to commit:<H> --pin x` gives one record, and the counts stay
  (9, 8).

**B_f.** Observations: `TRAIL_OK` on 15a · `PIN_MALFORMED` on the `trail/2:` row (15b) · no record for the row
without a pin (15b) · `edges` 9 on 15a or 15g · `TRAIL_OK` and `edges` 8 on 15f · a `pass` row on the second
`drive` of 15d · `LINK_HAND_WRITTEN` on 15e · records in reversed order (15c) · no record, or the counts (9, 9),
on the element → commit row (15h).
**B_o.** WHOLE's green `drive`: 8 well-formed rows and `TRAIL_OK`.
**Tautology notes.** T7: 15e hands TR a row that looks right under another slug. The prefix rule splits the two
pin words: no `trail/1:` prefix gives `LINK_HAND_WRITTEN`; the prefix with a bad tail gives `PIN_MALFORMED`
(C-TRAIL-20, question 11). A forged row with a well-formed pin shows neither word and still cures nothing
(C-TRAIL-22).
**Today.** Red: no TR.

#### C-TRAIL-16 · An edge source that fails to read stops the run with `EDGE_SOURCE_UNREADABLE`

**Covers.** E-TRAIL-03 (unreadable source), E-TRAIL-01 (the word). Brief: bad input.
**Predicate.** With SEVEN green, TR reads the edge sources. Each source that fails to read yields one record
`{token, source}` in the source order of 0.4. The source `commit_path` yields one record per locked test path that
`git show <commit>:<path>` fails to read, in `test_files` order, each with `path`; such records show only when the
handoff and the codebase report both read. One record or more stops the run: exit 1, token
`EDGE_SOURCE_UNREADABLE`, `nodes` 0, `edges` 0, `orphans` `[]`, `elements` `{}`, `commit` `null`; `drive` writes a
`fail` row and no link row. A source that reads fine with an empty list never gets this word: it reaches stage iv.
From the handoff TR reads only `test_files[*].path`; an entry without `sha256` reads fine. A missing top key
(`claims`, `test_files`, `commit`), a wrong type and a path that breaks the form of 0.3 each count as unreadable.
**Scope.** WHOLE with one faulted file, then GREEN7 over the faulted files. When a faulted map or handoff no longer
names the test files, GREEN7 keeps WHOLE's input lists.
**Min class.** E3 + E1; E4 for 16i.
**Violation.** `TRAIL_OK`, `ORPHAN` or `TRAIL_EMPTY` on a broken source (bad input dropped in silence); a count
above 0; a link row; a traceback in place of the report.
**Check.** Each row asserts exit 1, an empty stderr and the whole report with `==`.
- 16a Map, source `map` (T-COUNT: 10): the bytes `{not json` · `[]` · `{}` · `{"claims": []}` ·
  `{"claims": {"C-ACME-01": 5}}` · `tests` as the string `"tests/test_widget_a.py"` · `tests` holding `5` ·
  `covers` as the string `"R-ACME-01"` · `covers` holding `5` · a `tests` entry `../x.py`.
- 16b Handoff, source `handoff` (T-COUNT: 7): `{not json` · `[]` · `{}` · `{"test_files": "x"}` ·
  `{"test_files": [5]}` · an entry with no `path` · an entry whose `path` reads `/abs/x.py`.
- 16c Codebase report, source `codebase_report` (T-COUNT: 6): the `codebase` stub prints `not json` · `[]` · `{}` ·
  `{"commit": "abc"}` · `{"commit": "<40 upper-case hex>"}` · `{"commit": null}`.
- 16d Commit paths, source `commit_path`. (1) The stub names `0123456789abcdef0123456789abcdef01234567` (no such
  object): two records, `tests/test_widget_a.py` then `tests/test_widget_b.py`. (2) A repo with two commits, H1
  made before `tests/test_widget_b.py` existed and H after it; the stub names H1: one record with `path`
  `tests/test_widget_b.py`.
- 16e Spec edges, source `spec_edges`: a spec with zero requirement blocks (SC exits 2): one record.
- 16f Stage order: the `{not json` map plus a missing `codebase` row gives `UPSTREAM_NOT_GREEN` only.
- 16g Two sources: the `{not json` map plus the handoff `[]` give two records, `map` then `handoff`, and no
  `commit_path` record.
- 16h Reads fine, lands in stage iv. (1) The map `{"claims": {}}`: exit 1, token `ORPHAN`, four records
  (`R-ACME-01` down, `R-ACME-02` down, `tests/test_widget_a.py` up, `tests/test_widget_b.py` up; neighbour `claim`
  in all four), `nodes` 7, `edges` 4, both elements `broken`. (2) The map with `"C-ACME-01": {}`: token `ORPHAN`,
  records `{requirement, R-ACME-01, down, claim}`, `{claim, C-ACME-01, down, test}`,
  `{claim, C-ACME-01, up, requirement}` and `{test, tests/test_widget_a.py, up, claim}`; `nodes` 9, `edges` 6;
  E-ACME-01 `broken`, E-ACME-02 `traced`.
- 16i `drive` on the first fixture of 16a: a `fail` row whose report parses to the token `EDGE_SOURCE_UNREADABLE`,
  and 0 link lines.

**B_f.** Observations: `TRAIL_OK` with `nodes` 4 on `{"claims": []}` (16a) · the token `ORPHAN` on the `{not json`
map (16a) · exit 2 with a traceback on `tests` holding `5` (16a) · `commit` H1 in a 16d report · one record on 16d
(1) · `source` `map` on 16e · `EDGE_SOURCE_UNREADABLE` on 16h (1) · `TRAIL_OK` on 16h (1) · a `commit_path` record
on 16g · a link line on 16i · `UPSTREAM_NOT_GREEN` on a 16a row (the fixture method skipped) · the token `ORPHAN`
on the handoff `{"test_files": [5]}` (16b) · `PIN_STALE`, or `TRAIL_OK` on the upper-case value, in place of the
`codebase_report` record (16c) · an `EDGE_SOURCE_UNREADABLE` record beside or in place of the upstream one (16f).
**B_o.** WHOLE reads `TRAIL_OK`; 16h shows that an empty but readable source takes another path.
**Tautology notes.** T2: the faulted file gets fresh rows, so `UPSTREAM_NOT_GREEN` cannot mask the word, and each
row asserts that `detail` holds no upstream record (0.6). T3: the whole-report `==` pins the zero counts. 16h fences
both wrong readings, "empty means unreadable" and "empty means fine". The design also allows a stub reader for this
word; these rows fault real files (R4) and need no second seam. A codebase report that carries a stderr block stays
outside this claim.
**Today.** Red: no TR.

### 1.4 Pins (E-TRAIL-04, E-TRAIL-05)

The four claims of this section share one table (design E-TRAIL-04) and five words.

| Edge kind | Upstream file | Downstream stage |
|---|---|---|
| element → requirement | the design doc that defines the element | `spec` |
| requirement → claim | the spec | `claim` |
| claim → test | the claims doc | `test` |
| test → commit | the locked test file | `handoff` |

- **Latest passed row** of a stage = among the gate rows of the slug and stage with status `pass`, the one with the
  highest row id. With stage i green it equals the latest row.
- **Recorded value** of an edge = the `sha256` that the decoded `inputs` of the latest passed row of the edge's
  downstream stage hold for the edge's upstream path (the repo-relative name as GP stores it). No entry for the
  path: the edge holds no recorded value.
- **Pin** of an edge = `trail/1:` + its recorded value.
- **Per-edge order** (question 11): no recorded value ⇒ `PIN_UPSTREAM_MISSING` and nothing else for that edge ·
  else a recorded value that fails a full match of `[0-9a-f]{64}` ⇒ `PIN_MALFORMED` and nothing else · else a
  read that differs ⇒ `PIN_STALE`. One edge never yields two pin records.
- A pin record leaves the derived edge set alone: `nodes` and `edges` keep the counts the same repo shows without
  the fault.

Rows marked "seam" switch off stage i only (0.7). Design E-TRAIL-05 names the reason: with stage i on, an edit of a
design doc, of the spec or of the claims doc reads `UPSTREAM_NOT_GREEN` first.

#### C-TRAIL-17 · A pin holds the sha256 that the downstream stage's latest passed row recorded for the upstream file

**Covers.** E-TRAIL-04.
**Predicate.** Every link row that `drive` writes carries, as `pin`, the pin of its edge: the prefix `trail/1:`
plus the recorded value. No caller value, no `sha256` field of the handoff file's own `test_files` list, no row of
another stage and no hash taken "now" in place of the recorded one ever supplies it.
**Formal.** `for each link row L of a green drive: L.pin == "trail/1:" + rec(stage(L), upstream(L))`, where
`rec(s, p)` = the `sha256` of path `p` in the decoded `inputs` of the latest passed row of stage `s`.
**Scope.** `drive` on WHOLE and TWO-DOCS, plus the row history of 17f; every link row of the run (T-COUNT).
**Min class.** E4 (ledger lines through the row reader) + E1.
**Violation.** A pin that equals another file's digest, the handoff file's listed digest, a digest of the file now
where the latest passed row recorded another one, or any text outside `trail/1:` + 64 lowercase hex digits.
**Check.**
- 17a WHOLE, green `drive`: the eight link lines hold these pins (T-COUNT: 8, T-EXACT per line): both
  element → requirement lines `trail/1:` + sha256(design doc) · both requirement → claim lines `trail/1:` +
  sha256(spec) · both claim → test lines `trail/1:` + sha256(claims doc) · each test → commit line `trail/1:` +
  the sha256 of its own test file. Two oracles per pin, and both must agree with the line: the test's own
  `hashlib` digest of the fixture file, and the value the row reader shows for that path in the decoded `inputs`
  of the latest passed row of the table's stage.
- 17b T-PRE for 17a: the five digests (design doc, spec, claims doc, test a, test b) differ pairwise, so one value
  on every line fails.
- 17c TWO-DOCS, green `drive`: the two element → requirement pins differ, and each equals the digest of the doc
  that defines its element.
- 17d The handoff file's own digests play no part: WHOLE whose handoff lists 64 zeros as `sha256` for
  `tests/test_widget_a.py`, then GREEN7 and `drive`: exit 0, `TRAIL_OK`, and both test → commit pins equal the
  digests the test computes from the two test files.
- 17e Form: each pin of 17a and 17c matches `trail/1:[0-9a-f]{64}` in full (`re.fullmatch`).
- 17f Latest passed, not latest (seam): after GREEN7 with design bytes A the test appends one prose line (bytes
  B) and writes one more `spec` row through GP with a stub that exits 1. T-PRE: the row reader shows a `pass` row
  that records sha256(A), then a `fail` row that records sha256(B). `derive`: exit 1, token `PIN_STALE`, two
  records, one per element → requirement edge, each with `pinned` sha256(A) and `now` sha256(B).

**B_f.** Observations: a test → commit pin equal to the handoff file's listed digest (17d) · one pin value on all
eight lines (17b) · a pin without the prefix, or with upper-case hex (17e) · `TRAIL_OK` on 17f, or `pinned`
sha256(B) there (the latest row read in place of the latest passed row) · seven lines checked where eight exist
(17a) · a requirement → claim line pinned with sha256(design doc) (17a) · one pin value on both
element → requirement lines of TWO-DOCS (17c).
**B_o.** WHOLE and TWO-DOCS after a green `drive` hold the pins of 17a and 17c.
**Tautology notes.** T10: on a green run the recorded value and the disk digest agree by stage i, so 17a alone
cannot tell "recorded" from "hashed now"; 17f, row 19a and the rows of the next claim separate the two. T-OWN: the
test hashes the fixture files itself and reads rows through the row reader, never from TR's stdout. T2: T-COUNT
pins eight lines, and an empty link table reads red. T12: 17b keeps one echoed value from passing.
**Today.** Red: no TR.

#### C-TRAIL-18 · A recorded value that differs from the upstream file now reads `PIN_STALE`, never pass

**Covers.** E-TRAIL-04 (the second read), E-TRAIL-05.
**Predicate.** For each derived edge with a well-formed recorded value R, TR hashes the upstream file in the
working copy (D); for a test → commit edge it also hashes the bytes of `git show <commit>:<path>` (G). `D != R`,
or on a test → commit edge `G != R`, yields exactly one record `{token, edge, pinned, now}`: `pinned` = R, and
`now` = D when `D != R`, else G. Both fields hold 64 lowercase hex digits with no prefix. The run exits 1, `drive`
writes a `fail` row and no link row, and no flag refreshes a pin (C-TRAIL-09 lists the refused ones).
**Formal.** `stale(e) ⇔ D(e) ≠ R(e) ∨ (e = test → commit ∧ G(e) ≠ R(e))`; `stale(e) ⇒ exit = 1 ∧ record(e) ∈ detail`.
**Scope.** All four edge kinds. The run runtime reaches the word only through the commit read (18a); the seam
reaches the other reads (18b to 18g). Question 11 holds two defaults used here: both reads apply to a
test → commit edge, and the working-copy read reports first.
**Min class.** E3 + E1; E4 for 18h.
**Violation.** Exit 0 or `TRAIL_OK` while a read differs · a record with `now` equal to `pinned` · two records for
one edge · the word on an edge whose reads agree.
**Check.**
- 18a Commit read, no seam. WHOLE, where H holds bytes Y for `tests/test_widget_a.py`, reads `TRAIL_OK` after
  GREEN7 (T-PRE). The test then commits bytes X for that file as H2, writes Y back to the working copy, and runs
  GREEN7 with the `code` stub naming H2 and H2's tree. T-PRE with the test's own git and `hashlib` calls:
  `git show H2:tests/test_widget_a.py` hashes to sha256(X), the working copy to sha256(Y), X differs from Y, and
  the latest `handoff` row records sha256(Y). `derive`: exit 1, and the whole report equals
  `{"schema": "truth-trail-report/1", "token": "PIN_STALE", "detail": [{"token": "PIN_STALE", "edge":
  {"from": "test:tests/test_widget_a.py", "to": "commit:<H2>"}, "pinned": "<sha256(Y)>", "now": "<sha256(X)>"}],
  "nodes": 9, "edges": 8, "orphans": [], "elements": {"E-ACME-01": "broken", "E-ACME-02": "traced"},
  "commit": "<H2>"}`.
- 18b Design doc, seam: after GREEN7 the test appends one prose line to the design doc. `derive`: exit 1, token
  `PIN_STALE`, `detail` holds exactly two records (E-ACME-01 → R-ACME-01, then E-ACME-02 → R-ACME-02), each with
  `pinned` the old digest and `now` the new one; both elements read `broken`. TWO-DOCS with only
  `docs/design/widget-extra.md` edited: one record, on E-ACME-02's edge; E-ACME-01 reads `traced`.
- 18c Spec, seam: one line-break byte appended to the spec: exactly two records, on the requirement → claim edges.
- 18d Claims doc, seam: one line-break byte appended to the claims doc: exactly two records, on the claim → test
  edges.
- 18e Control without the seam: each edit of 18b, 18c and 18d through the run runtime: exit 1, token
  `UPSTREAM_NOT_GREEN`, and `detail` holds no `PIN_STALE` record (stage i stops first; design E-TRAIL-05).
- 18f Working-copy read of a test file, seam: after GREEN7 the test appends one byte to `tests/test_widget_b.py`
  on disk only (the commit keeps the old bytes): one record, on `test:tests/test_widget_b.py` → `commit:<H>`,
  `pinned` the old digest, `now` the disk digest.
- 18g Both reads differ, seam: the fixture of 18a with the working copy then set to bytes Z (recorded Y, commit X,
  disk Z): exactly one record for the edge, `pinned` sha256(Y), `now` sha256(Z).
- 18h Row: `drive` on 18a: exit 1, one `fail` row whose report token reads `PIN_STALE`, `links_written` 0, and no
  new link line.

**B_f.** Observations: `TRAIL_OK` on 18a (the commit read skipped, or HEAD's working tree hashed in its place) ·
`now` equal to `pinned` · `pinned` carrying the `trail/1:` prefix · two records on 18g · `PIN_STALE` on 18e · a
record on the untouched edge of 18a or of the TWO-DOCS row · a `pass` row or a link line on 18h · `commit` H where
the report must name H2 · `TRAIL_OK` under the seam on 18b, 18c, 18d or 18f (the working copy never hashed) · one
record where two edges share the edited file (18b, 18c, 18d) · `now` equal to the commit's digest on 18f.
**B_o.** WHOLE before the H2 commit reads `TRAIL_OK` (T-PRE of 18a); after the fresh `codebase` row of row 09e the
same repo reads `TRAIL_OK` again.
**Tautology notes.** T7: 18a names H2 through the `codebase` row, so a TR that hashes the working tree alone reads
green and fails the row. T5: the test computes sha256(X), sha256(Y) and sha256(Z) itself. T2: T-EXACT on `detail`
pins the record count. T8: stage i reads green in 18a by construction (the working copy matches every recorded
input), so no fresh row hides the fault. The seam rows prove the compare, not the gate order; 18e proves the order.
**Today.** Red: no TR.

#### C-TRAIL-19 · A downstream row that records no input for the upstream file reads `PIN_UPSTREAM_MISSING`

**Covers.** E-TRAIL-05.
**Predicate.** For each derived edge with no recorded value, `detail` holds one record `{token, edge, stage, path}`:
`stage` names the edge's downstream stage and `path` the upstream file. TR fills the gap from no other stage's
row, from no disk hash and from no caller value. The run exits 1; `drive` writes a `fail` row and no link row.
**Formal.** `rec(stage(e), upstream(e)) = ⊥ ⇒ {PIN_UPSTREAM_MISSING, e, stage(e), upstream(e)} ∈ detail ∧ exit = 1`.
**Scope.** All four edge kinds, run runtime, no seam. Each fixture writes the named stage's row through GP with a
changed `--input` list (0.6, exception 3); the six other rows stay as GREEN7 writes them.
**Min class.** E3 + E1; E4 for 19g.
**Violation.** Exit 0 · a pin filled from the `spec-inspection`, `review`, `codebase` or trail row · a `PIN_STALE`
record for an edge with no recorded value · a record that names the wrong stage or path.
**Check.** T-PRE for every row: the row reader shows no entry for the path in the decoded `inputs` of the named
stage's latest passed row, while another stage's row still holds one (so "any row will do" reads red); `detail`
holds no `UPSTREAM_NOT_GREEN` record.
- 19a `spec` row without the design doc: exit 1, token `PIN_UPSTREAM_MISSING`, and `detail` equals exactly two
  records: `{"token": "PIN_UPSTREAM_MISSING", "edge": {"from": "element:E-ACME-01", "to":
  "requirement:R-ACME-01"}, "stage": "spec", "path": "docs/design/widget-design.md"}`, then the same for
  E-ACME-02 → R-ACME-02. Counts (9, 8); both elements read `broken`.
- 19b `claim` row without the spec: two records, on the requirement → claim edges, `stage` `claim`, `path`
  `docs/specs/widget-spec.md`.
- 19c `test` row without the claims doc: two records, on the claim → test edges, `stage` `test`, `path`
  `docs/specs/widget-claims.md`.
- 19d `handoff` row without `tests/test_widget_a.py`: one record, edge `test:tests/test_widget_a.py` →
  `commit:<H>`, `stage` `handoff`, `path` `tests/test_widget_a.py`; E-ACME-01 `broken`, E-ACME-02 `traced`.
- 19e TWO-DOCS, `spec` row without `docs/design/widget-extra.md` only: one record, on E-ACME-02's edge; E-ACME-01
  reads `traced`.
- 19f Order with a stale read: 19d on the commit fixture of 18a: one `PIN_UPSTREAM_MISSING` record for the edge
  and no `PIN_STALE` record for it.
- 19g Row: `drive` on 19a: exit 1, one `fail` row whose report token reads `PIN_UPSTREAM_MISSING`,
  `links_written` 0, and no new link line.

**B_f.** Observations: `TRAIL_OK` on 19a (the pin taken from the `spec-inspection` row) · `stage`
`spec-inspection` in a record · a `PIN_STALE` record on 19f · two records on 19e · a `pass` row on 19g · a `path`
that holds an absolute name · `TRAIL_OK` on 19b, 19c or 19d (the pin taken from a later stage's row) · `stage`
`spec` in a 19b record, or `stage` `claim` in a 19c record · two records on 19d.
**B_o.** GREEN7 with the full `--input` lists reads `TRAIL_OK` on the same repo (T-PRE, run before the fault).
**Tautology notes.** T2: the T-PRE shows the entry absent from the named row and present in another, so the
fixture cannot pass through a missing file. T13: the row reader, not TR, proves what the row holds. T3: T-EXACT on
`detail`. Residual (3.2): an arg path spelled another way than GP's stored name (a `./` prefix) may read
`PIN_UPSTREAM_MISSING`; red, never a wrong green.
**Today.** Red: no TR.

#### C-TRAIL-20 · A pin with the prefix `trail/1:` and a bad tail reads `PIN_MALFORMED`, and the row cures nothing

**Covers.** E-TRAIL-04 ("A pin in any other shape reads `PIN_MALFORMED`"), E-TRAIL-05.
**Predicate.** (a) Every link row of the slug whose pin starts with `trail/1:` and whose tail fails a full match
of `[0-9a-f]{64}` yields one record `{token, edge, pin, row_id}`: `edge` holds the row's two ends as stored and
`pin` the stored text. (b) An edge whose recorded value fails that match yields one record `{token, edge, pin}`
with `pin` = `trail/1:` + the recorded text and no `row_id` key. (c) No link row, well-formed or not, adds an edge
to the walk. The run exits 1. Under (a) the red stays for the slug, since the ledger only grows; the claim on
hand-written rows (1.3) states the same for its word.
**Formal.** `∀ link row L of the slug: prefix(L.pin) ∧ ¬fullmatch(tail(L.pin)) ⇒ {PIN_MALFORMED, ends(L), L.pin,
L.id} ∈ detail ∧ exit = 1`.
**Scope.** `derive` and `drive`; link rows of the called slug only (20h).
**Min class.** E3 + E1; E4 for 20e.
**Violation.** `TRAIL_OK` with such a row in the table · the word `LINK_HAND_WRITTEN` for a prefixed pin · a tail
check that accepts a trailing line break, upper-case hex or 63 digits · a later run that reads green.
**Check.** T-PRE for every row: the row reader shows the pin text as written.
- 20a The fixture of row 02a (after GREEN7, `LG --repo @REPO@ --slug widget link --from element:E-ACME-01 --to
  requirement:R-ACME-01 --pin trail/1:abc`): exit 1, token `PIN_MALFORMED`, and `detail` equals one record
  `{"token": "PIN_MALFORMED", "edge": {"from": "element:E-ACME-01", "to": "requirement:R-ACME-01"}, "pin":
  "trail/1:abc", "row_id": <that line's id>}`. Counts (9, 8); E-ACME-01 `broken`, E-ACME-02 `traced`.
- 20b Tail variants, one repo each (T-COUNT: 7), each yields the word and its record: 64 hex digits with one
  upper-case letter · 63 hex digits · 65 hex digits · 63 hex digits + `g` · the empty tail (`trail/1:`) · 64 hex
  digits + one trailing space · 64 hex digits + one line-break byte.
- 20c Ends outside the derived set (`--from element:E-ACME-09 --to requirement:R-ACME-09 --pin trail/1:abc`): one
  record with those ends, counts (9, 8), every element `traced`, exit 1.
- 20d A row on `requirement:R-ACME-02` → `claim:C-ACME-02`: E-ACME-02 `broken`, E-ACME-01 `traced`.
- 20e The red stays: on 20a two `drive` runs give two `fail` rows with the report token `PIN_MALFORMED` and no new
  link line. A green `drive` before the bad row changes nothing: eight good link lines, then the bad one, still
  read `PIN_MALFORMED`.
- 20f Recorded value, seam: in a ledger copy the test decodes the `inputs` of the latest `spec` line, sets the
  design doc's `sha256` to `abc`, encodes it back and rebuilds (0.6). `derive`: one record per
  element → requirement edge, `{token, edge, pin}` with `pin` `trail/1:abc` and no `row_id` key, and no
  `PIN_STALE` record for those edges.
- 20g Both table words: one row with the pin `deadbeef` plus the row of 20a: `detail` holds the `PIN_MALFORMED`
  record, then the `LINK_HAND_WRITTEN` record; `token` reads `PIN_MALFORMED`.
- 20h Another slug: the row of 20a written under `--slug gadget`: `derive --slug widget` reads `TRAIL_OK`.

**B_f.** Observations: `TRAIL_OK` on 20a · `LINK_HAND_WRITTEN` for the `trail/1:abc` row · no record on the
line-break variant (a `$` match in place of a full match) or on the upper-case variant (20b) · `edges` 9 on 20c
(the row counted as an edge) · a `pass` row on 20e · a `row_id` key on 20f · `token` `LINK_HAND_WRITTEN` on 20g ·
exit 1 on 20h · E-ACME-01 `broken`, or both elements `traced`, on 20d.
**B_o.** The same repo before the `link` call reads `TRAIL_OK` (T-PRE).
**Tautology notes.** T3: the claim names `re.fullmatch` because `$` accepts a trailing line break; 20b carries
that variant. T2: T-COUNT 7 on 20b, and each variant asserts its own record, never "some red". T5: the row reader,
not `LG log`, shows the pin. The prefix splits the two table words (question 11): no prefix gives
`LINK_HAND_WRITTEN`, the prefix with a bad tail gives this word. GP never writes a non-hex digest, so 20f needs
the ledger-copy edit; it guards the door that a hand-run `LG gate` row could open.
**Today.** Red: no TR.

### 1.5 The walk (E-TRAIL-06)

The walk reads the derived edge set D of one run (C-TRAIL-12) over the node set N of C-TRAIL-04, and nothing else.
Each kind looks one rank down and one rank up:

| Kind | `down` neighbour | `up` neighbour |
|---|---|---|
| element | `requirement` | none: rank 0 needs no `up` edge |
| requirement | `claim` | `element` |
| claim | `test` | `requirement` |
| test | `commit` | `claim` |
| commit | none: rank 4 needs no `down` edge | `test` |

Shorthand in the rows: `{claim, C-ACME-02, down, test}` stands for the record `{"token": "ORPHAN", "kind": "claim",
"id": "C-ACME-02", "missing": "down", "neighbour": "test"}`. Ta, Tb and Tc stand for `tests/test_widget_a.py`,
`tests/test_widget_b.py` and `tests/test_widget_c.py`. Every fixture of this section follows the fixture method
(0.6): edit WHOLE's files, run GREEN7 over the edited files, run TR. Where an edited map or handoff names fewer test
files than WHOLE, the seven rows keep WHOLE's `--input` lists; a file the fixture adds joins the lists that 0.6
gives it. Stage i then reads green and no pin word shows; each row proves both through its whole-report compare.

#### C-TRAIL-21 · A node with no edge on one side reads `ORPHAN`, down and up alike, and nothing waives it

**Covers.** E-TRAIL-06 (the walk in both directions; no exemption).
**Predicate.** In stage iv each node of N with a rank below 4 and no outgoing edge in D yields one record
`{token, kind, id, missing, neighbour}` with `missing` `"down"`, and each node with a rank above 0 and no incoming
edge in D yields one with `missing` `"up"`. `neighbour` names the kind on the empty side (table above). `detail`
holds exactly these `ORPHAN` records beside the records of other words, in the order of 0.4 (kind rank, then `id`
byte order, then `down` before `up`). One record or more gives exit 1; `drive` then writes a `fail` row and no link
row. No flag, variable, file, list, key, mark in an artifact or ledger row waives a node.
**Formal.** `down(n) ⇔ rank(n) < 4 ∧ ¬∃m: (n, m) ∈ D` · `up(n) ⇔ rank(n) > 0 ∧ ¬∃m: (m, n) ∈ D` ·
`ORPHAN records = {(n, down) : down(n)} ∪ {(n, up) : up(n)}` · `exit = 0 ⇒ no ORPHAN record`.
**Scope.** `derive` and `drive`, run runtime, no seam. WHOLE and FAN with the faults of the rows.
**Min class.** E3 + E1; E4 for 21k.
**Violation.** `TRAIL_OK` over a broken chain · a walk that looks one way only · exit 0 because every element reads
`traced` · a record for an id outside N · a mark that removes a record.
**Check.** Each row compares the whole report with `==` (T-EXACT) against a literal the test writes down, with
`commit` from the test's own `git rev-parse HEAD`. Each row names `detail`, the counts and `elements`; `orphans`
follows by row 04f and `token` reads `ORPHAN`. The rows cover all eight (kind, side) pairs of the table (T-COUNT: 8,
counted from the test's own literals). T-PRE for every row: the repo reads `TRAIL_OK` before the fault.
- 21a A claim loses its tests. The map's C-ACME-02 row holds `"tests": []`. Exit 1, and the report equals
  `{"schema": "truth-trail-report/1", "token": "ORPHAN", "detail": [{"token": "ORPHAN", "kind": "claim", "id":
  "C-ACME-02", "missing": "down", "neighbour": "test"}, {"token": "ORPHAN", "kind": "test", "id":
  "tests/test_widget_b.py", "missing": "up", "neighbour": "claim"}], "nodes": 9, "edges": 7, "orphans": [{"kind":
  "claim", "id": "C-ACME-02", "missing": "down", "neighbour": "test"}, {"kind": "test", "id":
  "tests/test_widget_b.py", "missing": "up", "neighbour": "claim"}], "elements": {"E-ACME-01": "traced",
  "E-ACME-02": "broken"}, "commit": "<H>"}`. No record names R-ACME-02. The same map with the `tests` key removed
  gives the same report.
- 21b Another claim still lists the file. The C-ACME-01 row lists Ta and Tb, the C-ACME-02 row holds `"tests": []`:
  one record, `{claim, C-ACME-02, down, test}`. Counts (9, 8). E-ACME-01 `traced`, E-ACME-02 `broken`.
- 21c An element no requirement cites. The design doc gains `## E-ACME-03 · Hinge` and no spec block cites it (SC
  exits 1 with a finding there): one record, `{element, E-ACME-03, down, requirement}`. Counts (10, 8). `elements`
  equals `{"E-ACME-01": "traced", "E-ACME-02": "traced", "E-ACME-03": "broken"}`.
- 21d A locked test no claim lists. H holds Tc from the start, and the repo reads `TRAIL_OK` while the handoff
  leaves Tc out (T-PRE). Then the handoff lists Tc and no map row does: one record,
  `{test, tests/test_widget_c.py, up, claim}`. Counts (10, 9). Both elements `traced`, and still exit 1.
- 21e A claim that covers nothing. The map's C-ACME-02 row holds `"covers": []` and the claims doc drops that
  block's `Covers:` line: `{requirement, R-ACME-02, down, claim}`, then `{claim, C-ACME-02, up, requirement}`.
  Counts (9, 7). E-ACME-01 `traced`, E-ACME-02 `broken`.
- 21f A requirement that cites no element. R-ACME-02's block drops its cite:
  `{element, E-ACME-02, down, requirement}`, then `{requirement, R-ACME-02, up, element}`. Counts (9, 7).
  E-ACME-01 `traced`, E-ACME-02 `broken`.
- 21g A mapped test the handoff leaves out. The handoff lists Ta only: one record,
  `{test, tests/test_widget_b.py, down, commit}`. Counts (9, 7). E-ACME-01 `traced`, E-ACME-02 `broken`.
- 21h A commit with no test. The handoff holds `"test_files": []` (a list, so the source reads fine; no variant of
  16b): `{test, tests/test_widget_a.py, down, commit}`, `{test, tests/test_widget_b.py, down, commit}`, then
  `{commit, <H>, up, test}`. Counts (9, 6). Both elements `broken`.
- 21i An undefined cite alone. R-ACME-02's block cites only E-ACME-99: the two records of 21f, counts (9, 7), and
  neither a key nor a record for `E-ACME-99`.
- 21j An orphan no element reaches. FAN with R-ACME-02's cite removed: one record,
  `{requirement, R-ACME-02, up, element}`. Counts (9, 8). Both elements `traced`, and still exit 1.
- 21k Row. `drive` on 21a: exit 1; the row reader shows one new `gate` line with the stage `trail` and the status
  `fail`; its `report` parses to the report of 21a; no `link` line joins the ledger; `links_written` reads 0.
- 21l No waiver mark (T-COUNT: 6), one repo each. Fixture 21a whose C-ACME-02 map row also holds `"waived": true` ·
  the same with `"exempt": true` · the same with `"skip": true` · fixture 21a whose claims doc block for C-ACME-02
  gains the line `Trail: exempt` · fixture 21a whose handoff gains the top key
  `"trail_exempt": ["tests/test_widget_b.py"]` · fixture 21c whose design doc gains the line `Trail: exempt` under
  the new header. Each report equals its base row's. Flags, variables and files sit in rows 09a and 09b.

**B_f.** Observations: `TRAIL_OK` on any row · only the `down` record on 21a (a one-way walk) · a record for
R-ACME-02 on 21a · two records on 21b · exit 0 on 21d or 21j (every element reads `traced` there) · `edges` 8 on
21e · the two records of 21e in the other order · a key or a record for `E-ACME-99` on 21i · a `pass` row or a
link line on 21k · the report of 21a minus the C-ACME-02 record on a variant of 21l · `elements` with no key
`E-ACME-03`, or with that key `traced`, on 21c · one record only (the `up` half dropped) on 21f · both elements
`traced` on 21g (the handoff side never walked) · two records only (no `commit` record), or E-ACME-01 `traced`,
on 21h.
**B_o.** WHOLE reads `TRAIL_OK` with `orphans == []`; FAN reads `TRAIL_OK` with the counts (9, 9); each T-PRE run.
**Tautology notes.** T2: each fixture runs GREEN7 after the fault, so stage i reads green and the whole-report
compare shows nothing but `ORPHAN` records; row 08h shows the mask that fresh rows remove. T3: whole-report `==`
pins both directions, the counts and the order; a subset check would let a one-way walk pass. T4: exit code and
`token` both asserted; 21d and 21j hold every element `traced` and still exit 1, so the element words never stand
in for the verdict. T13: the expected records come from the fixture's own fault table, never from TR's output or
from the link table. T1: the T-PRE runs read green on the same repos, so a constant `ORPHAN` fails them.
**Today.** Red: no TR.

#### C-TRAIL-22 · No link row cures an orphan, and `ledger.py orphans` never gives the verdict

**Covers.** E-TRAIL-06 (the walk reads the derived set, never the ledger table). Design question 7.
**Predicate.** The walk's only edge input = the derived edge set D of the same run. A link row, old or new, written
by `drive` or by hand, with any pin, neither adds an edge nor removes an `ORPHAN` record. TR's verdict never follows
the exit code or the `status` of LG's `orphans` verb. Two ledgers that differ only in link rows with well-formed
pins give equal reports.
**Formal.** `report(files, gate rows, L1) = report(files, gate rows, L2)` for any two sets of link rows L1, L2 whose
pins all match `trail/1:[0-9a-f]{64}` in full.
**Scope.** `derive` and `drive` on WHOLE and on the fixtures of 21a and 21e. LG's `orphans` verb on an empty link
table only; this doc asserts nothing about that verb on a table with rows.
**Min class.** E3 + E1; E4 for 22a.
**Violation.** A green run because an old link row still names the lost edge · an edge count taken from the table ·
a verdict copied from `orphans` (exit 0 with `unknown` read as "no orphans").
**Check.**
- 22a An old row never hides a new orphan. A green `drive` on WHOLE; T-PRE: the row reader shows eight link lines,
  one of them `requirement:R-ACME-02` → `claim:C-ACME-02`. Then the fault of 21e and GREEN7. `derive`: the report
  of 21e with this repo's H, `edges` 7. `drive`: exit 1, one new `gate` line with the status `fail`, no new link
  line.
- 22b A forged well-formed row cures nothing. On fixture 21a: `LG --repo @REPO@ --slug widget link --from
  claim:C-ACME-02 --to test:tests/test_widget_b.py --pin trail/1:<sha256 of the claims doc>`; T-PRE: the row
  reader shows that line. `derive`: the report equals 21a's, so no `LINK_HAND_WRITTEN` record, no `PIN_MALFORMED`
  record, `edges` 7 and exit 1.
- 22c Control, holds at BASE. On the ledger of fixture 21a, never driven (T-PRE: zero link lines),
  `LG --repo @REPO@ --slug widget orphans` exits 0 and prints one JSON object with `status` `unknown` and
  `orphans` `null`. The row asserts those three facts only.
- 22d TR stands apart from that verb. (1) On the ledger of 22c `derive` exits 1 with the token `ORPHAN`. (2) On
  WHOLE, never driven (zero link lines), `derive` exits 0 with `TRAIL_OK` and the counts (9, 8).
- 22e The table never moves the report. On WHOLE: `derive` before any `drive`, after one green `drive` and after
  two. The three parsed reports equal each other.

**B_f.** Observations: `TRAIL_OK` on 22a or 22b · `edges` 8 on 22a or 22b · a `pass` row or a link line from the
`drive` of 22a · exit 0 on 22d (1) (the verdict of `orphans`) · a red word on 22d (2) (an empty table read as "no
trail") · a report that changes in 22e · an `orphans` answer with exit 1, with `status` `ok`, or with `orphans`
`[]` on 22c (the base verb rewired to read the files).
**B_o.** 22d (2) and 22e: green before any link row exists and green after.
**Tautology notes.** T5: after a green run the table echoes the derived set, so a check on WHOLE alone could not
tell the two sources apart; 22a and 22b plant rows that disagree with the files, and 22d runs on an empty table.
T-PRE proves each planted row exists. T10: 22c and 22d (1) show the two tools disagree on one ledger, so neither
serves as the other's oracle. Row 22c holds at BASE; its red-today partner = 22d, and its mutant = an `orphans`
verb that exits 1 on an empty table (R6).
**Today.** Red: no TR. Row 22c holds at BASE.

#### C-TRAIL-23 · An empty element set reads `TRAIL_EMPTY` and fails; it never passes and never counts as zero orphans

**Covers.** E-TRAIL-06 (a spec with no design doc gives `TRAIL_EMPTY`). Brief: empty trail = fail.
**Predicate.** When stages i and ii read fine and no design doc of the call defines an element id (or the call
names no design doc), `derive` exits 1 with the token `TRAIL_EMPTY`, `detail` equal to `[{"token": "TRAIL_EMPTY"}]`,
`nodes` 0, `edges` 0, `orphans` `[]`, `elements` `{}` and `commit` the 40-hex id. `drive` writes a `fail` row and
no link row. No run with an empty element set exits 0, writes `pass` or prints `TRAIL_OK`.
**Formal.** `stage i fine ∧ stage ii fine ∧ |N_element| = 0 ⇒ exit = 1 ∧ token = TRAIL_EMPTY`. With row 04g:
`token = TRAIL_OK ⇒ |N_element| ≥ 1`.
**Scope.** `derive` and `drive`, run runtime, no seam.
**Min class.** E3 + E1; E4 for 23c.
**Violation.** Exit 0 with zero nodes · `TRAIL_OK` over nothing · `orphans == []` read as a pass · the word `ORPHAN`
for a run with no element to start from · the word `TRAIL_EMPTY` for another empty source.
**Check.**
- 23a The fixture of row 02a. T-PRE: WHOLE with its design doc reads `TRAIL_OK`. Then a GREEN7 with no design doc
  in any `--input` and the standard call without `--design`: exit 1, and the report equals
  `{"schema": "truth-trail-report/1", "token": "TRAIL_EMPTY", "detail": [{"token": "TRAIL_EMPTY"}], "nodes": 0,
  "edges": 0, "orphans": [], "elements": {}, "commit": "<H>"}`.
- 23b A design doc with prose only (no element header), passed with `--design` and held in the GREEN7 inputs: the
  same report.
- 23c Row. `drive` on 23a: exit 1; the row reader shows one new `gate` line with the stage `trail` and the status
  `fail`; its `report` parses to the report of 23a; no link line joins the ledger; `links_written` reads 0.
- 23d The stop shows one word. Fixture 23a plus a hand-written link row with the pin `deadbeef`: `detail` still
  equals `[{"token": "TRAIL_EMPTY"}]`.
- 23e Only the element set counts. (1) Row 16h (1), an empty claims map, reads `ORPHAN`, never `TRAIL_EMPTY`.
  (2) WHOLE whose two requirement blocks cite no element: token `ORPHAN`; `detail` holds
  `{element, E-ACME-01, down, requirement}`, `{element, E-ACME-02, down, requirement}`,
  `{requirement, R-ACME-01, up, element}`, `{requirement, R-ACME-02, up, element}`; counts (9, 6); both `broken`.
- 23f Stage order. Fixture 23a with the map bytes `{not json` (then GREEN7): token `EDGE_SOURCE_UNREADABLE`,
  `commit` `null`, no `TRAIL_EMPTY` record. Fixture 23a with GREEN7 minus its `codebase` call: token
  `UPSTREAM_NOT_GREEN`, no `TRAIL_EMPTY` record.

**B_f.** Observations: exit 0 with `nodes` 0 · the token `TRAIL_OK` or `ORPHAN` on 23a · `commit` `null` on 23a · a
`pass` row on 23c · two words in `detail` on 23d · `TRAIL_EMPTY` on 23e or 23f · `TRAIL_OK`, or `ORPHAN` with
`nodes` 7, on 23b (a design doc on disk that holds no element header).
**B_o.** The T-PRE run of 23a: the same repo with its design doc reads `TRAIL_OK` with two elements.
**Tautology notes.** T2: an empty walk finds zero orphans, so "no orphan" alone would pass over an empty set; the
claim gives the empty set its own red word, and row 04g pins the floor on every green report. T3: whole-report
`==`, which also shows that stage i read green (no `UPSTREAM_NOT_GREEN` record). T7: 23e fences the loose reading
"any empty source gives `TRAIL_EMPTY`". T1: the T-PRE run reads green on the same repo.
**Today.** Red: no TR.

### 1.6 The workflow arg (E-TRAIL-07)

Words of this section. Every row runs in the W-stub runtime (0.7) unless it names the live relay.

- **R0** = the record of PW0 for a scenario. **R1** = the record of PW for the same args and the same scripted
  answers.
- **Trail relay** = an agent call whose `label` starts with `trail`.
- **Plus `trail`** = the scenario's args with the key `trail` added, and one more scripted answer for the trail
  relay. `trail: {}` serves where the args hold `truth`; without `truth` the row gives the three keys of row 25b.
- **Command** = the text after the last blank line of a prompt. **Argv of a command** = the list that a stub
  executable named `python3`, first on `PATH`, writes down (one argument per line, into `@OUT@`) when the test runs
  the command through `sh -c` in an empty folder. A real shell splits the words, so a missing quote shows.
- Agent-call counts hold with `build_page` absent; with it the base text adds page-refresh calls.

| Scenario | Args | Scripted answers |
|---|---|---|
| S1 | the six required args: `repo`, `slug`, `spec`, `design`, `author_model`, `scripts_dir` | all green |
| S2 | S1 plus `build_page` | all green |
| S3 | S1 plus `truth` | all green |
| S4 | S3 plus `infra` and `codebase` | all green |
| S5 | S4 plus `qa` | all green; the qa tail runs |
| S6 | S1 | the spec relay answers a `fail` row |
| S7 | S1 | the spec relay answers `null` |
| S8 | S1 with `design: []` | none: the text throws `pipeline: design must be a non-empty list of paths` |

The values of `truth`, `infra`, `codebase`, `qa` and `build_page` = any values the base text accepts; `scripts_dir`
and `truth.scripts_dir` differ from each other. T-PRE proves the table: R0 of S1 to S5 ends with `stopped_at`
`null`, R0 of S6 and S7 ends with another `stopped_at`, and R0 of S8 holds the throw and no call.

#### C-TRAIL-24 · With `trail` absent, or after an earlier stop, the workflow's record equals the base text's

**Covers.** E-TRAIL-07 (absent arg: no trail row, no log line, the same bytes; an earlier stop never calls the
trail relay). Brief: the absent-arg rule.
**Predicate.** (a) For args without the key `trail`, R1 equals R0: every agent prompt, every option object
(`label`, `phase`, `model`, `effort`, `schema`), every log line, every phase title, their order, and the outcome
(the result object or the thrown message). (b) For args with a good `trail` and scripted answers that stop the run
before the trail phase, R1 equals R0 too: no trail relay, no phase call titled `Trail`, no log line that holds
`trail`, the same result. (c) `meta` gains exactly one entry: `meta.phases` holds twelve entries, the first eleven
deep-equal PW0's eleven, and the twelfth holds the `title` `Trail` and a non-blank string `detail`; `meta.name`
stays. (d) Outside the `meta` block, every hunk the build adds to PW names `trail`.
**Formal.** `'trail' ∉ args ⇒ R1 = R0` · `'trail' ∈ args ∧ good(trail) ∧ R0.stopped_at ≠ null ⇒ R1 = R0`.
**Scope.** W-stub; scenarios S1 to S8; the static text of PW against PW0.
**Min class.** E3: the record shows what the text does, never what it says. Row 24f reads the diff itself.
**Violation.** A log line `trail: skipped` with the arg absent · a `trail` key on the result · a property added to
the shared relay schema · a word added to the shared relay text · another throw message for S8 · a trail relay
after a stop · eleven or thirteen `meta` entries.
**Check.**
- 24a Eight scenarios without `trail` (T-COUNT: 8): for S1 to S8, R1 `==` R0 as whole records.
- 24b The compare of 24a, spelled out so a loose record hides no drift: prompts compare as strings; option objects
  compare through `JSON.stringify` (key order counts, `schema` included); log lines and phase titles compare as
  strings; the outcome compares through `JSON.stringify(result)` or the thrown `message`. T-PRE: R0 of S5 holds at
  least one agent call and one phase call, and at least one scenario (the test may script one more) yields a log
  line in R0. A channel that records nothing proves nothing.
- 24c Direct look, no oracle. In R1 of S1 to S8: no agent `label` starts with `trail`, no phase title equals
  `Trail`, no log line holds `trail` (any letter case), and no key of the result holds `trail`.
- 24d An earlier stop with `trail` present (T-COUNT: 4): S6 plus `trail` · S7 plus `trail` · S4 plus `trail` with
  the `codebase:drive` relay answering a `fail` row · S5 plus `trail` with one qa stage answering a `fail` row.
  Each R1 equals the R0 of the same scenario (PW0 ignores the key). T-PRE: each R0 ends with a `stopped_at` other
  than `null`.
- 24e The `meta` row. `meta.phases` of PW: length 12; entries 1 to 11 deep-equal PW0's; entry 12 equals
  `{title: 'Trail', detail: D}` with D a non-blank string and no third key; `meta.name` equals PW0's. The
  `description` text stays unpinned.
- 24f Static. In `git diff -U0 BASE -- <PW>` every hunk that adds lines outside the `meta` block holds `trail` (any
  letter case) in at least one added line. An empty diff passes by design; mutant M9 gives the row its red.

**B_f.** Mutants of PW; each must turn the named rows red. M1 a log line `trail: skipped` with the arg absent (24a,
24c) · M2 `trail: null` on the result (24a, 24c) · M3 a `token` property added to the shared `RELAY_SCHEMA` (24a) ·
M4 one word added to the shared `RELAY` text (24a) · M5 another message for the S8 throw (24a) · M6 a
`phase('Trail')` call ahead of the `stopped_at` check (24d) · M7 the trail relay called with no `stopped_at` check
(24d) · M8 a thirteenth `meta` entry, or the new entry at index 3 (24e) · M9 one added log line with no `trail`
in the hunk (24f). Observations for 24b, fed to the compare itself: two records that differ only in the key order
of one option object, or only in one `schema` property, must read as unequal · a record with no agent call, or a
scenario set with no log line in any R0, must read red under the T-PRE.
**B_o.** PW0 compared with itself gives equal records for S1 to S8, so the compare can read green.
**Tautology notes.** T10: R0 comes from PW0, a text taken from git at BASE with its sha256 and newline count
asserted (0.1, X0), never from PW or from a recording a builder could refresh. T2: the T-PRE of 24b closes the
empty record. T1: every row but 24e holds at BASE, so the mutants M1 to M7 and M9, with the 24b observations, carry
the proof that the rows
can fail (R6); 24e reads red today. T12: the scripted answers feed both texts alike, so they never serve as the
oracle; the oracle = the other text's record.
**Today.** Rows 24a, 24b, 24c, 24d and 24f hold at BASE (PW equals PW0). Row 24e reads red: eleven entries.

#### C-TRAIL-25 · A bad `trail` arg throws before any call

**Covers.** E-TRAIL-07 (an optional object; its paths default to the names `truth` holds and count as required
when `truth` stays absent). Brief: bad input gets rejected, never silently dropped. Question 13 (key names).
**Predicate.** With the key `trail` present, PW checks its value before the first agent, log or phase call. A good
value = a plain object whose keys all come from `claims_path`, `map_path`, `handoff_path`, with each present value
a good path (a non-blank string, no leading `/`, no `..` part, no line break) and, when `truth` stays absent, all
three keys present. Any other value throws an `Error` whose `message` starts with `pipeline: trail: ` and, where
one key causes the fault, names that key. The record then holds zero agent calls, zero log lines and zero phase
calls.
**Formal.** `'trail' ∈ args ∧ ¬good(args.trail, args) ⇒ throw(m) ∧ m.startsWith('pipeline: trail: ') ∧ calls = ∅`.
**Scope.** W-stub. S1 and S3 as the base scenarios; row 25f adds S5 with `build_page` and S6.
**Min class.** E3: the record plus the thrown message.
**Violation.** A bad value read as "no trail" (the run ends green with no trail row) · an unknown key ignored · a
bad path passed into the command · a throw after the first relay ran.
**Check.** T-PRE for every table: the same args with a good `trail` record at least one agent call and no throw.
- 25a Not a plain object (T-COUNT: 6): `null` · `undefined` with the key present (built inside the vm context,
  since JSON drops such a key) · `'x'` · `5` · `true` · `[]`.
- 25b Unknown key (T-COUNT: 6), each beside the three good keys: `skip` · `accept` · `force` · `commit` · `pin` ·
  `claims`. The message names the unknown key.
- 25c Bad path (T-COUNT: 18 = three keys × six values, the other two keys good): `''` · `'  '` · `'/abs/x.md'` ·
  `'a/../b.md'` · `'a\nb.md'` · `5`. The message names the key. The table runs on S3 and again on S1.
- 25d A missing key without `truth` (T-COUNT: 4, on S1): `trail: {}` · each of the three keys left out in turn.
  The message names a missing key.
- 25e Controls, no throw: S3 plus `trail: {}` · S1 plus the three keys · S3 plus `map_path` alone.
- 25f The throw comes first. S5 with `build_page` plus `trail: 5`, and S6 plus `trail: {skip: true}`: each record
  holds the throw and nothing else.

**B_f.** Mutants of the built text; each must turn the named row red. M1 a non-object read as absent (25a) · M2 no
unknown-key check (25b) · M3 the path check skipped for `handoff_path` (25c) · M4 the three-key rule dropped, so
the command holds the text `undefined` (25d) · M5 the check moved behind the spec relay (25f) · M6 a throw for
every present `trail` (25e).
**B_o.** Row 25e: three good values run on with no throw.
**Tautology notes.** T2: an assert on "some throw" passes for a throw from another cause (the S8 message, a
`TypeError` from a key read on `null`); the prefix `pipeline: trail: ` and the named key close that, and T-PRE
shows the same args run with a good value. T3: prefix and key name pinned, the tail left free (question 13). The
order between two bad args (a bad `trail` beside `design: []`) stays unpinned; no row mixes them.
**Today.** Red: the base text ignores `trail`, so rows 25a to 25d and 25f record calls and no throw. Row 25e holds
at BASE; mutant M6 gives it its red.

#### C-TRAIL-26 · After a green run the trail phase comes last: one relay, one `drive` command

**Covers.** E-TRAIL-07 (runs after the qa tail and before the run-end refresh, only while `stopped_at` reads
`null`; one mechanical relay; one command). Question 13 (label, title, argv form).
**Predicate.** With a good `trail` and `stopped_at` `null` after every earlier phase, PW makes exactly one trail
relay call, after every agent call of the earlier phases. Its options hold the `label` `trail:drive`, the `phase`
`Trail`, and the `model` and `effort` of the base text's `codebase:drive` relay. Its `schema` stands as an object of
its own with `type` `object`, `required` equal to `['process_exit']` and at least the properties `process_exit`,
`exit`, `slug`, `stage`, `mode`, `skipped`, `status`, `row_id`, `error`. Its prompt = the mechanical relay text of
the base `codebase:drive` relay, one blank line, one command. The command's argv starts `python3`, `-I`,
`<scripts_dir>/trail_gate.py`, `drive`, and then holds exactly these flag-value pairs: `--repo <repo>`,
`--slug <slug>`, `--spec <spec>`, one `--design <path>` per design doc in arg order, `--claims <c>`, `--map <m>`,
`--handoff <h>`. Here c, m, h = the `trail` keys where present; else `truth.claims_path`, then `truth.map_path` or
`docs/specs/<slug>-claims-map.json`, then `truth.handoff_path` or `docs/specs/<slug>-handoff.json`. No other token
shows: no `--model`, no skip, force or resume flag. Each path arrives as one argv entry, whatever characters it
holds. At least one `phase('Trail')` call precedes the relay.
**Formal.** `'trail' ∈ args ∧ good(trail) ∧ stopped_at = null before the phase ⇒ |trail relays| = 1 ∧ calls(R1) =
calls(R0) ++ tail` (with `build_page` absent).
**Scope.** W-stub; S1, S3, S4, S5 plus `trail`; S2 plus `trail` for the page-refresh order.
**Min class.** E3: the record, plus the argv a real shell hands to the stub `python3` (R4).
**Violation.** A trail relay ahead of an earlier phase · two relays (a probe, a retry) · a prompt that asks for a
judgment · a command that names `derive`, another script, or a skip flag · a path that splits into two words or
runs as shell code · the paths of `truth` used where `trail` names its own.
**Check.**
- 26a One call, its options. S4 plus `trail: {}`, all green: R1 holds exactly one agent call more than R0; that
  call's options hold `label` `trail:drive` and `phase` `Trail`; its `model` and `effort` equal those of R0's
  `codebase:drive` call; its `schema` meets the predicate and `schema !== ` the schema object of any other call.
- 26b Prompt. The text before the last blank line equals the same cut of R0's `codebase:drive` prompt (S4, the
  same `repo`). The text after it holds one line.
- 26c Argv. S4 plus `trail: {}` with two design docs: the first four entries equal `python3`, `-I`,
  `<scripts_dir>/trail_gate.py`, `drive` (the `scripts_dir` arg, never `truth.scripts_dir`); the rest splits into
  pairs that equal the predicate's pairs as a sorted list; the two `--design` values keep the arg order.
- 26d Odd characters reach the script whole. S1 plus `trail` with `claims_path` `docs/my claims;touch pwned.md`,
  `map_path` `docs/it's map.json` and `handoff_path` `docs/$(touch pwned2).json`: the argv holds each string as one
  entry, byte for byte, and the empty folder still holds no file after the run.
- 26e Defaults and overrides (T-COUNT: 4): S3 plus `trail: {}`, `truth` with neither `map_path` nor
  `handoff_path` ⇒ `--claims <truth.claims_path>`, `--map docs/specs/<slug>-claims-map.json`,
  `--handoff docs/specs/<slug>-handoff.json` · the same with both `truth` keys set ⇒ those two values · `truth`
  plus all three `trail` keys ⇒ the three `trail` values · S1 plus the three keys ⇒ those.
- 26f Position, `build_page` absent (T-COUNT: 4: S1, S3, S4, S5, each plus `trail`): the ordered calls of R1 = the
  ordered calls of R0, then a tail. The tail holds one or more phase calls titled `Trail`, exactly one agent call
  (the trail relay, after the first of those phase calls) and zero or more log lines that each hold `trail`.
- 26g Position, `build_page` present. S2 plus `trail` (three keys): exactly one trail relay; R0's agent calls show
  in R1 in the same order; the trail relay sits after every one of them but the last; R1's last agent call
  deep-equals R0's last. T-PRE: R0's last agent call = a page-refresh call.
- 26h No second call. In every green scenario of this claim and in every row of C-TRAIL-27 the count of trail relay
  calls equals 1.

**B_f.** Mutants of the built text; each must turn the named row red. M1 the relay placed ahead of the `codebase`
phase (26f) · M2 a second relay `trail:probe` (26a, 26h) · M3 a prompt that reads "decide whether the trail holds"
(26b) · M4 `derive` in place of `drive` (26c) · M5 an added `--model sonnet` (26c) · M6 `truth.scripts_dir` in the
script path (26c) · M7 the `--design` values in reverse order (26c) · M8 paths joined into the command with no
quoting (26d: the argv splits, or a file `pwned` shows) · M9 `truth.claims_path` used though `trail.claims_path`
exists (26e) · M10 the default map name `docs/specs/<slug>-map.json` (26e) · M11 the relay placed behind the
run-end refresh (26g) · M12 the shared relay schema object reused and widened (26a, and row 24a).
**B_o.** T-PRE: R0 of S4 holds a `codebase:drive` call, and that call passes the prompt cut and the option reads
this claim borrows.
**Tautology notes.** T10, T17: the prompt cut, `model` and `effort` come from PW0's own `codebase:drive` call and
the expected argv from the test's own args, never from PW's text. T4: a string match on the command passes for an
unquoted path; the argv through a real shell closes that. T2: "exactly one" counts, T-COUNT on the tables. T6: the
W-stub scripts the relay's answer, so these rows prove what PW asks for, never what TR does; row 27g runs the real
command.
**Today.** Red: the base text ignores `trail`, so no trail relay shows.

#### C-TRAIL-27 · The relay's answer decides the end: void or a failing row stops at `trail`; only exit 0 ends green

**Covers.** E-TRAIL-07 (the void cross-check; void gives `no_driver_answer`; a failing row gives `stopped_at`
`trail`; with `trail` the last entry of `phases` names the trail phase).
**Predicate.** Let r = the trail relay's answer. r counts as void when it fails the base text's cross-check for
the stage `trail` and the mode `checker`: no object, no `exit` key, `exit` unequal to `process_exit`, another
`slug`, another `stage` or another `mode`. Void ⇒ the result holds `stopped_at` `'trail'` and the last `phases`
entry `{phase: 'trail', row_id: null, status: null, skipped: false, error: 'no_driver_answer'}`. Not void ⇒ the
last entry = `{phase: 'trail', row_id: r.row_id, status: r.status, skipped: r.skipped, error: E}` with E =
`r.error`, or `null` when r holds no `error`; and `stopped_at` = `null` when `r.exit` equals 0, else `'trail'`. In
every case the result keeps R0's keys in R0's order, every value but `stopped_at` and `phases` equals R0's, and
`phases` = R0's list plus that one entry. No answer brings a second relay call.
**Formal.** `stopped_at = null ⇔ ¬void(r) ∧ r.exit = 0` · `phases(R1) = phases(R0) ++ [entry(r)]`.
**Scope.** W-stub on S4 plus `trail: {}`; the live relay for 27g.
**Min class.** E3 for 27a to 27f; E4 for 27g (the ledger row through the row reader).
**Violation.** A green end on a void answer · a green end on exit 1 because `status` reads `pass` · a `TypeError`
on a `null` answer · a retry · a `trail` key on the result · an entry that names a row the ledger lacks.
**Check.** G = the green answer `{ok: true, exit: 0, process_exit: 0, slug: 'widget', stage: 'trail', mode:
'checker', skipped: false, status: 'pass', row_id: 41, token: 'TRAIL_OK', links_written: 8}`.
- 27a Void shapes (T-COUNT: 8): `null` · `'ok'` · `[]` · `{process_exit: 0}` · G with `process_exit` 1 · G with the
  slug `gadget` · G with the stage `codebase` · G with the mode `resume-only`. Each: `stopped_at` `'trail'`, the
  void entry as the last entry, one trail relay call.
- 27b Green. G: `stopped_at` `null`; last entry `{phase: 'trail', row_id: 41, status: 'pass', skipped: false,
  error: null}`.
- 27c Failing row. G with `exit` 1, `process_exit` 1, `status` `'fail'`, `row_id` 42, `token` `'ORPHAN'`,
  `links_written` 0: `stopped_at` `'trail'`; last entry `{phase: 'trail', row_id: 42, status: 'fail', skipped:
  false, error: null}`.
- 27d Refusals. (1) The refusal object of 0.4 with `process_exit` 2 (it holds no `slug`): void, so the void entry.
  (2) G with `exit` 2, `process_exit` 2, `row_id` `null`, `status` `null` and `error` `'ledger_stale: x'`:
  `stopped_at` `'trail'`; last entry `{phase: 'trail', row_id: null, status: null, skipped: false, error:
  'ledger_stale: x'}`.
- 27e Result shape, on every answer of 27a to 27d: `Object.keys(result)` equals R0's list in order; every value but
  `stopped_at` and `phases` deep-equals R0's; `phases` without its last entry deep-equals R0's `phases`; the last
  entry's keys read `phase`, `row_id`, `status`, `skipped`, `error` in that order.
- 27f The exit code decides, never the words. G with `exit` 1 and `process_exit` 1, `status` still `'pass'` and
  `token` still `'TRAIL_OK'`: `stopped_at` `'trail'`.
- 27g Live relay. Args: `repo` `@REPO@`, the slug `widget`, WHOLE's `spec` and `design`, the real `scripts_dir`,
  `trail` with WHOLE's three paths; every earlier relay scripted green. On WHOLE after GREEN7: the command's
  process exits 0; fed back, the result holds `stopped_at` `null`; the row reader shows one new `gate` line with
  the stage `trail` whose `id` and `status` equal the entry's `row_id` and `status`, and eight link lines. On
  fixture 21a: process exit 1, entry `status` `'fail'`, `stopped_at` `'trail'`, the same match of ids, no link
  line.

**B_f.** Mutants of the built text; each must turn the named row red. M1 `stopped_at` taken from
`r.status === 'pass'` (27f) · M2 no void check, so `null` throws a `TypeError` or ends green (27a) · M3 the
cross-check called with the stage `codebase` (27b turns void) · M4 one retry after a void answer (27a, 26h) · M5 the
entry pushed under the name `Trail` (27b) · M6 a `trail` key added to the result (27e) · M7 `stopped_at` left
`null` on exit 1 (27c) · M8 the void entry with `error: null` (27a) · M9 the entry's `error` always `null` on an
answer that passes the cross-check (27d (2)) · M10 a cross-check that skips each test whose key the answer lacks
(`slug`, `stage`, `mode`), so the refusal of 27d (1) yields an entry that copies its `error` in place of
`no_driver_answer` (27d). For 27g: TR replaced by a script that prints G and exits 0 without a ledger write; the
row reader then shows no row with the id 41.
**B_o.** Row 27b, and the WHOLE half of 27g.
**Tautology notes.** T9: the relay's object counts as an agent's statement (E0); the cross-check ties it to the
process exit code, and 27g ties the entry to a ledger line through the row reader. T6: scripted answers prove the
text's reaction only; 27g uses the real command, the real TR and a real ledger. T3: whole-entry compare with key
order. T2: T-COUNT 8 on the void table, and each void row also counts the relay calls (no retry, R13).
**Today.** Red: the base text ignores `trail`; `stopped_at` stays `null` and no trail entry shows, on every answer.

### 1.7 The pill (E-TRAIL-08)

Words of this section. Every row uses the run runtime.

- **Flagless argv** = an LG argv with no `-h` or `--help` token, no token that starts with `--with-trail`, and no
  token of three or more characters that `--with-trail` starts with (`--w`, `--wi`, and so on). The last part keeps
  argparse's prefix matching out of the promise (3.2).
- **G** = the latest row (0.1) for the pill's `slug` and the stage `trail`.
- **RW** = the report object the test builds by hand for WHOLE: the eight keys of 0.4 with `token` `TRAIL_OK`,
  `detail` `[]`, `nodes` 9, `edges` 8, `orphans` `[]`, `elements` `{"E-ACME-01": "traced", "E-ACME-02": "traced"}`
  and `commit` H. No TR run makes it, so rows built on it hold with or without TR.
- **Stub row** = a trail row written through GP with `--stage trail`, `--force`, the FIVE as `--input` values in
  FIVE order, and a stub checker in `@OUT@` that prints a named text and exits with a named code. GP sets the row's
  `status` from that code and stores the text as the row's `report`.
- **Hand link rows** = two rows written with `LG0 --repo @REPO@ --slug widget link --from element:E-ACME-0N --to
  requirement:R-ACME-0N --pin trail/1:<64 zeros>`, N = 1 and 2. They put two elements on the pill list with no TR
  run.
- **P0** = WHOLE after GREEN7 plus the hand link rows: two pills, no trail row.
- **P1** = WHOLE after GREEN7 and one green `drive`: two pills, one `pass` trail row, eight link rows.
- **Twin** = a second copy of `@REPO@`, byte for byte, made by the test before a compare, so that LG and LG0 each
  answer their own copy of one ledger. LG, LG0 and every mutant keep the file name `ledger.py` (each in its own
  folder), so usage lines match.
- **Pill call** = `LG --repo @REPO@ --slug widget pills --with-trail`. Its stdout parses to one object whose `pills`
  key holds the pill list.

#### C-TRAIL-28 · Without `--with-trail`, `ledger.py` answers as the base text does

**Covers.** E-TRAIL-08 (no flag: today's fields). The absent-arg rule for LG.
**Predicate.** On twins, every flagless argv gives the same exit code and the same stdout from LG as from LG0, and
leaves the same ledger lines behind. For every verb but `pills` the stderr bytes match too. A pill printed by a
flagless call holds exactly the five keys `element`, `slug`, `verified`, `validated`, `owner`, whatever trail rows
the ledger holds. For a verb that adds a line, "same" leaves out the value of every key named `at` (the write
time) and nothing else.
**Formal.** `∀ flagless a: (exit, stdout)(LG, a) = (exit, stdout)(LG0, a) ∧ lines(LG, a) ≈ lines(LG0, a)`, where
`≈` drops the `at` values.
**Scope.** The eleven verbs of the base text, on twins of P0. Help text and the usage line of `pills` stay out
(the new flag shows there).
**Min class.** E3 plus E1: stdout bytes, exit code, the ledger through the row reader.
**Violation.** A sixth pill key with no flag · a new pill order · a verb that now refuses an argv the base text
takes · a verb that now takes an argv the base text refuses · a new line or file after a read verb.
**Check.**
- 28a Verb table (T-COUNT: 11: `init`, `artifact`, `gate`, `resume`, `link`, `item`, `signoff`, `pills`, `orphans`,
  `rebuild`, `log`). The test also reads the verb list out of `LG0 --repo @REPO@ --help` and reads red when that
  list and the table differ. Per verb: one accepted argv (T-PRE: LG0 exits 0) and one refused argv (the accepted
  one plus `--zz`; T-PRE: LG0 exits 2). Accepted forms: `artifact --kind K --path P` · `gate --stage S --checker C
  --status ST --input P` · `resume --stage S --input P` · `link --from element:E-ACME-05 --to requirement:R-ACME-05
  --pin deadbeef` · `item --gate N --text T` · `signoff --element E --owner O --decision D --verdict V` · the other
  five bare. The test author takes each value from what the base text accepts. Each argv runs once per twin. The
  test compares the exit code, stdout, stderr (but for `pills`) and the row reader's lines.
- 28b The write-time mask. For a verb that adds a line the test parses stdout as JSON where it parses and drops
  every `at` value there and in the ledger lines. T-PRE: two LG0 runs of that argv on two more twins match each
  other under that same compare. A wider difference between two base runs reads red in the fixture.
- 28c Pills on P0: `pills` and `pills --element E-ACME-01` print LG0's bytes; the parsed list holds two pills
  (one for the second call), each with exactly the five keys; the ledger bytes stay equal.
- 28d No leak from a trail row. P0 plus one stub row (RW, exit 0): `pills` prints LG0's bytes on the twin, and no
  pill holds a key `trail`. T-PRE: the row reader shows the stub row as the latest trail row, `status` `pass`.
- 28e Refused `pills` argv (T-COUNT: 3): `pills --zz` · `pills --element` with no value · `pills extra`: exit code
  and stdout equal LG0's (exit 2, empty stdout); the ledger bytes stay equal.

**B_f.** Mutants (test-only patched copies of LG); each must turn the named row red. M1 `"trail": "unknown"` added
to each pill with no flag (28c, 28d) · M2 the pill list in reverse order (28c) · M3 a `link` verb that refuses a
pin outside `trail/1:` (28a) · M4 an `orphans` verb that exits 1 on `unknown` (28a) · M5 a `pills` that writes a
cache file under `.truth/` (28c: the name list grows) · M6 a `gate` verb that stamps one more key into each line
(28a) · M7 a `pills` that takes a stray word, or that exits 1 or prints a list for `--zz` (28e). Observations for
28b, fed to the masked compare itself: two answers that differ only in an `at` value must read equal · two that
differ in one more key (such as `id`) must read unequal · M6 must stay red under the mask.
**B_o.** The tree at BASE: LG equals LG0 byte for byte and every row holds.
**Tautology notes.** T10: LG0 comes out of git at BASE with its digest asserted (0.1), never from a copy of LG.
T1: at BASE every row passes by identity; the seven mutants and the 28b observations prove each row can fail (R6).
T2: T-PRE on every exit
code; two pills on the list before the byte compare; T-COUNT 11 with the verb list read from the base text's own
help (R10). T8: twins made fresh per argv, so no write verb runs twice on one copy. T3: byte compare, with the
mask of 28b proven narrow by two base runs.
**Today.** Holds at BASE; must keep holding after the build.

#### C-TRAIL-29 · `pills --with-trail` adds one honest word per element: `traced`, `broken` or `unknown`

**Covers.** E-TRAIL-08 (the `trail` field; fresh inputs only; read-only). Metric honesty (R16), fresh evidence
(R8), UNKNOWN never greens (R2). Question 9.
**Predicate.** The pill call exits 0, writes nothing and prints the pills of the flagless call: the same list in
the same order, the five keys with the same values, plus one key `trail` per pill (its place among the keys stays
unpinned). A pill's word reads `unknown` when any of these holds: (u1) the ledger holds no G · (u2) G's `inputs`,
decoded, fails to form a non-empty list of objects that each hold a string `path` and a 64-hex `sha256` · (u3) a
recorded path leaves the repo, names no regular file now, or hashes now to another sha256 · (u4) G's `report`,
read as one whole string, fails to parse as one JSON object with `schema` `truth-trail-report/1` and a `token`
among the nine words of 0.2 · (u5) G's `status` and that `token` disagree: `pass` without `TRAIL_OK`, `fail` with
`TRAIL_OK`, or any other status · (u6) the report's `elements` fails to form an object whose values all read
`traced` or `broken` · (u7) `elements` holds no key equal to the pill's element id. In every other case the word
equals `elements[<element id>]`, on a `fail` row too (question 9, default A). `--element <id>` narrows the list and
changes no word. No word ever comes from the link table, from an older row, from a variable, or from a file
outside G's recorded inputs.
**Formal.** `word(p) = elements_G[p.element]` when `fresh(G) ∧ sound(G) ∧ p.element ∈ elements_G`; else `unknown`.
**Scope.** P0, P1 and the states the rows build from them.
**Min class.** E3 plus E1 for the word; E4 for "writes nothing" (ledger bytes by the test's own hashing).
**Violation.** `traced` with no trail row · `traced` after an input changed · a word from an older row · `traced`
from a report the row holds only in part · a word for one slug taken from another slug's row · a new line or file
after the call · an exit code other than 0.
**Check.**
- 29a Green. P1: the pill call exits 0; the list holds two pills (`E-ACME-01`, `E-ACME-02`) with six keys each
  and `trail` `traced`; with `trail` dropped the parsed output deep-equals the parsed stdout of `LG0 … pills` on a
  twin; the flagless `LG … pills` prints LG0's bytes on that ledger.
- 29b Stale input (T-COUNT: 5, each member of the FIVE in turn). On P1 one byte appended to the file: both pills
  `unknown`. The old bytes restored: both `traced` again. Then once: the handoff file deleted: both `unknown`,
  exit 0.
- 29c A failing row. On P1 the fault of row 21a goes into the map. (1) Before any new row: both `unknown` (the
  `pass` row went stale). (2) After GREEN7 and `drive` (exit 1, `ORPHAN`): pill `E-ACME-02` reads `broken` and
  pill `E-ACME-01` reads `traced`; the older `pass` row never outvotes the newer `fail` row. Under alternative B
  of question 9 the word of `E-ACME-01` reads `unknown`.
- 29d No trail row. P0: both pills `unknown`. On a fresh ledger with no link row the pill call prints what
  `LG0 … pills` prints.
- 29e Rows that stop early. (1) P1, one byte appended to the claims doc, no GREEN7, `drive` (exit 1,
  `UPSTREAM_NOT_GREEN`, `elements` `{}`): both `unknown`. (2) P1, the design doc swapped for the prose-only doc of
  row 23b, GREEN7, `drive` (exit 1, `TRAIL_EMPTY`): both `unknown`.
- 29f The latest row wins. After 29c (2): the fault removed, GREEN7, `drive` (exit 0): both `traced`.
- 29g Stub rows (T-COUNT: 8; one fresh P0 per row). Control: RW, exit 0: both `traced`. Then, each with both
  pills `unknown`: RW, exit 0, plus one line on stderr (the row holds a stderr block after the object) · RW grown
  past 65536 bytes through extra `traced` keys placed after the two real ones inside `elements`, exit 0 (the row
  holds a cut text) · the text `[]`, exit 0 · RW with `schema` `truth-trail-report/2`, exit 0 · RW with exit 1 ·
  the `ORPHAN` report of row 21a with exit 0 · RW with `elements` `{"E-ACME-01": "green", "E-ACME-02": "traced"}`,
  exit 0.
- 29h One element. (1) On P1 the pill call with `--element E-ACME-01` prints a list of one pill that deep-equals
  the full list's pill for that id. (2) On P1 one more hand link row, for `E-ACME-09` and `R-ACME-09`: three
  pills; `E-ACME-09` reads `unknown`, the other two stay `traced`.
- 29i Two slugs, disjoint elements. P1 plus one row `LG --repo @REPO@ --slug gadget link --from
  element:E-GADGET-01 --to requirement:R-GADGET-01 --pin trail/1:<64 zeros>` (no element id of `widget` is reused),
  then one `drive` for slug `gadget` (exit 1, `UPSTREAM_NOT_GREEN`, `elements` `{}`), which leaves a newer `trail`
  gate row than any row of `widget`. One pill call per slug: each prints at least one pill of its own slug
  (T-PRE); every pill whose `slug` reads `gadget` shows `unknown`; every pill whose `slug` reads `widget` shows
  `traced`.
- 29j Read-only. Around every pill call of rows 29a to 29i the ledger bytes (0.1) stay equal, by the test's own
  hashing.
- 29k Nothing but the row moves a word (T-COUNT: 4, on P0): the variable `TRAIL_PILL=traced` · the variable
  `TRUTH_TRAIL=traced` · a file `.truth/trail.json` holding `{"E-ACME-01": "traced"}` · a file `.truth/pills.json`
  holding the same: both pills still `unknown`. The same holds after each refused argv of C-TRAIL-30.

**B_f.** Mutants (test-only patched copies of the built LG); each must turn the named row red. M1 the word taken
from the link table: an element with a link row reads `traced` (29d) · M2 no hash compare (29b, 29c (1)) · M3 the
hash compare on the first recorded input only (29b) · M4 a missing input skipped (29b, the delete) · M5 G = the
latest `pass` row (29c (2)) · M6 the word from `status` alone (29c (2), 29g) · M7 the first JSON object of the
report parsed and the rest ignored (29g, the stderr row) · M8 no `schema` compare (29g) · M9 no compare of status
and token (29g, two rows) · M10 an id the report lacks read as `traced` (29h (2), 29e) · M11 G looked up with no
slug (29i) · M12 a cache file written on each call (29j) · M13 `TRAIL_PILL` read as an override (29k) · M14 exit 1
when a pill reads `broken` (29c (2)) · M15 every pill `broken` on a `fail` row (29e) · M16 the flag answering
`unknown` for every pill (29a, 29f, the 29g control) · M17 the first trail row read in place of the latest
(29c (2)) · M18 a failing row that sticks: the newest `fail` row read in place of the latest row (29f).
Known-bad data: the seven bad stub rows of 29g and the stale states of 29b.
**B_o.** Rows 29a and 29f, and the control of 29g.
**Tautology notes.** T2: an `unknown` could pass because the row never landed; so every stub row and every
`drive` of these rows first asserts, through the row reader, one new `gate` line at the stage `trail` with the
expected `status` (and, for `drive`, the expected `token` inside the parsed `report`). The 29g control proves the
stub route can reach `traced`. T8: 29b and 29c (1) change bytes after the row and expect the word to fall. T9: the
`elements` object counts as TR's own statement; C-TRAIL-04 holds it honest, and this claim only holds the relay
fresh and whole. T7: 29i gives another slug its own element and a newer `trail` row of its own. T10: the five base keys compare with LG0, never
with a literal. T3: T-EXACT on each word.
**Today.** Red: BASE holds no such flag (`pills --with-trail` exits 2); rows 29a, 29c, 29e, 29f, 29h and 29i also
need TR.

#### C-TRAIL-30 · No call, flag, variable or file sets a pill word

**Covers.** E-TRAIL-08 (no command sets it; `pills --set-trail …` exits 2). Bad input: refused, never dropped.
**Predicate.** LG offers no verb and no flag that takes a pill word, and `--with-trail` takes no value. Each argv
of rows 30a and 30b exits 2, prints nothing on stdout, prints a non-empty stderr and leaves the ledger bytes
equal. A pill word changes only through a new trail row or a changed input (C-TRAIL-29).
**Formal.** `∀ a ∈ 30a ∪ 30b: exit(LG, a) = 2 ∧ stdout = "" ∧ ledger bytes unchanged`.
**Scope.** P0. Every argv follows `LG --repo @REPO@ --slug widget`.
**Min class.** E3 plus E1: exit code, stdout, ledger bytes by the test's own hashing.
**Violation.** Exit 0 on any row · a ledger line or a new file after a refused call · a value dropped in silence
and the call served as a plain pill call.
**Check.**
- 30a Refused argv (T-COUNT: 7): `pills --set-trail traced` · `pills --set-trail E-ACME-01=traced` ·
  `pills --with-trail=traced` · `pills --with-trail traced` · `set-trail E-ACME-01 traced` ·
  `link --from element:E-ACME-01 --to requirement:R-ACME-01 --pin trail/1:<64 zeros> --trail traced` ·
  `pills --with-trail --trail traced`.
- 30b More setter spellings under `pills`, each followed by the value `traced` (T-COUNT: 6): `--trail` ·
  `--mark-trail` · `--traced` · `--force-trail` · `--trail-word` · `--set`.

**B_f.** Mutants (test-only patched copies of the built LG); each must turn the named row red. M1 a `pills` flag
`--set-trail WORD` that prints WORD as every pill's `trail` (30a) · M2 `--with-trail` with an optional value
(30a, the third and fourth argv) · M3 a `set-trail` verb that appends a line (30a) · M4 unknown flags dropped in
silence, as `parse_known_args` does (30a, 30b).
**B_o.** The tree at BASE: all thirteen argv exit 2 with an empty stdout.
**Tautology notes.** T1: at BASE argparse refuses any unknown token, so the thirteen rows pass today for a reason
that says little. They earn their keep after the build, when `--with-trail` exists and a value form would sit one
edit away; mutants M1 to M4 prove the rows can fail (R6), and row 29a proves the plain flag works, so the lane
does not refuse everything. T2: T-COUNT on both tables; each row asserts exit 2 exactly (a crash with exit 1 reads
red) and an empty stdout. T4: ledger bytes by the test's own hashing, never by LG's word.
**Today.** Holds at BASE; must keep holding after the build.

### 1.8 Change boundary

#### C-TRAIL-31 · The five pinned scripts keep every byte

**Covers.** The design's non-goals (no edit outside the new script, the two flags and the workflow arg).
E-TRAIL-01 (`drive` goes through GP as it stands).
**Predicate.** The build leaves GP, DB, TG, CC and WH byte for byte as BASE holds them: each file's sha256
equals its pin in this doc's header, each pin equals the digest of the BASE text, and git reports no difference
from BASE for the path.
**Formal.** `∀ f ∈ {GP, DB, TG, CC, WH}: sha256(disk(f)) = pin(f) = sha256(BASE(f)) ∧ diff(BASE, f) = ∅`.
**Scope.** The working tree of the plugin; the five script paths of this doc's header pins, resolved against this
doc's folder.
**Min class.** E3: the file bytes on disk, hashed by the test; git's exit code as a second read.
**Violation.** One changed byte in any of the five · a status rule, a skip flag or a `trail` special case added to
GP · a header pin moved to fit an edited script.
**Check.**
- 31a Digests (T-COUNT: 5). The test reads this doc's header pins, takes the five script paths and their digests,
  hashes each file itself and compares. T-PRE: five script pins found, each 64 lowercase hex.
- 31b Git (T-COUNT: 5). For each path `git cat-file -e BASE:<prefix><path>` exits 0 (the path exists at BASE) and
  `git diff --quiet BASE -- <path>` exits 0.
- 31c The pins themselves (T-COUNT: 5). Each digest equals the sha256 of `git show BASE:<prefix><path>`, taken by
  the test. A pin moved to fit an edited script reads red here.

**B_f.** A temp copy of each script with one byte appended reads red under the compare of 31a (T-COUNT: 5). A
temp clone of the repo with one byte appended to GP makes `git diff --quiet` exit 1 (31b), and a path that BASE
lacks makes `git cat-file -e` exit non-zero (31b). A copy of this doc with one script digest changed reads red
under 31c.
**B_o.** The tree at BASE: all three rows hold.
**Tautology notes.** T10: 31a alone compares the files with pins this doc's author could move; 31c ties the pins
to BASE through git, a second source. T2: T-COUNT 5 and the T-PRE of 31a stop an empty loop; `git diff --quiet`
exits 0 for a path that never existed, so 31b first proves the path at BASE. T7: the paths resolve from the test
file's own folder, never from a variable. `claims_check.py` reports `source_drift` on the same edit: a second
alarm, never a stand-in for this claim.
**Today.** Holds at BASE; must keep holding after the build.

---

## 2 · Superseded ids

The build changes three files that locked claims of earlier phases pin or describe: `ledger.py`, `spec_check.py` and
`pipeline.workflow.js`. Each row of 2.1 names one locked assertion, what it asserts today, what the build makes of
it, and the trail claims that carry its promise on. The test author retires each old assertion by an edit of that
one function, in the change that adds the trail tests (R-TRUTH-14). The builder never edits a locked test, a
fixture or another claims doc.

### 2.1 Locked assertions the change touches

| # | Locked id or assertion | Where | Asserts today | After the build | Carrier claims |
|---|---|---|---|---|---|
| 1 | C-STAGE-46, row 46a | `staging-qa-claims.md`; `test_46a_the_five_tools_hold_their_base_bytes` and the 46a B_f tests in `test_qa_ledger_invariants_lane.py` | Five tools (`ledger.py`, `gate_phase.py`, `pipeline_config.py`, `spec_check.py`, `dashboard.py`) hold their bytes of commit `5271499` | Three of the five keep those bytes, and the edited 46a keeps pinning them. `ledger.py` and `spec_check.py` change by the opt-in flags alone and, with no flag, answer as the base text does | C-TRAIL-10 and C-TRAIL-28 (the two changed tools) · C-TRAIL-31 (`gate_phase.py`, `dashboard.py`) |
| 2 | C-DASH-51, script pins | `build-dashboard-claims.md`; `test_c_dash_51_pinned_scripts_unchanged`; the `"ledger.py"` and `"spec_check.py"` entries of `PINS` in the eight `test_build_dashboard*.py` files; the digests listed in `fixtures/known-bad-build-dashboard/C-DASH-51.workflow.json` | Both scripts hold the BASE digests of this doc's header table | The two pin values in each file move to the digests of the built scripts | C-TRAIL-10, C-TRAIL-28 |
| 3 | C-STAGE-45, row 45i · C-DASH-51, `meta` count | `test_c_stage_45i_meta_phases_holds_the_seven_base_entries_plus_four_new_ones` and its `len(ents) == 11` helper; `test_c_dash_51_meta_gains_exactly_one_entry_at_index_2` (`len(phases) == 11`) | `meta.phases` holds eleven entries | Twelve: the eleven base entries unchanged and in place, then one last entry titled `Trail` with a non-blank detail | C-TRAIL-24 (row 24e) |
| 4 | C-STAGE-45, row 45k, and the static part of row 45j's test | `staging-qa-claims.md` and its workflow lane test | Every hunk added since the `5271499` workflow mentions `qa` | Hunks added since BASE outside the `meta` block mention `trail`; with `trail` absent the record equals the base text's | C-TRAIL-24 (row 24f for the hunks, the record rows for the bytes) |
| 5 | C-STAGE-45, row 45j | The same lane test | Existing test files keep their sha256 of commit `5271499`, with two named exceptions | Each retirement of rows 1 to 4 edits one named function, or the two `PINS` lines in each of the eight dashboard test files, and nothing else. Where 45j pins an edited file, the test author moves that pin in the same change. Every other byte of every old test file stays | None needed: rows 1 to 4 carry the promises |
| 6 | C-SPEC-15 (text only) | `spec-check-claims.md` | The parser accepts exactly `--spec`, `--design` and `-h/--help` | It also accepts the valueless `--edges`; every other flag still exits 2. No locked assertion turns red | C-TRAIL-10, C-TRAIL-11 |
| 7 | C-SPEC-12 (text only) | `spec-check-claims.md` | The report's key set | Holds with no flag; `--edges` adds the keys `elements` and `cites`. No locked assertion turns red | C-TRAIL-10, C-TRAIL-11 |

**Proof for the two text-only rows.** Two greps at BASE, from the plugin root:

```
git grep -l -e '--edges' -e 'with-trail' -e 'set-trail' BASE -- .
git grep -n -E 'usage: (ledger|spec_check)\.py' BASE -- skills fixtures
```

The first prints one path, `docs/design/trail-design.md`: at BASE no locked test, no fixture and no claims doc
names a new flag. The second prints one line, the `USAGE` constant of `spec_check.py` itself: no locked test and no
fixture pins a usage text of either script. Once this doc lands, the first grep prints this doc too.

### 2.2 Source pins that move, with no claim retired

| Doc | Pins that equal BASE today | After the build |
|---|---|---|
| `staging-qa-claims.md` | `ledger.py`, `spec_check.py` | `claims_check.py` reports `source_drift` for the doc until its pin lines move |
| `build-dashboard-claims.md` | `ledger.py`, `spec_check.py` | The same |
| `claims-check-spec-claims.md` | `spec_check.py` | The same |

Five pin lines in three docs. The change that lands the build must carry the five new digests, written by the step
that owns each doc and never by the builder. Three more docs pin digests that differ from BASE already
(`gate-phase-claims.md` and `pipeline-config-claims.md` for `ledger.py`, `loop-glue-b-claims.md` for
`pipeline.workflow.js`); the build changes nothing for them.

### 2.3 Checked and not superseded

- Rows 45a to 45h of C-STAGE-45 and the recordings of C-DASH-51, C-TRUTH-34 and C-GLUE-04: each runs the workflow
  with no `trail` arg, and the record claim of 1.6 (C-TRAIL-24) keeps that record equal to the base text's.
- C-TRUTH-35, C-STAGE-47, C-STAGE-48 and C-CODE-08: read for this table; the build leaves what they assert in place.
- C-LEDGER-05 and C-LEDGER-06: they hold with no flag (the flagless claim of 1.7, C-TRAIL-28); `orphans` keeps
  exit 0 on `unknown` (design question 7).

A later step that finds one more superseded id adds its row to 2.1 first. A test author, never the builder, then
retires the old assertion.

---

## 3 · Loophole register

### 3.1 How a build could fake green, and what stops it

| # | Loophole | Stopped by | How |
|---|---|---|---|
| 1 | TR prints `TRAIL_OK` and exits 0 whatever it reads (null-target) | C-TRAIL-02 (02a), C-TRAIL-04 (04a, 04g) | Nine words, each asked from its own fixture with its exit code; counts come from the test's own build table |
| 2 | Counts or element words copied from the link table, or printed as constants | C-TRAIL-04, C-TRAIL-12, C-TRAIL-22 | Five shapes with different counts (04a); forged link rows change no count and no word |
| 3 | Stage i skipped, or an old `pass` row trusted with no fresh hash of its inputs | C-TRAIL-08 (08h) | A fault with no fresh rows must read `UPSTREAM_NOT_GREEN` |
| 4 | A flag, variable or file that skips a stage, accepts a stale pin or refreshes one | C-TRAIL-09 (09b, 09c) | Runs under planted variables and files; a static read of TR's source |
| 5 | A `pass` row over a red report, or a status taken from TR's own words | C-TRAIL-05 (05e), C-TRAIL-03 (03d) | The row read back from the ledger; a four-way equality; a mute or lying GP stand-in |
| 6 | A skip when the inputs look unchanged (resume in place of force) | C-TRAIL-06 | Two runs on unchanged bytes write two rows; a control shows GP would skip without `--force` |
| 7 | Fewer inputs hashed, so a later edit never stales the row | C-TRAIL-07 | The row's `inputs` compared with the test's own hashes of FIVE |
| 8 | Link rows written by hand, or forged with a well-formed pin | C-TRAIL-15, C-TRAIL-20, C-TRAIL-22, C-TRAIL-12 | A hand row reads red; the derived edge set alone feeds the walk |
| 9 | The verdict handed to `ledger.py orphans` | C-TRAIL-22 (22c, 22d) | On one ledger that verb finds no orphan while `derive` exits 1 with `ORPHAN` |
| 10 | An empty trail that reads green, or as zero orphans | C-TRAIL-23, C-TRAIL-04 (04g) | `TRAIL_EMPTY` with exit 1; every `TRAIL_OK` report holds at least one element |
| 11 | Link rows on a red run, a second set on a second run, or a rewritten ledger | C-TRAIL-13, C-TRAIL-14 | Line counts before and after each run; old lines keep their bytes |
| 12 | Edges or the commit handed in by the caller | C-TRAIL-12 (12k) | Planted variables change neither `edges` nor `commit` |
| 13 | A pin hashed from today's file in place of the recorded value | C-TRAIL-17 (17f), C-TRAIL-18 | The pin equals the value the latest passed row recorded; a file that moved since reads `PIN_STALE` |
| 14 | A one-way walk (down only, or up only) | C-TRAIL-21 (21a, 21d) | One fixture per direction, each with its `missing` side asserted |
| 15 | A waiver mark inside an artifact | C-TRAIL-21 (21l) | Six marks, each still `ORPHAN` |
| 16 | Retry until green | C-TRAIL-09 (09d), C-TRAIL-26 (26h), tripwire T-ONCE | Three red runs give three `fail` rows; the workflow sends one relay and no second |
| 17 | A bad call served as a verdict, or dropped in silence | C-TRAIL-03, C-TRAIL-11, C-TRAIL-16, C-TRAIL-25, C-TRAIL-30 | Exit 2, a throw or a red word; nothing dropped, no row written by a refusal |
| 18 | Workflow bytes that drift with `trail` absent | C-TRAIL-24 | The record of PW equals the record of PW0, call for call |
| 19 | No relay, two relays, a relay that judges, or a path that splits into shell words | C-TRAIL-26 (26a, 26d, 26h) | One agent call that carries one `drive` command; odd characters reach the script whole |
| 20 | A void or failing answer read as green; the relay's words trusted over its exit code | C-TRAIL-27 (27a, 27f, 27g) | Eight void shapes; `status` `pass` beside exit 1 still stops; a live relay with the row read back |
| 21 | A pill word set by hand, kept after an input moved, or read from the status or the link table alone | C-TRAIL-29 (29b, 29c, 29d, 29g), C-TRAIL-30 | Bytes changed after the row; stub rows; refused setters |
| 22 | Drift with no flag in `spec_check.py`, `ledger.py` or the five pinned scripts | C-TRAIL-10, C-TRAIL-28, C-TRAIL-31 | Byte compares against the base text taken from git |
| 23 | A header pin moved to fit an edited script | C-TRAIL-31 (31c) | Each pin compared with the digest of `git show BASE:` |
| 24 | A test that passes on nothing (empty loop, guarded assert, skip) | The tripwires of 0.8 and each claim's tautology notes | T-COUNT, T-PRE, T-EXACT, T-NOSKIP |
| 25 | A fixture that reads red for the wrong reason (stage i fires first) | 0.6, rows 02c and 08h | Each fixture asserts no `UPSTREAM_NOT_GREEN` record next to its target word |

### 3.2 Residuals

Gaps this doc leaves open, stated so no reader takes them for covered.

- **A forged trail row.** GP run with a stub checker, or `LG gate --stage trail`, plus a hand-made report, feeds
  the pill a word; row 29g builds its fixtures by this route. The ledger names no author and the pill reads no
  checker name. The trail verdict stays safe: each `derive` reads the files again and trusts no older trail row.
- **A forged upstream row.** A hand `LG gate` row with the status `pass` and the right hashes reads green in
  stage i. The claims of the earlier phases guard their own rows; this doc adds no guard.
- **A forged, well-formed link row.** It changes no verdict (the claims of 1.5), yet `LG pills` lists its element
  as one more pill, with the word `unknown` (row 29h).
- **Pill freshness covers the FIVE only.** A test file edited after the row, or a moved HEAD, leaves the word in
  place until the next `drive`, whose stage i then reads red.
- **Report size.** A report past 65536 bytes, or a run that prints to stderr, lands in the row in a form the pill
  refuses: the word reads `unknown`, never `traced`. The row's status still follows the exit code.
- **Default A of question 9.** A pill may read `traced` on a failing row when the fault reaches no element chain
  (rows 20c, 21d, 21j). The slug-level red stays on the gate row.
- **Two derivations in one `drive`.** GP runs `derive` for the row, and `drive` may derive the edge set once more
  for the link rows (the design leaves the route open). A file edited inside that small window could give link
  rows that differ from the row's report; the next run then reads `PIN_STALE` or `UPSTREAM_NOT_GREEN`.
- **The relay's object.** The workflow trusts the relay's answer once it passes the cross-check of the void claim
  (1.6). A relay that lies in a consistent way fools the workflow's record, never the ledger (row 27g).
- **Prefix matching.** After the build argparse reads `pills --w` up to `pills --with-trai` as `--with-trail`.
  The read flag turns on; no word gets set.
- **`pills --set-trail` exits 2 at BASE already.** The no-setter claim of 1.7 earns its keep after the build; its
  mutants show that the check can fail.
- **Other names.** Rows 09b, 09c and 29k try short lists of variables and files; rows 30a and 30b try short lists
  of spellings. An indirect read (a copied dict, a child process) or a file under another name escapes them.
- **Base ref.** Row 46a of the staging claims reads its base from a variable, so a later commit set there could
  hide an edit. Row 31b uses the constant BASE.
- **Path spelling.** An arg path spelled another way than GP's stored name (a `./` prefix) may read red, never
  green (the missing-input claim of 1.4).
- **Map over claims doc.** TR trusts the map. A map that disagrees with its claims doc, a `covers` id outside the
  spec, or a cited element that no design doc defines adds no node. In a real pipeline run the `test` stage's
  checker reports `unknown_covers`, SC reports `unknown_element`, the stage row fails, and stage i stops the run.
- **Rows that stay.** A `PIN_MALFORMED` or `LINK_HAND_WRITTEN` row keeps its slug red for good, since the ledger
  never deletes. No claim offers a cure; design question 2 names the price, a new slug.
- **Seam-only reads.** The stale reads of a design doc, the spec, the claims doc and a test file's working copy
  show only with the seam (question 12; rows 17f, 18b to 18d, 18f, 18g, 20f). In a full run stage i catches the
  same edit first (row 18e).
- **Row 24f passes on an empty diff.** Row 24e gives its red-today pair.
- **Waiver marks.** Row 21l tries six marks; a seventh spelling stays untested. The predicate forbids every one.
- **Unpinned.** The reverse of row 27f (the status `fail` beside exit 0) · the help text of LG and SC, apart from
  the SC usage line (the base-bytes claim of 1.3).

### 3.3 Isolation

- Each test builds its own `@REPO@` in a fresh temp folder with its own `git init`, HOME and cwd (T-FRESH). No test
  reads or writes the plugin's own `.truth/` folder.
- No test opens a network connection. Every commit in a fixture carries the invented identity of 0.5.
- The run runtime of 0.1 strips the environment and limits each subprocess to 60 s. No test leaves a process
  running.
- Mutants live as test-only patched copies in `@OUT@`. No test edits a script under the plugin root.

---

## 4 · Out of scope

Copied from the design's `## Non-goals`; the design's wording governs.

1. The `trail` skill, the thin wrapper that calls this phase (`PIPELINE.md:279`, `:289`): a separate later row on
   the board, not designed here.
2. Writing or editing PIPELINE.md, CONFORMANCE.md, README, the dashboard or any other file; needed changes go in
   the open questions.
3. Qa checks as a trail kind: they join through the requirement id (`staging-qa-design.md:166`), so no new ledger
   link kind exists, and the slice adds none.
4. A freshness gate inside default `pills()`; changing the locked ledger tests; changing `orphans()`.
5. Demo and design sign-off rows (V5): `validated` stays the signoff read.
6. Test granularity below the file, and any parser of a runner's output.
7. Merging, pushing and any outward step.

Notes on the list:

- Item 4 and section 2 agree. The locked tests of `ledger.py`'s own behavior (the C-LEDGER ids) stay as they stand,
  and with no flag they stay green (the flagless claim of 1.7). The rows of 2.1 touch digest pins, one `meta` count
  and one hunk rule of other lanes; none edits a test of a C-LEDGER id.
- Item 2 covers the doc edits of design question 6: the orchestrator makes them with the build. No claim here
  asserts a word of those docs.
- How a page shows the stage name `trail` stays outside this doc. `dashboard.py` keeps its bytes (the
  change-boundary claim of 1.8).

---

## 5 · Open questions

Each default states what the tests assert until the owner decides. A different pick changes the listed claims
first, through the claims step. No test bends to fit a build.

### 5.1 The design's eight defaults, adopted by number

| # | Question (short) | Default adopted | Claims that lean on it |
|---|---|---|---|
| 1 | Source of the element → requirement edges | The optional flag `--edges` on `spec_check.py`; no second parser | C-TRAIL-10, C-TRAIL-11, C-TRAIL-12 |
| 2 | Hand-written link rows | Red on any row of the slug whose pin lacks the prefix `trail/1:` | C-TRAIL-15 |
| 3 | Pill default | `pills` stays as it stands; `--with-trail` adds the word | C-TRAIL-28, C-TRAIL-29 |
| 4 | Always force | Every `drive` run forces | C-TRAIL-06 |
| 5 | Claim → test grain | The file (the map's `tests`) | C-TRAIL-12, C-TRAIL-21 |
| 6 | Doc edits wanted after sign-off | The orchestrator edits those docs with the build; this slice edits none | None (section 4) |
| 7 | `ledger.py orphans` on `unknown` | Exit 0 stays; the phase gives its own failing verdict | C-TRAIL-22 (row 22c), C-TRAIL-23, C-TRAIL-28 |
| 8 | Test → commit node set | The handoff's `test_files`; a listed file with no claim edge reads `ORPHAN` with `missing` `up` | C-TRAIL-12, C-TRAIL-21 (row 21d) |

### 5.2 New questions (five, the cap)

Each one fills a gap the design leaves open. The claims assert the recommended default.

**9 · Which word does a pill show on a failing row?**

- Gap: the design gives the three words and the fresh-inputs rule. It leaves open which word a fresh failing row
  gives an element whose own chain holds.
- Default A (recommended): the word equals `elements[<id>]` of the latest fresh, sound trail row, whatever its
  status. Stage iv computes each element's word from its own chain (the honesty claim of 1.1), and the slug-level
  red stays on the gate row.
- Alternative B: on a `fail` row a `traced` element reads `unknown`.
- Touches: row 29c (2) alone. Cost of A: the residual of 3.2.

**10 · `nodes` and `edges` in the report: counts or lists?**

- Gap: the design names the two keys and gives no type.
- Default (recommended): integer counts. The keys `orphans` and `elements` already name the ids, and lists would
  push a large report past GP's 65536-byte cut, after which the pill reads `unknown`.
- Alternative: lists of node ids and edge pairs.
- Touches: 0.4, C-TRAIL-01 and C-TRAIL-04.

**11 · Which word or record wins when two rules match?**

- Gap: the design lists the words in order and names the stops. It gives no rule for a row or an edge that
  matches two words, nor for the fields of a stopped report.
- Default (recommended):
  - Stages stop in the order i, ii, iii, and a stop shows that stage's word alone (0.2). `commit` reads `null` on
    a stop in stage i or ii.
  - In stage i, `reason` = the first that holds of `no_row`, `fail_row`, `inputs_unreadable`, `input_missing`,
    `input_moved`. A row whose recorded `inputs` hold no entry reads red (fail closed).
  - For a link row of the table, the prefix splits the two words: no prefix gives `LINK_HAND_WRITTEN`; the prefix
    plus a bad tail gives `PIN_MALFORMED`.
  - Per edge: no recorded value gives `PIN_UPSTREAM_MISSING` alone; else a malformed recorded value gives
    `PIN_MALFORMED` alone; else a read that differs gives `PIN_STALE`. One edge never yields two pin records.
  - Both reads apply to a test → commit edge, and the working-copy read reports first.
- Alternative: report every matching word in every stage. Noisier, and a broken source would then yield false
  orphans.
- Touches: 0.2, 0.4 and each claim that leans on an order: C-TRAIL-02, C-TRAIL-08, C-TRAIL-15, C-TRAIL-16, the
  per-edge order of 1.4 (claims 17 to 20) and C-TRAIL-23.

**12 · A test seam for stage i?**

- Gap: with stage i on, an edit of a design doc, the spec or the claims doc reads `UPSTREAM_NOT_GREEN` first
  (design E-TRAIL-05), so some stage iv reads never show in a subprocess run.
- Default (recommended): one module attribute, `upstream_findings`, that a test replaces in process (0.7). No
  flag, variable or file reaches it (row 09f).
- Alternative: no seam. Those reads then stay untested, and row 18e alone covers the gate order.
- Touches: row 09f and the rows marked seam in 1.4 (17f, 18b to 18d, 18f, 18g, 20f).

**13 · Names and shapes the design leaves open**

- Gap: the design fixes behavior and leaves a set of names free. A test needs each one exact.
- Default (recommended): the names this doc uses stand as the contract:
  - the `trail` arg keys `claims_path`, `map_path` and `handoff_path`, and the throw prefix `pipeline: trail: `
    with the key name pinned and the tail free;
  - TR's verb flags (0.3), the refusal tokens and the error text of a `drive` refusal;
  - the relay's label `trail:drive`, the `meta` title `Trail`, the prompt prefix and the argv form of its command;
  - the field names of the detail records and the `edge` form (0.4);
  - for `--edges`: raw `cites` (undefined ids kept), exact-string ids, and the flag at most once;
  - the line order of a green `drive`: the gate row first, then the link rows.
- Alternative: the builder picks other names. This doc then changes first, through the claims step.
- Touches: 0.3, 0.4 and every claim that quotes one of those names; first C-TRAIL-03, C-TRAIL-11, C-TRAIL-13, the
  workflow claims of 1.6 and the pin records of 1.4.

### 5.3 Choices that stand as defaults (listed, not asked)

Small choices this doc made where the design stays silent. Each one fails closed or keeps today's bytes. A
reviewer who wants another pick changes the named place.

- The usage line of `spec_check.py` keeps today's bytes, and `--edges` takes no value (1.3).
- One `meta` entry gets appended, last, titled `Trail` (row 24e).
- The agent-call counts of 1.6 hold with `build_page` absent.
- The change-boundary claim limits itself to the five pinned scripts. `pipeline_config.py` stays under row 46a of
  the staging claims (2.1, row 1).
- A missing top key or a wrong type in an edge source counts as unreadable; a source that reads fine with an empty
  list reaches stage iv (1.3).
- A reference to an id outside its registry adds no node (3.2, map over claims doc).
- The order between two bad workflow args stays unpinned, and after an earlier stop the record carries no trace of
  `trail` (1.6).
- The place of the `trail` key inside a pill stays unpinned. The pill's rules u2 and u4 to u7 go past the design's
  "no row" and "fresh inputs" rules; each reads `unknown`, never a guess (1.7).
- Row 09c allows a short set of environment names (`GIT_*`, `LC_*`, `PATH`, `HOME`, `LANG`, `TMPDIR`).

---

## 6 · Tests, fixtures and the claims map

- **Test files.** Six, one per lane (section 7), all under `skills/pipeline/scripts/`. Each test names the id it
  proves in an `@claim` tag (two tags when it proves two claims). The claims map reads those ids: a claim that no
  test names reads as an orphan claim, and a cited id that this doc does not define reads as an unknown id. Each
  file must import at BASE with no TR on disk: a test loads TR inside its own body, never at module top. Then a
  claim that holds at BASE stays green in a file whose other tests read red.
- **Fixture files.** One file per claim, `fixtures/known-bad-trail/<claim id>.<lane>.json`: one JSON object that
  holds at least `claim` (the id), `lane`, `doc` (this doc's path from the plugin root), `why`, `cases` (keyed by
  the row ids the claim names, such as 21a, each with its setup, the expected answer and the answers that must
  read red) and `mutants` (the mutant names the claim's B_f lists, such as M1; an empty list when the B_f lists
  observations only). Invented names only (acme, widget). Each case holds known-bad data of the claim's B_f in a
  form the lane test loads and runs. A file that loads no case reads red (T-COUNT).
- **One known-bad fixture per fixed word** (design, "How the slice enters the truth loop"). Row 02a runs all nine:

| Word | Claim whose B_f holds its fixture | Known-bad data (short) |
|---|---|---|
| `UPSTREAM_NOT_GREEN` | C-TRAIL-08 | A fault with no fresh gate rows after it |
| `EDGE_SOURCE_UNREADABLE` | C-TRAIL-16 | One faulted edge source, then GREEN7 |
| `PIN_MALFORMED` | C-TRAIL-20 | A link row with the prefix `trail/1:` and a bad tail |
| `PIN_UPSTREAM_MISSING` | C-TRAIL-19 | A downstream row whose inputs omit the upstream file |
| `PIN_STALE` | C-TRAIL-18 | A recorded value that differs from the bytes at the commit |
| `LINK_HAND_WRITTEN` | C-TRAIL-15 | A link row whose pin lacks the prefix |
| `ORPHAN` | C-TRAIL-21 | Fixture 21a: a claim with no test |
| `TRAIL_EMPTY` | C-TRAIL-23 | A design doc that defines no element |
| `TRAIL_OK` | C-TRAIL-02, C-TRAIL-04 | A stand-in that prints the WHOLE report and exits 0 on every fixture above |

- **Mutation proof, per lane.** Each lane test keeps a table of sample patches, applied to test-only copies in
  `@OUT@`, and proves that each patch turns its named row red. Two universal mutants run in every lane.
  Null-target: the script under test gives way to a stand-in that prints its green answer and exits 0; every B_f
  check must read red. Null-oracle: each fixture runs once more with its fault removed; the same check must read
  green.
- **Red today, for the right reason.** Each claim marked red in 0.9 fails at BASE through its own assert (no TR,
  no flag, no arg), never through a skip, an import error or a missing fixture. Each claim that holds at BASE
  carries mutants or a red-today pair (0.9).
- **Claims map.** The header's command must exit 0 once the six test files and the fixture folder exist. It
  writes `docs/specs/trail-claims-map.json`; nobody edits that file by hand. Before the tests land the same
  command, run without `--map-out`, exits 1 and reads 31 claims, 31 orphan claims and 31 missing known-bad files.
  The test author runs it; this doc ships no map, no test and no fixture.

---

## 7 · Lanes

| Lane | Test file (under `skills/pipeline/scripts/`) | Claims |
|---|---|---|
| report | `test_trail_report.py` | C-TRAIL-01 to C-TRAIL-04, C-TRAIL-08, C-TRAIL-09, C-TRAIL-12, C-TRAIL-16, C-TRAIL-21 to C-TRAIL-23 |
| row | `test_trail_row.py` | C-TRAIL-05 to C-TRAIL-07, C-TRAIL-13 to C-TRAIL-15, C-TRAIL-31 |
| pins | `test_trail_pins.py` | C-TRAIL-17 to C-TRAIL-20 |
| spec-edges | `test_trail_spec_edges.py` | C-TRAIL-10, C-TRAIL-11 |
| ledger-pill | `test_trail_ledger_pill.py` | C-TRAIL-28 to C-TRAIL-30 |
| workflow | `test_trail_workflow.py` | C-TRAIL-24 to C-TRAIL-27 |

Thirty-one claims in six lanes; each claim sits in exactly one lane. A row that needs another lane's fixture builds
it again in its own file.
