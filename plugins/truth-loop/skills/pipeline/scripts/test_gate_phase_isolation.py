"""Isolation lane, round 3 (gate-phase spec revision 2): driver tests for C-GATE-19, C-GATE-20, C-GATE-21,
C-GATE-22 and C-GATE-23 that the locked test file cannot express.

Claims: docs/specs/gate-phase-claims.md, the round-3 B_f lines of those five claims: (i)-(o) of C-GATE-19, (c2), (f)
and (g) of C-GATE-20, the resume-only line of C-GATE-21 (c), (f), (g) and (h) of C-GATE-22 and (f) of C-GATE-23.
Each test names its claim in the test name and carries an `@claim` tag in its docstring. The cases live in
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
oracle copy are built BEFORE the first snapshot. `measure` ages every file in that walk to one fixed past mtime first
(PAST_NS) and checks the aging took, so a driver that touches a file or writes the same bytes back moves `mtime_ns`
even on a coarse clock. The report file (m) and the checker script (n) of R-GATE-08 sit in that walk like any other
file; (o) reads `.truth/` after each of nine ways a run can end.

Today (driver at revision 1): argparse refuses `--resume-only` and `--pin-input` (usage on stderr, stdout 0 bytes,
exit 2), the driver still resumes an inspection (the second identical inspection skips) and no object carries `mode`;
those cases read RED and their trees stay equal by accident; so does the colon-stage case of C-GATE-22 (g), which
the revision-1 stage pattern refuses. GREEN today: C-GATE-19 (i), (j), (m), (n) and (o) and the self-check of the
resume-answer predicate; their teeth are the mutants in each descriptor's `mutation_note` (GATE_PHASE_SCRIPT pointed at
a driver copy named gate_phase.py with ledger.py beside it, as in test_gate_phase.py).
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
    DEFAULT_INPUTS, FIX, HEX64, SCRIPT, assert_stores_agree, core, expect_values, flag_inputs, flag_value, gate_records,
    jsonl_bytes, oracle_inputs, parse_one_object, plugin_ledger_untouched, resume_on, sha256_bytes, sha256_path, site,
    sqlite_gate_count, sqlite_gate_rows, stderr_text, strip_row, take_copy, write_file)

__all__ = ["site", "plugin_ledger_untouched"]  # re-exported pytest fixtures

# claims 0.3: K13 = the round-1 twelve + `mode` (revision 2); `error` and `pin` are the only additions a run may make
K13 = frozenset({"ok", "exit", "slug", "stage", "mode", "skipped", "status", "row_id", "input_hash", "inputs",
                 "checker", "resume", "report_bytes"})
MODES = ("checker", "inspection", "resume-only")
# claims 0.4 / R-GATE-08's pass/fail line: what `.truth/` may hold once the driver process has exited. The SQLite
# journal lives only while a transaction stays open, so a `ledger.db-journal` left behind reads red (the spec's
# "plus its journal while open" covers the run itself, not the listing after it)
LEDGER_FILES = frozenset({"ledger.jsonl", "ledger.db", ".gitignore"})
# C-GATE-19 Check: every file under tmp_path outside G/.truth/ gets this atime and mtime before a run (whole seconds,
# so every filesystem keeps it exactly), so a driver that touches a file or writes its bytes back moves `mtime_ns`
PAST_NS = 1_000_000_000 * 10**9
# C-GATE-19 (m): a report file with the bytes a text pass would damage: CRLF, trailing blanks, bytes that are no UTF-8
# (the spec reads the report as UTF-8 with replacement, so the driver must take them), no final newline
REPORT_RAW = b"reasons: it holds  \r\nsecond line\t\r\n\xff\xfe not UTF-8, and no final newline"
REPORT_MODE = 0o640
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


def jsonl_stat(repo):
    """(inode, mtime_ns) of `.truth/ledger.jsonl` when it is a regular file, else None. The bytes alone cannot show a
    driver that opens the audit trail with "w" and writes the same bytes back; the inode and the mtime can."""
    path = os.path.join(repo, ".truth", "ledger.jsonl")
    if os.path.islink(path) or not os.path.isfile(path):
        return None
    st = os.stat(path)
    return (st.st_ino, st.st_mtime_ns)


def ledger_facts(repo):
    """(jsonl bytes, sqlite gate count, jsonl gate lines, ledger.db sha256 or None, jsonl_stat or None); an absent jsonl
    reads b"" and an absent db or gate table 0 (claims 0.2)."""
    db = os.path.join(repo, ".truth", "ledger.db")
    return (jsonl_bytes(repo) or b"", sqlite_gate_count(repo) or 0, len(gate_records(repo)),
            sha256_path(db) if os.path.isfile(db) else None, jsonl_stat(repo))


def facts_text(f):
    return {"jsonl_bytes": len(f[0]), "gate_count": f[1], "gate_lines": f[2], "db": f[3] and f[3][:12],
            "jsonl_stat": f[4]}


def ledger_change_problems(before, after):
    """Claims 0.2 for a run that writes nothing: the jsonl bytes, the gate count and the gate lines equal, the ledger
    files byte-identical, and an existing ledger.jsonl neither rewritten nor touched (same inode, same mtime_ns, the
    mtime aged by `measure`); only an absent ledger.db may appear (0.4: opening a Ledger creates `.truth/`)."""
    problems = []
    if after[:3] != before[:3]:
        problems.append(f"ledger: changed {facts_text(before)} -> {facts_text(after)}")
    if before[3] is not None and after[3] != before[3]:
        problems.append(f"ledger: ledger.db bytes changed {facts_text(before)} -> {facts_text(after)}")
    if before[4] is not None and after[4] != before[4]:
        problems.append(f"ledger: ledger.jsonl rewritten or touched (inode, mtime_ns) {before[4]} -> {after[4]}")
    return problems


class Measured:
    """One driver run and everything the test read around it."""

    def __init__(self, proc, before, after, facts_before, facts_after):
        self.proc, self.before, self.after = proc, before, after
        self.facts_before, self.facts_after = facts_before, facts_after


def age_files(site):
    """Set atime and mtime of every regular file under tmp_path outside G/.truth/, and of an existing regular
    `.truth/ledger.jsonl`, to PAST_NS (C-GATE-19 Check), so a driver that touches a file, or writes the same bytes back,
    shows as a moved `mtime_ns` on any filesystem, a coarse clock included. A run that appends legitimately moves the
    jsonl's mtime and no check reads it there. `measure` calls it before its first walk.
    Re-pinned by the round-5 retire commit (claims round-4 row `assert_k13`): a file whose mtime already reads PAST_NS
    is left alone, since os.utime moves the change time and the KS `input_stamp` of a resume-only or inspection answer
    reads the inputs' change times (claims 0.7 STAMP); every other file is aged as before, so a file the driver
    touched since the last aging is aged again and the next walk still shows any touch."""
    skip = os.path.join(site.repo, ".truth")
    for d, subdirs, names in os.walk(site.base):
        subdirs[:] = [x for x in subdirs if os.path.join(d, x) != skip]
        for n in names:
            full = os.path.join(d, n)
            if not os.path.islink(full) and os.stat(full).st_mtime_ns != PAST_NS:
                os.utime(full, ns=(PAST_NS, PAST_NS))
    jsonl = os.path.join(skip, "ledger.jsonl")
    if os.path.isfile(jsonl) and not os.path.islink(jsonl) and os.stat(jsonl).st_mtime_ns != PAST_NS:
        os.utime(jsonl, ns=(PAST_NS, PAST_NS))


def assert_aged(before):
    """The aging took: every regular file of the first walk carries PAST_NS (a filesystem that rounds it would make
    the mtime half of every world diff blind)."""
    off = sorted(k for k, v in before.items() if v[0] == "file" and v[3] != PAST_NS)
    assert off == [], ("the filesystem did not keep the aged mtime", off[:5])


def measure(site, cmd, script=None):
    """Run one built command between two world walks and two ledger readings. Build the command (it writes the
    inspection report files) and take every oracle copy before calling this; every file outside G/.truth/ gets the
    aged mtime first."""
    age_files(site)
    before, facts_before = world(site), ledger_facts(site.repo)
    assert_aged(before)
    assert facts_before[4] is None or facts_before[4][1] == PAST_NS, ("the filesystem did not keep the aged mtime of "
                                                                      "ledger.jsonl", facts_before[4])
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
    ledger.jsonl, ledger.db and .gitignore, the three the spec's pass/fail line names, taken after the driver process
    exited (claims 0.4: an absent .truth/ may stay absent)."""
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
    # Retire commit (round 5), claims round-4 row `assert_k13`: KS of claims 0.7 adds `input_stamp` to every
    # resume-only and inspection object (R-GATE-05), a digest exactly when `input_hash` is one, null exactly when not.
    want = K13 | set(extra) | ({"input_stamp"} if mode in ("inspection", "resume-only") else set())
    g = obj.get
    problems = []
    if "input_stamp" in want and "input_stamp" in obj:
        st = g("input_stamp")
        if (st is None) is not (g("input_hash") is None) or not (st is None or (isinstance(st, str) and
                                                                                 HEX64.match(st))):
            problems.append(f"input_stamp: not a digest beside a digest or null beside null: {st!r}")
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
    beyond ledger.jsonl, ledger.db and .gitignore (R-GATE-08's pass/fail line; the journal of a closed run has gone
    with the process), and nothing under tmp_path outside G/.truth/ moved. Today: GREEN; teeth: M-truth (a stray file
    in .truth/), the journal left behind and M8 (a file beside G)."""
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


def write_report(site, name, data):
    """A report file for the driver to read and leave alone: the raw bytes `data` under tmp_path/insp/, mode REPORT_MODE
    (off the 0644 default, so a chmod shows too)."""
    path = os.path.join(site.insp, name)
    with open(path, "wb") as f:
        f.write(data)
    os.chmod(path, REPORT_MODE)
    return path


def assert_outcome(m, exp, why):
    """The exit code, the status (and the `error` token) a descriptor's `expect` names, and the row count: one more
    gate row with the old jsonl bytes a prefix, or none with the ledger as it was. A GREEN-today case reads no key set
    and no `mode` (the object contract belongs to the C-GATE-12 tests); `stdout_empty` names a usage refusal."""
    assert m.proc.returncode == exp["exit"], (why, m.proc.returncode, stderr_text(m.proc)[-300:])
    if exp.get("stdout_empty"):
        assert m.proc.stdout == b"", (why, m.proc.stdout[:200])
    else:
        obj = answer(m)
        assert obj.get("status") == exp["status"], (why, obj)
        if exp.get("error_prefix"):
            assert isinstance(obj.get("error"), str) and obj["error"].startswith(exp["error_prefix"]), (why, obj)
    assert exp["rows_added"] in (0, 1), exp
    if exp["rows_added"] == 1:
        assert_one_more_row(m, 1)
    else:
        assert_no_ledger_change(m, why)


# Retire commit (round 5): m1_inspection_pass_report_file and m2_inspection_fail_report_file leave this list (claims
# round-4 row `inspection_flags`, round-5 row `test_C_GATE_19_r4_carry_m_...`, R-GATE-07 K-7: their report states no
# verdict, so revision 9 lands no row on it); both run on, the report stated, in
# test_gate_phase_r5_fault.py::test_C_GATE_19_r5_carry_m_report_file_reads_equal_after_each_run. m3 and m4 stay:
# same_model stops each before the report is read.
@pytest.mark.parametrize("case", iso_params("C-GATE-19", "m3_same_model_report_file", "m4_same_model_after_pass"))
def test_C_GATE_19_m_inspection_leaves_the_report_file_alone(site, case):
    """@claim C-GATE-19 (m) — R-GATE-08 "never touches ... the report file": an inspection pass, an inspection fail and
    a same_model refusal, each reading a report file of damageable bytes (CRLF, trailing blanks, bytes that are no UTF-8,
    no final newline) with mode 0640 and an aged mtime: afterwards that file still exists with the same bytes, mode and
    mtime_ns, nothing else under tmp_path outside G/.truth/ moved, and `.truth/` lists the ledger's three files at most.
    Today: GREEN; teeth: M-report (the file rewritten, touched, chmodded or deleted after the row), M-norm (its text
    normalized and written back), M8 and the .truth/ file in the descriptor's mutation_note."""
    case = prepare(site, case)
    exp, run, insp = case["expect"], case["run"], case["inspection"]
    data = bytes.fromhex(case["report_hex"])
    assert data == REPORT_RAW, "the descriptor's report bytes drifted from REPORT_RAW"
    report = write_report(site, case["report_name"], data)
    # re-pinned by the round-5 retire commit (claims round-4 row `inspection_flags`, R-GATE-01 (j)): the six flags, the
    # two --expect-* values those of the inputs on disk once aged (measure's own aging leaves an aged file alone)
    age_files(site)
    flags = list(run["flags"]) + ["--inspection", "--model", insp["model"], "--independent-of", insp["independent_of"],
                                  "--status", insp["status"], "--report-file", report]
    h, s = expect_values(site.repo, flag_inputs(run["flags"]))
    flags += ["--expect-input-hash", h, "--expect-input-stamp", s]
    m = measure(site, site.driver_cmd(flags))
    rel = os.path.relpath(report, site.base)
    assert m.before.get(rel) == ("file", sha256_bytes(data), REPORT_MODE, PAST_NS), ("report file not in place",
                                                                                      m.before.get(rel))
    assert_world_untouched(site, m)
    with open(report, "rb") as f:
        assert f.read() == data, "the report file's bytes changed"
    assert_truth_holds_ledger_files_only(site)
    assert_outcome(m, exp, case["name"])


