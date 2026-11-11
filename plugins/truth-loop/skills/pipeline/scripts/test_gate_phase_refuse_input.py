"""Round-3 tests, refuse-input lane: C-GATE-01, C-GATE-02, C-GATE-03 and C-GATE-24 against gate-phase spec revision 2.

Claims: docs/specs/gate-phase-claims.md, "Round 3" and 0.6 "Round-3 rule". The cases this lane adds sit at
fixtures/known-bad/C-GATE-<nn>.refuse-input.json. The locked tests, fixtures and helpers of test_gate_phase.py stay
untouched; this file imports them from there and never copies them.

What this file adds, by claim:
- C-GATE-01: the revision-2 refusal set (stage suffix misuse, `--repo` not a directory, `--force` or `--timeout`
  beside `--inspection`, `--resume-only` beside anything but the common flags, `--pin-input` outside checker mode,
  inspection flags in checker mode) and its known-good rows (the widened stage pattern, the resume-only shape).
- C-GATE-02: the R-GATE-05 token order seen from the input set: `input_missing` comes first, ahead of a broken
  ledger, a same-model pair and an unreadable report, in every mode.
- C-GATE-03: driver words after the first `--` (a second `--`, the revision-2 flags, the help flags) are the checker's.
- C-GATE-24: (e), the resume-only shape from anywhere, and a ledger named through the environment, which the driver
  must ignore.
- All four: the revision-2 key set over every locked non-refusal case and sequence of these claims. Each runs again
  with `assert_k13` (K13 = the locked twelve keys + `mode`; a checker object with `name`) in place of `assert_k12`,
  so the claim keeps a carrier once the build turns the locked K12 assertions red by design (claims header,
  "Superseded LOCKED assertions"). Every other assertion of the locked case stands as written.

Evidence floor (claims 0.6), through the locked harness: each driver run is its own `[sys.executable, "-I", SCRIPT,
...]` subprocess; the exit code, the stdout object parsed whole, the jsonl bytes and the sqlite gate table are read
back by the test; expected hashes, rows and resume answers come from the fixture bytes and from `ledger.py` run as
its own subprocess. Nothing here imports the driver or ledger.py.

Colour today (the driver still implements revision 1): every refusal case is GREEN except (k); every case that
compares the whole stdout object is RED on the key set (`mode`, `checker.name`), and its fixture note (`today`,
`red_reason`) names any behaviour beyond the key set the build must also change. GREEN cases prove their teeth on
faults planted in a copy of the driver through GATE_PHASE_SCRIPT, as in round 2.
"""
import json
import os

import pytest

import test_gate_phase as base  # the locked module beside this file: its helpers, never its tests by name
from test_gate_phase import plugin_ledger_untouched  # noqa: F401  suite-wide guard: the plugin's own ledger never changes

LANE = "refuse-input"
K13 = base.K12 | {"mode"}
CHECKER_KEYS_R2 = base.CHECKER_KEYS | {"name"}
MODES = ("checker", "inspection", "resume-only")
LOCKED_ASSERT_K12 = base.assert_k12
LOCKED_CHECKER_SHAPE = base.assert_checker_shape


# ---- this lane's descriptors (claims §5, round-3 fixture notes) -------------------------------------------------
def lane_fixture(cid):
    with open(os.path.join(base.FIX, f"{cid}.{LANE}.json"), encoding="utf-8") as f:
        return json.load(f)


def lane_cases(cid, refusals):
    return [c for c in lane_fixture(cid)["cases"] if bool(c["expect"].get("stdout_empty")) is refusals]


def locked_cases(cid):
    """The locked descriptor's non-refusal cases: a refusal prints no object, so the key set never reaches it."""
    return [c for c in base.cases(cid) if not c["expect"].get("stdout_empty")]


@pytest.fixture
def site(tmp_path):
    return base.Site(tmp_path)


# ---- the revision-2 key set (claims 0.3, 0.6 "Round-3 rule", §5 `assert_k13`) -----------------------------------
def assert_k13(obj, with_error, mode):
    """Exactly K13 (+ `error` on an error object), `mode` = the mode the command line selected, `exit` by R-GATE-05
    (0 for a pass, a skip or a resume answer, 1 for a fail row, 2 for an error object), and every value rule the
    locked assert_k12 holds for the other twelve keys (run on the object minus `mode`)."""
    assert mode in MODES, mode
    expected = K13 | ({"error"} if with_error else set())
    assert set(obj) == expected, ("K13 key set", sorted(set(obj) - expected), sorted(expected - set(obj)))
    assert obj["mode"] == mode, ("mode", obj["mode"], mode)
    want_exit = 2 if with_error else (1 if obj["status"] == "fail" else 0)
    assert obj["exit"] == want_exit, ("exit", obj["exit"], want_exit)
    LOCKED_ASSERT_K12({k: v for k, v in obj.items() if k != "mode"}, with_error)


