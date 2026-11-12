"""Round-4 tests for gate_phase.py, lane `stores`: C-GATE-29, C-GATE-15, C-GATE-21, C-GATE-08.

Claims: docs/specs/gate-phase-claims.md, round 4 (spec revision 7). R-GATE-13, with R-GATE-05 token 6, R-GATE-02,
R-GATE-06 and R-GATE-08: the record `.truth/ledger.jsonl` and the index `.truth/ledger.db` must be in step, or every
mode refuses with `ledger_stale`, starts no checker, writes no row and leaves `.truth/` exactly as it was (C-GATE-29).
What moves with it: a gate line the record holds and the index lacks refuses instead of being ignored, and the
driver's text may open both stores to read them yet writes neither (C-GATE-15 round 4); no row lands behind a broken
line, and the new refusals leave the record untouched (C-GATE-21 round 4); rule (d) of the sandbox walk (no
`ledger.jsonl` / `ledger.db` literal) retired while rules (a) to (c) and (e) stand (C-GATE-08 round 4).

Known-bad fixtures (claims section 5, round 4): fixtures/known-bad/C-GATE-29.json (`round4_cases`) for the new claim;
one lane file per changed claim: C-GATE-15.stores.json (`round4_cases`, `static_mutants_r4`), C-GATE-21.stores.json
(`round4_cases`, `sequence_4b`, `refusal_cases`) and C-GATE-08.stores.json (`round4_cases`). Every case carries `today`
and, when RED, the `red_reason` measured against the driver of the claims commit (revision 2).

Evidence floor (claims 0.6 and 0.7): every driver run is its own `[sys.executable, "-I", SCRIPT, ...]` subprocess on a
fresh repo under tmp_path (E1 the exit code, E3 stdout parsed whole), and every store claim reads both stores back
itself (E2: the record's bytes, the index through the test's own read-only sqlite3 connection, and TRUTHSNAP of
`.truth/`: names, bytes, mode, inode and mtime). Oracles (R17): input rows and hashes from the bytes the test wrote,
STAMP from os.lstat/os.stat in this process, resume answers from `ledger.py` run as its own `python3 -I` subprocess on a
copy of the repo taken right before the run, "in step" for the known-good cases from `ledger.py rebuild`. Planted index
differences go in through the test's own sqlite3 call, never through ledger.py. The shared helpers, the `site` fixture
and the plugin-ledger guard come from test_gate_phase.py beside this file (one copy of each); the round-4 helpers
(assert_ks, STAMP, TRUTHSNAP, PASSROW, PROBE, INSPECT, REPORT, SCRIPTS_COPY) are new names here. Nothing here imports
the driver or ledger.py in-process. No locked test, helper or fixture case changes: the superseded ones (claims round-4
table) stay and read red after the build until the test author's retire commit.

Colours today (the driver at the claims commit still implements revision 2): every case whose behaviour revision 7
changed reads RED, and its fixture `red_reason` names the assertion and the value seen; every GREEN case says why it
already holds and which planted fault turns it red. Mutation proof: point GATE_PHASE_SCRIPT at a planted-fault copy of
the driver (its folder holding `ledger.py` beside it), exactly as for the locked suite. Measured by the tests author on
scratch copies only (none committed): a stand-in of a revision-7 driver read the whole lane green, and each lane
mutant on it turned the cases the claims name red (M62 p_checker_force and the forced C-GATE-21 runs; M63 p_resume_only,
p_inspection; M64 (a), (c), (i) and every other stale case; M65 (i), (i2), (j); M65b both (n) cases; M66 (i2), (j);
M67 m_blank_line_counts; M72 (a), (p); M73 (d2), (e), (f), (g), (l)); on copies of the revision-2 driver, a refusal
whenever `.truth/` exists or whenever the index is absent turned every GREEN known-good case red, a refusal of a blank
record line turned (m) red, and `shell=True`, a plain `sqlite3.connect`, an append to the record or a second call site
turned the real-file walk cases red. A stand-in built its SELECTs with an f-string first and read red on the
store walk: the standing rule admits constant reads only, so a build reads each table with its own literal SELECT.
Review round (2026-11-12): a stand-in that reads a JSON `true` as the integer 1 reads red on e15 alone (fault
`bool_id`); one that skips the `at` comparison for a missing or null `at` only reads red on the two new `at` cases
(`at_none_only`). On the static walk (plain edits of a scratch copy of this file, none committed): accepting a line
when ANY opener on it reads read-only, or when ANY record open on it has an allowed mode, reads red on kb13 and kb14;
dropping the VACUUM INTO / ATTACH rule reads red on kb15 and kb16, and a rule that bans the bare words reads red on kg3.
"""
import ast
import hashlib
import json
import os
import pathlib
import re
import shutil
import sqlite3
import stat
import sys

import pytest

from test_gate_phase import (  # the locked module stays the single copy of every shared helper
    BAD1, DEFAULT_FLAGS, DEFAULT_INPUTS, K13, OK, SAMPLE_DRIVER, SCRIPT, assert_named_problem, assert_stores_agree,
    case_ids, cases, db_path, dotted, fixture, gate_records, is_sqlite_opener, jsonl_bytes, jsonl_path, kw, is_const,
    ledger_cli, ledger_gate_row, ledger_json, mutate_text, open_mode_node, oracle_inputs, parse_one_object, read_text,
    resume_on, sqlite_gate_rows, stderr_text, take_copy, walk_driver, walk_driver_extended, write_file,
    plugin_ledger_untouched, site,  # noqa: F401  pytest fixtures: the plugin-ledger guard, one Site per test
)

LANE = "stores"
STAGE_I = "spec-inspection"  # claims 0.7: the round-4 inspection stage
MODES = ("checker", "inspection", "resume-only")
STAMPED_MODES = ("resume-only", "inspection")
ROW_KINDS = ("artifact", "gate", "link", "item", "signoff")
PAST_NS = 978307200 * 10 ** 9  # a fixed past mtime set on every .truth file before a run that must not write
NULL_ON_REFUSAL = ("status", "row_id", "checker", "resume", "report_bytes")


# ---- the lane's fixture files -----------------------------------------------------------------------------------
def lane_fixture(cid):
    return fixture(f"{cid}.{LANE}")


CASE_KEYS = frozenset({"name", "setup", "planted", "mode", "force", "expect", "today", "red_reason", "why",
                       "skip_if_root"})
EXPECT_KEYS = frozenset({"outcome", "error_prefix", "error_suffix", "detail_holds", "detail_lacks", "db_absent_after",
                         "no_duplicate_ids", "counts_equal", "row_id"})
PLANTED_KEYS = frozenset({"db_absent", "record_absent", "truth_absent", "db_bytes", "record_ends_with", "record_lines",
                          "record_holds", "record_gate_ids", "index_gate_ids", "record_ids_by_kind", "index_ids_by_kind",
                          "record_ops", "differs", "index_value"})


def validate_case(case):
    """A case may name only keys this module reads (a key nobody reads passes for nothing, claims section 5); a refusal
    case names the planted state it reads back before the run (the tautology note of the claim)."""
    assert set(case) <= CASE_KEYS, ("unknown case keys", sorted(set(case) - CASE_KEYS))
    assert case["name"] and case["why"], case
    assert case["today"] in ("RED", "GREEN") and (case["today"] == "GREEN" or case.get("red_reason")), case["name"]
    exp = case["expect"]
    assert set(exp) <= EXPECT_KEYS, ("unread expect keys", sorted(set(exp) - EXPECT_KEYS))
    assert exp["outcome"] in ("stale", "skip", "row"), exp
    assert set(case.get("planted", {})) <= PLANTED_KEYS, sorted(set(case.get("planted", {})) - PLANTED_KEYS)
    if exp["outcome"] == "stale":
        assert case.get("planted") and exp["error_prefix"].startswith("ledger_stale"), case["name"]
    assert case.get("mode", "checker") in MODES, case


