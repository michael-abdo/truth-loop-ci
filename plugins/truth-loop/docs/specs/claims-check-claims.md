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
lines, a missing path, an empty pin, a path holding a blank, a misspelled keyword and a bold run closed
after the colon. (Round 1 also listed prose that starts like a pin; since round 2 such a line counts only
when it shows a pin sign, 0.2.)
**Correction to the change request:** an upper- or mixed-case hex does not drop silently today. The
`re.I` flag of today's pattern also lets `A-F` into its hex group, so the line counts as a pin and reports
`changed` drift (exit 1) even when the bytes match: red, but for the wrong reason, and counted as a
checked pin. After the fix it is a malformed pin (C-PIN-02 (u1), (u2)). That reading came from this doc,
not from the change request; the owner confirmed it in round 2 (decision D22; Q6 in §5, answered), so the
rows that carry it stay as written (C-PIN-02 (u1), (u2); C-PIN-03 (f); C-PIN-07 (c)).

**Round 2 (2026-11-13: owner decisions D20–D23 and defects 1–3 of the recheck audit,
`docs/inspections/claims-check-pins-recheck-audit.md`).** The claims are amended in place: no new claim id,
no renumbering, every case keeps its letter, and each claim that moved carries its own "Round 2"
paragraph. The reference build stays the one named above: the fix is not built yet. Round 2 narrows the
change request named at the top: a line that starts like a source pin and holds no full pin becomes a
finding only when it shows a pin sign (0.2); with no pin sign it yields nothing, as today. What moved:
- **D20, the candidate rule** (0.2, 0.4, 0.8, notes in 0.3 and 0.7; C-PIN-01, title included). A candidate
  starts like a pin and shows a pin sign: a `>` in front, or `sha256` in any case on that line or on the
  next one. Flipped to "no candidate, exit 0": C-PIN-01 (a), (b), (c), (f). New: C-PIN-01 (aa)–(az);
  C-PIN-02 (z4), (z5); C-PIN-07 (d), (e).
- **D21, the byte-order mark** (0.1, 0.5, 0.8; C-PIN-01, C-PIN-06). The one U+FEFF that opens a claims file
  reads as absent. Flipped: C-PIN-01 (z), now a pin on line 1 with its drift checked. New: C-PIN-01
  (ba)–(bg); C-PIN-04 (c3).
- **D22.** Q6 answered with its default: an upper- or mixed-case hex is a malformed pin. No case changes.
- **D23.** The two-claims-file cases keep running once with no variant (0.7), and stderr stays outside the
  contract (§4). No case changes.
- **Defects 1–3.** (1) The Mutants line of C-PIN-04 corrected: NFKC kills C-PIN-01 (x), never (c2).
  (2) C-PIN-03 (o) raised to 2,500 entries and C-PIN-04 (k) to 5,000 characters. (3) New C-PIN-01 (ai):
  the long s (U+017F) in place of the `s` of the word starts a candidate.
- **No case moves** in C-PIN-05, C-PIN-06 and C-PIN-08; C-PIN-06 gains three notes.
- **Registers.** §2: loopholes 3, 4, 10, 13, 26, 27 and 32 rewritten, 33–43 new. §3: the round-2 prototype
  run and the mutants M-R2-01 … M-R2-38. §4: the byte-order mark and the long s moved into scope, the
  silent zone of D20 named. §5: Q4 rewritten, Q6 answered, Q7–Q11 new.

**Superseded LOCKED assertions (round 2).** These existing tests and fixture cases assert round-1
behaviour that round 2 replaces. This round writes claims only, so each stays in the tree as it is; the
next tests author retires or rewrites it (never the builder), and until then each of the ten test ids
reads red against a build that follows these claims. Line numbers are those of the locked test file as
round 2 opened (866 lines, sha256 `e5b36beb9347bfd7761b05ee0a624a9f2fb8a8d4782b019117ee7dabaa784dea`); the
fixture cases sit in `fixtures/known-bad/C-PIN-01.json`.

| Locked assertion | Asserts (round 1) | Replaced by (round 2) | Retired by |
|---|---|---|---|
| `test_C_PIN_01_candidate_is_decided_by_the_line_start[a]` and `[a-variant]` (line 550); fixture case `prose_after_colon` | `Source: the design review notes` as line 2 of G is a candidate: exit 1, one entry at line 2 | C-PIN-01 (a): no pin sign, so no candidate: exit 0, `source_pins` 0, `malformed_pins` `[]` (D20) | round-2 retire commit |
| the same test, `[b]` and `[b-variant]`; fixture case `upper_keyword_no_hash` | `SOURCE: page.html` is a candidate: exit 1, one entry at line 2 | C-PIN-01 (b): no candidate, exit 0, nothing reported (D20) | round-2 retire commit |
| the same test, `[c]` and `[c-variant]`; fixture case `no_quote_marker_no_hash` | `source: page.html` is a candidate: exit 1, one entry at line 2 | C-PIN-01 (c): no candidate, exit 0, nothing reported (D20) | round-2 retire commit |
| the same test, `[f]` and `[f-variant]`; fixture case `bold_keyword_no_hash` | `**source**: page.html` is a candidate: exit 1, one entry at line 2 | C-PIN-01 (f): no candidate, exit 0, nothing reported (D20) | round-2 retire commit |
| the same test, `[z]` and `[z-variant]`; fixture case `bom_before_the_marker` | U+FEFF plus a full pin as line 1 is neither a pin nor a candidate: exit 0, `source_pins` 0 | C-PIN-01 (z): a pin on line 1: exit 0, `source_pins` 1, its drift checked (D21) | round-2 retire commit |
| the oracle guard inside `pin_build` (lines 457–470) with its constant `CAND` (line 246) | every fixture line that `CAND` matches must be a pin or an entry in its descriptor; no byte-order mark drops before the scan | 0.2 (START plus a pin sign) and 0.1 (the one leading U+FEFF read as absent). The guard checks descriptors, not the build: as it stands it rejects a round-2 descriptor of (a), (b), (c), (f), (z) or of any new row with no pin sign as a fixture error | round-2 retire commit |

Total: 10 test ids, 5 fixture cases and 1 harness guard. The scratch run recorded in §3 agrees: against a
build of these claims the locked test file reads red on exactly those 10 ids and green on its other 284.

**Raised, not flipped (round 2, defect 2).** Two rows keep their verdict and grow: C-PIN-03 (o), from 60 to
2,500 entries (fixture case `sixty_candidates_no_cap`), and C-PIN-04 (k), from 1,110 to 5,000 characters
(fixture case `very_long_line`). Their tests stay true and too weak: they pass a cap of 100 entries and a
cut at 2,000 characters. The next tests author raises them; nothing there asserts behaviour that round 2
forbids, so the table above does not list them.

---

## 0 · Shared definitions (every claim uses these words with exactly these meanings)

### 0.1 Reading a claims file (today's reading, kept; round 2 changes one thing, the leading byte-order mark)
- Bytes decode as UTF-8; undecodable bytes become U+FFFD (today: `open(path, encoding="utf-8",
  errors="replace")`). The replacement character shows in an entry's `text` and in a drift `path`
  (C-PIN-03 (n); C-PIN-02 (z2)); an undecodable byte inside the keyword leaves no candidate (C-PIN-01 (y)).
  Dropping the byte (`errors="ignore"`), a strict decode, surrogate escapes, backslash escapes or a Latin-1
  read would flag other lines, print other text or crash.
- **Byte-order mark (round 2, D21).** When the first character of the decoded file is U+FEFF, the file
  reads as if that one character were absent: for every line scan of that claims file (pins, candidates,
  claim definitions) and for an entry's `text`. A full pin on line 1 behind the mark is a pin on line 1,
  and its drift gets checked; a malformed candidate there yields an entry at line 1 whose text holds no
  U+FEFF (C-PIN-01 (z), (ba), (bb), (be)). Exactly one character drops, and only at the very start of the
  file. A second U+FEFF right behind the first, one at the start of a later line (the first non-empty
  line included, when line 1 is empty) and one inside a line each stay an ordinary character: no blank
  (`\s` and `str.strip()` leave it alone) and never removed (C-PIN-01 (bc), (bd), (bf); C-PIN-04 (c3)).
  The file's digest in the map's `sources` list still covers the bytes as stored, the mark included
  (C-PIN-01 (bg)). Test files and fixture files read as today. A `utf-8-sig` decode of the claims file
  gives exactly this reading. Round 1 kept the mark as an ordinary character on line 1 as well (today's
  reading); the owner reversed that (Q4, Q9, Q11).
- Lines are what Python's text mode yields with universal newlines: a line ends at `\n`, at `\r\n`, or at
  a lone `\r` (today: `for line in f`). Line numbers start at 1 and restart at 1 for each claims file.
  Nothing else ends a line: a vertical tab, a form feed, U+001C to U+001E, NEL (U+0085), U+2028 and U+2029
  stay inside their line. `str.splitlines()` would end it there, shift every later number and start a pin
  in the middle of a line (C-PIN-02 (z3); C-PIN-04 (j)).
- Every line is judged by its own text; the candidate rule alone also reads the line right after it (0.2,
  round 2). No fence, HTML comment, indentation or quote-depth exemption: today's pin scan and
  claim-definition scan are both fence-blind, and a pin inside a fence counts today (Q3).
- A **blank** is a character that Python's `re` `\s` matches on `str` (space and tab among them);
  `str.strip()` removes the same set from both ends of a line. On Python 3.14 that set holds 29
  characters: U+0009 to U+000D, U+001C to U+0020, U+0085, U+00A0, U+1680, U+2000 to U+200A, U+2028,
  U+2029, U+202F, U+205F and U+3000. `re.ASCII`, a `[ \t]` class or an ASCII-only strip would miss most
  of them (C-PIN-01 (x); C-PIN-02 (w); C-PIN-04 (c2)).

### 0.2 Pin candidate (amended in round 2, D20)
A line L is a **pin candidate** when both of these hold:

