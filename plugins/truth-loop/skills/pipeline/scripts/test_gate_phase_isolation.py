"""Isolation lane, round 3 (gate-phase spec revision 2): driver tests for C-GATE-19, C-GATE-20, C-GATE-21,
C-GATE-22 and C-GATE-23 that the locked test file cannot express.

Claims: docs/specs/gate-phase-claims.md, the round-3 B_f lines of those five claims: (i)-(l) of C-GATE-19, (c2), (f)
and (g) of C-GATE-20, the resume-only line of C-GATE-21 (c), (f) of C-GATE-22 and (f) of C-GATE-23. Each test names
its claim in the test name and carries an `@claim` tag in its docstring. The cases live in
fixtures/known-bad/<claim id>.isolation.json, one descriptor per claim in the house style of claims §5, every case
with `today` (RED or GREEN) and, when RED, `red_reason` (the assertion seen failing and the value seen).

Helpers come from test_gate_phase.py by explicit import (never a test function, and never one of the K12-locked
helpers: assert_k12, check_outcome, drive, expect_row and expect_skip stay with the round-1/2 tests). The revision-2
key set is checked by this file's own `assert_k13`; the resume answer of claims 0.2 / 0.3 by `resume_answer_problems`,
whose teeth the self-check test below proves on fakes.

Evidence floor (claims 0.6): every driver run is its own `[sys.executable, "-I", SCRIPT, ...]` process launched from
an empty directory under tmp_path with HOME and XDG_CACHE_HOME pointed at other empty directories (Site.run_driver);
the test reads the exit code, the stdout JSON parsed whole, the jsonl bytes, the sqlite `gate` count and, for a run
that writes nothing, the ledger.db bytes itself (claims 0.2: an absent ledger.db may appear, an existing one stays
byte-identical). Every
resume oracle is `ledger.py resume` run as its own `python3 -I` process on a copy of G taken right before the driver
runs, so the test never writes into G between its two snapshots. C-GATE-19's world walk covers every path under
tmp_path except G/.truth/ (file bytes, mode and mtime_ns; directory mode; link target), so the command line and every
oracle copy are built BEFORE the first snapshot.

Today (driver at revision 1): argparse refuses `--resume-only` and `--pin-input` (usage on stderr, stdout 0 bytes,
exit 2), the driver still resumes an inspection (the second identical inspection skips) and no object carries `mode`;
those cases read RED and their trees stay equal by accident. GREEN today: C-GATE-19 (i) and (j) and the self-check of
the resume-answer predicate; their teeth are the mutants in each descriptor's `mutation_note` (GATE_PHASE_SCRIPT
pointed at a driver copy named gate_phase.py with ledger.py beside it, as in test_gate_phase.py).
"""
import json
import os
import shutil
import stat
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_gate_phase import (  # noqa: E402  explicit names only; `site` and the plugin-ledger guard are fixtures
    DEFAULT_INPUTS, FIX, HEX64, SCRIPT, assert_stores_agree, core, flag_inputs, flag_value, gate_records, jsonl_bytes,
    oracle_inputs, parse_one_object, plugin_ledger_untouched, resume_on, sha256_bytes, sha256_path, site,
    sqlite_gate_count, sqlite_gate_rows, stderr_text, strip_row, take_copy, write_file)

__all__ = ["site", "plugin_ledger_untouched"]  # re-exported pytest fixtures

# claims 0.3: K13 = the round-1 twelve + `mode` (revision 2); `error` and `pin` are the only additions a run may make
K13 = frozenset({"ok", "exit", "slug", "stage", "mode", "skipped", "status", "row_id", "input_hash", "inputs",
                 "checker", "resume", "report_bytes"})
MODES = ("checker", "inspection", "resume-only")
# claims 0.4 / R-GATE-08: what `.truth/` may hold
LEDGER_FILES = frozenset({"ledger.jsonl", "ledger.db", "ledger.db-journal", ".gitignore"})
# claims 0.5: PINSPEC(PIN_OK) and its pull record
PIN_SPEC = "docs/specs/a.md"
PULL = "docs/specs/pulls/a.json"
PULL_TEXT = '{"rows": 1}\n'
PULLSHA = sha256_bytes(PULL_TEXT.encode("utf-8"))
PIN_BODIES = {"PIN_OK": "# A\n\n> pull: pulls/a.json sha256:" + PULLSHA + "\n"}


# ---- the round-3 descriptors ----------------------------------------------------------------------------------
def iso_fixture(cid):
    """One claim's round-3 descriptor: every case states today's colour, and a RED case the assertion seen failing."""
    with open(os.path.join(FIX, f"{cid}.isolation.json"), encoding="utf-8") as f:
        fx = json.load(f)
    assert fx["claim"] == cid, (fx["claim"], cid)
    for c in fx["cases"]:
        assert c.get("why") and c.get("today") in ("RED", "GREEN"), c.get("name")
        assert c["today"] == "GREEN" or c.get("red_reason"), c["name"]
    return fx


