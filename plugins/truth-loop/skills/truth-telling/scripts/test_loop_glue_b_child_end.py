"""The end of a round-mode review in the truth child: claims C-GLB-06, C-GLB-07 and C-GLB-08 of
docs/specs/loop-glue-b-claims.md (lane `child-end`).

The child (TL) is truth-loop.workflow.js beside this file; TRUTH_CHILD_WORKFLOW=<path to a scratch copy> points every
test at another text (the mutation sweep, or the sample written out by write_sample). JUDGE_RUNS_CHECK=<path> points
row 06ah at another counting script (default: judge_runs_check.py beside this file). Every test names its claim in its
name and carries an `@claim` tag. Rows come from fixtures/known-bad/C-GLB-06.child-end.json, C-GLB-07.child-end.json
and C-GLB-08.child-end.json: the doc's rows with their setups and expected values, plus extension rows. ROWS below is
the rows-listed guard both ways (R10), MUTANTS the same guard for the mutants.

Stub (claims 0.3): the TL stub of the slice A tests (glue_stub_js: the house C-stub with `undefined_args` and the whole
schema text per call), imported, never pasted, and patched at two anchors that each occur once so each `log()` also
records calls.length (where the judge's log line sits). The relay label `judge-runs-check` answers from the row; a row
that names no answer for it gets the stub's schema fill. A gate row's facts writer is the house stub's echo; this file
also runs truth_gate.py's facts writer for real, in a temp W standing in for the review worktree, on each facts-write
prompt's own command line (split by the test, never a shell), and reads the file it leaves from disk.

Oracles (R17): the doc's rows (the reasons each lane reads, the literal LB of 07f, the messages of 07a to 07m written
by hand from MB and MO); the doc's definitions restated here (LS_k, tag, B and O, itemB, itemO, MB, MO and REASONS_k:
a fixture row whose listed reasons or literal message disagree with the restated definitions reads red, so a typo in a
fixture cannot pass); TL0 by `git show` at the digest the claims header pins, run on the same row and on the S-row (the
facts writes, the logs, the tail, `returned`); truth_gate.py's facts file from each command. Never the build's output.
Where JS and Python read a text differently the oracle follows JS: white space is the set a JS regex white-space
class matches (JS_SPACE, never Python's isspace; row 06c-ws) and a cut of n characters counts UTF-16 code units
(js_slice; row 07k-astral).

C-GLB-06: each row runs plain and gate. S = the judge's survivors, then LS_k for each lane with reasons, in LANES
order; it must show in the throw (MB or MO, whole; under the gate with the second write's facts tail), in the judge's
log line (|S|), and under the gate in the second facts write's J (equivalents.survivors = S, four keys each, in S
order). Row 06ah builds a runs folder, runs the counting script on it and relays its real output.
C-GLB-07: the throw message, whole, built from S, R and C; no handoff call after it; S empty runs the handoff as TL0
does (its handoff call equals TL0's for the row); under the gate the tail equals TL0(row, S)'s.
C-GLB-08: under the gate, the facts write after the relay equals TL0(row, S)'s call at the same place, its J holds S
with four keys, and the facts file truth_gate.py leaves from each command is the same bytes; the first facts write
equals TL0's and comes before the judge; the judge's log line counts |S| and comes after the relay call; the logs equal
TL0(row, S)'s; with S empty `returned` equals TL0's; no round value, folder, lane list, coverage key, tag or relay
answer in any facts-write prompt; one row as three rounds gives the same facts writes; two runs give the same records
and the same facts file.

Can say NO (R6, R18): the code faults (`mutants` in each fixture) are planted in a sample of slice B written here from
the doc as patches over TL0 (SAMPLE_PATCHES; test-only, never shipped, never the build). The sample meets every named
row; each fault turns its named rows red for its named reason and still parses; `target: base` runs TL0 itself (the
null-target); an `oracle` entry perturbs one expected value instead (the null-oracle). In the sweep, row 06ah relays
the output the doc's rules give for its folder (the script's own faults belong to the script's own claims); the row
test runs the real script. Every row stands in some mutant's rows (rows-covered guard).

Red today by design: TL0 adds no lane survivor, tags nothing, makes no relay call and has no owner part, so every row
whose S holds a lane survivor or whose message holds a tag reads red; the rows that hold today (S empty) each pair with
a row that needs the build. Each mutant test ends with its first row, and that row's pair, on the real child, so it
reads red until the build.
"""
import functools
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from loop_glue_pins import resolve as resolve_base  # noqa: E402  the base by commit id, else by plugin tree hash
from test_truth_child_changes import (  # noqa: E402  explicit names only: the house C-stub's row builder and helpers
    FACTS, H2, SLUG, Run, apply_edits, build_w, git, need, parses, short, stub_row, workflow_body, writer_j)
from test_loop_glue_child_args import CALL_KEYS, glue_stub_js, line_diff, record, record_diff  # noqa: E402

CHILD = os.environ.get("TRUTH_CHILD_WORKFLOW") or os.path.join(HERE, "truth-loop.workflow.js")
RUNS_SCRIPT = os.environ.get("JUDGE_RUNS_CHECK") or os.path.join(HERE, "judge_runs_check.py")
FIXTURES = os.path.join(PLUGIN, "fixtures", "known-bad")
DOC = os.path.join(PLUGIN, "docs", "specs", "loop-glue-b-claims.md")
LANE = "child-end"
BASE_COMMIT = "f9a7988a52cb1e225893e8a00451b9519a1bc4bf"  # claims header: Today = base f9a7988 of truth-loop/v2
BASE_SHA256 = "c8ca43282f2e57cb932d0281d73fb2b1a8b623ad1b4bdd074a4d8ee5a50cf307"  # claims header: TL, 623 lines
NODE_TIMEOUT = 60  # seconds per run; a hang reads red, never a retry (R13)

C06, C07, C08 = "C-GLB-06", "C-GLB-07", "C-GLB-08"
JUDGE, RELAY, WRITE = "equivalents-judge", "judge-runs-check", "facts-write"
FIRST, FALLBACK = "model-c", "opus"  # the house row's judge models: the re-check model, then its fallback
UNNAMED = "unnamed"  # a row's relay value that names no answer: the stub fills the check schema
LISTS4 = ("pairs", "patch_only", "out_only", "no_result")  # the four lists a count lane must hold
LISTS = LISTS4 + ("controls",)  # plus `controls`, which a count lane may leave out (it then counts 0; claims 0.1)
TAIL_MARK = " [facts-sha256: "

