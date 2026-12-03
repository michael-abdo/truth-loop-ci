"""Loop glue slice B, static lane: tests for C-GLB-14 of docs/specs/loop-glue-b-claims.md (section 0.1's words, 0.4's
evidence floor, the claim's Predicate, Rows, B_f, B_o and Mutants, and section 5's descriptor).

The claim (E3: file bytes, read here): (a) in the truth-telling SKILL.md, the one section from `## Step 1` to the next
`## ` heading has a first fenced block holding truth-loop.workflow.js whose lines from the first `args:` line to the
block's end hold judge_round, judge_cap, judge_base_sha and judge_runs_dir as whole words; (b) in the execute SKILL.md,
the one `## Step 2` section's first fenced block holds blind_lens on its lines from the first `args:` line on (b1), and
a table row (a line starting `|`) holds blind_lens beside a word starting `lens`, in any case (b2); (c) the one section
whose heading starts `## Blocked` has one line that holds blocked, blocking, test author or test-author, relock or
re-lock, and orchestrator, as whole words in any case. A whole word follows section 0.1 to the letter: no ASCII
letter, digit or `_` right before it or right after it (so the boundary reads ASCII only).

Readers: sections and fenced blocks come from test_handoff_anchor.py (imported, never copied); the one-section,
args-line and whole-word helpers, C-GLUE-12's two checks and the live-file reader come from test_loop_glue_static.py
beside this file; C-HAN-10's parts and descriptor come from test_handoff_anchor.py.

Oracles (R17): the doc's words and results, written here by hand (NAMES, BLIND, ROUTE, CLEAN, SK0_EXPECT, ROW14,
MUTANT_ORACLE); SK0 = both SKILL.md files by `git show` at the base, the claims header's full sha256 checked on what git
prints before the text gets used. Never the build's text. The descriptor fixtures/known-bad/C-GLB-14.static.json
mirrors the rows and the doc's mutants and holds each mutant's plant; a descriptor or a doc that leaves this file reads
red (R10). The samples (patches over SK0, written from the doc) serve the mutation sweep only.

Rows: 14a the live files hold (a), (b) and (c). 14b SK0 says NO for exactly the four names, blind_lens twice and the
line, and keeps every word C-GLUE-12 and C-HAN-10 read (it holds today, so it pairs with 14a). 14c the built
truth-telling file with judge_runs_dir renamed judge_runs_dirs (every occurrence) misses exactly judge_runs_dir.

Mutation sweep (R18): write_samples(<folder>) writes both samples; TRUTH_TELLING_SKILL_MD and EXECUTE_SKILL_MD pointed
at them turn every test of this file green, and one planted fault in such a copy turns the rows red.

Red today by design: both live SKILL.md files equal SK0 (the build is not there), so 14a reads red, and every test ends
with 14a on the real files (a half that holds today paired with a half that needs the build).

The guards of the guards (review, R18): today_14 itself (pointed at SK0 copies, at the samples and at the samples with one
word cut from each part, through slice A's PATHS), the B_f harness (a text broken on purpose, a cut that changes no line
or two) and the pairing of every test with today_14 (this file's own syntax tree) have tests of their own, so a fault
planted in them reads red as well, on the samples, where every other half reads green.
"""
import ast
import copy
import functools
import json
import os
import re
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
EXEC_SCRIPTS = os.path.normpath(os.path.join(HERE, "..", "..", "execute", "scripts"))
for _d in (HERE, EXEC_SCRIPTS):
    if _d not in sys.path:
        sys.path.insert(0, _d)

import test_handoff_anchor  # noqa: E402  the readers' home (the reader test checks that every reader comes from it)
import test_loop_glue_static  # noqa: E402
from loop_glue_pins import resolve as resolve_base  # noqa: E402  the base by commit id, else by plugin tree hash
from test_truth_child_changes import FIXTURES, NODE_TIMEOUT, PLUGIN, apply_edits, need, short  # noqa: E402
from test_write_handoff_fixtures import sha_bytes  # noqa: E402  explicit names only
from test_handoff_anchor import ROWS as HAN_ROWS  # noqa: E402  explicit names only
from test_handoff_anchor import fenced_blocks, part_problems, sections  # noqa: E402  explicit names only
from test_handoff_anchor import load as han_load  # noqa: E402  explicit names only
from test_loop_glue_static import (  # noqa: E402  explicit names only
    CLEAN_EXECUTE, CLEAN_TRUTH, STEP1, STEP2, TL_BLOCK, doc_para, doc_span, execute_check, from_args, live,
    one_section, refused, ticks, truth_check, whole)

C14 = "C-GLB-14"
LANE = "static"
DOC_REL = "docs/specs/loop-glue-b-claims.md"
DOC = os.path.join(PLUGIN, DOC_REL)
FIXTURE = os.path.join(FIXTURES, f"{C14}.{LANE}.json")
BASE = "f9a7988a52cb1e225893e8a00451b9519a1bc4bf"  # the claims header: Today = base f9a7988a of truth-loop/v2
TS_REL = "skills/truth-telling/SKILL.md"
ES_REL = "skills/execute/SKILL.md"
SK0_SHA256 = {  # the claims header's full digests of today's two SKILL.md files (SK0)
    TS_REL: "afc2a1f58130bfd96b5d42e3fe7f58efd91173b32531fabb296ce41bbe8f9220",
    ES_REL: "9845b0d6ed0e5f02c1180391afb923a73ff52b76e265e736c25f3c7ed4771980",
}
RELS = {"truth": TS_REL, "execute": ES_REL}

# ---- the doc's oracle: the words of (a), (b) and (c), the results, the rows ----------------------------------------------
NAMES = ["judge_round", "judge_cap", "judge_base_sha", "judge_runs_dir"]  # (a): N, the four new TL args
BLIND = "blind_lens"  # (b1), (b2)
LENS = "lens"  # (b2): a word starting lens, in any case
ROUTE = [["blocked"], ["blocking"], ["test author", "test-author"], ["relock", "re-lock"], ["orchestrator"]]  # (c)
BLOCKED = re.compile(r"## Blocked")  # (c): the one section whose heading starts so (rx.match reads the start)
ROWS = {C14: ["14a", "14b", "14c"]}  # the doc's rows (rows-listed guard, R10)
CLEAN = {"truth": {"scope": None, "missing": []}, "execute": {"scope": None, "block": True, "row": True},
         "blocked": {"scope": None, "line": True}}
SK0_EXPECT = {"truth": {"scope": None, "missing": list(NAMES)},  # 14b: the four names, blind_lens twice, the line
              "execute": {"scope": None, "block": False, "row": False}, "blocked": {"scope": None, "line": False}}
ROW14 = {  # the doc's rows 14a, 14b, 14c: setup and expectation, hard-coded (the descriptor only mirrors them)
    "14a": {"setup": {"truth": "build", "execute": "build"}, "expect": CLEAN},
    "14b": {"setup": {"truth": "base", "execute": "base"}, "pair": "14a", "expect": SK0_EXPECT,
            "kept": {"glue12": {"truth": CLEAN_TRUTH, "execute": CLEAN_EXECUTE}, "han10": []}},
    "14c": {"setup": {"truth": "build", "rename": ["judge_runs_dir", "judge_runs_dirs"]},
            "expect": {"truth_before": {"scope": None, "missing": []},
                       "truth": {"scope": None, "missing": ["judge_runs_dir"]}}},
}
# the backticked words of the claim's paragraphs, as the doc spells them today (a doc edit this file does not follow
# reads red), and section 0.1's whole-word rule, which word() reads to the letter
PRED_TICKS = ["skills/truth-telling/SKILL.md", "## Step 1", "## ", "truth-loop.workflow.js", "args:", "judge_round",
              "judge_cap", "judge_base_sha", "judge_runs_dir", "skills/execute/SKILL.md", "## Step 2", "args:",
              "blind_lens", "|", "blind_lens", "lens", "## Blocked", "blocked", "blocking", "test author", "test-author",
              "relock", "re-lock", "orchestrator"]