def iso_case(cid, name):
    return next(c for c in iso_fixture(cid)["cases"] if c["name"] == name)


def iso_params(cid, *names):
    return [pytest.param(iso_case(cid, n), id=n) for n in names]


# ---- setup and precondition runs --------------------------------------------------------------------------------
def write_pinspec(site, body):
    """PINSPEC(body) of claims 0.5: G/docs/specs/a.md holding the named body, and the pull record PULL it pins."""
    write_file(site.path(PULL), PULL_TEXT)
    write_file(site.path(PIN_SPEC), PIN_BODIES[body])


def apply(site, step):
    if "pinspec" in step:
        write_pinspec(site, step["pinspec"])
    else:
        site.apply_setup(step)


def land(site, run):
    """A precondition run: the driver exits 0 for pass and 1 for fail, prints one object with that status, and the
    jsonl holds one more gate line. No key-set check here: the ground a claim stands on is not the claim."""
    before = len(gate_records(site.repo))
    cmd = site.driver_cmd(run["flags"], checker=run.get("checker"), inspection=run.get("inspection"),
                          slug=run.get("slug", "acme"))
    p, _ = site.run_driver(cmd)
    want = 0 if run["status"] == "pass" else 1
    assert p.returncode == want, ("precondition run did not land", run["flags"], p.returncode, stderr_text(p)[-400:])
    obj = parse_one_object(p.stdout)
    assert obj.get("status") == run["status"], ("precondition run", obj)
    assert len(gate_records(site.repo)) == before + 1, ("precondition run added no gate line", obj)
    return obj


def prepare(site, case):
    """Expand the placeholders, apply `setup`, land every `pre_runs` entry; returns the expanded case."""
    case = site.expand(case)
    for step in case.get("setup", []):
        apply(site, step)
    for run in case.get("pre_runs", []):
        land(site, run)
    return case


# ---- what the test reads around one run --------------------------------------------------------------------------
def world(site):
    """Every path under tmp_path except G/.truth/: {rel: ("file", sha256, mode, mtime_ns) | ("dir", mode) |
    ("link", target) | ("other", mode)}. Wider than TREE(G): the launch cwd, HOME, XDG_CACHE_HOME, the oracle copies,
    a copied driver and anything a driver might drop beside G all count."""
    skip = os.path.join(site.repo, ".truth")
    out = {}
    for d, subdirs, names in os.walk(site.base):
        subdirs[:] = sorted(x for x in subdirs if os.path.join(d, x) != skip)
        for n in sorted(subdirs + [x for x in names if os.path.join(d, x) != skip]):
            full = os.path.join(d, n)
            rel = os.path.relpath(full, site.base)
            st = os.lstat(full)
            if stat.S_ISLNK(st.st_mode):
                out[rel] = ("link", os.readlink(full))
            elif stat.S_ISDIR(st.st_mode):
                out[rel] = ("dir", stat.S_IMODE(st.st_mode))
            elif stat.S_ISREG(st.st_mode):
                out[rel] = ("file", sha256_path(full), stat.S_IMODE(st.st_mode), st.st_mtime_ns)
            else:
                out[rel] = ("other", st.st_mode)
    return out


def world_diff(before, after):
    return [(k, before.get(k), after.get(k)) for k in sorted(set(before) | set(after)) if before.get(k) != after.get(k)]


def ledger_facts(repo):
    """(jsonl bytes, sqlite gate count, jsonl gate lines, ledger.db sha256 or None); an absent jsonl reads b"" and an
    absent db or gate table 0 (claims 0.2)."""
    db = os.path.join(repo, ".truth", "ledger.db")
    return (jsonl_bytes(repo) or b"", sqlite_gate_count(repo) or 0, len(gate_records(repo)),
            sha256_path(db) if os.path.isfile(db) else None)


def facts_text(f):
    return {"jsonl_bytes": len(f[0]), "gate_count": f[1], "gate_lines": f[2], "db": f[3] and f[3][:12]}


def ledger_change_problems(before, after):
    """Claims 0.2 for a run that writes nothing: the jsonl bytes, the gate count and the gate lines equal, and the
    ledger files byte-identical; only an absent ledger.db may appear (0.4: opening a Ledger creates `.truth/`)."""
    problems = []
    if after[:3] != before[:3]:
        problems.append(f"ledger: changed {facts_text(before)} -> {facts_text(after)}")
    if before[3] is not None and after[3] != before[3]:
        problems.append(f"ledger: ledger.db bytes changed {facts_text(before)} -> {facts_text(after)}")
    return problems


class Measured:
    """One driver run and everything the test read around it."""

    def __init__(self, proc, before, after, facts_before, facts_after):
        self.proc, self.before, self.after = proc, before, after
        self.facts_before, self.facts_after = facts_before, facts_after


def measure(site, cmd, script=None):
    """Run one built command between two world walks and two ledger readings. Build the command (it writes the
    inspection report files) and take every oracle copy before calling this."""
    before, facts_before = world(site), ledger_facts(site.repo)
    proc, _ = site.run_driver(cmd, script=script)
    return Measured(proc, before, world(site), facts_before, ledger_facts(site.repo))


