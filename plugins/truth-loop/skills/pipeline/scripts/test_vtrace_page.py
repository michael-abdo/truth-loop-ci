"""V-trace lane `page`: C-VTRACE-43 to 47 (the TRACE block, the no-data page, the V tab, the drill-downs, drafts and issues).

Every test starts by calling need_page_gen() / need_tool('tv') so that at BASE it fails through its own assert.

CALL SHAPE OF PG (open question 13 signed 2026-12-03 as "page generator": the outside page generator that rewrites STATUS also writes TRACE; the claims fix no command line, so this shape stays defined here, FLAGGED):
    python -I $TRUTH_LOOP_PAGE_GEN --page PAGE [--trace-dir DIR] [--backup-dir BK]
  exit 0 rendered or skipped, 2 refusal. No --trace-dir: PAGE untouched, stdout holds the one line
  `trace: skipped (no trace data)`. Backups go as files under BK (the test names its own name-free check: exactly one file).
  DIR holds one <slug>.json per feature (the JSON shape below). The markers are the pair in vtrace_support.

JSON SHAPE the page is fed (hand-written here; open question 11 signed 2026-12-03 but fixes no JSON shape for TV's page feed, so it stays FLAGGED):
  {slug, board_read_at, gap_line, rings:[{ring, kind, gap: WORD|null, ids:[{id, title, result, history:[{position, result, at}] (file order),
   parents:[..], children:[..], tasks:[{Key, Step, Status}], gaps:[WORD]}]}], strip:[{label, kind}] (already in strip order)}
PAGE CONTRACT the tests read (data attributes; OQ 13 signed 2026-12-03 names who writes TRACE, not the markup, so FLAGGED stays; a builder may differ only by changing this file's SEL list):
  row data-trace-row=<slug> holding data-trace-ring=<0..3> (text with `k/n`), data-trace-gaps, data-trace-stuck > data-trace-stuck-item,
  data-trace-board-read; chips are elements with class chip-pass|chip-stale|chip-fail|chip-none or slot-hole, text = the word;
  per id: data-trace-id=<ID> holding data-trace-title, -parent, -child, -history (document order), -task, -gap.
BD for claim 47: the board file of vtrace_support (--board BD); 47c alone uses a stub board command (see there; OQ 11 signed 2026-12-03 fixes pages of at most 100 but no command line, FLAGGED stays).
"""
import html
import json
import os
import re
import sys
from html.parser import HTMLParser

import vtrace_support as vs
from vtrace_support import PAGE_BEGIN, PAGE_END, page_text, need_page_gen, need_tool, load_fixture, sh, snapshot

LANE = "page"
OUTSIDE_STATUS = '{"status":"ok"}'
SKIP_LINE = "trace: skipped (no trace data)"
GAP_WORDS = ["R_NO_E", "E_NO_R", "R_NO_C", "C_NO_R", "C_NO_TEST", "TEST_NO_C", "R_NO_CHECK", "C_NO_NAMED_TEST",
             "NO_SPEC_LAYER", "NO_CLAIMS_LAYER", "RING3_NO_IDS", "NO_RESULT"]


# ------------------------------------------------------------------------------------------------ PG driving
def pg_run(page, trace_dir=None, backup_dir=None):
    argv = [sys.executable, "-I", need_page_gen(), "--page", str(page)]
    if trace_dir is not None:
        argv += ["--trace-dir", str(trace_dir)]
    if backup_dir is not None:
        argv += ["--backup-dir", str(backup_dir)]
    return sh(argv, cwd=os.path.dirname(str(page)))


def rd(p):
    with open(str(p), "rb") as f:
        return f.read().decode("utf-8")


