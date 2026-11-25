# Build dashboard — spec

Design: `docs/design/build-dashboard-design.md` (E-DASH-01…06, signed off by the owner on revision 8 with
all 15 open-question defaults as written). Checked by `skills/pipeline/scripts/spec_check.py --spec <this
file> --design <that file>`. Builds one script, `skills/pipeline/scripts/dashboard.py`, one starter page,
`skills/pipeline/templates/build-dashboard.html`, and binds one optional arg, `build_page`, of
`skills/pipeline/scripts/pipeline.workflow.js` (which also gains the `dashboard-lint` phase, only with that
arg). Conventions mirror `gate_phase.py` and `ledger.py`: standard library only, `python3 -I` from any
directory, free text on stderr. The built tools this spec reads are `ledger.py` (row shapes, the input-hash
formula of `input_hash`, rebuild order), `gate_phase.py` (`line_fault` and `replay_record`, the
`spec-inspection` counting rule, the stage and slug patterns, checker naming), `pipeline_config.py`
(`evaluate_runner`, `read_proof`, `Collector`) and `pipeline.workflow.js` (`A`, `S`, `RELAY`, `isVoid`,
`stop`, `keep`, `done`, `collapse`, `REPORT`); the spec adds no edit to any of the first three scripts or to
`pipeline_config.py` (R-DASH-21). The plugin names no project, company or person.

Revision 2 (2026-11-21): fixes eight inspection blockers. The data block escapes name three different
escapes (R-DASH-10); the copy and ignore file join the files `--emit-stripped` writes, ignore file first
(R-DASH-01, R-DASH-14); the lint gate takes every `docs/design/*.md` as an input (R-DASH-20, open question
14); a non-local runner that is not proven reads amber (R-DASH-07); the reason order is per path
(R-DASH-04); the lint chip skips the copy path for reasons 2 to 4 (R-DASH-12); the refresh count holds for
`dashboard: false` and says what it is with `dashboard` true (R-DASH-19); `item_close` may repeat an id
(R-DASH-03). Seven small defaults also land: refresh labels (R-DASH-19, R-DASH-20), chip text for a runner
missing from the config (R-DASH-07), a lint row with no copy input (R-DASH-12), the 24 h constant
(R-DASH-05), the "no design docs" fault last (R-DASH-13), the `.truth` check after collapsing
(R-DASH-18), and a schema for the refresh answer (R-DASH-19). The design file stays as signed.

