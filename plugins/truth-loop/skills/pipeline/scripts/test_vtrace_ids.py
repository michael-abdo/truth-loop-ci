"""Lane `ids` of the V-trace tests: C-VTRACE-01..05 of docs/specs/v-trace-claims.md (the left leg).

  C-VTRACE-01  ids by kind from the feature's own headers, area read, order, titles, duplicates, stale output
  C-VTRACE-02  three citation edges, `edges` word, fenced lines, two-line blocks, dedup, pinned trail
  C-VTRACE-03  bad_input list: unknown_target, wrong_kind, loose_id, bad_map
  C-VTRACE-04  ring 3 sign-off word per E at the packet's hash
  C-VTRACE-05  stale, `no sign-off`, withdrawn, bad packet

Every test starts with need_tool('tv'), which asserts the script exists: at BASE every test reads RED through that
assert (never a skip, never an import error; the tools are loaded inside test bodies only). Expected values are
written by hand or come from this file's own regex over the fixture files (T-OWN).

Assumptions the claims leave open (all marked in the tests):
  # OQ-11  command line and exit codes of vtrace_support's docstring.
  # SHAPE  the JSON key names the claims do not fix: doc["rings"][<0..3>] is a list of {"id","title",...} entries;
           ring 3 entries carry "signoff" (yes|no|none|stale) and "packet"; doc["bad_input"] entries carry
           "file","line","code" and the id or text at fault as a string value; doc["gaps"] is [{"word","id"}];
           doc["edges"] is the word; the edge set is the list under "links" ({"from","to"} or [from,to]).
"""
import importlib.util
import json
import os
import re

import vtrace_support as V

SLUG = "acme-widget"
DESIGN = "docs/design/acme-widget-design.md"
SPEC = "docs/specs/acme-widget-spec.md"
CLAIMS = "docs/specs/acme-widget-claims.md"
MAP = "docs/specs/acme-widget-claims-map.json"
LEDGER = os.path.join(V.HERE, "ledger.py")
SKILL_CHECK = os.path.join(V.HERE, "..", "..", "design-docs", "scripts", "design_check.py")
GREEN_TOKENS = {"pass", "yes", "green", "closed", "#2e7d32", "#4caf50", "#3fb950", "#22c55e", "#16a34a"}


# ---------------------------------------------------------------------------------------------------------
# small helpers (this file's own; none asks TV for an expected value)
# ---------------------------------------------------------------------------------------------------------
def fresh(tmp_path, features=(SLUG,), orb=False):
    return V.build_repo(str(tmp_path / "repo"), features=features, orb=orb), str(tmp_path / "out")


def rd(repo, rel):
    with open(os.path.join(repo, rel), encoding="utf-8") as f:
        return f.read()


def wr(repo, rel, text):
    return V.write(repo, rel, text)


def edit(repo, rel, old, new):
    t = rd(repo, rel)
    assert t.count(old) == 1, "precondition: %r sits exactly once in %s (found %d)" % (old, rel, t.count(old))  # T-PRE
    wr(repo, rel, t.replace(old, new))


def line_of(repo, rel, text):
    ls = rd(repo, rel).split("\n")
    assert ls.count(text) == 1, "precondition: line %r sits exactly once in %s" % (text, rel)  # T-PRE
    return ls.index(text) + 1


def ring_list(doc, n):
    r = doc.get("rings")
    assert r is not None, "JSON holds no 'rings' key (SHAPE: rings -> ring number -> list of id entries)"
    got = r.get(str(n), r.get(n)) if isinstance(r, dict) else (r[n] if len(r) > n else None)
    if isinstance(got, dict):
        got = got.get("ids", got.get("items"))
    assert isinstance(got, list), "ring %d holds no list of ids (SHAPE)" % n
    return got


def eid(e):
    return e["id"] if isinstance(e, dict) else e


def ids_at(doc, n):
    return [eid(e) for e in ring_list(doc, n)]


def titles_at(doc, n):
    return {eid(e): e.get("title") for e in ring_list(doc, n)}


def bad_list(doc):
    b = doc.get("bad_input")
    assert isinstance(b, list), "JSON holds no 'bad_input' list (C-VTRACE-03)"
    return b


def bad_view(x, repo):
    f = x.get("file", "")
    f = os.path.relpath(f, repo) if os.path.isabs(f) else f
    return (f.replace(os.sep, "/"), x.get("line"), x.get("code"))


def mentions(x, s):
    return s in [v for v in x.values() if isinstance(v, str)]


def gaps(doc):
    g = doc.get("gaps")
    assert isinstance(g, list), "JSON holds no 'gaps' list (SHAPE)"
    return [(x.get("word"), x.get("id")) for x in g]


def sort_key(i):
    m = re.fullmatch(r"[ERC]-([A-Z0-9]+)-([0-9]+)", i)
    return (m.group(1), int(m.group(2)))


def strings(doc):
    return [v for _p, v in V.walk_strings(doc)]


def edge_set(doc):
    ls = doc.get("links")
    assert isinstance(ls, list) and ls, "JSON holds no non-empty edge list under 'links' (SHAPE)"
    out = []
    for x in ls:
        out.append((x["from"], x["to"]) if isinstance(x, dict) else (x[0], x[1]))
    assert len(out) == len(set(out)), "an edge appears twice: %r" % sorted(out)
    return set(out)


