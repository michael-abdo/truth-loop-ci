"""The child's four loop-glue args, kept neutral and checked: claims C-GLUE-04 and C-GLUE-05 of
docs/specs/loop-glue-claims.md (lane `child-args`).

The child (TL) is truth-loop.workflow.js beside this file; TRUTH_CHILD_WORKFLOW=<path to a scratch copy> points every
test at another text (the mutation sweep, or the sample written out by write_sample). Every test names its claim in
its name and carries an `@claim` tag. Rows come from fixtures/known-bad/C-GLUE-04.child-args.json and
C-GLUE-05.child-args.json: the doc's rows with their setups and expected values, plus extension rows (a `-` suffix).
ROWS below is the rows-listed guard both ways (R10): a listed row the fixture lacks, or a fixture row ROWS lacks, reads
red. MUTANTS is the same guard for the mutants each claim names.

Stub (claims 0.3): the C-stub of test_truth_child_changes.py, imported (never copied) and patched at two anchors that
each occur once. At `ctx.args = ...` a row may name `undefined_args`, keys the stub then sets to undefined inside the
workflow's realm, because JSON cannot carry undefined and claims 0.1 counts a key whose value is undefined as absent.
At `schema_keys: ...` each call also records `schema_json`, its whole schema text: claims 0.1 lets a record carry the
top-level keys only, but TL0's TESTS_SCHEMA holds a nested `pattern` (the 2026-11-10 fix), so C-GLUE-04 compares the
whole text. Each stub run gets its own temp folder and 60 s; a timeout reads red, never a retry (R13); node or git
absent reads red, never a skip (R1).

Oracles (R17): TL0 = the child at base 09ee981b, read by `git show` and checked against the full sha256 the claims
header pins (never the build's own output); the doc's own definitions (the neutral values, the message prefix, the
facts tail, the arg names, row 06a's kept files); the args each row chose.

C-GLUE-04 (rows 04a-04k): per row, TL runs four times (the new args absent, the neutral values, absent again, and the
four keys present with the value undefined) and each record (calls: label, model, effort, phase, prompt, the whole
schema text; threw and threw_name; logs; returned) must equal TL0's record for the row, whole. TL0 also runs once with the neutral
values and must give the same record (the oracle check that TL0 reads none of the args). The `absent again` run equals
the first under this stub (a fresh node process per run; the clock and random numbers throw): it adds no catch of its
own, so the neutral and undefined runs carry the weight, and a run-bound mutant (`runs` in its entry: false read as
resume, a pasted default list, presence by key alone, dedupe only while listed) must turn its rows red in exactly those
runs. Three faults bound to a mode give the rows that mode owns a catch the plain row 04a lacks: `KILL undefined`
in the gate-only facts-write prompt (04b, 04d), on the fallback calls of the re-check and the judge only (04i), and
in the two throw messages (04g, 04h). A row check on TL0's record (its `expect`: label counts, throw, prompt
substrings) proves the row runs what it says, so no row passes over zero calls (T2). The rows hold today, so each
test pairs with row 06a (the child-files lane's claim): with units_regression_files [tests/test_old.py] in lane mode,
each of the three claims_check prompts must be TL0's with the (`--tests`, `<wt>/tests/test_old.py`) word pair cut and
every other line kept, the kept files test_base, test_lane_a, test_lane_b in that order. That half needs the build.

C-GLUE-05 (rows 05a-05au and extensions): a bad row holds one bad value and runs in each of its modes (plain and gate
unless the row names one, the pipeline's test_command modes for 05s-pipeline). It must throw a deliberate Error before
any agent call (zero calls), the message starting `truth-telling-loop: `, holding each name the row lists (both names
for a forbidden pair) and no other new arg's name (T8: one message that lists all four names points at none; the row's
`also` allows a kill_note message to name kill_sha), ending ` [facts-sha256: none]` under gate_scripts_dir and
facts_path, holding no `[facts-sha256:` without them. A today row (it also fails one of today's three checks: 05ak,
05ak-facts, 05ak-doctrine) must throw TL0's message for the same row, with zero calls. A good row must reach TL0's first
agent call and end as TL0 ends (a throw TL0 lacks = a good value refused); good and today rows hold today, so each
pairs with a bad row (`pair`), which needs the build. Forbidden pairs (both names): 05r (review_resume true with
kill_sha) and 05ac (kill_note without kill_sha), the two rules of claims 0.2 that tie one new arg to another; every
other bad row names its own arg (05q too: test_units is absent there). Lane-mode type rows (05n-05p) run with lanes,
where true itself passes, so only the type rule can refuse them; 05l lists lane-a's file in units_test_files too, so
only the new_test_file rule refuses it. The extension rows isolate one check each: 05f-mid (a mid-path `.`), 05h-space,
-tab, -newline, -paren, -open, -close (whitespace, each parenthesis), 05i-prefix, -suffix, -tsx (each anchor of the
test-file rule), 05q-empty, 05s-pipeline; the good extensions are 05an-ts, 05an-chars, 05aq-kill, 05au-blank and
05au-combined (all four args valid together).

Can say NO (R6, R18): the code faults (`mutants` in each fixture) are planted in a sample of the four args written
here from the doc's text as patches over TL0 (SAMPLE_PATCHES; test-only, never shipped, never the build). The sample
meets every named row; each fault turns its named rows red for its named reason and still parses; `target: base` runs
TL0 itself (the null-target); an `oracle` entry perturbs one expected value instead (the null-oracle). Each mutant
test ends with its first row, and that row's pair, on the real child, so it reads red until the build. A fixture mutant
that MUTANTS lacks reads red (the mutants-listed guard), as does a `runs` entry outside the RUNS_04 labels. Every
row stands in some mutant's `rows` (the rows-covered guard, both claims): a row no planted fault names has never shown
it can say NO, so its test reads red.

Red today by design: TL0 reads none of the four args, so every bad row runs to its end, and row 06a keeps every pair;
every row test and every mutant test reads red today, and none reads green.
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
from test_truth_child_changes import (  # noqa: E402  explicit names only: the house C-stub, its row builder, helpers
    NOT_A_DELIBERATE_THROW, Run, apply_edits, cstub_js, need, parses, short, stub_row, workflow_body)

CHILD = os.environ.get("TRUTH_CHILD_WORKFLOW") or os.path.join(HERE, "truth-loop.workflow.js")
FIXTURES = os.path.join(PLUGIN, "fixtures", "known-bad")
LANE = "child-args"
BASE_COMMIT = "09ee981b3116bc5b6eb94227a89be8586c3dd5c4"  # claims header: Today = base 09ee981b of truth-loop/v2
BASE_SHA256 = "c4fc69e97b61b1728b35235d810b123bcbc5c1d870ea319cbc129b0307e19a3b"  # claims header: TL, 581 lines
NODE_TIMEOUT = 60  # seconds per stub run; a hang reads red, never a retry (R13)

C04, C05 = "C-GLUE-04", "C-GLUE-05"
NEW_ARGS = ("units_regression_files", "review_resume", "kill_sha", "kill_note")  # claims 0.2
NEUTRAL = {"units_regression_files": [], "review_resume": False}  # claims 0.1: kill_sha and kill_note have none
PREFIX = "truth-telling-loop: "  # C-GLUE-05: the message starts so
TAIL = " [facts-sha256: none]"  # C-GLUE-05 (C-TRUTH-33's rule): with gate_scripts_dir and facts_path
TAIL_MARK = "[facts-sha256:"  # without gate_scripts_dir no message holds it
DOC_NOT_DELIBERATE = ("ParseError", "Unsettled", "TypeError", "ReferenceError", "SyntaxError", "RangeError")
CHECK_LABELS = ("claims-check", "claims-check-final", "claims-check-spec")  # claims 0.1: the check prompts
CALL_KEYS = ("label", "model", "effort", "phase", "prompt", "schema_keys", "schema_json")  # claims 0.1 + C-GLUE-04: a call
RUNS_04 = (("absent", None), ("neutral", NEUTRAL), ("absent again", None), ("undefined", "undefined"))

ROWS = {  # the doc's rows plus listed extensions (rows-listed guard, R10)
    C04: ["04a", "04b", "04c", "04d", "04e", "04f", "04g", "04h", "04i", "04j", "04k"],
    C05: [f"05{x}" for x in "abcdefghijklmnopqrstuvwxyz"] + [f"05a{x}" for x in "abcdefghijklmnopqrstu"]
    + ["05f-mid", "05h-space", "05h-tab", "05h-newline", "05h-paren", "05h-open", "05h-close", "05i-prefix",
       "05i-suffix", "05i-tsx", "05m-absent", "05q-empty", "05s-pipeline", "05ak-facts", "05ak-doctrine", "05an-ts",
       "05an-chars", "05aq-kill", "05au-blank", "05au-combined"],
}
MUTANTS = {  # the faults each claim names, plus listed extras (mutants-listed guard)
    C04: ["dedupe-while-filtering", "kill-undefined-without-kill-sha", "bare-newline-without-kill-sha",
          "claims-commit-from-kill-sha-alone", "false-read-as-resume", "pasted-default-regression-list",
          "presence-by-key-alone", "clock-read-for-a-prompt", "dedupe-only-when-listed", "sort-while-filtering",
          "kill-undefined-in-facts-prompt", "kill-undefined-on-fallback-calls", "throw-messages-edited",
          "nested-schema-pattern-dropped",
          "null-target-base", "oracle-base-prompt", "oracle-pair-file"],
    C05: ["check-removed-urf-array", "check-removed-urf-string", "check-removed-urf-space", "check-removed-urf-root",
          "check-removed-urf-dotdot", "check-removed-urf-normal", "check-removed-urf-test-file",
          "check-removed-urf-new-test-file", "check-removed-urf-member", "urf-member-only-when-present",
          "check-removed-rr-boolean",
          "check-removed-rr-lanes", "check-removed-rr-kill", "check-removed-ks-string", "check-removed-ks-pattern",
          "check-removed-kn-needs-sha", "check-removed-kn-string", "check-removed-kn-breaks",
          "checks-after-claims-call", "checks-after-tests-call", "checks-before-today",
          "sha-pattern-unanchored", "sha-pattern-case-blind", "sha-pattern-7-64", "throw-skips-fail-helper",
          "string-read-as-list", "true-string-read-as-true", "sha-trimmed", "sha-lower-cased",
          "null-read-as-absent", "falsy-read-as-absent", "refuse-every-new-arg", "sha-pattern-8-40",
          "sha-pattern-7-39", "refuse-repeat", "refuse-edit-file", "refuse-outside-lanes",
          "refuse-false-outside-lanes", "refuse-note-characters", "refuse-empty-list", "test-file-rule-py-only",
          "refuse-false-with-kill", "generic-message-names-all", "normal-form-weakened", "urf-space-only",
          "urf-no-close-paren", "urf-no-open-paren", "test-file-rule-no-start-anchor", "test-file-rule-no-end-anchor",
          "checks-skipped-with-test-command", "refuse-blank-note", "refuse-path-characters", "refuse-combination",
          "null-target-base", "oracle-name", "oracle-tail", "oracle-prefix", "oracle-today", "oracle-good-first-label"],
}


# ---- the stub: the house C-stub, patched at two anchors: a row can make a key present with the value undefined, ----
# ---- and each call records its whole schema text beside the top-level keys ------------------------------------------
ARGS_ANCHOR = "ctx.args = sc.args_absent ? undefined : innerParse(JSON.stringify(sc.args))\n"
UNDEFINED_ARGS_JS = "if (ctx.args && Array.isArray(sc.undefined_args)) for (const k of sc.undefined_args) ctx.args[k] = undefined\n"
SCHEMA_ANCHOR = "schema_keys: o.schema && o.schema.properties ? Object.keys(o.schema.properties) : null,"
SCHEMA_JSON_JS = " schema_json: o.schema === undefined ? null : JSON.stringify(o.schema),"


@functools.lru_cache(maxsize=None)
def glue_stub_js():
    js = cstub_js()
    for anchor in (ARGS_ANCHOR, SCHEMA_ANCHOR):
        assert js.count(anchor) == 1, f"the C-stub's anchor must occur exactly once: {anchor!r}"
    js = js.replace(ARGS_ANCHOR, ARGS_ANCHOR + UNDEFINED_ARGS_JS)
    return js.replace(SCHEMA_ANCHOR, SCHEMA_ANCHOR + SCHEMA_JSON_JS)


def run_glue(work, text, row):
    """One stub run of `text` with `row` in a fresh folder; the record is the stub's JSON (never the oracle)."""
    node = need("node")
    os.makedirs(work)
    stub, body, rowf = (os.path.join(work, n) for n in ("cstub.cjs", "body.js", "row.json"))
    for path, data in ((stub, glue_stub_js()), (body, workflow_body(text)), (rowf, json.dumps(row))):
        with open(path, "w", encoding="utf-8") as f:
            f.write(data)
    p = subprocess.run([node, stub, body, rowf], cwd=work, capture_output=True, text=True, timeout=NODE_TIMEOUT)
    assert p.returncode == 0, f"the stub itself failed (exit {p.returncode}): {p.stderr[-2000:]}"
    return json.loads(p.stdout)