def answer(m):
    """E1 + E3: stdout holds one JSON object, parsed whole, whose `exit` is an int equal to the process exit code."""
    assert m.proc.stdout.strip(), (f"stdout is empty (exit {m.proc.returncode}): no JSON object; stderr tail: "
                                   f"{stderr_text(m.proc)[-300:]!r}")
    obj = parse_one_object(m.proc.stdout)
    assert type(obj.get("exit")) is int and obj["exit"] == m.proc.returncode, (obj.get("exit"), m.proc.returncode)
    return obj


def assert_world_untouched(site, m):
    """C-GATE-19's check: nothing under tmp_path outside G/.truth/ appeared, vanished or changed (TREE(G) and the input
    mtimes included), and the launch cwd, HOME and XDG_CACHE_HOME are still empty."""
    diff = world_diff(m.before, m.after)
    assert diff == [], diff
    left = {"cwd": os.listdir(site.cwd), "home": os.listdir(site.home), "xdg": os.listdir(site.xdg)}
    assert left == {"cwd": [], "home": [], "xdg": []}, left


def assert_truth_holds_ledger_files_only(site, allowed=LEDGER_FILES):
    """C-GATE-19 / R-GATE-08 (revision 2): `.truth/`, when present, is a directory that lists nothing beyond
    ledger.jsonl, ledger.db, its SQLite journal and .gitignore (claims 0.4: an absent .truth/ may stay absent)."""
    truth = site.path(".truth")
    if not os.path.lexists(truth):
        return
    assert os.path.isdir(truth) and not os.path.islink(truth), ".truth is not a directory"
    stray = sorted(set(os.listdir(truth)) - set(allowed))
    assert stray == [], ("files in .truth/ beyond the ledger's own", stray)


# ---- the revision-2 output contract (claims 0.3) and the resume answer (claims 0.2) ----------------------------------
def is_int(v):
    return type(v) is int


def k13_problems(obj, mode, extra=()):
    """'<field>: <detail>' problems (empty = holds): the key set K13 (+ `error` or `pin` when the run asks for them),
    `mode` = the mode the command line selected, and the value rules of 0.3 every object obeys."""
    want = K13 | set(extra)
    g = obj.get
    problems = []
    if set(obj) != want:
        problems.append(f"key set: extra {sorted(set(obj) - want)}, missing {sorted(want - set(obj))}")
    if g("mode") != mode or g("mode") not in MODES:
        problems.append(f"mode: want {mode!r}, got {g('mode')!r}")
    if not is_int(g("exit")):
        problems.append(f"exit: not an int: {g('exit')!r}")
    if type(g("ok")) is not bool or type(g("skipped")) is not bool:
        problems.append(f"ok: ok and skipped must be booleans: {g('ok')!r}, {g('skipped')!r}")
    if not (g("status") is None or g("status") in ("pass", "fail")):
        problems.append(f"status: not pass, fail or null: {g('status')!r}")
    if g("ok") is not (g("skipped") is True or g("status") == "pass"):
        problems.append(f"ok: {g('ok')!r} beside skipped {g('skipped')!r} and status {g('status')!r}")
    if ("error" in obj or g("status") == "fail") and g("ok") is not False:
        problems.append(f"ok: {g('ok')!r} on a fail or an error object")
    if not (g("row_id") is None or is_int(g("row_id"))):
        problems.append(f"row_id: not an int or null: {g('row_id')!r}")
    if not (g("input_hash") is None or (isinstance(g("input_hash"), str) and HEX64.match(g("input_hash")))):
        problems.append(f"input_hash: not a hex digest or null: {g('input_hash')!r}")
    rows = g("inputs")
    if not isinstance(rows, list) or not all(isinstance(r, dict) and set(r) == {"path", "sha256"} and
                                             isinstance(r["path"], str) and isinstance(r["sha256"], str) and
                                             HEX64.match(r["sha256"]) for r in rows):
        problems.append(f"inputs: not a list of path/sha256 rows: {rows!r}")
    elif [r["path"] for r in rows] != sorted({r["path"] for r in rows}):
        problems.append(f"inputs: not sorted by path, or a path twice: {rows!r}")
    if not (g("resume") is None or isinstance(g("resume"), dict)):
        problems.append(f"resume: not an object or null: {g('resume')!r}")
    if mode == "inspection" and g("resume") is not None:
        problems.append(f"resume: an inspection object carries a resume answer: {g('resume')!r}")
    if not (g("checker") is None or isinstance(g("checker"), dict)):
        problems.append(f"checker: not an object or null: {g('checker')!r}")
    if not (g("report_bytes") is None or is_int(g("report_bytes"))):
        problems.append(f"report_bytes: not an int or null: {g('report_bytes')!r}")
    for k in ("slug", "stage"):
        if not isinstance(g(k), str):
            problems.append(f"{k}: not a string: {g(k)!r}")
    if "error" in want and not (isinstance(g("error"), str) and ": " in g("error")):
        problems.append(f"error: not '<token>: <detail>': {g('error')!r}")
    return problems


