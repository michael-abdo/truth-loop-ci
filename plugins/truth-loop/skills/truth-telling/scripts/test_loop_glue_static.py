r"""Loop glue, lane `static`: claims C-GLUE-11 and C-GLUE-12 of docs/specs/loop-glue-claims.md (sections 1, 5, 6).

C-GLUE-11. ADD(f) = the new side of every `insert` and `replace` opcode of difflib.SequenceMatcher(None, f0 lines, f
lines, autojunk=False), lines = the text split on "\n". A replaced line counts whole, except a hit its old lines already
held (a rewritten base line keeps its old text). Row 11a reads EX (skills/execute/scripts/execute.workflow.js) and TL
(skills/truth-telling/scripts/truth-loop.workflow.js); row 11b reads the two SKILL.md files. Each ADD set holds a line,
and no ADD line holds
  (a) a match of \bC-[A-Z]+-[0-9]+\b outside the C-GLUE-<digits> family;
  (b) a match of \bwf_[0-9a-f]{6,};
  (c) a whole word (a maximal \w+ run) of 7 to 64 characters from [0-9a-f] with a digit and a letter;
  (d) a path of this machine, found by three rules: the quote rule (a quote, ' " or a backtick, directly followed by /
      and a letter or by ~/; read wide, so a closing quote counts too; a quote alone in a regex literal such as /'/g
      starts nothing), the home rule (~/ anywhere) and the root rule (one of the doc's fourteen machine roots between
      two slashes, anywhere except after a word character, a dot or a }). Row 11b reads (d) without the quote rule,
      because SKILL.md prose quotes placeholders such as /path/to/the/repo and /loop; a home path or a root path there
      still reads red;
  (e) the base name of a file that `git ls-files` lists under the plugin and that one of the doc's ten globs matches,
      the doc's own name excepted.
Row 11a also runs the agnostic check from the plugin root as the plugin gate runs it, with the user's deny list: it
exits 0 with no hit. A missing deny list exits 2 and reads red, never a skip. A failure shows the file, line, class and
length of a hit, never the matched text, a deny-list entry or a line's text.

C-GLUE-12. In skills/truth-telling/SKILL.md, the first fenced block of the one `## Step 1` section that holds
truth-loop.workflow.js names, on its lines from the first one holding `args:` to the block's end, the four new args and
the nine words of today's args line, each as a whole word (no word character on either side, so kill_sha never passes
on kill_shas). In skills/execute/SKILL.md, one line of the `## Step 1` section, or of the first fenced block of
`## Step 2` from its first `args:` line to the block's end, holds later, red and unit as whole words in any case (units
counts as unit, so red never passes on required nor unit on community), and those args lines still name the twelve args
as whole words. The section and fence readers are test_handoff_anchor.py's own (imported, never copied).

Oracles (R17): EX0, TL0 and both SKILL.md files at base 09ee981b by `git show`, each checked against its full sha256 as
the claims header pins it before any use; the doc's classes, roots, globs and word lists (the constants below, each
pinned against the doc's own text: doc_problems); the rows' expectations (hard-coded here; a descriptor only mirrors
them); the args the test chose. Nothing expected comes from the build's own text. EX, TL and both SKILL.md files are the
files beside these tests; EXECUTE_WORKFLOW, TRUTH_CHILD_WORKFLOW (the house variable, read through
test_truth_child_changes.py), TRUTH_TELLING_SKILL_MD and EXECUTE_SKILL_MD point a run at scratch copies (the mutation
sweep). TRUTH_AGNOSTIC_DENY points the agnostic check at another deny list (the house variable of
test_agnostic_check.py). The agnostic half always scans the plugin tree beside these tests, never a scratch copy.

Can say NO (R6, R18): fixtures/known-bad/C-GLUE-11.static.json (71 mutants) and C-GLUE-12.static.json (34 mutants) hold
the doc's rows (ROWS below is the rows-listed guard, R10) and its mutants (DOC_MUTANTS is the same guard for the names
the doc lists). Each mutant plants one fault in a sample written here from the doc's text as patches over the base texts
(house pattern SAMPLE_PATCHES; test-only, never shipped, never the build): the sample meets the rows, the fault turns
its row red for exactly its named reason (whole values: the full result must equal the mutant's expect, and no hit may
sit beyond the changed line), a planted workflow still parses under node, and then the row runs on the real files.
  C-GLUE-11 mutants: one planted line per class in TL (five, each with its exact hit length) and the lines of (a), (b),
  (c) and (e) in a SKILL.md; a home path, an unquoted root path and a quoted root path in a SKILL.md (each red, class
  (d) alone); a run id in EX; a lookalike family id (red) and an own-family id (green); (c) at 7 and 64 characters; (d)
  in each form of its three rules; (e) one synthetic name per glob (four of the ten globs match no tracked file, so
  names taken from the listing alone would leave them unchecked); the replace branch (an existing line rewritten with a
  run id, with a new path, with a run id after its old path, with its old path changed); null target (EX0, TL0 and each
  SKILL.md at base: ADD empty); null oracle (the base taken from the build's own text, a perturbed pinned digest, and
  the diff itself: a line repeated 250 times beside an edit, a pair of 100 repeated lines on both sides of an edit,
  which gives one added line with autojunk off and 101 with it on, a form feed inside a line, the 1-based line numbers);
  a probe deny list that must make the agnostic check exit 1 with hits in EX and TL; five exact case lists (the fourteen
  roots, the quote rule's lookahead, the character before a regex literal's slash, where a path token ends, and row
  11b's path rules without the quote rule); and the controls that must stay green (an own-family id, the doc's own name,
  hex words just outside the bounds, a hex word with no digit, none with a letter, one with capitals, a relative path, a
  URL, a template and a `..` path, a quote in a regex literal, a name in capitals that no glob matches, a SKILL.md line
  that quotes a placeholder path in each quote style beside a slash command, a rewritten base line that keeps its old
  hit).
  C-GLUE-12 mutants: each of the four names missing; the execute line without a word, or with a word only inside a
  longer one; a plural; the names only outside the block or only in a comment above its first args line; an old name
  dropped; the first block that names the workflow holding no args line; a second `## Step 1` heading or none, a second
  `## Step 2` heading; the rename of row 12c; one perturbed expected name or word; and the controls (the line in
  capitals, a later args line, a second block, `## Step 10`).
Each bound and each exemption has a control beside it that stays green, so no class reads wider or narrower than
the doc. write_samples(folder) writes the four samples out; run this file on them with the four variables above and
every test reads green.

The meta layer (R18 on this file): the helpers that judge a mutant must say NO too. Each has faults planted in it, and
each fault must turn its helper red for its own named reason. HARNESS_11 and HARNESS_12 change one thing in a mutant's
entry or in a sample, and the runner must refuse and name the reason (a class the doc does not name, a fault or sample
that does not parse, an edit that changes nothing, an exemption that acts on nothing, a sample that misses its row, a
null target that survives, an expect that differs, a probe deny list that reads clean, a pinned digest refused for
another reason, a wrong hit length, a hit beyond the changed line, an entry with no fault, a control that moves the result); a failure output that
leaks a matched text is refused by its own test. DOC_FAULTS edits the doc so that a pin must trip, in order (a row
renamed, a glob or a root dropped or changed, a class pattern, the hex range, the operand-end set, a planted line, a hit
length, the class letters of a row, the quote-rule words, the family and file names unticked, a word added or unticked
in C-GLUE-12). DESCRIPTOR_FAULTS edits a descriptor against section 5 (another claim's id, an absolute path of this
machine, a row or mutant that lacks its why or today, an expect, setup or pair that differs from the test's, a mutant
that names no row, a dropped glob mutant). The reader tests feed the diff reader, the path rules, the class reader, the
masking, the agnostic reader (exit 2, hits, no entry or text printed), the name lister, the section and fence readers
and the row runners their own cases. Every doc constant of this file (rows, plants and their lengths, roots, globs,
patterns, bounds, the class letters of each row) has a pin against the doc's text (R10).
The sweep ran offline, with its script outside the repo: some 270 planted faults in this file's own code, each run on
the four samples, and a fault counts as killed when some test turns red. All but four turn one red. Those four change no
behaviour: a token fixes its class, a `~/` start in the quote rule equals the separate `~/` rule, the base text's
return-code check sits behind the sha256 pin, and the pin holds the digest and not the commit. (Two more first read as
equal and a second-model judge broke them: old lines joined by a space in ADD, which passes a base name that holds a
space, now read red in the glue11 test; the stray-line check of the mutant runner, now read red by the HARNESS_11 case
hit-beyond-the-changed-line.) On the real files every test stays
red, so there only the real-row halves can move the set of red tests; the sweep planted a fault in each of them and
each fault moved the set.

Not caught here (the doc's Residual paragraphs): a file the build adds reaches only the agnostic check; a hex word in
capitals or glued to an underscore; an unquoted path under a root outside the fourteen, and in a SKILL.md a quoted one;
a regex literal spelled like a root reads as a path, (a) reads other families of the plugin, (e) reads a substring and
a base line that the build moves counts as added (false red only); the shared register rows 14 and 16; the meaning of
the execute line (three words prove none); a kill note's text (the row 09b of the kill-prompt claim covers a built-in
note); an earlier fenced block that names the workflow ahead of the real call block; the execute table row "Done =
every id green".

Red today by design: EX, TL and both SKILL.md files equal their base texts, so ADD is empty (11a, 11b) and neither
SKILL.md names the change (12a, 12c). Each test pairs a half that holds today (the base, the sample, the planted faults)
with a half that needs the build (the row on the real files, last), so every test reads red today.
"""
import contextlib
import copy
import difflib
import fnmatch
import functools
import json
import os
import re
import subprocess
import sys
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
EXEC_SCRIPTS = os.path.normpath(os.path.join(HERE, "..", "..", "execute", "scripts"))
for _d in (HERE, EXEC_SCRIPTS):
    if _d not in sys.path:
        sys.path.insert(0, _d)

from loop_glue_pins import resolve as resolve_base  # noqa: E402  the base by commit id, else by plugin tree hash
from test_truth_child_changes import (  # noqa: E402  explicit names only
    CHILD, FIXTURES, NODE_TIMEOUT, PLUGIN, apply_edits, need, parses, short)
from test_write_handoff_fixtures import sha_bytes  # noqa: E402  explicit names only
from test_handoff_anchor import SKILL, WORKFLOW, fenced_blocks, sections  # noqa: E402  explicit names only

C11, C12 = "C-GLUE-11", "C-GLUE-12"
LANE = "static"
BASE_COMMIT = "09ee981b3116bc5b6eb94227a89be8586c3dd5c4"  # claims header: Today = base 09ee981b of truth-loop/v2
EX_REL = "skills/execute/scripts/execute.workflow.js"
TL_REL = "skills/truth-telling/scripts/truth-loop.workflow.js"
TS_REL = "skills/truth-telling/SKILL.md"
ES_REL = "skills/execute/SKILL.md"
DOC_REL = "docs/specs/loop-glue-claims.md"
BASE_SHA256 = {  # the claims header's full digests of today's four files
    EX_REL: "20a00d881b2224b660c876cc6be643f83e802c75e961c15a783069d76b3a8878",
    TL_REL: "c4fc69e97b61b1728b35235d810b123bcbc5c1d870ea319cbc129b0307e19a3b",
    ES_REL: "65d6224baff16f6321ffb3b17ca3af884155c560d830dd989a23f607a6f387d9",
    TS_REL: "5621ebfe8c6c924c1fc4f7a0ab2672576d67e97efde3d4e00e163c58084c81c7",
}
PATHS = {
    "ex": os.environ.get("EXECUTE_WORKFLOW") or WORKFLOW,
    "tl": CHILD,
    "truth": os.environ.get("TRUTH_TELLING_SKILL_MD") or os.path.join(PLUGIN, TS_REL),
    "execute": os.environ.get("EXECUTE_SKILL_MD") or SKILL,
}
RELS = {"ex": EX_REL, "tl": TL_REL, "truth": TS_REL, "execute": ES_REL}
LABEL = {"ex": "EX", "tl": "TL", "truth": "the truth-telling SKILL.md", "execute": "the execute SKILL.md"}
AGNOSTIC = os.path.join(PLUGIN, "skills", "pipeline", "scripts", "agnostic_check.py")
DENY = os.environ.get("TRUTH_AGNOSTIC_DENY") or os.path.expanduser("~/.config/truth-loop/agnostic-deny.txt")
DOC = os.path.join(PLUGIN, DOC_REL)

ROWS = {C11: ["11a", "11b"], C12: ["12a", "12b", "12c"]}  # the doc's rows (rows-listed guard, R10)
ROW_FILES = {"11a": ("ex", "tl"), "11b": ("truth", "execute")}  # the files whose ADD a C-GLUE-11 row reads
# D = class (d) without its quote rule: the SKILL.md prose quotes placeholders such as /path/to/the/repo and /loop
ROW_CLASSES = {"11a": "abcde", "11b": "abcDe"}
ROW11_EXPECT = {"11a": {"empty": [], "hits": [], "agnostic_exit": 0}, "11b": {"empty": [], "hits": []}}
DOC_MUTANTS = {  # the doc's B_f and mutants plus 0.4's null-target and null-oracle (the same guard)
    C11: ["plant-claim-id", "plant-run-id", "plant-commit-word", "plant-quoted-path", "plant-test-file-name",
          "null-target-ex", "null-target-tl", "null-oracle-base-is-build",
          "skill-plant-claim-id", "skill-plant-run-id", "skill-plant-commit-word", "skill-plant-test-file-name",
          "null-target-truth", "null-target-execute", "null-oracle-base-is-build-skills"],
    C12: ["no-units_regression_files", "no-review_resume", "no-kill_sha", "no-kill_note", "execute-line-without-red",
          "execute-red-only-inside-a-longer-word", "execute-unit-only-inside-a-longer-word",
          "null-oracle-expected-name"],
}
DOC_PLANTS = ["plant-claim-id", "plant-run-id", "plant-commit-word", "plant-quoted-path", "plant-test-file-name"]
PLANT_CLASS = {"plant-claim-id": ["a"], "plant-run-id": ["b"], "plant-commit-word": ["c"], "plant-quoted-path": ["d"],
               "plant-test-file-name": ["e"]}  # the class each of the doc's five lines must turn up
