"""Teeth for the trail lanes (board item task-trail-test-gaps, gaps 1 and 2). C-TRAIL-01 to C-TRAIL-31.

The six lane files prove each claim with rows and with mutants of a SAMPLE copy. Two holes stayed open:

  Gap 1  the 31 known-bad files held only names, and each lane compared the stored file with the table that wrote it, so
         no code fault could ever turn that compare red.  test_known_bad_file_has_teeth reads each STORED file back: every
         mutant it names must exist in its lane, and every (row, mutant) pair it stores must turn THAT row red when the
         mutant runs (a patched temp copy; the repo stays untouched).  A file that names nothing runnable fails.
  Gap 2  the mutants patched samples only.  test_mutant_anchor_stands_in_the_real_file asks, for every patch of every lane,
         that its anchor occurs exactly once in the real tip file (ledger.py, pipeline.workflow.js, spec_check.py,
         trail_gate.py).  test_real_tip_mutant_turns_its_rows_red then plants faults in a temp copy of the REAL file
         (ledger.py, trail_gate.py) and runs the lane's own rows against it.

A red anchor means the sample's region no longer reads like the real file: that is a finding, never an expected failure.

Run:   python -m pytest -q -p no:cacheprovider test_trail_teeth.py
"""
import json
import shutil
from pathlib import Path

import pytest

import test_trail_ledger_pill as LP
import test_trail_pins as PN
import test_trail_report as RP
import test_trail_row as RW
import test_trail_spec_edges as SE
import test_trail_workflow as WF
from test_trail_workflow import ts  # the node stub fixture of the workflow lane  # noqa: F401

HERE = Path(__file__).resolve().parent
FIXDIR = LP.FIXDIR
REAL = {"ledger": HERE / "ledger.py", "workflow": HERE / "pipeline.workflow.js", "spec": HERE / "spec_check.py",
        "trail": HERE / "trail_gate.py"}
LANE_MOD = {"ledger-pill": LP, "pins": PN, "report": RP, "row": RW, "spec-edges": SE, "workflow": WF}
TG_LANES = {"pins": PN, "report": RP, "row": RW}


# ---------------------------------------------------------------------------------------------------------------
# One adapter per lane: run(name, row, tmp, ts) -> True when the mutant turns `row` red (row None = any row it names).
# ---------------------------------------------------------------------------------------------------------------
def _registry(lane):
    if lane == "ledger-pill":
        return {m[0]: m for m in LP.MUTS + LP.MUT28B}
    if lane == "workflow":
        return {m[0]: m for m in WF.PMUTS}
    if lane == "spec-edges":
        return {**{m[0]: ("10",) + m for m in SE.MUT10}, **{m[0]: ("10b",) + m for m in SE.MUT10B},
                **{m[0]: ("11",) + m for m in SE.MUT11}}
    return {m[0]: m for m in LANE_MOD[lane].MUTS}


def _rows_of(lane, m):
    if lane in ("ledger-pill", "workflow"):
        return list(m[3])
    if lane == "spec-edges":
        return {"10": ["10a", "10c"], "10b": ["10b"], "11": [m[2]]}[m[0]]
    return [m[2]]  # claim-level lanes: the claim's judge is the row


def _red(lane, m, row, tmp, ts_):
    tmp = Path(tmp)
    if lane == "ledger-pill":
        if m in LP.MUT28B:
            return LP.run_row_on_patched_base(row, m[1], tmp) != []
        return LP.run_row(row, LP.build_lg(tmp / "m", m[1]), tmp / row, "stub") != []
    if lane == "workflow":
        return WF.call_row(row, ts_, WF.build_pw(tmp, m[1]), tmp) != []
    if lane == "spec-edges":
        kind = m[0]
        sc0 = SE.put_base("spec_check.py", tmp / "base")
        if kind == "10":
            mdir = tmp / "mut"
            mdir.mkdir()
            (mdir / "spec_check.py").write_text(SE.mutate(sc0.read_text(), m[2], m[3]))
            return SE.compare_table(mdir / "spec_check.py", sc0, tmp / "cmp") != []
        if kind == "10b":
            text = sc0.read_text()
            for a, b in m[2]:
                text = SE.mutate(text, a, b)
            mdir = tmp / "mut"
            mdir.mkdir()
            (mdir / "spec_check.py").write_text(text)
            return set(SE.base_outcomes(mdir / "spec_check.py", tmp / "o").values()) != {0, 1, 2}
        return SE.ROWS11[m[2]](SE.sample_sc(tmp, [(m[3], m[4])]), tmp) != []
    mod = LANE_MOD[lane]
    return mod.ROWS[m[2]](mod.sample_dir(tmp / "m", m[1]), tmp) != []


