"""Round-4 tests for gate_phase.py, lane `unreadable` (truth-loop v2, build step 7; spec revision 7).

Claims: docs/specs/gate-phase-claims.md, C-GATE-02 round 4 ((4a) to (4m): token 2 `input_unreadable`, R-GATE-05, D12)
and C-GATE-28 round 4 ((4a) to (4i): the pin reading `unreadable` and the default J-5, R-GATE-12). Every test names its
claim in its name and carries an `@claim` tag. Known-bad descriptors (claims §5, round 4, key `round4_cases`):
fixtures/known-bad/C-GATE-02.unreadable.json and fixtures/known-bad/C-GATE-28.unreadable.json.

Shared helpers come from the modules beside this file, imported and never copied or edited: test_gate_phase.py (the
Site world under tmp_path, the driver command line, the 0.1 oracle arithmetic, the two ledger stores read back by the
test, ledger.py as its own `python3 -I` subprocess, the round-1 value rules of 0.3) and test_gate_phase_pin_input.py (the
pin bodies of 0.5, PULL and its digest, the round-3 pin setup verbs). New here, under the names claims 0.7 gives them:
`assert_ks` (the key set KS), `truthsnap` (TRUTHSNAP), the six-flag inspection line (INSPECT, with HASH0 for both
expect flags: token 2 comes before token 7, so the values are never compared), PASSROW, the round-4 setup verbs
(`chmod` and `symlink` as lists, `rm`, `passrow`) and the 0.7 "Permissions" rule (a chmod case skips as root and never
passes there, asserts the planted mode before the driver runs, and restores it in a `finally` block). The locked
helpers that revision 7 supersedes (`assert_k13` on a resume-only or inspection object, `inspection_flags`,
`PIN_REASONS`) stay untouched; this file builds beside them.

Evidence (claims 0.6): E1 (the exit code) and E3 (stdout parsed whole) from a separate `[sys.executable, "-I", SCRIPT,
...]` process launched from an empty directory; E2: the jsonl bytes and the sqlite `gate` table read back here, and
TRUTHSNAP of `.truth/` before and after. Every planted fault is first proven in this process (C-GATE-02 tautology
notes): an `unreadable` input is a regular file after following links and `open(..., "rb")` refuses it here, so a case
can decay neither into `input_missing` nor into a readable file. Expected rows and digests come from the bytes the test
wrote (hashlib, the 0.1 formula), fixed before the driver runs; the oracle row of `ledger.py gate` and the oracle
resume answer come from `ledger.py` run as its own subprocess on copies of G taken before the driver runs (R17).
Nothing here imports the driver or ledger.py.

Colour today (claims 0.7 "Colours"; the driver in this tree implements revision 2): RED where the case asserts the
revision-7 token 2 or the reading `unreadable` (a PermissionError traceback with exit 1 and 0 bytes on stdout; a usage
refusal of the six-flag inspection line; `input_missing` for an unreadable pin spec), GREEN where revision 2 already
behaves (token 1 before token 2, a read-only input or record, an empty input or record, a directory record, a dangling
link record, an outside link target whose file cannot be read, J-5 on the six older readings). Each case's `today`,
`red_reason` and `teeth` sit in the descriptor.

Overrides for the mutation sweep (claims §2, round 4): GATE_PHASE_SCRIPT, read by test_gate_phase.py, points every
driver run, PASSROW's included, at a copy of the driver (keep its name gate_phase.py, with ledger.py beside it).
"""
import hashlib
import json
import os
import re
import shutil
import stat
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import test_gate_phase as tg  # noqa: E402  shared helpers; this file never edits them
import test_gate_phase_pin_input as tp  # noqa: E402  the round-3 pin bodies and setup verbs; never edited here

# pytest fixtures shared with the locked module: one fresh Site per test, and the suite-wide guard that the plugin's
# own ledger never changes while these tests run
site = tg.site
plugin_ledger_untouched = tg.plugin_ledger_untouched

LANE = "unreadable"
DESCRIPTORS = {"C-GATE-02": os.path.join(tg.FIX, "C-GATE-02.unreadable.json"),
               "C-GATE-28": os.path.join(tg.FIX, "C-GATE-28.unreadable.json")}

# ---- claims 0.7 (revision 7) -------------------------------------------------------------------------------------
TOKENS_R7 = ("input_missing", "input_unreadable", "same_model", "report_unreadable", "ledger_unwritable",
             "ledger_stale", "inputs_changed", "internal_error")  # T8, in probe order
STAGE_I = "spec-inspection"
HASH0 = "0" * 64
EMPTYSHA = hashlib.sha256(b"").hexdigest()  # a zero-byte file reads fine: its inputs row holds this digest
STAMP_MODES = ("resume-only", "inspection")  # KS: `input_stamp` on every object of these two modes, never checker mode
# R-GATE-12 revision 7 (C-GATE-28 round 4): six reasons, and null for an added pin. Written from the claim, not from the
# round-3 PIN_REASONS (superseded, header table), which stays as it is.
PIN_REASONS_R7 = (None, "unpinned", "multiple", "malformed", "missing", "outside", "unreadable")
NULL_ON_A_REFUSAL = ("status", "row_id", "checker", "resume", "report_bytes")