PLANT_LEN = {"plant-claim-id": 10, "plant-run-id": 11, "plant-commit-word": 9, "plant-quoted-path": 14,
             "plant-test-file-name": 22}  # and the length of the one hit each gives (a hit prints class and length)

# ---- the doc's oracle: C-GLUE-11's five classes, fourteen roots and ten globs, C-GLUE-12's word lists -------------------
CLASS_A = re.compile(r"\bC-[A-Z]+-[0-9]+\b")
OWN_FAMILY = re.compile(r"C-GLUE-[0-9]+")
CLASS_B = re.compile(r"\bwf_[0-9a-f]{6,}")
WORD = re.compile(r"\w+")
HEX_MIN, HEX_MAX = 7, 64
HEX_WORD = re.compile(r"[0-9a-f]{%d,%d}" % (HEX_MIN, HEX_MAX))
ROOTS = ("Users", "home", "root", "Volumes", "private", "tmp", "var", "opt", "etc", "usr", "mnt", "srv", "Library",
         "Applications")
QUOTE_PATH = re.compile(r"""['"`](?=/[^\W\d_]|~/)""")
HOME_PATH = re.compile(r"~/")
ROOT_PATH = re.compile(r"(?<![\w.}])/(?:" + "|".join(ROOTS) + r")/")
OPERAND_END = re.compile(r"[\w$)\]}]")
TOKEN_END = re.compile(r"""[\s'"`]""")
CLASSES = {"a": "a claim id outside C-GLUE-<digits>", "b": "a run id", "c": "a commit-like word",
           "d": "a path of this machine", "e": "a test, claims, map, handoff, spec or design file name"}
NAME_GLOBS = ("test_*.py", "*.test.js", "*.test.ts", "*.spec.js", "*.spec.ts", "*-claims.md", "*-claims-map.json",
              "*-handoff.json", "*-spec.md", "*-design.md")
OWN_DOC = "loop-glue-claims.md"
TRUTH_NEW = ["units_regression_files", "review_resume", "kill_sha", "kill_note"]
TRUTH_OLD = ["target", "repo", "base", "context_paths", "claims_path", "test_hint", "constraints", "slug", "scripts_dir"]
EXEC_WORDS = {"later": "later", "red": "red", "unit": "units?"}  # the doc's words -> the whole-word pattern each reads as
EXEC_NAMES = ["repo", "handoff", "check_script", "units", "key", "spec", "test_ids", "legacy_handoff", "model",
              "reviewModel", "trailer", "build_commands"]
STEP1 = re.compile(r"## Step 1(?![0-9])")
STEP2 = re.compile(r"## Step 2(?![0-9])")
TL_BLOCK = "truth-loop.workflow.js"
CLEAN_TRUTH = {"scope": None, "missing_new": [], "missing_old": []}
CLEAN_EXECUTE = {"scope": None, "line": True, "missing_names": []}
ROW12 = {  # the doc's rows 12a, 12b, 12c: setup and expectation, hard-coded (a descriptor only mirrors them)
    "12a": {"setup": {"truth": "build", "execute": "build"}, "expect": {"truth": CLEAN_TRUTH, "execute": CLEAN_EXECUTE}},
    "12b": {"setup": {"truth": "base", "execute": "base"}, "pair": "12a",
            "expect": {"truth": {"scope": None, "missing_new": TRUTH_NEW, "missing_old": []},
                       "execute": {"scope": None, "line": False, "missing_names": []}}},
    "12c": {"setup": {"truth": "build", "rename": ["kill_note", "kill_notes"]},
            "expect": {"truth_before": CLEAN_TRUTH,
                       "truth": {"scope": None, "missing_new": ["kill_note"], "missing_old": []}}},
}


# ---- reading: base texts by git show at the pinned digests, live files as bytes --------------------------------------
@functools.lru_cache(maxsize=None)
def base_text(rel, digest=None):
    """Today's text of `rel` (plugin-relative) at the base commit, by `git show`; the full sha256 of what git prints
    must equal the claims header's pin (or `digest`, the null-oracle's perturbed pin) before the text gets used."""
    want = digest or BASE_SHA256[rel]
    p = subprocess.run([need("git"), "-C", PLUGIN, "show", f"{resolve_base(BASE_COMMIT)}:./{rel}"], capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=NODE_TIMEOUT)
    assert p.returncode == 0, f"git show {BASE_COMMIT[:12]}:{rel}: exit {p.returncode}: {p.stderr[-300:]!r}"
    got = sha_bytes(p.stdout)
    assert got == want, f"git show {BASE_COMMIT[:12]}:{rel}: sha256 {got[:16]} is not the pinned {want[:16]}"
    return p.stdout.decode("utf-8")


def file_text(path):
    with open(path, "rb") as f:
        return f.read().decode("utf-8")


def live(key):
    return file_text(PATHS[key])


@functools.lru_cache(maxsize=None)
def tracked_files():
    p = subprocess.run([need("git"), "-C", PLUGIN, "ls-files", "-z"], capture_output=True, stdin=subprocess.DEVNULL,
                       timeout=NODE_TIMEOUT)
    assert p.returncode == 0, f"git ls-files: exit {p.returncode}: {p.stderr[-300:]!r}"
    return tuple(f for f in p.stdout.decode("utf-8").split("\0") if f)


def select_names(files):
    """(e)'s names: the base names of `files` that one of the doc's ten globs matches, the doc's own name excepted."""
    base = {os.path.basename(f) for f in files if f}
    return tuple(sorted(n for n in base if n != OWN_DOC and any(fnmatch.fnmatchcase(n, g) for g in NAME_GLOBS)))


@functools.lru_cache(maxsize=None)
def listed_names():
    names = select_names(tracked_files())
    assert names, "git ls-files names no test, claims, map, handoff, spec or design file: (e) would check nothing (T2)"
    return names


def glob_name(glob):
    """A synthetic file name the glob matches (four of the ten globs match no listed file today)."""
    return glob.replace("*", "acme")


# ---- C-GLUE-11 ---------------------------------------------------------------------------------------------------------
def added(base, text):
    """ADD: [(1-based line number in `text`, line, the old lines its opcode replaces)] on the new side of every insert
    or replace opcode (the old lines read "" for an insert)."""
    a, b = base.split("\n"), text.split("\n")
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag in ("insert", "replace"):
            old = "\n".join(a[i1:i2])
            out += [(j + 1, b[j], old) for j in range(j1, j2)]
    return out


def regex_quote(line, i):
    """A quote alone in a regex literal (/'/g): the slash before it follows no operand, so it opens a regex."""
    return i >= 1 and line[i - 1] == "/" and not (i >= 2 and OPERAND_END.fullmatch(line[i - 2]))


def path_hits(line, quoted=True):
    """(d): the path tokens `line` starts, one per start index (a token runs to the next space or quote). `quoted`
    False drops the quote rule: only ~/ and the machine roots start a token."""
    starts = set()
    if quoted:
        starts = {m.start() + 1 for m in QUOTE_PATH.finditer(line) if not regex_quote(line, m.start())}
    starts |= {m.start() for m in HOME_PATH.finditer(line)} | {m.start() for m in ROOT_PATH.finditer(line)}
    out = []
    for i in sorted(starts):
        end = TOKEN_END.search(line, i)
        out.append(line[i:end.start() if end else len(line)])
    return out


def line_hits(line, names, classes="abcde"):
    """Every (class, text) the doc's classes find in `line`; the text stays inside the test, nothing prints it. `D`
    reads class (d) without its quote rule and reports it as (d)."""
    hits = []
    if "a" in classes:
        hits += [("a", m.group(0)) for m in CLASS_A.finditer(line) if not OWN_FAMILY.fullmatch(m.group(0))]
    if "b" in classes:
        hits += [("b", m.group(0)) for m in CLASS_B.finditer(line)]
    if "c" in classes:
        hits += [("c", w) for w in WORD.findall(line)
                 if HEX_WORD.fullmatch(w) and re.search(r"[0-9]", w) and re.search(r"[a-f]", w)]
    if "d" in classes or "D" in classes:
        hits += [("d", t) for t in path_hits(line, quoted="d" in classes)]
    if "e" in classes:
        hits += [("e", n) for n in names if n in line]
    return hits


def glue11(texts, bases, names, row="11a"):
    """{empty: the keys whose ADD holds no line, hits: [[key, line no, class, length]]} for the row's files. A hit
    that the replaced old lines already held does not count; no hit carries its text."""
    res, classes = {"empty": [], "hits": []}, ROW_CLASSES[row]
    for k in ROW_FILES[row]:
        add = added(bases[k], texts[k])
        if not add:
            res["empty"].append(k)
        for n, line, old in add:
            kept = set(line_hits(old, names, classes))
            res["hits"] += [[k, n, c, len(t)] for c, t in line_hits(line, names, classes) if (c, t) not in kept]
    return res


def glue11_problems(res):
    p = [f"ADD({LABEL[k]}) holds no line: the build added nothing to it, and an empty ADD proves nothing (T2)"
         for k in res["empty"]]
    p += [f"{LABEL[k]} line {n}: class ({c}) {CLASSES[c]}, {ln} characters (the text stays out of this output)"
          for k, n, c, ln in res["hits"]]
    return p


def agnostic(deny):
    """The agnostic check as the plugin gate runs it: from the plugin root, --root . --deny <list>."""
    p = subprocess.run([sys.executable, "-I", AGNOSTIC, "--root", ".", "--deny", deny], cwd=PLUGIN,
                       capture_output=True, stdin=subprocess.DEVNULL, timeout=NODE_TIMEOUT)
    out = p.stdout.decode("utf-8", "replace")
    return p.returncode, (json.loads(out) if out.strip().startswith("{") else None)


@functools.lru_cache(maxsize=None)
def live_agnostic():
    """One run per test process with the user's list: the plugin tree does not change while the tests run."""
    return agnostic(DENY)


def agnostic_problems(code, rep):
    if code == 0 and rep is not None and rep.get("ok") is True and rep.get("hits") == []:
        return []
    # the owner's entries and the hit lines' text never reach the output: file and line only
    shown = "no JSON printed" if rep is None else {
        "error": (rep.get("error") or "").split(":", 1)[0],
        "hits": [(h.get("file"), h.get("line")) for h in rep.get("hits", [])][:10]}
    return [f"agnostic check: exit {code} (0 = no hit; 2 = nothing checked, e.g. no deny list): {shown}"]


def row11_problems(name):
    rows = fixture(C11).get("rows", {})
    if name not in ROWS[C11]:
        return [f"{C11} row {name}: a descriptor row the doc does not name (rows-listed guard, R10)"]
    if name not in rows:
        return [f"{C11} row {name}: missing from fixtures/known-bad/{C11}.{LANE}.json (rows-listed guard)"]
    keys = ROW_FILES[name]
    texts, bases = {k: live(k) for k in keys}, {k: base_text(RELS[k]) for k in keys}
    res = glue11(texts, bases, listed_names(), name)
    p = glue11_problems(res)  # a clean row has no empty ADD and no hit: ROW11_EXPECT says the same, the descriptor mirrors it
    if name == "11a":
        p += agnostic_problems(*live_agnostic())
    return [f"{name}: {x}" for x in p]


# ---- C-GLUE-12 ---------------------------------------------------------------------------------------------------------
def whole(word, text, rx=False, flags=0):
    """`word` (a literal, or a regex when rx) as a whole word: no word character on either side."""
    return re.search(r"(?<!\w)" + (word if rx else re.escape(word)) + r"(?!\w)", text, flags) is not None


def one_section(text, rx):
    found = [s for s in sections(text) if rx.match(s[0])]
    return found[0] if len(found) == 1 else None, len(found)


def from_args(block):
    at = next((i for i, x in enumerate(block) if "args:" in x), None)
    return None if at is None else block[at:]


def truth_check(text, new=TRUTH_NEW, old=TRUTH_OLD):
    """(a): {scope: None or why the args lines cannot be found, missing_new, missing_old}."""
    sec, n = one_section(text, STEP1)
    if sec is None:
        return {"scope": f"{n} sections start `## Step 1`; want one", "missing_new": None, "missing_old": None}
    blocks = [b for b in fenced_blocks(sec) if any(TL_BLOCK in x for x in b)]
    lines = from_args(blocks[0]) if blocks else None
    if lines is None:
        why = "the first such block holds no args: line" if blocks else f"no fenced block of ## Step 1 holds {TL_BLOCK}"
        return {"scope": why, "missing_new": None, "missing_old": None}
    body = "\n".join(lines)
    return {"scope": None, "missing_new": [w for w in new if not whole(w, body)],
            "missing_old": [w for w in old if not whole(w, body)]}


def execute_check(text, words=tuple(EXEC_WORDS), names=EXEC_NAMES):
    """(b): {scope, line: one line holds every word whole (any case), missing_names: args the args lines dropped}."""
    s1, n1 = one_section(text, STEP1)
    s2, n2 = one_section(text, STEP2)
    if s1 is None or s2 is None:
        return {"scope": f"{n1} `## Step 1` and {n2} `## Step 2` sections; want one each", "line": None,
                "missing_names": None}
    blocks = fenced_blocks(s2)
    lines = from_args(blocks[0]) if blocks else None
    if lines is None:
        why = "the Step 2 fenced block holds no args: line" if blocks else "## Step 2 holds no fenced block"
        return {"scope": why, "line": None, "missing_names": None}
    body = "\n".join(lines)
    return {"scope": None,
            "line": any(all(whole(EXEC_WORDS.get(w, re.escape(w)), x, rx=True, flags=re.I) for w in words)
                        for x in s1 + lines),
            "missing_names": [w for w in names if not whole(w, body)]}


def rename(text, old, new):
    return re.sub(r"(?<!\w)" + re.escape(old) + r"(?!\w)", new, text)


