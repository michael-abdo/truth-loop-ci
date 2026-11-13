"""Tests for gate_phase.py `--resume-only` (truth-loop v2, gate-phase round 3, revision 2 of the spec).

Claim: docs/specs/gate-phase-claims.md, C-GATE-27 · `--resume-only` answers the resume question and touches
nothing. Every test names the claim in its name and carries an `@claim C-GATE-27` tag in its docstring. The
known-bad fixture is fixtures/known-bad/C-GATE-27.resume-only.json (claims_check maps a fixture to the id its name
starts with); its cases drive the parametrized tests below and its `today` field says which half each case is.

Shared helpers come from test_gate_phase.py by explicit import, never copied and never a test function: the Site
world under tmp_path (G, the empty launch cwd, HOME, XDG_CACHE_HOME), the driver command line and runner, the
`ledger.py resume` oracle on a copy of G, the snapshots and the usage-refusal check. Only what this claim adds
lives here: K13 (the twelve keys plus `mode`), the `.truth/` rule, the no-subprocess instrument, the case checks.
A case may carry its own `slug` (default `acme`): (l2) asks as `beta`, so the slug that reaches the resume shows.

Evidence floor (claims §0.6): every driver run is its own `[sys.executable, "-I", SCRIPT, ...]` process from an
empty cwd, with HOME and XDG_CACHE_HOME pointed at other empty directories. Every run case reads the exit code AND
stdout parsed whole AND, through the test's own reads, the jsonl bytes, the sqlite `gate` count and every entry
under G/.truth/. The resume oracle is `ledger.py resume`, run by the test as its own `python3 -I` process on a copy
of G taken right before the driver runs (R17); input digests and rows come from the bytes the test wrote (0.1).

The `.truth/` rule (claims 0.4, Q3, and the predicate's "the ledger files are byte-identical before and after"):
an entry that existed before the run is byte-identical after it, mode included, with no exemption; nothing is
removed; a new entry is one ledger.py's own resume created on the copy (the same bytes, or for `ledger.db` a store
with no row in any table), or a `ledger.jsonl` of 0 bytes ("an empty ledger"). The copy's own resume must leave
every existing entry alone (measured: it does, in every case); `prepare` fails loudly when it ever does not,
because the byte-identical rule would then hold for no driver that asks ledger.py, and the claim needs its
exception first.

No subprocess (the predicate's "No subprocess starts"): the `starts_no_subprocess` cases run the driver through
NOFORK, a `python3 -I -c` prelude that lowers RLIMIT_NPROC to 1 (any fork at the OS level fails with EAGAIN), adds
an audit hook that marks every Python-level start attempt on stderr and refuses it, and then runs the driver in the
same process; the case fails on a mark or on any check the blocked start breaks. The instrument proves itself in
test_C_GATE_27_nofork_instrument_self_check (green today); where it cannot block and mark a start, the per-case
runs skip and say so, and a skip never reads as a pass. Limits: a start made from C code whose failure the driver
swallows is blocked but leaves no mark; on Linux the same limit also stops a new thread, which the answer needs none of.

Red today: gate_phase.py implements revision 1, whose parser knows no `--resume-only`, so every run case ends as a
usage refusal (stdout 0 bytes, exit 2) and reads red at the stdout parse. The refusal cases (i)-(j2) read green by
accident for the same reason; a build that learns the flag and forgets a refusal reads red there.

Override, for the mutation sweep only: GATE_PHASE_SCRIPT=<a mutated copy named gate_phase.py, with ledger.py beside
it>; test_gate_phase reads it at import, so both files run the same driver.
"""
import errno
import json
import os
import pathlib
import sqlite3
import stat
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_gate_phase import (  # noqa: E402  explicit names only; `site` and the ledger guard are re-exported fixtures
    DEFAULT_INPUTS, HEX64, K12, PY, SCRIPT, TIMEOUT, TOKEN, Outcome, case_ids, case_stage, check_refusal, fixture,
    flag_inputs, oracle_inputs, parse_one_object, plugin_ledger_untouched, resume_on, run_setup_and_pre_runs,
    sha256_path, site, stderr_text, take_copy)

__all__ = ["plugin_ledger_untouched", "site"]  # pytest fixtures used by name

CLAIM = "C-GATE-27"
MODE = "resume-only"
K13 = K12 | {"mode"}  # claims 0.3: revision 2 adds `mode` to the twelve
# Retire commit (round 5), claims round-4 rows `assert_k13` and `ERROR_TOKENS`: a resume-only object carries KS =
# K13 + `input_stamp` (R-GATE-05, claims 0.7 KS), and the error tokens are the eight of R-GATE-05 in probe order (T8).
KS = K13 | {"input_stamp"}
MODES = {"checker", "inspection", "resume-only"}
ERROR_TOKENS = tuple(t + ": " for t in ("input_missing", "input_unreadable", "same_model", "report_unreadable",
                                        "ledger_unwritable", "ledger_stale", "inputs_changed", "internal_error"))