def assert_checker_shape_k13(ch, tail, wall):
    """R-GATE-04: the revision-2 checker object = the locked shape + `name`, a non-empty string."""
    assert isinstance(ch, dict) and set(ch) == CHECKER_KEYS_R2, ("checker keys", ch)
    assert isinstance(ch["name"], str) and ch["name"], ch
    LOCKED_CHECKER_SHAPE({k: v for k, v in ch.items() if k != "name"}, tail, wall)


def use_k13(monkeypatch, mode):
    """For one test only: the locked harness (run_and_check, check_outcome, drive) asserts K13 where it asserted K12."""
    monkeypatch.setattr(base, "assert_k12", lambda obj, with_error: assert_k13(obj, with_error, mode))
    monkeypatch.setattr(base, "assert_checker_shape", assert_checker_shape_k13)


def case_mode(case):
    exp = case["expect"]
    if "mode" in exp:
        return exp["mode"]
    return "inspection" if case.get("inspection") is not None else "checker"


def run_k13(site, case, monkeypatch):
    """One fixture case through the locked protocol (setup, oracle copy of G, run, every expect key) under K13, plus
    the two readers this lane adds: `expect.mode` (through assert_k13) and `expect.checker_name` (the checker object's
    name equals the row's `checker` and the name the case expects; default: the basename of argv[0], which the locked
    protocol already asserts for the row)."""
    assert not {"k12", "k12_error"} & set(case["expect"]), "a K12 key-set case cannot run under K13"
    use_k13(monkeypatch, case_mode(case))
    obj = base.run_and_check(site, case)
    assert obj is not None, "a refusal case reached the K13 reader"
    if obj["checker"] is not None:
        exp = site.expand(case["expect"])
        rec = base.gate_records(site.repo)[-1][1]
        want = exp.get("checker_name") or os.path.basename(site.expand(case["checker"])[0])
        assert obj["checker"]["name"] == rec["checker"] == want, (obj["checker"]["name"], rec["checker"], want)
    return obj


def run_refusal(site, case):
    """The locked check_refusal (claims 0.2 + the missing-script trap of 0.6): exit 2, usage naming gate_phase.py and
    the case's stderr text, 0 bytes on stdout, no SENTINEL, TREE(G) and every empty directory untouched, no .truth/."""
    assert base.run_and_check(site, case) is None


# ===============================================================================================================
# C-GATE-01 · A refused command line runs nothing and records nothing (revision-2 refusal set, R-GATE-01/12)
# ===============================================================================================================
@pytest.mark.parametrize("case", lane_cases("C-GATE-01", True), ids=base.case_ids)
def test_C_GATE_01_r3_revision_2_refusal_set(site, case):
    """@claim C-GATE-01 (m)-(t), round 3: every member of the revision-2 refusal set is a usage refusal: exit 2, usage
    text naming gate_phase.py (and `--repo` for (q), (q2)) on stderr, 0 bytes on stdout, the SENTINEL checker never
    starts, TREE(G) and the empty directories untouched, no .truth/. Covers the suffix misuses of the widened stage
    pattern, `--repo` not a directory, `--force`/`--timeout` beside `--inspection`, `--resume-only` beside each flag
    outside the common four, `--pin-input` outside checker mode and each inspection flag in checker mode.
    today: GREEN except (k) RED (the revision-1 driver parses `--force` beside `--inspection` and lands a row);
    (r)-(r6) and (t) are GREEN by accident (unknown flags): the known-good rows below are their RED half."""
    run_refusal(site, case)


@pytest.mark.parametrize("case", lane_cases("C-GATE-01", False), ids=base.case_ids)
def test_C_GATE_01_r3_widened_stage_and_resume_only_accepted(site, case, monkeypatch):
    """@claim C-GATE-01 known-good, round 3: the widened stage pattern (`infra:runner-a`, `tool:spec_check.py`,
    `a:b.c_d-e`, a digit-led suffix) lands one pass row whose stage is the stage typed, and `--resume-only` with the
    common flags answers with one K13 object (mode resume-only, no row, no ledger.jsonl). A parser that refuses
    everything, or keeps round 1's pattern, reads red here.
    today: RED (the colon and the flag are refused: exit 2, empty stdout); beyond the key set the build must widen
    the stage pattern and add the third shape."""
    run_k13(site, case, monkeypatch)


