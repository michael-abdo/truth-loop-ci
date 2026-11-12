"""Round-3 tests for dashboard_match.py, the formula lane (truth-loop v2, build step 6, reviewed in round 3b).

Claims: docs/specs/dashboard-match-claims.md, C-DASH-02 cases r to y and C-DASH-05 cases n to v (round 3,
loopholes 40-43, and the round-3b review): the list-number branch and every other live branch of the formula
marker, where a comment closer may begin, how long comment state lasts, fences, duplicates, the grammar's
corners, a zero divisor whatever the dividend, evaluation order, tolerance edges and labels, overflow at any
step (a number literal included), the sign of a zero result, and a finding on one formula never skipping another. Known-bad fixtures:
fixtures/known-bad/C-DASH-02.formula.json and fixtures/known-bad/C-DASH-05.formula.json, one case list per
claim in the layout of the round-1 files (`script`, `why`, `spec_edits` in G_spec numbering, the whole
expected object).

Every helper comes from test_dashboard_match.py by explicit import (never a test function): the §0.7
documents and the session baseline, materialize(), the subprocess runner with its read-only tree oracle,
parse() and the whole-object compare, the variant machinery. So this lane keeps the §0.8 evidence floor
as it is: each run is a separate `python3 -I` process with a PATH-only env from an empty cwd, and the exit
code and the whole stdout object are compared at once. The green baseline is asserted first in every test.

Own oracles (R17: plain Python, asserted before the script runs):
  reference checker  §0.2 to §0.4 written again from the claims, never from dashboard_match.py: the marker as
     string steps (cross-checked against the claim's own regex on every line), inert lines by §0.3's ordered
     scan (round 4: the five numbered rules as a first-fit table over the claim's 28 blanks), headers and
     blocks, a character-scanning lexer with a recursive-descent recogniser for the grammar, and evaluation by
     Python's own float arithmetic with a raise on any non-finite step. It decides the formula count and every
     finding of EVERY case here (and of every variant), so a fixture's expectation ties to the claims by code of
     its own and not only to what the script printed. Its tables (grammar yes/no, marker yes/no) assert before
     they reach the script, so a wrong oracle cannot pass a case. Differential fuzz against the script (about
     220k random bodies, 28k random documents) found no disagreement when it was written;
  r  §0.4's list-number branch as string steps, and the formula count and findings it implies;
  s  the offset of every `-->` from the line's last `<!--`; the line opens comment state unless one of them
     begins at offset 4 or later (past the opener's own four characters, §0.3);
  t  the comment geometry after the edits (opener, closer and formula lines) and the verdict §0.3 gives it;
  u  every marker form as a table row (the line's text, candidate or not) against the claim's regex and the
     reference's string steps; v, w  the inert lines each comment and fence case leaves; x  duplicates;
     y  each grammar corner against the recogniser, and (C-DASH-02) a one-run table of ~100 bodies and ~30
     marker forms;
  n, o  plain Python raises ZeroDivisionError on the same arithmetic; for n with a zero lhs, a `0.0` answer
     would pass the comparison, so the case tells that fault apart from the claim;
  p, q, r, s, t, u, v (C-DASH-05)  the fault reading the case's `why` names (right grouping, equal precedence,
     an exact or right-to-left sum, the alphabetical or last absent key, a tighter or looser band, an absolute
     floor, a strict `<`, `0` read as exact, the other operator order, a re-formatted label, a final-value-only
     overflow check, a skipped next formula, a zero made plain) computed in plain Python: it must give the OTHER
     verdict than the claim, so the case tells the fault apart from the claim (the core counterfactual).
Every MISMATCH detail is recomputed from the record's values with mismatch_detail(). Every case also runs
as a variant (random value keys, random area id, 1-3 blank lines above the title) from DASH_MATCH_TEST_SEED,
and the reference checker's verdict must hold for the variant's text too.

Status today: green. dashboard_match.py already holds each rule these cases probe; they are here to turn red
on the faults their `why` names (a checker that hides a numbered formula, looks for the closer from the wrong
offset or from the first opener, drops or never ends comment state, answers 0.0 for 0 / 0, skips it, or sums
an argument's error away; reads the marker or the grammar looser or tighter than §0.4; groups or ranks an
operator the other way; compares at a tolerance edge with the wrong operator; checks only the final value
for overflow; stops checking after one finding).
"""
import functools
import json
import math
import operator
import os
import random
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_dashboard_match import (  # noqa: E402  explicit names only; `baseline` is re-exported as a fixture
    BASELINE_CASE, G_PULL, G_REQUIREMENT_IDS, G_SPEC_TEXT, VARIANT_SEED, apply_edits, assert_baseline, assert_case,
    baseline, case_ids, check_oracles, fixture, mismatch_detail, rename_keys, run_case, variant_of)

__all__ = ["baseline"]  # the checker's session baseline, used here as a fixture

LANE = {cid: fixture(f"{cid}.formula") for cid in ("C-DASH-02", "C-DASH-05")}
G_LINES = G_SPEC_TEXT.split("\n")
WRONG_SHARE = "Formula: active = sessions_30d * 0.5"  # 50.0 against 41: the wrong formula r and s must not hide
WRONG_TOTAL = "Formula: sessions_30d = sum(web, app)"  # 90.0 against 100: the wrong formula t must not hide


def lane_cases(cid, letter):
    """The cases of one letter (the case-name prefix before the first `_`) from the claim's lane fixture."""
    assert LANE[cid]["claim"] == cid, LANE[cid]["claim"]
    return [c for c in LANE[cid]["cases"] if c["name"].startswith(letter + "_")]


def lane_names(cid, letter):
    return {c["name"] for c in lane_cases(cid, letter)}


def record_values(case):
    """The record's values as floats: the case's own pull_json, else G_pull (the bytes the test writes)."""
    rec = case.get("pull_json") or G_PULL
    return {k: float(x) for k, x in rec["values"].items()}


# ---- the reference checker: §0.2 to §0.4 read again, in other mechanisms than dashboard_match.py (R17) -----------
# From the spec text and the record's values alone it decides the formula count and every finding of every case:
# string steps for the marker (cross-checked against the claim's own regex), §0.3's rule table for inert lines, a
# character-scanning lexer with a recursive-descent recogniser for the grammar, and a tree walk over Python
# floats that raises on a zero divisor and on any non-finite step. dashboard_match.py shares none of this code.
REF_FUNCS = ("sum", "min", "max", "abs", "round")
DIGITS = "0123456789"
KEY_FIRST = "abcdefghijklmnopqrstuvwxyz"
KEY_REST = KEY_FIRST + DIGITS + "_"
CLAIM_REQUIREMENT = re.compile(r"R-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])")  # §0.2's STRICT_R, as the claim writes it
CLAIM_MARKER = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?[*_]*formula[*_]*\s*:[*_]*\s*(.*)$", re.I)  # §0.4, as written


def ref_marker_body(line):
    """§0.4: the body of a formula candidate, None for any other line. The optional prefix has two branches (a
    bullet, a list number), each followed by whitespace; the marker may carry `*` or `_` decoration."""
    rest = line.lstrip()
    starts = [rest]
    if rest[:1] in ("-", "*", "+") and rest[1:2].isspace():
        starts.append(rest[1:].lstrip())
    n = 0
    while n < len(rest) and rest[n].isdecimal():
        n += 1
    if n and rest[n:n + 1] in (".", ")") and rest[n + 1:n + 2].isspace():
        starts.append(rest[n + 1:].lstrip())
    for s in starts:
        s = s.lstrip("*_")
        if s[:7].lower() != "formula":
            continue
        s = s[7:].lstrip("*_").lstrip()
        if s[:1] == ":":
            return s[1:].lstrip("*_").lstrip().strip()
    return None


# §0.3's ordered scan (round 4; R-DASH-03 as commit 7d82081 words it), taken up from the claim's five numbered rules and
# never from the script: a table of (rule number, does it fit, what it does) tried top to bottom, the first rule that
# fits deciding the line alone; "blank" is the claim's own list of 28 code points (`\n` ends a line, so it never sits
# inside one), and rule 4 reads the text after the line's last `<!--` by splitting, where the script uses lstrip()
# and rfind(). Fault readings (test_dashboard_match_scan.py) swap one entry of the table or narrow the blanks.
BLANKS = frozenset(" \t\x0b\x0c\r\x1c\x1d\x1e\x1f\x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007"
                   "\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000")
assert len(BLANKS) == 28, len(BLANKS)


def after_blanks(s, blanks=BLANKS):
    """The line from its first non-blank character on."""
    i = 0
    while i < len(s) and s[i] in blanks:
        i += 1
    return s[i:]


def holds_marker(s, blanks=BLANKS):
    """Rule 2's test: the line's first non-blank characters are three backticks or `~~~` (a fence marker line)."""
    return after_blanks(s, blanks)[:3] in ("```", "~~~")


def leaves_opener_open(s):
    """Rule 4's test: the line holds `<!--` and the text after the four characters of its last `<!--` holds no
    `-->` (`<!--` cannot overlap itself, so the last piece of a split is exactly that text)."""
    *_, after_last = s.split("<!--")
    return "<!--" in s and "-->" not in after_last


def _r1_fits(st, s):  # 1. comment state is on
    return st["comment"]


def _r1(st, s):  # inert; comment state turns off iff the line holds `-->` anywhere; nothing new opens
    st["comment"] = "-->" not in s
    return True


def _r2_fits(st, s):  # 2. a fence marker line
    return holds_marker(s, st["blanks"])


def _r2(st, s):  # inert; fence state flips; nothing else on the line counts
    st["fence"] = not st["fence"]
    return True


def _r3_fits(st, s):  # 3. fence state is on
    return st["fence"]


def _r3(st, s):  # inert
    return True


def _r4_fits(st, s):  # 4. an opener with no closer after it
    return leaves_opener_open(s)


def _r4(st, s):  # inert; comment state turns on
    st["comment"] = True
    return True


def _r5_fits(st, s):  # 5. any other line
    return True


def _r5(st, s):  # live
    return False


REF_RULES = ((1, _r1_fits, _r1), (2, _r2_fits, _r2), (3, _r3_fits, _r3), (4, _r4_fits, _r4), (5, _r5_fits, _r5))