def assert_k13(obj, mode, extra=()):
    problems = k13_problems(obj, mode, extra)
    assert problems == [], (problems, obj)


def resume_answer_problems(obj, returncode, oracle, digest, rows, facts_before, facts_after, slug="acme",
                           stage="spec"):
    """The resume answer (claims 0.2 / 0.3) as '<field>: <detail>' problems (empty = holds): K13 exactly with mode
    resume-only; `resume` equal, whole, to ledger.py's answer on a copy of G taken right before the run; `skipped` =
    that answer's skip; `ok` = `skipped`; exit 0 in the object and in the process; status, row_id, checker and
    report_bytes None by identity; input_hash and inputs the test's own 0.1 digest and rows; slug and stage as given;
    the jsonl bytes, the gate count and the gate lines unchanged and ledger.db byte-identical (an absent db may
    appear)."""
    problems = k13_problems(obj, "resume-only")
    g = obj.get
    if not isinstance(oracle, dict):
        problems.append(f"oracle: ledger.py gave no resume answer: {oracle!r}")
        oracle = {}
    if g("resume") != oracle:
        problems.append(f"resume: want ledger.py's {oracle!r}, got {g('resume')!r}")
    if g("skipped") is not oracle.get("skip"):
        problems.append(f"skipped: want ledger.py's skip {oracle.get('skip')!r}, got {g('skipped')!r}")
    if g("ok") is not g("skipped"):
        problems.append(f"ok: want ok == skipped ({g('skipped')!r}), got {g('ok')!r}")
    if not (is_int(g("exit")) and g("exit") == 0 and returncode == 0):
        problems.append(f"exit: want 0 in the object and the process, got {g('exit')!r} and {returncode!r}")
    for k in ("status", "row_id", "checker", "report_bytes"):
        if g(k) is not None:
            problems.append(f"{k}: want None, got {g(k)!r}")
    if digest is None or g("input_hash") != digest:
        problems.append(f"input_hash: want the test's digest {digest!r}, got {g('input_hash')!r}")
    if g("inputs") != rows:
        problems.append(f"inputs: want the test's rows {rows!r}, got {g('inputs')!r}")
    if g("slug") != slug:
        problems.append(f"slug: want {slug!r}, got {g('slug')!r}")
    if g("stage") != stage:
        problems.append(f"stage: want {stage!r}, got {g('stage')!r}")
    return problems + ledger_change_problems(facts_before, facts_after)


def assert_no_ledger_change(m, why):
    problems = ledger_change_problems(m.facts_before, m.facts_after)
    assert problems == [], (why, problems)


def assert_one_more_row(m, i):
    want = (m.facts_before[1] + 1, m.facts_before[2] + 1)
    assert m.facts_after[1:3] == want, ("run", i, "did not add exactly one gate row", facts_text(m.facts_before),
                                        facts_text(m.facts_after))
    assert m.facts_after[0].startswith(m.facts_before[0]), ("run", i, "old ledger bytes rewritten")


def stage_and_inputs(flags):
    return flag_value(flags, "--stage"), flag_inputs(flags)


def equal_minus_id_at(a, b):
    drop = ("id", "at")
    return {k: v for k, v in a.items() if k not in drop} == {k: v for k, v in b.items() if k not in drop}


# ---- C-GATE-19 (i)-(l): nothing outside G/.truth/, no bytecode, .truth/ holds the ledger's files only -------------
def test_C_GATE_19_i_copied_driver_writes_no_bytecode_beside_itself(site):
    """@claim C-GATE-19 (i) — gate_phase.py and its sibling ledger.py copied byte for byte to tmp_path/scripts/ and
    the copy run on OK: a pass row lands, no __pycache__ and no .pyc/.pyo appear under scripts/ (its listing stays the
    two files, their bytes unchanged), `.truth/` holds the ledger's files only, and nothing else under tmp_path outside
    G/.truth/ moved. Today: GREEN (the driver sets sys.dont_write_bytecode before it imports ledger.py); teeth:
    M-bytecode, M8 and the others in the descriptor's mutation_note."""
    case = prepare(site, iso_case("C-GATE-19", "i_copy_run_ok"))
    exp, run = case["expect"], case["run"]
    dest = os.path.join(site.base, case["copy_to"])
    os.makedirs(dest)
    sources = {"gate_phase.py": SCRIPT, "ledger.py": os.path.join(os.path.dirname(os.path.abspath(SCRIPT)), "ledger.py")}
    for name in case["copy"]:
        shutil.copyfile(sources[name], os.path.join(dest, name))
    sums = {name: sha256_path(os.path.join(dest, name)) for name in case["copy"]}
    assert sums == {name: sha256_path(sources[name]) for name in case["copy"]}, "the copy is not byte for byte"
    copy = os.path.join(dest, "gate_phase.py")
    cmd = site.driver_cmd(run["flags"], checker=run["checker"], script=copy)
    m = measure(site, cmd, script=copy)
    obj = answer(m)
    assert (m.proc.returncode, obj.get("status")) == (exp["exit"], exp["status"]), (obj, stderr_text(m.proc)[-400:])
    assert exp["rows_added"] == 1
    assert_one_more_row(m, 1)
    bytecode = [os.path.relpath(os.path.join(d, n), dest) for d, subdirs, names in os.walk(dest)
                for n in subdirs + names if n == "__pycache__" or n.endswith((".pyc", ".pyo"))]
    assert bytecode == [], bytecode
    assert sorted(os.listdir(dest)) == exp["listing"], os.listdir(dest)
    assert {name: sha256_path(os.path.join(dest, name)) for name in case["copy"]} == sums, "a copied file changed"
    assert_truth_holds_ledger_files_only(site)
    assert_world_untouched(site, m)


