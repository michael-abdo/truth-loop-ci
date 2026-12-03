"""Loop glue, lane `child-files`: claims C-GLUE-06 and C-GLUE-07 of docs/specs/loop-glue-claims.md.

TL = truth-loop.workflow.js beside this file (TRUTH_CHILD_WORKFLOW=<path to a scratch copy> points every test at another
text, the house pattern). Its new arg units_regression_files = S: each listed file leaves the test files TL hands to the
three claims_check calls (C-GLUE-06) and the handoff's test files and derived run command (C-GLUE-07), while a given
test_command, the lanes and the returned lists stay today's. Where the filter empties a list, the run stops instead:
06g (the tests answer's list: the child's existing no-file throw before any claims check) and 06h (the review's final
list while the first check kept a file: a deliberate throw before the first claims-check-final call, so no check and
no handoff runs with no --tests, which claims_check.py requires).

Runtime: the C-stub of test_truth_child_changes.py (claims 0.3), imported, never copied: run_child() runs a temp copy of
a workflow text under node in a fresh vm context whose globals form the Workflow script API (clock and random throw);
agent() answers by label from the row (stub_row), lane labels schema-filled. Rows come from
fixtures/known-bad/C-GLUE-06.child-files.json and C-GLUE-07.child-files.json: the doc's rows with their expected values,
plus extension rows with a `-` suffix (06b-repeats, 06b-fallback, 06c-short, 06d-review, 06d-prefixes, 06e-dot,
07a-pipe, 07c-repeats, 07c-abs, 07c-prefixes, 07e-fallback, 07c-dot, 07c-slash, 07c-fallback (06e-slash too): repeats, the fallback list, the other direction of
a near name, an absolute entry of the review's list, the repo and claims-worktree prefixes, a ./ spelling of a listed
file, a doubled slash, an inner /./ (the letter of claims 0.1: rel strips only four prefixes), the handoff's fallback list (no review list), the pipeline's child args, the else arm of RUN'). ROWS and MUTANTS below are the rows-listed guard (R10): a row or mutant the list lacks, or a listed one the
descriptor lacks, reads red in its own test.

Oracles (R17): TL0 = the child at base 09ee981b, read by `git show` and checked against the full sha256 the claims pin
(0.1); the doc's definitions (rel, drop, relF0, the check prompts' command line and its words, the handoff line's POSIX
shell words, J) and its rows' literal lists and commands; the args each row chose. T = TL0's record for the same row
(TL0 reads none of the new args, so both runs take the same args); P = the record of the text under test. Nothing
expected comes from the build's output, except row 06f, which compares the build with itself (S once, S twice) beside
its own drop predicate against TL0.

Can say NO (R6, R18): every B_f row (`bf_contains`: 06a-06d, 06f-06h, 07a-07e and the extensions) also reads red on
TL0 itself, the null-target, for the reason it names; that half holds today, the child half needs the build (claims 0.4).
The doc's faults (`mutants` in each descriptor) are planted in SAMPLE, a reference build written here from the doc as
patches over TL0 (test-only, never shipped; house pattern SAMPLE_PATCHES): the sample meets every named row, each fault
still parses and turns its rows red for the reason it names; an `oracle` entry perturbs one expected value instead
(null-oracle: one file of S, one file or command of a row, TL0's own result). Each mutant test ends with its first row on
the real child, so it reads red until the build. write_sample(path) writes the sample out.

Red today by design: TL0 reads no units_regression_files, so each B_f row reads red on the child (= TL0 today). Rows 06e
(S matches nothing) 06e-dot and 06e-slash (S matches nothing under rel) hold today and pair with 06a; 06f's own drop predicate is 06a's; 06g and 06h read red on TL0
because TL0 runs the checks (and the handoff) over the listed file instead of throwing.
"""
import functools
import hashlib
import json
import os
import shlex
import subprocess
import sys
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
PIPE_DIR = os.path.join(PLUGIN, "skills", "pipeline", "scripts")
for _d in (HERE, PIPE_DIR):
    if _d not in sys.path:
        sys.path.insert(0, _d)

from loop_glue_pins import resolve as resolve_base  # noqa: E402  the base by commit id, else by plugin tree hash
from test_truth_child_changes import (  # noqa: E402  the house C-stub and its helpers, explicit names only
    NODE_TIMEOUT, NOT_A_DELIBERATE_THROW, Run, apply_edits, need, parses, read_file, run_child, short, stub_row, wt)

CHILD = os.environ.get("TRUTH_CHILD_WORKFLOW") or os.path.join(HERE, "truth-loop.workflow.js")
FIXTURES = os.path.join(PLUGIN, "fixtures", "known-bad")
LANE = "child-files"
BASE_COMMIT = "09ee981b3116bc5b6eb94227a89be8586c3dd5c4"  # claims header: Today = this base of truth-loop/v2
BASE_SHA256 = "c4fc69e97b61b1728b35235d810b123bcbc5c1d870ea319cbc129b0307e19a3b"  # claims header: TL, 581 lines

