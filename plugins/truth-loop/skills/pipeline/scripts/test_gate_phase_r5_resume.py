"""Round-5 tests for gate_phase.py, the resume lane (truth-loop v2, build step 7; gate-phase spec revision 9).

Claims (docs/specs/gate-phase-claims.md): section 0.8 (the round-5 definitions) and the "Round 5" paragraph of each claim
this lane holds (claims section 5, round-5 lane table, key `resume`):
  C-GATE-27 (5a)-(5h)  L-2, M-6b, M-1: on a stage that ends in -inspection a resume-only hit needs the row the ledger's
                       gate_id names to read `checker: inspection` with a model holding a non-blank character; any other
                       row turns the ledger's hit into the driver's miss (skipped false, ok false, resume.skip false with
                       the ledger's own input_hash and gate_id and a non-empty reason, exit 0, no row, TRUTHSNAP equal).
                       Every other stage, and every answer the ledger gives as skip false, stays the ledger's, whole. The checker reads as typed
                       (no substring, case folding or trimming), a blank is what str.isspace() accepts, and the whole stage
                       text must end in -inspection.
  C-GATE-30 (5a)-(5d)  K-1: the spec's own steps, `cp -p` out of the repository and back, and a link removed and made again
                       through another file, each as real subprocesses: inputs_changed with input_hash equal to the
                       probe's, exit 2, no new line; then a fresh PROBE and INSPECT land a row.
  C-GATE-02 (5a)-(5e)  D18, K-6: the input_unreadable detail names the first unreadable input in the order of the stored
                       inputs list (sorted), never a later one; a token-1 or token-2 refusal prints inputs [] with
                       input_hash and input_stamp both null, in resume-only and in inspection mode.
  C-GATE-18 (5a), (5b) K-7: every relayed verdict the report's first line states becomes a row: the round-4 carry of the
                       claim re-runs with every report stating its call's status, and a verdict its report does not state
                       (pass, fail-under-a-pass-report, pass) answers report_unreadable and lands no row.
Requirements: R-GATE-02 (L-2, K-1, K-6), R-GATE-05 (tokens 1, 2, 4, 7; KS), R-GATE-07 (K-7), R-GATE-10. Every test names
its claim in its name and carries an `@claim` tag; claims_check maps a fixture to the id its file name starts with.

Known-bad descriptors (claims section 5, round-5 notes; this lane puts its key in the name): fixtures/known-bad/
C-GATE-27.resume.r5.json, C-GATE-30.resume.r5.json, C-GATE-02.resume.r5.json (key `round5_cases`) and
C-GATE-18.resume.r5.json (`round5_carry` and `round5_cases`). Every case carries `today`, a `why`, for RED a
`red_reason`, and `teeth`: the planted faults of claims section 2 (M68 to M101) or of the descriptor's `lane_faults`
that turn it red. No value of the C-GATE-18 descriptor holds an `inspection` key or a `--resume-only` flag list, since
the round-4 carry-list check (test_gate_phase_r4_carry.py, `locked_carry_set`) reads every C-GATE-18 descriptor without a
round-4 key as a locked one.

Shared helpers come from the modules beside this file, imported and never copied or edited: test_gate_phase.py (the Site
world under tmp_path, the driver command line, the 0.1 oracle arithmetic, the two ledger stores read back by the test,
ledger.py as its own `python3 -I` subprocess on a copy of G), test_gate_phase_r4_stamp.py (KS and assert_ks, the STAMP
oracle, TRUTHSNAP, PROBE, INSPECT, the planted-mode site, the refusal, answer and inspection-row checks) and
test_gate_phase_r4_carry.py (the C-GATE-18 carry entries and tests, re-run here as they stand with their locked cases
swapped for the stating form of 0.8). New here, under the names 0.8 gives them: VL, FIRSTLINE, the stating-report
writer, the L-2 miss check, the round-5 setup verbs (`ledger_gate` with its checker and model values, `inspect_passrow`
with a stating report, `cp_p_out_and_back`, `ln_s`, `relink_via`).

Evidence floor (claims 0.6): every driver run is its own `[sys.executable, "-I", SCRIPT, ...]` process against a fresh
repo under tmp_path, launched from an empty folder with HOME and XDG_CACHE_HOME pointed at empty folders; each case reads
the exit code, the stdout JSON parsed whole and both ledger stores itself, and compares TRUTHSNAP before and after.
Oracles (R17): resume answers come from ledger.py run as its own process on a copy of G taken right before the driver
runs; digests and STAMP come from the bytes and change times on disk, computed in this process; FIRSTLINE and VL are
computed here from the bytes the test wrote, never through the driver.

Colour today (the driver in this tree implements revision 2): every driver case reads RED. C-GATE-27: the miss cases
relay the ledger's hit (skipped true, ok true), the hits and the ledger's own misses lack input_stamp, and the cases that
plant an INSPECT row stop at that row's PROBE (no input_stamp; the parser refuses the --expect-* flags). C-GATE-30 and
C-GATE-18 stop at the PROBE. C-GATE-02: a PermissionError traceback (exit 1, stdout empty) in checker and resume-only
mode, a usage refusal of the six-flag line in inspection mode, and an input_missing object without input_stamp. GREEN
today: the four self-checks (no driver run), each one proving the check it backs can say no.

Overrides, for the mutation sweep only: GATE_PHASE_SCRIPT=<a copy named gate_phase.py with ledger.py beside it>;
test_gate_phase reads it at import, so every driver run here, PROBE and INSPECT included, runs that copy. ledger.py as
the oracle always runs from this folder.
"""
import copy
import os
import re
import shutil
import subprocess
import sys
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import test_gate_phase as base  # noqa: E402  the locked module: shared helpers by name, never its tests
import test_gate_phase_r4_carry as r4c  # noqa: E402  the round-4 carry lane: the C-GATE-18 carry this lane re-runs
import test_gate_phase_r4_stamp as r4s  # noqa: E402  the round-4 stamp lane: KS, STAMP, TRUTHSNAP, PROBE, INSPECT
from test_gate_phase import plugin_ledger_untouched  # noqa: E402,F401  suite-wide guard: the plugin's ledger never changes

LANE = "resume"
SPEC, DESIGN = "docs/acme-spec.md", "docs/acme-design.md"
STAGE_I, HASH0, RO, INSP, CHK = r4s.STAGE_I, r4s.HASH0, r4s.RO, r4s.INSP, "checker"
COLOURS = ("RED", "GREEN")
MUTANT_ID = re.compile(r"M[0-9]+[a-z]?")  # a planted fault of claims section 2


class Absent:
    """The value `dict.get(key, MISSING)` gives for a key the answer does not hold. It is no text, no number and no
    boolean, and equal to nothing a driver can print, so no check that reads a value (`isinstance(.., str)`, `==`) lets
    a missing key pass for a value (round-5 review: the old text "<key absent>" was a non-empty string, and a miss
    with no `reason` key passed the "non-empty text" check)."""

    def __repr__(self):
        return "<key absent>"


MISSING = Absent()
PLANT_TRIES, PLANT_PAUSE = 5, 0.05  # C-GATE-30 (5a): a stamp that did not move is planted again, then fails
R4_LOCKED_CASE = r4c.locked_case  # bound at import, before any test swaps it for its stating form

# ---- the lane's descriptors -------------------------------------------------------------------------------------------
CASE_KEYS = {
    "C-GATE-27": {"name", "kind", "check", "stage", "inputs", "setup", "planted_rows", "between", "expect", "steps",
                  "teeth", "today", "red_reason", "why"},
    "C-GATE-30": {"name", "check", "pre", "inputs", "between", "halves_move", "halves_hold", "bytes_and_mtime_hold",
                  "link_text_holds", "row", "expect", "then", "teeth", "today", "red_reason", "why"},
    "C-GATE-02": {"name", "check", "mode", "stage", "files", "modes", "absent", "argv_inputs", "orders_differ",
                  "expect", "skip_if_root", "teeth", "today", "red_reason", "why"},
    "C-GATE-18": {"name", "check", "model", "independent_of", "calls", "log_gates", "teeth", "today", "red_reason",
                  "why"},
}
# The expect keys follow the B_f lines of the claims (round 5): C-GATE-27 the expected `skipped`, `ok` and `resume`
# shape (`whole_ledger_answer` or `l2_miss`); C-GATE-02 `detail_has`, `detail_lacks` and the expected values.
EXPECT_KEYS = {
    "C-GATE-27": {"resume", "skipped", "ok", "ledger_skip", "ledger_reason", "gate_id"},
    "C-GATE-30": {"error_prefix", "exit", "hash_vs_probe", "stamp_vs_probe"},
    "C-GATE-02": {"error_prefix", "detail_has", "detail_lacks", "exit", "values"},
}
STEP_KEYS_27 = {"plant", "inspect_on_last_answer", "planted_rows", "expect"}
CALL_KEYS_18 = {"status", "states", "body", "expect"}
# How many cases each descriptor holds and which Check letters of the claim they cover. An empty `parametrize` list
# SKIPS a test without a word, so a descriptor that lost a case (or a letter) must read red here, never skip.
R5_COUNT = {"C-GATE-27": 31, "C-GATE-30": 3, "C-GATE-02": 10, "C-GATE-18": 1}
R5_CHECKS = {"C-GATE-27": {"5a", "5b", "5c", "5d", "5e", "5f", "5g", "5h"}, "C-GATE-30": {"5a", "5b", "5c"},
             "C-GATE-02": {"5a", "5b", "5c", "5d", "5e"}, "C-GATE-18": {"5b"}}
