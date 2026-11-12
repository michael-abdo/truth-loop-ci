"""Round-4 and round-4b tests for pin_pull.py, the pin writer: the ordered scan of §0.3 (truth-loop v2).

Claims: docs/specs/dashboard-match-claims.md, C-DASH-09 w (its round-4 and round-4b entries) and C-DASH-10 l (the
same entries in the other mode). Commit 7d82081 rewrote R-DASH-03's line rule as one ordered scan with a fixed
meaning of "blank" (claims §0.3): each line takes the first of five rules that fits (1 comment state on, 2 a fence
marker line, 3 fence state on, 4 a `<!--` with no `-->` after its last one, 5 live), and a blank is a character
str.isspace() holds for. Round 3 left three readings open on purpose (a closing line that also holds a fresh
`<!--`, a fence marker line inside a comment, a fence marker line that also holds `<!--`); §0.3 now names them,
and the blanks before a marker with them, and the entries here assert them on the writer's side.

Known-bad fixtures, in the entry shape of comment_state plus `blanks`, `scan_rules`, `live_pin_lines` and `faults`:
the sub-list `scan_order` of fixtures/known-bad/C-DASH-09.pin.json (round 4, eight entries) and
fixtures/known-bad/C-DASH-09.pin-order.json (round 4b, two sub-lists). Its `blank_sweep` holds a template for a
marker line and a template for a pin candidate, each expanded once per blank of §0.3 (28 + 28 entries), and two
runs of blanks before a marker: 58 entries. Its `shape` holds 18 entries for what the sweep leaves untouched: what
makes a fence marker, what closes a fence, the two closing lines, what makes a pin candidate. Shared machinery
comes from test_dashboard_match.py, test_pin_pull.py and test_pin_pull_scan.py by explicit import (never a test
function): the §0.7 documents, the subprocess runner with its read-only oracle, the writer's case runner with the
byte oracle of the claims, the checker's verdict, the variant machinery.

Evidence floor (claims §0.8): every run is `python3 -I pin_pull.py --spec S --pull R [--check]` in its own process
with a PATH-only env, from an empty cwd, on fresh files under the test's temp dir. Each entry runs in both modes
(C-DASH-10 l): the plain run, with S at 0o444 when it must answer `unchanged`, the one spec allowed to change only
when the entry expects a write; then `--check` on fresh files with S at 0o444 and nothing allowed to change. The
bytes after the plain run must equal the fixture's whole-file lines and test_pin_pull's oracle over the bytes the
test wrote; the live pins after it come from this file's own scan and from test_pin_pull's; the checker's verdict
on S as the plain run left it closes each entry; a write is followed by a rerun at 0o444 that must say
`unchanged`, a refusal by `--check` and a plain rerun on the same files that must print the identical object.
Every entry also runs as a variant (random value keys, a random area id, 1-3 blank lines above the title) from
DASH_MATCH_TEST_SEED.

The oracle (R17): this file holds its own reading of §0.3 and §0.5, written from the claims' words with other
mechanisms than the writer's (the 28 blanks listed by code point and skipped by index, the last opener found by a
lookahead search, the five rules returned as numbers). Before any run it must give each line the rule the entry
names (`scan_rules`), agree with test_pin_pull's inert_flags and oracle, and give the entry's expected answer;
under each fault the claims name for the entry it must give the answer the entry lists (`faults`), never the
right one (got == under != want), so an entry cannot drift into a spec on which its fault answers right. The
reading refuses in the writer's order (pin_duplicate, no_header, path_not_pinnable: a candidate test without the
space cannot read the writer's own pin line back). A fault narrows that reading: a blank left out of the strip
before a marker or out of the candidate test's `\\s`, a run of blanks cut short, or one of the shapes of the `shape`
list. The code point of every blank on every line the entry writes is asserted before the run, and the fixtures' raw
text holds every blank of a line as a JSON \\u escape, so an editor cannot turn a no-break space into a space
unseen. Three guards read the fixtures: `scan_order` lists its eight entries, `blank_sweep` gives each of the 28
blanks its own entry in both places (this file's `BLANKS` must equal the fixture's `blanks`) and names every fault,
`shape` lists its eighteen entries and names every one of its twenty-one faults.

Status today: every test here (171) reads GREEN on the writer as it stands, which already scans in the order §0.3
gives (rule 1 before rule 2 before rule 3 before rule 4, `str.lstrip()` before the marker, the `\\s` of a str
pattern in the candidate test). Each entry reads RED under the faults the claims name for it, planted in a
scratch copy of the writer. Round 4, ten faults that passed every locked test: a closing line that opens the
comment again; a fence flipped from inside a comment; a marker line that opens a comment; rule 4 tried before
rule 2; a fence marker counted behind spaces only, behind the space and the tab only, or behind ASCII whitespace
only; a fence with no closing line dropped; the candidate test for the space and the tab only, or for ASCII
whitespace only. Round 4b, the review of those entries: each of the 28 blanks left out of the strip before a
marker (28 faults) or out of the candidate test (28), a marker counted behind three blanks at most or one at most
(2), and 21 shape faults (a marker of two characters, behind a quote mark, a bullet, a number or a heading mark,
or anywhere in the line; a closer that must run as long as the opener or follow bare; only the first fence pair
counted; a closing line that flips a fence; a marker line that opens a comment; a candidate in any case, with no
colon, with text before the `>`, with no `>`, with a longer word, behind a second `>` or a bullet, or with a blank
required after the `>`). A sweep of 123 scratch mutants of the writer (those faults and others) turns this file
RED for 113 of them; 7 turn only the locked scan tests RED (rule 4's own parts, held by the round-3 entries of w in
test_pin_pull_scan.py: which opener counts, the four characters after it, an opener past the line's start, rule 4
tried before rule 3); 3 change no answer of the writer, equivalent mutants (a fence reset at a closing line, where
the fence stands off already, and two rewrites of rule 1's closer test that say the same thing in other words).
Before round 4b, with the 17 tests of the old file: the same 123 mutants gave 35 RED in that file, 7 RED only in the
locked scan tests and 81 alive; 3 of the 81 change no answer of the writer, so 78 were gaps: 24 of the 28 blanks
before a marker and 24 of the 28 in a candidate, which no entry told from a blank left out, and 30 more (a strip cut
to a class of blanks, a marker behind three blanks or one at most, and the shape faults).
"""
import json
import os
import random
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_dashboard_match import (  # noqa: E402  explicit names only; `baseline` is re-exported as a fixture
    FIX, VARIANT_SEED, WRITER, assert_baseline, baseline, record_bytes, run_checked, sha256, variant_of)
from test_pin_pull import (  # noqa: E402  explicit names only; `writer_baseline` is re-exported as a fixture
    HEADER_RE, PIN_CANDIDATE_RE, PIN_LINE_RX, assert_writer_baseline, assert_writer_case, first_difference,
    inert_flags, oracle, parse_writer, pin_line_for, readonly_spec, run_writer_case, spec_bytes_now, split_lines,
    writer_baseline)
from test_pin_pull_scan import (  # noqa: E402  explicit names only (helpers, never a test function)
    G_TOKEN, answer, assert_checker_on, assert_rerun_unchanged, fixture_bytes, live_pins, mode_fields, other_mode,
    pin_fixture, spec_text_of)

__all__ = ["baseline", "writer_baseline"]  # the session baselines, used here as fixtures

SCAN_ORDER = pin_fixture("C-DASH-09")["scan_order"]
ENTRIES = SCAN_ORDER["cases"]
BY_NAME = {e["name"]: e for e in ENTRIES}
with open(os.path.join(FIX, "C-DASH-09.pin-order.json"), encoding="utf-8") as _f:  # round 4b: the blank sweeps
    PIN_ORDER = json.load(_f)
SWEEP = PIN_ORDER["blank_sweep"]
SWEEP_BLANKS = SWEEP["blanks"]  # "U+0085" -> its name, in code point order
SHAPE = PIN_ORDER["shape"]  # round 4b: the shapes of a marker, of a closer and of a pin candidate
SHAPE_ENTRIES = SHAPE["cases"]

