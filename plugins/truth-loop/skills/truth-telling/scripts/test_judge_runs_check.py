r"""Loop glue slice B, lane `runs-check`: claims C-GLB-09 and C-GLB-10 of docs/specs/loop-glue-b-claims.md (sections 0,
1, 5 and 6), the new counting script skills/truth-telling/scripts/judge_runs_check.py <dir> (design E-GLUEB-06).

C-GLB-09. Run as `python3 -I judge_runs_check.py <dir>` on a folder that holds a lane, the script exits 0 and its whole
stdout is one line holding one JSON object {"ok": true, "lanes": {...}}: one key per lane (a direct entry of <dir> that
lstat reads as a folder, its name not starting with "."), in code-point order; each lane's value holds exactly five
keys, pairs, patch_only, out_only, no_result and controls (no key order is pinned), each a list of fault ids in
code-point order without repeats. A fault
id is the name of a direct entry of the lane that ends .patch or .out, that suffix cut (an empty id, or one that starts
with ".", is ignored). P: <id>.patch is a regular file (lstat) the script can read whose text (UTF-8 with replacement)
is not blank (str.strip); O: the same for <id>.out; Rl: O, and the .out text holds a result line (a count >= 1 of ASCII
digits next to one of twelve outcome words, any case, as `N W`, `W: N` or `W=N`, or `W N`, neither glued to a letter, a
digit or _ on its outer side). pairs = P and Rl; no_result = O without Rl; patch_only = P without O; controls = Rl
whose <id>.patch is a regular file (lstat) with blank text (a file of 0 bytes included: an unmutated control run) and
whose id is a control name (the ASCII word `control`, any case, no ASCII letter or digit right before or after it;
the rows of the name rule live in test_loop_glue_b_controls.py); out_only = Rl with no non-blank patch that is no
control, so a blank patch under an id that is no control name (`j`, `w1`) reads out_only. Rows 09a-09x (09d, 09f and
09w read out_only for their blank patches, `j` and `w1` being no control names; 09m's empty lane holds five empty
lists, the doc's superseded-text table). Row 09g adds two lines the doc's sketch can hide: `0 failed, 2 passed` (missed by a build
that reads the first match alone) and `0 failed 2` (missed by one that checks each match of a non-overlapping scan, as
the zero count uses up the word); each holds a count >= 1 next to a word, so each makes a pair. Rows 09p-09x close
what the first fifteen leave open: an id with neither file lands in no list (09p); a file the script cannot read
counts as absent (09q); a folder named like a file is no file (09r); ids and lane names sort by code point, never by
file name, case-blind or natural order (09s, 09t); each outer-side guard and each separator rule, by side and form
(09u, 09v); what blank means and how bytes decode (09w); an id cut by its suffix alone (09x).

C-GLB-10. (a) no argument or more than one, (b) <dir> missing, not a folder or not readable, (c) <dir> with no lane,
(d) a lane folder it cannot list: exit 2 and one stdout line {"ok": false, "error": "<token>: <detail>"} with the tokens
usage, no_dir, no_lane and unreadable_lane; no other exit code on these rows, no `Traceback`. (e) Exit 0 leaves stderr
empty. (f) It only reads: every path under the tree, the cwd and HOME keeps its type, size, mode, mtime and bytes, and
no path appears. (g) Two runs, and runs from two cwds, print the same bytes. (h) Its text imports only standard-library
modules, names no process starter and calls no write. (i) Its lines hold no run data (slice A's classes (a) to (e),
read with the C-GLB-<digits> family and this doc's own name as the two exceptions), and the agnostic check exits 0;
a shebang line reads as a machine path, so the script has none. Rows 10a-10q: 10p reads every 09 row that exits 0
for an empty stderr and one stdout line, 10q runs each refusal row twice, from two cwds, for the same bytes.

How (h) and (i) read, by the doc's letter: a name of (h) counts anywhere in the text, a comment or docstring included
(a docstring that says "never starts a subprocess" reads red; `pty` stands as a whole word, so `empty` does not); a
dotted name needs no word character or dot before it (`os.exec` reads `os.execv`, `pos.replace(` is no `os.replace`);
`.write(` reads `sys.stdout.write(` too, so the script prints with print(); an `open(` (builtin, io, codecs, os.fdopen
or a method) whose mode the text does not spell (a variable, a ** or * argument) reads red, failing closed, as does an
`__import__` or `importlib.import_module` of a name the text does not spell. Slice A's root rule reads a shebang line
(`#!` and the env program under the usr root) as a machine path, class (d), so (i) bars a shebang: the script runs as
`python3 -I <script>` (the run-data case `shebang` below).

Oracles (R17): the folder each row builds and the value hand-written beside it (ROWS09 and ROWS10 below), from section
1's rules, never from a script's output; the doc's own words (the outcome words, the five lists, the tokens, the (h)
names), each pinned against the doc's text (doc_problems), and in each 09 row the doc's ticks and named lists pinned
against the row's setup and expect; slice A's class readers, doc readers and agnostic check, imported from
test_loop_glue_static.py (never copied). The rows run the script beside this file; JUDGE_RUNS_CHECK points them at a
scratch copy (the mutation sweep). Each run: `python3 -I <script> <args>`, cwd and HOME fresh temp folders (TMPDIR =
HOME, so a temp file shows in the HOME snapshot), 60 s; a timeout reads red, never a retry (R13); python3 or git absent
reads red, never a skip (R1).

Can say NO (R6, R18): fixtures/known-bad/C-GLB-09.runs-check.json and C-GLB-10.runs-check.json hold every row of the doc
(ROWS09 and ROWS10 are the rows-listed guard, R10: a row the doc names that the descriptor lacks, or a descriptor row
the doc does not name, reads red) with why, setup, expect and today; each descriptor mirrors this file's setup and
expect and never sets them. They also hold the mutants: each plants one fault in SAMPLE, a reference script written here
from section 1 (test-only, never shipped, never the build, written only to temp folders), and the fault must turn each
named row red for exactly its named reason (the whole observation equals the mutant's expect), while a row the doc says
cannot tell stays green; the null target (no script at all) turns every row red; the null oracle (an expected id moved
to another list, an expected token perturbed) turns its row red. DOC_MUTANTS lists the doc's mutants (the same guard).
Then the first named row runs on the real script: red today by design.

The meta layer (R18 on this file): the output judge, the refusal judge, the tree snapshot, the text rules, the run-data
reader, the doc pins, the descriptor check and the mutant runner each get known-bad cases of their own and must say NO
for the named reason, beside controls that must stay quiet (lookalike names such as `empty` and `pos.replace(`, a read
mode, this doc's own name, an own-family id).

The sweep (R18 on the build half) ran offline, with its script outside the repo: each of the 81 edit mutants of the two
descriptors (58 and 23) planted in a scratch copy of SAMPLE, the named rows run on it as the real-script half runs
them (SCRIPT set to the copy). All 81 turn every row they name red, and a row a mutant lists as same stays green
(several mutants turn more rows red: an indented JSON line turns every 09 row red, and 10k, 10l, 10m and 10p, as well
as 10i). write_samples(folder) writes the sample out; run this file with JUDGE_RUNS_CHECK=<folder>/judge_runs_check.py
and every test reads green.

Red today: judge_runs_check.py does not exist; `python3` exits 2 with "can't open file" and prints no JSON line, so
every row test and every mutant test reads red on its last half (126 ids: 24 + 17 rows, 60 + 25 mutants). Green today,
by design: the meta tests and the two descriptor-and-doc guards (207 ids). None of them runs the real script; each
guards this file's own oracle and helpers, and its NO is shown by its own fed cases.

Not caught here (the doc's residuals and this file's limits): a judge that writes fake patch and output files (R1); a
reused runs folder (R2); a runner that prints no count reads no_result (R5); a write outside the tree, the cwd and HOME;
an aliased open, a write through os.open flags or a dynamic name in (h) (the text rules are a proxy, T4, beside the
snapshot, E1); on a file system whose listing comes back in code-point order (HFS+, NTFS) the 09i listing-order mutant
is equivalent and its test says so; a lane order the listing gives can match code-point order (this machine's listing
gives lane-a before lane-b), so the 09j mutant plants a fixed reverse order.
"""
import ast
import contextlib
import copy
import fnmatch
import functools
import json
import os
import re
import stat
import subprocess
import sys
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_truth_child_changes import FIXTURES, NODE_TIMEOUT, PLUGIN, apply_edits, need, short  # noqa: E402
from test_loop_glue_static import (  # noqa: E402  explicit names: slice A's class and doc readers, agnostic run
    CLASS_A, NAME_GLOBS, ROOTS, agnostic_problems, doc_para, doc_span, line_hits, live_agnostic, refused, root, ticks,
    tracked_files)

C09, C10 = "C-GLB-09", "C-GLB-10"
LANE = "runs-check"
DOC_REL = "docs/specs/loop-glue-b-claims.md"
DOC = os.path.join(PLUGIN, DOC_REL)
OWN_DOC = os.path.basename(DOC_REL)  # (i): this doc's own name, in place of slice A's, is the one (e) exception
OWN_FAMILY = re.compile(r"C-GLB-[0-9]+")  # (i): the family that (a) spares, in place of slice A's
SCRIPT_NAME = "judge_runs_check.py"
SCRIPT = os.environ.get("JUDGE_RUNS_CHECK") or os.path.join(HERE, SCRIPT_NAME)
RUN_TIMEOUT = NODE_TIMEOUT  # 60 s per run (section 0.3)

# ---- the doc's words (each pinned against the doc's text by doc_problems) --------------------------------------------
WORDS = ["pass", "passed", "passes", "passing", "fail", "failed", "fails", "failing", "failure", "failures", "error",
         "errors"]  # C-GLB-09's outcome words W
LISTS = ["pairs", "patch_only", "out_only", "no_result", "controls"]  # each lane's five keys (no order is pinned)
LISTS4 = LISTS[:4]  # the four lists the doc's row bullets name in brackets (controls only in the control rows)
TOKENS = ["usage", "no_dir", "no_lane", "unreadable_lane"]  # C-GLB-10 (a) to (d)
PROCESS_NAMES = ["subprocess", "os.system", "os.popen", "os.exec", "os.spawn", "pty", "multiprocessing", "shutil",
                 "tempfile"]  # (h): names the text never holds
WRITE_MODES = ["w", "a", "x", "+"]  # (h): an `open(` with one of these mode letters writes
WRITE_NAMES = [".write(", "os.remove", "os.unlink", "os.rmdir", "os.mkdir", "os.makedirs", "os.rename", "os.replace",
               ".write_text(", ".write_bytes(", ".unlink(", ".mkdir(", ".touch("]  # (h): write calls never in the text
CLASS_WORDS = {"a": "a claim id outside C-GLB-<digits>", "b": "a run id", "c": "a commit-like word",
               "d": "a path of this machine", "e": "a test, claims, map, handoff, spec or design file name"}

# ---- the rows: setup and expectation hard-coded here, from section 1 (a descriptor only mirrors them) ----------------
PATCH = "--- a/acme/core.py\n+++ b/acme/core.py\n@@ -1 +1 @@\n-limit = 1\n+limit = 2\n"
RAN = "3 passed\n"


def F(rel, text):
    return ["file", rel, text]


def BYTES(rel, data):
    return ["bytes", rel, data.hex()]


def DIR(rel):
    return ["dir", rel]


def LINK(rel, target):
    return ["link", rel, target]  # the target is a path under the row's own temp root: outside <dir> when it says so


def pair(lane, fid, out=RAN):
    return [F(f"runs/{lane}/{fid}.patch", PATCH), F(f"runs/{lane}/{fid}.out", out)]


def lists(pairs=(), patch_only=(), out_only=(), no_result=(), controls=()):
    return {"pairs": list(pairs), "patch_only": list(patch_only), "out_only": list(out_only),
            "no_result": list(no_result), "controls": list(controls)}


def counted(*lanes):
    return {"exit": 0, "lanes": {k: v for k, v in lanes}}