C06, C07 = "C-GLUE-06", "C-GLUE-07"
ROWS = {  # the doc's rows, then the extensions (`-` suffix)
    C06: ["06a", "06b", "06c", "06d", "06e", "06f", "06g", "06h", "06c-short", "06d-review", "06d-prefixes",
          "06b-repeats", "06b-fallback", "06e-dot", "06e-slash"],
    C07: ["07a", "07b", "07c", "07d", "07e", "07a-pipe", "07c-repeats", "07c-abs", "07c-prefixes", "07e-fallback",
          "07c-dot", "07c-slash", "07c-fallback"],
}
MUTANTS = {
    C06: ["only-final-filtered", "claims-check-unfiltered", "claims-check-unfiltered-no-file",
          "claims-check-spec-unfiltered", "claims-check-final-unfiltered", "base-name-match", "suffix-match",
          "suffix-match-short", "substring-match", "match-before-prefix-strip", "match-before-prefix-strip-final",
          "own-prefix-strip", "sorted-after-filter", "dedupe-on-filter-checks", "fallback-list-unfiltered",
          "no-file-throw-before-filter", "final-guard-removed", "final-guard-late", "repeat-refused",
          "prompt-names-the-list", "list-entries-normalized", "list-entries-slash-normalized",
          "list-entries-inner-dot-normalized", "oracle-S", "oracle-doc-list", "oracle-tl0-result"],
    C07: ["no-command-branch-unfiltered", "test-command-branch-unfiltered", "run-from-unfiltered-list",
          "derive-ignores-fallback", "test-command-rebuilt", "lanes-list-filtered", "returned-lists-filtered",
          "cfg-keys-reordered", "cfg-extra-key", "dedupe-on-filter", "sorted-handoff-list",
          "handoff-list-test-files-only", "match-before-prefix-strip-handoff", "own-prefix-strip-handoff",
          "list-entries-normalized", "list-entries-slash-normalized", "list-entries-inner-dot-normalized",
          "handoff-fallback-unfiltered", "log-from-unfiltered-list", "handoff-line-extra-word", "oracle-S", "oracle-run",
          "oracle-cfg-files"],
}
# the doc: 07a = 06a, 07c-abs = 06d-review, 07c-prefixes = 06d-prefixes
SAME_SETUP = {(C07, "07a"): (C06, "06a"), (C07, "07c-abs"): (C06, "06d-review"),
              (C07, "07c-prefixes"): (C06, "06d-prefixes")}
SAME_LIST = {(C07, "07d"): ("C-TRUTH-31.changes.json", "31b-files", "final_test_files")}  # the doc: C-TRUTH-31's list
CHECK_LABELS = ("claims-check", "claims-check-final", "claims-check-spec")
CHECK_STEP = {"claims-check": "tests", "claims-check-final": "review", "claims-check-spec": "review"}
CALL_KEYS = ("label", "model", "effort", "phase", "prompt", "schema_keys")  # claims 0.1: the record of one call
EXEMPT = set(CHECK_LABELS) | {"handoff"}  # C-GLUE-07 (e): the calls whose prompt may change
RUN_LOG = "run command (repo root): "
HEREDOC = "<<'PY'"


# ---- TL0, the descriptors, the rows ----------------------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def tl0_text():
    """TL0 (claims 0.1): the child at the base the claims pin, by `git show`, checked against the full sha256."""
    p = subprocess.run([need("git"), "-C", HERE, "show", f"{resolve_base(BASE_COMMIT)}:./truth-loop.workflow.js"],
                       capture_output=True, timeout=NODE_TIMEOUT)
    assert p.returncode == 0, f"git show {BASE_COMMIT[:9]}: exit {p.returncode}: {p.stderr[-400:]!r}"
    got = hashlib.sha256(p.stdout).hexdigest()
    assert got == BASE_SHA256, f"TL0 is not the text the claims pin (sha256 {got})"
    return p.stdout.decode("utf-8")


def child_text():
    return read_file(CHILD)


def load(name):
    path = os.path.join(FIXTURES, name)
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def fixture(cid):
    """The claim's descriptor; a missing file reads as no rows and no mutants, so every listed one reads red."""
    d = load(f"{cid}.{LANE}.json")
    return d if isinstance(d, dict) else {"rows": {}, "mutants": []}


def row_params(cid):
    return ROWS[cid] + [r for r in fixture(cid).get("rows", {}) if r not in ROWS[cid]]


def mutant_params(cid):
    return MUTANTS[cid] + [m.get("name") for m in fixture(cid).get("mutants", []) if m.get("name") not in MUTANTS[cid]]


def copy(x):
    return json.loads(json.dumps(x))


def merge_setup(base, over):
    """`over` on top of `base`: args, patch and answers merge key by key; any other key replaces."""
    out = copy(base)
    for k, v in over.items():
        if k in ("args", "patch", "answers") and isinstance(v, dict):
            out.setdefault(k, {}).update(copy(v))
        else:
            out[k] = copy(v)
    return out


def resolve_setup(cid, name, seen=()):
    """A row's setup; `setup_from: <row>` starts from another row of the same descriptor."""
    rows = fixture(cid).get("rows", {})
    s = copy(rows[name]["setup"])
    ref = s.pop("setup_from", None)
    if ref is None:
        return s
    assert ref in rows and ref not in seen + (name,), f"{name}: setup_from {ref!r} names no row (or a loop)"
    return merge_setup(resolve_setup(cid, ref, seen + (name,)), s)


def expand(obj, args):
    """`$WT(<step>)` -> TL's own worktree path for that step (WT(s) of claims 0.1), `$REPO` -> the repo root, in every
    string of a row."""
    if isinstance(obj, str):
        for step in ("review", "tests", "claims"):
            obj = obj.replace(f"$WT({step})", wt(args, step))
        return obj.replace("$REPO", args["repo"])
    if isinstance(obj, list):
        return [expand(x, args) for x in obj]
    if isinstance(obj, dict):
        return {k: expand(v, args) for k, v in obj.items()}
    return obj


def make_row(setup, repo):
    row = stub_row(copy(setup), repo)
    return expand(row, row["args"])


# ---- the doc's words (claims 0.1) ------------------------------------------------------------------------------------
def J(x):
    return json.dumps(x, separators=(",", ":"), ensure_ascii=False)


def rel(x, args):
    """rel(x): x after TL's own prefix strip (the review, tests or claims worktree, or the repo, each with `/`)."""
    s = str(x)
    for p in (wt(args, "review"), wt(args, "tests"), wt(args, "claims"), args["repo"]):
        if s.startswith(p + "/"):
            s = s[len(p) + 1:]
    return s