How the design's 15 signed open-question defaults land here: 1 (committed page) → R-DASH-02 and R-DASH-11;
2 (four colors) → R-DASH-04; 3 (no "building now" color) → R-DASH-04 and R-DASH-16; 4 (the plugin's own
tracker moves into a tagged page) → Non-goals (a later slice after this build); 5 (clock-bound pass) →
R-DASH-05; 6 (`dashboard: false` chip) → R-DASH-05; 7 (sign-off not pinned to the design's bytes) →
R-DASH-16; 8 (refusals write no row) → R-DASH-16; 9 (rings read amber for now) → R-DASH-16; 10 (phase to
ring map) → the phase table below; 11 (config read through `evaluate_runner`) → R-DASH-07; 12 (refresh fills
every slug) → R-DASH-19; 13 (lint scope: every design element needs a shape) → R-DASH-13; 14 (`.truth/`
creation) → R-DASH-01 and R-DASH-14; 15 (ignoring the copy) → R-DASH-14.

## The phase table (fixed; every requirement below uses these names, in this order)

| # | Phase | Ledger source | Ring |
|---|---|---|---|
| 1 | design-signoff | signoff rows whose decision id does not start `DEMO-` | 3 |
| 2 | spec | gate, stage `spec` | 1 |
| 3 | spec-inspection | gate, stage `spec-inspection` | 1 |
| 4 | dashboard-match | gate, stage `dashboard-match` | 1 |
| 5 | claim | gate, stage `claim` | 0 |
| 6 | test | gate, stage `test` | 0 |
| 7 | review | gate, stage `review` | 0 |
| 8 | handoff | gate, stage `handoff` | 0 |
| 9 | build | gate, stage `build` | 0 |
| 10 | infra-proof | gate, every stage `infra:<runner>` (R-DASH-07) | 0 |
| 11 | codebase | gate, stage `codebase` | 0 |
| 12 | staging | gate, stage `staging` | 1 |
| 13 | mike-test | gate, stage `mike-test` | 2 |
| 14 | demo | signoff rows whose decision id starts `DEMO-` | 3 |
| 15 | dashboard-lint | gate, stage `dashboard-lint` | 1 |
| 16 | trail | gate, stage `trail` | 3 |

The four colors are `green`, `amber`, `red` and `grey`; their chip states are `passed`, `stale`, `failed`
and `not run`, in that order. A gate stage that the "Ledger source" column does not name, and that does not
start `infra:`, never colors a shape; the page lists it by name under "other rows" (R-DASH-10). The phase
names `design-signoff`, `infra-proof` and `demo` are not gate stages, so a gate row with one of those stage
names is an "other row".

## Requirements

Unless it says otherwise, each Pass/fail line starts from a fresh scratch repo that holds a ledger built
with `ledger.py` and a page copied from the starter, runs its steps in the order written on that one repo,
and reads the page's data block (R-DASH-10) rather than the drawing.

#### R-DASH-01 · Command line, modes, exit codes and the printed JSON
Elements: E-DASH-02, E-DASH-03, E-DASH-06
The script runs as `dashboard.py --repo <dir> --page <path> [--slug <slug> …] [--check | --lint | --emit-stripped]`.
With no mode flag it is in write mode (R-DASH-02). `--repo` and `--page` are required; `--repo` names an
existing directory. `--page` as typed is resolved against `--repo` when relative; the resolved path, links
followed, must lie inside the realpath of `--repo`, must not lie inside `.truth/`, and must not be a
directory. `--slug` may repeat; each value matches `[A-Za-z0-9][A-Za-z0-9._-]*` in full (a trailing newline
fails); repeats of one value count once; `--slug` belongs to write mode and `--check` only. At most one mode
flag may be given, once. The script takes no other flag, so no flag, environment variable or file can set
a color; an abbreviation such as `--rep` is an unknown flag. A usage refusal is one of: a missing required
flag; a `--repo` that is no directory; an unknown flag; a flag without its value; a bare argument; a
repeated `--repo`, `--page` or mode flag; two different mode flags; `--slug` with `--lint` or
`--emit-stripped`; a bad `--slug`; a bad `--page`; `-h` or `--help` (help text on stderr, nothing checked).
Exit codes: 0 = the write happened or was not needed, the page matches, the lint is clean, or the copy was
written; 1 = `--check` found the page differs (R-DASH-11) or `--lint` found a fault (R-DASH-13); 2 = any
usage refusal, a page that does not exist or cannot be read, a replay fault (R-DASH-03), a page with no
single marker pair (R-DASH-02), or any other fault. On exit 0 and exit 1 stdout holds exactly one JSON
object, one line: write mode, `--check` and `--emit-stripped` print the keys `ok`, `out`, `changed`, in that
order (`ok` true if and only if the exit is 0; `out` the `--page` value as typed, or for `--emit-stripped`
the path `.truth/dashboard-lint/page-stripped.html`; `changed` a boolean, R-DASH-02, R-DASH-11, R-DASH-14);
`--lint` prints the keys `ok`, `page`, `faults` (R-DASH-13). On exit 2 stdout is empty and stderr holds one
reason line. On exit 2 no file is created, changed or removed anywhere, `.truth/` included, with one exception: an
I/O error inside `--emit-stripped`, after its checks passed, may leave the ignore line it had already written
(R-DASH-14). Only write mode and `--emit-stripped` ever write a file. Write mode writes only the `--page`
file. `--emit-stripped` writes only these three, in this order: `.truth/.gitignore` (when it needs a line),
the folder `.truth/dashboard-lint/` (when missing) and the stripped copy
`.truth/dashboard-lint/page-stripped.html`. `--lint` and `--emit-stripped` read no ledger.
Pass/fail: with a two-slug ledger and a starter page, `--repo R --page docs/design/build-dashboard.html` exits 0 and prints `{"ok": true, "out": "docs/design/build-dashboard.html", "changed": true}`; the same call again prints `"changed": false`; `--repo R --page P --bogus`, `--rep R`, `--repo R --page P --slug 'a/b'`, `--page ../x.html`, `--page .truth/p.html`, `--check --check`, `--check --lint`, `--lint --slug a`, a missing `--page`, and `-h` each exit 2 with empty stdout and no new file; a repo with no `.truth/ledger.jsonl` exits 2 in write mode and `.truth/` still does not exist; `--emit-stripped` creates no file other than the three named above.

#### R-DASH-02 · Write mode rewrites only the data block of the committed page
Elements: E-DASH-01, E-DASH-02
The page is one self-contained HTML file the design author commits with the design docs (default place
`docs/design/build-dashboard.html`, named by `--page`). It holds exactly one marker pair: the comment
`<!-- build-dashboard:data:begin -->` once and the comment `<!-- build-dashboard:data:end -->` once, begin
before end (open question 1). The data region is every byte strictly between the two markers. Write mode
reads the page, replaces the data region with `\n` + `<script type="application/json" id="build-data">` +
the data block (R-DASH-10) + `</script>` + `\n`, and keeps every other byte of the page. A page with no
marker, a repeated marker, a marker out of order or a missing begin or end marker exits 2 and writes
nothing. A page that does not exist exits 2; the script never creates a page (open question 2). When the
new bytes equal the old bytes the file is not rewritten and `changed` is false; otherwise the page is
written to a temporary file in the page's folder and then replaced by a rename, with the old permission
bits, so a fault never leaves half a page. The strip of a page (used by R-DASH-12 and R-DASH-14) is the
page with its data region replaced by a single `\n`; a page whose region is already `\n` equals its strip.
Pass/fail: after a write, the strip of the page equals the strip of the starter byte for byte, the bytes outside the data region equal the bytes before the write, and the region parses as JSON inside the one `<script>` element; a page with two begin markers, with the end marker first, and with no marker each exit 2 and leave the file's bytes and modification time as they were; with the page deleted the call exits 2 and creates no file.

#### R-DASH-03 · The ledger is replayed in memory; no command sets a status
Elements: E-DASH-02
The script reads `<repo>/.truth/ledger.jsonl`, `<repo>/.truth/pipeline.toml` (R-DASH-07) and the files the
rows name, and nothing else about the build: it never opens or writes `.truth/ledger.db`, never creates
`.truth/`, reads no hand-kept list, no environment variable that changes a color, no clock and no network.
It never instantiates the `Ledger` class of `ledger.py`. The replay applies the line rules of `gate_phase.py`
(`line_fault` and `replay_record`): a line that is not valid UTF-8, not JSON, not a JSON object, has no `op`
or an `op` outside `artifact`, `gate`, `link`, `item`, `signoff`, `item_close`, has no integer `id` (a
boolean, a fraction or a value outside the signed 64-bit range is no integer), holds a list or an object as
a value, names a key that is no column of its `op`, repeats an `id` within one `op` other than
`item_close`, or (for `item_close`) has no `closed_by`; an `item_close` may repeat an id, since `ledger.py`
allows a double close and `replay_record` exempts `item_close` from the duplicate check; and a file whose last byte is not a newline. Blank lines are skipped. On top of those, a
replay fault is any `gate`, `signoff`, `link` or `item` row missing a field this spec reads (gate: `slug`,
`stage`, `checker`, `status`, `input_hash`, `at`; signoff: `slug`, `element_id`, `decision_id`, `verdict`,
`at`; link: `slug`, `from_kind`, `from_id`, `at`; item: `gate_id`, `status`, `at`), a value of the wrong
type (every one a string, except an item's `gate_id`, an integer that is no boolean), an empty `at`, a gate
`status` other than `pass` or `fail`, or a signoff `verdict` other than `yes` or `no`. An `item_close`
closes the item with that `id` in file order, as `ledger.py rebuild` does, and names no slug. Within one
table "latest" means the highest `id`, never file order. A fault exits 2, stderr reads
`dashboard.py: ledger line <n>: <why>`, and no page is written. The slugs shown are the `--slug` values, or,
with none given, every distinct string `slug` of a replayed row, in ascending code point order; a `--slug`
that no row names shows as an all-grey row; with no `--slug` and no slug in any row the script exits 2
(open question 10).
Pass/fail: a ledger with one line `not json` exits 2 and stderr names line 1; a gate row with no `input_hash` exits 2; a repeated gate `id` exits 2; a repeated `item_close` id exits 0 and the item reads closed; a file without its final newline exits 2; a row with an unknown key exits 2; each leaves any existing page byte for byte as it was; after a run on a good ledger `.truth/ledger.db` does not exist and every file under `.truth/` has the bytes and modification time it had before.

#### R-DASH-04 · Gate-phase colors: four colors, derived from the latest row
Elements: E-DASH-02
For every slug and every phase whose source is a gate stage (every phase of the table except design-signoff,
infra-proof and demo), the latest gate row of that slug and stage decides the color:
- no row → `grey`, state `not run`;
- the latest row has `status` `fail` → `red`, state `failed`, whatever else holds;
- the latest row has `status` `pass` and one of the reasons below applies → `amber`, state `stale`, the
  first reason in this order (the chip names it):
  1. `inputs not parsed`: the stored `inputs` is not a JSON string holding a list of objects that each
     have a string `path` and a string `sha256`;
  2. `input outside repo`: a stored path that is absolute, holds a `..` segment, or resolves (links
     followed) outside the repo; the reason never prints that path;
  3. `input missing <path>`: a stored path that is no regular file after following links;
  4. `input unreadable <path>`: a regular file whose bytes cannot be read;
  5. `input changed <path>`: the file's sha256 now differs from the stored one;
  6. `input hash differs`: every stored file matches, yet the hash formed from them as `ledger.py` forms an
     input hash (sha256 of the sorted `<path> <sha256>` lines joined by `\n`) is not the row's `input_hash`;
  7. `open findings <n>`: the gate row has `n` ≥ 1 item rows with `status` `open` after the closes of
     R-DASH-03 and `gate_id` equal to the row's `id`;
  (R-DASH-05 adds two reasons for two phases, and R-DASH-12 changes what steps 1 to 6 read for one stage).
  Reasons 1 to 6 resolve in this order: test reason 1 on the whole `inputs`; if it does not apply, take the
  stored paths in ascending code point order and, for each path, test reasons 2, 3, 4 and 5 in that order;
  the first path with a hit names the reason and that path; only when no path hits, test reason 6; then
  reason 7;
- otherwise `green`, state `passed`.
The stored `inputs` are the only file list, so an input that a later run would add cannot show. There is no
fifth color and no "building now" state: a phase under way with no row reads `grey`. Chip text is the state
word, then `: <reason>` for `stale`. A failed latest row wins over everything else: the checks above run
only for a passing latest row.
Pass/fail: a slug whose `handoff` row passed reads green; after one stored input is edited it reads amber with `input changed <that path>`; after the file is deleted it reads amber with `input missing <that path>`, never green; with the edit undone it reads green again; with a passing row and an open item it reads amber with `open findings 1`, and green again after `item --close`; a slug with a failed `review` row reads red whatever its inputs hold; a slug with no `claim` row reads grey with text `not run`; a stored `inputs` of `"nonsense"` reads amber `inputs not parsed`; a stored path `../x` reads amber `input outside repo`; a row storing paths `a.md` (edited) and `b.md` (deleted) reads `input changed a.md`, never `input missing b.md`; a row storing `a.md` (deleted) and `b.md` (edited) reads `input missing a.md`; a row whose stored hash is wrong with every file unchanged reads `input hash differs`.

#### R-DASH-05 · The spec-inspection and dashboard-match chips
Elements: E-DASH-02
Two phases add one reason each, placed after reason 7 of R-DASH-04 and only for a latest row that passed:
- `spec-inspection` (reason `not an inspection row`): the row's `checker` is not `inspection`, or its
  `model` is no string or holds no character that `str.strip()` keeps; this is the test `gate_phase.py`
  applies for a resume hit of an `-inspection` stage;
- `dashboard-match` (reason `older than 24 h`): the ledger time (R-DASH-10) minus the row's `at` is more
  than 86 400 seconds; both times read as `%Y-%m-%dT%H:%M:%S`, and a time that does not parse gives amber
  with the reason `age unknown` instead (open question 6). The 86 400 s is a fixed constant of the chip; it
  does not read the workflow's `max_age_hours` arg (default 24), which only the checker uses when it runs; A green `dashboard-match` chip reads
  `passed, <n> h old` with `n` the whole hours of that age; a grey one reads `skipped or not run`, since
  the ledger cannot tell a run with `dashboard: false` from one that has not reached the phase (open
  question 7).
Pass/fail: a failed latest `spec-inspection` row with no model reads red; a passing one written by `ledger.py gate` with `--checker spec_check.py --model opus` reads amber `not an inspection row`; with `--checker inspection` and no `--model` the same; with both it reads green; a passing `dashboard-match` row 25 hours older than the newest row of the ledger reads amber with `older than 24 h`, one 23 hours older reads green with text `passed, 23 h old`, one exactly 24 hours older reads green with `passed, 24 h old`, whatever `max_age_hours` a run was given; a slug with no `dashboard-match` row shows `skipped or not run` on a grey chip.

#### R-DASH-06 · Sign-off phases: design-signoff and demo
Elements: E-DASH-02
Phase `design-signoff` and phase `demo` read the slug's elements: the distinct `from_id` of the slug's link
rows with `from_kind` `element`. For each element a phase takes the latest signoff row (highest `id`,
whatever its slug) with that `element_id` among the rows it admits: `design-signoff` admits the rows whose
`decision_id` does not start `DEMO-`; `demo` admits only the rows whose `decision_id` starts `DEMO-`. Then:
no element → `grey`; else any element whose latest admitted verdict is `no` → `red`; else any element with
no admitted row → `grey`; else every element's latest admitted verdict is `yes` → `green`. These two phases
never read `amber`. Chip text is the state word. A sign-off is read as it sits: the ledger does not pin it
to the bytes of the design it signed.
Pass/fail: a slug with no element link shows design-signoff grey; with two elements, one `yes` and one with no signoff row, grey; after the second gets a `no`, red; after it gets a later `yes`, green; a signoff row with decision id `DEMO-1` and verdict `yes` leaves design-signoff unchanged and turns demo green only when every element of the slug has such a row; a later `DEMO-2` row with verdict `no` on one element turns demo red and leaves design-signoff unchanged.

#### R-DASH-07 · infra-proof: required proofs come from the project config
Elements: E-DASH-02
Phase `infra-proof` reads, for one slug, the gate rows whose stage starts `infra:`; the text after the colon
is the runner name. A proof is a pair (stage, checker); its row is the latest (highest `id`) gate row of the
slug for that pair, as `pipeline_config.py` reads a proof in `read_proof`. The script reads
`<repo>/.truth/pipeline.toml` as TOML with `tomllib` and, for every table of `runners` whose `kind` is not
`local`, calls `pipeline_config.evaluate_runner(repo, name, tbl, [], slug, gate_rows, item_rows, col)` once
per slug with the replayed gate and item rows as dictionaries (the keys the `gate` and `item` columns
name) and a fresh `pipeline_config.Collector()`; the findings the collector holds are discarded; the call
returns the runner's `info` dictionary (open question 9 settles which runners count). The script relies on
three of its keys: `info["proofs"]`, a map from each proof name of the runner's `proof` list to a state
dictionary whose `verdict` is one of `pass`, `failed`, `missing`, `stale`, `open` or `unknown`; `info["proven"]`,
true only when the runner's files are readable, `proof` is a non-empty list of strings with no repeated name,
and every proof's verdict is `pass` (false in every other case, a missing, empty or malformed `proof`
included); and `info["kind"]`. A local runner returns early with an empty `proofs` and a `proven` of
`None`, which is why it is skipped. The script never reads a runner as proven from an empty `proofs`: only
`proven` true makes a non-local runner green. An entry of `runners` whose value is no table (a string, a
number, an array) counts as a non-local runner that is not proven: the script does not call `evaluate_runner`
for it, and it reads amber at runner level with the reason `proof unread`, for every slug that has an `infra:`
row, as for any runner whose `proven` is not true. The config names it, so its stage is never `runner not in
config`, and a failed latest row of any checker on its stage reads red (it lists no checker). The config reads as readable when the file exists, parses, and
holds a `runners` table; otherwise it does not. The verdict of a required proof maps: `pass` → green; `failed` → red; `missing` → amber, reason `proof missing`; `stale` →
amber, reason `proof stale`; `open` → amber, reason `proof has open findings`; `unknown` → amber, reason
`proof unread`. A non-local runner whose `info["proven"]` is not true, and none of
whose proofs reads red or amber, reads amber at runner level with the reason `proof unread` (an empty,
missing or malformed `proof`, a repeated proof name, runner files that cannot be read, an unknown `kind`);
a runner-level reason sorts before that runner's proof reasons. A latest row of a checker the config does not list for its runner counts red when it failed
and has no effect when it passed. A stage `infra:<runner>` whose runner the config does not name reads amber
with the reason `runner not in config` when its latest row passed and red when it failed; its amber chip text
is `stale: runner not in config (<runner>)`. Combine in this order:
- the slug has no `infra:` gate row at all → `grey`, state `not run`;
- else any red proof → `red`, state `failed`;
- else any amber proof, any required proof with no row, or a config that is not readable → `amber`, state
  `stale`; the reason is the first in ascending (runner, proof) order (a runner-level reason has no proof
  and sorts first within its runner), or `no config`; the chip text is `stale: <reason> (<runner>/<proof>)`,
  `stale: <reason> (<runner>)` for a runner-level reason, or `stale: no config`;
- else `green`, state `passed`.
A runner of kind `local` requires no proof. The script never writes the config.
Pass/fail: with a config whose runner `r` is `ci-hosted` with `proof = ["lint", "canary"]`, its runner files present, and an `infra:r` canary row failed then a later `infra:r` lint row passed, the phase reads red; with a passing canary row and no lint row it reads amber, reason `proof missing`, text `stale: proof missing (r/lint)`, never green; with both rows passing on the runner files as they sit it reads green; after one runner file is edited it reads amber `proof stale`; with `pipeline.toml` deleted and a passing `infra:r` row it reads amber with text `stale: no config`; a slug with no `infra:` row reads grey even though the config requires proofs; with a runner `e` of kind `ci-hosted` whose `proof` is `[]`, missing, or the string `"lint"`, and a passing `infra:e` row, the phase reads amber with text `stale: proof unread (e)`, never green; with `proof = ["lint", "lint"]` and a passing lint row it reads amber `proof unread`; a stage `infra:gone` that the config does not name, latest row passed, reads amber with text `stale: runner not in config (gone)`; with `runners = {r = "ci-hosted"}` (an entry that is no table) and a passing `infra:r` row the phase reads amber with text `stale: proof unread (r)`, never green, and red when the latest `infra:r` row failed.

#### R-DASH-08 · Rings and the worst-color rule
Elements: E-DASH-02
Each phase belongs to the ring the phase table names. Per slug a ring takes its color from the colors of all
its phases, grey ones included: `red` if any phase is red; else `amber` if any phase is amber, or if the ring
mixes green with grey (work started, not finished); else `green` if every phase is green; else `grey`. Ring 0
holds claim, test, review, handoff, build, infra-proof, codebase; ring 1 holds spec, spec-inspection,
dashboard-match, staging, dashboard-lint; ring 2 holds mike-test; ring 3 holds design-signoff, demo, trail.
The same rule, called the worst-color rule, combines any list of colors into one: any red → red; else any
amber, or green mixed with grey → amber; all green → green; all grey → grey. A list of no colors reads grey.
Pass/fail: a ring with one red and one amber phase reads red; one with one green and one grey phase reads amber; one with every phase grey reads grey; one with every phase green reads green; with every phase of ring 1 green except staging (never written) ring 1 reads amber, and ring 2 reads grey while mike-test has no row.

#### R-DASH-09 · Shapes take their colors; one page serves many slugs
Elements: E-DASH-01, E-DASH-02
One page serves every slug in view (all slugs, or the `--slug` list). The script computes three maps for
the data block (R-DASH-10) and the page's script only paints them:
- a shape tagged `data-phase="<phase>"` takes the worst-color rule (R-DASH-08) over that phase's colors
  across the slugs in view;
- a shape tagged `data-ring="<n>"` takes the worst-color rule over that ring's per-slug colors across the
  slugs in view;
- a shape tagged `data-element="<id>"` takes that element's latest sign-off verdict: `yes` → green, `no` →
  red, no verdict → grey, and an id that no link row of a slug in view names → grey; the verdict is the
  latest row by `id` among the signoff rows whose `decision_id` does not start `DEMO-`, whatever their slug
  (open question 8).
The slug table keeps one row per slug in view.
Pass/fail: a two-slug page where slug A passed `review` and slug B failed it has `combined.phases.review` equal to `red`; a page where A passed `handoff` and B has no `handoff` row has `combined.phases.handoff` equal to `amber`; where both passed it is `green`; `combined.rings["0"]` follows the worst-color rule over the two slugs' ring colors; an element id with a `yes` signoff and a link row has `combined.elements` color `green`, with a later `no` `red`, with a signoff row and no link row it is absent from `combined.elements` (the page paints it grey).

#### R-DASH-10 · The data block
Elements: E-DASH-01, E-DASH-02
The data block is one JSON object printed with sorted keys, no whitespace between tokens (separators `,`
and `:`), ASCII only, and with the three characters `<`, `>` and `&` in text written as the escapes `\u003c`, `\u003e` and `\u0026` (a backslash, `u`, four lower-case hex digits; every other non-ASCII character as its own `\uXXXX` escape); it sits inside
the one `<script type="application/json" id="build-data">` element of R-DASH-02, and the page ends the way
it did before the write. Two renders of one ledger and one tree give one byte string. Keys: `schema`
(`truth-build-dashboard/1`); `ledger_time` (the greatest string `at` over every replayed line, `item_close`
lines included, or `null` when no line holds one; never the clock at render time); `phases` (the 16 phase
names in table order); `slugs` (one object per slug in view, ascending: `slug`; `phases`, keyed by phase name,
each `{color, state, reason, text}` with `reason` a string or `null`; `rings`, keyed `"0"` to `"3"` with a
color); `combined` (`phases`: phase name → color across the slugs; `rings`: `"0"` to `"3"` → color across the
slugs; `elements`: element id → color, for every id a link row of a slug in view names); `other_rows` (the
distinct gate stage names of the slugs in view that the phase table does not name and that do not start
`infra:`, ascending). The text in a data block comes only from the plugin's own phase names, state words and
reasons, and the slug, stage, element and path names the ledger and the tree hold; paths are repo-relative as
the ledger stored them, never absolute.
Pass/fail: render a two-slug ledger; the block parses, `slugs` has two entries in ascending order, each with 16 phase entries and four ring colors, `phases` lists the 16 names in table order, and `ledger_time` equals the `at` of the newest row (an `item_close` line counts); two renders of the same ledger and tree are byte for byte equal and a render a second later is too; a gate row with stage `staging-x` appears in `other_rows`; a slug name holding `<` appears with that character written `\u003c`, and the block holds no raw `<`, `>` or `&`; no value in the block starts with `/` or holds the repo's absolute path.

#### R-DASH-11 · `--check` proves the page is current
Elements: E-DASH-03
With `--check` the script renders in memory exactly as R-DASH-02 does and compares the bytes with the file at
the page path; it writes nothing. Equal bytes → exit 0 and `"changed": false`. A page that does not exist or
is no regular file → exit 2. Otherwise exit 1, `"ok": false`, `"changed": true`, and one line on stderr,
chosen in this order:
1. when the old page's data block parses and some (slug, phase) color differs, the first one in slug
   order then table order: `<slug> <phase>: <old color> -> <new color>`;
2. else when the two blocks list different slugs: `slug list changed`;
3. else when some chip `text` differs: `text only`;
4. else when only `ledger_time` differs: `time only`;
5. else (the old block is unreadable, or the bytes differ elsewhere): `page differs`.
The page prints the `ledger_time` of the block labeled "ledger time" (R-DASH-16), never the clock at render
time, so one ledger and one set of files give one page. The stdout line is the JSON of R-DASH-01 (open
question 11).
Pass/fail: after a write, `--check` exits 0; after a new failing `review` row for slug `s1` that had `review` passed, `--check` exits 1 and stderr is `s1 review: green -> red`; after a re-render it exits 0; a new passing `artifact` row only moves the ledger time, so `--check` exits 1 with `time only`; a stored input edited under an already passing chip with the same color gives `text only` only when the chip text changes, else exit 0; with the page deleted `--check` exits 2; `--check` leaves the page's bytes and modification time as they were.

#### R-DASH-12 · The dashboard-lint chip reads the live pictures, not the copy on disk
Elements: E-DASH-02, E-DASH-06
The phase `dashboard-lint` follows R-DASH-04 and one change: when the latest passing row of stage
`dashboard-lint` stores the input path `.truth/dashboard-lint/page-stripped.html`, the script does not read
that file. It takes the sha256 of the strip (R-DASH-02) of the live page at the `--page` path, computed in
memory, as that input's current sha256 for reasons 5 and 6 of R-DASH-04 (so the reason of a picture edit is
`input changed .truth/dashboard-lint/page-stripped.html`); every other stored input, the design docs among
them, is read from disk as usual. For that path reasons 2 to 4 of R-DASH-04 are skipped: it is not tested for lying outside the repo, for
being missing or for being unreadable as a file, because its sha256 comes from the in-memory strip, not from
the file; only reasons 5 and 6 read it. When the live page cannot be stripped (it cannot be read or has no
single marker pair) the reason is `input unreadable .truth/dashboard-lint/page-stripped.html`. A passing
row of this stage whose stored `inputs` do not name that path reads amber `inputs not parsed` (reason 1 of
R-DASH-04 for this stage), since no copy was proven. A refresh that
changes only the data region leaves the strip unchanged, so the chip stays green; a picture edit changes it,
so the chip reads amber until the lint runs again, even when the stale copy on disk still matches the row.
Pass/fail: with a passing `dashboard-lint` row written by `gate_phase.py` over the copy and the design docs, the chip reads green; after a write that only changes the data block it still reads green; after an edit to a picture (a `<rect>` attribute) it reads amber with `input changed .truth/dashboard-lint/page-stripped.html` although the copy file on disk is untouched; after `--emit-stripped` and a new passing gate row it reads green; with the copy file deleted and the picture unchanged it still reads green; an edit to a design doc named in the row reads amber with `input changed <that doc>`; with the copy file deleted and the page edited in a picture, the reason is `input changed .truth/dashboard-lint/page-stripped.html`, never `input missing`; a passing row whose stored inputs name only design docs reads amber `inputs not parsed`.

