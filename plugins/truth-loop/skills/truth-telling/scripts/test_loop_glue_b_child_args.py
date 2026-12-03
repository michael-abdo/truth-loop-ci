"""The child's four slice-B judge args, neutral when absent and checked when present: claims C-GLB-01 and C-GLB-02
of docs/specs/loop-glue-b-claims.md (lane `child-args`).

The child (TL) is truth-loop.workflow.js beside this file; TRUTH_CHILD_WORKFLOW=<path to a scratch copy> points every
test at another text (the mutation sweep, or the sample written out by write_sample). Every test names its claim in
its name and carries an `@claim` tag. Rows come from fixtures/known-bad/C-GLB-01.child-args.json and
C-GLB-02.child-args.json: the doc's rows with their setups and expected values, plus extension rows (a `-` suffix).
ROWS below is the rows-listed guard both ways (R10): a listed row the fixture lacks, or a fixture row ROWS lacks, reads
red. MUTANTS is the same guard for the faults each claim names.

Stub (claims 0.3): the C-stub of test_truth_child_changes.py with slice A's two patches (each call records its whole
schema text; a row may name `undefined_args`, keys the stub sets to undefined inside the workflow's realm, or
`infinite_args` or `nan_args`, keys it sets to Infinity or NaN there: the stub's JSON round trip turns either in `args`
into null, and the two added lines are this file's own), all imported, never pasted. No row names `judge-runs-check`, so a count relay, wherever one runs, gets the stub's schema
fill. Fixtures write the tokens @REPO@ (the row's repo arg, a temp folder) and @OUT@ (a fresh temp folder beside it,
outside it); a test fills each by an exact replace of the whole token, so any other `@` stays as written (02bc);
`parent_of` sets an arg to the folder above a filled value (02ak: the folder above @REPO@, never a written path). Each
stub run gets its own temp folder and 60 s; a timeout reads red, never a retry (R13); node or git absent reads red,
never a skip (R1).

Oracles (R17): TL0 = the child at base f9a7988, read by `git show` and checked against the full sha256 the claims
header pins (never the build's own output); the doc's own texts (the round block's four lines, each also checked
against the claims doc itself, so a copy that drifts reads red; the message prefix; the facts tail; the four names);
the values each row chose.

C-GLB-01 (rows 01a-01j, extensions 01f-gate and 01k): per row TL runs three times (no key of the four, the four keys present
with the value undefined, the first args again) and each record (calls: label, model, effort, phase, prompt, the whole
schema text; threw and threw_name; logs; returned) must equal TL0's record for the row, whole. TL0 also runs once with
the four keys undefined and must give the same record (the oracle check that TL0 reads none). The rows whose judge
answer carries the round-mode keys (a `coverage` list, `fail` on a survivor, `"closed"` included: 01f, 01g, 01h, 01i,
01f-gate, 01k) carry the weight; 01f-gate (the 01f answer under gate_scripts_dir) adds the facts-write prompt, where a
tag that leaks into the facts shows; 01k (a coverage entry per lane, in lane mode with gate_scripts_dir, facts_path and
test_command) shows a build that reads the answer's round keys in lane mode, not on judge_round. A row check on TL0's
record (its `expect`: label counts, the throw, prompt text, the returned judge answer) proves each row runs what it
says, so no row passes over zero calls (T2). The rows hold today,
so each test pairs with row 03a: lanes [lane-a, lane-b], judge_round 1, judge_cap absent, D @OUT@/runs, no kill_sha;
each equivalents-judge prompt (equal counts, at least one) must be TL0's prompt for the row + a newline + the round
block (FRESH, `of 3`, D, the lanes as JSON) + Kx (`` here). That half needs the build.

C-GLB-02 (rows 02a-02bg, extensions 02a-pipeline and 19 rows with a `-` suffix: 02k-r2 02o-undef 02q-number
02q-newline 02q-word 02w-r3 02w-undef 02aa-r2 02ae-nbsp 02ao-double 02av-undef 02av-pipeline 02av-resumed 02bb-above
02bb-dots 02bd-note, the equivalents judge's 02q-dash 02j-inf 02c-inf, and kill round 2's 02j-nan 02c-nan and four
generated sweeps 02q-in 02q-end 02as-in 02as-end): a bad row holds one value from outside claims 0.2 and runs in each of its modes (plain and gate
unless the row names its modes: an extension of the doc's plain rows, since the tail rule binds every refusal; 02ap and
02aq name one mode each). A row may name `undefined_args` (02o-undef, 02w-undef, 02av-undef): build_row carries them,
so the key stands present with the value undefined, which claims 0.1 reads as absent; or `infinite_args` (02j-inf,
02c-inf) or `nan_args` (02j-nan, 02c-nan): the key stands present with the value Infinity or NaN, which §0.2's "an
integer" refuses. A row may name a `sweep` ({arg, at: inside|tail}): the row is the whole family, one value per
printable ASCII character outside 0-9a-f put inside the sha (`abc` + the character + `1234`) or at its tail (`abc1234`
+ the character), every value run on its own and held to the row's expectation (02q-in, 02q-end: judge_base_sha, a bad
row; 02as-in, 02as-end: kill_sha, TL0's own check, a today row), so the class of the sha pattern closes, not four
samples of it. It must throw a deliberate Error
before any agent call (zero calls), the message starting `truth-telling-loop: `, holding as whole words each name the
row lists and no other of
the four names, ending ` [facts-sha256: none]` under gate_scripts_dir and facts_path, holding no `[facts-sha256:`
without them. A today row (02ar, 02as: it also fails one of TL0's own checks) must throw TL0's message for the same row,
with zero calls. A good row must reach its first agent call (TL0's first label) and never throw a refusal (a message
with the refusal prefix). Good and today rows hold today, so each pairs with a bad row (`pair`), which needs the build.

Can say NO (R6, R18): the code faults (`mutants` in each fixture) are planted in a sample of slice B's child written
here from the doc's text as patches over TL0 (SAMPLE_PATCHES: the checks, the round block, the round schema, the count
relay, the lane survivors and the split; test-only, never shipped, never the build). The sample meets every named row;
each fault turns its named rows red for its named reason and still parses; a C-GLB-01 fault that names `runs` turns
each row red in exactly those runs; `target: base` runs TL0 itself (the null-target); an `oracle` entry perturbs one
expected value instead (the null-oracle). Each mutant test ends with its first row, and that row's pair, on the real
child, so it reads red until the build. Every row stands in some code fault's `rows` (the rows-covered guard): a row
no planted fault names has never shown it can say NO, so its test reads red.

Red today by design: TL0 reads none of the four args, so every bad row runs on past its first agent call, and the 03a
judge prompt holds no round block; every row test and every mutant test reads red today, and none reads green.
"""
import functools
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from loop_glue_pins import resolve as resolve_base  # noqa: E402  the base by commit id, else by plugin tree hash
from test_truth_child_changes import (  # noqa: E402  explicit names only: the house C-stub's row builder, helpers
    NOT_A_DELIBERATE_THROW, Run, apply_edits, need, parses, short, stub_row, workflow_body)
from test_loop_glue_child_args import (  # noqa: E402  explicit names only: slice A's patched stub and record helpers
    NODE_TIMEOUT, UNDEFINED_ARGS_JS, copy, glue_stub_js, is_gate, line_diff, perturb, record, record_diff,
    row_check_problems, today_problems)