# ---- round-4 helpers (claims 0.7) -------------------------------------------------------------------------------
def input_flags(inputs):
    out = []
    for p in inputs:
        out += ["--input", p]
    return out


def ks(mode, pinned=False, error=False):
    """KS of claims 0.7: K13, plus `pin` exactly under --pin-input, plus `error` exactly when the exit reads 2, plus
    `input_stamp` exactly in resume-only and inspection mode."""
    out = set(K13)
    if pinned:
        out.add("pin")
    if error:
        out.add("error")
    if mode in STAMPED_MODES:
        out.add("input_stamp")
    return out


def assert_ks(obj, mode, pinned=False):
    """`set(obj) == KS` (claims 0.7) and `mode` as the command line selected it."""
    assert mode in MODES, mode
    want = ks(mode, pinned, error=obj.get("exit") == 2)
    assert set(obj) == want, ("key set KS", "extra:", sorted(set(obj) - want), "missing:", sorted(want - set(obj)))
    assert obj["mode"] == mode, ("mode", obj["mode"], "want", mode)


def stamp(repo, names):
    """STAMP(R, names) of claims 0.7, computed in this process: per name, lstat's st_ctime_ns then stat's, each
    followed by a newline; the sha256 hex of that text."""
    text = ""
    for name in names:
        full = os.path.join(repo, name)
        text += f"{os.lstat(full).st_ctime_ns}\n{os.stat(full).st_ctime_ns}\n"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def truthsnap(repo):
    """TRUTHSNAP(G) of claims 0.7: whether `.truth/` exists, the sorted names in it, and per name its bytes, st_mode,
    st_ino and st_mtime_ns."""
    folder = os.path.join(repo, ".truth")
    if not os.path.lexists(folder):
        return {"exists": False}
    names = sorted(os.listdir(folder))
    entries = {}
    for name in names:
        full = os.path.join(folder, name)
        st = os.lstat(full)
        if stat.S_ISREG(st.st_mode):
            with open(full, "rb") as f:
                body = f.read()
        elif stat.S_ISLNK(st.st_mode):
            body = ("link", os.readlink(full))
        else:
            body = ("other",)
        entries[name] = {"bytes": body, "mode": st.st_mode, "ino": st.st_ino, "mtime_ns": st.st_mtime_ns}
    return {"exists": True, "names": names, "entries": entries}


def truthsnap_diff(before, after):
    if before.get("exists") != after.get("exists"):
        return {"exists": (before.get("exists"), after.get("exists")), "names_after": after.get("names")}
    out = {}
    if before.get("names") != after.get("names"):
        out["names"] = (before.get("names"), after.get("names"))
    for name in sorted(set(before.get("entries", {})) & set(after.get("entries", {}))):
        b, a = before["entries"][name], after["entries"][name]
        moved = [k for k in ("bytes", "mode", "ino", "mtime_ns") if b[k] != a[k]]
        if moved:
            out[name] = moved
    return out


def assert_truthsnap_equal(before, after):
    """`.truth/` left exactly as it was (claims 0.7): an absent folder stays absent, no name appears or goes, and no
    file changes its bytes, mode, inode or mtime (so a rewrite of equal bytes, or a rebuild, reads red)."""
    assert after == before, ("TRUTHSNAP changed", truthsnap_diff(before, after))


def pin_truth_mtimes(repo):
    """Set every regular file under `.truth/` to a fixed past mtime before a run that must not write, so a rewrite of
    equal bytes moves the time the test reads (C-GATE-21's check)."""
    folder = os.path.join(repo, ".truth")
    if os.path.isdir(folder):
        for name in os.listdir(folder):
            full = os.path.join(folder, name)
            if os.path.isfile(full) and not os.path.islink(full):
                os.utime(full, ns=(PAST_NS, PAST_NS))


def payload_bytes(payload):
    if isinstance(payload, dict):
        return bytes.fromhex(payload["hex"])
    return payload.encode("utf-8")


def index_rows(repo, table):
    """Every row of one index table, read through the test's own read-only sqlite3 connection, ordered by id; None
    when no database file, no readable database or no such table."""
    assert table in ROW_KINDS, table
    p = db_path(repo)
    if not os.path.isfile(p):
        return None
    try:
        con = sqlite3.connect(f"{pathlib.Path(p).as_uri()}?mode=ro", uri=True)
        try:
            con.row_factory = sqlite3.Row
            return [dict(r) for r in con.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()]
        finally:
            con.close()
    except sqlite3.Error:
        return None


def record_bytes(repo):
    return jsonl_bytes(repo)


def record_objects(repo):
    """The record's non-blank lines parsed as JSON, in file order (only for records whose every line parses)."""
    b = record_bytes(repo) or b""
    return [json.loads(ln) for ln in b.decode("utf-8").splitlines() if ln.strip()]


def record_value(repo, table, row_id, column):
    for rec in record_objects(repo):
        if rec.get("op") == table and rec.get("id") == row_id:
            return rec.get(column)
    raise AssertionError(f"the record holds no {table} line with id {row_id}")


def index_value(repo, table, row_id, column):
    rows = [r for r in (index_rows(repo, table) or []) if r["id"] == row_id]
    assert len(rows) == 1, (f"the index holds {len(rows)} {table} rows with id {row_id}", rows)
    return rows[0][column]


def ids_by_kind(objects, kinds):
    return {k: [o["id"] for o in objects if o.get("op") == k] for k in kinds}


def check_planted(site, planted):
    """The state the setup planted, read back from both stores by the test itself before the run (claims C-GATE-29,
    tautology note: a setup that failed cannot pass as `no refusal needed`)."""
    repo = site.repo
    rec_p, db_p = jsonl_path(repo), db_path(repo)
    if planted.get("truth_absent"):
        assert not os.path.lexists(os.path.join(repo, ".truth")), "planted: no .truth/"
    if planted.get("db_absent"):
        assert not os.path.lexists(db_p), "planted: no ledger.db"
    if planted.get("record_absent"):
        assert not os.path.lexists(rec_p), "planted: no ledger.jsonl"
    if "db_bytes" in planted:
        with open(db_p, "rb") as f:
            assert f.read() == planted["db_bytes"].encode("utf-8"), "planted: the index file's bytes"
    if "record_ends_with" in planted:
        assert (record_bytes(repo) or b"").endswith(payload_bytes(planted["record_ends_with"])), (
            "planted: the record's tail", (record_bytes(repo) or b"")[-80:])
    if "record_lines" in planted:
        assert (record_bytes(repo) or b"").count(b"\n") == planted["record_lines"], (
            "planted: the record's newline count", record_bytes(repo))
    if "record_holds" in planted:
        # read back as bytes: `==` on the parsed line cannot tell `true` from `1`, and the verbs' own read-back
        # (json.loads(line) == rec) shares that blind spot
        body = record_bytes(repo) or b""
        for fragment in planted["record_holds"]:
            assert payload_bytes(fragment) in body, ("planted: the record holds no", fragment, body[-200:])
    if "record_gate_ids" in planted:
        assert [rec["id"] for _, rec in gate_records(repo)] == planted["record_gate_ids"], (
            "planted: gate ids in the record", [rec["id"] for _, rec in gate_records(repo)])
    if "index_gate_ids" in planted:
        assert [r["id"] for r in (index_rows(repo, "gate") or [])] == planted["index_gate_ids"], (
            "planted: gate ids in the index", index_rows(repo, "gate"))
    if "record_ops" in planted:
        assert [o.get("op") for o in record_objects(repo)] == planted["record_ops"], (
            "planted: the record's ops", [o.get("op") for o in record_objects(repo)])
    if "record_ids_by_kind" in planted:
        want = planted["record_ids_by_kind"]
        assert ids_by_kind(record_objects(repo), want) == want, ("planted: record ids", record_objects(repo))
    if "index_ids_by_kind" in planted:
        want = planted["index_ids_by_kind"]
        got = {k: [r["id"] for r in (index_rows(repo, k) or [])] for k in want}
        assert got == want, ("planted: index ids", got)
    if "differs" in planted:
        d = planted["differs"]
        ours, theirs = index_value(repo, d["table"], d["id"], d["column"]), record_value(repo, d["table"], d["id"],
                                                                                          d["column"])
        assert ours != theirs, ("planted: the index and the record differ in one column", d, ours, theirs)
    if "index_value" in planted:
        v = planted["index_value"]
        assert index_value(repo, v["table"], v["id"], v["column"]) == v["equals"], ("planted: index value", v)


