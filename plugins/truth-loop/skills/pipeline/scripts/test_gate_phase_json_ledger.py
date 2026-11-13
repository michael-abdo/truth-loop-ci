"""Round-3 tests for gate_phase.py, lane json-ledger: C-GATE-12, C-GATE-13, C-GATE-14, C-GATE-15.

Claims: docs/specs/gate-phase-claims.md, round 3 (spec revision 2: R-GATE-05, R-GATE-06, R-GATE-08, R-GATE-10,
R-GATE-11, R-GATE-12). Known-bad fixtures: fixtures/known-bad/C-GATE-<nn>.json-ledger.json, one per claim, house
style (claims §5), every case carrying `today` and, when RED, the `red_reason` the run today shows.

Evidence floor (claims 0.6): every driver run is its own `[sys.executable, "-I", SCRIPT, ...]` subprocess (E1 the
exit code, E3 stdout parsed whole); every row claim reads the jsonl bytes and the sqlite `gate` table back (E2).
Expected hashes, rows, resume answers and `.truth/` listings come from the bytes the test wrote or from `ledger.py`
run as its own `python3 -I` subprocess on a copy of the repo taken right before the run (R17). The shared helpers,
the `site` fixture and the plugin-ledger guard come from test_gate_phase.py beside this file (one copy of each);
nothing here imports the driver or ledger.py in-process.

Round-3 rule (claims 0.6): the driver still implements revision 1, so every case that reads its stdout is RED today
on the key set (K12, no `mode`). Each case asserts the behaviour beyond the key set first and `assert_k13` last, so
a case whose behaviour already holds fails on the key set alone, and a case whose behaviour moved fails on that
behaviour first; the fixture's `red_reason` names which. The locked K12 tests for these claims in test_gate_phase.py
stay untouched (claims Q18: a human-approved retire commit removes them after the build) and turn red by design
when the build lands revision 2. Mutation proof: point GATE_PHASE_SCRIPT at a planted-fault copy of the driver
(claims §2), exactly as for the locked suite.
"""
import json
import os
import stat

import pytest

from test_gate_phase import (  # the locked module stays the single copy of every shared helper
    BAD1, DEFAULT_FLAGS, DEFAULT_INPUTS, HEX64, INSPECTION_PASS, K12, OK, PYBASE, ROW_KEYS, SQLITE_COLS, TOKEN,
    Outcome, case_ids, expect_row, fixture, flag_inputs, flag_value, gate_records, jsonl_bytes, latest_pair,
    ledger_cli, ledger_gate_row, ledger_json, ledger_resume, oracle_inputs, parse_one_object, rel_inputs, resume_on,
    run_setup_and_pre_runs, sha256_bytes, sha256_path, sqlite_gate_count, sqlite_gate_rows, stderr_text, take_copy,
    assert_stores_agree,
    plugin_ledger_untouched, site,  # noqa: F401  pytest fixtures: the plugin-ledger guard, one Site per test
)

LANE = "json-ledger"
K13 = K12 | {"mode"}
MODES = ("checker", "inspection", "resume-only")
PIN_KEYS = frozenset({"spec", "path", "added", "reason"})
# re-pinned by the round-5 retire commit (claims round-4 row `PIN_REASONS`; R-GATE-12, revision 7: `unreadable` joins)
PIN_REASONS = (None, "unpinned", "multiple", "malformed", "missing", "outside", "unreadable")
PULL_FILE = "docs/specs/pulls/a.json"
CASE_KEYS = frozenset({"name", "setup", "pre_runs", "flags", "checker", "inspection", "env", "cwd", "expect", "why",
                       "today", "red_reason", "skip_if_root"})
EXPECT_REQUIRED = frozenset({"mode", "exit", "ok", "status", "skipped", "rows_added"})
EXPECT_OPTIONAL = frozenset({"error_prefix", "pin_key", "checker_exit", "row_id", "row_checker", "row_model",
                             "report_equals", "sentinel", "inputs_paths", "resume_reason", "resume_skip",
                             "stores_agree", "jsonl_gate_lines", "sqlite_rows", "store_counts", "per_row_agree",
                             "row_equals_ledger_gate", "raw_line_sorted", "ledger_resume_skip"})


@pytest.fixture(autouse=True)
def _folders_writable_again(tmp_path):
    """Teardown only: a case may leave a read-only folder (C-GATE-13 d4's 0555 .truth, and its copy) under tmp_path;
    give the owner write access back so any later removal of the tree succeeds."""
    yield
    for d, subdirs, _ in os.walk(tmp_path):
        for n in subdirs:
            p = os.path.join(d, n)
            st = os.lstat(p)
            if not stat.S_ISLNK(st.st_mode) and not st.st_mode & stat.S_IWUSR:
                os.chmod(p, stat.S_IMODE(st.st_mode) | stat.S_IWUSR)


# ---- the lane's fixture files -----------------------------------------------------------------------------------
def lane_fixture(cid):
    return fixture(f"{cid}.{LANE}")


def lane_cases(cid):
    return lane_fixture(cid)["cases"]


def validate_case(case):
    """A fixture case may name only keys this module reads (a key nobody reads passes for nothing, claims §5)."""
    assert set(case) <= CASE_KEYS, ("unknown case keys", sorted(set(case) - CASE_KEYS))
    assert case["name"] and case["why"], case["name"]
    assert case["today"] in ("RED", "GREEN") and (case["today"] == "GREEN" or case.get("red_reason")), case["name"]
    exp = case["expect"]
    assert EXPECT_REQUIRED <= set(exp), ("missing expect keys", sorted(EXPECT_REQUIRED - set(exp)))
    assert set(exp) <= EXPECT_REQUIRED | EXPECT_OPTIONAL, ("unread expect keys", sorted(set(exp) - EXPECT_REQUIRED
                                                                                        - EXPECT_OPTIONAL))
    assert exp["mode"] in MODES, exp["mode"]
    assert exp["rows_added"] in (0, 1), exp["rows_added"]
    if exp["rows_added"] == 1:
        assert "row_checker" in exp, ("a row case names the row's checker", case["name"])


def expand_case(site, case):
    """`$PULLSHA` = sha256 of the pull record the case itself writes (R17: computed here from those bytes), then the
    locked placeholders ($PY, $REPO, $SENTINEL, ...)."""
    raw = json.dumps(case)
    if "$PULLSHA" in raw:
        pulls = [s["text"] for s in case.get("setup", []) if s.get("write") == PULL_FILE]
        assert len(pulls) == 1, "a case naming $PULLSHA writes the pull record exactly once"
        raw = raw.replace("$PULLSHA", sha256_bytes(pulls[0].encode("utf-8")))
    return site.expand(json.loads(raw))


