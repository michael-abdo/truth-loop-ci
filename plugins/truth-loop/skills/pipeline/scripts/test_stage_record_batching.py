"""Recorder fixes (A kill peers, B read-only reorder, C par_turns): offline, no model, no live run.

parse() runs over small synthetic stream-json transcripts. A subclass of Fake kills at a Bash call with the command "KILL",
so the tests need no scratch world.
"""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage_record as R  # noqa: E402


class KillFake(R.Fake):
    def call(self, name, inp):
        if self.killed:
            return self.deny("STUB: killed", "a call after the kill: %s" % name)
        if name == "Bash" and inp.get("command") == "KILL":
            self.killed = True
            return {"action": "kill", "reason": "k"}
        return {"action": "allow"}


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setattr(R, "Fake", KillFake)


def msg(mid, *calls):
    """One assistant event: calls = (id, name, input)."""
    return json.dumps({"type": "assistant", "message": {"id": mid, "content": [
        {"type": "tool_use", "id": i, "name": n, "input": inp} for i, n, inp in calls]}})


def run(lines, calls, tmp_path):
    case = sorted(R.M.CASES)[0]
    fs0 = KillFake(case, str(tmp_path), str(tmp_path)).fs0
    return R.parse(lines, fs0, dict(KillFake(case, str(tmp_path), str(tmp_path)).fs), case, str(tmp_path), str(tmp_path), calls)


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
    assert R.par_turns(lines) == 2  # m1 and m3 (m3 spans two events, one message)
