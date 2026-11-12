"""Round-3 tests for gate_phase.py, lane `resume-status`: C-GATE-04, C-GATE-05, C-GATE-06, C-GATE-07 under spec
revision 2 (docs/specs/gate-phase-spec.md, R-GATE-01..12; claims docs/specs/gate-phase-claims.md, round 3).

What this file holds: the revision-2 form of every case of the four claims. The locked cases of
fixtures/known-bad/<claim id>.json run again here under the K13 whole-object rule (claims 0.3, 0.6), and the round-3
cases sit in fixtures/known-bad/<claim id>.resume-status.json. Shared helpers come from test_gate_phase.py beside this
file (imported, never copied); the K13 helper `assert_k13` named in claims §5 lives here.

Evidence floor (claims 0.6): every driver run is its own `[sys.executable, "-I", SCRIPT, ...]` subprocess launched from
an empty directory under tmp_path. Each case reads E1 (the exit code), E3 (stdout parsed whole) and E2 (the jsonl bytes
and the sqlite `gate` table read back by the test). Expected hashes, rows, ids, reports and byte counts come from the
bytes the test wrote and the counts the fixture chose; the expected `resume` object comes from `ledger.py resume` run
as its own `python3 -I` subprocess on a copy of G taken just before the driver run (R17). Nothing here imports the
driver or ledger.py in-process.

Colour today (claims 0.6, Round-3 rule): gate_phase.py still implements revision 1, so every driver test here reads
RED today. Each check asserts the claim's values first and the K13 key set last, so the red line names what differs:
`key set only` (top-level `mode`, plus `checker.name` on a checker row) where the behaviour already holds, or the
behaviour itself (driver exit 2/3/127 where revision 2 exits 1; the integration row naming the interpreter where
revision 2 names `spec_check.py`). Per-case notes sit in the fixtures as `today` / `red_reason`. One harness self-check
(no driver run) reads green today.

Round 3b (review): the cases above got company. C-GATE-04 added the other-slug pass, a fail row older than the latest
pass, an open item on an older gate only, a closed item, and an input set that shrinks or grows with every byte
unchanged. C-GATE-05 added one sentinel-counted run per resume reason, so a driver that starts the checker twice reads
red on each. C-GATE-06 added repo files that claim a pass, and verdict words in both streams (failure words with exit
0 stay a pass, pass words with exit 1 stay a fail). C-GATE-07 added both streams at once (order, caps, the cap edge), a
stdout that already ends in a newline, CRLF, CR, tab, NUL and a byte-order mark kept verbatim, and leading whitespace,
a tab and a byte-order mark on one stream alone. The
`checker.exit` default no longer accepts any non-zero int on a fail row: it reads the code from the stub's own text
(`stub_exit`), and a case whose stub hides its code states `checker_exit`.

Mutation sweep: GATE_PHASE_SCRIPT=<path to a copy of the driver> (read by test_gate_phase at import; the copy keeps
the name gate_phase.py and has ledger.py beside it).
"""
import json
import os
import re

import pytest

import test_gate_phase as base
from test_gate_phase import plugin_ledger_untouched, site  # noqa: F401  (pytest fixtures shared with the locked suite)

PY, PYBASE = base.PY, base.PYBASE
LANE = "resume-status"
LANE_IDS = ("C-GATE-04", "C-GATE-05", "C-GATE-06", "C-GATE-07")
K13 = base.K12 | {"mode"}
CHECKER_KEYS_R2 = base.CHECKER_KEYS | {"name"}
MODES = ("checker", "inspection", "resume-only")
REQUIRED_EXPECT = {"exit", "ok", "status", "skipped", "rows_added"}
EXPECT_KEYS = REQUIRED_EXPECT | {
    "ledger_bytes_unchanged", "sentinel", "sentinel_lines", "row_id", "row_id_int", "checker_null", "report_bytes",
    "resume_reason", "resume_reason_prefix", "resume_changed", "resume_gate_id", "resume_skip", "resume_oracle",
    "checker_exit", "no_error_key", "report_template", "report_equals", "report_mark", "report_parts",
    "stdout_bytes", "stderr_bytes", "checker_name", "report_first_line"}