RESULT_OUTS = [  # 09g: every result-line form of the doc, one complete fault each (ids in code-point order)
    ("r01", "===== 1 failed, 12 passed in 0.52s =====\n"),
    ("r02", "12 passed\n"),
    ("r03", "Tests:       1 failed, 2 passed, 3 total\n"),
    ("r04", "FAILED (failures=2)\n"),
    ("r05", "Failures: 1\n"),
    ("r06", "# pass 2\n"),
    ("r07", "  2 passing (10ms)\n"),
    ("r08", "test result: FAILED. 1 passed; 1 failed; 0 ignored\n"),
    ("r09", "3 examples, 1 failure\n"),
    ("r10", "1 error\n"),
    ("r11", "ERRORS: 3\n"),
    ("r12", "4 Passed\n"),
    ("r13", "acme rows start\n12 passed\nacme rows end\n"),  # the line inside other lines
    ("r14", "acme rows start\n12 passed"),  # last, without a newline
    ("r15", "acme rows start\r\n12 passed\r\nacme rows end\r\n"),  # with \r\n endings
    ("r16", "0 failed, 2 passed\n"),  # a zero count, then a good one: any count >= 1 next to a word makes the line
    ("r17", "0 failed 2\n"),  # one word between a zero count and a good one (the third form): the line counts
]
NEAR_OUTS = [  # 09h: every line of the doc that is no result line, one fault each, each beside a good patch
    ("n01", "0 passed\n"),
    ("n02", "0 failed, 0 passed\n"),
    ("n03", "passed\n"),
    ("n04", "failed\n"),
    ("n05", "3passed\n"),
    ("n06", "bypassed 3 checks\n"),
    ("n07", "13 passengers\n"),
    ("n08", "pass_count 3\n"),
    ("n09", "Ran 15 tests in 0.002s\n\nOK\n"),
    ("n10", "ok   acme/pkg   0.01s\n"),
]
NEAR2_OUTS = [  # 09u: more lines of the doc that are no result line (each outer-side test alone, a white space the
    # separators do not hold, characters outside ASCII, a count of zeros), one fault each, each beside a good patch
    ("u01", "x3 passed\n"),
    ("u02", "_3 passed\n"),
    ("u03", "3 passed_\n"),
    ("u04", "3 passed7\n"),
    ("u05", "xFailures: 1\n"),
    ("u06", "7errors=2\n"),
    ("u07", "_errors=2\n"),
    ("u08", "errors=2x\n"),
    ("u09", "errors=2_\n"),
    ("u10", "7pass 3\n"),
    ("u11", "_pass 3\n"),
    ("u12", "pass 3x\n"),
    ("u13", "pass 3_\n"),
    ("u14", "12\npassed\n"),
    ("u15", "Failures:\n1\n"),
    ("u16", "3\rpassed\n"),
    ("u17", "3\fpassed\n"),
    ("u18", "3\u00a0passed\n"),
    ("u19", "\u0663 passed\n"),
    ("u20", "1 pa\u017f\u017fed\n"),
    ("u21", "000 failed\n"),
]
FORMS2_OUTS = [  # 09v: more result lines of the doc, one complete fault each (leading zeros, letters outside ASCII
    # that glue to nothing, tabs, the outcome words 09g leaves out)
    ("v01", "007 passed\n"),
    ("v02", "\u00e93 passed\n"),
    ("v03", "failed 3\u00e9\n"),
    ("v04", "1 passed\u00e9\n"),
    ("v05", "12\tpassed\n"),
    ("v06", "failures\t=\t2\n"),
    ("v07", "pass\t\t2\n"),
    ("v08", "2 passes\n"),
    ("v09", "1 fail\n"),
    ("v10", "3 fails\n"),
    ("v11", "1 failing\n"),
]
TREE_09A = pair("x", "f1") + pair("x", "f2") + pair("x", "f3") + [F("runs/x/f4.patch", PATCH)]
ROWS09 = {
    "09a": {"setup": {"tree": TREE_09A},
            "expect": counted(("x", lists(pairs=["f1", "f2", "f3"], patch_only=["f4"])))},
    "09b": {"setup": {"tree": [F("runs/x/g.out", "1 failed\n")]},
            "expect": counted(("x", lists(out_only=["g"])))},
    "09c": {"setup": {"tree": [F("runs/x/h.patch", PATCH), F("runs/x/h.out", "ran the rows\n"),
                               F("runs/x/i.out", "nothing here\n")]},
            "expect": counted(("x", lists(no_result=["h", "i"])))},
    "09d": {"setup": {"tree": [F("runs/x/j.patch", "   \n"), F("runs/x/j.out", "2 passed\n")]},
            "expect": counted(("x", lists(out_only=["j"])))},
    "09e": {"setup": {"tree": [F("runs/x/k.patch", "@@ -1 +1 @@\n"), F("runs/x/k.out", "\t\n\n")]},
            "expect": counted(("x", lists(patch_only=["k"])))},
    "09f": {"setup": {"tree": [F("runs/x/j.patch", ""), F("runs/x/j.out", "2 passed\n"),
                               F("runs/x/k.patch", "@@ -1 +1 @@\n"), F("runs/x/k.out", "")]},
            "expect": counted(("x", lists(patch_only=["k"], out_only=["j"])))},
    "09g": {"setup": {"tree": [e for fid, out in RESULT_OUTS for e in pair("x", fid, out)]},
            "expect": counted(("x", lists(pairs=[fid for fid, _ in RESULT_OUTS])))},
    "09h": {"setup": {"tree": [e for fid, out in NEAR_OUTS for e in pair("x", fid, out)]},
            "expect": counted(("x", lists(no_result=[fid for fid, _ in NEAR_OUTS])))},
    "09i": {"setup": {"tree": pair("x", "z") + pair("x", "a") + pair("x", "m")},  # made in this order, both suffixes
            "expect": counted(("x", lists(pairs=["a", "m", "z"])))},
    "09j": {"setup": {"tree": pair("lane-b", "b1", "1 passed\n") + [F("runs/lane-a/a1.patch", PATCH)]},
            "expect": counted(("lane-a", lists(patch_only=["a1"])), ("lane-b", lists(pairs=["b1"])))},
    "09k": {"setup": {"tree": [F("runs/x/notes.txt", RAN), F("runs/x/.patch", PATCH), F("runs/x/.hidden.patch", PATCH),
                               F("runs/x/.hidden.out", RAN), F("runs/x/sub/f9.patch", PATCH),
                               F("runs/x/sub/f9.out", RAN), F("elsewhere/l.patch", PATCH),
                               LINK("runs/x/l.patch", "elsewhere/l.patch"), F("runs/x/l.out", RAN)]},
            "expect": counted(("x", lists(out_only=["l"])))},
    "09l": {"setup": {"tree": [F("runs/.cache/c1.patch", PATCH), F("runs/.cache/c1.out", RAN),
                               F("elsewhere/lane-s/s1.patch", PATCH), F("elsewhere/lane-s/s1.out", RAN),
                               LINK("runs/lane-s", "elsewhere/lane-s"), F("runs/readme", RAN)] + pair("x", "f1")},
            "expect": counted(("x", lists(pairs=["f1"])))},
    "09m": {"setup": {"tree": [DIR("runs/idle")] + pair("x", "f1")},
            "expect": counted(("idle", lists()), ("x", lists(pairs=["f1"])))},
    "09n": {"setup": {"tree": [F("runs/x/n.patch", PATCH), BYTES("runs/x/n.out", b"\xff\xfe\xc3(acme\n1 failed\n")]},
            "expect": counted(("x", lists(pairs=["n"])))},
    "09o": {"setup": {"tree": pair("x", "C-ACME-01.m2", "1 passed\n")},
            "expect": counted(("x", lists(pairs=["C-ACME-01.m2"])))},
    "09p": {"setup": {"tree": pair("x", "a1") + [F("runs/x/z1.patch", "  \n"), F("runs/x/z1.out", "\n\n"),
                                                 F("runs/x/z2.patch", ""), F("runs/x/z3.out", "   ")]},
            "expect": counted(("x", lists(pairs=["a1"])))},
    "09q": {"setup": {"tree": pair("x", "c1") + [F("runs/x/u1.patch", PATCH), F("runs/x/u1.out", "2 passed\n"),
                                                 F("runs/x/u2.patch", PATCH), F("runs/x/u2.out", "2 passed\n")],
                      "mode_000": ["runs/x/u1.patch", "runs/x/u2.out"]},
            "expect": counted(("x", lists(pairs=["c1"], patch_only=["u2"], out_only=["u1"])))},
    "09r": {"setup": {"tree": pair("x", "c1") + [F("runs/x/d.out", "2 passed\n"), DIR("runs/x/d.patch"),
                                                 F("runs/x/e.patch", PATCH), DIR("runs/x/e.out")]},
            "expect": counted(("x", lists(pairs=["c1"], patch_only=["e"], out_only=["d"])))},
    "09s": {"setup": {"tree": pair("x", "f2") + pair("x", "a") + pair("x", "f10") + pair("x", "B")  # made out of order
                      + [F("runs/x/C-ACME-01.m2.patch", PATCH), F("runs/x/C-ACME-01.patch", PATCH),
                         F("runs/x/o2.out", "1 failed\n"), F("runs/x/o1.out", "1 failed\n"),
                         F("runs/x/n2.patch", PATCH), F("runs/x/n2.out", "nothing here\n"),
                         F("runs/x/n1.patch", PATCH), F("runs/x/n1.out", "nothing here\n")]},
            "expect": counted(("x", lists(pairs=["B", "a", "f10", "f2"], patch_only=["C-ACME-01", "C-ACME-01.m2"],
                                          out_only=["o1", "o2"], no_result=["n1", "n2"])))},
    "09t": {"setup": {"tree": pair("lane.v2", "p1") + pair("l2", "p1") + pair("l10", "p1") + pair("a", "p1")
                      + pair("B", "p1")},
            "expect": counted(("B", lists(pairs=["p1"])), ("a", lists(pairs=["p1"])), ("l10", lists(pairs=["p1"])),
                              ("l2", lists(pairs=["p1"])), ("lane.v2", lists(pairs=["p1"])))},
    "09u": {"setup": {"tree": [e for fid, out in NEAR2_OUTS for e in pair("x", fid, out)]},
            "expect": counted(("x", lists(no_result=[fid for fid, _ in NEAR2_OUTS])))},
    "09v": {"setup": {"tree": [e for fid, out in FORMS2_OUTS for e in pair("x", fid, out)]},
            "expect": counted(("x", lists(pairs=[fid for fid, _ in FORMS2_OUTS])))},
    "09w": {"setup": {"tree": [F("runs/x/w1.patch", "\x0b\x0c\u00a0\u2003\n"), F("runs/x/w1.out", "2 passed\n"),
                               F("runs/x/w2.patch", PATCH), F("runs/x/w2.out", "\r\n\x0b\x0c\u00a0\n"),
                               BYTES("runs/x/w3.patch", b"\xa0\x85\n"), F("runs/x/w3.out", "2 passed\n"),
                               F("runs/x/w4.patch", "swap the limit from 1 to 2\n"), F("runs/x/w4.out", "2 passed\n")]},
            "expect": counted(("x", lists(pairs=["w3", "w4"], patch_only=["w2"], out_only=["w1"])))},
    "09x": {"setup": {"tree": pair("x", "output") + [F("runs/x/a.out.b.out", "1 failed\n"),
                                                     F("runs/x/c.patch.d.patch", PATCH), F("runs/x/q.PATCH", PATCH),
                                                     F("runs/x/q.OUT", RAN)]},
            "expect": counted(("x", lists(pairs=["output"], patch_only=["c.patch.d"], out_only=["a.out.b"])))},
}
for _r in ROWS09.values():
    _r["kind"] = "count"


UNESC = {"n": "\n", "r": "\r", "t": "\t", "f": "\f", "v": "\v"}
ESC_RX = re.compile(r"\\(?:[nrtfv]|x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4})")


def unescape(text):
    """A tick of the doc as the text it stands for: the doc spells a control or non-ASCII character with backslash text
    (a letter of n r t f v, x and two hex digits, u and four), so a tick never holds a raw control character."""
    def one(m):
        s = m.group(0)[1:]
        return UNESC[s] if s in UNESC else chr(int(s[1:], 16))
    return ESC_RX.sub(one, text)


def esc(text):
    """The doc's spelling of a text, the inverse of unescape: a letter for newline, return, tab, form feed and vertical
    tab, x and two hex digits for any other control, u and four for each non-ASCII character; a backslash has no
    spelling here (no row holds one)."""
    assert "\\" not in text, "a tick text holds no backslash"
    back = {v: k for k, v in UNESC.items()}
    out = []
    for ch in text:
        c = ord(ch)
        if ch in back:
            out.append("\\" + back[ch])
        elif c < 32 or c == 127:
            out.append("\\x%02x" % c)
        elif c > 127:
            assert c <= 0xFFFF, "a tick spells only the first plane"
            out.append("\\u%04x" % c)
        else:
            out.append(ch)
    return "".join(out)


def _first(outs):
    return [out.split("\n")[0] for _, out in outs]


DOC_TICKS = {  # the ticks each 09 row bullet of the doc holds, in order (pinned); each must show in the row's setup
    "09a": ["3 passed"], "09b": ["1 failed"], "09c": ["ran the rows", "nothing here"], "09d": ["2 passed"],
    "09e": ["@@ -1 +1 @@"], "09f": [],
    "09g": _first(RESULT_OUTS[:12]) + _first(RESULT_OUTS[15:]) + ["\\r\\n"],
    "09h": [out.split("\n")[0] for _, out in NEAR_OUTS[:8]] + ["Ran 15 tests in 0.002s", "OK", "ok   acme/pkg   0.01s"],
    "09i": [], "09j": ["lane-b", "lane-a"],
    "09k": ["notes.txt", ".patch", ".hidden.patch", ".hidden.out", "sub/", "l.patch", "<dir>", "l.out"],
    "09l": ["<dir>", ".cache/", "lane-s", "<dir>", "readme"], "09m": [], "09n": [".out", "1 failed"],
    "09o": ["C-ACME-01.m2"],
    "09p": [], "09q": ["u1.patch", "u1.out", "u2.out", "u2.patch"], "09r": ["d.patch", "d.out", "e.out", "e.patch"],
    "09s": ["C-ACME-01.m2.patch", "C-ACME-01.patch", "1 failed", "nothing here"],
    "09t": ["lane.v2", "l2", "l10", "a", "B"],
    "09u": [esc(out[:-1]) for _, out in NEAR2_OUTS],
    "09v": [esc(out[:-1]) for _, out in FORMS2_OUTS],
    "09w": ["2 passed", esc("\x0b\x0c\u00a0\u2003"), esc("\r\n\x0b\x0c\u00a0"), "swap the limit from 1 to 2"],
    "09x": ["output.out", "output.patch", "a.out.b.out", "1 failed", "c.patch.d.patch", "q.PATCH", "q.OUT"],
}

DOC_NAMED = {"09a": LISTS4, "09b": ["out_only"], "09c": ["no_result"], "09d": ["out_only"], "09e": ["patch_only"],
             "09i": ["pairs"], "09k": ["out_only"], "09p": ["pairs"], "09q": ["pairs", "patch_only", "out_only"],
             "09r": ["pairs", "patch_only", "out_only"], "09s": LISTS4, "09w": ["out_only", "patch_only", "pairs"],
             "09x": ["pairs", "out_only", "patch_only"]}  # the lists each 09 row names in brackets, in order (pinned)


# The doc's superseded-text table (a table of the whole doc, pinned below) carries rows 09m and the key list to the
# five lists; rows 09d, 09f and 09w keep their old answer (a blank patch under `j` or `w1` reads out_only), so the doc's
# bullets and this file's rows agree and nothing is read through the table.
SUPERSEDED_PINS = ["C-GLB-09: five empty lists", "C-GLB-09: five keys, no key order pinned"]


def _ids(lanes):
    return [i for lane in lanes.values() for k in LISTS for i in lane[k]]


DOC_SAYS = {  # the result each 09 row states in words (pinned), and what that phrase means for the row's expect
    "09f": ("the same two cases with files of 0 bytes", lambda r, lanes: lanes == {"x": lists(
        patch_only=ROWS09["09e"]["expect"]["lanes"]["x"]["patch_only"],
        out_only=ROWS09["09d"]["expect"]["lanes"]["x"]["out_only"])}),
    "09g": ("(all in pairs)", lambda r, lanes: lanes == {"x": lists(pairs=tree_ids(ROWS09[r]["setup"]["tree"]))}),
    "09h": ("(all in no_result)",
            lambda r, lanes: lanes == {"x": lists(no_result=tree_ids(ROWS09[r]["setup"]["tree"]))}),
    "09j": ("keys in the order lane-a, lane-b", lambda r, lanes: list(lanes) == ["lane-a", "lane-b"]),
    "09k": ("nothing else", lambda r, lanes: len(_ids(lanes)) == 1),
    "09l": ("lanes holds x alone", lambda r, lanes: list(lanes) == ["x"]),
    "09m": ("the empty one with five empty lists", lambda r, lanes: len(lanes) == 2 and lists() in lanes.values()),
    "09n": ("→ a pair", lambda r, lanes: len(lanes) == 1 and _ids(lanes) == list(lanes.values())[0]["pairs"]
            and len(_ids(lanes)) == 1),
    "09o": ("→ that id", lambda r, lanes: _ids(lanes) == DOC_TICKS[r][-1:]),
    "09p": ("land in no list", lambda r, lanes: _ids(lanes) == ["a1"]
            and tree_ids(ROWS09[r]["setup"]["tree"]) == ["a1", "z1", "z2", "z3"]),
    "09q": ("mode 000 on `u1.patch` (beside a good `u1.out`) and on `u2.out`",
            lambda r, lanes: ROWS09[r]["setup"].get("mode_000") == ["runs/x/u1.patch", "runs/x/u2.out"]),
    "09t": ("keys in the order B, a, l10, l2, lane.v2",
            lambda r, lanes: list(lanes) == ["B", "a", "l10", "l2", "lane.v2"]),
    "09u": ("(all in no_result)",
            lambda r, lanes: lanes == {"x": lists(no_result=tree_ids(ROWS09[r]["setup"]["tree"]))}),
    "09v": ("(all in pairs)", lambda r, lanes: lanes == {"x": lists(pairs=tree_ids(ROWS09[r]["setup"]["tree"]))}),
    "09x": ("in no list", lambda r, lanes: "q" not in _ids(lanes) and len(_ids(lanes)) == 3),
}

OUT = "@OUT@"  # section 0.1's token: the row's fresh temp root (outside every repo), never a path of a machine
DIR_ARG = OUT + "/runs"  # <dir> of the refusal rows: the runs folder under the row root
REFUSALS = {"10a": "usage", "10b": "usage", "10c": "no_dir", "10d": "no_dir", "10e": "no_lane", "10f": "no_lane",
            "10g": "no_dir", "10h": "unreadable_lane"}
DECOY_TREE = [F("x/q1.patch", PATCH), F("x/q1.out", "1 failed\n"), F("runs/x/q2.patch", PATCH),
              F("runs/x/q2.out", "1 failed\n")]  # 10m's second cwd: a script that reads relative paths reads these