#### R-DASH-13 · `--lint` checks the pictures against the design docs
Elements: E-DASH-06
Design docs are the regular files `docs/design/*.md` of `--repo` (no subfolders), read in ascending name
order. A design element id is the `<ID>` of a line `#### <ID> · <title>` (four `#`, one space, the id, a
space, the middle dot U+00B7, a space) where `<ID>` matches `[A-Z][A-Z0-9]*(-[A-Z0-9]+)+`; lines inside a
fenced code block (a line whose first non-blank characters are three backticks or three tildes flips the
fence) are skipped (open question 13). The page is scanned with `html.parser`: every start or self-closing
tag with a `data-phase`, `data-ring` or `data-element` attribute is a shape; text inside `<script>` and
`<style>` is never a tag. `--lint` exits 0 when all of these hold, and else exits 1 with one line on stderr
per fault, in this order, each distinct (tag, value) once, values ascending:
- the page holds exactly one marker pair (R-DASH-02): fault `dashboard-lint: markers: need exactly one begin and one end marker, in order`;
- at least one shape has `data-phase`: fault `dashboard-lint: no data-phase shape`;
- every `data-phase` value is a phase name of the table: fault `dashboard-lint: data-phase "<value>" names no phase`;
- every `data-ring` value is `0`, `1`, `2` or `3`: fault `dashboard-lint: data-ring "<value>" is not 0, 1, 2 or 3`;
- every `data-element` value is a design element id: fault `dashboard-lint: data-element "<value>" names no design element`;
- every design element id has at least one shape with that `data-element` value: fault `dashboard-lint: element <id> has no shape`;
- there is at least one design doc under `docs/design/`: fault `dashboard-lint: no design docs under docs/design`, always the last line (open question 12); with no design doc every `data-element` shape also raises its "names no design element" fault above it.
Exit 2 when the page or a design doc cannot be read
(not UTF-8 included). `--lint` prints one JSON object `{"ok": <bool>, "page": "<--page as typed>", "faults": <n>}` on stdout
for exit 0 and 1 (open question 11), writes nothing and reads no ledger.
Pass/fail: a page tagging `data-element="Q-ELEM-9"` that no design doc holds exits 1 and stderr holds `dashboard-lint: data-element "Q-ELEM-9" names no design element`; a design doc holding `#### Q-ELEM-2 · Title` with no `data-element="Q-ELEM-2"` shape exits 1 naming `element Q-ELEM-2 has no shape`; a page with no marker exits 1 with the markers line; a page with `data-phase="nope"` and `data-ring="4"` exits 1 with both lines in that order; a page where every tag is valid and every element has a shape exits 0 with `faults` 0; a missing page exits 2; a heading `#### Q-ELEM-3 · Title` inside a fenced block counts as no element; a repo with no design doc and a page with no `data-element` exits 1 with `dashboard-lint: no design docs under docs/design` as its only or last line.

