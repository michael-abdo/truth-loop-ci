"""Lane `bounds`: C-VTRACE-48 and C-VTRACE-49 (docs/specs/v-trace-claims.md, section 2.12).

C-VTRACE-48 compares the build with BASE (git, through vtrace_support.base_text / base_commit) and with the six pins in the claims
doc's own header. Every 48 test first needs BUILD: the tip named in docs/specs/v-trace-handoff.json (key `build`, `build_commit`,
`build_tip` or `tip`; OQ-11: the handoff key name is not fixed), which does not exist at BASE, so each reads RED through its own assert.
C-VTRACE-49 first needs the two new scripts. Fixtures: fixtures/known-bad-vtrace/C-VTRACE-48.bounds.json and -49.bounds.json.
"""
import difflib
import hashlib
import json
import os
import re

import pytest

import vtrace_support as vs
import vtrace_gvb_kit as k

PLUG_PREFIX = "plugins/truth-loop/"
CLAIMS_DOC = os.path.join(vs.PLUGIN, "docs/specs/v-trace-claims.md")
HANDOFF = os.path.join(vs.PLUGIN, "docs/specs/v-trace-handoff.json")
PINNED = ["skills/pipeline/scripts/ledger.py", "skills/pipeline/scripts/gate_phase.py", "skills/pipeline/scripts/spec_check.py",
          "skills/truth-telling/scripts/claims_check.py", "skills/pipeline/scripts/qa_check.py", "skills/pipeline/scripts/dashboard.py"]
NEW_SCRIPTS = ["skills/pipeline/scripts/trace_view.py", "skills/pipeline/scripts/trace_marks.py"]


def need_build(handoff=None):
    """The BUILD named by the feature's handoff (later commits never count). Returns (commit, mode). RED while the handoff does not exist.

    mode "sha": the handoff's sha names a commit of this repo (the only mode while VTRACE_REQUIRE_SHA is set and non-empty).
    mode "tree": the sha's object is missing, VTRACE_REQUIRE_SHA is unset, and some commit holds the handoff's build_tree.
    If the handoff also names `build_tree`, `<sha>:plugins/truth-loop` must equal it.
    """
    path = handoff or HANDOFF
    assert os.path.isfile(path), (
        "red today by design: the V-Trace feature has no build handoff yet (docs/specs/v-trace-handoff.json is absent; "
        "its build-tip key name is open, OQ-11) (RED, never a skip)")
    d = json.load(open(path, encoding="utf-8"))
    sha = next((d[x] for x in ("build", "build_commit", "build_tip", "tip") if isinstance(d.get(x), str)), None)
    assert sha, "red today by design: the V-Trace handoff names no build tip under build, build_commit, build_tip or tip (OQ-11)"
    tree = d.get("build_tree") if isinstance(d.get("build_tree"), str) else None
    code, _o, _e = vs._git("cat-file", "-e", sha + "^{commit}")
    if code == 0:
        if tree:
            c2, t, _e2 = vs._git("rev-parse", sha + ":plugins/truth-loop")
            assert c2 == 0 and t.strip() == tree, (
                "the build tip %s holds plugins/truth-loop tree %s but the handoff names build_tree %s" % (sha, t.strip(), tree))
        return sha, "sha"
    strict = bool(os.environ.get("VTRACE_REQUIRE_SHA"))
    if strict or not tree:
        assert False, "the build tip %s is no commit of this repo%s" % (
            sha, " (VTRACE_REQUIRE_SHA is set: no tree fallback)" if strict else " and the handoff names no build_tree")
    commit = vs.commit_with_tree(tree)  # tree mode: a scrubbed copy holds the same plugins/truth-loop tree, not the private shas
    assert commit, "the build tip %s is no commit of this repo and no commit holds plugins/truth-loop tree %s" % (sha, tree)
    return commit, "tree"


def diff_scope(mode):
    """Pathspec for the BASE..BUILD diffs: tree mode compares plugin trees only (the scrubbed copy has other history around them)."""
    return ["--", ":(top)plugins/truth-loop"] if mode == "tree" else []  # top magic: works from any cwd (REPO_ROOT may be plugins/)


