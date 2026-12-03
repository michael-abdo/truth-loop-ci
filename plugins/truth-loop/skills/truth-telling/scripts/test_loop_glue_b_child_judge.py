"""Loop glue slice B in the truth child, lane `child-judge`: claims C-GLB-03, C-GLB-04 and C-GLB-05 of
docs/specs/loop-glue-b-claims.md (the judge prompt's round block and its order against the KILL line, the judge schema's
coverage list and fail tag, the one count relay with its exact prompt).

The child (TL) is truth-loop.workflow.js beside this file; TRUTH_CHILD_WORKFLOW=<path to a scratch copy> points every
test at another text (the mutation sweep, or the sample that write_sample writes out). Every test names its claim in its
name and carries an `@claim` tag. Rows come from fixtures/known-bad/C-GLB-03.child-judge.json, C-GLB-04.child-judge.json
and C-GLB-05.child-judge.json: the doc's rows with their setups and hand-written expected values (the round kind, the head
of the KIND line, J(LANES), Kx, words of the relay command, the mutant texts of S). ROWS below is the rows-listed guard
both ways (R10): a listed row the fixture lacks, or a fixture row ROWS lacks, reads red. MUTANTS is the same guard for
the faults each claim names.

Stub (claims 0.3): the C-stub of test_truth_child_changes.py with slice A's two patches (each call's whole schema text;
`undefined_args`), test_loop_glue_child_args.glue_stub_js, imported and never pasted, plus one more patch at an anchor
that occurs once: each call also records the phase its options name (`opts_phase`) beside the workflow's current phase,
so the relay's `phase Review` covers both. The judge answers by model (null: that model answers nothing);
`judge-runs-check` is a label a row may answer, and a row that names it not gets the stub's schema fill of CS,
{ok: true, exit: 0, report: "stub-report"}. Each stub run gets its own folder and 60 s; a timeout reads red, never a
retry (R13); node or git absent reads red, never a skip (R1). A fixture writes @REPO@ (the row's repo, a temp folder)
and @OUT@ (a fresh temp folder beside it, outside the repo); each is filled by an exact replace of the whole token.

Oracles (R17), never the build's own output: TL0, the child at base f9a7988 read by `git show` and checked against the
full sha256 the claims header pins, gives T0 and T0- per judge call, its own EQUIV_SCHEMA and CHECK_SCHEMA (from its
record), SAFETY and its default scripts folder (from its text), and TL0(row, S): TL0 run on the same row with the
answering judge model's answer replaced by S. The doc's text blocks, read from the claims doc at run time (the three KIND
lines; RUNS, COVERAGE and TAG; RC), are filled from the row's own args. SB's two insertions, CS and the stub's fill of CS
are written here from section 0.1 (CS is checked against TL0's record); COUNT_OK, REASONS_k and LS_k are written here
from section 0.1 to compute S, and each row's S is checked against the mutant texts the row's fixture writes by hand.

C-GLB-03 (rows 03a-03t): for each equivalents-judge call (equal counts on both sides, at least one) the build's prompt is
T0- + "\n" + JB + Kx, whole, with T0- ending in SAFETY. 03m runs 03c twice and compares the two records whole; 03o runs
03c's values at R 2 and R 3 with C 4 (both FROZEN): the two judge prompts differ only in the round number. 03p-03t hold
the corner values of the args: an empty test_units (not lane mode: LANES is ["all"]), one lane only (LANES is that lane),
a 40-digit judge_base_sha and kill_sha (named whole in the FROZEN line), judge_cap 5 (the FRESH line names 5), and a
judge_runs_dir with a double quote, `$&` and a backslash (named verbatim at every mention).
C-GLB-04 (rows 04a-04d): each judge call's schema text is J(SB), SB built on TL0's own EQUIV_SCHEMA for the same call;
each judge-runs-check call's is J(CS); every other call's equals the schema text TL0 gives that label in the same row.
C-GLB-05 (rows 05a-05m): exactly one judge-runs-check call, right after the judge call that answered (the first model's,
else the fallback's), with model sonnet, effort low, phase Review, schema text J(CS) and prompt RC; every call before the
first judge call equals TL0's for the same row and each judge call keeps TL0's label, model, effort and phase; every
call after the relay equals TL0(row, S)'s calls after its judge call, and with S empty the last of them is TL0's handoff
call; when no judge model answers, TL0's throw for the row and no relay. The relay runs in every round (05j: round 3 of 4;
05k: the cap round) and whatever the judge answers (05m: it lists a survivor of its own). S shows only in a gate row (05i,
05k, 05l: the second facts-write holds S), since in plain mode nothing after the relay carries S.

Can say NO (R6, R18): the code faults (`mutants` in each fixture) are planted in a sample of slice B's judge part written
here from the doc as patches over TL0 (SAMPLE_PATCHES; test-only, never shipped, never the build). The sample meets every
named row; each fault turns its named rows red for its named reason and still parses; `target: base` runs TL0 itself
(the null-target); an `oracle` entry perturbs one expected value instead (the null-oracle: one word of a KIND line, one
name of LANES, one word of RC, one word of a reason in S, the SB enum). Every row stands in some mutant's rows (the
rows-covered guard). Each mutant test ends with its first row, and that row's pair, on the real child, so it reads red
until the build.

Red today by design: TL is TL0 today (no round block, no SB, no relay), so every row test reads red; row 05d (no judge
model answers: TL0's throw, no relay) holds today and pairs with 05a, which needs the build. No test reads green today.
"""
import copy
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
from test_truth_child_changes import (  # noqa: E402  explicit names only: the house row builder and helpers
    C32, apply_edits, need, parses, short, stub_row, workflow_body)
from test_truth_child_changes import fixture as changes_fixture  # noqa: E402  the truth-phases rows (32a's base facts)
from test_loop_glue_child_args import (  # noqa: E402  slice A's patched C-stub, its record keys, its line diff
    CALL_KEYS, NODE_TIMEOUT, glue_stub_js, line_diff)

CHILD = os.environ.get("TRUTH_CHILD_WORKFLOW") or os.path.join(HERE, "truth-loop.workflow.js")
FIXTURES = os.path.join(PLUGIN, "fixtures", "known-bad")
CLAIMS_DOC = os.path.join(PLUGIN, "docs", "specs", "loop-glue-b-claims.md")
LANE = "child-judge"
TL0_COMMIT = "f9a7988a52cb1e225893e8a00451b9519a1bc4bf"  # claims header: Today = base f9a7988 of truth-loop/v2
TL0_SHA256 = "c8ca43282f2e57cb932d0281d73fb2b1a8b623ad1b4bdd074a4d8ee5a50cf307"  # claims header: TL, 623 lines
GIT_TIMEOUT = 60

C03, C04, C05 = "C-GLB-03", "C-GLB-04", "C-GLB-05"
JUDGE = "equivalents-judge"
RELAY = "judge-runs-check"
KIND_LABELS = ("FRESH", "FROZEN", "CONFIRM ONLY")  # claims 0.1: the three KIND lines, by round kind
CHECK_LABELS = ("claims-check", "claims-check-final", "claims-check-spec")  # TL0's calls that carry CHECK_SCHEMA
FOUR = ("mutant", "input", "breaks", "kill_row")  # a survivor's four keys (the S-row, the facts file)
SURVIVORS_THROW = "mutant(s) the review called equivalent tell the builds apart"  # TL0's survivors throw
COUNT_LISTS = ("pairs", "patch_only", "out_only", "no_result")  # claims 0.1 COUNT_OK: V.lanes[k]'s four lists
COUNT_CONTROLS = "controls"  # its fifth list: read when the lane has the key (an array of strings), else it counts 0
ABSENT = object()
OPTS_PHASE_ANCHOR = "phase: currentPhase, prompt: text,"  # the C-stub's call record, where opts.phase joins it
OPTS_PHASE_JS = "phase: currentPhase, opts_phase: o.phase ?? null, prompt: text,"
# white space as the JS build reads it (\s: the WhiteSpace and LineTerminator code points), for r4's "no why given"
JS_SPACE = frozenset("\t\n\v\f\r \u00a0\u1680\u2028\u2029\u202f\u205f\u3000\ufeff"
                     + "".join(chr(c) for c in range(0x2000, 0x200b)))