ROWS_TICKS = ["blind_lens", "judge_runs_dir", "judge_runs_dirs", "judge_runs_dir"]
MUTANT_TICKS = ["blind_lens", "relock", "orchestrator", "## Step 3", "judge_caps", "re-lock", "test-author", "lenses"]
# what the Predicate says that the checks rest on and no backticked word shows: (c) sits in the execute file, and a digit
# after a step number makes another step (the readers below read both so)
PRED_PHRASES = ["(c) In the same file, in the one section whose heading starts", "no digit may follow the step number"]
WHOLE_RULE = "an occurrence of w with no ASCII letter, digit or `_` right before it or right after it"


def moved(**parts):
    """CLEAN with the named parts replaced (a fresh copy, so no expectation shares a list with another)."""
    out = copy.deepcopy(CLEAN)
    out.update(copy.deepcopy(parts))
    return out


# ---- the doc's mutants: names, controls, and the result each gives on the sample (the descriptor mirrors these) ---------
DOC_MUTANTS = [f"no-{n}" for n in NAMES] + [
    "no-blind_lens-in-the-block", "no-blind_lens-in-the-table",
    "route-line-without-relock", "route-line-without-orchestrator", "route-line-moved-to-step-3",
    "plural-judge_caps", "null-oracle-expected-name",
    "control-route-line-in-capitals", "control-re-lock-and-test-author-spellings", "control-lenses-in-the-row",
    "null-target-sk0"]
CONTROLS = {"control-route-line-in-capitals", "control-re-lock-and-test-author-spellings", "control-lenses-in-the-row"}
# the descriptor's own faults beyond the doc's: one for each way the Violation paragraph names (a name only in prose or in
# another block, a second section of a name, the route line split, blind_lens in a later block or in a longer word) and
# the nulls of section 0.4. Listed here by name, so a descriptor that drops one reads red (R10); each expectation sits in
# the descriptor, and the mutation sweep (R18) kills a fault of the check through them.
DESCRIPTOR_MUTANTS = [
    "names-only-in-the-table", "names-in-a-second-block", "names-above-the-args-line", "a-second-step-1-section",
    "blind_lens-in-a-later-block", "blind_lens-above-the-args-line", "blind_lens-only-inside-a-longer-word",
    "blind_lens-row-without-a-lens-word", "blind_lens-only-in-a-bullet", "a-second-step-2-section",
    "route-line-split-over-two-lines", "route-word-only-inside-a-longer-word", "a-second-blocked-section",
    "null-target-truth", "null-target-execute", "null-oracle-blind", "null-oracle-route-word",
    "null-oracle-digest-truth", "null-oracle-digest-execute"]
MUTANT_ORACLE = {
    **{f"no-{n}": moved(truth={"scope": None, "missing": [n]}) for n in NAMES},
    "no-blind_lens-in-the-block": moved(execute={"scope": None, "block": False, "row": True}),
    "no-blind_lens-in-the-table": moved(execute={"scope": None, "block": True, "row": False}),
    "route-line-without-relock": moved(blocked={"scope": None, "line": False}),
    "route-line-without-orchestrator": moved(blocked={"scope": None, "line": False}),
    "route-line-moved-to-step-3": moved(blocked={"scope": None, "line": False}),
    "plural-judge_caps": moved(truth={"scope": None, "missing": ["judge_cap"]}),
    "null-oracle-expected-name": moved(truth={"scope": None, "missing": ["judge_rounds"]}),
    **{c: moved() for c in sorted(CONTROLS)},
    "null-target-sk0": copy.deepcopy(SK0_EXPECT),
}
MUTANT_KEYS = {"name", "why", "edits", "swap", "oracle", "control", "expect", "today"}


# ---- reading: SK0 by git show at the pinned digests ----------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def sk0(rel, digest=None):
    """Today's text of `rel` (plugin-relative) at the base commit, by `git show`; the full sha256 of what git prints
    must equal the claims header's pin (or `digest`, the null oracle's perturbed pin) before the text gets used."""
    want = digest or SK0_SHA256[rel]
    p = subprocess.run([need("git"), "-C", PLUGIN, "show", f"{resolve_base(BASE)}:./{rel}"], capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=NODE_TIMEOUT)
    assert p.returncode == 0, f"git show {BASE[:12]}:{rel}: exit {p.returncode}: {p.stderr[-300:]!r}"
    got = sha_bytes(p.stdout)
    assert got == want, f"git show {BASE[:12]}:{rel}: sha256 {got[:16]} is not the pinned {want[:16]}"
    return p.stdout.decode("utf-8")


# ---- the checks of (a), (b) and (c) --------------------------------------------------------------------------------------
def word(w, text, any_case=False):
    """Section 0.1: `w` as a whole word, no ASCII letter, digit or `_` right before it or right after it."""
    return whole(w, text, flags=re.ASCII | (re.IGNORECASE if any_case else 0))


def starts_word(prefix, text):
    """(b2): a word starting `prefix`, in any case: no ASCII letter, digit or `_` right before it."""
    return whole(re.escape(prefix) + r"\w*", text, rx=True, flags=re.ASCII | re.IGNORECASE)


def check_a(text, names=NAMES):
    """(a) on the truth-telling text: {scope: None or why the args lines cannot be found, missing: names not there}.
    The `## Step 1` and `## Step 2` headings read as C-GLUE-12 reads the same words (STEP1, STEP2: the heading with no
    digit right after it, so a `## Step 10` would be another step); `## Blocked` reads as a plain start."""
    sec, n = one_section(text, STEP1)
    if sec is None:
        return {"scope": f"{n} sections start `## Step 1`; want one", "missing": None}
    blocks = [b for b in fenced_blocks(sec) if any(TL_BLOCK in x for x in b)]
    lines = from_args(blocks[0]) if blocks else None
    if lines is None:
        why = "the first such block holds no args: line" if blocks else f"no fenced block of ## Step 1 holds {TL_BLOCK}"
        return {"scope": why, "missing": None}
    body = "\n".join(lines)
    return {"scope": None, "missing": [w for w in names if not word(w, body)]}


def check_b(text, blind=BLIND):
    """(b) on the execute text: {scope, block: (b1) the first fenced block's args lines hold blind_lens, row: (b2)}."""
    sec, n = one_section(text, STEP2)
    if sec is None:
        return {"scope": f"{n} sections start `## Step 2`; want one", "block": None, "row": None}
    row = any(x.startswith("|") and word(blind, x) and starts_word(LENS, x) for x in sec)
    blocks = fenced_blocks(sec)
    lines = from_args(blocks[0]) if blocks else None
    if lines is None:
        why = "the first fenced block of ## Step 2 holds no args: line" if blocks else "## Step 2 holds no fenced block"
        return {"scope": why, "block": None, "row": row}
    return {"scope": None, "block": word(blind, "\n".join(lines)), "row": row}


def route_hit(line, route=ROUTE):
    """(c): one line holds every word of the route (each from its spellings), whole, in any case."""
    return all(any(word(w, line, any_case=True) for w in alts) for alts in route)


def check_c(text, route=ROUTE):
    """(c) on the execute text: {scope, line: a line of the one ## Blocked section holds the whole route}."""
    sec, n = one_section(text, BLOCKED)
    if sec is None:
        return {"scope": f"{n} sections start `## Blocked`; want one", "line": None}
    return {"scope": None, "line": any(route_hit(x, route) for x in sec)}


def check14(texts, names=NAMES, blind=BLIND, route=ROUTE):
    """The three parts on {truth: the truth-telling text, execute: the execute text}."""
    return {"truth": check_a(texts["truth"], names), "execute": check_b(texts["execute"], blind),
            "blocked": check_c(texts["execute"], route)}


@functools.lru_cache(maxsize=None)
def han10_specs():
    return {c["name"]: c["expect"] for c in han_load("C-HAN-10")}


def han10_problems(text):
    """C-HAN-10's four parts on an execute SKILL.md text, by its own reader and descriptor."""
    specs = han10_specs()
    return [x for r in HAN_ROWS["C-HAN-10"] for x in part_problems(text, specs[r])]


# ---- the rows ------------------------------------------------------------------------------------------------------------
def row_texts(setup, texts=None):
    got = {}
    for k in ("truth", "execute"):
        if k in setup:
            got[k] = sk0(RELS[k]) if setup[k] == "base" else (texts[k] if texts else live(k))
    return got


