# Build dashboard — spec

Design: `docs/design/build-dashboard-design.md` (E-DASH-01…05, signed off by the owner on revision 4 with
all 11 open-question defaults as written). Checked by `skills/pipeline/scripts/spec_check.py --spec <this
file> --design <that file>`. Builds one script, `skills/pipeline/scripts/dashboard.py`, one template,
`skills/pipeline/templates/build-dashboard.html`, and binds one optional arg, `build_page`, of
`skills/pipeline/scripts/pipeline.workflow.js`. Conventions mirror `gate_phase.py` and `ledger.py`:
standard library only, `python3 -I` from any directory, free text on stderr. The names `ledger.py`
(rows, `pills`, replay), `pipeline_config.py` (`evaluate_runner`, `read_proof`), `gate_phase.py` (the
`spec-inspection` counting rule, `replay_record`) and `pipeline.workflow.js` are the built tools this
spec reads; it adds no edit to any of them. The plugin names no project.

Revision 1 (2026-11-21) turns the design into rules. The 11 open-question defaults of the design become
firm rules as follows: 1 (committed page) → R-DASH-12; 2 (four colors) → R-DASH-03; 3 (no "building now"
color) → R-DASH-03, R-DASH-07; 4 (the plugin's own tracker) → R-DASH-12; 5 (clock-bound pass) →
R-DASH-03; 6 (`dashboard: false` chip) → R-DASH-03, R-DASH-07; 7 (sign-off not pinned to design bytes) →
R-DASH-07; 8 (refusals write no row) → R-DASH-07; 9 (rings read amber for now) → R-DASH-06, R-DASH-07;
10 (phase to ring map) → R-DASH-06; 11 (config read through `evaluate_runner`) → R-DASH-05.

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
| 10 | infra-proof | gate, every stage `infra:<runner>` (R-DASH-05) | 0 |
| 11 | codebase | gate, stage `codebase` | 0 |
| 12 | staging | gate, stage `staging` | 1 |
| 13 | mike-test | gate, stage `mike-test` | 2 |
| 14 | demo | signoff rows whose decision id starts `DEMO-` | 3 |
| 15 | trail | gate, stage `trail` | 3 |

The four colors are `green`, `amber`, `red` and `grey`; the four chip states are `passed`, `stale`,
`failed` and `not run`, in that order of the colors. A gate stage that the table does not name, and is
no `infra:` stage, never colors a shape; it is listed by name under "other rows" (R-DASH-07).

## Requirements

Unless it says otherwise, each Pass/fail line starts from a fresh scratch repo holding a ledger built
with `ledger.py`, runs its steps in the order written, on that one repo, and reads the page's data block
(R-DASH-07) rather than the drawing.

#### R-DASH-01 · Command line, exit codes and the printed JSON
Elements: E-DASH-01, E-DASH-03
The script is run as `dashboard.py --repo <dir> [--slug <slug> …] [--out <path>] [--check]`. `--repo` is
required and names an existing directory. `--slug` may repeat; each value matches
`[A-Za-z0-9][A-Za-z0-9._-]*` in full (a trailing newline fails); repeats of one value count once. `--out`
defaults to `docs/design/build-dashboard.html`; a relative value resolves against `--repo`; the target,
with links followed, must lie inside `--repo`, must not lie inside `.truth/`, and must not be a
directory. `--check` takes no value. The script takes no other flag, so no flag, environment variable or
file can set a color. A usage refusal is one of: no `--repo`; a `--repo` that is no directory; an unknown
flag (an abbreviation such as `--rep` is unknown); a flag without its value; a bare argument; `--repo`,
`--out` or `--check` given twice; a bad `--slug`; a bad `--out`; `-h` or `--help` (help text on stderr).
Exit codes: 0 = the page was written (write mode) or matches (`--check`); 1 = `--check` only, the page
differs (R-DASH-08); 2 = any usage refusal, a replay fault (R-DASH-02), an unusable template (R-DASH-07),
a missing page under `--check`, or any other fault. On exit 0 and exit 1 stdout holds exactly one JSON
object with exactly the keys `ok`, `out`, `changed`, in that order: `ok` is true if and only if the exit
is 0; `out` is the `--out` value as typed, or the default path; `changed` is a boolean. In write mode
`changed` is true when the file now holds bytes other than before (or did not exist) and false when it
already held these bytes, in which case the file is not rewritten; in `--check` mode it is true if and
only if the bytes differ. On exit 2 stdout is empty and stderr holds one reason line. On exit 2 no file
is created, changed or removed anywhere, `.truth/` included. A write goes to a temporary file beside the
page, then replaces the page, so a fault never leaves half a page.
Pass/fail: with a two-slug ledger, `--repo R` exits 0 and prints `{"ok": true, "out": "docs/design/build-dashboard.html", "changed": true}`; the same call again prints `changed: false` and the file's modification time is unchanged. `--repo R --bogus`, `--repo R --rep x`, `--repo R --slug 'a/b'`, `--repo R --out ../x.html`, `--repo R --out .truth/p.html`, `--repo R --check --check` and `-h` each exit 2 with empty stdout and no new file. A repo with no `.truth/ledger.jsonl` exits 2 and `.truth/` still does not exist.

#### R-DASH-02 · The ledger is replayed in memory; no command sets a status
Elements: E-DASH-02
The script reads `<repo>/.truth/ledger.jsonl` and the files its rows name, and nothing else about the
build: it never opens or writes `.truth/ledger.db`, never creates `.truth/`, reads no hand-kept list, no
environment variable that changes a color, no clock and no network. The replay applies the line rules of
`gate_phase.py`'s `replay_record`: a line that is not valid UTF-8, not JSON, not a JSON object, has no
`op` or an `op` outside `artifact`, `gate`, `link`, `item`, `signoff`, `item_close`, has no integer `id`
(a boolean, a fraction or a value outside the signed 64-bit range is no integer), holds a list or an
object as a value, repeats an `id` within one `op`, or (for `item_close`) has no `closed_by`; and a file
whose last byte is not a newline. Blank lines are skipped. On top of those, a replay fault is any `gate`,
`signoff`, `link` or `item` row missing a field this spec reads (gate: `slug`, `stage`, `checker`,
`status`, `input_hash`, `at`; signoff: `slug`, `element_id`, `decision_id`, `verdict`, `at`; link:
`slug`, `from_kind`, `from_id`, `at`; item: `gate_id`, `status`, `at`), a non-string value in one of
them, a gate `status` other than `pass` or `fail`, a signoff `verdict` other than `yes` or `no`, or an
empty `at`. An `item_close` closes the item with that `id` in file order, as `ledger.py rebuild` does, and
names no slug. Within one table "latest" means the highest `id`, never file order. A fault exits 2 with
the line number in the reason and writes no page. The slugs shown are the `--slug` values, or, with none
given, every distinct `slug` of a replayed row, in ascending code point order; a `--slug` that no row
names shows as an all-grey row; with no `--slug` and no slug in any row the script exits 2.
Pass/fail: a ledger with one line `not json` exits 2 and names line 1; a gate row with no `input_hash` exits 2; a repeated gate `id` exits 2; a file without its final newline exits 2; each leaves any existing page byte for byte as it was. After a run on a good ledger, `.truth/ledger.db` does not exist, and the files under `.truth/` have the bytes and modification times they had before.

#### R-DASH-03 · Gate-phase colors: four colors, derived from the latest row
Elements: E-DASH-02
For every slug and every phase whose source is a gate stage (phases 2 to 9, 11, 12, 13, 15; phase 10 by
R-DASH-05), the latest gate row of that slug and stage decides the color:
- no row → `grey`, state `not run`;
- the latest row has `status` `fail` → `red`, state `failed`, whatever else holds;
- the latest row has `status` `pass` and one of the reasons below applies → `amber`, state `stale`, the
  first reason in this order (the chip names it); the reasons are:
  1. `inputs not parsed`: the stored `inputs` is not a JSON string holding a list of objects that each
     have a string `path` and a string `sha256`;
  2. `input outside repo`: a stored path that is absolute, holds a `..` segment, or resolves (links
     followed) outside the repo; the reason never prints that path;
  3. `input missing <path>`: a stored path that is no regular file after following links;
  4. `input unreadable <path>`: a regular file whose bytes cannot be read;
  5. `input changed <path>`: the file's sha256 now differs from the stored one;
  6. `input hash differs`: every stored file matches, yet the hash formed from them as `ledger.py` forms
     an input hash (sha256 of the sorted `<path> <sha256>` lines joined by `\n`) is not the row's
     `input_hash`;
  7. `open findings <n>`: the latest row has `n` ≥ 1 item rows with `status` `open`;
  8. `not an inspection row` (phase 3 only): the row's `checker` is not `inspection`, or its `model` holds
     no character that `str.strip()` keeps, which is the test `gate_phase.py` applies for a resume hit;
  9. `older than 24 h` (phase 4 only): the ledger time (R-DASH-07) minus the row's `at` is more than 86 400
     seconds, or either time does not parse as `%Y-%m-%dT%H:%M:%S`;
  Within 1 to 6 the stored paths are examined in ascending order and the first problem found names the
  reason;
- otherwise `green`, state `passed`; for phase 4 the chip text adds `, <n> h old` with `n` the whole
  hours of that age.
Paths are examined in the stored list, files are read as they sit on disk now, and the stored `inputs`
are the only file list, so an input that a later run would add cannot show (the legend says so,
R-DASH-07). There is no fifth color and no "building now" state: a phase under way with no row reads
`grey`. A `grey` phase 4 chip reads `skipped or not run`, since the ledger cannot tell a run with
`dashboard: false` from one that has not reached the phase. Chip text is the state, then `: <reason>` for
`stale`.
Pass/fail: a slug whose `handoff` row passed reads green; after one stored input is edited it reads amber with `input changed <that path>`; after the file is deleted it reads amber with `input missing <that path>`, never green; with the edit undone it reads green again; with a passing row and an open item it reads amber with `open findings 1`. A failed latest `spec-inspection` row with no model reads red. A passing `spec-inspection` row written by `ledger.py gate` with `--checker spec_check.py --model opus` reads amber `not an inspection row`; with `--checker inspection` and no `--model` the same; with both it reads green. A passing `dashboard-match` row 25 hours older than the newest row in the ledger reads amber `older than 24 h`; one 23 hours older reads green with `23 h old`. A slug with no `dashboard-match` row shows that chip grey with `skipped or not run`.

#### R-DASH-04 · Sign-off phases: design-signoff and demo
Elements: E-DASH-02
Phase 1 (`design-signoff`) and phase 14 (`demo`) read the slug's elements: the distinct `from_id` of the
slug's link rows with `from_kind` `element`. For each element the phase takes the latest signoff row
with that `element_id` (by `id`, whatever its slug) among the rows the phase admits: phase 1 admits rows
whose `decision_id` does not start `DEMO-`, phase 14 only rows whose `decision_id` starts `DEMO-`. Then:
no element → `grey`; else any element whose latest admitted verdict is `no` → `red`; else any element
with no admitted row → `grey`; else every element's latest admitted verdict is `yes` → `green`. These
phases never read `amber`. Chip text is the state word.
Pass/fail: a slug with no element link shows design-signoff grey; with two elements, one `yes` and one with no signoff row, grey; after the second gets a `no`, red; after it gets a later `yes`, green. A signoff row with decision id `DEMO-1` and verdict `yes` leaves design-signoff unchanged and turns demo to green only when every element has such a row; a `DEMO-2` row with verdict `no` turns demo red and leaves design-signoff unchanged.

#### R-DASH-05 · infra-proof: required proofs come from the project config
Elements: E-DASH-02
Phase 10 reads, for one slug, the gate rows whose stage starts `infra:`; the text after the colon is the
runner name. Latest row per (stage, checker) decides a proof, by the same rule `pipeline_config.py`
applies in `read_proof`. The script obtains the required proofs by reading `<repo>/.truth/pipeline.toml`
as TOML and calling `pipeline_config.evaluate_runner` once per runner table whose `kind` is not `local`,
passing it the replayed gate and item rows (as dictionaries with the same keys `gate` and `item` rows
have) and a fresh `pipeline_config.Collector`; findings that call collects are discarded. The config
counts as readable when the file exists, parses, and holds a `runners` table; otherwise it is not
readable. The verdict of each required proof maps: `pass` → green; `failed` → red; `missing` → amber with
reason `proof missing`; `stale` → amber with `proof stale`; `open` → amber with `proof has open findings`;
`unknown` → amber with `proof unread`. A latest row of a checker that the config does not list for its
runner reads by its own status when the runner is in the config (`fail` → red, `pass` → green, so a
failed extra proof turns the phase red). A stage `infra:<runner>` whose runner the config does not name
reads amber `runner not in config` when its row passed and red when it failed. Combine with this order:
- the slug has no `infra:` gate row at all → `grey`, state `not run`;
- else any red proof → `red`, state `failed`;
- else any amber proof, any required proof with no row, or a config that is not readable → `amber`, state
  `stale`; the chip names the first reason in ascending (runner, proof) order, as `<runner>/<proof>:
  <reason>`, or `no config`;
- else `green`, state `passed` (at least one proof read, every required proof green).
A runner of kind `local` requires no proof. The script never writes the config.
Pass/fail: with a config whose runner `r` is `ci-hosted` with `proof = ["lint", "canary"]`, runner files present and an `infra:r` canary row failed then a later `infra:r` lint row passed, the phase reads red. With a passing canary row and no `lint` row it reads amber with `r/lint: proof missing`, never green. With both rows passing on the runner files as they sit it reads green; after one runner file changes it reads amber `r/lint: proof stale` (the `r/canary` line sorts first and names `proof stale` as well). With no `.truth/pipeline.toml` and two passing proof rows it reads amber `no config`; with one failed row, red. With no `infra:` row for the slug it reads grey, config or not.

#### R-DASH-06 · Rings
Elements: E-DASH-02
Each phase belongs to the ring the phase table names (this fixes `dashboard-match` in ring 1). Per slug,
a ring takes its color from the colors of all its phases, grey phases included: `red` if any phase is
red; else `amber` if any phase is amber, or if the ring mixes green with grey (work started, not
finished); else `green` if every phase is green; else `grey` (every phase grey). Ring 0 holds phases 5 to
11, ring 1 phases 2, 3, 4, 12, ring 2 phase 13, ring 3 phases 1, 14, 15. A cost bar takes the color of its
ring; a picture shape that stands for one phase takes that phase's color; a shape that stands for a ring
takes the ring's color.
Pass/fail: a ring with one red and one amber phase reads red; one with one green and one grey phase reads amber; one with all phases grey reads grey; one with every phase green reads green. With every phase of ring 1 green except staging (never written), ring 1 reads amber, and ring 2 reads grey while mike-test has no row.

#### R-DASH-07 · The page: one template, one data block, five pictures, a legend
Elements: E-DASH-01, E-DASH-02, E-DASH-05
The script reads the template at `skills/pipeline/templates/build-dashboard.html` (found relative to the
script's own folder, never the current directory), checks it holds exactly one element
`<script type="application/json" id="build-data">` whose whole body is the token `__BUILD_DATA__`
(else exit 2, reason `template`), replaces that token with the data block and writes the result. The data
block is one JSON object printed with sorted keys, no whitespace, ASCII only, and with `<`, `>` and `&`
written as `<`, `>` and `&`; the page ends with one newline; two renders of one ledger and one
tree give one byte string. Keys: `schema` (`truth-build-dashboard/1`); `ledger_time` (the greatest `at`
over every replayed line, or `null` when no line holds one; never the clock at render time); `phases` (the
15 phase names, in table order); `slugs` (one object per slug, ascending: `slug`; `phases`, keyed by
phase name, each `{color, state, reason, text}` with `reason` a string or `null`; `rings`, keyed `"0"`
to `"3"` with a color); `other_rows` (the distinct gate stage names of the shown slugs that no table row
names and that do not start `infra:`, ascending). The template draws, in plain SVG, five pictures, each an
`<svg data-picture="…">` with the value `flow` (phases in table order with the three validation loops),
`rings`, `line` (the same cycle as a line), `vfold` and `bars` (one bar per ring); every shape for one
phase carries `data-phase="<name>"` and every shape for one ring `data-ring="<n>"`. The bars' heights are
part of the drawing, never a function of the data. Under the legend the template builds a table with one
row per slug and one chip per phase, each chip showing the state word and the reason, so color is never
the only cue. A control with `id="view-toggle"` switches between `drawn` (the pictures uncolored) and
`status` (colors from the data); the page opens on `status` when nothing is stored; the pick is stored
under the key `build-dashboard-view`, and every `localStorage` call sits inside a `try` block, so a page
with no storage works. The legend holds these sentences, word for word:
- `A chip reads only the files its row stored; an input a later run would add cannot show.`
- `A sign-off is not tied to the bytes of the design it signed.`
- `A refused call writes no row, so its phase shows unchanged.`
- `Rings 0, 1 and 3 read amber at best until build, codebase, staging and trail write rows.`
- `No color means building now; a phase with work under way and no row reads grey.`
Pass/fail: render a two-slug ledger; the data block parses, `slugs` has two entries in ascending order, each with 15 phase entries and four ring colors, and `ledger_time` equals the `at` of the newest row. The template text holds five `data-picture` svg elements with the five values above, one `id="view-toggle"`, the five legend sentences, and the bar elements' height attributes read the same in a page rendered from an all-grey ledger and one rendered from an all-green ledger. Rendering the same repo twice gives identical bytes. A template with two `build-data` elements, or none, makes the script exit 2 with `template` and write nothing. A slug name `</script><b>` placed in a row appears in the page only as `</script><b>`.

#### R-DASH-08 · `--check` proves the page is current
Elements: E-DASH-03
With `--check` the script renders in memory exactly as R-DASH-07 does and compares the bytes with the
file at the page path. Equal bytes → exit 0. A missing file, or a path that is no regular file → exit 2,
reason line naming the path as typed. Otherwise exit 1, with one line on stderr, chosen in this order:
1. when the old page's data block parses and some (slug, phase) color differs, the first one in slug
   order then table order: `<slug> <phase>: <old color> -> <new color>`;
2. else when the two blocks list different slugs: `slug list changed`;
3. else when some chip `text` differs: `text only`;
4. else when only `ledger_time` differs: `time only`;
5. else (the old block is unreadable, or the bytes differ outside the data block): `page differs`.
`--check` writes nothing.
Pass/fail: render, then append a failing `review` row for the slug with `ledger.py gate`; `--check` exits 1 and stderr is `<slug> review: grey -> red` (or the old color named); after a re-render `--check` exits 0; delete the page and `--check` exits 2. A new passing `ledger.py artifact` row only moves the ledger time, so `--check` exits 1 with `time only`. A changed stored input text under an already amber chip, with colors equal, gives `text only`. Editing one byte of the page outside its data block gives `page differs`.

#### R-DASH-09 · The page holds no network call and no machine path
Elements: E-DASH-05
The template and every rendered page hold no `://` substring, no `<link` tag, no `@import`, no `src=` or
`href=` attribute whose value starts with a scheme or `//`, and no `url(` that names a scheme; every
script and style is inline; the only font stack is system fonts. A rendered page holds no machine path:
not the absolute path of the repo, of the script or of the user's home folder; paths in chips and reasons
are repo-relative as the ledger stored them. The page text comes only from the plugin's own phase names,
state words, legend sentences and the slug, stage and path names the ledger and the tree hold. For each
of the four colors the template defines a text token and a background token (`--dash-green-fg` and
`--dash-green-bg`, and the same for `amber`, `red`, `grey`) under `:root` and again under a
`@media (prefers-color-scheme: dark)` block; each of the eight pairs has a WCAG contrast ratio of at
least 4.5. `dashboard.py` imports only the Python standard library and the one sibling module
R-DASH-05 names (`pipeline_config`); it never imports `ledger`.
Pass/fail: `agnostic_check.py --root . --deny <deny file>` passes with the template and `dashboard.py` in the tree; a test computes the contrast of the eight pairs from the template's tokens and every ratio is at least 4.5; a scan of a rendered page for `://`, `<link`, `@import`, the repo's absolute path and the home folder finds none; a scan of the script's import lines finds only the standard library and `pipeline_config`.

#### R-DASH-10 · `build_page` is checked before anything runs
Elements: E-DASH-04
`pipeline.workflow.js` accepts one new optional arg, `build_page`. When `'build_page' in A`, its value
must be a string matching `^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$`, with no segment equal to `.` or `..`,
a first segment other than `.truth`, and a collapsed path (as the workflow's own `collapse` forms it,
against `A.repo`) that differs from the collapsed paths of `spec`, of every `design` entry and of the
inspector's report file. Any other value (a number, `null`, an object, an empty string, an absolute
path, a path with a space, a path leaving the repo) throws
`pipeline: build_page must be a repo-relative path made of A-Z a-z 0-9 . _ - and /, with no empty, . or .. segment, not under .truth, and not an input or the report file`,
in the same block as the other arg checks, before any `agent`, `phase` or `log` call. With the arg absent,
every prompt, schema, label, log line, throw, row and result of the workflow reads byte for byte as it did
before this spec, and the existing `dashboard` arg keeps its meaning: a boolean that turns the
dashboard-match phase on or off.
Pass/fail: run the workflow with a stubbed `agent` and `log` that count calls; for each of `build_page: 5`, `null`, `''`, `'/abs/p.html'`, `'../p.html'`, `'a//b.html'`, `'.truth/p.html'`, `'a b.html'`, and the `spec` path itself, the run throws the message above with zero `agent` and zero `log` calls. With `build_page: 'docs/design/p.html'` the run does not throw. With the arg absent, the recorded `agent` prompts and `log` lines for a full run equal those recorded before the change.

#### R-DASH-11 · The workflow refreshes the page after each phase and never gates on it
Elements: E-DASH-04
With `build_page` set, the workflow runs the refresh `python3 -I <scripts_dir>/dashboard.py --repo
<repo> --slug <slug> --out <build_page>` (the scripts folder and values as the other commands use them)
through one mechanical relay agent call labelled `build-page`, which answers the printed JSON and the
process exit code. A refresh runs: (a) right after each phase whose recorded answer carries a numeric
`row_id` (a row written by this run, pass or fail), before the next phase's first call and before a stop
returns; and (b) once at the end of the run, on every return path, including stops, and including a run
where every phase resumed and wrote no row. A refresh counts as good when the exit is 0 and the answer
holds `ok` true, a string `out` and a boolean `changed`. Anything else (a non-zero exit, an answer that
does not parse, a relay that throws) writes exactly one log line `build_page: exit <n|unknown> after
<phase name|end>` and goes on. The refresh never changes the returned object (`phases`, `stopped_at`,
`models`, and the truth keys when present), never adds a `phases` entry, never throws, and is never read
as a gate. With the arg absent no refresh runs and no call, prompt or log line is added.
Pass/fail: with stubbed relays, a run that stops at a failed `review` calls the refresh after `spec`, `spec-inspection`, `dashboard-match`, `claim`, `test` and `review` rows and once more `after end`; against a real ledger in a scratch repo the page then shows spec, spec-inspection, dashboard-match, claim and test green, review red, and the rest grey. The same run with a dashboard script that always exits 1 returns an object equal to the first run's (same `stopped_at`), and the log holds one `build_page: exit 1 after <name>` line per refresh call, the last one `after end`. A run where every phase resumes still makes the `after end` refresh, and the page file exists afterwards.

#### R-DASH-12 · The page is committed; the plugin keeps its own
Elements: E-DASH-01, E-DASH-03
The page lives in the adopting repo at the default path `docs/design/build-dashboard.html` and is
committed with the design docs; the gitignore of an adopting repo does not list it. A project may run
`--check` in CI or before a merge; this spec adds no such wiring. This plugin adopts its own page: the
rendered page, one row per slice slug of the plugin's own ledger, is committed at that default path of
the plugin root, and `dashboard.py --repo <plugin root> --check` exits 0 on it at that commit. The
build-order table stays prose in `PIPELINE.md`; no hand-set status list takes its place.
Pass/fail: after the build, run from the plugin root `python3 -I skills/pipeline/scripts/dashboard.py --repo . --check`; it exits 0 and `git ls-files docs/design/build-dashboard.html` lists the file. Append a failing gate row to a copy of that repo's ledger and the same check on the copy exits 1.

## Non-goals
- No new phase and no change to any gate's verdict: the page shows only what rows already say.
- No hosted or published page; a project may publish the file itself.
- No status for work outside the ledger (a project's own build-order list, its prose plans).
- No edit to `ledger.py`, `gate_phase.py`, `truth_gate.py` or `pipeline_config.py`; the workflow change is the `build_page` arg and its refresh only.
- No "building now" color, no start row and no timer; the ledger holds no row while a phase runs.
- No CI wiring of `--check` in this slice, and no reading of `ledger.db`.

## Open questions (each with the default this spec assumes)
- The id area `DASH` also stands in `docs/specs/dashboard-match-spec.md` (R-DASH-01…) and its design (E-DASH-…); the owner signed E-DASH-01…05 here.
  Default: keep `R-DASH-NN` as written; the two specs stay in separate files and any tool that reads both keys its findings by file.
- The workflow refresh passes `--slug <slug>`, so a page written through `build_page` shows that slug alone, and two slugs sharing one `build_page` overwrite each other.
  Default: as the design says; a project gives each slug its own `build_page`, or runs the script with no `--slug` for the all-slug page.
- `infra:` rows are read per page slug, as every other phase is; proofs written under a project slug show on that slug's row only.
  Default: per page slug, no cross-slug lookup.
- Signoff rows match an element by `element_id` across slugs, as `ledger.py pills` does.
  Default: match as `pills` does; two slugs that share an element id share its verdict.
- `ledger_time` takes the greatest `at` of every replayed line, whatever the slug filter, so a row of a hidden slug moves `time only`.
  Default: every line counts, so the same ledger gives one time for any `--slug` choice.
- The ledger cannot tell a skipped `dashboard-match` (`dashboard: false`) from one not reached yet.
  Default: the grey chip reads `skipped or not run`; a later slice may add a row for a skipped phase.
- A missing `.truth/ledger.jsonl` exits 2 and writes no page, where an empty page of all-grey rows could serve a fresh project.
  Default: exit 2, the fail-closed choice; an empty ledger file with `--slug` given renders an all-grey row.
- The refresh after the last row phase and the refresh `after end` run the script twice in a row.
  Default: accept it; the second call prints `changed: false` and writes nothing.
- A phase that resumes (no row written) triggers no refresh of its own, so the page can lag until the next row or the end of the run.
  Default: accept; the refresh `after end` catches up.
- A bytes-only difference outside the data block (a template change) reports `page differs`, not a color.
  Default: `page differs`, exit 1.
