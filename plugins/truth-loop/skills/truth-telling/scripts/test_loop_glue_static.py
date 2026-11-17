r"""Loop glue, lane `static`: claims C-GLUE-11 and C-GLUE-12 of docs/specs/loop-glue-claims.md (sections 1, 5, 6).

C-GLUE-11 (row 11a): the lines the build adds to EX (skills/execute/scripts/execute.workflow.js) and TL
(skills/truth-telling/scripts/truth-loop.workflow.js) hold no run's data. ADD(f) = the new side of every `insert` and
`replace` opcode of difflib.SequenceMatcher(None, f0 lines, f lines, autojunk=False), lines = the text split on "\n"
(autojunk off: a repeated base line such as `}` never lands in ADD by accident). Both ADD sets hold a line, and no ADD
line holds (a) a match of \bC-[A-Z]+-[0-9]+\b outside the C-GLUE-<digits> family; (b) a match of \bwf_[0-9a-f]{6,};
(c) a whole word (a maximal \w+ run) of 7 to 64 characters from [0-9a-f] with a digit and a letter; (d) a quote
(' " or a backtick) directly followed by / and a letter, or by ~/ (read wide: a closing quote counts too; the one
quote left out sits alone in a regex literal such as /'/g, where the slash before it follows an operator, a bracket,
a space or the line start, as in TL0's own shell-quote helper); (e) the base name of a file that `git ls-files` lists
under the plugin and that one of the doc's ten globs matches, the doc's own name excepted. And the agnostic check, run
from the plugin root as the plugin gate runs it with the user's deny list, exits 0 with no hit. A missing deny list
exits 2 and reads red, never a skip; a failure shows the file and line of a hit, never an entry or a line's text.

C-GLUE-12 (rows 12a, 12b, 12c): in skills/truth-telling/SKILL.md, the first fenced block of the one `## Step 1` section
that holds truth-loop.workflow.js names, on its lines from the first one holding `args:` to the block's end, the four
new args and the nine words of today's args line, each as a whole word (no word character on either side, so
kill_sha never passes on kill_shas). In skills/execute/SKILL.md, one line of the `## Step 1` section, or of the first
fenced block of `## Step 2` from its first `args:` line to the block's end, holds later, red and unit in any case
(substrings, as the doc's "holds ... (any case)" reads; `units` holds `unit`), and those args lines still name the
twelve args as whole words. The section and fence readers are test_handoff_anchor.py's own (imported, never copied).

Oracles (R17): EX0, TL0 and both SKILL.md files at base 09ee981b by `git show`, each checked against its full sha256
as the claims header pins it before any use; the doc's classes, globs and word lists (the constants below); the args
the test chose. Nothing expected comes from the build's own text. EX, TL and both SKILL.md files are the files beside
these tests; EXECUTE_WORKFLOW, TRUTH_CHILD_WORKFLOW (the house variable, read through test_truth_child_changes.py),
TRUTH_TELLING_SKILL_MD and EXECUTE_SKILL_MD point a run at scratch copies (the mutation sweep). TRUTH_AGNOSTIC_DENY
points the agnostic check at another deny list (the house variable of test_agnostic_check.py).

Can say NO (R6, R18): fixtures/known-bad/C-GLUE-11.static.json and C-GLUE-12.static.json hold the doc's rows (ROWS
below is the rows-listed guard, R10) and its mutants (DOC_MUTANTS is the same guard for them). Each mutant plants one
fault in a sample written here from the doc's text as patches over the base texts (house pattern SAMPLE_PATCHES;
test-only, never shipped, never the build): the sample meets the row, the fault turns it red for exactly its named
reason (whole values: the full result must equal the mutant's expect), a planted workflow still parses under node, and
then the row runs on the real files. Null-target: EX0 or TL0 itself; null-oracle: the base taken from the build's own
text, a perturbed pinned digest, one perturbed expected name. Controls (an own-family id, the doc's own name, a short
hex word, a regex literal, a relative path; the later/red/unit line in capitals) must stay green, so the checks never
read wider than the doc. write_samples(folder) writes
the four samples out; run this file on them with the four variables above and every test reads green.

Red today by design: EX, TL and both SKILL.md files equal their base texts, so ADD(EX) and ADD(TL) hold no line (11a)
and neither SKILL.md names the change (12a, 12c). Each test pairs a half that holds today (the base, the sample, the
planted faults) with a half that needs the build (the row on the real files, last), so every test reads red today.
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
AGNOSTIC = os.path.join(PLUGIN, "skills", "pipeline", "scripts", "agnostic_check.py")
DENY = os.environ.get("TRUTH_AGNOSTIC_DENY") or os.path.expanduser("~/.config/truth-loop/agnostic-deny.txt")

ROWS = {C11: ["11a"], C12: ["12a", "12b", "12c"]}  # the doc's rows (rows-listed guard, R10)
DOC_MUTANTS = {  # the doc's B_f and mutants plus 0.4's null-target and null-oracle (the same guard)
    C11: ["plant-claim-id", "plant-run-id", "plant-commit-word", "plant-quoted-path", "plant-test-file-name",
          "null-target-ex", "null-target-tl", "null-oracle-base-is-build"],
    C12: ["no-units_regression_files", "no-review_resume", "no-kill_sha", "no-kill_note", "execute-line-without-red",
          "null-oracle-expected-name"],
}

# ---- the doc's oracle: C-GLUE-11's five classes and ten globs, C-GLUE-12's word lists ---------------------------------
CLASS_A = re.compile(r"\bC-[A-Z]+-[0-9]+\b")
OWN_FAMILY = re.compile(r"C-GLUE-[0-9]+")
CLASS_B = re.compile(r"\bwf_[0-9a-f]{6,}")
WORD = re.compile(r"\w+")
HEX_WORD = re.compile(r"[0-9a-f]{7,64}")
QUOTE_THEN_PATH = re.compile(r"""['"`](?=/[^\W\d_]|~/)""")
REGEX_OPENERS = set("(,=:[!&|?{};+-*%<>~^")
CLASSES = {"a": "a claim id outside C-GLUE-<digits>", "b": "a run id", "c": "a commit-like word",
           "d": "a quoted absolute or home path", "e": "a test, claims, map, handoff, spec or design file name"}
NAME_GLOBS = ("test_*.py", "*.test.js", "*.test.ts", "*.spec.js", "*.spec.ts", "*-claims.md", "*-claims-map.json",
              "*-handoff.json", "*-spec.md", "*-design.md")
OWN_DOC = "loop-glue-claims.md"
TRUTH_NEW = ["units_regression_files", "review_resume", "kill_sha", "kill_note"]
TRUTH_OLD = ["target", "repo", "base", "context_paths", "claims_path", "test_hint", "constraints", "slug", "scripts_dir"]
EXEC_WORDS = ["later", "red", "unit"]
EXEC_NAMES = ["repo", "handoff", "check_script", "units", "key", "spec", "test_ids", "legacy_handoff", "model",
              "reviewModel", "trailer", "build_commands"]
STEP1 = re.compile(r"## Step 1(?![0-9])")
STEP2 = re.compile(r"## Step 2(?![0-9])")
TL_BLOCK = "truth-loop.workflow.js"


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
def listed_names():
    """(e)'s names: the base names of the files `git ls-files` lists under the plugin folder that a glob matches."""
    p = subprocess.run([need("git"), "-C", PLUGIN, "ls-files", "-z"], capture_output=True, stdin=subprocess.DEVNULL,
                       timeout=NODE_TIMEOUT)
    assert p.returncode == 0, f"git ls-files: exit {p.returncode}: {p.stderr[-300:]!r}"
    base = {os.path.basename(f) for f in p.stdout.decode("utf-8").split("\0") if f}
    names = sorted(n for n in base if n != OWN_DOC and any(fnmatch.fnmatchcase(n, g) for g in NAME_GLOBS))
    assert names, "git ls-files names no test, claims, map, handoff, spec or design file: (e) would check nothing (T2)"
    return tuple(names)


# ---- C-GLUE-11 ---------------------------------------------------------------------------------------------------------
def added(base, text):
    """ADD: [(1-based line number in `text`, line)] on the new side of every insert or replace opcode."""
    a, b = base.split("\n"), text.split("\n")
    out = []
    for tag, _i1, _i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag in ("insert", "replace"):
            out += [(j + 1, b[j]) for j in range(j1, j2)]
    return out


def line_hits(line, names):
    """Every (class, text) the doc's five classes find in one line."""
    hits = [("a", m.group(0)) for m in CLASS_A.finditer(line) if not OWN_FAMILY.fullmatch(m.group(0))]
    hits += [("b", m.group(0)) for m in CLASS_B.finditer(line)]
    hits += [("c", w) for w in WORD.findall(line)
             if HEX_WORD.fullmatch(w) and re.search(r"[0-9]", w) and re.search(r"[a-f]", w)]
    for m in QUOTE_THEN_PATH.finditer(line):
        i = m.start()
        if i >= 1 and line[i - 1] == "/" and (i == 1 or line[i - 2] in REGEX_OPENERS or line[i - 2].isspace()):
            continue  # a quote alone in a regex literal (/'/g), never the start of a quoted text
        hits.append(("d", line[i:i + 24]))
    hits += [("e", n) for n in names if n in line]
    return hits


def glue11(texts, bases, names):
    """{empty: the files whose ADD holds no line, hits: [[file, line no, class, text]]} for texts against bases."""
    res = {"empty": [], "hits": []}
    for k in ("ex", "tl"):
        add = added(bases[k], texts[k])
        if not add:
            res["empty"].append(k)
        for n, line in add:
            res["hits"] += [[k, n, c, h] for c, h in line_hits(line, names)]
    return res


def glue11_problems(res):
    p = [f"ADD({k.upper()}) holds no line: the build added nothing to it, and an empty ADD proves nothing (T2)"
         for k in res["empty"]]
    p += [f"{k.upper()} line {n}: class ({c}) {CLASSES[c]}: {h!r}" for k, n, c, h in res["hits"]]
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
    setup, exp = rows[name]["setup"], rows[name]["expect"]
    texts = {k: (live(k) if setup.get(k) == "build" else base_text(RELS[k])) for k in ("ex", "tl")}
    bases = {k: base_text(RELS[k]) for k in ("ex", "tl")}
    res = glue11(texts, bases, listed_names())
    want = {"empty": exp["empty"], "hits": exp["hits"]}
    p = [] if res == want else (glue11_problems(res) or [f"got {short(res)}, want {short(want)}"])
    code, rep = live_agnostic()
    if exp["agnostic_exit"] == 0:
        p += agnostic_problems(code, rep)
    elif code != exp["agnostic_exit"]:
        p.append(f"agnostic check: exit {code}, want {exp['agnostic_exit']}")
    return [f"{name}: {x}" for x in p]


# ---- C-GLUE-12 ---------------------------------------------------------------------------------------------------------
def whole(word, text):
    return re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text) is not None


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


