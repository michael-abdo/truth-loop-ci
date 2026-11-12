"""Round-4 and round-4b tests for dashboard_match.py, the scan lane: C-DASH-02 z and C-DASH-03 l, m (truth-loop v2).

Claims: docs/specs/dashboard-match-claims.md, section 0.3 (the ordered scan R-DASH-03 gives since commit 7d82081:
five rules tried in order, the first that fits deciding a line alone, and "blank" = the 28 characters
str.isspace() names), section 0.5 (a pin candidate is a live line of that scan, its blanks hold in the candidate
test and in the format, and the pin's path resolves by name, commit 599a8da), section 2 (loophole 45, the round-4
mutation sweep). Known-bad fixtures: the sub-list `scan_order` of fixtures/known-bad/C-DASH-02.formula.json (z,
7 entries) and the sub-lists `scan_order` (l, 7 entries) and `path_by_name` (m, 3 runs) of C-DASH-03.json. Every
entry names its spec lines one by one, each blank written as a JSON \\u escape. The round-4b review sweeps read
fixtures/known-bad/C-DASH-02.scan.json (groups z8, z9) and C-DASH-03.scan.json (groups l8, l9, l10): a group holds
its line patterns, its placeholders, the blanks or probes it takes, its kills and its whole expectation.

Shared machinery comes by explicit import (never a test function): from test_dashboard_match.py the §0.7
documents, the session baseline, materialize() and the subprocess runner with its read-only tree oracle, parse()
and the whole-object compare, the variant machinery; from test_dashboard_match_formula.py the reference checker,
whose inert-line scan takes up §0.3's five numbered rules from the claim (a first-fit rule table over the
claim's own 28 blanks), never from the script. So the §0.8 evidence floor holds as it is: each run is a separate
`python3 -I` process with a PATH-only env from an empty cwd, its exit code and whole stdout object compared at
once, the green baseline asserted first.

Own oracles (R17), asserted before the script runs:
  lines   each entry's lines equal the claim's, transcribed here with Python escapes; the code point that opens
          each line the entry inserts is asserted, and the raw fixture text must write every blank of those lines
          as a \\u escape, so an entry cannot lose its blank to an editor; the reference's 28 blanks equal what
          str.isspace() and `\\s` name on this interpreter (U+200B and U+FEFF not among them);
  rules   for the lines an entry is about, the rule of §0.3 that decides the line and every rule 1-4 that fits it
          (the line two rules could claim), from the reference's rule table;
  verdict the reference checker over the entry's own text (formulas, blocks, every finding; for the pin side,
          §0.5's candidate test and format as string steps, cross-checked against the claim's regexes) gives the
          fixture's whole expectation; every MISMATCH detail is plain Python over the record's values;
  faults  each of the ten faults the round-4 sweep found alive (section 2), read by the same reference with one
          rule of its table swapped or its blanks narrowed, gives the verdict the claim gives that fault, and an
          entry's `kills` lists exactly the faults whose reading changes its verdict (the core counterfactual:
          the entry tells each fault it names apart from the claim). The union of z and l kills all ten.
  m       the folders and the link are the test's own (`b/link` -> `a/real`, no `a/rec`), the by-name path is the
          text the test builds, cross-checked with os.path.normpath, and os.path.realpath names a missing file;
          the third run passes --spec relative, from the test's folder, so `pull` stays relative;
  sweeps  (round 4b review: the entries above name four blanks and no character that stands for none, T14)
          z8 and l8 run each of the 28 blanks alone and all 28 together, before fence markers (z8) and at the
          five places of a well-formed pin and the three of a malformed candidate (l8); z9 and l9 run every
          other code point of the Basic Multilingual Plane (63,457 per marker form and for the path pack, 63,458 at
          the first two candidate places, 63,457 at the third) and sixteen astral probes, each set in one spec, as a
          candidate for "blank"; l9's format places take 21 characters by category (a place sees one character
          per run); l10 hides the pin behind a fence nothing closes. The 28 transcribed blanks must equal what
          str.isspace() and `\\s` name over all of Unicode; the probe sets come from the interpreter; before each
          run the reference reads, one probe at a time, each fault the group names (F12-F17) as the claim says.
z and l (their sweeps too) also run as a variant (random value keys, a random area id, 1-3 blank lines above the
title) from DASH_MATCH_TEST_SEED, the reference agreeing on the variant's text; m has no variant pass (its folders
matter, not its lines). One test per sub-list runs with no parameters, so a sub-list emptied or thinned reads red
and never skips.

Status today: GREEN on dashboard_match.py as it stands (its scan already tries the rules in R-DASH-03's order with
str.isspace() blanks, and its pin path is normpath by name). RED, shown on scratch copies of the script, under each
fault an entry's `kills` names: a closing line that opens the comment again (z1, l1); a fence flipped from inside
a comment (z2, l2); a fence marker line that opens a comment (z3, z4, l3); rule 4 tried before rule 2 (z3, l3); a
fence marker counted behind spaces only, behind the space and the tab only, or behind ASCII whitespace only (z5,
z6, l4, l5); a fence with no closing line dropped (z7); the pin-candidate test for the space and the tab only, or
for ASCII whitespace only (l6, l7); the pin's path resolved through os.path.realpath (m).
Round 4b review: GREEN on the same script. RED, on scratch copies, under the faults the sweeps add: a fence test that
lacks one of the 28 blanks (z8, F12) or counts one more character (z9, F13); a pin candidate test and format that
lack one blank (l8, F14), a format alone that lacks one (l8, F15); a candidate test (l9, F16) or a format (l9, F17)
that counts one more character; a fence with no closing line dropped on the pin side (l10, F8); the pin's path
made absolute for a relative --spec (m run 3, F18). Limits the claims text states: the format's places take 21
characters and the astral probes sixteen, and a format widened alone before `>` or between `>` and `pull`
changes no output, so only the candidate runs see that character.
"""
import functools
import json
import os
import random
import re
import string
import sys
import unicodedata

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_dashboard_match import (  # noqa: E402  explicit names only; `baseline` is re-exported as a fixture
    FIX, G_NOW, G_PULL_BYTES, G_REQUIREMENT_IDS, G_SPEC_LINES, G_SPEC_TEXT, TOP_KEYS, VARIANT_SEED, apply_edits,
    assert_baseline,
    assert_case, baseline, case_ids, check_oracles, expected_object, fill_hash, fixture, mismatch_detail, parse,
    record_bytes, rename_keys, run_case, run_checked, sha256, variant_of)
from test_dashboard_match_formula import (  # noqa: E402  the reference checker (§0.2-§0.4, §0.3's ordered scan)
    BLANKS, KEY_WORDS, REF_RULES, WRONG_TOTAL, after_blanks, case_text, found, holds_marker, leaves_opener_open,
    record_values, ref_run, ref_scan, total)

__all__ = ["baseline"]  # the checker's session baseline, used here as a fixture

Z_FIXTURE = "C-DASH-02.formula"  # C-DASH-02 z: sub-list scan_order
L_FIXTURE = "C-DASH-03"  # C-DASH-03 l: sub-list scan_order; m: sub-list path_by_name
TICKS, TILDES = "```", "~~~"  # "a marker line" in the claim is a line of three backticks
WEB_59 = "Formula: web = 59"  # the formula a fence must hide in z (3)-(6): live, it is a MISMATCH on line 15
Z_PIN = "> pull: G_pull.json sha256:" + "0" * 64  # <Z> of C-DASH-03 l: a well-formed pin with the wrong hash
ZR = ("error", "zero_requirements")
ASCII_WHITESPACE = frozenset(string.whitespace)  # " \t\n\r\x0b\x0c": what a strip of ASCII whitespace knows

# the ten faults the round-4 sweep found alive in the checker (claims section 2), by the names the fixtures use
F1 = "a closing line opens the comment again"
F2 = "a fence marker line flips the fence from inside a comment"
F3 = "a fence marker line opens a comment"
F4 = "rule 4 tried before rule 2"
F5 = "a fence marker counted behind spaces only"
F6 = "a fence marker counted behind the space and the tab only"
F7 = "a fence marker counted behind ASCII whitespace only"
F8 = "a fence with no closing line dropped"
F9 = "the pin-candidate test for the space and the tab only"
F10 = "the pin-candidate test for ASCII whitespace only"
F11 = "the pin's path resolved through a link's target"  # C-DASH-03 m; read by the folders, not by the reference
F18 = "the pin's resolved path made absolute although the spec path came relative"  # C-DASH-03 m (3); same
SCAN_FAULTS = [F1, F2, F3, F4, F5, F6, F7, F8]
PIN_FAULTS = [F9, F10]


def mismatch(line):
    return ("MISMATCH", line)


# ---- C-DASH-02 z as the claim writes it: (n) -> the lines inserted after G_spec line 13 (the wrong total, put where
# line 14's formula stood, follows them), the code point opening each, the verdict, the rule that decides each line
# the entry is about with every rule 1-4 that fits it, and the verdict the claim gives each fault the entry kills.
def z_claim(n, lines, opens, verdict, decides, faults):
    return {"n": n, "lines": lines, "opens": opens, "verdict": verdict, "decides": decides, "faults": faults}


Z_CLAIM = {
    "z1_a_closing_line_opens_nothing": z_claim(
        1, ["<!--", "--> <!--"], [0x3C, 0x2D], (1, 2, [mismatch(16)]),
        {14: (4, [4]), 15: (1, [1, 4]), 16: (5, [])},
        {F1: (0, 1, [])}),
    "z2_a_marker_line_inside_a_comment_flips_nothing": z_claim(
        2, ["<!--", TICKS, "-->"], [0x3C, 0x60, 0x2D], (1, 2, [mismatch(17)]),
        {14: (4, [4]), 15: (1, [1, 2]), 16: (1, [1]), 17: (5, [])},
        {F2: (0, 1, [])}),
    "z3_a_marker_line_that_opens_a_fence_opens_no_comment": z_claim(
        3, [TICKS + " <!--", WEB_59, TICKS], [0x60, 0x46, 0x60], (1, 2, [mismatch(17)]),
        {14: (2, [2, 4]), 15: (3, [3]), 16: (2, [2, 3]), 17: (5, [])},
        {F3: (0, 1, []), F4: (0, 1, [])}),
    "z4_a_marker_line_that_closes_a_fence_opens_no_comment": z_claim(
        4, [TICKS, WEB_59, TICKS + " <!--"], [0x60, 0x46, 0x60], (1, 2, [mismatch(17)]),
        {14: (2, [2]), 15: (3, [3]), 16: (2, [2, 3, 4]), 17: (5, [])},
        {F3: (0, 1, [])}),
    "z5_a_tab_and_a_no_break_space_stand_before_fence_markers": z_claim(
        5, ["\t" + TICKS, WEB_59, "\u00a0" + TILDES], [0x09, 0x46, 0xA0], (1, 2, [mismatch(17)]),
        {14: (2, [2]), 15: (3, [3]), 16: (2, [2, 3]), 17: (5, [])},
        {F5: (1, 3, [mismatch(15), mismatch(17)]), F6: (0, 1, []), F7: (0, 1, [])}),
    "z6_a_form_feed_and_an_ideographic_space_stand_before_fence_markers": z_claim(
        6, ["\x0c" + TILDES, WEB_59, "\u3000" + TICKS], [0x0C, 0x46, 0x3000], (1, 2, [mismatch(17)]),
        {14: (2, [2]), 15: (3, [3]), 16: (2, [2, 3]), 17: (5, [])},
        {F5: (1, 3, [mismatch(15), mismatch(17)]), F6: (1, 3, [mismatch(15), mismatch(17)]), F7: (0, 1, [])}),
    "z7_a_fence_that_never_closes_runs_to_the_end_of_the_file": z_claim(
        7, [TICKS], [0x60], (0, 1, []),
        {14: (2, [2]), **{n: (3, [3]) for n in range(15, 23)}},  # the total on 15 and every line below it
        {F8: (1, 2, [mismatch(15)])}),
}