#### R-DASH-14 · `--emit-stripped` writes the copy the lint gate hashes
Elements: E-DASH-06
`--emit-stripped` writes the strip of the page (R-DASH-02), byte for byte what R-DASH-12 hashes in memory, to
`<repo>/.truth/dashboard-lint/page-stripped.html`, and prints `{"ok": true, "out":
".truth/dashboard-lint/page-stripped.html", "changed": <bool>}`; `changed` is false and the file is not
rewritten when it already holds those bytes. It exits 2 when the page cannot be read, has no single marker
pair, or when `<repo>/.truth` is no directory: it writes only when `.truth/` exists and never creates it
(design open question 14). It runs every check first (read the page, find the one marker pair, compute the
strip, test that `.truth` is a directory), so a fault of those kinds leaves every file as it was. Then it
writes in this order, so a copy never exists without its ignore line: (1) `<repo>/.truth/.gitignore`: when
the file exists and holds no line equal to `dashboard-lint/`, it appends that line (after a newline when the
file lacks a final one); when the file does not exist it creates it holding the two lines `ledger.db` and
`dashboard-lint/`, so `ledger.py`, which writes its own `.gitignore` only when none exists, keeps ignoring
its index (design open question 15; open question 18); (2) the folder `.truth/dashboard-lint/`, created when
missing; (3) the copy. It never writes outside that folder and that one file. An I/O error in step 2 or 3
exits 2 and may leave the ignore line of step 1, never a copy without it.
Pass/fail: on a repo whose `.truth/` exists, the command exits 0, the copy holds the strip of the page byte for byte, and `.truth/.gitignore` holds `dashboard-lint/`; run again it prints `"changed": false`, the copy's modification time is unchanged and the ignore file still holds one `dashboard-lint/` line; with `.truth/` absent it exits 2 and creates nothing; a page with two begin markers exits 2 and leaves any earlier copy and the ignore file as they were (bytes and modification time); with no `.truth/.gitignore` before, the file after holds `ledger.db` and `dashboard-lint/`; with `.truth/dashboard-lint` present as a regular file the call exits 2, the ignore file holds `dashboard-lint/` and no copy exists.

