# Truth phases — claims (truth-loop v2, build step 7, slice 2)

> source: truth-phases-spec.md sha256:319c1a7a3ee3de6aca29fc8b36c5d33945685805067818c7e38f9f1dafbf16d9
> source: ../design/truth-phases-design.md sha256:95ad60370e9821fbe108a2b752f326f68c4622161ce4aa08e88b41457c5ea4b1
> source: ../../skills/truth-telling/references/TRUTH-TELLING-DESIGN.md sha256:7b77eef2d8a768f636027a2ac8467ae8ec55a081001638f1c82b9470f78b5196
> source: ../../skills/truth-telling/scripts/claims_check.py sha256:e660de6d462a9e0909115b7cc8baa6c20485e51f54e6ed3714ed2aa73a29861b
> source: ../../skills/truth-telling/scripts/write_handoff.py sha256:37ecca80bd84c5973dd12c182cedb0230bd07e31c8e81ceae42662a88ffa5035
> source: ../../skills/execute/scripts/check_handoff.py sha256:b25d071fed81bbf29fb3f151201ebe65579f5672262d131d2548ff22e1ff74fe

Written against the spec (revision 5: R-TRUTH-01..14, Terms, Non-goals and open-question defaults, taken as given),
the signed design (E-TRUTH-01..08), the doctrine (R1–R18, its §2.7 and §4) and the three tools R-TRUTH-14 keeps byte for
byte, all pinned (an edit to one reads `source_drift`). The inspection report
(`docs/inspections/truth-phases-spec-inspection.md`, Y-1..Y-10 open) is read, not pinned; §4 holds what it left open.

**Today** = base `b1de320` of `truth-loop/v2`: `skills/pipeline/scripts/truth_gate.py` does not exist; `gate_phase.py`
(`0a10054d…`), `pipeline.workflow.js` (`f2914834…`) and `truth-loop.workflow.js` (`72a5de8a…`) are under change, not
pinned. On scratch copies (2026-11-14) the script call exits 2 with an empty stdout, the driver refuses checker-mode
`--model`, and the workflow ignores `truth`.

Paths start at the plugin root unless they start with `plugins/`. Row names (`05a`) are stable. Fixtures use invented
names (`R-ACME-01`, `C-ACME-01`; models `model-c`, `model-t`, `model-r`, `model-k`, `model-j`; mutants `M2`, `M7`,
`M9`), apart from the child's fixed `fable` and `opus`. A test file never names a `C-TRUTH` id this doc lacks
(claims_check reads it as `unknown_ids`).

---

## 0 · Shared definitions (every claim uses these words with exactly these meanings)

### 0.1 Words
- **TG**: `python3 -I <plugin>/skills/pipeline/scripts/truth_gate.py`. **GP**: the driver, `gate_phase.py` in TG's own
  real folder, run as a process (§4 Q3). **LOG**: `python3 -I <that folder>/ledger.py --repo R log`, another process;
  a **row** is one entry of its `gate` list (`stage`, `status`, `inputs`, `report`, `model`); a **blank model** is
  JSON null. **R**: the absolute root of a scratch repo.
- **Answer**: TG's whole stdout parsed as one JSON object; empty stdout, other text or a list is **no answer**. Every
  TG row also compares the process exit with the answer's `exit`.
- **IL(p)**, R-TRUTH-02's input list of phase p (repo-relative POSIX names, sorted by code point, unique): claim =
  {spec, claims}; test = IL(claim) ∪ {map} ∪ every `tests` entry of every map claim ∪ every regular file under the
  fixtures folder, recursively, dotfiles included; review = IL(test) ∪ {facts}; handoff = IL(review) ∪ {handoff}.
- **Flags a checker takes**: claim {--root, --spec, --claims, --id-pattern, --input}; test: claim's ∪ {--map,
  --fixtures, --test-command}; review: claim's minus --id-pattern, ∪ {--map, --fixtures, --facts}; handoff: review's
  ∪ {--handoff, --test-command}. With `--input`, each flag IL(p) needs is required (`--fixtures` defaults to
  `fixtures/known-bad`). No subcommand takes `--model`.
- **Truth call** (a workflow agent call whose prompt holds a TG line; C-TRUTH-23, -25, -27, -28): one mechanical relay
  agent per command, so no command line reaches a second agent, whatever the answer (a void answer ends the run, never
  a retry). Its prompt opens with the relay text of the Spec-box phases (the shortest head, the text before the first
  blank line, among the GP calls' prompts) and holds one TG line, the prompt's last; a plan or adopt prompt also asks
  for the `whole stdout object` (R-TRUTH-11). The line takes plan {--root, --slug, --spec, --claims}; adopt {--root,
  --branch, --scripts-dir, --protect, --facts, --facts-sha, --allow-missing}; drive {--root, --slug, --facts, --map,
  --timeout}, its phase's checker flags (bar `--input`) and `--resume-only`. A flag stands once (`--scripts-dir` and
  `--protect`: once per value), `--timeout` as a positive integer; a drive line holds its phase word and no other
  word, a plan or adopt line none; never `--input`, `--model` or `--force`. The script answers any other flag
  `usage:`, exit 2 (R-TRUTH-01), which ends every real run. The relay's model, effort and label stay open (§3).
- **Fold equal** (a, b): with x = a.strip().lower(), y = b.strip().lower(), `x in y or y in x`. **Single-line**:
  `"".join(s.splitlines()) == s`, the driver's rule (§4 Q2).
- **Valid J** (the `--facts-json` object): `models` {claims, tests, review, recheck: single-line strings, non-empty
  after strip; equivalents: such a string or null}; `independence_ok` bool; `recheck` {changed bool, entries: a list
  of objects, each with a string `claim`, `verdict` ∈ {SUPPORTED, INVENTED, CONTRADICTS}, a bool `test_can_say_no`};
  `equivalents` null or {checked int, survivors: objects with string `mutant`, `input`, `breaks`, `kill_row`;
  equivalent: objects with a string `mutant`}; `models.equivalents` null exactly when `equivalents` is null. Every key
  named here must be present (an absent key is not null: Derive copies `models`, so the file would lack it), a bool
  is `true` or `false` only (never 0, 1 or a string), an int is a JSON integer (never `true`, `3.0` or `3.5`), a
  string slot takes a JSON string only. Extra keys in an entry are ignored.
- **Derive(J)**, the file the writer must write: `schema` = `"truth-review-facts/1"`; `slug` = `--slug`; `models`,
  `independence_ok` = J's; `recheck` = {changed: J's, entries: the count of J entries, contradicts / invented: the
  `claim`s of entries with that verdict, toothless: the `claim`s with `test_can_say_no` false}; `equivalents` = null,
  or {checked: J's, survivors: the survivor `mutant`s, judged: survivor and equivalent `mutant`s, details: {mutant:
  {input, breaks, kill_row}} per survivor}; `bound` = {claims: the claims doc's sha256, tests: a sha256 per map-named
  test file, fixtures: a sha256 per non-null map `known_bad`}, read at write time; `carried` = {contradicts,
  toothless, survivors, details} by C-TRUTH-12's rule. Lists compare as sets.
- **Valid facts file**: one UTF-8 JSON object shaped as Derive builds it, and text that reads as no such object
  (empty, cut, text after the object, bytes that are no UTF-8) is no valid facts file. R-TRUTH-06's eight keys, each
  present; `schema` exactly `truth-review-facts/1`; `slug` a string; `models` as in a valid J; strings, string lists,
  bools (`true` or `false` only) and ints (a JSON integer only) where Derive puts them; digests 64 lower-case hex
  with nothing around them; J's null rule and every survivor ∈ `judged`. **Unreadable** (R-TRUTH-07) means the
  system cannot read P as a file: absent, a folder, a link to nothing or to itself. A file that reads but is no
  valid facts file is `facts_invalid`, never `facts_missing`.
- **Canonical bytes**: `json.dumps(obj, sort_keys=True, indent=2) + "\n"` (fixture strings stay ASCII).
- **Fresh facts**: valid, `bound.claims` = the claims doc's sha256 on disk, and every `bound.tests` and
  `bound.fixtures` entry = its file's sha256 on disk (an absent file differs: a deleted claims doc, test file or
  fixture makes the facts stale and `review` names its path); where a phase reads the map, every test file the map
  names also sits in `bound.tests` (a test file the map gained after the facts makes them stale, as C-TRUTH-13's
  `facts_stale` reads it; §4 item 11(d)). **Stale**: valid and not fresh.

### 0.2 Scratch repos
- **G**, the clean repo (each lane builds it in its own file from these words): a temp folder outside any repo
  (asserted), `git init -q`, local `user.name` and `user.email`. `docs/specs/acme-spec.md` holds the headers
  `#### R-ACME-01 · a` and `#### R-ACME-02 · b`. `docs/specs/acme-claims.md` pins it (`> source: acme-spec.md
  sha256:<digest>`) and defines `#### C-ACME-01 · a` and `#### C-ACME-02 · b`, with `Covers: R-ACME-01` and `Covers:
  R-ACME-02`, each followed by a blank line. `tests/test_acme.py` holds `test_C_ACME_01_known_bad_reads_red` and
  `test_C_ACME_02_known_bad_reads_red` (docstrings `@claim <id>`), each asserting that `fixtures/known-bad/<id>.json`
  (found from `__file__`) holds `"verdict": "pass"`; both fixtures hold `{"verdict": "fail"}`, so both claims are red.
  Map `docs/specs/acme-claims-map.json` = `claims_check.py --root R --claims R/docs/specs/acme-claims.md --tests
  R/tests/test_acme.py --fixtures R/fixtures/known-bad --map-out R/docs/specs/acme-claims-map.json`. Facts
  `docs/specs/acme-review-facts.json` = the canonical bytes of a valid fresh file: models `model-c`, `model-t`,
  `model-r`, `model-k`, `model-j`; recheck {changed false, entries 0}, equivalents {checked 0} and carried, all lists
  and details empty; independence_ok true. Commit. Handoff `docs/specs/acme-handoff.json` = `write_handoff.py --root
  R --slug acme --claims-path docs/specs/acme-claims.md --claims-commit <HEAD> --test-command "<CMD>" --test-file
  tests/test_acme.py`, a `--test-id` per collected id, a `--failing` per failing id, `--authored-by
  '{"claims":"model-c","tests":"model-t","review":"model-r"}' --claims-map docs/specs/acme-claims-map.json --fixtures
  fixtures/known-bad --expect-count 2 --out R/docs/specs/acme-handoff.json`, **CMD** = `python3 -m pytest -q
  tests/test_acme.py`. Then `ledger.py --repo R init` and a second commit of all but `.truth/`. Slug `acme`. On G,
  TG claim, test, review and handoff each exit 0: every lane's first positive control.
- **G+x**: G with change x made after it was built (uncommitted unless x says committed). **G/sub**: G one folder
  below its work tree's top.
- **Layout copy**: TG's folder plus `../../truth-telling/scripts/claims_check.py` and
  `../../execute/scripts/check_handoff.py`, copied at the plugin layout into a temp folder. **DS** (driver shim): a
  layout copy whose `gate_phase.py` is the real text with only its `__main__` block replaced: append `sys.argv[1:]` as
  one JSON line to a log file named in its text, print the row's canned stdout, exit with its canned code.
- **pytest shim**: an executable `pytest` first on PATH that appends `{argv, cwd, PYTHONDONTWRITEBYTECODE}` as one
  JSON line to a log file named in its text, then runs `<the test's sys.executable> -m pytest <argv>`.

### 0.3 Stub runtimes (node; house pattern of `test_gate_phase_workflow.py`, `…_r4_workflow.py`, `…_r5_workflow.py`)
- **W-stub** runs a temp copy of `pipeline.workflow.js` in a fresh `vm` context whose only globals are `args, agent,
  parallel, pipeline, phase, log, budget, workflow`. A **TG line** is a prompt line holding a token ending in
  `truth_gate.py` followed by a subcommand token, read by blanks and quote pairs (no escapes), `--name value` or
  `--name=value`; any word that is no flag or flag value is a positional. `agent()` records `{label, model, effort,
  prompt, schema}` and answers a TG line from the row's table, keys `drive:<phase>:resume-only`,
  `drive:<phase>:checker`, `plan`, `adopt`; defaults: resume-only → a miss (`ok` false, `skipped` false, exit 0);
  checker → pass; plan → `{ok: true, exit: 0, phase: "plan", branch: "feature", head: <40 hex>, child_slug: "acme-1",
  claims_model: null}`; adopt → `{ok: true, exit: 0, phase: "adopt", adopted: true}`; each plus `process_exit` =
  `exit`. A drive answer has the driver's keys, with `slug`, `stage` = the phase and `mode` from the command. GP lines
  (Spec-box phases) are answered as today's harness answers them. `workflow(name, args)` records the call and returns
  the row's child result (default `{}`) or throws the row's message. Output: `{threw, threw_name, returned, calls,
  phases, logs}`, `phases` the `phase()` titles in order (`returned.phases` holds the entries instead).
- **C-stub** runs a temp copy of `truth-loop.workflow.js` the same way. `agent()` answers by label (`claims`, `tests`,
  `claims-check`, `claims-check-final`, `claims-check-spec`, `review`, `claims-recheck`, `equivalents-judge`,
  `handoff`) from the row, a `claims-recheck` or `equivalents-judge` answer chosen by `opts.model` (null: that model
  answers nothing); and by content: a **writer prompt** (a TG line with subcommand `facts`) answers R-TRUTH-06's echo
  computed from its J by Derive (or the row's override) plus `sha256` = the row's digest for that write; a **commit
  prompt** (holds `docs: review facts for <slug>`) answers with every string field whose name holds `sha` set to that
  digest; a **base-read prompt** (holds `git show <args.base>:<facts_path>`) answers the row's base facts (text in
  string fields, the object in object fields; absent → empty text). Any other prompt: its schema filled as today.
- A throw counts only when deliberate: `threw_name` is none of ParseError, Unsettled, TypeError, ReferenceError,
  SyntaxError, RangeError.