def test_C_GATE_19_j_truth_holds_only_the_ledger_files(site):
    """@claim C-GATE-19 (j) — two OK --force runs: each lands a pass row, after each one `.truth/` lists nothing
    beyond ledger.jsonl, ledger.db, its journal and .gitignore (R-GATE-08), and nothing under tmp_path outside
    G/.truth/ moved. Today: GREEN; teeth: M-truth (a stray file in .truth/) and M8 (a file beside G)."""
    case = prepare(site, iso_case("C-GATE-19", "j_two_force_runs"))
    allowed = set(case["expect"]["truth_allowed"])
    assert allowed == LEDGER_FILES, sorted(allowed ^ LEDGER_FILES)
    for i, run in enumerate(case["runs"], 1):
        cmd = site.driver_cmd(run["flags"], checker=run["checker"])
        m = measure(site, cmd)
        obj = answer(m)
        assert (m.proc.returncode, obj.get("status")) == (0, run["status"]), (i, obj, stderr_text(m.proc)[-400:])
        assert_one_more_row(m, i)
        listing = set(os.listdir(site.path(".truth")))
        assert listing <= allowed, (i, sorted(listing - allowed))
        assert_truth_holds_ledger_files_only(site, allowed)
        assert_world_untouched(site, m)


@pytest.mark.parametrize("case", iso_params("C-GATE-19", "k_resume_only_fresh", "k2_resume_only_after_pass"))
def test_C_GATE_19_k_resume_only_touches_nothing_outside_truth(site, case):
    """@claim C-GATE-19 (k) — `--resume-only` on a fresh G and after an OK pass: nothing under tmp_path outside
    G/.truth/ appears, vanishes or changes, the launch cwd, HOME and XDG_CACHE_HOME stay empty, `.truth/` (when
    present) holds the ledger's files only, and stdout holds one K13 object (no `error`, no `pin`) with mode
    resume-only. Today: the tree half GREEN by accident (argparse refuses the unknown flag and touches nothing), the
    object half RED (stdout 0 bytes, exit 2)."""
    case = prepare(site, case)
    exp, run = case["expect"], case["run"]
    cmd = site.driver_cmd(run["flags"], checker=run["checker"])
    m = measure(site, cmd)
    assert_world_untouched(site, m)
    assert_truth_holds_ledger_files_only(site)
    obj = answer(m)
    assert_k13(obj, exp["mode"], exp["extra_keys"])


def test_C_GATE_19_l_pin_input_touches_nothing_outside_truth(site):
    """@claim C-GATE-19 (l) — OK --pin-input docs/specs/a.md with PINSPEC(PIN_OK) in place: nothing under tmp_path
    outside G/.truth/ moves (the spec and its pull record included: the driver reads them, never rewrites them),
    `.truth/` holds the ledger's files only, and stdout holds one K13 + `pin` object, mode checker, with the pass row
    landed. Today: the tree half GREEN by accident, the object half RED (argparse refuses --pin-input: stdout 0 bytes,
    exit 2)."""
    case = prepare(site, iso_case("C-GATE-19", "l_pin_input_pin_ok"))
    exp, run = case["expect"], case["run"]
    cmd = site.driver_cmd(run["flags"], checker=run["checker"])
    m = measure(site, cmd)
    assert {os.path.join("repo", PIN_SPEC), os.path.join("repo", PULL)} <= set(m.before), "PINSPEC not in place"
    assert_world_untouched(site, m)
    assert_truth_holds_ledger_files_only(site)
    obj = answer(m)
    assert (m.proc.returncode, obj.get("status")) == (exp["exit"], exp["status"]), obj
    assert m.facts_after[2] - m.facts_before[2] == exp["rows_added"] == m.facts_after[1] - m.facts_before[1], (
        facts_text(m.facts_before), facts_text(m.facts_after))
    assert_k13(obj, exp["mode"], exp["extra_keys"])