ROWS10 = {
    "10a": {"setup": {"tree": [], "args": []}},
    "10b": {"setup": {"tree": TREE_09A, "args": [DIR_ARG, DIR_ARG]}},  # both good: only the count of args is wrong
    "10c": {"setup": {"tree": [], "args": [DIR_ARG]}},
    "10d": {"setup": {"tree": [F("runs", RAN)], "args": [DIR_ARG]}},
    "10e": {"setup": {"tree": [DIR("runs")], "args": [DIR_ARG]}},
    "10f": {"setup": {"tree": [F("runs/readme", RAN), F("runs/.cache/c1.patch", PATCH), F("runs/.cache/c1.out", RAN),
                               F("elsewhere/lane-s/s1.patch", PATCH), F("elsewhere/lane-s/s1.out", RAN),
                               LINK("runs/lane-s", "elsewhere/lane-s")], "args": [DIR_ARG]}},
    "10g": {"setup": {"tree": TREE_09A, "args": [DIR_ARG], "mode_000": ["runs"]}},
    "10h": {"setup": {"tree": TREE_09A + pair("y", "y1"), "args": [DIR_ARG], "mode_000": ["runs/x"]}},
    "10i": {"kind": "quiet", "setup": {"from": "09a"}, "expect": {"exit": 0, "lines": 1, "stderr": ""}},
    "10j": {"kind": "tokens", "setup": {"rows": list(REFUSALS)},
            "expect": {"tokens": dict(REFUSALS), "exits": {r: 2 for r in REFUSALS}, "traceback": [], "nodetail": []}},
    "10k": {"kind": "reads-only", "setup": {"rows": ["09a", "10h"], "roots": ["tree", "cwd", "home"]},
            "expect": {"09a": {"exit": 0, "ok": True, "appeared": [], "vanished": [], "changed": []},
                       "10h": {"exit": 2, "token": "unreadable_lane", "appeared": [], "vanished": [], "changed": []}}},
    "10l": {"kind": "same-bytes", "setup": {"from": "09a", "cwds": 1},
            "expect": {"runs": [[0, 1, True], [0, 1, True]], "same": True}},
    "10m": {"kind": "same-bytes", "setup": {"from": "09a", "cwds": 2, "decoy": DECOY_TREE},
            "expect": {"runs": [[0, 1, True], [0, 1, True]], "same": True}},
    "10n": {"kind": "text-rules", "setup": {"text": SCRIPT_NAME}, "expect": {"labels": []}},
    "10o": {"kind": "run-data", "setup": {"text": SCRIPT_NAME}, "expect": {"hits": [], "agnostic_exit": 0}},
    "10p": {"kind": "quiet-all", "setup": {"rows": list(ROWS09)}, "expect": {"ran": len(ROWS09), "bad": []}},
    "10q": {"kind": "refuse-same", "setup": {"rows": list(REFUSALS)},
            "expect": {"ran": len(REFUSALS), "wrong": [], "differ": []}},
}
for _r, _t in REFUSALS.items():
    ROWS10[_r].update(kind="refuse", expect={"exit": 2, "token": _t})
ROWS = {C09: list(ROWS09), C10: list(ROWS10)}
SPECS = {C09: ROWS09, C10: ROWS10}

# The doc's mutants (section 1) by the name each descriptor entry carries, with a phrase of the doc's Mutants (or B_f)
# paragraph that names it and the rows the doc names for it: the guard that every doc mutant has its entry (R10).
_NEITHER = "an id with neither file put in `no_result` or `patch_only` (09p)"
_SIDES = "each outer-side test dropped alone, by form and side (09u)"
_BLANK = "blank tested without the other white-space characters (09w)"
DOC_MUTANTS = {
    C09: {"nonempty-as-size": ("non-empty read as `size > 0`", ["09d", "09e"]),
          "result-any-digit": ("a result line as any digit (09h)", ["09h"]),
          "result-word-without-count": ("as any outcome word without a count (09h", ["09h"]),
          "result-count-zero": ("with N ≥ 0 (09h", ["09h"]),
          "result-case-sensitive": ("case-sensitive (09g", ["09g"]),
          "result-no-outer-side-tests": ("without the outer-side tests (09h", ["09h"]),
          "result-no-third-form": ("without the third form (09g", ["09g"]),
          "result-no-colon-equals": ("without `:`/`=` (09g", ["09g"]),
          "links-followed": ("symbolic links followed (09k, 09l)", ["09k", "09l"]),
          "dot-names-kept": ("dot names kept (09k, 09l)", ["09k", "09l"]),
          "lists-in-file-system-order": ("lists in file-system order (09i)", ["09i"]),
          "lanes-unsorted": ("lanes unsorted (09j)", ["09j"]),
          "strict-decode": ("a strict decode that drops the file (09n)", ["09n"]),
          "ids-cut-at-first-dot": ("ids cut at the first dot (09o)", ["09o"]),
          "neither-lands-in-no_result": (_NEITHER, ["09p"]), "neither-lands-in-patch_only": (_NEITHER, ["09p"]),
          "unreadable-file-uncaught": ("an uncaught error on an unreadable file (09q)", ["09q"]),
          "unreadable-patch-as-present": ("an unreadable file read as text (09q)", ["09q"]),
          "dir-as-file-uncaught": ("an uncaught error on a folder named like a file (09r)", ["09r"]),
          "dir-counted-as-nonblank-file": ("a folder named like a file read as a file (09r)", ["09r"]),
          "ids-sorted-case-blind": ("ids sorted case-blind (09s)", ["09s"]),
          "ids-sorted-natural": ("ids in natural order (09s)", ["09s"]),
          "ids-by-file-name-order": ("ids in file-name order (09s)", ["09s"]),
          "lanes-sorted-case-blind": ("lanes sorted case-blind (09t)", ["09t"]),
          "lanes-sorted-natural": ("lanes in natural order (09t)", ["09t"]),
          "lane-name-cut-at-first-dot": ("a lane name cut at the first dot (09t)", ["09t"]),
          "count-no-left-guard-form1": (_SIDES, ["09u"]), "count-no-right-guard-forms23": (_SIDES, ["09u"]),
          "word-no-right-guard-form1": (_SIDES, ["09u"]), "word-no-left-guard-forms23": (_SIDES, ["09u"]),
          "guard-without-underscore": ("an outer-side test without `_` (09u)", ["09u"]),
          "guard-without-digits": ("an outer-side test without digits (09u)", ["09u"]),
          "sep-any-space-across-lines": ("a separator of any white space across lines (09u)", ["09u"]),
          "sep-any-space-per-line": ("a separator of any white space within a line (09u)", ["09u"]),
          "separator-nbsp": ("a separator that takes the no-break space (09u)", ["09u"]),
          "result-unicode-flags": ("Unicode flags (09u)", ["09u"]),
          "count-unicode-digits": ("Unicode digits as a count (09u)", ["09u"]),
          "count-zero-run-counts": ("a zero run read as a count (09u)", ["09u"]),
          "separator-spaces-only": ("a separator of spaces only (09v)", ["09v"]),
          "count-no-leading-zeros": ("a count without leading zeros (09v)", ["09v"]),
          "result-words-cut": ("a shorter outcome-word list (09v)", ["09v"]),
          "outer-side-unicode-word-chars": ("outer sides tested with Unicode word characters (09v)", ["09v"]),
          "blank-by-strip-ascii": (_BLANK, ["09w"]), "blank-patch-by-strip-ascii": (_BLANK, ["09w"]),
          "blank-out-by-strip-ascii": (_BLANK, ["09w"]),
          "decode-ignore": ("bytes dropped, not replaced (09w)", ["09w"]),
          "decode-latin1": ("bytes read as Latin-1 (09w)", ["09w"]),
          "patch-needs-diff-marks": ("a patch that must hold a diff mark (09w)", ["09w"]),
          "ids-cut-by-rstrip": ("ids cut by `rstrip` (09x)", ["09x"]),
          "ids-cut-by-replace": ("ids cut by `replace` (09x)", ["09x"]),
          "suffix-case-blind": ("a suffix test blind to case (09x)", ["09x"]),
          "null-oracle-moved-id": ("null-oracle: one expected id moved to another list", []),
          "null-target-no-script": ("The rows with the script absent (today) → red", list(ROWS09))},
    C10: {"empty-dir-reads-ok": ('an empty `<dir>` printing `{"ok": true, "lanes": {}}` with exit 0 (10e)', ["10e"]),
          "usage-exit-1": ("exit 1 on usage (10a, 10b)", ["10a", "10b"]),
          "unreadable-lane-uncaught": ("an uncaught error on the unreadable lane (10h: a traceback)", ["10h"]),
          "folder-test-by-exists": ("the folder test by `exists` alone (10d)", ["10d"]),
          "run-log-next-to-dir": ("a run log written next to `<dir>` (10k)", ["10k"]),
          "subprocess-import": ("a `subprocess` import (10n)", ["10n"]),
          "plant-run-id": ("a planted run id, commit-like word and machine path (10o, one each)", ["10o"]),
          "plant-commit-word": ("a planted run id, commit-like word and machine path (10o, one each)", ["10o"]),
          "plant-machine-path": ("a planted run id, commit-like word and machine path (10o, one each)", ["10o"]),
          "stderr-on-bad-bytes": ("stderr text on a row that exits 0 (10p)", ["10p"]),
          "stderr-on-unreadable-file": ("stderr text on a row that exits 0 (10p)", ["10p"]),
          "refusal-carries-a-clock": ("a refusal line that carries a clock or the cwd (10q)", ["10q"]),
          "refusal-carries-the-cwd": ("a refusal line that carries a clock or the cwd (10q)", ["10q"]),
          "null-oracle-token": ("null-oracle: one token perturbed", []),
          "null-target-no-script": ("The rows with the script absent → red", list(ROWS10))},
}
MACHINE_ROOT = "@MACHINE_ROOT@"  # a descriptor token: a machine root built here from pieces (no plugin file spells one)


# ---- the doc and the descriptors -------------------------------------------------------------------------------------
def file_text(path):
    with open(path, "rb") as f:
        return f.read().decode("utf-8")


@functools.lru_cache(maxsize=None)
def doc_text():
    return file_text(DOC)


def doc_section(cid, text):
    span = doc_span(cid, text)
    return None if span is None else text[span[0]:span[1]]


def raw_para(sec, name):
    """One paragraph of a section as written (`**Name.**` to the next paragraph), white space kept."""
    m = re.search(r"\*\*" + re.escape(name) + r"\.?\*\*(.*?)(?=\n\*\*|\Z)", sec, re.S)
    return m.group(1) if m else ""


def doc_rows(rows_para, cid):
    return list(dict.fromkeys(re.findall(r"\b" + cid[-2:] + r"[a-z]\b", rows_para)))


def row_texts(raw):
    """{row: its text} of C-GLB-09's Rows paragraph as written: a row starts at `- 09x ` or at `; 09x `."""
    raw = raw.split("\n\nControl rows", 1)[0]  # the S-rows after it live in test_loop_glue_b_controls.py
    ms = list(re.finditer(r"(?:\n- |; )(09[a-z]) ", raw))
    return {m.group(1): raw[m.end(): ms[i + 1].start() if i + 1 < len(ms) else len(raw)] for i, m in enumerate(ms)}


def raw_ticks(text):
    return re.findall(r"`([^`\n]+)`", text)


def tree_strings(tree):
    out = []
    for e in tree:
        out.append(e[1])
        if e[0] == "file":
            out.append(e[2])
        elif e[0] == "bytes":
            out.append(bytes.fromhex(e[2]).decode("utf-8", "replace"))
        elif e[0] == "link":
            out.append(e[2])
    return out


def tree_ids(tree):
    return sorted({e[1].rsplit("/", 1)[1].rsplit(".", 1)[0] for e in tree if e[1].endswith((".patch", ".out"))})


def doc_problems(cid, text=None):
    """This file's constants against the doc's own text (or an edited copy a meta test hands in): a doc edit the test
    does not follow reads red (R10)."""
    text = doc_text() if text is None else text
    sec = doc_section(cid, text)
    if sec is None:
        return [f"{DOC_REL}: no `#### {cid}` section"]
    pred, rows, muts = doc_para(sec, "Predicate"), doc_para(sec, "Rows"), doc_para(sec, "Mutants")
    bf = doc_para(sec, "B_f")
    p = []
    if doc_rows(rows, cid) != ROWS[cid]:
        p.append(f"{DOC_REL}: the Rows of {cid} name {doc_rows(rows, cid)}; the test lists {ROWS[cid]}")
    for name, (phrase, _) in DOC_MUTANTS[cid].items():
        if phrase not in muts and phrase not in bf:
            p.append(f"{DOC_REL}: the doc's Mutants and B_f of {cid} no longer say {phrase!r} (mutant {name})")
    if cid == C09:
        m = re.search(r"an outcome word W, one of (.*?) \(ASCII, any case\)", pred)
        if m is None or [w.strip() for w in m.group(1).split(",")] != WORDS:
            p.append(f"{DOC_REL}: the outcome words of {cid} are not {WORDS}")
        mk = re.search(r"holds exactly (\w+) keys, ((?:`\w+`[, ]*(?:and )?)+), each a list", " ".join(pred.split()))
        if mk is None or mk.group(1) != "five" or sorted(re.findall(r"`(\w+)`", mk.group(2))) != sorted(LISTS):
            p.append(f"{DOC_REL}: the five lists of {cid} are not {LISTS} (no order pinned)")
        for pin in SUPERSEDED_PINS:
            if pin not in text:
                p.append(f"{DOC_REL}: the superseded-text table no longer says {pin!r} (row 09m and the five keys)")
        texts = row_texts(raw_para(sec, "Rows"))
        for r in ROWS09:
            got = raw_ticks(texts.get(r, ""))
            if got != DOC_TICKS[r]:
                p.append(f"{DOC_REL}: the ticks of row {r} are {got}; the test reads {DOC_TICKS[r]}")
            flat = " ".join(texts.get(r, "").split())
            lanes = ROWS09[r]["expect"]["lanes"]
            named = re.findall(r"\b(pairs|patch_only|out_only|no_result) \[([^\]]*)\]", flat)
            if [k for k, _ in named] != DOC_NAMED.get(r, []):
                p.append(f"{DOC_REL}: row {r} names the lists {[k for k, _ in named]}; the test reads "
                         f"{DOC_NAMED.get(r, [])}")
            eff = named  # every bullet reads as written
            for lst, ids in eff:
                want = [i.strip() for i in ids.split(",") if i.strip()]
                if len(lanes) != 1 or list(lanes.values())[0][lst] != want:
                    p.append(f"{DOC_REL}: row {r} names {lst} [{', '.join(want)}]; the test expects {lanes}")
            if eff and len(lanes) == 1 and any(v for k, v in list(lanes.values())[0].items() if k not in dict(eff)):
                p.append(f"{DOC_REL}: row {r} names only {[k for k, _ in eff]}; the test expects more: {lanes}")
            if r in DOC_SAYS:
                phrase, check = DOC_SAYS[r]
                if phrase not in flat:
                    p.append(f"{DOC_REL}: row {r} no longer says {phrase!r}")
                elif not check(r, lanes):
                    p.append(f"{DOC_REL}: row {r} says {phrase!r}; the test expects {lanes}")
    else:
        t = ticks(pred)
        m = re.search(r"token (`usage`.*?) for \(a\) to \(d\)", pred)
        if m is None or ticks(m.group(1)) != TOKENS:
            p.append(f"{DOC_REL}: the tokens of {cid} are not {TOKENS}")
        m = re.search(r"names none of (.*?); and opens no file for writing \((.*?)\)\. \(i\)", pred)
        if m is None or ticks(m.group(1)) != PROCESS_NAMES:
            p.append(f"{DOC_REL}: the process names of (h) are not {PROCESS_NAMES}")
        if m is None or ticks(m.group(2)) != ["open("] + WRITE_MODES + WRITE_NAMES:
            p.append(f"{DOC_REL}: the write calls of (h) are not open( with {WRITE_MODES}, then {WRITE_NAMES}")
        if "sys.stdlib_module_names" not in t or "C-GLB-<digits>" not in t or "C-GLUE-<digits>" not in t:
            p.append(f"{DOC_REL}: (h) and (i) no longer name sys.stdlib_module_names and the family swap")
        if "Class (d) reads a shebang line" not in " ".join(pred.split()):
            p.append(f"{DOC_REL}: (i) no longer says that class (d) reads a shebang line as a machine path")
    return p


