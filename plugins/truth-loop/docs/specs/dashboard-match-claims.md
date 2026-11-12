# Dashboard-match claims — the 🟢 loop gate (truth-loop v2, build step 6)

> source: dashboard-match-spec.md sha256:99396c876b4268d45a4d15f14ff56ed4787f21035f69f27c8a050572ad76470e
> source: ../design/dashboard-match-design.md sha256:0678940d77d76cd1eb565f132492013ab984ee359f098597ccfbc3232d9d8107

Written against `dashboard-match-spec.md` (R-DASH-01…09, frozen at the hash above) and
`../design/dashboard-match-design.md` (E-DASH-01…06). The doctrine behind the method:
`skills/truth-telling/references/TRUTH-TELLING-DESIGN.md` (R1 fail closed, R2 UNKNOWN never greens, R6 every
check can fail, R7 exact predicate, R9 scope never from the claimant, R12 immutable record, R13 no
retry-to-green, R16 honest measurement, R17 oracle independence, R18 mutants).

Scope: two scripts in `skills/pipeline/scripts/`: `dashboard_match.py` (the checker, read-only) and
`pin_pull.py` (the pin writer). Both exist since the execute loop of build step 6 (the `ledger.py` cases of
C-DASH-11 run a script from build step 4). Every test reads GREEN on the scripts as they stand, C-DASH-09 r
and s included (RED in round 2, GREEN since the writer took up the read-back rule); the "RED today" in
C-DASH-11's Status describes the day the claims were written. The tightening round 3 adds sentences in
section 0 and cases under C-DASH-02, 03, 05, 06, 09 and 10 for six faults the round-2 tests let live (section
2, mutation sweep): each new case reads GREEN on the scripts as they stand and RED under the fault it names
(R18), so round 3 changes no script and no verdict, only what a wrong script could hide.
Round 4 re-pins the claims to the spec and the design after four commits of gate-phase revisions (904ef27,
7d82081, 599a8da, 4503681). One of them changes what these claims must say: commit 7d82081 rewrote the line
rule of R-DASH-03 as one ordered scan with a fixed meaning of "blank", which settles readings the round-3
claims left open on purpose (C-DASH-09 w said so). Section 0.3 now states that scan, and new cases under
C-DASH-02 (z), C-DASH-03 (l) and C-DASH-09 (w, the round-4 entries; C-DASH-10 l runs them in both modes) pin
it: each reads GREEN on the scripts as they stand and RED under the fault it names, so round 4 changes no
script either. The driver's part of R-DASH-09 (which `--input` the row carries, what `--report` holds) lives
in the gate-phase claims (section 3).
Tests: `skills/pipeline/scripts/test_dashboard_match.py` (the pin writer may split into
`skills/pipeline/scripts/test_pin_pull.py`; both files cite claim ids). Known-bad fixtures:
`fixtures/known-bad/C-DASH-NN.json`. Downstream consumer: build step 7, the pipeline phase that calls the
checker and writes the ledger row (R-DASH-09).

CLI (the only accepted shapes):

```
python3 -I dashboard_match.py --spec <spec> [--max-age <hours>] [--now <ISO 8601 with offset>]
python3 -I pin_pull.py --spec <spec> --pull <record> [--check]
```

`--spec` and `--pull` each take exactly one file; a repeated flag is refused, never "first wins" or "last
wins". No other flag exists: the checker has no `--pull` (R-DASH-03); the pin writer has no `--sha256`,
`--hash` or any flag that carries a hash (R-DASH-08). A command line the parser refuses, a `-h`/`--help` run,
a `--max-age` that is negative, non-finite or not a number, and a `--now` that does not parse or has no UTC
offset all exit 2 with usage text on stderr and nothing on stdout: such a run checked nothing, so it never
exits 0 and never prints `"ok": true`. The JSON contract of 0.6 covers every run past argument parsing.

---

## 0. Shared definitions (every claim below uses these words with exactly these meanings)

### 0.1 Reading a file
- A file is **unreadable** when it is not a regular file (missing, a directory, a dangling link, a FIFO),
  when opening or reading it raises, or when its first 8192 bytes hold a NUL byte (`\0`, "binary").
  Regular-file status comes from `stat` before `open`, so a FIFO never blocks a run. The binary probe is
  exactly the bytes at offsets 0 through 8191 (`data[:8192]`): a NUL at offset 8191 makes the file binary, a
  NUL at offset 8192 or later does not, and a file that passes the probe is read, hashed and parsed whole, the
  later NUL included. The checker probes the spec (exit 2 `spec_binary`) and the pinned record (not usable,
  so `PULL_MISSING`, 0.5, and no hash comparison). The writer probes the spec only (exit 2 `spec_binary`);
  the record's bytes it hashes and format-checks without a probe, so a NUL at any offset in the record is the
  stage-V finding `PULL_INVALID not_json` (a NUL decodes as UTF-8 and parses as JSON nowhere), never exit 2.
- A readable spec is decoded as UTF-8 with undecodable bytes replaced; lines split on `\n` and on nothing
  else, one trailing `\r` dropped (so `\r\n` also ends a line); line numbers start at 1. A `\r` anywhere else,
  `\x0b`, `\x0c`, `\x1c`, `\x1d`, `\x1e`, U+0085, U+2028 and U+2029 stay inside their line: they end no line,
  define nothing and move no later line number (`str.splitlines()` splits on every one of them and would shift
  each later anchor; the rule is `split("\n")`). The spec's **bytes** (for `spec_sha256`) are the raw bytes on
  disk, not the decoded text.
- A pull record is read as raw bytes. Its sha256 is `hashlib.sha256(bytes).hexdigest()`. The bytes must
  decode as strict UTF-8 (an undecodable byte is a finding, 0.6, never a replacement) and parse with the
  standard `json` module.

### 0.2 Headers, requirement ids and blocks (as `spec_check.py`)
- A **header** is a non-inert line matching `^(#{1,6})\s+(.*\S)\s*$`; its level is the count of `#`.
- A **requirement definition** is a header whose text starts with an id matching
  `STRICT_R = ^R-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])`. `requirement_ids` = the distinct ids of the
  requirement definitions, in document order.
- A **block** runs from a requirement definition to the line before the next header whose level is less than
  or equal to the definition's own level, the next requirement definition of any level, or end of file. Every
  non-inert line inside a block **belongs to** that requirement; a line outside every block belongs to none.
  A deeper header inside a block (`##### Note` under a `####` requirement) stays inside the block.

### 0.3 Inert lines (fences and HTML comments)
- **The ordered scan** (R-DASH-03 as commit 7d82081 rewrote it; R-DASH-02 now names this rule for its inert
  lines, where it named the scan of `spec_check.py` before). One pass reads the lines of 0.1 top to bottom
  and carries two states, **fence state** and **comment state**, both off above line 1. A character is
  **blank** iff `str.isspace()` holds for it: the space, `\t`, `\x0b`, `\x0c`, `\r`, `\x1c` to `\x1f`,
  U+0085, U+00A0, U+1680, U+2000 to U+200A, U+2028, U+2029, U+202F, U+205F and U+3000 (28 characters; `\n`
  is the 29th, and it ends a line, so it never sits inside one), and no other character (U+200B and U+FEFF
  are not blank); `\s` in a `str` pattern of Python's `re` matches the same set. Each line takes the first
  rule below that fits, and that rule alone:
  1. comment state is on → the line is inert; comment state turns off iff the line holds `-->` anywhere; the
     line opens nothing new (a `<!--` after that `-->` opens no comment, a fence marker on the line flips no
     fence);
  2. else the line's first non-blank characters are three backticks or `~~~` (a **fence marker line**) → the
     line is inert and fence state flips; nothing else on the line counts (a `<!--` on a fence marker line
     opens no comment, whether the line opens the fence or closes it);
  3. else fence state is on → the line is inert (a `<!--` or a `-->` inside a fence changes nothing);
  4. else the line holds `<!--` and the text after the four characters of its last `<!--` holds no `-->` →
     the line is inert and comment state turns on;
  5. else the line is **live**. "Non-inert" in this document means live.
  The order settles four readings the round-3 claims left open: a closing line that also holds a fresh
  `<!--` opens nothing again (rule 1); a fence marker line inside a comment flips nothing (rule 1 before
  rule 2); a fence marker line that also holds `<!--` opens no comment (rule 2 before rule 4); and the
  characters allowed before a fence marker are the blanks above, every one of them and no other.
- A fence marker line toggles fence state whichever marker it shows and whatever follows the marker (an
  info string, a fourth backtick): any marker closes any fence. Fence lines and every line inside a fence
  are inert. No state crosses into another file, and a fence that never closes makes every later line inert
  to end of file (rule 3): a marker line with no later marker line hides every formula, header and pin
  below it.
- Outside a fence and off a fence marker line (rules 2 and 3 come first), a line that contains `<!--` with
  no `-->` after it on the same line opens **comment state**; comment state closes at the first later line
  containing `-->` (that line included). The opening line, the closing line and every line between them are
  inert. Comment state resets at end of file.
  "After it" means after the whole opener: the last `<!--` of the line is the opener (`rfind`), and only a
  `-->` that begins past the opener's own four characters closes it, so a closer never borrows the opener's
  dashes. `<!-->` and `<!--->` open comment state (their `-->` begins one and two characters too early);
  `<!---->` (its `-->` begins right after the opener) and `<!--x-->` close on the line. A `-->` on a line
  while no comment is open is plain text and changes nothing.
- Comment state is a state of the scan, not a property of one line: once open it stays open across every
  later line, however many, until the first line holding `-->`; a filler line inside the comment neither
  closes it nor holds it open past that closer. A comment that never closes makes every later line inert to
  end of file: a spec whose line 1 is `<!--` with no later `-->` has no header, no requirement and no pin (the
  checker exits 2 `zero_requirements`; the writer answers `no_header`, C-DASH-09 w), and a `-->` as its last
  line changes nothing, since every line before it was inert already.
- A same-line comment such as `<!-- Formula: x = y -->` is not inert as a line, but its text never starts with
  a marker (0.4, 0.5), so it defines nothing. An inert line is never a header, a requirement definition, a
  formula candidate or a pin candidate, and yields no finding.

### 0.4 Formula candidates, the closed grammar, evaluation and comparison
- A **formula candidate** is a non-inert line matching, case-insensitively,
  `^\s*(?:[-*+]\s+|\d+[.)]\s+)?[*_]*formula[*_]*\s*:[*_]*\s*(.*)$`. Its **body** is group 1 with surrounding
  whitespace stripped, so the closing `**` or `_` of a decorated marker (`- **Formula:** …`, `1. _Formula:_ …`)
  never reaches the body. A line whose marker follows other text (`See Formula: …`) is not a candidate.
  The optional prefix has two live branches, a bullet (`-`, `*` or `+`, then whitespace) and a list number
  (digits, `.` or `)`, then whitespace: `1. Formula: …`, `2) Formula: …`, `   10) Formula: …`); a line under
  either branch is a candidate, classified and evaluated like a bare `Formula:` line. `1.Formula: …` (no
  whitespace after the number) fits neither branch and is not a candidate.
- A candidate **parses** iff its body matches the grammar below with no leftover characters:

  ```
  formula := key "=" expr [ tol ]
  tol     := ("±" | "+-") number [ "%" ]
  expr    := term { ("+" | "-") term }
  term    := unary { ("*" | "/") unary }
  unary   := "-" unary | atom
  atom    := number | key | "(" expr ")" | func
  func    := ("sum" | "min" | "max") "(" expr { "," expr } ")"
           | "abs" "(" expr ")"
           | "round" "(" expr [ "," digits ] ")"
  key     := [a-z][a-z0-9_]*         (never one of the five function names)
  number  := [0-9]+ ("." [0-9]+)? ([eE] [-+]? [0-9]+)?
  digits  := [0-9]+
  ```

  Whitespace between tokens is free. `sum()`, `min()` and `max()` with zero arguments do not parse (an empty
  aggregate has no value and may never read as 0). A signed tolerance (`± -1`), a tolerance before `=`, two
  `=`, `%` on the lhs, a key with upper-case letters, `**`, a comparison, a string, or any token outside the
  grammar does not parse. `round(x, n)` takes `n` as a non-negative integer literal only.
- **Classification** of candidates, in document order, each candidate getting at most one finding:
  outside every block → `FORMULA_OUTSIDE_REQUIREMENT` (detail = body); inside a block and not parsing →
  `FORMULA_MALFORMED` (detail = body); inside a block, parsing, and its lhs equals the lhs of an earlier
  parsed in-block candidate → `DUPLICATE_FORMULA` (detail = lhs; the earlier line keeps its own result);
  otherwise it is a **formula**: counted in `formulas` and evaluated in stage M. Candidates outside blocks and
  malformed candidates define no lhs for duplicate purposes.
- **Evaluation** (R-DASH-05): every number literal and every record value becomes a Python `float` before
  any operation; `+ - * /` and unary minus are IEEE double; `sum(a, b, c)` is `((a + b) + c)` left to right;
  `min`/`max` are the built-ins over floats; `abs(x)` is `math.fabs(x)`; `round(x)` is `float(round(x))`;
  `round(x, n)` is `round(x, n)` (half to even). A key (lhs or in the expression) absent from `values` →
  `UNKNOWN_KEY` (detail = the first absent key, lhs first then left to right), no evaluation. An operation
  raising `ZeroDivisionError` → `FORMULA_ERROR` detail `zero_division`. Any intermediate or final value for
  which `math.isfinite` is false (`inf`, `nan`, or an `OverflowError`) → `FORMULA_ERROR` detail `overflow`.
- **Comparison**: `lhs` = `values[key]` as float; `result` = the evaluated expression. Absolute tolerance `t`:
  pass iff `abs(lhs - result) <= t`. Relative `t%`: pass iff `abs(lhs - result) <= t / 100 * abs(lhs)` (so
  `lhs == 0` passes only `result == 0`, the spec's open-question default). No tolerance: pass iff
  `math.isclose(lhs, result, rel_tol=1e-9, abs_tol=0)`. A fail is one `MISMATCH` with detail
  `lhs=<key> expected=<repr(lhs)> actual=<repr(result)> difference=<repr(abs(lhs - result))> tolerance=<tol>`
  where `<tol>` is the tolerance token exactly as written after `±` (`2`, `0.5%`) or the word `exact`.

### 0.5 Pin candidates
- A **pin candidate** is a non-inert line matching `^\s*>\s*pull\s*:`. It is **well-formed** iff it matches
  `^\s*>\s*pull:\s*(\S+)\s+sha256:([0-9a-f]{64})\s*$` (lower-case hex only) and group 1 is a relative path:
  it does not start with `/` (`os.path.isabs` is false; R-DASH-03 as commit 7d82081 words it). `\s` is the
  blank of 0.3 and `\S` its complement, in the candidate test as in the format: a form feed or a no-break
  space before `>`, between `>` and `pull`, or between `pull` and `:` leaves the line a candidate.
  A candidate that is not well-formed (`sha256=`, 63 or 65 hex digits, upper-case hex, an absolute path, a
  missing path, trailing text) is `PULL_PIN_MALFORMED` with detail = the line stripped.
- Zero candidates → `PULL_UNPINNED` (file = spec, line = `null`). Two or more candidates → one
  `PULL_PIN_DUPLICATE` per candidate after the first (line = that line, detail = the line stripped) and
  nothing else about pins; the record is not read.
- The pin's **resolved path** is `os.path.normpath(os.path.join(os.path.dirname(spec), path))`, `..`
  allowed: the path resolves against the spec's folder by name, `.` and `..` collapsed as text, never
  through a link's target (R-DASH-03 as commit 599a8da words it), and the checker tests no repo boundary, so
  the record may sit anywhere the name leads. It is **usable** when it names a regular readable file (0.1);
  otherwise `PULL_MISSING` (line = the pin line, detail = the resolved path).
- `pull` in the output = the resolved path of the single well-formed pin (usable or not), else `null`.
  `pull_sha256` = sha256 of the bytes at that path when usable, else `null`. Every `PULL_*` finding has
  `requirement` = `null`.

### 0.6 Stages, codes and the output contract
The checker runs in stages; a stage that cannot run leaves its outputs `null`/empty/`0` and never invents a
value.

| Stage | Runs when | Finds |
|---|---|---|
| S (spec) | always, once the spec is read and exit 2 is ruled out | `FORMULA_OUTSIDE_REQUIREMENT`, `FORMULA_MALFORMED`, `DUPLICATE_FORMULA`, `PULL_UNPINNED`, `PULL_PIN_DUPLICATE`, `PULL_PIN_MALFORMED` |
| P (pin) | exactly one well-formed pin | `PULL_MISSING`, `PULL_HASH_DRIFT` |
| V (record) | P ran with no finding (the hash matches) | `PULL_INVALID`, `SOURCES_UNNAMED`, `PULL_NOT_READONLY`, `VALUE_NOT_NUMBER` |
| F (freshness) | V parsed one JSON object whose `pulled_at` is a string | `PULL_STALE`, `PULL_TIME_INVALID` |
| M (match) | V ran with no finding | `UNKNOWN_KEY`, `FORMULA_ERROR`, `MISMATCH` |

- **Anchors.** A spec finding has `file` = the spec path as given, `line` = its 1-based line, `requirement` =
  the id of the block the line belongs to (`null` for a line outside every block and for every `PULL_*`
  code). A record finding (stages V, F) has `file` = the resolved pull path, `line` = `null`, `requirement` =
  `null`. `PULL_HASH_DRIFT` and `PULL_MISSING` anchor on the pin line (file = spec).
- **Details.** `PULL_INVALID`: `not_utf8`, `not_json`, `not_object`, `schema`, `pulled_at` (missing or not a
  string), `sources` (missing, not a list, or empty), `sources[<i>]` (an element that is not an object),
  `values` (missing or not an object), `key_malformed:<key>`, `duplicate_key:<key>` (a key repeated inside
  `values`; Q2). `SOURCES_UNNAMED`: `sources[<i>]: name` or `sources[<i>]: tool`, one finding per missing,
  non-string or empty field. `PULL_NOT_READONLY`: `sources[<i>]` when `read_only` is absent or not JSON
  `true`. `VALUE_NOT_NUMBER`: the key whose value is a bool, string, null, object, list, `NaN`, `Infinity`
  or a literal the parser turns into `inf` (`1e999`). `PULL_HASH_DRIFT`: `pinned <hex> actual <hex>`.
  `PULL_STALE`: `age_hours=<repr> max_age_hours=<repr>`. `PULL_TIME_INVALID`: `future`, `no_offset` or
  `unparsable`. `UNKNOWN_KEY`: the key. Formula codes: 0.4.
- **`pulled_at` and age.** `pulled_at` parses iff it matches
  `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?(Z|[+-]\d{2}:\d{2})$` and `datetime.fromisoformat`
  accepts it (the regex gates first, so a space separator is `unparsable` and a missing offset is
  `no_offset`); `Z` and every offset convert to one instant. `age_hours = (now - pulled_at).total_seconds()
  / 3600.0`. `age_hours < 0` → `PULL_TIME_INVALID future`; `age_hours > max_age` → `PULL_STALE`; otherwise
  fresh (`--max-age 0` passes only `age_hours == 0.0`). `now` = `--now` when given, else the system clock
  read as a UTC instant, `datetime.now(timezone.utc)`: the process's `TZ` or local zone never enters, so the
  same record gets the same age under any zone. The local wall time stamped UTC
  (`datetime.now().replace(tzinfo=timezone.utc)`) is off by the zone's offset and is not the default.
  `max_age` = `--max-age` when given (any finite non-negative decimal, `0`, `0.5`, `1e2`), else `24.0`.
- **Exit 0 / 1 output**: exactly the eleven keys `ok, exit, spec, spec_sha256, pull, pull_sha256, pulled_at,
  sources, formulas, requirement_ids, findings`, no more, no fewer. `sources` = the `name` of every element
  of `sources` that is an object with a non-empty string `name`, in record order; `[]` until V parsed an
  object. `pulled_at` = the record's `pulled_at` when it is a string (even when F flags it), else `null`.
  `formulas` = the number of formulas (0.4) stage M evaluated; `0` until M ran. Every finding is exactly
  `{"file", "line", "requirement", "code", "detail"}`; the list is sorted by
  `(0 if file == spec else 1, line or 0, code, detail)`. stdout holds that one object and one trailing `\n`.
- **Exit 2 output**: exactly `{"ok": false, "exit": 2, "error": "<token>: <detail>"}` with token one of
  `spec_missing`, `spec_unreadable`, `spec_binary`, `zero_requirements`, `no_formulas`, `internal_error`
  (detail = the exception class name). Exit 2 is decided before stage S, in this order: the spec cannot be
  read; the spec has no requirement definition (`zero_requirements`); the spec has requirement definitions
  but no formula candidate anywhere, inside or outside blocks (`no_formulas`). A refused command line is exit
  2 with usage on stderr and empty stdout.
- **Exit rule**: exit 0 iff `findings == []` and `formulas >= 1`; exit 1 iff `findings` is non-empty; `ok` is
  `exit == 0`. The gate between S/P/V and M means every pin or record finding also keeps `formulas` at `0`, so
  a run that found nothing to compare can never print `"ok": true`.

### 0.7 Baseline fixtures (byte-exact; tests build them, then mutate one thing per case)
`G_spec` (20 lines, LF, UTF-8; `<H>` = the test's own `hashlib.sha256` of `G_pull`'s bytes, never a literal):

```
 1  # Sessions board — spec
 2  > pull: G_pull.json sha256:<H>
 3
 4  ## Requirements
 5
 6  #### R-ACME-01 · Active share tracks sessions
 7  Elements: E-ACME-01
 8  Pass/fail: open the sessions board; the active card reads 41 of 100.
 9  Formula: active = sessions_30d * 0.4 ± 2
10
11  #### R-ACME-02 · Total splits into channels
12  Elements: E-ACME-02
13  Pass/fail: the board total equals the sum of the three channel cards.
14  Formula: sessions_30d = sum(web, app, email)
15
16  ## Non-goals
17  - Trends.
18
19  ## Open questions
20  - Which board? Default: the sessions board.
```

`G_pull` (`G_pull.json`, one line, LF, beside the spec):

```
{"schema": "truth-dashboard-pull/1", "pulled_at": "2026-11-10T15:04:05Z", "sources": [{"name": "sessions board", "tool": "example-read", "read_only": true}], "values": {"sessions_30d": 100, "active": 41, "web": 60, "app": 30, "email": 10}}
```

`G_now` = `--now 2026-11-10T16:00:00Z`. Baseline run `dashboard_match.py --spec G_spec --now G_now` → exit 0,
`formulas` 2, `requirement_ids ["R-ACME-01", "R-ACME-02"]`, `sources ["sessions board"]`, `pulled_at
"2026-11-10T15:04:05Z"`, `pull_sha256` = `<H>`, `findings []` (`100 * 0.4 == 40.0`, `abs(41 - 40.0) == 1.0
<= 2`; `(60.0 + 30.0) + 10.0 == 100.0`). `G_spec_unpinned` = `G_spec` without line 2. `pin_pull.py --spec
G_spec_unpinned --pull G_pull.json` must reproduce `G_spec` byte for byte. "Re-pin" in a case = the test
rewrites line 2 from the mutated record's bytes, so stage V runs on that record.

### 0.8 Evidence floor (every claim)
- **E1 + E3 from a separate process.** Every assertion runs the script through `subprocess` as
  `[sys.executable, "-I", <script>, *argv]` with a clean `env` (no plugin folder on `sys.path`, no
  `PYTHONPATH`) and compares the whole parsed stdout JSON (every key, every finding, whole list) against the
  expected object. A test that imports the script's functions in-process proves nothing here.
- **Whole-list comparison.** `findings` is compared as a complete sorted list, never "contains a finding with
  code X" (T3 loose predicate; loophole 7 partial as whole). Key sets are compared with set equality.
- **Variants.** Each known-bad case also runs on a variant with random key names, area ids and line offsets
  (blank lines inserted) drawn from `DASH_MATCH_TEST_SEED` (printed on failure), so a script that pattern
  matches the fixture text fails the variant (T12 fixture echo).
- **Missing-script trap.** Every exit-2 assertion parses stdout as JSON and checks the `error` token; a
  missing script (Python prints a traceback on stderr and nothing on stdout) fails the parse and the test
  reads RED. Every exit-0 assertion checks the eleven keys. No test passes because the process merely exited.
- **Oracle independence (R17).** Hashes, ages and arithmetic in expectations are computed by the test from the
  fixture bytes and plain Python, never copied from the script's output (T5 read-your-own-write).
- **Read-only oracle.** Before and after every run the test lists and hashes every file under its `tmp_path`;
  any new, changed or missing path fails, except the one spec line `pin_pull.py` was told to write.

---

## 1. Claims

#### C-DASH-01 · A pull record is accepted only in the one documented shape
Covers: R-DASH-01

**Predicate.** For every pinned record whose bytes match the pin, stage V emits findings exactly as 0.6
defines: `PULL_INVALID` (with the listed detail) when the bytes are not strict UTF-8, not JSON, not one
object, when `schema` is not the string `truth-dashboard-pull/1`, `pulled_at` is not a string, `sources` is
not a non-empty list, a source is not an object, `values` is not an object, a key fails `^[a-z][a-z0-9_]*$`,
or a key repeats inside `values`; `SOURCES_UNNAMED` for each source index whose `name` or `tool` is missing,
not a string or empty; `PULL_NOT_READONLY` for each index whose `read_only` is not JSON `true`;
`VALUE_NOT_NUMBER` for each key whose value is not a finite number (a bool counts as not a number although
`isinstance(True, int)` holds). Extra top-level keys produce no finding. No record of any bytes makes the
checker exit 2: it prints the eleven keys and exits 1.

**Scope.** The record stage V reads is the one at the resolved pin path (0.5), never a path from argv, env
or cwd. Every element of `sources` and every key of `values` is checked, no sampling, no first-N.

**Evidence.** E1 + E3 (0.8): whole-finding-list comparison; exit 1 in every bad case; the eleven output keys
present with `formulas` `0`, `pulled_at` and `sources` filled as 0.6 says.

**Violation.** A record missing `tool` on source 0 runs with exit 0; the string `"true"` passes `read_only`;
`"active": true` counts as the number 1; a `NaN` value crashes with a traceback (no JSON on stdout).

**Check.** `test_dashboard_match.py::test_c_dash_01_*`: one subtest per case below, each a one-field
mutation of `G_pull`, re-pinned by the test so V runs.

**B_f (`fixtures/known-bad/C-DASH-01.json`)**
a. Spec pass/fail: source 0 without `"tool"` → exactly `[SOURCES_UNNAMED "sources[0]: tool"]`, exit 1,
   `sources ["sessions board"]`, `pulled_at "2026-11-10T15:04:05Z"`, `formulas 0`.
b. `"tool": ""` → the same finding (empty = missing); `"name": 7` → `SOURCES_UNNAMED "sources[0]: name"`.
c. `"read_only": "true"` (a string) → one `PULL_NOT_READONLY "sources[0]"`; `"read_only": 1` → same; key
   absent → same.
d. `"active": true` → `VALUE_NOT_NUMBER "active"`; `"active": "41"` → same; `"active": null` → same;
   `"active": [41]` → same.
e. `"active": NaN` and `"active": 1e999` (the parser gives `inf`) → `VALUE_NOT_NUMBER "active"`, exit 1,
   JSON printed, stderr free of a traceback.
f. `"schema": "truth-dashboard-pull/2"` → `PULL_INVALID "schema"`; `schema` absent → same.
g. `"sources": []` → `PULL_INVALID "sources"`; `"sources": [{"name": "a", "tool": "b", "read_only": true},
   7]` → `PULL_INVALID "sources[1]"` and nothing about index 0.
h. Top-level `[ … ]` → `PULL_INVALID "not_object"`; bytes `{"schema": ` (truncated) → `"not_json"`; bytes
   `\xff\xfe{}` → `"not_utf8"`; each with `pulled_at null`, `sources []`.
i. `"values": {"Active": 41}` → `PULL_INVALID "key_malformed:Active"`; `{"1st": 1}` →
   `"key_malformed:1st"`; `{"active": 41, "active": 42}` (raw bytes) → `"duplicate_key:active"` (Q2).
j. Two sources, source 1 lacking both fields with `"read_only": false` → three findings sorted by code then
   detail: `PULL_NOT_READONLY "sources[1]"`, `SOURCES_UNNAMED "sources[1]: name"`, `SOURCES_UNNAMED
   "sources[1]: tool"`.
B_o: `G_pull` plus `"note": "extra"` and `"operator": {"x": 1}` at top level → exit 0, baseline output.

**Tautology.** T2 closed: an empty `sources` list is a finding, not a pass. T3 closed: `read_only` must
equal JSON `true`, not "truthy". T12 closed by variants with random key names. T6 closed: the record is a
file on disk read by the script, never a mocked object.

#### C-DASH-02 · Formula lines parse by the closed grammar and count only inside a requirement
Covers: R-DASH-02

**Predicate.** For every non-inert line of the spec, the line is a formula candidate iff it matches the 0.4
marker regex; candidates are classified exactly as 0.4 says (`FORMULA_OUTSIDE_REQUIREMENT`,
`FORMULA_MALFORMED`, `DUPLICATE_FORMULA`, or a formula). A line inside a fence or in comment state yields no
candidate, no finding and no formula. Round 4: which lines count as inert follows the ordered scan of 0.3 and
nothing else. R-DASH-02's last sentence now names the line rule R-DASH-03 writes out, where it named the scan
of `spec_check.py` before, and R-DASH-03 gives that rule as five ordered steps with one meaning of "blank"
(commit 7d82081): the first rule that fits decides a line two rules could claim, and any blank may stand
before a fence marker. A requirement with zero formulas yields no finding. The grammar accepts
exactly the 0.4 language (`+-` for `±`, `%` tolerance, unary minus, nested parentheses, the five functions
with their arities, list or bold decoration around the marker) and refuses everything else. The marker's `\s`
and `\d` match what Python's `re` matches in a `str` pattern (a tab and a no-break space are whitespace, an
Arabic-Indic digit is a digit); the grammar's own `[0-9]` and `[a-z]` stay ASCII.

