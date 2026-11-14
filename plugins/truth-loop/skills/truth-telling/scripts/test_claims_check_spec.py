"""claims_check `--spec`: tests for docs/specs/claims-check-spec-claims.md (PIPELINE.md build step 3, the M1 checker).

This file tests every claim of that doc except the reader-parity claim, which needs both scripts and lives in
skills/pipeline/scripts/test_claims_check_spec_parity.py (the pipeline skill depends on truth-telling, never the
reverse). It reuses the `repo` fixture (G) and the helpers of test_claims_check.py by import, never by copy.

Evidence floor (claims 0.10). Every run is a separate `python3 -I` subprocess of the script (pin_run: timeout 120 s, one
run per case, no retry). Stdout parses as exactly one JSON object tied to the exit code, so a missing script or a crash
(exit 2 or a traceback, no JSON) reads red, never "refused as expected". `spec` and the four new findings are asserted
present before anything reads them (no defaulted read, T2). Every case compares the whole report: exit, ok, counts,
fixtures_checked, all twelve findings and the full `spec` object; then the consequences of 0.6 (R uncovered exactly when
covered_by[R] is empty; a claim with an edge is never in claims_without_covers; claims with an edge plus claims without
one = counts.claims) and the sorted orders 0.6 fixes. Refusals compare the whole stdout byte for byte.

Oracle (R17). Expected values come from the descriptors fixtures/known-bad/<claim id>.json, transcribed from the doc's
rows (Table 0.2 machine-copied from the doc's own code block, then confirmed against spec_check.py), from the doc's
frozen digests, and from the bytes each case wrote (its paths, its spec digest, the ids it placed). The fixture constants
below are guarded against the digests of 0.9 before any case runs. The real-docs claim reads the plugin's claims docs
with its own narrow oracle (house style only). Nothing expected is read back from the script under test.

Variants (0.10, T12). Every case built on P, B, U, K, W, N or T runs a second time with the spec renamed to 3-8 random
lower-case letters plus `-spec.md`, the requirement area `V` turned into 2-5 random capitals, and 1-3 `filler <k>` lines
after line 1 of each claims file (skipped by the line-ending and byte rows 05av-05ay). The seed comes from
CLAIMS_CHECK_TEST_SEED (random when unset) and each variant prints it with the values drawn.

Red today by design: every test in this file. The reference build has no --spec flag (argparse: exit 2, empty stdout),
and each test of kept behaviour pairs its kept half with a --spec run of the same root, as 0.10 requires.
"""
import ast
import base64
import copy
import functools
import glob
import hashlib
import io
import json
import os
import random
import re
import shutil
import stat
import string
import subprocess
import sys
import tempfile

import pytest

from test_claims_check import (  # noqa: F401  (`repo` registers the G fixture of claims-check-claims.md 0.6 in this module)
    CANON, HEX64, MAP_HEADER, MAP_KEYS, NEW_FINDINGS, PIN, PIN_COUNT_KEYS, PIN_FIXTURES, PIN_SEED, PIN_SPECS, PIN_TIMEOUT,
    PIN_TOP_KEYS, PIN_UPPER, PLUGIN, S_CLAIMS, S_CLAIMS_SHA, S_FILES, SCRIPT, WELL, pin_assert_is_G, pin_run, pin_write, repo,
)

# ---- the doc's fixtures (0.9), byte for byte; guarded against the doc's digests before any case runs ---------------
P_SPEC = (
    "# x spec\n"
    "## R-V-01 · no email leaves the gate\n"
    "Element: E-V-01.\n"
    "Pass/fail: the outbox holds 0 messages after a run.\n"
    "## R-V-02 · every vault read logs\n"
    "Element: E-V-02.\n"
    "Pass/fail: one log row per vault read.\n"
    "## Non-goals\n"
    "- the dashboard\n"
    "## Open questions\n"
    "- Q1: how long to keep logs? default: 30 days\n"
)
B_SPEC = (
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
)
P_CLAIMS_T = (  # {PIN} = the page's digest, {SPEC_PIN} = the spec's digest, filled at run time (section 6)
    "# claims\n"
    "> source: page.html sha256:{PIN}\n"
    "> source: x-spec.md sha256:{SPEC_PIN}\n"
    "\n"
    "#### C-V-01 · no email leaves the gate\n"
    "Covers: R-V-01\n"
    "\n"
    "body\n"
    "\n"
    "**C-V-02** every vault read logs\n"
    "Covers: R-V-02 (the read log)\n"
    "\n"
    "see C-V-01 again (a mention, not a definition)\n"
)
B_CLAIMS_T = (
    "# claims\n"
    "> source: page.html sha256:{PIN}\n"
    "\n"
    "#### C-V-01 · no email leaves the gate\n"
    "Covers: R-V-01, R-V-09 (not in the spec), R-V-1\n"
    "\n"
    "**C-V-02** every vault read logs\n"
    "Covers: the read log, no id yet\n"
    "\n"
    "#### C-V-03 · nobody wrote my Covers line\n"
    "body\n"
)
B_EXTRA = {
    "tests/test_extra.py": 'def test_c_v_03():\n    """@claim C-V-03"""\n    assert True\n',
    "fixtures/known-bad/C-V-03.json": "{}",
}
Y_CLAIMS = "Covers: R-V-01\n#### C-V-04 · from the second file\nCovers: R-V-01\n"
T_EXTRA = {
    "tests/test_four.py": 'def test_c_v_04():\n    """@claim C-V-04"""\n    assert True\n',
    "fixtures/known-bad/C-V-04.json": "{}",
}
M_SPEC = "".join(f"## R-M-{k:02d} · m\n" for k in range(1, 13))
M_PIN = hashlib.sha256(M_SPEC.encode()).hexdigest()
M_CLAIMS = ("> source: m-spec.md sha256:" + M_PIN + "\n\n" + "".join(
    f"#### C-M-{k:02d} · m\nCovers: R-M-{(k * 5) % 12 + 1:02d}, R-M-{(k * 7) % 12 + 1:02d}, R-Z-{k:02d}\n\n" for k in range(1, 13)))
M_TEST = 'def test_m():\n    """' + " ".join(f"@claim C-M-{k:02d}" for k in range(1, 13)) + '"""\n    assert True\n'
Z_CLAIMS = "#### C-V-01 · z\nCovers: R-ACME-01\n"
SPEC_PIN_P = "c42b10cad9bdb4bb30658d1c6708611ef31c290b2fa1798f69f7643e51aa95b9"  # sha256 of P_SPEC (0.9)


def cks_lines(text, changes):
    """text with line n (1-based, split at newline) replaced by a list of lines; [] deletes it."""
    lines = text.split("\n")
    for n in sorted(changes, reverse=True):
        lines[n - 1:n] = changes[n]
    return "\n".join(lines)


K_CLAIMS_T = cks_lines(P_CLAIMS_T, {6: ["Covers: R-V-01, R-V-09"]})
W_CLAIMS_T = cks_lines(P_CLAIMS_T, {6: ["Covers: R-V-01, R-V-02"], 11: ["Covers: the read log"]})
N_CLAIMS_T = cks_lines(P_CLAIMS_T, {3: []})
CKS_FROZEN = {  # 0.9 and 11c/11d: the doc's digests of its own fixture texts
    "P_SPEC": SPEC_PIN_P,
    "B_SPEC": "c83941dbdb376e97dbc5e47da0c1fb7c5816197f3d77eaa318cc43d29dc60f56",
    "M_SPEC": "fb057efc67ac94d3e02e1f8050106ac438a39e2238049ba27c2a425cf3e9e9d3",
    "P_CLAIMS": "f50ab4e9dcf754ecaa56f43fc3721040e0031e7098e800a2d3c2089fd793ec8e",
    "B_CLAIMS": "1a7dca2bcd79152e864c2d6be75a4784a0cb624c87c056f4e183c81ae197a586",
    "Y_CLAIMS": "00cb03db05dc3c7994c0e9a12b44fe27d818103030b5dafd4a3f2258c62d86d8",
    "M_CLAIMS": "b0fbaceadeb5b3d89f6f4227430b57b25bb41e17e2620e5d56ba083470e0d516",
    "U_CLAIMS": "46929be2c323fe48f9bb6099ac15a48c24695ae4721e30269dcfdf4a9ffac3dc",
    "K_CLAIMS": "70cf12b1601f059ac254bb1aaa698badb4ad7415f6b0a66243cae67507790447",
    "W_CLAIMS": "cb509273eee3dfc5a4a50ed014da41e0211ae5cb0aed6fb53f235a22051898ab",
    "N_CLAIMS": "76188db200f6a0fdf59624906f8013210ae02bbd41c24f46da6bdc6efafe7cb8",
}
CKS_BASES = {  # base: (spec text, [(claims path, claims text)], extra files on top of G)
    "P": (P_SPEC, [("docs/x-claims.md", P_CLAIMS_T)], {}),
    "U": (B_SPEC, [("docs/x-claims.md", P_CLAIMS_T)], {}),
    "K": (P_SPEC, [("docs/x-claims.md", K_CLAIMS_T)], {}),
    "W": (P_SPEC, [("docs/x-claims.md", W_CLAIMS_T)], {}),
    "N": (P_SPEC, [("docs/x-claims.md", N_CLAIMS_T)], {}),
    "B": (B_SPEC, [("docs/x-claims.md", B_CLAIMS_T)], B_EXTRA),
    "T": (P_SPEC, [("docs/x-claims.md", P_CLAIMS_T), ("docs/y-claims.md", Y_CLAIMS)], T_EXTRA),
}
CKS_VARIANT_BASES = set(CKS_BASES)
CKS_TAKEN_NAMES = {"x", "y", "m", "z", "copy", "gone", "link", "hard", "other"}  # 0.10 (1): drawn again
CKS_TAKEN_AREAS = {"V", "OTHER", "ACME", "BASE", "DECOY", "M", "Z"}  # 0.10 (2): drawn again

# ---- the report contract (0.6, 0.8) ----------------------------------------------------------------------------------
CKS_NEW = ("uncovered_requirements", "unknown_covers", "claims_without_covers", "unpinned_spec")
CKS_FINDINGS = tuple(NEW_FINDINGS) + CKS_NEW  # today's eight, then the four of 0.6
CKS_TOP = set(PIN_TOP_KEYS) | {"spec"}
CKS_SPEC_KEYS = {"path", "sha256", "requirement_ids", "covered_by"}
CKS_MAP_KEYS = set(MAP_KEYS) | {"spec"}
CKS_ENTRY_KEYS = {"title", "tests", "known_bad", "covers"}
CKS_REASONS = {"no_covers_line", "no_spec_id"}

CKS_ROWS = {  # each descriptor's rows; a row its descriptor lacks, or one listed nowhere here, reads red (section 6)
    "C-CKS-01": ["G", "S", "P", "B", "d_missing_claims", "d_no_claims", "e_old_tests"],
    "C-CKS-02": ("a b c d e f g h i j k l m n o p q r s t u v w x y z aa ab ba bb bc bd be bf bg bh").split(),
    "C-CKS-04": (["a_twice_same", "a_twice_two", "a_no_value", "a_eq_twice", "b1", "b2", "b3"]
                 + ["c_" + r for r in "nope adir afifo devnull dangling afile empty loop locked".split()]
                 + ["c_" + r for r in "ba bb bc bd be bf bg bh".split()] + ["d_claims_first", "d_spec_after_claims"]),
    "C-CKS-05": (["05" + r for r in "a b c d e f g h i j k l m n o p q r r2 s t u v w x y z".split()]
                 + ["05a" + r for r in "a b c d e f g h i j k l m n".split()]
                 + ["05ap", "05aq", "05ar", "05as", "05ax", "05ay", "05av", "05aw", "05at", "05au"]
                 + ["05ah2"]  # added by the tests author: the title-id mutant survived 05ah (the rule at the end of doc section 3); doc row 05ah2 added by the review
                 # added by the review (doc section 3.1): each row below turns a mutant red that every row above let pass
                 + ["05al2", "05g2", "05az", "05ba", "05bb", "05bc", "05bd", "05be", "05bf", "05bg", "05bh", "05bi", "05bj"]),
    "C-CKS-06": ["B", "U", "MANY", "06c", "06d", "06e", "06f", "z_k", "z_b"],
    "C-CKS-07": ["07b", "07c", "07d", "07e", "07f", "07g", "07h", "07i", "07j", "07k", "07l", "07n", "07o", "07r", "07s", "07t"],
    "C-CKS-08": ["08b", "08c", "08d", "08e", "08f", "W"],
    "C-CKS-09": ["09b", "09c", "09d", "09e", "09f", "09g", "09h", "09i", "09j", "09k", "09l", "09m", "09n", "09o", "09p",
                 "09v", "09q", "09q_pinned", "09r"],
    "C-CKS-10": ["a_U_nofix", "a_K_nofix", "a_W_nofix", "a_N_nofix", "b_P_nofix", "d_U_map", "d_P_map"],
    "C-CKS-11": ["11c", "11d", "e_link"],
    "C-CKS-12": ["a", "b1", "b2", "b3", "b4", "b5"],
    "C-CKS-13": ["a_G", "a_P", "a_B", "b_static", "c_paths", "d_audit"],
    "C-CKS-14": ["b_MANY", "c_corrupt_map", "c_stale_map", "d_T_orders"],
}
CKS_ALSO = {  # rows a claim names that another claim's descriptor holds (one source per expected report)
    "C-CKS-06": [("C-CKS-05", "05a"), ("C-CKS-05", "05ah2")],
    "C-CKS-07": [("C-CKS-06", "B"), ("C-CKS-06", "MANY"), ("C-CKS-05", "05am"), ("C-CKS-05", "05an"), ("C-CKS-06", "06e"),
                 ("C-CKS-06", "06f"), ("C-CKS-09", "09q"), ("C-CKS-05", "05a"), ("C-CKS-05", "05f")],
    "C-CKS-08": ([("C-CKS-06", "B")] + [("C-CKS-05", "05" + r) for r in "i j k l m n o p q r r2 s t".split()]
                 + [("C-CKS-05", "05ai"), ("C-CKS-07", "07k"), ("C-CKS-07", "07l"), ("C-CKS-05", "05at"), ("C-CKS-06", "06e"),
                    ("C-CKS-06", "06f"), ("C-CKS-05", "05a")]),
    "C-CKS-09": [("C-CKS-06", "B"), ("C-CKS-05", "05a")],
    "C-CKS-10": ([("C-CKS-06", "U"), ("C-CKS-07", "07b"), ("C-CKS-08", "W"), ("C-CKS-09", "09b"), ("C-CKS-05", "05a"),
                  ("C-CKS-06", "06d")]),
    "C-CKS-11": [("C-CKS-05", "05a"), ("C-CKS-06", "U"), ("C-CKS-06", "MANY"), ("C-CKS-09", "09k"), ("C-CKS-09", "09r")],
}
CKS10_ONE_NEW = {("C-CKS-06", "U"), ("C-CKS-07", "07b"), ("C-CKS-08", "W"), ("C-CKS-09", "09b"), ("C-CKS-10", "a_U_nofix"),
                 ("C-CKS-10", "a_K_nofix"), ("C-CKS-10", "a_W_nofix"), ("C-CKS-10", "a_N_nofix")}
