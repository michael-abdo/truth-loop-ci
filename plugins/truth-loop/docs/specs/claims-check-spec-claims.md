# Claims-check `--spec` — claims (truth-loop v2, build step 3)

> source: ../../skills/truth-telling/references/TRUTH-TELLING-DESIGN.md sha256:7b77eef2d8a768f636027a2ac8467ae8ec55a081001638f1c82b9470f78b5196
> source: ../../skills/pipeline/scripts/spec_check.py sha256:a090a9d871b6931b0507bc7a79f6237f38d851fdfcd093dd0e20efaa3f5dd827

Written against the doctrine pinned above (★ The Loop; §2.2 evidence classes; §2.7 T1, T2, T3, T10, T11,
T12, T13, T14, T15; R1, R2, R5, R6, R7, R9, R10, R13, R14, R16, R17, R18; §4) and against `spec_check.py`, pinned above
because its requirement-id rule is the definition these claims restate (0.1, 0.2). The change request is
the pipeline's build step 3 and the M1 gap it closes, quoted here so the words stay frozen:
- PIPELINE.md, build order, step 3: "`claims_check --spec`: every requirement ↔ ≥1 claim".
- PIPELINE.md, stage table, the Agents · Claim row: output "claims file, hash-pinned to the spec"; gate
  "M1: every requirement ↔ ≥1 claim"; checker "`claims_check --spec` (extend)".
- CONFORMANCE.md, BOX-05 (Agents · Claim, partial): "There is no spec flag and no check that every
  requirement has at least one claim, so the M1 gate for this box has no checker".
- CONFORMANCE.md, INV-M1 (partial): "Requirement-to-claim check (claims_check --spec) and the shipped-commit
  link have no checker".

**Reference build ("today").** The code under change is `skills/truth-telling/scripts/claims_check.py` at
base commit `ffaee21` of `truth-loop/v2`: 280 lines, sha256
`e88966c270caf260d0ac209aa39ab93d56d390fa99a916a0be36ed66346ffc77`, carrying the round-2 pin rule of
`claims-check-claims.md`. Every "today" below means that file. It is named here and not pinned: the build
rewrites it, so a pin would turn this doc's own map red the moment the build lands (R5, R14). `spec_check.py`
(418 lines) is pinned: the build never touches it, and any change to it must send these claims back for a
look (C-CKS-03). PIPELINE.md (sha256 `a474108d5c3a34456bc4b98e302d9e787d9e466edaa39554ca651dd849811d46` at
t_fix) and CONFORMANCE.md (`883653daa77b52cc46028a8f500a9be62d6a922e21d16912ccd61e9a05d0013c`) are named and
not pinned: other sessions edit both in place, so a pin would read drift for edits that never touch build
step 3; the rows these claims rest on are quoted above. The two real claims docs and their specs (C-CKS-12)
are read at test time, never pinned: that claim is about the docs as they stand on every run.

**Scope:** the new `--spec` flag of `claims_check.py`, the report and map it adds to, and everything the
script does when the flag is absent. **Tests:** two new files. `skills/truth-telling/scripts/test_claims_check_spec.py`
holds every claim's tests except C-CKS-03 and reuses the `repo` fixture and helpers of `test_claims_check.py`
by import (never by copy), as `test_claims_check_r2.py` does. `skills/pipeline/scripts/test_claims_check_spec_parity.py`
holds C-CKS-03: it needs both scripts, and the pipeline skill depends on the truth-telling skill, never the
reverse (PIPELINE.md step 8: `truth-telling` keeps working alone). **Known-bad fixtures:**
`fixtures/known-bad/C-CKS-NN.json` (§6). **Claim ↔ test map:** `docs/specs/claims-check-spec-claims-map.json`,
written by the workflow (§6), never by hand.

**The gap, observed today** (2026-11-13, reference build, scratch fixtures, 0.9 and 0.11). Fixture B holds a
spec of three requirements, a claim whose `Covers:` line names an id the spec does not define and a near
miss, a claim whose `Covers:` line names no id, a claim with no `Covers:` line, and no pin to the spec. Today
it reads exit 0, `ok` true, every finding empty: nothing checks the requirement-to-claim edge in either
direction. Every run with `--spec` exits 2 with an empty stdout today (argparse: `unrecognized arguments`),
so every test of a `--spec` behaviour reads red today.

---

## 0 · Shared definitions (every claim uses these words with exactly these meanings)

### 0.1 Reading the spec (spec_check.py's reading, restated)
Let V be the `--spec` value exactly as given (0.8 says how it resolves). In this order:
1. `os.stat(V)`, following symlinks. `FileNotFoundError`, `NotADirectoryError` or `ValueError` → refusal
   `spec_missing: V`. Any other `OSError` → `spec_unreadable: V (<exception class name>)`. A path that is not
   a regular file (`stat.S_ISREG` false: a folder, a FIFO, a device) → `spec_missing: V (not a regular file)`.
   The regular-file test runs before any open, so a FIFO never blocks.
2. Read every byte (`open(V, "rb")`); an `OSError` → `spec_unreadable: V (<exception class name>)`.
3. A NUL byte among the first 8192 bytes (`b"\0" in data[:8192]`) → `spec_binary: V`. A NUL at offset 8192
   or later is text.
4. Decode as UTF-8 with replacement (`errors="replace"`): an undecodable sequence becomes U+FFFD.
5. **Lines** = the decoded text split at `\n` only (`text.split("\n")`), then one trailing `\r` dropped from
   each line. Nothing else ends a line: a lone `\r`, U+2028, U+2029, NEL (U+0085), a form feed, a vertical tab
   and U+001C to U+001E stay inside their line. U+FEFF is an ordinary character everywhere in the spec, the
   very first character included (the claims file reads differently, 0.3).
6. **Inert lines:** walk the lines in order with a flag `fenced`, false at the start. A line whose
   `str.lstrip()` starts with three back-quotes or with `~~~` flips the flag and is itself inert; any other
   line is inert exactly when the flag is true. Nothing else is inert: HTML comments, block quotes, indented
   code and tables are live.

The refusal texts above are the `error` texts spec_check.py prints for the same V from the same working
directory, byte for byte (spec_check.py `read_input` and `run`; C-CKS-03, C-CKS-04).

### 0.2 Requirement id (spec_check.py's rule, restated)
On each live line of the spec, in order:
- `HEADER_RX = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")` matches: one to six `#` from the first character on, at
  least one blank, then text holding a non-blank character. A **blank** is a character that Python's `re`
  `\s` matches on `str`: on Python 3.14 the 29 characters U+0009 to U+000D, U+001C to U+0020, U+0085,
  U+00A0, U+1680, U+2000 to U+200A, U+2028, U+2029, U+202F, U+205F and U+3000. U+200B and U+FEFF are no
  blanks.
- T = group 2 with every leading `*`, `_` and back-quote removed (`.lstrip("*_`")`).
- `STRICT_R = re.compile(r"^R-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])")` matches T at its start. The match is a
  requirement id: `R-`, an area of ASCII capitals and digits, `-`, two or more ASCII digits, and then no
  ASCII letter, digit, `_` or `-` (a `.`, `:`, `*`, back-quote, `/`, `·`, a blank, U+FFFD or the end of T may
  follow).

spec_check.py classifies a header as a requirement before it tries its near-miss, Non-goals,
Open-questions and embedded-id tests, so those tests change nothing here. The spec's **requirement ids** Q =
these matches in order of first appearance, each once: a later header with the same id adds nothing. Q equals
the `requirement_ids` list spec_check.py prints for the same file when it exits 0 or 1. An empty Q → refusal
`zero_requirements: no requirement id is defined by a header in V`.

**Table 0.2 (`SPEC_ROWS`).** Each row is a byte-exact spec and what spec_check.py (pinned above) answered for
it at t_fix: a list is its `requirement_ids`; a token is the start of its `error` (exit 2). The literals
round-trip to the bytes that were run; every character outside ASCII except `·` is escaped.

```python
SPEC_ROWS = {  # row: (what it probes, spec bytes, expected requirement ids, or the refusal token)
    'a': ('baseline',
           '# spec\n## R-ACME-01 · one\n## R-ACME-02 · two\n'.encode(),
           ['R-ACME-01', 'R-ACME-02']),
    'b': ('spec order, not sorted',
           '## R-ACME-02 · two\n## R-ACME-01 · one\n'.encode(),
           ['R-ACME-02', 'R-ACME-01']),
    'c': ('a second definition counts once, first place',
           '## R-ACME-01 · a\n## R-ACME-02 · b\n### R-ACME-01 · again\n'.encode(),
           ['R-ACME-01', 'R-ACME-02']),
    'd': ('levels 1 and 6 count, 7 hashes do not',
           '# R-ACME-01 a\n###### R-ACME-06 f\n####### R-ACME-07 g\n'.encode(),
           ['R-ACME-01', 'R-ACME-06']),
    'e': ('a blank must follow the hashes',
           '#R-ACME-01 a\n##R-ACME-03 c\n## R-ACME-02 b\n'.encode(),
           ['R-ACME-02']),
    'f': ('nothing may stand before the hashes',
           ' ## R-ACME-01 a\n\t## R-ACME-03 c\n﻿## R-ACME-04 d\n## R-ACME-02 b\n'.encode(),
           ['R-ACME-02']),
    'g': ('any \\s blank after the hashes; U+200B is none',
           '##\tR-ACME-01 a\n##\xa0R-ACME-02 b\n## R-ACME-03 c\n##\x1cR-ACME-04 d\n##​R-ACME-05 e\n##　R-ACME-06 f\n'.encode(),
           ['R-ACME-01', 'R-ACME-02', 'R-ACME-03', 'R-ACME-04', 'R-ACME-06']),
    'h': ('what may follow the id',
           '## R-ACME-01\n## R-ACME-02.\n## R-ACME-03: c\n## R-ACME-04·d\n## R-ACME-05 ##\n## R-ACME-06   \n## R-ACME-07/08\n'.encode(),
           ['R-ACME-01', 'R-ACME-02', 'R-ACME-03', 'R-ACME-04', 'R-ACME-05', 'R-ACME-06', 'R-ACME-07']),
    'i': ('leading * _ ` are stripped from the header text',
           '## **R-ACME-01** · a\n## `R-ACME-02` b\n## _R-ACME-03_ c\n## *_`R-ACME-04 d\n## ```R-ACME-05 e\n## __**R-ACME-06** f\n'.encode(),
           ['R-ACME-01', 'R-ACME-02', 'R-ACME-04', 'R-ACME-05', 'R-ACME-06']),
    'j': ('id shapes that are no id',
           '## R-ACME-1 a\n## R-ACME-01a b\n## R-ACME-01-b c\n## R-ACME-01_b d\n## R-acme-01 e\n## r-ACME-01 f\n## R-\xc4CME-01 g\n## R-ACME-٠١ h\n## R-ACME-０１ i\n## R--01 j\n## REQ-ACME-01 k\n## R-ACME-01R-ACME-02 l\n## R_ACME_01 m\n## ℜ-ACME-01 n\n## R-BASE-01 · base\n'.encode(),
           ['R-BASE-01']),
    'k': ('id shapes that are ids',
           '## R-ACME-001 a\n## R-1-01 b\n## R-A1B2-99 c\n## R-ACME-0123456789 d\n'.encode(),
           ['R-ACME-001', 'R-1-01', 'R-A1B2-99', 'R-ACME-0123456789']),
    'l': ('an id inside the header text, or after a section word, is no id',
           '## 1. R-ACME-01 a\n## Requirement R-ACME-02 b\n## Non-goals R-ACME-03\n## Open questions R-ACME-04\n## (R-ACME-05) e\n## R-BASE-01 · base\n'.encode(),
           ['R-BASE-01']),
    'm': ('lines that are no header',
           '> ## R-ACME-01 a\n- ## R-ACME-02 b\nR-ACME-03 c\n=====\n<h2>R-ACME-04</h2>\nR-ACME-05 named in prose\n    ## R-ACME-06 indented four\n## \n##\n## R-BASE-01 · base\n'.encode(),
           ['R-BASE-01']),
    'n': ('an HTML comment is no fence: its header counts',
           '<!--\n## R-ACME-01 · inside a comment\n-->\n## R-BASE-01 · base\n'.encode(),
           ['R-ACME-01', 'R-BASE-01']),
    'o': ('fenced headers do not count',
           '```\n## R-ACME-01 a\n```\n~~~\n## R-ACME-02 b\n~~~\n   ```python\n## R-ACME-03 c\n   ```\n````md\n## R-ACME-04 d\n````\n\t```\n## R-ACME-05 e\n\t```\n## R-BASE-01 · base\n'.encode(),
           ['R-BASE-01']),
    'p': ('a fence line toggles, whatever kind opened it',
           '```\n## R-ACME-01 a\n~~~\n## R-ACME-02 b\n'.encode(),
           ['R-ACME-02']),
    'q': ('an unclosed fence runs to the end',
           '## R-BASE-01 · base\n```\n## R-ACME-01 a\n## R-ACME-02 b\n'.encode(),
           ['R-BASE-01']),
    'r': ('text after a fence marker still toggles',
           '``` not closed by this text\n## R-ACME-01 a\n```\n## R-BASE-01 · base\n'.encode(),
           ['R-BASE-01']),
    's': ('a byte-order mark stays: line 1 behind it is no header',
           '﻿## R-ACME-01 a\n## R-BASE-01 · base\n'.encode(),
           ['R-BASE-01']),
    't': ('a byte-order mark on a line of its own',
           '﻿\n## R-ACME-01 a\n'.encode(),
           ['R-ACME-01']),
    'u': ('CRLF endings',
           '## R-ACME-01 a\r\n## R-ACME-02 b\r\n'.encode(),
           ['R-ACME-01', 'R-ACME-02']),
    'v': ('lone CR endings make one line',
           '## R-ACME-01 a\r## R-ACME-02 b\r'.encode(),
           ['R-ACME-01']),
    'w': ('only \\n ends a line: U+2028, NEL, form feed stay inside',
           '## R-ACME-01 a ## R-ACME-02 b\n## R-ACME-03 c\x85## R-ACME-04 d\n## R-ACME-05 e\x0c## R-ACME-06 f\n## R-ACME-07 g\n##\x0bR-ACME-08 h\n'.encode(),
           ['R-ACME-01', 'R-ACME-03', 'R-ACME-05', 'R-ACME-07', 'R-ACME-08']),
    'x': ('one trailing CR is dropped per line, a second stays',
           '## R-ACME-01 a\r\r\n##\rR-ACME-02 b\n'.encode(),
           ['R-ACME-01', 'R-ACME-02']),
    'y': ('undecodable bytes read as U+FFFD',
           b'## R-ACME-01 \xff\n## \xffR-ACME-02 b\n## R-ACME-03\xc3 c\n##\xc2\xa0R-ACME-04 d\n## R-ACME-05\xe2\x80 e\n',
           ['R-ACME-01', 'R-ACME-03', 'R-ACME-04', 'R-ACME-05']),
    'z': ('no final newline',
           '## R-ACME-01 a'.encode(),
           ['R-ACME-01']),
    'aa': ('a NUL past the first 8192 bytes is text',
           b"## R-ACME-01 a\n" + b"x" * 8176 + b"\n" + b"\x00\n## R-ACME-02 b\n",
           ['R-ACME-01', 'R-ACME-02']),
    'ab': ('header text that is only markup',
           '## **\n## `\n## ___\n## R-BASE-01 · base\n'.encode(),
           ['R-BASE-01']),
    'ba': ('binary: a NUL inside the first 8192 bytes',
           b"## R-ACME-01 a\n" + b"x" * 8176 + b"\x00\n",
           'spec_binary'),
    'bb': ('binary: UTF-16 with its mark',
           "## R-ACME-01 a\n".encode("utf-16"),
           'spec_binary'),
    'bc': ('binary: a NUL at byte 0',
           '\x00## R-ACME-01 a\n'.encode(),
           'spec_binary'),
    'bd': ('zero ids: empty file',
           ''.encode(),
           'zero_requirements'),
    'be': ('zero ids: prose and mentions only',
           '# spec\nThe spec names R-ACME-01 in prose.\n- R-ACME-02 in a list\n| R-ACME-03 | a table |\n'.encode(),
           'zero_requirements'),
    'bf': ('zero ids: only fenced and near-miss headers',
           '```\n## R-ACME-01 a\n```\n## R-ACME-1 b\n## r-acme-02 c\n## 1. R-ACME-03 d\n'.encode(),
           'zero_requirements'),
    'bg': ('zero ids: a byte-order mark hides the one header',
           '﻿## R-ACME-01 a\n'.encode(),
           'zero_requirements'),
    'bh': ('zero ids: lone CR ahead of the first header',
           'intro\r## R-ACME-01 a\r'.encode(),
           'zero_requirements'),
}
```

The filesystem refusals that complete the parity corpus (C-CKS-03, C-CKS-04), each run from a working
directory holding the named object, with spec_check.py's exact `error` at t_fix:

| `--spec` value names | spec_check.py `error` |
|---|---|
| nothing (`nope.md`) | `spec_missing: nope.md` |
| a folder (`adir`) | `spec_missing: adir (not a regular file)` |
| a FIFO (`afifo`) | `spec_missing: afifo (not a regular file)` |
| `/dev/null` | `spec_missing: /dev/null (not a regular file)` |
| a symlink to nothing (`dangling.md`) | `spec_missing: dangling.md` |
| a path through a regular file (`afile/x-spec.md`) | `spec_missing: afile/x-spec.md` |
| the empty string | `spec_missing: ` (one blank after the colon) |
| a symlink loop (`loop` → `loop`) | `spec_unreadable: loop (OSError)` |
| a file with mode 000 (`locked.md`), run as a user other than root | `spec_unreadable: locked.md (PermissionError)` |

### 0.3 Reading a claims file (today's reading, kept)
Claims files read exactly as today (claims-check-claims.md 0.1, round 2): UTF-8 with replacement; Python
text-mode universal newlines, so a line ends at `\n`, at `\r\n` or at a lone `\r` and nowhere else; the one
U+FEFF that opens a file reads as absent; line numbers start at 1 in each file. Every scan below reads those
lines without their line ending. One run thus reads its two kinds of document two ways on purpose: the spec as
spec_check.py reads it (0.1), the claims files as claims_check.py reads them today. A lone `\r` ends a line of
a claims file and never ends a line of the spec (row `v` of 0.2; C-CKS-05 row 05av). A **blank line** is a line
whose `str.strip()` is empty: only blanks of 0.2, or nothing. A line holding only U+FEFF is not blank.

### 0.4 Definition lines and claim sections
- **Definition line:** a line of a claims file that today's scan counts as a strong definition, or as a
  repeat of one, for the run's `--id-pattern`. It is neither a well-formed pin nor a pin candidate
  (claims-check-claims.md 0.2, 0.3), and today's
  `strong_re = re.compile(r"^\s*(?:#{1,6}\s+|\*\*|-\s+\*\*|\|\s*\*\*)\s*(" + id_re.pattern + r")\b(.*)$")`
  (claims_check.py line 78) matches it; its claim id is group 1. A table-row (weak) definition is no
  definition line: it defines a claim and opens no section.
- **Inert line of a claims file:** the fence rule of 0.1 step 6 applied to the lines of 0.3. Definition lines
  count whether inert or live, as today (the definition scan stays fence-blind); being inert matters only for
  header lines, Covers lines and Covers blocks below.
- **Header line of a claims file:** a live line that `HEADER_RX` (0.2) matches; its level is the number of `#`.
- **Level of a definition line:** the number of `#` when the line matches `^\s*(#{1,6})\s+` (the header branch
  of `strong_re`); 7 for the bold forms (`**`, `- **`, `| **`).
