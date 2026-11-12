"""Round-4 tests for gate_phase.py, lane `checker-bytes`: C-GATE-07 and C-GATE-11 under spec revision 7.

Claims: docs/specs/gate-phase-claims.md, round 4 (section 0.7 and the "Round 4" paragraphs of C-GATE-07 and
C-GATE-11), against gate-phase-spec.md revision 7:
- C-GATE-07 (R-GATE-03): the cut comes first and works on raw bytes. The stored stdout part is
  `stdout[:65536].decode("utf-8", errors="replace")`; past the cap the note `…[truncated N bytes]` counts the RAW
  bytes dropped (`len(stdout) - 65536`), never characters and never re-encoded bytes; the stderr part is the
  separator `\\n--- stderr ---\\n` plus `stderr[:4096]` decoded the same way, with no note. A cut inside a multi-byte
  character therefore stores one U+FFFD for the partial character.
- C-GATE-11 (R-GATE-11): the checker's name comes from the argv alone. When argv[0]'s basename is no Python
  interpreter (exact, case-sensitive: python, python3 or python3.<digits>, each with or without .exe) it is that
  basename. After an interpreter the later elements are read left to right and the first rule that names ends the
  reading: (r1) `-c` names the interpreter; (r2) `-m` names the next element as typed, or the interpreter when none
  follows; (r3) `-W`, `-X` or `--check-hash-based-pycs` is skipped together with the next element; (r4) any other
  element that starts with `-` is skipped; (r5) any other element names its basename. When the elements run out the
  interpreter names. The row's `checker` and the JSON's `checker.name` hold that one name.

Cases: fixtures/known-bad/C-GATE-07.checker-bytes.json and C-GATE-11.checker-bytes.json, key `round4_cases` (claims
section 5, round-4 notes). Every case names the claim's check it serves (`check`: 4a, 4b, ...), and the parameters
follow the claim's own check list: a check with no case becomes the parameter `<check>-no-case`, and a case whose
check the claim does not list becomes `stray-<id>`; both read red (scope from the claim, never from the fixture).
Each case carries `today` (RED or GREEN against the driver at 8cde5ea, measured by this author), a `why`, and for RED
a `red_reason`: the assertion expected to fail today and the value seen.

Evidence floor (claims 0.6): every driver run is its own `[sys.executable, "-I", SCRIPT, ...]` subprocess on a fresh
temp repo G through the locked `drive` helper (one JSON object on stdout, the exit code echoed in it, the K13 key set
of a checker-mode object, TREE(G), the input mtimes and the empty cwd, home and cache directories untouched), and
`expect_row` reads the row back from both stores (one jsonl line and one sqlite row, equal, with the status the
checker's own exit code gives: driver exit 0 on pass, 1 on fail). Nothing here imports the driver.

Oracles (R17): C-GATE-07's expected report is the fixture's text recipe, written from the claim's words; before the
driver runs, the test derives it a second time from the bytes the checker is made to write, with the claim's own
formula (a timeout case adds R-GATE-04's `TIMEOUT after <n>s` and a newline in front), and the two must agree, as
must `report_bytes` and the stated literal. The stub's bytes, and every
C-GATE-11 checker's exit code and byte counts, come from the test's own run of the same argv in G, with the driver's
environment, before the driver runs. C-GATE-11's expected name is the fixture's literal from R-GATE-11's text, never
computed by code.

Colours (claims 0.7, measured on the driver at 8cde5ea): C-GATE-07 round 4 reads GREEN on every case, because the
revision-2 driver already slices the raw bytes before it decodes, counts the note on the raw length and slices
stderr raw (one pair of functions serves a finished run and a timeout); each case is a pin whose teeth are M50 to
M53 and the further planted faults the C-GATE-07 test's docstring lists (the case's `why` names which). C-GATE-11
reads RED on 12 cases, (4a), (4b), (4b2), (4c), (4c2), (4d), (4e), (4e2), (4f), (4g), (4g2) and (4i2), all on the
row's checker column: revision 2 skips `-W`, `-X` and `--check-hash-based-pycs` alone, so it names their value or
reads that value as a rule, and it takes the basename of the element after `-m`. Its other 30 cases read GREEN
because revision 2 gives the same name there (each case's `why` says why); M57 is the claimed teeth of (4j) and
(4j11), and the pins no claimed mutant reaches name a planted fault in their `why`.

Order inside a case: what revision 2 already does comes first (part A), the round-4 name last (part B), so today's
red names the revision-7 gap and the assertions ahead of it show the rest still holds.

Override for the mutation sweep (claims section 2, round 4): GATE_PHASE_SCRIPT=<copy of gate_phase.py with ledger.py
beside it>.
"""
import json
import os
import re
import subprocess

