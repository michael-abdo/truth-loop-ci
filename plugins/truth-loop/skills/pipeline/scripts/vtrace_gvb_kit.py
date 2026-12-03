"""Lane kit shared by test_vtrace_gaps.py, test_vtrace_view.py and test_vtrace_bounds.py (not a test file).

Imports cleanly with no trace_view.py / trace_marks.py present. JSON shape the lanes assume (open question 11, NOT signed;
the claims fix effects, never key names): DIR/<slug>.json holds `gaps` (list of {"word","id"}), `gaps_line` (the summary
string), `connected` ({"C","R","E"} counts), `test_source` ("handoff"|"map-only"), `bad_input` (list of {file,line,code,text}).
"""
import hashlib
import json
import os
import re
import sys

import vtrace_support as vs

WORDS = ["R_NO_E", "E_NO_R", "R_NO_C", "C_NO_R", "C_NO_TEST", "TEST_NO_C", "R_NO_CHECK", "C_NO_NAMED_TEST",
         "NO_SPEC_LAYER", "NO_CLAIMS_LAYER", "RING3_NO_IDS", "NO_RESULT"]
FOUR = ["R_NO_E", "E_NO_R", "R_NO_C", "C_NO_R"]
LAYER = ["NO_SPEC_LAYER", "NO_CLAIMS_LAYER", "RING3_NO_IDS"]
OWNER_STAMP = "2026-12-02T00:00:00Z"


def line_for(counts):
    """The summary line, written by hand from a {word: k} dict (zeros included, fixed order)."""
    return "gaps: %d (%s)" % (sum(counts.get(w, 0) for w in WORDS), ", ".join("%s %d" % (w, counts.get(w, 0)) for w in WORDS))