def passrow(site):
    """PASSROW(G) of claims 0.7: one pass row on slug acme, stage spec, recorded by the driver itself."""
    before = len(gate_records(site.repo))
    p, _ = site.run_driver(site.driver_cmd(DEFAULT_FLAGS, checker=OK))
    obj = parse_one_object(p.stdout)
    assert p.returncode == 0 and obj.get("status") == "pass" and obj.get("row_id") == before + 1, (
        "PASSROW did not land", p.returncode, obj, stderr_text(p)[-300:])
    assert len(gate_records(site.repo)) == before + 1 == len(sqlite_gate_rows(site.repo) or []), "PASSROW: stores"
    return obj


def probe(site, stage=STAGE_I, inputs=DEFAULT_INPUTS, script=None):
    """PROBE(G, inputs) of claims 0.7: one --resume-only run on STAGE_I; returns (h, s) = (input_hash, input_stamp)."""
    flags = ["--stage", stage] + input_flags(inputs) + ["--resume-only"]
    p, _ = site.run_driver(site.driver_cmd(flags, script=script), script=script)
    obj = parse_one_object(p.stdout)
    assert p.returncode == 0 and "error" not in obj, ("PROBE refused", p.returncode, obj)
    assert "input_stamp" in obj, ("PROBE: the resume-only object holds no input_stamp (revision 7, R-GATE-05)",
                                  sorted(obj))
    assert obj["input_hash"] and obj["input_stamp"], obj
    return obj["input_hash"], obj["input_stamp"]


def report_file(site, status, body, name="report-r4.txt"):
    """REPORT(st, body) of claims 0.7: a file whose first line reads `verdict: <st>`, outside the repo."""
    path = os.path.join(site.insp, name)
    write_file(path, f"verdict: {status}\n{body}")
    return path


def inspect_flags(report, h, s, model="opus", independent_of="fable", status="pass", inputs=DEFAULT_INPUTS):
    """INSPECT(M, A, st, F, h, s) of claims 0.7: the common flags on STAGE_I and the six inspection flags."""
    return (["--stage", STAGE_I] + input_flags(inputs)
            + ["--inspection", "--model", model, "--independent-of", independent_of, "--status", status,
               "--report-file", report, "--expect-input-hash", h, "--expect-input-stamp", s])


def _sibling_imports(path, folder):
    with open(path, encoding="utf-8") as f:
        tree_ = ast.parse(f.read())
    names = set()
    for node in ast.walk(tree_):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
            names.add(node.module.split(".")[0])
    return {f"{n}.py" for n in names if os.path.isfile(os.path.join(folder, f"{n}.py"))}


def scripts_copy(base, statement=None):
    """SCRIPTS_COPY of claims 0.7: a temp folder holding copies of the driver under test, ledger.py and every sibling
    module the two import, run as `python3 -I <copy>/gate_phase.py`. With `statement`, RAISING_LEDGER's shape: the
    statement becomes the first statement of `Ledger.gate`, after the test asserted the `def gate(` anchor line occurs
    exactly once. Returns the copy's driver path."""
    src = os.path.dirname(os.path.abspath(SCRIPT))
    dst = os.path.join(base, "scripts-copy")
    os.makedirs(dst)
    todo, done = ["gate_phase.py", "ledger.py"], set()
    while todo:
        name = todo.pop()
        if name in done:
            continue
        done.add(name)
        source = SCRIPT if name == "gate_phase.py" else os.path.join(src, name)
        shutil.copyfile(source, os.path.join(dst, name))
        todo += sorted(_sibling_imports(source, src) - done)
    if statement is not None:
        p = os.path.join(dst, "ledger.py")
        with open(p, encoding="utf-8") as f:
            lines = f.read().split("\n")
        hits = [i for i, ln in enumerate(lines) if ln.lstrip().startswith("def gate(")]
        assert len(hits) == 1, ("the `def gate(` anchor occurs", len(hits), "times in the ledger.py copy")
        indent = len(lines[hits[0]]) - len(lines[hits[0]].lstrip()) + 4
        lines.insert(hits[0] + 1, " " * indent + statement)
        with open(p, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    return os.path.join(dst, "gate_phase.py")


def apply_setup(site, step, state):
    """The setup verbs of claims section 5 (round 4) this lane reads, plus record_copy_line and record_edit_line (the
    fixtures' verbs_why). Each verb asserts its own effect before the next one runs."""
    repo = site.repo
    if step.get("passrow"):
        passrow(site)
    elif step.get("probe"):
        state["h"], state["s"] = probe(site)
    elif "rm" in step:
        p = site.path(step["rm"])
        os.remove(p)
        assert not os.path.lexists(p), p
    elif "mkdir" in step:
        os.makedirs(site.path(step["mkdir"]), exist_ok=True)
    elif "touch" in step:
        p = site.path(step["touch"])
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "ab").close()
        assert os.path.getsize(p) == 0, p
    elif "append_bytes" in step:
        rel, payload = step["append_bytes"]
        data = payload_bytes(payload)
        with open(site.path(rel), "ab") as f:
            f.write(data)
        with open(site.path(rel), "rb") as f:
            assert f.read().endswith(data), rel
    elif "truncate_last_newline" in step:
        p = site.path(step["truncate_last_newline"])
        with open(p, "rb") as f:
            data = f.read()
        assert data.endswith(b"\n"), "nothing to truncate: the file has no final newline"
        os.truncate(p, len(data) - 1)
    elif "db_exec" in step:
        con = sqlite3.connect(db_path(repo))
        try:
            n = con.execute(step["db_exec"]).rowcount
            con.commit()
        finally:
            con.close()
        assert n == 1, ("db_exec changed", n, "rows; the plant needs exactly one", step["db_exec"])
    elif "db_text" in step:
        with open(db_path(repo), "wb") as f:
            f.write(step["db_text"].encode("utf-8"))
    elif step.get("ledger_rebuild"):
        p = ledger_cli(repo, ["rebuild"])
        assert p.returncode == 0, ("ledger.py rebuild", p.returncode, stderr_text(p)[-300:])
    elif "ledger_cli" in step:
        p = ledger_cli(repo, step["ledger_cli"])
        assert p.returncode == 0, ("ledger.py", step["ledger_cli"], p.returncode, stderr_text(p)[-300:])
    elif "ledger_gate" in step:
        g = step["ledger_gate"]
        ledger_gate_row(repo, g["stage"], g["status"], g["checker"], g["inputs"], g["report"])
    elif "record_copy_line" in step:
        spec = step["record_copy_line"]
        rec = json.loads(record_bytes(repo).decode("utf-8").splitlines()[spec["line"] - 1])
        for k in spec.get("drop", []):
            del rec[k]
        rec.update(spec.get("set", {}))
        line = (json.dumps(rec, sort_keys=True) + "\n").encode("utf-8")
        with open(jsonl_path(repo), "ab") as f:
            f.write(line)
        assert record_bytes(repo).endswith(line) and json.loads(line) == rec, rec
    elif "record_edit_line" in step:
        spec = step["record_edit_line"]
        lines = record_bytes(repo).decode("utf-8").splitlines(keepends=True)
        rec = json.loads(lines[spec["line"] - 1])
        rec.update(spec["set"])
        lines[spec["line"] - 1] = json.dumps(rec, sort_keys=True) + "\n"
        with open(jsonl_path(repo), "wb") as f:
            f.write("".join(lines).encode("utf-8"))
        assert json.loads(record_bytes(repo).decode("utf-8").splitlines()[spec["line"] - 1]) == rec, rec
    else:
        raise AssertionError(f"unknown setup verb: {step}")


