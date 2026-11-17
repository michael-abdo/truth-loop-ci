r"""Loop glue, lane `static`: claims C-GLUE-11 and C-GLUE-12 of docs/specs/loop-glue-claims.md (sections 1, 5, 6).

C-GLUE-11. ADD(f) = the new side of every `insert` and `replace` opcode of difflib.SequenceMatcher(None, f0 lines, f
lines, autojunk=False), lines = the text split on "\n". A replaced line counts whole, except a hit its old lines already
held (a rewritten base line keeps its old text). Row 11a reads EX (skills/execute/scripts/execute.workflow.js) and TL
(skills/truth-telling/scripts/truth-loop.workflow.js); row 11b reads the two SKILL.md files. Each ADD set holds a line,
and no ADD line holds (a) a match of \bC-[A-Z]+-[0-9]+\b outside the C-GLUE-<digits> family; (b) a match of
\bwf_[0-9a-f]{6,}; (c) a whole word (a maximal \w+ run) of 7 to 64 characters from [0-9a-f] with a digit and a letter;
(d) a path of this machine (11a only: SKILL.md prose holds placeholders such as /path/to/the/repo): a quote (' " or a
backtick) directly followed by / and a letter or by ~/ (read wide: a closing quote counts too; a quote alone in a regex
literal such as /'/g starts nothing), or ~/ or one of the doc's fourteen machine roots anywhere (not after a word
character, a dot or a }); (e) the base name of a file that `git ls-files` lists under the plugin and that one of the
doc's ten globs matches, the doc's own name excepted. Row 11a also runs the agnostic check from the plugin root as the
plugin gate runs it with the user's deny list: it exits 0 with no hit. A missing deny list exits 2 and reads red, never
a skip. A failure shows file, line, class and length of a hit, never the matched text, an entry or a line's text.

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

Can say NO (R6, R18): fixtures/known-bad/C-GLUE-11.static.json and C-GLUE-12.static.json hold the doc's rows (ROWS below
is the rows-listed guard, R10) and its mutants (DOC_MUTANTS is the same guard for them). Each mutant plants one fault in
a sample written here from the doc's text as patches over the base texts (house pattern SAMPLE_PATCHES; test-only, never
shipped, never the build): the sample meets the rows, the fault turns its row red for exactly its named reason (whole
values: the full result must equal the mutant's expect, and no hit may sit beyond the changed line), a planted workflow
still parses under node, and then the row runs on the real files. A fault is a planted line, an edited line (the replace
branch), a planted name per glob, or a planted path form. Null-target: EX0, TL0 or a SKILL.md at base; null-oracle: the
base taken from the build's own text, a perturbed pinned digest, one perturbed expected name or word, and the diff
itself (a repeated base line next to an edit never lands in ADD). Controls (an own-family id, the doc's own name, hex
words just outside the bounds, a relative path, a URL, a regex literal, a rewritten base line that keeps its old hit;
the later/red/unit line in capitals) must stay green, so the checks never read wider than the doc. write_samples(folder)
writes the four samples out; run this file on them with the four variables above and every test reads green.

Red today by design: EX, TL and both SKILL.md files equal their base texts, so ADD is empty (11a, 11b) and neither
SKILL.md names the change (12a, 12c). Each test pairs a half that holds today (the base, the sample, the planted faults)
with a half that needs the build (the row on the real files, last), so every test reads red today.
"""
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
ROW_CLASSES = {"11a": "abcde", "11b": "abce"}  # (d) skips the SKILL.md files: their prose holds /path/to/the/repo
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
    p = subprocess.run([need("git"), "-C", PLUGIN, "show", f"{BASE_COMMIT}:./{rel}"], capture_output=True,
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


def path_hits(line):
    """(d): the path tokens `line` starts, one per start index (a token runs to the next space or quote)."""
    starts = {m.start() + 1 for m in QUOTE_PATH.finditer(line) if not regex_quote(line, m.start())}
    starts |= {m.start() for m in HOME_PATH.finditer(line)} | {m.start() for m in ROOT_PATH.finditer(line)}
    out = []
    for i in sorted(starts):
        end = TOKEN_END.search(line, i)
        out.append(line[i:end.start() if end else len(line)])
    return out


def line_hits(line, names, classes="abcde"):
    """Every (class, text) the doc's classes find in `line`; the text stays inside the test, nothing prints it."""
    hits = []
    if "a" in classes:
        hits += [("a", m.group(0)) for m in CLASS_A.finditer(line) if not OWN_FAMILY.fullmatch(m.group(0))]
    if "b" in classes:
        hits += [("b", m.group(0)) for m in CLASS_B.finditer(line)]
    if "c" in classes:
        hits += [("c", w) for w in WORD.findall(line)
                 if HEX_WORD.fullmatch(w) and re.search(r"[0-9]", w) and re.search(r"[a-f]", w)]
    if "d" in classes:
        hits += [("d", t) for t in path_hits(line)]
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


def doc_section(cid):
    """The claim's section of the doc: from its `#### <id>` heading to the next heading or rule."""
    t = doc_text()
    m = re.search(r"(?m)^#### " + re.escape(cid) + r" .*$", t)
    if m is None:
        return None
    rest = t[m.end():]
    end = re.search(r"(?m)^(?:#### |## |---$)", rest)
    return rest if end is None else rest[:end.start()]


def doc_para(sec, name):
    """One paragraph of a section (`**Name.**` to the next paragraph), on one line."""
    m = re.search(r"\*\*" + re.escape(name) + r"\.?\*\*(.*?)(?=\n\*\*|\Z)", sec, re.S)
    return " ".join(m.group(1).split()) if m else ""


def ticks(text):
    return re.findall(r"`([^`]+)`", text)


def plant_line(cid, name):
    got = [m for m in fixture(cid).get("mutants", []) if m.get("name") == name]
    return got[0].get("plant", {}).get("line") if len(got) == 1 else None


@functools.lru_cache(maxsize=None)
def doc_problems(cid):
    """The test's constants against the doc's own text: a doc edit the test does not follow reads red (R10)."""
    sec = doc_section(cid)
    if sec is None:
        return [f"{DOC_REL}: no `#### {cid}` section"]
    pred, rows = doc_para(sec, "Predicate"), doc_para(sec, "Rows")
    t, p = ticks(pred), []
    named = re.findall(r"\b" + cid[-2:] + r"[a-z]\b", rows)
    if named != ROWS[cid]:
        p.append(f"{DOC_REL}: the Rows of {cid} name {named}; the test lists {ROWS[cid]}")
    if cid == C11:
        if sorted(g for g in t if "*" in g) != sorted(NAME_GLOBS):
            p.append(f"{DOC_REL}: the globs of (e) are {sorted(g for g in t if '*' in g)}; the test lists {sorted(NAME_GLOBS)}")
        for rx in (CLASS_A, CLASS_B):
            if rx.pattern not in t:
                p.append(f"{DOC_REL}: the doc does not spell the pattern {rx.pattern} the test reads")
        paren = re.search(r"machine roots \([^:)]*:([^)]*)\)", pred)
        roots = sorted(re.findall(r"`([A-Za-z]+)`", paren.group(1))) if paren else []
        if roots != sorted(ROOTS):
            p.append(f"{DOC_REL}: the machine roots of (d) are {roots}; the test lists {sorted(ROOTS)}")
        rng = re.search(r"(\d+)–(\d+) characters", pred)
        if rng is None or (int(rng.group(1)), int(rng.group(2))) != (HEX_MIN, HEX_MAX):
            p.append(f"{DOC_REL}: the commit-like word range of (c) is not {HEX_MIN} to {HEX_MAX}")
        if OWN_DOC not in t or "C-GLUE-<digits>" not in t:
            p.append(f"{DOC_REL}: the doc does not name its own family and file as the two exceptions")
        planted = {plant_line(C11, n) for n in DOC_PLANTS}
        if set(ticks(doc_para(sec, "B_f"))) != planted:
            p.append(f"{DOC_REL}: the planted lines of B_f are not the descriptor's five plant lines")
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


def fixture_problems(cid):
    """Section 5's shape: why, setup, expect and today on every row; no machine path; no other id of this family; the
    doc's own text and the descriptor's rows agree with this file's constants."""
    path = os.path.join(FIXTURES, f"{cid}.{LANE}.json")
    if not os.path.isfile(path):
        return [f"fixtures/known-bad/{cid}.{LANE}.json is missing"]
    d, p = fixture(cid), []
    with open(path, encoding="utf-8") as f:
        raw = f.read()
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
    return p + doc_problems(cid)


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
    if not m.get("control"):  # a control keeps the sample's result by design; every fault must move it
        assert got != {"truth": truth_check(good["truth"]), "execute": execute_check(good["execute"])}, (
            f"{name}: survives 12a (UNKNOWN: the row cannot say no to this fault)")
    today_12()


# ---- tests -------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", row_params(C11))
def test_C_GLUE_11_the_lines_the_build_adds_hold_no_run_data(name):
    """@claim C-GLUE-11 · 11a: against EX0 and TL0 (git show at base 09ee981b, full sha256 checked), ADD(EX) and
    ADD(TL) each hold a line and no ADD line holds a claim id outside C-GLUE-<digits>, a run id, a commit-like word, a
    path of this machine or a listed test, claims, map, handoff, spec or design file name; the agnostic check exits 0
    from the plugin root. 11b: the same without the path class for the two SKILL.md files. A hit prints file, line,
    class and length, never its text. today: RED (EX, TL and both SKILL.md files equal their base texts: every ADD set
    is empty)."""
    fp = fixture_problems(C11)
    problems = fp + row11_problems(name)
    assert not problems, "\n".join(problems)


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
    fp = fixture_problems(C12)
    problems = fp + row12_problems(name)
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("name", mutant_params(C12))
def test_C_GLUE_12_each_planted_fault_turns_12a_red(name):
    """@claim C-GLUE-12 · can say NO: on the sample SKILL.md files, each of the four names dropped from the args lines
    and the execute line without `red` (the doc's mutants), the execute line with red or unit only inside a longer
    word, a plural name, the names only outside the block, the line outside its sections, an old name dropped and a
    perturbed expected name or word each gives exactly its expected result and turns 12a red. Ends with 12a on the
    real files. today: RED (the last half needs the build)."""
    check_mutant_12(name)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: test_loop_glue_static.py <folder to write the four samples into>")
    write_samples(sys.argv[1])