@functools.lru_cache(maxsize=None)
def fixture(cid):
    """The claim's descriptor; a missing file reads as no rows and no mutants, so every listed one reads red."""
    path = os.path.join(FIXTURES, f"{cid}.{LANE}.json")
    if not os.path.isfile(path):
        return {"claim": cid, "rows": {}, "mutants": []}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def raw_fixture(cid):
    path = os.path.join(FIXTURES, f"{cid}.{LANE}.json")
    return file_text(path) if os.path.isfile(path) else ""


def mirror_problems(cid, name, drow):
    """A descriptor row mirrors the test's own setup and expect (order kept); it never sets them."""
    spec, p = SPECS[cid][name], []
    missing = [k for k in ("why", "setup", "expect", "today") if k not in drow]
    if missing:
        p.append(f"{cid} row {name}: the descriptor row lacks {missing} (section 5)")
    if canon(drow.get("setup")) != canon(spec["setup"]):
        p.append(f"{cid} row {name}: the descriptor's setup is not the test's")
    if canon(drow.get("expect")) != canon(spec["expect"]):
        p.append(f"{cid} row {name}: the descriptor's expect {short(drow.get('expect'))} is not the test's "
                 f"{short(spec['expect'])}")
    return p


def descriptor_problems(cid, d, raw):
    """Section 5's shape of descriptor `d` (read from the text `raw`), and its rows and mutants against this file."""
    p = []
    if d.get("claim") != cid or d.get("lane") != LANE or d.get("doc") != DOC_REL:
        p.append(f"descriptor claim, lane, doc {d.get('claim')!r}, {d.get('lane')!r}, {d.get('doc')!r}: want {cid}, "
                 f"{LANE}, {DOC_REL}")
    leaks = {os.path.expanduser("~"), os.path.dirname(os.path.dirname(PLUGIN))} | {root(r) for r in ROOTS}
    if any(x in raw for x in leaks):
        p.append("the descriptor holds an absolute path of this machine (section 5)")
    others = sorted(set(OWN_FAMILY.findall(raw)) - {cid})
    if others:
        p.append(f"the descriptor names another id of this family: {others} (section 5)")
    rows = d.get("rows", {})
    for r in ROWS[cid]:
        if r not in rows:
            p.append(f"{cid} row {r}: missing from fixtures/known-bad/{cid}.{LANE}.json (rows-listed guard)")
    for r, drow in rows.items():
        if r not in ROWS[cid]:
            p.append(f"{cid} row {r}: a descriptor row the doc does not name (rows-listed guard, R10)")
        else:
            p += mirror_problems(cid, r, drow)
    names = [m.get("name") for m in d.get("mutants", [])]
    if len(names) != len(set(names)):
        p.append(f"mutant names repeat: {sorted(n for n in set(names) if names.count(n) > 1)}")
    for name, (_, doc_rows_named) in DOC_MUTANTS[cid].items():
        got = [m for m in d.get("mutants", []) if m.get("name") == name]
        if not got:
            p.append(f"the doc's mutant {name} has no descriptor entry (the doc-mutants guard)")
        elif not set(doc_rows_named) <= set(got[0].get("rows", [])):
            p.append(f"mutant {name}: rows {got[0].get('rows')} leave out the doc's {doc_rows_named}")
    for m in d.get("mutants", []):
        kind = m.get("kind", "edit")
        need_keys = ["name", "rows", "why", "expect", "today"] + {"edit": ["edits"], "oracle": ["oracle"]}.get(kind, [])
        missing = [k for k in need_keys if k not in m]
        if missing:
            p.append(f"mutant {m.get('name')} lacks {missing}")
        if kind not in ("edit", "oracle", "null-target"):
            p.append(f"mutant {m.get('name')}: kind {kind!r} is none of edit, oracle, null-target")
        if not m.get("rows"):
            p.append(f"mutant {m.get('name')} names no row")
        bad = [r for r in m.get("rows", []) + m.get("same", []) if r not in ROWS[cid]]
        if bad:
            p.append(f"mutant {m.get('name')}: rows {bad} are no rows of the doc")
        if sorted(m.get("expect", {})) != sorted(m.get("rows", [])):
            p.append(f"mutant {m.get('name')}: expect names {sorted(m.get('expect', {}))}, rows {m.get('rows')}")
    return p


def fixture_problems(cid):
    if not os.path.isfile(os.path.join(FIXTURES, f"{cid}.{LANE}.json")):
        return [f"fixtures/known-bad/{cid}.{LANE}.json is missing"]
    return descriptor_problems(cid, fixture(cid), raw_fixture(cid)) + doc_problems(cid)


def guard_problems(cid, name):
    """The rows-listed guard for one row (doc, test and descriptor name the same rows), the descriptor's mirror of it,
    and every doc pin of the claim (a doc edit the test does not follow turns every row red)."""
    if name not in ROWS[cid]:
        return [f"{cid} row {name}: a descriptor row the doc does not name (rows-listed guard, R10)"]
    rows = fixture(cid).get("rows", {})
    p = [] if name in rows else [f"{cid} row {name}: missing from fixtures/known-bad/{cid}.{LANE}.json (rows-listed "
                                 f"guard)"]
    if name in rows:
        p += mirror_problems(cid, name, rows[name])
    p += doc_problems(cid)
    if cid == C09:
        strings = tree_strings(ROWS09[name]["setup"]["tree"])
        for t in DOC_TICKS[name]:
            want = unescape(t).rstrip("/")
            if t != "<dir>" and not any(want in s for s in strings):
                p.append(f"row {name}: the doc's tick {t!r} shows nowhere in the row's setup")
    return p


def row_params(cid):
    return ROWS[cid] + [r for r in fixture(cid).get("rows", {}) if r not in ROWS[cid]]


def mutant_params(cid):
    names = list(DOC_MUTANTS[cid])
    return names + [m["name"] for m in fixture(cid).get("mutants", []) if m.get("name") not in names]


def mutant(cid, name):
    got = [m for m in fixture(cid).get("mutants", []) if m.get("name") == name]
    assert len(got) == 1, f"{cid} mutant {name}: {len(got)} entries in fixtures/known-bad/{cid}.{LANE}.json; want one"
    return got[0]


# ---- JSON read strictly: key order kept, a repeated key kept, true never equal to 1 ----------------------------------
class Obj(tuple):
    """A JSON object as its (key, value) pairs, in the printed order, a repeated key kept."""


def canon(x):
    if isinstance(x, (Obj, dict)):
        return ("object", tuple((k, canon(v)) for k, v in (x if isinstance(x, Obj) else x.items())))
    if isinstance(x, (list, tuple)):
        return ("array", tuple(canon(v) for v in x))
    if isinstance(x, bool):
        return ("bool", x)
    if x is None:
        return ("null",)
    if isinstance(x, (int, float)):
        return ("number", x)
    return ("string", x)


def plain(x):
    if isinstance(x, Obj):
        return {k: plain(v) for k, v in x}
    if isinstance(x, list):
        return [plain(v) for v in x]
    return x


# ---- running the script ---------------------------------------------------------------------------------------------
def fresh(work, label):
    return tempfile.mkdtemp(prefix=label + "-", dir=str(work))