def row12_problems(name, texts=None):
    """Row `name` of C-GLUE-12 on the live files (or `texts`, e.g. the sample); the ways it misses its expect."""
    rows = fixture(C12).get("rows", {})
    if name not in ROWS[C12]:
        return [f"{C12} row {name}: a descriptor row the doc does not name (rows-listed guard, R10)"]
    if name not in rows:
        return [f"{C12} row {name}: missing from fixtures/known-bad/{C12}.{LANE}.json (rows-listed guard)"]
    spec = ROW12[name]
    setup, exp = spec["setup"], spec["expect"]
    got = {}
    for k in ("truth", "execute"):
        if k in setup:
            got[k] = base_text(RELS[k]) if setup[k] == "base" else (texts[k] if texts else live(k))
    p = []
    if "truth_before" in exp and truth_check(got["truth"]) != exp["truth_before"]:
        p.append(f"the built truth-telling SKILL.md misses (a) before the rename: {truth_check(got['truth'])}")
    if "rename" in setup:
        got["truth"] = rename(got["truth"], *setup["rename"])
    for k, check in (("truth", truth_check), ("execute", execute_check)):
        if k in exp and check(got[k]) != exp[k]:
            p.append(f"{k} SKILL.md: got {check(got[k])}, want {exp[k]}")
    p = [f"{name}: {x}" for x in p]
    if spec.get("pair"):
        p += row12_problems(spec["pair"], texts)
    return p


# ---- fixtures (section 5), the doc's own text and the rows-listed guard (R10) --------------------------------------------
@functools.lru_cache(maxsize=None)
def fixture(cid):
    """The claim's descriptor; a missing file reads as no rows and no mutants, so every listed one reads red."""
    path = os.path.join(FIXTURES, f"{cid}.{LANE}.json")
    if not os.path.isfile(path):
        return {"claim": cid, "rows": {}, "mutants": []}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@functools.lru_cache(maxsize=None)
def doc_text():
    return file_text(DOC)


def doc_span(cid, text):
    """(start, end) of the claim's section in `text`: from its `#### <id>` heading to the next heading or rule."""
    m = re.search(r"(?m)^#### " + re.escape(cid) + r" .*$", text)
    if m is None:
        return None
    end = re.search(r"(?m)^(?:#### |## |---$)", text[m.end():])
    return m.end(), len(text) if end is None else m.end() + end.start()


def doc_section(cid, text=None):
    """The claim's section of the doc (or of `text`, an edited copy a harness test hands in)."""
    text = doc_text() if text is None else text
    span = doc_span(cid, text)
    return None if span is None else text[span[0]:span[1]]


def edited_doc(cid, find, replace):
    """The doc with `find` replaced by `replace`, once, inside the claim's own section (a harness fault)."""
    text = doc_text()
    start, end = doc_span(cid, text)
    sec = text[start:end]
    assert sec.count(find) == 1, f"{cid}: the doc fault's anchor occurs {sec.count(find)} times in the section; want one"
    return text[:start] + sec.replace(find, replace) + text[end:]


def doc_para(sec, name):
    """One paragraph of a section (`**Name.**` to the next paragraph), on one line."""
    m = re.search(r"\*\*" + re.escape(name) + r"\.?\*\*(.*?)(?=\n\*\*|\Z)", sec, re.S)
    return " ".join(m.group(1).split()) if m else ""


def ticks(text):
    return re.findall(r"`([^`]+)`", text)


def plant_line(cid, name):
    got = [m for m in fixture(cid).get("mutants", []) if m.get("name") == name]
    return got[0].get("plant", {}).get("line") if len(got) == 1 else None


def row_bullets(rows):
    """{row: its bullet's text} of the one-line Rows paragraph."""
    return {m.group(1): m.group(2) for m in re.finditer(r"- (\d\d[a-z]) (.*?)(?= - \d\d[a-z] |\Z)", rows)}


def doc_problems(cid, text=None):
    """The test's constants against the doc's own text (or `text`, an edited copy a harness test hands in): a doc edit
    the test does not follow reads red (R10)."""
    sec = doc_section(cid, text)
    if sec is None:
        return [f"{DOC_REL}: no `#### {cid}` section"]
    pred, rows = doc_para(sec, "Predicate"), doc_para(sec, "Rows")
    t, p = ticks(pred), []
    named = re.findall(r"\b" + cid[-2:] + r"[a-z]\b", rows)
    if named != ROWS[cid]:
        p.append(f"{DOC_REL}: the Rows of {cid} name {named}; the test lists {ROWS[cid]}")
    if cid == C11:
        for r, bullet in row_bullets(rows).items():
            letters, quote_off = "".join(re.findall(r"\(([a-e])\)", bullet)), "without its quote rule" in bullet
            if r in ROW_CLASSES and (letters != ROW_CLASSES[r].lower() or quote_off != ("D" in ROW_CLASSES[r])):
                p.append(f"{DOC_REL}: row {r} reads the classes ({letters}{', no quote rule' if quote_off else ''}) in the "
                         f"doc; the test reads {ROW_CLASSES[r]}")
        if ("without its quote rule" in pred) != any("D" in c for c in ROW_CLASSES.values()):
            p.append(f"{DOC_REL}: the Predicate and the test disagree on whether a row reads (d) without its quote rule")
        if sorted(g for g in t if "*" in g) != sorted(NAME_GLOBS):
            p.append(f"{DOC_REL}: the globs of (e) are {sorted(g for g in t if '*' in g)}; the test lists {sorted(NAME_GLOBS)}")
        for rx in (CLASS_A, CLASS_B):
            if rx.pattern not in t:
                p.append(f"{DOC_REL}: the doc does not spell the pattern {rx.pattern} the test reads")
        paren = re.search(r"machine roots \([^:)]*:([^)]*)\)", pred)
        roots = sorted(re.findall(r"`([A-Za-z]+)`", paren.group(1))) if paren else []
        if roots != sorted(ROOTS):
            p.append(f"{DOC_REL}: the machine roots of (d) are {roots}; the test lists {sorted(ROOTS)}")
        if OPERAND_END.pattern not in t:
            p.append(f"{DOC_REL}: the doc does not spell the operand-end set {OPERAND_END.pattern} the test reads")
        rng = re.search(r"(\d+)–(\d+) characters", pred)
        if rng is None or (int(rng.group(1)), int(rng.group(2))) != (HEX_MIN, HEX_MAX):
            p.append(f"{DOC_REL}: the commit-like word range of (c) is not {HEX_MIN} to {HEX_MAX}")
        if OWN_DOC not in t or "C-GLUE-<digits>" not in t:
            p.append(f"{DOC_REL}: the doc does not name its own family and file as the two exceptions")
        planted = {plant_line(C11, n) for n in DOC_PLANTS}
        bf = doc_para(sec, "B_f")
        if set(ticks(bf)) != planted:
            p.append(f"{DOC_REL}: the planted lines of B_f are not the descriptor's five plant lines")
        lens = re.search(r"of (\d+) \(a\), (\d+) \(b\), (\d+) \(c\), (\d+) \(d\) and (\d+) \(e\) characters", bf)
        if lens is None or [int(x) for x in lens.groups()] != [PLANT_LEN[n] for n in DOC_PLANTS]:
            p.append(f"{DOC_REL}: the hit lengths of the five lines in B_f are not {[PLANT_LEN[n] for n in DOC_PLANTS]}")
    else:
        idents = {w for w in t if re.fullmatch(r"[a-z_]+", w)}
        if idents != set(TRUTH_NEW) | set(EXEC_WORDS):
            p.append(f"{DOC_REL}: the backticked words of (a) and (b) are {sorted(idents)}; the test reads "
                     f"{sorted(set(TRUTH_NEW) | set(EXEC_WORDS))}")
        old = re.search(r"today's args line names \(([^)]*)\)", pred)
        if old is None or [w.strip() for w in old.group(1).split(",")] != TRUTH_OLD:
            p.append(f"{DOC_REL}: the nine words of today's args line are not {TRUTH_OLD}")
        ex = re.search(r"still name (.*)\.$", pred)
        if ex is None or [w for w in re.findall(r"[A-Za-z_]+", ex.group(1)) if w != "and"] != EXEC_NAMES:
            p.append(f"{DOC_REL}: the twelve execute args are not {EXEC_NAMES}")
    return p


def mirror_problems(cid, r, row):
    """A descriptor row mirrors the test's own expectation for it; it never sets it (a weakened descriptor reads red)."""
    want = ROW11_EXPECT[r] if cid == C11 else ROW12[r]["expect"]
    p = []
    if row.get("expect") != want:
        p.append(f"row {r}: the descriptor's expect {short(row.get('expect'))} is not the test's {short(want)}")
    setup = row.get("setup", {})
    if cid == C11:
        built = sorted(k for k, v in setup.items() if v == "build")
        if built != sorted(ROW_FILES[r]):
            p.append(f"row {r}: the descriptor builds {built}; the test reads {sorted(ROW_FILES[r])}")
    elif setup != ROW12[r]["setup"] or row.get("pair") != ROW12[r].get("pair"):
        p.append(f"row {r}: the descriptor's setup or pair is not the test's")
    return p


def descriptor_problems(cid, d, raw):
    """Section 5's shape of descriptor `d` (read from the text `raw`): why, setup, expect and today on every row; no
    machine path; no other id of this family; its rows and mutants agree with this file's constants."""
    p = []
    if d.get("claim") != cid:
        p.append(f"descriptor claim {d.get('claim')!r} != {cid}")
    for leak in {os.path.expanduser("~"), os.path.dirname(os.path.dirname(PLUGIN))}:
        if leak in raw:
            p.append("the descriptor holds an absolute path of this machine (section 5)")
    others = sorted(set(re.findall(r"C-GLUE-[0-9]+", raw)) - {cid})
    if others:
        p.append(f"the descriptor names another id of this family: {others} (section 5)")
    for r, row in d.get("rows", {}).items():
        missing = [k for k in ("why", "setup", "expect", "today") if k not in row]
        if missing:
            p.append(f"row {r} lacks {missing}")
        if r in ROWS[cid]:
            p += mirror_problems(cid, r, row)
    for m in d.get("mutants", []):
        missing = [k for k in ("name", "why", "expect", "today") if k not in m]
        if missing:
            p.append(f"mutant {m.get('name')} lacks {missing}")
        if cid == C11 and m.get("row") not in ROW_FILES:
            p.append(f"mutant {m.get('name')}: row {m.get('row')!r} is no row of the doc")
    if cid == C11:
        globs = sorted(m["glob"] for m in d.get("mutants", []) if "glob" in m and not m.get("upper"))
        if globs != sorted(NAME_GLOBS):
            p.append(f"the glob mutants plant {globs}; the doc's ten globs are {sorted(NAME_GLOBS)}")
    return p


def raw_fixture(cid):
    """The descriptor's file text, as it stands on disk."""
    with open(os.path.join(FIXTURES, f"{cid}.{LANE}.json"), encoding="utf-8") as f:
        return f.read()


def fixture_problems(cid):
    """The descriptor's file against section 5 and the doc's own text against this file's constants."""
    if not os.path.isfile(os.path.join(FIXTURES, f"{cid}.{LANE}.json")):
        return [f"fixtures/known-bad/{cid}.{LANE}.json is missing"]
    return descriptor_problems(cid, fixture(cid), raw_fixture(cid)) + doc_problems(cid)


def row_params(cid):
    return ROWS[cid] + [r for r in fixture(cid).get("rows", {}) if r not in ROWS[cid]]


def mutant_params(cid):
    return DOC_MUTANTS[cid] + [m["name"] for m in fixture(cid).get("mutants", []) if m["name"] not in DOC_MUTANTS[cid]]


def mutant(cid, name):
    got = [m for m in fixture(cid).get("mutants", []) if m.get("name") == name]
    assert len(got) == 1, f"{cid} mutant {name}: {len(got)} entries in fixtures/known-bad/{cid}.{LANE}.json; want one"
    return got[0]


# ---- the samples (test-only; written from the doc's text as patches over the base texts; never the build) -------------
SAMPLE_EX = [
    ("const LEGACY = args.legacy_handoff === true\n", r'''const LEGACY = args.legacy_handoff === true
// later units' test ids may read red while an earlier unit runs (a test-only sample of the loop glue, never shipped)
const laterIds = (i) => { const seen = new Set(args.units.slice(0, i + 1).flatMap((x) => x.test_ids)); const out = []; for (const x of args.units.slice(i + 1)) for (const id of x.test_ids) if (!seen.has(id)) { seen.add(id); out.push(id) } return out }
const laterRule = (i) => { const L = laterIds(i); return L.length ? `\nLater units: these test ids belong to units that run after this one, so they may read red now: ${JSON.stringify(L)}. Neither fix them nor block on them. Every test id of this unit and of every earlier unit must stay green.` : '' }
'''),
    ("for (const u of args.units) {\n", "for (const [i, u] of args.units.entries()) {\n"),
    ("Test ids that must be green: ${JSON.stringify(u.test_ids)}`, { label: `implement:${u.key}`",
     "Test ids that must be green: ${JSON.stringify(u.test_ids)}${laterRule(i)}`, { label: `implement:${u.key}`"),
]
SAMPLE_TL = [
    ("const BR = (step) => `truth/${A.slug}-${step}`\n", r'''const BR = (step) => `truth/${A.slug}-${step}`
// ---- loop glue (a test-only sample, never shipped): regression files, review resume, a kill re-run
const given = (k) => A[k] !== undefined
const REGRESSION = new Set(given('units_regression_files') ? A.units_regression_files : [])
if (given('kill_sha') && !(typeof A.kill_sha === 'string' && /^[0-9a-f]{7,40}$/.test(A.kill_sha))) throw Fail('truth-telling-loop: kill_sha must be 7 to 40 lowercase hex')
if (given('kill_note') && !given('kill_sha')) throw Fail('truth-telling-loop: kill_note needs kill_sha')
const KILL = given('kill_sha') ? `\nKILL ${A.kill_sha}${given('kill_note') ? ' ' + A.kill_note : ''}` : ''
const RESUME = A.review_resume === true
'''),
    ("const testFiles1 = (tests.r.test_files || []).map(rel).filter(isTestFile)\n",
     "const testFiles1 = (tests.r.test_files || []).map(rel).filter(isTestFile).filter((f) => !REGRESSION.has(f))\n"),
    ("Worktree: git -C ${A.repo} worktree add -b ${BR('review-' + u.key)} ${WT('review-' + u.key)} ${tests.r.branch}\n",
     r'''${RESUME ? `Worktree (resume): ${WT('review-' + u.key)} on branch ${BR('review-' + u.key)} already exists from a review that stopped part way. Do not recreate or reset the worktree or the branch. First read its commits since ${tests.r.branch} and its uncommitted diff. Keep the good commits; finish and commit the good edits; restore the rest with \`git checkout -- <file>\` (never stash). Then finish the whole review.` : `Worktree: git -C ${A.repo} worktree add -b ${BR('review-' + u.key)} ${WT('review-' + u.key)} ${tests.r.branch}`}
'''),
    ("const check2 = await agent(claimsCheckPromptFixed(WT('review'), review.branch), {",
     "const check2 = await agent(claimsCheckPromptFixed(WT('review'), review.branch) + KILL, {"),
    ("claims_commit: review.sha || claims.r.sha,", "claims_commit: (given('kill_sha') ? A.kill_sha : review.sha) || claims.r.sha,"),
]
SAMPLE_TS = [
    ('  args: { target, repo, base, context_paths, claims_path, test_hint, constraints, slug, scripts_dir: "<this skill dir>/scripts" }\n',
     '  args: { target, repo, base, context_paths, claims_path, test_hint, constraints, slug, scripts_dir: "<this skill dir>/scripts",\n'
     '          units_regression_files?, review_resume?, kill_sha?, kill_note? }\n'),
    ("It runs the three phases in order (each waits for the previous), then a Handoff step, and returns a JSON summary.\n",
     "It runs the three phases in order (each waits for the previous), then a Handoff step, and returns a JSON summary.\n\n"
     "**Loop glue (optional args; absent keeps today's run).** `units_regression_files`: test files of another claims "
     "family that the lanes run beside their own; they leave the claims_check calls and the handoff's test files. "
     "`review_resume: true` (lane mode): a lane reviewer stopped part way, so each lane prompt says to keep its "
     "worktree and branch and finish the review. `kill_sha` and `kill_note`: the merge head of a judge round's kill "
     "rows and a note; the handoff pins kill_sha as its claims commit and four prompts end with "
     "`KILL <kill_sha> <kill_note>`.\n"),
]
SAMPLE_ES = [
    ("the handoff's `test_ids`). Together the units cover every id in `baseline.failing`. Units run in order.\n",
     "the handoff's `test_ids`). Together the units cover every id in `baseline.failing`. Units run in order.\n"
     "While a unit runs, the test ids of later units may read red by design (their code does not exist yet): the "
     "builder and every lens neither fix nor block on them, and every id of this unit and of every earlier unit "
     "stays green.\n"),
]
SAMPLE_PATCHES = {"ex": SAMPLE_EX, "tl": SAMPLE_TL, "truth": SAMPLE_TS, "execute": SAMPLE_ES}