#### R-DASH-15 · The starter page
Elements: E-DASH-01, E-DASH-05
The plugin ships `skills/pipeline/templates/build-dashboard.html`: one self-contained HTML file a design
author copies into `docs/design/` and keeps, changes or replaces the pictures of. It holds the marker pair of
R-DASH-02 with an empty data region (`\n`, so the starter equals its own strip); the page script, the toggle,
the legend and the slug table of R-DASH-16; and example pictures drawn in plain inline SVG, in which every
phase name of the table is carried by at least one shape with `data-phase="<name>"` and every ring `0` to
`3` by at least one shape with `data-ring`. The starter holds no `data-element` tag, since the elements are
the project's own. The script that colors shapes reads only the data block and the tags (R-DASH-16). The
starter names no project and holds no machine path. `dashboard.py` never reads the starter: the author copies it.
Pass/fail: the starter's strip equals the starter; a scan of the starter's start tags finds every one of the 16 phase names as a `data-phase` value and each of `0`, `1`, `2`, `3` as a `data-ring` value, and no `data-element`; `dashboard.py --lint` on a copy of the starter in a repo whose design docs hold no element id exits 0 apart from the faults the elements would raise (none) and prints no `data-phase` or `data-ring` fault line; `dashboard.py` run with the starter's folder removed behaves the same.