# ---- the K13 contract (claims 0.3, C-GATE-12) ------------------------------------------------------------------
def assert_k13(obj, mode, with_error=False, with_pin=False):
    """The exact K13 key set (+ `error` on an error object only, + `pin` only under --pin-input), `mode` as the
    command line selected it, and the 0.3 value rules every object obeys. Never edits the locked assert_k12."""
    # re-pinned by the round-5 retire commit (claims round-4 row `assert_k13`): KS of claims 0.7, K13 + `input_stamp`
    # on a resume-only or inspection object (R-GATE-05, revision 7)
    expected = K13 | ({"error"} if with_error else set()) | ({"pin"} if with_pin else set())
    expected |= {"input_stamp"} if mode in ("inspection", "resume-only") else set()
    assert set(obj) == expected, ("key set", "extra:", sorted(set(obj) - expected),
                                  "missing:", sorted(expected - set(obj)))
    if "input_stamp" in expected:
        st = obj["input_stamp"]
        assert (st is None) is (obj["input_hash"] is None) and (st is None or (type(st) is str and HEX64.match(st))), (
            "input_stamp null exactly when input_hash is, else hex", st, obj["input_hash"])
    assert mode in MODES and obj["mode"] == mode, ("mode", obj["mode"], "want", mode)
    assert type(obj["ok"]) is bool and type(obj["skipped"]) is bool, obj
    assert type(obj["exit"]) is int and obj["exit"] in (0, 1, 2), ("exit", obj["exit"])
    assert obj["status"] in ("pass", "fail", None), ("status", obj["status"])
    assert obj["ok"] is (obj["skipped"] or obj["status"] == "pass"), ("ok identity", obj["ok"], obj["skipped"],
                                                                       obj["status"])
    want_exit = 2 if with_error else 1 if obj["status"] == "fail" else 0
    assert obj["exit"] == want_exit, ("exit for this outcome", obj["exit"], "want", want_exit)
    assert type(obj["slug"]) is str and type(obj["stage"]) is str, obj
    assert type(obj["inputs"]) is list, obj["inputs"]
    for r in obj["inputs"]:
        assert type(r) is dict and set(r) == {"path", "sha256"}, r
        assert type(r["path"]) is str and type(r["sha256"]) is str and HEX64.match(r["sha256"]), r
    paths = [r["path"] for r in obj["inputs"]]
    assert paths == sorted(set(paths)), ("inputs sorted by path, each once", paths)
    assert obj["input_hash"] is None or (type(obj["input_hash"]) is str and HEX64.match(obj["input_hash"])), obj
    assert (obj["input_hash"] is None) is (obj["inputs"] == []), ("input_hash and inputs fill together", obj)
    for k in ("row_id", "report_bytes"):
        assert obj[k] is None or (type(obj[k]) is int and obj[k] >= 0), (k, obj[k])
    row = obj["row_id"] is not None
    assert (obj["status"] is not None) is row and (obj["report_bytes"] is not None) is row, (
        "status, row_id and report_bytes null together (no row appended)", obj)
    assert obj["resume"] is None or type(obj["resume"]) is dict, obj["resume"]
    assert obj["checker"] is None or type(obj["checker"]) is dict, obj["checker"]
    assert (obj["checker"] is not None) is (mode == "checker" and row), ("checker object on a checker row only",
                                                                          obj["checker"])
    if with_error:
        err = obj["error"]
        assert type(err) is str and ": " in err and TOKEN.match(err.split(": ", 1)[0]), err
        assert obj["ok"] is False and obj["skipped"] is False and not row, obj
    if mode == "inspection":
        assert obj["resume"] is None and obj["skipped"] is False, ("inspection never consults resume", obj["resume"])
    elif not with_error:
        assert type(obj["resume"]) is dict and type(obj["resume"].get("skip")) is bool, ("resume ran", obj["resume"])
        if mode == "resume-only":
            assert not row and obj["skipped"] is obj["resume"]["skip"], ("a resume answer", obj)
        elif obj["skipped"]:
            assert obj["resume"]["skip"] is True and not row, ("a skip object", obj)
        else:
            assert row, ("a checker run that did not skip appends a row", obj)
    if with_pin:
        pins = obj["pin"] if type(obj["pin"]) is list else [obj["pin"]]
        assert pins, obj["pin"]
        for pin in pins:
            if pin is None:
                assert with_error, ("pin null only on an error object whose stop came first", obj["pin"])
                continue
            assert type(pin) is dict and set(pin) == PIN_KEYS, pin
            assert type(pin["spec"]) is str and (pin["path"] is None or type(pin["path"]) is str), pin
            assert type(pin["added"]) is bool and pin["reason"] in PIN_REASONS, pin


def _no_repeated_key(pairs):
    keys = [k for k, _ in pairs]
    assert len(keys) == len(set(keys)), ("a key repeated in one object", sorted({k for k in keys if keys.count(k) > 1}))
    return dict(pairs)


def _no_constant(name):
    raise AssertionError(f"{name} is no JSON value")


def strict_object(stdout_bytes):
    """E3 read strictly (C-GATE-12): the locked reader's rule (one object on one line, at most one trailing
    newline), then three rules it lacks: the bytes decode as UTF-8 without replacement, no key repeats at any depth
    (`json.loads` keeps the last one, a consumer that keeps the first reads another object), and no NaN/Infinity
    (`json.loads` reads them, strict JSON has none)."""
    obj = parse_one_object(stdout_bytes)
    text = stdout_bytes.decode("utf-8")
    again = json.loads(text.strip(), object_pairs_hook=_no_repeated_key, parse_constant=_no_constant)
    assert again == obj, "the strict parse differs from the plain one"
    return again


def one_object(proc):
    """E3: stdout parses whole as one strict JSON object (0.3); a failure names the exit code and the stderr tail,
    so a usage refusal (stdout 0 bytes, exit 2) reads as what it is."""
    try:
        return strict_object(proc.stdout)
    except (AssertionError, ValueError) as e:
        raise AssertionError(f"stdout is not one JSON object (exit {proc.returncode}, stdout {len(proc.stdout)} "
                             f"bytes): {e}; stderr tail: {stderr_text(proc)[-300:]!r}") from None


# ---- .truth as the ledger's territory (0.2, 0.4, Q3; C-GATE-13's check) ----------------------------------------
def _entry(path):
    st = os.lstat(path)
    if stat.S_ISLNK(st.st_mode):
        return ("link", os.readlink(path))
    if stat.S_ISDIR(st.st_mode):
        return ("dir", stat.S_IMODE(st.st_mode))
    if stat.S_ISREG(st.st_mode):
        return ("file", sha256_path(path), stat.S_IMODE(st.st_mode))
    return ("other", st.st_mode)


def truth_state(repo):
    """Every entry under R/.truth as {rel: kind+bytes+mode}; {".": ...} when .truth is no directory; None if absent."""
    root = os.path.join(repo, ".truth")
    if not os.path.lexists(root):
        return None
    if not stat.S_ISDIR(os.lstat(root).st_mode):
        return {".": _entry(root)}
    out = {}
    for d, subdirs, names in os.walk(root):
        for n in sorted(subdirs) + sorted(names):
            full = os.path.join(d, n)
            out[os.path.relpath(full, root)] = _entry(full)
    return out