# claims 0.1, CS: TL0's CHECK_SCHEMA as the doc spells it (checked against TL0's record before any use)
CS = {"type": "object", "properties": {"ok": {"type": "boolean"}, "exit": {"type": "number"},
                                       "report": {"type": "string"}}, "required": ["ok", "exit", "report"]}
# claims 0.3: a row that does not name judge-runs-check gets the stub's schema fill of CS
CS_FILL = {"ok": True, "exit": 0, "report": "stub-report"}
# claims 0.1, SB: the two insertions into TL0's EQUIV_SCHEMA, (i) in the survivor item and (ii) at the top level
SB_FAIL = {"type": "string", "enum": ["open", "closed"]}
SB_COVERAGE = {"type": "array", "items": {"type": "object", "properties": {
    "lane": {"type": "string"}, "planted": {"type": "integer"}, "run": {"type": "integer"},
    "unrun": {"type": "integer"}, "why": {"type": "string"}}, "required": ["lane", "planted", "run", "unrun", "why"]}}
# the shape of TL0's EQUIV_SCHEMA the doc's insertions assume (an oracle check: a different base reads red)
EQUIV_TOP = ["checked", "survivors", "equivalent", "summary"]

ROWS = {  # the doc's rows (rows-listed guard, R10)
    C03: [f"03{x}" for x in "abcdefghijklmnopqrst"],
    C04: ["04a", "04b", "04c", "04d"],
    C05: [f"05{x}" for x in "abcdefghijklm"],
}
MUTANTS = {  # the faults each claim names, plus listed extras (mutants-listed guard)
    C03: ["frozen-through-the-cap", "frozen-only-at-round-2", "fresh-through-round-2", "cap-hard-coded-3",
          "base-and-kill-sha-swapped", "runs-folder-left-out", "lanes-sorted", "lanes-without-j",
          "round-block-on-the-fallback-call-only", "round-block-on-the-first-call-only",
          "kill-line-before-the-round-block", "round-block-before-safety", "tag-line-dropped",
          "in-that-order-dropped", "runs-folder-quoted", "lanes-from-the-raw-test-units", "one-lane-read-as-all",
          "base-sha-cut-to-7", "kill-sha-cut-to-7", "fresh-cap-hard-coded-3", "runs-folder-json-escaped",
          "runs-folder-url-encoded", "runs-folder-filled-by-replace", "null-target-base", "oracle-kind-word",
          "oracle-lanes-name"],
    C04: ["fail-insertion-missing", "coverage-insertion-missing", "fail-not-required", "coverage-not-required",
          "counts-typed-number", "enum-upper-cased", "coverage-before-summary", "why-dropped", "round-key-added",
          "fallback-schema-left-narrow", "coverage-inside-the-survivor-item", "enum-reordered", "enum-widened",
          "another-call-widened", "null-target-base", "oracle-sb-enum"],
    C05: ["no-relay", "relay-before-the-judge", "relay-after-facts-write", "relay-after-the-first-judge-call",
          "relay-on-the-no-answer-branch", "python3-without-isolation", "runs-folder-unquoted", "kill-line-missing",
          "effort-medium", "schema-recheck", "script-folder-hard-coded", "relay-prompt-names-the-review-worktree",
          "two-relays", "relay-on-another-model", "relay-labelled-otherwise", "relay-in-another-phase",
          "call-between-the-judge-calls", "round-mode-always-throws", "calls-before-the-judge-changed",
          "facts-write-without-lane-survivors", "relay-skipped-at-the-cap", "relay-skipped-after-round-2",
          "relay-skipped-when-the-judge-has-survivors", "facts-write-skipped-when-s-is-empty",
          "facts-write-skipped-at-the-cap", "second-lane-survivor-dropped", "lane-survivors-reversed",
          "judge-effort-medium-in-round", "judge-fallback-effort-medium-in-round", "judge-phase-changed-in-round",
          "null-target-base", "oracle-rc-word", "oracle-reason-word"],
}


def J(x):
    """J(x) = JSON.stringify(x) (claims 0.1)."""
    return json.dumps(x, separators=(",", ":"), ensure_ascii=False)


def js_norm(x):
    """A JSON value as JS holds it: an integral float is a plain integer there (JSON.stringify(2.0) prints 2)."""
    if isinstance(x, float) and x.is_integer() and abs(x) < 1e21:
        return int(x)
    if isinstance(x, list):
        return [js_norm(v) for v in x]
    if isinstance(x, dict):
        return {k: js_norm(v) for k, v in x.items()}
    return x


def jstar(x):
    """J*(x) (claims 0.1): what a JS template prints for ${JSON.stringify(x)}; `undefined` for an absent value."""
    return "undefined" if x is ABSENT else J(js_norm(x))


def q(x):
    """Q(x) (claims 0.1): ' + x with every ' written '\\'' + '."""
    return "'" + x.replace("'", "'\\''") + "'"


def child_text():
    with open(CHILD, encoding="utf-8") as f:
        return f.read()


@functools.lru_cache(maxsize=None)
def base_text():
    """TL0 by `git show`, checked against the full sha256 the claims header pins (the differential's oracle)."""
    p = subprocess.run([need("git"), "-C", HERE, "show", f"{resolve_base(TL0_COMMIT)}:./truth-loop.workflow.js"],
                       capture_output=True, timeout=GIT_TIMEOUT)
    assert p.returncode == 0, f"git show {TL0_COMMIT}: exit {p.returncode}: {p.stderr[-400:]!r}"
    got = hashlib.sha256(p.stdout).hexdigest()
    assert got == TL0_SHA256, f"the base text is not the one the claims pin: sha256 {got}"
    return p.stdout.decode("utf-8")


@functools.lru_cache(maxsize=None)
def tl0_safety():
    """SAFETY: TL0's six hard-rule lines, its `const SAFETY` text."""
    hits = re.findall(r"\nconst SAFETY = `([^`]*)`\n", base_text())
    assert len(hits) == 1 and "${" not in hits[0], f"TL0 holds {len(hits)} plain SAFETY literals (want one)"
    assert len(hits[0].split("\n")) == 6, "TL0's SAFETY is not six lines"
    return hits[0]


@functools.lru_cache(maxsize=None)
def tl0_default_sd():
    """SD's default: TL0's own scripts folder for scriptDirEarly when scripts_dir is not given."""
    hits = re.findall(r"\nconst scriptDirEarly = A\.scripts_dir \|\| '([^'\n]*)'\n", base_text())
    assert len(hits) == 1, f"TL0 holds {len(hits)} scriptDirEarly defaults (want one)"
    return hits[0]


# ---- the doc, the oracle's text (section 0.1) ----------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def doc_lines():
    with open(CLAIMS_DOC, encoding="utf-8") as f:
        return f.read().split("\n")


def doc_fences(start, count):
    """The `count` ```text blocks under the doc's one bullet that starts with `start` (two-space indent cut)."""
    lines = doc_lines()
    hits = [i for i, x in enumerate(lines) if x.startswith(start)]
    assert len(hits) == 1, f"claims doc 0.1: {len(hits)} bullets start {start!r} (want exactly one)"
    out, i = [], hits[0] + 1
    while len(out) < count:
        assert i < len(lines) and not lines[i].startswith(("- ", "#")), \
            f"claims doc 0.1: the bullet {start!r} holds {len(out)} text blocks (want {count})"
        if lines[i] == "  ```text":
            body, i = [], i + 1
            while lines[i] != "  ```":
                assert lines[i].startswith("  ") and not lines[i][2:3].isspace(), f"claims doc 0.1: {start!r} indent"
                body.append(lines[i][2:])
                i += 1
            out.append(body)
        i += 1
    return out


@functools.lru_cache(maxsize=None)
def jb_templates():
    """JB's parts as the doc writes them: the KIND line of each round kind, then RUNS, COVERAGE and TAG."""
    kinds, rest = doc_fences("- **JB** (the round block)", 2)
    assert len(kinds) == 3 and len(rest) == 3, "claims doc 0.1: JB is three KIND lines, then RUNS, COVERAGE and TAG"
    by = {}
    for label in KIND_LABELS:
        hit = [x for x in kinds if x.startswith("Judge round ${R} of ${C} (" + label + "): ")]
        assert len(hit) == 1, f"claims doc 0.1: {len(hit)} KIND lines of kind {label} (want one)"
        by[label] = hit[0]
    runs, cov, tag = rest
    assert runs.startswith("Runs folder: ") and cov.startswith("In coverage ") and tag.startswith("Give each survivor "), \
        "claims doc 0.1: RUNS, COVERAGE and TAG moved"
    return by, runs, cov, tag