# ---- C-GATE-20 (c2), (f), (g): equal runs differ only in id/at ---------------------------------------------------------
def test_C_GATE_20_c2_inspection_twice_records_two_equal_rows(site):
    """@claim C-GATE-20 (c) — the same inspection pass twice, one command line run twice with no --force (revision 2:
    an inspection never resumes and refuses --force): two rows, ids 1 and 2, equal minus id/at in the jsonl and in
    sqlite; two objects equal minus row_id; resume null in both; mode inspection. Supersedes the locked pair
    c_inspection_then_force (removed from C-GATE-20.json this round). Today: RED, the second run skips (status null,
    skipped true, no row 2)."""
    case = prepare(site, iso_case("C-GATE-20", "c2_inspection_twice"))
    run = case["run"]
    cmd = site.driver_cmd(run["flags"], inspection=run["inspection"])  # writes the report file once, before run 1
    objs = []
    for i in range(1, case["expect"]["times"] + 1):
        m = measure(site, cmd)
        obj = answer(m)
        seen = (obj.get("status"), obj.get("skipped"), obj.get("row_id"), m.proc.returncode)
        assert seen == (run["status"], False, i, 0), ("run", i, "status/skipped/row_id/exit", seen, obj)
        assert_one_more_row(m, i)
        objs.append(obj)
    assert case["expect"]["times"] == 2 == len(objs)
    recs = [rec for _, rec in gate_records(site.repo)]
    assert [r["id"] for r in recs] == [1, 2] and strip_row(recs[0]) == strip_row(recs[1]), recs
    rows = sqlite_gate_rows(site.repo)
    assert [r["id"] for r in rows] == [1, 2] and equal_minus_id_at(rows[0], rows[1]), rows
    assert_stores_agree(site.repo)
    bare = [{k: v for k, v in o.items() if k != "row_id"} for o in objs]
    assert bare[0] == bare[1], objs
    assert objs[0]["resume"] is None and objs[1]["resume"] is None, (objs[0]["resume"], objs[1]["resume"])
    for o in objs:
        assert_k13(o, case["expect"]["mode"])


@pytest.mark.parametrize("case", iso_params("C-GATE-20", "f_resume_only_twice_after_pass",
                                            "f2_resume_only_twice_fresh"))
def test_C_GATE_20_f_resume_only_twice_gives_equal_answers_and_no_row(site, case):
    """@claim C-GATE-20 (f) — `--resume-only` twice on one ledger (one OK pass row; a fresh G): no row either time
    (jsonl bytes, gate count and gate lines equal; ledger.db byte-identical once it exists), each answer the resume answer of claims 0.2 against ledger.py's own
    resume on a copy taken right before it, and the two objects equal whole (a resume answer carries no wall-clock
    field). Today: RED (usage refusal, stdout 0 bytes; no row by accident)."""
    case = prepare(site, case)
    run = case["run"]
    stage, inputs = stage_and_inputs(run["flags"])
    objs = []
    for i in range(1, case["expect"]["times"] + 1):
        oracle = resume_on(take_copy(site), "acme", stage, inputs, site.repo)
        digest, rows = oracle_inputs(site.repo, inputs)
        cmd = site.driver_cmd(run["flags"], checker=run["checker"])
        m = measure(site, cmd)
        assert_no_ledger_change(m, f"resume-only run {i} changed the ledger")
        obj = answer(m)
        problems = resume_answer_problems(obj, m.proc.returncode, oracle, digest, rows, m.facts_before,
                                          m.facts_after, stage=stage)
        assert problems == [], (i, problems, obj)
        objs.append(obj)
    assert objs[0] == objs[1], objs


def test_C_GATE_20_g_pinned_force_runs_give_equal_rows_holding_the_pull(site):
    """@claim C-GATE-20 (g) — OK --force --pin-input docs/specs/a.md twice with PINSPEC(PIN_OK): two pass rows equal
    minus id/at in both stores, both `inputs` lists the four rows of the test's own 0.1 oracle (the two --input files,
    the spec and its pull record), the objects equal minus row_id, checker.seconds and resume, each K13 + `pin`, mode
    checker. Today: RED (argparse refuses --pin-input: stdout 0 bytes, exit 2)."""
    case = prepare(site, iso_case("C-GATE-20", "g_pinned_force_twice"))
    digest, rows = oracle_inputs(site.repo, case["expect"]["inputs"])
    assert rows is not None and [r["path"] for r in rows] == case["expect"]["inputs"], ("PINSPEC not in place", rows)
    objs = []
    for i, run in enumerate(case["runs"], 1):
        cmd = site.driver_cmd(run["flags"], checker=run["checker"])
        m = measure(site, cmd)
        obj = answer(m)
        seen = (obj.get("status"), obj.get("row_id"), m.proc.returncode)
        assert seen == (run["status"], i, 0), ("run", i, "status/row_id/exit", seen, obj)
        assert_one_more_row(m, i)
        objs.append(obj)
    recs = [rec for _, rec in gate_records(site.repo)]
    assert [r["id"] for r in recs] == [1, 2] and strip_row(recs[0]) == strip_row(recs[1]), recs
    for r in recs:
        assert json.loads(r["inputs"]) == rows and r["input_hash"] == digest, (r["inputs"], r["input_hash"], digest)
    sql = sqlite_gate_rows(site.repo)
    assert [r["id"] for r in sql] == [1, 2] and equal_minus_id_at(sql[0], sql[1]), sql
    assert_stores_agree(site.repo)
    assert core(objs[0]) == core(objs[1]), objs
    for o in objs:
        assert o["inputs"] == rows and o["input_hash"] == digest, (o["inputs"], o["input_hash"])
        assert_k13(o, case["expect"]["mode"], ("pin",))