def child_text():
    with open(CHILD, encoding="utf-8") as f:
        return f.read()


@functools.lru_cache(maxsize=None)
def base_text():
    """TL0 by `git show`, checked against the full sha256 the claims header pins (the differential's oracle)."""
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


def row_params(cid):
    return ROWS[cid] + [r for r in fixture(cid).get("rows", {}) if r not in ROWS[cid]]


def mutant_params(cid):
    return MUTANTS[cid] + [m["name"] for m in fixture(cid).get("mutants", []) if m["name"] not in MUTANTS[cid]]


def copy(v):
    return json.loads(json.dumps(v))


def glue_row(cid, setup, mode, repo):
    """The house row (stub_row) for one mode of a fixture row: the fixture's lanes when the row asks, then its args."""
    house = {k: v for k, v in setup.items() if k not in ("modes", "lanes", "args", "mode")}
    house["mode"] = mode
    args = {}
    if setup.get("lanes"):
        lanes = fixture(cid).get("lanes")
        assert lanes, f"{cid}: a row asks for the fixture's lanes and the fixture has none"
        args.update(copy(lanes))
    args.update(copy(setup.get("args", {})))
    house["args"] = args
    return stub_row(house, repo)


def variant(row, how):
    r = copy(row)
    if how == "undefined":
        r["undefined_args"] = list(NEW_ARGS)
    elif how:
        r["args"].update(copy(how))
    return r