CARRY18_COUNT = {"case": 7, "refusal": 2, "sequence": 1}  # C-GATE-18 (5a): the ten round-4 carry entries it names


def descriptor(cid):
    doc = base.fixture(f"{cid}.{LANE}.r5")
    assert doc["claim"] == cid and doc.get("why") and doc.get("lane") == LANE, (cid, doc.get("claim"), doc.get("lane"))
    assert isinstance(doc.get("lane_faults"), dict), (cid, "lane_faults names the lane's own planted faults")
    return doc


def colour_ok(cid, c):
    assert c.get("why"), (cid, c.get("name"), "every case carries a non-empty why")
    assert c.get("today") in COLOURS and (c["today"] == "RED") is bool(c.get("red_reason")), (cid, c.get("name"))


def well_formed(cid, doc, c):
    """A case holds only keys a reader here reads (a key nobody reads would pass for nothing), a why, a colour (RED with
    its red_reason) and teeth: each a section-2 mutant id or a fault the descriptor's lane_faults describes."""
    assert set(c) <= CASE_KEYS[cid], (cid, c["name"], sorted(set(c) - CASE_KEYS[cid]))
    colour_ok(cid, c)
    assert c.get("teeth"), (cid, c["name"], "every case names the planted faults it turns red")
    for t in c["teeth"]:
        assert MUTANT_ID.fullmatch(t) or t in doc["lane_faults"], (cid, c["name"], t)
    expects = [c["expect"]] if "expect" in c else []
    if cid == "C-GATE-27" and c.get("kind") == "sequence":
        assert "expect" not in c and c.get("steps"), (c["name"], "a sequence keeps its expects in its steps")
        for step in c["steps"]:
            assert set(step) <= STEP_KEYS_27 and "expect" in step and "planted_rows" in step, (c["name"], step)
            expects.append(step["expect"])
    if cid == "C-GATE-18":
        for call in c["calls"]:
            assert set(call) <= CALL_KEYS_18, (c["name"], sorted(set(call) - CALL_KEYS_18))
    for exp in expects:
        if cid in EXPECT_KEYS:
            assert set(exp) <= EXPECT_KEYS[cid], (cid, c["name"], sorted(set(exp) - EXPECT_KEYS[cid]))


def r5_cases(cid, kind=None):
    """`round5_cases` of this lane's descriptor for `cid`, every case checked by `well_formed`, the count and the Check
    letters pinned; `kind` filters the C-GATE-27 cases (`answer` or `sequence`)."""
    doc = descriptor(cid)
    cases = doc["round5_cases"]
    names = [c["name"] for c in cases]
    assert len(names) == len(set(names)), names
    assert len(cases) == R5_COUNT[cid], (cid, len(cases), "a case lost or added: change R5_COUNT and the claim together")
    assert {c["check"] for c in cases} == R5_CHECKS[cid], (cid, sorted({c["check"] for c in cases}))
    for c in cases:
        well_formed(cid, doc, c)
    unused = set(doc["lane_faults"]) - {t for c in cases for t in c["teeth"]}
    assert not unused, (cid, sorted(unused), "a lane fault no case names proves nothing: name it in a case's teeth or drop it")
    if cid == "C-GATE-27":
        assert {c.get("kind") for c in cases} == {"answer", "sequence"}, "every C-GATE-27 case names its kind"
    return [c for c in cases if kind is None or c.get("kind") == kind]


@pytest.fixture
def r5site(tmp_path):
    """The round-4 stamp lane's site (the shared Site plus planted modes, restored in this fixture's finally)."""
    s = r4s.StampSite(tmp_path)
    try:
        yield s
    finally:
        s.restore_modes()


@pytest.fixture
def carry_site(tmp_path):
    """The round-4 carry lane's site: its INSPECT lines PROBE right before every row call (0.7)."""
    return r4c.CarrySite(tmp_path)


# ---- 0.8: the verdict line, computed here from the bytes the test wrote ----------------------------------------------------
def VL(st):
    """0.8 VL(st): the text `verdict: ` followed by st (lower case, one blank after the colon, nothing else)."""
    return "verdict: " + st


def FIRSTLINE(text):
    """0.8 FIRSTLINE(text): text up to its first newline, or all of text when it holds none."""
    return text.split("\n", 1)[0]


def states(raw, st):
    """0.8: a report states st exactly when FIRSTLINE(text).strip() == VL(st), text = the file's bytes decoded as UTF-8
    with replacement (str.strip with no argument: the blanks of R-GATE-12)."""
    text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else raw
    return FIRSTLINE(text).strip() == VL(st)


def stating_text(st, body):
    """REPORT(st, body) of 0.7 with the line VL(st): a report that states st."""
    text = VL(st) + "\n" + body
    assert states(text, st), (st, text[:80])
    return text


def report_file_stating(site, st, body):
    """A report file whose first line states `st` (0.8 expect key `states: true`: checked here on the bytes as written,
    before any run). Returns (path, text)."""
    text = stating_text(st, body)
    path = r4s.report_file(site, text)
    with open(path, "rb") as f:
        raw = f.read()
    assert raw == text.encode("utf-8") and states(raw, st), ("the report file does not state its status", path)
    return path, text


# =====================================================================================================================
# C-GATE-27 round 5 · L-2: a resume-only hit on an inspection stage needs an inspection row with a model
# =====================================================================================================================
LEDGER_GATE_KEYS = {"stage", "checker", "model", "status", "inputs", "report", "slug"}


def ledger_gate_r5(site, g):
    """Setup verb `ledger_gate` with its checker, model and slug values (claims 5, round-5 notes): one `ledger.py gate`
    call as its own `python3 -I` process on the bytes now on disk; `--model` only when the verb names one (an absent key
    or a JSON null is the spec's step with no --model), `--report` only when it names one, the slug the verb names (the
    case's own slug `acme` when it names none: a decoy row of another slug names it). The verb holds no other key (a key
    nobody reads would pass for nothing). The printed row must carry the slug, checker, model, status and stage given."""
    assert set(g) <= LEDGER_GATE_KEYS, ("ledger_gate holds a key nobody reads", sorted(set(g) - LEDGER_GATE_KEYS))
    slug = g.get("slug", "acme")
    args = ["gate", "--stage", g["stage"], "--checker", g["checker"], "--status", g["status"]]
    for p in g["inputs"]:
        args += ["--input", p]
    if g.get("report") is not None:
        args += ["--report", g["report"]]
    if g.get("model") is not None:
        args += ["--model", g["model"]]
    rec = base.ledger_json(site.repo, args, slug=slug, ok=(0,) if g["status"] == "pass" else (1,))
    assert (rec["slug"], rec["checker"], rec["model"], rec["status"], rec["stage"]) == (
        slug, g["checker"], g.get("model"), g["status"], g["stage"]), ("ledger.py gate stored another row", rec)
    return rec


def inspect_passrow_r5(site, stage, inputs, spec):
    """Setup verb `inspect_passrow` in its round-5 form: a PROBE on the case's stage and inputs, then one INSPECT pass
    row on the PROBE's two values with a report that states pass. The row must land as C-GATE-16 names it (one line,
    checker inspection, the model trimmed, the stored report), else the setup reads red."""
    assert stage == STAGE_I, ("inspect_passrow plants on the round-4 inspection stage", stage)
    h, s = r4s.probe(site, inputs, stage=stage)
    path, text = report_file_stating(site, "pass", spec["body"])
    run = r4s.observed(site, r4s.inspect_line(spec["model"], spec["independent_of"], "pass", path, h, s, inputs,
                                              stage=stage), watch=[path])
    r4s.expect_inspection_row(site, run, "pass", spec["model"], spec["independent_of"], text, inputs, h, s)


