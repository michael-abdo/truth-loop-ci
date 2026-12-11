"""Live-fixture lane for the openclaw driver (board row task-openclaw-live-fixture; design stage-skill-design.md, live run 2026-12-01).

The fixture app lives in fixtures/openclaw-live (4 pages, spec, checks, qa config). These tests prove, with no browser:
  - the fixture lints clean under the real qa_check.py;
  - a stdlib reference reader serving the app on 127.0.0.1 reads what the checks expect (42, 120.00 after the click,
    hello-1201 after the type + click) and reads null for the planned miss (backorder count);
  - a hidden value reads null before its click (a reader must not guess);
  - a changed page turns the verdict red (the fixture can say NO);
  - the stored replay (replay/run-1210.json) equals a fresh reference run and carries a non-empty tab id per check.
The live step (the openclaw tools on the real pages) stays a separate run that writes a new replay file.
"""
import json
import os
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import openclaw_fixture as F  # noqa: E402

QC = os.path.join(HERE, "qa_check.py")
WANT = {"QA-FIX-01": {"stock": "42"}, "QA-FIX-02": {"total": "120.00"},
        "QA-FIX-03": {"echo": "hello-1201"}, "QA-FIX-04": {"backorder": None}}
VERDICT = {"QA-FIX-01": "pass", "QA-FIX-02": "pass", "QA-FIX-03": "pass", "QA-FIX-04": "fail"}


def test_fixture_files_exist():
    for rel in ("app/stock.html", "app/order.html", "app/echo.html", "app/version.html",
                "docs/specs/fixture-spec.md", "docs/qa/fixture-checks.toml", ".truth/qa.toml",
                "replay/run-1210.json"):
        assert os.path.isfile(os.path.join(F.FIXTURE, rel)), rel


def test_lint_ok(tmp_path):
    repo = str(tmp_path / "r")
    shutil.copytree(F.FIXTURE, repo)
    for cmd in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
        subprocess.run(["git", "-C", repo] + cmd, check=True, capture_output=True)
    r = subprocess.run([sys.executable, "-I", QC, "--repo", repo, "--slug", "fixture", "--check-file",
                        "docs/qa/fixture-checks.toml", "--lint", "--spec", "docs/specs/fixture-spec.md"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "checks=4" in r.stdout


def test_reference_run_reads_expected():
    run = F.run_reference(F.FIXTURE)
    assert {k: v["observed"] for k, v in run.items()} == WANT
    assert {k: F.judge(F.load_checks(F.FIXTURE)[k], v["observed"]) for k, v in run.items()} == VERDICT


def test_hidden_total_reads_null_before_click():
    page = F.Page(os.path.join(F.FIXTURE, "app", "order.html"))
    assert page.read("Order total") is None
    page.click("Show total")
    assert page.read("Order total") == "120.00"


def test_changed_page_turns_red(tmp_path):
    root = str(tmp_path / "fx")
    shutil.copytree(F.FIXTURE, root)
    p = os.path.join(root, "app", "stock.html")
    with open(p, encoding="utf-8") as f:
        t = f.read()
    with open(p, "w", encoding="utf-8") as f:
        f.write(t.replace(">42<", ">41<"))
    run = F.run_reference(root)
    assert run["QA-FIX-01"]["observed"] == {"stock": "41"}
    assert F.judge(F.load_checks(root)["QA-FIX-01"], run["QA-FIX-01"]["observed"]) == "fail"


def test_replay_equals_fresh_reference_run():
    with open(os.path.join(F.FIXTURE, "replay", "run-1210.json"), encoding="utf-8") as f:
        rec = json.load(f)
    assert rec["driver"] == "openclaw" and rec["kind"] in ("reference", "live")
    fresh = F.run_reference(F.FIXTURE)
    assert {c["id"]: c["observed"] for c in rec["checks"]} == {k: v["observed"] for k, v in fresh.items()}
    for c in rec["checks"]:
        assert c["status"] == "ran"
        assert isinstance(c["tab_id"], str) and c["tab_id"]


def test_replay_tab_id_stays_one_per_run():
    with open(os.path.join(F.FIXTURE, "replay", "run-1210.json"), encoding="utf-8") as f:
        rec = json.load(f)
    assert len({c["tab_id"] for c in rec["checks"]}) == 1


def test_live_replay_answers_equal_reference_and_judge():
    with open(os.path.join(F.FIXTURE, "replay", "run-1210-live.json"), encoding="utf-8") as f:
        rec = json.load(f)
    assert rec["driver"] == "openclaw" and rec["kind"] == "live"
    ref = F.run_reference(F.FIXTURE)
    checks = F.load_checks(F.FIXTURE)
    assert {c["id"] for c in rec["checks"]} == set(WANT)
    for c in rec["checks"]:
        assert c["status"] == "ran"
        assert c["observed"] == ref[c["id"]]["observed"] == WANT[c["id"]]
        assert F.judge(checks[c["id"]], c["observed"]) == VERDICT[c["id"]]
    assert len({c["tab_id"] for c in rec["checks"]}) == 1 and rec["checks"][0]["tab_id"]