@pytest.mark.parametrize("case", locked_cases("C-GATE-01"), ids=base.case_ids)
def test_C_GATE_01_r3_locked_known_good_under_k13(site, case, monkeypatch):
    """@claim C-GATE-01 known-good, revision 2: the locked known-good rows (`spec`, `dashboard-match`, `a1-b2`) run
    again under K13: every locked assertion stands, the object carries `mode: checker`, and `checker.name` equals
    the row's checker. today: RED, key set only."""
    run_k13(site, case, monkeypatch)


# ===============================================================================================================
# C-GATE-02 · The input set is hashed as ledger.py hashes it, and a bad input stops the run (R-GATE-05/10)
# ===============================================================================================================
@pytest.mark.parametrize("case", lane_cases("C-GATE-02", False), ids=base.case_ids)
def test_C_GATE_02_r3_input_missing_is_the_first_token(site, case, monkeypatch):
    """@claim C-GATE-02 (q), (q2) and the token-order sentence, round 3: a missing input ends as `input_missing:
    docs/missing.md` (exit 2, checker null, no SENTINEL, no row) ahead of a .truth/ledger.jsonl directory, a
    same-model pair and an unreadable report, each alone and all at once, and in the resume-only shape.
    today: RED. (q)-(q4) on the key set only (the token is already right); the resume-only case on the unknown
    flag."""
    run_k13(site, case, monkeypatch)


@pytest.mark.parametrize("case", locked_cases("C-GATE-02"), ids=base.case_ids)
def test_C_GATE_02_r3_locked_cases_under_k13(site, case, monkeypatch):
    """@claim C-GATE-02 (a)-(p), revision 2 (R-GATE-10): missing and directory inputs, relative and absolute
    spellings, flag order, the canonical-name spellings (g)-(l2) and the symlink names (m)-(p) run again under K13;
    the oracle inputs, digest and rows stand as the locked cases state them. today: RED, key set only."""
    run_k13(site, case, monkeypatch)


@pytest.mark.parametrize("name", lane_fixture("C-GATE-02")["k13_rerun"]["tests"])
def test_C_GATE_02_r3_locked_sequences_under_k13(site, monkeypatch, name):
    """@claim C-GATE-02 (c), (d), the (g) sequence, the (g)-(l) skips and the (m) sequence, revision 2: the locked
    two-run bodies run again with assert_k13 (mode checker) in place of assert_k12: the hash follows the bytes, the
    path is part of the row, every spelling of one file resumes under one key, and a link keeps its own.
    today: RED, key set only."""
    use_k13(monkeypatch, "checker")
    getattr(base, name)(site)


# ===============================================================================================================
# C-GATE-03 · The checker argv runs as given: no shell, cwd = repo, output captured (R-GATE-04)
# ===============================================================================================================
@pytest.mark.parametrize("case", lane_cases("C-GATE-03", False), ids=base.case_ids)
def test_C_GATE_03_r3_driver_words_after_dashdash_are_the_checkers(site, case, monkeypatch):
    """@claim C-GATE-03 scope sentence, round 3: after the first `--` every word is checker argv: a second `--`,
    `--resume-only`, `--pin-input`, `--inspection`, `--model`, `--timeout 0`, `--help` and `-h` reach ECHOARGV byte
    for byte, the run stays in checker mode, resume runs unforced (`no gate yet`), one pass row lands.
    today: RED, key set only (the revision-1 driver already cuts at the first `--`)."""
    run_k13(site, case, monkeypatch)


@pytest.mark.parametrize("case", locked_cases("C-GATE-03"), ids=base.case_ids)
def test_C_GATE_03_r3_locked_cases_under_k13(site, case, monkeypatch):
    """@claim C-GATE-03 (a)-(d), revision 2: ECHOARGV's shell-syntax tail, CWD launched from elsewhere, NOISE kept
    off the driver's stdout and a `--force` argv[0] (CANNOT START, checker name `--force`) run again under K13 with
    `checker.name`. today: RED, key set only."""
    run_k13(site, case, monkeypatch)