REPORT_KEYS = ("report_equals", "report_template", "report_mark", "report_parts")


# ---- fixtures: the locked descriptors and this lane's round-3 descriptors -----------------------------------------
def lane_fixture(cid):
    with open(os.path.join(base.FIX, f"{cid}.{LANE}.json"), encoding="utf-8") as f:
        return json.load(f)


def params(cid, key="cases", lane=False):
    src = lane_fixture(cid)[key] if lane else base.fixture(cid)[key]
    tag = "r3" if lane else ("locked" if key == "cases" else f"locked-{key}")
    return [pytest.param(c, id=f"{tag}.{c['name']}") for c in src]


# ---- claims §5: the K13 helper (key set + the 0.3 value rules) ------------------------------------------------------
def key_set_problems(obj, with_error=False, with_pin=False):
    """Every way obj's key sets differ from 0.3: top level = K13 (+ error, + pin when the case says so); a checker
    object = the six keys of R-GATE-04 (revision 2 adds `name`)."""
    want = K13 | ({"error"} if with_error else set()) | ({"pin"} if with_pin else set())
    probs = []
    if set(obj) != want:
        probs.append(f"top level: missing {sorted(want - set(obj))}, extra {sorted(set(obj) - want)}")
    ch = obj.get("checker")
    if isinstance(ch, dict) and set(ch) != CHECKER_KEYS_R2:
        probs.append(f"checker: missing {sorted(CHECKER_KEYS_R2 - set(ch))}, extra {sorted(set(ch) - CHECKER_KEYS_R2)}")
    return probs


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def assert_k13(obj, with_error=False, with_pin=False):
    """Claims 0.3 for one stdout object: exactly K13 (plus `error` / `pin` when the case says so) and the value rules
    — `mode` one of three, `ok` iff skipped or pass, `exit` 0 for pass / skip / resume answer, 1 for a fail row, 2 for
    an error object, `status` null exactly when no row id, `checker` null or the six-key object."""
    probs = key_set_problems(obj, with_error, with_pin)
    assert not probs, "K13 key set (claims 0.3): " + "; ".join(probs)
    assert obj["mode"] in MODES, obj["mode"]
    assert isinstance(obj["ok"], bool) and isinstance(obj["skipped"], bool) and is_int(obj["exit"]), obj
    assert obj["status"] in ("pass", "fail", None), obj["status"]
    assert obj["ok"] is (obj["skipped"] is True or obj["status"] == "pass"), obj
    assert not (obj["status"] == "fail" and obj["ok"]) and not ("error" in obj and obj["ok"]), obj
    want_exit = 2 if "error" in obj else (1 if obj["status"] == "fail" else 0)
    assert obj["exit"] == want_exit, (obj["exit"], want_exit, obj)
    assert (obj["status"] is None) is (obj["row_id"] is None), obj
    assert obj["row_id"] is None or is_int(obj["row_id"]), obj
    assert obj["report_bytes"] is None or (is_int(obj["report_bytes"]) and obj["report_bytes"] >= 0), obj
    assert obj["input_hash"] is None or base.HEX64.match(obj["input_hash"]), obj["input_hash"]
    assert isinstance(obj["inputs"], list), obj["inputs"]
    for r in obj["inputs"]:
        assert set(r) == {"path", "sha256"} and base.HEX64.match(r["sha256"]), r
    assert [r["path"] for r in obj["inputs"]] == sorted({r["path"] for r in obj["inputs"]}), obj["inputs"]
    assert obj["resume"] is None or isinstance(obj["resume"], dict), obj["resume"]
    ch = obj["checker"]
    if ch is not None:
        assert isinstance(ch["name"], str) and ch["name"] and isinstance(ch["argv"], list), ch
        assert ch["exit"] is None or is_int(ch["exit"]), ch
        assert is_int(ch["stdout_bytes"]) and is_int(ch["stderr_bytes"]), ch
        assert isinstance(ch["seconds"], float), ch
    if with_error:
        assert isinstance(obj["error"], str) and ": " in obj["error"], obj["error"]
        assert base.TOKEN.match(obj["error"].split(":", 1)[0]), obj["error"]
        assert obj["ok"] is False and obj["status"] is None and obj["checker"] is None, obj