ROWS = {  # the doc's rows plus the extensions below (rows-listed guard, R10: doc, ROWS and fixture name the same)
    C06: ["06a", "06b", "06b-pad", "06c", "06d", "06e", "06f", "06g", "06h", "06i", "06j", "06k", "06l", "06m", "06n",
          "06o", "06p", "06q", "06r", "06s", "06t", "06u", "06v", "06w", "06x", "06y", "06z", "06aa", "06ab",
          "06ab-bad", "06ac", "06ad", "06ad-lane", "06ae", "06af", "06ag", "06ah",
          "06ac-order", "06af-lists", "06t-null", "06t-array", "06v-null", "06v-items",
          "06v-controls", "06v-controls-item", "06v-controls-null",
          "06s-one", "06s-string", "06s-missing", "06r-string", "06r-missing", "06q-array", "06u-array", "06w-one",
          "06v-patch", "06v-out", "06v-nores", "06v-second", "06v-last", "06e-three", "06n-impossible", "06d-near",
          "06m-absent", "06c-ws", "06l-dup", "06l-dupmany", "06l-dupall", "06z-dup", "06z-dupall"],
    C07: ["07a", "07b", "07c", "07d", "07e", "07f", "07g", "07h", "07i", "07j", "07k", "07l", "07m", "07n", "07o",
          "07j-mo", "07h-array", "07k-mo", "07a-default", "07d-default", "07k-astral"],
    C08: ["08a", "08b", "08c", "08d", "08e", "08f", "08g", "08h", "08a-fallback", "08i", "08j"],
}
EXTENSIONS = {  # rows this file adds to the doc's, each to show one listed part of a predicate can say NO
    C06: ["06ac-order", "06af-lists", "06t-null", "06t-array", "06v-null", "06v-items", "06v-controls",
          "06v-controls-item", "06v-controls-null"],
    C07: ["07j-mo"],
    C08: ["08a-fallback"],
}
MUTANTS = {  # the faults each claim names, plus listed extras (mutants-listed guard)
    C06: ["null-target-base", "trust-the-judge", "r7-against-planted", "floor-every-round", "floor-never",
          "first-of-two-entries", "fraction-floored", "integer-test-as-number", "string-count-coerced",
          "counts-printed-without-json", "sum-test-removed", "negative-count-allowed", "missing-count-read-as-0",
          "lenient-report", "count-ok-object-removed", "count-ok-exit-removed", "count-ok-ok-removed",
          "count-ok-report-string-removed", "count-ok-parse-guard-removed", "count-ok-v-object-removed",
          "count-ok-v-ok-removed", "count-ok-lanes-object-removed", "count-ok-lane-object-removed",
          "count-ok-lists-removed", "count-ok-items-removed", "count-ok-controls-removed", "own-key-test-removed", "lanes-outside-lanes-counted",
          "every-count-lane-checked", "survivors-sorted", "lane-survivors-first", "lane-survivors-sorted",
          "r1-removed", "r2-removed", "r3-removed", "r4-removed", "r4-wider", "r6-removed", "r7-removed",
          "r8-removed", "r8-patch-only", "reasons-reordered", "r6-first", "why-trimmed", "why-blank-read-as-given",
          "no-lane-outside-lane-mode", "coverage-without-array-test", "entries-without-object-test",
          "oracle-reason", "oracle-lane",
          "ok-truthy", "ok-raw-print", "ok-nullish-ok", "exit-loose", "exit-number", "exit-raw-print",
          "exit-nullish-ok", "answer-falsy", "vok-truthy", "lanes-array-ok", "lists-no-patch", "lists-no-out",
          "lists-no-nores", "items-first-only", "count-first-lane-only", "r2-exactly-two", "r2-count-two",
          "ent-first", "ent-last", "r5-no-possible", "cov-lane-trim", "cov-lane-case", "cov-lane-includes",
          "cov-lane-startswith", "cov-lane-loose-eq", "missing-lane-pairs-as-run", "why-narrow",
          "pairs-counted-as-a-set", "pairs-set-in-later-lanes", "pairs-set-in-single-lane-mode",
          "m-patch-only-as-a-set", "m-out-only-as-a-set", "m-no-result-as-a-set", "m-union-as-a-set",
          "m-set-in-later-lanes", "m-set-in-single-lane-mode"],
    C07: ["null-target-base", "cap-test-wide", "cap-test-strict", "closed-among-kill-rows", "cap-round-kill-rows",
          "handoff-at-cap", "fail-not-open-read-closed", "fail-lower-cased", "fail-trimmed", "count-as-all-of-s",
          "no-cut", "cut-at-1500", "one-cut-over-both-lists", "round-from-cap", "new-error-for-kill-rows",
          "new-error-for-owner-picks", "owner-picks-from-item-b", "lane-survivors-tagged-closed",
          "lane-survivors-block-at-cap", "lane-survivors-first", "throw-on-empty", "bars-escaped",
          "owner-separator-changed", "oracle-mb-word", "oracle-mo-word",
          "fail-loose-eq", "fail-string", "fail-array-first", "mo-list-uncut", "mo-list-cut-2000", "cap-default-2",
          "cap-default-4", "cap-default-5", "lb-join-comma", "lo-join-comma", "lb-cut-code-points",
          "lo-cut-code-points"],
    C08: ["null-target-base", "fail-in-facts", "round-slot-in-facts", "lane-survivors-left-out-of-facts",
          "log-counts-the-judge-only", "log-before-relay", "relay-logs-a-line", "returned-adds-the-count",
          "first-write-after-relay", "coverage-in-facts", "facts-model-first-choice", "oracle-survivor-dropped",
          "facts-equivalent-keep-reason", "facts-drop-equivalent"],
}


# ---- the stub: slice A's TL stub, patched so each log() records calls.length (claims 0.3) ---------------------------
LOG_ANCHOR = "function log(message) { logs.push(String(message)) }"
LOG_PATCH = "const logAt = []\nfunction log(message) { logs.push(String(message)); logAt.push(calls.length) }"
OUT_ANCHOR = "Object.assign(result, { calls, phases, logs })"
OUT_PATCH = "Object.assign(result, { calls, phases, logs, log_at: logAt })"


@functools.lru_cache(maxsize=None)
def end_stub_js():
    js = glue_stub_js()
    for anchor in (LOG_ANCHOR, OUT_ANCHOR):
        assert js.count(anchor) == 1, f"the stub's anchor must occur exactly once: {anchor!r}"
    return js.replace(LOG_ANCHOR, LOG_PATCH).replace(OUT_ANCHOR, OUT_PATCH)


def run_end(work, text, row):
    """One stub run of `text` with `row` in a fresh folder; the record is the stub's JSON (never the oracle)."""
    node = need("node")
    os.makedirs(work)
    stub, body, rowf = (os.path.join(work, n) for n in ("cstub.cjs", "body.js", "row.json"))
    for path, data in ((stub, end_stub_js()), (body, workflow_body(text)), (rowf, json.dumps(row))):
        with open(path, "w", encoding="utf-8") as f:
            f.write(data)
    p = subprocess.run([node, stub, body, rowf], cwd=work, capture_output=True, text=True, timeout=NODE_TIMEOUT)
    assert p.returncode == 0, f"the stub itself failed (exit {p.returncode}): {p.stderr[-2000:]}"
    return json.loads(p.stdout)


def run_of(work, text, row):
    return Run(run_end(work, text, row), row, text)


def child_text():
    with open(CHILD, encoding="utf-8") as f:
        return f.read()


@functools.lru_cache(maxsize=None)
def base_text():
    """TL0 by `git show`, checked against the full sha256 the claims header pins (the S-row's oracle)."""
    p = subprocess.run([need("git"), "-C", HERE, "show", f"{resolve_base(BASE_COMMIT)}:./truth-loop.workflow.js"],
                       capture_output=True, timeout=NODE_TIMEOUT)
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
    """The row ids the claim's own section of the claims doc names (its own prefix only, so 07c inside C-GLB-08's
    rows never counts as one of them)."""
    with open(DOC, encoding="utf-8") as f:
        text = f.read()
    start = text.index(f"\n#### {cid} ")
    end = text.find("\n#### ", start + 1)
    section = text[start:end if end >= 0 else len(text)]
    return sorted(set(re.findall(rf"\b{cid[-2:]}[a-z]{{1,2}}(?:-[a-z]+)?\b", section)))


def row_params(cid):
    listed = ROWS[cid] + [r for r in fixture(cid).get("rows", {}) if r not in ROWS[cid]]
    return listed + [r for r in doc_rows(cid) if r not in listed]


def mutant_params(cid):
    return MUTANTS[cid] + [m["name"] for m in fixture(cid).get("mutants", []) if m["name"] not in MUTANTS[cid]]


def copy(v):
    return json.loads(json.dumps(v))


# ---- the doc's definitions, restated (claims 0.1); the oracle for S, the messages and the reasons --------------------
MISSING = object()  # an absent key: J* prints `undefined`
LS_BREAKS = "the judge must run and save every fault it plants"
MB_HEAD = ("equivalents-judge: {n} mutant(s) the review called equivalent tell the builds apart — no handoff; "
           "add the kill rows, then resume: ")
OWNER_PART = " · owner picks: "
MO_TEXT = ("equivalents-judge: {n} owner pick(s) — no handoff; record each pick with its default in the claims "
           "doc's section 4, then re-run judge round {r} with a new kill_sha: owner picks: {lo}")
CUT = 2500  # characters of a list: UTF-16 code units, as JS `slice(0, 2500)` counts them (js_slice)


def jstar(x):
    """J*(x): what a JS template prints for ${JSON.stringify(x)}: `undefined` for an absent value."""
    return "undefined" if x is MISSING else json.dumps(x, separators=(",", ":"), ensure_ascii=False)


def is_obj(x):
    return isinstance(x, dict)


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def is_int(x):  # Number.isInteger
    return is_num(x) and float(x).is_integer()


def num(x):  # `${x}` of a whole number
    return str(int(x))


def str_list(x):
    return isinstance(x, list) and all(isinstance(s, str) for s in x)


# JS white space, the set `\s`, `trim()` and `/\S/` share (ES2015 WhiteSpace and LineTerminator). Python's isspace differs:
# it holds U+001C-001F and U+0085 (JS does not) and lacks U+FEFF (JS has it), so a row's oracle never calls it.
JS_SPACE = frozenset("\t\n\v\f\r \u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a"
                     "\u2028\u2029\u202f\u205f\u3000\ufeff")


def has_text(w):  # a string holding a non white-space character (JS `/\S/`)
    return isinstance(w, str) and any(c not in JS_SPACE for c in w)


def js_slice(text, n):
    """JS `text.slice(0, n)`: the first n UTF-16 code units (a half of a pair at the cut stays, as JS keeps it)."""
    return text.encode("utf-16-le", "surrogatepass")[:2 * n].decode("utf-16-le", "surrogatepass")


def js_parse(text):
    """JSON.parse of a string, or MISSING where JS throws (Python's NaN and Infinity refused as JS refuses them)."""
    def refuse(name):
        raise ValueError(name)
    try:
        return json.loads(text, parse_constant=refuse)
    except (ValueError, TypeError, RecursionError):
        return MISSING


def lanes_of(setup):
    return list(setup["lanes"]) if setup.get("lanes") else ["all"]


def count_of(a, lanes):
    """(COUNT_OK, WHAT, V.lanes) of the relay answer a, by claims 0.1."""
    if not is_obj(a):
        return False, "no answer", None
    ex = a.get("exit", MISSING)
    if not (is_num(ex) and ex == 0):
        return False, f"exit {jstar(ex)}", None
    if a.get("ok", MISSING) is not True:
        return False, f"ok {jstar(a.get('ok', MISSING))}", None
    rep = a.get("report", MISSING)
    v = js_parse(rep) if isinstance(rep, str) else MISSING
    if not (is_obj(v) and v.get("ok", MISSING) is True and is_obj(v.get("lanes", MISSING))):
        return False, "report unreadable", None
    for k in lanes:
        if k in v["lanes"]:
            lane = v["lanes"][k]
            if not (is_obj(lane) and all(str_list(lane.get(n, MISSING)) for n in LISTS4)
                    and ("controls" not in lane or str_list(lane["controls"]))):
                return False, "report unreadable", None
    return True, None, v["lanes"]


