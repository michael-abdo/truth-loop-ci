"""Round-3 tests, refuse-input lane: C-GATE-01, C-GATE-02, C-GATE-03 and C-GATE-24 against gate-phase spec revision 2.

Claims: docs/specs/gate-phase-claims.md, "Round 3" and 0.6 "Round-3 rule". The cases this lane adds sit at
fixtures/known-bad/C-GATE-<nn>.refuse-input.json. The locked tests, fixtures and helpers of test_gate_phase.py stay
untouched; this file imports them from there and never copies them.

What this file adds, by claim:
- C-GATE-01: the revision-2 refusal set (stage suffix misuse; the stage pattern read as a whole-string, ASCII-only
  test: a trailing newline, a space, a non-ASCII letter or digit, an upper-case letter in a later position, a slash in
  the suffix; `--repo` not a directory or empty; `--timeout nan`; `--force` or `--timeout` beside `--inspection`;
  `--resume-only` beside anything but the common flags; `--pin-input` outside checker mode; inspection flags in
  checker mode; no mode at all; the stage, `--repo` and outside-name tests in every mode; an input reached through a
  directory link to a folder outside the repo) and its known-good rows (the widened stage pattern, the resume-only
  shape). Every refusal prints the usage text AND one reason line (R-GATE-01): the lane's refusals and the locked ones
  run again with that check.
- C-GATE-02: the R-GATE-05 token order seen from the input set: `input_missing` comes first, ahead of a broken
  ledger, a same-model pair and an unreadable report, in every mode; the R-GATE-10 spellings in the other two modes
  (`--resume-only` finds the pass under the normalized names, an inspection lands ONE row under them); one input with
  a space and a non-ASCII letter in its name and a BOM, CRLF, a lone CR and a NUL in its bytes hashes as they sit.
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

Colour today (the driver still implements revision 1): every refusal case is GREEN except (k), (p6), (q3), (q3b)
and (d6); every case that compares the whole stdout object is RED on the key set (`mode`, `checker.name`), and its
fixture note (`today`, `red_reason`) names any behaviour beyond the key set the build must also change. GREEN cases
prove their teeth on faults planted in a copy of the driver through GATE_PHASE_SCRIPT, as in round 2 (the round-3
review's mutant table sits in the claims, C-GATE-01 "Review (round 3, refuse-input lane)").
"""
import hashlib
import json
import os
import re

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


def lane_cases(cid, refusals, group=None):
    """This lane's cases of one claim, refusals or not, and only those of one `group` (None = the cases naming no
    group), so a new group never changes what an older test collects."""
    return [c for c in lane_fixture(cid)["cases"]
            if bool(c["expect"].get("stdout_empty")) is refusals and c.get("group") == group]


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
    # re-pinned by the round-5 retire commit (claims round-4 row `assert_k13`): KS of claims 0.7, K13 + `input_stamp`
    # on a resume-only or inspection object (R-GATE-05, revision 7)
    expected = K13 | ({"error"} if with_error else set()) | ({"input_stamp"} if mode in base.STAMP_MODES else set())
    assert set(obj) == expected, ("K13 key set", sorted(set(obj) - expected), sorted(expected - set(obj)))
    assert base.input_stamp_problems(obj, mode) == [], base.input_stamp_problems(obj, mode)
    assert obj["mode"] == mode, ("mode", obj["mode"], mode)
    want_exit = 2 if with_error else (1 if obj["status"] == "fail" else 0)
    assert obj["exit"] == want_exit, ("exit", obj["exit"], want_exit)
    LOCKED_ASSERT_K12({k: v for k, v in obj.items() if k not in ("mode", "input_stamp")}, with_error)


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


_USAGE_LINES = {}


def usage_lines(site):
    """The driver's own usage text as the set of its non-empty lines: the text every refusal repeats. It comes from
    `-h` of the driver under test (locked C-GATE-01 (l2): exit 2, usage and help text on stderr), once per path."""
    key = base.SCRIPT
    if key not in _USAGE_LINES:
        p, _ = site.run_driver([base.PY, "-I", base.SCRIPT, "-h"])
        err = base.stderr_text(p)
        assert p.returncode == 2 and "usage" in err.lower(), ("-h is no usage text", p.returncode, err[-300:])
        _USAGE_LINES[key] = {ln.rstrip() for ln in err.splitlines() if ln.strip()}
    return _USAGE_LINES[key]