# ---- the test's own reading of §0.3 and §0.5 (R17: from the claims' words, never from the writer) -------------
BLANKS = frozenset(" \t\x0b\x0c\r\x1c\x1d\x1e\x1f\x85\xa0     　"
                   + "".join(chr(c) for c in range(0x2000, 0x200B)))  # §0.3's 28; `\n` is the 29th and ends a line
ASCII_BLANKS = frozenset(" \t\n\r\x0b\x0c")
FAULT_MARKER_BLANKS = {"marker_behind_spaces_only": frozenset(" "),
                       "marker_behind_space_and_tab_only": frozenset(" \t"),
                       "marker_behind_ascii_whitespace_only": ASCII_BLANKS}
FAULT_CANDIDATE_BLANKS = {"candidate_blanks_space_and_tab_only": frozenset(" \t"),
                          "candidate_blanks_ascii_only": ASCII_BLANKS}
FAULTS = ["closing_line_reopens", "fence_flips_inside_comment", "marker_line_opens_comment", "rule_4_before_rule_2",
          *FAULT_MARKER_BLANKS, "unclosed_fence_dropped", *FAULT_CANDIDATE_BLANKS]
# round 4b (the blank sweeps): a fence marker counted behind a short run of blanks only, and one blank of §0.3 left out
# of the strip before the marker test (`marker_without_U+0085`) or out of the candidate test's `\s`
# (`candidate_without_U+0085`), one fault per blank
RUN_FAULTS = {"marker_after_three_blanks_at_most": 3, "marker_after_one_blank_at_most": 1}  # fault -> blanks allowed before a marker
SWEEP_FAULT = re.compile(r"(marker|candidate)_without_(U\+[0-9A-F]{4})")
# round 4b (the shapes): a marker of two backticks or of two tildes, a marker anywhere in the line, a marker behind a quote
# mark, a bullet, a list number or a heading mark, a line of backticks that counts only when no backtick follows its run
# (CommonMark's info string), a closer that must be as long as its opener or bare, fences that work for the first pair
# only; a candidate test that ignores case, that stops at the end of the word `pull` and wants no colon, that wants a
# blank after the `>`, that finds its `>` behind other text, that takes the `>` as optional, or that lets a longer word
# follow `pull`; and the two closing lines: a line that ends a comment and also flips the fence when it starts with a
# marker, a marker line that closes a fence and also opens a comment; a candidate test that takes a run of `>` marks
# or a bullet before the `>`
SHAPE_FAULTS = ["marker_two_backticks", "marker_two_tildes", "marker_anywhere_in_line", "marker_behind_a_quote_mark",
                "marker_behind_a_bullet", "marker_behind_a_number", "marker_behind_a_heading_mark",
                "marker_info_string_without_backtick", "fence_closer_at_least_as_long", "fence_closer_bare_only",
                "fence_only_the_first_pair", "candidate_case_insensitive", "candidate_word_boundary_not_colon",
                "candidate_blank_required_after_gt", "candidate_text_before_gt", "candidate_gt_optional",
                "candidate_longer_word", "closing_line_flips_fence", "closing_marker_line_opens_comment",
                "candidate_nested_gt", "candidate_behind_a_bullet"]
# the one mark a prefix fault lets stand before a marker, as the text of a line begins with it: a quote mark (blanks
# after it optional), a bullet, a list number, a heading mark (a blank after each of those)
PREFIX_FAULT_MARKS = {"marker_behind_a_quote_mark": r">[\s>]*", "marker_behind_a_bullet": r"[-*+]\s+",
                      "marker_behind_a_number": r"[0-9]+[.)]\s+", "marker_behind_a_heading_mark": r"#+\s+"}


def known_fault(fault):
    """One of the ten faults the eight round-4 entries name, a run fault, one blank of §0.3 left out, or a shape fault."""
    m = SWEEP_FAULT.fullmatch(fault)
    return fault in FAULTS or fault in RUN_FAULTS or fault in SHAPE_FAULTS or bool(m and m.group(2) in SWEEP_BLANKS)


def blanks_under(fault, side):
    """The blanks `side` (`marker` for the strip before the marker test, `candidate` for the candidate test's `\\s`)
    takes under `fault`: §0.3's 28 unless the fault narrows them."""
    narrowed = (FAULT_MARKER_BLANKS if side == "marker" else FAULT_CANDIDATE_BLANKS).get(fault)
    m = SWEEP_FAULT.fullmatch(fault or "")
    if narrowed is None and m and m.group(1) == side:
        narrowed = BLANKS - {chr(int(m.group(2)[2:], 16))}
    return BLANKS if narrowed is None else narrowed


def skip_blanks(text, i, blanks):
    while i < len(text) and text[i] in blanks:
        i += 1
    return i


def marker_line(text, blanks=BLANKS, max_run=None, fault=None):
    """Rule 2's test: the line's first non-blank characters are three backticks or `~~~` (when `max_run` is given, only
    behind that many blanks at most: a run fault; a shape fault widens the test to two backticks, two tildes, the marker
    anywhere in the line, or the marker behind a quote mark, a bullet, a list number or a heading mark, or narrows it to
    a run of backticks with no backtick after it)."""
    i = skip_blanks(text, 0, blanks)
    head = text[i:i + 3]
    if fault == "marker_two_backticks":
        return head[:2] == "``" or head == "~~~"
    if fault == "marker_two_tildes":
        return head[:2] == "~~" or head == "```"
    if fault == "marker_anywhere_in_line":
        return "```" in text or "~~~" in text
    if fault == "marker_info_string_without_backtick":  # a backtick after the run of backticks: no marker
        return head == "~~~" or (head == "```" and "`" not in text[i:].lstrip("`"))
    if fault in PREFIX_FAULT_MARKS:
        mark = re.match(PREFIX_FAULT_MARKS[fault], text[i:])
        return head in ("```", "~~~") or (mark is not None and text[i + mark.end():i + mark.end() + 3] in ("```", "~~~"))
    return (max_run is None or i <= max_run) and head in ("```", "~~~")


def marker_run(text, blanks=BLANKS):
    """The length of the run of one marker character the line starts with (after its blanks), and the text after that
    run with its blanks skipped."""
    i = skip_blanks(text, 0, blanks)
    j = i
    while j < len(text) and text[j] == text[i]:
        j += 1
    return j - i, text[skip_blanks(text, j, blanks):]


def closes_a_fence(fault, text, opened_with, blanks=BLANKS):
    """Whether a marker line closes the fence on. §0.3: any marker closes any fence, whatever follows it; the two closer
    faults narrow that (a run at least as long as the opener's, a run with nothing after it)."""
    run, after = marker_run(text, blanks)
    if fault == "fence_closer_at_least_as_long":
        return run >= opened_with
    if fault == "fence_closer_bare_only":
        return after == ""
    return True


def opens_a_comment(text):
    """Rule 4's test: the line holds `<!--`, and the text after the four characters of its last `<!--` holds no
    `-->`."""
    starts = [m.start() for m in re.finditer("(?=<!--)", text)]
    return bool(starts) and "-->" not in text[starts[-1] + 4:]


def pin_candidate(text, blanks=BLANKS, fault=None):
    """§0.5's candidate test `^\\s*>\\s*pull\\s*:`, its `\\s` the blanks given (§0.3's unless a fault narrows them); a
    shape fault ignores case, drops the colon (the end of the word `pull` ends the test), wants a blank after `>`, finds its
    `>` behind other text, takes the `>` as optional, lets a longer word follow `pull`, or takes a run of `>` marks or a
    bullet before the `>`."""
    if fault == "candidate_text_before_gt":  # no anchor: any `>` of the line may start the test
        return any(pin_candidate(text[k:], blanks) for k, c in enumerate(text) if c == ">")
    i = skip_blanks(text, 0, blanks)
    if fault == "candidate_behind_a_bullet" and text[i:i + 1] in ("-", "*", "+") and skip_blanks(text, i + 1, blanks) > i + 1:
        i = skip_blanks(text, i + 1, blanks)  # a bullet and the blanks after it, then the `>`
    if text[i:i + 1] == ">":
        j = skip_blanks(text, i + 1, blanks)
        if fault == "candidate_blank_required_after_gt" and j == i + 1:
            return False
        while fault == "candidate_nested_gt" and text[j:j + 1] == ">":  # more `>` marks, blanks between them optional
            j = skip_blanks(text, j + 1, blanks)
    elif fault == "candidate_gt_optional":  # `pull:` with no `>` at all
        j = i
    else:
        return False
    word = text[j:j + 4]
    if (word.lower() if fault == "candidate_case_insensitive" else word) != "pull":
        return False
    if fault == "candidate_word_boundary_not_colon":
        after = text[j + 4:j + 5]
        return not (after.isalnum() or after == "_")
    k = j + 4
    if fault == "candidate_longer_word":
        while k < len(text) and (text[k].isalnum() or text[k] == "_"):
            k += 1
    return text[skip_blanks(text, k, blanks):][:1] == ":"