def cite_ids(block_lines, label):
    """This file's own reader of one citation: the line starting exactly `label` plus the lines after it up to the
    next blank line; fenced lines count for nothing."""
    out, fenced, on = [], False, False
    for ln in block_lines:
        if ln.strip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        if ln.startswith(label):
            on = True
        elif on and not ln.strip():
            break
        if on:
            out += V.STRICT_ID.findall(ln)
    return out


def own_edges(repo, slug=SLUG):
    """Edges from the test's own regex over the fixture files: R-E and C-R from the citation lines, C-file from the map."""
    edges = set()
    for rel, kind, label in (("docs/specs/%s-spec.md" % slug, "R", "Elements:"), ("docs/specs/%s-claims.md" % slug, "C", "Covers:")):
        cur, buf = None, {}
        for ln in rd(repo, rel).split("\n"):
            m = re.match(r"^#### (%s-[A-Z0-9]+-[0-9]{2,}) · " % kind, ln)
            if m:
                cur = m.group(1)
                buf[cur] = []
            elif cur:
                buf[cur].append(ln)
        for i, lines in buf.items():
            for t in cite_ids(lines, label):
                edges.add((i, t))
    with open(os.path.join(repo, "docs/specs/%s-claims-map.json" % slug), encoding="utf-8") as f:
        m = json.load(f)
    for c, ent in m["claims"].items():
        for t in ent.get("tests", []):
            edges.add((c, t))
    return edges


def lg(repo, *args):
    return V.sh([V.sys.executable, "-I", LEDGER, "--repo", repo, "--slug", SLUG] + list(args))


def skill():
    spec = importlib.util.spec_from_file_location("vt_design_check", os.path.abspath(SKILL_CHECK))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def signed(tmp_path, signers=("ann", "bo"), verdicts=None, packet=True):
    """acme-widget with a hand-written packet P-acme-widget-01 whose hashes come from the design-docs skill's own block
    hash, and ledger signoff rows written by ledger.py's own verb. verdicts: {(E, signer): yes|no}; default all yes."""
    repo, out = fresh(tmp_path)
    ds = skill()
    blocks = ds.rs_element_blocks(rd(repo, DESIGN))
    assert sorted(blocks) == ["E-WID-01", "E-WID-02", "E-WID-03"]  # T-PRE / T-COUNT: 3 E
    entries = [{"id": e, "sha256": ds.rs_block_sha(blocks[e]), "signers": list(signers)} for e in sorted(blocks)]
    pk = {"schema": "truth-design-packet/1", "id": "P-acme-widget-01", "slug": SLUG, "round": 1, "elements": entries,
          "withdrawals": []}
    if packet:
        wr(repo, "docs/design/review/acme-widget-p01.json", json.dumps(pk, indent=1, sort_keys=True) + "\n")
    assert lg(repo, "init")[0] == 0
    for e in sorted(blocks):
        for s in signers:
            v = (verdicts or {}).get((e, s), "yes")
            c, _o, er = lg(repo, "signoff", "--element", e, "--owner", s, "--decision", "D-%s" % e[-2:], "--verdict", v)
            assert c == 0, er
    return repo, out, pk, entries


def ring3(doc):
    got = {eid(e): (e.get("signoff"), e.get("packet")) for e in ring_list(doc, 3)}
    assert len(got) == 3, "ring 3 holds %d E, the fixture holds 3" % len(got)  # T-COUNT
    return got


# ---------------------------------------------------------------------------------------------------------
# C-VTRACE-01
# ---------------------------------------------------------------------------------------------------------
def want_ids(repo, slug=SLUG):
    return (V.grep_ids(os.path.join(repo, "docs/design/%s-design.md" % slug), "E"),
            V.grep_ids(os.path.join(repo, "docs/specs/%s-spec.md" % slug), "R"),
            V.grep_ids(os.path.join(repo, "docs/specs/%s-claims.md" % slug), "C"))


def test_c_vtrace_01a_widget_ids_equal_grep(tmp_path):
    """C-VTRACE-01 01a: the id sets per ring equal the test's own grep sets (3 E, 6 R, 9 C), titles byte for byte."""
    V.need_tool("tv")
    repo, out = fresh(tmp_path)
    e, r, c = want_ids(repo)
    assert (len(e), len(r), len(c)) == (3, 6, 9)  # T-COUNT, T-PRE
    code, doc = V.view_json(repo, out)
    assert code == 0
    for ring, want in ((3, e), (2, e), (1, r), (0, c)):
        assert ids_at(doc, ring) == sorted(want, key=sort_key), "ring %d ids (or their order)" % ring
        assert titles_at(doc, ring) == want, "ring %d titles" % ring


def test_c_vtrace_01b_gizmo_beside_widget(tmp_path):
    """C-VTRACE-01 01b: acme-gizmo beside acme-widget: each feature holds only its own area."""
    V.need_tool("tv")
    repo, out = fresh(tmp_path, features=(SLUG, "acme-gizmo"))
    code, _so, _se = V.run_tv(repo, "all", out)
    assert code == 0
    for slug, area in (("acme-widget", "WID"), ("acme-gizmo", "GIZ")):
        e, r, c = want_ids(repo, slug)
        assert (len(e), len(r), len(c)) == (3, 6, 9)
        with open(os.path.join(out, slug + ".json"), encoding="utf-8") as f:
            doc = json.load(f)
        got = set(ids_at(doc, 0) + ids_at(doc, 1) + ids_at(doc, 2) + ids_at(doc, 3))
        assert got == set(e) | set(r) | set(c)
        assert all("-%s-" % area in i for i in got), "an id of another area sits in %s" % slug