def drop(xs, S, args):
    """drop(X): X without every entry whose rel() is in S; the other entries keep their order and their repeats."""
    return [x for x in xs if rel(x, args) not in S]


def s_of(args, exp):
    """S: the units_regression_files entries the row chose (a repeat counts once); a null-oracle entry may swap it."""
    return set(exp["S"]) if "S" in exp else set(args.get("units_regression_files") or [])


def command_index(lines):
    return [i for i, line in enumerate(lines) if "claims_check.py" in line]


def flag_value(words, flag):
    vals = [b for a, b in zip(words, words[1:]) if a == flag]
    return vals[0] if len(vals) == 1 else None


def files_named(words, root):
    """The --tests values of a command line's words, each without its `<root>/` prefix, in order."""
    return [b[len(root) + 1:] if b.startswith(root + "/") else b for a, b in zip(words, words[1:]) if a == "--tests"]


def drop_pairs(words, root, S):
    """T's command line words without each adjacent pair (`--tests`, `<root>/<f>`) whose f is in S."""
    out, i = [], 0
    while i < len(words):
        if (words[i] == "--tests" and i + 1 < len(words) and words[i + 1].startswith(root + "/")
                and words[i + 1][len(root) + 1:] in S):
            i += 2
            continue
        out.append(words[i])
        i += 1
    return out


def handoff_line(prompt):
    """(lines, index, words) of the handoff line: the one line from `cd ` to <<'PY'; words = its POSIX shell words
    before <<'PY' (None when no single such line exists or it does not split)."""
    lines = prompt.split("\n")
    hits = [i for i, x in enumerate(lines) if x.startswith("cd ") and x.endswith(HEREDOC)]
    if len(hits) != 1:
        return lines, None, None
    try:
        words = shlex.split(lines[hits[0]][:-len(HEREDOC)])
    except ValueError:
        words = None
    return lines, hits[0], words


def proj(calls):
    return [{k: c.get(k) for k in CALL_KEYS} for c in calls]


# ---- checks ----------------------------------------------------------------------------------------------------------
def record_problems(P, Q, what):
    """Whole records (claims 0.1): calls (label, model, effort, phase, prompt, schema keys), throw, logs, returned."""
    p = []
    a, b = proj(P.calls), proj(Q.calls)
    if not b:
        p.append(f"{what}: zero calls on the other side (a record of no call proves nothing)")
    if a != b:
        k = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        p.append(f"{what}: calls differ at {k} ({len(a)} vs {len(b)} calls): "
                 f"{short(a[k:k + 1], 200)} vs {short(b[k:k + 1], 200)}")
    if (P.threw, P.threw_name) != (Q.threw, Q.threw_name):
        p.append(f"{what}: throw {short(P.threw)!r} ({P.threw_name}) vs {short(Q.threw)!r} ({Q.threw_name})")
    if P.logs != Q.logs:
        p.append(f"{what}: logs differ: {[x for x in P.logs if x not in Q.logs][:2]} vs "
                 f"{[x for x in Q.logs if x not in P.logs][:2]}")
    if P.returned != Q.returned:
        if isinstance(P.returned, dict) and isinstance(Q.returned, dict):
            diff = sorted(k for k in set(P.returned) | set(Q.returned)
                          if P.returned.get(k, "<absent>") != Q.returned.get(k, "<absent>"))
            p.append(f"{what}: returned differs in {diff}")
        else:
            p.append(f"{what}: returned differs: {short(P.returned, 120)} vs {short(Q.returned, 120)}")
    return p


def check_prompt_problems(P, T, S, exp, labels=CHECK_LABELS):
    """C-GLUE-06's predicate over the check prompts (the three, or the `labels` a row that stops early still makes):
    equal counts on both sides, at least one; P's command line = T's with each (--tests, <wt>/<f>) pair of an f in S
    removed, <wt> the worktree the line names (--root); every other line of P equal to T's; the call's other fields
    equal; and the row's literal lists where the doc names them."""
    p = []
    for label in labels:
        pc, tc = P.labelled(label), T.labelled(label)
        if len(pc) != len(tc) or not tc:
            p.append(f"{label}: {len(pc)} calls on the text under test, {len(tc)} on TL0 (want equal, at least one)")
            continue
        for k, (pcall, tcall) in enumerate(zip(pc, tc), 1):
            tag = f"{label} #{k}"
            for name in ("model", "effort", "phase", "schema_keys"):
                if pcall.get(name) != tcall.get(name):
                    p.append(f"{tag}: {name} {pcall.get(name)!r}, TL0 {tcall.get(name)!r}")
            pl, tl = pcall["prompt"].split("\n"), tcall["prompt"].split("\n")
            pi, ti = command_index(pl), command_index(tl)
            if len(ti) != 1:
                p.append(f"{tag}: TL0's prompt holds {len(ti)} command lines (the oracle needs exactly one)")
                continue
            if len(pi) != 1 or len(pl) != len(tl) or pi != ti:
                p.append(f"{tag}: {len(pi)} command lines at {pi} in {len(pl)} lines; TL0 one at {ti[0]} in {len(tl)}")
                continue
            c = ti[0]
            for i, (x, y) in enumerate(zip(pl, tl)):
                if i != c and x != y:
                    p.append(f"{tag}: line {i} differs from TL0's: {short(x, 160)!r} vs {short(y, 160)!r}")
            tw = tl[c].split(" ")
            root = flag_value(tw, "--root")
            if root != wt(T.args, CHECK_STEP[label]):
                p.append(f"{tag}: TL0's --root names {root!r}, not WT('{CHECK_STEP[label]}') (the oracle)")
                continue
            want = " ".join(drop_pairs(tw, root, S))
            got = pl[c]
            if got != want:
                p.append(f"{tag}: the command line is not TL0's minus the S pairs: --tests "
                         f"{files_named(got.split(' '), root)}, want {files_named(want.split(' '), root)}")
            doc = (exp.get("tests") or {}).get(label)
            if doc is not None and files_named(got.split(" "), root) != doc:
                p.append(f"{tag}: --tests {files_named(got.split(' '), root)}, want {doc} (the doc's row)")
    return p


