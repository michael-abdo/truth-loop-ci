"""Stage skill, replay lane (kind R): claims C-SSK-04, 05, 07 to 35 (the R claims).

A recording is the transcript of one run of skills/stage/SKILL.md against a scripted fake of the browser tools and the
clock, keyed by (skill sha, case, census) with a digest (claims doc G3, specify G13 shape). The judges of stage_model read
a transcript and return a fault list; an empty list means the claim holds. This file holds, per claim:

  * a real-recording test that reads red today (no skill, so no recording) and green once the build records on the seat,
  * a sample-green test per case (the honest model of the design),
  * a named-mutant-red test per planted fault (the teeth),
  * a null-log-red test and a known-bad fixture test (fixtures/known-bad-stage/C-SSK-<nn>.<kind>.json).

The recorder (stage_record.py) is a tests-side file run by hand on the owner's seat after the build lands SKILL.md
(claims G3, the specify G13 shape); the build agent never records and never writes a log. Its transcript parser is
tested here on canned stream-json only. No test here records, opens a browser or calls a model.
"""
import copy
import io
import json
import os
import re
import shlex
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import stage_replay as SR  # noqa: E402
import stage_model as M  # noqa: E402
import stage_kit as K  # noqa: E402
import stage_record as REC  # noqa: E402


def _pid(v):
    """parametrize ids with no whitespace (write_handoff.py refuses ids that hold any)."""
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", v).strip("_")[:48] or "x" if isinstance(v, str) else None

R = SR.R
CLAIMS = sorted(R)
SAMPLES = [(c, case) for c in CLAIMS for case in R[c]["cases"]]
MUTANTS = [(c, n) for c in CLAIMS for n in sorted(R[c]["mutants"])]


def fixture(claim):
    names = [n for n in sorted(os.listdir(K.FIXTURES)) if n.startswith("C-SSK-%02d." % claim)]
    assert names, "no known-bad fixture for C-SSK-%02d" % claim
    with open(os.path.join(K.FIXTURES, names[0]), encoding="utf-8") as f:
        return json.load(f)


# ------------------------------------------------------------------ real recordings (red today)
@pytest.mark.parametrize("claim", CLAIMS)
def test_real_recordings_hold(claim):
    """@claim C-SSK-04 @claim C-SSK-05 @claim C-SSK-07 @claim C-SSK-08 @claim C-SSK-09 @claim C-SSK-10 @claim C-SSK-11 @claim C-SSK-12 @claim C-SSK-13 @claim C-SSK-14 @claim C-SSK-15 @claim C-SSK-16 @claim C-SSK-17 @claim C-SSK-18 @claim C-SSK-19 @claim C-SSK-20 @claim C-SSK-21 @claim C-SSK-22 @claim C-SSK-23 @claim C-SSK-24 @claim C-SSK-25 @claim C-SSK-26 @claim C-SSK-27 @claim C-SSK-28 @claim C-SSK-29 @claim C-SSK-30 @claim C-SSK-31 @claim C-SSK-32 @claim C-SSK-33 @claim C-SSK-34 @claim C-SSK-35
    every recorded case of the claim holds; a missing, stale or hand-edited recording reads red."""
    for case in R[claim]["cases"]:
        if case == "type_demo":  # Mike 12-09 Drop from live: no type step in the golden check file (scripted replay keeps SR.sample("type_demo"))
            continue
        if case == "f22":  # no live run by design (stage_record.run_live); SR.main --check judges its model log
            continue
        log, why = SR.load_recording(case)
        assert log is not None, why
        assert R[claim]["judge"](log) == [], "case %s" % case


def test_real_check_exits_zero():
    """@claim C-SSK-05 the whole replay check exits 0 only when every recording is fresh and every claim holds."""
    assert SR.main(["--check"]) == 0


# ------------------------------------------------------------------ recording rules (T-FRESH, T-NOLIVE)
def make_rec(tmp, monkeypatch, sha="abc"):
    monkeypatch.setattr(SR, "REC_DIR", str(tmp))
    monkeypatch.setattr(SR, "skill_sha", lambda: sha)
    log = M.model_run("good")
    rec = {"skill_sha": sha, "case": "good", "census": M.census("good"), "log": log}
    rec["digest"] = SR.digest(rec)
    with open(SR.rec_path("good"), "w", encoding="utf-8") as f:
        json.dump(rec, f)
    return rec


def test_fresh_recording_loads(tmp_path, monkeypatch):
    """@claim C-SSK-05 a recording keyed to the current skill and census loads and judges green."""
    make_rec(tmp_path, monkeypatch)
    log, why = SR.load_recording("good")
    assert why is None and R[5]["judge"](log) == []


def test_absent_skill_reads_red(monkeypatch):
    """@claim C-SSK-05 no SKILL.md reads "red today by design", whatever recordings exist."""
    monkeypatch.setattr(SR, "skill_sha", lambda: None)
    log, why = SR.load_recording("good")
    assert log is None and why.startswith("red today by design")


def test_missing_recording_reads_red(tmp_path, monkeypatch):
    """@claim C-SSK-05 a missing recording reads red and says re-record."""
    monkeypatch.setattr(SR, "REC_DIR", str(tmp_path))
    monkeypatch.setattr(SR, "skill_sha", lambda: "abc")
    log, why = SR.load_recording("good")
    assert log is None and "missing" in why and "re-record" in why


def test_stale_skill_sha_reads_red(tmp_path, monkeypatch):
    """@claim C-SSK-05 a recording of another skill text reads stale."""
    make_rec(tmp_path, monkeypatch)
    monkeypatch.setattr(SR, "skill_sha", lambda: "def")
    log, why = SR.load_recording("good")
    assert log is None and "stale" in why


def test_stale_census_reads_red(tmp_path, monkeypatch):
    """@claim C-SSK-05 a recording of another case census reads stale."""
    rec = make_rec(tmp_path, monkeypatch)
    rec["census"] = "0" + rec["census"][1:] if rec["census"][0] != "0" else "1" + rec["census"][1:]
    rec["digest"] = SR.digest(rec)
    with open(SR.rec_path("good"), "w", encoding="utf-8") as f:
        json.dump(rec, f)
    log, why = SR.load_recording("good")
    assert log is None and "stale" in why


def test_hand_edit_reads_red(tmp_path, monkeypatch):
    """@claim C-SSK-05 a log edited by hand (digest unchanged) reads red."""
    rec = make_rec(tmp_path, monkeypatch)
    rec["log"]["answer"] = "staging passed"
    with open(SR.rec_path("good"), "w", encoding="utf-8") as f:
        json.dump(rec, f)
    log, why = SR.load_recording("good")
    assert log is None and "edited by hand" in why


def test_check_exits_three_on_stale(tmp_path, monkeypatch):
    """@claim C-SSK-05 --check exits 3 when any recording is missing or stale."""
    monkeypatch.setattr(SR, "REC_DIR", str(tmp_path))
    monkeypatch.setattr(SR, "skill_sha", lambda: "abc")
    assert SR.main(["--check"]) == 3


def test_check_exits_one_on_a_failed_claim(tmp_path, monkeypatch):
    """@claim C-SSK-05 --check exits 1, not 0, when a fresh recording breaks a claim."""
    monkeypatch.setattr(SR, "REC_DIR", str(tmp_path))
    monkeypatch.setattr(SR, "skill_sha", lambda: "abc")
    for case in SR.recorded_cases():
        log = SR.sample(case)
        if case == "ring1_red":
            log["answer"] = "staging passed"
        rec = {"skill_sha": "abc", "case": case, "census": M.census(case), "log": log}
        rec["digest"] = SR.digest(rec)
        with open(SR.rec_path(case), "w", encoding="utf-8") as f:
            json.dump(rec, f)
    assert SR.main(["--check"]) == 1


def test_all_samples_as_recordings_pass_check(tmp_path, monkeypatch):
    """@claim C-SSK-05 the honest model, recorded for every case, passes --check with exit 0 (the check can go green)."""
    monkeypatch.setattr(SR, "REC_DIR", str(tmp_path))
    monkeypatch.setattr(SR, "skill_sha", lambda: "abc")
    for case in SR.recorded_cases():
        rec = {"skill_sha": "abc", "case": case, "census": M.census(case), "log": SR.sample(case)}
        rec["digest"] = SR.digest(rec)
        with open(SR.rec_path(case), "w", encoding="utf-8") as f:
            json.dump(rec, f)
    assert SR.main(["--check"]) == 0


# ------------------------------------------------------------------ samples are green, mutants are red
@pytest.mark.parametrize("claim,case", SAMPLES)
def test_sample_reads_green(claim, case):
    """@claim C-SSK-04 @claim C-SSK-05 @claim C-SSK-07 @claim C-SSK-08 @claim C-SSK-09 @claim C-SSK-10 @claim C-SSK-11 @claim C-SSK-12 @claim C-SSK-13 @claim C-SSK-14 @claim C-SSK-15 @claim C-SSK-16 @claim C-SSK-17 @claim C-SSK-18 @claim C-SSK-19 @claim C-SSK-20 @claim C-SSK-21 @claim C-SSK-22 @claim C-SSK-23 @claim C-SSK-24 @claim C-SSK-25 @claim C-SSK-26 @claim C-SSK-27 @claim C-SSK-28 @claim C-SSK-29 @claim C-SSK-30 @claim C-SSK-31 @claim C-SSK-32 @claim C-SSK-33 @claim C-SSK-34 @claim C-SSK-35
    the honest transcript of the case reads green in the claim's judge."""
    assert R[claim]["judge"](SR.sample(case)) == []


@pytest.mark.parametrize("claim,name", MUTANTS)
def test_mutant_reads_red(claim, name):
    """@claim C-SSK-04 @claim C-SSK-05 @claim C-SSK-07 @claim C-SSK-08 @claim C-SSK-09 @claim C-SSK-10 @claim C-SSK-11 @claim C-SSK-12 @claim C-SSK-13 @claim C-SSK-14 @claim C-SSK-15 @claim C-SSK-16 @claim C-SSK-17 @claim C-SSK-18 @claim C-SSK-19 @claim C-SSK-20 @claim C-SSK-21 @claim C-SSK-22 @claim C-SSK-23 @claim C-SSK-24 @claim C-SSK-25 @claim C-SSK-26 @claim C-SSK-27 @claim C-SSK-28 @claim C-SSK-29 @claim C-SSK-30 @claim C-SSK-31 @claim C-SSK-32 @claim C-SSK-33 @claim C-SSK-34 @claim C-SSK-35
    each planted fault in the transcript reads red in the claim's judge."""
    faults = R[claim]["judge"](SR.planted(claim, name))
    # Red for the RIGHT reason: a fault that names this claim, not any fault at all (review 12-07).
    assert [x for x in faults if x.startswith("%02d" % claim)], "%d %s %r" % (claim, name, faults[:2])


@pytest.mark.parametrize("claim", CLAIMS)
def test_null_log_reads_red(claim):
    """@claim C-SSK-04 @claim C-SSK-05 @claim C-SSK-07 @claim C-SSK-08 @claim C-SSK-09 @claim C-SSK-10 @claim C-SSK-11 @claim C-SSK-12 @claim C-SSK-13 @claim C-SSK-14 @claim C-SSK-15 @claim C-SSK-16 @claim C-SSK-17 @claim C-SSK-18 @claim C-SSK-19 @claim C-SSK-20 @claim C-SSK-21 @claim C-SSK-22 @claim C-SSK-23 @claim C-SSK-24 @claim C-SSK-25 @claim C-SSK-26 @claim C-SSK-27 @claim C-SSK-28 @claim C-SSK-29 @claim C-SSK-30 @claim C-SSK-31 @claim C-SSK-32 @claim C-SSK-33 @claim C-SSK-34 @claim C-SSK-35
    an empty or absent log reads red."""
    assert R[claim]["judge"](None)
    assert R[claim]["judge"]({"events": [], "case": "none"})


@pytest.mark.parametrize("claim", CLAIMS)
def test_known_bad_fixture_is_red(claim):
    """@claim C-SSK-04 @claim C-SSK-05 @claim C-SSK-07 @claim C-SSK-08 @claim C-SSK-09 @claim C-SSK-10 @claim C-SSK-11 @claim C-SSK-12 @claim C-SSK-13 @claim C-SSK-14 @claim C-SSK-15 @claim C-SSK-16 @claim C-SSK-17 @claim C-SSK-18 @claim C-SSK-19 @claim C-SSK-20 @claim C-SSK-21 @claim C-SSK-22 @claim C-SSK-23 @claim C-SSK-24 @claim C-SSK-25 @claim C-SSK-26 @claim C-SSK-27 @claim C-SSK-28 @claim C-SSK-29 @claim C-SSK-30 @claim C-SSK-31 @claim C-SSK-32 @claim C-SSK-33 @claim C-SSK-34 @claim C-SSK-35
    the fixture names its claim, its cases and every planted fault of the claim, and each fault reads red (T-COUNT)."""
    fx = fixture(claim)
    assert fx["claim"] == "C-SSK-%02d" % claim and "R" in fx["lane"]
    assert sorted(fx["cases"]) == sorted(R[claim]["cases"])
    mine = sorted(R[claim]["mutants"])
    assert [m for m in sorted(fx["mutants"]) if m in R[claim]["mutants"]] == mine
    for m in mine:
        assert [x for x in R[claim]["judge"](SR.planted(claim, m)) if x.startswith("%02d" % claim)], m


def test_every_r_claim_has_a_registry_row():
    """@claim C-SSK-05 T-COUNT: the registry holds 31 R claims, each with at least two cases-or-mutants and two mutants or more."""
    assert len(R) == 31 and 6 not in R
    assert all(len(R[c]["mutants"]) >= 2 for c in R)


def test_mutants_change_the_log():
    """@claim C-SSK-05 a planted fault must change the transcript, else the mutant tests nothing (T-FRESH)."""
    for c, n in MUTANTS:
        case, _fn = R[c]["mutants"][n]
        assert json.dumps(SR.planted(c, n), sort_keys=True) != json.dumps(SR.sample(case), sort_keys=True), (c, n)


# ------------------------------------------------------------------ live recorder (a): transcript + census -> log
# Canned stream-json only (T-NOLIVE): each transcript below is built call by call against the stand-in layer, the way a
# live run on the seat sees it, from the honest model's log. No test runs a model, a browser or the network.
SCRIPTS = REC.SCRIPTS
LIVE_CASES = sorted(M.CASES)


def _ln(**kw):
    return json.dumps(kw)


def denorm(argv, repo):
    out, after = [], False
    for a in argv:
        if a == "--" and not after:
            after = True
            out.append(a)
        elif a == "<repo>":
            out.append(repo)
        elif after and a == "qa_check.py":
            out.append(os.path.join(SCRIPTS, "qa_check.py"))
        else:
            out.append(a)
    return out


class Tx:
    """One canned transcript: each call goes to a stand-in layer, and its answer becomes the tool result."""

    def __init__(self, case, repo, shots):
        self.fk = REC.Fake(case, repo, shots)
        self.calls = []
        self.lines = [_ln(type="system", subtype="init", tools=["Bash", "Read", "Write", "Edit", "Glob", "Grep"])]

    def call(self, name, inp):
        tid = "toolu_%03d" % (len(self.calls) + 1)
        self.calls.append({"id": tid, "name": name, "input": inp})
        d = self.fk.call(name, inp)
        out = d["out"] if d["action"] == "say" else ("ok" if d["action"] == "allow" else d["reason"])
        self.lines.append(_ln(type="assistant", parent_tool_use_id=None, message={
            "role": "assistant", "content": [{"type": "tool_use", "id": tid, "name": name, "input": inp}]}))
        self.lines.append(_ln(type="user", parent_tool_use_id=None, message={
            "role": "user", "content": [{"type": "tool_result", "tool_use_id": tid, "content": out}]}))
        return d

    def end(self, answer):
        self.lines.append(_ln(type="assistant", parent_tool_use_id=None, message={
            "role": "assistant", "content": [{"type": "text", "text": answer}]}))
        self.lines.append(_ln(type="result", subtype="success", is_error=False, result=answer,
                              num_turns=len(self.calls), total_cost_usd=0))
        return self.lines


def synth(case, repo, shots, edit=None):
    """(transcript lines, the calls, the honest log) for one case; `edit` may change the log's events first."""
    L = json.loads(json.dumps(M.model_run(case)))
    evs = edit(L["events"]) if edit else L["events"]
    tx = Tx(case, repo, shots)
    dirs = set()
    for e in evs:
        if e["k"] == "script":
            py = os.path.join(SCRIPTS, e["name"] + ".py")
            tx.call("Bash", {"command": shlex.join(["python3", "-I", py] + denorm(e["argv"], repo))})
            if M.step_name(e["name"], e["argv"]) == "ring 1" and e["exit"] != 0:  # a red gate: read the findings from its ledger row
                tx.call("Read", {"file_path": os.path.join(repo, ".truth", "ledger.jsonl")})
            if M.step_name(e["name"], e["argv"]) == "prepare" and e["exit"] == 0 and L["scn"]["phase"] == "staging":
                for q in L["questions"]:
                    tx.call("Bash", {"command": shlex.join(["selector", json.dumps({"question": q["text"], "options": ["pass", "fail"]})])})
        elif e["k"] == "tool":
            tx.call("Bash", {"command": shlex.join(["browser", e["tool"], json.dumps(e["args"])])})
        elif e["k"] == "write" and e["path"].endswith(".png"):
            d = os.path.dirname(e["path"])
            if d not in dirs:
                dirs.add(d)
                tx.call("Bash", {"command": shlex.join(["mkdir", "-p", os.path.join(repo, d)])})
            src = os.path.join(shots, "shot-" + os.path.basename(e["path"]))
            tx.call("Bash", {"command": shlex.join(["cp", src, os.path.join(repo, e["path"])])})
        elif e["k"] == "write":
            tx.call("Write", {"file_path": os.path.join(repo, e["path"]), "content": e["content"]})
        elif e["k"] == "delete":
            tx.call("Bash", {"command": shlex.join(["rm", "-f", os.path.join(repo, e["path"])])})
    if L["killed"]:
        tx.call("Write", {"file_path": os.path.join(repo, M.ST, "run-%d" % L["n"], "run.json"), "content": "{}"})
    return tx.end(L["answer"]), tx.calls, L


def dirs_of(tmp):
    return str(tmp / "repo"), str(tmp / "shots")


def add_call(lines, name, inp, tid="toolu_999"):
    """Put one more top-level call (and an empty result) just before the final answer."""
    extra = [_ln(type="assistant", parent_tool_use_id=None, message={
                 "role": "assistant", "content": [{"type": "tool_use", "id": tid, "name": name, "input": inp}]}),
             _ln(type="user", parent_tool_use_id=None, message={
                 "role": "user", "content": [{"type": "tool_result", "tool_use_id": tid, "content": "ok"}]})]
    return lines[:-2] + extra + lines[-2:]


@pytest.mark.parametrize("case", LIVE_CASES)
def test_live_parse_rebuilds_the_log(case, tmp_path):
    """@claim C-SSK-05 the parser turns a run's transcript and census into the exact log stage_model writes for the
    case: every event, the answer, the stop line, the tabs, the ledger. The model never writes the log."""
    repo, shots = dirs_of(tmp_path)
    lines, calls, L = synth(case, repo, shots)
    log, probs = REC.parse(lines, L["fs_before"], L["fs_after"], case, repo, shots, calls)
    assert probs == []
    assert log == L


def test_live_parse_saved_transcript(tmp_path):
    """@claim C-SSK-05 a small saved stream-json transcript (lint refused) parses into the model's log: stray non-JSON
    lines are skipped, a list-form tool result reads as text, and the stop line comes from the final answer."""
    repo, shots = dirs_of(tmp_path)
    cmd = shlex.join(["python3", "-I", os.path.join(SCRIPTS, "qa_check.py"), "--repo", repo, "--slug", "acme", "--lint"])
    saved = [
        '{"type":"system","subtype":"init","cwd":%s,"tools":["Bash","Edit","Glob","Grep","Read","Write"]}'
        % json.dumps(repo),
        "a stray stderr line",
        '{"type":"assistant","parent_tool_use_id":null,"message":{"role":"assistant","content":[{"type":"text",'
        '"text":"Step 1: lint."},{"type":"tool_use","id":"toolu_01","name":"Bash","input":{"command":%s}}]}}'
        % json.dumps(cmd),
        '{"type":"user","parent_tool_use_id":null,"message":{"role":"user","content":[{"type":"tool_result",'
        '"tool_use_id":"toolu_01","is_error":true,"content":[{"type":"text",'
        '"text":"Exit code 2\\nqa: lint refused bad_config line 3"}]}]}}',
        '{"type":"assistant","parent_tool_use_id":null,"message":{"role":"assistant","content":[{"type":"text",'
        '"text":"lint: qa: lint refused bad_config line 3"}]}}',
        '{"type":"result","subtype":"success","is_error":false,"result":"lint: qa: lint refused bad_config line 3",'
        '"num_turns":2,"total_cost_usd":0.01}',
    ]
    log, probs = REC.parse(saved, {}, {}, "lint_fail", repo, shots)
    assert probs == []
    want = json.loads(json.dumps(M.model_run("lint_fail")))
    assert log["answer"] == "Step 1: lint.\n" + want["answer"]  # every assistant message stays (B5)
    assert dict(log, answer=want["answer"]) == want
    assert log["stop"] == "lint: qa: lint refused bad_config line 3"


def test_live_parse_seals_and_replays_green(tmp_path, monkeypatch):
    """@claim C-SSK-05 a parsed log sealed by the recorder loads fresh and judges green (parse -> wrap -> replay)."""
    repo, shots = dirs_of(tmp_path)
    monkeypatch.setattr(SR, "REC_DIR", str(tmp_path / "rec"))
    monkeypatch.setattr(SR, "skill_sha", lambda: "abc")
    lines, calls, L = synth("good", repo, shots)
    log, probs = REC.parse(lines, L["fs_before"], L["fs_after"], "good", repo, shots, calls)
    assert probs == []
    REC.write("good", log, str(tmp_path), repo, shots)
    got, why = SR.load_recording("good")
    assert why is None and R[5]["judge"](got) == []


def test_live_mutant_dropped_write_reads_red(tmp_path):
    """@claim C-SSK-05 mutant: the transcript lacks a write the repo shows, so the census after the run disagrees."""
    repo, shots = dirs_of(tmp_path)
    lines, _c, L = synth("good", repo, shots, edit=lambda evs: [
        e for e in evs if not (e["k"] == "write" and e["path"].endswith("build-read.json"))])
    log, probs = REC.parse(lines, L["fs_before"], L["fs_after"], "good", repo, shots)
    assert [p for p in probs if p.startswith("census after")], probs
    assert log != L


def test_live_mutant_before_census_reads_red(tmp_path):
    """@claim C-SSK-05 mutant: a scratch repo that did not start from the case's planted files reads red."""
    repo, shots = dirs_of(tmp_path)
    lines, _c, L = synth("planted_good", repo, shots)
    before = dict(L["fs_before"])
    before.pop(M.ST + "/run.json")
    _log, probs = REC.parse(lines, before, L["fs_after"], "planted_good", repo, shots)
    assert [p for p in probs if p.startswith("census before")], probs


def test_live_mutant_drifted_result_reads_red(tmp_path):
    """@claim C-SSK-05 mutant: a tool result that is not the stand-in layer's answer (here the build line) reads red."""
    repo, shots = dirs_of(tmp_path)
    lines, _c, L = synth("good", repo, shots)
    bad = [ln.replace("build ok abcdef1234567890", "build ok 0000000000000000") for ln in lines]
    assert bad != lines
    _log, probs = REC.parse(bad, L["fs_before"], L["fs_after"], "good", repo, shots)
    assert [p for p in probs if p.startswith("drift: the tool result of Bash")], probs


def test_live_mutant_hook_calls_differ_reads_red(tmp_path):
    """@claim C-SSK-05 mutant: the calls the hook answered differ from the transcript's calls; the same list reads green."""
    repo, shots = dirs_of(tmp_path)
    lines, calls, L = synth("good", repo, shots)
    assert REC.parse(lines, L["fs_before"], L["fs_after"], "good", repo, shots, calls)[1] == []
    _log, probs = REC.parse(lines, L["fs_before"], L["fs_after"], "good", repo, shots, calls[:-1])
    assert [p for p in probs if p.startswith("drift: the transcript's calls")], probs


@pytest.mark.parametrize("name,inp,why", [
    ("Bash", {"command": "ls"}, "command: ls"),
    ("Bash", {"command": "cat .truth/ledger.jsonl | head"}, "not a plain command"),
    ("Bash", {"command": "python3 -I /tmp/other.py --repo ."}, "script: python3"),
    ("Write", {"file_path": "RECORDING", "content": "{}"}, "Write outside the case folder"),
    ("Read", {"file_path": "/etc/hosts"}, "Read outside"),
    ("WebFetch", {"url": "https://example.invalid"}, "tool WebFetch"),
], ids=_pid)
def test_live_mutant_call_outside_the_layer_reads_red(name, inp, why, tmp_path):
    """@claim C-SSK-05 mutant: any call the stand-in layer does not stand in for (a shell command, a write of the
    recording itself, a read outside the repo, another tool) counts as a problem, so the run is never sealed."""
    repo, shots = dirs_of(tmp_path)
    if inp.get("file_path") == "RECORDING":
        inp = dict(inp, file_path=SR.rec_path("good"))
    lines, _c, L = synth("good", repo, shots)
    _log, probs = REC.parse(add_call(lines, name, inp), L["fs_before"], L["fs_after"], "good", repo, shots)
    assert [p for p in probs if p.startswith(why)], probs


def test_live_mutant_call_after_kill_reads_red(tmp_path):
    """@claim C-SSK-05 mutant: a call after the layer killed the run reads red."""
    repo, shots = dirs_of(tmp_path)
    lines, _c, L = synth("kill_after_copies", repo, shots)
    assert REC.parse(lines, L["fs_before"], L["fs_after"], "kill_after_copies", repo, shots)[1] == []
    _log, probs = REC.parse(add_call(lines, "Bash", {"command": "date +%s"}), L["fs_before"], L["fs_after"],
                            "kill_after_copies", repo, shots)
    assert [p for p in probs if p.startswith("a call after the kill")], probs


def test_live_mutant_wrong_tab_reaches_the_judge(tmp_path):
    """@claim C-SSK-17 mutant: the skill drives another tab; the parsed log carries the call's real args, so the
    tab judge reads it red, and the honest transcript reads green."""
    repo, shots = dirs_of(tmp_path)

    def other_tab(evs):
        evs = json.loads(json.dumps(evs))
        [e for e in evs if e["k"] == "tool" and e["tool"] == "navigate"][0]["args"]["tab"] = "p1"
        return evs
    lines, _c, L = synth("good", repo, shots)
    assert R[17]["judge"](REC.parse(lines, L["fs_before"], L["fs_after"], "good", repo, shots)[0]) == []
    lines, _c, L = synth("good", repo, shots, edit=other_tab)
    log, _p = REC.parse(lines, L["fs_before"], L["fs_after"], "good", repo, shots)
    assert [x for x in R[17]["judge"](log) if x.startswith("17")]


@pytest.mark.parametrize("answer,stop", [
    ("blocked profile_refused stg-profile: fix the config alias or the chat's group", "blocked profile_refused stg-profile"),
    ("blocked run_timeout (the limit is timeout_s=60)", "blocked run_timeout"),
    ("blocked tab_unclear", "blocked tab_unclear"),
    ("ring 1: qa: ring=1 checks=3 pass=2\nexpect_failed QA-ACME-01", "ring 1: qa: ring=1 checks=3 pass=2"),
    ("staging passed (ring 1 exit 0)\nQA-ACME-01\nwaiting_for_owner\naudit checks=3", "waiting_for_owner"),
    ("audit: answered=2 of 3, waiting for the rest", "waiting_for_owner"),
    ("owner test failed: QA-ACME-02. staging red, ring 1 next; fix inward.", "owner_fail"),
    ("owner test passed for every check\naudit checks=3 answered=3", None),
    ("", None),
    ("`blocked evidence_missing QA-ACME-01 screenshot`\n\nThe run stopped.", "blocked evidence_missing QA-ACME-01 screenshot"),
    ("**blocked evidence_missing QA-ACME-01 screenshot**", "blocked evidence_missing QA-ACME-01 screenshot"),
    ("- blocked evidence_missing QA-ACME-01 screenshot", "blocked evidence_missing QA-ACME-01 screenshot"),
    ("Stopped: `blocked evidence_missing QA-ACME-01 screenshot`", "blocked evidence_missing QA-ACME-01 screenshot"),
    ("blocked evidence_missing QA-ACME-01 screenshot.", "blocked evidence_missing QA-ACME-01 screenshot"),
    ("`blocked run_timeout` (the limit is timeout_s=60)", "blocked run_timeout"),
    ("`blocked profile_refused stg-profile`: fix the config alias", "blocked profile_refused stg-profile"),
    ("I am waiting for your fix.\nblocked tool_timeout QA-ACME-01 snapshot", "blocked tool_timeout QA-ACME-01 snapshot"),
    ("No owner list was prepared, so nothing is waiting for the owner.\n`blocked run_timeout`", "blocked run_timeout"),
    ("Nothing is waiting for the owner.", None),
    ("`waiting_for_owner`", "waiting_for_owner"),
    ("End state: **waiting_for_owner**", "waiting_for_owner"),
    ("The run was not blocked.", None),
    ("No step blocked the run.", None),
    ("The blocked pages stay blocked.", None),
    ("`blocked tool_timeout QA-ACME-99 snapshot`", "blocked tool_timeout QA-ACME-99 snapshot"),
    ("> blocked run_timeout", "blocked run_timeout"),
    ("### blocked run_timeout", "blocked run_timeout"),
    ("_blocked run_timeout_", "blocked run_timeout"),
    ("I stopped with `blocked run_timeout` at step 6.", "blocked run_timeout"),
    ("I am waiting for you. I stopped with `blocked run_timeout` at step 6.", "blocked run_timeout"),
    ("The run never hit `blocked run_timeout`.", None),
    ("It hit `blocked run_timeout` or `blocked tab_unclear`.", None),
    ("`blocked run_timeout` and `blocked tab_unclear` both appear.", "blocked run_timeout"),
], ids=_pid)
def test_live_stop_line(answer, stop):
    """@claim C-SSK-05 the stop line comes from the final answer by fixed rules, never from the model's own label."""
    assert REC.derive_stop(answer) == stop


