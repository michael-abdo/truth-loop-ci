"""Lane `view`: C-VTRACE-39 .. C-VTRACE-42 (docs/specs/v-trace-claims.md, section 2.8).

Every test reaches need_tool('tv') (through run_view) so at BASE it fails through its own assert: trace_view.py does not exist.
Assumed shapes (open question 11 signed 2026-12-03, but it fixes no flag or JSON key names, so these stay assumed): `--board FILE` carries the BD json; BD's call log is any file beside it (the
whole BD folder is snapshotted); JSON key `bad_input` (list of {file,line,code,text}); stdout of `view all` holds one line per slug.
Fixtures: fixtures/known-bad-vtrace/the claim id.view.json.
"""
import json
import os
import shutil
import socket

import pytest

import vtrace_support as vs
import vtrace_gvb_kit as k

CLAIMS_REL = "docs/specs/acme-widget-claims.md"
OUT_FILES = {"out/acme-widget.json", "out/acme-gizmo.json"}


def two_repo(tmp_path, with_marks=True):
    """acme-widget + acme-gizmo, a stub board beside a call log, a marks file; out/ and tmp/ pre-made empty."""
    repo = vs.build_repo(tmp_path / "repo", features=("acme-widget", "acme-gizmo"))
    k.wr(repo, ".truth/.gitignore", "ledger.db\n")
    if with_marks:
        k.marks(repo)
    bd = tmp_path / "bd"
    bd.mkdir()
    vs.write_board(bd / "board.json", [vs.board_item("T-1", ring=0, targets=["C-WID-01"]), vs.board_item("T-2", ring=1, targets=["R-WID-02"])],
                   read_at="2026-12-02T00:00:00Z")
    (bd / "calls.log").write_text("list\n", encoding="utf-8")
    (tmp_path / "out").mkdir()
    (tmp_path / "tmp").mkdir()
    return repo, bd / "board.json"


def run_all(tmp_path, repo, board, slug="all", env_extra=None, out=None):
    env = {"TMPDIR": str(tmp_path / "tmp")}
    env.update(env_extra or {})
    return k.run_view(repo, slug, out if out is not None else tmp_path / "out", board, env=env)


# ------------------------------------------------------------------------------------------------- C-VTRACE-39
def assert_only_json_created(before, after):
    changed = k.diff_keys(before, after)
    assert changed == sorted(OUT_FILES), "changed paths: %r" % changed
    assert len(before) >= 30, "T-COUNT: the snapshot must cover the fixture (%d paths)" % len(before)


def test_c_vtrace_39_view_all_changes_only_the_json_files(tmp_path):
    """C-VTRACE-39 row 39a: snapshot (path, size, mode, sha256) of the whole scratch world, run `view all`: only the two JSON paths differ."""
    repo, board = two_repo(tmp_path)
    before = k.snap_tree(tmp_path)
    code, _so, se = run_all(tmp_path, repo, board)
    after = k.snap_tree(tmp_path)
    assert code == 0, se[-200:]
    assert_only_json_created(before, after)


def test_c_vtrace_39_bad_input_run_changes_only_the_json_files(tmp_path):
    """C-VTRACE-39 row 39b: a run with bad_input (a duplicate header, exit 1): the same."""
    repo, board = two_repo(tmp_path)
    with open(os.path.join(repo, CLAIMS_REL), "a", encoding="utf-8") as f:
        f.write("#### C-WID-03 · Again\n\nCovers: R-WID-03\n\nText.\n\n")
    before = k.snap_tree(tmp_path)
    code, _so, _se = run_all(tmp_path, repo, board)
    after = k.snap_tree(tmp_path)
    assert code == 1
    assert_only_json_created(before, after)


def test_c_vtrace_39_refusal_changes_nothing_at_all(tmp_path):
    """C-VTRACE-39 row 39c: an unknown slug (exit 2): the snapshot, the output folder and the board log are equal in full."""
    repo, board = two_repo(tmp_path)
    before = k.snap_tree(tmp_path)
    code, _so, se = run_all(tmp_path, repo, board, slug="acme-nothing")
    after = k.snap_tree(tmp_path)
    assert code == 2 and se.strip() != ""
    assert len(before) >= 30
    assert k.diff_keys(before, after) == []


