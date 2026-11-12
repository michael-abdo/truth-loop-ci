"""Round-4 tests for dashboard_match.py, the scan lane: claims C-DASH-02 z and C-DASH-03 l, m (truth-loop v2).

Claims: docs/specs/dashboard-match-claims.md, section 0.3 (the ordered scan R-DASH-03 gives since commit 7d82081:
five rules tried in order, the first that fits deciding a line alone, and "blank" = the 28 characters
str.isspace() names), section 0.5 (a pin candidate is a live line of that scan, its blanks hold in the candidate
test and in the format, and the pin's path resolves by name, commit 599a8da), section 2 (loophole 45, the round-4
mutation sweep). Known-bad fixtures: the sub-list `scan_order` of fixtures/known-bad/C-DASH-02.formula.json (z,
7 entries) and the sub-lists `scan_order` (l, 7 entries) and `path_by_name` (m, 2 runs) of C-DASH-03.json. Every
entry names its spec lines one by one, each blank written as a JSON \\u escape.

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
          text the test builds, cross-checked with os.path.normpath, and os.path.realpath names a missing file.
z and l also run as a variant (random value keys, a random area id, 1-3 blank lines above the title) from
DASH_MATCH_TEST_SEED, the reference agreeing on the variant's text; m has no variant pass (its folders matter,
not its lines). One test per sub-list runs with no parameters, so a sub-list emptied or thinned reads red and
never skips.

Status today: GREEN on dashboard_match.py as it stands (its scan already tries the rules in R-DASH-03's order with
str.isspace() blanks, and its pin path is normpath by name). RED, shown on scratch copies of the script, under each
fault an entry's `kills` names: a closing line that opens the comment again (z1, l1); a fence flipped from inside
a comment (z2, l2); a fence marker line that opens a comment (z3, z4, l3); rule 4 tried before rule 2 (z3, l3); a
fence marker counted behind spaces only, behind the space and the tab only, or behind ASCII whitespace only (z5,
z6, l4, l5); a fence with no closing line dropped (z7); the pin-candidate test for the space and the tab only, or
for ASCII whitespace only (l6, l7); the pin's path resolved through os.path.realpath (m).
"""
import functools
import json
import os
import random
import re
import string
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_dashboard_match import (  # noqa: E402  explicit names only; `baseline` is re-exported as a fixture
    FIX, G_NOW, G_PULL_BYTES, G_REQUIREMENT_IDS, G_SPEC_TEXT, VARIANT_SEED, apply_edits, assert_baseline,
    assert_case, baseline, case_ids, check_oracles, fill_hash, fixture, mismatch_detail, record_bytes, rename_keys,
    run_case, run_checked, sha256, variant_of)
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

# ---- C-DASH-03 m as the claim writes it: the folders the test builds, and the two runs on the same bytes ---------
M_FOLDERS = {"spec": "a/real/spec.md", "record": "b/rec/G_pull.json", "link": "b/link", "link_to": "a/real",
             "absent": "a/rec"}