@functools.lru_cache(maxsize=None)
def rc_template():
    """RC as the doc writes it: exactly four lines, the last SAFETY then Kx."""
    (body,) = doc_fences("- **RC** (the count relay's prompt)", 1)
    assert len(body) == 4 and body[3] == "${SAFETY}${Kx}", "claims doc 0.1: RC is no four-line block ending ${SAFETY}${Kx}"
    return "\n".join(body)


PLACEHOLDER = re.compile(r"\$\{([^}]*)\}")


def fill_template(t, values):
    """`${...}` marks a value; every other character stays literal (one pass, so no value is read as a mark)."""
    lost = sorted({m for m in PLACEHOLDER.findall(t) if m not in values})
    assert not lost, f"the doc's text marks values the row gives none of: {lost}"
    return PLACEHOLDER.sub(lambda m: values[m.group(1)], t)


def round_values(row):
    """R, C, BASE, KS, D, LANES, the round kind, Kx and SD (claims 0.1), read from the row's own args."""
    a = row["args"]
    r = a["judge_round"]
    c = a["judge_cap"] if "judge_cap" in a else 3
    assert isinstance(r, int) and isinstance(c, int) and 1 <= r <= c, f"the row's round {r!r} of {c!r} is no valid round"
    units = a.get("test_units")
    lanes = [u["key"] for u in units] if isinstance(units, list) and units else ["all"]
    kind = "FRESH" if r == 1 else "FROZEN" if r < c else "CONFIRM ONLY"
    ks, kn = a.get("kill_sha"), a.get("kill_note")
    kx = "" if ks is None else "\nKILL " + ks + ("" if kn is None else " " + kn)
    return {"R": r, "C": c, "BASE": a.get("judge_base_sha"), "KS": ks, "D": a["judge_runs_dir"], "LANES": lanes,
            "kind": kind, "Kx": kx, "SD": a.get("scripts_dir") or tl0_default_sd()}


def jb_parts(v, oracle=None):
    """JB's four lines for the row's values (the null-oracle may perturb one word of a KIND line)."""
    by, runs, cov, tag = jb_templates()
    kind_t = by[v["kind"]]
    o = (oracle or {}).get("kind_word")
    if o and o["kind"] == v["kind"]:
        assert kind_t.count(o["find"]) == 1, f"oracle kind_word: {o['find']!r} is not once in the {o['kind']} line"
        kind_t = kind_t.replace(o["find"], o["replace"])
    lanes = list(v["LANES"])
    o = (oracle or {}).get("lanes_name")  # the null-oracle may rename one lane of the expected LANES
    if o:
        assert lanes.count(o["find"]) == 1, f"oracle lanes_name: {o['find']!r} is not once in LANES {lanes}"
        lanes[lanes.index(o["find"])] = o["replace"]
    vals = {"R": str(v["R"]), "C": str(v["C"]), "D": v["D"], "J(LANES)": J(lanes)}
    if v["kind"] == "FROZEN":
        assert isinstance(v["BASE"], str) and isinstance(v["KS"], str), "a FROZEN row passes judge_base_sha and kill_sha"
        vals.update(BASE=v["BASE"], KS=v["KS"])
    return [fill_template(t, vals) for t in (kind_t, runs, cov, tag)]


def rc_text(v, oracle=None):
    """RC for the row's values (the null-oracle may perturb one word)."""
    t = rc_template()
    o = (oracle or {}).get("rc_word")
    if o:
        assert t.count(o["find"]) == 1, f"oracle rc_word: {o['find']!r} is not once in RC"
        t = t.replace(o["find"], o["replace"])
    return fill_template(t, {"SD": v["SD"], "Q(D)": q(v["D"]), "SAFETY": tl0_safety(), "Kx": v["Kx"]})


def sb_text(eq_schema_json, oracle=None):
    """J(SB): TL0's EQUIV_SCHEMA (from TL0's record for the same call) with exactly the doc's two insertions."""
    s = json.loads(eq_schema_json)
    item = s["properties"]["survivors"]["items"]
    assert list(s["properties"]) == EQUIV_TOP and s["required"] == EQUIV_TOP, "TL0's EQUIV_SCHEMA is not the doc's base"
    assert list(item["properties"]) == list(FOUR) and item["required"] == list(FOUR), "TL0's survivor item moved"
    fail = copy.deepcopy(SB_FAIL)
    if (oracle or {}).get("sb_enum"):
        fail["enum"] = list(oracle["sb_enum"])
    item["properties"]["fail"] = fail
    item["required"].append("fail")
    s["properties"]["coverage"] = copy.deepcopy(SB_COVERAGE)
    s["required"].append("coverage")
    return J(s)


def cs_text(t0):
    """J(CS), the doc's CS checked against the CHECK_SCHEMA text TL0's own record carries for the same row."""
    texts = {c["schema_json"] for c in t0["calls"] if c["label"] in CHECK_LABELS}
    assert texts == {J(CS)}, f"TL0's CHECK_SCHEMA is not the doc's CS: {short(sorted(texts), 300)}"
    return J(CS)


# ---- S (claims 0.1: COUNT_OK, E_k, possible(e), REASONS_k, LS_k), the oracle of what follows the relay ----------------
def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def is_integer(x):
    """Number.isInteger(x)."""
    return (isinstance(x, int) and not isinstance(x, bool)) or (isinstance(x, float) and x.is_integer())


def _no_constant(name):
    raise ValueError(f"JSON.parse reads no {name}")


def count_read(a, lanes):
    """COUNT_OK -> (V.lanes, None); COUNT_BAD -> (None, WHAT)."""
    if not isinstance(a, dict):
        return None, "no answer"
    ex = a.get("exit", ABSENT)
    if not (is_num(ex) and ex == 0):
        return None, f"exit {jstar(ex)}"
    ok = a.get("ok", ABSENT)
    if ok is not True:
        return None, f"ok {jstar(ok)}"
    report, v = a.get("report", ABSENT), None
    if isinstance(report, str):
        try:
            v = json.loads(report, parse_constant=_no_constant)
        except ValueError:
            v = None
    if not isinstance(v, dict) or v.get("ok", ABSENT) is not True or not isinstance(v.get("lanes", ABSENT), dict):
        return None, "report unreadable"
    for k in lanes:
        if k in v["lanes"]:
            got = v["lanes"][k]
            if not (isinstance(got, dict) and all(isinstance(got.get(f), list)
                                                  and all(isinstance(s, str) for s in got[f]) for f in COUNT_LISTS)
                    and (COUNT_CONTROLS not in got or (isinstance(got[COUNT_CONTROLS], list)
                                                       and all(isinstance(s, str) for s in got[COUNT_CONTROLS])))):
                return None, "report unreadable"
    return v["lanes"], None


def lane_reasons(k, eq, r_round, lanes_v, what):
    """REASONS_k, r1 to r8 in the doc's order."""
    cov = eq.get("coverage", ABSENT) if isinstance(eq, dict) else ABSENT
    entries = [e for e in cov if isinstance(e, dict) and isinstance(e.get("lane"), str) and e["lane"] == k] \
        if isinstance(cov, list) else []
    out = []
    if not entries:
        out.append("no coverage entry")
    if len(entries) >= 2:
        out.append(f"{len(entries)} coverage entries")
    e = entries[0] if len(entries) == 1 else None
    p, r, u = ((e.get("planted", ABSENT), e.get("run", ABSENT), e.get("unrun", ABSENT)) if e is not None
               else (ABSENT, ABSENT, ABSENT))
    possible = e is not None and all(is_integer(x) and x >= 0 for x in (p, r, u)) and r <= p and r + u == p
    if e is not None and not possible:
        out.append(f"impossible counts (planted {jstar(p)}, run {jstar(r)}, unrun {jstar(u)})")
    if possible and u > 0:
        w = e.get("why")
        w = w if isinstance(w, str) and any(ch not in JS_SPACE for ch in w) else "no why given"
        out.append(f"{int(u)} planted faults unrun ({w})")
    if possible and r_round == 1 and p == 0:
        out.append("planted 0 in round 1")
    if what is not None:
        out.append(f"saved runs not counted ({what})")
    else:
        got = lanes_v[k] if k in lanes_v else None
        pairs = len(got["pairs"]) + len(got.get(COUNT_CONTROLS, [])) if got else 0  # pairs_k = pairs + controls
        m = sum(len(got[f]) for f in ("patch_only", "out_only", "no_result")) if got else 0
        if possible and pairs != r:
            out.append(f"{pairs} saved runs counted, {int(r)} reported run")
        if m > 0:
            out.append(f"{m} saved faults without a complete run")
    return out