# ---- C-DASH-03 l as the claim writes it: the spec edits in G_spec numbering (entries 1-5 insert between lines 1 and
# 2, so the real pin moves down; 6 rewrites line 2; 7 inserts line 3), the code point opening each line, and the rest
# as for z. Entries 1-6 give the baseline; 7 the duplicate pin.
def ins(at, lines):
    return [{"line": at + i, "insert": s} for i, s in enumerate(lines)]


def l_claim(n, edits, opens, verdict, decides, faults):
    return {"n": n, "edits": edits, "opens": opens, "verdict": verdict, "decides": decides, "faults": faults}


BASE = (0, 2, [])
DUP_5 = (1, 0, [("PULL_PIN_DUPLICATE", 5)])
L_CLAIM = {
    "l1_a_closing_line_opens_nothing": l_claim(
        1, ins(2, ["<!--", "--> <!--"]), [0x3C, 0x2D], BASE,
        {2: (4, [4]), 3: (1, [1, 4]), 4: (5, [])},
        {F1: ZR}),
    "l2_a_marker_line_inside_a_comment_flips_nothing": l_claim(
        2, ins(2, ["<!--", TICKS, "-->"]), [0x3C, 0x60, 0x2D], BASE,
        {2: (4, [4]), 3: (1, [1, 2]), 4: (1, [1]), 5: (5, [])},
        {F2: ZR}),
    "l3_a_marker_line_that_opens_a_fence_opens_no_comment": l_claim(
        3, ins(2, [TICKS + " <!--", Z_PIN, TICKS]), [0x60, 0x3E, 0x60], BASE,
        {2: (2, [2, 4]), 3: (3, [3]), 4: (2, [2, 3]), 5: (5, [])},
        {F3: ZR, F4: ZR}),
    "l4_a_tab_and_a_no_break_space_stand_before_fence_markers": l_claim(
        4, ins(2, ["\t" + TICKS, Z_PIN, "\u00a0" + TILDES]), [0x09, 0x3E, 0xA0], BASE,
        {2: (2, [2]), 3: (3, [3]), 4: (2, [2, 3]), 5: (5, [])},
        {F5: DUP_5, F6: ZR, F7: ZR}),
    "l5_a_form_feed_and_an_ideographic_space_stand_before_fence_markers": l_claim(
        5, ins(2, ["\x0c" + TILDES, Z_PIN, "\u3000" + TICKS]), [0x0C, 0x3E, 0x3000], BASE,
        {2: (2, [2]), 3: (3, [3]), 4: (2, [2, 3]), 5: (5, [])},
        {F5: DUP_5, F6: DUP_5, F7: ZR}),
    "l6_odd_blanks_inside_the_pin_line_leave_it_well_formed": l_claim(
        6, [{"line": 2, "text": "\x0c>\u00a0pull:\u3000G_pull.json\u2003sha256:<H>\u00a0"}], [0x0C], BASE,
        {2: (5, [])},
        {F9: (1, 0, [("PULL_UNPINNED", None)]), F10: (1, 0, [("PULL_UNPINNED", None)])}),
    "l7_odd_blanks_make_a_second_pin_candidate": l_claim(
        7, ins(3, ["\u2003>\x0cpull\u00a0:"]), [0x2003], (1, 0, [("PULL_PIN_DUPLICATE", 3)]),
        {2: (5, []), 3: (5, [])},
        {F9: BASE, F10: BASE}),
}

# ---- C-DASH-03 m as the claim writes it: the folders the test builds, and the three runs on the same bytes -------
M_FOLDERS = {"spec": "a/real/spec.md", "record": "b/rec/G_pull.json", "link": "b/link", "link_to": "a/real",
             "absent": "a/rec"}
M_PIN_EDIT = [{"line": 2, "text": "> pull: ../rec/G_pull.json sha256:<H>"}]
M_CLAIM = {  # run -> (spec path form, spec path as passed, the by-name pull, exit, formulas, findings, faults it kills)
    "m_spec_named_through_the_link": ("absolute", "b/link/spec.md", "b/rec/G_pull.json", 0, 2, [], [F11]),
    "m_spec_named_by_its_own_folder": ("absolute", "a/real/spec.md", "a/rec/G_pull.json", 1, 0,
                                       [{"file": "spec", "line": 2, "requirement": None, "code": "PULL_MISSING",
                                         "detail": "<pull>"}], []),
    "m_spec_passed_relative": ("relative", "b/link/spec.md", "b/rec/G_pull.json", 0, 2, [], [F18]),
}


# ---- the fault readings: the reference's rule table with one entry swapped, or its blanks narrowed ----------------
def closing_line_reopens(st, s):  # F1: rule 1, but a closing line that also holds a fresh opener opens it again
    st["comment"] = "-->" not in s or leaves_opener_open(s)
    return True


def flips_inside_comment(st, s):  # F2: rule 1, but a fence marker line inside the comment flips the fence too
    if holds_marker(s, st["blanks"]):
        st["fence"] = not st["fence"]
    st["comment"] = "-->" not in s
    return True


def marker_opens_comment(st, s):  # F3: rule 2, but the marker line may also open a comment (rule 4's test)
    st["fence"] = not st["fence"]
    st["comment"] = leaves_opener_open(s)
    return True


def swap(num, act):
    return tuple((n, fits, act if n == num else a) for n, fits, a in REF_RULES)


_R4_FITS, _R4 = REF_RULES[3][1], REF_RULES[3][2]
RULE_4_FIRST = REF_RULES[:1] + ((4, lambda st, s: not st["fence"] and _R4_FITS(st, s), _R4),) + REF_RULES[1:]


def scan_reading(rules=REF_RULES, blanks=BLANKS, drop_unclosed=False):
    """The inert flags of a scan reading: §0.3's table, or a fault's. `drop_unclosed`: a fence still open at the end
    of the file is dropped, and the lines after its marker are read again as if it were not there (F8)."""
    def inert_of(lines):
        rows = ref_scan(lines, rules, blanks)
        flags = [inert for inert, _, _ in rows]
        markers = [i for i, (_, rule, _) in enumerate(rows) if rule == 2]
        if drop_unclosed and len(markers) % 2:
            k = markers[-1] + 1
            flags = flags[:k] + inert_of(lines[k:])
        return flags
    return inert_of


READINGS = {  # fault -> keyword arguments of ref_verdict
    F1: {"inert_of": scan_reading(swap(1, closing_line_reopens))},
    F2: {"inert_of": scan_reading(swap(1, flips_inside_comment))},
    F3: {"inert_of": scan_reading(swap(2, marker_opens_comment))},
    F4: {"inert_of": scan_reading(RULE_4_FIRST)},  # outside a fence; inside one, rule 2 must still close it
    F5: {"inert_of": scan_reading(blanks=frozenset(" "))},
    F6: {"inert_of": scan_reading(blanks=frozenset(" \t"))},
    F7: {"inert_of": scan_reading(blanks=ASCII_WHITESPACE)},
    F8: {"inert_of": scan_reading(drop_unclosed=True)},
    F9: {"pin_blanks": frozenset(" \t")},
    F10: {"pin_blanks": ASCII_WHITESPACE},
}


# ---- §0.5 by the reference: the pin candidate and the format as string steps over the claim's blanks ---------------
CLAIM_PIN_CANDIDATE = re.compile(r"^\s*>\s*pull\s*:")  # §0.5, as the claim writes it
CLAIM_PIN = re.compile(r"^\s*>\s*pull:\s*(\S+)\s+sha256:([0-9a-f]{64})\s*$")  # §0.5's format, as written
STAGE_M = {"UNKNOWN_KEY", "FORMULA_ERROR", "MISMATCH"}
HEX = frozenset("0123456789abcdef")


def ref_strip(s):
    """The line without its leading and trailing blanks (§0.5's 'the line stripped')."""
    return after_blanks(after_blanks(s)[::-1])[::-1]


def ref_pin_candidate(s, blanks=BLANKS):
    """Blanks, `>`, blanks, `pull`, blanks, `:` from the start of the line."""
    rest = after_blanks(s, blanks)
    if rest[:1] != ">":
        return False
    rest = after_blanks(rest[1:], blanks)
    return rest[:4] == "pull" and after_blanks(rest[4:], blanks)[:1] == ":"


def ref_pin_parts(s, blanks=BLANKS):
    """(path, hex) of a well-formed pin (a relative path, 64 lower-case hex digits, nothing after), else None. The
    format's blanks are a parameter so a fault reading can narrow or widen them."""
    rest = after_blanks(s, blanks)
    if rest[:1] != ">":
        return None
    rest = after_blanks(rest[1:], blanks)
    if rest[:5] != "pull:":
        return None
    rest = after_blanks(rest[5:], blanks)
    end = 0
    while end < len(rest) and rest[end] not in blanks:
        end += 1
    path, rest = rest[:end], rest[end:]
    if not path or rest[:1] not in blanks:  # `(\S+)\s+`: a path, then at least one blank
        return None
    rest = after_blanks(rest, blanks)
    digits = rest[7:71]
    if rest[:7] != "sha256:" or len(digits) != 64 or not set(digits) <= HEX or after_blanks(rest[71:], blanks):
        return None
    return None if path.startswith("/") else (path, digits)


def ref_verdict(text, values, record_hash, inert_of=None, pin_blanks=BLANKS, format_blanks=BLANKS):
    """§0.3 to §0.6 for a spec beside G_pull.json (sha256 `record_hash`) and nothing else: ('error', token) or
    ('ok', exit, formulas, requirement ids, [(line, requirement, code, detail)] in §0.6's order). Stage M runs only
    behind one well-formed pin naming G_pull.json and its hash; any other pin answer keeps formulas at 0. A pin that
    names another path names no record here (the runs that use one write none): PULL_MISSING, its detail the
    placeholder `<pull>` the fixtures use. `pin_blanks` are the blanks of the candidate test, `format_blanks` those of
    the format (a fault reading may narrow or widen either)."""
    got = ref_run(text, values, mismatch_detail, inert_of)
    if got[0] == "error":
        return got
    lines = [s[:-1] if s.endswith("\r") else s for s in text.split("\n")]
    flags = (inert_of or scan_reading())(lines)
    live = [(n, s) for n, (s, dead) in enumerate(zip(lines, flags), 1) if not dead]
    if pin_blanks is BLANKS and format_blanks is BLANKS:  # two mechanisms for one rule (the claim's regexes): they agree
        for n, s in live:
            assert ref_pin_candidate(s) == bool(CLAIM_PIN_CANDIDATE.match(s)), (n, s)
            m = CLAIM_PIN.match(s)
            if ref_pin_candidate(s):
                assert ref_pin_parts(s) == (None if not m or os.path.isabs(m.group(1)) else m.groups()), (n, s)
    pins = [(n, s) for n, s in live if ref_pin_candidate(s, pin_blanks)]
    parts = ref_pin_parts(pins[0][1], format_blanks) if len(pins) == 1 else None
    if parts == ("G_pull.json", record_hash):
        return got
    if not pins:
        rows = [(None, None, "PULL_UNPINNED", None)]
    elif len(pins) > 1:
        rows = [(n, None, "PULL_PIN_DUPLICATE", ref_strip(s)) for n, s in pins[1:]]
    elif parts is None:
        rows = [(pins[0][0], None, "PULL_PIN_MALFORMED", ref_strip(pins[0][1]))]
    elif parts[0] != "G_pull.json":
        rows = [(pins[0][0], None, "PULL_MISSING", "<pull>")]
    else:
        raise AssertionError(f"a pin to other bytes lies outside this reference: {pins[0]}")
    rows += [r for r in got[4] if r[2] not in STAGE_M]  # stage S findings stay; M never ran
    rows.sort(key=lambda r: (r[0] or 0, r[2], r[3] or ""))
    return ("ok", 1, 0, got[3], rows)


def expectation(case, record_hash):
    """The fixture's expectation in the reference's shape, `<H>` filled with the record's hash."""
    if case["expect_exit"] == 2:
        return ("error", case["expect_error_prefix"])
    assert all(f["file"] == "spec" for f in case["expect_findings"]), case["name"]
    rows = [(f["line"], f["requirement"], f["code"], fill_hash(f["detail"], record_hash))
            for f in case["expect_findings"]]
    return ("ok", case["expect_exit"], case["expect_formulas"], case.get("expect_requirement_ids", G_REQUIREMENT_IDS),
            rows)


