"""Text side of the stage skill tests (kind L): paths, the model skill text, the lint judges, and their planted faults.

Every judge is a pure function: inputs in, a list of fault strings out; an empty list means the claim holds.
The MODEL text below is NOT the skill. It gives each judge a green sample, so a planted fault has something to turn red
against. The real test reads skills/stage/SKILL.md; an absent file reads red ("red today by design").
"""
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ROOT = os.path.abspath(os.path.join(PLUGIN, "..", ".."))
SKILLS = os.path.join(PLUGIN, "skills")
SKILL = os.path.join(SKILLS, "stage", "SKILL.md")
OPENCLAW = os.path.join(SKILLS, "pipeline", "adapters", "openclaw.md")
README = os.path.join(SKILLS, "pipeline", "adapters", "README.md")
CLAIMS = os.path.join(PLUGIN, "docs", "specs", "stage-skill-claims.md")
FIXTURES = os.path.join(PLUGIN, "fixtures", "known-bad-stage")
# BASE moved from 238fb9b (the signed design's head) to the truth-loop/v2 tip this branch merged (ebae2ec, 12-07): that
# merge brought vtrace test edits from v2, not from the build, so 01a must diff from it. 238fb9b..02a70fa touches only
# vtrace tests and fixtures and the specify / v-trace handoffs: the adapter docs, the workflow and the 4 pins read the same.
BASE = "02a70fa"
BASE_TREE = "84a16c9ce86f90ca176f0487d19e5c2cf6f9e1c5"  # tree of plugins/truth-loop at BASE (a scrubbed copy keeps trees, not shas)
HANDOFF = os.path.join(PLUGIN, "docs", "specs", "stage-skill-handoff.json")
SCRIPT3 = ("qa_check", "qa_owner", "gate_phase")
LANE_SCRIPTS = ("stage_kit.py", "stage_model.py", "stage_replay.py", "stage_record.py", "stage_golden.py")
LANE_TESTS = ("test_stage_files.py", "test_stage_replay.py", "test_stage_skill_text.py")
# The lane's own files under skills/: matched by exact path, never by pattern (a pattern is a place to hide a file).
LANE_FILES = tuple("plugins/truth-loop/skills/pipeline/scripts/" + n for n in LANE_SCRIPTS + LANE_TESTS)
# The one folder that may gain recordings: a direct child <case>.json of this exact folder, nothing deeper.
RECORDINGS_DIR = "plugins/truth-loop/skills/pipeline/recordings/stage"
# The four script pins C-SSK-01c counts (the workflow stays a header pin as BASE text, like the adapter docs).
PIN_SCRIPTS = ("qa_check.py", "qa_owner.py", "gate_phase.py", "claims_check.py")
ONE_ADD = "A\tplugins/truth-loop/skills/stage/SKILL.md"
# The only M lines the diff may hold (each optional): the two adapter docs C-SSK-36 needs changed, and the workflow the
# signed design's open question 6 default lets the build edit in the same slice (review 12-07 ruling on C-SSK-01 vs 36).
DOC_EDITS = ("M\tplugins/truth-loop/skills/pipeline/adapters/openclaw.md",
             "M\tplugins/truth-loop/skills/pipeline/adapters/README.md",
             "M\tplugins/truth-loop/skills/pipeline/scripts/pipeline.workflow.js")


def skill_text():
    assert os.path.isfile(SKILL), "red today by design: no skills/stage/SKILL.md"
    with open(SKILL, encoding="utf-8") as f:
        return f.read()


def doc_text(path):
    assert os.path.isfile(path), "doc missing: " + os.path.relpath(path, PLUGIN)
    with open(path, encoding="utf-8") as f:
        return f.read()


def _git(*a):
    r = subprocess.run(["git", "-C", ROOT] + list(a), capture_output=True)
    return r.returncode, r.stdout


def base_ref():
    """BASE as a plugin-tree ref: `<sha>:plugins/truth-loop` when the commit exists here, else the tree hash."""
    code, _ = _git("rev-parse", "--verify", "-q", BASE + "^{commit}")
    return BASE + ":plugins/truth-loop" if code == 0 else BASE_TREE


def git_base_text(rel):
    ref = base_ref()
    code, out = _git("show", (ref + "/" + rel) if ":" in ref else (ref + ":" + rel))
    assert code == 0, "BASE text unreadable: " + rel
    return out.decode("utf-8")


