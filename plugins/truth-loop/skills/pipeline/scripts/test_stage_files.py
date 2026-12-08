"""Stage skill, file lane (kind F): the real scripts over a scratch repo.

These tests need no skill. They pin what the real `qa_check.py`, `qa_owner.py` and `gate_phase.py` do with the files a good
or a bad stage RUN leaves, so the replay judges of stage_model rest on facts, never on a guess. They also hold the
golden of C-SSK-05 (claims doc G4): a re-run of the workflow route over the real scripts must equal the stored file.

The tests that read the skill's own recordings live in test_stage_replay.py and read red until the build records.
"""
import json
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import qa_kit as K  # noqa: E402
import stage_golden as G  # noqa: E402

D = ".truth/qa/acme"
ST = D + "/staging"
COMMIT = "abcdef1"


def first(r):
    return r.out.split("\n")[0]


def world(tmp_path, mode=None, gate=True):
    w = K.make_world(str(tmp_path))
    w.qc("--slug", "acme", "--lint")
    K.write_br(w, "ok")
    w.qc("--slug", "acme", "--build", "--commit", COMMIT, "--adapters", w.adapters)
    if mode:
        K.fake_driver(w, mode)
        if gate:
            w.GS()
    return w


def shas_of(pre):
    sha = re.search(r"^list_sha256 ([0-9a-f]{64})$", pre, re.M).group(1)
    ids = re.findall(r"^(QA-ACME-\d+)$", pre, re.M)
    cs = re.findall(r"^check_sha256 ([0-9a-f]{64})$", pre, re.M)
    return sha, ids, cs


def record(w, pre, i, answer, drop=(), extra=()):
    sha, ids, cs = shas_of(pre)
    bj = json.loads(w.read(w.BJ).decode("utf-8"))
    flags = {"--id": ids[i], "--answer": answer, "--check-sha256": cs[i], "--checks-sha256": K.fh(w.read(w.CF).decode("utf-8")),
             "--build-id": bj["build_id"], "--list-sha256": sha, "--session": "s1"}
    argv = []
    for k, v in flags.items():
        if k not in drop:
            argv += [k, v]
    return w.qo("--slug", "acme", "record", *argv, *extra)


# ------------------------------------------------------------------ C-SSK-05 golden
def test_golden_rerun_equals_stored(tmp_path):
    """@claim C-SSK-05 the workflow route re-run over the real scripts equals the stored golden (G4)."""
    stored = G.load()
    fresh = G.build(str(tmp_path))
    assert fresh == stored


def test_golden_names_the_exact_file_set():
    """@claim C-SSK-05 the golden file set holds the build, the build read, the two staging files and one run folder."""
    g = G.load()
    want = ["build-read.json", "build.json", "staging/evidence.json", "staging/results.json", "staging/run-N/run.json"]
    for n in want:
        assert n in g["names"]
    assert len(g["names"]) == 11
    assert "staging/run.json" not in g["names"]


def test_golden_exit_list():
    """@claim C-SSK-05 the golden exit list: lint 0, build 0, probe 2 input_missing, ring 1 0, verify 0."""
    g = G.load()
    assert g["lint"][0] == 0 and g["build"][0] == 0 and g["probe"][0] == 2 and g["probe"][1]["error"].startswith("input_missing")
    assert g["ring1"][0] == 0 and g["verify"][0] == 0 and g["gate_rows"] == [["codebase", "pass"], ["staging", "pass"]]


# ------------------------------------------------------------------ C-SSK-09 / 14 probe
def test_probe_input_missing_real(tmp_path):
    """@claim C-SSK-09 (09a) the real probe, results absent, exits 2 `input_missing`, writes no gate row."""
    w = world(tmp_path)
    before = len(w.ledger_rows())
    r = w.gp("--slug", "acme", "--stage", "staging", "--input", w.CF, "--input", w.BJ, "--input", w.RJ, "--input", w.EJ,
             "--resume-only")
    assert r.rc == 2
    assert json.loads(first(r))["error"].startswith("input_missing")
    assert len(w.ledger_rows()) == before


# ------------------------------------------------------------------ C-SSK-16 build mismatch
def test_build_mismatch_real(tmp_path):
    """@claim C-SSK-16 (16a) a page that shows another build: exit 2, `build_mismatch` naming both ids, no build.json."""
    w = K.make_world(str(tmp_path))
    w.qc("--slug", "acme", "--lint")
    K.write_br(w, "ok")
    r = w.qc("--slug", "acme", "--build", "--commit", "1234567", "--adapters", w.adapters)
    assert r.rc == 2
    line = first(r)
    assert line.startswith("build_mismatch ") and "abcdef1234567890" in line and "1234567" in line
    assert not w.exists(w.BJ)


