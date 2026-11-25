"""Saved control runs in round mode: a lane's unmutated control run counts as a run, never as a missing fault.
Covers claims C-GLB-06 (the lane check of the review end) and C-GLB-09 (judge_runs_check.py) of
docs/specs/loop-glue-b-claims.md. Lane `controls`, beside test_judge_runs_check.py and test_loop_glue_b_child_end.py.

The bug. In round mode the equivalents judge saves each lane's control (the build with no fault planted) as
<lane>/<id>.patch, an EMPTY file, and <lane>/<id>.out, the run's output with its result line. judge_runs_check.py reads an
empty patch as no patch, so the control lands in out_only; the workflow then reads "N saved runs counted, N+1 reported
run" and "1 saved faults without a complete run", marks a lane with no real survivor unchecked, and blocks the handoff.
The first fix read EVERY blank patch beside a result line as a control, and a planted fault whose patch came out blank
(the change never applied: `f1.patch` empty beside `f1.out` `3 passed`) then read as a run, so a lane that ran nothing
read clean.

The fix these tests pin (the builder's job, not this file's):
  Script. A new list `controls` in each lane's value: the faults whose .patch is a regular file (lstat, never a link)
  that holds white space only (str.strip, as for every patch) or nothing, AND whose .out is a regular file with a result
  line, AND whose id is a CONTROL NAME: the ASCII word `control`, any case, with no ASCII letter or digit right before or
  after it (the start or end of the id, or any other character, `-`, `_` and `.` included, bounds it; sketch
  `(?<![A-Za-z0-9])control(?![A-Za-z0-9])`, searched in the whole id). A control leaves out_only; a blank patch beside a
  result line under any other id stays out_only (S13, S14); the other four lists keep their rules (a missing patch stays
  out_only; an empty patch with an .out that has no result line stays no_result; an empty patch with no usable .out lands
  in no list), whatever the id.
  Workflow. The lane check counts pairs + controls against the reported run count (the reason reads
  "${pairs + controls} saved runs counted, ${r} reported run") and does not count controls as missing; a count report
  whose lane has no `controls` key reads as zero controls.

Rows: the script rows (S01-S16) run `python3 -I <script> <dir>` on a folder built here, expected values written by hand
from the claim; the workflow rows (W01-W07) run the real child (truth-loop.workflow.js) in the round-mode stub of
test_loop_glue_b_child_end.py with a hand-written count answer; the end-to-end rows (E01, E02) run the REAL script on
two lanes and hand its printed report, unchanged, to the same child (E01: the S13 lane reads unchecked; E02: a saved
round's controls beside a complete fault read clean). JUDGE_RUNS_CHECK and TRUTH_CHILD_WORKFLOW point every row at
another text, as in the sibling files. S11 names `Control` and `control`: on a volume that folds case (the default macOS
one) they are one folder entry, so there the row expects the first one made (`Control`); the pair is proven where the
volume tells the cases apart.

Can say NO (R6, R18): FIX_SCRIPT and FIX_CHILD patch the two shipped texts the way the fix above reads (test-only, never
shipped, never the build); each row must hold on them. SCRIPT_MUTANTS and CHILD_MUTANTS each plant one wrong fix, and the
rows each names must read red on it; the name-rule mutants (name test dropped, name read as a substring, case-sensitive,
bounds of letters only, bounds of Unicode letters and digits, case-blind beyond ASCII (re.A dropped; S16: U+017F and
U+212A), `_` as gluing, the name filling the whole id, the name at
the start only, at the end only) each spoil one part of the control name; E2E_MUTANTS runs the composite on a spoiled
script. The first test of each group runs on the real files, so it reads red until the build.

Red on the first fix (every blank patch a control): the rows that need the name, S13, S14 and E01. S15, S16 and the rest hold
there by design. Not run here: the judge's real saved-runs folder, which lies outside the repo; S12 mirrors its shape.
"""
import functools
import json
import os
import re
import subprocess
import sys
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_truth_child_changes import need  # noqa: E402
from test_loop_glue_b_child_end import build_row, child_text, fresh, run_of  # noqa: E402

SCRIPT = os.environ.get("JUDGE_RUNS_CHECK") or os.path.join(HERE, "judge_runs_check.py")
RUN_TIMEOUT = 60
KEYS = {"pairs", "patch_only", "out_only", "no_result", "controls"}