def row_check(name, got):
    """Row `name`'s comparisons on the texts it reads (`got`: {file key: text}); the ways it misses its expectation."""
    spec = ROW14[name]
    exp, p = spec["expect"], []
    if "rename" in spec["setup"]:
        old, new = spec["setup"]["rename"]
        before = check_a(got["truth"])  # clean before: the name sits whole in the args lines, so the rename acts (T2)
        if before != exp["truth_before"]:
            p.append(f"the built truth-telling SKILL.md misses (a) before the rename: {before}")
        after = check_a(got["truth"].replace(old, new))
        if after != exp["truth"]:
            p.append(f"the copy with {old} renamed {new}: got {after}, want {exp['truth']}")
        return p
    res = check14(got)
    if res != exp:
        p.append(f"got {res}, want {exp}")
    if "kept" in spec:
        glue = {"truth": truth_check(got["truth"]), "execute": execute_check(got["execute"])}
        if glue != spec["kept"]["glue12"]:
            p.append(f"a word C-GLUE-12 reads is gone: {glue}")
        han = han10_problems(got["execute"])
        if han != spec["kept"]["han10"]:
            p.append(f"a word C-HAN-10 reads is gone: {han}")
    return p


def row14_problems(name, texts=None, d=None):
    """Row `name` of the claim on the live files (or `texts`, e.g. the samples); `d`: a descriptor a harness test hands
    in (default: the file's)."""
    rows = (fixture() if d is None else d).get("rows", {})
    if name not in ROWS[C14]:
        return [f"{C14} row {name}: a descriptor row the doc does not name (rows-listed guard, R10)"]
    if name not in rows:
        return [f"{C14} row {name}: missing from fixtures/known-bad/{C14}.{LANE}.json (rows-listed guard, R10)"]
    p = [f"{name}: {x}" for x in row_check(name, row_texts(ROW14[name]["setup"], texts))]
    if ROW14[name].get("pair"):
        p += row14_problems(ROW14[name]["pair"], texts, d)
    return p


def today_14(problems=None):
    """The last half of every test: 14a on the real files, red today by design (the build is not there)."""
    today = row14_problems("14a") if problems is None else problems
    assert not today, "red today by design (the build is not there):\n" + "\n".join(today)


def run_row(name):
    """The row test: the descriptor and the doc pass their guards, then the row reads clean on the files."""
    problems = fixture_problems() + row14_problems(name)
    assert not problems, "\n".join(problems)


# ---- the descriptor (section 5) and the doc's own text (R10) -------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def fixture():
    """The claim's descriptor; a missing file reads as no rows and no mutants, so every listed one reads red."""
    if not os.path.isfile(FIXTURE):
        return {"claim": C14, "rows": {}, "mutants": []}
    with open(FIXTURE, encoding="utf-8") as f:
        return json.load(f)


def raw_fixture():
    with open(FIXTURE, encoding="utf-8") as f:
        return f.read()


def descriptor_problems(d, raw):
    """Section 5's shape of descriptor `d` (read from the text `raw`): why, setup, expect and today on every row and
    why, expect and today on every mutant; no machine path; no other id of this family; rows and the doc's mutants
    mirror this file's constants (a weakened descriptor reads red, it never sets an expectation of the doc's)."""
    p = []
    for k, want in (("claim", C14), ("lane", LANE), ("doc", DOC_REL)):
        if d.get(k) != want:
            p.append(f"descriptor {k} {d.get(k)!r} != {want!r}")
    for leak in {os.path.expanduser("~"), os.path.dirname(os.path.dirname(PLUGIN))}:
        if leak in raw:
            p.append("the descriptor holds an absolute path of this machine (section 5)")
    others = sorted(set(re.findall(r"C-GLB-[0-9A-Za-z]+", raw)) - {C14})
    if others:
        p.append(f"the descriptor names another id of this family: {others} (section 5)")
    for r, row in d.get("rows", {}).items():
        missing = [k for k in ("why", "setup", "expect", "today") if k not in row]
        if missing:
            p.append(f"row {r} lacks {missing}")
        for k in (("setup", "expect", "pair", "kept") if r in ROW14 else ()):
            if row.get(k) != ROW14[r].get(k):
                p.append(f"row {r}: the descriptor's {k} {short(row.get(k))} is not the test's {short(ROW14[r].get(k))}")
    names = [m.get("name") for m in d.get("mutants", [])]
    twice = sorted({str(n) for n in names if names.count(n) > 1})
    if twice:
        p.append(f"mutants named twice: {twice}")
    for m in d.get("mutants", []):
        n = m.get("name")
        missing = [k for k in ("name", "why", "expect", "today") if k not in m]
        if missing:
            p.append(f"mutant {n} lacks {missing}")
        if sorted(set(m) - MUTANT_KEYS):
            p.append(f"mutant {n}: keys {sorted(set(m) - MUTANT_KEYS)} that no runner reads")
        if n in MUTANT_ORACLE and m.get("expect") != MUTANT_ORACLE[n]:
            p.append(f"mutant {n}: the descriptor's expect {short(m.get('expect'))} is not the doc's "
                     f"{short(MUTANT_ORACLE[n])}")
        if (m.get("control") is True) != (n in CONTROLS):
            p.append(f"mutant {n}: control {m.get('control')!r}; the doc's controls are {sorted(CONTROLS)}")
    return p


@functools.lru_cache(maxsize=None)
def doc_text():
    with open(DOC, "rb") as f:
        return f.read().decode("utf-8")


def doc_problems(text=None):
    """This file's constants against the doc's own text (or `text`, an edited copy a harness test hands in): a doc edit
    this file does not follow reads red (R10)."""
    text = doc_text() if text is None else text
    span = doc_span(C14, text)
    if span is None:
        return [f"{DOC_REL}: no `#### {C14}` section"]
    sec, p = text[span[0]:span[1]], []
    named = re.findall(r"\b14[a-z]\b", doc_para(sec, "Rows"))
    if named != ROWS[C14]:
        p.append(f"{DOC_REL}: the Rows of {C14} name {named}; the test lists {ROWS[C14]}")
    for para, want in (("Predicate", PRED_TICKS), ("Rows", ROWS_TICKS), ("Mutants", MUTANT_TICKS)):
        got = ticks(doc_para(sec, para))
        if got != want:
            p.append(f"{DOC_REL}: the backticked words of the {para} are {got}; the test reads {want}")
    flat_pred = " ".join(doc_para(sec, "Predicate").split())
    for phrase in PRED_PHRASES:
        if phrase not in flat_pred:
            p.append(f"{DOC_REL}: the Predicate of {C14} no longer says {phrase!r}")
    flat = " ".join(text.split())
    for pin in (BASE, *SK0_SHA256.values()):
        if f"`{pin}`" not in flat:
            p.append(f"{DOC_REL}: the header no longer pins {pin[:12]}")
    if WHOLE_RULE not in flat:
        p.append(f"{DOC_REL}: section 0.1's whole-word rule is not {WHOLE_RULE!r}")
    return p


def edited_doc(find, replace):
    """The doc with `find` replaced by `replace`, once, inside the claim's own section (a harness fault)."""
    text = doc_text()
    start, end = doc_span(C14, text)
    sec = text[start:end]
    assert sec.count(find) == 1, f"the doc fault's anchor occurs {sec.count(find)} times in the section; want one"
    return text[:start] + sec.replace(find, replace) + text[end:]


def fixture_problems(d=None, raw=None):
    """The descriptor (the file's, or `d` read from `raw`) against section 5, and the doc against this file."""
    if d is None:
        if not os.path.isfile(FIXTURE):
            return [f"fixtures/known-bad/{C14}.{LANE}.json is missing"]
        d, raw = fixture(), raw_fixture()
    return descriptor_problems(d, raw) + doc_problems()


def row_params(d=None):
    d = fixture() if d is None else d
    return ROWS[C14] + [r for r in d.get("rows", {}) if r not in ROWS[C14]]


def mutant_params(d=None):
    d = fixture() if d is None else d
    listed = DOC_MUTANTS + DESCRIPTOR_MUTANTS
    return listed + [m.get("name") for m in d.get("mutants", []) if m.get("name") not in listed]


def mutant(name, d=None):
    got = [m for m in (fixture() if d is None else d).get("mutants", []) if m.get("name") == name]
    assert len(got) == 1, f"{C14} mutant {name}: {len(got)} entries in fixtures/known-bad/{C14}.{LANE}.json; want one"
    return got[0]