RED_REASON = "usage refusal: the parser knows no `--resume-only`; stdout 0 bytes, exit 2"  # the claim's B_f text
PASSED = "latest gate passed on these inputs"

DOC = fixture("C-GATE-27.resume-only")
CASES = DOC["cases"]

# Each fixture branch, with the expectation keys it must carry and may carry; a key outside these sets is a key
# nobody reads, so it fails the case instead of passing silently.
ANSWER_REQUIRED = frozenset({"exit", "mode", "ok", "skipped", "status", "row_id", "report_bytes", "checker_null",
                             "rows_added", "ledger_bytes_unchanged", "resume_oracle", "resume_skip", "resume_reason",
                             "resume_keys", "inputs_oracle", "sentinel", "tree_equal", "cwd_home_empty"})
ANSWER_OPTIONAL = frozenset({"resume_gate_id", "resume_changed", "stdout_equal_to_previous"})
ERROR_REQUIRED = frozenset({"exit", "mode", "ok", "skipped", "status", "row_id", "report_bytes", "checker_null",
                            "rows_added", "ledger_bytes_unchanged", "error_prefix", "resume_null", "inputs_hashed",
                            "sentinel", "tree_equal", "cwd_home_empty"})
REFUSAL_REQUIRED = frozenset({"exit", "stdout_empty", "rows_added", "truth_dir", "tree_equal", "stderr_contains",
                              "sentinel", "cwd_home_empty"})
EXPECT_SHAPE = {"answer": (ANSWER_REQUIRED, frozenset(ANSWER_OPTIONAL)), "error": (ERROR_REQUIRED, frozenset()),
                "refusal": (REFUSAL_REQUIRED, frozenset())}

# NOFORK, two layers in the driver's own process (`python3 -I -c NOFORK SCRIPT ARGS...`), then the driver runs
# in place through runpy (same pid, `-I` kept, argv passed through):
#   LIMIT  RLIMIT_NPROC 1: this user already runs more than one process, so any fork at the OS level (C code
#          included) fails with EAGAIN;
#   HOOK   an audit hook: every Python-level attempt to start a process writes `NOFORK: <event>` to fd 2 and is
#          refused, so a driver that tries and swallows the failure still leaves the mark the test reads.
NOFORK_LIMIT = ("import os, resource, runpy, sys\n"
                "soft, hard = resource.getrlimit(resource.RLIMIT_NPROC)\n"
                "resource.setrlimit(resource.RLIMIT_NPROC, (1, hard))\n")
NOFORK_HOOK = ("STARTS = {'subprocess.Popen', 'os.fork', 'os.forkpty', 'os.posix_spawn', 'os.spawn', 'os.system',\n"
               "          'os.exec', 'os.startfile', 'pty.spawn'}\n"
               "def nofork(event, args):\n"
               "    if event in STARTS:\n"
               "        os.write(2, ('NOFORK: ' + event + '\\n').encode())\n"
               "        raise PermissionError('NOFORK: no process may start: ' + event)\n"
               "sys.addaudithook(nofork)\n")
NOFORK_RUN = "sys.argv = sys.argv[1:]\nrunpy.run_path(sys.argv[0], run_name='__main__')\n"
NOFORK = NOFORK_LIMIT + NOFORK_HOOK + NOFORK_RUN
MARK = b"NOFORK: "

# The instrument's own probe: four ways to start a process; each records whether one started. The commands are
# fixed literals ("exit 0", `-c pass`): no input reaches them, so os.system here runs no caller text.
FORK_PROBE = r'''
import json, os, resource, subprocess, sys
out = {"pid": os.getpid(), "isolated": sys.flags.isolated, "argv": sys.argv[1:],
       "nproc_soft": resource.getrlimit(resource.RLIMIT_NPROC)[0]}
def attempt(name, fn):
    try:
        out[name] = bool(fn())
    except OSError as e:
        out[name] = False
        out[name + "_errno"] = e.errno
def via_subprocess():
    return subprocess.run([sys.executable, "-c", "pass"], capture_output=True, timeout=30).returncode == 0
def via_fork():
    pid = os.fork()
    if pid == 0:
        os._exit(0)
    os.waitpid(pid, 0)
    return True
def via_posix_spawn():
    pid = os.posix_spawn(sys.executable, [sys.executable, "-c", "pass"], dict(os.environ))
    os.waitpid(pid, 0)
    return True
def via_system():
    return os.system("exit 0") == 0
attempt("subprocess", via_subprocess)
attempt("fork", via_fork)
attempt("posix_spawn", via_posix_spawn)
attempt("system", via_system)
print(json.dumps(out))
'''
STARTERS = ("subprocess", "fork", "posix_spawn", "system")
STARTER_EVENTS = {"subprocess": "subprocess.Popen", "fork": "os.fork", "posix_spawn": "os.posix_spawn",
                  "system": "os.system"}