def plant27(site, step, stage, inputs):
    (verb, arg), = step.items()
    if verb == "ledger_gate":
        ledger_gate_r5(site, arg)
    elif verb == "inspect_passrow":
        inspect_passrow_r5(site, stage, inputs, arg)
    else:
        raise AssertionError(f"unknown C-GATE-27 setup verb: {step}")


def assert_planted_rows(site, want, inputs):
    """The rows the setup planted, read back from both stores before the run (E2): ids, checker and model in order,
    the record and the index in step, and every row on the bytes the run reads (one input hash, the claims' (5e)
    note: both rows on the same bytes, their ids asserted)."""
    want = [list(w) for w in want]
    recs = [r for _, r in base.gate_records(site.repo)]
    rows = base.sqlite_gate_rows(site.repo) or []
    assert [[r["id"], r["checker"], r["model"]] for r in recs] == want, ("record", recs, want)
    assert [[r["id"], r["checker"], r["model"]] for r in rows] == want, ("index", rows, want)
    base.assert_stores_agree(site.repo)
    digest, _ = base.oracle_inputs(site.repo, inputs)
    assert all(r["input_hash"] == digest for r in recs), ("a planted row on other bytes", [r["input_hash"] for r in recs])


def l2_shape(stage, oracle, recs):
    """The shape R-GATE-02's L-2 gives a resume-only answer, derived here from the rows the setup planted and the ledger's
    own answer, never read from the descriptor (R17): `l2_miss` exactly when the stage text ends in -inspection, the ledger
    answered `skip: true`, and the gate row that answer's gate_id names reads a checker other than the text `inspection`
    (compared as typed) or a model that is no text or holds no non-blank character (blank = what str.isspace() accepts,
    judged per character, so U+200B counts as a character and the empty text as no model); `whole_ledger_answer` in every
    other case. `recs` = the parsed jsonl gate records, in order."""
    if not stage.endswith("-inspection") or oracle["skip"] is not True:
        return "whole_ledger_answer"
    named = [r for r in recs if r["id"] == oracle["gate_id"]]
    assert len(named) == 1, ("the ledger's gate_id names no single gate row", oracle["gate_id"], recs)
    model = named[0]["model"]
    names_a_model = isinstance(model, str) and any(not ch.isspace() for ch in model)
    return "l2_miss" if named[0]["checker"] != "inspection" or not names_a_model else "whole_ledger_answer"


def check_ledger_answer(site, stage, oracle, exp):
    """Before the run: `ledger.py resume` on a copy of G answers what the case plants (setup sanity; the driver's `resume`
    is compared to this object itself, never to the descriptor's words, R17). Every miss case first asserts the ledger
    says `skip: true`, so the miss is the driver's own test and no setup slip (claims' round-5 tautology note). The
    case's expected `skipped` and `ok` must follow its `resume` shape: both false for the L-2 miss, both the ledger's
    skip for its whole answer. The shape itself must equal `l2_shape` of the planted rows, so a descriptor that calls a
    hit a miss (or the reverse) reads red on every driver."""
    assert oracle is not None, "ledger.py resume gave no answer on the copy"
    assert (oracle["skip"], oracle["reason"], oracle.get("gate_id")) == (
        exp["ledger_skip"], exp["ledger_reason"], exp["gate_id"]), ("ledger.py's own answer is not the planted one", oracle)
    assert exp["resume"] in ("l2_miss", "whole_ledger_answer"), exp
    want = False if exp["resume"] == "l2_miss" else exp["ledger_skip"]
    assert exp["skipped"] is want and exp["ok"] is want, ("the case's skipped and ok disagree with its resume shape", exp)
    if exp["resume"] == "l2_miss":
        assert oracle["skip"] is True, ("a miss case plants a ledger hit first", oracle)
    recs = [r for _, r in base.gate_records(site.repo)]
    derived = l2_shape(stage, oracle, recs)
    assert derived == exp["resume"], ("the case's resume shape is not the one R-GATE-02's L-2 gives its planted rows",
                                      derived, exp["resume"], recs)


def l2_miss_problems(obj, returncode, oracle, stage, digest, rows, stamp, slug="acme"):
    """The L-2 miss object of C-GATE-27's round-5 predicate, every value: key set K13 + input_stamp (KS, no error),
    exit 0 (process and object), mode resume-only, skipped false, ok false, status, row_id, checker and report_bytes
    null, slug and stage as typed, input_hash, inputs and input_stamp the values on disk (the 0.1 digest and rows,
    STAMP), and `resume` an object with skip false, the ledger's own input_hash and gate_id, and a reason that is a
    non-empty text. Returns the problems found ([] = the miss holds); booleans and ints compare by type too."""
    problems = []
    want = r4s.ks(RO, False)
    if set(obj) != want:
        problems.append(f"key set (KS): missing {sorted(want - set(obj))}, extra {sorted(set(obj) - want)}")
    exact = {"exit": 0, "mode": RO, "skipped": False, "ok": False, "status": None, "row_id": None, "checker": None,
             "report_bytes": None, "slug": slug, "stage": stage, "input_hash": digest, "inputs": rows,
             "input_stamp": stamp}
    for key, value in exact.items():
        got = obj.get(key, MISSING)
        if got != value or type(got) is not type(value):
            problems.append(f"{key}: {got!r}, want {value!r}")
    if returncode != 0:
        problems.append(f"process exit {returncode}, want 0 (a miss is an answer)")
    r = obj.get("resume", MISSING)
    if not isinstance(r, dict):
        problems.append(f"resume: {r!r}, want an object")
        return problems
    if r.get("skip", MISSING) is not False:
        problems.append(f"resume.skip: {r.get('skip', MISSING)!r}, want False")
    for key in ("input_hash", "gate_id"):
        got, value = r.get(key, MISSING), oracle.get(key, MISSING)
        if got != value or type(got) is not type(value):
            problems.append(f"resume.{key}: {got!r}, want the ledger's own {value!r}")
    reason = r.get("reason", MISSING)
    if not (isinstance(reason, str) and reason != ""):
        problems.append(f"resume.reason: {reason!r}, want a non-empty text")
    return problems


def check_answer(site, run, stage, inputs, oracle, exp):
    """A resume-only answer: the L-2 miss (every value, then nothing written: TRUTHSNAP, the record, the index, TREE(G)
    and the empty folders all equal), or the ledger's own answer whole (the round-4 check: KS with input_stamp ==
    STAMP, exit 0, `resume` equal key for key to ledger.py's answer on the copy, skipped = its skip, ok = skipped,
    nothing written) with TRUTHSNAP equal wherever .truth/ existed before; then `skipped` and `ok` as the case expects."""
    if exp["resume"] == "l2_miss":
        digest, rows, stamp = r4s.disk_values(site.repo, inputs)
        problems = l2_miss_problems(run.obj, run.proc.returncode, oracle, stage, digest, rows, stamp)
        assert problems == [], (problems, run.obj, base.stderr_text(run.proc)[-300:])
        r4s.nothing_written(site, run)
    else:
        assert exp["resume"] == "whole_ledger_answer", exp
        r4s.expect_answer(site, run, stage, oracle, inputs)
        if run.before.truth["exists"]:
            assert run.after.truth == run.before.truth, ("TRUTHSNAP changed on an answer", run.before.truth,
                                                         run.after.truth)
    assert run.obj["skipped"] is exp["skipped"] and run.obj["ok"] is exp["ok"], (
        "skipped and ok are not the case's", run.obj.get("skipped"), run.obj.get("ok"), exp)