def fresh(tmp_path, name):
    work = tempfile.mkdtemp(prefix=f"{name}-", dir=str(tmp_path))
    repo = os.path.realpath(os.path.join(work, "repo"))
    os.makedirs(repo)
    return work, repo


def is_gate(row):
    return "gate_scripts_dir" in row["args"] and "facts_path" in row["args"]


# ---- C-GLUE-04: whole records equal TL0's ---------------------------------------------------------------------------
def record(rec):
    return {"calls": [{k: c.get(k) for k in CALL_KEYS} for c in rec["calls"]], "threw": rec["threw"],
            "threw_name": rec["threw_name"], "logs": rec["logs"], "returned": rec["returned"]}


def line_diff(a, b):
    """The first differing line, shown from 40 characters before the first differing character."""
    la, lb = str(a).split("\n"), str(b).split("\n")
    for i, (x, y) in enumerate(zip(la, lb)):
        if x != y:
            k = next((j for j, (c, d) in enumerate(zip(x, y)) if c != d), min(len(x), len(y)))
            s = max(0, k - 40)
            return f"line {i + 1} from char {s}: {short(x[s:], 160)!r} vs {short(y[s:], 160)!r}"
    return f"{len(la)} lines vs {len(lb)}: extra {short(la[len(lb):] or lb[len(la):], 160)!r}"