def summary(verdict):
    """(exit, formulas, [(code, line)]) of a reference verdict, or its ('error', token)."""
    if verdict[0] == "error":
        return verdict
    return (verdict[1], verdict[2], [(code, line) for line, _, code, _ in verdict[4]])


def spec_view(case):
    """(the spec text with <H> filled from the record's bytes, the record's hash, its values as floats)."""
    record_hash = sha256(record_bytes(case))
    return fill_hash(case_text(case), record_hash), record_hash, record_values(case)


# ---- the fixture as written: blanks as \u escapes, the reference's blanks as the claim's ------------------------
LITERAL_RX = re.compile(r'"((?:[^"\\]|\\.)*)"')
LOOSE = json.JSONDecoder(strict=False)  # a raw control character in a literal must reach the check below


@functools.lru_cache(maxsize=None)
def raw_literals(name, key):
    """Every JSON string literal inside the raw text of the fixture's top-level sub-list `key` (older cases that
    hold the same text are not this sub-list's): (its value, its text between the quotes)."""
    with open(os.path.join(FIX, name + ".json"), encoding="utf-8") as f:
        raw = f.read()
    (at,) = [m.end() for m in re.finditer(r'\n  "' + re.escape(key) + r'":\s*', raw)]  # the top-level key, once
    value, end = LOOSE.raw_decode(raw, at)
    assert value == fixture(name)[key], f"{name}.json: the raw region of {key} is not the parsed sub-list"
    return tuple((LOOSE.decode('"' + m.group(1) + '"'), m.group(1)) for m in LITERAL_RX.finditer(raw[at:end]))


def assert_blanks_escaped(name, key, strings):
    """Each literal of the raw sub-list whose value is one of `strings` writes every blank as a \\u escape."""
    literals = raw_literals(name, key)
    for s in strings:
        raws = [r for value, r in literals if value == s]
        assert raws, f"{s!r} is no string of {key} in {name}.json"
        for r in raws:
            loose = sorted({f"U+{ord(c):04X}" for c in r if c in BLANKS or c == "\n"})
            assert not loose, f"{s!r} holds {loose} raw in {name}.json: the fixture writes every blank as a \\u escape"


@functools.lru_cache(maxsize=None)
def interpreter_blanks():
    every = [chr(c) for c in range(sys.maxunicode + 1)]
    return frozenset(c for c in every if c.isspace()), frozenset(c for c in every if re.fullmatch(r"\s", c))


def assert_blanks_are_the_claims():
    """§0.3: the 28 blanks are exactly what str.isspace() and `\\s` name, `\\n` being the 29th; U+200B and U+FEFF
    are not blank."""
    isspace, regex = interpreter_blanks()
    assert len(BLANKS) == 28 and "\n" not in BLANKS, sorted(map(ord, BLANKS))
    assert BLANKS | {"\n"} == isspace == regex, sorted(map(ord, isspace ^ (BLANKS | {"\n"})))
    assert "\u200b" not in BLANKS and "\ufeff" not in BLANKS


def entry_strings(e):
    """The spec lines an entry names, and every finding detail that is a line (a PULL_PIN_DUPLICATE's)."""
    lines = [x.get("insert", x.get("text")) for x in e["spec_edits"]]
    return lines + [f["detail"] for f in e["expect_findings"] if f["code"] == "PULL_PIN_DUPLICATE"]


def named_lines(e, claim):
    """The lines the entry is about: z's inserted lines (the wrong total follows them), l's edited lines."""
    return [x.get("insert", x.get("text")) for x in claim["edits"]] if "edits" in claim else claim["lines"]


def check_entry_common(e, cid, n, fixture_name):
    assert e["claim_case"] == f"{cid} {'z' if cid == 'C-DASH-02' else 'l'} ({n})", (e["name"], e["claim_case"])
    assert e["script"] == "dashboard_match.py" and e["argv_extra"] == ["--now", G_NOW], e["name"]
    assert e.get("variant", True) is True and e["expect_error_prefix"] is None, e["name"]  # each runs as a variant too
    assert isinstance(e["why"], str) and e["why"], e["name"]
    assert_blanks_escaped(fixture_name, "scan_order", entry_strings(e))


# ---- section 5 discipline over each whole sub-list, asserted inside every test that reads it --------------------
def check_z_sublist():
    """C-DASH-02 z: the sub-list `scan_order` holds the claim's seven entries in order, each with the claim's lines
    after line 13, the wrong total where line 14's formula stood, the verdict and the faults it names."""
    fx = fixture(Z_FIXTURE)
    assert fx["claim"] == "C-DASH-02"
    entries = fx["scan_order"]
    assert [e["name"] for e in entries] == list(Z_CLAIM), [e["name"] for e in entries]
    assert_blanks_are_the_claims()
    for e in entries:
        c = Z_CLAIM[e["name"]]
        check_entry_common(e, "C-DASH-02", c["n"], Z_FIXTURE)
        assert e["spec_edits"] == [{"line": 14, "text": WRONG_TOTAL}] + ins(14, c["lines"]), e["name"]
        assert (e["expect_exit"], e["expect_formulas"], found(e)) == c["verdict"], (e["name"], found(e))
        assert e.get("expect_requirement_ids", G_REQUIREMENT_IDS) == G_REQUIREMENT_IDS, e["name"]
        for f in e["expect_findings"]:  # T(n): the wrong total, line n of block 2, detail from plain Python (R17)
            assert f["requirement"] == "R-ACME-02", e["name"]
            assert f["detail"] == mismatch_detail(*total(record_values(e))), (e["name"], f["detail"])
        assert sorted(e["kills"]) == sorted(c["faults"]), (e["name"], e["kills"])
    assert sorted({k for e in entries for k in e["kills"]}) == sorted(SCAN_FAULTS)
    return entries


def check_l_sublist():
    """C-DASH-03 l: the sub-list `scan_order` holds the claim's seven entries in order, each with the claim's lines,
    the verdict and the faults it names."""
    fx = fixture(L_FIXTURE)
    assert fx["claim"] == "C-DASH-03"
    entries = fx["scan_order"]
    assert [e["name"] for e in entries] == list(L_CLAIM), [e["name"] for e in entries]
    assert_blanks_are_the_claims()
    for e in entries:
        c = L_CLAIM[e["name"]]
        check_entry_common(e, "C-DASH-03", c["n"], L_FIXTURE)
        assert e["spec_edits"] == c["edits"], e["name"]
        assert (e["expect_exit"], e["expect_formulas"], found(e)) == c["verdict"], (e["name"], found(e))
        if c["verdict"] != BASE:  # stage P never ran: no pull, no hash, no record fields
            unrun = (e["expect_pull"], e["expect_pull_sha256"], e["expect_pulled_at"], e["expect_sources"])
            assert unrun == (None, None, None, []), (e["name"], unrun)
        else:
            assert not {"expect_pull", "expect_pull_sha256", "expect_pulled_at", "expect_sources"} & set(e), e["name"]
        assert sorted(e["kills"]) == sorted(c["faults"]), (e["name"], e["kills"])
    assert sorted({k for e in entries for k in e["kills"]}) == sorted(SCAN_FAULTS[:7] + PIN_FAULTS)
    zl = {k for e in fixture(Z_FIXTURE)["scan_order"] + entries for k in e["kills"]}
    assert sorted(zl) == sorted(SCAN_FAULTS + PIN_FAULTS), "z and l together kill all ten faults the sweep left alive"
    return entries


def check_m_sublist():
    """C-DASH-03 m: the sub-list `path_by_name` holds the claim's three runs on one layout, no variant pass."""
    entries = fixture(L_FIXTURE)["path_by_name"]
    assert [e["name"] for e in entries] == list(M_CLAIM), [e["name"] for e in entries]
    for e in entries:
        form, spec_arg, by_name, exit_, formulas, findings, kills = M_CLAIM[e["name"]]
        assert e["claim_case"] == "C-DASH-03 m" and e["script"] == "dashboard_match.py", e["name"]
        assert e["variant"] is False and e["argv_extra"] == ["--now", G_NOW], e["name"]
        assert e["folders"] == M_FOLDERS and e["spec_edits"] == M_PIN_EDIT, e["name"]
        assert (e["spec_form"], e["spec_arg"], e["pull_by_name"]) == (form, spec_arg, by_name), e["name"]
        assert (e["expect_exit"], e["expect_formulas"], e["expect_findings"]) == (exit_, formulas, findings), e["name"]
        assert e["kills"] == kills and e["expect_error_prefix"] is None, e["name"]
        if exit_:  # the record is not usable: no hash, no record fields
            assert (e["expect_pull_sha256"], e["expect_pulled_at"], e["expect_sources"]) == (None, None, []), e["name"]
    return entries


Z_ENTRIES = fixture(Z_FIXTURE).get("scan_order", [])
L_ENTRIES = fixture(L_FIXTURE).get("scan_order", [])


def fresh(tmp_path, name):
    d = tmp_path / name
    d.mkdir()
    return d


# ---- the oracle per entry, asserted before its run --------------------------------------------------------------
def check_entry_oracles(e, claim):
    """Before the run: the code point opening each line the entry names; the rule that decides each line the claim
    is about; the reference's verdict = the fixture's whole expectation; each of the ten faults, read by the
    reference, changes the verdict iff the entry kills it, and then to the verdict the claim gives that fault."""
    lines = named_lines(e, claim)
    assert [ord(s[0]) for s in lines] == claim["opens"], [f"U+{ord(s[0]):04X}" for s in lines]
    text, record_hash, values = spec_view(e)
    rows = ref_scan(text.split("\n"))
    got = {n: tuple(rows[n - 1][1:]) for n in claim["decides"]}
    assert got == claim["decides"], got
    claimed = ref_verdict(text, values, record_hash)
    assert claimed == expectation(e, record_hash), (claimed, expectation(e, record_hash))
    assert summary(claimed) == claim["verdict"]
    for fault in SCAN_FAULTS + PIN_FAULTS:
        read = summary(ref_verdict(text, values, record_hash, **READINGS[fault]))
        if fault in e["kills"]:
            assert read == claim["faults"][fault] and read != summary(claimed), (fault, read)
        else:
            assert read == summary(claimed), (fault, read)  # a fault the entry does not name reads it as the claim


# ---- C-DASH-02 z ------------------------------------------------------------------------------------------------
def test_c_dash_02_z_scan_order_holds_the_claims_seven_entries_and_each_reads_its_verdict(baseline, tmp_path):
    """@claim C-DASH-02 — z: the sub-list `scan_order` of C-DASH-02.formula.json holds the claim's seven entries
    (1)-(7), each with the claim's lines (every blank a \\u escape), its verdict and the faults it names, and the
    seven together name the eight scan faults of the round-4 sweep. Each entry then runs once against the script.
    The parametrized tests below run once per entry; this one runs whatever the list holds, so a sub-list emptied
    or thinned fails here and never reads green by running no cases."""
    assert_baseline(baseline)
    entries = check_z_sublist()
    assert len(entries) == 7
    for e in entries:
        p, run = run_case(fresh(tmp_path, e["name"]), e)
        assert_case(p, run, e)


@pytest.mark.parametrize("entry", Z_ENTRIES, ids=case_ids)
def test_c_dash_02_z_the_ordered_scan_gives_each_line_to_its_first_rule(baseline, tmp_path, entry):
    """@claim C-DASH-02 — z: lines inserted after G_spec line 13, the wrong total (`sessions_30d = sum(web, app)`)
    where line 14's formula stood, T(n) its MISMATCH on line n. (1) `<!--`, `--> <!--`: a closing line opens
    nothing, T(16). (2) `<!--`, a marker line, `-->`: a marker line inside a comment flips nothing, T(17). (3) a
    marker line with ` <!--`, `Formula: web = 59`, a marker line: the opening marker line opens no comment, T(17)
    alone. (4) the same with ` <!--` on the closing marker line, T(17) alone. (5) a tab before three backticks,
    U+00A0 before `~~~`, and (6) U+000C before `~~~`, U+3000 before three backticks: any blank may stand before a
    marker, T(17) alone. (7) one marker line and no later one: the fence runs to the end of the file, no finding,
    formulas 1, exit 0. Each verdict comes from the reference's five rules; each fault the entry names reads
    otherwise there."""
    assert_baseline(baseline)
    check_z_sublist()
    check_oracles("C-DASH-02", entry)
    check_entry_oracles(entry, Z_CLAIM[entry["name"]])
    p, run = run_case(tmp_path, entry)
    assert_case(p, run, entry)