# ---- the case protocol -------------------------------------------------------------------------------------------
def apply_step(site, step):
    """The base setup verbs (claims §5) plus four this lane needs: `utime` moves a file's mtime by `offset_s` seconds
    (same bytes), `replace_keep_stat` swaps one substring for another of the same length and puts the old mtime back
    (same size, same mtime, other bytes), `ledger_rebuild` runs `ledger.py rebuild` as its own subprocess (the index
    replays the jsonl, a hand-dated line's `at` included) and checks its answer, `ledger_item_close` runs
    `ledger.py item --close ID --by WHO` as its own subprocess ({"item": ID, "by": WHO}, the finding an earlier
    `ledger_item` opened) and checks the record it prints."""
    if "ledger_rebuild" in step:
        got = base.ledger_json(site.repo, ["rebuild"], slug=None)
        assert got == step["ledger_rebuild"], (got, step["ledger_rebuild"])
    elif "ledger_item_close" in step:
        it = step["ledger_item_close"]
        got = base.ledger_json(site.repo, ["item", "--close", str(it["item"]), "--by", it["by"]])
        assert got["op"] == "item_close" and got["id"] == it["item"] and got["closed_by"] == it["by"], got
    elif "utime" in step:
        p = site.path(step["utime"])
        t = os.stat(p).st_mtime_ns + int(step["offset_s"] * 1_000_000_000)
        os.utime(p, ns=(t, t))
    elif "replace_keep_stat" in step:
        p = site.path(step["replace_keep_stat"])
        st = os.stat(p)
        with open(p, "rb") as f:
            old = f.read()
        new = old.replace(step["old"].encode("utf-8"), step["new"].encode("utf-8"), 1)
        assert new != old and len(new) == len(old), ("replace_keep_stat must change bytes, not size", old, new)
        with open(p, "wb") as f:
            f.write(new)
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
        after = os.stat(p)
        assert (after.st_size, after.st_mtime_ns) == (st.st_size, st.st_mtime_ns), "size or mtime moved"
    else:
        site.apply_setup(step)


def max_gate_id(repo):
    rows = base.sqlite_gate_rows(repo)
    return rows[-1]["id"] if rows else 0


def expected_report(exp):
    """The report literal a case states (at most one form), built here from the fixture's own numbers; None when the
    case states none."""
    forms = [k for k in REPORT_KEYS if k in exp]
    assert len(forms) <= 1, f"a case states one report form, not {forms}"
    if not forms:
        return None
    k, v = forms[0], exp[forms[0]]
    if k == "report_equals":
        return v
    if k == "report_template":
        return base.report_from_template(v)
    if k == "report_mark":
        return base.mark_report(v["n"], v["m"])
    return "".join(text * count for text, count in v)


def expected_checker_name(exp, tail):
    """R-GATE-11 as the claims state it: `$PY -c ...` names the interpreter (Q17); any other argv shape must state its
    name in the case (`checker_name`), so no default can stand in for a rule this lane does not own."""
    if "checker_name" in exp:
        return exp["checker_name"]
    assert len(tail) >= 2 and tail[0] == PY and tail[1] == "-c", f"case must state checker_name for argv {tail}"
    return PYBASE


STUB_EXIT = re.compile(r"(?:sys\.exit|SystemExit|os\._exit)\(\s*(-?\d+)\s*\)")


