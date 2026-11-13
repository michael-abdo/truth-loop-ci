# Claims-check source pins — claims (truth-loop v2)

> source: ../../skills/truth-telling/references/TRUTH-TELLING-DESIGN.md sha256:7b77eef2d8a768f636027a2ac8467ae8ec55a081001638f1c82b9470f78b5196

Written against the doctrine pinned above (★ The Loop; §2.2 evidence classes; §2.7 T1, T2, T3, T10,
T11, T12, T13; R1, R6, R7, R9, R13, R14, R17, R18; §4) and this round's change request: a claims-file
line that starts like a source pin but does not hold `<path> sha256:<64 hex>` on that same line must
become a finding, never a silent drop.

**Reference build ("today").** The code under change is `skills/truth-telling/scripts/claims_check.py`
at base commit `06e7629` of `truth-loop/v2`: 254 lines, sha256
`a998f1fb38e31199214488ce9c77f29d23db647fbdd673efb140909874c44b8f`. Every "today" below means that file.
It is named here and not pinned: the build rewrites it, so a pin would turn this doc's own map red the
moment the fix lands, and re-pinning would have the builder edit the claims (R5, R14). The baseline
fixture comes from `skills/truth-telling/scripts/test_claims_check.py` at the same commit (sha256
`d19fa9189c773353e75d76f39cfc30343ead86ac3df83c45791cf25e89f2799b`). R-DASH-03 in
`dashboard-match-spec.md` served as the model for a candidate-line versus well-formed-line rule
(context only, not a source).

**Scope:** the pin handling of `claims_check.py` and the report around it. **Tests:** added to
`skills/truth-telling/scripts/test_claims_check.py`, reusing its `repo` fixture (0.6); its 12 existing
tests stay as they are (C-PIN-06 (f)). **Known-bad fixtures:** `fixtures/known-bad/C-PIN-NN.json` (§6).
**Claim ↔ test map:** `docs/specs/claims-check-claims-map.json`, written by the workflow (§6), never by hand.

**The defect, observed today** (2026-11-12, reference build, scratch fixtures, table 0.8): a pin wrapped
onto two lines before `sha256:` reads exit 0, `counts.source_pins` 0, `source_drift` `[]`. The pinned file
is never checked and nothing says so. The same silent drop hits a hex shorter than 64, a hex split across
lines, a missing path, an empty pin, a path holding a blank, a misspelled keyword, a bold run closed after
the colon, and prose that starts like a pin.
**Correction to the change request:** an upper- or mixed-case hex does not drop silently today. The
`re.I` flag of today's pattern also lets `A-F` into its hex group, so the line counts as a pin and reports
`changed` drift (exit 1) even when the bytes match: red, but for the wrong reason, and counted as a
checked pin. After the fix it is a malformed pin (C-PIN-02 (u1), (u2)). That reading is this doc's, not
Mike's: Q6 (§5) asks him to confirm it. If he answers otherwise, only the rows that carry it change
(C-PIN-02 (u1), (u2); C-PIN-03 (f); C-PIN-07 (c)), and with them the words in 0.3, 0.4, 0.8 and loophole 5.

---

## 0 · Shared definitions (every claim uses these words with exactly these meanings)

### 0.1 Reading a claims file (today's reading, kept)
- Bytes decode as UTF-8; undecodable bytes become U+FFFD (today: `open(path, encoding="utf-8",
  errors="replace")`). The replacement character shows in an entry's `text` and in a drift `path`
  (C-PIN-03 (n); C-PIN-02 (z2)); an undecodable byte inside the keyword leaves no candidate (C-PIN-01 (y)).
  Dropping the byte (`errors="ignore"`), a strict decode, surrogate escapes, backslash escapes or a Latin-1
  read would flag other lines, print other text or crash. A byte-order mark stays what it reads as, U+FEFF
  (no `utf-8-sig`): it is no blank, so a first line it leads starts no candidate (C-PIN-01 (z); Q4).
- Lines are what Python's text mode yields with universal newlines: a line ends at `\n`, at `\r\n`, or at
  a lone `\r` (today: `for line in f`). Line numbers start at 1 and restart at 1 for each claims file.
  Nothing else ends a line: a vertical tab, a form feed, U+001C to U+001E, NEL (U+0085), U+2028 and U+2029
  stay inside their line. `str.splitlines()` would end it there, shift every later number and start a pin
  in the middle of a line (C-PIN-02 (z3); C-PIN-04 (j)).
- Every line is judged by its own text. No fence, HTML comment, indentation or quote-depth exemption:
  today's pin scan and claim-definition scan are both fence-blind, and a pin inside a fence counts today
  (Q3).
- A **blank** is a character that Python's `re` `\s` matches on `str` (space and tab among them);
  `str.strip()` removes the same set from both ends of a line. On Python 3.14 that set holds 29
  characters: U+0009 to U+000D, U+001C to U+0020, U+0085, U+00A0, U+1680, U+2000 to U+200A, U+2028,
  U+2029, U+202F, U+205F and U+3000. `re.ASCII`, a `[ \t]` class or an ASCII-only strip would miss most
  of them (C-PIN-01 (x); C-PIN-02 (w); C-PIN-04 (c2)).

### 0.2 Pin candidate
A line L is a **pin candidate** when `CAND.match(L)` succeeds, with

`CAND = re.compile(r"^\s*(?:>\s*)?(?:\*\*)?source(?:\*\*)?:", re.IGNORECASE)`

In words: from the start of the line, optional blanks, at most one `>` with optional blanks after it, an
optional `**`, the word `source` in any letter case, an optional `**`, then a colon right away. CAND is
today's `pin_re` (claims_check.py line 66) cut after the colon, so every line that parses as a pin today
is a candidate. Only the line's start decides; nothing after the colon makes a line more or less of a
candidate.

| The line starts with | Candidate | Why |
|---|---|---|
| `> source: page.html sha256:<64 hex>` | yes | the canonical form |
| `source: page.html` | yes | `>` is optional |
| `Source: the design review notes` | yes | any letter case; prose after the colon does not matter |
| `   >   source:` | yes | blanks before and after `>` |
| `**source**: x` · `> **Source**: x` · `**source:** x` | yes | an optional `**` on either side of the word |
| `Read the source: it pins the spec.` | no | `source` is not at the start |
| `the source file says so` · `source references no …` | no | no colon right after the word |
| `> sources: x` · `   sources[0]: tool` | no | `sources` is another word |
| `> source : x` | no | a blank before the colon (Q4) |
| `- source: x` · `>> source: x` · `> ** source**: x` · `#### source: x` | no | list marker, a second `>`, a blank after `**`, a header (Q4) |
| `resource: x` · `sourced: x` · `opensource: x` | no | another word |
| `> sha256:<64 hex>` | no | the second half of a wrap; its first half is the candidate |

A table row whose first cell holds `source: x` is no candidate either (the line starts with `|`).

### 0.3 Well-formed pin
A candidate is **well-formed** when

`WELL = re.compile(r"^\s*(?:>\s*)?(?:\*\*)?source(?:\*\*)?:\s*(\S+)\s+sha256:([0-9a-f]{64})", re.IGNORECASE)`