@pytest.mark.parametrize("entry", Z_ENTRIES, ids=case_ids)
def test_c_dash_02_z_holds_for_any_keys_area_and_line_offset(baseline, tmp_path, entry):
    """@claim C-DASH-02 — z (variant, §0.8): each entry with random value keys, a random area id and 1-3 blank lines
    above the title gives the same verdict with every expected line moved by the shift, and the reference, reading
    the variant's own text, gives that verdict too. The seed prints on failure; DASH_MATCH_TEST_SEED replays it."""
    assert_baseline(baseline)
    check_z_sublist()
    rng = random.Random(f"{VARIANT_SEED}:{Z_FIXTURE}:scan_order:{entry['name']}")
    v, info = variant_of(json.loads(json.dumps(entry)), rng)
    print(f"variant: DASH_MATCH_TEST_SEED={VARIANT_SEED} {info}")
    assert "ACME" not in json.dumps(v, ensure_ascii=False) and not KEY_WORDS.search(v["spec_text"]), info
    for s in Z_CLAIM[entry["name"]]["lines"]:  # the entry's blanks reach the variant's text unchanged
        assert rename_keys(s, info["keys"]) in v["spec_text"].split("\n"), s
    text, record_hash, values = spec_view(v)
    assert ref_verdict(text, values, record_hash) == expectation(v, record_hash)
    p, run = run_case(tmp_path, v)
    assert_case(p, run, v)


# ---- C-DASH-03 l ------------------------------------------------------------------------------------------------
def test_c_dash_03_l_scan_order_holds_the_claims_seven_entries_and_each_reads_its_verdict(baseline, tmp_path):
    """@claim C-DASH-03 — l: the sub-list `scan_order` of C-DASH-03.json holds the claim's seven entries (1)-(7),
    each with the claim's lines (every blank a \\u escape), its verdict and the faults it names; with z they name
    all ten faults of the round-4 sweep. Each entry then runs once against the script, whatever the list holds, so
    a sub-list emptied or thinned fails here and never reads green by running no cases."""
    assert_baseline(baseline)
    entries = check_l_sublist()
    assert len(entries) == 7
    for e in entries:
        p, run = run_case(fresh(tmp_path, e["name"]), e)
        assert_case(p, run, e)


@pytest.mark.parametrize("entry", L_ENTRIES, ids=case_ids)
def test_c_dash_03_l_a_pin_counts_only_on_a_live_line_of_the_ordered_scan(baseline, tmp_path, entry):
    """@claim C-DASH-03 — l: <Z> = `> pull: G_pull.json sha256:` and 64 zeros. Entries 1-5 insert lines between
    G_spec lines 1 and 2 and each gives the baseline: (1) `<!--`, `--> <!--`; (2) `<!--`, a marker line, `-->`;
    (3) a marker line with ` <!--`, <Z>, a marker line; (4) a tab before three backticks, <Z>, U+00A0 before `~~~`;
    (5) U+000C before `~~~`, <Z>, U+3000 before three backticks. (6) line 2 as U+000C, `>`, U+00A0, `pull:`,
    U+3000, `G_pull.json`, U+2003, `sha256:<H>`, U+00A0: a well-formed pin, the baseline. (7) line 3 inserted as
    U+2003, `>`, U+000C, `pull`, U+00A0, `:`: a second candidate, [PULL_PIN_DUPLICATE line 3] with that line
    stripped, pull and pull_sha256 null, formulas 0, exit 1. Each verdict comes from the reference's five rules and
    §0.5's string steps; each fault the entry names reads otherwise there."""
    assert_baseline(baseline)
    check_l_sublist()
    check_oracles("C-DASH-03", entry)
    check_entry_oracles(entry, L_CLAIM[entry["name"]])
    p, run = run_case(tmp_path, entry)
    obj = assert_case(p, run, entry)
    if entry["expect_findings"]:
        assert obj["pull"] is None and obj["pull_sha256"] is None, obj  # stage P never ran
    else:
        assert obj["pull_sha256"] == sha256(run["rec_bytes"]) == run["pin_hash"], obj  # the one live pin was read


@pytest.mark.parametrize("entry", L_ENTRIES, ids=case_ids)
def test_c_dash_03_l_holds_for_any_keys_area_and_line_offset(baseline, tmp_path, entry):
    """@claim C-DASH-03 — l (variant, §0.8): each entry with random value keys, a random area id and 1-3 blank lines
    above the title gives the same verdict with every expected line moved by the shift, and the reference, reading
    the variant's own text and record, gives that verdict too. The seed prints on failure."""
    assert_baseline(baseline)
    check_l_sublist()
    rng = random.Random(f"{VARIANT_SEED}:{L_FIXTURE}:scan_order:{entry['name']}")
    v, info = variant_of(json.loads(json.dumps(entry)), rng)
    print(f"variant: DASH_MATCH_TEST_SEED={VARIANT_SEED} {info}")
    assert "ACME" not in json.dumps(v, ensure_ascii=False) and not KEY_WORDS.search(v["spec_text"]), info
    for s in named_lines(entry, L_CLAIM[entry["name"]]):  # the entry's blanks reach the variant's text unchanged
        assert s in v["spec_text"].split("\n"), s
    text, record_hash, values = spec_view(v)
    assert ref_verdict(text, values, record_hash) == expectation(v, record_hash)
    p, run = run_case(tmp_path, v)
    assert_case(p, run, v)


# ---- C-DASH-03 m ------------------------------------------------------------------------------------------------
def test_c_dash_03_m_the_pin_path_resolves_by_name_never_through_a_link(baseline, tmp_path):
    """@claim C-DASH-03 — m: the test builds a/real/spec.md (G_spec with pin path ../rec/G_pull.json),
    b/rec/G_pull.json and its own link b/link -> a/real; no a/rec exists. `--spec b/link/spec.md` → the baseline,
    formulas 2, pull = b/rec/G_pull.json under the test's folder (os.path.normpath of the spec path as passed).
    `--spec a/real/spec.md`, the same bytes → [PULL_MISSING line 2], detail and pull = a/rec/G_pull.json under the
    test's folder, formulas 0, exit 1. A checker that resolves through os.path.realpath answers PULL_MISSING for
    both: the link is the test's own, so the kill holds on any machine. The third run passes `--spec b/link/spec.md`
    as a relative path with the test's folder as the working directory: the baseline again, pull = b/rec/G_pull.json
    still relative (the spec path as passed); a checker that makes the resolved path absolute reads the same verdict
    with an absolute pull. All three runs are one test, so the sub-list `path_by_name` emptied or thinned reads red."""
    assert_baseline(baseline)
    entries = check_m_sublist()
    root = tmp_path / "m"
    spec, record, link = (root / M_FOLDERS[k] for k in ("spec", "record", "link"))
    spec.parent.mkdir(parents=True)
    record.parent.mkdir(parents=True)
    os.symlink(os.path.relpath(root / M_FOLDERS["link_to"], link.parent), link)  # b/link -> ../a/real
    record.write_bytes(G_PULL_BYTES)
    pin_hash = sha256(G_PULL_BYTES)
    spec_bytes = fill_hash(apply_edits(G_SPEC_TEXT, M_PIN_EDIT), pin_hash).encode("utf-8")
    spec.write_bytes(spec_bytes)
    cwd = fresh(tmp_path, "cwd")
    pin_path, pinned = ref_pin_parts(spec_bytes.decode("utf-8").split("\n")[1])
    assert (pin_path, pinned) == ("../rec/G_pull.json", pin_hash)
    assert os.path.islink(link) and os.path.samefile(link, root / M_FOLDERS["link_to"]), "the link is the test's own"
    assert not os.path.lexists(root / M_FOLDERS["absent"]), "no a/rec: the link's target has no record beside it"
    for e in entries:
        relative = e["spec_form"] == "relative"  # the text passed as --spec: under the test's folder, or as written
        spec_arg = e["spec_arg"] if relative else str(root / e["spec_arg"])
        by_name = e["pull_by_name"] if relative else str(root / e["pull_by_name"])  # the test's own text for the folders
        assert by_name == os.path.normpath(os.path.join(os.path.dirname(spec_arg), pin_path)), (by_name, spec_arg)
        assert os.path.isabs(spec_arg) != relative and os.path.isabs(by_name) != relative, (spec_arg, by_name)
        on_disk = by_name if os.path.isabs(by_name) else str(root / by_name)
        through_link = os.path.realpath(os.path.join(os.path.dirname(root / e["spec_arg"]), pin_path))
        if e["kills"]:  # by name the record is there; through the link it is not
            assert os.path.isfile(on_disk) and not os.path.lexists(through_link), (on_disk, through_link)
        else:
            assert not os.path.lexists(on_disk), on_disk
        run = {"spec_arg": spec_arg, "spec_bytes": spec_bytes, "resolved_pull": by_name, "rec_bytes": G_PULL_BYTES,
               "pin_hash": pin_hash}
        assert (root / e["spec_arg"]).read_bytes() == spec_bytes, "the same bytes under either name"
        p = run_checked(tmp_path, ["--spec", spec_arg] + e["argv_extra"], root if relative else cwd)
        obj = assert_case(p, run, e)
        assert obj["pull"] == by_name and obj["spec"] == spec_arg, (obj["pull"], obj["spec"])


# ======================================================================================================================
# Round 4b review: the sweeps. Fixtures C-DASH-02.scan.json (z 8, z 9) and C-DASH-03.scan.json (l 8, l 9, l 10).
#
# The round-4 entries above sample the blanks: a tab, U+00A0, U+000C and U+3000 before a marker; U+000C, U+00A0, U+3000
# and U+2003 in the pin. A checker built on Unicode White_Space (25 characters, no U+001C to U+001F), or one that drops
# any single blank, reads them green; so does one that counts U+FEFF, U+200B or U+180E as a blank, since no entry says a
# character is NO blank. These sweeps run each of the 28 blanks alone and all 28 together, and every other character of
# the Basic Multilingual Plane, plus sixteen astral probes, as a candidate for "blank".
# ======================================================================================================================
Z_EXTRA, L_EXTRA = "C-DASH-02.scan", "C-DASH-03.scan"  # the sweeps' fixtures: one named group per claim case
Z8 = "z8_every_blank_stands_before_a_fence_marker"
Z9 = "z9_no_other_character_stands_before_a_fence_marker"
L8 = "l8_every_blank_stands_in_the_pin_line"
L9 = "l9_no_other_character_stands_in_the_pin_line"
L10 = "l10_a_fence_nothing_closes_hides_the_pin"
F12 = "a fence marker counted behind all but one of the 28 blanks"
F13 = "a fence marker counted behind one character that is no blank"
F14 = "the pin's candidate test and format know all but one of the 28 blanks"
F15 = "the pin's format knows all but one of the 28 blanks"
F16 = "the pin's candidate test counts one character that is no blank"
F17 = "the pin's format counts one character that is no blank"

# §0.3's 28 blanks, transcribed from the claim as code points (the reference's BLANKS and str.isspace() must agree)
CLAIM_BLANKS = [0x09, 0x0B, 0x0C, 0x0D, 0x1C, 0x1D, 0x1E, 0x1F, 0x20, 0x85, 0xA0, 0x1680, *range(0x2000, 0x200B),
                0x2028, 0x2029, 0x202F, 0x205F, 0x3000]