def ref_scan(lines, rules=REF_RULES, blanks=BLANKS):
    """§0.3, one pass top to bottom with fence state and comment state off above line 1: per line (inert, the
    number of the rule that decided it, the numbers of every rule 1-4 that fits it)."""
    st = {"comment": False, "fence": False, "blanks": blanks}
    rows = []
    for s in lines:
        fitting = [(num, act) for num, fits, act in rules if fits(st, s)]
        num, act = fitting[0]
        rows.append((act(st, s), num, sorted({n for n, _ in fitting} - {5})))
    return rows


def ref_inert_flags(lines):
    """§0.3: True for every line rules 1-4 decide (fence lines, fenced lines, comment lines), False for a live one."""
    return [inert for inert, _, _ in ref_scan(lines)]


def ref_inert_lines(text):
    return [n for n, dead in enumerate(ref_inert_flags(text.split("\n")), 1) if dead]


def ref_spec_view(lines, inert_of=None):
    """§0.2: (inert flags, the requirement each line belongs to or None, requirement ids in document order).
    `inert_of` (default: the §0.3 scan) lets a test read the spec under a fault reading of the scan."""
    inert = (inert_of or ref_inert_flags)(lines)
    owner, ids, block = [], [], None  # block = (id, header level)
    for s, dead in zip(lines, inert):
        if not dead:
            hashes = len(s) - len(s.lstrip("#"))
            text = s[hashes:].strip()
            if 1 <= hashes <= 6 and s[hashes:hashes + 1].isspace() and text:
                found_id = CLAIM_REQUIREMENT.match(text)
                if found_id:
                    block = (found_id.group(), hashes)
                    if found_id.group() not in ids:
                        ids.append(found_id.group())
                elif block and hashes <= block[1]:
                    block = None
        owner.append(None if dead or block is None else block[0])
    return inert, owner, ids


class RefBad(Exception):
    """A formula body outside the §0.4 grammar."""


def ref_digit_at(s, i):
    return i < len(s) and s[i] in DIGITS


def ref_lex(body):
    """(kind, text) tokens: num, id, pm (`±` or `+-`), op. Whitespace between tokens is free."""
    out, i = [], 0
    while i < len(body):
        c = body[i]
        if c.isspace():
            i += 1
        elif c in DIGITS:
            j = i
            while ref_digit_at(body, j):
                j += 1
            if body[j:j + 1] == "." and ref_digit_at(body, j + 1):
                j += 1
                while ref_digit_at(body, j):
                    j += 1
            k = j  # an exponent counts only when it holds digits
            if body[k:k + 1] in ("e", "E"):
                k += 1
                if body[k:k + 1] in ("+", "-"):
                    k += 1
                if ref_digit_at(body, k):
                    while ref_digit_at(body, k):
                        k += 1
                    j = k
            out.append(("num", body[i:j]))
            i = j
        elif (c.isascii() and c.isalpha()) or c == "_":
            j = i + 1
            while j < len(body) and body[j].isascii() and (body[j].isalnum() or body[j] == "_"):
                j += 1
            out.append(("id", body[i:j]))
            i = j
        elif c == "±" or body[i:i + 2] == "+-":
            width = 1 if c == "±" else 2
            out.append(("pm", body[i:i + width]))
            i += width
        elif c in "-+*/(),=%":
            out.append(("op", c))
            i += 1
        else:
            raise RefBad(f"character {c!r}")
    return out


def ref_key(text):
    if text in REF_FUNCS or text[0] not in KEY_FIRST or any(c not in KEY_REST for c in text):
        raise RefBad(f"key {text!r}")
    return text


def ref_parse(body):
    """§0.4's grammar by recursive descent: (lhs, tree, tolerance (number text, percent) or None, key tokens in
    order). Raises RefBad when the body does not parse."""
    toks, at = ref_lex(body), [0]

    def peek():
        return toks[at[0]] if at[0] < len(toks) else ("end", "")

    def take(kind, text=None):
        t = peek()
        if t[0] != kind or (text is not None and t[1] != text):
            raise RefBad(f"want {kind} {text} at token {at[0]}")
        at[0] += 1
        return t

    def is_op(*ops):
        return peek()[0] == "op" and peek()[1] in ops

    def expr():
        left = term()
        while is_op("+", "-"):
            left = ("bin", take("op")[1], left, term())
        return left

    def term():
        left = unary()
        while is_op("*", "/"):
            left = ("bin", take("op")[1], left, unary())
        return left

    def unary():
        if is_op("-"):
            take("op")
            return ("neg", unary())
        return atom()

    def atom():
        kind, text = peek()
        if kind == "num":
            take("num")
            return ("num", text)
        if kind == "op" and text == "(":
            take("op")
            inner = expr()
            take("op", ")")
            return inner
        if kind == "id":
            take("id")
            return call(text) if text in REF_FUNCS else ("key", ref_key(text))
        raise RefBad("atom")

    def call(name):
        take("op", "(")
        args, digits = [expr()], None
        if name in ("sum", "min", "max"):
            while is_op(","):
                take("op")
                args.append(expr())
        elif name == "round" and is_op(","):
            take("op")
            digits = take("num")[1]
            if any(c not in DIGITS for c in digits):
                raise RefBad("digits")
            digits = int(digits)
        take("op", ")")
        return ("call", name, args, digits)

    lhs = ref_key(take("id")[1])
    take("op", "=")
    tree, tol = expr(), None
    if peek()[0] == "pm":
        take("pm")
        number = take("num")[1]
        percent = is_op("%")
        if percent:
            take("op")
        tol = (number, percent)
    if peek()[0] != "end":
        raise RefBad("leftover tokens")
    return lhs, tree, tol, [t[1] for t in toks if t[0] == "id" and t[1] not in REF_FUNCS]


def ref_parses(body):
    try:
        ref_parse(body)
    except RefBad:
        return False
    return True


def ref_eval(node, v):
    """§0.4 evaluation over Python floats, left to right; every step must stay finite, a zero divisor raises."""
    kind = node[0]
    if kind == "num":
        r = float(node[1])
    elif kind == "key":
        r = v[node[1]]
    elif kind == "neg":
        r = -ref_eval(node[1], v)
    elif kind == "bin":
        a, b = ref_eval(node[2], v), ref_eval(node[3], v)
        r = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv}[node[1]](a, b)
    else:
        _, name, args, digits = node
        xs = [ref_eval(a, v) for a in args]
        if name == "sum":
            r = functools.reduce(operator.add, xs)  # (a + b) + c; the built-in sum() is compensated on Python 3.12+
        elif name == "min":
            r = min(xs)
        elif name == "max":
            r = max(xs)
        elif name == "abs":
            r = math.fabs(xs[0])
        else:
            r = float(round(xs[0])) if digits is None else round(xs[0], digits)
    if not math.isfinite(r):
        raise OverflowError
    return r


def ref_compare(key, v, tree, tol, detail_of):
    """None when the formula holds, else the MISMATCH detail; ZeroDivisionError / OverflowError when it has no value."""
    result = ref_eval(tree, v)
    lhs = v[key]
    if tol is None:
        ok, label = math.isclose(lhs, result, rel_tol=1e-9, abs_tol=0), "exact"
    else:
        number, percent = tol
        t = float(number)
        if not math.isfinite(t):
            raise OverflowError  # a tolerance literal that float() turns into inf (C-DASH-05 B_f t reads it as overflow)
        limit = t / 100 * abs(lhs) if percent else t
        ok, label = abs(lhs - result) <= limit, number + ("%" if percent else "")
    return None if ok else detail_of(key, lhs, result, label)


def ref_run(text, values, detail_of, inert_of=None):
    """What §0.1 to §0.6 make the checker print for this spec text and these record values (the pin and the
    record are the baseline's): ('error', token), or ('ok', exit, formulas, requirement ids,
    [(line, requirement, code, detail)] in the order §0.6 sorts findings). `inert_of` as in ref_spec_view."""
    lines = [s[:-1] if s.endswith("\r") else s for s in text.split("\n")]
    inert, owner, ids = ref_spec_view(lines, inert_of)
    if not ids:
        return ("error", "zero_requirements")
    found = []
    for n, (s, dead) in enumerate(zip(lines, inert), 1):
        if dead:
            continue
        body, claim = ref_marker_body(s), CLAIM_MARKER.match(s)  # two mechanisms for one rule: they must agree
        assert (body is None) == (claim is None) and (claim is None or claim.group(1).strip() == body), (n, s)
        if body is not None:
            found.append((n, body))
    if not found:
        return ("error", "no_formulas")
    findings, formulas, seen = [], [], set()
    for n, body in found:
        rid = owner[n - 1]
        if rid is None:
            findings.append((n, None, "FORMULA_OUTSIDE_REQUIREMENT", body))
            continue
        try:
            lhs, tree, tol, keys = ref_parse(body)
        except RefBad:
            findings.append((n, rid, "FORMULA_MALFORMED", body))
            continue
        if lhs in seen:
            findings.append((n, rid, "DUPLICATE_FORMULA", lhs))
            continue
        seen.add(lhs)
        formulas.append((n, rid, lhs, tree, tol, keys))
    for n, rid, lhs, tree, tol, keys in formulas:
        absent = next((k for k in keys if k not in values), None)  # the lhs is the first key token
        if absent is not None:
            findings.append((n, rid, "UNKNOWN_KEY", absent))
            continue
        try:
            detail = ref_compare(lhs, values, tree, tol, detail_of)
        except ZeroDivisionError:
            findings.append((n, rid, "FORMULA_ERROR", "zero_division"))
        except OverflowError:
            findings.append((n, rid, "FORMULA_ERROR", "overflow"))
        else:
            if detail is not None:
                findings.append((n, rid, "MISMATCH", detail))
    findings.sort(key=lambda f: (f[0], f[2], f[3]))
    return ("ok", 0 if not findings and formulas else 1, len(formulas), ids, findings)


# ---- what the claims say a case must show: the reference checker over the case's own text -------------------------
def case_text(case):
    """The spec text the case writes: G_spec (or the variant's own text) with the edits applied in order."""
    text = G_SPEC_TEXT if case.get("spec_text") is None else case["spec_text"]
    return apply_edits(text, case.get("spec_edits", []))