# ---- one run and its outcome checks -----------------------------------------------------------------------------
class Run:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def run_once(site, flags, checker=None, mode="checker", script=None, refusal=False):
    """One driver run with the snapshots every outcome needs: TRUTHSNAP (after pinning the .truth mtimes when the run
    must not write), TREE(G) and the empty folders (site.snapshot), and the parsed stdout object."""
    if refusal:
        pin_truth_mtimes(site.repo)
    snap = truthsnap(site.repo)
    before = site.snapshot()
    p, wall = site.run_driver(site.driver_cmd(flags, checker=checker, script=script), script=script)
    after = site.assert_untouched(before)
    obj = parse_one_object(p.stdout)
    return Run(proc=p, obj=obj, snap=snap, before=before, after=after, wall=wall, mode=mode,
               stage=flags[flags.index("--stage") + 1])


def summary(run):
    o = run.obj
    return {k: o.get(k) for k in ("exit", "error", "skipped", "status", "row_id")}


def assert_refusal(site, run, prefix, holds=(), lacks=(), suffix=None):
    """An error object of revision 7 from one of the lane's refusals: the exit and the token first (so a red today
    names what the revision-2 driver did instead), then KS, the null fields, inputs and input_hash filled from the
    oracle, input_stamp = STAMP in the two stamped modes, no checker started, and TRUTHSNAP equal."""
    o, p = run.obj, run.proc
    err = o.get("error")
    assert p.returncode == 2 and isinstance(err, str) and err.startswith(prefix), (
        f"want an error object starting {prefix!r}", summary(run), "sentinel:", os.path.exists(site.sentinel))
    for word in holds:
        assert word in err, (f"the detail names no {word!r}", err)
    for word in lacks:
        assert word not in err, (f"the detail names {word!r}", err)
    if suffix is not None:
        assert err.endswith(suffix), (f"the detail does not end {suffix!r}", err)
    assert o["exit"] == 2, o
    assert_ks(o, run.mode)
    assert o["ok"] is False and o["skipped"] is False, o
    for k in NULL_ON_REFUSAL:
        assert o[k] is None, (k, o[k])
    assert o["slug"] == "acme" and o["stage"] == run.stage, o
    digest, rows = oracle_inputs(site.repo, DEFAULT_INPUTS)
    assert o["inputs"] == rows and o["input_hash"] == digest, (o["inputs"], o["input_hash"], rows, digest)
    if run.mode in STAMPED_MODES:
        assert o["input_stamp"] == stamp(site.repo, [r["path"] for r in o["inputs"]]), o["input_stamp"]
    assert not os.path.exists(site.sentinel), "a checker started"
    assert_truthsnap_equal(run.snap, truthsnap(site.repo))


def assert_skip(site, run, oracle):
    """In step, no refusal: the skip of claims 0.2 (resume answered skip: true, no --force), checked against ledger.py's
    own resume answer on a copy of G taken right before the run."""
    o, p = run.obj, run.proc
    assert p.returncode == 0 and "error" not in o and o.get("skipped") is True, ("want a skip, no refusal", summary(run))
    assert_ks(o, run.mode)
    assert o["exit"] == 0 and o["ok"] is True, o
    assert o["status"] is None and o["row_id"] is None and o["checker"] is None and o["report_bytes"] is None, o
    assert oracle is not None and oracle["skip"] is True and o["resume"] == oracle, (o["resume"], oracle)
    digest, rows = oracle_inputs(site.repo, DEFAULT_INPUTS)
    assert o["inputs"] == rows and o["input_hash"] == digest, o
    assert run.after["jsonl"] == run.before["jsonl"], "the record changed on a skip"
    assert (run.after["count"] or 0) == (run.before["count"] or 0), (run.before["count"], run.after["count"])
    assert not os.path.exists(site.sentinel), "a checker started on a skip"


def assert_row(site, run, oracle, row_id):
    """In step, no refusal: the checker ran and one row landed through ledger.py's code (both stores, one line)."""
    o, p = run.obj, run.proc
    assert p.returncode == 0 and "error" not in o and o.get("status") == "pass", ("want a pass row", summary(run))
    assert_ks(o, run.mode)
    assert o["exit"] == 0 and o["ok"] is True and o["skipped"] is False and o["row_id"] == row_id, o
    assert isinstance(o["checker"], dict) and o["checker"]["exit"] == 0, o["checker"]
    assert oracle is not None and oracle["skip"] is False and o["resume"] == oracle, (o["resume"], oracle)
    digest, rows = oracle_inputs(site.repo, DEFAULT_INPUTS)
    assert o["inputs"] == rows and o["input_hash"] == digest, o
    assert os.path.exists(site.sentinel), "the checker never ran"
    old, new = run.before["jsonl"] or b"", run.after["jsonl"]
    assert new is not None and new.startswith(old), "old record bytes rewritten"
    raw = gate_records(site.repo)[-1][0].encode("utf-8")
    assert new[len(old):] == raw and raw.count(b"\n") == 1, ("the run added more than its row's line", new[len(old):])
    assert (run.after["count"] or 0) == (run.before["count"] or 0) + 1, (run.before["count"], run.after["count"])
    assert_stores_agree(site.repo)
    assert gate_records(site.repo)[-1][1]["id"] == row_id, gate_records(site.repo)[-1][1]


def command_for(site, case, fx, state):
    mode = case.get("mode", "checker")
    if mode == "inspection":
        return inspect_flags(report_file(site, "pass", "fine\n"), state["h"], state["s"]), None, mode
    if mode == "resume-only":
        return list(DEFAULT_FLAGS) + ["--resume-only"], None, mode
    flags = list(DEFAULT_FLAGS) + (["--force"] if case.get("force") else [])
    return flags, site.expand(fx["checker"]), mode