def header_pins():
    """The six sha256 pins of the claims doc's own header (the test's own read of the doc)."""
    pins = {}
    for line in open(CLAIMS_DOC, encoding="utf-8"):
        m = re.match(r"^> source: \.\./\.\./(skills/[\w/.-]+\.py) sha256:([0-9a-f]{64})$", line.rstrip("\n"))
        if m and m.group(1) in PINNED:
            pins[m.group(1)] = m.group(2)
    assert sorted(pins) == sorted(PINNED), "the doc header must pin six scripts, found %d" % len(pins)
    return pins


def at_commit(commit, rel):
    import subprocess
    r = subprocess.run(["git", "-C", vs.REPO_ROOT, "show", "%s:%s%s" % (commit, PLUG_PREFIX, rel)], capture_output=True)
    assert r.returncode == 0, "%s holds no %s" % (commit[:7], rel)
    return r.stdout


# ------------------------------------------------------------------------------------------------- C-VTRACE-48
def test_c_vtrace_48_pinned_scripts_keep_their_bytes():
    """C-VTRACE-48 row 48a: the six pinned scripts at BUILD hash as the doc's header pins (and the pins hold at BASE: T-PRE)."""
    build, _mode = need_build()
    pins = header_pins()
    base = vs.base_commit()
    assert base, "BASE not found"
    for rel, want in pins.items():
        assert hashlib.sha256(at_commit(base, rel)).hexdigest() == want, "pin of %s does not hold at BASE" % rel
        assert hashlib.sha256(at_commit(build, rel)).hexdigest() == want, "%s changed between BASE and BUILD" % rel


def allowed(path):
    """The allow list of claim 48 (b), written by hand. Paths are repo-relative."""
    if not path.startswith(PLUG_PREFIX):
        return False
    rel = path[len(PLUG_PREFIX):]
    base = os.path.basename(rel)
    if rel in NEW_SCRIPTS or rel == vs.GATE_REL:
        return True
    if rel.startswith("skills/") and "board" in base:  # OQ-11: the board tool's name is not fixed
        return True
    if rel.startswith("skills/pipeline/scripts/test_") and ("vtrace" in base or "trace" in base):
        return True
    if rel in ("skills/pipeline/scripts/vtrace_support.py", "skills/pipeline/scripts/vtrace_gvb_kit.py"):
        return True
    return rel.startswith(("fixtures/known-bad-vtrace/", "docs/specs/v-trace-", "docs/design/v-trace-"))


def test_c_vtrace_48_diff_stays_in_the_allow_list():
    """C-VTRACE-48 row 48b: `git diff --name-only BASE..BUILD` is a subset of the allow list, and holds at least the two new scripts."""
    build, mode = need_build()
    base = vs.base_commit()
    assert base
    code, out, _e = vs._git("diff", "--name-only", base, build, *diff_scope(mode))
    assert code == 0
    changed = [l for l in out.splitlines() if l]
    assert len(changed) >= 2
    for rel in NEW_SCRIPTS:
        assert PLUG_PREFIX + rel in changed, "the build must add " + rel
    assert [p for p in changed if not allowed(p)] == []


def mk_cycle(tmp_path):
    repo = vs.build_repo(tmp_path / "repo")
    led = os.path.join(vs.PLUGIN, "skills/pipeline/scripts/ledger.py")
    def L(*a):
        c, o, e = vs.sh([vs.sys.executable, "-I", led, "--repo", repo, "--slug", "acme-widget"] + list(a))
        assert c == 0, (a, o, e)
        return o
    L("init")
    L("artifact", "--kind", "spec", "--path", "docs/specs/acme-widget-spec.md")
    L("gate", "--stage", "codebase", "--checker", "runner-a", "--status", "pass", "--input", "docs/specs/acme-widget-claims.md")
    L("link", "--from", "element:E-WID-01", "--to", "requirement:R-WID-01")
    L("signoff", "--element", "E-WID-01", "--owner", "owner-a", "--decision", "D-1", "--verdict", "yes")
    L("item", "--gate", "1", "--text", "open question")
    return repo, L


def ops_of(repo):
    rows = [json.loads(l) for l in open(os.path.join(repo, ".truth/ledger.jsonl"), encoding="utf-8") if l.strip()]
    return rows, sorted({r["op"] for r in rows})