def lane_expectation(case):
    """A fixture's expectation in the reference checker's shape: ('error', token) for an exit 2, else ('ok', exit,
    formulas, requirement ids, [(line, requirement, code, detail)]), the findings in the order §0.6 gives."""
    if case["expect_exit"] == 2:
        assert isinstance(case["expect_error_prefix"], str), case["name"]
        return ("error", case["expect_error_prefix"])
    findings = case.get("expect_findings", [])
    assert all(f["file"] == "spec" for f in findings), case["name"]  # the lane's cases leave the record alone
    rows = [(f["line"], f.get("requirement"), f["code"], f["detail"]) for f in findings]
    assert rows == sorted(rows, key=lambda r: (r[0], r[2], r[3])), f"{case['name']}: findings out of §0.6 order"
    return ("ok", case["expect_exit"], case["expect_formulas"], case.get("expect_requirement_ids", G_REQUIREMENT_IDS),
            rows)


# ---- MISMATCH details: plain Python over the record's values (R17) ------------------------------------------
def share(v):
    return ("active", v["active"], v["sessions_30d"] * 0.5, "exact")


def total(v):
    return ("sessions_30d", v["sessions_30d"], v["web"] + v["app"], "exact")


def web_59(v):
    return ("web", v["web"], 59.0, "exact")


def minus_minus(v):  # --sessions_30d * 0.5: two unary minuses cancel
    return ("active", v["active"], -(-v["sessions_30d"]) * 0.5, "exact")


def plus_space_minus(v):  # sessions_30d * 0.4 + - 2: a sum with a negative 2, never the `+-` tolerance sign
    return ("active", v["active"], v["sessions_30d"] * 0.4 + -2.0, "exact")


def sub_chain(v):  # sessions_30d - web - app + -29: left to right
    return ("active", v["active"], v["sessions_30d"] - v["web"] - v["app"] + -29.0, "exact")


def div_chain(v):  # sessions_30d / 10 / 10 * 0.41: left to right
    return ("active", v["active"], v["sessions_30d"] / 10.0 / 10.0 * 0.41, "exact")


def mul_prec(v):  # 1.5 + web / 3 * 2: `*` and `/` bind tighter than `+`
    return ("active", v["active"], 1.5 + v["web"] / 3.0 * 2.0, "exact")


def sum_left(v):  # sum(1e16, 1, 1) - 1e16 + 39: sum adds left to right, so each 1 vanishes
    return ("active", v["active"], functools.reduce(operator.add, [1e16, 1.0, 1.0]) - 1e16 + 39.0, "exact")


def exact_outside(v):
    return ("active", v["active"], 41.00000005, "exact")


def zero_floor(v):
    return ("zero", v["zero"], 1e-10, "exact")


def labelled(label):
    return lambda v: ("active", v["active"], v["sessions_30d"] * 0.5, label)


def tol_zero(label):
    return lambda v: ("active", v["active"], 41.00000002, label)


def rel_limit(v):
    return ("active", v["active"], v["app"] - 1.3, "30%")


def one_ulp(v):  # -42 ± 133.6% against a pulled 125: a difference of exactly 167
    return ("active", v["active"], -42.0, "133.6%")


def zero_with_sign(result):  # a zero result: its sign shows in the MISMATCH detail (`actual=-0.0` or `actual=0.0`)
    return lambda v: ("active", v["active"], result, "exact")


def mismatch_rows(rows, names):
    return {name: rows for name in names}


LANE_MISMATCH = {  # case name -> the MISMATCH rows in line order; a MISMATCH case missing here fails its test
    **mismatch_rows([share], [
        "r_dot_number_wrong_formula_mismatch", "r_paren_number_wrong_formula_mismatch",
        "r_indented_two_digit_number_wrong_formula_mismatch", "s_empty_comment_closes_on_its_line",
        "s_text_comment_closes_on_its_line", "u_star_bullet_marker", "u_plus_bullet_marker", "u_upper_case_marker",
        "u_underscore_decorated_marker", "u_decoration_closes_before_the_colon", "u_space_before_the_colon",
        "u_no_space_after_the_colon", "u_three_digit_list_number", "u_non_ascii_digit_list_number", "u_tab_indented_marker",
        "u_no_break_space_before_the_marker", "u_no_break_space_after_a_bullet", "u_no_break_space_after_a_number",
        "v_closed_comment_followed_by_text_closes_on_its_line", "x_duplicate_never_replaces_the_earlier_formula"]),
    **mismatch_rows([total], [
        "t_closed_comment_leaves_formula_live", "v_closer_after_text_closes_the_comment",
        "v_closer_before_text_closes_the_comment", "v_closer_inside_text_closes_the_comment",
        "w_opener_inside_a_fence_opens_nothing"]),
    "w_mixed_markers_toggle_each_other": [web_59],
    "y_double_minus_is_two_unary_minuses": [minus_minus],
    "y_plus_space_minus_is_no_tolerance_alias": [plus_space_minus],
    "p_subtraction_groups_left_not_hidden": [sub_chain],
    "p_division_groups_left_not_hidden": [div_chain],
    "p_multiplication_binds_tighter_not_hidden": [mul_prec],
    "q_sum_adds_left_to_right_not_hidden": [sum_left],
    "s_exact_fails_just_outside_the_relative_1e_9_band": [exact_outside],
    "s_exact_has_no_absolute_floor_at_zero": [zero_floor],
    "s_tolerance_label_keeps_the_written_number": [labelled("2.50")],
    "s_percent_label_keeps_the_written_number": [labelled("5.0%")],
    "s_exponent_label_keeps_the_written_number": [labelled("1e0")],
    "s_zero_tolerance_is_absolute_not_exact": [tol_zero("0")],
    "s_zero_percent_tolerance_is_absolute_not_exact": [tol_zero("0%")],
    "s_relative_limit_is_t_over_100_times_lhs": [rel_limit],
    "s_relative_limit_is_against_lhs_never_the_larger_side": [labelled("20%")],
    "s_relative_limit_divides_by_100_not_times_0_01": [one_ulp],
    **mismatch_rows([total], [  # C-DASH-05 u: the next formula is still compared after a finding on the first
        "u_unknown_key_does_not_skip_the_next_formula", "u_zero_division_does_not_skip_the_next_formula",
        "u_overflow_does_not_skip_the_next_formula"]),
    "u_mismatch_does_not_skip_the_next_formula": [share, total],
    "v_unary_minus_of_zero_keeps_its_sign": [zero_with_sign(-float("0"))],
    "v_zero_times_negative_keeps_its_sign": [zero_with_sign(0.0 * -1.0)],
    "v_round_without_digits_is_an_integer_round": [zero_with_sign(float(round(-0.4)))],
    "v_round_with_digits_is_a_float_round": [zero_with_sign(round(-0.4, 0))],
}


def check_lane_oracles(cid, case):
    """The shared oracle (the record's age against --now) and this lane's: the fixture's MISMATCH details, all of
    them and in order, equal what plain Python computes from the record, and the reference checker, reading the
    case's own spec text, gives the very verdict the fixture expects (exit, formula count, every finding)."""
    check_oracles(cid, case)
    got = [f["detail"] for f in case.get("expect_findings", []) if f["code"] == "MISMATCH"]
    v = record_values(case)
    exp = [mismatch_detail(*row(v)) for row in LANE_MISMATCH.get(case["name"], [])]
    assert got == exp, f"fixture detail drifted from plain Python: {got} != {exp}"
    assert ref_run(case_text(case), v, mismatch_detail) == lane_expectation(case), case["name"]


def found(case):
    return [(f["code"], f["line"]) for f in case.get("expect_findings", [])]


def test_lane_fixtures_name_every_case_once_and_every_mismatch_row_has_its_case():
    """@claim C-DASH-02, C-DASH-05 (round 3, lane oracle) — case names key every table in this file, so a
    name twice, or a MISMATCH row naming no case, would let a fixture drift past its oracle."""
    names = [c["name"] for cid in LANE for c in LANE[cid]["cases"]]
    assert len(names) == len(set(names)), sorted(n for n in set(names) if names.count(n) > 1)
    assert set(LANE_MISMATCH) <= set(names), sorted(set(LANE_MISMATCH) - set(names))
    for cid in LANE:  # every MISMATCH finding of the lane has its plain-Python row
        for c in LANE[cid]["cases"]:
            assert (c["name"] in LANE_MISMATCH) == any(f["code"] == "MISMATCH" for f in c.get("expect_findings", [])), c["name"]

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



# ---- u: every branch of the formula marker, and the lines that are no candidate (§0.4) --------------------------
U_BODY = "active = sessions_30d * 0.5"  # the wrong share formula: a live candidate shows as a MISMATCH on line 9
U_MARKER = {  # u case -> (the text of line 9, whether §0.4's marker reads it as a formula candidate)
    "u_star_bullet_marker": (f"* Formula: {U_BODY}", True),
    "u_plus_bullet_marker": (f"+ Formula: {U_BODY}", True),
    "u_upper_case_marker": (f"FORMULA: {U_BODY}", True),
    "u_underscore_decorated_marker": (f"_Formula:_ {U_BODY}", True),
    "u_decoration_closes_before_the_colon": (f"**Formula**: {U_BODY}", True),
    "u_space_before_the_colon": (f"Formula : {U_BODY}", True),
    "u_no_space_after_the_colon": (f"Formula:{U_BODY}", True),
    "u_three_digit_list_number": (f"100. Formula: {U_BODY}", True),
    "u_non_ascii_digit_list_number": (f"\u0664. Formula: {U_BODY}", True),  # `\d` on a Python str: Arabic-Indic four
    "u_tab_indented_marker": (f"\tFormula: {U_BODY}", True),
    "u_no_break_space_before_the_marker": (f"\u00a0Formula: {U_BODY}", True),
    "u_no_break_space_after_a_bullet": (f"-\u00a0Formula: {U_BODY}", True),
    "u_no_break_space_after_a_number": (f"1.\u00a0Formula: {U_BODY}", True),
    "u_dash_without_space_is_no_candidate": (f"-Formula: {U_BODY}", False),
    "u_number_then_text_is_no_candidate": (f"1. See Formula: {U_BODY}", False),
    "u_two_prefixes_is_no_candidate": (f"- 1. Formula: {U_BODY}", False),
    "u_quote_is_no_candidate": (f"> Formula: {U_BODY}", False),
    "u_plural_marker_is_no_candidate": (f"Formulas: {U_BODY}", False),
}
U_TRAILING = "u_body_loses_trailing_whitespace"