def test_c_vtrace_39_refusal_does_not_create_the_output_folder(tmp_path):
    """C-VTRACE-39 (predicate): a refusal with an output folder that did not exist creates neither the folder nor anything else."""
    repo, board = two_repo(tmp_path)
    before = k.snap_tree(tmp_path)
    code, _so, _se = run_all(tmp_path, repo, board, slug="acme-nothing", out=tmp_path / "later" / "out")
    assert code == 2
    assert k.diff_keys(before, k.snap_tree(tmp_path)) == []


def test_c_vtrace_39_read_only_marks_file(tmp_path):
    """C-VTRACE-39 row 39d: a marks file at mode 0444: the run succeeds and nothing but the JSON files changes."""
    repo, board = two_repo(tmp_path)
    m = os.path.join(repo, ".truth/trace/acme-widget/marks.jsonl")
    assert os.path.getsize(m) > 0
    os.chmod(m, 0o444)
    before = k.snap_tree(tmp_path)
    code, _so, se = run_all(tmp_path, repo, board)
    after = k.snap_tree(tmp_path)
    assert code == 0, se[-200:]
    assert_only_json_created(before, after)
    assert after[os.path.relpath(m, tmp_path)][2] & 0o777 == 0o444


def test_c_vtrace_39_unreadable_marks_file_is_never_written(tmp_path):
    """C-VTRACE-39 row 39e: the marks file is the only non-readable file (mode 0000): no write; the JSON is written."""
    repo, board = two_repo(tmp_path)
    m = os.path.join(repo, ".truth/trace/acme-widget/marks.jsonl")
    assert os.path.getsize(m) > 0
    os.chmod(m, 0)
    before = k.snap_tree(tmp_path)
    code, _so, _se = run_all(tmp_path, repo, board)
    after = k.snap_tree(tmp_path)
    os.chmod(m, 0o644)
    assert code in (0, 1)
    assert_only_json_created(before, after)
    if os.geteuid() != 0:  # a superuser can read mode 0000, so the finding only holds for an ordinary user
        doc = json.load(open(str(tmp_path / "out" / "acme-widget.json"), encoding="utf-8"))
        assert [b["code"] for b in doc["bad_input"]] == ["marks_unreadable"] and code == 1


def test_c_vtrace_39_missing_marks_file_is_not_created(tmp_path):
    """C-VTRACE-39 (mutant: the view creates M when missing): no marks file anywhere, none after; no `trace/` line in the ignore file."""
    repo, board = two_repo(tmp_path, with_marks=False)
    assert not os.path.exists(os.path.join(repo, ".truth/trace"))
    before = k.snap_tree(tmp_path)
    code, _so, _se = run_all(tmp_path, repo, board)
    after = k.snap_tree(tmp_path)
    assert code == 0
    assert_only_json_created(before, after)
    assert not os.path.exists(os.path.join(repo, ".truth/trace"))
    assert k.rd(os.path.join(repo, ".truth/.gitignore")) == "ledger.db\n"


# ------------------------------------------------------------------------------------------------- C-VTRACE-40
def board_rows():
    return [vs.board_item("T-1", ring=0, targets=["C-WID-01"]), vs.board_item("T-2", ring=1, targets=["R-WID-02"]),
            vs.board_item("T-3", ring=2, targets=["E-GIZ-01"], feature="acme-gizmo")]