def wr(p, text):
    os.makedirs(os.path.dirname(str(p)), exist_ok=True)
    with open(str(p), "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return str(p)


def stage(tmp, docs, text=None):
    """Fresh scratch: page, json dir, backup dir path. Returns (page, jdir, bk)."""
    page = wr(os.path.join(str(tmp), "site", "pipeline.html"), text if text is not None else three_tab_page())
    jdir = os.path.join(str(tmp), "trace")
    os.makedirs(jdir)
    for d in docs:
        wr(os.path.join(jdir, d["slug"] + ".json"), json.dumps(d, indent=1, sort_keys=True) + "\n")
    return page, jdir, os.path.join(str(tmp), "bk")


def three_tab_page(**kw):
    t = page_text(**kw)
    return t.replace("</body>", '<section id="tab-c">tab c</section>\n</body>')


def slices(text):
    """The test's own byte slicing by its own known offsets: (prefix through the begin marker, suffix from the end marker)."""
    assert text.count(PAGE_BEGIN) == 1 and text.count(PAGE_END) == 1, "precondition: one marker pair"
    a = text.index(PAGE_BEGIN) + len(PAGE_BEGIN)
    b = text.index(PAGE_END)
    assert a <= b
    return text[:a], text[b:]


def block_docs(text):
    """Every JSON object holding a `slug` key found in the block (raw text, else unescaped), in order of appearance."""
    a = text.index(PAGE_BEGIN) + len(PAGE_BEGIN)
    b = text.rindex(PAGE_END)
    body = text[a:b]
    for cand in (body, html.unescape(body)):
        out, i, dec = [], 0, json.JSONDecoder()
        while True:
            i = cand.find("{", i)
            if i < 0:
                break
            try:
                o, j = dec.raw_decode(cand, i)
            except ValueError:
                i += 1
                continue
            if isinstance(o, dict) and "slug" in o:
                out.append(o)
            i = j
        if out:
            return out
    return []


# ------------------------------------------------------------------------------------------------ hand-written feature docs
WID_E = vs.E_TITLES
WID_R = vs.R_TITLES
WID_C = vs.C_TITLES
RES_C = ["pass", "pass", "pass", "pass", "fail", "stale", "none", "none", "none"]  # 4/9
RES_R = ["pass", "pass", "fail", "stale", "none", "none"]                          # 2/6
RES_E = ["pass", "fail", "none"]                                                    # 1/3
RES_E3 = ["none", "none", "none"]                                                   # 0/3


def idrec(i, title, result, history=(), parents=(), children=(), tasks=(), gaps=()):
    return {"id": i, "title": title, "result": result, "history": list(history), "parents": list(parents),
            "children": list(children), "tasks": list(tasks), "gaps": list(gaps)}


def widget_doc(strip=(), board_read_at="2026-03-05T12:00:00Z", gap_line=None, extra_c=None, title_c1=None):
    cs = []
    for n in range(1, 10):
        cid = "C-WID-%02d" % n
        h = []
        if cid == "C-WID-03":  # file order pass, fail, none; the `at` stamps run backwards (T4 of 46b)
            h = [{"position": 1, "result": "pass", "at": "2026-03-09T00:00:00Z"},
                 {"position": 2, "result": "fail", "at": "2026-03-08T00:00:00Z"},
                 {"position": 3, "result": "none", "at": "2026-03-07T00:00:00Z"}]
        tasks = [{"Key": "WID-5", "Step": "build", "Status": "running"}] if n == 5 else []
        kids = list(vs.MAP_TESTS[n])
        gaps = ["C_NO_TEST"] if n == 9 else (["C_NO_NAMED_TEST"] if n == 8 else [])
        cs.append(idrec(cid, WID_C[n], RES_C[n - 1], h, ["R-WID-%02d" % vs.C_TO_R[n]], kids, tasks, gaps))
    rs = [idrec("R-WID-%02d" % n, WID_R[n], RES_R[n - 1], parents=["E-WID-%02d" % vs.R_TO_E[n]]) for n in range(1, 7)]
    es = [idrec("E-WID-%02d" % n, WID_E[n], RES_E[n - 1]) for n in range(1, 4)]
    e3 = [idrec("E-WID-%02d" % n, WID_E[n], RES_E3[n - 1]) for n in range(1, 4)]
    return {"slug": "acme-widget", "board_read_at": board_read_at,
            "gap_line": gap_line or load_gap("acme-widget"), "strip": list(strip),
            "rings": [{"ring": 0, "kind": "C", "gap": None, "ids": cs}, {"ring": 1, "kind": "R", "gap": None, "ids": rs},
                      {"ring": 2, "kind": "E", "gap": None, "ids": es}, {"ring": 3, "kind": "E", "gap": None, "ids": e3}]}


_GAP = {}


def load_gap(slug):
    if not _GAP:
        _GAP.update(load_fixture("C-VTRACE-45", LANE)["cases"]["45d"]["gap_lines"])
    return _GAP[slug]


def small_doc(slug, area, c_res, e_res, e3_res, r_gap, r_res=(), gap_ring2=None, gap_ring3=None, title="Thing"):
    def ids(kind, res):
        return [idrec("%s-%s-%02d" % (kind, area, k + 1), "%s %s %d" % (title, kind, k + 1), r) for k, r in enumerate(res)]
    return {"slug": slug, "board_read_at": None, "gap_line": load_gap(slug), "strip": [],
            "rings": [{"ring": 0, "kind": "C", "gap": None, "ids": ids("C", c_res)},
                      {"ring": 1, "kind": "R", "gap": r_gap, "ids": ids("R", r_res)},
                      {"ring": 2, "kind": "E", "gap": gap_ring2, "ids": ids("E", e_res)},
                      {"ring": 3, "kind": "E", "gap": gap_ring3, "ids": ids("E", e3_res)}]}


def orb_doc():
    return small_doc("acme-orb", "ORB", ["pass", "none"], ["pass", "none"], ["none", "none"], "NO_SPEC_LAYER")


def gizmo_doc():  # claims, no design doc: rings 2 and 3 empty
    return small_doc("acme-gizmo", "GIZ", ["pass", "none"], [], [], "NO_SPEC_LAYER", gap_ring2="E_NO_R", gap_ring3="RING3_NO_IDS")


def mini_doc(slug, title="A thing"):
    d = small_doc(slug, "WID", ["pass"], ["pass"], ["none"], None, ["pass"], title=title)
    d["gap_line"] = "gaps: 0 (R_NO_E 0, E_NO_R 0, R_NO_C 0, C_NO_R 0, C_NO_TEST 0, TEST_NO_C 0, R_NO_CHECK 0, C_NO_NAMED_TEST 0, " \
                    "NO_SPEC_LAYER 0, NO_CLAIMS_LAYER 0, RING3_NO_IDS 0, NO_RESULT 0)"
    return d


# ------------------------------------------------------------------------------------------------ html walker (the test's own)
VOID = {"br", "img", "meta", "link", "input", "hr", "area", "base", "col", "source", "wbr"}


class N:
    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.kids, self.parent = tag, dict(attrs), [], parent

    def text(self):
        return "".join(k if isinstance(k, str) else k.text() for k in self.kids)

    def classes(self):
        return set((self.attrs.get("class") or "").split())


class P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = N("#root", [], None)
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        n = N(tag, attrs, self.cur)
        self.cur.kids.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.cur.kids.append(N(tag, attrs, self.cur))

    def handle_endtag(self, tag):
        c = self.cur
        while c is not None and c.tag != tag:
            c = c.parent
        if c is not None and c.parent is not None:
            self.cur = c.parent

    def handle_data(self, data):
        self.cur.kids.append(data)


def dom(text):
    p = P()
    p.feed(text)
    p.close()
    return p.root


def allnodes(n):
    for k in n.kids:
        if isinstance(k, N):
            yield k
            yield from allnodes(k)


def attr_nodes(root, name, value=None):
    return [n for n in allnodes(root) if name in n.attrs and (value is None or n.attrs[name] == value)]


def squash(s):
    return re.sub(r"\s+", " ", s).strip()


def render(tmp, docs, text=None):
    page, jdir, bk = stage(tmp, docs, text)
    code, so, se = pg_run(page, jdir, bk)
    assert code == 0, "PG exit %s, stderr %r" % (code, se[-200:])
    return page, jdir, bk, rd(page)


# ------------------------------------------------------------------------------------------------ C-VTRACE-43
def test_c_vtrace_43a_outside_bytes_equal(tmp_path):
    """C-VTRACE-43 check 43a: the bytes outside the two markers (STATUS block, three tabs) equal their values before."""
    fx = load_fixture("C-VTRACE-43", LANE)["cases"]["43a"]
    docs = [widget_doc(), gizmo_doc()]
    assert [d["slug"] for d in docs][::-1] == fx["block_order"]  # T-PRE: the fixture is fed in reverse slug order
    old = three_tab_page()
    pre, suf = slices(old)
    assert "<!-- STATUS:BEGIN -->" in pre and OUTSIDE_STATUS in pre and len(pre) > 0 and len(suf) > 0
    assert all(t in pre + suf for t in ("tab a", "tab b", "tab c"))
    page, jdir, bk, new = render(tmp_path, docs, old)
    npre, nsuf = slices(new)
    assert npre == pre, "bytes before the begin marker changed"
    assert nsuf == suf, "bytes after the end marker changed"
    assert new != old, "nothing was rendered into the block"


def test_c_vtrace_43b_backup_complete_and_first(tmp_path):
    """C-VTRACE-43 check 43b: the backup holds the full old bytes and its mtime is not later than PAGE's."""
    old = three_tab_page()
    page, jdir, bk = stage(tmp_path, [mini_doc("acme-widget")], old)
    assert rd(page) == old and not os.path.exists(bk)
    code, so, se = pg_run(page, jdir, bk)
    assert code == 0, "PG exit %s: %r" % (code, se[-200:])
    files = [os.path.join(d, f) for d, _, fs in os.walk(bk) for f in fs] if os.path.isdir(bk) else []
    assert len(files) == 1, "expected exactly one backup file under the backup folder, got %d" % len(files)
    assert rd(files[0]) == old, "backup is not the full old page"
    assert rd(page) != old
    assert os.stat(files[0]).st_mtime_ns <= os.stat(page).st_mtime_ns, "backup is newer than the edited page"


def test_c_vtrace_43c_failed_backup_leaves_page(tmp_path):
    """C-VTRACE-43 check 43c: a backup that cannot be written: exit 2, PAGE equal to before (backup path is a regular file)."""
    old = three_tab_page()
    page, jdir, bk = stage(tmp_path, [mini_doc("acme-widget")], old)
    wr(bk, "a file where the backup folder should be")
    before = snapshot(os.path.dirname(page))
    code, so, se = pg_run(page, jdir, bk)
    assert code == 2, "expected exit 2 for an unwritable backup, got %s" % code
    assert rd(page) == old, "PAGE changed after a failed backup"
    assert snapshot(os.path.dirname(page)) == before


def _marker_fault(tmp_path, text, name):
    page, jdir, bk = stage(tmp_path, [mini_doc("acme-widget")], text)
    assert rd(page) == text
    code, so, se = pg_run(page, jdir, bk)
    assert code == 2, "%s: expected exit 2, got %s" % (name, code)
    assert rd(page) == text, "%s: PAGE changed on a refusal" % name


def test_c_vtrace_43d_missing_end_marker(tmp_path):
    """C-VTRACE-43 check 43d: no end marker: exit 2, PAGE unchanged."""
    t = three_tab_page().replace(PAGE_END, "")
    assert t.count(PAGE_BEGIN) == 1 and t.count(PAGE_END) == 0
    _marker_fault(tmp_path, t, "43d")


def test_c_vtrace_43e_two_start_markers(tmp_path):
    """C-VTRACE-43 check 43e: two start markers: exit 2, PAGE unchanged."""
    t = three_tab_page().replace(PAGE_BEGIN, PAGE_BEGIN + "\n" + PAGE_BEGIN)
    assert t.count(PAGE_BEGIN) == 2 and t.count(PAGE_END) == 1
    _marker_fault(tmp_path, t, "43e")


def test_c_vtrace_43f_end_before_start(tmp_path):
    """C-VTRACE-43 check 43f: end marker before start marker: exit 2, PAGE unchanged."""
    t = three_tab_page().replace(PAGE_BEGIN, "@@B@@").replace(PAGE_END, PAGE_BEGIN).replace("@@B@@", PAGE_END)
    assert t.index(PAGE_END) < t.index(PAGE_BEGIN) and t.count(PAGE_BEGIN) == 1 and t.count(PAGE_END) == 1
    _marker_fault(tmp_path, t, "43f")


def test_c_vtrace_43g_hand_edit_vanishes(tmp_path):
    """C-VTRACE-43 check 43g: text typed inside the block is gone after the render; the rest equal; the block is generated."""
    fx = load_fixture("C-VTRACE-43", LANE)["cases"]["43g"]
    old = three_tab_page(trace_body=fx["typed_text"])
    pre, suf = slices(old)
    assert fx["typed_text"] in old
    docs = [widget_doc(), gizmo_doc()]
    page, jdir, bk, new = render(tmp_path, docs, old)
    assert fx["typed_text"] not in new
    assert slices(new) == (pre, suf)
    got = block_docs(new)
    assert len(got) == 2 and len(got) > 0, "the block holds %d feature entries" % len(got)  # T-COUNT


def test_c_vtrace_43b2_block_holds_each_feature_sorted(tmp_path):
    """C-VTRACE-43 predicate (b): the block holds each feature's JSON, one entry per feature, sorted by slug (whole documents equal)."""
    docs = [widget_doc(), orb_doc(), gizmo_doc()]
    page, jdir, bk, new = render(tmp_path, docs)
    want = sorted(docs, key=lambda d: d["slug"])
    assert [d["slug"] for d in want] == ["acme-gizmo", "acme-orb", "acme-widget"]
    assert block_docs(new) == want  # OQ-13: the block form is open; the JSON documents inside are not


def test_c_vtrace_43h_render_twice_same_bytes(tmp_path):
    """C-VTRACE-43 check 43h: two renders from the same JSON write the same bytes."""
    docs = [widget_doc(), gizmo_doc()]
    page, jdir, bk, first = render(tmp_path, docs)
    assert first != three_tab_page() and len(block_docs(first)) == 2
    code, so, se = pg_run(page, jdir, os.path.join(str(tmp_path), "bk2"))
    assert code == 0, se[-200:]
    assert rd(page) == first, "the second render changed the bytes"


def test_c_vtrace_43i_marker_text_in_feature_never_ends_block(tmp_path):
    """C-VTRACE-43 check 43i: a feature whose id title holds the end marker text: still exactly one marker pair; outside equal."""
    fx = load_fixture("C-VTRACE-43", LANE)["cases"]["43i"]
    assert fx["title_holds"] == PAGE_END
    d = mini_doc("acme-widget", title="bad " + PAGE_END + " title")
    assert PAGE_END in json.dumps(d)  # T-PRE: the fault is in the input
    old = three_tab_page()
    pre, suf = slices(old)
    page, jdir, bk, new = render(tmp_path, [d], old)
    assert new.count(PAGE_BEGIN) == fx["begin_markers"] and new.count(PAGE_END) == fx["end_markers"], \
        "marker text leaked: %d begin, %d end" % (new.count(PAGE_BEGIN), new.count(PAGE_END))
    assert slices(new) == (pre, suf)
    assert block_docs(new) == [d]


# ------------------------------------------------------------------------------------------------ C-VTRACE-44
def _stat(p):
    s = os.stat(p)
    return rd(p), s.st_size, s.st_mtime_ns


@__import__("pytest").mark.parametrize("with_markers", [True, False])
def test_c_vtrace_44a_no_argument_page_untouched(tmp_path, with_markers):
    """C-VTRACE-44 check 44a: no argument: bytes, size and mtime equal; no new file; one skipped line; exit 0."""
    fx = load_fixture("C-VTRACE-44", LANE)["cases"]["44a"]
    assert fx["line"] == SKIP_LINE
    page = wr(os.path.join(str(tmp_path), "site", "pipeline.html"), three_tab_page(with_trace=with_markers))
    os.utime(page, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))
    before, files = _stat(page), sorted(os.listdir(os.path.dirname(page)))
    assert files == ["pipeline.html"]
    code, so, se = pg_run(page)
    assert code == 0, "exit %s, %r" % (code, se[-200:])
    assert [l for l in so.splitlines() if l.startswith("trace:")] == [SKIP_LINE], "stdout %r" % so[-200:]
    assert _stat(page) == before
    assert sorted(os.listdir(os.path.dirname(page))) == files, "a file appeared beside the page"