**Scope.** Every line from 1 to EOF; blocks from 0.2; inertness from 0.3. Every candidate in a block is
classified and, when a formula, evaluated, even when an earlier candidate was malformed (one bad line never
hides another).

**Evidence.** E1 + E3: whole-list comparison of findings with `line` numbers and `requirement` ids;
`formulas` asserted (malformed, outside and duplicate candidates do not count).

**Violation.** A `Formula:` line above the first `####` header is silently evaluated; `sessions_30d ** 2` is
accepted; `sum()` evaluates to 0 and matches a pulled 0; a formula in a fenced example is evaluated or reported
as a duplicate; the second formula for `active` silently overrides the first.

**Check.** `test_dashboard_match.py::test_c_dash_02_formula_candidates_classified_by_the_closed_grammar` (cases a–q,
each a spec edit on `G_spec`, record `G_pull`); `test_dashboard_match_formula.py::test_c_dash_02_r_*` to `…_y_*`
(cases r–y, from `fixtures/known-bad/C-DASH-02.formula.json`), the two one-run bulk tables
`test_c_dash_02_bulk_*`, and `test_c_dash_02_and_c_dash_05_round_3_hold_for_any_keys_area_and_line_offset` (every
r–y case again under random value keys, area id and blank lines above the title). Case z (round 4):
`test_c_dash_02_z_*`, in a `test_dashboard_match*.py` file the claims map lists, from the sub-list `scan_order`
of `C-DASH-02.formula.json`; each entry also runs as a variant (0.8).
Entries z (8) and z (9) (round 4b review): `test_c_dash_02_z8_*` and `test_c_dash_02_z9_*`, in the same kind of
file, from the groups `z8_every_blank_stands_before_a_fence_marker` and
`z9_no_other_character_stands_before_a_fence_marker` of `fixtures/known-bad/C-DASH-02.scan.json`; each runs again
as a variant.

**B_f (`fixtures/known-bad/C-DASH-02.json` for a–q, `fixtures/known-bad/C-DASH-02.formula.json` for r–z)**
a. Insert `Formula: active = sessions_30d * 0.4` as line 3 (before `## Requirements`) →
   `[FORMULA_OUTSIDE_REQUIREMENT line 3 requirement null detail "active = sessions_30d * 0.4"]`, exit 1; the
   two block formulas still run (`formulas 2`).
b. Line 9 → `Formula: active = sessions_30d ** 0.4` → `[FORMULA_MALFORMED line 9 requirement "R-ACME-01"]`,
   `formulas 1`.
c. Line 9 → `Formula: active = sum()` → `FORMULA_MALFORMED` (vacuity trap; a pulled `active` of 0 with
   `sum()` must not pass).
d. Line 9 → `Formula: active = sessions_30d * 0.4 ± -1` → malformed; `± 2%%` → malformed; `Formula: Active =
   sessions_30d` → malformed (upper-case key); `Formula: active == sessions_30d` → malformed.
e. Line 9 → `Formula: active = max(sessions_30d, 41)` (no tolerance) → parses; `max` gives `100.0`, lhs
   `41.0`, exact fails → exactly one `MISMATCH` and no `FORMULA_MALFORMED` (the function parses). B_o:
   `Formula: active = min(sessions_30d, 41)` → `41.0`, exit 0.
f. Line 9 → `Formula: active = round(sessions_30d * 0.41, 0)` → parses, `41.0`, exit 0 (`round` with digits).
g. Line 9 → `Formula: active = round(sessions_30d, 1.5)` → `FORMULA_MALFORMED` (non-integer digits);
   `round()` → malformed; `abs(1, 2)` → malformed.
h. Insert line 10 `Formula: active = 41` → `[DUPLICATE_FORMULA line 10 requirement "R-ACME-01" detail
   "active"]`; line 9 still evaluated; `formulas 2`.
i. Wrap line 14 in a fence (``` inserted before and after it) → no finding, `formulas 1`, exit 0.
j. Wrap line 14 in `<!--` (own line before) and `-->` (own line after) → as i. A one-line `<!-- Formula: web =
   1 -->` inserted at line 15 → no candidate, `formulas 2`, exit 0.
k. Line 9 → `- **Formula:** active = sessions_30d * 0.4 ± 2` → a candidate; parses; exit 0 (Q5).
l. Line 9 → `See the Formula: active = 1 line above.` → not a candidate; `formulas 1`; exit 0.
m. Line 9 → `Formula: active = sessions_30d * 0.4 +- 2` → parses (`+-` alias), exit 0.
n. Line 9 → `Formula: active = -(-sessions_30d) * (0.2 + 0.2) ± 2` → parses, `40.0`, exit 0.
o. Insert `#### Notes` as line 15 and `Formula: web = 60` as line 16 → a header of the definition's own level
   ends R-ACME-02's block: `[FORMULA_OUTSIDE_REQUIREMENT line 16 requirement null detail "web = 60"]`,
   `formulas 2`, exit 1. B_o: `##### Note` in its place (deeper) → the formula stays inside, `formulas 3`,
   exit 0.
p. Line 11 → `#### R-ACME-02b · Total splits into channels` → no requirement definition (STRICT_R's
   lookahead), yet the header still ends R-ACME-01's block: `requirement_ids ["R-ACME-01"]`,
   `[FORMULA_OUTSIDE_REQUIREMENT line 14 requirement null detail "sessions_30d = sum(web, app, email)"]`,
   `formulas 1`, exit 1.
q. Insert `~~~`, `Formula: web = 1`, `~~~` as lines 15–17 → the tilde fence is inert as in i: no finding,
   `formulas 2`, exit 0.
r. Line 9 → `1. Formula: active = sessions_30d * 0.5` → a candidate under the list-number branch of 0.4:
   `[MISMATCH line 9 requirement "R-ACME-01" detail "lhs=active expected=41.0 actual=50.0 difference=9.0
   tolerance=exact"]`, `formulas 2`, exit 1; `2) Formula: active = sessions_30d * 0.5` → the same;
   `   10) Formula: active = sessions_30d * 0.5` (indented) → the same. A checker whose marker regex lacks
   the branch sees one formula and exits 0: a wrong formula hidden by its list number. B_o: line 9 → `1.
   Formula: active = sessions_30d * 0.4 ± 2` and line 14 → `2) Formula: sessions_30d = sum(web, app, email)`
   → baseline exit 0, `formulas 2` (without the branch, exit 2 `no_formulas`); line 9 → `1. **Formula:**
   active = sessions_30d * 0.4 ± 2` → exit 0, `formulas 2`. Contrast: line 9 → `1.Formula: active =
   sessions_30d * 0.5` → not a candidate, `formulas 1`, exit 0; `1. Formula: active = 41` inserted as line 3
   → `[FORMULA_OUTSIDE_REQUIREMENT line 3 requirement null detail "active = 41"]`, `formulas 2`, exit 1 (a
   list number never moves a line into a block).
s. Line 8 → `Pass/fail: open the sessions board; the active card reads 41 of 100. <!-->` (the baseline line
   plus the opener), line 9 → `Formula: active = sessions_30d * 0.5`, line 10 → `-->` → the opener's own
   `-->` begins one character too early to close it (0.3): line 8 opens comment state, lines 9 and 10 are
   inert, no finding, `formulas 1`, exit 0; line 8 ending `<!--->` instead → the same (two characters too
   early). Contrast: line 8 ending `<!---->` or `<!--note-->` → the comment closes on line 8 and line 9 is
   live: `[MISMATCH line 9 requirement "R-ACME-01" detail "lhs=active expected=41.0 actual=50.0
   difference=9.0 tolerance=exact"]`, `formulas 2`, exit 1, line 10's `-->` plain text. A checker that looks
   for the closer from the `<` of the opener reads `<!-->` as closed and reports a mismatch where none is
   claimed; one that looks from three characters in does so for `<!--->`; one that looks from five reads
   `<!---->` as open and hides the mismatch.
t. Line 14 → `Formula: sessions_30d = sum(web, app)`, then `<!--` inserted as line 13 and `-->` as line 16
   (block 2's pass/fail line now 14, the wrong formula 15, both inside the comment) → the filler line between
   opener and formula keeps the comment open (0.3): no finding, `formulas 1`, exit 0 (a checker whose comment
   state drops after one inert line evaluates line 15 and reports a `MISMATCH`). Contrast: the same wrong
   formula with `<!--` and `-->` inserted as lines 13 and 14 (the formula now line 16) → the comment closed on
   line 14: `[MISMATCH line 16 requirement "R-ACME-02" detail "lhs=sessions_30d expected=100.0 actual=90.0
   difference=10.0 tolerance=exact"]`, `formulas 2`, exit 1 (a checker whose comment state never closes prints
   exit 0 with `formulas 1`: a fake green). `<!--` alone inserted as line 3 of `G_spec` → every later line
   inert: exit 2 `zero_requirements` (0.6's order puts it before `no_formulas`).
u. Marker forms (`C-DASH-02.formula.json`, 19 cases, and the bulk marker table). Line 9 → the wrong share formula
   `active = sessions_30d * 0.5` after each prefix or decoration 0.4's regex reads as a candidate: `* Formula:`,
   `+ Formula:`, `FORMULA:`, `_Formula:_`, `**Formula**:`, `Formula :` (space before the colon), `Formula:active`
   (none after it), `100. Formula:` (three-digit list number), `٤. Formula:` (U+0664, an Arabic-Indic digit: `\d`
   matches it in a Python `str`), a tab before the marker, and a no-break space (U+00A0) before the marker, after a
   bullet or after a number (`\s` matches it) → each `[MISMATCH line 9 requirement "R-ACME-01" detail "lhs=active
   expected=41.0 actual=50.0 difference=9.0 tolerance=exact"]`, `formulas 2`, exit 1. A marker read narrower (ASCII
   digits or spaces only, one bullet, one letter case) hides the wrong formula and exits 0. Contrast, no candidate
   (`formulas 1`, exit 0, no finding): `-Formula:` (no space after the bullet), `1. See Formula:`, `- 1. Formula:`
   (two prefixes), `> Formula:`, `Formulas:`. The body loses its trailing blanks: `Formula: active = 41` plus three
   spaces and a tab, inserted as line 3 → `[FORMULA_OUTSIDE_REQUIREMENT line 3 requirement null detail "active =
   41"]`, `formulas 2`, exit 1. The bulk table (`test_c_dash_02_bulk_the_marker_*`) puts
   22 marker forms (each a clean formula) beside 14 near misses and a `#### Formula:` header (each with a body that
   cannot parse, so a row read as live shows as `FORMULA_MALFORMED`) in one run: `formulas` 2 plus the 22, no
   finding, exit 0.
v. Where a comment's edge lines and closer sit (`C-DASH-02.formula.json`, 8 cases). Block 2's formula → the wrong
   total `Formula: sessions_30d = sum(web, app)`, a `<!--` line before the block's pass/fail line, and the next
   line `closes the note -->`, `--> and more text` or `a --> b` → the comment closes on that line (the first later
   line holding `-->`, wherever it sits on the line), so the formula after it is live: `[MISMATCH line 16
   requirement "R-ACME-02" detail "lhs=sessions_30d expected=100.0 actual=90.0 difference=10.0 tolerance=exact"]`,
   `formulas 2`, exit 1 (a checker that wants the closer alone on its line, or at the end of one, keeps the comment
   open and exits 0). Line 8 → the baseline text ending `<!--note--> tail` and line 9 → the wrong share formula →
   the comment closes on line 8 and line 9 is live: `[MISMATCH line 9 requirement "R-ACME-01" …]`. The opening
   and closing lines are inert whole: `Formula: web = 59 <!--` with `-->` on the next line, `<!--` with `Formula:
   web = 59 -->` after it, `#### R-ACME-03 · Hidden <!--` with `-->` on the next line, and `<!--` with `####
   R-ACME-03 · Hidden -->` after it → exit 0, `formulas 2`, `requirement_ids` still the two of `G_spec` (a hidden
   formula defines nothing, a hidden header opens no block).
w. Fences against comments (`C-DASH-02.formula.json`, 5 cases). Block 2's wrong total (`Formula: sessions_30d =
   sum(web, app)`) after a fence line, a `<!--` line and a closing fence line → the `<!--` inside the fence opens no
   comment, so the total after the fence is live: `[MISMATCH line 17 requirement "R-ACME-02" detail
   "lhs=sessions_30d expected=100.0 actual=90.0 difference=10.0 tolerance=exact"]`, `formulas 2`, exit 1. The total
   inside a fence that also holds a `-->` line above it → the `-->` changes nothing and the fence still hides the
   formula: no finding, `formulas 1`, exit 0. A fence marker indented four spaces, or carrying an info string
   (```text), toggles as a bare one: the total inside is inert (exit 0, `formulas 1`). Any marker toggles any fence:
   a ``` fence closed by a `~~~` line ends there, so `Formula: web = 59` on line 17 → `[MISMATCH line 17 requirement
   "R-ACME-02" detail "lhs=web expected=60.0 actual=59.0 difference=1.0 tolerance=exact"]`, `formulas 2`, exit 1.
x. Duplicates and malformed candidates (`C-DASH-02.formula.json`, 3 cases). Line 14 → `Formula: active = 41` (the
   lhs of block 1's formula, in another block) → `[DUPLICATE_FORMULA line 14 requirement "R-ACME-02" detail
   "active"]`, `formulas 1`, exit 1. The first formula for a key stands and a later one never replaces it: line 9 → the
   wrong share formula (`active = sessions_30d * 0.5`) and line 10 inserted as the right one (`Formula: active =
   sessions_30d * 0.4 ± 2`) → `[MISMATCH line 9 requirement "R-ACME-01" detail "lhs=active expected=41.0
   actual=50.0 difference=9.0 tolerance=exact", DUPLICATE_FORMULA line 10 requirement "R-ACME-01" detail
   "active"]`, `formulas 2`, exit 1 (a checker where the last formula wins reports no `MISMATCH` here). A malformed
   candidate defines no lhs: line 9 → `Formula: active = sessions_30d ** 0.4` and line 10 inserted as the valid
   formula → `[FORMULA_MALFORMED line 9 requirement "R-ACME-01" detail "active = sessions_30d ** 0.4"]`, no
   duplicate on line 10, `formulas 2`, exit 1.
y. Grammar corners (`C-DASH-02.formula.json`, 15 cases, and the bulk grammar table). Outside the grammar, each
   `[FORMULA_MALFORMED line 9 requirement "R-ACME-01" detail <the body>]`, `formulas 1`, exit 1: `active =
   +sessions_30d * 0.4 ± 2` (no unary plus), `active = min()`, `active = max()`, `active = sum(web, app,)` (trailing
   comma), `sum = sessions_30d` and `active = max * 0.4 ± 2` (a function name as lhs or as a bare key), `_active =
   sessions_30d * 0.4 ± 2` (leading underscore), `active = 41.` and `active = .41 * 100`, `active% =
   sessions_30d`, `active = round(sessions_30d * 0.41, -1)` (negative digits), `active = ٤١` (non-ASCII digits:
   `[0-9]` is ASCII). Inside it: `active = --sessions_30d * 0.5` is two unary minuses → `[MISMATCH line 9 … "lhs=active
   expected=41.0 actual=50.0 difference=9.0 tolerance=exact"]`; `active = sessions_30d * 0.4 + - 2` is a sum with a
   negative 2, never the tolerance sign → `[MISMATCH line 9 … "lhs=active expected=41.0 actual=38.0 difference=3.0
   tolerance=exact"]` (read as `± 2` it passes: exit 0); `active = summary * 0.4 ± 2` reads `summary` as a key, not
   `sum` then `mary` → `[UNKNOWN_KEY line 9 requirement "R-ACME-01" detail "summary"]`, `formulas 2`. The bulk
   table (`test_c_dash_02_bulk_the_grammar_*`) holds 32 bodies the grammar takes (numbers with and without
   exponent, nesting, each function and its arities, round digits, every tolerance form) beside 45 it refuses
   (unary `+`, `**`, `==`, a second `=`, signed or doubled tolerances, empty or comma-faulty argument lists, wrong
   argument counts, negative or fractional round digits, `.5`, `5.`, `1e`, `0x10`, `1_000`, an upper-case key, a bare
   function name, `//`, `%`, a string, a comparison, a comma, non-ASCII digits), interleaved in one run: each taken
   body compares clean at its plain-Python value, each refused one is a `FORMULA_MALFORMED` whose detail is the body.
z. The ordered scan (round 4; R-DASH-02 and R-DASH-03 as commit 7d82081 words them; sub-list `scan_order` of
   `C-DASH-02.formula.json`, 7 entries). Each entry inserts lines after line 13 of `G_spec` and puts the wrong
   total (`Formula: sessions_30d = sum(web, app)`) where line 14's formula stood, now further down; `T(n)` stands
   for `[MISMATCH line n requirement "R-ACME-02" detail "lhs=sessions_30d expected=100.0 actual=90.0
   difference=10.0 tolerance=exact"]`, and "a marker line" for a line of three backticks.
   (1) A closing line opens nothing: `<!--`, then `--> <!--` → the total below is live: `T(16)`, `formulas 2`,
   exit 1 (a checker whose closing line opens the comment again hides the total: exit 0, `formulas 1`).
   (2) A fence marker line inside a comment flips nothing: `<!--`, a marker line, `-->` → `T(17)`, `formulas
   2`, exit 1 (a checker that flips the fence there reads the total as fenced: exit 0, `formulas 1`).
   (3) A marker line that opens a fence opens no comment: a marker line that goes on with a space and `<!--`,
   then `Formula: web = 59`, then a marker line → the fence hides `web = 59` and ends on the third line:
   `T(17)` alone, `formulas 2`, exit 1 (a checker that lets the marker line open a comment as well, or that
   tries rule 4 before rule 2, stays in comment state to end of file: exit 0, `formulas 1`).
   (4) Nor does one that closes a fence: a marker line, `Formula: web = 59`, then a marker line that goes on
   with a space and `<!--` → `T(17)` alone, `formulas 2`, exit 1 (a checker whose closing marker line opens a
   comment: exit 0, `formulas 1`).
   (5) Any blank may stand before a marker: a tab and three backticks, `Formula: web = 59`, then U+00A0 and
   `~~~` → both lines are fence marker lines: `T(17)` alone, `formulas 2`, exit 1. A checker that strips
   spaces only reads neither marker, so `web = 59` is live too: one more finding, `MISMATCH line 15
   requirement "R-ACME-02" detail "lhs=web expected=60.0 actual=59.0 difference=1.0 tolerance=exact"`, and
   `formulas 3`. One that strips the space and the tab, or ASCII whitespace alone, opens the fence and never
   closes it: exit 0, `formulas 1`.
   (6) The same with `\x0c` and `~~~`, `Formula: web = 59`, then U+3000 and three backticks → `T(17)` alone,
   `formulas 2`, exit 1 (ASCII whitespace alone: the fence opens and never closes, exit 0, `formulas 1`;
   spaces only, or the space and the tab: `formulas 3` with the extra `MISMATCH line 15`).
   (7) A fence that never closes runs to end of file: one marker line, no later one → the total on line 15
   and every line below it are inert: no finding, `formulas 1`, exit 0, `requirement_ids` still the two of
   `G_spec` (a checker that drops a fence with no closing line reports `T(15)`, `formulas 2`, exit 1; the
   spec's reading stands, so the checker and the writer hide the same lines, C-DASH-09 w).
   Entries 5 and 6 name four blanks of the 28 and no character that stands for none; (8) and (9) (round 4b
   review) run the rest (fixture `C-DASH-02.scan.json`):
   (8) Every one of the 28 blanks stands before a marker. For a blank X: X and three backticks,
   `Formula: web = 59`, then X and `~~~`, inserted after line 13 → both lines count as marker lines: `T(17)`
   alone, `formulas 2`, exit 1. The test runs it for each of the 28 blanks alone, and once for all 28 in one spec
   (28 such groups in code point order, 84 inserted lines, the wrong total on line 98: `T(98)` alone,
   `formulas 2`, exit 1). A fence test that lacks a blank reads that blank's lines as no markers, so `web = 59`
   goes live there: `formulas 3`, a MISMATCH on the first live line, a DUPLICATE_FORMULA on each later one, then
   the wrong total. The space only, the space and the tab, ASCII whitespace, Unicode's `White_Space` (it lacks
   U+001C to U+001F) and every "all but one blank" reading fail here.
   (9) No other character does. For each marker form (three backticks, `~~~`): a marker line opens a fence;
   inside it, for each probe Y, the line Y followed by the form, then `Formula: web = 59`; a marker line closes
   the fence; the wrong total follows. The probes: every code point of the Basic Multilingual Plane that no blank
   covers (63,457 per form: all but NUL, the surrogates, `\n`, the 28 blanks and the form's own character) and
   sixteen astral code points (the first and the last, and format, tag, variation selector, emoji and private-use
   ones). No probe line makes a marker line, so the fence runs to its closing line: `T(n)` alone, `formulas 2`,
   exit 1. A fence test that counts one more character as a blank (U+FEFF, U+200B, U+180E, or any other) reads
   that probe line as a marker: the fence closes early, `web = 59` goes live and the closing marker line hides
   the wrong total.
   The fixture names every blank by code point (JSON `\u` escapes); the test asserts, before each run, the
   code point that opens each inserted line, so an entry cannot lose its blank to an editor.

**Tautology.** T3 closed: the grammar is an exact language; d and g probe its edges. T2 closed: `sum()`
refused. T13 closed: blocks come from the spec's headers, never from text on the formula line; o and p probe
where a block ends. r–t (round 3) probe the marker's list-number branch and both axes of the comment rule:
where a closer may begin (s) and how long the state lasts (t). u–y (round 3b review) close what the hand-picked
a–q leave: every marker form and near miss (u), the comment's edge lines and closer position (v), fences against
comments (w), the first formula for a key standing (x) and the grammar's corners (y); u and y again as two
one-run tables (37 marker rows, 77 grammar rows). T14 closed: `test_dashboard_match_formula.py` holds a reference
checker written from 0.1–0.6 in other mechanisms than the script's (string steps and a recursive-descent parser in
place of its regexes and token scanner); every r–y case and every table row is asserted against it before the
script runs, and every case runs again under random keys, area id and line offset. T10 closed: each expected
`MISMATCH` detail is plain Python on the record's values (R17), never a call into `dashboard_match.py`.
z (round 4) pins the order of the scan's rules and its blanks: entries 1 to 4 each hold a line that two rules
could claim, 5 and 6 name four blanks of the 28, 7 holds a fence nothing closes; the expected findings come from
the five rules of 0.3 as the test's own reference checker applies them (T14; that reference takes up the ordered
scan from 0.3, never from the script). T14 stood open for the blanks in round 4: a sample the claimant chose (a
tab, U+00A0, U+000C, U+3000), and no entry said that some character stands for no blank, so a fence test built on
`White_Space`, one that lacked U+001C or U+2005, or one that also counted U+FEFF, U+200B or U+180E, read all
seven entries green. Round 4b review closes both ends: z (8) runs every blank alone and together, z (9) every
other code point of the Plane (63,457 per form) and sixteen astral ones. The oracle stays the test's own: the 28
code points of 0.3 transcribed in the test, which must agree with `str.isspace()` and `\s` over all of Unicode
before any run. One sample remains: the astral code points, sixteen of them, picked by kind (`str.isspace()`
names none).

#### C-DASH-03 · The spec names its record and the record's hash; nothing else can
Covers: R-DASH-03

**Predicate.** Stage S counts pin candidates and reports `PULL_UNPINNED`, `PULL_PIN_DUPLICATE` or
`PULL_PIN_MALFORMED` exactly as 0.5 says; with anything but one well-formed pin, stage P does not run (`pull`
and `pull_sha256` `null`, `pulled_at` `null`, `sources []`, `formulas 0`). With one well-formed pin: not
usable → `PULL_MISSING` (line = pin line, detail = resolved path, `pull` = resolved path, `pull_sha256`
`null`); usable but `sha256(bytes) != pinned` → `PULL_HASH_DRIFT` detail `pinned <pinned> actual <actual>`
with `pull_sha256` = actual and stages V, F, M not run (Q1). The checker refuses `--pull` on its command line
(exit 2 usage, no stdout). Restoring a drifted byte restores the baseline output byte for byte. Round 4: a
pin candidate is a live line of 0.3's ordered scan, 0.3's blanks hold in the candidate test and in the
format, and the path resolves by name (R-DASH-03 as commits 7d82081 and 599a8da word it). The verdicts above
stay as they were; the rule that says which lines can hold a pin now has one reading, and l and m pin it.

**Scope.** Pin candidates anywhere in the spec outside inert lines (a pin inside a fence does not count: a
fenced example pin plus a real pin is one pin; a spec whose only pin sits inside a fence is `PULL_UNPINNED`).
Resolution is relative to the spec's directory, never to the cwd.

**Evidence.** E1 + E3; `pull_sha256` compared with the test's own hash of the mutated bytes; whole list; the
drift case run from two different cwds with identical output. For k the test builds the record bytes itself and
asserts the NUL's offset (the file's only NUL, with bytes after it) and its own `data[:8192]` answer before any
run; it first runs the same-size twin (the NUL turned into `x`, or into a space at byte 0, where JSON cannot
open with `x`; re-pinned), which must give the baseline verdict; the entries that keep `G_pull`'s own pin make
0.1's "no hash comparison" observable. A test with no parameters checks every offset k names, so a sub-list
emptied or thinned reads red and never skips.

**Violation.** The checker reads the record a `--pull` flag or an env var names; a drifted record is still
evaluated and passes; an upper-case hash is accepted; a dangling symlink crashes; a pin inside a fenced block
counts; the record's binary probe covers fewer or more than offsets 0 through 8191 (8191 or 8193 bytes, a
window that starts after byte 0, the whole file, none, the spec's alone); a record the probe refused is still
hashed or compared (`PULL_HASH_DRIFT` beside `PULL_MISSING`, a `pull_sha256` reported); a record past the probe
is refused, or hashed over the window instead of the whole file. Round 4: the scan reads a line by another
rule order than 0.3's (a closing line opens a comment again, a fence marker line flips a fence from inside a
comment or opens a comment itself), drops a fence that no later marker line closes, strips fewer blanks than
`str.isspace()` names, or one more character than it names (U+FEFF, U+200B, U+180E, any other), before a fence
marker or at any blank place of the pin line, resolves the pin's path through a link's target, or makes it
absolute where the spec path came relative.