@functools.lru_cache(maxsize=None)
def sample(key):
    return apply_edits(base_text(RELS[key]), SAMPLE_PATCHES[key], f"sample {key}")


SAMPLE_FILES = {"ex": "execute.workflow.js", "tl": "truth-loop.workflow.js", "truth": "truth-telling-SKILL.md",
                "execute": "execute-SKILL.md"}


def write_samples(folder):
    """Write the four samples out; then EXECUTE_WORKFLOW, TRUTH_CHILD_WORKFLOW, TRUTH_TELLING_SKILL_MD and
    EXECUTE_SKILL_MD pointed at them turn every test of this file green (a scratch copy with one planted fault red)."""
    os.makedirs(folder, exist_ok=True)
    for k, fn in SAMPLE_FILES.items():
        with open(os.path.join(folder, fn), "w", encoding="utf-8") as f:
            f.write(sample(k))


def plant_after(text, prefix, line):
    lines = text.split("\n")
    at = [i for i, x in enumerate(lines) if x.startswith(prefix)]
    assert len(at) == 1, f"the plant anchor must start exactly one line: {prefix!r} starts {len(at)}"
    return "\n".join(lines[:at[0] + 1] + [line] + lines[at[0] + 1:])


# ---- the mutant runners ------------------------------------------------------------------------------------------------
_PARSED = {}


def parse_ok(text, tmp_path, what):
    """node --check on the wrapped workflow body (one run per distinct text)."""
    key = sha_bytes(text.encode("utf-8"))
    if key not in _PARSED:
        _PARSED[key] = parses(text, tempfile.mkdtemp(prefix="parse-", dir=str(tmp_path)))
    ok, err = _PARSED[key]
    assert ok, f"{what} does not parse (a syntax error never counts as the kill): {err}"


def class_set(res):
    return sorted({h[2] for h in res["hits"]})


def synthetic(m):
    """The synthetic name a glob mutant plants: one its glob matches (`upper`: the same name in capitals, which no glob
    matches, so a name read without its case would catch it and the control would turn red)."""
    name = glob_name(m["glob"])
    return name.upper() if m.get("upper") else name


def mutant_names(m):
    """(e)'s names for a mutant: the listed ones, plus one synthetic name the mutant's glob matches (four of the ten
    globs match no listed file today, so a name planted per glob has to come from the glob itself)."""
    if "glob" in m:
        return select_names(tracked_files() + ("skills/acme/" + synthetic(m),))
    return listed_names()


def expand(line, m=None):
    """A descriptor line's tokens: {name} = a synthetic name the mutant's glob matches; {own:N} = the own family's id
    with the digits N (a descriptor never spells another id of the family, section 5); {root:Name} = /Name/ (the user's
    deny list blocks a machine root spelled out in any plugin file, so a descriptor spells one in two pieces)."""
    if m is not None and "glob" in m:
        line = line.replace("{name}", synthetic(m))
    line = re.sub(r"\{own:([0-9]+)\}", lambda r: "C-GLUE-" + r.group(1), line)
    return re.sub(r"\{root:([A-Za-z]+)\}", lambda r: "/" + r.group(1) + "/", line)


def fault(good, m):
    """(the sample's texts with the mutant's one fault, the key of the file it sits in): a planted line (a glob mutant
    plants the synthetic name where the line says {name}) or an edited line (the replace branch of ADD)."""
    if "plant" in m:
        pl = m["plant"]
        return dict(good, **{pl["file"]: plant_after(good[pl["file"]], pl["after"], expand(pl["line"], m))}), pl["file"]
    e = m["edit"]
    edit = (expand(e["find"], m), expand(e["replace"], m))
    return dict(good, **{e["file"]: apply_edits(good[e["file"]], [edit], m["name"])}), e["file"]


def diff_pair(p):
    """A synthetic (base, new) pair of a diff-engine mutant: a run of one repeated line before the edit and, when `after`
    says so, behind it too (a long run on both sides of the edit), or explicit lines."""
    if "repeat" in p:
        pre = [p["repeat"]] * p["times"]
        post = [p["repeat"]] * p.get("after", 0)
        return "\n".join(pre + p["base_tail"] + post), "\n".join(pre + p["new_tail"] + post)
    return "\n".join(p["base_lines"]), "\n".join(p["new_lines"])


def today_11(row):
    """The last half of every C-GLUE-11 mutant test: the row on the real files, red today by design."""
    today = row11_problems(row)
    assert not today, "red today by design (the build is not there):\n" + "\n".join(today)


def today_12(row="12a"):
    """The last half of every C-GLUE-12 mutant test: the row on the real files, red today by design."""
    today = row12_problems(row)
    assert not today, "red today by design (the build is not there):\n" + "\n".join(today)


def masked(name, res, leaks):
    """A row's failure output holds no run data: every hit reads [file key, line, class, length] by type, every hit and
    every empty ADD gives one problem line, and no matched text of five characters or more appears in those lines."""
    for h in res["hits"]:
        kinds = [type(x).__name__ for x in h]
        assert kinds == ["str", "int", "str", "int"], f"{name}: a hit reads {kinds}, want [str, int, str, int]"
    out = glue11_problems(res)
    assert len(out) == len(res["hits"]) + len(res["empty"]), (
        f"{name}: {len(out)} problem lines for {len(res['hits'])} hits and {len(res['empty'])} empty ADD sets")
    text = "\n".join(out)
    assert not [t for t in leaks if len(t) > 4 and t in text], f"{name}: the failure output holds a matched text"


def check_mutant_11(name, tmp_path, m=None, good=None):
    """One fault on the sample: the sample meets the mutant's row, the fault turns the row red for exactly its named
    reason (the full result must equal the descriptor's expect, no hit beyond the changed line, one hit of the doc's
    length for each of the doc's five lines, no matched text in the output), a planted workflow still parses; then the
    row on the real files (red today by design: the build is not there). `m` and `good`: a harness test hands in a
    changed descriptor entry or a changed sample, and the checks below must refuse it."""
    fp = fixture_problems(C11)
    assert not fp, "\n".join(fp)
    m = m or mutant(C11, name)
    row, exp, names = m["row"], m["expect"], mutant_names(m)
    if name in PLANT_CLASS:  # the doc's five planted lines read as the doc names them, never as a descriptor says
        assert exp == {"empty": [], "classes": PLANT_CLASS[name]}, f"{name}: the descriptor's expect {exp} is not the doc's"
    keys = ROW_FILES[row]
    bases = {k: base_text(RELS[k]) for k in keys}
    good = good or {k: sample(k) for k in keys}
    for k in keys:
        if k in ("ex", "tl"):
            parse_ok(good[k], tmp_path, f"the {k.upper()} sample")
    clean = glue11_problems(glue11(good, bases, names, row))
    assert not clean, f"the sample misses {row} (a row no build could meet?): {clean}"
    if "plant" in m or "edit" in m:
        bad, k = fault(good, m)
        if k in ("ex", "tl"):
            parse_ok(bad[k], tmp_path, name)
        res = glue11(bad, bases, names, row)
        got = {"empty": res["empty"], "classes": class_set(res)}
        assert got == exp, f"{name}: got {got}, want {exp}: {glue11_problems(res)}"
        if name in PLANT_LEN:  # one hit, as long as the doc's line makes it
            assert [h[2:] for h in res["hits"]] == [[PLANT_CLASS[name][0], PLANT_LEN[name]]], (
                f"{name}: the hits read {[h[2:] for h in res['hits']]}, want one of {PLANT_LEN[name]} characters")
        changed = {n for n, _, _ in added(good[k], bad[k])}
        assert changed, f"{name}: the fault changed nothing"
        stray = [h for h in res["hits"] if h[0] != k or h[1] not in changed]
        assert not stray, f"{name}: hits beyond the changed line: {stray}"
        if m.get("exempts"):  # the rewritten line must hold a hit that its old text kept, or the control proves nothing
            raw = sum(len(line_hits(line, names, ROW_CLASSES[row]))
                      for n, line, _ in added(bases[k], bad[k]) if n in changed)
            assert raw > len([h for h in res["hits"] if h[0] == k]), (
                f"{name}: no hit of the rewritten line came from its old text: the exemption acts on nothing")
        masked(name, res, {t for _, line, _ in added(good[k], bad[k]) for _, t in line_hits(line, names, ROW_CLASSES[row])})
    elif "each" in m:  # synthetic lines on their own (no workflow around them): each line's hits by class and length
        found = []
        for case in m["each"]:
            hits = [[c, len(t)] for c, t in line_hits(expand(case["line"], m), names, ROW_CLASSES[row])]
            assert hits == case["hits"], f"{name}: line {case['line']!r}: got {hits}, want {case['hits']}"
            found += hits
        got = {"empty": [], "classes": sorted({c for c, _ in found})}
        assert got == exp, f"{name}: got {got}, want {exp}"
    elif "swap" in m:
        bad = dict(good, **{k: bases[k] for k in m["swap"]})
        res = glue11(bad, bases, names, row)
        assert glue11_problems(res), f"{name}: the null target survives {row}"
        got = {"empty": res["empty"], "classes": class_set(res)}
        assert got == exp, f"{name}: got {got}, want {exp}"
    elif m.get("oracle", {}).get("base") == "build":  # the build taken as its own base: every ADD set comes out empty
        res = glue11(good, good, names, row)
        got = {"empty": res["empty"], "classes": class_set(res)}
        assert got == exp, f"{name}: got {got}, want {exp}"
    elif "digest" in m.get("oracle", {}):
        rel = RELS[m["oracle"]["digest"]]
        pinned = BASE_SHA256[rel]
        wrong = pinned[:-1] + ("0" if pinned[-1] != "0" else "1")
        with pytest.raises(AssertionError) as e:
            base_text(rel, wrong)
        assert exp["refused"] in str(e.value), f"{name}: the base read refused for another reason: {e.value}"
    elif "diff" in m.get("oracle", {}):
        got = [[[n, line] for n, line, _ in added(*diff_pair(p))] for p in m["oracle"]["diff"]]
        assert got == exp["added"], f"{name}: got {short(got)}, want {short(exp['added'])}"
    elif "deny" in m:
        deny = os.path.join(str(tmp_path), "probe-deny.txt")  # outside the plugin tree, as the check demands
        with open(deny, "w", encoding="utf-8") as f:
            f.write("\n".join(m["deny"]) + "\n")
        code, rep = agnostic(deny)
        assert agnostic_problems(code, rep), f"{name}: a deny list that hits reads clean"
        files = sorted({h["file"].replace(os.sep, "/") for h in (rep or {}).get("hits", [])})
        assert code == exp["agnostic_exit"] and set(exp["hit_files"]) <= set(files), (
            f"{name}: exit {code}; the scan must hit {exp['hit_files']} (the build's files among the files scanned)")
    else:
        raise AssertionError(f"{name}: no plant, edit, each, swap, oracle or deny in the descriptor")
    today_11(row)