- **Section** of a definition line d of level L: the lines after d, up to and not including the first later
  line of the same file that is a definition line (inert or live) or a header line of level ≤ L; up to the end
  of the file when there is none. A section never reaches into another `--claims` file.
- A claim's sections = the sections of all its definition lines in every claims file. A claim has more than one
  only when it is defined twice, which today's `duplicate_ids` already reports; its sections then all count. A
  claim defined only by a table row has no section.

On P (0.9): C-V-01 (line 5, level 4) owns lines 6 to 9; C-V-02 (line 10, bold, level 7) owns lines 11 to 13.
A `##### notes` line inside C-V-01 stays inside its section; a `#### aside` or `### aside` line ends it; for
C-V-02 any header ends it, a `######` one included.

### 0.5 Covers lines, Covers blocks and tokens
- **Covers line:** a live line inside a section whose first seven characters are exactly `Covers:` (capital C,
  lower-case `overs`, the colon right after). Nothing may stand in front: no blank, quote mark, list marker,
  bold, back-quote or U+FEFF. Whatever follows the colon is free.
- **Covers block:** a Covers line plus each following line of the same section for as long as that line is
  live, not blank (0.3) and not a header line. The block ends at the first blank, inert or header line, or at
  the end of the section. A wrapped Covers line is thus one block (gate-phase-claims.md wraps 9 of its 32 over
  two to six lines), and a paragraph glued to a Covers line with no blank line between belongs to the block
  (Q1).
- **Token:** each match of
  `NEAR = re.compile(r"(?<![A-Za-z0-9_-])(?:[Rr][Ee][Qq]|[Rr])[-_][A-Za-z0-9_]+[-_][0-9][A-Za-z0-9_-]*")`
  on a line of a Covers block, left to right without overlap (`finditer`). A token is **strict** when it
  matches `R-[A-Z0-9]+-[0-9]{2,}` in full; the same spans are what spec_check.py's
  `EMBED_R = (?<![A-Za-z0-9_-])R-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])` finds there, and no token starts inside
  another. Any other token is a **near miss**: one digit (`R-V-1`), lower case (`r-v-01`), a letter, `-x` or
  `_x` after the digits (`R-V-01a`, `R-V-01-b`), underscores (`R_V_01`), `REQ-` (`REQ-V-01`), two ids glued
  (`R-V-01R-V-02`) — the shapes spec_check.py reports as `malformed_id` on a header.
- Every token of the block counts wherever it stands: after a note in parentheses, inside parentheses, in
  back-quotes or bold, next to `.`, `,`, `/` or `..`. Nothing is parsed: no parentheses, no ranges
  (`R-V-01..05` names R-V-01 only), no negation. A Covers block names exactly what its claim covers (house rule;
  §2 row 35).
- No token starts right after an ASCII letter, digit, `_` or `-` (`xR-V-01` holds none), and shapes NEAR does
  not take (`R-V01`, `RV-01`, `R-Vé-01`) count for nothing.
- A Covers line outside every section (above the first definition line, after a section's end, in a
  shared-definitions or loophole section) counts for nothing: no edge, no token, no finding (§4).

### 0.6 Edges and the four findings
Let Q = the spec's requirement ids (0.2) and C = the run's claims (today's `counts.claims` set: strong and
table-row definitions under the run's `--id-pattern`).
- **Edge (R, c):** R ∈ Q, c ∈ C, and R is a strict token of a Covers block in a section of c.
- `uncovered_requirements`: a JSON list of every R ∈ Q with no edge, sorted by Python's string order.
- `unknown_covers`: a JSON object with one key per token of a Covers block of a section of some c ∈ C that is
  not the R of an edge (a strict token outside Q, or a near miss), written as it stands; its value = the sorted
  list of those claims whose blocks hold it, each once. Keys in sorted order.
- `claims_without_covers`: a JSON object with one key per c ∈ C that has no edge; value `"no_covers_line"`
  when none of c's sections holds a Covers line (a table-row claim, or a claim whose only Covers lines are
  inert, mis-spelled or outside its sections), else `"no_spec_id"` (Covers lines that name nothing, or only
  near misses or ids outside Q). Keys in sorted order.
- `unpinned_spec`: a JSON list of the claims files that do not pin the spec (0.7), each written as
  `os.path.relpath(<its --claims value>, <os.path.abspath of --root>)` (the string of its `sources` entry), in
  `--claims` order.

Consequences a test can check without the rules: c ∉ `claims_without_covers` ⇔ c has ≥ 1 edge; R ∉
`uncovered_requirements` ⇔ R has ≥ 1 edge. No finding lists an id outside Q ∪ C except the tokens of
`unknown_covers`. A requirement defined twice in the spec counts once; a token named twice by one claim is one
edge, or one entry.

### 0.7 The spec pin
A claims file F **pins the spec** when one of F's well-formed pins (claims-check-claims.md 0.3: today's
`pin_re` with a lower-case hex; fence-blind; with or without a `>` in front) resolves by today's rule (an
absolute path as is; a relative one joined to `os.path.dirname(<F's --claims value>)`) to a regular file for
which `os.path.samefile(<resolved path>, V)` is true: the same device and inode after following symlinks. A
missing or non-regular resolved path never pins. The pin's hash plays no part here: a pin to the spec whose
hash no longer matches the spec's bytes still pins, and today's `source_drift` reports it as `changed`, so the
run reads red through drift (C-CKS-09 row 09h). A malformed pin never pins; today's `malformed_pins` reports it. A
byte-identical copy of the spec under another name, or a file of the same name in another folder, is another
file and never pins.

### 0.8 Command line and output contract
- `--spec V` (or `--spec=V`): optional, at most once. Given twice, or with no value → exit 2 and an empty
  stdout (an argparse refusal, as a missing `--claims` is today). V opens as given: a relative V against the
  working directory, as `--claims` values do, never against `--root` or a claims file's folder.