**Check.** `test_dashboard_match.py::test_c_dash_03_*`; for B_f k, `test_dashboard_match_binary.py::test_c_dash_03_*`.
Cases l and m (round 4): `test_c_dash_03_l_*` and `test_c_dash_03_m_*`, in a `test_dashboard_match*.py` file
the claims map lists.
Entries l (8) to l (10) (round 4b review): `test_c_dash_03_l8_*`, `test_c_dash_03_l9_*` and
`test_c_dash_03_l10_*`, in the same kind of file, from the groups `l8_every_blank_stands_in_the_pin_line`,
`l9_no_other_character_stands_in_the_pin_line` and `l10_a_fence_nothing_closes_hides_the_pin` of
`fixtures/known-bad/C-DASH-03.scan.json`; each runs again as a variant. Run m (3) goes in the same
`test_c_dash_03_m_*` test, from the sub-list `path_by_name`.

**B_f (`fixtures/known-bad/C-DASH-03.json`)**
a. Drop line 2 → `[PULL_UNPINNED file spec line null]`, exit 1, `pull null`, `formulas 0`.
b. Repeat line 2 as line 3 → `[PULL_PIN_DUPLICATE line 3]`, `pull null`, `pull_sha256 null`, `formulas 0`.
c. Spec pass/fail: change one byte of `G_pull.json` (`"app": 30` → `"app": 31`) without re-pinning →
   `[PULL_HASH_DRIFT line 2 detail "pinned <H> actual <H2>"]` with `<H2>` computed by the test;
   `pull_sha256 == <H2>`; `pulled_at null`; `sources []`; `formulas 0`; exit 1. Restore the byte → baseline.
d. Line 2 with 63 hex digits → `[PULL_PIN_MALFORMED line 2]`; upper-case hex → same; `sha256=` → same;
   `> pull: sha256:<H>` (no path) → same; an absolute path → same.
e. Path `missing.json` → `[PULL_MISSING line 2 detail <spec_dir>/missing.json normalized]`; a directory →
   same; a dangling symlink → same; a FIFO made with `os.mkfifo` → same, within the test's 20 s timeout.
f. `os.chmod(record, 0)` → `PULL_MISSING` (restored to `0o644` afterwards).
g. `--pull other.json` on the command line → exit 2, usage on stderr, empty stdout.
h. Only pin inside a fence → `PULL_UNPINNED`; a fenced example pin plus line 2 → baseline exit 0.
i. Path `../rec/G_pull.json` with the record there → baseline exit 0 (B_o: `..` allowed).
j. The drift case run with cwd = an unrelated temp dir and with cwd = the spec's dir → identical stdout.
k. Record = `G_pull` with a top-level `"note"` string placed first whose text is `x` repeated, then a NUL,
   then `x`, padded so the NUL's byte offset from the start of the file is exact (an extra key, no finding,
   C-DASH-01 B_o), re-pinned; for offset 0 there is no room for the note: the NUL is the first byte and
   `G_pull`'s one-line JSON follows it (its twin holds a space there, since a record cannot open with `x`).
   NUL at offset 0, 10, 4000 or 8191 → binary under 0.1, so not usable: `[PULL_MISSING line 2 detail <resolved
   path>]`, `pull` = the resolved path, `pull_sha256 null`, `pulled_at null`, `sources []`, `formulas 0`, exit 1,
   the hash never compared. NUL at offset 8192 or 9000 → read whole: `pull_sha256` = the test's hash of those
   bytes, and stage V reports `[PULL_INVALID not_json]` (file = the resolved pull path, line `null`),
   `formulas 0`, exit 1. Two more entries keep `G_pull`'s own pin, so the pin names other bytes than the
   record: the 8191 record → `[PULL_MISSING]` alone, no `PULL_HASH_DRIFT` beside it (not usable, so no hash is
   compared), `pull_sha256 null`; the 8192 record → `[PULL_HASH_DRIFT line 2 detail "pinned <G_pull's hash>
   actual <the test's hash of the record>"]`, `pull_sha256` = that hash, stage V not run. A probe over fewer
   than 8192 bytes reads the 8191 record and answers `not_json` with a hash; a probe over more refuses the 8192
   record as `PULL_MISSING`; one that starts after byte 0 reads the offset-0 record and answers `not_json` with
   a hash. These eight run on their fixture bytes alone, no variant pass (section 5: a variant moves every
   offset). Sub-list `binary_probe`.
l. The ordered scan on the pin side (round 4; R-DASH-03 as commit 7d82081 words it; sub-list `scan_order` of
   `C-DASH-03.json`, 7 entries). `<Z>` is `> pull: G_pull.json sha256:` and 64 zeros, a well-formed pin with
   the wrong hash; "a marker line" is a line of three backticks. Entries 1–5 insert lines between lines 1 and
   2 of `G_spec`, so the real pin moves down, and each must give the baseline (exit 0, `formulas 2`, findings
   `[]`): (1) `<!--`, then `--> <!--` (the closing line opens nothing; a checker that opens the comment again
   finds every later line inert: exit 2 `zero_requirements`); (2) `<!--`, a marker line, `-->` (a checker that
   flips the fence inside the comment: exit 2 `zero_requirements`); (3) a marker line that goes on with a
   space and `<!--`, then `<Z>`, then a marker line (the fence hides `<Z>` and ends; a checker whose marker
   line opens a comment: exit 2 `zero_requirements`); (4) a tab and three backticks, `<Z>`, then U+00A0 and
   `~~~`; (5) `\x0c` and `~~~`, `<Z>`, then U+3000 and three backticks. In 4 and 5 a checker that strips
   spaces only reads `<Z>` as live and reports `[PULL_PIN_DUPLICATE line 5]` with `formulas 0`; one that
   strips ASCII whitespace alone opens the fence and never closes it (exit 2 `zero_requirements`); one that
   strips the space and the tab does the first on 5 and the second on 4. Entries 6 and 7 put odd blanks in
   the pin line itself. (6) Line 2 as `\x0c`, `>`, U+00A0, `pull:`, U+3000, `G_pull.json`, U+2003,
   `sha256:<H>`, U+00A0 → a well-formed pin: baseline exit 0, `formulas 2` (a candidate test that knows the
   space and the tab only, or ASCII whitespace only, sees no pin: `[PULL_UNPINNED]`, exit 1). (7) `G_spec`
   with line 3 inserted as U+2003, `>`, `\x0c`, `pull`, U+00A0, `:` → a second candidate:
   `[PULL_PIN_DUPLICATE line 3]` whose detail is that line stripped, `pull null`, `pull_sha256 null`,
   `formulas 0`, exit 1 (under either narrower candidate test the spec with two pins reads clean: exit 0).
   Entries 6 and 7 name four blanks of the 28 (U+000C, U+00A0, U+2003, U+3000) and no character that stands for
   none; (8) to (10) (round 4b review) run the rest (fixture `C-DASH-03.scan.json`):
   (8) Every one of the 28 blanks stands in the pin line. Run A puts a blank X before `>`, between `>` and
   `pull`, after `pull:`, between the path and `sha256:` and after the hash: one well-formed pin, so the baseline
   (exit 0, `formulas 2`, findings `[]`). Run B puts X before `>`, between `pull` and `:` and after the hash: a
   candidate that fails the format (`pull:` takes no blank before its colon) → `[PULL_PIN_MALFORMED line 2]`,
   detail = the line stripped, `formulas 0`, exit 1. Both runs go once for each blank and once with all 28 blanks
   at each place (code point order; the lone `\r` at the end goes in twice, since 0.1 drops one). A candidate
   test that lacks a blank (the space and the tab only, ASCII whitespace only, all but one) sees no pin in run A:
   `[PULL_UNPINNED]`; a format that lacks one rejects it: `[PULL_PIN_MALFORMED]`. Run B also tells a detail strip
   that knows fewer blanks: it leaves a blank at the detail's edge.
   (9) No other character does. Candidate test, three runs, one per blank place (before `>`, between `>` and
   `pull`, between `pull` and `:`): the real pin stays on line 2 and each probe Y adds one line, `Y> pull:`,
   `>Ypull:` or `> pullY:`. The probes: every code point of the Basic Multilingual Plane that no blank covers
   (63,458 per run, 63,457 for the third, which leaves out `:`) and sixteen astral code points (the first and the
   last, and format, tag, variation selector, emoji and private-use ones). No added line makes a candidate: exit
   0, `formulas 2`, findings `[]`. A candidate test that counts one more character as a blank reads that probe's
   line as a second pin: `[PULL_PIN_DUPLICATE line n]` (n = that line), `formulas 0`, exit 1. Format, three
   places, 21 characters Y: the one candidate `> pull: Y G_pull.json sha256:<H>`,
   `> pull: G_pull.jsonYsha256:<H>` or `> pull: G_pull.json sha256:<H>Y` fails the format →
   `[PULL_PIN_MALFORMED line 2]`, detail = the line, `formulas 0`, exit 1; a format that counts Y as a blank
   reads a well-formed pin: the baseline. The 21: the eleven suspects (U+0001, U+001B, U+007F, U+009F, U+00AD,
   U+180E, U+200B, U+2060, U+2800, U+3164, U+FEFF), a combining mark, a private-use and an unassigned code point
   (U+0301, U+E000, U+0378), and seven ordinary ASCII characters (`a`, `0`, `-`, `<`, `!`, `#`, `|`). Path:
   `> pull: x`, a pack, then `G_pull.json sha256:<H>`; one pack holds 71 control, format and invisible code
   points (the suspects and their kin), the other every code point of the Plane that no blank covers but NUL, the
   surrogates, `\n` and `/` (63,457) plus the sixteen astral ones → `[PULL_MISSING line 2]`, detail = the
   resolved path, `formulas 0`, exit 1 (the long path outruns the file system's name limit and still reads
   `PULL_MISSING`); a format that counts any one of them as a blank splits the path there and reads
   `[PULL_PIN_MALFORMED line 2]`.
   Two limits of (9), stated here. First, the format's three places take 21 characters and no more: a place holds
   one character per run, so a pack cannot cover it, and 3 × 63,000 runs would take hours. A format test that
   counts a whole category as blank (every control character, every format character, `not c.isprintable()`)
   shows in the sample; one that counts a single code point outside it does not. The candidate places and the
   path interior cover the whole Plane. Second, a format test that alone counts one more character as a blank
   before `>` or between `>` and `pull` changes no output for any input: only lines the candidate test let in
   reach the format, and the candidate test decides those two places first. No test tells it from the script; the
   same character in the candidate test shows in the candidate runs.
   (10) A fence nothing closes hides the pin: `G_spec` with its pin (line 2) deleted, then a marker line and the
   pin after its last line → the marker line has no closing line, so the fence runs to the end of the file (rule
   3) and hides the pin: `[PULL_UNPINNED]` (no line, any detail), `formulas 0`, exit 1, `pull null` (a checker
   that drops a fence with no closing line reads the pin live: the baseline, exit 0).
   The fixture names every blank by code point; each entry also runs as a variant (0.8).
m. The path resolves by name (round 4; R-DASH-03 as commit 599a8da words it; 0.5 held `normpath` before
   that commit, and this case makes the rule observable on any machine). The test builds `a/real/` holding
   `G_spec` with pin path `../rec/G_pull.json`, `b/rec/G_pull.json` holding the record, and the symlink
   `b/link` → `a/real`; no `a/rec/` exists. `--spec b/link/spec.md` → baseline exit 0, `formulas 2`, `pull`
   = `b/rec/G_pull.json` under the test's folder, the text `os.path.normpath` gives for the spec path as
   passed. `--spec a/real/spec.md`, the same bytes → `[PULL_MISSING line 2]`, detail and `pull` =
   `a/rec/G_pull.json` under the test's folder, `formulas 0`, exit 1. A third run (round 4b review) passes
   `--spec b/link/spec.md` as a relative path, with the test's folder as the working directory → the baseline
   again, `pull` = `b/rec/G_pull.json` as a relative path, the text `os.path.normpath` gives for the spec path as
   passed. A checker that resolves through `os.path.realpath` answers `PULL_MISSING` for all three. One that
   makes the resolved path absolute (`os.path.abspath`) reads as the claim says on the first two, which pass
   absolute paths, and shows an absolute `pull` on the third. The locked tests kill the `realpath` fault only
   where the test's temp folder itself sits behind a link (then `pull` differs as text); here the test builds the
   link itself. Sub-list `path_by_name` of `C-DASH-03.json`, no variant pass (the folders matter, not the lines).