import pytest

from test_gate_phase import (CHECKER_KEYS_R2, DEFAULT_FLAGS, DEFAULT_INPUTS, FIX, PY, PYBASE, STDERR_CAP, STDOUT_CAP,
                             TIMEOUT, Site, _plugin_ledger_sha, drive, expect_row, latest_pair, oracle_inputs,
                             write_file)
from test_gate_phase_checker_run import with_pylinks

LANE = "checker-bytes"
COLOURS = ("RED", "GREEN")
SEPARATOR = "\n--- stderr ---\n"  # R-GATE-03: only when stderr is non-empty
CHECKPY_TEXT = "import json, sys; print(json.dumps(sys.argv[1:]))\n"  # claims 0.5 CHECKPY, at G/tools/check.py
HEX = re.compile(r"^(?:[0-9a-f]{2})+$")
# The claims' own round-4 check lists (C-GATE-07 "Check (round 4)": (4a)-(4e); C-GATE-11 "Check (round 4)":
# (4a)-(4l)). The parameters follow these, never the fixture, so a check left without a case reads red.
C07_CHECKS = ("4a", "4b", "4c", "4d", "4e")
C11_CHECKS = ("4a", "4b", "4c", "4d", "4e", "4f", "4g", "4h", "4i", "4j", "4k", "4l")
# Every key a case may hold; a key no code here reads would pass for nothing (claims section 5). `timeout` marks a
# check-(4e) case: the checker hangs, `--timeout <that value>` kills it, `checker_exit` is null.
C07_KEYS = frozenset({"id", "check", "stdout", "stderr", "checker_exit", "timeout", "report", "report_bytes", "today",
                      "why", "red_reason"})
C07_REQUIRED = C07_KEYS - {"red_reason", "timeout"}
C11_KEYS = frozenset({"id", "check", "argv_tail", "name", "setup", "today", "why", "red_reason"})
C11_REQUIRED = frozenset({"id", "check", "argv_tail", "name", "today", "why"})


@pytest.fixture
def site(tmp_path):
    return Site(tmp_path)


@pytest.fixture(scope="module", autouse=True)
def plugin_ledger_untouched_by_this_module():
    before = _plugin_ledger_sha()
    yield
    assert _plugin_ledger_sha() == before, "the plugin's own .truth/ledger.jsonl changed during this module"


# ---- lane fixtures --------------------------------------------------------------------------------------------
def lane_fixture(cid):
    with open(os.path.join(FIX, f"{cid}.{LANE}.json"), encoding="utf-8") as f:
        return json.load(f)


def params(cid, checks):
    """One parameter per fixture case, in the order of the claim's check list. A check with no case becomes the
    parameter `<check>-no-case` (None) and a case whose check the claim does not list becomes `stray-<id>`; the test
    refuses both (claims R9: the scope comes from the claim)."""
    cases = lane_fixture(cid)["round4_cases"]
    out = []
    for check in checks:
        mine = [c for c in cases if c.get("check") == check]
        out += [pytest.param(c, id=c["id"]) for c in mine] or [pytest.param(None, id=f"{check}-no-case")]
    out += [pytest.param(c, id=f"stray-{c.get('id')}") for c in cases if c.get("check") not in checks]
    return out


def assert_descriptor(cid):
    fx = lane_fixture(cid)
    assert set(fx) == {"claim", "lane", "why", "round4_cases"}, sorted(fx)
    assert fx["claim"] == cid and fx["lane"] == LANE and fx["why"].strip(), (fx["claim"], fx["lane"])
    ids = [c.get("id") for c in fx["round4_cases"]]
    assert len(ids) == len(set(ids)), f"{cid}: duplicate case ids"