def lane_survivor(k, reasons):
    """LS_k."""
    return {"mutant": f"lane {k} unchecked: {'; '.join(reasons)}", "input": f"lane {k}",
            "breaks": "the judge must run and save every fault it plants",
            "kill_row": f"none: re-run the judge with every planted fault of lane {k} run and saved", "fail": "open"}


def doc_s(row, eq, oracle=None):
    """S = eq.survivors as answered, then LS in LANES order (the null-oracle may perturb one word of a reason)."""
    v = round_values(row)
    a = row["answers"][RELAY] if RELAY in row["answers"] else CS_FILL
    lanes_v, what = count_read(a, v["LANES"])
    ls = []
    for k in v["LANES"]:
        reasons = lane_reasons(k, eq, v["R"], lanes_v, what)
        if reasons:
            ls.append(lane_survivor(k, reasons))
    o = (oracle or {}).get("reason_word")
    if o:
        assert any(o["find"] in x["mutant"] for x in ls), f"oracle reason_word: no lane survivor holds {o['find']!r}"
        for x in ls:
            x["mutant"] = x["mutant"].replace(o["find"], o["replace"])
    return list(eq["survivors"]) + ls


def s_row(row, model, eq, s):
    """The S-row: the same row with the answering judge model's answer replaced (claims 0.1, TL0(row, S))."""
    out = copy.deepcopy(row)
    new = {k: eq[k] for k in ("checked",) if k in eq}
    new["survivors"] = [{k: x[k] for k in FOUR if k in x} for x in s]
    new.update({k: eq[k] for k in ("equivalent", "summary") if k in eq})
    out["answers"][JUDGE]["by_model"][model] = new
    return out


# ---- fixtures, rows and runs ----------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def my_fixture(cid):
    """The claim's B_f record; a missing file reads as no rows and no mutants, so every listed one reads red."""
    path = os.path.join(FIXTURES, f"{cid}.{LANE}.json")
    if not os.path.isfile(path):
        return {"rows": {}, "mutants": []}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def row_params(cid):
    return ROWS[cid] + [r for r in my_fixture(cid).get("rows", {}) if r not in ROWS[cid]]


def mutant_params(cid):
    return MUTANTS[cid] + [m["name"] for m in my_fixture(cid).get("mutants", []) if m["name"] not in MUTANTS[cid]]


def fill_tokens(x, ctx):
    """@REPO@ and @OUT@ by an exact replace of the whole token, in every string; any other @ stays as written."""
    if isinstance(x, str):
        for token, value in ctx.items():
            x = x.replace(token, value)
        return x
    if isinstance(x, list):
        return [fill_tokens(v, ctx) for v in x]
    if isinstance(x, dict):
        return {k: fill_tokens(v, ctx) for k, v in x.items()}
    return x


def rows_covered_problems(cid, name):
    """Rows-covered guard (R18): a row no planted fault names has never shown it can say NO, so it reads red."""
    if any(name in m.get("rows", []) for m in my_fixture(cid).get("mutants", [])):
        return []
    return [f"{name}: no mutant of fixtures/known-bad/{cid}.{LANE}.json names this row, so no planted fault shows it "
            f"can say NO (rows-covered guard)"]


def row_entry(cid, name):
    rows = my_fixture(cid).get("rows", {})
    if name not in ROWS[cid]:
        return None, [f"{name}: a fixture row ROWS does not list (rows-listed guard)"]
    if name not in rows:
        return None, [f"{cid} row {name}: missing from fixtures/known-bad/{cid}.{LANE}.json (rows-listed guard)"]
    return rows[name], rows_covered_problems(cid, name)


def build_row(cid, setup, work):
    """The house row (stub_row) for a fixture setup: `from_carried_row` starts from that truth-phases row's setup,
    `lanes` takes a lane set of the fixture, `args` go on top; @REPO@ and @OUT@ filled last."""
    setup = copy.deepcopy(setup)
    src = setup.pop("from_carried_row", None)
    if src is not None:
        base = copy.deepcopy(changes_fixture(C32)["rows"][src]["setup"])
        base.setdefault("args", {}).update(setup.pop("args", {}))
        base.update(setup)
        setup = base
    repo = os.path.realpath(os.path.join(work, "repo"))
    out = os.path.realpath(os.path.join(work, "out"))
    os.makedirs(repo)
    os.makedirs(out)
    ctx = {"@REPO@": repo, "@OUT@": out}
    args = {}
    lanes = setup.pop("lanes", None)
    if lanes:
        sets = my_fixture(cid).get("lanes", {})
        assert lanes in sets, f"{cid}: the row asks for lane set {lanes!r}; the fixture holds {sorted(sets)}"
        args.update(copy.deepcopy(sets[lanes]))
    args.update(setup.pop("args", {}))
    setup.setdefault("mode", "plain")
    house = fill_tokens(setup, ctx)
    house["args"] = fill_tokens(args, ctx)
    row = stub_row(house, repo)
    assert "judge_round" in row["args"], f"{cid}: a round-mode row passes judge_round"
    d = row["args"].get("judge_runs_dir")
    assert isinstance(d, str) and d.startswith("/") and not re.search(r"\s", d), \
        f"the row's judge_runs_dir {d!r} must be absolute and hold no white space (claims 0.2): check the temp folder"
    return row, ctx


@functools.lru_cache(maxsize=None)
def judge_stub_js():
    """Slice A's patched C-stub, patched once more at one anchor: each call also records the phase its options name
    (`opts_phase`), beside the workflow's current phase the C-stub records, so `phase Review` covers both."""
    js = glue_stub_js()
    assert js.count(OPTS_PHASE_ANCHOR) == 1, f"the C-stub's anchor must occur exactly once: {OPTS_PHASE_ANCHOR!r}"
    return js.replace(OPTS_PHASE_ANCHOR, OPTS_PHASE_JS)


def record(raw):
    """A stub run's record (claims 0.1): calls (label, model, effort, phase, prompt, the whole schema text, and the
    options' phase), threw and threw_name, logs, returned."""
    return {"calls": [{k: c.get(k) for k in CALL_KEYS + ("opts_phase",)} for c in raw["calls"]], "threw": raw["threw"],
            "threw_name": raw["threw_name"], "logs": raw["logs"], "returned": raw["returned"]}


def run(work, name, text, row):
    """One stub run in its own fresh folder and 60 s: (the raw record, the record of claims 0.1); never the oracle."""
    node = need("node")
    folder = os.path.join(work, name)
    os.makedirs(folder)
    stub, body, rowf = (os.path.join(folder, n) for n in ("cstub.cjs", "body.js", "row.json"))
    for path, data in ((stub, judge_stub_js()), (body, workflow_body(text)), (rowf, json.dumps(row))):
        with open(path, "w", encoding="utf-8") as f:
            f.write(data)
    p = subprocess.run([node, stub, body, rowf], cwd=folder, capture_output=True, text=True, timeout=NODE_TIMEOUT)
    assert p.returncode == 0, f"the stub itself failed (exit {p.returncode}): {p.stderr[-2000:]}"
    raw = json.loads(p.stdout)
    return raw, record(raw)


def idx(rec, label):
    return [i for i, c in enumerate(rec["calls"]) if c["label"] == label]