def test_c_vtrace_01c_order_is_numeric(tmp_path):
    """C-VTRACE-01 01c: 100 claims C-WID-90..189 added: C-WID-99 sorts before C-WID-100."""
    V.need_tool("tv")
    repo, out = fresh(tmp_path)
    extra = "".join("#### C-WID-%d · extra %d\n\nCovers: R-WID-01\n\nPredicate.\n\n" % (n, n) for n in range(90, 190))
    wr(repo, CLAIMS, rd(repo, CLAIMS) + extra)
    assert len(V.grep_ids(os.path.join(repo, CLAIMS), "C")) == 109  # T-PRE
    _code, doc = V.view_json(repo, out)
    want = ["C-WID-%02d" % n for n in range(1, 10)] + ["C-WID-%d" % n for n in range(90, 190)]
    assert ids_at(doc, 0) == want
    assert want.index("C-WID-99") < want.index("C-WID-100")


def test_c_vtrace_01d_prose_mention_is_no_id(tmp_path):
    """C-VTRACE-01 01d: a prose line names C-WID-77: not in the output."""
    V.need_tool("tv")
    repo, out = fresh(tmp_path)
    edit(repo, CLAIMS, "Predicate. Text 1.\n", "Predicate. Text 1. See also C-WID-77 for the long story.\n")
    assert "C-WID-77" not in V.grep_ids(os.path.join(repo, CLAIMS), "C")  # T-PRE: no header
    _code, doc = V.view_json(repo, out)
    assert ids_at(doc, 0) == ["C-WID-%02d" % n for n in range(1, 10)]
    assert "C-WID-77" not in [eid(e) for n in range(4) for e in ring_list(doc, n)]


def test_c_vtrace_01e_loose_spellings_are_no_id(tmp_path):
    """C-VTRACE-01 01e: headers `#### c-wid-07 · x` and `#### C-WID-7 · x`: neither appears."""
    V.need_tool("tv")
    repo, out = fresh(tmp_path)
    wr(repo, CLAIMS, rd(repo, CLAIMS) + "#### c-wid-07 · x\n\nCovers: R-WID-01\n\n#### C-WID-7 · x\n\nCovers: R-WID-01\n\n")
    assert len(V.grep_ids(os.path.join(repo, CLAIMS), "C")) == 9  # T-PRE: neither header is strict
    _code, doc = V.view_json(repo, out)
    assert ids_at(doc, 0) == ["C-WID-%02d" % n for n in range(1, 10)]
    for bad in ("c-wid-07", "C-WID-7"):
        assert bad not in [eid(e) for e in ring_list(doc, 0)]


def test_c_vtrace_01f_duplicate_header(tmp_path):
    """C-VTRACE-01 01f: C-WID-03 has two headers: one entry, one duplicate_id, exit 1."""
    V.need_tool("tv")
    repo, out = fresh(tmp_path)
    wr(repo, CLAIMS, rd(repo, CLAIMS) + "#### C-WID-03 · Status word again\n\nCovers: R-WID-03\n\n")
    assert sum(1 for ln in rd(repo, CLAIMS).split("\n") if ln.startswith("#### C-WID-03 · ")) == 2  # T-PRE
    code, doc = V.view_json(repo, out)
    assert code == 1
    assert ids_at(doc, 0).count("C-WID-03") == 1
    assert [x.get("code") for x in bad_list(doc)] == ["duplicate_id"]


def test_c_vtrace_01g_stale_output_never_feeds_next_run(tmp_path):
    """C-VTRACE-01 01g: an output folder inside the repo already holds a JSON listing C-WID-77: after the run it is gone."""
    V.need_tool("tv")
    repo = V.build_repo(str(tmp_path / "repo"))
    out = os.path.join(repo, "trace-out")
    seeded = {"slug": SLUG, "rings": {"0": [{"id": "C-WID-77", "title": "stale"}]}}
    V.write(out, SLUG + ".json", json.dumps(seeded))
    assert "C-WID-77" in rd(out, SLUG + ".json")  # T-PRE
    _code, doc = V.view_json(repo, out)
    assert "C-WID-77" not in strings(doc)
    assert ids_at(doc, 0) == ["C-WID-%02d" % n for n in range(1, 10)]


