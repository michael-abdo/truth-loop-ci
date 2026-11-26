# Design-docs skill — spec (revision 2)

Design: `docs/design/design-docs-skill-design.md` (E-DDS-01…20, revision 3, signed by the owner on 2026-11-21 with
every open-question default as written). Inspection: `docs/inspections/design-docs-skill-design-inspection.md`
(pass, revision 2; the revision 3 fixes are its listed non-blocking defaults). Checked by
`skills/pipeline/scripts/spec_check.py --spec <this file> --design <that file>`. Builds one new skill folder,
`skills/design-docs/`, holding `SKILL.md` and five scripts in `skills/design-docs/scripts/`: `source_pin.py`,
`design_cos.py`, `design_check.py`, `design_round.py` and `design_review.py`. All five are standard library
only, run as `python3 -I <script>` from any directory, print one JSON object on stdout and free text on stderr
(the conventions of `ledger.py`, `gate_phase.py` and `spec_check.py`). The skill covers the COS layers L1
value, L2 concern, L2.5 dimensions and L3 intent, and no layer after L3. It writes no failure line, no test, no
binding Pass/fail and no code (R-DDS-21, R-DDS-22). The plugin names no project, company, account, person,
tool or model; every fixture uses invented names.

**Revision 2 (2026-11-21).** Fixes from the inspection of revision 1. No requirement is added or removed (44 stay).
- B1: three config keys the signed design's open questions 13, 14 and 15 allow, `sources_dir`, `commit_register` and `dim_trigger`, now exist in R-DDS-03, with R-DDS-07, R-DDS-12, R-DDS-14 and R-DDS-18 reading them. R-DDS-03 no longer says no key renames a folder, and R-DDS-18 no longer says the trigger stays 3.
- B2: `--signoff`, `ready` and `release` exit 1 with `no_elements` or `no_required_signer` instead of passing on an empty set (Shared rules, R-DDS-29, R-DDS-33, R-DDS-41, R-DDS-43).
- B3: `release` needs five named groups, each present, ok and equal to the bytes now on disk; a partial `--only` run merges by group (R-DDS-09, R-DDS-33).
- B4: an act whose cite needs a captured file that is absent exits 1 with `source_not_here` (Shared rules, R-DDS-08, R-DDS-14, R-DDS-15, R-DDS-17, R-DDS-18, R-DDS-19, R-DDS-20, R-DDS-23, R-DDS-36).
- Defaults taken: R-DDS-10 flags a session line only when its model is off `private_models`; an owner-act cite needs the owner's handle in the session locator (Shared rules); the leak scan prints `not_here` notes and scanned and skipped counts (R-DDS-12); `SKILL.md` says to rerun `design_check.py --only sources` after each act (R-DDS-01); `--owner-graded` stays self-declared and shows as a note (R-DDS-11); `start --drafter-model` gets the `private_models` check (R-DDS-25).
- Checked in the code: `pipeline_config.py` exits 1 on an unknown key (it reports an `UNKNOWN_KEY` finding); the sentence below now says so.

Today's behaviour, read from the code. `skills/design-docs/` does not exist. `ledger.py` has the sub-commands
`init`, `artifact`, `gate`, `resume`, `link`, `item`, `signoff`, `pills`, `orphans`, `rebuild` and `log`; its link
kinds are `element, requirement, claim, test, commit` (a `--to decision:<ID>` call exits 2, an
`element:<ID>` to `element:<ID>` self-link exits 0 and leaves `orphans` at status `ok`); `signoff` takes
`--element`, `--owner`, `--decision`, `--verdict yes|no`, accepts any decision text, and prints the row with its
`id`; every call opens the ledger, which creates `.truth/` and `.truth/.gitignore` (`ledger.db`) when absent.
`gate_phase.py` runs `--repo R --slug S --stage ST --input P … -- CHECKER`, runs the checker with no shell in the
repo, and records pass for exit 0 and fail for any other exit; its stage pattern is `[a-z][a-z0-9-]*` with an
optional `:<runner>` suffix and its slug pattern is `[A-Za-z0-9][A-Za-z0-9._-]*`; it exits 0 for a pass or a skip,
1 for a fail row and 2 for a usage or driver fault (including `ledger_stale`). `pipeline_config.py` reads
`.truth/pipeline.toml` only and exits 1 with an `UNKNOWN_KEY` finding on an unknown key; it holds no `private_models` key and this build does
not add one, so `private_models` is a key of the skill's own file `.truth/design-docs.toml` (R-DDS-03). `dashboard.py`
and the starter page `skills/pipeline/templates/build-dashboard.html` come from `docs/specs/build-dashboard-spec.md`
(revision 2) and are not yet in the tree; this spec uses only the command line that spec fixes
(`dashboard.py --repo <dir> --page <path> [--slug <slug> …] [--check | --lint | --emit-stripped]`; exit 0 clean,
1 a fault or a difference, 2 a usage refusal). The skill builds no edit to `ledger.py`, `gate_phase.py`,
`dashboard.py` or `pipeline_config.py`.