# ---- the samples (test-only; written from the doc as patches over SK0; never the build, never an oracle) ----------------
S_ROUTE = ("- A `blocked` unit whose every blocking item names the test author (a gap only a test author may close) goes "
           "to a test-author round, then a relock of the handoff, then the orchestrator's own run (Step 3); the build "
           "stays as committed and no new status appears.")
S_ROW = ("| Blind lens (`blind_lens: true`) | a fourth lens after the three, on a model the handoff's `authored_by` does "
         "not name for tests: it reads the claims doc and the diff, never a test or fixture file before its findings "
         "sit in a scratch file, probes the build with its own stubs and tags each finding FAIL-OPEN, FAIL-CLOSED or "
         "GAP; a FAIL-OPEN finding blocks like any lens, GAP findings go to the minor notes; absent or `false` keeps "
         "the three lenses and today's labels |")
SAMPLE_TS = [
    ("          units_regression_files?, review_resume?, kill_sha?, kill_note? }\n",
     "          units_regression_files?, review_resume?, kill_sha?, kill_note?,\n"
     "          judge_round?, judge_cap?, judge_base_sha?, judge_runs_dir? }\n"),
    ("| `kill_note` | one line of text, only with `kill_sha` | Follows the sha on that `KILL` line, verbatim. |\n",
     "| `kill_note` | one line of text, only with `kill_sha` | Follows the sha on that `KILL` line, verbatim. |\n"
     "| `judge_round` | integer ≥ 1 | Round mode for the equivalents judge, its rule words chosen by the round: round "
     "1 plants fresh faults; rounds 2 to `judge_cap - 1` re-plant the last round's survivors and plant new faults "
     "only on the lines `git diff <judge_base_sha>..<kill_sha>` adds; round `judge_cap` re-plants every earlier "
     "survivor and plants nothing new. |\n"
     "| `judge_cap` | integer ≥ 2 (default 3), only with `judge_round` | The confirm-only round; a `judge_round` "
     "above it throws. |\n"
     "| `judge_base_sha` | 7 to 40 lower-case hex, only with `judge_round`, required from round 2 | The last judged "
     "head. |\n"
     "| `judge_runs_dir` | an absolute path outside every repo, fresh per round; required with `judge_round` | Where "
     "the judge saves `<lane>/<id>.patch` and `<lane>/<id>.out` per planted fault; a relay counts them with "
     "`judge_runs_check.py`, and each lane that does not check out becomes an open survivor. |\n"),
]
SAMPLE_ES = [
    ("          units: [{ key, spec, test_ids }], legacy_handoff?, model?, reviewModel?, trailer?, build_commands? }\n",
     "          units: [{ key, spec, test_ids }], legacy_handoff?, model?, reviewModel?, trailer?, build_commands?, "
     "blind_lens? }\n"),
    ("| Three adversarial lenses | spec (Opus), rules (Sonnet), tests (Opus); default `passed=false`; a lens that "
     "returns nothing counts as a block |\n",
     "| Three adversarial lenses | spec (Opus), rules (Sonnet), tests (Opus); default `passed=false`; a lens that "
     "returns nothing counts as a block |\n" + S_ROW + "\n"),
    ("A real defect: fix inline if small, relaunch if large.\n",
     "A real defect: fix inline if small, relaunch if large.\n" + S_ROUTE + "\n"),
]
SAMPLE = {"truth": SAMPLE_TS, "execute": SAMPLE_ES}
SAMPLE_FILES = {"truth": "truth-telling-SKILL.md", "execute": "execute-SKILL.md"}


@functools.lru_cache(maxsize=None)
def sample(key):
    return apply_edits(sk0(RELS[key]), SAMPLE[key], f"sample {key}")


def samples():
    return {k: sample(k) for k in ("truth", "execute")}


def write_samples(folder):
    """Write both samples out; TRUTH_TELLING_SKILL_MD and EXECUTE_SKILL_MD pointed at them turn every test of this file
    green (the mutation sweep: a copy with one planted fault turns the rows red)."""
    os.makedirs(folder, exist_ok=True)
    for k, fn in SAMPLE_FILES.items():
        with open(os.path.join(folder, fn), "w", encoding="utf-8", newline="\n") as f:
            f.write(sample(k))


def redirect(monkeypatch, folder, texts):
    """Point the live-file reader (slice A's PATHS, which live() reads on every call) at copies of `texts` ({truth,
    execute}) written under `folder`; the monkeypatch puts the real paths back."""
    os.makedirs(str(folder), exist_ok=True)
    for k, fn in SAMPLE_FILES.items():
        path = os.path.join(str(folder), fn)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(texts[k])
        monkeypatch.setitem(test_loop_glue_static.PATHS, k, path)


def cut_sample(key, find, replace):
    """The samples with one word of one part gone: `find` (one occurrence) in file `key` swapped for `replace`."""
    texts = dict(samples())
    texts[key] = apply_edits(texts[key], [(find, replace)], f"cut of {key}")
    return texts


def reads(**part):
    """What 14a reads when `part` (truth, execute or blocked) differs from the clean result, spelled out by hand."""
    return dict(CLEAN, **part)


# (file, find, replace, what 14a reads): one word of one part gone from the samples; the whole result is the oracle, so a
# weaker expectation (one that the clean result also holds) turns the test red
TODAY_CUTS = [
    ("truth", "judge_round?, judge_cap?, judge_base_sha?, judge_runs_dir? }\n",
     "judge_round?, judge_base_sha?, judge_runs_dir? }\n", reads(truth={"scope": None, "missing": ["judge_cap"]})),
    ("execute", "build_commands?, blind_lens? }\n", "build_commands? }\n",
     reads(execute={"scope": None, "block": False, "row": True})),
    ("execute", "the orchestrator's own run (Step 3)", "the own run (Step 3)",
     reads(blocked={"scope": None, "line": False})),
]


# ---- the mutant runner ---------------------------------------------------------------------------------------------------
def route_lines(text):
    """The lines of the one ## Blocked section that hold the whole route."""
    sec, _ = one_section(text, BLOCKED)
    return [x for x in (sec or []) if route_hit(x)]


def blind_rows(text):
    """The table rows of the one ## Step 2 section that meet (b2)."""
    sec, _ = one_section(text, STEP2)
    return [x for x in (sec or []) if x.startswith("|") and word(BLIND, x) and starts_word(LENS, x)]


def guard_capitals(texts):
    lines = route_lines(texts["execute"])
    return [] if lines and all(x == x.upper() for x in lines) else [
        f"the route lines are not all in capitals ({len(lines)} found): the control would prove nothing"]


def guard_spellings(texts):
    lines = route_lines(texts["execute"])
    ok = lines and all(not word("relock", x, True) and not word("test author", x, True) for x in lines)
    return [] if ok else [f"a route line still holds relock or test author ({len(lines)} found): the control would "
                          "prove nothing"]


def guard_lenses(texts):
    rows = blind_rows(texts["execute"])
    ok = rows and all(not word(LENS, x, True) and word("lenses", x, True) for x in rows)
    return [] if ok else [f"a blind_lens row still holds the word lens ({len(rows)} found): the control would prove "
                          "nothing"]


CONTROL_GUARDS = {"control-route-line-in-capitals": guard_capitals,
                  "control-re-lock-and-test-author-spellings": guard_spellings,
                  "control-lenses-in-the-row": guard_lenses}


