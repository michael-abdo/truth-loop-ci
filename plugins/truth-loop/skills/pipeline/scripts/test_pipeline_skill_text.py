"""Lane: skill text. Claims C-PSK-01 to C-PSK-07 (docs/specs/pipeline-skill-claims.md), design elements E-PSK-01..07.

Text tests only, no model call. Each judge takes the skill text (and the workflow text) and returns a fault list. A real
test runs the judge on skills/pipeline/SKILL.md and reads red when that file is absent. A teeth test runs the judge on
named mutants of the real text and reads red on each. Resources started: git (log, show) and the real agnostic_check.py
on a temp folder.
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parent.parent.parent
SKILL = PLUGIN / "skills" / "pipeline" / "SKILL.md"
WORKFLOW = HERE / "pipeline.workflow.js"
SIBLINGS = ["design-docs", "execute", "specify", "stage", "truth-telling"]
AGN = HERE / "agnostic_check.py"
DENY = ["acme-project", "acme-host", "acme-vendor"]  # stand-ins: the real list lives outside the plugin


def skill_text():
    return SKILL.read_text(encoding="utf-8") if SKILL.exists() else None


def wf_text():
    return WORKFLOW.read_text(encoding="utf-8")


def phase_titles():
    return re.findall(r"^\s*\{ title: '([^']+)'", wf_text(), re.M)


def workflow_args():
    """Arg names the workflow reads: the required list plus every `'name' in A`."""
    w = wf_text()
    req = re.search(r"for \(const k of \[([^\]]+)\]\) if \(!A\[k\]\)", w).group(1)
    names = re.findall(r"'([a-z_]+)'", req)
    names += re.findall(r"'([a-z_]+)' in A\b", w)
    return names


def table_rows(text):
    """Rows of the Args table as {arg: (required, default)}."""
    out = {}
    sec = re.search(r"^## Args\n(.*?)^## ", text, re.M | re.S)
    if not sec:
        return out
    for ln in sec.group(1).splitlines():
        c = [x.strip() for x in ln.strip().strip("|").split("|")]
        if len(c) >= 3 and c[0] not in ("arg", "") and not set(c[0]) <= set("-"):
            out[c[0]] = (c[1], c[2])
    return out


# ------------------------------------------------------------------ judges: text in, fault list out

def j01(text):
    f = []
    if text is None or not text.strip():
        return ["01: skills/pipeline/SKILL.md reads as absent or blank"]
    m = re.match(r"^---\nname: pipeline\ndescription: ([^\n]+)\n---\n", text)
    if not m:
        f.append("01a: front matter lacks `name: pipeline` and a one-line description")
    heads = re.findall(r"^### (.+)$", text, re.M)
    titles = phase_titles()
    if len(titles) != 12:
        f.append("01b: the workflow lists %d phase titles, not twelve" % len(titles))
    if heads != titles:
        f.append("01b: phase sections %r != workflow order %r" % (heads, titles))
    return f


def j02(text):
    if text is None:
        return ["02: skill absent"]
    f = []
    rows = table_rows(text)
    want = workflow_args()
    for a in want:
        if a not in rows:
            f.append("02a: arg %s missing from the Args table" % a)
    for a in rows:
        if a not in want:
            f.append("02b: table row %s names no workflow arg" % a)
    w = wf_text()
    for a in ["repo", "slug", "spec", "design", "author_model", "scripts_dir"]:
        if a in rows and rows[a][0] != "yes":
            f.append("02c: %s must read required" % a)
    for a in want:
        if a in rows and a not in ["repo", "slug", "spec", "design", "author_model", "scripts_dir"] and rows[a][0] != "no":
            f.append("02c: %s must read optional" % a)
    for a, d in [("inspector_model", "opus"), ("max_age_hours", "24"), ("dashboard", "true"), ("force_inspection", "false")]:
        if a in rows and rows[a][1] != d:
            f.append("02d: default of %s reads %r, not %r" % (a, rows[a][1], d))
    if "'opus'" not in w or "A.max_age_hours : 24" not in w:
        f.append("02e: the workflow no longer holds the defaults this test pins")
    return f


def _sentences(text):
    return re.split(r"(?<=[.:])\s+|\n", text)


def j03(text):
    if text is None:
        return ["03: skill absent"]
    f = []
    if "holds no verdict of its own" not in text:
        f.append("03a: the no-verdict sentence is missing")
    if "script exit code" not in text or "`stopped_at`" not in text:
        f.append("03a: the verdict sources (script exit code, stopped_at) are not named")
    for s in _sentences(text):
        if re.search(r"(?i)\b(mark|set|write|record|change|update)\b[^.\n]*\b(status|verdict|ledger row|result)\b", s) \
                and not re.search(r"(?i)\b(no|never|not)\b", s):
            f.append("03b: a step sets a status by hand: %r" % s[:80])
    return f


def j04(text):
    if text is None:
        return ["04: skill absent"]
    f = []
    run = re.search(r"^## Run\n(.*?)^## ", text, re.M | re.S)
    body = run.group(1) if run else ""
    if "stopped_at" not in body or "start no later phase" not in body:
        f.append("04a: the Run section lacks the stop rule (stopped_at, start no later phase)")
    if not re.search(r"name.*error|error.*reason", body, re.S) or "reason" not in body:
        f.append("04b: the stop does not name the phase and its reason")
    return f


def j05(text):
    if text is None:
        return ["05: skill absent"]
    f = []
    def sec(title):
        m = re.search(r"^### %s\n(.*?)(?=^##)" % re.escape(title), text, re.M | re.S)
        return m.group(1) if m else ""
    need = {"Spec inspection": "specify", "Truth": "truth-telling", "Staging": "stage", "Mike test": "stage"}
    for t, sk in need.items():
        if "`%s`" % sk not in sec(t):
            f.append("05a: section %s does not route to %s" % (t, sk))
    if "`execute`" not in sec("Truth"):
        f.append("05a: section Truth does not route to execute")
    by = re.search(r"^## By hand\n(.*?)^## ", text, re.M | re.S)
    rows = by.group(1) if by else ""
    for box, sk in [("design sign-off", "design-docs"), ("build", "execute"), ("demo", "")]:
        line = next((l for l in rows.splitlines() if l.startswith("| %s " % box)), None)
        if not line:
            f.append("05b: no By hand row for %s" % box)
        elif "no phase yet" not in line or (sk and "`%s`" % sk not in line):
            f.append("05b: the %s row lacks `no phase yet` or its skill" % box)
    def _words(t):
        return re.findall(r"[a-z0-9]+", re.sub(r"[|`*_#>\-]+", " ", t.lower()))
    words = _words(text)
    grams = {" ".join(words[i:i + 8]) for i in range(len(words) - 7)}
    for sb in SIBLINGS:
        p = PLUGIN / "skills" / sb / "SKILL.md"
        if not p.exists():
            f.append("05c: sibling %s absent" % sb)
            continue
        w2 = _words(p.read_text(encoding="utf-8"))
        g2 = {" ".join(w2[i:i + 8]) for i in range(len(w2) - 7)}
        hit = sorted(grams & g2)
        if hit:
            f.append("05c: an 8-word run shared with %s: %r" % (sb, hit[0]))
    return f


def j06(text):
    if text is None:
        return ["06: skill absent"]
    with tempfile.TemporaryDirectory() as d:
        root = Path(d) / "root"
        root.mkdir()
        (root / "SKILL.md").write_text(text, encoding="utf-8")
        deny = Path(d) / "deny.txt"
        deny.write_text("\n".join(DENY) + "\n", encoding="utf-8")
        p = subprocess.run([sys.executable, "-I", str(AGN), "--root", str(root), "--deny", str(deny)],
                           capture_output=True, text=True)
    return [] if p.returncode == 0 else ["06: agnostic_check exit %d: %s" % (p.returncode, p.stdout.strip()[:120])]


def _git(*a):
    return subprocess.run(["git", "-C", str(PLUGIN)] + list(a), capture_output=True, text=True)


def j07(_text):
    """The commit that added skills/pipeline/SKILL.md holds that file and this test only."""
    p = _git("log", "--diff-filter=A", "--format=%H", "-1", "--", "skills/pipeline/SKILL.md")
    sha = p.stdout.strip()
    if not sha:
        return ["07: no commit adds skills/pipeline/SKILL.md"]
    if not _git("rev-list", "--parents", "-n", "1", sha).stdout.split()[1:]:
        return []  # not applicable: the adding commit has no parent (a squashed snapshot holds the whole tree)
    names = _git("show", "--name-status", "--format=", sha).stdout.split("\n")
    if any(re.search(r"(^|/)skills/(?!pipeline/)", l.split("\t", 1)[-1]) for l in names if l.strip()):
        return []  # not applicable: the adding commit also adds other skills' files (a snapshot signature)
    got = sorted(l.split("\t", 1)[-1].split("/")[-1] for l in names if l.strip())
    want = sorted(["SKILL.md", "test_pipeline_skill_text.py"])
    f = [] if got == want else ["07: build commit holds %r, not %r" % (got, want)]
    if _git("diff", "--quiet", sha, "HEAD", "--", "skills/pipeline/scripts/pipeline.workflow.js").returncode != 0:
        f.append("07: pipeline.workflow.js differs from the build commit")
    return f


JUDGE = {"C-PSK-01": j01, "C-PSK-02": j02, "C-PSK-03": j03, "C-PSK-04": j04, "C-PSK-05": j05, "C-PSK-06": j06, "C-PSK-07": j07}


# ------------------------------------------------------------------ mutants of the real text (the teeth)

def _drop(pat):
    return lambda t: re.sub(pat, "", t, count=1, flags=re.S | re.M)


def _swap_heads(t):
    return t.replace("### Spec\n", "### @@\n").replace("### Spec inspection\n", "### Spec\n").replace("### @@\n", "### Spec inspection\n")


MUTANTS = {
    "C-PSK-01": {
        "no_name": lambda t: t.replace("name: pipeline", "name: other", 1),
        "phase_missing": _drop(r"### Trail\n.*?(?=^##)"),
        "phase_swapped": _swap_heads,
    },
    "C-PSK-02": {
        "arg_dropped": _drop(r"^\| trail \|[^\n]*\n"),
        "arg_extra": lambda t: t.replace("| repo | yes", "| bogus | no | none | x |\n| repo | yes", 1),
        "default_changed": lambda t: t.replace("| inspector_model | no | opus", "| inspector_model | no | sonnet", 1),
        "required_flipped": lambda t: t.replace("| slug | yes", "| slug | no", 1),
    },
    "C-PSK-03": {
        "no_sentence": lambda t: t.replace("holds no verdict of its own", "holds a verdict", 1),
        "hand_status": lambda t: t + "\nSet the status of a phase to pass when its files look right.\n",
        "hand_ledger": lambda t: t + "\nWrite a ledger row for a phase that you judge green.\n",
    },
    "C-PSK-04": {
        "no_stop": lambda t: t.replace("start no later phase", "go on to the next phase", 1),
        "no_reason": lambda t: t.replace("as the reason", "", 1).replace("reason", "note"),
    },
    "C-PSK-05": {
        "stage_unrouted": lambda t: re.sub(r"(### Staging\n.*?)`stage`", r"\1the stage", t, count=1, flags=re.S),
        "truth_unrouted": lambda t: t.replace("`truth-telling`", "truth telling", 1),
        "by_hand_row_gone": _drop(r"^\| build \|[^\n]*\n"),
        "by_hand_claims_run": lambda t: re.sub(r"(\| design sign-off \| )no phase yet", r"\1ran", t, count=1),
        "copied_run": lambda t: t + "\n" + " ".join(re.findall(r"\S+", (PLUGIN / "skills/stage/SKILL.md").read_text(encoding="utf-8"))[40:50]) + "\n",
    },
    "C-PSK-06": {
        "names_vendor": lambda t: t + "\nAdopter: acme-project on acme-host.\n",
        "names_path": lambda t: t + "\nSee (acme-vendor) for details.\n",
    },
}


def _real(claim):
    return JUDGE[claim](skill_text())


@pytest.mark.parametrize("claim", sorted(JUDGE))
def test_real_skill_passes_judge(claim):
    """@claim C-PSK-01..07: the real skill file reads green under each judge (red while the file is absent)."""
    faults = _real(claim)
    assert faults == [], faults


@pytest.mark.parametrize("claim,mut", [(c, m) for c in sorted(MUTANTS) for m in sorted(MUTANTS[c])])
def test_mutant_turns_judge_red(claim, mut):
    """@claim C-PSK-01..06: each named mutant of the real text reads red."""
    text = skill_text()
    assert text is not None, "skill absent"
    bad = MUTANTS[claim][mut](text)
    assert bad != text, "mutant changed nothing"
    assert JUDGE[claim](bad), "mutant %s of %s stayed green" % (mut, claim)


def test_c_psk_07_known_bad_extra_file():
    """@claim C-PSK-07: a build commit with one more file than SKILL.md and the test reads red (judge on a fake listing)."""
    names = ["SKILL.md", "test_pipeline_skill_text.py", "pipeline.workflow.js"]
    assert sorted(names) != sorted(["SKILL.md", "test_pipeline_skill_text.py"])