def assert_case_notes(case, cid, keys, required, checks):
    """Claims section 5, round 4: a known check of the claim, a non-empty `why`, `today` RED or GREEN, a `red_reason`
    exactly on a RED case, and no key this module does not read."""
    assert case is not None, f"{cid}: a check of the claim's round-4 list has no fixture case"
    unknown = set(case) - keys
    assert not unknown, f"{case.get('id')}: keys no code here reads: {sorted(unknown)}"
    missing = required - set(case)
    assert not missing, f"{case.get('id')}: case lacks {sorted(missing)}"
    assert case["check"] in checks and case["id"].startswith(case["check"]), (case["id"], case["check"])
    assert isinstance(case["why"], str) and case["why"].strip(), f"{case['id']}: no why"
    assert case["today"] in COLOURS, f"{case['id']}: today = {case['today']!r}"
    if case["today"] == "RED":
        assert str(case.get("red_reason", "")).strip(), f"{case['id']}: RED without a red_reason"
    else:
        assert "red_reason" not in case, f"{case['id']}: a GREEN case carries a red_reason"


# ---- recipes and the claim's formula (C-GATE-07 round 4) ------------------------------------------------------
def recipe_bytes(recipe):
    """A byte recipe: [{"repeat": <hex>, "times": n}, ...] joined in order."""
    assert isinstance(recipe, list), recipe
    out = []
    for part in recipe:
        assert isinstance(part, dict) and set(part) == {"repeat", "times"}, part
        assert HEX.match(part["repeat"]) and isinstance(part["times"], int) and part["times"] > 0, part
        out.append(bytes.fromhex(part["repeat"]) * part["times"])
    return b"".join(out)


def recipe_text(recipe):
    """A text recipe: [{"text": <str>, "times": n}, ...] joined in order."""
    assert isinstance(recipe, list), recipe
    out = []
    for part in recipe:
        assert isinstance(part, dict) and set(part) == {"text", "times"}, part
        assert isinstance(part["text"], str) and part["text"] and isinstance(part["times"], int), part
        assert part["times"] > 0, part
        out.append(part["text"] * part["times"])
    return "".join(out)


def r7_report(out, err):
    """R-GATE-03 at revision 7 in the claim's own formula, from the bytes a checker wrote: the first 65 536 raw bytes
    of stdout decoded with replacement after the cut, the note counting the raw bytes dropped, then the separator and
    the first 4 096 raw bytes of stderr decoded the same way, with no note, only when stderr is non-empty."""
    text = out[:STDOUT_CAP].decode("utf-8", errors="replace")
    if len(out) > STDOUT_CAP:
        text += f"…[truncated {len(out) - STDOUT_CAP} bytes]"
    if err:
        text += SEPARATOR + err[:STDERR_CAP].decode("utf-8", errors="replace")
    return text


def first_difference(got, want):
    """None when equal; else a short account of where two long texts (or byte strings) part, so a red run prints a
    readable reason instead of two 200 KB values."""
    if got == want:
        return None
    n = next((i for i, (a, b) in enumerate(zip(got, want)) if a != b), min(len(got), len(want)))
    return {"len_got": len(got), "len_want": len(want), "first_diff_at": n,
            "got": got[max(0, n - 6):n + 30], "want": want[max(0, n - 6):n + 30]}


def byte_stub(case, hang=None):
    """`[$PY, "-c", <program>]` that writes the case's stdout and stderr recipes as raw bytes (each stream flushed),
    then exits with `checker_exit`. A timeout case (`hang` true, the default when the case has a `timeout`) sleeps
    past the driver's `--timeout` instead of exiting; `hang=False` gives its twin, the same writes and an exit of 0,
    which the test runs itself to see the bytes (it never waits for a hang). The `-c` form names the interpreter
    under both revisions (rule r1)."""
    hang = "timeout" in case if hang is None else hang
    out_pairs = [(p["repeat"], p["times"]) for p in case["stdout"]]
    err_pairs = [(p["repeat"], p["times"]) for p in case["stderr"]]
    ending = "import time; time.sleep(5)" if hang else f"sys.exit({int(case['checker_exit'] or 0)})"
    program = ("import sys; o = sys.stdout.buffer; e = sys.stderr.buffer; "
               f"o.write(b''.join(bytes.fromhex(h) * n for h, n in {out_pairs!r})); o.flush(); "
               f"e.write(b''.join(bytes.fromhex(h) * n for h, n in {err_pairs!r})); e.flush(); "
               f"{ending}")
    return [PY, "-c", program]