@pytest.mark.parametrize("case", r5_cases("C-GATE-27", "answer"), ids=base.case_ids)
def test_C_GATE_27_r5_inspection_stage_hit_needs_an_inspection_row_with_a_model(r5site, case):
    """@claim C-GATE-27 — round 5 (R-GATE-02 with E-GATE-03; L-2, M-6b, M-1), cases (5a) to (5g). The planted rows come
    from ledger.py gate (or a PROBE plus INSPECT with a stating report) on the bytes the run reads, read back from both
    stores with their ids; ledger.py resume on a copy then says what the case plants (skip true before every miss), and
    the case's expected shape must equal what l2_shape derives from the planted rows. On a stage whose whole text ends in
    -inspection a hit stays a hit only when the row gate_id names reads checker inspection (as typed) with a model
    holding a non-blank character (blank = isspace()). The misses, every value asserted and nothing written: a no-model
    row (5a); another checker with a model, among them spec-inspection, Inspection and inspection plus a blank (5b); a
    model of blanks only, among them an em space and one model of all 29 blanks (5c); a later no-model row behind an
    INSPECT row, and a no-model row among later decoy rows with a model of another slug or another stage (5e);
    design-inspection and infra:runner-inspection (5f). The hits, the ledger's answer whole: an INSPECT row, a
    hand-written inspection row with model opus, " opus ", x, and U+200B alone (5d); the reverse order of (5e) and an
    INSPECT row among later no-model decoys of another slug or stage (5e); the same no-model row on stage spec,
    inspection, spec-inspection-notes or spec-inspection:v2 (5f); the ledger's own misses, no gate yet, a failed latest
    row and changed inputs (5g). Today: RED (each case's red_reason)."""
    site, stage, inputs, exp = r5site, case["stage"], case["inputs"], case["expect"]
    for step in case["setup"]:
        plant27(site, step, stage, inputs)
    assert_planted_rows(site, case["planted_rows"], inputs)
    for step in case.get("between", []):
        site.apply_setup(step)  # the shared verbs (append_bytes)
    oracle = base.resume_on(base.take_copy(site), "acme", stage, inputs, site.repo)
    check_ledger_answer(site, stage, oracle, exp)
    run = r4s.observed(site, r4s.common(stage, inputs) + ["--resume-only"])
    check_answer(site, run, stage, inputs, oracle, exp)


@pytest.mark.parametrize("case", r5_cases("C-GATE-27", "sequence"), ids=base.case_ids)
def test_C_GATE_27_r5_h_spec_last_step_two_misses_then_an_inspect_row_answers_a_hit(r5site, case):
    """@claim C-GATE-27 (5h) — the end of R-GATE-02's Pass/fail line, in its order on one repo: a ledger.py pass row
    with checker inspection and no model, then a probe (the L-2 miss, gate_id 1); a ledger.py pass row with
    spec_check.py and model opus, then a probe (the miss still, gate_id 2); INSPECT pass on that probe's input_hash and
    input_stamp with a stating report lands row 3 (C-GATE-16 row check), and the next probe answers the ledger's hit
    whole: skipped true, ok true, gate_id 3. Each probe is checked as an answer before its values are used. Today:
    RED (the first probe relays the ledger's hit)."""
    site, stage, inputs = r5site, case["stage"], case["inputs"]
    last = None
    for step in case["steps"]:
        for verb in step.get("plant", []):
            plant27(site, verb, stage, inputs)
        if "inspect_on_last_answer" in step:
            spec = step["inspect_on_last_answer"]
            assert last is not None, "an INSPECT step needs the probe before it"
            h, s = last.obj["input_hash"], last.obj["input_stamp"]  # that probe's two values, checked against the disk
            path, text = report_file_stating(site, spec["status"], spec["body"])
            row_run = r4s.observed(site, r4s.inspect_line(spec["model"], spec["independent_of"], spec["status"], path,
                                                          h, s, inputs, stage=stage), watch=[path])
            r4s.expect_inspection_row(site, row_run, spec["status"], spec["model"], spec["independent_of"], text,
                                      inputs, h, s)
        assert_planted_rows(site, step["planted_rows"], inputs)
        oracle = base.resume_on(base.take_copy(site), "acme", stage, inputs, site.repo)
        check_ledger_answer(site, stage, oracle, step["expect"])
        run = r4s.observed(site, r4s.common(stage, inputs) + ["--resume-only"])
        check_answer(site, run, stage, inputs, oracle, step["expect"])
        last = run


def test_C_GATE_27_r5_miss_check_says_no_to_planted_fakes(tmp_path):
    """@claim C-GATE-27 — GREEN-TODAY: ledger.py oracle and helper self-check only (no driver run); it sits beside the
    driver cases above. On a repo where ledger.py gate planted a no-model inspection pass row (ledger.py resume on a
    copy: skip true, gate_id 1), the miss object the round-5 predicate names passes `l2_miss_problems`, and each fake
    reads as a problem: the ledger's hit relayed (revision 2), M97 (resume.skip kept true, ok true, exit 2), M98
    (gate_id dropped, a null resume.input_hash), no input_stamp, the stamp of other bytes, an error key, a row id, an
    empty, absent or non-text reason, a key missing from the answer or from its resume object (the sentinel MISSING
    equals no value, so an absent key never passes for a value), a 0 for false, a gate_id as text, and a process exit
    that differs from the object. The same test holds `l2_shape`, the oracle that derives each case's expected `resume`
    shape from the planted rows, to R-GATE-02's L-2 on hand-built rows (the checker as typed, the model by isspace(),
    the whole stage text, and the row gate_id names)."""
    site = r4s.StampSite(tmp_path)
    ledger_gate_r5(site, {"stage": STAGE_I, "checker": "inspection", "status": "pass", "inputs": [SPEC]})
    oracle = base.resume_on(base.take_copy(site), "acme", STAGE_I, [SPEC], site.repo)
    assert oracle is not None and oracle["skip"] is True and oracle["gate_id"] == 1, oracle
    digest, rows, stamp = r4s.disk_values(site.repo, [SPEC])
    good = {k: None for k in base.K13}
    good.update({"ok": False, "exit": 0, "slug": "acme", "stage": STAGE_I, "mode": RO, "skipped": False,
                 "input_hash": digest, "inputs": rows, "input_stamp": stamp,
                 "resume": {"skip": False, "reason": "the latest pass row names no inspection model",
                            "input_hash": oracle["input_hash"], "gate_id": oracle["gate_id"]}})
    assert l2_miss_problems(good, 0, oracle, STAGE_I, digest, rows, stamp) == []

    def fake(code=0, **changes):
        obj = copy.deepcopy(good)
        for key, value in changes.items():
            if key.startswith("resume_"):
                name = key[len("resume_"):]
                if value is MISSING:
                    obj["resume"].pop(name)
                else:
                    obj["resume"][name] = value
            elif value is MISSING:
                obj.pop(key)
            else:
                obj[key] = value
        return obj, code

    fakes = {
        "the ledger's hit relayed": fake(skipped=True, ok=True, resume=dict(oracle)),
        "M97 resume.skip kept true": fake(resume_skip=True),
        "M97 ok true": fake(ok=True),
        "M97 exit 2": fake(2, exit=2),
        "M98 gate_id dropped": fake(resume_gate_id=MISSING),
        "M98 resume.input_hash null": fake(resume_input_hash=None),
        "no input_stamp": fake(input_stamp=MISSING),
        "the stamp of other bytes": fake(input_stamp=HASH0),
        "an error key": fake(error="internal_error: planted"),
        "a row id": fake(row_id=2),
        "an empty reason": fake(resume_reason=""),
        "a reason that is no text": fake(resume_reason=None),
        "no reason key": fake(resume_reason=MISSING),
        "no skip key": fake(resume_skip=MISSING),
        "no input_hash key": fake(resume_input_hash=MISSING),
        "no resume object": fake(resume=MISSING),
        "no status key": fake(status=MISSING),
        "no checker key": fake(checker=MISSING),
        "a 0 for false": fake(skipped=0),
        "a gate_id as text": fake(resume_gate_id="1"),
        "a process exit that differs": fake(1),
    }
    for name, (obj, code) in fakes.items():
        assert l2_miss_problems(obj, code, oracle, STAGE_I, digest, rows, stamp) != [], name

    # l2_shape, the oracle behind every case's expected `resume` shape, on hand-built rows: R-GATE-02's L-2 line by line
    def shape(stage, skip, rows, gate_id):
        return l2_shape(stage, {"skip": skip, "gate_id": gate_id if skip else None}, rows)

    def one(checker, model):
        return [{"id": 7, "checker": checker, "model": model}]

    whole, l2 = "whole_ledger_answer", "l2_miss"
    rule = [  # (stage, ledger skip, checker, model, shape)
        (STAGE_I, True, "inspection", "opus", whole), (STAGE_I, True, "inspection", " opus ", whole),
        (STAGE_I, True, "inspection", "x", whole), (STAGE_I, True, "inspection", "\u200b", whole),
        (STAGE_I, True, "inspection", None, l2), (STAGE_I, True, "inspection", "", l2),
        (STAGE_I, True, "inspection", " \t\u00a0\u2003\n", l2),
        (STAGE_I, True, "Inspection", "opus", l2), (STAGE_I, True, "inspection ", "opus", l2),
        (STAGE_I, True, "spec-inspection", "opus", l2), (STAGE_I, True, "spec_check.py", "opus", l2),
        (STAGE_I, False, "inspection", None, whole),
        ("spec", True, "inspection", None, whole), ("inspection", True, "inspection", None, whole),
        ("spec-inspection-notes", True, "inspection", None, whole), ("spec-inspection:v2", True, "inspection", None, whole),
        ("design-inspection", True, "inspection", None, l2), ("infra:runner-inspection", True, "inspection", None, l2),
    ]
    for stage, skip, checker, model, want in rule:
        got = shape(stage, skip, one(checker, model), 7)
        assert got == want, ("l2_shape disagrees with R-GATE-02's L-2", stage, skip, checker, model, got, want)
    two = [{"id": 1, "checker": "inspection", "model": "opus"}, {"id": 2, "checker": "inspection", "model": None}]
    assert shape(STAGE_I, True, two, 1) == whole and shape(STAGE_I, True, two, 2) == l2, "the row gate_id names decides"