def mk(tmp_path, name, reverse=False, deep=False):
    """One scratch world: repo (acme-widget + acme-gizmo), board, marks. `reverse`: files copied in reverse order, map keys and board rows reversed."""
    base = tmp_path / name
    if deep:
        base = base / "a" / "much" / "longer" / "scratch" / "path"
    base.mkdir(parents=True)
    src = vs.build_repo(str(base / "src"), features=("acme-widget", "acme-gizmo"))
    k.marks(src)
    if not reverse:
        repo = src
    else:
        repo = str(base / "repo")
        vs.sh(["git", "init", "-q", repo])
        files = []
        for d, ds, fs in os.walk(src):
            ds[:] = [x for x in ds if x != ".git"]
            files += [os.path.relpath(os.path.join(d, f), src) for f in fs]
        for rel in sorted(files, reverse=True):
            text = k.rd(os.path.join(src, rel))
            if rel.endswith("claims-map.json"):
                m = json.loads(text)
                text = json.dumps({"claims": dict(reversed(list(m["claims"].items())))}, indent=1) + "\n"
            k.wr(repo, rel, text)
    rows = board_rows()
    if reverse:
        rows = list(reversed(rows))
    board = vs.write_board(base / "board.json", rows, read_at="2026-12-02T00:00:00Z")
    (base / "out").mkdir()
    return repo, board, base / "out"


def read_outs(out):
    got = {}
    for n in sorted(os.listdir(str(out))):
        with open(os.path.join(str(out), n), "rb") as f:
            got[n] = f.read()
    return got


def test_c_vtrace_40_two_runs_equal_bytes(tmp_path):
    """C-VTRACE-40 row 40a: the same inputs twice: byte-identical JSON, non-empty, holding the expected ids (T-COUNT)."""
    repo, board, out1 = mk(tmp_path, "w")
    out2 = tmp_path / "w" / "out2"
    out2.mkdir()
    k.run_view(repo, "all", out1, board)
    k.run_view(repo, "all", out2, board)
    a, b = read_outs(out1), read_outs(out2)
    assert sorted(a) == ["acme-gizmo.json", "acme-widget.json"]
    assert len(a["acme-widget.json"]) > 100
    assert a == b
    assert k.all_ids() <= k.ids_in(json.loads(a["acme-widget.json"]))


def test_c_vtrace_40_order_zone_locale_and_path_do_not_matter(tmp_path):
    """C-VTRACE-40 row 40b: files made in reverse order, board rows reversed, other TZ and locale, a longer path: equal bytes."""
    r1, b1, o1 = mk(tmp_path, "one")
    r2, b2, o2 = mk(tmp_path, "two", reverse=True, deep=True)
    assert str(r1) != str(r2) and len(str(r2)) > len(str(r1))
    k.run_view(r1, "all", o1, b1, env={"TZ": "UTC", "LC_ALL": "C"})
    k.run_view(r2, "all", o2, b2, env={"TZ": "Pacific/Kiritimati", "LC_ALL": "C.UTF-8", "LANG": "C.UTF-8"})
    a, b = read_outs(o1), read_outs(o2)
    assert sorted(a) == ["acme-gizmo.json", "acme-widget.json"] and len(a["acme-widget.json"]) > 100
    assert a == b


def test_c_vtrace_40_no_path_or_host_in_the_json(tmp_path):
    """C-VTRACE-40 row 40c: the JSON holds neither the scratch paths nor the host name."""
    repo, board, out = mk(tmp_path, "w")
    k.run_view(repo, "all", out, board)
    outs = read_outs(out)
    assert len(outs) == 2
    host = socket.gethostname()
    assert host != ""
    for name, data in outs.items():
        assert len(data) > 100
        txt = data.decode("utf-8")
        for needle in (str(repo), str(out), str(tmp_path), host):
            assert needle not in txt, (name, needle)


def test_c_vtrace_40_stale_output_folder_does_not_matter(tmp_path):
    """C-VTRACE-40 row 40d: a seeded stale output folder gives the bytes of a clean run (the stale C-WID-77 is gone)."""
    repo, board, clean = mk(tmp_path, "w")
    k.run_view(repo, "all", clean, board)
    want = read_outs(clean)
    stale = tmp_path / "w" / "stale"
    stale.mkdir()
    (stale / "acme-widget.json").write_text(json.dumps({"ids": ["C-WID-77"]}), encoding="utf-8")
    k.run_view(repo, "all", stale, board)
    got = read_outs(stale)
    assert len(want["acme-widget.json"]) > 100
    assert got["acme-widget.json"] == want["acme-widget.json"]
    assert b"C-WID-77" not in got["acme-widget.json"]


