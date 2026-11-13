"""Round-3 tests for gate_phase.py, lane `checker-run`: C-GATE-08, C-GATE-09, C-GATE-10, C-GATE-11.

Claims: docs/specs/gate-phase-claims.md at round 3, against gate-phase-spec.md revision 2: R-GATE-04 (the
sandboxed child, `TIMEOUT after <n>s` with <n> as typed, `CANNOT START: <reason>` for every start failure,
`checker: {name, argv, exit, stdout_bytes, stderr_bytes, seconds}`), R-GATE-05 (the K13 key set with `mode`, exit
0 pass / 1 fail / 2 refusal) and R-GATE-11 (the checker's name). Cases live in
fixtures/known-bad/C-GATE-<nn>.checker-run.json; each carries `today: RED | GREEN` and, for RED, the `red_reason`
this author saw on the revision-1 driver (claims 0.6 "Round-3 rule").

Why a second module: the locked suite (test_gate_phase.py) reads every object through `check_outcome`, which
asserts K12 and a `checker` object without `name`. Those helpers are superseded LOCKED assertions (claims header
table, Q18) that nobody edits, so the cases here assert revision 2 through `assert_k13` and the six-key checker
object instead. They read RED today on the key set (plus the behaviour each note names) and carry the four claims
once the build lands. Shared helpers come from the locked module beside this one, imported and never copied: the
Site world, the ledger.py oracles, the store readers, the C-GATE-08 walk and the C-GATE-10 (e) probe text.

Evidence floor (claims 0.6): every driver run is its own `[sys.executable, "-I", SCRIPT, ...]` subprocess from an
empty cwd with HOME and XDG_CACHE_HOME in empty directories; each case reads the exit code, the stdout object
parsed whole and, for every row, the jsonl and the sqlite `gate` table. Expected names, counts and spellings are
this file's literals (or basename(sys.executable)); hashes and rows come from the bytes the test wrote (R17); the
resume answer comes from `ledger.py resume` run as its own subprocess on a copy of G. Assertion order: what
revision 1 already does comes first, the revision-2 key sets and name last, so today's red names the revision-2
gap and the code ahead of it shows the rest still holds.

Not covered here (claims §2 residual, Q13): a default-timeout run that really times out. `TIMEOUT after 600s`
needs a checker that outlives 600 s, and 0.6 grants the only white-box probe to C-GATE-10 (e) (Q8), so an int
default that would crash on that path stays a named residual until the owner answers Q13.

Override for the mutation sweep (claims §2): GATE_PHASE_SCRIPT=<copy of the driver with ledger.py beside it>.
"""
import json
import os
import re
import subprocess
import time

import pytest

from test_gate_phase import (FIX, HEX64, PROBE_TEXT, PY, ROW_KEYS, SAMPLE_DRIVER, SCRIPT, STORE_LITERAL_PROBLEM, TIMEOUT,
                             TOKEN, Outcome,
                             Site, _plugin_ledger_sha, _pycache_entries, assert_named_problem, assert_stores_agree,
                             case_ids, case_stage, flag_inputs, gate_records, latest_pair, mkdir, mutate_text,
                             oracle_inputs, parse_one_object, read_text, resume_on, sqlite_gate_count, stderr_text,
                             take_copy, walk_driver, write_file)

LANE = "checker-run"
# claims 0.3, revision 2 (R-GATE-05, I-12): the round-1 twelve plus `mode`
K13 = frozenset({"ok", "exit", "slug", "stage", "mode", "skipped", "status", "row_id", "input_hash", "inputs",
                 "checker", "resume", "report_bytes"})
# R-GATE-04 (revision 2): the checker object gains `name`
CHECKER_KEYS_R2 = frozenset({"name", "argv", "exit", "stdout_bytes", "stderr_bytes", "seconds"})
MODES = ("checker", "inspection", "resume-only")
PYLINK = re.compile(r"^\$PYLINK:(.+)$")
COLOURS = ("RED", "GREEN")
# Every expect key a row case may hold. A key no code here reads would pass for nothing (claims §5), so an unknown
# key fails the case before the driver runs.
ROW_EXPECT_KEYS = frozenset({"exit", "ok", "status", "skipped", "mode", "rows_added", "checker_name", "checker_exit",
                             "stdout_bytes", "stderr_bytes", "seconds_min", "max_wall", "report_prefix",
                             "report_contains", "report_after_first_line", "report_equals", "report_bytes_lt",
                             "late_sentinel_after", "resume_skip"})