def test_c_vtrace_01h_own_staging_qa_counts(tmp_path):
    """C-VTRACE-01 01h (B_o): the plugin's own staging-qa files copied to a scratch repo: 11 E, 33 R, 48 C."""
    V.need_tool("tv")
    root = str(tmp_path / "repo")
    V.sh(["git", "init", "-q", root])
    for rel in ("docs/design/staging-qa-design.md", "docs/specs/staging-qa-spec.md", "docs/specs/staging-qa-claims.md",
                "docs/specs/staging-qa-claims-map.json"):
        with open(os.path.join(V.PLUGIN, rel), encoding="utf-8") as f:
            V.write(root, rel, f.read())
    e = V.grep_ids(os.path.join(root, "docs/design/staging-qa-design.md"), "E")
    r = V.grep_ids(os.path.join(root, "docs/specs/staging-qa-spec.md"), "R")
    c = V.grep_ids(os.path.join(root, "docs/specs/staging-qa-claims.md"), "C")
    assert (len(e), len(r), len(c)) == (11, 33, 48)  # the design's "what exists today" table
    out = str(tmp_path / "out")
    _code, doc = V.view_json(root, out, "staging-qa")
    assert set(ids_at(doc, 2)) == set(e) and set(ids_at(doc, 1)) == set(r) and set(ids_at(doc, 0)) == set(c)
    assert (len(ids_at(doc, 2)), len(ids_at(doc, 1)), len(ids_at(doc, 0))) == (11, 33, 48)


# ---------------------------------------------------------------------------------------------------------
# C-VTRACE-02
# ---------------------------------------------------------------------------------------------------------
def test_c_vtrace_02a_edges_equal_own_read(tmp_path):
    """C-VTRACE-02 02a: R-E, C-R, C-test edges equal the test's own grep and map read; `edges` is derived-by-view."""
    V.need_tool("tv")
    repo, out = fresh(tmp_path)
    want = own_edges(repo)
    assert len(want) == 6 + 9 + 9  # 6 R-E, 9 C-R, 9 C-file (C-WID-07 lists two files, C-WID-09 none: 10-1)
    _code, doc = V.view_json(repo, out)
    assert doc.get("edges") == "derived-by-view"
    assert edge_set(doc) == want


def test_c_vtrace_02b_fenced_citation_is_no_edge(tmp_path):
    """C-VTRACE-02 02b: C-WID-02 holds `Covers: R-WID-01` only inside a fence: no edge from it (R-WID-01 stays covered otherwise)."""
    V.need_tool("tv")
    repo, out = fresh(tmp_path)
    base = own_edges(repo)
    edit(repo, CLAIMS, "Covers: R-WID-02\n\nPredicate. Text 2.", "```\nCovers: R-WID-01\n```\n\nPredicate. Text 2.")
    want = base - {("C-WID-02", "R-WID-02")}
    assert own_edges(repo) == want  # T-PRE: the oracle itself reads the fence as nothing
    _code, doc = V.view_json(repo, out)
    assert edge_set(doc) == want


def test_c_vtrace_02c_two_line_covers_block(tmp_path):
    """C-VTRACE-02 02c: `Covers: R-WID-01,` then `R-WID-02` on the next line: both edges."""
    V.need_tool("tv")
    repo, out = fresh(tmp_path)
    base = own_edges(repo)
    edit(repo, CLAIMS, "Covers: R-WID-01\n\nPredicate. Text 1.", "Covers: R-WID-01,\nR-WID-02\n\nPredicate. Text 1.")
    want = base | {("C-WID-01", "R-WID-02")}
    assert own_edges(repo) == want and ("C-WID-01", "R-WID-02") not in base
    _code, doc = V.view_json(repo, out)
    assert edge_set(doc) == want


def test_c_vtrace_02d_duplicate_map_file_is_one_edge(tmp_path):
    """C-VTRACE-02 02d: a map entry that lists a test file twice: one edge."""
    V.need_tool("tv")
    repo, out = fresh(tmp_path)
    m = json.loads(rd(repo, MAP))
    m["claims"]["C-WID-01"]["tests"] = ["tests/test_a.py", "tests/test_a.py"]
    wr(repo, MAP, json.dumps(m, indent=1, sort_keys=True) + "\n")
    want = own_edges(repo)
    assert ("C-WID-01", "tests/test_a.py") in want and len(want) == 24
    _code, doc = V.view_json(repo, out)
    assert edge_set(doc) == want  # edge_set asserts no edge appears twice


def test_c_vtrace_02e_pinned_trail_wins(tmp_path):
    """C-VTRACE-02 02e (after the trail phase): link rows from the ledger's own verb put C-WID-04 under R-WID-05 while
    its Covers says R-WID-04: the output holds the R-WID-05 edge, not the R-WID-04 edge, and `edges` reads trail."""
    V.need_tool("tv")
    repo, out = fresh(tmp_path)
    assert lg(repo, "init")[0] == 0
    c, _o, er = lg(repo, "link", "--from", "claim:C-WID-04", "--to", "requirement:R-WID-05")
    assert c == 0, er
    assert ("C-WID-04", "R-WID-04") in own_edges(repo)  # T-PRE: the Covers line disagrees with the pin
    _code, doc = V.view_json(repo, out)
    assert doc.get("edges") == "trail"
    got = edge_set(doc)
    assert ("C-WID-04", "R-WID-05") in got
    assert ("C-WID-04", "R-WID-04") not in got