@pytest.mark.parametrize("case", iso_params("C-GATE-19", "n1_checker_file_outside_repo",
                                            "n2_checker_file_inside_repo"))
def test_C_GATE_19_n_checker_script_file_stays_as_it_was(site, case):
    """@claim C-GATE-19 (n) — R-GATE-08 "never touches ... the checker": a checker that sits as a script file (outside G,
    then inside G) and runs as `python3 <file>` leaves the file's bytes, mode and mtime_ns as they were, a pass row lands,
    nothing else under tmp_path outside G/.truth/ moved. Today: GREEN; teeth: M-checker (the script touched, chmodded or
    rewritten after the run) in the descriptor's mutation_note."""
    case = prepare(site, case)
    exp, run = case["expect"], case["run"]
    m = measure(site, site.driver_cmd(run["flags"], checker=run["checker"]))
    seen = m.before.get(case["script"])
    assert seen is not None and seen[0] == "file" and seen[2:] == (int(case["script_mode"], 8), PAST_NS), (
        "the checker script is not in place", seen)
    assert run["checker"][-1] == os.path.join(site.base, case["script"]), ("the checker argv names another file",
                                                                         run["checker"], case["script"])
    assert_world_untouched(site, m)
    assert_truth_holds_ledger_files_only(site)
    assert_outcome(m, exp, case["name"])


