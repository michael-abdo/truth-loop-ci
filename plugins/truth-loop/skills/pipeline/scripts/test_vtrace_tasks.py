"""V-trace lane `tasks`: claims C-VTRACE-31..38 (docs/specs/v-trace-claims.md section 2.7).

Cases: fixtures/known-bad-vtrace/the claim id.tasks.json (hand-written inputs and expected answers, keyed by check row).
Every test calls need_tool / need_board first, so at BASE it fails through its own assert (the thing does not exist).

Call shapes this file DEFINES (open question 11 signed 2026-12-03 "refuse at set": exit codes 0 clean, 1 findings or bad input, 2 refusal; list pages of at most 100; the claims still fix effects, never command lines, so the line shapes stay defined here):
  board tool (env TRUTH_LOOP_BOARD, a script; absent at BASE):
      <python> -I BOARD --board BD_FILE --root REPO set KEY FIELD VALUE      exit 0 stored, 2 refused (Targets, signed), nothing stored
      <python> -I BOARD --board BD_FILE --root REPO list                      stdout = one JSON object {"read_at", "items"}
      <python> -I BOARD --board BD_FILE --root REPO check                     stdout notes: `target not found <id>`, `ring mismatch`
      Ring is stored/read as the text "0".."3" ("" when unset); Targets as text ("" when unset).
  board source of the view: `--board BD_FILE` (a file in the same shape) or `--board-cmd STUB` (an executable the test writes;
      the view calls `STUB list --page N`, the stub answers {"read_at", "items" (<=100), "next_page": N|null}; every call is logged).
  view JSON, tasks part (invented names, the claims fix none): doc["tasks"] = {"marks": [{key,id,ring,step,status,heartbeat,
      age_seconds,waits_on,tag}], "strip": [{"kind":"row","key"} | {"kind":"red_no_task","id"}], "red_no_task": [ids],
      "row_words": {key: "ring mismatch"|"ring-only"|"unplaced"}, "unplaced": [keys], "ring_only": [{key,ring}]}; doc["board_read_at"];
      the note `board: none` is an exact string somewhere in the doc or a stdout line.
Marks written by hand for a fail/pass result follow C-VTRACE-10 exactly (one line, LF-ended).
"""
import json
import os
import re
import sys

import pytest

import vtrace_support as vs

LANE = "tasks"
READ_AT = "2026-12-01T10:00:00Z"
FEATS2 = ("acme-widget", "acme-gizmo")


# ------------------------------------------------------------------------------------------------ helpers
def fxcase(claim, case):
    d = vs.load_fixture(claim, LANE)
    assert case in d["cases"], "fixture %s holds no case %s" % (claim, case)
    return d["cases"][case]


def need_board():
    p = os.environ.get("TRUTH_LOOP_BOARD", "")
    assert p, "TRUTH_LOOP_BOARD is unset: the board tool with Ring and Targets does not exist (RED, never a skip)"
    assert os.path.isfile(p), "the board tool does not exist at %s (RED, never a skip)" % p
    return p


def bsh(bd, repo, *verb):
    return vs.sh([sys.executable, "-I", need_board(), "--board", str(bd), "--root", str(repo)] + list(verb), cwd=str(repo))


def board_set(bd, repo, key, field, value):
    return bsh(bd, repo, "set", key, field, value)


def board_list(bd, repo):
    code, out, err = bsh(bd, repo, "list")
    assert code == 0, "board list exited %s: %s" % (code, err[-200:])
    try:
        obj = json.loads(out)
    except ValueError:
        obj = None
    assert isinstance(obj, dict) and isinstance(obj.get("items"), list), "board list is no {read_at, items} object: %r" % out[:120]
    return obj


def by_key(lst):
    return {i["Key"]: i for i in lst["items"]}


OLD_FIELDS = ["Key", "Status", "Step", "Phase", "Progress", "Run id", "Model", "Last heartbeat", "Proof", "Waits on", "Tests", "Feature"]
PHASES = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "boxes", "loops", "rings", "task"]
STATUSES = ["queued", "running", "blocked", "STUCK", "done"]


def old_row(i):
    return {"Key": "K-%02d" % i, "Status": STATUSES[i % 5], "Step": "step-%d" % i, "Phase": PHASES[i % len(PHASES)],
            "Progress": str(i * 2), "Run id": "run-%d" % i, "Model": "model-a", "Last heartbeat": "2026-12-01T0%d:00:00Z" % (i % 9),
            "Proof": "proof-%d" % i, "Waits on": "", "Tests": "t-%d" % i, "Feature": "acme-widget"}


def tool_case(tmp_path, ring="", targets="", feats=FEATS2, n=3):
    """Fresh REPO + BD (post-field state): row K-01 holds the given Ring/Targets, the others hold none."""
    repo = vs.build_repo(tmp_path / "repo", feats)
    items = []
    for i in range(1, n + 1):
        r = old_row(i)
        r["Ring"], r["Targets"] = (ring, targets) if i == 1 else ("", "")
        items.append(r)
    bd = vs.write_board(tmp_path / "bd.json", items, READ_AT)
    return repo, bd


def refused(bd, repo, key, field, value, exit2=False):
    before = board_list(bd, repo)
    code, out, err = board_set(bd, repo, key, field, value)
    after = board_list(bd, repo)
    assert code != 0, "set %s %s %r was accepted (exit 0)" % (key, field, value)
    if exit2:  # signed OQ11 (2026-12-03): a refusal exits 2
        assert code == 2, "refused set %s %s %r exited %s, not 2" % (key, field, value, code)
    assert before == after, "a refused set changed the board"
    return out + err