def record_diff(got, want):
    out = []
    g, w = got["calls"], want["calls"]
    if len(g) != len(w):
        out.append(f"{len(g)} calls vs TL0's {len(w)}: {short([c['label'] for c in g], 200)} vs "
                   f"{short([c['label'] for c in w], 200)}")
    for i, (a, b) in enumerate(zip(g, w)):
        if a != b:
            keys = [k for k in CALL_KEYS if a.get(k) != b.get(k)]
            text = next((k for k in ("prompt", "schema_json") if k in keys), None)
            how = line_diff(a[text], b[text]) if text else short({k: (a.get(k), b.get(k)) for k in keys}, 200)
            out.append(f"call {i + 1} ({b['label']}) differs in {keys}: {how}")
            break
    for k in ("threw", "threw_name"):
        if got[k] != want[k]:
            out.append(f"{k} {short(got[k], 160)!r} vs TL0's {short(want[k], 160)!r}")
    if got["logs"] != want["logs"]:
        out.append(f"logs differ: {short([x for x in got['logs'] if x not in want['logs']], 200)} vs "
                   f"{short([x for x in want['logs'] if x not in got['logs']], 200)}")
    if got["returned"] != want["returned"]:
        gr, wr = got["returned"], want["returned"]
        if isinstance(gr, dict) and isinstance(wr, dict):
            out.append(f"returned differs in {sorted(k for k in set(gr) | set(wr) if gr.get(k, '<absent>') != wr.get(k, '<absent>'))}")
        else:
            out.append(f"returned {short(gr, 120)} vs TL0's {short(wr, 120)}")
    return out


def row_check_problems(rec, exp):
    """The row runs what it says, read on TL0's record (never the build's): label counts, the throw, prompt text."""
    p = []
    labels = [c["label"] for c in rec["calls"]]
    if not labels:
        p.append("row check: TL0 makes no call for this row (a vacuous row)")
    for label, n in exp.get("labels", {}).items():
        if labels.count(label) != n:
            p.append(f"row check: TL0 makes {labels.count(label)} {label} calls, the row says {n}")
    if "throws" in exp and (rec["threw"] is not None) != exp["throws"]:
        p.append(f"row check: TL0 {'throws' if rec['threw'] else 'does not throw'}: {short(rec['threw'], 160)!r}")
    for s in exp.get("throw_has", []):
        if s not in (rec["threw"] or ""):
            p.append(f"row check: TL0's throw lacks {s!r}")
    for label, subs in exp.get("holds", {}).items():
        prompts = [c["prompt"] for c in rec["calls"] if c["label"] == label]
        if not prompts:
            p.append(f"row check: TL0 makes no {label} call")
        for s in subs:
            if not all(s in q for q in prompts):
                p.append(f"row check: a TL0 {label} prompt lacks {s!r}")
    for label, counts in exp.get("count", {}).items():
        prompts = [c["prompt"] for c in rec["calls"] if c["label"] == label]
        if not prompts:
            p.append(f"row check: TL0 makes no {label} call")
        for s, n in counts.items():
            for q in prompts:
                if q.count(s) != n:
                    p.append(f"row check: a TL0 {label} prompt holds {s!r} {q.count(s)} times, the row says {n}")
    return p


def perturb(rec, oracle):
    """Null-oracle: one word of TL0's expected record changed (the change must land, or the oracle proves nothing)."""
    o = (oracle or {}).get("perturb_base")
    if not o:
        return rec
    rec = copy(rec)
    hits = [c for c in rec["calls"] if c["label"] == o["label"] and o["find"] in c["prompt"]]
    assert hits, f"oracle perturb_base: no {o['label']} prompt holds {o['find']!r}"
    hits[0]["prompt"] = hits[0]["prompt"].replace(o["find"], o["replace"], 1)
    return rec


def rows_covered_problems(cid, name):
    """Rows-covered guard (R18): a row no planted fault names has never shown it can say NO, so it reads red."""
    if any(name in m.get("rows", []) for m in fixture(cid).get("mutants", [])):
        return []
    return [f"{name}: no mutant of fixtures/known-bad/{cid}.{LANE}.json names this row, so no planted fault shows it "
            f"can say NO (rows-covered guard)"]


def problems_04(name, text, tmp_path, oracle=None):
    rows = fixture(C04).get("rows", {})
    if name not in ROWS[C04]:
        return [f"{name}: a fixture row ROWS does not list (rows-listed guard)"]
    if name not in rows:
        return [f"{C04} row {name}: missing from fixtures/known-bad/{C04}.{LANE}.json (rows-listed guard)"]
    setup, exp = rows[name]["setup"], rows[name].get("expect", {})
    work, repo = fresh(tmp_path, name)
    row = glue_row(C04, setup, setup.get("mode", "plain"), repo)
    present = [k for k in NEW_ARGS if k in row["args"]]
    if present:
        return [f"{name}: the row sets {present} itself; a C-GLUE-04 row runs without the new args"]
    base = record(run_glue(os.path.join(work, "tl0"), base_text(), row))
    p = rows_covered_problems(C04, name) + [f"{name}: {x}" for x in row_check_problems(base, exp)]
    if record(run_glue(os.path.join(work, "tl0-neutral"), base_text(), variant(row, NEUTRAL))) != base:
        p.append(f"{name}: oracle: TL0 gives another record with the neutral values (claims 0.1: TL0 reads none)")
    want = perturb(base, oracle)
    for k, (label, how) in enumerate(RUNS_04):
        got = record(run_glue(os.path.join(work, f"run-{k + 1}"), text, variant(row, how)))
        p += [f"{name} ({label}): differs from TL0: {x}" for x in record_diff(got, want)]
    return p