def build(work, tree, label="row"):
    """A fresh row root (the doc's @OUT@) holding the tree, made in the listed order; returns its path."""
    top = fresh(work, label)
    for entry in tree:
        kind, rel = entry[0], entry[1]
        path = os.path.join(top, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if kind == "file":
            with open(path, "wb") as f:
                f.write(entry[2].encode("utf-8"))
        elif kind == "bytes":
            with open(path, "wb") as f:
                f.write(bytes.fromhex(entry[2]))
        elif kind == "dir":
            os.makedirs(path)
        elif kind == "link":
            os.symlink(os.path.join(top, *entry[2].split("/")), path)
        else:
            raise AssertionError(f"tree entry kind {kind!r} is none of file, bytes, dir, link")
    return top


@contextlib.contextmanager
def shut(top, rels):
    """Mode 000 on each folder or file while the block runs, restored after. A user that mode 000 does not shut out
    (root) reads the row red, never a skip."""
    saved = []
    try:
        for rel in rels:
            path = os.path.join(top, *rel.split("/"))
            saved.append((path, stat.S_IMODE(os.lstat(path).st_mode)))
            os.chmod(path, 0)
            try:
                if os.path.isdir(path):
                    os.listdir(path)
                else:
                    open(path, "rb").close()
            except PermissionError:
                continue
            raise AssertionError(f"mode 000 does not shut this user out of {rel} (root?): the row reads red, never "
                                 f"a skip")
        yield
    finally:
        for path, mode in reversed(saved):
            os.chmod(path, mode)


def run_script(script, args, cwd, home):
    env = {"PATH": os.environ.get("PATH", os.defpath), "HOME": home, "TMPDIR": home}
    try:
        p = subprocess.run([need("python3"), "-I", script, *args], cwd=cwd, env=env, capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=RUN_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, b"", b"timed out after %d s (R13: red, never a retry)" % RUN_TIMEOUT
    return p.returncode, p.stdout, p.stderr


def write_script(work, label, text):
    path = os.path.join(fresh(work, label), SCRIPT_NAME)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def stdout_view(code, out, err):
    """Exit, the stdout line count (one final newline cut; -1 when stdout is no UTF-8), the JSON value of a one-line
    stdout (None when the line holds anything but JSON), the stderr text, and whether either stream says Traceback."""
    v = {"exit": code, "lines": 0, "json": None, "stderr": err.decode("utf-8", "replace"),
         "traceback": b"Traceback" in out or b"Traceback" in err}
    if out:
        try:
            text = out.decode("utf-8")
        except UnicodeDecodeError:
            v["lines"] = -1
            return v
        body = text[:-1] if text.endswith("\n") else text
        v["lines"] = body.count("\n") + 1
        if v["lines"] == 1:
            try:
                v["json"] = json.loads(body, object_pairs_hook=Obj)
            except ValueError:
                v["json"] = None
    return v


def is_ok(v):
    return v["exit"] == 0 and v["lines"] == 1 and isinstance(v["json"], Obj) and dict(v["json"]).get("ok") is True


def listing_ids(lane_path):
    """The fault ids of a lane folder in the order its listing gives (the file system's order, not code-point order)."""
    ids = {}
    for name in os.listdir(lane_path):
        for suffix in (".patch", ".out"):
            if name.endswith(suffix) and name[: -len(suffix)] and not name.startswith("."):
                ids[name[: -len(suffix)]] = True
    return list(ids)


def count_view(script, setup, work):
    top = build(work, setup["tree"])
    runs = os.path.join(top, "runs")
    with shut(top, setup.get("mode_000", [])):
        v = stdout_view(*run_script(script, [runs], fresh(work, "cwd"), fresh(work, "home")))
    v["listing"] = {e: listing_ids(os.path.join(runs, e)) for e in sorted(os.listdir(runs))
                    if os.path.isdir(os.path.join(runs, e)) and not os.path.islink(os.path.join(runs, e))}
    return v


def count_problems(v, want):
    p = []
    if v["exit"] != want["exit"]:
        p.append(f"exit {v['exit']}; want {want['exit']} (stderr: {short(v['stderr'].strip(), 200)!r})")
    if v["lines"] != 1:
        return p + [f"stdout holds {v['lines']} lines; want one line holding one JSON object"]
    j = v["json"]
    if not isinstance(j, Obj):
        return p + [f"stdout's line is no JSON object: {short(plain(j))}"]
    keys = [k for k, _ in j]
    if sorted(keys) != ["lanes", "ok"]:
        p.append(f"the object's keys are {keys}; want exactly ok and lanes")
    top = dict(j)
    if top.get("ok") is not True:
        p.append(f"ok is {short(plain(top.get('ok')))}; want true")
    lanes = top.get("lanes")
    if not isinstance(lanes, Obj):
        return p + [f"lanes is {short(plain(lanes))}; want an object"]
    got_names, want_names = [k for k, _ in lanes], list(want["lanes"])
    if got_names != want_names:
        p.append(f"lanes {got_names}; want {want_names} (each lane folder once, in code-point order)")
    for name, val in lanes:
        if name not in want["lanes"]:
            continue
        if not isinstance(val, Obj):
            p.append(f"lane {name!r} is {short(plain(val))}; want an object")
            continue
        if sorted(k for k, _ in val) != sorted(LISTS):  # the five names, each once; the doc pins no key order
            p.append(f"lane {name!r}: keys {[k for k, _ in val]}; want exactly {sorted(LISTS)} (any order)")
        got = dict(val)
        for lst in LISTS:
            if canon(got.get(lst)) != canon(want["lanes"][name][lst]):
                p.append(f"lane {name!r}: {lst} {short(plain(got.get(lst)))}; want {want['lanes'][name][lst]}")
    return p


def refusal_view(code, out, err):
    v = stdout_view(code, out, err)
    obj = dict(v["json"]) if isinstance(v["json"], Obj) else {}
    v["token"], v["detail"] = None, False
    if isinstance(obj.get("error"), str) and ": " in obj["error"]:
        v["token"], rest = obj["error"].split(": ", 1)
        v["detail"] = rest.strip() != ""
    return v


def refuse_run(script, setup, work):
    top = build(work, setup["tree"])
    args = [a.replace(OUT, top) for a in setup["args"]]  # section 0.1: an exact replace of the whole token
    with shut(top, setup.get("mode_000", [])):
        return refusal_view(*run_script(script, args, fresh(work, "cwd"), fresh(work, "home")))


def refusal_problems(v, want):
    p = []
    if v["exit"] != want["exit"]:
        p.append(f"exit {v['exit']}; want {want['exit']}" + ("" if v["exit"] in (0, 2) else " (neither 0 nor 2)"))
    if v["traceback"]:
        p.append("a Traceback on stdout or stderr")
    if v["lines"] != 1:
        return p + [f"stdout holds {v['lines']} lines; want one line holding one JSON object"]
    j = v["json"]
    if not isinstance(j, Obj):
        return p + ["stdout's line is no JSON object"]
    keys = [k for k, _ in j]
    if sorted(keys) != ["error", "ok"]:
        p.append(f"the object's keys are {keys}; want exactly ok and error")
    obj = dict(j)
    if obj.get("ok") is not False:
        p.append(f"ok is {short(plain(obj.get('ok')))}; want false")
    if not isinstance(obj.get("error"), str):
        return p + ["error is no string"]
    if v["token"] != want["token"]:
        p.append(f"token {v['token']!r}; want {want['token']!r} (error = <token>: <detail>)")
    elif not v["detail"]:
        p.append("no detail after the token")
    return p


def quiet_view(script, work):
    top = build(work, ROWS09["09a"]["setup"]["tree"])
    v = stdout_view(*run_script(script, [os.path.join(top, "runs")], fresh(work, "cwd"), fresh(work, "home")))
    return {"exit": v["exit"], "lines": v["lines"], "stderr": v["stderr"]}


def plain_problems(v, want, what):
    return [f"{what}{k}: got {short(v.get(k))}; want {short(w)}" for k, w in want.items() if v.get(k) != w]


def quiet_all_view(script, work):
    """10p: every row of 09 once (each row root built and shut as its row says): how many ran, and which broke (e) by an
    exit other than 0, other than one stdout line, or a stderr text."""
    v = {"ran": 0, "bad": []}
    for r in ROWS09:
        setup = ROWS09[r]["setup"]
        top = build(work, setup["tree"], r)
        with shut(top, setup.get("mode_000", [])):
            w = stdout_view(*run_script(script, [os.path.join(top, "runs")], fresh(work, "cwd"), fresh(work, "home")))
        v["ran"] += 1
        if w["exit"] != 0 or w["lines"] != 1 or w["stderr"] != "":
            v["bad"].append(r)
    return v


def refuse_same_view(script, work):
    """10q: every refusal row twice, from two fresh cwds and one HOME: how many ran, which gave another exit or token,
    and which printed other bytes the second time (g)."""
    v = {"ran": 0, "wrong": [], "differ": []}
    for r, token in REFUSALS.items():
        setup = ROWS10[r]["setup"]
        top = build(work, setup["tree"], r)
        args = [a.replace(OUT, top) for a in setup["args"]]
        home = fresh(work, "home")
        with shut(top, setup.get("mode_000", [])):
            a = run_script(script, args, fresh(work, "cwd"), home)
            b = run_script(script, args, fresh(work, "cwd"), home)
        v["ran"] += 1
        rv = refusal_view(*a)
        if rv["exit"] != 2 or rv["token"] != token:
            v["wrong"].append(r)
        if a != b:
            v["differ"].append(r)
    return v


def tokens_view(script, work):
    v = {"tokens": {}, "exits": {}, "traceback": [], "nodetail": []}
    for r in REFUSALS:
        rv = refuse_run(script, ROWS10[r]["setup"], work)
        v["tokens"][r], v["exits"][r] = rv["token"], rv["exit"]
        if rv["traceback"]:
            v["traceback"].append(r)
        if not rv["detail"]:
            v["nodetail"].append(r)
    return v


def walk(path, key, out):
    """lstat-level record of one path and, for a folder, of everything under it: (type, size, mode, mtime, content),
    content = a file's bytes, a link's target or a folder's sorted names (None: this process cannot read it)."""
    st = os.lstat(path)
    rec = (stat.S_IFMT(st.st_mode), st.st_size, st.st_mode, st.st_mtime_ns)
    if stat.S_ISDIR(st.st_mode):
        try:
            names = sorted(os.listdir(path))
        except PermissionError:
            names = None
        out[key] = rec + (None if names is None else tuple(names),)
        for n in names or ():
            walk(os.path.join(path, n), key + "/" + n, out)
    elif stat.S_ISLNK(st.st_mode):
        out[key] = rec + (os.readlink(path),)
    elif stat.S_ISREG(st.st_mode):
        try:
            with open(path, "rb") as f:
                out[key] = rec + (f.read(),)
        except PermissionError:
            out[key] = rec + (None,)
    else:
        out[key] = rec + (None,)


def snap(roots):
    out = {}
    for label, top in roots.items():
        walk(top, label, out)
    return out


def diff(a, b):
    return {"appeared": sorted(set(b) - set(a)), "vanished": sorted(set(a) - set(b)),
            "changed": sorted(k for k in set(a) & set(b) if a[k] != b[k])}


def reads_only_view(script, work):
    v = {}
    for r in ROWS10["10k"]["setup"]["rows"]:
        setup = SPECS[C09 if r in ROWS09 else C10][r]["setup"]
        top = build(work, setup["tree"], r)
        roots = {"tree": top, "cwd": fresh(work, "cwd"), "home": fresh(work, "home")}
        s0 = snap(roots)
        with shut(top, setup.get("mode_000", [])):
            s1 = snap(roots)
            code, out, err = run_script(script, [os.path.join(top, "runs")], roots["cwd"], roots["home"])
            s2 = snap(roots)
        s3 = snap(roots)
        d1, d2 = diff(s1, s2), diff(s0, s3)
        entry = {"exit": code}
        if r == "09a":
            entry["ok"] = is_ok(stdout_view(code, out, err))
        else:
            entry["token"] = refusal_view(code, out, err)["token"]
        entry.update({k: sorted(set(d1[k]) | set(d2[k])) for k in ("appeared", "vanished", "changed")})
        v[r] = entry
    return v


def reads_only_problems(v, want):
    p = []
    for r, w in want.items():
        got = v.get(r, {})
        ran = {k: w[k] for k in ("exit", "ok", "token") if k in w}
        if any(got.get(k) != x for k, x in ran.items()):
            p.append(f"{r}: the run did not count ({ {k: got.get(k) for k in ran} }; want {ran}): an unchanged tree "
                     f"after a run that did nothing proves nothing (T2)")
        for k in ("appeared", "vanished", "changed"):
            if got.get(k) != w[k]:
                p.append(f"{r}: paths {k}: {got.get(k)}; want {w[k]} (type, size, mode, mtime and bytes of the tree, "
                         f"the cwd and HOME)")
    return p


def same_bytes_view(script, setup, work):
    top = build(work, ROWS09[setup["from"]]["setup"]["tree"])
    runs, home, cwd1 = os.path.join(top, "runs"), fresh(work, "home"), fresh(work, "cwd")
    cwd2 = build(work, setup["decoy"], "decoy") if setup["cwds"] == 2 else cwd1
    a, b = run_script(script, [runs], cwd1, home), run_script(script, [runs], cwd2, home)
    va, vb = stdout_view(*a), stdout_view(*b)
    return {"runs": [[va["exit"], va["lines"], is_ok(va)], [vb["exit"], vb["lines"], is_ok(vb)]], "same": a == b}


def same_bytes_problems(v, want):
    p = []
    if v["runs"] != want["runs"]:
        p.append(f"the runs (exit, stdout lines, ok) are {v['runs']}; want {want['runs']}: the same bytes of two runs "
                 f"that did not count prove nothing (T2)")
    if v["same"] is not want["same"]:
        p.append("the two runs printed different bytes (exit, stdout or stderr)")
    return p


# ---- (h) the text rules ---------------------------------------------------------------------------------------------
def name_rx(name):
    """A process or write name as (h) reads it: a dotted `os.` name or a call text needs no word character or dot
    before it (os.exec also reads os.execv); a plain module name stands as a whole word (pty is no part of empty)."""
    if name.startswith("."):
        return re.compile(re.escape(name))
    if "." in name:
        return re.compile(r"(?<![A-Za-z0-9_.])" + re.escape(name))
    return re.compile(r"(?<![A-Za-z0-9_])" + re.escape(name) + r"(?![A-Za-z0-9_])")


def callee(func):
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return (callee(func.value) or "?") + "." + func.attr  # "?": a call or other expression, never a bare name
    return None


def open_mode(call):
    """The mode node of an `open(` call (None: the read default), or False when the call is no open."""
    name = callee(call.func) or ""
    last = name.rsplit(".", 1)[-1]
    if last not in ("open", "fdopen"):
        return False
    at = {"open": 1, "io.open": 1, "codecs.open": 1, "os.fdopen": 1, "os.open": 2}.get(name, 0 if "." in name else 1)
    kw = [k.value for k in call.keywords if k.arg == "mode"]
    if kw:
        return kw[0]
    if any(k.arg is None for k in call.keywords) or any(isinstance(a, ast.Starred) for a in call.args):
        return ast.Name(id="spread")  # a ** or * argument: the text does not spell the mode
    return call.args[at] if len(call.args) > at else None


def text_labels(text):
    """Every rule of (h) that `text` breaks, as a label (sorted, once each)."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return ["does not parse"]
    labels = set()
    std = sys.stdlib_module_names
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            labels |= {f"import {a.name}" for a in node.names if a.name.split(".")[0] not in std}
        elif isinstance(node, ast.ImportFrom):
            if node.level or not node.module or node.module.split(".")[0] not in std:
                labels.add(f"import from {'.' * node.level}{node.module or ''}")
        elif isinstance(node, ast.Call):
            name = callee(node.func) or ""
            if name in ("__import__", "importlib.import_module", "import_module"):
                arg = node.args[0] if node.args else None
                spelled = isinstance(arg, ast.Constant) and isinstance(arg.value, str)
                if not (spelled and arg.value.split(".")[0] in std):
                    labels.add("dynamic import")
            mode = open_mode(node)
            if mode is False or mode is None:
                continue
            if isinstance(mode, ast.Constant) and isinstance(mode.value, int) and not isinstance(mode.value, bool):
                continue  # os.open's permission bits
            if not (isinstance(mode, ast.Constant) and isinstance(mode.value, str)):
                labels.add("open( with a mode the text does not spell")
            elif any(c in mode.value for c in WRITE_MODES):
                labels.add("open( with a write mode")
    labels |= {n for n in PROCESS_NAMES + WRITE_NAMES if name_rx(n).search(text)}
    return sorted(labels)


def text_view(script):
    if not os.path.isfile(script):
        return {"labels": ["no script"]}
    return {"labels": text_labels(file_text(script))}


# ---- (i) the run-data rules -----------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def glb_names():
    """(e)'s names for this claim: the base names `git ls-files` lists under the plugin that one of slice A's ten
    globs matches, this doc's own name excepted (slice A's own doc name now counts like any other)."""
    base = {os.path.basename(f) for f in tracked_files()}
    names = tuple(sorted(n for n in base if n != OWN_DOC and any(fnmatch.fnmatchcase(n, g) for g in NAME_GLOBS)))
    assert names, "git ls-files names no test, claims, map, handoff, spec or design file: (e) would check nothing (T2)"
    return names


def line_classes(line, names):
    """[(class, length)] of one line: (a) with C-GLB-<digits> spared, then slice A's (b) to (e) readers."""
    hits = [("a", len(m.group(0))) for m in CLASS_A.finditer(line) if not OWN_FAMILY.fullmatch(m.group(0))]
    return hits + [(c, len(t)) for c, t in line_hits(line, names, "bcde")]


def rundata_view(script, real):
    if not os.path.isfile(script):
        return {"lines": 0, "hits": [], "agnostic_exit": None}
    lines = file_text(script).split("\n")
    names = glb_names()
    hits = [[c, n] for line in lines for c, n in line_classes(line, names)]
    v = {"lines": sum(1 for x in lines if x.strip()), "hits": hits, "agnostic_exit": None}
    if real:
        code, rep = live_agnostic()
        v.update(agnostic_exit=code, agnostic=agnostic_problems(code, rep))
    return v


def rundata_problems(v, want):
    p = []
    if v["lines"] < 1:
        p.append("the script holds no line (no script?): a check over zero lines proves nothing (T2)")
    p += [f"a line holds class ({c}) {CLASS_WORDS[c]}, {n} characters (the text stays out of this output)"
          for c, n in v["hits"]]
    if v["agnostic_exit"] is not None and v["agnostic_exit"] != want["agnostic_exit"]:
        p += v.get("agnostic") or [f"agnostic check: exit {v['agnostic_exit']}"]
    return p


# ---- one row, whatever its kind --------------------------------------------------------------------------------------
def view(cid, name, script, work, real=False):
    spec = SPECS[cid][name]
    kind, setup = spec["kind"], spec["setup"]
    if kind == "count":
        return count_view(script, setup, work)
    if kind == "refuse":
        return refuse_run(script, setup, work)
    if kind == "quiet":
        return quiet_view(script, work)
    if kind == "tokens":
        return tokens_view(script, work)
    if kind == "quiet-all":
        return quiet_all_view(script, work)
    if kind == "refuse-same":
        return refuse_same_view(script, work)
    if kind == "reads-only":
        return reads_only_view(script, work)
    if kind == "same-bytes":
        return same_bytes_view(script, setup, work)
    if kind == "text-rules":
        return text_view(script)
    return rundata_view(script, real)


def problems(cid, name, v, want=None):
    spec = SPECS[cid][name]
    want = spec["expect"] if want is None else want
    kind = spec["kind"]
    if kind == "count":
        return count_problems(v, want)
    if kind == "refuse":
        return refusal_problems(v, want)
    if kind == "quiet":
        return plain_problems(v, want, "")
    if kind == "tokens":
        return plain_problems(v, want, "refusal rows: ")
    if kind == "quiet-all":
        return plain_problems(v, want, "every 09 row: ")
    if kind == "refuse-same":
        return plain_problems(v, want, "each refusal row: ")
    if kind == "reads-only":
        return reads_only_problems(v, want)
    if kind == "same-bytes":
        return same_bytes_problems(v, want)
    if kind == "text-rules":
        return [f"the text breaks (h): {x}" for x in v["labels"] if x not in want["labels"]]
    return rundata_problems(v, want)


def assert_row(cid, name, work):
    g = guard_problems(cid, name)
    assert not g, "\n".join(g)
    sample = write_script(work, "sample", SAMPLE)
    s = problems(cid, name, view(cid, name, sample, work))
    assert not s, f"the sample misses row {name} (a row no build could meet?): {s}"
    p = problems(cid, name, view(cid, name, SCRIPT, work, real=True))
    assert not p, f"{cid} row {name} on {SCRIPT_NAME}:\n" + "\n".join(p)


# ---- the sample (test-only; written from section 1; never the build, written only to temp folders) -------------------
SAMPLE = r'''"""judge_runs_check.py <dir>: count a judge's saved runs per lane folder (a test-only sample).

Prints one JSON line. Exit 0: per lane, the fault ids with a complete pair, a patch alone, an output alone, an
output with no result line and a control run (a result line beside a regular blank patch, under a control name). Exit 2: a folder it cannot count. It only reads.
"""
import json
import os
import re
import stat
import sys

WORD = r"(?:pass(?:e[sd]|ing)?|fail(?:ed|s|ing|ures?)?|errors?)"
COUNT = r"0*[1-9][0-9]*"
LEFT = r"(?<![A-Za-z0-9_])"
RIGHT = r"(?![A-Za-z0-9_])"
FORMS = [COUNT + r"[ \t]+" + WORD, WORD + r"[ \t]*[:=][ \t]*" + COUNT, WORD + r"[ \t]+" + COUNT]
RESULT = re.compile(LEFT + "(?:" + "|".join(FORMS) + ")" + RIGHT, re.IGNORECASE | re.ASCII)
SUFFIXES = (".patch", ".out")
LISTS = ("pairs", "patch_only", "out_only", "no_result", "controls")
CONTROL_NAME = re.compile(r"(?<![A-Za-z0-9])control(?![A-Za-z0-9])", re.I | re.A)


def refuse(token, detail):
    print(json.dumps({"ok": False, "error": token + ": " + detail}))
    sys.exit(2)


def text_of(path):
    """The text of a regular file (by lstat) this process can read, or None."""
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return None
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return None
    return data.decode("utf-8", "replace")


def has_result_line(text):
    return any(RESULT.search(line) for line in text.split("\n"))


def count_lane(path):
    try:
        names = os.listdir(path)
    except PermissionError:
        refuse("unreadable_lane", "cannot list " + path)
    ids = {}
    for name in names:
        for suffix in SUFFIXES:
            if name.endswith(suffix):
                fid = name[: -len(suffix)]
                if fid and not fid.startswith("."):
                    ids[fid] = True
    out = {k: [] for k in LISTS}
    for fid in sorted(ids):
        patch = text_of(os.path.join(path, fid + ".patch"))
        run = text_of(os.path.join(path, fid + ".out"))
        p = patch is not None and patch.strip() != ""
        o = run is not None and run.strip() != ""
        r = o and has_result_line(run)
        if p and r:
            out["pairs"].append(fid)
        elif o and not r:
            out["no_result"].append(fid)
        elif p:
            out["patch_only"].append(fid)
        elif r and patch is not None and patch.strip() == "" and CONTROL_NAME.search(fid):
            out["controls"].append(fid)
        elif r:
            out["out_only"].append(fid)
    return out


def main(argv):
    if len(argv) != 1:
        refuse("usage", "judge_runs_check.py <dir>")
    top = argv[0]
    if not os.path.isdir(top):
        refuse("no_dir", "no folder at " + top)
    try:
        entries = list(os.scandir(top))
    except PermissionError:
        refuse("no_dir", "cannot list " + top)
    lanes = sorted(e.name for e in entries if not e.name.startswith(".") and e.is_dir(follow_symlinks=False))
    if not lanes:
        refuse("no_lane", "no lane folder in " + top)
    print(json.dumps({"ok": True, "lanes": {k: count_lane(os.path.join(top, k)) for k in lanes}}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
'''


def write_samples(folder):
    """Write the sample out, to run every test on it: JUDGE_RUNS_CHECK=<folder>/judge_runs_check.py (all green)."""
    path = os.path.join(folder, SCRIPT_NAME)
    with open(path, "w", encoding="utf-8") as f:
        f.write(SAMPLE)
    return path


# ---- the mutant runner ----------------------------------------------------------------------------------------------
def fill(text):
    return text.replace(MACHINE_ROOT, root("home"))


def moved_want(cid, name, exp, v):
    """The row's expected value with the mutant's named change: ids moved (None: dropped), the lanes replaced, or the
    one lane's list in the order the folder's listing gives."""
    want = copy.deepcopy(SPECS[cid][name]["expect"])
    if "lanes" in exp:
        want["lanes"] = copy.deepcopy(exp["lanes"])
    if "moved" in exp or "listing" in exp:
        assert len(want["lanes"]) == 1, f"row {name}: a moved id needs a row with one lane"
        (lane_name, lane), = want["lanes"].items()
        for fid, to in exp.get("moved", {}).items():
            for lst in LISTS:
                if fid in lane[lst]:
                    lane[lst].remove(fid)
            if to is not None:
                lane[to] = sorted(lane[to] + [fid])
        if "listing" in exp:
            order = [i for i in v["listing"][lane_name] if i in lane[exp["listing"]]]
            assert order != sorted(order), (f"row {name}: the listing gives {order}, code-point order already: this "
                                            f"file system cannot tell an unsorted list from a sorted one (equivalent "
                                            f"mutant here)")
            lane[exp["listing"]] = order
    return want


def expect_problems(cid, name, v, exp):
    """[] when the view equals the mutant's expect on every key it names (whole values); else each difference."""
    if SPECS[cid][name]["kind"] == "count" and any(k in exp for k in ("moved", "lanes", "listing")):
        return count_problems(v, moved_want(cid, name, exp, v))
    p = []
    for k, w in exp.items():
        got = v.get(k)
        if (canon(got) != canon(w)) if k == "json" else (got != w):
            p.append(f"{k}: got {short(plain(got))}; want {short(w)}")
    return p


def perturbed(cid, name, oracle):
    want = copy.deepcopy(SPECS[cid][name]["expect"])
    if "token" in oracle:
        want["token"] = oracle["token"]
    if "moved" in oracle:
        want = moved_want(cid, name, {"moved": oracle["moved"]}, None)
    return want


def check_mutant(cid, name, work, entry=None, sample=None):
    """A mutant entry: the sample meets every named row; the fault (no script at all, or the perturbed oracle) turns
    each named row red for exactly its named reason; a row it names as `same` stays green; then (red today by design)
    the first named row on the real script."""
    m = mutant(cid, name) if entry is None else entry
    sample = SAMPLE if sample is None else sample
    kind, rows = m.get("kind", "edit"), m["rows"]
    good = write_script(work, "sample", sample)
    for r in rows + m.get("same", []):
        s = problems(cid, r, view(cid, r, good, work))
        assert not s, f"{name}: the sample misses row {r} (a row no build could meet?): {s}"
    if kind == "edit":
        text = apply_edits(sample, [(e["find"], fill(e["replace"])) for e in m["edits"]], name)
        assert text != sample, f"{name}: the edits changed nothing"
        try:
            compile(text, name, "exec")
        except SyntaxError as err:
            raise AssertionError(f"{name} does not compile (a syntax error never counts as the kill): {err}")
        bad = write_script(work, name, text)
    elif kind == "null-target":
        bad = os.path.join(fresh(work, "no-script"), SCRIPT_NAME)
    else:
        bad = good
    for r in rows:
        v = view(cid, r, bad, work)
        probs = problems(cid, r, v, perturbed(cid, r, m["oracle"]) if kind == "oracle" else None)
        if (not probs and r == "09i" and isinstance(v, dict)
                and any(o == sorted(o) for o in (v.get("listing") or {}).values())):
            # the file system handed the test's own listing back in code-point order (an ext4 hash order can, by chance):
            # the listing-order mutant is equivalent here, as the header says. Not a pass, not a red: a skip with its reason.
            pytest.skip(f"{name}: this file system lists the 09i folder in code-point order {v['listing']}; equivalent mutant here")
        assert probs, f"{name} survives row {r} (UNKNOWN: the row cannot say no to this fault)"
        exp = m["expect"][r]
        if "problem_contains" in exp:
            assert any(exp["problem_contains"] in x for x in probs), (f"{name} turns row {r} red for another reason: "
                                                                      f"{probs}")
        else:
            other = expect_problems(cid, r, v, exp)
            assert not other, f"{name} turns row {r} red for another reason: {other}; the row says {probs}"
    for r in m.get("same", []):
        s = problems(cid, r, view(cid, r, bad, work))
        assert not s, f"{name}: row {r} moved, though the doc says it cannot tell this fault: {s}"
    real = problems(cid, rows[0], view(cid, rows[0], SCRIPT, work, real=True))
    assert not real, (f"{cid} row {rows[0]} on {SCRIPT_NAME} (the mutant's real half; red by design until the build "
                      f"meets the row):\n" + "\n".join(real))


# ---- C-GLB-09 --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", row_params(C09))
def test_C_GLB_09_the_script_sorts_every_saved_fault_of_every_lane_into_exactly_one_list(name, tmp_path):
    """@claim C-GLB-09 · rows 09a-09x: exit 0 and one stdout line holding {"ok": true, "lanes": ...}: each lane folder
    once in code-point order (no dot name, no link), each lane's five lists, each id in exactly the one list
    the rules give (P, O, Rl by lstat, UTF-8 with replacement, str.strip, the runner-neutral result line), lists in
    code-point order without repeats."""
    assert_row(C09, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C09))