def accepted(bd, repo, key, field, value):
    code, out, err = board_set(bd, repo, key, field, value)
    assert code == 0, "set %s %s %r refused: %s" % (key, field, value, (out + err)[-200:])
    return board_list(bd, repo)


def row(key, feature="acme-widget", ring="", targets="", status="running", step="build", hb=None, waits=None):
    return {"Key": key, "kind": "task", "Ring": ring, "Targets": targets, "Step": step, "Status": status,
            "Last heartbeat": hb, "Feature": feature, "Waits on": waits, "Run id": None}


def write_mark(repo, ring, id_, result, slug="acme-widget"):
    line = {"schema": "truth-trace-mark/1", "ring": ring, "id": id_, "result": result, "from": "gate-row-w1",
            "input_sha256": "a" * 64, "commit": "b" * 40, "at": "2026-12-01T09:00:00Z"}
    p = os.path.join(str(repo), ".truth", "trace", slug, "marks.jsonl")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "a", encoding="utf-8", newline="") as f:
        f.write(json.dumps(line, separators=(",", ":")) + "\n")


def vrun(repo, tmp_path, items=None, read_at=READ_AT, tag="out", board=True, extra=(), slug="acme-widget"):
    """Run TV (need_tool first) on a fresh output folder; board = a BD file written here (or none). -> (exit, doc, out_dir)."""
    vs.need_tool("tv")
    out = tmp_path / ("out-" + tag)
    bd = vs.write_board(tmp_path / ("bd-%s.json" % tag), items if items is not None else [], read_at) if board else None
    code, doc = vs.view_json(repo, out, slug, bd, extra)
    return code, doc, out


def tasks_of(doc):
    assert isinstance(doc.get("tasks"), dict), "the JSON holds no tasks part"
    return doc["tasks"]


def marks_on(doc, id_):
    return sorted(m["key"] for m in tasks_of(doc)["marks"] if m["id"] == id_)


def mark_of(doc, key, id_):
    got = [m for m in tasks_of(doc)["marks"] if m["key"] == key and m["id"] == id_]
    assert len(got) == 1, "expected one task mark %s on %s, found %d" % (key, id_, len(got))
    return got[0]


def bad_codes(doc, code):
    return [e for e in doc.get("bad_input", []) if e.get("code") == code]


def gap_lines(doc):
    return [v for _, v in vs.walk_strings(doc) if v.startswith("gaps: ")]


def widget_repo(tmp_path, feats=FEATS2):
    repo = vs.build_repo(tmp_path / "repo", feats)
    ids = vs.grep_ids(os.path.join(repo, "docs/specs/acme-widget-claims.md"), "C")
    assert len(ids) == 9 and "C-WID-01" in ids, "fixture precondition: nine claims"
    return repo


# ------------------------------------------------------------------------------------------------ C-VTRACE-31
def _join_case(tmp_path, feature):
    repo = widget_repo(tmp_path)
    return vrun(repo, tmp_path, [row("K-1", feature=feature, ring="0", targets="C-WID-01")])


def test_c_vtrace_31a_other_feature_marks_none(tmp_path):
    """C-VTRACE-31 check 31a: a row of acme-gizmo naming C-WID-01 marks nothing on acme-widget."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-31", "31a")
    code, doc, _ = _join_case(tmp_path, "acme-gizmo")
    assert marks_on(doc, "C-WID-01") == []
    assert tasks_of(doc)["marks"] == []


def test_c_vtrace_31b_same_feature_marks(tmp_path):
    """C-VTRACE-31 check 31b (T2 pair of 31a): the same row with Feature acme-widget marks C-WID-01."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-31", "31b")
    code, doc, _ = _join_case(tmp_path, "acme-widget")
    assert marks_on(doc, "C-WID-01") == ["K-1"]
    assert len(tasks_of(doc)["marks"]) == 1


@pytest.mark.parametrize("feature", ["", None, "acme", "acme-widget-pro", "ACME-WIDGET"])
def test_c_vtrace_31d_empty_or_near_feature_marks_none(tmp_path, feature):
    """C-VTRACE-31 check 31d (empty Feature) and the prefix mutant: a row with no or a near-miss Feature marks nothing."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-31", "31d")
    code, doc, _ = _join_case(tmp_path, feature)
    assert tasks_of(doc)["marks"] == []
    assert marks_on(doc, "C-WID-01") == []


def test_c_vtrace_31c_result_independent_of_board(tmp_path):
    """C-VTRACE-31 check 31c: the whole JSON with a busy board equals the JSON with an empty list after dropping tasks and board_read_at."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-31", "31c")
    repo = widget_repo(tmp_path)
    write_mark(repo, 1, "R-WID-03", "fail")
    busy = [row("K-1", ring="0", targets="C-WID-01", status="running", hb="2026-12-01T09:00:00Z"),
            row("K-2", ring="1", targets="R-WID-03", status="STUCK", hb="2026-12-01T08:00:00Z"),
            row("K-3", ring="2", targets="E-WID-01", status="done"),
            row("K-4", feature="acme-gizmo", ring="0", targets="C-WID-02"),
            row("K-5", feature="", ring="0", targets="C-WID-03"),
            row("K-6", ring="1", targets="R-WID-04", status="blocked", waits="K-2"),
            row("K-7", ring="0", targets="C-WID-04..C-WID-06", status="queued")]
    c1, d1, _ = vrun(repo, tmp_path, busy, tag="busy")
    c2, d2, _ = vrun(repo, tmp_path, [], tag="empty")
    assert len(tasks_of(d1)["marks"]) > 0, "precondition: the busy board marks ids"
    assert tasks_of(d2)["marks"] == []
    assert c1 == c2
    for d in (d1, d2):
        d.pop("tasks")
        d.pop("board_read_at")
    assert d1 == d2