- Order of work: argument parsing; today's claims-file check (a missing claims file gives today's object,
  whatever the spec); the spec (0.1, 0.2); then everything else. A refused spec prints exactly
  `{"ok": false, "error": E, "exit": 2}` (three keys, one line, the form of today's claims refusal), with E the
  text spec_check.py prints in its `error` for V (0.1), and writes no map.
- Without `--spec`: every byte as today (C-CKS-01).
- With `--spec`, exit 0 or 1:
  - report top-level keys exactly `ok, exit, counts, fixtures_checked, findings, spec, map_hash`;
  - `counts`: today's six keys and values (no requirement count: those numbers live in `spec`);
  - `findings`: today's eight keys and values, plus exactly the four of 0.6: twelve keys;
  - `spec`: exactly `{"path": os.path.relpath(V, <abspath of --root>), "sha256": <64 lower-case hex of the bytes
    0.1 read>, "requirement_ids": <Q in spec order>, "covered_by": {R: <sorted claims c with an edge (R, c)>
    for every R in Q}}`. Every R of Q is a key, an uncovered one with `[]`; no other key;
  - `ok` true exactly when all twelve findings are empty; `exit` 0 when `ok`, else 1;
  - map: top-level keys exactly `header, id_pattern, sources, claims, tests, spec, report, hash`; `map.spec`
    equals `report.spec`; each `claims[c]` entry holds exactly `title, tests, known_bad, covers`, with `covers`
    = the sorted R of c's edges; `report` equals the stdout report, `map_hash` included; `hash` = today's
    recipe over everything but `hash` and `report.map_hash` (claims-check-claims.md C-PIN-06 (c)), so it
    covers `spec` and every `covers`;
  - `sources` keeps listing the claims files only.
- No ratio, percentage or coverage word anywhere: a reader counts `requirement_ids` and the empty lists.

### 0.9 Baseline fixtures
**G** and **S** = claims-check-claims.md 0.6, byte for byte: the `repo` fixture of `test_claims_check.py`
(G) and its `S_CLAIMS` and `S_FILES` on top of G (S). The new fixtures below are G with the files named
changed; `PIN` = sha256 of `<h1>rule 5</h1>` (claims-check-claims.md 0.6). Every text is UTF-8 with `\n`
endings unless a row says otherwise.

```python
P_SPEC = (                                                     # docs/x-spec.md of P
    "# x spec\n"                                               # 1
    "## R-V-01 · no email leaves the gate\n"                   # 2
    "Element: E-V-01.\n"                                       # 3
    "Pass/fail: the outbox holds 0 messages after a run.\n"    # 4
    "## R-V-02 · every vault read logs\n"                      # 5
    "Element: E-V-02.\n"                                       # 6
    "Pass/fail: one log row per vault read.\n"                 # 7
    "## Non-goals\n"                                           # 8
    "- the dashboard\n"                                        # 9
    "## Open questions\n"                                      # 10
    "- Q1: how long to keep logs? default: 30 days\n"          # 11
)
SPEC_PIN = "c42b10cad9bdb4bb30658d1c6708611ef31c290b2fa1798f69f7643e51aa95b9"   # sha256 of P_SPEC
P_CLAIMS = (                                                   # docs/x-claims.md of P
    "# claims\n"                                               # 1
    "> source: page.html sha256:" + PIN + "\n"                 # 2
    "> source: x-spec.md sha256:" + SPEC_PIN + "\n"            # 3  the spec pin
    "\n"                                                       # 4
    "#### C-V-01 · no email leaves the gate\n"                 # 5
    "Covers: R-V-01\n"                                         # 6
    "\n"                                                       # 7
    "body\n"                                                   # 8
    "\n"                                                       # 9
    "**C-V-02** every vault read logs\n"                       # 10
    "Covers: R-V-02 (the read log)\n"                          # 11
    "\n"                                                       # 12
    "see C-V-01 again (a mention, not a definition)\n"         # 13
)                                                              # sha256 f50ab4e9dcf754ecaa56f43fc3721040e0031e7098e800a2d3c2089fd793ec8e
B_SPEC = (                                                     # docs/x-spec.md of B and U
    "# x spec\n"
    "## R-V-01 · no email leaves the gate\n"
    "Element: E-V-01.\n"
    "Pass/fail: the outbox holds 0 messages after a run.\n"
    "## R-V-02 · every vault read logs\n"
    "Element: E-V-02.\n"
    "Pass/fail: one log row per vault read.\n"
    "## R-V-03 · nobody covers me\n"
    "Element: E-V-03.\n"
    "Pass/fail: a reader finds a claim for it.\n"
    "## Non-goals\n"
    "- the dashboard\n"
    "## Open questions\n"
    "- Q1: how long to keep logs? default: 30 days\n"
)                                                              # sha256 c83941dbdb376e97dbc5e47da0c1fb7c5816197f3d77eaa318cc43d29dc60f56
B_CLAIMS = (                                                   # docs/x-claims.md of B: no pin to the spec
    "# claims\n"                                               # 1
    "> source: page.html sha256:" + PIN + "\n"                 # 2
    "\n"                                                       # 3
    "#### C-V-01 · no email leaves the gate\n"                 # 4
    "Covers: R-V-01, R-V-09 (not in the spec), R-V-1\n"        # 5
    "\n"                                                       # 6
    "**C-V-02** every vault read logs\n"                       # 7
    "Covers: the read log, no id yet\n"                        # 8
    "\n"                                                       # 9
    "#### C-V-03 · nobody wrote my Covers line\n"              # 10
    "body\n"                                                   # 11
)                                                              # sha256 1a7dca2bcd79152e864c2d6be75a4784a0cb624c87c056f4e183c81ae197a586
B_EXTRA = {                                                    # B also adds these two files to G
    "tests/test_extra.py": 'def test_c_v_03():\n    """@claim C-V-03"""\n    assert True\n',
    "fixtures/known-bad/C-V-03.json": "{}",
}
Y_CLAIMS = (                                                   # docs/y-claims.md of T: no pin
    "Covers: R-V-01\n"                                         # 1  outside every section; a section run on from
                                                               #    x-claims.md would hand R-V-01 to C-V-02
    "#### C-V-04 · from the second file\n"                     # 2
    "Covers: R-V-01\n"                                         # 3
)                                                              # sha256 00cb03db05dc3c7994c0e9a12b44fe27d818103030b5dafd4a3f2258c62d86d8
T_EXTRA = {                                                    # T also adds these two files to P
    "tests/test_four.py": 'def test_c_v_04():\n    """@claim C-V-04"""\n    assert True\n',
    "fixtures/known-bad/C-V-04.json": "{}",
}
M_SPEC = "".join(f"## R-M-{k:02d} · m\n" for k in range(1, 13))   # docs/m-spec.md of MANY; sha256 fb057efc67ac94d3e02e1f8050106ac438a39e2238049ba27c2a425cf3e9e9d3
M_CLAIMS = ("> source: m-spec.md sha256:" + M_PIN + "\n\n" + "".join(  # docs/m-claims.md of MANY; M_PIN = sha256 of M_SPEC
    f"#### C-M-{k:02d} · m\nCovers: R-M-{(k * 5) % 12 + 1:02d}, R-M-{(k * 7) % 12 + 1:02d}, R-Z-{k:02d}\n\n" for k in range(1, 13)))
    # sha256 of M_CLAIMS: b0fbaceadeb5b3d89f6f4227430b57b25bb41e17e2620e5d56ba083470e0d516
M_TEST = 'def test_m():\n    """' + " ".join(f"@claim C-M-{k:02d}" for k in range(1, 13)) + '"""\n    assert True\n'  # tests/test_m.py
Z_CLAIMS = "#### C-V-01 · z\nCovers: R-ACME-01\n"             # docs/z-claims.md of Z
```

| Fixture | Files | Run (`R` = its root, all paths absolute) |
|---|---|---|
| **P** | G + `docs/x-spec.md` = P_SPEC, `docs/x-claims.md` = P_CLAIMS | today's form (`--root R --claims R/docs/x-claims.md --tests R/tests --fixtures R/fixtures/known-bad`) plus `--spec R/docs/x-spec.md` |
| **B** | G + B_SPEC, B_CLAIMS, B_EXTRA | the same |
| **U** | P with `docs/x-spec.md` = B_SPEC and line 3's hash = sha256 of B_SPEC (claims sha256 `46929be2c323fe48f9bb6099ac15a48c24695ae4721e30269dcfdf4a9ffac3dc`) | the same |
| **K** | P with line 6 = `Covers: R-V-01, R-V-09` (claims `70cf12b1601f059ac254bb1aaa698badb4ad7415f6b0a66243cae67507790447`) | the same |
| **W** | P with line 6 = `Covers: R-V-01, R-V-02` and line 11 = `Covers: the read log` (claims `cb509273eee3dfc5a4a50ed014da41e0211ae5cb0aed6fb53f235a22051898ab`) | the same |
| **N** | P with line 3 deleted (claims `76188db200f6a0fdf59624906f8013210ae02bbd41c24f46da6bdc6efafe7cb8`) | the same |
| **T** | P + `docs/y-claims.md` = Y_CLAIMS + T_EXTRA | the same with a second `--claims R/docs/y-claims.md` after the first |
| **MANY** | `docs/m-spec.md` = M_SPEC, `docs/m-claims.md` = M_CLAIMS, `tests/test_m.py` = M_TEST, nothing else | `--root R --claims R/docs/m-claims.md --tests R/tests --no-fixtures --spec R/docs/m-spec.md` |
| **Z** | `docs/z-claims.md` = Z_CLAIMS, an empty `tests/` folder, `docs/x-spec.md` = a row's bytes (0.2) | `--root R --claims R/docs/z-claims.md --tests R/tests --no-fixtures --spec R/docs/x-spec.md`; Z's claim has no test and Z pins nothing, so a run that reads ids always exits 1 |

What each one reads after the build (recorded at t_fix with a scratch prototype of these claims, §3;
"P-edges" = `{"R-V-01": ["C-V-01"], "R-V-02": ["C-V-02"]}`; every finding not named is empty, the eight old
ones included unless a row says otherwise):

| Fixture | exit | `spec.requirement_ids` | `spec.covered_by` | new findings | counts |
|---|---|---|---|---|---|
| P | 0 | `["R-V-01", "R-V-02"]` | P-edges | none | G's, but `source_pins` 2 |
| B | 1 | `["R-V-01", "R-V-02", "R-V-03"]` | `{"R-V-01": ["C-V-01"], "R-V-02": [], "R-V-03": []}` | `uncovered_requirements` `["R-V-02", "R-V-03"]`; `unknown_covers` `{"R-V-09": ["C-V-01"], "R-V-1": ["C-V-01"]}`; `claims_without_covers` `{"C-V-02": "no_spec_id", "C-V-03": "no_covers_line"}`; `unpinned_spec` `["docs/x-claims.md"]` | claims 3, test_files 3, claims_with_tests 3, known_bad 3, source_pins 1, table_row_definitions 0 |
| U | 1 | `["R-V-01", "R-V-02", "R-V-03"]` | P-edges plus `"R-V-03": []` | `uncovered_requirements` `["R-V-03"]` only | as P |
| K | 1 | as P | P-edges | `unknown_covers` `{"R-V-09": ["C-V-01"]}` only | as P |
| W | 1 | as P | `{"R-V-01": ["C-V-01"], "R-V-02": ["C-V-01"]}` | `claims_without_covers` `{"C-V-02": "no_spec_id"}` only | as P |
| N | 1 | as P | P-edges | `unpinned_spec` `["docs/x-claims.md"]` only | as P, but `source_pins` 1 |
| T | 1 | as P | `{"R-V-01": ["C-V-01", "C-V-04"], "R-V-02": ["C-V-02"]}` | `unpinned_spec` `["docs/y-claims.md"]` only | claims 3, test_files 3, claims_with_tests 3, known_bad 3, source_pins 2 |
| MANY | 1 | `R-M-01` … `R-M-12` in order | `R-M-01: [C-M-12]`, `R-M-02: [C-M-05, C-M-07]`, `R-M-03: [C-M-02, C-M-10]`, `R-M-04: [C-M-03, C-M-09]`, `R-M-05: [C-M-04, C-M-08]`, `R-M-06: [C-M-01, C-M-11]`, `R-M-07: [C-M-06]`, `R-M-08: [C-M-01, C-M-11]`, `R-M-09: [C-M-04, C-M-08]`, `R-M-10: [C-M-03, C-M-09]`, `R-M-11: [C-M-02, C-M-10]`, `R-M-12: [C-M-05, C-M-07]` | `unknown_covers`: twelve keys `R-Z-01` … `R-Z-12`, key `R-Z-k` → `["C-M-k"]` | claims 12, test_files 1, claims_with_tests 12, known_bad 0, source_pins 1 |

In every row `spec.path` is `docs/x-spec.md` (MANY: `docs/m-spec.md`) and `spec.sha256` the digest named
above. MANY's C-M-06 and C-M-12 each name one requirement twice (`(6·5) mod 12 = (6·7) mod 12`), so each
has one edge there.

### 0.10 Evidence floor for every test
- **Evidence:** E1 (exit code) **and** E3 (stdout parsed as exactly one JSON object; the `--map-out` file where
  a claim says so) from a separate subprocess the test starts, `[sys.executable, "-I", SCRIPT, …]`, with a
  timeout of 120 s (a hang reads red, never a retry). Never an in-process import of the script, never `ok` or
  the exit code alone.
- **Oracle (R17):** expected values come from this doc (Table 0.2, recorded by spec_check.py; the fixture rows
  of 0.9 and §1; the frozen digests of C-CKS-01), from the fixture text the test wrote (its paths, the claim and
  requirement ids it placed), or, in C-CKS-03 and C-CKS-12, from spec_check.py's own run and from the test's
  own narrow reading of the real docs. Never from the output of the script under test.
- **Key presence:** assert `"spec" in report` and each of the four new keys `in report["findings"]` before
  reading them; never `.get(…, default)`. Today none of them exists, so a defaulted read greens every "no
  finding" row (T2).
- **Whole-report comparison:** every case compares `exit`, `ok`, `counts`, all twelve findings and the full
  `spec` object, each against its expected value (empty unless the case says otherwise). A stray entry, a
  missing key or an extra key reads red: an exact predicate (R7), never "contains" or "non-empty" (T3).
- **Variants (no fixture echo, T12):** every case built on P, B, U, K, W, N or T runs a second time with three
  changes, seeded from `CLAIMS_CHECK_TEST_SEED` (random when unset) and printed with the values chosen.
  (1) The spec file is renamed to 3 to 8 random lower-case letters plus `-spec.md`: the file, every pin text
  and path that names it, the `--spec` value, the expected `spec.path` and drift paths. A name the fixture
  already uses (`x`, `y`, `m`, `z`, `copy`, `gone`, `link`, `hard`, `other`) is drawn again.
  (2) The requirement area `V` becomes 2 to 5 random capitals in every `R-V-` of the spec, of the claims files
  and of every expected id and token. Claim ids `C-V-NN` stay, and so do `r-v-01`, `R_V_01` and `REQ-V-01`,
  which hold no `R-V-`. An area the fixture already uses (`V`, `OTHER`, `ACME`, `BASE`, `DECOY`, `M`, `Z`) is
  drawn again.
  (3) 1 to 3 lines `filler <k>` go in after line 1 of each claims file, after the case's own change. A filler
  holds lower-case letters, a blank and digits only; every expected `line` of `malformed_pins` moves down by
  the number inserted.
  Fixture texts carry the spec's digest as a placeholder (`{SPEC_PIN}`, `{SPEC_PIN_UPPER}`), filled after the
  transform, and expected drift values are recomputed from the transformed bytes. The line-ending and byte
  cases (C-CKS-05 rows 05av, 05aw, 05ax, 05ay) skip the fillers and keep the rename and the area. Table 0.2
  rows and the MANY and Z fixtures run once, byte for byte. Checked at t_fix on the prototype: six seeds over
  every P-based row of C-CKS-05 to C-CKS-09, no difference (§3). A descriptor row of C-CKS-05 to C-CKS-11 on
  one of those bases must say `"variants": true`; the base run asserts it, so a dropped flag reads red and never
  drops the variant run in silence (§2 row 46).
- **Missing-script trap:** a missing script makes `python3 -I` exit 2 with an empty stdout; every test parses
  stdout as JSON, so a missing script reads red, never "exit 2 as expected". Refusal tests also assert the
  exact `error` text. A crash or a refusal never passes a case that expects exit 0 or 1 (T1, R1).
- **One run per case**, no retry (R13); each case builds its own fixture root in a fresh temporary folder.
- **Red today:** every test that passes `--spec` reads red against the reference build (exit 2, empty stdout).
  Tests that check kept behaviour pair it with a `--spec` run of the same root (C-CKS-01 (c), C-CKS-13 (a)), so
  no test of this doc reads green today; each kept half is proven able to fail by mutants planted in a scratch
  copy of today's script (§3).

### 0.11 Today versus after the build (observed 2026-11-13 on the reference build)

| Run | Today | After the build |
|---|---|---|
| G, S, P, B, any root, without `--spec` | the digests of C-CKS-01 (a) | the same bytes |
| B without `--spec` | exit 0, every finding empty (the M1 gap) | unchanged: exit 0 |
| B with `--spec` | exit 2, empty stdout, stderr `unrecognized arguments` | exit 1, the four findings of 0.9 |
| P with `--spec` | exit 2, empty stdout | exit 0, P-edges |
| the two real claims docs with `--spec` and their specs | exit 2, empty stdout | the four new findings empty (C-CKS-12) |
| `--spec` twice | exit 2 (unrecognized) | exit 2, empty stdout (given more than once) |

---

## 1 · Claims

Each claim names its predicate, its scope, its evidence (0.10 always applies on top), the check, the
observable violation, its known-bad cases (B_f), its known-good partners, the live faults drawn from the real docs (B_o)
where they exist, the mutants that must turn its tests red, its tautology notes, and what the reference build
does today. Row names (`05a`, `09h`, …) are stable ids for the tests author: each fixture descriptor carries
them (§6). "P with line n → X" means P_CLAIMS (0.9) with its line n replaced by X; the line numbers are
P_CLAIMS's, before any filler. Shorthand used by C-CKS-05 to C-CKS-09:
- **A** = `{"R-V-01": ["C-V-01"], "R-V-02": ["C-V-02"]}` (P-edges);
- **E** = `{"R-V-01": ["C-V-01"], "R-V-02": ["C-V-01", "C-V-02"]}`;
- **I** = `{"R-V-01": [], "R-V-02": ["C-V-02"]}`;
- **u1** = `uncovered_requirements` `["R-V-01"]` and `claims_without_covers` `{"C-V-01": "no_covers_line"}`;
- **s1** = `uncovered_requirements` `["R-V-01"]` and `claims_without_covers` `{"C-V-01": "no_spec_id"}`.

In every row, a letter names the expected `spec.covered_by`; every finding the row does not name is empty;
counts are P's (claims 2, test_files 2, claims_with_tests 2, known_bad 2, source_pins 2,
table_row_definitions 0) unless the row names them; exit is 0 when every finding is empty, else 1.

#### C-CKS-01 · Without `--spec`, every output byte stays as today
**Predicate.** For every argument list that holds no `--spec` and no `--spec=` token:
- (a) stdout, the exit code and the `--map-out` file are byte-identical to the reference build's for the same
  files and arguments. Frozen at t_fix for today's command form (`--root R --claims R/docs/x-claims.md --tests
  R/tests --fixtures R/fixtures/known-bad --map-out <a folder outside R>/map.json`, run from a working
  directory outside R; the values are the same for every R):

  | Fixture | exit | stdout sha256 | map file sha256 | `map_hash` |
  |---|---|---|---|---|
  | G | 0 | `1b4c2481cfc49414509dc2909f10acec6cbb36bd017dc42c1f15c96c3b29573a` | `6a4d535f1ad32945b8184c71e3cb8299159eda93ccced7590de2d3947a957106` | `478059b9501599e49c83b88456b7b6474d4aa6f09645975970e744a45b9f2c50` |
  | S | 1 | `0f74d23ab1171003a80ce94a0e625ec45e2a9bc98fd600304b915b85b969ce83` | `d95de1830f158e240086b37c3f7443ab1c6dacc725a49373d0853d512cc105e1` | `6d3ef3ba255d364224adfba8ee39b2456af6f46869b412d4d3d0f564085b3c01` |
  | P | 0 | `3f3324c8727a2808a5e1481a5c31c6bc079bfee2abe677c74cf5f90ceddbc67c` | `0ea6aa739d4441bc5891285775fc751778fa92a13fdc6039ff7c13560b8c12d6` | `595898667377eefd081446f5a1d050254dd4a4e0afe7697bf319c696b4828280` |
  | B | 0 | `4190953e0770cd3fb1c250ad91371d197e04723636da039b8d647e938cfef5f0` | `e7fe08efe251d66bdc410429f863c3e84e01b2954be1c4ba809e95c8ecb5df2a` | `3cea1d23ba0441309cda45d7ef3bbfd25e9d77a1ebfba58dd6260fcd02012709` |

- (b) Key sets as today: report top level exactly `{ok, exit, counts, fixtures_checked, findings, map_hash}`;
  `findings` exactly today's eight (`orphan_claims`, `orphan_tests`, `unknown_ids`, `missing_known_bad`,
  `duplicate_ids`, `malformed_ids`, `source_drift`, `malformed_pins`); `counts` exactly today's six; map top
  level exactly `{header, id_pattern, sources, claims, tests, report, hash}`, each `claims[c]` exactly
  `{title, tests, known_bad}`. No `spec`, no `covers`, no new finding key, not even an empty one.
- (c) Paired differential. P and B each run once without and once with `--spec R/docs/x-spec.md`, same root
  and other arguments. The with-spec report without `spec`, without the four new findings and without `ok`,
  `exit` and `map_hash` equals the no-spec report without `ok`, `exit` and `map_hash`. The with-spec map
  without `spec`, without every `claims[c].covers`, without `hash` and without `report` equals the no-spec map
  without `hash` and `report`. On P (exit 0 both ways) the strong form holds as well: today's hash recipe over
  the with-spec map with `spec`, the four new findings and every `covers` removed gives P's `map_hash` of (a).
- (d) Exit 2 without `--spec` stays as today: a missing claims file prints exactly `{"ok": false, "error":
  "claims file missing: <value>", "exit": 2}`; no `--claims` at all gives exit 2 and an empty stdout.
- (e) `test_claims_check.py` and `test_claims_check_r2.py` stay byte-identical (sha256
  `a2b4b4ec71a4697348e253bc67618973e0f335a8f45b46c919bfd41cf317d87a` and
  `25fc54443965d8450ab28e06ab0230a2590fcac383585cbd28be5c2e0bedf32c` at t_fix) and pass against the built
  script.
- (f) The build commit changes no file under `docs/specs/`, no test file and no fixture, and
  `check_handoff.py <handoff> --root .` run from the plugin root keeps reporting `ok: true` and
  `claims_map: ok` for the five handoffs that report both at base (claims-check, dashboard-match, gate-phase,
  pipeline-config, spec-check).

**Scope.** Every run without `--spec` for (b) and (d); G, S, P, B for (a); P and B for (c); the build commit
for (e) and (f).
**Evidence.** E1 + E3 for (a)–(d). For (e) and (f): E3 from `git diff <base>..<build>` and a
`check_handoff.py` run at build review (a pytest test cannot see the commit).
**Check.** One fresh root per fixture. The reference command form runs without the flag: the digests of stdout,
of the map file and of `map_hash` are compared, and the key sets walked. The same root then runs with `--spec`
for (c). Every comparison is exact. (e) and (f) run at build review: `git diff --stat <base>..<build>` and the
five `check_handoff.py` runs.
**Violation.** Any changed byte without the flag: `"spec": null`, an empty `covers` list in the map, the four
new findings printed empty, keys re-ordered, a new indent or final newline, a changed hash recipe; an old
finding computed differently once the flag is given; an existing test edited to fit; a committed map, claims
doc or spec regenerated or edited by the build.
**B_f.** S: all eight old findings non-empty at once, so any change to how one of them is computed moves S's
digest. B: the gap fixture; its row freezes "exit 0 without the flag", so the build cannot switch the new
checks on by default.
**Known-good.** G and P (exit 0).
**B_o.** (f): the five live handoffs, read at build review.
**Mutants** (planted in a scratch copy of the reference build, to prove the kept half can fail): `"spec": None`
added to every report → (a), (b); `"covers": []` added to every map claim → (a), (b); the four new keys always
present and empty → (a), (b); `sort_keys=True` on the printed report → (a); the map written without its final
newline → (a); with the flag, the spec pin left out of `counts.source_pins` → (c) on P.
**Tautology.** The digests come from the reference build at t_fix (R17), never from the build's own output
(T10, T11). A precondition guard runs first: the map's `sources[0].sha256` equals the fixture's claims digest
(G `d5ff9b8c…` and S `41ce5677…`, full values in claims-check-claims.md 0.6; P and B in 0.9), so a fixture
typo reads as a fixture error, never as the script's. (c) catches a build that changes an old finding only
when the flag is present: such a build passes (a) and fails (c).
**Today.** (a), (b), (d) and (e) hold; (c) reads red (its with-spec half exits 2). Every test of this claim
pairs its kept half with a with-spec run of the same root, as (c) does, so each test reads red today.

#### C-CKS-02 · Requirement ids are read exactly as spec_check.py reads them
**Predicate.** For each row of Table 0.2, fixture Z with `docs/x-spec.md` = the row's bytes (written in binary
mode) and V = the absolute path the test passes reads:
- a list row (Q = the row's list): exit 1 and this whole report (only `map_hash` free):
  - `spec` = `{"path": "docs/x-spec.md", "sha256": <sha256 of the row's bytes>, "requirement_ids": Q,
    "covered_by": {R: (["C-V-01"] if R == "R-ACME-01" else []) for R in Q}}`;
  - `uncovered_requirements` = Q without `R-ACME-01`, sorted; `unknown_covers` = `{}` when `R-ACME-01` ∈ Q,
    else `{"R-ACME-01": ["C-V-01"]}`; `claims_without_covers` = `{}` when `R-ACME-01` ∈ Q, else
    `{"C-V-01": "no_spec_id"}`; `unpinned_spec` = `["docs/z-claims.md"]`;
  - `orphan_claims` `["C-V-01"]` and the seven other old findings empty; counts `{"claims": 1, "test_files": 0,
    "claims_with_tests": 0, "known_bad": 0, "source_pins": 0, "table_row_definitions": 0}`;
    `fixtures_checked` false; `ok` false.
- a token row: exit 2 and stdout exactly `{"ok": false, "error": E, "exit": 2}` plus a newline, with E =
  `spec_binary: V` or `zero_requirements: no requirement id is defined by a header in V`.

**Scope.** Every spec the script reads (0.1, 0.2).
**Evidence.** E1 + E3. The oracle is Table 0.2, printed by spec_check.py at t_fix (R17).
**Check.** One Z root per row, the row's bytes written in binary mode, one run. A list row compares the whole
report with the value derived above; a token row compares the whole stdout.
**Violation.** An id spec_check.py does not define is listed (a fenced header, `R-ACME-1`, an id behind a
byte-order mark, a mention in prose, a `> ## R-…` line); a defined one is missing (a CRLF line, an NBSP blank,
`R-ACME-07/08`, a header inside an HTML comment); the list sorted, or holding a repeat; a binary or id-less
spec answered with exit 0 or 1. "0 of 0 requirements covered" is no green: it is UNKNOWN, exit 2.
**B_f.** Rows ba–bh (inputs that must be refused); rows j, l, m, o–s (inputs where a loose reader lists ids
that are none); rows g, h, n, u, w, x, y (inputs where a strict-looking reader misses real ids).
**Known-good.** Rows a and k.
**B_o.** C-CKS-03 (the live specs in its corpus) and C-CKS-12 (a).
**Mutants.** The 25 spec-reading mutants of §3, each recorded red on at least one row of Table 0.2 or of the
filesystem rows (C-CKS-03, C-CKS-04).
**Tautology.** The expected lists were printed by spec_check.py, not by the prototype or the build; the
prototype only agreed (R17). The rows probe both directions (ids that count, near misses that do not), so a
reader that lists every `R-` token, or none, reads red (T2). Text-mode writing would let newline translation
change the rows, so the test writes bytes.
**Today.** Every row: exit 2, empty stdout.