def assert_truth_only_ledger_open(before, after, oracle, repo):
    """No row and nothing else: every entry that existed under .truth keeps its kind, bytes and mode; a new entry is
    one `ledger.py`'s own open makes (present in the oracle copy after `ledger.py resume` opened it), with the
    oracle's bytes, or a ledger.db holding no gate row."""
    before, after, oracle = before or {}, after or {}, oracle or {}
    for rel, e in sorted(before.items()):
        assert after.get(rel) == e, ("an entry under .truth changed", rel, e, after.get(rel))
    new = sorted(set(after) - set(before))
    allowed = set(oracle) - set(before)
    assert set(new) <= allowed, ("new under .truth beyond ledger.py's own open", new, sorted(allowed))
    for rel in new:
        if rel == "ledger.db":
            assert (sqlite_gate_count(repo) or 0) == 0, "a new ledger.db holds gate rows"
        else:
            assert after[rel] == oracle[rel], ("a new .truth entry differs from ledger.py's own", rel, after[rel],
                                               oracle[rel])


def _jsonl_link_target(before, after):
    """Where a symlinked ledger.jsonl points, as a path under .truth (None when it is no link, or points out)."""
    for state in (before, after):
        entry = (state or {}).get("ledger.jsonl")
        if entry and entry[0] == "link" and not os.path.isabs(entry[1]):
            rel = os.path.normpath(entry[1])
            return None if rel.startswith("..") else rel
    return None


def assert_truth_only_ledger_files(before, after, oracle):
    """A row run (C-GATE-15, R-GATE-08 observed at run time): .truth ends holding only names ledger.py itself
    writes (those its own open makes in the oracle copy, plus ledger.jsonl, plus the file a symlinked ledger.jsonl
    points at), and every entry but the ledger files keeps its bytes; a new one other than those equals ledger.py's
    own."""
    before, after, oracle = before or {}, after or {}, oracle or {}
    target = _jsonl_link_target(before, after)
    stores = ("ledger.jsonl", "ledger.db") + ((target,) if target else ())
    names_ok = set(before) | set(oracle) | set(stores)
    assert set(after) <= names_ok, ("a file under .truth that ledger.py does not write", sorted(set(after) - names_ok))
    for rel in sorted(set(after) - set(stores)):
        want = before[rel] if rel in before else oracle[rel]
        assert after[rel] == want, ("an entry under .truth differs from ledger.py's own", rel, after[rel], want)


def assert_every_row_agrees(repo):
    """C-GATE-15: count(sqlite gate) == count(jsonl gate lines) and each line equals its row field for field."""
    recs = [rec for _, rec in gate_records(repo)]
    rows = sqlite_gate_rows(repo) or []
    assert len(recs) == len(rows), ("jsonl gate lines vs sqlite gate rows", len(recs), len(rows))
    for rec, row in zip(recs, rows):
        assert {k: rec.get(k, "<missing>") for k in SQLITE_COLS} == row, (rec, row)


def assert_only_the_row_was_added(old, new, raw):
    """C-GATE-15 (and the one line of C-GATE-14): a writing run appends exactly one line to the jsonl and nothing
    else. `old` and `new` are the file's bytes before and after (None = no file), `raw` is the new gate row's own
    line as the test reads it back; the bytes the run added are that line alone, ending in one newline. The shared
    `gate_records` skips a blank line and every line whose op is not gate, and the count compares gate lines only,
    so only this byte comparison sees a blank line, a second copy of the row or a line of another op written beside
    the row."""
    old = old or b""
    assert new is not None and new.startswith(old), "old ledger bytes rewritten"
    added = new[len(old):]
    assert added == raw.encode("utf-8") and added.endswith(b"\n") and added.count(b"\n") == 1, (
        "the bytes the run added to ledger.jsonl are not the new gate row's line alone", added[:300], raw[:200])


def expect_one_row(site, out, status, exit_code, **kw):
    """The locked expect_row (one row in both stores, the stores agree, the object's row_id and report_bytes match
    the record) and the byte check on what the run appended to the jsonl; returns the jsonl record."""
    rec = expect_row(site, out, status, exit_code, **kw)
    assert_only_the_row_was_added(out.before["jsonl"], out.after["jsonl"], gate_records(site.repo)[-1][0])
    return rec


# ---- one fixture case: setup, oracles on a pre-run copy, the run, then every assertion ---------------------------
class Run:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def run_case(site, case):
    validate_case(case)
    case = expand_case(site, case)
    if case.get("skip_if_root") and os.geteuid() == 0:
        pytest.skip("running as root: a 0444 file stays writable")
    run_setup_and_pre_runs(site, case)
    exp, flags = case["expect"], case["flags"]
    stage = flag_value(flags, "--stage")
    inputs = exp.get("inputs_paths") or flag_inputs(flags)
    copy = take_copy(site)  # G right before the run: the ground of every ledger.py oracle (R17)
    oracle_resume = resume_on(copy, "acme", stage, inputs, site.repo)  # this open is also ledger.py's own open
    truth_oracle, truth_before = truth_state(copy), truth_state(site.repo)
    before = site.snapshot()
    cmd = site.driver_cmd(flags, checker=case["checker"], inspection=case["inspection"])
    cwd = site.elsewhere if case.get("cwd") == "elsewhere" else site.cwd
    proc, wall = site.run_driver(cmd, cwd=cwd, env=case.get("env") or {})
    after, truth_after = site.snapshot(), truth_state(site.repo)
    obj = one_object(proc)
    tail = list(case["checker"]) if case["checker"] is not None else None
    return Run(case=case, proc=proc, wall=wall, obj=obj, tail=tail, before=before, after=after, copy=copy,
               inputs=inputs, oracle_resume=oracle_resume, truth_oracle=truth_oracle, truth_before=truth_before,
               truth_after=truth_after)


def assert_row_twin(site, r, want, stage):
    """C-GATE-14: `ledger.py gate` on the pre-run copy of G writes the twin; the driver's row equals it in its key
    set and in every value except id and at, as a jsonl line and as a sqlite row; the raw line is sorted."""
    inputs = want.get("inputs") or rel_inputs(site.repo, r.inputs)
    ledger_gate_row(r.copy, stage, want["status"], want["checker"], inputs, want["report"], want.get("model"))
    (raw_d, rec_d), (_, rec_o) = gate_records(site.repo)[-1], gate_records(r.copy)[-1]
    assert set(rec_d) == set(rec_o) == ROW_KEYS and rec_d["op"] == "gate", (sorted(rec_d), sorted(rec_o))
    drop = ("id", "at")
    assert {k: v for k, v in rec_d.items() if k not in drop} == {k: v for k, v in rec_o.items() if k not in drop}, (
        "driver row vs ledger.py gate row", rec_d, rec_o)
    assert raw_d == json.dumps(json.loads(raw_d), sort_keys=True) + "\n", raw_d[:200]
    row_d, row_o = sqlite_gate_rows(site.repo)[-1], sqlite_gate_rows(r.copy)[-1]
    assert {k: v for k, v in row_d.items() if k not in drop} == {k: v for k, v in row_o.items() if k not in drop}, (
        "driver sqlite row vs ledger.py sqlite row", row_d, row_o)