# ------------------------------------------------------------------------------------------------- C-VTRACE-41
# one planted fault per code: (code, plant(repo), file basename, expected line (hand-written) or None for JSON files)
def _f_unknown_target(repo):
    k.sub_in(repo, CLAIMS_REL, "Covers: R-WID-02\n\nPredicate. Text 2.", "Covers: R-WID-02, R-WID-99\n\nPredicate. Text 2.")
    return "acme-widget-claims.md", k.line_no(repo, CLAIMS_REL, "Covers: R-WID-02, R-WID-99")


def _f_wrong_kind(repo):
    k.sub_in(repo, CLAIMS_REL, "Covers: R-WID-05\n", "Covers: R-WID-05, E-WID-01\n")
    return "acme-widget-claims.md", k.line_no(repo, CLAIMS_REL, "Covers: R-WID-05, E-WID-01")


def _f_loose_id(repo):
    with open(os.path.join(repo, CLAIMS_REL), "a", encoding="utf-8") as f:
        f.write("#### C-WID-7 · Loose\n\nCovers: R-WID-01\n\nText.\n\n")
    return "acme-widget-claims.md", k.line_no(repo, CLAIMS_REL, "#### C-WID-7 · Loose")


def _f_duplicate_id(repo):
    with open(os.path.join(repo, CLAIMS_REL), "a", encoding="utf-8") as f:
        f.write("#### C-WID-03 · Again\n\nCovers: R-WID-03\n\nText.\n\n")
    return "acme-widget-claims.md", k.line_no(repo, CLAIMS_REL, "#### C-WID-03 · Again")