@pytest.mark.parametrize("case", lane_cases("C-DASH-02", "u"), ids=case_ids)
def test_c_dash_02_u_each_marker_form_is_a_candidate_and_no_other_line_is(baseline, tmp_path, case):
    """@claim C-DASH-02 (round 3, case u) — a marker after `*` or `+`, in capitals, with `_` decoration, a closing
    `**` before the colon, a space before it or none after it, a three-digit list number, an Arabic-Indic digit as
    the list number (`\\d` reads a Python str), a tab, and a no-break space before the marker, after a bullet or
    after a number is a formula candidate: the wrong share formula on line 9 is a MISMATCH, `formulas 2`, exit 1.
    A `-` with no space, `1. See Formula:`, `- 1. Formula:`, `> Formula:` and `Formulas:` are no candidate
    (`formulas 1`, exit 0). The body drops its trailing blanks: `active = 41`."""
    assert_baseline(baseline)
    assert lane_names("C-DASH-02", "u") == set(U_MARKER) | {U_TRAILING}  # no case dropped, none unlisted
    check_lane_oracles("C-DASH-02", case)
    name = case["name"]
    if name == U_TRAILING:  # the body stops at the last non-blank character; above `## Requirements` it is outside
        (edit,) = case["spec_edits"]
        assert edit == {"line": 3, "insert": "Formula: active = 41   \t"}, edit
        assert CLAIM_MARKER.match(edit["insert"]).group(1).strip() == "active = 41"
        assert (case["expect_exit"], case["expect_formulas"]) == (1, 2)
        assert case["expect_findings"] == [{"file": "spec", "line": 3, "requirement": None,
                                            "code": "FORMULA_OUTSIDE_REQUIREMENT", "detail": "active = 41"}]
    else:
        text, candidate = U_MARKER[name]
        assert case["spec_edits"] == [{"line": 9, "text": text}], case["spec_edits"]
        match = CLAIM_MARKER.match(text)  # the claim's own regex, and the string steps, agree with the table
        assert (match is not None) is candidate and (ref_marker_body(text) is not None) is candidate, text
        if candidate:
            assert match.group(1).strip() == U_BODY and ref_marker_body(text) == U_BODY, text
            assert (case["expect_exit"], case["expect_formulas"], found(case)) == (1, 2, [("MISMATCH", 9)])
        else:
            assert (case["expect_exit"], case["expect_formulas"], found(case)) == (0, 1, [])
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


# ---- v: how a comment's opening and closing lines count (§0.3) -------------------------------------------------
V_CASES = {  # v case -> (inert lines after the edits, exit, formulas, [(code, line)])
    "v_closer_after_text_closes_the_comment": ([13, 14], 1, 2, [("MISMATCH", 16)]),
    "v_closer_before_text_closes_the_comment": ([13, 14], 1, 2, [("MISMATCH", 16)]),
    "v_closer_inside_text_closes_the_comment": ([13, 14], 1, 2, [("MISMATCH", 16)]),
    "v_closed_comment_followed_by_text_closes_on_its_line": ([], 1, 2, [("MISMATCH", 9)]),
    "v_formula_on_the_opening_line_is_inert": ([15, 16], 0, 2, []),
    "v_header_on_the_opening_line_is_inert": ([15, 16], 0, 2, []),
    "v_formula_on_the_closing_line_is_inert": ([15, 16], 0, 2, []),
    "v_header_on_the_closing_line_is_inert": ([15, 16], 0, 2, []),
}


@pytest.mark.parametrize("case", lane_cases("C-DASH-02", "v"), ids=case_ids)
def test_c_dash_02_v_the_closer_may_sit_anywhere_on_its_line_and_both_edge_lines_are_inert(baseline, tmp_path, case):
    """@claim C-DASH-02 (round 3, case v) — a `-->` at the end of, at the start of, or inside the text of a line
    closes the comment (the wrong total after it is a MISMATCH on line 16, `formulas 2`, exit 1); text after a
    closed `<!--note-->` leaves the next line live (a MISMATCH on line 9). The opening line and the closing line
    are inert whole: a `Formula:` or a `#### R-ACME-03` header on either one counts for nothing (exit 0, `formulas 2`,
    the requirement ids stay the two of G_spec)."""
    assert_baseline(baseline)
    assert lane_names("C-DASH-02", "v") == set(V_CASES)
    check_lane_oracles("C-DASH-02", case)
    inert, exit_, formulas, findings = V_CASES[case["name"]]
    assert ref_inert_lines(case_text(case)) == inert, ref_inert_lines(case_text(case))
    assert (case["expect_exit"], case["expect_formulas"], found(case)) == (exit_, formulas, findings), case["name"]
    assert case.get("expect_requirement_ids", G_REQUIREMENT_IDS) == G_REQUIREMENT_IDS  # a hidden header opens no block
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


# ---- w: fences against comments (§0.3) ------------------------------------------------------------------------
W_CASES = {  # w case -> (inert lines after the edits, exit, formulas, [(code, line)])
    "w_opener_inside_a_fence_opens_nothing": ([14, 15, 16], 1, 2, [("MISMATCH", 17)]),
    "w_closer_inside_a_fence_changes_nothing": ([14, 15, 16, 17], 0, 1, []),
    "w_indented_fence_markers_toggle": ([14, 15, 16], 0, 1, []),
    "w_info_string_after_the_marker_still_toggles": ([14, 15, 16], 0, 1, []),
    "w_mixed_markers_toggle_each_other": ([14, 15, 16], 1, 2, [("MISMATCH", 17)]),
}


@pytest.mark.parametrize("case", lane_cases("C-DASH-02", "w"), ids=case_ids)
def test_c_dash_02_w_a_fence_toggles_on_its_marker_and_a_comment_marker_inside_it_does_nothing(baseline, tmp_path, case):
    """@claim C-DASH-02 (round 3, case w) — a `<!--` inside a fence opens no comment (the wrong total after the
    fence is a MISMATCH on line 17, `formulas 2`, exit 1); a `-->` inside a fence changes nothing (the fence still
    hides the wrong total). A fence marker with leading spaces, with an info string after it, or of the other
    kind (a `~~~` after a ```) still toggles: the formula after the closing marker is live (a MISMATCH on line 17,
    web 59 against 60), the one inside is inert."""
    assert_baseline(baseline)
    assert lane_names("C-DASH-02", "w") == set(W_CASES)
    check_lane_oracles("C-DASH-02", case)
    inert, exit_, formulas, findings = W_CASES[case["name"]]
    assert ref_inert_lines(case_text(case)) == inert, ref_inert_lines(case_text(case))
    assert (case["expect_exit"], case["expect_formulas"], found(case)) == (exit_, formulas, findings), case["name"]
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


# ---- x: duplicates and malformed candidates (§0.4 classification order) ---------------------------------------
X_CASES = {  # x case -> (exit, formulas, [(code, line)])
    "x_duplicate_lhs_in_another_block": (1, 1, [("DUPLICATE_FORMULA", 14)]),
    "x_duplicate_never_replaces_the_earlier_formula": (1, 2, [("MISMATCH", 9), ("DUPLICATE_FORMULA", 10)]),
    "x_malformed_candidate_defines_no_lhs": (1, 2, [("FORMULA_MALFORMED", 9)]),
}


@pytest.mark.parametrize("case", lane_cases("C-DASH-02", "x"), ids=case_ids)
def test_c_dash_02_x_the_first_formula_for_a_key_stands_and_a_malformed_one_defines_none(baseline, tmp_path, case):
    """@claim C-DASH-02 (round 3, case x) — a second formula for `active` in another block is a DUPLICATE_FORMULA
    on its line (`formulas 1`); the later duplicate never replaces the earlier one (the wrong first formula stays
    a MISMATCH on line 9, the right second one is only a DUPLICATE_FORMULA on line 10); a malformed candidate
    defines no lhs, so the valid formula after it is the first for its key (FORMULA_MALFORMED on line 9, no
    duplicate, `formulas 2`)."""
    assert_baseline(baseline)
    assert lane_names("C-DASH-02", "x") == set(X_CASES)
    check_lane_oracles("C-DASH-02", case)
    exit_, formulas, findings = X_CASES[case["name"]]
    assert (case["expect_exit"], case["expect_formulas"], found(case)) == (exit_, formulas, findings), case["name"]
    if case["name"] == "x_duplicate_never_replaces_the_earlier_formula":
        v = record_values(case)  # the two readings of a duplicate give different verdicts: first stands, or last wins
        assert not math.isclose(v["active"], v["sessions_30d"] * 0.5, rel_tol=1e-9, abs_tol=0)  # first: wrong
        assert abs(v["active"] - v["sessions_30d"] * 0.4) <= 2  # last wins: the right formula, no finding at all
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


# ---- y: grammar corners (§0.4) ---------------------------------------------------------------------------------
Y_BODY = {  # y case -> (the body on line 9, what §0.4 makes of it: a formula that compares, a key the record lacks, or malformed)
    "y_double_minus_is_two_unary_minuses": ("active = --sessions_30d * 0.5", "mismatch"),
    "y_plus_space_minus_is_no_tolerance_alias": ("active = sessions_30d * 0.4 + - 2", "mismatch"),
    "y_unary_plus_is_malformed": ("active = +sessions_30d * 0.4 ± 2", "malformed"),
    "y_empty_min_is_malformed": ("active = min()", "malformed"),
    "y_empty_max_is_malformed": ("active = max()", "malformed"),
    "y_trailing_comma_is_malformed": ("active = sum(web, app,)", "malformed"),
    "y_function_name_as_lhs_is_malformed": ("sum = sessions_30d", "malformed"),
    "y_function_name_as_bare_key_is_malformed": ("active = max * 0.4 ± 2", "malformed"),
    "y_leading_underscore_key_is_malformed": ("_active = sessions_30d * 0.4 ± 2", "malformed"),
    "y_trailing_dot_number_is_malformed": ("active = 41.", "malformed"),
    "y_leading_dot_number_is_malformed": ("active = .41 * 100", "malformed"),
    "y_percent_on_the_lhs_is_malformed": ("active% = sessions_30d", "malformed"),
    "y_negative_round_digits_is_malformed": ("active = round(sessions_30d * 0.41, -1)", "malformed"),
    "y_non_ascii_digits_are_malformed": ("active = \u0664\u0661", "malformed"),
    "y_key_starting_with_a_function_name_is_a_key": ("active = summary * 0.4 ± 2", "unknown_key"),
}


