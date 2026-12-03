"""Lane `gaps`: C-VTRACE-23 .. C-VTRACE-27 (docs/specs/v-trace-claims.md, section 2.5).

Every test calls need_tool('tv') first (through run_view), so at BASE it fails through its own assert: trace_view.py does not exist.
Expected values are hand-written or counted by the test's own grep over fixture files (T-OWN). One planted fault per case (T-ONCE),
a fresh tmp_path per case (T-FRESH). JSON key names (`gaps`, `gaps_line`, `connected`, `test_source`, `bad_input`) are assumed:
# OQ-11 (the claims fix effects, never names). Fixtures: fixtures/known-bad-vtrace/the claim id.gaps.json.
"""
import json
import os
import re
import shutil

import pytest

import vtrace_support as vs
import vtrace_gvb_kit as k

CLAIMS_REL = "docs/specs/acme-widget-claims.md"
SPEC_REL = "docs/specs/acme-widget-spec.md"
DESIGN_REL = "docs/design/acme-widget-design.md"
MAP_REL = "docs/specs/acme-widget-claims-map.json"
CONN_CLEAN = {"C": 9, "R": 6, "E": 3}


def fresh(tmp_path):
    repo = vs.build_repo(tmp_path / "repo")
    return repo, tmp_path / "out"


def run(repo, out, slug="acme-widget"):
    code, _so, _se, doc = k.view(repo, out, slug)
    return code, doc


def four(doc):
    return k.gap_pairs(doc, k.FOUR)


def copy_own(repo, rel):
    """Copy one of the plugin's own files into the scratch repo (a copy, never the original)."""
    src = os.path.join(vs.PLUGIN, rel)
    assert os.path.isfile(src), "the plugin's own file is missing: " + rel
    os.makedirs(os.path.dirname(os.path.join(str(repo), rel)), exist_ok=True)
    shutil.copy(src, os.path.join(str(repo), rel))


def own_counts(repo):
    """T-COUNT: the fixture really holds 3 E, 6 R, 9 C (test's own grep)."""
    e = vs.grep_ids(os.path.join(repo, DESIGN_REL), "E")
    r = vs.grep_ids(os.path.join(repo, SPEC_REL), "R")
    c = vs.grep_ids(os.path.join(repo, CLAIMS_REL), "C")
    return len(e), len(r), len(c)


# ------------------------------------------------------------------------------------------------- C-VTRACE-23
def _plant_23a(repo):
    k.sub_in(repo, CLAIMS_REL, "Covers: R-WID-04\n\n", "")


def _plant_23b(repo):
    k.sub_in(repo, CLAIMS_REL, "Covers: R-WID-03\n\nPredicate. Text 3.", "Predicate. Text 3.")
    k.sub_in(repo, CLAIMS_REL, "Covers: R-WID-03\n\nPredicate. Text 9.", "Predicate. Text 9.")


def _plant_23c(repo):
    k.sub_in(repo, SPEC_REL, "Parts count is shown\n\nElements: E-WID-01\n", "Parts count is shown\n")


def _plant_23d(repo):
    p = os.path.join(repo, DESIGN_REL)
    with open(p, "a", encoding="utf-8") as f:
        f.write("#### E-WID-04 · Orphan element\n\nBody of element 4.\n\n")


# case: plant, expected four-word pairs (hand-written), expected connected counts (hand-written)
# 23a: R-WID-04 is covered by C-WID-04 alone in the fixture, so the one removed citation also leaves R-WID-04 uncovered (definition-derived).
CASES_23 = {
    "23a": (_plant_23a, [("C_NO_R", "C-WID-04"), ("R_NO_C", "R-WID-04")], {"C": 8, "R": 6, "E": 3}),
    "23b": (_plant_23b, [("C_NO_R", "C-WID-03"), ("C_NO_R", "C-WID-09"), ("R_NO_C", "R-WID-03")], {"C": 7, "R": 6, "E": 3}),
    "23c": (_plant_23c, [("R_NO_E", "R-WID-02")], {"C": 9, "R": 5, "E": 3}),
    "23d": (_plant_23d, [("E_NO_R", "E-WID-04")], {"C": 9, "R": 6, "E": 3}),
}