def drops_something(T, S):
    """Some check line of TL0 holds a pair the row's S removes (else the row cannot show a drop: T2)."""
    for label in CHECK_LABELS:
        for c in T.labelled(label):
            for line in c["prompt"].split("\n"):
                if "claims_check.py" in line:
                    w = line.split(" ")
                    root = flag_value(w, "--root")
                    if root and len(drop_pairs(w, root, S)) != len(w):
                        return True
    return False


def full_run_problems(P, T):
    if T.threw is not None:
        return [f"TL0 throws on this row ({short(T.threw)}): the oracle needs a full run"]
    if P.threw is not None:
        return [f"the run throws {short(P.threw)!r} ({P.threw_name}); TL0 runs to its end"]
    return []


def no_file_problems(P, T, exp):
    """06g: the child's existing no-file throw where TL0 would run its first claims check; no check call at all."""
    p = []
    if P.threw is None:
        p.append("the run did not throw: a claims check ran over the listed file (TL0 keeps it)")
    elif P.threw_name in NOT_A_DELIBERATE_THROW:
        p.append(f"not a deliberate throw: {P.threw_name}: {short(P.threw)}")
    elif not str(P.threw).startswith(exp["throw_starts"]):
        p.append(f"the throw {short(P.threw, 200)!r} is not the child's no-file throw ({exp['throw_starts']!r} ...)")
    n = sum(len(P.labelled(label)) for label in CHECK_LABELS)
    if n:
        p.append(f"{n} claims_check calls (want none: no claims check over zero files)")
    labels = [c["label"] for c in T.calls]
    if "claims-check" not in labels:
        p.append("TL0's record holds no claims-check call (the oracle)")
    else:
        k = labels.index("claims-check")
        if proj(P.calls) != proj(T.calls[:k]):
            p.append(f"the calls are not TL0's {k} calls before its claims check: {[c['label'] for c in P.calls]}")
    lk = next((i for i, x in enumerate(T.logs) if x.startswith("claims-check after tests: ")), None)
    if lk is None:
        p.append("TL0 logs no claims check (the oracle)")
    elif P.logs != T.logs[:lk]:
        p.append(f"the logs are not TL0's logs before its claims check: {short(P.logs, 300)}")
    if P.returned is not None:
        p.append(f"a result next to the throw: {short(P.returned, 120)}")
    return p


def no_final_file_problems(P, T, S, exp):
    """06h: the filter leaves the review's final list no file (the first check kept one): a deliberate throw before the
    first claims-check-final call, so no final check, no spec check and no handoff runs with no `--tests` (claims_check.py
    requires one). The calls before that point are TL0's (the first check's prompt follows the drop predicate), the logs
    before TL0's final-check log are TL0's (the run-command line aside: where a build logs it is its own), no result."""
    if T.threw is not None:
        return [f"TL0 throws on this row ({short(T.threw)}): the oracle needs a full run"]
    p = []
    if P.threw is None:
        p.append("the run did not throw: claims-check-final ran over a list the filter emptied (TL0 keeps the listed file)")
    elif P.threw_name in NOT_A_DELIBERATE_THROW:
        p.append(f"not a deliberate throw: {P.threw_name}: {short(P.threw)}")
    late = [c["label"] for c in P.calls if c["label"] in ("claims-check-final", "claims-check-spec", "handoff")]
    if late:
        p.append(f"{len(late)} calls after the filter emptied the list {late} (want none: no check over zero files)")
    labels = [c["label"] for c in T.calls]
    if "claims-check-final" not in labels:
        return p + ["TL0's record holds no claims-check-final call (the oracle)"]
    k = labels.index("claims-check-final")
    if len(P.calls) != k:
        p.append(f"{len(P.calls)} calls {[c['label'] for c in P.calls]}, TL0 makes {k} before its claims-check-final")
    for i, (x, y) in enumerate(zip(P.calls[:k], T.calls[:k])):
        keys = [c for c in CALL_KEYS if not (c == "prompt" and y["label"] == "claims-check")]
        diff = [c for c in keys if x.get(c) != y.get(c)]
        if diff:
            p.append(f"call {i} ({y['label']}) differs from TL0's in {diff}")
    p += check_prompt_problems(P, T, S, exp, ("claims-check",))
    lk = next((i for i, x in enumerate(T.logs) if x.startswith("claims-check after review: ")), None)
    if lk is None:
        p.append("TL0 logs no final claims check (the oracle)")
    else:
        want = [x for x in T.logs[:lk] if not x.startswith(RUN_LOG)]
        got = [x for x in P.logs if not x.startswith(RUN_LOG)]
        if got != want:
            p.append(f"the logs are not TL0's logs before its final claims check: {short(got, 300)}")
    if P.returned is not None:
        p.append(f"a result next to the throw: {short(P.returned, 120)}")
    return p