M_PIN_EDIT = [{"line": 2, "text": "> pull: ../rec/G_pull.json sha256:<H>"}]
M_CLAIM = {  # run -> (spec path as passed, the by-name pull, exit, formulas, findings, the faults it kills)
    "m_spec_named_through_the_link": ("b/link/spec.md", "b/rec/G_pull.json", 0, 2, [], [F11]),
    "m_spec_named_by_its_own_folder": ("a/real/spec.md", "a/rec/G_pull.json", 1, 0,
                                       [{"file": "spec", "line": 2, "requirement": None, "code": "PULL_MISSING",
                                         "detail": "<pull>"}], []),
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


def ref_pin_parts(s):
    """(path, hex) of a well-formed pin (a relative path, 64 lower-case hex digits, nothing after), else None."""
    rest = after_blanks(s)
    if rest[:1] != ">":
        return None
    rest = after_blanks(rest[1:])
    if rest[:5] != "pull:":
        return None
    rest = after_blanks(rest[5:])
    end = 0
    while end < len(rest) and rest[end] not in BLANKS:
        end += 1
    path, rest = rest[:end], rest[end:]
    if not path or rest[:1] not in BLANKS:  # `(\S+)\s+`: a path, then at least one blank
        return None
    rest = after_blanks(rest)
    digits = rest[7:71]
    if rest[:7] != "sha256:" or len(digits) != 64 or not set(digits) <= HEX or after_blanks(rest[71:]):
        return None
    return None if path.startswith("/") else (path, digits)


def ref_verdict(text, values, record_hash, inert_of=None, pin_blanks=BLANKS):
    """§0.3 to §0.6 for a spec beside G_pull.json (sha256 `record_hash`) and nothing else: ('error', token) or
    ('ok', exit, formulas, requirement ids, [(line, requirement, code, detail)] in §0.6's order). Stage M runs only
    behind one well-formed pin naming G_pull.json and its hash; any other pin answer keeps formulas at 0."""
    got = ref_run(text, values, mismatch_detail, inert_of)
    if got[0] == "error":
        return got
    lines = [s[:-1] if s.endswith("\r") else s for s in text.split("\n")]
    flags = (inert_of or scan_reading())(lines)
    live = [(n, s) for n, (s, dead) in enumerate(zip(lines, flags), 1) if not dead]
    if pin_blanks is BLANKS:  # two mechanisms for one rule (the claim's regexes): they must agree on every live line
        for n, s in live:
            assert ref_pin_candidate(s) == bool(CLAIM_PIN_CANDIDATE.match(s)), (n, s)
            m = CLAIM_PIN.match(s)
            if ref_pin_candidate(s):
                assert ref_pin_parts(s) == (None if not m or os.path.isabs(m.group(1)) else m.groups()), (n, s)
    pins = [(n, s) for n, s in live if ref_pin_candidate(s, pin_blanks)]
    parts = ref_pin_parts(pins[0][1]) if len(pins) == 1 else None
    if parts == ("G_pull.json", record_hash):
        return got
    if not pins:
        rows = [(None, None, "PULL_UNPINNED", None)]
    elif len(pins) > 1:
        rows = [(n, None, "PULL_PIN_DUPLICATE", ref_strip(s)) for n, s in pins[1:]]
    elif parts is None:
        rows = [(pins[0][0], None, "PULL_PIN_MALFORMED", ref_strip(pins[0][1]))]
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
    """C-DASH-03 m: the sub-list `path_by_name` holds the claim's two runs on one layout, no variant pass."""
    entries = fixture(L_FIXTURE)["path_by_name"]
    assert [e["name"] for e in entries] == list(M_CLAIM), [e["name"] for e in entries]
    for e in entries:
        spec_arg, by_name, exit_, formulas, findings, kills = M_CLAIM[e["name"]]
        assert e["claim_case"] == "C-DASH-03 m" and e["script"] == "dashboard_match.py", e["name"]
        assert e["variant"] is False and e["argv_extra"] == ["--now", G_NOW], e["name"]
        assert e["folders"] == M_FOLDERS and e["spec_edits"] == M_PIN_EDIT, e["name"]
        assert (e["spec_arg"], e["pull_by_name"]) == (spec_arg, by_name), e["name"]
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
    both: the link is the test's own, so the kill holds on any machine. Both runs are one test, so the sub-list
    `path_by_name` emptied or thinned reads red."""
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
        spec_arg = str(root / e["spec_arg"])
        by_name = str(root / e["pull_by_name"])  # the test's own text for the folders it built
        assert by_name == os.path.normpath(os.path.join(os.path.dirname(spec_arg), pin_path)), (by_name, spec_arg)
        through_link = os.path.realpath(os.path.join(os.path.dirname(spec_arg), pin_path))
        if e["kills"]:  # by name the record is there; through the link it is not
            assert os.path.isfile(by_name) and not os.path.lexists(through_link), (by_name, through_link)
        else:
            assert not os.path.lexists(by_name), by_name
        run = {"spec_arg": spec_arg, "spec_bytes": spec_bytes, "resolved_pull": by_name, "rec_bytes": G_PULL_BYTES,
               "pin_hash": pin_hash}
        assert (root / e["spec_arg"]).read_bytes() == spec_bytes, "the same bytes under either name"
        p = run_checked(tmp_path, ["--spec", spec_arg] + e["argv_extra"], cwd)
        obj = assert_case(p, run, e)
        assert obj["pull"] == by_name and obj["spec"] == spec_arg, (obj["pull"], obj["spec"])