1. **L starts like a pin:** `START.match(L)` succeeds, with
   `START = re.compile(r"^\s*(?:>\s*)?(?:\*\*)?source(?:\*\*)?:", re.IGNORECASE)`
2. **L shows a pin sign**, at least one of:
   - (i) a `>` stands in front of the word: the first non-blank character of L is `>`
     (`re.match(r"^\s*>", L)`; given 1, no other place before the word can hold one);
   - (ii) `HASH.search(L)` succeeds;
   - (iii) `HASH.search(N)` succeeds, where N is the line right after L in the same claims file (0.1) and
     the empty string when L is that file's last line;

   with `HASH = re.compile(r"sha256", re.IGNORECASE)`.

In words. Part 1 is round 1's whole rule: from the start of the line, optional blanks, at most one `>`
with optional blanks after it, an optional `**`, the word `source` in any letter case, an optional `**`,
then a colon right away. START is round 1's `CAND` under a new name, character for character: today's
`pin_re` (claims_check.py line 66) cut after the colon, so every line that parses as a pin today starts
like a pin. Part 2 is new in round 2: a line that starts like a pin counts only when it also looks like a
pin attempt. A prose line such as `Source: the triage notes`, or a code line such as
`source: string | null`, with no `sha256` on it or on the next line, is no candidate and yields nothing,
as today.

- **The hash keyword** is the six characters `sha256` in any letter case, as `re.IGNORECASE` matches them
  on `str`: the same folding WELL applies to its own keyword, so every well-formed line shows sign (ii)
  (0.3). That folding takes the long s (U+017F) for `s` (C-PIN-01 (aj); C-PIN-02 (z4)) and never takes two
  letters for one: `ß` followed by `ha256` is no keyword, though `str.casefold()` would make it one
  (C-PIN-01 (au)). The search is a plain substring search: no colon, no word boundary and no position is
  required (`sha256sums.txt`, `SHA256:` before a short hex, `their sha256 sits in the ledger` all count;
  C-PIN-01 (ah), (ae), (ab)). No other digest name counts (`sha-256`, `sha512`, `md5`; C-PIN-01 (at)), and
  the six characters stand on one line: `sha` at the end of L with `256` at the start of N shows no sign
  (C-PIN-01 (av)). Q7 (§5).
- **One line ahead, and only ahead.** N counts whatever else it holds: prose, the second half of a wrap,
  a full pin of its own (C-PIN-01 (ab), (ad), (ag); Q8). The line before L never counts (C-PIN-01 (ak)).
  The second line after L never counts, whether an empty line or a text line lies between (C-PIN-01 (al),
  (am)). The last line of a file has an empty N: never line 1 of the same file, never the first line of
  the next `--claims` file (C-PIN-01 (ao), (ap), (aq)).
- **The `>`** counts only in front of the word. A `>` later on the line is no sign (C-PIN-01 (ar)), and
  no blank needs to follow it (`>source:`; C-PIN-01 (i)).
- **Fences get no special case**, in either direction: a line inside a code fence is a candidate exactly
  when parts 1 and 2 hold for it (C-PIN-01 (j), (an), (as); C-PIN-02 (m); Q3).
- A line that starts like a pin and shows no pin sign yields nothing: no pin, no entry, no other finding,
  as today. That silent zone is the price of D20; Q10 (§5) names what stays unseen in it.

| The line (and the next line, where it matters) | Starts like a pin | Candidate | Why |
|---|---|---|---|
| `> source: page.html sha256:<64 hex>` | yes | yes | the canonical form |
| `source: page.html sha256:<64 hex>` · `SOURCE: page.html SHA256:<64 hex>` · `**source**: page.html sha256:<64 hex>` | yes | yes | no `>` needed: `sha256` stands on the line |
| `> source: page.html` · `> Source: notes` · `   >   source:` · `> **Source**: x` | yes | yes | a `>` in front; nothing after the colon matters |
| `source: page.html`, next line `sha256:<64 hex>` | yes | yes | the wrapped pin with no `>`: `sha256` on the next line |
| `Source: the triage notes`, next line `their sha256 sits in the ledger` | yes | yes | the keyword on the next line, in prose or not |
| `**source:** page.html sha256:<64 hex>` | yes | yes | `sha256` on the line (malformed all the same: Q1) |
| `source: page.html` · `SOURCE: page.html` · `**source**: page.html` · `Source: the design review notes`, each with no `sha256` on the line or on the next | yes | **no** (round 1: yes) | no pin sign |
| `source: page.html`, an empty line, then `sha256:<64 hex>` | yes | no | the keyword sits two lines below |
| `Source: triage notes -> release notes` | yes | no | the `>` stands behind the word |
| `Read the source: it pins the spec.` | no | no | `source` is not at the start |
| `the source file says so` · `source references no …` | no | no | no colon right after the word |
| `> sources: x` · `   sources[0]: tool` | no | no | `sources` is another word |
| `> source : x` | no | no | a blank before the colon (Q4) |
| `- source: x` · `>> source: x` · `> ** source**: x` · `#### source: x` | no | no | list marker, a second `>`, a blank after `**`, a header (Q4) |
| `resource: x` · `sourced: x` · `opensource: x` | no | no | another word |
| `> sha256:<64 hex>` | no | no | the second half of a wrap; its first half is the candidate |

A table row whose first cell holds `source: x` is no candidate either (the line starts with `|`;
C-PIN-01 (t)). Part 1 comes first: a line that does not start like a pin is no candidate whatever sign it
shows. A table row, a mid-line mention, a header or a longer word with `sha256` on the same line each stay
silent (C-PIN-01 (aw), (ax), (ay), (az)), as do the near misses of Q4 that carry a `>` or the keyword
(C-PIN-01 (o)–(s), (w)).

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
- Every well-formed line is a candidate: WELL begins with START, and its keyword `sha256` is what HASH
  finds on that same line (pin sign (ii), 0.2). So a build may test a line for a pin first or for a
  candidate first: both orders give one result on every line (round 2).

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
colon (Q1), and, since round 2, a line that starts like a pin, holds no pin and shows a pin sign: prose
behind a `>`, or prose with `sha256` on it or on the next line (C-PIN-01 (ab), (ac), (ag)). Every row of
C-PIN-03 and C-PIN-04 holds a `>` in front of the word (pin sign (i)), so each stays a candidate under
round 2. The same shapes with no `>` are candidates only through the keyword (C-PIN-01 (ad)–(ah), (aj),
(aq), (as)); a misspelled digest name with no `>` and no `sha256` nearby is no candidate (C-PIN-01 (at);
Q10).

### 0.5 Output contract (exit 0 and exit 1)
- `findings` gains exactly one key, `malformed_pins`: a JSON list, present in every exit-0 and exit-1
  report and in the map's copy of the report, `[]` when no candidate is malformed.
- One entry per malformed pin, with exactly three keys:
  - `claims_file`: `os.path.relpath(<the --claims value>, <os.path.abspath of --root>)`, the same string
    as the `path` of that file's entry in the map's `sources` list;
  - `line`: a JSON integer ≥ 1 (never a string, never a boolean), the line's number by 0.1;
  - `text`: the line after `str.strip()`, nothing else removed or rewritten (the one leading U+FEFF of a
    file is no part of line 1; 0.1).
- Entries sort by the claims file's position among the `--claims` arguments, then by ascending line. No
  dedupe: two malformed lines with the same text give two entries.
- A malformed pin adds nothing anywhere else: no `counts.source_pins`, no `source_drift` entry (its path is
  never resolved or hashed), no new count, no other finding.
- `ok` = all eight findings are empty; `exit` = 0 when `ok`, else 1.
- Kept unchanged (C-PIN-06): the report keys `ok`, `exit`, `counts`, `fixtures_checked`, `findings`,
  `map_hash`; the six `counts` keys `claims`, `test_files`, `claims_with_tests`, `known_bad`,
  `source_pins`, `table_row_definitions`; the seven other findings and their values; the map keys
  `header`, `id_pattern`, `sources`, `claims`, `tests`, `report`, `hash`; the header text; the hash recipe;
  exit 2 with `{"ok": false, "error": "claims file missing: <the --claims value>", "exit": 2}`. Round 2:
  one input may read differently from today in those kept values, a claims file that opens with a
  byte-order mark, because every line scan of that file now runs without the mark (0.1; C-PIN-01 (be);
  Q9). The names, the shapes and the recipes stay.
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
  and so are the cases with two claims files (C-PIN-01 (ap); C-PIN-02 (v); C-PIN-04 (f), (g2)): they run
  once (kept in round 2 by owner decision D23).
  Every expected line above 1 moves by the number inserted; an expected line 1 stays 1 (C-PIN-01 (bb)).
  The seed comes from `CLAIMS_CHECK_TEST_SEED` (random when unset) and is printed with the name and the
  shift, so a red variant replays.
  Round 2: a filler line and a random name hold no `>` and no `sha256` (lower-case letters, digits, one
  blank and `.html` only), and the fillers go in right after line 1. So a variant never adds, removes or
  moves a pin sign: lines that a case sets next to each other stay next to each other, and where a case
  replaces line 1 or the first two lines of G, the fillers follow the case's own line 1 (C-PIN-01 (z),
  (ao), (ba)–(bg)). C-PIN-01 (bg) takes its expected digest from the bytes its own run wrote.
- **Missing-script trap:** a missing or renamed script makes `python3 -I` exit 2 with empty stdout. Every
  test parses stdout as JSON, and the exit-2 test also asserts the error text, so a missing script reads
  red.
- **One run per case**, no retry (R13); each case builds its own fixture root.
- **Red today:** every test that asserts the new key or an entry reads red against the reference build.
  A test that checks only kept behaviour (the kept rows of C-PIN-02, C-PIN-06 (c), (e), C-PIN-08 (b)–(d))
  reads green today: list it as green by design and prove it can fail with the first mutant group of §3,
  planted in a scratch copy of today's script. Round 2: C-PIN-02 (z4) and (z5) join those kept rows. Each
  new exit-0 row of C-PIN-01 reads red today for the missing key; (z), (ba), (be) and (bg) read red today
  on the pin count, the exit code or the claim count as well.

