# Build dashboard claims — the page that reads only the ledger (truth-loop v2)

> source: build-dashboard-spec.md sha256:2b1eae4bd4c8a6159d76293dda626ba4d5300e04c6a4dcde3db54a49137cd1a8
> source: ../design/build-dashboard-design.md sha256:099ce6655f0648364717b3dc0050d08df66eb1ae8291ef923577cfb52240eae4
> source: ../inspections/build-dashboard-spec-inspection.md sha256:923c43d7972e629106f1b5b771a919fa25cc2dd2d31c9e4ab968badc4865e791
> source: ../../skills/truth-telling/references/TRUTH-TELLING-DESIGN.md sha256:7b77eef2d8a768f636027a2ac8467ae8ec55a081001638f1c82b9470f78b5196
> source: ../../skills/pipeline/scripts/ledger.py sha256:d5dee7bd2832221545b7805d89aa8faafca46e6cc5607605e9ce5f28426ab985
> source: ../../skills/pipeline/scripts/gate_phase.py sha256:e086657ba8f0ec78153c706715bc7a3ab794de751f147f034a84113bb5e353d0
> source: ../../skills/pipeline/scripts/truth_gate.py sha256:7e644d323346693bbe2cef88fa6a6f4edf72056f6d8bf3095da6a3ea9ec6578b
> source: ../../skills/pipeline/scripts/pipeline_config.py sha256:e807eb6bf08389df997d54611c824ba8400bb6c6357da1b775533a8b3e7adc21
> source: ../../skills/pipeline/scripts/spec_check.py sha256:4b82c10a02747db79b25c4b7500b5e138a11533db7afc0623ca8618d4c4fb25c
> source: ../../skills/pipeline/scripts/dashboard_match.py sha256:16924d1593df49b4ac4fe3ba129f837dc76ffb7edf738bb8fd24ccd5c21b0396
> source: ../../skills/pipeline/scripts/pin_pull.py sha256:d6149190915882e79c36c1dbcc676298bff738a2bccfa5d5d94115c4ddcd8a2f
> source: ../../skills/pipeline/scripts/agnostic_check.py sha256:eac362661a05d2c9ad0c0de48061d79fab418e99a48ea538ae6e630578a58835

Written against the build dashboard spec, revision 2 (`build-dashboard-spec.md`, R-DASH-01 to R-DASH-21), which passed independent inspection in round 2 (`../inspections/build-dashboard-spec-inspection.md`), and its signed design (`../design/build-dashboard-design.md`, revision 8, elements E-DASH-01 to E-DASH-06, signed off by the owner with all 15 open-question defaults as written). The design's defaults bind as written; where the spec and the design differ, the spec wins, and every claim below cites the spec.

The inspection's three non-blocking defaults bind these claims as if the spec said them:

1. `relay()` gains an optional fourth parameter, the answer schema, that falls back to `RELAY_SCHEMA`; each new schema (the refresh answer of R-DASH-19 and the strip answer of R-DASH-20) requires `process_exit` only (C-DASH-49, C-DASH-50, C-DASH-51).
2. When `.truth/.gitignore` was absent, the one exit-2 exception of `--emit-stripped` (an I/O error after every check passed) also covers the ignore file it created (C-DASH-16, C-DASH-42).
3. A design doc added after the latest lint row leaves the lint chip as it was, since a chip reads only the inputs its row stored (R-DASH-04); only the next lint run, which writes a new row, can show it (C-DASH-39).

These claims follow the Loop of `../../skills/truth-telling/references/TRUTH-TELLING-DESIGN.md` (pinned above): define the claims; the owner confirms them; tests read reality; each test is proven able to fail, with a stored known-bad fixture (B_f) that its verdict function must FAIL on every run and a live seeded fault (B_o) that the whole observation path must catch; only then does green count. Every claim applies the rules R1 to R18 of its §3 (fail closed, UNKNOWN never greens, observe the effect, real channel, builder is not judge, B_f and B_o, exact predicate, fresh, scope equality, registry completeness, dead-man, immutable record, no retry-to-green, reviewed change, claims are not verdicts, honest measurement, oracle independence, mutation sweep) and names its minimum evidence class from its §2: E0 (self-report) and E1 (an exit code alone) never count; E2 is a log line or recorded state, E3 an artifact re-read from disk, E4 an external effect seen through a separate channel. A field of the printed JSON that reports an effect (`changed`, `ok`, `faults`) is the claimant's own report (E0) until a claim checks it against the disk or the stderr lines; its shape is itself a claimed output, observed directly.

Pins: pins 1 to 3 are the spec, the design and the inspection report; pin 4 is the doctrine; pins 5 to 12 are the eight scripts R-DASH-21 keeps byte for byte, in its order (`ledger.py`, `gate_phase.py`, `truth_gate.py`, `pipeline_config.py`, `spec_check.py`, `dashboard_match.py`, `pin_pull.py`, `agnostic_check.py`). They double as oracle code: C-DASH-19 calls `gate_phase.replay_record`, C-DASH-24 recomputes the input-hash formula of `ledger.py`, and C-DASH-29 spies on `pipeline_config.evaluate_runner`. `pipeline.workflow.js` stays unpinned because the build edits it; C-DASH-51 holds its pre-build bytes as literals (sha256 `17822cee4b3899b6015ec706fb7321c00bcb2e548122ca53b139f84a871210ef`, 34781 bytes) and as a fixture copy. "Pre-build" means the bytes of that file on the truth-loop/v2 line that the dashboard branch merged, which already carries the optional `infra` and `codebase` args and phases; pins 5, 6 and 8 name that same line's bytes (`git show truth-loop/v2:<path> | shasum -a 256`).

No claim is superseded: every id in this file is new, and no claim of another claims doc changes.

Scope: `dashboard.py` in its four modes (write, `--check`, `--lint`, `--emit-stripped`); the starter page `skills/pipeline/templates/build-dashboard.html` and its page script; the optional `build_page` arg of `pipeline.workflow.js` (its validation, the refresh after each phase that writes a row and at every return, and the `Dashboard lint` phase between spec-inspection and dashboard-match); every prompt, option, log line, throw and return value byte for byte when `build_page` is absent; and the eight pinned scripts left unedited. Every test runs offline in scratch repos under invented names like acme: no network, no real project, no browser.

Status: every claim reads RED today, because `dashboard.py` and the starter page do not exist yet; a missing script, template, `node` binary or fixture FAILS a test, never skips it (R1, R11). C-DASH-48 to C-DASH-50 fail because the workflow ignores `build_page`. C-DASH-51 fails today only through its meta check (the `Dashboard lint` entry is missing); its other checks pass today and must keep passing after the build.

Tests: eight new files under `skills/pipeline/scripts/`, one per lane: `test_build_dashboard.py` (C-DASH-13 to C-DASH-18), `test_build_dashboard_replay.py` (C-DASH-19 to C-DASH-22), `test_build_dashboard_chips.py` (C-DASH-23 to C-DASH-28), `test_build_dashboard_rings.py` (C-DASH-29 to C-DASH-33), `test_build_dashboard_block.py` (C-DASH-34 to C-DASH-38 and C-DASH-47), `test_build_dashboard_lint.py` (C-DASH-39 to C-DASH-42), `test_build_dashboard_page.py` (C-DASH-43 to C-DASH-46) and `test_build_dashboard_workflow.py` (C-DASH-48 to C-DASH-51). Each test's docstring starts with the literal claim id it proves, and its name reads `test_c_dash_<NN>_<case>`. Known-bad fixtures live in `fixtures/known-bad-build-dashboard/`, one `<claim id>.<lane>.json` per claim (lanes `cli`, `replay`, `chips`, `rings`, `block`, `lint`, `workflow`), except C-DASH-43 to C-DASH-46, whose cases sit in `<claim id>.json` beside their `.page.html`, `.run.json` and `.obs.json` records (§5); plus `C-DASH-51.base-workflow.js`, the pre-build workflow text. The workflow tests may import `HARNESS_R5_JS`, `WF_SAMPLE_R9` and `report_path_of` from `test_gate_phase_r5_workflow.py`; they never edit it.

CLI (the only accepted shapes):

```
python3 -I dashboard.py --repo <dir> --page <path> [--slug <slug> ...]
python3 -I dashboard.py --repo <dir> --page <path> [--slug <slug> ...] --check
python3 -I dashboard.py --repo <dir> --page <path> --lint
python3 -I dashboard.py --repo <dir> --page <path> --emit-stripped
```

Flags may come in any order. Every other argv is a usage refusal: exit 2, empty stdout, exactly one stderr line, and nothing created, changed or removed (`-h` and `--help` included). The spelling `--flag=value` with a valid value is out of scope (§3); with a bad value it still exits 2.

---

## 0. Shared definitions (every claim below uses these words with exactly these meanings)

### 0.1 Running the script

- **T**: one fresh temp root per test, holding R, S and the run's working folder; nothing a test makes lives outside T, except the files a spy writes (0.10), which live in a second temp folder.
- **S**: a temp copy of `skills/pipeline/scripts/` inside T (with `skills/pipeline/templates/` copied beside it as `../templates` when a test needs the starter). Every test first asserts that the eight pinned scripts in S hash to pins 5 to 12; a mismatch FAILS.
- **run(argv)**: `[sys.executable, "-I", S + "/dashboard.py", *argv]`, started with its working folder a fresh empty folder in T (never R, never S), an environment holding only `PATH` unless a claim adds variables, stdin closed, and a 60 s timeout; a timeout FAILS. Its result is the exit code, the stdout bytes and the stderr bytes.
- **one stderr line**: stderr decodes as strict UTF-8 and, after removing at most one trailing `\n`, is non-empty and holds no other `\n`.
- **the JSON line**: stdout decodes as strict UTF-8, holds no `\n` except at most one as its last byte, and `json.loads(text, object_pairs_hook=list)` gives a list of pairs whose keys are exactly the named keys in the named order: write mode, `--check` and `--emit-stripped` give `ok` (a bool), `out` (a str) and `changed` (a bool); `--lint` gives `ok` (a bool), `page` (a str) and `faults` (an int that is no bool). Exact bytes are claimed only where the spec prints them (C-DASH-15).

### 0.2 The repo, the ledger and snapshots

- **R**: the scratch repo `T/acme`, holding `docs/design/`; its absolute path must match `^[A-Za-z0-9_@%+=:,./-]+$` (so it is one shell word unquoted), and a test that cannot build such a path FAILS. `.truth/` comes from `ledger.py --repo R init` run from S, and rows come from the real `ledger.py` CLI (`gate`, `item`, `link`, `signoff`, `artifact`, `item --close`).
- **hand line**: a row the CLI cannot write (a fixed or doctored `at`, a bad field, a bad line) is appended to `.truth/ledger.jsonl` as `json.dumps(rec, sort_keys=True) + "\n"`, or as the exact bytes a claim names. A test that appends a hand line or deletes `.truth/ledger.db` runs `ledger.py --repo R rebuild` before its next CLI write.
- **db-free run**: unless a claim says otherwise, `.truth/ledger.db` is deleted before `dashboard.py` runs, so a claim can see whether the script creates it.
- **good ledger**: a `.truth/ledger.jsonl` that `replay_record` replays with no fault and in which no line breaks a field rule of C-DASH-20, naming at least one slug; a **two-slug ledger** is a good ledger whose rows name exactly two slugs, each with at least one gate row.
- **snapshot**: for every path under T, folders included (links not followed): its type, its sha256 (a file) or link target (a link), its mode bits and its `st_mtime_ns`, plus the set of paths. **Δ**, a run's difference, is the set of paths whose entries differ, appear or vanish between the snapshots taken before and after the run, leaving out each folder whose entry differs only in `st_mtime_ns` while a path directly inside it is in Δ. "Nothing changed" means Δ = ∅, so equal snapshots; "changes only X" means Δ ⊆ {X}.

### 0.3 Pages

- **P**: the page path `docs/design/build-dashboard.html`, typed relative to R.
- **P0**: the minimal page `<!doctype html>\n<title>acme</title>\n<p>before</p>\n<!-- build-dashboard:data:begin -->\n<!-- build-dashboard:data:end -->\n<p>after</p>\n`, whose data region is `\n`.
- **the starter copy**: the bytes of `skills/pipeline/templates/build-dashboard.html` copied to R/P. A case that the spec's Pass/fail line names runs on the starter copy; other cases may use P0 or a variant of it.

### 0.4 Block helpers (the test's own code; it never imports `dashboard.py`)

- **BEGIN** and **END**: the comments `<!-- build-dashboard:data:begin -->` and `<!-- build-dashboard:data:end -->`, counted as raw byte substrings.
- **region(b)**: the bytes strictly between the one BEGIN and the one END of b. **strip(b)**: b with its region replaced by `\n`.
- **W(block)**: `\n<script type="application/json" id="build-data">` + block + `</script>\n`.
- **read_block(b)**: asserts one BEGIN, one END, BEGIN first, and region(b) == W(block) for a block holding no `<`, then returns `json.loads(block)`; anything else FAILS the test.
- **E(obj)**: `json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)`, then every `<` replaced by `\u003c`, every `>` by `\u003e` and every `&` by `\u0026`.

### 0.5 Chips

- **chip**: the object `slugs[i].phases[<phase>]` of the data block, with exactly the keys `color`, `state`, `reason` and `text`. Colors pair with states as green/`passed`, amber/`stale`, red/`failed` and grey/`not run` (R-DASH-04).
- **reason and text**: for an amber chip, `reason` is a non-empty string and `text` equals `stale: ` followed by `reason`, except that the infra-proof chip's `text` then adds ` (<runner>/<proof>)` or ` (<runner>)` when its reason belongs to a runner (R-DASH-07; `stale: no config` adds nothing); for every other chip `reason` is null and `text` is the state word, except the dashboard-match texts `passed, <n> h old` (green) and `skipped or not run` (grey) of R-DASH-05. Basis: R-DASH-04 ("the state word, then `: <reason>` for `stale`") and R-DASH-10 ("reason a string or null"). A check compares all four keys.

### 0.6 Phases and rings

- **the 16 phases**: the names of the spec's phase table, in its order: design-signoff, spec, spec-inspection, dashboard-match, claim, test, review, handoff, build, infra-proof, codebase, staging, mike-test, demo, dashboard-lint, trail.
- **the 13 gate phases**: the 16 without design-signoff, infra-proof and demo; each reads the gate rows whose stage equals its name.
- **ring**: 0 holds claim, test, review, handoff, build, infra-proof and codebase; 1 holds spec, spec-inspection, dashboard-match, staging and dashboard-lint; 2 holds mike-test; 3 holds design-signoff, demo and trail.
- **worst(colors)**: red when any is red; else amber when any is amber, or when green and grey both occur; else green when there is at least one color and all are green; else grey. worst of no colors is grey (R-DASH-08).

### 0.7 Replay words

- **line n**: 1-based over the file split on `\n`, blank lines counted.
- **row**: a replayed line whose op is artifact, gate, link, item or signoff; an `item_close` line is no row and names no slug.
- **latest**: the row with the highest id among the rows a phase reads, never the last in file order.
- **open item**: an item row whose status is exactly `open` after every `item_close` line was applied in file order; a close of an id that no earlier line made does nothing.
- **ledger_time**: the greatest string `at`, in code point order, over every replayed line, `item_close` lines included; non-string values are ignored; null when there is none (R-DASH-10).
- **ascending**: for strings, code point order (Python's `sorted` on `str`; a tuple compares its strings left to right). The spec says so for slugs and stored paths (R-DASH-03, R-DASH-04); these claims read its other ascending lists (`other_rows` of R-DASH-10, the (runner, proof) pairs of R-DASH-07, the design doc names and fault values of R-DASH-13) the same way (§4 question 5).

### 0.8 Design docs

- **design doc**: a regular file `docs/design/<name>.md` directly in that folder of R.
- **element heading**: a line outside a fence that matches `^#### ([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+) · ` (four number signs, one space, the id, one space, U+00B7, one space); a fence line is one whose first non-blank characters are three backticks or three tildes, and each fence line flips the fence state (R-DASH-13).

### 0.9 The empty-set rule (metric honesty)

- An empty set never reads as success: worst of no colors is grey; a passing row whose stored inputs are `[]` reads amber `inputs not parsed` (§4 question 1); no `--slug` and no slug in any row exits 2; a `--slug` with no row of it reads 16 grey chips; a sign-off phase with no element reads grey; no infra row reads grey; an empty, missing or malformed `proof` list reads `proof unread`; `--lint` with no design doc, or with no data-phase shape, reports a fault.
- Every seeded walk and corpus a check uses has a floor (a count of cases it must reach, named in the claim); a run below its floor FAILS.

### 0.10 Oracles (independent of `dashboard.py`)

- **hash oracle**: `hashlib.sha256` over file bytes; the input hash of a list of stored pairs is computed with the formula of `input_hash` in `ledger.py` (pinned): the pairs taken in `sorted(set(paths))` order, each written `<path> <sha256>`, joined by `\n`, UTF-8 encoded and hashed (§4 question 2).
- **time oracle**: `datetime.strptime(at, "%Y-%m-%dT%H:%M:%S")`; a value it rejects is unparsable.
- **replay oracle**: `gate_phase.replay_record(path)` imported from S (pinned); its fault string gives the faulting line (the `<n>` of `unreplayable line <n>: ...`, of `duplicate <op> id <id> at line <n>`, or of `no final newline after line <n>: ...`).
- **S_spy**: a second copy of S, inside T, in which only `pipeline_config.py` differs: a block appended to it, holding the second temp folder's path as a literal, (a) rebinds `pipeline_config.evaluate_runner` to a wrapper that writes one JSON line per call to a spy file in the second temp folder (the call's arguments bound to the original's parameter names, rows in full; whether `type(col) is pipeline_config.Collector`; whether `col.items == []`; whether `col` already carries the attribute `_spy_seen`, which it then sets), calls the original, records the returned `info`, and, when a doctor file in that folder names that call, replaces `proofs` or `proven` in the returned `info`; and (b) wraps `__init__` of the `Ledger` class of the `ledger` module that `pipeline_config` imports, so that every instantiation writes one line to a second spy file. Since `dashboard.py` imports `pipeline_config` from its own folder (R-DASH-17), running it from S_spy is how a claim sees these calls; the eight pins are asserted on S, never on S_spy, and snapshots leave out the second temp folder.
- **imports**: the test process sets `sys.dont_write_bytecode = True` before it imports `gate_phase`, `ledger` and `pipeline_config` from S, so no `__pycache__` appears under S but by a run of `dashboard.py`, and it takes every snapshot after its imports; C-DASH-47's runs use an S from which the test imports nothing.

### 0.11 The workflow's recorded answers

- **recorded answer**: the object a phases entry of the workflow's return value was made from. `keep(name, r)` and the truth phases' keep store `r.row_id`; a resume-only answer, a skip answer (`skipped` true, which `gate_phase.py` answers with `row_id` null) and every `stop` entry carry a null `row_id`. The infra-proof and codebase phases (present only when the `infra` or `codebase` arg is) follow the same rule: their entry's `row_id` is the answer's `row_id` when it is a number, and null otherwise, so the local-runner entry (log line `infra-proof: runner: local, proofs: none; no row written`, no row written), a skipped or resume-only answer, a void answer (`error: no_driver_answer`, `proofs: null`) and a codebase stop (`no_driver_answer`, `adopt_failed: <token>`) all carry a null `row_id` and add nothing to K. An entry is not a row: K counts the entries whose `row_id` is a number, never the entries as such.
- **K**: the number of entries in the returned `phases` list whose `row_id` is a number that is no bool.

### 0.12 Quoting and the argv probe

- **sh(s)**: the quoting the truth phases use: s itself when it matches `^[A-Za-z0-9_@%+=:,./-]+$`, otherwise s inside single quotes with each `'` written as `'"'"'` (R-DASH-18).
- **argv probe**: the last line of a recorded prompt, run with `sh -c` from R with `PATH` led by a temp folder that holds a stub `python3` (a POSIX `sh` script stub that prints each argument followed by a NUL byte and exits 0); its result is the list of arguments the stub received. A claim about a command's words compares this list, never the prompt text.

### 0.13 The workflow harness

- **WF₀**: the pre-build `pipeline.workflow.js`, meaning the file as the truth-loop/v2 line holds it (`git show truth-loop/v2:plugins/truth-loop/skills/pipeline/scripts/pipeline.workflow.js`, which carries the optional `infra` and `codebase` args and phases), stored as `fixtures/known-bad-build-dashboard/C-DASH-51.base-workflow.js`, whose sha256 and size C-DASH-51 pins. It is never the file of an earlier line and never the dashboard branch's own file.
- **stub runtime**: the house pattern: a temp copy of a workflow text run under `node` with stub `agent()`, `phase()`, `workflow()` and `log()` that record every call in order (prompt, options, phase title, log text), plus the thrown error or the returned object. A scenario answers each `agent()` call by its label: `inspect:spec` answers `{verdict}`; `gate:formula-probe` answers `{process_exit: 2, exit: 2, error: "no_formulas ..."}`; `truth:plan` answers `{phase: "plan", exit: 0, process_exit: 0, branch, head, child_slug, claims_model}`; `truth:adopt` answers `{phase: "adopt", exit: 0, process_exit: 0, adopted: true}`; `workflow()` returns a stub object; when the scenario passes `infra` or `codebase`, `infra-proof:probe`, `infra-proof:drive`, `codebase:probe`, `codebase:adopt` and `codebase:drive` answer what the scenario says (a drive answer with `row_id`, `status` and `process_exit`; a void answer is an empty object); every other `gate:` and `truth:` label answers what the scenario says. A call the scenario cannot answer FAILS the test.
- **live relay stub**: an `agent()` answer for a `gate:` label made by running the prompt's last line with `sh -c` in A.repo (real `python3`, real scripts from S) and answering, as the RELAY text tells a relay agent, the JSON object its stdout holds with `process_exit` (the exit code) added; when stdout holds no JSON object (empty, not JSON, or JSON of another type), the answer is `{process_exit}` alone.
- **ledger-backed driver**: a scenario whose answers for a phase write that phase's gate row with the real `ledger.py` CLI in R (status, inputs, checker and model as the scenario says) and answer with the new `row_id`; it answers every `gate:build-page`, `gate:dashboard-lint:strip` and `gate:dashboard-lint` call with the live relay stub, so the page, the copy and the lint rows are real.
- **DOM double**: a test-side model of a page: Python's `html.parser` turns the page into a JSON element tree, and a small shim run in a `node` `vm` context, whose global object is also `window`, `globalThis` and `self`, offers `document.getElementById`, `querySelector` and `querySelectorAll` (selectors `#id`, `.class`, `tag`, `[attr]`, `[attr="v"]` and comma lists), `document.createElement`, `document.createTextNode`, `document.readyState`, `getAttribute`, `setAttribute`, `removeAttribute`, `hasAttribute`, `dataset`, `textContent`, `className`, `classList` (`add`, `remove`, `contains`), `appendChild`, `addEventListener` (`click` on an element, with a dispatch helper; `DOMContentLoaded` on `document`; `load` on `window`), and a `localStorage` in one of the storage modes of C-DASH-45. **The page script** is the text of every `script` element whose `type` attribute is absent or, trimmed and lower-cased, is empty, `text/javascript` or `module`; a `script` of type `application/json` is data and never runs, and C-DASH-44 fails any other type. The double runs each classic script when a parser would, at its end tag, with only the elements that start before that tag reachable; after the last tag it sets `readyState` to `interactive`, runs the `module` scripts in page order, fires `DOMContentLoaded`, sets `readyState` to `complete` and fires `load`. A member the double lacks throws, which FAILS the test; widening the double to standard DOM behavior is a reviewed test change (R14), never a page workaround.

### 0.14 The evidence floor

- A separate test agent writes every check (independence L2 at least, R5); the owner's look at a rendered page in a real browser at the demo is L3 and is no test.
- A check that cannot run (no `node`, a missing script, template or fixture, a case it cannot build) FAILS, never skips (R1, R11).
- A seeded variant (each B_o) is a temp copy of S or of the workflow text with one change, run through the same check, which must turn red; a check that stays green on its B_o FAILS the mutation sweep (R18).

---

## 1. Claims

#### C-DASH-13 · The command line takes only the four shapes; every usage refusal exits 2 and touches nothing
Covers: R-DASH-01

**Predicate.** For every argv, `dashboard.py` exits 2 with empty stdout, one stderr line and nothing changed whenever the argv is a usage refusal of R-DASH-01: a missing `--repo` or `--page`; a `--repo` that is no directory; an unknown flag, an abbreviation such as `--rep` included; a flag without its value; a bare argument; a repeated `--repo`, `--page` or mode flag; two different mode flags; `--slug` with `--lint` or `--emit-stripped`; a `--slug` value that does not match `[A-Za-z0-9][A-Za-z0-9._-]*` in full (a trailing newline fails); a bad `--page` (C-DASH-14); `-h` or `--help` anywhere in the argv, even beside an otherwise valid call; these refuse the same way, with their help text as the one stderr line (never several lines, never on stdout), as R-DASH-01 says (help text on stderr, nothing checked). With a good two-slug ledger and the starter copy, every argv in the four CLI shapes, flags in any order, prints the JSON line and exits 0 in write mode and `--emit-stripped`, 0 or 1 in `--check` and `--lint` (R-DASH-01 gives exit 1 to `--check` and `--lint` alone); a repeated `--slug` value counts once.

**Formal.** `refusal(argv) ⇒ run(argv) = (2, b"", one stderr line) ∧ snapshot unchanged`; `argv ∈ shapes ∧ good ledger ∧ starter copy ⇒ JSON line ∧ exit ∈ allowed(mode(argv))`, with `allowed(write) = allowed(emit) = {0}` and `allowed(check) = allowed(lint) = {0, 1}`; `slugs(--slug a --slug a) = ["a"]`.

**Scope.** Every argv a seeded walk builds from the token pool `--repo R`, `--repo <a file>`, `--repo <a missing path>`, `--page P`, `--page ../x.html`, `--slug a`, `--slug a/b`, `--check`, `--lint`, `--emit-stripped`, `--bogus`, `--rep R`, `-h`, `--help`, a bare word and a flag with its value cut off, in random orders; plus the named cases. Floor: 200 distinct argvs, at least 40 of them in the four shapes and at least 100 refusals.

**Evidence.** E3 (snapshots of T re-read after each run) with E2 (exit code, stdout bytes and stderr bytes together, never the exit code alone).

**Violation.** A refusal that exits other than 2, prints anything on stdout, prints zero or several stderr lines, or changes any path in T; a valid argv that exits other than 0 or 1, prints no JSON line, or exits 1 in write mode or `--emit-stripped`; a repeated `--slug` value that yields two slug rows.

**Check.** `test_build_dashboard.py::test_c_dash_13_*`: the walk (seed printed on failure) judges each argv with the test's own refusal predicate, written from R-DASH-01's list and never from `dashboard.py`, and takes a snapshot before and after every run; named cases: `--bogus`, `--rep R`, `--slug 'a/b'`, `--check --check`, `--check --lint`, `--lint --emit-stripped`, `--lint --slug a`, `--emit-stripped --slug a`, a missing `--page`, a missing `--repo`, `--repo` naming a file, a valueless `--page` at the end, a bare word, `--repo R --repo R`, `--page P --page P`, `-h`, `--help`, a valid write plus `-h`; bad slugs `''`, `-a`, `.a`, `_a`, `a b`, `a` followed by a newline, `ä`, `a/b`, `a\b`; good slugs `a`, `A9`, `a.b-c_d`, `9`; `--page=../x.html` exits 2; every permuted valid order prints the JSON line and exits 0 in write mode and `--emit-stripped`, 0 or 1 in `--check` and `--lint` (never 2: `--check --slug a` on a page holding slugs a and b exits 1).

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-13.cli.json`)** stored run records the verdict function must FAIL:
a. `--repo R --page P --bogus` recorded as exit 0 with the JSON line (an unknown flag accepted).
b. `--rep R --page P` recorded as exit 0 (an abbreviation taken for `--repo`).
c. `--slug a/b` recorded as exit 2 with a stdout line.
d. `--check --check` recorded as exit 2 with two stderr lines.
e. `--lint --slug a` recorded as exit 0.
f. `-h` recorded as exit 0 with the help text on stdout.
g. `--slug` with the value `a` plus a newline recorded as exit 0.
h. a refusal recorded with the page's `st_mtime_ns` moved.
i. the valid argv `--slug a --page P --repo R` recorded as exit 2.
j. `--slug a --slug a` recorded with two slug rows named `a`.
k. `--help` recorded as exit 2 with the usage text over three stderr lines.
l. the valid write argv `--page P --slug a --repo R` recorded as exit 1 with `"ok": false` (write mode never exits 1).
B_o: a seeded variant whose `dashboard.py` parses with plain `argparse` defaults (abbreviations allowed, `-h` exiting 0 with help on stdout) must turn the walk red through the real CLI.

**Tautology.** T2 vacuous: the floors stop a walk that only tries refusals or only valid calls. T15 shared misunderstanding: the refusal predicate comes from R-DASH-01's list, and B_f case i stops a predicate that refuses any order but one; case l stops a judge that lets write mode exit 1 as `--check` may. T9 claimant evidence: the snapshot comes from T, never from the script's output.

#### C-DASH-14 · `--page` must resolve inside the repo, outside `.truth/`, and to no directory
Covers: R-DASH-01

**Predicate.** With a good ledger, `--page X` is a usage refusal (exit 2, empty stdout, one stderr line, nothing changed) exactly when X, joined to `--repo` when relative and resolved with links followed, lies outside `realpath(--repo)`, lies inside `realpath(--repo)/.truth/`, or is a directory. An existing starter copy that passes this rule is no usage refusal: write mode and `--emit-stripped` exit 0, and `--check` and `--lint` exit 0 or 1; a page that passes it but does not exist exits 2 by R-DASH-02 (C-DASH-17). A refused `--emit-stripped` leaves `.truth/.gitignore` and `.truth/dashboard-lint/` as they were.

**Formal.** `refused(X) ⇔ ¬inside(realpath(join(repo, X)), realpath(repo)) ∨ inside(realpath(join(repo, X)), realpath(repo) + "/.truth") ∨ isdir(realpath(join(repo, X)))`, where `inside(p, d)` means p is d or under d.

**Scope.** Refused: an existing `../x.html`; an existing `.truth/p.html`; `docs/../.truth/p.html`; `.truth`; `.`; `docs`; an absolute path outside R; a link `docs/design/out.html` to a file outside R; a link `docs/design/l.html` to `.truth/ledger.jsonl`; a link to a folder. Accepted (each an existing starter copy): `.truthy/p.html`; P given through a `--repo` that is a link to R; the absolute path of R/P.

**Evidence.** E3 (snapshots, the ledger's bytes above all) with E2 (exit code and streams).

**Violation.** A refused X that exits other than 2 or changes any path, the link to `.truth/ledger.jsonl` above all; an accepted X that exits 2.

**Check.** `test_build_dashboard.py::test_c_dash_14_*`: each case in all four modes, with real links in T and snapshots before and after.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-14.cli.json`)** stored run records the verdict function must FAIL:
a. `--page ../x.html` recorded as exit 0 with `../x.html` rewritten.
b. the link to `.truth/ledger.jsonl` recorded as exit 0 with the ledger's bytes replaced by a page.
c. `--page docs/../.truth/p.html` recorded as exit 0.
d. `--page docs` recorded as exit 0.
e. `--page .truthy/p.html` recorded as exit 2 (a prefix test on `.truth`).
f. a `--repo` given as a link to R recorded as exit 2.
B_o: a seeded variant that resolves with `os.path.abspath` instead of following links must accept the link to `.truth/ledger.jsonl` and turn the check red through the real CLI.

**Tautology.** T7 wrong instance: the link cases use real links in T, not strings. T13 scope from sink: the refused set comes from R-DASH-01's three conditions, never from what the script refuses.

#### C-DASH-15 · stdout is exactly the JSON line, and its fields agree with the disk and with stderr
Covers: R-DASH-01, R-DASH-02, R-DASH-11, R-DASH-13, R-DASH-14

**Predicate.** On exit 0 or 1, stdout is the JSON line of 0.1 for the mode; `ok` is true exactly when the exit is 0; `out` is the `--page` value as typed (write mode and `--check`) or `.truth/dashboard-lint/page-stripped.html` (`--emit-stripped`); `page` is the `--page` value as typed (`--lint`); write mode and `--emit-stripped` never exit 1; in write mode `changed` is true exactly when the page bytes changed, in `--check` exactly when the exit is 1, and in `--emit-stripped` exactly when the copy's bytes changed or the copy was created; on `--lint`, `faults` equals the number of stderr lines and is 0 exactly when the exit is 0. On exit 2 stdout is empty. The spec's printed example holds byte for byte: on a two-slug ledger with the starter copy, the first write prints `{"ok": true, "out": "docs/design/build-dashboard.html", "changed": true}` and the second prints `{"ok": true, "out": "docs/design/build-dashboard.html", "changed": false}`, each followed by at most one `\n`. Every mode's line takes the form the spec prints for it (R-DASH-01 for write mode, R-DASH-11 pointing `--check` to it, R-DASH-13 for `--lint`, R-DASH-14 for `--emit-stripped`): when every string value holds only printable ASCII (U+0020 to U+007E), the line, less its one trailing `\n` if it has one, equals Python's `json.dumps` of its pairs in order (`", "` between pairs, `": "` after each key, no other space, `\"` and `\\` the only escapes); a value with any other character fixes no bytes, since the spec prints none and JSON spells such a character more than one way.

**Formal.** `exit ∈ {0,1} ⇒ pairs(stdout) = mode_keys ∧ ok = (exit = 0)`; `write: changed = (bytes_after(P) ≠ bytes_before(P))`; `check: changed = (exit = 1)`; `emit: changed = (bytes_after(copy) ≠ bytes_before(copy))`; `lint: faults = |stderr lines| ∧ (faults = 0 ⇔ exit = 0)`; `printable(values(stdout)) ⇒ text(stdout) = json.dumps(pairs(stdout))`.

