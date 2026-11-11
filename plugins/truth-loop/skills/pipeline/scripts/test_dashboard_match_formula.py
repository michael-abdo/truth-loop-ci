"""Round-3 tests for dashboard_match.py, the formula lane (truth-loop v2, build step 6).

Claims: docs/specs/dashboard-match-claims.md, C-DASH-02 cases r, s, t and C-DASH-05 cases n, o (round 3,
loopholes 40-43): the list-number branch of the formula marker, where a comment closer may begin, how long
comment state lasts, and a zero divisor whatever the dividend. Known-bad fixtures:
fixtures/known-bad/C-DASH-02.formula.json and fixtures/known-bad/C-DASH-05.formula.json, one case list per
claim in the layout of the round-1 files (`script`, `why`, `spec_edits` in G_spec numbering, the whole
expected object).

Every helper comes from test_dashboard_match.py by explicit import (never a test function): the §0.7
documents and the session baseline, materialize(), the subprocess runner with its read-only tree oracle,
parse() and the whole-object compare, the variant machinery. So this lane keeps the §0.8 evidence floor
as it is: each run is a separate `python3 -I` process with a PATH-only env from an empty cwd, and the exit
code and the whole stdout object are compared at once. The green baseline is asserted first in every test.

Own oracles (R17: plain Python, asserted before the script runs):
  r  §0.4's list-number branch as string steps, and the formula count and findings it implies;
  s  the offset of every `-->` from the line's last `<!--`; the line opens comment state unless one of them
     begins at offset 4 or later (past the opener's own four characters, §0.3);
  t  the comment geometry after the edits (opener, closer and formula lines) and the verdict §0.3 gives it;
  n, o  plain Python raises ZeroDivisionError on the same arithmetic; for n with a zero lhs, a `0.0` answer
     would pass the comparison, so the case tells that fault apart from the claim.
Every MISMATCH detail is recomputed from the record's values with mismatch_detail(). Every case also runs
as a variant (random value keys, random area id, 1-3 blank lines above the title) from DASH_MATCH_TEST_SEED.

Status today: green. dashboard_match.py already holds each rule these cases probe; they are here to turn red
on the faults their `why` names (a checker that hides a numbered formula, looks for the closer from the wrong
offset or from the first opener, drops or never ends comment state, answers 0.0 for 0 / 0, skips it, or sums
an argument's error away).
"""
import json
import math
import os
import random
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_dashboard_match import (  # noqa: E402  explicit names only; `baseline` is re-exported as a fixture
    G_PULL, G_SPEC_TEXT, VARIANT_SEED, apply_edits, assert_baseline, assert_case, baseline, case_ids,
    check_oracles, fixture, mismatch_detail, rename_keys, run_case, variant_of)

__all__ = ["baseline"]  # the checker's session baseline, used here as a fixture

LANE = {cid: fixture(f"{cid}.formula") for cid in ("C-DASH-02", "C-DASH-05")}
G_LINES = G_SPEC_TEXT.split("\n")
WRONG_SHARE = "Formula: active = sessions_30d * 0.5"  # 50.0 against 41: the wrong formula r and s must not hide
WRONG_TOTAL = "Formula: sessions_30d = sum(web, app)"  # 90.0 against 100: the wrong formula t must not hide


def lane_cases(cid, letter):
    """The cases of one round-3 letter (r, s, t, n, o) from the claim's lane fixture."""
    assert LANE[cid]["claim"] == cid, LANE[cid]["claim"]
    return [c for c in LANE[cid]["cases"] if c["name"].startswith(letter + "_")]


def record_values(case):
    """The record's values as floats: the case's own pull_json, else G_pull (the bytes the test writes)."""
    rec = case.get("pull_json") or G_PULL
    return {k: float(x) for k, x in rec["values"].items()}


# ---- MISMATCH details: plain Python over the record's values (R17) ------------------------------------------
def share(v):
    return ("active", v["active"], v["sessions_30d"] * 0.5, "exact")