@pytest.mark.parametrize("case", sorted(CASES_23))
def test_c_vtrace_23_one_fault_one_word_and_counts(tmp_path, case):
    """C-VTRACE-23 rows 23a..23d: one planted fault, the words fire for exactly the matching ids, `connected` moves as hand-written."""
    repo, out = fresh(tmp_path)
    assert own_counts(repo) == (3, 6, 9)
    plant, want_pairs, want_conn = CASES_23[case]
    plant(repo)
    code, doc = run(repo, out)
    assert four(doc) == sorted(want_pairs)
    assert doc.get("connected") == want_conn
    assert doc.get("bad_input") == []


def test_c_vtrace_23_clean_copy_reads_four_zeros(tmp_path):
    """C-VTRACE-23 row 23e: clean copy, four zeros and non-zero id counts (T-COUNT)."""
    repo, out = fresh(tmp_path)
    assert own_counts(repo) == (3, 6, 9)
    _code, doc = run(repo, out)
    assert four(doc) == []
    assert doc.get("connected") == CONN_CLEAN
    assert len(k.ids_in(doc) & k.all_ids()) == 18


def test_c_vtrace_23_one_valid_one_unknown_is_not_c_no_r(tmp_path):
    """C-VTRACE-23 row 23f: a Covers line with R-WID-02 and R-WID-99: no C_NO_R, one unknown_target (C-VTRACE-03)."""
    repo, out = fresh(tmp_path)
    k.sub_in(repo, CLAIMS_REL, "Covers: R-WID-02\n\nPredicate. Text 2.", "Covers: R-WID-02, R-WID-99\n\nPredicate. Text 2.")
    ln = k.line_no(repo, CLAIMS_REL, "Covers: R-WID-02, R-WID-99")
    code, doc = run(repo, out)
    assert four(doc) == []
    bad = doc.get("bad_input")
    assert [b["code"] for b in bad] == ["unknown_target"]
    assert bad[0]["line"] == ln and os.path.basename(bad[0]["file"]) == "acme-widget-claims.md"
    assert code == 1
    assert doc.get("connected") == CONN_CLEAN


def _own_feature_counts(files):
    """B_o oracle, from the test's own grep: R cited-E sets and C cited-R sets of the plugin's own staging-qa feature."""
    design, spec, claims = (vs.grep_ids(f, kd) for f, kd in zip(files, "ERC"))
    e_cited, r_with_e = set(), set()
    cur = None
    for line in open(files[1], encoding="utf-8").read().split("\n"):
        m = re.match(r"^#### (R-[A-Z0-9]+-\d+) · ", line)
        if m:
            cur = m.group(1)
        if line.startswith("Elements:") and cur:
            ids = [i for i in vs.STRICT_ID.findall(line) if i in design]
            if ids:
                r_with_e.add(cur)
                e_cited.update(ids)
    c_with_r = set()
    cur = None
    for line in open(files[2], encoding="utf-8").read().split("\n"):
        m = re.match(r"^#### (C-[A-Z0-9]+-\d+) · ", line)
        if m:
            cur = m.group(1)
        if line.startswith("Covers:") and cur and [i for i in vs.STRICT_ID.findall(line) if i in spec]:
            c_with_r.add(cur)
    return design, spec, claims, len(c_with_r), len(r_with_e), len(e_cited)


def test_c_vtrace_23_own_feature_counts_match_design_table(tmp_path):
    """C-VTRACE-23 B_o: the plugin's own staging-qa copy: connected C 48 and R 33 (design table), E by the test's own grep."""
    slug = "staging-qa"
    repo = vs.build_repo(tmp_path / "repo", features=())
    srcs = [os.path.join(vs.PLUGIN, "docs/design/staging-qa-design.md"), os.path.join(vs.PLUGIN, "docs/specs/staging-qa-spec.md"),
            os.path.join(vs.PLUGIN, "docs/specs/staging-qa-claims.md")]
    for s in srcs:
        assert os.path.isfile(s), "the plugin's own staging-qa file is missing: " + s
    for rel in ("docs/design/staging-qa-design.md", "docs/specs/staging-qa-spec.md", "docs/specs/staging-qa-claims.md",
                "docs/specs/staging-qa-claims-map.json"):
        copy_own(repo, rel)
    d, r, c, nc, nr, ne = _own_feature_counts(srcs)
    assert (len(d), len(r), len(c)) == (11, 33, 48)
    assert (nc, nr) == (48, 33)
    _code, _so, _se, doc = k.view(repo, tmp_path / "out", slug)
    assert doc.get("connected") == {"C": 48, "R": 33, "E": ne}