def stub_exit(tail):
    """The code a `$PY -c` stub ends with, read from the stub's own text: `sys.exit(N)`, `raise SystemExit(N)` or
    `os._exit(N)` gives N, no exit call gives 0 (the code falls off its end). None when the text cannot tell (a stub
    that kills itself with a signal, or a script file): such a case states its `checker_exit`, or only its status
    bounds the code."""
    if len(tail) != 3 or tail[0] != PY or tail[1] != "-c" or "os.kill" in tail[2]:
        return None
    hits = STUB_EXIT.findall(tail[2])
    assert len(hits) <= 1, f"a stub with two exit calls has no one code: {tail[2]}"
    return int(hits[0]) if hits else 0


def check_report_first_line(rec, want):
    verdict = json.loads(rec["report"].splitlines()[0])
    for k in ("ok", "exit"):
        if k in want:
            assert verdict[k] == want[k], (k, verdict)
    if "finding" in want:
        assert any(f.get("code") == want["finding"] for f in verdict["findings"]), verdict["findings"]


def check_case(site, out, case, oracle, max_before):
    """Every expectation of one case, E1 + E3 + E2, values first and the K13 whole object last."""
    exp, obj, p, tail = case["expect"], out.obj, out.proc, out.tail
    unread = set(exp) - EXPECT_KEYS
    assert not unread, f"expect keys with no reader (a key no code reads passes for nothing): {sorted(unread)}"
    assert REQUIRED_EXPECT <= set(exp), sorted(REQUIRED_EXPECT - set(exp))
    flags = case["flags"]
    stage, inputs = base.case_stage(flags), base.flag_inputs(flags)
    err = base.stderr_text(p)[-400:]
    # -- E1 + E3: the exit code (revision 2: 0 pass or skip, 1 fail, whatever the checker returned) and the verdict --
    assert p.returncode == exp["exit"], f"driver exit {p.returncode}, expected {exp['exit']} (R-GATE-05); {err}"
    assert obj.get("exit") == p.returncode, (obj.get("exit"), p.returncode)
    # this lane has no error outcome: every case asserts no `error` key (no_error_key may only say so) and compares
    # `resume` whole with the oracle below (resume_oracle may only say so)
    assert exp.get("no_error_key", True) is True and exp.get("resume_oracle", True) is True, exp
    assert "error" not in obj, obj.get("error")
    assert obj.get("status") == exp["status"] and obj.get("skipped") is exp["skipped"] and obj.get("ok") is exp["ok"], obj
    assert obj.get("slug") == "acme" and obj.get("stage") == stage, obj
    # -- resume: the driver's answer is ledger.py's answer on the copy of G taken just before the run (whole object) --
    assert oracle["resume"] is not None, "ledger.py resume gave no answer on the copy of G: this case cannot be judged"
    assert obj.get("resume") == oracle["resume"], (obj.get("resume"), oracle["resume"])
    res = obj["resume"]
    if exp["skipped"]:
        assert res["skip"] is True, res
    elif "--force" not in flags:
        assert res["skip"] is False, res
    for key, field in (("resume_reason", "reason"), ("resume_changed", "changed"), ("resume_gate_id", "gate_id")):
        if key in exp:
            assert res.get(field) == exp[key], (field, res)
    if "resume_reason_prefix" in exp:
        assert res["reason"].startswith(exp["resume_reason_prefix"]), res
    if "resume_skip" in exp:
        assert res["skip"] is exp["resume_skip"], res
    # -- the input set: digest and rows from the bytes on the copy of G (0.1), and ledger.py's own digest agrees --
    digest, rows = base.oracle_inputs(oracle["copy"], inputs)
    assert digest is not None, "an input of this case is not a regular file"
    assert obj.get("input_hash") == digest == res.get("input_hash"), (obj.get("input_hash"), digest, res)
    assert obj.get("inputs") == rows, (obj.get("inputs"), rows)
    # -- E2: both stores, read back by the test --
    added = base.rows_added(out)
    assert added == (exp["rows_added"], exp["rows_added"]), f"rows added (jsonl, sqlite) = {added}"
    assert (out.after["jsonl"] or b"").startswith(out.before["jsonl"] or b""), "old ledger bytes rewritten"
    want_checker = None
    if exp["rows_added"] == 0:
        assert out.after["jsonl"] == out.before["jsonl"], "ledger.jsonl bytes changed without a row"
        assert (out.after["count"] or 0) == (out.before["count"] or 0), (out.before["count"], out.after["count"])
        assert obj.get("row_id") is None and obj.get("checker") is None and obj.get("report_bytes") is None, obj
        row_id, report_bytes = None, None
    else:
        base.assert_stores_agree(site.repo)
        rec, row = base.latest_pair(site.repo)
        assert set(rec) == base.ROW_KEYS, sorted(rec)
        row_id = max_before + 1
        assert obj.get("row_id") == rec["id"] == row["id"] == row_id, (obj.get("row_id"), rec["id"], row["id"], row_id)
        assert rec["slug"] == "acme" and rec["stage"] == stage and rec["status"] == exp["status"], rec
        assert rec["input_hash"] == digest and json.loads(rec["inputs"]) == rows and rec["model"] is None, rec
        name = expected_checker_name(exp, tail)
        assert rec["checker"] == name, f"row checker {rec['checker']!r}, expected {name!r} (R-GATE-11)"
        want_report = expected_report(exp)
        if want_report is not None:
            assert rec["report"] == want_report, (len(rec["report"]), len(want_report), rec["report"][:60],
                                                  rec["report"][-60:], want_report[-60:])
        report_bytes = len(rec["report"].encode("utf-8"))
        assert obj.get("report_bytes") == report_bytes, (obj.get("report_bytes"), report_bytes)
        if "report_first_line" in exp:
            check_report_first_line(rec, exp["report_first_line"])
        # -- the checker object: argv as given, the checker's own code, byte counts, seconds (R-GATE-04) --
        ch = obj.get("checker")
        assert isinstance(ch, dict), f"a checker row without a checker object: {obj}"
        assert ch.get("argv") == tail, (ch.get("argv"), tail)
        code = ch.get("exit")
        want_code = exp["checker_exit"] if "checker_exit" in exp else stub_exit(tail)
        if want_code is None and "checker_exit" not in exp:
            # the stub's code cannot be read from its text and the case states none: the status alone bounds it (a pass
            # row means 0, a fail row a non-zero int; never null, which only a timeout or a failure to start earns and
            # those cases state as `checker_exit: null`)
            assert is_int(code) and (code == 0) == (exp["status"] == "pass"), ch
        else:
            assert code == want_code and is_int(code) == (want_code is not None), ch
        for k in ("stdout_bytes", "stderr_bytes"):
            assert is_int(ch.get(k)) and ch[k] >= 0, ch
            if k in exp:
                assert ch[k] == exp[k], (k, ch[k], exp[k])
        secs = ch.get("seconds")
        assert isinstance(secs, float) and round(secs, 3) == secs and 0 <= secs <= out.wall, (secs, out.wall)
        want_checker = {"name": name, "argv": tail, "exit": code, "stdout_bytes": ch["stdout_bytes"],
                        "stderr_bytes": ch["stderr_bytes"], "seconds": secs}
    if "report_bytes" in exp:
        assert obj.get("report_bytes") == exp["report_bytes"], (obj.get("report_bytes"), exp["report_bytes"])
    if "row_id" in exp:
        assert obj.get("row_id") == exp["row_id"], (obj.get("row_id"), exp["row_id"])
    if exp.get("row_id_int"):
        assert is_int(obj.get("row_id")), obj
    if exp.get("checker_null"):
        assert obj.get("checker") is None, obj
    if exp.get("ledger_bytes_unchanged"):
        assert out.after["jsonl"] == out.before["jsonl"], "ledger bytes changed"
    # -- side effects: the sentinel tells whether (and how often) the checker started; nothing else moved --
    if "sentinel" in exp:
        assert os.path.exists(site.sentinel) is exp["sentinel"], f"sentinel present={os.path.exists(site.sentinel)}"
    if "sentinel_lines" in exp:
        with open(site.sentinel, "rb") as f:
            assert f.read().count(b"\n") == exp["sentinel_lines"]
    site.assert_untouched(out.before)
    assert os.listdir(site.cwd) == [] and os.listdir(site.home) == [] and os.listdir(site.xdg) == []
    # -- last: the K13 key set and the whole object against the literal built above (claims 0.3, 0.6) --
    want = {"ok": exp["ok"], "exit": exp["exit"], "slug": "acme", "stage": stage, "mode": "checker",
            "skipped": exp["skipped"], "status": exp["status"], "row_id": row_id, "input_hash": digest,
            "inputs": rows, "checker": want_checker, "resume": oracle["resume"], "report_bytes": report_bytes}
    assert_k13(obj)
    diff = {k: (obj.get(k), want.get(k)) for k in sorted(set(obj) | set(want)) if obj.get(k) != want.get(k)}
    assert not diff, f"whole object differs from the expected literal on {sorted(diff)}: (got, want) = {diff}"
    return obj