def total(v):
    return ("sessions_30d", v["sessions_30d"], v["web"] + v["app"], "exact")


LANE_MISMATCH = {  # case name -> the MISMATCH rows in line order; a MISMATCH case missing here fails its test
    "r_dot_number_wrong_formula_mismatch": [share],
    "r_paren_number_wrong_formula_mismatch": [share],
    "r_indented_two_digit_number_wrong_formula_mismatch": [share],
    "s_empty_comment_closes_on_its_line": [share],
    "s_text_comment_closes_on_its_line": [share],
    "t_closed_comment_leaves_formula_live": [total],
}


def check_lane_oracles(cid, case):
    """The shared oracle (the record's age against --now) and this lane's: the fixture's MISMATCH details,
    all of them and in order, equal what plain Python computes from the record."""
    check_oracles(cid, case)
    got = [f["detail"] for f in case.get("expect_findings", []) if f["code"] == "MISMATCH"]
    v = record_values(case)
    exp = [mismatch_detail(*row(v)) for row in LANE_MISMATCH.get(case["name"], [])]
    assert got == exp, f"fixture detail drifted from plain Python: {got} != {exp}"


def found(case):
    return [(f["code"], f["line"]) for f in case.get("expect_findings", [])]


# ---- r: the list-number branch of the marker (§0.4) ----------------------------------------------------------
R_NAMES = {"r_dot_number_wrong_formula_mismatch", "r_paren_number_wrong_formula_mismatch",
           "r_indented_two_digit_number_wrong_formula_mismatch", "r_numbered_formulas_green",
           "r_numbered_bold_marker_green", "r_number_without_space_not_candidate",
           "r_numbered_formula_outside_requirement"}


def numbered_marker(text):
    """§0.4's list-number branch as string steps: optional spaces, digits, `.` or `)`, whitespace, then the
    marker (a decorated one may open with `*` or `_`). True = a formula candidate under that branch."""
    s = text.lstrip(" ")
    rest = s.lstrip("0123456789")
    if rest == s or rest[:1] not in (".", ")"):
        return False
    rest = rest[1:]
    if not rest[:1].isspace():
        return False
    return rest.lstrip().lstrip("*_").lower().startswith("formula")


def r_verdict(case):
    """(formulas, [(code, line)]) the claim gives an r case: G_spec's two formulas, less each replaced formula
    line that is no candidate; a candidate inserted above `## Requirements` is FORMULA_OUTSIDE_REQUIREMENT; a
    candidate carrying the wrong share formula is a MISMATCH on its line."""
    formulas, findings = 2, []
    for e in case["spec_edits"]:
        text = e["insert"] if "insert" in e else e["text"]
        candidate = numbered_marker(text)
        if "insert" in e:
            assert e["line"] <= G_LINES.index("## Requirements"), e  # above the first block
            if candidate:
                findings.append(("FORMULA_OUTSIDE_REQUIREMENT", e["line"]))
        elif not candidate:
            formulas -= 1
        elif text.endswith(WRONG_SHARE[len("Formula:"):]):
            findings.append(("MISMATCH", e["line"]))
    return formulas, findings


@pytest.mark.parametrize("case", lane_cases("C-DASH-02", "r"), ids=case_ids)
def test_c_dash_02_r_a_list_number_before_the_marker_keeps_the_line_a_candidate(baseline, tmp_path, case):
    """@claim C-DASH-02 (round 3, case r) — `1. Formula:`, `2) Formula:` and an indented `10) Formula:` are
    candidates: the wrong formula on each is a MISMATCH on line 9, `formulas 2`, exit 1 (a marker regex without
    the branch sees one formula and exits 0). B_o: both formulas numbered, or numbered with a bold marker,
    exit 0 with `formulas 2` (never 2 `no_formulas`). Contrast: `1.Formula:` is no candidate (`formulas 1`,
    exit 0); a numbered formula inserted as line 3 is FORMULA_OUTSIDE_REQUIREMENT."""
    assert_baseline(baseline)
    assert {c["name"] for c in lane_cases("C-DASH-02", "r")} == R_NAMES  # no case dropped, none unlisted
    check_lane_oracles("C-DASH-02", case)
    formulas, findings = r_verdict(case)
    assert (case["expect_formulas"], found(case)) == (formulas, findings), case["name"]
    assert case["expect_exit"] == (1 if findings else 0), case["name"]
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