# ------------------------------------------------------------------------------------------------- C-VTRACE-24
def with_handoff(repo):
    ids = k.handoff(repo)
    assert len(ids) == 11
    return ids


def test_c_vtrace_24_clean_fixture_holds_one_of_each(tmp_path):
    """C-VTRACE-24 row 24a: C_NO_TEST 1 (C-WID-09), C_NO_NAMED_TEST 1 (C-WID-08), TEST_NO_C 0; test_source handoff."""
    repo, out = fresh(tmp_path)
    with_handoff(repo)
    _c, doc = run(repo, out)
    assert k.gap_pairs(doc, ["C_NO_TEST", "C_NO_NAMED_TEST", "TEST_NO_C"]) == [("C_NO_NAMED_TEST", "C-WID-08"), ("C_NO_TEST", "C-WID-09")]
    assert doc.get("test_source") == "handoff"


def test_c_vtrace_24_map_entry_emptied_is_c_no_test_only(tmp_path):
    """C-VTRACE-24 row 24b: C-WID-08 loses its tests list: C_NO_TEST +1 (now 08 and 09), C_NO_NAMED_TEST goes to 0, never both words for one claim."""
    repo, out = fresh(tmp_path)
    with_handoff(repo)
    m = json.loads(k.rd(os.path.join(repo, MAP_REL)))
    assert m["claims"]["C-WID-08"]["tests"] == ["tests/test_d.py"]
    m["claims"]["C-WID-08"]["tests"] = []
    k.wr(repo, MAP_REL, json.dumps(m, indent=1, sort_keys=True) + "\n")
    _c, doc = run(repo, out)
    assert k.gap_pairs(doc, ["C_NO_TEST", "C_NO_NAMED_TEST", "TEST_NO_C"]) == [("C_NO_TEST", "C-WID-08"), ("C_NO_TEST", "C-WID-09")]


def test_c_vtrace_24_orphan_test_file_in_handoff(tmp_path):
    """C-VTRACE-24 row 24c: a test file nobody lists, no named test, in the handoff: TEST_NO_C 1."""
    repo, out = fresh(tmp_path)
    k.wr(repo, "tests/test_z.py", "def test_live_z():\n    assert True\n\n")
    with_handoff_n = k.handoff(repo)
    assert "tests/test_z.py::test_live_z" in with_handoff_n and len(with_handoff_n) == 12
    _c, doc = run(repo, out)
    got = k.gap_pairs(doc, ["TEST_NO_C"])
    assert len(got) == 1 and got[0][0] == "TEST_NO_C" and got[0][1] in ("tests/test_z.py", "tests/test_z.py::test_live_z")  # OQ-11: id of the entry


def test_c_vtrace_24_ghost_claim_name(tmp_path):
    """C-VTRACE-24 row 24d: test_c_wid_88_x added to a listed file: TEST_NO_C 1 (ghost claim)."""
    repo, out = fresh(tmp_path)
    p = os.path.join(repo, "tests/test_a.py")
    assert "test_c_wid_88" not in k.rd(p)
    with open(p, "a", encoding="utf-8") as f:
        f.write("def test_c_wid_88_x():\n    assert True\n\n")
    ids = k.handoff(repo)
    assert "tests/test_a.py::test_c_wid_88_x" in ids and len(ids) == 12
    _c, doc = run(repo, out)
    got = k.gap_pairs(doc, ["TEST_NO_C"])
    assert len(got) == 1 and got[0][1] in ("test_c_wid_88_x", "tests/test_a.py::test_c_wid_88_x")  # OQ-11: id of the entry
    assert k.gap_pairs(doc, ["C_NO_TEST", "C_NO_NAMED_TEST"]) == [("C_NO_NAMED_TEST", "C-WID-08"), ("C_NO_TEST", "C-WID-09")]


def test_c_vtrace_24_no_handoff_reads_map_only(tmp_path):
    """C-VTRACE-24 row 24e: no handoff file: test_source `map-only`, TEST_NO_C 0 even with an orphan test file on disk."""
    repo, out = fresh(tmp_path)
    k.wr(repo, "tests/test_z.py", "def test_live_z():\n    assert True\n\n")
    assert not os.path.exists(os.path.join(repo, "docs/specs/acme-widget-handoff.json"))
    _c, doc = run(repo, out)
    assert doc.get("test_source") == "map-only"
    assert k.gap_pairs(doc, ["TEST_NO_C"]) == []