def run_case(site, case, fx):
    """The whole protocol of one round-4 store case: setup verbs, the planted state read back, the oracle copy (skip
    and row outcomes), the run, then every assertion of its outcome."""
    validate_case(case)
    if case.get("skip_if_root") and os.geteuid() == 0:
        pytest.skip("running as root: a mode 0000 file stays readable")
    state = {}
    for step in case.get("setup", []):
        apply_setup(site, step, state)
    check_planted(site, case.get("planted", {}))
    flags, checker, mode = command_for(site, case, fx, state)
    exp = case["expect"]
    oracle = None
    if exp["outcome"] in ("skip", "row"):
        oracle = resume_on(take_copy(site), "acme", flags[flags.index("--stage") + 1], DEFAULT_INPUTS, site.repo)
    run = run_once(site, flags, checker=checker, mode=mode, refusal=exp["outcome"] == "stale")
    if exp["outcome"] == "stale":
        assert_refusal(site, run, exp["error_prefix"], exp.get("detail_holds", ()), exp.get("detail_lacks", ()),
                       exp.get("error_suffix"))
        if exp.get("db_absent_after"):
            assert not os.path.lexists(db_path(site.repo)), "the refusal created an index"
    elif exp["outcome"] == "skip":
        assert_skip(site, run, oracle)
    else:
        assert_row(site, run, oracle, exp["row_id"])
    if exp.get("no_duplicate_ids"):
        objs = record_objects(site.repo)
        for kind in ROW_KINDS:
            ids = [o["id"] for o in objs if o.get("op") == kind]
            assert len(ids) == len(set(ids)), (f"two {kind} lines share an id", ids)
    if exp.get("counts_equal"):
        assert len(gate_records(site.repo)) == len(sqlite_gate_rows(site.repo) or []), "gate lines vs gate rows"
    return run


# ---- C-GATE-29 · the record and the index in step, or `ledger_stale` and nothing changed -------------------------------
@pytest.mark.parametrize("case", fixture("C-GATE-29")["round4_cases"], ids=case_ids)
def test_C_GATE_29_record_and_index_in_step_or_ledger_stale(site, case):
    """@claim C-GATE-29 — cases (a) to (q), with (d2), (g2) and (i2): after the token-5 probe and before resume, any
    checker or any row, the driver compares the two stores in every mode. An unreplayable record (first faulty line in
    file order, blank lines counted; a duplicate id within a kind; a missing final newline; an `id` of JSON `true`, which
    is no integer: e15, read back from the record's bytes), an index file that holds no database, or stores not in step
    (ids per kind, then every column as `ledger.py rebuild` stores it, `at` skipped for a line whose `at` is missing or
    falsy) each refuse with `ledger_stale: ` and the detail the case names (the repair that works, or none): exit 2,
    KS, status/row_id/checker/resume/report_bytes null, inputs and input_hash
    from the oracle, no sentinel, TRUTHSNAP equal (no index created, no store rewritten). Known-good cases (b), (g2),
    (i2 in step), (j closed in both), (m), (n), (o), (q) answer without refusal: a skip equal to ledger.py's own resume
    answer, or a row through ledger.py's code. RED today: every refusal case (revision 2 never compares the stores:
    it skips, lands a row behind the fault, or calls an index of text `ledger_unwritable`; each case's red_reason).
    GREEN today: the known-good cases (revision 2 never compares, so it never refuses a ledger in step); teeth: a
    driver copy that refuses whenever `.truth/` exists, or whenever the index is absent, turns them red, a refusal of
    blank record lines turns (m) red, and on a revision-7 stand-in M65b turns (n) red, `bool_id` (a boolean taken as an
    integer id) turns e15 red, and `at_none_only` (the `at` comparison skipped for a missing or null `at` alone) turns
    the empty-string and zero cases of (n) red."""
    run_case(site, case, fixture("C-GATE-29"))


def test_C_GATE_29_spec_pass_fail_sequence_on_one_repo(site):
    """@claim C-GATE-29 — R-GATE-13's own Pass/fail on one repo, in order: PASSROW; `ledger.db` deleted → `ledger_stale`
    naming `rebuild`, no sentinel, the record byte-identical and no `ledger.db` afterwards; `ledger.py rebuild` → the
    same run skips and no two gate lines share an id; the gate line's status edited to fail in the record →
    `ledger_stale`, no new line; that edit undone and the half line `{"op":` appended → `ledger_stale: unreplayable line
    2`, no `rebuild`; that line removed and `not a database` written over the index → `ledger_stale` naming `ledger.db`.
    RED today: the first run lands a second row with id 1 (revision 2 opens a fresh index and finds no gate)."""
    fx = fixture("C-GATE-29")
    checker = site.expand(fx["checker"])
    passrow(site)
    line1 = record_bytes(site.repo)
    os.remove(db_path(site.repo))
    run = run_once(site, list(DEFAULT_FLAGS), checker=checker, refusal=True)
    assert_refusal(site, run, "ledger_stale", holds=["rebuild"])
    assert not os.path.lexists(db_path(site.repo)) and record_bytes(site.repo) == line1
    rebuilt = ledger_json(site.repo, ["rebuild"])
    assert rebuilt == {"replayed": 1}, rebuilt
    oracle = resume_on(take_copy(site), "acme", "spec", DEFAULT_INPUTS, site.repo)
    assert_skip(site, run_once(site, list(DEFAULT_FLAGS), checker=checker), oracle)
    assert [rec["id"] for _, rec in gate_records(site.repo)] == [1]
    apply_setup(site, {"record_edit_line": {"line": 1, "set": {"status": "fail"}}}, {})
    edited = record_bytes(site.repo)
    run = run_once(site, list(DEFAULT_FLAGS), checker=checker, refusal=True)
    assert_refusal(site, run, "ledger_stale")
    assert record_bytes(site.repo) == edited and edited.count(b"\n") == 1, "a line landed behind the edit"
    with open(jsonl_path(site.repo), "wb") as f:
        f.write(line1)
    apply_setup(site, {"append_bytes": [".truth/ledger.jsonl", "{\"op\":"]}, {})
    run = run_once(site, list(DEFAULT_FLAGS), checker=checker, refusal=True)
    assert_refusal(site, run, "ledger_stale: unreplayable line 2", lacks=["rebuild"])
    os.truncate(jsonl_path(site.repo), len(line1))
    assert record_bytes(site.repo) == line1
    apply_setup(site, {"db_text": "not a database"}, {})
    run = run_once(site, list(DEFAULT_FLAGS), checker=checker, refusal=True)
    assert_refusal(site, run, "ledger_stale", holds=["ledger.db"])


# ---- C-GATE-15 round 4 · a stray record line refuses; a read-only opener is allowed, a writer is not ---------------------
@pytest.mark.parametrize("case", lane_fixture("C-GATE-15")["round4_cases"], ids=case_ids)
def test_C_GATE_15_r4_stray_record_line_refuses_then_rebuild_skips(site, case):
    """@claim C-GATE-15 — round 4 (4a), (4b): a ledger.py fail row (id 1) and a pass line with id 2 that the test
    appended to the record alone (the superseded locked setup); the checker run on the same bytes refuses with
    `ledger_stale`, exit 2, no sentinel, both stores byte-identical (TRUTHSNAP) — RED today: revision 2 reads the index
    alone, answers `latest gate 1 failed`, runs the checker and lands row 2. After `ledger.py rebuild` the same run
    skips and the gate-line count equals the gate table's count — GREEN today (rebuild puts gate 2 in the index, and
    revision 2 resumes from it); teeth: a driver copy that refuses whenever the record holds a line it did not write,
    or whenever `.truth/` exists, turns (4b) red."""
    run_case(site, case, lane_fixture("C-GATE-15"))