# ------------------------------------------------------------------------------------------------ C-VTRACE-32
def _old_board(tmp_path):
    repo = vs.build_repo(tmp_path / "repo", FEATS2)
    items = [old_row(i) for i in range(1, 49)]
    bd = vs.write_board(tmp_path / "bd.json", items, READ_AT)
    assert len(items) == 48 and len(OLD_FIELDS) == 12
    return repo, bd


def test_c_vtrace_32a_ring_set_reads_back(tmp_path):
    """C-VTRACE-32 check 32a: set Ring 1 on one row: a list read gives 1 there and an empty Ring on the other 47."""
    need_board()
    fxcase("C-VTRACE-32", "32a")
    repo, bd = _old_board(tmp_path)
    lst = accepted(bd, repo, "K-05", "Ring", "1")
    rows = by_key(lst)
    assert len(rows) == 48
    assert rows["K-05"]["Ring"] == "1"
    others = [r["Ring"] for k, r in rows.items() if k != "K-05"]
    assert len(others) == 47 and others == [""] * 47


def test_c_vtrace_32b_targets_read_back_byte_for_byte(tmp_path):
    """C-VTRACE-32 check 32b: a valid Targets text reads back equal (range kept as written, not expanded)."""
    need_board()
    fxcase("C-VTRACE-32", "32b")
    repo, bd = _old_board(tmp_path)
    accepted(bd, repo, "K-05", "Ring", "0")
    lst = accepted(bd, repo, "K-05", "Targets", "C-WID-01..C-WID-03")
    assert by_key(lst)["K-05"]["Targets"] == "C-WID-01..C-WID-03"
    assert by_key(lst)["K-06"]["Targets"] == ""


@pytest.mark.parametrize("value", ["4", "-1", "x", "", "1.0"])
def test_c_vtrace_32c_bad_ring_refused(tmp_path, value):
    """C-VTRACE-32 check 32c: Ring takes exactly 0,1,2,3; anything else is refused and nothing is stored."""
    need_board()
    fxcase("C-VTRACE-32", "32c")
    repo, bd = _old_board(tmp_path)
    refused(bd, repo, "K-05", "Ring", value)


def test_c_vtrace_32d_old_fields_do_not_move(tmp_path):
    """C-VTRACE-32 check 32d: the 12 old fields of all 48 rows read the same before and after the two new fields are set."""
    need_board()
    fxcase("C-VTRACE-32", "32d")
    repo, bd = _old_board(tmp_path)
    before = by_key(board_list(bd, repo))
    assert len(before) == 48 and all(before[k][f] == old_row(int(k[2:]))[f] for k in before for f in OLD_FIELDS)
    accepted(bd, repo, "K-05", "Ring", "1")
    after = by_key(accepted(bd, repo, "K-06", "Ring", "2"))
    assert len(after) == 48
    cmp = [(k, f) for k in before for f in OLD_FIELDS if before[k][f] != after[k][f]]
    assert cmp == []
    assert after["K-05"]["Ring"] == "1" and after["K-06"]["Ring"] == "2"


def test_c_vtrace_32e_phase_never_feeds_ring(tmp_path):
    """C-VTRACE-32 check 32e: a row whose Phase is the word rings (and rows with Phase 1..9) read an empty Ring."""
    need_board()
    fxcase("C-VTRACE-32", "32e")
    repo, bd = _old_board(tmp_path)
    rows = by_key(board_list(bd, repo))
    assert [r["Phase"] for r in rows.values()].count("rings") > 0
    assert [r["Ring"] for r in rows.values()] == [""] * 48
    assert [r["Targets"] for r in rows.values()] == [""] * 48


# ------------------------------------------------------------------------------------------------ C-VTRACE-33
def _not_found(text):
    return re.findall(r"target not found (\S+)", text)


def test_c_vtrace_33a_missing_id_refused_and_named(tmp_path):
    """C-VTRACE-33 check 33a: R-WID-99 is refused, prints target not found R-WID-99, board unchanged."""
    need_board()
    fxcase("C-VTRACE-33", "33a")
    repo, bd = tool_case(tmp_path, ring="1")
    msg = refused(bd, repo, "K-01", "Targets", "R-WID-99", exit2=True)
    assert _not_found(msg) == ["R-WID-99"]


def test_c_vtrace_33b_every_missing_id_printed(tmp_path):
    """C-VTRACE-33 check 33b: two missing ids among a valid one: refused whole, both printed in order."""
    need_board()
    fxcase("C-VTRACE-33", "33b")
    repo, bd = tool_case(tmp_path, ring="0")
    msg = refused(bd, repo, "K-01", "Targets", "C-WID-01,C-WID-99,R-WID-99", exit2=True)
    assert _not_found(msg) == ["C-WID-99", "R-WID-99"]