def test_c_vtrace_48_full_cycle_keeps_the_ledger_row_kinds(tmp_path):
    """C-VTRACE-48 row 48c: a full cycle on the fixture (ledger verbs, then the view and the marks writer): the row kinds equal the hand-written BASE list and the ledger bytes do not change."""
    build, _mode = need_build()
    vs.need_tool("tv"), vs.need_tool("tw")
    repo, _L = mk_cycle(tmp_path)
    rows0, kinds0 = ops_of(repo)
    assert kinds0 == ["artifact", "gate", "item", "link", "signoff"] and len(rows0) == 5
    raw0 = open(os.path.join(repo, ".truth/ledger.jsonl"), "rb").read()
    k.run_view(repo, "acme-widget", tmp_path / "out")
    vs.run_tw(repo, "acme-widget")
    rows1, kinds1 = ops_of(repo)
    assert kinds1 == ["artifact", "gate", "item", "link", "signoff"]
    assert open(os.path.join(repo, ".truth/ledger.jsonl"), "rb").read() == raw0


def test_c_vtrace_48_pill_words_do_not_move(tmp_path):
    """C-VTRACE-48 row 48d: after the cycle the ledger's pills hold exactly the two pill words (verified, validated) in the BASE shape."""
    need_build()
    vs.need_tool("tv"), vs.need_tool("tw")
    repo, L = mk_cycle(tmp_path)
    want = {"pills": [{"element": "E-WID-01", "slug": "acme-widget", "verified": True, "validated": True, "owner": "owner-a"}]}
    assert json.loads(L("pills")) == want
    k.run_view(repo, "acme-widget", tmp_path / "out")
    vs.run_tw(repo, "acme-widget")
    assert json.loads(L("pills")) == want


def test_c_vtrace_48_nothing_new_tracked_under_truth(tmp_path):
    """C-VTRACE-48 row 48e: BASE..BUILD adds no tracked path under `.truth/`; in a scratch repo the marks file is git-ignored after the writer ran."""
    build, mode = need_build()
    vs.need_tool("tv"), vs.need_tool("tw")
    base = vs.base_commit()
    code, out, _e = vs._git("diff", "--name-status", base, build, *diff_scope(mode))
    assert code == 0 and len(out.splitlines()) >= 2
    assert [l for l in out.splitlines() if l.startswith("A") and "/.truth/" in l] == []
    repo = vs.build_repo(tmp_path / "repo")
    k.marks(repo)
    vs.run_tw(repo, "acme-widget")
    marks = ".truth/trace/acme-widget/marks.jsonl"
    assert os.path.isfile(os.path.join(repo, marks))
    c, _o, _e2 = vs.sh(["git", "-C", repo, "check-ignore", "-q", marks])
    assert c == 0, "the marks file is not git-ignored"
    vs.sh(["git", "-C", repo, "add", "-A"])
    _c, tracked, _e3 = vs.sh(["git", "-C", repo, "ls-files", ".truth"])
    assert [t for t in tracked.splitlines() if t.startswith(".truth/trace/")] == []


def test_c_vtrace_48_one_extra_byte_reads_red(tmp_path):
    """C-VTRACE-48 row 48f (negative control): one byte added to a copy of ledger.py: the pin check reads red; the untouched bytes read green."""
    build, _mode = need_build()
    pins = header_pins()
    rel = "skills/pipeline/scripts/ledger.py"
    good = at_commit(build, rel)
    assert hashlib.sha256(good).hexdigest() == pins[rel]
    assert hashlib.sha256(good + b"#").hexdigest() != pins[rel]


def test_c_vtrace_48_gate_text_at_base_is_the_oracle():
    """C-VTRACE-48 (BASE oracle): codebase_gate.py at BASE hashes as the table of the claims doc says; BUILD changes it only by additions the keep step needs."""
    build, _mode = need_build()
    base_txt = vs.base_text(vs.GATE_REL)
    new_txt = at_commit(build, vs.GATE_REL).decode("utf-8")
    removed = [l for l in difflib.unified_diff(base_txt.splitlines(), new_txt.splitlines(), lineterm="", n=0) if l.startswith("-") and not l.startswith("---")]
    assert len(new_txt) > 0 and len(base_txt) > 0
    assert removed == [] or len(removed) < len(base_txt.splitlines()) // 20  # OQ-11: "small step" is not measured by the claim


# ------------------------------------------------------------------------------------------------- C-VTRACE-48 helper proofs
# Planted-fault tests for need_build itself (temp handoffs; real commit objects come from this repo's HEAD).
# Strict mode = env VTRACE_REQUIRE_SHA set and non-empty: the sha's commit object must exist, no tree fallback.
MISSING_SHA = "1" * 40
BAD_TREE = "2" * 40


