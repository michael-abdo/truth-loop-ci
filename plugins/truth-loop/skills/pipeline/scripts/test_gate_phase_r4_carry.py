"""Round 4 (gate-phase spec revision 7), the carry lane: tests for gate_phase.py that keep the locked claims true in
the revision-7 shape, and that the driver writes nothing into its own scripts folder.

Claims: docs/specs/gate-phase-claims.md, section 0.7 (round-4 definitions, the carry rule, the twin rule) and the
"Round 4" paragraph of each claim this lane holds:
  C-GATE-19  round-4 predicate (R-GATE-08): for every outcome the recursive listing of SCRIPTS_COPY (names, bytes,
             modes) reads the same before and after a run made with -I and without -B, and `.truth/` holds no name
             beyond ledger.jsonl, ledger.db and .gitignore after any run, the refusals of tokens 5 to 8 included:
             cases (4a)-(4t) of the claim: (4a)-(4h) the first eight endings, (4i) and (4j) tokens 5 and 7,
             (4k)-(4r) the endings the predicate names that those never reach (a fail row, a timeout, a checker that
             cannot start, tokens 1 to 4, an inspection fail row) and (4s), (4t) the help runs (`--help`, `-h`,
             R-GATE-01 (k)), each with a stray write on that one ending as its teeth.
  C-GATE-03, C-GATE-04, C-GATE-05, C-GATE-14, C-GATE-18, C-GATE-20, C-GATE-22, C-GATE-23, C-GATE-24 (and the locked
             inspection and resume-only cases of C-GATE-19): "predicate unchanged"; every LOCKED case that runs
             --inspection or --resume-only re-runs in the 0.7 shape and keeps its other assertions. An inspection
             case runs on a stage that ends in -inspection (a locked one on another stage moves to STAGE_I), its two
             --expect-* flags carry the values of a PROBE made right before the row call, and key-set asserts use
             assert_ks (KS). The carry lists live in fixtures/known-bad/<claim id>.carry.json under `carry`; each
             entry names the locked case or test it carries, whether the carry moved a stage, `today` and `why`.
             C-GATE-03, C-GATE-04 and C-GATE-05 hold no such locked case (the grep of 0.7 finds only words after
             `--` in C-GATE-03); their round-4 cases (`round4_cases`) pin the places revision 7 meets their
             unchanged predicates: the revision-7 words after the first `--` belong to the checker (C-GATE-03), a
             skip leaves `.truth/` exactly as it was now that the driver reads both stores (C-GATE-04), and --force
             changes nothing but the skip decision, so it never carries a run past a record and an index out of step
             (C-GATE-05: the round-4 sentence "bring the stores in step first or expect ledger_stale").

How the carry runs: a locked lane test whose only revision-2 assumption is its key-set helper re-runs as it stands,
with that helper swapped for one that asserts KS on the whole object and then the locked value rules on the object
minus `input_stamp` (`carry_world`). A locked case whose command line must change (a stage move, a PROBE before the
row call) runs through this file's own driver of the case and then the locked lane's own check functions. Nothing
here copies a shared helper: the locked module and the lane modules beside it are imported.

Aging and the stamp: R-GATE-02's `input_stamp` hashes the inputs' change times, and os.utime, which C-GATE-19's world
walk uses to age every file to PAST_NS, moves a file's change time. So in this file the aging ages a file only while
its mtime is not yet PAST_NS (`age_new_files`), and every PROBE comes after the first aging: the inputs keep the
change time the PROBE read, and files that appear later (oracle copies, report files) still get the aged mtime the
world walk's precondition asks for.

Evidence floor (claims 0.6): every driver run is its own `[sys.executable, "-I", SCRIPT, ...]` process against a temp
repo under tmp_path, launched from an empty directory with HOME and XDG_CACHE_HOME pointed at empty directories; the
test reads the exit code, the stdout JSON parsed whole and both ledger stores itself; resume, log and rebuild answers
come from ledger.py run as its own `python3 -I` process. Nothing imports the driver or ledger.py in-process.

Today (the driver at revision 2, commit 6efa782): no object carries `input_stamp` and the parser knows neither
--expect-* flag, so every carried inspection case reads RED at its PROBE and every carried resume-only case on the KS
key set; C-GATE-19 (4c), (4d), (4g), (4j), (4o), (4p), (4q), (4r) and C-GATE-05's case read RED on the outcome revision
7 adds or at the PROBE. GREEN today: C-GATE-19 (4a), (4b), (4e), (4f), (4h), (4i), (4k), (4l), (4m), (4n), (4s), (4t), C-GATE-03's and
C-GATE-04's cases and the self-checks; each one's teeth are the planted fault its descriptor names (GATE_PHASE_SCRIPT
pointed at a scratch copy of the driver named gate_phase.py with ledger.py beside it, as in test_gate_phase.py;
SCRIPTS_COPY copies from that folder).
"""
import ast
import copy
import os
import re
import shutil
import stat
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import test_gate_phase as base  # noqa: E402  the locked module: its helpers, never its tests by name
import test_gate_phase_inspection as insp_lane  # noqa: E402
import test_gate_phase_isolation as iso  # noqa: E402
import test_gate_phase_json_ledger as jl  # noqa: E402
import test_gate_phase_refuse_input as ri  # noqa: E402
import test_gate_phase_resume_status as rs  # noqa: E402
from test_gate_phase import plugin_ledger_untouched  # noqa: E402,F401  suite-wide guard: the plugin's ledger never changes

STAGE_I = "spec-inspection"  # 0.7: the round-4 inspection stage
HELP_FLAG = {"4s_help_long": "--help", "4t_help_short": "-h"}  # C-GATE-19 (4s), (4t): the one flag each adds to (4a)'s line
INPUT_STAMP_MODES = ("resume-only", "inspection")  # 0.7 KS: input_stamp in these two modes, error objects included
COLOURS = ("RED", "GREEN")
LEDGER_NAMES = frozenset({"ledger.jsonl", "ledger.db", ".gitignore"})  # R-GATE-08: what `.truth/` may hold
CARRY_IDS = ("C-GATE-03", "C-GATE-04", "C-GATE-05", "C-GATE-14", "C-GATE-18", "C-GATE-19", "C-GATE-20", "C-GATE-22",
             "C-GATE-23", "C-GATE-24")
LANE_MODULES = {"test_gate_phase": base, "test_gate_phase_isolation": iso, "test_gate_phase_json_ledger": jl,
                "test_gate_phase_refuse_input": ri, "test_gate_phase_inspection": insp_lane}

# the locked key-set helpers, bound before any test swaps them (carry_world)
BASE_ASSERT_K13 = base.assert_k13
ISO_ASSERT_K13 = iso.assert_k13
ISO_RESUME_ANSWER_PROBLEMS = iso.resume_answer_problems
RI_ASSERT_K13 = ri.assert_k13
JL_ASSERT_K13 = jl.assert_k13


# ---- this lane's descriptors ---------------------------------------------------------------------------------------
def carry_fixture(cid):
    """`<claim id>.carry.json`: `round4_cases` (new cases) and `carry` (locked cases or tests re-run in the 0.7
    shape); every entry has a `why` and a colour, and a RED entry the assertion seen failing today."""
    fx = base.fixture(f"{cid}.carry")
    assert fx["claim"] == cid and fx.get("why"), (cid, fx.get("claim"))
    for key in ("round4_cases", "carry"):
        for e in fx.get(key, []):
            assert e.get("why") and e.get("today") in COLOURS, (cid, key, e.get("name"))
            assert (e["today"] == "RED") is bool(e.get("red_reason")), (cid, e["name"], "RED needs a red_reason")
    return fx


def entries(cid, key, kind=None):
    return [pytest.param(e, id=e["name"]) for e in carry_fixture(cid).get(key, [])
            if kind is None or e.get("kind") == kind]


# Retire commit (round 5), claims round-5 row `test_gate_phase_r4_carry.py::test_C_GATE_19_r4_scripts_folder_...`
# (R-GATE-07 K-7: a row lands, or token 7 fires, only on a report that states its status): these entries leave the
# round-4 run of their test. Each stays in its fixture and runs on, the report stated, in test_gate_phase_r5_fault.py
# (test_C_GATE_19_r5_carry_scripts_copy_endings_with_a_stating_report, test_C_GATE_19_r5_carry_m_report_file_reads_
# equal_after_each_run), which re-runs the round-4 tests by name.
R5_RETIRED = {("C-GATE-19", "round4_cases"): ("4d_inspection_row", "4r_inspection_fail", "4j_inputs_changed"),
              ("C-GATE-19", "carry"): ("m1_inspection_pass_report_file", "m2_inspection_fail_report_file")}


def kept_entries(cid, key, kind=None):
    """entries() less the round-5 retired names of (cid, key), each of which must exist, so a rename shows."""
    retired = R5_RETIRED[(cid, key)]
    found = entries(cid, key, kind)
    assert set(retired) <= {e.values[0]["name"] for e in entries(cid, key)}, ("a retired entry was renamed", retired)
    return [e for e in found if e.values[0]["name"] not in retired]


