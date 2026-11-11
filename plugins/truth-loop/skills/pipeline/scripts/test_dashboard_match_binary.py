"""Tests for the checker's binary probe: claims C-DASH-03 k and C-DASH-06 j (truth-loop v2, round 3).

Claims: docs/specs/dashboard-match-claims.md, section 0.1 and loophole 44. The probe is exactly the bytes at
offsets 0 through 8191 (`data[:8192]`): a NUL at offset 8191 makes a file binary, a NUL at offset 8192 or
later does not, and a file that passes the probe is read, hashed and parsed whole, the later NUL included.
The checker probes the spec (exit 2 `spec_binary`) and the pinned record (not usable: `PULL_MISSING`, no
hash comparison). The writer's half of loophole 44 (C-DASH-10 k) is tested with the writer.

Fixtures: fixtures/known-bad/C-DASH-03.binary.json and C-DASH-06.binary.json, each holding the sub-list
`binary_probe` (section 5): every entry names the file that holds the NUL, its byte offset, the script and
that script's verdict. The test builds the bytes itself, asserts the NUL's offset and its own `data[:8192]`
answer before the run, and first runs a same-size twin (the NUL turned into `x`) that must give the
baseline verdict, so no case can read red for its size, its padding or the extra "note" key. Every test
also checks the whole sub-list against the claim (each offset present, the verdict each offset implies), so
dropping the 8191 entry or softening a verdict reads red. No variant pass: a variant moves every offset.

Evidence floor (claims §0.8): the helpers come from test_dashboard_match.py by explicit import (never a test
function), so every run is a separate `python3 -I` process with a PATH-only env, its stdout compared as one
whole object, inside the read-only oracle that hashes every path under tmp_path before and after.

Status today: GREEN on dashboard_match.py as it stands (it probes `data[:8192]`); RED under a probe of 8191
or 8193 bytes (the two mutants round 2 let live) and under the other faults each entry's `kills` names.
"""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_dashboard_match import (  # noqa: E402  explicit names only; `baseline` is re-exported as a fixture
    G_NOW, G_PULL, G_PULL_BYTES, G_SPEC_TEXT, assert_baseline, assert_case, baseline, case_ids, fill_hash,
    fixture, materialize, run_checked, sha256)

__all__ = ["baseline"]  # the checker's session baseline, used here as a fixture

PROBE = 8192  # claims 0.1: the probe is data[:8192]; this oracle never reads the script's constant
NOTE_HEAD = '{"note": "'  # C-DASH-03 k: a "note" string placed first, its text starting at byte 10
SPEC_LINE = 17  # C-DASH-06 j: G_spec line 17, `- Trends.` (claims 0.7)
RECORD_OFFSETS = [10, 4000, 8191, 8192, 9000]  # C-DASH-03 k, each re-pinned
RECORD_STALE_OFFSETS = [8191, 8192]  # the same bytes under G_pull's own pin: 0.1's "no hash comparison" observable
SPEC_OFFSETS = [4000, 8191, 8192, 9000]  # C-DASH-06 j
RECORD_FX = fixture("C-DASH-03.binary")
SPEC_FX = fixture("C-DASH-06.binary")
PIN_MISSING = [{"file": "spec", "line": 2, "requirement": None, "code": "PULL_MISSING", "detail": "<pull>"}]
PIN_DRIFT = [{"file": "spec", "line": 2, "requirement": None, "code": "PULL_HASH_DRIFT", "detail": "pinned <PIN> actual <ACT>"}]
NOT_JSON = [{"file": "pull", "line": None, "requirement": None, "code": "PULL_INVALID", "detail": "not_json"}]


# ---- the bytes the claims fix, built here (never read from a file the script could also read) --------------
def note_record_text(offset, ch):
    """G_pull with a top-level "note" string placed first: `x` repeated, then `ch`, then `x`, the rest of
    G_pull after it, so `ch` sits at byte `offset` of the file (C-DASH-03 k). ch NUL = the case, "x" = its twin."""
    pad = offset - len(NOTE_HEAD)
    assert pad >= 0, f"offset {offset} lies before the note's text"
    return NOTE_HEAD + "x" * pad + ch + 'x", ' + json.dumps(G_PULL)[1:] + "\n"


def spec_prefix_bytes():
    """Bytes of G_spec before line 17: lines 1-16 and their LFs (<H> is 64 hex digits whatever the hash)."""
    lines = fill_hash(G_SPEC_TEXT, "0" * 64).split("\n")
    return len(("\n".join(lines[:SPEC_LINE - 1]) + "\n").encode("utf-8"))


def padded_line(offset, ch):
    """G_spec line 17 → `- ` then `x` repeated, then `ch`, then `x.`, with `ch` at byte `offset` (C-DASH-06 j)."""
    pad = offset - spec_prefix_bytes() - 2
    assert pad >= 0, f"offset {offset} lies before line {SPEC_LINE}"
    return "- " + "x" * pad + ch + "x."