**Scope.** Every mode on runs whose outcome the test sets up: a fresh starter copy, a repeat write, `--check` before and after a new row, `--lint` on a clean and on a faulty page, `--emit-stripped` fresh and repeated, and an absolute and a `docs/design/../design/build-dashboard.html` spelling of P.

**Evidence.** E3 (page and copy bytes before and after) checked against the E0 fields; E2 for the stream bytes.

**Violation.** Any key missing, extra, out of order or of the wrong type; `ok` disagreeing with the exit; `out` or `page` not the typed value; write or emit exiting 1; `changed` disagreeing with the bytes; `faults` disagreeing with stderr; a line whose values hold only printable ASCII in any form other than `json.dumps` gives (other separators, extra spaces, other escapes); any stdout on exit 2.

**Check.** `test_build_dashboard.py::test_c_dash_15_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-15.cli.json`)** stored run records the verdict function must FAIL:
a. a write recorded with `"changed": false` while the page bytes changed.
b. `{"changed": true, "ok": true, "out": "docs/design/build-dashboard.html"}` (keys out of order).
c. `{"ok": 1, "out": "docs/design/build-dashboard.html", "changed": true}` (`ok` an int).
d. a lint line `{"ok": true, "page": "docs/design/build-dashboard.html", "faults": true}` (`faults` a bool).
e. a lint line with `"faults": 2` and three stderr lines.
f. exit 1 with `"ok": true`.
g. a write recorded as exit 1.
h. stdout holding the JSON line twice.
i. an emit line whose `out` is the copy's absolute path.
j. a `--check` exit 0 with `"changed": true`.
k. `out` printed as `docs/design/build-dashboard.html` for the typed `docs/design/../design/build-dashboard.html`.
l. a `--check` exit 0 line printed compact, `{"ok":true,"out":"docs/design/build-dashboard.html","changed":false}` (every field right, the form not the printed one).
B_o: a seeded variant whose write mode always prints `"changed": true` must fail the repeat-write case through the real CLI.

**Tautology.** T9 claimant evidence: every effect field is checked against the disk or the stderr lines, never against itself. T5 read-own-write: the repeat write's `false` is checked against an unchanged inode and `st_mtime_ns` (C-DASH-18), never against the first run's output. T15 shared misunderstanding: case l stops a judge that reads only the parsed fields and never the printed form.

#### C-DASH-16 · Each mode writes only its own files, and exit 2 changes nothing
Covers: R-DASH-01, R-DASH-03, R-DASH-14

**Predicate.** Write mode changes only the page file, and only when it prints `changed` true; `--check` and `--lint` change nothing; `--emit-stripped` changes only `.truth/.gitignore`, the folder `.truth/dashboard-lint/` and the copy `.truth/dashboard-lint/page-stripped.html`; no mode creates `.truth/`, `.truth/ledger.db` or a `__pycache__` folder, or changes `.truth/ledger.jsonl`, `.truth/pipeline.toml` or an existing `.truth/ledger.db`. On exit 2 nothing changes, with one exception: an I/O error inside `--emit-stripped` after its checks passed may leave the `.truth/.gitignore` line it wrote, or the ignore file it created when there was none (inspection default 2), and may move the `st_mtime_ns` of `.truth/dashboard-lint/` through a temp file it made and removed there; nothing else changes. An `--emit-stripped` run never writes the copy unless `.truth/.gitignore` already holds the `dashboard-lint/` line, so no run, whatever its exit, leaves a copy it wrote without that line. A repo without `.truth/ledger.jsonl` exits 2 in write mode and in `--check`, with or without `--slug`, and `.truth/` is still absent afterwards when it was absent before.

**Formal.** `Δ(write) ⊆ {P}`; `Δ(check) = Δ(lint) = ∅`; `Δ(emit) ⊆ {.truth/.gitignore, .truth/dashboard-lint, .truth/dashboard-lint/page-stripped.html}`; `exit = 2 ⇒ Δ = ∅`, except `emit ∧ io_error ⇒ Δ ⊆ {.truth/.gitignore, mtime(.truth/dashboard-lint)}`; `copy ∈ Δ(emit) ⇒ "dashboard-lint/" ∈ lines(.truth/.gitignore after)`; `__pycache__ ∉ paths_after`.

**Scope.** Every mode, on good input and on each failure the spec names (usage refusal, missing page, unreadable page, replay fault, marker fault, missing `.truth/` for emit, `.truth/dashboard-lint` as a regular file with and without a prior `.truth/.gitignore`), each over a full snapshot of T; plus a junk `.truth/ledger.db` and a db-free run.

**Evidence.** E3 (snapshots of all of T).

**Violation.** Any path outside the mode's set in the snapshot difference; any difference after exit 2 beyond the emit exception; `.truth/`, `.truth/ledger.db` or `__pycache__` appearing.

**Check.** `test_build_dashboard.py::test_c_dash_16_*`; the emit I/O case makes `.truth/dashboard-lint` a regular file, so step 2 of R-DASH-14 fails after step 1.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-16.cli.json`)** stored snapshot differences the verdict function must FAIL:
a. a write-mode difference holding P and `.truth/ledger.db`.
b. a `--check` difference holding P.
c. a `--lint` difference holding `.truth/dashboard-lint/page-stripped.html`.
d. an `--emit-stripped` difference holding P.
e. an exit-2 write-mode difference holding P (half a write on a fault).
f. an exit-2 replay-fault difference holding `.truth/ledger.db`.
g. a missing-ledger difference holding a new `.truth/`.
h. a difference holding `S/__pycache__/pipeline_config.cpython-312.pyc`.
i. an emit I/O-error difference holding a copy while `.truth/.gitignore` lacks `dashboard-lint/`.
B_o: a seeded variant that opens `.truth/ledger.db` with `sqlite3` (creating it) must fail the db-free run through the real CLI.

**Tautology.** T13 scope from sink: the allowed sets come from R-DASH-01, and the snapshot covers all of T, not only the paths the script names. T6 mock: real files in T, no stubbed filesystem.

#### C-DASH-17 · Write mode replaces only the data region between the one marker pair
Covers: R-DASH-02

**Predicate.** On a good ledger, write mode succeeds only on a page holding exactly one BEGIN and one END, BEGIN first, counted as raw byte substrings; afterwards region(page) == W(block) for the rendered block, and strip(after) == strip(before), so every byte outside the region is kept, whatever the old region held. A page with no marker, two BEGINs, two ENDs, END first, or only one of the two exits 2 and keeps its bytes and `st_mtime_ns`; a missing page exits 2 and no file is created. Near-misses of the marker text (other spacing or case, a marker split by a line break) are ordinary bytes.

**Formal.** `good ledger ∧ count(BEGIN) = count(END) = 1 ∧ pos(BEGIN) < pos(END) ⇒ exit 0 ∧ strip(after) = strip(before) ∧ region(after) = W(block)`; otherwise `exit 2 ∧ bytes and mtime unchanged`; `¬exists(P) ⇒ exit 2 ∧ ¬exists(P) after`.

**Scope.** P0; the starter copy; a page with CRLF line ends outside the region; a page whose region holds an old block, `junk` or nothing at all (BEGIN directly followed by END); each marker fault; a deleted page; near-miss markers beside a real pair.

**Evidence.** E3 (page bytes re-read; region and strip computed by the test's own helpers of 0.4).

**Violation.** A byte outside the region changed; a region other than W(block); a marker fault that writes or exits other than 2; a page created.

**Check.** `test_build_dashboard.py::test_c_dash_17_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-17.cli.json`)** stored before and after pages the verdict function must FAIL:
a. an after page whose strip differs from the before strip by one byte outside the region.
b. a two-BEGIN page recorded as exit 0.
c. an END-first page recorded as exit 0.
d. a missing page recorded as exit 0 with a created page.
e. a region recorded as `<script type="application/json" id="build-data">{}</script>` with no `\n` before or after.
f. a region holding the block pretty-printed over several lines.
g. a page with BEGIN only recorded as exit 0.
h. an after page whose CRLF line ends outside the region became LF.
B_o: a seeded variant that reads and writes the page in text mode with newline translation must fail the CRLF case through the real CLI.

**Tautology.** T12 fixture echo: the outside-bytes oracle is strip(before) from the test's own helper, never the script's strip. T3 loose: equality is byte for byte, never "parses the same".

#### C-DASH-18 · The page is replaced atomically and idempotently, with its mode bits kept
Covers: R-DASH-02

**Predicate.** When the new bytes equal the old bytes, write mode leaves the file alone: inode, bytes and `st_mtime_ns` stay, and `changed` is false. Otherwise the page is replaced by renaming a temp file made in the page's folder: afterwards the page has a new inode, the old mode bits (0o640 and 0o755 kept), and the page's folder holds no other new path. A write right after a write prints `changed` false and leaves the file as the first write left it. Every byte outside the region survives, a UTF-8 BOM, CRLF line ends, NUL bytes and a missing final newline included; a page whose bytes outside the region are not valid UTF-8 either exits 2 with nothing changed or exits 0 with every outside byte kept.

**Formal.** `bytes_new = bytes_old ⇒ (ino, bytes, mtime_ns) unchanged ∧ ¬changed`; `bytes_new ≠ bytes_old ⇒ ino_after ≠ ino_before ∧ mode_after = mode_before ∧ listdir(dir(P))_after = listdir(dir(P))_before`; `write ∘ write = write`.

**Scope.** P0 and the starter copy, each at mode 0o640 and 0o755; outside-byte variants with a BOM, CRLF, NUL, no final newline and one invalid UTF-8 byte.

**Evidence.** E3 (`os.stat` and bytes re-read after each run).

**Violation.** A no-op run that touches the file; a change written in place (same inode); mode bits moved; a temp file left; an outside byte lost or altered; a second write that changes the file.

**Check.** `test_build_dashboard.py::test_c_dash_18_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-18.cli.json`)** stored stat and byte records the verdict function must FAIL:
a. a no-op run recorded with a new `st_mtime_ns`.
b. a change recorded with the same inode.
c. a change recorded with the mode moved from 0o640 to 0o644.
d. a `build-dashboard.html.tmp` left beside the page.
e. an after page whose leading BOM was dropped.
f. a second write recorded with `"changed": true`.
g. a page with an invalid UTF-8 byte outside the region recorded as exit 0 with that byte replaced by U+FFFD.
B_o: three seeded variants (no equality check, no mode copy, an in-place write) must each fail through the real CLI.

**Tautology.** T5 read-own-write: the no-op check reads `os.stat`, never the script's `changed`. T8 stale: every stat is taken after the run it judges.

#### C-DASH-19 · The replay faults exactly where `replay_record` or a field rule faults, and names the line
Covers: R-DASH-03

**Predicate.** For every ledger file, write mode and `--check`, each with and without `--slug`, exit 2 with a replay fault exactly when `gate_phase.replay_record` on the same file returns a fault or some line breaks a field rule of C-DASH-20; on a replay fault stderr is one line `dashboard.py: ledger line <n>: <why>` and the page keeps its bytes and `st_mtime_ns`. n is a member of faulty(f), the set of faulty lines: every line l such that `replay_record` on a file holding l alone, followed by `\n`, faults, or that breaks a field rule of C-DASH-20; every line that repeats the (op, id) pair of an earlier line, for any op but `item_close`; and the last line when the file lacks its final `\n`. When faulty(f) holds one line, n is that line. The oracle is `replay_record` itself, so a value it cannot store (an integer outside signed 64-bit in any column, such as an item `gate_id` of 2**64, or a string holding a lone surrogate) is a fault too. An `item_close` may repeat an id. A clean file whose replayed rows hold no string `slug` (an empty file, one of blank lines only, or one whose rows name no slug), run with no `--slug`, exits 2 with empty stdout and one stderr line that starts `dashboard.py: ` and names no ledger line, and the page keeps its bytes and `st_mtime_ns`. An empty file, or one of blank lines only, replays no row: with `--slug s` it renders 16 grey chips with `ledger_time` null.

**Formal.** `fault(f) ⇔ replay_record(f).fault ≠ None ∨ ∃ line ∈ f breaking C-DASH-20`; `fault(f) ⇒ exit 2 ∧ stderr ~ ^dashboard\.py: ledger line ([0-9]+): .+$ ∧ n ∈ faulty(f) ∧ (|faulty(f)| = 1 ⇒ n = the one) ∧ page unchanged`; `faulty(f) = alone(f) ∪ field(f) ∪ {n : ∃ m < n: (op,id)_m = (op,id)_n ∧ op_n ≠ item_close} ∪ {last(f) : f ≠ "" ∧ ¬f.endswith("\n")}`; `¬fault(f) ∧ (slugs(f) ≠ ∅ ∨ --slug given) ⇒ exit 0 in write mode, exit ∈ {0, 1} in --check`; `¬fault(f) ∧ slugs(f) = ∅ ∧ no --slug ⇒ exit 2 ∧ stdout = "" ∧ stderr ~ ^dashboard\.py: .+$ ∧ "ledger line" ∉ stderr ∧ page unchanged`.

**Scope.** The named corpus in the B_f list, each with a correct outcome, plus a seeded mutation walk over a 12-line good ledger that uses every op and two slugs (a key dropped, a type changed with `NaN`, `Infinity` and `2.0` among the values, an id repeated, a blank line inserted, an unknown key, an op changed, the final newline cut, invalid UTF-8 inserted, a huge integer in an id, a lone surrogate, a huge integer in any other value, a line that parses to no object (a list, a scalar, `null`, `{}`), near-JSON (a trailing comma, single quotes, a comment, two records on one line, a record cut short), a live line padded with a character `str.strip()` takes for whitespace but JSON does not (U+00A0, U+2028, U+0085, U+000B, U+001C and the like), a blank line made only of such characters, a key written twice (the last value counts), a raw control character inside a string). Floor: 300 mutated files, at least 100 faulty and 100 clean, each named kind in at least 10 files, and at least 10 files holding `NaN` or `Infinity`.

**Evidence.** E2 (exit code and stderr) with E3 (page bytes and stat), judged by an independent oracle: the pinned `replay_record` plus the test's own field-rule function.

**Violation.** A file the oracle rejects that renders a page; a clean file that exits 2; an n outside the faulty lines, or not the one faulty line; a page byte or `st_mtime_ns` changed on a fault.

**Check.** `test_build_dashboard_replay.py::test_c_dash_19_*`: every corpus file and walk file in write mode and in `--check`, each with and without `--slug`, with P present.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-19.replay.json`)** stored ledger files, each with a recorded wrong outcome the verdict function must FAIL:
a. `not json` plus a newline, recorded as exit 0 (the right outcome: exit 2, n = 1).
b. a gate line with no `input_hash`, recorded as exit 0.
c. gate id 7 on lines 1 and 3, recorded with n = 1 (the right n is 3).
d. an `item_close` of item 2 on lines 3 and 4, recorded as exit 2 (the right outcome: exit 0, the item closed).
e. a good file with its final newline removed, recorded as exit 0.
f. a gate line with the unknown key `colour`, recorded as exit 0.
g. a good line 1, a blank line 2 and a bad line 3, recorded with n = 2 (blank lines are counted).
h. invalid UTF-8 bytes on line 2, recorded as exit 0 with U+FFFD in a slug.
i. ids `"3"`, `true` and 2**63, each recorded as exit 0.
j. a gate line whose `report` is a list, recorded as exit 0.
k. op `banana`, a line with no op, and an `item_close` with no `closed_by`, each recorded as exit 0.
l. id 1 used by a gate and by an artifact, recorded as exit 2 (ids are per op).
m. three blank lines with `--slug s`, recorded as exit 2.
n. an empty file with `--slug s`, recorded with a non-null `ledger_time`.
o. faults on lines 2 and 4 of a four-line file with no final newline, recorded with n = 3.
p. an item line with `gate_id` 2**64, recorded as exit 0.
q. a fault recorded with stderr `ledger line 1: not JSON` (the `dashboard.py: ` prefix missing).
r. a fault recorded with the page's `st_mtime_ns` moved.
B_o: two seeded variants (one skips lines that do not decode; one keeps the last of two repeated ids) must each fail the corpus through the real CLI.

**Tautology.** T10 and T11 same-source or co-moved oracle: the oracle is pinned `gate_phase.py` code, and C-DASH-47 bars `dashboard.py` from importing it, so they cannot share a bug unseen. T15 shared misunderstanding: the corpus comes from R-DASH-03's list, not from either implementation. T2 vacuous: the floor of 100 faulty and 100 clean files.

#### C-DASH-20 · A row missing a field the spec reads, or holding a wrong type there, is a replay fault
Covers: R-DASH-03

**Predicate.** Beyond the faults of `replay_record` (C-DASH-19), the replay faults (exit 2, one stderr line `dashboard.py: ledger line <n>: <why>` with n the row's line, page unchanged) exactly when a `gate`, `signoff`, `link` or `item` row misses a field R-DASH-03 lists for its op (gate: `slug`, `stage`, `checker`, `status`, `input_hash`, `at`; signoff: `slug`, `element_id`, `decision_id`, `verdict`, `at`; link: `slug`, `from_kind`, `from_id`, `at`; item: `gate_id`, `status`, `at`), holds a value of the wrong type in one of them (each a string, except an item's `gate_id`, an integer that is no boolean; null is a wrong type), holds an empty `at`, holds a gate `status` other than `pass` or `fail`, or holds a signoff `verdict` other than `yes` or `no`. No other field rule exists: a field the list does not name (a gate's `inputs`, `report` or `model`; a link's `to_kind`, `to_id` or `pin`; an item's `slug`, `text` or `closed_by`; a signoff's `owner`) may be absent or of any type `replay_record` accepts; an `artifact` row and an `item_close` line obey `replay_record` alone. A gate row with no `inputs` is therefore no fault: when it is the latest passing row it reads amber `inputs not parsed` (C-DASH-24).

**Formal.** `field_fault(row) ⇔ row.op ∈ {gate, signoff, link, item} ∧ (∃ f ∈ READ[row.op]: f ∉ row ∨ ¬typed(row.op, f, row[f]) ∨ row.at = "" ∨ (row.op = gate ∧ row.status ∉ {pass, fail}) ∨ (row.op = signoff ∧ row.verdict ∉ {yes, no}))`, where `typed(item, gate_id, v) ⇔ type(v) is int` and `typed(op, f, v) ⇔ type(v) is str` otherwise.

**Scope.** For each of the four ops and each listed field: the field removed, set to null, set to an int (or, for `gate_id`, to `"3"`, `3.0` and `true`), and `at` set to `""`; gate status `PASS`, `ok` and `""`; verdict `maybe` and `Yes`; plus the free fields set to odd values (`model` 5, `report` null, `inputs` absent, an artifact without `at` or `path`, an artifact with `at` `""`, an `item_close` with an extra key `slug`). Floor: every (op, listed field) pair at least once.

**Evidence.** E2 (exit code and the stderr line) with E3 (page bytes and `st_mtime_ns` re-read).

**Violation.** A field fault that renders a page or exits other than 2, or names another line; a free-field oddity that exits 2.

**Check.** `test_build_dashboard_replay.py::test_c_dash_20_*`: each case as one hand line inside an otherwise good ledger, in write mode with the starter copy present; the test's field-rule function written from R-DASH-03's list also serves as half of the oracle of C-DASH-19.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-20.replay.json`)** stored ledger lines, each with a recorded wrong outcome the verdict function must FAIL:
a. a gate line with no `checker`, recorded as exit 0.
b. a signoff line with verdict `maybe`, recorded as exit 0.
c. an item line with `gate_id` `"3"`, recorded as exit 0.
d. an item line with `gate_id` `true`, recorded as exit 0.
e. an item line with `gate_id` `3.0`, recorded as exit 0.
f. a gate line with `at` `""`, recorded as exit 0.
g. a gate line with status `PASS`, recorded as exit 0.
h. a link line with `from_kind` null, recorded as exit 0.
i. a gate line with `stage` 7, recorded as exit 0.
j. an artifact line with no `at` and no `path`, recorded as exit 2.
k. a gate line with `model` 5, recorded as exit 2.
l. an `item_close` line with an extra key `slug`, recorded as exit 2.
m. a passing gate line with no `inputs`, recorded as exit 2 (the right outcome: exit 0, amber `inputs not parsed`).
B_o: a seeded variant that checks that each listed field is present but not its type must fail cases c, d, e and i through the real CLI.

**Tautology.** T3 loose: case j to case m stop a rule wider than the spec's list, cases a to i one narrower. T4 proxy: the types are those of the JSON value on the line itself; SQLite's column affinity stores `"3"` and `3.0` as the integer 3 and the number 7 as the text `"7"`, so a build that type-checks rows read back from an in-memory table passes cases c, e and i falsely. T15 shared misunderstanding: the list is copied from R-DASH-03, never from the build.

#### C-DASH-21 · The slugs in view come from the args or the rows; one slug's rows never color another's chips
Covers: R-DASH-03, R-DASH-09, R-DASH-10

**Predicate.** The slugs in view are the `--slug` values, each once, or with none given every distinct string `slug` of a row (any of the five tables); either way `slugs` lists them in ascending code point order. An `item_close` line never adds a slug, whatever keys it holds; a non-string `slug` (allowed on rows whose op does not read it, C-DASH-20) adds none. A `--slug` that no row names shows a slug object whose 16 chips each read `{"color": "grey", "state": "not run", "reason": null, "text": "not run"}`, except dashboard-match, whose text is `skipped or not run`, and whose four rings read grey. Isolation: a slug's chips and rings read only that slug's gate and link rows, plus the three reads the spec makes across slugs: `ledger_time` (every line, for the dashboard-match age), signoff rows (keyed by element id, whatever their slug: R-DASH-06) and item rows (keyed by `gate_id`, whatever their slug: R-DASH-04). With `--slug A`, `combined`, `other_rows` and the element set come only from A's rows and the cross-slug reads above.

**Formal.** `view = sorted(set(args.slug))` if given, else `sorted({r.slug | r ∈ rows, type(r.slug) is str})`; `noise(B)` = gate, link and artifact rows of slug B whose `at` is at most the old `ledger_time` ⇒ `slug_obj(A, L + noise(B)) = slug_obj(A, L)`; `--slug A ⇒ combined, other_rows and elements read no gate or link row of B`.

**Scope.** The slug order case `B`, `a`, `b`; `--slug b --slug a --slug b`; an artifact row with `slug` 5 and one with `slug` null; an `item_close` line carrying `"slug": "ghost"`; an unknown `--slug zz`; and the isolation pair: one ledger with slug A's rows alone and one with the same A rows interleaved with noise rows of slug B (every gate stage, pass and fail, `infra:` rows, element links, artifacts, hand-dated no later than the old `ledger_time`); and the converse pair, A and B swapped: B's rows alone (with the signoff rows, which every slug reads) and the same lines followed by A's gate, link and artifact rows (A's latest status opposite to B's at every stage both hold, an element and a stage only A has).

**Evidence.** E3 (blocks read with `read_block` from pages re-read from disk).

**Violation.** A slug list out of code point order or with a repeat; a slug from an `item_close` line or a non-string slug; an unknown `--slug` chip that is not grey `not run`; any change in A's slug object caused by B's noise; with `--slug A`, an element, an other row or a combined color that only B's rows explain.

**Check.** `test_build_dashboard_replay.py::test_c_dash_21_*`: the isolation pair compares `E(slug_obj(A))` from the two renders byte for byte, and the `--slug A` render's `combined`, `other_rows` and element keys against the A-only render; the converse pair does the same for `E(slug_obj(B))` and the `--slug B` render's `ledger_time`, `combined` and `other_rows`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-21.replay.json`)** stored blocks the verdict function must FAIL:
a. `slugs` in the order `a`, `B`, `b` (case-folded).
b. `slugs` holding `ghost` from an `item_close` line.
c. `slugs` holding `5` from a non-string slug.
d. the unknown `--slug zz` with chip `claim` = `{"color": "amber", "state": "stale", "reason": "no data", "text": "stale: no data"}`.
e. A's `review` chip red only because slug B's latest `review` row failed.
f. a `--slug A` block whose `combined.elements` holds an element only B links.
g. a `--slug A` block whose `other_rows` holds B's stage `staging-x`.
h. `--slug b --slug a --slug b` with three slug objects.
i. the unknown `--slug zz` with chip `dashboard-match` text `not run`.
B_o: a seeded variant that reads the latest gate row per stage without filtering by slug must fail the isolation pair through the real CLI.

**Tautology.** T2 vacuous: the noise rows cover every stage and both statuses, so a claim of "unchanged" cannot pass on noise that touches nothing. T13 scope from sink: the slug set comes from the rows the test wrote, not from the block.

#### C-DASH-22 · The script reads only the ledger lines, the config and the files the rows name: no ledger.db, no clock, no environment
Covers: R-DASH-03, R-DASH-10

**Predicate.** The rendered block depends only on `.truth/ledger.jsonl`, `.truth/pipeline.toml` and the files the rows name, plus the page for the lint chip (C-DASH-39). It never opens or writes `.truth/ledger.db` and never instantiates `Ledger`: a junk `ledger.db`, a missing one, and one indexing a different ledger give byte-equal pages, and the junk file keeps its bytes and `st_mtime_ns`. It reads no clock and no environment variable that changes output: runs under extra environment variables (each set to `1`, then each set to its own name, so a test against one value shows), runs with a rc file planted in the home folder and a marker and a cache file planted in the temp folder, runs 1.1 s apart, and runs after `os.utime` moved every input file's times give byte-equal pages. The text also names no way to read the environment, the home folder or the temp folder at all, so a script that reads a computed key, compares a variable with a literal or opens a planted file fails the scan before any run has to catch it. A file in R that no row names, even an unreadable one, changes nothing. Its own text holds no import outside the standard library and `pipeline_config`, no network, process or host module, no clock or file-time read, and no form a scan of the text cannot read.

**Formal.** `page(L, tree, env, t, db) = page(L, tree, {PATH}, t', none)` for all env, t, t' and db; `Ledger.__init__` calls = 0; `static(dashboard.py) ∩ DENY = ∅`.