def locked_case(ref):
    """The locked descriptor case a carry entry names: {"file": <descriptor stem>, "key": <list>, "case": <name>}, or
    {"file", "key"} for a value that is no list (C-GATE-24's `resume_only_launch`)."""
    value = base.fixture(ref["file"])[ref["key"]]
    if "case" not in ref:
        return copy.deepcopy(value)
    found = [c for c in value if c.get("name") == ref["case"]]
    assert len(found) == 1, ("the carried locked case is gone or named twice", ref, len(found))
    return copy.deepcopy(found[0])


def locked_test(entry):
    fn = getattr(LANE_MODULES[entry["module"]], entry["test"], None)
    assert callable(fn), ("the carried locked test is gone", entry["module"], entry["test"])
    return fn


def stage_for(flags, inspection):
    """The carry rule on one command line: an inspection runs on a stage that ends in -inspection (a locked one on
    another stage moves to STAGE_I). A checker-mode line on such a stage would move off it; this lane holds none, so
    meeting one is a red (never a silent pass). Returns (flags, moved)."""
    flags = list(flags)
    i = flags.index("--stage") + 1
    if inspection and not flags[i].endswith("-inspection"):
        flags[i] = STAGE_I
        return flags, True
    assert inspection or "--resume-only" in flags or not flags[i].endswith("-inspection"), (
        "a checker-mode line on an inspection stage: the carry must move it off, and no case of this lane has one",
        flags)
    return flags, False


def carried_lane_case(entry):
    """A locked case in the house shape (flags, checker, inspection, pre_runs, expect), its stages moved by the carry
    rule; the descriptor's `stage_moved` must say what the rule did."""
    case = locked_case(entry["from"])
    moved = False
    for pre in case.get("pre_runs", []):
        flags = pre.get("flags") or [f for f in case["flags"] if f != "--force"]
        pre["flags"], m = stage_for(flags, pre.get("inspection") is not None)
        moved |= m
    case["flags"], m = stage_for(case["flags"], case.get("inspection") is not None)
    moved |= m
    assert moved is entry["stage_moved"], (entry["name"], "stage_moved disagrees with the carry rule", moved)
    return case


def carried_iso_case(entry):
    """A locked isolation-lane case (`run` holds the flags; the inspection sits in `run` or beside it), carried."""
    case = locked_case(entry["from"])
    moved = False
    for pre in case.get("pre_runs", []):
        pre["flags"], m = stage_for(pre["flags"], pre.get("inspection") is not None)
        moved |= m
    run = case["run"]
    run["flags"], m = stage_for(run["flags"], (run.get("inspection") or case.get("inspection")) is not None)
    moved |= m
    assert moved is entry["stage_moved"], (entry["name"], "stage_moved disagrees with the carry rule", moved)
    return case


# ---- KS (0.7) --------------------------------------------------------------------------------------------------------
def ks(mode, pinned, error):
    """0.7 KS: K13, plus `pin` exactly when --pin-input was given, plus `error` exactly when the exit reads 2, plus
    `input_stamp` exactly in resume-only and inspection mode."""
    assert mode in base.MODES, mode
    return (set(base.K13) | ({"pin"} if pinned else set()) | ({"error"} if error else set())
            | ({"input_stamp"} if mode in INPUT_STAMP_MODES else set()))


def ks_problems(obj, mode, pinned=False):
    """'<field>: <detail>' problems (empty = holds): `set(obj) == KS`, and `input_stamp`, where present, null exactly
    when `input_hash` is and 64 lower-case hex digits otherwise (0.7 stamp oracle: the value itself belongs to the
    stamp's own claim, this lane reads only its shape)."""
    want = ks(mode, pinned, obj.get("exit") == 2)
    problems = []
    if set(obj) != want:
        problems.append(f"KS key set ({mode}): extra {sorted(set(obj) - want)}, missing {sorted(want - set(obj))}")
    if "input_stamp" in obj:
        s, h = obj["input_stamp"], obj.get("input_hash")
        if (s is None) is not (h is None) or not (s is None or (isinstance(s, str) and base.HEX64.match(s))):
            problems.append(f"input_stamp: {s!r} beside input_hash {h!r} (null exactly when input_hash is, else hex)")
    return problems


def assert_ks(obj, mode, pinned=False):
    problems = ks_problems(obj, mode, pinned)
    assert problems == [], (problems, obj)


def strip_stamp(obj):
    return {k: v for k, v in obj.items() if k != "input_stamp"}


def base_assert_k13_as_ks(obj, with_error, mode, with_pin=False):
    """base.assert_k13 under the carry rule: KS on the whole object, then the locked rules on the K13 part."""
    assert_ks(obj, mode, with_pin)
    BASE_ASSERT_K13(obj, with_error, mode, with_pin)  # KS since the round-5 retire commit: the whole object


def iso_assert_k13_as_ks(obj, mode, extra=()):
    assert_ks(obj, mode, "pin" in extra)
    ISO_ASSERT_K13(obj, mode, extra)  # KS since the round-5 retire commit: the whole object


def iso_resume_answer_problems_as_ks(obj, returncode, *args, **kw):
    return ks_problems(obj, "resume-only") + ISO_RESUME_ANSWER_PROBLEMS(obj, returncode, *args, **kw)  # KS since the
    # round-5 retire commit: the locked reader takes the whole object


def ri_assert_k13_as_ks(obj, with_error, mode):
    assert_ks(obj, mode)
    RI_ASSERT_K13(obj, with_error, mode)  # KS since the round-5 retire commit: the whole object


def jl_assert_k13_as_ks(obj, mode, with_error=False, with_pin=False):
    assert_ks(obj, mode, with_pin)
    JL_ASSERT_K13(obj, mode, with_error=with_error, with_pin=with_pin)  # KS since the round-5 retire commit


def age_new_files(site):
    """The isolation lane's aging (every regular file under tmp_path outside G/.truth/, and an existing regular
    `.truth/ledger.jsonl`, set to PAST_NS) for a file whose mtime is not PAST_NS yet. os.utime moves a file's change
    time, so a file already aged, an input above all, keeps the change time a PROBE read."""
    skip = os.path.join(site.repo, ".truth")
    paths = []
    for d, subdirs, names in os.walk(site.base):
        subdirs[:] = [x for x in subdirs if os.path.join(d, x) != skip]
        paths += [os.path.join(d, n) for n in names]
    jsonl = os.path.join(skip, "ledger.jsonl")
    if os.path.isfile(jsonl):
        paths.append(jsonl)
    for p in paths:
        if not os.path.islink(p) and os.stat(p).st_mtime_ns != iso.PAST_NS:
            os.utime(p, ns=(iso.PAST_NS, iso.PAST_NS))


def carry_world(monkeypatch):
    """For one test: every locked key-set helper asserts KS (0.7: assert_ks stands in for assert_k13 wherever a locked
    test applies it), and the isolation lane's aging keeps the inputs' change times."""
    monkeypatch.setattr(base, "assert_k13", base_assert_k13_as_ks)
    monkeypatch.setattr(iso, "assert_k13", iso_assert_k13_as_ks)
    monkeypatch.setattr(iso, "resume_answer_problems", iso_resume_answer_problems_as_ks)
    monkeypatch.setattr(ri, "assert_k13", ri_assert_k13_as_ks)
    monkeypatch.setattr(jl, "assert_k13", jl_assert_k13_as_ks)
    monkeypatch.setattr(iso, "age_files", age_new_files)


# ---- PROBE, INSPECT and the carry site (0.7) ---------------------------------------------------------------------------
def probe(site, inputs, slug="acme", repo=None, script=None):
    """0.7 PROBE(G, inputs): one --resume-only run on STAGE_I; its object gives h = input_hash, s = input_stamp. The
    answer must be one KS object of mode resume-only with both values filled (today it has no input_stamp)."""
    flags = ["--stage", STAGE_I]
    for p in inputs:
        flags += ["--input", p]
    cmd = base.Site.driver_cmd(site, flags + ["--resume-only"], slug=slug, repo=repo, script=script)
    proc, _ = base.Site.run_driver(site, cmd, script=script)
    assert proc.returncode == 0 and proc.stdout.strip(), ("PROBE: the --resume-only run gave no answer",
                                                          proc.returncode, base.stderr_text(proc)[-300:])
    obj = base.parse_one_object(proc.stdout)
    assert (obj.get("mode"), obj.get("stage"), obj.get("exit")) == ("resume-only", STAGE_I, 0), ("PROBE", obj)
    assert_ks(obj, "resume-only")
    h, s = obj["input_hash"], obj["input_stamp"]
    assert isinstance(h, str) and base.HEX64.match(h) and isinstance(s, str) and base.HEX64.match(s), ("PROBE", h, s)
    site.probes.append((h, s))
    return h, s


def expect_flags(h, s):
    return ["--expect-input-hash", h, "--expect-input-stamp", s]


class CarrySite(insp_lane.LaneSite):
    """The inspection lane's site (claims 0.5 G, the report-file shapes, the report file's state around each run)
    whose inspection lines are INSPECT lines (0.7): the locked four flags, then the two --expect-* flags from a PROBE
    made when the command is built, right before the row call. `probe_now=False` builds the line without them, for a
    caller that ages files first and probes after."""

    INSPECT_EXPECT = False  # this site appends a PROBE's two values itself (the round-5 retire commit's base re-pin)

    def __init__(self, base_dir):
        super().__init__(base_dir)
        self.probes = []

    def driver_cmd(self, flags, checker=None, inspection=None, slug="acme", omit=(), no_dashdash=False, repo=None,
                   script=None, probe_now=True):
        cmd = super().driver_cmd(flags, checker=checker, inspection=inspection, slug=slug, omit=omit,
                                 no_dashdash=no_dashdash, repo=repo, script=script)
        if inspection is not None and probe_now:
            cmd += expect_flags(*probe(self, base.flag_inputs(flags), slug=slug, repo=repo, script=script))
        return cmd