# ---- the script rows ---------------------------------------------------------------------------------------------------
def lane(**lists):
    out = {k: [] for k in ("pairs", "patch_only", "out_only", "no_result", "controls")}
    out.update(lists)
    return out


# each row: (why, files, want) -- files: lane x's entries as name -> text, or ("link", text) = a symbolic link to a file
# of that text outside the folder, or ("dir",) = a folder; want: lane x's value, written by hand from the rules above.
SCRIPT_ROWS = {
    "S01-control-named-empty-patch-with-result-is-a-control": (
        "an empty patch beside an output with a result line, under a control name, is a control, not out_only",
        {"control-unmutated.patch": "", "control-unmutated.out": "1 passed in 0.1s\n"},
        lane(controls=["control-unmutated"])),
    "S02-controls-sit-beside-pairs-and-the-lone-kinds": (
        "pairs, a patch alone and a control keep to their own lists",
        {"p.patch": "@@ -1 +1 @@\n", "p.out": "2 passed\n", "q.patch": "@@ -1 +1 @@\n", "killrow-control.patch": "",
         "killrow-control.out": "3 passed\n"},
        lane(pairs=["p"], patch_only=["q"], controls=["killrow-control"])),
    "S03-white-space-only-patch-is-a-control": (
        "a patch of spaces, tabs and newlines holds nothing: a control (under a control name)",
        {"control-w.patch": "  \n\t\r\n", "control-w.out": "1 failed\n"},
        lane(controls=["control-w"])),
    "S04-unicode-white-space-patch-is-a-control": (
        "str.strip also strips \\v, \\f and U+00A0, as for every other patch; `_` bounds the word",
        {"control_u.patch": "\v\f \n", "control_u.out": "error: 1\n"},
        lane(controls=["control_u"])),
    "S05-missing-patch-stays-out-only": (
        "an output with a result line and NO patch file is not a control, whatever its name: out_only",
        {"control-m.out": "1 passed\n"},
        lane(out_only=["control-m"])),
    "S06-empty-patch-without-result-stays-no-result": (
        "an empty patch beside an output with no result line stays no_result, whatever its name",
        {"control-n.patch": "", "control-n.out": "collected 3 items\n"},
        lane(no_result=["control-n"])),
    "S07-empty-patch-with-blank-or-no-output-is-in-no-list": (
        "an empty patch beside a blank output, or beside no output, is in no list, whatever its name",
        {"control-b.patch": "", "control-b.out": " \n", "control-z.patch": ""},
        lane()),
    "S08-linked-empty-patch-is-not-a-control": (
        "a symbolic link as the patch reads as no patch (lstat), even when the link points at an empty file",
        {"control-l.patch": ("link", ""), "control-l.out": "1 failed\n"},
        lane(out_only=["control-l"])),
    "S09-patch-folder-is-not-a-control": (
        "a folder named like the patch is no file: out_only",
        {"control-d.patch": ("dir",), "control-d.out": "1 passed\n"},
        lane(out_only=["control-d"])),
    "S10-non-blank-patch-is-a-pair-not-a-control": (
        "a patch with text beside a result is a pair, whatever its size or its name",
        {"control-r.patch": "x", "control-r.out": "1 passed\n"},
        lane(pairs=["control-r"])),
    "S11-control-ids-sort-by-code-point-without-repeats": (
        "ids come in code-point order; a fault with both files is listed once",
        {"a.control.patch": "", "a.control.out": "1 passed\n", "a-control.patch": "", "a-control.out": "1 passed\n",
         "Control.patch": "", "Control.out": "1 passed\n", "control.patch": "", "control.out": "1 passed\n"},
        lane(controls=["Control", "a-control", "a.control", "control"])),
    "S12-the-shape-of-a-saved-round": (
        "two controls (named like the real round's) beside four pairs: no out_only, every list once",
        {"control-unmutated.patch": "", "control-unmutated.out": "====== 1 passed in 0.02s ======\n",
         "killrow-control.patch": "", "killrow-control.out": "====== 2 passed in 0.03s ======\n",
         "f1.patch": "@@\n", "f1.out": "1 failed, 1 passed\n", "f2.patch": "@@\n", "f2.out": "1 failed\n",
         "f3.patch": "@@\n", "f3.out": "1 failed\n", "f4.patch": "@@\n", "f4.out": "1 failed\n"},
        lane(pairs=["f1", "f2", "f3", "f4"], controls=["control-unmutated", "killrow-control"])),
    "S13-a-planted-fault-with-a-blank-patch-is-out-only": (
        "a planted fault whose patch came out blank (f1: 0 bytes; j: spaces and a newline) is no control: out_only",
        {"f1.patch": "", "f1.out": "3 passed\n", "j.patch": "  \n", "j.out": "2 passed\n"},
        lane(out_only=["f1", "j"])),
    "S14-names-that-only-hold-the-letters-are-no-control": (
        "a name with the letters of the word glued to a letter or digit is no control name: out_only",
        {f"{n}.{s}": ("" if s == "patch" else "1 passed\n")
         for n in ("uncontrolled", "controller", "controls", "control2", "2control", "xcontrol") for s in ("patch", "out")},
        lane(out_only=["2control", "control2", "controller", "controls", "uncontrolled", "xcontrol"])),
    "S15-names-that-hold-the-word-are-controls": (
        "case, `_`, `.`, `-` and a letter outside ASCII leave the word bounded: each a control, in code-point order",
        {f"{n}.{s}": ("" if s == "patch" else "1 passed\n")
         for n in ("CONTROL", "Control_2", "a.control.b", "control.v2", "x-control", "control\u00e9")
         for s in ("patch", "out")},
        lane(controls=["CONTROL", "Control_2", "a.control.b", "control.v2", "control\u00e9", "x-control"])),
    "S16-letters-that-only-case-fold-to-ascii-leave-the-word-bounded": (
        "U+017F (long s) and U+212A (Kelvin sign) fold to s and k in a Unicode-aware case-blind match, but they are no ASCII "
        "letter: beside the word each leaves it bounded, so each name is a control, in code-point order",
        {f"{n}.{s}": ("" if s == "patch" else "1 passed\n")
         for n in ("\u017fcontrol", "control\u017f", "\u212acontrol", "control\u212a") for s in ("patch", "out")},
        lane(controls=["control\u017f", "control\u212a", "\u017fcontrol", "\u212acontrol"])),
}