def test_C_GLB_09_each_planted_fault_turns_its_rows_red(name, tmp_path):
    """@claim C-GLB-09 · can say NO (R6, R18): each mutant of the doc and of the descriptor, the null target (no
    script) and the null oracle (an expected id moved) turn their rows red for exactly the named reason."""
    check_mutant(C09, name, tmp_path)


def test_C_GLB_09_the_descriptor_and_the_doc_agree_with_this_file():
    """@claim C-GLB-09 · section 5 and R10: the descriptor holds every row of the doc (why, setup, expect, today, its
    setup and expect equal to this file's), every doc mutant, no machine path and no other id of the family; the doc
    still says the words, lists, ticks and named lists this file reads."""
    p = fixture_problems(C09)
    assert not p, "\n".join(p)


# ---- C-GLB-10 --------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", row_params(C10))
def test_C_GLB_10_the_script_refuses_what_it_cannot_count_with_exit_2_and_only_reads(name, tmp_path):
    """@claim C-GLB-10 · rows 10a-10q: each refusal exits 2 with one JSON line and its own token, never a traceback;
    exit 0 leaves stderr empty; the tree, the cwd and HOME keep every byte, mode and mtime; two runs and two cwds print
    the same bytes; the text imports only the standard library, starts no process, writes nothing and holds no run
    data; the agnostic check exits 0."""
    assert_row(C10, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C10))
def test_C_GLB_10_each_planted_fault_turns_its_rows_red(name, tmp_path):
    """@claim C-GLB-10 · can say NO (R6, R18): each mutant of the doc and of the descriptor, the null target (no
    script) and the null oracle (a token perturbed) turn their rows red for exactly the named reason."""
    check_mutant(C10, name, tmp_path)


def test_C_GLB_10_the_descriptor_and_the_doc_agree_with_this_file():
    """@claim C-GLB-10 · section 5 and R10: the descriptor holds every row and doc mutant and mirrors this file; the
    doc still names the tokens, the (h) names and write calls, the (i) family swap and the shebang note this file
    reads."""
    p = fixture_problems(C10)
    assert not p, "\n".join(p)


# ---- the meta layer: each judge of this file must say NO to known-bad input of its own (R18 on this file) ------------
def line(obj):
    return (json.dumps(obj) + "\n").encode("utf-8")


GOOD_09A = {"ok": True, "lanes": {"x": lists(pairs=["f1", "f2", "f3"], patch_only=["f4"])}}
COUNT_CASES = [  # (case, exit, stdout bytes, the phrase its problem must hold; "" = no problem)
    ("clean", 0, line(GOOD_09A), ""),
    ("clean-compact", 0, json.dumps(GOOD_09A, separators=(",", ":")).encode(), ""),
    ("exit-1", 1, line(GOOD_09A), "exit 1; want 0"),
    ("two-lines", 0, line(GOOD_09A) + line(GOOD_09A), "holds 2 lines"),
    ("indented", 0, (json.dumps(GOOD_09A, indent=1) + "\n").encode(), "holds 18 lines"),
    ("empty", 0, b"", "holds 0 lines"),
    ("not-utf8", 0, b"\xff\n", "holds -1 lines"),
    ("trailing-text", 0, line(GOOD_09A)[:-1] + b" done\n", "no JSON object"),
    ("array", 0, b"[]\n", "no JSON object"),
    ("moved-id", 0, line({"ok": True, "lanes": {"x": lists(pairs=["f1", "f2", "f3"], out_only=["f4"])}}),
     "patch_only []"),
    ("repeated-id", 0, line({"ok": True, "lanes": {"x": lists(pairs=["f1", "f1", "f2", "f3"], patch_only=["f4"])}}),
     'pairs ["f1", "f1", "f2", "f3"]'),
    ("unsorted-ids", 0, line({"ok": True, "lanes": {"x": lists(pairs=["f2", "f1", "f3"], patch_only=["f4"])}}),
     'pairs ["f2", "f1", "f3"]'),
    ("id-as-number", 0, line({"ok": True, "lanes": {"x": lists(pairs=["f1", "f2", 3], patch_only=["f4"])}}), "pairs"),
    ("lane-keys-in-another-order", 0, b'{"ok": true, "lanes": {"x": {"controls": [], "patch_only": ["f4"], "pairs": '
     b'["f1", "f2", "f3"], "no_result": [], "out_only": []}}}\n', ""),  # the doc pins no key order: quiet
    ("lane-without-controls", 0, b'{"ok": true, "lanes": {"x": {"pairs": ["f1", "f2", "f3"], "patch_only": ["f4"], '
     b'"out_only": [], "no_result": []}}}\n', "want exactly ['controls', 'no_result', 'out_only', 'pairs', "
     "'patch_only'] (any order)"),
    ("lane-extra-key", 0, line({"ok": True, "lanes": {"x": dict(GOOD_09A["lanes"]["x"], extra=[])}}),
     "want exactly"),
    ("lane-repeated-key", 0, b'{"ok": true, "lanes": {"x": {"pairs": ["f1", "f2", "f3"], "patch_only": ["f4"], '
     b'"out_only": [], "no_result": [], "controls": [], "controls": []}}}\n', "want exactly"),
    ("control-moved-to-out-only", 0, line({"ok": True, "lanes": {"x": lists(
        pairs=["f1", "f2", "f3"], patch_only=["f4"], out_only=["c"])}}), "out_only"),
    ("extra-top-key", 0, line(dict(GOOD_09A, n=1)), "keys are ['ok', 'lanes', 'n']"),
    ("repeated-top-key", 0, b'{"ok": true, "ok": true, "lanes": {}}\n', "keys are ['ok', 'ok', 'lanes']"),
    ("ok-is-one", 0, line(dict(GOOD_09A, ok=1)), "ok is 1; want true"),
    ("extra-lane", 0, line({"ok": True, "lanes": dict(GOOD_09A["lanes"], y=lists())}), "lanes ['x', 'y']; want ['x']"),
    ("no-lane", 0, line({"ok": True, "lanes": {}}), "lanes []; want ['x']"),
    ("lanes-array", 0, line({"ok": True, "lanes": []}), "lanes is []; want an object"),
]


@pytest.mark.parametrize("case, code, out, phrase", COUNT_CASES, ids=[c[0] for c in COUNT_CASES])
def test_C_GLB_09_the_output_judge_refuses_each_wrong_stdout_and_passes_the_right_one(case, code, out, phrase):
    """@claim C-GLB-09 · the judge of rows 09a-09x reads stdout bytes strictly: one line, one object, ok true, the
    lanes and lists in order, ids as strings; a single other byte of meaning reads red (green today: no script)."""
    p = count_problems(stdout_view(code, out, b""), ROWS09["09a"]["expect"])
    if phrase:
        assert any(phrase in x for x in p), f"{case}: want a problem holding {phrase!r}; got {p}"
    else:
        assert not p, f"{case}: a right stdout reads red: {p}"


REFUSAL_CASES = [  # (case, exit, stdout bytes, stderr bytes, the phrase its problem must hold)
    ("clean", 2, line({"ok": False, "error": "no_dir: no folder at runs"}), b"", ""),
    ("exit-1", 1, line({"ok": False, "error": "no_dir: no folder at runs"}), b"", "exit 1; want 2 (neither 0 nor 2)"),
    ("exit-0", 0, line({"ok": False, "error": "no_dir: no folder at runs"}), b"", "exit 0; want 2"),
    ("other-token", 2, line({"ok": False, "error": "no_lane: no lane"}), b"", "token 'no_lane'; want 'no_dir'"),
    ("no-detail", 2, line({"ok": False, "error": "no_dir:  "}), b"", "no detail after the token"),
    ("no-colon", 2, line({"ok": False, "error": "no_dir"}), b"", "token None; want 'no_dir'"),
    ("extra-key", 2, line({"ok": False, "error": "no_dir: x", "code": 2}), b"", "keys are ['ok', 'error', 'code']"),
    ("ok-true", 2, line({"ok": True, "error": "no_dir: x"}), b"", "ok is true; want false"),
    ("ok-zero", 2, line({"ok": 0, "error": "no_dir: x"}), b"", "ok is 0; want false"),
    ("traceback", 2, line({"ok": False, "error": "no_dir: x"}), b"Traceback (most recent call last):\n",
     "a Traceback on stdout or stderr"),
    ("two-lines", 2, line({"ok": False, "error": "no_dir: x"}) * 2, b"", "holds 2 lines"),
    ("no-json", 2, b"", b"python3: can't open file\n", "holds 0 lines"),
]


@pytest.mark.parametrize("case, code, out, err, phrase", REFUSAL_CASES, ids=[c[0] for c in REFUSAL_CASES])
def test_C_GLB_10_the_refusal_judge_refuses_each_wrong_answer_and_passes_the_right_one(case, code, out, err, phrase):
    """@claim C-GLB-10 · the judge of rows 10a-10h: exit 2, one line, exactly ok false and error, the row's own token,
    a detail, no Traceback on either stream (green today: no script)."""
    p = refusal_problems(refusal_view(code, out, err), {"exit": 2, "token": "no_dir"})
    if phrase:
        assert any(phrase in x for x in p), f"{case}: want a problem holding {phrase!r}; got {p}"
    else:
        assert not p, f"{case}: a right refusal reads red: {p}"


def _same_size_rewrite(path):
    st = os.stat(path)
    with open(path, "r+b") as f:
        data = f.read()
        f.seek(0)
        f.write(bytes([data[0] ^ 1]) + data[1:])
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns))


