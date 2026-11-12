# Dashboard match — spec (build step 6, the 🟢 loop gate)

Design: `docs/design/dashboard-match-design.md` (E-DASH-01…06). Checked by
`skills/pipeline/scripts/spec_check.py --spec <this file> --design <that file>`. Builds two scripts in
`skills/pipeline/scripts/`: `dashboard_match.py` (the checker) and `pin_pull.py` (the pin writer).
Conventions mirror `spec_check.py`: standard library only, `python3 -I` from any directory, exactly
one JSON object on stdout past argument parsing, free text on stderr, exit 0 / 1 / 2, nothing written
by the checker, scope from the documents alone. Example ids below are invented (`R-ACME-01`,
`sessions_30d`); the plugin names no project, dashboard or tool vendor.

## Requirements

#### R-DASH-01 · Pull record format
Elements: E-DASH-01
A pull record is one UTF-8 JSON file holding exactly one object with: `"schema": "truth-dashboard-pull/1"`;
`"pulled_at"`: an ISO 8601 timestamp with a UTC offset (`2026-11-10T15:04:05Z` or `+00:00`);
`"sources"`: a non-empty list of objects, each with a non-empty `"name"` (what was read, in the
project's words), a non-empty `"tool"` (the read-only tool that answered) and `"read_only": true`;
`"values"`: an object whose keys match `^[a-z][a-z0-9_]*$` and whose values are finite JSON numbers
(no booleans, strings, null, NaN or infinity). Anything else is a finding (`PULL_INVALID`,
`SOURCES_UNNAMED`, `PULL_NOT_READONLY`, `VALUE_NOT_NUMBER`), never a crash. Unknown extra keys at
the top level are allowed and ignored.
Pass/fail: hand the checker a record with one source missing `"tool"`; the JSON lists one `SOURCES_UNNAMED` finding naming that source index and the exit is 1.

#### R-DASH-02 · Formula line
Elements: E-DASH-02
Inside a requirement section (after an `R-<AREA>-NN` header, before the next header of the same or
higher level) a formula is one line matching
`Formula: <lhs> = <expression> [± <tolerance>]` (the `±` may be written `+-`), where `<lhs>` is one
pull-record key, `<expression>` uses only numbers, pull-record keys, `+ - * /`, parentheses, unary
minus and the functions `sum( ) min( ) max( ) abs( ) round( )`, and `<tolerance>` is a non-negative
number, absolute (`2`) or relative with a trailing `%` (`0.5%`). No tolerance = exact (floats within
1e-9 relative). A `Formula:` line outside any requirement is `FORMULA_OUTSIDE_REQUIREMENT`; one the
grammar refuses is `FORMULA_MALFORMED`; a second formula for the same `<lhs>` anywhere in the spec is
`DUPLICATE_FORMULA`; a key absent from `values` (on either side) is `UNKNOWN_KEY`; division by zero or
overflow is `FORMULA_ERROR`. A requirement may carry zero formulas (not every requirement is a
number). Lines inside fenced code blocks and HTML comments are inert, by the line rule R-DASH-03
writes out (amended 2026-11-12, gate-phase third spec inspection, finding 7: `spec_check.py`'s own
scan skips fences only, so it no longer serves as the reference).
Pass/fail: write `Formula: active = sessions_30d / 0` under a requirement; the JSON lists one `FORMULA_ERROR` for that line and exit 1.

#### R-DASH-03 · The pin
Elements: E-DASH-03
The spec carries exactly one pin line `> pull: <path> sha256:<64 hex>`, found, and its `<path>`
resolved, by the line rule below. The checker hashes that file's bytes: no pin line is `PULL_UNPINNED`, two pin lines are `PULL_PIN_DUPLICATE`, a hash that differs from the bytes is
`PULL_HASH_DRIFT` (the finding names both hashes), a path that does not resolve to a regular readable
file is `PULL_MISSING`, a hex field of the wrong length or alphabet is `PULL_PIN_MALFORMED`. The
checker takes no `--pull` flag: the spec names its own record, so a caller cannot swap it.
The line rule, written out in full on 2026-11-11 (gate-phase second spec inspection, finding 11) and
amended 2026-11-12 (third inspection, findings 4 and 7: one ordered scan; fourth inspection, finding
11: the path step), stands in the same words in R-GATE-12 of `gate-phase-spec.md`:

The spec is decoded as UTF-8 with replacement and split at `\n`, dropping one trailing `\r` per line.
A blank is any character Python's `str.isspace()` accepts (space and tab among them; the set
`str.strip()` removes). Two states, fenced and in-comment, start off. Each line, top to bottom, takes
the first of these five rules that fits:
1. in-comment is on: the line is inert; in-comment turns off when the line holds `-->` anywhere, and
   the line opens nothing new;