CHILD = os.environ.get("TRUTH_CHILD_WORKFLOW") or os.path.join(HERE, "truth-loop.workflow.js")
FIXTURES = os.path.join(PLUGIN, "fixtures", "known-bad")
CLAIMS_DOC = os.path.join(PLUGIN, "docs", "specs", "loop-glue-b-claims.md")
LANE = "child-args"
BASE_COMMIT = "f9a7988a52cb1e225893e8a00451b9519a1bc4bf"  # claims header: Today = base f9a7988 of truth-loop/v2
BASE_SHA256 = "c8ca43282f2e57cb932d0281d73fb2b1a8b623ad1b4bdd074a4d8ee5a50cf307"  # claims header: TL, 623 lines
GIT_TIMEOUT = 60  # seconds; a hang reads red, never a retry (R13)

C01, C02 = "C-GLB-01", "C-GLB-02"
N = ("judge_round", "judge_cap", "judge_base_sha", "judge_runs_dir")  # claims 0.1: the four new TL args
PREFIX = "truth-telling-loop: "  # C-GLB-02: every refusal starts so
TAIL = " [facts-sha256: none]"  # C-GLB-02 (C-TRUTH-33's rule): with gate_scripts_dir and facts_path
TAIL_MARK = "[facts-sha256:"  # without gate_scripts_dir no message holds it
DOC_NOT_DELIBERATE = ("ParseError", "Unsettled", "TypeError", "ReferenceError", "SyntaxError", "RangeError")
RUNS_01 = (("absent", None), ("undefined", "undefined"), ("absent again", None))  # C-GLB-01's three runs
MODES_02 = ("plain", "gate")  # a C-GLB-02 row's modes unless it names its own

ROWS = {  # the doc's rows plus listed extensions (rows-listed guard, R10)
    C01: ["01a", "01b", "01c", "01d", "01e", "01f", "01g", "01h", "01i", "01j", "01f-gate", "01k"],
    C02: [f"02{x}" for x in "abcdefghijklmnopq"] + ["02q-space"] + [f"02{x}" for x in "rstuvwxyz"]
    + [f"02a{x}" for x in "abcdefghijklmnopqrstuvwxyz"] + [f"02b{x}" for x in "abcdefg"] + ["02a-pipeline"]
    + ["02k-r2", "02o-undef", "02q-number", "02q-newline", "02q-word", "02w-r3", "02w-undef", "02aa-r2", "02ae-nbsp",
       "02ao-double", "02av-undef", "02av-pipeline", "02av-resumed", "02bb-above", "02bb-dots",
       "02bd-note"]  # the review's rows
    + ["02q-dash", "02j-inf", "02c-inf"]  # kill1: the judge's three survivors (a dashed sha, an Infinity cap or round)
    + ["02j-nan", "02c-nan", "02q-in", "02q-end", "02as-in", "02as-end"],  # kill2: a NaN cap or round; the sha class swept
}
MUTANTS = {  # the faults each claim names, plus listed extras (mutants-listed guard)
    C01: ["split-or-tag-when-fail-present", "tag-when-fail-present", "count-relay-when-coverage",
          "lane-survivors-from-coverage",
          "widen-equiv-schema-every-mode", "presence-by-key-alone", "presence-by-key-in-checks",
          "jb-word-without-round", "lane-count-in-log", "returned-drops-round-keys", "facts-keep-round-keys",
          "clock-read-for-a-prompt", "jb-lanes-unquoted", "null-target-base", "oracle-base-prompt",
          "oracle-pair-kind-word", "oracle-pair-lane", "lane-survivors-from-coverage-in-lane-mode",
          "count-relay-in-lane-mode", "null-oracle-doc-row-dropped"],
    C02: ["check-removed-round-value", "integer-test-typeof-number", "integer-test-number-coercion",
          "check-removed-above-cap", "cap-test-strict", "cap-test-plus-one", "check-removed-cap-value",
          "cap-minimum-3", "default-cap-4", "default-cap-2", "cap-test-uses-default", "check-removed-companion-cap",
          "check-removed-companion-base", "check-removed-companion-dir", "base-sha-taken-at-round-1",
          "base-sha-not-required", "check-removed-base-value", "sha-pattern-case-blind", "sha-pattern-7-64",
          "sha-pattern-unanchored", "sha-pattern-40-only", "sha-pattern-7-39", "kill-sha-not-required",
          "check-removed-dir-missing", "check-removed-dir-value", "dir-relative-taken",
          "dir-whitespace-check-removed", "dir-space-only-whitespace-test", "dir-normal-form-check-removed",
          "dir-trailing-slash-stripped", "dir-double-slash-collapsed", "dir-dot-parts-resolved",
          "dir-equal-test-removed", "dir-inside-test-removed", "dir-above-test-removed", "repo-test-plain-prefix",
          "repo-not-stripped", "dir-strict-characters", "refuse-cap-absent", "kill-sha-refused-at-round-1",
          "kill-note-refused-in-round-mode", "refuse-lane-mode", "null-read-as-absent", "falsy-read-as-absent",
          "checks-after-claims-call", "checks-after-lane-checks", "checks-after-tests-call", "checks-before-today",
          "checks-skipped-with-test-command", "throw-skips-fail-helper", "tail-always", "generic-message-names-all",
          "message-prefix-dropped", "null-target-base", "oracle-name", "oracle-tail", "oracle-prefix",
          "oracle-today", "oracle-good-first-label",
          "cap-check-round-1-only", "base-missing-test-by-key", "base-sha-typeof-removed",
          "sha-pattern-trailing-white-space", "sha-pattern-any-lower-case-letter", "dir-missing-check-round-1-only",
          "dir-missing-test-by-key", "dir-checks-round-1-only", "dir-ascii-white-space-test",
          "repo-one-trailing-slash-stripped", "cap-test-by-key", "base-round-1-test-by-key",
          "round-refused-with-test-command", "round-refused-with-resumed-claims", "dir-above-test-plain-prefix",
          "dir-dot-part-refused", "dir-two-dot-part-refused", "kill-note-refused-at-round-1",  # the 18: the review's
          "sha-class-takes-a-dash", "cap-integer-test-by-floor", "round-integer-test-without-isInteger",  # kill1
          "sha-class-takes-an-underscore", "sha-class-a-to-g", "sha-class-takes-a-dot", "sha-takes-a-git-suffix",
          "kill-sha-class-takes-an-underscore", "kill-sha-class-a-to-g", "kill-sha-class-takes-a-dot",
          "kill-sha-takes-a-git-suffix", "cap-integer-test-by-modulo", "round-integer-test-by-modulo",
          "null-oracle-doc-row-dropped"],  # kill2
}

# ---- the round block (claims 0.1 JB): four lines, word for word from the doc; template_problems checks each against
# ---- the claims doc itself, so a copy that drifts from the doc reads red ---------------------------------------------
JB_KIND = {
    "fresh": "Judge round ${R} of ${C} (FRESH): beyond the faults listed above, plant fresh faults of your own where the "
             "claims say a build can go wrong, at least one per lane.",
    "frozen": "Judge round ${R} of ${C} (FROZEN): re-plant every survivor the last judged round reported, and plant new "
              "faults only on the lines that git diff ${BASE}..${KS} adds, nowhere else.",
    "confirm": "Judge round ${R} of ${C} (CONFIRM ONLY): re-plant every survivor of every earlier round and plant nothing "
               "new; put any fresh fault idea in summary as an owner note, never in survivors.",
}
JB_RUNS = ("Runs folder: save your runs in ${D}, outside every repo; the read-only rule and the worktree rule above do "
           "not cover ${D}. Make ${D}/<lane>/ for each lane of ${J(LANES)}, also where you plant nothing. For each fault "
           "you plant, pick an id of letters, digits, dots, dashes or underscores that starts with a letter or digit, and "
           "save ${D}/<lane>/<id>.patch (the fault as a patch) and ${D}/<lane>/<id>.out (the whole output of the run of "
           "that fault's rows, the test command's result line included).")