def build_lane(root, files, lane_name="x"):
    os.makedirs(os.path.join(root, lane_name))
    outside = os.path.join(root, "outside")
    os.makedirs(outside, exist_ok=True)
    for name, spec in files.items():
        path = os.path.join(root, lane_name, name)
        if isinstance(spec, tuple) and spec[0] == "dir":
            os.makedirs(path)
        elif isinstance(spec, tuple) and spec[0] == "link":
            target = os.path.join(outside, name)
            with open(target, "w", encoding="utf-8", newline="") as f:
                f.write(spec[1])
            os.symlink(target, path)
        else:
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(spec)


def folded_ids(files, root):
    """Ids whose files cannot exist beside an earlier id of the same letters in another case, on a file system that
    folds case (the default macOS volume): S11's `Control` and `control` are one folder entry there, so the row
    expects the first one made and the case-distinct pair is proven only where the volume tells the cases apart."""
    probe = os.path.join(root, "Case.probe")
    with open(probe, "w") as f:
        f.write("")
    folds = os.path.exists(os.path.join(root, "case.probe"))
    os.remove(probe)
    if not folds:
        return set()
    seen, skipped = set(), set()
    for n in files:
        if n.lower() in seen:
            skipped.add(n.rsplit(".", 1)[0])
        seen.add(n.lower())
    return skipped


def script_problems(name, script, tmp):
    why, files, want = SCRIPT_ROWS[name]
    root = tempfile.mkdtemp(prefix=name[:3] + "-", dir=str(tmp))
    skipped = folded_ids(files, root)
    if skipped:
        want = {k: [i for i in v if i not in skipped] for k, v in want.items()}
    folder = os.path.join(root, "runs")
    os.makedirs(folder)
    build_lane(folder, files)
    cwd = tempfile.mkdtemp(prefix="cwd-", dir=root)
    p = subprocess.run([need("python3"), "-I", script, folder], cwd=cwd, capture_output=True, text=True,
                       timeout=RUN_TIMEOUT)
    problems = []
    if p.returncode != 0:
        return [f"{name}: exit {p.returncode}, stderr {p.stderr[-300:]!r}"]
    try:
        got = json.loads(p.stdout)
    except ValueError:
        return [f"{name}: stdout is no JSON: {p.stdout[:300]!r}"]
    value = got.get("lanes", {}).get("x") if isinstance(got, dict) else None
    if not isinstance(value, dict):
        return [f"{name}: no lane x in {p.stdout[:300]!r}"]
    if set(value) != KEYS:
        problems.append(f"{name}: lane x holds keys {sorted(value)}, want {sorted(KEYS)} (no `controls` list)")
    if value != want:
        problems.append(f"{name}: lane x is {value}, want {want} ({why})")
    return problems