### 0.8 Today versus after the fix (G, line 2 replaced; observed on the reference build)

| Line 2 of G becomes | Today: exit · source_pins · source_drift | After the fix |
|---|---|---|
| `> source: page.html` then `> sha256:{PIN}` (wrap before the keyword) | 0 · 0 · `[]` (silent) | 1 · 0 · `[]` · one entry at line 2 |
| wrap after `sha256:` · hex split 32 + 32 | 0 · 0 · `[]` | 1 · 0 · `[]` · one entry at line 2 |
| hex of 63, 12 or 0 characters | 0 · 0 · `[]` | 1 · 0 · `[]` · one entry |
| missing path · empty pin · a blank inside the path | 0 · 0 · `[]` | 1 · 0 · `[]` · one entry |
| `sha256=` · `sha-256:` · `sha512:` · `md5:` · a `g` inside the hex | 0 · 0 · `[]` | 1 · 0 · `[]` · one entry |
| `**source:** page.html sha256:{PIN}` | 0 · 0 · `[]` | 1 · 0 · `[]` · one entry (Q1) |
| `Source: the design review notes` (no `>`; no `sha256` on it or on the next line) | 0 · 0 · `[]` | unchanged: no pin sign, so no candidate (round 2, D20; round 1: one entry) |
| `source: page.html` then `sha256:{PIN}` (the wrap with no `>`; round 2) | 0 · 0 · `[]` (silent) | 1 · 0 · `[]` · one entry at line 2 |
| `Source: the triage notes` then `their sha256 sits in the ledger` (round 2) | 0 · 0 · `[]` | 1 · 0 · `[]` · one entry at line 2 |
| `> Source: notes` · `> ſource: page.html` (the long s, U+017F; round 2) | 0 · 0 · `[]` | 1 · 0 · `[]` · one entry |
| `source: page.html`, an empty line, then `sha256:{PIN}` (round 2) | 0 · 0 · `[]` | unchanged: the keyword sits two lines below, so no candidate |
| a fenced example `> source: <path relative to the claims file> sha256:<hex>` | 0 · 0 · `[]` | 1 · 0 · `[]` · one entry at line 3 (Q3) |
| `{PIN_UPPER}` or the first 10 hex upper-cased (the right hash) | 1 · 1 · `changed`, pinned `D781A37F6369` | 1 · 0 · `[]` · one entry |
| trailing text · a trailing period · a 65th hex digit | 0 · 1 · `[]` | unchanged (Q2) |
| `SOURCE:`/`SHA256:` · `Source:` · no `>` · no blanks · tabs · `**source**:` · `> **Source**:` · CRLF file · lone `\r` after line 1 · pin inside a fence | 0 · 1 · `[]` | unchanged |
| an absolute path to a missing file | 1 · 1 · `missing` | unchanged |
| `Read the source: …` · `- source: …` · `> source : …` · `> sources: …` · `>> source: …` | 0 · 0 · `[]` | unchanged: no candidate (Q4) |
| a form feed, no-break space, ideographic space or em space before the `>` or between it and `source:` | 0 · 0 · `[]` (silent) | 1 · 0 · `[]` · one entry; `str.strip()` takes the outer blanks, the inner ones stay |
| `so` + an undecodable byte + `urce: page.html sha256:{PIN}` | 0 · 0 · `[]` | unchanged: the byte reads as U+FFFD, so no candidate |
| the first two lines of G become one line: U+FEFF (a byte-order mark) + `> source: page.html sha256:{PIN}` | 0 · 0 · `[]` (silent) | 0 · 1 · `[]`: the mark reads as absent, so a pin on line 1, drift checked (round 2, D21; round 1: unchanged, no candidate) |
| the first two lines of G become one line: U+FEFF + `> source: page.html` (round 2) | 0 · 0 · `[]` (silent) | 1 · 0 · `[]` · one entry at line 1, no U+FEFF in its text |
| G plus U+FEFF + `> source: page.html sha256:{PIN}` as line 3 (round 2) | 0 · 1 · `[]` | unchanged: a mark on a later line stays an ordinary character, so no second pin and no entry |
| no-break, ideographic and em spaces as the blanks of a well-formed pin | 0 · 1 · `[]` | unchanged |
| path `./gone.html` · a path in back-quotes · a path holding an undecodable byte | 1 · 1 · `missing`, the path as written (the byte as U+FFFD) | unchanged |
| a line separator, a form feed or NEL inside a line, ahead of a pin-like tail | 0 · 0 · `[]` | unchanged: the tail starts no pin |
| a wrapped pin whose path holds an undecodable byte | 0 · 0 · `[]` (silent) | 1 · 0 · `[]` · one entry with U+FFFD in its text |

---

## 1 · Claims