matches it (today's `pin_re`, character for character) **and** the captured hex (group 2) holds only the
lower-case characters `0-9` and `a-f`.
- **path** = group 1: the first run of non-blank characters after the colon, exactly as written
  (backticks, `./` and `../` included).
- **sha256** = group 2: the 64 characters right after the keyword `sha256:` (keyword in any letter case).
- Nothing is anchored after the 64th hex character. Whatever follows it (`(frozen)`, a period, a 65th hex
  digit) is ignored, exactly as today (Q2).
- The one change from today: today's `re.I` lets `A-F` into the hex group. After the fix such a line is
  not well-formed.
- Every well-formed line is a candidate (WELL begins with CAND).

**Resolution and drift (today's, kept).** An absolute path is used as is. A relative path joins the folder
of its claims file: `os.path.join(os.path.dirname(<the --claims value>), path)`, never the cwd and never
`--root`. A pin drifts when the resolved path is not a regular file, giving exactly
`{"path": <path as written>, "problem": "missing"}` (a folder or a dangling link reads missing), or when
the file's bytes hash to another value, giving exactly `{"path": <path as written>, "problem": "changed",
"now": <first 12 hex of the file's sha256>, "pinned": <first 12 hex of the pin>}`. `source_drift` lists
these in `--claims` order, then in line order.

### 0.4 Malformed pin
A **malformed pin** is a candidate that is not well-formed. Typical shapes, each a B_f row of C-PIN-03: a
pin wrapped onto two lines before or after `sha256:`, a hex split across lines, a hex shorter than 64, an
upper- or mixed-case hex, a missing path, an empty pin, a path holding a blank, a misspelled keyword
(`sha256=`, `sha-256:`, `sha512:`, `md5:`), a non-hex letter inside the 64, a bold run closed after the
colon (Q1), and prose that starts like a pin.

### 0.5 Output contract (exit 0 and exit 1)
- `findings` gains exactly one key, `malformed_pins`: a JSON list, present in every exit-0 and exit-1
  report and in the map's copy of the report, `[]` when no candidate is malformed.
- One entry per malformed pin, with exactly three keys:
  - `claims_file`: `os.path.relpath(<the --claims value>, <os.path.abspath of --root>)`, the same string
    as the `path` of that file's entry in the map's `sources` list;
  - `line`: a JSON integer ≥ 1 (never a string, never a boolean), the line's number by 0.1;
  - `text`: the line after `str.strip()`, nothing else removed or rewritten.
- Entries sort by the claims file's position among the `--claims` arguments, then by ascending line. No
  dedupe: two malformed lines with the same text give two entries.
- A malformed pin adds nothing anywhere else: no `counts.source_pins`, no `source_drift` entry (its path is
  never resolved or hashed), no new count, no other finding.
- `ok` = all eight findings are empty; `exit` = 0 when `ok`, else 1.
- Kept unchanged (C-PIN-06): the report keys `ok`, `exit`, `counts`, `fixtures_checked`, `findings`,
  `map_hash`; the six `counts` keys `claims`, `test_files`, `claims_with_tests`, `known_bad`,
  `source_pins`, `table_row_definitions`; the seven other findings and their values; the map keys
  `header`, `id_pattern`, `sources`, `claims`, `tests`, `report`, `hash`; the header text; the hash recipe;
  exit 2 with `{"ok": false, "error": "claims file missing: <the --claims value>", "exit": 2}`.
- Key order inside JSON objects is not part of the contract; byte-identical output across runs is
  (C-PIN-08).

### 0.6 Baseline fixtures G and S
**G** = the `repo` fixture of `test_claims_check.py` at base `06e7629`, byte for byte (UTF-8, `\n`):

| path under the fixture root | content (Python literal) |
|---|---|
| `docs/page.html` | `"<h1>rule 5</h1>"` (no newline) |
| `docs/x-claims.md` | `G_CLAIMS` below (8 lines) |
| `tests/test_vault.py` | `'def test_c_v_01():\n    """@claim C-V-01"""\n    assert True\n'` |
| `tests/test_audit.py` | `'def test_c_v_02():\n    expect_pass("C-V-02", run)\n'` |
| `tests/helper.py` | `"# not a test file, cites nothing\n"` |
| `fixtures/known-bad/C-V-01.json` | `"{}"` |
| `fixtures/known-bad/C-V-02.sql` | `"select 1"` |

```python
PIN = "d781a37f6369346ee81b1c1449d6af7fda2677d53880ec4dafc8ff1416bee19e"  # sha256("<h1>rule 5</h1>")
G_CLAIMS = (
    "# claims\n"                                           # line 1
    "> source: page.html sha256:" + PIN + "\n"             # line 2: the pin
    "\n"                                                   # line 3
    "#### C-V-01 · no email leaves the gate\n"             # line 4
    "body\n"                                               # line 5
    "\n"                                                   # line 6
    "**C-V-02** every vault read logs\n"                   # line 7
    "see C-V-01 again (a mention, not a definition)\n"     # line 8
)  # sha256 of these bytes: d5ff9b8c07d03c1bd4d9b68c4a50bb43e50e7430195a18ed2a2393c82ebc4d0b
```

The runs use the form of the existing `check()` helper: `--root <fixture root> --claims <root>/docs/x-claims.md
--tests <root>/tests --fixtures <root>/fixtures/known-bad`, all absolute, plus the case's own flags.
"G, line 2 replaced by X" means G_CLAIMS with its line 2 replaced by the text X, which may hold `\n`
(later lines shift). "G plus X as line 3" means X inserted as a new line 3 (the pin stays on line 2).
`{PIN}` in a row stands for PIN; `{PIN_UPPER}` for PIN in upper case; `{PIN[:k]}` for its first k
characters. **W** = G, line 2 replaced by `> source: page.html` + `\n` + `> sha256:{PIN}` (the headline
wrap; the malformed line is line 2).

**S** (busy) = G with these files changed; every old finding is non-empty at once, plus one wrapped pin:

```python
S_CLAIMS = (
    "# claims\n"                                           # 1
    "> source: page.html sha256:" + PIN + "\n"             # 2  well-formed; drifts: page edited
    "> source: gone.md sha256:" + PIN + "\n"               # 3  well-formed; drifts: missing
    "> source: page.html\n"                                # 4  malformed: wrapped
    "> sha256:" + PIN + "\n"                               # 5  no candidate
    "\n"                                                   # 6
    "#### C-V-01 · no email leaves the gate\n"             # 7
    "#### C-V-01 · defined twice\n"                        # 8  duplicate id
    "**C-V-02** every vault read logs\n"                   # 9
    "#### C-V-03 · nobody tests me\n"                      # 10 orphan claim, no known-bad
)  # sha256 of these bytes: 41ce56776db4566dae26c4e27414614fbe443c4341049c39781fd893ecb7441f
S_FILES = {
    "docs/page.html": "<h1>rule 5, edited</h1>",           # sha256 prefix 0e5a9d583c1d
    "tests/test_vault.py": 'def test_c_v_01():\n    """@claim C-V-01 C-V-XX C-V-99"""\n    assert True\n',
    "tests/test_other.py": "def test_nothing():\n    pass\n",       # new file: an orphan test
    "fixtures/known-bad/C-Z-01.json": "{}",                         # new file: an unknown id
}
```

S after the fix: exit 1; `counts` = claims 3, test_files 3, claims_with_tests 2, known_bad 2,
source_pins 2, table_row_definitions 0; `orphan_claims` `["C-V-03"]`; `orphan_tests`
`["tests/test_other.py"]`; `unknown_ids` `{"C-V-99": ["tests/test_vault.py"], "C-Z-01":
["fixtures/known-bad/C-Z-01.json"]}`; `missing_known_bad` `["C-V-03"]`; `duplicate_ids` `["C-V-01"]`;
`malformed_ids` `{"C-V-XX": ["tests/test_vault.py"]}`; `source_drift` `[{"path": "page.html", "problem":
"changed", "now": "0e5a9d583c1d", "pinned": "d781a37f6369"}, {"path": "gone.md", "problem": "missing"}]`;
`malformed_pins` `[{"claims_file": "docs/x-claims.md", "line": 4, "text": "> source: page.html"}]`.
Today S prints the same minus `malformed_pins`.

### 0.7 Evidence floor for every test
- **Evidence:** E1 (exit code) **and** E3 (stdout parsed as one JSON object, plus the `--map-out` file where
  a claim says so) from a separate `python3 -I` subprocess the test starts: `[sys.executable, "-I",
  SCRIPT, …]`. Never an in-process import of the script, never `ok` alone, never the exit code alone.
- **Oracle (R17):** expected lines, texts, paths and counts come from the fixture text the test wrote
  (`index + 1`, `str.strip()` of that line, the folder the test chose), or from the constants this doc
  froze (H1, H2, the file digests). Never read back from the script's output.
- **Key presence:** assert `"malformed_pins" in report["findings"]` before reading it. Never
  `.get("malformed_pins", [])` or any default: today the key does not exist, so a defaulted read greens
  every "no finding" row today, and after a build that never adds it (T2).
- **Whole-report comparison:** every case compares `exit`, `ok`, `counts.source_pins`, the full
  `source_drift` list, the full `malformed_pins` list and the other six findings (empty unless the case
  says otherwise). A stray entry (a flagged prose line, a doubled entry, a drift entry for a malformed
  line) reads red.
- **Variants (no fixture echo, T12):** every case of C-PIN-01 … C-PIN-05 whose claims file is G_CLAIMS,
  or G_CLAIMS with lines replaced or inserted, runs a second time with 1–3 lines `filler <k>` inserted
  after line 1 and `page.html` renamed to a random name of 3–8 lower-case letters plus `.html`, everywhere
  the case writes or expects it (the pin text, every page file the case writes, decoys included, the drift
  `path`, the expected `text`). The line-ending cases (C-PIN-02 (k), (l); C-PIN-04 (d), (e)) are exempt,
  and so are the cases with two claims files (C-PIN-02 (v); C-PIN-04 (f), (g2)): they run once.
  Every expected line moves by the number inserted. The seed comes from `CLAIMS_CHECK_TEST_SEED` (random when
  unset) and is printed with the name and the shift, so a red variant replays.
- **Missing-script trap:** a missing or renamed script makes `python3 -I` exit 2 with empty stdout. Every
  test parses stdout as JSON, and the exit-2 test also asserts the error text, so a missing script reads
  red.
- **One run per case**, no retry (R13); each case builds its own fixture root.
- **Red today:** every test that asserts the new key or an entry reads red against the reference build.
  A test that checks only kept behaviour (the kept rows of C-PIN-02, C-PIN-06 (c), (e), C-PIN-08 (b)–(d))
  reads green today: list it as green by design and prove it can fail with the first mutant group of §3,
  planted in a scratch copy of today's script.

### 0.8 Today versus after the fix (G, line 2 replaced; observed on the reference build)

| Line 2 of G becomes | Today: exit · source_pins · source_drift | After the fix |
|---|---|---|
| `> source: page.html` then `> sha256:{PIN}` (wrap before the keyword) | 0 · 0 · `[]` (silent) | 1 · 0 · `[]` · one entry at line 2 |
| wrap after `sha256:` · hex split 32 + 32 | 0 · 0 · `[]` | 1 · 0 · `[]` · one entry at line 2 |
| hex of 63, 12 or 0 characters | 0 · 0 · `[]` | 1 · 0 · `[]` · one entry |
| missing path · empty pin · a blank inside the path | 0 · 0 · `[]` | 1 · 0 · `[]` · one entry |
| `sha256=` · `sha-256:` · `sha512:` · `md5:` · a `g` inside the hex | 0 · 0 · `[]` | 1 · 0 · `[]` · one entry |
| `**source:** page.html sha256:{PIN}` | 0 · 0 · `[]` | 1 · 0 · `[]` · one entry (Q1) |
| `Source: the design review notes` | 0 · 0 · `[]` | 1 · 0 · `[]` · one entry |
| a fenced example `> source: <path relative to the claims file> sha256:<hex>` | 0 · 0 · `[]` | 1 · 0 · `[]` · one entry at line 3 (Q3) |
| `{PIN_UPPER}` or the first 10 hex upper-cased (the right hash) | 1 · 1 · `changed`, pinned `D781A37F6369` | 1 · 0 · `[]` · one entry |
| trailing text · a trailing period · a 65th hex digit | 0 · 1 · `[]` | unchanged (Q2) |
| `SOURCE:`/`SHA256:` · `Source:` · no `>` · no blanks · tabs · `**source**:` · `> **Source**:` · CRLF file · lone `\r` after line 1 · pin inside a fence | 0 · 1 · `[]` | unchanged |
| an absolute path to a missing file | 1 · 1 · `missing` | unchanged |
| `Read the source: …` · `- source: …` · `> source : …` · `> sources: …` · `>> source: …` | 0 · 0 · `[]` | unchanged: no candidate (Q4) |
| a form feed, no-break space, ideographic space or em space before the `>` or between it and `source:` | 0 · 0 · `[]` (silent) | 1 · 0 · `[]` · one entry; `str.strip()` takes the outer blanks, the inner ones stay |
| `so` + an undecodable byte + `urce: page.html sha256:{PIN}` | 0 · 0 · `[]` | unchanged: the byte reads as U+FFFD, so no candidate |
| the first two lines of G become one line: U+FEFF (a byte-order mark) + `> source: page.html sha256:{PIN}` | 0 · 0 · `[]` | unchanged: U+FEFF is no blank, so no candidate (Q4) |
| no-break, ideographic and em spaces as the blanks of a well-formed pin | 0 · 1 · `[]` | unchanged |
| path `./gone.html` · a path in back-quotes · a path holding an undecodable byte | 1 · 1 · `missing`, the path as written (the byte as U+FFFD) | unchanged |
| a line separator, a form feed or NEL inside a line, ahead of a pin-like tail | 0 · 0 · `[]` | unchanged: the tail starts no pin |
| a wrapped pin whose path holds an undecodable byte | 0 · 0 · `[]` (silent) | 1 · 0 · `[]` · one entry with U+FFFD in its text |

---

## 1 · Claims

#### C-PIN-01 · A pin candidate is decided by the start of its line alone; prose that only mentions "source" is none
**Predicate.** For every line L of every `--claims` file (0.1): when `CAND.match(L)` succeeds (0.2), L
yields exactly one pin or exactly one `malformed_pins` entry; otherwise it yields neither. Formally, with C
the candidate lines of a run, P ⊆ C the well-formed ones and M = C \ P: `counts.source_pins == |P|`,
`len(findings.malformed_pins) == |M|`, and the set of `(claims_file, line)` pairs of the entries equals M.
A non-candidate line changes no field of the report.
**Scope.** Every line of every claims file, fenced lines included (0.1). A line that starts like a pin is a
candidate whatever follows its colon: a prose line `Source: the design review notes` at the start of a
line is a candidate and, holding no pin, a finding (reword it, or start it with a list marker).
**Evidence.** E1 + E3 (0.7).
**Violation.** A candidate that yields nothing (today's fail-open), one that yields both a pin and an
entry, or a non-candidate (prose) that yields an entry.
**Check.** One fixture root per case, compared per 0.7.
**B_f** (G, line 2 replaced; each case expects exit 1, `ok` false, `source_pins` 0, `source_drift` `[]`,
`malformed_pins` exactly `[{"claims_file": "docs/x-claims.md", "line": 2, "text": <the line stripped>}]`,
the other six findings empty). One case per line:
- (a) `Source: the design review notes`
- (b) `SOURCE: page.html`
- (c) `source: page.html`
- (d) `   >   source: page.html` → text `>   source: page.html`
- (e) a tab, `>`, a tab, `source:`, a tab, `page.html` → text `>` + tab + `source:` + tab + `page.html`
- (f) `**source**: page.html`
- (g) `> **Source**: page.html`
- (h) `**source:** page.html sha256:{PIN}` (the bold closed after the colon; Q1)
- (i) `>source:`
- (j) lines 2–4 = a line of three backticks, `> source: <path relative to the claims file> sha256:<hex>`, a
  line of three backticks → one entry at line 3 with that text (Q3).
- (x) line 2 = a form feed, a no-break space, `>`, an ideographic space (U+3000), an em space (U+2003),
  `source: page.html` → text `>` + U+3000 + U+2003 + `source: page.html`. Any blank of 0.1 counts;
  `str.strip()` drops the outer ones and the inner ones stay.

Today every one of these reads exit 0 with nothing reported.
**Known-good** (G plus the line as line 3; each case expects exit 0, `ok` true, `source_pins` 1,
`source_drift` `[]`, `malformed_pins` `[]`). One case per line:
- (k) `Read the source: it pins the spec.`
- (l) `the source file says so`
- (m) `source references no os.environ name` (the shape of a real line in `spec-check-claims.md`)
- (n1) `  sources, formulas, requirement_ids, findings` and (n2) `   sources[0]: tool` (real shapes in
  `dashboard-match-claims.md`)
- (o) `> sources: page.html sha256:{PIN}`
- (p) `> source : page.html sha256:{PIN}`
- (q) `- source: page.html sha256:{PIN}`
- (r) `>> source: page.html sha256:{PIN}`
- (s) `> ** source**: page.html`
- (t) `| source: page.html | x |`
- (u) `#### source: page.html`
- (v1) `resource: page.html`, (v2) `sourced: page.html`, (v3) `opensource: page.html`
- (w) `> sha256:{PIN}`
- (y) no line 3: G's line 2 replaced by `so`, one undecodable byte (0xFF), then `urce: page.html` and
  `sha256:{PIN}` after a blank → exit 0, `ok` true, `source_pins` 0, `malformed_pins` `[]`. The byte reads
  as U+FFFD (0.1), so the line starts no candidate.
- (z) no line 3: G's first two lines replaced by one first line, U+FEFF (a byte-order mark, bytes EF BB BF)
  followed by `> source: page.html sha256:{PIN}` → exit 0, `ok` true, `source_pins` 0, `malformed_pins`
  `[]`. U+FEFF is no blank (0.1), so the line starts no candidate; a `utf-8-sig` read would count a pin
  here (Q4).

Rows (o)–(s) and (z) encode the Q4 default. Today these rows read red only for the missing key (exit 0 and
`source_pins` 1 already hold; for (y) and (z) `source_pins` 0).
**B_o.** C-PIN-07 (a): the real docs' prose lines that start with `source` or `sources` stay silent.
**Mutants.** Candidate case-sensitive → (a), (b), (g); `>` required → (a)–(c), (f), (h); no leading
blanks → (d), (e); no `**` → (f)–(h); the pattern searched anywhere in the line (anchor dropped) → (k);
the colon dropped from CAND → (m), (n1), (n2) and C-PIN-07; a blank allowed before the colon → (p); a list
marker allowed → (q); `sources` allowed → (o); several `>` allowed → (r); fenced lines skipped → (j);
blanks limited to ASCII (`re.ASCII`, a `[ \t]` class) → (x); lines split with `splitlines()` → (x); the
entry's `text` stripped of ASCII blanks only, or NFKC-normalised → (x); an undecodable byte dropped
(`errors="ignore"`) or read strictly → (y); a byte-order mark taken for a blank (in the candidate pattern
alone, or in both patterns), cut off every line, or stripped by a `utf-8-sig` read → (z).
**Tautology.** A test that asserts only "an entry exists" passes a script that flags line 1 or the whole
file: each case compares the entry's line and text. A test with only malformed rows passes a script that
flags every line holding "source": the known-good rows close that. The key-presence rule (0.7) stops a
defaulted `[]` from greening the known-good rows today. Each case is its own fixture root, so one row
cannot satisfy another.

#### C-PIN-02 · A well-formed pin parses, resolves and drifts exactly as today; an upper-case hex no longer counts as one
**Predicate.** Every well-formed line (0.3) is one pin: counted once in `counts.source_pins` and
drift-checked by the resolution and drift rules of 0.3, with today's entry shapes (`missing`: exactly the
keys `path`, `problem`; `changed`: exactly `path`, `problem`, `now`, `pinned`, the last two the first 12
hex characters). A line whose only flaw is an `A-F` in its hex is not well-formed: no pin, no drift entry,
one `malformed_pins` entry.
**Scope.** Every well-formed line of every claims file; relative pins resolve per claims file (a pin in
`a/y-claims.md` against `a/`, one in `b/z-claims.md` against `b/`).
**Evidence.** E1 + E3.
**Violation.** A pin that parses today stops parsing (the count drops and the file goes unchecked),
resolves against the cwd or `--root`, or reports another drift entry; an upper-case hex still counted and
drift-checked.
**Kept forms** (G, line 2 replaced; each exit 0, `ok` true, `source_pins` 1, `source_drift` `[]`,
`malformed_pins` `[]`):
- (a) `> SOURCE: page.html SHA256:{PIN}`
- (b) `Source: page.html sha256:{PIN}`
- (c) `source: page.html sha256:{PIN}`
- (d) `>source:page.html sha256:{PIN}`
- (e) a tab, `>`, a tab, `source:`, a tab, `page.html`, a tab, `sha256:{PIN}`
- (f) `**source**: page.html sha256:{PIN}`
- (g) `> **Source**: page.html sha256:{PIN}`
- (h) `> source: page.html sha256:{PIN} (frozen 2026-11-12)`
- (i) `> source: page.html sha256:{PIN}.`
- (j) `> source: page.html sha256:{PIN}0` (a 65th hex digit; the first 64 are the pin; Q2)
- (k) G with every `\n` written as `\r\n`
- (l) G with the `\n` after line 1 written as a lone `\r` (the pin still sits on line 2)
- (m) the pin on line 3 between two lines of three backticks (lines 2 and 4)
- (w) line 2 = a no-break space, `>`, an ideographic space, `source:`, an em space, `page.html`, a
  no-break space, `sha256:{PIN}`: every blank that `\s` matches works as a blank of a pin (0.1)
- (z3) line 2 = `note`, U+2028, `and`, a form feed, `more`, NEL, then `> source: page.html sha256:{PIN}` →
  `source_pins` 0 here, not 1: only `\n`, `\r\n` and a lone `\r` end a line (0.1), so the tail starts no pin

**Drift (kept):**
- (n) `docs/page.html` rewritten to `<h1>rule 5, edited</h1>` → exit 1, `source_pins` 1, `source_drift` ==
  `[{"path": "page.html", "problem": "changed", "now": "0e5a9d583c1d", "pinned": "d781a37f6369"}]`,
  `malformed_pins` `[]`.
- (o) `docs/page.html` deleted → `[{"path": "page.html", "problem": "missing"}]`, exit 1.
- (p) `docs/page.html` replaced by a folder → the same as (o).
- (q) line 2 = `> source: ../page.html sha256:{PIN}`, the pinned bytes at `<root>/page.html`, and
  `docs/page.html` rewritten to `<h1>decoy</h1>` → exit 0, no drift.
- (r1) resolution decoys, cwd = `<root>/elsewhere` (a folder the test makes), `--claims` and `--root`
  absolute: `docs/page.html` = `<h1>other</h1>`, `<root>/page.html` and `<root>/elsewhere/page.html` = the
  pinned bytes → exit 1, `source_drift` == `[{"path": "page.html", "problem": "changed", "now":
  "a3732e093ea4", "pinned": "d781a37f6369"}]`.
- (r2) the same layout with the bytes swapped (`docs/page.html` = the pinned bytes, both decoys =
  `<h1>other</h1>`) → exit 0, no drift.
- (s) cwd = the fixture root, `--root .`, `--claims docs/x-claims.md` (relative), `--tests` and
  `--fixtures` absolute → exit 0, no drift.
- (t) line 2 = `> source: {ABS} sha256:{PIN}` where `{ABS}` is an absolute path that the test builds at run
  time under its own temp folder, to a file that does not exist → exit 1, `source_drift` ==
  `[{"path": <that path>, "problem": "missing"}]`.
- (v) two claims files: `<root>/a/y-claims.md` = `> source: page.html sha256:<sha256 of a/page.html>` and
  `#### C-V-01 · a`; `<root>/b/z-claims.md` = `> source: page.html sha256:<sha256 of b/page.html>` and
  `**C-V-02** b`; `a/page.html` = `<h1>a</h1>`, `b/page.html` = `<h1>b</h1>`; run with `--claims
  <root>/a/y-claims.md --claims <root>/b/z-claims.md` → exit 0, `source_pins` 2, no drift. Then
  `b/page.html` rewritten to `<h1>b2</h1>` → exactly one drift entry, `{"path": "page.html", "problem":
  "changed", "now": <first 12 of sha256("<h1>b2</h1>")>, "pinned": <first 12 of sha256("<h1>b</h1>")>}`.
- (x) line 2 = `> source: other.html sha256:{PIN}`, line 3 = `> source: gone.html sha256:{PIN}`, and
  `docs/other.html` = `<h1>other</h1>` → exit 1, `source_pins` 2, `source_drift` == `[{"path":
  "other.html", "problem": "changed", "now": "a3732e093ea4", "pinned": "d781a37f6369"}, {"path":
  "gone.html", "problem": "missing"}]`: both pins count, and their entries keep line order.
- (y) line 2 = `> source: ./gone.html sha256:{PIN}` → `source_drift` == `[{"path": "./gone.html",
  "problem": "missing"}]`: the path prints as written, never normalised.
- (y2) line 2 = `> source: ./other.html sha256:{PIN}` and `docs/other.html` = `<h1>other</h1>` →
  `source_drift` == `[{"path": "./other.html", "problem": "changed", "now": "a3732e093ea4", "pinned":
  "d781a37f6369"}]` (the same rule on the `changed` branch).
- (z) line 2 = `> source:`, the path `page.html` between two back-quotes, then `sha256:{PIN}` →
  `source_drift` == one `missing` entry whose path keeps the back-quotes: the path is the first run of
  non-blank characters (0.3).
- (z2) line 1 = `# cl` + an undecodable byte + `aims`, line 2 = `> source: pa` + an undecodable byte +
  `ge.html`, then `sha256:{PIN}` → `source_drift` == one `missing` entry whose path is `pa` + U+FFFD +
  `ge.html` (0.1).

**Upper-case hex (the one change):**
- (u1) line 2 = `> source: page.html sha256:{PIN_UPPER}` → exit 1, `ok` false, `source_pins` 0,
  `source_drift` `[]`, `malformed_pins` == `[{"claims_file": "docs/x-claims.md", "line": 2, "text":
  "> source: page.html sha256:" + PIN_UPPER}]`. Today: exit 1, `source_pins` 1, a `changed` entry with
  pinned `D781A37F6369`.
- (u2) the same with only the first 10 hex characters upper-cased.

Today (a)–(t) and (v)–(z3) hold except for the missing key; (u1) and (u2) read wrong.
**B_o.** C-PIN-07 (a): every real pin (11 at t_fix) parses with its path as written.
**Mutants.** `(?:>\s*)?` dropped from the pin pattern → (a), (d), (e), (g) and C-PIN-07; `re.I` dropped
from the pin pattern → (a), (b), (g); `>` required in the pin pattern → (b), (c), (f); an anchor after the
hex (`\s*$`) → (h)–(j); `{64,}` → (j); resolve against the cwd → (r1), (r2) and most rows; resolve against
`--root` → (q), (r1), (r2); `os.path.exists` for `os.path.isfile` → (p); full hashes in `now`/`pinned` →
(n); lines split at `\n` only (a lone `\r` stays inside a line) → (l); fenced lines skipped → (m); hex
accepted in any case → (u1), (u2); hex lower-cased and accepted → (u1) reads exit 0; blanks limited to
ASCII → (w); a Latin-1 read → (w), (z2); another decode (`ignore`, strict, surrogate escape, backslash
escape) or an ASCII-only path class → (z2); `./` or back-quotes stripped from a drift path → (y), (z);
`normpath` on a `changed` path → (y2); drift entries sorted by path, or cut to the first → (x);
`splitlines()` → (z3).
**Tautology.** Each kept row asserts `source_pins` 1 and drift `[]` and `malformed_pins` `[]` together: a
silent drop reads `source_pins` 0, a flag reads an entry. The drift rows have known-good partners (the
unchanged page), so a constant `changed` cannot pass. In (r1) and (r2) the decoys hold the pinned bytes
exactly where a wrong resolution would look, so the wrong folder gives the wrong verdict both ways.
Rows (x), (y), (y2), (z) and (z2) compare the whole `source_drift` list, so a path rewritten on its way
out reads red however it is rewritten, on the `missing` branch ((y), (z), (z2)) and on the `changed` one
((y2)). (z3) expects `source_pins` 0: a build that splits lines wider reads a pin there.

#### C-PIN-03 · Every malformed candidate is a finding: never silently dropped, never repaired, never a pin
**Predicate.** Every malformed candidate (0.4) yields exactly one `malformed_pins` entry (0.5) and nothing
else: no pin counts for it, no `source_drift` entry comes from it (its path is never resolved or hashed),
and it is never joined with a neighbouring line. A wrapped pin stays malformed even when the next line
carries the right hash and the pinned file exists. The lines after it parse as they would without it.
**Scope.** Every malformed candidate of every claims file, at any position (first line, last line,
consecutive lines).
**Evidence.** E1 + E3.
**Violation.** The line drops silently (today), gets "repaired" into a verified pin, counts as a pin, or
yields a drift entry.
**B_f** (G, line 2 replaced; each expects exit 1, `ok` false, `source_pins` 0, `source_drift` `[]`, exactly
one entry at line 2 whose text is line 2 stripped (shown where that differs from the line as written), the
other six findings empty):
- (a) **The headline wrap, W:** `> source: page.html` + `\n` + `> sha256:{PIN}` → text `> source: page.html`.
  Today: exit 0, `source_pins` 0, nothing reported.
- (b) the same wrap with three trailing blanks on line 2 and a continuation `>   sha256:{PIN}` → text
  `> source: page.html`.
- (c) wrapped after the keyword: `> source: page.html sha256:` + `\n` + `> {PIN}` → text
  `> source: page.html sha256:`.
- (d) the hex split: `> source: page.html sha256:{PIN[:32]}` + `\n` + `> ` + the other 32.
- (e) a short hex, one case each: 63, 12 and 0 characters after `sha256:`.
- (f) an upper- or mixed-case hex: C-PIN-02 (u1), (u2).
- (g) a missing path: `> source: sha256:{PIN}`.
- (h) empty, one case each: `> source:` and `> source:` plus three blanks (text `> source:`).
- (i) a blank inside the path: `> source: page .html sha256:{PIN}`.
- (j) a wrong keyword, one case each: `sha256=`, `sha-256:`, `sha512:`, `md5:` in place of `sha256:`.
- (k) a non-hex letter: `{PIN}` with its 10th character replaced by `g`.
- (l) mixed: lines 2–5 = `> source: page.html`, `> sha256:{PIN}`, `> source: page.html sha256:{PIN}`,
  `> source: page.html sha256:{PIN[:12]}` → exit 1, `source_pins` 1, `source_drift` `[]`, entries at
  lines 2 (`> source: page.html`) and 5 (`> source: page.html sha256:d781a37f6369`).
- (m) W with `docs/page.html` deleted → the same single entry and `source_drift` `[]` (the malformed path
  was never resolved).
- (n) line 2 = `> source: pa` + an undecodable byte + `ge.html sha256:{PIN[:12]}` → one entry at line 2
  whose text holds U+FFFD where the byte was (0.1).
- (o) lines 2–61 = `> source: f1.html` … `> source: f60.html` → exit 1, `source_pins` 0, sixty entries in
  line order: the list has no cap.

Today every case reads exit 0 with nothing reported, except (f) (exit 1 for the wrong reason: a `changed`
entry and `source_pins` 1).
**B_o.** C-PIN-07 (b), (c): each real pin wrapped, or its hex upper-cased, in a scratch copy of a real
claims doc.
**Mutants.** The null target (today's script, or the new check deleted) → every case; the wrap join (a
candidate without `sha256:` merged with the next line and accepted) → (a)–(d) read exit 0 and
`source_pins` 1; malformed lines also counted as pins, or drift-checked → (a), (m); only the first
malformed line per file reported, or a scan that stops at the first → (l); entries in reverse order → (l);
a path allowed to be empty (`\S*`) → (g) reads a pin with a `missing` drift; a hex of 1 to 64 characters
accepted → (e); an undecodable byte read another way (`ignore`, strict, surrogate escape, backslash
escape) → (n); the list capped (50 entries in all, or 20 per file) → (o).
**Tautology.** (a) exits 0 today, so a test that asserts only "no crash", `source_drift == []` or
`source_pins == 0` is green today and after any build: every case asserts exit 1 and the exact entry
first. The right hash on the next line, with the page in place, means a "repair" would read fully green,
which the case forbids. (m) makes the empty drift list prove non-resolution rather than a present file.

#### C-PIN-04 · Each entry names the claims file, the line and the stripped text, in argument order, per file
**Predicate.** Each `malformed_pins` entry is an object with exactly the keys `claims_file`, `line`,
`text`. `claims_file` is a string equal to `os.path.relpath(<the --claims value>, <os.path.abspath of
--root>)` and to the `path` of the map's `sources` entry for that file. `line` is a JSON integer (not a
boolean, not a string) ≥ 1: the line's number in its own file by 0.1, restarting at 1 for each claims
file. `text` equals the line after `str.strip()`. Entries sort by the claims file's position among the
`--claims` arguments, then by ascending line; two malformed lines with the same text give two entries.
**Scope.** Every entry of every run, on stdout and in the `--map-out` copy.
**Evidence.** E1 + E3 (stdout and the map).
**Violation.** An absolute or cwd-relative path in `claims_file`; a 0-based line or one counter across
files; the raw line with its terminator, or only a right-strip; an extra key (`reason`); entries sorted by
path or text; deduplicated entries.
**B_f** (W from 0.6 unless stated):
- (a) W with `--claims` absolute (the `check()` form) → `claims_file` `docs/x-claims.md`; W from cwd = the
  fixture root with `--root .` and `--claims docs/x-claims.md` → `docs/x-claims.md`; W with `--root
  <root>/docs` → `x-claims.md`. In each run `claims_file` equals the map's `sources[0].path` (with
  `--map-out` to a path outside the fixture root).