@pytest.fixture
def site(tmp_path):
    return CarrySite(tmp_path)


def probed(site, cmd, inputs, script=None):
    """Age every file first, then PROBE and append the two flags: the order 0.7 asks for under a world walk."""
    age_new_files(site)
    return cmd + expect_flags(*probe(site, inputs, script=script))


def truthsnap(repo):
    """0.7 TRUTHSNAP(G): None when G/.truth/ is absent; else for each name in it (os.listdir, hidden names included)
    its bytes (a folder: its names; a link: its target), st_mode, st_ino and st_mtime_ns."""
    d = os.path.join(repo, ".truth")
    if not os.path.lexists(d):
        return None
    out = {}
    for n in sorted(os.listdir(d)):
        p = os.path.join(d, n)
        st = os.lstat(p)
        if stat.S_ISREG(st.st_mode):
            with open(p, "rb") as f:
                body = f.read()
        elif stat.S_ISDIR(st.st_mode):
            body = sorted(os.listdir(p))
        else:
            body = os.readlink(p) if stat.S_ISLNK(st.st_mode) else None
        out[n] = (body, st.st_mode, st.st_ino, st.st_mtime_ns)
    return out


def truth_names_problems(repo):
    d = os.path.join(repo, ".truth")
    if not os.path.lexists(d):
        return []
    stray = sorted(set(os.listdir(d)) - LEDGER_NAMES)
    return [f".truth/ holds {stray} beyond ledger.jsonl, ledger.db and .gitignore"] if stray else []


# ---- one carried case in the house shape (base.run_fixture_case in the carry order) ------------------------------------
def apply_step(site, step):
    """The resume-status lane's verbs (base verbs, `ledger_rebuild`, ...) plus `{"rm": <rel>}` (section 5, round 4)."""
    if "rm" in step:
        os.remove(site.path(step["rm"]))
    else:
        rs.apply_step(site, step)


def run_line(site, case):
    """The row call of one case: the snapshot and TRUTHSNAP before, ledger.py's answer on a copy of G (the oracle),
    then the command (an inspection line PROBEs here, inside the measured window, so a write the PROBE makes outside
    `.truth/` shows too), the run, the snapshot and TRUTHSNAP after. Returns (Outcome, oracle, truthsnaps)."""
    before, ts_before = site.snapshot(), truthsnap(site.repo)
    pre = base.oracle_before_run(site, case)
    cmd = site.driver_cmd(case["flags"], checker=case["checker"], inspection=case["inspection"],
                          omit=case.get("omit", ()), no_dashdash=case.get("no_dashdash", False))
    cwd = site.elsewhere if case.get("cwd") == "elsewhere" else site.cwd
    proc, wall = site.run_driver(cmd, cwd=cwd, env=case.get("env") or {})
    after, ts_after = site.snapshot(), truthsnap(site.repo)
    obj = None if case["expect"].get("stdout_empty") else base.parse_one_object(proc.stdout)
    tail = list(case["checker"]) if case["checker"] is not None else None
    return base.Outcome(proc, wall, obj, tail, before, after), pre, (ts_before, ts_after)


def run_carry_case(site, case):
    """Setup (apply_step), pre-runs (an inspection pre-run PROBEs first), then run_line."""
    case = site.expand(case)
    for step in case.get("setup", []):
        apply_step(site, step)
    base.run_setup_and_pre_runs(site, {**case, "setup": []})
    out, pre, ts = run_line(site, case)
    return out, case, pre, ts


def check_object_ks(obj, case, pre):
    """The inspection lane's object aspect under the carry rule: KS on the whole object, then the lane's K13 shape
    rules (key set, `mode`, an inspection's `resume` None, the 0.3 value rules) on the object minus `input_stamp`."""
    assert_ks(obj, insp_lane.expected_mode(case))
    insp_lane.check_shape(obj, case, pre, "object")  # KS since the round-5 retire commit: the whole object


# =====================================================================================================================
# C-GATE-19 · round 4: nothing written into the scripts folder; `.truth/` holds three names at most
# =====================================================================================================================
def sibling_modules(src_dir, start):
    """The start files plus every module beside them (`<src_dir>/<name>.py`) they import, transitively (0.7
    SCRIPTS_COPY: "every sibling module the two import")."""
    todo, seen = list(start), set()
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        with open(os.path.join(src_dir, name), encoding="utf-8") as f:
            tree_ = ast.parse(f.read(), name)
        for node in ast.walk(tree_):
            mods = [a.name for a in node.names] if isinstance(node, ast.Import) else (
                [node.module] if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module else [])
            for m in mods:
                if os.path.isfile(os.path.join(src_dir, m.split(".")[0] + ".py")):
                    todo.append(m.split(".")[0] + ".py")
    return sorted(seen)


def plant_raising_ledger(path, statement):
    """0.7 RAISING_LEDGER: `statement` becomes the first statement of Ledger.gate in this copy of ledger.py, after the
    test asserts the `def gate(` anchor occurs exactly once."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    assert text.count("def gate(") == 1, "RAISING_LEDGER: the `def gate(` anchor must occur exactly once"
    cls = next(n for n in ast.parse(text).body if isinstance(n, ast.ClassDef) and n.name == "Ledger")
    first = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "gate").body[0]
    lines = text.splitlines(keepends=True)
    lines.insert(first.lineno - 1, " " * first.col_offset + statement + "\n")
    with open(path, "w", encoding="utf-8") as f:
        f.write("".join(lines))
    cls = next(n for n in ast.parse("".join(lines)).body if isinstance(n, ast.ClassDef) and n.name == "Ledger")
    planted = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "gate").body[0]
    assert isinstance(planted, ast.Raise), "the planted statement is not the first statement of Ledger.gate"


def make_scripts_copy(dest, kind, statement=None, cache=()):
    """0.7 SCRIPTS_COPY: a fresh folder holding copies of gate_phase.py (the script under test), ledger.py and every
    sibling module the two import, byte for byte; `raising` plants RAISING_LEDGER; `cache` plants files the copy
    already holds (C-GATE-19 (4h): a stale byte-code file). Returns the copy's driver."""
    src = os.path.dirname(os.path.abspath(base.SCRIPT))
    assert os.path.basename(base.SCRIPT) == "gate_phase.py", "the script under test keeps the name gate_phase.py"
    os.makedirs(dest)
    for name in sibling_modules(src, ["gate_phase.py", "ledger.py"]):
        shutil.copyfile(os.path.join(src, name), os.path.join(dest, name))
        assert base.sha256_path(os.path.join(dest, name)) == base.sha256_path(os.path.join(src, name))
    if kind == "raising":
        plant_raising_ledger(os.path.join(dest, "ledger.py"), statement)
    else:
        assert kind == "plain", kind
    for c in cache:
        p = os.path.join(dest, c["path"])
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(bytes.fromhex(c["hex"]))
    return os.path.join(dest, "gate_phase.py")


def listing(root):
    """The recursive listing of a folder: every name with its kind and mode, a file with its sha256 too."""
    out = {}
    for d, subdirs, names in os.walk(root):
        for n in sorted(subdirs + names):
            p = os.path.join(d, n)
            st = os.lstat(p)
            rel = os.path.relpath(p, root)
            if stat.S_ISDIR(st.st_mode):
                out[rel] = ("dir", stat.S_IMODE(st.st_mode))
            elif stat.S_ISREG(st.st_mode):
                out[rel] = ("file", base.sha256_path(p), stat.S_IMODE(st.st_mode))
            else:
                out[rel] = ("other", st.st_mode)
    return out


def listing_diff(a, b):
    return [(k, a.get(k), b.get(k)) for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]


def sha256_or_none(path):
    """The world walk's hash for a file this test made unreadable: None (its mode and mtime_ns still compare)."""
    try:
        return base.sha256_path(path)
    except PermissionError:
        return None


def plant_mode(site, step, state):
    """0.7 Permissions: remember the file's mode (the test restores it in a `finally` block), plant the mode, and
    assert it took hold: the file can no longer be opened for reading here, so the case cannot decay into a readable
    input."""
    path = site.path(step["chmod"])
    state.setdefault("planted", []).append((path, stat.S_IMODE(os.stat(path).st_mode)))
    site.apply_setup(step)
    assert stat.S_IMODE(os.stat(path).st_mode) == int(step["mode"], 8), ("the planted mode did not take hold", step)
    with pytest.raises(PermissionError):
        with open(path, "rb") as f:
            f.read(1)