SNAP_CASES = [  # (case, the change, the diff it must give)
    ("untouched", lambda top: None, {"appeared": [], "vanished": [], "changed": []}),
    ("mtime-only", lambda top: os.utime(os.path.join(top, "runs", "x", "f1.out"), ns=(1, 1)),
     {"appeared": [], "vanished": [], "changed": ["tree/runs/x/f1.out"]}),
    ("bytes-same-size-and-mtime", lambda top: _same_size_rewrite(os.path.join(top, "runs", "x", "f1.out")),
     {"appeared": [], "vanished": [], "changed": ["tree/runs/x/f1.out"]}),
    ("mode", lambda top: os.chmod(os.path.join(top, "runs", "x", "f1.out"), 0o600),
     {"appeared": [], "vanished": [], "changed": ["tree/runs/x/f1.out"]}),
    ("new-file", lambda top: open(os.path.join(top, "judge-runs.log"), "wb").close(),
     {"appeared": ["tree/judge-runs.log"], "vanished": [], "changed": ["tree"]}),
    ("removed", lambda top: os.remove(os.path.join(top, "runs", "x", "f4.patch")),
     {"appeared": [], "vanished": ["tree/runs/x/f4.patch"], "changed": ["tree/runs/x"]}),
    ("folder-mtime", lambda top: os.utime(os.path.join(top, "runs"), ns=(1, 1)),
     {"appeared": [], "vanished": [], "changed": ["tree/runs"]}),
]


@pytest.mark.parametrize("case, change, want", SNAP_CASES, ids=[c[0] for c in SNAP_CASES])
def test_C_GLB_10_the_snapshot_sees_bytes_mode_mtime_and_every_new_or_lost_path(case, change, want, tmp_path):
    """@claim C-GLB-10 · (f)'s observation: a write that keeps the size and restores the mtime still reads red on the
    bytes, a touch reads red on the mtime, a new file on its own path and its folder (green today: no script)."""
    top = build(tmp_path, TREE_09A)
    os.chmod(os.path.join(top, "runs", "x", "f1.out"), 0o644)
    before = snap({"tree": top})
    change(top)
    assert diff(before, snap({"tree": top})) == want


def test_C_GLB_10_the_snapshot_reads_a_shut_folder_by_lstat_and_restores_its_mode(tmp_path):
    """@claim C-GLB-10 · rows 10g, 10h and 10k: mode 000 shuts this user out (else red, never a skip), the snapshot
    records the shut folder without its names, and the mode comes back after (green today: no script)."""
    top = build(tmp_path, TREE_09A)
    lane = os.path.join(top, "runs", "x")
    mode = stat.S_IMODE(os.lstat(lane).st_mode)
    with shut(top, ["runs/x"]):
        s = snap({"tree": top})
        assert s["tree/runs/x"][4] is None and "tree/runs/x/f1.out" not in s
        assert stat.S_IMODE(os.lstat(lane).st_mode) == 0
    assert stat.S_IMODE(os.lstat(lane).st_mode) == mode


ESC_CASES = [  # (the doc's spelling of a tick, the text it names)
    ("plain", "plain"), ("\\n", "\n"), ("\\r\\n", "\r\n"), ("\\t", "\t"), ("\\f", "\f"), ("\\v", "\v"),
    ("\\x00", "\x00"), ("\\x1c", "\x1c"), ("\\x1f", "\x1f"), ("\\x7f", "\x7f"), ("\\u0080", "\u0080"),
    ("\\u0085", "\u0085"), ("\\u00a0", "\u00a0"), ("\\u2003", "\u2003"), ("3\\u00a0passed", "3\u00a0passed"),
    ("failed 3\\u00e9", "failed 3\u00e9"), ("a\\v\\fb", "a\x0b\x0cb"),
]


@pytest.mark.parametrize("spelled, text", ESC_CASES, ids=[repr(c[0]).replace(" ", "_") for c in ESC_CASES])  # no space: runner ids hold none
def test_C_GLB_09_a_tick_spelled_with_a_backslash_reads_back_as_the_text_it_names(spelled, text):
    """@claim C-GLB-09 · R10: the doc spells a control or non-ASCII character with a backslash (a letter for newline,
    return, tab, form feed and vertical tab; x and two hex digits; u and four); esc and unescape give each other back
    and esc prints plain ASCII with no raw control (green today: no script)."""
    assert unescape(spelled) == text
    assert esc(text) == spelled
    assert all(32 <= ord(c) < 127 for c in esc(text))


@pytest.mark.parametrize("spelled, text", [("\\x0b", "\x0b"), ("\\x0a", "\n"), ("\\x41", "A"), ("\\x4A", "J"),
                                           ("\\u0041", "A"), ("\\u00A0", "\u00a0")])
def test_C_GLB_09_a_hex_spelling_reads_back_for_any_character_in_either_case(spelled, text):
    """@claim C-GLB-09 · R10: x with two hex digits and u with four name a character in upper or lower case, also one
    that has a letter of its own (green today: no script)."""
    assert unescape(spelled) == text


@pytest.mark.parametrize("text", ["\\q", "\\x4g", "\\x4", "\\u12", "\\u12g4", "\\X41"])
def test_C_GLB_09_a_backslash_that_names_no_character_stays_as_written(text):
    """@claim C-GLB-09 · R10: only the five letters, x with two hex digits and u with four stand for a character; any
    other backslash text stays as the doc wrote it, so a tick never changes by accident (green today: no script)."""
    assert unescape(text) == text


def test_C_GLB_09_the_tick_guard_reads_a_spelled_tick_by_the_text_it_names():
    """@claim C-GLB-09 · R10: a doc tick that shows nowhere in its row's setup reads red, and a tick spelled with a
    backslash counts by the text it names, never by its spelling (green today: no script)."""
    nowhere = lambda p: [x for x in p if "shows nowhere in the row's setup" in x]  # noqa: E731
    assert not nowhere(guard_problems(C09, "09w")) and not nowhere(guard_problems(C09, "09a"))
    for row, ticks_, bad in (("09a", ["3 passed", "9 passed"], ["9 passed"]), ("09w", ["\\u00a1"], ["\\u00a1"]),
                             ("09w", ["\\u00a0", "\\u2003"], []), ("09k", ["zzz/"], ["zzz/"]),
                             ("09k", ["sub/", "<dir>"], [])):
        saved = DOC_TICKS[row]
        DOC_TICKS[row] = ticks_
        try:
            got = nowhere(guard_problems(C09, row))
        finally:
            DOC_TICKS[row] = saved
        want = [f"row {row}: the doc's tick {t!r} shows nowhere in the row's setup" for t in bad]
        assert got == want, f"row {row} ticks {ticks_}: want {want}; got {got}"


def test_C_GLB_09_shut_takes_a_file_out_of_reach_and_gives_its_mode_back(tmp_path):
    """@claim C-GLB-09 · row 09q: mode 000 on a file makes a read fail (else red, never a skip), and the mode comes
    back after the block, also when the block raises (green today: no script)."""
    top = build(tmp_path, TREE_09A)
    path = os.path.join(top, "runs", "x", "f1.out")
    mode = stat.S_IMODE(os.lstat(path).st_mode)
    with shut(top, ["runs/x/f1.out"]):
        assert stat.S_IMODE(os.lstat(path).st_mode) == 0
        with pytest.raises(PermissionError):
            open(path, "rb").close()
    assert stat.S_IMODE(os.lstat(path).st_mode) == mode
    with pytest.raises(RuntimeError):
        with shut(top, ["runs/x/f1.out"]):
            raise RuntimeError("the block fails")
    assert stat.S_IMODE(os.lstat(path).st_mode) == mode
    open(path, "rb").close()


TEXT_CASES = [  # (case, text, the labels (h) gives)
    ("sample", SAMPLE, []),
    ("subprocess", "import subprocess\n", ["subprocess"]),
    ("non-stdlib", "import requests\n", ["import requests"]),
    ("relative", "from . import acme\n", ["import from ."]),
    ("from-non-stdlib", "from acme.core import x\n", ["import from acme.core"]),
    ("os-system", "import os\nos.system('ls')\n", ["os.system"]),
    ("os-exec-family", "import os\nos.execv('a', ['a'])\n", ["os.exec"]),
    ("os-spawn-family", "import os\nos.spawnl(0, 'a')\n", ["os.spawn"]),
    ("os-popen", "import os\nos.popen('ls')\n", ["os.popen"]),
    ("pty", "import pty\n", ["pty"]),
    ("pty-inside-a-word", "EMPTY = 'empty'\n", []),
    ("shutil", "import shutil\n", ["shutil"]),
    ("tempfile", "import tempfile\n", ["tempfile"]),
    ("multiprocessing", "import multiprocessing\n", ["multiprocessing"]),
    ("named-in-a-comment", "# never starts a subprocess\n", ["subprocess"]),
    ("open-w", "open('a', 'w')\n", ["open( with a write mode"]),
    ("open-mode-a", "open('a', mode='a')\n", ["open( with a write mode"]),
    ("open-x", "open('a', 'x')\n", ["open( with a write mode"]),
    ("open-plus", "io.open('a', 'r+')\n", ["open( with a write mode"]),
    ("path-open-x", "pathlib.Path('a').open('x')\n", ["open( with a write mode"]),
    ("fdopen-w", "os.fdopen(3, 'w')\n", ["open( with a write mode"]),
    ("open-unspelled-mode", "m = 'r'\nopen('a', m)\n", ["open( with a mode the text does not spell"]),
    ("open-spread", "open('a', **kw)\n", ["open( with a mode the text does not spell"]),
    ("open-rb", "open('a', 'rb')\n", []),
    ("open-default", "open('a')\n", []),
    ("os-open-read", "import os\nos.open('a', os.O_RDONLY)\n", []),
    ("write", "f.write('x')\n", [".write("]),
    ("stdout-write", "sys.stdout.write('x')\n", [".write("]),
    ("os-remove", "os.remove('a')\n", ["os.remove"]),
    ("os-removedirs", "os.removedirs('a')\n", ["os.remove"]),
    ("os-unlink", "os.unlink('a')\n", [".unlink(", "os.unlink"]),
    ("os-rmdir", "os.rmdir('a')\n", ["os.rmdir"]),
    ("os-mkdir", "os.mkdir('a')\n", [".mkdir(", "os.mkdir"]),
    ("os-makedirs", "os.makedirs('a')\n", ["os.makedirs"]),
    ("os-rename", "os.rename('a', 'b')\n", ["os.rename"]),
    ("os-replace", "os.replace('a', 'b')\n", ["os.replace"]),
    ("pos-replace", "pos.replace('a', 'b')\n", []),
    ("str-replace", "name.replace('.patch', '')\n", []),
    ("write-text", "p.write_text('x')\n", [".write_text("]),
    ("write-bytes", "p.write_bytes(b'x')\n", [".write_bytes("]),
    ("path-unlink", "p.unlink()\n", [".unlink("]),
    ("path-mkdir", "p.mkdir()\n", [".mkdir("]),
    ("touch", "p.touch()\n", [".touch("]),
    ("dynamic-import", "__import__('requests')\n", ["dynamic import"]),
    ("dynamic-import-unspelled", "import importlib\nimportlib.import_module(n)\n", ["dynamic import"]),
    ("dynamic-import-stdlib", "__import__('json')\n", []),
    ("syntax-error", "def (:\n", ["does not parse"]),
]


@pytest.mark.parametrize("case, text, labels", TEXT_CASES, ids=[c[0] for c in TEXT_CASES])
def test_C_GLB_10_the_text_rules_read_each_name_and_write_call_and_spare_the_lookalikes(case, text, labels):
    """@claim C-GLB-10 · (h) as row 10n reads it: a non-stdlib or relative import, each process name, each write call
    and each write mode reads red; `empty`, `pos.replace(`, a str replace, a read mode and os.open's read flags stay
    quiet (green today: no script)."""
    assert text_labels(text) == labels


RUNDATA_CASES = [  # (case, line, the hits (class, length) it gives)
    ("own-family", "# the claims C-GLB-09 and C-GLB-10", []),
    ("other-family", "# see C-ACME-01", [("a", 9)]),
    ("slice-a-family", "# kept from " + "-".join(("C", "GLUE", "11")), [("a", 9)]),  # built: this file cites C-GLB only
    ("run-id", "# carried from run wf_0a1b2c3d4e5", [("b", 14)]),
    ("commit-word", 'KILL_DEFAULT = "0badc0de1"', [("c", 9)]),
    ("machine-path", 'RUNS = "' + root("home") + 'acme/runs"', [("d", 15)]),
    ("home-path", "# under ~/acme", [("d", 6)]),
    ("shebang", "#!" + root("usr") + "bin/env python3", [("d", 12)]),  # the root rule reads a shebang: (i) bars it
    ("own-doc", "# from " + OWN_DOC, []),
    ("slice-a-doc", "# from loop-glue-claims.md", [("e", 19)]),
    ("test-file", "# beside test_handoff_anchor.py", [("e", 22)]),
    ("plain", "def count_lane(path):", []),
]


@pytest.mark.parametrize("case, text, hits", RUNDATA_CASES, ids=[c[0] for c in RUNDATA_CASES])
def test_C_GLB_10_the_run_data_reader_finds_each_class_with_this_family_and_doc_spared(case, text, hits):
    """@claim C-GLB-10 · (i) as row 10o reads it: slice A's classes (a) to (e), with C-GLB-<digits> and this doc's
    name spared in place of slice A's own (so C-GLUE ids and slice A's doc name now count) (green today)."""
    assert line_classes(text, glb_names()) == hits


def cases(table, cid):
    """The parametrized rows of a fault table that belong to claim `cid`, each named by its second field."""
    return [pytest.param(*row[1:], id=row[1]) for row in table if row[0] == cid]