- (b) the entry's keys == `{"claims_file", "line", "text"}` and `type(line) is int` (a bool fails).
- (c) stripping: line 2 = a tab, two blanks, `>   source:   page.html`, a blank and a tab → text
  `>   source:   page.html` (inner blanks kept).
- (c2) line 2 = a no-break space, an ideographic space, `>   source: page.html`, then an em space, a
  vertical tab, U+001F, NEL and U+2028 → text `>   source: page.html`: `str.strip()` takes every blank of
  0.1 off both ends and the inner ones stay.
- (d) W with every `\n` written as `\r\n` → line 2, text without `\r`.
- (e) W with the `\n` after line 1 written as a lone `\r` → line 2.
- (f) two files, argument order against both alphabetical orders: `<root>/b/z-claims.md` = the four lines
  `# z`, `> source: z.md`, `#### C-V-01 · z`, `> source: z.md sha256:{PIN[:12]}`; `<root>/a/y-claims.md` =
  the two lines `> source: y.md`, `**C-V-02** y`; run with `--claims <root>/b/z-claims.md --claims
  <root>/a/y-claims.md` → exit 1, `source_pins` 0, `malformed_pins` == `[{"claims_file": "b/z-claims.md",
  "line": 2, "text": "> source: z.md"}, {"claims_file": "b/z-claims.md", "line": 4, "text":
  "> source: z.md sha256:d781a37f6369"}, {"claims_file": "a/y-claims.md", "line": 1, "text":
  "> source: y.md"}]`, the other findings empty (the two files define C-V-01 and C-V-02, which G's tests
  cite).