# ---- fixture branches ---------------------------------------------------------------------------------------
def case_kind(exp):
    if exp.get("stdout_empty"):
        return "refusal"
    if "error_prefix" in exp:
        return "error"
    return "answer"


def expect_shape(exp):
    kind = case_kind(exp)
    required, optional = EXPECT_SHAPE[kind]
    keys = set(exp)
    assert required <= keys <= required | optional, (kind, "unread keys", sorted(keys - required - optional),
                                                     "missing keys", sorted(required - keys))
    return kind


RUN_CASES = [c for c in CASES if case_kind(c["expect"]) != "refusal"]
ANSWER_CASES = [c for c in CASES if case_kind(c["expect"]) == "answer"]


# ---- K13 (claims 0.3) -------------------------------------------------------------------------------------------
def assert_k13(obj, with_error):
    """Re-pinned by the round-5 retire commit (claims round-4 row `assert_k13`): KS of claims 0.7 on a resume-only
    object, `input_stamp` a digest exactly when `input_hash` is one, null exactly when it is null."""
    expected = KS | ({"error"} if with_error else set())
    assert set(obj) == expected, ("extra", sorted(set(obj) - expected), "missing", sorted(expected - set(obj)))
    assert obj["mode"] in MODES, obj["mode"]
    assert isinstance(obj["skipped"], bool) and isinstance(obj["ok"], bool), obj
    assert type(obj["exit"]) is int, obj["exit"]
    assert obj["status"] in ("pass", "fail", None), obj["status"]
    assert obj["ok"] is (obj["skipped"] is True or obj["status"] == "pass"), obj
    assert not (obj["status"] == "fail" and obj["ok"]) and not (with_error and obj["ok"]), obj
    assert isinstance(obj["inputs"], list), obj["inputs"]
    for r in obj["inputs"]:
        assert isinstance(r, dict) and set(r) == {"path", "sha256"} and HEX64.match(str(r["sha256"])), r
    assert [r["path"] for r in obj["inputs"]] == sorted({r["path"] for r in obj["inputs"]}), obj["inputs"]
    assert obj["input_hash"] is None or (isinstance(obj["input_hash"], str) and HEX64.match(obj["input_hash"])), obj
    assert (obj["input_stamp"] is None) is (obj["input_hash"] is None), ("KS: input_stamp null exactly when "
                                                                         "input_hash is", obj)
    assert obj["input_stamp"] is None or (isinstance(obj["input_stamp"], str) and HEX64.match(obj["input_stamp"])), obj
    assert obj["resume"] is None or isinstance(obj["resume"], dict), obj["resume"]
    assert obj["row_id"] is None or type(obj["row_id"]) is int, obj["row_id"]
    assert obj["report_bytes"] is None or type(obj["report_bytes"]) is int, obj["report_bytes"]
    if with_error:
        assert isinstance(obj["error"], str) and ": " in obj["error"], obj["error"]
        assert TOKEN.match(obj["error"].split(":", 1)[0]), obj["error"]
        assert obj["exit"] == 2 and obj["ok"] is False and obj["status"] is None and obj["row_id"] is None, obj


# ---- everything under G/.truth/, read by the test itself ----------------------------------------------------------
def entry_of(full):
    st = os.lstat(full)
    if stat.S_ISLNK(st.st_mode):
        return ("link", os.readlink(full))
    if stat.S_ISDIR(st.st_mode):
        return ("dir", stat.S_IMODE(st.st_mode))
    if stat.S_ISREG(st.st_mode):
        return ("file", sha256_path(full), st.st_size, stat.S_IMODE(st.st_mode))
    return ("other", stat.S_IFMT(st.st_mode))


def truth_state(repo):
    """{rel: entry} for R/.truth itself (".") and every entry under it; {} when R/.truth is absent."""
    top = os.path.join(repo, ".truth")
    if not os.path.lexists(top):
        return {}
    out = {".": entry_of(top)}
    if out["."][0] != "dir":
        return out
    for d, subdirs, names in os.walk(top):
        subdirs.sort()
        for n in sorted(subdirs) + sorted(names):
            full = os.path.join(d, n)
            out[os.path.relpath(full, top)] = entry_of(full)
    return out


def store_is_empty(path):
    """True when the sqlite file holds no row in any table (opened read-only); False when it cannot be read."""
    try:
        con = sqlite3.connect(f"{pathlib.Path(path).as_uri()}?mode=ro", uri=True)
        try:
            names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
            return all(con.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0] == 0 for n in names)
        finally:
            con.close()
    except sqlite3.Error:
        return False