def drive_and_check(site, case):
    """One driver run of an expanded case: the resume oracle and its copy of G first, then snapshots around the run."""
    oracle = base.oracle_before_run(site, case)
    max_before = max_gate_id(site.repo)
    before = site.snapshot()
    cmd = site.driver_cmd(case["flags"], checker=case["checker"], inspection=case.get("inspection"))
    cwd = site.elsewhere if case.get("cwd") == "elsewhere" else site.cwd
    proc, wall = site.run_driver(cmd, cwd=cwd, env=case.get("env") or {})
    after = site.snapshot()
    out = base.Outcome(proc, wall, base.parse_one_object(proc.stdout), list(case["checker"]), before, after)
    return check_case(site, out, case, oracle, max_before)


def run_case(site, case):
    """Setup, driver pre-runs, the steps that must follow the pre-runs, then the judged run."""
    case = site.expand(case)
    for step in case.get("setup", []):
        apply_step(site, step)
    base.run_setup_and_pre_runs(site, {"flags": case["flags"], "pre_runs": case.get("pre_runs", [])})
    for step in case.get("after_pre_runs", []):
        apply_step(site, step)
    return drive_and_check(site, case)


# ---- C-GATE-04 ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case", params("C-GATE-04") + params("C-GATE-04", lane=True))
def test_C_GATE_04_latest_pass_on_these_bytes_skips_whole_k13_object(site, case):
    """@claim C-GATE-04 — revision 2. A latest pass on the bytes now on disk with no open item skips: exit 0, the
    whole stdout object equals the literal built from ledger.py's own resume answer (mode "checker", skipped true,
    status / row_id / checker / report_bytes null, input_hash and inputs from the bytes), the checker never starts,
    the jsonl bytes and the sqlite gate count stay equal. Resume reads the input bytes only (R-GATE-02, I-2): a pass
    row a revision-1 driver wrote still resumes; the checker's file and name, an input's mtime and the clock (a pass
    dated 2000) never decide, while one changed byte at the same size and mtime always runs. Only the latest row
    counts: an older pass under a newer fail on the same bytes runs, and an older fail under a newer pass skips. Only
    the latest gate's open items count (an item on an older gate does not block, a closed item does not block). An open
    item, a changed byte, another stage's pass, another slug's pass, or an input set that shrank or grew (every byte
    unchanged) runs the checker.
    today: RED, key set only (`mode`; `checker.name` on the run cases)."""
    run_case(site, case)