def execute_check(text, words=EXEC_WORDS, names=EXEC_NAMES):
    """(b): {scope, line: one line holds every word (any case), missing_names: args the args lines no longer name}."""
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
    return {"scope": None, "line": any(all(w.lower() in x.lower() for w in words) for x in s1 + lines),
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
    row = rows[name]
    setup, exp = row["setup"], row["expect"]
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
    if row.get("pair"):
        p += row12_problems(row["pair"], texts)
    return p


# ---- fixtures (section 5) and the rows-listed guard (R10) -------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def fixture(cid):
    """The claim's descriptor; a missing file reads as no rows and no mutants, so every listed one reads red."""
    path = os.path.join(FIXTURES, f"{cid}.{LANE}.json")
    if not os.path.isfile(path):
        return {"claim": cid, "rows": {}, "mutants": []}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def fixture_problems(cid):
    """Section 5's shape: why, setup, expect and today on every row; no machine path; no other id of this family."""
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
    for m in d.get("mutants", []):
        missing = [k for k in ("name", "why", "expect", "today") if k not in m]
        if missing:
            p.append(f"mutant {m.get('name')} lacks {missing}")
    return p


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


def parse_ok(text, tmp_path, what):
    ok, err = parses(text, tempfile.mkdtemp(prefix="parse-", dir=str(tmp_path)))
    assert ok, f"{what} does not parse (a syntax error never counts as the kill): {err}"


# ---- the mutant runners ------------------------------------------------------------------------------------------------
def check_mutant_11(name, tmp_path):
    """One fault on the sample: the sample meets 11a, the fault turns it red for exactly its named reason, a planted
    workflow still parses; then 11a on the real files (red today by design: the build is not there)."""
    fp = fixture_problems(C11)
    assert not fp, "\n".join(fp)
    m = mutant(C11, name)
    exp, names = m["expect"], listed_names()
    bases = {k: base_text(RELS[k]) for k in ("ex", "tl")}
    good = {k: sample(k) for k in ("ex", "tl")}
    for k in good:
        parse_ok(good[k], tmp_path, f"the {k.upper()} sample")
    clean = glue11_problems(glue11(good, bases, names))
    assert not clean, f"the sample misses 11a (a row no build could meet?): {clean}"
    if "plant" in m:
        pl = m["plant"]
        bad = dict(good, **{pl["file"]: plant_after(good[pl["file"]], pl["after"], pl["line"])})
        parse_ok(bad[pl["file"]], tmp_path, name)
        res = glue11(bad, bases, names)
        got = {"empty": res["empty"], "classes": sorted({h[2] for h in res["hits"]})}
        assert got == exp, f"{name}: got {got}, want {exp}: {glue11_problems(res)}"
        lines = bad[pl["file"]].split("\n")
        stray = [h for h in res["hits"] if h[0] != pl["file"] or lines[h[1] - 1] != pl["line"]]
        assert not stray, f"{name}: hits beyond the planted line: {stray}"
    elif "swap" in m:
        bad = dict(good, **{k: bases[k] for k in m["swap"]})
        res = glue11(bad, bases, names)
        got = {"empty": res["empty"], "classes": sorted({h[2] for h in res["hits"]})}
        assert got == exp, f"{name}: got {got}, want {exp}"
        assert glue11_problems(res), f"{name}: the null target survives 11a"
    elif m.get("oracle", {}).get("base") == "build":
        res = glue11(good, good, names)
        got = {"empty": res["empty"], "classes": sorted({h[2] for h in res["hits"]})}
        assert got == exp, f"{name}: got {got}, want {exp}"
    elif "digest" in m.get("oracle", {}):
        rel = RELS[m["oracle"]["digest"]]
        pinned = BASE_SHA256[rel]
        wrong = pinned[:-1] + ("0" if pinned[-1] != "0" else "1")
        with pytest.raises(AssertionError) as e:
            base_text(rel, wrong)
        assert exp["refused"] in str(e.value), f"{name}: the base read refused for another reason: {e.value}"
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
        raise AssertionError(f"{name}: no plant, swap, oracle or deny in the descriptor")
    today = row11_problems("11a")
    assert not today, "red today by design (the build is not there):\n" + "\n".join(today)


def check_mutant_12(name):
    """One fault on the sample SKILL.md files: the sample meets 12a, the fault gives exactly its expect (whole values,
    both files); then 12a on the real files (red today by design)."""
    fp = fixture_problems(C12)
    assert not fp, "\n".join(fp)
    m = mutant(C12, name)
    good = {k: sample(k) for k in ("truth", "execute")}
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
           "execute": execute_check(bad["execute"], words=oracle.get("execute_words", EXEC_WORDS))}
    assert got == m["expect"], f"{name}: got {got}, want {m['expect']}"
    if not m.get("control"):  # a control keeps the sample's result by design; every fault must move it
        assert got != {"truth": truth_check(good["truth"]), "execute": execute_check(good["execute"])}, (
            f"{name}: survives 12a (UNKNOWN: the row cannot say no to this fault)")
    today = row12_problems("12a")
    assert not today, "red today by design (the build is not there):\n" + "\n".join(today)