# ---- the workflow rows -------------------------------------------------------------------------------------------------
ROUND = {"judge_round": 2, "judge_cap": 3, "judge_base_sha": "abc1234", "kill_sha": "def5678",
         "judge_runs_dir": "@OUT@/runs"}


def cov(a, b):
    return [{"lane": "lane-a", "planted": a, "run": a, "unrun": 0, "why": ""},
            {"lane": "lane-b", "planted": b, "run": b, "unrun": 0, "why": ""}]


def count(a, b=None):
    """The relay's answer: the script's JSON for lane-a (dict a) and lane-b (dict b, default two pairs), as one line."""
    b = {"pairs": ["g1", "g2"], "patch_only": [], "out_only": [], "no_result": []} if b is None else b
    lanes = {"lane-a": a, "lane-b": b}
    return {"ok": True, "exit": 0, "report": json.dumps({"ok": True, "lanes": lanes}, separators=(",", ":")) + "\n"}


def side(pairs, controls=None, **more):
    out = {"pairs": pairs, "patch_only": [], "out_only": [], "no_result": []}
    out.update(more)
    if controls is not None:
        out["controls"] = controls
    return out


# each row: (why, coverage, relay answer, reasons wanted for lane-a: None = the lane reads clean; a list = regexes that must
# each match one reason of lane-a's survivor, and the reason list must hold no other reason; lane-b always reads clean)
WORKFLOW_ROWS = {
    "W01-pairs-plus-controls-equal-the-reported-run": (
        "judge ran 3 (1 fault + the 2 controls of rings): 1 pair + 2 controls = 3, so the lane is clean",
        cov(3, 2), count(side(["f1"], ["control-unmutated", "killrow-control"])), None),
    "W02-a-lane-of-controls-only-is-clean": (
        "nothing planted but one control run: 0 pairs + 1 control = 1 run, clean",
        cov(1, 2), count(side([], ["control-unmutated"])), None),
    "W03-controls-do-not-hide-a-real-gap": (
        "judge ran 4, the folder holds 1 pair + 2 controls: 3 counted against 4 reported is a gap",
        cov(4, 2), count(side(["f1"], ["c1", "c2"])), [r"^3 saved runs counted, 4 reported run$"]),
    "W04-controls-beyond-the-reported-run-show": (
        "judge reports 3 run, the folder holds 3 pairs + 1 control: 4 counted against 3 is a mismatch",
        cov(3, 2), count(side(["f1", "f2", "f3"], ["c1"])), [r"^4 saved runs counted, 3 reported run$"]),
    "W05-controls-are-not-counted-as-missing": (
        "a lone out_only fault still reads missing, a control beside it does not; the sum 2 + 1 = 3 matches",
        cov(3, 2), count(side(["f1", "f2"], ["c1"], out_only=["x1"])), [r"^1 saved faults without a complete run$"]),
    "W06-a-report-without-a-controls-list-reads-as-no-controls": (
        "a count with no `controls` key (the four lists of today) is read as zero controls: the lane is clean",
        cov(3, 2), count(side(["f1", "f2", "f3"])), None),
    "W07-pairs-alone-below-the-run-still-show": (
        "no controls and 1 pair against 3 reported run: the gap shows as before",
        cov(3, 2), count(side(["f1"], [])), [r"^1 saved runs counted, 3 reported run$"]),
}


def workflow_problems(name, text, tmp):
    why, coverage, relay, want = WORKFLOW_ROWS[name]
    return lane_check_problems(name, why, coverage, relay, want, text, tmp)