How the design's 21 signed open-question defaults land here: 1 (the wire) → R-DDS-06 and Non-goals; 2 (answers
gitignored) → R-DDS-26; 3 (leak scan 8 words) → R-DDS-12; 4 (copy test 12 words) → R-DDS-28; 5 (grader model) →
R-DDS-28; 6 (gate stages under "other rows") → R-DDS-09 and R-DDS-29; 7 (reopen label) → R-DDS-39; 8 (aggregate
write order) → R-DDS-37; 9 (round cap and `max_no`) → R-DDS-30 and R-DDS-38; 10 (lint before the dashboard script
exists) → R-DDS-32 and R-DDS-33; 11 (call transcripts) → R-DDS-06; 12 (the design's own elements need shapes) →
Non-goals and open question 12; 13 (folder layout) → R-DDS-03 (`sources_dir`); 14 (register gitignored, index committed) →
R-DDS-14 and R-DDS-03 (`commit_register`); 15 (dimension trigger 3) → R-DDS-18 and R-DDS-03 (`dim_trigger`); 16 (conflict reader) → R-DDS-24; 17 (parked concerns have no
ledger row) → R-DDS-20; 18 (no outward message) → R-DDS-16 and R-DDS-34; 19 (the manifest carries no words) →
R-DDS-43; 20 (draft `Confirms` optional with `none`) → R-DDS-22; 21 (standalone sign-off lives in the review
log) → R-DDS-05 and R-DDS-37.

## The phase table (fixed; every requirement below uses these names, in this order)

| # | Step | Script and command | Elements | The step is closed when |
|---|---|---|---|---|
| 1 | intake | `source_pin.py next-id`, `add`; `design_check.py --only sources` | E-DDS-02, E-DDS-03, E-DDS-04 | the index holds at least one line and the `sources` group reads ok on the bytes now on disk |
| 2 | people: values, concerns, intents, conflicts | `design_cos.py open`, `value`, `concern`, `dim`, `decision`, `park`, `conflict`; `design_check.py --only register` | E-DDS-05…E-DDS-10 | the `register` group reads ok: every concern rolled or parked, no `Open` decision cited, the dimension record or `waived` line present |
| 3 | revision rounds | `design_round.py start`, `answer`, `call`, `grade`, `stop-check`, `page`; `design_check.py --only rounds` | E-DDS-11…E-DDS-15 | the latest round file passes the `rounds` group |
| 4 | ready | `design_round.py ready` | E-DDS-13 | the ready mark `docs/design/rounds/<slug>-ready.json` holds the hashes now on disk and, with a ledger, the `design-ready` gate row passed |
| 5 | stakeholder review | `design_review.py release` | E-DDS-16 | a packet `docs/design/review/<slug>-pNN.json` exists for the hashes now on disk |
| 6 | sign-off | `design_review.py record`, `decide`, `reopen-scan`; `design_check.py --signoff` | E-DDS-17, E-DDS-18, E-DDS-19 | `design_check.py --signoff` exits 0 |
| 7 | handoff to the next phase | `design_check.py --handoff-dashboard`, `--handoff`, `--handoff --check` | E-DDS-19, E-DDS-20 | `design_check.py --handoff --check` exits 0 |

A step opens only when the one before it is closed; a red or a stakeholder `no` goes back to step 3, or to step 2
when the `no` states a concern the register lacks (R-DDS-38). Intake can reopen at any time: a new source makes
the `sources` group stale until `design_check.py --only sources` runs again.

## Shared rules (every requirement below uses these)

- **Names and ids.** `<slug>` matches `[A-Za-z0-9][A-Za-z0-9._-]*` in full. A handle matches `[a-z][a-z0-9]*`; the
  handle `adv` is reserved. `NN` is two or more digits. Ids: source `S-NN`; value `VAL-<handle>-NN`; concern
  `CON-<handle>-NN`, or `CON-ADV-NN` for an adversarial one; dimension `DIM-NN`; decision `D-<AREA>-NN`;
  conflict `CFL-NN`; reason `RSN-NN`; round question `Q-rNN-NN`; owner answer `A-rNN-NN`; packet
  `P-<slug>-NN`; element `E-<AREA>-NN`; `<AREA>` matches `[A-Z0-9]+`.
- **Words.** A word is a maximal run of letters and digits (`[^\W_]+`), case folded with `str.casefold()`. "A run
  of N words" is N consecutive words, across punctuation and line breaks.
- **Blocks and block hashes.** An element block runs from its `#### E-<AREA>-NN · <title>` line to the line
  before the next heading of level 1 to 4 outside a code fence, or the end of the file, trailing blank lines
  dropped. A decision block or a conflict block runs from its `### ` line to the line before the next heading of
  level 1 to 3. A block hash is the sha256 of the block's bytes, lines joined by `\n`. A picture is the text from
  an `<svg` start tag to the next `</svg>` of the page (outside the data region), named by its `id` attribute or
  else `svg-<n>` (`n` counted from 1 in file order); its hash is the sha256 of those bytes.
- **The stripped page.** The page with the bytes strictly between its two marker comments
  (`<!-- build-dashboard:data:begin -->` and `<!-- build-dashboard:data:end -->`) replaced by one `\n`, as
  `docs/specs/build-dashboard-spec.md` R-DASH-02 defines it. "The page hash" always means the sha256 of the
  stripped page. A page without exactly one marker pair has no stripped page, and the command that needs it
  exits 1.
- **Reasons.** A reason's text is written to `.truth/design-cos/<slug>-reasons.md` as a block `### RSN-NN`
  followed by the text. Every committed file and every manifest carries only a reason reference: the sha256 of
  that block, a space, and the location `.truth/design-cos/<slug>-reasons.md#RSN-NN`. No committed file holds a
  reason's text (open question 4).
- **The owner's act.** An owner act (confirming a decision, parking a concern, moving a conflict) names a pinned
  source of kind `session` by `--cite S-NN#L<a>-<b>` that resolves under R-DDS-08 and whose locator
  `session:<handle>-NN` holds the owner's handle (`[owner]`); a session source of any other handle does not count.
  A move with no such cite is refused, exit 1, nothing written.
- **A cite needs its file.** A command that takes `--cite` reads the captured file the cite names. When that file is
  absent (captured files are gitignored, so a fresh clone lacks them), the command exits 1 with the code
  `source_not_here` naming the id, and writes nothing. It never passes on the index line alone. The `sources` check
  group is softer: it reads an absent file as a `not_here` row (R-DDS-08).
- **The sources folder.** `<sources_dir>` is the config key `sources_dir` (R-DDS-03, default `docs/design/sources`).
  Every path this spec writes as `docs/design/sources/…` reads `<sources_dir>/…`.
- **Empty sets fail.** An element's required signers are the handles on its `Confirms (draft):` line plus the config
  stakeholders whose `signs` holds `all` or the element id (R-DDS-22). A repo with no element block in
  `docs/design/*.md` is `no_elements`; an element with no required signer is `no_required_signer`. `design_round.py
  ready`, `design_review.py release` and `design_check.py --signoff` each exit 1 on either, naming the element, and
  write nothing. An element that holds `none: <reason hash> <file location>` and has no config signer is therefore
  `no_required_signer` too.
- **Exit codes.** 0 = done or clean. 1 = a rule refused the act or a check found faults (nothing is written by
  a refused command). 2 = a usage refusal, a missing or unreadable input, a bad config, or a step gate (R-DDS-02).
  On exit 0 and exit 1 stdout holds exactly one JSON object on one line with at least the keys `ok` and `exit`;
  on exit 2 stdout is empty and stderr holds one reason line. No script prints text copied from a source, the
  register or an answer (R-DDS-13).
- **Ledger and gate calls.** A script calls `ledger.py` or `gate_phase.py` only when the config says
  `ledger = true` (R-DDS-03), always as `python3 -I <pipeline_scripts>/ledger.py --repo <repo> --slug <slug> …`
  or `python3 -I <pipeline_scripts>/gate_phase.py --repo <repo> --slug <slug> …`, always with the real
  command, never a stub, and never with `--force`.
- **Ignored folders.** The first write of any script makes sure `.truth/.gitignore` holds the lines `ledger.db`,
  `sources/`, `design-cos/`, `design-rounds/`, `design-review/` and `design-checks/` (it creates the file when
  absent and adds only the missing lines).

## Requirements

Unless it says otherwise, each Pass/fail line starts from a fresh scratch repo that holds invented fixtures, a
`.truth/design-docs.toml` with one owner handle `own` and stakeholder handles `ann` and `bob`, runs its steps in the
order written on that one repo, and reads each script's printed JSON and the files it names.

#### R-DDS-01 · The skill folder and its seven steps
Elements: E-DDS-01
`skills/design-docs/SKILL.md` names the seven steps of the phase table in that order, one heading each, and for
each step says which script and sub-command runs it and which check decides it. The skill is interactive: `SKILL.md`
states that the owner answers in the session and that no step is a workflow script. `SKILL.md` names the five
scripts, says each is added through the claims, tests, review and handoff loop, and names no project, tool or
model. `SKILL.md` tells the agent to rerun `design_check.py --only sources` after each act (each pin, each owner act
and each write that cites a source), so the step gates read a fresh result (R-DDS-02). The folder holds `SKILL.md`
and `scripts/` and nothing else this spec adds.
Pass/fail: a test reads `SKILL.md` and finds the seven step names in the order intake, people, revision rounds, ready, stakeholder review, sign-off, handoff, finds a sentence with `after each act` and `design_check.py --only sources`, each named script file exists in `skills/design-docs/scripts/`, and `agnostic_check.py --root .` on the plugin folder reports no hit.

#### R-DDS-02 · One command line shape, exit codes and step gates for the five scripts
Elements: E-DDS-01
Every script is called `python3 -I <script> --repo <dir> [--slug <slug>] <sub-command or mode> [flags]`. `--repo`
names an existing directory and is required; `--slug` is required by every command except `source_pin.py`
(its index is per repo). An unknown flag, an abbreviated flag, a flag with no value, a repeated flag that is not
documented as repeatable, a bare argument or `-h` exits 2 with empty stdout and creates nothing. The exit codes and
the one-line JSON are the Shared rules. A step gate refuses a command with exit 2, a stderr line naming the open
step, and no write, when the step before it is not closed (phase table): `design_cos.py` (all writes) needs step 1
closed; `design_round.py start` and `ready` need steps 1 and 2 closed; `design_round.py answer`, `call`, `grade`,
`stop-check` and `page` need a started round (`docs/design/rounds/<slug>-rNN.json` exists); `design_review.py
release` needs steps 1 to 4 closed; `design_review.py record`, `decide`, `withdraw` and `reopen-scan` need a
released packet; `design_check.py --signoff` needs a packet; `--handoff` needs the sign-off conditions to hold
(R-DDS-41). "Closed" is read from the last result `design_check.py` wrote to
`.truth/design-checks/<slug>.json` (R-DDS-09): the group is `ok` and its recorded fingerprint equals the one
recomputed from the files now on disk.
Pass/fail: with no check result file, `design_cos.py --repo R --slug S open` exits 2 with empty stdout and writes no file; after a clean `design_check.py --only sources` it exits 0; after one byte of a captured file changes it exits 2 again; `--rep R`, `--bogus`, a bare word and `-h` each exit 2 and create no file.

#### R-DDS-03 · The config file `.truth/design-docs.toml`
Elements: E-DDS-02, E-DDS-03, E-DDS-04, E-DDS-05, E-DDS-07, E-DDS-14, E-DDS-16
The skill reads one file, `<repo>/.truth/design-docs.toml`, with `tomllib`, and never reads `.truth/pipeline.toml`
or `pipeline_config.py`. Keys (all optional unless written required): `schema = "truth-design-docs/1"` (required);
`ledger` (bool, default false); `pipeline_scripts` (repo-relative folder holding `ledger.py`, `gate_phase.py` and
`dashboard.py`, default `skills/pipeline/scripts`); `page` (repo-relative, default
`docs/design/build-dashboard.html`); `read_tools` (list of strings: the read tools the project allows; a
write-capable tool is never listed); `public_locators` (list of glob strings); `private_models` (list of model
names; empty or absent means no private source may be read); `max_rounds` (int ≥ 1, default 5); `max_no` (int ≥ 1,
default 3); `leak_words` (int ≥ 6, default 8); `commit_answers` (bool, default false); `dim_trigger` (int ≥ 1, default 3; the integer `0` or the string `"off"` turns the count trigger off and is valid only with a `waived:` line, R-DDS-18); `sources_dir` (repo-relative folder, default `docs/design/sources`, never absolute, never holding `..`, never a link that leaves the repo); `commit_register` (bool, default false); `[roots]` (alias → repo-relative
folder); `[owner]` with `handle`; and `[[stakeholders]]`, each with `handle`, `role` (a label), `signs` (the string
`all` or a list of element ids) and `channel` (a label for the owner's own use). A handle is unique across the
owner and the stakeholders and is never `adv`. Any other key, a wrong type, `leak_words` under 6, a `max_*` under 1, a `dim_trigger` under 0 or a string other than `"off"`,
a duplicate or bad handle, a path that is absolute or holds `..`, `ledger = true` with a `pipeline_scripts`
folder that lacks `ledger.py` or `gate_phase.py`, or a missing file exits 2 from every script that reads it. The
folders `docs/design/rounds/`, `docs/design/review/` and `docs/decisions/` stand as written; only `sources_dir` renames
`docs/design/sources/`, and no key changes the `docs/design/*.md` element rule.
Pass/fail: a config with an unknown key, with `leak_words = 5`, with a stakeholder handle `adv`, with two stakeholders named `ann`, and with `ledger = true` and no `ledger.py` in `pipeline_scripts` each make every script exit 2 with empty stdout; `dim_trigger = 0`, `sources_dir = "/abs"`, `sources_dir = "../x"`, `sources_dir` naming a link out of the repo, and `commit_register = "yes"` each make every script exit 2 except `dim_trigger = 0`, which is accepted; a config holding only `schema` and `[owner]` is accepted, `design_check.py --only sources` on an empty index exits 0, and the defaults read as 3, `docs/design/sources` and false.

#### R-DDS-04 · No network, no sibling import, no protected file
Elements: E-DDS-01, E-DDS-04
No script imports `socket`, `http`, `urllib`, `ssl`, `ftplib`, `smtplib` or `subprocess` except where R-DDS-13 allows
`subprocess`, and no script imports another script of the skill or of the pipeline (run with `-I`, a sibling
import cannot load; each script keeps its own copy of the helpers it needs). No script writes, renames or deletes
`ledger.py`, `gate_phase.py`, `dashboard.py`, `pipeline_config.py`, `.truth/ledger.db`, the page's bytes between its
two marker comments (R-DDS-31), or any file in a folder it does not name in this spec. No script opens
`.truth/ledger.db`; the only ledger file a script reads is `.truth/ledger.jsonl`, read-only. No script writes a
decision id that starts `DEMO-`, and each refuses one on the command line (exit 1).
Pass/fail: a test greps each script's import lines and finds none of the names above (and, outside `design_review.py`, `design_round.py` and `design_check.py`, no `subprocess`); the same test runs every command of the five scripts against a repo where `ledger.py`, `gate_phase.py`, `dashboard.py`, `pipeline_config.py` and `.truth/ledger.db` are read-only and finds each file byte for byte as it was.

#### R-DDS-05 · The whole flow runs with none of the pipeline scripts
Elements: E-DDS-01, E-DDS-19
In a repo whose `pipeline_scripts` folder holds none of `ledger.py`, `gate_phase.py` and `dashboard.py`, and whose
config has `ledger = false`, every command of steps 1 to 6 runs and writes only the files this spec names. The gate rows
(R-DDS-09, R-DDS-29), the self-links (R-DDS-35), the `signoff` rows (R-DDS-36), the lint (R-DDS-32) and the
dashboard handoff (R-DDS-42) are skipped; the review log `docs/design/review/<slug>-reviews.jsonl` (R-DDS-36) and
the committed files are the record. The same rows can be written later from the log: `design_review.py record`
with `ledger = true` writes the missing ledger rows for every log line that has none, in log order (R-DDS-36).
Pass/fail: a scripted run from intake to `design_check.py --signoff` exit 0 in a repo with no `skills/pipeline/` folder at all exits 0 at every step; then with `ledger = true` and the scripts added, `design_review.py record` for one logged yes writes its `signoff` row and a second call writes nothing new.

#### R-DDS-06 · `source_pin.py`: the read list, four kinds, one captured file each
Elements: E-DDS-02
`source_pin.py --repo R next-id` prints `{"ok": true, "exit": 0, "id": "S-NN"}`, the next unused id (`S-01` for an
empty or absent index). `source_pin.py --repo R add --id S-NN --kind mcp|system|transcript|session --locator L
--file .truth/sources/S-NN.<ext> --model M [--tool T]` pins one source. The id must equal `next-id`; the file must
exist at exactly `.truth/sources/<id>.<ext>` (`<ext>` matches `[a-z0-9]{1,8}`) and be a regular file inside the repo
(links followed). Kinds: `mcp` (a read-only call to a connected data tool; `--locator` is a JSON object
`{"tool": <name>, "args": {…}}` and `--tool` is required and equals `tool`); `system` (a read of a file, an export,
a repo or a command's read-only output; `--locator` is `<alias>:<relative path>` with an alias from `[roots]`, and
`--tool` is required); `transcript` (a conversation record, a call's text or a stakeholder's written reply;
`--locator` as for `system`; `--tool` optional, for a local transcriber); `session` (the owner's words typed in the
session, saved verbatim; `--locator` is `session:<handle>-NN`, and `--tool` is refused). A `--tool` given must be an
entry of `read_tools`, or `add` exits 1 and leaves the index byte for byte as it was. A recording is never intake:
only text already on the machine is pinned (open question 11 of the design), and a transcriber is allowed only as
a `read_tools` entry. A locator that holds an absolute path, a `..` segment or an alias not in `[roots]` exits 1.
Pass/fail: `add` with `--tool` absent from `read_tools` exits 1 and the index bytes and modification time are unchanged; a listed tool writes exactly one index line and leaves exactly one captured file; `add --id S-05` when `next-id` says `S-02` exits 1; a `session` source with `--tool x` exits 1; a locator `/abs/path` exits 1; a source the agent never saved under `.truth/sources/` exits 1 (no captured file).

#### R-DDS-07 · The index: one line per pull, hashes computed by the script
Elements: E-DDS-03
`<sources_dir>/index.jsonl` (default `docs/design/sources/index.jsonl`) is append-only, one JSON object per line, UTF-8, `sort_keys`, each line ending
`\n`, the folder created when missing. A line holds the keys `id`, `kind`, `locator`, `at`, `sha256`, `bytes`,
`class`, `model`, `supersedes`. `locator` is the canonical string (an `mcp` locator as compact JSON with sorted
keys; the others as typed). `at` is `YYYY-MM-DDTHH:MM:SS±HH:MM` (local time with its offset). `sha256` and `bytes`
come from the captured file's bytes; no flag, environment variable or file carries a hash. `class` is `public` or
`private` (R-DDS-10). `supersedes` is the id of the latest earlier line with the same locator, or `null`. `add`
never rewrites, removes or reorders a line, and refuses (exit 1, no write) an id already in the index. A re-pull
of a locator writes a new id and leaves the old line.
Pass/fail: after two `add` calls with one locator the index holds two lines, line 2 has `supersedes` equal to line 1's id and line 1 is byte for byte as written; `add` with an id already present exits 1 and the index is unchanged; the `sha256` of each line equals `sha256sum` of its captured file; `add --sha256 x` exits 2; with `sources_dir = "design/src"` the index lands at `design/src/index.jsonl` and no file appears at `docs/design/sources/`.

#### R-DDS-08 · Source cites and the source check
Elements: E-DDS-03
A source cite is `S-NN#L<a>` or `S-NN#L<a>-<b>` (lines counted from 1; `a ≤ b`). A cite may appear anywhere in a design
element's text, a register entry, a decision block and a review-log line. `design_check.py --only sources` (the
`sources` group): re-hashes every captured file present and reports a finding `hash_mismatch` naming the id for
any file whose bytes differ from its index line; finds every cite in `docs/design/*.md`, `docs/decisions/*` and the
register files and reports `unknown_source` for a cite of an id no index line holds, and `range_past_end` for a
cite whose range lies outside the captured file (a file that is absent cannot be range-checked: its row reads
`not_here`); reports `duplicate_id` for two index lines with one id; reports, for every cite of an id that a newer line
supersedes, one note `may_be_stale` (a note, never a finding). A captured file that is absent reads `not_here,
cannot re-hash` in the `rows` list (amber), never `ok`, and never makes the group fail by itself; a command that needs the cite to resolve is stricter and exits 1 with `source_not_here` (Shared rules). The JSON holds `ok`,
`exit`, `findings` (each `file`, `id`, `code`, `detail`, sorted by file, id, code), `notes` and `rows` (each `id`
and `state` of `ok`, `changed` or `not_here`).
Pass/fail: editing one byte of a captured file makes `design_check.py --only sources` exit 1 with `hash_mismatch` naming that id; a cite of `S-99` exits 1 with `unknown_source`; a cite `S-01#L1-9999` on a 10-line file exits 1 with `range_past_end`; deleting the captured file gives exit 0 with the row `not_here` and no `ok` row for that id; a re-pull makes the old cite print one `may_be_stale` note and exit 0; after the captured file of `S-01` is deleted, `design_cos.py value add --cite S-01#L1-2` and `design_review.py record` citing `S-01` each exit 1 with `source_not_here` and leave every file as it was.

#### R-DDS-09 · The `design-sources` gate row and the check result file
Elements: E-DDS-03
Every run of `design_check.py` that writes no row of its own writes `.truth/design-checks/<slug>.json` (gitignored):
`{"schema": "truth-design-check/1", "at": …, "groups": {"<name>": {"ok": bool, "fingerprint": <hex>}}}` for each
of the five groups `sources`, `privacy`, `register`, `elements` and `rounds` that the run ran. A run with `--only <group>` merges into the existing file: it replaces only the groups it ran and keeps the others as they were (their stored fingerprints go stale by themselves when bytes change); a run with no `--only` runs all five and replaces all five; the first run on a fresh repo writes only the groups it ran. A fingerprint is the sha256 of the sorted
`<path> <sha256>` lines over every file the group reads: `sources` reads the config, the index and every file under
`.truth/sources/`; `register` reads the config, the index, `.truth/design-cos/`, `docs/decisions/` and
`docs/design/*.md`; `elements` reads `docs/design/*.md`, `docs/decisions/` and the cos index; `rounds` reads the
`register` set plus `docs/design/rounds/`, `.truth/design-rounds/` and the stripped page; `privacy` reads all of them.
With `ledger = true`, step 1 also writes one gate row: `gate_phase.py --repo R --slug S --stage design-sources
--input <docs/design/*.md each> --input docs/design/sources/index.jsonl --input <each captured file present> --
python3 -I <this folder>/design_check.py --repo R --slug S --only sources`, run by `design_check.py --gate sources`
(the only mode that calls `gate_phase.py`); the checker name on the row is `design_check.py`, a captured file that is
absent is not an input, and `resume` skips the stage only on the same bytes. The stage `design-sources` is not in the
dashboard's phase table, so the page lists it under "other rows" and colors nothing.
Pass/fail: after `design_check.py --only sources` the file `.truth/design-checks/S.json` holds `groups.sources.ok` true; with `ledger = true`, `--gate sources` writes one `gate` row with stage `design-sources` and checker `design_check.py`, a second call with no change skips (the driver prints `"skipped": true`) and writes no row, and after one captured byte changes the next call writes a new row with status `fail`; `--only sources` then `--only register` leave both groups in the file, and a later `--only sources` replaces only `sources`.

#### R-DDS-10 · Private by default; `private_models` guards the pin
Elements: E-DDS-04
A source's class is `public` only when its canonical locator matches an entry of `public_locators` under
`fnmatch.fnmatchcase`; nothing the agent passes can mark a source public. `source_pin.py add` for a `private` source
with an empty or absent `private_models` exits 1 and writes nothing. The line records the reading model in `model`.
`design_check.py --only sources` reports `reader_off_list` for a `private` line whose `model` is not in
`private_models`. A `session` source is always `private` (whatever the list says), so it is flagged on the same rule only: a session line whose
`model` is off `private_models`; a session line whose model is on the list reads clean.
Pass/fail: a locator that matches no `public_locators` entry pins as `private`; with `private_models` empty a private `add` exits 1 and the index is unchanged; with `private_models = ["m1"]` an `add --model m2` writes the line and `design_check.py --only sources` then exits 1 with `reader_off_list`; a session line with `--model m1` on the list reads clean and one with `--model m2` exits 1 with `reader_off_list`; a locator that matches `public_locators` pins as `public`.

#### R-DDS-11 · Every model call is recorded with its inputs; the class is derived, never trusted
Elements: E-DDS-04, E-DDS-05, E-DDS-07, E-DDS-10, E-DDS-13
`design_round.py --repo R --slug S call --round N --role reader|drafter|grader|conflict-reader|case-writer|other
(--model M | --owner-graded) --input <id> [--input <id> …]` records one call in
`docs/design/rounds/<slug>-rNN.json` under `calls`. Input ids are `S-NN`, `REGISTER`, `VAL-…`, `CON-…`, `A-rNN-NN`,
`E-…`, `D-…`, `Q-…`; the script computes each id's sha256 from the bytes now on disk (a source id: its captured file
or, when absent, the index line's hash; `REGISTER`: the people file; a `VAL` or `CON` id: its register block; an
answer id: its entry in the answers file; `E-…` and `D-…`: the block hash; `Q-…`: the question's recorded text
hash) and stores `{"id", "sha256"}` for each. The call's class is derived by the script and never taken from a
flag: `private` when any input id is a private source, `REGISTER`, a `VAL` or `CON` id, an owner answer, session
text, or an `E-…`, `D-…` or `Q-…` whose block or `from` list cites a private source id; otherwise `public`. A
`private` call with `--model` off `private_models` exits 1 and writes nothing. A call with `--owner-graded` records
`"model": "owner"` and `"owner_graded": true`; the flag is the agent's own declaration and no script can check it, so `design_check.py --only privacy` prints one note `owner_graded` (round, index and role) for each such call, which is how it is logged for the owner's review. A call with no `--input` exits 1. The roles `grader`,
`conflict-reader` and `case-writer` with `--model` equal to the round's `drafter_model` exit 1. `design_check.py
--only privacy` re-derives every call's class from its stored ids and reports `class_model_mismatch` for a derived
`private` call whose model is off `private_models` (a recorded class is never read), `call_no_inputs` for a call with no
input ids and hashes, and `input_hash_differs` for an input whose stored hash differs from the bytes now on disk (an
input whose file is gitignored and absent reads as a note `not_here`, never a finding).
Pass/fail: a `call` that lists a private source id with a model off the list exits 1 and the round file is unchanged, even when a hand-edited entry writes class `public` (`design_check.py --only privacy` exits 1 with `class_model_mismatch`); a hand-edited call entry with no inputs exits 1 with `call_no_inputs`; the same grader call with `--owner-graded` and no cleared second model exits 0, the round file says `owner_graded` and `design_check.py --only privacy` prints the note `owner_graded` for it and exits 0; a `grader` call on the drafter's model exits 1.

#### R-DDS-12 · The leak scan: no run of the private words in a committed file
Elements: E-DDS-04, E-DDS-05, E-DDS-12
`design_check.py --only privacy` scans the committed files (`docs/design/*.md`, the page outside its data region,
`docs/design/sources/index.jsonl`, `docs/design/rounds/*.json`, `docs/design/review/*`, `docs/decisions/*`, the
handoff file) against every private captured file present in `.truth/sources/`, the people file (unless `commit_register = true`, R-DDS-14), the reasons
file and, unless `commit_answers = true`, every file in `.truth/design-rounds/*-answers.md`. A run of `leak_words`
(default 8, never below 6) consecutive words of a scanned private file that also appears in a committed file is a
finding `leaked_run` naming the committed file and the private id (the source id, `REGISTER`, `RSN-NN` or `A-rNN`).
A shorter run passes. The finding prints the file and id and no word of the run. The JSON also holds `scanned` (the count of private files read) and `skipped` (the count of private files absent), and one `notes` entry `not_here` naming the id of each absent one, so a scan that read nothing never looks clean by itself. With `commit_answers = true` the
answers files are not scanned (the design's open question 2).
Pass/fail: a design doc that copies exactly 8 words of a private captured file exits 1 with `leaked_run` naming the doc and the source id, and copying 7 words exits 0; the printed JSON holds none of the 8 words; a committed round file that copies 8 words of an answer file exits 1, and with `commit_answers = true` it exits 0; after one private captured file is deleted the scan prints a `not_here` note naming its id and `skipped` equal to 1, with `scanned` one lower.

#### R-DDS-13 · Subprocess targets and script output
Elements: E-DDS-04
The only subprocess a script of the skill starts is `python3 -I <pipeline_scripts>/ledger.py`, `python3 -I
<pipeline_scripts>/gate_phase.py` or `python3 -I <pipeline_scripts>/dashboard.py`, run with an argument list and no
shell, from the repo. Anything else is a bug: no script holds a shell string, a `shell=True` call or another program
name. A script's stdout and stderr hold counts, ids, hashes, file paths and status words only; they hold no run of
`leak_words` words of any captured file, the people file, the reasons file or an answer file. A tool answer's bytes
reach disk only through the agent, never through a script.
Pass/fail: a test lists the `subprocess` call sites of the five scripts and finds each targets only the three script names, with a list argument; a run of every command on a repo holding private captured files prints JSON and stderr that hold no run of 8 words from any of them.

#### R-DDS-14 · The register of people: the owner first, handles from the config
Elements: E-DDS-05
`design_cos.py --repo R --slug S open` creates the people file `.truth/design-cos/<slug>-people.md` (gitignored; with
`commit_register = true` it is `docs/decisions/<slug>-people.md` instead, committed, and not in `.truth/.gitignore`)
and the committed index `docs/decisions/<slug>-cos-index.jsonl`, and registers the owner (the `[owner]` handle)
before any stakeholder. An entry is a block `### <ID>` in the people file with the lines `person:`, `layer:` (`L1`
or `L2`), `status:` (`proposed` or `confirmed`), `value:` (concerns only), `cite:` and `text:`. The index holds one
line per entry, with `id`, `handle`, `layer`, `status`, `cite` and `block_sha256` (the sha256 of the entry's
block), never the text. A command naming a handle absent from the config exits 1. An entry whose `cite` is missing
or fails R-DDS-08 exits 1 (`source_not_here` when the cited file is absent). Owner entries are written before any stakeholder entry: a stakeholder entry with no
owner entry in the index exits 1. A command that proposes values, concerns or intents records its model call
under R-DDS-11 with the register or the session source as input, so it runs on a `private_models` model; a committed people file still counts as private input there, and the leak scan does not read it (R-DDS-12) because it is committed on purpose.
Pass/fail: `design_cos.py value add --handle zed …` with `zed` absent from the config exits 1; a stakeholder value `add` before any owner entry exits 1; an entry with no `--cite` exits 1; the committed index holds no run of 8 words from the people file (`design_check.py --only privacy` exits 0) and the people file path is in `.truth/.gitignore`; with `commit_register = true` the people file sits at `docs/decisions/S-people.md`, is absent from `.truth/.gitignore`, and `design_check.py --only privacy` still exits 0.

#### R-DDS-15 · Values: proposed from pinned sources, confirmed only by a person's own words
Elements: E-DDS-05
`design_cos.py … value add --handle H --text T --cite S-NN#L<a>-<b> [--status proposed|confirmed]` writes
`VAL-<handle>-NN` (the number is the next for that handle; default status `proposed`). Status `confirmed` needs a
cite whose source is of kind `session` for the owner's own entries, and of kind `transcript` for a stakeholder's
entry; a stakeholder value cited to a `session` source exits 1 (an owner session never confirms a stakeholder); a cite whose captured file is absent exits 1 with `source_not_here`.
The skill saves the owner's answer in the session verbatim as a source of kind `session` first (R-DDS-06); it
asks for the person's own words to confirm or correct a proposed value; silence confirms nothing, so an
unanswered value stays `proposed`. Every packet and round marks anything built on a `proposed` value as such
(R-DDS-34): `design_check.py --only register` lists each element whose chain reaches a `proposed` value in a note
`built_on_proposed`.
Pass/fail: a stakeholder value with `--status confirmed` and a `session` cite exits 1; the same value with a `transcript` cite exits 0; an owner value with a `session` cite and `--status confirmed` exits 0; a value left `proposed` prints the note `built_on_proposed` for an element that rests on it and the check still exits 0.

#### R-DDS-16 · A stakeholder is never interviewed; the skill drafts a question set
Elements: E-DDS-05
When the transcripts and read-only records say too little about a stakeholder, `design_cos.py … ask-draft --handle H`
writes a short question set as a draft to `.truth/design-cos/<slug>-ask-<handle>.md` for the owner to send. The
command makes no network call, runs no send or write tool, and prints only the file path. The written answer
comes back as a pinned `transcript` source (R-DDS-06) and then supports a `confirmed` value (R-DDS-15). The scripts
hold no code that sends a message, and no config key names a send channel's address (a stakeholder's `channel` is
a label for the owner).
Pass/fail: `ask-draft --handle ann` writes `.truth/design-cos/S-ask-ann.md` and exits 0, its JSON holds the path and no question text, and a grep of the five scripts finds no `smtp`, `post`, `send` call to an outside address; `ask-draft --handle zed` exits 1.

#### R-DDS-17 · Concerns: "What if X?", one per person, with a value and a source
Elements: E-DDS-06
`design_cos.py … concern add --handle H --value VAL-<handle>-NN --cite S-NN#L<a>-<b> --text T` writes
`CON-<handle>-NN`. The text starts `What if` (case-sensitive, then a space). The command exits 1, writing
nothing, for a value id the register does not hold, a value of a different handle, a missing or invalid cite, or
text not starting `What if`, or a cite whose captured file is absent (`source_not_here`; the same holds for `concern confirm`). Concerns are never merged across people: two concerns with near-identical text from
two handles stay two ids. A concern found without a person's words is allowed only as `concern add --adversarial
--text T --cite …`, which writes `CON-ADV-NN` with no person and no value, status `proposed`, and
`design_cos.py … concern confirm --id CON-ADV-NN --cite S-NN#L<a>-<b>` is the owner's act (Shared rules) that sets
it `confirmed`. The skill asks "what could go wrong?" only to fill a gap and never records its own concern as a
person's.
Pass/fail: a concern with `--value VAL-zed-01` for an unregistered value exits 1 and the people file is unchanged; text "Will it break?" exits 1; two near-identical concerns from `ann` and `bob` write `CON-ann-01` and `CON-bob-01`; `concern add --adversarial` writes `CON-ADV-01` and `design_check.py --only register` lists it as an unconfirmed adversarial concern until `concern confirm` runs.

#### R-DDS-18 · Dimensions: the trigger, the record and the outside reader
Elements: E-DDS-07
The L2.5 gate is required when the register holds more than `dim_trigger` independent concerns (config key, int ≥ 1, default 3; a lower number
makes the gate come sooner) or the owner asks for exhaustive coverage (`design_cos.py … dim require`, which forces the gate whatever the key says).
The key is never off by itself: `dim_trigger = 0` or `"off"` is valid only while the register holds a `waived:` line, and with the trigger off and no
`waived:` line `design_check.py --only register` exits 1 with `trigger_off_unwaived`. `design_cos.py … dim add --object O --property P` writes `DIM-NN` to
`docs/decisions/<slug>-dimensions.jsonl` (open question 11). `dim round --n N --cases C --escapes X --case-writer-call
<round>:<index>` records one dimension round: the count of cases and of escapes, naming the recorded `case-writer`
call (R-DDS-11); `--cases` under 20 with `--escapes 0` exits 1; the case writer's call must be on a model other
than the round's drafter model and, when its inputs are private, on `private_models`, or `--owner-graded` stands.
An escaping case becomes a new `DIM-NN` or a `CON-ADV-NN`; `design_check.py --only register` reports
`escape_unrecorded` for a `dim round` with `--escapes` greater than the new `DIM` and `CON-ADV` records it names.
The loop repeats until no case escapes or 3 rounds pass; leftovers go into the next round's open items. A project
under the trigger writes `design_cos.py … dim waive --reason-text T --cite S-NN#L<a>-<b>` (the owner's act; a cite whose captured file is absent exits 1 with `source_not_here`),
which writes the line `waived: <reason hash> <file location>` as a reason reference (Shared rules) and no text.
Pass/fail: 4 concerns with no dimension record and no `waived` line make `design_check.py --only register` exit 1 with `dimensions_missing`; a `waived` line holding free text instead of a hash and a location exits 1; `dim round --cases 12 --escapes 0` exits 1; a case-writer call on the drafter's model exits 1; one with register input off `private_models` exits 1; 3 concerns or fewer with no record exit 0; with `dim_trigger = 2` three concerns and no record exit 1 with `dimensions_missing`; with `dim_trigger = 0` and no `waived:` line the check exits 1 with `trigger_off_unwaived`, and with a valid `waived:` line it exits 0.

#### R-DDS-19 · Concerns roll up to intents; each intent is a decision the owner confirms
Elements: E-DDS-08
`design_cos.py … decision add --area AREA --title T --intent I --concern CON-… [--concern …] [--value VAL-… …]` writes to
`docs/decisions/<slug>-decisions.md` the block `### D-<AREA>-NN · <title>` (exactly three hashes; the number is the next
for that area) with the lines `Intent:`, `Concerns:` (the ids), `Values:` (the ids) and `Open`. `decision confirm --id
D-… --cite S-NN#L<a>-<b>` is the owner's act; it replaces `Open` with `Confirmed by owner: <YYYY-MM-DD>` (the clock's
date) and adds an `Act:` line holding the cite. The skill writes only the intent, never an L4 failure line (the Claim
phase negates the intent). A `decision add` with no `--concern`, or with a concern id the register lacks, exits 1; a `decision confirm` whose cite names an absent captured file exits 1 with `source_not_here`.
`design_check.py --only register` reports `advice_no_quantifier` as a note for an intent holding none of the whole
words `every`, `all`, `always`, `never`, `no` (case folded), and `decision_open_cited` for a decision still `Open`
that a design element cites.
Pass/fail: a `decision add` with no concern exits 1 and the decisions file is unchanged; the heading `### D-X-01 · t` is written with three hashes; an intent "It works well" lists the note `advice_no_quantifier` and the check still exits 0; `confirm` with no `--cite` exits 1, and `confirm` citing a `session` source whose locator holds a handle other than the owner's exits 1; a decision still `Open` cited by an element makes the check exit 1 with `decision_open_cited`.

#### R-DDS-20 · Every concern ends rolled or parked; no L4, L5 or Pass/fail line is written
Elements: E-DDS-08
Every concern of every person ends in one of two states: named in the `Concerns:` line of at least one decision, or
`parked` by `design_cos.py … park --concern CON-… --reason-text T --cite S-NN#L<a>-<b>` (the owner's act; the text is written to the reasons
file and the park's reason reference to the cos index; `--reason-text` empty exits 1, and a cite whose captured file is absent exits 1 with `source_not_here`). `design_check.py --only register`
reports `concern_unplaced` for a concern in neither state (this also blocks `design_round.py ready`), `park_no_reason`
for a park with no reason reference, and `decision_no_concern` for a decision whose `Concerns:` line is empty or
names an id the register lacks. A pinned objection of a stakeholder to a parked concern reopens it in the review log
only; the ledger's signoff table is per element, so a parked concern gets no ledger row. No file the skill writes
holds a line that starts `Pass/fail`, `Failure`, `L4`, `L5` or `Test` as a label, or a key named `l4`, `l5`, `test` or
`pass_fail`.
Pass/fail: a concern neither rolled nor parked makes `design_check.py --only register` exit 1 with `concern_unplaced` and `design_round.py ready` exit 1; a `park` with `--reason-text ""` exits 1; a test greps every file the skill writes in a full run and finds no line starting `Pass/fail` and no key `l4`, `l5`, `test` or `pass_fail`.

#### R-DDS-21 · An element is an intent in the repo's shape, less the binding Pass/fail
Elements: E-DDS-11, E-DDS-08
The agent drafts and the owner confirms an element in `docs/design/<slug>-design.md`: a heading
`#### E-<AREA>-NN · <title>`, then seven labelled paragraphs, each starting a line with its label and a colon (open
question 7): `Cites:` (decision ids), `Intent:` (the L3 sentence), `Decision:`, `Why this one:`, `What the other costs:`,
`What this one costs:`, `Confirms (draft):`. No `Pass/fail:` line is written. `design_check.py --only elements`
reports, naming the element: `no_decision_cited` (an empty `Cites:`), `decision_unknown` (a cited id no record in
`docs/decisions/<slug>-decisions.md` holds, naming both ids), `decision_open` (a cited decision that is `Open`),
`label_missing` (naming the label) and `chain_no_concern` (cited decisions that reach no concern). Source cites may
appear anywhere in an element. A heading in the decision, conflict or register files, which use `### ` and other forms
and live in `docs/decisions/` and `.truth/design-cos/`, never matches the element heading rule `^#### E-[A-Z0-9]+-[0-9]{2,} · `.
The element checks run on `<slug>-design.md` only (open question 12).
Pass/fail: an element citing `D-X-09` with no record exits 1 with `decision_unknown` naming both ids; an element citing an `Open` decision exits 1 with `decision_open`; an element missing `Why this one:` exits 1 with `label_missing` naming it; the regex applied to `### D-X-01 · t`, `### CFL-01 · t` and `### CON-ann-01` matches none.

#### R-DDS-22 · The draft "who confirms" line and its check against the chain
Elements: E-DDS-09
An element's `Confirms (draft):` line holds handles, comma separated. `design_check.py --only elements` follows the chain
element, its cited decisions, their concerns, the concerns' people (the owner included), and reports
`confirms_handle_unknown` for a handle absent from the config, `confirms_omits_person` (naming the element and the handle)
for a person the chain reaches who is absent from the line, unless the element holds the line
`not asked: <handle> <reason hash> <file location>` (a reason reference, open question 6), and `confirms_missing` as a
finding for an element with no `Confirms (draft):` line, unless it holds `none: <reason hash> <file location>`. The
line is a draft for the V5 check; the skill writes no line labelled `Pass/fail` in an element (R-DDS-20). The
`Confirms` handles are the element's required stakeholders at review (R-DDS-33); the config adds only those whose
`signs` holds `all` or the element id. At review each confirming person gets the one validation question "if this held,
would your concern be answered?" (R-DDS-34); an answer of "not answered" is a `no` (R-DDS-36).
Pass/fail: a `Confirms (draft): zed` line exits 1 with `confirms_handle_unknown`; an element whose chain reaches `bob` and whose line holds only `ann` exits 1 with `confirms_omits_person` naming `bob`, and 0 with a valid `not asked: bob <hash> <location>` line; an element with no `Confirms (draft):` and no `none:` line exits 1 with `confirms_missing`.

#### R-DDS-23 · The conflict list: owned entries and four owner acts
Elements: E-DDS-10
`design_cos.py … conflict add --kind value|concern|intent|source --entries ID,ID --protects A=…;B=… --title T` writes
`### CFL-NN · <title>` to `docs/decisions/<slug>-conflicts.md` with the two ids and their people, what each protects, and
status `open`. Statuses are `open`, `owner-decided`, `for-review`, `stakeholders-agreed`. Only the owner moves a status, by
`conflict act --id CFL-NN --act value-wins|new-intent|send|park --reason-text T --cite S-NN#L<a>-<b>` (the owner's act, the
reason a reference): `value-wins`, `new-intent` and `park` set `owner-decided`; `send` sets `for-review`. A move with no
owner act cite exits 1, and so does a cite whose captured file is absent (`source_not_here`; the same holds for `conflict agree`). `conflict agree --id CFL-NN --cite S-NN#L<a>-<b> [--cite …]` sets `stakeholders-agreed` from
`for-review` only, with one `transcript` cite per named person. Two sources that disagree join the list with kind
`source`. The skill never picks.
Pass/fail: a `conflict act` with no `--cite` exits 1 and the file is unchanged; `--act send` writes `for-review`; `conflict agree` from `open` exits 1; two sources in disagreement written with `--kind source` appear as `CFL-01`; a status written by hand with no act cite makes `design_check.py --only register` exit 1 with `status_no_act`.

#### R-DDS-24 · The conflict reader, and what an open conflict blocks
Elements: E-DDS-10
Before `ready`, a reader on a different model from the drafter takes the register and the decisions labelled by handle
and lists the pairs it judges in conflict; it records the call under R-DDS-11 with role `conflict-reader`. The register
makes the input `private`, so the model is on `private_models`, or the owner reads and the call is `--owner-graded`
(design open question 16). `design_cos.py … conflict reader-result --call <round>:<index> --pair ID,ID [--pair …]` records the
listed pairs; `design_check.py --only register` reports `conflict_missing` for a pair the reader listed that no `CFL`
entry names, and `conflict_open` for any entry with status `open`. `design_round.py ready` exits 1 while either finding
holds. A conflict with status `for-review` appears in the packet of each person it names (R-DDS-34); `design_review.py
release` exits 1 for an `owner-decided` conflict that went against a stakeholder's concern when that stakeholder's packet holds
no item for it.
Pass/fail: a pair the reader lists that the file lacks makes `design_check.py --only register` and `design_round.py ready` exit 1 with `conflict_missing`; an `open` entry blocks `ready` with exit 1; a `for-review` entry naming `ann` and `bob` appears in both packets; a `conflict-reader` call off `private_models` given `REGISTER` exits 1.

#### R-DDS-25 · A revision round: the change table, two diffs and the open items
Elements: E-DDS-12
`design_round.py --repo R --slug S start --drafter-model M` begins round N (the next number after the last round file; the drafter reads the register and the owner's answers, so M must be on `private_models` like any private call, R-DDS-11, else it exits 1 and writes no file) and
writes `docs/design/rounds/<slug>-rNN.json` (`schema "truth-design-round/1"`) and one readable page
`.truth/design-rounds/rNN-page.md` (gitignored; open question 19) of five parts. (1) The change table: every element, picture
and decision whose block hash differs from the previous round's, each row with its cause (a source cite `S-NN#…`, or an owner answer id
`A-rNN-NN`); a change with no cause is flagged. (2) The doc diff: per element block, `added`, `changed`, `removed` or `same`
against the previous round's hashes. (3) The picture diff: tags added, removed or moved among the values of `data-phase`,
`data-element` and `data-ring` in the page (a tag is `moved` when the same value's rank among tags of that attribute
changed) and the page's picture list. (4) The open items: each `open` conflict with both cites shown by id, each concern
neither rolled nor parked, each element with no source cite, each source no element cites, each `Open` decision. (5) The
check questions (R-DDS-27). The round file stores ids and hashes only. A round with a changed block and no cause makes
`design_check.py --only rounds` exit 1 with `change_no_cause`. The skill drafts and redraws; it never decides a
contradiction between sources.
Pass/fail: a round after an element edit with no cause cite makes `design_check.py --only rounds` exit 1 with `change_no_cause` naming the element; the same edit with `--cause S-02#L1-3` exits 0; an `open` conflict appears in part (4) of every round until `conflict act` closes it; moving one `data-element` shape in the page lists it under `moved` in part (3); with `private_models = ["m1"]`, `start --drafter-model m2` exits 1 and writes no round file.

#### R-DDS-26 · Owner answers stay local; the round file holds hashes
Elements: E-DDS-12
`design_round.py … answer --round N --question Q-rNN-NN --kind answer|redirect --text T` appends the text to
`.truth/design-rounds/rNN-answers.md` (gitignored) as a block `### A-rNN-NN` and prints the answer id. A
`redirect` ("this element is wrong, because…") names the element in `--element`; an added source is a normal pin
(R-DDS-06). The committed round file holds question ids, element ids, grades, the answers' hashes (the sha256 of each
block), each call's model and its input ids with hashes (R-DDS-11) and the change table's cites, and never an answer's
text. `commit_answers = true` lets a project commit the answers file; the default is gitignored (design open question 2).
Pass/fail: after `answer`, `.truth/design-rounds/r01-answers.md` holds the text, the round file holds `A-r01-01` and a 64-hex hash and no word of the text, and `design_check.py --only privacy` exits 0; copying 8 words of the answer into the round file makes it exit 1 with `leaked_run`.

#### R-DDS-27 · "Understands" is shown by restating, predicting and breaking
Elements: E-DDS-13
The skill never asks "do you understand?". Each round the agent writes check questions from the current text and records
them with `design_round.py … question add --round N --element E-… | --picture ID | --conflict CFL-NN --kind
restate|predict|break --text T [--input-source S-NN | --fixture T2]`. Coverage rule: one question for every element
with no `match` at its current block hash, one reading question per picture with no `match` at its current picture hash
("which shape shows X, and what turns it red?"), and one per open conflict. A `predict` question takes its input only
from a `public` source or an invented fixture the script stores in the question text; a `predict` question citing a
private source exits 1 at `question add` and fails `design_check.py --only rounds` with `predict_private`. The question
text goes to `rNN-page.md`; the round file keeps its id, kind, `from` ids and text hash.
Pass/fail: `question add --kind predict --input-source S-03` with S-03 private exits 1 and writes nothing; a round with an element that has no `match` at its current hash and no question exits 1 with `coverage_gap`; one reading question per picture is required (a picture with none exits 1 with `coverage_gap`).

#### R-DDS-28 · Grading: a different model, support lines, a copy test and the owner's last word
Elements: E-DDS-13
`design_round.py … grade --round N --question Q-… --answer A-rNN-NN --grade match|partial|miss --call <round>:<index>
[--support L<a>-<b>] [--override --reason-text T --cite S-NN#L<a>-<b>]`. The grader call (R-DDS-11, role `grader`) must be
on a model other than the round's `drafter_model` (refused, exit 1, otherwise); the owner's answers are private, so the
grader is on `private_models`, or the owner grades himself and the call is `--owner-graded`. A `match` needs `--support`
(the lines of the element's text that back it) or exits 1. An answer that shares a run of 12 or more words (default; the
design's open question 4) with its element's text counts as copied: `grade` records `copied`, grades nothing, and the
question returns reworded (the next `question add` for that element is required). A `match` binds to the element's
block hash (a picture's hash for a picture); an edit after the match leaves the element with no `match` at its current
hash. The owner may overrule a grade with `--override`; the override and its reason reference go in the round file.
Pass/fail: an answer copying 12 words of its element's text records `copied` and the question returns; copying 11 words is gradable; an element edited after a `match` has no match at its new hash and the next round has a question for it; `grade` with a grader on the drafter's model exits 1; `grade --grade match` with no `--support` exits 1; with no cleared second model the round passes only as `owner-graded`.

#### R-DDS-29 · `ready`: coverage on the hashes now on disk, and one gate row
Elements: E-DDS-13
`design_round.py … ready --round N` exits 0 and writes the ready mark `docs/design/rounds/<slug>-ready.json` (`schema
"truth-design-ready/1"`, the round, the hash of each `docs/design/*.md`, the page hash, the index sha256, the round file
sha256) only when the repo holds at least one element, every element has a required signer (Shared rules), every element and every picture holds a `match` (or an owner override) at the hashes now on disk, and
the `register` and `sources` groups pass (R-DDS-20, R-DDS-24; a group missing from the check result reads not ok). Otherwise it exits 1, naming the first ungraded element (or `no_elements`, or `no_required_signer` with the element),
and writes nothing. With `ledger = true` it first runs `gate_phase.py --repo R --slug S --stage design-ready --input <each
docs/design/*.md> --input <page> --input docs/design/sources/index.jsonl --input docs/design/rounds/<slug>-rNN.json --
python3 -I <this folder>/design_check.py --repo R --slug S` and writes the mark only when the driver exits 0 (a driver
exit 1 makes `ready` exit 1, a driver exit 2 makes it exit 2). The checker name on the row is `design_check.py`; the
stage `design-ready` is not in the dashboard's phase table and shows under "other rows". After an owner override the mark
is written and the round file names the override.
Pass/fail: `ready` with one element ungraded exits 1 naming it and `docs/design/rounds/<slug>-ready.json` does not exist; with every element matched it exits 0, the mark holds the hashes now on disk, and with a ledger one `gate` row with stage `design-ready` exists; after an owner override it writes the row and the round file names the override; editing one design doc byte afterwards makes `design_review.py release` exit 1; a repo with no element exits 1 with `no_elements` and an element with no required signer exits 1 with `no_required_signer`, each with no mark written.

#### R-DDS-30 · The owner loop stops on four rules and never forwards
Elements: E-DDS-14
`design_round.py … stop-check` applies the four stops in this order and prints `{"stop": "ready"|"cap"|"stall"|"owner"|"none"}`:
(a) `ready` is written and `design_check.py` exits 0 (the normal exit); (b) the round count reached `max_rounds` (default 5)
with open items left, then it lists them as owner decisions each with a default; (c) two rounds in a row show the same hash for every
`docs/design/*.md` and the page, and add no new `match` (it prints `stalled` on stderr); (d) `stop-check --owner-stop`, the owner's
word. `design_round.py … start` for round `max_rounds + 1` exits 1, prints the open items and writes no round file. A stop writes no
`ready` mark, no `design-ready` row and no packet; moving on is the separate owner act `design_review.py release`.
Pass/fail: with `max_rounds = 5` and five round files, `start` for round 6 exits 1 and prints the open items; two identical rounds in a row print `stalled` and `{"stop": "stall"}`; each of the four stops leaves no ready mark, no `design-ready` row and no file under `docs/design/review/`.

#### R-DDS-31 · Pictures: copy the starter once; the skill never writes the data block
Elements: E-DDS-15
`design_round.py … page init` copies `skills/pipeline/templates/build-dashboard.html` (found under the folder two levels above the
scripts' folder, `../../pipeline/templates/`) to the config's `page` path once and exits 1 when the page already exists or the
starter is absent. `design_round.py … page set --from <file>` replaces the page with `<file>` after splicing the current page's data
region (the bytes strictly between the two marker comments) into it verbatim: whatever `<file>` holds there is discarded, and a
`<file>` without exactly one marker pair exits 1. It refuses (exit 1, no write) a `<file>` whose set of `data-` attribute names other
than `data-phase`, `data-element` and `data-ring` differs from the current page's, and never sets a status or a color. Every shape for a
pipeline phase gets `data-phase`, every shape for an element `data-element`, every ring shape `data-ring`, as the dashboard design
defines them.
Pass/fail: after `page set`, the bytes between the two marker comments equal the bytes before the call; a `--from` file that adds `data-status="green"` exits 1 and the page is unchanged; a `--from` file with two begin markers exits 1; `page init` on an existing page exits 1.

#### R-DDS-32 · The lint is advice in rounds and a block at release
Elements: E-DDS-15
During a round, `design_round.py … start` runs `dashboard.py --repo R --page <page> --lint` when the script exists in `pipeline_scripts`
and stores in the round file `lint: {"exit": n, "faults": count}` and prints the faults as advice. At release (R-DDS-33) a lint exit other
than 0 blocks. A page holding an element id no shape tags makes the lint exit 1, so `release` exits 1 and writes nothing. Where `dashboard.py` is
absent the lint is unavailable: the round file stores `lint: null`, `release` still runs and the packet says `"page_linted": false`,
and the dashboard handoff refuses (R-DDS-42).
Pass/fail: with a page tagging an element no design doc holds, `release` exits 1 and writes no packet; with `dashboard.py` absent, `release` exits 0 and the packet holds `"page_linted": false`, and `design_check.py --handoff-dashboard` exits 1.

#### R-DDS-33 · The review packet, frozen by hash
Elements: E-DDS-16
`design_review.py --repo R --slug S release` exits 1, writing nothing, unless: the latest check result (R-DDS-09) holds all five groups (`sources`,
`privacy`, `register`, `elements`, `rounds`), each `ok`, and each recorded fingerprint equals the one recomputed from the bytes now on disk (a group that is missing
from the file reads not ok; the findings are `group_missing`, `group_not_ok` and `group_stale`, each naming the group); the repo holds at least one element and each has a
required signer (Shared rules: `no_elements`, `no_required_signer`); the ready mark (R-DDS-29) holds the hashes now on disk; and, where `dashboard.py` exists, its `--lint` exits
0 (R-DDS-32). It then writes `docs/design/review/<slug>-pNN.json` (`schema "truth-design-packet/1"`): the packet id `P-<slug>-NN`;
one entry per element with its id, block hash and required stakeholders (the `Confirms (draft):` handles plus the config's
role-wide signers, R-DDS-22); the sha256 of every `docs/design/*.md` file and the page hash; the source ids cited (a private source as an id
only); `page_linted` (bool); and any withdrawal items (R-DDS-40). Stakeholders come from the config. A later edit needs a new packet; a
packet is never rewritten.
Pass/fail: `release` with a failed `design-ready` check, a failed lint, or a design doc changed after `ready` exits 1 and `docs/design/review/` holds no new file; a result file holding only the `sources` group makes `release` exit 1 with `group_missing` for the other four, and one stale fingerprint exits 1 with `group_stale`; a repo with no element exits 1 with `no_elements` and an element with no required signer with `no_required_signer`; a good `release` writes `docs/design/review/S-p01.json` holding one entry per element, no private source text, and a second `release` writes `S-p02.json` and leaves `S-p01.json` byte for byte as it was.

#### R-DDS-34 · One readable packet per stakeholder, and a draft note; nothing is sent
Elements: E-DDS-16, E-DDS-09
`release` also writes, per stakeholder with at least one element, `.truth/design-review/<slug>-pNN-<handle>.md` (gitignored: it holds that
person's concerns; open question 5) holding, per element: the intent in plain words, that person's own concerns it answers and no one
else's, its picture (the picture id), the validation question of R-DDS-22, a `yes / no / question` line, anything built on a `proposed`
value marked `proposed`, and each conflict that names that person; and one draft note `.truth/design-review/<slug>-pNN-note.md` for the
owner to send. Private sources appear in a packet as ids only. The skill makes no call to a send, post, message or write tool; the
connected source tools are read-only; sending is the owner's act.
Pass/fail: the packet for `ann` holds no concern text of `bob` apart from a conflict naming `ann`; no packet file holds a run of 8 words from a private captured file; a grep of the five scripts finds no call to any send or write tool; a `for-review` conflict naming `ann` and `bob` appears in both files.

#### R-DDS-35 · With a ledger, release writes one self-link per element
Elements: E-DDS-16
With `ledger = true`, `release` runs, once per element in the packet and before it writes any packet file, `python3 -I
<pipeline_scripts>/ledger.py --repo R --slug S link --from element:<ID> --to element:<ID> --pin <block hash>`. The call
must exit 0; a non-zero exit makes `release` exit 1 naming the element and write no packet file (link rows already written stay,
and a re-run writes them again; the dashboard reads distinct element ids). The decision id stays in the review log and the round
file; the skill never calls `link` with a `decision:` kind (the ledger exits 2 for it). The self-link leaves `ledger.py orphans`
quiet for the element, so the "no requirement yet" finding stays hidden until the Spec phase links the element onward; the owner
accepted this on 2026-11-21.
Pass/fail: on a fresh ledger, `release` for a packet of two elements writes two `link` rows with `from_kind` `element`, `from_id` equal to `to_id`, and `pin` equal to each block hash, `ledger.py pills` lists both, and `ledger.py orphans` reports no finding for either; running the real call with `--to decision:D-X-01` exits 2; with a ledger stub that exits 3 on `link`, `release` exits 1 naming the first element and writes no packet file.

#### R-DDS-36 · `record`: a stakeholder's verdict needs their words pinned
Elements: E-DDS-17
A reply is a source of kind `transcript` (R-DDS-06). `design_review.py … record --packet P-<slug>-NN --element E-… --handle H
--verdict yes|no --cite S-NN#L<a>-<b>` exits 1, writing no row, unless the cite resolves (R-DDS-08) to a pinned `transcript`
source holding the range (a cite whose captured file is absent exits 1 with `source_not_here`) (the owner's own sign-off cites a `session` source whose locator holds the owner's handle; open question 10), the handle is a required
stakeholder of that element, and the element's block hash still equals the packet's (otherwise exit 1 naming the element).
The agent may propose the mapping from a reply to elements and verdicts; the owner confirms it before `record` runs. The
decision id is the first `D-…` of the element's `Cites:` line (open question 8). With a ledger, `record` runs `ledger.py --repo R --slug S
signoff --element <ID> --owner <handle> --decision <D-ID> --verdict yes|no` and reads the printed `id`. Every `record` appends one line to
`docs/design/review/<slug>-reviews.jsonl`: `{"kind": "reply", "packet", "element", "handle", "verdict", "cite", "ledger_row"}`
(`ledger_row` null until a row lands; a later `{"kind": "ledger", …, "ledger_row": <id>}` line records each row when it lands). A decision id that
starts `DEMO-` is refused (exit 1). With `ledger = true` and log lines that hold no ledger row, `record` first writes the missing rows in log order.
Pass/fail: `record` with a reply source that does not hold the cited range exits 1 and writes no row; a `session` cite for a stakeholder exits 1; a verdict on an element whose block changed since the packet exits 1 naming it; `--decision DEMO-1` exits 1; an agent-proposed verdict never lands without `record`.

#### R-DDS-37 · Several stakeholders: the last ledger row always equals the true aggregate
Elements: E-DDS-17
The ledger and the dashboard read the latest `signoff` row per element whoever signed it, so the write order keeps that row true. A
`no` is written to the ledger at once. A `yes` is written to the log at once but to the ledger only when every required
stakeholder of that element holds a `yes` on the same packet; then `record` writes one row per stakeholder, in handle order, so the last row says
yes. A `yes` never carries across an edit: it binds to the element's block hash in the review log (the packet, the
element, the handle, the verdict, the cite, the ledger row id). With no ledger, the log is the record.
Pass/fail: with required stakeholders `ann` and `bob`, `ann` no then `bob` yes leave the latest `signoff` row for the element a `no`; both yes write two rows and the second row has verdict `yes`; `ann` yes alone writes no ledger row and one log line with `"ledger_row": null`.

#### R-DDS-38 · A `no` returns to the loop; revise, defend or withdraw; `max_no`
Elements: E-DDS-18
A `no` puts the element back into step 2: the next `design_round.py start` lists it first with the pinned reply cite. `design_review.py … decide
--element E-… --act revise|defend|withdraw [--reason-text T --cite S-NN#L<a>-<b>]` records the owner's pick (the reason as a reference, R-DDS-23's
rule). `revise` needs a new block hash; the element goes into the next packet and every required stakeholder reviews it again, and earlier yeses
on the old hash do not count. `defend` sends the same text again with the owner's reason; the stakeholder's verdict must change, and the skill never
overrides a stakeholder: after a `defend` resend the latest ledger row stays the stakeholder's `no` until a new verdict lands. `withdraw` is R-DDS-40. After
`max_no` (default 3) `no` replies on one element, `record` prints the owner decision (the element, the replies' cites, the three choices) and
`release` refuses that element until `decide` runs; a `no` after that decision (the 4th) stops the loop again (open question 9). A `no` that
states a concern the register lacks sends the work to step 2 (`design_cos.py … concern add`).
Pass/fail: the 3rd `no` on one element prints the owner decision and a `release` that includes the element exits 1 until `decide`; a 4th `no` after `decide` prints the decision again; a `defend` resend leaves the latest `signoff` row a `no` until a new `yes` is recorded; after `decide --act revise` and an edit, the next packet lists the element and a `yes` recorded on the old packet does not count.

#### R-DDS-39 · An edit to a signed element fails closed
Elements: E-DDS-18
`design_review.py … reopen-scan` runs first inside every `design_review.py` command and inside `design_check.py --signoff`. It compares each element's
current block hash with the hash in the latest packet that held it; for an element that changed, whose latest verdict (in the ledger when there is one, else in the
review log) is `yes`, it writes a `no` row: `ledger.py … signoff --element <ID> --owner reopened --decision <D-ID>:reopened --verdict no` and a log line
`{"kind": "reopen", "element", "old_hash", "new_hash", "ledger_row"}` (hashes and ids only; the cause is the hash change). Because the latest verdict is then `no`,
a second scan writes nothing. The page reads red until the new packet is signed. `design_check.py --signoff` may write `reopened` rows (it is not read-only), so a
caller expects ledger writes from it. The row's owner `reopened` and its `:reopened` suffix label it; the reason line of the chip names it (design open question 7).
Pass/fail: after a `yes` on an element and an edit to its block, `reopen-scan` writes one `signoff` row with owner `reopened`, decision id ending `:reopened` and verdict `no`, and a second call writes none; `record` for element 2 run after an edit to signed element 1 writes element 1's `reopened` row first; `design_check.py --signoff` after the edit exits 1 and a `reopened` row exists.

#### R-DDS-40 · Withdrawing an element that already holds a link row
Elements: E-DDS-18
A link row cannot be deleted, so an element that held a link row and then leaves the docs would keep `design-signoff` grey for ever. `design_review.py … decide
--element E-… --act withdraw` marks the element as withdrawn; the next `release` writes it into the packet as one withdrawal item (the element id, its last block hash,
`"withdraw": true`) that the required stakeholders sign through `record`; their `yes` writes `signoff` rows with a decision id ending `:withdrawn`
(`<D-ID>:withdrawn`), one per stakeholder, so the last row says yes, and the dashboard's `design-signoff` reads green. An element dropped before any packet needs nothing. An element
that left the docs after a packet, with no withdrawal signed by every required stakeholder, makes `design_check.py --signoff` exit 1 naming it (`unwithdrawn_element`).
Pass/fail: a withdrawn element signed by both required stakeholders writes `:withdrawn` yes rows and `design_check.py --signoff` exits 0 for it; the same element removed from the docs with no withdrawal exits 1 with `unwithdrawn_element`; an element removed before any packet exits 0.

#### R-DDS-41 · `design_check.py --signoff`: complete only on current, matching rows
Elements: E-DDS-19
`design_check.py --repo R --slug S --signoff` exits 0 only when: at least one element exists in `docs/design/*.md` (else the finding `no_elements`); every element has a required signer (Shared rules; else `no_required_signer` naming it); every element has, in the review log, a `yes` from every required stakeholder on
its current block hash; no conflict is `open`; no concern is neither rolled nor parked; no decision is `Open`; the `sources` group passes; no element has an
unwithdrawn reopen row (R-DDS-39, R-DDS-40); and, when `.truth/ledger.jsonl` exists, every `ledger_row` id the review log names matches a ledger row of the same
element, owner and verdict (a mismatch exits 1 naming the line). The command runs `reopen-scan` first. It prints `{"ok", "exit", "missing": […], "findings": […]}`, each `missing` entry the element and
the handle that has not said yes. This ends the skill's own work.
Pass/fail: with one required stakeholder's yes missing, `--signoff` exits 1 naming the element and the handle; with every yes it exits 0 in a repo with no ledger and no dashboard script; a review-log line naming ledger row 7 when the ledger row 7 is a `no`, or when the ledger has no row 7, makes it exit 1 naming that line; a repo with no element exits 1 with `no_elements` and an element with no required signer exits 1 with `no_required_signer`, so an empty review log never passes.

#### R-DDS-42 · `design_check.py --handoff-dashboard`: the page goes to the dashboard
Elements: E-DDS-19
Where `pipeline_scripts` also holds `dashboard.py`, `design_check.py --repo R --slug S --handoff-dashboard` first requires `--signoff` conditions to hold, then runs `dashboard.py --repo R --page <page> --lint` (must exit 0), checks the page holds
exactly one marker pair and a data region with an element `<script type="application/json" id="build-data">` (the starter's), runs `dashboard.py --repo R --page <page> --slug S` once so the chips fill
from the rows already written, runs `dashboard.py --repo R --page <page> --check`, and prints the one workflow argument line in the JSON key `arg_line`: `build_page = <page>` (the same line goes to stderr). It writes no `dashboard-lint`
row, no phase row and no status; it leaves the bytes between the markers to `dashboard.py` alone. The rows of stage `design-sources` and `design-ready` name stages the phase table does not list, so the page shows them under "other rows"
and colors nothing; the ledger's `design-signoff` phase turns green from the yes rows. Without `dashboard.py`, or with a lint exit other than 0, the command exits 1 and does not call the write step.
Pass/fail: with the dashboard present, `--handoff-dashboard` exits 0, prints `build_page = docs/design/build-dashboard.html` in `arg_line`, and `dashboard.py … --check` run on the page afterwards exits 0; a page lacking a marker pair exits 1 and `dashboard.py` is not called without `--lint`; the ledger holds no `gate` row of stage `dashboard-lint` written by the skill; with `dashboard.py` absent the command exits 1.

#### R-DDS-43 · The handoff file: ids, handles, hashes and locations only
Elements: E-DDS-20
After sign-off, `design_check.py --repo R --slug S --handoff` exits 1 while any sign-off is missing (or while `--signoff` would exit 1, `no_elements` and `no_required_signer` included), and otherwise writes `docs/design/<slug>-design-handoff.json`, version 1
(`"version": 1`), holding: per element its id, block hash, the decision ids it satisfies, the concern ids and person handles it answers, the source ids cited, its draft
`Confirms` handles, and its sign-off state per stakeholder (packet id, verdict, review-log line number); the decisions with their intents' locations (file and `D-` id); every parked concern with a reason reference
(hash and location); every conflict with its status and a reason reference; the dimension record (file and sha256) or its `waived` line (a reason reference); the page path and page hash; the source index path and sha256; the sha256 of every
`docs/design/*.md` file. It holds ids, handles, hashes, status words and file locations only: no register text, no source text, no free-text reason field, no key named `l4`, `l5`, `test` or `pass_fail` with a value. Every element in the docs
appears once. The Spec phase reads this file and the design docs and nothing else from this skill; what it does with them is informational (the Spec phase's own design decides): one or more requirements per element carrying `Why:` from the concern ids and `Asked by:` from the handles, the human-verifiable Pass/fail
from the draft `Confirms` line, each parked concern and each conflict decided against a stakeholder as an assumption or open question of the spec, the Claim phase then negating the intents, the Test phase writing the tests, Build and the review lenses doing the rest. Likewise informational: the manifest hash is an input of the
Spec phase's gate row, so an edit to the design after sign-off makes the Spec phase run again.
Pass/fail: `--handoff` with one yes missing exits 1 and writes no file; a good run writes a file with each element once, no run of 8 words from any private source, the people file or the reasons file (`design_check.py --only privacy` exits 0), parked-concern, conflict and `waived` entries each holding a reason hash and a location and no free-text reason field, and no key `l4`, `l5`, `test` or `pass_fail`; a file naming an element no doc holds fails the check of R-DDS-44.

#### R-DDS-44 · `--handoff --check` re-reads the manifest against the docs
Elements: E-DDS-20
`design_check.py --repo R --slug S --handoff --check` recomputes the manifest in memory and compares it, entry by entry, with the file on disk; it exits 0 when equal and otherwise exits 1 with a finding that names the
first difference: `doc_changed` (naming the design doc whose sha256 differs), `element_unknown` (an element the file names that no doc holds), `element_missing` (an element in the docs the file lacks), or `field_differs`. It
writes nothing. A manifest that is absent or not version 1 exits 2.
Pass/fail: changing one design doc by one byte after `--handoff` makes `--handoff --check` exit 1 naming that doc; a manifest naming an element that no doc holds exits 1 with `element_unknown`; the unchanged repo exits 0.

## Non-goals

- No change to `ledger.py`, `gate_phase.py`, `dashboard.py`, `pipeline_config.py` or the build dashboard design or spec; the skill writes only what they already read. `private_models` is not added to `pipeline_config.py` or `.truth/pipeline.toml`.
- No L4 failure, L5 test, binding Pass/fail, formal predicate or code, and no COS layer after L3: the Spec, Claim, Test and Build phases own them. The skill stops at a signed design whose elements are L3 intents.
- No sending of any message, mail or post from any script, and no write to any source system; every outward act is the owner's. No tool-permission hook for the wire (design open question 1): the plugin documents it in `SKILL.md` and builds none.
- No change to the build dashboard's tag rules, its phase table or its lint; the skill only calls them.
- No pin of a sign-off to design bytes in the ledger (the ledger's baseline table is still pending); the skill keeps the hash in its own review log and reports a stale yes itself.
- No shapes for the plugin's own design docs in this slice (design open question 12): a later slice, tracked with the build dashboard design's open question 4.
- No model ranking of designs and no auto-sign: a stakeholder's yes is a person's, never inferred.

## Open questions (each with the default this spec builds)

1. **Config keys beyond the design's six (R-DDS-03):** the design names `public_locators`, `private_models`, `max_rounds`, `max_no`, the stakeholder fields and `ledger`, and (its open questions 13 to 15) a sources folder, a register switch and a dimension trigger; it is silent on the rest. Default: those three as `sources_dir`, `commit_register` and `dim_trigger`, and also `schema`, `pipeline_scripts` (default `skills/pipeline/scripts`), `page`, `read_tools`, `leak_words`, `commit_answers`, `[roots]` and `[owner]`, exactly as R-DDS-03 lists them; any other key exits 2.
2. **How a locator matches `public_locators` (R-DDS-10):** the design says "matches an entry". Default: `fnmatch.fnmatchcase` of the canonical locator string against each entry.
3. **Whose words a `transcript` holds (R-DDS-15):** a transcript source names no speaker, so a script cannot check that a confirmed value rests on that person's own words. Default: the script checks the source kind only; the owner's `--status confirmed` act is the claim, and the cite is on record.
4. **Where reason text lives (Shared rules):** the design says a reference is a hash plus a file location and does not say which file. Default: `.truth/design-cos/<slug>-reasons.md`, blocks `### RSN-NN`, gitignored; the committed files and the manifest carry only the hash and the location.
5. **Where the stakeholder packets and the draft note live (R-DDS-34):** the design says "a human-readable packet per stakeholder" with no folder, and a packet holds a person's concerns. Default: `.truth/design-review/<slug>-pNN-<handle>.md` and `<slug>-pNN-note.md`, gitignored; only the `<slug>-pNN.json` packet is committed.
6. **The `not asked` and `none` lines (R-DDS-22):** the design writes `not asked: <reason>` and `none: <reason>`; revision 3 moved other reasons to a hash plus a location. Default: the same, `not asked: <handle> <reason hash> <file location>` and `none: <reason hash> <file location>`, so no free text sits in a committed design doc.
7. **How an element's seven labels are found (R-DDS-21):** the design lists the labels and not their layout. Default: each label starts a line and ends with a colon (`Cites:`, `Intent:`, `Decision:`, `Why this one:`, `What the other costs:`, `What this one costs:`, `Confirms (draft):`).
8. **Which decision id goes on a `signoff` row (R-DDS-36):** an element may cite several decisions and `ledger.py signoff` takes one `--decision`. Default: the first `D-…` id on the element's `Cites:` line.
9. **When `max_no` stops the loop (R-DDS-38):** the design says "after 3 `no` replies" and its Pass/fail says "a 4th `no`". Default: the 3rd `no` prints the owner decision and blocks the element's next `release` until `decide`; a `no` after that decision (the 4th) stops it again.
10. **The owner as a signer (R-DDS-36):** the owner is a person in the register and can be in a `Confirms (draft):` line, but his words are a `session` source and the design names only a stakeholder's `transcript`. Default: the owner's own `record` cites a `session` source; a stakeholder's cites a `transcript`.
11. **Where the dimension record lives (R-DDS-18):** the design names a record and a `waived` line but no file. Default: `docs/decisions/<slug>-dimensions.jsonl`, one line per `DIM`, per dimension round and the `waived` line.
12. **Which design docs the element checks read (R-DDS-21, R-DDS-41):** the design applies the element shape to the adopted design and sign-off to "every element in `docs/design/*.md`". Default: the element-shape checks (`design_check.py --only elements`) read `docs/design/<slug>-design.md` only; sign-off and the handoff read every element of every `docs/design/*.md`, so a design doc signed before adoption goes through one packet too, and its entries carry empty decision lists.
13. **A fresh clone (R-DDS-08, R-DDS-09, R-DDS-11):** gitignored files are absent, and `.truth/design-checks/` is gitignored. Default: a captured file or answer that is absent reads `not_here` (amber, a note, never a pass and never a finding); a step gate reads no result file, so `design_check.py` runs first.
14. **Which slug the ledger rows use (R-DDS-35, R-DDS-36, R-DDS-42):** the design says "the ledger" and the dashboard shows slugs. Default: the one `--slug` the owner passes to every script is the slug of every row; to show the rows beside a build's, the owner passes the pipeline's slug.
15. **How many questions per element (R-DDS-27):** the design says "one question for every element with no `match`" and names three kinds. Default: one question per element per round, the agent picks the kind, the owner may add more.
16. **How a picture is named (Shared rules):** the design says "one reading question per picture" with no naming rule. Default: the `<svg … id>` value, else `svg-<n>` counted from 1.
17. **The round page (R-DDS-25):** the design says "one page of five parts" and no file. Default: `.truth/design-rounds/rNN-page.md`, gitignored, written by `start`; its path is printed.
18. **The `.truth/.gitignore` lines (Shared rules):** the design says "gitignored" for six folders. Default: the first write adds the lines `ledger.db`, `sources/`, `design-cos/`, `design-rounds/`, `design-review/`, `design-checks/`, creating the file when absent and adding only missing lines.
19. **The owner's act on a decision (R-DDS-19):** the design says the owner confirms and does not name the proof. Default: a `session` cite is required, the same act as for a conflict move, written as an `Act:` line of the decision block.
20. **Where the scripts look for the starter and the pipeline scripts (R-DDS-31, R-DDS-03):** the skill must not import siblings and the design gives no path. Default: the pipeline scripts at the config's `pipeline_scripts` folder; the starter page at `skills/pipeline/templates/build-dashboard.html` of the plugin that holds the skill (two folders up from `scripts/`), and `page init` exits 1 when it is absent.
21. **What `--handoff` runs first (R-DDS-43):** the design says it "exits 1 while any sign-off is missing". Default: it checks the `--signoff` conditions read-only (it never writes a `reopened` row) and exits 1 naming a due reopen.