# ---- tests -------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", row_params(C11))
def test_C_GLUE_11_the_lines_the_build_adds_hold_no_run_data(name):
    """@claim C-GLUE-11 · row 11a: against EX0 and TL0 (git show at base 09ee981b, full sha256 checked), ADD(EX) and
    ADD(TL) each hold a line and no ADD line holds a claim id outside C-GLUE-<digits>, a run id, a commit-like word, a
    quoted absolute or home path or a listed test, claims, map, handoff, spec or design file name; the agnostic check
    exits 0 from the plugin root. today: RED (EX and TL equal their base texts: both ADD sets are empty)."""
    fp = fixture_problems(C11)
    problems = fp + row11_problems(name)
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("name", mutant_params(C11))
def test_C_GLUE_11_each_planted_fault_turns_11a_red(name, tmp_path):
    """@claim C-GLUE-11 · can say NO: on the sample, each planted line (one per class, the doc's five lines first)
    turns 11a red for its own class only; EX0 or TL0 itself (null target), the base taken from the build's own text
    and a perturbed pinned digest (null oracle) read red; a probe deny list hits EX and TL; the controls stay green.
    Ends with 11a on the real files. today: RED (the last half needs the build)."""
    check_mutant_11(name, tmp_path)


@pytest.mark.parametrize("name", row_params(C12))
def test_C_GLUE_12_both_skill_files_name_the_change_where_their_args_sit(name):
    """@claim C-GLUE-12 · 12a: the truth-telling Step 1 Workflow block names the four new args beside today's nine,
    and the execute SKILL.md has a later/red/unit line in Step 1 or the Step 2 args lines, which still name the
    twelve args. 12b: today's files (git show, digests checked) miss exactly the four names and the line, and keep
    every old name (paired with 12a). 12c: the built truth-telling SKILL.md passes, and its copy with kill_note
    renamed kill_notes misses exactly kill_note. today: RED (12a and 12c need the build; 12b's pair is 12a)."""
    fp = fixture_problems(C12)
    problems = fp + row12_problems(name)
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("name", mutant_params(C12))
def test_C_GLUE_12_each_planted_fault_turns_12a_red(name):
    """@claim C-GLUE-12 · can say NO: on the sample SKILL.md files, each of the four names dropped from the args lines
    and the execute line without `red` (the doc's mutants), plus a plural name, the names only outside the block, the
    line outside its sections, an old name dropped and a perturbed expected name, each gives exactly its expected
    result and turns 12a red. Ends with 12a on the real files. today: RED (the last half needs the build)."""
    check_mutant_12(name)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: test_loop_glue_static.py <folder to write the four samples into>")
    write_samples(sys.argv[1])