#### C-CKS-03 · The two id readers stay equal: one corpus, both scripts, the same answer
**Predicate.** For every spec s in the corpus K, `spec_check.py --spec s` and `claims_check.py --spec s` (on
fixture Z's claims file, an empty tests folder and `--no-fixtures`) agree: each prints one JSON object, and
either both refuse with the same `error` text, or neither refuses and spec_check's `requirement_ids` equals
claims_check's `spec.requirement_ids`, order included. K is:
- (i) every file the glob `docs/specs/*-spec.md` matches under the plugin root at test time (3 at t_fix:
  dashboard-match-spec.md, dogfood-formula-spec.md, gate-phase-spec.md);
- (ii) every row of Table 0.2;
- (iii) the nine filesystem rows of 0.2, both scripts run from the same working directory with the same value
  (as root the mode-000 row reads ids on both sides, which still agrees);
- (iv) seeded random specs, drawn until 100 of them read at least one id on spec_check's side (refused draws
  on the way stay in K). Each line is built from parts that hit every rule of 0.1 and 0.2: runs of 0 to 8 `#`;
  blanks from the 29 of 0.2 plus U+200B and U+FEFF; leading `*`, `_` and back-quotes; fence lines (three or
  four back-quotes or tildes, indented 0 to 4, bare or with text); `R-`, `r-`, `REQ-` and `R_` shapes with
  areas of capitals, digits, lower case or non-ASCII letters and 1 to 4 ASCII, Arabic-Indic or full-width
  digits; `\n`, `\r\n`, a lone `\r`, U+2028, NEL and form feed; undecodable bytes; a NUL before and after byte
  8192; `Non-goals` and `Open questions` headers. The seed comes from `CLAIMS_CHECK_TEST_SEED` (random when
  unset) and is printed.

Floors: (i) holds at least 2 files, gate-phase-spec.md and dashboard-match-spec.md among them; across K at
least 100 specs read ids on both sides and at least 15 are refused on both sides, with each of `spec_missing`,
`spec_unreadable`, `spec_binary` and `zero_requirements` at least once.
**Scope.** The two scripts as they stand in one plugin tree. The test lives in
`skills/pipeline/scripts/test_claims_check_spec_parity.py`, finds both scripts from its own path (never from an
environment variable, a setting or an argument), and runs claims_check.py from an isolated copy: the file alone
in a fresh temporary folder.
**Evidence.** E1 + E3 from both scripts.
**Check.** Build K: the glob, the rows, the filesystem objects in a scratch folder, the seeded draws. Run both
scripts on each s from the same working directory; compare the `error` texts or the id lists; then assert the
floors.
**Violation.** Any s on which they differ: one refuses and the other reads; two different `error` texts;
different lists or a different order; either side printing no JSON (a crash or a missing script is red, never
"both failed alike").
**B_f.** Faults planted in a scratch copy of the whole plugin tree, with the copied test run there: spec_check.py
taking one digit (`[0-9]{1,}`) → rows j, bf; spec_check.py without fences → rows o, p, q, r, bf; spec_check.py
with a 16384-byte probe → row aa; and the claims_check faults of §3 (spec reading).
**Known-good.** The unchanged tree.
**B_o.** (i): the live specs, read at test time.
**Mutants.** As B_f. Recorded at t_fix on the prototype: a corpus of 168 specs (36 rows, 9 filesystem rows, 3
real specs, 120 random with seed 20261113) read the same on both sides, and each planted fault differed on at
least one spec.
**Tautology.** Parity alone passes when both scripts are wrong the same way (T15): C-CKS-02 holds the absolute
answers, and C-CKS-03 keeps the two readers equal when either changes later. A script that imports or calls
the other turns parity into a same-source check (T10); the isolated copy and C-CKS-13 (b) stop that. The
corpus never comes from either script's output (R17). The random part is seeded and printed, so a red run can
be replayed; the fixed parts cover every rule even when a draw is unlucky. The mutation proof runs on scratch
copies of the tree, never by aiming the test at another script, so no switch exists that a build could use to
point the test at an agreeing pair.
**Today.** claims_check.py refuses `--spec` (exit 2, empty stdout): every s reads red.

#### C-CKS-04 · `--spec` comes at most once, opens as given, and a bad spec is refused before any finding
**Predicate.**
- (a) `--spec` given twice (the same value or two values), or last with no value after it → exit 2 and an
  empty stdout. Each case pairs with the same command holding one `--spec` (P: exit 0).
- (b) A relative `--spec` value opens against the working directory. P plus a decoy `R/x-spec.md` =
  `## R-DECOY-01 · decoy\n`:
  - (b1) run from `R/docs` with `--spec x-spec.md` → P's whole result (exit 0, A), `spec.path` `docs/x-spec.md`;
  - (b2) run from `R` with `--spec x-spec.md` → the decoy: exit 1, `spec` = `{"path": "x-spec.md", "sha256":
    <sha256 of the decoy>, "requirement_ids": ["R-DECOY-01"], "covered_by": {"R-DECOY-01": []}}`,
    `uncovered_requirements` `["R-DECOY-01"]`, `unknown_covers` `{"R-V-01": ["C-V-01"], "R-V-02": ["C-V-02"]}`,
    `claims_without_covers` `{"C-V-01": "no_spec_id", "C-V-02": "no_spec_id"}`, `unpinned_spec`
    `["docs/x-claims.md"]`, old findings empty, counts P's;
  - (b3) P run with `--root R/docs` → `spec.path` `x-spec.md`, edges A.
- (c) Refusal. For each filesystem row of 0.2 and each token row of Table 0.2: today's command form plus
  `--spec <value>` and `--map-out M`, where M already holds a sentinel text → exit 2, stdout exactly
  `{"ok": false, "error": E, "exit": 2}` plus a newline with E the text of 0.2 (the filesystem rows run from the
  folder that holds the object, with the value as 0.2 writes it), M byte-identical afterwards, and nothing
  else created.
- (d) Order. A missing claims file and a missing spec → the claims refusal, `{"ok": false, "error": "claims file
  missing: <value>", "exit": 2}`. A good claims set and a refused spec → the spec refusal of (c), never
  findings or counts.
- The mode-000 row skips, and never passes, when `os.geteuid() == 0`; it asserts the planted mode took hold
  and restores the mode in a `finally` (house style, gate-phase-claims.md).

**Scope.** Every run with `--spec`.
**Evidence.** E1 + E3, plus M's bytes.
**Check.** One fresh root per case, with the argument lists and working directories named. Stdout is compared
whole, M's bytes with the sentinel, and a listing of R and of the working directory taken before and after.
**Violation.** The last `--spec` silently winning; a relative value read against `--root` or the claims file's
folder; a missing, unreadable, binary or id-less spec read as "no requirements" with exit 0 or 1; a refusal
that still writes a map, or leaves half of one; a refused spec hiding a missing claims file; a refusal text
that differs from spec_check.py's (a consumer keyed on `spec_missing:` misses it).
**B_f.** The filesystem rows and the token rows (each must be refused); (a)'s three argument lists.
**Known-good.** (b1), (b3) and each partner run of (a).
**B_o.** None live: no real spec is missing; refusals are proven on planted files only.
**Mutants.** `spec_missing` renamed → rows nope, dangling, afile, the empty string; a folder answered as
`spec_unreadable` → rows adir, afifo, `/dev/null`; the last `--spec` wins → (a); relative values joined to
`--root` → (b1); relative values joined to the claims file's folder → (b2); the map written before the spec is
read → (c); the spec read before the claims-file check → (d).
**Tautology.** The refusal texts were printed by spec_check.py at t_fix (R17). (c) compares the whole stdout,
so a fourth key, another key order or other spacing reads red. The sentinel proves "no map was written", which
a missing file would not: a build that deletes M fails.
**Today.** Every case exits 2 with an empty stdout (argparse: `unrecognized arguments`). (a)'s refusals hold
by accident, and each pairs with a one-`--spec` run that reads red; (b)–(d) read red.

#### C-CKS-05 · A claim covers a requirement exactly when a Covers block in its own section names the id
**Predicate.** In every run with `--spec` that exits 0 or 1, `spec.covered_by` holds exactly the edges of 0.6,
read by the rules of 0.4 and 0.5. The rows (letters and counts as set out at the head of §1):

| Row | P changed | Expected |
|---|---|---|
| 05a | nothing | A |
| 05b | line 6 → `Covers:R-V-01` | A |
| 05c | line 6 → `Covers: R-V-01 (refusal clause)` | A |
| 05d | line 6 → `Covers: (R-V-01)` | A |
| 05e | line 6 → ``Covers: `R-V-01`, **R-V-02**`` | E |
| 05f | line 6 → `Covers: R-V-01 (with R-V-02 for the log)` | E |
| 05g | line 6 → `Covers: R-V-01..R-V-02` | E |
| 05h | line 6 → `Covers:`, a tab, `R-V-01` | A |
| 05i | line 6 → `covers: R-V-01` | I, u1 |
| 05j | line 6 → `COVERS: R-V-01` | I, u1 |
| 05k | line 6 → one blank, then `Covers: R-V-01` | I, u1 |
| 05l | line 6 → `**Covers:** R-V-01` | I, u1 |
| 05m | line 6 → `- Covers: R-V-01` | I, u1 |
| 05n | line 6 → `> Covers: R-V-01` | I, u1 |
| 05o | line 6 → `Covers R-V-01` | I, u1 |
| 05p | line 6 → `Covers : R-V-01` | I, u1 |
| 05q | line 6 → `Cover: R-V-01` | I, u1 |
| 05r | line 6 → U+FEFF, then `Covers: R-V-01` | I, u1 |
| 05r2 | line 6 → `Covers: R-V-01` inside back-quotes | I, u1 |
| 05s | line 6 → `Covers: none yet` | I, s1 |
| 05t | line 6 → `Covers:` | I, s1 |
| 05u | line 6 → two lines, `Covers:` and `R-V-01` | A |
| 05v | line 7 (the blank) → `and R-V-02 on the next line` | E |
| 05w | line 8 → `R-V-02 after a blank line` | A |
| 05x | line 7 → three blanks; line 8 → `R-V-02 after a blank line` | A |
| 05y | line 7 → U+00A0 alone; line 8 → `R-V-02 after a blank line` | A |
| 05z | line 7 → U+FEFF alone; line 8 → `R-V-02 after a line that holds only U+FEFF` | E |
| 05aa | line 7 → `##### R-V-02 a sub-header` | A |
| 05ab | line 8 → two lines, `##### notes` and `Covers: R-V-02` | E |
| 05ac | line 8 → `### aside` and `Covers: R-V-02` | A |
| 05ad | line 8 → `#### aside` and `Covers: R-V-02` | A |
| 05ae | line 12 → `###### aside`; line 13 → `Covers: R-V-01` | A |
| 05af | line 13 → `Covers: R-V-01` | `{"R-V-01": ["C-V-01", "C-V-02"], "R-V-02": ["C-V-02"]}` |
| 05ag | line 9 → `Covers: R-V-02` | E |
| 05ah | lines 7 to 9 deleted; line 10 → `**C-V-02** every vault read logs (R-V-02)` | A |
| 05ah2 | line 10 → `**C-V-02** every vault read logs (R-V-02)`; line 11 → `body` | `{"R-V-01": ["C-V-01"], "R-V-02": []}`, `uncovered_requirements` `["R-V-02"]`, `claims_without_covers` `{"C-V-02": "no_covers_line"}` |
| 05ai | line 6 → three lines: a back-quote fence, `Covers: R-V-01`, a back-quote fence | I, u1 |
| 05aj | line 8 → a fence, `# a comment line`, a fence, `Covers: R-V-02` | E |
| 05ak | line 7 → a fence; line 8 → `R-V-02 inside a fence`; line 9 → a fence | A |
| 05al | line 8 → a fence, `#### C-V-01 · an example inside a fence`, a fence, `Covers: R-V-02` | E; `duplicate_ids` `["C-V-01"]` |
| 05am | line 4 → `Covers: R-V-09` | A |
| 05an | two lines appended: `## 2 · Loophole register` and `Covers: R-V-09` | A |
| 05ap | line 8 → `Covers: R-V-02` | E |
| 05aq | two lines appended: `#### C-V-01 · defined twice` and `Covers: R-V-02` | E; `duplicate_ids` `["C-V-01"]` |
| 05ar | line 5 → two blanks, then `#### C-V-01 · no email leaves the gate` | A |
| 05as | line 10 → `- **C-V-02** every vault read logs` | A |
| 05av | every `\n` of P_CLAIMS → `\r` | A |
| 05aw | every `\n` of P_CLAIMS → `\r\n` | A |
| 05ax | line 6 → `Covers: R-V-01` and the raw byte 0xFF | A |
| 05ay | line 6 → `Covers: R-V-01`, U+2028, `R-V-02` | E |
| 05az | line 6 → two lines, `Covers: R-V-01` and `- R-V-02 (a list item)` | E |
| 05ba | line 6 → two lines, `Covers: R-V-01` and `* R-V-02 (a star item)` | E |
| 05bc | line 6 → two lines, `Covers: R-V-01` and `> R-V-02 (a quote line)` | E |
| 05bd | lines 1 to 6 → five lines: U+FEFF and the definition line of C-V-01, `Covers: R-V-01`, a blank, the two pin lines | A |
| 05be | line 6 → two lines, `Covers: R-V-01` and four spaces, `R-V-02 (an indented continuation)` | E |
| 05bf | line 8 → two lines, three spaces and `### aside (indented, so no header)`, then `Covers: R-V-02` | E |
| 05bg | line 6 → two lines, `Covers: R-V-01` and three spaces, `### R-V-02 (an indented line)` | E |
| 05bh | line 7 → `~~~`; line 8 → `R-V-02 inside a tilde fence`; line 9 → `~~~` | A |
| 05bi | line 7 → three spaces and a back-quote fence; line 8 → `R-V-02 inside an indented fence`; line 9 → the same indented fence | A |
| 05bj | line 7 → a fence with `R-V-02 (an info string)` after the back-quotes; line 8 → `text inside the fence`; line 9 → a fence | A |
| 05al2 | line 8 → a fence, `#### C-V-02 · an example inside a fence`, a fence, `Covers: R-V-02` | A; `duplicate_ids` `["C-V-02"]` |
| 05g2 | line 6 → `Covers: R-V-01..02` | A |

