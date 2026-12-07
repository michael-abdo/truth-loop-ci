"""Lane `marks`: claims C-VTRACE-10 to C-VTRACE-16 of docs/specs/v-trace-claims.md (the marks file).

Every test starts with need_tool(...), so at BASE (no trace_view.py / trace_marks.py) it reads red through its own assert.
The tools are loaded only inside test bodies. Expected values are hand-written (fixtures/known-bad-vtrace/the claim id.marks.json).

Assumptions beyond the claims text (each also tagged in the tests):
  OQ-11  command lines of vtrace_support (--root/--slug/--out); finding form `marks_line <n> <code> <id>` (claim 14) is
         taken for every marks finding on stdout; bad_input is a top-level JSON list of {file, line, code, ...}.
  OQ-11  the kept per-id file KF is written by this test (the gate keep step is another lane) at
         .truth/trace/<slug>/run.json = {schema, commit, gate_row, input_hash, results{<file>::<name>: status}}.
  OQ-12  rings 1 and 2: `from` = gate row id, `input_sha256` = that row's input_hash. Ring 0 likewise.
  JSON    an id's word is found as a dict {id, result, ...} (no `schema` key), ring from its `ring` key or its path.
Gate rows come from the real ledger.py (Ledger.gate / Ledger.signoff); expected hashes are recomputed by the test.
"""
import hashlib
import importlib.util
import json
import os
import re
import subprocess

import pytest

from vtrace_support import (HERE, TESTS, build_repo, load_fixture, need_tool, run_tv, run_tw, sh, snapshot, view_json,
                            walk, write)

SLUG = "acme-widget"
AT = "2026-12-01T10:00:00Z"
PACKET_ID = "P-acme-widget-01"
CODE_FILES = sorted(TESTS)
ALL_TEST_IDS = ["%s::%s" % (f, n) for f, ns in TESTS.items() for n in ns]
KIND = {0: "C", 1: "R", 2: "E", 3: "E"}
ID_RE = re.compile(r"^[ERC]-[A-Z0-9]+-[0-9]{2,}$")
BASE_KEYS = {"schema", "ring", "id", "result", "from", "input_sha256", "commit", "at"}


