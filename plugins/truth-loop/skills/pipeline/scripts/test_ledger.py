"""Tests for ledger.py. Each test cites its claim id (docs/specs/ledger-claims.md)."""
import json
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(__file__)
sys.path.insert(0, HERE)
import ledger  # noqa: E402

PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FIX = os.path.join(PLUGIN, "fixtures", "known-bad")


def fixture(cid):
    with open(os.path.join(FIX, f"{cid}.json")) as f:
        return json.load(f)


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "spec.md").write_text("spec v1\n")
    (tmp_path / "claims.md").write_text("claims v1\n")
    return str(tmp_path)


def cli(repo, *args):
    p = subprocess.run([sys.executable, os.path.join(HERE, "ledger.py"), "--repo", repo, *args], capture_output=True, text=True)
    return p.returncode, (json.loads(p.stdout) if p.stdout.strip() else None)


# ---- C-LEDGER-01 replay fidelity ------------------------------------------------------------------
def test_C_LEDGER_01_rebuild_reproduces_dump(repo):
    L = ledger.Ledger(repo)
    g = L.gate("s", "claims", "claims_check", "pass", ["spec.md", "claims.md"])
    L.link("s", "requirement:R-1", "claim:C-1", pin="abc")
    i = L.item("s", g["id"], "finding one")
    L.close_item(i["id"], "reviewer")
    L.signoff("s", "E-1", "Mike", "D-1", "yes")
    before = L.dump()
    lines = open(L.jsonl).read().splitlines()
    assert len(lines) == 5  # one line per write, incl. the close
    L.rebuild()
    assert L.dump() == before


def test_C_LEDGER_01_known_bad_dropped_line_detected(repo):
    L = ledger.Ledger(repo)
    L.gate("s", "claims", "claims_check", "pass", ["spec.md"])
    L.link("s", "requirement:R-1", "claim:C-1")
    before = L.dump()
    bad = fixture("C-LEDGER-01")
    lines = open(L.jsonl).read().splitlines()
    del lines[bad["drop_line_index"]]
    open(L.jsonl, "w").write("\n".join(lines) + "\n")
    L.rebuild()
    assert L.dump() != before  # the check can say NO


# ---- C-LEDGER-02 resume on identical bytes only ---------------------------------------------------
def test_C_LEDGER_02_skip_true_on_same_bytes(repo):
    L = ledger.Ledger(repo)
    L.gate("s", "claims", "claims_check", "pass", ["spec.md", "claims.md"])
    r = L.resume("s", "claims", ["claims.md", "spec.md"])  # order must not matter
    assert r["skip"] is True


def test_C_LEDGER_02_known_bad_edited_input(repo):
    L = ledger.Ledger(repo)
    L.gate("s", "claims", "claims_check", "pass", ["spec.md", "claims.md"])
    bad = fixture("C-LEDGER-02")
    with open(os.path.join(repo, bad["edit_file"]), "a") as f:
        f.write(bad["append"])
    r = L.resume("s", "claims", ["spec.md", "claims.md"])
    assert r["skip"] is False and r["changed"] == [bad["edit_file"]]


def test_C_LEDGER_02_missing_input_and_open_finding_block(repo):
    L = ledger.Ledger(repo)
    g = L.gate("s", "claims", "claims_check", "pass", ["spec.md"])
    assert L.resume("s", "claims", ["spec.md", "gone.md"])["skip"] is False
    L.item("s", g["id"], "open finding")
    assert L.resume("s", "claims", ["spec.md"])["skip"] is False
    assert L.resume("s", "tests", ["spec.md"])["reason"] == "no gate yet"


# ---- C-LEDGER-03 hashes from disk -----------------------------------------------------------------
def test_C_LEDGER_03_no_hash_flag_and_missing_input_exits_2(repo):
    code, out = cli(repo, "--slug", "s", "gate", "--stage", "claims", "--checker", "x", "--status", "pass", "--input", "spec.md", "--input-hash", "deadbeef")
    assert code == 2  # argparse refuses an unknown flag
    bad = fixture("C-LEDGER-03")
    code, out = cli(repo, "--slug", "s", "gate", "--stage", "claims", "--checker", "x", "--status", "pass", "--input", bad["missing_path"])
    assert code == 2 and "FileNotFoundError" in out["error"]
    assert ledger.Ledger(repo).dump()["gate"] == []  # no row written


def test_C_LEDGER_03_recorded_hash_equals_disk_hash(repo):
    L = ledger.Ledger(repo)
    g = L.gate("s", "claims", "x", "pass", ["spec.md"])
    rows = json.loads(g["inputs"])
    assert rows == [{"path": "spec.md", "sha256": ledger.sha256_file(os.path.join(repo, "spec.md"))}]


# ---- C-LEDGER-04 latest gate wins -----------------------------------------------------------------
def test_C_LEDGER_04_known_bad_fail_after_pass(repo):
    L = ledger.Ledger(repo)
    seq = fixture("C-LEDGER-04")["sequence"]
    for st in seq:
        L.gate("s", "claims", "x", st, ["spec.md"])
    assert L.resume("s", "claims", ["spec.md"])["skip"] is False


# ---- C-LEDGER-05 pills derive ---------------------------------------------------------------------
def test_C_LEDGER_05_pills_from_gate_and_signoff(repo):
    L = ledger.Ledger(repo)
    L.link("s", "element:E-1", "requirement:R-1")
    assert L.pills("s") == [{"element": "E-1", "slug": "s", "verified": False, "validated": False, "owner": None}]
    L.gate("s", "codebase", "check_handoff", "pass", ["spec.md"])
    L.signoff("s", "E-1", "Mike", "D-1", "yes")
    p = L.pills("s")[0]
    assert p["verified"] and p["validated"] and p["owner"] == "Mike"


def test_C_LEDGER_05_known_bad_no_after_yes_and_no_set_command(repo):
    L = ledger.Ledger(repo)
    L.link("s", "element:E-1", "requirement:R-1")
    for v in fixture("C-LEDGER-05")["verdicts"]:
        L.signoff("s", "E-1", "Mike", "D-1", v)
    assert L.pills("s")[0]["validated"] is False
    code, _ = cli(repo, "--slug", "s", "set-pill", "--element", "E-1", "--validated")
    assert code == 2


# ---- C-LEDGER-06 empty trail = unknown ------------------------------------------------------------
def test_C_LEDGER_06_empty_is_unknown_not_ok(repo):
    L = ledger.Ledger(repo)
    o = L.orphans("s")
    assert o["status"] == "unknown" and o["orphans"] is None
    code, out = cli(repo, "orphans")
    assert code == 0 and out["status"] == "unknown"


def test_C_LEDGER_06_known_bad_requirement_without_claim(repo):
    L = ledger.Ledger(repo)
    for frm, to in fixture("C-LEDGER-06")["links"]:
        L.link("s", frm, to)
    o = L.orphans("s")
    assert o["status"] == "findings"
    assert {"kind": "requirement", "id": "R-1", "missing": "claim"} in o["orphans"]
    code, _ = cli(repo, "--slug", "s", "orphans")
    assert code == 1


def test_C_LEDGER_06_full_trail_is_ok(repo):
    L = ledger.Ledger(repo)
    chain = ["element:E-1", "requirement:R-1", "claim:C-1", "test:T-1", "commit:abc"]
    for a, b in zip(chain, chain[1:]):
        L.link("s", a, b)
    assert L.orphans("s")["status"] == "ok"