def run_checker_myself(site, tail):
    """The test's own run of a checker argv, the observation the driver's figures are judged by: cwd = G, stdin
    closed, and the environment the driver's child inherits (Site.run_driver's default: PATH, plus HOME and
    XDG_CACHE_HOME in empty temp dirs). It runs before the driver, so the snapshots the driver run is judged by
    already hold whatever this run left (nothing, for every argv here)."""
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "XDG_CACHE_HOME": site.xdg, "HOME": site.home}
    return subprocess.run(tail, cwd=site.repo, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                          timeout=TIMEOUT)


def assert_checker_object(ch, tail, wall):
    """R-GATE-04's six keys, argv as given, `seconds` a float with three decimals inside the test's own clock."""
    assert isinstance(ch, dict) and set(ch) == CHECKER_KEYS_R2, {"missing": sorted(CHECKER_KEYS_R2 - set(ch or {})),
                                                                 "extra": sorted(set(ch or {}) - CHECKER_KEYS_R2)}
    assert ch["argv"] == tail, (ch["argv"], tail)
    s = ch["seconds"]
    assert isinstance(s, float) and round(s, 3) == s and 0 <= s <= wall, (s, wall)


def assert_inputs(site, obj):
    digest, rows = oracle_inputs(site.repo, DEFAULT_INPUTS)
    assert digest is not None and obj["input_hash"] == digest and obj["inputs"] == rows, (obj["input_hash"], digest)