CKS10_GREEN = {("C-CKS-05", "05a"), ("C-CKS-10", "b_P_nofix")}


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _mk(factory):
    return lambda n: str(factory.mktemp(n))


# ---- descriptors -------------------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def _cks_descriptor_text(cid):
    with open(os.path.join(PIN_FIXTURES, cid + ".json"), encoding="utf-8") as f:
        return f.read()


def cks_descriptor(cid):
    d = json.loads(_cks_descriptor_text(cid))
    assert d.get("claim") == cid, f"the descriptor for {cid} names {d.get('claim')!r}"
    return d


CKS_VARIANT_CLAIMS = {f"C-CKS-{n:02d}" for n in range(5, 12)}  # the claims whose rows ride the generic variant run (0.10)


def cks_case(cid, row):
    """The descriptor's case for one doc row; a lost, doubled or unlisted row, an empty `why`, or (C-CKS-05 to C-CKS-11)
    a row on a variant base that lacks `variants: true` reads red (R10). Without the last check a dropped flag would drop
    the variant run silently: `cks_params` falls back to the base run, so every other test stays green."""
    cases = cks_descriptor(cid)["cases"]
    rows = [str(c.get("row")) for c in cases]
    assert sorted(rows) == sorted(CKS_ROWS[cid]), (
        f"{cid}: the descriptor's rows differ from CKS_ROWS (an unlisted row never runs): {sorted(set(rows) ^ set(CKS_ROWS[cid]))}")
    hits = [c for c in cases if c.get("row") == row]
    assert len(hits) == 1, f"{cid}: row {row!r} appears {len(hits)} times in its descriptor"
    assert str(hits[0].get("why", "")).strip(), f"{cid} row {row}: the case gives no why"
    if cid in CKS_VARIANT_CLAIMS and hits[0].get("base", "P") in CKS_VARIANT_BASES:
        assert hits[0].get("variants") is True, (
            f"{cid} row {row}: a row on base {hits[0].get('base', 'P')} must say `variants: true` (0.10), else its variant run is dropped")
    return hits[0]


def cks_variant_ok(case):
    return bool(case.get("variants")) and case.get("base", "P") in CKS_VARIANT_BASES


def cks_params(cid, rows=None, also=None):
    """(cid, row, variant) for each row of cid and each row it shares; a broken descriptor still collects the base run."""
    pairs = [(cid, r) for r in (CKS_ROWS[cid] if rows is None else rows)] + list(CKS_ALSO.get(cid, []) if also is None else also)
    out = []
    for c, row in pairs:
        try:
            variant = cks_variant_ok(cks_case(c, row))
        except Exception:
            variant = False
        out.append(pytest.param(c, row, False, id=f"{c}-{row}"))
        if variant:
            out.append(pytest.param(c, row, True, id=f"{c}-{row}-variant"))
    return out


# ---- fixture constants guard ----------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def cks_guard_constants():
    """Precondition guard: the texts above are the doc's, byte for byte (a typo reads as a fixture error)."""
    def filled(t, spec_pin=SPEC_PIN_P):
        return t.replace("{PIN}", PIN).replace("{SPEC_PIN}", spec_pin)
    b_spec = sha_bytes(B_SPEC.encode())
    got = {"P_SPEC": sha_bytes(P_SPEC.encode()), "B_SPEC": b_spec, "M_SPEC": sha_bytes(M_SPEC.encode()),
           "P_CLAIMS": sha_bytes(filled(P_CLAIMS_T).encode()), "B_CLAIMS": sha_bytes(filled(B_CLAIMS_T).encode()),
           "Y_CLAIMS": sha_bytes(Y_CLAIMS.encode()), "M_CLAIMS": sha_bytes(M_CLAIMS.encode()),
           "U_CLAIMS": sha_bytes(filled(P_CLAIMS_T, b_spec).encode()), "K_CLAIMS": sha_bytes(filled(K_CLAIMS_T).encode()),
           "W_CLAIMS": sha_bytes(filled(W_CLAIMS_T).encode()), "N_CLAIMS": sha_bytes(filled(N_CLAIMS_T).encode())}
    bad = {k: (got[k], v) for k, v in CKS_FROZEN.items() if got[k] != v}
    assert not bad, f"fixture error: the fixture texts differ from claims 0.9: {bad}"
    return True


# ---- variants (0.10) ------------------------------------------------------------------------------------------------
def cks_variant(cid, row):
    """0.10 (1)-(3): the spec renamed, the area changed, 1-3 filler lines; seeded from CLAIMS_CHECK_TEST_SEED, printed."""
    rng = random.Random(f"{PIN_SEED}/{cid}/{row}/spec")
    stem = "x"
    while stem in CKS_TAKEN_NAMES:
        stem = "".join(rng.choice(string.ascii_lowercase) for _ in range(rng.randint(3, 8)))
    area = "V"
    while area in CKS_TAKEN_AREAS:
        area = "".join(rng.choice(string.ascii_uppercase) for _ in range(rng.randint(2, 5)))
    shift = rng.randint(1, 3)
    print(f"variant {cid} row {row}: CLAIMS_CHECK_TEST_SEED={PIN_SEED} spec={stem}-spec.md area={area} fillers={shift}")
    return {"stem": stem, "area": area, "shift": shift}


def cks_tx(var):
    if not var:
        return lambda s: s
    return lambda s: s.replace("x-spec.md", var["stem"] + "-spec.md").replace("R-V-", "R-" + var["area"] + "-")


def cks_map_strings(obj, f):
    """f applied to every string of a JSON value, dict keys included."""
    if isinstance(obj, str):
        return f(obj)
    if isinstance(obj, list):
        return [cks_map_strings(x, f) for x in obj]
    if isinstance(obj, dict):
        return {f(k): cks_map_strings(v, f) for k, v in obj.items()}
    return obj


CKS_PLACEHOLDER = re.compile(r"\{(SPEC_PIN_UPPER|SPEC_PIN|SPEC_SHA|PIN|ROOT)(?:\[(-?\d*):(-?\d*)\])?\}")


def cks_fill(text, values):
    """Fill {PIN}, {SPEC_PIN}, {SPEC_PIN_UPPER}, {SPEC_SHA}, {ROOT} and their [a:b] slices (section 6)."""
    def one(m):
        v = values.get(m.group(1))
        assert v is not None, f"fixture error: no value for {{{m.group(1)}}} in {text!r}"
        if m.group(2) is None:
            return v
        return v[int(m.group(2)) if m.group(2) else None:int(m.group(3)) if m.group(3) else None]
    out = CKS_PLACEHOLDER.sub(one, text)
    assert not CKS_PLACEHOLDER.search(out), f"fixture error: unfilled placeholder in {out!r}"
    return out


def cks_fillers(text, shift):
    lines = text.split("\n")
    lines[1:1] = [f"filler {k}" for k in range(1, shift + 1)]
    return "\n".join(lines)


def cks_sorted_lists(want, label):
    """The descriptor's lists are in the doc's order already, so re-sorting after a variant hides nothing."""
    f, s = want["findings"], want["spec"]
    assert f["uncovered_requirements"] == sorted(f["uncovered_requirements"]), f"fixture error: {label} uncovered order"
    for v in list(f["unknown_covers"].values()) + list(s["covered_by"].values()):
        assert v == sorted(v), f"fixture error: {label} claim list order {v}"


def cks_resort(want):
    f, s = want["findings"], want["spec"]
    f["uncovered_requirements"] = sorted(f["uncovered_requirements"])
    f["unknown_covers"] = {k: sorted(v) for k, v in sorted(f["unknown_covers"].items())}
    f["claims_without_covers"] = dict(sorted(f["claims_without_covers"].items()))
    s["covered_by"] = {k: sorted(v) for k, v in s["covered_by"].items()}


def cks_empty12():
    return {k: ({} if k in ("unknown_ids", "malformed_ids", "unknown_covers", "claims_without_covers") else []) for k in CKS_FINDINGS}


def cks_z_expect(q, data):
    """C-CKS-02's whole report for a list row of Table 0.2 on fixture Z (the doc's derivation from Q, verbatim)."""
    f = cks_empty12()
    f["orphan_claims"] = ["C-V-01"]
    f["uncovered_requirements"] = sorted(r for r in q if r != "R-ACME-01")
    f["unknown_covers"] = {} if "R-ACME-01" in q else {"R-ACME-01": ["C-V-01"]}
    f["claims_without_covers"] = {} if "R-ACME-01" in q else {"C-V-01": "no_spec_id"}
    f["unpinned_spec"] = ["docs/z-claims.md"]
    return {"exit": 1, "ok": False,
            "counts": {"claims": 1, "test_files": 0, "claims_with_tests": 0, "known_bad": 0, "source_pins": 0, "table_row_definitions": 0},
            "fixtures_checked": False, "findings": f,
            "spec": {"path": "docs/x-spec.md", "sha256": sha_bytes(data), "requirement_ids": list(q),
                     "covered_by": {r: (["C-V-01"] if r == "R-ACME-01" else []) for r in q}}}


def cks_refusal_line(error):
    """0.8: a refused spec prints exactly this one line (three keys, the form of today's claims refusal)."""
    return ('{"ok": false, "error": ' + json.dumps(error) + ', "exit": 2}\n').encode()


def cks_well_pins(text):
    """Oracle guard: well-formed pins in a claims text as claims-check-claims.md 0.1-0.3 read them (round 2)."""
    seen = text.encode("utf-8", "surrogateescape").decode("utf-8", "replace")
    if seen.startswith("﻿"):
        seen = seen[1:]
    n = 0
    for line in io.StringIO(seen, newline=None):
        m = WELL.match(line)
        if m and HEX64.fullmatch(m.group(2)):
            n += 1
    return n


# ---- one case: build, run, read --------------------------------------------------------------------------------------
def cks_make(full, val, values, tx):
    """Create one planted object: text, None (delete), dir, symlink, hardlink, copy, fifo, or a mode-000 file."""
    os.makedirs(os.path.dirname(full), exist_ok=True)
    if val is None or isinstance(val, dict):
        if os.path.isdir(full) and not os.path.islink(full):
            shutil.rmtree(full)
        elif os.path.lexists(full):
            os.remove(full)
    if val is None:
        return None
    if isinstance(val, str):
        pin_write(full, cks_fill(tx(val), values))
        return None
    if val.get("dir"):
        os.makedirs(full)
    elif "symlink" in val:
        os.symlink(tx(val["symlink"]), full)
    elif "hardlink" in val:
        os.link(os.path.join(values["ROOT"], tx(val["hardlink"])), full)
    elif "copy" in val:
        shutil.copyfile(os.path.join(values["ROOT"], tx(val["copy"])), full)
    elif val.get("fifo"):
        os.mkfifo(full)
    elif val.get("mode") == "000":
        pin_write(full, val.get("text", ""))
        os.chmod(full, 0)
        assert stat.S_IMODE(os.stat(full).st_mode) == 0, f"fixture error: mode 000 did not take hold on {full}"
        return full
    else:
        raise AssertionError(f"fixture error: unknown object {val!r}")
    return None