def _stored_files():
    return sorted(FIXDIR.glob("*.json"))


def _looks_like_mutant(name):
    return len(name) > 2 and name[0] in "MS" and name[1].isdigit()


@pytest.mark.parametrize("path", _stored_files(), ids=[p.name for p in _stored_files()])
def test_known_bad_file_has_teeth(ts, tmp_path, path):
    """@claim C-TRAIL-01 @claim C-TRAIL-05 @claim C-TRAIL-10 @claim C-TRAIL-17 @claim C-TRAIL-24 @claim C-TRAIL-28 @claim C-TRAIL-31
    Gap 1: read the STORED known-bad file (never the in-test table) and run what it names.  Each mutant it lists exists in
    its lane, and each (row, mutant) pair turns that row red on a patched temp copy.  A file whose fault names run nothing
    fails: it would hold no tooth."""
    doc = json.loads(path.read_text())
    lane = doc["lane"]
    reg = _registry(lane)
    pairs = [(row, bad) for row, c in doc["cases"].items() for bad in c["bad"] if bad in reg]
    named = list(doc["mutants"])
    if doc["claim"] == "C-TRAIL-31":  # the pinned five: the judges' own B_f test is the tooth
        RW.test_c31_judges_read_red_on_every_b_f(tmp_path / "c31")
        return
    missing = [n for n in named if n not in reg]
    assert not missing, f"{path.name}: names mutants that no lane holds: {missing}"
    stray = [b for c in doc["cases"].values() for b in c["bad"] if _looks_like_mutant(b) and b not in reg]
    assert not stray, f"{path.name}: a row names a mutant no lane holds: {stray}"
    ran = 0
    greens = []
    for n, name in enumerate(sorted(set(named) | {b for _, b in pairs})):
        m = reg[name]
        rows = [r for r, b in pairs if b == name]
        if not rows:  # the file lists the mutant at file level: any row it reddens counts
            rows = _rows_of(lane, m)
            assert any(_red(lane, m, r, tmp_path / f"{n}-{r}", ts) for r in rows), f"{path.name}: {name} reddened no row of {rows}"
            ran += 1
            continue
        for r in rows:
            if not _red(lane, m, r, tmp_path / f"{n}-{r}", ts):
                greens.append(f"{name} left row {r} green")
            ran += 1
    assert not greens, f"{path.name}: " + "; ".join(greens)
    assert ran, f"{path.name}: no fault in this file can run (only observation words): it holds no tooth"


# ---------------------------------------------------------------------------------------------------------------
# Gap 2a: the anchors stand in the real tip files.
# ---------------------------------------------------------------------------------------------------------------
# Same faults as MUTS of the ledger lane, written against the real text where the sample's words differ.
LG_REAL = {
    "M29-3-first-input-only": [("for i in ins:  # the inputs must still match the bytes the row saw", "for i in ins[:1]:")],
    "M29-7-first-json-object": [('rep = json.loads(row["report"])  # the whole report must parse', 'rep, _end = json.JSONDecoder().raw_decode(row["report"])')],
    "M29-9-no-status-token-compare": [('if row["status"] not in ("pass", "fail") or (row["status"] == "pass") != (rep["token"] == "TRAIL_OK"):', 'if row["status"] not in ("pass", "fail"):')],
}