@pytest.mark.parametrize("case,text", [("33c", "C-WID-01..R-WID-05"), ("33d", "C-WID-05..C-WID-01"), ("33e", "C-WID-01..C-GIZ-03"),
                                       ("33h", "C-WID-01,,C-WID-02"), ("33i", "C-WID-1"), ("33f2", "C-WID-01 ,C-WID-02")],
                         ids=["33c", "33d", "33e", "33h", "33i", "33f2"])
def test_c_vtrace_33_bad_text_refused_whole(tmp_path, case, text):
    """C-VTRACE-33 checks 33c kinds, 33d reversed, 33e areas, 33h empty item, 33i bad pattern, 33f2 space before comma: one fault each, refused whole."""
    need_board()
    fxcase("C-VTRACE-33", case)
    repo, bd = tool_case(tmp_path, ring="0")
    ids = vs.grep_ids(os.path.join(repo, "docs/specs/acme-gizmo-claims.md"), "C")
    assert "C-GIZ-03" in ids, "precondition: the other area exists, so only the grammar is at fault"
    msg = refused(bd, repo, "K-01", "Targets", text, exit2=True)
    assert _not_found(msg) == []


def test_c_vtrace_33f_good_range_stored_and_expands(tmp_path):
    """C-VTRACE-33 check 33f: C-WID-01..C-WID-03 is stored and expands to the three ids that exist (read through the view)."""
    need_board()
    vs.need_tool("tv")
    fxcase("C-VTRACE-33", "33f")
    repo, bd = tool_case(tmp_path, ring="0")
    lst = accepted(bd, repo, "K-01", "Targets", "C-WID-01..C-WID-03")
    assert by_key(lst)["K-01"]["Targets"] == "C-WID-01..C-WID-03"
    code, doc = vs.view_json(repo, tmp_path / "out", "acme-widget", bd)
    assert [marks_on(doc, "C-WID-0%d" % n) for n in (1, 2, 3, 4)] == [["K-01"], ["K-01"], ["K-01"], []]


def test_c_vtrace_33g_vanished_id_noted_and_join_dropped(tmp_path):
    """C-VTRACE-33 check 33g: a stored id whose header is deleted: check prints target not found, the view drops the join and lists unknown_target."""
    need_board()
    vs.need_tool("tv")
    fxcase("C-VTRACE-33", "33g")
    repo, bd = tool_case(tmp_path, ring="0")
    accepted(bd, repo, "K-01", "Targets", "C-WID-03")
    p = os.path.join(repo, "docs/specs/acme-widget-claims.md")
    lines = open(p, encoding="utf-8").read().split("\n")
    hdr = [l for l in lines if l.startswith("#### C-WID-03 · ")]
    assert len(hdr) == 1, "precondition: the header exists once"
    open(p, "w", encoding="utf-8").write("\n".join(l for l in lines if l not in hdr))
    code, out, err = bsh(bd, repo, "check")
    assert code == 1, "check with a vanished target exited %s, not 1 (signed OQ11: 1 = findings)" % code
    assert _not_found(out + err) == ["C-WID-03"]
    vcode, doc = vs.view_json(repo, tmp_path / "out", "acme-widget", bd)
    assert vcode == 1
    assert marks_on(doc, "C-WID-03") == []
    ents = bad_codes(doc, "unknown_target")
    assert len(ents) == 1 and ents[0]["file"] == "board"


# ------------------------------------------------------------------------------------------------ C-VTRACE-34
@pytest.mark.parametrize("case,targets,ring,ok", [
    ("34a", "C-WID-01", "1", False),
    ("34b1", "C-WID-01,R-WID-02", "0", True), ("34b2", "C-WID-01,R-WID-02", "1", False),
    ("34c1", "R-WID-02,E-WID-01", "1", True), ("34c2", "R-WID-02,E-WID-01", "2", False),
    ("34d1", "E-WID-01", "2", True), ("34d2", "E-WID-01", "3", True), ("34d3", "E-WID-01", "0", False), ("34d4", "E-WID-01", "1", False)],
    ids=["34a", "34b1", "34b2", "34c1", "34c2", "34d1", "34d2", "34d3", "34d4"])
def test_c_vtrace_34_ring_must_agree_with_target_kinds(tmp_path, case, targets, ring, ok):
    """C-VTRACE-34 checks 34a..34d: C->0, R->1, E->2 or 3; the innermost ring of a span wins; a wrong Ring reads ring mismatch (refused at set)."""
    need_board()
    fxcase("C-VTRACE-34", case[:3])
    repo, bd = tool_case(tmp_path, ring="", targets=targets)
    seed = by_key(board_list(bd, repo))["K-01"]
    assert seed["Targets"] == targets and seed["Ring"] == "", "precondition: Targets seeded, Ring empty"
    if ok:
        assert by_key(accepted(bd, repo, "K-01", "Ring", ring))["K-01"]["Ring"] == ring
    else:
        msg = refused(bd, repo, "K-01", "Ring", ring)
        assert re.findall(r"ring mismatch", msg) != []


def test_c_vtrace_34g_targets_without_ring_refused(tmp_path):
    """C-VTRACE-34 check 34g (tool side): Targets set on a row with no Ring reads ring mismatch."""
    need_board()
    fxcase("C-VTRACE-34", "34g")
    repo, bd = tool_case(tmp_path, ring="", targets="")
    msg = refused(bd, repo, "K-01", "Targets", "C-WID-01")
    assert re.findall(r"ring mismatch", msg) != []