# ---- s: where a closer may begin (§0.3) --------------------------------------------------------------------
OPENER_TAILS = {  # s case -> (what line 8 gains, where each `-->` begins, counted from the line's last `<!--`)
    "s_opener_then_gt_opens_comment": (" <!-->", [2]),
    "s_opener_then_dash_gt_opens_comment": (" <!--->", [3]),
    "s_empty_comment_closes_on_its_line": (" <!---->", [4]),
    "s_text_comment_closes_on_its_line": (" <!--note-->", [8]),
    "s_last_opener_of_the_line_opens_comment": (" <!-- a --> <!--", []),
}


def closer_offsets(line):
    """Where each `-->` at or after the line's last `<!--` begins, counted from that opener (§0.3: `rfind`)."""
    start = line.rfind("<!--")
    return [i - start for i in range(start, len(line)) if line.startswith("-->", i)]


@pytest.mark.parametrize("case", lane_cases("C-DASH-02", "s"), ids=case_ids)
def test_c_dash_02_s_a_closer_counts_only_past_the_last_openers_four_characters(baseline, tmp_path, case):
    """@claim C-DASH-02 (round 3, case s) — line 8 ending `<!-->` or `<!--->` opens comment state (the `-->`
    begins inside the opener), so the wrong formula on line 9 is inert: no finding, `formulas 1`, exit 0. Line 8
    ending `<!---->` or `<!--note-->` closes on the line: line 9 is a MISMATCH, `formulas 2`, exit 1, and line
    10's `-->` is plain text. A closed comment before the line's last opener closes nothing (`rfind`). A closer
    looked for from the `<`, from three or from five characters in, or after the first opener, fails a case."""
    assert_baseline(baseline)
    assert {c["name"] for c in lane_cases("C-DASH-02", "s")} == set(OPENER_TAILS)
    check_lane_oracles("C-DASH-02", case)
    tail, offsets = OPENER_TAILS[case["name"]]
    edits = {e["line"]: e.get("text") for e in case["spec_edits"]}
    assert edits == {8: G_LINES[7] + tail, 9: WRONG_SHARE, 10: "-->"}, edits
    assert closer_offsets(edits[8]) == offsets, (edits[8], offsets)
    if any(o >= len("<!--") for o in offsets):  # closed on line 8: line 9 live and wrong
        assert (case["expect_exit"], case["expect_formulas"], found(case)) == (1, 2, [("MISMATCH", 9)])
    else:  # lines 8-10 inert: only block 2's formula is checked
        assert (case["expect_exit"], case["expect_formulas"], found(case)) == (0, 1, [])
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


# ---- t: how long comment state lasts (§0.3) ----------------------------------------------------------------
T_GEOMETRY = {  # t case -> (opener lines, closer lines, `Formula:` lines) after the edits
    "t_filler_line_keeps_comment_open": ([13], [16], [9, 15]),
    "t_many_filler_lines_keep_comment_open": ([13], [21], [9, 20]),
    "t_closed_comment_leaves_formula_live": ([13], [14], [9, 16]),
    "t_unclosed_opener_makes_the_rest_inert": ([3], [], [10, 15]),
}


def comment_geometry(case):
    lines = apply_edits(G_SPEC_TEXT, case["spec_edits"]).split("\n")
    def at(want):
        return [n for n, s in enumerate(lines, 1) if want(s)]
    return lines, at(lambda s: s == "<!--"), at(lambda s: s == "-->"), at(lambda s: s.startswith("Formula:"))