def cks_build(cid, case, var, repo_root, mk, map_out=None):
    """Write one case's fixture root (on top of G for the G-based fixtures); return its argv, cwd and expected values."""
    cks_guard_constants()
    base = case.get("base", "P")
    tx = cks_tx(var)
    label = f"{cid} row {case['row']} ({case.get('name', '')})" + (f" variant {var} seed={PIN_SEED}" if var else "")
    if base in ("MANY", "Z"):
        root = mk("root")
    else:
        root = str(repo_root)
        pin_assert_is_G(root)
    assert not re.search(r"\s", root), "fixture error: the temp root holds a blank, so a pin path to it is no single token"
    values = {"PIN": PIN, "PIN_UPPER": PIN_UPPER, "ROOT": root}
    data = None

    def put(rel, raw):
        full = os.path.join(root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as f:
            f.write(raw)

    if base == "MANY":
        assert sha_bytes(M_CLAIMS.encode()) == CKS_FROZEN["M_CLAIMS"]
        put("docs/m-spec.md", M_SPEC.encode())
        put("docs/m-claims.md", M_CLAIMS.encode())
        put("tests/test_m.py", M_TEST.encode())
        values["SPEC_PIN"] = M_PIN
        claims = [("docs/m-claims.md", None)]
        default_spec = "{ROOT}/docs/m-spec.md"
    elif base == "Z":
        data = base64.b64decode(case["spec_b64"])
        put("docs/x-spec.md", data)
        put("docs/z-claims.md", Z_CLAIMS.encode())
        os.makedirs(os.path.join(root, "tests"))
        values["SPEC_PIN"] = sha_bytes(data)
        claims = [("docs/z-claims.md", None)]
        default_spec = "{ROOT}/docs/x-spec.md"
    else:
        spec_text, claims_default, extra = CKS_BASES[base]
        for rel, text in extra.items():
            put(tx(rel), tx(text).encode())
        override = case.get("files", {}).get("docs/x-spec.md")
        if "spec_b64" in case:  # an empty string = an empty spec file (row bd), never "use the base spec"
            data = base64.b64decode(case["spec_b64"])
        elif isinstance(override, str):
            data = tx(override).encode("utf-8")
        else:
            data = tx(spec_text).encode("utf-8")
        put(tx("docs/x-spec.md"), data)
        values["SPEC_PIN"] = sha_bytes(data)  # 0.9: line 3's hash = the spec as written (before 09h's extra line)
        if case.get("spec_append"):
            with open(os.path.join(root, tx("docs/x-spec.md")), "ab") as f:
                f.write(tx(case["spec_append"]).encode("utf-8"))
        claims = [(c["path"], c["text"]) for c in case["claims"]] if "claims" in case else claims_default
        default_spec = "{ROOT}/docs/x-spec.md"
    values["SPEC_PIN_UPPER"] = values["SPEC_PIN"].upper()
    restore = []
    for rel, val in case.get("files", {}).items():
        if rel == "docs/x-spec.md" and isinstance(val, str):
            continue  # the spec override, written above
        locked = cks_make(os.path.join(root, tx(rel)), val, values, tx)
        if locked:
            restore.append(locked)
    written = []
    for rel, text in claims:
        full = os.path.join(root, rel)
        if text is not None:
            text = cks_fill(tx(text), values)
            if var and case.get("fillers", True):
                text = cks_fillers(text, var["shift"])
            pin_write(full, text)
        else:
            with open(full, encoding="utf-8") as f:
                text = f.read()
        written.append({"rel": rel, "full": full, "text": text})
    opt_cwd = case.get("cwd")
    if opt_cwd in (None, "elsewhere"):
        cwd = mk("cwd")
    elif opt_cwd == "root":
        cwd = root
    else:
        cwd = os.path.join(root, opt_cwd)
    for rel, val in case.get("files_cwd", {}).items():
        locked = cks_make(os.path.join(cwd, rel), val, values, tx)
        if locked:
            restore.append(locked)
    root_arg = os.path.join(root, case["root_arg"]) if case.get("root_arg") else root
    argv = ["--root", root_arg]
    if not case.get("no_claims_arg"):
        if case.get("missing_claims"):
            missing = os.path.join(root, case["missing_claims"])
            assert not os.path.lexists(missing), f"fixture error: {missing} exists"
            argv += ["--claims", missing]
        else:
            for w in written:
                argv += ["--claims", w["full"]]
    argv += ["--tests", os.path.join(root, "tests")]
    if base in ("MANY", "Z"):
        argv += ["--no-fixtures"]
    elif case.get("fixtures_arg", True):
        argv += ["--fixtures", os.path.join(root, "fixtures", "known-bad")]
    argv += [cks_fill(tx(a), values) for a in case.get("argv_extra", [])]
    argv_head = list(argv)
    spec_vals, spec_part = cks_spec_part(case.get("spec_args", [default_spec]), case.get("spec_eq"), values, tx)
    argv += spec_part
    if map_out:
        argv += ["--map-out", map_out]
    argv += case.get("argv_tail", [])
    # {SPEC_SHA}: the bytes the first --spec value names from the cwd; with no value, the case's default spec
    target = os.path.join(cwd, spec_vals[0]) if spec_vals and spec_vals[0] else cks_fill(tx(default_spec), values)
    if os.path.isfile(target) and os.access(target, os.R_OK):
        with open(target, "rb") as f:
            values["SPEC_SHA"] = sha_bytes(f.read())
    want = cks_expect(case, var, values, label, written)
    return {"label": label, "argv": argv, "argv_head": argv_head, "cwd": cwd, "root": root, "written": written,
            "map_out": map_out, "want": want, "values": values, "spec_vals": spec_vals, "restore": restore, "case": case,
            "var": var, "tx": tx}


def cks_spec_part(spec_args, spec_eq, values, tx):
    """The --spec values as given (filled after the variant transform) and their argv part, `--spec V` or `--spec=V`."""
    vals = [cks_fill(tx(v), values) for v in spec_args]
    return vals, ([("--spec=" + v) for v in vals] if spec_eq else [x for v in vals for x in ("--spec", v)])


def cks_expect(case, var, values, label, written=None):
    """The whole expected report of a case (None for a refusal): the descriptor's, transformed and filled (0.10)."""
    exp = case.get("expect")
    if "expect_ids" in case:
        return cks_z_expect(case["expect_ids"], base64.b64decode(case["spec_b64"]))
    if not (isinstance(exp, dict) and "spec" in exp):
        return None
    if not var:
        cks_sorted_lists(exp, label)
    want = cks_map_strings(cks_map_strings(copy.deepcopy(exp), cks_tx(var)), lambda s: cks_fill(s, values))
    if var and case.get("fillers", True):
        for e in want["findings"]["malformed_pins"]:
            if e["line"] > 1:
                e["line"] += var["shift"]
    if var:
        cks_resort(want)
    assert want["ok"] is (want["exit"] == 0), f"fixture error: {label} ok/exit"
    if written is not None:
        pins = sum(cks_well_pins(w["text"]) for w in written)
        assert pins == want["counts"]["source_pins"], f"fixture error (oracle guard) in {label}: the text holds {pins} well-formed pins"
    return want


def cks_report(p, label):
    """Stdout parsed as ONE JSON object tied to the exit code, with the key sets of 0.8; `spec` and the four new
    findings asserted present before anything reads them (T2)."""
    out = p.stdout.decode("utf-8", "replace")
    assert out.strip(), f"{label}: empty stdout, exit {p.returncode}, stderr {p.stderr.decode('utf-8', 'replace')[-400:]!r}"
    rep = json.loads(out)  # a banner line or a second object raises here
    assert isinstance(rep, dict), f"{label}: stdout is no JSON object"
    assert p.returncode in (0, 1), f"{label}: exit {p.returncode}: {out[:600]}"
    assert type(rep.get("exit")) is int and rep["exit"] == p.returncode, f"{label}: report exit {rep.get('exit')!r}, process {p.returncode}"
    assert rep.get("ok") is (p.returncode == 0), f"{label}: report ok {rep.get('ok')!r}, process exit {p.returncode}"
    assert "spec" in rep, f"{label}: the report holds no `spec` key"
    assert isinstance(rep.get("findings"), dict), f"{label}: findings {rep.get('findings')!r}"
    for k in CKS_NEW:
        assert k in rep["findings"], f"{label}: findings holds no `{k}` key"
    assert set(rep) == CKS_TOP, f"{label}: top-level keys {sorted(rep)}"
    assert set(rep["findings"]) == set(CKS_FINDINGS), f"{label}: findings keys {sorted(rep['findings'])}"
    assert set(rep["counts"]) == set(PIN_COUNT_KEYS) and all(type(v) is int for v in rep["counts"].values()), f"{label}: counts {rep['counts']}"
    assert isinstance(rep["spec"], dict) and set(rep["spec"]) == CKS_SPEC_KEYS, f"{label}: spec keys {sorted(rep['spec'])}"
    assert rep["ok"] is not any(rep["findings"].values()), f"{label}: ok {rep['ok']} disagrees with the twelve findings"
    return rep


def cks_consequences(rep, label):
    """0.6, consequences a test can check without the rules, on every case; plus the types of C-CKS-11 (a)."""
    f, s = rep["findings"], rep["spec"]
    q, cov = s["requirement_ids"], s["covered_by"]
    assert isinstance(q, list) and all(type(r) is str for r in q) and len(set(q)) == len(q), f"{label}: requirement_ids {q!r}"
    assert type(s["path"]) is str and type(s["sha256"]) is str and HEX64.fullmatch(s["sha256"]), f"{label}: spec {s!r}"
    assert isinstance(cov, dict) and set(cov) == set(q), f"{label}: covered_by keys {sorted(cov)} vs requirement_ids {q}"
    for r, cs in cov.items():
        assert isinstance(cs, list) and all(type(c) is str for c in cs) and cs == sorted(set(cs)), f"{label}: covered_by[{r}] {cs!r}"
    unc = f["uncovered_requirements"]
    assert isinstance(unc, list) and unc == sorted(r for r in q if not cov[r]), f"{label}: uncovered {unc} vs covered_by {cov}"
    with_edge = {c for cs in cov.values() for c in cs}
    cwc = f["claims_without_covers"]
    assert isinstance(cwc, dict) and set(cwc.values()) <= CKS_REASONS, f"{label}: claims_without_covers {cwc!r}"
    assert list(cwc) == sorted(cwc), f"{label}: claims_without_covers keys out of order {list(cwc)}"
    assert not (with_edge & set(cwc)), f"{label}: a claim with an edge is listed without covers: {sorted(with_edge & set(cwc))}"
    assert len(with_edge) + len(cwc) == rep["counts"]["claims"], f"{label}: {len(with_edge)} claims with an edge + {len(cwc)} without != {rep['counts']['claims']}"
    unk = f["unknown_covers"]
    assert isinstance(unk, dict) and list(unk) == sorted(unk), f"{label}: unknown_covers keys out of order {list(unk)}"
    for t, cs in unk.items():
        assert type(t) is str and isinstance(cs, list) and cs == sorted(set(cs)) and cs, f"{label}: unknown_covers[{t}] {cs!r}"
        assert set(cs) <= with_edge | set(cwc), f"{label}: unknown_covers names a claim outside C: {cs}"
    assert set(unk).isdisjoint(q), f"{label}: a requirement of the spec is listed as unknown: {sorted(set(unk) & set(q))}"
    assert isinstance(f["unpinned_spec"], list) and all(type(x) is str for x in f["unpinned_spec"]), f"{label}: unpinned_spec"


def cks_diff(got, want):
    out = {}
    for k in sorted(set(got) | set(want)):
        if got.get(k) != want.get(k):
            out[k] = {"got": got.get(k), "want": want.get(k)}
    return out


def cks_check(rep, run):
    """Whole-report comparison (0.10): exit, ok, counts, fixtures_checked, all twelve findings, the full spec object."""
    want = run["want"]
    got = {k: rep[k] for k in ("exit", "ok", "counts", "fixtures_checked", "findings", "spec")}
    if got != want:
        d = cks_diff(got, want)
        if "findings" in d:
            d["findings"] = cks_diff(got["findings"], want["findings"])
        raise AssertionError(f"{run['label']}: the report differs from the case: {json.dumps(d, ensure_ascii=True)[:3000]}")
    assert type(rep["map_hash"]) is str and HEX64.fullmatch(rep["map_hash"]), f"{run['label']}: map_hash {rep['map_hash']!r}"
    cks_consequences(rep, run["label"])


def cks_load_map(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def cks_map_hash(m):
    """Today's recipe (claims-check-claims.md C-PIN-06 (c)), computed by the test over the whole map."""
    body = copy.deepcopy(m)
    del body["hash"]
    del body["report"]["map_hash"]
    return sha_bytes(json.dumps(body, sort_keys=True).encode())


def cks_check_map(rep, run):
    """C-CKS-11 (a), (c), (d), (e) on the --map-out file of one run."""
    label = run["label"]
    m = cks_load_map(run["map_out"])
    assert set(m) == CKS_MAP_KEYS, f"{label}: map keys {sorted(m)}"
    assert m["header"] == MAP_HEADER, f"{label}: map header {m['header']!r}"
    assert m["spec"] == rep["spec"], f"{label}: map.spec differs from report.spec"
    assert m["report"] == rep, f"{label}: the map's report differs from stdout's"
    root_abs = os.path.abspath(run["argv"][run["argv"].index("--root") + 1])
    want_sources = [os.path.relpath(a, root_abs) for i, a in enumerate(run["argv"]) if i and run["argv"][i - 1] == "--claims"]
    assert [x["path"] for x in m["sources"]] == want_sources, f"{label}: map sources {m['sources']}"
    cov = rep["spec"]["covered_by"]
    for c, e in m["claims"].items():
        assert isinstance(e, dict) and set(e) == CKS_ENTRY_KEYS, f"{label}: map claims[{c}] keys {sorted(e)}"
        assert isinstance(e["covers"], list) and e["covers"] == sorted(set(e["covers"])), f"{label}: claims[{c}].covers {e['covers']!r}"
        for r in e["covers"]:
            assert c in cov.get(r, []), f"{label}: claims[{c}].covers names {r}, covered_by[{r}] lacks {c}"
    for r, cs in cov.items():
        for c in cs:
            assert c in m["claims"] and r in m["claims"][c]["covers"], f"{label}: covered_by[{r}] holds {c}, its covers lack {r}"
    assert len(m["claims"]) == rep["counts"]["claims"], f"{label}: map claims {len(m['claims'])} vs counts {rep['counts']['claims']}"
    digest = cks_map_hash(m)
    assert m["hash"] == rep["map_hash"] == digest, f"{label}: hash {m['hash']} map_hash {rep['map_hash']} recipe {digest}"
    return m


def cks_run_case(cid, row, variant, repo, factory, map_out=False):
    case = cks_case(cid, row)
    if variant:
        assert cks_variant_ok(case), f"{cid} row {row} has no variant"
    var = cks_variant(cid, row) if variant else None
    mk = _mk(factory)
    mo = os.path.join(mk("map"), "claims-map.json") if (map_out or case.get("map_out")) else None
    run = cks_build(cid, case, var, repo, mk, mo)
    assert run["want"] is not None, f"fixture error: {run['label']} expects no report"
    p = pin_run(run["argv"], run["cwd"])
    rep = cks_report(p, run["label"])
    cks_check(rep, run)
    if mo:
        cks_check_map(rep, run)
    return rep, run, p


def cks_snapshot(top):
    """Every path under top with its type, size, mode, mtime_ns and sha256 (C-CKS-14 (a)); never opens a FIFO or a link."""
    out = {}
    st = os.lstat(top)
    out["."] = ("dir", st.st_mode, st.st_mtime_ns)
    for d, dirs, files in os.walk(top):
        for name in sorted(dirs) + sorted(files):
            full = os.path.join(d, name)
            st = os.lstat(full)
            mode = st.st_mode
            kind = ("link" if stat.S_ISLNK(mode) else "dir" if stat.S_ISDIR(mode) else "file" if stat.S_ISREG(mode)
                    else "fifo" if stat.S_ISFIFO(mode) else "other")
            digest = None
            if kind == "file":
                try:
                    with open(full, "rb") as f:
                        digest = sha_bytes(f.read())
                except OSError as exc:
                    digest = "unreadable:" + type(exc).__name__
            elif kind == "link":
                digest = "->" + os.readlink(full)
            out[os.path.relpath(full, top)] = (kind, st.st_size, mode, st.st_mtime_ns, digest)
    return out


def cks_restore(run):
    for full in run["restore"]:
        os.chmod(full, 0o644)


def cks_no_float(obj, label, key=None):
    """C-CKS-10 (c): no ratio, percentage or `covered` flag: no float, booleans only at ok and fixtures_checked."""
    assert type(obj) is not float, f"{label}: a float at {key!r}: {obj!r}"
    if type(obj) is bool:
        assert key in ("ok", "fixtures_checked"), f"{label}: a boolean flag at {key!r}"
    if isinstance(obj, str):
        assert "%" not in obj, f"{label}: a percentage at {key!r}: {obj!r}"
    if isinstance(obj, dict):
        for k, v in obj.items():
            cks_no_float(v, label, k)
    if isinstance(obj, list):
        for v in obj:
            cks_no_float(v, label, key)


# ---- the kept-form roots of C-CKS-01 and C-CKS-13 --------------------------------------------------------------------
def cks_kept_root(row, repo):
    """G, S, P or B (claims-check-claims.md 0.6 and 0.9) on the `repo` fixture, byte for byte, no variant."""
    cks_guard_constants()
    root = str(repo)
    pin_assert_is_G(root)
    fill = lambda t: t.replace("{PIN}", PIN).replace("{SPEC_PIN}", SPEC_PIN_P)  # noqa: E731
    if row == "S":
        assert hashlib.sha256(S_CLAIMS.encode()).hexdigest() == S_CLAIMS_SHA
        for rel, text in S_FILES.items():
            pin_write(os.path.join(root, rel), text)
        pin_write(os.path.join(root, "docs", "x-claims.md"), S_CLAIMS)
    elif row == "P":
        pin_write(os.path.join(root, "docs", "x-spec.md"), P_SPEC)
        pin_write(os.path.join(root, "docs", "x-claims.md"), fill(P_CLAIMS_T))
    elif row == "B":
        pin_write(os.path.join(root, "docs", "x-spec.md"), B_SPEC)
        pin_write(os.path.join(root, "docs", "x-claims.md"), fill(B_CLAIMS_T))
        for rel, text in B_EXTRA.items():
            pin_write(os.path.join(root, rel), text)
    else:
        assert row == "G", row
    return root


def cks_kept_argv(root):
    return ["--root", root, "--claims", os.path.join(root, "docs", "x-claims.md"), "--tests", os.path.join(root, "tests"),
            "--fixtures", os.path.join(root, "fixtures", "known-bad")]


def cks_kept_spec(row, root, mk):
    """The --spec value of a kept-form pair: P's and B's own spec; for G and S a copy of P_SPEC outside R, so R stays as is."""
    if row in ("P", "B"):
        return os.path.join(root, "docs", "x-spec.md")
    spec = os.path.join(mk("spec"), "x-spec.md")
    pin_write(spec, P_SPEC)
    return spec


def cks_old_part(rep):
    r = copy.deepcopy(rep)
    for k in ("ok", "exit", "map_hash"):
        del r[k]
    return r


def cks_kept_part(rep):
    r = copy.deepcopy(rep)
    for k in ("ok", "exit", "map_hash", "spec"):
        del r[k]
    for k in CKS_NEW:
        del r["findings"][k]
    return r


# =====================================================================================================================
# C-CKS-01 · Without --spec, every output byte stays as today
# =====================================================================================================================
@pytest.mark.parametrize("row", ["G", "S", "P", "B"])
def test_C_CKS_01_a_without_spec_every_byte_as_today(row, repo, tmp_path_factory):
    """@claim C-CKS-01 (a) · today's command form without the flag, run from outside R with --map-out outside R: exit,
    stdout sha256, map file sha256 and map_hash equal the reference build's digests frozen at t_fix (precondition guard
    first: map sources[0].sha256 = the fixture's claims digest). Paired, as 0.10 requires: the same root with --spec
    reads exit 0 or 1 with a spec key, and its old part (counts, fixtures_checked, the eight old findings) equals the
    no-flag report's (0.8: today's keys and values)."""
    case = cks_case("C-CKS-01", row)
    mk = _mk(tmp_path_factory)
    root = cks_kept_root(row, repo)
    mo = os.path.join(mk("map"), "map.json")
    cwd = mk("cwd")
    p = pin_run(cks_kept_argv(root) + ["--map-out", mo], cwd)
    with open(mo, "rb") as f:
        mapbytes = f.read()
    m = json.loads(mapbytes)
    assert m["sources"][0]["sha256"] == case["claims_sha256"], f"fixture error (precondition guard): {row}'s claims bytes differ from the doc"
    fz = case["frozen"]
    rep0 = json.loads(p.stdout)
    assert (p.returncode, sha_bytes(p.stdout), sha_bytes(mapbytes), rep0["map_hash"]) == (
        fz["exit"], fz["stdout_sha256"], fz["map_sha256"], fz["map_hash"]), f"{row}: without --spec the bytes moved"
    q = pin_run(cks_kept_argv(root) + ["--spec", cks_kept_spec(row, root, mk), "--map-out", os.path.join(mk("map"), "map.json")], cwd)
    rep1 = cks_report(q, f"C-CKS-01 (a) {row} with --spec")
    assert cks_kept_part(rep1) == cks_old_part(rep0), f"{row}: an old finding or count moved once --spec was given"


@pytest.mark.parametrize("row", ["G", "S", "P", "B"])
def test_C_CKS_01_b_key_sets_without_spec_as_today(row, repo, tmp_path_factory):
    """@claim C-CKS-01 (b) · without the flag: report top level exactly today's six keys, findings exactly today's eight,
    counts exactly today's six; map top level exactly today's seven, each claims[c] exactly {title, tests, known_bad}:
    no spec, no covers, no new finding key, not even an empty one. Paired with the same root run with --spec, whose
    report and map carry exactly the keys of 0.8."""
    cks_case("C-CKS-01", row)
    mk = _mk(tmp_path_factory)
    root = cks_kept_root(row, repo)
    mo = os.path.join(mk("map"), "map.json")
    p = pin_run(cks_kept_argv(root) + ["--map-out", mo], mk("cwd"))
    rep = json.loads(p.stdout)
    m = cks_load_map(mo)
    for where, r in (("stdout", rep), ("map report", m["report"])):
        assert set(r) == set(PIN_TOP_KEYS), (where, sorted(r))
        assert set(r["findings"]) == set(NEW_FINDINGS), (where, sorted(r["findings"]))
        assert set(r["counts"]) == set(PIN_COUNT_KEYS), (where, sorted(r["counts"]))
    assert set(m) == set(MAP_KEYS), sorted(m)
    assert all(set(e) == {"title", "tests", "known_bad"} for e in m["claims"].values()), m["claims"]
    mo2 = os.path.join(mk("map"), "map.json")
    q = pin_run(cks_kept_argv(root) + ["--spec", cks_kept_spec(row, root, mk), "--map-out", mo2], mk("cwd"))
    rep2 = cks_report(q, f"C-CKS-01 (b) {row} with --spec")
    m2 = cks_load_map(mo2)
    assert set(m2) == CKS_MAP_KEYS and m2["report"] == rep2, sorted(m2)
    assert all(set(e) == CKS_ENTRY_KEYS for e in m2["claims"].values()), m2["claims"]


@pytest.mark.parametrize("row", ["P", "B"])
def test_C_CKS_01_c_paired_differential_report_and_map(row, repo, tmp_path_factory):
    """@claim C-CKS-01 (c) · P and B each run once without and once with --spec R/docs/x-spec.md: the with-spec report
    without spec, the four new findings, ok, exit and map_hash equals the no-spec report without ok, exit and map_hash;
    the with-spec map without spec, every covers, hash and report equals the no-spec map without hash and report. On P
    (exit 0 both ways) the strong form: today's hash recipe over the with-spec map with spec, the four new findings and
    every covers removed gives P's frozen map_hash of (a)."""
    case = cks_case("C-CKS-01", row)
    mk = _mk(tmp_path_factory)
    root = cks_kept_root(row, repo)
    m0p, m1p = os.path.join(mk("map"), "map.json"), os.path.join(mk("map"), "map.json")
    p0 = pin_run(cks_kept_argv(root) + ["--map-out", m0p], mk("cwd"))
    p1 = pin_run(cks_kept_argv(root) + ["--spec", os.path.join(root, "docs", "x-spec.md"), "--map-out", m1p], mk("cwd"))
    rep0 = json.loads(p0.stdout)
    rep1 = cks_report(p1, f"C-CKS-01 (c) {row} with --spec")
    m0, m1 = cks_load_map(m0p), cks_load_map(m1p)
    assert m0["sources"][0]["sha256"] == case["claims_sha256"], "fixture error (precondition guard)"
    assert cks_kept_part(rep1) == cks_old_part(rep0), f"{row}: the with-spec report's old part differs"
    k1 = copy.deepcopy(m1)
    for k in ("spec", "hash", "report"):
        del k1[k]
    for e in k1["claims"].values():
        del e["covers"]
    k0 = copy.deepcopy(m0)
    del k0["hash"]
    del k0["report"]
    assert k1 == k0, f"{row}: the with-spec map's old part differs"
    if row == "P":
        assert p0.returncode == 0 and p1.returncode == 0, (p0.returncode, p1.returncode)
        body = copy.deepcopy(m1)
        for k in ("hash", "spec"):
            del body[k]
        del body["report"]["map_hash"]
        del body["report"]["spec"]
        for k in CKS_NEW:
            del body["report"]["findings"][k]
        for e in body["claims"].values():
            del e["covers"]
        assert sha_bytes(json.dumps(body, sort_keys=True).encode()) == case["frozen"]["map_hash"], "strong form: P's map_hash moved"


def test_C_CKS_01_d_exit_2_without_spec_stays_as_today(repo, tmp_path_factory):
    """@claim C-CKS-01 (d) · without the flag a missing claims file prints exactly {"ok": false, "error": "claims file
    missing: <value>", "exit": 2}, and no --claims at all gives exit 2 and an empty stdout. Paired with P run with
    --spec on the same root (P's whole report, exit 0)."""
    mk = _mk(tmp_path_factory)
    run = cks_build("C-CKS-05", cks_case("C-CKS-05", "05a"), None, repo, mk)  # P on the repo root
    root = run["root"]
    rest = cks_kept_argv(root)[4:]  # --tests R/tests --fixtures R/fixtures/known-bad
    missing = cks_case("C-CKS-01", "d_missing_claims")
    target = os.path.join(root, missing["missing_claims"])
    assert not os.path.lexists(target), "fixture error: the missing claims file exists"
    p = pin_run(["--root", root, "--claims", target] + rest, run["cwd"])
    want = cks_refusal_line(cks_fill(missing["expect"]["error"], run["values"]))
    assert (p.returncode, p.stdout) == (2, want), f"missing claims file: exit {p.returncode} stdout {p.stdout[:300]!r}"
    assert cks_case("C-CKS-01", "d_no_claims")["expect"] == {"stdout": ""}
    p = pin_run(["--root", root] + rest, run["cwd"])
    assert (p.returncode, p.stdout) == (2, b""), f"no --claims: exit {p.returncode} stdout {p.stdout[:300]!r}"
    cks_check(cks_report(pin_run(run["argv"], run["cwd"]), run["label"]), run)


def test_C_CKS_01_e_old_test_files_stay_byte_identical(repo, tmp_path_factory):
    """@claim C-CKS-01 (e) · test_claims_check.py and test_claims_check_r2.py keep the sha256 of t_fix (no old test edited
    to fit). Paired with P run with --spec (P's whole report). The other half of (e) (they pass against the built
    script) and all of (f) need the build commit: `git diff` and check_handoff.py at build review."""
    case = cks_case("C-CKS-01", "e_old_tests")
    for rel, want in case["files_sha256"].items():
        with open(os.path.join(PLUGIN, rel), "rb") as f:
            assert sha_bytes(f.read()) == want, f"{rel} changed"
    mk = _mk(tmp_path_factory)
    run = cks_build("C-CKS-05", cks_case("C-CKS-05", "05a"), None, repo, mk)
    cks_check(cks_report(pin_run(run["argv"], run["cwd"]), run["label"]), run)


# =====================================================================================================================
# C-CKS-02 · Requirement ids are read exactly as spec_check.py reads them
# =====================================================================================================================
@pytest.mark.parametrize("row", CKS_ROWS["C-CKS-02"])
def test_C_CKS_02_requirement_ids_read_as_spec_check_reads_them(row, repo, tmp_path_factory):
    """@claim C-CKS-02 · each Table 0.2 row on fixture Z (bytes written in binary mode, V absolute): a list row reads
    exit 1 and the whole report the doc derives from Q (spec path, sha256 of the bytes, Q in spec order, covered_by,
    the four new findings, orphan_claims, counts, fixtures_checked false); a token row prints exactly
    {"ok": false, "error": "spec_binary: V" | "zero_requirements: no requirement id is defined by a header in V",
    "exit": 2} plus a newline. B_f: rows ba-bh, j, l, m, o-s, g, h, n, u, w, x, y; known-good: a and k."""
    case = cks_case("C-CKS-02", row)
    assert sha_bytes(base64.b64decode(case["spec_b64"])) == case["spec_sha256"], "fixture error: Table 0.2 bytes"
    run = cks_build("C-CKS-02", case, None, repo, _mk(tmp_path_factory))
    p = pin_run(run["argv"], run["cwd"])
    v = run["spec_vals"][0]
    if "expect_ids" in case:
        cks_check(cks_report(p, run["label"]), run)
    else:
        err = ("spec_binary: " + v if case["expect_refusal"] == "spec_binary"
               else "zero_requirements: no requirement id is defined by a header in " + v)
        assert (p.returncode, p.stdout) == (2, cks_refusal_line(err)), f"{run['label']}: exit {p.returncode} stdout {p.stdout[:300]!r}"


# =====================================================================================================================
# C-CKS-04 · --spec comes at most once, opens as given, and a bad spec is refused before any finding
# =====================================================================================================================
@pytest.mark.parametrize("cid,row,variant", cks_params("C-CKS-04", rows=["a_twice_same", "a_twice_two", "a_no_value", "a_eq_twice"], also=[]))
def test_C_CKS_04_a_spec_at_most_once(cid, row, variant, repo, tmp_path_factory):
    """@claim C-CKS-04 (a) · --spec twice (same value, two values, or twice in the = form) or last with no value: exit 2
    and an empty stdout; each paired with the same command holding one --spec, which reads P's whole result (exit 0).
    Today the refusals hold by accident (unrecognized arguments) and the partner reads red."""
    case = cks_case(cid, row)
    var = cks_variant(cid, row) if variant else None
    mk = _mk(tmp_path_factory)
    run = cks_build(cid, case, var, repo, mk)
    p = pin_run(run["argv"], run["cwd"])
    assert (p.returncode, p.stdout) == (2, b""), f"{run['label']}: exit {p.returncode} stdout {p.stdout[:300]!r}"
    # the partner: the same root and the same command with exactly one --spec (P's whole result)
    _, part = cks_spec_part(case["partner"]["spec_args"], case["partner"].get("spec_eq"), run["values"], run["tx"])
    q = pin_run(run["argv_head"] + part + case["partner"].get("argv_tail", []), run["cwd"])
    label = run["label"] + " partner"
    want = cks_expect(dict(case, expect=case["partner_expect"]), var, run["values"], label, run["written"])
    cks_check(cks_report(q, label), dict(run, want=want, label=label))


@pytest.mark.parametrize("cid,row,variant", cks_params("C-CKS-04", rows=["b1", "b2", "b3"], also=[]))
def test_C_CKS_04_b_relative_spec_opens_against_the_working_directory(cid, row, variant, repo, tmp_path_factory):
    """@claim C-CKS-04 (b) · P plus a decoy R/x-spec.md: from R/docs `--spec x-spec.md` reads P's whole result with
    spec.path docs/x-spec.md (b1); from R the same value reads the decoy, never R/docs/x-spec.md (b2, B_f); P with
    --root R/docs reads spec.path x-spec.md and edges A (b3)."""
    cks_run_case(cid, row, variant, repo, tmp_path_factory)


CKS04_C = [r for r in CKS_ROWS["C-CKS-04"] if r.startswith("c_")]


@pytest.mark.parametrize("row", CKS04_C)
def test_C_CKS_04_c_bad_spec_refused_with_spec_check_text_and_no_map(row, repo, tmp_path_factory):
    """@claim C-CKS-04 (c) · each filesystem row of 0.2 (run from the folder that holds the object, the value as 0.2
    writes it) and each token row of Table 0.2 (P's spec replaced): exit 2, stdout exactly {"ok": false, "error": E,
    "exit": 2} plus a newline with E spec_check.py's text at t_fix, the --map-out sentinel byte-identical afterwards,
    and nothing created under R, the working directory or the map's folder (snapshots before and after). The mode-000
    row skips, and never passes, as root; it asserts the mode took hold and restores it in a finally."""
    case = cks_case("C-CKS-04", row)
    if case.get("root_only_skip") and os.geteuid() == 0:
        pytest.skip("mode 000 reads as root: this row cannot run, and a skip never counts as a pass")
    mk = _mk(tmp_path_factory)
    mo = os.path.join(mk("map"), "claims-map.json")
    run = cks_build("C-CKS-04", case, None, repo, mk, mo)
    try:
        sentinel = b"sentinel: no map may be written here\n"
        with open(mo, "wb") as f:
            f.write(sentinel)
        tops = [run["root"], run["cwd"], os.path.dirname(mo)]
        before = [cks_snapshot(t) for t in tops]
        p = pin_run(run["argv"], run["cwd"])
        err = cks_fill(case["expect"]["error"], run["values"])
        assert (p.returncode, p.stdout) == (2, cks_refusal_line(err)), f"{run['label']}: exit {p.returncode} stdout {p.stdout[:300]!r}"
        with open(mo, "rb") as f:
            assert f.read() == sentinel, f"{run['label']}: the refusal wrote the map"
        assert [cks_snapshot(t) for t in tops] == before, f"{run['label']}: the refusal changed a folder"
    finally:
        cks_restore(run)


@pytest.mark.parametrize("row", ["d_claims_first", "d_spec_after_claims"])
def test_C_CKS_04_d_claims_check_first_then_spec_then_findings(row, repo, tmp_path_factory):
    """@claim C-CKS-04 (d) · a missing claims file and a missing spec print the claims refusal (the claims-file check
    runs first); a good claims set and a refused spec print the spec refusal, never findings or counts; no map either
    way."""
    case = cks_case("C-CKS-04", row)
    mk = _mk(tmp_path_factory)
    mo = os.path.join(mk("map"), "claims-map.json")
    run = cks_build("C-CKS-04", case, None, repo, mk, mo)
    sentinel = b"sentinel\n"
    with open(mo, "wb") as f:
        f.write(sentinel)
    p = pin_run(run["argv"], run["cwd"])
    err = cks_fill(case["expect"]["error"], run["values"])
    assert (p.returncode, p.stdout) == (2, cks_refusal_line(err)), f"{run['label']}: exit {p.returncode} stdout {p.stdout[:300]!r}"
    with open(mo, "rb") as f:
        assert f.read() == sentinel


# =====================================================================================================================
# C-CKS-05 … C-CKS-09 · edges and the four findings, one root per row, the whole report compared
# =====================================================================================================================
@pytest.mark.parametrize("cid,row,variant", cks_params("C-CKS-05"))
def test_C_CKS_05_a_claim_covers_exactly_what_a_covers_block_in_its_section_names(cid, row, variant, repo, tmp_path_factory):
    """@claim C-CKS-05 · rows 05a-05ay, 05at, 05au: a Covers line counts only when its first seven characters are
    `Covers:` on a live line of the claim's own section; the block runs on until a blank, inert or header line or the
    section's end; every token of the block counts. B_f: 05i-05r2, 05ai (forms that must not count), 05am, 05an, 05ac,
    05ad, 05ae (outside the section), 05w, 05x, 05y, 05aa, 05ah, 05ak (text that must not join a block), 05ah2 (an id
    in the claim's own title, with no Covers line naming it: no edge; added because a title-counts mutant passed 05ah,
    where the same claim's Covers line names the id anyway). Rows added by the review, each killing a planted mutant
    that every row above let pass (§3.1): 05az-05bc (a list item, a star item, a table row and a quote line glued under a
    Covers line join its block), 05bd (U+FEFF before a definition on line 1), 05be (an indented line joins the block),
    05bf and 05bg (an indented ### line is no header, as a section end or a block end), 05bh-05bj (a tilde fence, an
    indented fence and an id on the fence line itself are all inert), 05al2 (a fenced definition ends the section above
    it), 05g2 (a range names its first id only)."""
    cks_run_case(cid, row, variant, repo, tmp_path_factory)


@pytest.mark.parametrize("cid,row,variant", cks_params("C-CKS-06"))
def test_C_CKS_06_every_uncovered_requirement_is_reported(cid, row, variant, repo, tmp_path_factory):
    """@claim C-CKS-06 · uncovered_requirements = the R of Q with covered_by[R] == [], in Python's string order: B two at
    once, U the last requirement, 06d no claim at all, 06e and 06f a Covers line outside every section, 05ah2 an id in
    a claim's title only; P and MANY none; rows k and b of Table 0.2 in string order, not spec order (literal lists
    from the doc)."""
    rep, run, _ = cks_run_case(cid, row, variant, repo, tmp_path_factory)
    case = cks_case(cid, row)
    if "expect_uncovered" in case:
        assert rep["findings"]["uncovered_requirements"] == case["expect_uncovered"], run["label"]


@pytest.mark.parametrize("cid,row,variant", cks_params("C-CKS-07"))
def test_C_CKS_07_every_unknown_covers_token_is_reported(cid, row, variant, repo, tmp_path_factory):
    """@claim C-CKS-07 · unknown_covers = each token of a Covers block in a claim's section that names no requirement
    (a strict id outside Q, or a near miss), as it stands, with the sorted claims holding it: 07b-07r one unknown token
    each, B, MANY; known-good P and 05f; a Covers line outside every section is no entry (05am, 05an, 06e, 06f, T). 07s
    (added by the review): two unknown tokens met in descending string order (R-V-9, then R-V-09) must list in string
    order, so a mutant that keeps the order of meeting reads red (the object's key order is checked on every run). 07t
    (added by the review): one unknown token named by nine claims, defined in scrambled order, must list all nine in
    string order, so a mutant that leaves a set in the process's hash order reads red on every run (1 chance in 9! to
    pass by luck; the two-claim rows above pass half of the runs by luck)."""
    cks_run_case(cid, row, variant, repo, tmp_path_factory)


@pytest.mark.parametrize("cid,row,variant", cks_params("C-CKS-08"))
def test_C_CKS_08_every_claim_without_an_edge_is_reported_with_its_reason(cid, row, variant, repo, tmp_path_factory):
    """@claim C-CKS-08 · claims_without_covers = each claim of C with no edge: no_covers_line when none of its sections
    holds a Covers line (08b, 05i-05r2, 05ai, a table-row claim 05at, 06e, 06f), else no_spec_id (08c, 08d, W, 05s, 05t,
    07k, 07l); B holds both reasons in one run. 08e (added by the review): two claims with no Covers line, defined in
    descending string order (C-V-02, then C-V-01), must list in string order, so a mutant that keeps the order of
    definition reads red. 08f (added by the review): seven such claims, defined in scrambled order after two claims
    with a Covers line, must list in string order, so a mutant that walks a set of claims in the process's hash order
    reads red on every run (1 chance in 7! to pass by luck; 08e and B pass many runs by luck)."""
    cks_run_case(cid, row, variant, repo, tmp_path_factory)


@pytest.mark.parametrize("cid,row,variant", cks_params("C-CKS-09"))
def test_C_CKS_09_a_claims_file_that_does_not_pin_the_spec_is_reported(cid, row, variant, repo, tmp_path_factory):
    """@claim C-CKS-09 · unpinned_spec = the claims files with no well-formed pin resolving to the same file as V (device
    and inode), in --claims order; source_drift stays as today, the spec pin included. B_f: N, 09f, 09g, 09i, 09j, 09p,
    T (09q), 09r, B; known-good: 09c-09e, 09k-09o (links and fences), 09v, 09q_pinned."""
    cks_run_case(cid, row, variant, repo, tmp_path_factory)


# =====================================================================================================================
# C-CKS-10 · Any new finding turns the run red, and no empty set reads green
# =====================================================================================================================
@pytest.mark.parametrize("cid,row,variant", cks_params("C-CKS-10"))
def test_C_CKS_10_any_new_finding_turns_the_run_red(cid, row, variant, repo, tmp_path_factory):
    """@claim C-CKS-10 (a), (b), (d) · U, K, W and N each make exactly one new finding non-empty with the eight old ones
    empty: exit 1, ok false, also under --no-fixtures (fixtures_checked false); P exit 0 with and without
    --no-fixtures; with --map-out the map's report.ok and report.exit equal stdout's (U, P). (c) on every run: no float,
    no percentage, no boolean flag but ok and fixtures_checked; 06d (no claim) reads every requirement uncovered."""
    rep, run, _ = cks_run_case(cid, row, variant, repo, tmp_path_factory)
    cks_no_float(rep, run["label"])
    if (cid, row) in CKS10_ONE_NEW:
        assert rep["exit"] == 1 and rep["ok"] is False, run["label"]
        assert sum(1 for k in CKS_NEW if rep["findings"][k]) == 1, f"{run['label']}: not exactly one new finding"
        assert not any(rep["findings"][k] for k in NEW_FINDINGS), f"{run['label']}: an old finding is non-empty"
    if (cid, row) in CKS10_GREEN:
        assert rep["exit"] == 0 and rep["ok"] is True, run["label"]
    if row in ("a_U_nofix", "a_K_nofix", "a_W_nofix", "a_N_nofix", "b_P_nofix"):
        assert rep["fixtures_checked"] is False, run["label"]
    if row == "06d":
        assert rep["findings"]["uncovered_requirements"] == sorted(rep["spec"]["requirement_ids"]) != [], run["label"]
    if run["map_out"]:
        m = cks_load_map(run["map_out"])
        assert (m["report"]["ok"], m["report"]["exit"]) == (rep["ok"], rep["exit"]), run["label"]
        cks_no_float(m, run["label"] + " map")


@pytest.mark.parametrize("row", ["bd", "be", "bf", "bg", "bh"])
def test_C_CKS_10_c_a_spec_with_no_requirement_id_is_refused(row, repo, tmp_path_factory):
    """@claim C-CKS-10 (c) · an empty spec, prose and mentions only, fenced and near-miss headers only, an id behind a
    byte-order mark, a header behind a lone CR (rows bd-bh): exit 2 with the zero_requirements refusal, never
    "0 of 0 covered" (R2: UNKNOWN never greens)."""
    case = cks_case("C-CKS-02", row)
    run = cks_build("C-CKS-02", case, None, repo, _mk(tmp_path_factory))
    p = pin_run(run["argv"], run["cwd"])
    err = "zero_requirements: no requirement id is defined by a header in " + run["spec_vals"][0]
    assert (p.returncode, p.stdout) == (2, cks_refusal_line(err)), f"{run['label']}: exit {p.returncode} stdout {p.stdout[:300]!r}"


# =====================================================================================================================
# C-CKS-11 · The report and the map carry the edges in one fixed shape, and the map hash covers them
# =====================================================================================================================
@pytest.mark.parametrize("cid,row,variant", cks_params("C-CKS-11", rows=["11c", "11d"]))
def test_C_CKS_11_report_and_map_shape_consistency_order_and_hash(cid, row, variant, repo, tmp_path_factory):
    """@claim C-CKS-11 (a)-(e) · P, U, MANY, 09k, 09r, 11c and 11d, each with --map-out: key sets and types of 0.8 on
    stdout and in the map; spec.path relative to --root; spec.sha256 the digest of the bytes read (11c CRLF and 11d
    byte-order mark: the doc's digests); c in covered_by[R] exactly when R in claims[c].covers; map.spec = report.spec;
    the map's report = stdout's; sources = the claims files only; every list sorted (09r: R-V-01 -> [C-V-01, C-V-04];
    MANY: C-M-02 covers [R-M-03, R-M-11]); hash = map_hash = the test's own recipe over the whole map."""
    rep, run, _ = cks_run_case(cid, row, variant, repo, tmp_path_factory, map_out=True)
    case = run["case"]
    if case.get("spec_sha256_t_fix") and not variant:
        assert rep["spec"]["sha256"] == case["spec_sha256_t_fix"], f"{run['label']}: spec.sha256 is not the doc's digest of the bytes"
    if (cid, row) == ("C-CKS-06", "MANY"):
        m = cks_load_map(run["map_out"])
        assert m["claims"]["C-M-02"]["covers"] == ["R-M-03", "R-M-11"], m["claims"]["C-M-02"]
    if (cid, row) == ("C-CKS-09", "09r"):
        assert rep["spec"]["covered_by"][run["tx"]("R-V-01")] == ["C-V-01", "C-V-04"], rep["spec"]["covered_by"]


@pytest.mark.parametrize("cid,row,variant", cks_params("C-CKS-11", rows=["e_link"], also=[]))
def test_C_CKS_11_e_a_link_moves_only_spec_path_and_the_map_hash(cid, row, variant, repo, tmp_path_factory):
    """@claim C-CKS-11 (e) · P run through R/docs/x-spec.md and through a symlink R/docs/link-spec.md to it: the two
    reports are equal except spec.path (docs/link-spec.md, asserted) and map_hash, and the two map hashes differ, so
    spec sits inside the hash."""
    case = cks_case(cid, row)
    var = cks_variant(cid, row) if variant else None
    mk = _mk(tmp_path_factory)
    m1 = os.path.join(mk("map"), "claims-map.json")
    run = cks_build(cid, case, var, repo, mk, m1)
    rep1 = cks_report(pin_run(run["argv"], run["cwd"]), run["label"])
    cks_check(rep1, run)
    cks_check_map(rep1, run)
    link = cks_fill(case["link_arg"], run["values"])
    m2 = os.path.join(mk("map"), "claims-map.json")
    argv2 = list(run["argv"])
    argv2[argv2.index("--spec") + 1] = link
    argv2[argv2.index("--map-out") + 1] = m2
    rep2 = cks_report(pin_run(argv2, run["cwd"]), run["label"] + " via link")
    want2 = copy.deepcopy(run["want"])
    want2["spec"]["path"] = "docs/link-spec.md"
    cks_check(rep2, dict(run, want=want2, label=run["label"] + " via link"))
    cks_check_map(rep2, dict(run, map_out=m2, argv=argv2, label=run["label"] + " via link"))
    a, b = copy.deepcopy(rep1), copy.deepcopy(rep2)
    for r in (a, b):
        del r["map_hash"]
        del r["spec"]["path"]
    assert a == b, "the link run differs in more than spec.path"
    assert rep1["map_hash"] != rep2["map_hash"], "spec.path moved but the map hash did not"


# =====================================================================================================================
# C-CKS-12 · The two real claims docs that have a spec read zero spec findings, and a planted fault reads red
# =====================================================================================================================
CKS12_EMBED_R = re.compile(r"(?<![A-Za-z0-9_-])R-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])")  # 0.5: spec_check.py's EMBED_R
CKS12_REQ = re.compile(r"^#### (R-[A-Z0-9]+-[0-9]{2,}) · ")
CKS12_CLAIM = re.compile(r"^#### (C-[A-Z0-9]+-[0-9]+) · ")
CKS12_END = re.compile(r"^#{1,4} ")
CKS12_HEADER = re.compile(r"^#{1,6}\s")


def cks12_lines(raw):
    """The oracle's lines: split at \\n, one trailing \\r dropped."""
    return [ln[:-1] if ln.endswith("\r") else ln for ln in raw.decode("utf-8", "replace").split("\n")]


def cks12_inert(lines):
    """0.1 step 6: a line whose lstrip() starts with ``` or ~~~ flips the flag and is inert."""
    out, fenced = [], False
    for ln in lines:
        probe = ln.lstrip()
        if probe.startswith("```") or probe.startswith("~~~"):
            fenced = not fenced
            out.append(True)
            continue
        out.append(fenced)
    return out


def cks12_q(spec_raw):
    lines = cks12_lines(spec_raw)
    q = []
    for ln, inert in zip(lines, cks12_inert(lines)):
        m = None if inert else CKS12_REQ.match(ln)
        if m and m.group(1) not in q:
            q.append(m.group(1))
    return q


def cks12_claims(raw):
    """{claim: [block, ...]} with block = [(line no, text)], read in the house style only (narrower than 0.4-0.6)."""
    lines = cks12_lines(raw)
    claims, cur, block = {}, None, None
    for n, (ln, inert) in enumerate(zip(lines, cks12_inert(lines)), 1):
        if not inert and CKS12_CLAIM.match(ln):
            cur, block = CKS12_CLAIM.match(ln).group(1), None
            claims.setdefault(cur, [])
            continue
        if not inert and CKS12_END.match(ln):
            cur, block = None, None
            continue
        if cur is None:
            continue
        if block is not None:
            if inert or not ln.strip() or CKS12_HEADER.match(ln):
                block = None
            else:
                block.append((n, ln))
                continue
        if not inert and ln.startswith("Covers:"):
            block = [(n, ln)]
            claims[cur].append(block)
    return claims


def cks12_read(raw, spec_raw, label, planted=None):
    """The oracle's whole reading: Q, the claims and their blocks, covered_by; a token outside Q turns the oracle red,
    except the one id (b2) planted on purpose."""
    q, claims = cks12_q(spec_raw), cks12_claims(raw)
    cov = {r: [] for r in q}
    stray = []
    for c, blocks in claims.items():
        for block in blocks:
            for n, ln in block:
                for m in CKS12_EMBED_R.finditer(ln):
                    if m.group(0) == planted:
                        continue
                    if m.group(0) not in cov:
                        stray.append((c, n, m.group(0)))
                    elif c not in cov[m.group(0)]:
                        cov[m.group(0)].append(c)
    assert not stray, f"{label}: the oracle reads tokens outside Q (the doc left the house style): {stray[:10]}"
    cov = {r: sorted(v) for r, v in cov.items()}
    return {"q": q, "claims": claims, "covered_by": cov,
            "uncovered": sorted(r for r in q if not cov[r]),
            "without": {c: "no_covers_line" for c, b in sorted(claims.items()) if not b and not any(c in v for v in cov.values())}}


def cks12_docs():
    """D' = docs/specs/*-claims.md under the plugin root, found now, holding a canonical pin whose path ends in -spec.md;
    S = the first such path joined to F's folder. Floors first (T2: no vacuous pass on an emptied doc)."""
    floors = cks_descriptor("C-CKS-12")["floors"]
    docs = []
    for path in sorted(glob.glob(os.path.join(PIN_SPECS, "*-claims.md"))):
        with open(path, "rb") as f:
            raw = f.read()
        pin = None
        for n, ln in enumerate(cks12_lines(raw), 1):
            m = CANON.match(ln)
            if m and m.group(1).endswith("-spec.md"):
                pin = (n, ln, m.group(1))
                break
        if pin is None:
            continue
        spec_path = os.path.join(os.path.dirname(path), pin[2])
        with open(spec_path, "rb") as f:
            spec_raw = f.read()
        name = os.path.basename(path)
        d = {"name": name, "path": path, "raw": raw, "pin": pin, "spec_name": os.path.basename(spec_path), "spec_path": spec_path,
             "spec_raw": spec_raw}
        d["oracle"] = cks12_read(raw, spec_raw, name)
        docs.append(d)
    names = {d["name"]: d["spec_name"] for d in docs}
    for f_name, s_name in floors["D_prime"].items():
        assert names.get(f_name) == s_name, f"floor: D' = {names}"
        d = [x for x in docs if x["name"] == f_name][0]
        assert len(d["oracle"]["q"]) >= floors["requirements_min"][f_name], (f_name, d["oracle"]["q"])
        assert len(d["oracle"]["claims"]) >= floors["claims_min"][f_name], (f_name, len(d["oracle"]["claims"]))
    multi = sum(1 for d in docs for bs in d["oracle"]["claims"].values() for b in bs if len(b) > 1)
    assert multi >= floors["multi_line_blocks_min"], "floor: no Covers block spans more than one line"
    return docs


def cks12_run(root, claims_path, spec_path, mk):
    argv = ["--root", root, "--claims", claims_path, "--tests", mk("empty-tests"), "--no-fixtures", "--spec", spec_path]
    return pin_run(argv, mk("cwd"))


def cks12_new4(rep):
    return {k: rep["findings"][k] for k in CKS_NEW}


def test_C_CKS_12_a_real_docs_in_place_read_zero_spec_findings(tmp_path_factory):
    """@claim C-CKS-12 (a) · for each F of D' (glob at test time): --root <plugin root> --claims F --tests <empty>
    --no-fixtures --spec S, no --map-out: the four new findings empty; spec.requirement_ids = the oracle's Q;
    spec.covered_by = the oracle's edges; spec.path and spec.sha256 name S. Floors: both docs, >= 13/32 and >= 9/12
    requirements/claims, >= 1 wrapped Covers block."""
    cks_case("C-CKS-12", "a")
    mk, bad = _mk(tmp_path_factory), []
    for d in cks12_docs():
        p = cks12_run(PLUGIN, d["path"], d["spec_path"], mk)
        rep = cks_report(p, d["name"])
        cks_consequences(rep, d["name"])
        o = d["oracle"]
        got = {"new": cks12_new4(rep), "ids": rep["spec"]["requirement_ids"], "cov": rep["spec"]["covered_by"],
               "path": rep["spec"]["path"], "sha": rep["spec"]["sha256"]}
        want = {"new": {"uncovered_requirements": [], "unknown_covers": {}, "claims_without_covers": {}, "unpinned_spec": []},
                "ids": o["q"], "cov": o["covered_by"], "path": os.path.relpath(d["spec_path"], PLUGIN), "sha": sha_bytes(d["spec_raw"])}
        if got != want:
            bad.append({"doc": d["name"], "diff": cks_diff(got, want)})
    assert not bad, json.dumps(bad, indent=1)[:4000]


def cks12_plant(d, fault):
    """(F bytes, S bytes, expected four new findings) for one planted fault on copies of F and S (C-CKS-12 (b))."""
    raw, sraw, o = d["raw"], d["spec_raw"], d["oracle"]
    parts = raw.split(b"\n")
    area = o["q"][0].split("-")[1]
    planted = f"R-{area}-99"
    assert planted not in o["q"], f"fixture error: {planted} is already a requirement of {d['spec_name']}"
    empty = {"uncovered_requirements": [], "unknown_covers": {}, "claims_without_covers": {}, "unpinned_spec": []}
    if fault == "b1":
        last = list(o["claims"])[-1]
        drop = sorted({n for b in o["claims"][last] for n, _ in b}, reverse=True)
        assert drop, f"fixture error: {last} has no Covers block"
        for n in drop:
            del parts[n - 1]
        new = b"\n".join(parts)
        oc = cks12_read(new, sraw, d["name"] + " b1")
        assert oc["claims"][last] == [], "fixture error: the copy still holds a Covers block for the last claim"
        return new, sraw, dict(empty, claims_without_covers={last: "no_covers_line"}, uncovered_requirements=oc["uncovered"])
    if fault == "b2":
        first = list(o["claims"])[0]
        n = o["claims"][first][0][0][0]
        cr = parts[n - 1].endswith(b"\r")
        line = parts[n - 1][:-1] if cr else parts[n - 1]
        parts[n - 1] = line + f", {planted}".encode() + (b"\r" if cr else b"")
        return b"\n".join(parts), sraw, dict(empty, unknown_covers={planted: [first]})
    if fault == "b3":
        del parts[d["pin"][0] - 1]
        return b"\n".join(parts), sraw, dict(empty, unpinned_spec=["docs/specs/" + d["name"]])
    if fault == "b4":
        snew = sraw + (b"" if sraw.endswith(b"\n") else b"\n") + f"#### {planted} · planted\n".encode()
        n, line, _ = d["pin"]
        cr = parts[n - 1].endswith(b"\r")
        parts[n - 1] = (line[:-64] + sha_bytes(snew)).encode() + (b"\r" if cr else b"")
        assert cks12_q(snew)[-1] == planted, "fixture error: the planted header does not read as a requirement"
        return b"\n".join(parts), snew, dict(empty, uncovered_requirements=[planted])
    if fault == "b5":
        firsts = sorted((b[0][0] for bs in o["claims"].values() for b in bs if len(b) > 1), reverse=True)
        for n in firsts:
            parts.insert(n, b"")
        return b"\n".join(parts), sraw, dict(empty)
    raise AssertionError(fault)


@pytest.mark.parametrize("fault", ["b1", "b2", "b3", "b4", "b5"])
def test_C_CKS_12_b_planted_faults_in_copies_of_the_real_docs(fault, tmp_path_factory):
    """@claim C-CKS-12 (b) · on copies of F and S in a scratch root mirroring docs/specs/ (F's spec pin resolves): (b1) the
    last claim's Covers block deleted -> {that claim: no_covers_line}, uncovered = the oracle's; (b2) `, R-<AREA>-99`
    appended to the first Covers line -> unknown_covers {R-<AREA>-99: [first claim]}; (b3) the spec pin deleted ->
    unpinned_spec [docs/specs/<F>]; (b4) a planted requirement appended to S and the pin re-hashed -> uncovered
    [R-<AREA>-99]; (b5) a blank line after every wrapped Covers line -> all four empty. The findings not named are empty,
    and spec.requirement_ids and spec.covered_by equal the oracle's reading of the copy. (b5) is also C-CKS-05's B_o
    ("drops exactly the continuation edges"): the edges the build reads on an unplanted mirror copy minus the edges it
    reads on the planted copy equal the oracle's dropped edges, and across D' at least one edge drops (T2)."""
    cks_case("C-CKS-12", fault)
    mk, bad, ran, drops = _mk(tmp_path_factory), [], 0, 0
    for d in cks12_docs():
        new, snew, want4 = cks12_plant(d, fault)
        root = mk("mirror")
        specs = os.path.join(root, "docs", "specs")
        os.makedirs(specs)
        with open(os.path.join(specs, d["name"]), "wb") as f:
            f.write(new)
        with open(os.path.join(specs, d["spec_name"]), "wb") as f:
            f.write(snew)
        planted = "R-" + d["oracle"]["q"][0].split("-")[1] + "-99" if fault == "b2" else None
        oc = cks12_read(new, snew, d["name"] + " " + fault, planted)
        p = cks12_run(root, os.path.join(specs, d["name"]), os.path.join(specs, d["spec_name"]), mk)
        rep = cks_report(p, f"{d['name']} {fault}")
        cks_consequences(rep, f"{d['name']} {fault}")
        got = {"new": cks12_new4(rep), "ids": rep["spec"]["requirement_ids"], "cov": rep["spec"]["covered_by"]}
        want = {"new": want4, "ids": oc["q"], "cov": oc["covered_by"]}
        if got != want:
            bad.append({"doc": d["name"], "fault": fault, "diff": cks_diff(got, want)})
        if fault == "b5":
            root0 = mk("mirror-unplanted")
            specs0 = os.path.join(root0, "docs", "specs")
            os.makedirs(specs0)
            with open(os.path.join(specs0, d["name"]), "wb") as f:
                f.write(d["raw"])
            with open(os.path.join(specs0, d["spec_name"]), "wb") as f:
                f.write(d["spec_raw"])
            p0 = cks12_run(root0, os.path.join(specs0, d["name"]), os.path.join(specs0, d["spec_name"]), mk)
            rep0 = cks_report(p0, f"{d['name']} unplanted mirror")

            def edges(cov):
                return {(r, c) for r, cs in cov.items() for c in cs}
            got_drop = sorted(edges(rep0["spec"]["covered_by"]) - edges(rep["spec"]["covered_by"]))
            want_drop = sorted(edges(d["oracle"]["covered_by"]) - edges(oc["covered_by"]))
            drops += len(want_drop)
            if got_drop != want_drop:
                bad.append({"doc": d["name"], "fault": fault, "dropped edges": {"got": got_drop[:30], "want": want_drop[:30]}})
        ran += 1
    assert ran >= 2
    assert not bad, json.dumps(bad, indent=1)[:4000]
    if fault == "b5":
        assert drops >= 1, "fixture error: (b5) drops no edge across D', so it proves nothing (T2)"


# =====================================================================================================================
# C-CKS-13 · claims_check.py keeps working alone
# =====================================================================================================================
def cks13_alone(mk):
    alone = mk("alone")
    shutil.copyfile(SCRIPT, os.path.join(alone, "claims_check.py"))
    assert os.listdir(alone) == ["claims_check.py"], os.listdir(alone)
    return os.path.join(alone, "claims_check.py")


def cks13_run(script, argv, cwd):
    return subprocess.run([sys.executable, "-I", script, *argv], cwd=cwd, capture_output=True, timeout=PIN_TIMEOUT)


@pytest.mark.parametrize("row", ["a_G", "a_P", "a_B"])
def test_C_CKS_13_a_an_isolated_copy_prints_the_same_bytes(row, repo, tmp_path_factory):
    """@claim C-CKS-13 (a) · a copy of claims_check.py alone in a fresh temporary folder, run with python3 -I, prints the
    same stdout, exit code and map, byte for byte, as the in-tree script: G without --spec, P and B with and without it;
    each --spec run exits 0 or 1 with a spec key on both sides. G's --spec run (a spec outside R) is the pair 0.10 asks
    for, so the test reads red today."""
    case = cks_case("C-CKS-13", row)
    mk = _mk(tmp_path_factory)
    alone = cks13_alone(mk)
    root = cks_kept_root(case["base"], repo)
    spec = cks_kept_spec(case["base"], root, mk)
    for with_spec in (False, True):
        extra = ["--spec", spec] if with_spec else []
        outs = []
        for script in (SCRIPT, alone):
            mo = os.path.join(mk("map"), "claims-map.json")
            p = cks13_run(script, cks_kept_argv(root) + extra + ["--map-out", mo], mk("cwd"))
            mapbytes = None
            if os.path.exists(mo):
                with open(mo, "rb") as f:
                    mapbytes = f.read()
            if with_spec:
                cks_report(p, f"{row} {'alone' if script == alone else 'in tree'} with --spec")
            outs.append((p.returncode, p.stdout, mapbytes))
        assert outs[0] == outs[1], f"{row} with_spec={with_spec}: the isolated copy differs from the in-tree script"


CKS13_FORBIDDEN = {"importlib", "runpy", "subprocess", "multiprocessing", "zipimport", "pkgutil", "ctypes"}
CKS13_CALLS = {"exec", "eval", "compile", "__import__"}


def cks13_static(source):
    """C-CKS-13 (b): the violations in one source text, [(line, what)]."""
    tree = ast.parse(source)
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                docstrings.add(id(first.value))
    bad = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                top = a.name.split(".")[0]
                if top not in sys.stdlib_module_names or top in CKS13_FORBIDDEN:
                    bad.append((node.lineno, "import " + a.name))
        elif isinstance(node, ast.ImportFrom):
            top = (node.module or "").split(".")[0]
            if node.level:
                bad.append((node.lineno, "relative import"))
            if top not in sys.stdlib_module_names or top in CKS13_FORBIDDEN:
                bad.append((node.lineno, "from " + str(node.module) + " import"))
        elif isinstance(node, ast.Call):
            fn = node.func
            if isinstance(fn, ast.Name) and fn.id in CKS13_CALLS:
                bad.append((node.lineno, "call " + fn.id))
            elif isinstance(fn, ast.Attribute) and fn.attr in CKS13_CALLS - {"compile"}:
                bad.append((node.lineno, "call ." + fn.attr))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings and "spec_check" in node.value:
            bad.append((node.lineno, "string " + node.value[:60]))
    return bad


def cks13_machine_paths():
    home = os.path.expanduser("~")
    tmp = tempfile.gettempdir()
    return sorted({p for p in (home, os.path.realpath(home), PLUGIN, os.path.realpath(PLUGIN), tmp, os.path.realpath(tmp))
                   if p and p not in ("/", "~")})


def test_C_CKS_13_b_c_the_built_file_reaches_no_other_script_and_names_no_machine_path(repo, tmp_path_factory):
    """@claim C-CKS-13 (b), (c) · Python's ast over the built file: every import names a module of
    sys.stdlib_module_names other than importlib, runpy, subprocess, multiprocessing, zipimport, pkgutil and ctypes, no
    relative import, no call to exec, eval, compile or __import__, no string constant outside docstrings holding
    spec_check; and the file holds no home, plugin or temp path of this machine. B_f every run: each planted snippet of
    the descriptor appended to the built source must read as a violation (the check can say no). Paired with an isolated
    copy run with --spec on P (exit 0 or 1 with a spec key)."""
    case_b, case_c = cks_case("C-CKS-13", "b_static"), cks_case("C-CKS-13", "c_paths")
    with open(SCRIPT, encoding="utf-8") as f:
        source = f.read()
    assert cks13_static(source) == [], cks13_static(source)
    paths = cks13_machine_paths()
    assert not [x for x in paths if x in source], [x for x in paths if x in source]
    for planted in case_b["planted"]:
        assert cks13_static(source + "\n" + planted["text"]), f"B_f {planted['name']}: the static check did not say no"
    home = os.path.expanduser("~")
    for planted in case_c["planted"]:
        text = source + "\n" + planted["text"].replace("{HOME}", home)
        assert [x for x in paths if x in text], f"B_f {planted['name']}: the path check did not say no"
    mk = _mk(tmp_path_factory)
    alone = cks13_alone(mk)
    root = cks_kept_root("P", repo)
    p = cks13_run(alone, cks_kept_argv(root) + ["--spec", os.path.join(root, "docs", "x-spec.md")], mk("cwd"))
    cks_report(p, "C-CKS-13 (b) pair: the isolated copy with --spec on P")


# (d) is a run-time check. (a) compares bytes and (b) reads the source, so a script that builds the name of spec_check.py
# apart ("spec_" + "check.py"), or reaches it through os.system, os.popen or getattr(os, "po" + "pen"), passes both: the AST
# check sees no forbidden import and no string with the full name, and the in-tree script and the copy print the same
# bytes. An audit hook sees the process start, the open and the import whatever their spelling.
CKS13_D_BASES = ["P", "B"]
CKS13_WRAPPER = r'''import json, os, runpy, sys
events_path, script = sys.argv[1], sys.argv[2]
PROCESS = ("subprocess.", "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.fork", "os.forkpty", "os.startfile",
           "ctypes.", "pty.", "_posixsubprocess")
seen, live = [], [True]
def hook(name, args):
    if not live[0]:
        return
    if name.startswith(PROCESS):
        seen.append(name)
    elif name == "open" and args:
        try:
            target = os.fsdecode(args[0])
        except Exception:
            return
        if "spec_check" in os.path.basename(target):
            seen.append("open " + target[-120:])
    elif name == "import" and args and "spec_check" in str(args[0]):
        seen.append("import " + str(args[0]))
sys.addaudithook(hook)
sys.argv = [script] + sys.argv[3:]
try:
    runpy.run_path(script, run_name="__main__")
finally:
    live[0] = False
    with open(events_path, "w") as handle:
        json.dump(seen, handle)
'''


def cks13_watch(script, argv, cwd, events):
    """`script argv` as a separate `python3 -I` under CKS13_WRAPPER: (the finished process, the audit events it matched)."""
    p = subprocess.run([sys.executable, "-I", "-c", CKS13_WRAPPER, events, script, *argv], cwd=cwd, capture_output=True,
                       timeout=PIN_TIMEOUT)
    assert os.path.exists(events), f"the watch wrote no events file: exit {p.returncode}, stderr {p.stderr.decode('utf-8', 'replace')[-400:]!r}"
    with open(events, encoding="utf-8") as f:
        return p, json.load(f)


@pytest.mark.parametrize("base", CKS13_D_BASES)
def test_C_CKS_13_d_the_isolated_copy_starts_no_process_and_opens_no_sibling_script(base, repo, tmp_path_factory):
    """@claim C-CKS-13 (d) · while the isolated copy runs P and B with --spec under an audit hook (a wrapper run with
    python3 -I that loads the script through runpy), the hook sees no process start (subprocess, os.system, os.exec*,
    os.spawn*, fork, ctypes, pty), no open of a file whose name holds spec_check and no import of a module whose name
    holds it; its stdout, exit code and map equal the in-tree script's, byte for byte. B_f every run: each planted
    script of the descriptor (a shell through os.system, os.popen reached by getattr, an open and an import of a name
    built from two strings) run under the same wrapper must show its event, so the watch can say no. Red today through
    the paired --spec run."""
    case = cks_case("C-CKS-13", "d_audit")
    assert case["bases"] == CKS13_D_BASES, case["bases"]
    mk = _mk(tmp_path_factory)
    alone = cks13_alone(mk)
    root = cks_kept_root(base, repo)
    argv = cks_kept_argv(root) + ["--spec", cks_kept_spec(base, root, mk)]
    outs = []
    for script in (SCRIPT, alone):
        who = "alone" if script == alone else "in tree"
        mo = os.path.join(mk("map"), "claims-map.json")
        if script == alone:
            p, seen = cks13_watch(script, argv + ["--map-out", mo], mk("cwd"), os.path.join(mk("events"), "events.json"))
        else:
            p, seen = cks13_run(script, argv + ["--map-out", mo], mk("cwd")), []
        cks_report(p, f"{base} {who} with --spec")
        with open(mo, "rb") as f:
            outs.append((p.returncode, p.stdout, f.read()))
        assert seen == [], f"{base}: the isolated copy reached for something outside itself: {seen[:6]}"
    assert outs[0] == outs[1], f"{base}: the watched copy differs from the in-tree script"
    for planted in case["planted"]:
        script = os.path.join(mk("planted"), planted["name"] + ".py")
        pin_write(script, planted["text"])
        _, seen = cks13_watch(script, [], mk("cwd"), os.path.join(mk("events"), "events.json"))
        assert any(e.startswith(planted["event"]) for e in seen), (
            f"B_f {planted['name']}: the watch did not say no (wanted an event starting {planted['event']!r}, saw {seen})")


# =====================================================================================================================
# C-CKS-14 · A run changes nothing, reads no output of its own, and repeats byte for byte
# =====================================================================================================================
CKS14_SNAPSHOT = [("C-CKS-05", "05a"), ("C-CKS-06", "B"), ("C-CKS-09", "09q"), ("C-CKS-06", "MANY"), ("C-CKS-09", "09k"),
                  ("C-CKS-04", "c_ba"), ("C-CKS-04", "c_nope")]
CKS14_NO_ABS = [("C-CKS-05", "05a"), ("C-CKS-06", "B"), ("C-CKS-09", "09q"), ("C-CKS-06", "MANY"), ("C-CKS-09", "09k"),
                ("C-CKS-09", "09e"), ("C-CKS-04", "b2")]


CKS14_SANDBOX_VARS = ("TMPDIR", "TMP", "TEMP", "HOME", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME")


def cks14_run(argv, cwd, sandbox):
    """pin_run with every temp, home and cache variable aimed at one empty folder that the test snapshots too, so a file
    the script drops there (a cache, a lock, a trace) reads as a change (C-CKS-14 (a))."""
    env = dict(os.environ)
    for k in CKS14_SANDBOX_VARS:
        env[k] = sandbox
    return subprocess.run([sys.executable, "-I", SCRIPT, *argv], cwd=cwd, capture_output=True, timeout=PIN_TIMEOUT, env=env)


@pytest.mark.parametrize("cid,row,variant", cks_params("C-CKS-14", rows=[], also=CKS14_SNAPSHOT))
def test_C_CKS_14_a_a_run_changes_nothing(cid, row, variant, repo, tmp_path_factory):
    """@claim C-CKS-14 (a) · around each run with --spec: snapshots of R, of the working directory, of the spec's folder
    and of an empty sandbox folder that TMPDIR, TMP, TEMP, HOME and the XDG variables name (every path with type, size,
    mode, mtime_ns and sha256) are equal before and after, so a cache or trace dropped in a temp or home folder reads
    red; --map-out sits outside R; a refused run (c_ba, c_nope) leaves its --map-out sentinel as it was. Each report is
    also compared whole."""
    case = cks_case(cid, row)
    var = cks_variant(cid, row) if variant else None
    mk = _mk(tmp_path_factory)
    mo = os.path.join(mk("map"), "claims-map.json")
    run = cks_build(cid, case, var, repo, mk, mo)
    try:
        refused = run["want"] is None
        sentinel = b"sentinel\n"
        if refused:
            with open(mo, "wb") as f:
                f.write(sentinel)
        spec_dir = os.path.dirname(os.path.abspath(os.path.join(run["cwd"], run["spec_vals"][0])))
        sandbox = mk("sandbox")
        tops = sorted({run["root"], run["cwd"], spec_dir, sandbox})
        before = [cks_snapshot(t) for t in tops]
        p = cks14_run(run["argv"], run["cwd"], sandbox)
        after = [cks_snapshot(t) for t in tops]
        if refused:
            err = cks_fill(case["expect"]["error"], run["values"])
            assert (p.returncode, p.stdout) == (2, cks_refusal_line(err)), f"{run['label']}: {p.returncode} {p.stdout[:300]!r}"
            with open(mo, "rb") as f:
                assert f.read() == sentinel, f"{run['label']}: the refusal changed --map-out"
        else:
            rep = cks_report(p, run["label"])
            cks_check(rep, run)
            cks_check_map(rep, run)
        for t, b, a in zip(tops, before, after):
            assert a == b, f"{run['label']}: the run changed {t}: {sorted(set(a.items()) ^ set(b.items()))[:6]}"
    finally:
        cks_restore(run)


def test_C_CKS_14_a_in_place_real_doc_runs_change_nothing_in_the_plugin(tmp_path_factory):
    """@claim C-CKS-14 (a) B_o · the real-docs runs in place on the plugin tree: snapshots of the plugin's docs/specs/
    and skills/ taken before and after are equal, and each run reads exit 0 or 1 with a spec key."""
    mk = _mk(tmp_path_factory)
    tops = [os.path.join(PLUGIN, "docs", "specs"), os.path.join(PLUGIN, "skills")]
    docs = cks12_docs()
    before = [cks_snapshot(t) for t in tops]
    for d in docs:
        cks_report(cks12_run(PLUGIN, d["path"], d["spec_path"], mk), d["name"])
    after = [cks_snapshot(t) for t in tops]
    for t, b, a in zip(tops, before, after):
        assert a == b, f"the in-place runs changed {t}: {sorted(set(a.items()) ^ set(b.items()))[:6]}"


def test_C_CKS_14_b_many_repeats_byte_for_byte(repo, tmp_path_factory):
    """@claim C-CKS-14 (b) · MANY run three times (three processes, three string-hash seeds) and once more from another
    working directory with the same absolute arguments: the same stdout and the same map, byte for byte (B_f: twelve
    claims and twelve unknown tokens make a set-order leak likely to show). The first report is compared whole."""
    case = cks_case("C-CKS-14", "b_MANY")
    mk = _mk(tmp_path_factory)
    run = cks_build("C-CKS-06", cks_case("C-CKS-06", "MANY"), None, repo, mk)
    outs, maps = [], []
    for k in range(case["runs"] + 1):
        mo = os.path.join(mk("map"), "claims-map.json")
        p = pin_run(run["argv"] + ["--map-out", mo], run["cwd"] if k < case["runs"] else mk("cwd-other"))
        if k == 0:
            cks_check(cks_report(p, run["label"]), run)
        outs.append((p.returncode, p.stdout))
        with open(mo, "rb") as f:
            maps.append(f.read())
    assert len(set(outs)) == 1, "stdout differs between runs"
    assert len(set(maps)) == 1, "the maps differ between runs"


@pytest.mark.parametrize("variant", [False, True], ids=["base", "variant"])
def test_C_CKS_14_c_the_map_is_never_read(variant, repo, tmp_path_factory):
    """@claim C-CKS-14 (c) · P run with --map-out M, then M overwritten with `{not json`, then P run again: the second
    run's stdout, exit code and M equal the first's (B_f: the corrupt map). The first report is compared whole."""
    case = cks_case("C-CKS-14", "c_corrupt_map")
    var = cks_variant("C-CKS-14", "c_corrupt_map") if variant else None
    mk = _mk(tmp_path_factory)
    mo = os.path.join(mk("map"), "claims-map.json")
    run = cks_build("C-CKS-05", cks_case("C-CKS-05", "05a"), var, repo, mk, mo)
    p1 = pin_run(run["argv"], run["cwd"])
    cks_check(cks_report(p1, run["label"]), run)
    with open(mo, "rb") as f:
        m1 = f.read()
    with open(mo, "w") as f:
        f.write(case["corrupt"])
    p2 = pin_run(run["argv"], run["cwd"])
    with open(mo, "rb") as f:
        m2 = f.read()
    assert (p2.returncode, p2.stdout, m2) == (p1.returncode, p1.stdout, m1), "the second run read the corrupt map"


@pytest.mark.parametrize("variant", [False, True], ids=["base", "variant"])
def test_C_CKS_14_c_a_well_formed_old_map_is_never_merged_in_or_kept(variant, repo, tmp_path_factory):
    """@claim C-CKS-14 (c) · P run with --map-out M, then M replaced by a well-formed map with other values (one claim's
    covers and another claim's title changed), once with its old hash kept and once with the hash recomputed over the
    changed body, then P run again: each second run's stdout, exit code and M equal the first's. B_f: a run that merges
    the old map into the new one, and a run that skips the write when the old hash looks current. The corrupt map of the
    test above stops only a reader that fails on bad JSON; this one stops a reader that accepts a valid map. The first
    report is compared whole."""
    case = cks_case("C-CKS-14", "c_stale_map")
    var = cks_variant("C-CKS-14", "c_stale_map") if variant else None
    mk = _mk(tmp_path_factory)
    mo = os.path.join(mk("map"), "claims-map.json")
    run = cks_build("C-CKS-05", cks_case("C-CKS-05", "05a"), var, repo, mk, mo)
    p1 = pin_run(run["argv"], run["cwd"])
    cks_check(cks_report(p1, run["label"]), run)
    with open(mo, "rb") as f:
        m1 = f.read()
    good = json.loads(m1)
    t = case["tamper"]
    for self_consistent in (False, True):
        stale = copy.deepcopy(good)
        stale["claims"][t["claim"]]["covers"] = [run["tx"](r) for r in t["covers"]]
        stale["claims"][t["other"]]["title"] = t["title"]
        assert stale != good, "fixture error: the stale map equals the good one"
        if self_consistent:
            stale["hash"] = stale["report"]["map_hash"] = cks_map_hash(stale)
            assert stale["hash"] != good["hash"], "fixture error: the recomputed hash equals the good one"
        else:
            assert stale["hash"] == good["hash"], "fixture error: the kept hash changed"
        with open(mo, "w", encoding="utf-8") as f:
            f.write(json.dumps(stale, indent=2, sort_keys=True) + "\n")
        p2 = pin_run(run["argv"], run["cwd"])
        with open(mo, "rb") as f:
            m2 = f.read()
        which = "recomputed" if self_consistent else "kept"
        assert (p2.returncode, p2.stdout, m2) == (p1.returncode, p1.stdout, m1), f"the second run used the old map (hash {which})"


@pytest.mark.parametrize("variant", [False, True], ids=["base", "variant"])
def test_C_CKS_14_d_claims_order_moves_no_edge(variant, repo, tmp_path_factory):
    """@claim C-CKS-14 (d) · T with --claims x then y, and with y then x: the same covered_by, uncovered_requirements,
    unknown_covers and claims_without_covers; only sources (and unpinned_spec) follow --claims order. Both reports are
    compared whole against T's row (09q)."""
    cks_case("C-CKS-14", "d_T_orders")
    var = cks_variant("C-CKS-14", "d_T_orders") if variant else None
    mk = _mk(tmp_path_factory)
    m1, m2 = os.path.join(mk("map"), "claims-map.json"), os.path.join(mk("map"), "claims-map.json")
    run = cks_build("C-CKS-09", cks_case("C-CKS-09", "09q"), var, repo, mk, m1)
    rep1 = cks_report(pin_run(run["argv"], run["cwd"]), run["label"])
    cks_check(rep1, run)
    cks_check_map(rep1, run)
    argv2 = list(run["argv"])
    i = argv2.index("--claims")
    argv2[i + 1], argv2[i + 3] = argv2[i + 3], argv2[i + 1]
    argv2[argv2.index("--map-out") + 1] = m2
    rep2 = cks_report(pin_run(argv2, run["cwd"]), run["label"] + " y then x")
    cks_check(rep2, dict(run, label=run["label"] + " y then x"))
    cks_check_map(rep2, dict(run, argv=argv2, map_out=m2, label=run["label"] + " y then x"))
    for k in ("uncovered_requirements", "unknown_covers", "claims_without_covers"):
        assert rep1["findings"][k] == rep2["findings"][k], k
    assert rep1["spec"]["covered_by"] == rep2["spec"]["covered_by"]
    s1 = [x["path"] for x in cks_load_map(m1)["sources"]]
    s2 = [x["path"] for x in cks_load_map(m2)["sources"]]
    assert s1 == ["docs/x-claims.md", "docs/y-claims.md"] and s2 == s1[::-1], (s1, s2)


@pytest.mark.parametrize("cid,row,variant", cks_params("C-CKS-14", rows=[], also=CKS14_NO_ABS))
def test_C_CKS_14_e_no_absolute_path_in_stdout_or_map(cid, row, variant, repo, tmp_path_factory):
    """@claim C-CKS-14 (e) · for each run that exits 0 or 1 (09e's claims file holds an absolute pin path), neither the
    stdout bytes nor the map bytes hold the text of R or of the working directory (as given or resolved)."""
    rep, run, p = cks_run_case(cid, row, variant, repo, tmp_path_factory, map_out=True)
    with open(run["map_out"], "rb") as f:
        mapbytes = f.read()
    needles = {run["root"], os.path.realpath(run["root"]), run["cwd"], os.path.realpath(run["cwd"])}
    for where, blob in (("stdout", p.stdout), ("map", mapbytes)):
        hits = [s for s in needles if s and s.encode() in blob]
        assert not hits, f"{run['label']}: {where} holds {hits}"