def reason_lines(site, proc):
    """The stderr lines of a refusal that belong to no line of the driver's usage text: its reason."""
    known = usage_lines(site)
    return [ln.rstrip() for ln in base.stderr_text(proc).splitlines() if ln.strip() and ln.rstrip() not in known]


def assert_reason_line(site, proc, exp):
    """R-GATE-01: "A usage refusal prints usage and one reason line on stderr". At least one reason line must exist
    (a driver that prints the usage text alone reads red), and a pinned `stderr_contains` other than the word `usage`
    must sit in the reason lines: `--repo` also sits in the usage line `--repo R`, so the locked substring test alone
    cannot tell a reason from the usage text."""
    lines = reason_lines(site, proc)
    assert lines, ("a refusal printed the usage text and no reason line", base.stderr_text(proc)[-400:])
    want = exp.get("stderr_contains", "usage").lower()
    if want != "usage":
        assert want in "\n".join(lines).lower(), (want, lines)


def run_refusal(site, case):
    """The locked check_refusal (claims 0.2 + the missing-script trap of 0.6): exit 2, usage naming gate_phase.py and
    the case's stderr text, 0 bytes on stdout, no SENTINEL, TREE(G) and every empty directory untouched, no .truth/;
    then the reason line this lane adds (R-GATE-01)."""
    out, case_x, _pre = base.run_fixture_case(site, case, before_run=base.oracle_before_run)
    assert case_x["expect"].get("stdout_empty"), "run_refusal takes a refusal case"
    base.check_refusal(site, out, case_x)
    assert_reason_line(site, out.proc, case_x["expect"])


# ===============================================================================================================
# C-GATE-01 · A refused command line runs nothing and records nothing (revision-2 refusal set, R-GATE-01/12)
# ===============================================================================================================
@pytest.mark.parametrize("case", lane_cases("C-GATE-01", True), ids=base.case_ids)
def test_C_GATE_01_r3_revision_2_refusal_set(site, case):
    """@claim C-GATE-01 (m)-(u), round 3 and its review: every member of the revision-2 refusal set is a usage
    refusal: exit 2, the usage text naming gate_phase.py plus one reason line on stderr (a pinned text, `--repo` or the
    outside name, sits in that reason line), 0 bytes on stdout, the SENTINEL checker never starts, TREE(G) and the
    empty directories untouched, no .truth/. Covers the suffix misuses of the widened stage pattern; its whole-string,
    ASCII-only reading ((p6)-(p15): a trailing newline, a space, a non-ASCII letter or digit, an upper-case letter
    after the first character, a slash in the suffix); the stage test beside `--inspection` and `--resume-only`
    ((p16), (p17)); `--repo` not a directory, empty, or missing beside `--resume-only` ((q)-(q3b)); `--timeout nan`
    (k3); `--force`/`--timeout` beside `--inspection`; `--resume-only` beside each flag outside the common four;
    the outside-name test beside `--resume-only` (d6); `--pin-input` outside checker mode; each inspection flag in
    checker mode; no mode at all (u).
    today: GREEN except (k), (p6), (q3), (q3b) and (d6) RED: the revision-1 driver parses `--force` beside
    `--inspection` and lands a row; its `re.match` with a `$` anchor takes a stage that ends in a newline; its
    `os.path.abspath('')` turns `--repo ''` into the launch directory (an `input_missing` object lands on stdout); its
    parser knows no `--resume-only`, so the reason line of (q3b) names that flag, not `--repo`, and (d6) never reaches
    the outside name. (p17), (r)-(r6), (t) and (u) are GREEN by accident or by the older rule (unknown flags, no `--`):
    the known-good rows below are the RED half of the resume-only ones."""
    run_refusal(site, case)