def drop_pairs(words, files):
    """claims 0.1 drop, word pair by word pair: (`--tests`, `<wt>/<f>`) goes when f is in `files`, <wt> the --root."""
    wt = words[words.index("--root") + 1] if "--root" in words[:-1] else None
    out, i = [], 0
    while i < len(words):
        if wt and words[i] == "--tests" and i + 1 < len(words) and words[i + 1].startswith(wt + "/") \
                and words[i + 1][len(wt) + 1:] in files:
            i += 2
            continue
        out.append(words[i])
        i += 1
    return out, wt


def pair_06a_problems(text, tmp_path, oracle=None):
    """Row 06a, the half that needs the build: the three check prompts are TL0's minus the S pairs, nothing else."""
    pair = fixture(C04).get("pair") or {}
    if pair.get("row") != "06a":
        return [f"pair 06a: missing from fixtures/known-bad/{C04}.{LANE}.json"]
    s_files = list((oracle or {}).get("pair_S") or pair["expect"]["S"])
    kept = pair["expect"]["kept"]
    work, repo = fresh(tmp_path, "pair-06a")
    row = glue_row(C04, pair["setup"], pair["setup"].get("mode", "plain"), repo)
    if row["args"].get("units_regression_files") != pair["expect"]["S"]:
        return [f"pair 06a: the row passes {row['args'].get('units_regression_files')!r}, not S {pair['expect']['S']!r}"]
    t_run = Run(run_glue(os.path.join(work, "tl0"), base_text(), row), row, base_text())
    p_run = Run(run_glue(os.path.join(work, "stub"), text, row), row, text)
    p = []
    for label in CHECK_LABELS:
        tc, pc = t_run.labelled(label), p_run.labelled(label)
        if not tc or len(tc) != len(pc):
            p.append(f"pair 06a: {len(pc)} {label} calls vs TL0's {len(tc)} (equal, and at least one)")
        for k, (t, q) in enumerate(zip(tc, pc)):
            tl, ql = t["prompt"].split("\n"), q["prompt"].split("\n")
            ti = [i for i, x in enumerate(tl) if "claims_check.py" in x]
            qi = [i for i, x in enumerate(ql) if "claims_check.py" in x]
            if len(ti) != 1 or len(qi) != 1:
                p.append(f"pair 06a: {label} {k + 1}: {len(qi)} command lines vs TL0's {len(ti)} (one each)")
                continue
            if tl[:ti[0]] + ["<cmd>"] + tl[ti[0] + 1:] != ql[:qi[0]] + ["<cmd>"] + ql[qi[0] + 1:]:
                p.append(f"pair 06a: {label} {k + 1}: a line other than the command line differs from TL0's")
            want, wt = drop_pairs(tl[ti[0]].split(" "), set(s_files))
            got = ql[qi[0]].split(" ")
            if got != want:
                p.append(f"pair 06a: {label} {k + 1}: the command line is not TL0's minus the S pairs: "
                         f"{short(' '.join(got), 300)!r}")
            files = [got[i + 1][len(wt) + 1:] for i in range(len(got) - 1)
                     if wt and got[i] == "--tests" and got[i + 1].startswith(wt + "/")]
            if files != kept:
                p.append(f"pair 06a: {label} {k + 1}: --tests files {files} are not the row's {kept}")
    return p


# ---- C-GLUE-05: a bad value throws before any agent; a good value passes ---------------------------------------------
def bad_problems(run, exp, gate):
    q = []
    lost = [n for n in DOC_NOT_DELIBERATE if n not in NOT_A_DELIBERATE_THROW]
    if lost:
        q.append(f"the imported NOT_A_DELIBERATE_THROW lacks the doc's {lost}")
    if not exp.get("names"):
        q.append("the row lists no arg name (expect.names): it would assert nothing")
    if run.calls:
        q.append(f"{len(run.calls)} agent calls before the throw (zero expected): "
                 f"{short([c['label'] for c in run.calls], 160)}")
    if run.threw is None:
        q.append("no throw: the bad value ran to the end")
        return q
    if not run.deliberate:
        q.append(f"not a deliberate throw ({run.threw_name}): {short(run.threw, 200)!r}")
    msg = run.throw_text()
    prefix = exp.get("prefix", PREFIX)
    if not msg.startswith(prefix):
        q.append(f"the message does not start {prefix!r}: {short(msg, 200)!r}")
    lacks = [n for n in exp.get("names", []) if n not in msg]
    if lacks:
        q.append(f"the message lacks {lacks}: {short(msg, 200)!r}")
    others = [n for n in NEW_ARGS if n in msg and n not in exp.get("names", []) and n not in exp.get("also", [])]
    if others:  # T8: one message that lists every new arg would name each bad arg and point at none
        q.append(f"the message names other new args {others} (the bad arg's name alone, plus the row's `also`): "
                 f"{short(msg, 200)!r}")
    if gate:
        tail = exp.get("tail", TAIL)
        if not msg.endswith(tail):
            q.append(f"the message does not end {tail!r}: ...{short(msg[-160:], 160)!r}")
    elif TAIL_MARK in msg:
        q.append(f"a facts tail without gate_scripts_dir: ...{short(msg[-160:], 160)!r}")
    return q