#### R-DASH-16 · The page script: toggle, chips, legend
Elements: E-DASH-01
The page's script reads the data block of `#build-data` and paints; it holds no network call and no other
data source. A control with `id="view-toggle"` switches between `drawn` (the pictures as the author drew them,
uncolored) and `status`; the page opens on `status` when nothing is stored (open question 4); the pick is
stored under the key `build-dashboard-view`, and every `localStorage` call sits inside a `try` block, so a
page with no storage works. In `status` the script sets `data-status="<color>"` on every shape that carries
`data-phase`, `data-ring` or `data-element` (the first of `data-phase`, `data-element`, `data-ring` that a
shape carries decides, open question 5; an id with no entry paints `grey`); in `drawn` it removes the
attribute, so the uncolored view is the page as the author wrote it. The element `id="ledger-time"` prints
`ledger time: <ledger_time>` or `ledger time: none`. The element `id="slug-table"` holds a table with one row
per slug and one chip per phase (`<span class="chip" data-status="<color>" data-chip-phase="<name>">` with the
cell's `text` as its text, so color is never the only cue; a chip carries no `data-phase`). The element
`id="legend"` holds these sentences, word for word:
- `A chip reads only the files its row stored; an input a later run would add cannot show.`
- `A sign-off is not tied to the bytes of the design it signed.`
- `A refused call writes no row, so its phase shows unchanged.`
- `Rings 0, 1 and 3 read amber at best until build, codebase, staging and trail write rows.`
- `There is no building-now color; a phase with work under way and no row reads grey.`
Pass/fail: a scan of the starter finds one `id="view-toggle"`, one `id="ledger-time"`, one `id="slug-table"`, one `id="legend"`, the five sentences word for word, the key `build-dashboard-view`, and no `localStorage` token outside a `try` block (checked by a scan that brackets each use); loading the filled page in a headless browser with storage blocked still renders the table and the colored shapes, and clicking the toggle shows no `data-status` attribute on any shape; with storage allowed the pick survives a reload; each chip's text holds its state word.

#### R-DASH-17 · The page is self-contained, agnostic and readable; the script uses the standard library
Elements: E-DASH-05
The starter and every rendered page hold no `://` substring, no `<link` tag, no `@import`, no `src=` or
`href=` attribute whose value starts with a scheme or `//`, and no `url(` that names a scheme; every script
and style is inline; the only font stack is system fonts. A rendered page holds no machine path: not the
absolute path of the repo, of the script or of the user's home folder. For each of the four colors the page
defines a text token and a background token (`--dash-green-fg` and `--dash-green-bg`, and the same for
`amber`, `red`, `grey`) as six-digit hex values under `:root` and again under a
`@media (prefers-color-scheme: dark)` block; each of the eight pairs has a WCAG contrast ratio of at least
4.5. `dashboard.py` imports only the Python standard library and the one sibling module `pipeline_config`,
reached by putting its own folder at the front of `sys.path` (it runs under `python3 -I`) and with
`sys.dont_write_bytecode` set before that import; it names no other module of the plugin.
Pass/fail: `agnostic_check.py --root . --deny <deny file>` passes with the starter, `dashboard.py` and a filled page in the tree; a test computes the contrast of the eight pairs from the page's tokens and every ratio is at least 4.5; a scan of a rendered page for `://`, `<link`, `@import`, the repo's absolute path and the home folder finds none; a parse of the script's import statements finds only the standard library and `pipeline_config`; a page load with the network off renders the same table.

#### R-DASH-18 · `build_page` is checked before anything runs
Elements: E-DASH-04
`pipeline.workflow.js` accepts one new optional arg, `build_page`: a repo-relative path of the page. When
`'build_page' in A`, its value must be a string that is not blank after trimming, does not start with `/`, and
collapses (as the workflow's `collapse` forms it, against `A.repo`) to a path strictly inside the collapsed
`A.repo`; it must also, tested on that collapsed path, not be `<A.repo>/.truth` or start with `<A.repo>/.truth/` (so `docs/../.truth/p.html` is refused), and must not collapse to the path of `spec`, of any `design`
entry or of the inspector's report file `REPORT` (open question 15). Any other value (a number, `null`, an
object, a blank string, an absolute path, a path that leaves the repo) throws
`pipeline: build_page must be a repo-relative path inside the repo, not under .truth, and not the spec, a design doc or the report file`,
in the same block as the other arg checks, before any `agent`, `phase` or `log` call. The existing
`dashboard` arg keeps its meaning: a boolean that turns the dashboard-match phase on or off. The value goes
into every relay command quoted so the relay's shell reads it as one word, byte for byte, as the truth
phases quote their values.
Pass/fail: run the workflow with a stub `agent`, `phase` and `log` that count calls; for each of `build_page: 5`, `null`, `''`, `'   '`, `'/abs/p.html'`, `'../p.html'`, `'a/../../p.html'`, `'.truth/p.html'`, `'docs/../.truth/p.html'`, the spec's own path and the report path, the run throws the message above with zero `agent`, zero `phase` and zero `log` calls; with `build_page: 'docs/design/p.html'` it does not throw; with `build_page: 'docs/my page.html'` the relay command holds the path as one quoted word.

#### R-DASH-19 · The workflow refreshes the page after each phase and never gates on it
Elements: E-DASH-04
With `build_page` set, a refresh is the command `python3 -I <S>/dashboard.py --repo <A.repo> --page <build_page>`
with no `--slug`, so the page holds every slug of the ledger and a shared page never drops one (design open
question 12). It runs through one mechanical relay agent call built with the workflow's `relay('build-page', <command>)`
helper, so the call's label reads `gate:build-page` (the helper's `gate:` prefix, then the title); the
call carries its own answer schema (`process_exit`, `ok`, `out`, `changed`), because `RELAY_SCHEMA` lists
no `out` or `changed` and stays as it is (R-DASH-21). The answer holds the printed JSON and `process_exit`. A refresh runs: (a) right after each
phase whose recorded answer carries a numeric `row_id` (a row written by this run, pass or fail), before the
next phase's first call and before a stop returns; and (b) once more at the end of the run, on every return
path (`done` and `stop`), including a run where every phase resumed and wrote no row. The count follows from
(a) and (b): with `dashboard: false`, a run where every phase resumed makes exactly one refresh, (b); with
`dashboard` true (the default), `dashboard-match` runs with `--force` and always writes a row, so a run
where every other phase resumed makes exactly two, one after `dashboard-match` and one at the end. A refresh is good when
`process_exit` is 0 and the answer holds `ok` true, a string `out` and a boolean `changed`. Anything else (a
non-zero exit, an answer that does not parse, a relay that throws) writes exactly one `log` line,
`build_page: exit <n> after <phase>` with `<n>` the `process_exit` or `unknown` and `<phase>` the stage name
the refresh followed or `run end` (open question 21), and changes nothing else: the object the run returns
(`stopped_at`, `phases`, `models`, and the truth keys when present) is what it would be without the refresh,
the refresh adds no entry to `phases`, and the page is a view, never a gate. With the arg absent nothing
runs. The page reads the dashboard-lint phase too (R-DASH-20), so a run that stops at a failed `review` leaves
a page showing spec, spec-inspection, dashboard-lint, dashboard-match, claim and test green, review red, and
later phases grey (the design's list for this run omits `dashboard-lint`, which the same run wrote; open
question 17).
Pass/fail: a run with `build_page` set whose `review` gate fails returns `stopped_at` `review` and the page's data block shows spec, spec-inspection, dashboard-lint, dashboard-match, claim and test `green`, review `red`, handoff grey; the same run with a `dashboard.py` stub that always exits 1 returns the same `stopped_at` and the same `phases`, and the `log` calls hold one `build_page: exit 1 after <phase>` line per refresh; a run with `dashboard: false` where every phase resumes makes exactly one `build-page` call and writes the page; the same run with `dashboard` true, every phase but `dashboard-match` resuming, makes exactly two, and every `build-page` call carries the label `gate:build-page`; a run with `build_page` absent makes no `build-page` call.