def test_c_vtrace_24_own_staging_qa_four_unnamed(tmp_path):
    """C-VTRACE-24 row 24f / B_o: the plugin's own staging-qa copy: C_NO_NAMED_TEST is 4 (C-STAGE-19, 20, 46, 47), counted by grep."""
    repo = vs.build_repo(tmp_path / "repo", features=())
    for rel in ("docs/design/staging-qa-design.md", "docs/specs/staging-qa-spec.md", "docs/specs/staging-qa-claims.md",
                "docs/specs/staging-qa-claims-map.json", "docs/specs/staging-qa-handoff.json"):
        copy_own(repo, rel)
    claims = vs.grep_ids(os.path.join(repo, "docs/specs/staging-qa-claims.md"), "C")
    named = set()
    for tid in json.loads(k.rd(os.path.join(repo, "docs/specs/staging-qa-handoff.json")))["test_ids"]:
        m = re.search(r"test_c_stage_(\d+)", tid)
        if m:
            named.add("C-STAGE-%s" % m.group(1))
    unnamed = sorted(set(claims) - named)
    assert len(claims) == 48 and unnamed == ["C-STAGE-19", "C-STAGE-20", "C-STAGE-46", "C-STAGE-47"]
    _c, _so, _se, doc = k.view(repo, tmp_path / "out", "staging-qa")
    assert k.gap_pairs(doc, ["C_NO_NAMED_TEST"]) == [("C_NO_NAMED_TEST", i) for i in unnamed]


# ------------------------------------------------------------------------------------------------- C-VTRACE-25
def strip_pf(repo, n):
    k.sub_in(repo, SPEC_REL, "#### R-WID-%02d · %s\n\nElements: E-WID-%02d\n\nPass/fail: the page shows it.\n\n" % (n, vs.R_TITLES[n], vs.R_TO_E[n]),
             "#### R-WID-%02d · %s\n\nElements: E-WID-%02d\n\n" % (n, vs.R_TITLES[n], vs.R_TO_E[n]))


def spec_four_pf(repo):
    """Spec of six R with `Pass/fail:` on R-WID-01..04 only (the claim's own fixture)."""
    strip_pf(repo, 5)
    strip_pf(repo, 6)
    pf = [l for l in k.rd(os.path.join(repo, SPEC_REL)).split("\n") if l.startswith("Pass/fail:")]
    assert len(pf) == 4


def test_c_vtrace_25_covered_exempt_and_uncovered(tmp_path):
    """C-VTRACE-25 row 25a: checks cover 01 and 02, 03 exempt with a reason: R_NO_CHECK 1 (R-WID-04)."""
    repo, out = fresh(tmp_path)
    spec_four_pf(repo)
    k.checks(repo, cover=(1, 2), exempt=[(3, "owner has no way to see it")])
    _c, doc = run(repo, out)
    assert k.gap_pairs(doc, ["R_NO_CHECK"]) == [("R_NO_CHECK", "R-WID-04")]
    assert doc.get("bad_input") == []


def test_c_vtrace_25_no_checks_file_fires_for_every_pass_fail_r(tmp_path):
    """C-VTRACE-25 row 25b: the checks file deleted: R_NO_CHECK 4 (R-WID-01..04), never R-WID-05/06 (no Pass/fail line)."""
    repo, out = fresh(tmp_path)
    spec_four_pf(repo)
    assert not os.path.exists(os.path.join(repo, "docs/qa/acme-widget-checks.toml"))
    _c, doc = run(repo, out)
    assert k.gap_pairs(doc, ["R_NO_CHECK"]) == [("R_NO_CHECK", "R-WID-0%d" % i) for i in (1, 2, 3, 4)]


def test_c_vtrace_25_check_added_for_04(tmp_path):
    """C-VTRACE-25 row 25c: a check for R-WID-04 added: 0."""
    repo, out = fresh(tmp_path)
    spec_four_pf(repo)
    k.checks(repo, cover=(1, 2, 4), exempt=[(3, "owner has no way to see it")])
    _c, doc = run(repo, out)
    assert k.gap_pairs(doc, ["R_NO_CHECK"]) == []
    assert len(k.ids_in(doc) & {"R-WID-0%d" % i for i in range(1, 7)}) == 6


