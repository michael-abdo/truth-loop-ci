# Spec-check claims — the Spec box gate (truth-loop v2, build step 2)

> source: ../../PIPELINE.md sha256:dffda16d6f620801247306596742f27e1280ebd6f9540cb9d05b5ef6939235e8

Written against `PIPELINE.md` → stage table row "Agents · Spec", "Spec vs claim vs test", "The build
packet", and "Build order (v2)" step 2 (`spec_check.py`: requirement ids `R-<AREA>-NN`, non-goals, open
questions, element ids cited, one human-verifiable pass/fail per element). The doctrine behind the
method: `skills/truth-telling/references/TRUTH-TELLING-DESIGN.md` (R1 fail closed, R6 known-bad, R7 exact
predicate, R9 scope never from the claimant, R13 no retry-to-green, R17 oracle independence, R18 mutants).

Scope: `skills/pipeline/scripts/spec_check.py` (built after these claims; before it existed every test below
read RED, and the trap in 0.6 keeps a missing script red).
Tests: `skills/pipeline/scripts/test_spec_check.py`. Known-bad fixtures: `fixtures/known-bad/C-SPEC-NN.<ext>`.
Downstream consumer: build step 3, `claims_check --spec` (every requirement ↔ ≥1 claim) reads `requirement_ids`.

CLI (the only accepted shape):

```
python3 -I spec_check.py --spec <markdown spec file> [--design <design doc> [--design <design doc> ...]]
```

`--spec` takes exactly one file; a second `--spec` is refused, never "first wins" or "last wins". `--design`
repeats, one file per flag. No other flag exists (C-SPEC-15). A command line the parser refuses, and a
`-h`/`--help` run, exit 2 with usage text and no JSON object: such a run checked nothing, so it never exits 0
and never prints `"ok": true` (open question Q7). The JSON contract of 0.4 covers every run past argument
parsing.

---

## 0. Shared definitions (every claim below uses these words with exactly these meanings)

### 0.1 Reading a file
- A file is **unreadable** when it is not a regular file (missing, a directory, a dangling link), when
  opening or reading it raises, or when its first 8192 bytes hold a NUL byte (`\0`, "binary").
- A readable file is decoded as UTF-8 with undecodable bytes replaced; lines split on `\n`, a trailing
  `\r` stripped; line numbers start at 1.