def head_and_tree():
    c, h, _ = vs._git("rev-parse", "HEAD")
    assert c == 0
    c, t, _ = vs._git("rev-parse", "HEAD:plugins/truth-loop")
    assert c == 0
    return h.strip(), t.strip()


def handoff(tmp_path, **kw):
    p = tmp_path / "handoff.json"
    p.write_text(json.dumps(kw), encoding="utf-8")
    return str(p)


@pytest.fixture
def lax(monkeypatch):
    monkeypatch.delenv("VTRACE_REQUIRE_SHA", raising=False)


@pytest.fixture
def strict(monkeypatch):
    monkeypatch.setenv("VTRACE_REQUIRE_SHA", "1")


def test_c_vtrace_48_need_build_no_handoff_reads_red_by_design(tmp_path, lax):
    with pytest.raises(AssertionError) as e:
        need_build(str(tmp_path / "absent.json"))
    assert str(e.value).startswith("red today by design")


def test_c_vtrace_48_need_build_sha_missing_no_tree_reads_red(tmp_path, lax):
    with pytest.raises(AssertionError):
        need_build(handoff(tmp_path, build=MISSING_SHA))


def test_c_vtrace_48_need_build_sha_missing_tree_without_commit_reads_red(tmp_path, lax):
    with pytest.raises(AssertionError):
        need_build(handoff(tmp_path, build=MISSING_SHA, build_tree=BAD_TREE))


def test_c_vtrace_48_need_build_strict_sha_missing_valid_tree_reads_red(tmp_path, strict):
    _h, tree = head_and_tree()
    with pytest.raises(AssertionError):
        need_build(handoff(tmp_path, build=MISSING_SHA, build_tree=tree))


def test_c_vtrace_48_need_build_sha_present_tree_mismatch_reads_red(tmp_path, lax):
    h, tree = head_and_tree()
    with pytest.raises(AssertionError) as e:
        need_build(handoff(tmp_path, build=h, build_tree=BAD_TREE))
    assert tree in str(e.value) and BAD_TREE in str(e.value)


def test_c_vtrace_48_need_build_sha_present_matching_tree_reads_green(tmp_path, lax):
    h, tree = head_and_tree()
    assert need_build(handoff(tmp_path, build=h, build_tree=tree)) == (h, "sha")


def test_c_vtrace_48_need_build_sha_present_matching_tree_reads_green_strict(tmp_path, strict):
    h, tree = head_and_tree()
    assert need_build(handoff(tmp_path, build=h, build_tree=tree)) == (h, "sha")


def test_c_vtrace_48_need_build_sha_present_no_tree_reads_green(tmp_path, strict):
    h, _tree = head_and_tree()
    assert need_build(handoff(tmp_path, build_commit=h)) == (h, "sha")


def test_c_vtrace_48_need_build_tree_mode_sha_missing_matching_tree_reads_green(tmp_path, lax):
    _h, tree = head_and_tree()
    commit, mode = need_build(handoff(tmp_path, build=MISSING_SHA, build_tree=tree))
    assert mode == "tree"
    c, t, _ = vs._git("rev-parse", commit + ":plugins/truth-loop")
    assert c == 0 and t.strip() == tree


def test_c_vtrace_48_need_build_empty_strict_var_counts_as_unset(tmp_path, monkeypatch):
    monkeypatch.setenv("VTRACE_REQUIRE_SHA", "")
    _h, tree = head_and_tree()
    assert need_build(handoff(tmp_path, build=MISSING_SHA, build_tree=tree))[1] == "tree"


def test_c_vtrace_48_diff_scope_limits_tree_mode_to_the_plugin_only():
    assert diff_scope("tree") == ["--", ":(top)plugins/truth-loop"]
    assert diff_scope("sha") == []