def test_c_vtrace_44b_status_equals_recorded_base(tmp_path):
    """C-VTRACE-44 check 44b: the STATUS output equals the recorded BASE output (hand-written bytes; no BASE generator survives: FLAGGED, the signatures of 2026-12-03 do not change that)."""
    fx = load_fixture("C-VTRACE-44", LANE)["cases"]["44b"]
    recorded = ("<html><body>\n<!-- STATUS:BEGIN -->\n%s\n<!-- STATUS:END -->\n<section id=\"tab-a\">tab a</section>\n"
                "</body></html>\n") % fx["recorded_base_page_status"]
    page = wr(os.path.join(str(tmp_path), "site", "pipeline.html"), recorded)
    code, so, se = pg_run(page)
    assert code == 0, se[-200:]
    assert [l for l in so.splitlines() if l.startswith("trace:")] == [SKIP_LINE]
    assert rd(page) == recorded, "STATUS or other bytes differ from the recorded BASE page"


def test_c_vtrace_44c_empty_folder_no_features(tmp_path):
    """C-VTRACE-44 check 44c: an empty JSON folder: zero features, the text `no features`, no green token."""
    page, jdir, bk = stage(tmp_path, [], three_tab_page())
    assert os.listdir(jdir) == []
    old = rd(page)
    code, so, se = pg_run(page, jdir, bk)
    assert code == 0, "exit %s %r" % (code, se[-200:])
    new = rd(page)
    assert new != old, "nothing was written for an empty folder"
    assert slices(new)[0] == slices(old)[0]
    a, b = new.index(PAGE_BEGIN), new.index(PAGE_END)
    block = new[a:b]
    assert block_docs(new) == []
    assert "no features" in squash(dom(block).text())
    assert not attr_nodes(dom(new), "data-trace-row")
    green = [n for n in allnodes(dom(block)) if "chip-pass" in n.classes() or "green" in (n.attrs.get("class") or "") + (n.attrs.get("style") or "")]
    assert green == [], "a green element sits on an empty folder"