def scan_rules(texts, fault=None, plain_markers=frozenset()):
    """§0.3's ordered scan: the rule (1-5) each line takes, top to bottom, fence and comment state off above line 1.
    `fault` reads the lines as one of the faults the claims name for the round-4 entries would (FAULTS, and the
    round-4b faults: RUN_FAULTS, the per-blank ones of the blank sweeps, and the marker, closer and closing-line faults of
    SHAPE_FAULTS);
    the test uses that reading only to prove that an entry separates its fault, never as an expectation."""
    blanks, max_run = blanks_under(fault, "marker"), RUN_FAULTS.get(fault)
    rules, fence, comment, opened_at, opened_with, closed_once = [], False, False, None, 0, False
    for n, t in enumerate(texts):
        is_marker = n not in plain_markers and marker_line(t, blanks, max_run, fault)
        if fault == "fence_only_the_first_pair" and closed_once:  # once a fence has closed, no marker counts any more
            is_marker = False
        if comment:  # rule 1: inert; a `-->` anywhere ends the comment; the line opens nothing, flips nothing
            rules.append(1)
            comment = "-->" not in t
            if fault == "closing_line_reopens" and not comment:
                comment = opens_a_comment(t)
            if fault == "fence_flips_inside_comment" and is_marker:
                fence = not fence
            if fault == "closing_line_flips_fence" and not comment and is_marker:  # only the line that ends the comment
                fence = not fence
            continue
        if fault == "rule_4_before_rule_2" and not fence and opens_a_comment(t):
            rules.append(4)
            comment = True
            continue
        if is_marker and not (fence and not closes_a_fence(fault, t, opened_with, blanks)):
            rules.append(2)  # rule 2: inert; fence state flips; nothing else on the line counts
            fence = not fence
            if fence:
                opened_at, opened_with = n, marker_run(t, blanks)[0]
            else:
                closed_once = True
            if fault == "marker_line_opens_comment":
                comment = opens_a_comment(t)
            if fault == "closing_marker_line_opens_comment" and not fence:  # only the marker line that closed a fence
                comment = opens_a_comment(t)
            continue
        if fence:  # rule 3
            rules.append(3)
            continue
        if opens_a_comment(t):  # rule 4
            rules.append(4)
            comment = True
            continue
        rules.append(5)  # live
    if fault == "unclosed_fence_dropped" and fence:  # read the marker that never closes as plain text, then again
        return scan_rules(texts, fault, plain_markers | {opened_at})
    return rules


def pin_reads_back(pin, fault=None):
    """C-DASH-09's read-back rule, as far as a fault reaches it: the pin line the writer would write stays live on its
    own under the reading's scan (rule 5) and is a candidate under the reading's candidate test. That line holds
    spaces, so a candidate test that leaves U+0020 out cannot read it."""
    text = pin.decode("utf-8")
    return scan_rules([text], fault) == [5] and pin_candidate(text, blanks_under(fault, "candidate"), fault)


def verdict_under(data, pin, fault=None):
    """The plain run's answer under a reading (record and path aside, both fine in every entry), in the writer's order
    of refusals (C-DASH-09: pin_duplicate, record_invalid, no_header, path_not_pinnable): pin_duplicate for two or more
    live candidates, no_header with no live header (a candidate or none), path_not_pinnable when the pin line the writer
    would write does not read back (pin_reads_back), then unchanged or replaced for one candidate, inserted for none."""
    lines = split_lines(data)
    texts = [ln[0].decode("utf-8", "replace") for ln in lines]
    live = [(t, ln[0]) for t, ln, r in zip(texts, lines, scan_rules(texts, fault)) if r == 5]
    cands = [raw for t, raw in live if pin_candidate(t, blanks_under(fault, "candidate"), fault)]
    if len(cands) >= 2:
        return "pin_duplicate"
    if not any(HEADER_RE.match(t) for t, _raw in live):
        return "no_header"
    if not pin_reads_back(pin, fault):
        return "path_not_pinnable"
    if cands:
        return "unchanged" if cands[0] == pin else "replaced"
    return "inserted"


def live_candidates(data):
    """1-based numbers of the live pin candidates under the test's own reading (rule 5 and §0.5's candidate test)."""
    texts = [ln[0].decode("utf-8", "replace") for ln in split_lines(data)]
    return [n + 1 for n, (t, r) in enumerate(zip(texts, scan_rules(texts))) if r == 5 and pin_candidate(t)]


# ---- the entry's own words: its lines, its blanks, its rules ----------------------------------------------------
def named_lines(tokens):
    """1-based numbers of the lines the entry writes out itself (every token that is not a `<G_spec:a-b>`)."""
    out, n = [], 0
    for t in tokens:
        m = G_TOKEN.fullmatch(t)
        if m:
            n += int(m.group(2) or m.group(1)) - int(m.group(1)) + 1
        else:
            n += 1
            out.append(n)
    return out


def expected_rules(e, shift):
    """The entry's `scan_rules` over its whole spec: `head` for the first lines, `rest` for every later one; the
    variant's blank lines above the title are live (rule 5)."""
    total = len(spec_text_of(e["spec_lines"]).split("\n")) - 1
    head = e["scan_rules"]["head"]
    return [5] * shift + head + [e["scan_rules"]["rest"]] * (total - len(head))


def code_points(text):
    return [f"U+{ord(c):04X}" for c in text if c in BLANKS]


def plain_verdict(e):
    want = e["expect"]["plain"]
    return want["action"] if want["exit"] == 0 else want["reason"]


def assert_entry_reads_as_named(e, before, pin, shift):
    """Before any run: every line the entry writes holds exactly the blanks it names, by code point; every pin
    candidate is well-formed to §0.5 except the lines listed in `malformed_pin_lines`, which must be candidates the
    format rejects; the test's own scan gives each line the rule the entry names, agrees with test_pin_pull's
    inert_flags and oracle, and gives the entry's answer; under each fault the entry names, the answer it lists."""
    lines = split_lines(before)
    texts = [ln[0].decode("utf-8") for ln in lines]
    assert all(ln[1] == b"\n" for ln in lines), "precondition: every line ends in LF"
    named = named_lines(e["spec_lines"])
    assert set(e["blanks"]) <= {str(n) for n in named}, (sorted(e["blanks"]), named, "precondition: blanks named off the entry's lines")
    for n in named:
        got = code_points(texts[n + shift - 1])
        assert got == e["blanks"].get(str(n), []), (n, texts[n + shift - 1], got, "precondition: the blanks the entry names")
    cands = [i + 1 for i, t in enumerate(texts) if pin_candidate(t)]
    assert cands == [i + 1 for i, t in enumerate(texts) if PIN_CANDIDATE_RE.match(t)], "§0.5's candidate test, read two ways"
    malformed = {n + shift for n in e.get("malformed_pin_lines", [])}
    assert malformed <= set(cands), (sorted(malformed), cands, "precondition: a listed line is a pin candidate")
    for n in cands:
        m = PIN_LINE_RX.fullmatch(texts[n - 1])
        if n in malformed:
            assert m is None, (n, "precondition: a listed pin candidate is one the format rejects")
        else:
            assert m and m.group(1) == "G_pull.json", (n, "precondition: every other pin candidate is well-formed")
    rules = scan_rules(texts)
    assert rules == expected_rules(e, shift), (rules, expected_rules(e, shift), "the rule each line takes (§0.3)")
    assert [r != 5 for r in rules] == inert_flags(texts), "the test's two readings of §0.3 disagree"
    want = plain_verdict(e)
    assert verdict_under(before, pin) == oracle(before, pin)[0] == want, (verdict_under(before, pin), oracle(before, pin)[0], want)
    for fault, under in e["faults"].items():
        assert known_fault(fault), fault
        got = verdict_under(before, pin, fault)
        assert got == under != want, (fault, got, under, want, "precondition: the entry separates the fault it names")