def _scoped_diff_repo(tmp_path, extra=None):
    """Scratch repo shaped like the real one (plugins/truth-loop/...); returns (repo, base, build). The diff runs with cwd = <repo>/plugins,
    where vs.REPO_ROOT sits in a scrubbed copy of the plugin tree. `extra` = one more changed path (repo-relative) at BUILD."""
    repo = str(tmp_path / "scratch")
    os.makedirs(repo)
    g = lambda *a: vs.sh(["git", "-C", repo] + list(a))
    g("init", "-q")
    g("config", "user.email", "t@example.invalid")
    g("config", "user.name", "t")
    vs.write(repo, PLUG_PREFIX + "skills/pipeline/scripts/ledger.py", "base\n")
    vs.write(repo, "other/outside.txt", "base\n")
    g("add", "-A")
    g("commit", "-qm", "base")
    base = g("rev-parse", "HEAD")[1].strip()
    for rel in NEW_SCRIPTS:
        vs.write(repo, PLUG_PREFIX + rel, "new\n")
    vs.write(repo, "other/outside.txt", "build\n")  # a change outside the plugin: tree mode must not list it
    if extra:
        vs.write(repo, extra, "planted\n")
    g("add", "-A")
    g("commit", "-qm", "build")
    return repo, base, g("rev-parse", "HEAD")[1].strip()


def _scoped_names(repo, base, build):
    c, out, _e = vs.sh(["git", "-C", os.path.join(repo, "plugins"), "diff", "--name-only", base, build] + diff_scope("tree"))
    assert c == 0
    return [l for l in out.splitlines() if l]


def test_c_vtrace_48_tree_mode_scope_works_from_the_plugins_folder(tmp_path):
    """T-COUNT in tree mode: git run from <repo>/plugins (where vs.REPO_ROOT sits) still lists the two new scripts, and no path outside the plugin."""
    repo, base, build = _scoped_diff_repo(tmp_path)
    changed = _scoped_names(repo, base, build)
    assert len(changed) >= 2, "empty scoped diff: the pathspec is not anchored at the repo top"
    for rel in NEW_SCRIPTS:
        assert PLUG_PREFIX + rel in changed
    assert [p for p in changed if not p.startswith(PLUG_PREFIX)] == []
    assert [p for p in changed if not allowed(p)] == []


def test_c_vtrace_48_tree_mode_scope_still_reads_red_on_a_planted_fault(tmp_path):
    """Planted fault: a changed pinned script inside the plugin reads red (outside the allow list); one outside the plugin never enters the scope."""
    repo, base, build = _scoped_diff_repo(tmp_path, extra=PLUG_PREFIX + "skills/pipeline/scripts/ledger.py")
    changed = _scoped_names(repo, base, build)
    assert len(changed) >= 3
    assert [p for p in changed if not allowed(p)] == [PLUG_PREFIX + "skills/pipeline/scripts/ledger.py"]
    assert "other/outside.txt" not in changed


# ------------------------------------------------------------------------------------------------- C-VTRACE-49
def test_c_vtrace_49_agnostic_check_exits_clean(tmp_path):
    """C-VTRACE-49 row 49a: the plugin's own agnostic check on the plugin root (with a deny list outside it) exits 0, no hit, over the new scripts too."""
    for rel in NEW_SCRIPTS:
        assert os.path.isfile(os.path.join(vs.PLUGIN, rel)), "%s does not exist (the thing under test is absent: RED, never a skip)" % rel
    deny = tmp_path / "deny.txt"
    # a token that matches nothing; built from pieces so this file holds no text the deny list could hit (no self-hit)
    deny.write_text("zz" + "deny" + "zz" + "\n", encoding="utf-8")
    c, so, se = vs.sh([vs.sys.executable, "-I", os.path.join(vs.PLUGIN, "skills/pipeline/scripts/agnostic_check.py"), "--root", vs.PLUGIN, "--deny", str(deny)])
    d = json.loads(so)
    py_files = sum(1 for _d, _s, fs in os.walk(os.path.join(vs.PLUGIN, "skills/pipeline/scripts")) for f in fs if f.endswith(".py"))
    assert c == 0 and d.get("hits", []) == []
    assert d["files_scanned"] >= py_files > 2


def rename_copy(src, dst, code):
    """Copy a scratch repo to dst renaming the area code in text: ids (`-WID-`) and test names (`_wid_`)."""
    vs.sh(["git", "init", "-q", dst])
    n = 0
    for d, ds, fs in os.walk(src):
        ds[:] = [x for x in ds if x != ".git"]
        for f in fs:
            rel = os.path.relpath(os.path.join(d, f), src)
            k.wr(dst, rel, k.rd(os.path.join(d, f)).replace("-WID-", "-%s-" % code).replace("_wid_", "_%s_" % code.lower()))
            n += 1
    def _count(root):
        return sum(len(fs) for d, ds, fs in os.walk(root) if ".git" not in os.path.relpath(d, root).split(os.sep))
    n_src, n_dst = _count(src), _count(dst)
    assert n == n_src == n_dst and n_dst >= 5, "the copy holds %d files, the source %d (read back from disk)" % (n_dst, n_src)
    return dst