def test_build_match_real(tmp_path):
    """@claim C-SSK-16 (16b) T-PRE: the matching page gives exit 0 and a build.json."""
    w = world(tmp_path)
    assert w.exists(w.BJ)


def test_commit_in_read_file_would_pass_the_gate(tmp_path):
    """@claim C-SSK-16 (16c) a read file that holds the commit makes --build pass, so the skill must never write it."""
    w = K.make_world(str(tmp_path))
    w.qc("--slug", "acme", "--lint")
    K.write_br(w, "ok")
    doc = json.loads(w.read(w.BR).decode("utf-8"))
    doc["observed"]["build"] = "1234567"
    w.write(w.BR, json.dumps(doc))
    r = w.qc("--slug", "acme", "--build", "--commit", "1234567", "--adapters", w.adapters)
    assert r.rc == 0 and w.exists(w.BJ)


# ------------------------------------------------------------------ C-SSK-28 / 29 / 30 / 31 ring 1 and run files
def test_good_run_files_and_ring1(tmp_path):
    """@claim C-SSK-28 (28c) a good run leaves files ring 1 accepts: no no_evidence and no evidence_hash line."""
    w = world(tmp_path, "all-ran")
    r = w.qc("--slug", "acme", "--ring", "1")
    assert r.rc == 0
    assert "no_evidence" not in r.out and "evidence_hash" not in r.out
    rj = json.loads(w.read(w.RJ).decode("utf-8"))
    paths = [e["path"] for row in rj["results"] for e in row["evidence"]]
    assert paths and all(re.fullmatch(r"\.truth/qa/acme/staging/run-[0-9]+/[^/]+", p) for p in paths)


def test_changed_screenshot_reads_evidence_hash(tmp_path):
    """@claim C-SSK-28 (28c) a copy whose bytes differ from the stored sha256 makes ring 1 exit 1 with evidence_hash."""
    w = world(tmp_path, "all-ran")
    rj = json.loads(w.read(w.RJ).decode("utf-8"))
    png = w.p(rj["results"][0]["evidence"][0]["path"])
    with open(png, "ab") as f:
        f.write(b"x")
    r = w.qc("--slug", "acme", "--ring", "1")
    assert r.rc == 1 and "evidence_hash QA-ACME-01" in r.out


def test_killed_run_leaves_no_verdict(tmp_path):
    """@claim C-SSK-29 (29c) results.json absent: ring 1 exits 2 `no_verdict no_header`."""
    w = world(tmp_path, "all-ran")
    os.remove(w.p(w.RJ))
    r = w.qc("--slug", "acme", "--ring", "1")
    assert r.rc == 2 and first(r) == "no_verdict no_header"


def test_run_json_shape_and_prune(tmp_path):
    """@claim C-SSK-30 (30a, 30b) run-<n>/run.json holds the one key; no staging/run.json; --prune prints its counts."""
    w = world(tmp_path, "all-ran")
    assert json.loads(w.read(ST + "/run-1/run.json").decode("utf-8")) == {"build_id": "abcdef1234567890"}
    assert not w.exists(w.RN)
    r = w.qc("--slug", "acme", "--prune")
    assert r.rc == 0 and re.fullmatch(r"prune removed=[0-9]+ kept=[0-9]+", first(r))


def test_tampered_header_hash_reads_file_hash(tmp_path):
    """@claim C-SSK-31 (31b) a tampered header hash: ring 1 exits 2 `no_verdict file_hash`."""
    w = world(tmp_path, "all-ran")
    rj = json.loads(w.read(w.RJ).decode("utf-8"))
    assert rj["header"]["build_id"] == json.loads(w.read(w.BJ).decode("utf-8"))["build_id"]
    rj["header"]["checks_file_sha256"] = "0" * 64
    w.write(w.RJ, json.dumps(rj))
    r = w.qc("--slug", "acme", "--ring", "1")
    assert r.rc == 2 and first(r) == "no_verdict file_hash"


