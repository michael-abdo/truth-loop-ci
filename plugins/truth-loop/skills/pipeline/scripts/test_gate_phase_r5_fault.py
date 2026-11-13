"""Round 5 (gate-phase spec revision 9), the fault lane: faults behind a stored row, a record `id` that is no JSON
integer, the amended static default with its temp-folder pin, and the stating-report carries of three claims.

Claims: docs/specs/gate-phase-claims.md, section 0.8 (VL, FIRSTLINE, a stating report, the round-5 carry rule, the
stored-fault fixtures STORED_RAISING_LEDGER and POISONED_RETURN) and the "Round 5" paragraph of each claim below:
  C-GATE-31  (5a)-(5f), M102-M106 (R-GATE-05 token 8, L-3): a fault from the end of parsing until the answer prints,
             the append and the lines after it included, ends as one `internal_error` object, exit 2, no traceback,
             `status`, `row_id` and `report_bytes` null, `checker`, `inputs`, `input_hash` and `resume` filled as for a
             run that reached its row (both null in inspection mode); the stores stay as ledger.py wrote them, so the
             next run reads the row as written: a pass row resumes, a fail row runs again.
  C-GATE-29  (5a)-(5e), M107-M110 (R-GATE-13, D17, Q45): a record line whose `id` is any JSON type but number, or a
             number that is no integer in the signed 64-bit range, cannot be replayed: `ledger_stale: unreplayable
             line <n>: `, no `rebuild` in the detail, exit 2, no checker run, no new line, TRUTHSNAP equal.
  C-GATE-15  (5a) the static default of Q29 amended (D16, Q46): memory names and scratch names pass, every other
             store rule stands; (5b) with TMPDIR set to a fresh, empty folder, that folder is empty after each of five
             runs; M111.
  C-GATE-14, C-GATE-19, C-GATE-20  the round-5 carry: their locked or round-4 inspection cases re-run with a stating
             report (`verdict: <st>`, one newline, then the case's report text byte for byte); every assertion stands
             and the stored report is computed from the file as written.
Fixtures: fixtures/known-bad/<claim id>.r5.json, key `round5_cases` (C-GATE-15 also `static_mutants_r5`). Every case
names its colour today, a RED case its red_reason, and every case the faults (`teeth`) that turn it red; a GREEN-today
pin also names `today_teeth`, faults planted in a copy of today's driver.

How: nothing here copies a shared helper. The locked module and the lane modules beside it are imported; the round-4
carry tests are re-run as they stand, with the descriptor they read stated (claims 0.8: the carry keeps every
assertion), and this file adds what round 5 asks beyond them. Each re-run round-4 test is named in its case's
`reruns`; it sits in the round-5 superseded table, so the retire commit that removes one must move its carry first.

Evidence floor (claims 0.6): every driver run is its own `[sys.executable, "-I", <driver>, ...]` process against a temp
repo under tmp_path, launched from an empty directory with HOME and XDG_CACHE_HOME pointed at empty directories; the
test reads the exit code, stdout parsed whole as one JSON object, stderr, and both ledger stores itself (the index
read-only); resume and rebuild answers come from ledger.py run as its own `python3 -I` process on a copy of the repo.
The plants live in a SCRIPTS_COPY under tmp_path; the driver under test and the real ledger.py are never edited.

Today (the driver at revision 2): RED on C-GATE-31 (5a), (5a2), (5c), (5d), (5e), (5f) (a traceback with an empty
stdout, or the PROBE of (5e)); C-GATE-29 (5a), (5b), (5c), (5e) (revision 2 never reads the record and skips, or the
setup's PROBE); C-GATE-15 (5b) `ledger_stale` and inspection runs; every carry (RED at the PROBE: no input_stamp).
GREEN today, each explained: C-GATE-31 (5b) and (5c2) (the plant stores the row before it raises and the unchanged
revision-2 driver reads the row as written; teeth: M103 in a copy of today's driver) and the plant self-check (reads no
driver); C-GATE-29 (5d) (revision 2 skips on an untouched record; teeth: a copy that refuses every record, or a
record newer than its index) and the rewrite self-check; C-GATE-15 (5a) (revision 2 holds no sqlite3 call and no
tempfile call; the text fixtures read no driver; teeth: the walk faults W1-W8) and (5b) pass row, skip and resume-only
(revision 2 makes no temp file; teeth: M111 in a copy of today's driver); the 0.8 helper self-check.

Review (2026-11-12), what the independent review added, each with the colour it reads today:
  C-GATE-29  (5f) range edges, (5g) every op, (5h) line number and fault order (fixtures/known-bad/C-GATE-29.fault.json,
             thirteen cases, sixteen lane-local X-* faults): RED fl1, fk1-fk5, fn1-fn3 (revision 2 skips); GREEN fb1-fb4
             (a record that backs the index skips; teeth: LF-29b) and the edit self-check (reads no driver).
  C-GATE-31  a case must assert an answer or a follow-up run (the `answers31` guard) and the guard's self-check
             (GREEN, reads no driver).
  C-GATE-15  (5a) a scratch name cannot leave its folder: a join part that is absolute or holds `..`, a splat part, a
             `prefix` that escapes or that a name computes, a positional `dir`, a maker call with a star argument
             (kg8, kb26-kb37, faults X-*; GREEN today, the walk reads text); (5b) a refusal or a fault of the append
             leaves the temp folder empty too (fr1-fr5): RED fr1, fr2 (revision 2 never reads the record and skips),
             GREEN fr3-fr5 (revision 2 makes no temp file; teeth: T-leak-end in a copy of today's driver, X-leak-* in
             a stand-in).
  C-GATE-14, 19, 20  every carry asserts from the report file's own bytes that it states the run's verdict (or, for
             C-GATE-19 `m1u` and `m2u`, that it states nothing or the other verdict and the run ends in a
             `report_unreadable` refusal with the file equal); `test_C_GATE_19_r5_stating_report_helpers_say_no`
             (GREEN, reads no driver) pins the 0.8 reading of a first line (it ends at a newline byte alone; the blanks
             are everything `str.isspace()` accepts) against seventeen planted helper faults.
Measured: today's driver 48 red and 90 green of 138; a revision-9 stand-in 138 green.
"""
import ast
import copy
import json
import os
import re
import stat
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import test_gate_phase as base  # noqa: E402  the locked module: its helpers, never its tests by name
import test_gate_phase_isolation as iso  # noqa: E402
import test_gate_phase_json_ledger as jl  # noqa: E402
import test_gate_phase_r4_carry as carry  # noqa: E402
import test_gate_phase_r4_json_tokens as jt  # noqa: E402
import test_gate_phase_r4_stamp as stamp_lane  # noqa: E402
import test_gate_phase_r4_stores as stores  # noqa: E402
from test_gate_phase import plugin_ledger_untouched  # noqa: E402,F401  suite-wide guard: the plugin's ledger never changes

STAGE_I = "spec-inspection"  # claims 0.7
COLOURS = ("RED", "GREEN")
MISSING = object()
PLANTED = 'raise RuntimeError("planted")'
STORED_ANCHOR = '        return self._write("gate", '  # claims 0.8: the last statement of Ledger.gate
POISON = ("class _Poisoned:",
          "    def _planted(self, *args, **kwargs):",
          '        raise RuntimeError("planted")',
          "    __getattr__ = __getitem__ = __iter__ = __len__ = __bool__ = __contains__ = _planted",
          "return _Poisoned()")
POISON_METHODS = frozenset({"__getattr__", "__getitem__", "__iter__", "__len__", "__bool__", "__contains__"})
ID_TOKEN = b'"id": 1, '  # record line 1 of a PASSROW, keys sorted: the id value is the JSON text `1`


@pytest.fixture
def site(tmp_path):
    """The round-4 carry site (the shared Site, the inspection lane's report-file shapes, INSPECT lines built with a
    PROBE when a command carries an inspection descriptor)."""
    return carry.CarrySite(tmp_path)


# ---- claims 0.8: the verdict line, computed here from the bytes, never through the driver ------------------------------
def VL(st):
    assert st in ("pass", "fail"), st
    return "verdict: " + st


def FIRSTLINE(text):
    return text.split("\n", 1)[0]


def states(raw, st):
    """A report states `st` exactly when FIRSTLINE(text).strip() == VL(st), text = the bytes decoded UTF-8 with
    replacement, strip() with no argument."""
    return FIRSTLINE(raw.decode("utf-8", "replace")).strip() == VL(st)


def stating_text(st, body):
    """The round-5 carry rule: the line `verdict: <st>`, one newline, then the case's report text byte for byte."""
    return VL(st) + "\n" + body


def stored_report(author, raw):
    """The stored report of an inspection row (claims 0.8): `independent_of: <author, trimmed>`, one newline, then the
    file's whole decoded text."""
    return "independent_of: " + author.strip() + "\n" + raw.decode("utf-8", "replace")


def same(a, b):
    """Equal and of the same JSON type all the way down (a parsed `true` never passes for 1, nor 1.0 for 1)."""
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


# ---- descriptors -----------------------------------------------------------------------------------------------------
def r5_fixture(cid):
    """`<claim id>.r5.json`: every case names its colour, a RED case its red_reason; a run case names its teeth, and a
    GREEN-today run case the faults planted in today's driver that turn it red (`today_teeth`)."""
    fx = base.fixture(f"{cid}.r5")
    assert fx.get("claim") == cid and fx.get("why"), (cid, fx.get("claim"))
    seen = set()
    for key in ("round5_cases", "static_mutants_r5"):
        for c in fx.get(key, []):
            assert c.get("name") and c["name"] not in seen, (cid, key, c.get("name"), "names are unique")
            seen.add(c["name"])
            assert c.get("why") and c.get("today") in COLOURS, (cid, c["name"])
            assert (c["today"] == "RED") is bool(c.get("red_reason")), (cid, c["name"], "RED needs a red_reason")
            if key == "round5_cases":
                assert c.get("teeth"), (cid, c["name"], "a case names the faults that turn it red")
                if c["today"] == "GREEN":
                    assert c.get("today_teeth"), (cid, c["name"], "a GREEN-today pin names its today_teeth")
    return fx


def r5_params(cid, key="round5_cases"):
    return [pytest.param(c, id=c["name"]) for c in r5_fixture(cid).get(key, [])]


# ---- the stored-fault fixtures (claims 0.8) --------------------------------------------------------------------------
def gate_method(text):
    classes = [n for n in ast.parse(text).body if isinstance(n, ast.ClassDef) and n.name == "Ledger"]
    assert len(classes) == 1, "ledger.py holds no single class Ledger"
    gates = [n for n in classes[0].body if isinstance(n, ast.FunctionDef) and n.name == "gate"]
    assert len(gates) == 1, "class Ledger holds no single method gate"
    return gates[0]