@pytest.mark.parametrize("case", lane_cases("C-GATE-01", False), ids=base.case_ids)
def test_C_GATE_01_r3_widened_stage_and_resume_only_accepted(site, case, monkeypatch):
    """@claim C-GATE-01 known-good, round 3: the widened stage pattern (`infra:runner-a`, `tool:spec_check.py`,
    `a:b.c_d-e`, a digit-led suffix, the one-letter stage `a`) lands one pass row whose stage is the stage typed, and
    `--resume-only` with the common flags answers with one K13 object (mode resume-only, no row, no ledger.jsonl). A
    parser that refuses everything, keeps round 1's pattern or writes the base with a `+` reads red here.
    today: RED (the colon and the flag are refused: exit 2, empty stdout); beyond the key set the build must widen
    the stage pattern and add the third shape."""
    run_k13(site, case, monkeypatch)


@pytest.mark.parametrize("case", locked_cases("C-GATE-01"), ids=base.case_ids)
def test_C_GATE_01_r3_locked_known_good_under_k13(site, case, monkeypatch):
    """@claim C-GATE-01 known-good, revision 2: the locked known-good rows (`spec`, `dashboard-match`, `a1-b2`) run
    again under K13: every locked assertion stands, the object carries `mode: checker`, and `checker.name` equals
    the row's checker. today: RED, key set only."""
    run_k13(site, case, monkeypatch)


# every locked refusal but the two help requests: `-h` and `--help` print the help text, which is no refusal
LOCKED_REFUSALS_01 = [c for c in base.cases("C-GATE-01")
                      if c["expect"].get("stdout_empty") and not {"-h", "--help"} & set(c["flags"])]


@pytest.mark.parametrize("case", LOCKED_REFUSALS_01, ids=base.case_ids)
def test_C_GATE_01_r3_locked_refusals_print_a_reason_line(site, case):
    """@claim C-GATE-01 (a)-(m4), (d2)-(e2), R-GATE-01 "usage and one reason line": each locked refusal case runs
    again with every locked assertion and one more: stderr holds at least one line that is no line of the driver's
    usage text (the reason), and a pinned text other than `usage` (the five outside-name cases) sits in it. A driver
    that prints the usage text and nothing else on a refusal reads red. today: GREEN (the revision-1 `refuse()`
    prints `gate_phase.py: error: <reason>` after the usage)."""
    run_refusal(site, case)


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


SPELLINGS = lane_cases("C-GATE-02", False, group="spellings")


@pytest.mark.parametrize("case", [c for c in SPELLINGS if case_mode(c) == "resume-only"], ids=base.case_ids)
def test_C_GATE_02_r3_spellings_in_resume_only(site, case, monkeypatch):
    """@claim C-GATE-02 (s)-(s3), round 3 review: R-GATE-10 normalizes "each" `--input`, in every mode. A ledger.py pass
    row holds the two canonical names; `--resume-only` with `./docs/x.md`, `docs//x.md`, the absolute spelling or the
    `../<repo basename>/docs/x.md` spelling in their place answers `skipped: true` (the answer ledger.py gives on the
    canonical names, gate_id 1), the object's digest and rows are the canonical ones, and no row lands. A resume-only
    branch that hashes the inputs as typed misses the row and answers `skipped: false`.
    today: RED (the revision-1 parser knows no --resume-only: exit 2, empty stdout)."""
    run_k13(site, case, monkeypatch)