def check_mutant(name, m=None, good=None):
    """One fault on the samples: the samples meet 14a; the fault gives exactly its expectation (the doc's, for the
    doc's mutants; the descriptor's for the others), and every fault moves the result while a control keeps it (with
    its guard: the control exercises the rule it names); then 14a on the real files (red today by design). `m` and
    `good`: a harness test hands in a changed entry or changed samples, and the checks below must refuse them."""
    fp = fixture_problems()
    assert not fp, "\n".join(fp)
    m = mutant(name) if m is None else m
    good = samples() if good is None else good
    clean = check14(good)
    assert clean == CLEAN, f"the sample misses 14a (a row no build could meet?): {clean}"
    want = MUTANT_ORACLE.get(name, m.get("expect"))
    oracle = m.get("oracle", {})
    if "digest" in oracle:  # the null oracle on the base: a perturbed pin must stop the read of SK0
        rel = RELS[oracle["digest"]]
        pinned = SK0_SHA256[rel]
        wrong = pinned[:-1] + ("0" if pinned[-1] != "0" else "1")
        with pytest.raises(AssertionError) as e:
            sk0(rel, wrong)
        assert isinstance(want, dict) and want.get("refused") and want["refused"] in str(e.value), (
            f"{name}: the base read refused for another reason: {e.value}")
    else:
        bad = dict(good)
        for k in m.get("swap", []):
            bad[k] = sk0(RELS[k])
        for e in m.get("edits", []):
            bad[e["file"]] = apply_edits(bad[e["file"]], [(e["find"], e["replace"])], name)
        assert bad != good or oracle, f"{name}: the fault changed nothing"
        got = check14(bad, names=oracle.get("names", NAMES), blind=oracle.get("blind", BLIND),
                      route=oracle.get("route", ROUTE))
        assert got == want, f"{name}: got {got}, want {want}"
        if name in CONTROLS:
            assert got == CLEAN, f"{name}: a control moved the result of 14a: {got}"
            guard = CONTROL_GUARDS[name](bad)
            assert not guard, f"{name}: " + "; ".join(guard)
        else:
            assert got != CLEAN, f"{name}: survives 14a (UNKNOWN: the row cannot say no to this fault)"
    today_14()


# ---- B_f: a text the test writes with the three sections and their words ------------------------------------------------
B_F = [("h1", "## Step 1 (B_f)"), ("f", "```"),
       ("tl", 'Workflow({ scriptPath: "<this skill dir>/scripts/truth-loop.workflow.js",'),
       ("a", "  args: { judge_round, judge_cap, judge_base_sha, judge_runs_dir } })"), ("f", "```"), ("", ""),
       ("h2", "## Step 2 (B_f)"), ("f", "```"), ("b1", "Workflow({ args: { blind_lens } })"), ("f", "```"),
       ("b2", "| blind_lens | lens |"), ("", ""),
       ("h3", "## Blocked (B_f)"), ("c", "blocked blocking test author relock orchestrator"), ("", "")]
B_F_CUTS = [  # (id, the line, the word cut from it as a whole word, the parts that move): that part red, the rest green
    *[(n, "a", n, {"truth": {"scope": None, "missing": [n]}}) for n in NAMES],
    ("workflow-name", "tl", TL_BLOCK, {"truth": {"scope": f"no fenced block of ## Step 1 holds {TL_BLOCK}",
                                                 "missing": None}}),
    ("step-1-args", "a", "args:", {"truth": {"scope": "the first such block holds no args: line", "missing": None}}),
    ("step-1-heading", "h1", "## Step 1", {"truth": {"scope": "0 sections start `## Step 1`; want one",
                                                     "missing": None}}),
    ("blind_lens-in-the-block", "b1", "blind_lens", {"execute": {"scope": None, "block": False, "row": True}}),
    ("step-2-args", "b1", "args:", {"execute": {"scope": "the first fenced block of ## Step 2 holds no args: line",
                                                "block": None, "row": True}}),
    ("blind_lens-in-the-row", "b2", "blind_lens", {"execute": {"scope": None, "block": True, "row": False}}),
    ("lens-in-the-row", "b2", "lens", {"execute": {"scope": None, "block": True, "row": False}}),
    ("the-row-bars", "b2", "|", {"execute": {"scope": None, "block": True, "row": False}}),
    ("step-2-heading", "h2", "## Step 2", {"execute": {"scope": "0 sections start `## Step 2`; want one",
                                                       "block": None, "row": None}}),
    *[(w.replace(" ", "_"), "c", w, {"blocked": {"scope": None, "line": False}})
      for w in ("blocked", "blocking", "test author", "relock", "orchestrator")],
    ("blocked-heading", "h3", "## Blocked", {"blocked": {"scope": "0 sections start `## Blocked`; want one",
                                                         "line": None}}),
]


def bf_text(cut=None):
    """B_f; `cut` = (line key, word): that word taken out of that one line as a whole word (section 0.1)."""
    out, hit = [], 0
    for key, line in B_F:
        if cut is not None and key == cut[0]:
            new = re.sub(r"(?<!\w)" + re.escape(cut[1]) + r"(?!\w)", "", line, flags=re.ASCII)
            hit += new != line
            line = new
        out.append(line)
    assert cut is None or hit == 1, f"B_f: the cut {cut} changed {hit} lines; want one"
    return "\n".join(out)


def bf(cut=None):
    text = bf_text(cut)
    return {"truth": text, "execute": text}


def bf_part(key, cut, parts):
    """One B_f case: the text reads green in every part uncut; with `cut` taken out of the line `key`, exactly the parts
    named in `parts` read red, and the whole result is compared."""
    uncut = check14(bf())
    assert uncut == CLEAN, f"B_f uncut: every part must read green: {uncut}"
    got, want = check14(bf((key, cut))), moved(**parts)
    assert got == want, f"B_f with {cut!r} cut from its line: got {got}, want {want}"


# ---- the pairing of every test with 14a on the real files: read from this file's syntax tree -----------------------------
TEST_PREFIX = "test_" + C14.replace("-", "_") + "_"
PAIRS = {("today_14", 0), ("run_row", 1), ("check_mutant", 1)}  # (callee, argument count) a test may end with
SKIPS = {"skip", "skipif", "xfail", "importorskip"}


def own_nodes(fn):
    """The nodes of `fn` (its decorators too) with the body of a function or lambda defined inside it left out: that
    function's own return or try ends or guards that function, not this one."""
    stack = [*fn.decorator_list, *fn.body]
    while stack:
        node = stack.pop()
        yield node
        if not isinstance(node, (ast.FunctionDef, ast.Lambda)):
            stack.extend(ast.iter_child_nodes(node))


def unpaired(src):
    """What keeps a test of `src` from ending with 14a on the real files (the pairing that turns every test red today):
    a last statement that is no call of today_14() (no argument: a list handed in reads nothing), run_row(name) or
    check_mutant(name); a return before it, a try around a failure, a skip or an xfail; check_mutant (the runner every
    fault test ends in) not ending with today_14(), or gone."""
    out, seen = [], set()
    for fn in ast.parse(src).body:
        if not (isinstance(fn, ast.FunctionDef) and (fn.name.startswith(TEST_PREFIX) or fn.name == "check_mutant")):
            continue
        seen.add(fn.name)
        last = fn.body[-1]
        call = last.value if isinstance(last, ast.Expr) and isinstance(last.value, ast.Call) else None
        pair = (call.func.id, len(call.args) + len(call.keywords)) if call and isinstance(call.func, ast.Name) else None
        if pair not in ({("today_14", 0)} if fn.name == "check_mutant" else PAIRS):
            out.append(f"{fn.name}: the last statement is no call that reads 14a on the real files ({pair})")
        for node in own_nodes(fn):
            if isinstance(node, (ast.Return, ast.Try)) or {getattr(node, "attr", None), getattr(node, "id", None)} & SKIPS:
                out.append(f"{fn.name}: line {node.lineno} returns early, catches a failure, skips or expects one")
    return out + ([] if "check_mutant" in seen else ["check_mutant: gone (every fault test ends in it)"])


# ---- tests ---------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", row_params())
def test_C_GLB_14_both_skill_files_name_the_change_where_their_args_and_lenses_sit(name):
    """@claim C-GLB-14 · 14a: in the truth-telling SKILL.md the one ## Step 1 section's first fenced block holding
    truth-loop.workflow.js names judge_round, judge_cap, judge_base_sha and judge_runs_dir from its first args: line
    to its end; in the execute SKILL.md the one ## Step 2 section's first fenced block names blind_lens from its args:
    line on, a table row holds blind_lens and a word starting lens, and one line of the one ## Blocked section holds
    blocked, blocking, test author, relock and orchestrator (whole words, any case). 14b: SK0 (git show, digests
    checked) says NO for exactly the four names, blind_lens twice and the line, and keeps every word C-GLUE-12 and
    C-HAN-10 read (paired with 14a). 14c: the built truth-telling file passes (a), and its copy with judge_runs_dir
    renamed judge_runs_dirs misses exactly judge_runs_dir. today: RED (14a and 14c need the build; 14b's pair is 14a)."""
    run_row(name)