OUTCOMES = ("o1_ok", "o2_bad1", "o3_timeout", "o4_cannot_start", "o5_skip", "o6_usage_refusal", "o7_input_missing",
            "o8_ledger_unwritable", "o9_report_unreadable", "o6b_usage_refusal_after_pass",
            "o7b_input_missing_after_pass", "o9b_report_unreadable_after_pass")


@pytest.mark.parametrize("case", iso_params("C-GATE-19", *OUTCOMES))
def test_C_GATE_19_o_every_outcome_leaves_truth_holding_the_ledger_files_only(site, case):
    """@claim C-GATE-19 (o) — R-GATE-08's pass/fail line for each way a run can end: after a pass, a fail, a timeout, a
    checker that cannot start, a skip, a usage refusal, an input_missing error, a ledger_unwritable error and a
    report_unreadable error, `.truth/` (when it exists) lists ledger.jsonl, ledger.db and .gitignore at most (a usage
    refusal creates none), nothing else under tmp_path outside G/.truth/ moved, the launch cwd, HOME and XDG_CACHE_HOME
    stay empty, and the outcome is the one the descriptor names (exit, status, error token, row count). The
    pass-only (j) never looked at the other eight endings. Today: GREEN; teeth: M-truth-fail, M-truth-timeout,
    M-truth-skip, M-truth-error (a stray file written on that path only) in the descriptor's mutation_note."""
    case = prepare(site, case)
    exp, run = case["expect"], case["run"]
    cmd = site.driver_cmd(run["flags"], checker=run.get("checker"), inspection=run.get("inspection"))
    m = measure(site, cmd)
    assert_world_untouched(site, m)
    assert_truth_holds_ledger_files_only(site)
    if exp.get("truth_absent"):
        assert not os.path.lexists(site.path(".truth")), "a usage refusal created .truth/"
    assert_outcome(m, exp, case["name"])


