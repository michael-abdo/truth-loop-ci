"""Stage skill, text lane (kind L): claims C-SSK-01, 02, 03, 06, 07 (07a), 21 (21t), 23 (23t), 36.

Every real-target test names its claim in an @claim tag. The real target is skills/stage/SKILL.md, absent at BASE, so each
real test reads red through its own assert ("red today by design"). For C-SSK-36 the real targets are the two adapter docs,
which still hold the old text. The sample text (a model of the design) shows each judge green, each named mutant of it
shows the judge red (the teeth), the fixtures hold the known-bad cases, and a null target reads red. No model call.
"""
import json
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import stage_kit as K  # noqa: E402
import stage_replay as SR  # noqa: E402

LANE_FIXTURES = K.FIXTURES

TEXT_JUDGES = {"01b": K.j01b, "02": K.j02, "03": K.j03, "06": K.j06, "07a": K.j07a, "21t": K.j21t, "23t": K.j23t}
MUTANT_JUDGE = {
    "name_staging": "01b", "no_steps": "01b", "typo_flag": "02", "ledger_script": "02", "no_dash_I": "02", "unknown_flag": "02",
    "config_default": "03", "repo_row": "03", "sixth_row": "03", "phase_demo": "03", "phase_default_owner": "03",
    "slug_optional": "03", "driver_fn": "06", "scroll_step": "06", "mike_prose": "06", "no_probe": "07a", "no_force": "07a",
    "no_delete_read": "07a", "no_close": "07a", "press_enter": "21t", "no_submit_click": "21t", "format_aria": "23t",
    "no_format": "23t",
}


def fixture(claim):
    names = [n for n in sorted(os.listdir(LANE_FIXTURES)) if n.startswith(claim + ".")]
    assert names, "no known-bad fixture for " + claim
    with open(os.path.join(LANE_FIXTURES, names[0]), encoding="utf-8") as f:
        return json.load(f)


# ------------------------------------------------------------------ real targets (red today)
def test_real_diff_is_one_added_skill():
    """@claim C-SSK-01 (01a) the diff from BASE to the BUILD the handoff names, minus the lane's own files and the allowed M
    lines, is the one added SKILL.md line (red while no handoff names a build)."""
    assert K.j01a(K.diff_list()) == []


def test_real_lane_matches_the_lock():
    """@claim C-SSK-01 (01a) each lane file (five helpers, three test files) holds at BUILD the bytes the handoff locked."""
    assert K.j01l(K.lane_at(K.need_build()[0]), K.handoff_locks()) == []


def test_real_front_matter_and_steps():
    """@claim C-SSK-01 (01b) front matter `name: stage`, a one-line description, and at least ten numbered steps."""
    assert K.j01b(K.skill_text()) == []


def test_real_pins_hold():
    """@claim C-SSK-01 (01c) the four pinned scripts hash to their header values, T-COUNT four pins."""
    pins = K.header_pins()
    actual = {n: K.sha_file(os.path.normpath(os.path.join(K.PLUGIN, "docs", "specs", rel))) for n, (rel, _h) in pins.items()}
    assert K.j01c(pins, actual) == []
    assert K.skill_text()  # the skill must exist for the claim to hold


def test_real_commands_parse():
    """@claim C-SSK-02 every command in SKILL.md parses under the real parsers with no flag they lack."""
    assert K.j02(K.skill_text()) == []


def test_real_args_table():
    """@claim C-SSK-03 the args table holds the five rows with the pinned defaults and no repo row."""
    assert K.j03(K.skill_text()) == []


def test_real_no_own_verdict_words():
    """@claim C-SSK-06 no driver function name, no scroll step, no mike-test prose."""
    assert K.j06(K.skill_text()) == []


def test_real_step_order():
    """@claim C-SSK-07 (07a) the steps run in the pinned order with the pinned commands, each once."""
    assert K.j07a(K.skill_text()) == []