@pytest.mark.parametrize("case,ring,targets,word", [("34e", "2", "", "ring-only"), ("34f", "", "", "unplaced"),
                                                    ("34g", "", "C-WID-01", "ring mismatch"), ("34h", "1", "C-WID-01", "ring mismatch")],
                         ids=["34e", "34f", "34g", "34h"])
def test_c_vtrace_34_view_prints_the_word_and_joins_nothing_when_bad(tmp_path, case, ring, targets, word):
    """C-VTRACE-34 checks 34e ring-only, 34f unplaced, 34g and 34h ring mismatch (view side): the word on the row, a bad place joins no id."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-34", case)
    repo = widget_repo(tmp_path)
    code, doc, _ = vrun(repo, tmp_path, [row("K-1", ring=ring, targets=targets)])
    t = tasks_of(doc)
    assert t["row_words"] == {"K-1": word}
    assert t["marks"] == []
    assert t["unplaced"] == (["K-1"] if word == "unplaced" else [])
    assert t["ring_only"] == ([{"key": "K-1", "ring": 2}] if word == "ring-only" else [])


def test_c_vtrace_34_view_good_row_joins_and_carries_no_word(tmp_path):
    """C-VTRACE-34 check 34b (T2, view side): a row C+R with Ring 0 joins both ids and carries no ring word."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-34", "34b")
    repo = widget_repo(tmp_path)
    code, doc, _ = vrun(repo, tmp_path, [row("K-1", ring="0", targets="C-WID-01,R-WID-02")])
    assert tasks_of(doc)["row_words"] == {}
    assert (marks_on(doc, "C-WID-01"), marks_on(doc, "R-WID-02")) == (["K-1"], ["K-1"])


# ------------------------------------------------------------------------------------------------ C-VTRACE-35
def _stuck_board():
    return [row("B-2", ring="1", targets="R-WID-03", status="STUCK", hb="2026-12-01T09:00:00Z"),
            row("A-1", ring="1", targets="R-WID-04", status="running", hb="2026-12-01T00:00:00Z")]


def test_c_vtrace_35a_stuck_tag_and_strip_order(tmp_path):
    """C-VTRACE-35 check 35a: tag on the STUCK row only, an old running row has none; the stuck row leads the strip; ages come from the board read."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-35", "35a")
    repo = widget_repo(tmp_path)
    code, doc, _ = vrun(repo, tmp_path, _stuck_board())
    a = mark_of(doc, "B-2", "R-WID-03")
    b = mark_of(doc, "A-1", "R-WID-04")
    assert (a["step"], a["status"], a["heartbeat"], a["age_seconds"], a["tag"]) == ("build", "STUCK", "2026-12-01T09:00:00Z", 3600, "stuck")
    assert (b["step"], b["status"], b["heartbeat"], b["age_seconds"], b["tag"]) == ("build", "running", "2026-12-01T00:00:00Z", 36000, None)
    assert doc["board_read_at"] == READ_AT
    assert tasks_of(doc)["strip"] == [{"kind": "row", "key": "B-2"}, {"kind": "row", "key": "A-1"}]


def test_c_vtrace_35b_no_read_at_no_age(tmp_path):
    """C-VTRACE-35 check 35b: a list with no read_at gives board_read_at null and no age on any mark."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-35", "35b")
    repo = widget_repo(tmp_path)
    code, doc, _ = vrun(repo, tmp_path, _stuck_board(), read_at=None)
    assert doc["board_read_at"] is None
    ms = tasks_of(doc)["marks"]
    assert len(ms) == 2 and [m["age_seconds"] for m in ms] == [None, None]


def test_c_vtrace_35c_output_never_depends_on_the_clock(tmp_path):
    """C-VTRACE-35 check 35c: run twice under a faked system clock (two instants, two zones): equal bytes (the shim patches time and datetime)."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-35", "35c")
    repo = widget_repo(tmp_path)
    bd = vs.write_board(tmp_path / "bd.json", _stuck_board(), READ_AT)
    shim = tmp_path / "shim.py"
    shim.write_text(
        "import sys, os, runpy, time, datetime as d\nF = float(sys.argv[1]); tool = sys.argv[2]; sys.argv = [tool] + sys.argv[3:]\n"
        "sys.path.insert(0, os.path.dirname(tool))\n"
        "class DT(d.datetime):\n    @classmethod\n    def now(cls, tz=None): return cls.fromtimestamp(F, tz)\n"
        "    @classmethod\n    def utcnow(cls): return cls.utcfromtimestamp(F)\n    @classmethod\n    def today(cls): return cls.fromtimestamp(F)\n"
        "d.datetime = DT\ntime.time = lambda: F\ntime.monotonic = lambda: F\n"
        "runpy.run_path(tool, run_name='__main__')\n")
    blobs = []
    for i, (fake, tz) in enumerate([("1767225600", "UTC"), ("1951000000", "Asia/Tokyo")]):
        out = tmp_path / ("out%d" % i)
        c, so, se = vs.sh([sys.executable, str(shim), fake, vs.tool_path("tv"), "--root", str(repo), "--slug", "acme-widget",
                           "--out", str(out), "--board", bd], cwd=str(repo), env={"TZ": tz, "LC_ALL": "C"})
        p = out / "acme-widget.json"
        assert p.is_file(), "no JSON under the faked clock (exit %s): %s" % (c, se[-200:])
        blobs.append(p.read_bytes())
    assert len(blobs[0]) > 0 and blobs[0] == blobs[1]
    doc = json.loads(blobs[0])
    assert mark_of(doc, "A-1", "R-WID-04")["age_seconds"] == 36000


def test_c_vtrace_35d_view_source_reads_no_clock_or_transcript(tmp_path):
    """C-VTRACE-35 check 35d (a weak grep, run only after a real run produced JSON): no time import, no now-call, no transcript path."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-35", "35d")
    repo = widget_repo(tmp_path)
    code, doc, _ = vrun(repo, tmp_path, _stuck_board())
    assert len(tasks_of(doc)["marks"]) == 2, "precondition: the view really ran and joined"
    src = open(vs.tool_path("tv"), encoding="utf-8").read()
    assert len(src) > 200
    hits = re.findall(r"^\s*import time\b|from time import|datetime\.(?:now|utcnow|today)\(|\.now\(|time\.time\(|transcript|\.claude/projects", src, re.M)
    assert hits == []