def check_mutant_12(name, m=None, good=None):
    """One fault on the sample SKILL.md files: the sample meets 12a, the fault gives exactly its expect (whole values,
    both files); then 12a on the real files (red today by design). `m` and `good`: as for check_mutant_11."""
    fp = fixture_problems(C12)
    assert not fp, "\n".join(fp)
    m = m or mutant(C12, name)
    good = good or {k: sample(k) for k in ("truth", "execute")}
    clean = row12_problems("12a", good)
    assert not clean, f"the sample misses 12a (a row no build could meet?): {clean}"
    bad = dict(good)
    for e in m.get("edits", []):
        bad[e["file"]] = apply_edits(bad[e["file"]], [(e["find"], e["replace"])], name)
    if "rename" in m:
        bad[m["rename"]["file"]] = rename(bad[m["rename"]["file"]], m["rename"]["from"], m["rename"]["to"])
    assert bad != good or "oracle" in m, f"{name}: the edits changed nothing"
    oracle = m.get("oracle", {})
    got = {"truth": truth_check(bad["truth"], new=oracle.get("truth_new", TRUTH_NEW)),
           "execute": execute_check(bad["execute"], words=tuple(oracle.get("execute_words", tuple(EXEC_WORDS))))}
    assert got == m["expect"], f"{name}: got {got}, want {m['expect']}"
    kept = {"truth": truth_check(good["truth"]), "execute": execute_check(good["execute"])}
    if m.get("control"):  # a control keeps the sample's result by design
        assert got == kept, f"{name}: a control moved the result of 12a: {got}"
    else:  # every fault must move it
        assert got != kept, f"{name}: survives 12a (UNKNOWN: the row cannot say no to this fault)"
    today_12()


# ---- the meta layer: the checks above must refuse a changed descriptor, doc, sample or helper (R18 on this file) --------
OTHER11 = C11[:-2] + "99"  # another id of the family, built here: no file of the plugin may spell one (section 5)
SLASH = "/"  # machine roots are built from pieces: the user's deny list blocks one spelled out in any plugin file


def root(name):
    return SLASH + name + SLASH


@contextlib.contextmanager
def patched(**names):
    """Swap module-level names of this file for the given values while a harness case runs."""
    with pytest.MonkeyPatch.context() as mp:
        for k, v in names.items():
            mp.setitem(globals(), k, v)
        yield


def refused(call, phrase):
    """`call` raises an AssertionError that holds `phrase`: the check under test says NO, and says why."""
    with pytest.raises(AssertionError) as e:
        call()
    assert phrase in str(e.value), f"refused, but not for {phrase!r}: {short(str(e.value), 400)}"


def put(d, path, value):
    for k in path[:-1]:
        d = d[k]
    d[path[-1]] = value


def base_texts(keys):
    return {k: base_text(RELS[k]) for k in keys}


def cases(table, cid):
    """The parametrized rows of a fault table that belong to claim `cid`, each named by its second field."""
    return [pytest.param(*row[1:], id=row[1]) for row in table if row[0] == cid]


HOME_LINE = "const scriptDirEarly = A.scripts_dir || '~/.claude/skills/truth-telling/scripts'"  # a TL line with its own ~/ path
HOME_NOTE = " // the default home of the skill"
NEXT_LINE = "const FIXTURES = A.fixtures_dir || 'fixtures/known-bad'"  # the TL line right below it
# C-GLUE-11's mutant runner: a changed descriptor entry or sample must stop it, for the reason the check names
HARNESS_11 = {  # case: (the mutant it starts from, a change to its entry m and to the sample texts g, the refusal)
    "class-not-the-docs": ("plant-claim-id", lambda m, g: put(m, ["expect", "classes"], ["b"]), "is not the doc's"),
    "fault-does-not-parse": ("plant-run-id-in-ex", lambda m, g: put(m, ["plant", "line"], "const = ;"),
                             "plant-run-id-in-ex does not parse"),
    "sample-does-not-parse": ("plant-claim-id", lambda m, g: g.update(ex=g["ex"] + "\nconst = ;"),
                              "the EX sample does not parse"),
    "edit-changes-nothing": ("edit-keeps-old-hit", lambda m, g: put(m, ["edit", "replace"], m["edit"]["find"]),
                             "the fault changed nothing"),
    "exemption-acts-on-nothing": ("control-own-family-id", lambda m, g: m.update(exempts=True), "acts on nothing"),
    "sample-misses-the-row": ("plant-claim-id", lambda m, g: g.update(base_texts(g)), "the sample misses"),
    "null-target-survives": ("null-target-ex", lambda m, g: m.update(swap=[]), "the null target survives"),
    "null-target-expect-differs": ("null-target-ex", lambda m, g: put(m, ["expect", "empty"], ["tl"]),
                                   "want {'empty': ['tl'], 'classes': []}"),
    "base-is-build-expect-differs": ("null-oracle-base-is-build", lambda m, g: put(m, ["expect", "empty"], ["ex"]),
                                     "want {'empty': ['ex'], 'classes': []}"),
    "deny-list-reads-clean": ("agnostic-probe", lambda m, g: m.update(deny=["".join(("zz", "qq", "xx"))]),
                              "reads clean"),
    "deny-exit-differs": ("agnostic-probe", lambda m, g: put(m, ["expect", "agnostic_exit"], 2), "the scan must hit"),
    "deny-files-differ": ("agnostic-probe", lambda m, g: put(m, ["expect", "hit_files"], ["skills/acme/none.js"]),
                          "the scan must hit"),
    "digest-refused-for-another-reason": ("null-oracle-digest",
                                          lambda m, g: put(m, ["expect", "refused"], "nothing of the kind"),
                                          "another reason"),
    "each-line-hits-differ": ("each-token-ends", lambda m, g: put(m, ["each", 0, "hits"], [["d", 99]]),
                              "want [['d', 99]]"),
    "each-classes-differ": ("each-token-ends", lambda m, g: put(m, ["expect", "classes"], ["a"]),
                            "want {'empty': [], 'classes': ['a']}"),
    "each-empty-differs": ("each-token-ends", lambda m, g: put(m, ["expect", "empty"], ["ex"]),
                           "want {'empty': ['ex'], 'classes': ['d']}"),
    "diff-engine-expect-differs": ("null-oracle-diff-engine", lambda m, g: put(m, ["expect", "added", 0, 0, 0], 252),
                                   "null-oracle-diff-engine: got"),
    "plant-length": ("plant-run-id", lambda m, g: put(m, ["plant", "line"], "// carried from run wf_0a1b2c3d4e5f6"),
                     "want one of 11 characters"),
    "plant-expect-differs": ("plant-run-id-in-ex", lambda m, g: put(m, ["expect", "classes"], ["a"]),
                             "want {'empty': [], 'classes': ['a']}"),
    "entry-without-a-fault": ("plant-claim-id", lambda m, g: m.pop("plant"), "no plant, edit, each, swap, oracle or deny"),
    "hit-beyond-the-changed-line": ("edit-keeps-old-hit", lambda m, g: (  # the sample keeps its old hit; the edit moves it
        g.update(tl=g["tl"].replace(HOME_LINE + "\n", HOME_LINE + HOME_NOTE + "\n")),
        put(m, ["edit", "find"], HOME_LINE + HOME_NOTE + "\n" + NEXT_LINE + "\n"),
        put(m, ["edit", "replace"], NEXT_LINE + "\n" + HOME_LINE + HOME_NOTE + "\n"),
        put(m, ["expect", "classes"], ["d"]), m.pop("exempts")), "hits beyond the changed line"),
}
# C-GLUE-12's mutant runner
HARNESS_12 = {
    "survives-12": ("control-any-case", lambda m, g: m.pop("control"), "survives 12a"),
    "control-moves": ("no-kill_sha", lambda m, g: m.update(control=True), "a control moved the result"),
    "sample-misses-12a": ("no-kill_sha", lambda m, g: g.update(base_texts(g)), "the sample misses 12a"),
    "expect-differs": ("no-kill_sha", lambda m, g: put(m, ["expect", "truth", "missing_new"], ["kill_note"]),
                       "no-kill_sha: got"),
    "edits-change-nothing": ("no-kill_sha", lambda m, g: put(m, ["edits", 0, "replace"], m["edits"][0]["find"]),
                             "the edits changed nothing"),
}


def harness_11(case, tmp_path):
    start, change, phrase = HARNESS_11[case]
    m = copy.deepcopy(mutant(C11, start))
    good = {k: sample(k) for k in ROW_FILES[m["row"]]}
    change(m, good)
    refused(lambda: check_mutant_11(start, tmp_path, m=m, good=good), phrase)
    today_11("11a")


def harness_12(case):
    start, change, phrase = HARNESS_12[case]
    m = copy.deepcopy(mutant(C12, start))
    good = {k: sample(k) for k in ("truth", "execute")}
    change(m, good)
    refused(lambda: check_mutant_12(start, m=m, good=good), phrase)
    today_12()


# the doc's text against this file's constants: one edit inside a claim's section, the pins it must trip, in order
DOC_FAULTS = [  # (claim, name, anchor (once in the section), what replaces it, a phrase per problem it must give)
    (C11, "row-renamed", "- 11b the two SKILL.md files", "- 11z the two SKILL.md files", ("the Rows of",)),
    (C11, "glob-dropped", "`*.spec.ts`, ", "", ("the globs of (e)",)),
    (C11, "glob-changed", "`*-design.md`", "`*-design.mdx`", ("the globs of (e)",)),
    (C11, "class-a-pattern", "`\\bC-[A-Z]+-[0-9]+\\b`", "`\\bC-[A-Z]+-[0-9]\\b`", ("does not spell the pattern",)),
    (C11, "class-b-pattern", "`\\bwf_[0-9a-f]{6,}`", "`\\bwf_[0-9a-f]{5,}`", ("does not spell the pattern",)),
    (C11, "row-11b-quote-rule-unsaid", "(d) without its quote\n  rule and (e)", "(d) and (e)", ("row 11b reads the classes",)),
    (C11, "row-11b-class-dropped", "(c), (d) without its quote\n  rule", "(c) without its quote\n  rule", ("row 11b reads the classes",)),
    (C11, "row-11a-class-dropped", "(c), (d) and (e), and the agnostic check", "(c) and (e), and the agnostic check",
     ("row 11a reads the classes",)),
    (C11, "row-11a-quote-rule-said", "(c), (d) and (e), and the agnostic check",
     "(c), (d) without its quote rule and (e), and the agnostic check", ("row 11a reads the classes",)),
    (C11, "predicate-quote-rule-unsaid", "reads class (d) without its quote rule (the form that starts at a quote)",
     "reads class (d) (the form that starts at a quote)", ("the Predicate and the test disagree",)),
    (C11, "root-dropped", "`srv`, ", "", ("the machine roots of (d)",)),
    (C11, "root-changed", "`Applications`", "`Application`", ("the machine roots of (d)",)),
    (C11, "hex-range", "7–64 characters", "7–65 characters", ("the commit-like word range of (c)",)),
    (C11, "own-family-unticked", "`C-GLUE-<digits>`", "C-GLUE-<digits>", ("does not name its own family and file",)),
    (C11, "own-name-unticked", "`loop-glue-claims.md`", "loop-glue-claims.md",
     ("does not name its own family and file",)),
    (C11, "planted-line", "`const R = '/acme/home/run'`", "`const R = '/acme/home/runs'`",
     ("the planted lines of B_f",)),
    (C11, "hit-length", "14 (d)", "15 (d)", ("the hit lengths of the five lines",)),
    (C11, "operand-end-set", "`[\\w$)\\]}]`", "`[\\w$)\\]]`", ("does not spell the operand-end set",)),
    (C12, "row-renamed", "- 12c a copy", "- 12d a copy", ("the Rows of",)),
    (C12, "word-unticked", "`review_resume`, ", "review_resume, ", ("the backticked words of (a) and (b)",)),
    (C12, "word-added", "`unit` as whole", "`unit` and `done` as whole", ("the backticked words of (a) and (b)",)),
    (C12, "old-word-added", "scripts_dir). (b)", "scripts_dir, units). (b)", ("the nine words of today's args line",)),
    (C12, "execute-arg-changed", "trailer and build_commands.", "trailer and build_command.",
     ("the twelve execute args",)),
]


def on_d(change):
    """A descriptor fault that edits the parsed descriptor and leaves its text alone."""
    return lambda d, raw: (change(d), raw)[1]


def drop_first_glob(d):
    d["mutants"].remove(next(m for m in d["mutants"] if "glob" in m and not m.get("upper")))


# a descriptor against section 5 and this file's constants: one edit, exactly one problem
DESCRIPTOR_FAULTS = [  # (claim, name, change(parsed descriptor, its text) -> its text, a phrase of the one problem)
    (C11, "other-claim", on_d(lambda d: put(d, ["claim"], OTHER11)), "descriptor claim"),
    (C11, "machine-path", lambda d, raw: raw + os.path.expanduser("~"), "absolute path of this machine"),
    (C11, "other-id", lambda d, raw: raw + OTHER11, "another id of this family"),
    (C11, "row-without-why", on_d(lambda d: d["rows"]["11a"].pop("why")), "lacks"),
    (C11, "row-without-today", on_d(lambda d: d["rows"]["11b"].pop("today")), "lacks"),
    (C11, "mutant-without-why", on_d(lambda d: d["mutants"][0].pop("why")), "lacks"),
    (C11, "mirror-expect", on_d(lambda d: put(d, ["rows", "11a", "expect", "agnostic_exit"], 1)),
     "the descriptor's expect"),
    (C11, "mirror-built", on_d(lambda d: put(d, ["rows", "11a", "setup", "tl"], "base")), "the descriptor builds"),
    (C11, "mutant-row", on_d(lambda d: put(d, ["mutants", 0, "row"], "11z")), "is no row of the doc"),
    (C11, "glob-mutant-dropped", on_d(drop_first_glob), "the glob mutants plant"),
    (C12, "mirror-setup", on_d(lambda d: put(d, ["rows", "12a", "setup", "truth"], "base")),
     "setup or pair is not the test's"),
    (C12, "mirror-pair", on_d(lambda d: put(d, ["rows", "12b", "pair"], "12c")), "setup or pair is not the test's"),
    (C12, "mirror-expect", on_d(lambda d: put(d, ["rows", "12c", "expect", "truth", "missing_new"], [])),
     "the descriptor's expect"),
]


def doc_fault(cid, find, replace, phrases):
    """The doc with one edit: the claim's own pins give exactly the problems named, in order; the other claim's pins
    and the unedited doc stay clean."""
    edited = edited_doc(cid, find, replace)
    got = doc_problems(cid, edited)
    assert len(got) == len(phrases) and all(ph in g for ph, g in zip(phrases, got)), f"{cid}: got {got}, want {phrases}"
    other = C12 if cid == C11 else C11
    assert doc_problems(other, edited) == [], f"an edit inside {cid} moved the pins of {other}"
    assert doc_problems(cid) == [], f"{cid}: the unedited doc must pass its own pins: {doc_problems(cid)}"