# ---- the descriptors ------------------------------------------------------------------------------------------------
def descriptor(cid):
    with open(DESCRIPTORS[cid], encoding="utf-8") as f:
        return json.load(f)


def group(cid, *checks):
    """The round-4 cases of one claim whose `check` is one of `checks`. Fails at collection when a check the claim lists
    has no case (an emptied descriptor never turns into a skipped, vacuous test)."""
    found = [c for c in descriptor(cid)["round4_cases"] if c["check"] in checks]
    missing = sorted(set(checks) - {c["check"] for c in found})
    assert not missing, f"{cid}.{LANE}: no round-4 case for {missing}"
    return found


J5_CASES = group("C-GATE-28", "4b")
_J5_READINGS = {c["expect"]["pin"]["reason"] for c in J5_CASES}
assert _J5_READINGS == set(PIN_REASONS_R7), ("C-GATE-28 (4b) covers every pin reading", sorted(map(str, _J5_READINGS)))
for _cid in DESCRIPTORS:  # every lane fault (U, E) a case names as its teeth is described in its descriptor (`lane_faults`)
    _doc = descriptor(_cid)
    _named = {u for c in _doc["round4_cases"] for u in re.findall(r"\b[UE][0-9]+[a-z]?\b", c["teeth"])}
    assert _named <= set(_doc["lane_faults"]), (_cid, "undescribed lane faults", sorted(_named - set(_doc["lane_faults"])))


def expand(site, raw):
    """The shared placeholders ($PY, $PYBASE, $SENTINEL, $REPO, $OUTSIDE, ...), $PULLSHA and $FOLDER, $HASH0, and
    $EMPTYSHA (the sha256 of zero bytes, from hashlib)."""
    value = tp.pin_expand(site, raw)

    def sub(v):
        if isinstance(v, str):
            return v.replace("$HASH0", HASH0).replace("$EMPTYSHA", EMPTYSHA)
        if isinstance(v, list):
            return [sub(x) for x in v]
        if isinstance(v, dict):
            return {k: sub(x) for k, x in v.items()}
        return v

    return sub(value)


# ---- KS and the pin object (claims 0.3, 0.7) -------------------------------------------------------------------------
def ks(mode, pinned, with_error):
    """0.7 KS: K13, plus `pin` exactly under --pin-input, plus `error` exactly on exit 2, plus `input_stamp` exactly in
    resume-only and inspection mode."""
    keys = set(tg.K13)
    if pinned:
        keys.add("pin")
    if with_error:
        keys.add("error")
    if mode in STAMP_MODES:
        keys.add("input_stamp")
    return keys


def assert_pin_r7(p):
    assert isinstance(p, dict) and set(p) == tp.PIN_KEYS, p
    assert isinstance(p["spec"], str) and p["spec"], p
    assert p["path"] is None or isinstance(p["path"], str), p
    assert isinstance(p["added"], bool) and p["reason"] in PIN_REASONS_R7, p
    assert p["added"] is (p["reason"] is None), p


def assert_ks(obj, mode, pinned, with_error):
    """The 0.7 helper: `set(obj) == KS`, `mode` as selected, the exit rule of 0.3, then the round-1 value rules of the
    other twelve keys (the locked assert_k12, applied to the object minus `mode`, `pin` and `input_stamp`), the stamp's
    null rule, and the pin shape with the revision-7 reasons."""
    want = ks(mode, pinned, with_error)
    assert set(obj) == want, ("KS", "extra keys", sorted(set(obj) - want), "missing keys", sorted(want - set(obj)))
    assert obj["mode"] == mode, (obj["mode"], mode)
    want_exit = 2 if with_error else (1 if obj["status"] == "fail" else 0)
    assert obj["exit"] == want_exit, (obj["exit"], want_exit, obj)
    tg._K12_VALUE_RULES({k: v for k, v in obj.items() if k not in ("mode", "pin", "input_stamp")}, with_error)
    if "input_stamp" in obj:
        assert (obj["input_stamp"] is None) == (obj["input_hash"] is None), obj
        assert obj["input_stamp"] is None or tg.HEX64.match(obj["input_stamp"]), obj["input_stamp"]
    if pinned and obj["pin"] is not None:
        for p in (obj["pin"] if isinstance(obj["pin"], list) else [obj["pin"]]):
            assert_pin_r7(p)


# ---- what the test reads back (E2, TRUTHSNAP, TREE) ------------------------------------------------------------------
def truthsnap(repo):
    """0.7 TRUTHSNAP(G): whether `.truth/` exists, the sorted names in it, and for each name its bytes (a folder: its
    listing; a link: its text), st_mode, st_ino and st_mtime_ns. None = absent."""
    folder = os.path.join(repo, ".truth")
    if not os.path.lexists(folder):
        return None
    st = os.lstat(folder)
    if not stat.S_ISDIR(st.st_mode):
        return {"not_a_folder": (st.st_mode, st.st_ino, st.st_mtime_ns)}
    entries = {}
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        s = os.lstat(path)
        if stat.S_ISREG(s.st_mode):
            with open(path, "rb") as f:
                body = f.read()
        elif stat.S_ISDIR(s.st_mode):
            body = ("folder", tuple(sorted(os.listdir(path))))
        elif stat.S_ISLNK(s.st_mode):
            body = ("link", os.readlink(path))
        else:
            body = ("other",)
        entries[name] = (body, s.st_mode, s.st_ino, s.st_mtime_ns)
    return {"names": sorted(entries), "entries": entries}