# ---------------------------------------------------------------------------------------------------------------
# The trail_gate.py faults of the pins / report / row lanes, written against the REAL text.  The lanes' own MUTS patch the
# in-test sample copy (SAMPLE_TR_SRC), whose words differ from the real file; the same fault, in the real words, sits here.
# Same fault meaning as the lane's mutant of the same name.  A lane mutant with no entry here stays on its sample anchor
# (and reads red in the anchor test) - that marks a fault the real file has no code for.
# ---------------------------------------------------------------------------------------------------------------
_LINK_EDGES = ('    detail = []\n    for r in ledger_rows(repo):\n        if r.get("op") != "link" or r.get("slug") != slug:\n',
               '    for lr in ledger_rows(repo):\n        if lr.get("op") == "link" and lr.get("slug") == slug:\n'
               '            edges.add(((lr["from_kind"], lr["from_id"]), (lr["to_kind"], lr["to_id"])))\n'
               '    detail = []\n    for r in ledger_rows(repo):\n        if r.get("op") != "link" or r.get("slug") != slug:\n')
_CACHE = ('    slug = a["--slug"]\n    up = upstream_findings(repo, slug)\n',
          '    slug = a["--slug"]\n    open(os.path.join(repo, ".truth", "trail-cache.json"), "w").write("{}")\n    up = upstream_findings(repo, slug)\n')
_PINLINE = 'pins.append(((fk, fi), (tk, ti), PREFIX + rec))'
TG_ANCHOR = {
    "pins": {
        "M17-pin-from-handoff-digest": [(_PINLINE, 'pins.append(((fk, fi), (tk, ti), PREFIX + (next((x["sha256"] for x in json.load(open(os.path.join(repo, a["--handoff"])))["test_files"] if x["path"] == fi and "sha256" in x), rec) if fk == "test" else rec)))')],
        "M17-one-pin-for-all": [('        return "claim", a["--spec"]\n', '        return "spec", elements[next(iter(elements))]\n')],
        "M17-no-prefix": [(_PINLINE, 'pins.append(((fk, fi), (tk, ti), ("" if fk == "claim" else PREFIX) + rec))')],
        "M17-latest-row-not-latest-passed": [('passed = [r for r in gate_rows(repo, slug, stage) if r.get("status") == "pass"]', "passed = gate_rows(repo, slug, stage)")],
        "M18-no-commit-read": [('        elif fk == "test":\n            blob', '        elif False:\n            blob')],
        "M18-no-working-copy-read": [("        if disk != rec:\n", "        if False:\n")],
        "M20-dollar-match": [("elif not HEX64.fullmatch(pin[len(PREFIX):]):", 'elif not re.match(r"[0-9a-f]{64}$", pin[len(PREFIX):]):')],
        "M20-hand-word-for-prefixed": [("if not (isinstance(pin, str) and pin.startswith(PREFIX)):", "if not (isinstance(pin, str) and pin.startswith(PREFIX) and HEX64.fullmatch(pin[len(PREFIX):])):")],
        "M20-link-row-counted-as-edge": [_LINK_EDGES],
    },
    "report": {
        "M01-cache-file": [_CACHE],
        "M01-stderr-line": [("        report = analyse(repo, a, designs)[0]\n        emit(report)\n", '        report = analyse(repo, a, designs)[0]\n        sys.stderr.write("warning: slow git\\n")\n        emit(report)\n')],
        "M02-exit-always-0": [('return 0 if report["token"] == "TRAIL_OK" and not report["detail"] else 1', "return 0")],
        "M03-only-flag-taken": [('        if flag != "--design" and flag not in single:\n', '        if flag == "--only":\n            i += 2\n            continue\n        if flag != "--design" and flag not in single:\n')],
        "M03-refusal-exit-0": [('        emit(refusal(phase, f"{token}: {detail}"))\n        return 2', '        emit(refusal(phase, f"{token}: {detail}"))\n        return 0')],
        "M04-nodes-minus-one": [("return make_report(detail, len(nodes), len(edges), words, commit), pins", "return make_report(detail, len(nodes) - 1, len(edges), words, commit), pins")],
        "M04-all-broken-on-red": [('words[e] = "broken" if broken else "traced"', 'words[e] = "broken" if (broken or detail) else "traced"')],
        "M08-prefix-stage-match": [('and r.get("stage") == stage), key=row_id)', 'and str(r.get("stage")).startswith(stage)), key=row_id)')],
        "M08-latest-by-at": [('        row = rows[-1]\n        if row.get("status") != "pass":', '        row = max(rows, key=lambda r: r.get("at"))\n        if row.get("status") != "pass":')],
        "M08-slug-ignored": [('r.get("op") == "gate" and r.get("slug") == slug\n                   and r.get("stage") == stage)', 'r.get("op") == "gate"\n                   and r.get("stage") == stage)')],
        "M09-env-skip": [('    out = []\n    for stage in SEVEN:\n', '    out = []\n    if os.environ.get("TRAIL_SKIP"):\n        return []\n    for stage in SEVEN:\n')],
        "M12-edges-from-link-table": [_LINK_EDGES],
        "M16-unreadable-map-as-empty": [('    if claims is None:\n        bad("map")\n', '    if claims is None:\n        data["claims"] = {}\n')],
        "M16-commit-path-skipped": [("    if tests is not None and commit is not None:\n", "    if False:\n")],
        "M21-one-way-walk": [("        if rank > 0 and (k, i) not in has_up:\n", "        if False:\n")],
        "M22-link-table-feeds-walk": [_LINK_EDGES],
        "M23-empty-reads-ok": [('return make_report([{"token": "TRAIL_EMPTY"}], 0, 0, {}, commit), []', "return make_report([], 0, 0, {}, commit), []")],
    },
    "row": {
        "M13-link-written-twice": [("                if (slug, fk, fi, tk, ti, pin) in have:\n                    continue\n", "")],
        "M14-links-on-red": [("    if p.returncode == 0:\n        report, pins = analyse", "    if True:\n        report, pins = analyse")],
        "M14-cache-file": [_CACHE],
        "M15-hand-row-unseen": [('            detail.append({"token": "LINK_HAND_WRITTEN", "row_id": row_id(r), "pin": pin})', "            pass")],
        "M15-other-slug-counted": [('        if r.get("op") != "link" or r.get("slug") != slug:\n            continue', '        if r.get("op") != "link":\n            continue')],
    },
}


