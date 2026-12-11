"""Tests for the promote:prod ledger row (C-LEDGER-07..11, docs/specs/ledger-claims.md)."""
import json
import os
import sqlite3
import statistics
import subprocess
import sys
import time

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
    return str(tmp_path)


def cli(repo, *args):
    p = subprocess.run([sys.executable, os.path.join(HERE, "ledger.py"), "--repo", repo, *args], capture_output=True, text=True)
    return p.returncode, (json.loads(p.stdout) if p.stdout.strip() else None)


def tree(repo):
    """Every file under repo with its bytes: proves a reader wrote nothing."""
    out = {}
    for d, _, fs in os.walk(repo):
        for f in fs:
            p = os.path.join(d, f)
            out[os.path.relpath(p, repo)] = open(p, "rb").read()
    return out


def jsonl_lines(repo):
    p = os.path.join(repo, ".truth", "ledger.jsonl")
    return open(p).read().splitlines() if os.path.exists(p) else []


# ---- C-LEDGER-07 ------------------------------------------------------------------------------
def test_C_LEDGER_07_one_row_one_line_with_the_fields(repo):
    fx = fixture("C-LEDGER-07")
    code, out = cli(repo, "promote", "--sha", fx["good_sha"], "--run-id", fx["good_run"])
    assert code == 0
    lines = jsonl_lines(repo)
    assert len(lines) == 1
    rec = json.loads(lines[0])
    assert rec["op"] == "promote" and rec["stage"] == "promote:prod"
    assert rec["sha"] == fx["good_sha"] and rec["run_id"] == fx["good_run"] and rec["at"]
    rows = ledger.Ledger(repo).dump()["promote"]
    assert len(rows) == 1 and rows[0]["stage"] == "promote:prod" and rows[0]["sha"] == fx["good_sha"] and rows[0]["run_id"] == fx["good_run"]


def test_C_LEDGER_07_method_needs_no_slug_and_second_promote_appends(repo):
    L = ledger.Ledger(repo)
    L.promote("aaaaaaa", "r1")
    L.promote("bbbbbbb", "r2")
    rows = L.dump()["promote"]
    assert [r["sha"] for r in rows] == ["aaaaaaa", "bbbbbbb"]
    assert len(jsonl_lines(repo)) == 2


def test_C_LEDGER_07_known_bad_sha_writes_nothing(repo):
    fx = fixture("C-LEDGER-07")
    for bad in fx["bad_shas"]:
        code, out = cli(repo, "promote", "--sha", bad, "--run-id", "r1")
        assert code == 2 and "error" in out, bad
    assert jsonl_lines(repo) == []
    assert ledger.Ledger(repo).dump().get("promote", []) == []


def test_C_LEDGER_07_known_bad_run_id_writes_nothing(repo):
    fx = fixture("C-LEDGER-07")
    for bad in fx["bad_run_ids"]:
        code, out = cli(repo, "promote", "--sha", fx["good_sha"], "--run-id", bad)
        assert code == 2 and "error" in out, repr(bad)
    assert jsonl_lines(repo) == []
    assert ledger.Ledger(repo).dump().get("promote", []) == []


def test_C_LEDGER_07_method_rejects_bad_input_with_valueerror(repo):
    L = ledger.Ledger(repo)
    with pytest.raises(ValueError):
        L.promote("zzz", "r1")
    with pytest.raises(ValueError):
        L.promote("abc1234", "")
    assert L.dump().get("promote", []) == []


def test_C_LEDGER_07_rebuild_replays_promote_rows(repo):
    L = ledger.Ledger(repo)
    L.gate("s", "codebase", "x", "pass", ["spec.md"])
    L.promote("abc1234", "run-1")
    L.promote("def5678", "run-2")
    before = L.dump()
    assert len(before["promote"]) == 2
    L.rebuild()
    assert L.dump() == before
    assert ledger.live_word(repo)["sha"] == "def5678"