#### C-PIN-01 · A pin candidate starts like a pin and shows a pin sign (a `>` in front, or `sha256` on its line or the next); prose that only starts with "Source:" is none
**Predicate.** For every line L of every `--claims` file (0.1): when L is a pin candidate (0.2:
`START.match(L)` succeeds and L shows a pin sign), L yields exactly one pin or exactly one
`malformed_pins` entry; otherwise it yields neither. Formally, with C the candidate lines of a run, P ⊆ C
the well-formed ones and M = C \ P: `counts.source_pins == |P|`, `len(findings.malformed_pins) == |M|`,
and the set of `(claims_file, line)` pairs of the entries equals M. A non-candidate line adds no pin, no
drift entry and no `malformed_pins` entry. Lines are read per 0.1: the one leading U+FEFF of a file is no
part of its line 1.
**Scope.** Every line of every claims file, fenced lines included (0.1). A line that starts like a pin and
shows a pin sign is a candidate whatever else it holds: a prose line `Source: the triage notes` right
above a line that holds `sha256` is a candidate and, holding no pin, a finding (reword it, or start it
with a list marker). The same prose line with no `>` in front and no `sha256` on it or on the next line
is no candidate and yields nothing, as today.
**Evidence.** E1 + E3 (0.7).
**Violation.** A candidate that yields nothing (today's fail-open; a wrapped pin with no `>` among them),
one that yields both a pin and an entry, a non-candidate that yields an entry (prose that only starts
like a pin: round 1's rule), a pin sign read from the wrong place (the line before, two lines below, the
next claims file, a `>` behind the word), a leading byte-order mark that hides line 1 (round 1's
reading), or a U+FEFF dropped anywhere else.
**Check.** One fixture root per case, compared per 0.7.
**B_f, one line** (G, line 2 replaced; each case expects exit 1, `ok` false, `source_pins` 0,
`source_drift` `[]`, `malformed_pins` exactly `[{"claims_file": "docs/x-claims.md", "line": 2, "text":
<the line stripped>}]`, the other six findings empty). One case per line:
- (d) `   >   source: page.html` → text `>   source: page.html`
- (e) a tab, `>`, a tab, `source:`, a tab, `page.html` → text `>` + tab + `source:` + tab + `page.html`
- (g) `> **Source**: page.html`
- (h) `**source:** page.html sha256:{PIN}` (the bold closed after the colon; Q1). Round 2: no `>` stands in
  front, so the keyword on the line is what makes it a candidate.
- (i) `>source:`
- (j) lines 2–4 = a line of three backticks, `> source: <path relative to the claims file> sha256:<hex>`, a
  line of three backticks → one entry at line 3 with that text (Q3).
- (x) line 2 = a form feed, a no-break space, `>`, an ideographic space (U+3000), an em space (U+2003),
  `source: page.html` → text `>` + U+3000 + U+2003 + `source: page.html`. Any blank of 0.1 counts;
  `str.strip()` drops the outer ones and the inner ones stay.
- (ac) `> Source: notes` (round 2: prose behind a `>`; pin sign (i))
- (ae) `source: page.html SHA256:{PIN[:12]}` (round 2: no `>`; the keyword in upper case on the line)
- (ah) `source: sha256sums.txt` (round 2: no `>`; the six characters inside a file name, with no colon and
  no word boundary)
- (ai) `> ſource: page.html` (round 2, defect 3: the long s, U+017F, which `re.IGNORECASE` folds to `s`; the
  text keeps the `ſ`. A build that lower-cases the line and then matches case-sensitively finds no
  candidate here.)
- (aj) `Source: page.html ſha256:{PIN[:12]}` (round 2: no `>`; the long s inside the hash keyword; the text
  keeps it)

**B_f, two lines** (round 2; G, line 2 replaced by two lines; the same expectation: exactly one entry, at
line 2, whose text is the first line; the second line yields nothing). One case per line:
- (ab) `Source: the triage notes` + `\n` + `their sha256 sits in the ledger` (prose right above a line that
  holds the keyword; Q8)
- (ad) `source: page.html` + `\n` + `sha256:{PIN}` (the wrapped pin with no `>`: the bug this fix exists for)
- (af) `source: page.html` + `\n` + `Sha256:{PIN}` (the keyword in mixed case on the next line)

**B_f, own expectations** (round 2; `ok` false and the other six findings empty in each):
- (ag) G, line 2 replaced by `Source: the triage notes` + `\n` + `> source: page.html sha256:{PIN}` → exit
  1, `source_pins` 1, `source_drift` `[]`, exactly one entry, at line 2, with the first line as its text.
  The next line counts as a sign even when it is a full pin of its own, and that pin still counts (Q8).
- (aq) G plus `source: page.html sha256:{PIN[:12]}` as line 9, the last line, with no line terminator →
  exit 1, `source_pins` 1, `source_drift` `[]`, exactly one entry, at line 9, with that text. Sign (ii)
  needs no next line, and the last line of a file reads an empty one.
- (as) G plus four lines as lines 3–6: a line of three backticks, `source: page.html`, `sha256:{PIN}`, a
  line of three backticks → exit 1, `source_pins` 1, `source_drift` `[]`, exactly one entry, at line 4,
  with text `source: page.html`. The look ahead works inside a fence as outside (Q3).

Today every one of these B_f rows reads exit 0 with nothing reported ((ag), (aq) and (as) with
`source_pins` 1, the others with 0).
**Known-good, no pin sign** (G, line 2 replaced by the line or lines; each case expects exit 0, `ok` true,
`source_pins` 0, `source_drift` `[]`, `malformed_pins` `[]`, the other six findings empty). Rows (a), (b),
(c) and (f) were B_f rows in round 1 and keep their letters. One case per line:
- (a) `Source: the design review notes`
- (b) `SOURCE: page.html`
- (c) `source: page.html`
- (f) `**source**: page.html`
- (aa) `Source: the triage notes` + `\n` + `kept with the release files` (round 2: prose, no keyword near)
- (al) `source: page.html`, an empty line, `sha256:{PIN}` (round 2: the keyword two lines below, behind an
  empty line)
- (am) `source: page.html`, `the page of rule 5`, `sha256:{PIN}` (round 2: two lines below, behind a text
  line)
- (ar) `Source: triage notes -> release notes` (round 2: a `>` behind the word is no sign)
- (at) three lines, `source: page.html sha-256:{PIN}`, `Source: page.html sha512:{PIN}` and
  `**source**: page.html md5:{PIN[:32]}` (round 2: another digest name is no sign; Q10)
- (au) `Source: page.html ßha256:{PIN[:12]}` (round 2: U+00DF; `str.casefold()` would turn it into
  `ssha256`, `re.IGNORECASE` does not; Q7)
- (av) `Source: digests use sha` + `\n` + `256 bits each` (round 2: the six characters split across two
  lines)

**Known-good, line 3 added** (G plus the line as line 3; each case expects exit 0, `ok` true,
`source_pins` 1, `source_drift` `[]`, `malformed_pins` `[]`). One case per line:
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
- (ak) `Source: the triage notes` (round 2: the pin right above it, on line 2, is no sign. The look goes
  ahead only, and the line after it is empty.)
- (an) round 2: three lines as lines 3–5, a line of three backticks, `source: string | null`, a line of
  three backticks (a code line in a fence with no sign; Q3)
- (aw) `| source: page.html sha256:{PIN} | x |` (round 2: (t) with the keyword on the line)
- (ax) `Read the source: its sha256 pins the spec.` (round 2: (k) with the keyword)
- (ay) `#### source: page.html sha256:{PIN}` (round 2: (u) with the keyword)
- (az) `resource: page.html sha256:{PIN}` (round 2: (v1) with the keyword)

**Known-good, own shapes:**
- (y) no line 3: G's line 2 replaced by `so`, one undecodable byte (0xFF), then `urce: page.html` and
  `sha256:{PIN}` after a blank → exit 0, `ok` true, `source_pins` 0, `malformed_pins` `[]`. The byte reads
  as U+FFFD (0.1), so the line starts no candidate.
- (ao) round 2: G with line 1 replaced by `# claims, each page pinned by sha256`, plus one more line,
  `Source: the closing notes`, as line 9, the last line, with no line terminator → exit 0, `ok` true,
  `source_pins` 1, `source_drift` `[]`, `malformed_pins` `[]`. The last line reads an empty next line,
  never line 1 of its file.
- (ap) round 2: two claims files and no variant (0.7). `<root>/a/y-claims.md` = the two lines
  `#### C-V-01 · a`, `Source: the closing notes`; `<root>/b/z-claims.md` = the two lines
  `sha256:{PIN} is the page hash`, `**C-V-02** b`; every line ends with `\n`. Run with G's tests and
  fixtures and `--claims <root>/a/y-claims.md --claims <root>/b/z-claims.md` → exit 0, `ok` true,
  `source_pins` 0, `source_drift` `[]`, `malformed_pins` `[]`. The look never crosses into the next
  claims file.

**Byte-order mark** (round 2, D21; "the mark" = one U+FEFF, bytes EF BB BF; each case states its own
expectation, and the other six findings stay empty unless the case says otherwise):
- (z) no line 3: G's first two lines replaced by one first line, the mark followed by
  `> source: page.html sha256:{PIN}` → exit 0, `ok` true, `source_pins` 1, `source_drift` `[]`,
  `malformed_pins` `[]`. The mark reads as absent (0.1), so line 1 is a pin and its drift gets checked.
  Round 1 expected `source_pins` 0 here; the owner reversed it (D21).
- (ba) the (z) file, with `docs/page.html` deleted → exit 1, `ok` false, `source_pins` 1, `source_drift` ==
  `[{"path": "page.html", "problem": "missing"}]`, `malformed_pins` `[]`. A pin behind the mark is
  drift-checked like any other.
- (bb) G's first two lines replaced by one first line, the mark followed by `> source: page.html` → exit
  1, `ok` false, `source_pins` 0, `source_drift` `[]`, `malformed_pins` ==
  `[{"claims_file": "docs/x-claims.md", "line": 1, "text": "> source: page.html"}]`: the text holds no
  U+FEFF.
- (bc) G plus one line as line 3, the mark followed by `> source: page.html sha256:{PIN}` → exit 0, `ok`
  true, `source_pins` 1 (G's own pin on line 2), `source_drift` `[]`, `malformed_pins` `[]`. A mark at the
  start of a later line stays an ordinary character: no blank, so that line starts no pin and no
  candidate.
- (bd) G's first two lines replaced by one first line, two marks followed by
  `> source: page.html sha256:{PIN}` → exit 0, `ok` true, `source_pins` 0, `source_drift` `[]`,
  `malformed_pins` `[]`. Exactly one mark drops; the second stays, and it is no blank.
- (be) G with line 1 replaced by the mark followed by `#### C-V-03 · nobody tests me` → exit 1, `ok`
  false, `source_pins` 1, `counts.claims` 3, `orphan_claims` `["C-V-03"]`, `missing_known_bad`
  `["C-V-03"]`, `source_drift` `[]`, `malformed_pins` `[]`. The mark drops for every line scan of the
  file, the claim-definition scan included (0.1; Q9). Today: exit 0 with `counts.claims` 2, the
  definition unseen.
- (bf) G with line 1 replaced by an empty line and line 2 by the mark followed by
  `> source: page.html sha256:{PIN}` → exit 0, `ok` true, `source_pins` 0, `source_drift` `[]`,
  `malformed_pins` `[]`. The mark drops only as the first character of the file, never from the first
  non-empty line.
- (bg) the (z) file, run with `--map-out` to a path outside the fixture root → exit 0, `ok` true,
  `source_pins` 1, `malformed_pins` `[]`; the map's `sources` ==
  `[{"path": "docs/x-claims.md", "sha256": <D>}]` with D the sha256 of the claims file's bytes as the
  test wrote them (the three mark bytes included), and the map's `report` equals the report on stdout.
  The digest covers the stored bytes, never the decoded text.

Rows (o)–(s) encode the Q4 default. Today every known-good row above reads red only for the missing key
(the exit code and the pin count already hold). The mark rows read today: (bc), (bd), (bf) red only for
the missing key; (z), (bg) with `source_pins` 0; (ba), (bb) exit 0 with nothing reported; (be) exit 0 with
`counts.claims` 2.
**B_o.** C-PIN-07 (a): the real docs' prose lines that start with `source` or `sources` stay silent.
**Mutants.** The start pattern's mutants, re-read against the round-2 rows (in square brackets: the extra
rows that kill a build which tests for a candidate before it tests for a pin): START case-sensitive →
(g), (ab), (ac), (ag), (ai), (aj) [C-PIN-02 (a), (b), (z4), (z5)]; `>` required in START → (h), (ab),
(ad)–(ah), (aj), (aq), (as) [C-PIN-02 (b), (c), (f), (z4), (z5)]; no leading blanks → (d), (e), (x) and
C-PIN-04 (c), (c2), (c3); no `**` → (g), (h) [C-PIN-02 (f)]; START searched anywhere in the line (anchor
dropped) → (q), (r), (s), (aw), (ax), (ay), (az), (bc), (bd), (bf); the colon dropped from START → (o),
(p); a blank allowed before the colon → (p); a list marker allowed → (q); `sources` allowed, or letters
allowed after the word → (o); several `>` allowed → (r); a blank allowed inside the bold run → (s); a
table-cell `|` allowed in front → (aw); a header marker allowed in front → (ay); letters allowed before
the word → (az); fenced lines skipped → (j), (as); blanks limited to ASCII (`re.ASCII`) → (x), (ai) and
C-PIN-04 (c2) [C-PIN-02 (z4)]; a `[ \t]` class → (x) and C-PIN-04 (c2); lines split with `splitlines()` →
(x); the entry's `text` stripped of ASCII blanks only → (x) and C-PIN-04 (c2); the text NFKC-normalised →
(x), (ai), (aj); an undecodable byte dropped (`errors="ignore"`) or read strictly → (y). The round-2
mutants (the pin signs, the look ahead, the hash keyword, the mark) carry the ids M-R2-01 … M-R2-38 in §3.
**Tautology.** A test that asserts only "an entry exists" passes a script that flags line 1 or the whole
file: each case compares the entry's line and text. A test with only candidate rows passes round 1's rule
(every line that starts like a pin is a finding), and a test with only no-candidate rows passes a script
that never flags: both groups run, and they meet in pairs. (aa) and (ab) differ only in the next line's
words; (c) and (ad) only in the next line; (ad) and (al), (am) only in what lies between; (ar) and (ac)
in where the `>` stands; (au) and (aj) in the first letter of the keyword. Known-good rows with no pin
sign ((k)–(n2), (t)–(v3)) stop only a build that flags by the word alone; the edge of START rests on the
rows that carry a sign ((o)–(s), (w), (aw)–(az)). The key-presence rule (0.7) stops a defaulted `[]` from
greening the known-good rows today. Each case is its own fixture root, so one row cannot satisfy another.
The mark rows compare the pin count, the drift list and the entry's text, so "drop it everywhere" ((bc),
(bd), (bf), C-PIN-04 (c3)) and "drop it nowhere" ((z), (ba), (bb), (be), (bg)) both read red.
**Round 2.** D20 narrows the candidate (0.2) and D21 reverses the byte-order mark (0.1). Flipped: (a),
(b), (c), (f), each a malformed pin in round 1, now no candidate (exit 0, nothing reported); (z), no pin
in round 1, now a pin on line 1. Every other existing row of this claim keeps its expected result: (d),
(e), (g), (i), (j), (x) hold a `>` in front, (h) holds the keyword, and (k)–(w), (y) never started like a
pin. New: (aa)–(az) for the candidate rule, (ba)–(bg) for the mark. The cases this round had to carry:
prose with no keyword near it → (aa); the same prose with the keyword on the next line → (ab);
`> Source: notes` → (ac); the wrapped pin with no `>` → (ad); the keyword two lines below → (al), (am);
the keyword in upper case on the line → (ae); a well-formed pin with no `>` → C-PIN-02 (b), (c), (f),
(z4), (z5); the long s → (ai). The predicate's last sentences changed with them: a non-candidate line
adds no pin, no drift entry and no entry (round 1 said "changes no field of the report", which a claim
definition on line 1 behind a mark would contradict: (be)). The tests that round 2 supersedes sit in the
table near the header.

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
- (z4) `ſource: page.html ſha256:{PIN}` (round 2: no `>`; the long s, U+017F, in both keywords. A pin today
  and after: `re.IGNORECASE` folds it to `s` in both places, 0.2 and 0.3)