def descriptor_fault(cid, change, phrase):
    d, raw = copy.deepcopy(fixture(cid)), raw_fixture(cid)
    assert descriptor_problems(cid, d, raw) == [], f"{cid}: the unedited descriptor must pass section 5"
    got = descriptor_problems(cid, d, change(d, raw))
    assert len(got) == 1 and phrase in got[0], f"{cid}: got {got}, want one problem with {phrase!r}"


def run_row_11(name):
    """The row test of C-GLUE-11: the descriptor and the doc pass their pins, then the row reads clean on the files."""
    problems = fixture_problems(C11) + row11_problems(name)
    assert not problems, "\n".join(problems)


def run_row_12(name):
    """The row test of C-GLUE-12: the descriptor and the doc pass their pins, then the row reads clean on the files."""
    problems = fixture_problems(C12) + row12_problems(name)
    assert not problems, "\n".join(problems)


# ---- tests -------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", row_params(C11))
def test_C_GLUE_11_the_lines_the_build_adds_hold_no_run_data(name):
    """@claim C-GLUE-11 · 11a: against EX0 and TL0 (git show at base 09ee981b, full sha256 checked), ADD(EX) and
    ADD(TL) each hold a line and no ADD line holds a claim id outside C-GLUE-<digits>, a run id, a commit-like word, a
    path of this machine or a listed test, claims, map, handoff, spec or design file name; the agnostic check exits 0
    from the plugin root. 11b: the same for the two SKILL.md files, the path class without its quote rule. A hit prints
    file, line, class and length, never its text. today: RED (EX, TL and both SKILL.md files equal their base texts:
    every ADD set is empty)."""
    run_row_11(name)


@pytest.mark.parametrize("name", mutant_params(C11))
def test_C_GLUE_11_each_planted_fault_turns_its_row_red(name, tmp_path):
    """@claim C-GLUE-11 · can say NO: on the samples, each planted line (one per class, the doc's five lines first; a
    name per glob; each path form), each edited line (the replace branch) and each SKILL.md plant turns its row red for
    its own class only; EX0, TL0 or a SKILL.md itself (null target), the base taken from the build's own text, a
    perturbed pinned digest and a diff engine that would hide an edit (null oracle) read red; a probe deny list hits EX
    and TL; the controls (own family, own doc name, hex words just outside the bounds, relative paths, a URL, a regex
    literal, a rewritten line that keeps its old hit) stay green. Ends with the row on the real files. today: RED (the
    last half needs the build)."""
    check_mutant_11(name, tmp_path)


@pytest.mark.parametrize("name", row_params(C12))
def test_C_GLUE_12_both_skill_files_name_the_change_where_their_args_sit(name):
    """@claim C-GLUE-12 · 12a: the truth-telling Step 1 Workflow block names the four new args beside today's nine,
    and the execute SKILL.md has a line of Step 1 or of the Step 2 args lines holding later, red and unit as whole
    words (any case), those args lines still naming the twelve args. 12b: today's files (git show, digests checked)
    miss exactly the four names and the line, and keep every old name (paired with 12a). 12c: the built
    truth-telling SKILL.md passes, and its copy with kill_note renamed kill_notes misses exactly kill_note. today:
    RED (12a and 12c need the build; 12b's pair is 12a)."""
    run_row_12(name)


@pytest.mark.parametrize("name", mutant_params(C12))
def test_C_GLUE_12_each_planted_fault_turns_12a_red(name):
    """@claim C-GLUE-12 · can say NO: on the sample SKILL.md files, each of the four names dropped from the args lines
    and the execute line without `red` (the doc's mutants), the execute line with red or unit only inside a longer
    word, a plural name, the names only outside the block, the line outside its sections, an old name dropped and a
    perturbed expected name or word each gives exactly its expected result and turns 12a red. Ends with 12a on the
    real files. today: RED (the last half needs the build)."""
    check_mutant_12(name)


# ---- the meta layer: tests (R18 on this file: each check above must say NO to a changed input) ---------------------------
@pytest.mark.parametrize("case", list(HARNESS_11))
def test_C_GLUE_11_the_mutant_runner_refuses_a_changed_entry_or_sample(case, tmp_path):
    """@claim C-GLUE-11 · can say NO (the runner of the mutant tests): one change in a descriptor entry or in a sample (a
    class the doc does not name, a fault that does not parse, an edit that changes nothing, an exemption with nothing to
    exempt, a sample that misses its row, a null target that survives, a deny list that reads clean, one perturbed
    expectation of each kind) stops check_mutant_11 for the reason it names. Ends with the row on the real files.
    today: RED (the last half needs the build)."""
    harness_11(case, tmp_path)


@pytest.mark.parametrize("name, find, replace, phrases", cases(DOC_FAULTS, C11))
def test_C_GLUE_11_a_doc_edit_this_file_does_not_follow_reads_red(name, find, replace, phrases):
    """@claim C-GLUE-11 · can say NO (the doc against this file's constants): one edit inside the claim's section (a
    row, a glob, a class pattern, a machine root, the hex range, the own-family exception, a planted line, a hit length,
    the operand-end set) gives exactly the pin it trips; the other claim's pins and the unedited doc stay clean. Ends
    with the row on the real files. today: RED (the last half needs the build)."""
    doc_fault(C11, find, replace, phrases)
    today_11("11a")


@pytest.mark.parametrize("name, change, phrase", cases(DESCRIPTOR_FAULTS, C11))
def test_C_GLUE_11_a_descriptor_that_leaves_section_5_or_this_file_reads_red(name, change, phrase):
    """@claim C-GLUE-11 · can say NO (the descriptor against section 5 and this file): one edit (another claim, a path of
    this machine, another id of the family, a row or mutant without its why or today, a row that mirrors another expect
    or builds another file, a mutant on no row, a dropped glob mutant) gives exactly one problem. Ends with the row on
    the real files. today: RED (the last half needs the build)."""
    descriptor_fault(C11, change, phrase)
    today_11("11a")


def test_C_GLUE_11_a_problem_with_the_descriptor_or_the_doc_stops_every_runner(tmp_path):
    """@claim C-GLUE-11 · can say NO (the guard in front of every test): a problem of the descriptor or of the doc stops
    the row test and the mutant runner before they read a file. Ends with the row on the real files. today: RED (the
    last half needs the build)."""
    with patched(fixture_problems=lambda cid: [f"a planted problem of {cid}"]):
        refused(lambda: run_row_11("11a"), "a planted problem of " + C11)
        refused(lambda: check_mutant_11("plant-claim-id", tmp_path), "a planted problem of " + C11)
    with patched(row11_problems=lambda row: ["a planted problem of the row"]):
        refused(lambda: run_row_11("11a"), "a planted problem of the row")
    today_11("11a")


def test_C_GLUE_11_added_is_the_new_side_of_every_insert_and_replace_opcode():
    """@claim C-GLUE-11 · ADD(f): an inserted line, a replaced line (with the old line it replaces), a run of replaced
    lines; no deleted line and no kept line. Ends with the row on the real files. today: RED (the last half needs the
    build)."""
    assert added("a\nb", "a\nX\nb") == [(2, "X", "")]
    assert added("a\nb", "a\nY") == [(2, "Y", "b")]
    assert added("a\nb", "a\nb") == []
    assert added("a\nb", "a") == []
    assert added("a\nb\nc", "a\nX\nY\nZ\nc") == [(2, "X", "b"), (3, "Y", "b"), (4, "Z", "b")]
    today_11("11a")


def test_C_GLUE_11_a_quote_alone_in_a_regex_literal_starts_no_path_and_a_root_starts_one():
    """@claim C-GLUE-11 · (d): a quote after a slash that follows no operand opens a regex literal and starts nothing
    (every printable character but a letter, a digit, _, $, ), ] and } before that slash reads as no operand, a quote
    mark among them); a quote after an operand and a slash does start a path; the fourteen roots, ~/, a quote before /
    and a letter each start one token that runs to the next space or quote; a root after a word character, a dot or a }
    starts none. Ends with the row on the real files. today: RED (the last half needs the build)."""
    assert regex_quote("/'/g", 1) and regex_quote("(/'/g", 2) and regex_quote("= /'/", 3)
    assert not regex_quote("'", 0) and not regex_quote("x = '", 4)
    operand = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_$)]}"
    for code in range(32, 127):
        before = chr(code)
        assert regex_quote(before + "/'", 2) == (before not in operand), before
    assert not regex_quote("é/'", 2)
    assert path_hits("x = '/acme/run'") == ["/acme/run"]
    assert path_hits('x = "/acme/run"') == ["/acme/run"]
    assert path_hits("x = `/acme/run`") == ["/acme/run"]
    assert path_hits("x = '~/a b'") == ["~/a"]
    assert path_hits("see ~/a/b") == ["~/a/b"]
    assert path_hits("/'/g") == [] and path_hits("'a/b'") == [] and path_hits("x = '/9/y'") == []
    for line in ("x = '/acme/run'", 'x = "/acme/run"', "x = `/acme/run`", "run `/loop` or '/9/y'"):
        assert path_hits(line, quoted=False) == [], line  # no quote rule: a quoted placeholder starts nothing
    assert path_hits("x = '~/a b'", quoted=False) == ["~/a"] and path_hits("see ~/a/b", quoted=False) == ["~/a/b"]
    assert path_hits("x '" + root("Users") + "a'", quoted=False) == [root("Users") + "a"] == path_hits("x '" + root("Users") + "a'")
    for r in ROOTS:
        assert path_hits("cd " + root(r) + "x y") == [root(r) + "x"] == path_hits("cd " + root(r) + "x y", quoted=False), r
        assert path_hits("cd " + SLASH + r) == [], r
        for before in "a.}":
            assert path_hits(before + root(r) + "x") == [], (r, before)
    today_11("11a")


def test_C_GLUE_11_line_hits_finds_each_class_and_reads_only_the_classes_it_is_given():
    """@claim C-GLUE-11 · the five classes on one line each: an id outside the own family (the own family's id passes), a
    run id, a commit-like word (not a run id's tail), a path, a listed name; a class not asked for finds nothing; D
    finds a path without its quote rule (a quoted /acme/y stays no hit, ~/ and a root still count). Ends with the row
    on the real files. today: RED (the last half needs the build)."""
    other, own, run, word = "C-" + "ACME" + "-12", C11[:-2] + "205", "wf_" + "0a1b2c3d", "0a1b2c3d"
    assert line_hits(f"see {other} and {own}", ()) == [("a", other)]
    assert line_hits("x " + run, ()) == [("b", run)]
    assert line_hits("x " + word, ()) == [("c", word)]
    assert line_hits("x '/acme/y'", ()) == [("d", "/acme/y")]
    assert line_hits("see acme-claims.md here", ("acme-claims.md",)) == [("e", "acme-claims.md")]
    mixed = f"{other} {run} {word} '/acme/y' acme-claims.md"
    assert [c for c, _ in line_hits(mixed, ("acme-claims.md",))] == ["a", "b", "c", "d", "e"]
    for cls in "abcde":
        assert [c for c, _ in line_hits(mixed, ("acme-claims.md",), cls)] == [cls], cls
    assert [c for c, _ in line_hits(mixed, ("acme-claims.md",), "abce")] == ["a", "b", "c", "e"]
    assert [c for c, _ in line_hits(mixed, ("acme-claims.md",), "abcDe")] == ["a", "b", "c", "e"]  # D: no quote rule
    assert line_hits("`/acme/y` and ~/y and " + root("tmp") + "z", (), "D") == [("d", "~/y"), ("d", root("tmp") + "z")]
    assert line_hits("x '/acme/y'", (), "D") == [] and line_hits("x '/acme/y'", (), "dD") == [("d", "/acme/y")]
    assert line_hits("x '/acme/y' ~/y", (), "d") == [("d", "/acme/y"), ("d", "~/y")] and line_hits("x ~/y", (), "abce") == []
    today_11("11a")


def test_C_GLUE_11_glue11_counts_empty_adds_and_hits_and_spares_the_old_hit_of_a_rewritten_line():
    """@claim C-GLUE-11 · the row reader on synthetic texts: an ADD with no line reads empty; a hit reads [file, line,
    class, length]; row 11b reads (d) without its quote rule (a quoted path stays green, a ~/ path and a root path read
    red) and row 11a reads it whole; a rewritten line keeps a hit its old line held and counts a new one. Ends with
    the row on the real files. today: RED (the last half needs the build)."""
    run = "wf_" + "0a1b2c3d"
    one = glue11({"ex": "a\nb\n" + run, "tl": "a\nb"}, {"ex": "a\nb", "tl": "a\nb"}, (), "11a")
    assert one == {"empty": ["tl"], "hits": [["ex", 3, "b", 11]]}
    path = "const R = '/acme/x'"
    r11a = glue11({"ex": "z\n" + path, "tl": "z\nq"}, {"ex": "z", "tl": "z"}, (), "11a")
    r11b = glue11({"truth": "z\n" + path, "execute": "z\nq"}, {"truth": "z", "execute": "z"}, (), "11b")
    assert r11a == {"empty": [], "hits": [["ex", 2, "d", 7]]} and r11b == {"empty": [], "hits": []}
    for line, length in (("see ~/acme/x", 8), ("see " + root("tmp") + "x", 6), ("see '" + root("Users") + "x'", 8)):
        r11 = glue11({"truth": "z\n" + line, "execute": "z\nq"}, {"truth": "z", "execute": "z"}, (), "11b")
        assert r11 == {"empty": [], "hits": [["truth", 2, "d", length]]}, line
    old = "k\nx = '~/a'"
    rewritten = glue11({"ex": "k\nx = '~/a' // " + run, "tl": "k\nq"}, {"ex": old, "tl": "k"}, (), "11a")
    assert rewritten == {"empty": [], "hits": [["ex", 2, "b", 11]]}
    names = ("acme-claims.md",)
    named = glue11({"ex": "k\n// acme-claims.md", "tl": "k\nq"}, {"ex": "k", "tl": "k"}, names, "11a")
    assert named == {"empty": [], "hits": [["ex", 2, "e", 14]]}
    spaced = ("test_a b.py",)  # a name that holds a space: old lines read one by one, never joined into one line
    split = glue11({"ex": "k\nz test_a b.py", "tl": "k\nq"}, {"ex": "k\nx test_a\nb.py y", "tl": "k"}, spaced, "11a")
    assert split == {"empty": [], "hits": [["ex", 2, "e", 11]]}
    today_11("11a")