JB_COVERAGE = ("In coverage give one entry per lane of ${J(LANES)}, in that order: lane; planted, the faults you planted "
               "there this round; run, those whose rows you ran with both files saved; unrun, planted minus run; why, "
               "the reason any planted fault stayed unrun (\"\" when none did).")
JB_TAG = ("Give each survivor fail \"open\" when its fault lets a wrong build pass, skip or record a verdict the claims "
          "forbid (it needs a kill row), or fail \"closed\" when it can only make a build refuse or read red more often "
          "than the claims ask (an owner pick with a default).")
JB_SLOT = re.compile(r"\$\{(?:R|C|D|BASE|KS|J\(LANES\))\}")


def jdump(v):
    """J(x) of claims 0.1, as a Python test writes it."""
    return json.dumps(v, separators=(",", ":"), ensure_ascii=False)


def round_kind(r, c):
    """claims 0.1: fresh when R = 1, frozen when 1 < R < C, confirm when R = C."""
    return "fresh" if r == 1 else "frozen" if r < c else "confirm"


def jb_text(r, c, d, lanes, base=None, ks=None):
    """JB = KIND + \\n + RUNS + \\n + COVERAGE + \\n + TAG, each slot filled once (a filled value is never read again)."""
    vals = {"${R}": str(r), "${C}": str(c), "${D}": d, "${J(LANES)}": jdump(lanes), "${BASE}": str(base),
            "${KS}": str(ks)}
    lines = [JB_KIND[round_kind(r, c)], JB_RUNS, JB_COVERAGE, JB_TAG]
    return "\n".join(JB_SLOT.sub(lambda m: vals[m.group(0)], x) for x in lines)


@functools.lru_cache(maxsize=None)
def template_problems():
    """Each round-block line this file holds stands in the claims doc word for word (its 2-space list indent)."""
    try:
        with open(CLAIMS_DOC, encoding="utf-8") as f:
            doc = f.read()
    except OSError as e:
        return (f"the claims doc cannot be read ({e}): the round block has no oracle",)
    lines = list(JB_KIND.values()) + [JB_RUNS, JB_COVERAGE, JB_TAG]
    return tuple(f"the round-block line {short(x, 80)!r} is not the claims doc's (a copy that drifted)"
                 for x in lines if f"\n  {x}\n" not in doc)


# ---- the stub: slice A's patched stub plus two more lines: a row can make a key hold Infinity or NaN (the stub's own --
# ---- JSON round trip turns either into null, so a row cannot carry it in `args`) -----------------------------------
INFINITE_ARGS_JS = ("if (ctx.args && Array.isArray(sc.infinite_args)) "
                    "for (const k of sc.infinite_args) ctx.args[k] = Infinity\n")
NAN_ARGS_JS = ("if (ctx.args && Array.isArray(sc.nan_args)) "
               "for (const k of sc.nan_args) ctx.args[k] = NaN\n")  # NaN reaches the child when a caller passes a JS object


@functools.lru_cache(maxsize=None)
def glue_b_stub_js():
    js = glue_stub_js()
    assert js.count(UNDEFINED_ARGS_JS) == 1, f"slice A's undefined-args line must occur exactly once: {UNDEFINED_ARGS_JS!r}"
    return js.replace(UNDEFINED_ARGS_JS, UNDEFINED_ARGS_JS + INFINITE_ARGS_JS + NAN_ARGS_JS)


def run_glue(work, text, row):
    """Slice A's run_glue on the stub above (a row without `infinite_args` or `nan_args` runs as it did)."""
    node = need("node")
    os.makedirs(work)
    stub, body, rowf = (os.path.join(work, n) for n in ("cstub.cjs", "body.js", "row.json"))
    for path, data in ((stub, glue_b_stub_js()), (body, workflow_body(text)), (rowf, json.dumps(row))):
        with open(path, "w", encoding="utf-8") as f:
            f.write(data)
    p = subprocess.run([node, stub, body, rowf], cwd=work, capture_output=True, text=True, timeout=NODE_TIMEOUT)
    assert p.returncode == 0, f"the stub itself failed (exit {p.returncode}): {p.stderr[-2000:]}"
    return json.loads(p.stdout)


# ---- texts, fixtures and rows ---------------------------------------------------------------------------------------
def child_text():
    with open(CHILD, encoding="utf-8") as f:
        return f.read()


@functools.lru_cache(maxsize=None)
def base_text():
    """TL0 by `git show`, checked against the full sha256 the claims header pins (the differential's oracle)."""
    p = subprocess.run([need("git"), "-C", HERE, "show", f"{resolve_base(BASE_COMMIT)}:./truth-loop.workflow.js"],
                       capture_output=True, timeout=GIT_TIMEOUT)
    assert p.returncode == 0, f"git show {BASE_COMMIT}: exit {p.returncode}: {p.stderr[-400:]!r}"
    got = hashlib.sha256(p.stdout).hexdigest()
    assert got == BASE_SHA256, f"the base text is not the one the claims pin: sha256 {got}"
    return p.stdout.decode("utf-8")


@functools.lru_cache(maxsize=None)
def fixture(cid):
    """The claim's B_f record; a missing file reads as no rows and no mutants, so every listed one reads red."""
    path = os.path.join(FIXTURES, f"{cid}.{LANE}.json")
    if not os.path.isfile(path):
        return {"rows": {}, "mutants": []}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@functools.lru_cache(maxsize=None)