# ---------------------------------------------------------------------------------------------------------
# scratch state: a repo, real ledger gate rows, a hand-written KF, marks lines
# ---------------------------------------------------------------------------------------------------------
def _ledger_mod():
    spec = importlib.util.spec_from_file_location("vt_ledger_real", os.path.join(HERE, "ledger.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git(repo, *a):
    return sh(["git", "-C", str(repo)] + list(a))


def e_block_hash(repo, eid):
    """The test's own block rule: header line to the next heading, trailing blanks dropped, sha256 of the LF-joined lines."""
    with open(os.path.join(str(repo), "docs/design/acme-widget-design.md"), encoding="utf-8") as f:
        lines = f.read().split("\n")
    i = [k for k, ln in enumerate(lines) if ln.startswith("#### " + eid + " ")]
    assert len(i) == 1, "design header of %s missing from the fixture" % eid
    blk = [lines[i[0]]]
    for ln in lines[i[0] + 1:]:
        if re.match(r"^#{1,4} ", ln):
            break
        blk.append(ln)
    while blk and not blk[-1].strip():
        blk.pop()
    return hashlib.sha256("\n".join(blk).encode("utf-8")).hexdigest()


class Env:
    def __init__(self, tmp, statuses=None, packet=False):
        self.tmp = str(tmp)
        self.repo = build_repo(os.path.join(self.tmp, "repo"))
        _git(self.repo, "add", "-A")
        _git(self.repo, "commit", "-q", "-m", "init")
        self.head = _git(self.repo, "rev-parse", "HEAD")[1].strip()
        assert re.fullmatch(r"[0-9a-f]{40}", self.head), "scratch repo holds no commit"
        self.rows = {}
        self.edits = 0
        self.gate("staging", ["docs/specs/acme-widget-spec.md"])
        self.gate("mike-test", ["docs/design/acme-widget-design.md"])
        self.codebase(statuses)
        if packet:
            self.make_packet()

    @property
    def m(self):
        return os.path.join(self.repo, ".truth", "trace", SLUG, "marks.jsonl")

    def gate(self, stage, inputs, slug=SLUG, status="pass"):
        L = _ledger_mod().Ledger(self.repo)
        rec = L.gate(slug, stage, "stub-checker", status, inputs, report=json.dumps({"commit": self.head, "token": None}))
        L.db.close()
        if slug == SLUG:
            self.rows[stage] = (str(rec["id"]), rec["input_hash"])
        return str(rec["id"]), rec["input_hash"]

    def codebase(self, statuses=None):
        res = {i: "pass" for i in ALL_TEST_IDS}
        res.update(statuses or {})
        assert set(res) == set(ALL_TEST_IDS) and len(res) == 11
        rid, h = self.gate("codebase", CODE_FILES, status="fail" if "fail" in res.values() else "pass")
        kf = {"schema": "truth-trace-run/1", "commit": self.head, "gate_row": int(rid), "input_hash": h, "results": res}
        write(self.repo, ".truth/trace/%s/run.json" % SLUG, json.dumps(kf, indent=1, sort_keys=True) + "\n")  # OQ-11

    def advance(self, rel, statuses=None):
        """One byte-level source change, committed, then a new gate row and KF (a gate rerun)."""
        self.edits += 1
        with open(os.path.join(self.repo, rel), "a", encoding="utf-8") as f:
            f.write("# edit %d\n" % self.edits)
        _git(self.repo, "commit", "-q", "-a", "-m", "edit %d" % self.edits)
        self.head = _git(self.repo, "rev-parse", "HEAD")[1].strip()
        self.codebase(statuses)

    def set_status(self, tid, status):
        p = os.path.join(self.repo, ".truth/trace/%s/run.json" % SLUG)
        with open(p, encoding="utf-8") as f:
            kf = json.load(f)
        assert tid in kf["results"]
        kf["results"][tid] = status
        write(self.repo, ".truth/trace/%s/run.json" % SLUG, json.dumps(kf, indent=1, sort_keys=True) + "\n")

    def make_packet(self, extra_no=None):
        elems = [{"id": "E-WID-%02d" % n, "sha256": e_block_hash(self.repo, "E-WID-%02d" % n),
                  "signers": ["owner-a", "owner-b"]} for n in (1, 2, 3)]
        write(self.repo, "docs/design/review/acme-widget-p01.json",
              json.dumps({"schema": "truth-design-packet/1", "elements": elems}, indent=1) + "\n")
        self.signoff(["E-WID-01", "E-WID-02", "E-WID-03"], ["owner-a", "owner-b"], "yes")

    def signoff(self, eids, owners, verdict):
        L = _ledger_mod().Ledger(self.repo)
        for e in eids:
            for o in owners:
                L.signoff(SLUG, e, o, "D-1", verdict)
        L.db.close()

    def mark(self, ring, mid, result, **over):
        if ring == 3:
            frm, sha = PACKET_ID, e_block_hash(self.repo, mid)
        else:
            frm, sha = self.rows[{0: "codebase", 1: "staging", 2: "mike-test"}[ring]]
        d = {"schema": "truth-trace-mark/1", "ring": ring, "id": mid, "result": result, "from": frm,
             "input_sha256": sha, "commit": self.head, "at": AT}
        d.update(over)
        return d

    def put_m(self, text):
        os.makedirs(os.path.dirname(self.m), exist_ok=True)
        with open(self.m, "wb") as f:
            f.write(text.encode("utf-8") if isinstance(text, str) else text)

    def m_bytes(self):
        assert os.path.isfile(self.m), "the marks file does not exist (TW wrote none)"
        with open(self.m, "rb") as f:
            return f.read()

    def m_lines(self):
        return self.m_bytes().decode("utf-8").split("\n")[:-1]


def dumps(d):
    return json.dumps(d, sort_keys=True)


def join(lines):
    return "".join(ln + "\n" for ln in lines)


def valid_mark_line(text):
    """The test's own shape rule for one LF-less line (claim 10's predicate, written apart from TW)."""
    if len(text.encode("utf-8")) > 4096:
        return False
    pairs_seen = []

    def hook(pairs):
        pairs_seen.append([k for k, _ in pairs])
        return dict(pairs)
    try:
        d = json.loads(text, object_pairs_hook=hook)
    except ValueError:
        return False
    if not isinstance(d, dict) or any(len(set(ks)) != len(ks) for ks in pairs_seen):
        return False
    keys = set(d)
    if not (keys == BASE_KEYS or keys == BASE_KEYS | {"grain"}):
        return False
    r = d["ring"]
    if type(r) is not int or r not in (0, 1, 2, 3):
        return False
    if d["schema"] != "truth-trace-mark/1" or not isinstance(d["id"], str) or not ID_RE.match(d["id"]) \
            or d["id"][0] != KIND[r]:
        return False
    if d["result"] not in ("pass", "fail", "stale", "none") or not isinstance(d["from"], str) or not d["from"]:
        return False
    if not re.fullmatch(r"[0-9a-f]{64}", str(d["input_sha256"])) or not re.fullmatch(r"[0-9a-f]{40}", str(d["commit"])):
        return False
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", str(d["at"])):
        return False
    if "grain" in d and not (r == 0 and d["grain"] in ("id", "file")):
        return False
    return True


def find_result(doc, mid, ring):
    """The entry {id, result, ...} for one id at one ring: first dict in document order that names the id, holds `result`,
    is no raw mark (no `schema`) and sits on the ring by its own `ring` key or by a ring-named key/index above it."""
    names = {str(ring), "ring%d" % ring, "ring_%d" % ring, "ring %d" % ring, "r%d" % ring}
    for path, v in walk(doc):
        if isinstance(v, dict) and v.get("id") == mid and "result" in v and "schema" not in v:
            if v.get("ring") in (ring, str(ring)) or any(str(p).lower() in names for p in path):
                return v
    raise AssertionError("no result entry for %s at ring %d in the view JSON" % (mid, ring))


def word(doc, mid, ring):
    return find_result(doc, mid, ring)["result"]


def tv(env, out_name="out", extra=()):
    out = os.path.join(env.tmp, out_name)
    os.makedirs(out, exist_ok=True)
    before = snapshot(env.repo)
    code, doc = view_json(env.repo, out, SLUG, extra=extra)
    assert snapshot(env.repo) == before, "TV changed a file in the repo (it must write only DIR/<slug>.json)"
    return code, doc


def findings(stdout):
    return [ln for ln in stdout.splitlines() if ln.startswith("marks_line ")]


def good_m_by_writer(env):
    """A good M, written by TW itself on a clean state (one line per claim: 9)."""
    code, so, se = run_tw(env.repo, SLUG)
    assert code == 0, "TW refused a clean state: exit %s %r" % (code, (so + se)[-300:])
    lines = env.m_lines()
    assert len(lines) == 9 and all(valid_mark_line(x) for x in lines), "clean TW run did not write 9 good ring 0 lines"
    return lines


# =========================================================================================================
# C-VTRACE-10  one exact line shape
# =========================================================================================================
def _bad_variant(env, key):
    """(M text, 1-based number of the bad line, expected ring 0 words). One fault per case; good lines C-WID-01, 03, 04."""
    g = lambda n, r="pass": dumps(env.mark(0, "C-WID-%02d" % n, r))
    base = env.mark(0, "C-WID-02", "pass")
    d = dict(base)
    bad = None
    if key == "10a":
        d["extra"] = 1
    elif key == "10b":
        del d["commit"]
    elif key == "10c":
        d["ring"] = "0"
    elif key == "10d":
        d["ring"] = True
    elif key == "10e":
        d["result"] = "green"
    elif key == "10f":
        d["input_sha256"] = d["input_sha256"][:63]
    elif key == "10g":
        d["at"] = "2026-12-01T10:00:00+01:00"
    elif key == "10h":
        bad = dumps(d)[:-1] + ', "id": "C-WID-02"}'
    elif key == "10i":
        bad = ""
    elif key == "10j":
        d = env.mark(1, "R-WID-02", "pass", grain="id")
    elif key == "10k":
        bad = "[1, 2]"
    elif key == "10n":
        d["ring"] = 0.0
    elif key == "10o":
        d["ring"] = False
    if key == "10l":
        text = g(1) + "\n" + g(2) + "\n" + g(3)
        return text, 3, {"C-WID-01": "pass", "C-WID-02": "pass", "C-WID-03": "none"}
    if bad is None:
        bad = dumps(d)
    text = join([g(1), bad, g(3), g(4)])
    return text, 2, {"C-WID-01": "pass", "C-WID-02": "none", "C-WID-03": "pass", "C-WID-04": "pass"}


KEYS10 = ["10a", "10b", "10c", "10d", "10e", "10f", "10g", "10h", "10i", "10j", "10k", "10l", "10n", "10o"]


@pytest.mark.parametrize("key", KEYS10)
def test_c_vtrace_10_reader_lists_bad_line_keeps_the_rest(tmp_path, key):
    """C-VTRACE-10 rows 10a..10l (+10n float ring): TV lists the bad line with its number, still reads the good lines."""
    need_tool("tv")
    fx = load_fixture("C-VTRACE-10", "marks")
    assert key in fx["cases"]
    env = Env(tmp_path)
    text, n, words = _bad_variant(env, key)
    env.put_m(text)
    lines = env.m_bytes().decode("utf-8").split("\n")
    if key == "10l":
        assert not text.endswith("\n") and valid_mark_line(lines[n - 1]), "precondition: the last line must lack its LF"
    else:
        assert len(lines) >= n and not valid_mark_line(lines[n - 1]), "precondition: line %d of the fixture M is not bad" % n
    npass = len([w for w in words.values() if w == "pass"])
    assert sum(1 for x in lines[:n - 1] + lines[n:] if x and valid_mark_line(x)) == npass and npass >= 2
    code, doc = tv(env)
    assert code == 1, "exit %s, a bad marks line must exit 1" % code
    entries = [(e.get("code"), e.get("line")) for e in doc["bad_input"] if e.get("code") == "bad_marks_line"]
    assert entries == [("bad_marks_line", n)]
    for cid, w in words.items():
        assert word(doc, cid, 0) == w, "%s should read %s" % (cid, w)


@pytest.mark.parametrize("key", KEYS10)
def test_c_vtrace_10_writer_never_appends_a_bad_line(tmp_path, key):
    """C-VTRACE-10 rows 10a..10l: TW on the same M extends it only with good lines (or not at all) and names the bad line."""
    need_tool("tw")
    load_fixture("C-VTRACE-10", "marks")
    env = Env(tmp_path)
    text, n, _ = _bad_variant(env, key)
    env.put_m(text)
    before = env.m_bytes()
    code, so, se = run_tw(env.repo, SLUG)
    after = env.m_bytes()
    assert code == 1, "TW exit %s on a bad marks line, want 1" % code
    assert after[:len(before)] == before, "TW changed old bytes of M"
    extra = after[len(before):].decode("utf-8")
    assert extra == "" or extra.endswith("\n")
    assert all(valid_mark_line(x) for x in extra.split("\n")[:-1]), "TW appended a line outside the shape"
    pat = r"marks_line %d bad_marks_line" % n  # OQ-11 finding form
    if key == "10l":
        assert re.search(pat, so) or "no_final_lf" in so
    else:
        assert re.search(pat, so), "stdout names no bad_marks_line at line %d: %r" % (n, so[-300:])


def test_c_vtrace_10_only_bad_line_reads_none_with_bad_input(tmp_path):
    """C-VTRACE-10 tautology note T2: an M with a bad line only gives every id none and a non-empty bad_input."""
    need_tool("tv")
    env = Env(tmp_path)
    env.put_m(dumps(dict(env.mark(0, "C-WID-02", "pass"), extra=1)) + "\n")
    code, doc = tv(env)
    assert code == 1
    assert [(e.get("code"), e.get("line")) for e in doc["bad_input"]] == [("bad_marks_line", 1)]
    ids = ["C-WID-%02d" % k for k in range(1, 10)]
    assert [word(doc, i, 0) for i in ids] == ["none"] * 9


# =========================================================================================================
# C-VTRACE-11  append-only, gitignored
# =========================================================================================================
def test_c_vtrace_11a_three_runs_only_extend(tmp_path):
    """C-VTRACE-11 row 11a: before is a byte prefix of after on three runs with a changed source between them."""
    need_tool("tw")
    load_fixture("C-VTRACE-11", "marks")
    env = Env(tmp_path)
    flip = ["tests/test_a.py::test_c_wid_01_parts_in_order"]
    sizes = []
    prev = b""
    plans = [(None, None), ("tests/test_a.py", {flip[0]: "fail"}), ("tests/test_a.py", None)]
    for k, (rel, st) in enumerate(plans):
        if rel:
            env.advance(rel, st)
        code, so, se = run_tw(env.repo, SLUG)
        assert code == 0, "run %d exit %s %r" % (k + 1, code, so[-200:])
        after = env.m_bytes()
        assert after[:len(prev)] == prev, "run %d did not keep the old bytes as a prefix" % (k + 1)
        assert len(after) > len(prev), "run %d appended nothing on a changed source" % (k + 1)
        assert after.endswith(b"\n")
        sizes.append(len(after))
        prev = after
    assert len(env.m_lines()) > 9 and sizes == sorted(set(sizes))


def test_c_vtrace_11b_fault_run_leaves_bytes(tmp_path):
    """C-VTRACE-11 row 11b: a run that finds a planted fault leaves the bytes of M unchanged."""
    need_tool("tw")
    env = Env(tmp_path)
    lines = good_m_by_writer(env)
    d = json.loads(lines[0])
    d["input_sha256"] = ("0" if d["input_sha256"][0] != "0" else "1") + d["input_sha256"][1:]
    lines[0] = dumps(d)
    env.put_m(join(lines))
    before = env.m_bytes()
    code, so, se = run_tw(env.repo, SLUG)
    assert code == 1 and env.m_bytes() == before


def test_c_vtrace_11c_no_final_lf_refuses(tmp_path):
    """C-VTRACE-11 row 11c: M with its last LF cut: exit 1, finding no_final_lf, nothing appended."""
    need_tool("tw")
    env = Env(tmp_path)
    good_m_by_writer(env)
    cut = env.m_bytes()[:-1]
    env.put_m(cut)
    assert not cut.endswith(b"\n") and len(cut) > 0
    code, so, se = run_tw(env.repo, SLUG)
    assert code == 1, "exit %s" % code
    assert "no_final_lf" in so + se  # OQ-11 (finding word is the claim's own)
    assert env.m_bytes() == cut, "TW appended onto a partial line"


def test_c_vtrace_11d_gitignore_order_and_once(tmp_path):
    """C-VTRACE-11 row 11d: ignore file holding ledger.db and qa/ gets trace/ last, exactly once; a rerun is byte-identical."""
    need_tool("tw")
    env = Env(tmp_path)
    gi = os.path.join(env.repo, ".truth", ".gitignore")
    write(env.repo, ".truth/.gitignore", "ledger.db\nqa/\n")
    code, _, _ = run_tw(env.repo, SLUG)
    assert code == 0
    with open(gi, "rb") as f:
        once = f.read()
    assert once == b"ledger.db\nqa/\ntrace/\n"
    code, _, _ = run_tw(env.repo, SLUG)
    assert code == 0
    with open(gi, "rb") as f:
        assert f.read() == once


def test_c_vtrace_11h_gitignore_old_lines_keep_order_and_bytes(tmp_path):
    """C-VTRACE-11 row 11h: an ignore file in no sorted order and with no final LF gets trace/ appended: the old bytes stay a prefix, nothing reordered."""
    need_tool("tw")
    env = Env(tmp_path)
    gi = os.path.join(env.repo, ".truth", ".gitignore")
    old = "qa/\n# keep me\nledger.db"
    write(env.repo, ".truth/.gitignore", old)
    code, _, _ = run_tw(env.repo, SLUG)
    assert code == 0
    with open(gi, "rb") as f:
        assert f.read() == (old + "\ntrace/\n").encode("utf-8")


def test_c_vtrace_11e_gitignore_created(tmp_path):
    """C-VTRACE-11 row 11e: no .truth/.gitignore: the writer creates it holding trace/."""
    need_tool("tw")
    env = Env(tmp_path)
    gi = os.path.join(env.repo, ".truth", ".gitignore")
    assert os.path.isfile(gi)
    os.remove(gi)
    code, _, _ = run_tw(env.repo, SLUG)
    assert code == 0
    assert os.path.isfile(gi), "TW created no .truth/.gitignore"
    with open(gi, "rb") as f:
        assert f.read() == b"trace/\n"


def test_c_vtrace_11f_git_decides_the_ignore(tmp_path):
    """C-VTRACE-11 row 11f (B_o): git check-ignore exits 0 on the marks path; porcelain lists nothing under .truth/trace."""
    need_tool("tw")
    env = Env(tmp_path)
    code, _, _ = run_tw(env.repo, SLUG)
    assert code == 0 and os.path.isfile(env.m) and len(env.m_lines()) > 0
    rel = ".truth/trace/%s/marks.jsonl" % SLUG
    assert _git(env.repo, "check-ignore", "-q", rel)[0] == 0, "git does not ignore the marks file"
    st = _git(env.repo, "status", "--porcelain", "--untracked-files=all")[1].splitlines()
    assert [x for x in st if ".truth/trace" in x] == []
    assert len(st) > 0  # the ledger file is untracked: the listing is not vacuous


# 11g: the one legit non-append write is the open of the .gitignore file. Only an open CALL whose path argument
# names that file (the name `gi`, or any path text holding "gitignore") is cut out of a line; the rest of the line
# still gets checked, so a marks-file open on the same line (or after a "# ignore" tail) stays visible.
_GI_OPEN = re.compile(r"""open\(\s*(?:gi|os\.path\.join\([^()]*gitignore[^()]*\)|[^,()]*gitignore[^,()]*)\s*(?:,[^)]*)?\)""", re.I)
_BAD_OPEN = re.compile(r"""open\([^)]*,\s*(mode\s*=\s*)?['"](w|wb|w\+|wb\+|w\+b|r\+|r\+b|rb\+|x)['"]|\.truncate\(|O_TRUNC|write_text\(|write_bytes\(""")
_APPEND_OPEN = re.compile(r"""['"]a[b+]*['"]|O_APPEND""")


def _11g_code_lines(src):
    """Source lines left for the 11g check: comment lines dropped; an open of the .gitignore file cut out of its line."""
    out = []
    for ln in src:
        if ln.lstrip().startswith("#"):
            continue
        out.append(_GI_OPEN.sub("", ln))
    return out


def test_c_vtrace_11g_filter_is_not_too_wide():
    """C-VTRACE-11 row 11g known-bad fixture: the filter hides only the .gitignore open, never a marks-file open. Needs no tool."""
    caught = [
        'open(m, "w")  # ignore',
        'open(gi, "w"); open(m, "w")',
        'open(m, "w")  # .gitignore',
        'with open(marks_path, "wb") as f:  # gitignore rule',
        'open(m, "r+"); open(gi, "a")',
        'open(os.path.join(d, ".gitignore"), "a"); open(m, "w")',
    ]
    for ln in caught:
        assert [x for x in _11g_code_lines([ln]) if _BAD_OPEN.search(x)], "filter hid a truncating open: %r" % ln
    skipped = [
        'open(gitignore_path, "w")',
        'with open(gi, "w") as f:',
        'open(os.path.join(d, ".gitignore"), "w")',
        '    # open(m, "w") in a comment',
    ]
    for ln in skipped:
        assert [x for x in _11g_code_lines([ln]) if _BAD_OPEN.search(x)] == [], "filter flagged a legit line: %r" % ln
    for ln in ['open(m, "a")', 'with open(m, "ab") as f:', 'os.open(m, os.O_APPEND | os.O_CREAT)']:
        assert any(_APPEND_OPEN.search(x) for x in _11g_code_lines([ln])), "append open lost: %r" % ln


def test_c_vtrace_11g_no_truncating_open_in_source(tmp_path):
    """C-VTRACE-11 row 11g: static read of trace_marks.py: no open with w, w+, r+, truncate; an append open exists."""
    p = need_tool("tw")
    load_fixture("C-VTRACE-11", "marks")
    with open(p, encoding="utf-8") as f:
        src = f.read().split("\n")
    code = _11g_code_lines(src)
    assert [ln for ln in code if _BAD_OPEN.search(ln)] == []
    assert any(_APPEND_OPEN.search(ln) for ln in code), "no append open found: the check would be vacuous"


# =========================================================================================================
# C-VTRACE-12  the latest line in file order decides
# =========================================================================================================
@pytest.mark.parametrize("key,seq,want", [
    ("12a", [("pass", AT), ("fail", AT)], "fail"),
    ("12b", [("fail", AT), ("pass", AT)], "pass"),
    ("12c", [("pass", AT), ("none", AT)], "none"),
    ("12d", [("fail", "2026-12-01T12:00:00Z"), ("pass", "2026-12-01T09:00:00Z")], "pass"),
])
def test_c_vtrace_12_last_line_wins(tmp_path, key, seq, want):
    """C-VTRACE-12 rows 12a..12d: two lines for (0, C-WID-01); the later line in file order decides, never its `at`."""
    need_tool("tv")
    fx = load_fixture("C-VTRACE-12", "marks")
    assert fx["cases"][key]["want"] == want
    env = Env(tmp_path)
    env.put_m(join([dumps(env.mark(0, "C-WID-01", r, at=at)) for r, at in seq]))
    assert len(env.m_lines()) == 2
    code, doc = tv(env)
    assert code == 0 and doc["bad_input"] == []
    e = find_result(doc, "C-WID-01", 0)
    assert e["id"] == "C-WID-01" and e["result"] == want


def test_c_vtrace_12e_rings_stay_apart(tmp_path):
    """C-VTRACE-12 row 12e: (2, E-WID-01) ends pass and (3, E-WID-01) ends fail, each from its own two lines."""
    need_tool("tv")
    load_fixture("C-VTRACE-12", "marks")
    env = Env(tmp_path, packet=True)
    seq = [(2, "fail"), (3, "pass"), (2, "pass"), (3, "fail")]
    env.put_m(join([dumps(env.mark(r, "E-WID-01", w)) for r, w in seq]))
    assert len(env.m_lines()) == 4
    code, doc = tv(env)
    assert code == 0 and doc["bad_input"] == []
    assert word(doc, "E-WID-01", 2) == "pass"  # OQ-11 (ring found by key or path)
    assert word(doc, "E-WID-01", 3) == "fail"


# =========================================================================================================
# C-VTRACE-13  idempotent, minimal appends
# =========================================================================================================
def _ring_ids(lines):
    return [(json.loads(x)["ring"], json.loads(x)["id"]) for x in lines]


def test_c_vtrace_13a_second_run_appends_nothing(tmp_path):
    """C-VTRACE-13 row 13a: run, run: M equal, exit 0 both; M is not empty after the first run."""
    need_tool("tw")
    load_fixture("C-VTRACE-13", "marks")
    env = Env(tmp_path)
    c1, _, _ = run_tw(env.repo, SLUG)
    first = env.m_bytes() if os.path.isfile(env.m) else b""
    assert c1 == 0 and len(first) > 0, "first run wrote nothing (exit %s)" % c1
    c2, _, _ = run_tw(env.repo, SLUG)
    assert c2 == 0 and env.m_bytes() == first


def _ledger_codebase_rows(env):
    """Ids of this slug's codebase gate rows, in ledger.jsonl order (the test reads the file; no file time enters)."""
    out = []
    with open(os.path.join(env.repo, ".truth", "ledger.jsonl"), encoding="utf-8") as f:
        for ln in f:
            if not ln.strip():
                continue
            o = json.loads(ln)
            if o.get("slug") == SLUG and o.get("stage") == "codebase" and "input_hash" in o:
                out.append(str(o["id"]))
    return out


def _rerun_gate_with(env, tid, status):
    """The gate runs again on the same bytes with one test id flipped: a NEW ledger row and a new KF; code files unchanged."""
    p = os.path.join(env.repo, ".truth/trace/%s/run.json" % SLUG)
    with open(p, encoding="utf-8") as f:
        res = json.load(f)["results"]
    assert tid in res and res[tid] != status, "precondition: the flip must move the test result"
    res[tid] = status
    old_hash = env.rows["codebase"][1]
    old_id = env.rows["codebase"][0]
    env.codebase(res)
    assert env.rows["codebase"][1] == old_hash, "precondition: the gate row's input_hash must not move"
    assert env.rows["codebase"][0] != old_id, "precondition: the gate rerun must write a new ledger row"
    assert _ledger_codebase_rows(env)[-1] == env.rows["codebase"][0], "precondition: the new row is last in ledger.jsonl"


@pytest.mark.parametrize("key,tid,claim,grain", [
    ("13b1", "tests/test_d.py::test_live_one", "C-WID-08", "file"),   # unnamed test of a files-only claim
    ("13b2", "tests/test_c.py::test_c_wid_06_hidden_two", "C-WID-06", None),  # named test of one claim
])
def test_c_vtrace_13b_one_flip_one_line(tmp_path, key, tid, claim, grain):
    """C-VTRACE-13 row 13b: one test id flips, the gate reruns (new ledger row): exactly the claims it backs get one new line, `from` = the new row."""
    need_tool("tw")
    load_fixture("C-VTRACE-13", "marks")
    env = Env(tmp_path)
    good_m_by_writer(env)
    before = env.m_bytes()
    _rerun_gate_with(env, tid, "fail")
    new_row = env.rows["codebase"][0]
    code, so, se = run_tw(env.repo, SLUG)
    assert code == 0, so[-200:]
    after = env.m_bytes()
    assert after[:len(before)] == before
    new = after[len(before):].decode("utf-8").split("\n")[:-1]
    assert len(new) == 1, "want exactly 1 new line, got %d" % len(new)
    d = json.loads(new[0])
    assert (d["ring"], d["id"], d["result"]) == (0, claim, "fail") and d.get("grain") == grain
    assert d["from"] == new_row, "the new line must cite the new gate row %s, not %s" % (new_row, d["from"])


def test_c_vtrace_13c_moved_hash_gives_nine_lines(tmp_path):
    """C-VTRACE-13 row 13c: one tracked source edit, gate rerun: one new line for each of the 9 claims."""
    need_tool("tw")
    load_fixture("C-VTRACE-13", "marks")
    env = Env(tmp_path)
    good_m_by_writer(env)
    before = env.m_bytes()
    old_hash = env.rows["codebase"][1]
    env.advance("tests/test_a.py")
    assert env.rows["codebase"][1] != old_hash, "precondition: the gate row's input_hash did not move"
    code, so, se = run_tw(env.repo, SLUG)
    assert code == 0, so[-200:]
    after = env.m_bytes()
    assert after[:len(before)] == before
    new = after[len(before):].decode("utf-8").split("\n")[:-1]
    assert sorted(_ring_ids(new)) == sorted((0, "C-WID-%02d" % k) for k in range(1, 10))
    assert all(json.loads(x)["input_sha256"] == env.rows["codebase"][1] for x in new)


def test_c_vtrace_13d_no_staging_results_no_ring1_line(tmp_path):
    """C-VTRACE-13 row 13d: no staging results file: zero ring 1 lines (and the nine ring 0 lines exist)."""
    need_tool("tw")
    load_fixture("C-VTRACE-13", "marks")
    env = Env(tmp_path)
    assert not os.path.exists(os.path.join(env.repo, ".truth", "qa"))
    code, so, se = run_tw(env.repo, SLUG)
    assert code == 0
    ids = _ring_ids(env.m_lines())
    assert len([x for x in ids if x[0] == 0]) == 9
    assert [x for x in ids if x[0] == 1] == []


# =========================================================================================================
# C-VTRACE-14  a hand-edited ring 0 line fails the next run
# =========================================================================================================
def _line_no(lines, cid):
    ns = [i + 1 for i, x in enumerate(lines) if json.loads(x)["id"] == cid]
    assert len(ns) == 1
    return ns[0]


def _flip_hex(h):
    return ("0" if h[0] != "0" else "1") + h[1:]


def _tamper(env, lines, edits):
    out = list(lines)
    for cid, fn in edits:
        n = _line_no(out, cid)
        d = json.loads(out[n - 1])
        fn(d)
        out[n - 1] = dumps(d)
    env.put_m(join(out))


def _other_rows(env):
    """Rows with the same inputs (so the same input_hash) but another slug / another stage: one fault only."""
    gizmo = env.gate("codebase", CODE_FILES, slug="acme-gizmo")[0]
    staging_like = env.gate("staging", CODE_FILES)[0]
    return gizmo, staging_like


@pytest.mark.parametrize("key", ["14a", "14b", "14c", "14d", "14e", "14f", "14g"])
def test_c_vtrace_14_hand_edit_fails_next_run(tmp_path, key):
    """C-VTRACE-14 rows 14a..14g: exact finding lines `marks_line <n> <code> <id>`, exit 1, M bytes unchanged (14g: exit 0)."""
    need_tool("tw")
    fx = load_fixture("C-VTRACE-14", "marks")
    assert key in fx["cases"]
    env = Env(tmp_path, statuses={"tests/test_b.py::test_c_wid_05_retire_two_steps": "fail"})
    lines = good_m_by_writer(env)
    assert json.loads(lines[_line_no(lines, "C-WID-05") - 1])["result"] == "fail"
    n3, n5, n2 = _line_no(lines, "C-WID-03"), _line_no(lines, "C-WID-05"), _line_no(lines, "C-WID-02")
    flip = lambda d: d.update(input_sha256=_flip_hex(d["input_sha256"]))
    if key == "14a":
        _tamper(env, lines, [("C-WID-03", flip)])
        want = ["marks_line %d hash_mismatch C-WID-03" % n3]
    elif key == "14b":
        # a hand edit fail -> pass, no gate rerun: `from` still names the latest codebase row in ledger.jsonl order
        assert json.loads(lines[n5 - 1])["from"] == _ledger_codebase_rows(env)[-1]
        _tamper(env, lines, [("C-WID-05", lambda d: d.update(result="pass"))])
        # the kept run file looks newer than M: a rule that reads file times would skip the check; the claim says no file time
        kf = os.path.join(env.repo, ".truth/trace/%s/run.json" % SLUG)
        later = os.stat(env.m).st_mtime + 3600
        os.utime(kf, (later, later))
        want = ["marks_line %d result_mismatch C-WID-05" % n5]
    elif key == "14c":
        gizmo, _ = _other_rows(env)
        _tamper(env, lines, [("C-WID-03", lambda d: d.update({"from": gizmo}))])
        want = ["marks_line %d no_row C-WID-03" % n3]
    elif key == "14d":
        _, stg = _other_rows(env)
        _tamper(env, lines, [("C-WID-03", lambda d: d.update({"from": stg}))])
        want = ["marks_line %d no_row C-WID-03" % n3]
    elif key == "14e":
        _tamper(env, lines, [("C-WID-03", lambda d: d.update(commit="1" * 40))])
        want = ["marks_line %d commit_mismatch C-WID-03" % n3]
    elif key == "14f":
        _tamper(env, lines, [("C-WID-02", flip), ("C-WID-05", lambda d: d.update(commit="1" * 40))])
        want = ["marks_line %d hash_mismatch C-WID-02" % n2, "marks_line %d commit_mismatch C-WID-05" % n5]
    else:
        want = []
    before = env.m_bytes()
    code, so, se = run_tw(env.repo, SLUG)
    assert sorted(findings(so)) == sorted(want), "findings %r, want %r" % (findings(so), want)
    assert code == (0 if key == "14g" else 1), "exit %s" % code
    assert env.m_bytes() == before, "TW changed M in a 14 case (it appends nothing)"


@pytest.mark.parametrize("variant,want", [("tamper", "fail"), ("flip", "pass")])
def test_c_vtrace_14d_newer_row_follows_newer_row(tmp_path, variant, want):
    """C-VTRACE-14 (d): result_mismatch only when `from` names the latest gate row; with a newer row the claim's verdict follows that row."""
    need_tool("tw")
    load_fixture("C-VTRACE-14", "marks")
    t5 = "tests/test_b.py::test_c_wid_05_retire_two_steps"
    env = Env(tmp_path, statuses={t5: "fail"})
    lines = good_m_by_writer(env)
    n5 = _line_no(lines, "C-WID-05")
    old = json.loads(lines[n5 - 1])
    assert old["result"] == "fail" and old["from"] == _ledger_codebase_rows(env)[-1]
    if variant == "tamper":  # a hand edit on a line that names an OLDER row once a newer row exists: (d) does not apply to it
        _tamper(env, lines, [("C-WID-05", lambda d: d.update(result="pass"))])
    p = os.path.join(env.repo, ".truth/trace/%s/run.json" % SLUG)
    with open(p, encoding="utf-8") as f:
        res = json.load(f)["results"]
    if variant == "flip":  # the fixed test now passes: the newer row says pass, the old line says fail
        res[t5] = "pass"
    env.codebase(res)  # the gate reruns on the same bytes: a newer ledger row
    new_row = env.rows["codebase"][0]
    assert new_row != old["from"] and _ledger_codebase_rows(env)[-1] == new_row
    code, so, se = run_tw(env.repo, SLUG)
    assert findings(so) == [], "a line naming an older row must not read result_mismatch: %r" % findings(so)
    assert code == 0, "exit %s: %r" % (code, so[-200:])
    c5 = [json.loads(x) for x in env.m_lines() if json.loads(x)["id"] == "C-WID-05"]
    assert (c5[-1]["from"], c5[-1]["result"]) == (new_row, want), "the verdict must follow the newer row: %r" % c5[-1]


@pytest.mark.parametrize("ring", [0, 2])
def test_c_vtrace_14d_none_rings_0_2(tmp_path, ring):
    """C-VTRACE-14 check 14h (part d): on a good M, the source a latest line cites vanishes so the recompute reads `none`: at ring 0 and
    at ring 2 that never reads result_mismatch (exit 0), the old lines stay byte for byte, and the writer appends a fresh `none` line
    for that id (C-VTRACE-13, 16). Same rule as 07f at ring 1. Note: TW is also the writer, so the exit 0 run is the run that appends."""
    need_tool("tw")
    load_fixture("C-VTRACE-14", "marks")
    if ring == 0:
        env = Env(tmp_path)
        good_m_by_writer(env)
        repo, slug, cid, m = env.repo, SLUG, "C-WID-05", env.m
        kf = os.path.join(repo, ".truth/trace/%s/run.json" % SLUG)

        def vanish():  # the kept run file loses every result of tests/test_b.py: C-WID-05 has no member left, so it recomputes `none`
            with open(kf, encoding="utf-8") as f:
                d = json.load(f)
            gone = [k for k in d["results"] if k.startswith("tests/test_b.py::")]
            assert gone, "precondition: test_b.py results exist"
            for k in gone:
                del d["results"][k]
            write(repo, ".truth/trace/%s/run.json" % SLUG, json.dumps(d, indent=1, sort_keys=True) + "\n")
        src_from = env.rows["codebase"][0]
    else:
        import test_vtrace_results as R  # the staging-qa world with owner picks and a real mike-test gate row (B_o)
        w = R.qa_world2(tmp_path, [(1, 1)], {1: ("pass", "")})
        repo, slug, cid = w.repo, "acme", "E-ACME-01"
        m = os.path.join(repo, ".truth/trace/acme/marks.jsonl")
        code, so, se = run_tw(repo, slug)
        assert code == 0, "TW refused a clean ring 2 state: %r" % (so + se)[-300:]

        def vanish():  # the owner picks file goes: no pick for the check, so the E recomputes `none`
            os.remove(w.p(w.MT))
        src_from = R.last_row(repo, "acme", "mike-test")["id"]

    def lines():
        with open(m, "rb") as f:
            return [json.loads(x) for x in f.read().decode("utf-8").split("\n") if x]

    def mine(ls):
        return [x for x in ls if x["ring"] == ring and x["id"] == cid]

    with open(m, "rb") as f:
        before = f.read()
    old = mine(lines())
    assert len(old) == 1 and old[0]["result"] == "pass" and old[0]["from"] == str(src_from), "precondition: one good pass line %r" % old  # T-PRE
    vanish()
    code, so, se = run_tw(repo, slug)
    assert "result_mismatch" not in so + se, "a vanished source read as result_mismatch at ring %d: %r" % (ring, so[-300:])
    assert code == 0 and findings(so) == [], "exit %s findings %r" % (code, findings(so))
    with open(m, "rb") as f:
        after = f.read()
    assert after[:len(before)] == before, "TW changed old lines of M"
    fresh = mine(lines())
    assert len(fresh) == 2 and fresh[-1]["result"] == "none", "no fresh `none` line for %s at ring %d: %r" % (cid, ring, fresh)
    assert fresh[-1]["from"] == old[0]["from"] and fresh[-1]["input_sha256"] == old[0]["input_sha256"]
    code2, so2, se2 = run_tw(repo, slug)  # the fresh none line is itself good: the next run finds nothing and appends nothing
    assert code2 == 0 and findings(so2) == [] and "result_mismatch" not in so2 + se2
    with open(m, "rb") as f:
        assert f.read() == after, "a second run appended again"


# =========================================================================================================
# C-VTRACE-15  ring 3 against the packet
# =========================================================================================================
def _ring3_env(tmp):
    env = Env(tmp, packet=True)
    lines = [dumps(env.mark(3, "E-WID-%02d" % n, "pass")) for n in (1, 2, 3)]
    env.put_m(join(lines))
    return env, lines


@pytest.mark.parametrize("key", ["15a", "15b", "15c", "15d", "15e"])
def test_c_vtrace_15_ring3_against_packet(tmp_path, key):
    """C-VTRACE-15 rows 15a..15e: ring 3 lines checked against the packet, not the ledger; findings per the claim."""
    need_tool("tw")
    fx = load_fixture("C-VTRACE-15", "marks")
    assert key in fx["cases"]
    env, lines = _ring3_env(tmp_path)
    assert all(valid_mark_line(x) for x in lines) and len(lines) == 3
    want = []
    if key == "15b":
        d = json.loads(lines[1])
        d["input_sha256"] = _flip_hex(d["input_sha256"])
        lines[1] = dumps(d)
        want = ["marks_line 2 hash_mismatch E-WID-02"]
    elif key == "15c":
        lines[1] = dumps(dict(json.loads(lines[1]), **{"from": "P-acme-widget-09"}))
        want = ["marks_line 2 no_packet E-WID-02"]
    elif key == "15d":
        env.signoff(["E-WID-02"], ["owner-b"], "no")  # a later row: one signer now says no; the packet hash is current
        want = ["marks_line 2 result_mismatch E-WID-02"]
    elif key == "15e":
        lines[1] = dumps(dict(json.loads(lines[1]), **{"from": env.rows["codebase"][0]}))  # a ledger row id
        want = ["marks_line 2 no_packet E-WID-02"]
    env.put_m(join(lines))
    before = env.m_bytes()
    code, so, se = run_tw(env.repo, SLUG)
    assert findings(so) == want, "findings %r, want %r" % (findings(so), want)
    if want:
        assert code == 1 and env.m_bytes() == before, "a faulty ring 3 line must exit 1 and append nothing"
    else:
        assert code == 0
        after = env.m_bytes()
        assert after[:len(before)] == before, "TW changed old ring 3 lines"
        new = after[len(before):].decode("utf-8").split("\n")[:-1]  # the ring 0 lines TW owes from the kept run file
        assert sorted(_ring_ids(new)) == sorted((0, "C-WID-%02d" % k) for k in range(1, 10))


# =========================================================================================================
# C-VTRACE-16  absence reads none, never green
# =========================================================================================================
IDS = {0: ["C-WID-%02d" % k for k in range(1, 10)], 1: ["R-WID-%02d" % k for k in range(1, 7)],
       2: ["E-WID-%02d" % k for k in range(1, 4)], 3: ["E-WID-%02d" % k for k in range(1, 4)]}
GREENISH = {"pass", "yes", "green", "closed"}


def _assert_all_none(doc):
    n = 0
    for ring, ids in IDS.items():
        for i in ids:
            assert word(doc, i, ring) == "none", "%s at ring %d does not read none" % (i, ring)
            n += 1
    assert n == 21
    seen = [v for _, v in walk(doc) if isinstance(v, str) and v.strip().lower() in GREENISH]
    assert seen == [], "green-family token in the output: %r" % seen[:3]


def _no_result_counts(doc):
    gaps = [v for _, v in walk(doc) if isinstance(v, dict) and v.get("word") == "NO_RESULT"]
    return {k: len([g for g in gaps if g.get("id", "").startswith(k + "-")]) for k in "CRE"}


@pytest.mark.parametrize("key", ["16a", "16b"])
def test_c_vtrace_16_missing_or_empty_marks(tmp_path, key):
    """C-VTRACE-16 rows 16a, 16b: no folder / zero bytes: exit 0, every id none, NO_RESULT 9 C / 6 R / 3+3 E, no file made."""
    need_tool("tv")
    fx = load_fixture("C-VTRACE-16", "marks")
    assert key in fx["cases"]
    env = Env(tmp_path)
    if key == "16a":
        shutil_rm = os.path.join(env.repo, ".truth", "trace", SLUG)
        assert os.path.isdir(shutil_rm)
        for f in os.listdir(shutil_rm):
            os.remove(os.path.join(shutil_rm, f))  # drop KF too: the folder holds no marks file
        os.rmdir(shutil_rm)
        assert not os.path.exists(env.m)
    else:
        env.put_m(b"")
        assert os.path.getsize(env.m) == 0
    code, doc = tv(env)
    assert code == 0 and doc["bad_input"] == []
    _assert_all_none(doc)
    assert _no_result_counts(doc) == {"C": 9, "R": 6, "E": 6}
    if key == "16a":
        assert not os.path.exists(env.m), "TV created the marks file"


@pytest.mark.parametrize("key", ["16c", "16d"])
def test_c_vtrace_16_unreadable_marks(tmp_path, key):
    """C-VTRACE-16 rows 16c, 16d: M is a directory / a symlink to a good file: marks_unreadable, exit 1, every id none."""
    need_tool("tv")
    fx = load_fixture("C-VTRACE-16", "marks")
    assert key in fx["cases"]
    env = Env(tmp_path)
    os.makedirs(os.path.dirname(env.m), exist_ok=True)
    if key == "16c":
        os.makedirs(env.m)
        assert os.path.isdir(env.m)
    else:
        good = os.path.join(env.tmp, "elsewhere.jsonl")
        with open(good, "w", encoding="utf-8") as f:
            f.write(join([dumps(env.mark(0, "C-WID-%02d" % k, "pass")) for k in (1, 2, 3)]))
        os.symlink(good, env.m)
        assert os.path.islink(env.m)
    code, doc = tv(env)
    assert code == 1
    assert [e.get("code") for e in doc["bad_input"]] == ["marks_unreadable"]
    _assert_all_none(doc)


def test_c_vtrace_16e_good_marks_still_read(tmp_path):
    """C-VTRACE-16 row 16e: the same repo with a good M reads pass where marks say pass, so none is not the answer for all."""
    need_tool("tv")
    load_fixture("C-VTRACE-16", "marks")
    env = Env(tmp_path)
    env.put_m(join([dumps(env.mark(0, "C-WID-%02d" % k, "pass")) for k in (1, 2, 3)]))
    code, doc = tv(env)
    assert code == 0 and doc["bad_input"] == []
    assert [word(doc, "C-WID-%02d" % k, 0) for k in range(1, 10)] == ["pass"] * 3 + ["none"] * 6