def problems_06(P, T, exp, ctx):
    S = s_of(T.args, exp)
    kind = exp.get("kind")
    if kind == "drop":
        p = full_run_problems(P, T) + check_prompt_problems(P, T, S, exp)
        if not drops_something(T, S):
            p.append("the row's S matches no pair of TL0's check lines (it cannot show a drop)")
        if "same_as_base" in exp:  # 06b: TL0's prompts for the row with the listed file left out of both answers
            alt = ctx["rerun"](tl0_text(), merge_setup(ctx["setup"], exp["same_as_base"]), "tl0-alt")
            for label in CHECK_LABELS:
                a = [c["prompt"] for c in P.labelled(label)]
                b = [c["prompt"] for c in alt.labelled(label)]
                if not b or a != b:
                    p.append(f"{label}: the prompts are not TL0's for the row with the listed file left out of both "
                             f"answers ({len(a)} vs {len(b)} prompts)")
        return p
    if kind == "unchanged":  # 06e: S matches nothing, so the record equals TL0's whole; no throw
        q = Run(copy(T.rec), T.row, T.text)
        for k, v in exp.get("perturb_tl0_returned", {}).items():  # null-oracle entries only
            q.returned[k] = v
        return full_run_problems(P, T) + record_problems(P, q, "vs TL0")
    if kind == "repeat":  # 06f: S twice equals S once, beside the drop predicate itself
        p = full_run_problems(P, T) + check_prompt_problems(P, T, S, exp)
        if not drops_something(T, S):
            p.append("the row's S matches no pair of TL0's check lines (it cannot show a drop)")
        ref = exp["same_record_as"]
        once = ctx["rerun"](ctx["text"], resolve_setup(C06, ref), f"once-{ref}")
        return p + record_problems(P, once, f"vs row {ref} on the same text")
    if kind == "no-file":
        return no_file_problems(P, T, exp)
    if kind == "no-final-file":
        return no_final_file_problems(P, T, S, exp)
    return [f"unknown expect kind {kind!r} (a descriptor typo would check nothing)"]


def problems_07(P, T, exp, ctx):
    """C-GLUE-07 (a)-(f) for a row with S != {} that runs to its end; the check prompts follow C-GLUE-06's predicate
    (the whole-record rule of claims 0.4: a row allows exactly the change its claims name)."""
    if exp.get("kind") != "handoff":
        return [f"unknown expect kind {exp.get('kind')!r} (a descriptor typo would check nothing)"]
    args = T.args
    S = s_of(args, exp)
    if T.threw is not None:
        return [f"TL0 throws on this row ({short(T.threw)}): the oracle needs a full run"]
    p = []
    if (P.threw, P.threw_name) != (T.threw, T.threw_name):
        p.append(f"(f) the run throws {short(P.threw)!r} ({P.threw_name}); TL0 runs to its end")
    # (e) every call other than the three check prompts and the handoff equals TL0's; those keep their other fields
    if len(P.calls) != len(T.calls):
        p.append(f"(e) {len(P.calls)} calls, TL0 {len(T.calls)}")
    for k, (x, y) in enumerate(zip(P.calls, T.calls)):
        keys = [c for c in CALL_KEYS if not (c == "prompt" and y["label"] in EXEMPT)]
        diff = [c for c in keys if x.get(c) != y.get(c)]
        if diff:
            p.append(f"(e) call {k} ({y['label']}) differs from TL0's in {diff}")
    p += check_prompt_problems(P, T, S, {})
    # (c) the handoff line's other words and every other line of the handoff prompt equal TL0's
    ph, th = P.labelled("handoff"), T.labelled("handoff")
    if len(th) != 1:
        return p + [f"(c) TL0 makes {len(th)} handoff calls (the oracle needs one)"]
    if len(ph) != 1:
        return p + [f"(c) {len(ph)} handoff calls, want 1"]
    tl, ti, tw = handoff_line(th[0]["prompt"])
    if ti is None or tw is None or len(tw) != 8:
        return p + ["(c) TL0's handoff prompt has no handoff line of 8 shell words (the oracle)"]
    pl, pi, pw = handoff_line(ph[0]["prompt"])
    if pi is None or pw is None:
        return p + ["(c) the handoff prompt holds no single line from `cd ` to <<'PY' that splits into shell words"]
    if len(pw) != 8:
        p.append(f"(c) the handoff line splits into {len(pw)} shell words before <<'PY', want 8: {short(pw, 200)}")
    if pw[:6] != tw[:6]:
        p.append(f"(c) the handoff line's other words {short(pw[:6], 200)} differ from TL0's {short(tw[:6], 200)}")
    if len(pl) != len(tl) or pi != ti:
        p.append(f"(c) the handoff prompt has {len(pl)} lines, its handoff line at {pi}; TL0 {len(tl)}, at {ti}")
    else:
        for i, (x, y) in enumerate(zip(pl, tl)):
            if i != ti and x != y:
                p.append(f"(c) handoff prompt line {i} differs from TL0's: {short(x, 120)!r}")
    run0, cfg0 = tw[6], tw[7]
    run1, cfg1 = (pw[6], pw[7]) if len(pw) == 8 else (None, None)
    # (a) CFG' parsed = CFG parsed with test_files = drop(CFG.test_files); TL0's key order; CFG' = J of that object
    cfg = json.loads(cfg0)
    if J(cfg) != cfg0:
        p.append("(a) TL0's CFG is not J of its own parse (the oracle's J is off)")
    want_cfg = dict(cfg)
    want_cfg["test_files"] = drop(cfg["test_files"], S, args)
    if want_cfg["test_files"] == cfg["test_files"]:
        p.append("(a) the row's S drops nothing from TL0's CFG.test_files (it cannot show a drop)")
    got_cfg = None
    try:
        got_cfg = json.loads(cfg1) if cfg1 is not None else None
    except ValueError:
        p.append(f"(a) CFG' is not JSON: {short(cfg1, 200)}")
    if isinstance(got_cfg, dict):
        if got_cfg != want_cfg:
            diff = sorted(k for k in set(got_cfg) | set(want_cfg)
                          if got_cfg.get(k, "<absent>") != want_cfg.get(k, "<absent>"))
            p.append(f"(a) CFG' parsed differs from TL0's with test_files = drop(test_files) in {diff}: "
                     f"test_files {got_cfg.get('test_files')}, want {want_cfg['test_files']}")
        if list(got_cfg) != list(cfg):
            p.append(f"(a) CFG' keys {list(got_cfg)}, want TL0's order {list(cfg)}")
        if cfg1 != J(want_cfg):
            p.append("(a) CFG' is not J of the expected object")
        if "cfg_test_files" in exp and got_cfg.get("test_files") != exp["cfg_test_files"]:
            p.append(f"(a) CFG'.test_files {got_cfg.get('test_files')}, want {exp['cfg_test_files']} (the doc's row)")
    elif got_cfg is not None:
        p.append(f"(a) CFG' is not a JSON object: {short(got_cfg, 120)}")
    # (b) RUN' = test_command byte for byte; else derived from drop(relF0) when it is non-empty and all .py; else RUN
    if args.get("test_command") is not None:
        want_run = str(args["test_command"])
    else:
        finals = T.labelled("claims-check-final")
        lines = [x for x in finals[0]["prompt"].split("\n") if "claims_check.py" in x] if len(finals) == 1 else []
        if len(lines) != 1:
            return p + ["(b) TL0's claims-check-final has no single command line (relF0, the oracle)"]
        relf0 = files_named(lines[0].split(" "), wt(args, "review"))
        d = drop(relf0, S, args)
        want_run = "python3 -m pytest -q " + " ".join(d) if d and all(f.endswith(".py") for f in d) else run0
    if run1 != want_run:
        p.append(f"(b) RUN' {run1!r}, want {want_run!r}")
    if "run" in exp and run1 != exp["run"]:
        p.append(f"(b) RUN' {run1!r}, want {exp['run']!r} (the doc's row)")
    if "base_run" in exp and run0 != exp["base_run"]:
        p.append(f"(b) TL0's RUN {run0!r}, want {exp['base_run']!r} (the doc's row: the oracle)")
    # (d) the run-command log reads the prefix plus RUN'; every other log line equals TL0's
    pk = [i for i, x in enumerate(P.logs) if x.startswith(RUN_LOG)]
    tk = [i for i, x in enumerate(T.logs) if x.startswith(RUN_LOG)]
    if len(tk) != 1:
        p.append(f"(d) TL0 logs {len(tk)} run-command lines (the oracle needs one)")
    elif pk != tk or len(P.logs) != len(T.logs):
        p.append(f"(d) the run-command log at {pk} of {len(P.logs)} logs; TL0 at {tk} of {len(T.logs)}")
    else:
        if P.logs[pk[0]] != RUN_LOG + want_run:
            p.append(f"(d) the log reads {P.logs[pk[0]]!r}, want {RUN_LOG + want_run!r}")
        for i, (x, y) in enumerate(zip(P.logs, T.logs)):
            if i != tk[0] and x != y:
                p.append(f"(d) log {i} differs from TL0's: {short(x, 120)!r}")
    # (f) returned equals TL0's whole: tests.test_files and review.final_test_files keep S's files
    if P.returned != T.returned:
        if isinstance(P.returned, dict) and isinstance(T.returned, dict):
            diff = sorted(k for k in set(P.returned) | set(T.returned)
                          if P.returned.get(k, "<absent>") != T.returned.get(k, "<absent>"))
            p.append(f"(f) returned differs from TL0's in {diff}")
        else:
            p.append(f"(f) returned differs from TL0's: {short(P.returned, 120)}")
    had_any = False
    for key, field in (("tests", "test_files"), ("review", "final_test_files")):
        t_list = [rel(x, args) for x in ((T.returned or {}).get(key) or {}).get(field) or []]  # S names rel(x), so a
        p_list = [rel(x, args) for x in  # returned absolute entry (07c-abs) counts as the file it names
                  (((P.returned or {}).get(key) or {}).get(field) or [] if isinstance(P.returned, dict) else [])]
        had = [s for s in sorted(S) if s in t_list]
        had_any = had_any or bool(had)
        lost = [s for s in had if s not in p_list]
        if lost:
            p.append(f"(f) returned {key}.{field} lost {lost}")
    if not had_any:
        p.append("(f) no S file in TL0's returned lists (the row cannot show a filtered result)")
    return p