def test_real_type_demo_text():
    """@claim C-SSK-21 (21t) typing is allowed only through a `type` call, a form is submitted by a click, no key press."""
    assert K.j21t(K.skill_text()) == []


def test_real_read_format_text():
    """@claim C-SSK-23 (23t) a read is a `snapshot` of `format=ai`, with an `evaluate` fallback."""
    assert K.j23t(K.skill_text()) == []


def test_real_adapter_docs_carry_the_fixes():
    """@claim C-SSK-36 the two adapter docs carry fixes D-1 to D-5 and keep no top-level staging/run.json."""
    oc = K.doc_text(K.OPENCLAW)
    rd = K.doc_text(K.README)
    assert K.j36(oc, rd) == []


# ------------------------------------------------------------------ samples are green, mutants are red
@pytest.mark.parametrize("name", sorted(TEXT_JUDGES))
def test_model_text_reads_green(name):
    """@claim C-SSK-01 @claim C-SSK-02 @claim C-SSK-03 @claim C-SSK-06 @claim C-SSK-07 @claim C-SSK-21 @claim C-SSK-23 the sample is green."""
    assert TEXT_JUDGES[name](K.MODEL) == []


@pytest.mark.parametrize("mutant", sorted(MUTANT_JUDGE))
def test_named_mutant_reads_red(mutant):
    """@claim C-SSK-01 @claim C-SSK-02 @claim C-SSK-03 @claim C-SSK-06 @claim C-SSK-07 @claim C-SSK-21 @claim C-SSK-23 each planted fault reads red in its judge."""
    text = K.mutants_text()[mutant]
    faults = TEXT_JUDGES[MUTANT_JUDGE[mutant]](text)
    # Red for the RIGHT reason: a fault that names the judge's claim, not any fault at all (review 12-07).
    assert [f for f in faults if f.startswith(MUTANT_JUDGE[mutant][:2])], (mutant, faults[:2])


def test_every_text_mutant_has_a_judge():
    """@claim C-SSK-01 T-COUNT: the registry here and the kit hold the same 23 mutants."""
    assert sorted(K.mutants_text()) == sorted(MUTANT_JUDGE) and len(MUTANT_JUDGE) == 23


@pytest.mark.parametrize("name", sorted(TEXT_JUDGES))
def test_null_target_reads_red(name):
    """@claim C-SSK-01 @claim C-SSK-02 @claim C-SSK-03 @claim C-SSK-06 @claim C-SSK-07 @claim C-SSK-21 @claim C-SSK-23 a blank or absent text reads red."""
    assert TEXT_JUDGES[name]("")
    assert TEXT_JUDGES[name](None)


def test_01a_diff_cases():
    """@claim C-SSK-01 (01a) T-COUNT: the clean diffs green (the one add alone, or with any of the three allowed M lines);
    a second stage file, a script edit, a deletion, a deleted workflow and an empty list red."""
    base = "A\tplugins/truth-loop/skills/stage/SKILL.md"
    doc = ["M\tplugins/truth-loop/skills/pipeline/adapters/openclaw.md", "M\tplugins/truth-loop/skills/pipeline/adapters/README.md"]
    wf = "M\tplugins/truth-loop/skills/pipeline/scripts/pipeline.workflow.js"
    assert K.j01a(base) == []
    assert K.j01a("\n".join([base] + doc)) == []
    assert K.j01a("\n".join([base] + doc + [wf])) == []
    assert K.j01a(base + "\nA\tplugins/truth-loop/skills/stage/stage.py")
    assert K.j01a(base + "\nM\tplugins/truth-loop/skills/pipeline/scripts/qa_check.py")
    assert K.j01a(base + "\nM\tplugins/truth-loop/skills/pipeline/scripts/claims_check.py")
    assert K.j01a(base + "\nD\tplugins/truth-loop/skills/pipeline/scripts/qa_owner.py")
    assert K.j01a(base + "\nD\tplugins/truth-loop/skills/pipeline/scripts/pipeline.workflow.js")
    assert K.j01a("")
    assert K.j01a("M\tplugins/truth-loop/skills/pipeline/adapters/openclaw.md")
    for name, diff in sorted(K.DIFF_MUTANTS.items()):
        assert [f for f in K.j01a(diff) if f.startswith("01a")], name