**Scope.** Write mode on a two-slug ledger with passing, failing and stale chips, an infra runner and a dashboard-match row, run (a) db-free, (b) with 64 random bytes as `ledger.db`, (c) with a `ledger.db` that `ledger.py` built from another ledger, (d) with `TZ=XST5XDT,M3.2.0/2,M11.1.0/2` (an invented zone in POSIX form whose clocks jump forward one hour on 2026-03-08 at 02:00), `SOURCE_DATE_EPOCH=0`, `NO_COLOR=1`, `FORCE_COLOR=1`, `LC_ALL=C`, `BUILD_DASHBOARD_COLOR=green`, `DASH_GREEN=red`, `USER=nobody22`, `LOGNAME=nobody22`, `COLUMNS=7`, `LINES=3` and `TERM=dumb` added, `HOME` and `TMPDIR` set to fresh empty folders outside R, and every string or bytes literal of `dashboard.py` shaped like a variable name and not set yet set to `1` (never `PATH` or the interpreter's own `PYTHON*`, `DYLD_*`, `LD_*`, `MALLOC*`, `Malloc*` and `__*` names; a variable named only by a computed key stays unset, so run (d) cannot vary it; the scan covers that gap), on the first ledger, with the same names set to the name itself instead of `1` (a second value, so a script that tests a variable against `1` shows), and with files planted in `HOME` (`.dashboardrc` naming a colour and a hide flag, `.config/dashboard/rc`) and in `TMPDIR` (`dashboard.marker`, `dashboard-cache/state`), each of those renders byte-equal to the first, on a second, hand-dated ledger whose passing `dashboard-match` row has `at` `2026-03-08T01:30:00` and whose newest line (an artifact row) has `2026-03-09T02:30:00` (25 hours apart as read, 24 real hours in that zone), whose chip must read `stale: older than 24 h` with and without `TZ`, and on the ledger of run (e) with no `at`, whose `ledger_time` must stay null, (e) 1.1 s later, both on the first ledger and on one whose only lines are artifact rows with no `at` (so `ledger_time` is null and no row can stand in for a clock), (f) after `os.utime` on every input, (g) beside a file no row names, made unreadable with mode 000. The static scan parses the text of `dashboard.py` with `ast` (a string or a comment never counts; a text that does not parse fails) and denies five kinds of form. (1) Imports: any import outside the standard library and `pipeline_config`, a relative import of anything but `pipeline_config`, a star import, a private module (a leading underscore; `__future__` aside), by top name the network modules `socket`, `ssl`, `http`, `urllib`, `ftplib`, `smtplib`, `poplib`, `imaplib`, `telnetlib`, `nntplib`, `xmlrpc`, `socketserver`, `wsgiref`, `asyncio`, `asynchat`, `asyncore`, `smtpd`, `selectors`, `syslog`, `webbrowser`, `antigravity`, the process modules `subprocess`, `multiprocessing`, `concurrent`, `pty`, `posix`, `nt`, `ctypes`, `platform`, `ensurepip`, `venv`, `tkinter`, `turtle`, `turtledemo`, `idlelib`, the clock modules `logging`, `timeit`, `sched`, `profile`, `cProfile`, the host and user modules `pwd`, `grp`, `getpass`, and the modules whose code the scan cannot read `builtins`, `importlib`, `runpy`, `pkgutil`, `zipimport`, `site`, `code`, `codeop`, `pickle`, `marshal`, `shelve`, `pydoc`, `doctest`, `unittest`, `pdb`, `bdb`, `trace`, `gc`, `inspect`, `annotationlib` (63 in all), and three more by top name: `sqlite3` (a database engine reads a clock through a query: `select date('now')`), `posixpath` and `genericpath` (they hold the functions of `os.path` itself), and the paths `uuid.uuid1`, `uuid.uuid6`, `uuid.uuid7`, `uuid.getnode`, `email.utils.make_msgid`, `resource.getrusage`, `xml.sax.parse`, `xml.sax.make_parser`, `xml.sax.expatreader`, `xml.sax.xmlreader`, `xml.sax.saxutils.prepare_input_source`, `xml.dom.pulldom`, `xml.dom.xmlbuilder`, `types.CodeType`, `types.FunctionType`, `string.Formatter`, `typing.get_type_hints`, `typing.ForwardRef`, `typing.evaluate_forward_ref`, `functools.singledispatch`, `functools.singledispatchmethod`, `enum.bltns`, `queue.time` (23), and the paths that find the home folder or the temp folder: `os.path.expanduser`, `pathlib.Path.home`, `tempfile.gettempdir`, `tempfile.gettempdirb`, and the module variable `tempfile.tempdir` (any use of it). (2) Any name, attribute chain or `getattr` with a literal name, resolved through import aliases, plain assignments of a name to an imported path (`x = shutil.os`, then `x.kill`), a literal dynamic import and modules that re-export others (`shutil.os.system`; a leading underscore on the root counts as none: `tempfile._os.times`), that reaches `os.system`, `os.popen`, `os.fork`, `os.forkpty`, `os.startfile`, `os.times`, `os.kill`, `os.killpg`, `os.uname`, `os.getlogin`, `os.getloadavg`, the environment reads `os.environ`, `os.environb`, `os.getenv` and `os.getenvb` (so `from os import environ` fails too), any `os.exec*`, `os.spawn*` or `os.posix_spawn*`, the clock reads `time.time`, `time.time_ns`, `time.monotonic`, `time.monotonic_ns`, `time.perf_counter`, `time.perf_counter_ns`, `time.process_time`, `time.process_time_ns`, `time.thread_time`, `time.thread_time_ns`, `time.clock_gettime`, `time.clock_gettime_ns`, `datetime.now`, `datetime.utcnow`, `datetime.today` and `date.today`, the hooks `sys.modules`, `sys._getframe`, `sys.meta_path`, `sys.path_hooks`, `sys.path_importer_cache`, `sys.settrace`, `sys.setprofile`, or a denied path; and, from an imported root, a later part that names a denied module (`pipeline_config.subprocess`; the string `sys.platform` aside), a standard-library module name or `ledger` right after `pipeline_config` (`pipeline_config.ledger`, `pipeline_config.os`), or a private name (`os._exit`). (3) On any object, every attribute in the check's `ANY_ATTR` list, which holds at least these: `now`, `utcnow`, `today`; the clock names of (2) but `time`; `system`, `popen`, `fork`, `forkpty`, `startfile`, `posix_spawn`, `posix_spawnp` and the eight `exec*` and eight `spawn*` names of `os`; `exec`, `eval`, `evaluate`, `_evaluate`; `__globals__`, `__code__`, `__closure__`, `__subclasses__`, `__builtins__`, `__self__`, `__getattribute__`, `__get__`, `__reduce__`, `__reduce_ex__`, `__loader__`, `__spec__`, `__annotations__`, `__annotate__`; `f_globals`, `f_locals`, `f_builtins`, `f_back`, `tb_frame`, `gi_frame`, `cr_frame`, `ag_frame`; the file times `st_mtime`, `st_ctime`, `st_atime`, `st_birthtime` and their `_ns` forms, `getmtime`, `getctime`, `getatime`, `ST_MTIME`, `ST_CTIME`, `ST_ATIME`; the home-folder and variable expanders `expanduser` and `expandvars`, whatever the object (`Path('~/x').expanduser()`, `posixpath.expanduser`); `home` on any object (`Path.home()`, `PosixPath.home()`, `Path().home()`, `PurePosixPath.home`); plus `__dict__` or `__getattr__` of an imported name. (4) The clock-default calls: `time.localtime`, `time.gmtime`, `time.ctime` and `time.asctime` with no time or `None`, `time.strftime` with one argument, `email.utils.formatdate` and `email.utils.localtime` with no time, any of them with a `*` or `**` argument, and any of them used as a value. (4a) The temp-folder creators `mkdtemp`, `mkstemp`, `mktemp`, `TemporaryFile`, `NamedTemporaryFile`, `TemporaryDirectory` and `SpooledTemporaryFile` of `tempfile`: with no `dir=` they pick the temp folder, which is a read of the machine, so each is denied unless the call passes an explicit `dir=` keyword that names a folder (an atomic write beside the page stays allowed). A `dir=None`, a `dir=` holding a `gettempdir()` or `gettempdirb()` value, a `*` or `**` argument that could hide the keyword, and any use that is not a direct call (an alias called without `dir=`, a `getattr`, the creator used as a value) are denied. (5) The forms that hide what runs: the names `exec`, `eval`, `compile`, `globals`, `locals`, `breakpoint`, `help`, `__builtins__`, `__loader__`, `__spec__`; a `getattr` with a computed name; `getattr` or `vars` used as a value; `__import__` used as a value or called with a computed name; `vars()` or `vars` of an imported name; `operator.attrgetter` or `operator.methodcaller` with a computed or denied name; an imported module, a module reached through another, or a dynamic import used as a value. The deny lists vouch for nothing outside the standard library, so the allowlist holds the rest (C-DASH-47 owns import provenance under R-DASH-17); what a scan of the text cannot see (a clock read inside a standard-library call the lists do not name, values that flow through attributes, containers or returns) falls to the runs: run (e) for a clock at second scale, run (d) for the environment.

**Evidence.** E3 (page bytes, the db file's stat) and E2 (the second spy file of S_spy, which logs any `Ledger` instantiation), plus a static parse of the script text (E3).

**Violation.** Any byte difference between the renders; a `ledger.db` created, changed or read into the output; a line in the `Ledger` spy file; a denied import, name, attribute or call, or a form the scan cannot read.

**Check.** `test_build_dashboard_replay.py::test_c_dash_22_*`, run from S_spy for the instantiation log and from S for the rest.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-22.replay.json`)** stored run pairs and script texts the verdict function must FAIL:
a. a page pair (db-free, junk db) whose blocks differ in one chip.
b. a junk `ledger.db` recorded with a new `st_mtime_ns`.
c. a page pair 1.1 s apart on the ledger with no `at`, whose `ledger_time` reads null in one and a clock time in the other.
d. the hand-dated pair with and without `TZ`, whose `dashboard-match` chips read `passed, 24 h old` and `stale: older than 24 h`.
e. a `Ledger` spy file holding one line.
f. a script text holding `import socket`.
g. a script text holding `from urllib.request import urlopen`.
h. a script text calling `datetime.now()`.
i. a script text calling `time.strftime("%Y-%m-%dT%H:%M:%S")`.
j. a script text calling `os.popen("date")`.
k. a script text holding `import ledger` (no standard library module and not `pipeline_config`).
l. a script text calling `shutil.os.system("date")` (`os` reached through a module that imports it).
m. a script text calling `eval("1 + 1")`.
n. a script text calling `uuid.uuid1()` (it reads the clock and the host's network address).
o. a script text reading `os.stat("x").st_mtime` (a file time).
p. a script text calling `os.environ.get("DASH_" + "WIDE")` (a computed key that run (d) cannot set).
q. a script text calling `sqlite3.connect(":memory:").execute("select date('now')")` (a clock read through a query).
r. a script text holding `os.environ.get('MY_FLAG') == 'debug'` (a variable tested against a literal that is not `1`).
s. a page pair from run (d) with the planted `HOME` and `TMPDIR` files, whose blocks differ in one chip (a script that reads either folder).
B_o: four seeded variants must fail through the real CLI: one that reads the gate table of an existing `ledger.db` instead of the lines (scope run c), one that fills a null `ledger_time` from `time.time()` (scope run e), one that measures the age with `time.mktime` (scope run d), and one that adds a line to a chip text when `BUILD_DASHBOARD_WIDE`, a name it holds as a literal, is set (scope run d).

**Tautology.** T7 wrong instance: run c hands the script an index that disagrees with the lines, so a build that reads the index shows the wrong ledger. T8 stale: an index lags the lines it was built from. T2 vacuous: run e on a ledger with no `at` is where a clock would show, and run d's zone jumps inside the measured span, where a zone-dependent age shows. Run d's `HOME` and `TMPDIR` start empty, so a read of either folder finds nothing to differ on (T2 vacuous); the planted files give it something to find, and the scan denies the lookups themselves. T3 loose: the second-value run stops a script that tests a variable only against `1`.

#### C-DASH-23 · Each gate phase reads the latest row of its own slug and stage: a failed latest row is red, no row is grey
Covers: R-DASH-04, R-DASH-10

**Predicate.** For every slug in view and each of the 13 gate phases, the chip is decided by the latest gate row (highest `id`) whose `slug` equals the slug and whose `stage` equals the phase name exactly. With no such row the chip is `{"color": "grey", "state": "not run", "reason": null, "text": "not run"}` (dashboard-match: text `skipped or not run`, C-DASH-27). When the latest row has status `fail` the chip is `{"color": "red", "state": "failed", "reason": null, "text": "failed"}`, whatever its inputs, items, checker, model or age hold. When it has status `pass` the chip is green `passed` or amber `stale`, as C-DASH-24 to C-DASH-27 and C-DASH-39 decide, never red or grey. No third status reaches a chip: a gate `status` other than `pass` or `fail` (`FAIL`, `failed`, an empty string) is a replay fault (R-DASH-03, C-DASH-20), so the run exits 2 and writes no page; a build that folds the case of the status differs from a correct one on no ledger that renders. An earlier row never decides, and "latest" follows the id, never the file order. A row of another slug, or one whose stage differs from the phase name in any byte (`Review`, `review `, `infra:review`), never decides the chip. The phases design-signoff, infra-proof and demo read no gate row of their own name: a gate row with one of those stages, failed or passed, leaves those chips as C-DASH-28 to C-DASH-31 make them.

**Formal.** `G(s, p) = [g ∈ gate rows | g.slug = s ∧ g.stage = p]`; `chip(s, p) = GREY` if `G = ∅`, `RED` if `max_id(G).status = fail`, else `∈ {GREEN, AMBER}`; for `p ∈ {design-signoff, infra-proof, demo}`, `chip(s, p)` is unchanged by adding gate rows with `stage = p`. Domain: every replayed gate row has `status ∈ {pass, fail}` (any other value is a replay fault, C-DASH-20), so the `else` branch holds exactly the rows with `status = pass`.

**Scope.** Each of the 13 gate phases with: no row; one passing row on clean inputs; one failing row on clean inputs; a failing latest row whose `inputs` is `"nonsense"`, whose stored file is deleted, and which has an open item; a passing latest row over an earlier failing one; a failing latest row over an earlier passing one. Also a hand ledger whose gate lines carry ids 9 (fail), then 5 (pass), in that file order; rows of a second slug; the near-miss stages above; and failing and passing gate rows with stage design-signoff, infra-proof and demo. Floor: 13 phases × 6 cases.

**Evidence.** E3 (the block read from the page re-read from disk) against the test's own replay of the lines (0.7), never the build's.

**Violation.** Any chip that differs in any of its four keys from the oracle's chip.

**Check.** `test_build_dashboard_chips.py::test_c_dash_23_*`: rows written with the real `ledger.py gate` (a failing status exits 1 and still writes the row), the floor's deleted file and the outside, missing and changed inputs of failed rows included (the tree changes after the write); hand lines only where the CLI cannot write the row (0.2): ids 9 then 5 in that file order (case c), `inputs` `"nonsense"` (case e and the floor), a wrong `input_hash` on a failed row, and the ids 3 and 7 that the stored cases a and b carry (a live run writes those rows with the CLI). The cases of the R-DASH-04 Pass/fail line also run on the starter copy (`test_c_dash_23_starter`, 0.3).

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-23.chips.json`)** stored ledgers, each with the block a wrong build rendered from it, which the verdict function must FAIL:
a. a failing `review` row (id 7) over a passing one (id 3); block `review` green.
b. a passing `review` row (id 7) on clean inputs over a failing one (id 3); block `review` red.
c. lines with ids 9 (fail), then 5 (pass), in that file order; block green.
d. no `claim` row; block `claim` = `{"color": "amber", "state": "stale", "reason": "no row", "text": "stale: no row"}`.
e. a failing latest `handoff` row whose `inputs` is `"nonsense"`; block amber `inputs not parsed`.
f. slug A with no `review` row and slug B with a failing one; block A's `review` red.
g. a failing gate row with stage `demo` while every element of the slug holds a `DEMO-` yes; block `demo` red.
h. a passing latest `review` row on clean inputs; block `{"color": "red", "state": "passed", "reason": null, "text": "passed"}`.
i. a failing gate row with stage `Review` and no `review` row; block `review` red.
B_o: two seeded variants must fail through the real CLI: one that takes the last line in file order (case c), and one that reads red when any row of the stage failed (case b).

**Tautology.** T8 stale: cases a, b and c make the latest row disagree with an earlier one. T7 wrong instance: cases f and i offer a row of the wrong slug or stage. T10 same-source oracle: the oracle replays the lines itself.

#### C-DASH-24 · A passing latest row reads amber for the first of reasons 1 to 6, in the spec's order
Covers: R-DASH-04

**Predicate.** For a passing latest gate row of any gate phase except dashboard-lint (whose steps 1 to 6 read the live page for one path: C-DASH-39), the first hit below makes the chip amber `stale` with `text` = `stale: ` + reason; no hit leads on to reason 7 (C-DASH-25):
1. `inputs not parsed` when `inputs` is absent, is not a string, is not JSON, is not a non-empty list (§4 question 1), or holds an element that is not an object with a string `path` and a string `sha256`; tested once, on the whole.
2. to 5. For each stored path in ascending code point order: `input outside repo` when the path is absolute, holds a `..` segment, or resolves outside R with links followed (the text never holds the path); `input missing <path>` when it names no regular file after following links (no file, a directory, a dangling link, or a FIFO, which is never opened); `input unreadable <path>` when its bytes cannot be read; `input changed <path>` when the lower-case hex sha256 of its bytes differs, as a string, from the stored one (a stored value in upper case differs, whatever bytes it names). The first path with a hit decides; `<path>` is the stored string as stored (a stored `./a.md` reads `input changed ./a.md`, never a normalized `a.md`).
6. `input hash differs` when no path hits and the hash oracle (0.10) over the stored pairs differs, as a string, from the row's `input_hash` (an upper-case `input_hash` differs). Reason 6 is tested only after every path: a wrong `input_hash` never hides a path hit. This compare and the sha256 compare of reason 5 are exact string compares, as `ledger.py` makes its own: `resume` tests `g["input_hash"] != digest` and counts a stored pair changed unless it equals the pair formed now, and the CLI writes lower-case hex only, so a value in another case comes only from a hand line and never reads green.

**Formal.** `parsed(x) ⇔ type(x) is str ∧ (v := json.loads(x)) is a list ∧ v ≠ [] ∧ ∀ e ∈ v: type(e) is dict ∧ type(e.get("path")) is str ∧ type(e.get("sha256")) is str`; `reason = first([NP | ¬parsed] + [r(p) | p ∈ sorted(paths)] + [HD | H(pairs) ≠ row.input_hash])`, with `r(p)` the first of outside, missing, unreadable and changed, `changed(p) ⇔ sha256(bytes(p)).hexdigest() ≠ stored_sha256(p)`, `≠` an exact string compare (no case folding, no trimming) and `p` in each text the stored string, unnormalized.

**Scope.** Reason 1: `inputs` of `"nonsense"`, `"[]"` (with `input_hash` the sha256 of no bytes), `"{}"`, `"[1]"`, `"[{\"path\": \"a.md\"}]"`, a `sha256` of 5, null, absent, and the number 5. Reasons 2 to 5: `../x` (with a file there), `a/../a.md`, an invented absolute path, the absolute path of a file inside R, a link inside R to a file outside it, a link inside R to a file inside it (green, then `input changed <link>` after its target is edited), a dangling link, a directory, a FIFO, a mode-000 file, an edited file (`input changed a.md`), a deleted file (`input missing a.md`), the path `./a.md` as the real CLI stores it, edited (`input changed ./a.md`) and deleted (`input missing ./a.md`), a stored sha256 in upper case over unchanged bytes (`input changed a.md`). Order: `a.md` edited with `b.md` deleted (`input changed a.md`); `a.md` deleted with `b.md` edited (`input missing a.md`); `B.md` edited with `a.md` deleted (`input changed B.md`); `../x` with `a.md` edited (`input outside repo`); a wrong stored hash with `a.md` deleted (`input missing a.md`) and with `a.md` edited (`input changed a.md`). Reason 6: a wrong stored hash with every file unchanged; the right `input_hash` in upper case (`input hash differs`); and the prefix pair: files `a` and `a b` stored by the real `ledger.py gate --input a --input 'a b'`, with the content of `a` chosen so that its sha256 starts with one of `c` to `f`, where sorting the paths and sorting the lines give different hashes (the test asserts that they differ): the chip reads green. Undo: an edit undone reads green again. A run that cannot make a mode-000 file unreadable (a superuser run) cannot build that case and FAILS (0.14).

**Evidence.** E3 (blocks re-read from disk after the test changed the tree).

**Violation.** A green chip while any reason holds (the worst case); amber with another reason or path than the oracle's; an outside reason whose text holds the path; a run that hangs on the FIFO (the 60 s timeout FAILS).

**Check.** `test_build_dashboard_chips.py::test_c_dash_24_*`: rows written by the real `ledger.py gate` wherever the CLI can store the case (the absolute path of a file inside R included), then the tree changed; hand lines only where the CLI cannot write the row (0.2): malformed `inputs`, the invented absolute path (no file to hash), the FIFO (no CLI call may open it), a wrong `input_hash` (case i and the two wrong-hash order cases) and the upper-case sha256 and `input_hash` (the CLI writes lower case only); each expected reason taken from the oracle, and `test_c_dash_24_oracle_literal_cases` checks the oracle's reason for the `./a.md`, upper-case and wrong-hash order cases against the literal reasons of the Scope (T10). The cases of the R-DASH-04 Pass/fail line also run on the starter copy (`test_c_dash_24_starter`, 0.3).

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-24.chips.json`)** stored cases (row, tree facts, rendered chip) the verdict function must FAIL:
a. `inputs` `"nonsense"`; chip green.
b. `inputs` `"[]"` with the hash of no bytes; chip green.
c. stored `../x` with a file there; chip `stale: input missing ../x`.
d. stored `/acme-root/a.md`; chip `stale: input outside repo /acme-root/a.md`.
e. `a.md` edited, `b.md` deleted; chip `stale: input missing b.md`.
f. `B.md` edited, `a.md` deleted; chip `stale: input missing a.md`.
g. a FIFO `p`; recorded outcome a timeout.
h. a directory `d`; chip `stale: input unreadable d`.
i. every file unchanged, wrong `input_hash`; chip green.
j. the prefix pair; chip `stale: input hash differs`.
k. an edit undone; chip `stale: input changed a.md`.
l. a link inside R to a file outside it; chip green.
B_o: seven seeded variants must fail through the real CLI: one that sorts paths case-folded (case f), one that hashes the sorted lines (case j), one that accepts any list for reason 1 (`"[1]"`), one that tests reason 6 before the paths (the two wrong-hash order cases), one that names the path normalized (the `./a.md` cases), and two that fold the case of the hex, one per compare (the upper-case sha256 and `input_hash` cases).

**Tautology.** T3 loose: cases b, i and l stop a check that accepts too much, and the two upper-case cases stop a compare that folds case. T12 fixture echo: every case also runs live on a fresh tree, so a build tuned to the stored chips fails there. T2 vacuous: the prefix case first asserts that the two orders give different hashes. T10 same-source oracle: the oracle's reasons for the cases no lettered case pins are checked against the literal reasons of the Scope, so an oracle that shares a build's slip shows before any build exists.

#### C-DASH-25 · Reason 7 counts the open items of the latest row only, after the closes in file order
Covers: R-DASH-03, R-DASH-04

**Predicate.** When reasons 1 to 6 find nothing on a passing latest gate row, the chip reads amber with reason `open findings <n>` exactly when n ≥ 1, where n counts the item rows, of any slug, whose `gate_id` equals that row's `id` and whose `status` is exactly `open` after every `item_close` line was applied in file order (0.7). Items on an earlier row of the same slug and stage never count. A close before its item line does nothing, a double close is fine (exit 0), a hand item whose status is `closed` or `Open` is not open, and a close of an unknown id does nothing. Reasons 1 to 6 come first, and a failed latest row reads red whatever its items.

**Formal.** `open(r) = |{i ∈ items after the closes | i.gate_id = r.id ∧ i.status = "open"}|`; the reason is `"open findings " + str(open(r))` iff `r.status = pass ∧ reasons1to6(r) = ∅ ∧ open(r) ≥ 1`.

**Scope.** A passing `handoff` row with one open item (`ledger.py item --gate`), then closed (`ledger.py item --close`); two open items; an open item on an earlier row only; an `item_close` line before its item line; a double close; hand items with status `closed` and `Open`; an item written under another slug on this row; an open item plus an edited input; a failing latest row with an open item; a close of an unknown id.

**Evidence.** E3 (blocks re-read) after real `ledger.py item` writes; hand lines only where the CLI cannot write the row (0.2): the early close and its item (an `item_close` line before its item line), the odd statuses (`closed`, `Open` and the other near-miss spellings), and the gate rows under two CLI items, one with a wrong `input_hash` and one with `inputs` `"nonsense"`.

**Violation.** An open item that leaves the chip green, a wrong n, an item of an earlier row counted, a close applied before its item exists, or reason 7 shown ahead of reasons 1 to 6.

**Check.** `test_build_dashboard_chips.py::test_c_dash_25_*`. The open item of the R-DASH-04 Pass/fail line, then its close, also run on the starter copy (`test_c_dash_25_starter`, 0.3).

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-25.chips.json`)** stored cases the verdict function must FAIL:
a. one open item on the latest row; chip green.
b. two open items; chip `stale: open findings 1`.
c. an open item only on an earlier row of the stage; chip `stale: open findings 1`.
d. an `item_close` line before its item line; chip green.
e. a hand item with status `closed`; chip `stale: open findings 1`.
f. a hand item with status `Open`; chip `stale: open findings 1`.
g. an item of slug B on slug A's latest row; chip green.
h. an open item and an edited input; chip `stale: open findings 1`.
i. a failing latest row with an open item; chip amber.
j. a double close; recorded outcome exit 2.
B_o: two seeded variants must fail through the real CLI: one that applies every close before any item (case d) and one that counts only items of the row's slug (case g).

**Tautology.** T8 stale: case c gives open items to a row that is no longer latest. T3 loose: cases e and f stop a status test looser than exactly `open`.

#### C-DASH-26 · The spec-inspection chip adds `not an inspection row` after reason 7, and only there
Covers: R-DASH-05

**Predicate.** For the spec-inspection phase, when the latest row passed and reasons 1 to 7 find nothing, the chip reads amber `not an inspection row` exactly when the row's `checker` is not the string `inspection` byte for byte, or its `model` is not a string, or `model.strip()` (Python's `str.strip()` with no argument) is empty; otherwise green `passed`. A failed latest row reads red whatever its checker and model; reasons 1 to 7 come first; no other phase reads this reason.

**Formal.** `r8(r) ⇔ r.stage = spec-inspection ∧ r.status = pass ∧ reasons1to7(r) = ∅ ∧ (r.checker ≠ "inspection" ∨ type(r.model) is not str ∨ r.model.strip() = "")`.

**Scope.** The spec's four cases (a failed row with no model reads red; `--checker spec_check.py --model opus` reads amber; `--checker inspection` with no `--model` reads amber; both read green), written with the real `ledger.py gate`; rows the real `ledger.py gate` writes with model `""`, `"   "`, `"\t\n"` and `"\u3000"` (amber) and `"  opus  "` (green), and checker `Inspection` and `inspection ` (amber); hand lines, since the CLI stores only strings (0.2), with model 5, model `true` and no `model` key (amber); an open item on a row with a wrong checker (`open findings 1`); a passing `review` row with checker `x` and no model (green).

**Evidence.** E3 (blocks re-read from disk).

**Violation.** A green spec-inspection chip on a wrong checker or a blank or non-string model; amber on a valid row; the reason on another phase or ahead of reasons 1 to 7; a failed row that is not red.

**Check.** `test_build_dashboard_chips.py::test_c_dash_26_*`. The spec's four cases also run on the starter copy (`test_c_dash_26_starter`, 0.3).

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-26.chips.json`)** stored cases the verdict function must FAIL:
a. checker `spec_check.py`, model `opus`; chip green.
b. checker `inspection`, model null; chip green.
c. checker `inspection`, model `"   "`; chip green.
d. checker `inspection`, model `"\u3000"`; chip green.
e. checker `inspection`, model 5; chip green.
f. checker `Inspection`, model `opus`; chip green.
g. a failed latest row with no model; chip `stale: not an inspection row`.
h. a passing `review` row with checker `x`; chip `stale: not an inspection row`.
i. an open item and a wrong checker; chip `stale: not an inspection row`.
j. checker `inspection`, model `"  opus  "`; chip `stale: not an inspection row`.
B_o: two seeded variants must fail through the real CLI: one that tests only the truth of `model` (case c) and one that strips spaces alone (case d).

**Tautology.** T3 loose: cases b to f stop a looser test, case j a stricter one. T15 shared misunderstanding: the strip rule is quoted from R-DASH-05, which names it as the test `gate_phase.py` applies.

#### C-DASH-27 · The dashboard-match chip measures ledger time minus the row's `at`, read naively; exactly 86 400 s is not older
Covers: R-DASH-05, R-DASH-10

**Predicate.** For the dashboard-match phase, a latest row that passed and on which reasons 1 to 7 find nothing reads amber `age unknown` when the time oracle (0.10) rejects the row's `at` or the block's `ledger_time`. Otherwise let `age` be the time oracle's reading of `ledger_time` minus its reading of `at`, in seconds, taken as the difference of the two naive readings with no zone, clock or locale. The chip reads amber `older than 24 h` when `age` > 86 400, and else green with `text` = `passed, <n> h old`, where n = ⌊age / 3600⌋ written in decimal with no padding. The 86 400 is fixed: no config key, row field or argument changes it. A failed latest row reads red `failed` whatever its age; no row reads grey with text `skipped or not run`. Since `ledger_time` is the greatest string `at` over every replayed line (0.7), a later line of any op, an `item_close` line included, ages the chip. The time oracle accepts an hour written with one digit (`2026-11-20T9:00:00`), so such an `at` is read, never `age unknown`; and since a one-digit hour can sort above a later time as a string (`…T9:00:00` above `…T10:30:00`), `age` can be negative: it then reads green with the same n = ⌊age / 3600⌋, the floor (−5 400 s reads `passed, -2 h old`), never truncated toward zero, clamped to 0 or made positive.

**Formal.** `age = (strptime(lt, F) − strptime(at, F)).total_seconds()` with `F = "%Y-%m-%dT%H:%M:%S"`; `reason = "age unknown"` if either call raises, `"older than 24 h"` if `age > 86400`; else `chip = {green, passed, null, "passed, " + str(⌊age / 3600⌋) + " h old"}`.

**Scope.** Hand-dated lines (a passing `dashboard-match` gate row whose stored inputs match the tree, then an `artifact` line, an `item_close` line or another gate row that sets `ledger_time`), checked against the same rows written by the real `ledger.py gate` wherever the clock allows. Ages: 0 s, 3 599 s, 23 h, 23 h 59 m 59 s, exactly 86 400 s, 86 401 s and 25 h. Row `at` values `2026-11-20 10:00:00` (a space), `2026-11-20T10:00:00Z`, `2026-11-20T10:00:00+00:00`, `2026-11-20T10:00:00.5` and `2026-11-20`, each `age unknown`. A one-digit hour: a row at `2026-11-20T9:00:00` with the newest line at `2026-11-20T9:30:00` (`passed, 0 h old`), and the negative age, a row at `2026-11-20T10:30:00` with the newest string `at` `2026-11-20T9:00:00` (−5 400 s, `passed, -2 h old`, `ledger_time` `2026-11-20T9:00:00`). A newest artifact line with `at` `zzz` (`ledger_time` `zzz`, `age unknown`). The newest `at` held by an `item_close` line. The newest `at` held by a line in the middle of a 2 001-line ledger, with a lower id than the last line, so a build that reads only the head, the tail or the highest id shows. A `.truth/pipeline.toml` holding `max_age_hours = 1` at top level and under a `[dashboard]` table, and a row whose `report` holds `{"max_age_hours": 1}`, each with a 23 h row (green `passed, 23 h old`). An open item on a 25 h row (`open findings 1`), a failed 25 h row (red), and no row (grey `skipped or not run`).

**Evidence.** E3 (the block re-read from disk) against the time oracle and the test's own `ledger_time`.

**Violation.** Any chip that differs from the oracle's in any key: a green chip past 86 400 s, an amber one at or under it, an `at` read that the time oracle rejects, or an age measured against the clock or against a line other than the one holding the greatest `at`.

**Check.** `test_build_dashboard_chips.py::test_c_dash_27_*`; `test_c_dash_27_oracle_age_table` and `test_c_dash_27_oracle_literal_cases` check the oracle's chips and its `ledger_time` against the literal ones of the age table and the Scope, before any build exists (T10). The cases of the R-DASH-05 Pass/fail line (25 h, 23 h, exactly 86 400 s, `max_age_hours` in the config, a `[dashboard]` table and a row's report, no row) also run on the starter copy (`test_c_dash_27_starter`, 0.3).

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-27.chips.json`)** stored ledgers, each with the chip a wrong build rendered, which the verdict function must FAIL:
a. a 25 h row; chip `passed, 25 h old`.
b. a row exactly 86 400 s old; chip `stale: older than 24 h`.
c. a row 23 h 59 m 59 s old; chip `passed, 24 h old`.
d. a row `at` with a space separator, 1 h old; chip `passed, 1 h old`.
e. a row `at` ending in `Z`, 1 h old; chip `passed, 1 h old`.
f. a newest artifact line with `at` `zzz`; chip `passed, 0 h old`.
g. the newest `at` on an `item_close` line 25 h after the row; chip `passed, 0 h old`.
h. the newest `at` on a middle line; block `ledger_time` equal to the last line's `at`.
i. `max_age_hours = 1` in the config and a 23 h row; chip `stale: older than 24 h`.
j. a failed 25 h row; chip `stale: older than 24 h`.
k. an open item on a 25 h row; chip `stale: older than 24 h`.
l. no row; chip `{"color": "grey", "state": "not run", "reason": null, "text": "not run"}`.
B_o: seven seeded variants must fail through the real CLI: one that rounds the hours (case c), one that parses with `datetime.fromisoformat` (case d), one that takes `ledger_time` from the line with the highest id (case h), one that reads only a two-digit hour (the one-digit-hour cases), and three that the negative-age case stops: one that truncates the hours toward zero, one that clamps a negative age to 0 and one that takes the absolute age.

**Tautology.** T3 loose: cases d and e stop a reader wider than the one format, and the one-digit-hour case stops one narrower than it. T8 stale: case h stops a `ledger_time` that is not the greatest. T10 same-source oracle: the oracle's chips for the age table and the one-digit-hour cases are checked against literal chips, so an oracle that rounds, truncates or clamps as a build might shows before any build exists. T4 proxy: the age comes from two strings of the ledger, never the clock; C-DASH-22 runs the same ledger 1.1 s apart and under a zone whose clocks jump.

#### C-DASH-28 · design-signoff and demo read the slug's elements and each one's latest admitted sign-off, and never read amber
Covers: R-DASH-06

**Predicate.** For a slug in view, its elements are the distinct `from_id` values of its own link rows whose `from_kind` is exactly `element`; a link of another slug, or one whose `from_kind` differs (`Element`, `requirement`, or `element` named only as `to_kind`), adds none. For each element, design-signoff takes the latest (highest id) signoff row, of any slug, with that `element_id` whose `decision_id` does not start with the five characters `DEMO-`, and demo takes the latest one whose `decision_id` does; the prefix test is case-sensitive and anchored at the first character. Each phase then reads: no element → grey `not run`; else any element whose latest admitted verdict is `no` → red `failed`; else any element with no admitted row → grey `not run`; else green `passed`. `reason` is null and `text` is the state word. Neither phase ever reads amber, and gate rows with their stage names change nothing (C-DASH-23).

**Formal.** `E(s) = {l.from_id | l ∈ links, l.slug = s, l.from_kind = "element"}`; `adm_ds(r) ⇔ ¬r.decision_id.startswith("DEMO-")`, `adm_demo(r) ⇔ r.decision_id.startswith("DEMO-")`; `v(e) = max_id({r ∈ signoffs | r.element_id = e ∧ adm(r)}).verdict`; `color = grey` if `E = ∅`, `red` if `∃ e: v(e) = no`, `grey` if `∃ e: v(e)` undefined, else `green`. Domain: every replayed signoff row has `verdict ∈ {yes, no}` (any other value, `Yes` or `maybe`, is a replay fault, C-DASH-20, so the run exits 2 and writes no page), so `v(e)` is `yes`, `no` or undefined, and a build whose grey test, after the red one, asks "not `yes`" where this asks "undefined" differs from it on no ledger that renders.

**Scope.** The spec's cases, written with the real `ledger.py link` and `signoff`: no element link; two elements, one `yes` and one with no row; then a `no` on the second; then a later `yes`; a `DEMO-1` `yes` on every element; a later `DEMO-2` `no` on one. Plus: a `no` on one element with no row on the other (red); hand signoff lines with ids 9 (`no`) then 5 (`yes`) in that file order (red); a signoff written under another slug (it counts); an element linked twice (it counts once); a link of slug B to an element while the slug in view is A (it adds none); `from_kind` `Element` and `requirement` (no element); decision ids `demo-1` and ` DEMO-1` (design-signoff admits them) and `DEMO-` alone (demo admits it). Floor: both phases on every case.

**Evidence.** E3 (the block re-read from disk).

**Violation.** Any chip of the two phases that differs from the oracle's, or any amber chip of either.