def test_C_GLUE_11_a_problem_line_names_file_line_class_and_length_and_masked_refuses_a_leak():
    """@claim C-GLUE-11 · what a failure prints: one line per empty ADD and per hit, file, line, class and length, never
    the matched text; masked() refuses a hit that holds a text, a missing problem line and a matched text of five
    characters or more. Ends with the row on the real files. today: RED (the last half needs the build)."""
    res = {"empty": ["ex"], "hits": [["tl", 12, "c", 9], ["ex", 3, "d", 14]]}
    got = glue11_problems(res)
    assert len(got) == 3
    assert got[0].startswith("ADD(EX) holds no line")
    assert got[1].startswith("TL line 12: class (c) a commit-like word, 9 characters")
    assert got[2].startswith("EX line 3: class (d) a path of this machine, 14 characters")
    ok = {"empty": [], "hits": [["ex", 3, "b", 11]]}
    masked("unit", ok, {"wf_" + "0a1b2c3d"})
    refused(lambda: masked("unit", {"empty": [], "hits": [["ex", 3, "b", "wf_" + "0a1b2c3d"]]}, set()), "a hit reads")
    with patched(glue11_problems=lambda r: []):
        refused(lambda: masked("unit", ok, set()), "problem lines for")
    with patched(glue11_problems=lambda r: ["leak: abcde"]):
        refused(lambda: masked("unit", ok, {"abcde"}), "holds a matched text")
    with patched(glue11_problems=lambda r: ["leak: abcd"]):
        masked("unit", ok, {"abcd"})  # a text of four characters or fewer is no run data
    today_11("11a")


def test_C_GLUE_11_agnostic_problems_reads_exit_json_and_hits_and_prints_no_entry_or_text():
    """@claim C-GLUE-11 · the agnostic half: exit 0 with ok and no hit reads clean; every other result (a hit, exit 1, no
    JSON, ok false, no hits key) gives one problem; an error shows its first clause, a hit shows file and line, never an
    entry or a line's text; ten hits at most. Ends with the row on the real files. today: RED (the last half needs the
    build)."""
    secret = "entry" + "-" + "zq7"
    clean = {"ok": True, "exit": 0, "hits": []}
    assert agnostic_problems(0, clean) == []
    hit = {"file": "skills/acme/a.js", "line": 3, "entry": secret, "text": "text of " + secret}
    for code, rep in ((1, clean), (0, None), (0, {"ok": False, "hits": []}), (0, {"ok": True}),
                      (0, dict(clean, hits=[hit]))):
        got = agnostic_problems(code, rep)
        assert len(got) == 1 and got[0].startswith("agnostic check: exit "), (code, rep, got)
        assert secret not in got[0]
    assert "no JSON printed" in agnostic_problems(0, None)[0]
    shown = agnostic_problems(0, dict(clean, hits=[hit]))[0]
    assert "skills/acme/a.js" in shown and "3" in shown
    got = agnostic_problems(2, {"ok": False, "exit": 2, "error": "deny list missing: " + secret})[0]
    assert "deny list missing" in got and secret not in got and "exit 2" in got
    many = dict(clean, hits=[dict(hit, file=f"file{n:02d}") for n in range(12)])
    shown = agnostic_problems(0, many)[0]
    assert "file09" in shown and "file10" not in shown
    today_11("11a")


def test_C_GLUE_11_row_11a_alone_carries_the_agnostic_result():
    """@claim C-GLUE-11 · row 11a adds the agnostic check's problems to its own and row 11b does not; a clean check adds
    none. Ends with the row on the real files. today: RED (the last half needs the build)."""
    bad = (1, {"ok": False, "hits": [{"file": "x", "line": 1}]})
    with patched(live_agnostic=lambda: bad):
        a = [p for p in row11_problems("11a") if "agnostic check" in p]
        b = [p for p in row11_problems("11b") if "agnostic check" in p]
    assert len(a) == 1 and a[0].startswith("11a: ") and b == []
    with patched(live_agnostic=lambda: (0, {"ok": True, "hits": []})):
        assert [p for p in row11_problems("11a") if "agnostic check" in p] == []
    today_11("11a")


def test_C_GLUE_11_a_row_the_doc_does_not_name_or_the_descriptor_lacks_reads_red():
    """@claim C-GLUE-11 · the rows-listed guard (R10): a row the descriptor holds and the doc does not name reads red; a
    row the doc names and the descriptor lacks reads red; a row or a mutant only the descriptor lists still runs as a
    test. Ends with the row on the real files. today: RED (the last half needs the build)."""
    assert "does not name" in row11_problems("11z")[0]
    empty = {"claim": C11, "rows": {}, "mutants": []}
    with patched(fixture=lambda cid: empty):
        for r in ROWS[C11]:
            got = row11_problems(r)
            assert len(got) == 1 and "missing from" in got[0], got
    extra = {"claim": C11, "rows": {"11a": {}, "11b": {}, "11z": {}}, "mutants": [{"name": "stray-mutant"}]}
    with patched(fixture=lambda cid: extra):
        assert row_params(C11) == ROWS[C11] + ["11z"]
        assert mutant_params(C11) == DOC_MUTANTS[C11] + ["stray-mutant"]
        assert "does not name" in row11_problems("11z")[0]
    twice = {"claim": C11, "rows": {}, "mutants": [{"name": "x"}, {"name": "x"}]}
    with patched(fixture=lambda cid: twice):
        refused(lambda: mutant(C11, "x"), "2 entries")
        refused(lambda: mutant(C11, "y"), "0 entries")
    today_11("11a")


def test_C_GLUE_11_a_missing_descriptor_reads_as_no_rows_and_red(tmp_path):
    """@claim C-GLUE-11 · a descriptor file that does not exist reads as no rows and no mutants, and its guard says the
    file is missing; the text read back is the file's. Ends with the row on the real files. today: RED (the last half
    needs the build)."""
    with patched(FIXTURES=str(tmp_path)):
        assert fixture.__wrapped__(C11) == {"claim": C11, "rows": {}, "mutants": []}
        got = fixture_problems(C11)
        assert len(got) == 1 and "is missing" in got[0], got
    assert json.loads(raw_fixture(C11)) == fixture(C11)
    today_11("11a")


def test_C_GLUE_11_today_11_refuses_a_row_that_holds_and_passes_one_that_reads_red():
    """@claim C-GLUE-11 · the last half of every mutant test reads the row on the real files and demands red today. Ends
    with the row on the real files. today: RED (the last half needs the build)."""
    with patched(row11_problems=lambda row: []):
        today_11("11a")
    with patched(row11_problems=lambda row: ["a planted problem"]):
        refused(lambda: today_11("11a"), "red today by design")
    today_11("11a")


def test_C_GLUE_11_names_by_glob_come_from_the_ten_globs_and_the_listing(tmp_path):
    """@claim C-GLUE-11 · (e): the names a glob matches, the doc's own name and the capitals excepted; the synthetic name
    of each glob matches it (an upper-case one matches none); the listing holds names and refuses an empty listing; the
    names of a mutant add the one its glob matches. Ends with the row on the real files. today: RED (the last half
    needs the build)."""
    mixed = ["a/test_a.py", "b/x-claims.md", "c/z.spec.ts", "d/" + OWN_DOC, "", "e/TEST_B.PY", "f/readme.md"]
    assert select_names(mixed) == ("test_a.py", "x-claims.md", "z.spec.ts")
    for g in NAME_GLOBS:
        assert fnmatch.fnmatchcase(glob_name(g), g), g
        assert select_names(["skills/acme/" + glob_name(g)]) == (glob_name(g),), g
        up = synthetic({"glob": g, "upper": True})
        assert up == glob_name(g).upper() and not any(fnmatch.fnmatchcase(up, h) for h in NAME_GLOBS), g
        assert synthetic({"glob": g}) == glob_name(g)
    assert listed_names() and all(any(fnmatch.fnmatchcase(n, g) for g in NAME_GLOBS) for n in listed_names())
    assert mutant_names({}) == listed_names()
    assert set(mutant_names({"glob": "*-spec.md"})) - set(listed_names()) == {"acme-spec.md"}
    assert set(mutant_names({"glob": "*-spec.md", "upper": True})) == set(listed_names())
    with patched(tracked_files=lambda: ()):
        refused(lambda: listed_names.__wrapped__(), "names no test")
    with pytest.MonkeyPatch.context() as mp:  # a file system that folds case must not widen the doc's globs
        mp.setattr(os.path, "normcase", lambda s: s.lower())
        for g in NAME_GLOBS:
            assert select_names(["skills/acme/" + synthetic({"glob": g, "upper": True})]) == (), g
    parse_ok("const a = 1;", tmp_path, "a probe")
    refused(lambda: parse_ok("const = ;", tmp_path, "a probe"), "a probe does not parse")
    today_11("11a")


def test_C_GLUE_11_the_descriptor_tokens_and_the_fault_builders_read_as_the_doc_says(tmp_path):
    """@claim C-GLUE-11 · {name}, {own:N} and {root:Name} expand as the descriptor says; a plant needs exactly one anchor
    line; a diff pair repeats a line before and, when told, after the edit, or reads explicit lines; the classes of a
    result sort; the four samples written out equal the samples. Ends with the row on the real files. today: RED (the
    last half needs the build)."""
    assert expand("// {name} x", {"glob": "*-spec.md"}) == "// acme-spec.md x"
    assert expand("// {name} x") == "// {name} x"
    assert expand("// {own:205} {own:7}") == f"// {C11[:-2]}205 {C11[:-2]}7"
    assert expand("a {root:Users}b {root:tmp}c") == f"a {root('Users')}b {root('tmp')}c"
    assert plant_after("a\nb\nc", "b", "X") == "a\nb\nX\nc"
    refused(lambda: plant_after("a\nb", "zz", "X"), "must start exactly one line")
    refused(lambda: plant_after("a1\na2", "a", "X"), "must start exactly one line")
    edited, key = fault({"tl": "one\ntwo\nthree"}, {"name": "acme", "edit": {
        "file": "tl", "find": "two", "replace": "two {own:7} {root:Users}"}})
    assert key == "tl" and edited == {"tl": f"one\ntwo {C11[:-2]}7 {root('Users')}\nthree"}
    planted, key = fault({"ex": "one\ntwo"}, {"name": "acme", "glob": "*-spec.md", "plant": {
        "file": "ex", "after": "one", "line": "// {name} {own:7}"}})
    assert key == "ex" and planted == {"ex": f"one\n// acme-spec.md {C11[:-2]}7\ntwo"}
    same = {"repeat": "same", "times": 2, "base_tail": ["X"], "new_tail": ["Y"]}
    assert diff_pair(same) == ("same\nsame\nX", "same\nsame\nY")
    assert diff_pair(dict(same, after=1)) == ("same\nsame\nX\nsame", "same\nsame\nY\nsame")
    assert diff_pair({"base_lines": ["a"], "new_lines": ["b", "c"]}) == ("a", "b\nc")
    assert class_set({"hits": [["ex", 1, "b", 3], ["tl", 2, "a", 3], ["ex", 5, "b", 4]]}) == ["a", "b"]
    assert class_set({"hits": []}) == []
    write_samples(str(tmp_path / "out"))
    for k, fn in SAMPLE_FILES.items():
        assert file_text(os.path.join(str(tmp_path), "out", fn)) == sample(k), k
    today_11("11a")


def test_C_GLUE_11_the_doc_readers_cut_a_section_a_paragraph_and_the_ticks():
    """@claim C-GLUE-11 · the readers of the doc: a section ends at the next heading or at a rule, an absent heading reads
    None, an edit needs its anchor once inside the claim's own section, a paragraph reads on one line, ticks come in
    order, a plant line reads from the descriptor and only when one entry has it. Ends with the row on the real files.
    today: RED (the last half needs the build)."""
    text = "#### one head\nA\n---\ntail\n#### two head\nB\n## 2 rest\nC\n"
    assert doc_section("one", text) == "\nA\n" and doc_section("two", text) == "\nB\n"
    assert doc_section("one", "#### one head\nA\n#### two head\nB") == "\nA\n"
    assert doc_section("one", "#### one head\nA\n## 2 rest\nB") == "\nA\n"
    assert doc_section("one", "#### one head\nA\n---\nB\nC") == "\nA\n"
    assert doc_section("one", "#### one head\nA\nB") == "\nA\nB"
    assert doc_section("nine", text) is None and doc_span("nine", text) is None
    refused(lambda: edited_doc(C11, "an anchor the section does not hold", "x"), "times in the section; want one")
    refused(lambda: edited_doc(C11, "11a", "x"), "times in the section; want one")
    refused(lambda: edited_doc(C11, "- 12c a copy", "x"), "times in the section; want one")
    sec = "**Predicate.** one  two\n`a` `b` more\n\n**Rows.** x\n**Tail** y"
    assert doc_para(sec, "Predicate") == "one two `a` `b` more" and doc_para(sec, "Rows") == "x"
    assert doc_para(sec, "Nope") == ""
    assert ticks("x `a` y `b c` z") == ["a", "b c"] and ticks("none") == []
    assert plant_line(C11, "plant-run-id") == mutant(C11, "plant-run-id")["plant"]["line"]
    assert plant_line(C11, "no-such-mutant") is None
    one = {"mutants": [{"name": "x", "plant": {"line": "L"}}, {"name": "y"}]}
    with patched(fixture=lambda cid: one):
        assert plant_line(C11, "x") == "L" and plant_line(C11, "y") is None
    two = {"mutants": [{"name": "x", "plant": {"line": "L"}}, {"name": "x", "plant": {"line": "M"}}]}
    with patched(fixture=lambda cid: two):
        assert plant_line(C11, "x") is None
    today_11("11a")


def test_C_GLUE_11_a_doc_without_the_claims_section_reads_red():
    """@claim C-GLUE-11 · the doc with the claim's heading renamed gives one problem, no section. Ends with the row on
    the real files. today: RED (the last half needs the build)."""
    heading = "#### " + C11 + " "
    text = doc_text().replace(heading, "#### " + OTHER11 + " ")
    assert text != doc_text()
    got = doc_problems(C11, text)
    assert len(got) == 1 and f"no `#### {C11}` section" in got[0], got
    today_11("11a")