def tree_r4(repo):
    """TREE(G) of claims 0.5 for a repo that may hold files this test made unreadable: every file under G except
    `.truth/` and the two sentinels, as (sha256 or None when it cannot be read, mode, size, mtime), a link by its text,
    plus the sorted directory list. The driver must change none of it, the planted modes included."""
    files, dirs = {}, []
    for d, subdirs, names in os.walk(repo):
        rel_d = os.path.relpath(d, repo)
        if rel_d == ".":
            subdirs[:] = [x for x in subdirs if x != ".truth"]
            names = [n for n in names if n not in tg.SENTINEL_TOP and n != ".truth"]
        subdirs.sort()
        for s in subdirs:
            dirs.append(os.path.normpath(os.path.join(rel_d, s)))
        for n in sorted(names):
            full = os.path.join(d, n)
            rel = os.path.normpath(os.path.join(rel_d, n))
            st = os.lstat(full)
            if stat.S_ISLNK(st.st_mode):
                files[rel] = ("link", os.readlink(full))
            elif stat.S_ISREG(st.st_mode):
                try:
                    digest = tg.sha256_path(full)
                except PermissionError:
                    digest = None
                files[rel] = (digest, stat.S_IMODE(st.st_mode), st.st_size, st.st_mtime_ns)
            else:
                files[rel] = ("other", st.st_mode)
    return files, sorted(dirs)


def snap(site):
    """TRUTHSNAP first (before any store is opened for reading), then the two stores (E2), TREE and the empty dirs."""
    repo = site.repo
    return {"truthsnap": truthsnap(repo), "jsonl": tg.jsonl_bytes(repo), "gates": len(tg.gate_records(repo)),
            "count": tg.sqlite_gate_count(repo), "truth": os.path.lexists(os.path.join(repo, ".truth")),
            "tree": tree_r4(repo), "lists": site.listings()}


def copy_readable(site):
    """A copy of G taken now, for a ledger.py oracle (R17: before the driver runs). A file this test made unreadable
    cannot be copied and is left out; no oracle set ever names one (J-5)."""
    site._n += 1
    copy = os.path.join(site.oracle_dir, f"r4-{LANE}-{site._n}")

    def unreadable(d, names):
        return [n for n in names if os.path.isfile(os.path.join(d, n)) and not os.path.islink(os.path.join(d, n))
                and not os.access(os.path.join(d, n), os.R_OK)]

    shutil.copytree(site.repo, copy, symlinks=True, ignore=unreadable)
    return copy


def minus_id_at(rec):
    return {k: v for k, v in rec.items() if k not in ("id", "at")}


# ---- setup (round-4 verbs, claims §5) ----------------------------------------------------------------------------------
def passrow(site):
    """0.7 PASSROW(G): one pass row on slug acme, stage spec, recorded by the driver itself."""
    proc, _ = site.run_driver(site.driver_cmd(tg.DEFAULT_FLAGS, checker=tg.OK))
    assert proc.returncode == 0, ("PASSROW did not land", proc.returncode, tg.stderr_text(proc)[-300:])
    obj = tg.parse_one_object(proc.stdout)
    assert obj["status"] == "pass" and obj["row_id"] == 1, obj
    assert len(tg.gate_records(site.repo)) == 1 and tg.sqlite_gate_count(site.repo) == 1


def plants_a_mode(case):
    return any(isinstance(s.get("chmod"), list) for s in case["setup"])