def assert_refusal_holds(root, run, plain):
    """C-DASH-10: a refusal's object is the same with and without --check (S at 0o444), and a refusal stays a
    refusal on a plain rerun; the bytes stay the original through both."""
    with readonly_spec(run, True):
        p2 = run_checked(root, run["argv"] + ["--check"], run["cwd"], script=WRITER)
    assert parse_writer(p2) == plain, (parse_writer(p2), plain)
    p3 = run_checked(root, run["argv"], run["cwd"], script=WRITER)
    assert parse_writer(p3) == plain, (parse_writer(p3), plain)
    assert spec_bytes_now(run) == run["before"], "a refusal changed the spec on a rerun"


def assert_whole_findings(cobj, run, want, shift):
    """When the entry names the checker's findings, the whole list (file, line, requirement, code, detail), and on
    a pin finding no record read (`pull` and `pull_sha256` null)."""
    if "findings" not in want:
        return
    expected = [dict(f, file=run["spec_arg"] if f["file"] == "spec" else f["file"], line=f["line"] + shift)
                for f in want["findings"]]
    assert cobj["findings"] == expected, (cobj["findings"], expected)
    assert cobj["pull"] is None and cobj["pull_sha256"] is None, cobj


def assert_scan_order_entry(root, e, rng=None):
    """One scan_order entry in both modes on fresh files (as a variant when rng is given); returns the two writer
    objects."""
    assert not e.get("missing"), f"the fixture holds no scan_order entry named {e['name']}"
    assert e["pull"] == "G_pull", "fixture precondition: the record is G_pull"
    base = {"name": e["name"], "script": "pin_pull.py", "spec_text": spec_text_of(e["spec_lines"])}
    info = None
    if rng is not None:
        base, info = variant_of(base, rng)
        print(f"variant: DASH_MATCH_TEST_SEED={VARIANT_SEED} {info}")
        assert "ACME" not in json.dumps(base, ensure_ascii=False) and "active" not in base["spec_text"], "precondition: the variant renamed the fixture"
    shift = info["shift"] if info else 0
    h = sha256(record_bytes(base))
    pin = f"> pull: G_pull.json sha256:{h}".encode("utf-8")
    before = fixture_bytes(e["spec_lines"], h, info)
    assert_entry_reads_as_named(e, before, pin, shift)
    objs, runs = {}, {}
    for mode in ("plain", "check"):
        case = dict(base, **mode_fields(e["expect"][mode], mode))
        (root / mode).mkdir()
        p, run = run_writer_case(root / mode, case)
        assert run["before"] == before and sha256(run["rec_bytes"]) == h, "precondition: the files the entry names"
        assert pin_line_for(run["spec_arg"], run["pull_arg"], h)[1] == pin, "precondition: the pin path is G_pull.json"
        objs[mode] = assert_writer_case(root / mode, p, run, case, named=False)
        runs[mode] = run
    plain, run = objs["plain"], runs["plain"]
    after = spec_bytes_now(run)
    want = e["bytes_after_plain"]
    expected = before if want == "identical" else fixture_bytes(want, h, info)
    assert after == expected, first_difference(after, expected)
    live = [n + shift for n in e["expect"]["plain"]["live_pin_lines"]]
    assert live_candidates(after) == live_pins(after) == live, (live_candidates(after), live_pins(after), live)
    if plain["exit"] == 0:
        assert [split_lines(after)[n - 1][0] for n in live] == [pin], "the one live pin is the line the writer would write"
    cobj = assert_checker_on(root / "plain", run, e["checker_after_plain"])
    assert_whole_findings(cobj, run, e["checker_after_plain"], shift)
    if plain["exit"] == 0 and plain["action"] in ("inserted", "replaced"):
        assert_rerun_unchanged(root / "plain", run, plain)
    if plain["exit"] == 1:
        assert_refusal_holds(root / "plain", run, plain)
    assert answer(objs["check"]) == other_mode(plain), (objs["check"], plain)
    assert spec_bytes_now(runs["check"]) == runs["check"]["before"] == before, "--check changed the spec"
    return objs


# ---- C-DASH-09 w (round 4), C-DASH-10 l: the eight scan_order entries ---------------------------------------------
GROUPS = {
    "rule_1_first": ["w_order_closing_line_opens_nothing", "w_order_marker_line_inside_a_comment_flips_nothing"],
    "rule_2_before_rule_4": ["w_order_marker_line_opens_no_comment"],
    "blanks_before_a_marker": ["w_order_tab_and_no_break_space_before_markers",
                               "w_order_form_feed_and_ideographic_space_before_markers"],
    "unclosed_fence": ["w_order_unclosed_fence_runs_to_end_of_file"],
    "blanks_of_a_candidate": ["w_order_pin_line_with_unicode_blanks_is_one_live_candidate",
                              "w_order_second_candidate_behind_unicode_blanks_is_a_duplicate"],
}


def group(name):
    """The group's entries by name; a name the fixture lost comes back as a stub the runner fails on (never a
    silently shorter parametrize list)."""
    return [BY_NAME.get(n, {"name": n, "missing": True}) for n in GROUPS[name]]