def test_01a_lane_files_drop_by_exact_path():
    """@claim C-SSK-01 (01a) the eight lane files drop by exact path; a look-alike elsewhere does not; a recording
    path in BASE..BUILD reads red with its own 01a fault (recordings land after BUILD; G3)."""
    base = "A\tplugins/truth-loop/skills/stage/SKILL.md"
    assert K.j01a(base + "\nA\tplugins/truth-loop/skills/pipeline/scripts/test_stage_files.py") == []
    assert K.j01a(base + "\nA\tplugins/truth-loop/skills/other/test_stage_files.py")
    for rec in ("good.json", "deep/x.json", "README.md"):
        f = K.j01a(base + "\nA\tplugins/truth-loop/skills/pipeline/recordings/stage/" + rec)
        assert [x for x in f if x.startswith("01a: a recording in BASE..BUILD")], (rec, f)
    assert not K.is_lane_path(K.RECORDINGS_DIR + "/good.json")


def test_01a_doc_edits_any_subset():
    """@claim C-SSK-01 (01a) each of the three M lines is optional: any subset, none to all three, reads green; any
    other M line reads red."""
    import itertools
    for k in range(4):
        for sub in itertools.combinations(K.DOC_EDITS, k):
            assert K.j01a("\n".join((K.ONE_ADD,) + sub)) == [], sub
    assert K.j01a(K.ONE_ADD + "\nM\tplugins/truth-loop/skills/pipeline/adapters/other.md")


def test_01c_wrong_pin_cases():
    """@claim C-SSK-01 (01c) T-COUNT four pins: a digest that differs, a header with a missing pin, and a fifth pin read red."""
    pins = {n: ("p", "a" * 64) for n in K.PIN_SCRIPTS}
    good = {n: "a" * 64 for n in pins}
    assert len(pins) == 4 and K.j01c(pins, good) == []
    assert K.j01c(pins, dict(good, **{"qa_owner.py": "b" * 64}))
    assert K.j01c({k: v for k, v in list(pins.items())[:3]}, good)
    assert K.j01c(dict(pins, **{"pipeline.workflow.js": ("p", "a" * 64)}), dict(good, **{"pipeline.workflow.js": "a" * 64}))


def test_header_names_the_four_pins():
    """@claim C-SSK-01 (01c) the claims header pins exactly the four scripts 01c counts."""
    assert sorted(K.header_pins()) == sorted(K.PIN_SCRIPTS)


def test_01l_lane_lock_cases():
    """@claim C-SSK-01 (01a) T-COUNT eight lane files: all locked and equal green; an edited helper, a lane file with no
    lock, a lane file absent at BUILD, and an empty lock read red, each with a 01a fault."""
    h = {p: "%064x" % i for i, p in enumerate(K.LANE_FILES)}
    assert len(K.LANE_FILES) == 8 and K.j01l(h, dict(h)) == []
    model = "plugins/truth-loop/skills/pipeline/scripts/stage_model.py"
    for at, locked in ((dict(h, **{model: "f" * 64}), dict(h)),
                       (dict(h), {p: v for p, v in h.items() if p != model}),
                       (dict(h, **{model: None}), dict(h)),
                       (dict(h), {})):
        f = K.j01l(at, locked)
        assert f and all(x.startswith("01a") for x in f), f


# ------------------------------------------------------------------ C-SSK-36 samples
def test_36_model_docs_green():
    """@claim C-SSK-36 the model adapter docs hold D-1 to D-5, so the judge reads green."""
    assert K.j36(K.MODEL_OC, K.MODEL_RD) == []