def test_c_vtrace_35e_empty_heartbeat_still_stuck(tmp_path):
    """C-VTRACE-35 check 35e: a STUCK row with an empty heartbeat still draws the tag (from Status), with no age."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-35", "35e")
    repo = widget_repo(tmp_path)
    code, doc, _ = vrun(repo, tmp_path, [row("B-2", ring="1", targets="R-WID-03", status="STUCK", hb=None)])
    m = mark_of(doc, "B-2", "R-WID-03")
    assert (m["tag"], m["heartbeat"], m["age_seconds"]) == ("stuck", None, None)


# ------------------------------------------------------------------------------------------------ C-VTRACE-36
def test_c_vtrace_36a_five_words_each_shown(tmp_path):
    """C-VTRACE-36 check 36a: one row per board status on five ids: the word shows; queued shows no heartbeat; blocked shows Waits on."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-36", "36a")
    repo = widget_repo(tmp_path)
    items = [row("K-1", ring="1", targets="R-WID-01", status="queued", hb="2026-12-01T08:00:00Z"),
             row("K-2", ring="1", targets="R-WID-02", status="running", hb="2026-12-01T09:30:00Z"),
             row("K-3", ring="1", targets="R-WID-03", status="blocked", waits="K-77"),
             row("K-4", ring="1", targets="R-WID-04", status="STUCK", hb="2026-12-01T05:00:00Z"),
             row("K-5", ring="1", targets="R-WID-05", status="done", hb="2026-12-01T09:00:00Z")]
    code, doc, _ = vrun(repo, tmp_path, items)
    ms = tasks_of(doc)["marks"]
    assert sorted((m["id"], m["status"]) for m in ms) == [("R-WID-01", "queued"), ("R-WID-02", "running"), ("R-WID-03", "blocked"),
                                                           ("R-WID-04", "STUCK"), ("R-WID-05", "done")]
    assert mark_of(doc, "K-1", "R-WID-01")["heartbeat"] is None
    assert mark_of(doc, "K-2", "R-WID-02")["heartbeat"] == "2026-12-01T09:30:00Z"
    assert mark_of(doc, "K-3", "R-WID-03")["waits_on"] == "K-77"


@pytest.mark.parametrize("status", ["planned", "late", "idle", ""])
def test_c_vtrace_36b_sixth_state_is_bad_row(tmp_path, status):
    """C-VTRACE-36 check 36b: a Status outside the five is one bad_board_row and the row joins nothing (exit 1)."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-36", "36b")
    repo = widget_repo(tmp_path)
    code, doc, _ = vrun(repo, tmp_path, [row("K-1", ring="1", targets="R-WID-01", status=status)])
    assert code == 1
    assert len(bad_codes(doc, "bad_board_row")) == 1
    assert tasks_of(doc)["marks"] == []


def _red_case(tmp_path, items, mark_id="R-WID-03", result="fail", tag="x", ring=1):
    repo = widget_repo(tmp_path)
    write_mark(repo, ring, mark_id, result)
    return vrun(repo, tmp_path, items, tag=tag)


def test_c_vtrace_36c_red_without_task(tmp_path):
    """C-VTRACE-36 check 36c: R-WID-03 fail and no row: RED_NO_TASK on it."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-36", "36c")
    code, doc, _ = _red_case(tmp_path, [])
    assert tasks_of(doc)["red_no_task"] == ["R-WID-03"]


@pytest.mark.parametrize("status", ["queued", "running", "blocked", "STUCK"])
def test_c_vtrace_36d_open_task_covers_red(tmp_path, status):
    """C-VTRACE-36 check 36d: the same red id with a queued, running, blocked or STUCK row targeting it reads no RED_NO_TASK."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-36", "36d")
    code, doc, _ = _red_case(tmp_path, [row("K-1", ring="1", targets="R-WID-03", status=status)])
    assert marks_on(doc, "R-WID-03") == ["K-1"], "precondition: the row joins"
    assert tasks_of(doc)["red_no_task"] == []


def test_c_vtrace_36e_done_does_not_cover_red(tmp_path):
    """C-VTRACE-36 check 36e: only a done row on a red id: RED_NO_TASK still reads."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-36", "36e")
    code, doc, _ = _red_case(tmp_path, [row("K-1", ring="1", targets="R-WID-03", status="done")])
    assert marks_on(doc, "R-WID-03") == ["K-1"]
    assert tasks_of(doc)["red_no_task"] == ["R-WID-03"]