# The static rules of C-GATE-15 round 4 (and C-GATE-08 rule (d) retired) on top of the locked walks: the locked walk
# stays the single copy of rules (a) to (c), (e) and of every store-writer rule; round 4 drops the retired literal rule
# and lets through, call by call, a sqlite3 opener in read-only form and an open() of the record with no mode, r or rb.
D_RULE = re.compile(r"^line \d+: string literal '(?:ledger\.jsonl|ledger\.db)'$")
LOCKED_OPENER = re.compile(r"^line (\d+): sqlite3\.(?:connect|Connection) call$")
LOCKED_RECORD_OPEN = re.compile(r"^line (\d+): open\(\) on a \.jsonl path$")
RO_SUFFIX = "?mode=ro"
# Review (2026-11-12): a read-only opener still runs SQL, and two statements write a file with no word the locked
# SQL-write list holds: VACUUM [schema] INTO <file> writes a new database file, ATTACH [DATABASE] <file> AS <name> opens
# (as a ?mode=rwc URI, creates) another. A revision-7 driver reads with SELECT alone, so the round-4 walk refuses both.
SQL_FILE_WRITE = re.compile(r"\bVACUUM\s+(?:\w+\s+)?INTO\b|\bATTACH\s+(?:DATABASE\s+)?(?:['\"?:]|\w+\s+AS\b)", re.I)


def walk_driver_r4(text):
    """C-GATE-08 round 4: the locked walk with rule (d) retired; rules (a) to (c) and (e) stand unchanged."""
    return [p for p in walk_driver(text) if not D_RULE.match(p)]


def _literal_ends_ro(node):
    return isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.endswith(RO_SUFFIX)


def built_from_ro_literal(node):
    """True when the argument, read where the call stands, is built from a string literal that ends in ?mode=ro: the
    literal itself, a `+` chain whose last piece is one, an f-string whose last piece is one, or a `%` / `.format`
    template that is one."""
    if _literal_ends_ro(node):
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return built_from_ro_literal(node.right)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        return _literal_ends_ro(node.left)
    if isinstance(node, ast.JoinedStr):
        return bool(node.values) and _literal_ends_ro(node.values[-1])
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        return _literal_ends_ro(node.func.value)
    return False


def read_only_opener(call):
    """C-GATE-15 round 4: a sqlite3 opener in read-only form: one first argument (positional, or `database=`) built from
    a literal that ends in ?mode=ro, the keyword uri= the constant True, no splat."""
    if any(isinstance(a, ast.Starred) for a in call.args) or any(k.arg is None for k in call.keywords):
        return False
    if len(call.args) > 1:
        return False
    first = call.args[0] if call.args else (kw(call, "database").value if kw(call, "database") else None)
    uri = kw(call, "uri")
    return first is not None and built_from_ro_literal(first) and uri is not None and is_const(uri.value, True)


def _names_a_jsonl(call):
    return any(isinstance(s, ast.Constant) and isinstance(s.value, str) and s.value.endswith(".jsonl")
               for s in ast.walk(call))


def reads_the_record(call):
    """An open() of the record with no mode, `r` or `rb`."""
    _, mode = open_mode_node(call)
    return mode is None or (isinstance(mode, ast.Constant) and mode.value in ("r", "rb"))


def walk_driver_extended_r4(text):
    """C-GATE-15 round 4 over C-GATE-08 round 4: the locked extended walk (every store-writer rule: no file opened for
    writing, no file-system writer, no SQL write, no .commit, no rebinding), minus the retired literal rule, with a
    sqlite3 opener allowed only in read-only form and an open() of a `.jsonl` path only with no mode, r or rb. A line
    is let through only when every opener (or record open) that starts on it is in that form. Round 4 adds one more
    rule (SQL_FILE_WRITE): no string literal holds a statement that writes a file through a read-only opener."""
    problems = walk_driver_extended(text)
    try:
        tree_ = ast.parse(text)
    except SyntaxError:
        return problems
    for node in ast.walk(tree_):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and SQL_FILE_WRITE.search(node.value):
            problems.append(f"line {node.lineno}: SQL file writer in a string literal (VACUUM INTO or ATTACH)")
    openers, record_opens = {}, {}
    for node in ast.walk(tree_):
        if not isinstance(node, ast.Call):
            continue
        if is_sqlite_opener(dotted(node.func)):
            openers.setdefault(node.lineno, []).append(read_only_opener(node))
        if open_mode_node(node)[0] and _names_a_jsonl(node):
            record_opens.setdefault(node.lineno, []).append(reads_the_record(node))
    out = []
    for p in problems:
        if D_RULE.match(p):
            continue
        m = LOCKED_OPENER.match(p)
        if m:
            if all(openers.get(int(m.group(1)), [False])):
                continue
            p += " not in read-only form (a literal ending in ?mode=ro, with uri=True)"
        m = LOCKED_RECORD_OPEN.match(p)
        if m:
            if all(record_opens.get(int(m.group(1)), [False])):
                continue
            p += " with a mode other than none, r or rb"
        out.append(p)
    return out


def _check_walk_case(problems, case):
    if case["expect"]["walk_ok"]:
        assert problems == [], (case["name"], problems)
    else:
        assert_named_problem(case, problems)


def _real_with(tmp_path, case):
    """The real driver's text, with the case's mutation written to tmp_path first (never to the driver)."""
    text = read_text(SCRIPT)
    if case.get("mutate") is not None:
        mutant = tmp_path / f"gate_phase_{case['name']}.py"
        mutant.write_text(mutate_text(text, case["mutate"]), encoding="utf-8")
        text = mutant.read_text(encoding="utf-8")
    return text


@pytest.mark.parametrize("case", lane_fixture("C-GATE-15")["static_mutants_r4"], ids=case_ids)
def test_C_GATE_15_r4_c_static_rules_on_text_fixtures(case):
    """@claim C-GATE-15 — round 4 (4c), GREEN-TODAY: the store rules on text fixtures (the locked sample driver text plus
    one appended shape; reads no driver, sits beside the run cases above and the real-file case below). A plain
    `sqlite3.connect(path)`, a `?mode=rwc` URI, `?mode=ro` without `uri=True`, a URI held in a variable, `open(<record>,
    "a")` or `"r+"`, `INSERT INTO gate`, `.commit()` and a from-import of the opener each read red for the rule they
    plant; so do a read-only opener and a plain `connect` on one line (kb13), an `rb` open and an open with its mode held
    in a name on one line (kb14), `VACUUM INTO` and `ATTACH` of a new file through a read-only opener (kb15, kb16: both
    create a file). The known-good texts (a read-only URI with `uri=True`, a constant SELECT, the record opened `rb` or
    with no mode, prose that holds the words attach and vacuum) read green, while the locked extended walk refuses them
    only for the rules round 4 relaxed, so a walk that still bans every opener reads red here. Teeth: the walk with the
    read-only test dropped, or with the old opener ban kept, turns these cases red; one that passes a line when ANY
    opener on it reads read-only dies on kb13, one that passes a line when ANY record open on it has an allowed mode
    dies on kb14, one without the SQL-file-writer rule dies on kb15 and kb16, and one that bans the bare words dies on
    kg3."""
    text = SAMPLE_DRIVER + mutate_text("", case["mutate"])
    problems = walk_driver_extended_r4(text)
    _check_walk_case(problems, case)
    if case["expect"]["walk_ok"]:
        locked = walk_driver_extended(text)
        assert locked, "the known-good text draws no locked problem: it does not exercise the round-4 rules"
        assert all(D_RULE.match(p) or LOCKED_OPENER.match(p) or LOCKED_RECORD_OPEN.match(p) for p in locked), locked