# ---- C-GATE-20 (c2), (f), (g): equal runs differ only in id/at ---------------------------------------------------------
# test_C_GATE_20_c2_inspection_twice_records_two_equal_rows left in the round-5 retire commit (claims round-4 row
# `inspection_flags`: a four-flag line; round-5 row `test_C_GATE_20_r4_carry_c2_...`, R-GATE-07 K-7: its report states no
# verdict). `c2_inspection_twice` of C-GATE-20.isolation.json runs on in
# test_gate_phase_r5_fault.py::test_C_GATE_20_r5_carry_c2_inspection_twice_with_a_stating_report.


@pytest.mark.parametrize("case", iso_params("C-GATE-20", "f_resume_only_twice_after_pass",
                                            "f2_resume_only_twice_fresh"))
def test_C_GATE_20_f_resume_only_twice_gives_equal_answers_and_no_row(site, case):
    """@claim C-GATE-20 (f) — `--resume-only` twice on one ledger (one OK pass row; a fresh G): no row either time
    (jsonl bytes, gate count and gate lines equal; ledger.db byte-identical once it exists), each answer the resume
    answer of claims 0.2 against ledger.py's own resume on a copy taken right before it, and the two objects equal
    whole (a resume answer carries no wall-clock field). Today: RED (usage refusal, stdout 0 bytes; no row by accident)."""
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
def resume_only_asks_another_key(site, case):
    """One `--resume-only` question whose key (slug, stage) differs from every pass the ledger holds: the descriptor's
    `pre_runs` land those passes; ledger.py's answers on copies of G (for the asked key, and for each key that holds a
    pass: `other_slug` with `other_stage`, or with each of `other_stages`) fix what the driver must print: `resume`
    equal to the asked key's answer (`no gate yet`), skipped false, no row, the jsonl untouched, nothing under tmp_path
    outside G/.truth/ moved, the launch cwd, HOME and XDG_CACHE_HOME empty."""
    case = prepare(site, case)
    exp, run = case["expect"], case["run"]
    stage, inputs = stage_and_inputs(run["flags"])
    mine = resume_on(take_copy(site), run["slug"], stage, inputs, site.repo)
    assert (mine["skip"], mine["reason"]) == (exp["oracle_skip"], exp["oracle_reason"]) and "gate_id" not in mine, mine
    for held in exp.get("other_stages") or [exp.get("other_stage", stage)]:
        other = resume_on(take_copy(site), exp["other_slug"], held, inputs, site.repo)
        assert (other["skip"], other["reason"]) == (exp["other_oracle_skip"], exp["other_oracle_reason"]), (held, other)
    digest, rows = oracle_inputs(site.repo, inputs)
    cmd = site.driver_cmd(run["flags"], checker=run["checker"], slug=run["slug"])
    m = measure(site, cmd)
    assert_no_ledger_change(m, "a resume-only answer for another key changed the ledger")
    assert_world_untouched(site, m)
    obj = answer(m)
    problems = resume_answer_problems(obj, m.proc.returncode, mine, digest, rows, m.facts_before, m.facts_after,
                                      slug=run["slug"], stage=stage)
    assert problems == [], (problems, obj)
    assert obj["skipped"] is False and obj["resume"]["reason"] == "no gate yet", obj