@pytest.mark.parametrize("result", ["pass", "stale", "none"])
def test_c_vtrace_36f_non_red_never_red_no_task(tmp_path, result):
    """C-VTRACE-36 check 36f: pass, stale or none results with no row never read RED_NO_TASK."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-36", "36f")
    code, doc, _ = _red_case(tmp_path, [], mark_id="C-WID-01", result=result, ring=0)
    assert tasks_of(doc)["red_no_task"] == []


def test_c_vtrace_36g_red_no_task_not_in_gap_summary(tmp_path):
    """C-VTRACE-36 check 36g: the gap summary line is equal with and without a RED_NO_TASK id, and never names the word."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-36", "36g")
    for sub in ("a", "b"):
        (tmp_path / sub).mkdir()
    c1, d1, _ = _red_case(tmp_path / "a", [], tag="a")
    c2, d2, _ = _red_case(tmp_path / "b", [row("K-1", ring="1", targets="R-WID-03")], tag="b")
    assert tasks_of(d1)["red_no_task"] == ["R-WID-03"] and tasks_of(d2)["red_no_task"] == []
    g1, g2 = gap_lines(d1), gap_lines(d2)
    assert len(g1) == 1 and g1 == g2
    assert "RED_NO_TASK" not in g1[0]


def test_c_vtrace_36h_strip_order_stuck_then_red_then_rest(tmp_path):
    """C-VTRACE-36 strip order: stuck rows, then RED_NO_TASK ids, then the rest by Key."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-36", "36c")
    items = [row("A-1", ring="1", targets="R-WID-05", status="running"), row("B-2", ring="1", targets="R-WID-04", status="STUCK")]
    code, doc, _ = _red_case(tmp_path, items)
    assert tasks_of(doc)["strip"] == [{"kind": "row", "key": "B-2"}, {"kind": "red_no_task", "id": "R-WID-03"}, {"kind": "row", "key": "A-1"}]


# ------------------------------------------------------------------------------------------------ C-VTRACE-37
class StubBoard:
    """An executable board source the test writes: `list --page N`, pages of at most 100, every call logged; any other verb exits 3."""

    def __init__(self, tmp_path, items, read_at=READ_AT):
        self.log = tmp_path / "board-calls.log"
        self.data = tmp_path / "board-data.json"
        self.data.write_text(json.dumps({"read_at": read_at, "items": items}))
        self.cmd = tmp_path / "board-stub"
        self.cmd.write_text("#!%s\nimport sys, json\nlog = open(%r, 'a')\nlog.write(' '.join(sys.argv[1:]) + '\\n')\nlog.close()\n"
                            "a = sys.argv[1:]\nif a[:2] != ['list', '--page']:\n    sys.exit(3)\n"
                            "d = json.load(open(%r))\np = int(a[2])\nit = d['items'][(p - 1) * 100:p * 100]\n"
                            "print(json.dumps({'read_at': d['read_at'], 'items': it, 'next_page': p + 1 if p * 100 < len(d['items']) else None}))\n"
                            % (sys.executable, str(self.log), str(self.data)))
        os.chmod(str(self.cmd), 0o755)

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []


def _tv_stub(repo, tmp_path, stub, tag="o"):
    vs.need_tool("tv")
    out = tmp_path / ("out-" + tag)
    code, doc = vs.view_json(repo, out, "acme-widget", None, extra=["--board-cmd", str(stub.cmd)])
    return code, doc


def test_c_vtrace_37a_cycle_leaves_the_board_untouched(tmp_path):
    """C-VTRACE-37 check 37a: 48 rows; a 1000-test feature; marks writer then view: 48 items after, call log holds list calls only (gate leg: see report)."""
    vs.need_tool("tv")
    vs.need_tool("tw")
    fxcase("C-VTRACE-37", "37a")
    repo = widget_repo(tmp_path)
    big = "".join("def test_c_wid_01_big_%04d():\n    assert True\n\n" % i for i in range(1000))
    vs.write(repo, "tests/test_big.py", big)
    assert len(re.findall(r"^def test_", big, re.M)) == 1000
    items = [row("K-%02d" % i, ring="0", targets="C-WID-01") for i in range(1, 49)]
    stub = StubBoard(tmp_path, items)
    before = stub.data.read_bytes()
    cw, _, _ = vs.run_tw(repo, "acme-widget")
    assert cw in (0, 1)
    code, doc = _tv_stub(repo, tmp_path, stub)
    assert len(marks_on(doc, "C-WID-01")) == 48, "precondition: the view read the 48 rows"
    assert stub.data.read_bytes() == before
    assert json.loads(stub.data.read_text())["items"] == items and len(items) == 48
    assert stub.calls() == ["list --page 1"]


def test_c_vtrace_37b_range_row_is_one_item(tmp_path):
    """C-VTRACE-37 check 37b: two rows, one with a range of nine claims: two items, nine marks all from the one row."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-37", "37b")
    repo = widget_repo(tmp_path)
    items = [row("K-1", ring="0", targets="C-WID-01..C-WID-09"), row("K-2", ring="1", targets="R-WID-01")]
    stub = StubBoard(tmp_path, items)
    code, doc = _tv_stub(repo, tmp_path, stub)
    ids = ["C-WID-%02d" % n for n in range(1, 10)]
    assert [marks_on(doc, i) for i in ids] == [["K-1"]] * 9
    assert len([m for m in tasks_of(doc)["marks"] if m["key"] == "K-1"]) == 9
    assert len(tasks_of(doc)["marks"]) == 10
    assert len(json.loads(stub.data.read_text())["items"]) == 2