@pytest.mark.parametrize("case", lane_fixture("C-GATE-15")["static_mutants_r4"]
                         + [dict(c, name="locked_" + c["name"]) for c in fixture("C-GATE-15")["walk_cases"]],
                         ids=case_ids)
def test_C_GATE_15_r4_c_real_driver_reads_but_never_writes_a_store(tmp_path, case):
    """@claim C-GATE-15 — round 4 (4c) on the real file: the unmutated driver passes the round-4 store walk, each
    known-bad shape appended to it reads red for its rule and each known-good one draws no problem; the locked walk
    cases (c1) to (c12) re-run under the round-4 walk keep their kill, except (c3), the `ledger.db` literal, which the
    round-4 walk must accept (rule (d) retired). GREEN today (derived: the driver holds no sqlite3 opener and no store
    literal, and opens nothing for writing); teeth: a driver copy that opens the index with a plain
    `sqlite3.connect(...)` or appends to the record turns `locked_real_driver` red."""
    if case["name"] == "locked_c3_ledger_db_literal":
        case = dict(case, expect={"walk_ok": True})
    _check_walk_case(walk_driver_extended_r4(_real_with(tmp_path, case)), case)


# ---- C-GATE-21 round 4 · no row behind a broken line; the new refusals leave the record untouched ----------------------
def record_stat(repo):
    st = os.stat(jsonl_path(repo))
    return {"ino": st.st_ino, "mtime_ns": st.st_mtime_ns, "bytes": record_bytes(repo)}


@pytest.mark.parametrize("case", lane_fixture("C-GATE-21")["round4_cases"], ids=case_ids)
def test_C_GATE_21_r4_a_no_row_lands_behind_a_broken_line(site, case):
    """@claim C-GATE-21 — round 4 (4a): on a PASSROW, the trailer `not json` + newline, the half line `{"op":` with no
    newline, or the line `[1]` sits at the end of the record (asserted before the run); the same stage under `--force`
    with a checker that would write a sentinel refuses: `error` starts `ledger_stale: unreplayable line 2`, exit 2, no
    sentinel, the record byte-identical with the same inode and st_mtime_ns (set to a fixed past time first), the
    `gate` table unchanged. RED today: revision 2 runs the checker and appends row 2 behind the trailer."""
    fx = lane_fixture("C-GATE-21")
    assert case["today"] in ("RED", "GREEN") and case["why"] and (case["today"] == "GREEN" or case["red_reason"])
    passrow(site)
    trailer = case["trailer"].encode("utf-8")
    with open(jsonl_path(site.repo), "ab") as f:
        f.write(trailer)
    assert record_bytes(site.repo).endswith(trailer) and record_bytes(site.repo).count(b"\n") >= 1, "planted trailer"
    rows_before = sqlite_gate_rows(site.repo)
    pin_truth_mtimes(site.repo)
    rec_before = record_stat(site.repo)
    run = run_once(site, list(DEFAULT_FLAGS) + ["--force"], checker=site.expand(fx["checker"]), refusal=True)
    assert_refusal(site, run, case["expect"]["error_prefix"], lacks=["rebuild"])
    assert record_stat(site.repo) == rec_before, "the record was rewritten or touched"
    assert sqlite_gate_rows(site.repo) == rows_before, "the gate table changed"


def test_C_GATE_21_r4_b_pass_refusal_trailer_removed_forced_fail(site):
    """@claim C-GATE-21 — round 4 (4b): the sequence pass, stale refusal (`--force`, trailer `not json`), trailer removed
    by the test, forced fail. Each driver step's earlier record content is a byte prefix of its later one (the refusal
    adds nothing), the pass content is a prefix of the end state, the fail row's line is the only bytes the last run
    added, and `ledger.py rebuild` on a copy replays every line (2) with unique ids and the statuses pass, fail. RED
    today at the refusal: revision 2 appends a row behind the trailer."""
    fx = lane_fixture("C-GATE-21")
    seq = fx["sequence_4b"]
    assert seq["why"] and seq["today"] == "RED" and seq["red_reason"]
    passrow(site)
    c1 = record_bytes(site.repo)
    assert c1.count(b"\n") == 1
    apply_setup(site, {"append_bytes": [".truth/ledger.jsonl", seq["trailer"]]}, {})
    c2 = record_bytes(site.repo)
    assert c2.startswith(c1) and c2 != c1
    run = run_once(site, list(DEFAULT_FLAGS) + ["--force"], checker=site.expand(fx["checker"]), refusal=True)
    assert_refusal(site, run, "ledger_stale: unreplayable line 2", lacks=["rebuild"])
    assert run.before["jsonl"] == c2 and record_bytes(site.repo).startswith(run.before["jsonl"])
    assert record_bytes(site.repo) == c2, "the refusal changed the record"
    os.truncate(jsonl_path(site.repo), len(c1))
    assert record_bytes(site.repo) == c1, "trailer removal"
    run = run_once(site, list(DEFAULT_FLAGS) + ["--force"], checker=site.expand(seq["fail_checker"]))
    o = run.obj
    assert run.proc.returncode == 1 == o["exit"] and o["status"] == "fail" and o["row_id"] == 2, summary(run)
    assert_ks(o, "checker")
    c3 = record_bytes(site.repo)
    assert c3.startswith(run.before["jsonl"]) and c3.startswith(c1), "old record bytes rewritten"
    assert c3[len(c1):] == gate_records(site.repo)[-1][0].encode("utf-8"), "the run added more than its row's line"
    assert_stores_agree(site.repo)
    copy = take_copy(site)
    log_before = ledger_json(copy, ["log"])
    rebuilt = ledger_json(copy, ["rebuild"])
    assert rebuilt == {"replayed": c3.count(b"\n")} == {"replayed": 2}, rebuilt
    assert ledger_json(copy, ["log"]) == log_before
    recs = [rec for _, rec in gate_records(site.repo)]
    assert [r["id"] for r in recs] == [1, 2] and [r["status"] for r in recs] == ["pass", "fail"], recs


def _refusal_case(name):
    return next(c for c in lane_fixture("C-GATE-21")["refusal_cases"] if c["name"] == name)


def _assert_refusal_case_shape(case):
    assert case["why"] and case["today"] in ("RED", "GREEN") and (case["today"] == "GREEN" or case["red_reason"])