def test_c_vtrace_02f_staging_qa_every_c_and_r_connected(tmp_path):
    """C-VTRACE-02 B_o: staging-qa copy: every one of the 48 C sits under an R and every one of the 33 R under an E."""
    V.need_tool("tv")
    root = str(tmp_path / "repo")
    V.sh(["git", "init", "-q", root])
    for rel in ("docs/design/staging-qa-design.md", "docs/specs/staging-qa-spec.md", "docs/specs/staging-qa-claims.md",
                "docs/specs/staging-qa-claims-map.json"):
        with open(os.path.join(V.PLUGIN, rel), encoding="utf-8") as f:
            V.write(root, rel, f.read())
    want = own_edges(root, "staging-qa")
    cs = {a for a, b in want if a.startswith("C-") and b.startswith("R-")}
    rs = {a for a, b in want if a.startswith("R-") and b.startswith("E-")}
    assert len(cs) == 48 and len(rs) == 33
    _code, doc = V.view_json(root, str(tmp_path / "out"), "staging-qa")
    got = edge_set(doc)
    assert {a for a, b in got if a.startswith("C-") and b.startswith("R-")} == cs
    assert {a for a, b in got if a.startswith("R-") and b.startswith("E-")} == rs


# ---------------------------------------------------------------------------------------------------------
# C-VTRACE-03
# ---------------------------------------------------------------------------------------------------------
def _bad_case(tmp_path, rel, old, new, fault_text_line):
    repo, out = fresh(tmp_path)
    edit(repo, rel, old, new)
    n = line_of(repo, rel, fault_text_line)
    c, doc = V.view_json(repo, out)
    return repo, c, doc, n


def test_c_vtrace_03a_unknown_target(tmp_path):
    """C-VTRACE-03 03a: `Covers: R-WID-99`: unknown_target, no edge, claim reads C_NO_R, exit 1."""
    V.need_tool("tv")
    repo, c, doc, n = _bad_case(tmp_path, CLAIMS, "Covers: R-WID-02\n\nPredicate. Text 2.", "Covers: R-WID-99\n\nPredicate. Text 2.", "Covers: R-WID-99")
    assert c == 1
    bl = bad_list(doc)
    assert [bad_view(x, repo) for x in bl] == [(CLAIMS, n, "unknown_target")] and mentions(bl[0], "R-WID-99")
    assert not [e for e in edge_set(doc) if e[0] == "C-WID-02" and e[1].startswith("R-")]
    assert ("C_NO_R", "C-WID-02") in gaps(doc)


def test_c_vtrace_03b_wrong_kind(tmp_path):
    """C-VTRACE-03 03b: an `Elements:` line citing C-WID-01: wrong_kind."""
    V.need_tool("tv")
    repo, out = fresh(tmp_path)
    t = rd(repo, SPEC).replace("#### R-WID-02 · Parts count is shown\n\nElements: E-WID-01", "#### R-WID-02 · Parts count is shown\n\nElements: C-WID-01")
    assert t != rd(repo, SPEC)  # T-PRE
    wr(repo, SPEC, t)
    n = line_of(repo, SPEC, "Elements: C-WID-01")
    code, doc = V.view_json(repo, out)
    bl = bad_list(doc)
    assert code == 1
    assert [bad_view(x, repo) for x in bl] == [(SPEC, n, "wrong_kind")] and mentions(bl[0], "C-WID-01")
    assert ("C-WID-01", "R-WID-02") not in edge_set(doc) and ("R-WID-02", "C-WID-01") not in edge_set(doc)


def test_c_vtrace_03c_loose_id(tmp_path):
    """C-VTRACE-03 03c: `Covers: R-wid-02`: loose_id."""
    V.need_tool("tv")
    repo, c, doc, n = _bad_case(tmp_path, CLAIMS, "Covers: R-WID-02\n\nPredicate. Text 2.", "Covers: R-wid-02\n\nPredicate. Text 2.", "Covers: R-wid-02")
    bl = bad_list(doc)
    assert c == 1
    assert [bad_view(x, repo) for x in bl] == [(CLAIMS, n, "loose_id")] and mentions(bl[0], "R-wid-02")


def test_c_vtrace_03d_bad_map(tmp_path):
    """C-VTRACE-03 03d: a claims map entry with no `tests` key: bad_map, the claim reads C_NO_TEST."""
    V.need_tool("tv")
    repo, out = fresh(tmp_path)
    m = json.loads(rd(repo, MAP))
    # C-WID-08 has no named test in any file (its map file holds only live_* tests), so one pool of test names leaves it no member (claim 17).
    del m["claims"]["C-WID-08"]["tests"]
    assert "tests" not in m["claims"]["C-WID-08"]  # T-PRE
    wr(repo, MAP, json.dumps(m, indent=1, sort_keys=True) + "\n")
    code, doc = V.view_json(repo, out)
    bl = bad_list(doc)
    assert code == 1
    assert [(x.get("file"), x.get("code")) for x in bl] == [(MAP, "bad_map")]
    assert ("C_NO_TEST", "C-WID-08") in gaps(doc)
    assert ("C_NO_NAMED_TEST", "C-WID-08") not in gaps(doc)