# ---- C-GATE-05 ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case", params("C-GATE-05") + params("C-GATE-05", lane=True))
def test_C_GATE_05_resume_says_run_or_force_says_run_one_row_exit_0_or_1(site, case):
    """@claim C-GATE-05 — revision 2. No gate yet, a failed latest gate, changed inputs, or --force: the checker runs
    once (one sentinel line), exactly one row lands in both stores, `resume` equals ledger.py's answer (skip true
    under --force: the driver overrode the decision, not the answer), status follows the checker's exit, and the
    driver exits 0 on a pass row and 1 on a fail row whatever code the checker returned (R-GATE-05). Each resume
    reason (no gate yet, latest gate N failed, inputs changed, N open finding(s)) has a SENTINEL case that counts one
    start; the checker's code is the stub's own (a fail row never takes a null or an invented code).
    today: RED — key set only on the locked cases and the x_ cases; the driver exit itself on g (2) and h (3)."""
    run_case(site, case)


# ---- C-GATE-06 ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case", params("C-GATE-06") + params("C-GATE-06", lane=True))
def test_C_GATE_06_status_from_the_exit_code_only_driver_exit_0_or_1(site, case):
    """@claim C-GATE-06 — revision 2. status == "pass" iff the checker's returncode is 0: LIAR (exit 1, stdout says
    ok) is a fail, GRUMP (exit 0, stdout says fail) a pass, an empty stdout on exit 0 a pass with report "", KILL9 a
    fail; env hints and --force change nothing. The driver exits 1 on every fail row (exit 2, 3, 127 from the
    checker included: a verdict, never a refusal) while checker.exit keeps the checker's own code (R-GATE-05, I-17).
    Files under the repo that say pass or force pass (a status file, a JSON verdict, a config under .truth/, a
    pipeline.toml) change nothing: the exit code alone decides, and so do words in either stream (failure words on
    both streams with exit 0 stay a pass; a pass verdict on both streams with exit 1 stays a fail).
    today: RED — the driver exit on c2, d2, e2, j (2, 3, 127, 2); key set only on the rest."""
    run_case(site, case)