- (z5) `SOURCE: page.html SHA256:{PIN}` (round 2: no `>`; both keywords in upper case)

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

Today (a)–(t) and (v)–(z5) hold except for the missing key; (u1) and (u2) read wrong.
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
`splitlines()` → (z3). Round 2: `re.I` dropped from the pin pattern → also (z4), (z5); `>` required in the
pin pattern → also (z4), (z5); the line lower-cased and then matched case-sensitively → (u1), which reads
exit 0, and (z4), which loses its pin. A build that tests for a candidate before it tests for a pin
leans on the kept rows with no `>` to catch a broken pin sign (ii): the same-line look dropped → (b),
(c), (f), (z4), (z5); the hash keyword case-sensitive → (z4), (z5); the hash keyword or the start matched
after `lower()`, or with `re.ASCII` → (z4) (M-R2-04, M-R2-11, M-R2-16 in §3).
**Tautology.** Each kept row asserts `source_pins` 1 and drift `[]` and `malformed_pins` `[]` together: a
silent drop reads `source_pins` 0, a flag reads an entry. The drift rows have known-good partners (the
unchanged page), so a constant `changed` cannot pass. In (r1) and (r2) the decoys hold the pinned bytes
exactly where a wrong resolution would look, so the wrong folder gives the wrong verdict both ways.
Rows (x), (y), (y2), (z) and (z2) compare the whole `source_drift` list, so a path rewritten on its way
out reads red however it is rewritten, on the `missing` branch ((y), (z), (z2)) and on the `changed` one
((y2)). (z3) expects `source_pins` 0: a build that splits lines wider reads a pin there. (z4) and (z5)
hold no `>`, so their one pin sign is the keyword: a build that reads the keyword, or the start, in
another letter folding than WELL does drops the pin or flags it, and the whole-report comparison (0.7)
shows either.
**Round 2.** No expected result of this claim moves. Every kept form holds `sha256` on its own line, so
under 0.2 each stays a candidate and under 0.3 each keeps parsing, with a `>` in front or without: (b),
(c) and (f) are the well-formed pins with no `>`. New: (z4) and (z5), two more of that kind; like the
other kept rows they read green today by design (0.7). Owner decision D22 settles the upper-case hex as
these claims have read since round 1: (u1) and (u2) stay as written (Q6, answered).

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
- (o) lines 2–2,501 = `> source: f1.html` … `> source: f2500.html` → exit 1, `source_pins` 0, 2,500
  entries in line order (lines 2 to 2,501, each with its own text): the list has no cap. Round 2 raised
  this row from sixty entries, a size that a cap of 100 passed.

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
escape) → (n); the list capped (50, 100 or 1,000 entries in all, or 20 per file) → (o) (M-R2-25 in §3).
**Tautology.** (a) exits 0 today, so a test that asserts only "no crash", `source_drift == []` or
`source_pins == 0` is green today and after any build: every case asserts exit 1 and the exact entry
first. The right hash on the next line, with the page in place, means a "repair" would read fully green,
which the case forbids. (m) makes the empty drift list prove non-resolution rather than a present file.
(o) compares all 2,500 entries, the last one included, so a cap at any round number below that shows.
**Round 2.** No expected result of this claim flips: every candidate row here holds a `>` in front (pin
sign (i) of 0.2), so each stays a candidate under D20, and (f) stays a malformed pin (D22). Changed: (o),
raised from 60 to 2,500 entries (defect 2 of the recheck audit: "no cap" must name a size that a cap of
100 cannot pass). The wrapped pin with no `>` in front sits in C-PIN-01 (ad), (af), (as), where the next
line is what makes it a candidate.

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
- (c3) round 2: line 2 = a blank, `> source: `, one U+FEFF, `page.html`, one U+FEFF → exit 1,
  `source_pins` 0, one entry at line 2 with text `> source: ` + U+FEFF + `page.html` + U+FEFF. A U+FEFF
  that does not open the file is an ordinary character (0.1): no blank, so the strip leaves the one at the
  end of the line, and nothing takes out the one inside it.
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
- (k) line 2 = `> source: ` + 4,990 × `x` → one entry whose text is the whole line (5,000 characters):
  never a cut. Round 2 raised this row from 1,110 characters, a size that a cut at 2,000 passed.