2. the line's first non-blank characters are three backticks or three tildes (a fence marker): the
   line is inert and fenced flips;
3. fenced is on: the line is inert (a fence that never closes runs to the end of the file);
4. the line holds `<!--`, and the text that follows the four characters of its last `<!--` holds no
   `-->`: the line is inert and in-comment turns on;
5. otherwise the line is live.

A pin line is a live line that starts, after optional blanks, with `>`, optional blanks, `pull`,
optional blanks and `:`. It is well-formed when the whole line reads, in this order and with nothing
else: optional blanks, `>`, optional blanks, `pull:`, optional blanks, `<path>`, one or more blanks,
`sha256:`, `<hex>`, optional blanks; where `<path>` is one or more non-blank characters and does not
start with `/`, and `<hex>` is 64 lower-case hex digits. `<path>` resolves against the spec's folder by
name (`.` and `..` collapsed).

One pin line that is not well-formed, a `<path>` that starts with `/` included, is
`PULL_PIN_MALFORMED`. The checker tests no repo boundary: a `<path>` that leaves the repo is read like
any other (open questions here and in `gate-phase-spec.md`).
Pass/fail: change one byte in the pinned record; the JSON shows `PULL_HASH_DRIFT` with the pinned and actual hashes and exit 1; restore the byte and the finding goes away.

#### R-DASH-04 · Freshness
Elements: E-DASH-01, E-DASH-04
`pulled_at` must fall within `--max-age <hours>` (default 24) of now, and not after now. Now is the
system clock unless `--now <ISO 8601 with offset>` is given (for reproducible runs and tests). Too old
is `PULL_STALE` (detail: age in hours and the limit); in the future is `PULL_TIME_INVALID`; an
unparsable `pulled_at` or one without an offset is `PULL_TIME_INVALID`. `--max-age` takes a
non-negative number of hours; `0` means "pulled at or after now minus zero", i.e. only a record
stamped exactly now passes, and it is refused on the command line with exit 2 if negative or not a
number.
Pass/fail: run with `--now` 25 hours after `pulled_at` and default `--max-age`; one `PULL_STALE` finding and exit 1. Run with `--now` 23 hours after; no `PULL_STALE`.

#### R-DASH-05 · Match
Elements: E-DASH-02, E-DASH-04
For each formula, the checker evaluates `<expression>` over `values` and compares the result to
`values[<lhs>]`. Absolute tolerance: `|lhs − result| ≤ tolerance`. Relative: `|lhs − result| ≤
tolerance/100 × |lhs|`. Exact: `math.isclose(lhs, result, rel_tol=1e-9, abs_tol=0)`. Out of tolerance
is one `MISMATCH` finding carrying `lhs`, `expected` (the pulled number), `actual` (the computed
number), `difference` and `tolerance`. Arithmetic is IEEE double; `round(x, n)` rounds half to even
(Python semantics), stated here so two implementations agree.
Pass/fail: pull record `{"sessions_30d": 100, "active": 41}` with `Formula: active = sessions_30d * 0.4 ± 2` → exit 0; change the tolerance to `± 0.5` → one `MISMATCH` with difference 1.0 and exit 1.

#### R-DASH-06 · Exit contract and JSON shape
Elements: E-DASH-04
Past argument parsing the checker prints exactly one JSON object and nothing else on stdout:
`{"ok": bool, "exit": 0|1|2, "spec": <path as given>, "spec_sha256": hex, "pull": <resolved path or null>,
"pull_sha256": <hex or null>, "pulled_at": <string or null>, "sources": [names], "formulas": <int checked>,
"requirement_ids": [ids in document order], "findings": [{"file", "line", "requirement", "code", "detail"}, …]}`,
findings sorted by (file, line, code, detail). Exit 0 only when at least one formula was checked and
the findings list is empty. Exit 1 when any finding exists. Exit 2 (`"ok": false`, `"error": "<token>: <detail>"`)
when nothing could be checked: spec missing / unreadable / binary, zero requirements, zero formulas
(`no_formulas`), bad command line (usage on stderr, no stdout, as `spec_check.py`), or an internal
error. A run that printed `"ok": true` never has a non-empty `findings`. No environment variable,
config file or flag lowers a finding or changes a code.
Pass/fail: run the checker on a spec with requirements but no `Formula:` line; stdout is one JSON object with `"exit": 2` and `"error"` starting `no_formulas`; `--max-age -1` prints usage on stderr, nothing on stdout, exit 2.