def test_C_GATE_06_i_integration_real_spec_check_through_the_driver_rev2(site):
    """@claim C-GATE-06 (i) — revision 2, the integration case: the driver around the real spec_check.py. The rejected
    spec lands a fail row (driver exit 1, the report's first line = spec_check's JSON with ok false and a
    no_element_cited finding, row checker and checker.name = "spec_check.py" by R-GATE-11); the fixed spec lands a pass
    row after resume answers `latest gate 1 failed`; a third run on the same bytes skips with `latest gate passed on
    these inputs`. The texts are the locked integration fixture's; its green-today spec_check.py oracle test stays in
    test_gate_phase.py. today: RED — the row names the interpreter, not spec_check.py (then the key set)."""
    integ = base.fixture("C-GATE-06")["integration"]
    seq = lane_fixture("C-GATE-06")["integration_r3"]
    base.write_file(site.path("docs/design.md"), integ["design"])
    flags = ["--stage", "spec", "--input", "docs/spec.md", "--input", "docs/design.md"]
    checker = [PY, "-I", base.SPEC_CHECK, "--spec", "docs/spec.md", "--design", "docs/design.md"]
    assert seq["steps"], "the integration sequence is empty"
    for step in seq["steps"]:
        base.write_file(site.path("docs/spec.md"), integ[step["spec"]])
        drive_and_check(site, {"flags": flags, "checker": checker, "inspection": None, "env": {}, "cwd": "cwd",
                               "expect": step["expect"]})


# ---- C-GATE-07 ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case", params("C-GATE-07") + params("C-GATE-07", key="round2_cases")
                         + params("C-GATE-07", lane=True))
def test_C_GATE_07_report_is_stdout_verbatim_capped_and_annotated_k13(site, case):
    """@claim C-GATE-07 — revision 2. report == S + T + E built here from the byte counts the fixture chose: S = the
    first 65 536 BYTES of stdout decoded as UTF-8 with replacement, T = `…[truncated N bytes]` only past the cap,
    E = `\\n--- stderr ---\\n` + the first 4 096 bytes of stderr only when stderr is non-empty; report_bytes = the
    stored text's UTF-8 length; an empty stdout stores "" (never null, never a placeholder). Round 3 adds caps that
    cut a multi-byte character (the cut is on bytes, so the partial character becomes U+FFFD) and a stream of
    invalid bytes under the cap that stays whole. Round 3b adds both streams at once (S, then T, then E in that order;
    both caps; the cap edge with stderr behind it), a stdout that already ends in a newline (the separator stays
    fixed), CRLF, a lone CR, a tab, NUL and a leading byte-order mark kept verbatim (never re-encoded), and each
    stream alone: leading whitespace and a tab on stdout, a byte-order mark and tabs on stderr, and leading
    whitespace on stderr (no trim, no tab expansion, no byte-order-mark decode on one stream).
    today: RED, key set only (`mode`, `checker.name`)."""
    run_case(site, case)