# =====================================================================================================================
# C-GATE-30 round 5 · K-1: `cp -p` and a link made again, as real subprocesses
# =====================================================================================================================
def need_tools(*names):
    missing = [n for n in names if shutil.which(n) is None]
    if missing:
        pytest.skip(f"{', '.join(missing)} not on PATH: the K-1 steps run as real subprocesses, so the case never passes "
                    "without them")


def sh(site, argv):
    """One real subprocess step in the repo (cp, ln, rm); it must succeed."""
    p = subprocess.run(argv, cwd=site.repo, capture_output=True, timeout=base.TIMEOUT)
    assert p.returncode == 0, (argv, p.returncode, p.stderr.decode("utf-8", "replace")[-300:])


def plant30(site, step):
    """The round-5 verbs of C-GATE-30 (claims 5, round-5 notes): `write` (the shared verb), `ln_s` [link, target] (one
    `ln -s`), `relink_via` [link, other, first] (`rm`, `ln -s` to other, `rm`, `ln -s` to first) and
    `cp_p_out_and_back` <rel> (two `cp -p` processes: out to a folder outside the repository, then back over <rel>)."""
    if "write" in step:
        site.apply_setup(step)
        return
    (verb, arg), = step.items()
    if verb == "ln_s":
        link, target = arg
        sh(site, ["ln", "-s", target, link])
        assert os.readlink(site.path(link)) == target, (link, os.readlink(site.path(link)))
    elif verb == "relink_via":
        link, other, first = arg
        assert os.readlink(site.path(link)) == first, ("relink_via starts from the first file", link)
        for argv in (["rm", link], ["ln", "-s", other, link], ["rm", link], ["ln", "-s", first, link]):
            sh(site, argv)
    elif verb == "cp_p_out_and_back":
        outside = os.path.join(site.base, "outside-copies")
        os.makedirs(outside, exist_ok=True)
        far = os.path.join(outside, os.path.basename(arg))
        assert os.path.commonpath([far, site.repo]) != site.repo, "the copy lies outside the repository"
        sh(site, ["cp", "-p", arg, far])
        sh(site, ["cp", "-p", far, arg])
    else:
        raise AssertionError(f"unknown C-GATE-30 verb: {step}")


def halves(site, names):
    """Each entry's two halves of STAMP: (`lstat`, name) the change time of the name itself, (`stat`, name) the change
    time of the file it reaches."""
    out = {}
    for rel in names:
        out[("lstat", rel)] = os.lstat(site.path(rel)).st_ctime_ns
        out[("stat", rel)] = os.stat(site.path(rel)).st_ctime_ns
    return out


def kept_state(site, case):
    """What the K-1 step must leave as it was: the bytes and modification time of `bytes_and_mtime_hold`, the link text
    of `link_text_holds`."""
    files = {rel: (base.sha256_path(site.path(rel)), os.stat(site.path(rel)).st_mtime_ns)
             for rel in case["bytes_and_mtime_hold"]}
    links = {rel: os.readlink(site.path(rel)) for rel in case["link_text_holds"]}
    return files, links


def plant_until_the_stamp_moves(site, case, names, s, was):
    """Plant the case's steps; when STAMP still equals the probe's or a half the case names as moving held, wait a
    moment and plant again; after PLANT_TRIES plants fail (C-GATE-30 (5a): fails, never passes, on a stamp that will
    not move). Returns the halves after the plant."""
    for _ in range(PLANT_TRIES):
        for step in case["between"]:
            plant30(site, step)
        now = halves(site, names)
        still = [h for h in case["halves_move"] if now[tuple(h)] == was[tuple(h)]]
        if not still and r4s.stamp_of(site.repo, names) != s:
            return now
        time.sleep(PLANT_PAUSE)
    pytest.fail(f"after {PLANT_TRIES} plants the stamp did not move ({still} held): a stamp that will not move fails "
                "this case, never passes it")


def k1_world(site, case):
    """The pre steps, a PROBE, the K-1 step (planted until the stamp moves) and the facts the case stands on, all
    checked in this process before the driver runs: the halves the case names as moving moved and the others held
    (the lstat half moves in (5b) alone, the stat half in (5c) alone), the bytes and modification times named held,
    the link text held, the two design files differ where a link names one of them, and the digest of the disk still
    equals the probe's input_hash (the hash alone could not refuse). Returns (inputs, names, h, s)."""
    for step in case["pre"]:
        plant30(site, step)
    written = [site.path(step["write"]) for step in case["pre"] if "write" in step]
    for rel in case["link_text_holds"]:
        target = os.path.join(os.path.dirname(site.path(rel)), os.readlink(site.path(rel)))
        assert written and all(base.sha256_path(w) != base.sha256_path(target) for w in written), (
            "the link's first file and the second design file must hold different bytes", rel, written)
    inputs = case["inputs"]
    h, s = r4s.probe(site, inputs)
    names = [r["path"] for r in base.oracle_inputs(site.repo, inputs)[1]]
    was = halves(site, names)
    files, links = kept_state(site, case)
    now = plant_until_the_stamp_moves(site, case, names, s, was)
    held = [h_ for h_ in case["halves_hold"] if now[tuple(h_)] != was[tuple(h_)]]
    assert not held, ("a half the case names as held moved: not the world the case names", held)
    assert kept_state(site, case) == (files, links), ("the K-1 step changed bytes, a modification time or a link text",
                                                      files, links, kept_state(site, case))
    assert base.oracle_inputs(site.repo, inputs)[0] == h, "the K-1 step changed the inputs' bytes"
    return inputs, names, h, s


@pytest.mark.parametrize("case", r5_cases("C-GATE-30"), ids=base.case_ids)
def test_C_GATE_30_r5_k1_steps_end_in_inputs_changed_then_a_fresh_probe_lands(r5site, case):
    """@claim C-GATE-30 — round 5 (R-GATE-02; K-1, K-6, L-6), cases (5a) to (5d). After a PROBE: (5a) `cp -p` the spec
    out of the repository and back over itself (bytes and modification time equal, STAMP moved); (5b) the link to the
    first design file removed, made to the second, removed, made to the first (the link's own change time moved, the
    file it reaches held); (5c) `cp -p` the first design file out and back with the link untouched (the reached file's
    change time moved, the link's held); each step a real subprocess and its facts asserted here before the run. Then
    INSPECT pass on the probe's two values with a stating report: inputs_changed, exit 2, input_hash equal to the
    probe's and to the disk's digest, input_stamp the disk's STAMP and not the probe's, KS + error, no new line,
    TRUTHSNAP equal, the report file untouched. (5d): a fresh PROBE (same hash, a new stamp) and INSPECT on its values
    land one row, so the refusal came from the stamp and not from the setup. Today: RED (at the PROBE)."""
    need_tools("cp", "ln", "rm")
    site = r5site
    inputs, names, h, s = k1_world(site, case)
    row, exp = case["row"], case["expect"]
    path, _ = report_file_stating(site, row["status"], row["body"])
    run = r4s.observed(site, r4s.inspect_line(row["model"], row["independent_of"], row["status"], path, h, s, inputs),
                       watch=[path])
    assert exp["exit"] == 2, exp
    r4s.expect_refusal(site, run, INSP, exp["error_prefix"], inputs, hashed=True)
    assert (run.obj["input_hash"] == h) is (exp["hash_vs_probe"] == "equal"), (run.obj["input_hash"], h)
    assert (run.obj["input_stamp"] == s) is (exp["stamp_vs_probe"] == "equal"), (run.obj["input_stamp"], s)
    then = case["then"]
    assert then["fresh_probe"] is True and then["outcome"] == "row", then
    h2, s2 = r4s.probe(site, inputs)
    assert h2 == h and s2 != s, ("the fresh PROBE reads the same bytes and the moved stamp", h, h2, s, s2)
    path2, text2 = report_file_stating(site, then["status"], row["body"])
    run2 = r4s.observed(site, r4s.inspect_line(row["model"], row["independent_of"], then["status"], path2, h2, s2,
                                               inputs), watch=[path2])
    assert then["exit"] == (0 if then["status"] == "pass" else 1), then
    r4s.expect_inspection_row(site, run2, then["status"], row["model"], row["independent_of"], text2, inputs, h2, s2)