CHECKS = {C06: problems_06, C07: problems_07}


# ---- one row ---------------------------------------------------------------------------------------------------------
def descriptor_row_problems(cid, name):
    """The rows-listed guard (R10) and the descriptor shape (claims 5): a row the list lacks, a listed row the
    descriptor lacks, a row without why/setup/expect/today, a red row without its B_f reason, a holds-today row
    without a pair that reads red today, a copied row that drifted from its source."""
    rows = fixture(cid).get("rows", {})
    if name not in ROWS[cid]:
        return [f"{cid} row {name}: the rows list lacks it (rows-listed guard)"]
    if name not in rows:
        return [f"{cid} row {name}: missing from fixtures/known-bad/{cid}.{LANE}.json (rows-listed guard)"]
    row, p = rows[name], []
    missing = [k for k in ("why", "setup", "expect", "today") if k not in row]
    if missing:
        p.append(f"{cid} row {name}: lacks {missing}")
    today = str(row.get("today", ""))
    if not today.startswith(("red: ", "holds: ")):
        p.append(f"{cid} row {name}: today must start `red: ` or `holds: `, not {short(today, 60)!r}")
    if today.startswith("red: ") and not row.get("bf_contains"):
        p.append(f"{cid} row {name}: a red-today row needs bf_contains (the reason TL0 fails it)")
    if today.startswith("holds: "):  # claims 0.4: a half that holds today pairs with a half that reads red today
        pair_row = rows.get(row.get("pair")) or {}
        if not str(pair_row.get("today", "")).startswith("red: "):
            p.append(f"{cid} row {name}: a holds-today row needs a pair that reads red today (claims 0.4)")
    if (cid, name) in SAME_SETUP:
        src = SAME_SETUP[(cid, name)]
        if src[1] not in fixture(src[0]).get("rows", {}) or resolve_setup(cid, name) != resolve_setup(*src):
            p.append(f"{cid} row {name}: its setup is not {src[0]} row {src[1]}'s (the doc says they are one row)")
    if (cid, name) in SAME_LIST:
        fname, src_row, key = SAME_LIST[(cid, name)]
        src = ((load(fname) or {}).get("rows", {}).get(src_row) or {}).get("setup", {}).get(key)
        if src is None or resolve_setup(cid, name).get(key) != src:
            p.append(f"{cid} row {name}: its {key} is not {fname} row {src_row}'s (the doc names that list)")
    return p