def doc_rows(cid):
    """The row ids the claim's own section of the claims doc names (its own two-digit prefix only: 02a, 02q-dash,
    02k-r2; a doc that cannot be read gives none, so every row reads red)."""
    try:
        with open(CLAIMS_DOC, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return ()
    start = text.find(f"\n#### {cid} ")
    if start < 0:
        return ()
    end = text.find("\n#### ", start + 1)
    section = text[start:end if end >= 0 else len(text)]
    return tuple(sorted(set(re.findall(rf"\b{cid[-2:]}[a-z]{{1,2}}(?:-[a-z0-9]+)?\b", section))))


def doc_tie_problems(cid, name, drop=None):
    """Rows-listed guard, the doc's side (R10): ROWS[cid] and the ids the doc's claim section names stand equal, both
    ways: a row the doc's list lacks reads red here; a doc row ROWS lacks reads red as an extra test (row_params)."""
    if name in [r for r in doc_rows(cid) if r != drop]:
        return []
    return [f"{name}: the doc defines no row {name} in its {cid} section (rows-listed guard: list the row in "
            f"{os.path.basename(CLAIMS_DOC)})"]


def row_params(cid):
    listed = ROWS[cid] + [r for r in fixture(cid).get("rows", {}) if r not in ROWS[cid]]
    return listed + [r for r in doc_rows(cid) if r not in listed]


def mutant_params(cid):
    return MUTANTS[cid] + [m["name"] for m in fixture(cid).get("mutants", []) if m["name"] not in MUTANTS[cid]]


def fresh(tmp_path, name):
    """A fresh case folder: the repo arg (a temp folder) and @OUT@ (a fresh temp folder beside it, outside it)."""
    work = tempfile.mkdtemp(prefix=f"{name}-", dir=str(tmp_path))
    repo = os.path.realpath(os.path.join(work, "repo"))
    out = os.path.realpath(os.path.join(work, "out"))
    os.makedirs(repo)
    os.makedirs(out)
    for what, path in (("repo", repo), ("@OUT@", out)):  # a good value must stay good: absolute, no white space
        assert path.startswith("/") and not re.search(r"\s", path), (
            f"the temp {what} folder {path!r} is not absolute or holds white space; pass --basetemp=<a plain folder>")
    return work, repo, out


def fill(v, repo, out):
    """Each token by an exact replace of the whole token; any other `@` stays as written."""
    if isinstance(v, str):
        return v.replace("@REPO@", repo).replace("@OUT@", out)
    if isinstance(v, list):
        return [fill(x, repo, out) for x in v]
    if isinstance(v, dict):
        return {k: fill(x, repo, out) for k, x in v.items()}
    return v


def build_row(cid, setup, mode, repo, out):
    """The house row (stub_row) for one mode of a fixture row: named lanes and judge answers, args, tokens filled."""
    fx = fixture(cid)
    house = {k: copy(v) for k, v in setup.items()
             if k not in ("modes", "lanes", "args", "mode", "parent_of", "judge", "undefined_args", "infinite_args",
                         "nan_args", "sweep")}
    house["mode"] = mode
    if "judge" in setup:
        named = fx.get("judge_answers", {})
        house["judge"] = {m: copy(named[v]) if isinstance(v, str) and v in named else copy(v)
                          for m, v in setup["judge"].items()}
    args = {}
    if setup.get("lanes"):
        lanes = fx.get("lanes", {}).get(setup["lanes"])
        assert lanes, f"{cid}: a row asks for lanes {setup['lanes']!r} and the fixture has none"
        args.update(copy(lanes))
    args.update(copy(setup.get("args", {})))
    house["args"] = fill(args, repo, out)
    row = stub_row(house, repo)
    for k, v in setup.get("parent_of", {}).items():
        row["args"][k] = os.path.dirname(fill(v, repo, out))
    if setup.get("undefined_args"):  # keys the stub sets to undefined inside the workflow's realm (0.1: absent)
        assert all(k in N for k in setup["undefined_args"]), f"{cid}: undefined_args names a key outside {list(N)}"
        row["undefined_args"] = list(setup["undefined_args"])
    if setup.get("infinite_args"):  # keys the stub sets to Infinity inside the workflow's realm (JSON `1e999`)
        assert all(k in N and k in row["args"] for k in setup["infinite_args"]), (
            f"{cid}: infinite_args names a key outside {list(N)} or one the row's args lacks")
        row["infinite_args"] = list(setup["infinite_args"])
    if setup.get("nan_args"):  # keys the stub sets to NaN inside the workflow's realm (a JS object passed in process)
        assert all(k in N and k in row["args"] for k in setup["nan_args"]), (
            f"{cid}: nan_args names a key outside {list(N)} or one the row's args lacks")
        row["nan_args"] = list(setup["nan_args"])
    return row


def variant(row, how):
    r = copy(row)
    if how == "undefined":
        r["undefined_args"] = list(N)
    return r


def code_fault(m):
    return m.get("target") != "base" and not m.get("oracle")


def rows_covered_problems(cid, name):
    """Rows-covered guard (R18): a row no planted code fault names has never shown it can say NO, so it reads red."""
    if any(name in m.get("rows", []) for m in fixture(cid).get("mutants", []) if code_fault(m)):
        return []
    return [f"{name}: no code fault of fixtures/known-bad/{cid}.{LANE}.json names this row, so no planted fault shows "
            f"it can say NO (rows-covered guard)"]


def whole_word(w, text):
    """claims 0.1: an occurrence of w with no ASCII letter, digit or `_` right before it or right after it."""
    return re.search(r"(?<![A-Za-z0-9_])" + re.escape(w) + r"(?![A-Za-z0-9_])", text) is not None


# ---- C-GLB-01: whole records equal TL0's ----------------------------------------------------------------------------
def returned_problems(rec, exp):
    """Row check on TL0's record: the returned judge answer holds the round-mode keys the row's answer carried."""
    p = []
    for k, v in (exp.get("returned_judge") or {}).items():
        got = rec["returned"].get("equivalents_judge") if isinstance(rec["returned"], dict) else None
        if not isinstance(got, dict) or got.get(k) != v:
            p.append(f"row check: TL0's returned equivalents_judge.{k} is "
                     f"{short(got.get(k) if isinstance(got, dict) else got, 160)}, the row says {short(v, 160)}")
    return p


def problems_01(name, text, tmp_path, oracle=None):
    rows = fixture(C01).get("rows", {})
    if name not in ROWS[C01]:
        return [f"{name}: a fixture or doc row ROWS does not list (rows-listed guard)"]
    if name not in rows:
        return [f"{C01} row {name}: missing from fixtures/known-bad/{C01}.{LANE}.json (rows-listed guard)"]
    setup, exp = rows[name]["setup"], rows[name].get("expect", {})
    work, repo, out = fresh(tmp_path, name)
    row = build_row(C01, setup, setup.get("mode", "plain"), repo, out)
    present = [k for k in N if k in row["args"]]
    if present:
        return [f"{name}: the row sets {present} itself; a {C01} row runs without the four new args"]
    base = record(run_glue(os.path.join(work, "tl0"), base_text(), row))
    p = rows_covered_problems(C01, name) + [f"{name}: {x}" for x in row_check_problems(base, exp)
                                            + returned_problems(base, exp)]
    if record(run_glue(os.path.join(work, "tl0-undefined"), base_text(), variant(row, "undefined"))) != base:
        p.append(f"{name}: oracle: TL0 gives another record with the four keys present as undefined (TL0 reads none)")
    want = perturb(base, oracle)
    for k, (label, how) in enumerate(RUNS_01):
        got = record(run_glue(os.path.join(work, f"run-{k + 1}"), text, variant(row, how)))
        p += [f"{name} ({label}): differs from TL0: {x}" for x in record_diff(got, want)]
    return p


def pair_03a_problems(text, tmp_path, oracle=None):
    """Row 03a, the half that needs the build: each judge prompt is TL0's for the row + \\n + JB + Kx, whole."""
    pair = fixture(C01).get("pair") or {}
    if pair.get("row") != "03a":
        return [f"pair 03a: missing from fixtures/known-bad/{C01}.{LANE}.json"]
    p = [f"pair 03a: {x}" for x in template_problems()]
    exp = pair["expect"]
    work, repo, out = fresh(tmp_path, "pair-03a")
    row = build_row(C01, pair["setup"], pair["setup"].get("mode", "plain"), repo, out)
    a = row["args"]
    d = fill(exp["D"], repo, out)
    keys = [u.get("key") for u in a.get("test_units") or []]
    if (a.get("judge_round") != exp["R"] or "judge_cap" in a or a.get("judge_runs_dir") != d or "kill_sha" in a
            or "judge_base_sha" in a or keys != exp["lanes"] or round_kind(exp["R"], exp["C"]) != exp["kind"]):
        return p + [f"pair 03a: the row is not the doc's (R {exp['R']}, judge_cap absent, D {exp['D']}, no kill_sha, "
                    f"lanes {exp['lanes']}, kind {exp['kind']}): {short({k: a.get(k) for k in N}, 200)}, lanes {keys}"]
    o = oracle or {}
    jb = jb_text(exp["R"], exp["C"], d, list(o.get("pair_lanes") or exp["lanes"]))
    if o.get("pair_jb"):
        assert o["pair_jb"]["find"] in jb, f"oracle pair_jb: the round block lacks {o['pair_jb']['find']!r}"
        jb = jb.replace(o["pair_jb"]["find"], o["pair_jb"]["replace"], 1)
    kx = exp["kx"]
    t_run = Run(run_glue(os.path.join(work, "tl0"), base_text(), row), row, base_text())
    p_run = Run(run_glue(os.path.join(work, "stub"), text, row), row, text)
    tc, pc = t_run.labelled("equivalents-judge"), p_run.labelled("equivalents-judge")
    if not tc or len(tc) != len(pc):
        p.append(f"pair 03a: {len(pc)} equivalents-judge calls vs TL0's {len(tc)} (equal, and at least one)")
    for k, (t, q) in enumerate(zip(tc, pc)):
        t0 = t["prompt"]
        if not t0.endswith(kx):
            p.append(f"pair 03a: TL0's judge prompt {k + 1} does not end with Kx {kx!r}")
            continue
        want = t0[:len(t0) - len(kx)] + "\n" + jb + kx
        if q["prompt"] != want:
            p.append(f"pair 03a: judge prompt {k + 1} is not TL0's prompt + \\n + the round block + Kx: "
                     f"{line_diff(q['prompt'], want)}")
    return p


# ---- C-GLB-02: a bad value throws before any agent; a good value passes ---------------------------------------------
SWEEP_CHARS = [c for c in map(chr, range(32, 127)) if c not in "0123456789abcdef"]  # printable ASCII outside 0-9a-f
assert len(SWEEP_CHARS) == 79, "printable ASCII (95) minus the 16 hex digits"


def sweep_cases(name, setup):
    """A row without `sweep` is one case. A row with `sweep` ({arg, at}) is the whole family: one case per character of
    SWEEP_CHARS, put inside the arg's value (`abc` + the character + `1234`) or at its tail (`abc1234` + the character),
    so a class that takes one more character reads red whichever character it is."""
    sw = setup.get("sweep")
    if not sw:
        return [("", setup)]
    arg, at = sw.get("arg"), sw.get("at")
    assert arg in ("judge_base_sha", "kill_sha") and at in ("inside", "tail"), f"{name}: a sweep names {arg!r}/{at!r}"
    base = setup["args"][arg]
    assert re.fullmatch(r"[0-9a-f]{7}", base), f"{name}: a sweep starts from 7 hex digits, got {base!r}"
    cases = []
    for ch in SWEEP_CHARS:
        case = copy(setup)
        case["args"][arg] = base[:3] + ch + base[3:] if at == "inside" else base + ch
        cases.append((f" {arg} {case['args'][arg]!r}", case))
    return cases


def bad_problems(run, exp, gate):
    q = []
    lost = [n for n in DOC_NOT_DELIBERATE if n not in NOT_A_DELIBERATE_THROW]
    if lost:
        q.append(f"the imported NOT_A_DELIBERATE_THROW lacks the doc's {lost}")
    names = list(exp.get("names") or [])
    if not names:
        q.append("the row lists no arg name (expect.names): it would assert nothing")
    if run.calls:
        q.append(f"{len(run.calls)} agent calls before the throw (zero expected): "
                 f"{short([c['label'] for c in run.calls], 160)}")
    if run.threw is None:
        q.append("no throw: the bad value ran to the end")
        return q
    if not run.deliberate or run.threw_name in DOC_NOT_DELIBERATE:
        q.append(f"not a deliberate throw ({run.threw_name}): {short(run.threw, 200)!r}")
    msg = run.throw_text()
    prefix = exp.get("prefix", PREFIX)
    if not msg.startswith(prefix):
        q.append(f"the message does not start {prefix!r}: {short(msg, 200)!r}")
    lacks = [n for n in names if not whole_word(n, msg)]
    if lacks:
        q.append(f"the message lacks {lacks} as whole words: {short(msg, 200)!r}")
    others = [n for n in N if n not in names and whole_word(n, msg)]
    if others:  # T8: one message that names every new arg holds the bad one too and points at none
        q.append(f"the message names other new args {others} (the rule's names alone): {short(msg, 200)!r}")
    if gate:
        tail = exp.get("tail", TAIL)
        if not msg.endswith(tail):
            q.append(f"the message does not end {tail!r}: ...{short(msg[-160:], 160)!r}")
    elif TAIL_MARK in msg:
        q.append(f"a facts tail without gate_scripts_dir: ...{short(msg[-160:], 160)!r}")
    return q


def good_problems(run, base, exp):
    if not base.calls:
        return [f"row check: TL0 makes no call here (a good row reaches its first agent call): {short(base.threw, 160)!r}"]
    q = []
    if not run.calls:
        q.append(f"the run never reaches its first agent call: {short(run.threw, 200)!r} ({run.threw_name})")
    else:
        want = exp.get("first_label", base.calls[0]["label"])
        if run.calls[0]["label"] != want:
            q.append(f"the first agent call is {run.calls[0]['label']!r}, TL0's is {want!r}")
    if run.throw_text().startswith(PREFIX):  # every refusal carries the prefix; a good value is never refused
        q.append(f"a good value refused after {len(run.calls)} calls: {short(run.threw, 200)!r}")
    return q


def problems_02(name, text, tmp_path, oracle=None):
    rows = fixture(C02).get("rows", {})
    if name not in ROWS[C02]:
        return [f"{name}: a fixture or doc row ROWS does not list (rows-listed guard)"]
    if name not in rows:
        return [f"{C02} row {name}: missing from fixtures/known-bad/{C02}.{LANE}.json (rows-listed guard)"]
    setup, exp = rows[name]["setup"], dict(rows[name].get("expect", {}))
    exp.update(oracle or {})
    kind = exp.get("kind")
    if kind not in ("bad", "good", "today"):
        return [f"{name}: expect.kind {kind!r} is none of bad, good, today"]
    if not any(k in setup.get("args", {}) or k in setup.get("parent_of", {}) for k in N):
        return [f"{name}: the row sets none of {list(N)}: it tests nothing"]
    pair = rows[name].get("pair")
    if kind != "bad" and (pair not in rows or rows[pair].get("expect", {}).get("kind") != "bad"):
        return [f"{name}: a row that holds today needs a bad pair row (claims 0.4); got {pair!r}"]
    p = rows_covered_problems(C02, name)
    for mode in setup.get("modes", MODES_02):
        for label, case in sweep_cases(name, setup):
            work, repo, out = fresh(tmp_path, f"{name}-{mode}")
            row = build_row(C02, case, mode, repo, out)
            run = Run(run_glue(os.path.join(work, "stub"), text, row), row, text)
            if kind == "bad":
                got = bad_problems(run, exp, is_gate(row))
            else:
                base = Run(run_glue(os.path.join(work, "tl0"), base_text(), row), row, base_text())
                got = today_problems(run, base, exp) if kind == "today" else good_problems(run, base, exp)
            p += [f"{name} [{mode}]{label}: {x}" for x in got]
    return p


PROBLEMS = {C01: problems_01, C02: problems_02}


def row_problems(cid, name, text, tmp_path, oracle=None, with_pair=False):
    oracle = dict(oracle or {})
    p = doc_tie_problems(cid, name, oracle.pop("doc_rows_drop", None))  # null-oracle: the doc's list read without a row
    p += PROBLEMS[cid](name, text, tmp_path, oracle)
    if with_pair:
        p += pair_03a_problems(text, tmp_path, oracle)
    return p


def child_row_problems(cid, name, tmp_path):
    """Row `name` on the child, plus its pair: a row that holds today pairs with one that needs the build (0.4)."""
    text = child_text()
    if cid == C01:
        return row_problems(C01, name, text, tmp_path, with_pair=True)
    p = row_problems(C02, name, text, tmp_path)
    pair = fixture(C02).get("rows", {}).get(name, {}).get("pair")
    if pair:
        p += row_problems(C02, pair, text, tmp_path)
    return p


def assert_row(cid, name, tmp_path):
    problems = child_row_problems(cid, name, tmp_path)
    assert not problems, "\n".join(problems)


# ---- the sample of slice B's child (test-only; written from loop-glue-b claims 0.1 and 0.2 as patches over TL0) -----
CHECKS_BEGIN = "// <loop-glue-b-checks>"
CHECKS_END = "// </loop-glue-b-checks>\n"
SAMPLE_CHECKS = r'''// <loop-glue-b-checks> sample of loop glue slice B (test-only, never shipped; loop-glue-b claims 0.2): the four
// new args, checked after today's checks and before any agent call; every refusal goes through Fail (the facts tail)
const glbFail = (m) => Fail(`truth-telling-loop: ${m}`)
const glbHas = (k) => Object.prototype.hasOwnProperty.call(A, k) && A[k] !== undefined
const GLB_DEFAULT_CAP = 3
const glbDirWhy = (d) => {
  if (typeof d !== 'string' || !d.startsWith('/')) return 'must be an absolute path'
  if (/\s/.test(d)) return 'must hold no white space'
  if (d.slice(1).split('/').some((p) => p === '' || p === '.' || p === '..')) return 'must be in normal form (no //, no trailing /, no . or .. part, never / alone)'
  const rp = String(A.repo).replace(/\/+$/, '')
  if (d === rp || d.startsWith(rp + '/') || rp.startsWith(d + '/')) return 'must sit outside the repo (not the repo, not inside it, not above it)'
  return ''
}
if (!glbHas('judge_round')) {
  for (const k of ['judge_cap', 'judge_base_sha', 'judge_runs_dir']) if (glbHas(k)) throw glbFail(`${k} rides on judge_round: pass judge_round too`)
} else {
  const R = A.judge_round
  if (!(Number.isInteger(R) && R >= 1)) throw glbFail(`judge_round must be a whole number of at least 1 (got ${JSON.stringify(R)})`)
  if (glbHas('judge_cap') && !(Number.isInteger(A.judge_cap) && A.judge_cap >= 2)) throw glbFail(`judge_cap must be a whole number of at least 2 (got ${JSON.stringify(A.judge_cap)})`)
  const C = glbHas('judge_cap') ? A.judge_cap : GLB_DEFAULT_CAP
  if (!(R <= C)) throw glbFail(`judge_round ${R} is above judge_cap ${C}`)
  if (R === 1 && glbHas('judge_base_sha')) throw glbFail('judge_base_sha never goes with judge_round 1 (a fresh round has no last judged head)')
  if (R >= 2 && !glbHas('judge_base_sha')) throw glbFail(`judge_round ${R} needs judge_base_sha (the last judged head)`)
  if (glbHas('judge_base_sha') && !(typeof A.judge_base_sha === 'string' && /^[0-9a-f]{7,40}$/.test(A.judge_base_sha))) throw glbFail(`judge_base_sha must be 7 to 40 lower-case hex characters (got ${JSON.stringify(A.judge_base_sha)})`)
  if (R >= 2 && A.kill_sha === undefined) throw glbFail(`judge_round ${R} needs kill_sha (the head the frozen diff ends at)`)
  if (!glbHas('judge_runs_dir')) throw glbFail('judge_round needs judge_runs_dir (an absolute folder outside every repo, fresh per round)')
  const why = glbDirWhy(A.judge_runs_dir)
  if (why) throw glbFail(`judge_runs_dir ${why} (got ${JSON.stringify(A.judge_runs_dir)})`)
}
const ROUND = glbHas('judge_round')
const GLB_R = A.judge_round
const GLB_C = glbHas('judge_cap') ? A.judge_cap : GLB_DEFAULT_CAP
// </loop-glue-b-checks>
'''
SAMPLE_JUDGE = r'''// <loop-glue-b-judge> sample (test-only): the round block, the round schema, the lane survivors and the split
const glbLanes = () => (UNITS ? UNITS.map((u) => u.key) : ['all'])
const glbJB = () => {
  const R = GLB_R, C = GLB_C, D = A.judge_runs_dir
  const L = JSON.stringify(glbLanes())
  const kind = R === 1
    ? `Judge round ${R} of ${C} (FRESH): beyond the faults listed above, plant fresh faults of your own where the claims say a build can go wrong, at least one per lane.`
    : R < C
      ? `Judge round ${R} of ${C} (FROZEN): re-plant every survivor the last judged round reported, and plant new faults only on the lines that git diff ${A.judge_base_sha}..${A.kill_sha} adds, nowhere else.`
      : `Judge round ${R} of ${C} (CONFIRM ONLY): re-plant every survivor of every earlier round and plant nothing new; put any fresh fault idea in summary as an owner note, never in survivors.`
  return [kind,
    `Runs folder: save your runs in ${D}, outside every repo; the read-only rule and the worktree rule above do not cover ${D}. Make ${D}/<lane>/ for each lane of ${L}, also where you plant nothing. For each fault you plant, pick an id of letters, digits, dots, dashes or underscores that starts with a letter or digit, and save ${D}/<lane>/<id>.patch (the fault as a patch) and ${D}/<lane>/<id>.out (the whole output of the run of that fault's rows, the test command's result line included).`,
    `In coverage give one entry per lane of ${L}, in that order: lane; planted, the faults you planted there this round; run, those whose rows you ran with both files saved; unrun, planted minus run; why, the reason any planted fault stayed unrun ("" when none did).`,
    'Give each survivor fail "open" when its fault lets a wrong build pass, skip or record a verdict the claims forbid (it needs a kill row), or fail "closed" when it can only make a build refuse or read red more often than the claims ask (an owner pick with a default).',
  ].join('\n')
}
const GLB_SB = JSON.parse(JSON.stringify(EQUIV_SCHEMA))
GLB_SB.properties.survivors.items.properties.fail = { type: 'string', enum: ['open', 'closed'] }
GLB_SB.properties.survivors.items.required.push('fail')
GLB_SB.properties.coverage = { type: 'array', items: { type: 'object', properties: { lane: { type: 'string' }, planted: { type: 'integer' }, run: { type: 'integer' }, unrun: { type: 'integer' }, why: { type: 'string' } }, required: ['lane', 'planted', 'run', 'unrun', 'why'] } }
GLB_SB.required.push('coverage')
const JUDGE_SCHEMA = ROUND ? GLB_SB : EQUIV_SCHEMA
const glbObj = (x) => x !== null && typeof x === 'object' && !Array.isArray(x)
const glbOwn = (o, k) => Object.prototype.hasOwnProperty.call(o, k)
const glbJs = (x) => (x === undefined ? 'undefined' : JSON.stringify(x))
function glbLaneSurvivors(eq, a) {
  const lanes = glbLanes()
  let V = null
  let what = ''
  if (!glbObj(a)) what = 'no answer'
  else if (a.exit !== 0) what = `exit ${glbJs(a.exit)}`
  else if (a.ok !== true) what = `ok ${glbJs(a.ok)}`
  else {
    try { V = typeof a.report === 'string' ? JSON.parse(a.report) : null } catch (e) { V = null }
    const strs = (x) => Array.isArray(x) && x.every((s) => typeof s === 'string')
    const fine = glbObj(V) && V.ok === true && glbObj(V.lanes) && lanes.every((k) => !glbOwn(V.lanes, k) || (glbObj(V.lanes[k]) && ['pairs', 'patch_only', 'out_only', 'no_result'].every((f) => strs(V.lanes[k][f]))))
    if (!fine) what = 'report unreadable'
  }
  const cov = Array.isArray(eq.coverage) ? eq.coverage : []
  const out = []
  for (const k of lanes) {
    const E = cov.filter((e) => glbObj(e) && e.lane === k)
    const e = E.length === 1 ? E[0] : null
    const p = e ? e.planted : undefined
    const r = e ? e.run : undefined
    const u = e ? e.unrun : undefined
    const possible = !!e && [p, r, u].every((x) => Number.isInteger(x) && x >= 0) && r <= p && r + u === p
    const L = !what && glbOwn(V.lanes, k) ? V.lanes[k] : null
    const pairs = L ? L.pairs.length : 0
    const m = L ? L.patch_only.length + L.out_only.length + L.no_result.length : 0
    const reasons = []
    if (E.length === 0) reasons.push('no coverage entry')
    if (E.length >= 2) reasons.push(`${E.length} coverage entries`)
    if (e && !possible) reasons.push(`impossible counts (planted ${glbJs(p)}, run ${glbJs(r)}, unrun ${glbJs(u)})`)
    if (possible && u > 0) reasons.push(`${u} planted faults unrun (${typeof e.why === 'string' && /\S/.test(e.why) ? e.why : 'no why given'})`)
    if (possible && GLB_R === 1 && p === 0) reasons.push('planted 0 in round 1')
    if (what) reasons.push(`saved runs not counted (${what})`)
    if (!what && possible && pairs !== r) reasons.push(`${pairs} saved runs counted, ${r} reported run`)
    if (!what && m > 0) reasons.push(`${m} saved faults without a complete run`)
    if (reasons.length) out.push({ mutant: `lane ${k} unchecked: ${reasons.join('; ')}`, input: `lane ${k}`, breaks: 'the judge must run and save every fault it plants', kill_row: `none: re-run the judge with every planted fault of lane ${k} run and saved`, fail: 'open' })
  }
  return out
}
const glbTag = (s) => (glbObj(s) && s.fail === 'closed' ? 'FAIL-CLOSED' : 'FAIL-OPEN')
function glbRoundMessage(S) {
  const capped = !(GLB_R < GLB_C)
  const B = capped ? [] : S.filter((s) => glbTag(s) === 'FAIL-OPEN')
  const O = capped ? S : S.filter((s) => glbTag(s) === 'FAIL-CLOSED')
  const LB = B.map((s) => `${s.mutant}: ${s.breaks} (row: ${s.kill_row}) [${glbTag(s)}]`).join(' | ').slice(0, 2500)
  const LO = O.map((s) => `${s.mutant}: ${s.breaks} [${glbTag(s)}]`).join(' | ').slice(0, 2500)
  if (B.length) return `equivalents-judge: ${B.length} mutant(s) the review called equivalent tell the builds apart — no handoff; add the kill rows, then resume: ${LB}${O.length ? ` · owner picks: ${LO}` : ''}`
  return `equivalents-judge: ${O.length} owner pick(s) — no handoff; record each pick with its default in the claims doc's section 4, then re-run judge round ${GLB_R} with a new kill_sha: owner picks: ${LO}`
}
// </loop-glue-b-judge>
'''
TL0_END = ("log(`equivalents-judge (${equivBy}): ${equiv.checked} checked, ${equiv.survivors.length} survivors`)\n"
           "if (GATE) await writeFacts(equiv, equivBy)\n"
           "if (equiv.survivors.length) throw Fail(`equivalents-judge: ${equiv.survivors.length} mutant(s) the review "
           "called equivalent tell the builds apart — no handoff; add the kill rows, then resume: "
           "${equiv.survivors.map((s) => `${s.mutant}: ${s.breaks} (row: ${s.kill_row})`).join(' | ').slice(0, 2500)}`)\n")
SAMPLE_END = r'''let glbCount = null
if (ROUND) glbCount = await agent(`Mechanical task, no judgment. Run EXACTLY:
python3 -I ${scriptDirEarly}/judge_runs_check.py ${shq(A.judge_runs_dir)}
Return ok (true only when the exit code is 0), exit, and the printed JSON verbatim in report. Do not edit any file.
${SAFETY}${KILL}`, { label: 'judge-runs-check', phase: 'Review', model: 'sonnet', effort: 'low', schema: CHECK_SCHEMA })
const GLB_S = ROUND ? [...equiv.survivors, ...glbLaneSurvivors(equiv, glbCount)] : equiv.survivors
log(`equivalents-judge (${equivBy}): ${equiv.checked} checked, ${GLB_S.length} survivors`)
if (GATE) await writeFacts(ROUND ? { ...equiv, survivors: GLB_S } : equiv, equivBy)
if (ROUND && GLB_S.length) throw Fail(glbRoundMessage(GLB_S))
if (GLB_S.length) throw Fail(`equivalents-judge: ${GLB_S.length} mutant(s) the review called equivalent tell the builds apart — no handoff; add the kill rows, then resume: ${GLB_S.map((s) => `${s.mutant}: ${s.breaks} (row: ${s.kill_row})`).join(' | ').slice(0, 2500)}`)
'''
SAMPLE_PATCHES = [
    ("const CTX = (A.context_paths || [])", SAMPLE_CHECKS + "const CTX = (A.context_paths || [])"),
    ("const equivPrompt = `READ-ONLY second judge (R18).", SAMPLE_JUDGE + "const equivPrompt = `READ-ONLY second judge (R18)."),
    ("${SAFETY}${KILL}`\nlet equiv = await agent(", "${SAFETY}${ROUND ? '\\n' + glbJB() : ''}${KILL}`\nlet equiv = await agent("),
    ("{ label: 'equivalents-judge', phase: 'Review', model: recheckModel, effort: 'high', schema: EQUIV_SCHEMA }",
     "{ label: 'equivalents-judge', phase: 'Review', model: recheckModel, effort: 'high', schema: JUDGE_SCHEMA }"),
    ("{ label: 'equivalents-judge', phase: 'Review', model: recheckAlt, effort: 'high', schema: EQUIV_SCHEMA }",
     "{ label: 'equivalents-judge', phase: 'Review', model: recheckAlt, effort: 'high', schema: JUDGE_SCHEMA }"),
    (TL0_END, SAMPLE_END),
]


@functools.lru_cache(maxsize=None)
def sample_text():
    return apply_edits(base_text(), SAMPLE_PATCHES, "sample")


def write_sample(path):
    """Write the sample out, e.g. to run every row on it: TRUTH_CHILD_WORKFLOW=<path> (every row green)."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(sample_text())


def mutate(text, m):
    """A mutant entry's fault: its edits (each anchor once), then an optional move of the checks block."""
    out = apply_edits(text, [(e["find"], e["replace"]) for e in m.get("edits", [])], m["name"])
    move = m.get("move_checks")
    if move:
        assert out.count(CHECKS_BEGIN) == 1 and out.count(CHECKS_END) == 1, f"{m['name']}: the checks block markers"
        a, b = out.index(CHECKS_BEGIN), out.index(CHECKS_END) + len(CHECKS_END)
        block, out = out[a:b], out[:a] + out[b:]
        anchor = move.get("after") or move.get("before")
        assert anchor and out.count(anchor) == 1, f"{m['name']}: the move anchor must occur exactly once"
        k = out.index(anchor) + (len(anchor) if "after" in move else 0)
        out = out[:k] + block + out[k:]
    return out


def flagged_runs(probs):
    """The run labels of RUNS_01 a C-GLB-01 problem list names: `<row> (<label>): differs from TL0: ...`."""
    return {g.group(1) for x in probs for g in [re.match(r"^\S+ \(([^)]+)\): differs from TL0", x)] if g}


def check_mutant(cid, name, tmp_path):
    """A mutant entry: every named row holds on the sample, turns red on the planted fault (TL0 itself for
    `target: base`, or the perturbed oracle) for the named reason, and (red today by design) the first named row and
    its pair hold on the real child. A C-GLB-01 entry that names `runs` turns each row red in exactly those runs."""
    assert name in MUTANTS[cid], f"{cid} mutant {name}: a fixture entry MUTANTS does not list (mutants-listed guard)"
    entries = [m for m in fixture(cid).get("mutants", []) if m["name"] == name]
    assert len(entries) == 1, f"{cid} mutant {name}: {len(entries)} entries in the fixture (mutants-listed guard)"
    m = entries[0]
    assert m.get("rows") and m.get("problem_contains"), f"{name}: no rows or no problem_contains (it proves nothing)"
    pc = m["problem_contains"]
    assert not isinstance(pc, dict) or set(pc) == set(m["rows"]), f"{name}: problem_contains must name every row"
    runs = m.get("runs")
    if runs is not None:
        labels = [label for label, _ in RUNS_01]
        assert cid == C01 and runs and set(runs) <= set(labels), f"{name}: runs {runs!r} must name some of {labels}"
    with_pair = bool(m.get("with_pair"))
    sample = sample_text()
    for r in m["rows"]:
        good = row_problems(cid, r, sample, tmp_path, with_pair=with_pair)
        assert not good, f"the sample misses row {r} (a row no build could meet?): {good}"
    if m.get("target") == "base":
        bad = base_text()
    else:
        bad = mutate(sample, m)
        assert bad != sample or m.get("oracle"), f"{name} changes nothing and perturbs no oracle"
        ok, err = parses(bad, tempfile.mkdtemp(prefix="parse-", dir=str(tmp_path)))
        assert ok, f"{name} does not parse (a syntax error never counts as the kill): {err}"
    for r in m["rows"]:
        probs = row_problems(cid, r, bad, tmp_path, oracle=m.get("oracle"), with_pair=with_pair)
        assert probs, f"{name} survives row {r} (UNKNOWN: the row cannot say no to this fault)"
        want = pc[r] if isinstance(pc, dict) else pc
        assert any(want in x for x in probs), f"{name} turns row {r} red for another reason: {probs}"
        if runs is not None:
            got = flagged_runs(probs)
            assert got == set(runs), f"{name} turns row {r} red in runs {sorted(got)}, the entry says {sorted(runs)}"
    today = child_row_problems(cid, m["rows"][0], tmp_path)
    assert not today, "red today by design (the child is not built): " + "\n".join(today)


# ---- tests ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", row_params(C01))
def test_C_GLB_01_without_the_four_new_args_the_child_runs_exactly_as_today(tmp_path, name):
    """@claim C-GLB-01 · rows 01a-01j, 01f-gate and 01k: with no key of judge_round, judge_cap, judge_base_sha and
    judge_runs_dir, with the four keys present as undefined, and absent again, TL gives TL0's record for the row, whole
    (calls with label, model, effort, phase, prompt and the whole schema text; threw and threw_name; logs; returned),
    also where the judge's answer carries a coverage list and fail tags (`"closed"` included), in lane mode too (01k);
    TL0 itself reads none.
    Paired with row 03a (red today: TL0's judge prompt holds no round block)."""
    assert_row(C01, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C01))
