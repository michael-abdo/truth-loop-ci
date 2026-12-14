"""Shared helpers of the V-trace test lanes (the 49 V-trace claims of docs/specs/v-trace-claims.md).

Not a test file. Every lane file imports it; it imports cleanly at BASE (no trace_view.py / trace_marks.py needed).

  need_tool(name)   assert the script exists (plain message, never a skip); TV / TW paths can be pointed elsewhere
                    through env TRUTH_LOOP_TV / TRUTH_LOOP_TW (the null-target stand-in proof uses this)
  base_text(rel)    text of a file at BASE (the named SHA, else the commit whose plugin tree hash is pinned); hash-checked
  build_repo(...)   the hand-written fixtures of 0.3: acme-widget (3 E, 6 R, 9 C, 11 tests over 4 files), acme-gizmo, acme-orb
  run_tv / run_tw   drive the tools with the command lines of open question 11's default (flags below)
  snapshot / walk   whole-tree byte snapshots and a recursive JSON walker (for the tripwire checks)

Command-line default assumed (open question 11, NOT signed): the claims fix effects, never command lines.
  trace_view.py  --root REPO --slug SLUG|all --out DIR [--board BD_FILE]      exit 0 clean, 1 findings, 2 refusal
  trace_marks.py --root REPO --slug SLUG                                      exit 0 clean, 1 findings, 2 refusal
  one JSON per feature: DIR/<slug>.json
"""
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
REPO_ROOT = os.path.abspath(os.path.join(PLUGIN, ".."))

BASE_SHA = "fe4be42c28f8e443c02a36babc164ee004abb3d5"
BASE_TREE = "733440948da9b8f41cdfc806c922895f36f577da"
BASE_FILE_SHA = {
    "skills/pipeline/scripts/codebase_gate.py": "fdd2ea467f1363c6a78b1f446461a949f206e294d2d5d7f86abd6a11d9765163",
}
GATE_REL = "skills/pipeline/scripts/codebase_gate.py"

AREAS = {"acme-widget": "WID", "acme-gizmo": "GIZ", "acme-orb": "ORB"}
STRICT_ID = re.compile(r"(?<![A-Za-z0-9_-])[ERC]-[A-Z0-9]+-[0-9]{2,}(?![A-Za-z0-9_-])")


# ---------------------------------------------------------------------------------------------------------
# tools under test: absent at BASE, so need_tool reads RED through its own assert
# ---------------------------------------------------------------------------------------------------------
def tool_path(which):
    """which: 'tv' or 'tw'. Env TRUTH_LOOP_TV / TRUTH_LOOP_TW overrides (test-only stand-ins)."""
    env = os.environ.get("TRUTH_LOOP_" + which.upper())
    if env:
        return env
    name = {"tv": "trace_view.py", "tw": "trace_marks.py"}[which]
    return os.path.join(HERE, name)


def need_tool(which):
    p = tool_path(which)
    assert os.path.isfile(p), "%s does not exist at %s (the thing under test is absent: RED, never a skip)" % (
        {"tv": "trace_view.py", "tw": "trace_marks.py"}[which], p)
    return p


def need_page_gen():
    p = os.environ.get("TRUTH_LOOP_PAGE_GEN", "")
    assert p, "TRUTH_LOOP_PAGE_GEN is unset: the page generator lives outside this repo (open question 13); RED, never a skip"
    assert os.path.isfile(p), "TRUTH_LOOP_PAGE_GEN names no file: %s" % p
    return p