# ---- C-GATE-21 (c), round 3: a resume answer adds nothing ---------------------------------------------------------------
@pytest.mark.parametrize("case", iso_params("C-GATE-21", "c_r3_two_lines_latest_fail", "c_r3_two_lines_bad1_ok",
                                            "c_r3_four_lines"))
def test_C_GATE_21_c_r3_resume_only_answer_leaves_the_ledger_bytes_equal(site, case):
    """@claim C-GATE-21 (c) — round 3: a `--resume-only` answer against a two-line ledger adds +0 lines, leaves the
    jsonl bytes, the gate count and the ledger.db bytes equal and prints the K13 resume answer with `skipped: false`
    (c_r3_two_lines_latest_fail: OK then BAD1 --force, latest gate 2 failed). The same holds on the two-line ledger the
    locked (c) test builds (c_r3_two_lines_bad1_ok: BAD1 then OK), except that ledger.py answers skip true there
    (latest gate 2 passed on these inputs) and the resume-answer rule of claims 0.2 pins `skipped` to that answer, so
    the case asserts the oracle's true, not the claim text's false (named in the descriptor's `note`); and on the
    four-line ledger of (a) (c_r3_four_lines, latest gate 4 failed). Today: RED (usage refusal, stdout 0 bytes; the
    bytes stay equal by accident)."""
    case = prepare(site, case)
    exp, run = case["expect"], case["run"]
    stage, inputs = stage_and_inputs(run["flags"])
    oracle = resume_on(take_copy(site), "acme", stage, inputs, site.repo)
    seen = (oracle["skip"], oracle["reason"], oracle.get("gate_id"))
    assert seen == (exp["oracle_skip"], exp["oracle_reason"], exp["oracle_gate_id"]), ("ledger.py's answer", oracle)
    digest, rows = oracle_inputs(site.repo, inputs)
    cmd = site.driver_cmd(run["flags"], checker=run["checker"])
    m = measure(site, cmd)
    assert m.facts_before[0].count(b"\n") == exp["lines"] == m.facts_before[1] == m.facts_before[2], facts_text(
        m.facts_before)
    assert_no_ledger_change(m, "a resume-only answer changed the ledger")
    obj = answer(m)
    problems = resume_answer_problems(obj, m.proc.returncode, oracle, digest, rows, m.facts_before, m.facts_after,
                                      stage=stage)
    assert problems == [], (problems, obj)
    assert obj["skipped"] is exp["oracle_skip"], obj


# ---- C-GATE-22 (f), round 3: the slug keys the resume answer ----------------------------------------------------------
def test_C_GATE_22_f_r3_resume_only_for_another_slug_answers_no_gate_yet(site):
    """@claim C-GATE-22 (f) — round 3: after `--slug acme` OK lands a pass on stage spec and these bytes,
    `--resume-only --slug beta` on the same stage and bytes answers skipped false with resume.reason `no gate yet`
    (ledger.py's answer for beta; for acme it says skip true, so a driver that drops the slug reads red), adds no
    row, and leaves the launch cwd, HOME, XDG_CACHE_HOME and everything under tmp_path outside G/.truth/ as they
    were. Today: RED (usage refusal, stdout 0 bytes)."""
    case = prepare(site, iso_case("C-GATE-22", "f_r3_beta_after_acme"))
    exp, run = case["expect"], case["run"]
    stage, inputs = stage_and_inputs(run["flags"])
    mine = resume_on(take_copy(site), run["slug"], stage, inputs, site.repo)
    other = resume_on(take_copy(site), exp["other_slug"], stage, inputs, site.repo)
    assert (mine["skip"], mine["reason"]) == (exp["oracle_skip"], exp["oracle_reason"]) and "gate_id" not in mine, mine
    assert (other["skip"], other["reason"]) == (exp["other_oracle_skip"], exp["other_oracle_reason"]), other
    digest, rows = oracle_inputs(site.repo, inputs)
    cmd = site.driver_cmd(run["flags"], checker=run["checker"], slug=run["slug"])
    m = measure(site, cmd)
    assert_no_ledger_change(m, "a resume-only answer for another slug changed the ledger")
    assert_world_untouched(site, m)
    obj = answer(m)
    problems = resume_answer_problems(obj, m.proc.returncode, mine, digest, rows, m.facts_before, m.facts_after,
                                      slug=run["slug"], stage=stage)
    assert problems == [], (problems, obj)
    assert obj["skipped"] is False and obj["resume"]["reason"] == "no gate yet", obj