def mutant_stamps(site, names):
    """The stamps the section-2 mutants of this claim would print, computed here (never by a driver): M68 from
    modification times, M69 from os.stat twice, M99 from os.lstat twice; M70c compares the bytes alone (the digest)."""
    def text(pick):
        return "".join(pick(site.path(n)) for n in names)
    return {
        "M68": text(lambda p: f"{os.lstat(p).st_mtime_ns}\n{os.stat(p).st_mtime_ns}\n"),
        "M69": text(lambda p: f"{os.stat(p).st_ctime_ns}\n{os.stat(p).st_ctime_ns}\n"),
        "M99": text(lambda p: f"{os.lstat(p).st_ctime_ns}\n{os.lstat(p).st_ctime_ns}\n"),
        "M70c": base.oracle_inputs(site.repo, names)[0],
    }


def test_C_GATE_30_r5_k1_steps_move_the_named_half_and_beat_their_mutant_stamps(tmp_path):
    """@claim C-GATE-30 — GREEN-TODAY: oracle self-check only (no driver run); it sits beside the driver cases above. On
    a fresh G per case the case's own steps (real cp, ln and rm processes) keep the bytes, move the halves the case
    names and hold the others, and move STAMP; and each step defeats the stamp of every mutant its `teeth` names: the
    M68 stamp (modification times) stays equal across (5a)'s and (5c)'s cp -p, the M69 stamp (os.stat twice) across
    (5b)'s relink, the M99 stamp (os.lstat twice) across (5c)'s copy of the reached file, and the bytes (M70c) across
    all three. So a driver carrying one of those faults sees no change and lands the row each case refuses."""
    need_tools("cp", "ln", "rm")
    stamp_teeth = {"M68", "M69", "M99", "M70c"}
    for case in r5_cases("C-GATE-30"):
        site = r4s.StampSite(tmp_path / case["name"])
        for step in case["pre"]:
            plant30(site, step)
        names = [r["path"] for r in base.oracle_inputs(site.repo, case["inputs"])[1]]
        s = r4s.stamp_of(site.repo, names)
        was, before = halves(site, names), mutant_stamps(site, names)
        now = plant_until_the_stamp_moves(site, case, names, s, was)
        assert r4s.stamp_of(site.repo, names) != s, case["name"]
        assert all(now[tuple(x)] == was[tuple(x)] for x in case["halves_hold"]), (case["name"], now, was)
        after = mutant_stamps(site, names)
        named = set(case["teeth"]) & stamp_teeth
        assert named, (case["name"], "a case names the mutant stamp its step defeats")
        for m in sorted(named):
            assert after[m] == before[m], (case["name"], m, "the step moves this mutant's stamp: it cannot be a tooth")


# =====================================================================================================================
# C-GATE-02 round 5 · D18: the detail names the first unreadable input in sorted order; K-6: the nulls come in pairs
# =====================================================================================================================
SENTINEL_CODE = "open({!r}, 'w').write('x')"


def guard02(site, case):
    """Before the run, in this process (C-GATE-02 round-4 tautology notes; Permissions rule of 0.7): each planted mode
    took hold (StampSite.plant_mode asserts it) on a regular file that open(..., "rb") refuses here; every other argv
    input reads as a regular file, or is absent where the case says so; and the repo is fresh (no .truth/)."""
    for rel in case["modes"]:
        full = site.path(rel)
        assert os.path.isfile(full), (rel, "an unreadable input is a regular file after following links")
        with pytest.raises(PermissionError):
            open(full, "rb").close()
    for rel in case["argv_inputs"]:
        if rel in case["modes"]:
            continue
        if rel in case.get("absent", []):
            assert not os.path.lexists(site.path(rel)), (rel, "the case names this input absent")
        else:
            with open(site.path(rel), "rb") as f:
                f.read()
    assert not os.path.lexists(site.path(".truth")), "every C-GATE-02 round-5 case starts on a fresh repo"


def rule_detail_name(case):
    """The name the D18 rule puts in the detail: the first unreadable input in the order the stored inputs list takes
    (sorted by path, R-GATE-10); for input_missing the first missing input in that order."""
    names = sorted(set(case["argv_inputs"]))
    bad = [n for n in names if n in case["modes"] or n in case.get("absent", [])]
    return bad[0]


def k6_values(mode):
    """K-6: a token-1 or token-2 refusal prints inputs [] and input_hash null, with input_stamp null beside it in
    resume-only and inspection mode (checker mode prints no input_stamp key, KS)."""
    values = {"inputs": [], "input_hash": None}
    if mode != CHK:
        values["input_stamp"] = None
    return values


def token12_problems(obj, returncode, mode, exp):
    """A token-1 or token-2 refusal (claims 0.2, 0.7 T8, K-6): exit 2 (process and object), KS with error for the mode,
    the token and the detail rules of the case, ok and skipped false, status, row_id, checker, resume and report_bytes
    null, inputs [] with input_hash null, and in resume-only and inspection mode input_stamp null beside it (never one
    of the pair beside a null). Returns the problems found ([] = holds)."""
    problems = []
    want = r4s.ks(mode, True)
    if set(obj) != want:
        problems.append(f"key set (KS): missing {sorted(want - set(obj))}, extra {sorted(set(obj) - want)}")
    if not (returncode == 2 == obj.get("exit")):
        problems.append(f"exit: process {returncode}, object {obj.get('exit', MISSING)!r}, want 2")
    err = obj.get("error")
    prefix = exp["error_prefix"] + ": "
    if not (isinstance(err, str) and err.startswith(prefix)):
        problems.append(f"error: {err!r}, want it to start {prefix!r}")
    else:
        detail = err[len(prefix):]
        problems += [f"detail {detail!r} lacks {w!r}" for w in exp["detail_has"] if w not in detail]
        problems += [f"detail {detail!r} holds {w!r}" for w in exp["detail_lacks"] if w in detail]
    exact = {"mode": mode, "ok": False, "skipped": False, "status": None, "row_id": None, "checker": None,
             "resume": None, "report_bytes": None, **k6_values(mode)}
    for key, value in exact.items():
        got = obj.get(key, MISSING)
        if got != value or type(got) is not type(value):
            problems.append(f"{key}: {got!r}, want {value!r}")
    return problems