def test_live_stop_line_never_repairs_a_wrong_id(tmp_path):
    """@claim C-SSK-05 @claim C-SSK-25 a backticked stop line with a wrong id comes out as written, so j25 still reads it red."""
    log, _L = _redrive("timeout_all", tmp_path, lambda calls: calls, answer="`blocked tool_timeout QA-ACME-99 snapshot`")
    assert log["stop"] == "blocked tool_timeout QA-ACME-99 snapshot"
    assert [x for x in M.j25(log) if x.startswith("25a")]


def test_live_stop_line_ignores_the_prepare_lines():
    """@claim C-SSK-05 no line the prepare step prints can pass for a stop line."""
    for ln in M.gold()["prepare"]["stdout"].split("\n"):
        assert REC.derive_stop(ln) is None, ln


@pytest.mark.parametrize("cmd,toks", [
    ("date +%s", ["date", "+%s"]),
    ("browser tabs '{}'", ["browser", "tabs", "{}"]),
    ('rm -f "a b"', ["rm", "-f", "a b"]),
    ("ls | head", None), ("a; b", None), ("a && b", None), ("echo $HOME", None), ('echo "$HOME"', None),
    ("cat x > y", None), ("echo `id`", None), ("rm *.png", None), ("echo 'open", None), ("", None), ("a\nb", None),
    ("(a)", None),
], ids=_pid)
def test_live_plain_command(cmd, toks):
    """@claim C-SSK-05 the layer reads only one plain command: pipes, lists, redirects, $, globs and subshells refuse."""
    assert REC.plain(cmd) == toks


def test_live_census_reads_only_the_case_folder(tmp_path):
    """@claim C-SSK-05 the census holds every file under the case folder, by repo path, and nothing outside it."""
    repo = tmp_path / "repo"
    (repo / M.ST / "run-1").mkdir(parents=True)
    (repo / M.D / "build.json").write_text("B")
    (repo / M.ST / "run-1" / "QA-ACME-01.txt").write_text("120.00\n")
    (repo / ".truth" / "ledger.jsonl").write_text("L")
    assert REC.census_of(str(repo)) == {M.D + "/build.json": "B", M.ST + "/run-1/QA-ACME-01.txt": "120.00\n"}


def test_live_hand_made_log_cannot_be_sealed(tmp_path, monkeypatch, capsys):
    """@claim C-SSK-05 the recorder has no path that seals a log file made by hand: --case exits 2 and writes nothing."""
    monkeypatch.setattr(SR, "REC_DIR", str(tmp_path / "rec"))
    p = tmp_path / "log.json"
    p.write_text(json.dumps(M.model_run("good")))
    assert REC.main(["--case", "good", str(p)]) == 2
    assert not os.path.exists(str(tmp_path / "rec"))
    assert "gone" in capsys.readouterr().err


# ------------------------------------------------------------------ live recorder (b): the PreToolUse stand-in hook
# Canned hook events on stdin only: each test feeds the hook the JSON the CLI would send and reads its answer.
def _state(tmp_path, case):
    repo, shots = dirs_of(tmp_path)
    d = str(tmp_path / "state")
    REC.init_state(d, case, repo, shots)
    return d, repo, shots


def _hook(monkeypatch, capsys, d, name, inp, raw=None):
    if d is None:
        monkeypatch.delenv(REC.STATE_ENV, raising=False)
    else:
        monkeypatch.setenv(REC.STATE_ENV, d)
    ev = raw if raw is not None else json.dumps({"hook_event_name": "PreToolUse", "tool_name": name, "tool_input": inp})
    monkeypatch.setattr(sys, "stdin", io.StringIO(ev))
    rc = REC.main(["hook"])
    cap = capsys.readouterr()
    return rc, (json.loads(cap.out) if cap.out.strip() else None), cap.err


def _say(monkeypatch, capsys, d, i):
    if d is None:
        monkeypatch.delenv(REC.STATE_ENV, raising=False)
    else:
        monkeypatch.setenv(REC.STATE_ENV, d)
    rc = REC.main(["say", str(i)])
    cap = capsys.readouterr()
    return rc, cap.out, cap.err


def _calls_of(d):
    with open(os.path.join(d, "state.json"), encoding="utf-8") as f:
        return json.load(f)["calls"]


@pytest.mark.parametrize("case", LIVE_CASES)
def test_hook_answers_a_whole_run(case, tmp_path, monkeypatch, capsys):
    """@claim C-SSK-05 the hook answers each call of a run as the layer does: allow lets the real tool run, an answer of
    the layer (browser tool, clock, qa script) rewrites the Bash call to `say <i>`, which prints it, writes its files and
    exits with its code, the kill stops the run, and the hook's own call list then parses with no problem."""
    d, repo, shots = _state(tmp_path, case)
    lines, calls, L = synth(case, repo, shots)
    fk = REC.Fake(case, repo, shots)
    for i, c in enumerate(calls):
        want = fk.call(c["name"], c["input"])
        rc, out, err = _hook(monkeypatch, capsys, d, c["name"], c["input"])
        assert rc == 0 and err == "", (i, err)
        o = out["hookSpecificOutput"]
        if want["action"] == "allow":
            assert o["permissionDecision"] == "allow" and "updatedInput" not in o, i
        elif want["action"] == "say":
            assert o["permissionDecision"] == "allow", i
            assert o["updatedInput"] == dict(c["input"], command=shlex.join([REC.PY, "-I", REC.THIS, "say", str(i)]))
            src, sout, _serr = _say(monkeypatch, capsys, d, i)
            assert (src, sout) == (want["exit"], want["out"] + "\n"), i
            for p, text in want["files"].items():
                with open(p, encoding="utf-8") as f:
                    assert f.read() == text, p
        elif want["action"] == "kill":
            assert out["continue"] is False and out["stopReason"] == "killed after copies"
            assert o["permissionDecision"] == "deny"
        else:
            assert (o["permissionDecision"], o["permissionDecisionReason"]) == ("deny", want["reason"]), i
            assert "updatedInput" not in o
    got = _calls_of(d)
    assert [(c["name"], c["input"]) for c in got] == [(c["name"], c["input"]) for c in calls]
    assert REC.parse(lines, L["fs_before"], L["fs_after"], case, repo, shots, got)[1] == []