def today_problems(run, base, exp):
    q = []
    if base.threw is None or base.calls:
        return [f"row check: TL0 does not throw before any agent here ({len(base.calls)} calls, "
                f"{short(base.threw, 120)!r}): not a today's-check row"]
    for s in exp.get("today_has", []):
        if s not in base.throw_text():
            q.append(f"row check: TL0's throw lacks {s!r}: {short(base.threw, 160)!r}")
    want = exp.get("today_message", base.threw)
    if run.threw != want or run.threw_name != base.threw_name:
        q.append(f"the throw is not TL0's for this row: {short(run.threw, 200)!r} ({run.threw_name}) vs "
                 f"{short(want, 200)!r} ({base.threw_name})")
    if run.calls:
        q.append(f"{len(run.calls)} agent calls (TL0 makes none for this row)")
    return q


def good_problems(run, base, exp):
    q = []
    if not base.calls:
        return [f"row check: TL0 makes no call here (a good row reaches its first agent call): {short(base.threw, 160)!r}"]
    if not run.calls:
        q.append(f"the run never reaches its first agent call: {short(run.threw, 200)!r} ({run.threw_name})")
    else:
        want = exp.get("first_label", base.calls[0]["label"])
        if run.calls[0]["label"] != want:
            q.append(f"the first agent call is {run.calls[0]['label']!r}, TL0's is {want!r}")
    if (run.threw, run.threw_name) != (base.threw, base.threw_name):
        q.append(f"a good value refused: the run throws {short(run.threw, 200)!r} ({run.threw_name}); "
                 f"TL0 {short(base.threw, 120)!r}")
    return q


def problems_05(name, text, tmp_path, oracle=None):
    rows = fixture(C05).get("rows", {})
    if name not in ROWS[C05]:
        return [f"{name}: a fixture row ROWS does not list (rows-listed guard)"]
    if name not in rows:
        return [f"{C05} row {name}: missing from fixtures/known-bad/{C05}.{LANE}.json (rows-listed guard)"]
    setup, exp = rows[name]["setup"], dict(rows[name].get("expect", {}))
    exp.update(oracle or {})
    kind = exp.get("kind")
    if kind not in ("bad", "good", "today"):
        return [f"{name}: expect.kind {kind!r} is none of bad, good, today"]
    if not any(k in setup.get("args", {}) for k in NEW_ARGS):
        return [f"{name}: the row sets none of {list(NEW_ARGS)}: it tests nothing"]
    pair = rows[name].get("pair")
    if kind != "bad" and (pair not in rows or rows[pair].get("expect", {}).get("kind") != "bad"):
        return [f"{name}: a row that holds today needs a bad pair row (claims 0.4); got {pair!r}"]
    p = rows_covered_problems(C05, name)
    for mode in setup.get("modes", ["plain", "gate"]):
        work, repo = fresh(tmp_path, f"{name}-{mode}")
        row = glue_row(C05, setup, mode, repo)
        run = Run(run_glue(os.path.join(work, "stub"), text, row), row, text)
        if kind == "bad":
            got = bad_problems(run, exp, is_gate(row))
        else:
            base = Run(run_glue(os.path.join(work, "tl0"), base_text(), row), row, base_text())
            got = today_problems(run, base, exp) if kind == "today" else good_problems(run, base, exp)
        p += [f"{name} [{mode}]: {x}" for x in got]
    return p


PROBLEMS = {C04: problems_04, C05: problems_05}


def row_problems(cid, name, text, tmp_path, oracle=None, with_pair=False):
    p = PROBLEMS[cid](name, text, tmp_path, oracle)
    if with_pair:
        p += pair_06a_problems(text, tmp_path, oracle)
    return p


def child_row_problems(cid, name, tmp_path):
    """Row `name` on the child, plus its pair: a row that holds today pairs with one that needs the build (0.4)."""
    text = child_text()
    if cid == C04:
        return row_problems(C04, name, text, tmp_path, with_pair=True)
    p = row_problems(C05, name, text, tmp_path)
    pair = fixture(C05).get("rows", {}).get(name, {}).get("pair")
    if pair:
        p += row_problems(C05, pair, text, tmp_path)
    return p


def assert_row(cid, name, tmp_path):
    problems = child_row_problems(cid, name, tmp_path)
    assert not problems, "\n".join(problems)