#### R-DASH-07 · Read-only and deterministic
Elements: E-DASH-04
The checker opens the spec and the pinned record for reading only, creates no file, touches no
network and imports nothing outside the standard library (`-I` from any directory, with the plugin
folder absent from `sys.path`). Two runs on the same bytes with the same `--now` print byte-identical
stdout. The spec's and record's bytes are unchanged after a run (same sha256 before and after).
Pass/fail: run twice with the same arguments and diff the stdout; empty diff, and the directory listing of the spec's folder is unchanged.

#### R-DASH-08 · Pin writer
Elements: E-DASH-05, E-DASH-03
`pin_pull.py --spec <spec> --pull <record>` computes the record's SHA-256 from its bytes and writes
one `> pull: <path relative to the spec's directory> sha256:<hex>` line into the spec: replacing the
existing pin line in place when exactly one exists, inserting it after the first `#` header when none
exists, refusing (exit 1, no write) when two or more exist, when the record fails R-DASH-01, or when
the spec would otherwise change in any other byte. It prints one JSON object `{"ok", "exit", "spec",
"pull", "sha256", "action": "inserted"|"replaced"|"unchanged"}` and exits 0 when the spec ends up
pinned to the current bytes. `--check` performs the same computation and writes nothing (exit 0 when
already pinned, 1 when not). It never accepts a hash on the command line.
Pass/fail: run the pin writer on a spec without a pin, then the checker; no `PULL_UNPINNED`. Run `git diff --stat` on the spec: exactly one line added. Run it again: `"action": "unchanged"` and the spec's bytes are identical.

#### R-DASH-09 · Ledger gate row
Elements: E-DASH-06
A dashboard-match result enters the ledger only through `ledger.py --repo R --slug S gate --stage
dashboard-match --checker dashboard_match.py --status pass|fail --input <spec>`, plus
`--input <record>` exactly when the driver adds it (R-GATE-12 `pin.added: true`; amended 2026-11-12,
gate-phase fifth spec inspection, finding B-2: a record outside the repo joins no row), with
`--report` holding the R-GATE-03 report of `gate-phase-spec.md`: the checker's JSON, then, when the
checker wrote anything on stderr, the separator line `--- stderr ---` and the head of stderr, so a
reader takes the JSON from the text before that separator (amended 2026-11-11, gate-phase second spec
inspection, finding 7). The checker itself writes no ledger row (it is read-only); the
pipeline phase that calls it does, and the status it records equals the checker's exit (0 → pass,
anything else → fail). This requirement binds the phase in build step 7; here it fixes the row's
shape so the ledger `resume` and `orphans` commands can read it.
Pass/fail: after a phase run, `ledger.py --repo R --slug S resume --stage dashboard-match` with the row's own inputs (`--input <spec>`, plus `--input <record>` when the driver added it) answers `"skip": true` only when the latest row passed on exactly these bytes.

## Non-goals
- Pulling the numbers. The checker never calls an MCP tool, reads a database or opens a network
  socket; an agent (or a person) fills the pull record through read-only tools and the pin writer
  seals it.
- Naming any dashboard, metric, tool vendor or project. Keys and source names are the adopting
  project's words, kept in that project's repo.
- Statistical tolerance, trends or history. One record, one comparison per formula.
- A formula language beyond the closed arithmetic grammar in R-DASH-02 (no conditionals, strings,
  dates or lookups).

## Open questions
- Should a requirement with a number in its `Pass/fail:` line but no `Formula:` line be a finding
  (`FORMULA_EXPECTED`)? Default: no; a spec may describe numbers it does not validate here, and the
  spec inspection (I2) catches a missing formula.
- Should the pin's `<path>` be allowed to escape the spec's directory (`../`)? Default: yes, since
  records may live beside the spec or in a shared fixtures folder; the resolved path must still be a
  regular readable file.
- Default `--max-age`? Default: 24 hours, matching "today's numbers" in PIPELINE.md.
- Should relative tolerance on a pulled value of exactly 0 fall back to exact? Default: yes
  (`0.5%` of 0 is 0, so only an exact 0 passes).