def test_c_vtrace_44d_missing_folder_exit_2(tmp_path):
    """C-VTRACE-44 check 44d: a missing folder: exit 2, PAGE equal."""
    page, jdir, bk = stage(tmp_path, [], three_tab_page())
    missing = os.path.join(str(tmp_path), "no-such-folder")
    assert not os.path.exists(missing)
    before = _stat(page)
    code, so, se = pg_run(page, missing, bk)
    assert code == 2, "expected exit 2, got %s" % code
    assert _stat(page) == before


# ------------------------------------------------------------------------------------------------ C-VTRACE-45
def _three(tmp_path, widget=None):
    page, jdir, bk, new = render(tmp_path, [widget or widget_doc(), orb_doc(), gizmo_doc()])
    root = dom(new)
    rows = attr_nodes(root, "data-trace-row")
    return new, root, rows


def _ring(row, n):
    cells = [c for c in allnodes(row) if c.attrs.get("data-trace-ring") == str(n)]
    assert len(cells) == 1, "ring %s cells in row: %d" % (n, len(cells))
    return cells[0]


def test_c_vtrace_45a_rows_sorted_with_counts(tmp_path):
    """C-VTRACE-45 check 45a: three features (one no spec layer, one no design doc): three sorted rows, hand-written counts."""
    fx = load_fixture("C-VTRACE-45", LANE)["cases"]["45a"]
    assert [RES_C.count("pass"), len(RES_C), RES_R.count("pass"), len(RES_R), RES_E.count("pass"), len(RES_E)] == [4, 9, 2, 6, 1, 3]
    new, root, rows = _three(tmp_path)
    assert [r.attrs["data-trace-row"] for r in rows] == fx["rows"], "rows %s" % [r.attrs["data-trace-row"] for r in rows]
    assert len(rows) == 3
    for r in rows:
        slug = r.attrs["data-trace-row"]
        for ring in "0123":
            t = squash(_ring(r, ring).text())
            want = fx["counts"][slug][ring]
            assert re.findall(r"\b\d+/\d+\b", t) == [want], "%s ring %s reads %r, want %s" % (slug, ring, t, want)