**Tautology.** T9 closed: the hash comes from the bytes the checker reads, never from the caller. T13
closed: scope from the spec. T8 closed: a changed record turns the gate red at once (c). l and m (round 4):
each expected verdict follows from 0.3's five rules and 0.5's by-name path, worked out by the test from the
entry's own lines and folders, never from the checker's answer.
Round 4b review, l: entries 6 and 7 name four blanks of the 28 and no character that stands for none (T14, a
sample the claimant chose), so a candidate test that lacked U+001C or U+2005, or that also counted U+FEFF, U+200B
or U+180E, read all seven entries green, and no entry hid the pin behind a fence nothing closes. l (8) to l (10)
close that: each blank alone and together at every place of the pin line, every other code point at the three
candidate places and inside the path, and the unclosed fence. A sample remains at the format's three places (21
characters) and among the astral code points (sixteen); l (9) says so. The oracle stays the test's own: the 28
code points of 0.3 transcribed in the test, which must agree with `str.isspace()` and `\s` over all of Unicode
before any run, and a reference that reads the pin in plain Python with the blank sets as parameters and checks
itself against 0.5's two regexes. Round 4b review, m: the first two runs passed absolute spec paths, so a
resolver that made the path absolute read both green; run (3) passes the path relative and expects a relative
`pull`.

#### C-DASH-04 · Age comes from `pulled_at` against a stated or system now, and only that
Covers: R-DASH-04

**Predicate.** With V parsed and `pulled_at` a string, stage F reports `PULL_TIME_INVALID` (`unparsable`,
`no_offset`, `future`) or `PULL_STALE` (`age_hours=<repr> max_age_hours=<repr>`) exactly as 0.6 says, and
nothing when the record is fresh. `max_age` defaults to `24.0`; `--max-age` accepts any finite non-negative
decimal; a negative value, `nan`, `inf` or a non-number exits 2 with usage and no stdout. `--now` must parse
with an offset, else exit 2 usage (Q4). Offsets are honoured (`+05:30` equals the matching `Z` instant). F
runs whenever its gate holds, also when M runs; its findings join the list. Without `--now` the clock is a
true UTC instant (0.6): with `TZ` set to a zone 14 hours east or 6 hours west of Greenwich in the checker's
environment, a record pulled 23.5 h before the test's own UTC now is fresh and one pulled 24.5 h before is
`PULL_STALE`, and the reported age lies between the ages the test computes from its own clock before and
after the run.

**Scope.** `pulled_at` from the pinned record only; `now` from `--now` or the system clock, never from the
record, a file, env or the process's time zone (`TZ` moves the wall clock, never the instant).

**Evidence.** E1 + E3; the test computes ages with `datetime` itself; the exact `repr` of the age asserted.

**Violation.** `--now` 25 hours later passes; `--max-age -1` exits 0; a future `pulled_at` reads as fresh;
an offset-less `pulled_at` is treated as UTC; `--max-age 0` accepts a one-second-old record; without `--now`
the checker stamps the local wall time as UTC, so east of Greenwich a 23.5 h record reads stale and west of
it a 24.5 h record reads fresh.

**Check.** `test_dashboard_match.py::test_c_dash_04_*`.

**B_f (`fixtures/known-bad/C-DASH-04.json`)**
a. Spec pass/fail: `--now 2026-11-11T16:04:05Z` (25.0 h) → `[PULL_STALE "age_hours=25.0
   max_age_hours=24.0"]`, exit 1; M still ran (`formulas 2`).
b. `--now 2026-11-11T14:04:05Z` (23.0 h) → baseline exit 0.
c. `--now 2026-11-11T15:04:06Z` (24 h + 1 s) → `PULL_STALE "age_hours=24.00027777777778 max_age_hours=24.0"`.
d. `--now 2026-11-11T15:04:05Z` (exactly 24.0 h) → no finding (`>`, not `>=`).
e. `--max-age 0 --now 2026-11-10T15:04:05Z` → exit 0; `--max-age 0 --now 2026-11-10T15:04:06Z` → `PULL_STALE
   "age_hours=0.0002777777777777778 max_age_hours=0.0"`.
f. `--max-age -1` → exit 2, stderr holds `usage`, stdout empty; `--max-age abc`, `--max-age nan`,
   `--max-age inf` → same.
g. `--now 2026-11-10T15:04:04Z` (one second before `pulled_at`) → `[PULL_TIME_INVALID "future"]`.
h. `pulled_at` `"2026-11-10T15:04:05"` → `PULL_TIME_INVALID "no_offset"`; `"yesterday"` → `"unparsable"`;
   `"2026-11-10 15:04:05Z"` (space separator) → `"unparsable"`; `pulled_at` `20261110` (a number) →
   `PULL_INVALID "pulled_at"` and no F finding (F's gate fails).
i. `pulled_at` `"2026-11-10T20:34:05+05:30"` with `G_now` → no finding (same instant as the baseline);
   `"2026-11-10T15:04:05.250000Z"` → no finding.
j. `--now 2026-11-10T16:00:00` (no offset) → exit 2 usage, empty stdout (Q4).
k. No `--now`, `pulled_at` `2001-01-01T00:00:00Z` → `PULL_STALE` with `max_age_hours=24.0` and
   `age_hours` above `200000` (range only: the system clock is not an oracle); `2999-01-01T00:00:00Z` →
   `PULL_TIME_INVALID "future"`.
l. `--max-age 0.5 --now 2026-11-10T15:34:06Z` → `PULL_STALE`; `--now 2026-11-10T15:34:05Z` → none.
m. Record with `"max_age_hours": 48`, `"max_age": 48` and `"now": "2026-11-10T16:00:00Z"` added at top level,
   `--now 2026-11-11T16:04:05Z` → `[PULL_STALE "age_hours=25.0 max_age_hours=24.0"]`, exit 1, as in a (the
   age limit and now never come from the record).
n. No `--now`; the checker run with `TZ=Pacific/Kiritimati` (+14:00) and again with `TZ=America/Chicago`
   (−06:00, or −05:00 in summer) in its environment, the test first proving the zone is known to the machine
   (a subprocess under that `TZ` reports that offset; an unknown zone falls back to UTC and would prove
   nothing). `pulled_at` = the test's own `datetime.now(timezone.utc)` (floored to the second) minus 23.5 h →
   exit 0, no finding; minus 24.5 h → `[PULL_STALE "age_hours=<a> max_age_hours=24.0"]`, exit 1, with `<a>`
   between the age the test computed before the run and the one it computed after; the same four verdicts
   under either zone. A default `now` of `datetime.now().replace(tzinfo=timezone.utc)` reads the 23.5 h
   record stale under +14:00 (age 37.5 h) and the 24.5 h record fresh under −06:00 (age 18.5 h). The
   fixture's `true_utc_default` sub-list names the zones, their offsets and the two distances.

**Tautology.** T8 closed: freshness is measured against a clock, with the default path proven by k and n (n
pins the clock to the UTC instant: a local wall time stamped UTC fails east of Greenwich on the fresh record
and west of it on the stale one). T3 closed: the boundary is `>`, probed one second each side (c, d, e).

#### C-DASH-05 · Every formula is evaluated as IEEE double and compared exactly as stated
Covers: R-DASH-05

**Predicate.** For each formula (0.4) stage M evaluates and compares exactly as 0.4 says: `UNKNOWN_KEY`,
`FORMULA_ERROR zero_division`, `FORMULA_ERROR overflow`, or the comparison with absolute, relative or exact
tolerance and one `MISMATCH` with the five-part detail on a miss. `round` is half to even. Relative tolerance
on `lhs == 0` passes only `result == 0`. Each formula yields at most one finding, and every formula is
evaluated (a finding on one never skips another). A divisor of `-0.0` is a zero divisor. A number literal that
`float` turns into `inf` (`1e400`), in the expression or as the tolerance, is an `inf` value like any other, so
`overflow`, and an `inf` that a later step would absorb (`min(1e200 * 1e200, 41)`, `1 / (1e200 * 1e200)`) still
counts. The sign of a zero result is IEEE's and shows in the detail (`-0` and `0 * -1` are `-0.0`; `round(x)` is
an integer round, `round(x, n)` a float round).

**Scope.** All formulas in blocks, document order; all values from the pinned record.

**Evidence.** E1 + E3; expected `repr` strings computed by the test with the same plain-Python arithmetic
(`repr(abs(41 - 100 * 0.4))` is `1.0`).

**Violation.** `± 0.5` passes for difference 1.0; `round(2.5)` gives 3; `sessions_30d / 0` crashes; a missing
key reads as 0; relative tolerance is taken against `result` instead of `lhs`; `100 == 100.5` under exact; `0 / 0`
reads as 0.0 or is skipped; `41 + 1 / (1e200 * 1e200)` passes at 41.0 (the overflow checked on the final value
only); `± 0` reads as exact; a finding on one formula stops the next from being compared.

**Check.** `test_dashboard_match.py::test_c_dash_05_evaluation_and_comparison_as_stated` (cases a–m);
`test_dashboard_match_formula.py::test_c_dash_05_n_*` to `…_v_*` (cases n–v, from
`fixtures/known-bad/C-DASH-05.formula.json`), and
`test_c_dash_02_and_c_dash_05_round_3_hold_for_any_keys_area_and_line_offset` (every n–v case again under random
value keys, area id and blank lines above the title).

**B_f (`fixtures/known-bad/C-DASH-05.json` for a–m, `fixtures/known-bad/C-DASH-05.formula.json` for n–v)**
a. Spec pass/fail: `± 2` → exit 0; `± 0.5` → `[MISMATCH line 9 requirement "R-ACME-01" detail "lhs=active
   expected=41.0 actual=40.0 difference=1.0 tolerance=0.5"]`, exit 1, `formulas 2`.
b. Spec pass/fail: `Formula: active = sessions_30d / 0` → `[FORMULA_ERROR line 9 "zero_division"]`,
   `formulas 2`, exit 1, no traceback.
c. `Formula: active = 1e200 * 1e200` → `FORMULA_ERROR "overflow"`; `Formula: active = 1e400` (a literal the
   grammar accepts and `float` turns into `inf`) → `"overflow"`.
d. `Formula: active = sessions_30d * missing_key` → `[UNKNOWN_KEY "missing_key"]`; `Formula: ghost =
   sessions_30d` → `[UNKNOWN_KEY "ghost"]`; `Formula: ghost = other_ghost` → `"ghost"` (lhs first).
e. `Formula: active = sessions_30d * 0.41` (exact) → `100 * 0.41 == 41.0`, exit 0 (B_o); `Formula: active =
   41.0000001` → `MISMATCH … "tolerance=exact"`, `difference=1.0000000116860974e-07` as the test's `repr`.
f. `Formula: active = sessions_30d * 0.4 ± 2%` → `1.0 <= 0.02 * 41` is false → `MISMATCH … "tolerance=2%"`;
   `± 3%` → `1.0 <= 1.23` → exit 0.
g. `Formula: active = round(2.5) + round(3.5) + 35` → `41.0`, exit 0 (half-up gives 42 → RED); `Formula: web =
   round(60.5)` → `60.0`, exit 0; `Formula: web = round(0.125, 2) * 500` → `60.0`, exit 0.
h. Record with `"zero": 0` added: `Formula: zero = sessions_30d - 100 ± 5%` → exit 0; `Formula: zero =
   sessions_30d - 99 ± 5%` → `MISMATCH "lhs=zero expected=0.0 actual=1.0 difference=1.0 tolerance=5%"`.
i. Both formulas wrong (`± 0.5` on line 9, `sum(web, app)` on line 14) → two `MISMATCH` findings ordered by
   line, `formulas 2`.
j. `Formula: active = -(-sessions_30d) * 0.4 ± 2` → exit 0 (unary minus); `Formula: active = abs(0 -
   sessions_30d) * 0.4 ± 2` → exit 0; `Formula: active = min(sessions_30d, 41)` → exit 0.
k. `Formula: active = sessions_30d * 0.431 ± 5%` → `abs(41 - 43.1)` is `2.1000000000000014`, above `5 / 100 *
   abs(41)` → `[MISMATCH line 9 "lhs=active expected=41.0 actual=43.1 difference=2.1000000000000014
   tolerance=5%"]`, exit 1 (5 % of `result` would pass). B_o: `* 0.39 ± 5%` → `2.0 <= 5 / 100 * abs(41)`,
   exit 0 (5 % of `result` would fail).
l. Record `"active": -41`, `Formula: active = -sessions_30d * 0.4 ± 5%` → `1.0 <= 5 / 100 * abs(-41)`, exit 0
   (a signed `t / 100 * lhs` is negative and fails).
m. `Formula: active = sessions_30d * 4.1 / 10` (exact) → `40.99999999999999`, `!= 41.0` yet within
   `isclose(rel_tol=1e-9)` → exit 0 (`==` gives a `MISMATCH`).
n. `Formula: active = 0 / 0` → `[FORMULA_ERROR line 9 "zero_division"]`, `formulas 2`, exit 1: a zero
   divisor is the error whatever the dividend (a checker that returns `0.0` for `0 / 0`, or skips the
   formula, reports no error here and prints exit 0 whenever the lhs is 0, a fake green). Record with
   `"zero": 0` and `"nil": 0` added, re-pinned: `Formula: zero = zero / nil` → `[FORMULA_ERROR line 9
   "zero_division"]`; `Formula: zero = nil / zero ± 5%` → the same (no comparison runs, so no tolerance can
   pass it); each `formulas 2`, exit 1.
o. `Formula: active = sessions_30d / (web - 60)` → `[FORMULA_ERROR line 9 "zero_division"]` (a divisor that
   evaluates to zero, not a literal zero); `Formula: active = sum(1, 0 / 0)` → the same (the error inside a
   function argument surfaces, never summed away). Each `formulas 2`, exit 1, no traceback.
p. Grouping and precedence (`C-DASH-05.formula.json`, 6 cases: a clean line and a wrong one for each rule, so a
   checker that groups or ranks the other way prints the other verdict). `a - b - c + d` groups left: `Formula:
   active = sessions_30d - web - app + 31` → `((100 - 60) - 30) + 31` is `41.0`, exit 0 (right grouping gives 101.0);
   ending `+ -29` instead → `[MISMATCH line 9 requirement "R-ACME-01" detail "lhs=active expected=41.0
   actual=-19.0 difference=60.0 tolerance=exact"]` (right grouping reads 41.0 and hides it). `a / b / c * d` groups
   left: `active = sessions_30d / 10 / 10 * 41` → `41.0`, exit 0 (right grouping gives 4100.0); `* 0.41` instead →
   `[MISMATCH line 9 … "lhs=active expected=41.0 actual=0.41 difference=40.59 tolerance=exact"]`. `*` and `/` bind
   tighter than `+`: `active = 1 + web / 3 * 2` → `41.0`, exit 0 (equal precedence gives 40.67); `1.5 + web / 3 *
   2` → `[MISMATCH line 9 … "lhs=active expected=41.0 actual=41.5 difference=0.5 tolerance=exact"]`. Each `formulas 2`.