def row_problems(cid, name, text, tmp_path, oracle=None):
    """Run row `name` of claim `cid` on `text` and on TL0 under the C-stub; the ways `text` misses the claim."""
    guard = descriptor_row_problems(cid, name)
    if guard:
        return guard
    row = fixture(cid)["rows"][name]
    setup = resolve_setup(cid, name)
    exp = copy(row["expect"])
    exp.update(copy(oracle or {}))
    work = tempfile.mkdtemp(prefix=f"{name}-", dir=str(tmp_path))
    repo = os.path.realpath(os.path.join(work, "repo"))
    os.makedirs(repo)
    srow = make_row(setup, repo)
    base = tl0_text()
    T = Run(run_child(os.path.join(work, "tl0"), base, srow), srow, base)
    P = T if text == base else Run(run_child(os.path.join(work, "text"), text, srow), srow, text)
    counter = iter(range(1, 100))

    def rerun(other, other_setup, tag):  # the same repo, so every path in the prompts stays the same
        orow = make_row(other_setup, repo)
        return Run(run_child(os.path.join(work, f"{tag}-{next(counter)}"), other, orow), orow, other)

    ctx = {"text": text, "setup": setup, "rerun": rerun}
    return [f"{name}: {x}" for x in CHECKS[cid](P, T, exp, ctx)]


def bf_problems(cid, name, tmp_path):
    """The null-target (R18) and R6: a red-today row (a B_f) reads red on TL0 itself, for the reason it names; a
    holds-today row holds on TL0."""
    row = fixture(cid).get("rows", {}).get(name) or {}
    today = str(row.get("today", ""))
    if today.startswith("holds: "):
        held = row_problems(cid, name, tl0_text(), tmp_path)
        return [f"{name}: the row says it holds today but TL0 misses it: {held}"] if held else []
    want = row.get("bf_contains")
    if not want:
        return []
    probs = row_problems(cid, name, tl0_text(), tmp_path)
    if not probs:
        return [f"{name}: TL0 meets the row (the B_f reads green: the row cannot say no)"]
    if not any(want in x for x in probs):
        return [f"{name}: TL0 reads red for another reason than {want!r}: {probs[:3]}"]
    return []


def child_row_problems(cid, name, tmp_path, seen=()):
    """Row `name` on the child, its B_f half on TL0, and its pair (a row that holds today pairs with one that needs
    the build, claims 0.4)."""
    problems = row_problems(cid, name, child_text(), tmp_path) + bf_problems(cid, name, tmp_path)
    pair = (fixture(cid).get("rows", {}).get(name) or {}).get("pair")
    if pair and pair not in seen + (name,):
        problems += child_row_problems(cid, pair, tmp_path, seen + (name,))
    return problems


def assert_row(cid, name, tmp_path):
    problems = child_row_problems(cid, name, tmp_path)
    assert not problems, "\n".join(problems)


# ---- the sample (test-only; written from the doc as patches over TL0) ------------------------------------------------
SAMPLE_PATCHES = [
    ("const CLAIMS_REL = rel(claims.r.claims_path || A.claims_path)\n",
     "const CLAIMS_REL = rel(claims.r.claims_path || A.claims_path)\n"
     "// ---- sample of the regression-file filter (test-only, never shipped): drop(X) = X without each entry whose\n"
     "// rel() the run lists in units_regression_files; the lanes, a given test_command and the returned lists stay\n"
     "const REG = new Set(Array.isArray(A.units_regression_files) ? A.units_regression_files : [])\n"
     "const dropReg = (xs) => (REG.size ? xs.filter((f) => !REG.has(rel(f))) : xs)\n"),
    ("const testFiles1 = (tests.r.test_files || []).map(rel).filter(isTestFile)\n",
     "const testFiles1 = dropReg((tests.r.test_files || []).map(rel).filter(isTestFile))\n"),
    ("const relTestFiles = ((review.final_test_files && review.final_test_files.length ? review.final_test_files : "
     "tests.r.test_files) || []).map(rel).filter(isTestFile)\n",
     "const relTestFiles0 = ((review.final_test_files && review.final_test_files.length ? "
     "review.final_test_files : tests.r.test_files) || []).map(rel).filter(isTestFile)\n"
     "const relTestFiles = dropReg(relTestFiles0)\n"
     "if (relTestFiles0.length && !relTestFiles.length) throw Fail(`claims-check: units_regression_files leaves the "
     "review no test file (got ${JSON.stringify(relTestFiles0)}) — nothing to check, no handoff`)\n"),
    ("const handoffTestFiles = A.test_command ? relTestFiles : (review.final_test_files && "
     "review.final_test_files.length ? review.final_test_files : relTestFiles).map(rel)\n",
     "const handoffTestFiles = A.test_command ? relTestFiles : dropReg((review.final_test_files && "
     "review.final_test_files.length ? review.final_test_files : relTestFiles).map(rel))\n"),
]


@functools.lru_cache(maxsize=None)
def sample_text():
    return apply_edits(tl0_text(), SAMPLE_PATCHES, "sample")