def test_C_GATE_22_f_r3_resume_only_for_another_slug_answers_no_gate_yet(site):
    """@claim C-GATE-22 (f) — round 3: after `--slug acme` OK lands a pass on stage spec and these bytes,
    `--resume-only --slug beta` on the same stage and bytes answers skipped false with resume.reason `no gate yet`
    (ledger.py's answer for beta; for acme it says skip true, so a driver that drops the slug reads red), adds no
    row, and leaves the launch cwd, HOME, XDG_CACHE_HOME and everything under tmp_path outside G/.truth/ as they
    were. Today: RED (usage refusal, stdout 0 bytes)."""
    resume_only_asks_another_key(site, iso_case("C-GATE-22", "f_r3_beta_after_acme"))


@pytest.mark.parametrize("case", iso_params("C-GATE-22", "h_resume_only_other_stage", "h2_resume_only_colon_stage"))
def test_C_GATE_22_h_resume_only_keys_by_the_whole_stage_it_names(site, case):
    """@claim C-GATE-22 (h) — round 3, the stage half of (f): after `--slug acme` OK lands a pass on one stage and
    these bytes, `--resume-only --slug acme` on another stage (`design` after `spec`; `infra:runner-a` after both the
    bare `infra` and the dashed `infra-runner-a`) answers skipped false with resume.reason `no gate yet`, equal whole to
    ledger.py's answer for that stage (for each stage that holds a pass it says skip true, so a driver that answers a
    fixed stage, drops the stage, cuts it at the colon or maps the colon to a dash reads red), adds no row, and leaves
    everything under tmp_path outside G/.truth/ as it was.
    The checker-mode half of the stage key sits in (g). Today: RED (usage refusal, stdout 0 bytes)."""
    resume_only_asks_another_key(site, case)