def _tg_patches(lane, name, sample):
    """The real-file patches of a lane mutant, or its sample patches when the real file has no entry."""
    return TG_ANCHOR.get(lane, {}).get(name, sample)


def _anchor_cases():
    out = []
    for m in LP.MUTS:
        for k, (a, _) in enumerate(LG_REAL.get(m[0], m[1])):
            out.append(pytest.param("ledger", a, id=f"{m[0]}#{k}"))
    for m in WF.PMUTS:
        for k, (a, _) in enumerate(m[1]):
            out.append(pytest.param("workflow", a, id=f"{m[0]}#{k}"))
    for m in SE.MUT10:
        out.append(pytest.param("spec", m[1], id=m[0]))
    for m in SE.MUT11:
        out.append(pytest.param("spec", m[2], id=m[0]))
    for mod in (PN, RP, RW):
        for m in mod.MUTS:
            for k, (a, _) in enumerate(_tg_patches(mod.LANE, m[0], m[1])):
                out.append(pytest.param("trail", a, id=f"{mod.LANE}-{m[0]}#{k}"))
    return out


@pytest.mark.parametrize("target,anchor", _anchor_cases())
def test_mutant_anchor_stands_in_the_real_file(target, anchor):
    """@claim C-TRAIL-28 @claim C-TRAIL-24 @claim C-TRAIL-10 @claim C-TRAIL-05 @claim C-TRAIL-17
    Gap 2a: the text a mutant patches occurs exactly once in the REAL tip file, so a sample that has drifted from the real
    code shows up here as red instead of passing on a stale copy."""
    text = REAL[target].read_text()
    assert text.count(anchor) == 1, f"{REAL[target].name}: anchor occurs {text.count(anchor)} times: {anchor[:90]!r}"


def test_workflow_sample_equals_the_real_file(tmp_path):
    """@claim C-TRAIL-24 @claim C-TRAIL-26  Gap 2a: the workflow sample build equals the real pipeline.workflow.js byte for byte."""
    assert WF.build_pw(tmp_path) == REAL["workflow"].read_text()