def reasons_by_definition(lanes, coverage, r_round, a):
    """REASONS_k for each lane (claims 0.1, r1 to r8 in that order); lanes without a reason are left out."""
    ok, what, vl = count_of(a, lanes)
    out = {}
    for k in lanes:
        es = [e for e in coverage if is_obj(e) and e.get("lane", MISSING) == k] if isinstance(coverage, list) else []
        one = es[0] if len(es) == 1 else None
        p = r = u = MISSING
        possible = False
        if one is not None:
            p, r, u = (one.get(n, MISSING) for n in ("planted", "run", "unrun"))
            possible = all(is_int(x) and x >= 0 for x in (p, r, u)) and r <= p and r + u == p
        rs = []
        if not es:
            rs.append("no coverage entry")
        if len(es) >= 2:
            rs.append(f"{len(es)} coverage entries")
        if one is not None and not possible:
            rs.append(f"impossible counts (planted {jstar(p)}, run {jstar(r)}, unrun {jstar(u)})")
        if possible and u > 0:
            w = one.get("why", MISSING)
            rs.append(f"{num(u)} planted faults unrun ({w if has_text(w) else 'no why given'})")
        if possible and r_round == 1 and p == 0:
            rs.append("planted 0 in round 1")
        if not ok:
            rs.append(f"saved runs not counted ({what})")
        lane = vl[k] if ok and k in vl else None
        pairs = len(lane["pairs"]) + len(lane.get("controls", [])) if lane else 0  # pairs_k = pairs + controls
        m = sum(len(lane[n]) for n in LISTS4[1:]) if lane else 0  # m_k leaves controls out
        if ok and possible and pairs != r:
            rs.append(f"{pairs} saved runs counted, {num(r)} reported run")
        if ok and m > 0:
            rs.append(f"{m} saved faults without a complete run")
        if rs:
            out[k] = rs
    return out


def ls_k(k, reasons):
    return {"mutant": f"lane {k} unchecked: {'; '.join(reasons)}", "input": f"lane {k}", "breaks": LS_BREAKS,
            "kill_row": f"none: re-run the judge with every planted fault of lane {k} run and saved", "fail": "open"}


def tag(s):
    return "FAIL-CLOSED" if is_obj(s) and isinstance(s.get("fail"), str) and s["fail"] == "closed" else "FAIL-OPEN"


def item_b(s):
    return f"{s['mutant']}: {s['breaks']} (row: {s['kill_row']}) [{tag(s)}]"


def item_o(s):
    return f"{s['mutant']}: {s['breaks']} [{tag(s)}]"


def split(s_list, r_round, cap):
    if r_round < cap:
        return [s for s in s_list if tag(s) == "FAIL-OPEN"], [s for s in s_list if tag(s) == "FAIL-CLOSED"]
    return [], list(s_list)


def lists(s_list, r_round, cap):
    b, o = split(s_list, r_round, cap)
    return b, o, js_slice(" | ".join(item_b(s) for s in b), CUT), js_slice(" | ".join(item_o(s) for s in o), CUT)


def message(s_list, r_round, cap):
    """MB or MO of claims 0.1 for S, R and C; None when S is empty (no throw)."""
    b, o, lb, lo = lists(s_list, r_round, cap)
    if b:
        return MB_HEAD.format(n=len(b)) + lb + (OWNER_PART + lo if o else "")
    if o:
        return MO_TEXT.format(n=len(o), r=r_round, lo=lo)
    return None


def four(s):
    return {k: s[k] for k in ("mutant", "input", "breaks", "kill_row")}


# ---- rows ---------------------------------------------------------------------------------------------------------
def merged(cid, name):
    """A row's setup over the fixture's base (each key replaced whole); `like` starts from another row's setup."""
    rows = fixture(cid)["rows"]
    own = rows[name]["setup"]
    out = merged(cid, own["like"]) if "like" in own else copy(fixture(cid).get("base", {}))
    out.update(copy({k: v for k, v in own.items() if k != "like"}))
    return out


def guard_problems(cid, name):
    """Rows-listed both ways, the four keys of a row, rows-covered (R18) and the pair of a row that holds today."""
    rows = fixture(cid).get("rows", {})
    if name not in ROWS[cid]:
        return [f"{name}: a row ROWS does not list (rows-listed guard: the doc's {cid} section names it, or the fixture "
                f"holds it)"]
    if name not in doc_rows(cid) and name not in EXTENSIONS[cid]:
        return [f"{name}: neither a row of the doc's {cid} section nor a listed extension (rows-listed guard)"]
    if name not in rows:
        return [f"{cid} row {name}: missing from fixtures/known-bad/{cid}.{LANE}.json (rows-listed guard)"]
    row = rows[name]
    p = [f"{name}: the fixture row lacks {k}" for k in ("why", "setup", "expect", "today") if k not in row]
    if not any(name in m.get("rows", []) for m in fixture(cid).get("mutants", [])):
        p.append(f"{name}: no mutant of fixtures/known-bad/{cid}.{LANE}.json names this row, so no planted fault shows "
                 f"it can say NO (rows-covered guard)")
    if str(row.get("today", "")).startswith("holds"):
        pair = row.get("pair")
        if pair not in rows or not str(rows[pair].get("today", "")).startswith("red"):
            p.append(f"{name}: a row that holds today needs a pair that reads red today (claims 0.4); got {pair!r}")
    return p


def fresh(tmp_path, name):
    work = tempfile.mkdtemp(prefix=f"{name}-", dir=str(tmp_path))
    repo = os.path.realpath(os.path.join(work, "repo"))
    out = os.path.realpath(os.path.join(work, "out"))  # @OUT@: a fresh temp folder outside the repo
    os.makedirs(repo)
    os.makedirs(out)
    return work, repo, out


def fill(v, repo, out):
    """@REPO@ and @OUT@ filled by an exact replace of the whole token; every other `@` stays as written."""
    if isinstance(v, str):
        return v.replace("@REPO@", repo).replace("@OUT@", out)
    if isinstance(v, list):
        return [fill(x, repo, out) for x in v]
    if isinstance(v, dict):
        return {k: fill(x, repo, out) for k, x in v.items()}
    return v


def repeated(v):
    """{"rep": text, "n": count} stands for text repeated count times (07k-astral: a long run a fixture need not spell)."""
    return v["rep"] * v["n"] if isinstance(v, dict) and set(v) == {"rep", "n"} else v


def survivor(cid, s):
    if isinstance(s, str):
        table = fixture(cid).get("survivors", {})
        assert s in table, f"{cid}: survivor {s!r} is not in the fixture's survivors table"
        s = table[s]
    return {k: repeated(v) for k, v in copy(s).items()} if isinstance(s, dict) else copy(s)


def generated(gen):
    """07k: `open` and `closed` survivors of `len`-character ASCII texts, alternating open, closed, open, ..."""
    def text(kind, i, what, ch):
        head = f"{kind} {i:02d} {what} "
        return head + ch * (gen["len"] - len(head))
    out = []
    for i in range(1, max(gen["open"], gen["closed"]) + 1):
        for kind, n in (("open", gen["open"]), ("closed", gen["closed"])):
            if i <= n:
                out.append({"mutant": text(kind, i, "mutant", "m"), "input": text(kind, i, "input", "i"),
                            "breaks": text(kind, i, "breaks", "b"), "kill_row": text(kind, i, "kill row", "k"),
                            "fail": kind})
    return out


def judge_answer(cid, setup):
    survivors = generated(setup["survivors_gen"]) if "survivors_gen" in setup else \
        [survivor(cid, s) for s in setup.get("survivors", [])]
    eq = {"checked": setup.get("checked", 3), "survivors": survivors, "equivalent": copy(setup.get("equivalent", [])),
          "summary": setup.get("summary", "stub")}
    if "coverage" in setup:
        eq["coverage"] = copy(setup["coverage"])
    return eq


def v_lanes(v):
    """A row's V lanes: each named lane gets the four lists in order, a list it does not name being []; `controls`
    comes only when the row names it (no key = no controls)."""
    out = {}
    for k, lane in v.items():
        if isinstance(lane, dict):
            out[k] = {n: copy(lane.get(n, [])) for n in LISTS4}
            if "controls" in lane:
                out[k]["controls"] = copy(lane["controls"])
        else:
            out[k] = copy(lane)
    return out


def default_relay(setup):
    v = {"ok": True, "lanes": v_lanes(setup.get("v", {}))}
    return {"ok": True, "exit": 0, "report": json.dumps(v, separators=(",", ":"), ensure_ascii=False)}