def sh(argv, cwd=None, env=None, timeout=120):
    e = dict(os.environ)
    e.update(env or {})
    r = subprocess.run(argv, cwd=cwd, env=e, capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout, r.stderr


def run_tv(repo, slug="acme-widget", out=None, board=None, extra=()):
    """view(REPO, slug or all, board=BD, out=DIR) -> (exit, stdout, stderr)."""
    argv = [sys.executable, "-I", need_tool("tv"), "--root", str(repo), "--slug", slug]
    if out is not None:
        argv += ["--out", str(out)]
    if board is not None:
        argv += ["--board", str(board)]
    return sh(argv + list(extra), cwd=str(repo))


def run_tw(repo, slug="acme-widget", extra=()):
    """marks(REPO, slug) -> (exit, stdout, stderr)."""
    argv = [sys.executable, "-I", need_tool("tw"), "--root", str(repo), "--slug", slug]
    return sh(argv + list(extra), cwd=str(repo))


def view_json(repo, out, slug="acme-widget", board=None, extra=()):
    """Run TV, then read DIR/<slug>.json. Returns (exit, doc). The doc is read, never trusted for expected values."""
    code, so, se = run_tv(repo, slug, out, board, extra)
    p = os.path.join(str(out), slug + ".json")
    assert os.path.isfile(p), "TV wrote no %s (exit %s, stderr %r)" % (p, code, se[-200:])
    with open(p, encoding="utf-8") as f:
        return code, json.load(f)


# ---------------------------------------------------------------------------------------------------------
# BASE
# ---------------------------------------------------------------------------------------------------------
def _git(*a):
    return sh(["git", "-C", REPO_ROOT] + list(a))


def commit_with_tree(tree):
    """Some commit whose plugins/truth-loop tree hash equals `tree`; None when no commit holds it (the caller's assert reads RED)."""
    c, out, _ = _git("rev-list", "--all")
    if c != 0:
        return None
    for h in out.split():
        c, t, _ = _git("rev-parse", h + ":plugins/truth-loop")
        if c == 0 and t.strip() == tree:
            return h
    return None


def base_commit():
    """The named SHA when present, else the commit whose plugin tree hash is the pinned tree hash.
    None when neither exists (the caller's assert reads RED; never a skip)."""
    c, _, _ = _git("cat-file", "-e", BASE_SHA + "^{commit}")
    if c == 0:
        return BASE_SHA
    return commit_with_tree(BASE_TREE)


def base_text(rel):
    """Text of plugins/truth-loop/<rel> at BASE, after the sha256 table of the claims doc is checked."""
    c = base_commit()
    assert c, "BASE not found: neither %s nor a commit holding plugin tree %s (RED, never a skip)" % (BASE_SHA, BASE_TREE)
    code, _, _ = _git("cat-file", "-e", c + ":plugins/truth-loop/" + rel)
    assert code == 0, "BASE %s holds no %s" % (c[:7], rel)
    r = subprocess.run(["git", "-C", REPO_ROOT, "show", c + ":plugins/truth-loop/" + rel], capture_output=True)
    assert r.returncode == 0
    want = BASE_FILE_SHA.get(rel)
    if want:
        assert hashlib.sha256(r.stdout).hexdigest() == want, "base text of %s does not hash as the claims doc says" % rel
    return r.stdout.decode("utf-8")


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


# ---------------------------------------------------------------------------------------------------------
# fixtures of 0.3 (hand-written; invented names only)
# ---------------------------------------------------------------------------------------------------------
E_TITLES = {1: "Widgets list their parts", 2: "A widget shows its status", 3: "A widget can be retired"}
R_TITLES = {1: "Parts are listed", 2: "Parts count is shown", 3: "Status reads Paid or Open", 4: "Status has a date",
            5: "Retire asks twice", 6: "Retired widgets hide"}
R_TO_E = {1: 1, 2: 1, 3: 2, 4: 2, 5: 3, 6: 3}
C_TITLES = {1: "Parts list in order", 2: "Count equals parts", 3: "Status word is exact", 4: "Status date is ISO",
            5: "Retire needs two steps", 6: "Retired widgets are hidden", 7: "Parts list survives retire",
            8: "Count updates live", 9: "Status survives restart"}
C_TO_R = {1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 1, 8: 2, 9: 3}
# named tests (runner node ids <file>::<name>): 11 test ids over 4 files
TESTS = {
    "tests/test_a.py": ["test_c_wid_01_parts_in_order", "test_c_wid_02_count_equals_parts", "test_c_wid_03_status_exact"],
    "tests/test_b.py": ["test_c_wid_04_status_date", "test_c_wid_05_retire_two_steps"],
    "tests/test_c.py": ["test_c_wid_06_hidden_one", "test_c_wid_06_hidden_two", "test_c_wid_07_survives_a"],
    "tests/test_d.py": ["test_c_wid_07_survives_b", "test_live_one", "test_live_two"],
}
# claims map: C-WID-08 lists tests/test_d.py (no named test: grain file); C-WID-09 lists nothing
MAP_TESTS = {1: ["tests/test_a.py"], 2: ["tests/test_a.py"], 3: ["tests/test_a.py"], 4: ["tests/test_b.py"],
             5: ["tests/test_b.py"], 6: ["tests/test_c.py"], 7: ["tests/test_c.py", "tests/test_d.py"],
             8: ["tests/test_d.py"], 9: []}


def _hdr(kind, area, n, title):
    return "#### %s-%s-%02d · %s\n" % (kind, area, n, title)


def design_text(slug="acme-widget"):
    area = AREAS[slug]
    out = "# %s design\n\n" % slug
    for n in range(1, 4):
        out += _hdr("E", area, n, E_TITLES[n]) + "\nBody of element %d.\n\n" % n
    return out


def spec_text(slug="acme-widget"):
    area = AREAS[slug]
    out = "# %s spec\n\n" % slug
    for n in range(1, 7):
        out += _hdr("R", area, n, R_TITLES[n]) + "\nElements: E-%s-%02d\n\nPass/fail: the page shows it.\n\n" % (area, R_TO_E[n])
    return out


def claims_text(slug="acme-widget"):
    area = AREAS[slug]
    out = "# %s claims\n\n" % slug
    for n in range(1, 10):
        out += _hdr("C", area, n, C_TITLES[n]) + "\nCovers: R-%s-%02d\n\nPredicate. Text %d.\n\n" % (area, C_TO_R[n], n)
    return out


def map_obj(slug="acme-widget"):
    area = AREAS[slug]
    return {"claims": {"C-%s-%02d" % (area, n): {"tests": list(MAP_TESTS[n]), "title": C_TITLES[n]} for n in range(1, 10)}}


def test_file_text(names):
    return "".join("def %s():\n    assert True\n\n" % n for n in names)


def write(root, rel, text):
    p = os.path.join(str(root), rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return p


def build_repo(root, features=("acme-widget",), orb=False, init_git=True):
    """A scratch git repo (never a real project). acme-orb has a design and claims, no spec (NO_SPEC_LAYER)."""
    root = str(root)
    os.makedirs(root, exist_ok=True)
    if init_git:
        sh(["git", "init", "-q", root])
        sh(["git", "-C", root, "config", "user.email", "t@example.invalid"])
        sh(["git", "-C", root, "config", "user.name", "t"])
    feats = list(features) + (["acme-orb"] if orb else [])
    for slug in feats:
        area = AREAS[slug]
        write(root, "docs/design/%s-design.md" % slug, design_text(slug))
        if slug != "acme-orb":
            write(root, "docs/specs/%s-spec.md" % slug, spec_text(slug))
        write(root, "docs/specs/%s-claims.md" % slug, claims_text(slug))
        m = map_obj(slug)
        write(root, "docs/specs/%s-claims-map.json" % slug, json.dumps(m, indent=1, sort_keys=True) + "\n")
        if slug == "acme-widget":
            for rel, names in TESTS.items():
                write(root, rel, test_file_text(names))
        else:
            # gizmo/orb: renamed copies of the same shape, area in the test names
            for rel, names in TESTS.items():
                r2 = rel.replace("tests/", "tests/%s_" % area.lower())
                write(root, r2, test_file_text([n.replace("_wid_", "_%s_" % area.lower()) for n in names]))
            m2 = m
            for c in m2["claims"].values():
                c["tests"] = [t.replace("tests/", "tests/%s_" % area.lower()) for t in c["tests"]]
            write(root, "docs/specs/%s-claims-map.json" % slug, json.dumps(m2, indent=1, sort_keys=True) + "\n")
    return root


def grep_ids(path, kind):
    """The test's own grep: ids defined by a header line `#### <kind>-AREA-NN · title` in one file."""
    ids = {}
    pat = re.compile(r"^#### (%s-[A-Z0-9]+-[0-9]{2,}) · (.*)$" % kind)
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = pat.match(line.rstrip("\n"))
            if m:
                ids[m.group(1)] = m.group(2)
    return ids


# ---------------------------------------------------------------------------------------------------------
# snapshots and walkers
# ---------------------------------------------------------------------------------------------------------
def snapshot(root, skip=(".git",)):
    """{relative path: sha256} of every file under root (a before/after snapshot)."""
    out = {}
    root = str(root)
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in skip)
        for f in sorted(files):
            p = os.path.join(d, f)
            rel = os.path.relpath(p, root)
            try:
                with open(p, "rb") as fh:
                    out[rel] = hashlib.sha256(fh.read()).hexdigest()
            except OSError:
                out[rel] = "unreadable"
    return out


def walk(obj, path=()):
    """Yield (path, value) for every node of a JSON document, depth first (T-COUNT: callers count what they walked)."""
    yield path, obj
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(v, path + (k,))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk(v, path + (i,))


def walk_strings(obj):
    return [(p, v) for p, v in walk(obj) if isinstance(v, str)]


def load_fixture(claim, lane):
    """The stored known-bad record fixtures/known-bad-vtrace/<claim>.<lane>.json (a missing file reads RED)."""
    p = os.path.join(PLUGIN, "fixtures", "known-bad-vtrace", "%s.%s.json" % (claim, lane))
    assert os.path.isfile(p), "fixture %s is missing" % p
    with open(p, encoding="utf-8") as f:
        d = json.load(f)
    assert d.get("claim") == claim and d.get("lane") == lane, "fixture %s names another claim or lane" % p
    return d


# ---------------------------------------------------------------------------------------------------------
# BD (stub board) and PAGE (stub page) of 0.1
# ---------------------------------------------------------------------------------------------------------
def write_board(path, items, read_at=None):
    """BD: {"read_at": text|null, "items": [...]} (open question 11 default); the call log is the file next to it."""
    with open(str(path), "w", encoding="utf-8") as f:
        json.dump({"read_at": read_at, "items": items}, f, indent=1, sort_keys=True)
        f.write("\n")
    return str(path)


def board_item(key, kind="task", ring=0, targets=(), step="build", status="running", heartbeat=None,
               feature="acme-widget", waits_on=None, run_id=None):
    return {"Key": key, "kind": kind, "Ring": ring, "Targets": list(targets), "Step": step, "Status": status,
            "Last heartbeat": heartbeat, "Feature": feature, "Waits on": waits_on, "Run id": run_id}


PAGE_BEGIN = "<!-- TRACE:BEGIN -->"
PAGE_END = "<!-- TRACE:END -->"


def page_text(with_trace=True, trace_body="", status_body='{"status":"ok"}'):
    t = ""
    if with_trace:
        t = "%s\n%s\n%s\n" % (PAGE_BEGIN, trace_body, PAGE_END)
    return ("<html><body>\n<!-- STATUS:BEGIN -->\n%s\n<!-- STATUS:END -->\n"
            "<section id=\"tab-a\">tab a</section>\n%s<section id=\"tab-b\">tab b</section>\n</body></html>\n") % (status_body, t)