@pytest.mark.parametrize("case", lane_cases("C-DASH-02", "y"), ids=case_ids)
def test_c_dash_02_y_the_grammar_is_closed_at_each_corner(baseline, tmp_path, case):
    """@claim C-DASH-02 (round 3, case y) — outside §0.4's grammar, each a FORMULA_MALFORMED whose detail is the
    body: a unary `+`, an empty `min()` or `max()`, a trailing comma in `sum(web, app,)`, a function name as the
    lhs or as a bare key, a key with a leading `_`, `41.` and `.41`, a `%` on the lhs, a negative `round` digit
    count and non-ASCII digits (`formulas 1`). Inside it: `--x` is two unary minuses (a MISMATCH, actual 50.0),
    `+ -` is a sum with a negative 2 and never the tolerance sign (a MISMATCH, actual 38.0), and `summary` is a key
    (UNKNOWN_KEY), not `sum` followed by `mary`."""
    assert_baseline(baseline)
    assert lane_names("C-DASH-02", "y") == set(Y_BODY)
    check_lane_oracles("C-DASH-02", case)
    body, verdict = Y_BODY[case["name"]]
    assert case["spec_edits"] == [{"line": 9, "text": f"Formula: {body}"}], case["spec_edits"]
    assert ref_parses(body) is (verdict != "malformed"), body  # the recogniser reads the corner the way the table does
    v = record_values(case)
    if verdict == "malformed":
        assert (case["expect_exit"], case["expect_formulas"], found(case)) == (1, 1, [("FORMULA_MALFORMED", 9)])
        assert case["expect_findings"][0]["detail"] == body  # the detail is the body, as written
    elif verdict == "unknown_key":
        assert "summary" not in v and (case["expect_exit"], case["expect_formulas"]) == (1, 2)
        assert case["expect_findings"][0]["code"] == "UNKNOWN_KEY" and case["expect_findings"][0]["detail"] == "summary"
    else:
        assert (case["expect_exit"], case["expect_formulas"], found(case)) == (1, 2, [("MISMATCH", 9)])
        if case["name"] == "y_plus_space_minus_is_no_tolerance_alias":
            assert math.isclose(41.0, 100.0 * 0.4 + -2.0, rel_tol=1e-9, abs_tol=0) is False  # the claim: 38.0, a MISMATCH
            assert abs(41.0 - 100.0 * 0.4) <= 2  # the tolerance reading would pass it: the fault shows as exit 0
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



# ---- p, q: operator grouping and the order a sum adds in (§0.4 evaluation) ----------------------------------------
def passes_exact(lhs, result):
    """§0.4's comparison with no tolerance: math.isclose at a relative 1e-9 and no absolute floor."""
    return math.isclose(lhs, result, rel_tol=1e-9, abs_tol=0)


def left_sum(*xs):
    return functools.reduce(operator.add, xs)  # (a + b) + c: the built-in sum() compensates on Python 3.12+


PQ_ARITH = {  # p/q case -> (the right-hand side on line 9, the claim's value in plain Python, a fault reading's value)
    "p_subtraction_groups_left_green": (
        "sessions_30d - web - app + 31",
        lambda v: v["sessions_30d"] - v["web"] - v["app"] + 31.0,
        lambda v: v["sessions_30d"] - (v["web"] - (v["app"] + 31.0))),  # `-` and `+` grouped to the right
    "p_subtraction_groups_left_not_hidden": (
        "sessions_30d - web - app + -29",
        lambda v: v["sessions_30d"] - v["web"] - v["app"] + -29.0,
        lambda v: v["sessions_30d"] - (v["web"] - (v["app"] + -29.0))),
    "p_division_groups_left_green": (
        "sessions_30d / 10 / 10 * 41",
        lambda v: v["sessions_30d"] / 10.0 / 10.0 * 41.0,
        lambda v: v["sessions_30d"] / (10.0 / (10.0 * 41.0))),  # `/` and `*` grouped to the right
    "p_division_groups_left_not_hidden": (
        "sessions_30d / 10 / 10 * 0.41",
        lambda v: v["sessions_30d"] / 10.0 / 10.0 * 0.41,
        lambda v: v["sessions_30d"] / (10.0 / (10.0 * 0.41))),
    "p_multiplication_binds_tighter_green": (
        "1 + web / 3 * 2",
        lambda v: 1.0 + v["web"] / 3.0 * 2.0,
        lambda v: (1.0 + v["web"]) / 3.0 * 2.0),  # every operator at one level, left to right
    "p_multiplication_binds_tighter_not_hidden": (
        "1.5 + web / 3 * 2",
        lambda v: 1.5 + v["web"] / 3.0 * 2.0,
        lambda v: (1.5 + v["web"]) / 3.0 * 2.0),
    "q_sum_adds_left_to_right_green": (
        "sum(1e16, 1, 1) - 1e16 + 41",
        lambda v: left_sum(1e16, 1.0, 1.0) - 1e16 + 41.0,
        lambda v: math.fsum([1e16, 1.0, 1.0]) - 1e16 + 41.0),  # an exactly rounded sum
    "q_sum_adds_left_to_right_not_hidden": (
        "sum(1e16, 1, 1) - 1e16 + 39",
        lambda v: left_sum(1e16, 1.0, 1.0) - 1e16 + 39.0,
        lambda v: math.fsum([1e16, 1.0, 1.0]) - 1e16 + 39.0),
}


def check_arithmetic(case):
    rhs, claim, fault = PQ_ARITH[case["name"]]
    assert case["spec_edits"] == [{"line": 9, "text": f"Formula: active = {rhs}"}], case["spec_edits"]
    v = record_values(case)
    holds = passes_exact(v["active"], claim(v))
    assert holds == (case["expect_exit"] == 0), (case["name"], claim(v))
    assert passes_exact(v["active"], fault(v)) != holds, (case["name"], fault(v))  # the fault reading gives the other verdict
    assert (case["expect_formulas"], found(case)) == (2, [] if holds else [("MISMATCH", 9)])


@pytest.mark.parametrize("case", lane_cases("C-DASH-05", "p"), ids=case_ids)
def test_c_dash_05_p_operators_of_one_rank_group_left_and_times_binds_tighter_than_plus(baseline, tmp_path, case):
    """@claim C-DASH-05 (round 3, case p) — `sessions_30d - web - app + 31` is 41 and clean, `+ -29` is -19 and a
    MISMATCH; `sessions_30d / 10 / 10 * 41` is 41 and clean, `* 0.41` is 0.41 and a MISMATCH; `1 + web / 3 * 2` is
    41 and clean, `1.5 + …` is 41.5 and a MISMATCH. A checker that groups a chain to the right, or ranks every
    operator alike, reads the clean line as wrong and hides the wrong one: each pair has its own `not_hidden` twin."""
    assert_baseline(baseline)
    assert lane_names("C-DASH-05", "p") == {k for k in PQ_ARITH if k.startswith("p_")}
    check_lane_oracles("C-DASH-05", case)
    check_arithmetic(case)
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


@pytest.mark.parametrize("case", lane_cases("C-DASH-05", "q"), ids=case_ids)
def test_c_dash_05_q_sum_adds_its_arguments_left_to_right(baseline, tmp_path, case):
    """@claim C-DASH-05 (round 3, case q) — `sum(1e16, 1, 1)` adds left to right, so each 1 vanishes into 1e16:
    `sum(1e16, 1, 1) - 1e16 + 41` is 41 and clean, `+ 39` is 39 and a MISMATCH. An exactly rounded sum (math.fsum)
    or a right-to-left sum gives 43 (and 41), the other verdict on each line."""
    assert_baseline(baseline)
    assert lane_names("C-DASH-05", "q") == {k for k in PQ_ARITH if k.startswith("q_")}
    check_lane_oracles("C-DASH-05", case)
    check_arithmetic(case)
    assert left_sum(1e16, 1.0, 1.0) == 1e16 and math.fsum([1e16, 1.0, 1.0]) != 1e16  # the plain facts the case rests on
    assert left_sum(1.0, 1.0, 1e16) != left_sum(1e16, 1.0, 1.0)  # right to left would agree with fsum
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


# ---- r: which absent key an UNKNOWN_KEY names (§0.4 evaluation) ---------------------------------------------------
R_KEYS = {  # r case -> (line 9's body, its key tokens in reading order with the lhs first, the key UNKNOWN_KEY names)
    "r_first_absent_key_is_leftmost": ("active = zebra_key + mango_key", ["active", "zebra_key", "mango_key"], "zebra_key"),
    "r_absent_lhs_comes_before_absent_rhs": ("zeta_ghost = alpha_ghost", ["zeta_ghost", "alpha_ghost"], "zeta_ghost"),
    "r_leftmost_absent_key_inside_a_function": (
        "active = max(sessions_30d, zebra_key) - mango_key", ["active", "sessions_30d", "zebra_key", "mango_key"], "zebra_key"),
    "r_absent_key_is_named_before_any_arithmetic_error": ("active = 1 / 0 + zebra_key", ["active", "zebra_key"], "zebra_key"),
}