# ---- the sample of the four args (test-only; written from loop-glue claims 0.1 and 0.2 as patches over TL0) ---------
CHECKS_BEGIN = "// <loop-glue-checks>"
CHECKS_END = "// </loop-glue-checks>\n"
SAMPLE_CHECKS = r'''// <loop-glue-checks> sample of the loop glue (test-only, never shipped; loop-glue claims 0.2): the four new args
// are checked after today's three checks and before any agent call; every refusal goes through Fail (the facts tail)
const glueFail = (m) => Fail(`truth-telling-loop: ${m}`)
const glueHas = (k) => Object.prototype.hasOwnProperty.call(A, k) && A[k] !== undefined
const LANES = Array.isArray(A.test_units) && A.test_units.length > 0
const normpath = (p) => {
  const lead = p.startsWith('/') ? (p.startsWith('//') && !p.startsWith('///') ? 2 : 1) : 0
  const out = []
  for (const c of p.split('/')) {
    if (c === '' || c === '.') continue
    if (c !== '..' || (!lead && !out.length) || (out.length && out[out.length - 1] === '..')) out.push(c)
    else if (out.length) out.pop()
  }
  return '/'.repeat(lead) + out.join('/') || '.'
}
let REG = []
if (glueHas('units_regression_files')) {
  const v = A.units_regression_files
  if (!Array.isArray(v)) throw glueFail(`units_regression_files must be an array, got ${JSON.stringify(v)}`)
  for (const e of v) {
    const bad = (why) => glueFail(`units_regression_files entry ${JSON.stringify(e)} ${why}`)
    if (typeof e !== 'string' || !e) throw bad('is not a non-empty string')
    if (/[\s()]/.test(e)) throw bad('holds whitespace or a parenthesis')
    if (/^[\/~]/.test(e)) throw bad('is not repo-relative')
    if (e.split('/').includes('..')) throw bad('holds a .. part')
    if (normpath(e) !== e) throw bad('is not in normal form')
    if (!/(^|\/)test_[^/]*\.py$|\.(test|spec)\.(ts|js)$/.test(e)) throw bad('is not a test file')
    if (LANES && A.test_units.some((u) => u && u.new_test_file === e)) throw bad("is a lane's new_test_file")
    if (LANES && !(Array.isArray(A.units_test_files) && A.units_test_files.includes(e))) throw bad('is not in units_test_files')
  }
  REG = v
}
if (glueHas('review_resume')) {
  if (typeof A.review_resume !== 'boolean') throw glueFail(`review_resume must be true or false, got ${JSON.stringify(A.review_resume)}`)
  if (A.review_resume === true && !LANES) throw glueFail('review_resume true needs lane mode (test_units)')
  if (A.review_resume === true && glueHas('kill_sha')) throw glueFail('review_resume true never goes with kill_sha')
}
if (glueHas('kill_sha')) {
  if (typeof A.kill_sha !== 'string') throw glueFail(`kill_sha must be a string, got ${JSON.stringify(A.kill_sha)}`)
  if (!/^[0-9a-f]{7,40}$/.test(A.kill_sha)) throw glueFail(`kill_sha must be 7 to 40 lowercase hex, got ${JSON.stringify(A.kill_sha)}`)
}
if (glueHas('kill_note')) {
  if (!glueHas('kill_sha')) throw glueFail('kill_note needs kill_sha')
  if (typeof A.kill_note !== 'string' || !A.kill_note) throw glueFail(`kill_note must be a non-empty string, got ${JSON.stringify(A.kill_note)}`)
  if (/[\n\r]/.test(A.kill_note)) throw glueFail('kill_note must hold no line break')
}
const RESUME = A.review_resume === true
const KILL = glueHas('kill_sha') ? `\nKILL ${A.kill_sha}${glueHas('kill_note') ? ' ' + A.kill_note : ''}` : ''
// </loop-glue-checks>
'''
WTLINE_JS = "Worktree: git -C ${A.repo} worktree add -b ${BR('review-' + u.key)} ${WT('review-' + u.key)} ${tests.r.branch}"
RESUME_SWAP_JS = ("${RESUME ? `Worktree (resume): ${WT('review-' + u.key)} on branch ${BR('review-' + u.key)} already "
                  "exists from a review that stopped part way. Do not recreate or reset the worktree or the branch. "
                  "First read its commits since ${tests.r.branch} and its uncommitted diff. Keep the good commits; "
                  "finish and commit the good edits; restore the rest with \\`git checkout -- <file>\\` (never stash). "
                  "Then finish the whole review.` : `" + WTLINE_JS + "`}")
SAMPLE_PATCHES = [
    ("const CTX = (A.context_paths || [])", SAMPLE_CHECKS + "const CTX = (A.context_paths || [])"),
    ("const shq = (s) =>", "const REGSET = new Set(REG)\n"
     "const dropReg = (xs) => xs.filter((f) => !REGSET.has(rel(f)))\nconst shq = (s) =>"),
    ("const testFiles1 = (tests.r.test_files || []).map(rel).filter(isTestFile)",
     "const testFiles1 = dropReg((tests.r.test_files || []).map(rel).filter(isTestFile))"),
    ("const relTestFiles = ((review.final_test_files && review.final_test_files.length ? review.final_test_files : "
     "tests.r.test_files) || []).map(rel).filter(isTestFile)",
     "const relTestFiles = dropReg(((review.final_test_files && review.final_test_files.length ? "
     "review.final_test_files : tests.r.test_files) || []).map(rel).filter(isTestFile))"),
    ("const handoffTestFiles = A.test_command ? relTestFiles : (review.final_test_files && "
     "review.final_test_files.length ? review.final_test_files : relTestFiles).map(rel)",
     "const handoffTestFiles = A.test_command ? relTestFiles : dropReg((review.final_test_files && "
     "review.final_test_files.length ? review.final_test_files : relTestFiles).map(rel))"),
    (WTLINE_JS, RESUME_SWAP_JS),
    ("${SAFETY}`\nconst check2 = await agent(", "${SAFETY}${KILL}`\nconst check2 = await agent("),
    ("${SAFETY}`, { label: 'claims-check-spec'", "${SAFETY}${KILL}`, { label: 'claims-check-spec'"),
    ("${SAFETY}`\nlet recheck = await agent(", "${SAFETY}${KILL}`\nlet recheck = await agent("),
    ("${SAFETY}`\nlet equiv = await agent(", "${SAFETY}${KILL}`\nlet equiv = await agent("),
    ("phase('Handoff')\n", "if (glueHas('kill_sha')) review = Object.assign({}, review, { sha: A.kill_sha })\n"
     "phase('Handoff')\n"),
]