BLANK_LIST = [chr(c) for c in CLAIM_BLANKS]
ASTRAL = [0x10000, 0x110BD, 0x110CD, 0x13430, 0x13438, 0x1BCA0, 0x1BCA3, 0x1D173, 0x1D17A, 0x1F600, 0xE0001, 0xE0020,
          0xE007F, 0xE0100, 0xF0000, 0x10FFFF]  # one per kind: format, tag, variation selector, emoji, private use
SUSPECTS = [0x01, 0x1B, 0x7F, 0x9F, 0xAD, 0x180E, 0x200B, 0x2060, 0x2800, 0x3164, 0xFEFF]  # control, format, invisible
IGNORABLE = [0x01, 0x1B, 0x7F, 0x9F, 0xAD, 0x34F, 0x61C, 0x115F, 0x1160, 0x17B4, 0x17B5, *range(0x180B, 0x1810),
             *range(0x200B, 0x2010), *range(0x202A, 0x202F), *range(0x2060, 0x2070), 0x2800, 0x3164,
             *range(0xFE00, 0xFE10), 0xFEFF, 0xFFA0, *range(0xFFF0, 0xFFF9)]  # the suspects and the rest of their kinds
SAMPLE = [chr(c) for c in SUSPECTS + ASTRAL]  # the one-more characters a reading tries (27)
UNPINNED = (1, 0, [("PULL_UNPINNED", None)])
MALFORMED = (1, 0, [("PULL_PIN_MALFORMED", 2)])
UNRUN = {"expect_pull": None, "expect_pull_sha256": None, "expect_pulled_at": None, "expect_sources": []}  # stage P not run


def uplus(c):
    return f"U+{c:04X}"


@functools.lru_cache(maxsize=None)
def plane():
    """The Basic Multilingual Plane the sweeps probe, as characters in code point order: all of it but NUL (an exit 2),
    the 2,048 surrogates (no UTF-8 form), `\\n` (it ends a line) and the 28 blanks (the sweeps' other half): 63,458."""
    return tuple(chr(c) for c in range(1, 0x10000) if not 0xD800 <= c <= 0xDFFF and c != 0x0A and chr(c) not in BLANKS)


def clip(x, width=200):
    s = repr(x)
    return s if len(s) <= width else f"{s[:width]}...({len(s)} chars)"


def assert_big(p, run, case):
    """`assert_case` for runs whose object holds thousands of findings or a 188 KB path: the same whole-object compare of
    the exit code and every key, but a failure prints sizes and the first differing findings, never the objects."""
    obj = parse(p)
    if p.returncode != case["expect_exit"]:
        pytest.fail(f"exit {p.returncode}, expected {case['expect_exit']}: {clip(obj)}")
    exp = expected_object(case, run)
    if obj != exp:
        out = []
        for k in TOP_KEYS:
            if obj.get(k) == exp[k]:
                continue
            if k == "findings":
                got, want = obj[k], exp[k]
                at = lambda xs, i: xs[i] if i < len(xs) else None  # noqa: E731
                bad = [i for i in range(max(len(got), len(want))) if at(got, i) != at(want, i)]
                out.append(f"findings: {len(got)} found, {len(want)} expected, {len(bad)} differ")
                out += [f"  [{i}] got {clip(at(got, i))}\n      exp {clip(at(want, i))}" for i in bad[:3]]
            else:
                out.append(f"{k}: got {clip(obj.get(k))}\n{' ' * len(k)}  exp {clip(exp[k])}")
        pytest.fail("\n".join(out))
    return obj


SWEEP_KEYS = {Z_EXTRA: [Z8, Z9], L_EXTRA: [L8, L9, L10]}


def sweep_group(name, key, cid, claim_case):
    """The named group of a sweep fixture; the file holds that claim's groups and nothing else."""
    fx = fixture(name)
    assert fx["claim"] == cid and sorted(fx) == sorted(["claim"] + SWEEP_KEYS[name]), sorted(fx)
    g = fx[key]
    assert g["claim_case"] == claim_case and isinstance(g["why"], str) and g["why"], key
    return g


def assert_written_plain(name, key, strings):
    """Each literal of the raw group whose value stands in `strings` writes every character outside printable ASCII
    (a blank, a control, a format or astral character) as a \\u escape, so no editor can lose one."""
    literals = raw_literals(name, key)
    for s in strings:
        raws = [r for value, r in literals if value == s]
        assert raws, f"{s!r} is no string of {key} in {name}.json"
        for r in raws:
            loose = sorted({uplus(ord(c)) for c in r if not 0x21 <= ord(c) <= 0x7E})
            assert not loose, f"{s!r} holds {loose} raw in {name}.json: the fixture writes each as a \\u escape"


def sweep_case(name, claim_case, text, why, findings, formulas=2, exit_=1, **more):
    """A case in the shared machinery's shape for a sweep; `text` None = G_spec (then `spec_edits` apply to it)."""
    return {"name": name, "claim_case": claim_case, "script": "dashboard_match.py", "why": why, "variant": True,
            "argv_extra": ["--now", G_NOW], "spec_text": text, "expect_exit": exit_, "expect_formulas": formulas,
            "expect_findings": findings, "expect_error_prefix": None, **more}


def total_finding(line):
    """T(n): the wrong total's MISMATCH on line n of block 2; its detail is plain Python over the record (R17)."""
    return {"file": "spec", "line": line, "requirement": "R-ACME-02", "code": "MISMATCH",
            "detail": mismatch_detail(*total(record_values({})))}


def pin_finding(code, line, detail):
    return {"file": "spec", "line": line, "requirement": None, "code": code, "detail": detail}


def read(case, **kw):
    """The reference's verdict summary over the case's text and record, the claim's reading unless `kw` bends one."""
    text, record_hash, values = spec_view(case)
    return summary(ref_verdict(text, values, record_hash, **kw))


def assert_claimed(case):
    """The reference, over the case's own text, gives the case's whole expectation (formulas, every finding). A
    detail the claim leaves open (`<any>`, the wording of PULL_UNPINNED) matches whatever the reference holds."""
    text, record_hash, values = spec_view(case)
    claimed = ref_verdict(text, values, record_hash)
    want = expectation(case, record_hash)
    if want[0] == claimed[0] == "ok" and len(want[4]) == len(claimed[4]):
        want = want[:4] + ([w if w[3] != "<any>" else w[:3] + (c[3],) for w, c in zip(want[4], claimed[4])],)
    if claimed != want and len(repr(claimed)) + len(repr(want)) > 4000:
        pytest.fail(f"{case['name']}: the reference reads {summary(claimed)}, the case expects {summary(want)}")
    assert claimed == want, (case["name"], claimed, want)
    return summary(claimed)


def fault_readings(chars=SAMPLE):
    """(fault, label, keyword arguments of ref_verdict) for every fault the sweeps and round 4 name: F1-F10 once, F12,
    F14 and F15 once per blank they leave out (28 each), F13, F16 and F17 once per character of `chars` they add."""
    out = [(f, None, kw) for f, kw in READINGS.items()]
    for b in BLANK_LIST:
        known = BLANKS - {b}
        out += [(F12, b, {"inert_of": scan_reading(blanks=known)}),
                (F14, b, {"pin_blanks": known, "format_blanks": known}), (F15, b, {"format_blanks": known})]
    for y in chars:
        more = BLANKS | {y}
        out += [(F13, y, {"inert_of": scan_reading(blanks=more)}), (F16, y, {"pin_blanks": more}),
                (F17, y, {"format_blanks": more})]
    return out


def changed_readings(case, chars=SAMPLE):
    """{(fault, label): summary} of every fault reading whose verdict differs from the claim's for this case."""
    text, record_hash, values = spec_view(case)
    claimed = summary(ref_verdict(text, values, record_hash))
    got = {}
    for fault, label, kw in fault_readings(chars):
        r = summary(ref_verdict(text, values, record_hash, **kw))
        if r != claimed:
            got[(fault, label)] = r
    return got


def cp_id(c):
    return f"u{ord(c):04x}"


def run_variant(tmp_path, case, label, big=False):
    """§0.8's variant of a sweep case: random value keys, a random area id and 1-3 blank lines above the title. Every
    expected line moves by the shift, the reference (reading the variant's own text and record) agrees, and the
    script gives the same whole object. The seed prints; DASH_MATCH_TEST_SEED replays it."""
    rng = random.Random(f"{VARIANT_SEED}:{label}")
    v, info = variant_of(json.loads(json.dumps(case)), rng)
    print(f"variant: DASH_MATCH_TEST_SEED={VARIANT_SEED} {info}")
    assert "ACME" not in json.dumps(v, ensure_ascii=False) and not KEY_WORDS.search(v["spec_text"]), info
    assert_claimed(v)
    p, run = run_case(tmp_path, v)
    (assert_big if big else assert_case)(p, run, v)
    return v, info


# ---- C-DASH-02 z (8): each of the 28 blanks stands before a fence marker --------------------------------------------
def z_text(inserted):
    """G_spec with `inserted` as its lines 14 on and the wrong total where line 14's formula stood: the total sits on
    line 14 + len(inserted); G_spec's lines 15 on follow it."""
    return "\n".join(G_SPEC_LINES[:13] + inserted + [WRONG_TOTAL] + G_SPEC_LINES[14:]) + "\n"


def z8_group():
    g = sweep_group(Z_EXTRA, Z8, "C-DASH-02", "C-DASH-02 z (8)")
    assert_blanks_are_the_claims()
    assert len(BLANK_LIST) == 28 and set(BLANK_LIST) == BLANKS  # the claim's list, transcribed here
    assert g["placeholder"] == "<X>" and g["blanks"] == BLANK_LIST, g["blanks"]
    assert g["lines"] == ["<X>" + TICKS, WEB_59, "<X>" + TILDES] and g["wrong_total"] == WRONG_TOTAL, g["lines"]
    assert sorted(g["kills"]) == sorted([F5, F6, F7, F12]), g["kills"]
    assert_written_plain(Z_EXTRA, Z8, g["lines"] + [g["wrong_total"]] + g["blanks"])
    return g


def z8_case(g, blanks):
    """The run over `blanks`: each before three backticks, `Formula: web = 59` and `~~~`, then the wrong total."""
    inserted = [s.replace(g["placeholder"], b) for b in blanks for s in g["lines"]]
    want = g["one_blank" if len(blanks) == 1 else "all_blanks"]
    findings = [total_finding(14 + len(inserted))]  # T(n): plain Python over the record's values (R17)
    assert (want["expect_exit"], want["expect_formulas"], want["expect_findings"]) == (1, 2, findings), want
    name = f"z8_{cp_id(blanks[0])}" if len(blanks) == 1 else "z8_all_28_blanks"
    case = sweep_case(name, g["claim_case"], z_text(inserted), g["why"], findings)
    assert case["spec_text"] == apply_edits(G_SPEC_TEXT, [{"line": 14, "text": WRONG_TOTAL}] + ins(14, inserted))
    return case


def z8_reads(blanks, known):
    """In plain Python: what a fence test that knows only `known` reads in a z8 run over `blanks`. Each group whose
    blank it lacks leaves `Formula: web = 59` live: the first a MISMATCH, each later one a DUPLICATE_FORMULA, formulas 3.
    The wrong total stays the last finding."""
    live = [15 + 3 * i for i, b in enumerate(blanks) if b not in known]
    last = ("MISMATCH", 14 + 3 * len(blanks))
    if not live:
        return (1, 2, [last])
    return (1, 3, [("MISMATCH", live[0])] + [("DUPLICATE_FORMULA", n) for n in live[1:]] + [last])


def check_z8_reads(case, blanks):
    """Before the run, by the reference: the claim's verdict (equal to plain Python's), then each fence fault the group
    names: the space only, the space and the tab, ASCII whitespace, and each blank left out of the 28 in turn. A fault
    reads the claim's verdict iff the case holds no blank it lacks."""
    text, record_hash, values = spec_view(case)
    claimed = summary(ref_verdict(text, values, record_hash))
    assert claimed == z8_reads(blanks, BLANKS), claimed
    faults = [(F5, frozenset(" ")), (F6, frozenset(" \t")), (F7, ASCII_WHITESPACE)]
    faults += [(F12, BLANKS - {b}) for b in BLANK_LIST]
    for fault, known in faults:
        read = summary(ref_verdict(text, values, record_hash, inert_of=scan_reading(blanks=known)))
        assert read == z8_reads(blanks, known), (fault, sorted(map(ord, BLANKS - known)), read)
        assert (read != claimed) == bool(set(blanks) - known), (fault, sorted(map(ord, BLANKS - known)))