def runs_relay(setup, exp, d, work, script):
    """06ah: build D from the row, then relay the counting script's own output on it (`real`), or, in the sweep,
    the output the doc's rules give for that folder (`doc`)."""
    for rel, data in setup["runs_tree"].items():
        full = os.path.join(d, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(data)
    if script == "doc":
        return {"ok": True, "exit": 0, "report": json.dumps(exp["script_output"]) + "\n"}
    cwd, home = (tempfile.mkdtemp(prefix=p, dir=work) for p in ("script-cwd-", "script-home-"))
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["HOME"] = home
    p = subprocess.run([need("python3"), "-I", RUNS_SCRIPT, d], cwd=cwd, env=env, capture_output=True, text=True,
                       timeout=NODE_TIMEOUT)
    return {"ok": p.returncode == 0, "exit": p.returncode, "report": p.stdout}


def doc_relay(setup, exp):
    """The relay answer the definitions are checked on: the row's own, or for 06ah the doc's script output."""
    if "runs_tree" in setup:
        return {"ok": True, "exit": 0, "report": json.dumps(exp["script_output"])}
    if "relay" in setup:
        return schema_fill_relay() if setup["relay"] == UNNAMED else copy(setup["relay"])
    return default_relay(setup)


def schema_fill_relay():
    return {"ok": True, "exit": 0, "report": "stub-report"}  # the stub's fill of the check schema (claims 0.3)


def build_row(cid, setup, exp, mode, work, repo, out, script, w_base=None):
    """(row, eq, relay): the house row (stub_row) for one mode of a fixture row's setup."""
    lanes = setup.get("lanes")
    args = {}
    if lanes:
        args["test_units"] = [{"key": k, "claim_ids": [f"C-ACME-{i + 1:02d}"], "brief": f"lane {k}",
                               "new_test_file": f"tests/test_{k.replace('-', '_')}.py"} for i, k in enumerate(lanes)]
        args["units_test_files"] = ["tests/test_old.py"]
    args.update(fill(setup["round"], repo, out))
    if w_base:
        args["base"] = w_base
    eq = judge_answer(cid, setup)
    judge = {FIRST: eq} if setup.get("first_answers", True) else {FIRST: None, FALLBACK: eq}
    house = {"mode": mode, "args": args, "judge": judge}
    if "runs_tree" in setup:
        relay = runs_relay(setup, exp, args["judge_runs_dir"], work, script)
    elif "relay" in setup:
        relay = UNNAMED if setup["relay"] == UNNAMED else copy(setup["relay"])
    else:
        relay = default_relay(setup)
    if relay != UNNAMED:
        house["answers"] = {RELAY: relay}
    else:
        relay = schema_fill_relay()
    return stub_row(house, repo), eq, relay


def answering(setup):
    return FIRST if setup.get("first_answers", True) else FALLBACK


def s_row(row, s_list, model):
    """The S-row (claims 0.1): the same row with the answering judge model's answer cut to TL0's four-key shape."""
    r = copy(row)
    by = r["answers"][JUDGE]["by_model"]
    eq = by[model]
    by[model] = {"checked": eq["checked"], "survivors": [four(s) for s in s_list], "equivalent": eq["equivalent"],
                 "summary": eq["summary"]}
    return r


def round_of(setup):
    rnd = setup["round"]
    return rnd["judge_round"], rnd.get("judge_cap", 3)


def expected_s(setup, eq, reasons):
    """(S, problems): the judge's survivors as answered, then LS_k for each lane with reasons, in LANES order."""
    lanes = lanes_of(setup)
    p = [f"the row lists reasons for {k!r}, which is no lane of {lanes}" for k in reasons if k not in lanes]
    p += [f"the row lists no reason for {k!r}" for k in reasons if not reasons[k]]
    return [copy(s) for s in eq["survivors"]] + [ls_k(k, reasons[k]) for k in lanes if reasons.get(k)], p


def definition_problems(name, setup, exp, eq):
    """Fixture self-check: the reasons the row lists equal REASONS_k of claims 0.1 on the row's own data."""
    want = exp.get("reasons", {})
    got = reasons_by_definition(lanes_of(setup), eq.get("coverage"), round_of(setup)[0], doc_relay(setup, exp))
    if got != want:
        return [f"{name}: the fixture's reasons {want} disagree with claims 0.1's REASONS_k on its data {got}"]
    return []


def oracle_reasons(reasons, oracle, name):
    """Null-oracle on the reasons: one reason text perturbed, or one lane name moved (the change must land)."""
    reasons = copy(reasons)
    o = (oracle or {}).get("perturb_reason")
    if o and o["row"] == name:
        lane = reasons[o["lane"]]
        hits = [i for i, x in enumerate(lane) if o["find"] in x]
        assert hits, f"oracle perturb_reason: no reason of {o['lane']} holds {o['find']!r}"
        lane[hits[0]] = lane[hits[0]].replace(o["find"], o["replace"], 1)
    o = (oracle or {}).get("rename_lane")
    if o and o["row"] == name:
        assert o["from"] in reasons and o["to"] not in reasons, f"oracle rename_lane: {o} does not land"
        reasons = {(o["to"] if k == o["from"] else k): v for k, v in reasons.items()}
    return reasons


def oracle_message(want, oracle, name):
    o = (oracle or {}).get("perturb_message")
    if o and o["row"] == name:
        assert want and o["find"] in want, f"oracle perturb_message: the expected message lacks {o['find']!r}"
        return want.replace(o["find"], o["replace"], 1)
    return want


def oracle_s(s_list, oracle, name):
    o = (oracle or {}).get("drop_survivor")
    if o and o["row"] == name:
        assert len(s_list) > o["index"], f"oracle drop_survivor: S has no member {o['index']}"
        return s_list[:o["index"]] + s_list[o["index"] + 1:]
    return s_list


def tail_of(threw):
    return threw[threw.rindex(TAIL_MARK):] if isinstance(threw, str) and TAIL_MARK in threw else None


def judge_log(eq, model, s_list):
    checked = eq["checked"]
    return f"equivalents-judge ({model}): {num(checked) if is_int(checked) else jstar(checked)} checked, " \
           f"{len(s_list)} survivors"


def view(c):
    return {k: c.get(k) for k in CALL_KEYS}


def writes(run):
    return [c for c in run.calls if c["label"] == WRITE]


def s_problems(run, s_list, setup, eq, mode):
    """C-GLB-06's three places S shows: the throw (MB or MO, whole), the judge's log line, the second write's J."""
    p = []
    if run.threw is not None and not run.deliberate:
        return [f"not a deliberate throw ({run.threw_name}): {short(run.threw, 300)!r}"]
    r_round, cap = round_of(setup)
    lines = [x for x in run.logs if x.startswith("equivalents-judge (")]
    want_line = judge_log(eq, answering(setup), s_list)
    if lines != [want_line]:
        p.append(f"the judge's log line {lines!r}, want [{want_line!r}]")
    want = message(s_list, r_round, cap)
    handoffs = len(run.labelled("handoff"))
    if want is not None:
        want += f"{TAIL_MARK}{H2}]" if mode == "gate" else ""
        if run.threw is None:
            p.append(f"no throw while S holds {len(s_list)} survivor(s) (returned {short(run.returned, 120)})")
        elif run.threw != want:
            p.append(f"the throw is not the doc's message for S: {line_diff(run.threw, want)}")
        if handoffs:
            p.append(f"{handoffs} handoff call(s) while S holds {len(s_list)} survivor(s)")
    else:
        if run.threw is not None:
            p.append(f"a throw while S is empty: {short(run.threw, 300)!r}")
        if handoffs != 1:
            p.append(f"{handoffs} handoff calls with S empty (one wanted)")
    if mode == "gate":
        ws = writes(run)
        if len(ws) != 2:
            p.append(f"{len(ws)} facts writes under the gate (two wanted: before the judge, after it)")
        else:
            probs, j = writer_j(ws[1], run.args, 2)
            p += probs
            got = j.get("equivalents", {}).get("survivors") if isinstance(j, dict) and is_obj(j.get("equivalents")) \
                else None
            if got != [four(s) for s in s_list]:
                p.append(f"the second facts write's J survivors differ from S: {short(got, 400)} vs "
                         f"{short([four(s) for s in s_list], 400)}")
    return p


def problems_06(name, text, tmp_path, oracle=None, script="real"):
    p = guard_problems(C06, name)
    if name not in fixture(C06).get("rows", {}) or name not in ROWS[C06]:
        return p
    setup, exp = merged(C06, name), fixture(C06)["rows"][name]["expect"]
    reasons = oracle_reasons(exp.get("reasons", {}), oracle, name)
    for k, mode in enumerate(setup.get("modes", ["plain", "gate"])):
        work, repo, out = fresh(tmp_path, f"{name}-{mode}")
        row, eq, _ = build_row(C06, setup, exp, mode, work, repo, out, script)
        if k == 0:
            p += definition_problems(name, setup, exp, eq)
        s_list, sp = expected_s(setup, eq, reasons)
        run = run_of(os.path.join(work, "build"), text, row)
        p += [f"{name} [{mode}]: {x}" for x in sp + s_problems(run, s_list, setup, eq, mode)]
    return p


# ---- C-GLB-07: the end of the review splits S, and the child throws while any survivor remains ----------------------
def message_problems(name, exp, s_list, r_round, cap):
    """Fixture self-checks: the row's literal message, literal LB, kind and words agree with MB and MO."""
    p = []
    want = message(s_list, r_round, cap)
    b, o, lb, lo = lists(s_list, r_round, cap)
    kind = "MB" if b else "MO" if o else "none"
    if exp.get("kind") != kind:
        p.append(f"{name}: the row says {exp.get('kind')!r}, the definitions give {kind}")
    if "message" in exp and exp["message"] != want:
        p.append(f"{name}: the row's literal message disagrees with MB/MO: {line_diff(exp['message'], want or '')}")
    if "lb" in exp and exp["lb"] != lb:
        p.append(f"{name}: the row's literal LB disagrees with LB: {line_diff(exp['lb'], lb)}")
    for s in exp.get("has", []):
        if s not in (want or ""):
            p.append(f"{name}: the expected message lacks {s!r}")
    for s in exp.get("lacks", []):
        if s in (want or ""):
            p.append(f"{name}: the expected message holds {s!r}")
    for key, got in (("lb_len", len(lb)), ("lo_len", len(lo))):
        if key in exp and got != exp[key]:
            p.append(f"{name}: {key} {got}, the row says {exp[key]}")
    return p


def problems_07(name, text, tmp_path, oracle=None, script="real"):
    p = guard_problems(C07, name)
    if name not in fixture(C07).get("rows", {}) or name not in ROWS[C07]:
        return p
    setup, exp = merged(C07, name), fixture(C07)["rows"][name]["expect"]
    r_round, cap = round_of(setup)
    for k, mode in enumerate(setup.get("modes", ["plain"])):
        work, repo, out = fresh(tmp_path, f"{name}-{mode}")
        row, eq, _ = build_row(C07, setup, exp, mode, work, repo, out, script)
        s_list, sp = expected_s(setup, eq, exp.get("reasons", {}))
        if k == 0:
            p += definition_problems(name, setup, exp, eq) + message_problems(name, exp, s_list, r_round, cap)
        want = oracle_message(message(s_list, r_round, cap), oracle, name)
        run = run_of(os.path.join(work, "build"), text, row)
        q = list(sp)
        handoffs = len(run.labelled("handoff"))
        if run.threw is not None and not run.deliberate:
            q.append(f"not a deliberate throw ({run.threw_name}): {short(run.threw, 300)!r}")
        elif want is None:
            if run.threw is not None:
                q.append(f"a throw while S is empty: {short(run.threw, 300)!r}")
            t0 = run_of(os.path.join(work, "tl0"), base_text(), row)
            mine, theirs = [view(c) for c in run.labelled("handoff")], [view(c) for c in t0.labelled("handoff")]
            if len(theirs) != 1:
                q.append(f"row check: TL0 makes {len(theirs)} handoff calls on the row (one wanted)")
            elif mine != theirs:
                q.append(f"{handoffs} handoff calls with S empty, not TL0's one handoff call for the row")
        else:
            tail = ""
            if mode == "gate":
                t0 = run_of(os.path.join(work, "tl0-s"), base_text(), s_row(row, s_list, answering(setup)))
                tail = tail_of(t0.threw)
                if tail is None:
                    q.append(f"row check: TL0(row, S) throws no message with a facts tail: {short(t0.threw, 200)!r}")
                    tail = ""
                elif tail_of(run.threw) != tail:
                    q.append(f"the tail {tail_of(run.threw)!r} differs from TL0(row, S)'s {tail!r}")
            elif TAIL_MARK.strip() in (run.threw or ""):
                q.append(f"a facts tail without gate_scripts_dir: {short(run.threw, 200)!r}")
            if run.threw is None:
                q.append(f"no throw while S holds {len(s_list)} survivor(s) (returned {short(run.returned, 120)})")
            elif run.threw != want + tail:
                q.append(f"the throw is not the doc's message: {line_diff(run.threw, want + tail)}")
            for s in exp.get("lacks", []):
                if s in (run.threw or ""):
                    q.append(f"the throw holds {s!r}")
            if handoffs:
                q.append(f"{handoffs} handoff call(s) after the throw")
        p += [f"{name} [{mode}]: {x}" for x in q]
    return p


# ---- C-GLB-08: the facts keep today's shape and hold S; logs and the result stay today's ---------------------------
def replay_writer(call, w, work):
    """The facts-write prompt's own truth_gate.py command (split by the test, no shell), run for real in W:
    (problems, the bytes of the facts file it leaves)."""
    lines = [x for x in call["prompt"].split("\n") if "truth_gate.py" in x]
    if len(lines) != 1:
        return [f"{len(lines)} truth_gate.py lines in a facts-write prompt (one wanted)"], None
    try:
        argv = shlex.split(lines[0])
    except ValueError as e:
        return [f"the facts command does not split into words: {e}"], None
    if len(argv) < 4 or argv[:2] != ["python3", "-I"] or not argv[2].endswith("/truth_gate.py") or argv[3] != "facts":
        return [f"no `python3 -I <dir>/truth_gate.py facts` command: {short(lines[0], 160)!r}"], None
    facts = os.path.join(w, FACTS)
    if os.path.lexists(facts):
        os.unlink(facts)
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["HOME"] = tempfile.mkdtemp(prefix="writer-home-", dir=work)
    p = subprocess.run([need("python3")] + argv[1:], cwd=w, env=env, capture_output=True, text=True,
                       timeout=NODE_TIMEOUT)
    if p.returncode != 0 or not os.path.isfile(facts):
        return [f"the real facts writer exits {p.returncode}: {short(p.stdout + p.stderr, 300)}"], None
    with open(facts, "rb") as f:
        return [], f.read()


def keys_in(v, out=None):
    out = set() if out is None else out
    if isinstance(v, dict):
        for k, x in v.items():
            out.add(k)
            keys_in(x, out)
    elif isinstance(v, list):
        for x in v:
            keys_in(x, out)
    return out


def a_problems(run, t0s, s_list, eq, model, w, work):
    """(a): the facts write after the relay equals TL0(row, S)'s after its judge, J holds S with four keys, and the
    real writer leaves the same file for both. Returns (problems, the build's file bytes)."""
    p = []
    rel = [i for i, c in enumerate(run.calls) if c["label"] == RELAY]
    jl = [i for i, c in enumerate(run.calls) if c["label"] == JUDGE]
    if len(rel) != 1:
        p.append(f"{len(rel)} {RELAY} calls (one wanted)")
    elif jl and any(c["label"] == WRITE for c in run.calls[jl[-1] + 1:rel[0]]):
        p.append("a facts write between the judge and the relay")
    cut = rel[0] if len(rel) == 1 else jl[-1] if jl else len(run.calls)
    after = [c for c in run.calls[cut + 1:] if c["label"] == WRITE]
    j0 = [i for i, c in enumerate(t0s.calls) if c["label"] == JUDGE]
    after0 = [c for c in t0s.calls[j0[-1] + 1:] if c["label"] == WRITE] if j0 else []
    if len(after) != 1 or len(after0) != 1:
        return p + [f"{len(after)} facts writes after the relay vs TL0(row, S)'s {len(after0)} after its judge (one "
                    f"each)"], None
    if view(after[0]) != view(after0[0]):
        keys = [k for k in CALL_KEYS if after[0].get(k) != after0[0].get(k)]
        how = line_diff(after[0]["prompt"], after0[0]["prompt"]) if "prompt" in keys else keys
        p.append(f"the facts write after the relay differs from TL0(row, S)'s in {keys}: {how}")
    probs, j = writer_j(after[0], run.args, 2)
    p += probs
    want = {"checked": eq["checked"], "survivors": [four(s) for s in s_list],
            "equivalent": [{"mutant": e["mutant"]} for e in eq["equivalent"]]}
    if not isinstance(j, dict) or j.get("equivalents") != want:
        p.append(f"J equivalents {short(j.get('equivalents') if isinstance(j, dict) else j, 400)} is not S with "
                 f"four keys each {short(want, 400)}")
    elif not is_obj(j.get("models")) or j["models"].get("equivalents") != model:
        p.append(f"J models {short(j.get('models'), 200)} do not name the answering judge model {model!r}")
    pb, mine = replay_writer(after[0], w, work)
    pt, theirs = replay_writer(after0[0], w, work)
    p += [f"the build's write: {x}" for x in pb] + [f"row check: TL0(row, S)'s write: {x}" for x in pt]
    if mine is not None and theirs is not None and mine != theirs:
        p.append(f"the facts file differs from TL0(row, S)'s: {line_diff(mine.decode(), theirs.decode())}")
    return p, mine


def b_problems(run, t0s, s_list, eq, model):
    """(b): the judge's log line counts |S| and comes after the relay call; the logs equal TL0(row, S)'s."""
    p = []
    at = [i for i, x in enumerate(run.logs) if x.startswith("equivalents-judge (")]
    want = judge_log(eq, model, s_list)
    if [run.logs[i] for i in at] != [want]:
        p.append(f"the judge's log line {[run.logs[i] for i in at]!r}, want [{want!r}]")
    rel = [i for i, c in enumerate(run.calls) if c["label"] == RELAY]
    log_at = run.rec.get("log_at") or []
    if len(rel) != 1:
        p.append(f"{len(rel)} {RELAY} calls (one wanted)")
    elif at and (len(log_at) != len(run.logs) or log_at[at[0]] <= rel[0]):
        made = log_at[at[0]] if at[0] < len(log_at) else "?"
        p.append(f"the judge's log line comes before the relay call (logged after {made} calls; the relay is call "
                 f"{rel[0] + 1})")
    if run.logs != t0s.logs:
        p.append(f"logs differ from TL0(row, S)'s: {short([x for x in run.logs if x not in t0s.logs], 300)} vs "
                 f"{short([x for x in t0s.logs if x not in run.logs], 300)}")
    return p


def d_problems(run, t0s, setup, eq, relay):
    """(d): no round value, folder, lane list, coverage key, tag or relay answer in any facts-write prompt; J's keys
    are TL0's keys for the same write."""
    p = []
    args = run.args
    forbid = ["FAIL-OPEN", "FAIL-CLOSED", "judge_round", "judge_cap", "judge_base_sha", "judge_runs_dir", "Judge round",
              RELAY, "patch_only", "out_only", "no_result", json.dumps(lanes_of(setup), separators=(",", ":"))]
    for k in ("judge_runs_dir", "judge_base_sha"):
        if isinstance(args.get(k), str) and args[k]:
            forbid.append(args[k])
    rep = relay.get("report") if is_obj(relay) else None
    if isinstance(rep, str) and len(rep) >= 8:
        forbid += [rep.strip(), json.dumps(rep.strip())[1:-1]]
    cov = eq.get("coverage")
    if isinstance(cov, list) and cov:
        forbid.append(json.dumps(cov, separators=(",", ":"), ensure_ascii=False))
    mine, theirs = writes(run), writes(t0s)
    if not mine or len(mine) != len(theirs):
        p.append(f"{len(mine)} facts writes vs TL0(row, S)'s {len(theirs)} (equal, and at least one)")
    for n, c in enumerate(mine, 1):
        held = [s for s in forbid if s in c["prompt"]]
        if held:
            p.append(f"a facts-write prompt holds {short(held, 200)} (write {n})")
        if n <= len(theirs):
            _, j = writer_j(c, args, n)
            _, j0 = writer_j(theirs[n - 1], args, n)
            extra = sorted(keys_in(j) - keys_in(j0))
            if extra:
                p.append(f"a facts-write prompt holds keys TL0's J lacks {extra} (write {n})")
    return p


def first_problems(run, t0, w, work):
    """The first facts write equals TL0's for the same row, comes before the judge, and leaves the same file."""
    p = []
    jb = next((i for i, c in enumerate(run.calls) if c["label"] == JUDGE), len(run.calls))
    j0 = next((i for i, c in enumerate(t0.calls) if c["label"] == JUDGE), len(t0.calls))
    before = [c for c in run.calls[:jb] if c["label"] == WRITE]
    before0 = [c for c in t0.calls[:j0] if c["label"] == WRITE]
    if len(before) != 1 or len(before0) != 1:
        return [f"the first facts write: {len(before)} before the judge vs TL0's {len(before0)} (one each)"]
    if [view(c) for c in run.calls[:jb]] != [view(c) for c in t0.calls[:j0]]:
        p.append("the first facts write: the calls before the judge differ from TL0's")
    pb, mine = replay_writer(before[0], w, work)
    pt, theirs = replay_writer(before0[0], w, work)
    p += [f"the first facts write: {x}" for x in pb + pt]
    if mine is not None and theirs is not None and mine != theirs:
        p.append("the first facts write: the facts file differs from TL0's")
    return p


def problems_08(name, text, tmp_path, oracle=None, script="real"):
    p = guard_problems(C08, name)
    if name not in fixture(C08).get("rows", {}) or name not in ROWS[C08]:
        return p
    setup, exp = merged(C08, name), fixture(C08)["rows"][name]["expect"]
    parts = exp.get("parts", [])
    model = answering(setup)
    variants = setup.get("rounds") or [setup["round"]]
    for k, mode in enumerate(setup.get("modes", ["gate"])):
        work, repo, out = fresh(tmp_path, f"{name}-{mode}")
        w = w_base = None
        if mode == "gate":
            w = os.path.join(repo, ".claude", "worktrees", f"truth-{SLUG}-review")
            build_w(w)
            w_base = git(w, "rev-parse", "HEAD").strip()
        seen = []
        for vi, rnd in enumerate(variants):
            vs = dict(setup, round=rnd)
            row, eq, relay = build_row(C08, vs, exp, mode, work, repo, out, script, w_base)
            s_list, sp = expected_s(vs, eq, exp.get("reasons", {}))
            if k == 0 and vi == 0:
                p += definition_problems(name, vs, exp, eq)
            s_list = oracle_s(s_list, oracle, name)
            tag_v = f"{name} [{mode}{' R ' + str(rnd['judge_round']) if len(variants) > 1 else ''}]"
            run = run_of(os.path.join(work, f"build-{vi}"), text, row)
            t0s = run_of(os.path.join(work, f"tl0-s-{vi}"), base_text(), s_row(row, s_list, model))
            q = list(sp)
            if run.threw is not None and not run.deliberate:
                q.append(f"not a deliberate throw ({run.threw_name}): {short(run.threw, 300)!r}")
            if "b" in parts:
                q += b_problems(run, t0s, s_list, eq, model)
            t0 = run_of(os.path.join(work, f"tl0-{vi}"), base_text(), row) if ("c" in parts or "first" in parts) \
                else None
            if "c" in parts:
                if s_list:
                    q.append("row check: part (c) needs S empty")
                if t0.threw is not None:
                    q.append(f"row check: TL0 throws on the row: {short(t0.threw, 200)!r}")
                if run.threw is not None or run.returned != t0.returned:
                    q.append(f"returned differs from TL0's: "
                             f"{record_diff(record(run.rec), record(t0.rec))[-1:] or short(run.threw, 200)}")
            if mode == "gate":
                pa, mine = a_problems(run, t0s, s_list, eq, model, w, work)
                q += pa + d_problems(run, t0s, setup, eq, relay)
                if "first" in parts:
                    q += first_problems(run, t0, w, work)
                for s in exp.get("neither", []):
                    if any(re.search(r"(?<![A-Za-z0-9_])" + re.escape(s) + r"(?![A-Za-z0-9_])", c["prompt"])
                           for c in writes(run)):
                        q.append(f"a facts-write prompt holds {short(s, 60)!r}")
                seen.append(([c["prompt"] for c in writes(run)], mine))
                if "twice" in parts:
                    again = run_of(os.path.join(work, f"build-{vi}-again"), text, row)
                    diff = record_diff(record(again.rec), record(run.rec))
                    if diff or record(again.rec) != record(run.rec):
                        q.append(f"two runs differ: {diff or 'in a call key'}")
                    pa2, mine2 = a_problems(again, t0s, s_list, eq, model, w, work)
                    if mine is None or mine2 is None or hashlib.sha256(mine).hexdigest() != \
                            hashlib.sha256(mine2).hexdigest():
                        q.append("two runs leave facts files with different sha256 (or none)")
            p += [f"{tag_v}: {x}" for x in q]
        if "rounds" in parts and mode == "gate":
            if len(seen) != len(variants) or len(variants) < 2:
                p.append(f"{name}: row check: the rounds part needs two variants or more")
            elif any(s != seen[0] for s in seen[1:]):
                p.append(f"{name} [{mode}]: the rounds give different facts writes or facts files: "
                         f"{[len(s[0]) for s in seen]} writes")
    return p


PROBLEMS = {C06: problems_06, C07: problems_07, C08: problems_08}


def row_problems(cid, name, text, tmp_path, oracle=None, script="real"):
    return PROBLEMS[cid](name, text, tmp_path, oracle, script)


def child_row_problems(cid, name, tmp_path):
    """Row `name` on the child (the real script for 06ah), plus its pair: a row that holds today pairs with a row
    that needs the build (claims 0.4)."""
    text = child_text()
    p = row_problems(cid, name, text, tmp_path)
    pair = fixture(cid).get("rows", {}).get(name, {}).get("pair")
    if pair:
        p += row_problems(cid, pair, text, tmp_path)
    return p


def assert_row(cid, name, tmp_path):
    problems = child_row_problems(cid, name, tmp_path)
    assert not problems, "\n".join(problems)


# ---- the sample of slice B (test-only; written from loop-glue-b claims 0.1 as patches over TL0) ----------------------
SAMPLE_SETUP = r'''// <glue-b-sample> sample of loop glue slice B (test-only, never shipped; written from the claims): round mode
const gbHas = (k) => Object.prototype.hasOwnProperty.call(A, k) && A[k] !== undefined
const ROUND = gbHas('judge_round') ? A.judge_round : undefined
const CAP = gbHas('judge_cap') ? A.judge_cap : 3
const GB_LANES = LANE_UNITS ? LANE_UNITS.map((u) => u.key) : ['all']
const gbObj = (x) => x !== null && typeof x === 'object' && !Array.isArray(x)
const gbJ = (x) => (x === undefined ? 'undefined' : JSON.stringify(x))
const gbOwn = (o, k) => Object.prototype.hasOwnProperty.call(o, k)
const gbStrs = (x) => Array.isArray(x) && x.every((s) => typeof s === 'string')
function gbCount(a) {
  if (!gbObj(a)) return { bad: 'no answer' }
  if (a.exit !== 0) return { bad: `exit ${gbJ(a.exit)}` }
  if (a.ok !== true) return { bad: `ok ${gbJ(a.ok)}` }
  if (typeof a.report !== 'string') return { bad: 'report unreadable' }
  let V
  try { V = JSON.parse(a.report) } catch (err) { return { bad: 'report unreadable' } }
  if (!gbObj(V)) return { bad: 'report unreadable' }
  if (V.ok !== true) return { bad: 'report unreadable' }
  if (!gbObj(V.lanes)) return { bad: 'report unreadable' }
  for (const lk of GB_LANES) {
    if (!gbOwn(V.lanes, lk)) continue
    const L = V.lanes[lk]
    if (!gbObj(L)) return { bad: 'report unreadable' }
    if (![L.pairs, L.patch_only, L.out_only, L.no_result].every(gbStrs)) return { bad: 'report unreadable' }
    if (gbOwn(L, 'controls') && !gbStrs(L.controls)) return { bad: 'report unreadable' }
  }
  return { lanes: V.lanes }
}
function gbLaneSurvivors(eq, a) {
  const cnt = gbCount(a)
  const cov = Array.isArray(eq.coverage) ? eq.coverage : []
  const out = []
  for (const k of GB_LANES) {
    const E = cov.filter((x) => gbObj(x) && x.lane === k)
    const ent = E.length === 1 ? E[0] : null
    const p = ent ? ent.planted : undefined, r = ent ? ent.run : undefined, u = ent ? ent.unrun : undefined
    const possible = ent !== null && [p, r, u].every((x) => Number.isInteger(x) && x >= 0) && r <= p && r + u === p
    const why = []
    if (E.length === 0) why.push('no coverage entry')
    if (E.length >= 2) why.push(`${E.length} coverage entries`)
    if (ent !== null && !possible) why.push(`impossible counts (planted ${gbJ(p)}, run ${gbJ(r)}, unrun ${gbJ(u)})`)
    if (possible && u > 0) why.push(`${u} planted faults unrun (${typeof ent.why === 'string' && /\S/.test(ent.why) ? ent.why : 'no why given'})`)
    if (possible && ROUND === 1 && p === 0) why.push('planted 0 in round 1')
    if (cnt.bad) why.push(`saved runs not counted (${cnt.bad})`)
    const L = cnt.lanes && gbOwn(cnt.lanes, k) ? cnt.lanes[k] : null
    const pairs = L ? L.pairs.length + (gbOwn(L, 'controls') ? L.controls.length : 0) : 0
    const m = L ? L.patch_only.length + L.out_only.length + L.no_result.length : 0
    if (cnt.lanes && possible && pairs !== r) why.push(`${pairs} saved runs counted, ${r} reported run`)
    if (cnt.lanes && m > 0) why.push(`${m} saved faults without a complete run`)
    if (why.length) out.push({ mutant: `lane ${k} unchecked: ${why.join('; ')}`, input: `lane ${k}`, breaks: 'the judge must run and save every fault it plants', kill_row: `none: re-run the judge with every planted fault of lane ${k} run and saved`, fail: 'open' })
  }
  return out
}
// </glue-b-sample>
'''
SAMPLE_JUDGE = r'''// <glue-b-judge> sample (test-only): the round-mode schema and round block
const GB_SCHEMA = ROUND === undefined ? EQUIV_SCHEMA : { type: 'object', properties: {
  checked: { type: 'number' },
  survivors: { type: 'array', items: { type: 'object', properties: {
    mutant: { type: 'string' }, input: { type: 'string' }, breaks: { type: 'string' }, kill_row: { type: 'string' }, fail: { type: 'string', enum: ['open', 'closed'] } },
    required: ['mutant', 'input', 'breaks', 'kill_row', 'fail'] } },
  equivalent: { type: 'array', items: { type: 'object', properties: { mutant: { type: 'string' }, reason: { type: 'string' } }, required: ['mutant', 'reason'] } },
  summary: { type: 'string' },
  coverage: { type: 'array', items: { type: 'object', properties: { lane: { type: 'string' }, planted: { type: 'integer' }, run: { type: 'integer' }, unrun: { type: 'integer' }, why: { type: 'string' } }, required: ['lane', 'planted', 'run', 'unrun', 'why'] } } },
  required: ['checked', 'survivors', 'equivalent', 'summary', 'coverage'] }
const GB_KIND = ROUND === undefined ? '' : ROUND === 1 ? `Judge round ${ROUND} of ${CAP} (FRESH): beyond the faults listed above, plant fresh faults of your own where the claims say a build can go wrong, at least one per lane.`
  : ROUND < CAP ? `Judge round ${ROUND} of ${CAP} (FROZEN): re-plant every survivor the last judged round reported, and plant new faults only on the lines that git diff ${A.judge_base_sha}..${A.kill_sha} adds, nowhere else.`
  : `Judge round ${ROUND} of ${CAP} (CONFIRM ONLY): re-plant every survivor of every earlier round and plant nothing new; put any fresh fault idea in summary as an owner note, never in survivors.`
const GB_D = A.judge_runs_dir
const GB_LJ = JSON.stringify(GB_LANES)
const GB_JB = ROUND === undefined ? '' : `\n${GB_KIND}\nRuns folder: save your runs in ${GB_D}, outside every repo; the read-only rule and the worktree rule above do not cover ${GB_D}. Make ${GB_D}/<lane>/ for each lane of ${GB_LJ}, also where you plant nothing. For each fault you plant, pick an id of letters, digits, dots, dashes or underscores that starts with a letter or digit, and save ${GB_D}/<lane>/<id>.patch (the fault as a patch) and ${GB_D}/<lane>/<id>.out (the whole output of the run of that fault's rows, the test command's result line included).\nIn coverage give one entry per lane of ${GB_LJ}, in that order: lane; planted, the faults you planted there this round; run, those whose rows you ran with both files saved; unrun, planted minus run; why, the reason any planted fault stayed unrun ("" when none did).\nGive each survivor fail "open" when its fault lets a wrong build pass, skip or record a verdict the claims forbid (it needs a kill row), or fail "closed" when it can only make a build refuse or read red more often than the claims ask (an owner pick with a default).`
// </glue-b-judge>
'''
END_TL0 = ("log(`equivalents-judge (${equivBy}): ${equiv.checked} checked, ${equiv.survivors.length} survivors`)\n"
           "if (GATE) await writeFacts(equiv, equivBy)\n"
           "if (equiv.survivors.length) throw Fail(`equivalents-judge: ${equiv.survivors.length} mutant(s) the review "
           "called equivalent tell the builds apart — no handoff; add the kill rows, then resume: "
           "${equiv.survivors.map((s) => `${s.mutant}: ${s.breaks} (row: ${s.kill_row})`).join(' | ')"
           ".slice(0, 2500)}`)\n")
SAMPLE_END = r'''let GB_COUNT = null
let GB_S = equiv.survivors
if (ROUND !== undefined) {
  GB_COUNT = await agent(`Mechanical task, no judgment. Run EXACTLY:\npython3 -I ${scriptDirEarly}/judge_runs_check.py ${shq(A.judge_runs_dir)}\nReturn ok (true only when the exit code is 0), exit, and the printed JSON verbatim in report. Do not edit any file.\n${SAFETY}${KILL}`, { label: 'judge-runs-check', phase: 'Review', model: 'sonnet', effort: 'low', schema: CHECK_SCHEMA })
  GB_S = [...equiv.survivors, ...gbLaneSurvivors(equiv, GB_COUNT)]
}
log(`equivalents-judge (${equivBy}): ${equiv.checked} checked, ${GB_S.length} survivors`)
if (GATE) await writeFacts(ROUND === undefined ? equiv : { ...equiv, survivors: GB_S }, equivBy)
if (ROUND === undefined) {
  if (equiv.survivors.length) throw Fail(`equivalents-judge: ${equiv.survivors.length} mutant(s) the review called equivalent tell the builds apart TODAY_DASH no handoff; add the kill rows, then resume: ${equiv.survivors.map((s) => `${s.mutant}: ${s.breaks} (row: ${s.kill_row})`).join(' | ').slice(0, 2500)}`)
} else if (GB_S.length) {
  const gbTag = (s) => (s && s.fail === 'closed' ? 'FAIL-CLOSED' : 'FAIL-OPEN')
  const gbCap = ROUND === CAP
  const gbB = gbCap ? [] : GB_S.filter((s) => gbTag(s) === 'FAIL-OPEN')
  const gbO = gbCap ? GB_S : GB_S.filter((s) => gbTag(s) === 'FAIL-CLOSED')
  const gbLB = gbB.map((s) => `${s.mutant}: ${s.breaks} (row: ${s.kill_row}) [${gbTag(s)}]`).join(' | ').slice(0, 2500)
  const gbLO = gbO.map((s) => `${s.mutant}: ${s.breaks} [${gbTag(s)}]`).join(' | ').slice(0, 2500)
  if (gbB.length) throw Fail(`equivalents-judge: ${gbB.length} mutant(s) the review called equivalent tell the builds apart TODAY_DASH no handoff; add the kill rows, then resume: ${gbLB}${gbO.length ? ` OWNER_DOT owner picks: ${gbLO}` : ''}`)
  throw Fail(`equivalents-judge: ${gbO.length} owner pick(s) TODAY_DASH no handoff; record each pick with its default in the claims doc's section 4, then re-run judge round ${ROUND} with a new kill_sha: owner picks: ${gbLO}`)
}
'''.replace("TODAY_DASH", "—").replace("OWNER_DOT", "·")
SAMPLE_PATCHES = [
    ("const CTX = (A.context_paths || [])", SAMPLE_SETUP + "const CTX = (A.context_paths || [])"),
    ("const equivPrompt = `READ-ONLY second judge (R18).", SAMPLE_JUDGE + "const equivPrompt = `READ-ONLY second judge (R18)."),
    ("${SAFETY}${KILL}`\nlet equiv = await agent(", "${SAFETY}${GB_JB}${KILL}`\nlet equiv = await agent("),
    ("model: recheckModel, effort: 'high', schema: EQUIV_SCHEMA })", "model: recheckModel, effort: 'high', schema: GB_SCHEMA })"),
    ("model: recheckAlt, effort: 'high', schema: EQUIV_SCHEMA })", "model: recheckAlt, effort: 'high', schema: GB_SCHEMA })"),
    (END_TL0, SAMPLE_END),
]


@functools.lru_cache(maxsize=None)
def sample_text():
    return apply_edits(base_text(), SAMPLE_PATCHES, "sample")


def write_sample(path):
    """Write the sample out, e.g. to run every row test on it: TRUTH_CHILD_WORKFLOW=<path> (every row green)."""
    with open(path, "w", encoding="utf-8") as f:
        f.write(sample_text())


def mutate(text, m):
    return apply_edits(text, [(e["find"], e["replace"]) for e in m.get("edits", [])], m["name"])


def check_mutant(cid, name, tmp_path):
    """A mutant entry: every named row holds on the sample, turns red on the planted fault (TL0 itself for `target:
    base`, or the perturbed oracle) for the named reason, and (red today by design) the first named row and its pair
    hold on the real child."""
    assert name in MUTANTS[cid], f"{cid} mutant {name}: a fixture entry MUTANTS does not list (mutants-listed guard)"
    entries = [m for m in fixture(cid).get("mutants", []) if m["name"] == name]
    assert len(entries) == 1, f"{cid} mutant {name}: {len(entries)} entries in the fixture (mutants-listed guard)"
    m = entries[0]
    assert m.get("rows") and m.get("problem_contains"), f"{name}: no rows or no problem_contains (it proves nothing)"
    sample = sample_text()
    for r in m["rows"]:
        good = row_problems(cid, r, sample, tmp_path, script="doc")
        assert not good, f"the sample misses row {r} (a row no build could meet?): {good}"
    if m.get("target") == "base":
        bad = base_text()
    else:
        bad = mutate(sample, m)
        assert bad != sample or m.get("oracle"), f"{name} changes nothing and perturbs no oracle"
        ok, err = parses(bad, tempfile.mkdtemp(prefix="parse-", dir=str(tmp_path)))
        assert ok, f"{name} does not parse (a syntax error never counts as the kill): {err}"
    for r in m["rows"]:
        probs = row_problems(cid, r, bad, tmp_path, oracle=m.get("oracle"), script="doc")
        assert probs, f"{name} survives row {r} (UNKNOWN: the row cannot say no to this fault)"
        assert any(m["problem_contains"] in x for x in probs), f"{name} turns row {r} red for another reason: {probs}"
    today = child_row_problems(cid, m["rows"][0], tmp_path)
    assert not today, "red today by design (the child is not built): " + "\n".join(today)


# ---- tests ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", row_params(C06))
def test_C_GLB_06_round_mode_adds_one_open_survivor_per_unchecked_lane_with_every_reason_in_order(tmp_path, name):
    """@claim C-GLB-06 · rows 06a-06ah, the review's variants (06c-ws, 06d-near, 06e-three, 06m-absent, 06l-dup,
    06l-dupmany, 06l-dupall, 06z-dup, 06z-dupall, 06n-impossible, 06q-array, 06r-string, 06r-missing, 06s-one, 06s-string, 06s-missing, 06u-array, 06v-patch, 06v-out,
    06v-nores, 06v-second, 06v-last, 06w-one) and extensions, each plain and gate: S = the judge's survivors as answered, then
    one open lane survivor per lane whose coverage or saved runs do not check out, its mutant text naming every reason
    r1-r8 in order, in LANES order; S shows whole in the throw (MB or MO), in the judge's log count and under the gate
    in the second facts write's J. The reasons each row lists must equal REASONS_k restated from claims 0.1.
    Rows that hold today (S empty) pair with 06m (red today: TL0 adds no lane survivor and hands off)."""
    assert_row(C06, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C06))