def test_c_vtrace_45b_no_spec_layer_hole(tmp_path):
    """C-VTRACE-45 check 45b: acme-orb shows a hole slot on ring 1 carrying NO_SPEC_LAYER; 0/0 never reads pass."""
    fx = load_fixture("C-VTRACE-45", LANE)["cases"]["45b"]
    new, root, rows = _three(tmp_path)
    orb = [r for r in rows if r.attrs["data-trace-row"] == fx["slug"]]
    assert len(orb) == 1
    cell = _ring(orb[0], fx["ring"])
    holes = [n for n in allnodes(cell) if "slot-hole" in n.classes()]
    assert len(holes) == 1 and fx["hole_word"] in holes[0].text(), "hole slots %d" % len(holes)
    assert "0/0" in squash(cell.text()) and "pass" not in re.findall(r"[a-z]+", cell.text())


def test_c_vtrace_45c_stuck_row_first(tmp_path):
    """C-VTRACE-45 check 45c: BD with one STUCK row: its entry is first in the strip, then RED_NO_TASK, then the rest."""
    fx = load_fixture("C-VTRACE-45", LANE)["cases"]["45c"]
    # the doc's strip is already in TV's order; its key order disagrees with a sort by key (WID-9 before WID-2)
    strip = [{"label": "WID-9 STUCK", "kind": "stuck"}, {"label": "R-WID-03 RED_NO_TASK", "kind": "red_no_task"},
             {"label": "WID-2 running", "kind": "task"}]
    new, root, rows = _three(tmp_path, widget_doc(strip=strip))
    row = [r for r in rows if r.attrs["data-trace-row"] == fx["slug"]][0]
    st = attr_nodes(row, "data-trace-stuck")
    assert len(st) == 1
    items = [squash(n.text()) for n in attr_nodes(st[0], "data-trace-stuck-item")]
    assert len(items) == 3, items
    keys = [re.search(r"(WID-\d|R-WID-\d\d)", t).group(1) for t in items]
    assert keys == fx["strip_order"], keys