# ---------------------------------------------------------------------------------------------------------------
# Gap 2b: faults planted in a temp copy of the REAL file.
# ---------------------------------------------------------------------------------------------------------------
def _real_ledger(tmp, patches):
    text = REAL["ledger"].read_text()
    for a, b in patches:
        assert text.count(a) == 1, a
        text = text.replace(a, b)
    d = Path(tmp)
    d.mkdir(parents=True, exist_ok=True)
    (d / "ledger.py").write_text(text)
    return d / "ledger.py"


def _lg_real_cases():
    out = []
    for m in LP.MUTS:
        if m[0] in LG_REAL:
            out.append(pytest.param(m, LG_REAL[m[0]], id=m[0]))
        elif all(REAL["ledger"].read_text().count(a) == 1 for a, _ in m[1]):
            out.append(pytest.param(m, m[1], id=m[0]))
    return out


def test_ledger_rows_read_green_on_the_real_tip(tmp_path):
    """@claim C-TRAIL-28 @claim C-TRAIL-29  Gap 2b control: the real ledger.py passes the rows of 28 and 29 (stub driver)."""
    lg = _real_ledger(tmp_path / "r", [])
    reds = {r: p for r in LP.ROWS if (p := LP.run_row(r, lg, tmp_path / r, "stub")) != []}
    assert not reds, reds


@pytest.mark.parametrize("mut,patches", _lg_real_cases())
def test_real_ledger_mutant_turns_its_rows_red(tmp_path, mut, patches):
    """@claim C-TRAIL-28 @claim C-TRAIL-29 @claim C-TRAIL-30  Gap 2b: the lane's fault, planted in a temp copy of the REAL
    ledger.py, turns a row it names red (28b reads the base, so its mutant stays in test_row_28b_reads_red_...)."""
    name, _, claim, rows_ = mut
    lg = _real_ledger(tmp_path / "m", patches)
    rows_ = [r for r in rows_ if r != "28b"]
    if not rows_:
        pytest.skip("28b reads the base build only")
    reds = [r for r in rows_ if LP.run_row(r, lg, tmp_path / r, "stub") != []]
    assert reds, f"{name}: no row of {rows_} turned red on the real ledger.py"


def _real_trail_dir(tmp, patches):
    text = REAL["trail"].read_text()
    for a, b in patches:
        assert text.count(a) == 1, a
        text = text.replace(a, b)
    d = Path(tmp)
    d.mkdir(parents=True, exist_ok=True)
    for name in ("gate_phase.py", "ledger.py", "spec_check.py"):
        shutil.copy(HERE / name, d / name)
    (d / "trail_gate.py").write_text(text)
    return d / "trail_gate.py"


# (lane, name, claim, patches): faults against the REAL trail_gate.py, one per claim of the three trail-script lanes.
TG_REAL = [
    ("row", "R05-model-dropped", "C-TRAIL-05", [('    if "--model" in a:\n        cmd += ["--model", a["--model"]]\n', "")]),
    ("row", "R06-force-dropped", "C-TRAIL-06", [('    cmd += ["--force"]\n', "")]),
    ("row", "R13-link-written-twice", "C-TRAIL-13", [("                if (slug, fk, fi, tk, ti, pin) in have:\n                    continue\n", "")]),
    ("row", "R13-links-written-constant", "C-TRAIL-13", [('    out["links_written"] = written', '    out["links_written"] = 8')]),
    ("report", "R02-exit-always-0", "C-TRAIL-02", [('return 0 if report["token"] == "TRAIL_OK" and not report["detail"] else 1', "return 0")]),
    ("report", "R08-codebase-not-read", "C-TRAIL-08", [('SEVEN = ["spec", "spec-inspection", "claim", "test", "review", "handoff", "codebase"]', 'SEVEN = ["spec", "spec-inspection", "claim", "test", "review", "handoff"]')]),
    ("report", "R09-child-env-leaks-git-vars", "C-TRAIL-09", [('return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}', "return dict(os.environ)")]),
    ("pins", "R18-no-working-copy-read", "C-TRAIL-18", [("        if disk != rec:\n", "        if False:\n")]),
    ("pins", "R18-no-commit-read", "C-TRAIL-18", [('        elif fk == "test":\n            blob', '        elif False:\n            blob')]),
]