def test_c_vtrace_25_no_pass_fail_line_never_fires(tmp_path):
    """C-VTRACE-25 row 25d: R-WID-04..06 hold no Pass/fail line and no check: not fired; only the unchecked R-WID-03 fires."""
    repo, out = fresh(tmp_path)
    spec_four_pf(repo)
    strip_pf(repo, 4)
    k.checks(repo, cover=(1, 2))
    _c, doc = run(repo, out)
    assert k.gap_pairs(doc, ["R_NO_CHECK"]) == [("R_NO_CHECK", "R-WID-03")]


def test_c_vtrace_25_exemption_of_unknown_r(tmp_path):
    """C-VTRACE-25 row 25e: an exemption of R-WID-99: one unknown_target in bad_input."""
    repo, out = fresh(tmp_path)
    spec_four_pf(repo)
    k.checks(repo, cover=(1, 2, 4), exempt=[(3, "owner has no way to see it"), (99, "typo")])
    code, doc = run(repo, out)
    assert [b["code"] for b in doc["bad_input"]] == ["unknown_target"]
    assert os.path.basename(doc["bad_input"][0]["file"]) == "acme-widget-checks.toml"
    assert code == 1


def test_c_vtrace_25_check_citing_unknown_r(tmp_path):
    """C-VTRACE-25 (predicate): a check citing R-WID-98 is bad_input unknown_target; the rest of the gaps stay."""
    repo, out = fresh(tmp_path)
    spec_four_pf(repo)
    k.checks(repo, cover=(1, 2, 4, 98), exempt=[(3, "owner has no way to see it")])
    code, doc = run(repo, out)
    assert [b["code"] for b in doc["bad_input"]] == ["unknown_target"]
    assert k.gap_pairs(doc, ["R_NO_CHECK"]) == []


def test_c_vtrace_25_check_of_another_slug_does_not_count(tmp_path):
    """C-VTRACE-25 (predicate): a check in acme-gizmo's checks file that names R-WID-04 never silences R-WID-04 of acme-widget."""
    repo, out = fresh(tmp_path)
    spec_four_pf(repo)
    k.checks(repo, cover=(1, 2), exempt=[(3, "owner has no way to see it")])
    k.checks(repo, slug="acme-gizmo", cover=(4,))
    _c, doc = run(repo, out)
    assert k.gap_pairs(doc, ["R_NO_CHECK"]) == [("R_NO_CHECK", "R-WID-04")]


# ------------------------------------------------------------------------------------------------- C-VTRACE-26
def _shape_expected():
    return {
        "acme-widget": [],
        "acme-gizmo": ["NO_CLAIMS_LAYER", "RING3_NO_IDS"],
        "acme-orb": ["NO_SPEC_LAYER", "RING3_NO_IDS"],
        "acme-keg": ["NO_CLAIMS_LAYER", "NO_SPEC_LAYER", "RING3_NO_IDS"],
        "acme-lamp": ["NO_CLAIMS_LAYER"],
        "acme-nest": ["NO_SPEC_LAYER"],
        "acme-pier": ["NO_CLAIMS_LAYER", "NO_SPEC_LAYER"],
    }


@pytest.mark.parametrize("shape", k.SHAPES, ids=[s[0] for s in k.SHAPES])
def test_c_vtrace_26_layer_words_per_shape(tmp_path, shape):
    """C-VTRACE-26 row 26a: one of the seven shapes per scratch repo: the layer words are exactly the hand-written ones."""
    slug = shape[0]
    repo = k.shape_repo(tmp_path / "repo", [shape])
    first = [f for d, _, fs in os.walk(repo) if ".git" not in d for f in fs if f.startswith(slug)]
    assert len(first) >= 1
    _c, _so, _se, doc = k.view(repo, tmp_path / "out", slug)
    assert k.gap_words(doc, k.LAYER) == _shape_expected()[slug]
    if "d" in shape[2]:  # T-COUNT: a feature with a design doc draws its three E (an empty answer cannot pass a zero)
        assert {"E-%s-01" % shape[1], "E-%s-02" % shape[1], "E-%s-03" % shape[1]} <= k.ids_in(doc)