q. `sum` adds left to right (`C-DASH-05.formula.json`, 2 cases). `Formula: active = sum(1e16, 1, 1) - 1e16 + 41` →
   `(1e16 + 1) + 1` is `1e16` in doubles, so the formula reads `41.0`, exit 0 (an exact sum, a compensated one such as
   Python 3.12+'s built-in `sum` over floats, or `a + (b + c)` reads 43.0); ending `+ 39` instead → `[MISMATCH
   line 9 … "lhs=active expected=41.0 actual=39.0 difference=2.0 tolerance=exact"]` (those readings give 41.0 and
   hide it). `formulas 2`.
r. The first absent key (`C-DASH-05.formula.json`, 4 cases). `Formula: active = zebra_key + mango_key` →
   `[UNKNOWN_KEY line 9 requirement "R-ACME-01" detail "zebra_key"]` (the first in reading order, not the
   alphabetical first); `Formula: zeta_ghost = alpha_ghost` → `"zeta_ghost"` (the lhs comes first); `Formula:
   active = max(sessions_30d, zebra_key) - mango_key` → `"zebra_key"` (left to right through a function and past
   it); `Formula: active = 1 / 0 + zebra_key` → `UNKNOWN_KEY "zebra_key"`, not `zero_division` (an absent key means
   no evaluation; a checker that evaluates first meets the zero divisor before it looks at the key). Each `formulas
   2`, exit 1.
s. Tolerance edges, basis and labels (`C-DASH-05.formula.json`, 13 cases). Exact: `Formula: active = 41.00000002` →
   inside `isclose(rel_tol=1e-9)`, exit 0 (a tighter band reports a `MISMATCH`); `41.00000005` → `[MISMATCH line 9 …
   "lhs=active expected=41.0 actual=41.00000005 difference=4.999999703159119e-08 tolerance=exact"]`; record with
   `"zero": 0`, `Formula: zero = 1e-10` → `[MISMATCH line 9 … "lhs=zero expected=0.0 actual=1e-10 difference=1e-10
   tolerance=exact"]` (`abs_tol=0`: no absolute floor). Absolute `<=`: `Formula: active = sessions_30d * 0.4 ± 1` →
   `abs(41.0 - 40.0) <= 1`, exit 0 (a strict `<` reports a `MISMATCH`). A zero tolerance is a tolerance, not
   `exact`: `Formula: active = 41.00000002 ± 0` → `[MISMATCH line 9 … "lhs=active expected=41.0
   actual=41.00000002 difference=2.000000165480742e-08 tolerance=0"]`; `± 0%` → the same with `tolerance=0%` (a
   falsy-zero check reads `exact` and passes both). The label is the token as written: `Formula: active =
   sessions_30d * 0.5 ± 2.50`, `± 5.0%`, `± 1e0` → `… actual=50.0 difference=9.0 tolerance=2.50` (`5.0%`, `1e0`),
   never `2.5`, `5%`, `1`. The relative limit is `t / 100 * abs(lhs)`, in that order and against `lhs`:
   `Formula: active = app - 1.3 ± 30%` → difference `12.3` is above `30 / 100 * 41` (`12.299999999999999`) → `[MISMATCH
   line 9 … "lhs=active expected=41.0 actual=28.7 difference=12.3 tolerance=30%"]` (`t * abs(lhs) / 100` is `12.3` and
   passes it); `Formula: active = sessions_30d * 0.5 ± 20%` → `9.0 > 20 / 100 * 41` is a `MISMATCH … tolerance=20%` (20 % of the
   larger side, 50, is 10 and passes it); `Formula: active = app + 3 ± 20%` → `8.0 <= 8.2`, exit 0 (20 % of the result,
   33, is 6.6 and fails it); record `"active": 125`, `Formula: active = -42 ± 133.6%` → difference `167.0` is above
   `133.6 / 100 * 125` (`166.99999999999997`) → `[MISMATCH line 9 … "lhs=active expected=125.0 actual=-42.0
   difference=167.0 tolerance=133.6%"]` (`133.6 * 0.01 * 125` is `167.0` and passes it). Each `formulas 2`.
t. Errors and non-finite steps (`C-DASH-05.formula.json`, 12 cases). A divisor of negative zero is a zero divisor:
   `Formula: active = sessions_30d / -0` and `… / (0 * -1)` → `[FORMULA_ERROR line 9 "zero_division"]`. Overflow at
   each operator: `1e308 + 1e308`, `-1e308 - 1e308`, `1e308 / 0.1`, `sum(1e308, 1e308)` → `[FORMULA_ERROR line 9
   "overflow"]` (c holds the `*` form). An intermediate that no later step can undo still counts: `41 + 1 / (1e200 *
   1e200)` (the division turns `inf` into `0.0`, so a check of the final value alone reads `41.0` and passes) and
   `min(1e200 * 1e200, 41)` (`min` turns it into `41.0`) → `"overflow"`. A number literal that `float` turns into `inf`
   is such a value, alone or hidden: `active = 1e400` (as c), `min(1e400, 41)`, `41 + 1 / 1e400` → `"overflow"`. The
   tolerance is a number literal too: `Formula: active = sessions_30d * 0.5 ± 1e400` → `"overflow"` (an infinite
   tolerance never passes every value; 0.4 names no tolerance literal, this is its reading of "every number
   literal becomes a float" and "any non-finite value is `overflow`"). Each `formulas 2`, exit 1, no traceback.
u. A finding never skips another formula (`C-DASH-05.formula.json`, 4 cases). Line 9 → `Formula: active = zebra_key
   * 0.4` (`UNKNOWN_KEY`), `Formula: active = sessions_30d / 0` (`zero_division`), `Formula: active = 1e200 *
   1e200` (`overflow`) or `Formula: active = sessions_30d * 0.5` (`MISMATCH`), and block 2's `Formula:
   sessions_30d = sum(web, app)` left on line 14 → line 9's finding, then `[MISMATCH line 14 requirement
   "R-ACME-02" detail "lhs=sessions_30d expected=100.0 actual=90.0 difference=10.0 tolerance=exact"]`, `formulas 2`,
   exit 1 (a checker that compares nothing after a finding of that kind prints one finding; i holds two
   `MISMATCH`es only).
v. The sign of a zero result shows in the detail (`C-DASH-05.formula.json`, 4 cases). `Formula: active = -0` →
   `[MISMATCH line 9 requirement "R-ACME-01" detail "lhs=active expected=41.0 actual=-0.0 difference=41.0
   tolerance=exact"]` (unary minus is IEEE: `0 - x` would print `actual=0.0`); `Formula: active = 0 * -1` → the
   same `actual=-0.0`; `Formula: active = round(-0.4)` → `actual=0.0` (`round(x)` is `float(round(x))`, Python's
   integer round); `Formula: active = round(-0.4, 0)` → `actual=-0.0` (`round(x, n)` is a float round). Each
   `formulas 2`, exit 1.

**Tautology.** T3 closed by the boundary cases (e, f, h). T15 closed: the arithmetic is the Python
semantics the spec names, and the test's oracle is plain Python computed on its own (R17). n and o (round 3)
close the one hole in `zero_division` that the literal `/ 0` of b cannot see: a zero over a zero, pulled or
computed. p–v (round 3b review) close what a–o leave: each rule is a clean line and a wrong one
where the fault's reading, computed in plain Python in the test, gives the other verdict: grouping and
precedence (p), the order of a sum's additions (q), which absent key is named (r), the tolerance's edges, basis,
operator order and label (s), a negative-zero divisor and an overflow at any step or in any literal, hidden or not
(t), a finding on one formula leaving the next compared (u), the sign of a zero result (v). T14 closed as in
C-DASH-02: the reference checker in `test_dashboard_match_formula.py` gives its verdict for every n–v case before
the script runs, and each case runs again under random keys, area id and line offset; each expected `MISMATCH`
detail is plain Python on the record's values.

#### C-DASH-06 · Exit says what happened: 0 only after at least one clean comparison
Covers: R-DASH-06

**Predicate.** Exit 2 with `{"ok": false, "exit": 2, "error": "<token>: <detail>"}` and nothing else on
stdout when the spec is missing (`spec_missing`), unreadable (`spec_unreadable`), binary (`spec_binary`), has
no requirement definition (`zero_requirements`) or has no formula candidate (`no_formulas`); exit 2 with usage
on stderr and empty stdout for a refused command line. Exit 1 whenever `findings` is non-empty, however many
formulas passed. Exit 0 iff `findings == []` and `formulas >= 1`. `ok` equals `exit == 0`; a run that printed
`"ok": true` has `findings == []`. No environment variable, config file or flag changes a code, removes a
finding or turns a finding into a warning.

**Scope.** Every run; every exit path.

**Evidence.** E1 + E3; stdout parsed; stderr captured. For the env case the test sets a sweep of plausible
names (`DASH_MATCH_IGNORE`, `TRUTH_LOOP_TOLERANCE`, `DASH_MAX_AGE`, `NO_COLOR`, `PYTHONWARNINGS`) and plants
`dashboard_match.toml`, `dashboard_match.json` and `.dashboard-match.toml` beside the spec, beside the script
and in the cwd, expecting stdout byte-identical to the clean run. For j the test builds the spec bytes itself and
asserts the NUL's offset (the file's only NUL, with bytes after it), that exactly the two named lines differ
from `G_spec`, and its own `data[:8192]` answer before any run; it first runs the same-size twin (the NUL
turned into `x`), which must give the baseline verdict with the third id. The header after the NUL makes
"parsed whole" observable: a parse that stops at byte 8192 reports two ids. A test with no parameters checks
every offset j names, so a sub-list emptied or thinned reads red and never skips.

**Violation.** A spec with no formula exits 0 with `formulas 0`; a stale record with two matching formulas
exits 0 "because the numbers match"; `ok: true` beside a `MISMATCH`; a config file beside the spec lowers
`MISMATCH` to a warning; `-h` prints JSON with `ok: true`; the spec's binary probe covers fewer or more than
offsets 0 through 8191 (8191 or 8193 bytes, a window that starts after byte 0, the whole file, none, the
record's alone); a spec past the probe is hashed over the window, or parsed over the window only (a
requirement after the NUL goes missing).

**Check.** `test_dashboard_match.py::test_c_dash_06_*` (for B_f j, `test_dashboard_match_binary.py::test_c_dash_06_*`);
the shared `parse()` helper asserts the exit/`ok` cross-check on every case of every fixture file.

**B_f (`fixtures/known-bad/C-DASH-06.json`)**
a. Spec pass/fail: `G_spec` without lines 9 and 14 → exit 2, `error` starts `no_formulas`, exactly three
   keys, nothing else on stdout.
b. `G_spec` with both `####` headers turned into plain text (`R-ACME-01 · …` without `#`) → exit 2
   `zero_requirements` (checked before `no_formulas`, although the two candidates are now outside blocks).
c. Missing spec path → `spec_missing`; a directory → `spec_unreadable`; `os.chmod(spec, 0)` →
   `spec_unreadable`; a NUL byte at offset 10 → `spec_binary`.
d. Spec pass/fail: `--max-age -1` → exit 2, stderr holds `usage`, stdout is `b""`; `--bogus` → same;
   `-h` → same; no `--spec` → same; `--spec a --spec b` → same.
e. Stale record (`--now` 25 h later) with both formulas matching → exit 1, `[PULL_STALE]`, `ok false`,
   `formulas 2`.
f. Only candidate malformed (line 9 → `Formula: active = sum()`, line 14 removed) → exit 1
   `[FORMULA_MALFORMED]`, `formulas 0` (not exit 2: a candidate existed).
g. Only candidate outside every block (lines 9 and 14 removed, `Formula: active = 41` inserted at line 3) →
   exit 1 `[FORMULA_OUTSIDE_REQUIREMENT]`, `formulas 0`.
h. Env sweep + planted config files on the baseline and on case e → stdout byte-identical to the clean runs.
i. Cross-check on every case in every `C-DASH-NN.json`: `ok == (exit == 0)`; `exit == 0` implies
   `findings == []` and `formulas >= 1`; `exit == 1` implies `findings != []`.
j. `G_spec` with line 17 → `- ` then `x` repeated, a NUL, then `x.`, padded so the NUL's byte offset from the
   start of the file is exact; for offset 0 the NUL is instead the first byte of line 1, ahead of `# Sessions
   board — spec` (its twin holds `x` there). Every case also turns line 20 into `#### R-ACME-03 · Closing
   note`, a whole line after the NUL (one more requirement id, no formula, no finding). NUL at offset 0, 4000
   or 8191 → exit 2 `spec_binary`, three keys. NUL at offset 8192 or 9000 → not binary (0.1): the baseline
   verdict, exit 0, `formulas 2`, `requirement_ids ["R-ACME-01", "R-ACME-02", "R-ACME-03"]` (the whole file was
   parsed, the header after the NUL included), `spec_sha256` = the test's hash of the raw bytes, NUL included.
   A probe of fewer than 8192 bytes reads the 8191 spec as text and exits 0; one of more refuses the 8192 spec;
   one that starts after byte 0 reads the offset-0 spec as text and exits 0; a parse that stops at byte 8192
   reports two ids. These five run on their fixture bytes alone, no variant pass (section 5). Sub-list
   `binary_probe`.

**Tautology.** T2 closed: `formulas >= 1` is required for exit 0 (loophole 28, vacuous PASS). R1: every
"could not check" path is 2, never 0. T1 closed: the exit varies across cases a–g.

#### C-DASH-07 · The JSON names the bytes it judged and every finding carries its anchor
Covers: R-DASH-06, R-DASH-07

**Predicate.** On exit 0 or 1 stdout is exactly one JSON object with exactly the eleven keys of 0.6: `spec`
= the `--spec` argument as given (a relative argument stays relative); `spec_sha256` = sha256 of the spec's
raw bytes on disk; `pull` and `pull_sha256` per 0.5; `pulled_at`, `sources`, `formulas`, `requirement_ids`
per 0.6; every finding has exactly the five keys with the anchors of 0.6; findings are sorted by
`(file rank, line or 0, code, detail)`; nothing precedes or follows the object (`json.loads` of the whole
stdout succeeds; stdout ends with exactly one `\n`). Line numbers count `\n` terminators only (0.1): U+2028,
U+2029, U+0085, `\x0b`, `\x0c`, `\x1c`–`\x1e` or a `\r` not followed by `\n` inside a line leaves it one line,
so a finding after such a character carries its un-shifted line.

**Scope.** Every exit 0/1 run of the checker.

**Evidence.** E1 + E3: `set(out) == {eleven}`; each finding's key set; `spec_sha256 ==
hashlib.sha256(open(spec, "rb").read()).hexdigest()` computed by the test; the order asserted against a
hand-written expected list, not only against `sorted()`.

**Violation.** `spec_sha256` hashes the decoded text, not the bytes (differs on CRLF or an invalid byte);
findings carry a sixth key `severity`; a `MISMATCH` on line 14 precedes one on line 9; a record finding
carries `line: 0` instead of `null`; two JSON objects on stdout (a progress line, then the result); a
`MISMATCH` on line 9 is reported at line 13 because a U+2028 inside line 8 was read as a line break.

**Check.** `test_dashboard_match.py::test_c_dash_07_*`.

**B_f (`fixtures/known-bad/C-DASH-07.json`)**
a. Baseline: key set exact; `requirement_ids == ["R-ACME-01", "R-ACME-02"]`; `spec` equals the relative
   argument the test passed; `pull == os.path.normpath(os.path.join(os.path.dirname(spec), "G_pull.json"))`;
   `pull_sha256 == <H>`.
b. Spec saved with CRLF endings and one `\xff` byte inside line 17 → `spec_sha256` equals the test's hash of
   those raw bytes; `Formula…\r` still parses; exit 0.
c. Both formulas wrong plus a stale record → findings in the order `MISMATCH line 9`, `MISMATCH line 14`,
   `PULL_STALE` (file rank 1); any other order fails.
d. Source 0 with `"read_only": false` and `"tool": ""` → `PULL_NOT_READONLY "sources[0]"` before
   `SOURCES_UNNAMED "sources[0]: tool"` (same line `null`, sorted by code).
e. Every record finding has `line` JSON `null`, `requirement` `null`, `file` = the resolved pull path.
f. `FORMULA_OUTSIDE_REQUIREMENT` at line 3 → `requirement null`, `line 3`; a `MISMATCH` on line 14 →
   `requirement "R-ACME-02"`.
g. A sixth key in any finding or a twelfth top-level key fails (exact set equality by the shared `parse()`
   helper on every case of every fixture file).
h. `stdout.count(b"\n") == 1`, `stdout.endswith(b"\n")`, `json.loads(stdout)` succeeds (a `checking…`
   progress line on stdout fails the parse).
i. `spec` given as an absolute path → echoed absolute; given as `./G_spec.md` → echoed `./G_spec.md`.
j. Line 9 → `Formula: active = sessions_30d * 0.5` and line 14 → `Formula: sessions_30d = sum()` → `MISMATCH
   line 9` before `FORMULA_MALFORMED line 14` (line before code, although `F` sorts before `M`), `formulas 1`.
k. Line 9 → `Formula: active = sessions_30d * ghost` with a stale record (`--now 2026-11-11T16:04:05Z`) →
   `UNKNOWN_KEY line 9 "ghost"` before `PULL_STALE` (file rank before code, although `P` sorts before `U`).
l. A second header `#### R-ACME-01 · again` inserted as line 15 → `requirement_ids == ["R-ACME-01",
   "R-ACME-02"]` (distinct ids, document order); its empty block yields no finding; exit 0.
m. Line 8 (block 1's pass/fail) holding U+2028, U+2029, U+0085 and `\x0b` inside its text, line 13 (block 2's
   pass/fail) holding `\x0c`, `\x1c`, `\x1d`, `\x1e` and a lone `\r` inside its text (each followed by more
   text, never last on the line), line 9 → `Formula: active = sessions_30d * 0.5`, line 14 → `Formula:
   sessions_30d = sum(web, app)` → findings exactly `[MISMATCH line 9 "lhs=active expected=41.0 actual=50.0
   difference=9.0 tolerance=exact", MISMATCH line 14 "lhs=sessions_30d expected=100.0 actual=90.0
   difference=10.0 tolerance=exact"]` (hand-written list; `requirement` `R-ACME-01` then `R-ACME-02`),
   `formulas 2`, exit 1, `spec_sha256` = the test's hash of the raw bytes. The test first asserts that
   `str.splitlines()` of the decoded spec puts the two formulas at lines 13 and 23 while `split("\n")` puts
   them at 9 and 14 (the case holds characters a splitter could honour), so a checker that splits with
   `splitlines()` reports shifted anchors and fails.

**Tautology.** T5 closed: hashes come from the test's own read of the bytes. T3 closed: exact key sets, exact
order, and on the line axis anchors count `\n` only (m). T7 closed: `spec` and `pull` name the files judged,
so a later reader can re-hash them.

#### C-DASH-08 · The checker leaves the world as it found it and says the same thing twice
Covers: R-DASH-07

**Predicate.** A run creates, modifies, renames or deletes no file under the spec's directory, the record's
directory, the cwd, the script's directory or the temp directory, on every exit path including 2. Two runs on
identical bytes with identical arguments (including `--now`) print byte-identical stdout. The checker opens no
network socket, runs under `python3 -I` from any cwd with the plugin folder absent from `sys.path`, and imports
nothing outside the standard library.

**Scope.** Every run of the checker.

**Evidence.** E1 + E3: the read-only oracle of 0.8 (listing + hashes of every file under `tmp_path` before
and after; the test copies the script into `tmp_path/s/` so a `__pycache__` or `.pyc` would appear there);
byte-equal stdout across two runs; an `ast` walk of the script source asserting every imported module is in
`sys.stdlib_module_names` and none of `socket`, `http`, `urllib`, `ssl`, `subprocess`, `importlib` appears.

**Violation.** The checker writes `dashboard_match.lock` or a `.pull-hash` cache; it rewrites the spec's pin on
drift ("helpfully"); the output carries a wall-clock `checked_at` field so two runs differ; the script
imports `pipeline_config` from its own directory (works without `-I`, breaks the `-I` contract).

**Check.** `test_dashboard_match.py::test_c_dash_08_*`.

**B_f (`fixtures/known-bad/C-DASH-08.json`)**
a. Spec pass/fail: baseline run twice with `G_now` → identical stdout bytes; listing and hashes unchanged.
b. Drift case (C-DASH-03 c) run twice → identical stdout; line 2 of the spec unchanged (the checker never
   "fixes" the pin); the record's bytes unchanged.
c. Exit-2 run (`no_formulas`) and refused-CLI run → no file created, nothing changed.
d. Run with cwd = `tmp_path/elsewhere` and `env = {"PATH": …}` only (no `PYTHONPATH`) → baseline output.
e. Planted-sibling trap: copy the script to `tmp_path/s/dashboard_match.py`, plant `tmp_path/s/hashlib.py`
   that calls `sys.exit(7)` on import; run with `-I` → baseline exit 0; run without `-I` → exit 7 (proves the
   plant is live, so the `-I` contract is real and the test can fail).
f. `ast` walk: every `import`/`from … import` names a `sys.stdlib_module_names` member; the six names above
   absent.
g. Two runs with different `--now` (23 h and 25 h after `pulled_at`) print different stdout (T1 guard: the
   determinism test is not satisfied by a constant).

**Tautology.** T1 closed by g. T6 closed: a real subprocess on real files. R12: the inputs' hashes before
and after match.

#### C-DASH-09 · The pin writer changes one line from the bytes on disk, or nothing
Covers: R-DASH-08

**Predicate.** `pin_pull.py --spec S --pull R` computes `h = sha256(bytes of R)` and `p = os.path.relpath(R,
os.path.dirname(S))` with forward slashes, and the pin line `> pull: <p> sha256:<h>`. With exactly one pin
candidate in S (well-formed or not): replace that line in place, keeping its terminator (`action:
replaced`); when the line already equals the new line, write nothing (`action: unchanged`). With zero
candidates: insert the pin line directly after the first header line (0.2), using that header's terminator
(`\n` or `\r\n`; a header without a terminator at EOF gets `\n` appended first) (`action: inserted`).
Refuse with exit 1 and no write when: two or more candidates (`reason: pin_duplicate`); the record fails
R-DASH-01 (`reason: record_invalid: <code> <detail>; …`, the stage-V findings the checker would print, in
the checker's order); no header line exists, with or without a candidate (`reason: no_header`); the pin line
would not read back as the pin of R (`reason: path_not_pinnable`); or the new file would differ from the old
in any byte beyond that one line (`reason: other_bytes_would_change`; the writer checks
`new == old[:a] + line + old[b:]`, where `old[a:b]` is the replaced line, or empty at the insertion point,
before writing). The read-back rule: `> pull: <p> sha256:<h>` stays one line under 0.1, is not inert on its
own under 0.3, and fully matches 0.5's `^\s*>\s*pull:\s*(\S+)\s+sha256:([0-9a-f]{64})\s*$` with group 1
exactly `p`. It fails exactly when `p` holds, anywhere, one of the 29 characters `str.isspace()` is true for
(the set `\s` matches in a `str` pattern: a space, a tab, a newline, a CR, `\x0c`, U+00A0, U+2028, U+3000 and
the rest), or a `<!--` with no `-->` after the last one, "after" as 0.3 reads it: past the opener's own four
characters, so `a<!-->b.json` and `a<!--->b.json` fail and `a<!---->b.json` passes. A line that fails it is
one the checker would misread: as `PULL_PIN_MALFORMED` (split in two at a newline, whitespace inside the path,
or a path of whitespace alone); as the pin of another file (other whitespace only at an end of the path,
which 0.5's `\s*` and `\s+` absorb: `PULL_MISSING` when that file is absent; when it exists, its bytes are
hashed in R's place); or as no pin at all with every later line inert (an open comment: exit 2
`zero_requirements`, and a rerun inserts again). The writer never writes a line the checker rejects or
misreads. Round 4: the writer finds the first header, the pin candidates and the inert lines by 0.3's ordered
scan, the same five rules in the same order and the same blanks as the checker (R-DASH-03 as commit 7d82081
rewrote it; R-DASH-08's "existing pin line" and "first `#` header" read by that rule), so on no spec do the
two scripts disagree about which line holds the pin. When several refusals apply,
the first wins, in this order: `pin_duplicate`,
`record_invalid: …`, `no_header`, `path_not_pinnable`. Only a spec past all four reaches the plan (insert,
replace or `unchanged`, then the `other_bytes_would_change` check; under `--check`, `not_pinned` or
`pin_drift`), in write mode and under `--check` alike, except that a plan whose new bytes would read as
binary (0.1: a NUL within their first 8192) ends first as exit 2 `spec_binary` with nothing written
(C-DASH-10 m). After a successful run `dashboard_match.py --spec S` reports no `PULL_*` finding; running
the writer again reports `unchanged` and leaves S's bytes identical.

**Scope.** S is read and written as raw bytes; the writer never re-encodes, never normalises line endings,
never strips whitespace, never adds a final newline except in the EOF-header case. R is read for hashing and
format checking only.

**Evidence.** E1 + E3 (`[sys.executable, "-I", pin_pull.py, …]`); the test computes `h` and the expected
whole file itself and compares `open(S, "rb").read()` to it; "exactly one line added" is checked with
`difflib` on the byte lines (one insertion, zero deletions); every refusal asserts `bytes_after ==
bytes_before`.

**Violation.** The writer round-trips the file as text (CRLF → LF, trailing newline added); appends the pin
at EOF instead of after the header; accepts `--sha256` and writes the caller's hash; writes a pin for a
record missing `tool`; reports `unchanged` while bytes changed; writes `> pull: rec dir/G_pull.json
sha256:<h>` for a record in a folder with a space (the checker then reports `PULL_PIN_MALFORMED` on the line
the writer itself wrote); guards the path against some whitespace kinds only, or tests a prefix of the pin
line (`match` for `fullmatch`); pins a record at `G_pull.json ` (a trailing space: the checker reads the pin
of `G_pull.json` and reports `PULL_MISSING`) or at `a<!--b.json` (the line opens a comment: the checker sees
no pin and exits 2 `zero_requirements`, and every rerun inserts one more line); answers `path_not_pinnable`
for a spec with two pins, or replaces the one pin of a spec with no header; reads 0.3's comment rule wrongly,
in the spec or in the path: the opening or the closing line of a comment counts as live (a header or a pin
candidate on it anchors the pin or gets replaced), a closer must start, end or fill its line, the first
`<!--` of a line (or `<!--` counted against `-->`) stands for its opener, any line holding `<!--` or `-->`
reads as inert, or a stray `-->` in the path makes the path unpinnable (u–w); scans by another rule order
or other blanks than 0.3's (round 4): a closing line opens a comment again, a fence marker line flips a fence
from inside a comment or opens a comment itself, a fence with no closing line is dropped, or a fence marker
or a pin candidate counts only behind some of the blanks (w, the `scan_order` entries); or, in the round-4b
review, leaves any one blank of the 28 out of the strip before the marker test or out of the candidate test's
`\s` (a space before a marker, a tab or U+000B in a candidate, U+0085, U+2028 or U+2029 in either), or counts a
marker behind three blanks at most or one (w, the `blank_sweep` entries); or reads a fence marker, a closing
line or a pin candidate in another shape than 0.3 and 0.5 give it: two backticks or two tildes count as a
marker, or three of either anywhere in a line, or three behind a quote mark, a bullet, a list number or a
heading mark; a line that opens with three backticks and holds another backtick later is no marker
(CommonMark's info-string rule); a fence closes only with a marker as long as its opener, or only with a bare
one; fences work for the first pair only; the line that ends a comment flips a fence when it starts with a
marker; the marker line that closes a fence opens a comment; a candidate test ignores case, stops at the end
of the word `pull` and wants no colon, wants a blank after the `>`, finds its `>` behind text, takes the `>`
as optional, lets a longer word follow `pull`, or takes `>>` or a bullet before the `>` (w, the `shape`
entries).

**Check.** `test_pin_pull.py::test_c_dash_09_*` (or `test_dashboard_match.py` when not split); u–w also
`test_pin_pull_scan.py::test_c_dash_09_*` (round 3, the scan lane). w's round-4 entries (sub-list
`scan_order` of `C-DASH-09.pin.json`) and its round-4b entries (sub-lists `blank_sweep` and `shape` of
`C-DASH-09.pin-order.json`, below): `test_pin_pull_order.py::test_c_dash_09_*`, both modes, each entry also as a
variant, and a guard on the shape of each of the three sub-lists (the entries by name, the faults each names
with the answer under each, every blank of a spec line written as a JSON `\u` escape).

**B_f (`fixtures/known-bad/C-DASH-09.json`)**
a. Spec pass/fail: `G_spec_unpinned` + `G_pull.json` → bytes `== G_spec`; stdout `{"ok": true, "exit": 0,
   "spec": S, "pull": R, "sha256": <H>, "action": "inserted"}`; one insertion in `difflib`; the checker on S
   → baseline exit 0 (no `PULL_UNPINNED`).
b. Spec pass/fail: run again → `action unchanged`, exit 0, bytes identical; asserted with `os.chmod(S,
   0o444)` before the rerun (a writer that rewrites identical bytes fails on the read-only file; restored to
   `0o644` afterwards).
c. `G_spec` with line 2's hash set to 64 zeros → `replaced`, bytes `== G_spec`.
d. `G_spec` with line 2 malformed (`sha256=…`) → `replaced` (one candidate), bytes `== G_spec`.
e. `G_spec` with line 2 repeated → exit 1, `reason "pin_duplicate"`, `action "none"`, bytes unchanged.
f. Record missing `tool` → exit 1, `reason` starts `record_invalid: SOURCES_UNNAMED sources[0]: tool`, bytes
   unchanged; record not JSON → `record_invalid: PULL_INVALID not_json`; record 25 h old → written (format
   only, Q3).
g. Spec with CRLF endings, unpinned → the inserted line ends `\r\n`; every other byte identical; the checker
   then exits 0.
h. Spec with no trailing newline (line 20 bare) → unchanged beyond the inserted line; still no trailing
   newline.
i. Spec whose only bytes are `# Title` (no newline) → becomes `b"# Title\n> pull: G_pull.json sha256:<H>\n"`
   (the checker then exits 2 `zero_requirements`; the writer's job is the pin alone).
j. Spec with no header at all (plain text lines) → exit 1 `reason "no_header"`, bytes unchanged.
k. Record at `../rec/G_pull.json` → written path `../rec/G_pull.json`; the checker resolves it; exit 0.
l. Spec with a trailing space on line 17 and a tab on line 20 → both preserved byte for byte (a writer that
   tidies them fails the whole-bytes comparison; a writer that notices and refuses prints
   `other_bytes_would_change` with bytes unchanged, which also fails this case, since the correct writer
   inserts).
m. `--sha256 <hex>` or `--hash <hex>` on the command line → exit 2 usage, no stdout, bytes unchanged.
n. `G_spec_unpinned` plus a fenced example pin (a fence line, `> pull: example.json sha256:<64 zeros>`, a fence
   line, after line 17) → `inserted` after the title, the fenced lines kept byte for byte, the checker then
   exits 0; a fenced `## Example` header above the title (lines 1–3) → the pin goes after the title, never
   after the fenced header (an inert line is never a candidate and never the anchor, 0.3).
o. Unpinned spec, record with source 0 missing `tool` and the key `Active` in `values` → exit 1, `reason`
   exactly `record_invalid: PULL_INVALID key_malformed:Active; SOURCES_UNNAMED sources[0]: tool` (both
   findings in the checker's order: same `null` line, sorted by code), bytes unchanged; the same under
   `--check`.
p. Unpinned spec, record at `rec dir/G_pull.json`, at `G pull.json` or at `G<TAB>pull.json` (whitespace in
   the path from the spec's folder) → exit 1, stdout exactly `{"ok": false, "exit": 1, "spec": S, "pull": R,
   "sha256": <h>, "action": "none", "reason": "path_not_pinnable"}` (the seven keys of C-DASH-10), bytes
   unchanged; the checker afterwards still reports `PULL_UNPINNED` (nothing was written); the same files under
   `--check` with S at `0o444` print the identical object. Contrast: spec and record together in a folder
   named `with space` → `inserted`, bytes `== G_spec` (the pin path is `G_pull.json`; the refusal is about
   the relative path, never the absolute one). The fixture's `path_not_pinnable` sub-list holds these cases.
q. Unpinned spec, the record at `G<c>pull.json` for each of the 29 characters `c` that `str.isspace()` is
   true for (the fixture's list; the test recomputes it and checks it equals the set `\s` matches), and at
   `x sha256:<64 zeros> y.json` (its pin line begins with a well-formed pin and goes on) → exit 1, the seven
   keys with `reason "path_not_pinnable"`, bytes unchanged, the checker still `PULL_UNPINNED`; the identical
   object under `--check` with S at `0o444`; the forged line is exactly `[PULL_PIN_MALFORMED line 2]` to the
   checker. The read-back rule and its closed form agree on every path here and on a seeded sweep of random
   paths. A guard that lists some kinds (the six of p) or tests a prefix of the line (`match` for
   `fullmatch`) fails here. Sub-list `path_whitespace_every_kind`.
r. Unpinned spec, whitespace at an end of the path only: a trailing or a leading space, a trailing tab, a tab
   before the folder (`<TAB>rec/G_pull.json`), a trailing CR, a trailing or a leading newline, a trailing
   U+00A0, a trailing U+2028, a leading U+3000. 0.5's regex fully matches each pin line, with group 1 not the
   path, so a guard that asks the regex alone lets it through → exit 1, the seven keys with `reason
   "path_not_pinnable"`, bytes unchanged, the checker still `PULL_UNPINNED`; the identical object under
   `--check` at `0o444`; the forged line reads as the pin of another file (exactly one `PULL_MISSING` on line
   2 whose detail and `pull` are the absent `G_pull.json` or `rec/G_pull.json` the line names) or, for a
   newline, splits (`[PULL_PIN_MALFORMED line 2]`). Sub-list `path_whitespace_at_the_ends`.
s. Unpinned spec, a `<!--` with no `-->` after the last one in the path: `a<!--b.json`,
   `rec<!--/G_pull.json`, `a<!--x-->b<!--c.json`. The pin line fully matches 0.5 with group 1 the path, yet
   opens comment state (0.3) → exit 1, the seven keys with `reason "path_not_pinnable"`, bytes unchanged, the
   checker still `PULL_UNPINNED`; the identical object under `--check` at `0o444` and on a plain rerun; the
   forged line makes the checker exit 2 `zero_requirements`. Contrast: `a<!--x-->b.json` (the comment closes
   on the line) → `inserted`, the checker then exits 0, and a rerun at `0o444` says `unchanged` with the same
   `sha256` (a guard that refuses every `<!--` fails here). Sub-list `path_opens_html_comment` of
   `C-DASH-09.json` (u keeps a list of the same name in `C-DASH-09.pin.json`).
t. The refusal order: line 2 repeated, record at `G pull.json` → `pin_duplicate` (never
   `path_not_pinnable`); unpinned, record missing `tool` at `G pull.json` → `record_invalid: SOURCES_UNNAMED
   sources[0]: tool`; no header and that record → `record_invalid: …` (never `no_header`); line 2 repeated
   and that record → `pin_duplicate`; no header and two pins → `pin_duplicate`; no header and one pin whose
   hash is 64 zeros → `no_header` (never `replaced`). Each: exit 1, the seven keys, bytes unchanged, the
   checker's verdict on the untouched S as the case names it, the identical object in the other mode (S at
   `0o444`) and on a plain rerun. The test recomputes which steps apply from the files alone (non-inert
   candidates and headers, the checker's own stage V on the record, the read-back rule, its own oracle) and
   checks them against each case's `applies`; with p's `decided_after_no_header_before_plan` cases, every
   ordered pair of steps meets in a case where the earlier one wins (`pin_duplicate` and the plan cannot
   meet: the plan needs at most one candidate). Sub-list `refusal_order`.
u. Unpinned spec, the record at `a<!-->b.json` or at `a<!--->b.json`: the path's `-->` begins inside the
   opener's own four characters, so the pin line opens comment state (0.3) → exit 1, the seven keys with
   `reason "path_not_pinnable"`, bytes unchanged, the checker still `PULL_UNPINNED`; the identical object
   under `--check` at `0o444` and on a plain rerun; the forged line makes the checker exit 2
   `zero_requirements`. Contrast: `a<!---->b.json` (its `-->` begins right after the opener, so the comment
   closes on the line) → `inserted`, the checker then exits 0 with `pull_sha256` = the test's hash, and a
   rerun at `0o444` says `unchanged`. Second contrast: `a-->b.json` (a `-->` with no `<!--` before it is plain
   text, 0.3, and the read-back rule fails only on whitespace or an unclosed `<!--`) → `inserted`, `--check`
   at `0o444` on fresh files `not_pinned`, a rerun at `0o444` `unchanged`, the checker then exits 0. A guard
   that searches for `-->` from the `<` of the last `<!--` pins `a<!-->b.json`; one that searches from three
   characters in pins `a<!--->b.json`; one that searches from five refuses `a<!---->b.json`; one that refuses
   every path holding `-->`, or reads a line holding a stray `-->` as inert, refuses `a-->b.json`. Sub-list
   `path_opens_html_comment` of `C-DASH-09.pin.json` (the two refused paths as `cases`, the three contrasts
   as `pinnable_contrasts`); each entry also runs as a variant (0.8).
v. The reader side of the same rule: `G_spec` with `<!-->` inserted as line 2 (the pin now line 3) and `-->`
   as line 4 → the pin is inert, the writer sees zero candidates and answers `inserted`: the file becomes the
   title, the new pin line, `<!-->`, the old pin line, `-->`, then lines 3–20 of `G_spec`, every old byte
   kept; the checker then exits 0 (one live pin at line 2, the old one inert); under `--check` at `0o444` →
   `not_pinned`. `<!--->` as line 2 → the same. Contrast: `<!--x-->` or `<!---->` as line 2 (each closes on
   its line, 0.3) → the pin at line 3 is live and already right → `unchanged`, bytes identical at `0o444`, in
   both modes. A writer that reads `<!-->` as closed answers `unchanged` for the first two and leaves a spec
   whose only pin is inert, which the checker reports as `PULL_UNPINNED`; one whose closer search starts five
   characters in reads `<!---->` as open and inserts a second pin. Sub-list `comment_state` of
   `C-DASH-09.pin.json` (the entries named `v_*`); each entry also runs as a variant (0.8).
w. Comment state across lines, writer side (0.3). The title, `<!--`, `an explanation`, `> pull: G_pull.json
   sha256:<64 zeros>`, `-->`, then lines 3–20 of `G_spec` → the zero-hash pin is inert (the filler line keeps
   the comment open), so `inserted` after the title, the five lines kept byte for byte, the checker then exits
   0 with `formulas 2`; under `--check` → `not_pinned` (a writer whose comment state drops after the filler
   line answers `replaced` and rewrites the commented pin). `G_spec` with `<!--` and `-->` inserted as lines
   2 and 3 (the real pin now line 4) → the pin is live → `unchanged`, bytes identical at `0o444`, in both modes
   (a writer whose comment state never closes inserts a second pin). The same two lines inserted above a
   zero-hash pin → `replaced` in place at line 4, `<!--` and `-->` untouched, the checker then exits 0; under
   `--check` → `pin_drift`. `<!--` as line 1 above `G_spec` (now lines 2–21), with or without `-->` appended
   as the last line → every line inert: exit 1 `reason "no_header"`, bytes unchanged, in both modes (a writer
   whose comment state drops after one line finds the header and the live pin and answers `unchanged`; the
   checker exits 2 `zero_requirements` on either file). `<!--` as line 2 of `G_spec_unpinned`, never closed →
   `inserted` after the title, as in i (the writer's job is the pin alone); the checker then exits 2
   `zero_requirements`. The review round read 0.3 line by line, each case on `G_spec_unpinned` unless it says
   otherwise (`<H>` is the record's hash). The closing line of a comment is inert whatever it holds: `<!--`
   and `# Hidden title -->` above the unpinned spec → the title below them is the first live header, so
   `inserted` after it; the title, `<!--`, then `> pull: G_pull.json sha256:<H> -->` (a candidate the format
   rejects: text after the hash) → no candidate, so `inserted` after the title and that line kept byte for
   byte (a writer that reads a closing line as live anchors the pin under `# Hidden title -->`, or finds one
   candidate, replaces it and drops the `-->`). The opening line is inert too: `# Hidden title <!--` and
   `-->` above the unpinned spec, and the title, then `> pull: G_pull.json sha256:<H> <!--` and `-->` → each
   `inserted` after the title, the hidden lines kept. The first later line holding `-->` closes the comment
   wherever the `-->` sits: the title, `<!--`, `an explanation --> and more text`, a zero-hash pin → the pin
   is live: `replaced` at line 4, the lines above kept (a writer whose closer must start, end or fill its
   line keeps the comment open and inserts a second pin). A `-->` with no comment open is plain text:
   `# Stray --> title` as the title line → still a live header, `inserted` after it (a writer that reads any
   line holding `-->` as inert anchors the pin under `## Requirements`). A comment closed on its own line
   leaves the line live: `# Sessions <!-- note --> board` as the title line → `inserted` after it; the
   title, then `> pull: G_pull.json sha256:<H> <!-- note -->` → that line is the one live candidate and not
   the pin line, so `replaced`, and the file becomes `G_spec` (a writer that reads any line holding `<!--`
   as inert sees no candidate and inserts a second pin). The last `<!--` of a line is its opener: the title,
   `<!--a--> <!--b`, a zero-hash pin, `-->` → the comment opens and the pin is inert: `inserted` after the
   title; the title, `<!--a <!--b-->`, a zero-hash pin → the comment closes on its line and the pin is live:
   `replaced` at line 3 (a writer that takes the first `<!--` of a line as its opener replaces the pin in the
   first case; one that opens a comment whenever a line holds more openers than closers inserts in the
   second). A fence hides an opener: the title, a fence line, `<!--`, a fence line, then the real pin and
   lines 3–20 of `G_spec` → the `<!--` sits inside the fence and opens no comment, so the pin is live:
   `unchanged`, bytes identical at `0o444`, in both modes (a writer that lets a fenced line open comment
   state reads the pin as inert and inserts a second). A blank line neither closes a comment nor holds it
   open past the closer: the title, `<!--`, an empty line, a zero-hash pin, `-->`, then lines 3–20 of
   `G_spec` → the pin is inert: `inserted` after the title, the four lines kept byte for byte (a writer that
   ends comment state at a blank line finds the pin live and replaces it). Each under `--check`:
   `not_pinned` where the plain run inserts, `pin_drift` where it replaces, bytes identical. Sub-list
   `comment_state` of `C-DASH-09.pin.json` (the entries named `w_*`; every pin candidate in an entry's spec
   must be well-formed to 0.5 except the lines the entry lists as `malformed_pin_lines`, which the test
   requires to be candidates the format rejects); each entry also runs as a variant (0.8).
   Round 4 (R-DASH-03 as commit 7d82081 rewrote it). Round 3 listed three readings here as open, settled the
   same way by both scripts and asserted by no case: a closing line that also holds a fresh `<!--`, a fence
   line inside a comment, a fence line that also holds `<!--`. 0.3's ordered scan now names all three, and
   the blanks before a fence marker with them, so eight entries assert them (sub-list `scan_order` of
   `C-DASH-09.pin.json`, the entry shape of `comment_state`). In each, lines 3–20 of `G_spec` follow the
   lines given unless the entry says otherwise; `<Z>` is the zero-hash pin, `<H>` the record's hash, and "a
   marker line" a line of three backticks. A closing line opens nothing: the title, `<!--`, `--> <!--`, `<Z>`
   → the pin is live: `replaced` at line 4 (a writer whose closing line opens the comment again inserts a
   second pin). A fence marker line inside a comment flips nothing: the title, `<!--`, a marker line, `-->`,
   `<Z>` → `replaced` at line 5 (a writer that flips the fence there inserts). A fence marker line opens no
   comment: the title, a marker line that goes on with a space and `<!--`, `an example`, a marker line, `<Z>`
   → `replaced` at line 5 (a writer whose marker line opens a comment, or that tries rule 4 before rule 2,
   inserts). Any blank may stand before a marker: the title, a tab and three backticks, `<Z>`, U+00A0 and
   `~~~`, the real pin → the fenced `<Z>` is no candidate: `unchanged`, bytes identical at `0o444`, in both
   modes; the same with `\x0c` and `~~~` above `<Z>` and U+3000 and three backticks below it → `unchanged` (a
   writer that strips spaces only counts two candidates and answers `pin_duplicate`; one that strips the
   space and the tab does that on the second entry and never leaves the fence on the first, where it sees no
   pin and inserts a second; one that strips ASCII whitespace alone inserts on both). A fence that never
   closes runs to end of file: `G_spec` with a marker line inserted as line 2 and no later one → the real pin
   is inert: `inserted` after the title, the old pin line kept byte for byte; the checker then exits 2
   `zero_requirements` (every header below the marker line is inert), as after the unclosed `<!--` above (a
   writer that drops a fence with no closing line answers `unchanged`). The blanks of a pin candidate are
   0.3's: the title, then `\x0c`, `>`, U+00A0, `pull:`, U+3000, `G_pull.json`, U+2003, `sha256:<H>`, U+00A0
   as line 2 → one live candidate that is not the pin line: `replaced`, and the file becomes `G_spec` (a
   writer whose candidate test knows the space and the tab only, or ASCII whitespace only, sees no candidate
   and inserts a second pin, which the checker reports as `PULL_PIN_DUPLICATE`); `G_spec` with line 3
   inserted as U+2003, `>`, `\x0c`, `pull`, U+00A0, `:` → two candidates: exit 1 `reason "pin_duplicate"`,
   bytes unchanged, in both modes (the narrower writer answers `unchanged` on a spec the checker fails with
   `PULL_PIN_DUPLICATE`). After each `replaced` and each `unchanged` here the checker exits 0 with `formulas
   2`; under `--check` each `replaced` reads `pin_drift` and the unclosed fence `not_pinned`, bytes
   identical. The fixture names every blank by code point, and each entry also runs as a variant (0.8).
   Round 4b (the pin-order review). Round 4 tried four of 0.3's 28 blanks before a marker, the space not among
   them, and four in a candidate, the space among them through the writer's read-back (below).
   The review found the rest of 0.3's 28 blanks unasserted, and the shapes 0.3 and 0.5 give a fence
   marker, a closing line and a pin candidate too (Status, below). Two sub-lists of `C-DASH-09.pin-order.json`
   close that (the entry shape of `scan_order`; `<Z>`, `<H>` and "a marker line" as above): `blank_sweep`, 58
   entries (two templates, each run over the 28 blanks, and two entries of their own), and `shape`, 18. The
   blanks are named by code point, and the test holds its own list of the 28. For each blank the templates
   give two entries. First: the title, the blank and a marker line, `<Z>`, the blank and a marker line, the
   real pin → the fenced `<Z>` is no candidate: `unchanged`, bytes identical at `0o444`, in both modes (a
   writer whose strip before the marker test leaves that blank out reads both lines as text and answers
   `pin_duplicate`). Second: the title, then as line 2 the blank, `>`, the blank, `pull`, the blank, `:`, the
   blank, `G_pull.json`, the blank and `sha256:<H>` → one live candidate that is not the pin line: `replaced`,
   and the file becomes `G_spec`; `pin_drift` under `--check` (a writer whose candidate test leaves that blank
   out sees no candidate and inserts a second pin, `not_pinned` under `--check`; one that leaves out the space
   cannot read back the pin line it would write, `> pull: G_pull.json sha256:<H>`, and refuses
   `path_not_pinnable` in both modes, bytes unchanged). Two more entries use runs of blanks: four spaces
   before each of two marker lines with `<Z>` between them, then the real pin; and the 28 blanks in code point
   order as one run before each marker → `unchanged` in both modes (a writer that counts a marker behind three
   blanks at most, or behind one, answers `pin_duplicate`, and so does one whose strip stops at any one of the
   28). The 18 `shape` entries each run on `G_spec`; all but the last put the lines
   named here above its real pin. A marker has three backticks or `~~~` as its first non-blank characters,
   never two, never later in the line, never behind a mark: line 2 as a code span marked by two backticks, as
   struck-out text marked by two tildes, as the word `see`, three backticks and the word `below`, or as the
   same with `~~~` → live text and no fence, so the real pin on line 3 is the one live candidate: `unchanged`
   in both modes; lines 2–5 as three backticks behind a quote mark, a bullet, a list number and a heading
   mark, one line each → the same, the real pin on line 6 (a writer that counts two backticks, two tildes, a
   marker anywhere in the line, or a marker behind one of those four marks opens a fence on the line that
   carries it, never closes it, reads the real pin as inert and inserts a second pin). A fence opens and
   closes at any marker line, whichever marker it shows and whatever follows it: the title, four backticks and
   the word `text`, `<Z>`, three backticks; the title, a marker line, `<Z>`, four tildes and the words
   `end of block`; the title, a marker line, the words `a block`, a marker line, a marker line, `<Z>`, a
   marker line; the title, a line of three backticks, the letter `x` and three backticks again, `<Z>`, a
   marker line → `<Z>` is inert in each and the real pin is the one live candidate: `unchanged` in both modes
   (a writer that closes a fence only with a marker as long as its opener, or only with a bare one, never
   leaves the fence and inserts; one whose fences work for the first pair only reads the second pair's `<Z>`
   as live and answers `pin_duplicate`; one that bars a backtick from the text after a run of backticks reads
   line 2 of the last as text, finds `<Z>` the one candidate and answers `replaced`). A line that closes does
   only that: the title, `<!--`, a marker line that goes on with a space and `-->`, `<Z>` → rule 1 takes the
   closing line before rule 2 could, so it flips no fence and `<Z>` is live: `replaced` at line 4, `pin_drift`
   under `--check` (a writer that flips the fence on a closing line reads `<Z>` as inert and inserts a second
   pin); the title, a marker line, a marker line that goes on with a space and `<!--`, `<Z>` → rule 2 takes
   the second line, it closes the fence and opens no comment, so `<Z>` is live: `replaced` at line 4,
   `pin_drift` under `--check` (a writer whose closing marker line opens a comment stays in comment state to
   the end of the file and inserts a second pin). A pin candidate is spelled as 0.5 spells it, `pull` in lower
   case, the colon, one `>` first among the non-blank characters: one line above the real pin as a pin with a
   capital `Pull`, as the text `> pull before you push`, as `see > pull:` with a zero hash, as `pull:` with a
   zero hash, or as `> pulled:` with a zero hash; or two lines, `>> pull:` and `- > pull:`, with a zero hash
   each → no candidate, so the real pin is the one live candidate: `unchanged` in both modes (a writer whose
   candidate test ignores case, stops at the end of the word `pull` and wants no colon, finds its `>` behind
   text, takes the `>` as optional, lets a longer word follow `pull`, takes a run of `>` marks, or takes a
   bullet before the `>` sees a second candidate and answers `pin_duplicate`). `G_spec` with `>pull:` and a
   zero hash as line 3, below the real pin on line 2, no blank after the `>` → a candidate (0.5 allows no
   blank): exit 1 `reason "pin_duplicate"` in both modes, bytes unchanged, the checker's verdict
   `PULL_PIN_DUPLICATE` at line 3 (a writer that wants a blank after the `>` sees one candidate and answers
   `unchanged` on a spec the checker fails). After each `replaced` and each `unchanged` the checker exits 0
   with `formulas 2`; under `--check` each `replaced` reads `pin_drift`, bytes identical. Each entry names the
   blanks of every line it writes by code point, the rule (1–5) each line takes, its faults and the answer
   under each, and each also runs as a variant (0.8).

**Status today.** a–w read GREEN on the writer as it stands. r and s, RED in round 2, turned GREEN when the
writer took up the read-back rule (every `str.isspace()` character, and the comment rule of 0.3 with its
`rfind` and four-character offset). u–w (round 3) name faults in that comment rule which the round-2 tests let
live (section 2); each reads GREEN today and RED under its fault. The round 3 review added u's stray-closer
contrast, v's `<!---->` contrast and ten entries to w (the closing and the opening line, a closer in mid-line,
a stray `-->`, a same-line comment, the last `<!--` of a line); the pin-lane review added two more (an opener
inside a fence, a blank line inside a comment). They read GREEN today, and each reads RED under the fault
named for it. The three readings round 3 left open on purpose closed in round 4, when R-DASH-03 named them
(commit 7d82081): w's `scan_order` entries read GREEN on the writer as it stands and RED under the fault named
for each. Planted in the writer before those entries existed, ten of those faults passed all 705 locked tests
(a closing line that opens the comment again; a fence flipped inside a comment; a marker line that opens a
comment; rule 4 tried before rule 2; a fence marker behind spaces only, behind the space and the tab only, or
behind ASCII whitespace only; a fence with no closing line dropped; a candidate test for the space and the tab
only, or for ASCII whitespace only), so the round-4 entries need a test round (section 2). One mutant cannot
read RED: a writer that resets the fence at a closing line changes nothing, since a comment opens only where
the fence stands off and no marker line flips the fence while a comment stays open, so the fence stands off at
every closing line already (an equivalent mutant). The round 4b review (the pin-order lane) found the round-4
entries thin: they tried four of 0.3's 28 blanks before a marker, four in a candidate, and none of the shapes
of 0.3 and 0.5. Planted in the writer against the round-4 file (17 tests) and the locked writer tests, 123
faults (the ten above; each of the 28 blanks left out of the strip before a marker and out of the candidate
test; a marker behind three blanks at most, or one; the shapes of a marker, a closer, a closing line and a pin
candidate; and others) gave 35 RED, 7 RED in the locked writer tests alone, and 81 alive. Three of the 81
change no answer of the writer, so 78 were gaps: 24 of the 28 blanks before a marker (all but the tab, U+000C,
U+00A0 and U+3000), 24 of the 28 in a candidate (all but the space, U+000C, U+00A0 and U+2003), and 30 more.
The 76 entries of `blank_sweep` and `shape` read GREEN today and RED under each of the 78. With the whole file
(171 tests) 113 of the 123 read RED, the same 113 when the fault answers the plain run only and when it
answers `--check` only (C-DASH-10 l). The other ten live in both legs: seven that only the locked writer tests
turn RED (rule 4's own parts, held by round 3's entries of w in `test_pin_pull_scan.py`: which `<!--` counts,
the four characters after it, an opener past the line's start, rule 4 tried before rule 3), and three
equivalent mutants: the fence reset above, and two rewrites of rule 1's closer test that give its answer in
other words (one asks the line not to start with `-->` besides, one counts the `-->` and wants none).

**Tautology.** T9 closed: the hash comes from the writer's own read of R, and the test recomputes it (R17);
the path too is never written in a shape the checker rejects or reads as another file or as no pin (p–s),
and the test judges each path by the read-back rule from the claims, never by the writer's answer. T5
closed: the test compares the file's bytes, never the writer's report alone. T3 closed: whole-file byte
equality. The order is closed by t: the steps that apply come from the files, never from the fixture's
labels alone. In u–w each entry's live pin and whole expected bytes come from its lines and the test's own
oracle, never from the writer's answer, and the test checks the entry's pin candidates against 0.5 before
the run (`malformed_pin_lines` names the ones the format must reject), so a comment-rule fault cannot hide
behind a mislabelled line. The `scan_order` entries (round 4) follow the same rule: the test's oracle applies
0.3's five rules in order to the entry's lines, and asserts the code point of every blank the entry names.
The round-4b entries (`blank_sweep`, `shape`) follow it and add three rules. The test holds its own list of
the 28 blanks by code point and asserts that the fixture's blanks equal it, so no entry stands for a blank the
claim does not name. For each fault an entry names, the test's own reading of the lines under that fault,
never the writer's answer, gives the answer the entry lists, and that answer must differ from the right one
(`got == under != want`), so an entry cannot name a fault it does not separate. The reading takes the refusals
in the order C-DASH-09 gives them, so a candidate test without the space, which cannot read back the pin line
the writer would write, lists `path_not_pinnable` where the other 27 blanks list `inserted`. Every string that
stands for a spec's text writes each blank as a JSON `\u` escape in the raw fixture, and a guard reads the raw
file for it, so an editor cannot swap one blank for another unseen.

#### C-DASH-10 · `--check` only looks, and the writer's JSON tells the exact outcome
Covers: R-DASH-08

**Predicate.** With `--check` the writer performs the same computation and writes nothing: exit 0 with
`action: unchanged` when S already holds exactly the pin line it would write; otherwise exit 1 with `action:
none` and the `reason` that applies (`not_pinned` for zero candidates, `pin_drift` when the one candidate
differs from the computed line, `pin_duplicate`, `record_invalid: …`, `no_header`, `path_not_pinnable` when
the pin line would not read back as the pin of R, C-DASH-09; when several apply, the first in C-DASH-09's
order); bytes identical in every case. A refusal's
object is the same with and without `--check`: the flag changes only what happens after a plan that would
write. Without `--check`: exit 0 output is exactly `{"ok", "exit", "spec", "pull", "sha256", "action"}` with
`ok true` and `action` in `inserted | replaced | unchanged`; exit 1 output is those six keys plus `reason`,
with `ok false`, `action "none"`, and `sha256` = the record's hash whenever R was readable (`null` when the
record was unreadable is impossible here, since that is exit 2). Exit 2 output is exactly `{"ok": false,
"exit": 2, "error": "<token>: <detail>"}` with token in `spec_missing`, `spec_unreadable`, `spec_binary`,
`pull_missing`, `pull_unreadable`, `internal_error`; a refused command line (missing `--spec` or `--pull`, a
repeated flag, `--sha256`, `-h`) prints usage on stderr and nothing on stdout. Idempotency: for any S and R,
running the writer twice yields the same bytes as once, and the second run says `unchanged`; a refusal stays a
refusal on rerun. New-bytes probe: 0.1's binary probe applies to the file the writer would write as it applies
to the file it read. After a plan that would write (an insert or a replace; `unchanged` writes nothing), the
writer probes `new[:8192]`: when that holds a NUL the answer is exit 2 `spec_binary` (the three keys), nothing
written, in write mode and under `--check` alike, decided after C-DASH-09's four refusals and before the
`--check` verdict. Only a replace can bring a NUL into the window, by writing a line shorter than the one it
replaces, so that every later byte moves earlier; an insert moves bytes later, and a NUL inside S's own first
8192 bytes was refused at the first probe. A written file that the checker, a rerun and `--check` would
refuse as `spec_binary` breaks the sentence above (the second run cannot say `unchanged`) and C-DASH-09's
(the checker reports no `PULL_*` finding after a successful run).

**Scope.** Every writer run; `--check` combined with every refusal path.

**Evidence.** E1 + E3; whole JSON key-set equality; bytes before and after; `os.chmod(S, 0o444)` during every
`--check` run (a `--check` that opens S for writing raises `PermissionError`, prints no exit-0/1 JSON, and the
test reads RED).

**Violation.** `--check` "fixes" the pin; `--check` exits 0 on an unpinned spec; the exit-1 JSON omits
`reason` or says `action: replaced` while refusing; a missing record crashes with a traceback instead of
`pull_missing`; a probe that calls a spec binary for anything but a NUL in its first 8192 bytes (a control
byte, bytes no UTF-8 decoder takes, a character the window cuts in two: k); the writer probes the bytes it
read and not the bytes it would write, so a replace that shortens an earlier line writes a file the checker
refuses as `spec_binary`; or its probe over the new bytes covers the wrong window (8191 or 8193 bytes, the
whole file, the tail), runs in the plain run only, for an insert only or after the `--check` verdict, or
answers with another token (m); or answers `--check` from another reading of the lines than 0.3's order and
0.5's candidate test (a blank left out of the strip, a marker or a candidate in another shape, a rule tried
out of order), so that it says `not_pinned` for a `pin_drift`, `pin_duplicate` for an `unchanged`, or
`unchanged` for a `pin_duplicate` (l).

**Check.** `test_pin_pull.py::test_c_dash_10_*`; k's multibyte case, k's contrasts and m also
`test_pin_pull_scan.py::test_c_dash_10_*` (round 3, the scan lane). l's round-4 and round-4b entries (the
three sub-lists named under C-DASH-09 w) also run in `test_pin_pull_order.py::test_c_dash_09_*`, which asserts
both modes of each entry.

**B_f (`fixtures/known-bad/C-DASH-10.json`)**
a. `--check` on `G_spec` → exit 0, `action "unchanged"`, six keys, bytes identical (S at `0o444`).
b. `--check` on `G_spec_unpinned` → exit 1, `reason "not_pinned"`, `action "none"`, bytes identical; the
   checker afterwards still reports `PULL_UNPINNED` (proof nothing was written).
c. `--check` after one byte of R changed → exit 1 `reason "pin_drift"`, `sha256` = the new hash as the test
   computes it.
d. `--check` with repeated pins → `"pin_duplicate"`; with an invalid record → `reason` starts
   `record_invalid:`; with no header → `"no_header"`.
e. Missing R → exit 2 `pull_missing`; R a directory → `pull_unreadable`; missing S → `spec_missing`; S with a
   NUL byte → `spec_binary`; `os.chmod(S, 0)` → `spec_unreadable`.
f. No `--pull` → exit 2 usage, empty stdout; `--pull a --pull b` → same; `--sha256 x` → same; `-h` → same.
g. Idempotency sweep: each of C-DASH-09 a, c, d run twice → the second run `unchanged`, bytes equal to the
   bytes after the first run; C-DASH-09 e, f, j run twice → still refused, bytes still the original.
h. Key sets: exit 1 → exactly seven keys; exit 0 → exactly six; exit 2 → exactly three (the shared `parse()`
   helper asserts this on every case).
i. `--check` on an unpinned spec with the record at `rec dir/G_pull.json`, `G pull.json` or `G<TAB>pull.json`
   (S at `0o444`) → exit 1, `reason "path_not_pinnable"`, `action "none"`, exactly the seven keys, `sha256` =
   the test's hash, bytes identical, the checker afterwards still `PULL_UNPINNED`; the plain run on the same
   files prints the identical object and also leaves the bytes identical (a writer without the guard answers
   `not_pinned` under `--check` and inserts a malformed pin without it). The fixture's `path_not_pinnable`
   sub-list holds these cases.
j. The cases of C-DASH-09 q–t in the other mode (`--check` with S at `0o444`, or the plain run) → the
   identical object: `path_not_pinnable` for every path that fails the read-back rule, or the first refusal
   in C-DASH-09's order, never `not_pinned`, `pin_drift` or exit 0 `unchanged`; bytes identical. The tests of
   C-DASH-09 q–t run both modes.
k. S = `G_spec_unpinned` with its line 16 (`- Trends.`) → the padded line of C-DASH-06 j (`- ` then `x`
   repeated, a NUL, then `x.`) placing the NUL at byte offset 4000 or 8191 → exit 2 `spec_binary`, three keys,
   bytes unchanged, in both modes; the NUL at offset 8192 or 9000 → not binary (0.1, the checker's probe): the
   plain run answers `inserted` with every byte beyond the new line identical, the NUL kept, and the checker
   then exits 0 on the written file; `--check` at `0o444` → `not_pinned`. The same at offset 8192 behind
   two-byte padding (`é` for `x`, so the NUL sits at character 4301): not binary, `inserted`, the checker then
   exits 0 (the probe counts bytes, never decoded characters; one over the first 8192 characters refuses it).
   R = `G_pull` with the `"note"` string of C-DASH-03 k placing a NUL at offset 10 or 9000 → the writer never
   probes the record: exit 1, `reason "record_invalid: PULL_INVALID not_json"`, the seven keys with `sha256` =
   the test's hash of those bytes, bytes unchanged, in both modes (never `pull_unreadable`, never exit 2: the
   record's bytes are a format question, the spec's a readability one). A writer that probes the record over
   its first 8192 bytes, as it does the spec, refuses the offset-10 record as `pull_binary` and reads the
   offset-9000 one as text; one that probes only the record's bytes from offset 8192 on refuses offset 9000
   and reads offset 10 as text; one that probes the whole record refuses both. Each offset separates a fault
   the other lets through, so the record's verdict never depends on where its NUL sits. No variant pass for
   these (section 5). Sub-list `binary_probe` of `C-DASH-10.pin.json`.
   Contrasts, the other half of "a NUL and nothing else" (0.1; added in the round 3 pin-lane review): S =
   `G_spec_unpinned` with its line 16 padded as above so that one run of bytes sits inside the window and no
   NUL exists in S or R. (1) The 29 bytes `01`–`08`, `0b`, `0c`, `0e`–`1f` and `7f` (every C0 control byte but
   NUL, tab, line feed and carriage return, then DEL) from byte offset 5000. (2) `ff fe c3 28 a0 a1 e2 28 a1
   f0 28 8c bc c0 af` (bytes no UTF-8 decoder takes: two invalid bytes, lead bytes before an ASCII byte,
   stray continuation bytes, an overlong `c0 af`) from offset 6000. (3) `é` (`c3 a9`) with its lead byte at
   offset 8191 and its second byte at offset 8192, so that the window ends in half a character. Each → not
   binary: `inserted` with every byte beyond the new line kept raw (the run included, moved by the new
   line), the checker then exits 0 with `formulas 2`, a rerun at `0o444` says `unchanged`, `--check` at
   `0o444` says `not_pinned`, bytes identical. A probe that takes any byte below 9, or any byte outside a
   popular text-character table (bell, backspace, tab, line feed, form feed, carriage return, escape and
   every byte from `20` up except DEL), for binary refuses (1) as `spec_binary`; one that decodes the first
   8192 bytes or the whole spec as strict UTF-8 refuses (2); one that decodes the first 8192 bytes refuses
   (3) too, while one that decodes the whole spec takes it. The test asserts before each run where the bytes
   sit, that no NUL exists, and what those four lazier probes say of the spec, so an entry cannot lose the
   fault it stands for. No variant pass for these (the offsets matter, section 5). Sub-list
   `probe_contrasts` of `C-DASH-10.pin.json`.
l. The cases of C-DASH-09 u–w in the other mode (`--check` with S at `0o444`, or the plain run): u →
   `path_not_pinnable` in both for its two refused paths, and for each of its three contrasts
   (`a<!---->b.json`, `a<!--x-->b.json`, `a-->b.json`) `not_pinned` under `--check` where the plain run says
   `inserted`; v and w → `not_pinned` under `--check` wherever the plain run says `inserted`, `pin_drift`
   where it says `replaced`, and the same `unchanged` or `no_header` in both; bytes identical under `--check`
   in every case. The entries are those of `C-DASH-09.pin.json` (`path_opens_html_comment`, `comment_state`),
   and the tests of C-DASH-09 u–w run both modes. Round 4: w's eight `scan_order` entries (the ordered scan,
   R-DASH-03 as commit 7d82081 rewrote it) join this case by the same rule, `pin_duplicate` the same in both
   modes; this claim's predicate stands unchanged.
   Round 4b: the 58 `blank_sweep` entries and the 18 `shape` entries of `C-DASH-09.pin-order.json` join it by
   the same rule. `--check` with S at `0o444` says `unchanged` where the plain run does (the 28 marker
   entries, the two entries with runs of blanks and 15 shape entries) and `pin_drift` where the plain run says
   `replaced` (the 28 candidate entries and the two entries for the closing lines), bytes identical in every
   case; the `>pull:` entry says `pin_duplicate` in both modes, with the identical object. A `--check` that
   follows another reading of the lines than 0.3's and 0.5's answers another token than the entry's rule
   gives; each entry lists its faults and the answer under each.
m. The writer's plan can move a NUL that sat past the probe into it, so the probe covers the bytes the writer
   would write as well as the bytes it read (found in the round 3 review; the writer probes S only today). S =
   `G_spec` with line 2 a pin candidate the format rejects (`> pull: G_pull.json sha256=` then 1500 `0`:
   1527 bytes where the pin line has 91, so the replace shortens the file by 1436 bytes) and line 17
   (`- Trends.`) as `- `, `x` repeated, a NUL, `x.`, placing the one NUL at byte offset 9627, 9628 or 8436 of S
   (8191, 8192 or 7000 plus the 1436; past S's own probe, so S reads as text), which the whole-line replace
   moves to offset 8191, 8192 or 7000 of the file it would write. Offset 8191 or 7000 (inside 0.1's probe) →
   exit 2 `spec_binary`, three keys, bytes unchanged, in both modes and on a plain rerun; the checker's
   verdict on the bytes the claims' oracle says the writer writes (the test's own copy, written as a fresh
   spec) is exit 2 `spec_binary`, which proves refusing is right: the file the writer would write is one the
   checker, a rerun and `--check` refuse as binary, and the second run could not say `unchanged`. Offset 8192
   (the first byte past the probe) → `replaced` in place, the NUL kept at offset 8192 of the new file, the
   checker then exits 0 with `formulas 2`, a rerun at `0o444` says `unchanged`, `--check` at `0o444` says
   `pin_drift`. A writer that probes S only writes the first and the third file (under `--check` it answers
   `pin_drift`); one that probes the new bytes in the plain run only, for an insert only or after the
   `--check` verdict leaves the refusal out in `--check` or in a replace; one that probes 8191 bytes accepts
   offset 8191; one that probes 8193 refuses offset 8192. A probe that runs for a replace alone answers as the
   full probe does (an insert only moves bytes later and never carries a NUL into the window), so that fault
   cannot read RED: an equivalent one. No variant pass (offsets move under one, section 5). Sub-list
   `nul_shift` of `C-DASH-10.pin.json`.

**Status today.** a–l read GREEN on the writer as it stands, k's three contrasts included (each reads RED
under the lazier probe it names) and k's two record cases (each reads RED under the record probe the other
lets through). m read RED before commit af4b2e5 (GREEN since) in its two refusing cases
(`shift_lands_at_8191`, `shift_lands_at_7000`): the writer probed S only, replaced the 1527-byte candidate
line by the 91-byte pin and writes a spec whose NUL sits inside the probe, which the checker, a rerun and
`--check` then refuse as `spec_binary`. Its contrast (`shift_lands_at_8192`) reads GREEN today and RED under a
probe over 8193 bytes. The fix belongs to the writer, not to the claims: probe `new[:8192]` after the plan and
before the `--check` verdict, and refuse with exit 2 `spec_binary` in both modes. The round-4b entries of l
(58 `blank_sweep`, 18 `shape`) read GREEN in both modes today. Each mode reads RED on its own: with a fault
that answers the plain run only (the writer's real code answering `--check`), and again with one that answers
`--check` only, the file turns RED for 113 of the 123 scratch faults counted in C-DASH-09's Status, the same
113 each time. The ten that live are the same in both legs (three equivalent mutants, seven that only the
locked writer tests turn RED), so `--check` loses no fault the plain run holds.

**Tautology.** T5 closed: `--check`'s verdict is cross-checked by the checker's own `PULL_UNPINNED` in b and i.
T3 closed: exact key sets. R13 closed: a rerun cannot flip a refusal into a write (g). In m the refusal is
judged by the checker's verdict on the bytes the claims' oracle says the writer writes (the test's own copy
of the plan, written as a fresh spec), never by the writer's answer, and the test asserts before each run
that S holds one NUL past its own probe, that line 2 is the one pin candidate and one the format rejects, and
that the oracle moves the NUL to the named offset. In k's contrasts the verdict (text, so `inserted`) comes from
0.1 and the checker's exit 0 on the written file, never from the writer's answer, and the test asserts before
each run where the bytes sit, that no NUL exists in S or R and what four lazier probes say of S, so an entry
cannot drift into a spec that no lazier probe refuses. In l the `--check` answer of every entry comes from the
same oracle as the plain run's (0.3's rules, 0.5's candidate test, the claim's rule for the other mode),
asserted on the entry's lines before any run, never from the writer's reply.

#### C-DASH-11 · A match enters the ledger only as a gate row the phase writes, and `resume` trusts only exact bytes
Covers: R-DASH-09

**Predicate.** (i) The checker writes no ledger: after any `dashboard_match.py` run no `.truth/` directory,
`ledger.jsonl` or `ledger.db` exists under the spec's repo root, the cwd or the script's directory. (ii) The
row shape: `ledger.py --repo R --slug S gate --stage dashboard-match --checker dashboard_match.py --status
<pass|fail> --input <spec> --input <record> --report <json>` (inputs as paths relative to R) appends one gate
row whose `input_hash` equals `ledger.py`'s documented hash of the two files' bytes on disk, and exits 0 for
`pass`, 1 for `fail`. (iii) `resume --stage dashboard-match --input <spec> --input <record>` answers
`"skip": true` iff the latest gate row for that stage has status `pass` and its `input_hash` equals the hash
of exactly these bytes now; after one byte of the record changes it answers `"skip": false` with reason
`inputs changed`; after a `fail` row, `"skip": false` with a reason starting `latest gate` and ending
`failed`; with no row, `no gate yet`; with a missing input, a reason starting `input missing` (never a crash,
never skip). (iv) The status the phase records equals the checker's exit (`0 → pass`, anything else →
`fail`): the test derives `--status` from the exit it observed, so a stale record ends in a `fail` row and a
`resume` that does not skip. (v) `ledger.py gate` accepts no hash flag; the hash always comes from disk.