def test_c_vtrace_37c_no_per_test_rows_in_tasks(tmp_path):
    """C-VTRACE-37 check 37c: nothing under tasks is keyed by, or holds, a test id."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-37", "37c")
    repo = widget_repo(tmp_path)
    names = [n for ns in vs.TESTS.values() for n in ns]
    assert len(names) == 11
    code, doc, _ = vrun(repo, tmp_path, [row("K-1", ring="0", targets="C-WID-01..C-WID-03", status="running")])
    t = tasks_of(doc)
    assert len(t["marks"]) == 3
    hits = [p for p, v in vs.walk(t) if any(n in str(v) for n in names) or any(n in str(k) for k in p for n in names)]
    assert hits == []


# ------------------------------------------------------------------------------------------------ C-VTRACE-38
def test_c_vtrace_38a_all_pages_reach_the_join(tmp_path):
    """C-VTRACE-38 check 38a: 250 rows in three pages: rows 1, 150 and 250 each mark an id."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-38", "38a")
    repo = widget_repo(tmp_path)
    items = [row("K-%03d" % i) for i in range(1, 251)]
    for i, t in ((1, "C-WID-01"), (150, "C-WID-02"), (250, "C-WID-03")):
        items[i - 1] = row("K-%03d" % i, ring="0", targets=t)
    stub = StubBoard(tmp_path, items)
    code, doc = _tv_stub(repo, tmp_path, stub)
    assert len(items) == 250
    assert [marks_on(doc, "C-WID-0%d" % n) for n in (1, 2, 3)] == [["K-001"], ["K-150"], ["K-250"]]
    assert len(tasks_of(doc)["unplaced"]) == 247


def test_c_vtrace_38b_only_list_calls(tmp_path):
    """C-VTRACE-38 check 38b: the call log after a 250-row run holds the three page reads of list and nothing else."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-38", "38b")
    repo = widget_repo(tmp_path)
    stub = StubBoard(tmp_path, [row("K-%03d" % i, ring="0", targets="C-WID-01") for i in range(1, 251)])
    code, doc = _tv_stub(repo, tmp_path, stub)
    assert len(marks_on(doc, "C-WID-01")) == 250, "precondition: the view read every page"
    assert stub.calls() == ["list --page 1", "list --page 2", "list --page 3"]


def test_c_vtrace_38c_empty_list_ids_still_render(tmp_path):
    """C-VTRACE-38 check 38c: an empty list: exit 0, ids render, task marks empty."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-38", "38c")
    repo = widget_repo(tmp_path)
    code, doc, _ = vrun(repo, tmp_path, [])
    assert code == 0
    assert tasks_of(doc)["marks"] == []
    assert "C-WID-01" in [v for _, v in vs.walk_strings(doc)]
    assert bad_codes(doc, "bad_board_row") == []


@pytest.mark.parametrize("content", ["{this is not json", "[1, 2, 3]", ""], ids=["not-json", "list-of-ints", "empty"])
def test_c_vtrace_38d_unreadable_board_refuses(tmp_path, content):
    """C-VTRACE-38 check 38d: a board source that is garbage or not the list shape: exit 2, the output folder holds what it held."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-38", "38d")
    repo = widget_repo(tmp_path)
    bad = tmp_path / "bad.json"
    bad.write_text(content)
    out = tmp_path / "out"
    out.mkdir()
    (out / "keep.txt").write_text("keep")
    before = vs.snapshot(out)
    code, so, se = vs.run_tv(repo, "acme-widget", out, bad)
    assert code == 2
    assert vs.snapshot(out) == before == {"keep.txt": vs.sha256_bytes(b"keep")}


def test_c_vtrace_38e_no_board_is_not_a_fault(tmp_path):
    """C-VTRACE-38 check 38e: no board configured: exit 0, board_read_at null, the note board: none, no marks."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-38", "38e")
    repo = widget_repo(tmp_path)
    out = tmp_path / "out"
    code, so, se = vs.run_tv(repo, "acme-widget", out, None)
    assert code == 0
    doc = json.load(open(out / "acme-widget.json"))
    assert doc["board_read_at"] is None
    assert tasks_of(doc)["marks"] == []
    assert "board: none" in [v for _, v in vs.walk_strings(doc)] + so.splitlines()


@pytest.mark.parametrize("bad", ["missing_key", "non_object"])
def test_c_vtrace_38f_bad_row_skipped_others_used(tmp_path, bad):
    """C-VTRACE-38 check 38f: one row with no Key (or a non-object row): one bad_board_row, exit 1, the other rows still join."""
    vs.need_tool("tv")
    fxcase("C-VTRACE-38", "38f")
    repo = widget_repo(tmp_path)
    items = [row("K-1", ring="0", targets="C-WID-01"), row("K-2", ring="0", targets="C-WID-02"),
             row("K-3", ring="0", targets="C-WID-03"), row("K-4", ring="0", targets="C-WID-04")]
    if bad == "missing_key":
        del items[2]["Key"]
    else:
        items[2] = "oops"
    code, doc, _ = vrun(repo, tmp_path, items)
    assert code == 1
    assert len(bad_codes(doc, "bad_board_row")) == 1
    assert [marks_on(doc, "C-WID-0%d" % n) for n in (1, 2, 3, 4)] == [["K-1"], ["K-2"], [], ["K-4"]]