def check_case(site, r):
    """Behaviour first (E1, E3, E2, oracles, side effects), the K13 key set last (0.6 round-3 rule)."""
    case, exp, obj, p = r.case, r.case["expect"], r.obj, r.proc
    flags, insp, mode = case["flags"], case["inspection"], exp["mode"]
    stage = flag_value(flags, "--stage")
    with_error, with_pin = "error_prefix" in exp, bool(exp.get("pin_key"))
    err = stderr_text(p)[-400:]
    # E1 + E3: the exit field echoes the process exit, and both are the case's
    assert obj["exit"] == p.returncode, ("the exit field differs from the process exit", obj["exit"], p.returncode)
    assert p.returncode == exp["exit"], ("exit", p.returncode, "want", exp["exit"], obj, err)
    assert (obj["status"], obj["skipped"], obj["ok"]) == (exp["status"], exp["skipped"], exp["ok"]), (
        "status/skipped/ok", obj["status"], obj["skipped"], obj["ok"], "want", exp["status"], exp["skipped"], exp["ok"])
    assert obj["slug"] == "acme" and obj["stage"] == stage, (obj["slug"], obj["stage"])
    if with_error:
        assert str(obj.get("error", "")).startswith(exp["error_prefix"]), ("error", obj.get("error"), "want prefix",
                                                                          exp["error_prefix"])
    else:
        assert "error" not in obj, ("an error key off exit 2", obj.get("error"))
    assert ("pin" in obj) is with_pin, ("the pin key appears with --pin-input alone", obj.get("pin", "<absent>"))
    # inputs and hash: the 0.1 oracle from the bytes the test wrote
    digest, rows = oracle_inputs(site.repo, r.inputs)
    if with_error and exp["error_prefix"].startswith("input_missing"):
        assert obj["input_hash"] is None and obj["inputs"] == [], (obj["input_hash"], obj["inputs"])
    elif with_error:
        assert (obj["input_hash"], obj["inputs"]) in ((None, []), (digest, rows)), (obj["input_hash"], obj["inputs"])
    else:
        assert digest is not None and obj["input_hash"] == digest and obj["inputs"] == rows, (
            obj["input_hash"], obj["inputs"], digest, rows)
    # resume: ledger.py's own answer on the pre-run copy wherever resume ran; null where it never runs
    if with_error:
        assert obj["resume"] is None, ("an error object answers before resume (R-GATE-05 order)", obj["resume"])
    elif mode == "inspection":
        assert obj["resume"] is None, ("inspection never consults resume (R-GATE-02)", obj["resume"])
    else:
        assert r.oracle_resume is not None, "ledger.py resume could not answer on the pre-run copy"
        assert obj["resume"] == r.oracle_resume, ("resume vs ledger.py resume", obj["resume"], r.oracle_resume)
        want_skip = r.oracle_resume["skip"] is True and (mode == "resume-only" or "--force" not in flags)
        assert obj["skipped"] is want_skip, ("skipped vs the oracle answer", obj["skipped"], want_skip)
    if "resume_skip" in exp:
        assert obj["resume"]["skip"] is exp["resume_skip"], obj["resume"]
    if "resume_reason" in exp:
        assert obj["resume"]["reason"] == exp["resume_reason"], obj["resume"]
    # the checker object: on a checker row only
    if mode == "checker" and not with_error and not obj["skipped"]:
        ch = obj["checker"]
        assert type(ch) is dict and ch.get("argv") == r.tail, ("checker object", ch, r.tail)
        if "checker_exit" in exp:
            assert ch.get("exit") == exp["checker_exit"], ("checker.exit", ch.get("exit"), exp["checker_exit"])
    else:
        assert obj["checker"] is None, ("checker object off a checker row", obj["checker"])
    # E2: the two stores, read back by the test
    added = (r.after["gates"] - r.before["gates"], (r.after["count"] or 0) - (r.before["count"] or 0))
    assert added == (exp["rows_added"], exp["rows_added"]), ("rows added (jsonl, sqlite)", added, exp["rows_added"])
    if exp.get("stores_agree", True):
        assert_stores_agree(site.repo)
    else:
        rec, row = latest_pair(site.repo)
        assert rec is not None and row is not None and {k: rec[k] for k in SQLITE_COLS} == row, (rec, row)
    if exp.get("per_row_agree"):
        assert_every_row_agrees(site.repo)
    if "store_counts" in exp:
        assert r.after["gates"] == r.after["count"] == exp["store_counts"], (r.after["gates"], r.after["count"])
    if "jsonl_gate_lines" in exp:
        assert r.after["gates"] == exp["jsonl_gate_lines"], r.after["gates"]
    if "sqlite_rows" in exp:
        assert r.after["count"] == exp["sqlite_rows"], r.after["count"]
    if exp["rows_added"] == 0:
        assert (obj["status"], obj["row_id"], obj["report_bytes"]) == (None, None, None), obj
        assert r.after["jsonl"] == r.before["jsonl"], "ledger bytes changed without a row"
        assert_truth_only_ledger_open(r.truth_before, r.truth_after, r.truth_oracle, site.repo)
    else:
        assert_only_the_row_was_added(r.before["jsonl"], r.after["jsonl"], gate_records(site.repo)[-1][0])
        assert_truth_only_ledger_files(r.truth_before, r.truth_after, r.truth_oracle)
        rec, row = latest_pair(site.repo)
        assert set(rec) == ROW_KEYS and rec["op"] == "gate", rec
        assert obj["row_id"] == rec["id"] == row["id"], (obj["row_id"], rec["id"], row["id"])
        assert (rec["slug"], rec["stage"], rec["status"]) == ("acme", stage, obj["status"]), rec
        assert rec["input_hash"] == digest and json.loads(rec["inputs"]) == rows, rec
        assert rec["checker"] == exp["row_checker"], ("row checker", rec["checker"], "want", exp["row_checker"])
        want_model = exp["row_model"] if "row_model" in exp else (insp["model"].strip() if insp else None)
        assert rec["model"] == want_model, ("row model", rec["model"], want_model)
        assert type(rec["report"]) is str and obj["report_bytes"] == len(rec["report"].encode("utf-8")), (
            obj["report_bytes"], rec["report"][:120])
        if "report_equals" in exp:
            assert rec["report"] == exp["report_equals"], (rec["report"][:200], exp["report_equals"][:200])
        if exp.get("raw_line_sorted"):
            raw = gate_records(site.repo)[-1][0]
            assert raw == json.dumps(json.loads(raw), sort_keys=True) + "\n", raw[:200]
    if "row_id" in exp:
        assert obj["row_id"] == exp["row_id"], (obj["row_id"], exp["row_id"])
    # side effects
    if "sentinel" in exp:
        assert os.path.exists(site.sentinel) is exp["sentinel"], ("sentinel", os.path.exists(site.sentinel))
    site.assert_untouched(r.before)
    assert os.listdir(site.cwd) == [] and os.listdir(site.home) == [] and os.listdir(site.xdg) == []
    # C-GATE-14 oracles: the twin row and ledger.py's resume on the driver's row
    if "row_equals_ledger_gate" in exp:
        assert_row_twin(site, r, exp["row_equals_ledger_gate"], stage)
    if exp.get("ledger_resume_skip"):
        ans = ledger_resume(take_copy(site), stage, rel_inputs(site.repo, r.inputs))
        assert ans["skip"] is True and ans["reason"] == "latest gate passed on these inputs", ans
    # last: the K13 key set and the 0.3 value rules (red today on K12 alone where everything above holds)
    assert_k13(obj, mode, with_error=with_error, with_pin=with_pin)
    return obj