@functools.lru_cache(maxsize=None)
def sample_text():
    return apply_edits(base_text(), SAMPLE_PATCHES, "sample")


def write_sample(path):
    """Write the sample out, e.g. to run every test on it: TRUTH_CHILD_WORKFLOW=<path> (every row green)."""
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
    """The labels of RUNS_04 a C-GLUE-04 problem list names: `<row> (<label>): differs from TL0: ...`."""
    return {g.group(1) for x in probs for g in [re.match(r"^\S+ \(([^)]+)\): differs from TL0", x)] if g}


def check_mutant(cid, name, tmp_path):
    """A mutant entry: every named row holds on the sample, turns red on the planted fault (TL0 itself for
    `target: base`, or the perturbed oracle) for the named reason, and (red today by design) the first named row and
    its pair hold on the real child. A C-GLUE-04 entry that names `runs` turns each row red in exactly those runs
    (RUNS_04 labels): a run that stops saying NO shows."""
    assert name in MUTANTS[cid], f"{cid} mutant {name}: a fixture entry MUTANTS does not list (mutants-listed guard)"
    entries = [m for m in fixture(cid).get("mutants", []) if m["name"] == name]
    assert len(entries) == 1, f"{cid} mutant {name}: {len(entries)} entries in the fixture (mutants-listed guard)"
    m = entries[0]
    assert m.get("rows") and m.get("problem_contains"), f"{name}: no rows or no problem_contains (it proves nothing)"
    runs = m.get("runs")
    if runs is not None:
        labels = [label for label, _ in RUNS_04]
        assert cid == C04 and runs and set(runs) <= set(labels), f"{name}: runs {runs!r} must name some of {labels}"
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
        assert any(m["problem_contains"] in x for x in probs), f"{name} turns row {r} red for another reason: {probs}"
        if runs is not None:
            got = flagged_runs(probs)
            assert got == set(runs), f"{name} turns row {r} red in runs {sorted(got)}, the entry says {sorted(runs)}"
    today = child_row_problems(cid, m["rows"][0], tmp_path)
    assert not today, "red today by design (the child is not built): " + "\n".join(today)


# ---- tests ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", row_params(C04))
def test_C_GLUE_04_without_the_new_args_the_child_runs_exactly_as_today_in_every_mode(tmp_path, name):
    """@claim C-GLUE-04 · rows 04a-04k: the new args absent, the neutral values ([] and false), absent again, and the
    four keys present with the value undefined each give TL0's record for the row, whole (calls with label, model,
    effort, phase, prompt and the whole schema text; threw and threw_name; logs; returned); TL0 itself reads none of
    them.
    Paired with row 06a (red today: the three check prompts lose the listed file's pair)."""
    assert_row(C04, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C04))
def test_C_GLUE_04_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-GLUE-04 · can say NO: each planted fault (a deduping filter, a dedupe only while listed, a sorting
    filter, `KILL undefined` (in every prompt, in the gate-only facts-write prompt, on the fallback calls only), a bare
    newline, a claims commit from kill_sha alone, edited throw messages, false read as resume, a pasted default list,
    presence by key alone, a nested schema member dropped, the clock in a prompt), TL0 as the null-target and each
    perturbed expected value turns its rows red; a fault that names `runs` turns each row red in exactly those runs.
    Every row 04a-04k stands in some fault's rows."""
    check_mutant(C04, name, tmp_path)


@pytest.mark.parametrize("name", row_params(C05))
def test_C_GLUE_05_every_bad_value_throws_before_any_agent_and_names_the_arg(tmp_path, name):
    """@claim C-GLUE-05 · rows 05a-05au and extensions: a value outside claims 0.2 throws a deliberate Error with zero
    agent calls, the message starting `truth-telling-loop: `, holding the arg's name (both for a forbidden pair) and
    no other new arg's name, and the facts tail exactly under gate_scripts_dir; a row that also fails one of today's
    three checks throws TL0's message; a value 0.2 accepts reaches TL0's first agent call and is not refused (each
    paired with a bad row). Every row stands in some mutant's rows (rows-covered guard)."""
    assert_row(C05, name, tmp_path)


@pytest.mark.parametrize("name", mutant_params(C05))
def test_C_GLUE_05_mutants_of_the_sample_turn_their_rows_red(tmp_path, name):
    """@claim C-GLUE-05 · can say NO: each check removed (and each part of the normal-form, whitespace, parenthesis and
    test-file checks narrowed), the checks moved after the claims call (or the tests call, or before today's checks),
    the sha pattern unanchored, case-blind, {7,64}, {8,40} or {7,39}, the sha check skipped under test_command, a
    throw past Fail, one generic message for every bad value, each coercion and each refusal of a good value, TL0 as
    the null-target and each perturbed expected value turns its rows red."""
    check_mutant(C05, name, tmp_path)