Three rows hold table pipes or flags, so they stand outside the table:
- **05at.** P with two lines appended: a table row whose first cell is `C-V-05` and whose second is
  `a weak row claim`, then `Covers: R-V-01`; plus `tests/test_five.py` (citing `@claim C-V-05` as test_vault.py
  cites C-V-01) and `fixtures/known-bad/C-V-05.json` = `{}`. The table row defines C-V-05 and opens no section,
  so C-V-02's section runs on over it → `{"R-V-01": ["C-V-01", "C-V-02"], "R-V-02": ["C-V-02"]}`,
  `claims_without_covers` `{"C-V-05": "no_covers_line"}`; counts claims 3, test_files 3, claims_with_tests 3,
  known_bad 3, source_pins 2, table_row_definitions 1.
- **05au.** P run with `--id-pattern C-V-01 --no-fixtures`. Line 10 defines nothing under that pattern, so
  C-V-01's section runs to the end of the file → `{"R-V-01": ["C-V-01"], "R-V-02": ["C-V-01"]}`; old findings
  `orphan_tests` `["tests/test_audit.py"]` and `malformed_ids` `{"C-V-02": ["tests/test_audit.py"]}`; counts
  claims 1, test_files 2, claims_with_tests 1, known_bad 0, source_pins 2, table_row_definitions 0 (§2 row 36).
- **05bb.** P with line 6 → two lines, `Covers: R-V-01` and the table row `| R-V-02 | a table cell |` glued under
  it → E. A block ends only at a blank, inert or header line (0.5), so the glued row joins it and its id counts
  (05az, 05ba and 05bc are the same case for a list item, a star item and a quote line).