def record_case(e, ch):
    """The checker run entry e names (ch NUL), or its twin (ch "x", re-pinned: the §0.7 verdict expected)."""
    text = note_record_text(e["offset"], ch)
    if ch == "x":
        return {"name": e["name"] + "_twin", "pull_text": text, "repin": True, "argv_extra": e["argv_extra"],
                "expect_exit": 0, "expect_findings": [], "expect_formulas": 2}
    return dict(e, pull_text=text)


def spec_case(e, ch):
    """The checker run entry e names (ch NUL in line 17), or its twin (ch "x": the §0.7 verdict expected)."""
    edits = [{"line": SPEC_LINE, "text": padded_line(e["offset"], ch)}]
    if ch == "x":
        return {"name": e["name"] + "_twin", "spec_edits": edits, "argv_extra": e["argv_extra"],
                "expect_exit": 0, "expect_findings": [], "expect_formulas": 2}
    return dict(e, spec_edits=edits)


def materialize_in(tmp_path, sub, case):
    root = tmp_path / sub
    root.mkdir()
    return materialize(root, case)


def assert_layout(data, twin, offset):
    """Before any run: the NUL sits at exactly `offset`, it is the file's only NUL, bytes follow it, and the
    twin is the same file with that one byte turned into `x` (so the twin's verdict isolates the NUL)."""
    assert data[offset:offset + 1] == b"\0" and data.count(b"\0") == 1, (offset, data.find(b"\0"), data.count(b"\0"))
    assert offset < len(data) - 1, "bytes must follow the NUL: a NUL on the last byte cannot tell a window from the whole file"
    assert len(twin) == len(data) and b"\0" not in twin, (len(twin), len(data))
    assert [i for i, (a, b) in enumerate(zip(data, twin)) if a != b] == [offset] and twin[offset:offset + 1] == b"x"


# ---- section 5 discipline over the whole sub-list, asserted inside every test that reads it --------------
def check_sublist(fx, claim, file, offsets, stale):
    """Every offset the claim names is present (a dropped 8191 entry cannot leave the rest green), every entry
    is a checker run on its fixture bytes alone, and `binary` is this test's own data[:8192] rule."""
    entries = fx["binary_probe"]
    assert fx["claim"] == claim and fx["cases"] == [], (fx.get("claim"), claim)
    names = [e["name"] for e in entries]
    assert len(names) == len(set(names)), names
    assert sorted(e["offset"] for e in entries if e["repin"]) == sorted(offsets), "the claim's offsets, each one present"
    assert sorted(e["offset"] for e in entries if not e["repin"]) == sorted(stale), "the stale-pin entries"
    for e in entries:
        assert e["script"] == "dashboard_match.py" and e["file"] == file, e["name"]
        assert e["variant"] is False and e["expect_bytes"] == "identical", e["name"]
        assert e["binary"] is (e["offset"] < PROBE), (e["name"], e["offset"])
        assert e["argv_extra"] == ["--now", G_NOW], e["name"]
        if e["expect_exit"] == 0:  # the exit / findings / formulas cross-check of C-DASH-06 i, on this sub-list
            assert e.get("expect_findings", []) == [] and e["expect_formulas"] >= 1, e["name"]
        elif e["expect_exit"] == 1:
            assert e["expect_findings"], e["name"]
        else:
            assert e["expect_exit"] == 2 and e["expect_error_prefix"], e["name"]
    return entries


def check_record_sublist():
    """C-DASH-03 k's verdict per offset: binary → PULL_MISSING with no hash; past the probe → not_json with
    the hash, or PULL_HASH_DRIFT under the stale pin; exit 1, formulas 0, pulled_at null, sources [] in all."""
    for e in check_sublist(RECORD_FX, "C-DASH-03", "pull", RECORD_OFFSETS, RECORD_STALE_OFFSETS):
        want = PIN_MISSING if e["binary"] else (NOT_JSON if e["repin"] else PIN_DRIFT)
        assert e["expect_findings"] == want, (e["name"], e["expect_findings"])
        assert (e["expect_exit"], e["expect_formulas"], e["expect_pulled_at"], e["expect_sources"]) == (1, 0, None, []), e["name"]
        assert e["expect_pull"] == "resolved" and e["expect_pull_sha256"] == (None if e["binary"] else "actual"), e["name"]
        assert e["expect_error_prefix"] is None, e["name"]


def check_spec_sublist():
    """C-DASH-06 j's verdict per offset: binary → exit 2 spec_binary; past the probe → exit 0, formulas 2."""
    for e in check_sublist(SPEC_FX, "C-DASH-06", "spec", SPEC_OFFSETS, []):
        assert e["line"] == SPEC_LINE, e["name"]
        if e["binary"]:
            assert e["expect_exit"] == 2 and e["expect_error_prefix"] == "spec_binary", e["name"]
            assert "expect_findings" not in e and "expect_formulas" not in e, e["name"]
        else:
            assert (e["expect_exit"], e["expect_formulas"], e["expect_findings"]) == (0, 2, []), e["name"]
            assert e["expect_error_prefix"] is None, e["name"]