def test_c_vtrace_45d_gap_line_equal_to_json(tmp_path):
    """C-VTRACE-45 check 45d: the gap line on the page equals the JSON's, per feature, as a string."""
    fx = load_fixture("C-VTRACE-45", LANE)["cases"]["45d"]["gap_lines"]
    new, root, rows = _three(tmp_path)
    assert len(rows) == 3
    for r in rows:
        slug = r.attrs["data-trace-row"]
        g = attr_nodes(r, "data-trace-gaps")
        assert len(g) == 1
        assert squash(g[0].text()) == fx[slug], "%s gap line %r" % (slug, squash(g[0].text()))


def test_c_vtrace_45e_chip_table_and_no_green_off_pass(tmp_path):
    """C-VTRACE-45 check 45e: every (class, word) pair is in the chip table; green sits only where the word is pass."""
    table = load_fixture("C-VTRACE-45", LANE)["cases"]["45e"]["chip_table"]
    cls_to_word = {v: k for k, v in table.items() if k != "hole"}
    new, root, rows = _three(tmp_path)
    seen = {c: 0 for c in list(cls_to_word) + ["slot-hole"]}
    for r in rows:
        for n in allnodes(r):
            cl = n.classes()
            hit = [c for c in cl if c in seen]
            for c in hit:
                seen[c] += 1
                if c == "slot-hole":
                    assert any(w in n.text() for w in GAP_WORDS), "hole with no gap word: %r" % n.text()
                else:
                    assert squash(n.text()) == cls_to_word[c], "chip %s reads %r" % (c, n.text())
            greenish = "chip-pass" in cl or "green" in ((n.attrs.get("class") or "") + (n.attrs.get("style") or "")).lower()
            if greenish:
                assert squash(n.text()) == "pass", "green on %r (class %s)" % (n.text(), sorted(cl))
    assert all(v > 0 for v in seen.values()), "chip classes never drawn: %s" % seen  # T-COUNT, the negative direction needs all five


def test_c_vtrace_45f_board_read_time_unknown(tmp_path):
    """C-VTRACE-45 check 45f: board_read_at absent: `board read time unknown` on the page; present: the time itself."""
    fx = load_fixture("C-VTRACE-45", LANE)["cases"]["45f"]
    unknown = widget_doc(board_read_at=None)
    assert unknown["board_read_at"] is fx["board_read_at"]
    new, root, rows = _three(tmp_path, unknown)
    row = [r for r in rows if r.attrs["data-trace-row"] == "acme-widget"][0]
    b = attr_nodes(row, "data-trace-board-read")
    assert len(b) == 1 and fx["text"] in squash(b[0].text())
    # pair: a known time reads as itself (T2, the text is not constant)
    import tempfile
    with tempfile.TemporaryDirectory(dir=str(tmp_path)) as t2:
        new2, root2, rows2 = _three(t2, widget_doc(board_read_at="2026-03-05T12:00:00Z"))
    row2 = [r for r in rows2 if r.attrs["data-trace-row"] == "acme-widget"][0]
    t = squash(attr_nodes(row2, "data-trace-board-read")[0].text())
    assert "2026-03-05T12:00:00Z" in t and fx["text"] not in t


# ------------------------------------------------------------------------------------------------ C-VTRACE-46
def _wid(tmp_path):
    page, jdir, bk, new = render(tmp_path, [widget_doc()])
    return page, jdir, new, dom(new)


def _idnode(root, i):
    ns = attr_nodes(root, "data-trace-id", i)
    assert len(ns) == 1, "%s drill-down nodes for %s" % (len(ns), i)
    return ns[0]


def test_c_vtrace_46a_titles(tmp_path):
    """C-VTRACE-46 check 46a: each id of acme-widget shows its hand-written title (18 ids per ring 0, 1, 2 and 3 entries)."""
    fx = load_fixture("C-VTRACE-46", LANE)["cases"]["46a"]["titles"]
    page, jdir, new, root = _wid(tmp_path)
    want = {}
    for n, t in vs.C_TITLES.items():
        want["C-WID-%02d" % n] = t
    for n, t in vs.R_TITLES.items():
        want["R-WID-%02d" % n] = t
    for n, t in vs.E_TITLES.items():
        want["E-WID-%02d" % n] = t
    assert len(want) == 18 and all(want[k] == v for k, v in fx.items())
    for i, t in want.items():
        nodes = attr_nodes(root, "data-trace-id", i)
        assert len(nodes) >= 1, "no drill-down for " + i
        titles = [squash(x.text()) for n in nodes for x in allnodes(n) if "data-trace-title" in x.attrs]
        assert t in titles, "%s titles %s" % (i, titles)