# ---- harness self-check (no driver run) -----------------------------------------------------------------------------
def test_C_GATE_04_05_06_07_lane_fixtures_are_complete_and_every_expect_key_has_a_reader():
    """@claim C-GATE-04 @claim C-GATE-05 @claim C-GATE-06 @claim C-GATE-07 — harness self-check, green today by design
    (it runs no driver). Every round-3 case of this lane carries a `why`, a `today` colour and, when RED, its
    `red_reason`; every expect key it uses has a reader in check_case; the reader refuses a key it cannot read, and
    the report literals build from the fixture's numbers alone."""
    seen = 0
    for cid in LANE_IDS:
        fx = lane_fixture(cid)
        assert fx["claim"] == cid and fx["why"], cid
        for c in fx["cases"]:
            seen += 1
            assert c["why"] and c["today"] in ("RED", "GREEN"), c["name"]
            assert c["today"] == "GREEN" or c["red_reason"], c["name"]
            assert REQUIRED_EXPECT <= set(c["expect"]) <= EXPECT_KEYS, (c["name"], sorted(c["expect"]))
            expected_report(c["expect"])
    integ = lane_fixture("C-GATE-06")["integration_r3"]
    assert integ["why"] and integ["today"] in ("RED", "GREEN") and integ["red_reason"]
    for s in integ["steps"]:
        assert REQUIRED_EXPECT <= set(s["expect"]) <= EXPECT_KEYS and s["why"], s
    assert seen > 0
    with pytest.raises(AssertionError, match="no reader"):
        check_case(None, base.Outcome(None, 0, {}, [], {}, {}), {"expect": {"exit": 0, "bogus": 1}, "flags": []},
                   {}, 0)
    assert expected_report({"report_parts": [["a", 3], ["�", 1], ["…[truncated 2 bytes]", 1]]}) \
        == "aaa�…[truncated 2 bytes]"
    assert expected_report({"report_mark": {"n": 4, "m": 0}}) == "AaaZ"
    assert key_set_problems({k: None for k in base.K12}) == ["top level: missing ['mode'], extra []"]
    # the checker.exit default reads the stub's own text (a stub with no exit call falls off its end: 0), and answers
    # None, which asks the case to state its code, only where the text cannot say
    assert stub_exit([PY, "-c", "import sys; print('{}'); sys.exit(2)"]) == 2
    assert stub_exit([PY, "-c", "import sys; sys.exit(127)"]) == 127
    assert stub_exit([PY, "-c", "print('{}'); raise SystemExit(1)"]) == 1
    assert stub_exit([PY, "-c", "import os; os._exit(3)"]) == 3
    assert stub_exit([PY, "-c", "open('s', 'a').write('x\\n')"]) == 0
    assert stub_exit([PY, "-c", "import os, signal; os.kill(os.getpid(), signal.SIGKILL)"]) is None
    assert stub_exit([PY, "-I", "tools/check.py"]) is None
    assert stub_exit([PY, "-c"]) is None
    with pytest.raises(AssertionError, match="two exit calls"):
        stub_exit([PY, "-c", "import sys; sys.exit(1); sys.exit(2)"])
    # a stated checker_exit and the stub's text never disagree (a typo in the fixture reads here, before any run)
    for cid in LANE_IDS:
        for c in lane_fixture(cid)["cases"]:
            argv = [PY if a == "$PY" else a for a in c["checker"]]
            if "checker_exit" in c["expect"] and stub_exit(argv) is not None:
                assert c["expect"]["checker_exit"] == stub_exit(argv), (cid, c["name"])