def test_C_LEDGER_07_no_update_or_delete_command(repo):
    for cmd in ("unpromote", "demote", "promote-delete"):
        code, _ = cli(repo, cmd)
        assert code == 2


# ---- C-LEDGER-08 ------------------------------------------------------------------------------
def test_C_LEDGER_08_live_after_promote_carries_latest_row(repo):
    L = ledger.Ledger(repo)
    L.promote("aaaaaaa", "r1")
    L.promote("bbbbbbb", "r2")
    w = ledger.live_word(repo)
    assert w["live"] == "live" and w["sha"] == "bbbbbbb" and w["run_id"] == "r2" and w["at"]
    code, out = cli(repo, "live")
    assert code == 0 and out["live"] == "live" and out["sha"] == "bbbbbbb"


def test_C_LEDGER_08_no_ledger_is_unknown_and_creates_nothing(repo):
    before = tree(repo)
    assert ledger.live_word(repo)["live"] == "unknown"
    code, out = cli(repo, "live")
    assert code == 1 and out["live"] == "unknown"
    assert tree(repo) == before
    assert not os.path.exists(os.path.join(repo, ".truth"))


def test_C_LEDGER_08_valid_ledger_without_promote_is_unknown_never_not_live(repo):
    L = ledger.Ledger(repo)
    L.gate("s", "codebase", "x", "pass", ["spec.md"])
    w = ledger.live_word(repo)
    assert w["live"] == "unknown"
    code, out = cli(repo, "live")
    assert code == 1
    assert "not live" not in json.dumps(out).lower() and out["live"] != "not live"


def test_C_LEDGER_08_known_bad_garbage_db_no_jsonl(repo):
    fx = fixture("C-LEDGER-08")
    os.makedirs(os.path.join(repo, ".truth"))
    open(os.path.join(repo, ".truth", "ledger.db"), "w").write(fx["garbage_db"])
    before = tree(repo)
    assert ledger.live_word(repo)["live"] == "unknown"
    code, out = cli(repo, "live")
    assert code == 1 and out["live"] == "unknown"
    assert tree(repo) == before


def test_C_LEDGER_08_known_bad_garbage_jsonl_no_db(repo):
    fx = fixture("C-LEDGER-08")
    os.makedirs(os.path.join(repo, ".truth"))
    open(os.path.join(repo, ".truth", "ledger.jsonl"), "w").write(fx["garbage_jsonl"])
    before = tree(repo)
    assert ledger.live_word(repo)["live"] == "unknown"
    assert tree(repo) == before


def test_C_LEDGER_08_known_bad_promote_lines_read_unknown(repo):
    fx = fixture("C-LEDGER-08")
    os.makedirs(os.path.join(repo, ".truth"))
    for bad in fx["bad_promote_lines"]:
        open(os.path.join(repo, ".truth", "ledger.jsonl"), "w").write(json.dumps(bad) + "\n")
        assert ledger.live_word(repo)["live"] == "unknown", bad


def test_C_LEDGER_08_malformed_row_in_db_reads_unknown(repo):
    L = ledger.Ledger(repo)
    L.db.execute("INSERT INTO promote (stage, sha, run_id, at) VALUES ('promote:prod', 'zzz', 'r1', 't')")
    L.db.commit()
    os.remove(L.jsonl) if os.path.exists(L.jsonl) else None
    assert ledger.live_word(repo)["live"] == "unknown"


def test_C_LEDGER_08_reader_changes_no_byte_of_a_good_ledger(repo):
    L = ledger.Ledger(repo)
    L.promote("abc1234", "r1")
    L.db.close()
    before = tree(repo)
    ledger.live_word(repo)
    cli(repo, "live")
    assert tree(repo) == before


def test_C_LEDGER_08_corrupt_db_with_good_jsonl_still_unknown_or_live_never_crash(repo):
    L = ledger.Ledger(repo)
    L.promote("abc1234", "r1")
    L.db.close()
    open(os.path.join(repo, ".truth", "ledger.db"), "w").write("garbage")
    assert ledger.live_word(repo)["live"] == "live"  # jsonl is the record (C-LEDGER-09)