- (g) no dedupe: G plus `> source: page.html` as line 3 and again as line 4 → two entries (lines 3 and 4),
  `source_pins` 1.
- (g2) no dedupe across files: `<root>/a/y-claims.md` = `# y`, `> source: same.md`, `#### C-V-01 · y`, and
  `<root>/b/z-claims.md` = `# z`, `> source: same.md`, `**C-V-02** z`; run with `--map-out` → two entries,
  `a/y-claims.md` line 2, then `b/z-claims.md` line 2, the same text in both.
- (h) with `--map-out`, the map's `report.findings.malformed_pins` equals stdout's list.
- (i) a malformed pin after table rows: the lines `# claims`, a blank, `| C-V-7..9 | three table rows |`,
  `#### C-V-01 · no email leaves the gate`, `**C-V-02** every vault read logs`, a blank and
  `> source: page.html` → one entry at line 7, `counts.claims` 5, `table_row_definitions` 3, and C-V-7,
  C-V-8, C-V-9 in `orphan_claims` and `missing_known_bad` (the range adds three claims that no test cites).
- (j) line 2 = a well-formed pin, line 3 = `note`, U+2028, `more`, a form feed, `text`, NEL, `end`, line 4 =
  `> source: page.html` → exit 1, `source_pins` 1, one entry at line 4 (those characters end no line; 0.1).