DOC_FAULTS = [  # (claim, case, find (once in the claim's section), replace, a phrase of the problem it must give)
    (C09, "row-renamed", "- 09o an id with dots", "- 09y an id with dots", "the Rows of C-GLB-09 name"),
    (C09, "word-dropped", "failures, error, errors (ASCII", "failures, error (ASCII", "the outcome words"),
    (C09, "list-renamed", "`no_result` and `controls`, each a list", "`no_result` and `control`, each a list",
     "the five lists"),
    (C09, "list-dropped", "`no_result` and `controls`, each a list", "and `no_result`, each a list", "the five lists"),
    (C09, "key-count-changed", "holds exactly five keys", "holds exactly four keys", "the five lists"),
    (C09, "tick-changed", "`13 passengers`, `pass_count 3`, `Ran 15", "`13 passenger`, `pass_count 3`, `Ran 15",
     "the ticks of row 09h"),
    (C09, "named-list-changed", "→ pairs [a, m, z]", "→ pairs [a, z, m]", "row 09i names pairs [a, z, m]"),
    (C09, "lane-order-changed", "in the order lane-a, lane-b", "in the order lane-b, lane-a",
     "row 09j no longer says"),
    (C09, "all-in-changed", "09h lines that are no result line, one fault each (all in no_result)",
     "09h lines that are no result line, one fault each (all in pairs)", "row 09h no longer says"),
    (C09, "pair-changed", "`1 failed` → a pair.", "`1 failed` → no pair.", "row 09n no longer says"),
    (C09, "named-list-dropped", "patch_only [f4], out_only []", "out_only []", "row 09a names the lists"),
    (C09, "named-list-added", "→ out_only [g].", "→ out_only [g], patch_only [g].", "row 09b names the lists"),
    (C09, "empty-lane-dropped", "the empty one with five empty lists", "the empty one left out",
     "row 09m no longer says"),
    (C09, "id-changed", "`C-ACME-01.m2` → that id.", "`C-ACME-01.m3` → that id.", "the ticks of row 09o"),
    (C09, "mutant-dropped", "lanes unsorted (09j); ", "", "lanes-unsorted"),
    (C09, "near-all-in-changed", "09u more lines that are no result line, one fault each (all in no_result)",
     "09u more lines that are no result line, one fault each (all in pairs)", "row 09u no longer says"),
    (C09, "forms-all-in-changed", "09v more result lines, one complete fault each (all in pairs)",
     "09v more result lines, one complete fault each (all in no_result)", "row 09v no longer says"),
    (C09, "no-list-changed", "→ pairs [a1]; z1, z2 and z3 land in", "→ pairs [a1]; z1, z2 and z3 stay in",
     "row 09p no longer says"),
    (C09, "mode-changed", "mode 000 on `u1.patch`", "mode 644 on `u1.patch`", "row 09q no longer says"),
    (C09, "unreadable-lists-swapped", "→ pairs [c1], patch_only [u2], out_only [u1]",
     "→ pairs [c1], patch_only [u1], out_only [u2]", "row 09q names patch_only [u1]"),
    (C09, "output-list-changed", "→ pairs [output]", "→ pairs [outputs]", "row 09x names pairs [outputs]"),
    (C09, "lane-keys-order-changed", "keys in the order B, a, l10, l2,", "keys in the order B, a, l2, l10,",
     "row 09t no longer says"),
    (C09, "escape-tick-changed", "`\\v\\f\\u00a0\\u2003`", "`\\v\\f\\u00a0\\u2002`", "the ticks of row 09w"),
    (C09, "escape-tick-letter-changed", "`failed 3\\u00e9`", "`failed 3\\u00e8`", "the ticks of row 09v"),
    (C09, "near-miss-dropped", "`_pass 3`, ", "", "the ticks of row 09u"),
    (C09, "mutant-dropped-unreadable", "an unreadable file read as text (09q); ", "", "unreadable-patch-as-present"),
    (C09, "mutant-dropped-zero-run", "a zero run read as a count (09u); ", "", "count-zero-run-counts"),
    (C09, "mutant-dropped-latin1", "bytes read as Latin-1 (09w); ", "", "decode-latin1"),
    (C09, "mutant-dropped-rstrip", "ids cut by `rstrip` (09x); ", "", "ids-cut-by-rstrip"),
    (C10, "row-dropped", "; 10o the run-data rules of (i)", "", "the Rows of C-GLB-10 name"),
    (C10, "token-renamed", "`no_lane` and", "`no_lanes` and", "the tokens"),
    (C10, "process-name-dropped", "`multiprocessing`, `shutil`,", "`multiprocessing`,", "the process names"),
    (C10, "write-call-dropped", ", `.touch(`", "", "the write calls"),
    (C10, "mutant-dropped", "a `subprocess` import (10n); ", "", "subprocess-import"),
    (C10, "row-dropped-quiet-all", "; 10p every row of 09 that", "; every row of 09 that", "the Rows of C-GLB-10 name"),
    (C10, "mutant-dropped-stderr", "stderr text on a row that exits 0 (10p); ", "", "stderr-on-bad-bytes"),
    (C10, "mutant-dropped-clock", "a refusal line that carries a clock or the cwd (10q); ", "",
     "refusal-carries-a-clock"),
    (C10, "shebang-note-dropped", "Class (d) reads a shebang", "Class (d) reads a header",
     "reads a shebang line as a machine path"),
]


def doc_fault(cid, case, find, replace, phrase):
    text = doc_text()
    start, end = doc_span(cid, text)
    sec = text[start:end]
    assert sec.count(find) == 1, f"{case}: the anchor occurs {sec.count(find)} times in {cid}'s section; want one"
    assert not doc_problems(cid, text), "the doc and this file disagree before the edit"
    p = doc_problems(cid, text[:start] + sec.replace(find, replace) + text[end:])
    assert any(phrase in x for x in p), f"{case}: want a problem holding {phrase!r}; got {p}"


@pytest.mark.parametrize("case, find, replace, phrase", cases(DOC_FAULTS, C09))
def test_C_GLB_09_a_doc_edit_this_file_does_not_follow_reads_red(case, find, replace, phrase):
    """@claim C-GLB-09 · R10: the doc pins trip on a renamed row, a dropped outcome word, a renamed list, a changed
    tick, named list, lane order or bucket, and a dropped mutant (green today: the doc and this file agree)."""
    doc_fault(C09, case, find, replace, phrase)


@pytest.mark.parametrize("pin", SUPERSEDED_PINS, ids=["five-empty-lists", "five-keys-no-order"])
def test_C_GLB_09_an_edited_line_of_the_superseded_text_table_reads_red(pin):
    """@claim C-GLB-09 · R10: the superseded-text table (outside the claim's own section) says where row 09m and the
    key list moved (five lists); this file pins both lines, so an edit to a pinned line reads red (green today)."""
    text = doc_text()
    # the doc's own notes may repeat a pinned line; replace() below edits every copy, so one or more is enough
    assert text.count(pin) >= 1, f"the pin {pin!r} does not occur in the doc"
    assert not doc_problems(C09, text), "the doc and this file disagree before the edit"
    p = doc_problems(C09, text.replace(pin, pin.replace("five empty", "four empty")
                                       .replace("five keys", "four keys")))
    assert any("the superseded-text table no longer says" in x and repr(pin) in x for x in p), p


@pytest.mark.parametrize("case, find, replace, phrase", cases(DOC_FAULTS, C10))
def test_C_GLB_10_a_doc_edit_this_file_does_not_follow_reads_red(case, find, replace, phrase):
    """@claim C-GLB-10 · R10: the doc pins trip on a dropped row, a renamed token, a dropped process name or write
    call, and a dropped mutant (green today: the doc and this file agree)."""
    doc_fault(C10, case, find, replace, phrase)


def _other(cid):
    return C10 if cid == C09 else C09


def _drop_mutant(d, name):
    d["mutants"] = [m for m in d["mutants"] if m["name"] != name]


def _named(d, name):
    return next(m for m in d["mutants"] if m["name"] == name)


DESCRIPTOR_FAULTS = [  # (claim, case, a change to the descriptor d (it may return a new text), a phrase of the problem)
    (C09, "another-claim", lambda d, raw: d.update(claim=C10), "descriptor claim"),
    (C09, "another-lane", lambda d, raw: d.update(lane="static"), "descriptor claim, lane, doc"),
    (C09, "row-missing", lambda d, raw: d["rows"].pop("09h"), "row 09h: missing from"),
    (C09, "row-extra", lambda d, raw: d["rows"].update({"09z": d["rows"]["09a"]}), "row 09z: a descriptor row"),
    (C09, "row-without-why", lambda d, raw: d["rows"]["09a"].pop("why"), "lacks ['why']"),
    (C09, "row-without-today", lambda d, raw: d["rows"]["09c"].pop("today"), "lacks ['today']"),
    (C09, "expect-weakened", lambda d, raw: d["rows"]["09h"]["expect"]["lanes"]["x"].update(no_result=[]),
     "row 09h: the descriptor's expect"),
    (C09, "expect-reordered", lambda d, raw: d["rows"]["09j"]["expect"].update(
        lanes=dict(reversed(list(d["rows"]["09j"]["expect"]["lanes"].items())))), "row 09j: the descriptor's expect"),
    (C09, "setup-changed", lambda d, raw: d["rows"]["09h"]["setup"]["tree"].pop(), "row 09h: the descriptor's setup"),
    (C09, "machine-path", lambda d, raw: raw + root("home"), "absolute path"),
    (C09, "home-path", lambda d, raw: raw + os.path.expanduser("~"), "absolute path"),
    (C09, "other-id", lambda d, raw: raw + _other(C09), "another id of this family"),
    (C09, "doc-mutant-missing", lambda d, raw: _drop_mutant(d, "lanes-unsorted"), "lanes-unsorted has no descriptor"),
    (C09, "mutant-repeated", lambda d, raw: d["mutants"].append(copy.deepcopy(d["mutants"][0])), "mutant names repeat"),
    (C09, "mutant-without-rows", lambda d, raw: d["mutants"][0].update(rows=[], expect={}), "names no row"),
    (C09, "mutant-unknown-row", lambda d, raw: d["mutants"][0].update(rows=["09z"], expect={"09z": {}}),
     "are no rows of the doc"),
    (C09, "mutant-expect-row", lambda d, raw: d["mutants"][0].update(expect={}), "expect names []"),
    (C09, "mutant-without-today", lambda d, raw: d["mutants"][0].pop("today"), "lacks ['today']"),
    (C09, "mutant-without-edits", lambda d, raw: _named(d, "result-count-zero").pop("edits"), "lacks ['edits']"),
    (C09, "mutant-unknown-kind", lambda d, raw: _named(d, "result-count-zero").update(kind="guess"), "kind 'guess'"),
    (C10, "row-missing", lambda d, raw: d["rows"].pop("10k"), "row 10k: missing from"),
    (C10, "token-weakened", lambda d, raw: d["rows"]["10e"]["expect"].update(token="no_dir"),
     "row 10e: the descriptor's expect"),
    (C10, "mode-dropped", lambda d, raw: d["rows"]["10h"]["setup"].pop("mode_000"), "row 10h: the descriptor's setup"),
    (C10, "other-id", lambda d, raw: raw + _other(C10), "another id of this family"),
    (C10, "doc-mutant-rows", lambda d, raw: _named(d, "usage-exit-1").update(rows=["10a"], expect={"10a": {}}),
     "leave out the doc's ['10a', '10b']"),
    (C10, "oracle-without-oracle", lambda d, raw: _named(d, "null-oracle-token").pop("oracle"), "lacks ['oracle']"),
]


def descriptor_fault(cid, case, change, phrase):
    d, raw = copy.deepcopy(fixture(cid)), raw_fixture(cid)
    assert not descriptor_problems(cid, d, raw), "the descriptor fails before the change"
    new_raw = change(d, raw)
    p = descriptor_problems(cid, d, new_raw if isinstance(new_raw, str) else raw)
    assert any(phrase in x for x in p), f"{case}: want a problem holding {phrase!r}; got {p}"


@pytest.mark.parametrize("case, change, phrase", cases(DESCRIPTOR_FAULTS, C09))
def test_C_GLB_09_a_descriptor_that_leaves_section_5_or_this_file_reads_red(case, change, phrase):
    """@claim C-GLB-09 · section 5: another claim or lane, a missing or extra row, a row without its why or today, a
    weakened or reordered expect, a changed setup, a machine path, another id of the family, a dropped or repeated
    mutant, a mutant without rows, edits or today, an unknown row or kind each read red (green today)."""
    descriptor_fault(C09, case, change, phrase)


@pytest.mark.parametrize("case, change, phrase", cases(DESCRIPTOR_FAULTS, C10))
def test_C_GLB_10_a_descriptor_that_leaves_section_5_or_this_file_reads_red(case, change, phrase):
    """@claim C-GLB-10 · section 5: a missing row, a weakened token, a dropped mode, another id of the family, a doc
    mutant without the doc's rows and an oracle mutant without its oracle each read red (green today)."""
    descriptor_fault(C10, case, change, phrase)


def _entry(cid, name, **changes):
    m = copy.deepcopy(mutant(cid, name))
    m.update(changes)
    return m


COUNT_ZERO = 'COUNT = r"0*[1-9][0-9]*"'  # a line of SAMPLE (the anchor the harness cases edit)
HARNESS = [  # (claim, case, the mutant entry the runner gets, the sample or None, the phrase its refusal must hold)
    (C09, "expect-differs", lambda: _entry(C09, "result-count-zero", expect={"09h": {"moved": {"n01": "pairs"}}}),
     None, "red for another reason"),
    (C09, "edits-change-nothing", lambda: _entry(C09, "result-count-zero", edits=[
        {"find": COUNT_ZERO, "replace": COUNT_ZERO}]), None, "the edits changed nothing"),
    (C09, "does-not-compile", lambda: _entry(C09, "result-count-zero", edits=[
        {"find": COUNT_ZERO, "replace": 'COUNT = r"[0-9]+"('}]), None, "does not compile"),
    (C09, "anchor-twice", lambda: _entry(C09, "result-count-zero", edits=[{"find": "return None", "replace": "pass"}]),
     None, "must occur exactly once"),
    (C09, "survives", lambda: _entry(C09, "result-count-zero", rows=["09a"], expect={"09a": {}}), None,
     "survives row 09a"),
    (C09, "sample-misses-the-row", lambda: _entry(C09, "result-any-digit"),
     lambda: SAMPLE.replace(COUNT_ZERO, 'COUNT = r"[0-9]+"'), "the sample misses row 09h"),
    (C09, "same-row-moves", lambda: _entry(C09, "nonempty-as-size", same=["09d"]), None, "row 09d moved"),
    (C09, "oracle-unchanged", lambda: _entry(C09, "null-oracle-moved-id", oracle={}), None, "survives row 09a"),
    (C10, "expect-differs", lambda: _entry(C10, "usage-exit-1", expect={"10a": {"exit": 2}, "10b": {"exit": 1}}),
     None, "red for another reason"),
    (C10, "same-row-moves", lambda: _entry(C10, "generic-token", same=["10e"]), None, "row 10e moved"),
    (C10, "fault-its-row-cannot-see", lambda: _entry(C10, "subprocess-import", rows=["10o"], expect={"10o": {}}),
     None, "survives row 10o"),
    (C10, "oracle-unchanged", lambda: _entry(C10, "null-oracle-token", oracle={}), None, "survives row 10c"),
]


@pytest.mark.parametrize("case, entry, sample, phrase", cases(HARNESS, C09))
def test_C_GLB_09_the_mutant_runner_refuses_a_changed_entry_or_sample(case, entry, sample, phrase, tmp_path):
    """@claim C-GLB-09 · R18 on the runner: an expect that differs, an edit that changes nothing, does not compile or
    matches twice, a fault its row cannot see, a sample that misses the row, a row named as unmoved that moves, an
    oracle left as it was each stop the runner for that reason (green today)."""
    refused(lambda: check_mutant(C09, case, tmp_path, entry=entry(), sample=None if sample is None else sample()),
            phrase)


@pytest.mark.parametrize("case, entry, sample, phrase", cases(HARNESS, C10))
def test_C_GLB_10_the_mutant_runner_refuses_a_changed_entry_or_sample(case, entry, sample, phrase, tmp_path):
    """@claim C-GLB-10 · R18 on the runner: an expect that differs, a fault its row cannot see, and an oracle left as
    it was each stop the runner for that reason (green today)."""
    refused(lambda: check_mutant(C10, case, tmp_path, entry=entry(), sample=None if sample is None else sample()),
            phrase)


def test_C_GLB_09_a_mutant_expect_moves_drops_and_reorders_ids_and_refuses_an_equivalent_listing():
    """@claim C-GLB-09 · the mutant expectation builder: a moved id lands sorted in its new list, a dropped id leaves
    every list, a listing order reorders only the named list, and a listing already in code-point order is refused as
    an equivalent mutant on this file system, never a pass (green today)."""
    got = moved_want(C09, "09a", {"moved": {"f4": "out_only", "f2": None, "f0": "pairs"}}, None)
    assert got == counted(("x", lists(pairs=["f0", "f1", "f3"], out_only=["f4"])))
    got = moved_want(C09, "09i", {"listing": "pairs"}, {"listing": {"x": ["m", "z", "a"]}})
    assert got == counted(("x", lists(pairs=["m", "z", "a"])))
    refused(lambda: moved_want(C09, "09i", {"listing": "pairs"}, {"listing": {"x": ["a", "m", "z"]}}),
            "equivalent mutant here")
    assert ROWS09["09a"]["expect"] == counted(("x", lists(pairs=["f1", "f2", "f3"], patch_only=["f4"]))), "a copy moved"