# ---- C-LEDGER-09 ------------------------------------------------------------------------------
def test_C_LEDGER_09_clone_with_jsonl_only_reads_live(repo):
    fx = fixture("C-LEDGER-09")
    os.makedirs(os.path.join(repo, ".truth"))
    open(os.path.join(repo, ".truth", "ledger.jsonl"), "w").write(json.dumps(fx["promote_line"]) + "\n")
    w = ledger.live_word(repo)
    assert w["live"] == "live" and w["sha"] == "abc1234" and w["run_id"] == "run-77"


def test_C_LEDGER_09_known_bad_same_clone_without_the_line_is_unknown(repo):
    fx = fixture("C-LEDGER-09")
    os.makedirs(os.path.join(repo, ".truth"))
    gate_line = {"op": "item_close", "id": 1, "closed_by": "x", "at": "t"}
    open(os.path.join(repo, ".truth", "ledger.jsonl"), "w").write(json.dumps(gate_line) + "\n")
    assert ledger.live_word(repo)["live"] == "unknown"


def test_C_LEDGER_09_db_without_promote_table_falls_to_jsonl(repo):
    fx = fixture("C-LEDGER-09")
    os.makedirs(os.path.join(repo, ".truth"))
    c = sqlite3.connect(os.path.join(repo, ".truth", "ledger.db"))
    c.execute("CREATE TABLE gate (id INTEGER PRIMARY KEY)")
    c.commit()
    c.close()
    open(os.path.join(repo, ".truth", "ledger.jsonl"), "w").write(json.dumps(fx["promote_line"]) + "\n")
    assert ledger.live_word(repo)["live"] == "live"


def test_C_LEDGER_09_db_and_jsonl_agree(repo):
    L = ledger.Ledger(repo)
    L.promote("abc1234", "r1")
    L.promote("def5678", "r2")
    from_db = ledger.live_word(repo)
    L.db.close()
    os.remove(os.path.join(repo, ".truth", "ledger.db"))
    from_jsonl = ledger.live_word(repo)
    assert from_db == from_jsonl


# ---- C-LEDGER-10 ------------------------------------------------------------------------------
def test_C_LEDGER_10_answer_under_50ms_on_a_busy_ledger(repo):
    fx = fixture("C-LEDGER-10")
    L = ledger.Ledger(repo)
    L.db.executemany(
        "INSERT INTO gate (slug, stage, checker, status, input_hash, inputs, report, model, at) VALUES ('s','codebase','x','pass','h','[]',NULL,NULL,'t')",
        [() for _ in range(fx["gate_rows"])],
    )
    L.db.commit()
    L.promote("abc1234", "r1")
    L.db.close()
    times = []
    for _ in range(5):
        t = time.perf_counter()
        w = ledger.live_word(repo)
        times.append((time.perf_counter() - t) * 1000)
        assert w["live"] == "live"
    assert statistics.median(times) < fx["limit_ms"], times


# ---- C-LEDGER-11 ------------------------------------------------------------------------------
def test_C_LEDGER_11_promote_changes_no_pill_resume_or_orphans(repo):
    L = ledger.Ledger(repo)
    L.link("s", "element:E-1", "requirement:R-1")
    L.gate("s", "claims", "x", "fail", ["spec.md"])
    pills = L.pills("s")
    resume = L.resume("s", "claims", ["spec.md"])
    orphans = L.orphans("s")
    L.promote("abc1234", "r1")
    assert L.pills("s") == pills
    assert pills[0]["verified"] is False and pills[0]["validated"] is False
    assert L.resume("s", "claims", ["spec.md"]) == resume
    assert L.orphans("s") == orphans


def test_C_LEDGER_11_promote_on_empty_trail_keeps_orphans_unknown(repo):
    L = ledger.Ledger(repo)
    L.promote("abc1234", "r1")
    assert L.orphans("s")["status"] == "unknown"