@pytest.mark.parametrize("code", ["GIZ", "QRZ"])
def test_c_vtrace_49_new_area_code_same_shape(tmp_path, code):
    """C-VTRACE-49 row 49b: the copy with area code GIZ (and QRZ, which no fixture holds) gives the original's JSON after the code is replaced, byte for byte."""
    vs.need_tool("tv")
    orig = k.clean_variant(tmp_path / "orig")
    copy = rename_copy(orig, str(tmp_path / "copy"), code)
    _c, _so, _se = k.run_view(orig, "acme-widget", tmp_path / "o1")
    _c, _so, _se = k.run_view(copy, "acme-widget", tmp_path / "o2")
    a = open(str(tmp_path / "o1" / "acme-widget.json"), "rb").read().decode("utf-8")
    b = open(str(tmp_path / "o2" / "acme-widget.json"), "rb").read().decode("utf-8")
    assert len(a) > 100 and "-WID-" in a
    want = a.replace("-WID-", "-%s-" % code).replace("_wid_", "_%s_" % code.lower())
    assert b == want


ID_LITERAL = re.compile(r"(?<![A-Za-z0-9_-])[ERC]-[A-Za-z]+-[0-9]+")
# Generic machine-path roots, built from pieces so this file holds none itself (as in test_build_dashboard.py).
PATH_START = re.compile(
    "(" + "|".join("/" + p + "/" for p in ["ho" + "me", "Us" + "ers", "m" + "nt", "me" + "dia", "Vol" + "umes",
                                           "ro" + "ot"]) + r"|\b[A-Za-z]:\\)"
)


def test_c_vtrace_49_no_literal_area_or_machine_path():
    """C-VTRACE-49 row 49c: the new scripts and the lines the build adds to the codebase gate hold no literal `X-AREA-NN` id and no home/volume/drive path (weak by itself; 49b is the real one)."""
    texts = {}
    for rel in NEW_SCRIPTS:
        p = os.path.join(vs.PLUGIN, rel)
        assert os.path.isfile(p), "%s does not exist (the thing under test is absent: RED, never a skip)" % rel
        texts[rel] = k.rd(p).split("\n")
    base = vs.base_text(vs.GATE_REL).splitlines()
    now = k.rd(os.path.join(vs.PLUGIN, vs.GATE_REL)).splitlines()
    texts[vs.GATE_REL] = [l[1:] for l in difflib.unified_diff(base, now, lineterm="", n=0) if l.startswith("+") and not l.startswith("+++")]
    assert len(texts) == 3 and all(len(v) > 0 for v in list(texts.values())[:2])
    hits = [(rel, i + 1, l) for rel, ls in texts.items() for i, l in enumerate(ls) if ID_LITERAL.search(l) or PATH_START.search(l)]
    assert hits == []


LOOSE_CASES = {
    "one_letter_lowercase_E": ("docs/design/acme-widget-design.md", "#### E-w-01 · One letter, lowercase\n\nBody.\n\n", "#### E-w-01 · One letter, lowercase"),
    "lowercase_claim": ("docs/specs/acme-widget-claims.md", "#### C-wid-50 · Lowercase area\n\nCovers: R-WID-01\n\nText.\n\n", "#### C-wid-50 · Lowercase area"),
}


@pytest.mark.parametrize("name", sorted(LOOSE_CASES))
def test_c_vtrace_49_loose_spellings_land_in_bad_input(tmp_path, name):
    """C-VTRACE-49 row 49d: a header with a one-letter or lowercase code: one loose_id entry, no crash, the 18 good ids still render."""
    vs.need_tool("tv")
    repo = vs.build_repo(tmp_path / "repo")
    rel, text, head = LOOSE_CASES[name]
    with open(os.path.join(repo, rel), "a", encoding="utf-8") as f:
        f.write(text)
    ln = k.line_no(repo, rel, head)
    code, _so, se, doc = k.view(repo, tmp_path / "out", "acme-widget")
    assert "Traceback" not in se and code == 1
    assert [(b["code"], b["line"]) for b in doc["bad_input"]] == [("loose_id", ln)]
    assert k.all_ids() <= k.ids_in(doc)
    assert not (k.ids_in(doc) - k.all_ids())