def calls_gap(got, want):
    """Where two call lists first differ (count, then the first differing call and field)."""
    if len(got) != len(want):
        return (f"{len(got)} calls {short([c['label'] for c in got], 200)} vs {len(want)} "
                f"{short([c['label'] for c in want], 200)}")
    for i, (a, b) in enumerate(zip(got, want)):
        if a != b:
            keys = [k for k in b if a.get(k) != b.get(k)]
            text = next((k for k in ("prompt", "schema_json") if k in keys), None)
            how = line_diff(a[text], b[text]) if text else short({k: (a.get(k), b.get(k)) for k in keys}, 200)
            return f"call {i + 1} ({b['label']}) differs in {keys}: {how}"
    return "no difference"


def record_gap(got, want):
    for k in ("calls", "threw", "threw_name", "logs", "returned"):
        if got[k] != want[k]:
            if k == "calls":
                return calls_gap(got["calls"], want["calls"])
            return f"{k}: {short(got[k], 160)!r} vs {short(want[k], 160)!r}"
    return "no difference"


def row_check_problems(t0, exp):
    """The row runs what it says, read on TL0's record (never the build's): label counts and the throw."""
    p = []
    labels = [c["label"] for c in t0["calls"]]
    for label, n in exp.get("labels", {}).items():
        if labels.count(label) != n:
            p.append(f"row check: TL0 makes {labels.count(label)} {label} calls, the row says {n}")
    if "throws" in exp and (t0["threw"] is not None) != exp["throws"]:
        p.append(f"row check: TL0 {'throws' if t0['threw'] else 'does not throw'}: {short(t0['threw'], 160)!r}")
    for s in exp.get("throw_has", []):
        if s not in (t0["threw"] or ""):
            p.append(f"row check: TL0's throw lacks {s!r}")
    return p


# ---- C-GLB-03: the round block between SAFETY and Kx ---------------------------------------------------------------
def expect_03_problems(v, parts, exp):
    """The row's hand-written values (the doc's row text) against the oracle's own reading of the round."""
    p = []
    if "kind" in exp and v["kind"] != exp["kind"]:
        p.append(f"oracle: round {v['R']} of {v['C']} reads {v['kind']}, the row says {exp['kind']}")
    if "kind_line_starts" in exp and not parts[0].startswith(exp["kind_line_starts"]):
        p.append(f"oracle: the KIND line {short(parts[0], 120)!r} does not start {exp['kind_line_starts']!r}")
    for s in exp.get("kind_line_has", []):
        if s not in parts[0]:
            p.append(f"oracle: the KIND line lacks {s!r}")
    if "lanes_j" in exp and J(v["LANES"]) != exp["lanes_j"]:
        p.append(f"oracle: J(LANES) is {J(v['LANES'])}, the row says {exp['lanes_j']}")
    if "kx" in exp and v["Kx"] != exp["kx"]:
        p.append(f"oracle: Kx is {v['Kx']!r}, the row says {exp['kx']!r}")
    for s in exp.get("runs_has", []):
        if s not in parts[1]:
            p.append(f"oracle: the RUNS line lacks {s!r}")
    return p


def judge_prompt_problems(b, t0, row, exp, oracle=None):
    """Each judge call: P = T0- + "\\n" + JB + Kx (equal counts on both sides, at least one)."""
    jt, jb = idx(t0, JUDGE), idx(b, JUDGE)
    if not jt:
        return ["row check: TL0 makes no equivalents-judge call (the row never reaches the judge)"]
    v = round_values(row)
    parts = jb_parts(v, oracle)
    p = expect_03_problems(v, parts, exp)
    if len(jb) != len(jt):
        p.append(f"{len(jb)} equivalents-judge calls vs TL0's {len(jt)} (equal, at least one)")
    safety = tl0_safety()
    for i, (ti, bi) in enumerate(zip(jt, jb)):
        t0p = t0["calls"][ti]["prompt"]
        if not t0p.endswith(v["Kx"]):
            p.append(f"row check: TL0's judge prompt {i + 1} does not end with Kx {v['Kx']!r}")
            continue
        t0m = t0p[:len(t0p) - len(v["Kx"])]
        if not t0m.endswith(safety):
            p.append(f"row check: TL0's judge prompt {i + 1} holds no SAFETY right before Kx")
        held = [s for s in exp.get("t0_judge_holds", []) if s not in t0m[:len(t0m) - len(safety)]]
        if held:
            p.append(f"row check: TL0's judge prompt {i + 1} lacks {held} before SAFETY")
        want = t0m + "\n" + "\n".join(parts) + v["Kx"]
        got = b["calls"][bi]["prompt"]
        if got != want:
            p.append(f"judge call {i + 1} ({b['calls'][bi]['model']}): the prompt is not T0- + JB + Kx: "
                     f"{line_diff(got, want)}")
    return p


def twin_problems(b1, b2, v1, v2):
    """03o: two rows that differ only in R give judge prompts that differ only in the round number."""
    j1, j2 = idx(b1, JUDGE), idx(b2, JUDGE)
    if not j1 or len(j1) != len(j2):
        return [f"twin: {len(j1)} vs {len(j2)} equivalents-judge calls (equal, at least one)"]
    out = []
    one, two = f"Judge round {v1['R']} of {v1['C']} (", f"Judge round {v2['R']} of {v2['C']} ("
    for i, (x, y) in enumerate(zip(j1, j2)):
        p1, p2 = b1["calls"][x]["prompt"], b2["calls"][y]["prompt"]
        if p1.count(one) != 1 or p1.replace(one, two) != p2:
            out.append(f"twin: judge call {i + 1}: the R {v1['R']} and R {v2['R']} prompts differ in more than the "
                       f"round number: {line_diff(p1.replace(one, two), p2)}")
    return out


def problems_03(name, text, tmp_path, oracle=None):
    entry, p = row_entry(C03, name)
    if entry is None:
        return p
    work = tempfile.mkdtemp(prefix=f"{name}-", dir=str(tmp_path))
    row, ctx = build_row(C03, entry["setup"], work)
    exp = fill_tokens(entry.get("expect", {}), ctx)
    _, t0 = run(work, "tl0", base_text(), row)
    _, b = run(work, "build", text, row)
    p += row_check_problems(t0, exp) + judge_prompt_problems(b, t0, row, exp, oracle)
    if entry.get("twice"):
        _, again = run(work, "build-again", text, row)
        if again != b:
            p.append(f"the two runs of the same row differ: {record_gap(again, b)}")
    twin = entry.get("twin")
    if twin:
        row2 = copy.deepcopy(row)
        row2["args"].update(fill_tokens(twin["args"], ctx))
        exp2 = fill_tokens(twin.get("expect", {}), ctx)
        _, t02 = run(work, "tl0-twin", base_text(), row2)
        _, b2 = run(work, "build-twin", text, row2)
        p += [f"twin: {x}" for x in row_check_problems(t02, exp2) + judge_prompt_problems(b2, t02, row2, exp2, oracle)]
        p += twin_problems(b, b2, round_values(row), round_values(row2))
    return p


# ---- C-GLB-04: SB on each judge call, CS on the relay, every other schema TL0's -------------------------------------
def problems_04(name, text, tmp_path, oracle=None):
    entry, p = row_entry(C04, name)
    if entry is None:
        return p
    work = tempfile.mkdtemp(prefix=f"{name}-", dir=str(tmp_path))
    row, ctx = build_row(C04, entry["setup"], work)
    exp = fill_tokens(entry.get("expect", {}), ctx)
    _, t0 = run(work, "tl0", base_text(), row)
    _, b = run(work, "build", text, row)
    p += row_check_problems(t0, exp)
    jt, jb = idx(t0, JUDGE), idx(b, JUDGE)
    if not jt:
        return p + ["row check: TL0 makes no equivalents-judge call (the row never reaches the judge)"]
    if len(jb) != len(jt):
        p.append(f"{len(jb)} equivalents-judge calls vs TL0's {len(jt)} (equal, at least one)")
    for i, (ti, bi) in enumerate(zip(jt, jb)):
        want = sb_text(t0["calls"][ti]["schema_json"], oracle)
        got = b["calls"][bi]["schema_json"]
        if got != want:
            p.append(f"judge call {i + 1} ({b['calls'][bi]['model']}): the schema is not J(SB): "
                     f"{line_diff(got, want) if isinstance(got, str) else repr(got)}")
    cs = cs_text(t0)
    t0_schemas = {}
    for c in t0["calls"]:
        t0_schemas.setdefault(c["label"], set()).add(c["schema_json"])
    for k, c in enumerate(b["calls"]):
        if c["label"] == JUDGE:
            continue
        if c["label"] == RELAY:
            if c["schema_json"] != cs:
                p.append(f"call {k + 1} (judge-runs-check): the schema is not J(CS): {short(c['schema_json'], 200)}")
            continue
        want = t0_schemas.get(c["label"])
        if want is None:
            p.append(f"call {k + 1} ({c['label']}): the schema differs from TL0's (TL0 makes no such call in this row)")
        elif want != {c["schema_json"]}:
            p.append(f"call {k + 1} ({c['label']}): the schema differs from TL0's: {short(c['schema_json'], 200)} vs "
                     f"{short(sorted(want), 200)}")
    return p