def test_C_GATE_21_r4_input_unreadable_leaves_the_record_untouched(site):
    """@claim C-GATE-21 — round 4: `input_unreadable` is a non-writing outcome. On a PASSROW, one input at mode 0000
    (asserted to have taken hold; skipped as root; restored in `finally`): the checker run refuses with
    `input_unreadable`, exit 2, no sentinel, and the record stays byte-identical with the same inode and st_mtime_ns;
    `.truth/` as a whole keeps its TRUTHSNAP. RED today: revision 2 hashes the input, the read raises PermissionError
    and the driver dies with a traceback and an empty stdout."""
    case = _refusal_case("4c_input_unreadable")
    _assert_refusal_case_shape(case)
    if case.get("skip_if_root") and os.geteuid() == 0:
        pytest.skip("running as root: a mode 0000 file stays readable")
    passrow(site)
    rel, mode = case["chmod"]
    path = site.path(rel)
    old_mode = stat.S_IMODE(os.lstat(path).st_mode)
    try:
        os.chmod(path, int(mode, 8))
        assert stat.S_IMODE(os.lstat(path).st_mode) == int(mode, 8), "the planted mode did not take hold"
        pin_truth_mtimes(site.repo)
        rec_before = record_stat(site.repo)
        snap = truthsnap(site.repo)
        p, _ = site.run_driver(site.driver_cmd(DEFAULT_FLAGS, checker=site.expand(lane_fixture("C-GATE-21")["checker"])))
        obj = parse_one_object(p.stdout)
        assert p.returncode == 2 and str(obj.get("error", "")).startswith(case["token"] + ": "), (
            "want input_unreadable", p.returncode, obj)
        assert_ks(obj, "checker")
        assert obj["inputs"] == [] and obj["input_hash"] is None and obj["row_id"] is None, obj
        assert not os.path.exists(site.sentinel), "a checker started"
        assert record_stat(site.repo) == rec_before, "the record was rewritten or touched"
        assert_truthsnap_equal(snap, truthsnap(site.repo))
    finally:
        os.chmod(path, old_mode)


def test_C_GATE_21_r4_inputs_changed_leaves_the_record_untouched(site):
    """@claim C-GATE-21 — round 4: `inputs_changed` is a non-writing outcome. On a PASSROW, a PROBE on the inspection
    stage, then one input edited by the test; INSPECT with the probe's hash and stamp refuses with `inputs_changed`,
    exit 2, and the record stays byte-identical with the same inode and st_mtime_ns; `.truth/` keeps its TRUTHSNAP.
    RED today: the resume-only probe of revision 2 prints no `input_stamp` (and the driver knows neither --expect-*
    flag)."""
    case = _refusal_case("4c_inputs_changed")
    _assert_refusal_case_shape(case)
    passrow(site)
    h, s = probe(site)
    rel, text = case["edit"]
    with open(site.path(rel), "ab") as f:
        f.write(text.encode("utf-8"))
    pin_truth_mtimes(site.repo)
    rec_before = record_stat(site.repo)
    run = run_once(site, inspect_flags(report_file(site, "pass", "fine\n"), h, s), mode="inspection", refusal=True)
    o = run.obj
    assert run.proc.returncode == 2 and str(o.get("error", "")).startswith(case["token"] + ": "), summary(run)
    assert_ks(o, "inspection")
    assert o["row_id"] is None and o["status"] is None, o
    assert record_stat(site.repo) == rec_before, "the record was rewritten or touched"
    assert_truthsnap_equal(run.snap, truthsnap(site.repo))


def test_C_GATE_21_r4_internal_error_in_the_append_keeps_old_bytes_a_prefix(site):
    """@claim C-GATE-21 — round 4: `internal_error` raised inside the append is the one refusal after which a store may
    change, and then the old content still reads as a byte prefix of the new. RAISING_LEDGER's shape on a
    SCRIPTS_COPY: the first statement of `Ledger.gate` writes the half line `{"op": "gate"` to the record and raises.
    On a PASSROW, the copy's driver under `--force` answers with an `internal_error` object (exit 2, row_id null), the
    PASSROW bytes stay a prefix of the record, the gate table keeps one row; the next run (the driver under test, no
    `--force`) refuses the half line as `ledger_stale: unreplayable line 2` and builds nothing on it. RED today:
    revision 2 lets the RuntimeError out as a traceback with an empty stdout."""
    case = _refusal_case("4c_internal_error_in_the_append")
    _assert_refusal_case_shape(case)
    passrow(site)
    old = record_bytes(site.repo)
    rows_before = sqlite_gate_rows(site.repo)
    copy = scripts_copy(site.base, case["statement"])
    p, _ = site.run_driver(site.driver_cmd(list(DEFAULT_FLAGS) + ["--force"], checker=OK, script=copy), script=copy)
    obj = parse_one_object(p.stdout)
    assert p.returncode == 2 and str(obj.get("error", "")).startswith(case["token"]), (
        "want internal_error", p.returncode, obj, stderr_text(p)[-300:])
    assert_ks(obj, "checker")
    assert obj["row_id"] is None and obj["status"] is None, obj
    new = record_bytes(site.repo)
    assert new.startswith(old) and new != old, ("the old record is no prefix of the new", old[-60:], new[-60:])
    assert sqlite_gate_rows(site.repo) == rows_before, "the gate table changed"
    run = run_once(site, list(DEFAULT_FLAGS), checker=site.expand(lane_fixture("C-GATE-21")["checker"]), refusal=True)
    assert_refusal(site, run, case["next_prefix"], lacks=["rebuild"])
    assert record_bytes(site.repo) == new


# ---- C-GATE-08 round 4 · rule (d) retired; the sandbox rules (a) to (c) and (e) stand -----------------------------------
def _d_count(text):
    return sum(1 for p in walk_driver(text) if D_RULE.match(p))


@pytest.mark.parametrize("case", [dict(c, name="locked_" + c["name"]) for c in cases("C-GATE-08")]
                         + lane_fixture("C-GATE-08")["round4_cases"], ids=case_ids)
def test_C_GATE_08_r4_rule_d_retired_sandbox_rules_stand(tmp_path, case):
    """@claim C-GATE-08 — round 4: the walk over gate_phase.py with rule (d) retired (R-GATE-13: the driver compares
    both stores, so its text names them). The unmutated driver passes; every locked mutant (a) to (t) still fails for
    the rule it names; a store name added as a plain literal draws no problem (and exactly two more rule-(d) problems
    from the locked walk, so the retirement is the only difference), while a store name beside a second call site, a
    shell call, a module alias, an import by name or a third-party import still fails for that rule. GREEN today (the
    revision-2 driver holds the sandbox shape and no store literal); teeth: a driver copy with `shell=True` on its run
    call, or a second call site, turns `locked_real_driver` red."""
    text = _real_with(tmp_path, case)
    _check_walk_case(walk_driver_r4(text), case)
    if "d_literals_added" in case["expect"]:
        assert _d_count(text) - _d_count(read_text(SCRIPT)) == case["expect"]["d_literals_added"], walk_driver(text)


def test_C_GATE_08_r4_walk_self_check_on_the_sample_text():
    """@claim C-GATE-08 — round 4, GREEN-TODAY: self-check of the round-4 walk on the locked sample driver text (reads
    no driver; sits beside the real-file cases above). The sample passes; every locked and round-4 mutation applied to
    it fails for the rule it names, and the known-good store names pass while the locked walk draws exactly the
    retired rule-(d) problems for them. Teeth: a round-4 walk that keeps rule (d) reads red on the known-good case, one
    that drops any other rule reads red on that rule's mutant."""
    assert walk_driver_r4(SAMPLE_DRIVER) == []
    misses = []
    for case in cases("C-GATE-08") + lane_fixture("C-GATE-08")["round4_cases"]:
        if case["mutate"] is None:
            continue
        text = mutate_text(SAMPLE_DRIVER, case["mutate"])
        problems = walk_driver_r4(text)
        if case["expect"]["walk_ok"]:
            locked = walk_driver(text)
            if problems or not locked or not all(D_RULE.match(p) for p in locked):
                misses.append((case["name"], "known-good", problems, locked))
        elif not any(case["expect"]["problem_contains"] in p for p in problems):
            misses.append((case["name"], case["expect"]["problem_contains"], problems))
    assert misses == [], misses