def apply_r4_step(site, step, script, state):
    """Setup verbs of the round-4 cases, run through the copy's driver where a verb runs the driver: `passrow`
    (PASSROW(G): one pass row on acme/spec recorded by the driver itself), `probe` (stores h and s), `rewrite_same`
    (the same bytes written back: a new change time), `chmod` (plant_mode), `rm`, and the house verbs."""
    if "chmod" in step:
        plant_mode(site, step, state)
    elif "passrow" in step:
        p, _ = base.Site.run_driver(site, base.Site.driver_cmd(site, base.DEFAULT_FLAGS, checker=base.OK,
                                                               script=script), script=script)
        assert p.returncode == 0, ("PASSROW did not land", p.returncode, base.stderr_text(p)[-300:])
        assert base.parse_one_object(p.stdout)["status"] == "pass" and len(base.gate_records(site.repo)) == 1
    elif "probe" in step:
        state["probe"] = probe(site, base.DEFAULT_INPUTS, script=script)
    elif "rewrite_same" in step:
        p = site.path(step["rewrite_same"])
        with open(p, "rb") as f:
            data = f.read()
        with open(p, "wb") as f:
            f.write(data)
    else:
        apply_step(site, step)


@pytest.mark.parametrize("case", kept_entries("C-GATE-19", "round4_cases"))
def test_C_GATE_19_r4_scripts_folder_unchanged_and_truth_holds_three_names(site, monkeypatch, case):
    """@claim C-GATE-19 (round 4, R-GATE-08) — through SCRIPTS_COPY (the driver, ledger.py and every sibling module
    they import, copied to a fresh folder under tmp_path, run as `python3 -I <copy>/gate_phase.py`, without -B, with
    PYTHONDONTWRITEBYTECODE and PYTHONPYCACHEPREFIX unset): the case reaches its outcome (a pass row (4a), a skip (4b),
    `ledger_stale` (4c), an inspection row through INSPECT (4d), a resume-only answer (4e), a usage refusal (4f),
    `internal_error` through RAISING_LEDGER (4g), a pass row beside a stale `__pycache__/ledger.cpython-00.pyc` (4h),
    `ledger_unwritable` (4i, token 5), `inputs_changed` (4j, token 7), a fail row (4k), a timeout (4l), a checker that
    cannot start (4m), `input_missing` (4n, token 1), `input_unreadable` through a mode-000 input (4o, token 2; skips as
    root, restores the mode in a `finally`), `same_model` (4p, token 3), `report_unreadable` (4q, token 4), an
    inspection fail row (4r), the last three through INSPECT, and a help run, `--help` (4s) and `-h` (4t), each on the
    line of (4a) with the flag added, whose twin is (4a) itself); the copy's recursive listing (names, bytes, modes) reads
    as it did right after the copy was made, after every run of the case (no __pycache__, no .pyc, no temp file; the
    stale file keeps its bytes and nothing joins it); `.truth/` lists no name beyond ledger.jsonl, ledger.db and
    .gitignore (no journal, -wal, -shm or lock file); nothing else under tmp_path outside G/.truth/ moved. Today: GREEN
    on (4a), (4b), (4e), (4f), (4h), (4i), (4k), (4l), (4m), (4n), (4s), (4t) (teeth: M54, the byte-code line removed,
    for all of them; and for (4f) and (4k)-(4t) a file written beside the driver on that one ending only, which the
    other cases never notice);
    RED on (4c), (4d), (4g), (4j), (4o) (revision 2 has no such refusal or flag) and on (4p), (4q), (4r) (RED at the
    PROBE)."""
    case = site.expand(case)
    if case["name"] in HELP_FLAG:  # a help run is the line of (4a) plus its one flag: nothing else can refuse it
        twin = site.expand(next(c for c in carry_fixture("C-GATE-19")["round4_cases"] if c["name"] == "4a_pass_row"))
        assert case["run"]["flags"] == twin["run"]["flags"] + [HELP_FLAG[case["name"]]], case["run"]["flags"]
        assert case["run"]["checker"] == twin["run"]["checker"], case["run"]["checker"]
    first = case["setup"][0]
    plants_mode = any("chmod" in s for s in case["setup"])
    if plants_mode and os.geteuid() == 0:
        pytest.skip("claims 0.7 Permissions: running as root, a chmod fault does not hold (skipped, never passed)")
    if plants_mode:  # the world walk hashes every file: the file this case made unreadable reads None
        monkeypatch.setattr(iso, "sha256_path", sha256_or_none)
    dest = os.path.join(site.base, "scripts-copy")
    script = make_scripts_copy(dest, first["scripts_copy"], first.get("statement"), case.get("cache", ()))
    initial = listing(dest)
    assert {"gate_phase.py", "ledger.py"} <= set(initial), sorted(initial)
    state = {}
    try:
        age_new_files(site)
        for step in case["setup"][1:]:
            apply_r4_step(site, step, script, state)
        assert listing_diff(initial, listing(dest)) == [], ("a setup run wrote into the scripts folder",
                                                           listing_diff(initial, listing(dest)))
        run, exp = case["run"], case["expect"]
        cmd = site.driver_cmd(run["flags"], checker=run.get("checker"), inspection=run.get("inspection"),
                              script=script, probe_now=False)
        monkeypatch.setattr(iso, "age_files", age_new_files)
        if run.get("inspection") is not None:
            cmd = (cmd + expect_flags(*state["probe"]) if run.get("probe") == "setup"
                   else probed(site, cmd, base.flag_inputs(run["flags"]), script=script))
        m = iso.measure(site, cmd, script=script)
        # the outcome first (the case reached the ending it names), then the claim: the scripts folder, `.truth/`, the
        # world
        iso.assert_outcome(m, exp, case["name"])
        if exp.get("stdout_empty"):
            err = base.stderr_text(m.proc)
            assert "usage" in err.lower() and "gate_phase.py" in err, ("no usage text from gate_phase.py", err[-300:])
        else:
            assert iso.answer(m)["mode"] == exp["mode"], (iso.answer(m)["mode"], exp["mode"])
        assert listing_diff(initial, listing(dest)) == [], ("the run wrote into the scripts folder",
                                                           listing_diff(initial, listing(dest)))
        assert truth_names_problems(site.repo) == [], truth_names_problems(site.repo)
        if exp.get("truth_absent"):
            assert not os.path.lexists(site.path(".truth")), "a usage refusal created .truth/"
        iso.assert_world_untouched(site, m)
    finally:
        for path, mode in reversed(state.get("planted", [])):
            os.chmod(path, mode)


# ---- C-GATE-19 · the carry: its locked inspection and resume-only cases ---------------------------------------------
@pytest.mark.parametrize("entry", entries("C-GATE-19", "carry", "house"))
def test_C_GATE_19_r4_carry_h_inspection_leaves_tree_cwd_and_home_alone(site, monkeypatch, entry):
    """@claim C-GATE-19 (h), carried — the locked inspection-pass case of C-GATE-19.json, moved to STAGE_I and run as
    INSPECT (PROBE right before the row call): every check of the locked check_outcome holds (one row, checker
    inspection, report `independent_of: fable` + the file, TREE(G) and the input mtimes equal, cwd, HOME and
    XDG_CACHE_HOME empty, resume None) with KS for the object. Today: RED at the PROBE (no input_stamp)."""
    carry_world(monkeypatch)
    out, case, pre, _ = run_carry_case(site, carried_lane_case(entry))
    base.check_outcome(site, out, case, oracle_resume=pre["resume"])
    assert len(site.probes) == 1, site.probes


# Retire commit (round 5), claims round-5 row `test_gate_phase_r4_carry.py::test_C_GATE_19_r4_scripts_folder_...` (R-GATE-07 K-7: its report states no verdict, so revision 9 lands no row on
# it): no longer collected as a test. The body stays, since its round-5 carry re-runs it by name with a stating report:
# test_gate_phase_r5_fault.py::test_C_GATE_19_r5_carry_h_inspection_with_a_stating_report.
test_C_GATE_19_r4_carry_h_inspection_leaves_tree_cwd_and_home_alone.__test__ = False


@pytest.mark.parametrize("entry", entries("C-GATE-19", "carry", "rerun"))
def test_C_GATE_19_r4_carry_k_resume_only_touches_nothing_outside_truth(site, monkeypatch, entry):
    """@claim C-GATE-19 (k), carried — the locked isolation-lane test re-runs as it stands with KS in place of K13:
    --resume-only on a fresh G and after an OK pass moves nothing under tmp_path outside G/.truth/, leaves `.truth/`
    with the ledger's files only, and prints one KS object of mode resume-only. Today: RED on KS (no input_stamp)."""
    carry_world(monkeypatch)
    locked_test(entry)(site, carried_iso_case(entry))


@pytest.mark.parametrize("entry", kept_entries("C-GATE-19", "carry", "report_file"))
def test_C_GATE_19_r4_carry_m_inspection_leaves_the_report_file_alone(site, monkeypatch, entry):
    """@claim C-GATE-19 (m), carried — an inspection pass, a fail and two same_model refusals, each reading a report
    file of damageable bytes (CRLF, trailing blanks, a tab, no UTF-8, no final newline; mode 0640, aged mtime), now as
    INSPECT lines on STAGE_I: the file keeps its bytes, mode and mtime_ns, nothing else under tmp_path outside
    G/.truth/ moved, `.truth/` lists three names at most, and the outcome is the locked one. Today: RED at the PROBE."""
    carry_world(monkeypatch)
    case = iso.prepare(site, carried_iso_case(entry))
    exp, run, insp = case["expect"], case["run"], case["inspection"]
    data = bytes.fromhex(case["report_hex"])
    assert data == iso.REPORT_RAW, "the descriptor's report bytes drifted from REPORT_RAW"
    report = iso.write_report(site, case["report_name"], data)
    flags = list(run["flags"]) + ["--inspection", "--model", insp["model"], "--independent-of", insp["independent_of"],
                                  "--status", insp["status"], "--report-file", report]
    m = iso.measure(site, probed(site, site.driver_cmd(flags), base.flag_inputs(run["flags"])))
    rel = os.path.relpath(report, site.base)
    assert m.before.get(rel) == ("file", base.sha256_bytes(data), iso.REPORT_MODE, iso.PAST_NS), m.before.get(rel)
    iso.assert_world_untouched(site, m)
    with open(report, "rb") as f:
        assert f.read() == data, "the report file's bytes changed"
    iso.assert_truth_holds_ledger_files_only(site)
    iso.assert_outcome(m, exp, case["name"])