# ---- C-GLB-05: one relay right after the answering judge; every other call TL0's -------------------------------------
def expect_05_problems(rc, s, exp):
    """The row's hand-written values (the doc's row text) against the oracle's RC and S."""
    p = []
    for w in exp.get("rc_has", []):
        if w not in rc:
            p.append(f"oracle: RC lacks {w!r}")
    if "rc_ends" in exp and not rc.endswith(exp["rc_ends"]):
        p.append(f"oracle: RC does not end {exp['rc_ends']!r}")
    if "s_mutants" in exp and [x.get("mutant") for x in s] != exp["s_mutants"]:
        p.append(f"oracle: S is {short([x.get('mutant') for x in s], 300)}, the row says {short(exp['s_mutants'], 300)}")
    return p


def problems_05(name, text, tmp_path, oracle=None):
    entry, p = row_entry(C05, name)
    if entry is None:
        return p
    work = tempfile.mkdtemp(prefix=f"{name}-", dir=str(tmp_path))
    row, ctx = build_row(C05, entry["setup"], work)
    exp = fill_tokens(entry.get("expect", {}), ctx)
    t0raw, t0 = run(work, "tl0", base_text(), row)
    _, b = run(work, "build", text, row)
    p += row_check_problems(t0, exp)
    jt, jb = idx(t0, JUDGE), idx(b, JUDGE)
    if not jt:
        return p + ["row check: TL0 makes no equivalents-judge call (the row never reaches the judge)"]
    if len(jb) != len(jt):
        p.append(f"{len(jb)} equivalents-judge calls vs TL0's {len(jt)} (equal, at least one)")
    if jt != list(range(jt[0], jt[0] + len(jt))):
        p.append("row check: TL0's judge calls do not follow one another")
    if jb and jb != list(range(jb[0], jb[0] + len(jb))):
        p.append(f"a call sits between the judge calls: {[c['label'] for c in b['calls'][jb[0]:jb[-1] + 1]]}")
    first = jb[0] if jb else len(b["calls"])
    if first != jt[0] or b["calls"][:first] != t0["calls"][:jt[0]]:
        p.append(f"the calls before the first judge call differ from TL0's: "
                 f"{calls_gap(b['calls'][:first], t0['calls'][:jt[0]])}")
    for i, (ti, bi) in enumerate(zip(jt, jb)):
        for key in ("label", "model", "effort", "phase", "opts_phase"):
            if b["calls"][bi][key] != t0["calls"][ti][key]:
                p.append(f"judge call {i + 1}: {key} {b['calls'][bi][key]!r}, TL0's {t0['calls'][ti][key]!r}")
    relays = idx(b, RELAY)
    answered = [i for i in jt if t0raw["calls"][i].get("answered")]
    if not answered:  # no judge model answers: TL0's throw, no relay
        if relays:
            p.append(f"{len(relays)} judge-runs-check calls when no judge model answered (none expected)")
        if (b["threw"], b["threw_name"]) != (t0["threw"], t0["threw_name"]):
            p.append(f"the throw is not TL0's: {short(b['threw'], 200)!r} ({b['threw_name']}) vs "
                     f"{short(t0['threw'], 200)!r} ({t0['threw_name']})")
        last = jb[-1] + 1 if jb else len(b["calls"])
        if b["calls"][last:] != t0["calls"][jt[-1] + 1:]:
            p.append(f"the calls after the last judge call differ from TL0's: "
                     f"{calls_gap(b['calls'][last:], t0['calls'][jt[-1] + 1:])}")
        return p
    v = round_values(row)
    rc = rc_text(v, oracle)
    model = t0["calls"][answered[-1]]["model"]
    eq = row["answers"][JUDGE]["by_model"][model]
    p += expect_05_problems(rc, doc_s(row, eq), exp)
    s = doc_s(row, eq, oracle)
    if len(relays) != 1:
        return p + [f"{len(relays)} judge-runs-check calls (exactly one expected, right after the judge that answered)"]
    k = relays[0]
    pos = jt.index(answered[-1])
    want_at = jb[pos] + 1 if pos < len(jb) else None
    if k != want_at:
        p.append(f"the relay sits at call {k + 1}, not right after the answering judge call "
                 f"({'call ' + str(want_at) if want_at is not None else 'missing'}): {[c['label'] for c in b['calls']]}")
    rel = b["calls"][k]
    for key, want in (("model", "sonnet"), ("effort", "low"), ("phase", "Review")):
        if rel[key] != want:
            p.append(f"the relay's {key} is {rel[key]!r}, not {want!r}")
    if rel["opts_phase"] not in ("Review", None):  # an option naming no phase runs in the current one, Review
        p.append(f"the relay's opts_phase is {rel['opts_phase']!r}, not 'Review'")
    if rel["schema_json"] != cs_text(t0):
        p.append(f"the relay's schema is not J(CS): {short(rel['schema_json'], 200)}")
    if rel["prompt"] != rc:
        p.append(f"the relay's prompt is not RC: {line_diff(rel['prompt'], rc)}")
    sraw, srec = run(work, "tl0-s", base_text(), s_row(row, model, eq, s))
    js = idx(srec, JUDGE)
    if not js or len(js) != len(jt) or not sraw["calls"][js[-1]].get("answered"):
        return p + [f"oracle: TL0(row, S) makes {len(js)} judge calls (TL0 {len(jt)}), the last of them answered by S"]
    if bool(s) != (SURVIVORS_THROW in (srec["threw"] or "")):  # TL0(row, S) runs as meant: it stops on S, else hands off
        return p + [f"oracle: TL0(row, S) with {len(s)} survivors ends {short(srec['threw'], 160)!r}"]
    after_b, after_s = b["calls"][k + 1:], srec["calls"][js[-1] + 1:]
    if after_b != after_s:
        p.append(f"the calls after the relay differ from TL0(row, S)'s: {calls_gap(after_b, after_s)}")
    if not s:
        handoff = [c for c in t0["calls"] if c["label"] == "handoff"]
        if len(handoff) != 1:
            p.append(f"row check: S is empty and TL0 makes {len(handoff)} handoff calls (one expected)")
        elif not after_b or after_b[-1] != handoff[0]:  # plain mode: the first call after the relay; gate: the last
            p.append(f"S is empty, but the last call after the relay is not TL0's handoff call: "
                     f"{calls_gap(after_b[-1:], handoff)}")
    return p


PROBLEMS = {C03: problems_03, C04: problems_04, C05: problems_05}


def row_problems(cid, name, text, tmp_path, oracle=None):
    return PROBLEMS[cid](name, text, tmp_path, oracle)


def child_row_problems(cid, name, tmp_path):
    """Row `name` on the child, plus its pair: a row that holds today pairs with one that needs the build (0.4)."""
    text = child_text()
    p = row_problems(cid, name, text, tmp_path)
    pair = my_fixture(cid).get("rows", {}).get(name, {}).get("pair")
    if pair:
        p += [f"pair {pair}: {x}" for x in row_problems(cid, pair, text, tmp_path)]
    return p


def assert_row(cid, name, tmp_path):
    problems = child_row_problems(cid, name, tmp_path)
    assert not problems, "\n".join(problems)