@pytest.mark.parametrize("case", lane_cases("C-DASH-05", "r"), ids=case_ids)
def test_c_dash_05_r_the_first_absent_key_in_reading_order_is_the_one_named(baseline, tmp_path, case):
    """@claim C-DASH-05 (round 3, case r) — with two absent keys the finding names the first one read, left to
    right and the lhs first: `zebra_key + mango_key` names `zebra_key` (not the alphabetical first, not the
    last), `zeta_ghost = alpha_ghost` names the lhs, `max(sessions_30d, zebra_key) - mango_key` names `zebra_key`,
    and `1 / 0 + zebra_key` is UNKNOWN_KEY, never a zero_division: a key check comes before any arithmetic."""
    assert_baseline(baseline)
    assert lane_names("C-DASH-05", "r") == set(R_KEYS)
    check_lane_oracles("C-DASH-05", case)
    body, keys, named = R_KEYS[case["name"]]
    assert case["spec_edits"] == [{"line": 9, "text": f"Formula: {body}"}], case["spec_edits"]
    assert ref_parse(body)[3] == keys  # the key tokens, in the order the grammar reads them
    v = record_values(case)
    absent = [k for k in keys if k not in v]
    assert absent[0] == named and len(absent) == len(set(absent))
    if len(absent) > 1:  # the first read is neither the alphabetical first nor the last of the absent keys
        assert named != min(absent) and named != absent[-1], absent
    if "1 / 0" in body:
        with pytest.raises(ZeroDivisionError):
            1.0 / 0.0  # the arithmetic alone would raise; the claim has the absent key win
    assert (case["expect_exit"], case["expect_formulas"]) == (1, 2)
    assert case["expect_findings"] == [{"file": "spec", "line": 9, "requirement": "R-ACME-01", "code": "UNKNOWN_KEY",
                                        "detail": named}]
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


# ---- s: the comparison at its edges and the tolerance label (§0.4 comparison) -------------------------------------
S_READ = {  # s case -> (body, a plain-Python (claim verdict, fault reading's verdict) from the record; True = passes)
    "s_exact_passes_inside_the_relative_1e_9_band": ("active = 41.00000002", lambda v: (
        math.isclose(v["active"], 41.00000002, rel_tol=1e-9, abs_tol=0),
        math.isclose(v["active"], 41.00000002, rel_tol=1e-12, abs_tol=0))),  # a tighter band
    "s_exact_fails_just_outside_the_relative_1e_9_band": ("active = 41.00000005", lambda v: (
        math.isclose(v["active"], 41.00000005, rel_tol=1e-9, abs_tol=0),
        math.isclose(v["active"], 41.00000005, rel_tol=1e-8, abs_tol=0))),  # a looser band
    "s_exact_has_no_absolute_floor_at_zero": ("zero = 1e-10", lambda v: (
        math.isclose(v["zero"], 1e-10, rel_tol=1e-9, abs_tol=0),
        math.isclose(v["zero"], 1e-10, rel_tol=1e-9, abs_tol=1e-9))),  # an absolute floor
    "s_absolute_tolerance_passes_at_the_boundary": ("active = sessions_30d * 0.4 ± 1", lambda v: (
        abs(v["active"] - v["sessions_30d"] * 0.4) <= 1.0,
        abs(v["active"] - v["sessions_30d"] * 0.4) < 1.0)),  # a strict `<`
    "s_zero_tolerance_is_absolute_not_exact": ("active = 41.00000002 ± 0", lambda v: (
        abs(v["active"] - 41.00000002) <= 0.0,
        math.isclose(v["active"], 41.00000002, rel_tol=1e-9, abs_tol=0))),  # a `0` read as no tolerance written
    "s_zero_percent_tolerance_is_absolute_not_exact": ("active = 41.00000002 ± 0%", lambda v: (
        abs(v["active"] - 41.00000002) <= 0.0 / 100 * abs(v["active"]),
        math.isclose(v["active"], 41.00000002, rel_tol=1e-9, abs_tol=0))),
    "s_relative_limit_is_t_over_100_times_lhs": ("active = app - 1.3 ± 30%", lambda v: (
        abs(v["active"] - (v["app"] - 1.3)) <= 30.0 / 100 * abs(v["active"]),
        abs(v["active"] - (v["app"] - 1.3)) <= 30.0 * abs(v["active"]) / 100)),  # the same limit, multiplied first
    "s_relative_limit_is_against_lhs_never_the_larger_side": ("active = sessions_30d * 0.5 ± 20%", lambda v: (
        abs(v["active"] - v["sessions_30d"] * 0.5) <= 20.0 / 100 * abs(v["active"]),
        abs(v["active"] - v["sessions_30d"] * 0.5)
        <= 20.0 / 100 * max(abs(v["active"]), abs(v["sessions_30d"] * 0.5)))),  # the larger of the two sides
    "s_relative_limit_is_against_lhs_never_the_result": ("active = app + 3 ± 20%", lambda v: (
        abs(v["active"] - (v["app"] + 3.0)) <= 20.0 / 100 * abs(v["active"]),
        abs(v["active"] - (v["app"] + 3.0)) <= 20.0 / 100 * abs(v["app"] + 3.0))),  # the value's own size
    "s_relative_limit_divides_by_100_not_times_0_01": ("active = -42 ± 133.6%", lambda v: (
        abs(v["active"] - -42.0) <= 133.6 / 100 * abs(v["active"]),
        abs(v["active"] - -42.0) <= 133.6 * 0.01 * abs(v["active"]))),  # one unit in the last place apart
}
S_LABEL = {  # s case -> (body, the label the MISMATCH detail shows: the number as written)
    "s_tolerance_label_keeps_the_written_number": ("active = sessions_30d * 0.5 ± 2.50", "2.50"),
    "s_percent_label_keeps_the_written_number": ("active = sessions_30d * 0.5 ± 5.0%", "5.0%"),
    "s_exponent_label_keeps_the_written_number": ("active = sessions_30d * 0.5 ± 1e0", "1e0"),
}


@pytest.mark.parametrize("case", lane_cases("C-DASH-05", "s"), ids=case_ids)
def test_c_dash_05_s_the_comparison_holds_at_each_edge_and_the_label_is_the_number_as_written(baseline, tmp_path, case):
    """@claim C-DASH-05 (round 3, case s) — with no tolerance the band is a relative 1e-9 and nothing else: 41.00000002
    passes, 41.00000005 is a MISMATCH, and a lhs of 0 against 1e-10 is a MISMATCH (no absolute floor). An absolute
    tolerance is `<=` (`± 1` passes at a difference of exactly 1); `± 0` and `± 0%` are tolerances of zero, not 'no
    tolerance', so 2e-8 off fails; `± 30%` is `30 / 100 * abs(lhs)`, computed in that order, against the pulled
    figure on the left and never the larger side or the formula's own value (`± 20%` of 41 is 8.2: 9 off fails, 8
    off passes); a difference of exactly 167 against a lhs of 125 fails `± 133.6%` (`133.6 / 100 * 125` is
    166.99999999999997, `133.6 * 0.01 * 125` is 167.0). The tolerance label in a MISMATCH detail is the number as
    written (`2.50`, `5.0%`, `1e0`), never re-formatted."""
    assert_baseline(baseline)
    assert lane_names("C-DASH-05", "s") == set(S_READ) | set(S_LABEL)
    check_lane_oracles("C-DASH-05", case)
    name, v = case["name"], record_values(case)
    if name in S_READ:
        body, verdicts = S_READ[name]
        claim_passes, fault_passes = verdicts(v)
        assert claim_passes == (case["expect_exit"] == 0), name
        assert fault_passes != claim_passes, name  # the fault reading gives the other verdict (the core counterfactual)
    else:
        body, label = S_LABEL[name]
        number = label.rstrip("%")
        limit = float(number) / 100 * abs(v["active"]) if label.endswith("%") else float(number)
        assert abs(v["active"] - v["sessions_30d"] * 0.5) > limit  # 9 off at a limit of 2.5, 2.05 or 1: a MISMATCH
        assert f"{float(number):g}" != number  # a label re-formatted from the float would not be the number as written
        assert case["expect_findings"][0]["detail"].endswith(f"tolerance={label}"), case["expect_findings"][0]["detail"]
    assert case["spec_edits"] == [{"line": 9, "text": f"Formula: {body}"}], case["spec_edits"]
    assert (case["expect_formulas"], found(case)) == (2, [] if case["expect_exit"] == 0 else [("MISMATCH", 9)])
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


# ---- t: a divisor of zero in either sign, and a non-finite number anywhere (§0.4 evaluation) ----------------------
def not_finite(x):
    assert not math.isfinite(x), x
    return "overflow"


def hidden_by_a_later_step(step, final, v):
    """An intermediate step that is not finite while the final value is finite and passes: a checker that looks
    only at the final value prints a clean line."""
    assert not math.isfinite(step) and math.isfinite(final) and passes_exact(v["active"], final), (step, final)
    return "overflow"


def infinite_tolerance(v):
    t = float("1e400")
    assert math.isinf(t) and abs(v["active"] - v["sessions_30d"] * 0.5) <= t  # compared plainly it passes
    return "overflow"


def zero_divisor(expr):
    def check(v):
        with pytest.raises(ZeroDivisionError):
            expr(v)
        return "zero_division"
    return check


T_FACTS = {  # t case -> (body, a plain-Python check of its arithmetic returning the FORMULA_ERROR detail)
    "t_infinite_tolerance_literal_is_overflow": ("active = sessions_30d * 0.5 ± 1e400", infinite_tolerance),
    "t_negative_zero_literal_divisor_is_zero_division": (
        "active = sessions_30d / -0", zero_divisor(lambda v: v["sessions_30d"] / -0.0)),
    "t_negative_zero_computed_divisor_is_zero_division": (
        "active = sessions_30d / (0 * -1)", zero_divisor(lambda v: v["sessions_30d"] / (0.0 * -1.0))),
    "t_addition_overflow_is_overflow": ("active = 1e308 + 1e308", lambda v: not_finite(1e308 + 1e308)),
    "t_subtraction_overflow_is_overflow": ("active = -1e308 - 1e308", lambda v: not_finite(-1e308 - 1e308)),
    "t_division_overflow_is_overflow": ("active = 1e308 / 0.1", lambda v: not_finite(1e308 / 0.1)),
    "t_sum_overflow_is_overflow": ("active = sum(1e308, 1e308)", lambda v: not_finite(left_sum(1e308, 1e308))),
    "t_intermediate_overflow_is_not_hidden_by_a_division": (
        "active = 41 + 1 / (1e200 * 1e200)",
        lambda v: hidden_by_a_later_step(1e200 * 1e200, 41.0 + 1.0 / (1e200 * 1e200), v)),
    "t_intermediate_overflow_is_not_hidden_by_min": (
        "active = min(1e200 * 1e200, 41)", lambda v: hidden_by_a_later_step(1e200 * 1e200, min(1e200 * 1e200, 41.0), v)),
    "t_overflowing_literal_alone_is_overflow": ("active = 1e400", lambda v: not_finite(float("1e400"))),
    "t_overflowing_literal_is_not_hidden_by_min": (
        "active = min(1e400, 41)", lambda v: hidden_by_a_later_step(float("1e400"), min(float("1e400"), 41.0), v)),
    "t_overflowing_literal_is_not_hidden_by_a_division": (
        "active = 41 + 1 / 1e400", lambda v: hidden_by_a_later_step(float("1e400"), 41.0 + 1.0 / float("1e400"), v)),
}