def test_C_GLB_06_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-GLB-06 · can say NO: the judge's counts trusted, r7 against planted, the round-1 floor in every round or
    never or without the possible-counts test, the first or the last of several entries, r2 stopped at exactly two, a
    fraction floored, `"3"` read as 3, the sum test skipped, exit 0 with ok false, a lenient report, each reason test
    (r1-r8) removed or widened, each COUNT_OK part removed or loosened (ok truthy or absent, exit read with `!=` or
    `Number()` or absent, an array as the answer or as V.lanes, the report's ok truthy, one list or the items past
    the first or the last lane unchecked), ok or exit printed without J*, a lane matched by trim, case, `includes`,
    `startsWith` or `==`, a lane V lacks counted as its reported run, the pairs or the incomplete lists counted as a set of distinct ids (in every lane, by lane
    position or in single-lane mode), the
    own-key test, lanes outside LANES, S or LS sorted, LS first, r8 dropped, the why trimmed or cut to the space as white space; TL0 as the null-target and each
    perturbed expected value turn their rows red."""
    check_mutant(C06, name, tmp_path)


@pytest.mark.parametrize("name", row_params(C07))
def test_C_GLB_07_the_review_end_splits_survivors_into_kill_rows_and_owner_picks_and_throws(tmp_path, name):
    """@claim C-GLB-07 · rows 07a-07o, 07j-mo and the review's 07h-array, 07k-mo, 07k-astral, 07a-default and
    07d-default: before the cap FAIL-OPEN survivors throw MB with their kill rows and tags, FAIL-CLOSED ones follow
    under ` · owner picks: `; at the cap, or with only closed ones, MO names no kill row and the round to re-run (C is
    3 when judge_cap is absent); a tag other than the exact string `closed` reads FAIL-OPEN, a list that holds it too;
    each list cut at 2,500 characters (UTF-16 code units, as `slice(0, 2500)` counts them); no handoff after a throw,
    the handoff when S is empty; under the gate TL0(row, S)'s facts tail.
    Row 07i (holds today) pairs with 07b (red today: TL0 names a kill row for every survivor)."""
    assert_row(C07, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C07))
def test_C_GLB_07_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-GLB-07 · can say NO: the cap test `R >= C - 1` or `R > C`, closed survivors among the kill rows, kill
    rows at the cap, a handoff at the cap, a missing or mis-cased or padded tag read as closed, the tag read with `==`
    or `String()` or from the first item of a list, |S| as the count, no cut or another cut (1,500; 2,000 for the
    owner-pick list of the cap message; a cut by code points), C defaulted to 2, 4 or 5, the round from judge_cap, a
    throw past TL's helper, owner picks with kill rows, lane survivors tagged closed or blocking at the cap, a throw
    with S empty, escaped bars, another separator (a comma too); TL0 as the null-target and each perturbed expected
    value turn their rows red."""
    check_mutant(C07, name, tmp_path)