def rd(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def wr(root, rel, text):
    return vs.write(root, rel, text)


def sub_in(root, rel, old, new):
    """Replace exactly one occurrence in a scratch file (T-PRE: the old text must be there once)."""
    p = os.path.join(str(root), rel)
    t = rd(p)
    assert t.count(old) == 1, "precondition: %r occurs %d times in %s" % (old, t.count(old), rel)
    wr(root, rel, t.replace(old, new))


def drop_line(root, rel, startswith):
    """Delete the one line that starts with `startswith` (T-PRE: exactly one)."""
    p = os.path.join(str(root), rel)
    lines = rd(p).split("\n")
    hit = [i for i, l in enumerate(lines) if l.startswith(startswith)]
    assert len(hit) == 1, "precondition: %d lines start with %r in %s" % (len(hit), startswith, rel)
    del lines[hit[0]]
    wr(root, rel, "\n".join(lines))


def line_no(root, rel, startswith):
    """1-based line of the one line starting with `startswith` (the test's own grep)."""
    lines = rd(os.path.join(str(root), rel)).split("\n")
    hit = [i + 1 for i, l in enumerate(lines) if l.startswith(startswith)]
    assert len(hit) == 1, "precondition: %d lines start with %r in %s" % (len(hit), startswith, rel)
    return hit[0]


def run_view(repo, slug="acme-widget", out=None, board=None, env=None, extra=(), tool=None):
    argv = [sys.executable, "-I", tool or vs.need_tool("tv"), "--root", str(repo), "--slug", slug]
    if out is not None:
        argv += ["--out", str(out)]
    if board is not None:
        argv += ["--board", str(board)]
    return vs.sh(argv + list(extra), cwd=str(repo), env=env)


def view(repo, out, slug="acme-widget", board=None, env=None):
    """-> (exit, stdout, stderr, doc of DIR/<slug>.json)."""
    c, so, se = run_view(repo, slug, out, board, env)
    p = os.path.join(str(out), slug + ".json")
    assert os.path.isfile(p), "TV wrote no %s (exit %s, stderr %r)" % (p, c, se[-200:])
    with open(p, encoding="utf-8") as f:
        return c, so, se, json.load(f)


def gap_pairs(doc, words=None):
    g = doc.get("gaps")
    assert isinstance(g, list), "the JSON holds no `gaps` list"
    return sorted((e["word"], e["id"]) for e in g if words is None or e["word"] in words)


def gap_words(doc, words=None):
    return sorted(w for w, _ in gap_pairs(doc, words))


def ids_in(doc):
    out = set()
    for _, s in vs.walk_strings(doc):
        out.update(vs.STRICT_ID.findall(s))
    return out


def all_ids(area="WID"):
    return ({"E-%s-%02d" % (area, n) for n in range(1, 4)} | {"R-%s-%02d" % (area, n) for n in range(1, 7)}
            | {"C-%s-%02d" % (area, n) for n in range(1, 10)})


# ---- fixture pieces -------------------------------------------------------------------------------------
def handoff(root, slug="acme-widget", extra_ids=(), drop_file=None):
    """docs/specs/<slug>-handoff.json: pytest node ids read from the test files the repo holds (hand format of the staging handoff)."""
    ids = []
    for d, _, fs in os.walk(os.path.join(str(root), "tests")):
        for f in sorted(fs):
            rel = os.path.relpath(os.path.join(d, f), str(root)).replace(os.sep, "/")
            for m in re.finditer(r"^def (test_\w+)", rd(os.path.join(d, f)), re.M):
                ids.append("%s::%s" % (rel, m.group(1)))
    ids = sorted(set(ids) | set(extra_ids))
    wr(root, "docs/specs/%s-handoff.json" % slug, json.dumps({"version": 2, "slug": slug, "test_ids": ids}, indent=1, sort_keys=True) + "\n")
    return ids


def packet(root, slug="acme-widget", area="WID", n_e=3):
    el = [{"id": "E-%s-%02d" % (area, i), "sha256": "0" * 64, "signers": ["owner-a", "owner-b"]} for i in range(1, n_e + 1)]
    wr(root, "docs/design/review/%s-p01.json" % slug, json.dumps({"schema": "truth-design-packet/1", "slug": slug, "elements": el}, indent=1) + "\n")


def checks(root, slug="acme-widget", cover=(1, 2, 3, 4, 5, 6), exempt=()):
    s = 'schema = "truth-qa-checks/1"\nslug = "%s"\n\n' % slug
    for n in cover:
        s += '[[check]]\nid = "chk-%02d"\nrequirement = "R-WID-%02d"\nelement = "E-WID-%02d"\ntitle = "check %d"\n\n' % (n, n, vs.R_TO_E.get(n, 1), n)
    for n, why in exempt:
        s += '[[exempt]]\nrequirement = "R-WID-%02d"\nreason = "%s"\n\n' % (n, why)
    wr(root, "docs/qa/%s-checks.toml" % slug, s)


def marks(root, slug="acme-widget", ids=None, result="pass"):
    """Hand-written marks for every id of ring 3, 2, 1, 0 (21 lines for acme-widget)."""
    rows = []
    for ring, kind, n in ((3, "E", 3), (2, "E", 3), (1, "R", 6), (0, "C", 9)):
        for i in range(1, n + 1):
            rows.append({"schema": "truth-trace-mark/1", "ring": ring, "id": "%s-WID-%02d" % (kind, i), "result": result,
                         "from": "gate-1", "input_sha256": "0" * 64, "commit": "c" * 40, "at": OWNER_STAMP})
    wr(root, ".truth/trace/%s/marks.jsonl" % slug, "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
    return rows


def clean_variant(root, with_marks=True):
    """acme-widget where every claim has a named test, a packet exists, every R has a check, every id is marked."""
    vs.build_repo(root)
    wr(root, "tests/test_d.py", rd(os.path.join(str(root), "tests/test_d.py"))
       + "def test_c_wid_08_live_count():\n    assert True\n\ndef test_c_wid_09_survives_restart():\n    assert True\n\n")
    m = json.loads(rd(os.path.join(str(root), "docs/specs/acme-widget-claims-map.json")))
    m["claims"]["C-WID-09"]["tests"] = ["tests/test_d.py"]
    wr(root, "docs/specs/acme-widget-claims-map.json", json.dumps(m, indent=1, sort_keys=True) + "\n")
    handoff(root)
    packet(root)
    checks(root)
    if with_marks:
        marks(root)
    return str(root)


# ---- the seven shapes -----------------------------------------------------------------------------------
SHAPES = [  # slug, area, layers
    ("acme-widget", "WID", "dsc"), ("acme-gizmo", "GIZ", "ds"), ("acme-orb", "ORB", "dc"), ("acme-keg", "KEG", "d"),
    ("acme-lamp", "LMP", "s"), ("acme-nest", "NST", "c"), ("acme-pier", "PIR", "h")]


def shape_repo(root, shapes=SHAPES):
    """One feature per shape. The full one also holds a packet (so RING3_NO_IDS stays off it)."""
    vs.build_repo(root, features=(), init_git=True)
    for slug, area, layers in shapes:
        if "d" in layers:
            wr(root, "docs/design/%s-design.md" % slug, "# d\n\n" + "".join(vs._hdr("E", area, n, vs.E_TITLES[n]) + "\nBody.\n\n" for n in (1, 2, 3)))
        if "s" in layers:
            wr(root, "docs/specs/%s-spec.md" % slug, "# s\n\n" + "".join(
                vs._hdr("R", area, n, vs.R_TITLES[n]) + "\nElements: E-%s-%02d\n\nPass/fail: shown.\n\n" % (area, vs.R_TO_E[n]) for n in range(1, 7)))
        if "c" in layers:
            wr(root, "docs/specs/%s-claims.md" % slug, "# c\n\n" + "".join(
                vs._hdr("C", area, n, vs.C_TITLES[n]) + "\nCovers: R-%s-%02d\n\nText.\n\n" % (area, vs.C_TO_R[n]) for n in range(1, 10)))
            wr(root, "docs/specs/%s-claims-map.json" % slug, json.dumps({"claims": {"C-%s-%02d" % (area, n): {"tests": ["tests/t_%s.py" % area.lower()], "title": "t"} for n in range(1, 10)}}, sort_keys=True) + "\n")
        if "h" in layers:
            wr(root, "docs/specs/%s-handoff.json" % slug, json.dumps({"version": 2, "slug": slug, "test_ids": []}) + "\n")
        if layers == "dsc":
            packet(root, slug, area)
    return str(root)


# ---- snapshots ------------------------------------------------------------------------------------------
def snap_tree(root, skip=()):
    """{relative path: ('d',) or ('f', size, mode, sha256 | 'unreadable')} for every file AND folder under root."""
    out = {}
    root = str(root)
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in skip)
        for n in dirs:
            out[os.path.relpath(os.path.join(d, n), root)] = ("d", os.stat(os.path.join(d, n)).st_mode)
        for n in sorted(files):
            p = os.path.join(d, n)
            st = os.stat(p)
            try:
                with open(p, "rb") as fh:
                    h = hashlib.sha256(fh.read()).hexdigest()
            except OSError:
                h = "unreadable"
            out[os.path.relpath(p, root)] = ("f", st.st_size, st.st_mode, h)
    return out


def diff_keys(a, b):
    return sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