def assert_truth_rule(repo, before, after, oracle):
    """The `.truth/` rule of the module docstring: nothing written, beyond what ledger.py's own open creates."""
    created = set(oracle.truth_after) - set(oracle.truth_before)
    removed = sorted(set(before) - set(after))
    assert not removed, f"entries under .truth/ removed: {removed}"
    changed = [(k, before[k], after[k]) for k in sorted(before) if after[k] != before[k]]
    assert not changed, f"entries under .truth/ changed: {changed}"
    for k in sorted(set(after) - set(before)):
        v = after[k]
        if k == "ledger.jsonl" and v[0] == "file" and v[2] == 0:
            continue  # an empty ledger (0.4, Q3)
        assert k in created, f".truth/{k} is new and ledger.py's own open does not create it: {v}"
        if k == "ledger.db":
            assert v[0] == "file" and store_is_empty(os.path.join(repo, ".truth", k)), f"a new ledger.db with rows: {v}"
        else:
            assert v == oracle.truth_after[k], (k, v, oracle.truth_after[k])


# ---- one case: setup, the oracle on a copy, the run(s) --------------------------------------------------------
class Oracle:
    """ledger.py's own resume answer on a copy of G taken right before the driver runs, and the .truth/ entries of
    that copy before and after it (what ledger.py's own open creates or touches, claims 0.4)."""

    def __init__(self, resume, truth_before, truth_after):
        self.resume, self.truth_before, self.truth_after = resume, truth_before, truth_after


def prepare(site, case):
    run_setup_and_pre_runs(site, case)
    for step in case.get("setup_after_pre_runs", []):
        site.apply_setup(step)
    if case_kind(case["expect"]) == "refusal":
        return None
    flags = case["flags"]
    copy = take_copy(site)
    truth_before = truth_state(copy)
    resume = resume_on(copy, case.get("slug", "acme"), case_stage(flags), flag_inputs(flags), site.repo)
    truth_after = truth_state(copy)
    touched = sorted(k for k in truth_before if truth_after.get(k) != truth_before[k])
    assert not touched, (f"ledger.py's own resume changed existing .truth/ entries {touched}: the claim's "
                         "byte-identical rule then holds for no driver that asks ledger.py (Q3 needs its exception)")
    return Oracle(resume, truth_before, truth_after)


def parse_answer(proc):
    assert proc.stdout.strip(), f"no stdout object (exit {proc.returncode}): {stderr_text(proc)[-300:]!r}"
    return parse_one_object(proc.stdout)


def drive(site, case, times=1, wrap=False):
    """Run the case's command line `times` times; every Outcome shares the snapshot taken before the first run."""
    cmd = site.driver_cmd(case["flags"], checker=case["checker"], inspection=case["inspection"],
                          slug=case.get("slug", "acme"))
    if wrap:
        assert cmd[:3] == [PY, "-I", SCRIPT], cmd[:3]
        cmd = [PY, "-I", "-c", NOFORK] + cmd[2:]
    cwd = site.elsewhere if case.get("cwd") == "elsewhere" else site.cwd
    tail = list(case["checker"]) if case["checker"] is not None else None
    refusal = case_kind(case["expect"]) == "refusal"
    before = site.snapshot()
    truth_before = truth_state(site.repo)
    outs = []
    for _ in range(times):
        proc, wall = site.run_driver(cmd, cwd=cwd, env=case.get("env") or {})
        if wrap:
            assert MARK not in proc.stderr, f"the driver tried to start a process: {stderr_text(proc)[-400:]!r}"
        truth_after = truth_state(site.repo)
        after = site.snapshot()
        out = Outcome(proc, wall, None if refusal else parse_answer(proc), tail, before, after)
        out.truth_before, out.truth_after = truth_before, truth_after
        outs.append(out)
    return outs


# ---- the checks --------------------------------------------------------------------------------------------------
def check_nothing_written(site, case, out, oracle):
    """E2 + the `.truth/` rule + the universal checks: no row, ledger bytes equal, TREE(G) and the empty dirs."""
    exp = case["expect"]
    added_jsonl = out.after["gates"] - out.before["gates"]
    added_db = (out.after["count"] or 0) - (out.before["count"] or 0)  # absent db or table counts as 0
    assert added_jsonl == added_db == exp["rows_added"] == 0, (added_jsonl, added_db)
    assert exp["ledger_bytes_unchanged"] is True
    assert (out.after["jsonl"] or b"") == (out.before["jsonl"] or b""), (out.before["jsonl"], out.after["jsonl"])
    assert_truth_rule(site.repo, out.truth_before, out.truth_after, oracle)
    site.assert_untouched(out.before)
    assert exp["cwd_home_empty"] is True
    assert os.listdir(site.cwd) == [] and os.listdir(site.home) == [] and os.listdir(site.xdg) == [], site.listings()
    assert os.path.exists(site.sentinel) is exp["sentinel"] is False
    assert exp["tree_equal"] is True
    assert out.after["tree"] == out.before["tree"] and out.after["mtimes"] == out.before["mtimes"]