@pytest.mark.parametrize("key, cut, parts", [pytest.param(k, w, parts, id=i) for i, k, w, parts in B_F_CUTS])
def test_C_GLB_14_b_f_each_cut_word_turns_its_part_red(key, cut, parts):
    """@claim C-GLB-14 · B_f: a text the test writes with the three sections and their words reads green in every part
    uncut; each word cut in turn from its one line (each name, the workflow name, each args: line, each heading,
    blind_lens from the block and from the row, lens and the bars of the row, each route word) turns exactly its part
    red, with the whole result named. Ends with 14a on the real files. today: RED (the last half needs the build)."""
    bf_part(key, cut, parts)
    today_14()


@pytest.mark.parametrize("name", mutant_params())
def test_C_GLB_14_each_planted_fault_turns_14a_red(name):
    """@claim C-GLB-14 · can say NO: on the sample SKILL.md files, each of the four names gone from the args lines
    (still in the args table), blind_lens gone from the block or from the table, the route line without relock,
    without orchestrator or moved to ## Step 3, the plural judge_caps, a perturbed expected name (null oracle) and SK0
    itself (null target) each give exactly the doc's result and turn 14a red; the three controls (the route line in
    capitals, the re-lock and test-author spellings, lenses in the row) keep 14a green and exercise their rule; the
    descriptor's other faults (names in a later block or above args:, a second section of a name, the route split over
    two lines, a word inside a longer one, a row without a lens word, a perturbed pin of SK0) read red as named. Ends
    with 14a on the real files. today: RED (the last half needs the build)."""
    check_mutant(name)


def test_C_GLB_14_words_read_whole_by_the_ascii_rule_and_lens_by_its_start():
    """@claim C-GLB-14 · section 0.1's whole word: no ASCII letter, digit or `_` on either side (a non-ASCII letter is
    no boundary breaker), case only when told; a word starting lens needs only its left side, so blind_lens alone never
    supplies it. Ends with 14a on the real files. today: RED (the last half needs the build)."""
    assert word("judge_cap", "a judge_cap, b") and word("judge_cap", "`judge_cap?`")
    assert not word("judge_cap", "judge_caps") and not word("judge_cap", "xjudge_cap") and not word("judge_cap", "judge_cap1")
    assert not word("judge_cap", "judge_cap_x") and word("judge_cap", "judge_capé")
    assert not word("judge_cap", "JUDGE_CAP") and word("blocked", "`BLOCKED`", any_case=True)
    assert word("orchestrator", "the orchestrator's run", any_case=True)
    assert not word("orchestrator", "orchestrators", any_case=True)
    assert word("test author", "a TEST AUTHOR round", any_case=True) and not word("test author", "test authors", True)
    assert not word("relock", "re-lock", True) and word("re-lock", "a re-lock.", True) and not word("relock", "relocks", True)
    assert starts_word(LENS, "| LENSES |") and starts_word(LENS, "a lens") and starts_word(LENS, "lensing")
    assert not starts_word(LENS, "blind_lens") and not starts_word(LENS, "xlens") and not starts_word(LENS, "2lens")
    assert word(BLIND, "`blind_lens: true`") and not word(BLIND, "blind_lenses") and not word(BLIND, "blind_lens2")
    assert route_hit("blocked blocking test-author re-lock orchestrator")
    assert not route_hit("blocked blocking test author relock") and not route_hit("blocking test author relock orchestrator")
    today_14()


def test_C_GLB_14_each_reader_names_a_missing_or_doubled_section_block_or_args_line():
    """@claim C-GLB-14 · the readers: sections and fenced blocks are test_handoff_anchor.py's (imported, never copied);
    each part gives its own scope message for no section or two of its name, no fenced block, a block without args:;
    (a) takes the first block that holds the workflow name and only its lines from args: on; (b1) takes the first
    block of ## Step 2 whatever it names; (b2) reads only lines starting `|`; (c) reads only its own section. Ends with
    14a on the real files. today: RED (the last half needs the build)."""
    assert test_loop_glue_static.sections is test_handoff_anchor.sections is sections
    assert test_loop_glue_static.fenced_blocks is test_handoff_anchor.fenced_blocks is fenced_blocks
    with open(os.path.abspath(__file__), encoding="utf-8") as f:
        own = f.read()
    assert "def " + "sections(" not in own and "def " + "fenced_blocks(" not in own, "a reader copied into this file"
    fence, names = "```", "judge_round, judge_cap, judge_base_sha, judge_runs_dir"
    assert check_a("# t\n") == {"scope": "0 sections start `## Step 1`; want one", "missing": None}
    assert check_a("## Step 1 a\n\n## Step 1 b\n")["scope"] == "2 sections start `## Step 1`; want one"
    assert check_a("## Step 1 a\ntext\n")["scope"] == f"no fenced block of ## Step 1 holds {TL_BLOCK}"
    assert check_a(f"## Step 1 a\n{fence}\nrun {TL_BLOCK}\n{fence}\n")["scope"] == "the first such block holds no args: line"
    first = f"## Step 1 a\n{fence}\nother\nargs: {{ }}\n{fence}\n{fence}\n{TL_BLOCK}\nargs: {{ {names} }}\n{fence}\n"
    assert check_a(first) == {"scope": None, "missing": []}
    above = f"## Step 1 a\n{fence}\n{TL_BLOCK} {names}\nargs: {{ }}\n{fence}\n"
    assert check_a(above) == {"scope": None, "missing": NAMES}
    later = f"## Step 1 a\n{fence}\n{TL_BLOCK}\nargs: {{ }}\n{fence}\n{fence}\n{TL_BLOCK}\nargs: {{ {names} }}\n{fence}\n"
    assert check_a(later) == {"scope": None, "missing": NAMES}
    assert check_a(f"## Step 1 a\n{fence}\n{TL_BLOCK}\nargs: {{ {names} }}\n{fence}\n## Step 2 b\n") == CLEAN["truth"]
    assert check_b("# e\n") == {"scope": "0 sections start `## Step 2`; want one", "block": None, "row": None}
    assert check_b("## Step 2 a\n| blind_lens | lens |\n") == {"scope": "## Step 2 holds no fenced block", "block": None,
                                                              "row": True}
    two = f"## Step 2 a\n{fence}\nargs: {{ }}\n{fence}\n{fence}\nargs: {{ blind_lens }}\n{fence}\n"
    assert check_b(two) == {"scope": None, "block": False, "row": False}
    assert check_b(f"## Step 2 a\n{fence}\nargs: {{ blind_lens }}\n{fence}\n | blind_lens | lens |\n")["row"] is False
    assert check_b(f"## Step 2 a\n{fence}\nargs: {{ }}\n{fence}\n## Step 3 b\n| blind_lens | lens |\n")["row"] is False
    route = "blocked blocking test author relock orchestrator"
    assert check_c("# e\n") == {"scope": "0 sections start `## Blocked`; want one", "line": None}
    assert check_c(f"## Blocked a\n{route}\n## Blocked b\n")["scope"] == "2 sections start `## Blocked`; want one"
    assert check_c(f"## Blocked a\nx\n## Step 3 b\n{route}\n") == {"scope": None, "line": False}
    assert check_c(f"## Blocked or failed units\n\n- {route}\n") == {"scope": None, "line": True}
    assert check_c(f"## Unblocked\n{route}\n")["scope"] == "0 sections start `## Blocked`; want one"
    today_14()