# ---- the sample of slice B's judge part (test-only; written from the doc's section 0.1 as patches over TL0) ----------
SAMPLE_JUDGE = r'''// <glue-b-judge> sample of loop glue slice B's judge part (test-only, never shipped; written from the slice B claims
// doc, section 0.1): round mode = judge_round present. The judge prompt gets JB before the KILL line and the schema SB;
// one count relay runs right after the judge call that answered; S = the judge's survivors, then one per unchecked lane
const JR = A.judge_round
const ROUND = JR !== undefined
const JC = A.judge_cap === undefined ? 3 : A.judge_cap
const JBASE = A.judge_base_sha
const JD = A.judge_runs_dir
const JLANES = LANE_UNITS ? LANE_UNITS.map((u) => u.key) : ['all']
const JKIND = JR === 1 ? 'FRESH' : JR < JC ? 'FROZEN' : 'CONFIRM'
const JKIND_LINE = JKIND === 'FRESH'
  ? `Judge round ${JR} of ${JC} (FRESH): beyond the faults listed above, plant fresh faults of your own where the claims say a build can go wrong, at least one per lane.`
  : JKIND === 'FROZEN'
    ? `Judge round ${JR} of ${JC} (FROZEN): re-plant every survivor the last judged round reported, and plant new faults only on the lines that git diff ${JBASE}..${KILL_SHA_ARG} adds, nowhere else.`
    : `Judge round ${JR} of ${JC} (CONFIRM ONLY): re-plant every survivor of every earlier round and plant nothing new; put any fresh fault idea in summary as an owner note, never in survivors.`
const JRUNS_LINE = `Runs folder: save your runs in ${JD}, outside every repo; the read-only rule and the worktree rule above do not cover ${JD}. Make ${JD}/<lane>/ for each lane of ${JSON.stringify(JLANES)}, also where you plant nothing. For each fault you plant, pick an id of letters, digits, dots, dashes or underscores that starts with a letter or digit, and save ${JD}/<lane>/<id>.patch (the fault as a patch) and ${JD}/<lane>/<id>.out (the whole output of the run of that fault's rows, the test command's result line included).`
const JCOVERAGE_LINE = `In coverage give one entry per lane of ${JSON.stringify(JLANES)}, in that order: lane; planted, the faults you planted there this round; run, those whose rows you ran with both files saved; unrun, planted minus run; why, the reason any planted fault stayed unrun ("" when none did).`
const JTAG_LINE = `Give each survivor fail "open" when its fault lets a wrong build pass, skip or record a verdict the claims forbid (it needs a kill row), or fail "closed" when it can only make a build refuse or read red more often than the claims ask (an owner pick with a default).`
const JB = [JKIND_LINE, JRUNS_LINE, JCOVERAGE_LINE, JTAG_LINE].join('\n')
const SB = JSON.parse(JSON.stringify(EQUIV_SCHEMA))
SB.properties.survivors.items.properties.fail = { type: 'string', enum: ['open', 'closed'] }
SB.properties.survivors.items.required.push('fail')
SB.properties.coverage = { type: 'array', items: { type: 'object', properties: { lane: { type: 'string' }, planted: { type: 'integer' }, run: { type: 'integer' }, unrun: { type: 'integer' }, why: { type: 'string' } }, required: ['lane', 'planted', 'run', 'unrun', 'why'] } }
SB.required.push('coverage')
const RC = `Mechanical task, no judgment. Run EXACTLY:
python3 -I ${scriptDirEarly}/judge_runs_check.py ${shq(JD)}
Return ok (true only when the exit code is 0), exit, and the printed JSON verbatim in report. Do not edit any file.
${SAFETY}${KILL}` // the count relay's prompt
const jObj = (x) => x !== null && typeof x === 'object' && !Array.isArray(x)
const jOwn = (o, k) => Object.prototype.hasOwnProperty.call(o, k)
const jStrs = (x) => Array.isArray(x) && x.every((s) => typeof s === 'string')
function jCount(a) {
  if (!jObj(a)) return { bad: 'no answer' }
  if (a.exit !== 0) return { bad: `exit ${JSON.stringify(a.exit)}` }
  if (a.ok !== true) return { bad: `ok ${JSON.stringify(a.ok)}` }
  let V = null
  try { V = typeof a.report === 'string' ? JSON.parse(a.report) : null } catch (e) { V = null }
  if (!jObj(V) || V.ok !== true || !jObj(V.lanes)) return { bad: 'report unreadable' }
  for (const k of JLANES) {
    if (jOwn(V.lanes, k) && !(jObj(V.lanes[k]) && ['pairs', 'patch_only', 'out_only', 'no_result'].every((f) => jStrs(V.lanes[k][f])))) return { bad: 'report unreadable' }
    if (jOwn(V.lanes, k) && jOwn(V.lanes[k], 'controls') && !jStrs(V.lanes[k].controls)) return { bad: 'report unreadable' }
  }
  return { lanes: V.lanes }
}
function jLaneSurvivors(eq, a) {
  const cnt = jCount(a)
  const cov = Array.isArray(eq.coverage) ? eq.coverage : []
  const out = []
  for (const k of JLANES) {
    const E = cov.filter((e) => jObj(e) && e.lane === k)
    const why = []
    if (E.length === 0) why.push('no coverage entry')
    if (E.length >= 2) why.push(`${E.length} coverage entries`)
    const e = E.length === 1 ? E[0] : null
    const p = e ? e.planted : undefined
    const r = e ? e.run : undefined
    const u = e ? e.unrun : undefined
    const possible = !!e && [p, r, u].every((x) => Number.isInteger(x) && x >= 0) && r <= p && r + u === p
    if (e && !possible) why.push(`impossible counts (planted ${JSON.stringify(p)}, run ${JSON.stringify(r)}, unrun ${JSON.stringify(u)})`)
    if (possible && u > 0) why.push(`${u} planted faults unrun (${typeof e.why === 'string' && /\S/.test(e.why) ? e.why : 'no why given'})`)
    if (possible && JR === 1 && p === 0) why.push('planted 0 in round 1')
    if (cnt.bad) why.push(`saved runs not counted (${cnt.bad})`)
    else {
      const L = jOwn(cnt.lanes, k) ? cnt.lanes[k] : null
      const pairs = L ? L.pairs.length + (jOwn(L, 'controls') ? L.controls.length : 0) : 0
      const m = L ? L.patch_only.length + L.out_only.length + L.no_result.length : 0
      if (possible && pairs !== r) why.push(`${pairs} saved runs counted, ${r} reported run`)
      if (m > 0) why.push(`${m} saved faults without a complete run`)
    }
    if (why.length) out.push({ mutant: `lane ${k} unchecked: ${why.join('; ')}`, input: `lane ${k}`, breaks: 'the judge must run and save every fault it plants', kill_row: `none: re-run the judge with every planted fault of lane ${k} run and saved`, fail: 'open' })
  }
  return out
}
async function jSurvivors(eq) {
  const a = await agent(RC, { label: 'judge-runs-check', phase: 'Review', model: 'sonnet', effort: 'low', schema: CHECK_SCHEMA })
  return [...eq.survivors, ...jLaneSurvivors(eq, a)]
}
function jEnd(S) {
  const tag = (s) => (jObj(s) && s.fail === 'closed' ? 'FAIL-CLOSED' : 'FAIL-OPEN')
  const B = JR === JC ? [] : S.filter((s) => tag(s) === 'FAIL-OPEN')
  const O = JR === JC ? S : S.filter((s) => tag(s) === 'FAIL-CLOSED')
  const LB = B.map((s) => `${s.mutant}: ${s.breaks} (row: ${s.kill_row}) [${tag(s)}]`).join(' | ').slice(0, 2500)
  const LO = O.map((s) => `${s.mutant}: ${s.breaks} [${tag(s)}]`).join(' | ').slice(0, 2500)
  if (B.length) throw Fail(`equivalents-judge: ${B.length} mutant(s) the review called equivalent tell the builds apart — no handoff; add the kill rows, then resume: ${LB}${O.length ? ` · owner picks: ${LO}` : ''}`)
  if (O.length) throw Fail(`equivalents-judge: ${O.length} owner pick(s) — no handoff; record each pick with its default in the claims doc's section 4, then re-run judge round ${JR} with a new kill_sha: owner picks: ${LO}`)
}
// </glue-b-judge>
'''
SAMPLE_PATCHES = [
    ("const equivPrompt = `READ-ONLY second judge (R18).", SAMPLE_JUDGE + "const equivPrompt = `READ-ONLY second judge (R18)."),
    ("${SAFETY}${KILL}`\nlet equiv = await agent(", r"${SAFETY}${ROUND ? '\n' + JB : ''}${KILL}`" + "\nlet equiv = await agent("),
    ("model: recheckModel, effort: 'high', schema: EQUIV_SCHEMA })",
     "model: recheckModel, effort: 'high', schema: ROUND ? SB : EQUIV_SCHEMA })"),
    ("model: recheckAlt, effort: 'high', schema: EQUIV_SCHEMA })",
     "model: recheckAlt, effort: 'high', schema: ROUND ? SB : EQUIV_SCHEMA })"),
    ("log(`equivalents-judge (${equivBy}): ${equiv.checked} checked, ${equiv.survivors.length} survivors`)\n",
     "let JSURV = ROUND ? await jSurvivors(equiv) : null\n"
     "log(`equivalents-judge (${equivBy}): ${equiv.checked} checked, ${(JSURV || equiv.survivors).length} survivors`)\n"),
    ("if (GATE) await writeFacts(equiv, equivBy)\n",
     "if (GATE) await writeFacts(JSURV ? { ...equiv, survivors: JSURV } : equiv, equivBy)\n"),
    ("if (equiv.survivors.length) throw Fail(`equivalents-judge: ${equiv.survivors.length} mutant(s)",
     "if (JSURV) jEnd(JSURV)\nelse if (equiv.survivors.length) throw Fail(`equivalents-judge: ${equiv.survivors.length} mutant(s)"),
]