# ---- C-GATE-23 (f): a resume answer is never a verdict ------------------------------------------------------------------
def test_C_GATE_23_f_resume_only_on_fresh_repo_is_no_verdict(site):
    """@claim C-GATE-23 (f) — `--resume-only` on a fresh G (no .truth/): status None and row_id None by identity,
    skipped False, ok False (Q16), exit 0 in the object and the process, zero gate rows (absent db or jsonl read as 0),
    resume = ledger.py's `no gate yet` answer with no gate_id. Today: RED (usage refusal, stdout 0 bytes)."""
    case = prepare(site, iso_case("C-GATE-23", "f_resume_only_fresh"))
    exp, run = case["expect"], case["run"]
    stage, inputs = stage_and_inputs(run["flags"])
    assert not os.path.lexists(site.path(".truth")), "G is not fresh"
    digest, rows = oracle_inputs(site.repo, inputs)
    oracle = resume_on(take_copy(site), "acme", stage, inputs, site.repo)
    assert oracle == {"skip": exp["oracle_skip"], "reason": exp["oracle_reason"], "input_hash": digest}, oracle
    cmd = site.driver_cmd(run["flags"], checker=run["checker"])
    m = measure(site, cmd)
    assert m.facts_before[:3] == m.facts_after[:3] == (b"", 0, 0), (facts_text(m.facts_before),
                                                                  facts_text(m.facts_after))
    obj = answer(m)
    assert obj.get("status") is None and obj.get("row_id") is None, obj
    assert obj.get("skipped") is False and obj.get("ok") is False, obj
    assert is_int(obj.get("exit")) and obj["exit"] == 0 == m.proc.returncode, (obj.get("exit"), m.proc.returncode)
    problems = resume_answer_problems(obj, m.proc.returncode, oracle, digest, rows, m.facts_before, m.facts_after,
                                      stage=stage)
    assert problems == [], (problems, obj)


def test_C_GATE_23_f_self_check_resume_answer_predicate_refuses_fakes(site):
    """@claim C-GATE-23 (f) — GREEN-TODAY: ledger.py oracle only. The predicate the resume-only cases above lean on
    passes the one object the claims allow on a fresh G (built here from ledger.py's own answer on a copy of G and the
    test's own 0.1 digest), lets an absent ledger.db appear, and names the expected field for every fake in the
    descriptor (ok true on a miss, status "pass" or "", a row id, resume null or altered, an `error` or `pin` key,
    exit 1 or false, a written row, a changed or removed ledger.db, inputs reversed or badly hashed, another slug or
    stage, ...), so a driver that fakes any one of them reads red. Sits beside the driver case above; its own teeth are
    the helper faults H1 and H2 in the descriptor's mutation_note."""
    case = iso_case("C-GATE-23", "self_check_fakes")
    oracle = resume_on(take_copy(site), "acme", "spec", DEFAULT_INPUTS, site.repo)
    digest, rows = oracle_inputs(site.repo, DEFAULT_INPUTS)
    assert oracle == {"skip": False, "reason": "no gate yet", "input_hash": digest}, oracle
    good = {"ok": False, "exit": 0, "slug": "acme", "stage": "spec", "mode": "resume-only", "skipped": False,
            "status": None, "row_id": None, "input_hash": digest, "inputs": rows, "checker": None,
            "resume": dict(oracle), "report_bytes": None}
    none, db0, db1 = (b"", 0, 0, None), (b"", 0, 0, "0" * 64), (b"", 0, 0, "1" * 64)
    assert set(good) == K13
    assert resume_answer_problems(good, 0, oracle, digest, rows, none, none) == []
    # claims 0.2 / 0.4: an absent ledger.db may appear on a fresh G; one that existed stays byte-identical
    assert resume_answer_problems(good, 0, oracle, digest, rows, none, db1) == []
    assert resume_answer_problems(good, 0, oracle, digest, rows, db0, db0) == []
    ledgers = {"row_written": (none, (b'{"op": "gate"}\n', 1, 1, None)), "db_changed": (db0, db1),
               "db_removed": (db0, none)}
    assert len(case["fakes"]) >= 20 and len({f["name"] for f in case["fakes"]}) == len(case["fakes"])
    misses = []
    for fake in case["fakes"]:
        obj = json.loads(json.dumps(good))
        for k in fake.get("drop", []):
            del obj[k]
        obj.update(fake.get("set", {}))
        if "resume_reason" in fake:
            obj["resume"]["reason"] = fake["resume_reason"]
        if fake.get("reverse_inputs"):
            obj["inputs"] = obj["inputs"][::-1]
        before, after = ledgers[fake["ledger"]] if "ledger" in fake else (none, none)
        problems = resume_answer_problems(obj, fake.get("returncode", 0), oracle, digest, rows, before, after)
        if fake["problem"] not in {p.split(":", 1)[0] for p in problems}:
            misses.append((fake["name"], fake["problem"], problems))
    assert misses == [], misses