@pytest.mark.parametrize("case", iso_params("C-GATE-22", "g_colon_stage_keys"))
def test_C_GATE_22_g_colon_stage_names_key_the_resume_answer_whole(site, case):
    """@claim C-GATE-22 (g) — R-GATE-02 admits `infra:runner-a`; the stage the ledger keys on stays that whole string.
    Six OK runs on one slug and one set of bytes, in order: `infra:runner-a` runs, `infra:runner-a` again skips,
    `infra:runner-b` runs (a driver that keys on the part before the colon skips it), `infra-runner-a` runs (a
    driver that maps the colon to a dash skips it), `infra` runs (the bare prefix is another stage), `infra:runner-a`
    skips again. Per step: the driver's `resume` equals ledger.py's answer on a copy of G taken right before it, the
    `stage` echo is the whole string, a run lands exactly one row (exit 0, pass, skipped false) carrying the whole
    stage and the slug in the jsonl and in the sqlite index, a skip none (exit 0, status None, row_id None, skipped
    true), the sentinel holds one line per run so far, and nothing under tmp_path outside G/.truth/ and the sentinel
    moved. Afterwards the jsonl and the sqlite index list the ran stages whole, in order. Today: RED (the revision-1
    pattern refuses the colon: usage refusal, exit 2, stdout 0 bytes); the colon itself belongs to C-GATE-01, the
    keying to this claim."""
    case = prepare(site, case)
    checker, base, runs, ran = case["checker"], case["base_flags"], 0, []
    for i, step in enumerate(case["steps"], 1):
        stage, want_skip = step["stage"], step["expect"] == "skip"
        assert step["expect"] in ("ran", "skip"), step
        flags = ["--stage", stage] + list(base)
        oracle = resume_on(take_copy(site), "acme", stage, flag_inputs(flags), site.repo)
        assert isinstance(oracle, dict) and oracle.get("skip") is want_skip, ("ledger.py's own answer", i, stage, oracle)
        m = measure(site, site.driver_cmd(flags, checker=checker))
        obj = answer(m)
        assert obj.get("stage") == stage, ("step", i, "stage echo", obj.get("stage"), stage)
        assert obj.get("resume") == oracle, ("step", i, stage, "resume differs from ledger.py's answer", obj.get("resume"),
                                             oracle)
        assert obj.get("skipped") is want_skip, ("step", i, stage, obj)
        if want_skip:
            assert (m.proc.returncode, obj.get("status"), obj.get("row_id")) == (0, None, None), (i, stage, obj)
            assert_no_ledger_change(m, f"step {i}: a skip changed the ledger")
        else:
            assert (m.proc.returncode, obj.get("status")) == (0, "pass"), (i, stage, obj, stderr_text(m.proc)[-300:])
            assert_one_more_row(m, i)
            runs += 1
            ran.append(stage)
            last, indexed = gate_records(site.repo)[-1][1], sqlite_gate_rows(site.repo)[-1]
            assert (last.get("slug"), last.get("stage")) == ("acme", stage), (
                "step", i, "the new jsonl row carries another key", last.get("slug"), last.get("stage"))
            assert (indexed["slug"], indexed["stage"]) == ("acme", stage), (
                "step", i, "the new sqlite row carries another key", indexed["slug"], indexed["stage"])
        with open(site.sentinel, "rb") as f:
            lines = f.read().count(b"\n")
        assert lines == runs, ("step", i, stage, "the checker ran", lines, "times, want", runs)
        moved = [d for d in world_diff(m.before, m.after) if d[0] != os.path.join("repo", "hit")]
        assert moved == [], ("step", i, moved)
    assert ran == case["ran_stages"], (ran, case["ran_stages"])
    assert [rec.get("stage") for _, rec in gate_records(site.repo)] == ran, "jsonl gate lines: stages differ"
    assert [row["stage"] for row in sqlite_gate_rows(site.repo)] == ran, "sqlite gate rows: stages differ"
    assert {rec.get("slug") for _, rec in gate_records(site.repo)} == {"acme"}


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
    exit 1 or false, a written row, a changed or removed ledger.db, a ledger.jsonl touched or replaced with the
    same bytes, inputs reversed or badly hashed, another slug or stage, ...), so a driver that fakes any one of them
    reads red. Sits beside the driver case above; its own teeth are the helper faults H1 to H3 in the descriptor's
    mutation_note."""
    case = iso_case("C-GATE-23", "self_check_fakes")
    oracle = resume_on(take_copy(site), "acme", "spec", DEFAULT_INPUTS, site.repo)
    digest, rows = oracle_inputs(site.repo, DEFAULT_INPUTS)
    assert oracle == {"skip": False, "reason": "no gate yet", "input_hash": digest}, oracle
    good = {"ok": False, "exit": 0, "slug": "acme", "stage": "spec", "mode": "resume-only", "skipped": False,
            "status": None, "row_id": None, "input_hash": digest, "inputs": rows, "checker": None,
            "resume": dict(oracle), "report_bytes": None, "input_stamp": "e" * 64}  # KS (round-5 retire commit)
    none, db0, db1 = (b"", 0, 0, None, None), (b"", 0, 0, "0" * 64, None), (b"", 0, 0, "1" * 64, None)
    line = b'{"op": "gate"}\n'
    kept = (line, 1, 1, None, (7, PAST_NS))
    touched, replaced = (line, 1, 1, None, (7, PAST_NS + 1)), (line, 1, 1, None, (8, PAST_NS))
    assert set(good) == K13 | {"input_stamp"}
    assert resume_answer_problems(good, 0, oracle, digest, rows, none, none) == []
    # claims 0.2 / 0.4: an absent ledger.db may appear on a fresh G; one that existed stays byte-identical
    assert resume_answer_problems(good, 0, oracle, digest, rows, none, db1) == []
    assert resume_answer_problems(good, 0, oracle, digest, rows, db0, db0) == []
    # claims 0.2: an existing jsonl stays untouched (inode, mtime_ns), the same bytes written back included
    assert resume_answer_problems(good, 0, oracle, digest, rows, kept, kept) == []
    ledgers = {"row_written": (none, (line, 1, 1, None, (7, PAST_NS))), "db_changed": (db0, db1),
               "db_removed": (db0, none), "jsonl_touched": (kept, touched), "jsonl_replaced": (kept, replaced)}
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