**Scope.** Every run with `--spec`. The rows run with the variants of 0.10.
**Evidence.** E1 + E3.
**Check.** One fresh root per row: P with the change applied, then again with the variants of 0.10. The whole
report is compared (0.10), `spec.covered_by` first.
**Violation.** An edge from a mis-spelled, indented, quoted, bold or fenced Covers line; an edge from a Covers
line outside its claim's section (above the first definition, after a header of the claim's level or above,
in another claim's section, in another file); a lost edge from a wrapped Covers block, a second id on the line,
an id in parentheses or back-quotes; a block that runs on past a blank line, a header or a definition; a
section that ends at a deeper header (`#####` inside a `####` claim) or runs past a header of its own level.
Review additions: an id in a claim's own title counted as an edge; a block cut short at a list item, a star item,
a quote line, a table row or an indented line;
an indented `###` line read as a header; text inside a tilde fence, an indented fence or on a fence marker line
read as live; a range shorthand (`R-V-01..02`) read as two ids; a fenced definition line that ends no section
or whose claim is ignored; U+FEFF at the start of a file kept in front of line 1's definition.
**B_f.** 05i–05r2 and 05ai (a Covers line in a form that must not count); 05am, 05an, 05ac, 05ad, 05ae
(a Covers line outside the section); 05w, 05x, 05y, 05aa, 05ah, 05ak (text that must not join a block);
05ah2 (an id in a claim's own title, with no Covers line naming it); 05bh, 05bi, 05bj (fenced text that must
not join a block: a tilde fence, an indented fence, a fence marker line's own text); 05al2 (the fenced definition of another claim ends the section above it); 05g2 (a range
shorthand that must not expand).
**Known-good.** 05a–05h, 05u, 05v, 05z, 05ab, 05ag, 05ap, 05av–05ay; 05az–05bc (a list item, a star item, a table
row and a quote line glued under a Covers line join its block); 05bd (U+FEFF before line 1's definition reads as
absent); 05be–05bg (an indented line joins a block; an indented `###` line is no header).
**B_o.** C-CKS-12 (b5): a blank line planted after each wrapped Covers line of a real doc drops exactly the
continuation edges.
**Mutants** (§3, recorded red): `covers:` matched in any case → 05i, 05j; leading blanks allowed → 05k; bold
allowed → 05l; one-line blocks → 05u, 05v, 05z; no stop at a blank line → 05w, 05x, 05y; ASCII-only blank lines
→ 05y; no stop at a header → 05aa; any header ends a section → 05ab; only definitions end a section → 05ac,
05ad, 05ae, 05an; fenced Covers lines count → 05ai, 05ak; a fenced header ends a section → 05aj; fence-blind
reading → 05ai, 05aj, 05ak; first token only → 05e, 05f, 05g, 05ay; tokens before a parenthesis only → 05d,
05f; no section for bold definitions → 05ae, 05an; levels off by one → 05ad. Added at review (§3.1): a list
item, star item, table row or quote line ends a block → 05az, 05ba, 05bb, 05bc; an indented line ends a block →
05be, 05bg; an indented `###` line read as a header, in blocks and in sections → 05bf, 05bg (in blocks only →
05bg; in sections only → 05bf, 05bg); tilde fences not read → 05bh; fence markers read at column 0 only → 05bi; a
fence marker line itself live → 05bj; a fenced definition ending no section above it, or ignored → 05al2; a range
expanded to the ids between its ends → 05g2; U+FEFF kept in front of line 1 → 05bd; an id in a claim's own title
counted as coverage → 05ah2 (row 05ah cannot say it: the same claim's Covers line names the id anyway).
**Tautology.** The expected edges were written by hand from 0.4–0.6 before the prototype ran; the prototype
then agreed on every row of C-CKS-04 to C-CKS-11 (§3). Each form that counts sits beside a near form that does
not, so a reader that takes every `R-` token in a section, or only the first line, reads red. The variants of
0.10 rename the spec, change the area and move every line, so a build keyed to `R-V-`, `x-spec.md` or line
numbers reads red (T12).
**Today.** Every row: exit 2, empty stdout.

#### C-CKS-06 · Every requirement that no claim covers is reported
**Predicate.** In every run with `--spec` that exits 0 or 1, `uncovered_requirements` = the R of Q with
`spec.covered_by[R] == []`, in Python's string order. Rows:
- B → `["R-V-02", "R-V-03"]`; U → `["R-V-03"]`; P and MANY → `[]`.
- **06c.** P with line 11 → `Covers: R-V-01` → `{"R-V-01": ["C-V-01", "C-V-02"], "R-V-02": []}`,
  `uncovered_requirements` `["R-V-02"]`.
- **06d.** P_CLAIMS cut to its first three lines (the title and two pins, no claim) → `{"R-V-01": [],
  "R-V-02": []}`, `uncovered_requirements` `["R-V-01", "R-V-02"]`; old `unknown_ids` `{"C-V-01":
  ["fixtures/known-bad/C-V-01.json", "tests/test_vault.py"], "C-V-02": ["fixtures/known-bad/C-V-02.sql",
  "tests/test_audit.py"]}`; counts claims 0, test_files 2, claims_with_tests 0, known_bad 0, source_pins 2,
  table_row_definitions 0.
- **06e.** P with line 11 → `body`, and two lines appended: `## 2 · Loophole register` and `Covers: R-V-02` →
  `{"R-V-01": ["C-V-01"], "R-V-02": []}`, `uncovered_requirements` `["R-V-02"]`, `claims_without_covers`
  `{"C-V-02": "no_covers_line"}`.
- **06f.** P with line 4 → `Covers: R-V-02` and line 11 → `body` → the same as 06e.
- **05ah2** (C-CKS-05): R-V-02 stands in C-V-02's own title and no Covers line names it → `{"R-V-01": ["C-V-01"],
  "R-V-02": []}`, `uncovered_requirements` `["R-V-02"]`.
- The list rows of C-CKS-02: string order, not spec order (row k → `["R-1-01", "R-A1B2-99", "R-ACME-001",
  "R-ACME-0123456789"]`; row b → `["R-ACME-02"]`).

**Scope.** Every run with `--spec`.
**Evidence.** E1 + E3.
**Check.** As C-CKS-05: one root per row, the whole report compared.
**Violation.** A requirement with no edge missing from the list (M1 green with a gap); a covered one listed;
a requirement counted as covered by a Covers line outside every section (06e, 06f) or by an id in a claim's
title or prose (05ah2); spec order instead of string order.
**B_f.** B (two at once), U (the one gap is the last requirement), 06d (no claim at all), 06e, 06f, 05ah2 (an id in
a claim's title only).
**Known-good.** P, MANY, and R-V-01 in 06c.
**B_o.** C-CKS-12 (b4): a requirement header planted in a copy of a real spec, re-pinned, reads as the one
uncovered requirement.
**Mutants.** `ok` computed before the new findings → U (C-CKS-10); only definitions end a section → 06e;
a Covers line outside every section lent to the claim above or below it → 06e, 06f; the list in spec order →
row k.
**Tautology.** The expected lists come from the rows, never from the script's own `covered_by` (R17). The
consequence of 0.6 (R missing from the list ⇔ `covered_by[R]` non-empty) is checked on every case as well, so
a build whose two answers disagree reads red even where the row names only one of them.
**Today.** exit 2, empty stdout.

#### C-CKS-07 · Every Covers token that names no requirement of the spec is reported
**Predicate.** In every run with `--spec` that exits 0 or 1, `unknown_covers` = the object of 0.6: each token
of a Covers block in a claim's section that is the R of no edge (a strict id outside Q, or a near miss), written
as it stands, with the sorted claims whose blocks hold it. Rows (P with line 6 replaced; covered_by A unless
named):
- **07b.** `Covers: R-V-01, R-V-09` → `{"R-V-09": ["C-V-01"]}` (fixture K is the same case).
- **07c–07j.** `Covers: R-V-01, <tok>` with tok = `R-V-1` (c), `r-v-01` (d), `R-V-01a` (e), `R-V-01-b` (f),
  `R_V_01` (g), `REQ-V-01` (h), `R-V-001` (i), `R-OTHER-01` (j) → `{<tok>: ["C-V-01"]}`.
- **07k.** `Covers: R-V-01R-V-02` → I, s1, `{"R-V-01R-V-02": ["C-V-01"]}`.
- **07l.** `Covers: xR-V-01` → I, s1, `{}` (no token starts right after a letter).
- **07n.** line 6 → `Covers: R-V-01, R-V-09` and line 11 → `Covers: R-V-02, R-V-09` → `{"R-V-09": ["C-V-01",
  "C-V-02"]}`.
- **07o.** `Covers: R-V-01, R-V-09, R-V-09` → `{"R-V-09": ["C-V-01"]}`.
- **07r.** `Covers: R-V-01 (not R-V-1)` → `{"R-V-1": ["C-V-01"]}` (nothing is parsed; §2 row 35).
- **07s.** `Covers: R-V-01, R-V-9, R-V-09` → `{"R-V-09": ["C-V-01"], "R-V-9": ["C-V-01"]}`: two unknown tokens met
  in descending string order, so the keys of the object must come out sorted (0.6), `R-V-9` met first and
  listed last.
- **07t.** Nine claims, `C-V-01` to `C-V-09`, defined in the order 01, 02, 07, 04, 09, 03, 08, 05, 06. C-V-01's
  Covers line reads `Covers: R-V-02, R-V-99`, the other eight read `Covers: R-V-01, R-V-99`. Plus
  `tests/test_extra.py` citing `@claim C-V-03` to `@claim C-V-09`, and `fixtures/known-bad/C-V-03.json` to
  `C-V-09.json` = `{}` (as 05at does for C-V-05) → exit 1, `{"R-V-99": ["C-V-01", "C-V-02", …, "C-V-09"]}` with
  all nine in string order, `covered_by` `{"R-V-01": ["C-V-02", …, "C-V-09"], "R-V-02": ["C-V-01"]}`; counts
  claims 9, test_files 3, claims_with_tests 9, known_bad 9, source_pins 2, table_row_definitions 0. The two
  claims of 07n let a list in set order pass in half of the runs, by luck; nine let it pass once in 9! runs.
- B → `{"R-V-09": ["C-V-01"], "R-V-1": ["C-V-01"]}`; MANY → twelve keys `R-Z-01` … `R-Z-12`, key `R-Z-k` →
  `["C-M-k"]`.
- 05am, 05an, 06e, 06f and line 1 of T's y-claims.md: a token on a Covers line outside every section is no
  entry.

**Scope.** Every run with `--spec`.
**Evidence.** E1 + E3.
**Check.** As C-CKS-05: one root per row, the whole report compared.
**Violation.** A token that names nothing in the spec dropped in silence: a typo (`R-V-1`), a requirement the
spec has renamed or removed (`R-V-09`), an id of another spec (`R-OTHER-01`); a token listed under a claim
whose block does not hold it; one claim listed twice for one token.
**B_f.** B, K, MANY, 07b–07t.
**Known-good.** P, 05f (two strict tokens of Q, nothing unknown).
**B_o.** C-CKS-12 (b2): `, R-<AREA>-99` appended to a Covers line in a copy of a real doc.
**Mutants** (§3, recorded red): strict tokens only, near misses dropped → 07c–07h, 07k, 07r, 08d; strict ids
outside Q dropped → 07b, 07i, 07j, 07n, 07o, 08c; first token only → 07b–07j, 07n, 07o, 07r; tokens before a
parenthesis only → 07r. Added at review (§3.1): the keys of `unknown_covers` in the order met → 07s; the claims
under one key in set order → 07t (07n holds two claims, so it read red in half of the runs only); a claim listed
twice for one token → 07o.
**Tautology.** Each 07 row but 07s holds exactly one unknown token in an otherwise clean report, so its exit 1
has one possible cause; 07s holds two on purpose, met in descending string order, so the order of the keys
shows, and 07t holds nine claims defined out of order under one token, so the order of the list under a key
shows in every run, not in half of them. 07i (`R-V-001`: strict, but not in Q) and 07c (`R-V-1`: a near miss)
pull apart the two kinds the finding holds.
**Today.** exit 2, empty stdout.

#### C-CKS-08 · Every claim with no edge is reported, with its reason
**Predicate.** In every run with `--spec` that exits 0 or 1, `claims_without_covers` = the object of 0.6: each
claim of C with no edge, `"no_covers_line"` when none of its sections holds a Covers line, else
`"no_spec_id"`. Rows:
- **08b.** P with line 6 deleted → I, u1.
- **08c.** P with line 6 → `Covers: R-V-09` → I, s1, `unknown_covers` `{"R-V-09": ["C-V-01"]}`.
- **08d.** P with line 6 → `Covers: R-V-1` → I, s1, `unknown_covers` `{"R-V-1": ["C-V-01"]}`.
- **08e.** P_CLAIMS with both Covers lines deleted and the definition of C-V-02 placed before the definition of
  C-V-01 → exit 1, `covered_by` `{"R-V-01": [], "R-V-02": []}`, `uncovered_requirements` `["R-V-01",
  "R-V-02"]`, `claims_without_covers` `{"C-V-01": "no_covers_line", "C-V-02": "no_covers_line"}`: the keys in
  string order though C-V-02 is met first.
- **08f.** The nine claims of 07t (same order of definition, same extra test file and known-bad files), with
  C-V-01's line `Covers: R-V-01`, C-V-02's line `Covers: R-V-02` and no Covers line in the other seven → exit 1,
  `covered_by` A, `claims_without_covers` `{"C-V-03": "no_covers_line", …, "C-V-09": "no_covers_line"}` with the
  seven keys in string order though C-V-07 is met first; counts as 07t.
- B → `{"C-V-02": "no_spec_id", "C-V-03": "no_covers_line"}`; W → `{"C-V-02": "no_spec_id"}`.
- 05i–05r2 and 05ai (no live Covers line in the section) → `no_covers_line`; 05s, 05t, 07k, 07l →
  `no_spec_id`.
- 05at: a claim defined by a table row only has no section → `{"C-V-05": "no_covers_line"}`.
- 06e, 06f: the claim's only Covers line stands outside its section → `{"C-V-02": "no_covers_line"}`.

**Scope.** Every run with `--spec`; every claim of C, strong or table-row.
**Evidence.** E1 + E3.
**Check.** As C-CKS-05: one root per row, the whole report compared.
**Violation.** A claim that traces to no requirement left out (M1 reads both ways: "every requirement ↔ ≥1
claim"); the wrong reason, which sends the author to add a line that exists, or to fix ids on a line that is
missing; a table-row claim exempted.
**B_f.** B (both reasons in one run), W, 08b–08f.
**Known-good.** P.
**B_o.** C-CKS-12 (b1): the last claim's Covers block deleted in a copy of a real doc → that claim, with
`no_covers_line`.
**Mutants** (§3, recorded red): the two reasons swapped → 05i–05r2, 05ai, 05at, 08b; table-row claims exempt
→ 05at. Added at review (§3.1): the keys of `claims_without_covers` in definition order → 08e, 08f; the claims
walked in set order → 08f (08e holds two claims, so it read red in half of the runs only).
**Tautology.** B holds both reasons in one run, so a build that prints one fixed reason reads red.
**Today.** exit 2, empty stdout.

#### C-CKS-09 · A claims file that does not pin the spec is reported; drift keeps reporting changed bytes
**Predicate.** In every run with `--spec` that exits 0 or 1, `unpinned_spec` = the claims files that do not
pin the spec by 0.7, in `--claims` order, and `source_drift` stays as today for every pin, the spec pin
included. Rows (P with line 3 changed unless named; covered_by A throughout; `{SPEC_PIN}` = the spec's digest,
`{PIN}` = the page's, 0.9):

| Row | Change | Expected besides A |
|---|---|---|
| 09b | line 3 deleted (fixture N) | `unpinned_spec` `["docs/x-claims.md"]`; source_pins 1 |
| 09c | path `./x-spec.md` | pinned |
| 09d | path `../docs/x-spec.md` | pinned |
| 09e | path = the absolute path of `R/docs/x-spec.md`, written at run time | pinned |
| 09f | the hash in upper case | `unpinned_spec` `["docs/x-claims.md"]`; `malformed_pins` `[{"claims_file": "docs/x-claims.md", "line": 3, "text": <line 3>}]`; source_pins 1 |
| 09g | line 3 → `> source: x-spec.md` and `> sha256:{SPEC_PIN}` | `unpinned_spec` `["docs/x-claims.md"]`; `malformed_pins` `[{"claims_file": "docs/x-claims.md", "line": 3, "text": "> source: x-spec.md"}]`; source_pins 1 |
| 09h | line 3 unchanged; the spec gains a last line `one more line` | pinned; `source_drift` `[{"path": "x-spec.md", "problem": "changed", "now": <first 12 hex of the new digest>, "pinned": "c42b10cad9bd"}]` |
| 09i | path `copy-spec.md`, a byte-identical copy of the spec | `unpinned_spec` `["docs/x-claims.md"]` |
| 09j | path `other/x-spec.md`, a byte-identical copy in `docs/other/` | `unpinned_spec` `["docs/x-claims.md"]` |
| 09k | line 3 unchanged; `--spec R/docs/link-spec.md`, a symlink to `x-spec.md` | pinned; `spec.path` `docs/link-spec.md` |
| 09l | path `link-spec.md`, a symlink to `x-spec.md` | pinned |
| 09m | path `hard-spec.md`, a hard link to `x-spec.md` | pinned |
| 09n | line 3 between two back-quote fence lines | pinned |
| 09o | line 3 without its `> ` | pinned |
| 09p | path `gone-spec.md`, no such file | `unpinned_spec` `["docs/x-claims.md"]`; `source_drift` `[{"path": "gone-spec.md", "problem": "missing"}]` |
| 09v | line 3 followed by `> source: x-spec.md sha256:{PIN}`, a second and stale pin to the spec | pinned; `source_drift` `[{"path": "x-spec.md", "problem": "changed", "now": "c42b10cad9bd", "pinned": "d781a37f6369"}]`; source_pins 3 |
| 09q | fixture T | `unpinned_spec` `["docs/y-claims.md"]`; with `> source: x-spec.md sha256:{SPEC_PIN}` put in as y-claims.md's new line 1: `[]`, exit 0, source_pins 3 |
| 09r | T with x-claims.md's line 3 deleted, run with `--claims` y then x | `unpinned_spec` `["docs/y-claims.md", "docs/x-claims.md"]`; source_pins 1 |

In 09q and 09r covered_by is T's (`{"R-V-01": ["C-V-01", "C-V-04"], "R-V-02": ["C-V-02"]}`) and counts are T's
(claims 3, test_files 3, claims_with_tests 3, known_bad 3) apart from source_pins.
**Scope.** Every run with `--spec`; each `--claims` file on its own (Q2).
**Evidence.** E1 + E3.
**Check.** As C-CKS-05, with the links and copies each row names made by the test (`os.symlink`, `os.link`, a
byte copy) and the absolute path of 09e written at run time.
**Violation.** A claims file with no pin to the spec read as pinned (PIPELINE.md: "claims file, hash-pinned to
the spec"); a pin matched by file name or by hash (a stale copy, a file of the same name elsewhere); a pin
through a link read as unpinned; drift muted because the pin names the spec; one file's pin lent to another.
**B_f.** B, N (09b), 09f, 09g, 09i, 09j, 09p, 09q, 09r.
**Known-good.** P, 09c, 09d, 09e, 09k–09o, 09v.
**B_o.** C-CKS-12 (b3): the spec pin deleted from a copy of a real doc.
**Mutants.** Recorded red (§3): pin by base name → 09j; pin by hash → 09h, 09i, 09j, 09p; pin by path string →
09c, 09d; pin needing a matching hash → 09h. For the tests author to add: pin by path string → 09k, 09l, 09m;
one pin for all claims files → 09q.
**Tautology.** Links (09k–09m) and copies (09i, 09j) pull "the same file" apart from "the same name" and "the
same bytes", so every shortcut reads red on at least one row.
**Today.** exit 2, empty stdout.

#### C-CKS-10 · Any new finding turns the run red, and no empty set reads green
**Predicate.** With `--spec`, `ok` is true exactly when all twelve findings are empty, and `exit` is 0 when
`ok`, else 1, on stdout and in the map's `report`, whatever the other flags (`--no-fixtures` included):
- (a) U, K, W and N each make exactly one new finding non-empty, with the eight old ones empty → exit 1, `ok`
  false. Each again with `--no-fixtures` → exit 1, `fixtures_checked` false.
- (b) P → exit 0, `ok` true; P with `--no-fixtures` → exit 0, `fixtures_checked` false.
- (c) Empty sets read UNKNOWN or red, never green: a spec with no requirement id is refused (exit 2; rows bd–bh
  of C-CKS-02), never "0 of 0 covered"; a claims set with no claim reads every requirement uncovered (06d,
  exit 1); the report holds no ratio, percentage or "covered" flag, so a reader counts `spec.requirement_ids`
  and the empty lists (R2: UNKNOWN never greens; R16: no number to game).
- (d) The map's `report.ok` and `report.exit` equal stdout's (U and P with `--map-out`).

**Scope.** Every run with `--spec` that exits 0 or 1; for (c), the refusals too.
**Evidence.** E1 + E3.
**Check.** U, K, W, N and P, each with and without `--no-fixtures`, and with `--map-out` for (d): exit, `ok` and
the twelve findings compared. For (c), the token rows of C-CKS-02 and row 06d.
**Violation.** Exit 0 with a new finding non-empty (printed but not counted: a fail-open); a new finding muted
by `--no-fixtures`; an empty spec or an empty claims set read as green.
**B_f.** U, K, W, N (one cause each), 06d, rows bd–bh.
**Known-good.** P.
**B_o.** None live: the real-doc runs of C-CKS-12 pass no tests and exit 1 anyway, so they prove the findings,
not the exit; the exit is proven on fixtures that differ in one finding each.
**Mutants.** `ok` over the eight old findings only → (a); the new checks skipped under `--no-fixtures` → the
twins of (a); a spec with no id answered with exit 0 → rows bd–bh; a ratio key added → C-CKS-11 (a).
**Tautology.** In U, K, W and N every other finding is asserted empty, so exit 1 has one possible cause; P is
the partner, so a script that always exits 1 reads red.
**Today.** exit 2, empty stdout.

#### C-CKS-11 · The report and the map carry the edges in one fixed shape, and the map hash covers them
**Predicate.** For every run with `--spec` that exits 0 or 1:
- (a) Key sets exactly as 0.8: report top level `{ok, exit, counts, fixtures_checked, findings, spec,
  map_hash}`; `findings` today's eight plus the four of 0.6; `counts` today's six; `spec` exactly `{path,
  sha256, requirement_ids, covered_by}`; map top level `{header, id_pattern, sources, claims, tests, spec,
  report, hash}`; each `claims[c]` exactly `{title, tests, known_bad, covers}`. Types: `requirement_ids` a list
  of strings; `covered_by` an object whose keys are exactly the members of `requirement_ids`, each value a
  list; `covers` a list; `uncovered_requirements` and `unpinned_spec` lists of strings; `unknown_covers` an
  object of lists; `claims_without_covers` an object whose values are `"no_covers_line"` or `"no_spec_id"`.
- (b) `spec.path` = `os.path.relpath(V, os.path.abspath(<--root>))` (P `docs/x-spec.md`; 09k
  `docs/link-spec.md`; C-CKS-04 (b3) `x-spec.md`). `spec.sha256` = the sha256 of the bytes read, never of the
  decoded text:
  - **11c.** P with `docs/x-spec.md` = P_SPEC with `\r\n` endings and line 3's hash set to its digest → exit 0,
    A, `spec.sha256` `7afa9b9467a41bceeda448248b0c1963b73918ede544810453d55c2485757af0`;
  - **11d.** P with `docs/x-spec.md` = the UTF-8 byte-order mark (`EF BB BF`) and then P_SPEC, line 3
    re-pinned → exit 0, A, `spec.sha256` `666b590f5265b88df80c3c1ec94185a86055b0df7df470ff20a57cbe054dcbe2`.
- (c) Consistency: c ∈ `spec.covered_by[R]` ⇔ R ∈ `claims[c].covers`, for every R and c; `map.spec` equals
  `report.spec`; the map's `report` equals the stdout report, `map_hash` included; `sources` lists the claims
  files only, as today.
- (d) Order: every list of claim ids and every `covers` list is sorted by Python's string order, whatever the
  file order or the Covers line order. 09r (`--claims` y then x) still gives `"R-V-01": ["C-V-01", "C-V-04"]`;
  in MANY, C-M-02's Covers line names R-M-11 before R-M-03 and its `covers` is `["R-M-03", "R-M-11"]`. The keys
  of `unknown_covers` and `claims_without_covers` come out in string order too (0.6); the tests read the key
  order of both objects on every run, rows 07s and 08e meet their keys in the opposite order, and rows 07t and 08f
  hold nine and seven entries defined out of order, so an order that leaks from a set reads red in every run.
- (e) Hash: `map.hash` = `report.map_hash` = the sha256 hex of `json.dumps(B, sort_keys=True).encode()`, with B
  = the map without `hash` and with `report.map_hash` removed (today's recipe, claims-check-claims.md C-PIN-06
  (c)), so `spec` and every `covers` sit inside it. P run through the link of 09k differs from P only in
  `spec.path` (asserted), and its `map_hash` differs from P's.
- (f) Audit trail: `spec.path` and `spec.sha256` name the spec bytes the edges were read from, in the report
  and in the map, so a reader of a stored map can tell whether the spec has changed since by comparing
  `spec.sha256` with the spec's digest now.

**Scope.** Every run with `--spec` that exits 0 or 1.
**Evidence.** E1 + E3, stdout and the `--map-out` file.
**Check.** P, U, MANY, 09k, 09r, 11c and 11d, each with `--map-out`. The key sets and types are walked over the
parsed report and map; (c) is checked in both directions; the test recomputes the hash recipe of (e) itself.
**Violation.** `covers` missing from the map, or `spec` from one of the two; an uncovered requirement left out
of `covered_by` (the gap hidden by omission, R9); a ratio, a count or a "verified" key; an absolute or
cwd-relative `spec.path`; the digest of decoded text; a hash taken before `spec` and `covers` were added, so a
hand edit of those parts would still verify.
**B_f.** 11c and 11d (bytes ≠ text); U (an uncovered requirement must still be a key); 09k (only `spec.path`
moves, and the hash must move with it).
**Known-good.** P.
**B_o.** C-CKS-12 (a): the real docs' `covered_by` equals the oracle's edges.
**Mutants.** `covers` left out of the map → (a); `covered_by` holding covered requirements only → (a) on U;
`spec.sha256` of the decoded text → 11c, 11d; an absolute `spec.path` → (b); the hash taken before `spec` was
added → (e); lists in the order found → (d).
**Tautology.** The digests of 11c and 11d were computed from the fixture bytes, not printed by the prototype
(R17). The test computes (e)'s recipe over the whole map itself, so a build that hashes less reads red.
**Today.** exit 2, empty stdout.

#### C-CKS-12 · The two real claims docs that have a spec read zero spec findings, and a planted fault reads red
**Predicate.** Let D′ = the files that `docs/specs/*-claims.md` matches under the plugin root at test time
and that hold a canonical pin line (`^> source: (\S+) sha256:[0-9a-f]{64}$`) whose path ends in `-spec.md`;
for F in D′, S = the first such path, joined to F's folder. At t_fix D′ maps dashboard-match-claims.md to
dashboard-match-spec.md and gate-phase-claims.md to gate-phase-spec.md.
- (a) In place: `--root <plugin root> --claims F --tests <an empty temporary folder> --no-fixtures --spec S`,
  with no `--map-out` → the four new findings empty; `spec.requirement_ids` equals the oracle's Q;
  `spec.covered_by` equals the oracle's edges. (C-CKS-03 compares the same specs with spec_check.py's reading;
  this test, in the truth-telling skill, never runs a pipeline script.)
- **The oracle** is the test's own reading, narrower than 0.4–0.6 on purpose (R17): lines split at `\n` with
  one trailing `\r` dropped; the fence rule of 0.1 step 6; Q = the ids of the live lines of S that match
  `^#### (R-[A-Z0-9]+-[0-9]{2,}) · `, each once; a claim section opens at a live line of F that matches
  `^#### (C-[A-Z0-9]+-[0-9]+) · ` and ends before the next live line that matches `^#{1,4} `; a Covers block
  opens at a live line of a section that starts with `Covers:` and ends before the first blank, inert or
  header line; tokens = the matches of `EMBED_R` (0.5). Every token the oracle reads must be in Q, else the
  oracle reads red itself: the doc has left the house style.
- Floors: D′ holds both files named above; gate-phase holds at least 13 requirements and 32 claims,
  dashboard-match at least 9 and 12; across D′ at least one Covers block spans more than one line.
- (b) Planted faults. Each runs on copies of F and S in a scratch root that mirrors `docs/specs/`, so F's spec
  pin resolves (its other pins read `missing` in `source_drift`, which this claim does not check), with the
  arguments of (a) pointed at the copies. The four new findings must be exactly:
  - (b1) the Covers block of F's last claim deleted → `claims_without_covers` `{<that claim>: "no_covers_line"}`
    and `uncovered_requirements` = the oracle's for the copy (both empty at t_fix: C-DASH-12 and C-GATE-32 share
    every requirement they name with other claims);
  - (b2) `, R-<AREA>-99` appended to the first Covers line of F's first claim, AREA being the area of Q's first
    id → `unknown_covers` `{"R-<AREA>-99": [<that claim>]}`;
  - (b3) F's spec pin line deleted → `unpinned_spec` `["docs/specs/<F's name>"]`;
  - (b4) the line `#### R-<AREA>-99 · planted` appended to the copy of S, and F's spec pin given the new
    digest → `uncovered_requirements` `["R-<AREA>-99"]`;
  - (b5) a blank line inserted after every Covers line whose block goes on to a next line → all four empty, and
    `covered_by` equals the oracle's reading of the copy. For gate-phase-claims.md at t_fix 9 blank lines go
    in and the edges drop from 91 to 80.
  In each, the three findings not named are empty.
- (c) Observed at t_fix on the prototype, run on scratch copies of both docs and their specs and again in
  place, read-only, with the default `--id-pattern` and with each doc's own area (the case the change request
  asks for: "name any line that would trip"): both docs read zero new findings, with 13 + 9 requirements, 32 +
  12 claims and 91 + 15 edges, and the oracle agrees edge for edge. gate-phase-claims.md wraps 9 of its 32
  Covers blocks over 2 to 6 lines, and 11 of its edges come only from continuation lines (lines 1102, 3358,
  4961, 4962, 5310 to 5313 and 5547); dashboard-match-claims.md writes each Covers line right under its
  claim's header, on one line. Neither doc holds a near-miss token, a Covers line outside a section, a
  misspelled Covers line, a fence or sub-header inside a claim section, a table-row definition, a drifted pin
  or a malformed pin. **No line of either doc would trip.** Edges per requirement at t_fix: gate-phase 01:7,
  02:11, 03:8, 04:7, 05:16, 06:8, 07:4, 08:10, 09:4, 10:4, 11:4, 12:7, 13:1; dashboard-match 01:1, 02:1, 03:2,
  04:1, 05:1, 06:3, 07:3, 08:2, 09:1.

**Scope.** The plugin's real claims docs that pin a spec, found by the glob at test time, so a doc added later
is covered and none is hand-picked (T14).
**Evidence.** E1 + E3, against the test's own oracle (R17).
**Check.** Glob D′. For each F: one in-place run and the oracle's reading; then five scratch roots, one per
planted fault, each run once and compared with the oracle's reading of that copy.
**Violation.** A real doc reading a new finding once the build lands (the rules and the house style
disagree, and the build or the doc must change through review); edges that differ from the oracle's; a planted
fault that does not move the expected finding, or moves another.
**B_f.** (b1)–(b4).
**Known-good.** (a).
**B_o.** (b) is this claim's B_o, drawn from the real docs on every run; C-CKS-05 to C-CKS-09 cite it.
**Mutants.** One-line blocks → (a) on gate-phase (80 edges against the oracle's 91) and (b5); strict ids
outside Q dropped → (b2); the uncovered list not filled → (b4); the two reasons swapped → (b1); the pin check
skipped → (b3).
**Tautology.** The oracle reads only the house style (level-4 headers, `Covers:` paragraphs), narrower than
the rules on purpose: a doc that grows another form reads red here first, and the doc or the oracle changes
through review, never in silence (T13: the scope never comes from the script under test). The floors stop a
vacuous pass on an emptied doc (T2).
**Today.** exit 2, empty stdout, for every run.

#### C-CKS-13 · claims_check.py keeps working alone
**Predicate.**
- (a) A copy of the built claims_check.py, alone in a fresh temporary folder (no spec_check.py and no plugin
  tree near it), run with `python3 -I`, prints the same stdout, exit code and map, byte for byte, as the
  in-tree script for G without `--spec` and for P and B both with and without it; and each run with `--spec`
  exits 0 or 1 with a `spec` key on both sides.
- (b) A static check of the built file with Python's `ast`: every `import` and `from … import` names a module
  of `sys.stdlib_module_names` other than `importlib`, `runpy`, `subprocess`, `multiprocessing`, `zipimport`,
  `pkgutil` and `ctypes`, and no import is relative; no call to `exec`, `eval`, `compile` or `__import__`; no
  string constant outside docstrings holds `spec_check`.
- (c) The file holds no absolute path of the machine (the plugin's agnostic gate, `agnostic_check.py`, fails on
  one already).
- (d) At run time the isolated copy of (a) reaches for nothing outside itself. P and B, each run with `--spec`
  and `--map-out` under a Python audit hook (a wrapper started with `python3 -I` that calls
  `sys.addaudithook` and then loads the script with `runpy`), record no audit event that starts a process (a
  name that begins `subprocess.`, `os.system`, `os.exec`, `os.spawn`, `os.posix_spawn`, `os.fork`,
  `os.forkpty`, `os.startfile`, `ctypes.`, `pty.` or `_posixsubprocess`), no `open` of a path whose base name
  holds `spec_check`, and no `import` of a module whose name holds it; the watched copy's stdout, exit code and
  map equal the in-tree script's, byte for byte. (b) reads the source and (a) compares bytes, so a build that
  builds the name apart (`"spec_" + "check.py"`) and starts the script with `os.system`, `os.popen` or
  `getattr(os, "po" + "pen")`, or opens or imports it under a built name inside a `try`, passes both; the hook
  sees the start, the open and the import whatever the spelling, and whether the call fails or not.

**Scope.** The built claims_check.py.
**Evidence.** E1 + E3 for (a); E3 from the file's syntax tree for (b); E1 + E3 from a separate process and the
audit events it wrote, for (d).
**Check.** Copy the built file alone into a fresh folder; run both on the same roots and compare the bytes.
Parse the built file with `ast` and walk every node. Run the isolated copy on P and B under the audit hook and
read the events file the wrapper writes at the end; run the four planted scripts of B_f under the same wrapper.
**Violation.** claims_check.py reaching spec_check.py at run time, by an import through a `sys.path` edit, a
subprocess call or a runpy load, or by `os.system`, `os.popen` or a name built at run time: the truth-telling
skill would stop working alone (PIPELINE.md step 8: "`truth-telling` and `execute` keep working alone"), and
C-CKS-03 would compare spec_check.py with itself.
**B_f.** Planted in scratch copies of the built file: a `sys.path` insert of the pipeline scripts folder plus
`import spec_check` → (a) (the isolated copy finds no module) and (b); a `subprocess.run` of spec_check.py →
(a) and (b); `importlib.import_module("spec_check")` inside a `try` with a fall-back to its own reading → (b);
`os.system(<interpreter> <path ending "spec_" + "check.py">)` inside a `try`, and `getattr(os, "po" +
"pen")(<the same command>).read()` inside a `try` → (d) only (both pass (a) and (b)). The descriptor row
`d_audit` holds four small scripts that the wrapper must catch, each with the event its name starts with:
`os.system("true")` (`os.system`); `getattr(os, "po" + "pen")("true").read()` (`subprocess.Popen`); an `open` of
`/nonexistent/spec_` + `check.py` inside a `try` (`open `); `__import__("spec_" + "check")` inside a `try`
(`import `). A watch that sees none of them cannot say no.
**Known-good.** The reference build passes (b) today: it imports `__future__`, argparse, fnmatch, hashlib, json,
os, re and sys, calls none of the four, and holds no constant with `spec_check`.
**Mutants.** As B_f. Recorded red at review (§3.1): the `sys.path` insert plus `import spec_check`, and an
`importlib` load of the script, both bare → (a) on B, G and P, (b) and (d) (the isolated copy finds no module);
each of those two and a `subprocess.run` of the script, inside a `try` that falls back to the build's own reading
→ (b) and (d), never (a) (the isolated copy falls back and prints the same bytes); the `os.system` start and the
`getattr(os, "po" + "pen")` start under a built name → (d) on P and on B, and nowhere else: both passed every
test before `d_audit` existed.
**Tautology.** (a) compares the build with itself on purpose: this claim is about independence from the tree,
and C-CKS-02 to C-CKS-11 hold correctness. A build that tries spec_check.py and falls back to its own reading
passes (a) and fails (b) when it spells the name out, and fails (d) whatever the spelling. (d) reads the
process, not the text, and the four planted scripts prove that the hook sees each route.
**Today.** (b) holds; (a) and (d) read red (the runs with `--spec` exit 2 on both sides).

#### C-CKS-14 · A run changes nothing, reads no output of its own, and repeats byte for byte
**Predicate.**
- (a) Read-only: for every run with `--spec`, a snapshot of R, of the working directory, of the spec's
  folder and of an empty sandbox folder (every path with its type, size, mode, mtime_ns and sha256) taken
  before equals the one taken after, except the `--map-out` file, which the tests place outside R. The run
  starts with `TMPDIR`, `TMP`, `TEMP`, `HOME`, `XDG_CACHE_HOME`, `XDG_CONFIG_HOME` and `XDG_DATA_HOME` all
  aimed at the sandbox, so a cache, lock or trace dropped in a temp, home or cache folder reads as a change.
  A refused run leaves `--map-out` as it was (C-CKS-04 (c)).
- (b) Deterministic: MANY run three times (three processes, so three string-hash seeds) prints the same stdout
  and map, byte for byte; a run from another working directory with the same absolute arguments prints the
  same bytes.
- (c) The map is never read: P run with `--map-out M`, then M overwritten with `{not json`, then P run again →
  the second run's stdout, exit code and M equal the first's. A well-formed old map is no input either (row
  `c_stale_map`): M overwritten with the first run's map, now with C-V-01's `covers` widened to both
  requirements and C-V-02's title changed, once with its `hash` and `report.map_hash` left as they were (the
  old hash equals the new one) and once with both recomputed so that the stale map verifies, then P run again →
  the second run's stdout, exit code and M equal the first's: nothing of the old map is merged in or kept, and
  no write is skipped because the old hash matches.
- (d) Merge-safety: claims split over several files count together, and their order moves no edge: T, and T
  with `--claims` y then x, give the same `covered_by`, `uncovered_requirements`, `unknown_covers` and
  `claims_without_covers`; only `sources` and `unpinned_spec` follow `--claims` order. Output depends on the
  named files and arguments alone, never on a cache or an earlier run, so a cleanly merged branch re-runs to
  the merged truth, and a map merged by hand fails its own hash (C-CKS-11 (e)).
- (e) No absolute path in the stdout or map of a run that exits 0 or 1: neither holds the text of R or of the
  working directory.

**Scope.** Every run with `--spec`.
**Evidence.** E1 + E3, and file-system snapshots taken by the test.
**Check.** Snapshots of R, of the working directory, of the spec's folder and of the sandbox around each run.
MANY runs three times and once more from another folder; P runs twice around a corrupted map and twice more
around a stale valid one (hash kept, hash recomputed); T runs in both `--claims` orders; stdout and map are
searched, as bytes, for R and for the working directory.
**Violation.** A cache, lock or temporary file left under R, beside the spec, or in a temp, home or cache
folder; a map read back to "keep" edges, to merge them or to skip a write; set or dict order leaking into the
output; absolute paths making two checkouts disagree.
**B_f.** MANY: twelve claims and twelve unknown tokens make a set-order leak show in three runs with high odds;
(c)'s corrupt map and its stale valid map (`c_stale_map`).
**Known-good.** P.
**B_o.** C-CKS-12 (a) runs in place on the plugin tree: a snapshot of the plugin's `docs/specs/` and `skills/`
taken before and after those runs must be equal.
**Mutants.** `unknown_covers` lists in set order → (b); a `.claims-cache.json` written beside the claims file →
(a); the old map read and merged → (c); an absolute `spec.path` → (e). Added at review (§3.1): a cache file
written into the temp folder → (a) on every base it runs (the sandbox); a well-formed old map merged in → (c)
`c_stale_map`; the write skipped when the old map's hash equals the new one → (c) `c_stale_map`.
**Tautology.** (b) can make an order leak likely to show, never prove its absence; the sorted-order rows of
C-CKS-11 (d) check the order itself.
**Today.** exit 2 for every `--spec` run: (a)–(e) read red, since each needs a run that exits 0 or 1.

---

## 2 · Loophole register (how a build could fake green, and which claim stops it)

| # | Fake-green route | Stopped by |
|---|---|---|
| 1 | Switch the new checks on without the flag, or always print `spec` | C-CKS-01 (a), (b) |
| 2 | Change an old finding or count only when `--spec` is given | C-CKS-01 (c) |
| 3 | Read requirement ids more loosely (any `R-` token, prose, fenced headers, near misses), so more look defined or covered | C-CKS-02, C-CKS-03 |
| 4 | Read ids more strictly (level 2 only, ASCII blanks, LF only), so requirements drop out of Q and their gaps vanish | C-CKS-02 rows d, g, h, n, u, x, y; C-CKS-03 |
| 5 | Treat an id-less or binary spec as "nothing to cover" and exit 0 | C-CKS-02 rows ba–bh; C-CKS-10 (c) |
| 6 | Import or call spec_check.py, so parity compares one reader with itself | C-CKS-13 (b); C-CKS-03 (isolated copy) |
| 7 | Aim the parity test at another pair of scripts through an environment variable or argument | C-CKS-03 (scripts found from the test's own path) |
| 8 | Let a later `--spec` win, or read a relative value against `--root` or the claims folder | C-CKS-04 (a), (b) |
| 9 | Answer a bad spec with findings and exit 1, or write a map on refusal | C-CKS-04 (c) |
| 10 | Count a misspelled, indented, quoted, bold or back-quoted Covers line | C-CKS-05 05i–05r2 |
| 11 | Count a Covers line inside a fence | C-CKS-05 05ai, 05ak |
| 12 | Lend a Covers line outside every section to the claim above or below it | C-CKS-05 05am, 05an; C-CKS-06 06e, 06f |
| 13 | Let a section run on into the next claims file | T (line 1 of y-claims.md); C-CKS-09 09q |
| 14 | Let a block run past a blank line, a header or a definition | C-CKS-05 05w–05y, 05aa, 05ah |
| 15 | Read only the first line of a wrapped Covers block | C-CKS-05 05u, 05v, 05z; C-CKS-12 (a), (b5) |
| 16 | Read only the first id on a line, or stop at a parenthesis | C-CKS-05 05d–05g, 05ay; C-CKS-07 07b–07j |
| 17 | Count an id in a claim's title or prose as coverage | C-CKS-05 05ah2; C-CKS-06 05ah2, 06e |
| 18 | Drop near-miss tokens in silence | C-CKS-07 07c–07h, 07k, 07r |
| 19 | Drop strict ids the spec does not define | C-CKS-07 07b, 07i, 07j, 07n |
| 20 | Leave uncovered requirements out of `covered_by`, hiding the gap by omission | C-CKS-11 (a) on U |
| 21 | Exempt claims with no Covers line, or claims defined by a table row | C-CKS-08 B, 05at |
| 22 | Print one fixed reason for every claim without an edge | C-CKS-08 B |
| 23 | Accept any pin that has the spec's file name or its hash | C-CKS-09 09h, 09i, 09j, 09p |
| 24 | Accept one claims file's pin for all of them | C-CKS-09 09q |
| 25 | Mute drift because the pin names the spec | C-CKS-09 09h, 09v |
| 26 | Compute `ok` before the new findings, or skip them under `--no-fixtures` | C-CKS-10 (a) |
| 27 | Print a ratio ("96% covered") that a gate reads as green | C-CKS-10 (c); C-CKS-11 (a) |
| 28 | Leave `spec` or `covers` out of the hash, so a hand edit still verifies | C-CKS-11 (e) |
| 29 | Hash decoded text, so a byte change in the spec goes unseen | C-CKS-11 11c, 11d |
| 30 | Edit the real docs, the tests or the fixtures to fit the build | C-CKS-01 (e), (f); C-CKS-12 (narrow oracle) |
| 31 | Keep state (a cache, the old map) and read it back | C-CKS-14 (a), (c) |
| 32 | Lean on hash-seed order that happens to pass one run | C-CKS-14 (b); C-CKS-11 (d) |
| 33 | Key the build to the fixtures (`R-V-`, `x-spec.md`, line numbers) | 0.10 variants |
| 34 | Pass by crashing: exit 2 or a traceback read as "refused as expected" | 0.10 missing-script trap; exact `error` texts in C-CKS-02 and C-CKS-04 |
| 35 | Residual: a negated mention in a Covers block (`not R-V-01`) still counts as an edge | open by design: a Covers block names exactly what its claim covers (0.5); 07r shows a negated near miss surfacing as unknown |
| 36 | Residual: a narrow `--id-pattern` turns another area's definition lines into prose, so their Covers lines join the claim above (05au) | open by design: each doc's map run passes its own area; spec runs should use the area of the doc's claims |
| 37 | Cut a Covers block short at a list item, a star item, a quote line or a table row glued under it, or at an indented line | C-CKS-05 05az, 05ba, 05bb, 05bc, 05be |
| 38 | Read an indented `###` line as a header, so it ends a block or a section | C-CKS-05 05bf, 05bg |
| 39 | Let text inside a tilde fence, inside an indented fence, or on a fence marker line itself join a block | C-CKS-05 05bh, 05bi, 05bj |
| 40 | Ignore a fenced definition line, so it ends no section and the Covers line below it goes to the claim above | C-CKS-05 05al, 05al2 |
| 41 | Expand a range (`R-V-01..02`) into the ids between its ends | C-CKS-05 05g, 05g2 |
| 42 | Keep U+FEFF in front of line 1 of a claims file, so a definition on line 1 reads as prose | C-CKS-05 05bd |
| 43 | List the keys of `unknown_covers` or `claims_without_covers`, or the claims under one key, in the order met (set order or insertion order) | C-CKS-07 07s, 07t; C-CKS-08 08e, 08f; C-CKS-11 (d) |
| 44 | Reach spec_check.py with a name built at run time, through `os.system`, `os.popen` or `getattr(os, "po" + "pen")`, inside a `try`: no forbidden import, no string with the full name, same bytes | C-CKS-13 (d) |
| 45 | Merge a well-formed old map into the new one, or skip the write because the old hash equals the new one | C-CKS-14 (c), row `c_stale_map` |
| 46 | Drop a file in the temp, home or cache folder (a cache, a lock, a trace); drop a descriptor row's `variants` flag so the variant run vanishes | C-CKS-14 (a) sandbox; the `variants` guard (0.10) |

---

## 3 · Mutation sweep for the tests author (R18)

Recorded at t_fix with a scratch prototype of these claims (`--spec` added to a copy of the reference build;
never committed). Without `--spec` the prototype was byte-identical to the reference build on G, S, P, B, U,
K, W, N, T and MANY. Each mutant below was planted in a scratch copy of the prototype or of spec_check.py, and
every one turned at least the rows named red; 0 of these survived (§3.1 records the review's own sweep, where
some did).

**Spec reading** (parity harness over Table 0.2, the filesystem rows and the real specs; C-CKS-02, C-CKS-03):

| Mutant | Rows that turned red |
|---|---|
| lines from `splitlines()` | g, v, w, x, bh |
| universal newlines | v, x, bh |
| `utf-8-sig` decode (byte-order mark dropped) | s, bg |
| fences ignored | o, p, q, r, bf |
| ASCII-only blank after the hashes | g, w, x, y |
| one digit allowed | j, bf |
| no look-ahead after the digits | i, j |
| no strip of leading `*`, `_`, back-quote | i |
| ids sorted | b, k |
| no de-duplication | c |
| `errors="ignore"` | y |
| `latin-1` decode | g, w, y |
| 4096-byte binary probe | ba |
| no binary check | ba, bb, bc |
| `re.I` on the id | j, bf |
| `\d` for the digits | j |
| `[^\W_]` for the area | j |
| back-quote fences only | o, p |
| fence marker at column 0 only | o |
| HTML comments made inert | n |
| `spec_missing` renamed | nope, dangling, afile, the empty string |
| a folder answered `spec_unreadable` | adir, afifo, `/dev/null` |
| zero ids accepted | bd, be, bf, bg, bh |
| `EMBED_R.search` on the header text | l, y, bf |
| leading blanks allowed before the hashes | f, m |
| spec_check.py: one digit allowed | j, bf |
| spec_check.py: no fences | o, p, q, r, bf |
| spec_check.py: 16384-byte probe | aa |

**Covers, sections and pins** (the 82 rows of C-CKS-05 to C-CKS-09):

| Mutant | Rows that turned red |
|---|---|
| `covers:` in any case | 05i, 05j |
| leading blanks allowed | 05k |
| bold allowed | 05l |
| one-line blocks | 05u, 05v, 05z |
| no stop at a blank line | 05w, 05x, 05y |
| ASCII-only blank lines | 05y |
| no stop at a header | 05aa |
| any header ends a section | 05ab |
| only definitions end a section | 05ac, 05ad, 05ae, 05an |
| fenced Covers lines count | 05ai, 05ak |
| a fenced header ends a section | 05aj |
| fence-blind reading everywhere | 05ai, 05aj, 05ak |
| strict tokens only | 07c–07h, 07k, 07r, 08d |
| first token only | 05e, 05f, 05g, 05ay, 07b–07j, 07n, 07o, 07r |
| tokens before a parenthesis only | 05d, 05f, 07r |
| strict ids outside Q dropped | 07b, 07i, 07j, 07n, 07o, 08c |
| the two reasons swapped | 05i–05r2, 05ai, 05at, 08b |
| table-row claims exempt | 05at |
| pin by base name | 09j |
| pin by hash | 09h, 09i, 09j, 09p |
| pin by path string | 09c, 09d |
| pin needing a matching hash | 09h |
| `ok` computed before the new findings | every row with a new finding |
| no section for bold definitions | 05ae, 05an |
| header levels off by one | 05ad |

The variant rule of 0.10 ran over the same 82 rows with six seeds: no difference. **For the tests author to
run on the build** (not recorded, since they need the tests): the mutants of C-CKS-01 (planted in a copy of the
reference build), C-CKS-04 (argument handling), C-CKS-11, C-CKS-13 and C-CKS-14; pin by path string on 09k to
09m; one pin for all files on 09q; a section run on across files on T. A mutant that survives is a missing
case: add one, never drop the mutant.

### 3.1 Review sweep (a second model, run on the tests of `truth/claims-check-spec-tests` at 327fde1)

The review planted faults again, this time to test the tests: 153 faults, one per run, each in a scratch copy of
the prototype or of spec_check.py (never committed), each run against the whole suite (432 tests when the sweep
began). 130 turned at least one test red. 23 passed every test: 20 real, 2 equivalent, 1 bad. §3's "0 survived"
and "82 rows" describe the claims author's own sweep and stay true for it; those mutants never met the faults below.

**The 20 real survivors, and the rows that turn each one red now:**

| Planted fault (its name in the sweep) | Rows red now |
|---|---|
| a block ends at a list item, a star item, a table row or a quote line (`blk_stop_at_list_item`) | 05az, 05ba, 05bb, 05bc |
| a block ends at a second `Covers:` line or at a `-` item (`blk_stop_at_covers`) | 05az (the `-` half; see below) |
| a block ends at an indented line (`blk_stop_at_indented`) | 05be, 05bg |
| an indented `###` line read as a header, for blocks and sections (`hdr_indent_all`), for sections only (`hdr_indent_section_only`), for blocks only (`hdr_indent_block_only`) | 05bf, 05bg; 05bf, 05bg; 05bg |
| tilde fences not inert (`inert_tilde_off_cs`) | 05bh |
| a fence marker read at column 0 only (`inert_lstrip_off_cs`) | 05bi |
| the fence marker line itself live (`fence_line_live_cs`) | 05bj |
| a fenced definition ending no section above it (`sec_inert_def_not_end`), or counting as nothing (`def_inert_ignored`) | 05al2 |
| `R-V-01..02` expanded to the ids between its ends (`tok_range_expand`) | 05g2 |
| U+FEFF kept in front of line 1 of a claims file (`cc_bom_kept`) | 05bd |
| the keys of `unknown_covers` in the order met (`unk_set_order`) | 07s |
| the keys of `claims_without_covers` in definition order (`cwc_unsorted`) | 08e, 08f |
| a cache file in the temp folder (`cache_in_tmp`) | C-CKS-14 (a) on 05a, 09k, 09q, B and MANY |
| a well-formed old map merged into the new one (`map_merge_valid`); the write skipped when the old map's hash equals the new one (`map_skip_if_same_hash`) | C-CKS-14 (c), `c_stale_map` |
| `os.system`, or `getattr(os, "po" + "pen")`, starting spec_check.py under a built name (`m13_ossystem_concat`, `m13_popen_getattr`) | C-CKS-13 (d) on P and B, `d_audit` |

**The 3 that need no row.** `pin_samefile_no_isfile` (the same-file test without the regular-file test before it:
a path that is no file cannot be the same file as a regular spec) and `sc_cr_kept` (a trailing carriage return
kept: no header and no id pattern reads it differently) change no output. `tok_one_digit_strict` changed code the
build never reads, a bad mutant; `cc_strict_one_digit` plants the same fault where the build reads it, and the 432
tests already killed it (rows j and bf of Table 0.2, as for "one digit allowed" in the first table). The first half
of `blk_stop_at_covers` (a block ending at a second `Covers:` line) changes no output either, since the next block
adds to the same claim's edges; its second half, the `-` item, sits in the table above.

**Second pass: kills by luck.** The tests run the build under `python3 -I`, which keeps string-hash randomization
on, so a list built from a set comes out sorted by luck: in half of the runs for two elements. `unk_value_unsorted`
(the claims under one `unknown_covers` key in set order) turned red in the 432 tests through one two-claim row,
07n-variant, so it passed in about half of the runs; `cwc_unsorted` would have done the same under row 08e, which
holds two claims. Rows 07t and 08f hold nine and seven entries defined out of order, so a leak passes them by a
chance near 1 in 9! or 1 in 7!. Four more leaks, planted to look for gaps of the same kind, read red too:
`unc_set_order` (`uncovered_requirements`; 16 tests), `cwc_set_order` (10), `unk_keys_set_order` (18) and
`covby_keys_set_order` (the keys of `covered_by`, whose order 0.8 leaves open: only the byte-for-byte repeat of
C-CKS-14 (b) on MANY reads it). The kill counts of these set-order faults vary with the hash seed, but three
do not: planted and run 12 times each, `unk_value_unsorted` read red on 07t, `cwc_unsorted` on 08f and
`covby_keys_set_order` on the MANY repeat in 12 of 12 runs. The bare forms of C-CKS-13's reach (a
`sys.path` insert plus `import spec_check`, and an `importlib` load: `m13_syspath_import_bare`,
`m13_importlib_bare`) read red in (a) on B, G and P, in (b) and (d), and in five C-CKS-03 checks.

**Variants flag.** Rows of C-CKS-05 to C-CKS-11 that sit on a variant base must say `variants: true` (0.10); a row
that lost the flag ran once and said nothing. `cks_case` now refuses such a row: with the flag dropped from 05az the
run stops on an AssertionError that says the row "must say `variants: true` (0.10)".

**Tally.** 159 faults in all (153 above and 6 of the second pass); 156 turned a test red and 3 did not, the three
of "The 3 that need no row". The suite now holds 470 tests.

---

## 4 · Out of scope
- PIPELINE.md's standards-gap rows 1 (Method tag) and 7 (two levels): non-goals of this step.
- Wiring `--spec` into the workflow's claim phase or into a gate, and the ledger link INV-M1 also names ("the
  shipped-commit link"): later steps. A report without `spec` says nothing about M1; a consumer must pass the
  flag.
- Regenerating any committed map, this doc's own included: the workflow's job (§6).
- Ranges (`R-V-01..05` names R-V-01 only) and negation inside Covers blocks (§2 row 35).
- More than one spec per run (`--spec` stays single, C-CKS-04 (a)).
- Spec validity beyond requirement ids (elements, Pass/fail lines, Non-goals): spec_check.py's job.
- Fence-aware definition and pin scans: both stay fence-blind as today (changing them would break C-CKS-01).
- "Did you mean" labels for near misses; a finding for Covers lines outside every section (they count for
  nothing, §2 row 12).
- stderr text; argparse's abbreviations (`--spe` reaches `--spec` as argparse allows); files that change while
  a run reads them; a crash, which stays as today (exit 1 with a traceback and no JSON); the same claims file
  given twice.
- Tenant and user isolation: a local, single-user command holds no tenants. The analog is claimed: one claims
  file's pin never pins another (C-CKS-09 09q) and a section never crosses files (T).
- Idempotency of stored data: the script stores nothing; run-to-run sameness is C-CKS-14.
- Element ids (`E-…`) and design docs: spec_check.py's job.
- This doc's own claims map runs without `--spec`: its source is a change request (PIPELINE.md build step 3),
  not a `*-spec.md`, so its claims hold no Covers lines.

---

## 5 · Open questions for the owner (each with the recommended default these claims assume)
1. **Q1 · Covers block: a paragraph or one physical line?** Default: the paragraph, up to the first blank,
   inert or header line (0.5). Under the one-line rule gate-phase-claims.md would lose 11 of its 91 edges (on 9
   continuation lines) with no finding to show it.
2. **Q2 · Spec pin: in every claims file, or once across all of them?** Default: every file (0.7; C-CKS-09
   09q). The once-across reading lets a split-out file drift from the spec unseen.
3. **Q3 · Fences in claims files: inert for Covers lines and section ends, or fence-blind like today's
   definition scan?** Default: inert (0.4, 0.5), so an example inside a fence never counts as coverage.
   Definition and pin scans stay fence-blind (C-CKS-01).
4. **Q4 · Near-miss tokens in `unknown_covers`?** Default: yes (C-CKS-07), so a typo such as `R-GATE-1` surfaces
   beside the requirement it leaves uncovered.
5. **Q5 · Claims defined by a table row: `no_covers_line`, or exempt?** Default: `no_covers_line` (C-CKS-08,
   05at). Exempting them would let a claim enter through a table and trace to nothing.

---

## 6 · Fixture file convention and the claims map
- **One descriptor per claim** at `fixtures/known-bad/C-CKS-NN.json`, in the house style of
  claims-check-claims.md §6: `{"claim": "C-CKS-NN", "cases": [{"name": "<row>", "why": "...", "base": "P" |
  "B" | "U" | "K" | "W" | "N" | "T" | "MANY" | "Z" | "G" | "S", "claims": [{"path": "docs/x-claims.md",
  "text": "<full text>"}], "files": {"<path>": "<text>" | null | {"dir": true} | {"symlink": "<target>"} |
  {"hardlink": "<target>"} | {"fifo": true} | {"mode": "000"}}, "spec": "<path>" | null, "spec_b64": "<base64
  of the bytes>" | null, "argv_extra": [], "cwd": null | "root" | "docs" | "elsewhere", "variants": true |
  false, "expect_exit": 1, "expect": {<the whole report but map_hash>} | {"stdout": "<exact text>"}, "today":
  {"exit": 2, "stdout": ""}}]}`. `null` in `files` deletes a file. Texts carry the placeholders `{PIN}`,
  `{SPEC_PIN}`, `{SPEC_PIN_UPPER}`, `{SPEC_PIN[:12]}`, `{ROOT}` and `{ABS}`, filled at run time after the
  variant transform; a fixture never holds an absolute path of any machine. Table 0.2 rows travel as
  `spec_b64`, so their bytes survive JSON. Every case carries a non-empty `why`, and `today` records what the
  reference build printed (the red-today proof).
- **Lone surrogates** stand for raw undecodable bytes in texts, as claims-check-claims.md §6 sets out (row
  05ax's byte 0xFF is `\udcff`, written with `surrogateescape`).
- **Rows-listed guard.** The tests name each descriptor's rows in a list (`CKS_ROWS`); a descriptor row the
  list lacks, or a listed row the descriptor lacks, reads red, so no row can sit unread (R10: no silent skip).
- **Variants-flag guard.** A row of C-CKS-05 to C-CKS-11 on a base of 0.10 (P, B, U, K, W, N or T) must say
  `"variants": true`; the base run asserts it. Without the guard a descriptor edit that drops the flag would
  keep the base run green and silently remove the variant run (T12) that catches a build keyed to the fixture.
- **Test ids.** Every new test cites its claim in its docstring as `@claim C-CKS-NN`. Claim ids inside the
  fixtures use the invented areas of 0.9 (`C-V-NN`, `C-M-NN`), never `C-CKS` and never a near miss of it.
- **Shared helpers.** `test_claims_check_spec.py` imports the `repo` fixture and the helpers of
  `test_claims_check.py`, as `test_claims_check_r2.py` does, and never copies them; the parity test builds its
  own Z roots.
- **The claims map** comes from the workflow, run from the plugin root: `python3 -I
  skills/truth-telling/scripts/claims_check.py --root . --claims docs/specs/claims-check-spec-claims.md --tests
  skills/truth-telling/scripts/test_claims_check_spec.py --tests
  skills/pipeline/scripts/test_claims_check_spec_parity.py --fixtures fixtures/known-bad --id-pattern
  'C-CKS-[0-9]+' --map-out docs/specs/claims-check-spec-claims-map.json`. Before the tests exist it reports the
  14 claims as orphans without known-bad files (exit 1, expected). The fixtures folder is shared, so without
  `--id-pattern` the other families' descriptors read as `unknown_ids`.