def write_sample(path):
    """Write the sample out, e.g. to run every row on it: TRUTH_CHILD_WORKFLOW=<path> (each row green)."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(sample_text())


def check_mutant(cid, name, tmp_path):
    """A mutant entry: every named row holds on the sample, turns red on the planted fault (or the perturbed oracle)
    for each reason it names, and (red today by design) the first named row holds on the real child."""
    assert name in MUTANTS[cid], f"{cid} mutant {name}: the mutants list lacks it (rows-listed guard)"
    ms = [x for x in fixture(cid).get("mutants", []) if x.get("name") == name]
    assert len(ms) == 1, f"{cid} mutant {name}: {len(ms)} entries in the descriptor, want 1 (rows-listed guard)"
    m = ms[0]
    rows, edits, oracle = m.get("rows") or [], m.get("edits") or [], m.get("oracle")
    assert rows, f"{name}: names no row (a fault no row runs proves nothing)"
    assert bool(edits) != bool(oracle), f"{name}: give edits (a code fault) or an oracle (a wrong expected value)"
    want = m.get("problem_contains")
    want = [want] if isinstance(want, str) else list(want or [])
    assert want, f"{name}: names no reason (problem_contains)"
    sample = sample_text()
    for r in rows:
        good = row_problems(cid, r, sample, tmp_path)
        assert not good, f"the sample misses row {r} (a row no build could meet?): {good}"
    bad = apply_edits(sample, [(e["find"], e["replace"]) for e in edits], name)
    if edits:
        assert bad != sample, f"{name}: the edits change nothing"
        ok, err = parses(bad, tempfile.mkdtemp(prefix="parse-", dir=str(tmp_path)))
        assert ok, f"{name} does not parse (a syntax error never counts as the kill): {err}"
    for r in rows:
        probs = row_problems(cid, r, bad, tmp_path, oracle=oracle)
        assert probs, f"{name} survives row {r} (UNKNOWN: the row cannot say no to this fault)"
        missing = [w for w in want if not any(w in x for x in probs)]
        assert not missing, f"{name} turns row {r} red without {missing}: {probs}"
    today = child_row_problems(cid, rows[0], tmp_path)
    assert not today, "red today by design (the child is not built): " + "\n".join(today)


# ---- tests -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", row_params(C06))
def test_C_GLUE_06_listed_file_drops_out_of_all_three_claims_checks(tmp_path, name):
    """@claim C-GLUE-06 · rows 06a-06h and the extensions 06b-repeats, 06b-fallback, 06c-short, 06d-review,
    06d-prefixes, 06e-dot, 06e-slash: with S != {}, each check prompt (claims-check, claims-check-final, claims-check-spec; equal counts,
    at least one) is TL0's with each adjacent (--tests, <wt>/<f>) pair of an f in S removed, the rest of the line in
    order (repeats kept) and every other line equal; 06e (S matches nothing) and 06e-dot and 06e-slash (the listed file spelled ./tests/test_old.py,
    tests//test_old.py or tests/./test_old.py: rel strips only four prefixes, so S matches nothing) equal TL0 whole; 06f (S twice) equals
    06a; 06g throws the child's no-file throw before any claims check; 06h (the filter empties the review's list)
    throws before the first claims-check-final, with no final check, spec check or handoff. Each red-today row also
    reads red on TL0 itself for the reason it names (B_f, the null-target)."""
    assert_row(C06, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C06))
def test_C_GLUE_06_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-GLUE-06 · R18: each fault the doc names (one check left unfiltered, a base-name, suffix or substring
    match, the match before the prefix strip, the list sorted after the filter) and each extension fault (the other
    suffix direction, the match before the strip on the review's list, a strip that knows two of the four prefixes, a
    dedupe, the fallback list left whole, the emptied-list guard removed or made after the first final check, each list
    entry normalized before the match),
    planted in the sample, turns its rows red for its reason; each null-oracle (one file of S, one file of a row)
    does too."""
    check_mutant(C06, name, tmp_path)


@pytest.mark.parametrize("name", row_params(C07))
def test_C_GLUE_07_listed_file_drops_out_of_the_handoff_files_and_derived_run_command(tmp_path, name):
    """@claim C-GLUE-07 · rows 07a-07e and the extensions 07a-pipe, 07c-repeats, 07c-abs, 07c-prefixes, 07e-fallback,
    07c-dot, 07c-slash (a ./, // or /./ spelling of the listed file stays, the letter of claims 0.1), 07c-fallback (no review list: the tests answer's list feeds the handoff): (a) CFG' = J(CFG with test_files = drop(test_files)), keys in TL0's order; (b) RUN' = test_command byte for byte,
    else derived from drop(relF0) (all .py), else TL0's RUN; (c) the handoff line's other words and every other
    handoff line equal TL0's; (d) the run log reads RUN', every other log equal; (e) every other call equals TL0's
    (the lanes still run the file; the check prompts follow the drop predicate); (f) returned equals TL0's whole (an
    absolute entry counts as the file it names). Each row also reads red on TL0 itself."""
    assert_row(C07, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C07))
def test_C_GLUE_07_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-GLUE-07 · R18: each fault the doc names (the no-test_command branch unfiltered, RUN from the unfiltered
    list, test_command rebuilt, the lanes' list filtered, the returned lists filtered, CFG keys reordered) and each
    extension fault (the test_command branch unfiltered, an extra CFG key, a dedupe, the match before the prefix strip
    on the handoff's list, a strip that knows two of the four prefixes, the handoff's list sorted or cut to test
    files, the log or the handoff line changed, RUN derived where TL0 falls back, each list entry normalized before
    the match), planted in the sample, turns its
    rows red for its reason; each null-oracle does too."""
    check_mutant(C07, name, tmp_path)