**Mutants.** `claims_file` as given (absolute) → (a); relpath against the cwd → (a); a 0-based line →
every case; one counter across files → (f) (y's line reads 5); the raw line, or `rstrip()` only → (c),
(d); an extra key → (b); entries sorted by `claims_file`, by text, or reversed → (f), (g); dedupe by text →
(g); `line` as a string → (b); `text` cut at 200, 1,000, 2,000 or 4,096 characters → (k) (M-R2-26 in §3);
the strip limited to ASCII blanks → (c2); the text NFKC-normalised → C-PIN-01 (x), (ai), (aj), and never
(c2), whose text holds ASCII characters only once it is stripped (round 2 corrects this line: defect 1 of
the recheck audit); a U+FEFF taken out of an entry's text, stripped off its end, or dropped from every
line on read → (c3) (M-R2-18, M-R2-20, M-R2-24); dedupe by line and text across files → (g2); a line
counter that skips blank lines, or a hand-kept counter that the table-range loop overwrites → (i);
`splitlines()` → (j).
**Tautology.** The expected `claims_file` comes from the layout the test built (the root and folder it
chose), never from the report. (f)'s argument order differs from both alphabetical orders of the paths, so
any sort reads red, and its line numbers differ between the files, so a shared counter reads red.
Comparing `claims_file` with the map's `sources` path ties the two outputs together. (i) puts a table-range
row before the malformed line and (j) puts three break characters inside one line, so a line counter that
drifts shows in the number; (c2) and (k) compare the whole text, so a narrower strip or a cut shows too.
(k) compares all 5,000 characters, so a cut at any round number below that shows. (c3) holds one U+FEFF
inside the text and one at its end, so a build that drops the mark from every line, or counts it as a
blank when it strips, shows in the text; C-PIN-01 (bb) is its partner, where the one mark that opens the
file must not show.
**Round 2.** No expected result of this claim flips: every candidate row here holds a `>` in front (pin
sign (i) of 0.2). Changed: (k), raised from 1,110 to 5,000 characters (defect 2 of the recheck audit:
"never a cut" must name a size that a cut at 2,000 characters cannot pass). New: (c3), a U+FEFF inside
and at the end of a candidate line (D21: only the one mark that opens a file reads as absent). Corrected:
the Mutants line (defect 1: NFKC kills C-PIN-01 (x), never (c2)). The predicate's "the line" means the
line as 0.1 reads it: line 1 of a file that opens with a byte-order mark carries no mark (C-PIN-01 (bb)).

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
**Round 2.** No case of this claim moves, and H1 and H2 stay: G and S hold no byte-order mark, and every
line of theirs that starts like a pin holds a `>` in front. Three notes. (1) "Everything else stays as it
is" now carries one exception, set by D21 through 0.1: a claims file that opens with a byte-order mark
reads without it for every line scan, so a claim definition on its line 1 counts (C-PIN-01 (be):
`counts.claims` 3 where today reads 2). No key, count name, finding name, header text, hash recipe or exit
code moves with it, and the file's digest in the map's `sources` list keeps covering the stored bytes
(C-PIN-01 (bg)). (2) (f) means the 12 test functions that predate the pin work. The round-1 pin tests that
round 2 supersedes (the table near the header) wait for the next tests author, and (f) does not cover
them. (3) (g) holds as written for the four handoffs it names. This doc's own map and handoff lag this
amendment until the tests round writes them again (§6): the workflow's job, never a build's.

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
truth-loop workflow prescribes. Round 2: the oracle drops no byte-order mark either. A doc that opened
with one and held a pin on line 1 would count that pin in `source_pins` (0.1) and not in n, and read red
here like any other non-canonical form; no claims doc of the plugin opens with a mark.
**Recorded at t_fix** (this doc's author, scratch copies of all seven docs, under a model of 0.2–0.4): 0
malformed in each; canonical pins: agnostic 0; dashboard-match 2 (lines 3–4); gate-phase 3 (lines 3–5);
ledger 0; pipeline-config 4 (lines 3–6); spec-check 1 (line 3); this file 1 (line 3). None would trip. The
prose lines there that start with `source` or `sources` (dashboard-match `  sources, formulas, …` and
`   sources[0]: tool…`; spec-check `source references no …`) are no candidates. Today's drift of the real
files (gate-phase 2 `changed`, pipeline-config 1, spec-check 1) is not part of this claim: in the scratch
copy every pin reads missing.
**Recorded in round 2** (2026-11-13, this doc's author; scratch copies of all seven docs; a throwaway
script outside the repo that applies 0.1–0.4 as amended, a scratch build of the round-2 rule, and the
reference build): 0 malformed in each. Canonical pins, 11 in all: agnostic 0; dashboard-match 2 (lines
3–4); gate-phase 3 (lines 3–5); ledger 0; pipeline-config 4 (lines 3–6); spec-check 1 (line 3); this file
1 (line 3). Lines that start like a pin: the same 11. Each one holds a `>` in front and `sha256` on its
line, so each stays a candidate, reads well-formed and counts: 11 pins by the model, 11 by the scratch
build, 11 by the reference build. Lines that start like a pin and show no pin sign: 0, so the narrower
candidate of D20 takes nothing away here. No doc opens with a byte-order mark, so D21 moves no count here.
The amended rule keeps every pin. Cases (a)–(e) on those copies, 45 runs (7 + 11 + 5 + 11 + 11): each
reads as written here for the scratch build of the round-2 rule, in both orders of deciding (pin first,
candidate first); each reads red for the reference build, which prints no `malformed_pins` key.
**B_o** (live known-bad, drawn from the real docs on every run):
- (b) for each F and each canonical pin line i: a scratch copy with the blank before `sha256:` on line i
  replaced by `\n> ` (the wrap) → `malformed_pins` == `[{"claims_file": <the copy's path relative to its
  temp root>, "line": i, "text": "> source: " + p_i}]`, `source_pins` == n − 1, `source_drift` == the
  `missing` entries of the other pins, in order.
- (c) for each F with n ≥ 1: the hex of its first canonical pin upper-cased → one entry at that line with
  the upper-cased line as text, `source_pins` == n − 1, `source_drift` == the `missing` entries of the
  other pins, in order (none for the upper-cased one).
- (d) round 2, for each F and each canonical pin line i: a scratch copy with the `> ` in front of line i
  cut and the blank before `sha256:` replaced by `\n` (the wrapped pin with no `>` in front: line i reads
  `source: ` + p_i, and the next line reads `sha256:` + the hex) → `malformed_pins` == one entry for that
  copy at line i with text `source: ` + p_i, `source_pins` == n − 1, `source_drift` == the `missing`
  entries of the other pins, in order. The next line makes line i a candidate (pin sign (iii) of 0.2).

**Known-good, live** (round 2, drawn from the real docs on every run):
- (e) for each F and each canonical pin line i: a scratch copy with only the `> ` in front of line i cut
  (a full pin with no `>` in front) → `malformed_pins` == `[]`, `source_pins` == n, and `source_drift` ==
  every pin `missing`, in order, as in (a).

**Violation.** A claims doc in the tree holds a wrapped, short or upper-case pin, or a prose line that
starts like a pin and shows a pin sign (0.2); or the build drops or mis-parses a real pin, with or without
a `>` in front (`source_pins` below n, a drift path that differs from the token); or the build stays
silent on a real pin wrapped with no `>` in front.
**Mutants.** A pin path pattern narrower than `\S+` (no `/` or `.`) → (a); `source_pins` counting
candidates → (b), (d); the wrap join → (b); the new check off under `--no-fixtures` → (b); hex accepted in
any case → (c); a "no pin" finding → (a) on agnostic and ledger; the glob pointed at another folder → the
floor. Round 2: the next-line look dropped → (d) (M-R2-02 in §3); a `>` required at the start of a
candidate → (d), and (e) too when the build decides the candidate before the pin; a `>` required by the
pin pattern → (e); the same-line look dropped by a build that decides the candidate first → (e) on the
last pin of each doc (M-R2-16); START searched anywhere on the line → (a) on this file, which quotes pin
text in mid-line (M-R2-34). One round-1 mutant moved: START without its colon read red on (a) for
dashboard-match, spec-check and this file, which hold lines that start with the bare word or with a
longer word built on it; since round 2 those lines show no pin sign and count for nothing, so (a) reads
green on it, and C-PIN-01 (o), (p) kill it (M-R2-38).
**Tautology.** An empty glob would pass "every doc reads clean": the floor (at least 7 files, this file
among them, at least one pin) closes it. A defaulted `.get(…, [])` would pass today: the key-presence rule
closes it. Asking for each canonical pin as a `missing` drift entry proves that every real pin was parsed
and checked, not only counted. Copying each doc alone stops a pin to a sibling doc (pipeline-config pins
`ledger-claims.md`) from resolving. (d) and (e) differ by one line break and nothing else: the same path
and hex read as a malformed pin when wrapped and as a pin when whole, so a build passes both only when the
next-line look and the pin with no `>` in front both work on real pin text.
**Round 2.** No existing case moves: (a), (b) and (c) keep their expected results, since every canonical
pin holds a `>` in front and `sha256` on its line, and line i of the wrap in (b) keeps its `>`. New: (d),
the wrapped pin with no `>` in front on real pin text (the bug this fix exists for, D20), and (e), its
known-good partner. The counts above show that the amended rule keeps every pin of the seven docs and adds
no malformed one. The oracle stays as narrow as before (Evidence).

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
| 3 | Narrow the candidate further than 0.2, so odd forms that show a pin sign stay silent (`> Source:`, tabs, a bold run, the keyword in upper case or on the next line, a wrap with no `>`, a last line) | C-PIN-01 (d), (e), (g)–(j), (x), (ab)–(aj), (aq), (as); C-PIN-07 (d) |
| 4 | Flag every line that holds "source", or every line that starts like a pin (round 1's rule), so every malformed row passes | C-PIN-01 (a)–(c), (f), (k)–(w), (aa), (ak)–(ap), (ar), (at)–(az); C-PIN-07 (a) |
| 5 | Accept an upper-case hex and compare it case-insensitively | C-PIN-02 (u1), (u2) |
| 6 | Count a malformed line as a pin, or drift-check its half-parsed path | C-PIN-03 (a), (m); C-PIN-05 (d) |
| 7 | Report only the first malformed line per file, or scan only the first claims file | C-PIN-03 (l); C-PIN-04 (f) |
| 8 | Put absolute or cwd-relative paths into entries (machine paths in committed maps) | C-PIN-04 (a); C-PIN-08 (d) |
| 9 | Tests read `findings.get("malformed_pins", [])`, so "no finding" rows stay green for a script without the key | 0.7 key presence; C-PIN-06 (a), (b); C-PIN-07 |
| 10 | Tests assert only `exit == 1`, so a script that always exits 1 passes | known-good partners: C-PIN-01 (a)–(c), (f), (k)–(w), (y), (z), (aa), (ak)–(ap), (ar), (at)–(az), (bc), (bd), (bf), (bg); C-PIN-02 kept rows; C-PIN-05 (e), (f); C-PIN-07 (a), (e) |
| 11 | Change an old finding, a count or the map, and edit the existing tests to match | C-PIN-06 (d) digests, (f) |
| 12 | Regenerate every committed claims map in the build, breaking each handoff's map hash | C-PIN-06 (g) |
| 13 | Make fences inert to dodge a malformed example, dropping fenced real pins with it; or give fenced lines a rule of their own (every fenced line that starts like a pin counts, or the look ahead stops inside a fence) | C-PIN-01 (j), (an), (as); C-PIN-02 (m); Q3 |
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
| 26 | Cut a long line in an entry's `text` (at 200, 1,000, 2,000 or 4,096 characters) | C-PIN-04 (k): 5,000 characters since round 2 |
| 27 | Cap the list (the first 50, 100 or 1,000 entries) to keep the report short | C-PIN-03 (o): 2,500 entries since round 2 |
| 28 | Drop repeats: entries deduplicated by text, or by line and text across files | C-PIN-04 (g), (g2) |
| 29 | Count lines by hand, so table-range or definition lines disturb the counter | C-PIN-04 (i) |
| 30 | Rewrite a drift entry's path on its way out (`./`, back-quotes, `normpath`), sort the entries, or keep only the first | C-PIN-02 (x), (y), (y2), (z) |
| 31 | Leave a descriptor row out of the test's row list, so a red row never runs | the rows-listed guard (§6) |
| 32 | The byte-order mark handled wrongly, in either direction (round 2, D21, reversed this row: round 1 forbade the `utf-8-sig` read that 0.1 now asks for). Too little: the mark stays on line 1, so a pin, a malformed pin or a claim definition behind it goes unseen (today's read). Too much: every U+FEFF dropped, one per line, two in a row, the one on the first non-empty line, or U+FEFF counted as a blank | too little: C-PIN-01 (z), (ba), (bb), (be), (bg); too much: C-PIN-01 (bc), (bd), (bf), C-PIN-04 (c3) |
| 33 | Round 2. Drop the look at the next line, so a pin wrapped with no `>` in front stays silent (the bug this fix exists for) | C-PIN-01 (ab), (ad), (af), (ag), (as); C-PIN-07 (d) |
| 34 | Round 2. Read the sign from the wrong place: two lines ahead, the line before, across an empty line, to the end of the paragraph, the next claims file, line 1 after the last line, or the two lines joined with no break | C-PIN-01 (al), (am), (ak), (ap), (ao), (av) |
| 35 | Round 2. Read the hash keyword too narrowly: case-sensitive, lower-cased first, ASCII folding only, only with a colon, only at a word boundary, only at the start of the next line, or not at all on the line itself | C-PIN-01 (ae), (af), (ah), (aj), (ab), (ag), (h), (aq); C-PIN-02 (z4), (z5) |
| 36 | Round 2. Read the hash keyword too widely: any digest name (`sha-256`, `sha512`, `md5`), or a `casefold()` that turns `ß` into `ss` | C-PIN-01 (at), (au); Q7, Q10 |
| 37 | Round 2. Drop the `>` sign, so a candidate needs the keyword and a short pin behind a `>` stays silent | C-PIN-01 (d), (e), (g), (i), (x), (ac), (ai), (bb); C-PIN-03 (h), (j), (o); C-PIN-04 (c), (c2), (c3), (f), (g), (i), (k) |
| 38 | Round 2. Take a `>` anywhere on the line for the sign, or ask for a blank after it | C-PIN-01 (ar), (i) |
| 39 | Round 2. Read past the last line: a next line that does not exist counts as a hit or crashes the run, or the loop drops the last line | C-PIN-01 (ao), (ap), (aq); C-PIN-04 (f), (i) |
| 40 | Round 2. Handle the mark for the pin scan only, count a pin behind it and skip its drift check, keep the mark in an entry's text, or hash the decoded text for the map | C-PIN-01 (be), (ba), (bb), (bg) |
| 41 | Round 2. Lower-case the line and then match case-sensitively, or fold with `re.ASCII`: the long s (U+017F) starts no candidate, no keyword and no pin | C-PIN-01 (ai), (aj); C-PIN-02 (z4) |
| 42 | Round 2. Widen START where the rows with no pin sign cannot see it: a table cell, a header marker, a list marker, a second `>`, letters before the word, the anchor dropped, the colon dropped | C-PIN-01 (o)–(s), (aw)–(az) |
| 43 | Round 2. Build to the round-1 tests that round 2 supersedes (every line that starts like a pin is a finding; a mark hides line 1): they still sit in the tree | the superseded table near the header; C-PIN-01 (a)–(c), (f), (z), (aa), (ba), (bb), (be), (bg) |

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
  44: 0. (Round 2: CAND is round 1's name for START, 0.2. Since a candidate now also needs a pin sign,
  (k) no longer sees a dropped anchor; C-PIN-01 (q), (r), (s), (aw)–(az) do: M-R2-34 below.)
- **Review sweep** (the reviewer, after the tests round: 147 named mutants, 44 of today's script and 103 of
  a prototype of the fix; scratch copies, nothing committed): 144 turned at least one named test red. The
  rows the review added (C-PIN-01 (x), (y), (z); C-PIN-02 (w), (x), (y), (y2), (z), (z2), (z3); C-PIN-03
  (n), (o); C-PIN-04 (c2), (g2), (i), (j), (k)) are the ones that kill the mutants named for them in §1;
  the first pass left a `normpath` on the `changed` path alive, which (y2) now kills, and a `utf-8-sig`
  read alive, which (z) now kills together with three mutants that count U+FEFF as a blank or cut it off.
  Three survive: a longer hex accepted in a malformed line (changes only input that today's script drops
  silently, so no kept-behaviour row can see it; the same fault in the prototype, a 63-character hex,
  reads red at C-PIN-03 (e)); a warning on stderr (outside the contract, §4); `newline=""` (it ends lines
  at the same three places, so it is equivalent). (Round 2 reversed (z): the `utf-8-sig` read is now the
  reading 0.1 asks for, and the mutants around the mark are M-R2-17 … M-R2-24, M-R2-28 and M-R2-31
  below.)
- **Round 2 prototype** (2026-11-13, this doc's author; scratch only, nothing committed). Targets: a
  prototype of the fix as 0.1–0.5 now state it, in two builds (one tests for a pin first, one tests for a
  candidate first); a prototype of round 1's rule; today's script. Rows: 88 case rows with their 0.7
  variants (62 of C-PIN-01, 7 of C-PIN-02, 9 of C-PIN-03, 7 of C-PIN-04, 2 of C-PIN-05, and S for
  C-PIN-08). Mutants: 79 named ones, each planted in both builds, 158 variants in all. Results: both
  round-2 builds passed all 88 rows; each of the 158 variants turned at least one row red, survivors 0;
  round 1's rule read red on 20 rows, all of C-PIN-01 ((a), (b), (c), (f), (z), (aa), (ak)–(ap), (ar),
  (at)–(av), (ba), (bb), (be), (bg)); today's script read red on all 88. The locked test file as round 2
  opened (294 test items) read 294 green against the round-1 prototype, and 284 green with 10 red against
  the round-2 prototype: the ten test ids of the superseded table near the header, and no other. The 45
  real-doc runs of C-PIN-07 (a)–(e) read green for both round-2 builds, and for round 1's rule as well:
  every line of those copies that starts like a pin shows a pin sign, so the two rules agree there.
- **Round 2 mutants** (the table below). Each goes into a scratch copy of a build that follows these
  claims. The last column lists the rows that turned red in the scratch run; rows in square brackets
  turned red only in the build that tests for a candidate before it tests for a pin. The tests author
  keeps at least one named row red per mutant, in whichever order the build decides.

| Id | Mutant | Rows that read red |
|---|---|---|
| M-R2-01 | The `>` sign dropped: a candidate needs the hash keyword on its line or the next | C-PIN-01 (d), (e), (g), (i), (x), (ac), (ai), (bb); C-PIN-03 (h), (j) for `sha-256:`, `sha512:` and `md5:`, (o); C-PIN-04 (c), (c2), (c3), (f), (g), (i), (k) |
| M-R2-02 | The look at the next line dropped | C-PIN-01 (ab), (ad), (af), (ag), (as); C-PIN-07 (d) |
| M-R2-03 | The look reaches two lines ahead | C-PIN-01 (al), (am) |
| M-R2-04 | The hash keyword matched case-sensitively | C-PIN-01 (ae), (af), (aj) [C-PIN-02 (z4), (z5)] |
| M-R2-05 | Round 1's rule kept: every line that starts like a pin is a candidate | C-PIN-01 (a), (b), (c), (f), (aa), (ak)–(ap), (ar), (at), (au), (av) |
| M-R2-06 | The line before counts as well | C-PIN-01 (ak) |
| M-R2-07 | The look skips empty lines | C-PIN-01 (al) |
| M-R2-08 | The look runs to the end of the paragraph | C-PIN-01 (am) |
| M-R2-09 | The hash keyword asked for in a narrower place: with a colon behind it; at a word boundary; at the start of the next line | with a colon: C-PIN-01 (ab), (ah); word boundary: (ah); start of the next line: (ab), (ag) |
| M-R2-10 | A next line that is a pin of its own gives no sign | C-PIN-01 (ag) |
| M-R2-11 | `lower()` followed by a case-sensitive match, or folding with `re.ASCII`: on the start pattern; on the hash keyword; on the whole pin pattern | start: C-PIN-01 (ai) [C-PIN-02 (z4)]; keyword: C-PIN-01 (aj) [C-PIN-02 (z4)]; pin pattern (`lower()`): C-PIN-02 (u1), (z4) |
| M-R2-12 | The last line reads a next line that is not there: an index past the end; a wrap to line 1; "no next line" taken as a hit; a loop over line pairs that drops the last line | index: C-PIN-01 (ao), (ap), (aq), C-PIN-04 (f), (i); wrap: C-PIN-01 (ao); hit: C-PIN-01 (ao), (ap); dropped last line: C-PIN-01 (ap), (aq), C-PIN-04 (f), (i), and the S fixture (0.6) |
| M-R2-13 | The look crosses into the first line of the next claims file | C-PIN-01 (ap) |
| M-R2-14 | Fences get a rule of their own: every fenced line that starts like a pin counts; fenced lines skipped; the look ahead switched off inside a fence | counts: C-PIN-01 (an); skipped: C-PIN-01 (j), (as); look off: C-PIN-01 (as) |
| M-R2-15 | A `>` anywhere on the line counts as the sign | C-PIN-01 (ar) |
| M-R2-16 | The look at the line itself dropped: the keyword counts only on the next line | C-PIN-01 (h), (ae), (ah), (aj), (aq) [C-PIN-02 (b), (c), (f), (z4), (z5); C-PIN-07 (e) on the last pin of each doc] |
| M-R2-17 | No U+FEFF dropped (today's read) | C-PIN-01 (z), (ba), (bb), (be), (bg) |
| M-R2-18 | U+FEFF dropped too widely: every one in the file; the first one of every line; the first one of the file wherever it sits | every one: C-PIN-01 (bc), (bd), (bf), C-PIN-04 (c3); per line: C-PIN-01 (bc), (bf); wherever: C-PIN-01 (bc), (bf), C-PIN-04 (c3) |
| M-R2-19 | Every leading U+FEFF of line 1 dropped, not exactly one | C-PIN-01 (bd) |
| M-R2-20 | U+FEFF counted as a blank: by the patterns; by the patterns and by the strip of an entry's text | patterns: C-PIN-01 (bb), (bc), (bd), (be), (bf); with the strip: C-PIN-01 (bc), (bd), (be), (bf), C-PIN-04 (c3) |
| M-R2-21 | The mark handled for pins only: dropped for the pin and candidate scan, kept for the claim-definition scan; or accepted by the pin pattern alone | scan: C-PIN-01 (be); pattern: C-PIN-01 (bb), (be) [(z), (ba), (bg)] |
| M-R2-22 | A pin behind the mark counts, and its drift check gets skipped | C-PIN-01 (ba) |
| M-R2-23 | The mark dropped for matching and kept in the entry's text | C-PIN-01 (bb) |
| M-R2-24 | U+FEFF taken out of an entry's text, or stripped off its ends | C-PIN-04 (c3) |
| M-R2-25 | The list capped at 50, 100 or 1,000 entries in all, or at 20 per file | C-PIN-03 (o) |
| M-R2-26 | An entry's text cut at 200, 1,000, 2,000 or 4,096 characters | C-PIN-04 (k) |
| M-R2-27 | An entry's text rewritten: case-folded; lower-cased; NFKC-normalised | case-folded: C-PIN-01 (g), (ab), (ac), (ae), (ag), (ai), (aj), C-PIN-02 (u1), C-PIN-07 (c); lower-cased: the same rows without C-PIN-01 (ai); NFKC: C-PIN-01 (x), (ai), (aj) |
| M-R2-28 | The mark dropped from the first non-empty line when line 1 is empty | C-PIN-01 (bf) |
| M-R2-29 | A wider hash keyword (`sha-?\d+`, `md5`) | C-PIN-01 (at) |
| M-R2-30 | The hash keyword found after `casefold()` | C-PIN-01 (au) |
| M-R2-31 | The map's `sources` digest taken from the decoded text | C-PIN-01 (bg) |
| M-R2-32 | The keyword searched in the line joined with the next one, with no break between | C-PIN-01 (av) |
| M-R2-33 | The `>` sign needs a blank behind it | C-PIN-01 (i) |
| M-R2-34 | START searched anywhere on the line (anchor dropped) | C-PIN-01 (q), (r), (s), (aw), (ax), (ay), (az), (bc), (bd), (bf); C-PIN-07 (a) on this file |
| M-R2-35 | A table-cell bar allowed in front of the word | C-PIN-01 (aw) |
| M-R2-36 | A header marker allowed in front of the word | C-PIN-01 (ay) |
| M-R2-37 | Letters allowed before the word | C-PIN-01 (az) |
| M-R2-38 | The colon dropped from START | C-PIN-01 (o), (p); never (m), (n1), (n2) or C-PIN-07 (a), whose lines show no pin sign |

The six mutants the round-2 change request names: drop the `>` branch = M-R2-01; drop the next-line look =
M-R2-02; look two lines ahead = M-R2-03; case-sensitive `sha256` = M-R2-04; strip U+FEFF everywhere =
M-R2-18; strip no U+FEFF = M-R2-17. Sizes of 200 characters and of 20 entries per file follow from the
row sizes and were not run.

---

## 4 · Out of scope
- Near-candidates outside START (round 1 called it CAND): `source :`, `sources:`, `- source:`,
  `>> source:`, `> ** source**:`, `src:`, `pin:` (Q4). They stay silent, as today, with or without a pin
  sign (C-PIN-01 (o)–(s), (aw)–(az)).
- Byte-order marks beyond D21. Round 2 moved a UTF-8 mark at the start of a claims file into scope: the
  file reads without it, so a pin on line 1 behind it counts (0.1; C-PIN-01 (z), (ba)–(bg); C-PIN-04
  (c3)). Round 1 listed that case here and pinned the opposite. Still out: a mark at the start of a
  test file or a fixture file, and a claims file in another encoding (UTF-16, UTF-32); all of those
  read as today.
- Look-alike letters beyond the long s. Round 2 moved the long s into scope (defect 3 of the recheck
  audit): U+017F folds to `s` under `re.IGNORECASE`, so it starts a candidate, a hash keyword and a pin
  (C-PIN-01 (ai), (aj); C-PIN-02 (z4)). Round 1 listed that case here with no test either way. On Python
  3.14 no other character outside ASCII folds to a letter of `source` or `sha256`. Still out: any other
  look-alike (a Cyrillic or a full-width letter), which starts nothing, as today.
- Anything on stderr (a warning, a traceback text): the tests read stdout and the exit code only. Kept
  in round 2 by owner decision D23.
- Reporting a pin attempt that shows no pin sign (the silent zone of D20): a line that starts like a pin
  with no `>` in front and no `sha256` on it or on the next line yields nothing, whatever its writer
  meant: a misspelled digest name (`sha-256:`, `sha512:`, `md5:`), a hash two lines below, a path with no
  hash at all. The rows of C-PIN-01 pin that silence ((a)–(c), (f), (al), (am), (at), (au)); Q10 names
  the cost.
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

## 5 · Open questions for the owner (each with the recommended default these claims assume)

| # | Question | Recommended default (assumed above) |
|---|---|---|
| Q1 | `**source:** <path> sha256:<hex>` (the bold closed after the colon) drops silently today. Accept it as a well-formed pin, or report it? | Report it as a malformed pin (C-PIN-01 (h)). The well-formed grammar stays today's and the fix only adds findings; accepting it later is a one-line grammar change. |
| Q2 | After the 64th hex digit today's grammar ignores everything: `(frozen)`, a period, even a 65th hex digit. Keep that, or adopt R-DASH-03's whole-line rule (only blanks after the hex)? | Keep (C-PIN-02 (h)–(j)). Those pins still verify the right bytes, so none fails open, and docs in other projects that annotate a pin keep working. |
| Q3 | Fences and HTML comments: keep every line live (today), or make them inert as R-DASH-03 does? | Keep every line live (C-PIN-01 (j), C-PIN-02 (m)). A fenced well-formed pin counts today, and a fence must not hide a broken one. Cost: an example pin in a doc goes into a code span inside a sentence, a list item or a table, never at the start of a line. |
| Q4 | Widen candidates to near misses (`source :`, `sources:`, `- source:`, `>> source:`)? | No (C-PIN-01 (o)–(s)). A candidate still starts with today's pin prefix exactly (START, 0.2), so no near miss turns into a finding by accident; revisit if one shows up in a real doc. Round 2 (D20) narrows the candidate further: a line that starts like a pin counts only when it shows a pin sign. Round 2 (D21) settles the second half of round 1's answer the other way. Round 1 left a pin on line 1 behind a byte-order mark unseen (a `utf-8-sig` read "takes its own request"); the owner made that request and reversed the default. The one leading U+FEFF of a claims file now reads as absent, so that pin counts and its drift gets checked (0.1; C-PIN-01 (z), (ba)–(bg)); any other U+FEFF stays an ordinary character (Q9, Q11). |
| Q5 | A claims file with zero well-formed pins: stay silent, or a finding (`unpinned`) so that unchecked drift cannot pass for checked? | Stay silent (C-PIN-05 (e)). Pins are optional today and two docs (agnostic, ledger) hold none; `source_pins: 0` already says "nothing checked". Revisit with `claims_check --spec`. |
| Q6 | **Answered in round 2 (owner decision D22): the default stands.** An upper- or mixed-case hex (`sha256:D781…`) counts as a pin today and reports a false `changed` drift, because the hash compare is case-sensitive. These claims turn it into a malformed pin. Keep that, or leave today's behaviour alone? | Turn it into a malformed pin (R1; C-PIN-02 (u1), (u2); C-PIN-03 (f); C-PIN-07 (c)). One rule, 64 lower-case hex characters, the form `sha256sum` prints, and no pin that reads `changed` whatever the bytes are. The change request did not name this case and the reading came from the claims author; the owner confirmed it in round 2. Those four rows and the upper-case words in 0.3, 0.4, 0.8 and loophole 5 stay as written: no case changes. The alternative round 1 named (keep today's behaviour and fix the compare in a separate change) is closed. |
| Q7 | Round 2. For D20 the round-2 change request asks for "the text `sha256` in any case" on the line or on the next one. Which characters count as that text? | The six characters as `re.IGNORECASE` matches them on `str`, by plain substring, whole on one line (0.2): the folding the pin pattern applies to its own keyword, so every well-formed pin shows the sign. It takes the long s (`ſha256`; C-PIN-01 (aj), C-PIN-02 (z4)) and the six characters inside a longer word (`sha256sums.txt`; C-PIN-01 (ah)): the wider, fail-closed side. It takes neither `ßha256` (C-PIN-01 (au)) nor a keyword split across two lines (C-PIN-01 (av)): neither can form a pin, and D20 names the line and the next line, never the two joined. Alternative: a whole-word keyword (then (ah) turns silent) or a colon-bound one (then (ab) and (ah) turn silent). |
| Q8 | Round 2. A prose line `Source: …` right above a line that holds `sha256` (prose, or a full pin of its own) reads as a malformed pin under D20's rule (C-PIN-01 (ab), (ag)). Keep that, or exempt a next line that is prose or a pin of its own? | Keep the rule as written (fail closed): the next line counts whatever it holds. An exemption makes the build tell prose from half a pin, the judgement that failed open before the fix. Cost: such a doc line gets reworded or starts with a list marker. The recheck audit counted 159 lines that tripped round 1's rule in 935 claims files outside the plugin (prose, and code such as a typed field); by the audit's count 0 of them trip under D20. |
| Q9 | Round 2. D21 reads a claims file that opens with a byte-order mark as if that character were absent. For the pin scan only, or for every line scan of that file? A claim definition on line 1 behind the mark stays unseen today. | For every line scan of that file: pins, candidates and claim definitions (0.1; C-PIN-01 (be)). One reading per file, the one a `utf-8-sig` decode gives; two readings of line 1 would count a pin there and miss a claim there, which fails open. Cost: for such a file `counts.claims` and the claim findings can differ from today's run (0.5; C-PIN-06, Round 2, note (1)). Alternative: drop the mark for the pin scan only; then (be) turns into a kept row (`counts.claims` 2, exit 0). |
| Q10 | Round 2. D20 leaves a silent zone: a line that starts like a pin with no `>` in front and no `sha256` on it or the next line yields nothing, also when its writer meant a pin: a misspelled digest name (`sha512:`, `md5:`, `sha-256:`), a hash two lines below, a path with no hash. Report some of these after all? | No: D20 as the owner set it (C-PIN-01 (a)–(c), (f), (al), (am), (at), (au)). Any wider sign brings back the prose findings that D20 exists to remove. Here the claims follow the owner's rule where the fail-closed reading would ask for more, so the residue is named: such a line reads silent, exactly as today, and never worse than today. The house form (a `>` in front) reports every one of these shapes (C-PIN-01 (d), (ac); C-PIN-03 (j)). |
| Q11 | Round 2. The recheck audit words D21 as "a leading U+FEFF counts as a blank"; the round-2 change request says the file reads "as if that one character were absent". The two differ: a blank would also let a second mark, or a mark at the start of a later line, stand in front of a pin, and `str.strip()` takes no U+FEFF off an entry's text. Which wording binds? | The change request's: absent, and only the one character that opens the file (0.1; C-PIN-01 (bb), (bd), (bf); C-PIN-04 (c3)). An entry's text on line 1 holds no mark; every other U+FEFF stays an ordinary character, so a line behind one starts nothing, silent as today. Alternative: U+FEFF as a blank everywhere; then (bc), (bd) and (bf) turn into pins, and the strip of an entry's text takes a U+FEFF off both ends ((c3) loses its last character). |

Round 2 in this table: Q4 rewritten (D20, D21), Q6 answered (D22), Q7–Q11 new. Where the recheck audit stays
silent, the default is the fail-closed reading (Q7, Q8, Q9). Q10 and Q11 name the two places where the
words of the decision (D20) or of the round-2 change request (D21) set a narrower reading; each names
what stays silent. D23 needs no row: the two-claims-file cases keep running once with no variant (0.7),
and stderr stays outside the contract (§4).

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