**Check.** `test_build_dashboard_chips.py::test_c_dash_28_*`. The sign-off sequence and the `DEMO-1` and `DEMO-2` cases of the R-DASH-06 Pass/fail line also run on the starter copy (`test_c_dash_28_starter`, 0.3).

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-28.chips.json`)** stored cases the verdict function must FAIL:
a. no element link; design-signoff green.
b. two elements, one `yes` and one with no row; chip green.
c. one element `no`, the other with no row; chip grey.
d. a `no`, then a later `yes` on the same element; chip red.
e. hand lines id 9 `no` written before id 5 `yes`; chip green.
f. only a `DEMO-1` `yes` on the element; design-signoff green.
g. only a `demo-1` `yes` on the element; demo green.
h. the element's `yes` written under another slug; chip grey.
i. slug B's link to an element signed `yes`, slug A with no element link; A's design-signoff green.
j. a link with `from_kind` `requirement`; its `from_id` counted as an element.
k. two elements, one `yes` and one with no row; chip `{"color": "amber", "state": "stale", "reason": "unsigned", "text": "stale: unsigned"}`.
B_o: three seeded variants must fail through the real CLI: one that filters signoffs by slug (case h), one in which design-signoff admits every row (case f), and one that folds the elements with worst() (case k).

**Tautology.** T3 loose: cases f and g stop a prefix test that ignores case or position. T7 wrong instance: cases h and i stop reading another slug's rows the wrong way round. T15 shared misunderstanding: the admit rules are quoted from R-DASH-06, never taken from the build.

#### C-DASH-29 · infra-proof reads the config as the spec defines it and calls `evaluate_runner` once per runner and slug with the full replayed rows
Covers: R-DASH-07

**Predicate.** (1) The config is readable exactly when `.truth/pipeline.toml` is a regular file that `tomllib` parses and whose top level holds a table `runners`. A missing file, a directory in its place, a mode-000 file, a TOML syntax error, a byte that is not UTF-8, no `runners` key, and `runners = 5` each read as not readable; the run still exits 0 and writes the page. (2) With a readable config, for each slug in view that has an `infra:` gate row and each table under `runners` whose `kind` is not the string `local` (a missing or non-string `kind` included), `pipeline_config.evaluate_runner` is called exactly once. It is never called for a local runner, and at most once per (runner, slug) for any slug. An entry of `runners` whose value is no table (a string, a number, a boolean, an array) counts as a non-local runner that is not proven: `evaluate_runner` is never called for it (it has no `tbl` and no `kind`), and it is required for every slug that has an `infra:` row (C-DASH-30). Each call gets: `repo` whose realpath is R's; `name`, the table's key; `tbl`, equal to `tomllib`'s parse of that table; `used_by`, equal to `[]`; `slug`, the slug; `gate_rows`, a list of dictionaries in which each gate row of the slug appears exactly once and any other gate row at most once, each with exactly the keys `id`, `slug`, `stage`, `checker`, `status`, `input_hash`, `inputs`, `report`, `model` and `at` and the replayed values; `item_rows`, a list in which each item row, of any slug, whose `gate_id` is the id of one of the slug's gate rows appears exactly once and any other item row at most once, with exactly the keys `id`, `slug`, `gate_id`, `text`, `status`, `closed_by` and `at`, its `status` and `closed_by` as they stand after the closes; and `col`, an object whose type is exactly `pipeline_config.Collector`, whose `items` is empty, and which no earlier call received. (3) The chip follows the returned `info` (C-DASH-30): `proven` true greens the runner only when no proof reads red or amber, and `proven` not true never leaves it green; an entry that is no table has no `info` and never leaves it green.

**Formal.** `tables(cfg) = {n ∈ runners | runners[n] is a table}` and `nontable(cfg) = runners ∖ tables(cfg)`, with `nonlocal(cfg) = {n ∈ tables(cfg) | kind(n) ≠ "local"}`: `∀ s ∈ view ∩ slugs_with_infra, n ∈ nonlocal(cfg): |calls(n, s)| = 1`; `∀ n ∈ local(cfg) ∪ nontable(cfg): |calls(n, ·)| = 0`; `∀ n, s: |calls(n, s)| ≤ 1`; `∀ call: call.name ∈ tables(cfg)`; `∀ g ∈ gate(s): count(g, call.gate_rows) = 1`; `∀ g ∈ gate: count(g, call.gate_rows) ≤ 1`; `∀ i ∈ item, i.gate_id ∈ ids(gate(s)): count(i_after_closes, call.item_rows) = 1`; `∀ i ∈ item: count(i_after_closes, call.item_rows) ≤ 1`; `type(call.col) is Collector ∧ call.col.items = [] ∧ call.col` fresh.

**Scope.** Not readable: the seven configs of (1), each with a passing `infra:r` row (chip `stale: no config`) and with a failed one (chip red). Readable, run from S_spy: a config with runners `r` (`ci-hosted`, `workflow` set, `proof = ["lint", "canary"]`), `e` (`self-hosted-ephemeral`, `workflow` and `infra` set, `proof = ["lint"]`), `u` (no `kind`, `proof = ["lint"]`) and `loc` (`local`), plus `t`, an entry that is no table (`t = "ci-hosted"`), over slug A (with `infra:r`, `infra:e`, `review` and `claim` rows, an open item on its `infra:r` lint row written under slug B, and an item on its `review` row closed with `item --close`) and slug B (no `infra:` row). Not a table, on a config holding only `t` (`t = "ci-hosted"`) with a passing `infra:t` row (chip `stale: proof unread (t)`, no recorded call) and with a failed one (chip red). Doctored, on a config holding only `r` with both proofs passing: the doctor file sets `proven` false while every proof reads `pass` (chip `stale: proof unread (r)`), and sets `proven` true while lint reads `stale` (chip `stale: proof stale (r/lint)`).

**Evidence.** E2 (the spy file, written by the test's wrapper around the pinned function) and E3 (the block re-read from disk).

**Violation.** A crash or a missing page on a config that is not readable; a call missing, repeated, made for a local runner or made for a name that is no table under `runners` (an entry that is no table included); an argument that differs from the above; a chip that does not follow the returned `info`, or a green chip for an entry that is no table; a block whose slugs differ from the view, so a slug's calls and chip would go unjudged (the view is the run's `--slug` values or the slugs of the replayed rows, R-DASH-03, never the block's own list).

**Check.** `test_build_dashboard_rings.py::test_c_dash_29_*`, run from S_spy.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-29.rings.json`)** stored cases (ledger, config, spy lines, block) the verdict function must FAIL:
a. a config with a TOML syntax error and a passing `infra:r` row; recorded exit 1 with a traceback, or exit 1 after the page was written with the right chip.
b. a config holding a byte that is not UTF-8; recorded exit 1; with a failed `infra:r` row, exit 0 but no page; exit 0 with one recorded `evaluate_runner` call (a config that is not readable names no runner).
c. `runners = 5` and a passing `infra:r` row; chip green; with a failed `infra:r` row instead, chip `stale: no config`.
d. a spy line whose `gate_rows` lack slug A's `review` row.
e. a spy line whose `gate_rows` hold A's `infra:r` lint row twice.
f. a spy line whose `item_rows` lack slug B's item on A's lint row.
g. a spy line in which the closed `review` item reads status `open`.
h. a spy line whose gate dictionaries lack `model`, or carry an extra key `op`; the spy line of `u` (no `kind`, so its rows are never read) whose gate rows are lists in column order, not dictionaries.
i. two spy lines for (`r`, A); no spy line for (`e`, A); two spy lines for (`r`, B), a slug with no `infra:` row.
j. a spy line for `loc`.
k. a spy line whose collector is not exactly a `Collector`, holds items, or was seen by an earlier call.
l. a spy line with `used_by` `["build"]`.
m. doctored `proven` false with every proof `pass`; chip green.
n. doctored `proven` true with lint `stale`; chip green.
o. a block that leaves out slug A, which the replayed rows put in view (no `--slug`); a block that adds a slug C that no row names; under `--slug A` (the stored base `slug_flag_a`: the scope run plus a passing `infra:r` row of slug C), a block that also shows B and C, with C's runners called; a block that shows slug A twice, a green copy first.
p. a spy line whose `repo` is the working folder, not R; a spy line for `r` whose `tbl` is the table of `u`; a spy line for `gone`, a name that is no table under `runners`; a spy line for `t`, an entry that is no table (`t = "ci-hosted"`).
q. `runners = {t = "ci-hosted"}` and a passing `infra:t` row; chip green; with a failed `infra:t` row instead, chip `stale: proof unread (t)`.
B_o: four seeded variants must fail. Three run through the real CLI from a temp copy of S whose wrapper hands the pinned function what the variant would (the S_spy boundary), each after a clean baseline run and with a canary that proves the change fired: one that passes only the rows whose stage is `infra:` plus the runner name (case d), one that passes only the items of the slug (case f), and one that reuses one `Collector` for every call (case k). The fourth, one that greens a runner whose proofs all pass without reading `proven` (case m), is a block fault: the chip that build would write, put on a real run's block, since no boundary outside `dashboard.py` can make it. Source mutants of `dashboard.py` belong to the mutation sweep (R18) once it exists.

**Tautology.** T5 read-own-write: the spy file is written by the test's wrapper, never by `dashboard.py`. T6 mock: the wrapper calls the pinned original and passes its `info` through untouched unless the doctor file names that call. T3 loose: cases d to h stop a call that hands the function a narrowed or reshaped ledger. T13 scope from sink: the slugs judged are the view the run defines (R-DASH-03), never the block's list, so case o stops a block that hides a slug, adds one, shows one twice, or ignores `--slug`.

#### C-DASH-30 · Each required proof's verdict maps to one color and reason, and the first reason in (runner, proof) code point order names the chip
Covers: R-DASH-07

**Predicate.** For a slug with an `infra:` gate row and a readable config, take for each non-local runner whose entry is a table the `info` that `evaluate_runner` returns; an entry of `runners` that is no table (C-DASH-29) has no `info` and reads as a runner whose `proven` is not true and which holds no proof. Each entry of `info["proofs"]` maps by its `verdict`: `pass` → green, `failed` → red, `missing` → amber `proof missing`, `stale` → amber `proof stale`, `open` → amber `proof has open findings`, `unknown` → amber `proof unread`. A runner whose `proven` is not true, and none of whose proofs reads red or amber, reads amber at runner level with `proof unread`. The chip is red `failed` when any proof (or an edge row of C-DASH-31) reads red; else amber when any reads amber, with `reason` the first in ascending code point order of (runner, proof), a runner-level reason first within its runner, and `text` either `stale: <reason> (<runner>/<proof>)` or `stale: <reason> (<runner>)`; else green `passed`. Every non-local runner of the config, an entry that is no table included, is required for every slug with an `infra:` row, including a runner the slug never wrote a row for (the default of the spec's open question 9). An entry that is no table reads amber at runner level with `proof unread`, text `stale: proof unread (<runner>)`, ordered with the other runner-level reasons.

**Formal.** `proven(n) = false` and `proofs(n) = ∅` for an entry n that is no table. `amber = sort([(n, 0, "", "proof unread") | ¬proven(n) ∧ no red or amber proof of n] ∪ [(n, 1, p, MAP[v(n, p)]) | MAP[v(n, p)] amber])` by `(runner, rank, proof)`; `chip = red` if any red, `amber(amber[0])` if `amber ≠ []`, else `green`.

**Scope.** The spec's cases on runner `r` (`ci-hosted`, `proof = ["lint", "canary"]`): canary failed, then a later lint pass (red); canary pass and no lint row (`stale: proof missing (r/lint)`); both pass (green); one runner file edited (`stale: proof stale (r/canary)`, since `canary` sorts first); a runner `e` (`ci-hosted`) whose `proof` is `[]`, missing, or the string `"lint"`, with a passing `infra:e` row (`stale: proof unread (e)`); `proof = ["lint", "lint"]` with a passing lint row (`stale: proof unread (r)`). Plus: an open item on the latest lint row (`stale: proof has open findings (r/lint)`, then green after `item --close`); the runner's `workflow` file missing (`stale: proof unread (r/canary)`, each proof reading `unknown`); `kind = "cloud"` (the same); runners `a` stale and `b` missing (`a` names the chip); `a` with `proof = []` and `b` stale (`stale: proof unread (a)`); runners `B` and `a` both amber (`B` first, by code point); proofs `Lint` and `canary` both missing (`Lint` first); `a` amber and `b` red (red); a slug whose rows are only for `r` while the config also requires `e` (`stale: proof missing (e/lint)`); and, with `t` an entry that is no table (`t = "ci-hosted"`): `t` alone with a passing `infra:t` row (`stale: proof unread (t)`) and with a failed latest one (red); `t` beside a passing `r` (`stale: proof unread (t)`), also when the slug wrote no `infra:t` row, and for a second slug with an `infra:r` row only; `t` beside `r` with a stale lint (`stale: proof stale (r/lint)`, since `r` sorts first); `a` and `Z`, non-table entries, each beside `r` with a stale lint (`a` sorts before `r`, so `stale: proof unread (a)`; `Z` sorts before both, so `stale: proof unread (Z)`). For every case the test computes the expected chip from the `info` values the spy recorded (C-DASH-29) and also checks the literal texts above.

**Evidence.** E3 (the block re-read from disk) and E2 (the spy's recorded `info`).

**Violation.** A chip that differs from the oracle's; a green chip while a required proof reads anything but `pass`, a runner's `proven` is not true, or a runner's entry is no table.

**Check.** `test_build_dashboard_rings.py::test_c_dash_30_*`, run from S_spy.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-30.rings.json`)** stored cases the verdict function must FAIL:
a. canary failed, then a later lint pass; chip green, or chip red with text `failed (r/canary)` (a chip's text is the state word, then `: <reason>` only for `stale`).
b. canary pass and no lint row; chip green.
c. a runner file edited; chip `stale: proof stale (r/lint)`.
d. `proof = []` with a passing `infra:e` row; chip green.
e. `["lint", "lint"]` with a passing lint row; chip green.
f. an open item on the latest lint row; chip green.
g. the `workflow` file missing; chip green.
h. `a` stale and `b` missing; chip `stale: proof missing (b/lint)`.
i. runners `B` and `a` both amber; chip naming `a`.
j. `a` amber and `b` red; chip amber.
k. rows only for `r` while `e` is required; chip green.
l. both proofs pass; chip green with text `passed (r)`.
m. `runners = {t = "ci-hosted"}` and a passing `infra:t` row; chip green; with a passing `infra:r` row only, the same.
n. `t` (no table) beside `r` with a passing lint row and a slug that never wrote `infra:t`; chip green.
o. `t` (no table) beside `r` with a stale lint; chip `stale: proof unread (t)`; `a` (no table) beside `r` with a stale lint; chip `stale: proof stale (r/lint)`; `Z` (no table) beside `r` with a stale lint; chip naming `r`.
B_o: four seeded variants must fail. Two run through the real CLI at the S_spy boundary, each after a clean baseline run: one that hands `evaluate_runner` only the newest `infra:` row of the slug (case a, and case c, where it reads the older proof as missing), and one that skips runners with no row of the slug (case k, also flagged as a missing call). The third, one that orders runners case-folded (case i), and the fourth, one that skips every entry that is no table (cases m and n), are block faults on a real run's block. Source mutants of `dashboard.py` belong to the mutation sweep (R18) once it exists.

**Tautology.** T10 same-source oracle: the verdicts come from the pinned `evaluate_runner`, which the spec makes the definition of a proof's state; the map and the order are recomputed by the test, never read from the build. T2 vacuous: case d and the runner-level cases stop a green from an empty `proofs`. T3 loose: case i stops a case-folded order.

#### C-DASH-31 · Unlisted checkers count only when they failed; an `infra:` stage the config does not name reads by its row; local runners need no proof
Covers: R-DASH-07

**Predicate.** For a slug with an `infra:` gate row: (1) a latest (highest id) row of a pair (`infra:<runner>`, checker) whose runner the config names (an entry of `runners` that is no table included, since the key names it) but whose `proof` list does not hold that checker exactly reads red when its status is `fail` and changes nothing when it is `pass`; checker names match byte for byte, so a `Lint` row neither satisfies the proof `lint` nor is ignored as one; a `proof` that is no list of strings (the string `"lint"`, for one) holds no checker, and an entry that is no table holds none either, so a failed latest row on that runner's stage reads red and is never hidden behind the runner-level `proof unread`. (2) With a readable config, a stage `infra:<runner>` whose runner is no key of `runners` reads red when the latest row of any of its checkers failed (every checker on it is unlisted, as in (1)), and amber with the runner-level reason `runner not in config` only when the latest row of every checker on it passed, text `stale: runner not in config (<runner>)`, placed among the runners in code point order of the runner name. (3) A runner of kind `local` whose `proof` is `[]` (the only `proof` that `check_runner` of `pipeline_config.py` accepts for that kind) requires no proof: passing rows on its stage leave the chip as the other runners make it, and a failing latest row of any of its checkers reads red, since the config lists no checker for it. (4) When the config is not readable, the chip reads grey with no `infra:` row, red when some `infra:` stage's latest row of some checker failed, and otherwise amber with text `stale: no config`; it never shows `runner not in config` then.

**Formal.** `extra(n, c) ⇔ n ∈ runners ∧ c ∉ listed(n)`, with `listed(n) = set(proof(n))` when `n` is a table and `proof(n)` is a list of strings, else `∅`: `latest(n, c).status = fail ⇒ red`; `n ∉ runners ∧ readable ⇒ ((∃ c: latest(n, c).status = fail) ⇒ red) ∧ ((∀ c: latest(n, c).status = pass) ⇒ amber(n, "", "runner not in config"))`; `¬readable ∧ infra rows ≠ ∅ ⇒ chip ∈ {red, amber "stale: no config"}`.

**Scope.** On a config with `r` (`ci-hosted`, `proof = ["lint"]`, its file present) and `loc` (`local`, `proof = []`), with `r`'s `lint` proof passing: an extra checker `smoke` on `infra:r` failed (red); `smoke` failed and then passed later (green); `smoke` passed (green); a passing `Lint` row instead of `lint` (`stale: proof missing (r/lint)`); a failing `Lint` row beside a passing `lint` row (red); `infra:gone` passed (`stale: runner not in config (gone)`, because `gone` sorts before `r` even when `r`'s lint row is stale); `infra:zz` passed beside a stale `r` (`stale: proof stale (r/lint)`); `infra:gone` failed (red); `infra:gone` with checker `a` failed and then checker `b` passed later (red); `infra:loc` passed (green) and failed (red). On a second config whose only runner is `e` (`ci-hosted`, `proof = "lint"`, its file present): a failed latest `infra:e` `lint` row (red) and a passing one (`stale: proof unread (e)`). On a third config whose only runner is `t`, an entry that is no table (`t = "ci-hosted"`): a failed latest `infra:t` row (red, never `runner not in config`) and a passing one (`stale: proof unread (t)`). With the config deleted: a passing `infra:r` row (`stale: no config`), a failing one (red), and a slug with no `infra:` row (grey).

**Evidence.** E3 (the block re-read from disk).

**Violation.** A chip that differs from the oracle's, above all a green chip with a failed extra checker, a failed row of an unnamed runner, or a passing row of an unnamed runner.

**Check.** `test_build_dashboard_rings.py::test_c_dash_31_*`, run from S_spy.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-31.rings.json`)** stored cases the verdict function must FAIL:
a. `smoke` failed as the latest row of its pair; chip green.
b. `smoke` failed, then passed later; chip red.
c. a passing `Lint` row standing in for `lint`; chip green.
d. `infra:gone` passed; chip green.
e. `infra:gone` failed; chip `stale: runner not in config (gone)`.
f. `infra:gone` passed beside a stale `r`; chip `stale: proof stale (r/lint)`.
g. `infra:loc` failed; chip green.
h. no config and a failed `infra:r` row; chip `stale: no config`.
i. no config and a passing `infra:r` row; chip `stale: runner not in config (r)`.
j. the runner `e` with `proof = "lint"` and a failed latest `lint` row; chip `stale: proof unread (e)`.
k. `infra:gone` with checker `a` failed, then checker `b` passed later; chip `stale: runner not in config (gone)`.
l. `runners = {t = "ci-hosted"}` (an entry that is no table) and a failed latest `infra:t` row; chip `stale: proof unread (t)` or `stale: runner not in config (t)`; with a passing row instead, chip `stale: runner not in config (t)`.
B_o: five seeded variants must fail. One runs through the real CLI at the S_spy boundary, after a clean baseline run: one that matches checker names case-folded, so a passing `Lint` counts as `lint` (case c). The others are block faults (the chip that build would write, put on a real run's block): one that reads red when any row of an extra checker failed (case b), one that ignores stages whose runner the config does not name (case d), one that reads an entry that is no table as a runner the config does not name (case l), and one that tests a checker with `in` on the raw `proof` value, so the string `"lint"` holds `lint` (case j); the case-folded match runs once more as a block fault, where a failing `Lint` beside a passing `lint` stops reading red. Source mutants of `dashboard.py` belong to the mutation sweep (R18) once it exists.

**Tautology.** T3 loose: case c stops a fuzzy checker match. T8 stale: case b stops a rule that reads an earlier row. T2 vacuous: case d stops a runner that escapes the proof rules by missing from the config.

#### C-DASH-32 · Each slug's four rings are the worst color of exactly their phases, grey included
Covers: R-DASH-08

**Predicate.** Every slug object's `rings` has exactly the keys `"0"`, `"1"`, `"2"` and `"3"`, and `rings[k]` = worst (0.6) of the colors of that slug's chips for the phases of ring k, grey chips included: red when any is red; else amber when any is amber or when green and grey both occur; else green when all are green; else grey. Ring membership is the spec's table (0.6) and nothing else.

**Formal.** `∀ s, k ∈ {"0".."3"}: s.rings[k] = worst([s.phases[p].color | p ∈ RING[k]])` and `keys(s.rings) = {"0", "1", "2", "3"}`.

**Scope.** The spec's cases: a ring with one red and one amber phase (red); one green and one grey (amber); all grey (grey); all green (green); ring 1 all green except staging, never written (amber); ring 2 grey while mike-test has no row. Plus a seeded walk of ledgers (seed printed on failure) that writes, for each phase of a slug, no row, a passing row, a failing row or a stale passing row, and checks every slug's rings against worst() of its own chips in the same block, while C-DASH-23 to C-DASH-31 check the chips. Floor: the colors of ring 0's seven chips reach all 15 non-empty subsets of {green, amber, red, grey}, and ring 2 reaches all four colors.

**Evidence.** E3 (blocks re-read from disk).

**Violation.** A ring color other than worst() of its own phases, a missing or extra ring key, or a phase counted in the wrong ring; a ring with a phase chip missing or with a color none of the four cannot be judged, so it FAILS (0.14).

**Check.** `test_build_dashboard_rings.py::test_c_dash_32_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-32.rings.json`)** stored slug objects the verdict function must FAIL:
a. ring chips red and amber; ring amber.
b. ring chips green and grey; ring green.
c. ring chips green and grey; ring grey.
d. ring chips all grey; ring amber.
e. ring chips all green; ring amber.
f. ring 1 all green except staging grey; ring 1 green.
g. no mike-test row; ring 2 green.
h. ring chips amber and grey; ring grey.
i. rings with the keys `"0"`, `"1"` and `"2"` only, or with an extra key `"4"`.
j. a slug object with no `claim` chip, or a `claim` chip whose color is `crimson`; ring 0 cannot be judged (0.14).
k. `claim` counted in ring 1: ring 0 amber, ring 1 red.
B_o: two seeded variants must fail, as block faults on the slug objects of a real run (the rings that build would write, after a clean baseline run): one whose worst() skips grey colors (case b), and one in which amber outranks red (case a). No boundary outside `dashboard.py` can make them; source mutants of `dashboard.py` belong to the mutation sweep (R18) once it exists.

**Tautology.** T10 same-source oracle: worst() is the test's own function written from R-DASH-08, never imported from the build. T2 vacuous: the floor stops a walk that never mixes colors. T12 fixture echo: the walk builds fresh ledgers per seed.

#### C-DASH-33 · `combined` folds the slugs in view with worst(), and `combined.elements` holds exactly the linked element ids with their latest non-demo sign-off
Covers: R-DASH-09, R-DASH-10

**Predicate.** `combined.phases` has exactly the 16 phase keys, each the worst (0.6) of that phase's chip colors over the slugs in view; `combined.rings` has exactly the keys `"0"` to `"3"`, each the worst of that ring's color over the slugs in view. The keys of `combined.elements` are exactly the distinct `from_id` values of the link rows of slugs in view whose `from_kind` is `element`; each value is green when the latest (highest id) signoff row with that `element_id` whose `decision_id` does not start `DEMO-`, of any slug, has verdict `yes`, red when it has `no`, and grey when there is none. A signoff row whose element no link row of a slug in view names adds no key. With `--slug A`, a link row of slug B adds no key and B's chips change no combined color.

**Formal.** `combined.phases[p] = worst([s.phases[p].color | s ∈ view])`; `combined.rings[k] = worst([s.rings[k] | s ∈ view])`; `keys(combined.elements) = {l.from_id | l ∈ links, l.slug ∈ view, l.from_kind = "element"}`; `combined.elements[e] = {yes: green, no: red, none: grey}[v_ds(e)]`.

**Scope.** The spec's cases on a two-slug page: A passed `review` and B failed it (red); A passed `handoff` and B has no row (amber); both passed (green); `combined.rings["0"]` against worst() of the two slugs' ring colors; an element with a `yes` signoff and a link row (green), then a later `no` (red); a signoff with no link row (absent). Plus: hand signoff lines ids 9 (`no`) then 5 (`yes`) in file order (red); a `DEMO-1` `yes` as the only signoff of a linked element (grey); a signoff written under slug B for an element linked by A (it counts); an element linked only by slug B, rendered without `--slug` (present) and with `--slug A` (absent); B's failed `review` under `--slug A` (A's color only); a link row with `from_kind` `requirement` (no key); three slugs whose rings disagree.

**Evidence.** E3 (blocks re-read from disk), against worst() over the block's own slug objects and the test's own replay for the sign-offs.

**Violation.** A combined color other than the fold; a missing or extra key in any of the three maps; an element color other than the latest non-demo sign-off's; a block whose slugs differ from the view (R-DASH-03), since the folds are judged over the block's own slug objects.

**Check.** `test_build_dashboard_rings.py::test_c_dash_33_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-33.rings.json`)** stored blocks the verdict function must FAIL:
a. A passed `review` and B failed it; combined `review` green.
b. A passed `handoff` and B has no row; combined `handoff` green.
c. `combined.rings` equal to the first slug's rings where worst() over both differs.
d. a linked element signed `yes`; key absent.
e. a signoff with no link row; key present.
f. a linked element whose only signoff is `DEMO-1` `yes`; value green.
g. under `--slug A`, an element linked only by slug B; key present.
h. a `yes` (id 4), then a `no` (id 8); value green.
i. `combined.phases` with 15 keys.
j. a block that also shows a slug C, a copy of A, which the view lacks; every fold is unchanged. Or a block with no slug object at all (a build whose view came out empty), every combined phase and ring grey, since a list of no colors reads grey (0.6).
B_o: four seeded variants must fail, as block faults on the `combined` of a real run (what that build would write, after a clean baseline run): one that takes `combined` from the first slug in view (case a), one that takes the earliest signoff (case h), one that admits `DEMO-` rows into `combined.elements` (case f), and one that takes the last signoff line of the file as the latest (the hand lines ids 9 then 5). No boundary outside `dashboard.py` can make them; source mutants of `dashboard.py` belong to the mutation sweep (R18) once it exists.

**Tautology.** T10 same-source oracle: the folds use the test's worst() over the block's own slug objects, whose chips other claims check. T13 scope from sink: the element keys come from the link rows the test wrote, never from the block. T7 wrong instance: cases g and the `--slug A` run stop B's rows leaking into A's page.

#### C-DASH-34 · The block is canonical JSON in ASCII with `<`, `>` and `&` escaped, so no ledger text can end the script element
Covers: R-DASH-10, R-DASH-02