def check_answer(site, case, out, oracle):
    exp, obj, p = case["expect"], out.obj, out.proc
    flags = case["flags"]
    assert_k13(obj, with_error=False)
    assert obj["mode"] == exp["mode"] == MODE, obj["mode"]
    assert obj["exit"] == p.returncode == exp["exit"] == 0, (obj["exit"], p.returncode, stderr_text(p)[-400:])
    assert obj["slug"] == case.get("slug", "acme") and obj["stage"] == case_stage(flags), (obj["slug"], obj["stage"])
    assert exp["status"] is None and exp["row_id"] is None and exp["report_bytes"] is None
    assert obj["status"] is None and obj["row_id"] is None and obj["report_bytes"] is None, obj
    assert exp["checker_null"] is True and obj["checker"] is None, obj["checker"]
    assert obj["skipped"] is exp["skipped"], (obj["skipped"], exp["skipped"], obj["resume"])
    assert obj["ok"] is obj["skipped"] is exp["ok"], (obj["ok"], obj["skipped"])
    res = obj["resume"]
    assert isinstance(res, dict), res
    assert sorted(res) == exp["resume_keys"], (sorted(res), exp["resume_keys"])
    assert res["skip"] is exp["resume_skip"] is exp["skipped"], res
    assert res["reason"] == exp["resume_reason"], res
    if "resume_gate_id" in exp:
        assert type(res["gate_id"]) is int and res["gate_id"] == exp["resume_gate_id"], res
    if "resume_changed" in exp:
        assert res["changed"] == exp["resume_changed"], res
    assert exp["resume_oracle"] is True and oracle.resume is not None, "ledger.py resume gave no answer on the copy"
    assert res == oracle.resume, (res, oracle.resume)
    assert obj["skipped"] is oracle.resume["skip"], (obj["skipped"], oracle.resume)
    digest, rows = oracle_inputs(site.repo, flag_inputs(flags))
    assert exp["inputs_oracle"] is True and digest is not None
    assert obj["input_hash"] == digest and obj["inputs"] == rows, (obj["input_hash"], obj["inputs"], digest, rows)
    assert res["input_hash"] == digest, (res["input_hash"], digest)
    check_nothing_written(site, case, out, oracle)


def check_error(site, case, out, oracle):
    exp, obj, p = case["expect"], out.obj, out.proc
    assert_k13(obj, with_error=True)
    assert exp["error_prefix"].startswith(ERROR_TOKENS), exp["error_prefix"]
    assert obj["error"].startswith(exp["error_prefix"]), (obj["error"], exp["error_prefix"])
    assert obj["mode"] == exp["mode"] == MODE, obj["mode"]
    assert exp["resume_null"] is True and obj["resume"] is None, obj["resume"]
    assert obj["exit"] == p.returncode == exp["exit"] == 2, (obj["exit"], p.returncode, stderr_text(p)[-400:])
    assert obj["ok"] is exp["ok"] is False and obj["skipped"] is exp["skipped"] is False, obj
    assert exp["status"] is None and exp["row_id"] is None and exp["report_bytes"] is None
    assert obj["status"] is None and obj["row_id"] is None and obj["report_bytes"] is None, obj
    assert exp["checker_null"] is True and obj["checker"] is None, obj["checker"]
    assert obj["slug"] == case.get("slug", "acme") and obj["stage"] == case_stage(case["flags"]), (obj["slug"],
                                                                                                    obj["stage"])
    # 0.3 + R-GATE-05: the inputs hash first. A ledger fault arrives after that, so the error object carries the
    # digest of the bytes on disk and both rows (C-GATE-28 (q) pins the same pair); a missing input stops before
    # any hashing, so there the digest is null and the rows are empty.
    assert exp["inputs_hashed"] is exp["error_prefix"].startswith("ledger_unwritable"), exp
    if exp["inputs_hashed"]:
        digest, rows = oracle_inputs(site.repo, flag_inputs(case["flags"]))
        assert digest is not None and (obj["input_hash"], obj["inputs"]) == (digest, rows), (obj["input_hash"],
                                                                                           obj["inputs"], digest, rows)
    else:
        assert obj["input_hash"] is None and obj["inputs"] == [], obj
    check_nothing_written(site, case, out, oracle)


def judge(site, case, outs, oracle):
    exp = case["expect"]
    kind = case_kind(exp)
    if kind == "refusal":
        check_refusal(site, outs[0], case)
        assert os.path.exists(site.sentinel) is exp["sentinel"] is False
        return
    check = check_answer if kind == "answer" else check_error
    for out in outs:
        check(site, case, out, oracle)
    if exp.get("stdout_equal_to_previous"):
        assert len(outs) == 2 and outs[1].proc.stdout == outs[0].proc.stdout, (outs[0].proc.stdout,
                                                                                outs[1].proc.stdout)