def _f_bad_marks_line(repo):
    rows = k.marks(repo)
    k.wr(repo, ".truth/trace/acme-widget/marks.jsonl", "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows[:1]) + "not json at all\n")
    return "marks.jsonl", 2


def _f_bad_map(repo):
    m = json.loads(k.rd(os.path.join(repo, "docs/specs/acme-widget-claims-map.json")))
    m["claims"]["C-WID-01"]["tests"] = "tests/test_a.py"
    k.wr(repo, "docs/specs/acme-widget-claims-map.json", json.dumps(m, indent=1, sort_keys=True) + "\n")
    return "acme-widget-claims-map.json", None


def _f_bad_packet(repo):
    k.wr(repo, "docs/design/review/acme-widget-p01.json", json.dumps({"schema": "truth-design-packet/9", "elements": "none"}) + "\n")
    return "acme-widget-p01.json", None


def _f_marks_unreadable(repo):
    os.makedirs(os.path.join(repo, ".truth/trace/acme-widget/marks.jsonl"))  # a folder where the file belongs
    return "marks.jsonl", None


def _f_bad_board_row(repo):
    return "board.json", None  # planted in the board file by the caller


def _f_bad_check(repo):
    k.wr(repo, "docs/qa/acme-widget-checks.toml", 'schema = "truth-qa-checks/1"\nslug = "acme-widget"\n\n[[check]]\nid = "chk-01"\nrequirement = "R-WID-01"\ntitle = "no element"\n')
    return "acme-widget-checks.toml", None


FAULTS_41 = [("unknown_target", _f_unknown_target), ("wrong_kind", _f_wrong_kind), ("loose_id", _f_loose_id),
             ("duplicate_id", _f_duplicate_id), ("bad_marks_line", _f_bad_marks_line), ("bad_map", _f_bad_map),
             ("bad_packet", _f_bad_packet), ("marks_unreadable", _f_marks_unreadable), ("bad_board_row", _f_bad_board_row),
             ("bad_check", _f_bad_check)]


def fresh41(tmp_path, name="w"):
    repo = vs.build_repo(tmp_path / name / "repo")
    bd = tmp_path / name / "bd.json"
    vs.write_board(bd, [vs.board_item("T-1", ring=0, targets=["C-WID-01"])], read_at="2026-12-02T00:00:00Z")
    return repo, bd, tmp_path / name / "out"


def plant_board_fault(bd):
    vs.write_board(bd, [vs.board_item("T-1", ring=0, targets=["C-WID-01"]), {"Feature": "acme-widget"}], read_at="2026-12-02T00:00:00Z")


@pytest.mark.parametrize("code,plant", FAULTS_41, ids=[c for c, _ in FAULTS_41])
def test_c_vtrace_41_one_fault_one_entry(tmp_path, code, plant):
    """C-VTRACE-41 row 41a: one planted fault of one code: exactly one entry with that code, exit 1, every good id still renders."""
    repo, bd, out = fresh41(tmp_path)
    fname, line = plant(repo)
    if code == "bad_board_row":
        plant_board_fault(bd)
    c, _so, _se, doc = k.view(repo, out, "acme-widget", bd)
    assert c == 1
    bad = doc.get("bad_input")
    assert [b["code"] for b in bad] == [code]
    assert os.path.basename(bad[0]["file"]) == fname
    if line is not None:
        assert bad[0]["line"] == line  # OQ-11: for a duplicate the line is that of the second header
    else:
        assert bad[0]["line"] is None or isinstance(bad[0]["line"], int)
    want = k.all_ids()
    assert want <= k.ids_in(doc), "good ids lost: %r" % sorted(want - k.ids_in(doc))
    if code == "loose_id":
        assert "C-WID-7" not in k.ids_in(doc)


def test_c_vtrace_41_ten_faults_in_one_copy(tmp_path):
    """C-VTRACE-41 row 41b: nine codes planted in acme-widget and marks_unreadable in acme-gizmo: ten entries in all; every good id renders."""
    repo = vs.build_repo(tmp_path / "repo", features=("acme-widget", "acme-gizmo"))
    bd = tmp_path / "bd.json"
    vs.write_board(bd, [vs.board_item("T-1", ring=0, targets=["C-WID-01"])], read_at="2026-12-02T00:00:00Z")
    for code, plant in FAULTS_41:
        if code not in ("marks_unreadable", "bad_board_row"):
            plant(repo)
    plant_board_fault(bd)
    os.makedirs(os.path.join(repo, ".truth/trace/acme-gizmo/marks.jsonl"))
    code, _so, _se = k.run_view(repo, "all", tmp_path / "out", bd)
    w = json.loads(k.rd(str(tmp_path / "out" / "acme-widget.json")))
    g = json.loads(k.rd(str(tmp_path / "out" / "acme-gizmo.json")))
    assert code == 1
    want = sorted(c for c, _ in FAULTS_41 if c != "marks_unreadable")
    assert sorted(b["code"] for b in w["bad_input"]) == want
    assert [b["code"] for b in g["bad_input"]] == ["marks_unreadable"]
    assert len(w["bad_input"]) + len(g["bad_input"]) == 10
    assert k.all_ids() <= k.ids_in(w) and k.all_ids("GIZ") <= k.ids_in(g)


def test_c_vtrace_41_clean_control(tmp_path):
    """C-VTRACE-41 row 41c: the clean fixture: empty list, exit 0, 18 ids."""
    repo, bd, out = fresh41(tmp_path)
    c, _so, _se, doc = k.view(repo, out, "acme-widget", bd)
    assert doc.get("bad_input") == []
    assert c == 0
    assert len(k.ids_in(doc) & k.all_ids()) == 18


def refuse(tmp_path, how):
    """-> (argv, watch) for one refusal; `watch` is the folder that must stay as it was."""
    repo, bd, out = fresh41(tmp_path)
    out.mkdir()
    tv = vs.need_tool("tv")
    base = [vs.sys.executable, "-I", tv, "--root", str(repo), "--slug", "acme-widget", "--out", str(out), "--board", str(bd)]
    if how == "unknown_slug":
        base[base.index("acme-widget")] = "acme-nothing"
    elif how == "missing_repo":
        base[base.index(str(repo))] = str(tmp_path / "no-such-repo")
    elif how == "unwritable_out":
        blocker = tmp_path / "w" / "blocker"
        blocker.write_text("a file, not a folder\n", encoding="utf-8")
        base[base.index(str(out))] = str(blocker / "out")
    elif how == "unreadable_board":
        base[base.index(str(bd))] = str(tmp_path / "w" / "no-such-board.json")
    elif how == "no_arguments":
        base = base[:3]
    elif how == "unknown_flag":
        base += ["--bogus-flag"]
    return base, repo


@pytest.mark.parametrize("how", ["unknown_slug", "missing_repo", "unwritable_out", "unreadable_board", "no_arguments", "unknown_flag"])
def test_c_vtrace_41_refusals_exit_2_and_write_nothing(tmp_path, how):
    """C-VTRACE-41 row 41d: each refusal exits 2 with a line on the error stream; the scratch world is unchanged (output folder included)."""
    argv, repo = refuse(tmp_path, how)
    before = k.snap_tree(tmp_path)
    assert len(before) >= 20
    code, so, se = vs.sh(argv, cwd=str(repo))
    assert code == 2
    assert se.strip() != "" and (how in ("no_arguments", "unknown_flag") or len(se.strip().splitlines()) == 1)
    assert k.diff_keys(before, k.snap_tree(tmp_path)) == []


@pytest.mark.parametrize("variant", ["lacks_element", "does_not_parse"])
def test_c_vtrace_41_bad_check_forms(tmp_path, variant):
    """C-VTRACE-41 row 41e: a QA check line that lacks `element`, or a checks file that does not parse: one bad_check entry each."""
    repo, bd, out = fresh41(tmp_path)
    if variant == "lacks_element":
        _f_bad_check(repo)
    else:
        k.wr(repo, "docs/qa/acme-widget-checks.toml", "this is = = not toml [[\n")
    c, _so, _se, doc = k.view(repo, out, "acme-widget", bd)
    assert [b["code"] for b in doc["bad_input"]] == ["bad_check"] and c == 1


# ------------------------------------------------------------------------------------------------- C-VTRACE-42
def pro_repo(tmp_path):
    """acme-widget (WID, 3/6/9), acme-widget-pro (WGP, 2 E 2 R 2 C), acme-gizmo (GIZ)."""
    repo = vs.build_repo(tmp_path / "repo", features=("acme-widget", "acme-gizmo"))
    k.wr(repo, "docs/design/acme-widget-pro-design.md", "# pro\n\n" + "".join(vs._hdr("E", "WGP", n, "Pro element %d" % n) + "\nBody.\n\n" for n in (1, 2)))
    k.wr(repo, "docs/specs/acme-widget-pro-spec.md", "# pro\n\n" + "".join(vs._hdr("R", "WGP", n, "Pro req %d" % n) + "\nElements: E-WGP-%02d\n\nPass/fail: shown.\n\n" % n for n in (1, 2)))
    k.wr(repo, "docs/specs/acme-widget-pro-claims.md", "# pro\n\n" + "".join(vs._hdr("C", "WGP", n, "Pro claim %d" % n) + "\nCovers: R-WGP-%02d\n\nText.\n\n" % n for n in (1, 2)))
    return repo


SLUGS3 = ["acme-gizmo", "acme-widget", "acme-widget-pro"]


def test_c_vtrace_42_prefix_pair_never_mixes(tmp_path):
    """C-VTRACE-42 row 42a/42f: three features (one slug the front of another): three JSON, each id its own, stdout lists the slugs sorted."""
    repo = pro_repo(tmp_path)
    out = tmp_path / "out"
    code, so, _se = k.run_view(repo, "all", out)
    names = sorted(os.listdir(str(out)))
    assert names == sorted(s + ".json" for s in SLUGS3)  # file names compared by name, not by slug order (listdir sorts "-" before ".")
    w, p, g = (json.loads(k.rd(str(out / (s + ".json")))) for s in ("acme-widget", "acme-widget-pro", "acme-gizmo"))
    assert {i for i in k.ids_in(w)} == k.all_ids("WID")
    assert {i for i in k.ids_in(p)} == {"E-WGP-01", "E-WGP-02", "R-WGP-01", "R-WGP-02", "C-WGP-01", "C-WGP-02"}
    assert {i for i in k.ids_in(g)} == k.all_ids("GIZ")
    assert [l.strip() for l in so.splitlines() if l.strip() in SLUGS3] == SLUGS3


def test_c_vtrace_42_design_file_only(tmp_path):
    """C-VTRACE-42 row 42b: a design file only: one feature, with its gap words."""
    repo = vs.build_repo(tmp_path / "repo", features=())
    k.wr(repo, "docs/design/acme-keg-design.md", "# keg\n\n" + "".join(vs._hdr("E", "KEG", n, "Keg %d" % n) + "\nBody.\n\n" for n in (1, 2, 3)))
    out = tmp_path / "out"
    code, so, _se = k.run_view(repo, "all", out)
    assert sorted(os.listdir(str(out))) == ["acme-keg.json"]
    doc = json.loads(k.rd(str(out / "acme-keg.json")))
    assert k.gap_words(doc, k.LAYER) == ["NO_CLAIMS_LAYER", "NO_SPEC_LAYER", "RING3_NO_IDS"]
    assert k.ids_in(doc) == {"E-KEG-01", "E-KEG-02", "E-KEG-03"}


def test_c_vtrace_42_stray_file_makes_no_feature(tmp_path):
    """C-VTRACE-42 row 42c: a stray notes.md in the specs folder: no feature of its own."""
    repo = vs.build_repo(tmp_path / "repo")
    k.wr(repo, "docs/specs/notes.md", "# notes\n\n#### C-WID-77 · Stray\n")
    out = tmp_path / "out"
    k.run_view(repo, "all", out)
    assert sorted(os.listdir(str(out))) == ["acme-widget.json"]
    assert "C-WID-77" not in k.ids_in(json.loads(k.rd(str(out / "acme-widget.json"))))


def test_c_vtrace_42_one_slug_alone(tmp_path):
    """C-VTRACE-42 row 42d: `view acme-widget` alone in the three-feature repo: one JSON, its own ids only."""
    repo = pro_repo(tmp_path)
    out = tmp_path / "out"
    k.run_view(repo, "acme-widget", out)
    assert sorted(os.listdir(str(out))) == ["acme-widget.json"]
    assert k.ids_in(json.loads(k.rd(str(out / "acme-widget.json")))) == k.all_ids("WID")


def test_c_vtrace_42_unknown_slug_refuses(tmp_path):
    """C-VTRACE-42 row 42e: `view acme-nothing`: exit 2, nothing written."""
    repo = pro_repo(tmp_path)
    out = tmp_path / "out"
    out.mkdir()
    code, _so, se = k.run_view(repo, "acme-nothing", out)
    assert code == 2 and se.strip() != ""
    assert os.listdir(str(out)) == []


def test_c_vtrace_42_own_twelve_designs(tmp_path):
    """C-VTRACE-42 B_o: the plugin's own design docs (14 with pipeline-gaps and trail-skill, v-trace's own not counted), copied: fourteen features with a design."""
    repo = vs.build_repo(tmp_path / "repo", features=())
    names = sorted(n for n in os.listdir(os.path.join(vs.PLUGIN, "docs/design")) if n.endswith("-design.md") and n not in ("v-trace-design.md", "pipeline-skill-design.md"))
    assert len(names) == 14
    os.makedirs(os.path.join(repo, "docs/design"), exist_ok=True)
    for n in names:
        shutil.copy(os.path.join(vs.PLUGIN, "docs/design", n), os.path.join(repo, "docs/design", n))
    out = tmp_path / "out"
    k.run_view(repo, "all", out)
    assert sorted(os.listdir(str(out))) == sorted(n[: -len("-design.md")] + ".json" for n in names)