def lane_check_problems(name, why, coverage, relay, want, text, tmp):
    setup = {"lanes": ["lane-a", "lane-b"], "round": ROUND, "checked": 3, "survivors": [], "equivalent": [],
             "summary": "stub", "coverage": coverage, "relay": relay}
    work, repo, out = fresh(tmp, name[:3])
    row, _, _ = build_row("C-GLB-06", setup, {}, "plain", work, repo, out, "real")
    run = run_of(os.path.join(work, "build"), text, row)
    handoffs = len(run.labelled("handoff"))
    if want is None:
        problems = []
        if run.threw is not None:
            problems.append(f"{name}: a throw while the lane should read clean ({why}): {str(run.threw)[:400]!r}")
        if handoffs != 1:
            problems.append(f"{name}: {handoffs} handoff calls (one wanted: the review ends clean)")
        return problems
    if run.threw is None or not isinstance(run.threw, str):
        return [f"{name}: no throw while lane-a has a gap ({why})"]
    m = re.search(r"lane lane-a unchecked: (.*?): the judge must run", run.threw)
    if not m:
        return [f"{name}: the throw names no lane-a survivor ({why}): {run.threw[:400]!r}"]
    reasons = m.group(1).split("; ")
    problems = []
    if len(reasons) != len(want) or not all(re.search(w, r) for w, r in zip(want, reasons)):
        problems.append(f"{name}: lane-a reasons {reasons}, want {want} ({why})")
    if "lane lane-b unchecked" in run.threw:
        problems.append(f"{name}: lane-b reads unchecked: {run.threw[:400]!r}")
    if handoffs:
        problems.append(f"{name}: {handoffs} handoff call(s) beside a gap")
    return problems


# ---- the end-to-end rows: the script's own printed report, read by the lane check ------------------------------------
# each row: (why, lane-a's files, coverage, reasons wanted for lane-a: None = clean, else regexes as in WORKFLOW_ROWS).
# Lane-b holds two complete pairs (g1, g2), reported run 2, in every row. The relay answer is the script's REAL stdout.
E2E_ROWS = {
    "E01-a-planted-fault-with-a-blank-patch-reads-the-lane-unchecked": (
        "S13 end to end: f1 (0 bytes) and j (spaces and a newline) each beside a result line are out_only, so the lane "
        "check counts no run and two missing faults (C-GLB-06 r8) and lane-a reads unchecked, as in W05",
        {"f1.patch": "", "f1.out": "3 passed\n", "j.patch": "  \n", "j.out": "2 passed\n"}, cov(2, 2),
        [r"^0 saved runs counted, 2 reported run$", r"^2 saved faults without a complete run$"]),
    "E02-control-runs-beside-a-complete-fault-read-the-lane-clean": (
        "S12 end to end: one complete fault and the two controls of a saved round (3 runs reported) read clean",
        {"control-unmutated.patch": "", "control-unmutated.out": "1 passed\n", "killrow-control.patch": "",
         "killrow-control.out": "2 passed\n", "f1.patch": "@@\n", "f1.out": "1 failed\n"}, cov(3, 2), None),
}
LANE_B = {"g1.patch": "@@\n", "g1.out": "1 passed\n", "g2.patch": "@@\n", "g2.out": "1 passed\n"}


def e2e_problems(name, script, child, tmp):
    why, files, coverage, want = E2E_ROWS[name]
    root = tempfile.mkdtemp(prefix=name[:3] + "-", dir=str(tmp))
    folder = os.path.join(root, "runs")
    os.makedirs(folder)
    build_lane(folder, files, "lane-a")
    build_lane(folder, LANE_B, "lane-b")
    cwd = tempfile.mkdtemp(prefix="cwd-", dir=root)
    p = subprocess.run([need("python3"), "-I", script, folder], cwd=cwd, capture_output=True, text=True,
                       timeout=RUN_TIMEOUT)
    if p.returncode != 0:
        return [f"{name}: the script exits {p.returncode}, stderr {p.stderr[-300:]!r}"]
    relay = {"ok": True, "exit": 0, "report": p.stdout}  # the script's printed report, unchanged
    return lane_check_problems(name, why, coverage, relay, want, child, tmp)


# ---- the sample fix and the wrong fixes (R6, R18) ----------------------------------------------------------------------
def replace_once(text, old, new):
    assert text.count(old) == 1, f"the anchor must occur exactly once: {old!r}"
    return text.replace(old, new)


BASE_COMMIT = "2606be8"  # the tree these rows were written against: no `controls` anywhere


@functools.lru_cache(maxsize=None)
def base_file(name):
    """A shipped text as it stood at BASE_COMMIT (git show): the sample and the wrong fixes are cut from it, so they keep
    their meaning after the build changes the shipped file."""
    p = subprocess.run([need("git"), "-C", HERE, "show", f"{BASE_COMMIT}:./{name}"], capture_output=True, timeout=RUN_TIMEOUT)
    assert p.returncode == 0, f"git show {BASE_COMMIT}:{name}: exit {p.returncode}: {p.stderr[-300:]!r}"
    return p.stdout.decode("utf-8")