@pytest.mark.parametrize("entry", entries("C-GATE-19", "carry", "outcome"))
def test_C_GATE_19_r4_carry_o_report_unreadable_leaves_truth_three_names(site, monkeypatch, entry):
    """@claim C-GATE-19 (o), carried — the report_unreadable endings (a fresh G, and a ledger holding one pass row),
    now INSPECT lines: nothing under tmp_path outside G/.truth/ moved, `.truth/` lists three names at most, exit 2,
    status null, the `report_unreadable` token, no row, and the jsonl neither rewritten nor touched. Today: RED at the
    PROBE."""
    carry_world(monkeypatch)
    case = iso.prepare(site, carried_iso_case(entry))
    exp, run = case["expect"], case["run"]
    cmd = site.driver_cmd(run["flags"], checker=run.get("checker"), inspection=run.get("inspection"), probe_now=False)
    m = iso.measure(site, probed(site, cmd, base.flag_inputs(run["flags"])))
    iso.assert_world_untouched(site, m)
    iso.assert_truth_holds_ledger_files_only(site)
    if exp.get("truth_absent"):
        assert not os.path.lexists(site.path(".truth")), "a usage refusal created .truth/"
    iso.assert_outcome(m, exp, case["name"])


# =====================================================================================================================
# C-GATE-18 · the carry: inspection never resumes and never takes --force
# =====================================================================================================================
@pytest.mark.parametrize("entry", entries("C-GATE-18", "carry", "case"))
def test_C_GATE_18_r4_carry_every_relayed_verdict_lands_a_row(site, entry):
    """@claim C-GATE-18, carried — every locked row case (C-GATE-18.json c, d; C-GATE-18.inspection.json a2, e, e2,
    c2, d2) on STAGE_I as INSPECT lines: one row whatever the ledger holds (a latest pass on these bytes that the
    oracle ledger.py resume says skip on, a latest fail, a pass under another stage), old rows byte-for-byte, the
    report file untouched, exit per --status; a spec-inspection pass never greens a checker run on spec (d). Then the
    object: KS, mode, resume None on every inspection object (the inspection lane's row and object aspects, both).
    Today: RED at the PROBE."""
    out, case, pre, _ = run_carry_case(site, carried_lane_case(entry))
    insp_lane.check_behaviour(site, out, case, pre)
    check_object_ks(out.obj, case, pre)


# Retire commit (round 5), claims round-5 row `test_gate_phase_r4_carry.py::test_C_GATE_18_r4_carry_...` (R-GATE-07 K-7: its report states no verdict, so revision 9 lands no row on
# it): no longer collected as a test. The body stays, since its round-5 carry re-runs it by name with a stating report:
# test_gate_phase_r5_resume.py::test_C_GATE_18_r5_carry_every_stated_verdict_lands_a_row.
test_C_GATE_18_r4_carry_every_relayed_verdict_lands_a_row.__test__ = False


@pytest.mark.parametrize("entry", entries("C-GATE-18", "carry", "refusal"))
def test_C_GATE_18_r4_carry_force_beside_inspection_refused_and_its_twin_lands(site, entry):
    """@claim C-GATE-18 (b2, b3), carried with the twin rule of 0.7 — an INSPECT line plus --force (after a pass, and
    on a fresh repo) is a usage refusal: exit 2, usage from gate_phase.py on stderr, nothing on stdout, no row, the
    report file untouched and `.truth/` left exactly as it was (TRUTHSNAP; the PROBE before it may have opened the
    ledger). Its twin, the same line without --force, after a PROBE that reads the same h and s, must end in one
    object and land the locked control's row (exit per --status, KS, resume None). Today: RED at the PROBE."""
    case = site.expand(carried_lane_case(entry))
    ctl = case["control"]
    for step in case.get("setup", []):
        apply_step(site, step)
    base.run_setup_and_pre_runs(site, {**case, "setup": []})
    pre_probe = site.snapshot()
    cmd = site.driver_cmd(case["flags"], inspection=case["inspection"])
    assert cmd.count("--force") == 1 and "--expect-input-stamp" in cmd, cmd
    before, ts_before = site.snapshot(), truthsnap(site.repo)
    proc, wall = site.run_driver(cmd)
    out = base.Outcome(proc, wall, None, None, before, site.snapshot())
    base.check_refusal(site, out, {**case, "expect": {k: v for k, v in case["expect"].items() if k != "truth_dir"}})
    assert truthsnap(site.repo) == ts_before, "the refusal changed .truth/"
    site.assert_untouched(pre_probe)  # TREE(G) across the PROBE and the refused line
    assert site.report_run["after"] == site.report_run["before"], "the refusal touched the report file"
    twin_flags = [f for f in case["flags"] if f not in ctl["drop_flags"]]
    control = {**case, "name": case["name"] + " twin", "flags": twin_flags, "expect": ctl["expect"]}
    pre = base.oracle_before_run(site, control)
    assert probe(site, base.flag_inputs(twin_flags)) == site.probes[-2], "the refusal moved the inputs' hash or stamp"
    twin = [x for x in cmd if x not in ctl["drop_flags"]]
    assert len(twin) == len(cmd) - len(ctl["drop_flags"]), (cmd, twin)
    before = site.snapshot()
    proc, wall = site.run_driver(twin)
    assert proc.stdout.strip(), ("the twin ended in no JSON object", proc.returncode, base.stderr_text(proc)[-300:])
    out = base.Outcome(proc, wall, base.parse_one_object(proc.stdout), None, before, site.snapshot())
    insp_lane.check_behaviour(site, out, control, pre)
    check_object_ks(out.obj, control, pre)


# Retire commit (round 5), claims round-5 row `test_gate_phase_r4_carry.py::test_C_GATE_18_r4_carry_...` (R-GATE-07 K-7: its report states no verdict, so revision 9 lands no row on
# it): no longer collected as a test. The body stays, since its round-5 carry re-runs it by name with a stating report:
# test_gate_phase_r5_resume.py::test_C_GATE_18_r5_carry_force_beside_inspect_refused_and_its_stated_twin_lands.
test_C_GATE_18_r4_carry_force_beside_inspection_refused_and_its_twin_lands.__test__ = False


@pytest.mark.parametrize("entry", entries("C-GATE-18", "carry", "sequence"))
def test_C_GATE_18_r4_carry_f_three_inspections_land_three_rows_in_order(site, entry):
    """@claim C-GATE-18 (f), carried — three INSPECT lines in a row on the same bytes (pass, pass, fail), a PROBE
    before each row call: rows 1, 2, 3 (exits 0, 0, 1, each checked as a row case against ledger.py's answer before
    it), `ledger.py log` on a copy of G lists exactly those three gate rows in order, and every object is KS with mode
    inspection and resume None. Today: RED at the first PROBE."""
    seq = locked_case(entry["from"])
    seq["flags"], moved = stage_for(seq["flags"], True)
    assert moved is entry["stage_moved"], (moved, entry["stage_moved"])
    seq = site.expand(seq)
    runs = []
    for k, step in enumerate(seq["runs"], start=1):
        case = {"name": f"{seq['name']} run {k}", "flags": seq["flags"], "checker": None,
                "inspection": step["inspection"], "expect": step["expect"]}
        out, pre, _ = run_line(site, case)
        insp_lane.check_behaviour(site, out, case, pre)
        runs.append((out, case, pre))
    assert len(site.probes) == len(seq["runs"]), site.probes
    log = base.ledger_json(base.take_copy(site), ["log"], slug=None)
    keys = ("id", "stage", "checker", "status", "model", "report")
    assert [{k: g[k] for k in keys} for g in log["gate"]] == seq["log_gates"], log["gate"]
    for out, case, pre in runs:
        check_object_ks(out.obj, case, pre)


# Retire commit (round 5), claims round-5 row `test_gate_phase_r4_carry.py::test_C_GATE_18_r4_carry_...` (R-GATE-07 K-7: its report states no verdict, so revision 9 lands no row on
# it): no longer collected as a test. The body stays, since its round-5 carry re-runs it by name with a stating report:
# test_gate_phase_r5_resume.py::test_C_GATE_18_r5_carry_f_three_stated_inspections_land_three_rows_in_order.
test_C_GATE_18_r4_carry_f_three_inspections_land_three_rows_in_order.__test__ = False