def plant_stored(ledger_py, kind):
    """STORED_RAISING_LEDGER (`stored_raise`) or POISONED_RETURN (`poisoned_return`) in this copy of ledger.py: the
    anchor line, asserted to occur exactly once and to be the one-line last statement of Ledger.gate, has `return`
    changed to `rec =`, the rest of the line kept, and the planted lines follow at the same depth."""
    assert kind in ("stored_raise", "poisoned_return"), kind
    with open(ledger_py, encoding="utf-8") as f:
        text = f.read()
    lines = text.split("\n")
    hits = [i for i, line in enumerate(lines) if line.startswith(STORED_ANCHOR)]
    assert len(hits) == 1 and text.count(STORED_ANCHOR) == 1, (
        "the stored anchor line must occur exactly once in ledger.py", len(hits), text.count(STORED_ANCHOR))
    last = gate_method(text).body[-1]
    assert isinstance(last, ast.Return) and last.lineno == last.end_lineno == hits[0] + 1, (
        "the stored anchor line must be the one-line last statement of Ledger.gate")
    i = hits[0]
    lines[i] = "        rec = " + lines[i][len("        return "):]
    lines[i + 1:i + 1] = ["        " + t for t in ((PLANTED,) if kind == "stored_raise" else POISON)]
    new = "\n".join(lines)
    body = gate_method(new).body
    stored = body[-2] if kind == "stored_raise" else body[-3]
    assert isinstance(stored, ast.Assign) and [getattr(t, "id", None) for t in stored.targets] == ["rec"], (
        "the planted write no longer lands in `rec`")
    assert ast.dump(stored.value) == ast.dump(last.value), "the planted write is not the original call"
    if kind == "stored_raise":
        assert isinstance(body[-1], ast.Raise), "the planted raise is not the last statement of Ledger.gate"
    else:
        cls, ret = body[-2], body[-1]
        assert isinstance(cls, ast.ClassDef) and isinstance(ret, ast.Return), "the poisoned class and its return"
        bound = {t.id for n in cls.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
        assert bound == POISON_METHODS, ("the poisoned class must bind the six names", sorted(bound))
    with open(ledger_py, "w", encoding="utf-8") as f:
        f.write(new)


def make_copy(site, plant, tag):
    """A SCRIPTS_COPY under the test's folder: plain (None), RAISING_LEDGER (`raising`), or one stored-fault plant.
    Returns the copy's driver."""
    dest = os.path.join(site.base, f"scripts-{tag}")
    if plant == "raising":
        return jt.raising_ledger(dest, PLANTED)
    script = jt.scripts_copy(dest)
    if plant is not None:
        plant_stored(os.path.join(dest, "ledger.py"), plant)
    return script


# ---- one driver run, the oracles taken right before it ---------------------------------------------------------------
class Ran:
    def __init__(self, **kw):
        self.__dict__.update(kw)


def index_identity(repo):
    """The index file itself (device, inode, birth time where the platform keeps one): a rebuild makes a new one."""
    p = base.db_path(repo)
    if not os.path.isfile(p):
        return None
    st = os.stat(p)
    return st.st_dev, st.st_ino, getattr(st, "st_birthtime", None)


def drive(site, flags, checker=None, script=None, env=None):
    """One driver run; before it a copy of G and ledger.py's resume answer on that copy (R17), the record's bytes and
    the index file's identity."""
    oracle = base.resume_on(base.take_copy(site), "acme", base.flag_value(flags, "--stage"), base.flag_inputs(flags),
                            site.repo)
    before, db_before = base.jsonl_bytes(site.repo) or b"", index_identity(site.repo)
    proc, _ = site.run_driver(site.driver_cmd(flags, checker=checker, script=script), env=env, script=script)
    return Ran(proc=proc, oracle=oracle, before=before, db_before=db_before, flags=list(flags), checker=checker)


def probe_flags():
    return ["--stage", STAGE_I] + jt.input_flags(base.DEFAULT_FLAGS) + ["--resume-only"]


def write_stating_report(site, inspection, name):
    path = os.path.join(site.insp, name)
    base.write_file(path, stating_text(inspection["status"], inspection["body"]))
    with open(path, "rb") as f:
        assert states(f.read(), inspection["status"]), "the test's own report does not state its status"
    return path


def object_problems(site, ran, exp, mode, state):
    """'<field>: <detail>' for every way the run's answer misses `exp` (empty = it holds). The values the answer must
    carry come from the test's own reads: the inputs' digest and rows from the bytes, STAMP from os.stat, `resume`
    from ledger.py on a copy taken right before the run, `row_id` and `report_bytes` "record" from the record line."""
    p = ran.proc
    err = base.stderr_text(p)
    try:
        obj = base.parse_one_object(p.stdout)
    except (AssertionError, ValueError) as e:
        return [f"stdout holds no single JSON object ({e}); exit {p.returncode}; stderr tail {err[-300:]!r}"]
    problems = []

    def want(ok, text):
        if not ok:
            problems.append(text)

    keys = set(exp["key_set"])
    want(set(obj) == keys, f"key set: extra {sorted(set(obj) - keys)}, missing {sorted(keys - set(obj))}")
    want(same(obj.get("exit", MISSING), exp["exit"]) and p.returncode == exp["exit"],
         f"exit: object {obj.get('exit', '<absent>')!r}, process {p.returncode}, want {exp['exit']}")
    want(same(obj.get("mode"), mode), f"mode: {obj.get('mode')!r}, want {mode!r}")
    want(same(obj.get("slug"), "acme") and same(obj.get("stage"), base.flag_value(ran.flags, "--stage")),
         f"slug/stage: {obj.get('slug')!r}/{obj.get('stage')!r}")
    recs = base.gate_records(site.repo)
    last = recs[-1][1] if recs else None
    for k in ("ok", "skipped", "status", "row_id", "report_bytes"):
        w = exp[k]
        if w == "record":
            w = None if last is None else (last["id"] if k == "row_id" else len((last["report"] or "").encode("utf-8")))
        want(same(obj.get(k, MISSING), w), f"{k}: {obj.get(k, '<absent>')!r}, want {w!r}")
    if "error_prefix" in exp:
        e = obj.get("error")
        want(isinstance(e, str) and e.startswith(exp["error_prefix"]), f"error: {e!r}, want {exp['error_prefix']!r}…")
        if exp.get("type_name"):
            want(isinstance(e, str) and exp["type_name"] in e, f"error: {e!r} names no {exp['type_name']}")
    if exp.get("no_traceback"):
        want("Traceback" not in err, f"a traceback on stderr: {err[-300:]!r}")
    chk = obj.get("checker", MISSING)
    if exp["checker"] == "null":
        want(chk is None, f"checker: {chk!r}, want null")
    elif not (exp["checker"] == "valid" and chk is None):
        shape = (isinstance(chk, dict) and set(chk) == set(base.CHECKER_KEYS_R2) and ran.checker is not None
                 and same(chk.get("argv"), list(ran.checker)) and same(chk.get("name"), base.r2_checker_name(ran.checker)))
        want(shape, f"checker: {chk!r}, want the R-GATE-04 object of {ran.checker!r}")
        if exp["checker"] == "object" and isinstance(chk, dict):
            want(same(chk.get("exit"), exp["checker_exit"]), f"checker.exit: {chk.get('exit')!r}, want {exp['checker_exit']!r}")
            got_bytes = [chk.get("stdout_bytes"), chk.get("stderr_bytes")]
            want(same(got_bytes, exp["checker_bytes"]), f"checker bytes: {got_bytes}, want {exp['checker_bytes']}")
    if exp["resume"] == "null":
        want(obj.get("resume", MISSING) is None, f"resume: {obj.get('resume', '<absent>')!r}, want null")
    else:
        want(ran.oracle is not None and same(obj.get("resume"), ran.oracle),
             f"resume: {obj.get('resume')!r}, ledger.py on a copy says {ran.oracle!r}")
        if "resume_skip" in exp:
            want(ran.oracle is not None and ran.oracle.get("skip") is exp["resume_skip"],
                 f"ledger.py's own resume skip {None if ran.oracle is None else ran.oracle.get('skip')!r}, the case "
                 f"expects {exp['resume_skip']!r}")
    digest, rows = base.oracle_inputs(site.repo, base.DEFAULT_INPUTS)
    want(same(obj.get("inputs"), rows) and same(obj.get("input_hash"), digest),
         f"inputs/input_hash: {obj.get('inputs')!r}/{obj.get('input_hash')!r}, want {rows!r}/{digest!r}")
    if exp.get("stamp_oracle"):
        s = jt.stamp(site.repo, [r["path"] for r in rows])
        want(same(obj.get("input_stamp"), s), f"input_stamp: {obj.get('input_stamp')!r}, STAMP {s!r}")
    if exp.get("stamp_equals_probe"):
        want((obj.get("input_hash"), obj.get("input_stamp")) == state["probe"],
             f"input_hash/input_stamp {(obj.get('input_hash'), obj.get('input_stamp'))} differ from the PROBE's")
    if "sentinel" in exp:
        want(os.path.exists(site.sentinel) is exp["sentinel"], f"sentinel present: {os.path.exists(site.sentinel)}")
    if "report_prefix" in exp:
        want(last is not None and str(last.get("report")).startswith(exp["report_prefix"]),
             f"row report: {None if last is None else last.get('report')!r}, want {exp['report_prefix']!r}…")
    if exp.get("index_kept"):
        want(ran.db_before is not None and index_identity(site.repo) == ran.db_before,
             f"the index file is a new one: {ran.db_before} -> {index_identity(site.repo)}")
    return problems


def store_problems(site, want_lines, want_rows, before):
    """The record holds exactly the gate lines named (status, checker, model, in order), each in ledger.py's own line
    form (sorted keys, one line each), the old bytes a prefix; the index exactly `want_rows` gate rows, id for id and
    field for field equal to the lines (read-only)."""
    problems = []
    raw = base.jsonl_bytes(site.repo) or b""
    recs = base.gate_records(site.repo)
    got = [{"status": r["status"], "checker": r["checker"], "model": r["model"]} for _, r in recs]
    if got != want_lines:
        problems.append(f"record gate lines {got}, want {want_lines}")
    if not raw.startswith(before):
        problems.append("old record bytes rewritten")
    lines = [ln for ln in raw.split(b"\n") if ln]
    if len(lines) != len(recs) or raw.count(b"\n") != len(lines):
        problems.append(f"the record holds {len(lines)} lines for {len(recs)} gate lines: {raw[-300:]!r}")
    for ln, (_, rec) in zip(lines, recs):
        if ln != json.dumps(rec, sort_keys=True).encode("utf-8"):
            problems.append(f"a record line not in ledger.py's own form: {ln[:200]!r}")
    rows = base.sqlite_gate_rows(site.repo) or []
    if len(rows) != want_rows:
        problems.append(f"index gate rows {len(rows)}, want {want_rows}")
    if [r["id"] for _, r in recs] != [r["id"] for r in rows]:
        problems.append(f"ids differ: record {[r['id'] for _, r in recs]}, index {[r['id'] for r in rows]}")
    for (_, rec), row in zip(recs, rows):
        if {k: rec[k] for k in base.SQLITE_COLS} != row:
            problems.append(f"record line and index row differ: {rec} / {row}")
    return problems


# =====================================================================================================================
# C-GATE-31 · round 5: a fault behind a stored row is one internal_error object; the stores stay as ledger.py wrote them
# =====================================================================================================================
def setup31(site, steps, script, state):
    for step in steps:
        if step.get("ledger_init"):
            p = base.ledger_cli(site.repo, ["init"], slug=None)
            assert p.returncode == 0 and os.path.isfile(base.db_path(site.repo)), base.stderr_text(p)[-300:]
            assert not os.path.exists(base.jsonl_path(site.repo)), "ledger.py init wrote a record line"
        elif step.get("probe"):
            state["probe"] = jt.probe(site, script, base.DEFAULT_FLAGS)
        else:
            raise AssertionError(f"unknown setup step {step}")


def run31(site, script, mode, checker, inspection, state):
    if mode == "checker":
        return drive(site, base.DEFAULT_FLAGS, checker, script)
    if mode == "inspection":
        h, s = state["probe"]
        report = write_stating_report(site, inspection, "r5-stored-fault-report.md")
        flags = ["--stage", STAGE_I] + jt.input_flags(base.DEFAULT_FLAGS) + jt.inspect_tail(inspection, report, h, s)
        return drive(site, flags, None, script)
    assert mode == "resume-only", mode
    return drive(site, probe_flags(), None, script)


def check_ks_of(exp, mode):
    """The fixture's literal key set is KS (claims 0.7) for the mode and the expected exit."""
    assert set(exp["key_set"]) == set(jt.ks(mode, False, exp["exit"] == 2)), (
        "the fixture's key_set is not KS", sorted(exp["key_set"]), mode, exp["exit"])


def answers31(case):
    """The answers the first run may give: the single `expect`, or `one_of` (5f). A case with neither (5b, 5c2) leaves
    the first run's answer to 5a and 5c and exists for its `then`: with no follow-up run either it asserts nothing about
    any answer, and a driver that lies there reads green (round-5 review: the guard used to skip a falsy `expect`)."""
    one_of, expect = case.get("one_of"), case.get("expect")
    assert not (one_of and expect is not None), (case["name"], "a case names `one_of` or `expect`, not both")
    alternatives = list(one_of) if one_of else ([] if expect is None else [expect])
    assert alternatives or case.get("then"), (
        case["name"], "no expected answer and no follow-up run: the case asserts no answer at all")
    return alternatives


@pytest.mark.parametrize("case", r5_params("C-GATE-31"))
def test_C_GATE_31_r5_a_fault_behind_a_stored_row_is_one_internal_error_object(site, case):
    """@claim C-GATE-31 (round 5, R-GATE-05 token 8, L-3) — through a SCRIPTS_COPY with STORED_RAISING_LEDGER (the
    gate write stores the index row and the record line, then raises), RAISING_LEDGER (it raises before any store
    changes) or POISONED_RETURN (the write returns an object whose every read raises): the run prints one JSON object,
    `error` starts `internal_error: ` and names RuntimeError, exit 2 in the object and the process whatever the checker
    returned, no traceback, `status`, `row_id`, `report_bytes` null, `checker` the R-GATE-04 object of the child (its
    exit 0 or 1, 0 bytes each) and `resume` ledger.py's own answer on a copy, inputs and input_hash the 0.1 oracle; in
    inspection mode K13 + error + input_stamp with checker and resume null and input_stamp = STAMP = the PROBE's
    (5e). Afterwards the record holds exactly the stored line in ledger.py's own form and the index the row with the
    same id: no removal, no rebuild (the index file the run found is still that file, 5a2), no second append. The
    next run with the unchanged driver reads the row as written: a pass row skips (5b; no sentinel, no new line, no
    ledger_stale), a fail row runs again and lands row 2 (5c2), the next PROBE after the inspection row answers
    skipped true (5e). After a failed start (5d) the object is valid (checker null or the R-GATE-04 object) and no line
    lands; the twin on a plain copy records the CANNOT START fail row. POISONED_RETURN (5f) passes either the
    internal_error answer of (5a) or the plain row answer with `row_id` and `report_bytes` from the record line, and
    nothing else. Today: RED on (5a), (5a2), (5c), (5d), (5f) (a traceback, empty stdout) and (5e) (the PROBE: no
    input_stamp); GREEN on (5b) and (5c2) (the plant stores the row before it raises, and the revision-2 driver reads
    it as written; teeth: M103 planted in a copy of today's driver)."""
    case = site.expand(case)
    alternatives = answers31(case)  # before any run: a fixture that asserts no answer is refused outright
    script = make_copy(site, case["plant"], "planted")
    state = {}
    setup31(site, case["setup"], script, state)
    ran = run31(site, script, case["mode"], case["checker"], case["inspection"], state)
    for exp in alternatives:
        check_ks_of(exp, case["mode"])
    if alternatives:
        found = [object_problems(site, ran, exp, case["mode"], state) for exp in alternatives]
        assert any(not f for f in found), (case["name"], "the answer matches no allowed outcome", found)
    assert store_problems(site, case["record_gate_lines"], case["index_gate_rows"], ran.before) == [], (
        case["name"], store_problems(site, case["record_gate_lines"], case["index_gate_rows"], ran.before))
    then = case.get("then")
    if then:  # the next run, with the unchanged driver beside the unchanged ledger.py: the plant cannot answer for it
        check_ks_of(then["expect"], then["mode"])
        nxt = run31(site, None, then["mode"], then.get("checker"), None, state)
        assert b"ledger_stale" not in nxt.proc.stdout, ("the stores read out of step after the fault", nxt.proc.stdout)
        found = object_problems(site, nxt, then["expect"], then["mode"], state)
        assert found == [], (case["name"], "the next run", found)
        assert store_problems(site, then["record_gate_lines"], then["index_gate_rows"], nxt.before) == [], (
            case["name"], "after the next run",
            store_problems(site, then["record_gate_lines"], then["index_gate_rows"], nxt.before))
    twin_spec = case.get("twin")
    if twin_spec:  # the same command line on a fresh repo and a plain copy records the row C-GATE-10 names
        check_ks_of(twin_spec["expect"], case["mode"])
        twin = carry.CarrySite(os.path.join(site.base, "twin"))
        tran = run31(twin, make_copy(twin, twin_spec["plant"], "twin"), case["mode"], case["checker"], None, {})
        assert object_problems(twin, tran, twin_spec["expect"], case["mode"], {}) == [], (
            "twin", object_problems(twin, tran, twin_spec["expect"], case["mode"], {}))
        assert store_problems(twin, twin_spec["record_gate_lines"], twin_spec["index_gate_rows"], tran.before) == []


def test_C_GATE_31_r5_stored_plants_store_the_row_then_fault(tmp_path):
    """@claim C-GATE-31 (round 5, claims 0.8) — GREEN-TODAY, reads no driver: the self-check of the stored-fault
    fixtures. STORED_RAISING_LEDGER and POISONED_RETURN each change exactly the anchor line (`return` to `rec =`, the
    rest kept) and add the planted lines right after it at the same depth; run through the copy's own `ledger.py gate`
    (its own `python3 -I` process) each stores one gate line and one gate row with the same id and then faults with
    RuntimeError planted, while the plain copy records its row and exits 0. A ledger.py whose anchor is missing,
    doubled, or no longer the last statement of Ledger.gate fails the plant loudly instead of running unplanted."""
    for kind in ("stored_raise", "poisoned_return", None):
        dest = str(tmp_path / f"copy-{kind}")
        jt.scripts_copy(dest)
        led = os.path.join(dest, "ledger.py")
        with open(led, encoding="utf-8") as f:
            original = f.read().split("\n")
        if kind is not None:
            plant_stored(led, kind)
            with open(led, encoding="utf-8") as f:
                planted = f.read().split("\n")
            at = [i for i, line in enumerate(original) if line.startswith(STORED_ANCHOR)]
            assert len(at) == 1, at
            tail = (PLANTED,) if kind == "stored_raise" else POISON
            assert planted == (original[:at[0]] + ["        rec = " + original[at[0]][len("        return "):]]
                               + ["        " + t for t in tail] + original[at[0] + 1:]), (kind, "the plant's lines")
        repo = str(tmp_path / f"repo-{kind}")
        base.make_repo(repo)
        p = subprocess.run([base.PY, "-I", led, "--repo", repo, "--slug", "acme", "gate", "--stage", "spec",
                            "--checker", "x", "--status", "pass", "--input", "docs/acme-spec.md"],
                           cwd=repo, capture_output=True, timeout=base.TIMEOUT)
        err = base.stderr_text(p)
        if kind is None:
            assert p.returncode == 0, err[-300:]
        else:
            assert p.returncode != 0 and "RuntimeError" in err and "planted" in err, (kind, p.returncode, err[-300:])
        assert len(base.gate_records(repo)) == 1 and base.sqlite_gate_count(repo) == 1, (kind, "one line, one row")
        base.assert_stores_agree(repo)
    anchor_line = STORED_ANCHOR + '{"slug": slug})'
    broken = ("class Ledger:\n    def gate(self, slug):\n        return self._write('gate', {})\n",  # no anchor
              "class Ledger:\n    def gate(self, slug):\n" + anchor_line + "\n" + anchor_line + "\n",  # twice
              "class Ledger:\n    def gate(self, slug):\n" + anchor_line + "\n        pass\n")  # not the last statement
    for i, text in enumerate(broken):
        path = str(tmp_path / f"broken-{i}.py")
        base.write_file(path, text)
        for kind in ("stored_raise", "poisoned_return"):
            with pytest.raises(AssertionError, match="anchor line must"):
                plant_stored(path, kind)


def test_C_GATE_31_r5_review_a_case_that_asserts_no_answer_is_refused(site):
    """@claim C-GATE-31 (round 5 review, L-3) — GREEN-today, reads no driver: the guard of the answer check says no.
    The shipped cases each name an answer (`expect`, or `one_of` for 5f) or a follow-up run (`then`: 5b and 5c2 leave
    the first run's answer to 5a and 5c). A copy of 5a with its answer removed and no follow-up (a null `expect`, an
    empty `one_of`), and a copy that names both `expect` and `one_of`, are refused before any run, by the claim's own
    test body. Teeth: a body that skips a falsy `expect` (the round-5 guard) reads the nulled 5a green against a
    driver that lies in its answer but stores the right row (M102 with the stores intact)."""
    cases = r5_fixture("C-GATE-31")["round5_cases"]
    for c in cases:
        answers31(c)  # every shipped case passes the shape rule
    only_then = [c["name"] for c in cases if not answers31(c)]
    assert only_then == ["5b_next_run_skips_on_the_stored_pass_row", "5c2_next_run_after_the_stored_fail_row_runs_again"], only_then
    a5 = next(c for c in cases if c["name"].startswith("5a_"))
    f5 = next(c for c in cases if c["name"].startswith("5f_"))
    bad = {
        "a null expect, no follow-up": dict(a5, expect=None),
        "an empty one_of, no follow-up": dict(a5, expect=None, one_of=[]),
        "expect and one_of both": dict(a5, one_of=f5["one_of"]),
    }
    for label, c in bad.items():
        c.pop("then", None)
        with pytest.raises(AssertionError, match="asserts no answer|not both"):
            answers31(c)
        # the claim's own test body refuses it before it starts the driver (no plant copy, no run)
        with pytest.raises(AssertionError, match="asserts no answer|not both"):
            test_C_GATE_31_r5_a_fault_behind_a_stored_row_is_one_internal_error_object(site, c)
        assert not os.path.exists(site.sentinel), (label, "the body started a run")
    assert answers31(dict(a5, expect={})) == [{}]  # an empty `expect` stays an answer, so it reaches the key-set check
    with pytest.raises(KeyError):  # ... and fails there (no `key_set`), where the old falsy test skipped it
        check_ks_of({}, "checker")


# =====================================================================================================================
# C-GATE-29 · round 5: an id that is no JSON integer cannot be replayed
# =====================================================================================================================
def rewrite_id(repo, id_json):
    """Claims section 5, round 5: the `id` value of record line 1 (the JSON text `1` after `"id": `) replaced by
    `id_json` verbatim, every other byte kept. Asserts the token occurs exactly once, that the new line parses, that it
    differs from the original in the id value alone (types compared: a parsed `true` equals 1 under ==), and reads the
    bytes back. Returns the new bytes."""
    path = base.jsonl_path(repo)
    with open(path, "rb") as f:
        raw = f.read()
    first, rest = raw.split(b"\n", 1)
    assert raw.count(ID_TOKEN) == 1 and first.count(ID_TOKEN) == 1, ("the id token must occur once, on line 1", raw)
    new_first = first.replace(ID_TOKEN, b'"id": ' + id_json.encode("utf-8") + b", ")
    old, new, want = json.loads(first), json.loads(new_first), json.loads(id_json)
    assert new.keys() == old.keys() and all(same(new[k], old[k]) for k in old if k != "id"), "more than the id moved"
    assert same(new["id"], want) and json.dumps(new["id"]) == json.dumps(want), ("the id read back", new["id"], want)
    assert (new_first == first) is (id_json == "1"), "only the rewrite back to 1 leaves the line as it was"
    data = new_first + b"\n" + rest
    with open(path, "wb") as f:
        f.write(data)
    with open(path, "rb") as f:
        assert f.read() == data, "the rewritten record did not read back"
    return data


@pytest.mark.parametrize("case", r5_params("C-GATE-29"))
def test_C_GATE_29_r5_an_id_that_is_no_json_integer_cannot_be_replayed(site, case):
    """@claim C-GATE-29 (round 5, R-GATE-13, D17, Q45) — from one PASSROW (or, for (5e), a pass row on spec-inspection
    recorded through INSPECT behind a PROBE), the `id` of record line 1 is rewritten to `true`, `false`, `"1"`, `null`,
    `[1]`, `{"n": 1}` (5a), the same four after `ledger.py rebuild` exited 0 on the edited record (5b; the index ids
    it leaves are asserted), `1.0`, `1e0`, `9223372036854775808` (5c, and the first two rebuilt), every other byte kept;
    then the same stage and bytes run with a checker that would write the sentinel (checker mode), or the PROBE line in
    resume-only mode on spec-inspection (5e). Each answers the refusal of the predicate: exit 2, `error` starts
    `ledger_stale: unreplayable line 1: `, no `rebuild` in it, KS with the null fields, inputs and input_hash the 0.1
    oracle, input_stamp = STAMP in resume-only, no sentinel, no new line, TRUTHSNAP equal (the .truth mtimes pinned
    first). Known-good (5d): the untouched record skips, and so does the record after the test's own rewrite put the
    value 1 back, each answer ledger.py's own on a copy. Today: RED on (5a)-(5c) (revision 2 never reads the record
    and skips) and (5e) (the setup's PROBE: no input_stamp); GREEN on (5d) (revision 2 skips on an untouched record;
    teeth: a copy of today's driver that refuses every record, or a record newer than its index)."""
    fx = r5_fixture("C-GATE-29")
    case = site.expand(case)
    exp = case["expect"]
    if case["setup"] == "passrow":
        stores.passrow(site)
    else:
        assert case["setup"] == "inspect_passrow", case["setup"]
        stamp_lane.inspect_passrow(site)
    data = base.jsonl_bytes(site.repo)
    if case["id_json"] is not None:
        data = rewrite_id(site.repo, case["id_json"])
    if case["rebuild_first"]:
        p = base.ledger_cli(site.repo, ["rebuild"], slug=None)
        assert p.returncode == 0, ("ledger.py rebuild must exit 0 on this record first", base.stderr_text(p)[-300:])
        assert base.jsonl_bytes(site.repo) == data, "rebuild changed the record"
    ids = [r["id"] for r in base.sqlite_gate_rows(site.repo) or []]
    assert same(ids, case["planted"]["index_gate_ids"]), ("the planted index ids", ids)
    if case["mode"] == "checker":
        flags, checker = list(base.DEFAULT_FLAGS), site.expand(fx["checker"])
    else:
        assert case["mode"] == "resume-only", case["mode"]
        flags, checker = probe_flags(), None
    oracle = base.resume_on(base.take_copy(site), "acme", base.flag_value(flags, "--stage"), base.flag_inputs(flags),
                            site.repo)
    run = stores.run_once(site, flags, checker=checker, mode=case["mode"], refusal=exp["outcome"] == "stale")
    if exp["outcome"] == "stale":
        stores.assert_refusal(site, run, exp["error_prefix"], lacks=exp["detail_lacks"])
        assert base.jsonl_bytes(site.repo) == data, "the refusal changed the record"
    else:
        assert exp["outcome"] == "skip", exp
        stores.assert_skip(site, run, oracle)


def test_C_GATE_29_r5_the_id_rewrite_moves_the_id_value_alone(tmp_path):
    """@claim C-GATE-29 (round 5, tautology note) — GREEN-TODAY, reads no driver: on a line ledger.py itself wrote,
    the test's rewrite turns the JSON text `1` of `id` into each value the cases plant and nothing else: the line
    parses, every other key keeps its value and type, the id reads back with the planted type (`true` is no 1, `1.0` is
    no 1), and the rewrite back to `1` leaves the bytes as they were. A record whose id token is missing or doubled
    fails the rewrite loudly."""
    planted = sorted({c["id_json"] for c in r5_fixture("C-GATE-29")["round5_cases"] if c["id_json"] is not None})
    assert {"true", "false", '"1"', "null", "[1]", '{"n": 1}', "1.0", "1e0", "9223372036854775808", "1"} <= set(planted)
    for i, id_json in enumerate(planted):
        repo = base.make_repo(str(tmp_path / f"repo{i}"))
        base.ledger_gate_row(repo, "spec", "pass", "x", base.DEFAULT_INPUTS, "{}")
        before = base.jsonl_bytes(repo)
        after = rewrite_id(repo, id_json)
        assert (after == before) is (id_json == "1"), id_json
        assert len(after) - len(before) == len(id_json) - 1, ("only the id text changed length", id_json)
    repo = base.make_repo(str(tmp_path / "two"))
    base.ledger_gate_row(repo, "spec", "pass", "x", base.DEFAULT_INPUTS, "{}")
    base.ledger_gate_row(repo, "spec", "pass", "x", base.DEFAULT_INPUTS, "{}")
    with open(base.jsonl_path(repo), "rb") as f:
        two = f.read()
    with open(base.jsonl_path(repo), "wb") as f:
        f.write(two.replace(b'"id": 2, ', ID_TOKEN))  # the token now sits on two lines
    with pytest.raises(AssertionError, match="must occur once"):
        rewrite_id(repo, "true")


# =====================================================================================================================
# C-GATE-29 · review of round 5: the id rule at its edges, on every op, at any line (fixtures/known-bad/C-GATE-29.fault.json)
# =====================================================================================================================
def fault29_fixture():
    """`C-GATE-29.fault.json`: the loophole cases of the review, in the round-4 case shape (stores.run_case reads them).
    Every case names its faults in `teeth`, a GREEN-today pin also its `today_teeth`, and every fault named is described
    in `faults` (a case that names no fault has never been shown to say no)."""
    fx = base.fixture("C-GATE-29.fault")
    assert fx.get("claim") == "C-GATE-29" and fx.get("why"), fx.get("claim")
    names = [c["name"] for c in fx["cases"]]
    assert names and len(names) == len(set(names)), "case names are unique"
    assert set(fx["teeth"]) == set(names), ("every case names its teeth", sorted(set(names) ^ set(fx["teeth"])))
    for name, named in fx["teeth"].items():
        assert named and set(named) <= set(fx["faults"]), (name, named, "every fault named is described")
    greens = {c["name"] for c in fx["cases"] if c["today"] == "GREEN"}
    assert set(fx["today_teeth"]) == greens, ("a GREEN-today pin names its today_teeth", sorted(greens ^ set(fx["today_teeth"])))
    return fx


@pytest.mark.parametrize("case", [pytest.param(c, id=c["name"]) for c in fault29_fixture()["cases"]])
def test_C_GATE_29_r5_review_the_id_rule_holds_at_its_edges_on_every_op_at_any_line(site, case):
    """@claim C-GATE-29 (round 5 review, (5f)-(5h); R-GATE-13, D17, Q45) — one PASSROW (plus the rows a case names), one
    record line edited so its `id` is the value the case plants, every other byte kept (the planted bytes read back by
    the test: `record_holds`, `record_lines`, `record_ops`, the index ids), then a checker run that would write the
    sentinel. (5f) the range edges: -2**63 - 1 refuses (`ledger_stale: unreplayable line 1: `, no `rebuild`, exit 2, KS,
    no checker, no new line, TRUTHSNAP equal); 2**63 - 1, -2**63, -1 and 0, each rebuilt into the index first, are
    integers inside the range and skip with ledger.py's own resume answer. (5g) the rule reads every line whatever its
    op: an `artifact`, `link`, `signoff`, `item` line and an `item_close` line whose `id` is `true`, "1", `null`,
    `false` and "1" refuse at that line. (5h) `<n>` counts blank lines for an id fault, and the first fault in file
    order gives the detail whichever kind of fault it is. Today: RED on every refusal (revision 2 never reads the record
    and skips on the intact index); GREEN on the four pins (revision 2 skips; teeth: a copy of today's driver that
    refuses every record). Teeth: the fixture's `teeth` map names, per case, the faults of a revision-9 stand-in that
    turn it red."""
    stores.run_case(site, case, base.fixture("C-GATE-29"))


def test_C_GATE_29_r5_review_the_record_edit_moves_the_id_value_alone(site):
    """@claim C-GATE-29 (round 5 review, tautology note) — GREEN-TODAY, reads no driver: the loophole cases plant their
    ids with the round-4 verb `record_edit_line`, which rewrites a line through `json.dumps(..., sort_keys=True)`. On the
    six lines ledger.py itself writes (a gate, an artifact, a link, a signoff, an item and an item_close line, each with
    id 1), the edit to each value the cases plant yields the original bytes with the JSON text of `id` replaced and
    nothing else, and no other line moves: the premise 'the case changed the id and nothing else' holds in bytes."""
    repo = site.repo
    base.ledger_gate_row(repo, "spec", "pass", "x", base.DEFAULT_INPUTS, "{}")
    for args in (["artifact", "--kind", "spec", "--path", "docs/acme-spec.md"],
                 ["link", "--from", "element:e1", "--to", "requirement:r1", "--pin", "p1"],
                 ["signoff", "--element", "e1", "--owner", "o1", "--decision", "d1", "--verdict", "yes"],
                 ["item", "--gate", "1", "--text", "finding"], ["item", "--close", "1", "--by", "x"]):
        p = base.ledger_cli(repo, args)
        assert p.returncode == 0, (args, base.stderr_text(p)[-200:])
    original = base.jsonl_bytes(repo)
    lines = original.split(b"\n")[:-1]
    assert [json.loads(line)["op"] for line in lines] == ["gate", "artifact", "link", "signoff", "item", "item_close"]
    planted = {json.dumps(s["record_edit_line"]["set"]["id"]): s["record_edit_line"]["set"]["id"]
               for c in fault29_fixture()["cases"] for s in c["setup"] if "record_edit_line" in s}  # keyed by JSON text: False and 0 stay two
    values = [planted[k] for k in sorted(planted)]
    assert len(values) == 9 and "false" in planted and "0" in planted, sorted(planted)
    for at in range(1, len(lines) + 1):
        assert lines[at - 1].count(b'"id": 1') == 1, (at, lines[at - 1])
        for value in values:
            stores.apply_setup(site, {"record_edit_line": {"line": at, "set": {"id": value}}}, {})
            after = base.jsonl_bytes(repo).split(b"\n")[:-1]
            want = list(lines)
            want[at - 1] = lines[at - 1].replace(b'"id": 1', b'"id": ' + json.dumps(value).encode("utf-8"), 1)
            assert after == want, (at, value, "the edit moved more than the id value")
            with open(base.jsonl_path(repo), "wb") as f:
                f.write(original)


# =====================================================================================================================
# C-GATE-15 · round 5 (5a): the static default admits a memory database and a scratch copy, and nothing more
# =====================================================================================================================
MEMORY = ":memory:"
MAKERS = ("tempfile.mkdtemp", "tempfile.TemporaryDirectory")
COPIERS = ("shutil.copyfile", "shutil.copy", "shutil.copy2")
MEMORY_KEYWORDS = frozenset({"database", "timeout", "detect_types", "isolation_level", "check_same_thread",
                             "cached_statements", "uri", "autocommit"})
FILE_SQL = re.compile(r"\bATTACH\b|\bVACUUM\b[\s\S]*\bINTO\b", re.I)  # SQL text that names ATTACH or VACUUM INTO
KEYED = (  # a problem of the locked or round-4 walk -> the key round 5 may let through, line by line
    (re.compile(r"^line (\d+): sqlite3\.connect call not in read-only form"), lambda m: "opener"),
    (re.compile(r"^line (\d+): store write call \.(execute|executemany|executescript|commit)\(\)$"),
     lambda m: "sql:" + m.group(2)),
    (re.compile(r"^line (\d+): SQL write statement in a string literal$"), lambda m: "sql-literal"),
    (re.compile(r"^line (\d+): file-system writer (tempfile\.mkdtemp|tempfile\.TemporaryDirectory|shutil\.copyfile|"
                r"shutil\.copy|shutil\.copy2|shutil\.rmtree)$"), lambda m: "fs:" + m.group(2)),
    (re.compile(r"^line (\d+): file opened for writing \(open\)$"), lambda m: "open"),
    (re.compile(r"^line (\d+): open\(\) on a \.jsonl path"), lambda m: "jsonl"),
)


def name_bindings(tree_):
    """Every binding of a plain name in the text: name -> [value], the value an assigned expression, ("with", expr)
    for the name a `with` binds, or None for a binding whose value the walk does not read (a parameter, a loop or
    tuple target, an augmented assignment, an import, a def or class, an `except` or `match` name)."""
    out = {}

    def add(name, value):
        out.setdefault(name, []).append(value)

    def target(t, value):
        if isinstance(t, ast.Name):
            add(t.id, value)
        elif isinstance(t, (ast.Tuple, ast.List)):
            for e in t.elts:
                target(e, None)
        elif isinstance(t, ast.Starred):
            target(t.value, None)

    for node in ast.walk(tree_):
        if isinstance(node, ast.Assign):
            for t in node.targets:
                target(t, node.value if isinstance(t, ast.Name) else None)
        elif isinstance(node, ast.AnnAssign):
            target(node.target, node.value)
        elif isinstance(node, ast.NamedExpr):
            target(node.target, node.value)
        elif isinstance(node, (ast.AugAssign, ast.For, ast.AsyncFor, ast.comprehension)):
            target(node.target, None)
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            for item in node.items:
                if item.optional_vars is not None:
                    target(item.optional_vars, ("with", item.context_expr)
                           if isinstance(item.optional_vars, ast.Name) else None)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            a = node.args
            for arg in a.posonlyargs + a.args + a.kwonlyargs + [x for x in (a.vararg, a.kwarg) if x]:
                add(arg.arg, None)
            if not isinstance(node, ast.Lambda):
                add(node.name, None)
        elif isinstance(node, ast.ClassDef):
            add(node.name, None)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                add((alias.asname or alias.name).split(".")[0], None)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            add(node.name, None)
        elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            add(node.name, None)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            add(node.rest, None)
    return out


def splat(call):
    return any(isinstance(a, ast.Starred) for a in call.args) or any(k.arg is None for k in call.keywords)


def memory_opener(node):
    """`sqlite3.connect(":memory:")`: one database argument (first positional, or `database=`), that one string literal,
    no splat, no other positional argument, no keyword beyond sqlite3.connect's own plain ones (no `factory`)."""
    if not (isinstance(node, ast.Call) and base.dotted(node.func) == "sqlite3.connect") or splat(node):
        return False
    db = node.args[:1] + [k.value for k in node.keywords if k.arg == "database"]
    if len(node.args) > 1 or len(db) != 1 or any(k.arg not in MEMORY_KEYWORDS for k in node.keywords):
        return False
    return isinstance(db[0], ast.Constant) and isinstance(db[0].value, str) and db[0].value == MEMORY


def escapes(part):
    """A path text that leaves the folder it lands in: it starts with `/` (os.path.join drops everything before an
    absolute part) or holds a `..` component."""
    return part.startswith("/") or ".." in part.split("/")


def inside_literal(node):
    """False for a string literal that escapes; True for anything else (a join part that is no literal stays
    admitted: residual (d))."""
    return not (isinstance(node, ast.Constant) and isinstance(node.value, str) and escapes(node.value))


def literal_prefix(node):
    """A `prefix` argument that keeps the folder inside the temp folder: absent, `None`, or a string literal that does
    not escape. Fail-closed (Q46): a prefix built from a name, a join or a call reads red, as `dir=` does."""
    return node is None or (isinstance(node, ast.Constant)
                            and (node.value is None or (isinstance(node.value, str) and not escapes(node.value))))


def maker(node, which=MAKERS):
    """`tempfile.mkdtemp()` or `tempfile.TemporaryDirectory()` with no `dir` (keyword or third positional) and a
    `prefix` (second positional or keyword) that is absent or a literal that stays inside: an absolute prefix names
    its own place and `../x-` climbs out, the same door `dir=` opens."""
    return (isinstance(node, ast.Call) and base.dotted(node.func) in which and not splat(node)
            and len(node.args) < 3 and base.kw(node, "dir") is None and literal_prefix(arg(node, 1, "prefix")))


def memory_names(binds):
    """Names whose every binding is a memory opener, by assignment or by `with ... as`."""
    return {n for n, vals in binds.items()
            if vals and all(v is not None and memory_opener(v[1] if isinstance(v, tuple) else v) for v in vals)}


def joined_on(node, names):
    """`os.path.join(<one of names>, ...)`, no later part a literal that escapes (`/etc`, `..`)."""
    return (isinstance(node, ast.Call) and base.dotted(node.func) == "os.path.join" and not splat(node)
            and bool(node.args) and isinstance(node.args[0], ast.Name) and node.args[0].id in names
            and all(inside_literal(a) for a in node.args[1:]))


def scratch_names(binds):
    """The least set of names whose every binding is a maker with no `dir` (the name a `with` binds from
    TemporaryDirectory included) or `os.path.join(<scratch name>, ...)`."""
    def scratch_value(v, names):
        if v is None:
            return False
        if isinstance(v, tuple):
            return maker(v[1], ("tempfile.TemporaryDirectory",))
        return maker(v) or joined_on(v, names)

    names = set()
    while True:
        grown = {n for n, vals in binds.items() if vals and all(scratch_value(v, names) for v in vals)}
        if grown == names:
            return names
        names = grown


def on_scratch(node, scratch):
    return (isinstance(node, ast.Name) and node.id in scratch) or joined_on(node, scratch)


def arg(call, pos, name):
    if len(call.args) > pos:
        return call.args[pos]
    k = base.kw(call, name)
    return k.value if k is not None else None


def admitted_r5(tree_):
    """(line, key) pairs the round-5 default lets through: a pair passes only when every call (or SQL literal) of that
    key starting on that line is in an admitted form."""
    binds = name_bindings(tree_)
    mem, scratch = memory_names(binds), scratch_names(binds)
    verdict, sql_on_memory = {}, set()

    def note(line, key, ok):
        verdict.setdefault((line, key), []).append(bool(ok))

    for node in ast.walk(tree_):
        if not isinstance(node, ast.Call):
            continue
        name, line = base.dotted(node.func), node.lineno
        method = node.func.attr if isinstance(node.func, ast.Attribute) else None
        if base.is_sqlite_opener(name):
            note(line, "opener", stores.read_only_opener(node) or memory_opener(node))
        elif name in MAKERS:
            note(line, "fs:" + name, maker(node))
        elif name in COPIERS:
            dst = arg(node, 1, "dst")
            note(line, "fs:" + name, not splat(node) and dst is not None and on_scratch(dst, scratch))
        elif name == "shutil.rmtree":
            path = arg(node, 0, "path")
            note(line, "fs:" + name, not splat(node) and isinstance(path, ast.Name) and path.id in scratch)
        elif method in base.SQL_METHODS:
            on_mem = isinstance(node.func.value, ast.Name) and node.func.value.id in mem
            if method == "commit":
                ok = on_mem and not node.args and not node.keywords
            else:
                sql = node.args[0] if node.args else None
                ok = (on_mem and isinstance(sql, ast.Constant) and isinstance(sql.value, str)
                      and not FILE_SQL.search(sql.value))
                if ok:
                    sql_on_memory.add(id(sql))
            note(line, "sql:" + method, ok)
        if base.open_mode_node(node)[0]:
            path = arg(node, 0, "file")
            ok = (isinstance(node.func, ast.Name) and node.func.id == "open" and not splat(node)
                  and path is not None and on_scratch(path, scratch))
            if base.opens_for_writing(node):
                note(line, "open", ok)
            if stores._names_a_jsonl(node):
                note(line, "jsonl", ok or stores.reads_the_record(node))
    for node in ast.walk(tree_):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and base.SQL_WRITE.search(node.value):
            note(node.lineno, "sql-literal", id(node) in sql_on_memory)
    return {k for k, v in verdict.items() if all(v)}


def walk_driver_extended_r5(text):
    """C-GATE-15 round 5: the round-4 store walk (the locked rules, the read-only opener, the record read, the SQL
    file writers) with the two routes of D16 let through, call by call: memory names and scratch names (Q46)."""
    problems = stores.walk_driver_extended_r4(text)
    try:
        tree_ = ast.parse(text)
    except SyntaxError:
        return problems
    admitted = admitted_r5(tree_)
    out = []
    for p in problems:
        for rx, key in KEYED:
            m = rx.match(p)
            if m and (int(m.group(1)), key(m)) in admitted:
                break
        else:
            out.append(p)
    return out


def check_static(head, case):
    """The case's text appended to `head`: a known-good draws no problem; a known-bad draws one holding its
    `problem_contains` on the line (within the appended text) that holds `line_of`."""
    app = base.mutate_text("", case["mutate"])
    text = head + app
    problems = walk_driver_extended_r5(text)
    if case["expect"]["walk_ok"]:
        assert problems == [], (case["name"], problems)
        return text
    base.assert_named_problem(case, problems)
    lo = case["expect"]["line_of"]
    assert app.count(lo) == 1, (case["name"], "line_of must name one line of the appended text", lo)
    line = text.count("\n", 0, len(head) + app.index(lo)) + 1
    want = case["expect"]["problem_contains"]
    assert any(p.startswith(f"line {line}: ") and want in p for p in problems), (
        case["name"], f"no problem holding {want!r} names line {line}", problems)
    return text


@pytest.mark.parametrize("case", r5_params("C-GATE-15", "static_mutants_r5"))
def test_C_GATE_15_r5_a_static_default_admits_memory_and_scratch_routes_only(case):
    """@claim C-GATE-15 (round 5 (5a), D16, Q46) — GREEN-TODAY, reads no driver: the amended static default on text
    fixtures (the locked sample driver text plus one appended shape). Known-good: the two stores replayed into a
    `:memory:` connection with CREATE TABLE and INSERT, constants only (kg4); a scratch folder from
    `tempfile.mkdtemp()`, the record copied in, `Ledger(<folder>)` and rebuild run there, the folder removed (kg5);
    writes and copies inside a `with tempfile.TemporaryDirectory() as` folder (kg6); a memory connection from a `with`
    (kg7): each draws no problem, while the round-4 walk refuses it (so the round-5 relaxation is what lets it
    through). Known-bad, each naming its line: a memory name also bound to a file opener, then an INSERT (kb17);
    `sqlite3.connect(":memory:" + x)` (kb18); ATTACH (kb19) and VACUUM INTO (kb20) through a memory connection; a copy
    aimed at the repository's record (kb21); `tempfile.mkdtemp(dir=repo)` (kb22); `Ledger(<scratch name>)` beside a
    write-mode open on the repository's `.truth/` path (kb23); SQL text held in a name on a memory connection (kb24); a
    scratch name also bound to the repository, then removed (kb25). Teeth: the walk faults W1-W8 of the fixture, planted
    in a scratch copy of this file, each turn their named entry the wrong colour."""
    text = check_static(base.SAMPLE_DRIVER, case)
    if case["expect"]["walk_ok"]:
        assert stores.walk_driver_extended_r4(text), (case["name"], "the round-4 walk passes it: it tests no relaxation")


@pytest.mark.parametrize("case", r5_params("C-GATE-15", "static_mutants_r5")
                         + [pytest.param(dict(c, name="r4_" + c["name"]), id="r4_" + c["name"])
                            for c in stores.lane_fixture("C-GATE-15")["static_mutants_r4"]]
                         + [pytest.param(dict(c, name="locked_" + c["name"]), id="locked_" + c["name"])
                            for c in base.fixture("C-GATE-15")["walk_cases"]])
def test_C_GATE_15_r5_a_real_driver_under_the_amended_default(tmp_path, case):
    """@claim C-GATE-15 (round 5 (5a)) — the real driver under the amended rules: unmutated it draws no problem; each
    round-5 shape appended to it reads as on the sample text (its named line inside the appended text); the round-4
    shapes (kg1-kg3, kb1-kb16) and the locked walk cases (c1)-(c12) keep their colour under the round-5 walk, (c3) the
    `ledger.db` literal accepted as in round 4 (rule (d) retired). Today: GREEN (derived and measured: revision 2 holds
    no sqlite3 call and no tempfile call); teeth: a driver copy that opens the index with a plain `sqlite3.connect`,
    or keeps a scratch folder name that is also bound to the repository, reads red."""
    if case["name"] == "locked_c3_ledger_db_literal":
        case = dict(case, expect={"walk_ok": True})
    real = base.read_text(base.SCRIPT)
    assert walk_driver_extended_r5(real) == [], ("the unmutated driver", walk_driver_extended_r5(real))
    if "line_of" in case["expect"]:
        check_static(real, case)
    else:
        stores._check_walk_case(walk_driver_extended_r5(stores._real_with(tmp_path, case)), case)


# =====================================================================================================================
# C-GATE-15 · round 5 (5b): every run leaves the temp folder empty
# =====================================================================================================================
def run_with_env(site, flags, checker, env):
    p, _ = site.run_driver(site.driver_cmd(flags, checker=checker), env=env)
    return p


@pytest.mark.parametrize("case", r5_params("C-GATE-15"))
def test_C_GATE_15_r5_b_every_run_leaves_the_temp_folder_empty(site, case):
    """@claim C-GATE-15 (round 5 (5b), R-GATE-08) — with TMPDIR set to a fresh, empty folder under tmp_path in the
    driver's environment (every run of the case, setup included, gets it): after a PASSROW, a forced pass row whose
    checker prints its TMPDIR (the stored report is that folder and a newline: the driver's environment held the
    value and handed it on), a skip, a `ledger_stale` refusal (the index removed), a resume-only hit, and an
    inspection row through INSPECT with a stating report each reach their outcome, and the folder is empty after
    each (it is asserted to exist and be empty before). Today: GREEN on the pass row, the skip and the resume-only run
    (revision 2 makes no temp file; teeth: M111, a `tempfile.mkdtemp()` left behind, planted in a copy of today's
    driver); RED on the `ledger_stale` run (revision 2 runs the checker and lands a row) and the inspection run (the
    PROBE: no input_stamp)."""
    case = site.expand(case)
    tmpdir = os.path.join(site.base, "tmpdir")
    os.makedirs(tmpdir)
    env = {"TMPDIR": tmpdir}
    state = {}

    def empty(when):
        assert os.path.isdir(tmpdir) and os.listdir(tmpdir) == [], (when, "the temp folder holds", os.listdir(tmpdir))

    for step in case["setup"]:
        empty("before setup")
        if step.get("passrow"):
            p = run_with_env(site, base.DEFAULT_FLAGS, base.OK, env)
            obj = base.parse_one_object(p.stdout)
            assert (p.returncode, obj.get("status"), obj.get("row_id")) == (0, "pass", 1), ("PASSROW", p.returncode, obj)
        elif "rm" in step:
            os.remove(site.path(step["rm"]))
        elif step.get("probe"):
            p = run_with_env(site, probe_flags(), None, env)
            obj = base.parse_one_object(p.stdout)
            assert p.returncode == 0 and isinstance(obj.get("input_stamp"), str), (
                "PROBE: the resume-only answer holds no input_stamp", p.returncode, sorted(obj))
            state["probe"] = (obj["input_hash"], obj["input_stamp"])
        else:
            raise AssertionError(f"unknown setup step {step}")
        empty(f"after setup step {step}")
    empty("before the run")
    exp, mode = case["expect"], case["mode"]
    if mode == "checker":
        flags = list(base.DEFAULT_FLAGS) + (["--force"] if case["force"] else [])
        checker = case["checker"]
    elif mode == "resume-only":  # on the PASSROW's own stage: a hit
        flags, checker = list(base.DEFAULT_FLAGS) + ["--resume-only"], None
    else:
        assert mode == "inspection", mode
        h, s = state["probe"]
        report = write_stating_report(site, case["inspection"], "r5-tmpdir-report.md")
        flags = ["--stage", STAGE_I] + jt.input_flags(base.DEFAULT_FLAGS) + jt.inspect_tail(case["inspection"], report,
                                                                                             h, s)
        checker = None
    p = run_with_env(site, flags, checker, env)
    obj = base.parse_one_object(p.stdout)
    seen = (p.returncode, obj.get("error"), obj.get("skipped"), obj.get("status"), obj.get("row_id"))
    outcome = exp["outcome"]
    if outcome in ("row", "inspection_row"):
        assert seen[0] == 0 and seen[2:] == (False, "pass", exp["row_id"]), (case["name"], seen)
        rec = base.gate_records(site.repo)[-1][1]
        if outcome == "row":
            assert rec["report"] == tmpdir + "\n", ("the checker saw another TMPDIR", rec["report"], tmpdir)
        else:
            assert rec["checker"] == "inspection" and rec["model"] == case["inspection"]["model"], rec
    elif outcome in ("skip", "resume"):
        assert seen[0] == 0 and seen[2] is True and "error" not in obj, (case["name"], seen)
        assert obj["mode"] == mode, obj["mode"]
    else:
        assert outcome == "stale", outcome
        assert seen[0] == 2 and isinstance(seen[1], str) and seen[1].startswith(exp["error_prefix"]), (case["name"],
                                                                                                         seen)
    if outcome != "row":
        assert not os.path.exists(site.sentinel), "a checker started"
    empty("after the run")


# =====================================================================================================================
# C-GATE-15 · review of round 5: a scratch name cannot leave its folder, and a refusal or a fault leaves the temp folder
# empty (fixtures/known-bad/C-GATE-15.fault.json)
# =====================================================================================================================
def fault15_fixture():
    """`C-GATE-15.fault.json`: the review's static entries (the form of `static_mutants_r5`) and its fault runs. Every
    entry names its colour (a RED entry its red_reason) and the faults (`teeth`) that turn it the wrong colour, each
    described in `faults`; a GREEN-today run also names its `today_teeth`, faults planted in a copy of today's driver."""
    fx = base.fixture("C-GATE-15.fault")
    assert fx.get("claim") == "C-GATE-15" and fx.get("why") and fx.get("faults"), fx.get("claim")
    seen = set()
    for key in ("static_mutants_fault", "fault_runs"):
        assert fx.get(key), key
        for c in fx[key]:
            assert c.get("name") and c["name"] not in seen, (key, c.get("name"), "names are unique")
            seen.add(c["name"])
            assert c.get("why") and c.get("today") in COLOURS, c["name"]
            assert (c["today"] == "RED") is bool(c.get("red_reason")), (c["name"], "RED needs a red_reason")
            assert c.get("teeth") and set(c["teeth"]) <= set(fx["faults"]), (c["name"], "every tooth is a described fault")
            if key == "fault_runs" and c["today"] == "GREEN":
                assert c.get("today_teeth"), (c["name"], "a GREEN-today run names its today_teeth")
    return fx


def fault15_params(key):
    return [pytest.param(c, id=c["name"]) for c in fault15_fixture()[key]]


@pytest.mark.parametrize("case", fault15_params("static_mutants_fault"))
def test_C_GATE_15_r5_review_a_scratch_name_cannot_leave_its_folder(case):
    """@claim C-GATE-15 (round 5 review, (5a), D16, Q46) — GREEN-TODAY, reads no driver for the sample head and the real
    driver's text for the second (revision 2 holds no tempfile call): the amended default on each entry appended to the
    locked sample driver text and to the driver under test. Known-good (kg8): a scratch folder with a literal `prefix`,
    a join on a name bound to a join, and a copy into a join whose last part is a name; no problem, while the round-4
    walk refuses it. Known-bad, each naming its line: `os.path.join(<scratch>, \"/etc/hosts\")` (the join drops the
    scratch folder) behind a copy (kb26); a `..` part behind a write-mode open (kb27) and behind `shutil.rmtree` (kb28);
    a maker with an absolute `prefix` (kb29), a `..` prefix (kb30), a prefix the walk cannot read (kb31), an absolute
    prefix in the second positional place (kb32); a join with a `*parts` argument (kb33); a maker with `dir` as the
    third positional argument (kb34); a maker with a `*args` (kb35) or `**opts` (kb36) argument; a `..` component in
    the middle of a join part (kb37). Teeth: the walk faults X-join-abs, X-join-dotdot, X-join-splat, X-maker-abs,
    X-maker-dotdot, X-maker-name, X-maker-kwonly, X-maker-posdir, X-strict-part, X-maker-splat and X-dotdot-lead of the
    fixture, planted in a scratch copy of this file, each turn their named entries the wrong colour."""
    text = check_static(base.SAMPLE_DRIVER, case)
    if case["expect"]["walk_ok"]:
        assert stores.walk_driver_extended_r4(text), (case["name"], "the round-4 walk passes it: it tests no relaxation")
    real = base.read_text(base.SCRIPT)
    assert walk_driver_extended_r5(real) == [], ("the unmutated driver", walk_driver_extended_r5(real))
    check_static(real, case)


@pytest.mark.parametrize("case", fault15_params("fault_runs"))
def test_C_GATE_15_r5_b_review_a_refusal_or_a_fault_leaves_the_temp_folder_empty(site, case):
    """@claim C-GATE-15 (round 5 review, (5b), R-GATE-08) — the temp-folder pin on the paths the five runs of (5b) do not
    take, with TMPDIR set to a fresh, empty folder under tmp_path in the driver's environment (every run of the case,
    setup included): after a PASSROW whose record then ends in a half line `{\"op\":` (fr1) or holds `\"id\": true` on
    line 1 (fr2) the run refuses `ledger_stale: unreplayable line <n>: `, exit 2, no checker; through a SCRIPTS_COPY with
    RAISING_LEDGER (fr3), STORED_RAISING_LEDGER (fr4) or POISONED_RETURN (fr5) and a checker that passes the run ends in
    its fault path (fr3, fr4: the plant fired, `RuntimeError` in stdout or on stderr; fr5 allows two answers and asks no
    evidence). The folder is asserted to exist and be empty before the setup, after each setup step, before the run and
    after it. Today: RED on fr1 and fr2 (revision 2 never reads the record and skips); GREEN on fr3-fr5 (revision 2
    makes no temp file and its fault path is a traceback; teeth: T-leak-end, a `tempfile.mkdtemp()` made before the gate
    write and removed after the answer printed, planted in a copy of today's driver). Teeth of a revision-9 stand-in:
    X-leak-notjson (fr1), X-leak-id (fr2), X-leak-append (fr3, fr4), X-leak-catchall (fr5); the five runs of (5b) stay
    green under each of them."""
    case = site.expand(case)
    tmpdir = os.path.join(site.base, "tmpdir")
    os.makedirs(tmpdir)
    env = {"TMPDIR": tmpdir}

    def empty(when):
        assert os.path.isdir(tmpdir) and os.listdir(tmpdir) == [], (when, "the temp folder holds", os.listdir(tmpdir))

    for step in case["setup"]:
        empty("before setup")
        if step.get("passrow"):
            p = run_with_env(site, base.DEFAULT_FLAGS, base.OK, env)
            obj = base.parse_one_object(p.stdout)
            assert (p.returncode, obj.get("status"), obj.get("row_id")) == (0, "pass", 1), ("PASSROW", p.returncode, obj)
        else:
            stores.apply_setup(site, step, {})  # an edit of the record: no driver run
        empty(f"after setup step {step}")
    empty("before the run")
    script = make_copy(site, case["plant"], "planted") if case["plant"] else None
    p, _ = site.run_driver(site.driver_cmd(list(base.DEFAULT_FLAGS), checker=case["checker"], script=script), env=env,
                           script=script)
    exp = case["expect"]
    if exp["outcome"] == "stale":
        error = base.parse_one_object(p.stdout).get("error")
        assert p.returncode == 2 and isinstance(error, str) and error.startswith(exp["error_prefix"]), (
            case["name"], p.returncode, error)
        assert not os.path.exists(site.sentinel), "a checker started"
    else:
        assert exp["outcome"] == "fault", exp
        if exp["fired"]:
            assert b"RuntimeError" in p.stdout + p.stderr, (
                case["name"], "the planted fault never fired", p.returncode, p.stdout[-200:], p.stderr[-200:])
    empty("after the run")


# =====================================================================================================================
# C-GATE-14, C-GATE-19, C-GATE-20 · round 5: the carries re-run with a stating report
# =====================================================================================================================
def round4_test(case, name):
    """The round-4 carry test (test_gate_phase_r4_carry.py) this round-5 carry re-runs as it stands, its descriptor
    stated (claims 0.8: the carry keeps every assertion). It sits in the round-5 superseded table: the retire commit
    that removes it must move this carry first, and until then a missing one fails here, loudly, by name."""
    assert case.get("reruns") == name, ("the descriptor names another round-4 test", case.get("reruns"), name)
    fn = getattr(carry, name, None)
    assert callable(fn), ("the round-4 carry test this round-5 carry re-runs is gone", name)
    return fn


def carried(case):
    """The round-4 entry (or case) a round-5 carry names: {"file", "key", "case"} in a fixture file."""
    ref = case["carries"]
    found = [c for c in base.fixture(ref["file"])[ref["key"]] if c.get("name") == ref["case"]]
    assert len(found) == 1, ("the carried round-4 entry is gone or named twice", ref, len(found))
    return copy.deepcopy(found[0])


def state_every_inspection(value, counter):
    """The round-5 carry rule over a descriptor: every inspection that carries `report_text` gets it behind the line
    `verdict: <its --status>` and one newline, byte for byte; nothing else changes. Counts what it stated."""
    if isinstance(value, list):
        return [state_every_inspection(v, counter) for v in value]
    if not isinstance(value, dict):
        return value
    out = {}
    for k, v in value.items():
        if k == "inspection" and isinstance(v, dict):
            assert v.get("report_text") is not None and not carry.insp_lane.REPORT_SHAPES & set(v), (
                "a carried row case reads its report from report_text", v)
            v = dict(v, report_text=stating_text(v["status"], v["report_text"]))
            counter.append(v["report_text"])
        out[k] = state_every_inspection(v, counter)
    return out


def stated_locked_cases(monkeypatch):
    """carry.locked_case, stated: the round-4 carry tests read their locked case through it."""
    counter, original = [], carry.locked_case
    monkeypatch.setattr(carry, "locked_case", lambda ref: state_every_inspection(original(ref), counter))
    return counter


def last_report_states(site, status):
    """The report file the last inspection line handed the driver states `status` (computed here from its bytes)."""
    assert site.last_report and os.path.isfile(site.last_report), ("no report file handed out", site.last_report)
    with open(site.last_report, "rb") as f:
        raw = f.read()
    assert states(raw, status), ("the carried report does not state its status", raw[:120])
    return raw


def assert_rows_store_the_file(site, raws, author="fable"):
    """Every inspection row's stored report is the file as written (claims 0.8), in row order."""
    recs = [r for _, r in base.gate_records(site.repo) if r["checker"] == "inspection"]
    assert [r["report"] for r in recs] == [stored_report(author, raw) for raw in raws], (
        "the stored reports are not the files as written", [r["report"] for r in recs])


@pytest.mark.parametrize("case", r5_params("C-GATE-14"))
def test_C_GATE_14_r5_carry_mixed_ledger_with_a_stating_report(site, monkeypatch, case):
    """@claim C-GATE-14 (round 5, carry) — the two locked mixed-ledger tests through their round-4 carry (the
    inspection row as an INSPECT line with one PROBE right before it, KS for every object), with the descriptor they
    read stated: `mixed.inspection.report_text` becomes `verdict: fail`, one newline, then the locked `reasons\\n`.
    Every locked step and assertion stands: a driver OK row, a `ledger.py gate` row and the driver inspection row,
    `log` ids 1-3, `rebuild` replays 3, `orphans` as before; the inspection row's stored report, which the locked tests
    compute from the descriptor, is the file as written. Today: RED at the PROBE (no input_stamp)."""
    counter, loaded = [], []
    for module in (base, jl):
        original = module.fixture

        def load(cid, original=original):
            fx = original(cid)
            if cid == case["states"]["file"]:
                fx = dict(fx, **{case["states"]["key"]: state_every_inspection(fx[case["states"]["key"]], counter)})
                loaded.append(cid)
            return fx
        monkeypatch.setattr(module, "fixture", load)
    round4_test(case, "test_C_GATE_14_r4_carry_c_mixed_ledger_with_an_inspect_row")(site, monkeypatch, carried(case))
    assert loaded == [case["states"]["file"]] and len(counter) == 1, ("the carry stated no single inspection", loaded,
                                                                      counter)
    raw = last_report_states(site, "fail")
    assert raw == counter[0].encode("utf-8"), "the report file is not the stated descriptor text"
    assert_rows_store_the_file(site, [raw])


@pytest.mark.parametrize("case", r5_params("C-GATE-20"))
def test_C_GATE_20_r5_carry_c2_inspection_twice_with_a_stating_report(site, monkeypatch, case):
    """@claim C-GATE-20 (round 5, carry) — `c2_inspection_twice` through its round-4 carry with its report stated
    (`verdict: pass`, one newline, `fine\\n`): one INSPECT line run twice gives rows 1 and 2 equal minus id and at in the
    record and the index, two answers equal but for row_id (input_stamp included), resume null, KS; both rows store the
    file as written. Today: RED at the PROBE (no input_stamp)."""
    counter = stated_locked_cases(monkeypatch)
    round4_test(case, "test_C_GATE_20_r4_carry_c2_inspection_twice_gives_equal_rows_and_objects")(site, monkeypatch,
                                                                                                   carried(case))
    assert len(counter) == 1, ("the carry stated no single inspection", counter)
    raw = last_report_states(site, "pass")
    assert_rows_store_the_file(site, [raw, raw])


@pytest.mark.parametrize("case", [p for p in r5_params("C-GATE-19") if p.values[0]["kind"] == "scripts_copy"])
def test_C_GATE_19_r5_carry_scripts_copy_endings_with_a_stating_report(site, monkeypatch, case):
    """@claim C-GATE-19 (round 5, carry) — (4d), (4r) and (4j) through their round-4 test with the report stated: the
    case reaches its ending (a pass row, a fail row, `inputs_changed` after a stating report, which a report that
    states nothing would never reach: token 4 comes first), the copy's listing reads as copied, `.truth/` holds three
    names at most, nothing outside G/.truth/ moved (the report file included: bytes, mode, mtime); each row stores the
    file as written. Today: RED at the PROBE (no input_stamp)."""
    counter = []
    stated = state_every_inspection(carried(case), counter)
    assert len(counter) == 1, counter
    round4_test(case, "test_C_GATE_19_r4_scripts_folder_unchanged_and_truth_holds_three_names")(site, monkeypatch,
                                                                                                 stated)
    insp = stated["run"]["inspection"]
    raw = last_report_states(site, insp["status"])
    assert_rows_store_the_file(site, [raw] if stated["expect"]["rows_added"] == 1 else [])


@pytest.mark.parametrize("case", [p for p in r5_params("C-GATE-19") if p.values[0]["kind"] == "house"])
def test_C_GATE_19_r5_carry_h_inspection_with_a_stating_report(site, monkeypatch, case):
    """@claim C-GATE-19 (round 5, carry) — the locked (h) inspection-pass case through its round-4 carry with its
    report stated: the locked check_outcome holds (one row, checker inspection, TREE(G) and the input mtimes equal,
    cwd, HOME and XDG_CACHE_HOME empty, resume null, KS), its stored-report test computed from the file as written.
    Today: RED at the PROBE (no input_stamp)."""
    counter = stated_locked_cases(monkeypatch)
    round4_test(case, "test_C_GATE_19_r4_carry_h_inspection_leaves_tree_cwd_and_home_alone")(site, monkeypatch,
                                                                                              carried(case))
    assert len(counter) == 1, counter
    assert_rows_store_the_file(site, [last_report_states(site, "pass")])


@pytest.mark.parametrize("case", [p for p in r5_params("C-GATE-19") if p.values[0]["kind"] == "report_file"])
def test_C_GATE_19_r5_carry_m_report_file_reads_equal_after_each_run(site, monkeypatch, case):
    """@claim C-GATE-19 (round 5, carry) — the (m1) pass and (m2) fail worlds with REPORT_RAW (CRLF, trailing blanks,
    a tab, invalid UTF-8, no final newline; mode 0640, aged mtime) behind a verdict line that states the run's
    --status, and the `report_unreadable` refusals the claim includes (m1u: REPORT_RAW alone, which states nothing;
    m2u: `verdict: pass` under --status fail), each as an INSPECT line on spec-inspection: the report file keeps its
    bytes, mode, mtime and change time, nothing else under tmp_path outside G/.truth/ moved, `.truth/` holds the
    ledger's files only, the outcome is the locked one (a row) or the refusal (exit 2, status null, no row), and a row
    stores the file as written. Today: RED at the PROBE (no input_stamp)."""
    carry.carry_world(monkeypatch)
    entry = carried(case)
    locked = iso.prepare(site, carry.carried_iso_case(entry))
    run, insp = locked["run"], locked["inspection"]
    body = bytes.fromhex(locked["report_hex"])
    assert body == iso.REPORT_RAW, "the locked report bytes drifted from REPORT_RAW"
    other = "fail" if insp["status"] == "pass" else "pass"
    data = {"stating": VL(insp["status"]).encode("ascii") + b"\n" + body, "no_verdict_line": body,
            "other_verdict": VL(other).encode("ascii") + b"\n" + body}[case["report"]]
    assert states(data, insp["status"]) is (case["report"] == "stating"), ("the planted report's reading", data[:40])
    exp = case["expect"] or locked["expect"]
    report = iso.write_report(site, locked["report_name"], data)
    flags = list(run["flags"]) + ["--inspection", "--model", insp["model"], "--independent-of", insp["independent_of"],
                                  "--status", insp["status"], "--report-file", report]
    cmd = carry.probed(site, site.driver_cmd(flags), base.flag_inputs(run["flags"]))
    before = os.stat(report)
    m = iso.measure(site, cmd)
    after = os.stat(report)
    rel = os.path.relpath(report, site.base)
    assert m.before.get(rel) == ("file", base.sha256_bytes(data), iso.REPORT_MODE, iso.PAST_NS), m.before.get(rel)
    iso.assert_world_untouched(site, m)
    with open(report, "rb") as f:
        assert f.read() == data, "the report file's bytes changed"
    assert (stat.S_IMODE(after.st_mode), after.st_mtime_ns, after.st_ctime_ns, after.st_ino) == (
        stat.S_IMODE(before.st_mode), before.st_mtime_ns, before.st_ctime_ns, before.st_ino), (
        "the report file's mode, times or inode moved", before, after)
    iso.assert_truth_holds_ledger_files_only(site)
    iso.assert_outcome(m, exp, case["name"])
    assert_rows_store_the_file(site, [data] if exp["rows_added"] == 1 else [], insp["independent_of"])


def test_C_GATE_19_r5_stating_report_helpers_say_no():
    """@claim C-GATE-19 (round 5, claims 0.8) — GREEN-TODAY, reads no driver: the carries' own reading of a stating
    report says no where 0.8 does. `verdict: pass` + a body states pass and not fail; so do the line with blanks round
    it, a CRLF line end and a lone line with no newline; the other verdict, a capital, a trailing word or full stop, a
    leading byte-order mark, a later line, an empty file and REPORT_RAW state nothing; stating_text puts the body after
    one newline byte for byte, and stored_report is `independent_of: <author trimmed>` + the whole text.
    Review (2026-11-12): the first line ends at `\\n` alone and the blanks are everything `str.isspace()` accepts
    (claims 0.8), so a first line cut at any other line boundary (`str.splitlines`: `\\r`, `\\x0b`, `\\x85`, U+2028)
    or stripped of ASCII blanks only reads wrong here; seventeen planted faults of the helpers turn this test red."""
    assert states(b"verdict: pass\nfine\n", "pass") and not states(b"verdict: pass\nfine\n", "fail")
    for good in (b" verdict: pass \r\nx", b"verdict: pass\r\n", b"verdict: pass", b"\tverdict: pass\x0b\n",
                 "\u00a0verdict: pass\u2003\n".encode(), b"\x1cverdict: pass\x1f\nx", "\x85verdict: pass\n".encode()):
        assert states(good, "pass"), good
    for bad in (b"verdict: fail\n", b"Verdict: pass\n", b"verdict: pass, with notes\n", b"verdict: pass.\n",
                b"\xef\xbb\xbfverdict: pass\n", b"# Report\nverdict: pass\n", b"", b"verdict:  pass\n", iso.REPORT_RAW,
                b"verdict: pass\x0bmore\n", b"verdict: pass\rmore\n", "verdict: pass\u2028more\n".encode()):
        assert not states(bad, "pass"), bad
    assert stating_text("fail", "reasons\n") == "verdict: fail\nreasons\n"
    raw = stating_text("pass", "a\r\nb\t").encode("utf-8") + b"\xff"
    assert stored_report(" fable\t", raw) == "independent_of: fable\nverdict: pass\na\r\nb\t�"
    counter = []
    case = {"run": {"inspection": {"status": "fail", "report_text": "no\n"}}, "pre_runs": [{"inspection": None}]}
    assert state_every_inspection(case, counter)["run"]["inspection"]["report_text"] == "verdict: fail\nno\n"
    assert counter == ["verdict: fail\nno\n"] and case["run"]["inspection"]["report_text"] == "no\n"