@pytest.mark.parametrize("case", r5_cases("C-GATE-02"), ids=base.case_ids)
def test_C_GATE_02_r5_unreadable_detail_follows_the_inputs_order_and_the_nulls_come_in_pairs(r5site, case):
    """@claim C-GATE-02 — round 5 (R-GATE-02, R-GATE-05 tokens 1 and 2; D18, K-6), cases (5a) to (5e), each on a fresh
    repo. (5a) docs/a.md and docs/b.md at mode 000 beside a readable spec, given as --input docs/b.md --input docs/a.md
    --input <spec> (argv order and sorted order name different files): input_unreadable whose detail holds docs/a.md
    and not docs/b.md, in checker mode (its checker would write a sentinel; none appears), resume-only mode and
    inspection mode (INSPECT with HASH0 for both expect values and a stating report); (5b) the same command with
    docs/b.md alone at mode 000 names docs/b.md and not docs/a.md; (5c) resume-only with --input docs/missing.md and
    (5d) with the spec at mode 000; (5e) their inspection twins: inputs [], input_hash and input_stamp both null, KS +
    error, exit 2. Every case: no row, TRUTHSNAP equal (.truth/ stays absent), TREE(G) and the empty folders as they
    were, the report file untouched. The planted modes, the readable and absent inputs and the rule's own name for the
    detail are checked here before the run. Today: RED (each case's red_reason)."""
    site, exp, mode = r5site, case["expect"], case["mode"]
    if case["skip_if_root"] and os.geteuid() == 0:
        pytest.skip("running as root: a mode-000 file stays readable, so the planted fault does not hold")
    for rel, text in case["files"].items():
        base.write_file(site.path(rel), text)
    for rel, m in case["modes"].items():
        site.plant_mode(site.path(rel), m)
    guard02(site, case)
    named = rule_detail_name(case)
    assert exp["detail_has"] == [named], ("the descriptor's detail_has disagrees with the D18 rule", named, exp)
    if case["orders_differ"]:
        argv_first = next(n for n in case["argv_inputs"] if n in case["modes"])
        assert argv_first != named and len(case["modes"]) > 1, ("argv order and sorted order must name different files",
                                                                argv_first, named)
    argv, stage, watch = case["argv_inputs"], case["stage"], []
    if mode == "checker":
        flags, obj_mode = r4s.common(stage, argv) + ["--", base.PY, "-c", SENTINEL_CODE.format(site.sentinel)], CHK
    elif mode == "resume_only":
        flags, obj_mode = r4s.common(stage, argv) + ["--resume-only"], RO
    else:
        assert mode == "inspect", mode
        path, _ = report_file_stating(site, "pass", "reasons: the inputs were read in full\n")
        flags, obj_mode, watch = r4s.inspect_line("opus", "fable", "pass", path, HASH0, HASH0, argv, stage=stage), INSP, [
            path]
    assert exp["exit"] == 2 and exp["values"] == k6_values(obj_mode), ("the case's exit and values are not K-6's", exp)
    run = r4s.observed(site, flags, watch=watch)
    problems = token12_problems(run.obj, run.proc.returncode, obj_mode, exp)
    assert problems == [], (problems, run.obj, base.stderr_text(run.proc)[-300:])
    r4s.assert_ks(run.obj, obj_mode, error=True)  # the round-4 value rules of the other keys
    r4s.nothing_written(site, run)
    assert run.after.truth == {"exists": False}, ("a token-1 or token-2 refusal made .truth/", run.after.truth)
    assert not os.path.lexists(site.sentinel), "the checker ran"


def test_C_GATE_02_r5_detail_rule_tells_sorted_order_from_argv_order_and_from_a_list():
    """@claim C-GATE-02 — GREEN-TODAY: descriptor and rule self-check only (no driver run); it sits beside the driver
    cases above. For every (5a) and (5b) case, in each of the three modes, the detail the D18 rule prints (the first
    unreadable input in sorted order) passes the case's detail checks, and each faulty detail fails one case of the
    pair at least: the first unreadable input in argv order (M100), every unreadable input listed (M101) and the first
    input of the sorted set, readable or not (RS10)."""
    cases = [c for c in r5_cases("C-GATE-02") if c["check"] in ("5a", "5b")]

    def passes(detail, c):
        e = c["expect"]
        return all(w in detail for w in e["detail_has"]) and not any(w in detail for w in e["detail_lacks"])

    faults = {
        "M100": lambda c: next(n for n in c["argv_inputs"] if n in c["modes"]),
        "M101": lambda c: ", ".join(n for n in sorted(c["argv_inputs"]) if n in c["modes"]),
        "RS10": lambda c: sorted(c["argv_inputs"])[0],
    }
    for mode in ("checker", "resume_only", "inspect"):
        group = [c for c in cases if c["mode"] == mode]
        assert {c["check"] for c in group} == {"5a", "5b"}, (mode, [c["name"] for c in group])
        for c in group:
            assert passes(rule_detail_name(c), c), (c["name"], rule_detail_name(c))
        for fault, detail_of in faults.items():
            assert any(not passes(detail_of(c), c) for c in group), (mode, fault, "no case says no to this detail")
            assert all(fault in c["teeth"] for c in group if not passes(detail_of(c), c)), (mode, fault, "teeth")


# =====================================================================================================================
# C-GATE-18 round 5 · K-7: every relayed verdict the report states becomes a row
# =====================================================================================================================
def stored_report(insp, text):
    """The stored report of an inspection row (C-GATE-16, 0.8): `independent_of: <author, trimmed>`, one newline, then
    the file's whole decoded text."""
    return "independent_of: " + insp["independent_of"].strip() + "\n" + text


def stated_inspection(insp):
    """One inspection call in its round-5 form (0.8 carry rule): its report text becomes the body, byte for byte,
    behind VL(<its own --status>) and one newline. Returns (the new call, old text, new text)."""
    assert not (r4c.insp_lane.REPORT_SHAPES & set(insp)), ("the carry restates report_text alone", sorted(insp))
    old = insp.get("report_text") or ""
    new = stating_text(insp["status"], old)
    return {**insp, "report_text": new}, old, new


def restate_expect(exp, insp, old, new):
    """An expect block of a call whose report changed: the stored-report literal and its byte count follow the file as
    written (0.8); the locked literal must first equal the stored form of the locked text, so the carry changes
    nothing else."""
    if exp is None:
        return
    if "report_equals" in exp:
        assert exp["report_equals"] == stored_report(insp, old), ("the locked literal is no stored report", exp)
        exp["report_equals"] = stored_report(insp, new)
    if "report_bytes" in exp:
        assert exp["report_bytes"] == len(stored_report(insp, old).encode("utf-8")), exp
        exp["report_bytes"] = len(stored_report(insp, new).encode("utf-8"))


def stating(case):
    """A locked C-GATE-18 case (in the shape the round-4 carry reads it) with every inspection call stating its own
    status: the row call, its pre-runs, a sequence's runs, the refusal's twin (it shares the row call's report), and
    the expected stored reports (`report_equals`, `report_bytes`, a sequence's `log_gates`). A call that ends at a
    usage refusal keeps the same stating file, which the refusal never reads."""
    c = copy.deepcopy(case)
    if c.get("inspection") is not None:
        insp, old, new = stated_inspection(c["inspection"])
        restate_expect(c.get("expect"), c["inspection"], old, new)
        restate_expect((c.get("control") or {}).get("expect"), c["inspection"], old, new)
        c["inspection"] = insp
    for pre in c.get("pre_runs", []):
        if pre.get("inspection") is not None:
            pre["inspection"] = stated_inspection(pre["inspection"])[0]
    texts = []
    for run in c.get("runs", []):
        insp, old, new = stated_inspection(run["inspection"])
        restate_expect(run.get("expect"), run["inspection"], old, new)
        texts.append((run["inspection"], old, new))
        run["inspection"] = insp
    if "log_gates" in c:
        assert len(c["log_gates"]) == len(texts), ("one log gate per run", c["name"])
        for gate, (insp, old, new) in zip(c["log_gates"], texts):
            assert gate["report"] == stored_report(insp, old), (c["name"], gate)
            gate["report"] = stored_report(insp, new)
    return c


def stating_locked_case(ref):
    return stating(R4_LOCKED_CASE(ref))


def carry18_entries(kind=None):
    """`round5_carry` of C-GATE-18.resume.r5.json, each resolved by name to its round-4 carry entry (C-GATE-18.carry.json)
    of the same kind; the two lists name the same ten entries, counted per kind."""
    doc = descriptor("C-GATE-18")
    r4 = {e["name"]: e for e in r4c.carry_fixture("C-GATE-18")["carry"]}
    mine = doc["round5_carry"]
    names = [e["name"] for e in mine]
    assert len(names) == len(set(names)) and set(names) == set(r4), (
        "every round-4 carry entry of C-GATE-18 has its round-5 form, and no other", sorted(set(names) ^ set(r4)))
    kinds = {}
    for e in mine:
        assert set(e) == {"name", "kind", "teeth", "today", "red_reason", "why"} - (
            {"red_reason"} if e.get("today") == "GREEN" else set()), (e["name"], sorted(e))
        colour_ok("C-GATE-18", e)
        assert e["teeth"] and all(MUTANT_ID.fullmatch(t) or t in doc["lane_faults"] for t in e["teeth"]), e
        assert r4[e["name"]]["kind"] == e["kind"], (e["name"], e["kind"], r4[e["name"]]["kind"])
        kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
    assert kinds == CARRY18_COUNT, kinds
    return [pytest.param(r4[e["name"]], id=e["name"]) for e in mine if kind is None or e["kind"] == kind]