# =====================================================================================================================
# C-GATE-20 · the carry: two equal runs differ only in id and at
# =====================================================================================================================
@pytest.mark.parametrize("entry", entries("C-GATE-20", "carry", "inspection_twice"))
def test_C_GATE_20_r4_carry_c2_inspection_twice_gives_equal_rows_and_objects(site, monkeypatch, entry):
    """@claim C-GATE-20 (c), carried — one INSPECT line on STAGE_I run twice, no --force: a PROBE right before the
    second row call reads the same h and s as the first (so it is the same command line), two rows equal minus id/at
    in the jsonl and in sqlite, two objects equal minus row_id (input_stamp included), resume None in both, KS with
    mode inspection. Today: RED at the PROBE."""
    carry_world(monkeypatch)
    case = iso.prepare(site, carried_iso_case(entry))
    run = case["run"]
    inputs = base.flag_inputs(run["flags"])
    cmd = probed(site, site.driver_cmd(run["flags"], inspection=run["inspection"], probe_now=False), inputs)
    objs = []
    for i in range(1, case["expect"]["times"] + 1):
        if i > 1:
            assert expect_flags(*probe(site, inputs)) == cmd[-4:], "run 1 moved the inputs' hash or stamp"
        m = iso.measure(site, cmd)
        obj = iso.answer(m)
        seen = (obj.get("status"), obj.get("skipped"), obj.get("row_id"), m.proc.returncode)
        assert seen == (run["status"], False, i, 0), ("run", i, "status/skipped/row_id/exit", seen, obj)
        iso.assert_one_more_row(m, i)
        objs.append(obj)
    assert case["expect"]["times"] == 2 == len(objs)
    recs = [rec for _, rec in base.gate_records(site.repo)]
    assert [r["id"] for r in recs] == [1, 2] and base.strip_row(recs[0]) == base.strip_row(recs[1]), recs
    rows = base.sqlite_gate_rows(site.repo)
    assert [r["id"] for r in rows] == [1, 2] and iso.equal_minus_id_at(rows[0], rows[1]), rows
    base.assert_stores_agree(site.repo)
    bare = [{k: v for k, v in o.items() if k != "row_id"} for o in objs]
    assert bare[0] == bare[1], objs
    assert objs[0]["resume"] is None and objs[1]["resume"] is None, (objs[0]["resume"], objs[1]["resume"])
    for o in objs:
        iso.assert_k13(o, case["expect"]["mode"])  # KS under carry_world


# Retire commit (round 5), claims round-5 row `test_gate_phase_r4_carry.py::test_C_GATE_20_r4_carry_c2_...` (R-GATE-07 K-7: its report states no verdict, so revision 9 lands no row on
# it): no longer collected as a test. The body stays, since its round-5 carry re-runs it by name with a stating report:
# test_gate_phase_r5_fault.py::test_C_GATE_20_r5_carry_c2_inspection_twice_with_a_stating_report.
test_C_GATE_20_r4_carry_c2_inspection_twice_gives_equal_rows_and_objects.__test__ = False


@pytest.mark.parametrize("entry", entries("C-GATE-20", "carry", "rerun"))
def test_C_GATE_20_r4_carry_f_resume_only_twice_gives_equal_answers_and_no_row(site, monkeypatch, entry):
    """@claim C-GATE-20 (f), carried — the locked test re-runs as it stands with KS in place of K13 and an aging that
    keeps the inputs' change times: --resume-only twice (after one OK pass; on a fresh G) adds no row, each answer is
    ledger.py's on a copy taken right before it, and the two objects are equal whole, input_stamp included. Today:
    RED on KS (no input_stamp)."""
    carry_world(monkeypatch)
    locked_test(entry)(site, carried_iso_case(entry))


# =====================================================================================================================
# C-GATE-22, C-GATE-23, C-GATE-24 · the carry: their locked resume-only tests
# =====================================================================================================================
def rerun(site, monkeypatch, entry):
    carry_world(monkeypatch)
    fn = locked_test(entry)
    if "from" in entry:
        fn(site, carried_iso_case(entry))
    else:
        fn(site)


@pytest.mark.parametrize("entry", entries("C-GATE-22", "carry"))
def test_C_GATE_22_r4_carry_resume_only_keys_by_slug_and_whole_stage(site, monkeypatch, entry):
    """@claim C-GATE-22 (f), (h), carried — the locked tests re-run with KS in place of K13: --resume-only for another
    slug (beta after acme's pass), for another stage (design after spec) and for the colon stage infra:runner-a
    (after passes on infra and infra-runner-a) answers skipped false with `no gate yet`, equal whole (minus
    input_stamp, read by KS) to ledger.py's answer for the key asked, adds no row and moves nothing under tmp_path
    outside G/.truth/. Today: RED on KS (no input_stamp)."""
    rerun(site, monkeypatch, entry)


@pytest.mark.parametrize("entry", entries("C-GATE-23", "carry"))
def test_C_GATE_23_r4_carry_f_resume_only_on_a_fresh_repo_is_no_verdict(site, monkeypatch, entry):
    """@claim C-GATE-23 (f), carried — the locked test re-runs with KS in place of K13: --resume-only on a fresh G
    carries status None and row_id None by identity, skipped False, ok False, exit 0, zero gate rows, ledger.py's
    `no gate yet` answer, and a KS object (input_stamp filled, since the inputs hashed). Today: RED on KS."""
    rerun(site, monkeypatch, entry)


@pytest.mark.parametrize("entry", entries("C-GATE-24", "carry"))
def test_C_GATE_24_r4_carry_e_resume_only_from_elsewhere_equals_from_repo(site, monkeypatch, entry):
    """@claim C-GATE-24 (e), carried — the locked test re-runs with KS in place of K13: the --resume-only form from
    tmp_path/elsewhere (planted ledger.py and json.py that leave a sentinel and raise on import) and from R itself
    prints the same whole object, input_stamp included (no input moves between the two), the planted modules never
    load, no row, no ledger.jsonl. Today: RED on KS."""
    rerun(site, monkeypatch, entry)


# =====================================================================================================================
# C-GATE-14 · the carry: a driver row is the row `ledger.py gate` would write
# =====================================================================================================================
@pytest.mark.parametrize("entry", entries("C-GATE-14", "carry"))
def test_C_GATE_14_r4_carry_c_mixed_ledger_with_an_inspect_row(site, monkeypatch, entry):
    """@claim C-GATE-14 (c), carried — the two locked mixed-ledger tests (the locked file's and the JSON lane's)
    re-run with their inspection row as an INSPECT line (one PROBE right before it) and KS in place of K13: a driver
    OK row, a `ledger.py gate` row and a driver inspection row each equal their ledger.py twin minus id/at, `log`
    lists ids 1-3, `rebuild` replays 3 and leaves `log` equal, `orphans` answers as before, the inspection object
    carries checker and resume None, and every object is KS (the checker object K13, the inspection object
    + input_stamp). Today: RED at the PROBE."""
    rerun(site, monkeypatch, entry)
    assert len(site.probes) == 1, ("the inspection row call was not probed exactly once", site.probes)


# Retire commit (round 5), claims round-5 row `test_C_GATE_20_r4_carry_c2_...` and `test_C_GATE_14_r4_carry_c_mixed_...` (R-GATE-07 K-7: its report states no verdict, so revision 9 lands no row on
# it): no longer collected as a test. The body stays, since its round-5 carry re-runs it by name with a stating report:
# test_gate_phase_r5_fault.py::test_C_GATE_14_r5_carry_mixed_ledger_with_a_stating_report.
test_C_GATE_14_r4_carry_c_mixed_ledger_with_an_inspect_row.__test__ = False


# =====================================================================================================================
# C-GATE-03 · round 4: the revision-7 words after the first `--` are the checker's
# =====================================================================================================================
@pytest.mark.parametrize("case", entries("C-GATE-03", "round4_cases"))
def test_C_GATE_03_r4_revision_7_words_after_dashdash_are_the_checkers(site, monkeypatch, case):
    """@claim C-GATE-03 (round 4) — a tail holding the revision-7 driver words (`--expect-input-hash` and
    `--expect-input-stamp` with hex values, `--stage spec-inspection`, `--inspection`, `--resume-only`) after the
    first `--` of a checker run on stage spec: ECHOARGV sees the tail byte for byte, the run stays in checker mode
    (KS = K13: no input_stamp), resume runs unforced (`no gate yet`), one pass row. A driver that reads either flag
    from the whole argv, or takes the tail's stage for its own (the N-9 rule against spec-inspection), refuses: red.
    Today: GREEN (the revision-2 parser cuts at the first `--`); teeth in the descriptor."""
    carry_world(monkeypatch)
    ri.run_k13(site, case, monkeypatch)


# =====================================================================================================================
# C-GATE-04 · round 4: a skip leaves `.truth/` exactly as it was
# =====================================================================================================================
@pytest.mark.parametrize("case", entries("C-GATE-04", "round4_cases"))
def test_C_GATE_04_r4_skip_leaves_truth_exactly_as_it_was(site, monkeypatch, case):
    """@claim C-GATE-04 (round 4) — a latest pass on these bytes (written by the driver, by `ledger.py gate`, or as a
    hand-dated record line that `ledger.py rebuild` brought into the index: the stores in step first) skips: the
    whole object equals ledger.py's resume answer on a copy (KS = K13 in checker mode), the sentinel checker never
    starts, no row. Revision 7 has the driver read both stores before resume, so the skip's "ledger files
    byte-identical" (0.2) is read through TRUTHSNAP: every name in `.truth/` keeps its bytes, mode, inode and
    mtime_ns. Today: GREEN; teeth: a driver that rebuilds the index on every run, in step or not (the always form of
    M64), reads red; the stale-only form of M64 leaves these cases green (C-GATE-05's case and C-GATE-19 (4c) catch it)."""
    carry_world(monkeypatch)
    out, case, pre, (ts_before, ts_after) = run_carry_case(site, case)
    base.check_outcome(site, out, case, oracle_resume=pre["resume"])
    assert ts_before is not None and ts_after == ts_before, ("the skip changed .truth/", sorted(ts_before or {}))


