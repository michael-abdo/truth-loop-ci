import hashlib, json, subprocess, sys
from pathlib import Path

SCRIPT = Path(__file__).parent / "check_handoff.py"


def make(tmp_path, content=b"def test_a():\n    assert 1\n"):
    t = tmp_path / "tests" / "test_a.py"
    t.parent.mkdir()
    t.write_bytes(content)
    h = tmp_path / "handoff.json"
    h.write_text(json.dumps({"test_files": [{"path": "tests/test_a.py", "sha256": hashlib.sha256(content).hexdigest()}]}))
    return t, h


def run(h, root):
    p = subprocess.run([sys.executable, str(SCRIPT), str(h), "--root", str(root)], capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


def test_match(tmp_path):
    _, h = make(tmp_path)
    code, out = run(h, tmp_path)
    assert code == 0 and out["ok"] and out["checked"] == 1


def test_edited_test_fails(tmp_path):
    t, h = make(tmp_path)
    t.write_bytes(t.read_bytes() + b"# weakened\n")
    code, out = run(h, tmp_path)
    assert code == 1 and out["edited"] == ["tests/test_a.py"] and not out["ok"]


def test_missing_test_fails(tmp_path):
    t, h = make(tmp_path)
    t.unlink()
    code, out = run(h, tmp_path)
    assert code == 1 and out["missing"] == ["tests/test_a.py"]


def test_bad_handoff_fails(tmp_path):
    h = tmp_path / "handoff.json"
    h.write_text("{}")
    code, out = run(h, tmp_path)
    assert code == 2 and not out["ok"]