@pytest.mark.parametrize("case", [c for c in SPELLINGS if case_mode(c) == "inspection"], ids=base.case_ids)
def test_C_GATE_02_r3_spellings_in_an_inspection_row(site, case):
    """@claim C-GATE-02 (s4), round 3 review: the same normalization in the second shape. A verdict relayed with
    `./docs/acme-spec.md` and the absolute spelling of `docs/acme-design.md` lands ONE row; the object and the row
    carry the two normalized names and the digest of their bytes (the oracle, from the bytes the test wrote); K13 with
    mode inspection. The `resume` field stays out: C-GATE-16/18 own it (an inspection never asks resume), and the
    locked check_outcome would insist on a resume dict.
    today: RED, key set only (no `mode`); the revision-1 parser already resolves every spelling in every shape."""
    out, case_x, _pre = base.run_fixture_case(site, case, before_run=base.oracle_before_run)
    exp, obj, proc = case_x["expect"], out.obj, out.proc
    assert proc.returncode == exp["exit"] == 0, (proc.returncode, base.stderr_text(proc)[-400:])
    assert_k13(obj, False, "inspection")
    flags = case_x["flags"]
    digest, rows = base.oracle_inputs(site.repo, base.flag_inputs(flags))
    assert digest is not None and len(rows) == exp["inputs_len"], rows
    assert [r["path"] for r in rows] == ["docs/acme-design.md", "docs/acme-spec.md"], rows
    assert obj["input_hash"] == digest and obj["inputs"] == rows, (obj["input_hash"], obj["inputs"], rows)
    assert obj["slug"] == "acme" and obj["stage"] == base.case_stage(flags), obj
    assert obj["ok"] is True and obj["status"] == "pass" and obj["skipped"] is False and obj["checker"] is None, obj
    assert out.after["gates"] - out.before["gates"] == 1, (out.before["gates"], out.after["gates"])
    assert (out.after["count"] or 0) - (out.before["count"] or 0) == 1, (out.before["count"], out.after["count"])
    rec, row = base.latest_pair(site.repo)
    assert obj["row_id"] == rec["id"] == row["id"] == exp["row_id"], (obj["row_id"], rec["id"], row["id"])
    assert rec["input_hash"] == digest and json.loads(rec["inputs"]) == rows, (rec["input_hash"], rec["inputs"])
    assert rec["checker"] == exp["row_checker"] and rec["model"] == exp["row_model"], rec
    assert rec["report"] == exp["report_equals"], rec["report"]
    assert obj["report_bytes"] == exp["report_bytes"] == len(rec["report"].encode("utf-8")), obj["report_bytes"]
    base.assert_stores_agree(site.repo)
    site.assert_untouched(out.before)
    assert os.listdir(site.cwd) == [] and os.listdir(site.home) == [] and os.listdir(site.xdg) == []


BYTES = lane_cases("C-GATE-02", False, group="bytes")


@pytest.mark.parametrize("case", BYTES, ids=base.case_ids)
def test_C_GATE_02_r3_odd_name_and_raw_bytes_hash_as_they_are(site, case, monkeypatch):
    """@claim C-GATE-02 (v), round 3 review: R-GATE-10 "hashes the bytes" under the input's own name. One input named
    `docs/odd name <U+00E9>.md` (a space and a non-ASCII letter) holds a byte-order mark, CRLF line ends, a lone CR, a
    NUL and no final newline. ONE row lands whose `inputs` carry that name and whose sha256 and `input_hash` the test
    computes from the bytes it wrote (ledger.py's own subprocess, and `hashlib` over the bytes read back); the object
    and the row agree. The test first reads the file back and fails when the harness changed a byte, so the case
    never turns vacuous. A digest taken on decoded text (newline translation, a BOM-aware decoder) or a name run
    through `ascii` or `split()` reads red.
    today: RED, key set only (the revision-1 object carries no `mode`); the digest and the rows already follow the
    bytes, because ledger.py hashes them."""
    obj = run_k13(site, case, monkeypatch)
    step = case["setup"][0]
    name = step["write"]
    leaf = name.split("/")[-1]
    assert " " in leaf and not leaf.isascii(), ("the name must hold a space and a non-ASCII letter", leaf)
    with open(os.path.join(site.repo, *name.split("/")), "rb") as f:
        raw = f.read()
    assert raw == step["text"].encode("utf-8"), "the file on disk differs from the fixture's text"
    assert raw.startswith(b"\xef\xbb\xbf") and b"\r\n" in raw and b"\x00" in raw, raw[:40]
    assert re.search(rb"\r(?!\n)", raw) and not raw.endswith((b"\n", b"\r")), "lone CR or final newline missing"
    rows = [r for r in obj["inputs"] if r["path"] == name]
    digest = hashlib.sha256(raw).hexdigest()
    assert len(rows) == 1 and rows[0]["sha256"] == digest, (rows, digest)
    rec, row = base.latest_pair(site.repo)
    assert [r["path"] for r in json.loads(rec["inputs"])] == sorted(["docs/acme-design.md", name]), rec["inputs"]
    assert obj["input_hash"] == rec["input_hash"] == row["input_hash"], (obj["input_hash"], rec["input_hash"])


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