- (k) line 2 = `> source: ` + 1,100 × `x` → one entry whose text is the whole line (1,110 characters).

**Mutants.** `claims_file` as given (absolute) → (a); relpath against the cwd → (a); a 0-based line →
every case; one counter across files → (f) (y's line reads 5); the raw line, or `rstrip()` only → (c),
(d); an extra key → (b); entries sorted by `claims_file`, by text, or reversed → (f), (g); dedupe by text →
(g); `line` as a string → (b); `text` cut at 200 or at 1,000 characters → (k); the strip limited to ASCII
blanks, or the text NFKC-normalised → (c2); dedupe by line and text across files → (g2); a line counter
that skips blank lines, or a hand-kept counter that the table-range loop overwrites → (i);
`splitlines()` → (j).
**Tautology.** The expected `claims_file` comes from the layout the test built (the root and folder it
chose), never from the report. (f)'s argument order differs from both alphabetical orders of the paths, so
any sort reads red, and its line numbers differ between the files, so a shared counter reads red.
Comparing `claims_file` with the map's `sources` path ties the two outputs together. (i) puts a table-range
row before the malformed line and (j) puts three break characters inside one line, so a line counter that
drifts shows in the number; (c2) and (k) compare the whole text, so a narrower strip or a cut shows too.

#### C-PIN-05 · A malformed pin turns the run red, and `source_pins` counts only pins that were checked
**Predicate.** `malformed_pins` non-empty ⇒ `ok` false and `exit` 1, on stdout and in the map's report,
whatever the other findings and flags (`--no-fixtures` included). `malformed_pins` empty ⇒ `ok` and
`exit` follow the seven other findings (today's rule). `counts.source_pins` equals the number of
well-formed pins, each drift-checked; it never counts a candidate that is not well-formed. A claims set
with no candidate reports `source_pins` 0 and `malformed_pins` `[]` and adds no finding for the missing
pin (pins stay optional, Q5). The report adds no ratio, percentage or "verified" wording; `source_pins: 0`
means "no pin checked", and no consumer may read it as "no drift".
**Scope.** Every run that ends with exit 0 or 1.
**Evidence.** E1 + E3.
**Violation.** Exit 0 with a non-empty list (printed but not counted: a fail-open in a new place);
malformed pins hidden behind `--no-fixtures`; `source_pins` counting a line nothing verified.
**B_f.**
- (a) W: exit 1, `ok` false, and every other finding empty, so only `malformed_pins` makes it red.
- (b) W with `--no-fixtures`: exit 1, `fixtures_checked` false.
- (c) W with `--map-out`: the map's `report.ok` false and `report.exit` 1.
- (d) W (its only candidate malformed): `source_pins` 0, not 1.

**Known-good.** (e) G with line 2 deleted (no candidate at all) → exit 0, `ok` true, `source_pins` 0,
`malformed_pins` `[]`. (f) G → exit 0, `source_pins` 1, `malformed_pins` `[]`.
**Mutants.** `ok` computed over the seven old findings only → (a)–(c); the new check skipped under
`--no-fixtures` → (b); `source_pins` = the number of candidates → (d); a "no pin" finding for a pin-less
file → (e).
**Tautology.** In (a) every other finding is empty, so exit 1 has one possible cause. (e) and (f) are the
known-good partners, so a script that always exits 1, or always reports a pin, reads red.

#### C-PIN-06 · Everything else stays as it is: keys, the seven findings, counts, the map and its hash, exit 2
**Predicate.**
- (a) Key sets in every exit-0/1 report: top level exactly `{ok, exit, counts, fixtures_checked, findings,
  map_hash}`; `findings` exactly the eight keys of 0.5; `counts` exactly `{claims, test_files,
  claims_with_tests, known_bad, source_pins, table_row_definitions}`.
- (b) G's full stdout report == `{"ok": true, "exit": 0, "counts": {"claims": 2, "test_files": 2,
  "claims_with_tests": 2, "known_bad": 2, "source_pins": 1, "table_row_definitions": 0},
  "fixtures_checked": true, "findings": {"orphan_claims": [], "orphan_tests": [], "unknown_ids": {},
  "missing_known_bad": [], "duplicate_ids": [], "malformed_ids": {}, "source_drift": [],
  "malformed_pins": []}, "map_hash": <64 lower-case hex>}`.
- (c) The map: top-level keys exactly `{header, id_pattern, sources, claims, tests, report, hash}`;
  `header` == `GENERATED by claims_check.py — do not edit; a wrong map gets a generator fix`; the map's
  `report` equals the stdout report (`map_hash` included); the map's `hash` == stdout `map_hash` == the
  sha256 hex of `json.dumps(B, sort_keys=True).encode()`, where B = the map without `hash` and with
  `report.map_hash` removed (all other `json.dumps` arguments at their defaults).
- (d) Differential, only the new key changed: with `report.findings.malformed_pins` also removed from B,
  the same digest equals today's map hash for the same fixture root.
  G: **H1** = `f736fd7d15eb3299bf6a0377ea2c1ec7b6dfa447269ea4a2301d03bbf549103f`.
  S: **H2** = `4f608e3f9cc83a361c30a4749188a375b3ca4c3d6ca630a6c1690fa07d0893e0`, and S's
  `malformed_pins` == `[{"claims_file": "docs/x-claims.md", "line": 4, "text": "> source: page.html"}]`.
  Precondition guard, asserted first: the map's `sources[0].sha256` equals the fixture digest (G
  `d5ff9b8c…`, S `41ce5677…`, full values in 0.6), so a fixture byte difference reads as a fixture error,
  never as the script's.
- (e) Exit 2: `--claims <root>/nope.md` alone; `--claims <W's claims file> --claims <root>/nope.md` (a
  malformed pin before the missing file); `--claims <root>/docs` (a folder). Each → exit 2, and stdout is
  exactly one JSON object equal to `{"ok": false, "error": "claims file missing: " + <that --claims
  value>, "exit": 2}`: three keys, no `findings`, no `counts`.