def drive_r3(site, flags, checker=None, inspection=None, slug="acme"):
    """One hand-written run with the universal checks (one object, exit echoed, slug and stage echoed, TREE(G) and
    the empty directories untouched); the caller runs assert_k13 last."""
    before = site.snapshot()
    p, wall, tail = site.run(flags, checker=checker, inspection=inspection, slug=slug)
    obj = one_object(p)
    after = site.assert_untouched(before)
    assert obj["exit"] == p.returncode, (obj["exit"], p.returncode, stderr_text(p)[-400:])
    assert (obj["slug"], obj["stage"]) == (slug, flag_value(flags, "--stage")), (obj["slug"], obj["stage"])
    return Outcome(p, wall, obj, tail, before, after)


def assert_twin_of_last_row(repo, copy, stage, status, checker, inputs, report, model=None):
    """C-GATE-14 for a hand-written step: ledger.py gate on `copy` (G before the step) vs the driver's last row."""
    ledger_gate_row(copy, stage, status, checker, inputs, report, model)
    (raw_d, rec_d), (_, rec_o) = gate_records(repo)[-1], gate_records(copy)[-1]
    drop = ("id", "at")
    assert set(rec_d) == set(rec_o) == ROW_KEYS, (sorted(rec_d), sorted(rec_o))
    assert {k: v for k, v in rec_d.items() if k not in drop} == {k: v for k, v in rec_o.items() if k not in drop}, (
        rec_d, rec_o)
    assert raw_d == json.dumps(json.loads(raw_d), sort_keys=True) + "\n", raw_d[:200]


# =================================================================================================================
# C-GATE-12 · One JSON object on stdout, the K13 key set, and `ok` that cannot lie
# =================================================================================================================
@pytest.mark.parametrize("case", lane_cases("C-GATE-12"), ids=case_ids)
def test_C_GATE_12_one_object_k13_mode_exit_and_ok(site, case):
    """@claim C-GATE-12 — every run past argument parsing prints one JSON object whose key set is exactly K13 (+ error
    on exit 2 only, + pin only under --pin-input), `mode` the mode the command line selected, `exit` the observed
    process exit (0 pass/skip/resume answer, 1 fail, 2 refusal), ok == (skipped or status == pass), slug/stage echoed,
    inputs [{path, sha256}]; (a)-(m) across pass, fail, skip, error, noise, signal death, inspection, resume-only and
    --pin-input. Today RED: K12 on every case; (g) also resume, (h)/(h2)/(i)/(l) a usage refusal, (k) exit 2."""
    r = run_case(site, case)
    check_case(site, r)


def test_C_GATE_12_slug_and_stage_echo_the_flags_in_every_mode_k13(site):
    """@claim C-GATE-12 — `slug` and `stage` echo the flags, not a default: slug `beta-2` with stage `dashboard-match`
    (checker), `spec-inspection` (inspection) and `dashboard-match` again (resume-only, answering skip on the row the
    first run wrote); each object's `mode` is its own, and the rows carry the same slug and stage. Today RED: the
    resume-only step is a usage refusal (the first two steps already echo), then K12."""
    slug, rest = "beta-2", DEFAULT_FLAGS[2:]
    outs = []
    out1 = drive_r3(site, ["--stage", "dashboard-match"] + rest, checker=OK, slug=slug)
    rec1 = expect_one_row(site, out1, "pass", 0, row_id=1, slug=slug)
    assert rec1["stage"] == "dashboard-match", rec1
    outs.append((out1, "checker"))
    out2 = drive_r3(site, ["--stage", "spec-inspection"] + rest, inspection=INSPECTION_PASS, slug=slug)
    rec2 = expect_one_row(site, out2, "pass", 0, row_id=2, slug=slug)
    assert rec2["stage"] == "spec-inspection", rec2
    outs.append((out2, "inspection"))
    out3 = drive_r3(site, ["--stage", "dashboard-match"] + rest + ["--resume-only"], slug=slug)
    assert (out3.proc.returncode, out3.obj["skipped"], out3.obj["ok"]) == (0, True, True), out3.obj
    assert out3.obj["resume"]["gate_id"] == 1, out3.obj["resume"]
    outs.append((out3, "resume-only"))
    for out, mode in outs:
        assert_k13(out.obj, mode)


def _sample(**kw):
    """A well-formed checker pass object (0.3), changed by kw; a key given the value _DROP is removed."""
    hx = "a" * 64
    obj = {"ok": True, "exit": 0, "slug": "acme", "stage": "spec", "mode": "checker", "skipped": False,
           "status": "pass", "row_id": 1, "input_hash": hx, "inputs": [{"path": "docs/a.md", "sha256": hx}],
           "checker": {"name": "x", "argv": ["x"], "exit": 0, "stdout_bytes": 0, "stderr_bytes": 0, "seconds": 0.0},
           "resume": {"skip": False, "reason": "no gate yet", "input_hash": hx}, "report_bytes": 0}
    for k, v in kw.items():
        if v is _DROP:
            obj.pop(k)
        else:
            obj[k] = v
    return obj


_DROP = object()
_HIT = {"skip": True, "reason": "latest gate passed on these inputs", "input_hash": "a" * 64, "gate_id": 1}
_SKIP = dict(skipped=True, status=None, row_id=None, checker=None, report_bytes=None, resume=_HIT)
_FAIL = dict(ok=False, exit=1, status="fail")
_ERROR = dict(ok=False, exit=2, status=None, row_id=None, checker=None, report_bytes=None, resume=None,
              error="ledger_unwritable: cannot append to .truth/ledger.jsonl")