ROW_EXPECT_REQUIRED = frozenset({"exit", "ok", "status", "skipped", "mode", "rows_added", "checker_name",
                                 "checker_exit"})
WALK_EXPECT_KEYS = frozenset({"walk_ok", "problem_contains"})


# ---- lane fixtures --------------------------------------------------------------------------------------------
def lane_fixture(cid):
    with open(os.path.join(FIX, f"{cid}.{LANE}.json"), encoding="utf-8") as f:
        return json.load(f)


def lane_cases(cid, key="cases"):
    return lane_fixture(cid)[key]


def assert_case_notes(case, expect_keys, required=frozenset()):
    """Claims §5 round-3 notes: a non-empty `why`, `today` RED or GREEN, a `red_reason` on every RED case, and no
    `expect` key this module does not read."""
    assert case.get("why"), f"{case['name']}: no why"
    assert case.get("today") in COLOURS, f"{case['name']}: today = {case.get('today')!r}"
    if case["today"] == "RED":
        assert case.get("red_reason"), f"{case['name']}: RED without a red_reason"
    exp = case["expect"]
    unknown = set(exp) - set(expect_keys)
    assert not unknown, f"{case['name']}: expect keys no code here reads: {sorted(unknown)}"
    missing = set(required) - set(exp)
    assert not missing, f"{case['name']}: expect lacks {sorted(missing)}"


@pytest.fixture
def site(tmp_path):
    return Site(tmp_path)


@pytest.fixture(scope="module", autouse=True)
def plugin_ledger_untouched_by_this_module():
    before = _plugin_ledger_sha()
    yield
    assert _plugin_ledger_sha() == before, "the plugin's own .truth/ledger.jsonl changed during this module"


# ---- revision-2 object checks (claims 0.3, R-GATE-04, R-GATE-05) -----------------------------------------------
def assert_k13(obj, extra=()):
    """The K13 key set (plus `error` or `pin` only when the caller names it) and the value rules of claims 0.3 that
    hold on every object: `mode` one of three, `ok` iff skipped or pass, `exit` 2 on an error object, 1 on a fail
    row, else 0 (R-GATE-05, I-17), `status` null exactly when `row_id` is null."""
    want = K13 | frozenset(extra)
    got = set(obj)
    assert got == want, {"missing": sorted(want - got), "extra": sorted(got - want)}
    assert obj["mode"] in MODES, obj["mode"]
    assert isinstance(obj["ok"], bool) and isinstance(obj["skipped"], bool), obj
    assert obj["ok"] is (obj["skipped"] is True or obj["status"] == "pass"), obj
    assert obj["status"] in ("pass", "fail", None), obj["status"]
    assert isinstance(obj["exit"], int) and not isinstance(obj["exit"], bool), obj["exit"]
    want_exit = 2 if "error" in obj else (1 if obj["status"] == "fail" else 0)
    assert obj["exit"] == want_exit, (obj["exit"], want_exit, obj["status"])
    assert isinstance(obj["inputs"], list), obj["inputs"]
    for r in obj["inputs"]:
        assert isinstance(r, dict) and set(r) == {"path", "sha256"} and HEX64.match(r["sha256"]), r
    assert [r["path"] for r in obj["inputs"]] == sorted({r["path"] for r in obj["inputs"]}), obj["inputs"]
    assert obj["input_hash"] is None or HEX64.match(obj["input_hash"]), obj["input_hash"]
    assert obj["resume"] is None or isinstance(obj["resume"], dict), obj["resume"]
    assert obj["row_id"] is None or (isinstance(obj["row_id"], int) and not isinstance(obj["row_id"], bool)), obj
    assert (obj["status"] is None) == (obj["row_id"] is None), obj
    rb = obj["report_bytes"]
    assert rb is None or (isinstance(rb, int) and not isinstance(rb, bool) and rb >= 0), obj
    if "error" in obj:
        assert isinstance(obj["error"], str) and ": " in obj["error"], obj["error"]
        assert TOKEN.match(obj["error"].split(":", 1)[0]), obj["error"]
        assert obj["ok"] is False and obj["status"] is None and obj["checker"] is None, obj