def shipped_script_today():
    return base_file("judge_runs_check.py")


def child_text_today():
    return base_file("truth-loop.workflow.js")


# C-GLB-09's control name: the ASCII word `control`, any case, no ASCII letter or digit right before or after it.
NAME_RE = r"(?<![A-Za-z0-9])control(?![A-Za-z0-9])"
NAME_TEST = f're.search(r"{NAME_RE}", fault, re.I | re.A)'


def fix_script(text):
    text = replace_once(text, 'LISTS = ("pairs", "patch_only", "out_only", "no_result")',
                        'LISTS = ("pairs", "patch_only", "out_only", "no_result", "controls")')
    return replace_once(text, "        elif has_result:\n            lists[\"out_only\"].append(fault)\n",
                        f"        elif has_result and patch is not None and {NAME_TEST}:\n"
                        "            lists[\"controls\"].append(fault)\n"
                        "        elif has_result:\n            lists[\"out_only\"].append(fault)\n")


SCRIPT_MUTANTS = {  # name -> (text -> text, rows that must read red on it)
    "control-for-a-missing-patch-too": (
        lambda t: replace_once(fix_script(t), "has_result and patch is not None", "has_result"),
        ["S05-missing-patch-stays-out-only"]),
    "control-kept-in-out-only-as-well": (
        lambda t: replace_once(fix_script(t), "            lists[\"controls\"].append(fault)\n",
                               "            lists[\"controls\"].append(fault)\n            lists[\"out_only\"].append(fault)\n"),
        ["S01-control-named-empty-patch-with-result-is-a-control"]),
    "link-followed": (
        lambda t: replace_once(replace_once(fix_script(t), "        patch = text_of(os.path.join(path, fault + \".patch\"))\n",
                                            "        pp = os.path.join(path, fault + \".patch\")\n"
                                            "        patch = open(pp).read() if os.path.isfile(pp) else None\n"),
                               "has_patch = patch is not None and patch.strip() != \"\"",
                               "has_patch = patch is not None and patch.strip() != \"\""),
        ["S08-linked-empty-patch-is-not-a-control"]),
    "only-zero-bytes-count-as-empty": (
        lambda t: replace_once(fix_script(t), "elif has_result and patch is not None and",
                               "elif has_result and patch == \"\" and"),
        ["S03-white-space-only-patch-is-a-control", "S04-unicode-white-space-patch-is-a-control"]),
    "control-kept-without-the-pairs-rule": (
        lambda t: replace_once(fix_script(t), "        if has_patch and has_result:", "        if has_result and patch is not None:\n"
                               "            lists[\"controls\"].append(fault)\n        elif has_patch and has_result:"),
        ["S10-non-blank-patch-is-a-pair-not-a-control", "S02-controls-sit-beside-pairs-and-the-lone-kinds"]),
    "result-line-not-needed": (
        lambda t: replace_once(replace_once(fix_script(t), "        elif has_run and not has_result:\n            lists[\"no_result\"].append(fault)\n",
                                            "        elif patch is not None and not has_patch and has_run:\n"
                                            "            lists[\"controls\"].append(fault)\n"
                                            "        elif has_run and not has_result:\n            lists[\"no_result\"].append(fault)\n"),
                               "            lists[\"controls\"].append(fault)\n        elif has_run and not has_result",
                               "            lists[\"controls\"].append(fault)\n        elif has_run and not has_result"),
        ["S06-empty-patch-without-result-stays-no-result"]),
    # the name rule (C-GLB-09's control name); each swaps one part of NAME_TEST or NAME_RE in the sample fix
    "name-test-dropped": (
        lambda t: replace_once(fix_script(t), "patch is not None and " + NAME_TEST + ":", "patch is not None:"),
        ["S13-a-planted-fault-with-a-blank-patch-is-out-only", "S14-names-that-only-hold-the-letters-are-no-control"]),
    "name-found-as-a-substring": (
        lambda t: replace_once(fix_script(t), NAME_RE, "control"),
        ["S14-names-that-only-hold-the-letters-are-no-control"]),
    "name-case-sensitive": (
        lambda t: replace_once(fix_script(t), "fault, re.I | re.A)", "fault, re.A)"),
        ["S15-names-that-hold-the-word-are-controls", "S11-control-ids-sort-by-code-point-without-repeats"]),
    "name-bound-by-letters-only": (
        lambda t: replace_once(fix_script(t), NAME_RE, r"(?<![A-Za-z])control(?![A-Za-z])"),
        ["S14-names-that-only-hold-the-letters-are-no-control"]),
    "name-bound-by-unicode-letters-and-digits": (
        lambda t: replace_once(fix_script(t), NAME_RE, r"(?<![^\W_])control(?![^\W_])").replace("fault, re.I | re.A)",
                                                                                          "fault, re.I)"),
        ["S15-names-that-hold-the-word-are-controls"]),
    "name-case-blind-beyond-ascii": (  # re.A dropped: U+017F and U+212A fold into [A-Za-z0-9] and glue to the word
        lambda t: replace_once(fix_script(t), "fault, re.I | re.A)", "fault, re.I)"),
        ["S16-letters-that-only-case-fold-to-ascii-leave-the-word-bounded"]),
    "name-bound-with-underscore-gluing": (
        lambda t: replace_once(fix_script(t), NAME_RE, r"(?<![A-Za-z0-9_])control(?![A-Za-z0-9_])"),
        ["S04-unicode-white-space-patch-is-a-control", "S15-names-that-hold-the-word-are-controls"]),
    "name-must-fill-the-id": (
        lambda t: replace_once(fix_script(t), "re.search(", "re.fullmatch("),
        ["S01-control-named-empty-patch-with-result-is-a-control", "S12-the-shape-of-a-saved-round"]),
    "name-tested-at-the-start-only": (
        lambda t: replace_once(fix_script(t), 're.search(r"' + NAME_RE, 're.search(r"^' + NAME_RE),
        ["S02-controls-sit-beside-pairs-and-the-lone-kinds", "S12-the-shape-of-a-saved-round",
         "S15-names-that-hold-the-word-are-controls"]),
    "name-tested-at-the-end-only": (
        lambda t: replace_once(fix_script(t), NAME_RE + '", fault', NAME_RE + '$", fault'),
        ["S01-control-named-empty-patch-with-result-is-a-control", "S15-names-that-hold-the-word-are-controls"]),
}