**Predicate.** For every rendered page, the block (region minus W's fixed text, C-DASH-17) is one line of bytes from 0x20 to 0x7F that holds no `<`, `>` or `&`, and `json.loads` of it gives an object whose strings equal the ledger's and tree's text exactly. The block equals E(json.loads(block)) byte for byte (0.4) once both sides write each control character (below U+0020) and U+007F inside a string as `\u00xx` in lower-case hex, since R-DASH-10 leaves only that escape form open (a short escape such as `\t`, `\u00XX` in either case, or U+007F raw): sorted keys, the separators `,` and `:` with no other whitespace between tokens, `<`, `>` and `&` written `\u003c`, `\u003e` and `\u0026`, every other non-ASCII character written as its `\uXXXX` escape in lower-case hex (a character above U+FFFF as its surrogate pair), and no escape the spec and JSON do not require (so `/` stays `/` and `&` is never `&amp;`). The region therefore holds exactly one `</script>`, the one W adds.

**Formal.** `b = block(page)`: `bytes(b) ⊆ [0x20, 0x7F] ∧ {<, >, &} ∩ b = ∅ ∧ loads(b) = oracle_obj`; `N(b) = N(E(loads(b)))`, where N writes each control character and U+007F inside a string as `\u00xx` in lower-case hex; `count(region, "</script>") = 1`.

**Scope.** Hand rows (no `--slug`) with the slug `a</script><b>&`, a gate stage `x<y` (in `other_rows`), an element id `e&f` on a link row (in `combined.elements`), a stored input path holding `ä` whose file is then edited (the reason `input changed ` + that path), a stage holding U+2028, an element id holding U+1F600, a slug holding `"` and `\`, and a stage holding a tab and U+007F (in `other_rows`); each case also checks that the parsed value equals the ledger's string.

**Evidence.** E3 (the page re-read from disk).

**Violation.** A byte outside 0x20 to 0x7F, a raw `<`, `>` or `&`, a parsed string that differs from the ledger's, a second `</script>`, or any byte difference from E(json.loads(block)) once both sides write each control character and U+007F as `\u00xx` in lower-case hex.

**Check.** `test_build_dashboard_block.py::test_c_dash_34_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-34.block.json`)** stored page regions the verdict function must FAIL:
a. a block holding the raw text `a</script><b>&`.
b. a block printed with the separators `, ` and `: `.
c. a block whose keys are out of order.
d. a block holding the raw UTF-8 bytes of `ä`.
e. a block writing `ä` as `\u00E4`.
f. a block holding a raw U+2028.
g. a block holding the raw UTF-8 bytes of U+1F600.
h. a block writing `&` as `&amp;`.
i. a block writing `/` as `\/`.
j. a block whose parsed slug reads `a<\/script>` in place of the ledger's `a</script>`.
k. a block whose object holds a tab, printed with the separators `, ` and `: `.
l. a block holding a raw U+007F that writes `ä` as `\u00E4`.
B_o: three seeded variants must fail through the real CLI: one that leaves out the `<`, `>` and `&` replacement (case a), one that prints with `ensure_ascii=False` (case d), and one that prints with the separators `, ` and `: ` whenever a string holds a control character (case h).

**Tautology.** T3 loose: a check that only parses the block passes cases b to i, k and l, and one that skips the byte compare whenever a string holds a control character passes cases k and l; this one always compares bytes and frees only the escape form of a control character or U+007F. T12 fixture echo: each case also renders live from a fresh hand row. T10 same-source oracle: E is the test's own function written from R-DASH-10, never the build's.

#### C-DASH-35 · The block holds exactly the spec's keys and shapes, and every string in it is a plugin word or a name the ledger, tree or config holds
Covers: R-DASH-10

**Predicate.** For every rendered page, read_block (0.4) gives an object with exactly the six keys `combined`, `ledger_time`, `other_rows`, `phases`, `schema` and `slugs`, where: `schema` is `truth-build-dashboard/1`; `phases` is the list of the 16 phases in table order; `slugs` is a list with one object per slug in view (C-DASH-21), in ascending code point order of `slug`, each with exactly the keys `phases` (exactly the 16 phase names as keys, each value a chip of 0.5), `rings` (exactly the keys `"0"`, `"1"`, `"2"` and `"3"`, each value a color) and `slug`; `combined` has exactly the keys `elements` (an object whose values are colors), `phases` (exactly the 16 phase names as keys, each value a color, never a chip) and `rings` (exactly `"0"` to `"3"`, each value a color); `other_rows` equals the distinct `stage` values, in ascending code point order, of the gate rows whose `slug` is in view and whose `stage` is none of the 13 gate phase names and does not start with `infra:`, so gate rows with the stages `design-signoff`, `infra-proof`, `demo`, `Spec`, `infra` or `staging-x` are listed whatever their status, while the stage of an artifact row, or of a gate row whose slug is not in view, never is; and `ledger_time` equals the oracle of 0.7 over every replayed line of the file, `item_close` lines and the lines of slugs not in view included. A gate row with an other-row stage changes no chip, ring or combined color: adding a failing gate row with the stage `design-signoff`, `demo`, `infra-proof` or `staging-x`, for a slug already in view, changes the block in `other_rows` and `ledger_time` only. Every string in the block is a key named here, a color, a state word, the schema, a phase name, a ring key, a slug in view, an other-row stage, an element id of a link row, the `at` of a line, or a reason or chip text from the closed list below, whose slots hold only a stored input `path` string, a runner name taken from a stage `infra:<runner>` or from the config's `runners` tables, a proof name from a config `proof` list, or a decimal count. The closed list of reasons: `inputs not parsed`, `input outside repo`, `input missing <path>`, `input unreadable <path>`, `input changed <path>`, `input hash differs`, `open findings <n>`, `not an inspection row` (spec-inspection only), `older than 24 h` and `age unknown` (dashboard-match only), and, on infra-proof only, `proof missing`, `proof stale`, `proof has open findings`, `proof unread`, `runner not in config` and `no config`. The texts are the state words, `passed, <n> h old` and `skipped or not run` (dashboard-match only), and the amber texts of 0.5. On ledgers whose slugs, stages, element ids and `at` values hold no `/`, no string in the block starts with `/` or holds the absolute path of R, of realpath(R), of T, of S or of the home folder of the user running the test, even when a stored input path is absolute (that input reads `input outside repo` and is never printed, C-DASH-24).

**Formal.** `keys(B) = {combined, ledger_time, other_rows, phases, schema, slugs}`; `B.schema = "truth-build-dashboard/1"`; `B.phases = PHASES16`; `∀s ∈ B.slugs: keys(s) = {phases, rings, slug} ∧ keys(s.phases) = set(PHASES16) ∧ keys(s.rings) = {"0","1","2","3"}`; `B.other_rows = sorted({g.stage | g ∈ gate, g.slug ∈ view, g.stage ∉ GATE13, ¬g.stage.startswith("infra:")})`; `B.ledger_time = max_cp({l.at | l ∈ lines, l.at ∈ str}) or null`; `strings(B) ⊆ CLOSURE(ledger, tree, config)`; `∀v ∈ strings(B): ¬v.startswith("/") ∧ abs(R) ∉ v`.

**Scope.** A seeded walk of at least 200 ledgers, each with its tree and about half with a `.truth/pipeline.toml`, built with the real `ledger.py` CLI plus hand lines, in which every reason of the closed list appears at least once over the walk, every ledger holds at least one other-row stage and one artifact row, and at least 20 ledgers render with `--slug` naming a strict subset of their slugs; plus every B_f case below rendered live from its ledger.

**Evidence.** E3 (the page re-read from disk; the block parsed by read_block).

**Violation.** A key missing or extra at any level; a wrong schema; `phases` out of table order; a chip inside `combined.phases`; `rings` that is no object keyed `"0"` to `"3"`; an `other_rows` that is unsorted, repeats a stage, holds a table name, an `infra:` stage, an artifact row's stage or the stage of a slug not in view, or misses an other-row stage; a `ledger_time` other than the oracle's; an other-row stage that moves a color; a string outside the closure; a string that starts with `/` or holds one of the named absolute paths.

**Check.** `test_build_dashboard_block.py::test_c_dash_35_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-35.block.json`)** stored ledgers with their blocks the verdict function must FAIL:
a. a block with a seventh key `generated_at`.
b. a block whose `schema` reads `truth-build-dashboard/2`.
c. a block whose `phases` list is sorted alphabetically.
d. a slug object whose `phases` holds a seventeenth key `infra:r`.
e. a slug object whose `rings` is a list of four colors.
f. a block whose `combined.phases` holds chips.
g. an `other_rows` holding `infra:r`.
h. an `other_rows` holding `staging-x` twice.
i. an `other_rows` listing `staging-x` before `demo`.
j. an `other_rows` holding the stage `notes`, which only an artifact row holds.
k. a `ledger_time` that ignores a newer `item_close` line.
l. a `ledger_time` of `2026-11-10T09:00:00` on a ledger that also holds the `at` `2026-9-01T00:00:00`, which is greater in code point order.
m. a `staging` chip red because of a later failing gate row with the stage `staging-x`.
n. a design-signoff chip red because of a failing gate row with the stage `design-signoff`.
o. a reason `input missing /srv/acme/docs/a.md` on a ledger whose repo is `/srv/acme`.
p. a reason `KeyError: 'inputs'`.
q. a `ledger_time` of null on a ledger whose artifact row holds a string `at`.
B_o: three seeded variants must fail through the real CLI: one that builds `other_rows` from artifact and gate rows alike (case j), one that matches a gate phase by stage prefix (case m), and one that takes `ledger_time` from gate rows only (case k).

**Tautology.** T13 scope from sink: the expected keys and other-row stages come from R-DASH-10 and the ledger the test wrote, never from the block. T3 loose: a check that the 16 names are among the keys passes case d; this one checks set equality at every level. T10 same-source oracle: the closed list is quoted from R-DASH-04, R-DASH-05 and R-DASH-07 into the test, never read from the script.

#### C-DASH-36 · One ledger and one tree give one page, whatever the hash seed, working folder, spelling of `--repo` or `--page`, order of `--slug`, or place of the repo
Covers: R-DASH-10, R-DASH-11

**Predicate.** For one ledger, one tree and one page, write mode gives byte-equal pages in every variant below, each run from a fresh copy of the same pre-write tree and each exiting 0: (a) eight fresh processes, each drawing its own hash seed, since `-I` ignores `PYTHONHASHSEED`; (b) the working folder R, `R/docs` or a fresh empty folder, with `--repo` typed relative to it where it can be (`.`, `..`) and `--page` typed as P, which is resolved against `--repo`, never against the working folder; (c) `--repo` typed absolute, relative to the working folder, and as a link in T that points at R; (d) `--page` typed as P, as the absolute path of R/P, and as `docs/design/../design/build-dashboard.html`; (e) `--slug a --slug b`, `--slug b --slug a` and `--slug a --slug b --slug a`; (f) the tree copied to two absolute places, `T/acme` and `T/other/acme2`, whose two pages must be byte-equal. After a write in any variant, `--check` in every other variant with the same slugs, on the same copy, exits 0.

**Formal.** `∀v, w ∈ V: exit_v = 0 ∧ page_v(L, tree) = page_w(L, tree)` (byte equality, within one slug set); `∀v, w: write_v ; check_w ⇒ exit 0`.

**Scope.** A ledger with three slugs `a`, `b` and `c`; at least 12 other-row stages, written in an order that is neither ascending nor descending; a latest passing `review` row of slug `a` storing at least 8 inputs (`a.md` to `h.md`), all edited after the row; two non-local runners `alpha` and `beta`, each with its proof `lint` missing; and element links on two slugs. Variant a runs 8 times; every other variant runs once; variant e runs on `a` and `b` only.

**Evidence.** E3 (page bytes compared across variants).

**Violation.** A variant that exits other than 0; any byte difference between two variants with the same slugs; `--check` exiting other than 0 after a write in another variant.

**Check.** `test_build_dashboard_block.py::test_c_dash_36_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-36.block.json`)** stored page pairs the verdict function must FAIL:
a. two blocks from two runs whose `other_rows` hold the same stages in different orders.
b. two blocks whose infra-proof chips read `stale: proof missing (beta/lint)` and `stale: proof missing (alpha/lint)`.
c. two blocks whose `review` chips read `stale: input changed f.md` and `stale: input changed a.md`.
d. two pages from copies at `/srv/acme` and `/srv/other/acme2` whose reasons read `input changed /srv/acme/a.md` and `input changed /srv/other/acme2/a.md`.
e. two blocks from `--slug a --slug b` and `--slug b --slug a` whose `slugs` follow the typed order.
f. a block from `--slug a --slug b --slug a` that lists `a` twice.
g. a run from the working folder `R/docs` that exited 2 because it resolved P against that folder.
B_o: two seeded variants must fail through the real CLI: one that builds `other_rows` as `list(set(stages))` (case a, over the 8 runs of variant a), and one that walks the stored paths as a set for reasons 2 to 5 (case c).

**Tautology.** T14 claimant sample: the variants are fixed by this claim, never picked by the builder. T8 stale: every variant renders from a fresh copy of the pre-write tree, never from a page an earlier variant wrote. T2 vacuous: the floor of 12 stages and 8 edited inputs is where an order bug shows; a ledger with one stage could not show one.

#### C-DASH-37 · `--check` exits 0 exactly when write mode would change nothing, 1 exactly when it would, 2 on the page faults, and changes nothing
Covers: R-DASH-11, R-DASH-01

**Predicate.** For every repo state, `--check` (with the same `--slug` values as the oracle, or none) exits 0 exactly when write mode run on an identical copy of T prints `changed` false, and 1 exactly when that write prints `changed` true. It exits 2, with empty stdout and one stderr line, when the page is missing, is a FIFO (no regular file, R-DASH-11; with no writer attached the run still ends inside the 60 s timeout of 0.1), is a link to no file, cannot be read (mode 000), or has no single marker pair, and when the ledger has a replay fault or the argv is a usage refusal. In every case the snapshot of T is unchanged: P keeps its bytes, inode and `st_mtime_ns`, and P's folder gains no path. A hand edit outside the data region (the `<title>`) after a write leaves `--check` at 0, since the render keeps every byte outside the region; a region holding the current block pretty-printed exits 1; on a page written for the slugs `a` and `b`, `--check --slug a` exits 1.

**Formal.** `exit(check, X) = 0 ⇔ ¬changed(write, copy(X))`; `exit(check, X) = 1 ⇔ changed(write, copy(X))`; `fault(X) ⇒ exit 2 ∧ stdout = ""`; `snapshot_after(T) = snapshot_before(T)`.

**Scope.** At least 60 repo states from a seeded walk (fresh starter copies; pages after a write; after a new row of each op; after input edits; after hand edits outside the region; with pretty-printed or junk regions; with and without `--slug`), each run once in `--check` on T and once in write mode on an identical copy; plus each exit-2 case once. A test that can read the mode-000 page (it runs as a superuser) cannot build that case and FAILS.

**Evidence.** E3 (the oracle's page bytes on the copy; snapshots of T) and E2 (the exit code and the streams).

**Violation.** An exit that disagrees with the write oracle; an exit other than 2 on a named fault; a hang; any snapshot difference, P's inode and `st_mtime_ns` included; a temp file in P's folder.

**Check.** `test_build_dashboard_block.py::test_c_dash_37_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-37.block.json`)** stored run pairs (the `--check` run and its write oracle) the verdict function must FAIL:
a. `--check` exit 0 while the write oracle printed `changed` true.
b. `--check` exit 1 on a page whose only change since the last write is an edited `<title>`.
c. a FIFO page recorded as a timeout.
d. a deleted page recorded as exit 1.
e. a `--check` run after which P's bytes are equal but its `st_mtime_ns` moved.
f. a replay fault recorded as exit 1 with `page differs`.
g. a page with two begin markers recorded as exit 1.
h. a snapshot difference holding `docs/design/.build-dashboard.html.tmp` after `--check`.
i. a pretty-printed region recorded as exit 0.
B_o: two seeded variants must fail through the real CLI: one whose `--check` compares parsed blocks instead of bytes (case i), and one whose `--check` writes the page as write mode does (the snapshot shows P replaced).

**Tautology.** T10 same-source oracle: write mode is the oracle here, so a render bug both modes share is invisible to this claim; render correctness is held by C-DASH-17 to C-DASH-35 against the test's own oracles. T5 read-own-write: the oracle runs on an identical copy of T, never on the page `--check` reads.

#### C-DASH-38 · `--check` names the first difference in the spec's order, on exactly one stderr line
Covers: R-DASH-11

**Predicate.** When `--check` exits 1, stderr is one stderr line (0.1) holding the first rule that applies, where the old block is the block in the page's region and the new block is the render's: (1) read_block accepts the old page and some slug present in both blocks (§4 question 3) has a phase whose chip `color` differs: the first such (slug, phase) in slug code point order, then table order, as `<slug> <phase>: <old color> -> <new color>`; (2) else the two `slugs` lists name different slugs: `slug list changed`; (3) else some chip `text` differs: `text only`; (4) else the blocks differ only in `ledger_time`: `time only`; (5) else: `page differs`. An old region that read_block rejects (the starter's `\n`, non-JSON text inside the wrapper, no script element at all) gives `page differs`; so does a region holding the current block pretty-printed inside the exact wrapper, since its content matches and only its bytes differ. When `--check` exits 0, stderr is empty: R-DASH-11 gives its line only to the exit-1 branch, and equal bytes name no difference (the reading C-DASH-15 gives `--lint`, whose clean exit has zero stderr lines). The old regions this claim covers are those write mode wrote from an earlier state of the same repo plus the four just named; any other old region is out of scope (§3).

**Formal.** `line = first(r1(old, new), r2(old, new), r3(old, new), r4(old, new), "page differs")`, with `r1` scanning `sorted(slugs(old) ∩ slugs(new))` and then `PHASES16`, and `|stderr lines| = 1`; `exit = 0 ⇒ stderr = ""`.

**Scope.** Each case runs after a write on the same repo: a new failing `review` row for `s1`, whose `review` had passed (`s1 review: green -> red`); slugs `s0` and `s1` whose `review` rows store one input, then edited (`s0 review: green -> amber`); one slug whose `claim` and `build` rows store one input, then edited (`s1 claim: green -> amber`); slugs `B` and `a` that both change color (names `B`); a page written for `a` and `b`, then `--check --slug a` (`slug list changed`); a new passing artifact row (`time only`); an edit to `a.md` under a chip reading `stale: input changed b.md` (`text only`), alone and together with a new artifact row; an edit to `b.md` under a chip reading `stale: input changed a.md` (exit 0, no line); a new gate row with the stage `staging-x` (`page differs`); a slug linked to `Q-ELEM-1` (latest sign-off `no`) and `Q-ELEM-2` (none) that gets a `yes` sign-off for `Q-ELEM-2`, so design-signoff stays red while `combined.elements` moves (`page differs`); a fresh starter copy (`page differs`); the pretty-printed region (`page differs`).

**Evidence.** E2 (the stderr bytes) against E3 (the old block read by the test from the page before the run, the new block from the write oracle's page on an identical copy).

**Violation.** Zero or two stderr lines on exit 1; a stderr byte on exit 0; a line other than the first applicable rule's; a color pair swapped or naming states; a slug or phase other than the first in the stated order.

**Check.** `test_build_dashboard_block.py::test_c_dash_38_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-38.block.json`)** stored (old block, new block, stderr) triples the verdict function must FAIL:
a. `s1 review: passed -> failed` (states, not colors).
b. `s1 review: green -> amber` while `s0` also changed color.
c. `s1 build: green -> amber` while `claim` of `s1` also changed color.
d. `a review: green -> amber` while `B` also changed color.
e. `text only` for a run whose only new line is a passing artifact row.
f. `time only` for the `staging-x` run.
g. `time only` for the element-only run.
h. `slug list changed` for a fresh starter copy.
i. two stderr lines, `s0 review: green -> amber` and `s1 review: green -> amber`.
j. `time only` for the new artifact row together with the `a.md` edit.
k. `s1 review: red -> green` for the failing-review run.
l. `time only` for the pretty-printed region.
m. `text only` on stderr while `--check` exits 0 for the `b.md` edit, whose page is current.
B_o: three seeded variants must fail through the real CLI: one that reports the last difference instead of the first (case b), one that asks whether `ledger_time` differs before it compares texts (case j), and one that walks the phases in sorted order (case c).

**Tautology.** T3 loose: lines are compared whole, so a check that only finds the slug in stderr cannot pass cases a or k. T15 shared misunderstanding: the orders are quoted from R-DASH-11 and R-DASH-03 (code point order), never taken from a build. T10 same-source oracle: the expected line is computed by the test from the two blocks its own read_block parsed.

#### C-DASH-39 · The dashboard-lint chip hashes the live page's strip for the copy path and reads every other stored input from disk
Covers: R-DASH-12, R-DASH-04

**Predicate.** Let COPY be the stored path `.truth/dashboard-lint/page-stripped.html`, spelled exactly so. For a passing latest row of the stage `dashboard-lint`: when its stored `inputs` fail reason 1 of R-DASH-04, or parse but name no COPY, the chip reads amber `inputs not parsed`, even when every named file is unchanged; otherwise the stored paths are walked in ascending code point order as C-DASH-24 says, except that COPY skips reasons 2 to 4 and its current sha256 is sha256(strip(live page)), with strip from 0.4 and the live page the bytes at `--page`. So a picture edit reads `input changed .truth/dashboard-lint/page-stripped.html`, and a write that changed only the data region keeps the chip green. The file at COPY is never opened: deleting it, filling it with junk, or replacing it with a directory, a FIFO or a mode-000 file changes no byte of the page and never hangs. Every other stored input, each design doc among them, is read from disk under reasons 2 to 5. Since `.` sorts before `d`, a picture edit and a doc edit together name COPY. A design doc added after the row changes nothing (inspection default 3). A page that cannot be stripped never reaches the chip: write mode and `--check` exit 2 on it first (C-DASH-17, C-DASH-37), so the reason `input unreadable .truth/dashboard-lint/page-stripped.html` cannot be seen through the CLI and is claimed only as a member of the closed list (C-DASH-35). The spec's eight cases hold, each on a row that the real `gate_phase.py` command of R-DASH-20 wrote after `--emit-stripped` (or `ledger.py gate` with the same inputs): green; green after a data-only write; amber `input changed .truth/dashboard-lint/page-stripped.html` after a `<rect>` attribute edit with the copy untouched; green after `--emit-stripped` and a new passing row; green with the copy deleted and the picture unchanged; amber `input changed docs/design/a.md` after an edit to that doc; with the copy deleted and a picture edited, `input changed .truth/dashboard-lint/page-stripped.html`, never `input missing`; amber `inputs not parsed` for a passing row whose stored inputs name only design docs.

**Formal.** `cur(p) = sha256(strip(read(page)))` if `p = COPY`, else `sha256(read(R/p))` under reasons 2 to 4; `parsed(inputs) ∧ COPY ∉ paths(inputs) ⇒ chip = amber("inputs not parsed")`; `chip(copy file ∈ {absent, junk, dir, fifo, mode 000}) = chip(copy file current)`.

**Scope.** A repo whose page is the starter copy plus one `<rect data-element="Q-ELEM-1">` and whose `docs/design/a.md` holds the element heading of Q-ELEM-1, so the page lints clean; the lint row written by the gate_phase.py command after `--emit-stripped`; the eight spec cases; the copy deleted, junk, a directory, a FIFO and mode 000, each with the picture unchanged and with a picture edit; a picture edit together with an edit to `docs/design/a.md`; a doc `docs/design/b.md` added after the row; passing rows storing `[]`, `"nonsense"` and only the docs.

**Evidence.** E3 (the page re-read and its chip read by read_block; the copy's stat) and E2 (the lint row in the ledger lines).

**Violation.** A chip whose color or text moves when only the file at COPY changes; `input missing`, `input unreadable` or `input outside repo` naming COPY while the page can be stripped; green after a picture edit; amber after a data-only write; a doc input not read from disk; a row naming no COPY that reads other than amber `inputs not parsed`; a chip whose keys or `reason` break 0.5 (a fifth key, or a green chip whose `reason` is not null); a hang.

**Check.** `test_build_dashboard_lint.py::test_c_dash_39_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-39.lint.json`)** stored cases (row inputs, page, copy, docs, chip) the verdict function must FAIL:
a. a green chip after a `<rect>` attribute edit with the copy untouched.
b. a chip `stale: input missing .truth/dashboard-lint/page-stripped.html` with the copy deleted and the picture unchanged.
c. the same chip with the copy deleted and a picture edited.
d. an amber chip after a write that changed only the data region.
e. a green chip on a row whose stored inputs name only `docs/design/a.md`.
f. a chip `stale: input changed docs/design/a.md` after a picture edit and an edit to `docs/design/a.md`.
g. a green chip after an edit to `docs/design/a.md`, which the row names.
h. an amber chip caused by a doc `docs/design/b.md` added after the row, every stored input unchanged.
i. a chip `stale: input unreadable .truth/dashboard-lint/page-stripped.html` with the copy at mode 000 and the picture unchanged.
j. a green chip on a row storing `[]`.
k. a green chip whose `reason` is the empty string, not null.
l. a chip holding a fifth key `detail` beside `color`, `state`, `reason` and `text`.
B_o: two seeded variants must fail through the real CLI: one that hashes the copy file on disk (cases a and b), and one that hashes the whole live page instead of its strip (case d).

**Tautology.** T7 wrong instance: the copy on disk is a stale instance of the picture, and cases a and c keep it stale on purpose. T12 fixture echo: the expected sha256 comes from the test's own strip of the page re-read from disk. T5 read-own-write: the chip is never judged by the copy `--emit-stripped` wrote, only by the strip the test computes.

#### C-DASH-40 · `--lint` finds design docs, element ids and shapes exactly as R-DASH-13 defines them
Covers: R-DASH-13

**Predicate.** The design docs are exactly the regular files directly in `docs/design/` whose names end in `.md`, read in ascending name order: a file in a subfolder, a directory named like a doc, and a file with another suffix are no design doc. The element ids are the union over the docs of the ids of their element headings (0.8). A heading inside a fence is skipped, whether the fence is of backticks or tildes, indented or not, with or without an info string. A near miss is no heading: two spaces after the number signs, five number signs, a hyphen in place of the middle dot, no space before the middle dot, a lower-case id, or an id with no hyphen. The shapes are every start or self-closing tag, of any name, that carries a `data-phase`, `data-ring` or `data-element` attribute as `html.parser` reports it: names compare after its lower-casing and values after its entity decoding; a tag written inside a `<script>` or `<style>` element or inside a comment is no shape, and an end tag is no shape. The faults of C-DASH-41 are computed from exactly these sets.

**Formal.** `docs = sorted(f ∈ listdir(R/docs/design) | f.endswith(".md") ∧ regular(f))`; `ids = ∪ heading_ids(d), d ∈ docs`, fenced lines skipped; `shapes = {t ∈ starttags_html_parser(page) | attrs(t) ∩ {data-phase, data-ring, data-element} ≠ ∅}`.

**Scope.** For each near miss and each fence form, a doc holding it beside one real heading that has no shape, so the expected stderr names that real heading alone; a doc in `docs/design/sub/`, a directory `docs/design/d.md` and a file `docs/design/notes.txt`; three docs whose ids interleave in name order; shapes on `rect`, `g`, `path`, `circle`, `text` and `div` tags, self-closing and not; a `<script>` holding the text `<rect data-phase="nope">`; a `<style>` holding `[data-ring="9"]`; a comment holding `<rect data-element="Q-ELEM-9">`; a `<rect DATA-PHASE="nope">`; a `<rect data-phase="sp&#101;c">`.

**Evidence.** E2 (the stderr lines and exit of `--lint`) against E3 (the docs and the page the test wrote).

**Violation.** A fault list that counts a skipped or near-miss heading, misses a real one, reads a file that is no design doc, misses a shape, or counts a tag that is no shape.

**Check.** `test_build_dashboard_lint.py::test_c_dash_40_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-40.lint.json`)** stored (docs, page, stderr) cases the verdict function must FAIL:
a. stderr naming `element Q-ELEM-3 has no shape` where that heading sits inside a backtick fence.
b. the same where the heading sits inside a tilde fence indented by two spaces.
c. stderr naming `element Q-ELEM-4 has no shape` for a heading with five number signs.
d. stderr naming `element Q-ELEM-5 has no shape` for a heading with a hyphen in place of the middle dot.
e. stderr naming `element q-elem-6 has no shape` for a lower-case heading.
f. stderr naming `element Q-ELEM-7 has no shape` for a heading in `docs/design/sub/x.md`.
g. exit 0 while `docs/design/z.md`, the last doc by name, holds a heading with no shape.
h. exit 2 for a directory `docs/design/d.md`.
i. stderr `dashboard-lint: data-phase "nope" names no phase` where `nope` appears only inside a `<script>` string.
j. exit 0 for a page holding `<rect DATA-PHASE="nope">`.
k. stderr `dashboard-lint: data-phase "sp&#101;c" names no phase`.
B_o: two seeded variants must fail through the real CLI: one that ignores fences (case a), and one that finds shapes with a regular expression over the page text (cases i and j).

**Tautology.** T15 shared misunderstanding: the heading, fence and shape rules are quoted from R-DASH-13 and 0.8 into the test, never read from the script. T2 vacuous: each near miss sits beside a real heading with no shape, so the expected stderr is exactly one line, and a reader that finds no heading fails as surely as one that counts the near miss.

#### C-DASH-41 · `--lint` prints the spec's fault lines in the spec's order, exits 0, 1 or 2 as it says, writes nothing and reads no ledger
Covers: R-DASH-13, R-DASH-01

**Predicate.** With docs, ids and shapes as in C-DASH-40, `--lint` prints on stderr exactly these lines, in this order, and nothing else: `dashboard-lint: markers: need exactly one begin and one end marker, in order` when the page lacks exactly one BEGIN and one END with BEGIN first; `dashboard-lint: no data-phase shape` when no shape carries `data-phase`; one `dashboard-lint: data-phase "<value>" names no phase` per distinct value that is no phase name; one `dashboard-lint: data-ring "<value>" is not 0, 1, 2 or 3` per distinct value other than `0`, `1`, `2` and `3`; one `dashboard-lint: data-element "<value>" names no design element` per distinct value that is no element id; one `dashboard-lint: element <id> has no shape` per element id that no shape carries as its `data-element`; and `dashboard-lint: no design docs under docs/design` when there is no design doc, always last. Within each group the values are in ascending code point order. With no design doc, every distinct `data-element` value has its line above the docs line. It exits 0 with empty stderr exactly when there is no fault, and 1 otherwise, printing the JSON line of 0.1 with `page` the typed `--page` (C-DASH-15). It exits 2, with empty stdout and one stderr line, when the page is missing or cannot be read, when the page or a design doc is not UTF-8, or when a design doc cannot be read. It changes no file (C-DASH-16) and never reads the ledger: with `.truth/` absent, and with a `.truth/ledger.jsonl` holding the one line `not json`, it prints the same bytes and exits the same.

**Formal.** `lines = M ++ N ++ sort(P) ++ sort(G) ++ sort(E) ++ sort(H) ++ D`, each group deduplicated, `sort` in code point order; `exit = 0 ⇔ lines = []`; `unreadable ∨ ¬utf8 ⇒ exit 2 ∧ stdout = ""`; `Δ = ∅`; `out(no .truth) = out(not-json ledger) = out(good ledger)`.

**Scope.** A seeded walk of at least 150 pages and doc sets mixing every fault kind, with repeated values, values out of order, non-ASCII values and values that sort differently as numbers and as text (`4` and `10`), at least 10 clean cases and at least 10 cases with no design doc; the spec's eight cases; each exit-2 case; every case run with `.truth/` absent and with the `not json` ledger.

**Evidence.** E2 (the exit code and the stream bytes) and E3 (snapshots of T).

**Violation.** A missing, extra, repeated or misplaced line; values out of code point order; an exit other than the rule's; any stdout on exit 2; any snapshot difference; an outcome that moves with the ledger.

**Check.** `test_build_dashboard_lint.py::test_c_dash_41_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-41.lint.json`)** stored (page, docs, exit, stdout, stderr) runs the verdict function must FAIL:
a. the docs line printed before a data-element line.
b. `data-ring "4"` printed before `data-ring "10"`.
c. `data-phase "nope"` printed twice for two shapes.
d. the data-ring group printed before the data-phase group.
e. a page with no marker and a `data-phase="nope"` shape recorded with the markers line only.
f. a repo with no design doc and a shape `data-element="Q-ELEM-1"` recorded with the docs line only.
g. a design doc that is not UTF-8 recorded as exit 1.
h. a missing page recorded as exit 1 with the markers line.
i. a clean page recorded as exit 0 with one stderr line.
j. a repo whose ledger holds `not json` recorded as exit 2.
k. a run naming `element Q-ELEM-2 has no shape` while a `<g data-element="Q-ELEM-2">` carries it.
l. `data-element "a"` printed before `data-element "B"`.
m. a clean run that leaves a file under T (the lint writes nothing).
n. `data-phase "zeta"` printed before `data-phase "alpha"`.
o. `element Q-ELEM-3` printed before `element Q-ELEM-2`.
p. a page with no data-phase shape recorded as exit 0 with no stderr line.
B_o: two seeded variants must fail through the real CLI: one that sorts values as numbers when they parse (case b), and one that stops at the first fault (case e).

**Tautology.** T13 scope from sink: the expected lines come from the page and docs the test wrote, under R-DASH-13's rules, never from stderr. T3 loose: lines are compared whole and in order, never as a set. T9 claimant evidence: `ok` and `faults` are checked against the stderr lines (C-DASH-15).

#### C-DASH-42 · `--emit-stripped` writes the strip, merges one ignore line into `.truth/.gitignore`, and writes in the spec's order
Covers: R-DASH-14, R-DASH-02

**Predicate.** On a repo whose `.truth` is a directory and whose page has one marker pair, `--emit-stripped` exits 0, and afterwards the copy `.truth/dashboard-lint/page-stripped.html` holds strip(page) byte for byte (0.4) and `.truth/.gitignore` is: unchanged in bytes and `st_mtime_ns` when it already held a line equal to `dashboard-lint/` (lines split on `\n`, the last one counted when it lacks a final newline); when it existed, non-empty, without such a line, its old bytes, then `\n` when they lacked a final one, then `dashboard-lint/\n` (a line `dashboard-lint`, `/dashboard-lint/` or `dashboard-lint/ ` with a trailing space is no such line); when it existed and was empty, `dashboard-lint/\n` or `\ndashboard-lint/\n`; and exactly `ledger.db\ndashboard-lint/\n` when it did not exist. A run whose copy already holds those bytes leaves the copy's inode and `st_mtime_ns` alone and prints `changed` false, and still adds a missing ignore line. A second run right after a first changes nothing. The writes follow the spec's order, (1) the ignore line, (2) the folder, (3) the copy, so a copy never exists without the line: with `.truth/.gitignore` a directory the run exits 2, changes nothing, and neither the folder nor a copy exists; with `.truth/dashboard-lint` a regular file the run exits 2, that file keeps its bytes, the ignore file holds the rule's bytes above (R-DASH-14's Pass/fail line), and no copy exists; with `.truth/dashboard-lint/` a folder the test cannot write into (mode 0o500, no copy yet) the run exits 2 and that folder keeps its mode and stays empty; with the copy path a directory the run exits 2 and that directory keeps its mode and stays empty, with no copy written inside it. In those last two cases the ignore file holds either its old bytes (or stays absent when it was absent) or exactly the rule's bytes, since R-DASH-14 lets an I/O error in step 2 or 3 leave the line or not. Every check fault (an unreadable page, no single marker pair, `.truth` absent or a regular file) exits 2 before any write: the ignore file and any earlier copy keep their bytes and `st_mtime_ns`, and with `.truth` absent nothing is created. When the ignore file was absent, an I/O error after the checks may leave the ignore file it created, holding both lines (inspection default 2), and never a copy.

**Formal.** With rule(g) the bytes R-DASH-14 gives (g itself when `"dashboard-lint/" ∈ g.split("\n")`; `"dashboard-lint/\n"` or `"\ndashboard-lint/\n"` when `g = ""`; `g + ("" if g.endswith("\n") else "\n") + "dashboard-lint/\n"` for any other existing g; `"ledger.db\ndashboard-lint/\n"` when g does not exist): `exit = 0 ⇒ read(copy) = strip(read(page)) ∧ g' = rule(g)`; `"dashboard-lint/" ∈ g.split("\n") ⇒ g' = g ∧ mtime(g') = mtime(g)`; `check_fault ⇒ exit = 2 ∧ Δ = ∅`; `isdir(.truth/.gitignore) ⇒ exit = 2 ∧ Δ = ∅`; `isfile(.truth/dashboard-lint) ⇒ exit = 2 ∧ g' = rule(g) ∧ ¬exists(copy)`; `step3_io_error ⇒ exit = 2 ∧ g' ∈ {g, rule(g)} ∧ ¬isfile(copy)`; `isfile(copy) ⇒ isfile(g') ∧ "dashboard-lint/" ∈ g'.split("\n")`, at every point the test observes.

**Scope.** The starter copy and P0, before and after writes; ignore files absent, empty, as `ledger.py` writes it, holding the line, holding it as a last line with no final newline, lacking a final newline after `build/`, holding `dashboard-lint`, `/dashboard-lint/` or `dashboard-lint/ `, and holding comment and blank lines; each run twice; the four I/O cases and the four check faults. A test that can still write into the mode-0o500 folder (it runs as a superuser) cannot build that case and FAILS.

**Evidence.** E3 (the copy and ignore bytes and their stats re-read; snapshots of T).

**Violation.** A copy other than the strip; an ignore file other than the rule's bytes (after an I/O error in step 3, other than its old bytes or the rule's bytes); a second line `dashboard-lint/`; a copy without the line at any point the test observes; a check fault that changes a file; `.truth` created; a run that rewrites a current copy; a run with `.truth/.gitignore` a directory that changes anything; a step-3 I/O case that leaves the 0o500 folder or the directory at the copy path with another mode or with any entry inside.

**Check.** `test_build_dashboard_lint.py::test_c_dash_42_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-42.lint.json`)** stored (before, after, exit) records the verdict function must FAIL:
a. a copy holding the page's old block where the strip holds `\n`.
b. an ignore file whose last line `build/`, with no final newline, became `build/dashboard-lint/`.
c. an ignore file holding `dashboard-lint/` twice after a second run.
d. an ignore file created holding `dashboard-lint/\n` alone.
e. an ignore file whose old line `*.tmp` was dropped.
f. a second run recorded with the copy's `st_mtime_ns` moved.
g. a run with `.truth/dashboard-lint` a regular file recorded as exit 2 with the ignore file lacking `dashboard-lint/`.
h. a run with `.truth` absent recorded with a new `.truth/`.
i. a run on a page with two begin markers recorded with the ignore file changed.
j. a run with `.truth/.gitignore` a directory recorded as exit 2 with a copy present.
k. a run with a current copy and an ignore file lacking the line recorded with the ignore file unchanged.
l. an ignore file holding `ledger.db` then `dashboard-lint` recorded as unchanged.
m. an empty ignore file recorded after the run as `ledger.db\ndashboard-lint/\n` (an empty file treated as absent).
n. a run with the copy path a directory recorded with a file `page-stripped.html` inside that directory.
B_o: two seeded variants must fail through the real CLI: one that writes the copy before the ignore line (cases g and j), and one that appends the line without looking for it first (case c).

**Tautology.** T5 read-own-write: the copy is compared with the test's own strip of the page, never with what the script reports. T12 fixture echo: the expected ignore bytes are built by the test from the old bytes and R-DASH-14's rule. T8 stale: every stat is taken after the run it judges.

#### C-DASH-43 · The starter equals its own strip, carries every phase and ring and no element, holds the page parts, and `dashboard.py` never reads it
Covers: R-DASH-15, R-DASH-16