### 0.4 Evidence floor for every test
- TG and GP rows: E1 + E3 from a separate process (`python3 -I`, 300 s), plus E4 where a claim names a store: LOG in
  another process and the bytes of `.truth/ledger.jsonl`; git state by `git` subprocesses; files by the test's own
  reads. Workflow and child rows: E3, the stub record (prompts are a script's only way out).
- Oracle (R17): this doc, the spec and the bytes the test wrote (digests, ids, commit ids read before the run); never
  TG's, GP's or a workflow's output. The pinned claims_check and write_handoff may build expected maps and handoffs.
- One run per case, a fresh temp folder per case; a timeout is red, never retried (R13); node or git absent is red,
  never a skip (R1). Keys a claim names compare whole; a defaulted read (`.get(k, default)`) never stands in (T2).
- Red today: every test pairs any half that holds today with a half that needs the build.
- Mutation proof (R18), on scratch copies of the built files: null-target (the subcommand prints `{"ok": true,
  "exit": 0, "phase": <sub>}`, exit 0), null-oracle (a wrong expected value) and each fault a tautology note names
  must turn the named rows red; a survivor keeps its claim UNKNOWN. Workflow faults may be planted in a sample
  written from the spec text (house pattern `WF_SAMPLE_R9`).

---

## 1 · Claims

Each claim: predicate, scope, minimum evidence, rows (B_f: setup and required result; any other result is the
violation), B_o where a live case exists, tautology notes; every row is red today unless a **Today** line says
otherwise. Cross-cutting asks: backward compatibility C-TRUTH-21, -34, -35, -36; bad input rejected, never dropped
C-TRUTH-01, -02, -11, -20, -22, -26; idempotency 10e, 18g, 24f; merge-safety C-TRUTH-12, -26; audit trail 13g,
C-TRUTH-17, -29; isolation by slug and branch C-TRUTH-24, -25; metric honesty (an empty set never reads clean) 07e,
09b, 14h.

#### C-TRUTH-01 · One JSON answer, exit 0/1/2, sibling tools found from the real path

Covers: R-TRUTH-01

**Predicate.** Every TG run outside `drive`: an answer exists; `phase` = the subcommand; `ok` = (`exit` = 0); the
process exit = `exit` ∈ {0, 1, 2}; exit 2 ⇔ `error` matches `^[a-z][a-z_]*: `. A missing or unknown flag, a flag
without its value, one the subcommand does not take, `--input` without a flag IL(p) needs, or any `--model` → exit 2,
`usage:`; a `--root` that is no absolute existing folder → exit 2. TG finds `claims_check.py` and `check_handoff.py`
at `../../truth-telling/scripts` and `../../execute/scripts` from its own real path, whatever the cwd; exit 2
`tool_missing` when the one it runs is absent. **Scope** all nine subcommands. **Evidence** E1 + E3.
**Rows.** 01a `claim`, no flags; 01b `test --root R --input x`, no `--map` (both spec lines); each checker with
`--input` and no `--spec` (twins: test, review, handoff without `--input` exit 0 on G); 01c `claim … --bogus 1`; 01d
`claim … --map M`; 01e `review … --model x`; `drive claim … --model x` (`phase: "drive"`); 01f `frob --root R` (exit
2, `usage:`, `phase` free) and no argument at all (one answer, token free); 01g `--root rel/path` (exit 2, any
token); 01h G, TG called through a symlink in another folder, cwd a third folder → `claim` exit 0; 01i a layout copy
without `claims_check.py` → `claim` and `test` exit 2 `tool_missing`; without `check_handoff.py` → `handoff` exit 2
`tool_missing`; 01j `claim … --id-pattern`, `claim … --input`, no value (exit 2, `usage:`); 01k `--root` an absolute
path naming no folder, or a file, on every subcommand but `drive` (`adopt --allow-missing` too: the switch softens a
missing branch, never the root) → exit 2, any token, no traceback; 01l the valid line of each non-drive subcommand
(01c's twins, exit 0) with one flag its spec signature leaves unbracketed dropped → exit 2, `usage:`: `--root` on all
eight; `--spec` or `--claims` (claim); `--claims`, `--map` or `--test-command` (test); `--facts`, `--claims` or `--map`
(review); `--handoff`, `--facts`, `--map`, `--claims` or `--test-command` (handoff); `--facts`, `--slug`, `--claims`,
`--map` or `--facts-json` (facts); `--slug`, `--spec` or `--claims` (plan); `--branch` (adopt).
**Tautology.** An exit-only check passes today (`python3` exits 2 for a missing script), so each row needs the answer
and its prefix; 01h kills cwd-relative paths; twins (the line made valid exits 0) kill a script that refuses all.

#### C-TRUTH-02 · `inputs` prints the script's list, or one of three refusals

Covers: R-TRUTH-02

**Predicate.** `inputs <p>` with the flags IL(p) needs prints `{ok: true, exit: 0, phase: "inputs", for: p, inputs:
IL(p)}`, compared element by element. Exit 2, `error` starting `inputs_missing: <path>` for an absent named file (a
map-named test file too); `map_invalid:` for a map that is no JSON object, has no `claims` object, or names a path
outside R (absolute or with `..`) or a present non-regular file; `inputs_outside: <name>` when a listed name's real
path lies outside R. **Scope** `inputs`, each phase. **Evidence** E1 + E3.
**Rows.** 02a G, each p → IL(p) (6 names for test, 7 review, 8 handoff); 02b G+`fixtures/known-bad/.keep` and
`fixtures/known-bad/sub/C-ACME-01.extra.json` → both in IL(test); 02c G+fixtures `Zed.json`, `apple.json` → `Zed`
before `apple`; 02d `--fixtures docs/specs` → each name once; 02e G minus `tests/test_acme.py` → `inputs_missing:
tests/test_acme.py` for test, review, handoff; claim exits 0; 02f a map `[]`, `{"claims": []}`, `not json`, or a
`tests` entry `../x/test_a.py`, `/abs/test_a.py` or a folder → each `map_invalid:`; 02g `tests/test_acme.py`, the spec
or a fixture a link to a file outside R → `inputs_outside:`; 02h facts absent → `inputs_missing:` for review and
handoff, not test; 02i the spec, claims doc, map or handoff file absent → `inputs_missing:` naming it; 02j `inputs <p>` called with one
flag IL(p) needs dropped from 02a's line (claim: `--spec` or `--claims`; test: those and `--map`; review: those and
`--facts`; handoff: those and `--handoff`) → exit 2, `usage:` (C-TRUTH-01: a missing flag), never a shortened list at
exit 0.
**B_o.** The live plugin repo, read-only: `inputs test` for this slug lists no name twice, each a regular file inside.
**Tautology.** 02a compares the ordered list (a subset or set compare fails); 02c fixes the sort key, 02d dedupe.

#### C-TRUTH-03 · A checker given `--input` re-expands its list first and refuses any other

Covers: R-TRUTH-02

**Predicate.** A checker p given `--input` computes IL(p) (with C-TRUTH-02's refusals) before any other read or
check and compares it with the given names as sets: a difference → exit 2 `inputs_differ: <path>` (a path of the
symmetric difference), no `findings` key, no claims_check, check_handoff or pytest run; the same set in any order,
with repeats → no `inputs_differ`. Without `--input` nothing is compared. **Scope** the four checkers with `--input`;
GP rows over them. **Evidence** E1 + E3; E4 for 03g.
**Rows.** 03a G, each checker with its IL(p) minus one name (test: `tests/test_acme.py`) → `inputs_differ:` naming it;
a layout copy whose tool logs each run: no claims_check run (claim, test), none of check_handoff (handoff), the full
list fills the log; 03b IL(test) plus `README.md` → `inputs_differ: README.md`; 03c reversed, one name twice → exit
0; 03d G+one Covers line deleted, claim with IL(claim) minus the spec → `inputs_differ`, not exit 1; 03e G+
`tests/test_acme.py` writing `<T>/sentinel` at import (T outside R): test and handoff with IL minus one fixture → no
sentinel; the full list → sentinel; 03f G minus facts: review with `--input` → `inputs_missing:`, never
`facts_missing`; without → exit 1 `facts_missing`; 03g spec line: GP checker mode, stage `test`, both `--input` lists
IL(test) minus the test file → GP exit 1, one new row, `status` fail, `report` holding `inputs_differ`; 03h G+facts
file `{}`: review with IL(review) minus the spec → `inputs_differ` naming the spec, never `facts_invalid`; the full
list → exit 1 `facts_invalid`.
**Tautology.** 03e watches an outside side effect the full list proves can appear (null-target).

#### C-TRUTH-04 · Checkers write nothing in the tree, and their scratch folders die with them

Covers: R-TRUTH-01, R-TRUTH-05

**Predicate.** Every run of claim, test, review, handoff, inputs and plan, whatever its exit, leaves R's snapshot
outside `.git/` (path, type, bytes, link target), `git status --porcelain --untracked-files=all --ignored`, HEAD and
`git for-each-ref` as they were; with `TMPDIR` a fresh empty folder T and tests that use no `tmp_path`, T is empty
once the process exits, and the folder those tests run in (the scratch copy of R-TRUTH-05 step 2, "under the system
temp folder") lies under T and no longer exists once the process exits: the system temp folder is the folder
`TMPDIR` names, so a copy made under a fixed folder elsewhere (`/var/tmp`, a cache folder), removed or not, breaks it.
The same holds for the empty `--tests` folder claim hands `claims_check` (R-TRUTH-03): it lies under T (compared by
real path) and no longer exists once the process exits.
**Scope** those six subcommands. **Evidence** E4 (the test's snapshots).
**Rows.** 04a G, each subcommand at exit 0; 04b G+a passing fixture (test exit 1); 04c `--test-command "node x"` (exit
2); 04d G+tests writing `<rootdir>/written.txt` and `<rootdir>/.truth/x` → neither in R, T empty after test and
handoff; 04e G+ignored `build/out.txt` and untracked `notes/new.txt` → both unchanged; 04f exit 1: claim with a Covers
line gone, review with the facts file gone, handoff with one fixture byte changed; 04g exit 2 after a tool ran: claims
doc absent (claim), `claims_check` printing nothing (claim, test), `check_handoff` printing nothing (handoff); 04h
`inputs_differ` for each checker; 04i plan on a modified tracked file → `tree_not_clean`; 04j `inputs_missing` and
`map_invalid` from `inputs`; 04k `--bogus 1` on each of the six (exit 2, `usage:`); 04l G minus `.git` (no repo, and
none made) → test, handoff exit 2 `not_a_repo`, T empty; 04m G + tests that write, at import, the folder above their
own `tests/` (the scratch copy they sit in) to a sentinel outside R and T → test and handoff: every path written lies
under T (compared by real path) and no longer exists once TG exits; 04n a layout copy whose `claims_check.py` logs
its argv (as 03a's recording copy does) and then runs the real tool → claim, exit 0 on G and exit 1 with a `Covers:`
line gone: every `--tests` folder it was handed lies under T (compared by real path) and no longer exists once TG
exits.
**Tautology.** 04d is the null-target: only a run in R puts `written.txt` there. 04m: tests that never ran write no path
(a recorded path set that is empty reads red), and tests run in R itself (not a copy) write R, a path outside T.
04n: a recording tool that was never reached logs no `--tests` folder (an empty record reads red), and an empty T alone proves nothing, since a folder made elsewhere
leaves T empty.

#### C-TRUTH-05 · Claim gate: the four spec findings and spec drift decide, nothing else

Covers: R-TRUTH-03

**Predicate.** `claim --root R --spec S --claims C [--id-pattern RX]` exits 0 iff `uncovered_requirements`,
`unknown_covers`, `claims_without_covers` and `unpinned_spec` are empty and no `source_drift` entry, joined to the
claims doc's folder, names the spec; else exit 1. At exit 0 and at exit 1 stdout holds `ok`, `exit`, `phase` and a
`findings` object that holds those four keys, each as `claims_check.py --root R --claims <abs C> --tests <empty
folder> --no-fixtures --spec <abs S> [--id-pattern RX]` prints it (run by the test; all four empty at exit 0), plus
`spec_drift` (the matching entries) when non-empty, and no other key. Each of the five findings (the four keys and
spec drift) decides alone: one of them non-empty with the other four empty still exits 1. Orphans, duplicate ids,
malformed pins and other pins' drift never fail it. claims_check exit 2, output that is not one JSON object, or `findings` lacking one of the four keys → exit 2
`claims_check_failed:`. **Scope** `claim`. **Evidence** E1 + E3.
**Rows.** 05a G → 0, `findings` the four keys, all empty; 05b C-ACME-01's Covers line deleted → 1,
`uncovered_requirements` = [R-ACME-01] (spec line); 05c the claims doc in `docs/specs/sub/` pinning `../acme-spec.md`,
then the spec edited → 1 with `spec_drift` (the four keys empty); 05d a drifted pin to `../design.md`, a drifted pin to
`../other/acme-spec.md` (another file named like the spec), a malformed pin and a duplicate claim header → 0; 05e
`Covers: R-ACME-01, R-ACME-9` → `unknown_covers` holds `R-ACME-9`; 05f ids `X-ACME-01`, `X-ACME-02`, `--id-pattern
'X-ACME-[0-9]+'` → 0 (without it no claim counts → 1); 05g a spec with no requirement id; a binary spec → exit 2
`claims_check_failed:`; 05h a layout copy whose `claims_check.py` prints `oops` (exit 0 or 1), a list, or an object
whose `findings` lack one of the four keys → the same; 05i G's pin line deleted → 1, `unpinned_spec` = [C], the other
four empty; 05j C-ACME-02 covering `R-ACME-01` instead of `R-ACME-02` → 1, `uncovered_requirements` = [R-ACME-02], the
other four empty; 05k C-ACME-01 covering both requirements and C-ACME-02's Covers line deleted → 1,
`claims_without_covers` = {C-ACME-02: no_covers_line}, the other four empty; 05l a layout copy whose `claims_check.py`
prints `{}` (exit 0), or prints an object whose `findings` holds a list, a string or null, never an object → exit 2
`claims_check_failed:` (an absent or non-object `findings` lacks the four keys).
**B_o.** This doc and the truth-phases spec, read-only → 0; a scratch copy missing one Covers line → 1 naming its id.
**Tautology.** Expected findings come from the pinned tool run by the test; 05d proves other findings are ignored,
05f that the pattern reaches the tool. 05b sets two keys at once, so a gate that decides by one of them still reads 1
there; 05c, 05e and 05i-05k each set one key alone, so a key the gate prints but leaves out of its decision fails
exactly one row. 05a pins the exit-0 shape: a gate that prints no `findings` at exit 0 fails it.

#### C-TRUTH-06 · Test gate part one: eight claims_check findings and a stale map

Covers: R-TRUTH-04

**Predicate.** `test` reads the map (C-TRUTH-02's refusals) and makes ONE claims_check run: `--root R`, `--claims <abs
C>`, a `--tests <abs file>` per map-named test file in sorted order, `--fixtures <abs F>`, `[--id-pattern RX]`,
`--map-out <scratch>/map.json` with the scratch folder under T (the fresh `TMPDIR` the test gives TG), and no other flag
(no `--spec`). Each non-empty one of `orphan_claims`, `orphan_tests`, `unknown_ids`, `missing_known_bad`,
`duplicate_ids`, `malformed_ids`, `source_drift`, `malformed_pins` is a finding equal to what that run prints;
`map_stale` iff the regenerated map differs from the committed one as parsed JSON; claims_check exit 2 → exit 2
`claims_check_failed:`. Part two (C-TRUTH-07 to -09) runs whatever part one found; exit 0 iff neither part has a
finding. **Scope** `test`, part one. **Evidence** E1 + E3, and for 06m the log of a spy claims_check.
**Rows.** 06a G → 0; 06b every spelling of C-ACME-01 removed from the test file → `orphan_claims` = [C-ACME-01]
(spec line); 06c one `tests` list of the committed map edited, `hash` kept → `map_stale`; 06d the map re-indented, same
JSON → no `map_stale`; 06e G minus `C-ACME-02.json`, map rebuilt → `missing_known_bad` = [C-ACME-02], `counts` and both
id lists still present; 06f G+`fixtures/known-bad/C-ACME-07.json` → `unknown_ids` holds C-ACME-07, and the same edit
with the map rebuilt → `unknown_ids` alone, no `map_stale`; 06g the spec edited → `source_drift`, and with the map
rebuilt → `source_drift` alone; 06h G minus the claims doc, no `--input` → exit 2 `claims_check_failed:`; 06i
G+`tests/test_extra.py`, which cited C-ACME-01 when the map was built and cites nothing now → `orphan_tests` =
[tests/test_extra.py] and `map_stale`; 06j a second `#### C-ACME-02` header, map rebuilt → `duplicate_ids` alone; 06k a
`# C-ACME-XX` comment in the test file, map rebuilt → `malformed_ids` alone; 06l a second pin line whose digest is no
sha256, map rebuilt → `malformed_pins` alone; 06m `tests/test_beta.py` (cites C-ACME-02) and `tests/test_zeta.py` (cites
C-ACME-01) mapped beside `test_acme.py`, a layout copy whose claims_check logs its argv and then runs the real one →
one run, `--tests` the three files sorted, a `--map-out` file under T, no flag beyond the list above, exit 0, `counts`
over the three files.
**Tautology.** 06d proves a parsed compare, 06c that `hash` alone is not trusted, 06e that part one never hides part
two. An edit made after the map was built also changes what a fresh run reports, so 06b, 06c, 06f, 06g and 06i read
stale; the rows that rebuild the map after the edit (06e, 06f and 06g again, 06j-06l) leave `map_stale` false, so only
the finding itself can fail the row: a gate that prints a key but leaves it out of its exit decision, or never copies
it, passes the first rows and fails exactly its own there. `orphan_claims` (part two's `unattributed_claims` also fails
in 06b) and `orphan_tests` (`map_stale` always comes with it, 06i) cannot stand alone, so their rows pin that the key is
printed as claims_check prints it. claims_check prints the same whatever order or number of runs it gets, so only 06m's
spy sees them; the union of the map's per-claim lists in claim order (acme, zeta, beta) is not the sorted list.

#### C-TRUTH-07 · Runner rule, the exact pytest calls, measured ids, a report the cap cannot cut

Covers: R-TRUTH-05

**Predicate.** (a) `shlex.split(cmd, comments=True)`; words starting `--basetemp`, every `--quiet` and every word
matching `-q+` drop; the rest must start `pytest` | `py.test` | (`python` | `python3` | `python3.N`), then
interpreter flags other than `-c`, then `-m pytest`; else exit 2 `unsupported_runner: <the first word breaking the
rule>`. The runner words are exactly those five forms, N digits only (spec: "N digits"): `python2`, `pythonw`,
`python3-intel64` and `python3.11.2` (N = `11.2`, no digits alone) each break the rule at the first word. (b) In the
copy: collect = the kept words + `--rootdir <copy root> --collect-only -q -p no:cacheprovider` with
`PYTHONDONTWRITEBYTECODE=1`; run = the kept words + `--rootdir <copy root> --tb=no -rfE -q -p no:cacheprovider`;
cwd = `--rootdir` = the copy root ≠ R. (c) ids = collect's stdout lines matching `^\S+::\S`, in order, unique;
collect exit ≠ 0 → `collect_failed`; no id → `no_tests_collected`; failing = each collected id f such that a run line
starting `FAILED ` or `ERROR ` continues with f alone or with `f - ` (the longest such f); run exit ∉ {0, 1} →
`run_failed`. (d) `findings` and `counts` {collected, failing} precede any key holding a list of test ids; a list of
over 50 ids holds its first 50, then `…[+K]`, K the number cut. **Scope** the test command as `test` and `handoff`
run it. **Evidence** E1 + E3, the shim log.
**Rows.** 07a `node x.js` → `unsupported_runner: node`; `python3 -c pass` → `-c`; `python3 -m unittest` →
`unittest`; `python3 tests/test_acme.py` → `tests/test_acme.py`; `bash -c pytest` → `bash`; `python2 -m pytest -q
tests/test_acme.py` → `python2`; `pythonw …` → `pythonw`; `python3-intel64 …` → `python3-intel64`; `python3.11.2 …` →
`python3.11.2` (each with the same `-m pytest -q tests/test_acme.py` tail, so only the first word is wrong); 07b
`pytest -q -qq --quiet --basetemp=/x tests/test_acme.py # note` with the pytest shim → two log lines, argv exactly
`[tests/test_acme.py, --rootdir, C, --collect-only, -q, -p, no:cacheprovider]` and `[tests/test_acme.py, --rootdir,
C, --tb=no, -rfE, -q, -p, no:cacheprovider]`, C = the logged cwd ≠ R, `PYTHONDONTWRITEBYTECODE` `1` on the first;
07c `…::test_x` passing, `…::test_x_long` failing → failing = [`…::test_x_long`]; 07d a module with a syntax error →
`collect_failed`; 07e a test file with no test → `no_tests_collected`, exit 1; 07f a conftest raising
KeyboardInterrupt in `pytest_runtest_setup` → `run_failed`; 07g 120 failing parametrized ids → the failing list holds
51 items, the last `…[+70]`; `counts.failing` = 120; 07h `…::test_p[a]` passing and `…::test_p[a] - [b]` failing (a
parametrize id that holds ` - `; pytest prints `FAILED …::test_p[a] - [b] - assert 0`, which both ids continue) →
failing = [`…::test_p[a] - [b]`] (the longest); 07i a conftest whose `pytest_sessionfinish` sets the exit status to 3
only under `--collect-only` (both ids still print, both tests still fail, the run exits 1) → `collect_failed` alone,
exit 1, `counts` 2 and 2, both ids collected and failing; 07j the same hook with the status set only outside
`--collect-only` (the collect is clean, both `FAILED` lines still print, the run exits 3) → `run_failed` alone, exit 1,
the same counts and lists. 07i and 07j run as `test` and as `handoff` with `--test-command` G's own command: the same
single finding, and no `ids_differ`, since the measured sets still equal the handoff's. Every 07a row runs as `handoff`
too (G's handoff, `--test-command` the row's command): a refused command stays exit 2 with the same word, whatever
else the handoff holds (it beats `test_command_mismatch`); a command the rule accepts (`py.test -q`, `python -m
pytest -q`, `python3.N -m pytest -q`, `python3 -B -u -m pytest -q`, each on `tests/test_acme.py`) is measured, its
ids and failing set equal G's, and `test_command_mismatch` (the command differs from G's) stands as the only finding,
exit 1, no `ids_differ`. 07b runs as `handoff` too: the same two calls. 07k `python3 -cpass -m pytest -q tests/test_acme.py`, `python3 -Bc pass
-m pytest -q …` and `python3 -qc pass -m pytest -q …` (Python reads a `-c` inside a bundled flag word as `-c`, and a `-c`
program can print made-up ids and FAILED lines) → `unsupported_runner:` naming that word (`-cpass`, `-Bc`, `-qc`); 07l
`python3 -Wonce -m pytest -q tests/test_acme.py`, `-Xtracemalloc`, `-W once` and `-X dev`, each before `-m pytest` (a
`-W` or `-X` value holds no `-c`) → the rule accepts them, so G reads as in 06a; 07m `python3 - -m pytest -q …` →
`unsupported_runner: -` and `python3 -- -m pytest -q …` → `--` (neither word is an interpreter flag); 07n
`…::test_x` passing and `…::test_x_long` erroring in its fixture (`ERROR …::test_x_long - RuntimeError: boom`) →
failing = [`…::test_x_long`]; 07o `…::test_L` passing and `…::test_L_b` erroring, an id so long that pytest prints the
line as a bare `ERROR …::test_L_b` with no ` - ` → failing = [`…::test_L_b`]; 07p `…::test_p[a]` passing and
`…::test_p[a] - [b]` erroring in its fixture (`ERROR …::test_p[a] - [b] - RuntimeError: boom`) → failing =
[`…::test_p[a] - [b]`]. 07k to 07m run as `handoff` too (the same word, exit 2; 07l: `test_command_mismatch` the only
finding); 07q `python3 -Bm pytest t.py` and `python3 -mpytest t.py` → the runner rule passes (no `unsupported_runner`;
the gate goes on to measure), as `test` and as `handoff` (§4 item 11(a); the `c` bundles of 07k stay refused).
**Tautology.** The four `python` look-alikes of 07a kill a runner test of the prefix `python` alone (`python.*`): the
word runs as an interpreter, or crashes the gate, in place of the refusal. 07e: zero ids never read clean (T2); 07c
kills a bare-prefix match (every id a line starts with, or the shortest of them); 07h a shortest match among the ids a
line continues with, and a cut at the first ` - `; 07b a run in R. 07d, 07e and 07f each stand beside a second finding that fails the row (a syntax error leaves no id, an empty file
leaves every claim unattributed, an interrupted run leaves no failing id), and `no_tests_collected` cannot stand alone
for a map that holds a claim (no id cites it, so it reads `unattributed_claims`): 07e pins that finding and exit 1,
never its sole vote. 07i and 07j make `collect_failed` and `run_failed` each decide the exit alone, and kill a run
skipped after a failed collect, ids dropped after a failed collect, and `FAILED` lines dropped after a run exit outside
{0, 1}. A handoff that keeps its own copy of the rule (a `-c` let through, the whole command named in place of the
first word, a runner the rule accepts refused, a word that merely starts `python` accepted, the quiet words kept)
reads clean on every `test` row, so each 07a row and 07b run as `handoff` too.

#### C-TRUTH-08 · The scratch copy is the working tree as git sees it, and nothing else

Covers: R-TRUTH-05

**Predicate.** The copy holds, at their paths, every tracked file the working tree has (its working-tree bytes, even
when an ignore rule matches its path) and every untracked file git does not ignore; a link only when it resolves
inside R; never `.git`, `.truth`, an ignored file (an untracked file an ignore rule matches) or a tracked file the
working tree lacks (deleted, the deletion not staged). A name keeps every character (a space, a non-ASCII letter). R
that is no git work tree → exit 2 `not_a_repo`. Read through **probe tests** the checker itself runs, each passing in
a correct copy and failing otherwise, so `failing` names the faults. **Scope** the copy `test` and `handoff` make.
**Evidence** E3 (`failing`), E4 (R's snapshot).
**Rows.** G+`tests/test_probe.py` (map rebuilt, each probe citing C-ACME-01 by docstring, command `python3 -m pytest
-q tests`): 08a no `.git` under the rootdir; 08b no `.truth`; 08c the ignored `build/out.txt` (present in R) absent;
08d the untracked `notes/new.txt` present with R's bytes; 08e an uncommitted edit of the spec present; 08f
`docs/in.md`, a link inside R, present; `docs/out.md`, a link outside R, absent; 08g the rootdir ≠ R and under
TMPDIR; 08i `docs/gone.md`, tracked and deleted from the working tree (unstaged), absent, and the answer still one
JSON object; 08j `build/keep.txt`, tracked though `build/` is ignored, present with R's bytes; 08k the tracked
`docs/café notes.md` and the untracked `notes/naïve idea.txt` (a space and a non-ASCII letter, names `git ls-files`
prints quoted unless read with `-z`) present with R's bytes. Required: no probe in `failing`. 08h R without `.git` →
exit 2 `not_a_repo`.
**Tautology.** A copy from `git ls-files` alone, from `HEAD`, with `.truth` or ignored files, or a run in R each
fails a probe; so does a copy that drops a tracked file an ignore rule matches, puts a deleted file back, or loses a
name git prints quoted, and a copy that stops on the deleted file gives no answer. A fault no probe catches is a
survivor.

#### C-TRUTH-09 · Red per claim, from measured ids that cite it by name or `@claim` tag

Covers: R-TRUTH-05

**Predicate.** With `after(f)` = the id after its first `::`: `cites(f, c)` ⇔ `re.search("(?<![A-Za-z0-9])" + c
with each "-" as "[-_]" + "(?![A-Za-z0-9])", after(f), re.I)`, or the docstring of the function f names (parsed from
the file in the copy; methods included; parameters stripped) holds `@claim <c>` with no letter or digit right after.
red(c) ⇔ some failing f cites c and f's file ∈ the map's `tests` of c. `unattributed_claims` = map claims no
collected id cites (a failing finding); `no_red_test` = the other map claims that are not red;
`unmapped_test_files` = files of collected ids outside every claim's `tests` (a failing finding too: R-TRUTH-04's
exit is 0 only when both parts are clean, so each of the three keys alone gives exit 1). No id comes from an agent, the
handoff or the ledger. **Scope** `test`, part two. **Evidence** E1 + E3.
**Rows.** 09a G+C-ACME-02's test replaced by a passing `test_C_ACME_02_holds` (one file mapped to both claims; G's
handoff still lists the old failing set) → `no_red_test` = [C-ACME-02] alone; 09b claims `C-ACME-1` (cited only in a
comment) and `C-ACME-10`, pattern `C-ACME-[0-9]+`, only `test_C_ACME_10_red` failing → C-ACME-10 red, exit 1 with
`unattributed_claims` = [C-ACME-1], its only fault (spec line); 09c failing `test_c_acme_01_lower` → C-ACME-01 red;
failing `test_p[C-ACME-02]` → C-ACME-02 red; 09d failing `def test_alpha(): """@claim C-ACME-02"""` → red; 09e
C-ACME-02's test made passing plus a failing `tests/test_other.py::test_C_ACME_02_x` outside the map (command
`python3 -m pytest -q tests`) → C-ACME-02 in `no_red_test`, `unmapped_test_files` = [tests/test_other.py]; 09f spec
line: C-ACME-01's fixture set to `{"verdict": "pass"}` → `no_red_test` = [C-ACME-01], `git status --porcelain`
unchanged; 09g G plus a passing `tests/test_extra.py` outside the map (command `python3 -m pytest -q tests`): both
claims red, so `unmapped_test_files` = [tests/test_extra.py] is the only finding and the exit is 1.
**Tautology.** 09a kills red by file and a stored list; 09b a substring match and a silently skipped claim; 09g a gate
that prints `unmapped_test_files` and still exits 0 (09a, 09b and 09g each let one key decide alone).

#### C-TRUTH-10 · The facts writer writes Derive(J), canonically, and echoes it

Covers: R-TRUTH-06

**Predicate.** `facts --root R --facts P --slug S --claims C --map M --facts-json J [--base B]` with a valid J exits
0, writes at R/P exactly the canonical bytes of Derive(J) (`slug` = `--slug`; `bound` read from the disk at write
time), replaces P as a whole (R-TRUTH-06 "leaves no reader a partial file": a reader that opened P before the run
reads the old complete file after it, never the new bytes, an empty file or half of either), leaves no other new
file in P's folder, and prints `{ok: true, exit: 0, phase: "facts", path: P, models, contradicts, invented,
toothless, survivors}`, `models` = J's and the four lists = the file's. **Order and repeats (pinned, second judge):**
`contradicts`, `invented` and `toothless` hold one `claim` per entry with that flag, in J's entry order, so a claim
named by two such entries stands twice (never sorted, never de-duplicated); `survivors` holds J's survivors in J's
order; the echo's four lists equal the file's, same order. R-TRUTH-06 says the writer derives the lists and echoes
them "so the child can compare them with its own", and a child compares in sequence: a writer that sorts or drops a
repeat hands the child a list that differs from its own and throws `facts: ` on a clean run. Section 0.1's "lists
compare as sets" stays the compare of every other row; row 10j alone reads these four lists as sequences.
**Scope** `facts` with a valid J.
**Evidence** E3 + E4 (the file, read by the test).
**Rows.** 10a G, `--base` G's HEAD, J0 = models {model-c, model-t, model-r, model-k, model-j}; independence_ok true;
recheck {changed true, entries [SUPPORTED C-ACME-01 true; CONTRADICTS `C-ACME-09 e15` false; INVENTED C-ACME-02
true]}; equivalents {checked 3, survivors [M7: input I7, breaks B7, kill_row K7], equivalent [M2]} → `recheck`
{changed true, entries 3, contradicts [C-ACME-09 e15], invented [C-ACME-02], toothless [C-ACME-09 e15]},
`equivalents` {checked 3, survivors [M7], judged {M2, M7}, details {M7: {I7, B7, K7}}}, `bound` = the test's
digests; 10b G+`C-ACME-01.extra.json` → `bound.fixtures` keys = the map's non-null `known_bad` values only; 10c the
test file edited before the write → `bound.tests` holds its new digest; 10d `equivalents` and `models.equivalents`
null → `equivalents` null; 10e 10a twice → identical bytes; 10f `independence_ok` false in J → false in the file; 10g
10a with a handle on P opened before the run → that handle still reads G's old bytes whole after the run (a build
that truncates or rewrites P in place shows the new, an empty or a half file through it) and a fresh open reads
Derive(J); 10h the claims doc and the map's `C-ACME-01` fixture edited on disk before the write (map not rebuilt) →
`bound.claims` and that fixture's `bound.fixtures` entry hold the edited bytes' digests, not the committed ones; 10i
J1 = models alpha-c, alpha-t, alpha-r, alpha-k, alpha-j; independence_ok false; recheck {changed false, entries
[CONTRADICTS C-ACME-03 true; CONTRADICTS C-ACME-04 false; INVENTED C-ACME-05 false; INVENTED C-ACME-06 true;
SUPPORTED C-ACME-07 false; SUPPORTED C-ACME-08 true; CONTRADICTS C-ACME-07 true]}; equivalents {checked 11,
survivors [S1, S2, S3, three different detail sets], equivalent [E1, E2]}, with `--slug beta` over G's earlier file
(slug `acme`) → slug `beta`; `recheck` {changed false, entries 7, contradicts [C-ACME-03, C-ACME-04, C-ACME-07],
invented [C-ACME-05, C-ACME-06], toothless [C-ACME-04, C-ACME-05, C-ACME-07]}; `equivalents` {checked 11, survivors
[S1, S2, S3], judged {E1, E2, S1, S2, S3}, details of the three}; the models, the flag and the counts differ from
G's file; 10j J2 = J0's models, independence_ok true, recheck {changed true, entries [CONTRADICTS C-ACME-08 false;
INVENTED C-ACME-06 true; INVENTED C-ACME-05 true; CONTRADICTS C-ACME-02 false; INVENTED C-ACME-06 false; CONTRADICTS
C-ACME-08 false]}, equivalents {checked 5, survivors [M9, M3, each with input, breaks and kill_row], equivalent [M5]},
`--base` G's HEAD → in the file and in the echo `contradicts` reads [C-ACME-08, C-ACME-02, C-ACME-08], `invented`
[C-ACME-06, C-ACME-05, C-ACME-06], `toothless` [C-ACME-08, C-ACME-02, C-ACME-06, C-ACME-08], `survivors` [M9, M3],
each read as a sequence.
**Tautology.** Expected objects come from Derive applied by the test, never from the echo; 10e is idempotency. 10a's J
is small and symmetric (3 entries, one survivor, one equivalent, flags and models equal to G's file's), so a writer that
hard-codes a count, a flag, a slug or a name, or copies one from the earlier file, passes it; 10i gives every field
Derive reads a value 10a never gives and checks its expected object against the values above first. 10g's held handle
is the proxy for "no reader sees a partial file": it reads red on an in-place rewrite and green on a replace by rename
(a delete-then-create also reads green, the reading R-TRUTH-06 allows). 10h edits two bound files after G was built, so
a digest taken from HEAD or from `--base` differs from the one on disk. 10j gives each of the four lists an entry order
that stands out of sorted order, and three of them a repeat, and checks its expected lists against the values above
first, so a sort or a de-duplication on any one list, in the file or in the echo, reads red (a set compare cannot tell
those builds from the reference, which is why 10j alone reads sequences).

#### C-TRUTH-11 · A bad J is refused, and no file or partial file results

Covers: R-TRUTH-06

**Predicate.** Every J that is not valid → exit 2 `facts_invalid:`; the file at P is byte for byte what it was
(absent stays absent); no new file in P's folder. No `--facts-json` → `usage:`. Each of these answers prints `ok`
false, `phase` "facts" and an `error` that starts with its token (C-TRUTH-01 gives every exit 2 answer this shape,
but its rows never reach a facts refusal). **Scope** `facts` with a bad J. **Evidence** E1 + E3 + E4.
**Rows** (each on G with P absent, then with G's facts at P): 11a a `verdict` `MAYBE` (spec line); 11b
`models.tests` = `" "`; 11c `models.review` = `"a\nb"`; = `"a\u2028b"`; 11d `models.equivalents` set with
`equivalents` null, and the reverse; 11e `entries` an object; an entry without `test_can_say_no`; `test_can_say_no` =
`"false"`; 11f `changed` = `"yes"`; `checked` = `"3"`; 11g a survivor without `kill_row`; an `equivalent` entry
without `mutant`; 11h `models` without `recheck`; 11i J = `[]`; J = `{`; 11j a sweep of the valid J of 10a (the
fixture's `slot_groups`): every key and every list element is a slot (the root, `models` and its five names,
`independence_ok`, `recheck`, `changed`, `entries` with each of its three entries and their `claim`, `verdict`,
`test_can_say_no`, `equivalents`, `checked`, `survivors` with its entry's four strings, `equivalent` with its
entry's `mutant`), and each slot in turn takes every value its kind does not allow: an object or list slot any other
type; a string slot any non-string; a model name also `""`, `" "`, a tab, NBSP, U+3000, and each of the ten
line separators (`\n \r \v \f \x1c \x1d \x1e \x85` U+2028 U+2029) inside it or a newline before or after it; a bool
`0`, `1`, `"true"`; `checked` `true`, `3.0`, `3.5`, `"3"`; a verdict `supported`, `" SUPPORTED"`, `"SUPPORTED\n"`,
`["SUPPORTED"]`; and each key absent (`models.equivalents` and `equivalents` too).
**Tautology.** Each row asserts the token and the file bytes, so an exit 2 after a write still reads red. 11a to 11i
sample about a fifth of the clauses above, so a writer that checked only those would pass them; 11j builds its
slots from the valid J itself (a key added to J without a slot reads red) and refuses first each value with the
test's own copy of 0.1. The answer check reads `ok`, `phase` and the token from the answer itself, and its known-bad
answers include a refusal with `ok` true, one with `phase` "review", one whose `error` has no token and one whose
`error` is null, so a build that refuses with a wrong envelope reads red; where a row fixes the token, an answer
with another token is a known-bad one too (12m leaves the token open, so it accepts any `^[a-z][a-z_]*: `).

#### C-TRUTH-12 · Carry-forward: no finding is lost unless judged again or gone from the map

Covers: R-TRUTH-06

**Predicate.** E = the facts at `git show B:<P>` with `--base B` (the disk copy ignored), else the file on disk;
absent → nothing carried. `carried.contradicts` = (E.recheck.contradicts ∪ E.carried.contradicts) minus drops;
`carried.toothless` likewise; `carried.survivors` = (E.equivalents.survivors when E.equivalents is set ∪
E.carried.survivors) minus drops; `carried.details[n]` = E's `equivalents.details[n]` or `carried.details[n]` per
carried survivor. A name drops iff (1) it fullmatches the map's `id_pattern` and is no key of the map's `claims`, or
(2) J judged it again: a J entry's `claim` equals it exactly (contradicts, toothless), or J's judge named it exactly
as survivor or equivalent (survivors). An E that exists and is no valid facts file → exit 2 `facts_invalid:`,
nothing written (§4 Q1). A `--base` that names no commit in R's repository (a hex id no commit has, a name no ref
has) is bad input: exit 2 with `ok` false, `phase` "facts" and an `error` starting `^[a-z][a-z_]*: `, nothing
written; it is never read as an absent file, which would carry nothing and drop every earlier finding unseen (§4
Q1; R1 fail closed). **Scope** `facts`, the `carried` key. **Evidence** E3 + E4.
**Rows.** 12a disk E contradicts [C-ACME-09 e15, claims §0.4], J's one entry SUPPORTED `C-ACME-09 e16` → both
carried; 12b the entry `C-ACME-09 e15` → [claims §0.4] (spec line); 12c the entry `c-acme-09 e15` → both; 12d E
survivors [M7] with details, J's judge named only M2 → carried.survivors [M7], details copied; 12e the judge names M7
equivalent → dropped; 12f J `equivalents` null → kept; 12g E contradicts [C-ACME-09], absent from the map → dropped;
present → kept; 12h E carried.toothless [C-ACME-01], no J entry for it → kept; 12i E1 (contradicts [X note])
committed at B, E2 (contradicts [Y note]) on disk: `--base B` → X only, no `--base` → Y only; 12j B without the file,
E2 on disk, `--base B` → nothing carried; 12k J survivor M7 again → in `equivalents.survivors`, not carried; 12l E =
`{"schema": 1}` → exit 2, nothing written; 12m E on disk with contradicts [C-ACME-09 e15, claims §0.4], then
`--base 0123456789abcdef0123456789abcdef01234567` (a hex id no commit has) and `--base no-such-commit` (a name no
ref has) → exit 2, `ok` false, `phase` "facts", an `error` starting `^[a-z][a-z_]*: `, the file at P byte for byte
as it was, no new file in P's folder; 12n E = G's facts with `carried` {contradicts [], toothless [], survivors
[M7], details {M7: {I7, B7, K7}}} and an empty `equivalents` (M7 stands in `carried` only, a survivor an earlier run
carried itself), J judging nothing → `carried.survivors` [M7] with M7's details {I7, B7, K7} copied from
`carried.details`.
**B_o.** C-TRUTH-37 runs the rule across two real runs.
**Tautology.** 12c and 12i kill a fold and a disk read; expected lists come from the rule applied by the test. 12m
kills a build that reads a `--base` git cannot resolve as "the file is absent" (it exits 0 and drops the earlier
findings) and one that refuses after it wrote; its token stays open because the spec names none. 12n kills a build
that reads a carried survivor's details from `equivalents.details` only, loses them, or drops the earlier file's
own `carried` lists (12n's earlier file holds M7 in `carried` alone, so 12d's source, `equivalents.details`, does not
reach it).

#### C-TRUTH-13 · Review gate: bad facts fail; the findings; the report's key order

Covers: R-TRUTH-07

**Predicate.** `review --root R --facts P --claims C --map M [--input …]`: P absent or unreadable (a folder, a link
to nothing or to itself) → exit 1 `facts_missing`; not a valid facts file (§0.1: text that is no UTF-8 JSON object
too) → exit 1 `facts_invalid`; `facts_stale`, listing every such path, when the claims doc's sha256 ≠ `bound.claims`
or the doc is gone, a map-named test file or map `known_bad` file differs from `bound`, is missing from it or is gone,
or a `bound` path is no longer map-named. With a valid file: `recheck_contradicts` (the names) iff
`recheck.contradicts` ≠ []; `recheck_toothless` iff `recheck.toothless` ≠ []; `judge_survivors` (the mutants) iff
`equivalents.survivors` ≠ []; `judge_missing` iff `equivalents` is null; `carried_findings` (the three lists) iff a
`carried` list ≠ []; `recheck.invented` alone never fails and prints as `invented`. Exit 0 iff no finding. Every
answer, the exit 1 ones too, prints `phase` "review" and `ok` true iff the exit is 0 (C-TRUTH-01 gives both, but its
rows never reach an exit 1 review answer). The first six stdout keys are `ok, exit, phase, models, findings,
invented`, `models` holding all five names. **Scope** `review`, part one. **Evidence** E1 + E3; E4 for 13g.
**Rows** (each file valid and fresh unless the row targets that): 13a G → 0; 13b P absent; P a folder; P a link to
itself; P a link to nothing → `facts_missing`; 13c `schema` `truth-review-facts/2`; no `bound`; a survivor not in
`judged` (also one of two survivors); a blank `models.review`; `models.equivalents` set while `equivalents` is null,
and the reverse; `equivalents` absent while `models.equivalents` is null, and `models.equivalents` absent while
`equivalents` is null; P empty; P text that is no JSON; text after the object; the file cut in half; invalid UTF-8 inside a
string → `facts_invalid`; 13d one byte of the claims doc; of the test file; of a `known_bad` fixture; each of the
three deleted; a new map-named test file; a bound path gone from disk and from the map → `facts_stale` naming that
path; one byte of four files at once → all four paths named; 13e contradicts [C-ACME-09] → `recheck_contradicts`;
toothless [C-ACME-01] → `recheck_toothless`; survivors [M7] → `judge_survivors`; `equivalents` and
`models.equivalents` null → `judge_missing`; 13f `carried.contradicts` [C-ACME-09] → `carried_findings` (spec line);
13g invented [C-ACME-02] only → exit 0 with `invented`; through GP the row's `report` holds `"models"` before
`"findings"`; 13h a rich file (two names in every list, `invented` too) → exit 1, each finding and `invented`
names both; 13i the slot sweep on 13h's file, `--facts` naming a file of its own while P keeps the valid file: every
key and list element takes each value its kind forbids (another type; a digest of 63 or 65 digits, upper case,
padded, prefixed or not ASCII; another schema string; a blank, multi-line or non-string model name), and every key
but a data key (a mutant name, a file path) goes absent, one slot per run → `facts_invalid`.
**Tautology.** 13a passes; each negative changes one byte or key of it; 13i changes one slot of 13h's file, and 13h's
own run is its control (the four findings, no `facts_invalid`). Every row reads the answer's `phase` and `ok` beside
its findings: `ok` true on an exit 1 answer, `ok` false on an exit 0 answer (13a, 13g) and a `phase` other than
`review` each read red, so a build that sets those two keys by a rule of its own is caught.

#### C-TRUTH-14 · Review gate: no reviewer, re-check or judge fold equal to an author

Covers: R-TRUTH-07

**Predicate.** With a valid fresh file, reviewer parts = `models.review` split at every `+` (a part may be blank, and
a blank part folds equal to every name, §0.1): `review_equals_claims` / `review_equals_tests` iff a part is fold equal
to `models.claims` / `models.tests`; `recheck_equals_review` / `recheck_equals_tests` iff `models.recheck` is fold
equal to a part / to `models.tests`; `judge_equals_review` / `judge_equals_tests` the same for `models.equivalents`
when set. Each finding names both models. **Names (pinned, second judge):** a finding of the four reviewer-side
kinds names the reviewer part that matched and no other part, and never the whole `models.review` string when it holds
more than one part: in `opus-x+del-t` the finding about `del-t` holds `del-t` and never `opus-x` (R-TRUTH-07: "each a
token with the names that caused it"; a model that matched nothing caused nothing, and a finding that blames it
points the owner at the wrong chat). Fold equality with `models.claims` never fails the re-check or the judge.
**Scope** `review`, part two. **Evidence** E1 + E3.
**Rows** (G's facts with the named models changed, `bound` fresh): 14a review `model-a`, tests `model-a` →
`review_equals_tests`, both names in `models` (spec line); 14b review ` Model-C ` → `review_equals_claims`; 14c
review `model-t-large` → `review_equals_tests` only; 14d recheck `model-r` → `recheck_equals_review`; `model-t` →
`recheck_equals_tests`; 14e recheck `model-c` → 0; 14f equivalents `model-r` → `judge_equals_review`; `model-t` →
`judge_equals_tests`; `model-c` → 0; 14g review `model` → both review findings among those printed; 14h a judge that
ran on nothing (`checked` 0, lists empty) → 0; 14i review `opus-x+del-t` → `review_equals_tests` only; 14j review
`del-t+opus-x` → `review_equals_tests` only (the matching part comes first of two); 14k review
`opus-x+del-t+gpt-y` → `review_equals_tests` only (the matching part in the middle of three); 14l review
`opus-x+del-k+del-j+gpt-y` → `recheck_equals_review` and `judge_equals_review` only (a part inside the re-check's
name and one inside the judge's name, both in the middle of four); 14m review `opus-x+` → `review_equals_claims`,
`review_equals_tests`, `recheck_equals_review` and `judge_equals_review` (the blank part after the `+` folds equal to
every name, so the gate fails closed on it); 14n review `opus-x+del-t` → `review_equals_tests` only, whose value holds
`del-t` and never `opus-x`; 14o review `opus-x+del-k+del-j+gpt-y` → `recheck_equals_review` holding `del-k` and never
`opus-x`, `gpt-y` or `del-j`, and `judge_equals_review` holding `del-j` and never `opus-x`, `gpt-y` or `del-k`; 14p
review `opus-x+del-c`, claims `model-c` → `review_equals_claims` only, holding `del-c` and never `opus-x`.
**Tautology.** 14b kills an exact compare and a missing strip, 14c and 14g each one-way substring test, 14i a missing
split (no whole-name relation holds) and a build that reads the first part only; 14e and 14h prove allowed cases. 14j
kills a build that reads the last part only; 14k and 14l (the match sits in a middle part) one that reads the first
part only, the last part only, or splits at the first `+` alone and leaves the rest as one part; 14m one that skips
a blank part. 14n to 14p each kill a build that prints the right tokens and the right exit but names the whole
reviewer string in the finding (only the names tell it from the reference), one per token class: tests, re-check and
judge, claims.

#### C-TRUTH-15 · Handoff gate: version 2, untouched locks, the gate's paths, command and authors

Covers: R-TRUTH-08

**Predicate.** `handoff --root R --handoff H --facts P --map M --claims C --test-command CMD [--input …]` runs
`check_handoff.py --root R <abs H>`: its exit 2 → exit 2 `check_handoff_failed:`; `"fixtures": "unlocked"` or no
`"version": 2` → `handoff_unlocked`; any other fault (`ok` false, `claims_map` ≠ `"ok"` (`null` when the handoff pins
no map), `fixtures` ≠ `"ok"`) → `handoff_changed` holding the `edited`, `missing`, `added` it was given: a locked test
file, a locked fixture or the claims map edited or removed; a file added for a locked claim id. `claims_path` ≠ C,
`claims_map.path` ≠ M, or the set of `test_files` paths ≠ the set of test files the map names (a path in one set only,
on either side) → `handoff_paths`; `test_command` ≠ CMD → `test_command_mismatch`; `authored_by` `claims`, `tests` or
`review` ≠ the facts' `models` of that name → `authored_by_mismatch` naming both values. Both sides of the command
compare, and of each author compare, lose their leading and trailing blanks first. One run collects every finding
(`handoff_unlocked` included), and an answer holds exactly the findings its row names. **Scope** `handoff`, part one.
**Evidence** E1 + E3.
**Rows.** 15a G → 0, also in the relay's form (`--spec` and every name of IL(handoff) as `--input`); 15b the handoff
rewritten without `--fixtures` → `handoff_unlocked`, and with a locked test file edited after that rewrite → that and
`handoff_changed` (the file in `edited`; a version-1 check has no `added`); 15c one byte of `C-ACME-01.json` changed →
`handoff_changed` naming `fixtures/known-bad/C-ACME-01.json` (the spec's pass/fail line); 15d the test file edited →
`handoff_changed`, it in `edited`; `C-ACME-01.more.json` added → it in `added`; 15e a handoff `{`, one with `version`
3, one with `test_files` `[]`, or no handoff file → exit 2 `check_handoff_failed:`; 15f write_handoff given
`--claims-path docs/x.md` (a committed copy of C), or an extra `--test-file` naming a fixture → `handoff_paths`; 15g
CMD plus a trailing space → 0, CMD with a leading space → 0, the handoff's own `test_command` padded with blanks → 0,
CMD `python3 -m pytest tests/test_acme.py` (no `-q`) → `test_command_mismatch`; 15h facts `models.tests`,
`models.claims` or `models.review` `model-x` → `authored_by_mismatch` naming the handoff's value and `model-x`; `
model-t ` as the facts' `models.tests`, a handoff `authored_by.claims` with blanks, and a review name with different
blanks on each side → 0; 15i 15f, 15g and 15h at once → all three; 15j a locked fixture removed → `handoff_changed`,
it in `missing`; 15k the claims map edited (a byte appended) → `handoff_changed`, it in `edited`; 15l `--map` naming a
committed copy of the map at another path → `handoff_paths`; 15m a second test file with the map rebuilt over both and
the handoff locking one → `handoff_paths`; 15n the locked handoff with `claims_map` set to `null` → `handoff_changed`
(`handoff_paths` may stand beside it).
**Tautology.** 15a passes, so each negative proves its own branch; 15i kills a stop at the first finding; the blank
rows of 15g and 15h pad each side of each compare, so a build that strips one side, or neither, reads red, and the
three author names kill a compare of fewer; 15j to 15m reach branches no other row reaches (a removed file, a map
edit, each direction of the paths compare). 15b's second case kills a stop at `handoff_unlocked`; the version 3 and
empty `test_files` handoffs parse, so their exit 2 is check_handoff's alone (a gate that swallows it reads red); 15n is
exit 0 from check_handoff, so only the gate's own `"ok"` rule says NO.
**Not claimed.** That the handoff's `fixtures.dir` equals the map's or `--fixtures`'s folder; `claims_commit_sha`,
`tests_worktree_head` and `slug`, which the gate never compares; which operand "after trim" strips in the spec (this
claim reads both); the answer for an absent, unreadable or invalid facts file or a `models` lacking a name (R-TRUTH-08
names none; C-TRUTH-13 holds the review gate's); the order of the findings in one answer.

#### C-TRUTH-16 · Handoff gate: the ids are measured again, fresh, and only compared

Covers: R-TRUTH-08

**Predicate.** The handoff checker runs C-TRUTH-07 (a) to (c) on a fresh copy with `--test-command`: collected set
≠ `test_ids` or failing set ≠ `baseline.failing` → `ids_differ` with `only_in_handoff` and `only_in_run`, each id once
and each list cut on its own as in C-TRUTH-07 (d) (the first 50 ids, then `…[+K]`); `unsupported_runner`,
`not_a_repo` → exit 2 with that token; `collect_failed`, `no_tests_collected`, `run_failed` → findings. The
measurement runs whether or not a lock broke, so a committed change to a locked file lands in `handoff_changed`
beside `ids_differ` (16a, 16b, 16e to 16g). **Scope** `handoff`, part two. **Evidence** E1 + E3.
**Rows.** 16a G+a committed failing `test_C_ACME_01_more` → `ids_differ` (its id in `only_in_run`) and
`handoff_changed`; 16b C-ACME-02's fixture made passing → `ids_differ` (C-ACME-02's id in `only_in_handoff`) and
`handoff_changed`; 16c `--test-command "node x"` → exit 2 `unsupported_runner`; R without `.git` → exit 2
`not_a_repo`; 16d a module with a syntax error → `collect_failed`; 16e 60 more collected ids → `only_in_run` holds 51
items, the last `…[+10]`; 16f exactly 50 more → `only_in_run` holds all 50, no marker; 16g 51 more → 50 ids, then
`…[+1]`; 16h the handoff lists 60 passing ids no test holds → `only_in_handoff` holds 51 items, the last `…[+10]`,
`only_in_run` is empty, `ids_differ` alone; 16i `-k no_such_test` in the flag and in the handoff →
`no_tests_collected` (exit 1; `collect_failed` may stand beside it); 16j a `conftest.py` that ends the run with exit
code 3 after a clean collection → `run_failed`; 16k G + a committed `pytest.ini` holding `addopts = -q` (the doubled
`-q` makes the collect print `file: N` lines and no id, with collect exit 0), and a handoff whose `test_ids` and
`baseline.failing` are both empty → `no_tests_collected` alone (nothing differs, nothing failed to collect), exit 1,
`ok` false.
**Tautology.** 16b changes reality, not the file: a checker that re-reads the file reads red. 16f and 16g bracket the
cut at 50, 16h cuts the other list (a build that cuts one list reads red), 16i and 16j reach findings no earlier row
reaches; 16k makes `no_tests_collected` decide the exit by itself (16i lets `collect_failed` ride beside it, which
would carry the exit), so a finding that prints yet leaves exit 0 reads red.

#### C-TRUTH-17 · The driver records `--model` on checker rows; status still comes from the exit alone

Covers: R-TRUTH-09

**Predicate.** GP checker mode with `--model M` (once; stripped; non-empty; single-line) writes its row with `model`
= the stripped M; `status` = pass iff the checker exits 0; the answer's keys equal those of the same run without
`--model`. Refused as today (exit 2, empty stdout, no row): M empty or blank, not single-line, or given twice; in
checker mode `--independent-of`, `--status`, `--report-file`, `--expect-input-hash`, `--expect-input-stamp`;
`--resume-only` with `--model`. Without `--model` a checker row's model is blank. Inspection mode is unchanged. A
resume hit with `--model` writes no row; no same-model refusal applies. **Scope** GP, all three modes. **Evidence** E4
(LOG, `ledger.jsonl`).
**Rows** (G, stage `review`, input the spec): 17a `--model acme-m1 -- python3 -c pass` → exit 0, the new row's model
`acme-m1` (spec line); 17b the same inputs, `--force`, no `--model` → a new row, model blank; 17c `--model` padded with
spaces or tabs → `acme-m1` (inner spaces, case, punctuation stay); 17d `--model m` on a checker exiting 1, 2, 3 or 255
→ status fail, model `m`; 17e `--model` empty, blank, a tab, any of the eleven `splitlines` breaks, or given twice →
refused, the twin writes; 17f each of the five flags, alone and beside `--model` → refused; 17g `--resume-only --model
x` → exit 2, no row; 17h `--inspection` without `--model` → refused, with it a row; 17i 17a again without `--force`
→ skipped, no row; 17j `--force` with `acme-m1`, `acme-m1`, `acme-m2` → three rows.
**Tautology.** 17b proves the model is per run; 17d that `--model` never turns a fail into a pass; 17j that no
same-model refusal hides a row. **Today.** Each row that must record a model refuses: red.

#### C-TRUTH-18 · `drive` runs the driver with the script's list and flags, and passes its answer through

Covers: R-TRUTH-10

**Predicate.** `drive <p> --root R --slug S --facts P --map M <flags>`, unless it refuses, runs GP once, as a
process, with `--repo R --slug S --stage p` and an `--input n` per n ∈ IL(p). Checker mode adds `--timeout T` (the
given T, else 1200 for test and handoff, 600 for claim and review), `--force` iff given, `--model` per C-TRUTH-19,
then `-- python3 -I <abs path of truth_gate.py> p`, every given flag p takes (with its value) and none it does not,
and an `--input n` per n ∈ IL(p); resume-only adds `--resume-only` and no `--timeout`, `--force` or `--`. GP's stdout
bytes and exit pass through; drive writes no file. **Scope** `drive`, each phase and mode. **Evidence** E3 (DS log),
E4 (LOG).
**Rows.** 18a DS, `drive test` on G → one log line as above; both `--input` sets = IL(test) (also with a map-named
test file outside `tests/` and a nested fixture dotfile); `--timeout 1200`; no `--force`; 18b claim, review → `600`;
handoff → `1200`; `--timeout 77` → `77`; 18c `--resume-only --timeout 77` → no `--timeout`, no `--`; 18d `--force`
→ present; 18e `drive claim`'s checker part holds no `--map`, `--facts`, `--fixtures`, `--test-command`; `--fixtures
F --id-pattern X` reach the checker with their values; 18f DS printing a marker, exit 0, 1 or 2 (a stderr note,
non-ASCII, CRLF) → drive prints those stdout bytes, same exit; 18g real GP, drive claim, test, review, handoff on G →
each exit 0, rows `claim`, `test`, `review`, `handoff` of slug `acme`, each row's `inputs` paths = IL(p); the four
again → each skipped, no new row; 18h G's fixtures moved to `fx/kb` (map rebuilt), `drive test --fixtures fx/kb` →
exit 0; 18i a flag p's checker does not take (`stray_rows`, ten) → no line that carries the flag to the checker or
grows the list: one usage object and no run, or the 18a line without it (18j pins which); 18j the same ten rows
(checker mode and a `--resume-only` probe) → one usage object (exit 2, `phase: "drive"`, `error` starting `usage:`),
the DS log empty, nothing written; the same call without the flag → the 18a line, once; 18k the checker part's first
token after `--` equals the word `python3` exactly, never an interpreter path (`sys.executable`, `/usr/bin/python3.12`),
as R-TRUTH-10 and this predicate spell it, literally `-- python3 -I <abs path of truth_gate.py> p` (the spec's own
spelling names the program, so a build's interpreter path, which stays fixed, is another spelling of the line). **Pinned (second judge, 18j):**
a flag p's checker does not take is usage, never a silent drop: R-TRUTH-01 makes an unknown flag exit 2 `usage:`,
R-TRUTH-10 forwards only the flags the checker's requirement names and lets no flag change a run unseen, and a
refusal beats a drop for input an operator typed. A build that drops it and runs the driver reads red on 18j; 18i keeps
the line check for any run that does reach the driver.
**Tautology.** 18g is the end-to-end positive control; 18f kills a rewrapped answer, 18a a list from elsewhere, 18i a
checker line that grew the stray flag, 18j a build that drops the stray flag and runs, 18k a build that names its own
interpreter's path in place of `python3`.

#### C-TRUTH-19 · A row's model comes from a fresh facts file only; `claim` never runs without its author

Covers: R-TRUTH-10

**Predicate.** `drive claim` in checker mode refuses (exit 2 `claims_author_unknown:`, no GP run) unless the facts
file is valid and its `bound.claims` = the claims doc's sha256, and then adds `--model <models.claims>`; `drive test`
adds `--model <models.tests>` and `drive review` `--model <models.review>` only when the facts are fresh; `drive
handoff` never; resume-only never refuses on facts. `drive claim` never reads the map. **Scope** `drive`, the
`--model` it adds. **Evidence** E4 (LOG's model column).
**Rows** (real GP): 19a G → rows claim `model-c`, test `model-t`, review `model-r`, handoff blank; 19b G with one
bound file edited after the facts (a test file, the claims doc, a fixture; a second of each kind) → each phase's
resume-only probe answers first; test row blank; review row blank, failing on `facts_stale`; claim row `model-c`
(refused when the claims doc changed); 19c G minus facts → the claim and test probes answer; test row blank; `drive claim` →
`claims_author_unknown`, no row, `ledger.jsonl` byte length kept; 19d ten invalid facts (`invalid_facts`: not JSON, a
list, a blank, number or line-broken model, no `bound`, a null equivalent rule, an unjudged survivor, `independence_ok`
as text) → probes answer, claim refused, test and review rows blank; 19e the claims doc edited after the facts →
claim refused, no row (spec line); bytes put back → row `model-c`; edited again, facts rebound → a second row; 19f the
map deleted, a list or not JSON → `drive claim` exit 0, row `model-c`; 19g ` model-c `, `  model-t`, `model-r  ` →
trimmed names; `model-r+model-x` whole; 19h checker `drive claim` and `drive test` with a `--facts` whose real path
lies outside the root (an absolute path; a relative name through a link inside the root that points outside) → exit 2,
one object, `error` starting `inputs_outside:` naming the name as given, no driver run, `ledger.jsonl` byte length
kept (§4 item 11(b)); 19i twins that stay as today: the same outside facts with `--resume-only` (no refusal on
facts), and an absolute `--facts` inside the root (claim row `model-c`, test row `model-t`); 19j facts that bind every
file correctly, then the map gains a test file (on disk, in the map, absent from `bound.tests`) → `drive test` adds
no `--model` and its row is blank, `drive claim` still `model-c` (§4 item 11(d)); 19k checker `drive claim` and
`drive test` with a `--facts` in a sibling folder of the root whose name starts with the root's name (`<root>-x/facts.json`,
as an absolute path and as `../<rootname>-x/facts.json`) → exit 2, one object, `error` starting `inputs_outside:` naming
the name as given, no driver run, `ledger.jsonl` byte length kept (a sibling folder lies outside the root; §4 item 11(b)).
**Tautology.** 19b and 19e change bytes the facts bind: a drive that skips `bound` names a stale author and reads red.

#### C-TRUTH-20 · `drive` answers every fault itself with one object; no empty stdout reaches a relay

Covers: R-TRUTH-10

**Predicate.** Every drive run in this doc prints one JSON object. A bad value → `{ok: false, exit: 2, phase:
"drive", error: "usage: …"}`, exit 2, no GP run: a slug or `--timeout` R-GATE-01's patterns refuse, a missing required
flag, an unknown flag or phase, a required flag with no value. A phase is exactly one of the words `claim`, `test`,
`review`, `handoff` (§4 item 9(c)); any other first word is an unknown phase whatever flags follow it: a helper word
(`inputs`, `facts`, `plan`, `adopt`), the word `drive`, a phase word in another case, padded, cut or made plural, or
spelt any other near way (title or mixed case, a tab, line end or two blanks around it, a colon, underscore or dash
after it, its first letter, a short cut, an -ing or -ed ending, the empty word), and the words `run`, `all`, `check`,
`gate`, `truth_gate`. The phase word counts only as the first word after `drive` (§4 item 10(d)): after flags, after a
helper word, after the word `drive` or as `--phase <word>` it leaves that first word an unknown phase, so `drive
--root R … claim` is usage. An optional flag (`--timeout`, `--fixtures`,
`--id-pattern`) with no value is usage (pinned by 20h as 01j pins it on a direct checker: R-TRUTH-01 makes a flag
without its value exit 2 `usage:`, and a drop would run the gate with the default folder, pattern or timeout after an
operator's slip), never a crash that prints no object, the bare flag handed on, nor the flag dropped. A value those patterns accept reaches GP as given. A
`--timeout` a lenient reader takes though GP's pattern refuses (`+5`, `5.0`, `1e2`, `007`, a Unicode digit, `1e999`)
is a usage object or handed on as seconds GP accepts, never GP's silent refusal. A missing input, an invalid map, a
name outside R or `claims_author_unknown` → `{ok: false, exit: 2, phase: "drive", slug, stage: p, mode: "checker" |
"resume-only", error: "<token>: …"}`, exit 2, no GP run, no row, no file written. **Scope** `drive`'s own refusals.
**Evidence** E3, the DS log, ledger bytes.
**Rows** (values in fixture `C-TRUTH-20.drive.json`). 20a `--timeout` `0` (spec line), `-5`, `1.5`, `abc` and six more
(`bad_values`) → usage; `good_timeouts` (`1` … `99999`) → as given; `ambiguous_timeouts` → usage or seconds GP accepts;
20b `--slug` `-bad`, `a b`, a trailing line end (D9), `.acme`, `a/b`, `acmé`, empty … → usage; `good_slugs` → as given;
20c `--resume-only --force` → usage (§4 Q5); 20d `drive frob`, `drive inputs`, a missing required flag, an unknown
flag, `--slug` with no value → usage; each of `drive inputs`, `drive facts`, `drive plan`, `drive adopt` (helper words,
no phases) carrying any phase's whole flag set (the claim flags, with and without `--id-pattern`; the test flags with
`--test-command`, with and without `--fixtures` and `--id-pattern`; the review flags with `--fixtures`; the handoff
flags with `--test-command` and `--handoff`, with and without `--fixtures`) → usage, never run as `drive claim`,
`test`, `review` or `handoff` (a helper word is no phase, so 18j's stray-flag refusal never answers first: each row
reads a build that maps the word to a phase); each of the four phase words altered five ways, upper case (`TEST`), one leading
blank, one trailing blank, cut by its last letter (`tes`), made plural (`tests`), carrying that phase's own flags
(round 4), and fourteen more ways each (round 5, survivor #8: title case `Test`, last letter upper `tesT`, a leading tab,
a trailing line end, two blanks before and two after, a colon, an underscore and a dash after it, its first letter, a
short cut (`cla`, `te`, `rev`, `hand`), `testing`, `tested`, the empty word `""`), and each of `run`, `all`, `check`,
`gate`, `truth_gate` as the first word carrying each phase's own flags; the phase word anywhere but first, for each
phase with its own flags (survivor #9: after every flag, after the first flag pair, as `--phase <word>`, after
`--timeout 30`, after each helper word, after the word `drive`); and the word `drive` carrying each of the six whole
flag sets (claim with `--id-pattern`, test, test with `--fixtures` and `--id-pattern`, review, handoff, handoff with
`--fixtures`; survivor #10; the plain claim set is round 4's row), and `drive drive test` and `drive drive` with the claim flags → usage,
never run as the phase the word imitates;
an optional flag last with no value (`dangling_optional`: `--timeout` on each
phase, `--fixtures` on three, `--id-pattern` on two) → no crash and no bare flag handed on (20d); 20h the same nine
rows → one usage object, the DS log empty, nothing written; the same call without the flag → the 18a line, once; 20e G minus the test file,
`drive test --resume-only` → `inputs_missing:`, mode
`resume-only`, `ledger.jsonl` byte length kept (spec line); the same in a checker run; minus the spec, claims doc, facts
or handoff of its phase → `inputs_missing:`; 20f a map not JSON, `[]`, `{"claims": []}`, naming `../x`, an absolute
name or a folder → `map_invalid:`; the test file or the spec linked outside R → `inputs_outside:`; 20g the claims doc
edited, `drive claim` → `claims_author_unknown:`, mode `checker`. In every refusal row the DS log stays empty.
**Tautology.** An empty stdout fails the parse, so passing GP's silent refusal through reads red; each forwarded
`--timeout` is read against R-GATE-01's pattern, and a bare flag on the driver line fails the line check; 20h kills a
build that drops the dangling flag and runs the driver with the default; the 20d helper-word rows (each helper word with each phase's whole flag set) kill a build that
reads `inputs`, `facts`, `plan` or `adopt` as `claim`, `test`, `review` or `handoff`, and the 20d near-miss rows (each
phase word in each of five near-miss spellings, with its own flags) kill a build that case-folds, strips, prefixes,
de-pluralizes or unwraps the word `drive` into a phase; the twin, each phase's own word with the same flags, runs green.
**Range the 20d rows cover** (round 5; §4 item 10(d): the samples stand beside the owner's generated sweep, the last sentence below). One position:
the first word after `drive`. For each of the four phases, with that phase's own flag set: nineteen spellings and five
words that are no phase (the five spellings of round 4, the fourteen of survivor #8 listed above, and `run`, `all`, `check`, `gate`,
`truth_gate`), nine placements of the true word that are not first (after all flags, after two flag tokens, `--phase`
form, after `--timeout 30`, after each of four helper words, after the word `drive`, the last for the three phases
other than `test`, whose row is `20d_drive_word_then_test`), and the word `drive` with six flag sets. Not enumerated, by
§4 item 10(d): every other spelling, every other helper word, other flag values after `--timeout`, bar what the sweep builds. The owner's generated sweep (§4 item 10(d); `test_C_TRUTH_20_d_sweep_near_miss_phase_words`, one case per phase) feeds `drive` every word built in code from the exact phase word, each with that phase's own full flag set (every flag it takes), and each must answer one usage object, exit 2, no driver run, nothing written, while the exact word with the same flags runs the phase: every other case combination of its letters; a blank of seven kinds (space, two spaces, tab, line feed, carriage return, form feed, no-break space) and a punctuation mark of fourteen kinds (`. , : ; - _ ! ? / \ + = @ #`) before and after; every proper prefix and proper suffix; each single-letter deletion, doubled letter and swap of two neighbours; the endings `s`, `es`, `ing`, `ed`, `er`; the other three phase words and the words `inputs`, `facts`, `plan`, `adopt`, `drive`, `run`, `all`, `check`, `gate`, `truth_gate`; the empty word; a Cyrillic look-alike for the first letter that has one and the fullwidth form of the whole word.

#### C-TRUTH-21 · With no `truth` arg the workflow behaves exactly as at base

Covers: R-TRUTH-11

**Predicate.** With none of `truth`, `infra` and `codebase` present (C-INFRA-15 holds base equality for the two new args), the built workflow's W-stub record, row by row, equals that of
`pipeline.workflow.js` at `b1de320`: the same calls in order (prompt, label, model, effort, schema keys), the same
`phase()` titles and the same `returned`; neither throws; no `workflow()` call, no TG line. **Scope**
`pipeline.workflow.js` without `truth`, `infra` and `codebase`. **Evidence** E3 (oracle: the base text, by `git show`).
**Rows.** 21a all pass; 21b spec fails; 21c inspection hit; 21d `dashboard: false`, the probe answering
`no_formulas`; 21e a void spec answer; 21f an inspection `fail`; 21g dashboard-match fails (the exit by the new
code).
**Tautology.** An added key, prompt word, agent or phase title reads red.
**Today.** 21a to 21g hold; each test pairs one with 22a, which reads red.

#### C-TRUTH-22 · A bad `truth` arg throws before any agent

Covers: R-TRUTH-11

**Predicate.** With `truth` present the workflow throws deliberately, before any agent or `workflow()` call, when:
`truth` is not a plain object; `target`, `claims_path`, `test_command`, `scripts_dir` or `review_model` is missing,
not a string, or blank after trim; `review_model` is fold equal (§0.1) to any entry of the author menu, which is
`truth.author_models` when that is a non-empty array, else `fable` and `opus` (§4 Q6); args.spec, `claims_path`,
`map_path`, `handoff_path`, `facts_path` or `fixtures_dir` is absolute or holds a `..` segment; `test_command` holds a
line break (LF or CR, anywhere, the ends too); any two of the first five collapse (R-GATE-10) to one path. **Scope**
`truth` present. **Evidence** E3.
**Rows.** 22a `truth` = `[]`, `"x"`, `5`, `null`; 22b each required key dropped, `"  "`, `5`; 22c `review_model`
`Opus-5`, ` FABLE `; with `author_models: ["sonnet"]`: `Sonnet-4`, a second entry, `["claude-sonnet-4"]` with
`sonnet`, a padded name → throw, `opus` → none; `author_models` `[]`, `"sonnet"`, `5`, `{}`, `null` with `opus` (`[]`
also with `fable`) → throw; 22d each path `/a.md`, `../a.md`, `docs/../../a.md`; args.spec too, with `truth` (without:
as today); 22e `test_command` `"pytest\nrm x"`, with CR, CRLF, a leading or trailing break; 22f all ten pairs, one
spelt apart (`docs//specs/./acme-claims.md`); 22g `review_model` absent (spec line).
**Tautology.** A late throw or engine fault reads red.

#### C-TRUTH-23 · Step 1: four resume probes first; four hits end the run with no child

Covers: R-TRUTH-11, R-TRUTH-13

**Predicate.** After the dashboard phase passes or reads `not_run`, the next four agent calls each end on one TG line:
`drive` claim, test, review, handoff, each `--resume-only`, none with `--input`, `--model` or `--force`, all before
any other truth call, all issued whatever the answers. Each line holds once `--root` args.repo, `--slug` args.slug,
`--spec` args.spec, `--claims`, `--facts`, `--map`, and `--fixtures` (not claim), `--handoff` (handoff),
`--test-command` (test, handoff; one word), from `truth` else C-TRUTH-25's defaults; `--fixtures` may drop at its
default; each probe is a truth call (§0.1). Pinned here for every drive line, probe or checker (C-TRUTH-27 reuses it):
no `--timeout` (the driver's 1200 and 600 stand, R-TRUTH-10; `truth` has no such key), and `--id-pattern` only for a
`truth` that gives `id_pattern`, then with that value; a path from `truth` goes in as given, not trimmed, collapsed or
respelt; "one word" means a POSIX shell split of the whole line returns `test_command` byte for byte and leaves
nothing in it for the shell to expand or run (`$`, a backtick, `;`, `|`, a quote mark), the relay agent running
the line in a shell. With neither `infra` nor `codebase` present (C-CODE-12 governs the run otherwise), four hits → `stopped_at`, `child_slug`, `child_error` null, `child_ran:
false`, no plan, adopt, `workflow()` or checker drive. An `error` starting `inputs_missing:` or `map_invalid:` is a
miss; any other exit 2 ends the run: `stopped_at` = that phase, entry `error` starting with the token (two probes that stop:
the first in phase order claim, test, review, handoff names the run's stop; hits before it keep their entries, hits
after it get none, since the answers are acted on in order); a void answer
(no JSON, `exit` ≠ `process_exit`, `slug`/`stage`/`mode` not the command's, or `phase: "drive"` with `exit` ≠ 2) ends
it with `error` `no_driver_answer`. A hit is the phase's entry (`skipped: true`, `row_id` and `status` null), a miss
writes none.
**Scope** step 1. **Evidence** E3.
**Rows.** 23a four hits (spec line), default and custom paths; 23b `dashboard: false`; 23c spec or dashboard-match
fails → no TG line; 23d `inputs_missing: x` (test), `map_invalid: x` (review) → plan follows; 23e `inputs_outside:`
(test), `ledger_stale:` (handoff), `claims_author_unknown:` (claim), lookalikes `a_inputs_missing:`, `a_map_invalid:`
→ stop there, that phase's entry holding the token; 23f a claim answer void in each form; a void test, review or handoff answer → stop
there; 23g test `inputs_outside: x` with handoff `ledger_stale: y` → `stopped_at: 'test'`, claim `claims_author_unknown:` with
review `inputs_outside:` → `'claim'`, a void test with a review stop → `'test'`; 23h claim a hit, test `inputs_outside: x`,
review a hit → `stopped_at: 'test'`, entries for claim (skipped) and test only; also a void test, and a lookalike
`map_invalid_not:` at review after two hits; 23i `test_command` `python3 -m pytest -q tests/test_acme.py -k "a or b's"`, and
one holding `$(id)`, backticks, `$HOME`, a backslash, `;`, `|`, `>`, `&&`, `*` → each test and handoff line holds
`--test-command` once and splits back to the value; 23j at each probe phase (claim, test, review, handoff) an answer
with `exit` 0, `skipped: true`, `ok: false` and every other field a hit's → void: the run stops there with
`no_driver_answer` (§4 item 11(c)).
**Tautology.** 23a asserts zero `workflow()` calls: a discarded child call reads red; 23f asserts one agent per
probe: a retry of a void answer reads red. The sweep after the build also plants: the last bad probe naming the stop
(23g); hits after the stop kept, or hits before it dropped (23h); the command in plain double quotes, in single
quotes with no escape for an inner quote, or double quotes escaping some of `"`, `\`, `$` and the backtick (23i).
Second-judge survivors #10, #11, #13 closed here, #12 with 27i.
Fifth-judge round, survivor #7 (§4 item 10(b)): every row reads the program word of every TG line it sees: it equals
`args.repo` as given + `/` + the gate's scripts dir + `/truth_gate.py`, so a build that squeezes a `//` from a trailing slash
on `args.repo` in the word of the adopt line or of the drive lines after a throw reads red (the `repo_trailing_slash` variants
of 25i, 28k and 28l; runs: reference 0 problems on every row of 21, 22, 23, 25, 27 and 28; both `tgs_squeezed` plants read red).

#### C-TRUTH-24 · `plan`: branch, head, a free child slug, and a claims author only the ledger proves

Covers: R-TRUTH-11

**Predicate.** `plan --root R --slug S --spec P --claims C` exits 0 with `branch`, `head`, `child_slug` = `S-n` (n the
smallest integer ≥ 1 with no branch `truth/S-n-{claims,tests,review}` and no folder
`R/.claude/worktrees/truth-S-n-{claims,tests,review}`) and `claims_model` = the `model` of the latest (highest id)
`claim` row of exactly slug S when it passed on the current claim inputs and its model is not blank, else null (here
a model is blank when it is JSON null, `""` or only white space: R-TRUTH-10 reads a model name empty after trim as
blank); the facts file and other rows play no part. Exit 2 `detached_head`; `tree_not_clean` (a tracked file modified, staged or
not, outside `.truth/` and `docs/inspections/<S>-spec-inspection.md`; untracked files never count); `not_top_level`.
It writes nothing (C-TRUTH-04). **Scope** `plan`. **Evidence** E3, E4.
**Rows.** 24a G (facts name `model-c`), no claim row → `acme-1`, null; 24b a passing `drive claim` row → `model-c`,
though the facts name another; another slug's row (`acme-1`) → null; 24c claims or spec edited and committed after
the pass → null, restored byte for byte → `model-c`; 24d a later failing row (also one written with a model name, `ledger.py gate --status fail --model`, alone and after a `model-c` pass), a blank-model pass (a null model, `""`, a space, a tab; the last three
written by `ledger.py gate --model`, also after a `model-c` pass), a latest row on other bytes → null; 24e taken branch or folder names → the next free n; 24f twice in a row → equal answers, ledger
bytes kept; 24g detached HEAD; `src/x.py` modified (alone, beside a changed ledger or report, staged), the report
of another slug (`docs/inspections/acme-1-spec-inspection.md`), another file under `docs/inspections/`,
`.truth-old/x.py` → `tree_not_clean`; only ledger, report, `.truth/.gitignore` or untracked changes → exit 0; G/sub →
`not_top_level`.
**Tautology.** 24a–24d kill "the facts say so", "any past pass", "an older pass", a slug-prefix match and a blank
read as JSON null alone (24d: `""`, white space). The sweep
after the build also plants: a first row winning, or the latest row of any stage (24d); a hash of the claims alone or
of the spec alone (24c); a branch cut at its last `/` (24a); a free n by highest + 1, or by one branch kind or the
folders alone (24e); a dirty tree read as clean, no top-level check (24g); a ledger row, branch or file written (any
row); an exemption wider than the spec's: another slug's report, any file under `docs/inspections/`, the whole tree,
any name that starts with `.truth` (24g). Each reads red on the row named.
**Pinned (second-judge survivor #5, spec R-TRUTH-11 step 3, R-TRUTH-10).** A passing claim row whose `model` is `""`
or only white space gives `claims_model` null, like a null model: `ledger.py` takes any model string, so such a row
can reach the log, and a claims author nobody can compare must never ride into the child (fail closed). §0.1's
"blank model is JSON null" names the rows the driver writes; this claim reads the spec's blank as R-TRUTH-10 does.

#### C-TRUTH-25 · One child call with the spec's arguments, resumed at tests only on a proven author

Covers: R-TRUTH-11

**Predicate.** The plan line, a truth call (§0.1), holds once `--root` args.repo, `--slug` args.slug, `--spec`
args.spec, `--claims` `claims_path`, and no other flag. After a valid plan answer with exit 0, exactly one
`workflow('truth-telling-loop', A)` call, A holding: `target`, `claims_path`, `scripts_dir`, `review_model`,
`test_command` from `truth`; `repo` = args.repo; `slug` = `child_slug`; `base` = `head`; `spec_path` = args.spec;
`map_path`, `handoff_path`, `facts_path`, `fixtures_dir` from `truth`, else
`docs/specs/<args.slug>-{claims-map,handoff,review-facts}.json`, `fixtures/known-bad`; `gate_scripts_dir` = the
pipeline scripts folder (from args.scripts_dir); `id_pattern`, `context_paths`, `constraints`, `author_models` when
`truth` gives them, else absent; every path from `truth` as spelt (a trailing slash, a leading `./`, doubled slashes stay, here and
on every line, C-TRUTH-23); `test_hint` holding the test command, "every claim needs a test that fails on today's
code" and `@claim <id>`. A holds `claims_branch` = `branch`, `claims_sha` = `head` and `claims_model` = the plan's iff
the claim probe hit, a later probe missed and `claims_model` is not null; else none of the three. A clean child:
`child_slug` = the plan's, `child_ran: true`, `child_error: null`. **Scope** the plan line, the child call.
**Evidence** E3.
**Rows.** 25a claim missed → no resume keys; 25b claim hit, test missed, `claims_model` `model-p` (≠
args.author_model) → the three keys; 25c the same with null → none; 25d claim missed, `model-p` → none, later probes
missed or hit; 25e only handoff missed → the three keys; 25f `author_models` given → equal, absent → no key; 25g
defaults; paths and options given; absolute args.scripts_dir; 25h `test_hint` (spec line); 25i `fixtures_dir`
`fixtures/known-bad/`, and `claims_path` `docs//specs/./acme-claims.md` with `map_path` `./docs/maps/acme-map.json` and
`fixtures_dir` `./fixtures/known-bad`, and `facts_path` `docs//specs/./acme-review-facts.json`, `handoff_path`
`./docs//specs/acme-handoff.json`, `scripts_dir` with a trailing slash, `args.spec` `docs//specs/./acme-spec.md`,
`args.design` `[docs//specs/./acme-design.md]`, `args.design` with two docs and the second respelt, `args.repo` with a
trailing slash; fifth-judge round: `args.design` with three docs and the third respelt, `args.spec` and a design doc with a leading
`./`, `args.repo` `<root>/.//docs/..` (inner `//`) and `<root>//` (two trailing slashes), `truth.scripts_dir` with two trailing
slashes and with an inner `//`, `args.design` given twice, `args.design` equal to `args.spec` → every line's flag (the adopt line's `--protect` and `--scripts-dir` too, C-TRUTH-27; the adopt line
after a child throw too, C-TRUTH-28, rows 28k and 28l) and A hold the spelling as given, `--fixtures` kept; `args.repo`,
`args.spec` and each `args.design` entry pass on as given on every line that carries them (§4 item 9(a)); the adopt line's `--protect`
stands once per occurrence in [`args.spec`, ...`args.design`], so a design doc given twice stands twice and one equal to the spec
stands beside the spec's (a count read, §4 item 10(a)); every TG line's program word is `args.repo` as given + `/` + the
scripts dir + `/truth_gate.py`, a trailing slash on `args.repo` showing as `//` there too (§4 item 10(b)).
**Tautology.** Values come from the row's args and plan (R17). 25i kills a trailing slash trimmed from `fixtures_dir`
(which drops `--fixtures` as the default), a leading `./` cut, and `claims_path` or `map_path` collapsed.
Second-judge round 2, survivor #1: 25i also kills `facts_path`, `handoff_path` or `args.spec` collapsed on the truth lines, and a
trailing slash trimmed from `scripts_dir` (runs: reference 0 problems; each of the four plants reads red on its own variant).
Second-judge round 3, survivors #1 and #4: 25i's `adopt` expectation reads the adopt line too, so it also kills `args.spec`
or each design doc collapsed, or a trailing slash trimmed from `scripts_dir`, on the adopt line alone, and `args.repo`'s
trailing slash trimmed from `--root` (the `repo_trailing_slash` variant; C-TRUTH-23 says `--root` args.repo) (runs:
reference 0 problems; each plant reads red on its own variant).
Fourth-judge round, survivor #3: 25i's `design_two_second_respelt` variant kills only the second design doc collapsed on the
adopt line's `--protect` (run: reference 0 problems, the plant reads red); the same variant sits in 28k and 28l for the adopt
line after a child throw. A design value given twice stays one `--protect` per occurrence (§4 item 9(b)); the count read of
§4 item 10(a) now decides it (the `design_given_twice` and `design_equals_spec` variants), where round 4 held no row.
Fifth-judge round, survivors #3, #5, #6 and #7: 25i's nine added variants (`design_three_third_respelt`, `spec_leading_dot_slash`,
`design_leading_dot_slash`, `repo_inner_double_slash`, `repo_two_trailing_slashes`, `truth_scripts_dir_two_trailing_slashes`,
`truth_scripts_dir_inner_double_slash`, `design_given_twice`, `design_equals_spec`) pass each path on as given, never respelt (§4
item 9(a)); the `--protect` count read kills a design doc deduped, one equal to the spec dropped, the spec protected twice, and
the last of three docs dropped or the third collapsed; the program-word read kills a `//` squeezed from `args.repo`'s trailing slash
in the TG word, and the `gate_scripts_dir` read a scripts folder squeezed on the adopt line (runs: reference 0 problems; each of
the twelve judge path and count plants for 25i read red on their variants, and `protect_spec_twice` on every row that reaches the adopt line).
Second-judge survivor #15, run: its absolute `claims_path` half is no input, since 22d throws on it before any agent
(sample run: `Error sample: truth: claims_path ... is absolute`, 0 agent calls); the spelling half is 25i.

#### C-TRUTH-26 · `adopt` only fast-forwards, and refuses tool, spec and facts changes

Covers: R-TRUTH-11

**Predicate.** `adopt --root R --branch B …` exit 0: HEAD on the same branch at B's commit, no ref or remote ref
changed, untracked files kept, `adopted: true`. Exit 2, HEAD and tree unchanged: `tree_not_clean`
(C-TRUTH-24's reading, the spec-inspection report exempt); `not_fast_forward`; `branch_missing` (`--allow-missing`:
exit 0, `adopted: false`); `scripts_changed` when the net change HEAD→B (a rename counts both paths) touches a file at
any depth under a `--scripts-dir` inside R (every repeat; `./tools/` = `tools`; not `tools2`; read by its real path,
so a link from outside R to a folder inside R counts, as TG's own folder does), or under
TG's folder or its two tool folders inside R (real path), unless its own name is `test_*.py`;
`spec_changed` for a `--protect` file (every repeat; removal too); `facts_changed` when the facts at B differ from
`--facts-sha` S, or for `none` from the facts at HEAD (absent is a value); `usage` for one half of that pair or a
blank S. **Scope** `adopt`. **Evidence** E4.
**Rows.** 26a B one or two commits ahead → adopted; 26b under `--scripts-dir tools`: an edit, add, remove, move-out,
nested file, `my_test_x.py`, `test_notes.txt`, `test_data/x.py`, either of two repeats, an edit in an earlier commit → `scripts_changed`, and
the same edit under a `--scripts-dir` link kept outside R that points at `tools` → `scripts_changed`; `test_x.py`,
`sub/test_y.py`, `tools2/x.py`, an undone edit, a dir outside R, an edit elsewhere with that link → adopted; 26c a
layout copy in R (or by link), no flag: any tool folder, new modules → `scripts_changed`; a test file, a file
elsewhere → adopted; 26d a `--protect` file edited or removed, either of two → `spec_changed`; 26e `--facts-sha none`
with facts added at B, sha ≠ S → `facts_changed`; sha = S, `none` with equal or absent facts → adopted; 26f diverged
→ `not_fast_forward`; missing → `branch_missing`, with `--allow-missing` → `adopted: false`, nothing else waived; 26g
24g's tree states, but the report of another slug (`docs/inspections/other-spec-inspection.md`, dirty) is exempt too
→ adopted (adopt names no slug); 26h half a pair, a blank S → `usage`; 26i remote refs equal; 26j B changes a
tracked file that holds an uncommitted local edit adopt ignores (`.truth/x.txt`, the inspection report) → exit 2
(any `<token>: <detail>`), HEAD, refs and the file's bytes as before; 26k B adds a path that exists locally as an
ignored file (an ignore rule hides it) or as an untracked one → exit 2 (any `<token>: <detail>`), HEAD, refs and the
local bytes as before, never `adopted: true` (the predicate's "untracked files kept"; §4 item 8(d)); 26l an absolute
`--facts` whose real path lies outside R, once with `--facts-sha none` and once with a sha → exit 2, `error` starting
`inputs_outside:` naming it as given, HEAD, refs and the worktree bytes as before; an absolute `--facts` inside R
reads as its repo-relative path (adopted; `facts_changed` when B changed it) (§4 item 11(b)); 26m a `--facts` in a
sibling folder of R whose name starts with R's name (an absolute path with `--facts-sha none`; `../<rootname>-x/facts.json`
with a sha) → exit 2, `error` starting `inputs_outside:` naming it as given, HEAD, refs and the worktree bytes as before;
26n a relative `--facts` through a link inside R (committed, the tree clean) to a folder outside R, once with `--facts-sha
none` and once with a sha → the same refusal, so a link that leaves the root counts for `adopt` as for `drive` (§4
item 11(b)).
**Tautology.** Each refusal checks HEAD unchanged; a merge, reset, moved ref, push or lost edit reads red. The sweep
after the build plants what a scratch TG cannot show: a rename read by its new path alone (26b move-out); the first
or the last of two repeated flags winning (26b, 26d); a name match that crosses `/` or finds `test` anywhere (26b:
`test_data/x.py`, `my_test_x.py`, `test_notes.txt`); a prefix match on the folder name (`tools2`); a fixed
list of tool file names (26c new modules); a tool folder read from an unresolved link (26c) or a `--scripts-dir` spelled by its link (26b); a net diff read per
commit (26b: an earlier commit's edit, an undone edit); `--allow-missing` waiving another refusal (26f); a half pair
taken (26h); an exemption wider than the spec's: any name that starts with `.truth`, any file under
`docs/inspections/`, the whole tree (26g), or narrower: one slug's report alone (26g); a move forced over an ignored
local edit (`checkout -f`, `reset --hard`) that answers `adopted: true` (26j). Each reads red on the row named.
**Pinned (second-judge survivors #6, #7, #8; spec R-TRUTH-11 adopt).** (a) Adopt takes no slug, so every file named
`*-spec-inspection.md` directly under `docs/inspections/` counts as the spec-inspection report and never refuses
`tree_not_clean`, whatever its slug; any other file under `docs/inspections/` still refuses (26g). (b) A
`--scripts-dir` is read by its real path, every link resolved, on both sides of the "inside R" test: a link from
outside R to a folder inside R is that folder, and an edit under it is `scripts_changed` (26b; loophole 17). (c) A B
that changes a file holding a local edit adopt ignores (the report, a file under `.truth/`) is a refusal: exit 2 with
some `<token>: <detail>` (the token is not pinned), HEAD, every ref and the file's bytes as before, and never
`adopted: true`; the move is `git merge --ff-only`, never forced (26j).

#### C-TRUTH-27 · Step 6: four checker rows in order; the first failure ends the run

Covers: R-TRUTH-13, R-TRUTH-11

**Predicate.** After the child returns, the next truth call is one adopt line: `--root` args.repo, `--branch
truth/<child_slug>-review`, `--scripts-dir` exactly `<truth.scripts_dir>` and `<gate_scripts_dir>`, `--protect`
exactly args.spec and each design doc (a changed file under another scripts dir ends `scripts_changed`; a protected
file the child rewrites, as the claims doc or the map, ends `spec_changed`), no `--allow-missing` or `--facts`; then
checker-mode drive lines claim, test, review, handoff in order, each with C-TRUTH-23's flags, none with `--force`,
`--resume-only`, `--input` or `--model`; every one a truth call (§0.1). The last answer per phase becomes its entry.
The first answer with `exit` ≠ 0 (1 or 2, `inputs_missing:` too) or void ends the run: `stopped_at` = its phase, no
later TG line, a void entry's `error` `no_driver_answer`. All four pass or skip → `stopped_at: null`. A void plan or
adopt answer (no JSON, a wrong `phase`, `exit` ≠ `process_exit`, or exit 0 without `branch`, `head`, `child_slug`,
`claims_model` / `adopted`) → `stopped_at: 'claim'`, entry `no_driver_answer`; plan exit 2 → entry `plan_failed:
<token>`, no child; adopt exit 2 → `adopt_failed: <token>`, no checker drive. It never throws after its first agent
call. **Scope** step 6, plan and adopt answers. **Evidence** E3.
**Rows.** 27a all pass, all skipped, claim hit then pass, paths from `truth`; 27b exit 1 at each phase (test: spec
line); 27c exit 2 at each phase, also as `inputs_missing:` / `map_invalid:`; 27d claim void in each form, one form per
later phase; 27e claim `phase: "drive"` exit 2 → `'claim'`, not void; exit 1 → void; 27f plan void in each form,
`tree_not_clean` after a claim hit; 27g adopt `scripts_changed`, adopt void in each form; 27h no row throws; 27i a run with no `truth.id_pattern` and no
timeout → no drive line (probe or checker) holds `--id-pattern` or `--timeout`; with `id_pattern` given the lines may carry
`--id-pattern` with that value alone (the pin of C-TRUTH-23). 27b also holds, at every phase (claim, test, review, handoff), an answer with `exit` 1 and
`status: "pass"`, and one with `exit` 1 or 2 beside `ok: true`, `skipped: true` or both together (six answers per phase): it ends
the run there like any `exit` ≠ 0, whatever the `status`, `ok` and `skipped` read; `exit` alone decides. Fifth-judge round
(§4 item 10(c)): `exit` alone decides, whatever `ok`, `skipped`, `status` or `error` read, alone or together, at every phase: 27b
holds, at claim, test, review and handoff, `exit` 1 and `exit` 2 each beside `ok: true`, `skipped: true` or both, each with `status:
"pass"`; `exit` 2 beside `status: "pass"` alone; one answer with `ok`, `skipped`, `status: "pass"` and `error: null` together at
`exit` 1 and at `exit` 2; and `exit` 3 and `exit` -1 (`process_exit` the same), plain and with every pass field: each ends the run
there.
**Tautology.** 27b asserts the later lines absent: a `stopped_at` that goes on reads red; 27d, 27f and 27g assert one
agent per line: a retry of a void answer reads red. 27i kills a made-up `--id-pattern` on the claim line, one that
respells the given pattern, and a `--timeout` on the probe or the checker lines (second-judge survivor #12). 27b's
`exit_1_status_pass` variants kill a step 6 that reads `status` in place of `exit`, or ends the run only when both fail
(second-judge round 2, survivor #2; the claim does not say what exit 0 with a failing `status` does, so no row pins it).
Round 3, survivor #3: its `test_exit1_ok_true`, `test_exit1_skipped_true` and `claim_exit1_all_pass_fields` variants kill a
step 6 that stops only when `ok` or `skipped` is not true beside the `exit` (fail-open); `ok`, `skipped` and `status` never
decide (runs: reference 0 problems; the three plants read red on their variant).
Fourth-judge round, survivor #2: 27b names the whole range, every phase × `exit` 1 or 2 × `ok`, `skipped` or both
(`<phase>_exit<1|2>_<ok_true|skipped_true|ok_and_skipped_true>` variants), so a step 6 that reads `ok` or `skipped` beside `exit`
at one phase, or only for `exit` 1, or only for one key, reads red (runs: reference 0 problems; the eight judge plants
`ok` at review, handoff and claim, `skipped` at review, handoff and claim, both at test, and `exit` 2 with `ok` all read red).
Fifth-judge round, survivors #1 and #4: 27b's added variants (`<phase>_exit<1|2>_<ok_true|skipped_true|ok_and_skipped_true>_status_pass`,
`<phase>_exit2_status_pass`, `<phase>_exit<1|2>_all_pass_fields_error_null`, `<phase>_exit3`, `<phase>_exit_minus1` and each with every
pass field) kill a step 6 that trusts `ok` with `status` `pass`, at any phase, or `status` `pass` at `exit` 2, or every pass field
with `error` null, or that treats only `exit` 1 and 2 as a fail (an `exit` of 3 or -1 goes on) (runs: reference 0 problems; the
eight judge plants for #1 and #4 read red on their variants). Survivor #6: 27a also reads the `--protect` count (the spec protected
twice reads red).

#### C-TRUTH-28 · A child throw is caught, its facts hash read, and the probe fails closed once

Covers: R-TRUTH-13

**Predicate.** When `workflow()` throws message E (any throw counts: an empty message, or a rejection with `undefined`, still sets
`child_error` to a string and the post-throw adopt line): `child_ran` true; `child_error` = E's first 2000 characters; H =
the hex of E's tail ` [facts-sha256: <64 hex>]` (E ends on it; lower-case hex only), read before the cut, else `none`; the next truth
call (§0.1) is adopt with C-TRUTH-27's flags plus `--allow-missing --facts <facts_path> --facts-sha H`; then the
checker-mode drives in order, the first that does not pass naming `stopped_at`; every path on the adopt line and the drive lines
after a throw (`--protect` args.spec and each design doc, `--scripts-dir` truth.scripts_dir, `--root` args.repo, `--facts`
truth.facts_path, the truth paths on the drive lines) holds the spelling as given, with or without a facts tail (§4 item 9(a)); four passes → `stopped_at:
'handoff'`, `child_error` set; adopt exit 0 with `adopted: false` → the drives still run. **Scope** step 6 after a
child throw. **Evidence** E3.
**Rows.** 28a E = `boom [facts-sha256: <H>]`, review fails → `--facts-sha <H>`, `'review'`; 28b no tail → `none`; 28c
2500 characters ending in the tail → `child_error` of 2000 characters, `--facts-sha <H>`; 28d tail `XYZ`, 63 hex
digits, upper-case hex, tail not last, no blank → `none`; 28e four passes → `'handoff'` (spec line); 28f post-throw adopt `adopted:
false` → the four drives; 28g `facts_changed` → `'claim'`, `adopt_failed: facts_changed`; 28h `threw` null throughout; 28i E empty,
and a throw of `undefined` → four passes → `'handoff'`, `child_error` a string, adopt holding `--allow-missing --facts-sha none`;
28j E = `boom [facts-sha256: <H>]` with `facts_path` `docs//specs/./acme-review-facts.json` → the adopt's `--facts` holds that
spelling as given (C-TRUTH-25's rule; §4 item 7 reading (h) and item 9(a): truth paths and args paths pass on as given, never
respelt), `--facts-sha <H>`; 28k E = `boom [facts-sha256: <H>]` with, one variant each, `args.spec`, `args.design`
(one doc; two docs with the second respelt), `truth.scripts_dir` with a trailing slash, `args.repo` with a trailing slash, and the
`claims_path`, `map_path`, `fixtures_dir` and `handoff_path` respellings of 25i → the adopt line and every drive line hold the
spelling as given; 28l E = `boom` (no tail, `--facts-sha none`) with `truth.facts_path` `docs//specs/./acme-review-facts.json` and
the same variants as 28k → the same; 28m E = `boom [facts-sha256: <H>]`, then a checker that does not pass at claim, test or review
(plain `exit` 1 at claim and at test; at claim, test and review, `exit` 1 beside `ok: true`, `skipped: true`, `status: "pass"` or
all of them with `error: null`, `exit` 2 plain and with every pass field, `exit` 3 and `exit` -1) → `stopped_at` = that phase, no
later TG line, `child_ran` true, `child_error` cut; no handoff variant, since after a throw the run ends `'handoff'` whether the
last checker passes or fails, so a build that goes on there ends the same (§4 item 10(c)). 28k and 28l carry nine more variants
from 25i (three design docs, leading `./`, inner `//`, two trailing slashes, a design doc given twice or equal to the spec): the adopt
line after a throw holds the spelling as given and the `--protect` count (§4 item 10(a)), and every line's program word reads
`args.repo` as given (§4 item 10(b)).
**Tautology.** 28e kills "four passes after a throw read clean"; 28c a tail read after the cut; 28i an empty message read as
no throw, and a catch that reads `e.message` of `undefined`; 28d upper-case hex read as a digest (second-judge
survivors #9, #14); 28j kills a `facts_path` collapsed on the post-throw adopt alone (round 3, survivor #2; run: reference 0
problems, the plant reads red). Fourth-judge round, survivor #1: 28k kills `args.spec`, each design doc (the second too),
`truth.scripts_dir`'s trailing slash or `args.repo`'s trailing slash respelt on the adopt line after a throw only, and 28l kills
`truth.facts_path` (or `args.spec`) respelt on that adopt line when the message has no tail (28j reads only the tail case) (runs:
reference 0 problems; the five judge plants and the design-second plant read red).
Fifth-judge round, survivor #2: 28m kills a step 6 that stops at a failing checker only at review or only for a plain `exit` 1 once
a child threw (`ok`, `skipped` or `status` read as a pass, `exit` 2, 3 or -1 gone on, a plain failure at claim or test gone on).
Survivors #3, #5, #6, #7: 28k and 28l's added variants kill the path respellings, the dedupe and the program-word squeeze on the
adopt line and the drive lines after a throw (runs: reference 0 problems; each plant reads red on its variant). Survivor #4's
`exit` 3 and -1 sit in 28m too. A plant that goes on at handoff after a throw (`n8_step6_fail_at_handoff_after_throw_goes_on`)
stays alive on purpose: the run ends `'handoff'` either way, so it differs from the reference in no reading the claim names.

#### C-TRUTH-29 · The child writes the facts by script and commits them before it throws

Covers: R-TRUTH-12

**Predicate.** With `gate_scripts_dir` set: no `facts_path` → a throw before any agent call. Right after the
re-check answers, and again right after the judge answers, the child sends a writer prompt (`facts --root <review
worktree> --facts <facts_path> --slug <its slug> --claims <claims path> --map <map path> --base <base> --facts-json
<J>`, J one shell word), then, in a later prompt of its own, a commit prompt. The commit prompt names the review
worktree and holds two commands, each ending its line or a shell operator: `git add <facts_path>` (that file alone) and
`git commit -m "docs: review facts for <slug>"` (without `-a`, naming no other path). J parsed = {models: {claims,
tests, review: the models that wrote them; recheck, equivalents: the models that answered}, independence_ok: the
child's own flag, as its result prints it (base's formula: no review model, a `+` list, is the claims author's or the
tests author's, and no re-check entry is toothless), recheck: {changed, entries: the re-check's entries}, equivalents:
{checked, survivors, equivalent} of the judge's answer}, with `equivalents` and `models.equivalents` null in the first
J. The CONTRADICTS throw follows the first commit, the survivors throw the second. A writer answer that is missing, has
exit ≠ 0, or whose `models` (a key missing, extra or changed; key order aside) or four lists differ from the child's own
→ a throw starting `facts: `, no commit prompt after that writer prompt, and ahead of the CONTRADICTS or survivors throw
the same run would reach.
**Scope** the child with `gate_scripts_dir`. **Evidence** E3.
**Rows.** 29a no `facts_path` → throw, zero calls; 29b CONTRADICTS: writer, commit, throw; no judge, no handoff;
29c survivors: writer, commit, judge, writer, commit, throw; no handoff; 29d clean: both writes and commits, then the
handoff; 29e writer exit 2 in 29b → `facts: `, no commit; 29f an echo with another `contradicts` → `facts: `, no
commit; 29g J's entries equal the stub's (claim, verdict, test_can_say_no), and a toothless entry turns the flag
false. Every commit prompt of every row goes through the commit check above. Extensions (fixture rows with a `-`
suffix): 29b-fallback the spec's own pass/fail run (the first re-check model answers nothing, the alternate gives a
CONTRADICTS entry); 29d-unchanged a re-check that finds the claims doc unchanged (J `changed` false, no entries);
29d-models-order both echoes name the models in sorted key order, no throw; 29e-lists, 29e-2 the exit alone decides, at
write 1 and at write 2 (the echo still names the child's own models and lists); 29e-surv 29e-2 with a judge survivor:
`facts: ` wins over the survivors throw; 29e-null, 29e-null2 a writer relay that answers nothing at write 1 and at write
2; 29f-models, 29f-models-extra, 29f-invented, 29f-toothless, 29f-survivors, 29f-bare an echo that differs in `models`
(a changed or an extra key), in `invented`, in `toothless`, in `survivors` (write 2), or that holds only `ok`, `exit`
and `phase`; 29g-review-tests, 29g-review-claims 29d with the tests author, then the claims author, as `review_model`:
J's flag false and the result prints the same flag, `models.review` names the reviewer (with the claims author the
re-check and the judge answer from `fable`).
**Tautology.** J compares with the stub's own answers (R17), so an agent-written or trimmed J reads red; 29e and 29f
put the check before the commit. The commit prompt is read by the test's own shell split (never the stub's): a commit
in the repo root, of the whole tree (`-A`, `-a`, a second path) or under another message reads red. The order of an
echoed list is left open (R-TRUTH-06 names none), so every row lists names in the entries' order and a sequence
compare and a set compare both read green; a JSON object has no key order, so 29d-models-order reads red on a compare
of the models' text. A flag without the reviewer clause for the claims author, for the tests author or for both
(toothless alone), a result that prints another flag than J records, and a re-check model recorded as the claims
author each read red in a 29g-review row.

#### C-TRUTH-30 · The child names the model that answered the re-check and the judge

Covers: R-TRUTH-12

**Predicate.** With or without `gate_scripts_dir`, the model recorded for the re-check (J's `models.recheck`, the
result's `claims_recheck.model`, the re-check log line) and for the judge (J's `models.equivalents`, the result's
new `equivalents_judge.model`, the judge log line) = `opts.model` of the agent call that returned that answer.
**Scope** the child's re-check and judge. **Evidence** E3.
**Rows** (claims by `model-c`, tests by `model-t`, `review_model` `model-r`, so both try `model-c`, then the child's
fixed fallback `opus`): 30a `model-c`'s re-check answers nothing, `opus` answers → `claims_recheck.model` `opus`,
the log line `claims-recheck (opus)…`, J `models.recheck` `opus`; 30b the judge likewise → `equivalents_judge.model`
`opus`, J `models.equivalents` `opus`; 30c no fallback → `model-c` everywhere; 30d 30a without `gate_scripts_dir`;
30d-judge 30b without it; 30e `review_model` `model-c` (the claims author), so both try `fable` first and `fable`
answers → `fable` in the result, J and the log lines.
**Tautology.** 30a's stub answers only for `opus`, so a hard-coded first choice reads red. 30e's stub answers only
for `fable`, so a record that names the claims author, not the model that answered, reads red.
**Today.** 30a reads `model-c`; `equivalents_judge` has no `model`: red.

#### C-TRUTH-31 · Given `test_command`, the child's handoff uses it and locks map-named tests only

Covers: R-TRUTH-12

**Predicate.** With `test_command` T, the handoff prompt's command, run as the prompt says against a temp git repo
standing in for the review worktree W, makes both pytest calls with `--rootdir W` and every word of T (the quiet words
`-q`, `-qq`, `--quiet` excepted: the child's script folds them into the one `-q` it adds), and writes a
handoff whose `test_command` = T byte for byte (spaces, quotes and a trailing `# note` kept) and whose `test_files` =
the final test files the child's own test-file rule keeps: every `test_*.py` and `*.test.js` file the review lists and
no conftest, helper, claims doc or fixture (the map-named set when the final claims check is ok). Without T: today's
command and file list. **Scope** the child's handoff step. **Evidence** E3 (the prompt); E4 (the handoff and the shim
log of the real run).
**Rows.** 31a T = `pytest -q tests/test_acme.py` with the pytest shim → two log lines, each with `--rootdir` then W;
the handoff's `test_command` = T (spec line); 31b `final_test_files` [tests/test_acme.py,
fixtures/known-bad/C-ACME-01.json] → `test_files` = [tests/test_acme.py] (spec line); 31c no T → the base child's
command for the same files. Extensions (fixture rows with a `-` suffix): 31a-gate 31a with `gate_scripts_dir`;
31a-quoted a T with leading and trailing space, double spaces, `-k 'C_ACME_01 or C_ACME_02'` and a trailing note →
`test_command` = T, both calls hold `-k` and its expression; 31b-files the review lists tests/test_acme.py,
tests/test_review.py, web/acme.test.js, tests/conftest.py, tests/helper.py, the claims doc and a fixture, the tests
author lists tests/test_acme.py alone → `test_files` = the first three (W's map names those three).
**Tautology.** 31b's fixture path is what today's child locks as a test file; the run is real, so naming `--rootdir`
in a prompt without passing it reads red. A T cleaned of its spaces or its note, a T whose quotes break the shell
word, a rule that keeps `.py` files only or `tests/` only, one that lists the helper files or the first file alone,
and one that reads the tests author's list each read red. The order of `test_files` is left open (the spec names
none), so rows compare sorted paths.

#### C-TRUTH-32 · Carried names from the base facts reach the re-check and the judge

Covers: R-TRUTH-12

**Predicate.** With `gate_scripts_dir` set the child reads the facts through `git show <base>:<facts_path>` (absent
= none); the re-check prompt holds every name of that file's `recheck.contradicts`, `recheck.toothless`,
`carried.contradicts` and `carried.toothless`, also when the review left the claims doc alone; the judge prompt
holds every name of its `equivalents.survivors` and `carried.survivors`, each with its `input`, `breaks` and
`kill_row`. No other copy of the file stands in. **Scope** the child's re-check and judge prompts. **Evidence** E3.
**Rows.** 32a base facts: contradicts [C-ACME-09 e15, claims §0.4], carried.toothless [C-ACME-01], survivors [M7]
(I7, B7, K7), carried.survivors [M9] (I9, B9, K9); the review leaves the claims doc alone → the re-check prompt holds
the three names, the judge prompt M7, I7, B7, K7, M9, I9, B9, K9; 32b base facts absent → none of them, no throw;
32c a prompt asking for the review branch's copy is answered with [X note] → `X note` in no prompt; 32d no
`gate_scripts_dir` → no base-read prompt. Extension (a fixture row with a `-` suffix): 32a-all all four claim lists
filled (`recheck.contradicts` C-ACME-09 e15 and claims §0.4, `recheck.toothless` C-ACME-03 t1, `carried.contradicts`
C-ACME-04 c1, `carried.toothless` C-ACME-01) and the review changed the claims doc → the re-check prompt holds the five
names, the judge prompt the same eight words as 32a.
**Tautology.** The names exist only in the stub's base answer, so their presence proves the read; 32c kills a branch
read. Each of the six lists has a mutant that drops it (read red in the row that fills it), one that takes a
survivor's `input`, `breaks` and `kill_row` from the other list reads red, and one that reads the base file without
`gate_scripts_dir` reads red in 32d.

#### C-TRUTH-33 · Every child throw names the facts it last committed

Covers: R-TRUTH-12

**Predicate.** With `gate_scripts_dir` set every throw's message ends with ` [facts-sha256: <hex>]`, hex = the sha256
of the facts the child last wrote and committed in this run, or ` [facts-sha256: none]` when it committed none.
Without it no message holds `[facts-sha256:`, and the same input throws the same way as today. **Scope** every child
throw the spec names or today's child raises: the argument checks, the doctrine check, the claims authors, the
`test_units` checks, the tests phase (author, lanes, merge), both claims checks, the review (models, lanes, merge),
the run-command check, the spec check, the facts writer, the re-check, CONTRADICTS, the judge, the survivors check
and the handoff. **Evidence** E3 (stub digests); C-TRUTH-37 checks real bytes.
**Rows.** 33a the final claims check not ok (before any write) → `none`; 33b CONTRADICTS after write 1 (digest H1)
→ H1; 33c survivors after write 2 (H2) → H2; 33d a `facts:` throw at write 2 → H1, 33d-first one at write 1 →
`none`; 33d-base the base facts file holds `{` → a `facts: ` throw, `none`; 33d-commit the commit answer after write 1
names another file → a `facts: ` throw, `none`; 33d-commit-2 the same after write 2 → a `facts: ` throw, H1; 33e no
`facts_path` → `none`; 33f 33a without `gate_scripts_dir` → no tail. **The throw sweep** adds one row
per throw site before write 1 (each → `none`): `33a-target` (a missing arg), `33a-doctrine`, `33a-authors`,
`33a-unit-key`, `33a-unit-file`, `33a-unit-ids`, `33a-unit-dup`, `33a-unit-files`, `33a-lanes-tests`,
`33a-tests-merge`, `33a-tests-conflict`, `33a-no-test-file`, `33a-check1` (exit 2), `33a-check1-null`,
`33a-zero-claims`, `33a-review`, `33a-lanes-review`, `33a-review-merge`, `33a-review-conflict`, `33a-run-cmd`,
`33a-check2-null`, `33a-spec-null`, `33a-spec-findings`, `33a-recheck`; and two after a write: `33b-judge` (→ H1),
`33c-handoff` (→ H2). Each sweep row names a fragment of today's message (`throw_has`) and has a **plain half**
(`also_plain`): the same input without `gate_scripts_dir` throws the same way and its message holds no
`[facts-sha256:`.
**Stub for this claim.** A row may also name a lane label (`tests:<key>`, `tests-merge`, `review:<key>`,
`review-merge`) in its answers, and the C-stub then answers it from the row (null: that agent answers nothing), and may
patch one field of a named answer (the tests author's `test_files` or `run_command`) so a sweep row reaches its
check. A lane label no row names stays schema-filled as §0.3 says, so every other claim reads the stub as before.
**Tautology.** H1 ≠ H2 in the stub, so a constant or the first write's digest reads red; each site has its own row,
so a throw that drops the tail reads red in its row alone (the mutants strip one site at a time). **Two throws the
spec does not name, pinned to one reading** (a usage refusal beats a silent drop; R-TRUTH-12 change 1: "no commit
holds a file the child did not check"; claims §4.4: the digest is "kept once the commit prompt confirms"): (1) a base
facts file whose text does not parse as JSON → a throw starting `facts: ` before write 1 (the child reads the file
ahead of the re-check, whose prompt carries its names), so the tail is `none`; (2) a commit prompt whose sha256 answer
is not the digest the writer's echo gave → a throw starting `facts: `, and the failed write never counts as
committed: the tail is the digest of the last write the commit confirmed, `none` after write 1, H1 after write 2.
Rows `33d-base`, `33d-commit`, `33d-commit-2` check them; the stub gives a row's own bytes for the base read
(`base_facts_raw`) and a row's own sha answer for the commit after a write (`commit_sha`).
**Today.** 33f and every plain half hold; every other row is red.

#### C-TRUTH-34 · Without the new args the child behaves as at base, except the corrected model names

Covers: R-TRUTH-12

**Predicate.** Without `gate_scripts_dir` and `test_command`, each row's C-stub record of the built child equals
that of `truth-loop.workflow.js` at `b1de320` (read by `git show`): the same calls in order (label, model, prompt),
the same throws, the same `returned`, except `claims_recheck.model` and its log line on a fallback row and the added
`equivalents_judge.model`; every result key of base is present. **Scope** the child without the new args.
**Evidence** E3 (the base text is the oracle).
**Rows.** 34a a clean run; 34b a CONTRADICTS throw; 34c a survivors throw; 34d lanes (`test_units`); 34e a resumed
run (`claims_branch`, `claims_sha`); 34f a clean run and 34g a CONTRADICTS throw, each with `facts_path` named and no
`gate_scripts_dir` (no writer, commit or base-read prompt, no `[facts-sha256:` tail); each paired in its test with 29a
(red today).
**Tautology.** A differential against committed text, never against the build. A build that gates the writer,
the base read or the tail on `facts_path` instead of `gate_scripts_dir` reads red in 34f or 34g, one that requires
`facts_path` without the gate in 34a.
**Today.** 34a to 34g hold; the pair is red.

#### C-TRUTH-35 · The three tools keep their bytes; the plugin stays agnostic

Covers: R-TRUTH-14

**Predicate.** `claims_check.py`, `write_handoff.py` and `check_handoff.py` hash to this doc's header pins
(claims_check over this doc reports no `source_drift` naming them) and to the three digests the locked fixture of this
claim holds, so a tool edited together with its pin still reads red. `claim` runs the `claims_check.py` and `handoff`
the `check_handoff.py` that sit beside the gate's own real path, and parse what they print (`write_handoff.py` has no
checker that runs it). `python3 -I skills/pipeline/scripts/agnostic_check.py --root .
--deny ~/.config/truth-loop/agnostic-deny.txt` from the plugin root exits 0, with the built `truth_gate.py` among the
files it scans; and no text file under the plugin root holds an absolute machine path: a slash, one of `Users`, `home`,
`Volumes`, `private`, `opt/homebrew`, and a slash, with no word character, dot, tilde or hyphen before the first slash.
**Scope** the three tools and the plugin tree. **Evidence** E1 + E4.
**Rows.** 35a the test's own digests of the three tools = their header pins = the fixture's digests, and claims_check
over this doc reports no `source_drift` naming them; in a scratch copy of this doc and its pinned files, one byte
appended to a tool makes claims_check report `source_drift` `changed` for that tool and for no other, and the same
byte with the pin rewritten to match still differs from the fixture's digest; 35b the agnostic check exits 0 (a
missing, empty or comment-only deny list reads red), a probe deny list outside the tree, naming `import`, hits
`skills/pipeline/scripts/truth_gate.py`, and the test's own scan (no list needed) finds no machine path in any text
file, `truth_gate.py` among them; 35c paired: 05h, a garbage tool beside TG: `claim` beside a `claims_check.py` that
prints `oops` → exit 2 `claims_check_failed:`, `handoff` beside a `check_handoff.py` that prints `oops` → exit 2 (no
usable JSON; the spec fixes no token), each exit 0 beside the real tool in the same layout copy.
**Tautology.** The pins sit in this doc (R17), so the fixture's digests are the second oracle, and the byte-appended
copy is B_f for both; 35c proves a checker reads the tool beside it, and its real-tool control proves the layout copy
passes on its own. The deny list names words the owner chose, so the machine-path scan is the half no list can fake;
its B_f is a scratch tree with one path per root (one hit each) and lookalikes that must not hit (a relative path, a
URL, a longer folder name, a `__pycache__` file, a binary file, a symlink).
**Not claimed.** What the deny list holds: the owner keeps it outside the tree. Roots beyond the five (a Windows
drive, system folders) are not scanned.
**Today.** The digests and both clean scans hold; each is paired in its test with a half that needs `truth_gate.py`
(35a with 35c's claim case, 35b with the scan of the built script), and 35c is red: all three tests are red.

#### C-TRUTH-36 · After the retire commit: locked `--model` cases write rows, committed handoffs verify

Covers: R-TRUTH-14, R-TRUTH-09

**Predicate.** (a) The argv of `4i_checker_with_model` (`fixtures/known-bad/C-GATE-01.cli.json`) and of
`s_checker_mode_with_model` (`fixtures/known-bad/C-GATE-01.refuse-input.json`), expanded as their own tests expand
them, against the built GP → exit 0 or 1 and one new row whose `model` = the value passed (the jsonl record, and
`ledger.py log` in another process); the three resume-only lines that pass `--model`, `4i_resume_only_with_model`,
`r5_resume_only_with_model` and C-GATE-27's `i4_model_refused` (`fixtures/known-bad/C-GATE-27.resume-only.json`),
still exit 2 with an empty stdout and no row. (b) No JSON case under `fixtures/` with `--model` before `--` and
neither `--inspection` nor `--resume-only` expects a usage refusal; all five named ids exist; each of the two
re-pinned cases passes a non-empty `--model` and asserts that the new row's `model` reads that value; `CLAIM_LIST[("4i",
"usage")]` of `test_gate_phase_r4_cli.py`, read by `ast`, is base's 18-element entry without `checker --model`. (c)
`docs/specs/gate-phase-handoff.json` is version 1 with slug `gate-phase-r5` and base's 22 test-file paths, test
command and map path; `check_handoff.py --root <repo top>` on it → exit 0, `checked` 22, `"fixtures": "unlocked"`,
`claims_map` `"ok"`; its `test_ids` are the ids a fresh collection of those 22 files lists (the same set, no id
twice); each other committed handoff → exit 0. (d) The binding gate's full suite at the build tip: 0 failed, 0
errors, so every pre-existing test (C-HFX-11's handoff literal among them) stays green. (e) The retire commit edits
only what R-TRUTH-14 names. Byte for byte base's: the other 21 gate-phase test files; the other 99 `C-GATE-*`
fixture files (C-GATE-27's among them); the r4 test file outside its `CLAIM_LIST` statement; every other case and
key of the two re-pinned fixture files; `docs/specs/gate-phase-claims.md` but for the (s) and (4i) items of C-GATE-01
(its other paragraphs, and the words around those two items). That doc holds neither refusal text, and the claims
map's recorded digest of it is the digest of the doc as it stands.
**Scope** the gate-phase tests, fixtures, claims doc and map, and committed handoffs after the retire commit.
**Evidence** E1 + E4; (d) E3, the summary line the build review records.
**Rows.** 36a for each of the two re-pinned cases: its locked argv exits 0 or 1 and leaves one new row with that model
(jsonl and `ledger.py log` agree), after its resume-only partner refuses (exit 2, empty stdout, no row); a separate
36a test for the third twin, which has no checker-mode partner: the refusal, paired with the retire mark
(`CLAIM_LIST` lacks `checker --model`); 36b the search for a checker-mode `--model` refusal says NO on its own
known-bad samples and leaves its controls alone (a line refused for another fault, such as an empty, repeated or
multi-line value or a flag checker mode still refuses, is not this class), the pin check says NO on its own lazy
re-pin samples (no `record.model`, no `row_model`, a refusal expected), all five ids exist, each re-pinned case
asserts its model, the search finds nothing, and the `CLAIM_LIST` element is gone; 36c the version-1 handoff, then
`check_handoff.py` on it and on each other handoff, its `test_ids` against a fresh collection from the repo top, then
the retire mark and the handoff's r4 digest differing from base's; 36d every pre-existing test file collects, and five
selections pass, each at least the count it names (the two re-pinned cases with their partners, `i4_model_refused`,
the [gate-phase] case of C-HFX-07's committed-handoff test, C-HFX-11's handoff literal) with no failure, error, skip,
xfail or xpass, then the retire mark; 36e the base digests of every file the retire commit may not touch, the
claims-text check on the doc as it stands and its own self-check on ten edits of that doc (seven it refuses, three
inside the two items it allows), then the retire mark, the usage entry, the refusal texts gone, the doc's digest
moved and the map's source digest.
**Tautology.** (a) runs the cases' own argv, and the three resume-only lines are its refusal half: a GP that took
`--model` everywhere passes the checker cases and fails them. (b)'s existence check catches a re-pin that deletes a
case, and its pin check a lazy r4 re-pin: the locked r4 harness reads the model only when the case holds it, so a case
that dropped it stays green there (the refuse-input harness already expects no model when `row_model` is absent).
(c)'s fresh collection catches a rewritten handoff that drops an id (that test unlocks) or invents one (it locks
nothing): `check_handoff.py` compares neither. (e) alone reads files at base, against the digests the fixture holds,
because the committed handoff, which locks those bytes, is itself rewritten by the retire commit; its claims-text
oracle shows it can say NO by its own ten edits, and its last half reads the claims map's source digest, which
`check_handoff.py` never compares to the doc.
**Not claimed.** The rewritten gate-phase handoff's `baseline.failing` (the two re-pinned tests fail until the build
tip; the spec fixes no value); the words that replace the two refusal texts. (e) reads "only the cases, lists and
claims text named here" as: in the r4 test file, only the `CLAIM_LIST` statement may change; a retire commit that also
needs another statement there reads red until the build review amends this claim.
**Today.** 36a's checker cases are red (GP refuses `--model` in checker mode; the twin half holds), and the third
twin's test is red at the retire mark alone (the refusal holds); 36b is red (the search finds the two refusal cases);
36c, 36d and 36e are red at the retire mark, after their halves that read base's bytes hold: all seven tests are red.

#### C-TRUTH-37 · The loop: a finding a throw hid fails the next run's review row

Covers: R-TRUTH-13, R-TRUTH-06, R-TRUTH-07, R-TRUTH-12

**Predicate.** Scratch repo, real TG, GP and git, both workflows under stubs, commit prompts as real commits,
judgment agents canned: R-TRUTH-13's five steps. (1) Run N's re-check rules `C-ACME-09 e15` and `claims §0.4`
CONTRADICTS; the facts on `truth/<child_slug>-review` list both; the throw's tail = their sha256. (2) The post-throw
adopt fast-forwards; `stopped_at` is `'test'`. (3) Run N+1 resumes at tests with the claim row's model; its re-check
prompt holds both names. (4) The canned re-check names neither: `recheck.contradicts: []`, `carried.contradicts` =
both. (5) Claim skips, test passes, review fails with `carried_findings`, no checker-mode `drive handoff`,
`stopped_at: 'review'`. Likewise for survivor `M7`: its `input`, `breaks`, `kill_row` stand in run N+1's judge
prompt. **Scope** both workflows. **Evidence** E4 (LOG, `git show`), E3.
**Rows.** 37a the five steps; 37b the survivor case (N+1 judges `M2` only: `M7` stays carried); 37c N+2, nothing
changed: resumed at tests, both names handed on and carried, `stopped_at: 'review'` again (Y-1 fails closed); 37d
N+1's re-check answers six entries that resemble a name (`C-ACME-09 e150`, `c-acme-09 E15`, …): both stay
carried; N+2's exact `C-ACME-09 e15` drops that name alone.
**Tautology.** Every row read is real, every facts file a real commit; dropping the base read, the exact-name rule or
the carried finding turns a step green.

---

## 2 · Loophole register (how a build could fake green, and which claim stops it)

| # | Loophole | Stopped by |
|---|---|---|
| 1 | Exit-only checks pass today: `python3` exits 2 for a missing script | C-TRUTH-01 |
| 2 | A checker trusts the `--input` list it was handed | C-TRUTH-03 |
| 3 | An agent shortens the list or names a row's model | C-TRUTH-01, -18, -19, -23, -27 |
| 4 | Red-today ids from the child, the handoff or an agent | C-TRUTH-09, -16 |
| 5 | Tests run in the real tree, reading `.git` or writing files | C-TRUTH-04, -08 |
| 6 | A claim red by any failing test of its file, or by a substring id | C-TRUTH-09 |
| 7 | An empty collection reads clean | C-TRUTH-07, -09 |
| 8 | Facts lists chosen by an agent, or hand-edited | C-TRUTH-10, -13, -29 |
| 9 | A stale facts file names an author | C-TRUTH-13, -19 |
| 10 | Carry-forward reads the run's own first write, or folds case | C-TRUTH-12, -32 |
| 11 | A carried finding dropped without a new judgment | C-TRUTH-12, -37 |
| 12 | A child throw read as a clean run | C-TRUTH-28 |
| 13 | An author's facts file swapped in after a throw | C-TRUTH-26, -28, -33 |
| 14 | Reviewer equal to an author behind case, spaces or `+` | C-TRUTH-14 |
| 15 | A version-1 handoff passes | C-TRUTH-15 |
| 16 | Handoff ids written by hand | C-TRUTH-16 |
| 17 | adopt brings in an edited gate tool, spec or design | C-TRUTH-26 |
| 18 | A phase runs after a failure, or the workflow throws past `stopped_at` | C-TRUTH-27 |
| 19 | `--model` turns a fail into a pass, or sticks to later rows | C-TRUTH-17 |
| 20 | A map hand-edited with its `hash` kept | C-TRUTH-06 |
| 21 | A sibling tool edited to make a checker pass | C-TRUTH-35 |
| 22 | Existing tests weakened or deleted | C-TRUTH-36 |
| 23 | GP's silent usage refusal read as a void answer | C-TRUTH-20 |
| 24 | A fallback model reported as the first choice | C-TRUTH-30 |
| 25 | A child given `test_command` locks a fixture as a test file | C-TRUTH-31 |
| 26 | A truth command sent to a second agent, or a flag, word, `--protect` or `--scripts-dir` that makes the script answer `usage:` or adopt end `scripts_changed` / `spec_changed` | C-TRUTH-23, -25, -27 |
| 27 | A run without `truth` that gains a phase title, agent or key | C-TRUTH-21 |
| 28 | A guard that reads `author_models` `[]` or a non-list as "no menu", so the child's fallback picks the reviewer | C-TRUTH-22 |

## 3 · Out of scope
- The spec's non-goals: everything after the handoff, the tier knob, sign-off, the trail lint, `item` rows, stages
  inside the pipeline, `stop_after`, lanes through the pipeline, other runners, the fixture-swap proof, which checker
  wrote a resumable pass row, tests that read git state, `.truth/` or ignored files, judging whether a test asserts
  its claim.
- Real model behaviour (the stubs carry the agents): it stays with the dogfood run.
- A scratch folder left when the driver kills a checker at its timeout (the spec allows it).
- Inspection items no claim asserts: Y-1 (37c shows only that its stall fails closed), Y-2, Y-3 to Y-7, Y-10 (a) to
  (e); Y-9 binds only through C-TRUTH-36 (d).
- Points the spec leaves open: a repeated single-value flag, a runner named by absolute path, a linked folder under
  the fixtures folder, extra keys in a facts file, the token for a relative `--root`; blanks after a throw's tail
  bracket; a falsy optional `truth` value; Unicode line separators in `test_command`; the relay agent's model, effort and label; whether
  the four probes run in parallel.
- The plugin's own `.truth/ledger.jsonl`: tests use scratch ledgers only.

## 4 · Open questions for the owner (the owner confirms, doctrine step 2; each with the default these claims assume)
1. **An earlier facts file that exists but is invalid** (at `--base`, or on disk): refuse, or carry nothing? Default:
   refuse with `facts_invalid`, write nothing (12l); carrying nothing would drop every earlier finding unseen.
2. **What "single-line" means for a model name.** Default: no character at which `str.splitlines()` splits (11c,
   13c, 17e), the driver's own rule, so no name a valid facts file holds can trip a silent driver refusal.
3. **Where `drive` finds the driver.** Default: `gate_phase.py` in truth_gate.py's own real folder, run as a
   process, never from PATH (the DS rows of C-TRUTH-18 and -20).
4. **Where the child gets the digest its throws name** (Y-8). Default: R-TRUTH-06's stdout gains `sha256` of the
   bytes written, kept once the commit prompt confirms; these claims assert only the value (C-TRUTH-33, 37a).
5. **`drive --resume-only --force`.** Default: drive refuses it itself (`usage:`, 20c): R-TRUTH-10 promises that no
   driver usage refusal reaches a relay, and dropping either flag would drop input silently.
6. **A malformed `truth.author_models`** (`[]`, a non-list, non-string or blank entries). The spec names no throw.
   Default: the child's own rule gives the menu (a non-empty array, else `fable` and `opus`), so `opus` or `fable` as
   `review_model` with `[]` or a non-list throws (22c); a build that rejects the malformed value throws too, and both
   read green. Nothing else is asserted for it.
7. **Points the spec left open that the kill rows pin** (the second judge, R18, found two legal builds that answer
   differently; each row below pins the default named, and the owner may change any of them):
   (a) facts lists keep J's entry order and repeats, in the file and in the echo (10j); (b) a reviewer-side finding
   names only the part that matched, never the whole review string (14n, 14o, 14p); (c) with two bad probes the first
   in probe order names the stop (23g); (d) a step-1 stop keeps the earlier hits' entries and none after the stop
   (23h); (e) drive lines carry `--timeout` and `--id-pattern` only as C-TRUTH-23 and -27 list them (27i); (f)
   `--test-command` reaches the relay as one word that a POSIX split gives back byte for byte (23i); (g) upper-case
   hex in a throw's tail reads as `none` (28d); (h) `truth` paths pass on as given, never respelt (25i); (i) an
   optional drive flag with no value is exit 2 `usage:`, never dropped (20h); (j) a flag the phase's checker does not
   take is exit 2 `usage:`, never dropped (18j).
8. **More points the review and the kill rows pin** (the different-model re-check found them outside item 7; the same
   rule holds: each row pins the default named, and the owner may change any of them): (a) a `--base` that names no
   commit is exit 2, never read as an absent file (12m); (b) adopt takes no slug, so every `*-spec-inspection.md`
   directly under `docs/inspections/` stays exempt from `tree_not_clean`, while plan exempts only its own slug's report
   (26g against 24g); (c) a `--scripts-dir` reads by its real path, so a link from outside R to a folder inside R counts
   (26b); (d) a fast-forward over a file that holds an ignored local edit refuses (exit 2, any token), never forced
   (26j); (e) an empty or `undefined` child throw still counts as a throw: the four drives run and `child_error` holds
   a string (28i); (f) a base facts file that does not parse, or a commit answer naming another digest, throws
   `facts: ` with the tail of the last confirmed write (33d-base, 33d-commit, 33d-commit-2); (g) the system temp folder
   means the folder `TMPDIR` names, so a scratch folder made under a fixed folder elsewhere breaks C-TRUTH-04, removed
   or not (04m for test and handoff, 04n for the claim phase).
9. **Points the round-3 kill rows and the fourth judge pin** (the round-4 re-check found 25i and 28j wider than the
   words of 7(h); the same rule holds: each row pins the default named, and the owner may change any of them): (a)
   7(h) reaches past `truth`: `args.repo`, `args.spec` and each `args.design` entry also pass on as given, never
   respelt, on every line that carries them (plan, drive, the adopt line with or without a throw), and the gate's
   scripts folder stays `args.repo` + `/` + its scripts dir verbatim, the base workflow's own rule, so a trailing slash
   on `args.repo` gives `//` (25i, 28k, 28l); (b) a design value given twice, or equal to the spec, gets one
   `--protect` per occurrence, as the base emits it, never deduped (no row: neither build reads wrong under the
   claims); (c) a phase word matches only the exact words `claim`, `test`, `review`, `handoff`: another case, padding,
   a prefix, a plural and the word `drive` all stay unknown phases (20d).
10. **Points the fifth judge pins** (round 5 ran on a frozen set; (a) to (c) only carry rules items 9(a), 9(b) and
   C-TRUTH-27 already state onto the lines the judge found unread; (d) went to the owner as a pick, and on 2026-11-16 the
   owner picked the sweep (see (d)); each row pins the default named, and the owner may change any of
   them): (a) section 0.1's "`--protect`: once per value" means once per occurrence in
   [`args.spec`, ...`args.design`], item 9(b)'s count: `args.spec` gets exactly one `--protect` of its own, a design
   value given twice gets two, a design value equal to the spec gets one beside the spec's; 9(b)'s "no row" gives way to
   a count read on the adopt line (25i, 27a, 28k); (b) item 9(a)'s verbatim scripts folder reaches the TG program word:
   every TG line runs `<args.repo>/<scripts dir>/truth_gate.py` with `args.repo` as given, so a trailing slash shows
   `//` there too (25i, 28k, 28l); (c) C-TRUTH-27's bracket "(1 or 2)" names the exits the gate gives; any `exit`
   other than 0 (3, -1, any number) ends the run the same way, whatever `ok`, `skipped`, `status` or `error` read,
   alone or together, at every phase, before a throw and after one (27b, 28m); (d) the phase word counts only as the
   first word after the `drive` subcommand: a phase word after flags, after a helper word or after the word `drive`,
   or given as `--phase <word>`, leaves that first word an unknown phase; the 20d rows sample each such shape per phase
   and flag set; the owner picked a generated sweep beside them (2026-11-16): one 20d test feeds `drive` a generated
   list of near-miss words per phase (case, padding, cuts, suffixes, punctuation) and each must answer usage, exit 2,
   no driver run; it lands as its own step after the slice-2 build, and the samples stand until it does (20d).
11. **Owner picks after the build** (2026-11-16: the build review and the test author left these open; the owner
   picked each default in one selector, with a before/after example each; each row pins the pick): (a) a test command
   may bundle `-m` into an interpreter flag word, read the way Python reads it: `python3 -Bm pytest t.py` and
   `python3 -mpytest t.py` pass the runner rule of C-TRUTH-07(a); a `c` inside a bundle still refuses (07k);
   (b) `--facts` stays inside the root for `drive claim`, `drive test` and `adopt`, as it already does for `review`
   and `handoff` through the input list: in checker mode a `--facts` whose real path lies outside the root (an
   absolute path outside it, or a relative name through a link that leaves it) answers exit 2 `inputs_outside: <the
   name as given>`, with no driver run and no ledger row (`drive`), and nothing merged (`adopt`); resume-only still
   never refuses on facts (C-TRUTH-19); an absolute `--facts` inside the root reads as its repo-relative path, as
   before (C-TRUTH-19, -26); (c) a resume probe answer with `exit` 0, `skipped: true` and `ok: false` (every other
   field a hit's) counts as void, so the run ends with `no_driver_answer` there (C-TRUTH-23); (d) section 0.1's
   "fresh" also asks that every map-named test file sit in `bound.tests`, the reading C-TRUTH-13's `facts_stale`
   already gives: a test file the map gained after the facts makes `drive test` add no `--model`, its row blank
   (C-TRUTH-19).

## 5 · Tests, fixtures and the claims map
Test ids cite their claim in the id after the file part (`test_C_TRUTH_05_b_one_covers_line_deleted`) and in a
docstring tag (`@claim C-TRUTH-05 · 05b`), as R-TRUTH-05 step 5 reads them. Each claim's known-bad cases live in
`fixtures/known-bad/C-TRUTH-NN.<lane key>.json` (rows with their expected values from this doc). The map is written
by `claims_check.py … --id-pattern 'C-TRUTH-[0-9]+' --map-out docs/specs/truth-phases-claims-map.json`, never by hand.

## 6 · Lane split (test lanes run at the same time, one author each; claim ids disjoint)

| Key | Claims | Brief | New test file |
|---|---|---|---|
| `cli` | C-TRUTH-01, C-TRUTH-02, C-TRUTH-03, C-TRUTH-04 | output contract, `inputs`, `--input` re-expansion, no writes or leftovers | `plugins/truth-loop/skills/pipeline/scripts/test_truth_gate_cli.py` |
| `gates` | C-TRUTH-05, C-TRUTH-06, C-TRUTH-07, C-TRUTH-08, C-TRUTH-09 | claim gate; test gate: findings, stale map, runner, copy, red per claim | `plugins/truth-loop/skills/pipeline/scripts/test_truth_gate_gates.py` |
| `facts` | C-TRUTH-10, C-TRUTH-11, C-TRUTH-12, C-TRUTH-13, C-TRUTH-14 | facts writer (derive, validate, carry) and review gate | `plugins/truth-loop/skills/pipeline/scripts/test_truth_gate_facts.py` |
| `handoff` | C-TRUTH-15, C-TRUTH-16, C-TRUTH-35, C-TRUTH-36 | handoff gate; pinned tools, agnostic check, locked cases, committed handoffs | `plugins/truth-loop/skills/pipeline/scripts/test_truth_gate_handoff.py` |
| `drive` | C-TRUTH-17, C-TRUTH-18, C-TRUTH-19, C-TRUTH-20 | the driver's `--model`; `drive` on DS and the real driver | `plugins/truth-loop/skills/pipeline/scripts/test_truth_gate_drive.py` |
| `workflow` | C-TRUTH-21, C-TRUTH-22, C-TRUTH-23, C-TRUTH-25, C-TRUTH-27, C-TRUTH-28 | `pipeline.workflow.js` under the W-stub | `plugins/truth-loop/skills/pipeline/scripts/test_truth_gate_workflow.py` |
| `loop` | C-TRUTH-24, C-TRUTH-26, C-TRUTH-37 | `plan`, `adopt` and the end-to-end loop on real git repos | `plugins/truth-loop/skills/pipeline/scripts/test_truth_gate_loop.py` |
| `changes` | C-TRUTH-29, C-TRUTH-30, C-TRUTH-31, C-TRUTH-32, C-TRUTH-33, C-TRUTH-34 | `truth-loop.workflow.js` under the C-stub, and its handoff command run for real | `plugins/truth-loop/skills/truth-telling/scripts/test_truth_child_changes.py` |