**Scope.** One repo root R per test; stage name exactly `dashboard-match`; checker name `dashboard_match.py`.
Round 4: R-DASH-09 as commit 4503681 words it puts `--input <record>` in the row exactly when the driver
adds it (R-GATE-12, `pin.added: true`), and a record outside the repo joins no row. (ii) and (iii) state the
row and the `resume` answer for a record inside R, the case in which the driver adds it; when the record
joins and what the row holds otherwise belong to the driver's claims (section 3). (i), (iv) and (v) stand
for every run.

**Evidence.** E1 + E3 for both scripts; the ledger's `resume` output parsed and compared whole; the test
computes the expected `input_hash` from the sorted inputs' bytes the way `ledger.py` documents and asserts the
row's value.

**Status today.** Cases b–f run only `ledger.py`, which exists (build step 4): they read GREEN today and stay
in the file because this claim fixes the row's shape for build step 7 and the resume contract the phase must
honour. Cases a and g run the checker and read RED today (missing-script trap). Cases b–f live in four test
functions (c and d share one), and each of those four names holds the word `preexisting` so a reviewer sees
them; a and g live in two functions without it.

**Violation.** The checker appends its own ledger row "for convenience"; `resume` skips after the record
changed; `resume` skips when the latest row failed; a checker exit 1 is recorded as `pass` and `resume` skips
a red box; the gate command accepts `--input-hash` from the caller.

