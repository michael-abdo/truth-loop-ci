"""Lane: skill text. Claims C-SPECIFY-01, 02, 04, 11, 12 (docs/specs/specify-claims.md).

Every real-target test names its claim in an @claim tag. The real target is skills/specify/SKILL.md, absent at BASE, so each
real test reads red through its own assert. The sample text (a model of the design) shows each judge green, and each named
mutant of it shows the judge red (the teeth), with no model call. Resources started: git (diff, rev-parse) and the real
agnostic_check.py on a temp folder.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys

import pytest

sys.dont_write_bytecode = True

import specify_kit as K  # noqa: E402

LANE = "skill-text"
CLAIMS = ["C-SPECIFY-01", "C-SPECIFY-02", "C-SPECIFY-04", "C-SPECIFY-11", "C-SPECIFY-12"]
GOOD_DIFF = ["A\tplugins/truth-loop/skills/specify/SKILL.md"]
EXPECT_ARGS = [("repo", "required"), ("slug", "required"), ("design", "required"), ("author_model", "optional"),
               ("inspector_model", "optional"), ("rewrite", "optional"), ("force_inspection", "optional"),
               ("max_age_hours", "optional"), ("build_page", "optional")]
EXPECT_DEFAULT = {"repo": "none", "slug": "none", "design": "none", "author_model": "sonnet", "inspector_model": "opus", "rewrite": "false",
                  "force_inspection": "false", "max_age_hours": "none", "build_page": "none"}


# ---------------------------------------------------------------- the real inputs (the test's own git and hashlib)

def real_diff():
    """The build's name-status over BASE, limited to the plugin's skills, as repo-rooted lines. The BUILD comes from
    the handoff (K.need_build), never from HEAD: a feature merged after the build adds no line."""
    build, _mode = K.need_build()
    return K.build_diff(K.base_tree_ref(), build)


def pins():
    out = {}
    for ln in K.CLAIMS.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^> source: (\S+) sha256:([0-9a-f]{64})$", ln)
        if m and m.group(1).endswith((".py", ".js")):
            out[m.group(1)] = m.group(2)
    return out


def real_hashes():
    return {rel: K.sha((K.CLAIMS.parent / rel).resolve().read_bytes()) for rel in pins()}


# ---------------------------------------------------------------- judges: inputs in, fault list out

def j01(diff, hashes, skill_text):
    f = []
    keep = [ln for ln in diff if not K.is_lane_path(ln.split("\t", 1)[-1])]  # the lane's own files by exact path, and recordings: direct child .json of one folder
    if keep != GOOD_DIFF:
        f.append("01a: name-status list %r != %r" % (keep, GOOD_DIFF))
    want = pins()
    if len(want) != 7:
        f.append("01b: the claims doc pins %d scripts, not seven" % len(want))
    for rel, h in want.items():
        if hashes.get(rel) != h:
            f.append("01b: %s digest differs from its pin" % rel)
    if skill_text is None or not any(x.strip() for x in skill_text.splitlines()):
        f.append("01c: skills/specify/SKILL.md reads as absent or blank")
    return f


def j02(text):
    f = []
    toks = set(re.findall(r"[A-Za-z0-9_.-]+\.(?:py|js)\b", text))
    for t in sorted(toks - set(K.ALLOWED)):
        f.append("02a: names a script outside the five: " + t)
    for t in sorted(set(K.ALLOWED) - toks):
        f.append("02a: never names allowed script " + t)
    return f


def args_table(text):
    out = {}
    for ln in text.splitlines():
        cells = [c.strip().strip("`") for c in ln.strip().strip("|").split("|")]
        if ln.strip().startswith("|") and len(cells) >= 3 and cells[0] in {n for n, _ in EXPECT_ARGS} | {"truth", "infra", "codebase", "qa"}:
            out[cells[0]] = (cells, ln)
    return out


def j04(text):
    f = []
    t = args_table(text)
    names = [n for n in t if n in dict(EXPECT_ARGS)]
    if len(EXPECT_ARGS) != 9 or len(names) != 9:
        f.append("04a: args table holds %d of the nine rows" % len(names))
    for n, need in EXPECT_ARGS:
        if n not in t:
            continue
        cells, line = t[n]
        if cells[1].lower() != need:
            f.append("04a: %s reads %r, wants %r" % (n, cells[1], need))
        if n in EXPECT_DEFAULT and cells[2] != EXPECT_DEFAULT[n]:
            f.append("04a: %s default %r != %r" % (n, cells[2], EXPECT_DEFAULT[n]))
        if n in ("force_inspection", "max_age_hours", "build_page") and "pass" not in line.lower():
            f.append("04a: %s row does not say it is passed through" % n)
    for n in ("truth", "infra", "codebase", "qa"):
        if n in t:
            f.append("04b: args table lists %s" % n)
    for s in K.sentences(text):
        if re.search(r"`(?:truth|infra|codebase|qa)`\s+(?:arg|argument)", s) and not re.search(r"\b(no|never|not|none|without)\b", s, re.I):
            f.append("04b: a sentence offers an arg the skill must not have: " + s[:60])
    for p in ("docs/specs/<slug>-spec.md", "docs/inspections/<slug>-spec-inspection.md"):
        if p not in text:
            f.append("04c: path form missing: " + p)
    return f


def j11(text, tmp):
    f = []
    for s in ("Pass/fail:", "Non-goals", "Open questions", "default:"):
        if s not in text:
            f.append("11a: brief lacks " + s)
    for s in ("## Requirements", "Elements:", "R-<AREA>-NN"):
        if s not in text:
            f.append("11b: brief lacks " + s)
    if not K.has_sentence(text, "Pass/fail:", "element", "own"):
        f.append("11b: no sentence ties Pass/fail: to the element's own line")
    code, hits = K.agnostic_hits(text, tmp)
    if code != 0 or hits:
        f.append("11c: agnostic checker exit %d, hits %d" % (code, hits))
    return f


def j12(text):
    f = []
    if not K.has_sentence(text, "parked", "open question", "default"):
        f.append("12a: rule 1 (parked concern becomes an open question with a default) missing")
    if not K.has_sentence(text, "Why:", "Asked by:", "never", "register"):
        f.append("12a: rule 2 (never register text in Why:/Asked by:) missing")
    if not K.has_sentence(text, "Formula:", "pull record", "never"):
        f.append("12a: rule 3 (the author never writes a pull record) missing")
    return f


JUDGE = {
    "C-SPECIFY-01": lambda g, tmp: j01(*g),
    "C-SPECIFY-02": lambda g, tmp: j02(g),
    "C-SPECIFY-04": lambda g, tmp: j04(g),
    "C-SPECIFY-11": lambda g, tmp: j11(g, tmp),
    "C-SPECIFY-12": lambda g, tmp: j12(g),
}
SK = K.SAMPLE_SKILL


def sample_input(claim):
    return (GOOD_DIFF, real_hashes(), SK) if claim == "C-SPECIFY-01" else SK


def real_input(claim):
    if claim == "C-SPECIFY-01":
        if not K.SKILL.is_file():
            K.need_skill()  # absent SKILL.md reads red first, for its own reason
        return (real_diff(), real_hashes(), K.SKILL.read_text(encoding="utf-8") if K.SKILL.is_file() else None)
    return K.need_skill()


def _first_hash(h):
    k = sorted(h)[0]
    return dict(h, **{k: K.sha(b"x")})


# claim -> mutant name -> function(good input) -> bad input
MUTS = {
    "C-SPECIFY-01": {
        "adds_specify_py": lambda g: (GOOD_DIFF + ["A\tplugins/truth-loop/skills/specify/specify.py"], g[1], g[2]),
        "edits_spec_check": lambda g: (GOOD_DIFF + ["M\tplugins/truth-loop/skills/pipeline/scripts/spec_check.py"], g[1], g[2]),
        "pin_trailing_byte": lambda g: (g[0], _first_hash(g[1]), g[2]),
        "skill_absent": lambda g: (g[0], g[1], None),
        "hides_in_test_glob": lambda g: (GOOD_DIFF + ["A\tplugins/truth-loop/skills/specify/scripts/test_hidden.py"], g[1], g[2]),
    },
    "C-SPECIFY-02": {
        "names_truth_loop_workflow": lambda t: t + "\nRun truth-loop.workflow.js next.\n",
        "names_specify_py": lambda t: t + "\nCall specify.py.\n",
        "names_only_four": lambda t: t.replace("dashboard_match.py", "the matcher"),
        "names_ledger_py": lambda t: t + "\nUse ledger.py.\n",
    },
    "C-SPECIFY-04": {
        "rewrite_default_true": lambda t: t.replace("| rewrite | optional | false |", "| rewrite | optional | true |"),
        "truth_row": lambda t: t.replace("| build_page |", "| truth | optional | none | x |\n| build_page |"),
        "spec_path_changed": lambda t: t.replace("docs/specs/<slug>-spec.md", "specs/<slug>.md"),
        "design_optional": lambda t: t.replace("| design | required |", "| design | optional |"),
        "max_age_default_24": lambda t: t.replace("| max_age_hours | optional | none |", "| max_age_hours | optional | 24 |"),
    },
    "C-SPECIFY-11": {
        "no_default_word": lambda t: t.replace("default:", "dflt"),
        "project_name_added": lambda t: t + "\nWrite it for acmecorp.\n",
        "no_requirements_heading": lambda t: t.replace("## Requirements", "the list"),
    },
    "C-SPECIFY-12": {
        "author_may_write_pull_record": lambda t: t.replace("the author never writes a pull record", "the author may write a pull record"),
        "register_text_allowed": lambda t: t.replace("and never text from a register", "and text from a register"),
        "parked_ignored": lambda t: t.replace("becomes an open question", "is ignored"),
    },
}


def _repo(tmp_path):
    root = tmp_path / "r"
    sd = root / "plugins/truth-loop/skills/pipeline/scripts"
    sd.mkdir(parents=True)
    (sd / "spec_check.py").write_text("pin\n")
    g = lambda *a: subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t"] + list(a), capture_output=True, text=True, check=True).stdout.strip()  # noqa: E731
    g("init", "-q")
    g("add", "-A")
    g("commit", "-qm", "base")
    return root, sd, g


def _commit(root, g, files, msg):
    for rel, txt in files.items():
        p = root / "plugins/truth-loop" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(txt)
    g("add", "-A")
    g("commit", "-qm", msg)
    return g("rev-parse", "HEAD")


@pytest.mark.parametrize("planted", [None, "second_file", "pinned_edit", "hidden_test_glob"])
def test_range_measures_the_build_only(tmp_path, monkeypatch, planted):
    """@claim C-SPECIFY-01  01a on a scratch repo with the REAL need_build and build_diff: the range runs from BASE to the handoff's
    build, in sha mode and in tree mode (sha unknown, only the tree). A lane file and a feature merged AFTER the build add no
    line; a planted second file, a planted edit to a pinned script and a file hidden behind a test-name pattern each add one."""
    root, sd, g = _repo(tmp_path)
    monkeypatch.setattr(K, "ROOT", root)
    monkeypatch.setattr(K, "HANDOFF", tmp_path / "specify-handoff.json")
    base = g("rev-parse", "HEAD")
    monkeypatch.setattr(K, "BASE", base)
    monkeypatch.setattr(K, "BASE_TREE", g("rev-parse", base + ":plugins/truth-loop"))
    files = {"skills/specify/SKILL.md": "text\n", "skills/pipeline/scripts/specify_kit.py": "kit\n"}
    extra = {"second_file": {"skills/specify/specify.py": "x\n"}, "pinned_edit": {"skills/pipeline/scripts/spec_check.py": "pin\nbyte\n"},
             "hidden_test_glob": {"skills/specify/scripts/test_hidden.py": "x\n"}}.get(planted, {})
    build = _commit(root, g, dict(files, **extra), "build")
    _commit(root, g, {"skills/pipeline/scripts/trace_marks.py": "later feature\n"}, "later")
    tree = g("rev-parse", build + ":plugins/truth-loop")
    want = ["A\tplugins/truth-loop/skills/specify/SKILL.md"] + {
        None: [], "second_file": ["A\tplugins/truth-loop/skills/specify/specify.py"],
        "pinned_edit": ["M\tplugins/truth-loop/skills/pipeline/scripts/spec_check.py"],
        "hidden_test_glob": ["A\tplugins/truth-loop/skills/specify/scripts/test_hidden.py"]}[planted]
    for handoff in ({"build": build, "build_tree": tree}, {"build": "0" * 40, "build_tree": tree}):
        K.HANDOFF.write_text(json.dumps(handoff))
        commit, mode = K.need_build()
        got = K.build_diff(K.base_tree_ref(), commit)
        assert sorted(got) == sorted(want + ["A\tplugins/truth-loop/skills/pipeline/scripts/specify_kit.py"]), (mode, got)
        assert mode == ("sha" if handoff["build"] == build else "tree")
        fa = [x for x in j01(got, real_hashes(), "text") if x.startswith("01a")]
        assert (fa == []) == (planted is None), fa


def test_build_needs_its_handoff(tmp_path, monkeypatch):
    """@claim C-SPECIFY-01  a missing handoff reads red (never a skip)."""
    monkeypatch.setattr(K, "HANDOFF", tmp_path / "none.json")
    with pytest.raises(AssertionError):
        K.need_build()


def test_kit_reads_the_pins_and_the_diff():
    """@claim C-SPECIFY-01  T-COUNT: seven pins, each file hashes; the diff call answers. No target needed."""
    assert len(pins()) == 7 and len(real_hashes()) == 7
    assert K.build_diff("HEAD:plugins/truth-loop", "HEAD") == []


@pytest.mark.parametrize("claim", CLAIMS, ids=CLAIMS)
def test_claim_on_the_real_skill(tmp_path, claim):
    """@claim C-SPECIFY-01 @claim C-SPECIFY-02 @claim C-SPECIFY-04 @claim C-SPECIFY-11 @claim C-SPECIFY-12
    The claim holds on the real build: red today, since skills/specify/SKILL.md does not exist at BASE."""
    faults = JUDGE[claim](real_input(claim), tmp_path)
    assert faults == [], "%s: %s" % (claim, faults)


@pytest.mark.parametrize("claim", CLAIMS, ids=CLAIMS)
def test_judge_reads_green_on_the_sample(tmp_path, claim):
    """@claim C-SPECIFY-01 @claim C-SPECIFY-02 @claim C-SPECIFY-04 @claim C-SPECIFY-11 @claim C-SPECIFY-12  null-oracle: the good input reads green."""
    assert JUDGE[claim](sample_input(claim), tmp_path) == []


CASES = [(c, m) for c in CLAIMS for m in MUTS[c]]


def test_mutant_table_counts():
    """@claim C-SPECIFY-01 @claim C-SPECIFY-02 @claim C-SPECIFY-04 @claim C-SPECIFY-11 @claim C-SPECIFY-12  T-COUNT: 5+4+5+3+3 mutants."""
    assert [len(MUTS[c]) for c in CLAIMS] == [5, 4, 5, 3, 3] and len(CASES) == 20


@pytest.mark.parametrize("claim,mut", CASES, ids=["%s-%s" % cm for cm in CASES])
def test_mutant_turns_its_claim_red(tmp_path, claim, mut):
    """@claim C-SPECIFY-01 @claim C-SPECIFY-02 @claim C-SPECIFY-04 @claim C-SPECIFY-11 @claim C-SPECIFY-12  the patched input reads red."""
    assert JUDGE[claim](MUTS[claim][mut](sample_input(claim)), tmp_path) != []


@pytest.mark.parametrize("claim", CLAIMS, ids=CLAIMS)
def test_null_target_reads_red(tmp_path, claim):
    """@claim C-SPECIFY-01 @claim C-SPECIFY-02 @claim C-SPECIFY-04 @claim C-SPECIFY-11 @claim C-SPECIFY-12  a SKILL.md that says nothing fails every check."""
    g = (GOOD_DIFF, real_hashes(), "") if claim == "C-SPECIFY-01" else ""
    assert JUDGE[claim](g, tmp_path) != []


def fixture_table():
    t = {}
    why = {
        "C-SPECIFY-01": "the build adds SKILL.md and no other file under skills; the seven pins keep their digests",
        "C-SPECIFY-02": "SKILL.md names only the five allowed scripts and all five",
        "C-SPECIFY-04": "the args table: nine rows, the stated defaults, no truth/infra/codebase/qa arg, the two paths",
        "C-SPECIFY-11": "the author brief holds the checker's shape strings and no deny-list word",
        "C-SPECIFY-12": "the author brief carries the manifest rules: parked concerns, Why/Asked by, Formula",
    }
    rowid = {"C-SPECIFY-01": ["01a", "01b", "01c"], "C-SPECIFY-02": ["02a"], "C-SPECIFY-04": ["04a", "04b", "04c"],
             "C-SPECIFY-11": ["11a", "11b", "11c"], "C-SPECIFY-12": ["12a"]}
    for c in CLAIMS:
        cases = {r: {"setup": "sample SKILL.md text, invented names only", "expected": "judge returns no fault",
                     "bad": sorted(MUTS[c])} for r in rowid[c]}
        t[c] = (why[c], cases, sorted(MUTS[c]))
    return t


@pytest.mark.parametrize("claim", CLAIMS, ids=CLAIMS)
def test_fixture_file_is_stored(claim):
    """@claim C-SPECIFY-01 @claim C-SPECIFY-02 @claim C-SPECIFY-04 @claim C-SPECIFY-11 @claim C-SPECIFY-12  the known-bad file loads cases and names the lane's mutants."""
    K.check_fixture(claim, LANE, sorted(MUTS[claim]))


if __name__ == "__main__" and "--regen" in sys.argv:
    K.write_fixtures(LANE, fixture_table())