@pytest.mark.parametrize("entry", carry18_entries("case"))
def test_C_GATE_18_r5_carry_every_stated_verdict_lands_a_row(carry_site, monkeypatch, entry):
    """@claim C-GATE-18 (5a) — the carry with a stating report: the round-4 carry test of every row case (c, d of
    C-GATE-18.json; a2, e, e2, c2, d2 of C-GATE-18.inspection.json) re-runs as it stands, every assertion kept, with
    each inspection call's report (the row call and its pre-runs) stating that call's own status and the stored-report
    literals following the file as written (0.8): one row whatever the ledger holds, old rows byte for byte, exit per
    --status, KS, resume null. Today: RED (at the round-4 carry's PROBE)."""
    monkeypatch.setattr(r4c, "locked_case", stating_locked_case)
    r4c.test_C_GATE_18_r4_carry_every_relayed_verdict_lands_a_row(carry_site, entry)


@pytest.mark.parametrize("entry", carry18_entries("refusal"))
def test_C_GATE_18_r5_carry_force_beside_inspect_refused_and_its_stated_twin_lands(carry_site, monkeypatch, entry):
    """@claim C-GATE-18 (5a) — the twins of b2 and b3 with a stating report: the round-4 carry test re-runs as it
    stands (the INSPECT line plus --force stays a usage refusal, exit 2, nothing on stdout, no row, TRUTHSNAP equal;
    its twin without --force lands the control's row), with the pre-run's and the row call's reports stating their
    own status (0.8). Today: RED (at the round-4 carry's PROBE)."""
    monkeypatch.setattr(r4c, "locked_case", stating_locked_case)
    r4c.test_C_GATE_18_r4_carry_force_beside_inspection_refused_and_its_twin_lands(carry_site, entry)


@pytest.mark.parametrize("entry", carry18_entries("sequence"))
def test_C_GATE_18_r5_carry_f_three_stated_inspections_land_three_rows_in_order(carry_site, monkeypatch, entry):
    """@claim C-GATE-18 (5a) — f_three_inspections with a stating report per call (pass, pass, fail): the round-4 carry
    test re-runs as it stands: rows 1, 2, 3 in that order, exits 0, 0, 1, ledger.py log on a copy of G listing the three
    rows with their stored reports (the stating texts, 0.8), every object KS with resume null. Today: RED (at the
    first PROBE)."""
    monkeypatch.setattr(r4c, "locked_case", stating_locked_case)
    r4c.test_C_GATE_18_r4_carry_f_three_inspections_land_three_rows_in_order(carry_site, entry)


def json_diffs(a, b, path=()):
    """(path, a value, b value) for every leaf where two JSON values differ; a key present on one side only reads as a
    difference of the whole dict."""
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            yield path, a, b
            return
        for k in a:
            yield from json_diffs(a[k], b[k], path + (k,))
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            yield from json_diffs(x, y, path + (i,))
    elif a != b or type(a) is not type(b):
        yield path, a, b


def node_at(doc, path):
    for p in path:
        doc = doc[p]
    return doc


def stating_problems(locked, stated):
    """Every way `stated` differs from `locked` beyond the 0.8 carry rule: a report_text that is not VL(<the call's
    status>) + newline + the locked text (or that states nothing), a stored report (`report_equals`, a log gate's
    `report`) whose second part is not that same text, a `report_bytes` that is not the byte length of the stored
    report beside it, and any other changed value. [] = the carry restates the reports and nothing else."""
    problems = []
    for path, old, new in json_diffs(locked, stated):
        key = path[-1] if path else None
        parent = node_at(stated, path[:-1]) if path else None
        st = parent.get("status") if isinstance(parent, dict) else None
        if key == "report_text" and st in ("pass", "fail"):
            if new != VL(st) + "\n" + (old or "") or not states(new, st) or states(old or "", st):
                problems.append((path, old, new))
        elif key in ("report_equals", "report") and st in ("pass", "fail") and isinstance(old, str):
            head, _, rest = old.partition("\n")
            head2, _, rest2 = new.partition("\n")
            if not (head.startswith("independent_of: ") and head2 == head and rest2 == VL(st) + "\n" + rest):
                problems.append((path, old, new))
        elif key == "report_bytes" and isinstance(parent, dict) and "report_equals" in parent:
            if new != len(parent["report_equals"].encode("utf-8")):
                problems.append((path, old, new))
        else:
            problems.append((path, old, new))
    return problems


def test_C_GATE_18_r5_stating_carry_restates_each_report_and_nothing_else():
    """@claim C-GATE-18 (5a) — GREEN-TODAY: descriptors only (no driver run); it sits beside the carry tests above. For
    each of the ten carried entries the stating form of its locked case differs from the locked case in the reports
    alone: every inspection call's report text (each locked text states nothing) gains VL(<its own status>) and one
    newline in front and then states that status, every stored-report literal gains the same line after its
    `independent_of:` line, and nothing else changes; every case still holds at least one call. The check says no to
    planted slips: the other status on line 1, a missing newline, a changed model, a stored report left as locked."""
    for param in carry18_entries():
        entry = param.values[0]
        locked = R4_LOCKED_CASE(entry["from"])
        stated = stating(locked)
        assert list(json_diffs(locked, stated)), (entry["name"], "the carry restated no report")
        assert stating_problems(locked, stated) == [], (entry["name"], stating_problems(locked, stated))
    sample = R4_LOCKED_CASE(r4c.carry_fixture("C-GATE-18")["carry"][0]["from"])
    good = stating(sample)
    slips = {
        "the other status on line 1": lambda c: c["inspection"].update(
            report_text=VL("pass" if c["inspection"]["status"] == "fail" else "fail") + "\n" + sample["inspection"][
                "report_text"]),
        "no newline after the verdict line": lambda c: c["inspection"].update(
            report_text=VL(c["inspection"]["status"]) + sample["inspection"]["report_text"]),
        "a changed model": lambda c: c["inspection"].update(model="sonnet"),
        "the stored report left as locked": lambda c: c["expect"].update(report_equals="independent_of: fable\nno\n"),
    }
    for name, slip in slips.items():
        bad = copy.deepcopy(good)
        slip(bad)
        assert stating_problems(sample, bad) != [], name


@pytest.mark.parametrize("case", r5_cases("C-GATE-18"), ids=base.case_ids)
def test_C_GATE_18_r5_b_a_verdict_its_report_does_not_state_lands_no_row(r5site, case):
    """@claim C-GATE-18 (5b) — three INSPECT calls on the same bytes (a PROBE before each), pass, fail, pass, where the
    second report's first line states pass under --status fail (checked here on the bytes before each run): the first
    and third land rows 1 and 2 (C-GATE-16 row check: exit 0, KS, the stored report, the probe's hash and stamp), the
    second answers report_unreadable, exit 2, no row, TRUTHSNAP equal, input_hash and input_stamp filled with the
    disk's values (token 4 comes after the hash); ledger.py log on a copy of G lists exactly the two rows. A driver that
    reads the row's status from the report (M91) lands a third row. Today: RED (at the first PROBE)."""
    site, inputs = r5site, base.DEFAULT_INPUTS
    model, indep = case["model"], case["independent_of"]
    landed = []
    for call in case["calls"]:
        h, s = r4s.probe(site, inputs)
        text = stating_text(call["states"], call["body"])
        path = r4s.report_file(site, text)
        with open(path, "rb") as f:
            raw = f.read()
        assert states(raw, call["states"]) and states(raw, call["status"]) is (call["states"] == call["status"]), call
        run = r4s.observed(site, r4s.inspect_line(model, indep, call["status"], path, h, s, inputs), watch=[path])
        exp = call["expect"]
        if exp["outcome"] == "row":
            assert exp["exit"] == (0 if call["status"] == "pass" else 1), exp
            rec = r4s.expect_inspection_row(site, run, call["status"], model, indep, text, inputs, h, s)
            assert rec["id"] == exp["row_id"], (rec["id"], exp)
            landed.append({"id": rec["id"], "status": call["status"], "report": stored_report(case, text)})
        else:
            assert exp["outcome"] == "error" and exp["exit"] == 2, exp
            r4s.expect_refusal(site, run, INSP, exp["error_prefix"], inputs, hashed=True)
            assert (run.obj["input_hash"], run.obj["input_stamp"]) == (h, s), "token 4 after the hash: the probe's values"
    assert [{"id": g["id"], "status": g["status"]} for g in landed] == case["log_gates"], (landed, case["log_gates"])
    log = base.ledger_json(base.take_copy(site), ["log"], slug=None)
    keys = ("id", "stage", "checker", "status", "model", "report")
    want = [{"id": g["id"], "stage": STAGE_I, "checker": "inspection", "status": g["status"], "model": model,
             "report": g["report"]} for g in landed]
    assert [{k: g[k] for k in keys} for g in log["gate"]] == want, log["gate"]