def test_c_vtrace_46b_history_latest_first_by_position(tmp_path):
    """C-VTRACE-46 check 46b: marks pass, fail, none in file order (at stamps backwards) show none, fail, pass."""
    fx = load_fixture("C-VTRACE-46", LANE)["cases"]["46b"]
    d = widget_doc()
    h = [x for r in d["rings"] for i in r["ids"] if i["id"] == fx["id"] for x in i["history"]]
    assert [x["result"] for x in h] == fx["file_order"] and [x["at"] for x in h] == sorted((x["at"] for x in h), reverse=True)
    page, jdir, bk, new = render(tmp_path, [d])
    node = _idnode(dom(new), fx["id"])
    shown = [squash(x.text()) for x in allnodes(node) if "data-trace-history" in x.attrs]
    assert [s for s in shown] != [] and len(shown) == 3, shown
    words = [re.search(r"\b(pass|fail|none|stale)\b", s).group(1) for s in shown]
    assert words == fx["shown"], words


def test_c_vtrace_46c_parents_and_children(tmp_path):
    """C-VTRACE-46 check 46c: one claim shows its R as parent and its test files as children, equal to the hand-written edges."""
    fx = load_fixture("C-VTRACE-46", LANE)["cases"]["46c"]
    page, jdir, new, root = _wid(tmp_path)
    node = _idnode(root, fx["id"])
    par = [squash(x.text()) for x in allnodes(node) if "data-trace-parent" in x.attrs]
    kid = [squash(x.text()) for x in allnodes(node) if "data-trace-child" in x.attrs]
    assert par == fx["parents"] and kid == fx["children"], (par, kid)


def test_c_vtrace_46d_task_row(tmp_path):
    """C-VTRACE-46 check 46d: a claim with one task row shows the row's Step and Status."""
    fx = load_fixture("C-VTRACE-46", LANE)["cases"]["46d"]
    page, jdir, new, root = _wid(tmp_path)
    node = _idnode(root, fx["id"])
    tasks = [squash(x.text()) for x in allnodes(node) if "data-trace-task" in x.attrs]
    assert len(tasks) == 1, tasks
    for w in (fx["task"]["Key"], fx["task"]["Step"], fx["task"]["Status"]):
        assert w in tasks[0].split(), "%r missing from %r" % (w, tasks[0])


def test_c_vtrace_46e_no_outside_references(tmp_path):
    """C-VTRACE-46 check 46e: zero absolute URLs, zero fetch/XHR, no src/href to another place; the other tabs read as before."""
    old = three_tab_page()
    pre, suf = slices(old)
    page, jdir, bk, new = render(tmp_path, [widget_doc(), orb_doc()], old)
    assert len(new) > len(old) and slices(new) == (pre, suf)
    assert re.findall(r"https?://|(?<![A-Za-z0-9])//[A-Za-z0-9]|\bfetch\s*\(|XMLHttpRequest|@import|<link\b", new) == []
    refs = [(n.tag, k, v) for n in allnodes(dom(new)) for k, v in n.attrs.items() if k in ("src", "href", "action", "data") and not str(v).startswith("#")]
    assert refs == [], refs
    assert len(attr_nodes(dom(new), "data-trace-id")) > 0  # T-COUNT: the scan ran over a page that holds ids


def _facts(text):
    root = dom(text)
    out = []
    for n in attr_nodes(root, "data-trace-id"):
        out.append((n.attrs["data-trace-id"], tuple(squash(x.text()) for x in allnodes(n) if any(a.startswith("data-trace-") and a != "data-trace-id" for a in x.attrs))))
    return out


def test_c_vtrace_46f_page_needs_nothing_outside(tmp_path):
    """C-VTRACE-46 check 46f: delete the JSON folder after the render: the page text and its drill-down facts equal the text before."""
    import shutil
    page, jdir, new, root = _wid(tmp_path)
    before, facts = rd(page), _facts(rd(page))
    assert len(facts) >= 18 and any("Parts list in order" in " ".join(f[1]) for f in facts)
    shutil.rmtree(jdir)
    assert not os.path.exists(jdir)
    assert rd(page) == before and _facts(rd(page)) == facts


# ------------------------------------------------------------------------------------------------ C-VTRACE-47
DRAFT_FIELDS = dict(ring=1, targets=("R-WID-03",), step="build", status="running", heartbeat="2026-03-05T11:00:00Z", feature="acme-widget")


def _bd(path, rows, with_parent=None):
    items = []
    for key, kind in rows:
        it = vs.board_item(key, kind=kind, ring=DRAFT_FIELDS["ring"], targets=DRAFT_FIELDS["targets"], step=DRAFT_FIELDS["step"],
                           status=DRAFT_FIELDS["status"], heartbeat=DRAFT_FIELDS["heartbeat"], feature=DRAFT_FIELDS["feature"])
        if with_parent and key in with_parent:
            it["parent"] = with_parent[key]
        items.append(it)
    return vs.write_board(path, items, read_at="2026-03-05T12:00:00Z")