_STAMP = "e" * 64  # KS (claims 0.7): the round-5 retire commit gives each resume-only and inspection sample its stamp
_RO_MISS = dict(mode="resume-only", ok=False, status=None, row_id=None, checker=None, report_bytes=None,
                input_stamp=_STAMP)
_RO_HIT = dict(mode="resume-only", ok=True, skipped=True, status=None, row_id=None, checker=None, report_bytes=None,
               resume=_HIT, input_stamp=_STAMP)
_INSP = dict(mode="inspection", checker=None, resume=None, input_stamp=_STAMP)
_PIN = {"spec": "docs/specs/a.md", "path": "docs/specs/pulls/a.json", "added": True, "reason": None}


def test_C_GATE_12_assert_k13_self_check_says_no_to_each_violation():
    """@claim C-GATE-12 — GREEN-TODAY: self-check of this module's K13 reader on sample objects and stdout bytes (reads
    no driver; sits beside the driver cases above). Every well-formed outcome passes; every violation the claim names
    is refused: two objects, a banner or a trailing log line on stdout, an object over several lines, a key repeated
    at any depth, NaN/Infinity, stdout that is not UTF-8, `ok: true` with fail or with error, an exit field that
    disagrees with the outcome, a number where a boolean or an integer belongs (`ok: 1`, `exit: 0.0`), an input
    pair or a status/row_id/report_bytes triple that does not fill together, an extra key, `status: "skipped"`/
    `"error"`, `mode` missing or `check`, `pin: null` on a run without the flag, `exit: 3` relayed from a
    checker."""
    good = [
        ("checker pass", _sample(), "checker", False, False),
        ("checker fail", _sample(**_FAIL), "checker", False, False),
        ("checker skip", _sample(**_SKIP), "checker", False, False),
        ("error object", _sample(**_ERROR), "checker", True, False),
        ("input_missing error object", _sample(**{**_ERROR, "input_hash": None, "inputs": []}), "checker", True,
         False),
        ("resume-only miss", _sample(**_RO_MISS), "resume-only", False, False),
        ("resume-only hit", _sample(**_RO_HIT), "resume-only", False, False),
        ("resume-only error", _sample(**{**_ERROR, "mode": "resume-only", "input_stamp": _STAMP}), "resume-only", True,
         False),
        ("resume-only input_missing error", _sample(**{**_ERROR, "mode": "resume-only", "input_hash": None,
                                                       "inputs": [], "input_stamp": None}), "resume-only", True, False),
        ("inspection pass", _sample(**_INSP), "inspection", False, False),
        ("inspection fail", _sample(**{**_INSP, **_FAIL}), "inspection", False, False),
        ("pin run", _sample(pin=_PIN), "checker", False, True),
        ("pin error object, stop before the spec was read", _sample(**_ERROR, pin=None), "checker", True, True),
    ]
    bad = [
        ("KS: input_stamp missing on a resume-only object", _sample(**{k: v for k, v in _RO_MISS.items() if k != "input_stamp"}),
         "resume-only", False, False),
        ("KS: input_stamp missing on an inspection object", _sample(**{k: v for k, v in _INSP.items() if k != "input_stamp"}), "inspection",
         False, False),
        ("KS: input_stamp on a checker object", _sample(input_stamp=_STAMP), "checker", False, False),
        ("KS: input_stamp null beside a digest", _sample(**{**_RO_MISS, "input_stamp": None}), "resume-only", False,
         False),
        ("KS: input_stamp no hex digest", _sample(**{**_INSP, "input_stamp": "E" * 64}), "inspection", False, False),
        ("K12: mode missing", _sample(mode=_DROP), "checker", False, False),
        ("mode spelled check", _sample(mode="check"), "checker", False, False),
        ("the skip object on a resume-only run", _sample(**_SKIP), "resume-only", False, False),
        ("mode resume-only on a checker run", _sample(**_RO_MISS), "checker", False, False),
        ("pin: null on a run without the flag", _sample(pin=None), "checker", False, False),
        ("pin missing on a --pin-input run", _sample(), "checker", False, True),
        ("pin with a key short", _sample(pin={k: v for k, v in _PIN.items() if k != "reason"}), "checker", False,
         True),
        ("ok true with status fail", _sample(**{**_FAIL, "ok": True}), "checker", False, False),
        ("ok true on an error object", _sample(**{**_ERROR, "ok": True}), "checker", True, False),
        ("ok false on a pass", _sample(ok=False), "checker", False, False),
        ("ok true on a resume-only miss", _sample(**{**_RO_MISS, "ok": True}), "resume-only", False, False),
        ("extra key argv", _sample(argv=["x"]), "checker", False, False),
        ("error key off exit 2", _sample(error="ledger_unwritable: x"), "checker", False, False),
        ("error object exiting 0", _sample(**{**_ERROR, "exit": 0}), "checker", True, False),
        ("error object exiting 1", _sample(**{**_ERROR, "exit": 1}), "checker", True, False),
        ("status 'skipped' as a string", _sample(**{**_SKIP, "status": "skipped"}), "checker", False, False),
        ("status 'error' as a string", _sample(**{**_ERROR, "status": "error"}), "checker", True, False),
        ("exit 3 relayed from a checker", _sample(**{**_FAIL, "exit": 3}), "checker", False, False),
        ("exit 0 on a fail row", _sample(**{**_FAIL, "exit": 0}), "checker", False, False),
        ("exit 2 on a fail row (the checker's code passed through)", _sample(**{**_FAIL, "exit": 2}), "checker",
         False, False),
        ("exit a bool", _sample(exit=False), "checker", False, False),
        ("ok the number 1 on a pass", _sample(ok=1), "checker", False, False),
        ("exit the float 0.0 on a pass", _sample(exit=0.0), "checker", False, False),
        ("skipped the number 0", _sample(skipped=0), "checker", False, False),
        ("input_hash null beside input rows", _sample(input_hash=None), "checker", False, False),
        ("input_hash set beside no input rows", _sample(inputs=[]), "checker", False, False),
        ("row_id null beside a status", _sample(row_id=None), "checker", False, False),
        ("report_bytes null beside a row", _sample(report_bytes=None), "checker", False, False),
        ("inputs rows without sha256", _sample(inputs=[{"path": "docs/a.md"}]), "checker", False, False),
        ("inputs unsorted", _sample(inputs=[{"path": "b", "sha256": "a" * 64}, {"path": "a", "sha256": "a" * 64}]),
         "checker", False, False),
        ("status null beside a row id", _sample(status=None, ok=False), "checker", False, False),
        ("a checker object on a skip", _sample(**{**_SKIP, "checker": {"argv": ["x"]}}), "checker", False, False),
        ("resume on an inspection object", _sample(**{**_INSP, "resume": {"skip": False, "reason": "no gate yet"}}),
         "inspection", False, False),
        ("a checker object on an error object", _sample(**{**_ERROR, "checker": {"argv": ["x"]}}), "checker", True,
         False),
    ]
    misses = []  # a reader that raises on an object refuses it, whatever it raises (a test would read red)
    for label, obj, mode, with_error, with_pin in good:
        try:
            assert_k13(obj, mode, with_error=with_error, with_pin=with_pin)
        except Exception as e:
            misses.append(("refused a good object", label, f"{type(e).__name__}: {e}"[:200]))
    for label, obj, mode, with_error, with_pin in bad:
        try:
            assert_k13(obj, mode, with_error=with_error, with_pin=with_pin)
        except Exception:
            continue
        misses.append(("accepted a bad object", label))
    for label, raw in [("one object", b'{"a": 1}\n'), ("one object, no newline", b'{"a": 1}'),
                       ("nested values", b'{"a": {"b": [1, 2.5, null, true]}, "c": ""}\n'),
                       ("non-ASCII text as UTF-8", '{"a": "\u00e9"}\n'.encode("utf-8"))]:
        try:
            strict_object(raw)
        except (AssertionError, ValueError) as e:
            misses.append(("refused good stdout", label, str(e)[:200]))
    for label, raw in [("two objects (resume, then result)", b'{"a": 1}\n{"b": 2}\n'),
                       ("a banner before the object", b'running checker\n{"a": 1}\n'),
                       ("a trailing log line", b'{"a": 1}\ndone\n'),
                       ("two objects on one line", b'{"a": 1}{"b": 2}'),
                       ("empty stdout", b""),
                       ("a blank line after the object", b'{"a": 1}\n\n'),
                       ("one object over several lines", b'{\n  "a": 1\n}\n'),
                       ("a key repeated at the top level", b'{"ok": true, "ok": false}\n'),
                       ("a key repeated inside a nested object", b'{"checker": {"exit": 0, "exit": 1}}\n'),
                       ("NaN", b'{"seconds": NaN}\n'),
                       ("Infinity", b'{"seconds": Infinity}\n'),
                       ("-Infinity", b'{"seconds": -Infinity}\n'),
                       ("stdout bytes that are not UTF-8", b'{"a": "\xff"}\n')]:
        try:
            strict_object(raw)
        except (AssertionError, ValueError):
            continue
        misses.append(("accepted bad stdout", label))
    assert misses == [], misses