#### R-DASH-20 · The dashboard-lint phase of the workflow
Elements: E-DASH-04, E-DASH-06
With `build_page` set the workflow runs one more phase, titled `Dashboard lint`, right after the
`spec-inspection` phase has passed or resumed and before the `dashboard-match` phase (it runs whether or not
`dashboard` is false), and `meta.phases` gains the entry `{ title: 'Dashboard lint', detail: ... }` after
`Spec inspection` (open question 16). Step 1, one mechanical relay call, `relay('dashboard-lint:strip', <command>)`, so its label reads `gate:dashboard-lint:strip` (with its own answer schema holding `process_exit`, `ok`, `out`, as in R-DASH-19):
`python3 -I <S>/dashboard.py --repo <A.repo> --page <build_page> --emit-stripped`; the step is good when
`process_exit` is 0, `ok` is true and `out` is `.truth/dashboard-lint/page-stripped.html`; anything else
stops the run with `stopped_at` `dashboard-lint` and a `phases` entry whose `error` is `strip_failed`, after
which no gate call is made. Step 2, one relay call through the driver, with no `--force`:
`python3 -I <S>/gate_phase.py --repo <A.repo> --slug <A.slug> --stage dashboard-lint --input .truth/dashboard-lint/page-stripped.html`
plus one `--input <path>` for every file `docs/design/*.md` of the repo, then
`-- python3 -I <S>/dashboard.py --repo <A.repo> --page <build_page> --lint` (open question 14). The relay
shell expands the design inputs itself, in the same command, with the fragment
`$(for f in docs/design/*.md; do [ -f "$f" ] && printf '%s ' "--input $f"; done)`, which sits where the
`--input` list goes; the relay runs from the repo folder, so the glob is the set that R-DASH-13 reads as
design docs. The `design` arg entries are not added: the inputs are the copy and these files, as the design
says, so a design doc that no `design` entry names still triggers a re-run when it changes. The answer
is checked with `isVoid` for stage `dashboard-lint` and mode `checker` (a void answer stops the run with
`error` `no_driver_answer`; the call is `relay('dashboard-lint', <command>)`, label `gate:dashboard-lint`), recorded with `keep`, and a driver exit other than 0 ends the run with
`stopped_at` `dashboard-lint`. The row's checker name is `dashboard.py`. The page file is never an input of
the `spec` or `spec-inspection` rows: those two command lines stay byte for byte as they are today. A passing
lint resumes on unchanged bytes like any gate and re-runs after a picture or design-doc edit, since the copy
and the docs are the row's inputs.
Pass/fail: with a page tagging an element no design doc holds, the run stops at `dashboard-lint` (`stopped_at` `dashboard-lint`), the ledger holds a failed `dashboard-lint` row and no `dashboard-match` row; on a repo with no copy on disk a first run still writes a `dashboard-lint` row; a second run with no change makes no checker call (skipped true); after an edit to a picture the next run writes a new row; after a refresh that changes only the data block the next run skips the gate; adding a `docs/design/*.md` file that no `design` entry names makes the next run write a new row; the command text holds the expansion fragment, and run in a shell in a scratch repo with two design docs it prints two `--input` words in file-name order; with the page's markers removed the run stops with `strip_failed` and no `dashboard-lint` row; the `spec` and `spec-inspection` command lines hold no `build_page` value.