# the end-to-end rows run on the real child with a script the mutant spoils: the composite must read the lane unchecked
E2E_MUTANTS = {  # script mutant -> end-to-end rows that must read red on it
    "name-test-dropped": ["E01-a-planted-fault-with-a-blank-patch-reads-the-lane-unchecked"],
    "name-must-fill-the-id": ["E02-control-runs-beside-a-complete-fault-read-the-lane-clean"],
    "control-kept-in-out-only-as-well": ["E02-control-runs-beside-a-complete-fault-read-the-lane-clean"],
}

PAIRS_LINE = "const pairs = lane ? lane.pairs.length : 0"
WITH_CONTROLS = "const pairs = lane ? lane.pairs.length + (Array.isArray(lane.controls) ? lane.controls.length : 0) : 0"
MISSING_LINE = "const missing = lane ? lane.patch_only.length + lane.out_only.length + lane.no_result.length : 0"


def fix_child(text):
    return replace_once(text, PAIRS_LINE, WITH_CONTROLS)


CHILD_MUTANTS = {
    "controls-counted-as-missing": (
        lambda t: replace_once(replace_once(t, PAIRS_LINE, "const pairs = lane ? lane.pairs.length : 0"), MISSING_LINE,
                               MISSING_LINE.replace("lane.no_result.length", "lane.no_result.length + (Array.isArray(lane.controls) ? lane.controls.length : 0)")),
        ["W01-pairs-plus-controls-equal-the-reported-run", "W02-a-lane-of-controls-only-is-clean"]),
    "controls-ignored": (
        lambda t: t,
        ["W01-pairs-plus-controls-equal-the-reported-run", "W02-a-lane-of-controls-only-is-clean"]),
    "controls-accepted-without-a-sum": (
        lambda t: replace_once(fix_child(t), "pairs !== r) why.push", "pairs < r) why.push"),
        ["W04-controls-beyond-the-reported-run-show"]),
    "controls-waive-the-count": (
        lambda t: replace_once(fix_child(t), "pairs !== r) why.push",
                               "pairs !== r && !(lane && Array.isArray(lane.controls) && lane.controls.length)) why.push"),
        ["W03-controls-do-not-hide-a-real-gap", "W04-controls-beyond-the-reported-run-show"]),
    "controls-hide-missing-faults": (
        lambda t: replace_once(fix_child(t), "if (missing > 0) why.push",
                               "if (missing > 0 && !(lane && Array.isArray(lane.controls) && lane.controls.length)) why.push"),
        ["W05-controls-are-not-counted-as-missing"]),
    "missing-controls-key-unreadable": (
        lambda t: replace_once(fix_child(t), "const pairs = lane ? lane.pairs.length + (Array.isArray(lane.controls) ? lane.controls.length : 0) : 0",
                               "const pairs = lane ? lane.pairs.length + lane.controls.length : 0"),
        ["W06-a-report-without-a-controls-list-reads-as-no-controls"]),
}