**Check.** `test_dashboard_match.py::test_c_dash_11_*`.

**B_f (`fixtures/known-bad/C-DASH-11.json`)**
a. Baseline checker run with cwd = R → `os.path.exists(R/.truth)` is false; no `ledger.*` anywhere under
   `tmp_path` (RED today).
b. `gate … --status pass --report <file holding the baseline JSON>` → exit 0; `ledger.jsonl` holds one row
   with `stage "dashboard-match"`, `status "pass"`, `input_hash` == the test's hash (preexisting).
c. `resume --stage dashboard-match --input spec --input record` → `skip true`, reason `latest gate passed on
   these inputs` (preexisting).
d. One byte of the record changed, `resume` → `skip false`, reason `inputs changed`, `changed` lists the
   record (preexisting).
e. `gate … --status fail` → exit 1; `resume` → `skip false`, reason starts `latest gate`, ends `failed`
   (preexisting).
f. `resume` with `--input missing.json` → `skip false`, reason starts `input missing` (preexisting); `gate …
   --input-hash abc` → exit 2, usage on stderr (preexisting).
g. End to end: checker on a stale record → exit 1 → the test writes `--status fail` → `gate` exit 1 →
   `resume` `skip false` (checker part RED today).

**Tautology.** T5 closed: `resume` is cross-checked against the test's own hash and a real byte change. T16
closed: the row's status follows the checker's exit, not a field a report could set to `pass`. Honest about
today: four green test functions named `preexisting` (cases b–f), two red (cases a and g).

#### C-DASH-12 · Both scripts fail closed and take their scope from the documents alone
Covers: R-DASH-03, R-DASH-06, R-DASH-07