#### R-DASH-21 · With `build_page` absent nothing changes; no existing script is edited
Elements: E-DASH-04
With `build_page` absent, every prompt, schema, label, option, log line, throw, ledger row and return value of
`pipeline.workflow.js` stays byte for byte what the workflow produces before this build, for every combination
of the existing args, except the one static `meta.phases` entry of R-DASH-20; no `build-page` call, no
`Dashboard lint` phase and no `dashboard-lint` row appear. The build edits no existing script: `ledger.py`,
`gate_phase.py`, `truth_gate.py`, `pipeline_config.py`, `spec_check.py`, `dashboard_match.py`, `pin_pull.py` and
`agnostic_check.py` hold the same bytes after it as before; the one existing file that changes is
`pipeline.workflow.js`. No existing gate's verdict changes.
Pass/fail: run the workflow with a stub harness, with and without the truth arg and with `dashboard` true and false, once on the committed text from before this build (kept by the test as a fixture) and once on the built text with `build_page` absent; the recorded sequence of `agent` prompts and options, `phase` titles, `log` lines, thrown messages and the returned object is identical in every run; the sha256 of each of the eight scripts named above equals the value recorded before the build.

## Non-goals

- No change to any existing gate's verdict: the page shows what rows already say; the one new gate,
  `dashboard-lint`, runs only with `build_page` set.
- No hosted or published page; a project may publish the file itself.
- No status for work outside the ledger (a project's build-order list, its prose plans); no hand-set mark.
- No edit to `ledger.py`, `gate_phase.py` or `truth_gate.py`, and none to the other existing scripts.
- No move of the plugin's own hand-made tracker into a tagged page (design open question 4): a later slice,
  after this build, which then needs a shape for every design element of `docs/design`.
- No skill that pulls sources and runs the owner's revision loop and the stakeholder loop; that design comes
  separately.
- No "building now" color, no chart library, no network call from the page.

## Open questions (each with the default this spec builds)

1. **Marker text (R-DASH-02):** the design says "two fixed marker comments" and names neither. Default: `<!-- build-dashboard:data:begin -->` and `<!-- build-dashboard:data:end -->`, exactly one of each, begin first.
2. **A page that does not exist in write mode (R-DASH-02):** the design gives `--check` an exit 2 for it and says nothing for a write. Default: exit 2; the script never creates a page, the author copies the starter.
3. **`--slug` with `--lint` or `--emit-stripped` (R-DASH-01):** neither mode reads the ledger. Default: a usage refusal (exit 2).
4. **Which view opens first (R-DASH-16):** the design lets the page remember a pick but names no start view. Default: `status` when nothing is stored.
5. **A shape carrying two or three tags (R-DASH-16):** the design lists no such fault, so the lint does not refuse it. Default: allowed; the first of `data-phase`, `data-element`, `data-ring` that the shape carries decides its color.
6. **Age reference of a clock-bound pass (R-DASH-05):** the design bans the render clock (E-DASH-03) but does not say what the age is measured against. Default: the ledger time (R-DASH-10); a time that does not parse reads amber with the reason `age unknown`; exactly 86 400 seconds is not older.
7. **Chip text of a grey `dashboard-match` (R-DASH-05):** the design says label it "skipped", but the ledger cannot tell skipped from not reached. Default: the chip reads `skipped or not run`, still grey.
8. **Which signoff rows paint a `data-element` shape (R-DASH-09):** the design says "latest sign-off verdict". Default: the latest row by `id` whose `decision_id` does not start `DEMO-`, whatever its slug, for an id that a link row of a slug in view names.
9. **Which runners and checkers the infra phase counts (R-DASH-07):** the design reads required proofs per runner and is silent on a runner with no row and on extra checkers. Default: every runner of the config whose `kind` is not `local`, and every entry of `runners` that is no table (counted as not proven), is required for every slug that has at least one `infra:` row (fail closed, so an unrun runner never lets the phase read green); an extra checker row matters only when it failed; a runner missing from the config reads by its row's status (amber when passed, red when failed).
10. **A `--slug` no row names, or no slug at all (R-DASH-03):** the design is silent. Default: a `--slug` no row names shows an all-grey row; no `--slug` and no slug in any row exits 2.
11. **Where `--check` and `--lint` print (R-DASH-11, R-DASH-13):** the design names the exit codes and "one line". Default: the line or lines go to stderr, and stdout holds one JSON object (`ok`, `out`, `changed` for `--check`; `ok`, `page`, `faults` for `--lint`), so the driver's captured report holds both.
12. **A repo with no design docs (R-DASH-13):** every condition for exit 0 would hold with nothing to check against. Default: a fault line `dashboard-lint: no design docs under docs/design` and exit 1, never a pass.
13. **Fenced code in a design doc (R-DASH-13):** the design defines an element by its heading line only. Default: a heading inside a fenced code block counts as no element, as `spec_check.py` treats fences.
14. **Which design docs are the lint row's inputs (R-DASH-20):** the design makes the copy and every `docs/design/*.md` the inputs, while the workflow knows only its `design` arg. Default: the gate call names the copy and every `docs/design/*.md`, expanded by the relay's shell; the `design` entries are not added. A design doc whose file name holds white space is not supported (the expansion would split it).
15. **Extra limits on `build_page` (R-DASH-18):** the design throws for a non-string, absolute or leaving path. Default: also blank values, a path under `.truth/`, and a path that names the spec, a design entry or the report file, since a refresh rewrites the page's data block and would break those inputs' resume.
16. **Static `meta.phases` entry (R-DASH-20):** the byte-for-byte rule lists prompts, schemas, labels, log lines, throws, rows and results, not `meta`. Default: `meta.phases` gains the `Dashboard lint` entry unconditionally, as the optional `Truth` phase already sits there.
17. **The design's pass line for E-DASH-04 (R-DASH-19):** it lists the green chips of a run stopped at `review` without `dashboard-lint`, which the same run writes. Default: this spec adds `dashboard-lint` to that list; no design text changes.
18. **A missing `.truth/.gitignore` (R-DASH-14):** the design says to add `dashboard-lint/` "when missing" and ignores the case where the file is absent. Default: create it with `ledger.db` and `dashboard-lint/`, so `ledger.py` (which only writes its own file when none exists) keeps ignoring its index.
19. **The page's file permission (R-DASH-02):** the design is silent. Default: the replacement keeps the old permission bits.
20. **Where the starter's SVG pictures come from (R-DASH-15):** the design says "the pipeline pictures as an example". Default: flow, rings, a line, a vertical fold and bars drawn by the build, free to change, constrained only by the tag rules of R-DASH-15.
21. **Wording of the refresh log line (R-DASH-19):** the design says "one log line naming the exit". Default: `build_page: exit <n|unknown> after <stage|run end>`.
22. **An item row whose `status` is neither `open` nor `closed` (R-DASH-03, R-DASH-04):** the design is silent, and the replay checks no item `status` value. Default (no behavior change): such a row, `OPEN` for one, is no replay fault and is not counted as open, since the chip counts only `status` exactly `open` after the closes; `ledger.py` writes only `open` for a new item, counts `status='open'` itself, and its rebuild and `gate_phase.py`'s replay keep an item's status as written. Whether a fault or a case-folded match should replace this belongs to the owner.