def test_c_vtrace_03e_three_bad_lines_and_clean_twin(tmp_path):
    """C-VTRACE-03 03e: three bad lines in one file: three entries, every other id present; the clean fixture holds none."""
    V.need_tool("tv")
    clean, out0 = fresh(tmp_path / "clean")
    code0, doc0 = V.view_json(clean, out0)
    assert code0 == 0 and bad_list(doc0) == []  # T4: the clean run
    repo, out = fresh(tmp_path / "dirty")
    edit(repo, CLAIMS, "Covers: R-WID-01\n\nPredicate. Text 1.", "Covers: R-WID-99\n\nPredicate. Text 1.")
    edit(repo, CLAIMS, "Covers: R-WID-02\n\nPredicate. Text 2.", "Covers: R-WID-98\n\nPredicate. Text 2.")
    edit(repo, CLAIMS, "Covers: R-WID-03\n\nPredicate. Text 3.", "Covers: C-WID-01\n\nPredicate. Text 3.")
    want = [(CLAIMS, line_of(repo, CLAIMS, t), c) for t, c in (("Covers: R-WID-99", "unknown_target"),
            ("Covers: R-WID-98", "unknown_target"), ("Covers: C-WID-01", "wrong_kind"))]
    code, doc = V.view_json(repo, out)
    assert code == 1
    assert [bad_view(x, repo) for x in bad_list(doc)] == want
    assert ids_at(doc, 0) == ["C-WID-%02d" % n for n in range(1, 10)] and len(ids_at(doc, 1)) == 6 and len(ids_at(doc, 2)) == 3


# ---------------------------------------------------------------------------------------------------------
# C-VTRACE-04 / 05  (packet and ledger rows: hash from the design-docs skill's own block hash, rows from ledger.py)
# ---------------------------------------------------------------------------------------------------------
def test_c_vtrace_04a_all_yes(tmp_path):
    """C-VTRACE-04 04a: all six rows yes: each E reads yes at the packet's id."""
    V.need_tool("tv")
    repo, out, _pk, _e = signed(tmp_path)
    code, doc = V.view_json(repo, out)
    assert code == 0
    assert ring3(doc) == {e: ("yes", "P-acme-widget-01") for e in ("E-WID-01", "E-WID-02", "E-WID-03")}


def test_c_vtrace_04b_later_no_wins(tmp_path):
    """C-VTRACE-04 04b: one signer's latest row for E-WID-02 is no after an earlier yes: E-WID-02 reads no, the others yes."""
    V.need_tool("tv")
    repo, out, _pk, _e = signed(tmp_path)
    assert lg(repo, "signoff", "--element", "E-WID-02", "--owner", "ann", "--decision", "D-02b", "--verdict", "no")[0] == 0
    _code, doc = V.view_json(repo, out)
    assert ring3(doc) == {"E-WID-01": ("yes", "P-acme-widget-01"), "E-WID-02": ("no", "P-acme-widget-01"),
                          "E-WID-03": ("yes", "P-acme-widget-01")}


def test_c_vtrace_04c_missing_signer_row_is_none(tmp_path):
    """C-VTRACE-04 04c: one signer has no row for E-WID-03: none."""
    V.need_tool("tv")
    repo, out = fresh(tmp_path)
    ds = skill()
    blocks = ds.rs_element_blocks(rd(repo, DESIGN))
    pk = {"schema": "truth-design-packet/1", "id": "P-acme-widget-01", "slug": SLUG, "round": 1, "withdrawals": [],
          "elements": [{"id": e, "sha256": ds.rs_block_sha(blocks[e]), "signers": ["ann", "bo"]} for e in sorted(blocks)]}
    wr(repo, "docs/design/review/acme-widget-p01.json", json.dumps(pk, indent=1) + "\n")
    assert lg(repo, "init")[0] == 0
    for e in sorted(blocks):
        for s in ("ann", "bo"):
            if (e, s) != ("E-WID-03", "bo"):  # the one missing row
                assert lg(repo, "signoff", "--element", e, "--owner", s, "--decision", "D", "--verdict", "yes")[0] == 0
    _code, doc = V.view_json(repo, out)
    assert ring3(doc) == {"E-WID-01": ("yes", "P-acme-widget-01"), "E-WID-02": ("yes", "P-acme-widget-01"),
                          "E-WID-03": ("none", "P-acme-widget-01")}


def test_c_vtrace_04d_reopen_row_turns_no(tmp_path):
    """C-VTRACE-04 04d: both signers yes, then a later `reopened` row says no (the reopen-scan row): E-WID-01 reads no."""
    V.need_tool("tv")
    repo, out, _pk, _e = signed(tmp_path)
    assert lg(repo, "signoff", "--element", "E-WID-01", "--owner", "reopened", "--decision", "D-01:reopened", "--verdict", "no")[0] == 0
    _code, doc = V.view_json(repo, out)
    assert ring3(doc) == {"E-WID-01": ("no", "P-acme-widget-01"), "E-WID-02": ("yes", "P-acme-widget-01"),
                          "E-WID-03": ("yes", "P-acme-widget-01")}


def test_c_vtrace_04e_no_new_id_kind_or_link_kind(tmp_path):
    """C-VTRACE-04 04e: no S- id and no sign-off link kind anywhere in the output."""
    V.need_tool("tv")
    repo, out, _pk, _e = signed(tmp_path)
    _code, doc = V.view_json(repo, out)
    ss = strings(doc)
    assert len(ss) > 20  # T-COUNT: the walk saw the document
    s_id = re.compile(r"(?<![A-Za-z0-9_-])S-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])")
    assert [s for s in ss if s_id.search(s)] == []
    kinds = [v for p, v in V.walk(doc) if p and p[-1] in ("kind", "link_kind") and isinstance(v, str)]
    assert [k for k in kinds if k.lower() in ("signoff", "sign-off", "stakeholder", "statement")] == []