def with_pylinks(site, case):
    """Claims 0.5 PYLINK(name): each `$PYLINK:<name>` in the checker argv becomes a symlink
    <tmp_path>/bin-<k>/<name> -> sys.executable, every name in its own directory (a case-insensitive volume would
    merge python3 and Python3), so the basename the driver sees is this file's literal, never the machine's. The
    links exist before any snapshot is taken."""
    argv, k = [], 0
    for item in case.get("checker") or []:
        m = PYLINK.match(item)
        if m is None:
            argv.append(item)
            continue
        d = mkdir(os.path.join(site.base, f"bin-{k}"))
        k += 1
        link = os.path.join(d, m.group(1))
        os.symlink(PY, link)
        argv.append(link)
    return dict(case, checker=argv)


def run_row_case(site, case):
    """One fixture case: PYLINKs, placeholders, setup verbs, `ledger.py resume` on a copy of G (the resume oracle),
    then the driver as its own `python3 -I` process between two snapshots. Returns (Outcome, expanded case,
    oracle resume answer)."""
    assert_case_notes(case, ROW_EXPECT_KEYS, ROW_EXPECT_REQUIRED)
    assert case["inspection"] is None and case["cwd"] == "cwd" and case["checker"], case["name"]
    case = site.expand(with_pylinks(site, case))
    for step in case.get("setup", []):
        site.apply_setup(step)
    flags = case["flags"]
    oracle = resume_on(take_copy(site), "acme", case_stage(flags), flag_inputs(flags), site.repo)
    before = site.snapshot()
    cmd = site.driver_cmd(flags, checker=case["checker"])
    proc, wall = site.run_driver(cmd, cwd=site.cwd, env=case.get("env") or {})
    after = site.snapshot()
    obj = parse_one_object(proc.stdout)
    return Outcome(proc, wall, obj, list(case["checker"]), before, after), case, oracle


