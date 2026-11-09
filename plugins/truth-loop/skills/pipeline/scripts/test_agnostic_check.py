"""Tests for agnostic_check.py. Each test cites its claim id (docs/specs/agnostic-claims.md)."""
import json
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "agnostic_check.py")
PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FIX = os.path.join(PLUGIN, "fixtures", "known-bad")


def fixture(cid):
    with open(os.path.join(FIX, f"{cid}.json")) as f:
        return json.load(f)


def check(root, deny):
    p = subprocess.run([sys.executable, "-I", SCRIPT, "--root", str(root), "--deny", str(deny)], capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


@pytest.fixture
def tree(tmp_path):
    """A clean plugin-like tree plus a deny list beside it (outside the tree)."""
    root = tmp_path / "plugin"
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "notes.md").write_text("line one\nline two\nnumbers come from the dashboard\n")
    (root / "README.md").write_text("A pipeline for any project.\n")
    (root / "__pycache__").mkdir()
    (root / "__pycache__" / "x.pyc").write_bytes(b"acmecorp\0cached")
    (root / "ledger.db").write_bytes(b"SQLite format 3\0acmecorp")
    deny = tmp_path / "deny.txt"
    deny.write_text("# names this user forbids\nacmecorp\nwidgets/\nspec 99\n")
    return root, deny


# ---- C-AGN-01 deny words never appear ------------------------------------------------------------
def test_C_AGN_01_clean_tree_exit_0_with_counts(tree):
    root, deny = tree
    code, rep = check(root, deny)
    assert code == 0 and rep["ok"], rep
    assert rep["files_scanned"] == 2 and rep["entries"] == 3  # binaries and __pycache__ skipped
    assert rep["hits"] == []


def test_C_AGN_01_known_bad_planted_word_comes_back_as_file_line(tree):
    root, deny = tree
    bad = fixture("C-AGN-01")
    deny.write_text("\n".join(bad["deny"]) + "\n")
    target = root / bad["plant"]["file"]
    lines = target.read_text().splitlines()
    lines[bad["plant"]["line_no"] - 1] = bad["plant"]["text"]
    target.write_text("\n".join(lines) + "\n")
    code, rep = check(root, deny)
    assert code == bad["expect_exit"] and not rep["ok"]
    assert rep["hits"] == [{"file": bad["plant"]["file"], "line": bad["plant"]["line_no"], "entry": bad["expect_entry"], "text": bad["plant"]["text"]}]


def test_C_AGN_01_boundaries_and_case(tree):
    root, deny = tree
    (root / "docs" / "edge.md").write_text("ACMECORP\nacmecorp/\n(acmecorp)\nacmecorps\nmyacmecorp\nwidgets/ab\nSpec 99 §2\nspec 999\n")
    code, rep = check(root, deny)
    assert code == 1
    assert [h["line"] for h in rep["hits"]] == [1, 2, 3, 6, 7]  # 4, 5, 8 sit inside a longer token


# ---- C-AGN-02 the deny list lives outside the scanned tree --------------------------------------
def test_C_AGN_02_known_bad_deny_inside_root_exit_2(tree):
    root, deny = tree
    bad = fixture("C-AGN-02")
    inside = root / bad["deny_relpath_inside_root"]
    inside.parent.mkdir(parents=True)
    inside.write_text("\n".join(bad["deny"]) + "\n")
    code, rep = check(root, inside)
    assert code == bad["expect_exit"] and not rep["ok"] and "inside root" in rep["error"]
    code, rep = check(root, deny)  # the same list outside the tree scans fine
    assert code == 1 and [h["file"] for h in rep["hits"]] == [bad["deny_relpath_inside_root"]]


# ---- C-AGN-03 nothing checked never passes -----------------------------------------------------
def test_C_AGN_03_known_bad_empty_deny_exit_2(tree):
    root, deny = tree
    bad = fixture("C-AGN-03")
    deny.write_text(bad["deny_text"])
    code, rep = check(root, deny)
    assert code == bad["expect_exit"] and not rep["ok"] and "zero entries" in rep["error"]


def test_C_AGN_03_missing_inputs_and_empty_tree_exit_2(tree, tmp_path):
    root, deny = tree
    assert check(root, tmp_path / "nope.txt")[0] == 2
    assert check(tmp_path / "nope", deny)[0] == 2
    empty = tmp_path / "empty"
    empty.mkdir()
    (empty / "blob.bin").write_bytes(b"\0\0")
    code, rep = check(empty, deny)
    assert code == 2 and "zero text files" in rep["error"]


# ---- the plugin's own tree, against the user's deny list -----------------------------------------
def test_C_AGN_01_plugin_tree_is_clean():
    deny = os.environ.get("TRUTH_AGNOSTIC_DENY") or os.path.expanduser("~/.config/truth-loop/agnostic-deny.txt")
    if not os.path.isfile(deny):
        pytest.skip("no deny list: set TRUTH_AGNOSTIC_DENY or create ~/.config/truth-loop/agnostic-deny.txt (skip ≠ pass)")
    code, rep = check(PLUGIN, deny)
    assert code == 0, json.dumps(rep["hits"] if "hits" in rep else rep, indent=2)