- (f) The 12 existing test functions of `test_claims_check.py`, its `repo` fixture and its `sha` and
  `check` helpers stay byte-identical (the tests round only adds), and they pass against the built script.
- (g) The build commit touches no committed `docs/specs/*-claims-map.json` and no `*-handoff.json`, and
  `check_handoff.py` keeps reporting `claims_map: ok` for the four handoffs that report it at base
  (dashboard-match, gate-phase, pipeline-config, spec-check).

**Scope.** Every run for (a), (c), (e); G and S for (b), (d); the build commit for (f), (g).
**Evidence.** E1 + E3 for (a)–(e). For (f) and (g): E3 from `git diff <base>..<build>` and a
`check_handoff.py` run at build review (a pytest test cannot see the commit).
**Violation.** A renamed or added key (`counts.malformed_pins`), a changed header or hash recipe, an old
finding computed differently, exit 2 turned into exit 1 with findings, an existing test edited to fit, a
committed map regenerated by the build (each handoff that pins it turns red).
**B_f.** S itself: all seven old findings non-empty at once plus a wrapped pin. Any change to an old
finding, a count, a path or the map's shape moves the digest off H2.
**Mutants.** `counts.malformed_pins` added → (a), (d); a findings key renamed → (a); the header changed
→ (c), (d); the hash taken after `map_hash` was added → (c); a key added to drift entries → (d); full-length
drift hashes → (d); a fourth key in the exit-2 object → (e); a missing claims file answered with exit 1 →
(e).
**Tautology.** H1 and H2 came from the reference build before any new code existed (t_fix = this doc's
commit; R17), never regenerated from the new output (T10, T11). The guard separates a fixture typo from a
script change. (b) compares the whole object, so an extra or a missing key reads red.