def check_row_case(site, out, case, oracle):
    """Every expectation of one checker-row case. Part A: what the claims pin and revision 1 already does (exit,
    verdict, inputs, resume, one row in both stores, report, argv, exit code, byte counts, seconds, wall clock,
    sentinel, untouched tree). Part B: the row's checker column holds the name (R-GATE-11). Part C: the K13 key
    set, `mode`, the six-key checker object and `name` equal to the column (R-GATE-05, R-GATE-04)."""
    exp, obj, p = case["expect"], out.obj, out.proc
    flags = case["flags"]
    stage = case_stage(flags)
    err = stderr_text(p)[-600:]
    # ---- part A ----
    assert p.returncode == exp["exit"], (p.returncode, exp["exit"], err)
    assert obj.get("exit") == p.returncode, (obj.get("exit"), p.returncode)
    assert "error" not in obj, obj  # a start failure or a timeout is a verdict, never a driver error (C-GATE-10)
    assert obj.get("ok") is exp["ok"], obj
    assert obj.get("status") == exp["status"], obj
    assert obj.get("skipped") is exp["skipped"] is False, obj
    assert obj.get("slug") == "acme" and obj.get("stage") == stage, obj
    digest, rows = oracle_inputs(site.repo, flag_inputs(flags))
    assert digest is not None, "the fixture's inputs must hash"
    assert obj.get("input_hash") == digest and obj.get("inputs") == rows, (obj.get("input_hash"), obj.get("inputs"))
    assert oracle is not None and obj.get("resume") == oracle, (obj.get("resume"), oracle)
    if "resume_skip" in exp:
        assert oracle["skip"] is exp["resume_skip"], oracle
    added = (out.after["gates"] - out.before["gates"], (out.after["count"] or 0) - (out.before["count"] or 0))
    assert exp["rows_added"] == 1 and added == (1, 1), added
    assert_stores_agree(site.repo)
    assert out.after["jsonl"].startswith(out.before["jsonl"] or b""), "old ledger bytes rewritten"
    rec, row = latest_pair(site.repo)
    assert set(rec) == ROW_KEYS and rec["op"] == "gate", rec
    assert obj.get("row_id") == rec["id"] == row["id"], (obj.get("row_id"), rec["id"], row["id"])
    assert rec["slug"] == "acme" and rec["stage"] == stage and rec["status"] == exp["status"], rec
    assert rec["input_hash"] == digest and json.loads(rec["inputs"]) == rows, rec
    assert rec["model"] is None, rec
    report = rec["report"]
    assert isinstance(report, str), rec
    assert obj.get("report_bytes") == len(report.encode("utf-8")), (obj.get("report_bytes"), report[:120])
    if "report_prefix" in exp:
        assert report.startswith(exp["report_prefix"]), (report[:200], exp["report_prefix"])
    if "report_contains" in exp:
        assert exp["report_contains"] in report, (report[:300], exp["report_contains"])
    if "report_after_first_line" in exp:
        head, sep, rest = report.partition("\n")
        assert sep == "\n" and rest == exp["report_after_first_line"], (head, rest[:200])
    if "report_equals" in exp:
        assert report == exp["report_equals"], (report[:200], exp["report_equals"][:200])
    if "report_bytes_lt" in exp:
        assert obj["report_bytes"] < exp["report_bytes_lt"], obj["report_bytes"]
    ch = obj.get("checker")
    assert isinstance(ch, dict), ch
    assert ch.get("argv") == out.tail, (ch.get("argv"), out.tail)
    assert "exit" in ch and ch["exit"] == exp["checker_exit"], (ch.get("exit"), exp["checker_exit"])
    assert (ch["exit"] is None) is (exp["checker_exit"] is None), ch["exit"]
    assert ch["exit"] is None or (isinstance(ch["exit"], int) and not isinstance(ch["exit"], bool)), ch["exit"]
    for key in ("stdout_bytes", "stderr_bytes"):
        v = ch.get(key)
        assert isinstance(v, int) and not isinstance(v, bool) and v >= 0, (key, v)
        if key in exp:
            assert v == exp[key], (key, v, exp[key])
    s = ch.get("seconds")
    assert isinstance(s, float) and round(s, 3) == s, s
    assert 0 <= s <= out.wall, (s, out.wall)
    if "seconds_min" in exp:
        assert s >= exp["seconds_min"], (s, exp["seconds_min"])
    if "max_wall" in exp:
        assert out.wall < exp["max_wall"], (out.wall, exp["max_wall"])
    if "late_sentinel_after" in exp:
        time.sleep(exp["late_sentinel_after"])
        assert not os.path.exists(site.late), "the killed checker's late sentinel appeared: the child outlived the timeout"
    site.assert_untouched(out.before)
    assert os.listdir(site.cwd) == [] and os.listdir(site.home) == [] and os.listdir(site.xdg) == []
    # ---- part B (R-GATE-11): the row's checker column is the checker's name ----
    assert rec["checker"] == row["checker"] == exp["checker_name"], (rec["checker"], exp["checker_name"])
    # ---- part C (R-GATE-05, R-GATE-04): K13, mode, the six-key checker object, name == the column ----
    assert_k13(obj)
    assert obj["mode"] == exp["mode"], obj["mode"]
    assert set(ch) == CHECKER_KEYS_R2, {"missing": sorted(CHECKER_KEYS_R2 - set(ch)),
                                         "extra": sorted(set(ch) - CHECKER_KEYS_R2)}
    assert ch["name"] == exp["checker_name"] == rec["checker"], (ch["name"], exp["checker_name"], rec["checker"])
    return obj