def test_C_GLB_14_the_rows_read_the_texts_they_are_given_and_pair_14b_with_14a():
    """@claim C-GLB-14 · the row reader on given texts: the samples meet 14a, 14b and 14c; SK0 misses 14a, 14b reads
    SK0 for its own half and fails only through its pair; a copy with judge_runs_dir already gone misses 14c before
    the rename; the base half says NO when a word C-GLUE-12 or C-HAN-10 reads is gone. Ends with 14a on the real
    files. today: RED (the last half needs the build)."""
    good, base = samples(), {k: sk0(RELS[k]) for k in RELS}
    assert [row14_problems(r, good) for r in ROWS[C14]] == [[], [], []]
    a = row14_problems("14a", base)
    assert len(a) == 1 and a[0].startswith("14a: got ") and a[0].endswith(f"want {CLEAN}"), a
    assert row_check("14b", base) == [] and row14_problems("14b", base) == a
    c = row14_problems("14c", dict(good, truth=good["truth"].replace("judge_runs_dir", "judge_runs_dirs")))
    assert len(c) == 1 and c[0].startswith("14c: the built truth-telling SKILL.md misses (a) before the rename"), c
    c0 = row_check("14c", base)
    assert len(c0) == 2 and "before the rename" in c0[0] and "renamed judge_runs_dirs: got" in c0[1], c0
    glue_gone = dict(base, truth=base["truth"].replace("kill_note?", "kill_notes?"))
    got = row_check("14b", glue_gone)
    assert len(got) == 1 and got[0].startswith("a word C-GLUE-12 reads is gone"), got
    han_gone = dict(base, execute=base["execute"].replace("anchor.commit", "anchor"))
    got = row_check("14b", han_gone)
    assert len(got) == 1 and got[0].startswith("a word C-HAN-10 reads is gone"), got
    today_14()


def test_C_GLB_14_a_row_the_doc_does_not_name_or_the_descriptor_lacks_reads_red():
    """@claim C-GLB-14 · the rows-listed guard (R10): a row the doc does not name reads red; a row the doc names and the
    descriptor lacks reads red (14b also through its pair); an empty descriptor lists the doc's rows and mutants and this
    file's 19 descriptor faults (DESCRIPTOR_MUTANTS: one for each way the Violation names, and the nulls) only; a
    descriptor that drops any one of those 19 stops that fault's runner, and a missing descriptor stops every runner.
    Ends with 14a on the real files. today: RED (the last half needs the build)."""
    assert "does not name" in row14_problems("14z")[0]
    empty = {"claim": C14, "lane": LANE, "doc": DOC_REL, "rows": {}, "mutants": []}
    for r in ROWS[C14]:
        got = row14_problems(r, samples(), d=empty)
        assert got and all("missing from" in x for x in got), got
    listed = DOC_MUTANTS + DESCRIPTOR_MUTANTS
    assert len(DESCRIPTOR_MUTANTS) == 19 and len(set(listed)) == len(listed), "a mutant listed twice or a name lost"
    assert row_params(empty) == ROWS[C14] and mutant_params(empty) == listed
    refused(lambda: mutant("no-judge_cap", d=empty), "0 entries")
    extra = dict(empty, rows={"14z": {}}, mutants=[{"name": "acme-extra"}])
    assert row_params(extra) == ROWS[C14] + ["14z"] and mutant_params(extra) == listed + ["acme-extra"]
    whole_d = fixture()
    for name in DESCRIPTOR_MUTANTS:  # a descriptor that drops any listed fault stops that fault's runner
        assert [m["name"] for m in whole_d["mutants"]].count(name) == 1, name
        dropped = dict(whole_d, mutants=[m for m in whole_d["mutants"] if m["name"] != name])
        assert name in mutant_params(dropped)
        refused(lambda: mutant(name, d=dropped), "0 entries")
    today_14()


def test_C_GLB_14_a_descriptor_that_leaves_section_5_or_this_file_reads_red():
    """@claim C-GLB-14 · the descriptor's guard: today's descriptor reads clean; a row expectation, setup, pair or kept
    word moved, a row without today, a doc mutant's expectation weakened, a control flag moved, a mutant named twice
    or with a key no runner reads, another claim, an absolute path of this machine or another id of this family each
    read red. Ends with 14a on the real files. today: RED (the last half needs the build)."""
    d, raw = fixture(), raw_fixture()
    assert descriptor_problems(d, raw) == []
    other = C14[:-2] + "99"  # another id of the family, built here: no file of the plugin spells one (section 5)

    def first(x, n):
        return [m for m in x["mutants"] if m["name"] == n][0]
    faults = [
        (lambda x: x["rows"]["14b"].update(expect=moved()), "row 14b: the descriptor's expect"),
        (lambda x: x["rows"]["14b"].update(pair=None), "row 14b: the descriptor's pair"),
        (lambda x: x["rows"]["14b"]["kept"].update(han10=["x"]), "row 14b: the descriptor's kept"),
        (lambda x: x["rows"]["14c"]["setup"].update(rename=["judge_runs_dir", "judge_runs_dirz"]), "row 14c"),
        (lambda x: x["rows"]["14a"].pop("today"), "row 14a lacks ['today']"),
        (lambda x: first(x, "no-judge_cap").update(expect=moved()), "mutant no-judge_cap: the descriptor's expect"),
        (lambda x: first(x, "control-lenses-in-the-row").pop("control"), "mutant control-lenses-in-the-row: control"),
        (lambda x: first(x, "no-judge_cap").update(control=True), "mutant no-judge_cap: control"),
        (lambda x: x["mutants"].append(copy.deepcopy(x["mutants"][0])), "named twice"),
        (lambda x: first(x, "no-judge_cap").update(plant={}), "keys ['plant']"),
        (lambda x: x.update(claim="C-ACME-01"), "descriptor claim"),
    ]
    for change, phrase in faults:
        bad = copy.deepcopy(d)
        change(bad)
        got = descriptor_problems(bad, json.dumps(bad))
        assert any(phrase in g for g in got), f"{phrase!r} not among {got}"
    assert any("absolute path" in g for g in descriptor_problems(d, raw + os.path.expanduser("~")))
    assert any("another id of this family" in g for g in descriptor_problems(d, raw + " " + other))
    today_14()


def test_C_GLB_14_a_problem_with_the_descriptor_or_the_doc_stops_every_runner(monkeypatch):
    """@claim C-GLB-14 · the guard in front of every runner: a problem of the descriptor or of the doc stops the row
    test (even where the row itself holds) and the mutant runner (before it reads a sample), and a problem of the row
    stops the row test. Ends with 14a on the real files. today: RED (the last half needs the build)."""
    here = sys.modules[__name__]
    monkeypatch.setattr(here, "fixture_problems", lambda *a: [f"a planted problem of {C14}"])
    refused(lambda: run_row("14b"), "a planted problem of " + C14)
    refused(lambda: check_mutant("no-judge_cap"), "a planted problem of " + C14)
    monkeypatch.undo()
    monkeypatch.setattr(here, "row14_problems", lambda *a, **k: ["a planted problem of the row"])
    refused(lambda: run_row("14a"), "a planted problem of the row")
    monkeypatch.undo()
    today_14()


def test_C_GLB_14_a_doc_edit_this_file_does_not_follow_reads_red():
    """@claim C-GLB-14 · the doc's own text against this file: today's doc reads clean; a name, a row id, a mutant word,
    a pinned digest, the file (c) sits in, the step-number digit rule or section 0.1's whole-word rule changed in the doc
    each reads red, and a doc without the claim's section reads red. Ends with 14a on the real files. today: RED (the
    last half needs the build)."""
    assert doc_problems() == []
    faults = [("`judge_runs_dir` as a whole word", "`judge_runs_dirz` as a whole word", "backticked words of the Predicate"),
              ("a word starting `lens`", "a word starting `len`", "backticked words of the Predicate"),
              ("14c a copy", "14d a copy", "the Rows of"),
              ("a plural (`judge_caps`)", "a plural (`judge_capz`)", "backticked words of the Mutants"),
              ("(c) In the same file, in the one section", "(c) In the one section", "no longer says"),
              ("no digit may follow the step number", "a digit may follow the step number", "no longer says")]
    for find, replace, phrase in faults:
        got = doc_problems(edited_doc(find, replace))
        assert any(phrase in g for g in got), f"{find!r} -> {replace!r}: {got}"
    text = doc_text()
    for pin in (BASE, *SK0_SHA256.values()):
        got = doc_problems(text.replace(pin, pin[:-1] + ("0" if pin[-1] != "0" else "1")))
        assert any("no longer pins" in g for g in got), got
    got = doc_problems(text.replace("digit or `_` right before it", "digit right before it"))
    assert any("whole-word rule" in g for g in got), got
    assert doc_problems(text.replace(f"#### {C14} ", "#### C-ACME-14 ")) == [f"{DOC_REL}: no `#### {C14}` section"]
    today_14()