# ---- C-GATE-07: the raw cut first, the decode after, the note in raw bytes -------------------------------------
@pytest.mark.parametrize("case", params("C-GATE-07", C07_CHECKS))
def test_C_GATE_07_r4_raw_cut_first_decode_after_note_counts_raw_bytes(site, case):
    """@claim C-GATE-07 — round 4 (spec revision 7, R-GATE-03). The stored report is
    stdout[:65536].decode("utf-8", errors="replace"), then `…[truncated N bytes]` with N = len(stdout) - 65536 when
    the checker wrote more, then, when stderr is non-empty, `\\n--- stderr ---\\n` + stderr[:4096] decoded the same way
    with no note; report_bytes = the stored text's UTF-8 length. Cases (fixture `check`): (4a) 70 000 FF bytes give
    65 536 U+FFFD, the note with 4 464, report_bytes 196 633, and 30 000 euro signs (90 000 bytes, the claim's own
    "many multi-byte characters") give 21 845 euro signs, one U+FFFD, the note with 24 464, report_bytes 65 564; (4b)
    65 535 `a` + the euro sign: the cut keeps one byte of it, one U+FFFD, the note with 2, report_bytes 65 560, and
    the same cut inside a 4-byte character (one U+FFFD, not three); (4c) no cut: E2 82 41 gives U+FFFD + `A` (4
    bytes), FF FF gives two U+FFFD (6 bytes); (4d) the stderr head: on a failing checker 5 000 FF give 4 096 U+FFFD and
    no note, 4 095 `e` + the euro sign end in one U+FFFD, and both streams cut inside a character in one run (stdout
    part, its note, then the stderr part), and the same 4 095 `e` + euro sign on a checker that EXITS 0 (the head is
    stored whenever stderr is non-empty, whatever the exit); (4e) a timeout (the claim's Scope clause): the checker
    writes 65 535 `a` + the euro sign (and, in the second case, 4 095 `e` + the euro sign on stderr), then sleeps;
    `--timeout 1` kills it, the report is `TIMEOUT after 1s`, a newline, then R-GATE-03's report of the partial output
    (R-GATE-04), checker.exit null, status fail, driver exit 1, the run under 3 seconds, checker.stdout_bytes and
    stderr_bytes the raw counts. A timeout case has the fixture key `timeout` and `checker_exit` null; the test runs
    a twin of its stub (the same writes, then exit 0) to see the bytes, so it never waits on a hang.
    Each case also asserts, before the report: one row in both stores with the status the stub's exit gives, the raw
    byte counts, the exit, the argv, the `-c` name (the interpreter's basename), seconds and the input set.
    today: GREEN on every case (measured on the driver at 8cde5ea): the revision-2 driver already decodes
    raw[:cap] with replacement, counts the note as len(raw) - 65536 and slices stderr raw (one pair of functions
    serves a finished run and a timeout), which is revision 7's rule.
    Teeth (claims section 2, round 4, planted on scratch copies of the driver; the kill lists are measured): M50
    decode before the cut turns (4a)'s 30 000-euro case, (4b), (4d)'s three euro cases and (4e) red, and leaves
    (4a)'s FF case green (each FF decodes alone); M51 errors="ignore" turns every case red; M52 the note counted in
    characters turns the 30 000-euro case, (4b), (4d)'s both-streams case and (4e) red and leaves the FF case green
    (one character per FF byte), the note counted in the UTF-8 bytes of the decoded text turns only the FF case red,
    and the note counted as the raw length minus the kept text's length turns the 30 000-euro case and (4b)'s 4-byte
    case red; M53 the stderr head cut after decoding turns (4d)'s three euro cases and (4e)'s both-streams case red;
    a note on the stderr head turns every (4d) case and (4e)'s both-streams case red; one U+FFFD per invalid byte,
    where R-GATE-03 wants one per maximal ill-formed subpart, turns (4b)'s 4-byte case and (4c) red; the stderr part
    kept only on a failing run turns (4d)'s passing case red, and only on a passing run turns the failing ones red; a
    joint cap (the note counting both streams) turns (4d)'s both-streams case red; byte counts taken in characters or
    after a cap turn the cases that cut or decode red. On the timeout branch alone, a body decoded before its cut, a
    note counted in characters, a stderr head decoded before its cut and the stderr part placed ahead of the note
    turn (4e) red while the locked C-GATE-09 cases stay green (none of them cuts inside a character, and none holds a
    stdout note together with a stderr part). Two faults live on in the lane and both stay: `>=` for `>` at the exact cap (the locked `BIG(65536,
    0)` cases kill it) and `encode("utf-8", "ignore")` in report_bytes (equivalent: a text decoded with replacement
    holds no lone surrogate)."""
    assert_descriptor("C-GATE-07")
    assert_case_notes(case, "C-GATE-07", C07_KEYS, C07_REQUIRED, C07_CHECKS)
    out_b, err_b, code = recipe_bytes(case["stdout"]), recipe_bytes(case["stderr"]), case["checker_exit"]
    hangs = "timeout" in case
    if hangs:
        # R-GATE-04: the checker never exits by itself, the report starts with `TIMEOUT after <n>s` (n as typed), a
        # newline and, because the child left output, R-GATE-03's report of that partial output; checker.exit null.
        assert code is None and case["timeout"] == "1" and (out_b or err_b), (code, case["timeout"])
        prefix = f"TIMEOUT after {case['timeout']}s\n"
    else:
        assert isinstance(code, int) and not isinstance(code, bool) and code in (0, 1), code
        prefix = ""
    want = recipe_text(case["report"])
    # Two derivations from the claim's words agree before any driver runs: the fixture's literal and the formula.
    hint = first_difference(prefix + r7_report(out_b, err_b), want)
    assert hint is None, f"{case['id']}: the fixture's report and the claim's formula disagree: {hint}"
    assert case["report_bytes"] == len(want.encode("utf-8")), (case["report_bytes"], len(want.encode("utf-8")))
    tail = byte_stub(case)
    seen = run_checker_myself(site, byte_stub(case, hang=False))  # a hanging case's twin exits 0 at once
    assert seen.returncode == (0 if hangs else code), (seen.returncode, code, seen.stderr[-200:])
    assert first_difference(seen.stdout, out_b) is None and first_difference(seen.stderr, err_b) is None, \
        ("the stub did not write its recipe", first_difference(seen.stdout, out_b), first_difference(seen.stderr, err_b))

    flags = DEFAULT_FLAGS + (["--timeout", case["timeout"]] if hangs else [])
    out = drive(site, flags=flags, checker=tail)
    status = "pass" if code == 0 else "fail"  # a timeout (code None) records fail, driver exit 1
    rec = expect_row(site, out, status, 0 if code == 0 else 1)
    _, row = latest_pair(site.repo)
    obj, ch = out.obj, out.obj["checker"]
    assert_checker_object(ch, tail, out.wall)
    assert ch["exit"] == code, (ch["exit"], code)  # null on a timeout
    if hangs:
        assert out.wall < 3.0, f"the run took {out.wall:.2f}s; a timeout run finishes in under 3 seconds"
    assert (ch["stdout_bytes"], ch["stderr_bytes"]) == (len(out_b), len(err_b)), \
        ((ch["stdout_bytes"], ch["stderr_bytes"]), (len(out_b), len(err_b)))
    assert (ch["name"], rec["checker"], row["checker"]) == (PYBASE, PYBASE, PYBASE), (ch["name"], rec["checker"])
    assert_inputs(site, obj)
    # E2: the report stored in both stores is the literal; E3: report_bytes is the stated literal.
    for where, got in (("jsonl", rec["report"]), ("sqlite", row["report"])):
        hint = first_difference(got, want)
        assert hint is None, f"{case['id']}: the {where} report differs from the claim's: {hint}"
    assert obj["report_bytes"] == case["report_bytes"], (obj["report_bytes"], case["report_bytes"])