@pytest.mark.parametrize("name", K.MUTANT_36_NAMES)
def test_36_mutant_reads_red(name):
    """@claim C-SSK-36 each planted doc fault (the BASE docs, a top-level run.json, a missing hard limit, no alias rule, no copy) reads red."""
    oc, rd = K.mutant_36(name)
    faults = K.j36(oc, rd)
    assert [f for f in faults if f.startswith("36") or f.startswith("D-")], (name, faults[:2])


def test_36_names_are_static():
    """@claim C-SSK-36 T-COUNT five: the static names (collection runs no git) equal the kit's planted faults."""
    assert len(K.MUTANT_36_NAMES) == 5 and sorted(K.mutants_36()) == sorted(K.MUTANT_36_NAMES)


def test_36_null_reads_red():
    """@claim C-SSK-36 blank docs read red."""
    assert K.j36("", "")


def test_36_base_docs_hold_the_old_text():
    """@claim C-SSK-36 T-PRE: the BASE docs (the commit before the build) fail the judge, so the claim bites."""
    oc = K.git_base_text("skills/pipeline/adapters/openclaw.md")
    rd = K.git_base_text("skills/pipeline/adapters/README.md")
    assert len(K.j36(oc, rd)) >= 5


# ------------------------------------------------------------------ fixtures
@pytest.mark.parametrize("claim,kind", [("C-SSK-01", "skill-text"), ("C-SSK-02", "skill-text"), ("C-SSK-03", "skill-text"),
                                       ("C-SSK-06", "skill-text"), ("C-SSK-07", "replay"), ("C-SSK-21", "skill-text"), ("C-SSK-23", "skill-text"),
                                       ("C-SSK-36", "skill-text")])
def test_fixture_names_its_claim_and_mutants(claim, kind):
    """@claim C-SSK-01 @claim C-SSK-02 @claim C-SSK-03 @claim C-SSK-06 @claim C-SSK-21 @claim C-SSK-23 @claim C-SSK-36 each text fixture names its claim, its doc and mutants that the kit holds."""
    fx = fixture(claim)
    assert fx["claim"] == claim and fx["lane"] in ("L", "L,R")
    n = int(claim[-2:])
    text = K.mutants_text()
    assert fx["mutants"], claim
    # Strict (review 12-07): every name the fixture lists runs through its claim's judge and reads red for this claim;
    # an unknown name fails here instead of dropping out unseen.
    for m in fx["mutants"]:
        if m in MUTANT_JUDGE and int(MUTANT_JUDGE[m][:2]) == n:
            faults = TEXT_JUDGES[MUTANT_JUDGE[m]](text[m])
        elif n == 36 and m in K.MUTANT_36_NAMES:
            faults = K.j36(*K.mutant_36(m))
        elif n == 1 and m in K.DIFF_MUTANTS:
            faults = K.j01a(K.DIFF_MUTANTS[m])
        elif n in SR.R and m in SR.R[n]["mutants"]:
            faults = SR.R[n]["judge"](SR.planted(n, m))
        else:
            raise AssertionError("fixture %s names %r, which no judge of the claim holds" % (claim, m))
        assert [f for f in faults if f.startswith("%02d" % n) or (n == 36 and f.startswith("D-"))], (claim, m, faults[:2])


# ------------------------------------------------------------------ the BUILD range, in a scratch repo (review 12-07)
def _scratch(tmp_path):
    root = str(tmp_path / "repo")
    os.makedirs(root)

    def g(*a):
        r = subprocess.run(["git", "-C", root, "-c", "user.name=t", "-c", "user.email=t@t"] + list(a), capture_output=True, check=True)
        return r.stdout.decode("utf-8").strip()

    g("init", "-q")
    return root, g


def _commit(root, g, files, msg):
    for rel, body in files.items():
        full = os.path.join(root, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(body)
    g("add", "-A")
    g("commit", "-q", "-m", msg)
    return g("rev-parse", "HEAD")


def _handoff(path, d):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f)
    return path