def test_c_dash_02_z8_the_28_blanks_together_stand_before_fence_markers(baseline, tmp_path):
    """@claim C-DASH-02 — z (8), packed: the group `z8_every_blank_stands_before_a_fence_marker` of C-DASH-02.scan.json
    holds the claim's three lines (<X>, three backticks / `Formula: web = 59` / <X>, `~~~`), the 28 blanks of 0.3 in code
    point order, the faults it kills and its two runs' expectations. Packed run: 28 groups of those lines after
    G_spec line 13, 84 lines, the wrong total on line 98 the one finding, formulas 2. Every fault that lacks a blank of
    the 28 changes this run (the space only, the space and the tab, ASCII whitespace, each blank left out in turn):
    web = 59 goes live, one group per missing blank. The reference and plain Python agree on each verdict first."""
    assert_baseline(baseline)
    g = z8_group()
    case = z8_case(g, g["blanks"])
    assert len(case["spec_text"].split("\n")) == 21 + 84 and case["expect_findings"][0]["line"] == 98
    assert_claimed(case)
    check_z8_reads(case, g["blanks"])
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


@pytest.mark.parametrize("blank", BLANK_LIST, ids=cp_id)
def test_c_dash_02_z8_each_blank_stands_before_a_fence_marker(baseline, tmp_path, blank):
    """@claim C-DASH-02 — z (8), one blank at a time: `<X>` and three backticks, `Formula: web = 59`, `<X>` and `~~~`
    inserted after G_spec line 13 with X = this blank, the wrong total on line 17: no finding but that MISMATCH,
    formulas 2. A fence test that lacks this one blank reads neither line as a marker: web = 59 goes live (line 15), formulas
    3. The faults that name it: the space only, the space and the tab, ASCII whitespace (for the blanks they lack) and
    the test that knows the other 27. Each reads as plain Python says before the run."""
    assert_baseline(baseline)
    g = z8_group()
    case = z8_case(g, [blank])
    assert_claimed(case)
    check_z8_reads(case, [blank])
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


@pytest.mark.parametrize("which", ["packed", "one"])
def test_c_dash_02_z8_holds_for_any_keys_area_and_line_offset(baseline, tmp_path, which):
    """@claim C-DASH-02 — z (8) (variant, §0.8): the packed run, and one blank's run (the blank follows the seed), each
    with random value keys, a random area id and 1-3 blank lines above the title give the same verdict with every
    expected line moved by the shift, and the reference, reading the variant's own text, agrees."""
    assert_baseline(baseline)
    g = z8_group()
    pick = random.Random(f"{VARIANT_SEED}:{Z_EXTRA}:{Z8}:pick").choice(BLANK_LIST)
    blanks = g["blanks"] if which == "packed" else [pick]
    case = z8_case(g, blanks)
    v, info = run_variant(tmp_path, case, f"{Z_EXTRA}:{Z8}:{which}")
    assert all(s.replace("<X>", b) in v["spec_text"] for b in blanks for s in rename_keys(g["lines"], info["keys"]))


# ---- C-DASH-02 z (9): no other character stands before a fence marker ----------------------------------------------
Z9_FORMS = [(TICKS, "backticks"), (TILDES, "tildes")]
Z9_READ = (1, 2, [("MISMATCH", 18)])  # a one-probe run: the marker pair 14 and 17, the probe on 15, web = 59 on 16
Z9_WIDENED = (1, 2, [("MISMATCH", 16)])  # a fence test that counts the probe as a blank: web = 59 live, the total hidden


def z9_group():
    g = sweep_group(Z_EXTRA, Z9, "C-DASH-02", "C-DASH-02 z (9)")
    assert g["placeholder"] == "<Y>" and g["probe"] == WEB_59 and g["kills"] == [F13], (g["kills"], g["probe"])
    assert g["marker_forms"] == [TICKS, TILDES] and g["skipped_marker_characters"] == ["`", "~"], g["marker_forms"]
    assert g["bmp_count_per_form"] == len(plane()) - 1 == 63457, (g["bmp_count_per_form"], len(plane()))
    assert [chr(int(n[2:], 16)) for n in g["astral_named"]] == [chr(c) for c in ASTRAL], g["astral_named"]
    assert g["expect"] == {"exit": 1, "formulas": 2, "findings": [
        {"requirement": "R-ACME-02", "code": "MISMATCH", "line": "the wrong total"}]}, g["expect"]
    assert_written_plain(Z_EXTRA, Z9, [g["probe"]])
    return g


def z9_probes(form):
    """Every code point of the Basic Multilingual Plane that no blank covers (and NUL, the surrogates, `\\n`, and the
    marker's own character, which would make the probe line a marker line), then the astral probes."""
    return [y for y in plane() if y != form[0]] + [chr(c) for c in ASTRAL]


def z9_case(g, form, probes=None):
    """A marker line opens a fence; inside it each probe Y gives `Y` + marker form and `Formula: web = 59`; a marker line
    closes the fence; the wrong total follows."""
    probes = z9_probes(form) if probes is None else probes
    inserted = [form] + [s for y in probes for s in (y + form, g["probe"])] + [form]
    findings = [total_finding(14 + len(inserted))]
    want = g["expect"]
    assert (want["exit"], want["formulas"], [(f["requirement"], f["code"]) for f in want["findings"]]) == (
        1, 2, [("R-ACME-02", "MISMATCH")])
    return sweep_case("z9_" + dict(Z9_FORMS)[form], g["claim_case"], z_text(inserted), g["why"], findings)


def check_z9_reads(g, form, chars):
    """Before the run, by the reference, over a one-probe run of each of `chars`: the claim's verdict, and what a fence
    test that counts that character as a blank reads (the probe closes the fence early: web = 59 goes live, the closing
    marker opens the fence over the wrong total)."""
    for y in chars:
        case = z9_case(g, form, [y])
        assert_claimed(case)
        text, record_hash, values = spec_view(case)
        assert summary(ref_verdict(text, values, record_hash)) == Z9_READ, uplus(ord(y))
        read = summary(ref_verdict(text, values, record_hash, inert_of=scan_reading(blanks=BLANKS | {y})))
        assert read == Z9_WIDENED, (uplus(ord(y)), read)


@pytest.mark.parametrize("form,label", Z9_FORMS, ids=[x[1] for x in Z9_FORMS])
def test_c_dash_02_z9_no_other_character_stands_before_a_fence_marker(baseline, tmp_path, form, label):
    """@claim C-DASH-02 — z (9): a marker line opens a fence; inside it, for every code point of the Basic Multilingual
    Plane that is no blank (63,457 here: all but NUL, the surrogates, `\\n`, the 28 blanks and the form's own
    character) and for sixteen astral probes, the probe and this marker form (`` ``` `` or `~~~`), then `Formula: web = 59`;
    a marker line closes the fence; the wrong total follows. No probe line is a marker line, so the fence stays open to
    its closing line and the wrong total is the one finding, formulas 2. A fence test that counts any one more character
    as a blank reads that probe line as a marker: the fence closes early, web = 59 goes live and the closing marker
    hides the total. Before the run the reference reads each suspect and astral probe that way, in a one-probe run."""
    assert_baseline(baseline)
    g = z9_group()
    check_z9_reads(g, form, [chr(c) for c in SUSPECTS + ASTRAL] + list("a0-<!>#|"))
    case = z9_case(g, form)
    assert len(case["spec_text"].split("\n")) == 21 + 2 * (63457 + 16) + 2 and case["expect_findings"][0]["line"] == 126962
    assert_claimed(case)
    p, run = run_case(tmp_path, case)
    assert_big(p, run, case)


@pytest.mark.parametrize("form,label", Z9_FORMS, ids=[x[1] for x in Z9_FORMS])
def test_c_dash_02_z9_holds_for_any_keys_area_and_line_offset(baseline, tmp_path, form, label):
    """@claim C-DASH-02 — z (9) (variant, §0.8): each form's run with random value keys, a random area id and 1-3 blank
    lines above the title gives the same verdict with the expected line moved by the shift, and the reference, reading
    the variant's own text, agrees."""
    assert_baseline(baseline)
    g = z9_group()
    run_variant(tmp_path, z9_case(g, form), f"{Z_EXTRA}:{Z9}:{label}", big=True)


# ---- C-DASH-03 l (8): each of the 28 blanks stands in the pin line -------------------------------------------------
L9_WIDENED = (1, 0, [("PULL_PIN_DUPLICATE", 3)])  # a candidate test that counts the probe as a blank: line 3 holds a 2nd pin
PULL_MISSING_2 = (1, 0, [("PULL_MISSING", 2)])  # a pin that names no record: PULL_MISSING on the pin's line, formulas 0


def pin_text(pin):
    """G_spec with `pin` as its line 2, where the real pin stood."""
    return "\n".join([G_SPEC_LINES[0], pin] + G_SPEC_LINES[2:]) + "\n"


def l8_group():
    g = sweep_group(L_EXTRA, L8, "C-DASH-03", "C-DASH-03 l (8)")
    assert_blanks_are_the_claims()
    assert len(BLANK_LIST) == 28 and set(BLANK_LIST) == BLANKS  # the claim's list, transcribed here
    assert g["placeholder"] == "<X>" and g["blanks"] == BLANK_LIST, g["blanks"]
    assert g["pin_a"] == "<X>><X>pull:<X>G_pull.json<X>sha256:<H><T>", g["pin_a"]
    assert g["pin_b"] == "<X>> pull<X>: G_pull.json sha256:<H><T>", g["pin_b"]
    assert (g["trailing"], g["trailing_for_cr"]) == ("<X>", "<X><X>"), "a trailing `\\r` takes two: 0.1 drops one"
    assert sorted(g["kills"]) == sorted([F9, F10, F14, F15]), g["kills"]
    assert g["expect_a"] == {"exit": 0, "formulas": 2, "findings": []}, g["expect_a"]
    want = g["expect_b"]
    assert (want["exit"], want["formulas"]) == (1, 0) and len(want["findings"]) == 1, want
    assert want["findings"] == [pin_finding("PULL_PIN_MALFORMED", 2, "> pull<X>: G_pull.json sha256:<H>")], want
    strings = [g["pin_a"], g["pin_b"], g["trailing"], g["trailing_for_cr"], want["findings"][0]["detail"]]
    assert_written_plain(L_EXTRA, L8, strings + g["blanks"])
    return g


def l8_pin(g, blanks, run):
    """The pin line of run "a" or "b", X = `blanks` joined (all 28 in code point order, or the one blank). A trailing X
    after the hash takes two `\\r` when X holds `\\r`: 0.1 drops one."""
    x = "".join(blanks)
    t = g["trailing_for_cr"] if x == "\r" else g["trailing"]
    return g["pin_" + run].replace("<T>", t).replace(g["placeholder"], x)


def l8_pin_oracle(blanks, run):
    """The same line by plain concatenation, the test's own (R17)."""
    x = "".join(blanks)
    t = x + x if x == "\r" else x
    if run == "a":
        return x + ">" + x + "pull:" + x + "G_pull.json" + x + "sha256:<H>" + t
    return x + "> pull" + x + ": G_pull.json sha256:<H>" + t


def l8_case(g, blanks, run):
    """Run A: the blanks stand at five places of one pin, the baseline. Run B: `pull` and `:` hold a blank between them
    (the format wants them to touch), so the one candidate fails the format: PULL_PIN_MALFORMED on line 2 with the line
    stripped (no blank at either edge) as its detail, formulas 0, no hash read."""
    pin = l8_pin(g, blanks, run)
    assert pin == l8_pin_oracle(blanks, run), (run, pin)
    name = f"l8_{run}_" + (cp_id(blanks[0]) if len(blanks) == 1 else "all_28_blanks")
    if run == "a":
        return sweep_case(name, g["claim_case"], pin_text(pin), g["why"], [], formulas=2, exit_=0)
    x = "".join(blanks)
    findings = [pin_finding("PULL_PIN_MALFORMED", 2, "> pull" + x + ": G_pull.json sha256:<H>")]
    assert [dict(f, detail=f["detail"].replace(g["placeholder"], x)) for f in g["expect_b"]["findings"]] == findings
    return sweep_case(name, g["claim_case"], pin_text(pin), g["why"], findings, formulas=0, exit_=1, **UNRUN)