# =================================================================================================================
# C-GATE-13 · A ledger that cannot be opened or written stops the run before any checker starts
# =================================================================================================================
@pytest.mark.parametrize("case", lane_cases("C-GATE-13"), ids=case_ids)
def test_C_GATE_13_unwritable_ledger_k13_and_token_order(site, case):
    """@claim C-GATE-13 — the jsonl a directory, .truth a file, the db a directory or a text file, a 0444 jsonl (also
    beside a gate that would skip), a 0444 db, a 0555 .truth folder, a jsonl that is a dangling symlink (its target
    folder missing (i) or read-only (j)): a K13 + error object `ledger_unwritable`, exit 2, status/row_id/checker/
    resume null, sentinel absent (no checker started), the entries under .truth unchanged and only ledger.py's own
    open may add any; a writable prior ledger, a read-only input, or a dangling symlink into a writable folder lets
    the row land (the last keeps a probe from refusing every link); two faults name the token R-GATE-05 puts first
    (input_missing, same_model, report_unreadable before the probe; a resume-only run still probes). Today RED:
    K12 on every case; (e) also the token (ledger_unwritable before the report read); (d3)/(d4)/(i)/(j) also
    resume and the sentinel (the probe tests the jsonl alone, or reads a dangling link as an absent file, so the
    checker runs and the write fails afterwards, the verdict lost); (h) a usage refusal."""
    r = run_case(site, case)
    check_case(site, r)


# =================================================================================================================
# C-GATE-14 · A driver row is the row `ledger.py gate` would write
# =================================================================================================================
@pytest.mark.parametrize("case", lane_cases("C-GATE-14"), ids=case_ids)
def test_C_GATE_14_driver_row_equals_ledger_py_row_k13(site, case):
    """@claim C-GATE-14 — the driver's row equals, key set and every value except id and at, the row `ledger.py gate`
    writes on a copy of G taken before the run (same inputs, status, report text, model, and the R-GATE-11 checker
    name); the raw jsonl line is sorted; the bytes the run added to the jsonl are that line alone (one `\\n`, no blank
    line, no second line); the sqlite rows match; `ledger.py resume` skips on a driver pass row and the driver skips
    on a ledger.py pass row with ledger.py's own answer. Today RED: K12 on every case; (f) also the row's checker
    (`python3`, want `check.py`)."""
    r = run_case(site, case)
    check_case(site, r)


def test_C_GATE_14_c_mixed_ledger_rebuild_log_orphans_k13(site):
    """@claim C-GATE-14 (c) — a driver OK row, a `ledger.py gate` row and a driver inspection row in one ledger: each
    driver row equals its `ledger.py gate` twin on a copy taken before it (minus id/at; the inspection row carries
    model = the inspector), `log` lists ids 1-3 with ledger.py's own fields, `rebuild` replays 3 and `log` after equals
    `log` before, `orphans` answers byte-for-byte as before any row, `resume` skips on the driver pass row, each
    driver run added its row's line alone to the jsonl, which ends with three lines. Then the revision-2 checks: the
    inspection object carries checker and resume null, and all three objects are K13."""
    mixed = lane_fixture("C-GATE-14")["mixed"]
    fresh = ledger_cli(take_copy(site), ["orphans"])
    assert fresh.returncode == 0, stderr_text(fresh)[-300:]
    steps = []
    c1 = take_copy(site)
    out1 = drive_r3(site, DEFAULT_FLAGS, checker=OK)
    rec1 = expect_one_row(site, out1, "pass", 0, row_id=1)
    assert rec1["checker"] == PYBASE and rec1["model"] is None, rec1
    assert_twin_of_last_row(site.repo, c1, "spec", "pass", PYBASE, DEFAULT_INPUTS, '{"ok": true}\n')
    steps.append((out1, "checker"))
    lr = mixed["ledger_row"]
    row2 = ledger_gate_row(site.repo, lr["stage"], lr["status"], lr["checker"], DEFAULT_INPUTS, lr["report"])
    assert row2["id"] == 2 and row2["op"] == "gate", row2
    insp, stage3 = mixed["inspection"], mixed["inspection_stage"]
    c3 = take_copy(site)
    out3 = drive_r3(site, ["--stage", stage3] + DEFAULT_FLAGS[2:], inspection=insp)
    rec3 = expect_one_row(site, out3, "fail", 1, row_id=3)
    assert rec3["checker"] == "inspection" and rec3["model"] == insp["model"] and rec3["stage"] == stage3, rec3
    assert_twin_of_last_row(site.repo, c3, stage3, "fail", "inspection", DEFAULT_INPUTS,
                            "independent_of: " + insp["independent_of"] + "\n" + insp["report_text"], insp["model"])
    steps.append((out3, "inspection"))
    copy = take_copy(site)
    log_before = ledger_json(copy, ["log"])
    gates = log_before["gate"]
    assert [g["id"] for g in gates] == [1, 2, 3] and [g["status"] for g in gates] == ["pass", "pass", "fail"], gates
    assert [g["checker"] for g in gates] == [PYBASE, lr["checker"], "inspection"], gates
    assert [g["model"] for g in gates] == [None, None, insp["model"]], gates
    assert all(set(g) == set(SQLITE_COLS) for g in gates), gates
    assert ledger_json(copy, ["rebuild"]) == {"replayed": mixed["replayed"]}
    assert ledger_json(copy, ["log"]) == log_before
    orph = ledger_cli(copy, ["orphans"])
    assert (orph.returncode, orph.stdout) == (fresh.returncode, fresh.stdout), (orph.stdout, fresh.stdout)
    assert ledger_resume(copy, "spec", DEFAULT_INPUTS)["skip"] is True
    assert jsonl_bytes(copy) == jsonl_bytes(site.repo) and jsonl_bytes(copy).count(b"\n") == 3
    # revision 2 beyond the key set (0.3: null on every inspection object), then K13 on every object
    assert out3.obj["checker"] is None and out3.obj["resume"] is None, ("inspection object", out3.obj["resume"])
    for out, mode in steps:
        assert_k13(out.obj, mode)


