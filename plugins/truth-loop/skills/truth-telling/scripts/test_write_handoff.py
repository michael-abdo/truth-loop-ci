"""write_handoff.py refuses a handoff whose test ids a shell mangled.

Observed 2026-11-10: a handoff agent retyped the ids into an unquoted zsh array; zsh globbed the
`[param]` ids away and one blank id (`path::`) slipped in. 115 ids became 12 and the file still wrote.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "write_handoff.py")
sys.path.insert(0, HERE)
from write_handoff import well_formed_id  # noqa: E402


def run(root, *extra):
    base = [
        sys.executable, "-I", SCRIPT, "--root", str(root), "--slug", "s", "--claims-path", "c.md",
        "--claims-commit", "abc1234", "--test-command", "pytest", "--test-file", "t.py",
        "--authored-by", '{"claims":"a","tests":"b","review":"c"}', "--out", str(root / "h.json"),
    ]
    return subprocess.run(base + list(extra), capture_output=True, text=True)


def make_root(tmp_path):
    (tmp_path / "t.py").write_text("def test_a(): pass\n")
    return tmp_path


def test_well_formed_id_accepts_plain_and_parametrized_ids():
    assert well_formed_id("t.py::test_a")
    assert well_formed_id("t.py::test_a[x_y-1]")


def test_well_formed_id_rejects_blank_name_whitespace_and_unbalanced_brackets():
    assert not well_formed_id("t.py::")
    assert not well_formed_id("t.py::test a")
    assert not well_formed_id("t.py::test_a[x")
    assert not well_formed_id("no_separator")


def test_blank_id_refuses_and_writes_nothing(tmp_path):
    root = make_root(tmp_path)
    r = run(root, "--test-id", "t.py::test_a", "--test-id", "t.py::")
    assert r.returncode != 0
    assert "malformed test ids" in r.stderr
    assert not (root / "h.json").exists()


def test_expect_count_mismatch_refuses_and_writes_nothing(tmp_path):
    root = make_root(tmp_path)
    r = run(root, "--test-id", "t.py::test_a", "--test-id", "t.py::test_a[1]", "--expect-count", "3")
    assert r.returncode != 0
    assert "expected 3 distinct test ids, got 2" in r.stderr
    assert not (root / "h.json").exists()


def test_expect_count_match_writes_every_id(tmp_path):
    root = make_root(tmp_path)
    ids = ["t.py::test_a", "t.py::test_a[1]", "t.py::test_a[b-c]"]
    args = []
    for i in ids:
        args += ["--test-id", i]
    r = run(root, *args, "--expect-count", "3")
    assert r.returncode == 0, r.stderr
    doc = json.loads((root / "h.json").read_text())
    assert doc["test_ids"] == ids
    assert doc["baseline"] == {"failing": [], "passing": ids}