# ---- C-GATE-08: the sandbox shape in the driver's source ---------------------------------------------------------
@pytest.mark.parametrize("case", lane_cases("C-GATE-08"), ids=case_ids)
def test_C_GATE_08_r3_revision_2_shapes_against_the_sandbox_walk(tmp_path, case):
    """@claim C-GATE-08 — round 3: the walk is unchanged and the revision-2 build must fit inside it. Each case
    appends valid Python to the real gate_phase.py (append forms, so no anchor drifts when the build rewrites the
    file), writes the copy under tmp_path and walks it: `import dashboard_match`, `from dashboard_match import
    scan` and a by-path load through exec_module fail rules (c)/(b) (the driver never imports a checker, R-GATE-04;
    the one sibling import is `ledger`); a `--resume-only` answer through a `ledger.py resume` child and a
    `--pin-input` hash through a `shasum` child each add a second subprocess call site (rule (a), Q6); a read-only
    pull-pin reader (open for reading, `re`) passes, since no rule forbids it. today: GREEN on every case (the walk
    bites; the revision-1 driver plus the reader passes)."""
    assert_case_notes(case, WALK_EXPECT_KEYS)
    assert case["mutate"] is not None and case["mutate"].get("file") == "driver", case["name"]
    text = read_text(SCRIPT)
    mutant = tmp_path / f"gate_phase_{case['name']}.py"
    mutant.write_text(mutate_text(text, case["mutate"]), encoding="utf-8")
    # Re-pinned by the round-5 retire commit (claims C-GATE-08 round 4: "rule (d) of this predicate retired", R-GATE-13,
    # revision 7: the driver compares both stores, so its text names ledger.jsonl and ledger.db): the walk's rule (d)
    # problems leave this predicate; every other rule stands, and every case keeps its expectation.
    problems = [p for p in walk_driver(mutant.read_text(encoding="utf-8")) if not STORE_LITERAL_PROBLEM.match(p)]
    assert not any(p.startswith("syntax error") for p in problems), problems
    if case["expect"]["walk_ok"]:
        assert problems == [], problems
    else:
        assert_named_problem(case, problems)


def test_C_GATE_08_r3_walk_self_check_on_the_sample_text():
    """@claim C-GATE-08 — GREEN-TODAY: self-check of the walk on the locked SAMPLE_DRIVER text (reads no driver;
    sits beside the driver cases above). The sample passes, every round-3 mutant applied to the sample fails for
    the rule its case names (never a syntax error), and the known-good reader appended to the sample still passes,
    so each planted shape is shown to bite whatever the driver looks like."""
    assert walk_driver(SAMPLE_DRIVER) == []
    misses = []
    for case in lane_cases("C-GATE-08"):
        problems = walk_driver(mutate_text(SAMPLE_DRIVER, case["mutate"]))
        if any(p.startswith("syntax error") for p in problems):
            misses.append((case["name"], "syntax error", problems))
        elif case["expect"]["walk_ok"]:
            if problems:
                misses.append((case["name"], "walk_ok", problems))
        else:
            want = case["expect"]["problem_contains"]
            if not any(want in p for p in problems):
                misses.append((case["name"], want, problems))
    assert misses == [], misses


# ---- C-GATE-09: a timeout kills the checker and records a fail row -----------------------------------------------
@pytest.mark.parametrize("case", lane_cases("C-GATE-09"), ids=case_ids)
def test_C_GATE_09_r3_timeout_kills_records_a_fail_row_k13_and_names_the_checker(site, case):
    """@claim C-GATE-09 — round 3 (R-GATE-04 revision 2): under `--timeout n` a checker still running after n
    seconds is killed, one that ignores SIGTERM included; one fail row lands whose report starts `TIMEOUT after
    <n>s` with <n> exactly as typed (`1`, `1.5`, `1.0`, `0.50`, `.5`, `1e0`), the captured partial output follows
    on the next line under C-GATE-07's rule (stdout first, then the stderr separator and stderr, each decoded as
    UTF-8 with replacement; stdout capped at 65 536 bytes with the truncation note, stderr at its first 4 096
    bytes; the byte counts stay raw: uncapped, counted in bytes before decoding), the driver exits 1 with ok false
    and no error key, checker.exit is null, checker.seconds >= n, the whole run ends inside n + 2 s of the test's
    clock and a sentinel due after the kill never appears. The object is K13 with mode `checker` and a six-key
    checker object; case (i) pins checker.name = basename(sys.executable) (the `-c` form names the interpreter) and
    every case pins it equal to the row's checker column. The known-good short sleep passes. today: RED, key set
    only (no `mode`, no `checker.name`); every assertion ahead of the key set passes."""
    out, case, oracle = run_row_case(site, case)
    check_row_case(site, out, case, oracle)