# every named mutant of the three lanes, in the real words (a mutant with no real entry has no row here: its anchor test reads red)
TG_REAL += [(mod.LANE, m[0], m[2], TG_ANCHOR[mod.LANE][m[0]]) for mod in (PN, RP, RW) for m in mod.MUTS
            if m[0] in TG_ANCHOR.get(mod.LANE, {})]


TG_CONTROLS = sorted({(t[0], t[2]) for t in TG_REAL})  # each distinct (lane, claim) judge, run once on the unpatched tip


def _tg_control(tmp, lane, claim, patches=()):
    """The claim's judge on the real trail_gate.py (patches=() is the real tip; a test may pass one patch to plant a fault)."""
    return TG_LANES[lane].ROWS[claim](_real_trail_dir(tmp / "ok", list(patches)), tmp / "okt")


@pytest.mark.parametrize("lane,claim", TG_CONTROLS, ids=[f"{lane}-{claim}" for lane, claim in TG_CONTROLS])
def test_real_trail_gate_reads_green_on_each_claim_judge(tmp_path, lane, claim):
    """@claim C-TRAIL-02 @claim C-TRAIL-05 @claim C-TRAIL-08 @claim C-TRAIL-09 @claim C-TRAIL-13 @claim C-TRAIL-18
    Gap 2b control, once per judge (the mutant-testing baseline run): the unpatched real trail_gate.py reads green on the
    judge each mutant below runs, so a red mutant run means the fault, never a broken tip."""
    assert _tg_control(tmp_path, lane, claim) == [], f"{claim}: the real tip reads red"


@pytest.mark.parametrize("lane,name,claim,patches", TG_REAL, ids=[f"{t[0]}-{t[1]}" for t in TG_REAL])
def test_real_trail_gate_mutant_turns_its_claim_red(tmp_path, lane, name, claim, patches):
    """@claim C-TRAIL-02 @claim C-TRAIL-05 @claim C-TRAIL-08 @claim C-TRAIL-09 @claim C-TRAIL-13 @claim C-TRAIL-18
    Gap 2b: a fault planted in a temp copy of the REAL trail_gate.py turns the lane's judge for the claim red (the green
    control for each judge runs once in test_real_trail_gate_reads_green_on_each_claim_judge)."""
    mod = TG_LANES[lane]
    assert mod.ROWS[claim](_real_trail_dir(tmp_path / "m", patches), tmp_path / "mt") != [], f"{name}: the claim stayed green"


def test_report_sample_mutants_kept_or_twinned_on_the_real_file():
    """@claim C-TRAIL-02 @claim C-TRAIL-08
    Retired sample runs lose nothing: every report-lane mutant either still runs on the sample (SAMPLE_ONLY) or names a real-tip
    test above (REAL_TWIN) that exists, for the same claim, and the real file holds its anchor exactly once."""
    ids = {f"{t[0]}-{t[1]}": t for t in TG_REAL}
    names = [m[0] for m in RP.MUTS]
    assert sorted(set(names) - set(RP.REAL_TWIN)) == sorted(m[0] for m in RP.SAMPLE_ONLY)
    assert not set(RP.REAL_TWIN) - set(names), "REAL_TWIN names a mutant the lane does not hold"
    claim_of = {m[0]: m[2] for m in RP.MUTS}
    for mut, tid in RP.REAL_TWIN.items():
        assert tid in ids, f"{mut}: twin {tid} is no real-tip test"
        assert ids[tid][2] == claim_of[mut], f"{mut}: twin proves claim {ids[tid][2]}, mutant claims {claim_of[mut]}"
        text = REAL["trail"].read_text()
        assert all(text.count(a) == 1 for a, _ in ids[tid][3]), f"{mut}: twin anchor missing in the real file"