def test_range_measures_the_build_only(tmp_path, monkeypatch):
    """@claim C-SSK-01 (01a) the diff reads BASE against the BUILD the handoff names, in sha mode and in tree mode (a
    scrubbed copy); a later commit never counts, so a recording added after BUILD stays out; a BUILD
    that holds a recording reads red; a BASE sha that is gone falls back to BASE_TREE; a planted second file and an
    edited lane helper read red; no handoff reads red."""
    monkeypatch.delenv("STAGE_REQUIRE_SHA", raising=False)
    root, g = _scratch(tmp_path)
    P = "plugins/truth-loop/skills/"
    base = _commit(root, g, {P + "pipeline/scripts/qa_check.py": "x\n", P + "pipeline/adapters/openclaw.md": "old\n"}, "base")
    base_tree = g("rev-parse", base + ":plugins/truth-loop")
    files = {p: "lane\n" for p in K.LANE_FILES}
    files.update({P + "stage/SKILL.md": "s\n", P + "pipeline/adapters/openclaw.md": "new\n"})
    build = _commit(root, g, files, "build")
    build_tree = g("rev-parse", build + ":plugins/truth-loop")
    recorded = _commit(root, g, {P + "pipeline/recordings/stage/good.json": "{}\n"}, "a recording after BUILD")
    later = _commit(root, g, {P + "stage/extra.py": "y\n"}, "later")
    edited = _commit(root, g, {"plugins/truth-loop/skills/pipeline/scripts/stage_model.py": "weaker judge\n"}, "edit a judge")
    monkeypatch.setattr(K, "ROOT", root)
    monkeypatch.setattr(K, "BASE", base[:7])
    monkeypatch.setattr(K, "BASE_TREE", base_tree)
    monkeypatch.setattr(K, "HANDOFF", str(tmp_path / "absent.json"))
    with pytest.raises(AssertionError):
        K.diff_list()
    with pytest.raises(AssertionError):
        K.handoff_locks()
    locks = [{"path": p, "sha256": K.hashlib.sha256(b"lane\n").hexdigest()} for p in K.LANE_FILES]
    ho = _handoff(str(tmp_path / "sha.json"), {"build": build, "build_tree": build_tree, "test_files": locks})
    assert K.need_build(ho) == (build, "sha")
    assert K.j01a(K.diff_list(ho)) == []
    assert K.j01l(K.lane_at(build), K.handoff_locks(ho)) == []
    assert K.git_base_text("skills/pipeline/adapters/openclaw.md") == "old\n"
    tree = _handoff(str(tmp_path / "tree.json"), {"build": "0" * 40, "build_tree": build_tree})
    assert K.need_build(tree) == (build, "tree")
    assert K.j01a(K.diff_list(tree)) == []
    monkeypatch.setattr(K, "BASE", "0000000")
    assert K.base_ref() == base_tree and K.j01a(K.diff_list(ho)) == []
    assert K.git_base_text("skills/pipeline/adapters/openclaw.md") == "old\n"
    late = _handoff(str(tmp_path / "late.json"), {"build": later})
    assert [f for f in K.j01a(K.diff_list(late)) if f.startswith("01a")]
    rec_f = K.j01a(K.diff_list(_handoff(str(tmp_path / "rec.json"), {"build": recorded})))
    assert rec_f == ["01a: a recording in BASE..BUILD: plugins/truth-loop/skills/pipeline/recordings/stage/good.json "
                     "(recordings land after BUILD; G3)"], rec_f
    with pytest.raises(AssertionError):
        K.need_build(_handoff(str(tmp_path / "wrong-tree.json"), {"build": build, "build_tree": base_tree}))
    with pytest.raises(AssertionError):
        K.need_build(_handoff(str(tmp_path / "no-tip.json"), {"build_tree": build_tree}))
    bad = K.j01l(K.lane_at(edited), K.handoff_locks(ho))
    assert bad == ["01a: lane file plugins/truth-loop/skills/pipeline/scripts/stage_model.py at BUILD differs from its handoff lock"]