# ---- C-GATE-10: a checker that cannot start, and the default timeout ---------------------------------------------
@pytest.mark.parametrize("case", lane_cases("C-GATE-10"), ids=case_ids)
def test_C_GATE_10_r3_cannot_start_is_a_fail_row_that_names_the_checker(site, case):
    """@claim C-GATE-10 — round 3 (R-GATE-04, I-8: every start failure): a missing file, a 0644 script, a
    directory, a path through a regular file (ENOTDIR), a 0755 file of garbage bytes (ENOEXEC) and a plain text
    file as argv[0] each land exactly one fail row whose report starts `CANNOT START: ` with the OS text, the
    driver exits 1 with no error key (a verdict, not a driver error) and checker == {name, argv, exit: null,
    stdout_bytes: 0, stderr_bytes: 0, seconds: float}; the name is this file's literal (R-GATE-11: basename(argv[0]),
    or the script when argv[0] is an interpreter, so a missing `python3` followed by `check.py` names `check.py`)
    and equals the row's checker column. A missing binary run with --force over a passed gate still lands its row
    and exits 1. SLEEP(1) with no --timeout passes (no premature kill). today: RED; (f), (g), (h) are GREEN on the
    row (revision 1 catches every OSError) and RED on the key set and `name`, like every re-expressed case."""
    out, case, oracle = run_row_case(site, case)
    check_row_case(site, out, case, oracle)


@pytest.mark.parametrize("case", lane_cases("C-GATE-10", "probe_cases"), ids=case_ids)
def test_C_GATE_10_r3_e_probe_hands_the_timeout_to_subprocess_run_and_prints_k13(site, case):
    """@claim C-GATE-10 (e) — round 3: the default the help names is the default the run uses. The locked probe
    (claims 0.6, Q8: its own `python3 -I -B` process under tmp_path, the only process that imports the driver)
    wraps subprocess.run, calls gate_phase.main with the default flags plus the case's flags and a `python3 -c
    pass` checker, and records the timeout= of each call: no --timeout -> [600.0], `--timeout 7` -> [7.0],
    `--timeout 1.5` -> [1.5] (this file's literals), one call, code 0, one pass row in both stores, no new
    gate_phase.* or ledger.* entry under the scripts dir's __pycache__. Revision 2: the probe's stdout is one K13
    object, mode `checker`, and its six-key checker object is named basename(sys.executable), the row's column.
    today: RED, key set only."""
    assert case.get("why") and case.get("today") in COLOURS, case["name"]
    assert case["today"] == "GREEN" or case.get("red_reason"), case["name"]
    want = site.expand(case["object"])
    assert set(want) == {"mode", "checker_name"}, want
    scripts_dir = os.path.dirname(os.path.abspath(SCRIPT))
    probe_dir = mkdir(os.path.join(site.base, "probe"))
    probe = os.path.join(probe_dir, "probe.py")
    write_file(probe, PROBE_TEXT)
    out_path = os.path.join(probe_dir, "out.json")
    cache_before = _pycache_entries(scripts_dir)
    before = site.snapshot()
    cmd = [PY, "-I", "-B", probe, scripts_dir, site.repo, out_path, *case["extra_flags"]]
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": site.home, "XDG_CACHE_HOME": site.xdg}
    t0 = time.monotonic()
    p = subprocess.run(cmd, cwd=site.cwd, env=env, capture_output=True, timeout=TIMEOUT)
    wall = time.monotonic() - t0
    assert p.returncode == 0, (p.returncode, stderr_text(p)[-600:])
    obj = parse_one_object(p.stdout)
    with open(out_path, encoding="utf-8") as f:
        probe_out = json.load(f)
    assert probe_out == case["expect"], (probe_out, case["expect"])
    assert len(probe_out["timeouts"]) == 1 and isinstance(probe_out["timeouts"][0], float), probe_out
    assert obj.get("ok") is True and obj.get("status") == "pass" and obj.get("exit") == 0, obj
    assert obj.get("skipped") is False and "error" not in obj, obj
    ch = obj.get("checker")
    assert isinstance(ch, dict) and ch.get("exit") == 0, ch
    tail = ch.get("argv")
    assert isinstance(tail, list) and tail[1:] == ["-c", "pass"] and os.path.samefile(tail[0], PY), tail
    s = ch.get("seconds")
    assert isinstance(s, float) and round(s, 3) == s and 0 <= s <= wall, (s, wall)
    after = site.assert_untouched(before)
    assert after["gates"] - before["gates"] == 1 and (after["count"] or 0) - (before["count"] or 0) == 1, (before, after)
    assert_stores_agree(site.repo)
    rec = gate_records(site.repo)[-1][1]
    assert rec["id"] == obj.get("row_id") and rec["status"] == "pass", rec
    assert sqlite_gate_count(site.repo) == 1, sqlite_gate_count(site.repo)
    assert _pycache_entries(scripts_dir) == cache_before, (cache_before, _pycache_entries(scripts_dir))
    assert os.listdir(site.cwd) == [] and os.listdir(site.home) == [] and os.listdir(site.xdg) == []
    # ---- revision 2 (R-GATE-11, R-GATE-05, R-GATE-04) ----
    assert rec["checker"] == want["checker_name"], (rec["checker"], want["checker_name"])
    assert_k13(obj)
    assert obj["mode"] == want["mode"], obj["mode"]
    assert set(ch) == CHECKER_KEYS_R2, sorted(ch)
    assert ch["name"] == want["checker_name"] == rec["checker"], (ch["name"], want["checker_name"])