def l8_reads(run, blanks, cand, fmt):
    """In plain Python: what a pin test reads in an l8 run over `blanks` when its candidate test knows the blanks `cand`
    and its format knows `fmt`. Run A's line holds only `blanks`; run B's also holds the spaces of `> pull` and
    `: G_pull.json sha256:`. A line with a blank the candidate test lacks holds no candidate (PULL_UNPINNED). A format
    that lacks one rejects run A (PULL_PIN_MALFORMED); run B, with `pull` and `:` apart, fails the format anyway."""
    used = set(blanks) | ({" "} if run == "b" else set())
    if not used <= cand:
        return UNPINNED
    if run == "a":
        return BASE if used <= fmt else MALFORMED
    return MALFORMED


def check_l8_reads(case, run, blanks):
    """Before the run, by the reference: the claim's verdict (equal to plain Python's), then each pin fault the group
    names: the candidate test for the space and the tab only, for ASCII whitespace only, and each blank left out of the
    28 in turn from the candidate test and the format together, or from the format alone. Every reading equals plain
    Python's; the blank-narrowing faults that lack a blank this run holds read otherwise than the claim does."""
    text, record_hash, values = spec_view(case)
    claimed = summary(ref_verdict(text, values, record_hash))
    assert claimed == l8_reads(run, blanks, BLANKS, BLANKS), claimed
    readings = [(F9, frozenset(" \t"), BLANKS), (F10, ASCII_WHITESPACE, BLANKS)]
    readings += [(F14, BLANKS - {b}, BLANKS - {b}) for b in BLANK_LIST] + [(F15, BLANKS, BLANKS - {b}) for b in BLANK_LIST]
    for fault, cand, fmt in readings:
        read = summary(ref_verdict(text, values, record_hash, pin_blanks=cand, format_blanks=fmt))
        assert read == l8_reads(run, blanks, cand, fmt), (fault, sorted(map(ord, BLANKS - cand)), sorted(map(ord, BLANKS - fmt)), read)
    for b in blanks:  # the kill holds for each blank this run holds
        known = BLANKS - {b}
        assert summary(ref_verdict(text, values, record_hash, pin_blanks=known, format_blanks=known)) != claimed, (F14, uplus(ord(b)))
        if run == "a":
            assert summary(ref_verdict(text, values, record_hash, format_blanks=known)) != claimed, (F15, uplus(ord(b)))


def test_c_dash_03_l8_the_28_blanks_together_stand_in_the_pin_line(baseline, tmp_path):
    """@claim C-DASH-03 — l (8), packed: the group `l8_every_blank_stands_in_the_pin_line` of C-DASH-03.scan.json holds
    two pin lines and the 28 blanks of 0.3 in code point order. Run A puts all 28 before `>`, between `>` and `pull`,
    after `pull:`, between the path and `sha256:` and after the hash: one well-formed pin, the baseline (exit 0, formulas
    2). Run B puts them before `>`, between `pull` and `:` and after the hash: a candidate that fails the format,
    PULL_PIN_MALFORMED on line 2 with the line stripped as its detail (exit 1, formulas 0). Every pin fault that lacks a
    blank of the 28 changes these runs: the candidate test for the space and the tab only, for ASCII whitespace only, each
    blank left out of candidate test and format, each left out of the format alone (run A). The reference and plain
    Python agree on every reading first."""
    assert_baseline(baseline)
    g = l8_group()
    for which in ("a", "b"):
        case = l8_case(g, g["blanks"], which)
        assert_claimed(case)
        check_l8_reads(case, which, g["blanks"])
        p, run = run_case(fresh(tmp_path, which), case)
        assert_case(p, run, case)


@pytest.mark.parametrize("blank", BLANK_LIST, ids=cp_id)
def test_c_dash_03_l8_each_blank_stands_in_the_pin_line(baseline, tmp_path, blank):
    """@claim C-DASH-03 — l (8), one blank at a time: run A (this blank before `>`, between `>` and `pull`, after
    `pull:`, between the path and `sha256:` and after the hash) gives the baseline; run B (this blank before `>`, between
    `pull` and `:` and after the hash) gives PULL_PIN_MALFORMED on line 2 with the line stripped as its detail. A pin test
    that lacks this one blank reads run A as PULL_UNPINNED (the candidate test) or PULL_PIN_MALFORMED (the format alone)
    and run B as PULL_UNPINNED. The faults that name it: the candidate test for the space and the tab only, for ASCII
    whitespace only (for the blanks they lack), and the pin test that knows the other 27. Each reads as plain Python
    says before the run."""
    assert_baseline(baseline)
    g = l8_group()
    for which in ("a", "b"):
        case = l8_case(g, [blank], which)
        assert_claimed(case)
        check_l8_reads(case, which, [blank])
        p, run = run_case(fresh(tmp_path, which), case)
        assert_case(p, run, case)


@pytest.mark.parametrize("which", ["packed", "one"])
def test_c_dash_03_l8_holds_for_any_keys_area_and_line_offset(baseline, tmp_path, which):
    """@claim C-DASH-03 — l (8) (variant, §0.8): the packed runs, and one blank's runs (the blank follows the seed), each
    with random value keys, a random area id and 1-3 blank lines above the title give the same verdicts with every
    expected line moved by the shift, and the reference, reading the variant's own text, agrees."""
    assert_baseline(baseline)
    g = l8_group()
    pick = random.Random(f"{VARIANT_SEED}:{L_EXTRA}:{L8}:pick").choice(BLANK_LIST)
    blanks = g["blanks"] if which == "packed" else [pick]
    for run in ("a", "b"):
        v, _ = run_variant(fresh(tmp_path, run), l8_case(g, blanks, run), f"{L_EXTRA}:{L8}:{which}:{run}")
        assert l8_pin(g, blanks, run) in v["spec_text"].split("\n")


# ---- C-DASH-03 l (9): no other character stands in the pin line ----------------------------------------------------
L9_FORMS = ["after_colon", "before_sha256", "trailing"]
L9_FORM_PINS = {"after_colon": lambda y: "> pull: " + y + " G_pull.json sha256:<H>",
                "before_sha256": lambda y: "> pull: G_pull.json" + y + "sha256:<H>",
                "trailing": lambda y: "> pull: G_pull.json sha256:<H>" + y}  # the test's own pins (R17)
L9_CANDIDATES = ["before_gt", "between_gt_and_pull", "between_pull_and_colon"]
# a one-probe run reads each of these before a sweep. No `>`, `p` or `:`: a pin test widened by one of them stops
# reading the real pin on line 2 as a candidate (the sweeps probe all three all the same).
FORMAT_EXTRA = [0x0301, 0xE000, 0x0378]  # one mark (Mn), one private-use (Co), one unassigned (Cn) code point
FORMAT_ASCII = list("a0-<!#|")  # ordinary ASCII: a letter, a digit, punctuation
# The format side cannot pack (a format place sees one character per run) and 3 x 63k runs would take hours, so it
# samples by category: the suspects (control, format, invisible), a mark, a private-use and an unassigned code point,
# and ordinary ASCII. A format test that counts a whole category as blank (`not c.isprintable()`) shows in it; one that
# counts one code point outside the sample does not (the claims text says so).
FORMAT_SAMPLE = [chr(c) for c in SUSPECTS + FORMAT_EXTRA] + FORMAT_ASCII
L9_CHARS = [chr(c) for c in SUSPECTS + ASTRAL] + FORMAT_ASCII
L9_FORMAT_RUNS = [(name, y) for name in L9_FORMS for y in FORMAT_SAMPLE]


def l9_group():
    g = sweep_group(L_EXTRA, L9, "C-DASH-03", "C-DASH-03 l (9)")
    assert_blanks_are_the_claims()
    assert g["placeholder"] == "<Y>" and sorted(g["kills"]) == sorted([F16, F17]), (g["placeholder"], g["kills"])
    assert g["candidate_lines"] == ["<Y>> pull:", "><Y>pull:", "> pull<Y>:"], g["candidate_lines"]
    assert g["candidate_skips"] == [[], [], [":"]], g["candidate_skips"]  # `:` after `pull` would make a candidate
    assert g["candidate_counts"] == [len(plane()), len(plane()), len(plane()) - 1] == [63458, 63458, 63457]
    assert [chr(int(n[2:], 16)) for n in g["astral_named"]] == [chr(c) for c in ASTRAL], g["astral_named"]
    assert g["expect_candidates"] == {"exit": 0, "formulas": 2, "findings": []}, g["expect_candidates"]
    assert g["format_chars"] == FORMAT_SAMPLE and len(FORMAT_SAMPLE) == 21, g["format_chars"]
    assert sorted(g["format_pins"]) == sorted(L9_FORMS) == sorted(g["expect_format"]), sorted(g["format_pins"])
    pack = g["format_pack"]
    assert pack["placeholder"] == "<PACK>" and pack["guard"] == "x", pack
    assert pack["pin"] == "> pull: x<PACK>G_pull.json sha256:<H>", pack["pin"]
    assert pack["expect"] == {"exit": 1, "formulas": 0, "code": "PULL_MISSING", "line": 2}, pack["expect"]
    assert sorted(pack["runs"]) == ["default_ignorable", "whole_plane"], sorted(pack["runs"])
    assert not {chr(c) for c in IGNORABLE} & BLANKS, "the default-ignorable run holds no blank"
    strings = g["candidate_lines"] + list(g["format_pins"].values()) + [pack["pin"]] + g["format_chars"]
    strings += [w["detail"] for w in g["expect_format"].values()]
    assert_written_plain(L_EXTRA, L9, strings)
    return g


def l9_probes(skips):
    """Every code point of the Basic Multilingual Plane that no blank covers (and NUL, the surrogates and `\\n`) less
    `skips`, then the sixteen astral probes."""
    return [y for y in plane() if y not in skips] + [chr(c) for c in ASTRAL]


def l9_candidates_case(g, i, probes=None):
    """The real pin on line 2, then one line of form i for each probe, then G_spec's lines 3 on. No added line makes a
    candidate (the blanks the claim names would, and no other character): the baseline."""
    form, skips = g["candidate_lines"][i], g["candidate_skips"][i]
    probes = l9_probes(skips) if probes is None else probes
    text = "\n".join(G_SPEC_LINES[:2] + [form.replace(g["placeholder"], y) for y in probes] + G_SPEC_LINES[2:]) + "\n"
    return sweep_case(f"l9_candidates_{L9_CANDIDATES[i]}", g["claim_case"], text, g["why"], [], formulas=2, exit_=0)


def check_l9_candidate_reads(g, i, chars):
    """Before the run, by the reference, over a one-probe run of each of `chars`: the claim's verdict (the baseline), and
    what a candidate test that counts that character as a blank reads: the probe line makes a second candidate,
    PULL_PIN_DUPLICATE on line 3. A format widened alone never reads that line, so the candidate runs leave it to the
    format runs."""
    for y in chars:
        case = l9_candidates_case(g, i, [y])
        assert_claimed(case)
        text, record_hash, values = spec_view(case)
        assert summary(ref_verdict(text, values, record_hash)) == BASE, uplus(ord(y))
        read = summary(ref_verdict(text, values, record_hash, pin_blanks=BLANKS | {y}))
        assert read == L9_WIDENED, (uplus(ord(y)), read)
        assert summary(ref_verdict(text, values, record_hash, format_blanks=BLANKS | {y})) == BASE, uplus(ord(y))