def write_text(tmp, name, text):
    path = os.path.join(str(tmp), name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


# ---- the tests ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", sorted(SCRIPT_ROWS))
def test_C_GLB_09_the_script_reports_a_blank_patch_with_a_result_under_a_control_name_as_a_control(name, tmp_path):
    problems = script_problems(name, SCRIPT, tmp_path)
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("name", sorted(SCRIPT_ROWS))
def test_C_GLB_09_every_script_row_holds_on_the_sample_fix(name, tmp_path):
    sample = write_text(tmp_path, "sample/judge_runs_check.py", fix_script(shipped_script_today()))
    problems = script_problems(name, sample, tmp_path)
    assert not problems, "the sample fix reads red on the row: " + "\n".join(problems)


@pytest.mark.parametrize("mutant", sorted(SCRIPT_MUTANTS))
def test_C_GLB_09_a_wrong_fix_turns_its_script_rows_red(mutant, tmp_path):
    make, rows = SCRIPT_MUTANTS[mutant]
    path = write_text(tmp_path, f"mutant/{mutant}/judge_runs_check.py", make(shipped_script_today()))
    for name in rows:
        assert script_problems(name, path, tmp_path), f"mutant {mutant} stays green on {name}: the row cannot say NO"


@pytest.mark.parametrize("name", sorted(WORKFLOW_ROWS))
def test_C_GLB_06_the_lane_check_counts_pairs_and_controls_against_the_reported_run(name, tmp_path):
    problems = workflow_problems(name, child_text(), tmp_path)
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("name", sorted(WORKFLOW_ROWS))
def test_C_GLB_06_every_workflow_row_holds_on_the_sample_fix(name, tmp_path):
    problems = workflow_problems(name, fix_child(child_text_today()), tmp_path)
    assert not problems, "the sample fix reads red on the row: " + "\n".join(problems)


@pytest.mark.parametrize("mutant", sorted(CHILD_MUTANTS))
def test_C_GLB_06_a_wrong_fix_turns_its_workflow_rows_red(mutant, tmp_path):
    make, rows = CHILD_MUTANTS[mutant]
    for name in rows:
        assert workflow_problems(name, make(child_text_today()), tmp_path), \
            f"mutant {mutant} stays green on {name}: the row cannot say NO"


@pytest.mark.parametrize("name", sorted(E2E_ROWS))
def test_C_GLB_06_the_real_script_report_read_by_the_real_lane_check(name, tmp_path):
    """@claim C-GLB-09, C-GLB-06 (S13, S12): the script's own printed report, fed to the lane check unchanged."""
    problems = e2e_problems(name, SCRIPT, child_text(), tmp_path)
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("name", sorted(E2E_ROWS))
def test_C_GLB_06_every_end_to_end_row_holds_on_the_sample_fixes(name, tmp_path):
    sample = write_text(tmp_path, "sample/judge_runs_check.py", fix_script(shipped_script_today()))
    problems = e2e_problems(name, sample, fix_child(child_text_today()), tmp_path)
    assert not problems, "the sample fixes read red on the row: " + "\n".join(problems)


@pytest.mark.parametrize("mutant", sorted(E2E_MUTANTS))
def test_C_GLB_06_a_wrong_script_turns_its_end_to_end_rows_red(mutant, tmp_path):
    path = write_text(tmp_path, f"mutant/{mutant}/judge_runs_check.py", SCRIPT_MUTANTS[mutant][0](shipped_script_today()))
    for name in E2E_MUTANTS[mutant]:
        assert e2e_problems(name, path, fix_child(child_text_today()), tmp_path), \
            f"mutant {mutant} stays green on {name}: the row cannot say NO"