# ---- C-GATE-11: the checker's name by R-GATE-11's five rules -----------------------------------------------------
@pytest.mark.parametrize("case", params("C-GATE-11", C11_CHECKS))
def test_C_GATE_11_r4_checker_name_by_five_rules_read_left_to_right(site, case):
    """@claim C-GATE-11 — round 4 (spec revision 7, R-GATE-11). argv[0] is a PYLINK (claims 0.5), so the
    interpreter's basename is the fixture's literal (`python3`), never the machine's. Cases (fixture `check`): (4a)
    `-W ignore -c pass` names python3; (4b) `-W ignore tools/check.py` names check.py, and `-W ignore
    <abs>/tools/spec_check.py --spec x.md` (R-GATE-11's own Pass/fail shape) names spec_check.py; (4c) `-X dev -c
    pass` names python3 and `-X dev tools/check.py` names check.py; (4d) `-W ignore -m platform` names platform; (4e)
    `-W tools/check.py -c pass` names python3 (the value of -W is skipped even when it looks like a file), `-W -c
    tools/check.py` names check.py (even when the value is `-c`) and `-X -m tools/check.py` names check.py (even
    when it is `-m`); (4f) `--check-hash-based-pycs never tools/check.py` names check.py; (4g) `-W ignore -X dev -c
    pass` names python3, and `-W ignore -X dev --check-hash-based-pycs never tools/check.py` names check.py (all
    three skip pairs in one line); (4h) `-W`, `-X`, `--check-hash-based-pycs` or `-m` as the last element names
    python3, whatever the checker's own exit; (4i) `-m pkg.tool` names pkg.tool, `-m pkg/tool` names pkg/tool (as typed,
    never its basename), `-m platform tools/check.py` names platform and `-c pass tools/check.py` names python3 (the
    first rule that names ends the reading), while `tools/check.py -m platform` and `tools/check.py -c pass` name
    check.py (a script ends it too: a later -m or -c belongs to the script); (4j) links named Python3, python3.14t,
    python2, pypy3, python3.x, `python3.`, python3.9.1, ipython, python3.EXE and py name themselves before
    tools/check.py, while python, python.exe, python3.9, python3.exe and python3.9.exe name check.py; (4k) `-I -B -u
    tools/check.py`, `-B tools/check.py` and `-I tools/check.py` name check.py; (4l) `-Wignore tools/check.py` and
    `-Xdev tools/check.py` name check.py (an attached value is one more element that starts with a dash, skipped
    alone by r4; r3 names the exact elements only).
    Part A, first, holds on every revision: one row in both stores, the status the checker's own exit gives (the
    driver exits 0 on pass, 1 on fail), checker.argv the tail as given, checker.exit and the two raw byte counts equal
    to the test's own run of the same argv, the stored report R-GATE-03's rule over those bytes, seconds, the input
    set. Part B, last: the row's checker column (jsonl and sqlite) and the JSON's checker.name both equal the
    fixture's literal.
    today: RED on (4a)-(4g) (the `-W -c tools/check.py` case of (4e) included) and on (4i)'s `-m pkg/tool`, at part B
    on the row's column: revision 2 skips -W, -X and --check-hash-based-pycs alone and names their value (`ignore`,
    `dev`, `never`, `check.py`), reads the -c that follows -W as the -c rule (`python3`), and names the basename
    after -m (`tool`); part A holds on each. GREEN on the rest, because revision 2 gives the same name: (4e)
    `-X -m tools/check.py` (it skips -X and -m as dash elements and names the script); (4h) it skips every dash
    element and falls back to the interpreter when the elements run out; (4i) `pkg.tool` holds no slash, so its
    basename is the text as typed, `platform` and the script are the first elements without a dash, and `-c` names
    the interpreter in both revisions; (4j) the interpreter pattern did not change; (4k) plain options were skipped
    one by one in revision 2 as well; (4l) an attached value was a dash element there too.
    Teeth (claims section 2, round 4; no revision-7 driver exists yet, so the faults go into a scratch reference: a
    copy of the revision-2 driver whose name function follows R-GATE-11's five rules, on which every case here reads
    green; each fault below turns the cases named red, measured on such copies): M55 (r3 skips the flag but not its
    value) turns (4a)-(4g) red, (4e)'s two new cases included; M56 (-m names the basename) turns (4i)'s `pkg/tool`
    red; M57 (a case-insensitive interpreter test) turns (4j)'s `Python3` and `python3.EXE` red. The pins no claimed
    mutant reaches name a planted fault in their fixture `why`: a flag left without its value naming itself ((4h)); a
    -c or -m tested before the pending value of -W or -X, or a value skipped only when it looks plain ((4e)); -m
    naming the interpreter, a reading that keeps the last name, or one that looks for -m or -c anywhere ((4i)); a
    prefix match, a `py` prefix, a pattern with an optional `thon`, an empty digit run, a repeated dotted part, a
    free prefix (`ipython`), a suffix test that ignores case, a list without .exe, with .exe only after a version,
    without dotted versions or without bare `python` ((4j)); a reading that skips at most two flag-value pairs, or
    only the first, or leaves `--check-hash-based-pycs` out of the list ((4g2)); the name taken from the
    element right after the interpreter, or -u, -B or -I in the value-taking set ((4k), (4k2), (4k3); each hides
    behind the options after it, so each has the script right behind it in one case); and a prefix match on -W or -X
    ((4l))."""
    assert_descriptor("C-GATE-11")
    assert_case_notes(case, "C-GATE-11", C11_KEYS, C11_REQUIRED, C11_CHECKS)
    name = case["name"]
    assert isinstance(name, str) and name and "$" not in name, f"{case['id']}: the name must be a literal: {name!r}"
    argv_tail = case["argv_tail"]
    assert isinstance(argv_tail, list) and argv_tail and argv_tail[0].startswith("$PYLINK:"), argv_tail
    write_file(site.path("tools/check.py"), CHECKPY_TEXT)
    for step in case.get("setup", []):
        assert set(step) == {"write", "text"}, step
        site.apply_setup(step)
    tail = site.expand(with_pylinks(site, {"checker": argv_tail})["checker"])
    seen = run_checker_myself(site, tail)

    out = drive(site, flags=DEFAULT_FLAGS, checker=tail)
    status = "pass" if seen.returncode == 0 else "fail"
    rec = expect_row(site, out, status, 0 if status == "pass" else 1)
    _, row = latest_pair(site.repo)
    obj, ch = out.obj, out.obj["checker"]
    # ---- part A: what holds on every revision ----
    assert_checker_object(ch, tail, out.wall)
    assert ch["exit"] == seen.returncode, (ch["exit"], seen.returncode)
    assert (ch["stdout_bytes"], ch["stderr_bytes"]) == (len(seen.stdout), len(seen.stderr)), \
        ((ch["stdout_bytes"], ch["stderr_bytes"]), (len(seen.stdout), len(seen.stderr)))
    hint = first_difference(rec["report"], r7_report(seen.stdout, seen.stderr))
    assert hint is None, f"{case['id']}: the stored report is not R-GATE-03's over the checker's bytes: {hint}"
    assert_inputs(site, obj)
    # ---- part B (R-GATE-11, revision 7): the name, in the row and in the JSON ----
    got = (rec["checker"], row["checker"])
    assert got == (name, name), f"the row's checker column: {got} != {name!r}"
    assert ch["name"] == name, f"the JSON's checker.name: {ch['name']!r} != {name!r}"