# ---- C-GATE-11: the checker object, and the checker's name per R-GATE-11 ----------------------------------------
@pytest.mark.parametrize("case", lane_cases("C-GATE-11"), ids=case_ids)
def test_C_GATE_11_r3_checker_object_tells_the_truth_and_names_the_checker(site, case):
    """@claim C-GATE-11 — round 3 (R-GATE-04, R-GATE-11, I-6, Q17): checker.argv equals the tail (a `--` inside
    it stays), checker.exit the returncode (-9 for a SIGKILL while the driver exits 1), the byte counts raw on
    every row (70000/5000 past the cap; invalid UTF-8 and multi-byte text count in bytes, before any decode; a
    checker that fails or dies keeps both counts), seconds a float with three decimals inside the test's clock;
    checker.name and the row's checker column hold one string: basename(argv[0]) unless it is exactly python,
    python3 or python3.<digits> (with or without .exe, case-sensitive), then the first later element without a
    leading `-`; the `-c` form and the no-such-element case name the interpreter, while a `-c` after the script
    is the script's own option; python2, python3.1.2, python3.14t and ipython name themselves; a dash inside
    a script's name (spec-check.py) is no option marker; never the output, PATH or the link's target.
    Interpreters are PYLINKs, so every expected name is this file's literal.
    today: RED; (f), (f2), (g), (h), (h2), (h3), (h4), (m), (n), (o), (q) on the row's column (revision 1 writes
    the interpreter's basename), the rest on the key set alone (GREEN on the row)."""
    out, case, oracle = run_row_case(site, case)
    check_row_case(site, out, case, oracle)


def test_C_GATE_11_r3_seconds_carries_three_decimals_of_the_checkers_wall_time(site):
    """@claim C-GATE-11 — round 3 review (R-GATE-04: `seconds` = wall time to 3 decimals): twelve passing runs of a
    checker that sleeps 0.05 s, each on its own stage so none resumes. Every answer carries checker.seconds as a
    float equal to its own rounding to three decimals, inside [0.05, wall] (the checker's sleep is a floor, the
    test's clock a ceiling). Across the twelve, at least one value has a nonzero thousandths digit: a driver that
    rounds to one or two decimals, or floors to 10 ms, only ever prints multiples of 0.01, so it cannot show one
    (twelve honest three-decimal timings all landing on a multiple of 10 ms has odds near 1e-12). A constant, an
    int, a timestamp or any value under the sleep (a timing around the ledger write instead of the checker)
    reads red on the floor or on the rounding. today: GREEN (revision 1 already rounds to three decimals)."""
    seen = []
    for k in range(12):
        flags = ["--stage", f"s{k}", "--input", "docs/acme-spec.md", "--input", "docs/acme-design.md"]
        p, wall, tail = site.run(flags=flags, checker=[PY, "-c", "import time; time.sleep(0.05)"])
        assert p.returncode == 0, (k, p.returncode, stderr_text(p)[-300:])
        obj = parse_one_object(p.stdout)
        ch = obj.get("checker")
        assert isinstance(ch, dict) and ch.get("exit") == 0 and ch.get("argv") == tail, (k, ch)
        s = ch.get("seconds")
        assert isinstance(s, float) and round(s, 3) == s, (k, s)
        assert 0.05 <= s <= wall, (k, s, wall)
        seen.append(s)
    assert any(round(s * 1000) % 10 for s in seen), seen
    assert os.listdir(site.cwd) == [] and os.listdir(site.home) == [] and os.listdir(site.xdg) == []