def test_c_vtrace_04f_empty_signers_read_none(tmp_path):
    """C-VTRACE-04 04f: an entry with an empty signers list reads none, never a vacuous yes."""
    V.need_tool("tv")
    repo, out, pk, _e = signed(tmp_path, signers=())
    assert all(e["signers"] == [] for e in pk["elements"]) and len(pk["elements"]) == 3  # T-PRE
    _code, doc = V.view_json(repo, out)
    assert {k: v[0] for k, v in ring3(doc).items()} == {"E-WID-01": "none", "E-WID-02": "none", "E-WID-03": "none"}


def _p02_after_edit(repo, pk, entries):
    """Edit E-WID-01, release p02 holding the edited block's hash (the skill's own block hash), then restore the p01 bytes.
    No reopen-scan runs, so the ledger's latest row for E-WID-01 stays yes. Returns the p01 bytes of the design file."""
    ds = skill()
    before = rd(repo, DESIGN)
    edit(repo, DESIGN, "Body of element 1.", "Body of element 1!")
    blocks2 = ds.rs_element_blocks(rd(repo, DESIGN))
    h2 = ds.rs_block_sha(blocks2["E-WID-01"])
    assert h2 != entries[0]["sha256"]  # T-PRE: p02 holds other bytes for E-WID-01
    e2 = [dict(entries[0], sha256=h2)] + entries[1:]
    p2 = dict(pk, id="P-acme-widget-02", round=2, elements=e2)
    wr(repo, "docs/design/review/acme-widget-p02.json", json.dumps(p2, indent=1, sort_keys=True) + "\n")
    wr(repo, DESIGN, before)
    assert rd(repo, DESIGN) == before  # T-PRE: the p01 bytes sit on disk again
    return before


def test_c_vtrace_04g_older_packet_matching_bytes_stands(tmp_path):
    """C-VTRACE-04 04g: sign p01, edit E-WID-01, release p02, restore the p01 bytes: E-WID-01 reads yes at p01, never stale; one more byte change: stale."""
    V.need_tool("tv")
    repo, out, pk, entries = signed(tmp_path)
    _p02_after_edit(repo, pk, entries)
    _code, doc = V.view_json(repo, out)
    # claim 04: the latest packet whose entry for E holds the bytes on disk. p02 repeats the p01 entries for E-WID-02 and E-WID-03 (so p02 is the latest match);
    # only E-WID-01 differs in p02, so it stands on p01.
    assert ring3(doc) == {"E-WID-01": ("yes", "P-acme-widget-01"), "E-WID-02": ("yes", "P-acme-widget-02"), "E-WID-03": ("yes", "P-acme-widget-02")}
    edit(repo, DESIGN, "Body of element 1.", "Body of element 1?")
    _code2, doc2 = V.view_json(repo, str(tmp_path / "out2"))
    assert {k: v[0] for k, v in ring3(doc2).items()} == {"E-WID-01": "stale", "E-WID-02": "yes", "E-WID-03": "yes"}


def test_c_vtrace_04h_two_yes_one_missing_row_is_none(tmp_path):
    """C-VTRACE-04 04h: three signers, two say yes, the third has no row for E-WID-03: none (all must say yes; a majority never counts)."""
    V.need_tool("tv")
    repo, out = fresh(tmp_path)
    ds = skill()
    blocks = ds.rs_element_blocks(rd(repo, DESIGN))
    pk = {"schema": "truth-design-packet/1", "id": "P-acme-widget-01", "slug": SLUG, "round": 1, "withdrawals": [],
          "elements": [{"id": e, "sha256": ds.rs_block_sha(blocks[e]), "signers": ["ann", "bo", "cy"]} for e in sorted(blocks)]}
    wr(repo, "docs/design/review/acme-widget-p01.json", json.dumps(pk, indent=1) + "\n")
    assert lg(repo, "init")[0] == 0
    for e in sorted(blocks):
        for s in ("ann", "bo", "cy"):
            if (e, s) != ("E-WID-03", "cy"):  # the one missing row
                assert lg(repo, "signoff", "--element", e, "--owner", s, "--decision", "D", "--verdict", "yes")[0] == 0
    _code, doc = V.view_json(repo, out)
    assert ring3(doc) == {"E-WID-01": ("yes", "P-acme-widget-01"), "E-WID-02": ("yes", "P-acme-widget-01"),
                          "E-WID-03": ("none", "P-acme-widget-01")}


def test_c_vtrace_04i_withdrawn_beats_signed_entry(tmp_path):
    """C-VTRACE-04 04i: the latest packet still lists E-WID-03 (bytes match, signers all yes) AND withdraws it: E-WID-03 reads none, never yes."""
    V.need_tool("tv")
    repo, out, pk, entries = signed(tmp_path)
    p2 = dict(pk, id="P-acme-widget-02", round=2, elements=entries, withdrawals=[dict(entries[2], withdraw=True, decision="D-03")])
    wr(repo, "docs/design/review/acme-widget-p02.json", json.dumps(p2, indent=1, sort_keys=True) + "\n")
    _code, doc = V.view_json(repo, out)
    assert ring3(doc) == {"E-WID-01": ("yes", "P-acme-widget-02"), "E-WID-02": ("yes", "P-acme-widget-02"),
                          "E-WID-03": ("none", None)}