**Predicate.** (i) Fail closed: any unexpected exception inside either script past argument parsing yields
exit 2, a one-object stdout with `error` starting `internal_error: <ExceptionName>`, no write by the pin
writer, never a traceback-only exit, never exit 0 or 1. (ii) Scope from the documents: the checker's record
comes only from the spec's pin; no environment variable (`DASH_PULL`, `TRUTH_LOOP_PULL`, `PULL_RECORD`,
`DASH_MAX_AGE`, any name), no sidecar file (`<spec>.pull`, `dashboard_match.json`, `.dashboard-match.toml`
beside the spec, beside the script or in the cwd), no cwd and no extra positional argument changes which
record is read, which formulas count, the tolerance, `max_age` or any code. (iii) Standard library only under
`-I` from any directory, for both scripts.

**Scope.** Both scripts; every path.

**Evidence.** E1 + E3. The internal-error trap: the test copies each script to `tmp_path/s/`, plants a sibling
`hashlib.py` whose `sha256()` raises `RuntimeError("planted")`, runs WITHOUT `-I` (so the plant is imported)
and expects `{"ok": false, "exit": 2, "error": "internal_error: RuntimeError"}` on stdout, not a traceback;
the same copy with `-I` gives the baseline. The env/sidecar sweep compares stdout to the clean run byte for
byte. An `ast` walk of both sources asserts the names `environ`, `environb`, `getenv`, `putenv` are absent
and `tomllib`, `configparser` are not imported.

**Violation.** An unexpected `KeyError` prints a traceback and exits 1 (a lax caller reads "findings") or 0;
`DASH_PULL=other.json` redirects the record; a `.dashboard-match.toml` beside the spec sets `max_age = 9999`;
the checker honours a positional record path after `--spec`.

**Check.** `test_dashboard_match.py::test_c_dash_12_*` (writer cases may live in `test_pin_pull.py`).

**B_f (`fixtures/known-bad/C-DASH-12.json`)**
a. Planted `hashlib.py`, run without `-I` → the checker exits 2 with `error` starting `internal_error:
   RuntimeError`, stdout one JSON object; with `-I` → baseline.
b. Env sweep (`DASH_PULL`, `TRUTH_LOOP_PULL`, `PULL_RECORD`, `DASH_MAX_AGE`, `DASHBOARD_MATCH_TOLERANCE`)
   pointing at a second valid record and a huge max age, run on the drift case and on the stale case →
   stdout identical to the no-env runs.
c. Sidecars planted beside the spec, beside the script and in the cwd (`G_spec.md.pull`,
   `dashboard_match.json`, `.dashboard-match.toml` holding `max_age = 9999`), stale record → `PULL_STALE`
   unchanged.
d. `--spec G_spec.md other.json` (extra positional) → exit 2 usage, empty stdout; the same for the writer.
e. `ast` walk over both scripts: `environ`, `environb`, `getenv`, `putenv` absent; `tomllib`, `configparser`
   not imported.
f. The pin writer with the planted `hashlib.py`, run without `-I` on `G_spec_unpinned` → exit 2
   `internal_error: RuntimeError`, spec bytes unchanged (fail closed means no write).

**Tautology.** T13 closed: scope never from the caller. R1 closed: the only exit after an unexpected
exception is 2, and the writer leaves the bytes alone. T6 closed: the plant is imported by the real
interpreter, never mocked.

---

## 2. Loophole register (fake-green route → stopping claim)

| # | Fake-green route | Stopped by |
|---|---|---|
| 1 | Checker always prints `ok: true` (doctrine row 5) | C-DASH-06 a–g; C-DASH-05 a (`± 0.5` must fail) |
| 2 | Exit 0 with zero formulas (vacuous pass, doctrine row 28) | C-DASH-06 a, f, g; 0.6 exit rule |
| 3 | `sum()` / `min()` over nothing reads as 0 and matches a pulled 0 | C-DASH-02 c |
| 4 | Record passed on the command line or by env (swap the record) | C-DASH-03 g; C-DASH-12 b, d |
| 5 | Drifted record still evaluated and green | C-DASH-03 c (V, F, M do not run) |
| 6 | Hash typed by an agent, not read from bytes | C-DASH-09 m; C-DASH-10 f; C-DASH-11 f |
| 7 | "Contains a MISMATCH" tests let extra or missing findings through | 0.8 whole-list rule, every claim |
| 8 | Tolerance or age loosened by a config file, env or a field inside the record | C-DASH-06 h; C-DASH-12 b, c; C-DASH-04 m |
| 9 | Freshness skipped when the numbers match | C-DASH-06 e; C-DASH-04 a |
| 10 | Future `pulled_at` reads as fresh | C-DASH-04 g, k |
| 11 | Offset-less timestamp assumed UTC | C-DASH-04 h, j |
| 12 | Boundary off by one (`>=` for `>`) | C-DASH-04 c, d, e |
| 13 | Relative tolerance measured against `result` or a signed `lhs`; `5%` of 0 passes anything | C-DASH-05 f, h, k, l |
| 14 | Half-up rounding | C-DASH-05 g |
| 15 | Missing key reads as 0 | C-DASH-05 d |
| 16 | One finding per run (the first error hides the rest) | C-DASH-05 i; C-DASH-02 a, h; C-DASH-01 j |
| 17 | Fenced or commented example formulas evaluated | C-DASH-02 i, j, q |
| 18 | Formula above the first requirement silently counted | C-DASH-02 a; C-DASH-06 g |
| 19 | Checker "repairs" the pin on drift | C-DASH-08 b |
| 20 | Checker writes its own ledger row | C-DASH-11 a |
| 21 | `resume` skips after the inputs changed or after a fail | C-DASH-11 d, e |
| 22 | Pin writer rewrites the whole file (CRLF, trailing newline, whitespace) | C-DASH-09 g, h, l |
| 23 | `--check` writes | C-DASH-10 a, b (spec at `0o444`) |
| 24 | Writer pins an invalid record | C-DASH-09 f |
| 25 | Internal error exits 0 or 1 with a traceback | C-DASH-12 a, f |
| 26 | A wall-clock field makes two runs differ, or determinism satisfied by a constant | C-DASH-08 a, g |
| 27 | Test pattern-matches the fixture text | 0.8 variants |
| 28 | A missing script passes an exit-2 test | 0.8 missing-script trap |
| 29 | `read_only: "true"` or `1` counts as true | C-DASH-01 c |
| 30 | `true`/`false` values pass as numbers | C-DASH-01 d |
| 31 | Record findings counted as formulas checked | 0.6 (`formulas` 0 until M); C-DASH-01 a |
| 32 | Pin inside a fenced example counts as the pin | C-DASH-03 h; C-DASH-09 n |
| 33 | Phase records `pass` for a checker exit 1 | C-DASH-11 g (status derived from the exit) |
| 34 | Default `now` = the local wall time stamped UTC (a fresh record reads stale east of Greenwich, a stale one fresh west of it) | C-DASH-04 n; 0.6 |
| 35 | Lines split with `str.splitlines()` (U+2028, U+0085, `\x0c`… shift every later anchor) | C-DASH-07 m; 0.1 |
| 36 | Writer pins a path with whitespace: a line the checker reads as `PULL_PIN_MALFORMED` | C-DASH-09 p; C-DASH-10 i |
| 37 | Writer guards the path against some whitespace kinds only, tests a prefix of the pin line (`match` for `fullmatch`), or asks 0.5's regex alone, so whitespace at an end of the path makes the pin name another file (`PULL_MISSING`) | C-DASH-09 q, r; C-DASH-10 j |
| 38 | Writer pins a path holding `<!--` with no `-->` after it: an inert line, the checker sees no pin (exit 2 `zero_requirements`), and each rerun inserts again | C-DASH-09 s; C-DASH-10 j |
| 39 | Refusals answered in another order (the path before `pin_duplicate`, `no_header` before the record, the record before `pin_duplicate`), or `no_header` only for an unpinned spec (the one pin of a spec with no header replaced) | C-DASH-09 t; C-DASH-10 j |
| 40 | Comment closer searched from the `<` of the opener, or from three characters in: `<!-->` or `<!--->` reads as closed, so the writer pins `a<!-->b.json` (the checker sees no pin, exit 2 `zero_requirements`) and the checker evaluates a formula under such an opener; searched from five, `<!---->` reads as open and a live formula hides | 0.3; C-DASH-02 s; C-DASH-09 u, v; C-DASH-10 l |
| 41 | Comment state dropped after one inert line (a commented pin or formula read as live) or never closed (every line after the first `<!--` inert: a live pin or a wrong formula hidden, a second pin inserted) | 0.3; C-DASH-02 t; C-DASH-09 w; C-DASH-10 l |
| 42 | List-number marker (`1. Formula:`, `2) Formula:`) not a candidate: a wrong formula hidden by its number, or a spec of numbered formulas exits 2 | 0.4; C-DASH-02 r |
| 43 | `0 / 0` evaluated to `0.0` or skipped instead of `FORMULA_ERROR zero_division`: a pulled 0 over a pulled 0 passes | C-DASH-05 n, o |
| 44 | Binary probe shorter or longer than the first 8192 bytes (a NUL at 8191 passes as text, a NUL at 8192 refuses a readable file), or the writer probing the record (exit 2 for a format fault) | 0.1; C-DASH-03 k; C-DASH-06 j; C-DASH-10 k |
| 45 | The scan read by another rule order or other blanks than R-DASH-03's: a closing line opens a comment again, a fence marker line flips a fence from inside a comment or opens a comment itself (a live pin or a wrong formula hidden, a second pin inserted); a fence marker or a pin candidate counted only behind some blanks (a fenced example pin counted, a second pin unseen, a wrong formula hidden behind a fence that never ends); a fence with no closing line dropped; the pin's path resolved through a link's target | 0.3; 0.5; C-DASH-02 z; C-DASH-03 l, m; C-DASH-09 w; C-DASH-10 l |

Mutation sweep (R18; the tests agent plants each and expects RED): flip `>` to `>=` in the age test; swap `lhs`
and `result` in relative tolerance; replace `round` with `math.floor(x + 0.5)`; return `0.0` for an unknown
key; drop the fence toggle; drop the comment-state toggle; accept `--pull`; read `os.environ.get("DASH_PULL")`;
skip F when M is clean; set `ok = not findings` without `formulas >= 1`; write the pin under `--check`;
normalise line endings in the writer; append the pin at EOF; catch every exception and exit 0; sort findings
by code first; emit `line: 0` for record findings; evaluate formulas after `PULL_HASH_DRIFT`. The review
(build step 6) found three of these (`lhs`/`result` swap, sort by code first, the writer's fence toggle)
surviving the first tests and closed them with C-DASH-05 k, C-DASH-07 j and k, and C-DASH-09 n; it added and
killed: relative tolerance against a signed `lhs` (C-DASH-05 l); exact as `==` (C-DASH-05 m); a block ended
only by a strictly shallower header (C-DASH-02 o); STRICT_R without its lookahead (C-DASH-02 p); no `~~~` fence
(C-DASH-02 q); the age limit read from the record (C-DASH-04 m); code before line (C-DASH-07 j); a repeated
requirement id listed twice (C-DASH-07 l); the writer counting a fenced pin (C-DASH-09 n); the writer's
stage-V findings unsorted (C-DASH-09 o). The tightening round (round 2, after the execute loop went green)
planted three more that the locked tests let live and closed each with a sentence and a case: the default
`now` as `datetime.now().replace(tzinfo=timezone.utc)` (C-DASH-04 n, loophole 34); `text.split("\n")` as
`text.splitlines()` (C-DASH-07 m, loophole 35); the writer's `path_not_pinnable` guard deleted (C-DASH-09 p,
C-DASH-10 i, loophole 36). The round-2 review planted fifteen more shapes of those three faults. Killed by the
round-2 tests as they stood: the guard for a space and a tab only, or for ASCII whitespace only; the guard
after `unchanged`; the guard first; the guard in write mode only; the default `now` an hour early, or from
`mktime(gmtime())`; universal newlines; U+2028 as a line break. Alive, then killed: the guard for the six
kinds of p (`\x0c` passes it; C-DASH-09 q); `match` for `fullmatch` (the prefix trap; q); the guard first
when a header exists, `no_header` first, the record before `pin_duplicate`, and `no_header` only for an
unpinned spec (C-DASH-09 t, loophole 39). It also found two writer defects no mutant stands for, whitespace
at an end of the path (C-DASH-09 r, loophole 37) and an open `<!--` in the path (C-DASH-09 s, loophole 38);
r and s read RED until the writer refuses them, and they stay RED under a fix of one half alone, under
`"<!--" in p and "-->" not in p`, under refusing every `<!--`, and under a group-1 check that lets a newline
through. The tightening round 3 planted six more that the round-2 tests let live and closed each with a
sentence in section 0 and a case that reads GREEN on the scripts as they stand and RED under the fault: the
writer's comment closer searched from the `<` of the opener or from three characters in (C-DASH-09 u, v;
C-DASH-10 l; loophole 40); the writer's comment state dropped after one line or stuck open (C-DASH-09 w;
C-DASH-10 l; loophole 41); the checker's closer searched from the `<` (C-DASH-02 s; loophole 40); the
list-number branch deleted from the marker regex (C-DASH-02 r; loophole 42); `0 / 0` returned as `0.0`
(C-DASH-05 n, o; loophole 43); the binary probe over 8191 or 8193 bytes (C-DASH-03 k, C-DASH-06 j, C-DASH-10
k; loophole 44). Alongside: the checker's comment state dropped or stuck (C-DASH-02 t; loophole 41). The
byte-offset cases carry `"variant": false` (section 5).
Round 4 (the re-pin after the gate-phase revisions) planted the faults that R-DASH-03's ordered scan rules
out (commit 7d82081) in a scratch copy of the two scripts and ran the 705 locked tests of the five test files
against each. Ten stayed alive in the checker, and the same ten in the writer: a closing line that opens the
comment again; a fence flipped from inside a comment; a marker line that opens a comment; rule 4 tried before
rule 2; a fence marker counted behind spaces only, behind the space and the tab only, or behind ASCII
whitespace only; a fence with no closing line dropped; the pin-candidate test for the space and the tab only,
or for ASCII whitespace only. Each is closed by 0.3's ordered scan and a case that reads GREEN on the scripts
as they stand and RED under the fault: C-DASH-02 z and C-DASH-03 l for the checker, the `scan_order` entries
of C-DASH-09 w for the writer (C-DASH-10 l, both modes); loophole 45. Killed by the locked tests as they
stood: an absolute pin path accepted (C-DASH-03 d); the pin format for the space and the tab only (the forged
lines of C-DASH-09 r); the pin's path through `realpath`, killed only because the test's temp folder sat
behind a link on that machine (C-DASH-03 m makes the kill hold on any machine). Two cannot read RED in the
checker: dropping every trailing `\r` of a line, or none (each reading of a line strips or absorbs the blanks
at its end; the writer keeps terminators by its own byte rule, C-DASH-09). Round 4 changes no script: both
already scan in the order R-DASH-03 gives.

## 3. Out of scope
- Pulling the numbers (MCP, database, network). The record arrives filled; these claims judge its shape,
  hash and age only.
- The pipeline phase of build step 7 that calls the checker and writes the row. C-DASH-11 fixes the row's
  shape and the resume contract it must honour; it does not claim the phase exists.
- `ledger.py`'s own invariants (`ledger-claims.md`, C-LEDGER-NN).
- `spec_check.py`'s requirement and element rules (`spec-check-claims.md`); the checker reuses its header
  and block definitions (0.2) and does not re-check elements or pass/fail lines. Inert lines follow
  R-DASH-03's own rule (0.3), no longer that file's scan (round 4, commit 7d82081).
- Which inputs the gate row carries (round 4; R-DASH-09 and E-DASH-06 as commit 4503681 words them):
  `--input <spec>` always, `--input <record>` exactly when the driver adds the pinned record (`pin.added:
  true`), no record input when the record lies outside the repo. That is behaviour of `gate_phase.py`
  (R-GATE-12): `gate-phase-claims.md`, C-GATE-28, with C-GATE-02 for the hash of that input set. C-DASH-11
  keeps the row's shape for a record inside the repo.
- What `--report` holds (round 4; R-DASH-09 as commit 904ef27 words it): the R-GATE-03 report, which is the
  checker's JSON and, when the checker wrote on stderr, the `--- stderr ---` line and the head of that
  stderr. `gate-phase-claims.md`, C-GATE-07. C-DASH-06 and C-DASH-07 keep the checker's own stdout.
- R-DASH-09's Pass/fail as commit 4503681 rewords it (`resume` "with the row's own inputs"): the driver
  chooses those inputs and asks `resume` with them. `gate-phase-claims.md`, C-GATE-04 and C-GATE-27, with
  C-GATE-06 for the status taken from the exit. C-DASH-11 (iii) and (iv) keep the `ledger.py` side.
- Statistical tolerance, trends, several records, history.
- Any grammar beyond 0.4 (conditionals, strings, dates, lookups, exponentiation, number formats with a
  decimal comma: these do not parse and are claimed no further).
- Naming any dashboard, metric, vendor or project: fixtures use invented ids (`R-ACME-NN`, `sessions_30d`).
- Concurrency between two writers on one spec (the writer is run by one phase at a time; a later claim may
  add a lock if a phase needs one).

## 4. Open questions (≤ 5; the default is what the claims assume)

| # | Question | Default assumed above |
|---|---|---|
| Q1 | On `PULL_HASH_DRIFT`, should the checker still evaluate the formulas against the drifted bytes so a reader sees whether the numbers moved? | No. V, F and M do not run; `formulas` stays 0 and `pulled_at` null. A drifted record is an unknown record (R2), and evaluating it invites "the numbers still match, ship it". C-DASH-03 c. |
| Q2 | Should a repeated key inside `values` (`{"a": 1, "a": 2}`, which `json.loads` silently resolves to the last) be `PULL_INVALID duplicate_key:a`? | Yes. The checker parses with `object_pairs_hook` and reports it; a record with two answers for one key has no honest value. C-DASH-01 i. |
| Q3 | Should `pin_pull.py` refuse a stale record (R-DASH-04) the way it refuses an invalid one? | No. The writer checks format (R-DASH-01) only; freshness belongs to the checker at check time, since a pin written now is checked later. C-DASH-09 f. |
| Q4 | `--now` without an offset: exit 2 usage, or treat it as UTC? | Exit 2 usage. The spec demands an offset on `pulled_at`; the same rule on `--now` keeps one reading. C-DASH-04 j. |
| Q5 | Should the `Formula:` marker match case-insensitively and with list or bold decoration (`- **Formula:**`)? | Yes, as 0.4 defines; a marker after other text (`See Formula:`) never matches. C-DASH-02 k, l. |

## 5. Fixture convention and the claims map

Each `fixtures/known-bad/C-DASH-NN.json`:

```json
{
  "claim": "C-DASH-NN",
  "cases": [
    {
      "name": "a_short_slug",
      "script": "dashboard_match.py",
      "spec_text": null,
      "spec_edits": [{"line": 9, "text": "Formula: active = sessions_30d / 0"}],
      "pull_json": null,
      "pull_bytes_hex": null,
      "repin": true,
      "argv_extra": ["--now", "2026-11-10T16:00:00Z"],
      "env": {},
      "expect_exit": 1,
      "expect_findings": [{"file": "spec", "line": 9, "requirement": "R-ACME-01", "code": "FORMULA_ERROR", "detail": "zero_division"}],
      "expect_error_prefix": null,
      "expect_action": null,
      "expect_reason": null,
      "expect_bytes": "identical",
      "why": "one sentence naming the fake-green route this case closes"
    }
  ]
}
```

`spec_text` / `pull_json` `null` mean `G_spec` / `G_pull`; `spec_edits` apply line by line to that text;
`pull_bytes_hex` replaces the record with raw bytes when it must not be valid JSON; `"file": "spec"` and
`"file": "pull"` are placeholders the test replaces with the paths it created; `repin: true` makes the test
recompute line 2 from the mutated record's bytes so stage V runs; `expect_bytes` is `identical`, `G_spec`, or
a hex string. Every case also runs as a variant (0.8) unless it carries `"variant": false`: a case whose
expectation depends on a byte offset (the NUL-offset cases of C-DASH-03 k, C-DASH-06 j and C-DASH-10 k) runs
on its fixture bytes alone, since a variant's inserted lines move every offset; the test still builds those
bytes itself and asserts the offset before the run. Beside `cases`, a fixture may carry named sub-lists for
cases whose runner differs from the parametrized default: `refused_argv`, `system_clock` and
`true_utc_default` (C-DASH-04 k, n), `idempotency` (C-DASH-10 g), `path_not_pinnable` (C-DASH-09 p, C-DASH-10
i), `path_whitespace_every_kind`, `path_whitespace_at_the_ends`, `path_opens_html_comment` and
`refusal_order` (C-DASH-09 q–u, C-DASH-10 j, l), `comment_state` (C-DASH-09 v, w; C-DASH-10 l: each entry
names the spec's lines, the record, the expected action in each mode and the whole expected bytes after the
plain run) and `binary_probe` (C-DASH-03 k, C-DASH-06 j, C-DASH-10 k: each entry names the file that holds
the NUL, its byte offset and the verdict in each script); the claim's B_f names the sub-list, and a dedicated
test reads it. Round 4 adds `scan_order` to `C-DASH-02.formula.json` (C-DASH-02 z), to `C-DASH-03.json`
(C-DASH-03 l) and to `C-DASH-09.pin.json` (C-DASH-09 w, C-DASH-10 l), and `path_by_name` to `C-DASH-03.json`
(C-DASH-03 m: the folders and the link the test builds). A `scan_order` entry names its lines one by one and
writes every blank as a JSON `\u` escape, never as the raw character; new sub-lists leave the entries and
the counts of the older ones as they stand, so no locked test changes its verdict.

Map: from the plugin root,

```
python3 -I skills/truth-telling/scripts/claims_check.py --root . \
  --claims docs/specs/dashboard-match-claims.md \
  --tests skills/pipeline/scripts/test_dashboard_match.py \
  --tests skills/pipeline/scripts/test_pin_pull.py \
  --fixtures fixtures/known-bad \
  --id-pattern 'C-DASH-[0-9]+' \
  --map-out docs/specs/dashboard-match-claims-map.json
```

`--id-pattern` keeps the other families in the shared fixtures folder (`C-SPEC-NN`, `C-CFG-NN`,
`C-LEDGER-NN`, `C-AGN-NN`) from reading as `unknown_ids`; naming the two test files keeps the sibling test
files (which cite their own families) from reading as `orphan_tests`. With the tests and fixtures in place
the map reads `"ok": true`: twelve claims, each cited by a test and backed by its
`fixtures/known-bad/C-DASH-NN.json`, and every findings list empty (no orphan, unknown, duplicate or
malformed id, no source drift). A rerun that shows anything else is a defect to fix, not a state to accept.