**Predicate.** The file `skills/pipeline/templates/build-dashboard.html` of the plugin under test (the starter) is a regular file, not a link, that decodes as strict UTF-8, holds no NUL byte, holds exactly one BEGIN and one END with BEGIN first, and has region `\n`, so strip(starter) equals the starter byte for byte (0.4). Its shapes, as C-DASH-40 defines them (the start and self-closing tags `html.parser` reports outside scripts, styles and comments, SVG tags included), give a set of `data-phase` values equal to the 16 phases exactly (every phase is carried, and no other value occurs, since any other value is a lint fault) and a set of `data-ring` values equal to `{"0", "1", "2", "3"}` exactly; each of those values is carried by at least one shape that lies inside an `svg` element (R-DASH-15: the example pictures are plain inline SVG); and no shape carries `data-element`. The starter holds exactly one element each with `id="view-toggle"`, `id="ledger-time"`, `id="slug-table"` and `id="legend"`; the text of `#legend` in the static markup (script and style text left out, character references decoded, each run of whitespace read as one space) holds each of the five sentences of R-DASH-16 word for word: (1) `A chip reads only the files its row stored; an input a later run would add cannot show.` (2) `A sign-off is not tied to the bytes of the design it signed.` (3) `A refused call writes no row, so its phase shows unchanged.` (4) `Rings 0, 1 and 3 read amber at best until build, codebase, staging and trail write rows.` (5) `There is no building-now color; a phase with work under way and no row reads grey.`; and the literal `build-dashboard-view` occurs in its page script (0.13). The starter holds no machine path: no substring equal to the absolute path or the realpath of the plugin checkout the test reads, of T, or of the home folder of the user running the test (a home folder of `/`, or an empty home value, is left out of this list, since every closing tag holds `/`), and no match of the generic pattern `(?<![A-Za-z0-9._~-])/(?:Users|home|root|private|tmp|var|opt|srv|mnt|Volumes)/` or of the drive pattern `(?<![A-Za-z0-9])[A-Za-z]:\\[A-Za-z0-9._ -]+\\`. `dashboard.py --lint` on the starter copy, in an R whose `docs/design/` holds one design doc with no element heading, exits 0 with the JSON line `ok` true, `page` the typed `--page` and `faults` 0, and empty stderr; with no design doc at all it exits 1 and its stderr is exactly the one line `dashboard-lint: no design docs under docs/design` (C-DASH-41), so neither run prints a `data-phase` or `data-ring` fault. `dashboard.py` never reads the starter: each mode (write, `--check`, `--lint`, `--emit-stripped`), each time run from the same initial R at the same path, gives the same exit code, the same stdout and stderr bytes and the same R afterwards (its set of paths, and each path's type, mode bits and bytes or link target; times are left out, since a run that writes stamps new ones) whether S's `../templates` holds the starter, is removed, or holds a starter of garbage bytes (invalid UTF-8 and two BEGIN markers).

**Formal.** `regular(st) ∧ utf8_strict(st) ∧ 0x00 ∉ st ∧ strip(st) = st`; `{v | (s, "data-phase", v), s ∈ shapes(st)} = PHASES16`; `{v | (s, "data-ring", v), s ∈ shapes(st)} = {"0","1","2","3"}`; `∀ v ∈ PHASES16 ∪ {"0","1","2","3"}: ∃ s ∈ shapes(st) ∩ in_svg(st) carrying v`; `¬∃ s ∈ shapes(st): data-element ∈ attrs(s)`; `∀ i ∈ {view-toggle, ledger-time, slug-table, legend}: |{e : id(e) = i}| = 1`; `∀ s ∈ LEGEND5: s ⊑ norm(text(#legend))`; `∀ p ∈ MACHINE(plugin, T, home): p ∉ st`; `¬match(GENERIC_PATH, st) ∧ ¬match(DRIVE_PATH, st)`; `"build-dashboard-view" ⊑ script(st)`; `lint(copy, R_one_doc) = (0, ok true, faults 0, stderr "") ∧ lint(copy, R_no_doc) = (1, stderr "dashboard-lint: no design docs under docs/design")`; `∀ m ∈ MODES: out(S + starter, m) = out(S − templates, m) = out(S + garbage, m)` over (exit, stdout, stderr, contents(R)).

**Scope.** The one starter of the plugin under test, read from the checkout; the lint runs on the starter copy (0.3) in an R with one element-free design doc and in an R with none; the never-read check runs all four modes on the starter copy and on P0, each over a two-slug ledger, from S with each of the three states of `../templates` (only that folder differs between the runs).

**Evidence.** E3 (the starter's bytes and tag scan re-read from disk; the three runs' outputs and R's contents re-read after each run).

**Violation.** A starter that differs from its strip; a phase or ring missing, carried only outside every `svg` element, or an extra `data-phase` or `data-ring` value; any `data-element`; a missing or doubled id; a legend sentence changed by one character; the key spelled otherwise; a machine path; a lint fault line on the element-free repo; any difference between the runs from the three states of `../templates`.

**Check.** `test_build_dashboard_page.py::test_c_dash_43_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-43.json`)** stored starter texts and run records the verdict function must FAIL:
a. a starter whose region is `\n\n`.
b. a starter whose only `data-phase="trail"` shape was removed.
c. a starter holding `data-phase="Review"` beside all 16 phase names.
d. a starter holding `data-ring="4"`.
e. a starter holding `<rect data-element="Q-ELEM-1"/>`.
f. a starter holding two elements with `id="legend"`.
g. a starter whose legend reads `A refused call writes no rows, so its phase shows unchanged.`
h. a starter whose page script stores the pick under `build_dashboard_view`.
i. a starter whose SVG `<title>` holds an absolute home path that only the generic pattern catches: a slash, `home`, a slash, then `acme/build-dashboard.html` (the fixture joins that path from fragments at load, so no file of the tree holds it whole; the plugin's machine-path scan reads every file, fixtures included).
j. a starter holding a NUL byte inside an HTML comment.
k. a run record where `--lint` from the S without `../templates` printed a stderr line that the run from the full S did not.
l. a starter whose phase shapes are HTML `div` elements outside any `svg` element.
B_o: three seeded variants must fail: a starter copy whose region holds an old block (through strip), a starter copy with its `data-ring="3"` shapes removed (through the tag scan and the lint), and a `dashboard.py` variant that opens `../templates/build-dashboard.html` and exits 2 when it is missing (through the three states of `../templates`, case k).

**Tautology.** T13 scope from sink: the expected phase and ring sets come from the spec's table (0.6), never from the starter's own tags. T10 same-source oracle: strip is the test's helper (0.4), never `dashboard.py`. T2 vacuous: the set equalities need every phase and ring present, so an empty scan cannot pass. T12 fixture echo: the never-read check compares three live runs of the real script with each other, never one run with a stored answer.

#### C-DASH-44 · All script the page can run is its inline page script, which touches storage only inside a `try` block and names no network call or other data source
Covers: R-DASH-16, R-DASH-17

**Predicate.** On the starter and on each of the four pages of C-DASH-45's corpus, the page decodes as strict UTF-8 and the page script (0.13) is all the script the page can run. In the markup, as the test's parse reports it (`html.parser`, character references decoded, SVG and MathML elements included): every `script` element's `type`, trimmed and lower-cased, is absent, empty, `text/javascript`, `module` or `application/json`; no `script` element carries `src`, `href` or `xlink:href`, and no `script` text holds `<!--`; no element is an `iframe`, `frame`, `object`, `embed`, `portal`, `fencedframe`, `applet`, `form`, `noscript`, `plaintext`, `xmp`, `noembed` or `noframes`; no element carries `srcdoc` or an attribute whose name starts with `on`; no attribute value, with tab, line feed and carriage return removed and lower-cased, holds `javascript:` anywhere; and none of the three shapes where `html.parser` and a browser read the markup two ways occurs: a marked section (`<![`, as in `<![CDATA[`), a self-closing tag of a raw-text element (`script`, `style`, `title`, `textarea`, `iframe`, `xmp`, `noembed`, `noframes`, `noscript` or `plaintext`), which a browser opens, and, inside `svg` or `math`, a `script` element, a raw-text element whose text holds `<`, or a `style` whose text holds `&`, since a browser reads markup and character references there that `html.parser` keeps as text (so `&#64;import` there loads a style sheet the CSS scan of C-DASH-46 never sees).

The test's own lexer reads each script of the page script. White space is tab, U+000B, U+000C, space, U+00A0, U+1680, U+2000 to U+200A, U+202F, U+205F, U+3000 and U+FEFF; a line ends at line feed, carriage return, U+2028 or U+2029. Comments `//` and `/* */` drop out. A string in single or double quotes, and each chunk of a template in back quotes, becomes one token whose value is its text with its escapes read (`\n`, `\xHH`, `\uHHHH`, `\u{H…}` and the rest); the code inside `${` `}` is lexed as code; a name may hold `\u` escapes, which the lexer reads. A slash starts a regular expression at the start of a script or of a template expression, after a punctuator other than `)`, `]`, `}`, `++` and `--`, after a `)` that closes the head of an `if`, `for`, `while` or `with`, and after the keywords `return`, `typeof`, `instanceof`, `in`, `new`, `delete`, `void`, `throw`, `case`, `do`, `else`, `break`, `continue`, `debugger`, `default` and `extends` where they are not member names; after any other name, a number, a string, a template, a regular expression, `]` or any other `)`, it divides. Brackets, braces and parentheses must balance. The lexer fails closed: text a browser could read with another meaning is a fault of its own (tag `lex`), never a pass: a character that starts no token, a `#` not followed by a name (a hashbang included), a bad number, an unterminated string, template, regular expression or comment, regular-expression flags outside `dgimsuyv` or repeated, a keyword written with an escape, an HTML-like comment (`<!--` or `-->`) outside a string, template, regular expression or comment (the markup rules fail `<!--` anywhere in a script's text), a slash after `}`, `++`, `--`, `of`, `yield`, `await` or the label of a `break` or `continue`, and unbalanced brackets. Then, on the tokens:
(a) **storage**: every name token `localStorage`, a member name included, lies inside the block of a `try` statement (the braces that directly follow the keyword `try`, never its `catch` or `finally` block) whose `catch` keeps what the block throws: the `try` has a `catch` with no binding or with one plain name, and neither that `catch` block nor a `finally` block holds the keyword `throw`. No `function`, `class` or `=>` token lies between that block's opening brace and the name, and each bracket still open at the name inside the block runs what it holds at once, inside the try: a square bracket; a parenthesis, unless its `)` is followed by `=>`, or by `{` where the parenthesis is not the head of an `if`, `for`, `while`, `with`, `switch` or `catch`; a brace at the start of the script, after a punctuator other than `)`, `]`, `=>` and `#`, after a template chunk, after a `)` that closes the head of one of those six statements, or after `else`, `try`, `do`, `finally`, `catch` or a keyword of the slash list above, none of them a member name; so never the body of a method, getter or setter, nor a default parameter. The name is followed directly (white space and comments allowed) by `.getItem(`, `.setItem(` or `.removeItem(`, so no alias of the store exists. The word `localStorage` occurs inside no string or template text;
(b) **denied names**: none of the 88 names below occurs as a name token (a member name included; case counts) or, read with its escapes, as a whole word inside a string or template text (a word ends at any character outside `A-Za-z0-9_$`); only `open` may occur inside a string, since the chip reasons of R-DASH-04 and R-DASH-07 hold that word (`open findings <n>`, `proof has open findings`) and a string alone reaches no member. Network, workers, other stores, code or markup from text: `fetch`, `XMLHttpRequest`, `WebSocket`, `EventSource`, `sendBeacon`, `importScripts`, `Worker`, `SharedWorker`, `serviceWorker`, `RTCPeerConnection`, `WebTransport`, `Image`, `Audio`, `FontFace`, `import`, `sessionStorage`, `indexedDB`, `caches`, `cookie`, `location`, `referrer`, `history`, `navigator`, `opener`, `postMessage`, `BroadcastChannel`, `eval`, `Function`, `Reflect`, `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `createContextualFragment`, `DOMParser`, `write`, `writeln`, `setAttributeNS`. Markup or attributes written another way: `setHTMLUnsafe`, `parseHTMLUnsafe`, `setHTML`, `execCommand`, `createAttribute`, `createAttributeNS`, `setAttributeNode`, `setAttributeNodeNS`, `createElementNS`, `attributes`, `getAttributeNode`, `getAttributeNodeNS`, `removeAttributeNode`, `XSLTProcessor`, `parseHTML`. A denied name or a property setter reached without writing its name: `constructor`, `getOwnPropertyDescriptor`, `getOwnPropertyDescriptors`, `__lookupGetter__`, `__lookupSetter__`, `__defineGetter__`, `__defineSetter__`. A hidden string built: `fromCharCode`, `fromCodePoint`, `atob`, `unescape`, `decodeURI`, `decodeURIComponent`. Opening, sending or navigating: `open`, `submit`, `requestSubmit`, `assign`, `navigation`, `fetchLater`, `WebSocketStream`, `webkitRTCPeerConnection`, `PaymentRequest`, `PresentationRequest`, `Notification`, `addModule`, `clientInformation`. Style written where `url()` and `@import` load: `cssText`, `setProperty`, `insertRule`, `styleSheets`, `adoptedStyleSheets`, `CSSStyleSheet`, `attributeStyleMap`, `styleMap`, `animate`, `KeyframeEffect`. The name `with` occurs only as a member name, so no `with` statement turns a plain name into a member of an object;
(c) **attributes and elements**: each `setAttribute`, `removeAttribute` and `toggleAttribute` is called in place (a `(` follows the name) with a string literal as its whole first argument (a `,` or `)` follows the string), and that string, lower-cased, is none of the 13 load names `src`, `srcset`, `srcdoc`, `href`, `xlink:href`, `action`, `formaction`, `ping`, `poster`, `background`, `attributionsrc`, `type` and `style`, and does not start with `on`; each `createElement` is called with one string literal alone that, lower-cased, names a plain element: `span`, `div`, `p`, `table`, `thead`, `tbody`, `tfoot`, `tr`, `th`, `td`, `caption`, `strong`, `em`, `b`, `i`, `small`, `code`, `ul`, `ol`, `li` or `br`; no member `src`, `srcset`, `srcdoc`, `href`, `action`, `formaction`, `formAction`, `ping`, `poster`, `background`, `attributionSrc`, `type` or `style` is reached with `.` or `?.`; and no load name, as a name or a string in any case, is an object key (after `{` or `,`, before `:`);
(d) **computed members**: for each `[` that reads a member of the value before it (after a literal, `)`, `]`, `}`, `++`, `--`, `?.`, a member name, or a name other than the 31 keywords `break`, `case`, `catch`, `class`, `const`, `continue`, `debugger`, `default`, `delete`, `do`, `else`, `enum`, `export`, `extends`, `finally`, `for`, `function`, `if`, `import`, `in`, `instanceof`, `new`, `return`, `switch`, `throw`, `try`, `typeof`, `var`, `void`, `while` and `with`; `of` counts as such a name unless it follows a name, `]` or `}`), the token before it (before `?.` where one stands there) is none of the names `window`, `globalThis`, `self`, `document`, `top`, `parent`, `frames`, `this`, `defaultView` and `ownerDocument`, nor a member named `view` (an event's window); the key holds no string, template or regular expression; the member is not written: none of the 16 assignment operators (`=`, `+=`, `-=`, `*=`, `/=`, `%=`, `**=`, `<<=`, `>>=`, `>>>=`, `&=`, `|=`, `^=`, `&&=`, `||=`, `??=`) follows its `]` or the closing bracket of any bracket around it (so no `(a[k]) = v`, `[a[k]] = v` or `({ x: a[k] } = v)`, and a value read inside such a pattern fails too), and it stands before no `in` or `of` of a `for` head around it (`for (a[k] of v)`); and it is not called (no `(`, template or `?.(` follows its `]`);
(e) **timers**: each `setTimeout` and `setInterval` is called in place with a function written in place as its first argument (`function`, or an arrow with one name or a parameter list, each `async` or not), so no string or other value can become code.

**Formal.** `utf8_strict(P)`; with `sc` the parse of P: `∀ s ∈ scripts(sc): type(s) ∈ {⊥, "", "text/javascript", "module", "application/json"} ∧ attrs(s) ∩ {src, href, xlink:href} = ∅ ∧ "<!--" ⋢ text(s)`; `∀ e ∈ tags(sc): name(e) ∉ FRAMES7 ∪ BANNED6 ∧ ∀ (k, v) ∈ attrs(e): k ≠ srcdoc ∧ ¬prefix("on", k) ∧ "javascript:" ⋢ lower(v ∖ {TAB, LF, CR})`; `decls(sc) = ∅ ∧ ∀ r ∈ raw(sc): ¬selfclosed(r) ∧ ¬(foreign(r) ∧ (name(r) = script ∨ "<" ⊑ text(r) ∨ (name(r) = style ∧ "&" ⊑ text(r))))`. For each script s of the page script, `toks = lex(s)` exists (else a `lex` fault) and: `∀ o ∈ ids(toks, localStorage): ∃ B ∈ tries(toks): open(B) < o < close(B) ∧ keeps(B) ∧ toks(open(B)..o) ∩ {function, class, =>} = ∅ ∧ ∀ k ∈ open_at(B, o): in_place(k) ∧ toks(o+1..o+3) = (".", m, "(") with m ∈ {getItem, setItem, removeItem}`; `∀ t ∈ texts(toks): ¬word(localStorage, t)`; `∀ w ∈ DENY88: w ∉ ids(toks) ∧ (w = open ∨ ∀ t ∈ texts(toks): ¬word(w, t))`; `∀ x ∈ ids(toks, with): member(x)`; `∀ c ∈ ids(toks, ATTR3): next(c) = "(" ∧ str(arg0(c)) ∧ lower(arg0(c)) ∉ LOAD13 ∧ ¬prefix("on", lower(arg0(c)))`; `∀ c ∈ ids(toks, createElement): args(c) = [str x] ∧ lower(x) ∈ PLAIN21`; `∀ m ∈ members(toks): m ∉ LOADPROPS13`; `∀ k ∈ keys(toks): lower(k) ∉ LOAD13`; `∀ x ∈ member_brackets(toks): base(x) ∉ GLOBALS10 ∪ {.view} ∧ key(x) ∩ {str, tpl, re} = ∅ ∧ after(x) ∉ ASSIGN16 ∪ {"(", tpl, "?.("} ∧ ∀ b ∈ around(x): after(b) ∉ ASSIGN16 ∧ ¬for_target(x)`; `∀ c ∈ ids(toks, {setTimeout, setInterval}): next(c) = "(" ∧ fn_in_place(arg0(c))`. Floor, per page: `Σ_s |ids(lex(s), localStorage)| ≥ 1 ∧ Σ_s |tries(lex(s))| ≥ 1`.

**Scope.** The starter and the four pages of C-DASH-45's corpus (`two_slugs`, `test_shapes`, `nasty`, `decoy`), each rendered by the real `dashboard.py` from the starter copy or a variant of it (`test_shapes` swaps its pictures for test shapes, `decoy` adds a decoy data block before BEGIN); every `script` element and every attribute the test's parse finds, SVG and MathML included; every script of the page script (0.13) lexed and checked on its own, while the `application/json` data block meets the markup rules only. Floor: per page, across its page scripts, at least one name token `localStorage` and at least one `try` statement, else the page FAILS (tag `floor`), since a page with no storage use passes (a) vacuously while it forgets the pick (C-DASH-45 proves the memory).

**Evidence.** E3 (the page bytes re-read from disk, parsed by `html.parser` and lexed by the test's own lexer; no part of the scan comes from `dashboard.py`).

**Violation.** A page that is not strict UTF-8; a script of another type, a script with `src`, `href` or `xlink:href`, or a script text holding `<!--`; a frame, `form`, `noscript`, `plaintext`, `xmp`, `noembed` or `noframes` element; `srcdoc`, an event handler attribute or a `javascript:` value; a marked section, a self-closing raw-text tag, or a script, a markup-holding raw-text element or a style holding a character reference inside `svg` or `math`; a script the lexer cannot read with one meaning; a storage name outside every try block whose catch keeps the error (a try with no catch, a catch that rethrows, a catch or finally block), behind a function, class, arrow, method, getter or default parameter, not a direct method call, or inside a string; any denied name, or a `with` statement; an attribute method not called in place, with a computed first argument, or given a load name or a handler name; `createElement` of anything but one plain element named by a string; a load property reached with a dot, or a load name as an object key; a computed member of a global or of an event's view, a computed key that holds a string, or a computed member written (by an assignment operator, through a pattern or parentheses, or as the target of a `for` head) or called; a timer whose first argument is not a function written in place; a page with no storage name or no try statement.

**Check.** `test_build_dashboard_page.py::test_c_dash_44_*`. Beside the starter, the corpus and the cases below, the rule controls in the test file pass look-alikes (`LEX_GOOD`, `MARKUP_GOOD`) and fail each sub-rule through its own fault (`LEX_BAD` with exactly one fault of its tag, `MARKUP_BAD` by the fault text), each of the 88 names fails in code and in a string, and a page that is not UTF-8, the starter half and the page half of the check each fail with the tag they name.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-44.json`)** stored edits of the skeleton page (`fixtures/known-bad-build-dashboard/C-DASH-43.page.html`, which passes); each edited page must FAIL with exactly its one tag, shown in brackets:
a. [`ls`] `const v = localStorage.getItem("build-dashboard-view");` at the top level.
b. [`ls`] `try { show(); } finally { localStorage.setItem(K, v); }`.
c. [`ls`] `try { get = () => localStorage.getItem(K); } catch (e) {}`, with `get()` called after the statement.
d. [`ls`] `try { const ls = localStorage; } catch (e) {}`.
e. [`deny`] `if (typeof fetch === "function") { fetch("data.json"); }`.
f. [`index`] `window["fe" + "tch"]("x");`.
g. [`deny`] `cell.innerHTML = chip.text;`.
h. [`attr`] `el.setAttribute("src", url);`, with `el` the legend element and `url` a plain variable.
i. [`markup`] `<button id="view-toggle" onclick="flip()">`.
j. [`ls`] a script holding the comments `// localStorage below` and `/* try { */` with its storage call outside every try block.
k. [`markup`] a page holding `<iframe srcdoc="<p>x</p>">`.
l. [`timer`] `setTimeout("paint()", 0);`.
m. [`ls`] `` const t = `${localStorage.getItem(K)}`; `` at the top level.
n. [`markup`] a page holding `<script type="application/javascript">` around a `fetch` call.
o. [`ls`] `try { stash = { get() { return localStorage.getItem("k"); } }; } catch (e) {}`, with `stash.get()` called after the statement.
p. [`ls`] `try { g2 = (a = localStorage.getItem("k")) => a; } catch (e) {}`, with `g2()` called after the statement.
q. [`ls`] `try { localStorage.getItem("k"); } finally {}`: no catch, so a blocked store throws out.
r. [`lex`] a second script `var o = {} / fetch("x") / 1;`, where a browser divides after `{}` and a lexer that starts a regular expression there hides the call.
s. [`deny`] `var b8 = a8.return / fetch("x") / 1;`: after a member named like a keyword the slash divides, so `fetch` is code.
t. [`lex`] a second script whose line starts with `-->` before `/*`, which a browser reads as a comment to the line end, so the next line's `fetch("x");` runs.
u. [`markup`] `<noscript><p title="</noscript><img src=x onerror=fetch(1)>"></p></noscript>`, where a browser that runs script ends the `noscript` inside the attribute value.
v. [`markup`] `<p><![CDATA[ > <img src=x onerror=fetch(1)> ]]></p>`, where a browser ends the marked section at the first `>`.
w. [`markup`] `<svg><script>var w8 = "&quot; + f&#101;tch(1) + &quot;";</script></svg>`, where a browser decodes the references inside the SVG script.
x. [`deny`] `fetch`, a no-break space (U+00A0), then `("x");`.
y. [`ls`] the skeleton's own storage read with its catch changed from `return null;` to `throw err;`.
z. [`markup`] `<script/>/*<p title="*/;fetch(1);/*"></p>*/</script>`, where a browser opens the self-closing script and runs `fetch(1)`.
B_o: four seeded variants of the starter, each run through the starter scan and the four corpus pages rendered from it, must fail with the tag of their rule: its first storage call moved ahead of the try statement that held it (`ls`, case a), a `fetch` call inside a branch that never runs (`deny`, case e), table text written through `innerHTML` (`deny`, case g), and an `onclick` attribute on the toggle (`markup`, case i).

**Tautology.** T4 proxy: a lexical scan stands in for run-time behavior, so each rule is stricter than the spec's sentence on purpose: rule (a) needs a catch that keeps the error, no function boundary and a direct method call, so the call's place in the text implies it runs inside a try that holds what it throws, and C-DASH-45 runs the script with storage blocked; and the lexer fails closed, so text it could misread (cases r and t) is a fault, never a pass. T3 loose: a list of names is a floor, not a proof that no network path or other data source exists. No rule here closes these paths: a global held in a plain variable or in parentheses and indexed by a key built from joined strings or from a regular expression's `source` (`var g = window, k = "fe" + "tch", f = g[k]; f("x")`, or `(window)[k]`), the member then called through a plain variable; `Object.values(window)` searched for a function; a style text written through `textContent` or an added text node that holds `url()` or an `@import` built from joined strings (a literal `@import` in a string fails through `import`); a click on a relative link (`a.click()`), since C-DASH-46 lets an `a` hold a relative `href`; data read from `window.name`, `document.URL`, `Date` or `performance`; a catch or finally block that throws without the keyword `throw` (a call of a function that throws, a member of `null`), which C-DASH-45's run with storage blocked meets on the paths the corpus takes; and a computed object key such as `{ ["src"]: x }`, which reaches an element only through `assign` (denied) or a computed write (rule (d)). The DOM double has no network, frame or other storage member, so a path the corpus runs that reaches one throws and FAILS, and the owner's L3 look at the demo covers the rest (§4 question 4). T6 mock: `html.parser` stands in for a browser's parser; where the two part ways (a `noscript`, a marked section, a self-closing raw-text tag, a script, markup or a character reference in a style inside `svg` or `math`), the markup rules fail the page, and cases u, v, w and z and a style inside `svg` holding `&#64;import` were checked once against a parser that follows the HTML standard, outside the tests (no test depends on it). T13 scope from sink: the scanned set is every script element and attribute the parse finds, never a list the page names; a script type outside 0.13's list FAILS even where a browser would run it (`application/javascript`, for one), since the scan must see all script, and the starter needs no other type. T2 vacuous: the per-page floor fails a page with no storage name or no try statement; the skeleton page passes, so each case fails for its edit; and each case must fail with exactly its one tag, so no case passes through a rule it does not name (cases e, f and k break their one rule at two or three places).

#### C-DASH-45 · In a DOM double the page paints exactly the block's colors, toggles to the author's markup and back, fills the table and the ledger time, and keeps working with storage blocked
Covers: R-DASH-16