def test_c_vtrace_26_orb_no_spec_still_draws(tmp_path):
    """C-VTRACE-26 row 26b: acme-orb: exit 0, ring 1 a hole (no R id), the nine claims on ring 0, C_NO_R for each."""
    repo = vs.build_repo(tmp_path / "repo", features=(), orb=True)
    assert not os.path.exists(os.path.join(repo, "docs/specs/acme-orb-spec.md"))
    code, _so, _se, doc = k.view(repo, tmp_path / "out", "acme-orb")
    assert code == 0
    ids = k.ids_in(doc)
    assert {i for i in ids if i.startswith("R-")} == set()
    assert {i for i in ids if i.startswith("C-")} == {"C-ORB-%02d" % n for n in range(1, 10)}
    assert k.gap_pairs(doc, ["C_NO_R"]) == [("C_NO_R", "C-ORB-%02d" % n) for n in range(1, 10)]


def test_c_vtrace_26_own_feature_no_spec_layer(tmp_path):
    """C-VTRACE-26 row 26c: a scratch copy of this feature's own design and claims under their stems, no spec: NO_SPEC_LAYER 1."""
    repo = vs.build_repo(tmp_path / "repo", features=())
    for rel in ("docs/design/v-trace-design.md", "docs/specs/v-trace-claims.md"):
        copy_own(repo, rel)
    assert not os.path.exists(os.path.join(repo, "docs/specs/v-trace-spec.md"))
    _c, _so, _se, doc = k.view(repo, tmp_path / "out", "v-trace")
    assert k.gap_words(doc, ["NO_SPEC_LAYER"]) == ["NO_SPEC_LAYER"]
    assert "E-VTRACE-01" in k.ids_in(doc)


def test_c_vtrace_26_spec_file_removes_the_word(tmp_path):
    """C-VTRACE-26 row 26d: acme-orb gets a spec file with one R header: NO_SPEC_LAYER is gone (it read 1 before)."""
    repo = vs.build_repo(tmp_path / "repo", features=(), orb=True)
    _c, _so, _se, before = k.view(repo, tmp_path / "out1", "acme-orb")
    assert k.gap_words(before, ["NO_SPEC_LAYER"]) == ["NO_SPEC_LAYER"]
    k.wr(repo, "docs/specs/acme-orb-spec.md", "# spec\n\n#### R-ORB-01 · One\n\nElements: E-ORB-01\n\n")
    _c, _so, _se, after = k.view(repo, tmp_path / "out2", "acme-orb")
    assert k.gap_words(after, ["NO_SPEC_LAYER"]) == []


@pytest.mark.parametrize("marks_state", ["missing", "empty"])
def test_c_vtrace_26_no_result_for_every_id_without_marks(tmp_path, marks_state):
    """C-VTRACE-26 row 26e: M missing (or empty): NO_RESULT count equals the id count: 3 + 3 + 6 + 9 = 21 (rings 3, 2, 1, 0)."""
    repo, out = fresh(tmp_path)
    e, r, c = own_counts(repo)
    if marks_state == "empty":
        k.wr(repo, ".truth/trace/acme-widget/marks.jsonl", "")
    else:
        assert not os.path.exists(os.path.join(repo, ".truth/trace"))
    _code, doc = run(repo, out)
    assert (e, r, c) == (3, 6, 9)
    assert len(k.gap_pairs(doc, ["NO_RESULT"])) == 2 * e + r + c == 21


def test_c_vtrace_26_demo_result_none_with_note(tmp_path):
    """C-VTRACE-26 row 26f: each E's demo result reads `none` with the note `no demo phase yet`; never a pass."""
    repo, out = fresh(tmp_path)
    _code, doc = run(repo, out)
    strings = [v for _, v in vs.walk_strings(doc)]
    assert strings.count("no demo phase yet") == 3  # OQ-11: one note per E in the JSON
    assert "pass" not in strings


# ------------------------------------------------------------------------------------------------- C-VTRACE-27
LINE_RE = re.compile(r"^gaps: (\d+) \((.*)\)$")


def test_c_vtrace_27_clean_variant_reads_gaps_zero(tmp_path):
    """C-VTRACE-27 row 27b: the clean variant: `gaps: 0 (...)` with twelve zeros, list empty, ids present."""
    repo = k.clean_variant(tmp_path / "repo")
    assert len(vs.grep_ids(os.path.join(repo, CLAIMS_REL), "C")) == 9
    _c, _so, _se, doc = k.view(repo, tmp_path / "out")
    assert len(k.ids_in(doc) & k.all_ids()) == 18  # T-COUNT: zero gaps over real ids, not over nothing
    assert doc.get("gaps") == []
    assert doc.get("gaps_line") == k.line_for({}) == (
        "gaps: 0 (R_NO_E 0, E_NO_R 0, R_NO_C 0, C_NO_R 0, C_NO_TEST 0, TEST_NO_C 0, R_NO_CHECK 0, C_NO_NAMED_TEST 0, "
        "NO_SPEC_LAYER 0, NO_CLAIMS_LAYER 0, RING3_NO_IDS 0, NO_RESULT 0)")