def test_c_vtrace_04j_signers_come_from_the_entry_not_the_packet(tmp_path):
    """C-VTRACE-04 04j: only ann has rows; E-WID-01 and E-WID-02 list [ann], E-WID-03 lists [ann, bo]: the first two yes, E-WID-03 none (bo has no row)."""
    V.need_tool("tv")
    repo, out, pk, entries = signed(tmp_path, signers=("ann",))
    es = [dict(entries[0], signers=["ann"]), dict(entries[1], signers=["ann"]), dict(entries[2], signers=["ann", "bo"])]
    wr(repo, "docs/design/review/acme-widget-p01.json", json.dumps(dict(pk, elements=es), indent=1, sort_keys=True) + "\n")
    _code, doc = V.view_json(repo, out)
    assert ring3(doc) == {"E-WID-01": ("yes", "P-acme-widget-01"), "E-WID-02": ("yes", "P-acme-widget-01"),
                          "E-WID-03": ("none", "P-acme-widget-01")}


def test_c_vtrace_05a_edited_block_is_stale(tmp_path):
    """C-VTRACE-05 05a: one byte of E-WID-01's block changed after signing: E-WID-01 reads stale, the other two yes."""
    V.need_tool("tv")
    repo, out, _pk, _e = signed(tmp_path)
    edit(repo, DESIGN, "Body of element 1.", "Body of element 1!")
    _code, doc = V.view_json(repo, out)
    assert {k: v[0] for k, v in ring3(doc).items()} == {"E-WID-01": "stale", "E-WID-02": "yes", "E-WID-03": "yes"}


def test_c_vtrace_05b_no_packet_reads_no_signoff(tmp_path):
    """C-VTRACE-05 05b: the packet deleted (ledger rows stay): rung reads `no sign-off`, each E none, RING3_NO_IDS once, no green."""
    V.need_tool("tv")
    repo, out, _pk, _e = signed(tmp_path, packet=False)
    assert not os.path.exists(os.path.join(repo, "docs/design/review"))  # T-PRE
    _code, doc = V.view_json(repo, out)
    assert {k: v[0] for k, v in ring3(doc).items()} == {"E-WID-01": "none", "E-WID-02": "none", "E-WID-03": "none"}
    assert "no sign-off" in strings(doc)
    assert [g for g in gaps(doc) if g[0] == "RING3_NO_IDS"].__len__() == 1
    seen = [v for _p, v in V.walk(ring_list(doc, 3)) if isinstance(v, str)]
    assert len(seen) >= 6  # T-COUNT: the walk read the three entries
    assert [s for s in seen if s.lower() in GREEN_TOKENS] == []


def test_c_vtrace_05c_withdrawn_element_reads_none(tmp_path):
    """C-VTRACE-05 05c: a later packet lists E-WID-03 under withdrawals (the skill's own entry shape): E-WID-03 reads none."""
    V.need_tool("tv")
    repo, out, pk, entries = signed(tmp_path)
    p2 = dict(pk, id="P-acme-widget-02", round=2, elements=entries[:2],
              withdrawals=[dict(entries[2], withdraw=True, decision="D-03")])
    wr(repo, "docs/design/review/acme-widget-p02.json", json.dumps(p2, indent=1, sort_keys=True) + "\n")
    _code, doc = V.view_json(repo, out)
    got = ring3(doc)
    assert got["E-WID-03"][0] == "none"
    assert {k: v for k, v in got.items() if k != "E-WID-03"} == {"E-WID-01": ("yes", "P-acme-widget-02"),
                                                                 "E-WID-02": ("yes", "P-acme-widget-02")}


def test_c_vtrace_05d_empty_packet_is_bad_packet(tmp_path):
    """C-VTRACE-05 05d: a packet file holding {}: bad_packet, exit 1, the elements it would have held read none."""
    V.need_tool("tv")
    repo, out, _pk, _e = signed(tmp_path)
    wr(repo, "docs/design/review/acme-widget-p01.json", "{}\n")
    code, doc = V.view_json(repo, out)
    assert code == 1
    assert [x.get("code") for x in bad_list(doc)] == ["bad_packet"]
    assert {k: v[0] for k, v in ring3(doc).items()} == {"E-WID-01": "none", "E-WID-02": "none", "E-WID-03": "none"}


def test_c_vtrace_05e_stale_only_when_no_packet_holds_the_bytes(tmp_path):
    """C-VTRACE-05 05e: the 04g fixture after a further byte change reads stale (two packets hold E, none holds the bytes); the p01 bytes restored: not stale."""
    V.need_tool("tv")
    repo, out, pk, entries = signed(tmp_path)
    before = _p02_after_edit(repo, pk, entries)
    edit(repo, DESIGN, "Body of element 1.", "Body of element 1?")
    _code, doc = V.view_json(repo, out)
    assert {k: v[0] for k, v in ring3(doc).items()} == {"E-WID-01": "stale", "E-WID-02": "yes", "E-WID-03": "yes"}
    wr(repo, DESIGN, before)
    _code2, doc2 = V.view_json(repo, str(tmp_path / "out2"))
    assert ring3(doc2)["E-WID-01"][0] != "stale"