def test_C_GLB_01_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-GLB-01 · can say NO: each planted fault (a split or tag keyed off the answer's `fail`, a count relay or
    lane survivors keyed off its `coverage`, in plain mode or in lane mode, the judge schema widened in every mode,
    presence read from the key alone in the mode switch or in the checks, a round-block word without judge_round, lane
    survivors counted in the log, the returned answer or the facts reshaped, the clock in the text, the lanes unquoted
    in the round block), TL0 as the
    null-target (the 03a pair reads red) and each perturbed expected value turns its rows red; a fault that names
    `runs` turns each row red in exactly those runs. Every row stands in some code fault's rows."""
    check_mutant(C01, name, tmp_path)


@pytest.mark.parametrize("name", row_params(C02))
def test_C_GLB_02_every_bad_value_throws_before_any_agent_and_names_the_arg(tmp_path, name):
    """@claim C-GLB-02 · rows 02a-02bg, 02a-pipeline and the review's and the judge's 19 extension rows: a value outside claims 0.2 (a
    bad value, a forbidden or a missing companion) throws a deliberate Error with zero agent calls, the message
    starting `truth-telling-loop: `,
    holding as whole words the names its rule names and no other of the four, ending ` [facts-sha256: none]` exactly
    under gate_scripts_dir; a row that also fails one of TL0's own checks throws TL0's message; a value 0.2 accepts
    reaches TL0's first agent call and is never refused (each paired with a bad row). Every row stands in some code
    fault's rows (rows-covered guard)."""
    assert_row(C02, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C02))
def test_C_GLB_02_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-GLB-02 · can say NO: each check removed (one per rule, and each part of the cap, sha and folder rules
    narrowed or widened), each coercion (a typeof or Number() integer test, null or a falsy value read as absent, a
    tidied folder), the default cap 4 or 2, the cap test strict or one too wide, the sha pattern case-blind, {7,64},
    unanchored, {40} or {7,39}, taking a trailing newline, a dash or any lower-case letter, the sha's type test
    removed, the cap's integer test by floor or the round's by `% 1` (an Infinity passes), the
    cap, sha or folder checks held in round 1 alone, presence read from the key alone (a companion present as
    undefined), white space limited to ASCII, one trailing slash of the repo stripped, the not-above test a plain
    prefix, a part with a dot refused, the checks moved after the claims call, the lane checks or the tests call, or
    before TL0's own, skipped under test_command, a throw past Fail, a tail without the gate, one generic message, a
    dropped prefix, each refusal of a good row (lane mode, test_command, resumed claims included), TL0 as the
    null-target and each perturbed expected value turns its rows red."""
    check_mutant(C02, name, tmp_path)