- **Inert lines:** a line whose first non-space characters are ``` (three backticks) or `~~~` toggles
  fence state. Fence lines and every line inside a fence are inert: never a header, entry, citation,
  default, marker or pass/fail line (Q4: fenced code ignored). Fence state resets at end of file.

### 0.2 Headers and ids
- **Header:** a non-inert line matching `^(#{1,6})\s+(.*\S)\s*$`; level = number of `#`; T = the text
  after the hashes with leading `*`, `_` and backtick characters removed.
- `STRICT_R` = `^R-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])` applied to T. A header whose T matches = a
  **requirement definition**; the id = the matched substring. The same id matched by two headers =
  **duplicate**.
- `LOOSE_R` = `^(?:r|req)[-_][A-Za-z0-9_]+[-_][0-9]+`, case-insensitive, applied to T. A header whose T
  matches `LOOSE_R` but not `STRICT_R` = a **malformed requirement id** (examples: `R-acme-01`,
  `R-ACME-1`, `R_ACME_01`, `r-ACME-01`, `REQ-ACME-01`, `R-ACME-01-02`, `R-ACME-01a`).
- `EMBED_R` = `(?<![A-Za-z0-9_-])R-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])`, searched anywhere in T. A
  header that is no requirement definition, no `LOOSE_R` match and no section header (0.3) but holds an
  `EMBED_R` match (`#### Requirement R-ACME-02 · …`, `### Notes for R-ACME-01`) = a **malformed requirement
  id** too, detail = the first embedded id: a word before the id never makes a requirement drop out
  silently (open question Q6). Precedence, first match wins: `STRICT_R`, then `LOOSE_R`, then section
  header, then `EMBED_R`; a header that matches none of these (`## Requirements`, `## R-value table`,
  `## Requirement one`) is a plain header.
- `STRICT_E` = `^E-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])` on T of a header **in a design doc** = an
  **element definition**. `LOOSE_E` = `^(?:e|el|elem|element)[-_][A-Za-z0-9_]+[-_][0-9]+`,
  case-insensitive; `LOOSE_E` without `STRICT_E` = a **malformed element id**. Element headers inside
  the spec define nothing (C-SPEC-06).
- Only headers define ids. An id in body text, a table cell, a bold run or a list item defines nothing.
- `CITE_E` = `(?<![A-Za-z0-9_-])E-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])`: every match on a non-inert
  line of a requirement block (header line included) = an **element citation**.

### 0.3 Blocks and sections
- **Section header:** a header whose T matches `^non[- ]?goals\b` (Non-goals) or `^open[- ]?questions\b`
  (Open questions), case-insensitive. Any other spelling (`Out of scope`, `Questions`, `Non-objectives`)
  is a plain header (open question Q4).
- **Requirement block:** the requirement header line through the line before the next header that is
  (a) of level ≤ the requirement header's level, or (b) a requirement definition or malformed
  requirement header of any level, or (c) a section header of any level; else end of file.
- **Section body:** the lines after a section header through the line before the next header of level ≤
  the section's level, or the next requirement definition, malformed requirement header or section
  header of any level; else end of file. Deeper plain headers stay inside the body.
- **Per block:** the citation, element-existence and pass/fail checks (C-SPEC-05, 06, 08) run once per
  requirement block; a duplicated id yields one block per header, each checked on its own. Lines that
  belong to no block and no section body (for example the lines under a malformed header) count for
  nothing.
- **List item:** a non-inert body line matching `^(\s*)(?:[-*+]|\d+[.)])\s+(\S.*)$`; indent = length of
  the leading whitespace (a tab counts 4). **Top-level indent** = the indent of the first list item in
  the section body. A **top-level item** = a list item with indent ≤ top-level indent. Lines after a
  top-level item up to the next top-level item (or the end of the body) = its **continuation**.
- `NONE_RX` = `^\W*(?:none|n/?a)\b` (case-insensitive). `PLACEHOLDER_RX` = `^\W*(?:tbd|tba|todo)\b` or
  `^\W*(?:\?+|…|\.{3})\W*$` (case-insensitive).
- **Non-goal entry:** a top-level item of a Non-goals body whose text matches neither `NONE_RX` nor
  `PLACEHOLDER_RX`.
- **Question:** a top-level item of an Open-questions body whose text does not match `NONE_RX`. Its
  **text block** = its line plus its continuation. **Default:** the first match in the text block of
  `\bdefault\b\s*[:=—–-]\s*(.*\S)` (case-insensitive, same line); the captured text must not match
  `PLACEHOLDER_RX`. `default: none` counts as a default.
- **Explicit-empty marker:** any non-inert, non-blank line of an Open-questions body matching `NONE_RX`
  (as a list item or plain text).
- **Pass/fail line:** a non-inert line of a requirement block matching
  `^\s*(?:[-*+]\s+|\d+[.)]\s+)?[*_]*pass\s*/\s*fail[*_]*\s*:[*_]*\s*(.*)$` (case-insensitive). Its
  **content** = the captured text, stripped. Content that is empty or matches `PLACEHOLDER_RX` =
  **placeholder**. The requirement header line never counts as a pass/fail line.

### 0.4 Output contract
One JSON object on stdout (C-SPEC-12), nothing else on stdout; diagnostics go to stderr.

Exit 0 or 1:

```
{"ok": <bool>, "exit": 0|1,
 "spec":   {"path": "<--spec exactly as given>", "sha256": "<64 hex>"},
 "design": [{"path": "<--design exactly as given>", "sha256": "<64 hex>"}, ...],
 "requirement_ids": ["R-ACME-01", ...],          // distinct, order of first definition
 "counts": {"requirements": n, "definitions": n, "non_goals": n, "open_questions": n,
            "elements_defined": n, "elements_cited": n, "findings": n},
 "findings": [{"file": "<path as given>", "line": <int ≥1 or null>, "requirement": "<R- id or null>",
               "code": "<code>", "detail": "<text>"}, ...]}
```

Exit 2: `{"ok": false, "exit": 2, "error": "<token>: <detail>"}` — exactly these three keys (C-SPEC-11,
C-SPEC-12). Error tokens: `spec_missing`, `spec_unreadable`, `spec_binary`, `zero_requirements`,
`design_missing`, `design_unreadable`, `design_binary`, and `internal_error` for any exception none of
the others names (C-SPEC-16 (e)).

Finding codes (closed set; `requirement` null unless stated; `file` = the spec unless stated):

| code | when | line | requirement |
|---|---|---|---|
| `malformed_id` | header matches `LOOSE_R` not `STRICT_R`, or only `EMBED_R` (spec); or `LOOSE_E` not `STRICT_E` (design doc, `file` = that doc) | that header | null, detail = T up to first whitespace; for an `EMBED_R` header, the embedded id |
| `duplicate_id` | a requirement id defined by a 2nd, 3rd… header | each later header | the id |
| `missing_non_goals` | no Non-goals section header | null | null |
| `empty_non_goals` | Non-goals present, zero non-goal entries (union over duplicate sections) | the first Non-goals header | null |
| `missing_open_questions` | no Open-questions section header | null | null |
| `empty_open_questions` | Open questions present, zero questions, no explicit-empty marker | the first Open-questions header | null |
| `question_without_default` | a question with no default or a placeholder default | the question's item line | null, detail = the question text |
| `duplicate_section` | a 2nd Non-goals or Open-questions header | each later header | null, detail = the canonical name `Non-goals` or `Open questions`, whatever the header's spelling |
| `no_element_cited` | a requirement block with zero element citations | the requirement header | the id |
| `unknown_element` | a cited element id not defined in any design doc, one per (requirement block, element id) | first line of that block citing the id | the block's id, detail = element id |
| `uncited_element` | a defined element cited by no requirement (`file` = the design doc) | the element header | null, detail = element id |
| `no_design_docs` | `--design` absent from the command line | null | null |
| `no_pass_fail` | a requirement block with zero pass/fail lines | the requirement header | the id |
| `multiple_pass_fail` | a 2nd, 3rd… pass/fail line in one block | each extra line | the id |
| `placeholder_pass_fail` | a pass/fail line's content is a placeholder: each such line, the first or a later one | that line | the id |

Findings sort by `(file_rank, line or 0, code, detail)` where file_rank = 0 for the spec and 1+i for the
i-th `--design` path. Counts are plain integers; the output holds no ratio, percentage or verdict text
other than `ok`.

### 0.5 Baseline fixtures (every B_f below = this pair with one change)
`G_spec` (18 lines; line numbers in the claims refer to this text):

```markdown
# Acme totals page — spec

## Requirements

#### R-ACME-01 · Totals card shows the month sum
Elements: E-ACME-01
The card sums the `amount` column for the picked month.
Pass/fail: open /totals; the card number equals the month report's sum for the same month.

#### R-ACME-02 · Empty month shows "no data"
Elements: E-ACME-01, E-ACME-02
Pass/fail: pick a month with zero rows; the card reads "no data", never 0.

## Non-goals
- Export to spreadsheet.

## Open questions
- Which months appear in the picker? Default: the last 12.
```

`G_design` (7 lines):

```markdown
# Acme totals page — design

#### E-ACME-01 · Totals card
Cites decision D-ACME-01.

#### E-ACME-02 · Empty state
Cites decision D-ACME-01.
```

`spec_check.py --spec G_spec --design G_design` → exit 0, `requirement_ids` = `["R-ACME-01", "R-ACME-02"]`,
`counts` = `{requirements 2, definitions 2, non_goals 1, open_questions 1, elements_defined 2,
elements_cited 2, findings 0}`, `findings` = `[]`. The test suite asserts this green baseline first; a
B_f that stays green against a baseline that was never green proves nothing (T2).

### 0.6 Evidence floor for every test
Minimum evidence: E1 (exit code) **and** E3 (the stdout JSON, parsed) from a separate `python3 -I`
subprocess started by the test; never `ok` alone, never the exit code alone, never an in-process import
of the script's functions. Oracle (R17): the test computes the expected line numbers, ids and codes from
the fixture text it wrote, and compares; it never reads an expectation back from the script's output.
Independence L2: tests authored before the script by a different agent.

**Whole-list comparison:** every case compares the full `findings` list (code, line, requirement, file,
and detail where the fixture states it) plus the stated `counts` and `requirement_ids`; no case tolerates
an extra finding, so a stray or wrong-line finding next to the expected one reads red.

**Variants (no fixture echo):** every C-SPEC-01…08 case runs a second time with the area `ACME` swapped
for a random uppercase area (`Acme`/`acme` in the same case form) and 1–3 filler lines above each
document's title, drawn per file; every expected line moves by its own file's shift. The seed comes from
`SPEC_CHECK_TEST_SEED` (random when unset) and is printed with the area and shifts, so a red variant
replays. An implementation that hard-codes the fixtures' area or counts lines from the first header reads
red.

**Missing-script trap (T1/T2):** a missing script file makes `python3 -I <missing path>` itself exit 2
with empty stdout. Every exit-2 assertion must also parse stdout as JSON and assert the `error` token, so
a missing script reads RED, never green. Before the script existed every test failed for that reason, the
intended state then (PIPELINE.md I3); the guard stays, so a deleted or renamed script reads red again.

---

## 1. Claims

#### C-SPEC-01 · Requirement ids: strict shape, header-defined, each exactly once
Predicate: `requirement_ids` = the ordered distinct list of ids from requirement definitions (0.2);
`counts.definitions` = the number of requirement-definition headers; `counts.requirements` = the length of
`requirement_ids`; for every id defined by k > 1 headers, exactly k−1 `duplicate_id` findings exist, one
per later header line, each naming the id. Scope: every non-inert header of the spec; body mentions,
bold runs, table cells and fenced examples define nothing. Evidence: E1 + E3 (0.6).
Violation: a duplicated id passes, or appears twice in `requirement_ids`, or a body mention swells the
list. Check: `duplicate_id` with the exact later line; `requirement_ids` deduplicated; `definitions` >
`requirements`.
B_f (fixture `C-SPEC-01`): `G_spec` with line 10 changed to `#### R-ACME-01 · Empty month shows "no
data"` → exit 1; `findings` = exactly one finding, `duplicate_id` `{line: 10, requirement: "R-ACME-01"}`
(both blocks still carry a citation and one pass/fail line, so nothing else fires); `requirement_ids` =
`["R-ACME-01"]`; `counts.definitions` = 2, `counts.requirements` = 1. Second B_f in
the same fixture: `G_spec` with the two requirement headers moved inside a ```markdown fence → zero
definitions → exit 2 `zero_requirements` (a fenced example never defines; C-SPEC-11 owns the exit).
Third: `G_spec` plus the body line `See also R-ACME-03.` under R-ACME-02 → `requirement_ids` still has 2
entries (a mention defines nothing), exit 0.
Fourth: R-ACME-01 defined three times (line 10 changed as in the first B_f, plus `#### R-ACME-01 · Third
copy` and `Elements: E-ACME-02` inserted before line 14) → `duplicate_id` on lines 10 and 14 and
`no_pass_fail` on line 14 (the third block holds no pass/fail line: each block is checked on its own),
`counts.definitions` = 3, `counts.requirements` = 1.
More rows in the same fixture: both requirement headers inside a `~~~` fence, or inside a fence whose
backtick line is indented two spaces → exit 2 `zero_requirements`; R-ACME-02's header at level 5
(`##### R-ACME-02 · …`) still defines and still ends R-ACME-01's block → exit 0; a seven-hash line
`####### R-ACME-03 · …` is no header → defines nothing; `#### **R-ACME-01** · …` defines R-ACME-01
(leading `*` stripped from T) → exit 0; a bold body line `**R-ACME-03** · …` or a table cell
`| R-ACME-03 | … |` defines nothing.
Tautology closed: the test asserts the finding's line and id and the dedup, not only `exit == 1`; the
baseline (0.5) is green first, so the red is the one change.

#### C-SPEC-02 · Near-miss ids never pass silently
Predicate: every spec header matching `LOOSE_R` but not `STRICT_R`, and every spec header whose only
match is `EMBED_R` (0.2 precedence), yields one `malformed_id` finding on that header's line, and the
header defines no requirement; every design-doc header matching `LOOSE_E`
but not `STRICT_E` yields one `malformed_id` finding with `file` = that design doc, and defines no
element. Scope: headers only (0.2); near-misses in body text are not findings (open question Q5).
Evidence: E1 + E3.
Violation: `#### R-acme-01` is skipped as "not a requirement" and the run exits 0 with one fewer
requirement than the author wrote (the id of another shape slipped through, R7).
B_f (fixture `C-SPEC-02`): `G_spec` with line 10 changed to `#### R-acme-02 · Empty month shows "no
data"` → exit 1; `findings` = exactly two entries: `malformed_id` `{file: <spec path>, line: 10,
detail: "R-acme-02"}` and one `uncited_element` for `E-ACME-02` at design line 6 (C-SPEC-07: its only
citation sat under the malformed header, and lines under a malformed header count for nothing);
`requirement_ids` = `["R-ACME-01"]`. Table in the fixture, each a one-line change to line 10, each
expected `malformed_id` at line 10: `R-ACME-2`, `R_ACME_02`, `r-ACME-02`, `REQ-ACME-02`,
`R-ACME-02-01`, `R-ACME-02a`. Design side: `G_design` with line 6 changed to `#### E-acme-02 · Empty
state` → `malformed_id` `{file: <design path>, line: 6}` **and** `unknown_element` for `E-ACME-02` on
spec line 11 (the malformed header defined nothing; the oracle lost the element).
Embedded id (`EMBED_R`, Q6): line 10 → `#### Requirement R-ACME-02 · Empty month shows "no data"` and line 6
→ `Elements: E-ACME-01, E-ACME-02` (both elements stay cited) → exit 1, exactly one finding,
`malformed_id` `{line: 10, detail: "R-ACME-02"}`, `requirement_ids` = `["R-ACME-01"]`. A level-5
`##### R-acme-02 · …` on line 10 still ends R-ACME-01's block → `malformed_id` on line 10 plus
`uncited_element` for `E-ACME-02` at design line 6. Design line 6 → `#### E-ACME-02a · Empty state` →
`malformed_id` `{file: <design path>, line: 6, detail: "E-ACME-02a"}` plus `unknown_element` for
`E-ACME-02` at spec line 11.
Tautology closed: a spec whose only header is `#### R-acme-01` has zero definitions → exit 2, never 0
(C-SPEC-11), so "skip the odd one" cannot green either way.

#### C-SPEC-03 · Non-goals section holds at least one real entry
Predicate: exactly one Non-goals section header exists, and its body (0.3; union over duplicate
sections) holds ≥ 1 non-goal entry; `counts.non_goals` = the number of entries. Scope: top-level list
items only; prose, `- none`, `- N/A`, `- TBD`, `- ?` are not entries. Evidence: E1 + E3.
Violation: a spec with no Non-goals, or a Non-goals section that says only "none", exits 0.
Check: `missing_non_goals` (line null) / `empty_non_goals` (line = header) / `duplicate_section`.
B_f (fixture `C-SPEC-03`): (a) `G_spec` with lines 14–16 deleted → exit 1, one `missing_non_goals`
`{line: null}`; (b) `G_spec` line 15 → `- none` → exit 1, one `empty_non_goals` `{line: 14}`,
`counts.non_goals` = 0; (c) `G_spec` line 15 → `Nothing else is planned.` (prose, no list marker) →
`empty_non_goals` `{line: 14}`; (d) `G_spec` with a second `## Non-goals` header appended as line 19 with
`- Printing.` as line 20 → `duplicate_section` `{line: 19, detail: "Non-goals"}`, `counts.non_goals` = 2.
Body rule rows: (e) `### For this release` inserted before line 15 (a deeper plain header) → the entry
still counts, exit 0; (f) line 15 indented two spaces → still one entry (top-level indent = the first
item's indent); (g) line 15 inside a fence → inert, `empty_non_goals` `{line: 14}`; (h) `## Appendix`
inserted before line 15 (same level) → the body ends there, `empty_non_goals` `{line: 14}`; (i) line 14 →
`## Out of scope` → no section (Q4), `missing_non_goals`; (j) as (d) but the second header spelled
`## Non goals` → `duplicate_section` with detail `Non-goals` (the canonical name, never the header's
spelling); (k) a tab counts 4: under line 15 indented 2 spaces, a tab-indented `- Print preview.` is a
continuation (`counts.non_goals` = 1); under line 15 indented 4 spaces it is a second entry (= 2); (l) line
15 → `- none` and a second Non-goals section holding only `- TBD` → `empty_non_goals` on the **first**
header (line 14) and `duplicate_section` on line 19.
Tautology closed: (b) and (c) kill a "header present ⇒ pass" implementation; (d) kills "first section
only"; (l) kills "anchor on the last section"; the count is asserted as an integer, never "> 0".

#### C-SPEC-04 · Every open question carries a real default; an empty list says so
Predicate: exactly one Open-questions section header exists; every question (0.3) has a default whose
captured text is not a placeholder; when the body holds zero questions, it holds an explicit-empty
marker; `counts.open_questions` = the number of questions. Scope: top-level items; a default may sit on
the question's own line or on any continuation line (nested bullet). Evidence: E1 + E3.
Violation: a question with no default, `Default: TBD`, `Default: ?`, or an Open-questions header with
nothing under it exits 0 (PIPELINE.md: "an empty section must be stated as such, never missing").
Check: `question_without_default` (line = the item line) / `empty_open_questions` (line = header) /
`missing_open_questions` (line null) / `duplicate_section`.
B_f (fixture `C-SPEC-04`): (a) `G_spec` line 18 → `- Which months appear in the picker?` → exit 1, one
`question_without_default` `{line: 18}`; (b) line 18 → `- Which months appear in the picker? Default:
TBD` → `question_without_default` `{line: 18}`; (c) line 18 deleted (header stays as the last line) →
`empty_open_questions` `{line: 17}`; (d) lines 17–18 deleted → `missing_open_questions` `{line: null}`.
Known-good in the same fixture (must stay exit 0): line 18 → `- None.`; line 18 → `None yet.`; line 18 →
`- Which months? ` with line 19 `  - Default: the last 12.` (nested default); line 18 → `- Which
synonyms to accept? default: none` (a literal "none" default is a default).
More rows: (e) line 18 → `- Should the picker default to the current month?` (the word with no `:`, `=` or
dash after it is prose) → `question_without_default` `{line: 18}`; (f) `- Which locale formats the month
name?` appended as line 19 → `question_without_default` on line 19 only (a default belongs to its own
question's text block); (g) line 18 → `- None so far.` plus the same line 19 → the marker excuses only an
empty list, `question_without_default` on line 19; (h) a requirement header with list-marked `- Elements:`
and `- Pass/fail:` lines appended after Open questions → the section ends at that header, the lines belong
to the block, exit 0 with three ids; (i) the same with a malformed `#### R-acme-03 · …` header → the
section still ends there, exactly one finding, `malformed_id` on line 20; (j) line 17 → `## Open questions
for R-ACME-02` stays a section (section names take precedence over `EMBED_R`), exit 0; (k) line 18 → a
fence holding `None.` → no marker, `empty_open_questions` `{line: 17}`; (l) a fenced question without a
default appended → inert, exit 0 with `counts.open_questions` = 1; (m) line 18 → `- Which months appear in
the picker?` with its only `Default: the last 12.` inside a fence on lines 19–21 → a fenced line is no
default, `question_without_default` `{line: 18}`.
Tautology closed: `question_without_default` is asserted on the exact item line; the known-good rows stop
an implementation that fakes red on every question; `counts.open_questions` is asserted as 1 / 0.

#### C-SPEC-05 · Every requirement cites at least one element id
Predicate: for every requirement block, the set of `CITE_E` matches is non-empty; otherwise one
`no_element_cited` finding on the requirement header line naming the id. `counts.elements_cited` = the
number of distinct cited ids across all blocks. Scope: non-inert lines of the block, header included;
`E-acme-01`, `E-ACME-1`, `E-ACME-01a` are not citations. Evidence: E1 + E3.
Violation: a requirement with no design element behind it passes (M1: "every element reaches a
requirement" needs the reverse edge present too).
B_f (fixture `C-SPEC-05`): `G_spec` line 6 → `Elements: none yet` → exit 1, one `no_element_cited`
`{line: 5, requirement: "R-ACME-01"}`; `counts.elements_cited` = 2 (R-ACME-02 still cites both).
Second: line 6 → `Elements: E-acme-01` → the same finding (a near-miss is not a citation). The same
single finding for line 6 → `Elements: E-ACME-01a` (lookahead), `Elements: XE-ACME-01` (lookbehind) and
`Elements: E-ACME-1` (one digit; no `unknown_element` either). A `##### Non-goals` inserted before line 6
ends R-ACME-01's block at any level (0.3 (c)) → exactly three findings: `no_element_cited` and
`no_pass_fail` on line 5, `duplicate_section` on line 15 (the nested header is now the first Non-goals
section, so the original one, moved to line 15, is the duplicate; `counts.non_goals` = 1).
Tautology closed: the finding names the requirement and the header line; the whole-list comparison (0.6)
also proves R-ACME-02 produced no finding (one bad requirement, one finding).

#### C-SPEC-06 · Every cited element exists in the design docs, and only the design docs are the oracle
Predicate: with ≥ 1 `--design` given, for every pair (requirement block, cited element id) where the id
is not in the union of element definitions across the design docs, one `unknown_element` finding exists
on the first line of that block citing the id, naming that block's requirement and the element (an id
cited by two blocks yields two findings). The spec's own text never defines an element: a
header `#### E-ACME-99` inside the spec does not satisfy a citation of `E-ACME-99`. `counts.elements_defined`
= distinct element ids defined across the design docs. Evidence: E1 + E3. Oracle (R17): `--design` files
only; never the spec, never a CLI list, never a cache.
Violation: a spec cites an element nobody designed and exits 0; or the spec "designs" the element itself.
B_f (fixture `C-SPEC-06`): (a) `G_spec` line 11 → `Elements: E-ACME-01, E-ACME-07` → exit 1, one
`unknown_element` `{line: 11, requirement: "R-ACME-02", detail: "E-ACME-07"}` (plus one
`uncited_element` for `E-ACME-02` at design line 6 under C-SPEC-07, since nothing cites it now; the
test compares the whole list: exactly these two findings, `counts.findings` = 2); (b) `G_spec` with
`#### E-ACME-07 · Ghost element` inserted as a new line 13 (directly after R-ACME-02's pass/fail line; a
level-4 header ends the block by rule 0.3 (a) and, inside the spec, defines nothing) plus (a)'s citation
→ the same two findings as (a) (self-definition rejected) and
`requirement_ids` unchanged; (c) `G_design` with line 6 → `Totals card variants: E-ACME-02` (the id now
appears only in body text) → `unknown_element` for `E-ACME-02` at spec line 11, `counts.elements_defined`
= 1.
B_o (live): `--spec G_spec --design plugins/truth-loop/PIPELINE.md` → exit 1 with exactly three
`unknown_element` findings (`E-ACME-01` under R-ACME-01 at line 6; `E-ACME-01` and `E-ACME-02` under
R-ACME-02 at line 11; PIPELINE.md defines no `E-` header), never 0.
Tautology closed: (b) and (c) make "any file that mentions the id" fail; the test asserts the exact line
and element id; `elements_defined` asserted as an integer.

#### C-SPEC-07 · Every design element reaches a requirement
Predicate: with ≥ 1 `--design` given, for every element id defined in the design docs and cited by no
requirement block, one `uncited_element` finding exists with `file` = the defining design doc, `line` =
the defining header, `detail` = the element id. Scope: elements defined per 0.2; suppressed entirely
when `--design` is absent (unknown, not false). Evidence: E1 + E3. (PIPELINE.md stage table, Spec box
gate: "M1: every element reaches a requirement"; open question Q3.)
Violation: a designed element that no requirement covers passes the Spec gate, and the orphan surfaces
only later in the ledger walk.
B_f (fixture `C-SPEC-07`): `G_design` with a blank line 8, `#### E-ACME-03 · Picker` as line 9 and
`Cites decision D-ACME-02.` as line 10 appended → exit 1, `findings` = exactly one finding,
`uncited_element` `{file: <design path>, line: 9, requirement: null, detail: "E-ACME-03"}`;
`counts.elements_defined` = 3, `counts.elements_cited` = 2. Known-good in the same fixture: two
`--design` docs that both define E-ACME-01 and E-ACME-02 → exit 0, `counts.elements_defined` = 2
(distinct ids, never headers).
Tautology closed: the finding is anchored to the design doc's path and line, so a test can tell it from a
spec-side finding; a second design doc that defines only cited elements must add no finding.

#### C-SPEC-08 · Exactly one real pass/fail line per requirement
Predicate: every requirement block holds exactly one pass/fail line (0.3) with non-placeholder content.
Zero → `no_pass_fail` on the header line; k > 1 → k−1 `multiple_pass_fail` findings, one per extra line;
every pass/fail line whose content is a placeholder → one `placeholder_pass_fail` on that line, the first
line or a later one (a later placeholder line earns both codes). All name the requirement. Scope: non-inert
lines of the block; a line reading `Pass/fail` inside prose (`The pass/fail: …` mid-sentence) is not a
pass/fail line. Evidence: E1 + E3. Judging whether the text really runs in ten seconds on the real UI
belongs to the I2 spec inspection, not to this script (out of scope).
Violation: a requirement with no stakeholder check, two competing checks, or `Pass/fail: TBD` exits 0.
B_f (fixture `C-SPEC-08`): (a) `G_spec` line 8 deleted → exit 1, one `no_pass_fail` `{line: 5,
requirement: "R-ACME-01"}`; (b) `G_spec` with `Pass/fail: the card is not empty.` inserted as a new line
9 (second check in R-ACME-01's block) → one `multiple_pass_fail` `{line: 9, requirement: "R-ACME-01"}`;
(c) line 8 → `Pass/fail: TBD` → `placeholder_pass_fail` `{line: 8}`; (d) line 8 → `Pass/fail:` →
`placeholder_pass_fail` `{line: 8}`. Known-good in the same fixture: line 8 → `- **Pass/fail:** open
/totals; …` (list marker + bold) stays exit 0. Block rule rows: (e) line 8 inside a fence → inert,
`no_pass_fail` `{line: 5}`; (f) `##### Notes` inserted before line 8 (a deeper plain header) → the block
stays open, exit 0; (g) `#### Notes` inserted before line 8 (same level) → the block ends there,
`no_pass_fail` `{line: 5}`. Later lines: (h) `Pass/fail: TBD`, `Pass/fail: TODO`, `Pass/fail: ...` or a bare
`Pass/fail:` inserted as line 9 after the real line 8 → `multiple_pass_fail` and `placeholder_pass_fail`,
both `{line: 9}`; three lines with the third one (line 10) `TBD` → `multiple_pass_fail` on 9 and 10 plus
`placeholder_pass_fail` on 10; the same later `TBD` in R-ACME-02's block (line 13 after the real line 12)
→ both codes `{line: 13, requirement: "R-ACME-02"}`; line 8 → `TBD` with the real check moved to line 9 →
`placeholder_pass_fail` `{line: 8}` plus `multiple_pass_fail` `{line: 9}`; (i) line 8 → `Pass/fail: TBD`
and `Pass/fail: TODO` inserted as line 9 → `placeholder_pass_fail` on 8 and on 9 plus `multiple_pass_fail`
on 9, three findings.
Tautology closed: (b) kills "take the first one"; (c)/(d) kill "any line with the marker"; the
known-good row kills a too-narrow marker regex that would fail honest specs; (f)/(g) pin both halves of
the block rule. (h) kills "check only the first line's content" and "a placeholder counts only when it is
the block's sole line"; the moved-real-line row kills "the last line speaks for the block"; (i) kills
"one placeholder finding per block"; every later placeholder line expects both codes, so neither code
replaces the other.

#### C-SPEC-09 · Exit 0 only when every check ran clean on at least one requirement
Predicate: `exit == 0 ⇔ (counts.requirements ≥ 1 ∧ findings == [] ∧ --design given and readable)`;
`ok == (exit == 0)`; any finding ⇒ `exit == 1`; `--design` absent ⇒ one `no_design_docs` finding (line
null) and no `unknown_element` / `uncited_element` findings (existence is unknown, not false) ⇒ exit 1.
Evidence: E1 + E3. Scope: every run past the C-SPEC-11 input checks; a spec that C-SPEC-11 stops
(missing, unreadable, binary, zero requirements) exits 2 there, `--design` given or not, so
`no_design_docs` never turns a zero-requirement run into exit 1 (C-SPEC-11 (j)).
Violation: an implementation returns 0 with findings present, or 0 with no design docs ("nothing to
compare, so it matches").
B_f (fixture `C-SPEC-09`): `--spec G_spec` with no `--design` → exit 1, `findings` = exactly one
`no_design_docs` `{line: null, requirement: null}`, `requirement_ids` still both ids, `counts.elements_cited`
= 2, `counts.elements_defined` = 0. Second: every B_f in C-SPEC-01…08 reports `exit == 1` and `ok ==
false` (asserted alongside each finding).
Tautology closed: `ok` is cross-checked against the process exit code, so a script printing `ok: true`
with exit 1 (or the reverse) fails.

#### C-SPEC-10 · Every finding carries file, line, requirement and code
Predicate: every element of `findings` is an object with exactly the keys `file`, `line`, `requirement`,
`code`, `detail`; `file` equals a path string passed on the command line, character for character;
`line` is an integer ≥ 1 for anchored codes and `null` only for `missing_non_goals`,
`missing_open_questions`, `no_design_docs`; `requirement` is a defined id for `duplicate_id`,
`no_element_cited`, `unknown_element`, `no_pass_fail`, `multiple_pass_fail`, `placeholder_pass_fail` and
`null` otherwise; `code` ∈ the closed set of 0.4; `counts.findings == len(findings)`. Evidence: E3.
Violation: a finding with `line: 0`, a missing `requirement` key, a code outside the set, a `file` that
was normalised to an absolute path, or a count that disagrees with the list.
B_f (fixture `C-SPEC-10`): run the C-SPEC-01, C-SPEC-06 and C-SPEC-07 fixtures and the C-SPEC-09 one
through a single schema assertion: key set equality, type of each value, `file` ∈ {spec path, design
path} as given (pass a relative path with `./` in front and expect it back unchanged), `requirement`
regex `^R-[A-Z0-9]+-[0-9]{2,}$` or null per the table, `counts.findings` equality.
Tautology closed: the schema check runs on non-empty finding lists only; an empty `findings` list passes
no schema test (`∀` over the empty set, T2) — the test asserts `len(findings) ≥ 1` first.

#### C-SPEC-11 · Nothing checked never passes
Predicate: exit 2, `ok == false`, and an `error` beginning with the matching token when: the `--spec`
path is missing or not a regular file (`spec_missing`); it cannot be opened or read (`spec_unreadable`);
it holds a NUL in its first 8192 bytes (`spec_binary`); it defines zero requirements, counting malformed
ids as zero (`zero_requirements`); any `--design` path is missing (`design_missing`), unreadable
(`design_unreadable`) or binary (`design_binary`). Checks stop at the first such condition, in the order
spec, then design paths in CLI order. These checks come before every finding of 0.4, `no_design_docs`
included: a spec that defines zero requirements exits 2 with `zero_requirements` whether `--design` is
absent, readable or faulty. The exit-2 object holds exactly `ok`, `exit`, `error` — no
`requirement_ids`, no `counts`, no `findings`. An exit-2 run never prints `"ok": true`. Evidence: E1 +
E3.
Violation: a spec with zero requirements exits 0 ("no requirements, no failures"); a directory passed as
`--design` is skipped and the other doc carries the run; an unreadable second design doc is ignored.
B_f (fixture `C-SPEC-11`): (a) `--spec <tmp>/nope.md --design G_design` → exit 2, `error` starts
`spec_missing`; (b) `--spec <a directory>` → `spec_unreadable` (or `spec_missing`; the fixture accepts
either token for a directory, since "not a regular file" and "cannot read" both describe it) — never 0 or
1; (c) spec bytes `b"# spec\0\n#### R-ACME-01\n"` → `spec_binary`; (d) `G_spec` with both requirement
headers changed to `#### R-acme-01 …` / `#### R-acme-02 …` → `zero_requirements` (malformed ids never
count toward "something checked"); (e) `G_spec` with zero bytes → `zero_requirements`; (f) `--design
G_design --design <tmp>/missing.md` → `design_missing` and the token names `missing.md`; (g) `--design
G_design --design <a directory>` → `design_unreadable` or `design_missing`, never 0/1; (h) a design doc
holding a NUL → `design_binary`. Order rows: (i) the (d) spec, and the (e) empty spec, beside a
missing, directory or binary `--design` path (the only one, or the second of two after `G_design`), and the
(d) spec beside a design file with mode 000 → `zero_requirements`, never a `design_*` token, and no
`design_*` token anywhere in `error`; (j) the (d) spec with no `--design` flag at all → exit 2
`zero_requirements`, never exit 1 with `requirement_ids: []` and a lone `no_design_docs`. In every case
the parsed stdout has key set exactly {`ok`, `exit`, `error`}.
B_o (live): `--spec plugins/truth-loop/PIPELINE.md --design plugins/truth-loop/PIPELINE.md` → exit 2
`zero_requirements` (PIPELINE.md defines no `R-` header); `--spec` this claims file → exit 2.
Tautology closed: a missing script makes the interpreter itself exit 2 with empty stdout; every case
parses stdout and asserts the token, so a missing script reads red (0.6). `(d)` stops an implementation
that counts malformed ids as "checked". Each (i) design input also runs beside `G_spec`, where it must
exit 2 with its own `design_*` token, so the fault is live and only the order kept it out; (j) runs two
controls, the same spec beside `G_design` (still `zero_requirements`) and `G_spec` with no `--design`
(exit 1, one `no_design_docs`, the C-SPEC-09 B_f), so both branches are live and the order decides. The
`error` detail after the token is free text: it may name any path, so the tests read tokens, never
which paths the detail names.

#### C-SPEC-12 · One JSON object on stdout, shaped for step 3
Predicate: stdout, stripped, parses with `json.loads` as a single object and holds nothing else (no
banner, no second object, no trailing text); on exit 0/1 the top-level key set is exactly {`ok`, `exit`,
`spec`, `design`, `requirement_ids`, `counts`, `findings`} with no flag (`--edges` adds the keys `elements` and `cites`; C-TRAIL-10, C-TRAIL-11); `counts` has exactly the seven keys of 0.4;
`requirement_ids` is a list of strings each matching `^R-[A-Z0-9]+-[0-9]{2,}$`, distinct, in order of
first definition; `counts.requirements == len(requirement_ids)`. On exit 2 the key `requirement_ids` is
absent (never `[]`), so a consumer that indexes it fails loudly instead of reading an empty requirement
set as "all requirements covered" (metric honesty: empty set ⇒ UNKNOWN). Evidence: E1 + E3. Backward
compatibility: later versions may add keys; they never remove, rename or retype these, and never change
the id order rule. Exception (CLI section, Q7): a command line the parser refuses, and a `-h`/`--help` run,
print no JSON object at all — exit 2, usage text on stderr naming `--spec` and `--design`, empty stdout,
`"ok"` on neither stream — so this claim, like the whole 0.4 contract, covers every run past argument
parsing.
Violation: `requirement_ids: []` on exit 2; ids in alphabetical rather than definition order; a progress
line printed before the JSON.
B_f (fixture `C-SPEC-12`): (a) `G_spec` with the two requirement blocks swapped (R-ACME-02 first) →
`requirement_ids` = `["R-ACME-02", "R-ACME-01"]` (definition order, not sorted); (b) the C-SPEC-11 (d)
spec → stdout object lacks `requirement_ids`; (c) baseline → `json.loads(stdout.strip())` succeeds
(a banner line or a second object makes it raise) and the result is a `dict` with the exact key set.
Tautology closed: (a) distinguishes order from set equality; (b) asserts key absence, not emptiness.

#### C-SPEC-13 · The output names the exact bytes it checked
Predicate: `spec.sha256` equals the SHA-256 hex digest of the `--spec` file's raw bytes; each
`design[i].sha256` equals the digest of that `--design` file's raw bytes, in CLI order; the test computes
both digests itself with `hashlib` (oracle independence, R17; evidence E4: the test's own channel to the
same bytes). This is the hash step 3 pins the claims file to ("claims file, hash-pinned to the spec") and
the ledger records as the gate's input. Scope: exit 0/1 output; exit 2 carries no hashes.
Violation: a hash copied from a sidecar file, computed over the decoded text instead of the bytes, or
reused from a previous run.
B_f (fixture `C-SPEC-13`): run the baseline, record `spec.sha256`; append one byte (`\n`) to `G_spec`,
run again → `spec.sha256` differs and equals `hashlib.sha256(new_bytes).hexdigest()`; `design[0].sha256`
unchanged. Then write `G_spec` with CRLF line endings → a different digest from the LF version while
`requirement_ids` and `findings` stay identical (bytes, not text, are hashed; CR stripping does not leak
into the hash). Then append the line `Stray byte: ` + the byte `0xFF` + `\n` (not valid UTF-8) → still
exit 0, and the digest equals the test's hashlib over those bytes (decoding with replacement changes the
text, never the digest). Then two different design docs (the C-SPEC-07 split pair) → `design[i]` =
`{path: the i-th --design as given, sha256: that file's digest}`; with the two flags swapped the list
comes back reversed (never one doc's digest for all, never sorted by path).
Tautology closed: the expected digest comes from the test's own hashlib call over bytes the test wrote,
never from the script's previous output; the split docs are asserted distinct first, so "one digest for
all" cannot pass by accident.

#### C-SPEC-14 · Deterministic, idempotent, read-only
Predicate: two runs on identical inputs produce byte-identical stdout and the same exit code; findings
appear in the 0.4 sort order; the run creates, modifies or deletes no file under the spec's directory,
any design doc's directory, the current working directory or the script's directory (compare a
recursive listing of path → sha256 before and after); the script opens no network socket (its source
imports none of `socket`, `urllib`, `http`, `ssl`, `ftplib`, `smtplib`, `xmlrpc`, `asyncio`,
`socketserver`, `imaplib`, `poplib`, `webbrowser`, `telnetlib`, `nntplib`; checked by walking its
`ast.Import`/`ast.ImportFrom` nodes) and starts no child process (it imports none of `subprocess`,
`multiprocessing`, `pty`, `ctypes`, and no name or attribute in its `ast` is `system`, `popen`,
`posix_spawn`/`posix_spawnp`, `fork`/`forkpty`, a member of the `exec*`/`spawn*` families or `startfile`:
a child process could reach the network or write files where the tree check does not look). Evidence:
E3 + E4 (the test's own listing).
Violation: a timestamp or run id in the output; a `.spec_check_cache` written beside the spec;
findings in dict-iteration order that differs between runs.
B_f (fixture `C-SPEC-14`): the C-SPEC-03 (d) spec plus the C-SPEC-08 (b) change in one file → ≥ 2
findings; run twice → identical stdout bytes; the findings list equals the list re-sorted by the
test with key `(file_rank, line or 0, code, detail)`; the before/after tree listing is identical;
the import walk finds no network module; the `ast` walk finds no process module and no spawning name
(an `import subprocess` or an `os.system(...)` call turns it red).
Tautology closed: the sort assertion runs on a list with ≥ 2 findings of different lines and codes
(T2 guard); the tree check includes the `__pycache__` name so a cache write shows up.

#### C-SPEC-15 · Scope comes from the document, never from the caller
Predicate: the requirement set, the element set and every verdict derive solely from the bytes of the
`--spec` and `--design` files; the parser accepts exactly `--spec` (one value, required), `--design`
(repeatable), `-h/--help` and the valueless `--edges` (C-TRAIL-10, C-TRAIL-11); any other flag (`--only`, `--skip`, `--ignore`, `--allow`, `--warn-only`,
`--ids`, `--threshold`, `--no-design`) → exit 2 with no `"ok": true` on stdout; a missing `--spec` →
exit 2; a repeated `--spec` → exit 2 whichever side the clean spec sits on (neither "first wins" nor
"last wins" may report the clean one green); `-h`/`--help` → exit 2 with usage text naming `--spec` and
`--design` and no `"ok"` key on either stream (a help run checked nothing; Q7, C-SPEC-09); the script's
source references no `os.environ`, `os.environb`, `os.getenv`, `os.getenvb`, `os.putenv`, `environ` name
and reads no file other than the two kinds given (walk its `ast` for those names). Evidence: E1 + E3 + E4
(source walk). (R9: scope from an independent source, never from the claimant; T13 scope from the sink.)
Violation: a `--skip no_pass_fail` flag, an env var `SPEC_CHECK_LENIENT=1`, or a `.spec_check.toml`
beside the spec that lowers a finding to a warning.
B_f (fixture `C-SPEC-15`): (a) the C-SPEC-08 (a) spec with `--skip no_pass_fail` appended → exit 2, stdout
holds no `"ok": true`; same with each flag in the list above; (b) the same spec run with env
`SPEC_CHECK_LENIENT=1`, `SPEC_CHECK_SKIP=no_pass_fail`, `PYTHONWARNINGS=ignore` set → still exit 1 with
the `no_pass_fail` finding; (c) the same spec with a file `.spec_check.toml` holding `skip = ["no_pass_fail"]`
beside it (and in the cwd) → still exit 1 with the finding; (d) the source walk finds none of the
environ names, `environb`/`getenvb` included; (e) `--spec <the (a) spec> --spec <the C-SPEC-09 green
baseline>` and the same two in the other order, with the baseline design → exit 2 both times, stdout
never holds `"ok": true`; (f) `-h` and `--help` alone → exit 2, the usage names `--spec` and `--design`,
and neither stream holds `"ok"`; (g) the C-SPEC-12 `refusals` rows, whose documents are the green
baseline pair: `-h`; `--help`; `--help` after a complete command line; no arguments; `--design` without
`--spec`; `--spec` or `--design` with no value; `--spec` twice naming the same green spec; an unknown flag
(`--lenient`); a stray positional path; a flag where a path belongs (`--design --spec`: a token that
starts with `-` is read as a flag, never as a path) → exit 2, empty stdout, usage on stderr naming
`--spec` and `--design`, `"ok"` on neither stream.
Tautology closed: (b) and (c) assert the finding is still present, not merely a non-zero exit; (d) is a
static check that a dynamic test could miss when the variable name is unguessable; (e) runs both orders,
so neither "first wins" nor "last wins" survives; the flag rows first assert the script file exists, so
"exit 2" never comes from the interpreter failing to open a missing script; (g) first runs the same pair
on the accepted shape and asserts exit 0, so each refusal comes from the command line alone.

#### C-SPEC-16 · Stdlib only, runs under `python3 -I` from any directory, fails closed on exceptions
Predicate: every module the script imports (walk `ast.Import`/`ast.ImportFrom`, top-level package
names) is in `sys.stdlib_module_names`; the script runs with `sys.executable -I` and `cwd` = an empty
temporary directory (no sibling `json.py` or `re.py` can shadow stdlib; nothing resolves relative to the
cwd except the paths given); it starts with `#!/usr/bin/env python3` and declares no third-party
dependency; its source holds no `importlib` import and no `__import__`, `import_module`, `exec` or `eval`
name, so every module it loads shows in its import statements and the import walks of C-SPEC-14 and
C-SPEC-16 see them all; any unexpected exception during a run yields exit 2 and the exit-2 JSON object
with `error` starting `internal_error`, never a traceback with exit 0 and never exit 1 with partial
findings presented as complete. Evidence: E1 + E3 + E4 (ast walk). (R1 fail closed; R13 no
retry-to-green: no loop re-reads a file until it parses.)
Violation: `import yaml`; `import tomllib` under Python 3.10 (not a defect: 3.11+ is the floor, but the
test records the interpreter version it ran under); a bare `except: pass` that turns a decode error into
a clean exit 0.
B_f (fixture `C-SPEC-16`): (a) the ast walk over `spec_check.py` finds a non-stdlib import → red; (b)
copy `spec_check.py` into a temp dir beside planted `json.py`, `re.py`, `hashlib.py` and `argparse.py`
whose body is `raise SystemExit(7)`:
running the copy on the baseline **without** `-I` from that dir exits 7 (the trap is live: the script
dir sits on `sys.path`), running it **with** `-I` from the same dir exits 0 with the correct JSON (`-I`
implies `-P`; the plant never loads); (c) a `--design` path that is a FIFO (created by the test with
`os.mkfifo`) → exit 2 with `design_unreadable` or `design_missing`, never a hang (the test runs with a
10-second timeout and treats a timeout as red), never 0 or 1; the same for a FIFO `--spec` (tokens
`spec_unreadable` / `spec_missing`), and a `--design` file with mode 000 → `design_unreadable`; (d) the
`ast` walk finds an `importlib` import or one of the dynamic names → red; (e) copy `spec_check.py` into
a temp dir beside a planted `hashlib.py` that writes a marker line to stderr and whose digest functions
raise `RuntimeError`, then run the copy on the baseline **without** `-I` from that dir → exit 2, the
three-key object, `error` starting `internal_error` (a fault no read check names), never a traceback with
exit 1.
Tautology closed: (b) would pass trivially if the planted module were never importable; the exit-7 run
proves the trap bites first, then the `-I` run proves the immunity. (c) proves "not a regular file" is
decided before `open()`, which on a FIFO would block forever. (e) asserts the marker on stderr first, so
the exit 2 comes from the planted fault, never from a missing script.

---

## 2. Loophole register — how an implementation could fake green, and which claim stops it

| # | Fake-green route | Stopped by |
|---|---|---|
| 1 | Read the requirement list from a flag, env var or sidecar instead of the headers | C-SPEC-15 |
| 2 | Count body mentions / bold ids / table cells as definitions, inflating `requirement_ids` | C-SPEC-01 (third B_f, bold-line and table-cell rows) |
| 3 | Treat the spec's own `#### E-…` headers as element definitions | C-SPEC-06 (b) |
| 4 | Treat any file that mentions an id as defining it | C-SPEC-06 (c) |
| 5 | Exit 0 on zero requirements ("nothing failed") | C-SPEC-11 (d), (e) |
| 6 | Print `requirement_ids: []` on exit 2 so step 3 maps nothing and passes | C-SPEC-12 (b) |
| 7 | Skip `R-acme-01` as "not a requirement" and pass the rest | C-SPEC-02, C-SPEC-11 (d) |
| 8 | Accept `- none`, prose, or a bare header as a non-goal | C-SPEC-03 (b), (c) |
| 9 | Accept `Default: TBD` / `?` or a question with no default | C-SPEC-04 (a), (b) |
| 10 | Accept `Pass/fail: TBD`, an empty marker, or take the first of several lines; check only the first (or the last) line's content, or report one placeholder per block | C-SPEC-08 (b)–(d), (h), (i) |
| 11 | `--design` absent ⇒ "every element exists" | C-SPEC-09 B_f, C-SPEC-06 |
| 12 | Ignore an unreadable second `--design` file and run on the first | C-SPEC-11 (f)–(h) |
| 13 | Swallow exceptions (`except: pass`) and exit 0, or let a traceback end the run with another code | C-SPEC-16 (e) (planted fault → `internal_error`); (c) for unreadable and FIFO inputs |
| 14 | Print findings without lines ("somewhere in the spec") or with `line: 0` | C-SPEC-10 |
| 15 | Print `ok: true` while exiting 1, or exit 0 with findings | C-SPEC-09 |
| 16 | Copy the sha256 from a cache or a sidecar, or hash decoded text | C-SPEC-13 |
| 17 | Non-deterministic finding order or a timestamp in the output, hiding diffs | C-SPEC-14 |
| 18 | Use a Non-goals/Open-questions section nested inside a requirement block to pad a requirement's pass/fail or citations | 0.3 block rule (c) + C-SPEC-05 (nested `##### Non-goals` row) / C-SPEC-08 |
| 19 | Hide a duplicate header inside a code fence to dodge `duplicate_id` while still "defining" it | 0.1 inert lines: fenced headers define nothing (C-SPEC-01 second B_f, `~~~` and indented-fence rows) |
| 20 | Leave a designed element uncited and let the ledger catch it later | C-SPEC-07 |
| 21 | Tests pass today because the missing script exits 2 | 0.6 trap note + C-SPEC-11 stdout assertion; the C-SPEC-15 flag rows assert the script exists first |
| 22 | Hard-code the fixtures' area `ACME` or their line numbers, or count lines from the first header | 0.6 variants (C-SPEC-01…08 under a random area and line offset) |
| 23 | Put a word before the id (`#### Requirement R-…`) so a requirement drops out as a "plain header" | 0.2 `EMBED_R` + C-SPEC-02 (embedded-id row), Q6 |
| 24 | Accept `--spec` twice and check only the first or the last file | C-SPEC-15 (e) |
| 25 | Let `--help` exit 0, so a wrapper that reads only the exit code records a pass | C-SPEC-15 (f), (g), Q7 |
| 26 | Load a module by a computed name, or shell out to another tool, so the source walks see nothing | C-SPEC-16 (d), C-SPEC-14 (process modules and spawning names) |
| 27 | Read scope through `os.environb` / `getenvb`, a sidecar in the cwd, or a module planted beside the script | C-SPEC-15 (b)–(d), C-SPEC-16 (b) |
| 28 | Sort `requirement_ids` instead of keeping definition order | C-SPEC-12 (a) |
| 29 | Report a stray or wrong-line finding next to the expected one and still pass the tests | 0.6 whole-list comparison |
| 30 | Hash one design doc for every `design[i]`, or sort `design` by path | C-SPEC-13 (split docs, swapped flags) |
| 31 | Run a zero-requirement spec without `--design` to exit 1 with `requirement_ids: []`, so step 3 reads an empty requirement set as covered | C-SPEC-11 (j), C-SPEC-09 scope |
| 32 | Exit 0, or print a JSON object or `"ok"`, for a refused command line (an unknown flag, a missing value, a flag taken as a path), so a wrapper records a run that checked nothing | C-SPEC-15 (g), C-SPEC-12 exception (Q7) |
| 33 | Let a fenced example's `Default:` line answer a real question above it | 0.1 inert lines (a fenced line is no default) + C-SPEC-04 (m) |

Mutation sweep for the tests author (R18; each mutant must turn the named test red): drop the duplicate
check → C-SPEC-01; change `STRICT_R` digits to `[0-9]+` → C-SPEC-02 (`R-ACME-2` now accepted);
return 0 when `requirement_ids` is empty → C-SPEC-11; emit `requirement_ids: []` on exit 2 → C-SPEC-12;
accept `NONE_RX` entries as non-goals → C-SPEC-03; drop the placeholder check on defaults → C-SPEC-04;
count the spec's `E-` headers as definitions → C-SPEC-06; take `pass_fail[0]` instead of counting →
C-SPEC-08; hash the decoded text re-encoded instead of the raw bytes → C-SPEC-13 (stray-byte case:
valid UTF-8 round-trips, so only an undecodable byte shows it); hash the CR-stripped lines → C-SPEC-13
(CRLF case); `findings` unsorted → C-SPEC-14; `except Exception: return 0` → C-SPEC-16 (e); add `--skip`
→ C-SPEC-15; skip `uncited_element` → C-SPEC-07; drop `no_design_docs` → C-SPEC-09.

Review sweep (different-model review; a scratch reference build plus 85 mutants, not committed): every
mutant above and each of these turns at least one test red. Block and section rules: sections, deeper
requirement headers or deeper malformed headers no longer end a block; any header ends a block or a
section; same-level plain headers no longer end one; sections ignore requirement or malformed headers →
C-SPEC-01, 02, 03, 04, 05, 08. Ids: one `duplicate_id` per id instead of per header; duplicate blocks
merged; `STRICT_R`/`STRICT_E` without the lookahead; embedded ids read as plain headers, or beating
section names; seven hashes read as a header; leading `**` kept in T; bold body lines or table cells
defining → C-SPEC-01, 02, 04. Fences: backtick-only fences, unindented-only fences, fenced lines read as
citations, pass/fail lines, markers, questions or non-goals → C-SPEC-01, 03, 04, 05, 08. Citations: no
lookahead, no lookbehind, one digit; `unknown_element` on the last citing line or once per id;
`elements_cited` summed per block; `elements_defined` counting headers → C-SPEC-05, 06, 07. Sections:
the word `default` anywhere, a section-level default, a marker that excuses real questions, a plain
`None` line that is no marker, `Out of scope` as a synonym, nested items counted, a tab as 1 or 8
columns, only the first section counted, the empty finding on the last header or with line null, the
header's spelling as the `duplicate_section` detail → C-SPEC-03, 04. Fixture echo: the area hard-coded
as `ACME`, lines counted from the first header → the 0.6 variants. Output: every design digest taken from
the first doc, `design` sorted by path, `requirement_ids` sorted, sort by line before file → C-SPEC-12,
13, 14. CLI and process: unknown flags ignored, a repeated `--spec` where the last wins, `--help` exiting
0, an env-var or sidecar skip, `os.environb`, `import subprocess`, `os.system`, `import socket`, a
dynamic import, the binary check off, a blocking `open()`, the catch-all removed, the script dir put
back on `sys.path`, no shebang, an optional third-party import → C-SPEC-11, 14, 15, 16. A null target
that always prints a clean pass (`ok` true, exit 0, no findings) turns every test that expects a finding
red.

Round-2 review sweep (gap fill; scratch copies of the built script, the committed one untouched): design
paths read before the zero-requirements check, a missing design path checked first, a later design fault
appended to the `zero_requirements` error, `zero_requirements` raised only when `--design` is given →
C-SPEC-11 (i), (j); placeholder content checked on the first line only, on the last line only, or only
when the block has one line, an empty later line passing, a placeholder later line losing its
`multiple_pass_fail`, the finding put on the first line's number, one placeholder finding per block →
C-SPEC-08 (h), (i); a refused command line printing JSON or any stdout text or exiting 0, usage on stdout
or without `--design`, `--help` exiting 0 with usage on stdout, a second `--spec` winning, unknown
arguments skipped, a flag taken as a path, a missing `--spec` run on an empty path → C-SPEC-15 (g). Each
turns at least one test red, and each fixture flip (a later line made real, the (i) spec given
requirements, the (i) design made readable, a wrong fault token, the refusal rows made acceptable, a
usage name the script never prints, the (j) spec given requirements) turns its test red against the
real script. One mutant stays green on purpose: a `zero_requirements` error that also names the unread
design paths, since the claims fix the token and the stopping order, not the detail's text.

Real-script sweep (round-2 review; scratch copies, the committed script byte-identical, nothing
committed): the round-1 families above re-run as 156 named mutants of the built script (each finding code
switched off; fence, header, span, id, section, default, citation, design-definition, pass/fail, schema,
read-order, digest, sort, read-only, scope, stdlib and count edits; the area hard-coded; lines counted from
the first header), plus the 23 gap mutants, and 40 fixture flips (every known-bad row given the green §0.5
pair, every known-good row given a requirement with no element and no pass/fail line, the baseline made
bad, and oracle fields bent: live finding lists, error tokens, key sets, appended bytes, expected order,
module and name lists, shebang, Python floor, planted modules and their exit code, the digest pattern,
FIFO and fault tokens, the fault marker). 177 of 179 mutants and all 40 flips turn a test red (the two
flips that empty a derived row set turn its sentinel row red).
Every test id turns red under at least one mutant and at least one flip that keep the C-SPEC-09 baseline
green, except the baseline test itself and, for mutants only, the C-SPEC-12 row identical to the baseline:
`parse()` already runs each of its checks on the baseline, so a mutant turns it red only with the
baseline. The sweep found one gap, a default read inside a fence (continuation lines taken fence-blind),
closed by C-SPEC-04 (m) and the word "default" in 0.1. Two mutants stay green: the `zero_requirements`
detail that names the unread design paths (above), and sorting by detail before code, which no input
tells apart: a line that carries two codes carries a non-empty detail only on `unknown_element`, the code
that sorts last there.

---

## 3. Out of scope (this script, this version)
- `dashboard_match.py` (LOOP-GREEN: formulas reproduce today's dashboard numbers) — build step 6.
- I2 spec inspection by a different model: whether a pass/fail line truly runs in ten seconds on the real
  UI, whether a non-goal is honest, whether a default is wise. The script checks presence and shape only.
- `claims_check --spec` (every requirement ↔ ≥ 1 claim) — build step 3; this script only exports the ids.
- Ledger writes: no `link` or `gate` rows; a wrapper (step 7 workflow) records the gate from the exit code.
- Design-doc linting beyond element ids: "each element cites a decision" (BOX-03 trail lint), duplicate
  element definitions across design docs, `D-` decision ids.
- Dangling references: an `R-`/`E-` id mentioned in body text but defined nowhere (Q5).
- Non-markdown specs, directories as `--design`, remote URLs (never: a frozen file only).
- Tenant/user isolation and merge-safety of existing data: the script owns no store and writes nothing
  (C-SPEC-14), so neither applies.
- Backward compatibility with an earlier `spec_check`: none exists; the forward contract sits in C-SPEC-12.

## 4. Open questions for the owner (each with the default the claims assume)

| # | Question | Default assumed above |
|---|---|---|
| Q1 | Id conventions: requirement `R-<AREA>-NN`, element `E-<AREA>-NN`, with AREA = `[A-Z0-9]+` (uppercase letters/digits, matching the house `C-<AREA>-NN` pattern) and NN = two **or more** digits, each defined as a markdown header (any level) in the spec / design docs. PIPELINE.md names no element id format; the ledger tests use `E-1` as a placeholder. | Yes: `E-<AREA>-NN`, header-defined, `[0-9]{2,}`. If exactly two digits are wanted, `STRICT_*` becomes `[0-9]{2}` and `R-ACME-100` turns malformed. |
| Q2 | `--design` omitted: exit 1 with one `no_design_docs` finding (the other checks still report, element existence stays unknown) — or exit 2 "nothing checked"? | Exit 1 + `no_design_docs` (C-SPEC-09), because the id, section and pass/fail checks did run and step 3 can still read the ids while the run stays red. A spec that defines zero requirements has no ids to read: it exits 2 under C-SPEC-11 with or without `--design`. |
| Q3 | Should `spec_check` enforce the reverse edge "every design element reaches a requirement" (`uncited_element`, C-SPEC-07), per the Spec box gate "M1: every element reaches a requirement" — or leave it to the ledger `orphans` walk? | Enforce here (C-SPEC-07). A design doc shared by several specs would then need a per-spec design doc or a split; drop C-SPEC-07 if that cost is too high. |
| Q4 | Markdown conventions: section names exactly `Non-goals` / `Open questions` (hyphen/space/case variants only, no synonyms such as "Out of scope"), pass/fail marker `Pass/fail:` at line start, default marker `default:` on the question's line or a nested bullet, fenced code ignored. | As written in 0.3. Synonyms are a one-line regex change later; the tests pin the current set. |
| Q5 | Body-text near-misses and dangling references (`R-acme-01` in prose, `R-ACME-09` mentioned but never defined): flag them or ignore them? | Ignore in v1 (headers only), to keep false positives out of prose; revisit when step 3 shows real drift. |
| Q6 | A header that holds an `R-` id after other words (`#### Requirement R-ACME-02 · …`, `### Notes for R-ACME-01`): a plain header, or a malformed id? | Malformed (`EMBED_R`, 0.2), so a requirement never drops out silently. Cost: a sub-header that names a requirement must be reworded (`### Notes`) or sit in a fence; section names keep precedence, so `## Open questions for R-ACME-02` stays a section. |
| Q7 | `-h`/`--help` and parser refusals: exit 0 for help (the argparse default) or exit 2? | Exit 2 for both, with usage text and no JSON: a help run checked nothing, and the step 7 wrapper records the gate from the exit code alone, so a 0 there would read as a pass (C-SPEC-09: exit 0 only when every check ran clean). |

## 5. Fixture file convention (for the tests author)
One descriptor per claim at `fixtures/known-bad/C-SPEC-NN.json`, house style
(`fixtures/known-bad/C-AGN-01.json`): `{"claim": "C-SPEC-NN", "cases": [{"name": "...", "spec_text":
"<full markdown or null for 'missing'>", "design_text": "<markdown, null = omit --design, or a list for
several --design files>", "argv_extra": [], "env": {}, "expect_exit": 1, "expect_findings": [{"code":
"...", "line": 10, "requirement": "R-ACME-01", "file": "spec"}], "expect_error_prefix": null, "why":
"..."}]}`. The test writes the texts to a temp dir, runs the CLI with `[sys.executable, "-I", SCRIPT,
"--spec", ...]`, parses stdout, and compares the whole expected finding list (code, line, requirement,
file mapped to the path it passed, detail where stated) plus the optional `expect_requirement_ids` and
`expect_counts` — never only the exit code, and never a subset of the list (0.6). Every case carries a
non-empty `why`. Known-good rows (`expect_exit: 0`) sit in the same files so each fixture proves both
directions of its claim.

The claims map `docs/specs/spec-check-claims-map.json` comes from `python3
skills/truth-telling/scripts/claims_check.py --root . --claims docs/specs/spec-check-claims.md --tests
skills/pipeline/scripts/test_spec_check.py --fixtures fixtures/known-bad --id-pattern 'C-SPEC-[0-9]+'
--map-out docs/specs/spec-check-claims-map.json`, run from the plugin root: the same form as the
agnostic and ledger maps. The truth-loop workflow runs the same check from the repository root instead
(`--root` = the repo, every path prefixed `plugins/truth-loop/`), and the committed map holds that
repo-relative form; both forms must report `ok: true`, and they differ only in the path prefix and the
map hash. The fixtures dir is shared, so under the default id pattern the other claims
docs' descriptors (`C-AGN-*`, `C-LEDGER-*`) read as `unknown_ids` here; this doc must not define them and
its tests must not cite them, so a run without the pattern stays red until the caller scopes it.