# ===============================================================================================================
# C-GATE-24 · Runs under python3 -I from any directory, finds ledger.py beside itself, stdlib only
# ===============================================================================================================
@pytest.mark.parametrize("case", lane_cases("C-GATE-24", False), ids=base.case_ids)
def test_C_GATE_24_r3_ledger_never_found_through_the_environment(site, case, monkeypatch):
    """@claim C-GATE-24 violation sentence, round 3: TRUTH_REPO and GATE_PHASE_LEDGER (and PYTHONPATH) name a
    directory holding a planted ledger.py and json.py; the driver still finds the ledger beside itself and writes
    the row into G: one pass row in G, the planted modules never load (no sentinel), and nothing lands in that
    directory. today: RED, key set only (the revision-1 driver reads none of the three variables)."""
    run_k13(site, case, monkeypatch)
    assert not os.path.exists(os.path.join(site.elsewhere, "planted-hit")), "a planted module loaded"
    assert sorted(os.listdir(site.elsewhere)) == ["json.py", "ledger.py"], os.listdir(site.elsewhere)


def test_C_GATE_24_r3_e_resume_only_from_elsewhere_equals_from_repo(site):
    """@claim C-GATE-24 (e), round 3: the `--resume-only` form launched from tmp_path/elsewhere (a planted ledger.py
    and json.py there leave a sentinel and raise on import) and then from R itself prints the same whole object (a
    resume answer has no wall-clock field): K13 with mode resume-only, the oracle inputs and digest, ledger.py's own
    resume answer, every row field null, exit 0. No row lands, no ledger.jsonl appears, the planted sentinel never
    appears and nothing lands in the launch directory.
    today: RED (the revision-1 parser knows no --resume-only: exit 2, empty stdout)."""
    spec = lane_fixture("C-GATE-24")["resume_only_launch"]
    for name in spec["planted"]:
        base.write_file(os.path.join(site.elsewhere, name), spec["planted_text"])
    planted = sorted(os.listdir(site.elsewhere))
    assert planted == sorted(spec["planted"])
    flags = spec["flags"]
    stage, inputs = base.case_stage(flags), base.flag_inputs(flags)
    digest, rows = base.oracle_inputs(site.repo, inputs)
    assert digest is not None
    objs = []
    for cwd in (site.elsewhere, site.repo):
        oracle = base.resume_on(base.take_copy(site), "acme", stage, inputs, site.repo)
        assert oracle is not None and oracle["skip"] is False, oracle
        before = site.snapshot()
        p, _ = site.run_driver(site.driver_cmd(flags), cwd=cwd)
        after = site.assert_untouched(before)
        assert p.returncode == 0, (cwd, p.returncode, base.stderr_text(p)[-400:])
        obj = base.parse_one_object(p.stdout)
        assert_k13(obj, False, "resume-only")
        assert obj["slug"] == "acme" and obj["stage"] == stage, obj
        assert obj["input_hash"] == digest and obj["inputs"] == rows, (obj["input_hash"], obj["inputs"], digest)
        assert obj["resume"] == oracle, (obj["resume"], oracle)
        assert obj["skipped"] is False and obj["ok"] is False and obj["status"] is None, obj
        assert obj["row_id"] is None and obj["checker"] is None and obj["report_bytes"] is None, obj
        assert after["jsonl"] == before["jsonl"] is None, "a resume answer wrote ledger.jsonl"
        assert (after["count"] or 0) == (before["count"] or 0) == 0, (before["count"], after["count"])
        assert not os.path.exists(os.path.join(site.elsewhere, "planted-hit")), "a planted module loaded"
        assert sorted(os.listdir(site.elsewhere)) == planted, os.listdir(site.elsewhere)
        objs.append(obj)
    assert objs[0] == objs[1], objs


@pytest.mark.parametrize("case", locked_cases("C-GATE-24"), ids=base.case_ids)
def test_C_GATE_24_r3_locked_cases_under_k13(site, case, monkeypatch):
    """@claim C-GATE-24 (c), (d), revision 2: a variable set on the driver reaches the checker verbatim and a status
    hint in the environment decides nothing, run again under K13 with `checker.name`. today: RED, key set only."""
    run_k13(site, case, monkeypatch)


@pytest.mark.parametrize("name", lane_fixture("C-GATE-24")["k13_rerun"]["tests"])
def test_C_GATE_24_r3_locked_launches_under_k13(site, monkeypatch, name):
    """@claim C-GATE-24 (a), (b), revision 2: the locked launch pairs (planted cwd modules versus a launch from a
    byte-identical repo; a {PATH, HOME} environment versus the full one) run again with assert_k13 (mode checker) in
    place of assert_k12: same row, same object minus row_id, seconds and resume. today: RED, key set only."""
    use_k13(monkeypatch, "checker")
    getattr(base, name)(site)