# =====================================================================================================================
# C-GATE-05 · round 4: --force changes nothing but the skip decision
# =====================================================================================================================
def check_refused_before_resume(site, out, case, truthsnaps):
    """A refusal past argument parsing made before resume and before any checker (R-GATE-05, tokens 5 to 7; the case
    names which): one KS object (`error` on exit 2), exit 2, `ok` and `skipped` false, `status`, `row_id`,
    `checker`, `resume` and `report_bytes` null, the inputs hashed (tokens 3 to 7 never leave them null), the error
    token the case names, no sentinel (no checker started), neither store changed, `.truth/` exactly as it was
    (TRUTHSNAP: no index created), and nothing else under tmp_path moved (the locked snapshot, cwd, HOME, XDG)."""
    exp, obj, p = case["expect"], out.obj, out.proc
    assert_ks(obj, base.object_mode(case["flags"], case["inspection"]))
    assert obj["exit"] == p.returncode == exp["exit"] == 2, (obj["exit"], p.returncode, base.stderr_text(p)[-300:])
    assert isinstance(obj.get("error"), str) and obj["error"].startswith(exp["error_prefix"]), obj.get("error")
    nulls = {k: obj[k] for k in ("ok", "skipped", "status", "row_id", "checker", "resume", "report_bytes")}
    assert nulls == {"ok": False, "skipped": False, "status": None, "row_id": None, "checker": None, "resume": None,
                     "report_bytes": None}, nulls
    digest, rows = base.oracle_inputs(site.repo, base.flag_inputs(case["flags"]))
    assert (obj["input_hash"], obj["inputs"]) == (digest, rows), (obj["input_hash"], digest)
    assert exp["sentinel"] is False and not os.path.exists(site.sentinel), "the checker started"
    assert exp["rows_added"] == 0 and out.after["jsonl"] == out.before["jsonl"], "the record changed"
    assert out.after["count"] == out.before["count"], ("the index changed", out.before["count"], out.after["count"])
    assert truthsnaps[1] == truthsnaps[0], ("a refusal changed .truth/", sorted(truthsnaps[0] or {}),
                                            sorted(truthsnaps[1] or {}))
    site.assert_untouched(out.before)
    assert os.listdir(site.cwd) == [] and os.listdir(site.home) == [] and os.listdir(site.xdg) == []


@pytest.mark.parametrize("case", entries("C-GATE-05", "round4_cases"))
def test_C_GATE_05_r4_force_never_carries_a_run_past_stores_out_of_step(site, monkeypatch, case):
    """@claim C-GATE-05 (round 4) — the spec's own --force line (a prior pass through `ledger.py gate`, then --force
    with a failing sentinel checker) on a fresh clone, where the record holds the pass and no index exists: the
    stores are out of step, so the run refuses (`ledger_stale`, exit 2, status null, no row, the checker never
    starts, `.truth/` exactly as it was: no index created). --force changes nothing but the skip decision. Its twin,
    after `ledger.py rebuild` brought the stores in step, is the locked (d): row 2 `fail`, exit 1, skipped false, ok
    false, resume equal to ledger.py's answer with skip true, one sentinel line. Today: RED (revision 2 opens a fresh
    index, answers `no gate yet`, runs the checker and appends a second line with id 1). Teeth on a revision-7 build:
    M62 (the comparison skipped under --force), M64 (rebuild and go on), M72 (an empty index left behind)."""
    carry_world(monkeypatch)
    out, case, pre, truthsnaps = run_carry_case(site, case)
    check_refused_before_resume(site, out, case, truthsnaps)
    twin = {**case, "name": case["name"] + " twin", "expect": case["twin"]["expect"]}
    for step in case["twin"]["setup"]:
        apply_step(site, step)
    out, pre, _ = run_line(site, twin)
    base.check_outcome(site, out, twin, oracle_resume=pre["resume"])


# =====================================================================================================================
# Self-checks (no driver runs): the carry lists are complete, and KS and TRUTHSNAP can say no
# =====================================================================================================================
def _runs_inspection_or_resume_only(node):
    """A locked descriptor value runs an inspection or a resume-only line (the grep of the 0.7 carry rule, read on
    the parsed JSON: `--resume-only` before any `--`, or a non-null `inspection`); words after `--` are checker argv."""
    if isinstance(node, dict):
        flags = node.get("flags")
        if isinstance(flags, list):
            head = flags[:flags.index("--")] if "--" in flags else flags
            if "--resume-only" in head:
                return True
        if node.get("inspection") is not None:
            return True
        return any(_runs_inspection_or_resume_only(v) for v in node.values())
    if isinstance(node, list):
        return any(_runs_inspection_or_resume_only(v) for v in node)
    return False


ROUND4_KEYS = frozenset({"round4_cases", "static_mutants_r4", "harness_base_args_r4", "harness_scenarios_r4",
                         "harness_mutants_r4"})  # section 5: a round-4 descriptor holds one of these; a locked one none


def locked_carry_set(cid):
    """'<descriptor stem>#<key>[/<case name>]' for every locked value of this claim's descriptors (a round-4
    descriptor, of this lane or another, excluded by its keys) that runs an inspection or a resume-only line."""
    found = set()
    for fn in sorted(os.listdir(base.FIX)):
        if not (fn.startswith(cid + ".") and fn.endswith(".json")):
            continue
        stem = fn[:-len(".json")]
        if ROUND4_KEYS & set(base.fixture(stem)) or stem.endswith(".carry"):
            continue
        for key, value in base.fixture(stem).items():
            if isinstance(value, list):
                found |= {f"{stem}#{key}/{c.get('name')}" for c in value
                          if isinstance(c, dict) and _runs_inspection_or_resume_only(c)}
            elif isinstance(value, dict) and _runs_inspection_or_resume_only(value):
                found.add(f"{stem}#{key}")
    return found


CARRY_WORDS = ("--inspection", "inspection_flags", "--resume-only", "-inspection")  # 0.7: the words its grep looks for


def locked_test_modules():
    """The locked test modules: every `test_gate_phase*.py` beside this file that no round wrote (`_r<N>_` in its name)."""
    return sorted(fn[:-len(".py")] for fn in os.listdir(HERE)
                  if re.fullmatch(r"test_gate_phase[a-z0-9_]*\.py", fn) and not re.match(r"test_gate_phase_r\d+_", fn))


def python_tests_with_carry_words(src, cid):
    """The top-level `test_C_GATE_<NN>_*` functions of one test module's source, for the claim `cid`, that the grep of
    the 0.7 carry rule hits and that no descriptor drives: a function with no `parametrize` decorator whose docstring
    or code holds a carry word, or one whose decorators hold a carry word (cases written inline). A parametrised
    test whose decorators hold no carry word takes its cases from a descriptor, which `locked_carry_set` reads."""
    prefix = "test_" + cid.replace("-", "_") + "_"
    found = set()
    for node in ast.parse(src).body:
        if not (isinstance(node, ast.FunctionDef) and node.name.startswith(prefix)):
            continue
        decorators = " ".join(ast.get_source_segment(src, d) or "" for d in node.decorator_list)
        body = ast.get_source_segment(src, node) or ""
        parametrised = "parametrize" in decorators
        if any(w in decorators for w in CARRY_WORDS) or (not parametrised and any(w in body for w in CARRY_WORDS)):
            found.add(node.name)
    return found


def locked_python_tests_the_grep_hits(cid):
    """{(module, test)} over the locked test modules."""
    found = set()
    for module in locked_test_modules():
        with open(os.path.join(HERE, module + ".py"), encoding="utf-8") as f:
            found |= {(module, name) for name in python_tests_with_carry_words(f.read(), cid)}
    return found


def carry_list_problems(fx, found_cases, found_tests):
    """Every way one claim's carry lists disagree with what the grep of 0.7 finds: `found_cases` = the locked
    descriptor values that run an inspection or a resume-only line (`locked_carry_set`), `found_tests` = the locked
    Python tests no descriptor drives that the grep hits. [] when they agree."""
    carried = {c for e in fx.get("carry", []) for c in e.get("covers") or []}
    not_carried = {n["covers"] for n in fx.get("not_carried", [])}
    named = {(e["module"], e["test"]) for e in list(fx.get("carry", [])) + list(fx.get("not_carried", []))
             if "test" in e}
    problems = []
    for kind, items in (("locked cases the carry misses", found_cases - carried - not_carried),
                        ("carry entries for no such locked case", (carried | not_carried) - found_cases),
                        ("a locked case both carried and not carried", carried & not_carried),
                        ("locked Python tests the grep hits, named by no entry", found_tests - named)):
        if items:
            problems.append((kind, sorted(items)))
    return problems