def _marks(doc, keys):
    """The task marks: the entries of the view's tasks part (`doc["tasks"]["marks"]`, field `key`, as the tasks lane defines it) whose key is one of the hand-written board keys (T-OWN)."""
    marks = doc.get("tasks", {}).get("marks", []) if isinstance(doc.get("tasks"), dict) else []
    return [(("tasks", "marks", i), m) for i, m in enumerate(marks) if isinstance(m, dict) and m.get("key") in keys]


def _strip(m):
    return {k: v for k, v in m.items() if k not in ("key", "kind", "item_kind", "parent")}


def _tv(tmp, name, rows, parent=None):
    repo = vs.build_repo(os.path.join(str(tmp), name, "repo"))
    bd = _bd(os.path.join(str(tmp), name, "bd.json"), rows, parent)
    code, doc = vs.view_json(repo, os.path.join(str(tmp), name, "out"), board=bd)
    return code, doc, repo, bd


def test_c_vtrace_47a_drafts_and_issues_mark_alike(tmp_path):
    """C-VTRACE-47 check 47a: two drafts and two issues with equal fields: four task marks, equal except key and kind."""
    fx = load_fixture("C-VTRACE-47", LANE)["cases"]["47a"]
    rows = sorted(fx["rows"].items())
    assert len(rows) == 4 and sorted(set(fx["rows"].values())) == ["draft", "issue"]
    code, doc, repo, bd = _tv(tmp_path, "a", rows)
    ms = _marks(doc, set(fx["rows"]))
    assert len(ms) == fx["marks"], "found %d task marks, want %d" % (len(ms), fx["marks"])
    first = _strip(ms[0][1])
    assert first != {} and all(_strip(m) == first for _, m in ms), "marks differ beyond key and kind"
    assert sorted(m["key"] for _, m in ms) == sorted(fx["rows"])


def test_c_vtrace_47b_converted_row_keeps_joining(tmp_path):
    """C-VTRACE-47 check 47b: the same row as a draft, then as an issue: the same marks (Ring and Targets kept)."""
    fx = load_fixture("C-VTRACE-47", LANE)["cases"]["47b"]
    res = []
    for kind in fx["as"]:
        code, doc, repo, bd = _tv(tmp_path, kind, [(fx["row"], kind)])
        ms = _marks(doc, {fx["row"]})
        assert len(ms) == fx["marks_each"], "%s: %d marks" % (kind, len(ms))
        res.append(_strip(ms[0][1]))
    assert res[0] != {} and res[0] == res[1]


def test_c_vtrace_47c_one_list_call_only(tmp_path):
    """C-VTRACE-47 check 47c: BD's call log holds exactly one call, the list (stub board command; OQ 11 signed 2026-12-03 for list pages of at most 100, the call line stays assumed: FLAGGED)."""
    fx = load_fixture("C-VTRACE-47", LANE)["cases"]["47c"]
    need_tool("tv")
    repo = vs.build_repo(os.path.join(str(tmp_path), "repo"))
    bd = _bd(os.path.join(str(tmp_path), "bd.json"), [("WID-D1", "draft"), ("WID-I1", "issue")])
    log = bd + ".calls"
    stub = wr(os.path.join(str(tmp_path), "board_stub.py"),
              "#!%s\nimport json, sys\nlog = %r\nwith open(log, 'a') as f:\n    f.write((sys.argv[1] if len(sys.argv) > 1 else '') + '\\n')\n"
              "if len(sys.argv) > 1 and sys.argv[1] == 'list':\n    print(open(%r).read())\n" % (sys.executable, log, bd))
    os.chmod(stub, 0o755)
    out = os.path.join(str(tmp_path), "out")
    code, so, se = vs.sh([sys.executable, "-I", vs.tool_path("tv"), "--root", repo, "--slug", "acme-widget", "--out", out, "--board-cmd", stub],
                         cwd=repo, env={"TRUTH_LOOP_BOARD_LOG": log})
    assert os.path.isfile(log), "the stub board was never called (exit %s, stderr %r)" % (code, se[-200:])
    calls = [l for l in rd(log).splitlines() if l]
    assert calls == fx["log"], "board calls: %s" % calls


def test_c_vtrace_47d_parent_key_never_read(tmp_path):
    """C-VTRACE-47 check 47d: issue rows carry a `parent` key: the whole JSON is the same with the keys removed."""
    fx = load_fixture("C-VTRACE-47", LANE)["cases"]["47d"]
    rows = sorted(load_fixture("C-VTRACE-47", LANE)["cases"]["47a"]["rows"].items())
    assert len(fx["parent_keys"]) == 2
    code1, with_p, repo1, bd1 = _tv(tmp_path, "withp", rows, parent=fx["parent_keys"])
    assert all("parent" in it for it in json.load(open(bd1))["items"] if it["Key"] in fx["parent_keys"])  # T-PRE
    code2, without, repo2, bd2 = _tv(tmp_path, "nop", rows)
    assert len(_marks(with_p, {k for k, _ in rows})) == 4  # T-COUNT: the marks exist, so equality compares something
    assert with_p == without, "output moved with the parent keys"