# ---- C-GLUE-12 ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case", list(HARNESS_12))
def test_C_GLUE_12_the_mutant_runner_refuses_a_changed_entry_or_sample(case):
    """@claim C-GLUE-12 · can say NO (the runner of the mutant tests): one change in a descriptor entry or in a sample (a
    control that moves the result, a fault that moves nothing, a sample that misses 12a, a perturbed expectation, edits
    that change nothing) stops check_mutant_12 for the reason it names. Ends with 12a on the real files. today: RED
    (the last half needs the build)."""
    harness_12(case)


@pytest.mark.parametrize("name, find, replace, phrases", cases(DOC_FAULTS, C12))
def test_C_GLUE_12_a_doc_edit_this_file_does_not_follow_reads_red(name, find, replace, phrases):
    """@claim C-GLUE-12 · can say NO (the doc against this file's constants): one edit inside the claim's section (a row,
    a backticked word, a word of today's args line, an execute arg) gives exactly the pin it trips; the other claim's
    pins and the unedited doc stay clean. Ends with 12a on the real files. today: RED (the last half needs the
    build)."""
    doc_fault(C12, find, replace, phrases)
    today_12()


@pytest.mark.parametrize("name, change, phrase", cases(DESCRIPTOR_FAULTS, C12))
def test_C_GLUE_12_a_descriptor_that_leaves_section_5_or_this_file_reads_red(name, change, phrase):
    """@claim C-GLUE-12 · can say NO (the descriptor against section 5 and this file): one edit (a row built from another
    setup, paired with another row, or expecting another result) gives exactly one problem. Ends with 12a on the real
    files. today: RED (the last half needs the build)."""
    descriptor_fault(C12, change, phrase)
    today_12()


def test_C_GLUE_12_a_problem_with_the_descriptor_or_the_doc_stops_every_runner():
    """@claim C-GLUE-12 · the guard in front of every test: a problem of the descriptor or of the doc stops the row test
    and the mutant runner before they read a file. Ends with 12a on the real files. today: RED (the last half needs
    the build)."""
    with patched(fixture_problems=lambda cid: [f"a planted problem of {cid}"]):
        refused(lambda: run_row_12("12a"), "a planted problem of " + C12)
        refused(lambda: check_mutant_12("no-kill_sha"), "a planted problem of " + C12)
    with patched(row12_problems=lambda row, texts=None: ["a planted problem of the row"]):
        refused(lambda: run_row_12("12a"), "a planted problem of the row")
    today_12()


def test_C_GLUE_12_whole_reads_whole_words_and_rename_changes_only_them():
    """@claim C-GLUE-12 · a word counts only whole (no word character on either side, a literal never read as a pattern,
    a pattern only when told, case only when told); rename changes only whole words. Ends with 12a on the real files.
    today: RED (the last half needs the build)."""
    assert whole("a.b", "a.b") and not whole("a.b", "axb")
    assert whole("kill_sha", "x kill_sha y") and not whole("kill_sha", "kill_shas") and not whole("kill_sha", "xkill_sha")
    assert not whole("red", "required") and not whole("unit", "community") and not whole("unit", "units")
    assert whole("units?", "UNITS", rx=True, flags=re.I) and not whole("units?", "UNITS", rx=True)
    assert whole("units?", "the unit runs", rx=True) and not whole("units?", "community", rx=True)
    assert rename("kill_note kill_notes", "kill_note", "X") == "X kill_notes"
    assert rename("a.b axb", "a.b", "X") == "X axb" and rename("xkill_note", "kill_note", "X") == "xkill_note"
    today_12()


def test_C_GLUE_12_the_readers_find_the_one_section_and_the_args_lines():
    """@claim C-GLUE-12 · the section and args-line readers: a text without a `## Step 1` section, with two, without a
    fenced block that holds the workflow name, or whose block holds no args: line gives its own scope message; the
    execute reader asks for one Step 1 and one Step 2 and a fenced block with args. Ends with 12a on the real files.
    today: RED (the last half needs the build)."""
    assert from_args(["x", "a args: b", "c"]) == ["a args: b", "c"] and from_args(["x", "y"]) is None
    assert "0 sections" in truth_check("# t\n")["scope"] and "want one" in truth_check("# t\n")["scope"]
    two = "## Step 1 a\n\n## Step 1 b\n"
    assert "2 sections" in truth_check(two)["scope"]
    fence = "```"
    nofence = "## Step 1 a\ntext\n"
    assert TL_BLOCK in truth_check(nofence)["scope"]
    noargs = f"## Step 1 a\n{fence}\nrun {TL_BLOCK}\n{fence}\n"
    assert "no args: line" in truth_check(noargs)["scope"]
    assert "0 `## Step 1`" in execute_check("# e\n")["scope"]
    only1 = "## Step 1 a\nx\n"
    assert "0 `## Step 2`" in execute_check(only1)["scope"]
    nofence2 = "## Step 1 a\nx\n## Step 2 b\ny\n"
    assert "no fenced block" in execute_check(nofence2)["scope"]
    noargs2 = f"## Step 1 a\nx\n## Step 2 b\n{fence}\nq\n{fence}\n"
    assert "no args: line" in execute_check(noargs2)["scope"]
    today_12()


def test_C_GLUE_12_the_rows_read_the_texts_they_are_given_and_pair_12b_with_12a():
    """@claim C-GLUE-12 · the row reader on given texts: the samples meet 12a and 12c, 12b reads today's files and its
    pair reads the given ones, today's files miss 12a and 12b through the pair, a copy with kill_note renamed misses 12c
    before the rename. Ends with 12a on the real files. today: RED (the last half needs the build)."""
    good = {k: sample(k) for k in ("truth", "execute")}
    base = base_texts(("truth", "execute"))
    assert row12_problems("12a", good) == [] and row12_problems("12b", good) == [] and row12_problems("12c", good) == []
    assert row12_problems("12a", base) and row12_problems("12b", base)
    broken = dict(good, truth=rename(good["truth"], "kill_note", "kill_notes"))
    got = row12_problems("12c", broken)
    assert len(got) == 1 and got[0].startswith("12c: ") and "before the rename" in got[0], got
    today_12()


def test_C_GLUE_12_a_row_the_doc_does_not_name_or_the_descriptor_lacks_reads_red():
    """@claim C-GLUE-12 · the rows-listed guard (R10): a row the descriptor holds and the doc does not name reads red; a
    row the doc names and the descriptor lacks reads red; an empty descriptor lists the doc's rows and mutants only.
    Ends with 12a on the real files. today: RED (the last half needs the build)."""
    assert "does not name" in row12_problems("12z")[0]
    empty = {"claim": C12, "rows": {}, "mutants": []}
    with patched(fixture=lambda cid: empty):
        for r in ROWS[C12]:
            got = row12_problems(r)
            assert len(got) == 1 and "missing from" in got[0], got
        assert row_params(C12) == ROWS[C12] and mutant_params(C12) == DOC_MUTANTS[C12]
    today_12()


def test_C_GLUE_12_today_12_refuses_a_row_that_holds_and_passes_one_that_reads_red():
    """@claim C-GLUE-12 · the last half of every mutant test reads 12a on the real files and demands red today. Ends with
    12a on the real files. today: RED (the last half needs the build)."""
    with patched(row12_problems=lambda row: []):
        today_12()
    with patched(row12_problems=lambda row: ["a planted problem"]):
        refused(lambda: today_12(), "red today by design")
    today_12()


def test_C_GLUE_11_the_runner_refuses_a_failure_output_that_leaks_a_matched_text(tmp_path):
    """@claim C-GLUE-11 · what a failure prints, inside the runner: a problem line that holds the matched text of a hit
    stops check_mutant_11 (the wiring of masked(), not masked() alone). Ends with the row on the real files. today: RED
    (the last half needs the build)."""
    leak = "wf_" + "0a1b2c3d"  # the matched text of the plant, built here
    with patched(glue11_problems=lambda r: [f"hit {leak}"] * (len(r["hits"]) + len(r["empty"]))):
        refused(lambda: check_mutant_11("plant-run-id", tmp_path), "holds a matched text")
    today_11("11a")


def test_C_GLUE_11_the_harness_helpers_refuse_a_call_that_passes_or_fails_for_another_reason():
    """@claim C-GLUE-11 · the helpers the meta tests stand on say NO too: refused() fails a call that raises nothing and
    a call that raises another reason; put() sets one value on a path and nothing else; cases() keeps the rows of one
    claim, each named by its second field; patched() swaps a module name for the block and restores it, also after an
    error. Ends with the row on the real files. today: RED (the last half needs the build)."""

    def passes():
        return None

    def fails():
        assert False, "the first reason"

    refused(fails, "the first reason")
    with pytest.raises(pytest.fail.Exception):  # a call that raises nothing
        refused(passes, "the first reason")
    with pytest.raises(AssertionError):  # a call that raises another reason
        refused(fails, "the second reason")
    d = {"a": {"b": [1, {"c": 2}]}, "z": 0}
    put(d, ["a", "b", 1, "c"], 9)
    put(d, ["z"], 5)
    assert d == {"a": {"b": [1, {"c": 9}]}, "z": 5}
    table = [("k1", "n1", 1), ("k2", "n2", 2), ("k1", "n3", 3)]
    got = cases(table, "k1")
    assert [p.id for p in got] == ["n1", "n3"] and [p.values for p in got] == [("n1", 1), ("n3", 3)]
    assert cases(table, "k9") == []
    assert root("acme") == SLASH + "acme" + SLASH and len(root("acme")) == len("acme") + 2
    with patched(SLASH="x", zz_new_name=5):
        assert SLASH == "x" and globals()["zz_new_name"] == 5
    assert SLASH == "/" and "zz_new_name" not in globals()
    with pytest.raises(KeyError):
        with patched(SLASH="x"):
            raise KeyError("boom")
    assert SLASH == "/"
    today_11("11a")


def test_C_GLUE_11_the_fault_helpers_refuse_a_moved_pin_a_wrong_count_and_a_dirty_original():
    """@claim C-GLUE-11 · doc_fault() and descriptor_fault() say NO to their own faults: a doc edit that gives another
    problem or another count, one that moves the other claim's pins, an unedited doc or descriptor that reads dirty, a
    descriptor change that gives no problem, two problems or another one. Ends with the row on the real files. today:
    RED (the last half needs the build)."""
    cid, _, find, replace, phrases = next(r for r in DOC_FAULTS if r[0] == C11)
    doc_fault(cid, find, replace, phrases)
    refused(lambda: doc_fault(cid, find, replace, phrases + ("a second problem",)), "want")
    refused(lambda: doc_fault(cid, find, replace, ("a problem of another kind",)), "want")
    real_doc = doc_problems
    with patched(doc_problems=lambda c, text=None: ["a planted pin"] if c == C12 and text is not None else real_doc(c, text)):
        refused(lambda: doc_fault(cid, find, replace, phrases), "moved the pins of")
    with patched(doc_problems=lambda c, text=None: ["a planted pin"] if text is None else real_doc(c, text)):
        refused(lambda: doc_fault(cid, find, replace, phrases), "the unedited doc must pass")
    dcid, _, change, phrase = next(r for r in DESCRIPTOR_FAULTS if r[0] == C11)
    descriptor_fault(dcid, change, phrase)
    refused(lambda: descriptor_fault(dcid, change, "a problem of another kind"), "want one problem with")
    refused(lambda: descriptor_fault(dcid, lambda d, raw: raw, phrase), "want one problem with")
    refused(lambda: descriptor_fault(dcid, lambda d, raw: raw + OTHER11 + os.path.expanduser("~"), "another id of this family"),
            "want one problem with")
    real_desc = descriptor_problems
    raw0 = raw_fixture(dcid)
    with patched(descriptor_problems=lambda c, d, raw: ["a planted problem"] if raw == raw0 else real_desc(c, d, raw)):
        refused(lambda: descriptor_fault(dcid, change, phrase), "the unedited descriptor must pass section 5")
    today_11("11a")


def test_C_GLUE_12_the_fault_helpers_refuse_a_moved_pin_a_wrong_count_and_a_dirty_original():
    """@claim C-GLUE-12 · doc_fault() and descriptor_fault() on this claim's own rows: a doc edit that gives another
    problem or another count, one that moves the other claim's pins, an unedited doc or descriptor that reads dirty, a
    descriptor change that gives no problem or another one. Ends with 12a on the real files. today: RED (the last half
    needs the build)."""
    cid, _, find, replace, phrases = next(r for r in DOC_FAULTS if r[0] == C12)
    doc_fault(cid, find, replace, phrases)
    refused(lambda: doc_fault(cid, find, replace, phrases + ("a second problem",)), "want")
    refused(lambda: doc_fault(cid, find, replace, ("a problem of another kind",)), "want")
    real_doc = doc_problems
    with patched(doc_problems=lambda c, text=None: ["a planted pin"] if c == C11 and text is not None else real_doc(c, text)):
        refused(lambda: doc_fault(cid, find, replace, phrases), "moved the pins of")
    with patched(doc_problems=lambda c, text=None: ["a planted pin"] if text is None else real_doc(c, text)):
        refused(lambda: doc_fault(cid, find, replace, phrases), "the unedited doc must pass")
    dcid, _, change, phrase = next(r for r in DESCRIPTOR_FAULTS if r[0] == C12)
    descriptor_fault(dcid, change, phrase)
    refused(lambda: descriptor_fault(dcid, change, "a problem of another kind"), "want one problem with")
    refused(lambda: descriptor_fault(dcid, lambda d, raw: raw, phrase), "want one problem with")
    real_desc = descriptor_problems
    raw0 = raw_fixture(dcid)
    with patched(descriptor_problems=lambda c, d, raw: ["a planted problem"] if raw == raw0 else real_desc(c, d, raw)):
        refused(lambda: descriptor_fault(dcid, change, phrase), "the unedited descriptor must pass section 5")
    today_12()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: test_loop_glue_static.py <folder to write the four samples into>")
    write_samples(sys.argv[1])