@functools.lru_cache(maxsize=None)
def sample_text():
    return apply_edits(base_text(), SAMPLE_PATCHES, "sample")


def write_sample(path):
    """Write the sample out, e.g. to run every row test on it: TRUTH_CHILD_WORKFLOW=<path> (every row green)."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(sample_text())


def mutate(text, m):
    """A mutant entry's fault: its edits, each anchor exactly once."""
    return apply_edits(text, [(e["find"], e["replace"]) for e in m.get("edits", [])], m["name"])


def check_mutant(cid, name, tmp_path):
    """A mutant entry: every named row holds on the sample, turns red on the planted fault (TL0 itself for
    `target: base`, or the perturbed oracle) for the named reason, and (red today by design) the first named row and
    its pair hold on the real child."""
    assert name in MUTANTS[cid], f"{cid} mutant {name}: a fixture entry MUTANTS does not list (mutants-listed guard)"
    entries = [m for m in my_fixture(cid).get("mutants", []) if m["name"] == name]
    assert len(entries) == 1, f"{cid} mutant {name}: {len(entries)} entries in the fixture (mutants-listed guard)"
    m = entries[0]
    assert m.get("rows") and m.get("problem_contains"), f"{name}: no rows or no problem_contains (it proves nothing)"
    sample = sample_text()
    for r in m["rows"]:
        good = row_problems(cid, r, sample, tmp_path)
        assert not good, f"the sample misses row {r} (a row no build could meet?): {good}"
    if m.get("target") == "base":
        bad = base_text()
    else:
        bad = mutate(sample, m)
        assert bad != sample or m.get("oracle"), f"{name} changes nothing and perturbs no oracle"
        ok, err = parses(bad, tempfile.mkdtemp(prefix="parse-", dir=str(tmp_path)))
        assert ok, f"{name} does not parse (a syntax error never counts as the kill): {err}"
    for r in m["rows"]:
        probs = row_problems(cid, r, bad, tmp_path, oracle=m.get("oracle"))
        assert probs, f"{name} survives row {r} (UNKNOWN: the row cannot say no to this fault)"
        assert any(m["problem_contains"] in x for x in probs), f"{name} turns row {r} red for another reason: {probs}"
    today = child_row_problems(cid, m["rows"][0], tmp_path)
    assert not today, "red today by design (the child is not built): " + "\n".join(today)


# ---- tests ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", row_params(C03))
def test_C_GLB_03_round_mode_judge_prompt_is_todays_prompt_then_the_round_block_then_the_kill_line(tmp_path, name):
    """@claim C-GLB-03 · rows 03a-03t: with judge_round present, each equivalents-judge call (the first model's and the
    fallback's, equal counts on both sides, at least one) has the prompt T0- + "\\n" + JB + Kx, whole: T0- from TL0's
    record for the same row (ending in SAFETY), JB from the doc's text blocks with KIND chosen by R and C alone and
    LANES and D from the row, Kx last. 03m: the same row twice gives identical records; 03o: R 2 and R 3 with C 4 give
    judge prompts that differ only in the round number; 03p-03t: an empty test_units, one lane, 40-digit shas, a cap of
    5 and a D with a quote, `$&` and a backslash each give the whole, unaltered values."""
    assert_row(C03, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C03))
def test_C_GLB_03_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-GLB-03 · can say NO: frozen through the cap, frozen only at round 2, fresh through round 2, the cap
    hard-coded 3, BASE and kill_sha swapped or cut to 7 digits, D left out of RUNS, written through Q, JSON-escaped,
    URL-encoded or filled by a replace pattern, LANES sorted, without J, read from an empty test_units or from one lane
    as ["all"], the FRESH line's cap hard-coded, JB on one of two judge calls only, Kx before JB, JB before SAFETY, the
    TAG line or `in that order` dropped, TL0 as the null-target, one perturbed word of a KIND line and one renamed lane
    of LANES each turn their rows red. Every row 03a-03t stands in some fault's rows."""
    check_mutant(C03, name, tmp_path)


@pytest.mark.parametrize("name", row_params(C04))
def test_C_GLB_04_round_mode_judge_schema_requires_coverage_and_a_fail_tag_and_nothing_else_changes(tmp_path, name):
    """@claim C-GLB-04 · rows 04a-04d: with judge_round present, each equivalents-judge call's schema text is J(SB),
    SB = TL0's own EQUIV_SCHEMA for the same call with exactly the two insertions (fail last in the survivor item and
    in its required list; coverage last at the top level, after summary, and last in required), key order included;
    each judge-runs-check call's schema text is J(CS); every other call's equals the one TL0 gives that label."""
    assert_row(C04, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C04))
def test_C_GLB_04_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-GLB-04 · can say NO: either insertion missing, fail or coverage not required, the counts typed number,
    the enum upper-cased, reordered or widened, coverage before summary or inside the survivor item, why dropped, a
    round key added, the fallback call's schema left narrow, another call's schema widened, TL0 as the null-target and
    a perturbed SB enum each turn their rows red."""
    check_mutant(C04, name, tmp_path)


@pytest.mark.parametrize("name", row_params(C05))
def test_C_GLB_05_one_count_relay_runs_right_after_the_answering_judge_and_every_other_call_stays_todays(tmp_path, name):
    """@claim C-GLB-05 · rows 05a-05m: with judge_round present and a judge call that answers, exactly one
    judge-runs-check call sits right after that call (the first model's, else the fallback's), with model sonnet,
    effort low, phase Review, schema text J(CS) and prompt RC (Q(D) on the command line, SD's script, Kx last), in
    every round and whatever the judge answers; every call before the first judge call equals TL0's for the same row and
    each judge call keeps TL0's label, model, effort and phase; every call after the relay equals TL0(row, S)'s calls
    after its judge call (a gate row shows S in its second facts-write), and with S empty the last of them is TL0's
    handoff call. With no judge model answering (05d, which holds today and pairs with 05a): TL0's throw and no relay."""
    assert_row(C05, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C05))
def test_C_GLB_05_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-GLB-05 · can say NO: no relay or two, the relay before the judge, after facts-write or after a first
    judge call that answered nothing, a relay on the no-answer branch, python3 without -I, D unquoted, Kx missing,
    another model, effort medium, another phase or label, the re-check schema, the script folder hard-coded, the relay
    naming the review worktree, a call between the two judge calls, a round run that throws with S empty, a changed
    call before the judge, a facts write without the lane survivors, no relay at the cap, after round 2 or when the
    judge lists a survivor of its own, no second facts write when S is empty or at the cap, a lane survivor dropped or
    the lane survivors reversed, a judge call at effort medium or in another phase, TL0 as the null-target, one
    perturbed word of RC and one of a reason in S each turn their rows red."""
    check_mutant(C05, name, tmp_path)