def apply_r4_setup(site, step, planted):
    if isinstance(step.get("chmod"), list):
        rel, mode = step["chmod"]
        path = site.path(rel)
        planted.append((path, stat.S_IMODE(os.stat(path).st_mode)))
        os.chmod(path, int(mode, 8))
        got = stat.S_IMODE(os.stat(path).st_mode)
        assert got == int(mode, 8), f"0.7 Permissions: the planted mode {mode} did not take hold on {rel}: {got:o}"
    elif isinstance(step.get("symlink"), list):
        name, target = step["symlink"]
        path = site.path(name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        os.symlink(target, path)
    elif "rm" in step:
        os.remove(site.path(step["rm"]))
    elif "passrow" in step:
        assert step["passrow"] is True, step
        passrow(site)
    else:
        tp.apply_pin_setup(site, step)  # pinspec, remove and every shared verb (mkdir, write_outside, ...)


def guard_fixture(site, case):
    """C-GATE-02 tautology notes (round 4): each planted fault holds in this process before the driver runs."""
    for rel in case.get("unreadable", []):
        path = site.path(rel)
        assert os.path.isfile(path), f"fixture broken: {rel} is no regular file (the case would decay into input_missing)"
        try:
            with open(path, "rb") as f:
                f.read(1)
        except PermissionError:
            pass
        else:
            raise AssertionError(f"fixture broken: {rel} opens for reading here (the case would test a readable file)")
    for rel in case.get("readable", []):
        path = site.path(rel)
        assert os.path.isfile(path), f"fixture broken: {rel} is no regular file"
        with open(path, "rb") as f:
            f.read()
    for rel in case.get("empty", []):
        path = site.path(rel)
        assert os.path.isfile(path) and os.path.getsize(path) == 0, f"fixture broken: {rel} is no zero-byte regular file"
        with open(path, "rb") as f:
            assert f.read() == b"", rel
    for rel in case.get("absent", []):
        assert not os.path.lexists(site.path(rel)), f"fixture broken: {rel} exists"
    for rel in case.get("links", []):
        assert os.path.islink(site.path(rel)), f"fixture broken: {rel} is no symlink"
    for rel in case.get("dirs", []):
        path = site.path(rel)
        assert os.path.isdir(path) and not os.path.islink(path), f"fixture broken: {rel} is no directory"


def check_case_shape(case):
    """The descriptor case itself, before anything runs: its mode agrees with its flags (N-9 / J-2: only an inspection
    runs on a stage that ends in `-inspection`), its key_set is the KS of 0.7, and it carries its colour."""
    mode, flags, exp = case["mode"], case["flags"], case["expect"]
    assert case.get("why") and case.get("teeth") and case.get("today") in ("RED", "GREEN"), case["name"]
    assert case["today"] == "GREEN" or case.get("red_reason"), case["name"]
    stage = tg.case_stage(flags)
    if mode == "inspection":
        insp = case["inspection"]
        assert insp and case["checker"] is None and stage == STAGE_I, case["name"]
        if insp.get("report_absent"):
            assert insp["report_text"] is None, insp  # the report file names nothing: a token-4 fault, planted
        else:
            assert insp["report_text"].split("\n", 1)[0] == f"verdict: {insp['status']}", insp  # 0.7 REPORT(st, body)
    elif mode == "resume-only":
        assert flags[-1] == "--resume-only" and case["checker"] is None and case["inspection"] is None, case["name"]
    else:
        assert mode == "checker" and case["checker"] and case["inspection"] is None, case["name"]
        assert "--resume-only" not in flags, case["name"]
    assert mode == "inspection" or not stage.endswith("-inspection"), case["name"]
    assert set(exp["key_set"]) == ks(mode, "--pin-input" in flags, exp["exit"] == 2), (case["name"], exp["key_set"])


def r4_cmd(site, case):
    """The driver command line of one case: checker mode (`-- argv`), resume-only (the flag in `flags`) or the six-flag
    inspection line of 0.7 INSPECT, its report file REPORT(st, body) written outside G."""
    flags = list(case["flags"])
    if case["mode"] != "inspection":
        return site.driver_cmd(flags, checker=case["checker"])
    insp = case["inspection"]
    site._n += 1
    report = os.path.join(site.insp, f"r4-{LANE}-report{site._n}.txt")
    if insp.get("report_absent"):
        assert not os.path.lexists(report), report
    else:
        tg.write_file(report, insp["report_text"])
    flags += ["--inspection", "--model", insp["model"], "--independent-of", insp["independent_of"],
              "--status", insp["status"], "--report-file", report,
              "--expect-input-hash", insp["expect_input_hash"], "--expect-input-stamp", insp["expect_input_stamp"]]
    return site.driver_cmd(flags)


# ---- the oracle, fixed before the driver runs (R17) -----------------------------------------------------------------
def fix_oracle(site, case):
    exp = case["expect"]
    stage = tg.case_stage(case["flags"])
    out = {}
    names = exp.get("inputs_oracle")
    if names is not None:
        digest, rows = tg.oracle_inputs(site.repo, names)
        assert digest is not None, f"oracle broken: an expected input is no regular file: {names}"
        assert [r["path"] for r in rows] == sorted(set(names)), (names, rows)
        for path, sha in exp.get("pull_rows", {}).items():
            # the bytes on disk are the bytes the test wrote: PULL's digest comes from its text constant (0.5)
            assert {"path": path, "sha256": sha} in rows, ("oracle broken", path, sha, rows)
        out.update(digest=digest, rows=rows)
    if exp.get("resume_oracle"):
        out["resume"] = tg.resume_on(copy_readable(site), "acme", stage, names, site.repo)
        assert out["resume"] is not None and out["resume"]["skip"] is False, ("oracle broken", out["resume"])
    if "row_equals_ledger_gate" in exp:
        want = exp["row_equals_ledger_gate"]
        copy = copy_readable(site)
        tg.ledger_gate_row(copy, stage, want["status"], want["checker"], names, want["report"])
        out["gate_copy"] = copy
    return out


# ---- the two outcomes ------------------------------------------------------------------------------------------------
def answer_of(proc):
    """`no_traceback` first, then E3: one JSON object on stdout (a crash with the right exit code still reads red)."""
    err = tg.stderr_text(proc)
    assert "Traceback" not in err, ("no_traceback: the driver crashed instead of answering", f"exit {proc.returncode}",
                                    f"stdout {len(proc.stdout)} bytes", err.strip().splitlines()[-1:])
    assert proc.stdout.strip(), (f"no JSON object on stdout: exit {proc.returncode}", err.strip().splitlines()[-1:])
    return tg.parse_one_object(proc.stdout)


def check_error_object(site, case, proc, before, after):
    """0.2 error object, 0.7 T8 (tokens 1 and 2 stop before hashing) and C-GATE-02 round 4: the token, `inputs: []`,
    `input_hash: null`, the nulls of a refusal, KS, no checker, no row, `.truth/` exactly as it was, the repo untouched."""
    exp = case["expect"]
    mode, pinned = case["mode"], "--pin-input" in case["flags"]
    obj = answer_of(proc)
    assert set(obj) == set(exp["key_set"]), ("key_set", sorted(set(obj) ^ set(exp["key_set"])), obj)
    assert_ks(obj, mode, pinned, with_error=True)
    assert proc.returncode == obj["exit"] == exp["exit"] == 2, (proc.returncode, obj["exit"], obj.get("error"))
    assert obj["error"].split(":", 1)[0] in TOKENS_R7, obj["error"]
    if "error_equals" in exp:
        assert obj["error"] == exp["error_equals"], (obj["error"], exp["error_equals"])
    else:
        prefix = exp["error_prefix"]
        assert obj["error"].startswith(prefix), ("error_prefix", obj["error"], prefix)
        assert obj["error"][len(prefix):].strip(), ("Q32: the detail after the token is empty", obj["error"])
    assert obj["inputs"] == [] and obj["input_hash"] is None, ("T8: tokens 1 and 2 stop before the inputs hash", obj)
    for key in NULL_ON_A_REFUSAL:
        assert obj[key] is None, (key, obj[key])
    assert obj["ok"] is False and obj["skipped"] is False, obj
    assert (obj["slug"], obj["stage"], obj["mode"]) == ("acme", tg.case_stage(case["flags"]), mode), obj
    if pinned:
        assert obj["pin"] is None, ("Q14 / T8: the stop came before any pin was read", obj["pin"])
    if mode in STAMP_MODES:
        assert obj["input_stamp"] is None, obj["input_stamp"]
    assert not os.path.exists(site.sentinel), "a checker started on a refusal"
    assert after["truthsnap"] == before["truthsnap"], ("TRUTHSNAP: .truth/ changed on a refusal",
                                                      before["truthsnap"], after["truthsnap"])
    assert (after["jsonl"], after["gates"], after["count"]) == (before["jsonl"], before["gates"], before["count"]), \
        "a row landed on a refusal"
    assert exp["rows_added"] == 0 and exp["sentinel"] is False, exp
    assert after["tree"] == before["tree"], ("the repo changed", before["tree"], after["tree"])
    assert after["lists"] == before["lists"], (before["lists"], after["lists"])
    return obj


def j5(obj, rec, exp):
    """J-5 (C-GATE-28 (4b)): the pull record sits in `inputs`, and in the stored row, exactly when `pin.added` reads true;
    tested on `pin.path` as the claim writes it and on the record's own repo-relative name (`expect.record`)."""
    pins = obj["pin"] if isinstance(obj["pin"], list) else [obj["pin"]]
    paths = [r["path"] for r in obj["inputs"]]
    stored = [r["path"] for r in json.loads(rec["inputs"])]
    for p in pins:
        assert (p["path"] in paths) == p["added"], ("J-5 on the object", p, paths)
        assert (p["path"] in stored) == p["added"], ("J-5 on the stored row", p, stored)
    record = exp.get("record")
    if record is not None:
        assert len(pins) == 1, pins
        assert (record in paths) == pins[0]["added"], ("J-5: the record's own name", record, pins[0], paths)
        assert (record in stored) == pins[0]["added"], ("J-5: the record's own name in the row", record, stored)


def check_row_object(site, case, proc, wall, before, after, oracle):
    """One row through the driver: KS, one row in both stores (E2), `inputs`, `input_hash` and the row's text equal to
    the oracle over the bytes, the checker ran and decided, `pin` whole and J-5 under --pin-input, `resume` and the row
    equal to ledger.py's answers on copies of G taken before the run."""
    exp = case["expect"]
    mode, pinned = case["mode"], "--pin-input" in case["flags"]
    obj = answer_of(proc)
    assert set(obj) == set(exp["key_set"]), ("key_set", sorted(set(obj) ^ set(exp["key_set"])), obj)
    assert_ks(obj, mode, pinned, with_error=False)
    tail = list(case["checker"])
    out = tg.Outcome(proc, wall, obj, tail, before, after)
    rec = tg.expect_row(site, out, exp["status"], exp["exit"], row_id=1)  # ROW(1) on a fresh G; both stores agree
    assert exp["rows_added"] == 1, exp
    assert isinstance(obj["checker"], dict), obj["checker"]
    assert obj["checker"]["argv"] == tail and obj["checker"]["exit"] == exp["checker_exit"], obj["checker"]
    assert os.path.exists(site.sentinel) is exp["sentinel"], ("sentinel", exp["sentinel"])
    if pinned:  # the claim's own predicates first, so a fault reads red on the sentence it breaks
        assert obj["pin"] == exp["pin"], ("pin", obj["pin"], "expected", exp["pin"])
        j5(obj, rec, exp)
    assert obj["inputs"] == oracle["rows"], ("inputs", obj["inputs"], "oracle", oracle["rows"])
    assert obj["input_hash"] == oracle["digest"], ("input_hash", obj["input_hash"], "oracle", oracle["digest"])
    assert rec["inputs"] == json.dumps(oracle["rows"]) and rec["input_hash"] == oracle["digest"], rec
    for path, sha in exp.get("pull_rows", {}).items():
        assert {"path": path, "sha256": sha} in obj["inputs"], (path, sha, obj["inputs"])
    if "resume" in oracle:
        assert obj["resume"] == oracle["resume"], ("resume", obj["resume"], "ledger.py resume", oracle["resume"])
    if "gate_copy" in oracle:
        rec_o = tg.gate_records(oracle["gate_copy"])[-1][1]
        assert minus_id_at(rec) == minus_id_at(rec_o), ("driver row", rec, "ledger.py gate row", rec_o)
        row_d, row_o = tg.sqlite_gate_rows(site.repo)[-1], tg.sqlite_gate_rows(oracle["gate_copy"])[-1]
        assert minus_id_at(row_d) == minus_id_at(row_o), (row_d, row_o)
    assert after["tree"] == before["tree"], ("the repo changed", before["tree"], after["tree"])
    assert after["lists"] == before["lists"], (before["lists"], after["lists"])
    return obj


def run_r4_case(site, raw):
    """Setup, the guards and the oracle (all before the driver runs), one driver run, then every value the case names.
    A planted mode is restored whatever happens."""
    case = expand(site, raw)
    if os.geteuid() == 0 and plants_a_mode(case):
        pytest.skip("claims 0.7 Permissions: running as root, a chmod fault does not hold (skipped, never passed)")
    check_case_shape(case)
    planted = []
    try:
        for step in case["setup"]:
            apply_r4_setup(site, step, planted)
        guard_fixture(site, case)
        oracle = fix_oracle(site, case)
        cmd = r4_cmd(site, case)
        before = snap(site)
        proc, wall = site.run_driver(cmd)
        after = snap(site)
        if case["expect"]["exit"] == 2:
            return check_error_object(site, case, proc, before, after)
        return check_row_object(site, case, proc, wall, before, after, oracle)
    finally:
        for path, mode in reversed(planted):
            os.chmod(path, mode)


# ---- C-GATE-02 round 4 -------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case", group("C-GATE-02", "4a", "4b", "4c", "4e", "4f", "4j", "4k"), ids=tg.case_ids)
def test_C_GATE_02_r4_unreadable_input_is_token_2_in_every_mode(site, case):
    """@claim C-GATE-02 — round 4 (4a), (4b), (4c), (4e), (4f), (4j), (4k) (R-GATE-05 token 2, D12): an input that resolves
    to an existing regular file whose bytes cannot be read (mode 000, mode 0200, mode 0004 (read for others only), or a
    symlink to such a file), wherever it sits among the inputs (the first or the last in argv or in sorted order, or the
    middle of three), ends, in checker, resume-only and six-flag inspection mode alike, as one JSON object whose `error`
    starts `input_unreadable: ` with a non-empty detail, exit 2, `inputs: []`, `input_hash: null`, `status`, `row_id`,
    `checker`, `resume` and `report_bytes` null, `ok: false`, key set KS (`input_stamp: null` in resume-only and
    inspection mode); no `Traceback` on stderr; no checker (SENTINEL absent); no row; TRUTHSNAP equal (no `.truth/`
    appears); the planted mode and every other byte of the repo unchanged. Today RED: a PermissionError traceback, exit 1,
    empty stdout (4a, 4b, 4e, 4f, 4j, 4k); a usage refusal of the six-flag line (4c). Teeth: M78, lane faults U12, U13,
    U15, U15b, U15c, U15e, U15f, U16a, U23a to U23d, U28, U29 and E1 to E12."""
    run_r4_case(site, case)


@pytest.mark.parametrize("case", group("C-GATE-02", "4d"), ids=tg.case_ids)
def test_C_GATE_02_r4_missing_input_beats_unreadable_in_either_flag_order(site, case):
    """@claim C-GATE-02 — round 4 (4d) (R-GATE-05: token 1 before token 2): one input missing and one unreadable, in both
    flag orders, end as `input_missing: docs/missing.md` (the normalized name, R-GATE-10), `inputs: []`, exit 2, no
    checker, no row. The unreadable input sorts first, so one per-input probe in sorted order reads red. Today GREEN
    (pin): the revision-2 driver tests every input's existence before it hashes any; teeth: lane fault U1."""
    run_r4_case(site, case)


@pytest.mark.parametrize("case", group("C-GATE-02", "4g"), ids=tg.case_ids)
def test_C_GATE_02_r4_read_only_input_still_records_a_pass_row(site, case):
    """@claim C-GATE-02 — round 4 (4g), known-good: an input at mode 0400 is readable, so the run records one pass row;
    `inputs` and `input_hash` equal the oracle over the bytes, the row's `inputs` text is `json.dumps(rows)` and it
    equals the `ledger.py gate` row for the same set. It keeps a driver that refuses every odd mode from passing.
    Today GREEN (pin); teeth: lane fault U2 (readability tested as read-and-write access)."""
    run_r4_case(site, case)


@pytest.mark.parametrize("case", group("C-GATE-02", "4h"), ids=tg.case_ids)
def test_C_GATE_02_r4_token_2_before_model_report_and_ledger_probes(site, case):
    """@claim C-GATE-02 — round 4 (4h) (R-GATE-05 token order): an unreadable input beside `.truth/ledger.jsonl` planted
    as a directory (checker, resume-only and inspection mode) answers `input_unreadable`, never `ledger_unwritable`;
    beside equal model names in inspection mode, never `same_model`; beside a `--report-file` that names no file, never
    `report_unreadable` (the predicate's "before the report read"); beside a PASSROW whose `ledger.db` was deleted, never
    `ledger_stale`; and `.truth/` stays exactly as it was (TRUTHSNAP). Today RED (a traceback; a usage refusal of the
    six-flag line); teeth beyond today: lane faults U6 (ledger probe first), U7 (same-model test first) and U11 (report
    read first)."""
    run_r4_case(site, case)


@pytest.mark.parametrize("case", group("C-GATE-02", "4i"), ids=tg.case_ids)
def test_C_GATE_02_r4_unreadable_pin_spec_is_an_unreadable_input(site, case):
    """@claim C-GATE-02 — round 4 (4i) (R-GATE-12 with R-GATE-05): a `--pin-input` spec that cannot be read, given also as
    `--input` or alone, is an unreadable input: `input_unreadable`, `pin: null` (the stop comes before any pin is
    read), K13 + error + pin, no checker, no row. C-GATE-28's round-4 predicate states the same rule and points here.
    Today RED: the revision-2 driver answers `input_missing` and names the spec."""
    run_r4_case(site, case)


@pytest.mark.parametrize("case", group("C-GATE-02", "4l"), ids=tg.case_ids)
def test_C_GATE_02_r4_unreadable_pinned_record_given_as_input_is_token_2(site, case):
    """@claim C-GATE-02 — round 4 (4l) (R-GATE-05 token 2 with R-GATE-12): a pull record that cannot be read, named by the
    spec's pin and also given as `--input`, is an unreadable input, not a mere reading: `input_unreadable`, exit 2,
    `inputs: []`, `input_hash: null`, `pin: null` (the stop comes before any pin is read), K13 + error + pin, no checker,
    no row, `.truth/` as it was. C-GATE-28's reading `unreadable` belongs to a record nobody gave as an input. Today RED:
    a PermissionError traceback, exit 1, empty stdout; teeth: lane fault U21 (the reading shadows the input: the run goes
    on and the file hashes as empty bytes)."""
    run_r4_case(site, case)


@pytest.mark.parametrize("case", group("C-GATE-02", "4m"), ids=tg.case_ids)
def test_C_GATE_02_r4_empty_readable_input_is_not_unreadable(site, case):
    """@claim C-GATE-02 — round 4 (4m), known-good: a regular file of zero bytes can be read, so it is no unreadable input:
    one pass row; the `inputs` row of the empty file holds the sha256 of empty bytes (hashlib) and `input_hash` and the
    stored row equal the oracle over the bytes and the `ledger.py gate` row for the same set. It keeps a probe that takes
    an empty read for a failed read from passing. Today GREEN (pin): the revision-2 driver hashes an empty file like any
    other; teeth: lane fault U30."""
    run_r4_case(site, case)


# ---- C-GATE-28 round 4 -------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case", group("C-GATE-28", "4a"), ids=tg.case_ids)
def test_C_GATE_28_r4_unreadable_record_is_a_reading_the_checker_decides(site, case):
    """@claim C-GATE-28 — round 4 (4a) (R-GATE-12, J-5): `PIN_OK` with the pinned pull record at mode 000, checker
    `$PY -c pass`, `--force`: one pass row; `pin` == {"spec": "docs/specs/a.md", "path": "docs/specs/pulls/a.json",
    "added": false, "reason": "unreadable"}, compared whole; `inputs` hold the spec alone (oracle over the bytes); the
    row equals the `ledger.py gate` row for that set; no traceback. The same record under checker BAD1 lands one `fail`
    row, exit 1, with the same reading: the checker decides, the reading neither fails nor rescues the gate. Today RED:
    a PermissionError traceback, exit 1, empty stdout. Teeth after the build: M79, lane faults U8 (the reading called
    `missing`), U24a (the reading fails the gate), U24b (the reading rescues it) and U25 (the record treated as an input)."""
    run_r4_case(site, case)


@pytest.mark.parametrize("case", J5_CASES, ids=tg.case_ids)
def test_C_GATE_28_r4_j5_record_in_inputs_exactly_when_added(site, case):
    """@claim C-GATE-28 — round 4 (4b), J-5 over every pin reading (`PIN_OK`, unpinned, multiple, malformed, missing,
    outside by name and by target, unreadable): `(pin.path in [row["path"] for row in inputs]) == pin.added`, the
    stored row's `inputs` agree, and the same holds for the record's own repo-relative name; `pin` whole, `inputs` and
    the row equal to the oracle, the checker ran (SENTINEL) and passed. The literal test alone cannot see a record that
    joins under `unpinned`, `multiple` or `malformed` (`pin.path` is null there) or under `outside` (`pin.path` holds the
    text as written): the record-name test and the inputs oracle carry those readings. Today GREEN on the older
    readings (pins) and RED on `unreadable`; teeth: M79, lane faults U4, U5, U8, U14a to U14e, U20."""
    run_r4_case(site, case)


@pytest.mark.parametrize("case", group("C-GATE-28", "4c"), ids=tg.case_ids)
def test_C_GATE_28_r4_read_only_record_is_added(site, case):
    """@claim C-GATE-28 — round 4 (4c), known-good: the same record at mode 0400 is read and added (`added: true`, its
    row's sha256 == PULLSHA from the bytes), J-5 holds. Today GREEN (pin); teeth: lane faults U2, U4."""
    run_r4_case(site, case)


@pytest.mark.parametrize("case", group("C-GATE-28", "4d"), ids=tg.case_ids)
def test_C_GATE_28_r4_directory_record_keeps_reason_missing(site, case):
    """@claim C-GATE-28 — round 4 (4d): a pin naming a directory keeps reason `missing` (no regular file after following
    links), never `unreadable`; nothing joins, the checker runs and passes. Today GREEN (measured, pin); teeth: lane
    faults U3 (the record tested for existence only, so the directory reaches the read and reads unreadable) and U20 (no
    test before the read)."""
    run_r4_case(site, case)


@pytest.mark.parametrize("case", group("C-GATE-28", "4e"), ids=tg.case_ids)
def test_C_GATE_28_r4_outside_link_target_beats_unreadable(site, case):
    """@claim C-GATE-28 — round 4 (4e) (R-GATE-12, the first matching row decides): a record whose link target leaves the
    repo reads `outside` even when the file behind the link cannot be read: `pin` == {spec, path: the text as written,
    added: false, reason: outside}; nothing joins, the checker runs and passes, and the bytes behind the link are never
    tried. Today GREEN (pin): the revision-2 driver never reads the bytes of an outside record; teeth: lane fault U17 (the
    bytes tried before the outside test)."""
    run_r4_case(site, case)


@pytest.mark.parametrize("case", group("C-GATE-28", "4f", "4g"), ids=tg.case_ids)
def test_C_GATE_28_r4_unreadable_record_by_link_or_by_mode_is_a_reading(site, case):
    """@claim C-GATE-28 — round 4 (4f), (4g) (R-GATE-12): the reading `unreadable` holds for a record that is a symlink
    inside the repo to a file with no read permission (a regular file after following links, whose bytes cannot be read)
    and for a record at mode 0004 (the owner cannot read it, though a read bit stands in the mode): `pin` == {spec, path:
    the record's repo-relative name, added: false, reason: unreadable}, nothing joins, the checker runs and passes, the
    row equals the `ledger.py gate` row. Today RED: a PermissionError traceback, exit 1, empty stdout; teeth: lane faults
    U18 (the link judged on itself, so it reads `added`) and U16b (readability read off the mode bits)."""
    run_r4_case(site, case)


@pytest.mark.parametrize("case", group("C-GATE-28", "4h"), ids=tg.case_ids)
def test_C_GATE_28_r4_dangling_link_record_keeps_reason_missing(site, case):
    """@claim C-GATE-28 — round 4 (4h) (R-GATE-12): a pin that names a dangling symlink (the link exists, its target does
    not) names no regular file after following links: reason `missing` with the link's repo-relative name, never
    `unreadable`; nothing joins, the checker runs and passes. Today GREEN (pin); teeth: lane faults U19 (the name tested
    with `lexists`, so the dangling link reaches the read and reads unreadable) and U20 (no test before the read)."""
    run_r4_case(site, case)


@pytest.mark.parametrize("case", group("C-GATE-28", "4i"), ids=tg.case_ids)
def test_C_GATE_28_r4_empty_record_is_read_and_added(site, case):
    """@claim C-GATE-28 — round 4 (4i), known-good: a pinned pull record of zero bytes can be read, so it is no `unreadable`
    record: `pin` == {spec, path: the record, added: true, reason: null}, the record joins `inputs` with the sha256 of empty
    bytes (hashlib), J-5 holds, the row equals the `ledger.py gate` row. Today GREEN (pin); teeth: lane fault U31 (an
    empty read taken for a failed read)."""
    run_r4_case(site, case)