# Retire commit (round 5), claims round-4 row `inspection_flags` (drive_r3: a four-flag inspection line on stage spec
# with a report that states nothing): no longer collected as a test. Its body stays, since the round-4 carry re-runs it
# by name (C-GATE-14.carry.json `c_mixed_json_ledger_lane`), which the round-5 carry re-runs with a stating report:
# test_gate_phase_r5_fault.py::test_C_GATE_14_r5_carry_mixed_ledger_with_a_stating_report.
test_C_GATE_14_c_mixed_ledger_rebuild_log_orphans_k13.__test__ = False


# =================================================================================================================
# C-GATE-15 · Rows go through `ledger.py`'s code, so the database and the jsonl always agree
# =================================================================================================================
@pytest.mark.parametrize("case", lane_cases("C-GATE-15"), ids=case_ids)
def test_C_GATE_15_stores_agree_and_the_driver_reads_what_ledger_py_reads_k13(site, case):
    """@claim C-GATE-15 — after the run count(sqlite gate) == count(jsonl gate lines), every jsonl gate line equals its
    sqlite row and the latest pair matches with its id; a writing run adds exactly one line to the jsonl, the new gate
    row's own, and one sqlite row; a pass line only the jsonl holds (the test's own append) never makes the driver
    skip: it reads the store ledger.py reads. Today RED: K12 on every case."""
    r = run_case(site, case)
    check_case(site, r)


def test_C_GATE_15_stores_agree_after_ok_inspection_force_and_bad1_k13(site):
    """@claim C-GATE-15 — the claim's Check line on one ledger: after each of OK, an inspection, OK --force (over a
    passing gate) and BAD1 --force, count(sqlite gate) == count(jsonl gate lines) == the step number, every line
    equals its sqlite row field for field, the latest pair matches with its id, and each run added its row's line
    alone to the jsonl. Then the revision-2 checks: the inspection object carries resume null, and every object is
    K13."""
    seq = lane_fixture("C-GATE-15")["sequence"]
    assert seq["why"] and seq["today"] in ("RED", "GREEN")
    insp_flags = ["--stage", "spec-inspection"] + DEFAULT_FLAGS[2:]
    steps = [(DEFAULT_FLAGS, OK, None, "pass", 0, "checker"),
             (insp_flags, None, INSPECTION_PASS, "pass", 0, "inspection"),
             (DEFAULT_FLAGS + ["--force"], OK, None, "pass", 0, "checker"),
             (DEFAULT_FLAGS + ["--force"], BAD1, None, "fail", 1, "checker")]
    outs = []
    for n, (flags, checker, insp, status, code, mode) in enumerate(steps, 1):
        out = drive_r3(site, flags, checker=checker, inspection=insp)
        expect_one_row(site, out, status, code, row_id=n)
        assert_every_row_agrees(site.repo)
        assert len(gate_records(site.repo)) == sqlite_gate_count(site.repo) == n
        rec, row = latest_pair(site.repo)
        assert {k: rec[k] for k in SQLITE_COLS} == row and row["id"] == n, (rec, row)
        if "--force" in flags:
            assert out.obj["resume"]["skip"] is True, ("--force ran over a passing gate", out.obj["resume"])
        outs.append((out, mode))
    for out, mode in outs:
        if mode == "inspection":
            assert out.obj["resume"] is None, ("inspection never consults resume", out.obj["resume"])
    for out, mode in outs:
        assert_k13(out.obj, mode)


def test_C_GATE_15_added_bytes_self_check_says_no_to_each_violation():
    """@claim C-GATE-15 — GREEN-TODAY: self-check of this module's row-growth guard on sample bytes (reads no driver).
    A first row (no file, or an empty file) and a row after old lines pass; a blank line before or after the row, the
    row twice, a line of another op before or after it, junk text after it, a row without its newline, a rewritten
    old line, no row at all and a vanished file are each refused (the shared reader skips blank and non-gate lines,
    so only these bytes tell)."""
    def line(**kw):
        return (json.dumps({"op": "gate", "slug": "acme", **kw}, sort_keys=True) + "\n").encode("utf-8")

    old, new_row, other = line(id=1), line(id=2), line(id=1, op="artifact")
    raw = new_row.decode("utf-8")
    good = [("a row after one old line", old, old + new_row),
            ("a first row, no ledger file before", None, new_row),
            ("a first row in an empty file", b"", new_row)]
    bad = [("a blank line before the row", old, old + b"\n" + new_row),
           ("a blank line after the row", old, old + new_row + b"\n"),
           ("the row twice", old, old + new_row + new_row),
           ("a line of another op after the row", old, old + new_row + other),
           ("a line of another op before the row", old, old + other + new_row),
           ("junk text after the row", old, old + new_row + b"x\n"),
           ("an old line rewritten", old, old.replace(b"acme", b"beta") + new_row),
           ("no row added", old, old),
           ("the file gone", old, None)]
    misses = []
    for label, o, n in good:
        try:
            assert_only_the_row_was_added(o, n, raw)
        except Exception as e:
            misses.append(("refused good growth", label, f"{type(e).__name__}: {e}"[:200]))
    for label, o, n in bad:
        try:
            assert_only_the_row_was_added(o, n, raw)
        except Exception:
            continue
        misses.append(("accepted bad growth", label))
    try:  # the row without its newline: the added bytes equal the raw text, yet no line ends
        assert_only_the_row_was_added(old, old + new_row[:-1], raw[:-1])
        misses.append(("accepted bad growth", "the row without its newline"))
    except AssertionError:
        pass
    assert misses == [], misses