def l9_format_case(g, name, y):
    """The pin line `name` with `y` (a character that is no blank) placed as the group says: one candidate that fails the
    format, PULL_PIN_MALFORMED on line 2 with the line as its detail (`y` stays: strip removes blanks only), formulas 0."""
    pin = g["format_pins"][name].replace(g["placeholder"], y)
    assert pin == L9_FORM_PINS[name](y), (name, pin)
    want = g["expect_format"][name]
    finding = pin_finding("PULL_PIN_MALFORMED", 2, pin)
    assert dict(want, detail=want["detail"].replace(g["placeholder"], y)) == finding, want
    return sweep_case(f"l9_format_{name}_{cp_id(y)}", g["claim_case"], pin_text(pin), g["why"], [finding], formulas=0,
                      exit_=1, **UNRUN)


def check_l9_format_reads(case, y):
    """Before the run, by the reference: the claim's verdict (PULL_PIN_MALFORMED), what a format that counts `y` as a
    blank reads (a well-formed pin: the baseline), and that a candidate test that counts it changes nothing here (the
    pin line holds `y` only after `pull:`, where the candidate test no longer looks)."""
    text, record_hash, values = spec_view(case)
    assert summary(ref_verdict(text, values, record_hash)) == MALFORMED, uplus(ord(y))
    read = summary(ref_verdict(text, values, record_hash, format_blanks=BLANKS | {y}))
    assert read == BASE, (uplus(ord(y)), read)
    assert summary(ref_verdict(text, values, record_hash, pin_blanks=BLANKS | {y})) == MALFORMED, uplus(ord(y))


def l9_pack(g, which):
    """The characters one pack run puts in the pin's path after the guard `x`: each once, in code point order."""
    runs = g["format_pack"]["runs"]
    if which == "default_ignorable":
        assert runs[which] == {"chars": [uplus(c) for c in IGNORABLE]}, runs[which]
        return "".join(map(chr, IGNORABLE))
    assert runs[which] == {"bmp_count": 63457, "skipped": ["/"], "plus_astral": True}, runs[which]
    return "".join(y for y in plane() if y != "/") + "".join(map(chr, ASTRAL))


def l9_pack_case(g, which, chars=None):
    """A pin whose path holds the run's pack (or `chars`) after the guard `x`: the path names no record, PULL_MISSING on
    line 2 with the resolved path as its detail, formulas 0, no hash, no source. A format that counts any one of the
    characters as a blank splits the path there: `sha256:` does not follow, PULL_PIN_MALFORMED."""
    pack = l9_pack(g, which) if chars is None else "".join(chars)
    p = g["format_pack"]
    assert len(set(pack)) == len(pack) and not set(pack) & (BLANKS | {"\n", "\x00", "/"}), "each once, no blank, no slash"
    name = p["guard"] + pack + "G_pull.json"
    assert p["pin"].replace(p["placeholder"], pack) == "> pull: " + name + " sha256:<H>" and os.path.normpath(name) == name
    want = p["expect"]
    finding = pin_finding(want["code"], want["line"], "<pull>")
    return sweep_case(f"l9_pack_{which}", g["claim_case"], pin_text("> pull: " + name + " sha256:<H>"), g["why"], [finding],
                      formulas=0, exit_=1, pull_name=name, pull_kind="missing", expect_pull_sha256=None,
                      expect_pulled_at=None, expect_sources=[])


def check_l9_pack_reads(g, chars):
    """Before the run, by the reference, over a one-character pack of each of `chars`: the claim's verdict (PULL_MISSING
    on line 2) and what a format that counts that character as a blank reads (PULL_PIN_MALFORMED)."""
    for y in chars:
        case = l9_pack_case(g, "default_ignorable", [y])
        assert_claimed(case)
        text, record_hash, values = spec_view(case)
        assert summary(ref_verdict(text, values, record_hash)) == PULL_MISSING_2, uplus(ord(y))
        read = summary(ref_verdict(text, values, record_hash, format_blanks=BLANKS | {y}))
        assert read == MALFORMED, (uplus(ord(y)), read)


@pytest.mark.parametrize("i", range(3), ids=L9_CANDIDATES)
def test_c_dash_03_l9_no_other_character_stands_in_the_candidate_test(baseline, tmp_path, i):
    """@claim C-DASH-03 — l (9), the candidate test: the real pin stays on line 2; one added line per code point of the
    Basic Multilingual Plane that no blank covers (63,458 here, 63,457 for the third form, which leaves out `:`) and per
    astral probe (sixteen) holds the probe Y in one of the candidate's three blank places: `Y> pull:`, `>Y` and `pull:`,
    or `> pull` and `Y:`. No added line makes a candidate, so the run reads as the baseline. A candidate test that counts
    one more character as a blank reads that probe's line as a second pin: PULL_PIN_DUPLICATE on its line, formulas 0.
    Before the run the reference reads each suspect and astral probe that way, in a one-probe run. The claim's own
    regex agrees on every added line (the reference cross-checks both)."""
    assert_baseline(baseline)
    g = l9_group()
    check_l9_candidate_reads(g, i, [y for y in L9_CHARS if y not in g["candidate_skips"][i]])
    case = l9_candidates_case(g, i)
    assert len(case["spec_text"].split("\n")) == 21 + g["candidate_counts"][i] + 16
    assert_claimed(case)
    p, run = run_case(tmp_path, case)
    assert_big(p, run, case)


@pytest.mark.parametrize("name,y", L9_FORMAT_RUNS, ids=[f"{n}-{cp_id(y)}" for n, y in L9_FORMAT_RUNS])
def test_c_dash_03_l9_no_other_character_stands_in_the_pin_format(baseline, tmp_path, name, y):
    """@claim C-DASH-03 — l (9), the format, at three places, a sample of 21 characters (the eleven suspects, a mark, a
    private-use and an unassigned code point, seven ordinary ASCII): the one candidate holds Y between `pull:` and the
    path (with a space at each side), between the path and `sha256:` (no space), or after the hash. Each fails the
    format: PULL_PIN_MALFORMED on line 2 with the line as its detail, formulas 0. A format that counts Y as a blank
    reads a well-formed pin there: the baseline. Each reads that way before the run."""
    assert_baseline(baseline)
    g = l9_group()
    case = l9_format_case(g, name, y)
    assert_claimed(case)
    check_l9_format_reads(case, y)
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


@pytest.mark.parametrize("which", ["default_ignorable", "whole_plane"])
def test_c_dash_03_l9_no_other_character_stands_in_the_pins_path(baseline, tmp_path, which):
    """@claim C-DASH-03 — l (9), inside the path, after a guard character (`x`): `> pull: x` + a pack + `G_pull.json` and
    `sha256:`, the hash. The first pack holds the suspects and every other default-ignorable code point of the Plane (71);
    the second holds every code point of the Plane that no blank covers but NUL, the surrogates, `\\n` and `/` (63,457)
    and the sixteen astral probes, each once. A path that holds no blank stays whole: it names no record, PULL_MISSING on
    line 2 with the resolved path as its detail, formulas 0 (the second path outruns the file system's name limit: still
    PULL_MISSING). A format that counts any one of them as a blank splits the path there and reads PULL_PIN_MALFORMED.
    Before the run the reference reads each suspect and astral probe that way, in a one-character pack."""
    assert_baseline(baseline)
    g = l9_group()
    check_l9_pack_reads(g, L9_CHARS)
    case = l9_pack_case(g, which)
    assert len(case["pull_name"]) == {"default_ignorable": 1 + 71 + 11, "whole_plane": 1 + 63457 + 16 + 11}[which]
    assert_claimed(case)
    p, run = run_case(tmp_path, case)
    assert_big(p, run, case)


@pytest.mark.parametrize("i", range(3), ids=L9_CANDIDATES)
def test_c_dash_03_l9_candidates_hold_for_any_keys_area_and_line_offset(baseline, tmp_path, i):
    """@claim C-DASH-03 — l (9) (variant, §0.8): each candidate form's run with random value keys, a random area id and
    1-3 blank lines above the title gives the same verdict, and the reference, reading the variant's own text, agrees."""
    assert_baseline(baseline)
    run_variant(tmp_path, l9_candidates_case(l9_group(), i), f"{L_EXTRA}:{L9}:candidates:{i}", big=True)


@pytest.mark.parametrize("name", L9_FORMS)
def test_c_dash_03_l9_format_holds_for_any_keys_area_and_line_offset(baseline, tmp_path, name):
    """@claim C-DASH-03 — l (9) (variant, §0.8): each format place with one suspect (the seed picks it), random value
    keys, a random area id and 1-3 blank lines above the title gives PULL_PIN_MALFORMED with the line moved by the
    shift, and the reference, reading the variant's own text, agrees."""
    assert_baseline(baseline)
    g = l9_group()
    y = random.Random(f"{VARIANT_SEED}:{L_EXTRA}:{L9}:pick:{name}").choice(g["format_chars"])
    v, _ = run_variant(tmp_path, l9_format_case(g, name, y), f"{L_EXTRA}:{L9}:format:{name}")
    assert L9_FORM_PINS[name](y) in v["spec_text"].split("\n")


def test_c_dash_03_l9_pack_holds_for_any_keys_area_and_line_offset(baseline, tmp_path):
    """@claim C-DASH-03 — l (9) (variant, §0.8): the default-ignorable pack with random value keys, a random area id and
    1-3 blank lines above the title gives PULL_MISSING with the line moved by the shift, and the reference, reading
    the variant's own text, agrees."""
    assert_baseline(baseline)
    run_variant(tmp_path, l9_pack_case(l9_group(), "default_ignorable"), f"{L_EXTRA}:{L9}:pack")


# ---- C-DASH-03 l (10): a fence that nothing closes hides the pin ----------------------------------------------------
def l10_case():
    g = sweep_group(L_EXTRA, L10, "C-DASH-03", "C-DASH-03 l (10)")
    pin = "> pull: G_pull.json sha256:<H>"
    assert g["name"] == L10 and g["script"] == "dashboard_match.py" and g["argv_extra"] == ["--now", G_NOW], g
    assert g["kills"] == [F8], g["kills"]
    assert g["spec_edits"] == [{"line": 2, "delete": True}] + ins(20, [TICKS, pin]), g["spec_edits"]
    assert (g["expect_exit"], g["expect_formulas"], g["expect_error_prefix"]) == (1, 0, None)
    assert g["expect_findings"] == [pin_finding("PULL_UNPINNED", None, "<any>")], g["expect_findings"]
    assert {k: g[k] for k in UNRUN} == UNRUN, "stage P never ran: no pull, no hash, no record fields"
    return json.loads(json.dumps(g))


def test_c_dash_03_l10_a_fence_nothing_closes_hides_the_pin(baseline, tmp_path):
    """@claim C-DASH-03 — l (10): G_spec with line 2 (the pin) deleted and, after its last line, a marker line (three
    backticks) and the pin: the only marker line has no closing line, so the fence runs to the end of the file (rule 3)
    and hides the pin. The spec holds no pin: PULL_UNPINNED (no line, any detail), formulas 0, exit 1, no pull. A checker
    that drops a fence with no closing line (fault F8: read again as if its marker were no marker) sees the pin live and
    reads the baseline. Before the run the reference reads that fault so, and no other fault of the group changes it."""
    assert_baseline(baseline)
    case = l10_case()
    lines = case_text(case).split("\n")
    assert [n for n, s in enumerate(lines, 1) if holds_marker(s)] == [20], "one marker line, no closing one"
    assert [n for n, s in enumerate(lines, 1) if CLAIM_PIN_CANDIDATE.match(s)] == [21], "the pin lies below it"
    assert [ref_scan(lines)[n - 1][1] for n in (20, 21)] == [2, 3], "rule 2 decides the marker, rule 3 the pin"
    assert_claimed(case)
    assert changed_readings(case) == {(F8, None): BASE}, changed_readings(case)
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


def test_c_dash_03_l10_holds_for_any_keys_area_and_line_offset(baseline, tmp_path):
    """@claim C-DASH-03 — l (10) (variant, §0.8): the same run with random value keys, a random area id and 1-3 blank
    lines above the title gives the same verdict, and the reference, reading the variant's own text, agrees."""
    assert_baseline(baseline)
    run_variant(tmp_path, l10_case(), f"{L_EXTRA}:{L10}")