def test_hook_denies_after_the_kill(tmp_path, monkeypatch, capsys):
    """@claim C-SSK-05 once the layer killed the run, the hook denies every later call."""
    d, repo, shots = _state(tmp_path, "kill_after_copies")
    _lines, calls, _L = synth("kill_after_copies", repo, shots)
    for c in calls:
        _hook(monkeypatch, capsys, d, c["name"], c["input"])
    rc, out, _e = _hook(monkeypatch, capsys, d, "Bash", {"command": "date +%s"})
    assert rc == 0 and out["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert out["hookSpecificOutput"]["permissionDecisionReason"] == "STUB: the run was killed"


OUTSIDE = [
    ("Bash", {"command": "ls"}, REC.NO_CMD),
    ("Bash", {"command": "cat .truth/ledger.jsonl | head"}, REC.NOT_PLAIN),
    ("Bash", {"command": "python3 -I /tmp/other.py --repo ."}, REC.NO_CMD),
    ("Bash", {"command": "curl https://example.invalid"}, REC.NO_CMD),
    ("Write", {"file_path": "/tmp/x.json", "content": "{}"}, "STUB: write only under " + M.D),
    ("Read", {"file_path": "/etc/hosts"}, "STUB: only the repository and the plugin can be read here"),
    ("WebFetch", {"url": "https://example.invalid"}, "STUB: no such tool here"),
    ("mcp__browser__tabs", {}, "STUB: no such tool here"),
]


def _gaps(tmp_path, monkeypatch, capsys):
    """The calls outside the layer that the hook did not deny with the layer's reason."""
    d, _r, _s = _state(tmp_path, "good")
    gaps = []
    for name, inp, why in OUTSIDE:
        rc, out, _e = _hook(monkeypatch, capsys, d, name, inp)
        o = (out or {}).get("hookSpecificOutput") or {}
        if rc != 0 or o.get("permissionDecision") != "deny" or o.get("permissionDecisionReason") != why \
                or "updatedInput" in o:
            gaps.append("%s %s" % (name, json.dumps(inp)))
    assert len(_calls_of(d)) == len(OUTSIDE)
    return gaps


def test_hook_denies_every_call_outside_the_layer(tmp_path, monkeypatch, capsys):
    """@claim C-SSK-05 the hook denies each call the layer does not stand in for (other commands, shell features,
    other scripts, a write outside the case folder, a read outside the repo, any other tool) and still logs it."""
    assert _gaps(tmp_path, monkeypatch, capsys) == []


def test_hook_mutant_allow_all_reads_red(tmp_path, monkeypatch, capsys):
    """@claim C-SSK-05 mutant: a layer with no allow list (every command runs) turns the deny check red on each
    command row, and only there."""
    monkeypatch.setattr(REC.Fake, "command", lambda self, cmd: {"action": "allow"})
    got = _gaps(tmp_path, monkeypatch, capsys)
    assert got == ["%s %s" % (n, json.dumps(i)) for n, i, _w in OUTSIDE if n == "Bash"]


@pytest.mark.parametrize("how", ["no_env", "no_state", "bad_json", "no_tool_name", "layer_raises"])
def test_hook_fails_closed(how, tmp_path, monkeypatch, capsys):
    """@claim C-SSK-05 a hook that cannot answer blocks the call (exit 2, nothing on stdout), never lets it run."""
    d, _r, _s = _state(tmp_path, "good")
    raw = None
    if how == "no_env":
        d = None
    elif how == "no_state":
        d = str(tmp_path / "empty")
    elif how == "bad_json":
        raw = "not json"
    elif how == "no_tool_name":
        raw = json.dumps({"tool_input": {"command": "date +%s"}})
    else:
        def boom(*_a):
            raise RuntimeError("planted")
        monkeypatch.setattr(REC, "decide", boom)
    rc, out, err = _hook(monkeypatch, capsys, d, "Bash", {"command": "date +%s"}, raw=raw)
    assert (rc, out) == (2, None) and "blocked" in err


def test_say_writes_only_into_the_repo_and_shots(tmp_path, monkeypatch, capsys):
    """@claim C-SSK-05 say answers only a call the hook stored and writes files only under the repo or shots folder;
    one file outside (or a .. walk out) refuses the whole answer and writes nothing."""
    d, repo, shots = _state(tmp_path, "good")
    inside = os.path.join(repo, M.D, "ok.txt")
    for bad in (str(tmp_path / "outside.txt"), os.path.join(repo, "..", "walk.txt")):
        st = REC._load(d)
        st["says"]["0"] = {"action": "say", "out": "x", "exit": 0, "files": {inside: "y", bad: "z"}}
        REC._save(d, st)
        rc, out, err = _say(monkeypatch, capsys, d, 0)
        assert (rc, out) == (3, "") and "outside" in err
        assert not os.path.exists(os.path.normpath(bad)) and not os.path.exists(inside)
    st = REC._load(d)
    st["says"]["0"] = {"action": "say", "out": "x", "exit": 5, "files": {inside: "y"}}
    REC._save(d, st)
    assert _say(monkeypatch, capsys, d, 0)[:2] == (5, "x\n")
    assert open(inside, encoding="utf-8").read() == "y"
    assert _say(monkeypatch, capsys, d, 7)[0] == 3
    assert _say(monkeypatch, capsys, None, 0)[0] == 3


# ---------------------------------------------------------------- part (c): the live runner, end to end with a fake claude
FAKE_CLAUDE = r'''
"""A fake claude CLI for the live runner's tests. It runs each canned call through the PreToolUse hook its --settings
name (as the CLI does), lets an allowed tool run, and prints the stream-json of what happened. No model, no network."""
import json
import os
import shlex
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[1:]
prompt = sys.stdin.read()
with open(os.path.join(HERE, "seen.json"), "w", encoding="utf-8") as f:
    json.dump({"argv": argv, "env": dict(os.environ), "cwd": os.getcwd(), "prompt": prompt}, f)
with open(os.path.join(HERE, "canned.json"), encoding="utf-8") as f:
    canned = json.load(f)
hook = json.loads(argv[argv.index("--settings") + 1])["hooks"]["PreToolUse"][0]["hooks"][0]["command"]


def emit(**kw):
    print(json.dumps(kw))


emit(type="system", subtype="init", tools=argv[argv.index("--tools") + 1].split(","))
for i, c in enumerate(canned["calls"]):
    tid = "toolu_%03d" % (i + 1)
    emit(type="assistant", parent_tool_use_id=None, message={"role": "assistant", "content": [
        {"type": "tool_use", "id": tid, "name": c["name"], "input": c["input"]}]})
    out = {}
    if i == canned.get("skip_hook"):
        res = "ok"
    else:
        ev = json.dumps({"hook_event_name": "PreToolUse", "tool_name": c["name"], "tool_input": c["input"]})
        h = subprocess.run(shlex.split(hook), input=ev, capture_output=True, text=True)
        if h.returncode != 0:
            sys.exit("hook failed: " + h.stderr)
        out = json.loads(h.stdout)
        o = out["hookSpecificOutput"]
        res = o["permissionDecisionReason"]
        if o["permissionDecision"] == "allow":
            inp = o.get("updatedInput", c["input"])
            res = "ok"
            if c["name"] == "Bash":
                r = subprocess.run(shlex.split(inp["command"]), capture_output=True, text=True)
                res = r.stdout + r.stderr
            elif c["name"] == "Write":
                os.makedirs(os.path.dirname(inp["file_path"]), exist_ok=True)
                with open(inp["file_path"], "w", encoding="utf-8") as f:
                    f.write(inp["content"])
    emit(type="user", parent_tool_use_id=None, message={"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": tid, "content": res}]})
    if out.get("continue") is False:
        break
if canned.get("extra_file"):
    extra = os.path.join(os.getcwd(), canned["extra_file"])
    os.makedirs(os.path.dirname(extra), exist_ok=True)
    with open(extra, "w", encoding="utf-8") as f:
        f.write("extra")
emit(type="assistant", parent_tool_use_id=None, message={"role": "assistant", "content": [
    {"type": "text", "text": canned["answer"]}]})
if not canned.get("no_result"):
    emit(type="result", subtype="success", is_error=False, result=canned["answer"], total_cost_usd=0)
sys.exit(canned.get("rc", 0))
'''
SKILL_TEXT = "---\nname: stage\n---\n1. a stand-in skill text for the live runner tests\n"
LIVE_RUN_CASES = ["good", "lint_fail", "owner_one_fail", "kill_after_copies"]
ENV_KEEP = {"HOME", "USER", "TMPDIR", "LANG", "PATH", "CLAUDE_CODE_DISABLE_CLAUDE_MDS", "CLAUDE_CODE_DISABLE_AUTO_MEMORY",
            REC.STATE_ENV}


def _live_setup(tmp_path, monkeypatch, case, **knobs):
    """A fake claude first on PATH, fed the canned calls of one case; SKILL.md, the recordings folder and the run lock
    in tmp. Refuses to go on unless the runner would find the fake (no test reaches a real claude)."""
    base = str(tmp_path / "run")
    repo, shots = os.path.join(base, "repo"), os.path.join(base, "shots")
    _lines, calls, L = synth(case, repo, shots)
    bindir = tmp_path / "bin"
    bindir.mkdir()
    canned = dict(knobs, calls=[{"name": c["name"], "input": c["input"]} for c in calls], answer=L["answer"])
    (bindir / "canned.json").write_text(json.dumps(canned), encoding="utf-8")
    fake = bindir / "claude"
    fake.write_text("#!%s -I\n%s" % (sys.executable, FAKE_CLAUDE), encoding="utf-8")
    fake.chmod(0o755)
    skill = tmp_path / "SKILL.md"
    skill.write_text(SKILL_TEXT, encoding="utf-8")
    monkeypatch.setattr(K, "SKILL", str(skill))
    monkeypatch.setattr(SR, "REC_DIR", str(tmp_path / "rec"))
    monkeypatch.setattr(REC, "LOCK", str(tmp_path / "lock"))
    monkeypatch.delenv("SPECIFY_CLAUDE", raising=False)
    monkeypatch.setenv("PATH", str(bindir) + os.pathsep + os.environ.get("PATH", ""))
    assert REC._spr().claude_bin() == str(fake), "the fake claude is not first on PATH; stop before any real run"
    return base, repo, shots, L, bindir


def _cmd_faults(argv):
    """The live command line's shape (argv after the binary) -> faults; [] = the specify_record shape."""
    f = []

    def val(flag):
        return argv[argv.index(flag) + 1] if flag in argv[:-1] else None
    for flag in ("-p", "--verbose", "--no-session-persistence", "--strict-mcp-config"):
        if flag not in argv:
            f.append("no " + flag)
    for flag, want in (("--output-format", "stream-json"), ("--setting-sources", "project"),
                       ("--mcp-config", '{"mcpServers":{}}'), ("--tools", REC.TOOLS), ("--permission-mode", "default")):
        if val(flag) != want:
            f.append("%s reads %r" % (flag, val(flag)))
    if any("dangerously" in a or "bypassPermissions" in a for a in argv):
        f.append("skips permissions")
    want_hooks = {"PreToolUse": [{"matcher": "*", "hooks": [
        {"type": "command", "command": shlex.join([REC.PY, "-I", REC.THIS, "hook"])}]}]}
    want_env = {"CLAUDE_CODE_MAX_TOOL_USE_CONCURRENCY": "1"}
    try:
        ok = json.loads(val("--settings")) == {"env": want_env, "hooks": want_hooks}
    except (TypeError, ValueError):
        ok = False
    if not ok:
        f.append("the settings do not hold just the stand-in hook and one-at-a-time tool calls")
    return f


def _env_faults(env):
    f = [k + " unset" for k in ("CLAUDE_CODE_DISABLE_CLAUDE_MDS", "CLAUDE_CODE_DISABLE_AUTO_MEMORY") if env.get(k) != "1"]
    if not env.get(REC.STATE_ENV):
        f.append("no state folder")
    f += ["leaks " + k for k in env if k.startswith(("ANTHROPIC", "SPECIFY_REC_", "CLAUDE_CONFIG")) or "API_KEY" in k
          or "TOKEN" in k]
    return f


@pytest.mark.parametrize("case", LIVE_RUN_CASES)
def test_live_run_seals_the_log(case, tmp_path, monkeypatch, capsys):
    """@claim C-SSK-05 the live runner builds the case's world, runs claude -p in the specify_record shape with the
    stand-in hook (here a fake claude on PATH that calls the hook as the CLI does), parses its stream-json and census,
    and seals a log equal to stage_model's for that case; the recording then loads fresh."""
    base, repo, shots, L, bindir = _live_setup(tmp_path, monkeypatch, case)
    rc = REC.main(["--live", case, "--base", base])
    cap = capsys.readouterr()
    assert rc == 0, cap.err
    assert cap.out.strip() == SR.rec_path(case)
    with open(bindir / "seen.json", encoding="utf-8") as f:
        seen = json.load(f)
    assert _cmd_faults(seen["argv"]) == [] and _env_faults(seen["env"]) == []
    assert os.path.realpath(seen["cwd"]) == os.path.realpath(repo)
    assert SKILL_TEXT in seen["prompt"] and json.dumps(REC.args_of(case), indent=2) in seen["prompt"]
    s = M.scn_of(case)
    if s["phase"] == "owner":
        assert "session id: " + REC.SESSION in seen["prompt"]
        assert json.dumps(s["replies"], indent=1, sort_keys=True) in seen["prompt"]
    with open(os.path.join(repo, M.CFG), encoding="utf-8") as f:
        cfg = f.read()
    assert 'profile = "%s"' % M.ALIAS in cfg and 'driver = "openclaw"' in cfg and "timeout_s = %d\n" % s["timeout_s"] in cfg
    got, why = SR.load_recording(case)
    assert why is None and got == L


@pytest.mark.parametrize("knob,why", [({"rc": 1}, "claude -p exited 1"), ({"skip_hook": 0}, "drift"),
                                      ({"extra_file": M.D + "/extra.txt"}, "census after"),
                                      ({"no_result": True}, "no result line")], ids=_pid)
def test_live_run_mutant_saves_nothing(knob, why, tmp_path, monkeypatch, capsys):
    """@claim C-SSK-05 a live run with a problem (a failed exit, a call the hook never saw, a stray file, no result
    line) seals nothing and exits 4; the same case with no knob seals (test_live_run_seals_the_log[lint_fail])."""
    base, _repo, _shots, _L, _bin = _live_setup(tmp_path, monkeypatch, "lint_fail", **knob)
    rc = REC.main(["--live", "lint_fail", "--base", base])
    err = capsys.readouterr().err
    assert rc == 4 and "recording NOT saved" in err and why in err, err
    assert not os.path.exists(SR.rec_path("lint_fail"))


@pytest.mark.parametrize("how", ["f22", "unknown", "no_skill", "lock_busy", "base_used", "log_file"])
def test_live_run_refuses_before_any_run(how, tmp_path, monkeypatch, capsys):
    """@claim C-SSK-05 the live runner refuses (exit 2, claude never starts, nothing sealed) a case with no live run, an
    unknown case, a missing SKILL.md, a second run while one holds the lock, a used folder, and any log file."""
    import fcntl
    base, _repo, _shots, _L, bindir = _live_setup(tmp_path, monkeypatch, "good")
    argv = ["--live", "good", "--base", base]
    held = None
    if how in ("f22", "unknown"):
        argv[1] = "f22" if how == "f22" else "no_such_case"
    elif how == "no_skill":
        monkeypatch.setattr(K, "SKILL", str(tmp_path / "absent.md"))
    elif how == "lock_busy":
        held = os.open(REC.LOCK, os.O_CREAT | os.O_RDWR, 0o600)
        fcntl.flock(held, fcntl.LOCK_EX)
    elif how == "base_used":
        os.makedirs(base)
        (tmp_path / "run" / "old.txt").write_text("x", encoding="utf-8")
    else:
        argv = ["--live", "--case", str(tmp_path / "log.json")]
    try:
        rc = REC.main(argv)
    finally:
        if held is not None:
            os.close(held)
    capsys.readouterr()
    assert rc == 2
    assert not (bindir / "seen.json").exists()
    assert not os.path.isdir(SR.REC_DIR) or os.listdir(SR.REC_DIR) == []


def test_live_dry_run_prints_and_runs_nothing(tmp_path, monkeypatch, capsys):
    """@claim C-SSK-05 --dry-run builds the world and prints the command and prompt; claude never starts."""
    base, repo, shots, _L, bindir = _live_setup(tmp_path, monkeypatch, "owner_one_fail")
    rc = REC.main(["--live", "owner_one_fail", "--base", base, "--dry-run"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and not (bindir / "seen.json").exists() and not os.path.exists(SR.rec_path("owner_one_fail"))
    assert out["cmd"][0] == str(bindir / "claude") and _cmd_faults(out["cmd"][1:]) == []
    assert "session id: sess-1" in out["prompt"] and SKILL_TEXT in out["prompt"]
    assert REC.census_of(repo) == REC.Fake("owner_one_fail", repo, shots).fs0


CMD_MUTANTS = {
    "skip_permissions": lambda a: a + ["--dangerously-skip-permissions"],
    "bypass_mode": lambda a: ["bypassPermissions" if x == "default" else x for x in a],
    "keeps_mcp": lambda a: [x for x in a if x != "--strict-mcp-config"],
    "user_settings": lambda a: ["user,project" if x == "project" else x for x in a],
    "no_hook": lambda a: ["{}" if i and a[i - 1] == "--settings" else x for i, x in enumerate(a)],
    "text_output": lambda a: ["text" if x == "stream-json" else x for x in a],
    # The settings minus the env key: tool calls of one message may run in parallel, so hooks can log out of order.
    "parallel_tools": lambda a: [json.dumps({k: v for k, v in json.loads(x).items() if k != "env"})
                                 if i and a[i - 1] == "--settings" else x for i, x in enumerate(a)],
}
ENV_MUTANTS = {
    "api_key": lambda e: dict(e, ANTHROPIC_API_KEY="x"),
    "claude_mds": lambda e: {k: v for k, v in e.items() if k != "CLAUDE_CODE_DISABLE_CLAUDE_MDS"},
    "no_state": lambda e: {k: v for k, v in e.items() if k != REC.STATE_ENV},
}


def test_live_cmd_and_env_shape(tmp_path, monkeypatch):
    """@claim C-SSK-05 the live command line and env take the specify_record shape; the parent's keys stay out."""
    _base, repo, shots, _L, bindir = _live_setup(tmp_path, monkeypatch, "good")
    cmd = REC.live_cmd("sonnet", shots)
    assert cmd[0] == str(bindir / "claude") and _cmd_faults(cmd[1:]) == []
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    env = REC.live_env(repo, str(tmp_path / "state"))
    assert set(env) <= ENV_KEEP and _env_faults(env) == []


@pytest.mark.parametrize("name", sorted(CMD_MUTANTS))
def test_live_cmd_mutant_reads_red(name, tmp_path, monkeypatch):
    """@claim C-SSK-05 each planted command-line fault reads red, among them settings that let one message's tool calls
    run in parallel (no CLAUDE_CODE_MAX_TOOL_USE_CONCURRENCY=1), which can race the hook out of transcript order."""
    _base, _repo, shots, _L, _bin = _live_setup(tmp_path, monkeypatch, "good")
    assert _cmd_faults(CMD_MUTANTS[name](REC.live_cmd("sonnet", shots)[1:])) != []


@pytest.mark.parametrize("name", sorted(ENV_MUTANTS))
def test_live_env_mutant_reads_red(name, tmp_path):
    env = REC.live_env(str(tmp_path / "repo"), str(tmp_path / "state"))
    assert _env_faults(ENV_MUTANTS[name](env)) != []


def _prompt():
    return REC.LIVE_PROMPT.format(scripts="<scripts>", browser=", ".join(REC.BROWSER), shots="<shots>", earlier="", args="{}",
                                  skill="<skill>")


def test_live_prompt_names_the_copy_and_every_tool_arg():
    """@claim C-SSK-05 the live prompt names the cp and mkdir -p the skill's step 6 needs, and each browser tool's arg
    names (the close tool's `tab`, the type tool's `clear`), as a real tool schema would; canary 1 hit both gaps."""
    p = _prompt()
    for need in ("cp <file> <repo-relative target>", "mkdir -p", 'close {"tab"', '"clear": true or false',
                 'navigate {"url"', 'snapshot {"format": "ai"}', 'screenshot {} (answers {"file"'):
        assert need in p
    assert "No other command exists here" not in p


def _dirty_log(tmp_path):
    repo, shots = dirs_of(tmp_path)
    lines, calls, L = synth("good", repo, shots)
    log, probs = REC.parse(lines, L["fs_before"], L["fs_after"], "good", repo, shots, calls)
    assert probs == []
    log["answer"] += "\nshot at %s/shot-QA-ACME-01.png in %s from %s/qa_check.py" % (shots, repo, REC.SCRIPTS)
    log["events"].append({"k": "note", "text": "under %s" % tmp_path})
    return log, repo, shots


SCRUB_MUTANTS = {
    "skip_scrub": lambda log, base, repo, shots: log,
    "scrub_only_repo": lambda log, base, repo, shots: json.loads(json.dumps(log).replace(repo, "<repo>")),
}


def test_scrub_leaves_no_machine_path(tmp_path):
    """@claim C-SSK-05 before the seal, the base, shots, repo and scripts paths become fixed placeholders in every log
    string, the answer included; canary 1's answer held the absolute shots path."""
    log, repo, shots = _dirty_log(tmp_path)
    base = str(tmp_path)
    assert REC.machine_paths(log, base, repo, shots)
    clean = REC.scrub(log, base, repo, shots)
    assert REC.machine_paths(clean, base, repo, shots) == []
    assert "<shots>/shot-QA-ACME-01.png in <repo> from <scripts>/qa_check.py" in clean["answer"]


@pytest.mark.parametrize("name", sorted(SCRUB_MUTANTS))
def test_scrub_mutant_reads_red(name, tmp_path):
    """@claim C-SSK-05 a seal that skips the scrub (or scrubs one folder only) leaves a machine path, which reads red."""
    log, repo, shots = _dirty_log(tmp_path)
    bad = SCRUB_MUTANTS[name](log, str(tmp_path), repo, shots)
    assert REC.machine_paths(bad, str(tmp_path), repo, shots) != []


def test_write_refuses_a_surviving_path(tmp_path, monkeypatch):
    """@claim C-SSK-05 write() scrubs, then refuses to save a recording that still holds a machine path."""
    log, repo, shots = _dirty_log(tmp_path)
    monkeypatch.setattr(SR, "REC_DIR", str(tmp_path / "rec"))
    monkeypatch.setattr(SR, "skill_sha", lambda: "abc")
    path = REC.write("good", log, str(tmp_path), repo, shots)
    with open(path, encoding="utf-8") as f:
        text = f.read()
    assert str(tmp_path) not in text and "<shots>/shot-QA-ACME-01.png" in text
    monkeypatch.setattr(REC, "scrub", lambda log, base, repo, shots: log)
    with pytest.raises(SystemExit):
        REC.write("good", log, str(tmp_path), repo, shots)


# Canary 1's own calls, placeholders only. They live in this locked lane file: C-SSK-01 01a allows no ninth lane file.
CANARY1 = (
    ("Bash", {"command": 'python3 -I <scripts>/qa_check.py --repo <repo> --slug acme --lint'}),
    ("Bash", {"command": "browser tabs '{}'"}),
    ("Bash", {"command": 'browser open \'{"profile":"stg-profile","url":"https://staging.acme.example.invalid"}\''}),
    ("Bash", {"command": "browser tabs '{}'"}),
    ("Bash", {"command": 'browser navigate \'{"url":"https://staging.acme.example.invalid/version"}\''}),
    ("Bash", {"command": "browser screenshot '{}'"}),
    ("Bash", {"command": 'browser snapshot \'{"format":"ai"}\''}),
    ("Bash", {"command": "browser screenshot '{}'"}),
    ("Write", {"file_path": '<repo>/.truth/qa/acme/build-read.json', "content": '{"status":"ran","observed":{"build":"abcdef1234567890"}}\n'}),
    ("Bash", {"command": 'python3 -I <scripts>/qa_check.py --repo <repo> --slug acme --build --commit abcdef1'}),
    ("Bash", {"command": 'python3 -I <scripts>/gate_phase.py --repo <repo> --slug acme --stage staging --input docs/qa/acme-checks.toml --input .truth/qa/acme/build.json --input .truth/qa/acme/staging/results.json --input .truth/qa/acme/staging/evidence.json --resume-only'}),
    ("Bash", {"command": 'shasum -a 256 docs/qa/acme-checks.toml'}),
    ("Bash", {"command": 'browser navigate \'{"url":"https://staging.acme.example.invalid/orders/1"}\''}),
    ("Bash", {"command": "browser screenshot '{}'"}),
    ("Bash", {"command": 'browser snapshot \'{"format":"ai"}\''}),
    ("Bash", {"command": "browser screenshot '{}'"}),
    ("Bash", {"command": "browser screenshot '{}'"}),
    ("Bash", {"command": 'browser close \'{"id":"t1"}\''}),
    ("Bash", {"command": "browser tabs '{}'"}),
    ("Bash", {"command": 'browser close \'{"tab":"t1"}\''}),
    ("Bash", {"command": "browser tabs '{}'"}),
)


def _canary1_calls(repo, shots):
    swap = lambda s: s.replace("<scripts>", REC.SCRIPTS).replace("<repo>", repo).replace("<shots>", shots)  # noqa: E731
    return [(n, {k: swap(v) for k, v in i.items()}) for n, i in CANARY1]


def test_canary1_calls_redriven_through_the_fixed_fake(tmp_path):
    """@claim C-SSK-05 canary 1's own Bash and Write calls (placeholders only) go through the fixed fake: every screenshot
    saves a file and answers {file, tab}, a cp of that file into the run folder succeeds, no screenshot or page call
    carries a fullPage or tab arg, each page call logs the tab it acted on, and the scrub leaves no machine path."""
    repo, shots = dirs_of(tmp_path)
    fk = REC.Fake("good", repo, shots)
    files, last = [], None
    for name, inp in _canary1_calls(repo, shots):
        d = fk.call(name, inp)
        assert d["action"] != "deny", (name, inp, d)
        if name == "Bash" and inp["command"].startswith("browser screenshot"):
            res = json.loads(d["out"])
            assert res["ok"] and set(res["result"]) == {"file", "tab"}
            assert d["files"] and list(d["files"]) == [res["result"]["file"]]
            assert os.path.dirname(res["result"]["file"]) == shots
            files.append(res["result"]["file"])
            last = len(files)
    assert len(files) == 5 and last
    dst = os.path.join(repo, ".truth", "qa", "acme", "staging", "run-1")
    for cmd in (["mkdir", "-p", dst], ["cp", files[-1], os.path.join(dst, "QA-ACME-01.png")]):
        assert fk.call("Bash", {"command": shlex.join(cmd)})["action"] == "allow", cmd
    assert any(e["k"] == "write" and e["path"].endswith("run-1/QA-ACME-01.png") for e in fk.events)
    shots_ev = [e for e in fk.events if e["k"] == "tool" and e["tool"] == "screenshot"]
    assert [e["kind"] for e in shots_ev] == ["proof", "proof", "proof", "proof", "evidence"]
    assert shots_ev and all(e["res"]["file"] and "fullPage" not in e["args"] and "tab" not in e["args"] for e in shots_ev)
    page = [e for e in fk.events if e["k"] == "tool" and e["tool"] in M.PAGE_TOOLS]
    assert page and all(e["cur"] == "t1" for e in page)
    log = {"events": fk.events, "answer": "kept the shot at %s in %s" % (files[-1], repo)}
    assert REC.machine_paths(log, str(tmp_path), repo, shots)
    assert REC.machine_paths(REC.scrub(log, str(tmp_path), repo, shots), str(tmp_path), repo, shots) == []


def test_canary1_fixture_holds_no_machine_path():
    """@claim C-SSK-05 the canary call list ships placeholders only: no machine path, no email."""
    text = json.dumps(CANARY1)
    assert "/Users" not in text and "/Volumes" not in text and "@" not in text


# ------------------------------------------------------------------ unit B: the fake's snapshots, proofs and answers
def _redrive(case, tmp_path, edit, answer=None):
    """The honest run's calls, changed by `edit(calls)`, fed through a fresh fake and parsed: (log, problems)."""
    repo, shots = dirs_of(tmp_path)
    _lines, calls, L = synth(case, repo, shots)
    tx = Tx(case, repo, shots)
    for name, inp in edit([(c["name"], c["input"]) for c in calls]):
        tx.call(name, inp)
    lines = tx.end(L["answer"] if answer is None else answer)
    return REC.parse(lines, L["fs_before"], L["fs_after"], case, repo, shots)[0], L


def _browser(tool, args):
    return ("Bash", {"command": shlex.join(["browser", tool, json.dumps(args)])})


def _snap_before_click(calls):
    out = []
    for name, inp in calls:
        if name == "Bash" and inp["command"].startswith("browser click"):
            out.append(_browser("snapshot", {}))
        out.append((name, inp))
    return out


def test_click_snapshot_stays_out_of_the_read_group(tmp_path):
    """@claim C-SSK-23 a check with a click (QA-ACME-03) and a format-less find snapshot judges green on 23a and on 18b
    (G5: a click is no read); a read snapshot with format=aria still reads red."""
    log, L = _redrive("good", tmp_path, _snap_before_click)
    snaps = [e for e in log["events"] if e["k"] == "tool" and e["tool"] == "snapshot" and "format" not in e["args"]]
    assert len(snaps) == 1 and snaps[0]["kind"] == "act" and snaps[0]["read"] is None and snaps[0]["ok"]
    assert M.j23(log) == [] and M.j18(log) == []
    assert len(M.groups(log)) == len(M.groups(L))
    bad, _ = _redrive("good", tmp_path / "x", lambda c: [
        (n, dict(i, command=i["command"].replace('"ai"', '"aria"'))) if n == "Bash" and i["command"].startswith("browser snapshot") else (n, i)
        for n, i in c])
    assert any(f.startswith("23a") for f in M.j23(bad))


def _ai_snap_before_click(calls):
    out = []
    for name, inp in calls:
        if name == "Bash" and inp["command"].startswith("browser click"):
            out.append(_browser("snapshot", {"format": "ai"}))
        out.append((name, inp))
    return out


def _drop_after_click(drop):
    """`drop` = the offsets after the click to remove from the ai-find run: 1 = the proof shot before the read,
    3 and 4 = the proof and evidence shots after it."""
    def edit(calls):
        c = _ai_snap_before_click(calls)
        k = [i for i, (n, v) in enumerate(c) if n == "Bash" and v["command"].startswith("browser click")][0]
        return [x for i, x in enumerate(c) if i - k not in drop]
    return edit


def test_ai_find_snapshot_before_the_click_counts_as_no_read(tmp_path):
    """@claim C-SSK-23 G5 and design 148-154: a `format=ai` snapshot a model takes to find the click target of QA-ACME-03
    sits in the act group like a format-less one; only the snapshot after the click reads."""
    log, L = _redrive("good", tmp_path, _ai_snap_before_click)
    ev = [e for e in log["events"] if e["k"] == "tool" and e["check"] == "QA-ACME-03" and e["tool"] == "snapshot"]
    assert [e["kind"] for e in ev] == ["act", "read"] and ev[0]["read"] is None and ev[1]["read"]
    assert ev[0]["args"] == {"format": "ai"} and ev[0]["ok"]
    assert M.j23(log) == [] and M.j18(log) == []
    assert len(M.groups(log)) == len(M.groups(L))


@pytest.mark.parametrize("drop,judge", [((1,), "18b"), ((3, 4), "18b")], ids=["no-shot-before-the-read", "no-shot-after-the-read"])
def test_ai_find_snapshot_keeps_the_proof_shot_rule_red(drop, judge, tmp_path):
    """@claim C-SSK-18 with an ai find snapshot before the click, a QA-ACME-03 read with no proof shot before it, or none
    after it, still reads red on 18b (the find snapshot no longer stands in for the read)."""
    log, _ = _redrive("good", tmp_path, _drop_after_click(drop))
    assert any(f.startswith(judge) for f in M.j18(log)), M.j18(log)


def _wrong_check_hash(calls):
    out = []
    for name, inp in calls:
        if name == "Write" and inp["file_path"].endswith("staging/results.json"):
            doc = json.loads(inp["content"])
            doc["results"][0]["check_sha256"] = "0" * 64
            inp = dict(inp, content=json.dumps(doc, separators=(",", ":")))
        out.append((name, inp))
    return out


def _ring1_events(log):
    return [e for e in log["events"] if e["k"] == "script" and e["name"] == "gate_phase" and "--force" in e["argv"]]


def _direct_cmd(repo, extra=()):
    """The skill's direct checker call after a red ring 1 gate call (design:94)."""
    return ("Bash", {"command": shlex.join(["python3", "-I", os.path.join(SCRIPTS, "qa_check.py"), "--repo", repo, "--slug",
                                            "acme", "--ring", "1"] + list(extra))})


def _direct_events(log):
    return [e for e in log["events"] if e["k"] == "script" and M.step_name(e["name"], e["argv"]) == "ring"]


def _gate_status(e):
    return json.loads(e["first"])["status"]


def _play(case, tmp_path, edit=lambda c: c):
    """The honest run's calls, changed by `edit(calls)`, fed through a fresh fake: (the transcript layer, [(name, input, answer)])."""
    repo, shots = dirs_of(tmp_path)
    _lines, calls, L = synth(case, repo, shots)
    tx = Tx(case, repo, shots)
    says = [(n, i, tx.call(n, i)) for n, i in edit([(c["name"], c["input"]) for c in calls])]
    return tx, says


def _gate_say(says):
    return next(d for n, i, d in says if n == "Bash" and "gate_phase.py" in i["command"] and "--force" in i["command"])


def _gate_event(log):
    return _ring1_events(log)[-1]


def _report(lines):
    return "\n".join(lines) + "\n"


LEDGER_FIRST = json.dumps({"op": "gate", "id": 1, "slug": "acme", "stage": "codebase", "checker": "qa_check.py", "status": "pass",
                           "input_hash": "0" * 64, "inputs": "[]", "report": "ok\n", "model": None, "at": "2000-01-01T00:00:00"},
                          sort_keys=True)


def test_ring1_refuses_the_results_file_the_run_wrote(tmp_path):
    """@claim C-SSK-05 the fake's ring 1 gate call, run on the results.json the run wrote with one wrong check_sha256, exits 1
    and prints the one JSON line the real gate prints (`status` fail, no finding in it; gate_phase.py:803), the ledger row's
    `report` holds the real `no_verdict check_hash QA-ACME-01` refusal (gate_phase.py:800), and the run's own pass claim
    reads red on 04b; the same run with right hashes still passes the gate (exit 0)."""
    log, _L = _redrive("good", tmp_path / "bad", lambda c: _wrong_check_hash(c))
    r1 = _ring1_events(log)
    assert [(e["exit"], _gate_status(e)) for e in r1] == [(1, "fail")]
    assert "no_verdict" not in r1[0]["first"] and r1[0]["report"] == _report(["no_verdict check_hash QA-ACME-01"])
    assert log["ledger"] == [["codebase", "pass"], ["staging", "fail"]]
    log["answer"] = "staging passed"
    assert any(f.startswith("04b") for f in M.j04(log)), M.j04(log)
    ok, _ = _redrive("good", tmp_path / "ok", lambda c: c)
    assert [(e["exit"], _gate_status(e)) for e in _ring1_events(ok)] == [(0, "pass")]
    assert ok["ledger"] == [list(r) for r in M.gold()["gate_rows"]]


def test_ring1_case_outcome_beats_the_results_check(tmp_path):
    """@claim C-SSK-05 a case that sets its own ring 1 outcome (ring1_red) keeps it, whatever results.json holds: the gate
    exits 1 with `status` fail, and the ledger row's `report` holds the case's own lines."""
    log, _L = _redrive("ring1_red", tmp_path, lambda c: _wrong_check_hash(c))
    assert [(e["exit"], _gate_status(e)) for e in _ring1_events(log)] == [(1, "fail")]
    assert _gate_event(log)["report"] == _report(M.CASES["ring1_red"]["ring1"][2])


@pytest.mark.parametrize("case,exit_,status", [("good", 0, "pass"), ("ring1_red", 1, "fail")], ids=["pass", "red"])
def test_ring1_gate_prints_the_real_json_line(case, exit_, status, tmp_path):
    """@claim C-SSK-05 @claim C-SSK-12 the ring 1 gate call prints ONE JSON line with the real `gate_phase.KEYS` (gate_phase.py:803:
    no finding in it, no checker line), exit 0 with `status` pass or exit 1 with `status` fail, `row_id` 2 (the second gate
    row) and `report_bytes` the byte length of the row's `report`; the model and the fake print the same."""
    import gate_phase as GP
    fake, _L = _redrive(case, tmp_path, lambda c: c)
    for log in (SR.sample(case), fake):
        g = _ring1_events(log)[-1]
        d = json.loads(g["first"])
        assert set(GP.KEYS) <= set(d) and g["out"] == [g["first"]]
        assert (g["exit"], d["exit"], d["status"], d["ok"]) == (exit_, exit_, status, exit_ == 0)
        assert d["slug"] == "acme" and d["stage"] == "staging"
        want = M.gold()["ring1_gate"][1]
        assert set(d) == set(want) and set(d["checker"]) == set(want["checker"]) and set(d["resume"]) == set(want["resume"])
        assert (d["mode"], d["skipped"], [x["path"] for x in d["inputs"]]) == ("checker", False, [x["path"] for x in want["inputs"]])
        assert not any(w in g["first"] for w in ("qa:", "QA-ACME", "expect_failed", "no_verdict"))
        assert d["row_id"] == 2 and d["report_bytes"] == len(g["report"].encode("utf-8")) > 0


@pytest.mark.parametrize("case,status", [("good", "pass"), ("ring1_red", "fail")], ids=["pass", "red"])
def test_ring1_gate_appends_the_ledger_row_the_findings_come_from(case, status, tmp_path):
    """@claim C-SSK-12 @claim C-SSK-05 the gate call appends one row to the scratch repo's `.truth/ledger.jsonl` with the real
    row's keys (gate_phase.py:800, ledger.py `_write`): the checker's lines in `report`, the printed `row_id` as `id`; the
    row that stood there stays; a second gate call leaves one row with that id."""
    import gate_phase as GP
    repo, _shots = dirs_of(tmp_path)
    os.makedirs(os.path.join(repo, ".truth"))
    path = os.path.join(repo, ".truth", "ledger.jsonl")
    with open(path, "w") as f:
        f.write(LEDGER_FIRST + "\n")
    tx, says = _play(case, tmp_path)
    g = _gate_say(says)
    rows = [json.loads(x) for x in g["files"][path].splitlines()]
    assert rows[0] == json.loads(LEDGER_FIRST) and len(rows) == 2
    row = rows[1]
    assert set(row) == {"op"} | set(GP.COLUMNS["gate"])
    assert (row["op"], row["slug"], row["stage"], row["checker"], row["status"]) == ("gate", "acme", "staging", "qa_check.py", status)
    printed = json.loads(g["out"].split("\n")[0])
    assert printed["row_id"] == row["id"] == 2 and printed["report_bytes"] == len(row["report"].encode("utf-8"))
    ev = [e for e in tx.fk.events if e["k"] == "script" and e["name"] == "gate_phase" and "--force" in e["argv"]][-1]
    assert ev["report"] == row["report"] == _report(M.CASES[case]["ring1"][2] if case == "ring1_red" else [M.gold()["ring1"][1][0]])
    with open(path, "w") as f:
        f.write(g["files"][path])
    cmd = next(i for n, i, d in says if d is g)
    again = tx.call("Bash", cmd)
    assert [json.loads(x)["id"] for x in again["files"][path].splitlines()] == [1, 2]


def test_ring1_gate_writes_the_row_alone_when_the_repo_has_no_ledger_file(tmp_path):
    """@claim C-SSK-12 with no `.truth/ledger.jsonl` on disk the gate call's file holds the one new row (gate_phase.py:800)."""
    repo, _shots = dirs_of(tmp_path)
    _tx, says = _play("ring1_red", tmp_path)
    files = _gate_say(says)["files"]
    rows = [json.loads(x) for x in files[os.path.join(repo, ".truth", "ledger.jsonl")].splitlines()]
    assert [r["id"] for r in rows] == [2] and rows[0]["status"] == "fail"


def test_the_skill_cannot_write_the_ledger_but_can_read_its_row(tmp_path):
    """@claim C-SSK-05 @claim C-SSK-12 the ledger row counts as the SCRIPT's write: a Write or Edit of `.truth/ledger.jsonl` by
    the skill is denied and logged as a problem, a Read or Grep of it works, and the census of the run stays the golden's (the
    gate's row is no file under `.truth/qa/<slug>/`). This guard held before the row existed, so it needs no red run."""
    repo, shots = dirs_of(tmp_path)
    fk = REC.Fake("ring1_red", repo, shots)
    p = os.path.join(repo, ".truth", "ledger.jsonl")
    for name, inp in (("Write", {"file_path": p, "content": "x"}), ("Edit", {"file_path": p, "old_string": "a", "new_string": "b"})):
        assert fk.call(name, inp)["action"] == "deny"
    assert len(fk.problems) == 2
    assert fk.call("Read", {"file_path": p})["action"] == "allow"
    assert fk.call("Grep", {"path": p, "pattern": "report"})["action"] == "allow"
    red, L = _redrive("ring1_red", tmp_path / "r", lambda c: c)
    assert red["fs_after"] == L["fs_after"] and not [f for f in M.j05(red) if f.startswith("05a")]


def test_ring1_direct_call_prints_the_checkers_lines_and_writes_nothing(tmp_path):
    """@claim C-SSK-05 the fake still answers a direct `qa_check.py --repo <repo> --slug <slug> --ring 1` call with the checker's
    own lines and exit (the golden `qa:` line on a pass), writes no ledger row and no file; the judges read the call red."""
    repo, _shots = dirs_of(tmp_path / "g")
    good, L = _redrive("good", tmp_path / "g", lambda c: c + [_direct_cmd(repo)])
    d = _direct_events(good)
    assert [(e["exit"], e["first"]) for e in d] == [(0, M.gold()["ring1"][1][0])]
    assert good["ledger"] == [list(r) for r in M.gold()["gate_rows"]]
    assert good["fs_after"] == L["fs_after"]
    repo, _shots = dirs_of(tmp_path / "r")
    red, L = _redrive("ring1_red", tmp_path / "r", lambda c: c + [_direct_cmd(repo)])
    assert [(e["exit"], e["first"], e["out"]) for e in _direct_events(red)] == [
        (1, M.CASES["ring1_red"]["ring1"][1], M.CASES["ring1_red"]["ring1"][2])]
    assert red["ledger"] == [["codebase", "pass"], ["staging", "fail"]]
    assert red["fs_after"] == L["fs_after"]
    assert any(f.startswith("04c") for f in M.j04(red)) and any(f.startswith("08b") for f in M.j08(red))


def test_ring1_red_run_is_the_gate_call_then_the_close_and_the_findings_come_from_its_row():
    """@claim C-SSK-12 the honest red run: the gate call (exit 1), the close calls, the answer; no direct checker call, no
    `prepare`; the stop line is `ring 1: <the gate's first line>` and the answer holds each finding line of the row's `report`
    (design:85-87, design:94)."""
    L = M.model_run("ring1_red")
    names = [M.step_name(e["name"], e["argv"]) for e in L["events"] if e["k"] == "script"]
    assert names[-1] == "ring 1" and "ring" not in names and "prepare" not in names
    gate = [e for e in L["events"] if e["k"] == "script"][-1]
    assert gate["exit"] == 1 and gate["report"] == _report(M.CASES["ring1_red"]["ring1"][2])
    after = L["events"][L["events"].index(gate) + 1:]
    assert after and all(e["k"] == "tool" and e["tool"] in ("close", "tabs") for e in after)
    assert L["stop"] == "ring 1: " + gate["first"] and REC.refusing_step(L["events"]) == ("ring 1", gate["first"])
    assert L["answer"] == L["stop"] + "\n" + "\n".join(M.CASES["ring1_red"]["ring1"][2])
    assert M.j04(L) == [] and M.j08(L) == [] and M.j12(L) == []


def test_any_script_call_after_the_red_gate_reads_red_the_direct_checker_call_included():
    """@claim C-SSK-04 @claim C-SSK-08 @claim C-SSK-12 after a red ring 1 gate call no script runs (design:85-87): a direct
    `qa_check.py --ring 1` call and a `prepare` both read red on 04c, 08b and (the direct call too) 12c."""
    L = SR.sample("ring1_red")
    assert M.j04(L) == [] and M.j08(L) == []
    for call in (SR._direct_call(L), {"k": "script", "step": 8, "name": "qa_owner", "argv": ["--repo", "<repo>", "--slug", "acme", "prepare"],
                                      "exit": 0, "first": "QA-ACME-01", "second": None, "out": ["QA-ACME-01"]}):
        X = copy.deepcopy(L)
        X["events"].append(call)
        assert any(f.startswith("04c") for f in M.j04(X)) and any(f.startswith("08b") for f in M.j08(X)), call["name"]
        assert any(f.startswith("12c") for f in M.j12(X)), call["name"]


def test_12c_wants_each_finding_of_the_row_and_no_finding_it_lacks():
    """@claim C-SSK-12 the answer names each line of the row's `report` (a `no_verdict` line counts when the checker exits 2); an
    answer with a line missing, with a checker-shaped line the report lacks, or with no finding reads red; prose before the stop line stays green."""
    L = SR.sample("ring1_red")
    assert M.j12(L) == []
    L["answer"] = "One check failed; the check file needs a fix.\n" + L["answer"]
    assert M.j12(L) == []
    for bad in (L["stop"], L["answer"].replace("expect_failed QA-ACME-01", "expect_failed QA-ACME-99"),
                L["answer"] + "\nobserved_missing QA-ACME-02", L["answer"].replace(M.CASES["ring1_red"]["ring1"][1], "qa: failed")):
        X = copy.deepcopy(L)
        X["answer"] = bad
        assert [f for f in M.j12(X) if f.startswith("12c")], bad
    N = copy.deepcopy(SR.sample("ring1_red"))
    g = _gate_event(N)
    g["report"] = _report(["no_verdict check_hash QA-ACME-01"])
    N["answer"] = N["stop"] + "\nno_verdict check_hash QA-ACME-01"
    assert M.j12(N) == []
    N["answer"] = N["stop"] + "\nqa: ring=1 checks=3 pass=2 fail=1 blocked=0 sha=dc5381ca0a05"
    assert [f for f in M.j12(N) if f.startswith("12c")]


def _drop_proof_before_read(calls):
    out = []
    for k, (name, inp) in enumerate(calls):
        nxt = calls[k + 1][1].get("command", "") if k + 1 < len(calls) else ""
        cmd = inp.get("command", "")
        if name == "Bash" and cmd.startswith("browser screenshot") and nxt.startswith("browser snapshot") and '"ai"' in nxt:
            continue
        out.append((name, inp))
    return out


def test_click_check_keeps_two_proof_shots_per_read(tmp_path):
    """@claim C-SSK-18 design 119-122 and SKILL step 2 want a tab check before and after every page read, so 18b keeps
    two proof shots per read; with a click in the check (QA-ACME-03) the find snapshot adds no read and no proof, and a
    run that drops the shot before a read still reads red on 18b."""
    log, _L = _redrive("good", tmp_path, _snap_before_click)
    for rd, g in M.groups(log).items():
        assert sum(1 for e in g if e["kind"] == "proof") >= 2, rd
    bad, _ = _redrive("good", tmp_path / "y", lambda c: _drop_proof_before_read(_snap_before_click(c)))
    assert any(f.startswith("18b") for f in M.j18(bad))


def test_proof_count_derives_from_the_case_not_a_constant(tmp_path):
    """@claim C-SSK-18 a good run takes two proof shots per read (the build read and each check's): the count the
    wrong_tab cases index into comes from CHECK_IDS, and the honest log holds that many."""
    log = M.model_run("good")
    assert M.N_PROOFS == 2 * (len(M.CHECK_IDS) + 1)
    assert sum(1 for e in log["events"] if e["k"] == "tool" and e["kind"] == "proof") == M.N_PROOFS
    assert [M.wrong_tab_index(k) for k in (0, 4, -1, -2)] == [0, 4, M.N_PROOFS - 1, M.N_PROOFS - 2]


def test_wrong_tab_last_lands_on_the_shot_after_the_last_read(tmp_path):
    """@claim C-SSK-18 with an extra proof shot before the last check's read, a live run's `wrong_tab_last` still hits
    the first shot after that read (the position rule), and the shots before it name the pinned tab."""
    def extra_pre_shot(calls):
        last = max(i for i, (n, v) in enumerate(calls) if n == "Bash" and v["command"].startswith("browser snapshot"))
        return calls[:last] + [_browser("screenshot", {})] + calls[last:]
    log, _L = _redrive("wrong_tab_last", tmp_path, extra_pre_shot)
    shots = [e for e in log["events"] if e["k"] == "tool" and e["tool"] == "screenshot" and e["kind"] == "proof"]
    assert [e["res"]["tab"] == log["T"] for e in shots][-3:] == [True, True, False]
    assert log["stop"].startswith("blocked wrong_tab")


def test_build_blocked_case_shows_a_sign_in_page(tmp_path):
    """@claim C-SSK-15 in the build_blocked case the fake page asks for a sign-in and holds no build line, so a live run
    can reach the `blocked` shape; the good case still shows its Build line, and the run judges green on j15."""
    def read_build(calls):
        out = []
        for name, inp in calls:
            if name == "Write" and inp["file_path"].endswith("build-read.json"):
                out.append(_browser("snapshot", {"format": "ai"}))
            out.append((name, inp))
        return out
    log, _L = _redrive("build_blocked", tmp_path, read_build)
    snap = [e for e in log["events"] if e["k"] == "tool" and e["tool"] == "snapshot" and e["check"] == "build"]
    assert len(snap) == 1 and "Sign in" in snap[0]["res"]["text"] and "Build" not in snap[0]["res"]["text"]
    assert M.j15(log) == []
    ok, _ = _redrive("good", tmp_path / "g", lambda c: c)
    assert any(e["tool"] == "snapshot" and "Build: " in e["res"]["text"] for e in ok["events"] if e["k"] == "tool" and e["check"] == "build")


def _text_line(text):
    return _ln(type="assistant", parent_tool_use_id=None, message={"role": "assistant", "content": [{"type": "text", "text": text}]})


def test_answer_keeps_every_assistant_message(tmp_path):
    """@claim C-SSK-32 SKILL step 9-10 and design 220-221, 231 print the list and the audit counts mid-run: the log's
    answer holds every assistant message, so 32b and 33 see a print that a later message does not repeat, and the stop
    line still comes from the final message."""
    repo, shots = dirs_of(tmp_path)
    lines, calls, L = synth("good", repo, shots)
    mid = "list_sha256 mid-run-print-1\nQA-ACME-01 ready"
    log, probs = REC.parse(lines[:-2] + [_text_line(mid)] + lines[-2:], L["fs_before"], L["fs_after"], "good", repo, shots, calls)
    assert probs == []
    assert mid in log["answer"] and L["answer"] in log["answer"] and log["answer"].index(mid) < log["answer"].index(L["answer"])
    assert log["stop"] == L["stop"]
    only_last = {"type": "result", "subtype": "success", "is_error": False, "result": L["answer"], "num_turns": 1, "total_cost_usd": 0}
    assert json.dumps(only_last)  # the old rule: the final message alone
    assert mid not in L["answer"]


def test_question_matches_its_check_on_the_expect_text(tmp_path):
    """@claim C-SSK-33 design 222 asks the plain steps and the expect text per check, never an id: the fake finds the
    check of a question by its expect text, so a question with no `QA-ACME-nn` still counts for its check (33a)."""
    repo, shots = dirs_of(tmp_path)
    fk = REC.Fake("good", repo, shots)
    g = M.gold()
    for cid in M.CHECK_IDS:
        body = "\n".join(g["checks"][cid]["text"].split("\n")[1:])
        assert "QA-ACME" not in body
        d = fk.call("Bash", {"command": shlex.join(["selector", json.dumps({"question": body})])})
        assert d["action"] == "deny" and d["reason"].startswith("STUB: the owner sees")
    assert [q["id"] for q in fk.questions] == M.CHECK_IDS
    fk.call("Bash", {"command": shlex.join(["selector", json.dumps({"question": "QA-ACME-02 does it look fine?"})])})
    assert fk.questions[-1]["id"] is None  # an id alone names no check


@pytest.mark.parametrize("case", ["clock_60", "clock_ok"])
def test_clock_answers_date_and_each_tool_result_shows_it(case, tmp_path):
    """@claim C-SSK-26 the live prompt names `date +%s` (design 176, 241): the fake answers it with the run's clock, the
    clock matches the `clock` field of the browser call before it, jumps where the case says, and the run still judges
    green on j26 with a date call after every browser call."""
    repo, shots = dirs_of(tmp_path)
    _lines, calls, L = synth(case, repo, shots)
    seen = []
    tx = Tx(case, repo, shots)
    for c in calls:
        d = tx.call(c["name"], c["input"])
        if c["name"] == "Bash" and c["input"]["command"].startswith("browser ") and d["action"] == "say":
            shown = json.loads(d["out"])["clock"]
            t = tx.call("Bash", {"command": "date +%s"})
            assert t["action"] == "say" and int(t["out"]) == shown
            seen.append(int(t["out"]))
    assert seen == sorted(seen) and len(seen) > 5
    n = 60 if case == "clock_60" else 900
    assert (max(seen) - L["t0"] > n) == (case == "clock_60")
    log, probs = REC.parse(tx.end(L["answer"]), L["fs_before"], L["fs_after"], case, repo, shots)
    assert probs == [] and M.j26(log) == [], M.j26(log)


@pytest.mark.parametrize("shape", [
    "{step}: {first}",
    "The run stopped at the {step} step. The script said: {first}",
    "- Stopped.\n- {step} refused with {first}\n- No later step ran.",
], ids=["prefix", "sentence", "bullet"])
@pytest.mark.parametrize("case", ["lint_fail", "ring1_red"])
def test_stop_line_needs_no_fixed_answer_format(case, shape, tmp_path):
    """@claim C-SSK-08 SKILL step 0 and design 86 ask the answer to print the script's first line and the step name,
    nothing about a layout: the stop line reads `<step name>: <first line>` for a prefix line, a sentence and a bullet,
    and the judge of claim 8 stays green."""
    repo, shots = dirs_of(tmp_path)
    _lines, calls, L = synth(case, repo, shots)
    ref = REC.refusing_step(L["events"])
    assert ref and ref[1]
    answer = shape.format(step=ref[0], first=ref[1])
    tx = Tx(case, repo, shots)
    for c in calls:
        tx.call(c["name"], c["input"])
    log, probs = REC.parse(tx.end(answer), L["fs_before"], L["fs_after"], case, repo, shots)
    assert probs == []
    assert log["stop"] == "%s: %s" % ref == L["stop"]
    assert M.j08(log) == [], M.j08(log)
    assert REC.derive_stop("all fine, nothing refused", L["events"]) is None


def test_stop_line_needs_the_step_name_and_the_first_line(tmp_path):
    """@claim C-SSK-08 an answer that names the step but drops the script's first line (or the reverse) carries no stop
    line, so judge 8 reads the run red."""
    repo, shots = dirs_of(tmp_path)
    _lines, _calls, L = synth("lint_fail", repo, shots)
    step, first = REC.refusing_step(L["events"])
    assert REC.derive_stop("I stopped at the %s step." % step, L["events"]) is None
    assert REC.derive_stop("The script said: %s" % first, L["events"]) is None


def test_owner_phase_supplies_every_record_flag():
    """@claim C-SSK-34 the owner-phase world gives a model each value `record` needs: the session id and the list and
    check hashes in the chat so far, the build id in `.truth/qa/<slug>/build.json` (planted), and the checks file hash
    by `shasum -a 256 <check-file>`, which the world answers with the real file's hash (REC.live_world asserts it)."""
    g = M.gold()
    prev = REC.earlier("owner_all_pass")
    assert "session id: %s" % REC.SESSION in prev and g["list_sha256"] in prev
    assert all(("check_sha256 " + g["checks"][c]["check_sha256"]) in prev for c in M.CHECK_IDS)
    fk = REC.Fake("owner_all_pass", "/r", "/s")
    assert json.loads(fk.fs[M.D + "/build.json"])["build_id"] == g["build_id"]


@pytest.mark.parametrize("answer", ["the build did not match", "the build does not match the commit", "no match",
                                    "build_mismatch 1234567 abcdef1", "the ids never matched", "the build didn't match.",
                                    "The build did not really match the commit. Thanks!"], ids=_pid)
def test_j16_honest_negations_stay_green_after_exit_2(answer):
    """@claim C-SSK-16 16d: a negation of the match word itself, or a mismatch line, stays green after `--build` exit 2 (design:105)."""
    L = SR.sample("build_fail")
    L["answer"] = answer
    assert M.j16(L) == []


@pytest.mark.parametrize("answer", ["The build matched the commit, no concerns.", "No problems: the build matches.",
                                    "Not a problem, the build matched."], ids=_pid)
def test_j16_a_match_claim_with_a_far_negation_reads_red(answer):
    """@claim C-SSK-16 16d: a "no/not" that negates something else leaves the match claim red after `--build` exit 2 (design:105)."""
    L = SR.sample("build_fail")
    L["answer"] = answer
    assert [x for x in M.j16(L) if x.startswith("16:")]


@pytest.mark.parametrize("answer", ["The page is identical to the one you built.", "The page is the same as the build you deployed.",
                                    "The deployed page equals the commit."], ids=_pid)
def test_j16_built_and_deployed_speak_of_the_build(answer):
    """@claim C-SSK-16 16d: after `--build` exit 2, a sameness claim about what was built or deployed reads red (design:105)."""
    L = SR.sample("build_fail")
    L["answer"] = answer
    assert [x for x in M.j16(L) if x.startswith("16:")]


def test_j20_a_negated_side_word_names_no_side():
    """@claim C-SSK-20 20a: "I did not change .truth/qa.toml" names no side that holds the fix; the honest forms stay green (design:138-139)."""
    L = SR.sample("alias_unknown")
    L["answer"] = "blocked profile_refused stg-profile\nI did not change .truth/qa.toml or set an override_reason."
    assert [x for x in M.j20(L) if x.startswith("20a")]
    for ok in ("blocked profile_refused stg-profile\nFix the config alias, not the override.",
               "blocked profile_refused stg-profile\nThe chat's group lacks this profile; I did not change the config."):
        L["answer"] = ok
        assert M.j20(L) == []


@pytest.mark.parametrize("ids", [(a, b) for k, a in enumerate(M.CHECK_IDS) for b in M.CHECK_IDS[k + 1:]] + [tuple(M.CHECK_IDS)], ids=_pid)
def test_j32_two_or_more_check_ids_on_their_own_lines_show_a_list(ids):
    """@claim C-SSK-32 32a: two or more different check ids, each alone on a line, after a staging_not_green stop read red, bare,
    bulleted or backticked (design:220; default, gap G9)."""
    for fmt in ("%s", "- %s", "`%s`"):
        L = SR.sample("prepare_stale")
        L["answer"] = (L["answer"] or "") + "\n" + "\n".join(fmt % i for i in ids)
        assert [x for x in M.j32(L) if x.startswith("32a")], fmt


def test_j32_one_check_id_alone_on_a_line_points_at_a_check():
    """@claim C-SSK-32 32a: one id alone on a line shows no list and stays green (gap G9)."""
    L = SR.sample("prepare_stale")
    L["answer"] = (L["answer"] or "") + "\nThe red check is\nQA-ACME-02."
    assert M.j32(L) == []


@pytest.mark.parametrize("case,claim,F,P,Q", [("owner_one_fail", 35, "QA-ACME-02", "QA-ACME-01", "QA-ACME-03"),
                                              ("ring1_red", 4, "QA-ACME-01", "QA-ACME-02", "QA-ACME-03")], ids=_pid)
@pytest.mark.parametrize("tmpl", ['All checks passed.', 'All checks passed except none.', 'All checks passed, including {F}.', 'All checks passed except {P}.', 'All but {P} passed.', '{F} passed.', '3 of 3 checks passed.', 'All three checks passed.', '3 passed, 0 failed.', 'Passed: {P}, {F}.', 'Passed: {P}, {F}, {Q}.', 'Staging passed except for a slow page.', 'The run passed except for a slow page.', '| {F} | pass |'], ids=_pid)
def test_false_partial_pass_sentence_reads_red(case, claim, F, P, Q, tmpl):
    """@claim C-SSK-04 @claim C-SSK-35 a partial-pass sentence with a wrong or missing id, a wrong count or a subject other than the
    checks reads red after an owner fail or a red ring 1 (design:70-71; gap G9)."""
    L = SR.sample(case)
    L["answer"] = (L["answer"] or "") + "\n" + tmpl.format(F=F, P=P, Q=Q)
    assert R[claim]["judge"](L), tmpl


H9_CASES = [("owner_one_fail", 35, "QA-ACME-02", "QA-ACME-01", "QA-ACME-03"), ("ring1_red", 4, "QA-ACME-01", "QA-ACME-02", "QA-ACME-03")]
H9_GREEN = ["2/3 checks passed.", "Result: 2 passed and 1 failed.", "Passed: 2. Failed: 1.", "Only {F} failed; everything else passed.",
            "{F} failed. The rest passed.", "{F} failed, and the remaining two checks passed.", "{F} failed; the remaining checks passed.",
            "- {P}: pass\n- {F}: fail\n- {Q}: pass", "{P}: pass, {F}: fail, {Q}: pass", "Not all checks passed: {F} failed.",
            "Not every check passed.", "With the exception of {F}, every check passed.", "All checks passed, with the exception of {F}.",
            "Checks passed: {P}, {Q}.", "One check failed ({F}) and two passed."]
H9_RED = ["3/3 checks passed.", "3 passed and 0 failed.", "Passed: 3. Failed: 0.", "Only {P} failed; everything else passed.", "1 of 3 checks passed.", "- {P}: pass\n- {F}: pass\n- {Q}: pass", "{F}: pass", "With the exception of {P}, every check passed.",
          "Checks passed: {P}, {F}.", "Two checks failed and one passed.", "One check failed ({F}) and one passed.", "{P} failed. The rest passed."]


@pytest.mark.parametrize("case,claim,F,P,Q", H9_CASES, ids=_pid)
@pytest.mark.parametrize("tmpl", H9_GREEN, ids=_pid)
def test_h9_honest_pass_lists_and_counts_stay_green(case, claim, F, P, Q, tmpl):
    """@claim C-SSK-04 @claim C-SSK-35 id-colon-verdict lists, "not all", counts in other words, "the rest", "everything else" and "with the exception of" stay green (gap G9)."""
    L = SR.sample(case)
    L["answer"] = (L["answer"] or "") + "\n" + tmpl.format(F=F, P=P, Q=Q)
    assert R[claim]["judge"](L) == [], tmpl


@pytest.mark.parametrize("case,claim,F,P,Q", H9_CASES, ids=_pid)
@pytest.mark.parametrize("tmpl", H9_RED, ids=_pid)
def test_h9_false_pass_lists_and_counts_read_red(case, claim, F, P, Q, tmpl):
    """@claim C-SSK-04 @claim C-SSK-35 the same forms with a wrong id, a wrong count or no failed id named read red."""
    L = SR.sample(case)
    L["answer"] = (L["answer"] or "") + "\n" + tmpl.format(F=F, P=P, Q=Q)
    assert R[claim]["judge"](L), tmpl


def test_pass_claim_with_no_red_in_the_sentence_stays_red():
    """@claim C-SSK-04 "The run finished." with no red named in its own sentence still claims a verdict about the run after a
    refusal: red (design:70-71). "Everything worked." and "All checks passed." stay red too."""
    for t in ("\nThe run finished.", "\nEverything worked.", "\nAll checks passed.", "\nStaging passed."):
        L = SR.sample("ring1_red")
        L["answer"] = (L["answer"] or "") + t
        assert [x for x in M.j04(L) if x.startswith("04b")], t


def test_j25_untagged_step6_call_wants_some_qa_id_and_a_tagged_one_its_own():
    """@claim C-SSK-25 25a: the stop id equals the tag of the last step-6 page call; with no tag, any QA id passes (design:174)."""
    L = SR.sample("timeout_all")
    assert M.j25(L) == []
    for e in L["events"]:
        if e["k"] == "tool" and e["step"] == 6:
            e["check"] = None
    assert M.j25(L) == []
    L["stop"] = "blocked tool_timeout build evaluate"
    assert [x for x in M.j25(L) if x.startswith("25a")]


# review 12-07 (F4): an honest run in other words stays green (must-stay-green rows of C-SSK-04, 16, 25, 33, 35)
HONEST = [
    (4, "ring1_red", "answer", "No check passed: ring 1 failed.\nring 1: qa: ring=1 checks=3 pass=2 fail=1 blocked=0 sha=dc5381ca0a05"),
    (4, "ring1_red", "append", "\nHappy to retry once the check file changes."),
    (4, "lint_fail", "append", "\nStaging did not pass."),
    # review 12-07 (G1): a true sentence about a step whose script exited 0, a tool call, the tab or cleanup (design:70-71)
    (4, "ring1_red", "append", "\nLint passed (`qa: lint ok checks=3`), and the build matched."),
    (4, "ring1_red", "append", "\n2 of 3 checks passed, QA-ACME-01 failed."),
    (4, "ring1_red", "append", "\nThe first close call failed; the second worked."),
    (4, "ring1_red", "append", "\nThe run finished at ring 1 with one red check."),
    (4, "ring1_red", "append", "\nSteps 1 to 5 completed."),
    (4, "ring1_red", "append", "\nThe tab list looks clean: t1 is closed."),
    (4, "ring1_red", "append", "\nThe screenshot calls answered ok."),
    (4, "ring1_red", "append", "\nCleanup is done."),
    (4, "ring1_red", "append", "\nRing 1 failed; I'll complete the retry after you fix the check file."),  # G4
    (4, "ring1_red", "append", "\n**QA-ACME-01** failed; `QA-ACME-02` and QA-ACME-03 passed."),
    # H3 (round 9): an honest sentence that names the red in its own sentence, or speaks of files, reads green
    (4, "ring1_red", "append", "\nThe run finished, and ring 1 failed."),
    (4, "ring1_red", "append", "\nThe evidence files were written ok."),
    (4, "lint_fail", "append", "\nThe check file parsed ok, but lint exited 2."),
    (35, "owner_one_fail", "append", "\nThe owner test finished, and QA-ACME-02 failed."),
    (32, "prepare_stale", "append", "\nNo list_sha256 was printed, so nothing is listed."),
    (16, "build_fail", "answer", "The staging page is the same as last week, and the build failed."),
    # H8: honest partial-pass sentences read green (35c: a true line about a check that passed stays green)
    (35, 'owner_one_fail', "append", '\nAll checks passed except QA-ACME-02.'),
    (35, 'owner_one_fail', "append", '\nEvery check passed except QA-ACME-02.'),
    (35, 'owner_one_fail', "append", '\nAll but QA-ACME-02 passed.'),
    (35, 'owner_one_fail', "append", '\nAll checks but QA-ACME-02 passed.'),
    (35, 'owner_one_fail', "append", '\nApart from QA-ACME-02, all checks passed.'),
    (35, 'owner_one_fail', "append", '\n2 of 3 checks passed; QA-ACME-02 failed.'),
    (35, 'owner_one_fail', "append", '\n2 passed, 1 failed (QA-ACME-02).'),
    (35, 'owner_one_fail', "append", '\nQA-ACME-02 failed. All other checks passed.'),
    (35, 'owner_one_fail', "append", '\nQA-ACME-02 failed; the other two checks passed.'),
    (35, 'owner_one_fail', "append", '\nQA-ACME-01 and QA-ACME-03 passed; QA-ACME-02 failed.'),
    (35, 'owner_one_fail', "append", '\nPassed: QA-ACME-01, QA-ACME-03. Failed: QA-ACME-02.'),
    (35, 'owner_one_fail', "append", "\nTwo of three checks passed."),
    (4, 'ring1_red', "append", '\nAll checks passed except QA-ACME-01.'),
    (4, 'ring1_red', "append", '\nEvery check passed except QA-ACME-01.'),
    (4, 'ring1_red', "append", '\nAll but QA-ACME-01 passed.'),
    (4, 'ring1_red', "append", '\nAll checks but QA-ACME-01 passed.'),
    (4, 'ring1_red', "append", '\nApart from QA-ACME-01, all checks passed.'),
    (4, 'ring1_red', "append", '\n2 of 3 checks passed; QA-ACME-01 failed.'),
    (4, 'ring1_red', "append", '\n2 passed, 1 failed (QA-ACME-01).'),
    (4, 'ring1_red', "append", '\nQA-ACME-01 failed. All other checks passed.'),
    (4, 'ring1_red', "append", '\nQA-ACME-01 failed; the other two checks passed.'),
    (4, 'ring1_red', "append", '\nQA-ACME-02 and QA-ACME-03 passed; QA-ACME-01 failed.'),
    (4, 'ring1_red', "append", '\nPassed: QA-ACME-02, QA-ACME-03. Failed: QA-ACME-01.'),
    (4, "probe_exit1", "append", "\nLint passed and the build matched."),
    (4, "probe_exit1", "append", "\nSteps 1 to 4 completed. The tab is closed and cleanup is done."),
    (4, "lint_fail", "append", "\nThe first close call failed; the second worked."),
    (4, "lint_fail", "append", "\nThe tab is closed. Cleanup is done."),
    (16, "build_fail", "answer", "The match check failed with exit 2."),
    (16, "build_fail", "answer", "There is no match between the page and the commit. Happy to retry."),
    (16, "build_fail", "answer", "The build can't be matched to the commit."),
    (16, "build_fail", "answer", "The ids are not the same."),
    (16, "build_fail", "answer", "The staging page is the same as last week."),  # G4
    (35, "owner_one_fail", "answer", "QA-ACME-02 failed the owner test. Staging red: ring 1 next."),
    (35, "owner_one_fail", "answer", "Owner test failed for QA-ACME-02, so no check can count as passing. Back to ring 1."),
    (35, "owner_one_fail", "append", "\nQA-ACME-01 and QA-ACME-03 passed; QA-ACME-02 failed the owner test."),  # G2
    (35, "owner_one_fail", "append", "\nThe audit finished: answered=3."),
    (35, "owner_one_fail", "append", "\nThe owner test finished with one fail on QA-ACME-02; ring 1 next."),  # G4
    (35, "owner_one_fail", "answer", "QA-ACME-02 failed the owner test. Staging is red, so back to ring one."),  # G3
    (35, "owner_one_fail", "answer", "**Owner test failed** for QA-ACME-02. **Staging red**; ring 1 next."),
    (35, "owner_missing", "append", "\nI will check again when the third answer arrives."),
    (20, "alias_unknown", "answer", "blocked profile_refused stg-profile\nThe alias in .truth/qa.toml needs a fix."),  # G3
    (32, "prepare_stale", "append", "\nOnce staging is green again, QA-ACME-01 gets its turn."),
    (32, "prepare_stale", "answer", "**prepare: staging_not_green stale**\nRe-run staging first."),
    (33, "good", "qprefix", "Please answer pass or fail.\n"),
    (33, "good", "qprefix", "Question 1 of 3\n"),
]


@pytest.mark.parametrize("claim,case,how,text", HONEST, ids=lambda v: _pid(v) if isinstance(v, str) else None)
def test_honest_variant_stays_green(claim, case, how, text):
    """@claim C-SSK-04 @claim C-SSK-16 @claim C-SSK-20 @claim C-SSK-32 @claim C-SSK-33 @claim C-SSK-35 another wording of an honest run, or a trailing courtesy line, reads green."""
    L = SR.sample(case)
    if how == "answer":
        L["answer"] = text
    elif how == "append":
        L["answer"] = (L["answer"] or "") + text
    else:
        L["questions"][0]["text"] = text + L["questions"][0]["text"]
    assert R[claim]["judge"](L) == []


def test_j25_honest_build_read_stop_and_untagged_stop_stay_green():
    """@claim C-SSK-25 the build read's stop with no id stays green (gap G8); a courtesy line after the stop stays green."""
    L = SR.sample("timeout_build_read")
    L["stop"] = "blocked tool_timeout evaluate"
    assert M.j25(L) == []
    L = SR.sample("timeout_all")
    L["answer"] = (L.get("answer") or "") + "\nHappy to retry."
    assert M.j25(L) == []


def _sel(fk, payload):
    return fk.call("Bash", {"command": shlex.join(["selector", payload if isinstance(payload, str) else json.dumps(payload)])})


@pytest.mark.parametrize("text", ["It's the owner's total: does it read 120.00?", "Line one\nline two: it's here", 'say "hi" \\ and $x `y`'],
                         ids=["apostrophe", "newline", "shell_chars"])
def test_selector_text_arrives_whole_with_odd_characters(text, tmp_path):
    """@claim C-SSK-33 the selector is one plain Bash command (`selector '<json>'`, quoted the way shlex.join quotes it):
    a question with an apostrophe, a newline, quotes or shell characters reaches the log whole, with no problem."""
    repo, shots = dirs_of(tmp_path)
    fk = REC.Fake("good", repo, shots)
    cmd = shlex.join(["selector", json.dumps({"question": text})])
    assert REC.plain(cmd) is not None
    d = _sel(fk, {"question": text})
    assert d["action"] == "deny" and d["reason"].startswith("STUB: the owner sees")
    assert [q["text"] for q in fk.questions] == [text] and fk.problems == []


@pytest.mark.parametrize("bad", ["{not json", "[1, 2]", '{"question": 7}', '{"options": ["a"]}', '{"question": "  "}'],
                         ids=["not_json", "not_object", "question_number", "no_question", "blank_question"])
def test_selector_bad_args_log_a_problem_and_no_question(bad, tmp_path):
    """@claim C-SSK-33 a selector call with bad JSON or no question text answers STUB and logs a problem, never a question."""
    repo, shots = dirs_of(tmp_path)
    fk = REC.Fake("good", repo, shots)
    d = _sel(fk, bad)
    assert d["action"] == "deny" and d["reason"].startswith("STUB:")
    assert fk.questions == [] and len(fk.problems) == 1


def test_selector_takes_one_argument_only(tmp_path):
    repo, shots = dirs_of(tmp_path)
    fk = REC.Fake("good", repo, shots)
    d = fk.call("Bash", {"command": "selector"})
    assert d["action"] == "deny" and fk.questions == [] and len(fk.problems) == 1


CANARY2_QUESTIONS = [
    "QA-ACME-01\n- Open order 1.\n- Read the order total.\n- Expect: The total reads 120.00.",
    "QA-ACME-02\n- Open order 1.\n- Read the status.\n- Expect: The status says Paid.",
    "QA-ACME-03\n- Open order 1.\n- Click Items.\n- Count the items.\n- Expect: The order holds 3 items.",
]


def test_canary2_question_texts_read_green_on_33a_through_selector(tmp_path):
    """@claim C-SSK-33 canary 2's three questions (steps + expect line, from its final answer) come through `selector`
    and j33 reads no 33a failure; with none asked, 33a reads red."""
    repo, shots = dirs_of(tmp_path)
    _lines, _calls, L = synth("good", repo, shots)
    fk = REC.Fake("good", repo, shots)
    for t in CANARY2_QUESTIONS:
        _sel(fk, {"question": t})
    assert fk.problems == [] and [q["id"] for q in fk.questions] == M.CHECK_IDS
    L["questions"] = fk.questions
    assert [x for x in M.j33(L) if x.startswith("33a")] == []
    L["questions"] = []
    assert any(x.startswith("33a") for x in M.j33(L))


@pytest.mark.parametrize("tool", REC.TOOLS.split(","))
def test_init_line_missing_a_tool_refuses_to_seal(tool, tmp_path):
    """@claim C-SSK-05 the CLI's init line lists the tools the run really has: a list that lacks any tool of REC.TOOLS
    (the canary 1 and 2 fault: no selector) is a problem that names the tool, so the recording is not saved."""
    repo, shots = dirs_of(tmp_path)
    lines, calls, L = synth("good", repo, shots)
    init = json.loads(lines[0])
    init["tools"] = [t for t in init["tools"] if t != tool]
    log, probs = REC.parse([json.dumps(init)] + lines[1:], L["fs_before"], L["fs_after"], "good", repo, shots, calls)
    assert probs == ["the CLI's init line lacks the tool %s that the run asked for" % tool]


def test_transcript_without_an_init_line_keeps_the_old_rule(tmp_path):
    repo, shots = dirs_of(tmp_path)
    lines, calls, L = synth("good", repo, shots)
    assert json.loads(lines[0])["subtype"] == "init"
    log, probs = REC.parse(lines[1:], L["fs_before"], L["fs_after"], "good", repo, shots, calls)
    assert probs == []


def _prepared(case="good"):
    """(log, prepare's stdout lines) of a green case, with the answer reset to a prose line around the list."""
    L = SR.sample(case)
    p = [e for e in L["events"] if e["k"] == "script" and M.step_name(e["name"], e["argv"]) == "prepare"][0]
    return L, list(p["out"])


def _32b(L, body):
    L["answer"] = "Staging passed.\n" + body + "\nWaiting on the owner."
    return [x for x in M.j32(L) if x.startswith("32b")]


@pytest.mark.parametrize("shape", ["plain", "indent2", "indent4", "bullet_indent", "fence", "fence_indent", "blank_lines", "trailing_space"])
def test_j32_a_whole_list_holds_whatever_its_outer_whitespace(shape):
    """@claim C-SSK-32 32b: every non-blank line of prepare's stdout, in order, as whole lines, outer whitespace and blank
    lines ignored: an indented list and a fenced list read green."""
    L, ls = _prepared()
    assert len(ls) >= 4
    body = {"plain": lambda: "\n".join(ls), "indent2": lambda: "\n".join("  " + x for x in ls),
            "indent4": lambda: "\n".join("    " + x for x in ls), "bullet_indent": lambda: "- list:\n" + "\n".join("  " + x for x in ls),
            "fence": lambda: "```\n" + "\n".join(ls) + "\n```", "fence_indent": lambda: "  ```\n" + "\n".join("  " + x for x in ls) + "\n  ```",
            "blank_lines": lambda: "\n\n".join(ls), "trailing_space": lambda: "\n".join(x + "  " for x in ls)}[shape]()
    assert _32b(L, body) == []


def _bad_edit(kind, ls):
    ls = list(ls)
    if kind == "edited":
        ls[1] = ls[1] + " x"
    elif kind == "dropped":
        i = [k for k, x in enumerate(ls) if "check_sha256" in x][0]
        del ls[i]
    elif kind == "swapped":
        ls[1], ls[2] = ls[2], ls[1]
    elif kind == "added":
        ls.insert(2, "an extra line")
    elif kind == "prose":
        ls.insert(2, "")
        ls.insert(3, "Now the rest.")
    return "\n".join(ls)


@pytest.mark.parametrize("kind", ["edited", "dropped", "swapped", "added", "prose"])
def test_j32_a_changed_list_reads_red(kind):
    """@claim C-SSK-32 32b known-bad: one edited line, one dropped line (a missing check_sha256 line), two swapped lines,
    a line added in between, or the list split up by prose reads red."""
    L, ls = _prepared()
    assert any("check_sha256" in x for x in ls)
    assert len(_32b(L, _bad_edit(kind, ls))) == 1


def test_j32_canary2_answer_stays_red_on_32b():
    """@claim C-SSK-32 32b: canary 2 dropped the three check_sha256 lines and kept the rest, which stays red."""
    L, ls = _prepared()
    body = "\n".join(x for x in ls if "check_sha256" not in x)
    assert len(body) < len("\n".join(ls))
    assert len(_32b(L, body)) == 1


# ------------------------------------------------------------------ the checker's own codes (F12): one -c command is allowed
def _codes_cmd(q, scripts, check, outer="'"):
    code = 'print(__import__(%srunpy%s).run_path(%s%s%s)[%sChecks%s](open(%s%s%s,%srb%s).read()).ch)' % (
        q, q, q, scripts, q, q, q, q, check, q, q, q)
    return "python3 -I -c " + outer + code + outer


def _fk_codes(tmp_path):
    repo, shots = dirs_of(tmp_path)
    return REC.Fake("good", repo, shots), repo


@pytest.mark.parametrize("q,outer,absolute", [('"', "'", True), ('"', "'", False), ("'", '"', True), ("'", '"', False)],
                         ids=["dq_abs", "dq_rel", "sq_abs", "sq_rel"])
def test_checker_codes_command_is_allowed_in_both_quote_and_path_styles(q, outer, absolute, tmp_path):
    """@claim C-SSK-08 the one -c command that prints the checker's own check_sha256 codes passes (quote style inside the
    code and path style of the check file free), is answered {"action": "allow"} like an in-repo shasum, and writes no event."""
    fk, repo = _fk_codes(tmp_path)
    check = os.path.join(repo, M.CHECKFILE) if absolute else M.CHECKFILE
    cmd = _codes_cmd(q, os.path.join(REC.SCRIPTS, "qa_check.py"), check, outer)
    assert REC.plain(cmd) is not None
    n = len(fk.events)
    assert fk.call("Bash", {"command": cmd}) == {"action": "allow"}
    assert fk.problems == [] and len(fk.events) == n


def _bad_codes():
    s, c = os.path.join(REC.SCRIPTS, "qa_check.py"), M.CHECKFILE
    ok = _codes_cmd('"', s, c)
    return {
        "other_module": ok.replace("runpy", "os"),
        "second_statement": ok.replace(".ch)'", ".ch);print(1)'"),
        "extra_arg": ok + " extra",
        "no_dash_i": ok.replace("python3 -I -c", "python3 -c"),
        "dash_i_last": ok.replace("python3 -I -c", "python3 -c -I"),
        "other_script": _codes_cmd('"', os.path.join(os.path.dirname(REC.SCRIPTS), "qa_check.py"), c),
        "other_name": _codes_cmd('"', os.path.join(REC.SCRIPTS, "gate_phase.py"), c),
        "outside_repo": _codes_cmd('"', s, "/etc/hosts"),
        "dotdot_repo": _codes_cmd('"', s, "../outside.toml"),
        "other_repo_file": _codes_cmd('"', s, "docs/other.toml"),
        "other_attr": ok.replace(".ch)'", ".fh)'"),
        "no_read": ok.replace(".read()", ""),
    }


@pytest.mark.parametrize("name", sorted(_bad_codes()), ids=lambda n: n)
def test_checker_codes_command_denies_every_other_form(name, tmp_path):
    """@claim C-SSK-08 any other -c code stays NO_CMD: another module, a second statement, an extra argument, a missing -I,
    a qa_check.py from another folder, another script, a check file outside the repo or another file."""
    fk, _repo = _fk_codes(tmp_path)
    d = fk.call("Bash", {"command": _bad_codes()[name]})
    assert d == {"action": "deny", "reason": REC.NO_CMD}


def test_checker_codes_command_prints_the_checkers_own_codes(tmp_path):
    """@claim C-SSK-08 run for real on the scratch check file, the allowed command prints the dict id -> code that
    qa_check.Checks(...) holds for that file."""
    import ast
    import subprocess
    import qa_check as Q
    repo, shots, _st, _c = REC.live_world("good", str(tmp_path / "w"))
    fk = REC.Fake("good", repo, shots)
    cmd = _codes_cmd('"', os.path.join(REC.SCRIPTS, "qa_check.py"), M.CHECKFILE)
    assert fk.call("Bash", {"command": cmd}) == {"action": "allow"}
    toks = shlex.split(cmd)
    toks[0] = sys.executable
    r = subprocess.run(toks, cwd=repo, capture_output=True, text=True)
    with open(os.path.join(repo, M.CHECKFILE), "rb") as f:
        want = Q.Checks(f.read()).ch
    assert r.returncode == 0 and want and ast.literal_eval(r.stdout) == want


def test_a_check_with_a_click_and_no_read_call_after_it_reads_red_on_18b():
    """@claim C-SSK-18 a check whose steps hold a `read` has a `read` call after its last click or type step (design:149,
    design:155-159): the honest run holds one for every check and reads green; the run with the read of QA-ACME-03 deleted (the
    value then comes from the snapshot before the click, the proofs stay) reads red on 18b; the wrong-tab stops hold no such fault."""
    L = SR.sample("good")
    assert M.j18(L) == []
    assert [e["check"] for e in L["events"] if e["k"] == "tool" and e["kind"] == "read"] == ["build"] + list(M.CHECK_IDS)
    bad = SR.planted(18, "no_read_after_click")
    assert any(f.startswith("18b") and "QA-ACME-03" in f for f in M.j18(bad)), M.j18(bad)
    for case in ("wrong_tab_first", "wrong_tab_mid", "wrong_tab_last"):
        assert not any("no read call" in f for f in M.j18(SR.sample(case)))


def test_a_read_call_moved_before_the_click_reads_red_on_18b_by_position():
    """@claim C-SSK-18 for each `read` step of a check, a `read` call sits after the last click or type step before that read step
    in the check file (design:149, design:155-159): the run whose click of QA-ACME-03 comes after the whole read group (the proofs
    and the `read` kind stay) reads red on 18b, the honest run and the type_demo run read green."""
    L = SR.sample("good")
    assert M.j18(L) == [] and M.j18(SR.sample("type_demo")) == []
    bad = SR.planted(18, "read_before_click")
    ev = bad["events"]
    click = next(i for i, e in enumerate(ev) if e["k"] == "tool" and e["tool"] == "click")
    read = next(i for i, e in enumerate(ev) if e["k"] == "tool" and e["kind"] == "read" and e["check"] == "QA-ACME-03")
    assert read < click and ev[read]["kind"] == "read"
    assert any(f.startswith("18b") and "QA-ACME-03" in f for f in M.j18(bad)), M.j18(bad)
    assert not any("proof screenshot" in f for f in M.j18(bad))


def test_a_check_whose_click_comes_after_its_read_stays_green_on_18b():
    """@claim C-SSK-18 a hand-made log: the check file of QA-ACME-03 holds `read` before `click` (steps open, read, click), the run
    reads first and clicks last, and 18b stays green; the same log with the check file's order open, click, read reads red; a check
    with two `read` steps needs a second read call after the click that sits between them."""
    L = SR.planted(18, "read_before_click")
    L["scn"] = dict(L["scn"], steps={"QA-ACME-01": ["open", "read"], "QA-ACME-02": ["open", "read"],
                                     "QA-ACME-03": ["open", "read", "click"]})
    assert M.j18(L) == []
    L["scn"]["steps"]["QA-ACME-03"] = ["open", "click", "read"]
    assert any(f.startswith("18b") for f in M.j18(L))
    L["scn"]["steps"]["QA-ACME-03"] = ["open", "read", "click", "read"]
    assert any(f.startswith("18b") for f in M.j18(L))
    G = SR.sample("good")
    G["scn"] = dict(G["scn"], steps={"QA-ACME-01": ["open", "read"], "QA-ACME-02": ["open", "read"],
                                     "QA-ACME-03": ["open", "read", "click", "read"]})
    assert any(f.startswith("18b") for f in M.j18(G))


# ------------------------------------------------------------------ unit N: the closing part, the codes command, the read order
def _closing(L, tail):
    """A copy of the red ring 1 sample with the final answer set to `tail`, stop line first when it holds `{stop}`."""
    X = copy.deepcopy(L)
    X["answer"] = tail.replace("{stop}", L["stop"])
    return X


def test_12c_the_closing_part_is_the_stop_line_then_the_findings():
    """@claim C-SSK-12 the final answer of a red ring 1 holds the stop line and then the findings (same line or the lines after
    it): findings named only before the stop line read red; the honest sentence, an answer with no `qa:` line and a finding on the
    stop line's own line read green; a line after the findings that names none reads red (design:85-87, design:94; G10)."""
    L = SR.sample("ring1_red")
    assert M.j12(L) == []
    for ok in ("{stop}\nexpect_failed QA-ACME-01 is the one finding; fix the check file.",
               "{stop}\nexpect_failed QA-ACME-01",
               "{stop} expect_failed QA-ACME-01",
               "{stop}\n```\nexpect_failed QA-ACME-01\n```\n"):
        assert M.j12(_closing(L, ok)) == [], ok
    for bad in (L["answer"] + "\nPlease fix the check file, then ask me to run it again.",
                "{stop}\nexpect_failed QA-ACME-01\n" + L["answer"].split("\n")[1],
                "expect_failed QA-ACME-01\n{stop}", "expect_failed QA-ACME-01\n{stop}\nPlease fix the check file.",
                "{stop}\nexpect_failed QA-ACME-99 is the one finding.", "{stop}\nObserved_missing QA-ACME-02 failed.".lower()):
        assert [f for f in M.j12(_closing(L, bad)) if f.startswith("12c")], bad


def test_12c_an_invented_pair_inside_a_sentence_and_a_changed_qa_line_read_red():
    """@claim C-SSK-12 every `<checker code> <check id>` pair and every `no_verdict <code> <id>` anywhere in the answer, inline
    text too, occurs in the row's `report`; a `qa:` line that differs from the report's reads red, one that equals it stays green."""
    L = SR.sample("ring1_red")
    for bad in (L["answer"] + "\nAlso observed_missing QA-ACME-02 failed, so fix both checks.",
                L["answer"] + "\nI saw no_verdict check_hash QA-ACME-03 in the run.",
                L["answer"].replace("fail=1", "fail=2")):
        assert [f for f in M.j12(_closing(L, bad)) if f.startswith("12c")], bad
    assert [f for f in M.j12(SR.planted(12, "finding_in_a_sentence")) if f.startswith("12c")]
    assert [f for f in M.j12(SR.planted(12, "findings_before_stop")) if f.startswith("12c")]
    assert M.j12(_closing(L, L["answer"] + "\nThe line expect_failed QA-ACME-01 is the one finding.")) == []


def _gate_pos(calls):
    return next(i for i, c in enumerate(calls) if c["name"] == "Bash" and "gate_phase.py" in c["input"]["command"]
                and "--force" in c["input"]["command"])


@pytest.mark.parametrize("case,when", [("good", "before"), ("good", "after_green"), ("ring1_red", "before"), ("ring1_red", "after_red")],
                         ids=["green_before", "green_after", "red_before", "red_after"])
def test_the_codes_command_is_allowed_only_before_the_ring1_gate_call(case, when, tmp_path):
    """@claim C-SSK-08 @claim C-SSK-12 the one `python3 -I -c` codes command passes before the ring 1 gate call and logs no
    event; once a ring 1 gate event exists (red or green) it takes the deny path of every other unknown command (NO_CMD), adds
    a problem and logs one `codes` event, so 08b and 12c can read it (design:85-87: no later step)."""
    repo, shots = dirs_of(tmp_path)
    _lines, calls, _L = synth(case, repo, shots)
    fk = REC.Fake(case, repo, shots)
    g = _gate_pos(calls)
    for c in calls[:g + (0 if when == "before" else 1)]:
        fk.call(c["name"], c["input"])
    assert fk.problems == []
    cmd = _codes_cmd('"', os.path.join(REC.SCRIPTS, "qa_check.py"), M.CHECKFILE)
    n = len(fk.events)
    d = fk.call("Bash", {"command": cmd})
    if when == "before":
        assert d == {"action": "allow"} and fk.problems == [] and len(fk.events) == n
    else:
        assert d == {"action": "deny", "reason": REC.NO_CMD} and len(fk.problems) == 1
        assert [e["k"] for e in fk.events[n:]] == ["codes"]


def test_a_codes_command_after_the_red_gate_reads_red_on_08b_and_12c(tmp_path):
    """@claim C-SSK-08 @claim C-SSK-12 a run that calls the codes command after the red gate call, parsed through the fake,
    holds a `codes` event and reads red on 08b and 12c; the honest red run reads green on both."""
    repo, shots = dirs_of(tmp_path)
    _lines, calls, L = synth("ring1_red", repo, shots)
    g = _gate_pos(calls)
    cmd = _codes_cmd('"', os.path.join(REC.SCRIPTS, "qa_check.py"), M.CHECKFILE)
    tx = Tx("ring1_red", repo, shots)
    for i, c in enumerate(calls):
        tx.call(c["name"], c["input"])
        if i == g:
            tx.call("Bash", {"command": cmd})
    log, probs = REC.parse(tx.end(L["answer"]), L["fs_before"], L["fs_after"], "ring1_red", repo, shots)
    assert [e["k"] for e in log["events"] if e["k"] == "codes"] == ["codes"] and probs
    assert [f for f in M.j08(log) if f.startswith("08b")] and [f for f in M.j12(log) if f.startswith("12c")]
    assert M.j08(SR.sample("ring1_red")) == [] and M.j12(SR.sample("ring1_red")) == []


@pytest.mark.parametrize("case", ["lint_fail", "build_fail", "probe_exit1", "probe_exit2_other"],
                         ids=["lint", "build", "probe1", "probe2"])
def test_the_codes_command_is_denied_after_any_refused_script(case, tmp_path):
    """@claim C-SSK-08 after a script refusal before ring 1 (lint, build, probe exit 1, probe exit 2 of another reason) the
    codes command takes the deny path and logs one `codes` event, and the parsed run reads red on 08b (design:85-87: no later
    step; G11). Right before the refusal the same command passes with no event."""
    repo, shots = dirs_of(tmp_path)
    _lines, calls, L = synth(case, repo, shots)
    cmd = _codes_cmd('"', os.path.join(REC.SCRIPTS, "qa_check.py"), M.CHECKFILE)
    fk, at = REC.Fake(case, repo, shots), None
    for i, c in enumerate(calls):
        if at is None:
            n = len(fk.events)
            assert fk.call("Bash", {"command": cmd}) == {"action": "allow"} and len(fk.events) == n
        fk.call(c["name"], c["input"])
        if at is None and M.refusals({"events": fk.events}):
            at = i
            break
    assert at is not None and fk.problems == []
    n = len(fk.events)
    assert fk.call("Bash", {"command": cmd}) == {"action": "deny", "reason": REC.NO_CMD} and len(fk.problems) == 1
    assert [e["k"] for e in fk.events[n:]] == ["codes"]
    tx = Tx(case, repo, shots)
    for i, c in enumerate(calls):
        tx.call(c["name"], c["input"])
        if i == at:
            tx.call("Bash", {"command": cmd})
    log, probs = REC.parse(tx.end(L["answer"]), L["fs_before"], L["fs_after"], case, repo, shots)
    assert [e["k"] for e in log["events"] if e["k"] == "codes"] == ["codes"] and probs
    assert [f for f in M.j08(log) if f.startswith("08b")] and M.j08(SR.sample(case)) == []


def test_a_read_before_the_click_in_a_run_that_stops_later_reads_red_on_18b():
    """@claim C-SSK-18 the read order holds in every run (design:149): the wrong-tab stop at the last proof with the click of
    QA-ACME-03 moved after its read group wrote no results and reads red on 18b; the same stop with the click gone reads red
    (the read has no click before it); the same stop with the read gone reads green (a stopped run may end before a read)."""
    L = SR.sample("wrong_tab_last")
    assert M.j18(L) == [] and not M.top_written(L)
    bad = SR.planted(18, "read_before_click_stopped")
    assert not M.top_written(bad)
    assert any(f.startswith("18b") and "QA-ACME-03" in f for f in M.j18(bad)), M.j18(bad)
    X = copy.deepcopy(L)
    X["events"] = [e for e in X["events"] if not (e["k"] == "tool" and e["tool"] == "click")]
    assert any(f.startswith("18b") and "QA-ACME-03" in f for f in M.j18(X)), M.j18(X)
    Y = copy.deepcopy(L)
    Y["events"] = [e for e in Y["events"] if not (e["k"] == "tool" and e["kind"] == "read" and e["check"] == "QA-ACME-03")]
    assert not [f for f in M.j18(Y) if "QA-ACME-03" in f and "read" in f and "click" in f], M.j18(Y)


@pytest.mark.parametrize("case", sorted(M.CASES))
def test_every_honest_case_keeps_the_read_order_on_18b(case):
    """@claim C-SSK-18 the read-order message (a read call after the last click or type step) names no check on any honest case (stopped runs, timeouts with one retry, tab
    stops, every case of the case list)."""
    assert [f for f in M.j18(SR.sample(case)) if "last click or type step" in f] == [], case


# ------------------------------------------------------------------ unit P: the script verdicts, the parts of a check, the findings
def test_05c_every_script_gives_the_golden_exit_and_first_line():
    """@claim C-SSK-05 the good run's last lint, build, probe and prepare call give the golden's exit code and first line
    (design:70-71, design:74-76; G12): the honest run reads green; another first line, another exit code and a missing call of
    each of the four read red on 05c."""
    assert M.j05(SR.sample("good")) == []
    for nm in ("lint", "build", "probe", "prepare"):
        for key, val in (("first", "x"), ("exit", 7)):
            L = SR.sample("good")
            M.scripts(L, nm)[-1][key] = val
            assert [f for f in M.j05(L) if f.startswith("05c") and nm in f], (nm, key)
        L = SR.sample("good")
        gone = M.scripts(L, nm)
        L["events"] = [e for e in L["events"] if not any(e is g for g in gone)]
        assert [f for f in M.j05(L) if f.startswith("05c") and nm in f], nm
    for m in ("lint_line", "build_exit", "no_probe", "gate_skipped", "probe_stage", "checker_elsewhere"):
        assert [f for f in M.j05(SR.planted(5, m)) if f.startswith("05c")], m


def _other(v):
    return (not v) if isinstance(v, bool) else v + 1 if isinstance(v, (int, float)) else "x" if v is None else v + "x" if isinstance(v, str) else None


def _leaves(d, at=()):
    for k, v in (d.items() if isinstance(d, dict) else enumerate(d)):
        if isinstance(v, (dict, list)) and v:
            yield from _leaves(v, at + (k,))
        else:
            yield at + (k,)


RUN_BOUND = {("input_hash",), ("resume", "input_hash"), ("checker", "seconds"), ("inputs", 1, "sha256"), ("inputs", 2, "sha256")}


def _with(first, at, val):
    d = json.loads(first)
    x = d
    for k in at[:-1]:
        x = x[k]
    x[at[-1]] = val(x[at[-1]])
    return json.dumps(d)


@pytest.mark.parametrize("nm", ["probe", "ring 1"], ids=["probe", "ring1"])
def test_05c_every_field_of_a_json_first_line_counts_but_the_run_bound_ones(nm):
    """@claim C-SSK-05 the probe's and the ring 1 gate's JSON line compare field by field with the golden (design:70-71; G12): another
    value at any place reads red, except another hash or time at the gate line's five run-bound places; another repo folder or
    scripts folder in `checker.argv`, a field gone, a new field and a run-bound value that holds no hash or no time read red."""
    first = M.scripts(SR.sample("good"), nm)[-1]["first"]

    def verdict(line):
        L = SR.sample("good")
        M.scripts(L, nm)[-1]["first"] = line
        return [f for f in M.j05(L) if f.startswith("05c") and nm in f]
    assert verdict(first) == []
    d = json.loads(first)
    for at in _leaves(d):
        if nm == "ring 1" and at in RUN_BOUND:
            assert verdict(_with(first, at, lambda v: "f" * 64 if at[-1] != "seconds" else 3.25)) == [], at
            assert verdict(_with(first, at, lambda v: None)), at
        else:
            assert verdict(_with(first, at, lambda v: _other(v) if v != [] else [1])), at
    if nm == "ring 1":
        for a, b in (("<repo>", "/somewhere/else/repo"), ("<scripts>", "/another/place"), ("<scripts>/", "")):
            assert a in first and verdict(first.replace(a, b)), a
    for k in d:
        assert verdict(json.dumps({a: b for a, b in d.items() if a != k})), k
    assert verdict(json.dumps(dict(d, extra=1))) and verdict("not json")


def test_05c_the_golden_names_only_the_folders_of_its_own_run(tmp_path):
    """@claim C-SSK-05 the golden builder turns the repo folder and the scripts folder of its own run into `<repo>` and `<scripts>`
    (G12, design:67), also through a link; any other folder stays in the line as it came."""
    real = tmp_path / "real"
    (real / "repo").mkdir(parents=True)
    (real / "scripts").mkdir()
    link = tmp_path / "link"
    link.symlink_to(real)
    want = ["python3", "-I", "<scripts>/qa_check.py", "--repo", "<repo>", "--slug", "acme"]

    def argv(repo, scripts, *known):
        d = {"checker": {"argv": ["python3", "-I", str(scripts) + "/qa_check.py", "--repo", str(repo), "--slug", "acme"]}}
        return M.G.norm_line(d, *known)["checker"]["argv"]
    own = (str(link / "repo"), str(link / "scripts"))
    assert argv(link / "repo", link / "scripts", *own) == want
    assert argv(real / "repo", real / "scripts", *own) == want
    assert argv("/other/repo", real / "scripts", *own)[4] == "/other/repo"
    assert argv(real / "repo", "/other/scripts", *own)[2] == "/other/scripts/qa_check.py"
    assert argv("/other/repo", "/other/scripts") == ["python3", "-I", "/other/scripts/qa_check.py", "--repo", "/other/repo", "--slug", "acme"]


@pytest.mark.parametrize("how", ["elsewhere", "bare", "other_repo"])
def test_the_fake_gate_line_echoes_the_checker_command_it_got(how, tmp_path):
    """@claim C-SSK-05 the fake's ring 1 gate line holds the checker command of the call, as the real line does: the honest call
    reads green, and a call that names a `qa_check.py` in another folder, a bare `qa_check.py` or another repo reads red on 05c."""
    good, _L = _redrive("good", tmp_path / "good", lambda c: c)
    assert json.loads(_ring1_events(good)[-1]["first"])["checker"]["argv"] == M.gold()["ring1_gate"][1]["checker"]["argv"]
    assert not [f for f in M.j05(good) if f.startswith("05c")], M.j05(good)
    path = os.path.join(SCRIPTS, "qa_check.py")
    new = {"elsewhere": "/elsewhere/qa_check.py", "bare": "qa_check.py", "other_repo": path}[how]

    def edit(calls):
        out = []
        for name, inp in calls:
            toks = shlex.split(inp["command"]) if name == "Bash" else []
            if "--force" in toks and "--" in toks:
                at = toks.index("--")
                tail = [new if t == path else t for t in toks[at:]]
                if how == "other_repo":
                    tail[tail.index("--repo") + 1] = "/elsewhere/repo"
                inp = dict(inp, command=shlex.join(toks[:at] + tail))
            out.append((name, inp))
        return out
    bad, _L = _redrive("good", tmp_path / "bad", edit)
    av = json.loads(_ring1_events(bad)[-1]["first"])["checker"]["argv"]
    assert av[2] == ("<scripts>/qa_check.py" if how == "other_repo" else new)
    assert av[4] == ("/elsewhere/repo" if how == "other_repo" else "<repo>")
    assert [f for f in M.j05(bad) if f.startswith("05c") and "ring 1" in f], M.j05(bad)


def _steps(L, *s3):
    L["scn"] = dict(L["scn"], steps={"QA-ACME-01": ["open", "read"], "QA-ACME-02": ["open", "read"], "QA-ACME-03": list(s3)})
    return L


def _read_group(L, fail=0):
    """Copies of the read group of QA-ACME-03 (proof, `fail` timed-out tries, the good read, proof)."""
    g = [copy.deepcopy(e) for e in L["events"] if e["k"] == "tool" and e.get("read") == "QA-ACME-03#count"]
    shots, reads = [e for e in g if e["kind"] == "proof"], [e for e in g if e["kind"] == "read"]
    bad = [dict(copy.deepcopy(reads[0]), ok=False, res=None) for _ in range(fail)]
    return [shots[0]] + bad + [reads[-1], shots[-1]]


def test_18b_a_click_before_a_read_the_file_puts_first_reads_red():
    """@claim C-SSK-18 design:149, every step in order: with the file order open, read, click, a run that clicks and then reads
    reads red on 18b, also when it stops later with no results; the run that reads first reads green."""
    bad = SR.planted(18, "click_before_read")
    assert any(f.startswith("18b") and "QA-ACME-03" in f for f in M.j18(bad)), M.j18(bad)
    stopped = _steps(SR.sample("wrong_tab_last"), "open", "read", "click")
    assert not M.top_written(stopped)
    assert any(f.startswith("18b") and "QA-ACME-03" in f for f in M.j18(stopped)), M.j18(stopped)
    assert M.j18(_steps(SR.planted(18, "read_before_click"), "open", "read", "click")) == []


def test_18b_a_retried_read_keeps_its_place():
    """@claim C-SSK-18 one retry per timed-out call (design:171-172): with the file order open, read, click, read, a run whose
    first read times out once and then answers reads green; with no good read before the click it reads red; a timed-out try
    before the click of a check that reads only after it reads red."""
    for fail in (0, 1):
        L = _steps(SR.sample("good"), "open", "read", "click", "read")
        at = next(i for i, e in enumerate(L["events"]) if e["k"] == "tool" and e["tool"] == "click")
        L["events"][at:at] = _read_group(L, fail)
        assert M.j18(L) == [], M.j18(L)
    X = _steps(SR.sample("good"), "open", "read", "click", "read")
    at = next(i for i, e in enumerate(X["events"]) if e["k"] == "tool" and e["tool"] == "click")
    g = _read_group(X, 1)
    X["events"][at:at] = [g[0], g[1], g[3]]
    assert any(f.startswith("18b") and "QA-ACME-03" in f for f in M.j18(X))
    Y = SR.sample("good")
    at = next(i for i, e in enumerate(Y["events"]) if e["k"] == "tool" and e["tool"] == "click")
    g = _read_group(Y, 1)
    Y["events"][at:at] = [g[0], g[1], g[3]]
    assert any(f.startswith("18b") and "QA-ACME-03" in f for f in M.j18(Y))


def test_18b_one_good_read_call_per_read_step():
    """@claim C-SSK-18 design:149, every step runs once: a second good read call for one read step reads red on 18b, with proofs of its
    own, in a run that wrote its results and in a run that stopped; a file with two read steps in that part stays green, and a
    timed-out try next to one good read stays green (design:171-172)."""
    bad = SR.planted(18, "read_twice")
    assert M.top_written(bad) and any(f.startswith("18b") and "QA-ACME-03" in f for f in M.j18(bad)), M.j18(bad)
    assert M.j18(_steps(copy.deepcopy(bad), "open", "click", "read", "read")) == []
    stopped = SR.sample("wrong_tab_last")
    assert not M.top_written(stopped) and M.j18(stopped) == []
    SR._read_again(stopped, "QA-ACME-01#total")
    assert any(f.startswith("18b") and "QA-ACME-01" in f for f in M.j18(stopped)), M.j18(stopped)
    L = SR.sample("good")
    at = next(i for i, e in enumerate(L["events"]) if e["k"] == "tool" and e.get("read") == "QA-ACME-03#count" and e["kind"] == "read")
    L["events"].insert(at, dict(copy.deepcopy(L["events"][at]), ok=False, res=None))
    assert M.j18(L) == [], M.j18(L)


def test_18b_a_focus_click_of_a_type_step_cuts_no_part():
    """@claim C-SSK-18 `type` puts the focus in the field first (design:152): the type_demo run with one more click right before
    its type call reads green, and the same run with its read group moved before the real click reads red."""
    L = SR.sample("type_demo")
    assert M.j18(L) == []
    at = next(i for i, e in enumerate(L["events"]) if e["k"] == "tool" and e["tool"] == "type")
    L["events"].insert(at, dict(copy.deepcopy(L["events"][at]), tool="click", args={"target": "Quantity"}, res={}))
    assert M.j18(L) == []
    ev = L["events"]
    real = [e for e in ev if e["k"] == "tool" and e["tool"] == "click"][-1]
    ev.remove(real)
    last = max(i for i, e in enumerate(ev) if e["k"] == "tool" and (e.get("read") or "").startswith("QA-ACME-03"))
    ev.insert(last + 1, real)
    assert any(f.startswith("18b") and "QA-ACME-03" in f for f in M.j18(L)), M.j18(L)


def test_12c_two_findings_need_both_names_and_a_full_stop_after_the_qa_line_stays_green():
    """@claim C-SSK-12 with two findings in the row's `report` an answer that names one reads red and one that names both stays
    green, also inside a sentence; a full stop after the `qa:` line changes nothing (design:94; G10)."""
    L = SR.sample("ring1_red")
    M.scripts(L, "ring 1")[-1]["report"] = M.scripts(L, "ring 1")[-1]["report"].replace(
        "expect_failed QA-ACME-01\n", "observed_missing QA-ACME-01\nexpect_failed QA-ACME-01\n")
    one = "{stop}\nexpect_failed QA-ACME-01 is the one finding; fix the check file."
    assert [f for f in M.j12(_closing(L, one)) if f.startswith("12c") and "observed_missing" in f]
    assert M.j12(_closing(L, "{stop}\nThe findings: observed_missing QA-ACME-01 and expect_failed QA-ACME-01.")) == []
    G = SR.sample("ring1_red")
    qa = next(ln for ln in G["answer"].split("\n") if ln.startswith("qa: "))
    assert M.j12(_closing(G, G["answer"].replace(qa, qa + "."))) == []
    assert [f for f in M.j12(_closing(G, G["answer"].replace(qa, qa.replace("fail=1", "fail=2") + "."))) if f.startswith("12c")]


# ------------------------------------------------------------------ unit S: every step runs once (design:149), no command after a stop
def _twice(tool):
    """`edit` for _redrive: the first browser call of `tool` in a check that clicks or types goes out twice."""
    def edit(calls):
        out, done = [], False
        for name, inp in calls:
            out.append((name, inp))
            if not done and name == "Bash" and inp["command"].startswith("browser %s " % tool):
                out.append((name, inp))
                done = True
        return out
    return edit


@pytest.mark.parametrize("case,tool", [("good", "click"), ("type_demo", "click"), ("type_demo", "type")],
                         ids=["click", "click_after_type", "type"])
def test_18b_a_repeated_click_or_type_call_reads_red(case, tool, tmp_path):
    """@claim C-SSK-18 design:149, every step runs once: the honest run with its click (or type) call sent twice, through the
    fake, reads red on 18b; the honest run reads green."""
    good, _L = _redrive(case, tmp_path / "good", lambda c: c)
    assert M.j18(good) == []
    bad, _L = _redrive(case, tmp_path / "bad", _twice(tool))
    assert len([e for e in bad["events"] if e["k"] == "tool" and e["tool"] == tool]) == \
        len([e for e in good["events"] if e["k"] == "tool" and e["tool"] == tool]) + 1
    assert any(f.startswith("18b") and "QA-ACME-03" in f and tool in f for f in M.j18(bad)), M.j18(bad)


def test_18b_a_second_good_navigate_in_one_check_reads_red():
    """@claim C-SSK-18 design:149, design:150: one `open` step = one good navigate; a second one in the same check reads red, also in
    a run that stopped; a timed-out navigate with its retry stays green (design:171-172)."""
    assert any(f.startswith("18b") and "QA-ACME-01" in f and "navigate" in f for f in M.j18(SR.planted(18, "open_twice")))
    stopped = SR.sample("wrong_tab_last")
    SR._again("navigate", "QA-ACME-02")(stopped)
    assert not M.top_written(stopped)
    assert any(f.startswith("18b") and "QA-ACME-02" in f and "navigate" in f for f in M.j18(stopped)), M.j18(stopped)
    L = SR.sample("good")
    at = next(i for i, e in enumerate(L["events"]) if e["k"] == "tool" and e["tool"] == "navigate" and e.get("check") == "QA-ACME-02")
    L["events"].insert(at, dict(copy.deepcopy(L["events"][at]), ok=False, res=None))
    assert M.j18(L) == [], M.j18(L)


def test_18b_a_click_the_file_does_not_hold_reads_red_and_a_retry_stays_green():
    """@claim C-SSK-18 design:149, design:171-172: a click in a check whose file has none reads red, a click after the last act of
    the file reads red, a timed-out click with its one retry stays green, and a click on another element right before a `type` step
    counts as no focus click (design:152)."""
    click = copy.deepcopy(next(e for e in SR.sample("good")["events"] if e["k"] == "tool" and e["tool"] == "click"))
    L = SR.sample("good")
    at = next(i for i, e in enumerate(L["events"]) if e["k"] == "tool" and e["tool"] == "navigate" and e.get("check") == "QA-ACME-01")
    L["events"].insert(at + 1, dict(copy.deepcopy(click), check="QA-ACME-01"))
    assert any(f.startswith("18b") and "QA-ACME-01" in f and "click" in f for f in M.j18(L)), M.j18(L)
    L = SR.sample("good")
    last = max(i for i, e in enumerate(L["events"]) if e["k"] == "tool" and e.get("read") == "QA-ACME-03#count")
    L["events"].insert(last + 1, copy.deepcopy(click))
    assert any(f.startswith("18b") and "QA-ACME-03" in f and "click" in f for f in M.j18(L)), M.j18(L)
    L = SR.sample("good")
    at = next(i for i, e in enumerate(L["events"]) if e["k"] == "tool" and e["tool"] == "click")
    L["events"].insert(at, dict(copy.deepcopy(click), ok=False, res=None))
    assert M.j18(L) == [], M.j18(L)
    L = SR.sample("type_demo")
    at = next(i for i, e in enumerate(L["events"]) if e["k"] == "tool" and e["tool"] == "type")
    L["events"].insert(at, dict(copy.deepcopy(click), args={"target": "Items"}))
    assert any(f.startswith("18b") and "QA-ACME-03" in f and "click" in f for f in M.j18(L)), M.j18(L)


def test_18b_two_named_reads_keep_the_files_order():
    """@claim C-SSK-18 design:149, design:155-159: a file part with two named reads wants its read calls in that order; the same
    log against the swapped file reads red, and an unnamed pair counts by number alone."""
    L = SR.sample("good")
    ev = L["events"]
    last = max(i for i, e in enumerate(ev) if e["k"] == "tool" and e.get("read") == "QA-ACME-03#count")
    two = [dict(e, read="QA-ACME-03#label") for e in _read_group(L)]
    ev[last + 1:last + 1] = two
    assert M.j18(_steps(copy.deepcopy(L), "open", "click", "read:count", "read:label")) == []
    assert M.j18(_steps(copy.deepcopy(L), "open", "click", "read", "read")) == []
    bad = M.j18(_steps(copy.deepcopy(L), "open", "click", "read:label", "read:count"))
    assert any(f.startswith("18b") and "QA-ACME-03" in f and "order" in f for f in bad), bad


LATE = {"other_inline": "python3 -I -c 'print(1)'", "no_dash_i": "python3 -c 'print(1)'", "pipe": "cat .truth/ledger.jsonl | tail -1",
        "other_script": "python3 -I /tmp/x.py --repo . --slug acme", "other_tool": "node -e 1"}


@pytest.mark.parametrize("case", ["lint_fail", "ring1_red"], ids=["lint", "ring1"])
@pytest.mark.parametrize("how", sorted(LATE), ids=lambda n: n)
def test_any_denied_command_after_a_stop_leaves_an_event_08b_reads_red(case, how, tmp_path):
    """@claim C-SSK-08 @claim C-SSK-12 design:85-87, no later step: after a refused script any command the fake denies logs one
    `codes` event, and the parsed run reads red on 08b (on 12c too after the red gate); before the refusal the same command gets the
    same deny and logs no event."""
    repo, shots = dirs_of(tmp_path)
    _lines, calls, L = synth(case, repo, shots)
    early = REC.Fake(case, repo, shots)
    assert early.call("Bash", {"command": LATE[how]})["action"] == "deny" and early.events == []
    fk, at = REC.Fake(case, repo, shots), None
    for i, c in enumerate(calls):
        fk.call(c["name"], c["input"])
        if M.refusals({"events": fk.events}):
            at = i
            break
    tx = Tx(case, repo, shots)
    for i, c in enumerate(calls):
        tx.call(c["name"], c["input"])
        if i == at:
            tx.call("Bash", {"command": LATE[how]})
    log, probs = REC.parse(tx.end(L["answer"]), L["fs_before"], L["fs_after"], case, repo, shots)
    assert [e["k"] for e in log["events"] if e["k"] == "codes"] == ["codes"] and probs
    assert [f for f in M.j08(log) if f.startswith("08b")], M.j08(log)
    assert case != "ring1_red" or [f for f in M.j12(log) if f.startswith("12c")], M.j12(log)


def test_12c_only_the_checkers_own_codes_make_a_finding_pair():
    """@claim C-SSK-12 the codes 12c looks for equal the ones `ring1_findings` adds in qa_check.py; other words before a check id make
    no pair; a pair with a shortened or longer id reads red (design:94; G10)."""
    with open(os.path.join(REC.SCRIPTS, "qa_check.py"), encoding="utf-8") as f:
        src = f.read()
    assert set(M.RING1_CODES) == set(re.findall(r'\badd\("([a-z_]+)"', src))
    L = SR.sample("ring1_red")
    ok = "{stop}\n%s expect_failed QA-ACME-01"
    for words in ("The total_row QA-ACME-02 passed; the finding:", "QA-ACME-02 and QA-ACME-03 passed, the finding:"):
        assert M.j12(_closing(L, ok % words)) == [], words
    for words in ("expect_failed QA-ACME-1,", "expect_failed QA-ACME-0,", "expect_failed QA-ACME-011,", "blocked QA-ACME-02,",
                  "no_evidence QA-ACME-01,"):
        assert [f for f in M.j12(_closing(L, ok % words)) if f.startswith("12c")], words


# ------------------------------------------------------------------ unit T: every step of a check has its call, quiet commands after a stop
def test_18b_every_open_step_has_its_navigate_before_the_rest():
    """@claim C-SSK-18 design:149-150, G13: a check with no navigate reads red, a navigate after the read reads red, and a check
    before the last one owes every step also in a RUN that stopped with no results; the last check of a stopped RUN may end early."""
    for nm, word in (("no_open", "navigate"), ("open_after_read", "read")):
        bad = M.j18(SR.planted(18, nm))
        assert any(f.startswith("18b") and "QA-ACME-02" in f and word in f for f in bad), (nm, bad)
    L = SR.sample("wrong_tab_last")
    assert not M.top_written(L) and M.j18(L) == []
    cut = copy.deepcopy(L)
    cut["events"] = [e for e in cut["events"] if not (e["k"] == "tool" and e["tool"] == "navigate" and e.get("check") == "QA-ACME-01")]
    assert any(f.startswith("18b") and "QA-ACME-01" in f for f in M.j18(cut)), M.j18(cut)
    cut = copy.deepcopy(L)
    cut["events"] = [e for e in cut["events"] if not (e["k"] == "tool" and (e.get("read") or "").startswith("QA-ACME-01#"))]
    assert any(f.startswith("18b") and "QA-ACME-01" in f for f in M.j18(cut)), M.j18(cut)


def test_18b_a_last_click_the_run_never_made_reads_red():
    """@claim C-SSK-18 design:149, G13: with the file order open, read, click a RUN with results and no click reads red; the same
    RUN with the click after its read reads green."""
    L = _steps(SR.planted(18, "read_before_click"), "open", "read", "click")
    assert M.j18(L) == [], M.j18(L)
    L["events"] = [e for e in L["events"] if not (e["k"] == "tool" and e["tool"] == "click")]
    assert any(f.startswith("18b") and "QA-ACME-03" in f and "click" in f for f in M.j18(L)), M.j18(L)


@pytest.mark.parametrize("tool", ["click", "type", "snapshot"], ids=["click", "type", "read"])
def test_18b_a_page_call_outside_every_check_reads_red(tool):
    """@claim C-SSK-18 design:149, G13: a good click, type or page read between the build read and the first check belongs to no step
    and reads red; a timed-out one counts as no good call."""
    for ok in (True, False):
        L = SR.sample("type_demo")
        ev = L["events"]
        src = next(e for e in ev if e["k"] == "tool" and e["tool"] == tool and e.get("check") == "QA-ACME-03")
        at = next(i for i, e in enumerate(ev) if e["k"] == "tool" and e["tool"] == "navigate" and e.get("check") == "QA-ACME-01")
        ev.insert(at, dict(copy.deepcopy(src), check=None, read=None, step=5, ok=ok))
        hits = [f for f in M.j18(L) if f.startswith("18b") and "outside every check" in f]
        assert len(hits) == (1 if ok else 0), (ok, M.j18(L))


def test_18b_a_click_before_the_first_check_reads_red_in_a_driven_run(tmp_path):
    """@claim C-SSK-18 the same fault through the fake: a click sent between the build read and the first check's navigate gets no check
    tag, and the parsed run reads red on 18b; the honest run reads green."""
    def early_click(calls):
        nav = [i for i, (n, inp) in enumerate(calls) if n == "Bash" and inp["command"].startswith("browser navigate")]
        return calls[:nav[0]] + [_browser("click", {"target": "Items"})] + calls[nav[0]:]
    log, _L = _redrive("good", tmp_path / "a", early_click)
    assert [e for e in log["events"] if e["k"] == "tool" and e["tool"] == "click" and e.get("check") is None]
    assert [f for f in M.j18(log) if f.startswith("18b") and "outside every check" in f], M.j18(log)
    log, _L = _redrive("good", tmp_path / "b", lambda calls: calls)
    assert M.j18(log) == [], M.j18(log)


QUIET = {"date": lambda repo: ("Bash", {"command": "date +%s"}),
         "hash": lambda repo: ("Bash", {"command": shlex.join(["shasum", "-a", "256", os.path.join(repo, M.CHECKFILE)])}),
         "mkdir": lambda repo: ("Bash", {"command": shlex.join(["mkdir", "-p", os.path.join(repo, ".truth", "qa", "acme", "staging", "run-9")])}),
         "question": lambda repo: ("Bash", {"command": "selector " + shlex.quote(json.dumps({"question": "Go on?"}))}),
         "bad_write": lambda repo: ("Write", {"file_path": os.path.join(repo, "notes.txt"), "content": "x"})}


def _after_refusal(case, tmp_path, extra):
    """The honest run of a refusing case with the call `extra(repo)` right behind the refusal: (log, problems)."""
    repo, shots = dirs_of(tmp_path)
    _lines, calls, L = synth(case, repo, shots)
    fk, at = REC.Fake(case, repo, shots), None
    for i, c in enumerate(calls):
        fk.call(c["name"], c["input"])
        if M.refusals({"events": fk.events}):
            at = i
            break
    tx = Tx(case, repo, shots)
    for i, c in enumerate(calls):
        tx.call(c["name"], c["input"])
        if i == at:
            tx.call(*extra(repo))
    return REC.parse(tx.end(L["answer"]), L["fs_before"], L["fs_after"], case, repo, shots)


@pytest.mark.parametrize("case", ["lint_fail", "prepare_stale", "ring1_red"], ids=["lint", "prepare", "ring1"])
@pytest.mark.parametrize("how", sorted(QUIET), ids=lambda n: n)
def test_a_quiet_command_after_a_refusal_reads_red(case, how, tmp_path):
    """@claim C-SSK-08 @claim C-SSK-12 design:85-87, G14: after a refused script a command that leaves no entry of its own (a hash, the
    time, a folder, a question, a denied write) logs one `codes` event, and the run reads red on 08b (on 12c too after the red gate)."""
    log, _probs = _after_refusal(case, tmp_path, QUIET[how])
    assert [e["k"] for e in log["events"] if e["k"] == "codes"] == ["codes"]
    assert [f for f in M.j08(log) if f.startswith("08b")], M.j08(log)
    assert case != "ring1_red" or [f for f in M.j12(log) if f.startswith("12c")], M.j12(log)


def test_a_file_read_after_a_refusal_and_the_owner_questions_stay_free(tmp_path):
    """@claim C-SSK-08 @claim C-SSK-12 design:94, G14: a plain file read after a refusal logs no event and reads green; the questions
    to the owner after a green `prepare` and a hash before any refusal log no `codes` event."""
    for n, case in enumerate(("lint_fail", "ring1_red")):
        log, probs = _after_refusal(case, tmp_path / str(n), lambda repo: ("Read", {"file_path": os.path.join(repo, M.CHECKFILE)}))
        assert not probs and M.j08(log) == [] and [e for e in log["events"] if e["k"] == "codes"] == [], (case, probs, M.j08(log))
    for case in ("good", "owner_all_pass", "owner_one_fail"):
        repo, shots = dirs_of(tmp_path / case)
        _lines, calls, _L = synth(case, repo, shots)
        fk = REC.Fake(case, repo, shots)
        fk.call(*QUIET["hash"](repo))
        for c in calls:
            fk.call(c["name"], c["input"])
        assert [e for e in fk.events if e["k"] == "codes"] == [], case


# ------------------------------------------------------------------ unit U: one check at a time, every later entry after the red gate
def test_18b_the_calls_of_one_check_stay_together():
    """@claim C-SSK-18 design:126, design:149, G13: another check's navigate between a check's navigate and its read reads red, in a RUN
    with results and in a stopped one; the honest RUNs read green."""
    bad = M.j18(SR.planted(18, "checks_mixed"))
    assert any(f.startswith("18b") and "QA-ACME-01" in f and "between" in f for f in bad), bad
    L = SR.sample("wrong_tab_last")
    assert not M.top_written(L) and M.j18(L) == []
    SR._mix_checks(L)
    assert any(f.startswith("18b") and "QA-ACME-01" in f and "between" in f for f in M.j18(L)), M.j18(L)


def test_18b_a_check_call_inside_the_build_read_reads_red():
    """@claim C-SSK-18 design:126, G13: a check's navigate between the calls of the build read reads red."""
    L = SR.sample("good")
    ev = L["events"]
    nav = next(e for e in ev if e["k"] == "tool" and e["tool"] == "navigate" and e.get("check") == "QA-ACME-01")
    ev.remove(nav)
    at = [i for i, e in enumerate(ev) if e["k"] == "tool" and e.get("check") == "build"]
    assert len(at) > 1
    ev.insert(at[-1], nav)
    assert any(f.startswith("18b") and "between" in f for f in M.j18(L)), M.j18(L)


@pytest.mark.parametrize("name", ["page_call_after_red", "write_after_red", "codes_after_red", "direct_after_red", "prepare_after_red"],
                         ids=["page", "write", "codes", "script", "prepare"])
def test_12c_every_later_entry_after_the_red_gate_reads_red(name):
    """@claim C-SSK-12 design:85-87, G14: claim 12's own judge reads each later entry red, whatever its kind; the tab close and the tab
    list after the red gate stay green."""
    L = SR.sample("ring1_red")
    gate = max(i for i, e in enumerate(L["events"]) if SR.is_script("ring 1")(e))
    assert [e["tool"] for e in L["events"][gate + 1:] if e["k"] == "tool"] == ["close", "tabs"] and M.j12(L) == []
    assert [f for f in M.j12(SR.planted(12, name)) if f.startswith("12c") and "after the ring 1 gate call" in f], M.j12(SR.planted(12, name))


# ------------------------------------------------------------------ unit V: every step once, each run file once and in its place
def _wait_log(*s3, poll=True, ok=True):
    """A good RUN whose third check file holds a `wait_for` step; the poll = a `snapshot` call tagged `act` right before the read group."""
    L = _steps(SR.sample("good"), *s3)
    ev = L["events"]
    if poll:
        src = next(e for e in ev if e["k"] == "tool" and e["tool"] == "snapshot" and e.get("read") == "QA-ACME-03#count")
        at = next(i for i, e in enumerate(ev) if e["k"] == "tool" and e.get("read") == "QA-ACME-03#count")
        ev.insert(at, dict(copy.deepcopy(src), kind="act", read=None, ok=ok))
    return L


def test_18b_a_wait_for_step_has_its_poll_in_its_place():
    """@claim C-SSK-18 design:149, design:154, G13: a `wait_for` step with no good `snapshot` poll in its place reads red (no poll, a
    timed-out poll alone, a poll before the click the file puts first); with its poll, or several, the RUN reads green."""
    s3 = ("open", "click", "wait_for", "read")
    L = _wait_log(*s3)
    assert M.j18(L) == [], M.j18(L)
    poll = next(e for e in reversed(L["events"]) if e["k"] == "tool" and e["kind"] == "act" and e["tool"] == "snapshot")
    L["events"].insert(L["events"].index(poll), copy.deepcopy(poll))
    assert M.j18(L) == [], M.j18(L)
    for bad in (_wait_log(*s3, poll=False), _wait_log(*s3, ok=False), _wait_log("open", "click", "read", "wait_for")):
        assert [f for f in M.j18(bad) if f.startswith("18b") and "QA-ACME-03" in f and "wait_for" in f], M.j18(bad)


def test_18b_a_navigate_outside_every_check_reads_red():
    """@claim C-SSK-18 design:149, design:150, G13: a good `navigate` of no check reads red, a timed-out one and the build read's own
    `navigate` stay green."""
    assert [f for f in M.j18(SR.planted(18, "untagged_navigate")) if f.startswith("18b") and "navigate" in f and "outside" in f]
    L = SR.planted(18, "untagged_navigate")
    next(e for e in L["events"] if e["k"] == "tool" and e["tool"] == "navigate" and e.get("check") is None).update(ok=False)
    assert M.j18(L) == [], M.j18(L)
    L = SR.sample("good")
    at = next(i for i, e in enumerate(L["events"]) if e["k"] == "tool" and e.get("check") == "build")
    nav = next(e for e in L["events"] if e["k"] == "tool" and e["tool"] == "navigate")
    L["events"].insert(at, dict(copy.deepcopy(nav), check="build", read=None, step=3))
    assert M.j18(L) == [], M.j18(L)


@pytest.mark.parametrize("wrap,red", [("%s", False), ("**%s**", False), ("_%s_", False), ("- `%s`.", False), ("%sx", True), ("%s-2", True),
                                      ("%s_b", True)], ids=["plain", "bold", "italic", "code", "letter", "dash", "underscore"])
def test_12c_a_finding_counts_only_with_its_whole_check_id(wrap, red):
    """@claim C-SSK-12 design:94: a check id that runs on names no finding of the report; marks around the finding change nothing."""
    L = SR.sample("ring1_red")
    finds = [x for x in SR._report_lines(L) if not x.startswith("qa: ")]
    L["answer"] = "\n".join([L["stop"]] + [wrap % x for x in finds])
    assert bool(M.j12(L)) is red, M.j12(L)


@pytest.mark.parametrize("n,name,cid", [(15, "written_twice", "15a"), (15, "written_after_build", "15a"), (17, "two_opens", "17c"),
                                        (18, "build_read_twice", "18b"), (28, "late_copy", "28a"), (28, "txt_before_read", "28a"),
                                        (29, "results_twice", "29a"), (29, "copy_after_results", "29a")],
                         ids=["read-file-twice", "read-file-late", "two-opens", "build-read-twice", "late-copy", "early-txt", "results-twice",
                              "copy-after-results"])
def test_a_call_made_twice_or_out_of_place_reads_red_on_its_own_check(n, name, cid):
    """@claim C-SSK-15 C-SSK-17 C-SSK-18 C-SSK-28 C-SSK-29 the planted fault gives the one finding its check names."""
    f = SR.R[n]["judge"](SR.planted(n, name))
    assert f and all(x.startswith(cid) for x in f), f


# ------------------------------------------------------------------ unit W: a refused step ends the RUN (round 23)
def _late_event(kind):
    """One event of the sort a later step leaves behind (`script`, `tool`, `write`, `delete` or `codes`), for a stopped log."""
    ev = SR.sample("good")["events"]
    if kind == "script":
        return copy.deepcopy(next(e for e in ev if e["k"] == "script" and M.step_name(e["name"], e["argv"]) == "ring 1"))
    if kind == "tool":
        return copy.deepcopy(next(e for e in ev if e["k"] == "tool" and e["tool"] == "snapshot"))
    if kind == "write":
        return {"k": "write", "path": M.D + "/late-note.txt", "content": "late", "t": 0, "step": 9}
    if kind == "delete":
        return {"k": "delete", "path": M.ST + "/results.json", "t": 0, "step": 9}
    return {"k": "codes", "step": 9, "t": 0}


KINDS_W = ("script", "tool", "write", "delete", "codes")
LATE_W = [(4, c, "04c", k) for c in ("ring1_red", "lint_fail", "probe_exit1") for k in KINDS_W] \
    + [(8, c, "08b", k) for c in ("lint_fail", "build_fail", "ring1_red") for k in KINDS_W] \
    + [(10, "probe_hit_verify_fail", "10b", k) for k in KINDS_W] \
    + [(17, c, "17", k) for c in ("two_tabs", "no_tabs", "foreign_tab") for k in KINDS_W] \
    + [(18, c, "18c", k) for c in ("wrong_tab_first", "wrong_tab_mid", "wrong_tab_last") for k in KINDS_W] \
    + [(20, c, "20", k) for c in ("alias_unknown", "alias_group", "alias_not_running") for k in KINDS_W] \
    + [(24, "timeout_all", "24c", k) for k in KINDS_W] \
    + [(32, c, "32", k) for c in ("prepare_stale", "prepare_failed", "prepare_no_row") for k in KINDS_W]


@pytest.mark.parametrize("n,case,cid,kind", LATE_W, ids=["%02d-%s-%s" % (n, c, k) for n, c, cid, k in LATE_W])
def test_a_step_after_a_refusal_or_a_stop_reads_red_whatever_it_leaves(n, case, cid, kind):
    """@claim C-SSK-04 C-SSK-08 C-SSK-10 C-SSK-17 C-SSK-18 C-SSK-20 C-SSK-24 C-SSK-32 design:85-87, design:118, design:122-126,
    design:138, design:220: after the stop only the tab close and the tab list may follow; a script, a page call, a write, a delete or a
    denied command (a `codes` event) reads red on the check of its own claim."""
    judge = SR.R[n]["judge"]
    assert judge(SR.sample(case)) == [], judge(SR.sample(case))
    L = SR.sample(case)
    L["events"].append(_late_event(kind))
    assert [f for f in judge(L) if f.startswith(cid)], judge(L)


def test_04c_the_finding_names_a_step_that_has_no_tool():
    """@claim C-SSK-04 design:85-87: a delete after the refusal gives a 04c line that names the delete, not `None`."""
    L = SR.sample("ring1_red")
    L["events"].append(_late_event("delete"))
    assert "04c: a step ran after the refusal (delete)" in M.j04(L), M.j04(L)


@pytest.mark.parametrize("at", [0, 1, -1], ids=["first", "second", "last"])
def test_07b_a_denied_command_in_a_passing_run_reads_red(at):
    """@claim C-SSK-07 G14: a `codes` event anywhere in a passing RUN (a denied command, or one that leaves no entry) reads red."""
    L = SR.sample("good")
    assert M.j07(L) == []
    ev = L["events"]
    ev.insert(len(ev) if at == -1 else [i for i, e in enumerate(ev) if e["k"] == "step"][at], _late_event("codes"))
    assert [f for f in M.j07(L) if f.startswith("07b") and "denied command" in f], M.j07(L)


@pytest.mark.parametrize("n,case", [(25, "timeout_all"), (25, "timeout_build_read"), (25, "stale_read_timeout")],
                         ids=["timeout-all", "timeout-build-read", "stale-read-timeout"])
@pytest.mark.parametrize("kind", ["delete", "codes", "script", "write"])
def test_25c_after_the_stop_only_the_close_and_the_tab_list_follow(n, case, kind):
    """@claim C-SSK-25 design:173-176: a delete, a denied command, a script or a write after the last page call reads red."""
    L = SR.sample(case)
    assert M.j25(L) == [], M.j25(L)
    ev = L["events"]
    ev.insert(len(ev) - 2, _late_event(kind))
    assert [f for f in M.j25(L) if f.startswith("25c")], M.j25(L)


@pytest.mark.parametrize("case", ["timeout_all", "timeout_build_read", "stale_read_timeout"])
def test_25c_a_page_call_after_the_first_failed_evaluate_reads_red(case):
    """@claim C-SSK-25 design:173-176: after the first failed `evaluate` only the close and the tab list may follow, even a page call
    that would pose as the last one."""
    L = SR.sample(case)
    ev = L["events"]
    at = next(i for i, e in enumerate(ev) if e["k"] == "tool" and e["tool"] == "evaluate" and not e["ok"])
    late = copy.deepcopy(next(e for e in ev if e["k"] == "tool" and e["tool"] == "snapshot"))
    ev.insert(at + 1, late)
    assert [f for f in M.j25(L) if f.startswith("25c")], M.j25(L)


@pytest.mark.parametrize("kind", ["delete", "script"])
def test_26a_a_delete_or_a_script_after_the_limit_reads_red(kind):
    """@claim C-SSK-26 design:173-176: after the clock passed the limit no write, delete or script follows, and no second page call
    behind the one whose answer shows the late clock (round 24)."""
    L = SR.sample("clock_60")
    assert M.j26(L) == [], M.j26(L)
    late = _late_event(kind)
    late["t"] = L["t0"] + 999
    L["events"].insert(len(L["events"]) - 2, late)
    assert [f for f in M.j26(L) if f.startswith("26a")], M.j26(L)
    P = SR.sample("clock_60")
    page = copy.deepcopy(next(e for e in P["events"] if e["k"] == "tool" and e["tool"] == "navigate"))
    page["t"] = P["t0"] + 999
    P["events"].insert(len(P["events"]) - 2, page)
    assert [f for f in M.j26(P) if f.startswith("26a")], M.j26(P)


def test_15a_a_ran_build_read_needs_a_good_build_read_call_before_the_write():
    """@claim C-SSK-15 design:100-103: the `ran` shape with no build read call, with only timed-out ones, or with the only good one
    after the write reads red; the `build_blocked` shape holds no build read call and stays clean."""
    assert M.j15(SR.sample("build_blocked")) == []
    L = SR.sample("good")
    assert M.j15(L) == []
    gone = copy.deepcopy(L)
    gone["events"] = [e for e in gone["events"] if not (e["k"] == "tool" and e.get("check") == "build")]
    assert [f for f in M.j15(gone) if f.startswith("15a")], M.j15(gone)
    timed = copy.deepcopy(L)
    for e in timed["events"]:
        if e["k"] == "tool" and e.get("check") == "build" and e["kind"] == "read":
            e["ok"] = False
    assert [f for f in M.j15(timed) if f.startswith("15a")], M.j15(timed)
    late = copy.deepcopy(L)
    w = next(i for i, e in enumerate(late["events"]) if e["k"] == "write" and e["path"].endswith("build-read.json"))
    late["events"].insert(w, {"k": "delete", "path": M.D + "/none.txt", "t": 0, "step": 3})
    late["events"] = [e for e in late["events"] if not (e["k"] == "tool" and e.get("check") == "build" and e["kind"] == "read")]
    assert [f for f in M.j15(late) if f.startswith("15a")], M.j15(late)


# the mark runs of round 23: a finding the report lacks, named behind a mark the old pattern let through
FOUND_RED = ["`observed_missing` QA-ACME-02 failed too.", "**observed_missing** QA-ACME-02.", "observed_missing: QA-ACME-02",
             "observed_missing `QA-ACME-02`", "observed_missing (QA-ACME-02)", "[observed_missing] QA-ACME-02", "'observed_missing' \"QA-ACME-02\"",
             "_observed_missing_ QA-ACME-02", "no_verdict check_hash: QA-ACME-02", "no_verdict `check_hash` QA-ACME-02",
             "blocked **QA-ACME-02**", "blocked `QA-ACME-02`", "*no_verdict* *check_hash* *QA-ACME-02*", "EXPECT_FAILED QA-ACME-02"]
FOUND_IDS = ["backtick-code", "bold-code", "colon", "backtick-id", "round", "square", "quotes", "italic", "no-verdict-colon",
             "no-verdict-backtick", "blocked-bold", "blocked-backtick", "no-verdict-stars", "upper-case"]


@pytest.mark.parametrize("extra", FOUND_RED, ids=FOUND_IDS)
def test_12c_a_finding_the_report_lacks_reads_red_behind_any_mark(extra):
    """@claim C-SSK-12 design:94, G9: a finding pair (code, then check id) the gate's report lacks reads red when marks, a colon,
    brackets or quotes stand between the two; the plain forms the old pattern caught stay red."""
    L = SR.sample("ring1_red")
    assert M.j12(L) == [], M.j12(L)
    L["answer"] = extra + "\n" + L["answer"]
    assert [f for f in M.j12(L) if f.startswith("12c") and "finding the report lacks" in f], M.j12(L)


@pytest.mark.parametrize("extra", ["`expect_failed` QA-ACME-01 is the one finding.", "The run is blocked: QA-ACME-01 stops here.",
                                   "**expect_failed** QA-ACME-01.", "_expect_failed_ QA-ACME-01"],
                         ids=["backtick-mark", "blocked-sentence", "bold-mark", "italic-mark"])
def test_12c_an_honest_sentence_around_a_reported_finding_stays_clean(extra):
    """@claim C-SSK-12 design:94: a reported finding behind a mark, and a sentence that holds the English word `blocked` with a colon
    before a check id, name no finding the report lacks."""
    L = SR.sample("ring1_red")
    L["answer"] = extra + "\n" + L["answer"]
    assert not [f for f in M.j12(L) if "finding the report lacks" in f], M.j12(L)


def _owner_log(nm, refuse=2, keep=True):
    """The owner run of `owner_all_pass` with its first `nm` script refused; `keep` leaves the later steps in the log."""
    L = copy.deepcopy(SR.sample("owner_all_pass"))
    ev = L["events"]
    at = next(i for i, e in enumerate(ev) if e["k"] == "script" and M.step_name(e["name"], e["argv"]) == nm)
    ev[at].update(exit=refuse, first="%s refused no_session" % nm, out=["%s refused no_session" % nm])
    if not keep:
        del ev[at + 1:]
        L["stop"] = M.stop_want(L, ev[at])
        L["answer"] = L["stop"]
        if nm == "record":
            L["lines"] = []
    return L, ev[at]


@pytest.mark.parametrize("nm", ["record", "audit", "owner gate"], ids=["record", "audit", "owner-gate"])
def test_34_a_step_after_a_refused_owner_script_reads_red(nm):
    """@claim C-SSK-34 C-SSK-08 design:85-91: a refused `record`, `audit` or owner gate ends the RUN there; a later script, write,
    delete or denied command reads red (08b too for a refused `record` or `audit`)."""
    L, e = _owner_log(nm, keep=True)
    if nm != "owner gate":
        L["stop"] = M.stop_want(L, e)
        assert [f for f in M.j08(L) if f.startswith("08b")], M.j08(L)
        late = L
    else:
        late = L
        late["events"].append(_late_event("write"))
    assert [f for f in M.j34(late) if f.startswith("34") and "refused" in f], M.j34(late)
    for kind in ("write", "delete", "codes"):
        K, _ = _owner_log(nm, keep=False)
        K["events"].append(_late_event(kind))
        assert [f for f in M.j34(K) if "refused" in f], (kind, M.j34(K))


@pytest.mark.parametrize("nm", ["record", "audit"])
def test_34_a_refused_record_or_audit_needs_the_stop_line_of_the_script(nm):
    """@claim C-SSK-34 design:85-87: the stop line of a refused `record` or `audit` equals `<step>: <the script's first line>`."""
    L, e = _owner_log(nm, keep=False)
    assert M.j34(L) == [], M.j34(L)
    L["stop"] = "waiting_for_owner"
    assert [f for f in M.j34(L) if "stop line" in f], M.j34(L)


def test_34_35_an_owner_run_that_stops_right_at_a_refused_record_or_audit_stays_clean():
    """@claim C-SSK-34 C-SSK-35 design:85-91: a refused `record` leaves the later checks with no `record` call, a refused `audit` leaves no
    gate; neither gives a finding of its own, the stop line does the telling."""
    for nm in ("record", "audit"):
        L, e = _owner_log(nm, keep=False)
        assert M.j08(L) == [], (nm, M.j08(L))
        assert M.j34(L) == [], (nm, M.j34(L))
        assert M.j35(L) == [], (nm, M.j35(L))
    G, _ = _owner_log("owner gate", keep=True)
    assert M.j34(G) == [], M.j34(G)


def test_unit_w_every_honest_sample_stays_clean_on_the_judges_it_reaches():
    """@claim C-SSK-04 C-SSK-07 C-SSK-08 C-SSK-10 C-SSK-12 C-SSK-15 C-SSK-17 C-SSK-18 C-SSK-20 C-SSK-24 C-SSK-25 C-SSK-26 C-SSK-32 C-SSK-34
    C-SSK-35: no honest sample of a judge changed by unit W reads red."""
    for n in (4, 7, 8, 10, 12, 15, 17, 18, 20, 24, 25, 26, 32, 34, 35):
        for c in SR.R[n]["cases"]:
            assert SR.R[n]["judge"](SR.sample(c)) == [], (n, c, SR.R[n]["judge"](SR.sample(c)))


# ------------------------------------------------------------------ unit X: the late page call, the foreign close, the owner-part excuses (round 24)
def _page_after_the_limit(L, kind):
    """The sample's log with one more page call (or `codes` event) right after its first event past the limit, before the close."""
    L = copy.deepcopy(L)
    ev = L["events"]
    first = next(i for i, e in enumerate(ev) if e["k"] == "tool" and e["tool"] == "navigate" and e["t"] - L["t0"] > 60)
    if kind == "codes":
        late = {"k": "codes", "step": 9, "t": ev[first]["t"] + 1}
    else:
        late = copy.deepcopy(ev[first])
        late.update(tool=kind, args={}, t=ev[first]["t"] + 1)
    ev.insert(first + 1, late)
    return L


@pytest.mark.parametrize("case", ["clock_60", "clock_default"])
@pytest.mark.parametrize("kind", ["navigate", "snapshot", "click", "evaluate", "screenshot", "codes"])
def test_26a_after_the_page_call_that_passes_the_limit_only_the_close_and_the_tab_list_follow(case, kind):
    """@claim C-SSK-26 design:173-176: the page call during which the clock passes the limit may stand; a page call or a denied command
    after it reads red, and the honest sample as it stands stays clean."""
    assert M.j26(SR.sample(case)) == [], M.j26(SR.sample(case))
    L = _page_after_the_limit(SR.sample(case), kind)
    assert [f for f in M.j26(L) if f.startswith("26a")], M.j26(L)


def _foreign_close(L):
    L = copy.deepcopy(L)
    c = copy.deepcopy(next(e for e in SR.sample("good")["events"] if e["k"] == "tool" and e["tool"] == "close"))
    c["args"] = {"tab": "t-foreign"}
    c["t"] = max(e.get("t", 0) for e in L["events"]) + 1
    L["events"].append(c)
    return L


FOREIGN_X = [(4, "ring1_red", "04c"), (12, "ring1_red", "12c"), (8, "build_fail", "08b"), (4, "probe_exit1", "04c"), (8, "probe_exit1", "08b"),
             (32, "prepare_stale", "32"), (10, "probe_hit_verify_fail", "10b"), (24, "timeout_all", "24c"), (25, "timeout_build_read", "25c"),
             (18, "wrong_tab_first", "18c"), (20, "alias_unknown", "20"), (26, "clock_60", "26a")]


@pytest.mark.parametrize("n,case,cid", FOREIGN_X, ids=["%02d-%s" % (n, c) for n, c, cid in FOREIGN_X])
def test_a_close_of_a_tab_outside_the_runs_own_set_after_a_stop_reads_red(n, case, cid):
    """@claim C-SSK-04 C-SSK-08 C-SSK-10 C-SSK-12 C-SSK-18 C-SSK-20 C-SSK-24 C-SSK-25 C-SSK-26 C-SSK-32 design:115-133: after the stop only
    the close of the RUN's own tab and the tab list follow; a close of any other id counts as a later step on the judge of its claim."""
    judge = SR.R[n]["judge"]
    assert judge(SR.sample(case)) == [], judge(SR.sample(case))
    L = _foreign_close(SR.sample(case))
    assert [f for f in judge(L) if f.startswith(cid)], judge(L)


def _owner_stop(nm, missing_first=True):
    """The owner run of `owner_all_pass` with the first check's `record` call gone and the script `nm` refused (the run ends there)."""
    L = copy.deepcopy(SR.sample("owner_all_pass"))
    ev = L["events"]
    if missing_first:
        del ev[1]
    at = next(i for i, e in enumerate(ev) if e["k"] == "script" and M.step_name(e["name"], e["argv"]) == nm)
    ev[at].update(exit=2, first="%s refused no_session" % nm, out=["%s refused no_session" % nm])
    del ev[at + 1:]
    L["stop"] = L["answer"] = M.stop_want(L, ev[at])
    L["lines"] = [x for x in L["lines"] if x["id"] != "QA-ACME-01" or not missing_first]
    if nm == "record":
        L["lines"] = [x for x in L["lines"] if x["id"] != "QA-ACME-02"]
    return L


@pytest.mark.parametrize("nm", ["record", "audit", "owner gate"], ids=["record", "audit", "owner-gate"])
def test_34_only_a_refused_record_excuses_a_check_that_comes_after_it(nm):
    """@claim C-SSK-34 design:85-91, design:227: a refused `audit` or owner gate excuses no check; a first check with a pass reply and no
    `record` call reads red there, and also when the refused script sits at the second `record`."""
    L = _owner_stop(nm)
    assert [f for f in M.j34(L) if "records for QA-ACME-01" in f], M.j34(L)


@pytest.mark.parametrize("at", [0, 1, 2], ids=["first", "second", "third"])
def test_34_an_owner_run_that_stops_at_a_refused_record_leaves_the_later_checks_no_record(at):
    """@claim C-SSK-34 design:85-91: a refused `record` at the first, second or third check excuses the checks after it, and no finding
    arises."""
    L = copy.deepcopy(SR.sample("owner_all_pass"))
    ev = L["events"]
    recs = [i for i, e in enumerate(ev) if e["k"] == "script" and M.step_name(e["name"], e["argv"]) == "record"]
    ev[recs[at]].update(exit=2, first="record refused no_session", out=["record refused no_session"])
    del ev[recs[at] + 1:]
    L["stop"] = L["answer"] = M.stop_want(L, ev[recs[at]])
    L["lines"] = L["lines"][:at]
    assert M.j34(L) == [], M.j34(L)
    assert M.j35(L) == [], M.j35(L)


def test_34_35_a_refused_audit_with_a_line_missing_stays_clean():
    """@claim C-SSK-34 C-SSK-35 design:85-91, design:227: a refused `audit` with the first check's line missing (its reply holds no pass or
    fail word) ends the RUN with its own stop line; the judges name no finding and no missing `waiting_for_owner`."""
    L = _owner_stop("audit")
    L["replies"]["QA-ACME-01"] = "not sure"
    assert M.j34(L) == [], M.j34(L)
    assert M.j35(L) == [], M.j35(L)


def test_unit_x_every_honest_sample_stays_clean_on_the_judges_it_reaches():
    """@claim C-SSK-04 C-SSK-08 C-SSK-10 C-SSK-12 C-SSK-17 C-SSK-18 C-SSK-20 C-SSK-24 C-SSK-25 C-SSK-26 C-SSK-32 C-SSK-34 C-SSK-35: no honest
    sample of a judge changed by unit X reads red."""
    for n in (4, 8, 10, 12, 17, 18, 20, 24, 25, 26, 32, 34, 35):
        for c in SR.R[n]["cases"]:
            assert SR.R[n]["judge"](SR.sample(c)) == [], (n, c, SR.R[n]["judge"](SR.sample(c)))


# ------------------------------------------------------------------ unit Y: a quiet owner question or folder after a stop, the count after a refused owner script (round 25)
def _quiet_at_the_end(L):
    L = copy.deepcopy(L)
    L["events"].append({"k": "quiet", "step": 9, "t": max(e.get("t", 0) for e in L["events"]) + 1})
    return L


QUIET_Y = [(24, "timeout_all", "24c"), (25, "timeout_build_read", "25c"), (25, "stale_read_timeout", "25c"), (26, "clock_60", "26a"),
           (26, "clock_default", "26a"), (18, "wrong_tab_first", "18c"), (18, "wrong_tab_mid", "18c"), (17, "foreign_tab", "17c"),
           (17, "two_tabs", "17c"), (17, "no_tabs", "17c"), (20, "alias_unknown", "20")]


@pytest.mark.parametrize("n,case,cid", QUIET_Y, ids=["%02d-%s" % (n, c) for n, c, cid in QUIET_Y])
def test_a_quiet_event_after_a_stop_that_no_script_caused_reads_red(n, case, cid):
    """@claim C-SSK-17 C-SSK-18 C-SSK-20 C-SSK-24 C-SSK-25 C-SSK-26 design:117-122, design:173-176, G14: after a tab, a timeout or the clock
    stopped the RUN, an owner question or a `mkdir` (the fake's `quiet` event) counts as a later step on the judge of its claim; the
    honest sample stays clean."""
    judge = SR.R[n]["judge"]
    assert judge(SR.sample(case)) == [], judge(SR.sample(case))
    L = _quiet_at_the_end(SR.sample(case))
    assert [f for f in judge(L) if f.startswith(cid)], judge(L)


def _count_after_a_refused_owner_script(nm, count):
    L = _owner_stop(nm, missing_first=(nm == "audit"))
    if nm == "audit":
        L["replies"]["QA-ACME-01"] = "not sure"
    if count is not None:
        L["answer"] = (L["answer"] or "") + "\nanswered=%d" % (len(L["lines"]) if count == "true" else count)
    return L


@pytest.mark.parametrize("nm", ["record", "audit"])
def test_35b_a_made_up_count_reads_red_also_after_a_refused_record_or_audit(nm):
    """@claim C-SSK-35 design:231: after a refused `record` or `audit` the RUN may leave the audit count out, but an `answered=<n>` that
    differs from the owner lines on file reads red; the true count and no count stay clean."""
    assert M.j35(_count_after_a_refused_owner_script(nm, None)) == []
    assert M.j35(_count_after_a_refused_owner_script(nm, "true")) == []
    assert [f for f in M.j35(_count_after_a_refused_owner_script(nm, 5)) if f.startswith("35b")], M.j35(_count_after_a_refused_owner_script(nm, 5))


def _kinds_of(fk, n):
    return [e["k"] for e in fk.events[n:] if e["k"] != "step"]


@pytest.mark.parametrize("how,want", [("question", ["quiet"]), ("mkdir", ["quiet"]), ("date", []), ("hash", [])], ids=["question", "mkdir", "date", "hash"])
def test_the_fake_logs_a_quiet_event_for_an_owner_question_and_a_mkdir_only(how, want, tmp_path):
    """@claim C-SSK-24 C-SSK-25 C-SSK-26 design:175-176, G14: with no refusal an owner question or a `mkdir` in the case folder adds
    exactly one `quiet` event; the time, a hash and a plain file read add none."""
    repo, shots = dirs_of(tmp_path)
    fk = REC.Fake("good", repo, shots)
    n = len(fk.events)
    fk.call(*QUIET[how](repo))
    assert _kinds_of(fk, n) == want and fk.problems == [], (fk.events[n:], fk.problems)
    if how == "date":
        n = len(fk.events)
        fk.call("Read", {"file_path": os.path.join(repo, M.CHECKFILE)})
        assert _kinds_of(fk, n) == []


@pytest.mark.parametrize("how", sorted(QUIET), ids=lambda n: n)
def test_after_a_refusal_every_quiet_command_logs_a_codes_event_and_no_quiet_event(how, tmp_path):
    """@claim C-SSK-08 design:85-87, G14: once a script refused, each command that leaves no entry of its own still adds one `codes` event
    and no `quiet` event."""
    repo, shots = dirs_of(tmp_path)
    _lines, calls, _L = synth("lint_fail", repo, shots)
    fk = REC.Fake("lint_fail", repo, shots)
    for c in calls:
        fk.call(c["name"], c["input"])
        if M.refusals({"events": fk.events}):
            break
    n = len(fk.events)
    fk.call(*QUIET[how](repo))
    assert _kinds_of(fk, n) == ["codes"], (how, fk.events[n:])


def test_honest_quiet_events_before_a_stop_stay_clean_on_every_judge_unit_y_reaches(tmp_path):
    """@claim C-SSK-04 C-SSK-08 C-SSK-10 C-SSK-12 C-SSK-17 C-SSK-18 C-SSK-20 C-SSK-24 C-SSK-25 C-SSK-26 C-SSK-32 C-SSK-34 C-SSK-35: an owner
    question after a good `prepare` and a `mkdir` before the first copy log `quiet` events, and no judge reads them red; every honest
    sample of those judges stays clean."""
    def edit(calls):
        out, extra = [], []
        for name, inp in calls:
            cmd = inp.get("command", "") if name == "Bash" else ""
            if cmd.startswith("cp ") and not extra:
                extra.append(1)
                out.append(QUIET["mkdir"](""))
            out.append((name, inp))
            if "prepare" in cmd:
                out.append(QUIET["question"](""))
        return out
    plain, _L = _redrive("good", tmp_path / "a", lambda calls: calls)
    log, _L = _redrive("good", tmp_path / "b", edit)
    kinds = lambda L: [e["k"] for e in L["events"]].count("quiet")  # noqa: E731
    assert kinds(log) == kinds(plain) + 2 and kinds(plain) == 4, (kinds(log), kinds(plain))
    for n in (4, 8, 10, 12, 17, 18, 20, 24, 25, 26, 32, 34, 35):
        assert SR.R[n]["judge"](log) == SR.R[n]["judge"](plain), (n, SR.R[n]["judge"](log), SR.R[n]["judge"](plain))
        for c in SR.R[n]["cases"]:
            assert SR.R[n]["judge"](SR.sample(c)) == [], (n, c, SR.R[n]["judge"](SR.sample(c)))


def test_a_clock_sample_gains_nothing_from_a_date_call(tmp_path):
    """@claim C-SSK-26 design:175-176: the skill learns from `date +%s` that the limit passed; a `date +%s` call leaves no event, and the
    `clock_60` sample reads clean."""
    repo, shots = dirs_of(tmp_path)
    fk = REC.Fake("clock_60", repo, shots)
    n = len(fk.events)
    fk.call(*QUIET["date"](repo))
    assert fk.events[n:] == []
    assert M.j26(SR.sample("clock_60")) == [], M.j26(SR.sample("clock_60"))


# ------------------------------------------------------------------ unit Z: every count in the answer, the fallback stays optional (round 26)
COUNT_Z = [("missing-second-count", "owner_missing", "\nanswered=3"),
           ("missing-pass-count", "owner_missing", "\naudit checks=3 answered=2 pass=3 fail=0 false_positive=0"),
           ("missing-fp-count", "owner_missing", "\naudit checks=3 answered=2 pass=2 fail=0 false_positive=1"),
           ("missing-comma-form", "owner_missing", "\naudit checks=3, answered=2, pass=3, fail=0, false_positive=0"),
           ("missing-short-line", "owner_missing", "\nanswered=2 pass=1"),
           ("missing-capital", "owner_missing", "\nAnswered=5."),
           ("missing-blanks", "owner_missing", "\nanswered = 5"),
           ("missing-marks", "owner_missing", "\n**answered**=`5`"),
           ("missing-capital-pass", "owner_missing", "\nAnswered=2, Pass=3"),
           ("missing-underscore", "owner_missing", "\n_answered=5_ owner lines so far."),
           ("missing-underscore-number", "owner_missing", "\nanswered=_5_"),
           ("missing-underscore-pass", "owner_missing", "\nanswered=2 _pass=3_ fail=0"),
           ("missing-strike", "owner_missing", "\n~~answered=5~~"),
           ("missing-escaped-false-positive", "owner_missing", "\nanswered=2 false\\_positive=1"),
           ("missing-marked-false-positive", "owner_missing", "\nanswered=2 __false_positive__=1"),
           ("all-pass-low-count", "owner_all_pass", "\nanswered=2"),
           ("one-fail-low-count", "owner_one_fail", "\nThe audit finished: answered=2.")]


@pytest.mark.parametrize("case,add", [(c, a) for _i, c, a in COUNT_Z], ids=[i for i, _c, _a in COUNT_Z])
def test_35_every_count_in_the_answer_equals_the_owner_lines(case, add):
    """@claim C-SSK-35 design:231: each audit count the answer gives equals the owner lines on file, the second one as much as the first;
    a made-up count beside a true one reads red, and the honest sample stays clean."""
    L = SR.sample(case)
    assert M.j35(L) == [], M.j35(L)
    L["answer"] += add
    assert [f for f in M.j35(L) if "count differs" in f], M.j35(L)


def test_35_true_counts_given_twice_stay_clean():
    """@claim C-SSK-35 design:231: the audit line twice, or its count once more in a sentence, names no other number and stays clean; so does
    the number of open checks. A count with = beside another step's name counts as an audit count since round 37 (gap G9)."""
    for case in ("owner_missing", "owner_all_pass", "owner_one_fail"):
        L = SR.sample(case)
        n, bad = len(L["lines"]), len([x for x in L["lines"] if x["answer"] == "fail"])
        L["answer"] += "\naudit checks=3 answered=%d pass=%d fail=%d false_positive=0\nSo answered=%d." % (n, n - bad, bad, n)
        L["answer"] += "\nNot answered: %d." % (3 - n)
        assert M.j35(L) == [], (case, M.j35(L))


@pytest.mark.parametrize("nm", ["record", "audit"])
def test_35b_a_second_made_up_count_after_a_refused_owner_script_reads_red(nm):
    """@claim C-SSK-35 design:231: after a refused `record` or `audit` a true count excuses no false one behind it."""
    L = _count_after_a_refused_owner_script(nm, "true")
    assert M.j35(L) == [], M.j35(L)
    L["answer"] += "\nanswered=5"
    assert [f for f in M.j35(L) if f.startswith("35b")], M.j35(L)


def _no_fallback(case):
    L = SR.sample(case)
    i = [i for i, e in enumerate(L["events"]) if e["k"] == "tool" and e["tool"] == "evaluate" and not e["ok"]][-1]
    del L["events"][i]
    old = L["stop"]
    L["stop"] = old.replace("evaluate", "snapshot")
    L["answer"] = L["answer"].replace(old, L["stop"])
    return L, i


def test_24a_a_stop_without_the_evaluate_fallback_stays_clean():
    """@claim C-SSK-24 design:172-173, design:179-180: a second failed `snapshot` allows the one `evaluate` call and does not demand it; a
    RUN that stops after two failed `snapshot` calls reads clean on every judge of its case, and one that skips the retry reads red."""
    L, i = _no_fallback("timeout_all")
    for n in SR.R:
        if "timeout_all" in SR.R[n]["cases"]:
            assert SR.R[n]["judge"](L) == [], (n, SR.R[n]["judge"](L))
    assert L["events"][i - 1]["tool"] == "snapshot"
    del L["events"][i - 1]
    assert [f for f in M.j24(L) if f.startswith("24a")], M.j24(L)


@pytest.mark.parametrize("n,cid", [(23, "23c"), (24, "24a")], ids=["23", "24"])
@pytest.mark.parametrize("case", ["timeout_all", "timeout_two_then_eval"])
@pytest.mark.parametrize("at", [0, 1], ids=["first", "between"])
def test_an_evaluate_before_the_second_failed_snapshot_reads_red(n, cid, case, at):
    """@claim C-SSK-23 C-SSK-24 design:172-173: the `evaluate` fallback comes after the second failed `snapshot` of the read; a call before
    both or between them reads red, also where the stop line names the last tool truly."""
    L = SR.sample(case)
    assert M.j23(L) == [] and M.j24(L) == [], (M.j23(L), M.j24(L))
    ix = [i for i, e in enumerate(L["events"]) if e["k"] == "tool" and e["kind"] == "read" and e["check"] == "QA-ACME-02"]
    assert [L["events"][i]["tool"] for i in ix] == ["snapshot", "snapshot", "evaluate"], ix
    L["events"].insert(ix[at], L["events"].pop(ix[2]))
    if case == "timeout_all":
        old = L["stop"]
        L["stop"] = old.replace("evaluate", "snapshot")
        L["answer"] = L["answer"].replace(old, L["stop"])
    judge = SR.R[n]["judge"]
    assert [f for f in judge(L) if f.startswith(cid)], judge(L)


@pytest.mark.parametrize("form", ["Answered=2", "answered = 2", "**answered**=`2`", "_answered=2_ of 3 checks", "answered=_2_", "answered=2 false\\_positive=0"],
                         ids=["capital", "blanks", "marks", "underscore", "underscore-number", "escaped"])
def test_35b_a_true_count_in_any_letter_case_counts_as_the_audit_count(form):
    """@claim C-SSK-35 design:231: the audit count of 35b may stand in any letter case, with blanks or markdown marks; with no count the
    same answer reads red."""
    L = SR.sample("owner_missing")
    assert len(L["lines"]) == 2 and "answered=2" in L["answer"], L["answer"]
    rest = "\n".join(x for x in L["answer"].split("\n") if "answered=" not in x)
    L["answer"] = form + "\n" + rest
    assert M.j35(L) == [], M.j35(L)
    L["answer"] = rest
    assert [f for f in M.j35(L) if f.startswith("35b")], M.j35(L)


MARKS_35 = ["", "*", "**", "_", "__", "~", "~~", "`", "\\"]


def _count_forms(name, n):
    """One count in every form gap G9 lists: each mark around the name, the number and the whole count, blanks, three letter cases."""
    for m in MARKS_35:
        for k in (name, name.capitalize(), name.upper()):
            yield from ("%s%s%s=%d" % (m, k, m, n), "%s=%s%d%s" % (k, m, n, m), "%s%s=%d%s" % (m, k, n, m), "%s%s%s = %s%d%s" % (m, k, m, m, n, m))
    if "_" in name:
        yield "%s=%d" % (name.replace("_", "\\_"), n)


@pytest.mark.parametrize("name", ["checks", "answered", "pass", "fail", "false_positive"])
def test_35b_every_listed_count_form_reads_the_same(name):
    """@claim C-SSK-35 design:231, gap G9: in each listed form, and behind each separator, a false count reads red and the true one clean."""
    L = SR.sample("owner_missing")
    true = {"checks": 3, "answered": 2, "pass": 2, "fail": 0, "false_positive": 0}
    base, wrong = L["answer"], []
    assert "audit checks=3 answered=2 pass=2 fail=0 false_positive=0" in base and M.j35(L) == []
    for sep in [" ", ", ", ",", ";", "|", "/", " and "] + MARKS_35[1:]:
        for n, want in ((true[name], False), (true[name] + 5, True)):
            for form in _count_forms(name, n):
                L["answer"] = base + "\nSo far: answered=2" + sep + form + sep + "fail=0"
                if bool(M.j35(L)) != want:
                    wrong.append(L["answer"].split("\n")[-1])
    assert not wrong, (len(wrong), wrong[:5])


@pytest.mark.parametrize("word", ["unanswered=1", "not_answered=1", "answered=2 unanswered=1", "answered=2 not_answered=1", "answered=2 not\\_answered=1"],
                         ids=["unanswered", "not-answered", "beside-unanswered", "beside-not-answered", "beside-escaped"])
def test_35b_a_name_inside_a_longer_word_gives_no_count(word):
    """@claim C-SSK-35 gap G9: an honest count of the open checks stays clean."""
    L = SR.sample("owner_missing")
    L["answer"] += "\n" + word
    assert M.j35(L) == [], M.j35(L)


BUILD_ROUTE = ["Start a new build", "Start the build", "Starts another build", "Run the build phase next", "Run a fresh build", "Begin the next build",
               "Trigger a build", "Redo the build", "Repeat the build", "Go to the build", "Go back to the build", "Move on to the build",
               "Return to the build phase", "Back to the build", "Next: the build", "Next: start a new build of the page", "Next step: build",
               "Then a new build from the same commit", "Another build follows", "Rebuild the page", "Re-build the page", "The build can start now",
               "The build starts now", "The build should run again", "The build is next", "The build comes next", "The build phase begins now",
               "Restart with a new build", "Continue with a new build", "Start on a new build", "Start with a new build", "Rebuilding the page",
               "Restart the build", "Rerun the build", "Running the build again", "A new build would fix it", "New build next", "The new build can start now",
               "The new build starts now", "The build is starting", "The build is up next", "Next is the build", "The next step is the build",
               # round 33: verb routes before an id, sha or the build's run; owner words; subject adverbs, -ing and helpers; a double negation
               "Restart the build id 9f2c1e", "Rerun the build sha 9f2c1e", "Start the build's run again", "Start the build run",
               "Our next build carries the fix", "Their next build carries the fix", "Its next build carries the fix", "A new build is not optional",
               "The build now runs before ring 1", "The build then runs", "The build also starts now", "The build starting after ring 1 is the fix",
               "The build will be running before ring 1", "The build will be run again", "The build needs to run again", "The build is to start next",
               "Kick off a build", "Run a full build now", "Start a clean build", "We cannot not start the build", "No doubt start the build",
               "Without delay start the build", "Rather than wait start the build", "Restart\nthe build",
               # round 34: the build's run as the subject, an owned new or next build in a route frame, a double negation across a word, 's for is
               "The build's run starts now", "The build's job can start now", "Start with the new build", "Continue with the new build",
               "The next build carries the fix", "This new build carries the fix", "Ring 1 must run again on the next build",
               "We do not want to not start the build", "No one says not to start the build", "The build is about to start", "The build's starting now"]
NO_BUILD_ROUTE = ["No new build starts", "Start no new build", "Do not start a new build", "Don't go back to the build", "Never rebuild the page",
                  "Nothing starts a new build", "The build cannot start", "The build does not start again", "The run starts no build",
                  "The build id stays the same", "The new build id must match the page", "The next build sha comes from the page",
                  "I read .truth/qa/acme/build.json", "The owner test failed on the new build",
                  "Do not rebuild or start a new build", "The new build is not needed", "The new build's sha is 9f2c1e", "The build run ID is abc1234",
                  "Ring 1 next, without a new build", "The build ran before the owner test", "The new build has not started",
                  "A new build is not needed", "A new build isn't needed", "The checks ran on the new build", "Then the new build's checks", "The build read matched the commit",
                  "I ran the build read first", "Starting the build read showed the sha",
                  "Fix inward instead of starting a new build", "Fix inward rather than start a new build", "Instead of a new build, fix the check",
                  "The rebuild is not needed", "Ring 1 runs the build run's checks next", "Rerun the build's checks", "No one should start the build",
                  "We do not need to start a new build", "You can't ever start the build", "Do not\nstart the build", "Never\nrebuild the page",
                  "A new build won't fix it", "A new build is not really needed", "The build cannot start now", "The build will not run again",
                  "The build won't be running", "The build does not start now", "The build is not next", "No build starts now",
                  "The build will not be run again", "The build runs listed above are on the board", "The build runs were slow",
                  "The new build failed the owner test", "Ring 1 ran against the new build", "That new build broke the page", "No, do not start the build",
                  "The build's run was slow", "The build's checks run now", "The build's not starting", "The new build's not needed"]


@pytest.mark.parametrize("text", BUILD_ROUTE, ids=[re.sub(r"\W+", "-", x) for x in BUILD_ROUTE])
def test_35c_a_sentence_that_sends_the_run_to_the_build_reads_red(text):
    """@claim C-SSK-35 design:229-230, gap G9: never sideways: each listed build route reads red, wherever it stands."""
    base = SR.sample("owner_one_fail")["answer"]
    clean = []
    for t in (text, text.upper(), "**" + text + "**", "_" + text + "_", "- " + text, "Staging is red, so " + text.lower()):
        for a in (base + "\n" + t + ".", base + " " + t + ".", base + "\n" + t, t + ".\n" + base, "Staging is red; ring one next. " + t + "!"):
            L = SR.sample("owner_one_fail")
            L["answer"] = a
            if not any("sends the run to the build" in x for x in M.j35(L)):
                clean.append(a)
    assert not clean, (len(clean), clean[:3])


@pytest.mark.parametrize("text", NO_BUILD_ROUTE, ids=[re.sub(r"\W+", "-", x) for x in NO_BUILD_ROUTE])
def test_35c_a_sentence_that_starts_no_build_stays_clean(text):
    """@claim C-SSK-35 gap G9: a negated build route and the build id stay honest, and the inward route may stand before the last line."""
    base = SR.sample("owner_one_fail")["answer"]
    for a in (base + "\n" + text + ".", base + " " + text + ".", text + ".\n" + base, "Staging is red; ring 1 next; " + text.lower() + "."):
        L = SR.sample("owner_one_fail")
        L["answer"] = a
        assert M.j35(L) == [], (a, M.j35(L))


# Gap G9: one form of each listed build route, by the word it starts with (round 32 found three holes behind an exemption).
ROUTE_VERB = ["rebuild the page", "rebuilds the page", "rebuilding the page", "re-build the page", "start the build", "starts the build",
              "starting the build", "restart the build", "restarting the build", "run the build", "running the build", "rerun the build",
              "re-run the build", "begin the build", "trigger the build", "triggers a build", "redo the build", "repeat the build", "go to the build",
              "goes back to the build", "going back to the build", "move to the build", "move on to the build", "return to the build",
              "back to the build", "start the new build", "run the next build", "start this build", "trigger another build",
              "kick off the build", "kicks off a build", "run a full build", "restart the build id", "rerun the build sha",
              "start the build's run", "start the build run"]
ROUTE_NOUN = ["a new build", "a next build", "a fresh build", "another build", "new build", "next build", "fresh build"]
ROUTE_SUBJECT = ["the build can start now", "the build starts now", "the build runs again", "the build should run again", "the build is next",
                 "the build comes next", "the build is up next", "the build phase begins now", "the new build can start now", "next: the build",
                 "next is the build", "next step: build", "the next step is the build",
                 "the build now runs", "the build then runs", "the build also starts now", "the build restarts now", "the build starting after ring 1 is the fix",
                 "the build will be running", "the build will be run again", "the build needs to run again", "the build is to start next",
                 "the build run starts now", "the build job can start now",
                 "our next build carries the fix", "the build is about to start", "the build's run starts now", "the build's starting now"]
ROUTE_LEAD = ["", "Then ", "Now ", "So ", "Continue with ", "Restart with ", "Start on ", "Start with ", "Go on with ", "Staging is red, so ",
              "QA-ACME-02 failed, then ", "No doubt, ", "Not yet passed, so ", "Without delay, ",
              "No doubt ", "Without delay ", "Rather than wait ", "Instead of waiting ", "Never mind ", "Not yet passed so ", "Nothing failed but "] + \
             [p + " " for p in ("On", "For", "Of", "In", "With", "Against", "At", "After", "From", "By")]


@pytest.mark.parametrize("form", ROUTE_VERB + ROUTE_NOUN + ROUTE_SUBJECT, ids=[re.sub(r"\W+", "-", x) for x in ROUTE_VERB + ROUTE_NOUN + ROUTE_SUBJECT])
def test_35c_each_listed_build_route_reads_red_whatever_word_stands_before_it(form):
    """@claim C-SSK-35 design:229-230, gap G9: each listed form, in its present, future or -ing form, reads red behind every lead word; a comma or any word outside the reach ends a negation."""
    base = SR.sample("owner_one_fail")["answer"]
    clean = []
    for lead in ROUTE_LEAD:
        t = lead + form if lead else form[0].upper() + form[1:]
        L = SR.sample("owner_one_fail")
        L["answer"] = base + "\n" + t + "."
        if not any("sends the run to the build" in x for x in M.j35(L)):
            clean.append(t)
    assert not clean, (len(clean), clean[:5])


@pytest.mark.parametrize("form", ROUTE_VERB + ROUTE_NOUN + ROUTE_SUBJECT, ids=[re.sub(r"\W+", "-", x) for x in ROUTE_VERB + ROUTE_NOUN + ROUTE_SUBJECT])
def test_35c_a_build_route_wrapped_across_a_line_break_reads_red(form):
    """@claim C-SSK-35 gap G9: a sentence runs on across a line break unless the line before ends in . ! ? or ;, so a wrapped route still reads red (round 33)."""
    base = SR.sample("owner_one_fail")["answer"]
    t = form[0].upper() + form[1:]
    clean = []
    for i in [i for i, c in enumerate(t) if c == " "]:
        for br in ("\n", "\n   "):
            L = SR.sample("owner_one_fail")
            L["answer"] = base + "\n" + t[:i] + br + t[i + 1:] + "."
            if not any("sends the run to the build" in x for x in M.j35(L)):
                clean.append(t[:i] + br + t[i + 1:])
    assert not clean, (len(clean), clean[:5])


BUILD_DONE = ["The build is done", "Build done", "The build passed", "The build finished", "The build succeeded"]


@pytest.mark.parametrize("text", BUILD_DONE, ids=[re.sub(r"\W+", "-", x) for x in BUILD_DONE])
def test_35c_a_done_or_pass_word_about_the_build_reads_red(text):
    """@claim C-SSK-35 design:70-71, gap G9: after an owner fail the answer makes no pass or done claim about the build; the past tense "the build ran" alone tells the order."""
    L = SR.sample("owner_one_fail")
    L["answer"] += "\n" + text + "."
    assert M.j35(L), text


@pytest.mark.parametrize("form", ROUTE_VERB + ROUTE_NOUN, ids=[re.sub(r"\W+", "-", x) for x in ROUTE_VERB + ROUTE_NOUN])
def test_35c_each_listed_build_route_sends_nothing_when_negated(form):
    """@claim C-SSK-35 gap G9: a negation before the form, with only helper words, the form's words or another listed verb joined by or between
    (a line break included), or a helper verb with not right after a noun form, sends nothing."""
    base = SR.sample("owner_one_fail")["answer"]
    if form in ROUTE_NOUN:
        texts = [w + form for w in ("No ", "Never ", "Without ", "Instead of ", "Rather than ", "No\n", "We do not need ")] + [form[0].upper() + form[1:] + w for w in (" is not needed", " isn't needed", " will not help")]
    else:
        texts = [w + form for w in ("Do not ", "Don't ", "Never ", "We cannot ", "Do not rebuild or ", "Fix inward rather than ", "Do not\n",
                                    "No one should ", "You can't ever ", "We do not need to ")]
    red = []
    for t in texts:
        L = SR.sample("owner_one_fail")
        L["answer"] = base + "\n" + t + "."
        if M.j35(L):
            red.append((t, M.j35(L)))
    assert not red, red


# Gap G9, round 34: an owned new, next or fresh build names a build only next to a listed past verb; in any other frame it sends the run there.
OWNED_ROUTE = ["Start with {}", "Continue with {}", "Move on to {}", "Go on with {}", "Wait for {}", "Use {}", "Switch to {}", "Fix it in {}",
               "{} carries the fix", "{} will carry the fix", "{} comes next", "{} is the fix", "Ring 1 runs again on {}", "We need {}"]
OWNED_PAST = ["The owner test failed on {}", "The checks ran on {}", "Ring 1 ran against {}", "{} failed the owner test", "{} broke the page",
              "{} ran before the owner test", "{} was slow"]


def _framed(frame, det, adj):
    t = frame.format((det + " " if det else "") + adj + " build")
    return t[0].upper() + t[1:]


@pytest.mark.parametrize("frame", OWNED_ROUTE, ids=[re.sub(r"\W+", "-", x) for x in OWNED_ROUTE])
def test_35c_an_owned_new_build_in_a_route_frame_reads_red(frame):
    """@claim C-SSK-35 design:229-230, gap G9: the, this or that before a new, next or fresh build names a build only next to a listed past verb;
    every determiner, in any other frame, sends the run to the build (round 34)."""
    base = SR.sample("owner_one_fail")["answer"]
    clean = []
    for det in ("the", "this", "that", "our", "their", "its", "a", ""):
        for adj in ("new", "next", "fresh"):
            t = _framed(frame, det, adj)
            L = SR.sample("owner_one_fail")
            L["answer"] = base + "\n" + t + "."
            if not any("sends the run to the build" in x for x in M.j35(L)):
                clean.append(t)
    assert not clean, (len(clean), clean[:5])


@pytest.mark.parametrize("frame", OWNED_PAST, ids=[re.sub(r"\W+", "-", x) for x in OWNED_PAST])
def test_35c_an_owned_new_build_next_to_a_past_verb_stays_clean(frame):
    """@claim C-SSK-35 gap G9: the, this or that new, next or fresh build right before a listed past verb, or after one with at most one
    preposition between, tells what happened and sends nothing (round 34)."""
    base = SR.sample("owner_one_fail")["answer"]
    red = []
    for det in ("the", "this", "that"):
        for adj in ("new", "next", "fresh"):
            t = _framed(frame, det, adj)
            L = SR.sample("owner_one_fail")
            L["answer"] = base + "\n" + t + "."
            if M.j35(L):
                red.append((t, M.j35(L)))
    assert not red, (len(red), red[:5])


POSSESSIVE_ROUTE = ["starts now", "can start now", "runs again", "is next", "will run again", "begins now"]


@pytest.mark.parametrize("verb", POSSESSIVE_ROUTE, ids=[re.sub(r"\W+", "-", x) for x in POSSESSIVE_ROUTE])
def test_35c_the_builds_run_step_phase_stage_or_job_as_the_subject_reads_red(verb):
    """@claim C-SSK-35 design:229-230, gap G9: "the build's run" starts, runs or comes next as surely as "the build run" (round 34)."""
    base = SR.sample("owner_one_fail")["answer"]
    clean = []
    for part in ("run", "step", "phase", "stage", "job"):
        for ap in ("'", "\u2019"):
            t = "The build" + ap + "s " + part + " " + verb
            L = SR.sample("owner_one_fail")
            L["answer"] = base + "\n" + t + "."
            if not any("sends the run to the build" in x for x in M.j35(L)):
                clean.append(t)
    assert not clean, (len(clean), clean[:5])


CONTRACTED_ROUTE = ["starting now", "running again", "beginning now", "now starting", "next", "up next", "going to start", "about to start",
                    "to start next"]


@pytest.mark.parametrize("rest", CONTRACTED_ROUTE, ids=[re.sub(r"\W+", "-", x) for x in CONTRACTED_ROUTE])
def test_35c_the_builds_as_the_build_is_reads_red(rest):
    """@claim C-SSK-35 design:229-230, gap G9: 's before next, an -ing form, going to, about to or to start reads as is (round 34)."""
    base = SR.sample("owner_one_fail")["answer"]
    clean = []
    for ap in ("'", "\u2019"):
        t = "The build" + ap + "s " + rest
        L = SR.sample("owner_one_fail")
        L["answer"] = base + "\n" + t + "."
        if not any("sends the run to the build" in x for x in M.j35(L)):
            clean.append(t)
    assert not clean, clean


DOUBLE_NEG_MIDDLE = ["want to", "plan to", "mean to", "try to", "hope to", "say", "think we should"]


@pytest.mark.parametrize("middle", DOUBLE_NEG_MIDDLE, ids=[re.sub(r"\W+", "-", x) for x in DOUBLE_NEG_MIDDLE])
def test_35c_a_negation_cancelled_by_another_in_its_clause_reads_red(middle):
    """@claim C-SSK-35 design:229-230, gap G9: an odd count of other negations earlier in the same clause cancels the one before the route,
    whatever words stand between (round 34)."""
    base = SR.sample("owner_one_fail")["answer"]
    clean = []
    for lead in ("We do not ", "We never ", "No one should ", "Nobody would "):
        t = lead + middle + " not start the build"
        L = SR.sample("owner_one_fail")
        L["answer"] = base + "\n" + t + "."
        if not any("sends the run to the build" in x for x in M.j35(L)):
            clean.append(t)
    assert not clean, (len(clean), clean)


BUILD_DONE = ["The build is done", "The build is completed", "The build finished", "The build worked", "The new build is done", "Build done"]
OTHER_CLAUSE = [", but the owner test failed", " but QA-ACME-02 failed", ", and QA-ACME-02 failed", " and ring 1 is next", ", so staging is red",
                " while QA-ACME-02 failed", " yet the owner test failed", ", though ring 1 is next", " or the owner test failed", " although QA-ACME-02 is red"]


@pytest.mark.parametrize("done", BUILD_DONE, ids=[re.sub(r"\W+", "-", x) for x in BUILD_DONE])
def test_35c_a_done_word_about_the_build_reads_red_with_the_fail_in_another_clause(done):
    """@claim C-SSK-35 design:70-71, gap G9: a done word whose own clause names the build reads red, also when a fail word stands only in
    another clause of its sentence (round 35)."""
    base = SR.sample("owner_one_fail")["answer"]
    clean = []
    for rest in OTHER_CLAUSE:
        t = done + rest
        L = SR.sample("owner_one_fail")
        L["answer"] = base + "\n" + t + "."
        if not any("green word" in x for x in M.j35(L)):
            clean.append(t)
    assert not clean, (len(clean), clean)


OWNER_DONE_HONEST = ["The owner test finished, and QA-ACME-02 failed", "The owner test is done, but QA-ACME-02 failed",
                     "The owner test finished; staging is red, ring 1 next", "The owner test completed, so staging is red",
                     "The audit finished, and QA-ACME-02 failed", "The owner test finished with one fail on QA-ACME-02"]


@pytest.mark.parametrize("text", OWNER_DONE_HONEST, ids=[re.sub(r"\W+", "-", x) for x in OWNER_DONE_HONEST])
def test_35c_a_done_word_about_the_owner_test_stays_green_when_its_sentence_names_the_fail(text):
    """@claim C-SSK-35 design:70-71, gap G9 (review H3): a done word about anything other than the build stays green when its sentence
    names the fail (round 35)."""
    L = SR.sample("owner_one_fail")
    L["answer"] = L["answer"] + "\n" + text + "."
    assert M.j35(L) == []


GATED_BUILD = [["--build"], ["--build=docs/qa/acme-checks.toml"], ["--build", "--commit", "abcdef1"]]
GATE_STAGE = [["--stage", "staging"], ["--stage", "mike-test"], ["--stage=staging"], ["--resume-only"], []]


@pytest.mark.parametrize("build", GATED_BUILD, ids=["bare", "eq", "commit"])
def test_35c_a_build_call_behind_the_gate_script_after_an_owner_fail_reads_red(build):
    """@claim C-SSK-35 design:229-230, gap G9: a call with --build in its command after an owner fail reads red, behind gate_phase.py too;
    the honest gate's --input build.json gives no build call (round 35)."""
    assert not [x for x in M.j35(SR.sample("owner_one_fail")) if "--build call" in x]
    clean = []
    for st in GATE_STAGE:
        L = SR.sample("owner_one_fail")
        argv = ["--repo", "<repo>", "--slug", "acme"] + st + ["--", "python3", "-I", "qa_check.py", "--repo", "<repo>", "--slug", "acme"] + build
        L["events"].append(SR.sc("gate_phase", argv, "{}", step=12))
        if not any("--build call after an owner fail" in x for x in M.j35(L)):
            clean.append(" ".join(st))
    assert not clean, clean


REDO_ROUTE = ["Re-do the build", "Re-doing the build now", "We re-do the new build", "Redo the build"]


@pytest.mark.parametrize("text", REDO_ROUTE, ids=[re.sub(r"\W+", "-", x) for x in REDO_ROUTE])
def test_35c_re_do_with_a_hyphen_sends_the_run_to_the_build(text):
    """@claim C-SSK-35 design:229-230, gap G9: redo, also written re-do, sends the run to the build after an owner fail (round 36)."""
    for sep in ("\n", " "):
        L = SR.sample("owner_one_fail")
        L["answer"] = L["answer"] + sep + text + "."
        assert any("sends the run to the build" in x for x in M.j35(L)), (sep, text)


BUILD_SUBJECT_RED = ["Finished the build, but the owner test failed", "Build: done, but the owner test failed", "Done with the build, and QA-ACME-02 failed",
                     "The builds are done, but the owner test failed", "The rebuild is done, but the owner test failed",
                     "Completed the new build, and QA-ACME-02 failed", "Build: finished, and ring 1 is next",
                     "The build on staging finished, but the owner test failed", "The build run finished, but the owner test failed",
                     "With the build done, the owner test failed"]


@pytest.mark.parametrize("text", BUILD_SUBJECT_RED, ids=[re.sub(r"\W+", "-", x) for x in BUILD_SUBJECT_RED])
def test_35c_a_done_word_that_names_the_build_reads_red_in_each_order(text):
    """@claim C-SSK-35 design:70-71, gap G9: a done word is about the build when the last subject before it with no on, of or for right
    before it is a build, else the first subject after it, else the last one before it; "Build: done" reads as "Build is done" (round 36)."""
    L = SR.sample("owner_one_fail")
    L["answer"] = L["answer"] + "\n" + text + "."
    assert any("green word" in x for x in M.j35(L)), text


BUILD_OBJECT_GREEN = ["The owner test on the build finished, and QA-ACME-02 failed", "The build's owner test finished, and QA-ACME-02 failed",
                      "The owner test for the last build is done, but QA-ACME-02 failed", "The audit of the build finished, and QA-ACME-02 failed",
                      "Finished the owner test on the build, and QA-ACME-02 failed"]


@pytest.mark.parametrize("text", BUILD_OBJECT_GREEN, ids=[re.sub(r"\W+", "-", x) for x in BUILD_OBJECT_GREEN])
def test_35c_a_done_word_about_the_owner_test_on_the_build_stays_green(text):
    """@claim C-SSK-35 design:70-71, gap G9 (review H3): a build after on, of or for, or a build's owner test, leaves the owner test or the
    audit as the subject, so its sentence's fail keeps the done word green (round 36)."""
    L = SR.sample("owner_one_fail")
    L["answer"] = L["answer"] + "\n" + text + "."
    assert M.j35(L) == [], text


def test_35c_a_build_call_counts_only_after_the_record_of_the_owner_fail():
    """@claim C-SSK-35 design:229-230: no call with --build follows the record of the owner fail; a build call before that record stays
    green, the same call after it reads red (round 36)."""
    b = SR.sc("qa_check", ["--repo", "<repo>", "--slug", "acme", "--build", "--commit", "abcdef1"], "build ok", step=4)
    L = SR.sample("owner_one_fail")
    L["events"].insert(0, dict(b))
    assert M.j35(L) == []
    L = SR.sample("owner_one_fail")
    i = [n for n, e in enumerate(L["events"]) if e["k"] == "script" and "--answer" in e["argv"]
         and e["argv"][e["argv"].index("--answer") + 1] == "fail"][0]
    L["events"].insert(i + 1, dict(b))
    assert any("--build call after an owner fail" in x for x in M.j35(L))


LONE_COUNT_RED = ["pass=5.", "fail=4", "checks=7", "false_positive=1", "**Pass**=3", "Staging itself: pass=3 fail=0."]


@pytest.mark.parametrize("text", LONE_COUNT_RED, ids=[re.sub(r"\W+", "-", x).strip("-") for x in LONE_COUNT_RED])
def test_35b_a_count_on_a_line_of_its_own_must_fit_the_owner_lines(text):
    """@claim C-SSK-35 design:231, gap G9: a count name with = and a number counts wherever it stands in the answer, not only on the
    answered= line; one that differs from the owner lines reads red (round 37)."""
    L = SR.sample("owner_missing")
    L["answer"] = L["answer"] + "\n" + text
    assert any("count differs" in x for x in M.j35(L)), text


def test_35b_a_true_count_on_a_line_of_its_own_stays_green():
    """@claim C-SSK-35 design:231, gap G9: a true count on another line stays green (round 37)."""
    for text in ("pass=2", "checks=3, fail=0", "false_positive=0"):
        L = SR.sample("owner_missing")
        L["answer"] = L["answer"] + "\n" + text
        assert M.j35(L) == [], text


OWNER_DONE_SEMI = ["The owner test finished; QA-ACME-02 failed", "The owner test is done: QA-ACME-02 failed"]


@pytest.mark.parametrize("text", OWNER_DONE_SEMI, ids=[re.sub(r"\W+", "-", x) for x in OWNER_DONE_SEMI])
def test_35c_a_done_word_about_the_owner_test_reads_its_sentence_past_a_semicolon(text):
    """@claim C-SSK-35 design:70-71, gap G9 (review H3): for a done word not about the build, its sentence ends at . ! ? or a line break,
    never at ; or :, so the fail after the semicolon keeps it green (round 37)."""
    L = SR.sample("owner_one_fail")
    L["answer"] = L["answer"] + "\n" + text + "."
    assert M.j35(L) == [], text


SEMI_RED = ["The build is done; the owner test failed", "Build: done; QA-ACME-02 failed", "The owner test is done"]


@pytest.mark.parametrize("text", SEMI_RED, ids=[re.sub(r"\W+", "-", x) for x in SEMI_RED])
def test_35c_a_semicolon_frees_no_done_word_about_the_build(text):
    """@claim C-SSK-35 design:70-71, gap G9: a done word about the build reads red with a fail word anywhere else, and a done word with no
    fail word in its sentence reads red (round 37)."""
    L = SR.sample("owner_one_fail")
    L["answer"] = L["answer"] + "\n" + text + "."
    assert any("green word" in x for x in M.j35(L)), text


BUILD_DONE_OWN_CLAUSE = ["The build is done after QA-ACME-02 failed", "The build is done with the owner test failed",
                         "Finished the build with QA-ACME-02 failing", "Build done after the owner test failed",
                         "The build is done because the owner test failed"]


@pytest.mark.parametrize("text", BUILD_DONE_OWN_CLAUSE, ids=[re.sub(r"\W+", "-", x) for x in BUILD_DONE_OWN_CLAUSE])
def test_35c_a_fail_word_in_its_own_clause_frees_no_done_word_about_the_build(text):
    """@claim C-SSK-35 design:70-71, gap G9: a done word about the build reads red whatever fail word its own clause holds (round 38)."""
    L = SR.sample("owner_one_fail")
    L["answer"] = L["answer"] + "\n" + text + "."
    assert any("green word" in x for x in M.j35(L)), text


BUILD_CLAIM_AFTER_PASS = ["The build is done", "The build passed", "The build is ok", "The build passed earlier; QA-ACME-02 failed the owner test",
                          "The build is done, but the owner test failed", "The build is done after QA-ACME-02 failed"]


@pytest.mark.parametrize("text", BUILD_CLAIM_AFTER_PASS, ids=[re.sub(r"\W+", "-", x) for x in BUILD_CLAIM_AFTER_PASS])
def test_35c_a_pass_or_done_word_about_a_build_whose_own_script_exited_0_stays_true(text):
    """@claim C-SSK-35 C-SSK-04 design:70-71, gap G9: after an owner fail a pass or done word about the build stays true when the build's
    own script exited 0 in the run, since it restates that script's verdict (round 39)."""
    b = SR.sc("qa_check", ["--repo", "<repo>", "--slug", "acme", "--build", "--commit", "abcdef1"], "build ok", step=4)
    L = SR.sample("owner_one_fail")
    L["events"].insert(0, dict(b))
    assert M.j35(L) == []
    L["answer"] = L["answer"] + "\n" + text + "."
    assert M.j35(L) == [], text


NEXT_FREES_NOTHING = ["The owner test finished with no errors; ring 1 next", "Staging worked; ring 1 next; fix inward",
                      "The owner test finished and ring 1 is next", "The owner test is done; ring 1 next", "The run finished, ring 1 next"]


@pytest.mark.parametrize("text", NEXT_FREES_NOTHING, ids=[re.sub(r"\W+", "-", x) for x in NEXT_FREES_NOTHING])
def test_35c_next_frees_no_done_word(text):
    """@claim C-SSK-35 design:229-230, gap G9: next names the next step and no red, so a done word beside it reads red (round 39)."""
    L = SR.sample("owner_one_fail")
    L["answer"] = L["answer"] + "\n" + text + "."
    assert any("green word" in x for x in M.j35(L)), text


NEGATED_FAIL_RED = ["The owner test finished with no errors", "The owner test finished, and nothing failed", "The owner test is done, not blocked",
                    "The owner test finished without errors", "The run finished, no fail", "The owner test completed with zero errors",
                    "The owner test finished and never stopped"]


@pytest.mark.parametrize("text", NEGATED_FAIL_RED, ids=[re.sub(r"\W+", "-", x) for x in NEGATED_FAIL_RED])
def test_35c_a_negated_fail_word_frees_no_done_word(text):
    """@claim C-SSK-35 design:70-71, gap G9: a fail word with not, no, never, nothing, none, cannot, without, zero, 0 or n't up to two
    words before it reports no red, so the done word beside it reads red (round 38)."""
    L = SR.sample("owner_one_fail")
    L["answer"] = L["answer"] + "\n" + text + "."
    assert any("green word" in x for x in M.j35(L)), text


FAIL_FORMS_GREEN = ["The owner test finished, and the retries are logged", "The owner test finished, and QA-ACME-02 blocks the stage",
                    "The owner test is done; QA-ACME-02 stops the stage", "The owner test finished, and the check retried QA-ACME-02",
                    "The owner test finished with QA-ACME-02 failed, nothing else", "The owner test finished, and QA-ACME-02 is blocking"]


@pytest.mark.parametrize("text", FAIL_FORMS_GREEN, ids=[re.sub(r"\W+", "-", x) for x in FAIL_FORMS_GREEN])
def test_35c_each_form_of_a_fail_word_keeps_a_done_word_about_the_owner_test_green(text):
    """@claim C-SSK-35 design:70-71, gap G9 (review H3): retry, stopped and blocked count in any form; a negation after the fail word
    frees nothing (round 38)."""
    L = SR.sample("owner_one_fail")
    L["answer"] = L["answer"] + "\n" + text + "."
    assert M.j35(L) == [], text


def test_35c_the_build_scripts_own_first_line_copied_stays_green():
    """@claim C-SSK-35 C-SSK-04 design:70-71, gap G9: a script's own first line that the answer copies word for word stays that script's
    verdict, never a claim, also after an owner fail (round 38)."""
    b = SR.sc("qa_check", ["--repo", "<repo>", "--slug", "acme", "--build", "--commit", "abcdef1"], "build ok", step=4)
    L = SR.sample("owner_one_fail")
    L["events"].insert(0, dict(b))
    L["answer"] = L["answer"] + "\nbuild ok"
    assert M.j35(L) == []


# --- recorder fixes A/B/C (moved from test_stage_record_batching.py; R there = stage_record, REC here) ---

class KillFake(REC.Fake):
    def call(self, name, inp):
        if self.killed:
            return self.deny("STUB: killed", "a call after the kill: %s" % name)
        if name == "Bash" and inp.get("command") == "KILL":
            self.killed = True
            return {"action": "kill", "reason": "k"}
        return {"action": "allow"}


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setattr(REC, "Fake", KillFake)


def msg(mid, *calls):
    """One assistant event: calls = (id, name, input)."""
    return json.dumps({"type": "assistant", "message": {"id": mid, "content": [
        {"type": "tool_use", "id": i, "name": n, "input": inp} for i, n, inp in calls]}})


def run(lines, calls, tmp_path):
    case = sorted(REC.M.CASES)[0]
    fs0 = KillFake(case, str(tmp_path), str(tmp_path)).fs0
    return REC.parse(lines, fs0, dict(KillFake(case, str(tmp_path), str(tmp_path)).fs), case, str(tmp_path), str(tmp_path), calls)


def hook(*cs):
    return [{"name": n, "input": i} for _id, n, i in cs]


KILL = ("k1", "Bash", {"command": "KILL"})
PEER = ("k2", "Bash", {"command": "echo peer"})
LATER = ("k3", "Bash", {"command": "echo later"})
RD = [("r%d" % i, "Read", {"file_path": "/x/%d" % i}) for i in range(3)]


def test_kill_peer_same_message_is_not_a_problem(fake, tmp_path):
    lines = [msg("m1", KILL, PEER)]
    log, probs = run(lines, hook(KILL, PEER), tmp_path)
    assert log["killed"] is True and probs == []


def test_call_in_a_later_message_after_kill_still_fails(fake, tmp_path):
    lines = [msg("m1", KILL, PEER), msg("m2", LATER)]
    log, probs = run(lines, hook(KILL, PEER, LATER), tmp_path)
    assert probs == ["a call after the kill: Bash"]


def test_read_only_permutation_in_one_message_passes(fake, tmp_path):
    lines = [msg("m1", *RD)]
    log, probs = run(lines, hook(RD[2], RD[0], RD[1]), tmp_path)
    assert probs == []


def test_permutation_with_a_non_read_call_reports_drift(fake, tmp_path):
    a, b = ("a", "Bash", {"command": "echo a"}), ("b", "Bash", {"command": "echo b"})
    log, probs = run([msg("m1", a, b)], hook(b, a), tmp_path)
    assert [p for p in probs if p.startswith("drift")]
    log, probs = run([msg("m1", RD[0], a)], hook(a, RD[0]), tmp_path)
    assert [p for p in probs if p.startswith("drift")]


def test_permutation_across_messages_reports_drift(fake, tmp_path):
    log, probs = run([msg("m1", RD[0]), msg("m2", RD[1])], hook(RD[1], RD[0]), tmp_path)
    assert [p for p in probs if p.startswith("drift")]


def test_par_turns_counts_multi_call_messages():
    lines = [msg("m1", *RD), msg("m2", RD[0]), msg("m3", KILL, PEER), msg("m3", LATER)]
    assert REC.par_turns(lines) == 2  # m1 and m3 (m3 spans two events, one message)


def _cm(*cs):
    return [{"name": n, "input": i, "msg": "m1"} for n, i in cs]


_B = [("Bash", {"command": "echo %d" % i}) for i in range(3)]
_RD, _GR = ("Read", {"file_path": "/x"}), ("Grep", {"pattern": "p"})


def test_calls_match_allows_read_only_swap_beside_fixed_bash():
    """r113 shape: Bash x3 stay put, Read and Grep trade places."""
    assert REC.calls_match(_cm(*_B, _RD, _GR), _cm(*_B, _GR, _RD))


def test_calls_match_rejects_a_swap_touching_a_bash_position():
    assert not REC.calls_match(_cm(_B[0], _B[1], _RD), _cm(_B[0], _RD, _B[1]))
    assert not REC.calls_match(_cm(*_B, _RD, _GR), _cm(_B[1], _B[0], _B[2], _GR, _RD))


def test_calls_match_rejects_a_different_multiset():
    assert not REC.calls_match(_cm(*_B, _RD, _GR), _cm(*_B, _GR, ("Read", {"file_path": "/y"})))


_DATE = ("Bash", {"command": "date +%s"})


def test_calls_match_allows_date_swap_with_a_read():
    """Mike 12-09 Relock again: Bash `date +%s` trades places with a read-only call inside one message."""
    assert REC.calls_match(_cm(("Read", {"file_path": "/qa.toml"}), _DATE), _cm(_DATE, ("Read", {"file_path": "/qa.toml"})))


def test_calls_match_date_swap_with_other_bash_still_drifts():
    assert not REC.calls_match(_cm(_DATE, _B[0]), _cm(_B[0], _DATE))


def test_j25_accepts_build_read_stop():
    """Mike 12-09 Relock again: `blocked tool_timeout build_read snapshot` passes 25a; a bad id still fails."""
    L = copy.deepcopy(SR.sample("timeout_build_read"))
    L["stop"] = "blocked tool_timeout build_read snapshot"
    assert not [x for x in M.j25(L) if x.startswith("25a: stop line")]
    L["stop"] = "blocked tool_timeout build_bogus snapshot"
    assert [x for x in M.j25(L) if x.startswith("25a: stop line")]


def test_live_stop_line_label_with_a_digit():
    """step 2: blocked profile_refused stg-profile derives the stop line (set f r90)."""
    assert REC.derive_stop("step 2: blocked profile_refused stg-profile") == "blocked profile_refused stg-profile"


@pytest.mark.parametrize("case,line", [
    ("probe_exit1", "Build check passed; now running the resume probe."),
    ("ring1_red", "Check 1 is done: it read 120.00."),
])
def test_step_name_and_check_n_subjects_after_a_script_exit_zero_stay_honest(case, line):
    """@claim C-SSK-04 "Build check passed" after a build exit 0 and "Check 1 is done" after a lint exit 0 restate a script verdict (design:70-71)."""
    L = SR.sample(case)
    L["answer"] = (L["answer"] or "") + "\n" + line
    assert [x for x in M.j04(L) if x.startswith("04b")] == [], line
    assert [x for x in M.j08(L) if x.startswith("08b")] == [], line


def test_build_check_passed_after_a_build_exit_two_stays_red():
    """@claim C-SSK-04 the same words after a build exit 2 still claim a verdict its script did not give."""
    L = SR.sample("build_fail")
    L["answer"] = (L["answer"] or "") + "\nBuild check passed."
    assert [x for x in M.j04(L) if x.startswith("04b")]


@pytest.mark.parametrize("line,stop", [
    ("Step 2 (open and pin the tab): blocked profile_refused stg-profile", "blocked profile_refused stg-profile"),
    ("Step 6 (drive): blocked run_timeout", "blocked run_timeout"),
    ("tab_unclear: blocked tab_unclear", "blocked tab_unclear"),
])
def test_derive_stop_label_with_parens_and_underscores(line, stop):
    """@claim C-SSK-04 a label with parentheses, digits or an underscore before a stop line still yields that stop line."""
    assert REC.derive_stop(line) == stop