def t_verdict(case):
    """§0.3 as plain Python over the edited lines: from the opener to the first later closer (or to the end of
    the file) every line is inert; a live `#### R-` header opens a block; each live formula line counts, and
    the wrong total formula is a MISMATCH on its line. (error token, formulas, [(code, line)])."""
    lines, openers, closers, formula_lines = comment_geometry(case)
    (o,) = openers
    c = next((n for n in closers if n > o), len(lines))
    def live(n):
        return not o <= n <= c
    if not [n for n, s in enumerate(lines, 1) if s.startswith("#### R-") and live(n)]:
        return "zero_requirements", None, []
    counted = [n for n in formula_lines if live(n)]
    return None, len(counted), [("MISMATCH", n) for n in counted if lines[n - 1] == WRONG_TOTAL]


@pytest.mark.parametrize("case", lane_cases("C-DASH-02", "t"), ids=case_ids)
def test_c_dash_02_t_comment_state_lasts_until_the_first_later_closer(baseline, tmp_path, case):
    """@claim C-DASH-02 (round 3, case t) — a filler line between `<!--` and the wrong formula keeps the comment
    open (no finding, `formulas 1`, exit 0), and so do six of them; the same wrong formula after a closed
    comment is a MISMATCH on line 16, `formulas 2`, exit 1; `<!--` alone as line 3 makes every later line inert,
    exit 2 `zero_requirements`. A comment state that drops after one line, or never closes, fails a case."""
    assert_baseline(baseline)
    assert {c["name"] for c in lane_cases("C-DASH-02", "t")} == set(T_GEOMETRY)
    check_lane_oracles("C-DASH-02", case)
    _, openers, closers, formula_lines = comment_geometry(case)
    assert (openers, closers, formula_lines) == T_GEOMETRY[case["name"]], (openers, closers, formula_lines)
    error, formulas, findings = t_verdict(case)
    if error:
        assert (case["expect_exit"], case["expect_error_prefix"]) == (2, error), case["name"]
    else:
        assert (case["expect_formulas"], found(case)) == (formulas, findings), case["name"]
        assert case["expect_exit"] == (1 if findings else 0), case["name"]
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


# ---- n, o: a zero divisor whatever the dividend (§0.4 evaluation) ------------------------------------------------
ZERO_DIVISION = {  # n/o case -> (line 9 as the fixture writes it, the same arithmetic in plain Python)
    "n_zero_over_zero_literal": ("Formula: active = 0 / 0", lambda v: 0.0 / 0.0),
    "n_pulled_zero_over_pulled_zero": ("Formula: zero = zero / nil", lambda v: v["zero"] / v["nil"]),
    "n_pulled_zero_over_pulled_zero_with_tolerance": ("Formula: zero = nil / zero ± 5%", lambda v: v["nil"] / v["zero"]),
    "o_divisor_evaluates_to_zero": ("Formula: active = sessions_30d / (web - 60)", lambda v: v["sessions_30d"] / (v["web"] - 60.0)),
    "o_zero_division_inside_sum_argument": ("Formula: active = sum(1, 0 / 0)", lambda v: sum([1.0, 0.0 / 0.0])),
}
FAKE_GREEN = {  # n case with lhs 0: the comparison a `0.0` answer for 0 / 0 would pass (so exit 0, a fake green)
    "n_pulled_zero_over_pulled_zero": lambda v: math.isclose(v["zero"], 0.0, rel_tol=1e-9, abs_tol=0),
    "n_pulled_zero_over_pulled_zero_with_tolerance": lambda v: abs(v["zero"] - 0.0) <= 5 / 100 * abs(v["zero"]),
}
ZERO_DIVISION_FINDING = [{"file": "spec", "line": 9, "requirement": "R-ACME-01", "code": "FORMULA_ERROR",
                          "detail": "zero_division"}]


def check_zero_division(case):
    text, plain = ZERO_DIVISION[case["name"]]
    assert case["spec_edits"] == [{"line": 9, "text": text}], case["spec_edits"]
    v = record_values(case)
    with pytest.raises(ZeroDivisionError):
        plain(v)
    if case["name"] in FAKE_GREEN:
        assert FAKE_GREEN[case["name"]](v) is True, case["name"]
    assert case["expect_findings"] == ZERO_DIVISION_FINDING, case["expect_findings"]
    assert (case["expect_exit"], case["expect_formulas"], case.get("expect_stderr_clean")) == (1, 2, True)