def test_c_vtrace_27_clean_variant_without_marks_reads_21(tmp_path):
    """C-VTRACE-27 row 27c: the same variant with no M: n 21 (NO_RESULT 21)."""
    repo = k.clean_variant(tmp_path / "repo", with_marks=False)
    assert not os.path.exists(os.path.join(repo, ".truth/trace"))
    _c, _so, _se, doc = k.view(repo, tmp_path / "out")
    assert doc.get("gaps_line") == k.line_for({"NO_RESULT": 21})
    assert len(doc["gaps"]) == 21


def _p27_a(repo):
    k.sub_in(repo, CLAIMS_REL, "Covers: R-WID-04\n\n", "")


def _p27_b(repo):
    k.sub_in(repo, SPEC_REL, "Parts count is shown\n\nElements: E-WID-01\n", "Parts count is shown\n")


def _p27_c(repo):
    os.remove(os.path.join(repo, "docs/qa/acme-widget-checks.toml"))


def _p27_d(repo):
    os.remove(os.path.join(repo, "docs/design/review/acme-widget-p01.json"))


FAULTS_27 = {
    "claim_without_covers": (_p27_a, {"R_NO_C": 1, "C_NO_R": 1}),
    "r_without_elements": (_p27_b, {"R_NO_E": 1}),
    "checks_file_gone": (_p27_c, {"R_NO_CHECK": 6}),
    "packet_gone": (_p27_d, {"RING3_NO_IDS": 1}),
}


@pytest.mark.parametrize("name", sorted(FAULTS_27))
def test_c_vtrace_27_n_equals_planted_faults(tmp_path, name):
    """C-VTRACE-27 row 27a: one planted fault on the clean variant; the line's n and every k equal the hand-written counts."""
    repo = k.clean_variant(tmp_path / "repo")
    plant, want = FAULTS_27[name]
    plant(repo)
    _c, _so, _se, doc = k.view(repo, tmp_path / "out")
    assert doc.get("gaps_line") == k.line_for(want)
    assert len(doc["gaps"]) == sum(want.values())


def test_c_vtrace_27_line_parses_and_matches_list(tmp_path):
    """C-VTRACE-27 row 27d: the default fixture (hand count 30: C_NO_TEST 1, C_NO_NAMED_TEST 1, R_NO_CHECK 6, RING3_NO_IDS 1, NO_RESULT 21);
    the line parsed by the test's own regex agrees with the list, in the fixed word order."""
    repo, out = fresh(tmp_path)
    _c, doc = run(repo, out)
    want = {"C_NO_TEST": 1, "C_NO_NAMED_TEST": 1, "R_NO_CHECK": 6, "RING3_NO_IDS": 1, "NO_RESULT": 21}
    line = doc.get("gaps_line")
    assert line == k.line_for(want)
    m = LINE_RE.match(line)
    assert m and int(m.group(1)) == 30 == len(doc["gaps"])
    parts = [p.rsplit(" ", 1) for p in m.group(2).split(", ")]
    assert [w for w, _ in parts] == k.WORDS
    for w, n in parts:
        assert int(n) == sum(1 for e in doc["gaps"] if e["word"] == w)


def test_c_vtrace_27_no_unmarked_shape_reads_zero(tmp_path):
    """C-VTRACE-27 row 27e: the seven-shape repo has no marked feature: none of the seven lines reads `gaps: 0`; every line exists."""
    repo = k.shape_repo(tmp_path / "repo")
    code, _so, _se = k.run_view(repo, "all", tmp_path / "out")
    lines = {}
    for slug, _a, _l in k.SHAPES:
        p = os.path.join(str(tmp_path / "out"), slug + ".json")
        assert os.path.isfile(p), "no JSON for " + slug
        lines[slug] = json.loads(k.rd(p)).get("gaps_line")
    assert len(lines) == 7
    for slug, ln in lines.items():
        assert isinstance(ln, str) and LINE_RE.match(ln), (slug, ln)
        assert not ln.startswith("gaps: 0 "), (slug, ln)