def run_case(site, case, wrap=False):
    case = site.expand(case)
    expect_shape(case["expect"])
    oracle = prepare(site, case)
    times = 2 if case["expect"].get("stdout_equal_to_previous") else 1
    judge(site, case, drive(site, case, times=times, wrap=wrap), oracle)


# ---- the no-subprocess instrument -----------------------------------------------------------------------------------
def fork_probe(base, prelude):
    """Run FORK_PROBE (with two pass-through args) directly (prelude None) or under a prelude; returns
    (popen pid, probe record, stderr bytes)."""
    probe = os.path.join(base, "fork_probe.py")
    with open(probe, "w", encoding="utf-8") as f:
        f.write(FORK_PROBE)
    head = [PY, "-I", "-c", prelude] if prelude else [PY, "-I"]
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": base}
    with subprocess.Popen(head + [probe, "--flag", "value"], cwd=base, env=env, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as p:
        out, err = p.communicate(timeout=TIMEOUT)
    assert p.returncode == 0, (p.returncode, err.decode("utf-8", "replace")[-400:])
    return p.pid, json.loads(out.decode("utf-8")), err


@pytest.fixture(scope="session")
def nofork_blocks(tmp_path_factory):
    _, rec, err = fork_probe(str(tmp_path_factory.mktemp("nofork")), NOFORK)
    return not any(rec[s] for s in STARTERS) and all(
        MARK + STARTER_EVENTS[s].encode() in err for s in STARTERS)


# ---- tests ------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case", CASES, ids=case_ids)
def test_C_GATE_27_resume_only_case(site, case):
    """@claim C-GATE-27 — every case of the known-bad fixture on the real driver: a run case is one K13 object with
    `mode: "resume-only"`, `resume` equal whole to ledger.py's resume on a copy of G taken right before the run,
    `skipped` = its skip, `ok == skipped`, exit 0 (or an `input_missing` / `ledger_unwritable` error object with
    `resume: null`, exit 2), no row, ledger bytes equal, nothing new under .truth/ but ledger.py's own open; a
    refusal case is a usage refusal that runs and creates nothing. Today: RED on every run case (usage refusal:
    the parser knows no `--resume-only`), GREEN by accident on the refusal cases (same reason)."""
    run_case(site, case)


@pytest.mark.parametrize("case", RUN_CASES, ids=case_ids)
def test_C_GATE_27_resume_only_starts_no_subprocess(site, case, nofork_blocks):
    """@claim C-GATE-27 — "No subprocess starts": each run case again, with the driver run under NOFORK (its own
    process with RLIMIT_NPROC 1 and an audit hook that marks and refuses every start), so a driver that asks
    `ledger.py resume` through a subprocess, or starts any process, even one whose failure it swallows, cannot
    pass the same checks. Today: RED (usage refusal before any answer)."""
    if not nofork_blocks:
        pytest.skip("NOFORK cannot block and mark a process start on this machine: no-subprocess not observed "
                    "here, and a skip is not a pass")
    run_case(site, case, wrap=True)


def test_C_GATE_27_nofork_instrument_self_check(tmp_path):
    """@claim C-GATE-27 — GREEN-TODAY: instrument self-check. The probe starts a process four ways (subprocess,
    fork, posix_spawn, system): run directly, all four start (the probe can see a start); under LIMIT alone all
    four fail with EAGAIN (the OS layer blocks); under the whole NOFORK all four fail and each attempt leaves its
    `NOFORK:` mark on stderr (the hook layer), with RLIMIT_NPROC 1 in force, in the wrapper's own pid (no fork),
    `-I` kept and argv passed through. A NOFORK that forgets the limit or the hook, forks, or drops `-I` reads
    red here."""
    if os.geteuid() == 0:
        pytest.skip("root ignores RLIMIT_NPROC; the OS layer cannot block here")
    _, plain, err = fork_probe(str(tmp_path), None)
    assert all(plain[s] is True for s in STARTERS) and MARK not in err, (plain, err[-300:])
    _, limited, err = fork_probe(str(tmp_path), NOFORK_LIMIT + NOFORK_RUN)
    assert [s for s in STARTERS if limited[s] is not False] == [], limited
    raising = [s for s in STARTERS if s != "system"]  # os.system answers with a status, never an errno
    assert all(limited.get(s + "_errno") == errno.EAGAIN for s in raising) and MARK not in err, limited
    pid, rec, err = fork_probe(str(tmp_path), NOFORK)
    assert [s for s in STARTERS if rec[s] is not False] == [], rec
    assert [s for s in STARTERS if MARK + STARTER_EVENTS[s].encode() not in err] == [], err[-400:]
    assert rec["nproc_soft"] == 1 and rec["pid"] == pid, (rec, pid)
    assert rec["isolated"] == 1 and rec["argv"] == ["--flag", "value"], rec


@pytest.mark.parametrize("case", ANSWER_CASES, ids=case_ids)
def test_C_GATE_27_oracle_gives_the_fixture_answer(site, case):
    """@claim C-GATE-27 — GREEN-TODAY: ledger.py oracle only. After each answer case's setup (and its checker-mode
    pre-runs, which land today), `ledger.py resume` on a copy of G gives exactly the reason, skip, gate_id,
    changed and key set the fixture demands of the driver, with `input_hash` = the test's own digest, so a run
    case can only be red for the driver's sake. Stands beside the run cases, never alone."""
    case = site.expand(case)
    exp = case["expect"]
    res = prepare(site, case).resume
    assert res is not None, "ledger.py resume gave no answer"
    assert sorted(res) == exp["resume_keys"], (sorted(res), exp["resume_keys"])
    assert res["skip"] is exp["resume_skip"] is exp["skipped"], res
    assert res["reason"] == exp["resume_reason"], res
    assert res.get("gate_id") == exp.get("resume_gate_id") and res.get("changed") == exp.get("resume_changed"), res
    digest, _ = oracle_inputs(site.repo, flag_inputs(case["flags"]))
    assert digest is not None and res["input_hash"] == digest, (res["input_hash"], digest)


# The claim's B_f, case by case (gate-phase-claims.md, C-GATE-27): run answers as (skip, reason, gate_id, changed),
# error tokens, and what each refusal line adds after `--resume-only`.
CLAIM_ANSWERS = {
    "a": (False, "no gate yet", None, None),
    "b": (True, PASSED, 1, None),
    "b2": (True, PASSED, 1, None),
    "c": (False, "latest gate 1 failed", 1, None),
    "c2": (False, "latest gate 2 failed", 2, None),  # (c) after (b2): a fail row after the driver's own pass row
    "d": (False, "inputs changed", 1, ["docs/acme-spec.md"]),
    "d2": (False, "1 open finding(s) on gate 1", 1, None),
    "e": (True, PASSED, 1, None),
    "e2": (False, "no gate yet", None, None),
    "f": (False, "latest gate 2 failed", 2, None),
    "k": (True, PASSED, 1, None),
    "l": (False, "no gate yet", None, None),
    "l2": (True, PASSED, 1, None),  # (l)'s row for slug beta, asked as beta
}
JSONL_DIR = {"mkdir": ".truth/ledger.jsonl"}
TRUTH_FILE = {"write": ".truth", "text": "not a directory\n"}
MISSING = DEFAULT_INPUTS + ["docs/none.md"]
# error cases as (error prefix, setup, inputs): (h) plants two faults; (g2) a `.truth` that is no directory and (h2)
# the missing input alone add one fault each. The `input_missing` detail names the path as typed (C-GATE-02 (a)).
CLAIM_ERRORS = {"g": ("ledger_unwritable: ", [JSONL_DIR], DEFAULT_INPUTS),
                "g2": ("ledger_unwritable: ", [TRUTH_FILE], DEFAULT_INPUTS),
                "h": ("input_missing: docs/none.md", [JSONL_DIR], MISSING),
                "h2": ("input_missing: docs/none.md", [], MISSING)}
CLAIM_REFUSALS = {"i": ["--force"], "i2": ["--timeout", "5"], "i3": ["--pin-input", "docs/acme-spec.md"],
                  "i4": ["--model", "opus"], "i5": ["--inspection"], "i6": ["--status", "pass"],
                  "i7": ["--independent-of", "fable"], "i8": ["--report-file", "$REPO/docs/acme-spec.md"],
                  "i9": [], "j": [], "j2": []}  # i9 adds the whole inspection line, j a `--` tail, j2 a bare `--`
INSPECTION_STAGE = {"e", "e2", "f"}
CLAIM_SLUGS = {"l2": "beta"}  # every other case asks as acme


def test_C_GATE_27_fixture_holds_the_claims_cases():
    """@claim C-GATE-27 — GREEN-TODAY: fixture self-check. The known-bad fixture holds every case the claim's B_f
    names and no other, each with the claim's values (the run cases RED today with the claim's red_reason, the
    refusals GREEN, (j2) the bare `--` with an empty tail), the claim's setups ((h) plants two faults while (g2)
    and (h2) plant one each, (e2) and (l) a row on another stage or slug, (l2) a row for the slug it asks as,
    (d) one byte more, (d2) an open item, (b2)/(c2) a driver-written row), the pinned `input_missing` detail and
    the `inputs_hashed` flag that ties each error case to the digest pair it must print, and both skip values
    among the answers, so a weakened or thinned fixture reads red here."""
    assert DOC["claim"] == CLAIM and isinstance(DOC.get("why"), str) and DOC.get("mutation_note")
    names = [c["name"] for c in CASES]
    letters = [n.split("_", 1)[0] for n in names]
    assert len(set(names)) == len(names) and len(set(letters)) == len(letters), names
    assert set(letters) == set(CLAIM_ANSWERS) | set(CLAIM_ERRORS) | set(CLAIM_REFUSALS), sorted(letters)
    for c, letter in zip(CASES, letters):
        exp, flags = c["expect"], c["flags"]
        kind = expect_shape(exp)
        assert c["env"] == {} and c["cwd"] == "cwd" and isinstance(c.get("why"), str), c["name"]
        assert c.get("slug", "acme") == CLAIM_SLUGS.get(letter, "acme"), c["name"]
        assert flags.count("--resume-only") == 1, c["name"]
        cut = flags.index("--resume-only")
        stage = "spec-inspection" if letter in INSPECTION_STAGE else "spec"
        assert flags[:2] == ["--stage", stage] and flag_inputs(flags[:cut])[:2] == DEFAULT_INPUTS, c["name"]
        if letter in CLAIM_REFUSALS:
            assert kind == "refusal" and c["today"] == "GREEN", c["name"]
            assert flags[cut + 1:] == CLAIM_REFUSALS[letter], (c["name"], flags[cut + 1:])
            assert (c["inspection"] is not None) is (letter == "i9"), c["name"]
            assert (c["checker"] is not None) is (letter in ("j", "j2")) and bool(c["checker"]) is (letter == "j")
            assert exp["exit"] == 2 and exp["rows_added"] == 0 and exp["truth_dir"] is False, c["name"]
            assert exp["sentinel"] is False and exp["tree_equal"] is True and exp["cwd_home_empty"] is True
            continue
        assert c["today"] == "RED" and c["red_reason"].startswith(RED_REASON), c["name"]
        assert flags[-1] == "--resume-only" and c["checker"] is None and c["inspection"] is None, c["name"]
        assert exp["mode"] == MODE and exp["rows_added"] == 0 and exp["ledger_bytes_unchanged"] is True, c["name"]
        assert exp["status"] is None and exp["row_id"] is None and exp["report_bytes"] is None, c["name"]
        assert exp["checker_null"] is True and exp["sentinel"] is False and exp["tree_equal"] is True, c["name"]
        if letter in CLAIM_ERRORS:
            token, setup, inputs = CLAIM_ERRORS[letter]
            assert kind == "error" and exp["error_prefix"] == token, c["name"]
            assert exp["inputs_hashed"] is token.startswith("ledger_unwritable"), c["name"]
            assert exp["exit"] == 2 and exp["ok"] is False and exp["skipped"] is False and exp["resume_null"]
            assert c["setup"] == setup and flag_inputs(flags) == inputs and "pre_runs" not in c, c["name"]
            continue
        skip, reason, gate_id, changed = CLAIM_ANSWERS[letter]
        assert kind == "answer" and exp["exit"] == 0, c["name"]
        assert exp["skipped"] is exp["ok"] is exp["resume_skip"] is skip and exp["resume_reason"] == reason, c["name"]
        assert exp.get("resume_gate_id") == gate_id and exp.get("resume_changed") == changed, c["name"]
        keys = ["input_hash", "reason", "skip"] + (["gate_id"] if gate_id is not None else []) + (
            ["changed"] if changed is not None else [])
        assert exp["resume_keys"] == sorted(keys), (c["name"], exp["resume_keys"])
        assert exp["resume_oracle"] is True and exp["inputs_oracle"] is True, c["name"]
        assert bool(exp.get("stdout_equal_to_previous")) is (letter == "k"), c["name"]
    by = {n.split("_", 1)[0]: c for n, c in zip(names, CASES)}
    assert by["a"]["setup"] == [] and "pre_runs" not in by["a"]
    gates = {k: [s["ledger_gate"] for s in by[k]["setup"] + by[k].get("setup_after_pre_runs", []) if "ledger_gate" in s]
             for k in by}
    assert [(g["stage"], g["slug"], g["status"]) for g in gates["e2"]] == [("spec", "acme", "pass")]
    assert [(g["stage"], g["slug"], g["status"]) for g in gates["l"]] == [("spec", "beta", "pass")]
    assert [(g["stage"], g["slug"], g["status"]) for g in gates["l2"]] == [("spec", "beta", "pass")]
    assert [(g["stage"], g["status"]) for g in gates["f"]] == [("spec-inspection", "pass"), ("spec-inspection", "fail")]
    assert [(g["stage"], g["status"]) for g in gates["e"]] == [("spec-inspection", "pass")]
    assert by["d"]["setup"][-1] == {"append_bytes": "docs/acme-spec.md", "text": "!"}
    assert any("ledger_item" in s for s in by["d2"]["setup"])
    for k in ("b2", "c2"):
        assert len(by[k]["pre_runs"]) == 1 and by[k]["pre_runs"][0]["checker"] and gates[k] == (
            [] if k == "b2" else [gates["c"][0]]), k
    assert {CLAIM_ANSWERS[k][0] for k in CLAIM_ANSWERS} == {True, False}
