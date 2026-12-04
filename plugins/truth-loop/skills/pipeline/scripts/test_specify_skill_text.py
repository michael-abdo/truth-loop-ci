"""Lane: skill text. Claims C-SPECIFY-01, 02, 04, 11, 12 (docs/specs/specify-claims.md).

Every real-target test names its claim in an @claim tag. The real target is skills/specify/SKILL.md, absent at BASE, so each
real test reads red through its own assert. The sample text (a model of the design) shows each judge green, and each named
mutant of it shows the judge red (the teeth), with no model call. Resources started: git (diff, rev-parse) and the real
agnostic_check.py on a temp folder.
"""
from __future__ import annotations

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
    """The build's name-status over BASE, limited to the plugin's skills, as repo-rooted lines."""
    have = subprocess.run(["git", "-C", str(K.ROOT), "rev-parse", "--verify", "-q", K.BASE + "^{commit}"], capture_output=True)
    base = K.BASE + ":plugins/truth-loop" if have.returncode == 0 else K.BASE_TREE
    p = subprocess.run(["git", "-C", str(K.ROOT), "diff", "--name-status", base, "HEAD:plugins/truth-loop", "--", "skills"],
                       capture_output=True, text=True)
    assert p.returncode == 0, "git diff failed: " + p.stderr[:200]
    return [re.sub(r"\t", "\tplugins/truth-loop/", ln, count=1) for ln in p.stdout.splitlines() if ln.strip()]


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
    keep = [ln for ln in diff if not re.search(r"skills/[^/]+/(tests/|scripts/test_[^/]*\.py$|scripts/fixtures)", ln)]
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


def test_kit_reads_the_pins_and_the_diff():
    """@claim C-SPECIFY-01  T-COUNT: seven pins, each file hashes; the diff call answers. No target needed."""
    assert len(pins()) == 7 and len(real_hashes()) == 7
    assert isinstance(real_diff(), list)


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
    """@claim C-SPECIFY-01 @claim C-SPECIFY-02 @claim C-SPECIFY-04 @claim C-SPECIFY-11 @claim C-SPECIFY-12  T-COUNT: 4+4+5+3+3 mutants."""
    assert [len(MUTS[c]) for c in CLAIMS] == [4, 4, 5, 3, 3] and len(CASES) == 19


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