@pytest.mark.parametrize("case", lane_cases("C-DASH-05", "n"), ids=case_ids)
def test_c_dash_05_n_a_zero_over_a_zero_is_zero_division(baseline, tmp_path, case):
    """@claim C-DASH-05 (round 3, case n) — `0 / 0`, a pulled 0 over a pulled 0 (record re-pinned with `zero`
    and `nil`) and the same with `± 5%` are each `[FORMULA_ERROR line 9 "zero_division"]`, `formulas 2`,
    exit 1, no traceback: no comparison runs, so no tolerance passes it. A checker that answers 0.0 for 0 / 0
    prints exit 0 on the zero-lhs lines; one that skips the formula prints exit 0 on all three."""
    assert_baseline(baseline)
    assert {c["name"] for c in lane_cases("C-DASH-05", "n")} == {k for k in ZERO_DIVISION if k.startswith("n_")}
    check_lane_oracles("C-DASH-05", case)
    check_zero_division(case)
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


@pytest.mark.parametrize("case", lane_cases("C-DASH-05", "o"), ids=case_ids)
def test_c_dash_05_o_a_computed_zero_divisor_and_one_inside_sum_are_zero_division(baseline, tmp_path, case):
    """@claim C-DASH-05 (round 3, case o) — `sessions_30d / (web - 60)` (a divisor that evaluates to zero) and
    `sum(1, 0 / 0)` (the error inside a function argument) are each `[FORMULA_ERROR line 9 "zero_division"]`,
    `formulas 2`, exit 1, no traceback: never an exit 2 from a raw ZeroDivisionError, never summed away."""
    assert_baseline(baseline)
    assert {c["name"] for c in lane_cases("C-DASH-05", "o")} == {k for k in ZERO_DIVISION if k.startswith("o_")}
    check_lane_oracles("C-DASH-05", case)
    check_zero_division(case)
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


# ---- variants: every round-3 case under random keys, area and line offset (claims §0.8) -------------------------
VARIANT_LANE = [(cid, c) for cid in LANE for c in LANE[cid]["cases"]]
KEY_WORDS = re.compile(r"\b(?:sessions_30d|active|web|app|email|zero|nil)\b")


@pytest.mark.parametrize("cid,case", VARIANT_LANE, ids=[f"{cid[-2:]}-{c['name']}" for cid, c in VARIANT_LANE])
def test_c_dash_02_and_c_dash_05_round_3_hold_for_any_keys_area_and_line_offset(baseline, tmp_path, cid, case):
    """@claim C-DASH-02, C-DASH-05 (round 3, variant) — each r, s, t, n and o case with random value keys (the
    record's extra `nil` too), a random area id and 1-3 blank lines above the title gives the same verdict with
    every expected line moved by the shift. The seed prints on failure; DASH_MATCH_TEST_SEED=<seed> replays it."""
    assert_baseline(baseline)
    rng = random.Random(f"{VARIANT_SEED}:{cid}.formula:{case['name']}")
    nil = "q" + "".join(rng.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(rng.randint(3, 6)))
    v, info = variant_of(rename_keys(json.loads(json.dumps(case)), {"nil": nil}), rng)
    info["keys"]["nil"] = nil
    print(f"variant: DASH_MATCH_TEST_SEED={VARIANT_SEED} {info}")
    assert "ACME" not in json.dumps(v, ensure_ascii=False), "precondition: the variant renamed the area"
    assert not KEY_WORDS.search(v["spec_text"]), "precondition: the variant renamed every value key"
    assert not KEY_WORDS.search(json.dumps(v.get("pull_json", {}).get("values", {}))), v.get("pull_json")
    p, run = run_case(tmp_path, v)
    assert_case(p, run, v)