# ---- C-DASH-03 k: the pinned record's probe ----------------------------------------------------------------
@pytest.mark.parametrize("entry", RECORD_FX["binary_probe"], ids=case_ids)
def test_c_dash_03_record_binary_probe_is_exactly_the_first_8192_bytes(baseline, tmp_path, entry):
    """@claim C-DASH-03 — k: G_pull with a "note" placed first whose NUL sits at byte 10, 4000 or 8191,
    re-pinned → not usable: [PULL_MISSING line 2 detail <resolved path>], pull = the resolved path,
    pull_sha256 null, pulled_at null, sources [], formulas 0, exit 1, the hash never compared (under G_pull's
    stale pin too: PULL_MISSING alone, no PULL_HASH_DRIFT). The NUL at byte 8192 or 9000 → read whole:
    pull_sha256 = the test's hash of those bytes, NUL included, and [PULL_INVALID not_json] on the resolved
    pull path (under the stale pin: PULL_HASH_DRIFT with the test's two hashes, stage V not run). The
    same-size twin (NUL → x, re-pinned) is green first: an extra key is no finding (C-DASH-01 B_o)."""
    assert_baseline(baseline)
    check_record_sublist()
    e = entry
    twin_case, case = record_case(e, "x"), record_case(e, "\0")
    trun = materialize_in(tmp_path, "twin", twin_case)
    run = materialize_in(tmp_path, "case", case)
    data = run["rec_bytes"]
    assert_layout(data, trun["rec_bytes"], e["offset"])
    assert run["pull_path"].read_bytes() == data and (b"\0" in data[:PROBE]) is e["binary"], e["name"]
    assert run["pin_hash"] == (sha256(data) if e["repin"] else sha256(G_PULL_BYTES)), "the pin names the bytes the entry says"
    assert (run["pin_hash"] == sha256(data)) is e["repin"], "precondition: a stale pin names other bytes"
    assert_case(run_checked(tmp_path, trun["argv"], trun["cwd"]), trun, twin_case)  # the twin: the §0.7 verdict
    p = run_checked(tmp_path, run["argv"], run["cwd"])
    obj = assert_case(p, run, case)
    assert obj["pull"] == run["resolved_pull"], obj["pull"]
    if e["binary"]:
        assert obj["pull_sha256"] is None, obj["pull_sha256"]  # not usable: no hash reported
        assert [f["code"] for f in obj["findings"]] == ["PULL_MISSING"], obj["findings"]  # and none compared
    else:
        assert obj["pull_sha256"] == sha256(data), obj["pull_sha256"]  # hashed whole, the later NUL included


# ---- C-DASH-06 j: the spec's probe -----------------------------------------------------------------------
@pytest.mark.parametrize("entry", SPEC_FX["binary_probe"], ids=case_ids)
def test_c_dash_06_spec_binary_probe_is_exactly_the_first_8192_bytes(baseline, tmp_path, entry):
    """@claim C-DASH-06 — j: G_spec line 17 → `- ` then x repeated, a NUL, then `x.`, the NUL at byte 4000 or
    8191 → exit 2 `spec_binary`, exactly the three keys and nothing else on stdout; the NUL at byte 8192 or
    9000 → not binary: the baseline verdict, exit 0, formulas 2, findings [], spec_sha256 = the test's hash
    of the raw bytes, NUL included. The offset and the one changed line are asserted before the run; the
    same-size twin (NUL → x) is green first."""
    assert_baseline(baseline)
    check_spec_sublist()
    e = entry
    twin_case, case = spec_case(e, "x"), spec_case(e, "\0")
    trun = materialize_in(tmp_path, "twin", twin_case)
    run = materialize_in(tmp_path, "case", case)
    data = run["spec_bytes"]
    assert_layout(data, trun["spec_bytes"], e["offset"])
    assert run["spec_path"].read_bytes() == data and (b"\0" in data[:PROBE]) is e["binary"], e["name"]
    lines = data.split(b"\n")
    g = fill_hash(G_SPEC_TEXT, run["pin_hash"]).encode("utf-8").split(b"\n")
    assert lines[:SPEC_LINE - 1] + lines[SPEC_LINE:] == g[:SPEC_LINE - 1] + g[SPEC_LINE:], "one change only: line 17"
    line = lines[SPEC_LINE - 1]
    assert line.startswith(b"- x") and line.endswith(b"x.") and set(line[2:-2]) <= {ord("x"), 0}, line[:40]
    assert_case(run_checked(tmp_path, trun["argv"], trun["cwd"]), trun, twin_case)  # the twin: the §0.7 verdict
    p = run_checked(tmp_path, run["argv"], run["cwd"])
    obj = assert_case(p, run, case)
    if e["binary"]:
        assert obj == {"ok": False, "exit": 2, "error": obj["error"]}, obj
        assert obj["error"].startswith("spec_binary: ") and obj["error"] != "spec_binary: ", obj["error"]
        assert p.stdout.decode("utf-8", "replace").count("{") == 1, p.stdout[:300]
    else:
        assert obj["spec_sha256"] == sha256(data) and obj["formulas"] == 2 and obj["findings"] == [], obj