# ------------------------------------------------------------------ C-SSK-32 / 33 / 34 / 35 owner phase
@pytest.mark.parametrize("mode,gate,word", [(None, False, "no_row"), ("one-expect-fail", True, "failed"), ("killed", True, "no_row")])
def test_prepare_red_staging_real(tmp_path, mode, gate, word):
    """@claim C-SSK-32 (32a) a red or missing staging row: prepare exits 2 `staging_not_green <why>`, no list printed."""
    w = world(tmp_path, mode, gate)
    r = w.qo("--slug", "acme", "prepare")
    assert r.rc == 2 and first(r) == "staging_not_green " + word
    assert "list_sha256" not in r.out and not w.exists(w.MT)


def test_prepare_stale_real(tmp_path):
    """@claim C-SSK-32 (32a) a check file edited after the green row reads `staging_not_green stale`."""
    w = world(tmp_path, "all-ran")
    w.write(w.CF, w.read(w.CF).decode("utf-8") + "\n# edit\n")
    r = w.qo("--slug", "acme", "prepare")
    assert r.rc == 2 and first(r) == "staging_not_green stale"


def test_prepare_green_equals_golden(tmp_path):
    """@claim C-SSK-32 (32b) the ready list `prepare` prints (the text the skill must print byte for byte) equals the golden."""
    w = world(tmp_path, "all-ran")
    r = w.qo("--slug", "acme", "prepare")
    assert r.rc == 0 and r.out == G.load()["prepare"]["stdout"]


def test_prepare_creates_no_owner_line(tmp_path):
    """@claim C-SSK-33 prepare alone leaves no mike-test.jsonl line (a run that waits records nothing)."""
    w = world(tmp_path, "all-ran")
    w.qo("--slug", "acme", "prepare")
    assert not w.exists(w.MT)
    assert first(w.qo("--slug", "acme", "audit")) == "audit checks=3 answered=0 pass=0 fail=0 false_positive=0"


def test_record_needs_all_seven_flags(tmp_path):
    """@claim C-SSK-34 (34a) a record missing any of its flags exits 2; the full seven records."""
    w = world(tmp_path, "all-ran")
    pre = w.qo("--slug", "acme", "prepare").out
    for flag in ("--id", "--answer", "--check-sha256", "--checks-sha256", "--build-id", "--list-sha256", "--session"):
        r = record(w, pre, 0, "pass", drop=(flag,))
        assert r.rc != 0, flag
        assert not w.exists(w.MT) or w.read(w.MT).decode("utf-8").strip() == ""
    r = record(w, pre, 0, "pass")
    assert r.rc == 0 and first(r) == "recorded QA-ACME-01 pass"


def test_record_answer_words_and_note(tmp_path):
    """@claim C-SSK-34 (34b) `yes` refused; a fail with no --note refused (`no_note`); a fail with a note records."""
    w = world(tmp_path, "all-ran")
    pre = w.qo("--slug", "acme", "prepare").out
    assert record(w, pre, 0, "yes").rc == 2
    r = record(w, pre, 1, "fail")
    assert r.rc == 2 and first(r) == "no_note"
    assert record(w, pre, 1, "fail", extra=("--note", "total reads 90")).rc == 0


def test_audit_counts_after_owner_lines(tmp_path):
    """@claim C-SSK-35 (35a, 35b) audit prints the counts; with a missing line the skill reports these counts."""
    w = world(tmp_path, "all-ran")
    pre = w.qo("--slug", "acme", "prepare").out
    assert record(w, pre, 0, "pass").rc == 0
    assert first(w.qo("--slug", "acme", "audit")) == "audit checks=3 answered=1 pass=1 fail=0 false_positive=0"
    assert record(w, pre, 1, "pass").rc == 0 and record(w, pre, 2, "pass").rc == 0
    assert first(w.qo("--slug", "acme", "audit")) == "audit checks=3 answered=3 pass=3 fail=0 false_positive=0"


def test_owner_fail_makes_ring2_red(tmp_path):
    """@claim C-SSK-35 (35c) one owner `fail`: the real owner-test gate exits 1 and names the id."""
    w = world(tmp_path, "all-ran")
    pre = w.qo("--slug", "acme", "prepare").out
    record(w, pre, 0, "pass")
    record(w, pre, 1, "fail", extra=("--note", "x"))
    record(w, pre, 2, "pass")
    a = w.qo("--slug", "acme", "audit")
    assert "fail=" in first(a)
    g = w.GM()
    assert g.rc == 1
    assert json.loads(first(g))["status"] == "fail"