#### C-PIN-07 · Every claims doc in docs/specs reads with zero malformed pins and keeps every pin
**Predicate.** Let D = the files that `docs/specs/*-claims.md` matches under the plugin root at test time
(the test finds the plugin root from its own path). For each F in D, let its canonical pin lines be the
lines (F decoded as UTF-8 with replacement, split at `\n`, one trailing `\r` dropped per line) that match
`^> source: (\S+) sha256:[0-9a-f]{64}$`, with paths p_1 … p_n in line order. (a) A run of the script with
`--claims` = a scratch copy of F (alone in a fresh temp root, nested one folder deeper than the number of
`..` segments in any p_i, nothing else in that root), `--root` = that temp root, `--tests` = an empty
folder in another temp root, and `--no-fixtures`, reports: the key `malformed_pins` present and equal to
`[]`; `counts.source_pins` == n; `source_drift` == `[{"path": p_i, "problem": "missing"}]` for i = 1 … n,
in order. Floor: D holds at least 7 files, `claims-check-claims.md` among them, the n values sum to at
least 1, and no p_i is absolute (an absolute path in the plugin fails the agnostic gate anyway).
**Scope.** The plugin's own claims docs, found by the glob at test time, never by a list in the test, so a
doc added later is covered.
**Evidence.** E1 + E3. The oracle (the canonical lines) is the test's own reading of F's text with a
pattern narrower than WELL on purpose (R17): a pin in any other accepted form counts in `source_pins` but
not in n, and reads red. House style: this plugin writes pins only in the canonical form that the
truth-loop workflow prescribes.
**Recorded at t_fix** (this doc's author, scratch copies of all seven docs, under a model of 0.2–0.4): 0
malformed in each; canonical pins: agnostic 0; dashboard-match 2 (lines 3–4); gate-phase 3 (lines 3–5);
ledger 0; pipeline-config 4 (lines 3–6); spec-check 1 (line 3); this file 1 (line 3). None would trip. The
prose lines there that start with `source` or `sources` (dashboard-match `  sources, formulas, …` and
`   sources[0]: tool…`; spec-check `source references no …`) are no candidates. Today's drift of the real
files (gate-phase 2 `changed`, pipeline-config 1, spec-check 1) is not part of this claim: in the scratch
copy every pin reads missing.
**B_o** (live known-bad, drawn from the real docs on every run):
- (b) for each F and each canonical pin line i: a scratch copy with the blank before `sha256:` on line i
  replaced by `\n> ` (the wrap) → `malformed_pins` == `[{"claims_file": <the copy's path relative to its
  temp root>, "line": i, "text": "> source: " + p_i}]`, `source_pins` == n − 1, `source_drift` == the
  `missing` entries of the other pins, in order.
- (c) for each F with n ≥ 1: the hex of its first canonical pin upper-cased → one entry at that line with
  the upper-cased line as text, `source_pins` == n − 1, `source_drift` == the `missing` entries of the
  other pins, in order (none for the upper-cased one).

**Violation.** A claims doc in the tree holds a wrapped, short or upper-case pin, or a prose line that
starts like a pin; or the build drops or mis-parses a real pin (`source_pins` below n, a drift path that
differs from the token).
**Mutants.** CAND without its colon → (a) on dashboard-match and spec-check; a pin path pattern narrower
than `\S+` (no `/` or `.`) → (a); `source_pins` counting candidates → (b); the wrap join → (b); the new
check off under `--no-fixtures` → (b); hex accepted in any case → (c); a "no pin" finding → (a) on
agnostic and ledger; the glob pointed at another folder → the floor.
**Tautology.** An empty glob would pass "every doc reads clean": the floor (at least 7 files, this file
among them, at least one pin) closes it. A defaulted `.get(…, [])` would pass today: the key-presence rule
closes it. Asking for each canonical pin as a `missing` drift entry proves that every real pin was parsed
and checked, not only counted. Copying each doc alone stops a pin to a sibling doc (pipeline-config pins
`ledger-claims.md`) from resolving.

#### C-PIN-08 · Read-only and deterministic: the run that reports a malformed pin repairs nothing, writes nothing but `--map-out`, and repeats byte for byte
**Predicate.** For W and for S (0.6):
- (a) a run without `--map-out` reports the expected `malformed_pins` entry and leaves the fixture root
  identical: the same set of relative paths (files and folders) and the same sha256 per file, the claims
  file holding the malformed pin included (no repair, no sidecar, no quarantine copy, no log);
- (b) a run with `--map-out <P>`, P outside the fixture root, changes nothing under the root;
- (c) two runs print byte-identical stdout, the second from another cwd; two `--map-out` runs write
  byte-identical files;
- (d) stdout holds no absolute path of the claims file and no temp-folder name in any `malformed_pins`
  entry.

**Scope.** W and S.
**Evidence.** E3: tree snapshots before and after, stdout bytes, map bytes.
**Violation.** The script fixes the wrap in place, writes a `.malformed` sidecar or a log, emits entries in
a varying order, or leaks the temp path.
**B_f.** W and S; the snapshot covers every file and folder under the root, not only the claims file.
**Mutants.** The claims file rewritten to join the wrap → (a); a quarantine file written beside it → (a);
entries taken from an unordered collection → (c); `claims_file` absolute → (d).
**Today.** (b)–(d) hold today (today's script writes nothing and repeats itself). (a) reads red today,
because the expected entry is absent; the test asserts the entry first, so the "nothing changed" half
never passes on a run that never saw the malformed pin.
**Tautology.** A read-only check over a run that never noticed the malformed pin proves nothing about
repair (T2): the entry assertion comes first. Snapshots of the whole root before and after, not one
file's modification time.

---

## 2 · Loophole register (how a build could fake green, and which claim stops it)

| # | Fake-green route | Stopped by |
|---|---|---|
| 1 | Print `malformed_pins` but compute `ok` and the exit over the seven old findings | C-PIN-05 (a)–(c) |
| 2 | "Repair" a wrapped pin by joining it with the next line, so it verifies green | C-PIN-03 (a), (b); C-PIN-08 (a) |
| 3 | Narrow the candidate so odd forms (`Source:`, no `>`, bold, tabs) stay silent | C-PIN-01 (a)–(j) |
| 4 | Flag every line that holds "source", so every malformed row passes | C-PIN-01 (k)–(w); C-PIN-07 (a) |
| 5 | Accept an upper-case hex and compare it case-insensitively | C-PIN-02 (u1), (u2) |
| 6 | Count a malformed line as a pin, or drift-check its half-parsed path | C-PIN-03 (a), (m); C-PIN-05 (d) |
| 7 | Report only the first malformed line per file, or scan only the first claims file | C-PIN-03 (l); C-PIN-04 (f) |
| 8 | Put absolute or cwd-relative paths into entries (machine paths in committed maps) | C-PIN-04 (a); C-PIN-08 (d) |
| 9 | Tests read `findings.get("malformed_pins", [])`, so "no finding" rows stay green for a script without the key | 0.7 key presence; C-PIN-06 (a), (b); C-PIN-07 |
| 10 | Tests assert only `exit == 1`, so a script that always exits 1 passes | known-good partners: C-PIN-01 (k)–(w), C-PIN-02 kept rows, C-PIN-05 (e), (f), C-PIN-07 (a) |
| 11 | Change an old finding, a count or the map, and edit the existing tests to match | C-PIN-06 (d) digests, (f) |
| 12 | Regenerate every committed claims map in the build, breaking each handoff's map hash | C-PIN-06 (g) |
| 13 | Make fences inert to dodge a malformed example, dropping fenced real pins with it | C-PIN-01 (j); C-PIN-02 (m); Q3 |
| 14 | Hard-code the fixture's line 2, `page.html` or `docs/x-claims.md` | 0.7 variants; C-PIN-04 (a), (f) |
| 15 | Answer a missing claims file with exit 1 and findings instead of exit 2 | C-PIN-06 (e) |
| 16 | Hide the new check behind `--no-fixtures` or another flag | C-PIN-05 (b) |
| 17 | The real-doc test passes on an empty glob or a hand-picked list of docs | C-PIN-07 floor, glob at test time |
| 18 | Resolve pins against the cwd or `--root` (works by accident in a flat fixture) | C-PIN-02 (q), (r1), (r2), (s), (v) |
| 19 | A missing or renamed script makes the exit-2 test pass | 0.7 missing-script trap; C-PIN-06 (e) |
| 20 | A golden map regenerated from the new output | C-PIN-06 (d): H1 and H2 fixed from the reference build before the build |
| 21 | Split lines one way for candidates and another for pins (a lone `\r`), so lines or pins shift | C-PIN-02 (l); C-PIN-04 (e) |
| 22 | Read `source_pins: 0` as "no drift" when the only pin is malformed | C-PIN-05 (d); Q5 |
| 23 | Read blanks as ASCII only (`re.ASCII`, a `[ \t]` class, an ASCII strip): a candidate or pin with a no-break space or a form feed stays silent, or its text keeps blanks | C-PIN-01 (x); C-PIN-02 (w); C-PIN-04 (c2) |
| 24 | Decode the file another way (`ignore`, strict, surrogate escape, backslash escape, Latin-1): a bad byte makes or hides a candidate, changes a printed text or crashes | C-PIN-01 (y); C-PIN-02 (z2); C-PIN-03 (n) |
| 25 | Split lines with `splitlines()`: a line separator, form feed or NEL shifts every later line number or starts a pin in mid-line | C-PIN-02 (z3); C-PIN-04 (j) |
| 26 | Cut a long line in an entry's `text` | C-PIN-04 (k) |
| 27 | Cap the list (the first N entries) to keep the report short | C-PIN-03 (o) |
| 28 | Drop repeats: entries deduplicated by text, or by line and text across files | C-PIN-04 (g), (g2) |
| 29 | Count lines by hand, so table-range or definition lines disturb the counter | C-PIN-04 (i) |
| 30 | Rewrite a drift entry's path on its way out (`./`, back-quotes, `normpath`), sort the entries, or keep only the first | C-PIN-02 (x), (y), (y2), (z) |
| 31 | Leave a descriptor row out of the test's row list, so a red row never runs | the rows-listed guard (§6) |
| 32 | Strip the byte-order mark on read (`utf-8-sig`) or count U+FEFF as a blank: a pin on line 1 of a file saved with a mark turns into a pin or a finding that today's script never reported | C-PIN-01 (z) |

---

## 3 · Mutation sweep for the tests author (R18)
Each mutant goes into a scratch copy of the script, never the committed file, and must turn at least one
named test red.
- **Against today's script** (kept behaviour; the tests that hold today prove they can fail now):
  `(?:>\s*)?` dropped from `pin_re` → C-PIN-02, C-PIN-07; `re.I` dropped → C-PIN-02 (a), (b), (g); an anchor
  after the hex → C-PIN-02 (h)–(j); resolve against the cwd or `--root` → C-PIN-02 (q)–(s); `exists` for
  `isfile` → C-PIN-02 (p); full-length `now`/`pinned` → C-PIN-02 (n), C-PIN-06 (d); split at `\n` only →
  C-PIN-02 (l); a fourth key in the exit-2 object → C-PIN-06 (e); the header changed → C-PIN-06 (c), (d); a
  file written under the fixture root → C-PIN-08 (b). (C-PIN-08 (a) reads red today because the entry is
  absent; its write mutants run against the built script.)
- **Against the built script** (the new behaviour): the per-claim lists in §1. Today's script itself is
  the null target: it must read red on every B_f case of C-PIN-01 … C-PIN-05 and on C-PIN-06 (a), (b),
  (d), C-PIN-07 and C-PIN-08 (a).
- **Prototype at t_fix** (this doc's author; a scratch prototype of the fix as 0.2–0.5 state it, 62 case
  rows, the checks of C-PIN-06 (a)–(e), C-PIN-07 and C-PIN-08, the C-PIN-02 (t), (v) rows and the 0.7
  variants, 44 named mutants and today's script; nothing committed): the prototype passed every row and
  check and the 12 existing tests; today's script failed all 62 rows; 43 mutants turned at least one row
  or check red. The 44th read green and is equivalent, not a gap: `CAND.search` with CAND's `^` kept
  equals `CAND.match`. The real mutant drops the anchor, and C-PIN-01 (k) catches it. Survivors of those
  44: 0.
- **Review sweep** (the reviewer, after the tests round: 147 named mutants, 44 of today's script and 103 of
  a prototype of the fix; scratch copies, nothing committed): 144 turned at least one named test red. The
  rows the review added (C-PIN-01 (x), (y), (z); C-PIN-02 (w), (x), (y), (y2), (z), (z2), (z3); C-PIN-03
  (n), (o); C-PIN-04 (c2), (g2), (i), (j), (k)) are the ones that kill the mutants named for them in §1;
  the first pass left a `normpath` on the `changed` path alive, which (y2) now kills, and a `utf-8-sig`
  read alive, which (z) now kills together with three mutants that count U+FEFF as a blank or cut it off.
  Three survive: a longer hex accepted in a malformed line (changes only input that today's script drops
  silently, so no kept-behaviour row can see it; the same fault in the prototype, a 63-character hex,
  reads red at C-PIN-03 (e)); a warning on stderr (outside the contract, §4); `newline=""` (it ends lines
  at the same three places, so it is equivalent).

---

## 4 · Out of scope
- Near-candidates outside CAND: `source :`, `sources:`, `- source:`, `>> source:`, `> ** source**:`,
  `src:`, `pin:` (Q4). They stay silent, as today.
- Making a pin that follows a UTF-8 byte-order mark on line 1 count: the claims keep today's reading and
  C-PIN-01 (z) pins it (U+FEFF is no blank, so that line is neither a pin nor a candidate). A change
  that counts it needs its own request (Q4).
- A letter that folds to `s` under `re.I` (the long s, U+017F, in `ſource:`): CAND takes it because today's
  pattern does; no test pins it either way.
- Anything on stderr (a warning, a traceback text): the tests read stdout and the exit code only.
- Reason codes in entries (`wrapped`, `short_hex`), a `--strict` flag, or a fix-it hint.
- Mandatory pins (Q5).
- Regenerating the committed claims maps and handoffs: a separate generator run after the build. A
  regenerated map gains `malformed_pins: []` and a new hash, so its handoff then needs re-issuing.
- The workflow and skill texts that list the findings by name: the gates read `ok` and the exit code,
  which carry the new list.
- The same claims file passed twice to `--claims`.
- Pin paths that leave the repo, symlinks, permissions, non-UTF-8 file names.
- Fence or comment awareness for claim definitions (fence-blind today; Q3 covers both).
- Tenant or user isolation in the multi-user sense: the script holds no store and no users. Its analog,
  each claims file's pins resolving against its own folder and its entries carrying its own name and
  numbering, sits in C-PIN-02 (v) and C-PIN-04 (f).
- Idempotency of stored data: the script stores nothing; repeat runs are C-PIN-08 (c).

---

## 5 · Open questions for Mike (each with the recommended default these claims assume)

| # | Question | Recommended default (assumed above) |
|---|---|---|
| Q1 | `**source:** <path> sha256:<hex>` (the bold closed after the colon) drops silently today. Accept it as a well-formed pin, or report it? | Report it as a malformed pin (C-PIN-01 (h)). The well-formed grammar stays today's and the fix only adds findings; accepting it later is a one-line grammar change. |
| Q2 | After the 64th hex digit today's grammar ignores everything: `(frozen)`, a period, even a 65th hex digit. Keep that, or adopt R-DASH-03's whole-line rule (only blanks after the hex)? | Keep (C-PIN-02 (h)–(j)). Those pins still verify the right bytes, so none fails open, and docs in other projects that annotate a pin keep working. |
| Q3 | Fences and HTML comments: keep every line live (today), or make them inert as R-DASH-03 does? | Keep every line live (C-PIN-01 (j), C-PIN-02 (m)). A fenced well-formed pin counts today, and a fence must not hide a broken one. Cost: an example pin in a doc goes into a code span inside a sentence, a list item or a table, never at the start of a line. |
| Q4 | Widen candidates to near misses (`source :`, `sources:`, `- source:`, `>> source:`)? | No (C-PIN-01 (o)–(s)). The candidate stays today's pin prefix exactly, so no line that is not a pin today turns into a finding by accident; revisit if a near miss shows up in a real doc. A pin on line 1 behind a byte-order mark stays unseen too (C-PIN-01 (z)): counting it means a `utf-8-sig` read, which changes the pin count of runs that read today, so it takes its own request. |
| Q5 | A claims file with zero well-formed pins: stay silent, or a finding (`unpinned`) so that unchecked drift cannot pass for checked? | Stay silent (C-PIN-05 (e)). Pins are optional today and two docs (agnostic, ledger) hold none; `source_pins: 0` already says "nothing checked". Revisit with `claims_check --spec`. |
| Q6 | An upper- or mixed-case hex (`sha256:D781…`) counts as a pin today and reports a false `changed` drift, because the hash compare is case-sensitive. These claims turn it into a malformed pin. Keep that, or leave today's behaviour alone? | Turn it into a malformed pin (R1; C-PIN-02 (u1), (u2); C-PIN-03 (f); C-PIN-07 (c)). One rule, 64 lower-case hex characters, the form `sha256sum` prints, and no pin that reads `changed` whatever the bytes are. Alternative R2: keep today's behaviour and fix the compare in a separate change; then those four rows become kept rows (count 1, `changed` drift), and 0.3, 0.4, 0.8 and loophole 5 lose their upper-case words. The change request does not name this case; the reading is the claims author's, so Mike confirms it. |

---

## 6 · Fixture file convention and the claims map
- **One descriptor per claim** at `fixtures/known-bad/C-PIN-NN.json`, house style (as
  `fixtures/known-bad/C-SPEC-NN.json`): `{"claim": "C-PIN-NN", "cases": [{"name": "...", "why": "...",
  "base": "G" | "S", "claims": [{"path": "docs/x-claims.md", "text": "<full text>"}], "files": {"<path>":
  "<text>" | null | {"dir": true}}, "argv_extra": [], "cwd": null | "root" | "elsewhere", "root": null |
  "." | "docs", "expect_exit": 1, "expect_ok": false, "expect_source_pins": 0, "expect_source_drift": [],
  "expect_malformed_pins": [["docs/x-claims.md", 2, "> source: page.html"]], "today": {"exit": 0,
  "source_pins": 0}}]}`. `null` in `files` deletes the file. Texts carry the placeholders `{PIN}`,
  `{PIN_UPPER}`, `{PIN[:k]}` and `{ABS}` (filled by the test at run time); a fixture file never holds an
  absolute path of any machine. Known-good rows (`expect_exit: 0`) sit in the same files, so each fixture
  proves both directions. Every case carries a non-empty `why`, and `today` records what the reference
  build printed (the red-today proof).
- **Test ids.** Every new test cites its claim id literally in its docstring, as a tag `@claim C-PIN-03`.
  The test NAME cannot carry the id: Python names hold underscores (`test_C_PIN_03_…`) and the map's
  pattern `C-PIN-[0-9]+` needs hyphens, so a name alone leaves the claim an orphan. Claim ids inside the
  test fixtures use an invented area (`C-V-01`, as the existing tests do), never the `C-PIN` area and never
  a near miss of a `C-PIN` id, so the scoped map run reads no unknown or malformed id.
- **Lone surrogates in a descriptor.** A fixture string that must reach the script as one raw, undecodable
  byte holds a lone surrogate U+DC80 to U+DCFF (U+DC00 plus the byte); the test writes the file with
  `surrogateescape`, so U+DCFF becomes the byte 0xFF. Expected texts and paths hold U+FFFD, which the
  script prints for that byte (0.1). The JSON descriptors carry these as `\udcff`-style escapes.
- **Rows-listed guard.** The tests name each descriptor's rows in a list (`PIN_ROWS`). A descriptor row that
  list lacks, or a listed row the descriptor lacks, reads red, so no row can sit in a descriptor and never
  run.
- **The claims map** comes from the workflow, run from the plugin root:
  `python3 -I skills/truth-telling/scripts/claims_check.py --root . --claims docs/specs/claims-check-claims.md
  --tests skills/truth-telling/scripts/test_claims_check.py --fixtures fixtures/known-bad --id-pattern
  'C-PIN-[0-9]+' --map-out docs/specs/claims-check-claims-map.json`. Before the tests exist it reports all
  eight claims as orphans without a known-bad file (exit 1, expected). The fixtures folder is shared, so
  without `--id-pattern` the other families' descriptors read as `unknown_ids`.