@pytest.mark.parametrize("cid", CARRY_IDS)
def test_C_GATE_19_r4_carry_lists_name_every_locked_case_and_resolve(cid):
    """@claim C-GATE-03 C-GATE-04 C-GATE-05 C-GATE-14 C-GATE-18 C-GATE-19 C-GATE-20 C-GATE-22 C-GATE-23 C-GATE-24
    (the carry rule of 0.7, one parameter per claim) — GREEN-TODAY: descriptors only, no driver runs. Every locked
    case of the claim that runs --inspection or --resume-only (found on the parsed descriptors the way the rule's grep
    finds them) is carried by an entry of `<claim id>.carry.json` (its `covers`) or listed under `not_carried` with a
    reason; every entry resolves to exactly one locked case or locked test, has a `why`, a colour and, for RED, a
    `red_reason`. The grep of 0.7 also covers the locked test files: a locked Python test of the claim (not driven by a
    descriptor) whose docstring, code or inline cases hold `--inspection`, `inspection_flags`, `--resume-only` or
    `-inspection` is named (`module` + `test`) by a carry or not_carried entry. A locked case or test added later
    without a carry, or a carry whose locked case vanished, reads red here (`carry_list_problems`, which the next test
    runs on planted gaps)."""
    fx = carry_fixture(cid)
    for e in fx.get("carry", []):
        if "from" in e:
            locked_case(e["from"])
        if "test" in e:
            locked_test(e)
        assert e.get("covers"), (cid, e["name"], "a carry entry names the locked values it carries")
    assert all(n.get("why") for n in fx.get("not_carried", [])), (cid, "every not_carried entry gives its reason")
    assert carry_list_problems(fx, locked_carry_set(cid), locked_python_tests_the_grep_hits(cid)) == [], cid
    for e in fx.get("round4_cases", []):
        assert e.get("name") and e.get("expect"), (cid, e)


def test_C_GATE_19_r4_carry_list_check_says_no_to_planted_gaps():
    """@claim C-GATE-03 C-GATE-04 C-GATE-05 C-GATE-14 C-GATE-18 C-GATE-19 C-GATE-20 C-GATE-22 C-GATE-23 C-GATE-24
    (the checks behind the carry lists: `carry_list_problems` and the scan of the locked test files) — GREEN-TODAY: no
    driver runs. Lists that agree with the grep read clean; a locked case no entry carries, an entry for a case that
    does not exist, a case both carried and not carried, and a locked Python test no entry names each read as a
    problem. The scan finds an unparametrised test of the claim whose code runs `--resume-only`, one whose docstring
    says `--inspection`, and one whose parametrize decorator holds an inline `-inspection` case, and says no to a test
    of another claim, a test with no carry word, a descriptor-driven test whose decorators hold none, and a helper
    that is no test. The descriptor reader finds `--resume-only` before any `--` and a non-null `inspection` at any
    depth, and passes over `--resume-only` after the first `--` (the checker's argv) and a null `inspection`."""
    fx = {"carry": [{"name": "a", "covers": ["f#cases/a"]}, {"name": "t", "covers": ["f#cases/b"], "module": "m",
                                                               "test": "test_x"}],
          "not_carried": [{"covers": "f#cases/c", "why": "w"}]}
    cases, tests = {"f#cases/a", "f#cases/b", "f#cases/c"}, {("m", "test_x")}
    assert carry_list_problems(fx, cases, tests) == []
    planted = {"missed": (cases | {"f#cases/new"}, tests), "stale_entry": (cases - {"f#cases/a"}, tests),
               "both": (cases, tests), "unnamed_test": (cases, tests | {("m", "test_y")})}
    both = copy.deepcopy(fx)
    both["not_carried"].append({"covers": "f#cases/a", "why": "w"})
    seen = {name: carry_list_problems(both if name == "both" else fx, c, t) for name, (c, t) in planted.items()}
    assert all(seen.values()), ("a planted gap read clean", sorted(n for n, p in seen.items() if not p))
    assert len({tuple(k for k, _ in p) for p in seen.values()}) == 4, "each gap reads as its own kind of problem"
    src = (
        "import pytest\n"
        "def test_C_GATE_24_code(site):\n    run(['--resume-only'])\n"
        "def test_C_GATE_24_doc(site):\n    \"\"\"Runs --inspection once.\"\"\"\n    pass\n"
        "@pytest.mark.parametrize('case', [{'stage': 'spec-inspection'}, 'x -inspection'])\n"
        "def test_C_GATE_24_inline(case):\n    pass\n"
        "def test_C_GATE_23_other(site):\n    run(['--resume-only'])\n"
        "def test_C_GATE_24_plain(site):\n    run(['--stage', 'spec'])\n"
        "@pytest.mark.parametrize('case', descriptor_cases)\n"
        "def test_C_GATE_24_driven(case):\n    run(case['flags'])\n"
        "def helper_for_24(site):\n    run(['--resume-only'])\n")
    assert python_tests_with_carry_words(src, "C-GATE-24") == {"test_C_GATE_24_code", "test_C_GATE_24_doc",
                                                                "test_C_GATE_24_inline"}
    assert set(locked_test_modules()) >= {"test_gate_phase", "test_gate_phase_isolation", "test_gate_phase_workflow"}
    assert not [m for m in locked_test_modules() if "_r4_" in m]
    # the descriptor reader: `--resume-only` before any `--` and a non-null `inspection` count at any depth; words after
    # the first `--` are the checker's argv, and a null `inspection` is no inspection
    assert _runs_inspection_or_resume_only({"cases": [{"flags": ["--stage", "spec", "--resume-only"]}]})
    assert _runs_inspection_or_resume_only({"cases": [{"run": {"inspection": {"model": "opus"}}}]})
    assert not _runs_inspection_or_resume_only({"flags": ["--stage", "spec", "--", "tool", "--resume-only"]})
    assert not _runs_inspection_or_resume_only({"flags": ["--stage", "spec"], "inspection": None})


def test_C_GATE_19_r4_carry_ks_and_truthsnap_say_no_to_fakes(tmp_path):
    """@claim C-GATE-19 C-GATE-23 (the KS reader every carried object goes through, and TRUTHSNAP) — GREEN-TODAY: no
    driver runs. KS passes a well-formed resume-only answer, a checker row and an inspection error object, and says
    no to: a resume-only or inspection object without input_stamp, a checker object with one, an error key on exit 0,
    no error key on exit 2, a pin key without --pin-input, a stamp beside a null hash or a null stamp beside a hash,
    a stamp that is no hex. TRUTHSNAP tells apart an absent `.truth/`, an empty one, a new name, other bytes, the same
    bytes under a new inode (a rewrite), and a touch."""
    h = "a" * 64
    good_ro = {k: None for k in base.K13}
    good_ro.update(ok=False, exit=0, slug="acme", stage="spec", mode="resume-only", skipped=False, inputs=[],
                   input_hash=h, input_stamp="b" * 64, resume={"skip": False})
    good_row = {k: v for k, v in good_ro.items() if k != "input_stamp"}
    good_row.update(mode="checker", status="pass", ok=True, row_id=1)
    good_err = dict(good_ro, mode="inspection", exit=2, error="same_model: opus", resume=None)
    assert ks_problems(good_ro, "resume-only") == [] and ks_problems(good_row, "checker") == []
    assert ks_problems(good_err, "inspection") == []
    fakes = {"ro_without_stamp": (strip_stamp(good_ro), "resume-only"),
             "inspection_without_stamp": (strip_stamp(good_err), "inspection"),
             "checker_with_stamp": (dict(good_row, input_stamp="b" * 64), "checker"),
             "error_key_on_exit_0": (dict(good_ro, error="x: y"), "resume-only"),
             "no_error_key_on_exit_2": ({k: v for k, v in good_err.items() if k != "error"}, "inspection"),
             "pin_without_pin_input": (dict(good_row, pin=None), "checker"),
             "stamp_beside_null_hash": (dict(good_ro, input_hash=None), "resume-only"),
             "null_stamp_beside_hash": (dict(good_ro, input_stamp=None), "resume-only"),
             "stamp_not_hex": (dict(good_ro, input_stamp="B" * 64), "resume-only")}
    passed = sorted(name for name, (obj, mode) in fakes.items() if ks_problems(obj, mode) == [])
    assert passed == [], ("KS passed fakes", passed)
    repo = str(tmp_path)
    assert truthsnap(repo) is None
    os.makedirs(os.path.join(repo, ".truth"))
    empty = truthsnap(repo)
    assert empty == {}
    path = os.path.join(repo, ".truth", "ledger.jsonl")
    with open(path, "wb") as f:
        f.write(b"x\n")
    os.utime(path, ns=(iso.PAST_NS, iso.PAST_NS))
    one = truthsnap(repo)
    assert one != empty and one == truthsnap(repo)
    with open(path + ".tmp", "wb") as f:
        f.write(b"x\n")
    os.utime(path + ".tmp", ns=(iso.PAST_NS, iso.PAST_NS))
    assert truthsnap(repo) != one, "a new name"
    os.replace(path + ".tmp", path)
    assert truthsnap(repo) != one and truthsnap(repo)[path.rsplit(os.sep, 1)[1]][0] == b"x\n", "same bytes, new inode"
    again = truthsnap(repo)
    os.utime(path, None)
    assert truthsnap(repo) != again, "a touch"
    with open(path, "r+b") as f:
        f.write(b"y")
    os.utime(path, ns=(iso.PAST_NS, iso.PAST_NS))
    assert truthsnap(repo)[os.path.basename(path)][0] == b"y\n" and truthsnap(repo) != again, "other bytes"