def test_C_GLB_14_the_mutant_runner_refuses_a_fault_that_misses_its_expect_or_changes_nothing():
    """@claim C-GLB-14 · the runner itself (R18 on this file): a fault whose edits change nothing, samples that miss
    14a, a fault whose result is not the doc's, a fault the check cannot see, a control that moves the result or one
    that does not exercise its rule, and a refused base read for another reason each stop it. Ends with 14a on the real
    files. today: RED (the last half needs the build)."""
    good = samples()
    m = copy.deepcopy(mutant("no-judge_cap"))
    refused(lambda: check_mutant("no-judge_cap", m=dict(m, edits=[]), good=good), "changed nothing")
    refused(lambda: check_mutant("no-judge_cap", good=dict(good, truth=sk0(TS_REL))), "the sample misses 14a")
    wrong = dict(m, edits=[dict(m["edits"][0], replace="          judge_round?, judge_cap?, judge_base_sha? }")])
    refused(lambda: check_mutant("no-judge_cap", m=wrong, good=good), "no-judge_cap: got ")
    unseen = {"name": "acme-unseen", "why": "x", "today": "x", "expect": moved(),
              "edits": [{"file": "execute", "find": "## Report to ", "replace": "## Report to the "}]}
    refused(lambda: check_mutant("acme-unseen", m=unseen, good=good), "survives 14a")
    c = copy.deepcopy(mutant("control-lenses-in-the-row"))
    moves = dict(c, edits=[dict(c["edits"][0], replace=c["edits"][0]["replace"].replace("`blind_lens: true`", "on"))])
    refused(lambda: check_mutant("control-lenses-in-the-row", m=moves, good=good), "got ")
    idle = dict(c, edits=[{"file": "execute", "find": "## Report to ", "replace": "## Report to the "}])
    refused(lambda: check_mutant("control-lenses-in-the-row", m=idle, good=good), "the control would prove nothing")
    refused(lambda: check_mutant("acme-pin", m={"oracle": {"digest": "truth"}, "expect": {"refused": "acme"}}, good=good),
            "refused for another reason")
    today_14()


def test_C_GLB_14_today_14_refuses_a_row_that_holds_and_passes_one_that_reads_red():
    """@claim C-GLB-14 · the last half of every test reads 14a on the real files and demands that it holds: an empty
    problem list passes, a planted one stops it. Ends with 14a on the real files. today: RED (the last half needs the
    build)."""
    today_14([])
    refused(lambda: today_14(["a planted problem"]), "red today by design")
    today_14()


def test_C_GLB_14_today_14_reads_the_files_the_reader_gives_it_and_names_the_part_that_misses(monkeypatch, tmp_path):
    """@claim C-GLB-14 · the default path of the last half (R18 on this file: a today_14 that reads no file would stay
    green wherever the samples stand in): pointed through slice A's reader at copies of today's two files (SK0) it
    refuses and names SK0's result; at the samples it passes; at the samples with one word of one part cut (judge_cap
    from the args line, blind_lens from the block, orchestrator from the route line) it refuses and names the whole
    result 14a reads there (a hand-written oracle: one part off the clean result, the others on it).
    Ends with 14a on the real files. today: RED (the last half needs the build)."""
    with monkeypatch.context() as mp:
        redirect(mp, tmp_path / "base", {k: sk0(RELS[k]) for k in RELS})
        refused(today_14, f"14a: got {SK0_EXPECT}, want {CLEAN}")
    with monkeypatch.context() as mp:
        redirect(mp, tmp_path / "sample", samples())
        today_14()
    for i, (key, find, replace, got) in enumerate(TODAY_CUTS):
        with monkeypatch.context() as mp:
            redirect(mp, tmp_path / f"cut{i}", cut_sample(key, find, replace))
            refused(today_14, f"14a: got {got}, want {CLEAN}")
    today_14()


def test_C_GLB_14_the_b_f_harness_refuses_a_text_that_misses_a_part_uncut_and_a_cut_that_hits_no_line_or_two(monkeypatch):
    """@claim C-GLB-14 · B_f's own guards (R18 on this file): the case as written passes; an expectation the cut does
    not give, a B_f text that reads red in a part before any cut, a cut that changes no line and a cut that changes two
    each stop it, so a B_f that took no word out, or another, or compared nothing, reads red. Ends with 14a on the
    real files. today: RED (the last half needs the build)."""
    here = sys.modules[__name__]
    cap = {"truth": {"scope": None, "missing": ["judge_cap"]}}
    bf_part("a", "judge_cap", cap)
    refused(lambda: bf_part("a", "judge_cap", {"truth": {"scope": None, "missing": ["judge_round"]}}),
            "B_f with 'judge_cap' cut from its line: got ")
    refused(lambda: bf_part("a", "judge_cap", {}), "B_f with 'judge_cap' cut from its line: got ")
    refused(lambda: bf_text(("a", "no_such_word")), "changed 0 lines; want one")
    with monkeypatch.context() as mp:
        mp.setattr(here, "B_F", B_F + [("a", "  args: { judge_round, judge_cap }")])
        refused(lambda: bf_text(("a", "judge_cap")), "changed 2 lines; want one")
    with monkeypatch.context() as mp:
        mp.setattr(here, "B_F", [(k, x.replace("judge_cap, ", "")) if k == "a" else (k, x) for k, x in B_F])
        refused(lambda: bf_part("a", "judge_round", {"truth": {"scope": None, "missing": ["judge_cap", "judge_round"]}}),
                "B_f uncut: every part must read green")
    today_14()


def test_C_GLB_14_every_test_of_this_file_ends_with_14a_on_the_real_files():
    """@claim C-GLB-14 · the pairing that keeps every test red today, read from this file's own syntax tree: each test
    of the claim ends with a call of today_14(), run_row(name) or check_mutant(name), and check_mutant ends with
    today_14(); none returns early, catches a failure, skips or expects one. The reader says NO to a test that lost its
    last half, to today_14([]) (a list handed in reads nothing), to run_row() with no row, to a last call hidden in a
    branch, to a return, a try, a skip or an xfail, and to a check_mutant that ends with anything else or has gone; a
    function defined inside a test may return. Ends with 14a on the real files. today: RED (the last half needs the
    build)."""
    with open(os.path.abspath(__file__), encoding="utf-8") as f:
        own = f.read()
    assert unpaired(own) == []
    names = [n.name for n in ast.parse(own).body if isinstance(n, ast.FunctionDef) and n.name.startswith(TEST_PREFIX)]
    assert len(names) >= 12, f"the reader found {len(names)} tests of this claim; the file holds at least 12"

    def src(body, deco="", runner="    today_14()"):
        return f"{deco}def {TEST_PREFIX}x(name):\n{body}\n\n\ndef check_mutant(name):\n{runner}\n"
    for good in ("    today_14()", "    run_row(name)", "    check_mutant(name)", "    assert 1\n    today_14()",
                 "    def first(x):\n        return x\n    today_14()", "    refused(lambda: 1, 'x')\n    today_14()"):
        assert unpaired(src(good)) == [], good
    assert unpaired(src("    today_14()", deco="@pytest.mark.parametrize('name', [1])\n")) == []
    for bad, deco, runner in (
            ("    assert 1", "", "    today_14()"), ("    today_14([])", "", "    today_14()"),
            ("    today_14(None)", "", "    today_14()"), ("    run_row()", "", "    today_14()"),
            ("    if name:\n        today_14()", "", "    today_14()"),
            ("    return\n    today_14()", "", "    today_14()"),
            ("    try:\n        assert 0\n    except AssertionError:\n        pass\n    today_14()", "", "    today_14()"),
            ("    pytest.skip('x')\n    today_14()", "", "    today_14()"),
            ("    pytest.xfail('x')\n    today_14()", "", "    today_14()"),
            ("    today_14()", "@pytest.mark.skip\n", "    today_14()"),
            ("    today_14()", "@pytest.mark.skipif(True, reason='x')\n", "    today_14()"),
            ("    today_14()", "@pytest.mark.xfail(strict=False)\n", "    today_14()"),
            ("    today_14()", "", "    assert 1"), ("    today_14()", "", "    run_row(name)"),
            ("    today_14()", "", "    today_14([])")):
        assert unpaired(src(bad, deco, runner)), (bad, deco, runner)
    assert unpaired(f"def {TEST_PREFIX}x():\n    today_14()\n") == ["check_mutant: gone (every fault test ends in it)"]
    today_14()
