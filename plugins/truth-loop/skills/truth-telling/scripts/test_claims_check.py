"""claims_check must say NO: every planted defect turns one finding non-empty and the exit to 1."""
import hashlib
import json
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "claims_check.py")


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


@pytest.fixture
def repo(tmp_path):
    """A tiny healthy repo: 2 claims, 2 tests citing them, 2 known-bad fixtures, 1 pinned source."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "page.html").write_text("<h1>rule 5</h1>")
    pin = sha("<h1>rule 5</h1>")
    (tmp_path / "docs" / "x-claims.md").write_text(
        f"# claims\n> source: page.html sha256:{pin}\n\n#### C-V-01 · no email leaves the gate\nbody\n\n**C-V-02** every vault read logs\n"
        "see C-V-01 again (a mention, not a definition)\n")
    t = tmp_path / "tests"
    t.mkdir()
    (t / "test_vault.py").write_text('def test_c_v_01():\n    """@claim C-V-01"""\n    assert True\n')
    (t / "test_audit.py").write_text('def test_c_v_02():\n    expect_pass("C-V-02", run)\n')
    (t / "helper.py").write_text("# not a test file, cites nothing\n")
    kb = tmp_path / "fixtures" / "known-bad"
    kb.mkdir(parents=True)
    (kb / "C-V-01.json").write_text("{}")
    (kb / "C-V-02.sql").write_text("select 1")
    return tmp_path


def check(repo, *extra):
    args = [sys.executable, SCRIPT, "--root", str(repo), "--claims", str(repo / "docs" / "x-claims.md"),
            "--tests", str(repo / "tests"), "--fixtures", str(repo / "fixtures" / "known-bad"), *extra]
    p = subprocess.run(args, capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


def test_healthy_repo_passes_and_writes_map(repo):
    code, rep = check(repo, "--map-out", str(repo / "claims-map.json"))
    assert code == 0 and rep["ok"], rep
    assert rep["counts"] == {"claims": 2, "test_files": 2, "claims_with_tests": 2, "known_bad": 2, "source_pins": 1, "table_row_definitions": 0}
    m = json.load(open(repo / "claims-map.json"))
    assert m["header"].startswith("GENERATED") and m["hash"] == rep["map_hash"]
    assert m["claims"]["C-V-01"]["tests"] == ["tests/test_vault.py"]
    assert m["claims"]["C-V-02"]["known_bad"] == "fixtures/known-bad/C-V-02.sql"
    # a mention in prose never counts as a second definition
    assert rep["findings"]["duplicate_ids"] == []


def test_orphan_test(repo):
    (repo / "tests" / "test_vault.py").write_text("def test_x():\n    assert True\n")
    code, rep = check(repo)
    assert code == 1 and rep["findings"]["orphan_tests"] == ["tests/test_vault.py"]
    assert rep["findings"]["orphan_claims"] == ["C-V-01"]


def test_orphan_claim(repo):
    (repo / "docs" / "x-claims.md").write_text("#### C-V-01 · a\n**C-V-02** b\n#### C-V-03 · nobody tests me\n")
    (repo / "fixtures" / "known-bad" / "C-V-03.json").write_text("{}")
    code, rep = check(repo)
    assert code == 1 and rep["findings"]["orphan_claims"] == ["C-V-03"]


def test_unknown_id_in_test_and_fixture(repo):
    (repo / "tests" / "test_audit.py").write_text('def test_y():\n    expect_pass("C-V-99", run)\n')
    (repo / "fixtures" / "known-bad" / "C-Z-01.json").write_text("{}")
    code, rep = check(repo)
    assert code == 1
    assert set(rep["findings"]["unknown_ids"]) == {"C-V-99", "C-Z-01"}
    assert rep["findings"]["orphan_claims"] == ["C-V-02"]


def test_missing_known_bad_is_a_fake_test(repo):
    os.remove(repo / "fixtures" / "known-bad" / "C-V-01.json")
    code, rep = check(repo)
    assert code == 1 and rep["findings"]["missing_known_bad"] == ["C-V-01"]
    code, rep = check(repo, "--no-fixtures")
    assert code == 0 and rep["fixtures_checked"] is False


def test_duplicate_definition(repo):
    with open(repo / "docs" / "x-claims.md", "a") as f:
        f.write("\n#### C-V-01 · defined twice\n")
    code, rep = check(repo)
    assert code == 1 and rep["findings"]["duplicate_ids"] == ["C-V-01"]


def test_source_drift(repo):
    (repo / "docs" / "page.html").write_text("<h1>rule 5, edited</h1>")
    code, rep = check(repo)
    assert code == 1 and rep["findings"]["source_drift"][0]["problem"] == "changed"
    os.remove(repo / "docs" / "page.html")
    code, rep = check(repo)
    assert rep["findings"]["source_drift"][0]["problem"] == "missing"


def test_malformed_id_never_silently_skipped(repo):
    # found by a live mutant on a sibling project: C-CONN-01 → C-CONN-XX slipped through as "no id here"
    (repo / "tests" / "test_vault.py").write_text('def test_c_v_01():\n    """@claim C-V-XX"""\n    assert True\n')
    code, rep = check(repo)
    assert code == 1
    assert rep["findings"]["malformed_ids"] == {"C-V-XX": ["tests/test_vault.py"]}
    assert rep["findings"]["orphan_tests"] == ["tests/test_vault.py"]
    # an id in an area no claim defines is a test double (a sibling project's C-TT-VAC), never a typo
    (repo / "tests" / "test_vault.py").write_text('def test_c_v_01():\n    """@claim C-V-01; Judge("C-TT-VAC")"""\n    assert True\n')
    code, rep = check(repo)
    assert code == 0 and rep["findings"]["malformed_ids"] == {}


def test_table_row_definitions(repo):
    # some projects define claims as table rows in their design specs: `| T-VAULT-1 | asserts | red today | green at |`
    (repo / "docs" / "x-claims.md").write_text(
        "#### C-V-01 · strong\n**C-V-02** strong\n\n| ID | Asserts |\n|---|---|\n| T-V-03 | weak def |\n"
        "\n## review log\n| C-V-01 | a later note about C-V-01 (reference, not a redefinition) |\n")
    (repo / "tests" / "test_t.py").write_text('def test_t_v_03():\n    """T-V-03"""\n')
    (repo / "fixtures" / "known-bad" / "T-V-03.json").write_text("{}")
    code, rep = check(repo, "--id-pattern", r"[CT]-[A-Z]+-[0-9]+")
    assert code == 0, rep
    assert rep["counts"]["claims"] == 3 and rep["counts"]["table_row_definitions"] == 1
    assert rep["findings"]["duplicate_ids"] == []
    # an untested table-row claim still reads as an orphan
    (repo / "tests" / "test_t.py").write_text("def test_none():\n    pass\n")
    code, rep = check(repo, "--id-pattern", r"[CT]-[A-Z]+-[0-9]+")
    assert code == 1 and rep["findings"]["orphan_claims"] == ["T-V-03"]


def test_table_row_range(repo):
    # `| T-H-1..3 |` defines T-H-1, T-H-2, T-H-3 (a test plan may write a range like T-HARD-1..10)
    (repo / "docs" / "x-claims.md").write_text("| ID | What |\n|---|---|\n| T-H-1..3 | hardening items |\n")
    (repo / "tests" / "test_vault.py").write_text('"""T-H-1 T-H-2"""\n')
    (repo / "tests" / "test_audit.py").write_text('"""T-H-3"""\n')
    code, rep = check(repo, "--id-pattern", r"T-[A-Z]+-[0-9]+", "--no-fixtures")
    assert code == 0, rep
    assert rep["counts"]["claims"] == 3 and rep["counts"]["table_row_definitions"] == 3


def test_bad_input_exit_2(repo):
    p = subprocess.run([sys.executable, SCRIPT, "--claims", str(repo / "nope.md"), "--tests", str(repo / "tests")],
                       capture_output=True, text=True)
    assert p.returncode == 2 and "missing" in json.loads(p.stdout)["error"]


def test_map_hash_changes_when_a_tag_moves(repo):
    _, rep1 = check(repo)
    (repo / "tests" / "test_vault.py").write_text('def test_c_v_01():\n    """@claim C-V-01 C-V-02"""\n    assert True\n')
    _, rep2 = check(repo)
    assert rep1["map_hash"] != rep2["map_hash"]