@pytest.mark.parametrize("name", row_params(C08))
def test_C_GLB_08_the_facts_keep_todays_shape_and_hold_s_and_the_logs_and_result_stay_todays(tmp_path, name):
    """@claim C-GLB-08 · rows 08a-08j and 08a-fallback: under the gate the facts write after the relay equals
    TL0(row, S)'s (J survivors = S with four keys; an equivalent entry keeps TL0's `equivalent: [{mutant}]` shape, rows
    08i and 08j) and truth_gate.py leaves the same facts file from both; the first
    write equals TL0's, before the judge; the judge's log line counts |S| after the relay call and the logs equal
    TL0(row, S)'s; with S empty `returned` equals TL0's; no round value, folder, lane list, coverage key, tag or relay
    answer in any facts-write prompt; three rounds give the same facts writes; two runs give the same records and
    facts file. Every row reads red today on its own: TL0 makes no relay call, so no facts write or log line follows
    one, and its facts hold the judge's survivors only."""
    assert_row(C08, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C08))
def test_C_GLB_08_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-GLB-08 · can say NO: `fail` written into each survivor, a round slot, the lane survivors left out of the
    facts, the judge's own count logged, the log line before the relay, an extra log line, the count answer added to
    `returned`, the first facts write moved after the relay, the coverage list in the facts, the first-choice model
    named after a fallback, an equivalent entry's reason kept in the facts or its list dropped (08i, 08j); TL0 as the
    null-target and a dropped expected survivor turn their rows red."""
    check_mutant(C08, name, tmp_path)