**Predicate.** For every rendered page P of the corpus, with B = read_block(P) (0.4), the page script run in the DOM double (0.13) under each storage mode: (w) working, a Map-backed `localStorage` with `getItem`, `setItem`, `removeItem`, `clear`, `key` and `length`, kept across a reload, which builds a fresh tree and a fresh script context from the same page bytes; (b) blocked, where reading the global `localStorage`, bare or through `window` or `globalThis`, throws an error named `SecurityError`, as a browser with site data blocked does; (m) failing, where each method throws an error named `QuotaExceededError`. In every mode the script raises no uncaught error, at load or on a click of `#view-toggle` (the double clicks no other element; a click runs the click listeners of the toggle and then of each element around it), and, with the chips defined as the `span` elements whose `class` is exactly `chip` (R-DASH-16's markup) and a shape as an element carrying `data-phase`, `data-element` or `data-ring`:
1. **Opens on status when nothing is stored.** With an empty store, and in modes (b) and (m), after load every shape carries `data-status` equal to expect(shape): the deciding attribute is the first of `data-phase`, `data-element`, `data-ring` that the shape carries, whatever their order in the tag; its value v selects the map `B.combined.phases`, `B.combined.elements` or `B.combined.rings` in that order; and expect(shape) is that map's value for v when v is a key of the parsed map, else `grey`. So `constructor`, `__proto__`, `toString`, `hasOwnProperty`, `00` and the empty string paint grey, and a shape whose `data-phase` names no phase paints grey even when it also carries a known `data-ring`. In both views, an element that is neither a shape nor a chip carries `data-status` exactly as the page file has it, and an element the script creates, other than a chip, carries none.
2. **Toggles to the author's markup and back.** One click on `#view-toggle` leaves no shape carrying `data-status`, and every shape's attribute names and values equal those it has in the page file; a second click restores rule 1's paint exactly. The table and the ledger time read the same in both views: a chip is no shape, and the chip markup of R-DASH-16 carries `data-status` with no view condition.
3. **Fills the table and the ledger time.** `#ledger-time` has the text exactly `ledger time: ` followed by `B.ledger_time`, or exactly `ledger time: none` when it is null. Among the `tr` descendants of `#slug-table`, the rows that hold a chip number exactly len(B.slugs) and follow B.slugs in order: row i has a cell (`td` or `th`) holding no chip whose text, trimmed, equals `B.slugs[i].slug`, and exactly 16 chips, whose `data-chip-phase` values are `B.phases` in order, whose `data-status` values are the chips' `color` and whose texts are the chips' `text` exactly, each holding its state word (0.5); no chip carries `data-phase` (R-DASH-16), `data-ring` or `data-element` (either would make the chip a shape, which rule 2 strips and rule 1 repaints). A row without a chip (a header) is allowed. A slug or chip text holding `<`, `>` or `&` shows those characters in the text, and the table then holds as many elements as it does for the same block with each of those characters replaced by `x`.
4. **Remembers the pick.** In mode (w) the script calls only `getItem`, `setItem` and `removeItem`, always with the key `build-dashboard-view`; after a click to drawn and a reload the page opens on drawn (rule 2's markup), and after a click back to status and a reload it opens on status; the store's entry for the key after a pick (its value, or no entry) is the same each time that view is picked and differs between the two views. A store seeded with the keys `build-dashboard-view-old` and `acme` leaves the paint as rule 1 says and those keys unchanged. In modes (b) and (m), clicks still switch the view, and a reload opens on status.
5. **Reads only the block.** A page that also holds, before the data region, a `script` element of type `application/json` with `id="build-data-old"` and a block whose colors all differ still paints by B alone.

**Formal.** `∀ P, mode: uncaught(run(P, mode)) = ∅`; `∀ shape s: status(s) = M(a(s))[v(s)] if v(s) ∈ keys(M(a(s))) else "grey"`, `a(s) = first([data-phase, data-element, data-ring] ∩ attrs(s))`; `click ⇒ ∀ s: attrs(s) = attrs_file(s)`; `click² ⇒ paint = paint₀`; `chip_rows(#slug-table) ≅ B.slugs` in order, `chips(row_i) = [(p, B.slugs[i].phases[p].color, B.slugs[i].phases[p].text) | p ∈ B.phases]`; `text(#ledger-time) = "ledger time: " + (B.ledger_time if not null else "none")`; `storage_calls ⊆ {getItem, setItem, removeItem} × {"build-dashboard-view"}`.

**Scope.** The corpus, each page rendered by the real script: the starter copy over a two-slug ledger whose chips hold all four colors; a starter copy whose pictures are replaced by test shapes (its page script, toggle, legend and table kept) carrying every order of two and of three of the three attributes, each of the 16 phases, each ring key, linked and unlinked element ids, and the names above; a starter copy over a ledger whose slugs and stored input paths hold `<`, `>` and `&`; and the first page with the decoy of rule 5 inserted before BEGIN before the render. No shape in the corpus carries `data-status` in the page file (§3). Floor: across the corpus each map decides at least one shape of each color it can give (phases and rings: green, amber, red and grey; elements: green, red and grey), and chips of all four colors occur; a corpus below the floor FAILS, since a page that paints everything grey passes a grey-only corpus.

**Evidence.** E3 (each rendered page re-read and run in the double; the double's element tree, store and error log read after each step).

**Violation.** Any uncaught error; a shape painted other than expect(shape); `data-status` added, changed or removed on an element that is neither a shape nor a chip; a shape that keeps or gains any attribute in drawn view; a second click that paints otherwise; a wrong ledger-time text; a missing, extra or misordered row or chip; a row with no cell naming its slug; a chip carrying a shape attribute; a chip text other than its block text; a storage call with another method or key; a pick lost on reload in mode (w); a page that opens on drawn with nothing stored; a paint that follows the decoy.

**Check.** `test_build_dashboard_page.py::test_c_dash_45_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-45.json`)** stored (page, block, observed double state) records the verdict function must FAIL:
a. a shape `<rect data-ring="1" data-phase="spec">` observed with the ring's color where the phase's color differs.
b. a shape with `data-phase="constructor"` observed with a `data-status` other than `grey`.
c. a drawn view where a shape holds `data-status=""`.
d. a drawn view where a shape kept a `class` the script added.
e. a two-slug block observed with one chip row.
f. a row whose chips list `trail` before `dashboard-lint`.
g. a chip carrying `data-phase="review"`.
h. a chip whose text is its color, `amber`, where its block text is `stale: inputs not parsed`.
i. `#ledger-time` reading `ledger time: null`.
j. a mode (w) call log holding `setItem("view", "drawn")`.
k. a mode (w) reload after a drawn pick observed opening on status.
l. a mode (b) load observed with an uncaught `SecurityError`.
m. a slug `<b>x</b>` observed with a `b` element in the table.
n. a paint observed following the decoy block.
o. a legend swatch whose authored `data-status="green"` was removed in drawn view.
B_o: five seeded variants of the starter's page script must fail through the double: one whose storage read sits outside its try block (case l), one that checks `data-ring` before `data-phase` (case a), one that looks a value up with a plain index and `||` (case b), one that sets `data-status` to the empty string in drawn view (case c), and one that puts `data-phase` on each chip (case g).

**Tautology.** T6 mock: the double models a browser and is not one; its members follow the DOM standard, a missing member throws and FAILS, and the owner's L3 look at the demo in a real browser is the end-to-end check (§4 question 4); the double has no network at all, so its table is R-DASH-17's network-off render, and it runs each script when a parser would, so a script that queries the page before the page exists fails here as in a browser. T12 fixture echo: the expected colors come from read_block of the page under test and R-DASH-16's precedence, never from what the double shows. T1 constant: the color floor fails a page that paints one color. T13 scope from sink: the shapes are the ones the test's parse of the page finds, never a list the page names. T15 shared misunderstanding: "one row per slug" is read as a row that names its slug in a cell of its own, since a row that names none cannot be told apart from another.

#### C-DASH-46 · The starter and every rendered page load nothing, use system fonts, hold no machine path, and define eight color tokens whose pairs reach contrast 4.5 in light and dark
Covers: R-DASH-17, R-DASH-15

**Predicate.** For the starter and for every rendered page of the corpus (C-DASH-45), on ledgers whose slugs, stages, element ids, runner names and proof names hold no `/` and no `:` and whose stored input paths hold no `:`:
1. **Loads nothing.** No substring `://`, and no `<link` and no `@import` in any case. A url value is bad when, read as the URL parser reads it (every tab, line feed and carriage return removed, then the leading white space and ASCII control characters stripped), it starts with a scheme (`[A-Za-z][A-Za-z0-9+.-]*:`, so `data:` and `javascript:` too) or with two characters that are each `/` or a backslash. On every page: no value of `src`, `href`, `xlink:href`, `poster`, `background`, `data`, `action` or `formaction` is bad; no piece of a `srcset` or `ping` value, split at white space and commas, is bad; no `meta` whose `http-equiv` is `refresh` (in any case, white space trimmed) opens a bad url, the url being what follows the time, an optional `;` or `,`, an optional `url=` and an opening quote; no element whose `attributeName` names `href` (trimmed of CSS white space, lower-cased A to Z, the part after its last colon, as SMIL `set` and `animate` read it) gives a bad value in `to`, `from`, `by` or any non-empty `;`-part of `values`; no `url(` in any case has an argument that, quotes and white space removed, is bad; no `script` element has `src`; and CSS, read as CSS Syntax 3 tokens with escapes decoded and names lower-cased A to Z, in the text of every `style` element and in every attribute value, holds no at-rule named `import` and no bad url among its url tokens (bad url tokens included), the strings that open `url(` and `src(`, and the strings inside `image-set(`, `-webkit-image-set(` and `image(`. The starter, being one self-contained file, also holds no attribute named `src`, `srcset`, `srcdoc`, `poster`, `background`, `action`, `formaction` or `ping`; no `iframe`, `frame`, `object`, `embed`, `portal` or `base` element; no `meta` whose `http-equiv` is `refresh`; no `href` or `xlink:href` on an element other than `a` whose value does not start with `#`; no value set on `href` through `attributeName` that, read as a url, does not start with `#`; and no `url(` argument and no CSS url (read as above) that does not start with `#`.
2. **System fonts only.** No `@font-face` in any case, no at-rule named `font-face` in CSS read as in rule 1, and no `font-face` element. Every font value passes: each `font-family` declaration and `font` shorthand in `style` elements and `style` attributes, each `font-family` attribute, the `face` of each `font` element (read as a `font-family` value), and each value an element sets on `font-family` or `font` through `attributeName` (read as in rule 1; a value of that property). A value, read as CSS tokens with escapes decoded and a final `!important` dropped, passes when it is one whole CSS-wide keyword (`inherit`, `initial`, `unset`, `revert`), or, for `font` only, one whole system-font keyword (`caption`, `icon`, `menu`, `message-box`, `small-caption`, `status-bar`), or when its last family is one generic family name alone (`serif`, `sans-serif`, `monospace`, `cursive`, `fantasy`, `system-ui`, `ui-serif`, `ui-sans-serif`, `ui-monospace`, `ui-rounded`, `math`, `emoji`, `fangsong`, compared lower-cased A to Z): for `font-family`, and for a `font` shorthand that holds a comma, the tokens after the last comma (all of them when a `font-family` value holds none) are that one name; a `font` shorthand with no comma ends with a size (a number, percentage or dimension token) and then that one name.
3. **No machine path.** No substring equal to the absolute path or the realpath of R, S, T, the plugin checkout or the home folder of the user running the test (a home folder of `/`, or an empty home value, is left out of this list, since every closing tag holds `/`); the starter also passes C-DASH-43's generic patterns.
4. **Tokens.** Each of the eight names `--dash-<c>-fg` and `--dash-<c>-bg`, for c in `green`, `amber`, `red` and `grey`, is declared exactly once across the top-level rules whose selector is exactly `:root`, and exactly once across the `:root` rules inside `@media` blocks whose prelude, read as CSS tokens with escapes decoded, names compared lower-cased A to Z and white space between tokens ignored, is `(prefers-color-scheme: dark)` and nothing more; a selector loses only CSS white space (space, tab, line feed, carriage return, form feed) at its ends, and a declaration name loses the same and has its escapes decoded; each value is `#` followed by six hex digits as written; no other rule and no `style` attribute declares any of them. A declaration counts in a block only inside a `style` element a browser surely applies: no `media`, `title` or `disabled` attribute, a `type` that is absent, empty or `text/css` in ASCII case, and no `template` (a self-closing `<template/>` included), `math` or `noscript` element around it; one in any other `style` element counts as declared elsewhere. No `@property` rule (the at-keyword in any case, escapes decoded, CSS read as in rule 1) names any of them.
5. **Contrast.** For each of the two blocks and each color, the ratio of `fg` to `bg`, computed by the test unrounded as (L1 + 0.05) / (L2 + 0.05) with L1 the larger relative luminance, L = 0.2126 R + 0.7152 G + 0.0722 B, and each channel c = v / 255 linearized as c / 12.92 when c ≤ 0.04045 and ((c + 0.055) / 1.055) ^ 2.4 otherwise, is at least 4.5 (WCAG's older cut 0.03928 gives the same value for every 8-bit channel).
6. **Agnostic check.** `agnostic_check.py`, run from S under `-I` with `--root` a temp tree holding the starter at `skills/pipeline/templates/build-dashboard.html`, `dashboard.py` at `skills/pipeline/scripts/dashboard.py` and a filled page at `docs/design/build-dashboard.html`, and with `--deny` a file in T outside that tree holding invented words (`zorblat`, `quuxnet`), exits 0 with `files_scanned` 3, so all three files are read as text; no test reads the owner's own deny file.

**Formal.** `bad(v) = (scheme ∨ netpath2)(lstrip(v ∖ {TAB, LF, CR}))`; `"://" ∉ page ∧ "<link" ∉ lower(page) ∧ "@import" ∉ lower(page)`; `∀ e, (k, v) ∈ attrs(e): (k ∈ URLATTRS8 ⇒ ¬bad(v)) ∧ (k ∈ {srcset, ping} ⇒ ∀ p ∈ split(v): ¬bad(p))`; `∀ m ∈ refresh_metas: ¬bad(target(m))`; `∀ e: local(attributeName(e)) = href ⇒ ∀ v ∈ smil(e): ¬bad(v)`; `∀ u ∈ url_args(page, attr_values) ∪ css_urls(styles, attr_values): ¬bad(u)`; `{import, font-face} ∩ at_names(styles, attr_values) = ∅`; `starter ⇒ LOADATTRS ∩ attrs = ∅ ∧ FRAMES ∩ tags = ∅ ∧ refresh_metas = ∅ ∧ ∀ e ≠ a: href(e) ∈ "#"·Σ* ∧ ∀ u ∈ url_args ∪ css_urls ∪ smil_href: u ∈ "#"·Σ*`; `font-face ∉ tags ∧ ∀ (p, f) ∈ font_values: f ∈ CSS_WIDE ∨ (p = font ∧ f ∈ SYSTEM_FONTS) ∨ last_family(p, f) ∈ GENERIC`; `∀ p ∈ MACHINE(R, S, T, plugin, home): p ∉ page`; `∀ n ∈ TOKENS8: |decls(n, :root, applied)| = 1 ∧ |decls(n, dark :root, applied)| = 1 ∧ decls(n, elsewhere) = ∅ ∧ n ∉ property_names`; `∀ c ∈ COLORS, k ∈ {light, dark}: ratio(fg(c, k), bg(c, k)) ≥ 4.5`; `agnostic(tree3, deny_T) = (exit 0, files_scanned 3)`.

**Scope.** The starter and the corpus above: every element and attribute as `html.parser` reports them (attribute values with character references decoded); every `style` element and `style` attribute, SVG ones included, read by a test-side CSS scan that drops comments and brackets rule blocks, and a stylesheet it cannot bracket FAILS; and, for rules 1, 2 and 4, the text of every `style` element and every attribute value read by a test-side CSS tokenizer after CSS Syntax 3 (section 4), escapes decoded. Rendered pages over ledger names holding `/` or `:` are out of scope, since R-DASH-10 writes ledger text raw apart from `<`, `>` and `&` (§3).

**Evidence.** E3 (page bytes re-read; ratios computed by the test from the page's own tokens); E2 for the agnostic run, whose JSON is checked against the tree's three files and against a seeded hit.

**Violation.** Any banned substring, attribute, element or url, read as written, as the URL parser reads it or as CSS tokens; an `@import`, an `@font-face`, or an `@property` that names a token, escapes decoded; a font value without one generic family last, in a declaration, a `font-family` attribute, a `font` face or an animated value, or a `font-face` element; a machine path; a token missing, declared twice, not six-digit hex, or declared in another rule, in a `style` attribute or in a `style` element a browser may not apply; a pair below 4.5 in either block; an agnostic run that exits non-zero or scans fewer than three files.

**Check.** `test_build_dashboard_page.py::test_c_dash_46_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-46.json`)** stored pages and token sets the verdict function must FAIL:
a. a starter holding `<a href="https://acme.example/">`.
b. a starter holding `<img src="logo.png">`.
c. a starter holding `<use href="pictures.svg#flow"/>`.
d. a style holding `@import "base.css";`.
e. a style holding `background: url(//acme.example/x.png)`.
f. a style holding `font-family: "Acme Sans", Helvetica;`.
g. a style holding `@font-face { font-family: Acme; }`.
h. a light block with `--dash-grey-fg: #777777` on `--dash-grey-bg: #ffffff` (ratio 4.478; `#767676` on `#ffffff`, ratio 4.542, passes).
i. a dark block with `--dash-amber-fg: #8a8940` on `--dash-amber-bg: #1f1f1f` (ratio 4.4998, below 4.5 though it rounds to 4.50).
j. a token set where `--dash-red-bg` is `#fff`.
k. tokens declared only under `:root`, with no dark block.
l. a dark block whose prelude is `screen and (prefers-color-scheme: dark)`.
m. a `[data-status=red]` rule that declares `--dash-red-fg` again.
n. a rendered page whose chip text holds R's absolute path.
o. an agnostic run record with `files_scanned` 2 because the starter held a NUL byte.
p. a starter whose `svg` start tag carries `xmlns="http://www.w3.org/2000/svg"` (an HTML page needs no namespace attribute, and the spec bans the `://`).
q. a starter whose style holds `background: u\72l(//acme.example/x.png)`, a url whose name a browser decodes from an escape.
r. a starter whose style opens with `@\69mport "base.css";`, an import rule whose name a browser decodes from an escape.
B_o: four seeded variants must fail: a starter copy with `<link rel="icon" href="favicon.ico">` added (rule 1), a starter copy whose dark grey pair is set to `#8a8940` on `#1f1f1f` (rule 5), a starter copy holding the word `zorblat` (rule 6: exit 1 with one hit naming the starter's path), and a `dashboard.py` variant that appends the repo's absolute path to each chip text (rule 3).

**Tautology.** T4 proxy: "system fonts only" is read as no web-font mechanism (no `@font-face`, `<link>` or `@import`, and no `FontFace` in the script, C-DASH-44) plus a generic family closing every stack, since no static test can tell whether a named family is installed. T4 proxy: "names no project" (R-DASH-15) and R-DASH-17's own pass line are the plugin's agnostic check with the owner's deny list, which the plugin's rules run over the whole plugin before every commit; a test cannot hold that list, so rule 6 proves with invented words only that the scanner reads all three files. T10 same-source oracle: the contrast formula is the test's own, from WCAG's definition, never a value the page states. T3 loose: ratios are compared unrounded, so 4.4998 fails. T3 loose, the other way: each reading below fails more pages than a browser would, never fewer: `font: medium serif` fails, since only a number, percentage or dimension counts as a size; `#14532\64` fails as a token value, since only six hex digits as written count; every attribute value is read as CSS, a `title` or an `alt` too; a `media`, `title` or `disabled` attribute on the token style fails it, and so does a token style inside `math`, even inside an `mi`, where a browser applies it; `srcset` and `ping` split at every white space and comma; an animation's `by` is read, though a browser ignores `by` on a url; and the leading strip takes DEL and every Unicode white space too, more than the URL parser's C0 controls and space. T15 shared misunderstanding: "self-contained" is read for the starter as loading nothing at all, a relative `src` included; a rendered page keeps the author's pictures as written (E-DASH-01), so a relative url passes there, and R-DASH-17's list (a `src=` or `href=` that starts with a scheme or `//`, a `url(` that names a scheme) binds the author's markup, read as every attribute, url list, refresh, animated `href` and CSS url through which a browser loads, sends to or opens a url. T9 claimant evidence: `files_scanned` is checked against the tree, and the seeded word proves the run reads the starter. T6 mock: the CSS tokenizer is the test's own, after CSS Syntax 3 (section 4), not a browser's; its readings of the escape, url and prelude rows were checked once, outside the tests, against a browser-grade CSS parser, and no test depends on it. The load scan reads the page text as written and the CSS rules read a style's text as `html.parser` keeps it, character references undecoded; inside `svg` or `math` a browser decodes them, so C-DASH-44 fails a style there whose text holds `<` or `&`, and no `@import` or `url(` hides behind a reference. T13 scope from sink: the rules read the elements `html.parser` finds; markup that a browser parses inside an `svg` or `math` style while `html.parser` keeps it as text (`<svg><style><img src="//acme.example/x.png"></style></svg>`) is left to C-DASH-44's markup rule, which fails such a style on the starter and on every page of the corpus, the same pages these rules read.

#### C-DASH-47 · `dashboard.py` imports only the standard library and `pipeline_config`, from its own folder at the front of `sys.path`, after turning bytecode writing off
Covers: R-DASH-17

**Predicate.** A parse of `dashboard.py` with `ast` finds: every `Import` alias and every `ImportFrom` (level 0 only, so no relative import) names a top-level module in `sys.stdlib_module_names` or `pipeline_config`; no `from pipeline_config import *`; no bare name (an `ast.Name`) `__import__`, `__builtins__`, `__loader__`, `exec`, `eval`, `compile` or `breakpoint`, so `re.compile` stays allowed; no import of `importlib`, `runpy`, `pkgutil`, `zipimport` or `builtins`; no attribute `__builtins__`, `__globals__`, `__import__`, `__loader__`, `__self__`, `__spec__` or `__subclasses__` of any object; no attribute `modules`, `meta_path`, `path_hooks`, `path_importer_cache`, `__dict__` or `__getattribute__` read from a name bound to `sys` or from any `x.sys`, and no `from sys import` of the first four; no `getattr`, `setattr`, `delattr` or `vars` call whose first argument is a bound name; no read of a bound name other than as the object of an attribute read or as the right side of a plain `y = x`, so the module is never passed on, put in a container or bound by `:=`; and every attribute read through a name bound to `pipeline_config`, and every name a `from pipeline_config import` takes, is a function, a class or a top-level assignment target of the pinned `pipeline_config.py` (pin 8), found by an `ast` parse of that file, never a name it imports (`ledger`, `os`, `sys`). The bound names are `pipeline_config` as `import pipeline_config [as x]` binds it, `sys` as `import sys [as x]` or `from … import sys [as x]` binds it, and every name a plain `y = x` of a bound name binds. At run time, in every mode, from an S copied without any `__pycache__` folder, checked writable, and from which the test process imports nothing: no `__pycache__` folder and no `.pyc` file exists anywhere under S or T after the run, which holds only when `sys.dont_write_bytecode` was set before `pipeline_config` was imported. S holds no `__pycache__` folder right before each run (asserted; a setup that leaves one FAILS the test). From S_probe, a second copy of S inside T whose `pipeline_config.py` begins with a block that writes to the second temp folder (i) the realpath of `sys.path[0]`, (ii) `sys.dont_write_bytecode`, (iii) the realpath of its own `__file__` and (iv) the plugin modules other than `pipeline_config` already in `sys.modules`, and registers an `atexit` hook that writes the plugin modules in `sys.modules` at exit (the eight pins are asserted on S, never on S_probe): a write run over a ledger and config with one runner (so `evaluate_runner` is called, C-DASH-29) leaves both records, and in every run that leaves an import record, (i) equals realpath(S_probe), (ii) is true, (iii) is S_probe's `pipeline_config.py`, (iv) is empty, and the exit record exists and is a subset of `{pipeline_config, ledger}`. Every plugin module S_probe holds other than `pipeline_config` and `ledger` begins, right after its docstring and any `from __future__` import, with a sentinel whose code leaves the file `ran-<stem>` in the second temp folder; after every run that folder holds no such file, so a module whose code ran stays found even when the script drops it from `sys.modules` before the exit record is written. The plugin modules are the stems of the `*.py` files under the plugin's `skills/*/scripts/` folders, other than `dashboard` and the `test_` files.

**Formal.** `∀ n ∈ imports(ast(D)): level(n) = 0 ∧ top(n) ∈ (stdlib ∖ BANNED_MODULES) ∪ {pipeline_config}`; `BANNED ∩ bare_names(ast(D)) = ∅`; `DUNDER ∩ attr_names(ast(D)) = ∅`; `SYS_STATE ∩ attrs_via(sys*, D) = ∅`; `∀ r ∈ loads(bound, D): r = obj(attribute) ∨ r = value(plain y = x)`; `∀ x ∈ attrs_via(pipeline_config, D): x ∈ defs(ast(pipeline_config.py))`; `after every run: find(S ∪ T, "__pycache__" ∨ "*.pyc") = ∅ ∧ ran = ∅`; `import_record ⇒ (rp(path[0]), flag, rp(file), loaded) = (rp(S_probe), true, S_probe/pipeline_config.py, ∅) ∧ exit_record ⊆ {pipeline_config, ledger}`; `write(runner ledger) ⇒ import_record ∧ exit_record`.

**Scope.** `dashboard.py` of the plugin under test; the run checks cover write, `--check`, `--lint`, `--emit-stripped` and one usage refusal, each from a fresh S and from S_probe; the setup's `ledger.py` CLI runs run as scripts, which write no bytecode for themselves. The write run with a runner must leave both records, and any run that leaves an import record with no exit record (it ended through `os._exit` or a signal) FAILS. C-DASH-22 holds the network, process and clock bans; this claim adds none. The source predicate reads names: a route that finds a module at run time by a computed string or by walking live objects (`getattr(x, s)` over an object no bound name names, `globals()[s]`, frames, `gc`) stays outside it. Such a route that runs another plugin module of S_probe leaves that module's sentinel file; one that reaches `ledger`, whose code `pipeline_config` runs anyway, stays outside this claim, since R-DASH-17's pass line is a parse of the import statements. The sentinels mark the modules of S_probe (the pipeline skill's folder) only; a module of another skill's folder shows in the exit record alone.

**Evidence.** E3 (the source parsed; S and T listed after each run; the probe records re-read from the second temp folder).

**Violation.** A third-party or plugin import, a relative or star import, a dynamic import (a banned name or module, `builtins` and `__builtins__` among them) or a read of the import state of `sys` (directly, through `x.sys`, an alias, `getattr`, `vars` or `__dict__`); a dunder walk (`__globals__`, `__spec__`, `__loader__`, `__subclasses__`, `__self__`); `pipeline_config` or `sys` passed on as a value; a `pipeline_config` attribute, read through the name or an alias of it, that is a module it imports; any `__pycache__` folder or `.pyc` file after a run; a probe record with another `sys.path[0]`, a false flag, another `pipeline_config.py`, or another plugin module loaded; a sentinel file after a run.

**Check.** `test_build_dashboard_block.py::test_c_dash_47_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-47.block.json`)** stored sources, probe records, sentinel lists and listings the verdict function must FAIL:
a. `import gate_phase`.
b. `from . import pipeline_config`.
c. `import importlib` with `importlib.import_module("ledger")`.
d. `__import__("ledger")`.
e. `pipeline_config.ledger.Ledger(repo)`.
f. `getattr(pipeline_config, "ledger")`.
g. `sys.modules["ledger"]`.
h. `from pipeline_config import *`.
i. `import yaml`.
j. a probe record with `sys.dont_write_bytecode` false.
k. a probe record whose `sys.path[0]` is a standard-library path, because the script's folder was added with `sys.path.append`.
l. an exit record listing `gate_phase`.
m. a post-run listing holding `__pycache__/pipeline_config.<tag>.pyc` under S.
n. `import builtins` with `builtins.__import__("gate_phase")`.
o. `pipeline_config.read_ledger.__globals__["ledger"].Ledger(repo)`.
p. `getattr(sys, "modules")["ledger"]`.
q. `pc = pipeline_config` and then `pc.ledger.Ledger(repo)`.
r. a clean probe and exit record with the sentinel list `["gate_phase"]`: it ran, then left `sys.modules`.
s. `mods = [pipeline_config]` and then `mods[0].ledger.Ledger(repo)`.
B_o: five seeded `dashboard.py` variants must fail through the real CLI and S_probe: one that imports `pipeline_config` before setting `sys.dont_write_bytecode` (a `.pyc` appears, case m), one that reaches its folder with `sys.path.append` (case k), one that adds `import gate_phase` (cases a, l and r), one that calls `importlib.import_module("gate_phase")` (cases c, l and r), and one that loads `gate_phase` through `getattr(globals()["__builtins__"], "__import__")` and pops it from `sys.modules` (case r: the source predicate and the exit record both stay clean).

**Tautology.** T5 read-own-write: the flag is proven by the absent bytecode and by the probe, never by finding the assignment in `dashboard.py`'s source. T7 wrong instance: the probe records which `pipeline_config.py` was imported, so a module found elsewhere on the path fails. T13 scope from sink: the plugin module list is read from the checkout's folders, never from `dashboard.py`. T9 claimant evidence: the exit record reads `sys.modules`, which `dashboard.py` controls, so a module it loads and drops reads clean there; the sentinel files come from the other module's own code as it runs, never from state the script keeps.

#### C-DASH-48 · A bad `build_page` throws the one message before any call; a good one reaches every command as one quoted word
Covers: R-DASH-18

**Predicate.** Let M be the text `pipeline: build_page must be a repo-relative path inside the repo, not under .truth, and not the spec, a design doc or the report file`, and c(x) the workflow's collapse: x split on `/`, empty and `.` segments dropped, each `..` removing the segment kept before it (none at the root), the rest joined behind a leading `/`. When `'build_page' in A`, its value v is bad when any of these holds, with q = c(A.repo + `/` + v):
1. **Type and blank.** v is not a string, is empty after JS `trim()`, or starts with `/`.
2. **Inside the repo.** q does not start with c(A.repo) + `/`.
3. **Not under `.truth`.** q equals c(A.repo) + `/.truth` or starts with c(A.repo) + `/.truth/`.
4. **Not a named file.** q equals c of A.spec, of any A.design entry, or of REPORT (`<A.repo>/docs/inspections/<A.slug>-spec-inspection.md`), an absolute entry taken as it is and a relative one joined to A.repo.

With every other arg valid, a bad v makes the run throw exactly M with zero `agent`, zero `phase` and zero `log` calls, whatever `dashboard` is, so with `dashboard` false the throw comes before the formula probe. Any other v throws no M and the run reaches its first `agent` call; then, in every recorded `gate:build-page`, `gate:dashboard-lint:strip` and `gate:dashboard-lint` prompt, the last line holds ` --page ` + sh(v) (0.12), the argv probe (0.12) gives, right after the word `--page`, one argument equal to v byte for byte, and the probe leaves T's listing as it was.

**Formal.** `q = c(A.repo + "/" + v)`; `bad(v) ⇔ ¬str(v) ∨ trim(v) = "" ∨ v[0] = "/" ∨ ¬prefix(c(A.repo) + "/", q) ∨ q = c(A.repo) + "/.truth" ∨ prefix(c(A.repo) + "/.truth/", q) ∨ q ∈ {c(abs(A.spec)), c(REPORT)} ∪ {c(abs(d)) | d ∈ A.design}`; `valid_others(A) ∧ bad(v) ⇒ thrown = M ∧ #agent = #phase = #log = 0`; `valid_others(A) ∧ ¬bad(v) ⇒ thrown ≠ M ∧ #agent ≥ 1 ∧ ∀ x ∈ calls(gate:build-page, gate:dashboard-lint:strip, gate:dashboard-lint): (" --page " + sh(v)) ⊑ last_line(x) ∧ argv(x)[idx(--page) + 1] = v ∧ listing_after(T) = listing_before(T)`.

**Scope.** Refused, each with `dashboard` absent, true and false and with `truth` absent and present: `5`, `null`, `true`, `{}`, `[]` and `undefined` (JS literals in the harness's args, since JSON cannot carry `undefined`); `''`, `'   '`, `'/abs/p.html'`, `'../p.html'`, `'a/../../p.html'`; `'.'`, `'./'`, `'docs/..'`; `'.truth'`, `'.truth/'`, `'.truth/p.html'`, `'docs/../.truth/p.html'`; the spec's path, each design entry's path (the first and the second) and the report path `docs/inspections/<A.slug>-spec-inspection.md`; the respelling `docs/./specs/../specs/acme-spec.md` of the spec path, also with spec and design given absolute; and `'../acme2/p.html'` (R is T/acme, 0.2). Accepted, each with `dashboard` true and false, in an all-pass scenario that records a refresh, a strip and a lint call: `'docs/design/p.html'`, `'.truthy/p.html'`, `'docs/.truth/p.html'`, `'docs/my page.html'`, `"docs/it's.html"` and `'docs/$(touch pwned).html'`. With A.repo given with a trailing `/`: `'docs/design/p.html'` accepted and `'.truth/p.html'` refused. The refused list also runs with a valid `infra` (`{tier: 'A'}`) and a valid `codebase` (`{handoff_path: 'docs/handoff.md', tier: 'A'}`) present, each alone and both: the run still throws M with zero `agent`, `phase` and `log` calls, so no `infra-proof:` or `codebase:` call comes before the throw. The accepted list also runs with each of those valid args present: every `gate:build-page`, `gate:dashboard-lint:strip` and `gate:dashboard-lint` prompt holds ` --page ` + sh(v) as before, and the argv probe's words for an `infra-proof:` or `codebase:` prompt hold no `--page` and no word equal to v. Out of scope (§3): a value holding a line break or NUL, A.repo `/`, and the throw order when another arg (`infra` and `codebase` included) is bad too.

**Evidence.** E2 (the recorded calls and the argv words) and E3 for the canary (T listed before and after each probe).

**Violation.** A bad value that does not throw M, throws another message, or throws after any `agent`, `phase` or `log` call; a good value that throws; a word after `--page` other than v; a last line without ` --page ` + sh(v); a probe that changes T's listing.

**Check.** `test_build_dashboard_workflow.py::test_c_dash_48_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-48.workflow.json`)** stored recordings and argv records the verdict function must FAIL:
a. `build_page: 5` with `dashboard` false, throwing M after one `gate:formula-probe` call.
b. `'docs/../.truth/p.html'` accepted.
c. `'.truthy/p.html'` refused.
d. `'   '` accepted.
e. `null` run as if the arg were absent.
f. the report path accepted.
g. `build_page: 5` throwing `pipeline: build_page must be a string`.
h. `'/abs/p.html'` throwing M after one `phase('Spec')` call.
i. `'docs/my page.html'` reaching the stub `python3` as the two words `docs/my` and `page.html`.
j. `5` turned into `'5'` and accepted.
k. `'../acme2/p.html'` accepted.
l. the `$(touch pwned)` value reaching the stub as `docs/.html`, with `pwned` in T's listing after the probe.
m. `5` refused with M after one `infra-proof:probe` call, with `infra` present.
n. the `--page` word and v copied into a `codebase:probe` prompt.
B_o: six seeded workflow variants must fail: one that checks `build_page` after the formula probe (case a), one that, with `infra` present, checks it after the infra probe, so an `infra-proof:probe` call precedes the throw (case m), one that tests the typed value with a raw `startsWith('.truth')` (cases b and c), one that puts the value into the commands unquoted (cases i and l), one whose inside test leaves out the trailing `/` (case k), and one whose named-file test reads only the first design entry (the second design entry's path, relative and absolute, accepted).

**Tautology.** T13 scope from sink: the refused and accepted lists come from R-DASH-18's predicate and Pass/fail line, never from what the build refuses. T10 same-source oracle: each verdict is a literal in the test, never computed with the workflow's `collapse`. T2 vacuous: every accepted value must record at least one refresh, one strip and one lint command, or the case FAILS, so a run that builds no command cannot pass the quoting checks.

#### C-DASH-49 · The refresh runs after each phase that recorded a row and once at every return, and a bad refresh changes nothing but one log line
Covers: R-DASH-19

**Predicate.** For every run with `build_page` = v that returns (a run that throws makes no refresh claim, §3), with K as in 0.11:
1. **Options, prompt and words.** Every `gate:build-page` call's options deep-equal the same run's `gate:spec` options with `label` replaced by `gate:build-page`, `phase` by `build-page` and `schema` by the refresh schema: `type` `object`, `properties` with exactly the keys `process_exit`, `ok`, `out` and `changed`, and `required` `["process_exit"]`. Its prompt is RELAY + `\n\n` + its command, where RELAY is the same run's `gate:spec` prompt cut before its last `\n\n`, and the argv probe gives exactly `[-I, S/dashboard.py, --repo, R, --page, v]`, so no `--slug`.
2. **After each row.** For each phases entry counted by K, the first `agent` call after the call whose answer that entry records is a `gate:build-page` call.
3. **At every return.** The run's last `agent` call is a `gate:build-page` call.
4. **Count.** The run makes exactly K + 1 `gate:build-page` calls. A call of the workflow's `done` or `stop` that no return of the run follows makes no refresh. Two such calls exist in the pre-build text: the `done(null)` that the tail builds and passes on before the infra and codebase phases run (with `infra` or `codebase` present), and the infra phase's own `done(null)` after a skipped answer or a local runner, which hands the run on to the codebase phase (with both present). The count is K + 1 whatever the args.
5. **Bad refreshes.** A refresh answer is good when it is an object whose `process_exit` is the number 0, `ok` is true, `out` is a string and `changed` is a bool; a good refresh adds no `log` call. Any other answer (a non-zero `process_exit`, `ok` false, a key missing or of another type, `null`, a string, or a call that throws) adds exactly one `log` call, after that refresh and before the next `agent` call, with the text `build_page: exit <n> after <p>`: n is the decimal `process_exit` when it is an integer, and `unknown` when the answer is no object, has no `process_exit`, or the call threw (any other `process_exit` is out of scope, §3); p is the `phase` of the phases entry the refresh followed, or `run end` for the refresh of item 3 (for the entry of the infra-proof phase, whose entry `phase` and ledger stage names differ, p is left open: item 9, §4 question 6). The run's recording (0.13) equals the same scenario's recording with every refresh answered good, plus exactly those `log` calls, and the returned object equals that run's as JSON text with key order kept.
6. **End to end.** With the ledger-backed driver (0.13), the starter copy at v, a repo where `--lint` exits 0 (asserted first, with at least one design doc), rows with real inputs, a spec-inspection row with checker `inspection` and a model, and no infra row, no element and neither `infra` nor `codebase` among the args: a run whose `review` gate fails returns `stopped_at` `review`, and the block on disk (read_block, 0.4) shows, for A.slug, spec, spec-inspection, dashboard-lint, dashboard-match, claim and test green, review red, and handoff and every other phase grey. The same scenario on a fresh copy of R, with every `gate:build-page` call answered `{process_exit: 1}`, returns the same `stopped_at` and `phases`, and its `log` calls are the first run's plus one `build_page: exit 1 after <p>` per refresh.
7. **Counts.** With `dashboard` false and every phase resumed (the strip good and the lint gate a skip), over a ledger that holds rows of A.slug and with the starter copy at v: exactly one `gate:build-page` call, which, answered by the live relay stub, leaves a block on disk that lists A.slug. With `dashboard` true and every phase but dashboard-match resumed: exactly two. The same two counts hold with `infra` and `codebase` present, every one of their phases resumed (a skipped infra answer, and a codebase probe that hits with `proof_ok` and `commit_ok` true and `build_branch` absent), so no row of theirs is written; with `build_branch` set the codebase drive always runs, and when its answer carries a numeric `row_id` the counts become two and three.
8. **Absent.** With `build_page` absent, no `gate:build-page` call.
9. **Infra and codebase entries.** With `infra` or `codebase` present, an entry those phases push counts toward K only when its `row_id` is a number (0.11); an entry with a null `row_id` earns no refresh of its own, and the end refresh of item 3 still follows it. That covers the infra entry of a local runner (log line `infra-proof: runner: local, proofs: none; no row written`), a skipped or resume-only answer of either phase, a void infra answer (`error` `no_driver_answer`, `proofs` null) and a codebase stop (`no_driver_answer`, or `adopt_failed: <token>`). A drive answer with a numeric `row_id` and a failed status still counts (a row written, pass or fail), and a run it stops ends with the end refresh as item 3 says. The refresh adds no entry to `phases` for either phase and no new key to an entry; a bad refresh after such an entry writes exactly one log line `build_page: exit <n> after <p>` as item 5 says, with p the entry's `phase` (`codebase`) for the codebase entry; for the infra entry the spec's "stage name" has two readings (the entry's `phase` `infra-proof`, or a ledger stage `infra:<runner>`), so p is claimed there only as a non-empty string after `after `, and §4 question 6 holds the open choice.

**Formal.** `opts(bp) = opts(gate:spec) ⊕ {label: "gate:build-page", phase: "build-page", schema: Σ_bp}` with `Σ_bp.type = "object" ∧ keys(Σ_bp.properties) = {process_exit, ok, out, changed} ∧ Σ_bp.required = ["process_exit"]`; `prompt(bp) = RELAY + "\n\n" + cmd(bp) ∧ argv(bp) = [-I, S/dashboard.py, --repo, R, --page, v]`; `∀ e ∈ phases, num(e.row_id): next_agent(answer_call(e)) = bp`; `last_agent = bp`; `#bp = K + 1`; `good(a) ⇔ obj(a) ∧ a.process_exit = 0 ∧ a.ok = true ∧ str(a.out) ∧ bool(a.changed)`; `¬good(a) ⇒ exactly one log "build_page: exit " + n(a) + " after " + p` between that bp and the next agent call; `good(a) ⇒ no log there`; `rec = rec_good + logs ∧ json(ret) = json(ret_good)`; `build_page ∉ A ⇒ #bp = 0`.

**Scope.** Stub scenarios (0.13): all pass (K = 4 without truth, 8 with); all resumed (K = 0 with `dashboard` false, 1 with `dashboard` true); stops at spec (fail, void); at spec-inspection (exit 2, no verdict, a void second answer, inspector fail); at dashboard-lint (strip failed, a void gate, lint fail); at dashboard-match (fail, void); and with truth: a void probe, plan failed, adopt failed, a child throw, and a fail at each of claim, test, review and handoff. With `infra` and `codebase` (each alone and both; with and without truth; `dashboard` true and false), the infra phase and the codebase phase each answer by the stub in the shapes the pre-build text accepts: an all-pass drive with a numeric `row_id` (K = 5 with one of them and 6 with both, without truth; 9 and 10 with truth); a skipped or resume-only infra answer (null `row_id`); a local-runner infra answer (`kind` `local`, no row, the log line of 0.11); a failed infra drive (exit 1 with a numeric `row_id`); a void infra probe and a void infra drive (stage or mode off); a codebase probe that hits (no row), one that misses and drives, one that stops at exit 2, an adopt that fails (`adopt_failed`) and a void codebase drive. Each such run counts K from its returned `phases` as item 9 says. Each bad kind runs at the first refresh and at the end refresh of the all-pass scenario: exit 1, exit 2, `ok` false, `out` missing, `changed` `"yes"`, `null`, `"ok"` and a throwing call; the all-pass scenario with `infra` and `codebase` both present also takes the bad kinds at the refresh that follows the `infra-proof` entry and the one that follows the `codebase` entry. Floor: at least 28 scenarios, reaching K = 0, 1, 8 and 10, and every infra and codebase shape above at least once. Answering every refresh `{process_exit: 1}` is this claim's reading of R-DASH-19's "a `dashboard.py` stub that always exits 1", for the refresh only (§2). The order of a `phase()` call against a refresh is not claimed (§3).

**Evidence.** E3 (the block read back from disk in items 6 and 7) and E2 (the recorded calls, argv words and returned objects).

**Violation.** A missing, extra or misplaced refresh; other options, another schema, another prompt or other words; a `--slug`; a bad refresh with no log line, two log lines or another text, or any change to the returned object; a log line after a good refresh; another color in the block of item 6.

**Check.** `test_build_dashboard_workflow.py::test_c_dash_49_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-49.workflow.json`)** stored recordings and blocks the verdict function must FAIL:
a. no refresh after a `gate:spec` answer with a numeric `row_id`.
b. a run stopped at spec-inspection whose last `agent` call is `gate:spec-inspection`.
c. a refresh after a resumed spec, so K + 2 refreshes.
d. `RELAY_SCHEMA` as the refresh schema.
e. a refresh command holding `--slug acme`.
f. a refresh answered `{process_exit: 1}` with no log line.
g. two log lines for one bad refresh.
h. the log line `build_page: exit 1 after Spec`.
i. a `build-page` entry in `phases`.
j. `stopped_at` `build-page`.
k. a throwing refresh call propagated as the run's throw.
l. the end refresh logged as `after review` in place of `after run end`.
m. a log line after a good refresh.
n. `changed` `"yes"` with no log line.
o. `dashboard` false, every phase resumed, zero refreshes.
p. dashboard-lint grey in the block of the review-fail run.
q. an all-pass run with `infra` and `codebase` both present and K + 2 refreshes, one of them made inside the tail's `done(null)` before the infra phase ran.
r. a run with a numeric infra drive `row_id` and no refresh before the codebase phase's first call.
s. a local-runner infra entry (null `row_id`) followed by a refresh of its own, so K + 2 refreshes.
t. a run that stops at the failed infra drive (exit 1, numeric `row_id`) whose last `agent` call is `infra-proof:drive`.
u. two log lines for one bad refresh that followed the `infra-proof` entry, and the log line `build_page: exit 1 after ` with nothing after it.
v. a void infra answer (`no_driver_answer`) run that makes no end refresh.
w. a codebase `adopt_failed` stop with two end refreshes.
B_o: seven seeded workflow variants must fail: one that refreshes only after passing rows (a failed spec row gets no refresh, case a's kind), one that refreshes in `done` but not in `stop` (case b), one that refreshes after every phase (case c), one whose good test reads `process_exit` only (case n), one with no `try` around the refresh (case k), one that refreshes inside every call of `done`, so that the early `done(null)` calls of the pre-build text refresh at no return (cases q and s), and one that refreshes after `keep` only, so the infra and codebase entries, which the pre-build text pushes to `phases` directly, get none (case r).

**Tautology.** T9 claimant evidence: K is counted from the returned `phases` and the page is read back from disk, never taken from the refresh's `changed` or `ok`. T10 same-source oracle: RELAY is cut from the run's own `gate:spec` prompt, which C-DASH-50 holds to WF₀'s bytes with the arg set and C-DASH-51 without it. T2 vacuous: the floor of 28 scenarios and K = 0, 1, 8 and 10 each reached.

#### C-DASH-50 · The `Dashboard lint` phase runs between spec-inspection and dashboard-match: the strip first, then the gate on the copy and the design docs
Covers: R-DASH-20

**Predicate.** For every run with `build_page` = v:
1. **Placement.** `phase('Dashboard lint')` is called exactly when WF₀, run on the same args without `build_page` and given the same answers, calls `phase('Dashboard match')`, whatever `dashboard` is. It comes after every `gate:spec-inspection:resume`, `inspect:spec` and `gate:spec-inspection` call and before the first `gate:dashboard-lint:strip` call, and that strip call comes before every `gate:dashboard-match` call and before `phase('Dashboard match')`. `meta.phases[2]`, read as in C-DASH-51, has exactly the keys `title` and `detail`, `title` `Dashboard lint` and `detail` a non-empty string.
2. **Step 1, the strip.** Leaving out `gate:build-page` calls, the first `agent` call after `phase('Dashboard lint')` is the run's one `gate:dashboard-lint:strip` call, whose options are the same run's `gate:spec` options with `label` `gate:dashboard-lint:strip`, `phase` `dashboard-lint:strip` and `schema` the strip schema (`type` `object`, `properties` with exactly the keys `process_exit`, `ok` and `out`, `required` `["process_exit"]`); its prompt is RELAY + `\n\n` + its command (RELAY as in C-DASH-49), and the argv probe gives exactly `[-I, S/dashboard.py, --repo, R, --page, v, --emit-stripped]`. The answer is good when `process_exit` is the number 0, `ok` is true and `out` is exactly `.truth/dashboard-lint/page-stripped.html`. On any other answer the run returns `stopped_at` `dashboard-lint`, its last `phases` entry deep-equals `{phase: "dashboard-lint", row_id: null, status: null, skipped: false, error: "strip_failed"}`, and it makes no later `agent` call but the end refresh (C-DASH-49).
3. **Step 2, the gate.** After a good strip, the next `agent` call is the run's one `gate:dashboard-lint` call, whose options are the same run's `gate:spec` options with `label` `gate:dashboard-lint` and `phase` `dashboard-lint` (so its schema stays `RELAY_SCHEMA`) and whose prompt is RELAY + `\n\n` + its command. The command holds the fragment `$(for f in docs/design/*.md; do [ -f "$f" ] && printf '%s ' "--input $f"; done)` exactly once and no `--force`. With A.design naming one file outside `docs/design/`, the argv probe run in an R holding `docs/design/a.md`, `docs/design/b.md`, a folder `docs/design/c.md`, `docs/design/sub/d.md` and `docs/design/e.txt` gives exactly `[-I, S/gate_phase.py, --repo, R, --slug, <A.slug>, --stage, dashboard-lint, --input, .truth/dashboard-lint/page-stripped.html, --input, docs/design/a.md, --input, docs/design/b.md, --, python3, -I, S/dashboard.py, --repo, R, --page, v, --lint]`, and in an R with no design doc the same list without the two design pairs; so no `design` entry is added as an input. An answer that `isVoid` finds void for stage `dashboard-lint` and mode `checker` returns `stopped_at` `dashboard-lint` with a last entry whose `error` is `no_driver_answer`; any other answer is kept as the `dashboard-lint` entry; an `exit` other than 0 returns `stopped_at` `dashboard-lint` with no `gate:dashboard-match` call, and an `exit` of 0 is followed by `phase('Dashboard match')`.
4. **The Spec box keeps its words.** The `gate:spec`, `gate:spec-inspection:resume`, `inspect:spec` and `gate:spec-inspection` prompts and options equal those WF₀ records on the same args and answers, byte for byte, and no word that the argv probe gives for those `gate:` prompts equals v.
5. **Live.** With the ledger-backed driver (0.13), the real scripts from S, the starter copy at v and a fresh R per case in which `--lint` over that copy exits 0 (asserted first): (a) a copy with one shape added that names an element id no design doc holds (C-DASH-40) stops the run at dashboard-lint, and the ledger holds a failed dashboard-lint row and no dashboard-match row; (b) a first run with no copy on disk writes a dashboard-lint row whose checker is `dashboard.py`; (c) a second run with nothing changed answers `skipped` true for dashboard-lint and makes no checker call; (d) a byte changed outside the data region gives a new row on the next run; (e) after a refresh that changes only the data block, the next run skips; (f) a new `docs/design/*.md` that no `design` entry names, holding no element heading, gives a new row on the next run; (g) a page with its markers removed stops the run with `strip_failed` and adds no dashboard-lint row. "No checker call" is read from a `python3` wrapper first on `PATH` that logs each call's arguments and then runs the real interpreter: the log holds no call whose first two arguments are `-I` and `S/dashboard.py` and that holds `--lint` (the outer `gate_phase.py` call holds `--lint` too).
6. **With `infra` and `codebase`.** The phases that the pre-build text runs after dashboard-match (truth, infra proof, codebase) change neither place nor words. After a run stops at `dashboard-lint` (a bad strip, a void gate or an `exit` other than 0), the run makes no `infra-proof:` or `codebase:` call and no truth call, only the end refresh of C-DASH-49, as WF₀'s rule that a failed phase ends the run already gives. After a pass, `phase('Dashboard lint')` still comes before `phase('Dashboard match')`, and every `infra-proof:` and `codebase:` call comes after `phase('Dashboard match')` and after every `gate:dashboard-match` call (with `dashboard` false there is none), in the order of WF₀ on the same answers.

**Formal.** `called(phase("Dashboard lint")) ⇔ called_WF₀(phase("Dashboard match"))`; `spec-inspection calls < phase("Dashboard lint") < strip < {gate:dashboard-match calls, phase("Dashboard match")}`; `meta.phases[2] = {title: "Dashboard lint", detail: d} ∧ d ≠ ""`; `first_agent_after(phase("Dashboard lint")) ∖ bp = strip ∧ #strip = 1`; `opts(strip) = opts(gate:spec) ⊕ {label: "gate:dashboard-lint:strip", phase: "dashboard-lint:strip", schema: Σ_strip}`; `argv(strip) = [-I, S/dashboard.py, --repo, R, --page, v, --emit-stripped]`; `¬good(strip) ⇒ stopped_at = "dashboard-lint" ∧ last(phases) = E_strip ∧ later agent calls = [end refresh]`; `good(strip) ⇒ next_agent(strip) = lint ∧ #lint = 1`; `opts(lint) = opts(gate:spec) ⊕ {label: "gate:dashboard-lint", phase: "dashboard-lint"}`; `argv(lint) = L(docs(R))`; `isVoid(r, "dashboard-lint", "checker") ⇒ error = "no_driver_answer"`; `r.exit ≠ 0 ⇒ stopped_at = "dashboard-lint" ∧ #gate:dashboard-match = 0`; `r.exit = 0 ⇒ phase("Dashboard match") after lint`; `spec-box prompts and options = WF₀'s`; the live rows, skips and wrapper-log calls as listed in item 5; `stopped_at = "dashboard-lint" ⇒ #{infra-proof:*, codebase:*, truth calls} = 0 ∧ later agent calls = [end refresh]`; `∀ x ∈ {infra-proof:*, codebase:*}: x after phase("Dashboard match") ∧ x after every gate:dashboard-match call`, each in WF₀'s order.

**Scope.** `dashboard` absent, true and false; `truth` absent and present; `infra` and `codebase` each absent and present (valid, as C-DASH-48 words it; the stub answers their calls as C-DASH-49 lists), at least one run per placement case with both; the scenarios all pass, spec fail, and each spec-inspection stop; the strip good and bad (exit 1, `ok` false, `out` `.truth/dashboard-lint/other.html`, `out` missing, `null`); the gate pass, skip, exit 1, exit 2 and void (another stage, another mode, another slug, `exit` ≠ `process_exit`); the two argv repos; the seven live cases. Out of scope (§3): design-doc names with spaces, glob characters or a leading dot, and symlinked docs; a strip relay that throws; an I/O error after the run made `.truth/dashboard-lint/`; the order of a refresh against a `phase()` call.

**Evidence.** E3 (ledger rows, the copy and the wrapper log, read from disk) and E2 (the recorded calls and argv words).

**Violation.** The phase missing, extra or misplaced; other options, prompt or words; a bad strip that does not stop with `strip_failed`, or any gate call after it; `--force`; a `design` entry as an input, or a design doc missing or out of order; a lint fail that reaches dashboard-match, or a lint pass that does not; a truth, `infra-proof:` or `codebase:` call after a lint stop; Spec-box prompts that differ from WF₀'s or hold v; live rows, skips or checker calls other than those listed.

**Check.** `test_build_dashboard_workflow.py::test_c_dash_50_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-50.workflow.json`)** stored recordings, argv records, ledger rows and wrapper logs the verdict function must FAIL:
a. `phase('Dashboard lint')` after `phase('Dashboard match')`.
b. a `dashboard` false run with no lint phase.
c. a strip argv holding `--slug acme`.
d. an answer with `out` `.truth/dashboard-lint/other.html` taken as a good strip.
e. a strip failure recorded with `error` `no_driver_answer`.
f. a `gate:dashboard-lint` call after a strip failure.
g. a lint command holding `--force`.
h. the `design` entries as `--input` words in place of the fragment.
i. an argv holding `--input docs/design/c.md`.
j. `docs/design/b.md` before `docs/design/a.md`.
k. an answer with stage `dashboard-match` kept as the dashboard-lint entry.
l. exit 1 followed by a `gate:dashboard-match` call.
m. a dashboard-lint row whose checker is `gate_phase.py`.
n. a `gate:spec` prompt holding `--input docs/design/p.html`.
o. the meta entry at index 3.
p. an unchanged second run whose wrapper log holds a `dashboard.py` call with `--lint`.
q. a data-only refresh followed by a new dashboard-lint row.
r. a lint answer with `exit` 0 followed by a return with `stopped_at` `dashboard-lint`.
s. a lint failure followed by an `infra-proof:probe` call.
t. `phase('Dashboard lint')` called after a `codebase:probe` call.
B_o: seven seeded workflow variants must fail: one that runs the phase in the tail, after the truth, infra and codebase phases (cases a and t), one that runs the phase after dashboard-match (case a), one that runs it only when `dashboard` is true (case b), one that passes `--force` (cases g and p), one that adds the `design` entries as inputs (case h and live case f), one that passes the page in place of the copy as the input (case q), and one that judges the strip by its exit alone (case d).

**Tautology.** T13 scope from sink: the design docs are listed from the folder, never from the `design` arg. T5 read-own-write: rows and skips are read from the ledger and the wrapper log, never from the relay answers. T10 same-source oracle: the Spec-box prompts are compared with WF₀'s, whose bytes C-DASH-51 pins by hash.

#### C-DASH-51 · With `build_page` absent the workflow behaves byte for byte as before, and the eight scripts keep their bytes
Covers: R-DASH-21

**Predicate.** The WF₀ fixture (0.13) has sha256 `17822cee4b3899b6015ec706fb7321c00bcb2e548122ca53b139f84a871210ef` and 34781 bytes, or the test FAILS. These are the bytes of `git show truth-loop/v2:plugins/truth-loop/skills/pipeline/scripts/pipeline.workflow.js` (the hash: `git show … | shasum -a 256`; the size: `git cat-file -s truth-loop/v2:<that path>`), the file as it stands with the optional `infra` and `codebase` args and phases; the earlier file of 23486 bytes (sha256 `10febf10adf2b4d594583d3570a7de162371a4aa8a20c4cf0b53d218331e439a`) no longer counts as WF₀, and a fixture holding it FAILS. For every (scenario, args) pair of the sample below, with `build_page` absent, the checkout's `pipeline.workflow.js` and WF₀, each run under the stub runtime (0.13), give the same recording, compared as JSON text with key order kept: the `agent` prompts and options (schemas included), the `phase` titles, the `log` texts and the `workflow()` calls (the child's name and args) in call order, then the thrown message or the returned object. So no `gate:build-page` or `gate:dashboard-lint` label, no `phase('Dashboard lint')` and no `dashboard-lint` stage in any command appears, and the child truth loop's args gain no key; the ledger rows follow from the equal commands and the unchanged scripts (§2). The checkout's `meta`, read by evaluating each text's meta object literal (the text after `export const meta = `) in a fresh node `vm` context, never by importing the module, has exactly WF₀'s keys, the same `name` and `description`, and `phases` equal to WF₀'s six entries (Spec, Spec inspection, Dashboard match, Truth, Infra proof, Codebase) with exactly one entry inserted at index 2, so seven entries in all. The eight scripts `ledger.py`, `gate_phase.py`, `truth_gate.py`, `pipeline_config.py`, `spec_check.py`, `dashboard_match.py`, `pin_pull.py` and `agnostic_check.py` in the checkout's `skills/pipeline/scripts/` hash to pins 5 to 12.

**Formal.** `sha256(WF₀) = pin_WF₀ ∧ |WF₀| = 34781`; `∀ (s, a) ∈ sample, build_page ∉ a: json(rec(checkout, s, a)) = json(rec(WF₀, s, a))`; `keys(meta) = keys(meta₀) ∧ meta.name = meta₀.name ∧ meta.description = meta₀.description ∧ ∃ e: meta.phases = meta₀.phases[0:2] + [e] + meta₀.phases[2:]`; `∀ i ∈ 5..12: sha256(script_i) = pin_i`; `|{(s, a) ∈ sample: #agent ≥ 1}| ≥ 48`.

**Scope.** The sample crosses `truth` (absent; valid without its optional keys; valid with them) × `dashboard` (absent, true, false) × `force_inspection` (absent, false, true) × `inspector_model` (absent, an invented name) × `max_age_hours` (absent, 0, 12.5) × `infra` (absent; `{tier: 'A'}`; `{tier: 'B', config_path: 'ci/pipeline.toml'}`) × `codebase` (absent; `{handoff_path: 'docs/handoff.md', tier: 'A'}`; with `config_path`, `code_paths` and `build_branch` as well), the two present kinds paired so that their tiers and config paths agree, over the scenarios: all pass; all resumed; spec fail and void; spec-inspection exit 2, no verdict, a void second answer and inspector fail; dashboard-match fail and void; the formula-probe throw; with truth, a void probe, plan fail, adopt fail, a child throw, a review fail and a handoff pass; with `infra`, a skipped probe, a local-runner probe (`kind` `local`, no row), a failed drive (exit 1), a void probe and a void drive (the tier, stage or mode off); and with `codebase`, a probe that hits, a probe that misses and drives, a probe at exit 2, an adopt that fails (with `build_branch`) and a void drive. The crossing may be pairwise over `infra`, `codebase` and the older axes, never smaller than that. Floor: at least 48 pairs that make at least one `agent` call, at least 24 of them with `infra` or `codebase` present; every scenario at least once; and every `throw new Error(` site of WF₀ (lines 30, 31, 32, 33, 34, 35, 36, 42, 43, 45, 54 and 172) and every `badTruth(` site (lines 63, 64, 68, 71, 72, 73, 79, 80, 81 and 83), every `badInfra(` site (lines 98, 99, 100 and 101) and every `badCode(` site (lines 104, 105, 106, 107, 108, 109, 110, 112 and 115) reached by at least one args set, run on both texts. Each line number names the line in WF₀'s bytes; the three helper definitions (the `badTruth`, `badInfra` and `badCode` arrows, lines 60, 95 and 96) are no site. The sample is this claim's finite reading of "every combination of the existing args" (§2).

**Evidence.** E3 (the hashes of files read from disk) and E2 (the recordings).

**Violation.** Any difference between the two recordings of a pair, a `workflow()` call's name or args included; `meta` other than WF₀'s plus one entry at index 2; a script hash off its pin; WF₀'s bytes off the pinned hash or size.

**Check.** `test_build_dashboard_workflow.py::test_c_dash_51_*`.

**B_f (`fixtures/known-bad-build-dashboard/C-DASH-51.workflow.json`)** stored recording pairs, meta pairs, hash listings and samples the verdict function must FAIL:
a. a recording pair that differs by one trailing space in a prompt.
b. a recording with an added log `build_page: exit unknown after run end`.
c. `RELAY_SCHEMA` with `out` and `changed` added to its properties.
d. a returned object with its keys in another order.
e. the new meta entry at index 3.
f. two new meta entries.
g. a changed `description`.
h. WF₀ with one byte changed.
i. a hash listing where `gate_phase.py` differs from pin 6.
j. a sample of 47 pairs.
k. a recording holding a `gate:build-page` call.
l. a bad-arg message that differs.
m. a recording holding `phase('Dashboard lint')` with the arg absent.
n. a recording pair whose child truth loop's args gain `build_page: null` with the arg absent.
o. a WF₀ fixture of 23486 bytes (the file of the earlier line) beside the pinned hash of 34781.
p. a recording pair, with `infra` present and `build_page` absent, that differs by one `infra-proof:probe` call.
q. a recording pair, with `codebase` present and `build_page` absent, whose returned `phases` entry for `codebase` gains a key.
r. a recording, with both args present and `build_page` absent, that holds a `gate:build-page` call after the codebase entry.
s. a meta pair holding seven entries in which `Infra proof` and `Codebase` swap places.
t. a sample of 48 pairs of which 23 hold `infra` or `codebase`.
B_o: eight seeded variants must fail: one that adds a refresh at the end of the infra or codebase phase with the arg absent (case r), one that drops an `infra-proof:` call when `build_page` is absent (case p), one that adds a key to the `codebase` entry of `phases` when `build_page` is absent (case q), a workflow whose `RELAY_SCHEMA` gains keys (case c), one that calls `phase('Dashboard lint')` with the arg absent (case m), one whose `done()` builds its keys in another order (case d), one that gives the child truth loop a `build_page` key with the arg absent (case n), and a plugin copy whose `gate_phase.py` gains one comment byte (case i).

**Tautology.** T12 fixture echo: WF₀'s hash and size are literals in the test, so a fixture swapped for the built text fails. T7 wrong instance: the test reads the workflow from its path in the checkout, never a copy the build hands it. T2 vacuous: the floor of 48 pairs that make an agent call, 24 of them with `infra` or `codebase` present, and every throw, `badTruth`, `badInfra` and `badCode` site reached.

### 1.1 Coverage (requirement → claims, from the Covers lines)

Generated from the `Covers:` lines above: each requirement of the spec, then every claim whose Covers line names it. Every requirement R-DASH-01 to R-DASH-21 has at least one claim, and no claim covers an id the spec does not define.

- R-DASH-01: C-DASH-13, C-DASH-14, C-DASH-15, C-DASH-16, C-DASH-37, C-DASH-41
- R-DASH-02: C-DASH-15, C-DASH-17, C-DASH-18, C-DASH-34, C-DASH-42
- R-DASH-03: C-DASH-16, C-DASH-19, C-DASH-20, C-DASH-21, C-DASH-22, C-DASH-25
- R-DASH-04: C-DASH-23, C-DASH-24, C-DASH-25, C-DASH-39
- R-DASH-05: C-DASH-26, C-DASH-27
- R-DASH-06: C-DASH-28
- R-DASH-07: C-DASH-29, C-DASH-30, C-DASH-31
- R-DASH-08: C-DASH-32
- R-DASH-09: C-DASH-21, C-DASH-33
- R-DASH-10: C-DASH-21, C-DASH-22, C-DASH-23, C-DASH-27, C-DASH-33, C-DASH-34, C-DASH-35, C-DASH-36
- R-DASH-11: C-DASH-15, C-DASH-36, C-DASH-37, C-DASH-38
- R-DASH-12: C-DASH-39
- R-DASH-13: C-DASH-15, C-DASH-40, C-DASH-41
- R-DASH-14: C-DASH-15, C-DASH-16, C-DASH-42
- R-DASH-15: C-DASH-43, C-DASH-46
- R-DASH-16: C-DASH-43, C-DASH-44, C-DASH-45
- R-DASH-17: C-DASH-44, C-DASH-46, C-DASH-47
- R-DASH-18: C-DASH-48
- R-DASH-19: C-DASH-49
- R-DASH-20: C-DASH-50
- R-DASH-21: C-DASH-51

### 1.2 Required properties (property → claims)

- **Backward compatibility.** With `build_page` absent the workflow behaves byte for byte as before, and the eight scripts keep their bytes (C-DASH-51); `dashboard.py` needs nothing beyond the standard library and the existing `pipeline_config` (C-DASH-47).
- **Bad input.** Every usage refusal exits 2 and touches nothing (C-DASH-13, C-DASH-14, C-DASH-16); a bad ledger line is a replay fault that names its line (C-DASH-19, C-DASH-20); a broken page exits 2 under `--check` (C-DASH-37); a bad `build_page` throws before any call (C-DASH-48); a bad refresh answer changes nothing but one log line (C-DASH-49).
- **Idempotency.** A second write changes nothing and keeps the page's mode bits (C-DASH-18); one ledger and one tree give one page (C-DASH-36); `--check` exits 0 exactly when a write would change nothing (C-DASH-37); a second `--emit-stripped` changes nothing (C-DASH-42).
- **Merge-safety.** A write replaces only the data region between the one marker pair, so the author's markup stays (C-DASH-17); the page is replaced atomically (C-DASH-18); `--emit-stripped` adds one ignore line to `.truth/.gitignore` after its old bytes (C-DASH-42).
- **Audit trail.** The stdout JSON line agrees with the disk and with stderr (C-DASH-15); `--check` names the first difference on one stderr line (C-DASH-38); the lint verdict lands in the ledger as a `dashboard-lint` row whose stored inputs the chip re-reads (C-DASH-39, C-DASH-50); a bad refresh leaves exactly one log line (C-DASH-49).
- **Tenant isolation** (a slug is the tenant). One slug's rows never color another slug's chips, apart from the three cross-slug reads the spec names (C-DASH-21); the page resolves inside the repo and outside `.truth/` (C-DASH-14); the script reads only the ledger lines, the config and the files the rows name (C-DASH-22); the page loads nothing from outside itself (C-DASH-44, C-DASH-46).
- **Metric honesty** (0.9: an empty set reads grey, the page's color for no evidence, and never green). No row reads grey (C-DASH-23); a passing row with no parsed inputs reads amber `inputs not parsed` (C-DASH-24); rings and `combined` fold with worst(), grey included (C-DASH-32, C-DASH-33); a sign-off phase with no element reads grey (C-DASH-28); `--lint` with no design doc reports a fault, never a pass (C-DASH-41).

---

## 2. Loophole register (fake-green route → stopping claim)

| # | Fake-green route | Stopped by |
|---|---|---|
| 1 | The prefix `C-DASH` is shared: `dashboard-match-claims.md` already defines the numbers 01 to 12, so a test of one of those could read as a test here. | This doc defines 13 to 51 only; `claims_check.py` given both docs reports an id defined twice (`duplicate_ids`); each test's docstring starts with its exact id, so every test maps to one claim of one doc. |
| 2 | A file under `fixtures/known-bad/` becomes an input of the test, review and handoff gates (`truth_gate.py`), so a new fixture there would move those gates' inputs. | The fixtures of this doc live in a folder of their own (§5). |
| 3 | A superuser run cannot build the mode-000 and read-only cases, so they could pass by not running. | 0.14: a case the check cannot build FAILS, never skips. |
| 4 | Write mode is the oracle of `--check`, so a render bug both modes share stays hidden there. | C-DASH-37's Tautology names it; C-DASH-17 to C-DASH-35 hold the render to the test's own oracles (0.10). |
| 5 | A lexical scan stands in for the page script's run-time behavior (C-DASH-44). | Rule (a) of C-DASH-44 is stricter than the spec on purpose; the DOM double (0.13) offers no network member, so a network call the corpus reaches throws and FAILS (C-DASH-45); the owner's L3 look at the demo covers the rest (§4 question 4). |
| 6 | The DOM double is not a browser, so a page can pass in the double and break in a browser. | A member the double lacks throws and FAILS (C-DASH-45); the owner's L3 look at the demo (§4 question 4). |
| 7 | The owner's deny list is not in the tests, so a denied word could sit in the starter or in `dashboard.py`. | C-DASH-46 rule 6 proves with invented words that the scanner reads all three files; the agnostic check with the owner's deny list runs over the whole plugin before every commit. |
| 8 | A sign-off row carries no hash of the design's bytes, so an edited design keeps a green design-signoff. | Not closed by this doc: the page says so in its legend (C-DASH-43, sentence 2); C-DASH-28 reads sign-offs as stored; `ledger.py` stays pinned and unedited, so tying a sign-off to bytes belongs to the sign-off writer (§3). |
| 9 | A driver call refused with exit 2 writes no row, so its phase still shows an older row. | The legend says so (C-DASH-43, sentence 3); for dashboard-lint, C-DASH-50 stops the run on any exit other than 0, and C-DASH-39 hashes the live strip, so a changed picture reads amber `input changed .truth/dashboard-lint/page-stripped.html`. |
| 10 | The house harness `run_harness_r5` skips when `node` is absent, so a workflow test built on it could pass by not running. | 0.14: the new tests FAIL when `node` or the harness is missing. |
| 11 | R-DASH-21 names eight scripts; an edit to any other existing file but `pipeline.workflow.js` (a SKILL.md, say) is caught by no byte check here. | Not closed by a test: the other files are left to the review phase; pins 5 to 12 of this doc fix the eight named scripts, so an edit to one shows as source drift, and C-DASH-51 rechecks their sha256. |
| 12 | The types inside the new answer schemas are not claimed. | Not closed by this doc: only the property keys, `type` object and `required` are claimed; the good-refresh and good-strip cases hold the types the run acts on (C-DASH-49, C-DASH-50). |
| 13 | C-DASH-29 lets the `gate_rows` and `item_rows` given to `evaluate_runner` hold other slugs' rows at most once, where the spec says the replayed rows. | The pinned `pipeline_config.py` (pin 8) reads only the slug's gate rows and the items on them, which C-DASH-29 requires exactly once, so the verdict is the same; C-DASH-30 maps the verdict the function returns; a change to that function shows as source drift. |
| 14 | The spec lets an I/O error in step 2 or 3 of `--emit-stripped` "leave" the ignore line, which could excuse any ignore-file bytes. | C-DASH-42 bounds the ignore file to its old bytes (or its absence) or exactly the rule's bytes, and never a copy without the line. |
| 15 | Δ (0.2) leaves out a folder's mtime when a path directly inside it changed, which hides a temp file made and removed there. | A temp file left behind is itself in Δ, so C-DASH-16's allowed path sets show it. |
| 16 | "A `dashboard.py` stub that always exits 1" (R-DASH-19) could be read as stubbing the strip too, which would stop the run at dashboard-lint and hide the refresh lines. | C-DASH-49 reads the stub as answering every refresh `{process_exit: 1}`, the refresh only, so the pass line's same `stopped_at` and `phases` stay testable. |
| 17 | "Every combination of the existing args" (R-DASH-21) cannot be run in full. | C-DASH-51's floor: at least 48 pairs (24 with `infra` or `codebase` present), every scenario, and every `throw new Error(`, `badTruth(`, `badInfra(` and `badCode(` site of WF₀ (the file of truth-loop/v2) reached on both texts. |
| 18 | Options compared by deep equality (C-DASH-49, C-DASH-50) leave key order free. | With the arg absent, C-DASH-51 compares the recordings as JSON text with key order kept. |
| 19 | Ledger rows are compared only through the commands that write them. | C-DASH-51 with pins 5 to 12: equal commands over unchanged scripts write equal rows. |
| 20 | RELAY is read from the same run's `gate:spec` prompt, so a changed relay text would move both sides. | C-DASH-50 item 4 holds the Spec-box prompts to WF₀'s with the arg set; C-DASH-51 holds every prompt to WF₀'s with it absent. |

---

## 3. Out of scope

- The spelling `--flag=value` with a valid value (C-DASH-13; with a bad value it still exits 2).
- A `--page` that is itself a link to a regular file inside R and outside `.truth/` (C-DASH-14 fixes only the refused links and a `--repo` link).
- `--emit-stripped` I/O errors in step 2 other than `.truth/dashboard-lint` as a regular file (C-DASH-16, C-DASH-42).
- Stored inputs that repeat a path (C-DASH-24).
- An `at` that is not zero-padded (C-DASH-27).
- Tying a sign-off to the bytes of the design it signed: the sign-off writer's job, outside this spec (C-DASH-28, C-DASH-43).
- A local runner with a non-empty `proof` (C-DASH-31; `check_runner` refuses it).
- `--check` over an old region other than those write mode wrote from an earlier state of the same repo, plus the four C-DASH-38 names (C-DASH-38).
- A fence opened with backticks and closed with tildes, or the reverse (C-DASH-40).
- A shape attribute with no value, and a shape carrying `data-status` in the page file (C-DASH-45).
- The look in a real browser (C-DASH-45; §4 question 4).
- Rendered pages over ledger names holding `/` or `:` (C-DASH-46).
- A `build_page` holding a line break or NUL, A.repo `/`, and the throw order when `build_page` and another arg (`truth`, `infra` or `codebase` among them) are both bad (C-DASH-48).
- The ledger rows an infra or codebase drive writes, beyond the numeric `row_id` its answer reports (C-DASH-49 item 9).
- The refresh count of a run that throws (C-DASH-49).
- The log's `<n>` for a `process_exit` that is no integer (C-DASH-49).
- Whether a `phase()` call falls between a recorded answer and its refresh (C-DASH-49, C-DASH-50).
- Design-doc names with spaces, glob characters or a leading dot, and symlinked docs, in the lint command (C-DASH-50).
- A strip relay that throws, and an I/O error after the run made `.truth/dashboard-lint/` (C-DASH-50).

---

## 4. Open questions (≤ 5 by convention, six now; the default is what the claims assume)

| # | Question | Default assumed above |
|---|---|---|
| 1 | A passing row whose stored inputs are `[]`: green or amber? | Amber `inputs not parsed`; an empty set never reads as success (0.9, C-DASH-24). |
| 2 | Which formula gives the input hash? | `input_hash` of `ledger.py`: the pairs in `sorted(set(paths))` order, each `<path> <sha256>`, joined by `\n`, UTF-8 encoded, sha256 (0.10, C-DASH-24, C-DASH-39). |
| 3 | `--check` rule 1 when the two blocks' slug lists differ? | Compare only the slugs in both blocks; a slug in one block only falls to `slug list changed` (C-DASH-38). |
| 4 | The pass lines name a headless browser, but the tests run none: what stands in? | The DOM double (0.13, C-DASH-45) plus the owner's L3 look at the demo (C-DASH-44, C-DASH-45). |
| 5 | "Ascending" for the lists the spec leaves undefined? | Code point order, Python's `sorted` on `str` (0.7). |
| 6 | (Added with the `infra` and `codebase` phases; six rows, one over the usual cap, until the owner settles one.) The log line of a bad refresh names the "stage name" (R-DASH-19). For the infra-proof phase the entry's `phase` reads `infra-proof` while its ledger stage reads `infra:<runner>`: which one does `<p>` carry? | Not decided. C-DASH-49 claims only a non-empty string after `after ` for that entry; the codebase entry's `<p>` is its `phase`, `codebase`. |

---

## 5. Fixture convention and the claims map

- One `fixtures/known-bad-build-dashboard/<claim id>.json` per claim, shaped `{"claim": "C-DASH-NN", "cases": [{"name": "a_…", …}]}`, whose case letters match the claim's B_f list; plus `C-DASH-51.base-workflow.js`, the WF₀ text (0.13).
- A folder of its own, because `truth_gate.py` makes every file under `fixtures/known-bad/` an input of the test, review and handoff gates.
- `known_bad()` takes the first sorted file per id, and `.base-workflow.js` sorts before `.json`; that is enough for the existence check.
- No fixture, test or doc of the tree holds a literal absolute machine path: the plugin's machine-path scan reads every file, fixtures included, so a known-bad text that needs one (C-DASH-43 case i) stores it as fragments the test joins at load.
- The claims map is generated by `claims_check.py --map-out` once the tests exist, never written by hand; this commit adds no map.