@pytest.mark.parametrize("case", lane_cases("C-DASH-05", "t"), ids=case_ids)
def test_c_dash_05_t_a_negative_zero_divisor_and_any_non_finite_step_are_errors_not_values(baseline, tmp_path, case):
    """@claim C-DASH-05 (round 3, case t) — `/ -0` and `/ (0 * -1)` are zero_division (Python raises for `-0.0` too);
    a sum, difference, quotient or `sum()` whose finite inputs give a non-finite answer is `overflow`; so is a
    non-finite step that a later step turns back into a finite number (`41 + 1 / (1e200 * 1e200)`,
    `min(1e200 * 1e200, 41)`), a number literal that is already `inf` (`1e400` alone, under `min`, under a
    division) and a tolerance literal written `1e400`. Each is `[FORMULA_ERROR line 9]`, `formulas 2`,
    exit 1, no traceback. A checker that looks only at the final value, or treats `inf` as an ordinary number,
    compares instead: a MISMATCH, or a clean exit 0."""
    assert_baseline(baseline)
    assert lane_names("C-DASH-05", "t") == set(T_FACTS)
    check_lane_oracles("C-DASH-05", case)
    body, facts = T_FACTS[case["name"]]
    assert case["spec_edits"] == [{"line": 9, "text": f"Formula: {body}"}], case["spec_edits"]
    detail = facts(record_values(case))
    assert case["expect_findings"] == [{"file": "spec", "line": 9, "requirement": "R-ACME-01", "code": "FORMULA_ERROR",
                                        "detail": detail}], case["expect_findings"]
    assert (case["expect_exit"], case["expect_formulas"], case.get("expect_stderr_clean")) == (1, 2, True)
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


# ---- u: a finding on one formula never skips the next (§0.4 evaluation, §0.6) ---------------------------------------
U_NEXT = {  # C-DASH-05 u case -> (line 9's body, the (code, detail) the first formula gets, how plain Python reads it)
    "u_unknown_key_does_not_skip_the_next_formula": ("active = zebra_key * 0.4", ("UNKNOWN_KEY", "zebra_key"),
                                                     lambda v: "zebra_key" not in v),
    "u_zero_division_does_not_skip_the_next_formula": ("active = sessions_30d / 0", ("FORMULA_ERROR", "zero_division"),
                                                       lambda v: zero_divisor(lambda w: w["sessions_30d"] / 0.0)(v) == "zero_division"),
    "u_overflow_does_not_skip_the_next_formula": ("active = 1e200 * 1e200", ("FORMULA_ERROR", "overflow"),
                                                  lambda v: not_finite(1e200 * 1e200) == "overflow"),
    "u_mismatch_does_not_skip_the_next_formula": ("active = sessions_30d * 0.5",
                                                  ("MISMATCH", lambda v: mismatch_detail(*share(v))),
                                                  lambda v: not passes_exact(v["active"], v["sessions_30d"] * 0.5)),
}


@pytest.mark.parametrize("case", lane_cases("C-DASH-05", "u"), ids=case_ids)
def test_c_dash_05_u_a_finding_on_one_formula_leaves_the_next_formula_compared(baseline, tmp_path, case):
    """@claim C-DASH-05 (round 3, case u) — an UNKNOWN_KEY, a zero_division, an overflow and a MISMATCH on the share
    formula (line 9) leave the wrong total formula (line 14) compared: two findings, the first on line 9 and a
    MISMATCH on line 14 (90.0 against 100.0), `formulas 2`, exit 1. A checker that stops after the first finding,
    or after the first finding of one kind, prints one."""
    assert_baseline(baseline)
    assert lane_names("C-DASH-05", "u") == set(U_NEXT)
    check_lane_oracles("C-DASH-05", case)
    body, (code, detail), plain = U_NEXT[case["name"]]
    assert case["spec_edits"] == [{"line": 9, "text": f"Formula: {body}"}, {"line": 14, "text": WRONG_TOTAL}], case["spec_edits"]
    v = record_values(case)
    assert plain(v) is True, case["name"]
    assert v["web"] + v["app"] != v["sessions_30d"]  # the second formula is wrong against this record: a MISMATCH if compared
    want = detail(v) if callable(detail) else detail  # a MISMATCH's detail is what plain Python computes
    assert found(case) == [(code, 9), ("MISMATCH", 14)] and case["expect_findings"][0]["detail"] == want
    assert (case["expect_exit"], case["expect_formulas"], case.get("expect_stderr_clean")) == (1, 2, True)
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)



# ---- v: the sign of a zero result (§0.4 evaluation: unary minus, `*` and the two round forms) ---------------------
V_ZERO = {  # C-DASH-05 v case -> (the right-hand side, its value in plain Python, a fault reading's value)
    "v_unary_minus_of_zero_keeps_its_sign": ("-0", lambda: -float("0"), lambda: 0.0 - float("0")),  # `0 - x`
    "v_zero_times_negative_keeps_its_sign": ("0 * -1", lambda: 0.0 * -1.0, lambda: 0.0 * -1.0 + 0.0),  # zero made plain
    "v_round_without_digits_is_an_integer_round": (  # float(round(x)): the int 0 has no sign; a float round keeps it
        "round(-0.4)", lambda: float(round(-0.4)), lambda: round(-0.4, 0)),
    "v_round_with_digits_is_a_float_round": (  # round(x, n): a float round keeps the sign; float(round(x)) loses it
        "round(-0.4, 0)", lambda: round(-0.4, 0), lambda: float(round(-0.4))),
}


@pytest.mark.parametrize("case", lane_cases("C-DASH-05", "v"), ids=case_ids)
def test_c_dash_05_v_a_zero_result_keeps_the_sign_python_gives_it_in_the_mismatch_detail(baseline, tmp_path, case):
    """@claim C-DASH-05 (round 3, case v) — unary minus and `*` are IEEE double, `round(x)` is `float(round(x))`
    (an int round) and `round(x, n)` is `round(x, n)` (a float round), so against the pulled 41 the MISMATCH prints
    `actual=-0.0` for `-0`, `0 * -1` and `round(-0.4, 0)`, and `actual=0.0` for `round(-0.4)`. The line stays a
    MISMATCH under every fault reading (a negation built as `0 - x`, a zero made plain, a float round for
    `round(x)`, an int round for `round(x, n)`), so only the printed value tells."""
    assert_baseline(baseline)
    assert lane_names("C-DASH-05", "v") == set(V_ZERO)
    check_lane_oracles("C-DASH-05", case)
    body, value, fault = V_ZERO[case["name"]]
    assert case["spec_edits"] == [{"line": 9, "text": f"Formula: active = {body}"}], case["spec_edits"]
    claim, other = repr(value()), repr(fault())
    assert {claim, other} == {"0.0", "-0.0"}  # the claim's reading and the fault's differ in the sign of zero only
    assert found(case) == [("MISMATCH", 9)] and (case["expect_exit"], case["expect_formulas"]) == (1, 2)
    assert f" actual={claim} " in case["expect_findings"][0]["detail"], case["expect_findings"][0]["detail"]
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


# ---- two bulk tables, one run each: what the grammar takes and refuses, and every marker form (§0.4) ------------
GA_ACCEPT = [  # (right-hand side the grammar takes, its value in plain Python from the record's values `v`)
    ("41", lambda v: 41.0),
    ("-sessions_30d", lambda v: -v["sessions_30d"]),
    ("--web", lambda v: -(-v["web"])),
    ("0.4 + - 2", lambda v: 0.4 + -2.0),
    ("1 + 2 * 3 - 4 / 2", lambda v: 1.0 + 2.0 * 3.0 - 4.0 / 2.0),
    ("(1 + 2) * 3", lambda v: (1.0 + 2.0) * 3.0),
    ("(((web)))", lambda v: v["web"]),
    ("web*2/3", lambda v: v["web"] * 2.0 / 3.0),
    ("web-app-email", lambda v: v["web"] - v["app"] - v["email"]),
    ("sum(web)", lambda v: v["web"]),
    ("sum(web, app, email)", lambda v: v["web"] + v["app"] + v["email"]),
    ("min(web)", lambda v: v["web"]),
    ("min(web, app)", lambda v: min(v["web"], v["app"])),
    ("max(web, app, email)", lambda v: max(v["web"], v["app"], v["email"])),
    ("abs(app - web)", lambda v: math.fabs(v["app"] - v["web"])),
    ("round(web / 7)", lambda v: float(round(v["web"] / 7.0))),
    ("round(web / 7, 2)", lambda v: round(v["web"] / 7.0, 2)),
    ("round(2.5)", lambda v: float(round(2.5))),
    ("round(web, 0)", lambda v: round(v["web"], 0)),
    ("1e2", lambda v: 100.0),
    ("1E2", lambda v: 100.0),
    ("1e+2", lambda v: 100.0),
    ("1e-2", lambda v: 0.01),
    ("0.5", lambda v: 0.5),
    ("007", lambda v: 7.0),
    ("web - -2", lambda v: v["web"] - -2.0),
    ("web ± 0", lambda v: v["web"]),
    ("web ± 0%", lambda v: v["web"]),
    ("web ± 5.0%", lambda v: v["web"]),
    ("web ± 1e0", lambda v: v["web"]),
    ("web ± 2.50", lambda v: v["web"]),
    ("web +- 2", lambda v: v["web"]),
]
GA_REJECT = [  # right-hand sides outside §0.4's grammar: each a FORMULA_MALFORMED whose detail is the body
    "+web", "web ** 2", "web == 60", "web = 60", "web ± -2", "web ± +2", "web ± 2 ± 3", "web ±",
    "web 60", "1 2", "sum()", "min()", "max()", "abs()", "sum(web,)", "sum(,web)", "abs(web, app)", "round(web, 2, 3)",
    "round(web, -1)", "round(web, 1.5)", "round(web, app)", "round(web,)", "round()", "(web", "web)", "()", ".5", "5.",
    "1e", "1e+", "0x10", "1_000", "Web", "web * ", "* web", "web // 2", "web % 2", '"web"', "web > 1", "web, app",
    "max web", "sum", "\u0664\u0661", "web ± 1%%", "= web",
]
GA_FIRST_LINE = 10  # the table's rows go in after G_spec's line 9, inside R-ACME-01