@pytest.mark.parametrize("entry", group("rule_1_first"), ids=lambda e: e["name"])
def test_c_dash_09_a_closing_line_opens_nothing_and_a_marker_line_inside_a_comment_flips_nothing(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 w (round 4), C-DASH-10 l: rule 1 comes first, and a line it takes
    does nothing else. The title, `<!--`, `--> <!--`, a zero-hash pin, G_spec's lines 3-20: the closing line opens
    nothing, so the pin is live: replaced at line 4. The title, `<!--`, a marker line, `-->`, a zero-hash pin: the
    marker line inside the comment flips nothing: replaced at line 5. Each: the whole bytes against the fixture
    and the oracle, the live pin from the test's own scan, the checker exit 0 with formulas 2, a rerun at 0o444
    unchanged; --check at 0o444 pin_drift, bytes identical. A writer whose closing line opens the comment again,
    or that flips the fence on a marker line inside a comment, reads the pin as inert and inserts a second pin
    after the title: the action, the bytes and the read-only oracle fail here."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert_scan_order_entry(tmp_path, entry)


@pytest.mark.parametrize("entry", group("rule_2_before_rule_4"), ids=lambda e: e["name"])
def test_c_dash_09_a_fence_marker_line_opens_a_fence_and_never_a_comment(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 w (round 4), C-DASH-10 l: rule 2 comes before rule 4. The title, a
    marker line that goes on with a space and `<!--`, `an example`, a marker line, a zero-hash pin, G_spec's lines
    3-20: the first marker line opens a fence and no comment, the second closes the fence, and the pin on line 5
    is live: replaced at line 5, the fenced lines kept byte for byte, the checker exit 0 with formulas 2, a rerun
    at 0o444 unchanged; --check at 0o444 pin_drift, bytes identical. A writer whose marker line opens a comment
    as well, or that tries rule 4 before rule 2, stays in comment state to end of file and inserts a second pin
    after the title."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert_scan_order_entry(tmp_path, entry)


@pytest.mark.parametrize("entry", group("blanks_before_a_marker"), ids=lambda e: e["name"])
def test_c_dash_09_any_blank_of_section_0_3_may_stand_before_a_fence_marker(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 w (round 4), C-DASH-10 l: the blanks before a marker are §0.3's,
    every one of them. The title, U+0009 and three backticks, a zero-hash pin, U+00A0 and `~~~`, the real pin,
    G_spec's lines 3-20; and the same with U+000C and `~~~` above the zero-hash pin and U+3000 and three backticks
    below it: the fence hides the zero-hash pin, the real pin is the one live candidate and already right:
    unchanged in both modes with S at 0o444, bytes identical, the checker exit 0 with formulas 2. The code point
    of each blank is asserted before the run. A writer that strips spaces only answers pin_duplicate on both; one
    that strips the space and the tab answers pin_duplicate on the second and, on the first, never leaves the
    fence and inserts a second pin; one that strips ASCII whitespace alone inserts on both."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert_scan_order_entry(tmp_path, entry)


@pytest.mark.parametrize("entry", group("unclosed_fence"), ids=lambda e: e["name"])
def test_c_dash_09_a_fence_that_never_closes_runs_to_end_of_file(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 w (round 4), C-DASH-10 l: rule 3 holds to end of file. G_spec with
    a marker line inserted as line 2 and no later one: the real pin on line 3 is inert, so the writer inserts
    after the title, the marker line and the old pin line kept byte for byte; the checker then exits 2
    zero_requirements (every requirement header sits below the marker); a rerun at 0o444 says unchanged; --check
    at 0o444 not_pinned, bytes identical. A writer that drops a fence with no closing line reads the real pin as
    live and answers unchanged."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert_scan_order_entry(tmp_path, entry)


@pytest.mark.parametrize("entry", group("blanks_of_a_candidate"), ids=lambda e: e["name"])
def test_c_dash_09_a_pin_candidate_takes_every_blank_of_section_0_3(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 w (round 4), C-DASH-10 l: the `\\s` of §0.5's candidate test is the
    blank of §0.3. The title, then U+000C, `>`, U+00A0, `pull:`, U+3000, `G_pull.json`, U+2003, `sha256:<H>`,
    U+00A0 as line 2: one live candidate that is not the pin line, so replaced, and the file becomes G_spec (the
    checker exit 0 with formulas 2, a rerun at 0o444 unchanged; --check pin_drift). G_spec with line 3 inserted as
    U+2003, `>`, U+000C, `pull`, U+00A0, `:`: two candidates, so exit 1 pin_duplicate in both modes with the
    identical object, on a plain rerun too, bytes unchanged, and the checker's whole verdict on S is
    [PULL_PIN_DUPLICATE line 3, detail the line stripped]. A writer whose candidate test knows the space and the
    tab only, or ASCII whitespace only, inserts a second pin on the first and answers unchanged on the second."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert_scan_order_entry(tmp_path, entry)


@pytest.mark.parametrize("entry", ENTRIES, ids=lambda e: e["name"])
def test_c_dash_09_and_10_scan_order_entries_hold_for_any_keys_area_and_line_offset(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-09, C-DASH-10 (variant) — every scan_order entry with random value keys, a random area id and
    1-3 blank lines above the title gives the same answer in both modes, the fixture's whole bytes under the same
    renames and shift, the live pins moved by the shift, the blanks and the rules of every line moved with them,
    and the checker's verdict. A writer that pattern-matches the fixture text, or counts lines from a fixed title
    line, fails here. DASH_MATCH_TEST_SEED=<seed> replays."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert_scan_order_entry(tmp_path, entry, random.Random(f"{VARIANT_SEED}:pin_pull_order:{entry['name']}"))


# ---- C-DASH-09 w (round 4b), C-DASH-10 l: the blank sweeps and the runs of blanks --------------------------------
def expand(template, cp):
    """The sweep's entry template for the blank `cp` ("U+0085"): `<BLANK>` becomes the character, `<CP>` its code point,
    `<HEX>` its code point's lower-case hex digits, `<NAME>` its name, in every string of the template (keys too)."""
    ch = chr(int(cp[2:], 16))
    subs = {"<BLANK>": ch, "<CP>": cp, "<HEX>": f"{ord(ch):04x}", "<NAME>": SWEEP_BLANKS[cp]}

    def walk(x):
        if isinstance(x, str):
            for token, value in subs.items():
                x = x.replace(token, value)
            return x
        if isinstance(x, list):
            return [walk(i) for i in x]
        if isinstance(x, dict):
            return {walk(k): walk(v) for k, v in x.items()}
        return x
    return walk(template)


CANDIDATE_EXCEPTIONS = SWEEP["candidate_exceptions"]  # blank -> {"why", "faults"}: an entry whose answer under its fault differs


def candidate_entry(cp):
    """The candidate template for the blank `cp`, with the exception the sweep lists for it, if any: the space is the one
    blank the writer's own pin line holds, so a candidate test without it cannot read that line back (path_not_pinnable
    in both modes) where one without any other blank sees no candidate and inserts."""
    e = expand(SWEEP["candidate"], cp)
    exception = CANDIDATE_EXCEPTIONS.get(cp)
    if exception:
        e["why"] += " For %s: %s" % (cp, exception["why"])
        e["faults"] = exception["faults"]
    return e


MARKER_ENTRIES = [expand(SWEEP["marker"], cp) for cp in SWEEP_BLANKS]
CANDIDATE_ENTRIES = [candidate_entry(cp) for cp in SWEEP_BLANKS]
RUN_ENTRIES = SWEEP["cases"]
SWEEP_ENTRIES = MARKER_ENTRIES + CANDIDATE_ENTRIES + RUN_ENTRIES


@pytest.mark.parametrize("entry", MARKER_ENTRIES, ids=lambda e: e["name"])
def test_c_dash_09_every_blank_of_section_0_3_alone_may_stand_before_a_fence_marker(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 w (round 4b), C-DASH-10 l: one entry for each of §0.3's 28 blanks, the
    blank alone before the marker. The title, the blank and three backticks, a zero-hash pin, the blank and three
    backticks again, the real pin, G_spec's lines 3-20: the fence hides the zero-hash pin, the real pin is the one
    live candidate and already right: unchanged in both modes with S at 0o444, bytes identical, the checker exit 0
    with formulas 2. The code point of the blank is asserted before the run. A writer whose strip before the marker
    test leaves that one blank out reads both lines as plain text and answers pin_duplicate (round 4 held four of the
    28: any other blank left out passed every test)."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert_scan_order_entry(tmp_path, entry)


@pytest.mark.parametrize("entry", CANDIDATE_ENTRIES, ids=lambda e: e["name"])
def test_c_dash_09_a_pin_candidate_takes_each_blank_of_section_0_3_alone(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 w (round 4b), C-DASH-10 l: one entry for each of §0.3's 28 blanks, the
    blank alone where the `\\s` of §0.5's candidate test stands. The title, then the blank, `>`, the blank, `pull`,
    the blank, `:`, the blank, `G_pull.json`, the blank, `sha256:<H>` as line 2, G_spec's lines 3-20: one live
    candidate, one the format rejects (the blank before the `:`) and that is not the pin line, so replaced, and the
    file becomes G_spec (the checker exit 0 with formulas 2, a rerun at 0o444 unchanged); --check pin_drift, bytes
    identical. A writer whose candidate test leaves that one blank out sees no candidate and inserts a second pin
    after the title (round 4 held four of the 28, the space only through the next sentence). The space is the one
    blank the pin line the writer would write holds: a writer whose candidate test leaves it out cannot read that
    line back as a pin and refuses path_not_pinnable in both modes, whatever the spec holds."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert_scan_order_entry(tmp_path, entry)


@pytest.mark.parametrize("entry", RUN_ENTRIES, ids=lambda e: e["name"])
def test_c_dash_09_a_run_of_blanks_may_stand_before_a_fence_marker(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 w (round 4b), C-DASH-10 l: §0.3 takes any run of blanks before a
    marker, never three at most (the indentation limit CommonMark sets for a fence) or one. Four spaces, and all 28
    blanks as one run in code point order, before the three backticks of each of the two marker lines that fence a
    zero-hash pin: the real pin is the one live candidate: unchanged in both modes with S at 0o444, bytes identical,
    the checker exit 0 with formulas 2. A writer that counts a marker behind three blanks at most, or behind one,
    answers pin_duplicate."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert_scan_order_entry(tmp_path, entry)


@pytest.mark.parametrize("entry", SWEEP_ENTRIES, ids=lambda e: e["name"])
def test_c_dash_09_and_10_blank_sweep_entries_hold_for_any_keys_area_and_line_offset(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-09, C-DASH-10 (variant) — every blank-sweep entry and every run entry with random value keys, a
    random area id and 1-3 blank lines above the title gives the same answer in both modes, the fixture's whole bytes
    under the same renames and shift, the live pins moved by the shift, the blanks and the rules of every line moved
    with them, and the checker's verdict. DASH_MATCH_TEST_SEED=<seed> replays."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert_scan_order_entry(tmp_path, entry, random.Random(f"{VARIANT_SEED}:pin_pull_order_sweep:{entry['name']}"))


# ---- C-DASH-09 w (round 4b), C-DASH-10 l: the shapes of a marker, of a closer and of a pin candidate ---------------
SHAPE_GROUPS = {
    "marker": ["w_order_two_backticks_open_no_fence", "w_order_two_tildes_open_no_fence",
               "w_order_backticks_after_text_open_no_fence", "w_order_tildes_after_text_open_no_fence",
               "w_order_a_marker_behind_a_quote_a_bullet_a_number_or_a_heading_mark_is_no_marker"],
    "fence": ["w_order_a_shorter_marker_closes_a_fence_opened_with_an_info_string",
              "w_order_a_marker_of_another_kind_with_text_after_it_closes_a_fence",
              "w_order_a_second_fence_pair_hides_its_pin",
              "w_order_a_backtick_after_the_marker_still_makes_a_marker_line"],
    "closing": ["w_order_the_line_that_closes_a_comment_flips_no_fence_whatever_it_shows",
                "w_order_the_marker_line_that_closes_a_fence_opens_no_comment"],
    "candidate": ["w_order_a_capital_pull_line_is_no_pin_candidate",
                  "w_order_a_pull_line_without_a_colon_is_no_pin_candidate",
                  "w_order_a_line_with_text_before_the_gt_is_no_pin_candidate",
                  "w_order_a_line_without_a_gt_is_no_pin_candidate",
                  "w_order_a_longer_word_than_pull_is_no_pin_candidate",
                  "w_order_a_pin_behind_a_second_quote_mark_or_a_bullet_is_no_pin_candidate",
                  "w_order_a_pin_line_with_no_blank_after_the_gt_is_a_candidate"],
}
SHAPE_BY_NAME = {e["name"]: e for e in SHAPE_ENTRIES}


def shape_group(name):
    """The group's shape entries by name; a name the fixture lost comes back as a stub the runner fails on."""
    return [SHAPE_BY_NAME.get(n, {"name": n, "missing": True}) for n in SHAPE_GROUPS[name]]


@pytest.mark.parametrize("entry", shape_group("marker"), ids=lambda e: e["name"])
def test_c_dash_09_a_fence_marker_line_starts_with_three_backticks_or_three_tildes(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 w (round 4b), C-DASH-10 l: rule 2's marker is three backticks or `~~~` as
    the first non-blank characters of the line, nothing shorter, nothing later and nothing in front. The title, one line
    of text as line 2 (``code`` span; ~~struck~~ out; see ``` below; see ~~~ below), G_spec's lines 2-20: line 2 is live
    text, the real pin on line 3 is the one live candidate and already right: unchanged in both modes with S at 0o444,
    bytes identical, the checker exit 0 with formulas 2. The title, four lines that each put a mark before three
    backticks (`> ```, `- ```, `1. ```, `# ```), G_spec's lines 2-20: all four are live text and the real pin on line 6
    is the one live candidate: unchanged in both modes. A writer that counts two backticks, two tildes, a marker anywhere
    in the line, or a marker behind a quote mark, a bullet, a list number or a heading mark opens a fence on line 2 (on
    the line that carries its mark in the last entry), reads the real pin as inert, and inserts a second pin after the
    title. One line to an entry, one line of each mark in the last: a writer that counted both kinds of two, or two of
    the four marks, would close the fence again on a second such line."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert_scan_order_entry(tmp_path, entry)


@pytest.mark.parametrize("entry", shape_group("fence"), ids=lambda e: e["name"])
def test_c_dash_09_any_marker_line_flips_the_fence_whatever_it_shows_and_whatever_follows_it(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 w (round 4b), C-DASH-10 l: a fence marker line flips fence state whichever
    marker it shows and whatever follows the marker (an info string, a fourth backtick, a backtick); any marker closes
    any fence, and the fence opens again after it closed. Four backticks and an info string, a zero-hash pin, three
    backticks; three backticks, a zero-hash pin, four tildes and text; two fences in a row, the second round a zero-hash
    pin; a line of three backticks, x and three backticks again, a zero-hash pin, three backticks: each hides its zero-hash
    pin, the real pin is the one live candidate and already right: unchanged in both modes with S at 0o444, bytes
    identical, the checker exit 0 with formulas 2. A writer that closes a fence only with a marker at least as long as its
    opener, or only with a bare one, never leaves the fence and inserts a second pin after the title; one whose fences
    work for the first pair only reads the zero-hash pin of the second as a live candidate: pin_duplicate; one that bars
    a backtick from the text after a run of backticks reads the first line of the last entry as text, finds the zero-hash
    pin live, and answers replaced."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert_scan_order_entry(tmp_path, entry)


@pytest.mark.parametrize("entry", shape_group("closing"), ids=lambda e: e["name"])
def test_c_dash_09_a_line_that_closes_a_comment_or_a_fence_does_nothing_besides_closing_it(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 w (round 4b), C-DASH-10 l: the line that ends a comment (rule 1) and the
    marker line that closes a fence (rule 2) end their state and count for nothing else. The title, `<!--`, a line of
    three backticks and `-->`, a zero-hash pin, G_spec's lines 3-20: line 3 ends the comment and flips no fence, so the
    zero-hash pin on line 4 is the one live candidate. The title, three backticks, a marker line that goes on with `<!--`,
    a zero-hash pin, G_spec's lines 3-20: line 3 closes the fence and opens no comment, so again the zero-hash pin on line
    4 is the one live candidate. Each: exit 0 with action replaced and the pin on line 4 now the pin line the writer would
    write, the rest of the file as it was; --check exit 1 pin_drift with the identical bytes; a plain rerun unchanged; the
    checker exit 0 with formulas 2. A writer that flips the fence on the closing line of a comment, or opens a comment on
    the line that closes a fence, reads the pin and every later line as inert, finds no live candidate, and inserts a
    second pin after the title."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert_scan_order_entry(tmp_path, entry)


@pytest.mark.parametrize("entry", shape_group("candidate"), ids=lambda e: e["name"])
def test_c_dash_09_a_pin_candidate_is_a_lower_case_pull_and_a_colon_with_any_blanks_or_none_between(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-09, C-DASH-10 — C-DASH-09 w (round 4b), C-DASH-10 l: §0.5's candidate test is `^\\s*>\\s*pull\\s*:`:
    `pull` in lower case, then the colon, and any number of blanks, none included, between the parts. G_spec with a line
    above its real pin that reads like a pin and is none (`> Pull:` and a zero hash; `> pull before you push`; `see >
    pull:` and a zero hash; `pull:` and a zero hash; `> pulled:` and a zero hash; `>> pull:` and a zero hash with `- >
    pull:` and a zero hash below it): the real pin is the one live candidate and already right: unchanged in both modes
    with S at 0o444, bytes identical, the checker exit 0 with formulas 2.
    G_spec with a zero-hash `>pull:` line, no blank after the `>`, as line 3: two candidates, so exit 1 pin_duplicate in
    both modes with the identical object, and the checker's verdict is [PULL_PIN_DUPLICATE line 3]. A writer whose test
    ignores case, ends at the word `pull` and wants no colon, finds its `>` behind text, takes the `>` as optional, lets a
    longer word follow `pull`, takes a run of `>` marks, or takes a bullet before the `>` answers pin_duplicate on the
    first six (one extra candidate each; the last entry holds one line of each of the two last kinds); one that wants a
    blank after the `>` answers unchanged on the last."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert_scan_order_entry(tmp_path, entry)


@pytest.mark.parametrize("entry", SHAPE_ENTRIES, ids=lambda e: e["name"])
def test_c_dash_09_and_10_shape_entries_hold_for_any_keys_area_and_line_offset(baseline, writer_baseline, tmp_path, entry):
    """@claim C-DASH-09, C-DASH-10 (variant) — every shape entry with random value keys, a random area id and 1-3 blank
    lines above the title gives the same answer in both modes, the fixture's whole bytes under the same renames and shift,
    the live pins moved by the shift, the blanks and the rules of every line moved with them, and the checker's verdict.
    DASH_MATCH_TEST_SEED=<seed> replays."""
    assert_baseline(baseline)
    assert_writer_baseline(writer_baseline)
    assert_scan_order_entry(tmp_path, entry, random.Random(f"{VARIANT_SEED}:pin_pull_order_shape:{entry['name']}"))


# ---- the fixture-shape guard ---------------------------------------------------------------------------------------
NAMES = [n for names in GROUPS.values() for n in names]
CLAIMED_FAULTS = {  # C-DASH-09 w, round 4: the plain run's answer under each fault the claims name for the entry
    "w_order_closing_line_opens_nothing": {"closing_line_reopens": "inserted"},
    "w_order_marker_line_inside_a_comment_flips_nothing": {"fence_flips_inside_comment": "inserted"},
    "w_order_marker_line_opens_no_comment": {"marker_line_opens_comment": "inserted", "rule_4_before_rule_2": "inserted"},
    "w_order_tab_and_no_break_space_before_markers": {
        "marker_behind_spaces_only": "pin_duplicate", "marker_behind_space_and_tab_only": "inserted",
        "marker_behind_ascii_whitespace_only": "inserted"},
    "w_order_form_feed_and_ideographic_space_before_markers": {
        "marker_behind_spaces_only": "pin_duplicate", "marker_behind_space_and_tab_only": "pin_duplicate",
        "marker_behind_ascii_whitespace_only": "inserted"},
    "w_order_unclosed_fence_runs_to_end_of_file": {"unclosed_fence_dropped": "unchanged"},
    "w_order_pin_line_with_unicode_blanks_is_one_live_candidate": {
        "candidate_blanks_space_and_tab_only": "inserted", "candidate_blanks_ascii_only": "inserted"},
    "w_order_second_candidate_behind_unicode_blanks_is_a_duplicate": {
        "candidate_blanks_space_and_tab_only": "unchanged", "candidate_blanks_ascii_only": "unchanged"},
}
JSON_STRING = re.compile(r'"(?:[^"\\]|\\.)*"')
KEY_COLON = re.compile(r"\s*:")
LINE_KEYS = {"spec_lines", "bytes_after_plain", "detail"}  # the strings that stand for a spec's text


def raw_line_literals(path, key, expected):
    """The raw JSON literals of every string under LINE_KEYS in the file's sub-list `key`, as written."""
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    assert raw.count(f'"{key}"') == 1, f"one {key} key"
    i = raw.index(":", raw.index(f'"{key}"')) + 1
    while raw[i] in " \n":
        i += 1
    obj, end = json.JSONDecoder().raw_decode(raw, i)
    assert obj == expected, "the raw region decodes to the sub-list the tests read"
    region, last_key, out = raw[i:end], None, []
    for m in JSON_STRING.finditer(region):
        if KEY_COLON.match(region, m.end()):
            last_key = json.loads(m.group(0))
        elif last_key in LINE_KEYS:
            out.append(m.group(0))
    return out


def test_c_dash_09_scan_order_lists_eight_entries_every_blank_by_code_point_and_every_fault():
    """@claim C-DASH-09, C-DASH-10 — the fixture-shape guard of the round-4 entries: pytest silently skips a
    parametrized test whose list comes up empty, so the sub-list must hold exactly the eight entries the claims
    name (C-DASH-09 w, round 4), each in one test group, each naming the faults the claims give it with the answer
    the claims give under each, and together all ten faults. §0.3's 28 blanks, listed here by code point, are
    exactly the characters str.isspace() and the `\\s` of a str pattern take besides `\\n`. Every string that
    stands for a spec's text (a line, a finding's detail) writes each blank as a JSON \\u escape in the raw file,
    never as the raw character, so an editor cannot swap one blank for another unseen."""
    assert [e["name"] for e in ENTRIES] == NAMES, [e["name"] for e in ENTRIES]
    assert len(NAMES) == len(set(NAMES)) == 8, NAMES
    assert all(e["claim_case"] == "C-DASH-09 w (round 4)" for e in ENTRIES), [e["claim_case"] for e in ENTRIES]
    assert sorted(SCAN_ORDER["faults"]) == sorted(FAULTS) and len(FAULTS) == 10, sorted(SCAN_ORDER["faults"])
    assert {e["name"]: e["faults"] for e in ENTRIES} == CLAIMED_FAULTS
    assert set().union(*(e["faults"] for e in ENTRIES)) == set(FAULTS), "a fault no entry stands for"
    every = [chr(c) for c in range(sys.maxunicode + 1)]
    blank = re.compile(r"\s")
    assert len(BLANKS) == 28 and "\n" not in BLANKS
    assert BLANKS == {c for c in every if c.isspace()} - {"\n"} == {c for c in every if blank.fullmatch(c)} - {"\n"}
    literals = raw_line_literals(os.path.join(FIX, "C-DASH-09.pin.json"), "scan_order", SCAN_ORDER)
    assert len(literals) == sum(len(e["spec_lines"]) + (len(e["bytes_after_plain"]) if isinstance(e["bytes_after_plain"], list) else 1)
                                + len(e["checker_after_plain"].get("findings", [])) for e in ENTRIES), len(literals)
    raw_blanks = [lit for lit in literals if any(c.isspace() for c in lit)]
    assert raw_blanks == [], ("a raw blank in a line: write it as a JSON \\u escape", raw_blanks)
    assert any("\\u00a0" in lit for lit in literals) and any("\\u0009" in lit for lit in literals), "the blanks are escapes"


CLAIMED_SWEEP_FAULTS = {  # C-DASH-09 w, round 4b: the plain run's answer under each fault the claims name for the entries
    "marker": lambda cp: {f"marker_without_{cp}": "pin_duplicate"},
    "candidate": lambda cp: {f"candidate_without_{cp}": "path_not_pinnable" if cp == "U+0020" else "inserted"},
    "run": {"marker_after_three_blanks_at_most": "pin_duplicate", "marker_after_one_blank_at_most": "pin_duplicate"},
}


def test_c_dash_09_pin_order_fixture_gives_each_of_the_28_blanks_its_own_entry_in_both_places_and_names_every_fault():
    """@claim C-DASH-09, C-DASH-10 — the fixture-shape guard of the round-4b entries (fixtures/known-bad/
    C-DASH-09.pin-order.json): pytest silently skips a parametrized test whose list comes up empty, so the file must
    expand to exactly 28 marker entries, 28 candidate entries and the two run entries the claims name (C-DASH-09 w,
    round 4b), in this order, each with a name of its own, the code point of its blank in the name, and the faults the
    claims give it with the answer under each; the sweep's own list of blanks is §0.3's 28 by code point, in code point
    order, the characters str.isspace() and the `\\s` of a str pattern take besides `\\n`; every fault the sweep
    lists has an entry that stands for it; and the one exception to the candidate template's answer under its fault
    (the space: path_not_pinnable, not inserted) is the one the sweep lists. The file holds nothing but ASCII, so an
    editor cannot swap one blank for another unseen, and every string that stands for a spec's text writes each blank
    as a JSON \\u escape."""
    assert PIN_ORDER["claim"] == "C-DASH-09" and sorted(PIN_ORDER) == ["blank_sweep", "claim", "shape", "why"], sorted(PIN_ORDER)
    assert sorted(SWEEP) == ["blanks", "candidate", "candidate_exceptions", "cases", "faults", "marker", "why"], sorted(SWEEP)
    assert list(CANDIDATE_EXCEPTIONS) == ["U+0020"], "the space is the one blank whose candidate fault answers path_not_pinnable"
    assert list(SWEEP_BLANKS) == [f"U+{ord(c):04X}" for c in sorted(BLANKS)], list(SWEEP_BLANKS)
    assert len(SWEEP_BLANKS) == 28 and all(n.strip() == n and n for n in SWEEP_BLANKS.values()), SWEEP_BLANKS
    assert len(set(SWEEP_BLANKS.values())) == 28, "a name for two blanks"
    assert [e["name"] for e in MARKER_ENTRIES] == [f"w_order_marker_behind_u{ord(c):04x}" for c in sorted(BLANKS)]
    assert [e["name"] for e in CANDIDATE_ENTRIES] == [f"w_order_candidate_with_u{ord(c):04x}" for c in sorted(BLANKS)]
    assert [e["name"] for e in RUN_ENTRIES] == ["w_order_four_spaces_before_a_marker",
                                                "w_order_all_28_blanks_in_one_run_before_a_marker"], RUN_ENTRIES
    assert len(SWEEP_ENTRIES) == 58 == len({e["name"] for e in SWEEP_ENTRIES}) and not {e["name"] for e in SWEEP_ENTRIES} & set(NAMES)
    assert all(e["claim_case"] == "C-DASH-09 w (round 4b)" for e in SWEEP_ENTRIES), [e["claim_case"] for e in SWEEP_ENTRIES]
    for cp, e in zip(SWEEP_BLANKS, MARKER_ENTRIES):
        assert e["faults"] == CLAIMED_SWEEP_FAULTS["marker"](cp), (e["name"], e["faults"])
        assert e["blanks"]["2"] == e["blanks"]["4"] == [cp], (e["name"], e["blanks"])
    for cp, e in zip(SWEEP_BLANKS, CANDIDATE_ENTRIES):
        assert e["faults"] == CLAIMED_SWEEP_FAULTS["candidate"](cp), (e["name"], e["faults"])
        assert e["blanks"]["2"] == [cp] * 5, (e["name"], e["blanks"])
    assert all(e["faults"] == CLAIMED_SWEEP_FAULTS["run"] for e in RUN_ENTRIES), [e["faults"] for e in RUN_ENTRIES]
    used = {f for e in SWEEP_ENTRIES for f in e["faults"]}
    assert all(known_fault(f) for f in used), sorted(used)
    listed = set(SWEEP["faults"])
    assert listed == set(RUN_FAULTS) | {"marker_without_<CP>", "candidate_without_<CP>"}, sorted(listed)
    assert used == set(RUN_FAULTS) | {f"{side}_without_{cp}" for side in ("marker", "candidate") for cp in SWEEP_BLANKS}
    path = os.path.join(FIX, "C-DASH-09.pin-order.json")
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    assert raw.isascii() and not [c for c in raw if c.isspace() and c not in " \n"], "a raw blank or non-ASCII character in the file"
    literals = raw_line_literals(path, "blank_sweep", SWEEP)
    templates = [SWEEP["marker"], SWEEP["candidate"], *RUN_ENTRIES]
    assert len(literals) == sum(len(e["spec_lines"]) + (len(e["bytes_after_plain"]) if isinstance(e["bytes_after_plain"], list) else 1)
                                + len(e["checker_after_plain"].get("findings", [])) for e in templates), len(literals)
    assert [lit for lit in literals if any(c.isspace() for c in lit)] == [], "a raw blank in a line: write it as a JSON \\u escape"
    assert any("\\u00a0" in lit for lit in literals) and any("\\u0009" in lit for lit in literals), "the blanks are escapes"


CLAIMED_SHAPE_FAULTS = {  # C-DASH-09 w, round 4b: the plain run's answer under each fault the claims name for a shape entry
    "w_order_two_backticks_open_no_fence": {"marker_two_backticks": "inserted"},
    "w_order_two_tildes_open_no_fence": {"marker_two_tildes": "inserted"},
    "w_order_backticks_after_text_open_no_fence": {"marker_anywhere_in_line": "inserted"},
    "w_order_tildes_after_text_open_no_fence": {"marker_anywhere_in_line": "inserted"},
    "w_order_a_marker_behind_a_quote_a_bullet_a_number_or_a_heading_mark_is_no_marker": {
        "marker_behind_a_quote_mark": "inserted", "marker_behind_a_bullet": "inserted", "marker_behind_a_number": "inserted",
        "marker_behind_a_heading_mark": "inserted"},
    "w_order_a_shorter_marker_closes_a_fence_opened_with_an_info_string": {"fence_closer_at_least_as_long": "inserted"},
    "w_order_a_marker_of_another_kind_with_text_after_it_closes_a_fence": {"fence_closer_bare_only": "inserted"},
    "w_order_a_second_fence_pair_hides_its_pin": {"fence_only_the_first_pair": "pin_duplicate"},
    "w_order_a_backtick_after_the_marker_still_makes_a_marker_line": {"marker_info_string_without_backtick": "replaced"},
    "w_order_the_line_that_closes_a_comment_flips_no_fence_whatever_it_shows": {"closing_line_flips_fence": "inserted"},
    "w_order_the_marker_line_that_closes_a_fence_opens_no_comment": {"closing_marker_line_opens_comment": "inserted"},
    "w_order_a_capital_pull_line_is_no_pin_candidate": {"candidate_case_insensitive": "pin_duplicate"},
    "w_order_a_pull_line_without_a_colon_is_no_pin_candidate": {"candidate_word_boundary_not_colon": "pin_duplicate"},
    "w_order_a_line_with_text_before_the_gt_is_no_pin_candidate": {"candidate_text_before_gt": "pin_duplicate"},
    "w_order_a_line_without_a_gt_is_no_pin_candidate": {"candidate_gt_optional": "pin_duplicate"},
    "w_order_a_longer_word_than_pull_is_no_pin_candidate": {"candidate_longer_word": "pin_duplicate"},
    "w_order_a_pin_behind_a_second_quote_mark_or_a_bullet_is_no_pin_candidate": {
        "candidate_nested_gt": "pin_duplicate", "candidate_behind_a_bullet": "pin_duplicate"},
    "w_order_a_pin_line_with_no_blank_after_the_gt_is_a_candidate": {"candidate_blank_required_after_gt": "unchanged"},
}


def test_c_dash_09_pin_order_fixture_lists_the_eighteen_shape_entries_and_names_every_shape_fault():
    """@claim C-DASH-09, C-DASH-10 — the fixture-shape guard of the round-4b shape entries (the `shape` sub-list of
    fixtures/known-bad/C-DASH-09.pin-order.json): pytest silently skips a parametrized test whose list comes up empty, so
    the sub-list must hold exactly the eighteen entries the claims name (C-DASH-09 w, round 4b), in this order, each in one test
    group, each with the faults the claims give it and the answer under each, and together all twenty-one shape faults, every one
    of which the sub-list also describes. Every string that stands for a spec's text writes each blank as a JSON \\u escape
    in the raw file, so an editor cannot swap one blank for another unseen."""
    assert sorted(SHAPE) == ["cases", "faults", "why"], sorted(SHAPE)
    names = [n for group_names in SHAPE_GROUPS.values() for n in group_names]
    assert [e["name"] for e in SHAPE_ENTRIES] == names and len(names) == len(set(names)) == 18, [e["name"] for e in SHAPE_ENTRIES]
    assert not set(names) & ({e["name"] for e in SWEEP_ENTRIES} | set(NAMES)), "a name shared with another group"
    assert all(e["claim_case"] == "C-DASH-09 w (round 4b)" for e in SHAPE_ENTRIES), [e["claim_case"] for e in SHAPE_ENTRIES]
    assert {e["name"]: e["faults"] for e in SHAPE_ENTRIES} == CLAIMED_SHAPE_FAULTS
    assert len(SHAPE_FAULTS) == len(set(SHAPE_FAULTS)) == 21 and sorted(SHAPE["faults"]) == sorted(SHAPE_FAULTS), sorted(SHAPE["faults"])
    assert set().union(*(e["faults"] for e in SHAPE_ENTRIES)) == set(SHAPE_FAULTS), "a fault no entry stands for"
    assert all(known_fault(f) for e in SHAPE_ENTRIES for f in e["faults"])
    path = os.path.join(FIX, "C-DASH-09.pin-order.json")
    literals = raw_line_literals(path, "shape", SHAPE)
    assert len(literals) == sum(len(e["spec_lines"]) + (len(e["bytes_after_plain"]) if isinstance(e["bytes_after_plain"], list) else 1)
                                + len(e["checker_after_plain"].get("findings", [])) for e in SHAPE_ENTRIES), len(literals)
    assert [lit for lit in literals if any(c.isspace() for c in lit)] == [], "a raw blank in a line: write it as a JSON \\u escape"
    assert any("\\u0020" in lit for lit in literals), "the blanks are escapes"