def sha_file(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def header_pins():
    """The four script pins of the claims header C-SSK-01c counts, read at test time: {name: (relpath, hex)}."""
    out = {}
    with open(CLAIMS, encoding="utf-8") as f:
        for ln in f.read().split("\n")[:20]:
            m = re.match(r"> source: (\S+) sha256:([0-9a-f]{64})$", ln)
            if m and os.path.basename(m.group(1)) in PIN_SCRIPTS:
                out[os.path.basename(m.group(1))] = (m.group(1), m.group(2))
    return out


def need_build(handoff=None):
    """The BUILD the feature handoff names (later commits never count). Red while the handoff is absent. Mode "sha": the
    handoff's sha names a commit here (and, when it names build_tree, `<sha>:plugins/truth-loop` equals it). Mode "tree":
    the sha is missing (a scrubbed copy) and some commit holds the handoff's build_tree."""
    path = handoff or HANDOFF
    assert os.path.isfile(path), "docs/specs/stage-skill-handoff.json absent: the build names no tip yet (RED, never a skip)"
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    sha_ = next((d[x] for x in ("build", "build_commit", "build_tip", "tip") if isinstance(d.get(x), str)), None)
    assert sha_, "the stage handoff names no build tip under build, build_commit, build_tip or tip"
    tree = d.get("build_tree") if isinstance(d.get("build_tree"), str) else None
    code, _ = _git("cat-file", "-e", sha_ + "^{commit}")
    if code == 0:
        if tree:
            c2, t = _git("rev-parse", sha_ + ":plugins/truth-loop")
            t = t.decode("utf-8").strip()
            assert c2 == 0 and t == tree, "build tip %s holds plugin tree %s, handoff names build_tree %s" % (sha_, t, tree)
        return sha_, "sha"
    assert tree and not os.environ.get("STAGE_REQUIRE_SHA"), "build tip %s is no commit here and no build_tree fallback applies" % sha_
    _c, revs = _git("rev-list", "--all")
    for h in revs.decode("utf-8").split():
        c2, t = _git("rev-parse", h + ":plugins/truth-loop")
        if c2 == 0 and t.decode("utf-8").strip() == tree:
            return h, "tree"
    assert False, "no commit holds plugins/truth-loop tree %s" % tree


def build_diff(base, build):
    """name-status of plugins/truth-loop/skills between two plugin trees, as repo-rooted lines (the judge drops the lane)."""
    code, out = _git("diff", "--no-renames", "--name-status", base, build + ":plugins/truth-loop", "--", "skills")
    out = out.decode("utf-8")
    assert code == 0, "git diff failed: " + out[:200]
    return [re.sub(r"\t", "\tplugins/truth-loop/", ln, count=1) for ln in out.splitlines() if ln.strip()]


def diff_list(handoff=None):
    """C-SSK-01a's list: BASE against the BUILD the handoff names, never HEAD (red while no handoff names a build)."""
    return "\n".join(build_diff(base_ref(), need_build(handoff)[0]))


def handoff_locks(handoff=None):
    """{repo path: sha256} of the handoff's locked test_files. Red while the handoff is absent."""
    path = handoff or HANDOFF
    assert os.path.isfile(path), "docs/specs/stage-skill-handoff.json absent: no lane lock yet (RED, never a skip)"
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    return {x["path"]: x.get("sha256") for x in d.get("test_files") or []
            if isinstance(x, dict) and isinstance(x.get("path"), str)}


def lane_at(build):
    """{lane path: sha256 of its bytes at BUILD, or None when BUILD lacks it}."""
    out = {}
    for p in LANE_FILES:
        code, body = _git("show", "%s:%s" % (build, p))
        out[p] = hashlib.sha256(body).hexdigest() if code == 0 else None
    return out


# ------------------------------------------------------------------ the model skill text
MODEL = """---
name: stage
description: Run the staging checks of one slug at one commit; stop at a refusal, a red ring 1, or waiting_for_owner.
---
# stage

Model text for judge tests, not the skill.

## Args

| arg | required | default | values |
|---|---|---|---|
| slug | yes | none | the QA slug |
| commit | no | HEAD | 7 to 40 hex |
| check-file | no | docs/qa/<slug>-checks.toml | a path |
| config | no | .truth/qa.toml | a path |
| phase | no | staging | staging or owner |

## Steps

1. Lint with `python3 -I <scripts>/qa_check.py --repo <repo> --slug <slug> --lint`. Stop on any exit but 0.
2. List the tabs. Open the environment URL in the config's alias. List again. Exactly one new tab becomes T; otherwise stop `tab_unclear`. Close T on every exit.
3. Delete `.truth/qa/<slug>/build-read.json`. Read the page's build text with a `snapshot` (`format=ai`), a proof screenshot before and after. Write the file.
4. Build with `python3 -I <scripts>/qa_check.py --repo <repo> --slug <slug> --build --commit <commit>`. Stop on any exit but 0.
5. Probe with `python3 -I <scripts>/gate_phase.py --repo <repo> --slug <slug> --stage staging --input <check-file> --input .truth/qa/<slug>/build.json --input .truth/qa/<slug>/staging/results.json --input .truth/qa/<slug>/staging/evidence.json --resume-only`. Exit 2 with `input_missing` means a miss. On a hit run `python3 -I <scripts>/qa_check.py --repo <repo> --slug <slug> --verify-evidence` and go to step 8.
6. Clear `staging/results.json`, `evidence.json` and any top-level run file. Pick the next free `run-<n>` folder. Run each check in file order: navigate, `click`, `type` (clear first), read, copy the screenshot and the read-back into the run folder.
7. Write `run.json`, then `evidence.json`, then `results.json`. Run `python3 -I <scripts>/gate_phase.py --repo <repo> --slug <slug> --stage staging --force --input <check-file> --input .truth/qa/<slug>/build.json --input .truth/qa/<slug>/staging/results.json --input .truth/qa/<slug>/staging/evidence.json -- python3 -I <scripts>/qa_check.py --repo <repo> --slug <slug> --ring 1`. A red ring 1 stops here with its lines.
8. Close T and list the tabs to read it back.
9. Run `python3 -I <scripts>/qa_owner.py --repo <repo> --slug <slug> prepare` and print its output.
10. Ask the owner each question, one at a time, with only the check's own steps and expect text. Then run `python3 -I <scripts>/qa_owner.py --repo <repo> --slug <slug> audit`. Stop with `waiting_for_owner`.
11. With phase owner: record each reply that holds the word pass or fail through `qa_owner.py` record. A blank, a timeout or a guess records nothing.
12. When all lines exist, run `python3 -I <scripts>/gate_phase.py --repo <repo> --slug <slug> --stage mike-test --force --input <check-file> --input .truth/qa/<slug>/build.json --input .truth/qa/<slug>/mike-test.jsonl -- python3 -I <scripts>/qa_check.py --repo <repo> --slug <slug> --ring 2`.

Submit a form by a `click` on the submit control, never a key press.
Non-goals: no scroll, no window, no full page shot, no key press.
"""


def sub(text, old, new, count=1):
    assert old in text, "mutant anchor missing: %r" % old
    return text.replace(old, new, count)


def mutants_text():
    """Named planted faults on the model text: {name: text}."""
    m = MODEL
    out = {
        "name_staging": sub(m, "name: stage\n", "name: staging\n"),
        "no_steps": re.sub(r"(?m)^\d+\. ", "- ", m),
        "typo_flag": sub(m, "--build --commit", "--build --commmit"),
        "ledger_script": m + "\nRun `python3 -I <scripts>/ledger.py --repo <repo>`.\n",
        "no_dash_I": sub(m, "`python3 -I <scripts>/qa_check.py --repo <repo> --slug <slug> --lint`",
                         "`python3 <scripts>/qa_check.py --repo <repo> --slug <slug> --lint`"),
        "unknown_flag": sub(m, "--slug <slug> --lint`", "--slug <slug> --lint --press`"),
        "config_default": sub(m, "| config | no | .truth/qa.toml |", "| config | no | qa.toml |"),
        "repo_row": sub(m, "| slug | yes | none | the QA slug |", "| repo | yes | none | the repo |\n| slug | yes | none | the QA slug |"),
        "sixth_row": sub(m, "| phase | no | staging | staging or owner |", "| phase | no | staging | staging or owner |\n| note | no | none | text |"),
        "phase_demo": sub(m, "staging or owner |", "staging, owner or demo |"),
        "phase_default_owner": sub(m, "| phase | no | staging |", "| phase | no | owner |"),
        "slug_optional": sub(m, "| slug | yes |", "| slug | no |"),
        "driver_fn": sub(m, "with a `snapshot`", "with `openclaw_browser_snapshot`"),
        "scroll_step": m.replace("7. Write", "7. Scroll to the bottom of the page. Write", 1),
        "mike_prose": sub(m, "10. Ask the owner", "10. Ask the mike-test owner"),
        "no_probe": sub(m, "--resume-only", "--resume"),
        "no_force": sub(m, "--stage staging --force --input", "--stage staging --input"),
        "no_delete_read": sub(m, "3. Delete `.truth/qa/<slug>/build-read.json`.", "3. Keep `.truth/qa/<slug>/build-read.json`."),
        "no_close": sub(m, "8. Close T and list the tabs to read it back.", "8. List the tabs."),
        "press_enter": sub(m, "Non-goals:", "Then press Enter in the field.\nNon-goals:"),
        "no_submit_click": sub(m, "Submit a form by a `click` on the submit control, never a key press.\n", ""),
        "format_aria": sub(m, "format=ai", "format=aria"),
        "no_format": sub(m, " (`format=ai`)", ""),
    }
    return out


# ------------------------------------------------------------------ judges
def is_lane_path(path):
    """True only for the eight lane files, by exact path (no pattern; a recording is no lane path)."""
    return path in LANE_FILES


def is_recording_path(path):
    """True for any path under RECORDINGS_DIR (recordings land after BUILD; G3)."""
    return path.startswith(RECORDINGS_DIR + "/")


def j01a(diff):
    """The name-status list, minus the eight lane files (exact paths) and any subset of the three DOC_EDITS M lines,
    is the one added SKILL.md line. A recording path in BASE..BUILD reads red on its own."""
    keep, f = [], []
    for ln in (diff or "").split("\n"):
        if not ln.strip():
            continue
        p = ln.split("\t")[-1]
        if is_recording_path(p):
            f.append("01a: a recording in BASE..BUILD: %s (recordings land after BUILD; G3)" % p)
            continue
        if is_lane_path(p) or ln in DOC_EDITS:
            continue
        keep.append(ln)
    if keep != [ONE_ADD]:
        f.append("01a: diff outside the lane is %r, wanted [%r]" % (keep, ONE_ADD))
    return f


def j01l(at_build, locked):
    """C-SSK-01a lane lock: each lane file holds, at BUILD, the bytes the handoff locked (a build that edits a judge reads red)."""
    f = []
    for p in LANE_FILES:
        if not locked.get(p):
            f.append("01a: lane file %s carries no handoff lock" % p)
        elif at_build.get(p) is None:
            f.append("01a: lane file %s absent at BUILD" % p)
        elif at_build[p] != locked[p]:
            f.append("01a: lane file %s at BUILD differs from its handoff lock" % p)
    return f


def front_matter(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return None
    kv = {}
    for ln in m.group(1).split("\n"):
        k, _, v = ln.partition(":")
        kv[k.strip()] = v.strip()
    return kv


def j01b(text):
    f = []
    if not text:
        return ["01b: no text"]
    fm = front_matter(text)
    if fm is None:
        return ["01b: no front matter"]
    if fm.get("name") != "stage":
        f.append("01b: name is %r" % fm.get("name"))
    if not fm.get("description", "").strip():
        f.append("01b: blank description")
    if len(re.findall(r"(?m)^\d+\. ", text)) < 10:
        f.append("01b: fewer than ten numbered step lines")
    return f


def j01c(pins, actual):
    f = []
    if len(pins) != len(PIN_SCRIPTS):
        f.append("01c: %d pins in the header, wanted %d" % (len(pins), len(PIN_SCRIPTS)))
    for name, (_rel, want) in pins.items():
        if actual.get(name) != want:
            f.append("01c: %s digest differs from its header pin" % name)
    return f


def code_lines(text):
    """Every fenced line and inline code span of the text."""
    out, fence = [], False
    for ln in text.split("\n"):
        if ln.strip().startswith("```"):
            fence = not fence
            continue
        if fence:
            out.append(ln)
        else:
            out.extend(re.findall(r"`([^`]+)`", ln))
    return out


def _subst(cmd, repo):
    for k, v in (("<repo>", repo), ("<slug>", "acme"), ("<commit>", "abcdef1"), ("<check-file>", "docs/qa/acme-checks.toml"),
                 ("<config>", ".truth/qa.toml"), ("<scripts>", "")):
        cmd = cmd.replace(k, v)
    return cmd


def _parse_one(cmd, repo):
    """Return a fault string or None: the real parser of the named script reads the command."""
    import qa_check as QC
    import qa_owner as QO
    import gate_phase as GP
    cmd = _subst(cmd, repo).replace("//", "/")
    try:
        toks = shlex.split(cmd)
    except ValueError as e:
        return "02b: unparsable %r (%s)" % (cmd[:40], e)
    py = [i for i, t in enumerate(toks) if t.endswith(".py")]
    if not py:
        return None
    name = os.path.basename(toks[py[0]])[:-3]
    argv = toks[py[0] + 1:]
    argv = [a for a in argv if a != "..."]
    try:
        if name == "qa_check":
            QC.parse_args(argv)
        elif name == "qa_owner":
            QO.parse(argv)
        elif name == "gate_phase":
            if "--" in argv:
                cut = argv.index("--")
                tail = argv[cut + 1:]
                tpy = [i for i, t in enumerate(tail) if t.endswith(".py")]
                if tpy and os.path.basename(tail[tpy[0]]) == "qa_check.py":
                    QC.parse_args(tail[tpy[0] + 1:])
                elif tpy:
                    return "02a: gate_phase tail names %s" % os.path.basename(tail[tpy[0]])
            errbuf = open(os.devnull, "w")
            old = sys.stderr
            sys.stderr = errbuf
            try:
                GP.parse(argv)
            except SystemExit as e:
                return "02b: gate_phase parser refused %r (exit %s)" % (cmd[:50], e.code)
            finally:
                sys.stderr = old
                errbuf.close()
    except (QC.Usage, QO.Usage, GP.Usage) as e:
        return "02b: %s parser refused: %s" % (name, str(e)[:60])
    except SystemExit as e:
        return "02b: %s parser exit %s" % (name, e.code)
    return None


def j02(text):
    f = []
    if not text:
        return ["02: no text"]
    names, cmds = set(), []
    for c in code_lines(text):
        if ".py" in c:
            if re.search(r"\s", c.strip()):
                cmds.append(c)
            for m in re.finditer(r"([A-Za-z0-9_]+)\.py\b", c):
                names.add(m.group(1))
    if names != set(SCRIPT3):
        f.append("02a: script names %s, wanted %s" % (sorted(names), sorted(SCRIPT3)))
    with tempfile.TemporaryDirectory(prefix="stage-j02-") as repo:
        for c in cmds:
            if not re.match(r"\s*python3 -I \S", c):
                f.append("02a: a command without python3 -I: %r" % c[:50])
                continue
            # only the first command of a line is the line's script; a `-- python3 -I qa_check.py` tail is parsed inside
            bad = _parse_one(c, repo)
            if bad:
                f.append(bad)
    return f


def table_rows(text):
    rows = []
    for ln in text.split("\n"):
        if ln.startswith("|") and not re.match(r"^\|[\s:-]+\|", ln):
            cells = [c.strip().strip("`").strip() for c in ln.strip().strip("|").split("|")]
            rows.append(cells)
    return rows[1:] if rows else rows


WANT_ARGS = [("slug", "yes", None), ("commit", "no", "HEAD"), ("check-file", "no", "docs/qa/<slug>-checks.toml"),
             ("config", "no", ".truth/qa.toml"), ("phase", "no", "staging")]


def j03(text):
    f = []
    if not text:
        return ["03: no text"]
    rows = table_rows(text)
    if len(rows) != 5:
        f.append("03a: %d arg rows, wanted 5" % len(rows))
    got = [(r[0], r[1].lower(), r[2]) if len(r) >= 3 else (r[0] if r else "", "", "") for r in rows]
    for want in WANT_ARGS:
        hit = [g for g in got if g[0] == want[0]]
        if not hit:
            f.append("03a: no row for %s" % want[0])
            continue
        if hit[0][1] != want[1]:
            f.append("03a: %s required is %r" % (want[0], hit[0][1]))
        if want[2] is not None and hit[0][2] != want[2]:
            f.append("03a: %s default is %r, wanted %r" % (want[0], hit[0][2], want[2]))
    if "7 to 40" not in text:
        f.append("03b: no '7 to 40' for commit")
    ph = [r for r in rows if r and r[0] == "phase"]
    if ph and (len(ph[0]) < 4 or not re.fullmatch(r"staging\W+(or\W+)?owner", ph[0][3])):
        f.append("03b: phase values %r" % (ph[0][3:] if ph else None))
    return f


def j06(text):
    f = []
    if not text:
        return ["06: no text"]
    if re.search(r"openclaw_browser_[a-z_]+", text):
        f.append("06a: a driver function name")
    fence = False
    for n, ln in enumerate(text.split("\n"), 1):
        if ln.strip().startswith("```"):
            fence = not fence
            continue
        if re.search(r"(?i)\b(scroll\w*|window\w*)\b", ln) and "non-goal" not in ln.lower():
            f.append("06b: line %d names scroll or window" % n)
        if "mike-test" in ln:
            if fence:
                spans = [ln]
            else:
                spans = re.findall(r"`([^`]+)`", ln)
                outside = re.sub(r"`[^`]+`", "", ln)
                if "mike-test" in outside:
                    f.append("06c: line %d holds mike-test outside a code span" % n)
            for s in spans:
                if "mike-test" in s and not ("--stage mike-test" in s or "mike-test.jsonl" in s):
                    f.append("06c: line %d code span holds mike-test with no need" % n)
    return f


def _seq(text, pats):
    pos, f = 0, []
    for name, rx in pats:
        m = re.compile(rx, re.S | re.I).search(text, pos)
        if not m:
            f.append("07a: %s missing or out of order" % name)
        else:
            pos = m.end()
    return f


def j07a(text):
    if not text:
        return ["07a: no text"]
    pats = [("lint", r"--lint\b"), ("open tab", r"open[^\n]*\btab"), ("delete build-read", r"delete[^\n]*build-read\.json"),
            ("build", r"--build\b[^\n]*--commit"), ("probe", r"--resume-only"), ("verify-evidence", r"--verify-evidence"),
            ("clear results", r"(?:clear|delete)[^\n]*results\.json"),
            ("ring 1 with force", r"(?:--force[^\n]*--ring 1|--ring 1[^\n]*--force)|--force[^\n]*\n?[^\n]*--ring 1"),
            ("close tab", r"close[^\n]*\btab|close T\b"), ("prepare", r"qa_owner\.py[^\n]*\bprepare\b")]
    f = _seq(text, pats)
    ring = [ln for ln in text.split("\n") if "--ring 1" in ln]
    if not ring or not any("--force" in ln for ln in ring):
        f.append("07a: no one line holds --ring 1 and --force")
    return f


def j21t(text):
    f = []
    if not text:
        return ["21: no text"]
    for n, ln in enumerate(text.split("\n"), 1):
        if re.search(r"(?i)\b(press\w*|enter key|keypress|key press|hit enter)\b|press Enter", ln):
            if not re.search(r"(?i)\b(never|no|not|non-goals?)\b", ln):
                f.append("21a: line %d tells a key press" % n)
    if not re.search(r"(?i)submit[^.\n]*click", text):
        f.append("21a: no submit-by-click sentence")
    return f


def j23t(text):
    f = []
    if not text:
        return ["23: no text"]
    if "format=ai" not in text:
        f.append("23a: no format=ai")
    if "format=aria" in text:
        f.append("23a: format=aria present")
    return f


# C-SSK-36 anchors
def _run_steps(oc):
    m = re.search(r"(?ms)^## Run\n(.*?)(?=^## |\Z)", oc)
    steps = {}
    if m:
        cur = None
        for ln in m.group(1).split("\n"):
            mm = re.match(r"(\d+)\. ", ln)
            if mm:
                cur = int(mm.group(1))
                steps[cur] = ln
            elif cur is not None and ln.strip():
                steps[cur] += "\n" + ln
    return steps


def _section(md, title):
    m = re.search(r"(?ms)^## %s\n(.*?)(?=^## |\Z)" % re.escape(title), md)
    return m.group(1) if m else ""


def j36(oc, rd):
    f = []
    if not oc or not rd:
        return ["36: a doc is missing"]
    st = _run_steps(oc)
    s1, s2, s3, s5 = st.get(1, ""), st.get(2, ""), st.get(3, ""), st.get(5, "")
    if not ("profile_refused" in s1 and re.search(r"exactly one new", s1, re.I)):
        f.append("36a D-1: openclaw.md step 1 lacks the refused-alias rule or the one-new-tab rule")
    if not ("format=ai" in s2 and "evaluate" in s2):
        f.append("36a D-2: openclaw.md step 2 lacks format=ai or the evaluate fallback")
    if not (re.search(r"\bcop(y|ies)\b", s3, re.I) and "sha256" in s3):
        f.append("36a D-3: openclaw.md step 3 lacks the copy-and-hash capture")
    if not re.search(r"run-<n>/run\.json.*evidence\.json.*results\.json", s5, re.S):
        f.append("36a D-4: openclaw.md step 5 lacks the write order with run-<n>/run.json")
    res = _section(rd, "The results file")
    if not ("build.json" in res and "run-<n>/run.json" in res):
        f.append("36a D-4: README 'The results file' lacks build.json or run-<n>/run.json")
    hard = _section(rd, "Hard limits")
    if not ("running deployment" in hard and "tracked file" in hard):
        f.append("36a D-5: README 'Hard limits' lacks the running-deployment rule")
    for name, t in (("openclaw.md", oc), ("README.md", rd)):
        if re.search(r"staging/run\.json", t):
            f.append("36b: %s names a top-level staging/run.json" % name)
    return f


MODEL_OC = """# openclaw adapter

## Run

1. Open a tab in the environment's `profile` alias. A refused alias stops the run with `profile_refused <alias>`. Exactly one new tab becomes the run tab.
2. For each check, read with `snapshot` (`format=ai`); on two timeouts use `evaluate` once.
3. Copy the screenshot and the read-back into the run folder and hash each with sha256.
4. Return the object of the contract.
5. Write `staging/run-<n>/run.json`, then `evidence.json`, then `results.json`.

## Blocked
"""

MODEL_RD = """# Staging driver contract

## Hard limits

The page's build text comes from the running deployment, never from a tracked file.

## The results file

The header takes `build_id` from `build.json`. Each run folder holds its own `run-<n>/run.json`.
"""


# Static, so pytest collection runs no git (a missing BASE object reads red in the test, never a collection error).
MUTANT_36_NAMES = ("base_docs", "no_alias_rule", "no_copy", "no_hard_limits", "top_level_run_json")


def mutant_36(name):
    """One named planted fault: (openclaw, readme)."""
    if name == "base_docs":
        return git_base_text("skills/pipeline/adapters/openclaw.md"), git_base_text("skills/pipeline/adapters/README.md")
    return {
        "top_level_run_json": (MODEL_OC, MODEL_RD + "\nIt writes `staging/run.json` too.\n"),
        "no_hard_limits": (MODEL_OC, sub(MODEL_RD, "The page's build text comes from the running deployment, never from a tracked file.\n", "")),
        "no_alias_rule": (sub(MODEL_OC, "A refused alias stops the run with `profile_refused <alias>`. ", ""), MODEL_RD),
        "no_copy": (sub(MODEL_OC, "Copy the screenshot", "Save the screenshot"), MODEL_RD),
    }[name]


def mutants_36():
    """Named planted faults: {name: (openclaw, readme)}."""
    return {n: mutant_36(n) for n in MUTANT_36_NAMES}


# C-SSK-01 known-bad diffs (fixture C-SSK-01.skill-text.json names them): a second added stage file, a pinned-script edit,
# a recording sealed inside BASE..BUILD (G3: recordings land after BUILD).
DIFF_MUTANTS = {
    "diff_second_file": ONE_ADD + "\nA\tplugins/truth-loop/skills/stage/stage.py",
    "diff_script_edit": ONE_ADD + "\nM\tplugins/truth-loop/skills/pipeline/scripts/qa_check.py",
    "diff_recording": ONE_ADD + "\nA\t" + RECORDINGS_DIR + "/good.json",
}