def interleaved(good, bad):
    """good and bad rows one after the other (g0, b0, g1, b1, ...), so a refused body never sits in a run of its own."""
    out = []
    for i in range(max(len(good), len(bad))):
        out += [("good", good[i])] if i < len(good) else []
        out += [("bad", bad[i])] if i < len(bad) else []
    return out


def bulk_case(name, why, rows, values, findings, formulas):
    """A synthetic case in the fixtures' shape: G_spec with one line per row inserted after line 9, the record
    carrying `values` beside G_pull's. Row i is line GA_FIRST_LINE + i of the edited spec."""
    edits = [{"line": GA_FIRST_LINE + i, "insert": text} for i, text in enumerate(rows)]
    pull = dict(G_PULL, values={**G_PULL["values"], **values})
    return dict(BASELINE_CASE, name=name, why=why, spec_edits=edits, pull_json=pull, expect_exit=1 if findings else 0,
                expect_formulas=formulas, expect_findings=findings, expect_stderr_clean=True)


def grammar_case():
    base = {k: float(x) for k, x in G_PULL["values"].items()}
    rows, values, findings, formulas = [], {}, [], 2
    for n, (kind, item) in enumerate(interleaved(GA_ACCEPT, GA_REJECT)):
        key = f"ga{n:02d}"
        rhs = item[0] if kind == "good" else item
        rows.append(f"Formula: {key} = {rhs}")
        if kind == "good":
            values[key] = item[1](base)  # the record's value for the lhs: plain Python's value, so the line stays clean
            formulas += 1
        else:  # the record has no such key, so a body wrongly taken shows as an UNKNOWN_KEY instead
            findings.append({"file": "spec", "line": GA_FIRST_LINE + n, "requirement": "R-ACME-01",
                             "code": "FORMULA_MALFORMED", "detail": f"{key} = {rhs}".strip()})
    why = "every body the grammar takes compares clean at its plain-Python value; every body it refuses is malformed"
    return bulk_case("bulk_grammar_table", why, rows, values, findings, formulas)


def test_c_dash_02_bulk_the_grammar_takes_each_body_it_lists_and_refuses_each_body_it_does_not(baseline, tmp_path):
    """@claim C-DASH-02 (round 3, bulk grammar table) — one run with every right-hand side §0.4's grammar takes
    (numbers with and without exponent, unary minus, nesting, each function with its arguments, round digits,
    every tolerance form) beside every one it refuses (unary `+`, `**`, `==`, a second `=`, a signed or doubled
    tolerance, empty or comma-faulty argument lists, a wrong argument count, a negative or fractional round digit
    count, `.5`, `5.`, `1e`, `0x10`, `1_000`, an upper-case key, a bare function name, a stray operator, a string,
    non-ASCII digits). Each taken body is a formula that compares clean against its plain-Python value; each
    refused one is a FORMULA_MALFORMED whose detail is the body. A checker that takes a refused body or refuses a
    taken one prints a different object."""
    assert_baseline(baseline)
    assert len(GA_ACCEPT) >= 30 and len(GA_REJECT) >= 40  # the table did not shrink
    assert len({rhs for rhs, _ in GA_ACCEPT}) == len(GA_ACCEPT) and len(set(GA_REJECT)) == len(GA_REJECT)
    assert not {rhs for rhs, _ in GA_ACCEPT} & set(GA_REJECT)
    for rhs, _ in GA_ACCEPT:
        assert ref_parses(f"ga00 = {rhs}"), rhs  # the recogniser reads every row the way the table does
    for rhs in GA_REJECT:
        assert not ref_parses(f"ga00 = {rhs}"), rhs
    case = grammar_case()
    assert case["expect_formulas"] == 2 + len(GA_ACCEPT) and len(case["expect_findings"]) == len(GA_REJECT)
    check_lane_oracles("C-DASH-02", case)
    p, run = run_case(tmp_path, case)
    assert_case(p, run, case)


MK_YES = [  # lines the marker reads as a formula candidate; {b} is the body
    "Formula: {b}", "formula: {b}", "FORMULA: {b}", "   Formula: {b}", "- Formula: {b}", "* Formula: {b}",
    "+ Formula: {b}", "-    Formula: {b}", "1. Formula: {b}", "2) Formula: {b}", "   10) Formula: {b}",
    "100. Formula: {b}", "**Formula:** {b}", "- **Formula:** {b}", "1. _Formula:_ {b}", "**Formula**: {b}",
    "_Formula_: {b}", "Formula :{b}", "Formula:{b}", "*Formula: {b}", "\tFormula: {b}", "1)\tFormula: {b}",
]
MK_NO = [  # lines the marker does not read: no candidate, so no finding even for a body that cannot parse
    "1.Formula: {b}", "-Formula: {b}", "See Formula: {b}", "> Formula: {b}", "Formulas: {b}", "- 1. Formula: {b}",
    "1. See Formula: {b}", "Note: Formula: {b}", "<!-- Formula: {b} -->", "| Formula: {b} |", "1: Formula: {b}",
    "a. Formula: {b}", "Formula; {b}", "Formula {b}",
]
MK_NO_LAST = "#### Formula: {b}"  # a header line (no requirement id): it ends the block, so it goes last


def marker_case():
    rows, values, formulas = [], {}, 2
    for n, (kind, template) in enumerate(interleaved(MK_YES, MK_NO) + [("bad", MK_NO_LAST)]):
        key = f"mk{n:02d}"
        if kind == "good":
            rows.append(template.format(b=f"{key} = 1"))
            values[key] = 1.0  # the record has the lhs, so a live row compares clean
            formulas += 1
        else:  # a body that cannot parse: a row wrongly read as a candidate shows as FORMULA_MALFORMED
            rows.append(template.format(b=f"{key} = (("))
    why = "every marker form of §0.4 is a candidate and every near miss is none"
    return bulk_case("bulk_marker_table", why, rows, values, [], formulas)


def test_c_dash_02_bulk_the_marker_reads_each_form_it_lists_and_no_near_miss(baseline, tmp_path):
    """@claim C-DASH-02 (round 3, bulk marker table) — one run with every marker form §0.4 names (any case,
    indent, a bullet `-` `*` `+` with one or more spaces or a tab, a list number with `.` or `)` of one to three
    digits, `*` or `_` decoration before and after the word and after the colon, a space before the colon or none
    after) as a clean formula, and every near miss (`1.Formula:`, `-Formula:`, text before the marker, a quote,
    `Formulas:`, two prefixes, a table cell, a comment, a header, a missing colon) as no candidate, with a body that
    cannot parse so a row wrongly read as live shows as FORMULA_MALFORMED. The line count of `formulas` is the
    count of the first group alone."""
    assert_baseline(baseline)
    assert len(MK_YES) >= 20 and len(MK_NO) >= 10
    for template in MK_YES + MK_NO + [MK_NO_LAST]:
        line = template.format(b="x = 1")  # the claim's regex and the string steps agree with the table
        yes = template in MK_YES
        match = CLAIM_MARKER.match(line)
        assert (match is not None) is yes and (ref_marker_body(line) is not None) is yes, line
        if yes:
            assert match.group(1).strip() == ref_marker_body(line) == "x = 1", line
    case = marker_case()
    assert case["expect_formulas"] == 2 + len(MK_YES) and case["expect_findings"] == [] and case["expect_exit"] == 0
    check_lane_oracles("C-DASH-02", case)
    p, run = run_case(tmp_path, case)
    obj = assert_case(p, run, case)
    assert obj["formulas"] == 2 + len(MK_YES) and obj["findings"] == [] and obj["ok"] is True


# ---- variants: every round-3 case under random keys, area and line offset (claims §0.8) -------------------------
VARIANT_LANE = [(cid, c) for cid in LANE for c in LANE[cid]["cases"]]
KEY_WORDS = re.compile(r"\b(?:sessions_30d|active|web|app|email|zero|nil)\b")


@pytest.mark.parametrize("cid,case", VARIANT_LANE, ids=[f"{cid[-2:]}-{c['name']}" for cid, c in VARIANT_LANE])
def test_c_dash_02_and_c_dash_05_round_3_hold_for_any_keys_area_and_line_offset(baseline, tmp_path, cid, case):
    """@claim C-DASH-02, C-DASH-05 (round 3, variant) — each C-DASH-02 case r to y and each C-DASH-05 case n to v
    with random value keys (the record's extra `nil` too), a random area id and 1-3 blank lines above the title
    gives the same verdict with every expected line moved by the shift, and the reference checker, reading the
    variant's own text and record, gives the very verdict the variant expects. The seed prints on failure;
    DASH_MATCH_TEST_SEED=<seed> replays it."""
    assert_baseline(baseline)
    rng = random.Random(f"{VARIANT_SEED}:{cid}.formula:{case['name']}")
    nil = "q" + "".join(rng.choice("abcdefghijklmnopqrstuvwxyz0123456789") for _ in range(rng.randint(3, 6)))
    v, info = variant_of(rename_keys(json.loads(json.dumps(case)), {"nil": nil}), rng)
    info["keys"]["nil"] = nil
    print(f"variant: DASH_MATCH_TEST_SEED={VARIANT_SEED} {info}")
    assert "ACME" not in json.dumps(v, ensure_ascii=False), "precondition: the variant renamed the area"
    assert not KEY_WORDS.search(v["spec_text"]), "precondition: the variant renamed every value key"
    assert not KEY_WORDS.search(json.dumps(v.get("pull_json", {}).get("values", {}))), v.get("pull_json")
    assert ref_run(case_text(v), record_values(v), mismatch_detail) == lane_expectation(v), v["name"]
    p, run = run_case(tmp_path, v)
    assert_case(p, run, v)
