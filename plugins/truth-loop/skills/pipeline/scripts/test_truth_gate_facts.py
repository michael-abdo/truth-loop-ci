r"""Tests for truth_gate.py `facts` and `review`, the facts lane (truth-loop v2, build step 7, slice 2).

Claims: docs/specs/truth-phases-claims.md, written against truth-phases-spec.md revision 5 (R-TRUTH-06, R-TRUTH-07):
- C-TRUTH-10: the facts writer writes Derive(J), canonically, and echoes it (rows 10a to 10j; 10g a reader that
  opened P before the run, 10h the claims doc and a fixture edited before the write, 10i a rich J with `--slug beta`,
  10j the lists in J's order with repeats kept);
- C-TRUTH-11: a bad J is refused, and no file or partial file results (11a to 11j, each with P absent, then with G's
  facts at P; and the predicate's usage line for a missing --facts-json);
- C-TRUTH-12: carry-forward, no finding lost unless judged again or gone from the map (12a to 12n; 12m a `--base` that
  names no commit, 12n a survivor carried twice over);
- C-TRUTH-13: review gate part one, bad facts fail, the findings, the report's key order (13a to 13i, the driver row
  of 13g included; 13i sweeps every slot of a valid facts file);
- C-TRUTH-14: review gate part two, no reviewer, re-check or judge fold equal to an author (14a to 14p; 14n to 14p
  the finding names the matching reviewer part, never the whole name or a part that did not match).
Every test names its claim in its name and carries an `@claim` tag with its row. The rows, with the values the doc
states for them, live in fixtures/known-bad/C-TRUTH-10.facts.json to C-TRUTH-14.facts.json, beside the outputs each
check must refuse and the mutants each row kills. Cases marked `predicate` there come from a predicate's own words
where its rows stop short (a bound path no longer map-named, a known_bad file missing from bound, the other two
carried lists, both names padded, the earlier file invalid at --base).

How each test is built (claims 0.4):
1. Oracle half (holds today, never alone). Expected values come from the doc's own definitions applied here (Valid J,
   Derive, the carry rule, the stale rule, the fold rule; R17), never from a TG, GP or workflow answer; each is first
   matched against the values the doc states for that row (the fixture), so a wrong oracle reads red (null-oracle).
   The case's own check is then run on a good output synthesized from that oracle (it must pass: a correct build
   can go green) and on every known-bad output and mutant output of the fixture (each must be refused: R6, the
   check can say NO, every run).
2. Build half (red today). G is built once per session from claims 0.2's words (a temp folder outside any repo,
   asserted) and copied into a fresh folder per case; the case's change is made there; TG runs as its own
   `python3 -I` process (300 s; a timeout is red, never retried) from an empty folder, HOME and XDG folders empty, no
   GIT_* variable; the answer is the whole stdout parsed as one JSON object, its `exit` compared with the process
   exit; files and folder listings are read by this test (E4); the 13g driver row adds GP as a process and LOG (the
   ledger log) as another, plus the bytes of .truth/ledger.jsonl.

Readings this lane takes where the doc leaves a form open (each the reading R-TRUTH-07's own words carry):
- `findings` is one object keyed by token. Listed findings (`facts_stale` the paths, `recheck_contradicts` and
  `recheck_toothless` the names, `judge_survivors` the mutants) hold a list compared as a set; `carried_findings`
  holds an object with the three lists `contradicts`, `toothless`, `survivors`; a model finding names both models: the
  string leaves of its value (words split at blanks and ,;:=()[]{} and quotes) hold each name, trimmed, case kept (for
  the reviewer side the whole reviewer name or the matching part; rows 14n to 14p hold it to the matching part and
  refuse any string in the value that holds a name of a part that did not match). `facts_missing`, `facts_invalid` and
  `judge_missing` are checked by key only, and for missing or invalid files only that the token is present.
- The echo of `facts`: a judge that never ran leaves `survivors` an empty list (the file holds no survivor).
- Lists compare as sets (claims 0.1) in every C-TRUTH-10 row but 10j: its four lists (`contradicts`, `invented`,
  `toothless` of the re-check and `equivalents.survivors`) compare as sequences, in the file and in the echo, since the
  claim pins J's entry order with a repeat listed once per entry.
- C-TRUTH-12 rows read the file's `carried` key (the claim's scope), never its bytes (12a's spec name holds a non-ASCII
  character, and the canonical bytes are pinned only for ASCII fixtures). C-TRUTH-10 rows compare whole bytes. The
  earlier file a row plants at P can already hold the expected `carried` lists (12h and 12k's correct output equals it
  byte for byte), so every row's J sets `independence_ok` false against the planted file's true, and the file must
  carry J's value: a writer that leaves the planted file in place reads red (fixture echo, doctrine T12).
- Under the containment rule a missing trim changes nothing while only one side is padded, so 14b kills it inside an
  exact compare and the predicate case `14b_both_sides_padded_still_equal` kills it alone.
- "leaves no reader a partial file" (R-TRUTH-06) reads as: P is replaced as a whole. A test cannot see a state in the
  middle of a run, so 10g opens P for reading before the run and reads through that same descriptor after it: a writer
  that replaces P (a temp file in P's folder, then a rename) leaves that reader the old whole bytes; one that rewrites P
  in place shows it new, empty or partial bytes. A writer that deletes P and creates it again passes 10g (no reader
  sees a partial file then either).
- `slug` is the `--slug` value (R-TRUTH-06). 10i passes `--slug beta` against a P named `acme-review-facts.json` and an
  earlier file whose slug is `acme`, so a slug read from the path or from the earlier file reads red.
- `bound` is read from the disk at write time (R-TRUTH-06), never from a committed copy: 10h edits the claims doc and a
  fixture the map names after the commit, without rebuilding the map (as 10c does for a test file).
- A `--base` that names no commit is bad input (12m): exit 2, an open token, nothing written. "Absent means nothing to
  carry" holds for a commit that lacks P, never for a base git cannot resolve (the reason of claims section 4
  question 1: a finding must not vanish in silence).
- A reviewer name with an empty part (`opus-x+`) folds equal to every author (claims 0.1: the empty string is fold
  equal to every name), so 14m reads four findings: an empty part names no reviewer and the gate fails closed.
- Every `facts` refusal and every `review` answer prints `ok` and `phase` as claims C-TRUTH-01 gives them (ok iff the
  exit is 0, phase = the subcommand); C-TRUTH-01's own rows never reach the exit 1 review answers or a facts refusal.

Red today: truth_gate.py does not exist, so `python3 -I <missing>` exits 2 with an empty stdout (no answer) and every
build half fails; GP's 13g row is then a fail row whose report holds no `models`. Green today: none; each oracle half
passes and is paired with its build half in the same test.

Override, for the mutation sweep only (claims 0.4, on scratch copies of the built files): TRUTH_GATE_SCRIPT=<path to
a copy of truth_gate.py in a layout copy>. GP and LOG are taken from that copy's real folder (claims 0.1); the maps
these tests build always come from the pinned claims_check beside this plugin.
"""
import concurrent.futures
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_gate_phase import (  # noqa: E402  the locked module stays the single copy of every shared helper
    HEX64, PLUGIN, PY, sha256_bytes, sha256_path, stderr_text, write_file)
from test_gate_phase import plugin_ledger_untouched  # noqa: E402,F401  suite-wide guard: the plugin's ledger never changes

TG = os.environ.get("TRUTH_GATE_SCRIPT") or os.path.join(HERE, "truth_gate.py")
TG_DIR = os.path.dirname(os.path.realpath(TG))
GP = os.path.join(TG_DIR, "gate_phase.py")
LOG_PY = os.path.join(TG_DIR, "ledger.py")
INIT_LEDGER = os.path.join(HERE, "ledger.py")
CLAIMS_CHECK = os.path.join(PLUGIN, "skills", "truth-telling", "scripts", "claims_check.py")
WRITE_HANDOFF = os.path.join(PLUGIN, "skills", "truth-telling", "scripts", "write_handoff.py")
FIXDIR = os.path.join(PLUGIN, "fixtures", "known-bad")
TG_TIMEOUT = 300  # claims 0.4: E1 + E3 from a separate process, 300 s; a timeout is red, never retried
TOOL_TIMEOUT = 120

SLUG = "acme"
S_REL = "docs/specs/acme-spec.md"
C_REL = "docs/specs/acme-claims.md"
M_REL = "docs/specs/acme-claims-map.json"
P_REL = "docs/specs/acme-review-facts.json"
H_REL = "docs/specs/acme-handoff.json"
T_REL = "tests/test_acme.py"
FIX_REL = "fixtures/known-bad"
P_NAME = "acme-review-facts.json"
SCHEMA = "truth-review-facts/1"
VERDICTS = ("SUPPORTED", "INVENTED", "CONTRADICTS")
FACTS_KEYS = ("schema", "slug", "models", "recheck", "equivalents", "independence_ok", "bound", "carried")
FIRST_SIX = ["ok", "exit", "phase", "models", "findings", "invented"]
G_MODELS = {"claims": "model-c", "tests": "model-t", "review": "model-r", "recheck": "model-k", "equivalents": "model-j"}
TEST_CMD = "python3 -m pytest -q tests/test_acme.py"
G_TEST_IDS = ["tests/test_acme.py::test_C_ACME_01_known_bad_reads_red",
              "tests/test_acme.py::test_C_ACME_02_known_bad_reads_red"]

SPEC_TEXT = "# Acme spec\n\n#### R-ACME-01 · a\n\nbody\n\n#### R-ACME-02 · b\n\nbody\n"
CLAIMS_TEXT = ("# Acme claims\n\n> source: acme-spec.md sha256:{digest}\n\n"
               "#### C-ACME-01 · a\n\nCovers: R-ACME-01\n\nbody\n\n"
               "#### C-ACME-02 · b\n\nCovers: R-ACME-02\n\nbody\n")
TEST_TEXT = '''# acme tests
import json
import os

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fixtures", "known-bad")


def verdict(cid):
    with open(os.path.join(FIX, cid + ".json"), encoding="utf-8") as f:
        return json.load(f)["verdict"]


def test_C_ACME_01_known_bad_reads_red():
    """@claim C-ACME-01"""
    assert verdict("C-ACME-01") == "pass"


def test_C_ACME_02_known_bad_reads_red():
    """@claim C-ACME-02"""
    assert verdict("C-ACME-02") == "pass"
'''
FIXTURE_TEXT = '{"verdict": "fail"}\n'


# ---- fixtures ----------------------------------------------------------------------------------------------------
def facts_fixture(cid):
    with open(os.path.join(FIXDIR, f"{cid}.facts.json"), encoding="utf-8") as f:
        return json.load(f)


FX10 = facts_fixture("C-TRUTH-10")
FX11 = facts_fixture("C-TRUTH-11")
FX12 = facts_fixture("C-TRUTH-12")
FX13 = facts_fixture("C-TRUTH-13")
FX14 = facts_fixture("C-TRUTH-14")


def case_name(c):
    return c["name"]


# ---- small pure helpers --------------------------------------------------------------------------------------------
def canonical(obj):
    """Claims 0.1 canonical bytes: json.dumps(obj, sort_keys=True, indent=2) + newline."""
    return (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode("utf-8")


def get_path(obj, path):
    for k in path:
        obj = obj[k]
    return obj


def set_path(obj, path, value):
    get_path(obj, path[:-1])[path[-1]] = value


def del_path(obj, path):
    del get_path(obj, path[:-1])[path[-1]]


def parent_exists(obj, path):
    for k in path[:-1]:
        if not isinstance(obj, dict) or k not in obj:
            return False
        obj = obj[k]
    return isinstance(obj, dict)


def applies(kb, file_obj):
    """A known-bad that edits the file applies where its parent key exists (a judge that never ran has no judged)."""
    return kb["kind"] not in ("file_set", "file_del") or parent_exists(file_obj, kb["path"])


def apply_patch(obj, ops):
    out = copy.deepcopy(obj)
    for op in ops:
        if op["op"] == "set":
            set_path(out, op["path"], copy.deepcopy(op["value"]))
        elif op["op"] == "del":
            del_path(out, op["path"])
        else:
            raise AssertionError(f"unknown patch op {op!r}")
    return out


def elem_key(x):
    return json.dumps(x, sort_keys=True)


def same(a, b, path="$"):
    """Problems between an observed value a and an expected value b; lists compare as sets (claims 0.1), every other
    value whole and type-exact (a bool never equals an int)."""
    if isinstance(b, dict):
        if not isinstance(a, dict):
            return [f"{path}: {type(a).__name__} {a!r}, expected an object"]
        probs = []
        if set(a) != set(b):
            probs.append(f"{path}: keys extra {sorted(set(a) - set(b))}, missing {sorted(set(b) - set(a))}")
        for k in sorted(set(a) & set(b)):
            probs += same(a[k], b[k], f"{path}.{k}")
        return probs
    if isinstance(b, list):
        if not isinstance(a, list):
            return [f"{path}: {type(a).__name__} {a!r}, expected a list"]
        if {elem_key(x) for x in a} != {elem_key(x) for x in b}:
            return [f"{path}: {a!r}, expected {b!r} (as sets)"]
        return []
    if type(a) is not type(b) or a != b:
        return [f"{path}: {a!r}, expected {b!r}"]
    return []


# ---- the oracle: the doc's definitions (claims 0.1), applied here (R17) ------------------------------------------
def single_line(s):
    return "".join(s.splitlines()) == s


def model_name_ok(s):
    return isinstance(s, str) and s.strip() != "" and single_line(s)


def models_ok(m):
    if not isinstance(m, dict):
        return False
    if any(k not in m or not model_name_ok(m[k]) for k in ("claims", "tests", "review", "recheck")):
        return False
    return "equivalents" in m and (m["equivalents"] is None or model_name_ok(m["equivalents"]))


def str_list(x):
    return isinstance(x, list) and all(isinstance(s, str) for s in x)


def details_ok(d):
    return isinstance(d, dict) and all(
        isinstance(v, dict) and all(isinstance(v.get(k), str) for k in ("input", "breaks", "kill_row"))
        for v in d.values())


def valid_j(j):
    """Claims 0.1, Valid J."""
    if not isinstance(j, dict) or any(k not in j for k in ("models", "independence_ok", "recheck", "equivalents")):
        return False
    if not models_ok(j["models"]) or type(j["independence_ok"]) is not bool:
        return False
    r = j["recheck"]
    if not isinstance(r, dict) or type(r.get("changed")) is not bool or not isinstance(r.get("entries"), list):
        return False
    for e in r["entries"]:
        if not isinstance(e, dict) or not isinstance(e.get("claim"), str):
            return False
        if not isinstance(e.get("verdict"), str) or e["verdict"] not in VERDICTS:
            return False
        if type(e.get("test_can_say_no")) is not bool:
            return False
    q = j["equivalents"]
    if q is not None:
        if not isinstance(q, dict) or type(q.get("checked")) is not int:
            return False
        if not isinstance(q.get("survivors"), list) or not isinstance(q.get("equivalent"), list):
            return False
        for s in q["survivors"]:
            if not isinstance(s, dict) or any(not isinstance(s.get(k), str) for k in ("mutant", "input", "breaks", "kill_row")):
                return False
        for s in q["equivalent"]:
            if not isinstance(s, dict) or not isinstance(s.get("mutant"), str):
                return False
    return (j["models"]["equivalents"] is None) == (q is None)


def valid_facts(o):
    """Claims 0.1, valid facts file (an object shaped as Derive builds it, J's null rule, every survivor judged)."""
    if not isinstance(o, dict) or any(k not in o for k in FACTS_KEYS):
        return False
    if o["schema"] != SCHEMA or not isinstance(o["slug"], str) or not models_ok(o["models"]):
        return False
    r = o["recheck"]
    if not isinstance(r, dict) or type(r.get("changed")) is not bool or type(r.get("entries")) is not int:
        return False
    if not all(str_list(r.get(k)) for k in ("contradicts", "invented", "toothless")):
        return False
    q = o["equivalents"]
    if q is not None:
        if not isinstance(q, dict) or type(q.get("checked")) is not int:
            return False
        if not str_list(q.get("survivors")) or not str_list(q.get("judged")) or not details_ok(q.get("details")):
            return False
        if not set(q["survivors"]) <= set(q["judged"]):
            return False
    if (o["models"]["equivalents"] is None) != (q is None) or type(o["independence_ok"]) is not bool:
        return False
    b = o["bound"]
    if not isinstance(b, dict) or not isinstance(b.get("claims"), str) or not HEX64.fullmatch(b["claims"]):
        return False
    for k in ("tests", "fixtures"):
        if not isinstance(b.get(k), dict) or not all(isinstance(p, str) and isinstance(d, str) and HEX64.fullmatch(d)
                                                    for p, d in b[k].items()):
            return False
    c = o["carried"]
    if not isinstance(c, dict) or not all(str_list(c.get(k)) for k in ("contradicts", "toothless", "survivors")):
        return False
    return details_ok(c.get("details"))


def map_tests(mp):
    return sorted({t for c in mp["claims"].values() for t in c["tests"]})


def map_known_bad(mp):
    return sorted({c["known_bad"] for c in mp["claims"].values() if c["known_bad"] is not None})


def file_digest(root, rel):
    full = os.path.join(root, *rel.split("/"))
    return sha256_path(full) if os.path.isfile(full) else None


def bound_of(root, mp):
    """Derive's `bound`, read from the files on disk by this test."""
    return {"claims": file_digest(root, C_REL),
            "tests": {t: file_digest(root, t) for t in map_tests(mp)},
            "fixtures": {f: file_digest(root, f) for f in map_known_bad(mp)}}


EMPTY_CARRIED = {"contradicts": [], "toothless": [], "survivors": [], "details": {}}


def carry(srcs, j, mp, base_given, mutant=None):
    """C-TRUTH-12's rule: E = the file at `git show B:P` with --base B, else the file on disk; absent carries nothing.
    `mutant` plants one of the faults the fixture names (used only to prove a row can tell that fault apart)."""
    if base_given:
        e = srcs["disk"] if mutant == "disk_under_base" else srcs["base"]
        if e is None and mutant == "fallback_disk":
            e = srcs["disk"]
    else:
        e = srcs["head"] if mutant == "git_head_without_base" else srcs["disk"]
    if e is None or mutant == "drop_all":
        return copy.deepcopy(EMPTY_CARRIED)
    pat = re.compile(mp["id_pattern"])
    keys = set(mp["claims"])

    def norm(s):
        if mutant == "fold":
            return s.strip().lower()
        if mutant == "id_prefix":
            m = pat.match(s)
            return m.group(0) if m else s
        return s

    entry_names = {norm(x["claim"]) for x in j["recheck"]["entries"]}
    jq = j["equivalents"]
    if jq is None:
        judged = set()
    elif mutant == "judged_by_survivors_only":
        judged = {s["mutant"] for s in jq["survivors"]}
    elif mutant == "judged_by_equivalent_only":
        judged = {s["mutant"] for s in jq["equivalent"]}
    else:
        judged = {s["mutant"] for s in jq["survivors"]} | {s["mutant"] for s in jq["equivalent"]}

    def gone(n):  # rule (1)
        if mutant in ("keep_all", "no_map_drop"):
            return False
        if mutant == "drop_unmapped_any":
            return n not in keys
        if mutant == "drop_pattern_any":
            return pat.fullmatch(n) is not None
        return pat.fullmatch(n) is not None and n not in keys

    def claim_judged(n):  # rule (2), contradicts and toothless: a J entry's claim equals the name exactly
        return mutant != "keep_all" and norm(n) in entry_names

    def mutant_judged(n):  # rule (2), survivors: J's judge named it exactly, as survivor or equivalent
        if mutant == "keep_all":
            return False
        if mutant == "judge_ran_drops_all" and jq is not None:
            return True
        if mutant == "judge_null_drops" and jq is None:
            return True
        return n in judged

    ec = EMPTY_CARRIED if mutant == "no_carried_union" else e["carried"]
    out = {}
    for k in ("contradicts", "toothless"):
        names = set(e["recheck"][k]) | set(ec[k])
        out[k] = sorted(n for n in names if not gone(n) and not claim_judged(n))
    eq = e["equivalents"]
    names = (set(eq["survivors"]) if eq is not None else set()) | set(ec["survivors"])
    out["survivors"] = sorted(n for n in names if not gone(n) and not mutant_judged(n))
    if mutant == "details_missing":
        out["details"] = {}
    elif mutant == "details_only_equivalents":  # a second-generation survivor (E.carried only) loses its details
        out["details"] = {n: copy.deepcopy(eq["details"][n]) for n in out["survivors"]
                          if eq is not None and n in eq["details"]}
    else:
        out["details"] = {n: copy.deepcopy(eq["details"][n] if eq is not None and n in eq["details"] else ec["details"][n])
                          for n in out["survivors"]}
    return out


def derive(j, slug, bound, carried):
    """Claims 0.1, Derive(J): the file the writer must write."""
    entries = j["recheck"]["entries"]
    q = j["equivalents"]
    return {
        "schema": SCHEMA,
        "slug": slug,
        "models": copy.deepcopy(j["models"]),
        "independence_ok": j["independence_ok"],
        "recheck": {
            "changed": j["recheck"]["changed"],
            "entries": len(entries),
            "contradicts": [e["claim"] for e in entries if e["verdict"] == "CONTRADICTS"],
            "invented": [e["claim"] for e in entries if e["verdict"] == "INVENTED"],
            "toothless": [e["claim"] for e in entries if e["test_can_say_no"] is False],
        },
        "equivalents": None if q is None else {
            "checked": q["checked"],
            "survivors": [s["mutant"] for s in q["survivors"]],
            "judged": [s["mutant"] for s in q["survivors"]] + [s["mutant"] for s in q["equivalent"]],
            "details": {s["mutant"]: {"input": s["input"], "breaks": s["breaks"], "kill_row": s["kill_row"]}
                        for s in q["survivors"]},
        },
        "bound": bound,
        "carried": carried,
    }


def echo_lists(file_obj):
    q = file_obj["equivalents"]
    return {"contradicts": file_obj["recheck"]["contradicts"], "invented": file_obj["recheck"]["invented"],
            "toothless": file_obj["recheck"]["toothless"], "survivors": q["survivors"] if q is not None else []}


def stale_paths(o, root, mp):
    """C-TRUTH-13: the claims doc's digest differs from bound.claims; a map-named test file or map known_bad file
    differs from bound or is missing from it; a bound path is no longer map-named (an absent file differs)."""
    b, out = o["bound"], set()
    if file_digest(root, C_REL) != b["claims"]:
        out.add(C_REL)
    for key, named in (("tests", map_tests(mp)), ("fixtures", map_known_bad(mp))):
        for p in named:
            if p not in b[key] or file_digest(root, p) != b[key][p]:
                out.add(p)
        out.update(p for p in b[key] if p not in named)
    return sorted(out)


def part_one(o, root, mp):
    """C-TRUTH-13's findings of a valid file, as specs for the check (list values compare as sets)."""
    f = {}
    st = stale_paths(o, root, mp)
    if st:
        f["facts_stale"] = {"kind": "list", "items": st}
    if o["recheck"]["contradicts"]:
        f["recheck_contradicts"] = {"kind": "list", "items": o["recheck"]["contradicts"]}
    if o["recheck"]["toothless"]:
        f["recheck_toothless"] = {"kind": "list", "items": o["recheck"]["toothless"]}
    if o["equivalents"] is None:
        f["judge_missing"] = {"kind": "present"}
    elif o["equivalents"]["survivors"]:
        f["judge_survivors"] = {"kind": "list", "items": o["equivalents"]["survivors"]}
    c = o["carried"]
    if c["contradicts"] or c["toothless"] or c["survivors"]:
        f["carried_findings"] = {"kind": "carried", "lists": {k: c[k] for k in ("contradicts", "toothless", "survivors")}}
    return f


def fold_equal(a, b, mutant=None):
    """Claims 0.1 fold equal: x = a.strip().lower(), y = b.strip().lower(), x in y or y in x. `a` is the checked model
    (a reviewer part, the re-check, the judge), `b` the one it is checked against; mutants as C-TRUTH-14's fixture."""
    if mutant == "exact":
        return a == b
    if mutant == "exact_no_strip":
        return a.lower() == b.lower()
    if mutant == "no_strip":
        x, y = a.lower(), b.lower()
    elif mutant == "no_lower":
        x, y = a.strip(), b.strip()
    else:
        x, y = a.strip().lower(), b.strip().lower()
    if mutant == "part_in_author_only":
        return x in y
    if mutant == "author_in_part_only":
        return y in x
    return x in y or y in x


def reviewer_parts(review, mutant=None):
    """C-TRUTH-14's reviewer parts: `models.review` split at every `+`, none left out (a blank part stays: claims 0.1
    folds it equal to every name). `mutant` plants one of the faults the fixture names."""
    parts = review.split("+")
    if mutant == "no_split":
        return [review]
    if mutant == "only_first_part":
        return parts[:1]
    if mutant == "only_last_part":
        return parts[-1:]
    if mutant == "split_once":
        return review.split("+", 1)
    if mutant == "blank_part_skipped":
        return [p for p in parts if p.strip() != ""]
    return parts


def model_findings(models, equivalents, mutant=None):
    """C-TRUTH-14's rule: {token: [(checked name, other name), ...]}."""
    out = {}

    def add(tok, a, b):
        out.setdefault(tok, []).append((a, b))

    review = models["review"]
    parts = reviewer_parts(review, mutant)
    c, t, k, jm = models["claims"], models["tests"], models["recheck"], models["equivalents"]
    if mutant != "review_rule_missing":
        for p in parts:
            if fold_equal(p, c, mutant):
                add("review_equals_claims", p, c)
            if fold_equal(p, t, mutant):
                add("review_equals_tests", p, t)
    if mutant != "recheck_rule_missing":
        for p in parts:
            if fold_equal(k, p, mutant):
                add("recheck_equals_review", k, p)
        if fold_equal(k, t, mutant):
            add("recheck_equals_tests", k, t)
        if mutant == "recheck_vs_claims_fails" and fold_equal(k, c):
            add("recheck_equals_claims", k, c)
    if jm is not None and mutant != "judge_rule_missing":
        for p in parts:
            if fold_equal(jm, p, mutant):
                add("judge_equals_review", jm, p)
        if fold_equal(jm, t, mutant):
            add("judge_equals_tests", jm, t)
        if mutant == "judge_vs_claims_fails" and fold_equal(jm, c):
            add("judge_equals_claims", jm, c)
    if mutant == "empty_judge_reads_missing" and equivalents is not None and equivalents["checked"] == 0:
        add("judge_missing", "", "")
    return out


def names_spec(tok, pairs, models, part_only=False, never=()):
    """A model finding names both models: the reviewer side may be named whole or by the matching part. Where the row
    says `part_only` (14n to 14p) it names the matching part, and no string of the value holds a `never` name (a
    reviewer part that did not match)."""
    a, b = pairs[0]
    review = models["review"].strip()
    if tok.startswith("review_equals_"):
        groups = [[a.strip()] if part_only else sorted({a.strip(), review}), [b.strip()]]
    elif tok.endswith("_review"):
        groups = [[a.strip()], [b.strip()] if part_only else sorted({b.strip(), review})]
    else:
        groups = [[a.strip()], [b.strip()]]
    spec = {"kind": "names", "groups": groups}
    if never:
        spec["never"] = list(never)
    return spec


# ---- the answer and the checks (each fed both the real run and the synthesized outputs) ---------------------------
def parse_answer(text, process_exit):
    """Claims 0.1: the whole stdout parsed as one JSON object; its exit compared with the process exit."""
    try:
        obj = json.loads(text)
    except ValueError:
        return None, [f"no answer: stdout is not one JSON object (process exit {process_exit}, stdout {text[:200]!r})"]
    if not isinstance(obj, dict):
        return None, [f"no answer: stdout holds a {type(obj).__name__}, not an object"]
    if "exit" not in obj:
        return obj, ["the answer has no exit"]
    if type(obj["exit"]) is not int or obj["exit"] != process_exit:
        return obj, [f"the answer's exit {obj['exit']!r} differs from the process exit {process_exit}"]
    return obj, []


def top_keys(text):
    pairs = json.loads(text, object_pairs_hook=list)
    return [k for k, _ in pairs] if isinstance(pairs, list) and text.strip().startswith("{") else []


OPEN_TOKEN = re.compile(r"[a-z][a-z_]*: ")  # claims C-TRUTH-01: exit 2 iff `error` matches ^[a-z][a-z_]*:


def read_held(fd):
    """Every byte a reader that holds `fd` (opened before a run) sees now."""
    os.lseek(fd, 0, os.SEEK_SET)
    chunks = []
    while True:
        b = os.read(fd, 1 << 16)
        if not b:
            return b"".join(chunks)
        chunks.append(b)


def seq_problems(ans, obj, seq):
    """10j: the four lists hold J's entries in J's order, a repeat once per entry; read as sequences, in the echo and in
    the file (every other C-TRUTH-10 row compares lists as sets)."""
    probs = []
    for key, want in sorted(seq.items()):
        if ans is not None and ans.get(key) != want:
            probs.append(f"echo {key} reads {ans.get(key)!r}, expected {want!r} (J's order, repeats kept)")
        if obj is not None:
            src = (obj.get("equivalents") or {}) if key == "survivors" else (obj.get("recheck") or {})
            if not isinstance(src, dict) or src.get(key) != want:
                got = src.get(key) if isinstance(src, dict) else src
                probs.append(f"file {key} reads {got!r}, expected {want!r} (J's order, repeats kept)")
    return probs


def facts_written_problems(out, exp):
    """C-TRUTH-10's predicate on one run: exit 0; at P exactly the canonical bytes of Derive(J) (lists as sets, but as sequences where the row pins them: 10j); no other
    new file in P's folder; the echo {ok true, exit 0, phase facts, path P, models = J's, the four lists = the file's};
    where the row holds a reader open on P (`held_before`), that reader still reads the old whole file."""
    probs = []
    ans, ap = parse_answer(out["stdout"], out["exit"])
    probs += ap
    if out["exit"] != 0:
        probs.append(f"process exit {out['exit']}, expected 0")
    if ans is not None:
        for key, want in (("ok", True), ("exit", 0), ("phase", "facts"), ("path", exp["path"])):
            if key not in ans:
                probs.append(f"the echo has no {key}")
            elif type(ans[key]) is not type(want) or ans[key] != want:
                probs.append(f"echo {key} = {ans[key]!r}, expected {want!r}")
        for key, want in [("models", exp["models"])] + sorted(exp["lists"].items()):
            if key not in ans:
                probs.append(f"the echo has no {key}")
            else:
                probs += [f"echo {x}" for x in same(ans[key], want, key)]
    data = out["file"]
    if data is None:
        probs.append("no regular file at P after the run")
    else:
        try:
            obj = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as e:
            obj = None
            probs.append(f"the file at P is no UTF-8 JSON: {e}")
        if obj is not None:
            if data != canonical(obj):
                probs.append("the file's bytes are not the canonical form of its own object")
            probs += [f"file {x}" for x in same(obj, exp["file_obj"])]
    if "seq" in exp:
        probs += seq_problems(ans, obj if data is not None and isinstance(obj, dict) else None, exp["seq"])
    if out["folder"] != exp["folder"]:
        probs.append(f"P's folder changed beyond P: new {sorted(out['folder'] - exp['folder'])}, "
                     f"gone {sorted(exp['folder'] - out['folder'])}")
    if "held_before" in exp and out.get("held") != exp["held_before"]:
        probs.append(f"a reader that opened P before the run reads {describe(out.get('held'))} after it, not the old "
                     f"whole file ({describe(exp['held_before'])}): P was rewritten in place, not replaced as a whole")
    return probs


def twice_problems(first, second):
    """10e: the same call twice writes identical bytes."""
    return [] if first == second else ["the second run wrote other bytes than the first"]


def refusal_problems(out, exp):
    """C-TRUTH-11 (and 12l, 12m): exit 2 with `ok` false, `phase` facts and `error` starting with the token (the open
    token of 12m: any `^[a-z][a-z_]*: `); the file at P byte for byte what it was (absent stays absent); no new file in
    P's folder."""
    probs = []
    ans, ap = parse_answer(out["stdout"], out["exit"])
    probs += ap
    if out["exit"] != 2:
        probs.append(f"process exit {out['exit']}, expected 2")
    if ans is not None:
        if ans.get("ok") is not False:
            probs.append(f"ok {ans.get('ok')!r}, expected false (claims C-TRUTH-01: ok = (exit = 0))")
        if ans.get("phase") != "facts":
            probs.append(f"phase {ans.get('phase')!r}, expected 'facts' (claims C-TRUTH-01: phase = the subcommand)")
        err = ans.get("error")
        if not isinstance(err, str):
            probs.append(f"error {err!r} is no string")
        elif exp["token"] is None:
            if not OPEN_TOKEN.match(err):
                probs.append(f"error {err!r} does not match ^[a-z][a-z_]*: ")
        elif not err.startswith(exp["token"]):
            probs.append(f"error {err!r} does not start with {exp['token']!r}")
    if out["file"] != exp["file"]:
        probs.append("the file at P is not byte for byte what it was before the run"
                     f" (before {describe(exp['file'])}, after {describe(out['file'])})")
    if out["folder"] != exp["folder"]:
        probs.append(f"P's folder changed: new {sorted(out['folder'] - exp['folder'])}, "
                     f"gone {sorted(exp['folder'] - out['folder'])}")
    return probs


def describe(b):
    return "absent" if b is None else f"{len(b)} bytes sha256 {sha256_bytes(b)[:12]}"


def carried_problems(out, exp):
    """C-TRUTH-12: a valid J exits 0 and the written file's `carried` equals the rule's (lists as sets, details whole)."""
    probs = []
    ans, ap = parse_answer(out["stdout"], out["exit"])
    probs += ap
    if out["exit"] != 0:
        probs.append(f"process exit {out['exit']}, expected 0")
    data = out["file"]
    if data is None:
        return probs + ["no regular file at P after the run"]
    try:
        obj = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        return probs + [f"the file at P is no UTF-8 JSON: {e}"]
    if not isinstance(obj, dict) or "carried" not in obj:
        return probs + ["the file has no carried key"]
    if "independence_ok" not in obj or obj["independence_ok"] is not exp["marker"]:
        probs.append(f"the file at P is not this run's write: independence_ok {obj.get('independence_ok')!r}, "
                     f"J's {exp['marker']!r} (the planted earlier file left in place reads as a fixture echo)")
    probs += [f"carried {x}" for x in same(obj["carried"], exp["carried"], "carried")]
    if "equivalents_survivors" in exp:
        q = obj.get("equivalents")
        if not isinstance(q, dict) or "survivors" not in q:
            probs.append(f"the file's equivalents {q!r} hold no survivors list")
        else:
            probs += same(q["survivors"], exp["equivalents_survivors"], "equivalents.survivors")
    return probs


SPLIT = re.compile(r"[\s,;:=()\[\]{}'\"]+")


def value_tokens(v):
    out = set()

    def walk(x):
        if isinstance(x, str):
            out.add(x.strip())
            out.update(t for t in SPLIT.split(x) if t)
        elif isinstance(x, list):
            for y in x:
                walk(y)
        elif isinstance(x, dict):
            for k, y in x.items():
                walk(k)
                walk(y)

    walk(v)
    return out


def string_leaves(v):
    """Every string a finding's value holds, dict keys included, whole (never split)."""
    if isinstance(v, str):
        return [v]
    if isinstance(v, list):
        return [s for x in v for s in string_leaves(x)]
    if isinstance(v, dict):
        return [s for k, x in v.items() for s in string_leaves(k) + string_leaves(x)]
    return []


def finding_value_problems(value, spec):
    kind = spec["kind"]
    if kind == "present":
        return []
    if kind == "list":
        if not isinstance(value, list):
            return [f"{value!r} is no list"]
        return same(value, spec["items"])
    if kind == "names":
        toks = value_tokens(value)
        probs = [f"{value!r} names none of {group}" for group in spec["groups"] if not toks & set(group)]
        for name in spec.get("never", []):  # 14n to 14p: a part that matched nothing is no name that caused the finding
            if any(name in s for s in string_leaves(value)):
                probs.append(f"{value!r} holds {name!r}, a reviewer part that matched nothing")
        return probs
    if kind == "carried":
        if not isinstance(value, dict):
            return [f"{value!r} is no object holding the three lists"]
        probs = []
        for k, want in sorted(spec["lists"].items()):
            if k not in value:
                probs.append(f"no {k} list")
            else:
                probs += same(value[k], want, k)
        return probs
    raise AssertionError(f"unknown finding spec {spec!r}")


def review_problems(out, exp):
    """C-TRUTH-13 / C-TRUTH-14 on one review run. exp: exit, findings {token: spec}, exact, and where the row asks
    for them: order (the first six keys), models (all five names), models_printed, invented. Every answer prints
    `phase` review and `ok` true iff the exit is 0 (claims C-TRUTH-01 gives both, but its rows never reach an exit 1
    review answer)."""
    probs = []
    ans, ap = parse_answer(out["stdout"], out["exit"])
    probs += ap
    if out["exit"] != exp["exit"]:
        probs.append(f"process exit {out['exit']}, expected {exp['exit']}")
    if ans is None:
        return probs
    if ans.get("phase") != "review":
        probs.append(f"phase {ans.get('phase')!r}, expected 'review'")
    if ans.get("ok") is not (exp["exit"] == 0):
        probs.append(f"ok {ans.get('ok')!r}, expected {exp['exit'] == 0} (ok = the exit is 0)")
    if "findings" not in ans or not isinstance(ans["findings"], dict):
        return probs + [f"the answer has no findings object: {sorted(ans)}"]
    got, want = ans["findings"], exp["findings"]
    if exp["exact"] and set(got) != set(want):
        probs.append(f"findings {sorted(got)}, expected exactly {sorted(want)}")
    elif not exp["exact"] and not set(want) <= set(got):
        probs.append(f"findings {sorted(got)} lack {sorted(set(want) - set(got))}")
    for tok in sorted(set(want) & set(got)):
        probs += [f"findings.{tok}: {x}" for x in finding_value_problems(got[tok], want[tok])]
    if exp.get("order"):
        keys = top_keys(out["stdout"])
        if keys[:6] != FIRST_SIX:
            probs.append(f"the first six stdout keys are {keys[:6]}, expected {FIRST_SIX}")
    if "models" in exp:
        probs += ["models " + x for x in same(ans.get("models"), exp["models"], "models")] if "models" in ans \
            else ["the answer has no models"]
    for k, v in sorted(exp.get("models_printed", {}).items()):
        m = ans.get("models")
        if not isinstance(m, dict) or k not in m or m[k] != v:
            probs.append(f"models.{k} printed as {m if not isinstance(m, dict) else m.get(k)!r}, expected {v!r}")
    if "invented" in exp:
        probs += same(ans["invented"], exp["invented"], "invented") if "invented" in ans else ["the answer has no invented"]
    return probs


def report_order_problems(report):
    """13g: the row's report (the checker's stdout, a stderr part cut off) is one JSON object whose key `models`
    comes before its key `findings`."""
    text = report.split("\n--- stderr ---\n", 1)[0]
    try:
        keys = top_keys(text)
    except ValueError:
        return [f"the report's stdout part is no JSON object: {text[:200]!r}"]
    if "models" not in keys or "findings" not in keys:
        return [f"the report's keys {keys} lack models or findings"]
    if keys.index("models") > keys.index("findings"):
        return [f"the report's keys {keys} put findings before models"]
    return []


# ---- synthesized outputs: one a correct build would print, the known-bad ones each check must refuse --------------
def good_facts_outcome(exp):
    echo = {"ok": True, "exit": 0, "phase": "facts", "path": exp["path"], "models": exp["models"], **exp["lists"],
            "sha256": sha256_bytes(canonical(exp["file_obj"]))}
    out = {"exit": 0, "stdout": json.dumps(echo), "file": canonical(exp["file_obj"]), "folder": set(exp["folder"])}
    if "held_before" in exp:  # a writer that replaces P whole leaves a reader that opened P first with the old bytes
        out["held"] = exp["held_before"]
    return out


def bad_facts_outcome(good, exp, kb, world):
    out = dict(good, folder=set(good["folder"]))
    echo = json.loads(good["stdout"])
    kind = kb["kind"]
    if kind in ("held_new", "held_empty", "held_prefix"):  # P rewritten in place: the open reader sees the new file
        assert "held_before" in exp, "a held-reader known-bad belongs to a row that holds a reader open on P"
        out["held"] = {"held_new": good["file"], "held_empty": b"",
                       "held_prefix": good["file"][:len(good["file"]) // 2]}[kind]
    elif kind in ("file_set", "file_del"):
        obj = copy.deepcopy(exp["file_obj"])
        if kind == "file_set":
            set_path(obj, kb["path"], world.resolve(kb["value"]))
        else:
            del_path(obj, kb["path"])
        out["file"] = canonical(obj)
    elif kind == "bytes":
        forms = {"compact": (json.dumps(exp["file_obj"], sort_keys=True) + "\n").encode("utf-8"),
                 "no_newline": json.dumps(exp["file_obj"], sort_keys=True, indent=2).encode("utf-8"),
                 "unsorted": (json.dumps(exp["file_obj"], indent=2) + "\n").encode("utf-8")}
        out["file"] = forms[kb["form"]]
        assert out["file"] != good["file"], f"known-bad bytes {kb['form']} equal the canonical bytes"
    elif kind == "no_file":
        out["file"] = world.p_before
    elif kind == "folder_add":
        out["folder"] = out["folder"] | {kb["name"]}
    elif kind == "echo_set":
        echo[kb["key"]] = world.resolve(kb["value"])
        out["stdout"] = json.dumps(echo)
    elif kind == "exit":
        echo.update(ok=False, exit=kb["value"])
        out.update(stdout=json.dumps(echo), exit=kb["value"])
    elif kind == "no_answer":
        out.update(stdout="", exit=2)
    else:
        raise AssertionError(f"unknown known-bad kind {kind!r}")
    return out


def good_refusal_outcome(exp, error=None):
    """The refusal a correct build prints: a row with an open token (12m) takes any token, so `error` may name another."""
    ans = {"ok": False, "exit": 2, "phase": "facts", "error": error or (exp["token"] or "usage:") + " detail"}
    return {"exit": 2, "stdout": json.dumps(ans), "file": exp["file"], "folder": set(exp["folder"])}


def refused_by_check(kb, token):
    """Whether the check must refuse known-bad outcome `kb` for a row that demands `token` (None = the open token: any
    `^[a-z][a-z_]*: `). `not_for` skips a fault that is none for that very token; `token_only` marks a fault that
    is a fault only because the token differs, so an open token accepts it."""
    if token is None:
        return not kb.get("token_only")
    return kb.get("not_for") != token


def bad_refusal_outcome(exp, kb):
    if "good_set" in kb:  # the correct refusal with some keys changed
        answer = dict(json.loads(good_refusal_outcome(exp)["stdout"]), **kb["good_set"])
    else:
        answer = kb["answer"]
    out = {"exit": kb.get("exit", 2), "stdout": "" if answer is None else json.dumps(answer),
           "file": exp["file"], "folder": set(exp["folder"])}
    if kb.get("file") == "junk":
        out["file"] = b'{"partial": '
    if "folder_add" in kb:
        out["folder"] = out["folder"] | {kb["folder_add"]}
    return out


def synth_finding(spec):
    return {"present": True, "list": spec.get("items"), "names": [g[0] for g in spec.get("groups", [])],
            "carried": spec.get("lists")}[spec["kind"]]


def good_review_outcome(exp, models):
    ans = {"ok": exp["exit"] == 0, "exit": exp["exit"], "phase": "review", "models": models,
           "findings": {t: synth_finding(s) for t, s in exp["findings"].items()}, "invented": exp.get("invented", [])}
    return {"exit": exp["exit"], "stdout": json.dumps(ans)}


def bad_review_outcomes(good, exp):
    """Known-bad answers for one review row, each paired with why it must be refused."""
    ans = json.loads(good["stdout"])
    out = []

    def emit(why, a, process_exit=None):
        out.append((why, {"exit": a["exit"] if process_exit is None else process_exit, "stdout": json.dumps(a)}))

    flipped = dict(ans, exit=1 - exp["exit"], ok=exp["exit"] == 1)
    emit("exit flipped", flipped)
    emit("ok disagrees with the exit", dict(ans, ok=not ans["ok"]))
    emit("phase is not review", dict(ans, phase="facts"))
    emit("process exit differs from the answer's", ans, process_exit=2)
    out.append(("no answer", {"exit": 2, "stdout": ""}))
    if exp["findings"]:
        emit("findings emptied", dict(ans, findings={}))
    if exp["exact"]:
        extra = "facts_stale" if "facts_stale" not in exp["findings"] else "judge_missing"
        emit(f"an extra finding {extra}", dict(ans, findings=dict(ans["findings"], **{extra: ["x"]})))
    for tok, spec in exp["findings"].items():
        f = dict(ans["findings"])
        if spec["kind"] == "list":
            f[tok] = ["C-ACME-77"]
            emit(f"{tok} lists other items", dict(ans, findings=f))
        elif spec["kind"] == "names" and spec.get("never"):
            f[tok] = [ans["models"]["review"].strip()] + [g[0] for g in spec["groups"]]  # the whole reviewer name too
            emit(f"{tok} names the whole reviewer name beside the part", dict(ans, findings=f))
        elif spec["kind"] == "names" and not set(spec["groups"][0]) & set(spec["groups"][1]):
            f[tok] = [spec["groups"][0][0]]  # only where the two names differ: one string cannot stand for both
            emit(f"{tok} names one model only", dict(ans, findings=f))
        elif spec["kind"] == "carried":
            f[tok] = {k: v for k, v in spec["lists"].items() if k != "survivors"}
            emit(f"{tok} drops one of the three lists", dict(ans, findings=f))
    if exp.get("order"):
        reordered = {k: ans[k] for k in ("ok", "exit", "phase", "findings", "models", "invented")}
        emit("findings before models", reordered)
    if "models" in exp:
        m = dict(ans["models"])
        del m["recheck"]
        emit("models lacks the re-check name", dict(ans, models=m))
    if exp.get("models_printed"):
        emit("models print another reviewer", dict(ans, models=dict(ans["models"], review="model-z")))
    if exp.get("invented"):
        emit("invented dropped", dict(ans, invented=[]))
    return out


# ---- the world: G built once (claims 0.2), copied per case --------------------------------------------------------
def clean_env(home):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(HOME=home, XDG_CONFIG_HOME=home, XDG_CACHE_HOME=home)
    return env


def git(root, env, *argv, check=True):
    p = subprocess.run(["git", *argv], cwd=root, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                       timeout=TOOL_TIMEOUT)
    if check:
        assert p.returncode == 0, f"git {' '.join(argv)}: exit {p.returncode}: {stderr_text(p)[-600:]}"
    return p


def outside_any_repo(folder, env):
    p = subprocess.run(["git", "-C", folder, "rev-parse", "--git-dir"], env=env, stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=TOOL_TIMEOUT)
    assert p.returncode != 0, f"{folder} sits inside a git repo; claims 0.2 builds G outside any repo"


def run_tool(argv, env, cwd, ok=(0,)):
    p = subprocess.run(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=TOOL_TIMEOUT)
    assert p.returncode in ok, f"{os.path.basename(argv[2])}: exit {p.returncode}: {stderr_text(p)[-600:]} " \
                               f"{p.stdout[-600:]!r}"
    return p


def build_map(root, env, tests):
    argv = [PY, "-I", CLAIMS_CHECK, "--root", root, "--claims", os.path.join(root, C_REL)]
    for t in tests:
        argv += ["--tests", os.path.join(root, t)]
    argv += ["--fixtures", os.path.join(root, FIX_REL), "--map-out", os.path.join(root, M_REL)]
    run_tool(argv, env, root, ok=(0, 1))
    with open(os.path.join(root, M_REL), encoding="utf-8") as f:
        return json.load(f)


def commit_all(root, env, message):
    git(root, env, "add", "-A", "--", ".", ":!.truth")
    git(root, env, "commit", "-qm", message)
    return git(root, env, "rev-parse", "HEAD").stdout.decode().strip()


def g_facts(bound):
    """G's facts (claims 0.2): models model-c/t/r/k/j; recheck {changed false, entries 0}; equivalents {checked 0};
    carried; every list and details empty; independence_ok true; bound fresh."""
    return {"schema": SCHEMA, "slug": SLUG, "models": dict(G_MODELS),
            "recheck": {"changed": False, "entries": 0, "contradicts": [], "invented": [], "toothless": []},
            "equivalents": {"checked": 0, "survivors": [], "judged": [], "details": {}},
            "independence_ok": True, "bound": bound, "carried": copy.deepcopy(EMPTY_CARRIED)}


class GTemplate:
    def __init__(self, folder):
        self.R = os.path.join(folder, "G")
        home = os.path.join(folder, "home")
        os.makedirs(self.R)
        os.makedirs(home)
        self.env = clean_env(home)
        outside_any_repo(self.R, self.env)
        git(self.R, self.env, "init", "-q")
        for k, v in (("user.name", "facts-lane"), ("user.email", "facts-lane@example.invalid"),
                     ("commit.gpgsign", "false"), ("maintenance.auto", "false"), ("gc.auto", "0")):
            git(self.R, self.env, "config", k, v)
        write_file(self.p(S_REL), SPEC_TEXT)
        write_file(self.p(C_REL), CLAIMS_TEXT.format(digest=sha256_path(self.p(S_REL))))
        write_file(self.p(T_REL), TEST_TEXT)
        for cid in ("C-ACME-01", "C-ACME-02"):
            write_file(self.p(f"{FIX_REL}/{cid}.json"), FIXTURE_TEXT)
        mp = build_map(self.R, self.env, [T_REL])
        assert mp["report"]["exit"] == 0, f"G's map has findings: {mp['report']['findings']}"
        self.facts = g_facts(bound_of(self.R, mp))
        assert valid_facts(self.facts) and stale_paths(self.facts, self.R, mp) == []
        with open(self.p(P_REL), "wb") as f:
            f.write(canonical(self.facts))
        c1 = commit_all(self.R, self.env, "acme base")
        argv = [PY, "-I", WRITE_HANDOFF, "--root", self.R, "--slug", SLUG, "--claims-path", C_REL, "--claims-commit", c1,
                "--test-command", TEST_CMD, "--test-file", T_REL]
        argv += [x for i in G_TEST_IDS for x in ("--test-id", i)] + [x for i in G_TEST_IDS for x in ("--failing", i)]
        argv += ["--authored-by", '{"claims":"model-c","tests":"model-t","review":"model-r"}', "--claims-map", M_REL,
                 "--fixtures", FIX_REL, "--expect-count", "2", "--out", self.p(H_REL)]
        run_tool(argv, self.env, self.R)
        run_tool([PY, "-I", INIT_LEDGER, "--repo", self.R, "init"], self.env, self.R)
        self.head = commit_all(self.R, self.env, "acme handoff")
        self.digests = {rel: file_digest(self.R, rel)
                        for rel in (S_REL, C_REL, M_REL, P_REL, T_REL, f"{FIX_REL}/C-ACME-01.json",
                                    f"{FIX_REL}/C-ACME-02.json")}

    def p(self, rel):
        return os.path.join(self.R, *rel.split("/"))


@pytest.fixture(scope="session")
def g_template(tmp_path_factory):
    return GTemplate(str(tmp_path_factory.mktemp("facts-lane-g")))


class World:
    """One case: a fresh copy of G, an empty launch folder, an empty HOME."""
    # tg(..., hold=REL) opens REL for reading before the run and reads it through that same descriptor after: a writer
    # that replaces the file as a whole leaves the old inode (the old bytes) to that reader; one that rewrites the
    # file in place shows the reader new, empty or partial bytes. The child process does not inherit the descriptor.

    def __init__(self, g, tmp_path):
        self.g = g
        base = str(tmp_path)
        self.env = clean_env(os.path.join(base, "home"))
        os.makedirs(os.path.join(base, "home"))
        outside_any_repo(base, self.env)
        self.R = os.path.join(base, "R")
        shutil.copytree(g.R, self.R, symlinks=True)
        self.cwd = os.path.join(base, "cwd")
        os.makedirs(self.cwd)
        self.B = None
        self.p_before = None

    def p(self, rel):
        return os.path.join(self.R, *rel.split("/"))

    def resolve(self, v):
        if isinstance(v, str):
            if v.startswith("$DIGEST:"):
                return file_digest(self.R, v[len("$DIGEST:"):])
            if v.startswith("$G_DIGEST:"):
                return self.g.digests[v[len("$G_DIGEST:"):]]
            if v.startswith("$R/"):
                return self.R + v[2:]
            return v
        if isinstance(v, list):
            return [self.resolve(x) for x in v]
        if isinstance(v, dict):
            return {k: self.resolve(x) for k, x in v.items()}
        return v

    def apply(self, ops, fx):
        for op in ops:
            kind = op["op"]
            if kind == "write":
                write_file(self.p(op["path"]), op["text"])
            elif kind == "append":
                with open(self.p(op["path"]), "a", encoding="utf-8", newline="") as f:
                    f.write(op["text"])
            elif kind == "replace":
                with open(self.p(op["path"]), "rb") as f:
                    old = f.read()
                assert op["old"].encode() in old, f"{op['path']} lacks {op['old']!r}"
                new = old.replace(op["old"].encode(), op["new"].encode(), 1)
                assert len(new) == len(old) and sum(a != b for a, b in zip(old, new)) == 1, "the change is one byte"
                with open(self.p(op["path"]), "wb") as f:
                    f.write(new)
            elif kind == "delete":
                full = self.p(op["path"])
                shutil.rmtree(full) if os.path.isdir(full) else os.remove(full)
            elif kind == "mkdir":
                os.makedirs(self.p(op["path"]))
            elif kind == "facts":
                patch = fx[op["patch"][1:]] if isinstance(op["patch"], str) else op["patch"]
                with open(self.p(P_REL), "wb") as f:
                    f.write(canonical(self.resolve(apply_patch(self.g.facts, patch))))
            elif kind == "facts_raw":
                with open(self.p(P_REL), "w", encoding="utf-8", newline="") as f:
                    f.write(op["text"])
            elif kind in ("facts_tail", "facts_cut", "facts_bytes_patch"):  # G's canonical facts, damaged at the byte level
                data = canonical(self.g.facts)
                if kind == "facts_tail":
                    data += op["text"].encode("utf-8")
                elif kind == "facts_cut":
                    data = data[:len(data) // 2]
                else:
                    find = op["find"].encode("utf-8")
                    assert data.count(find) == 1, f"{op['find']!r} must occur once in G's facts"
                    data = data.replace(find, bytes.fromhex(op["replace_hex"]))
                with open(self.p(P_REL), "wb") as f:
                    f.write(data)
            elif kind == "symlink":
                os.symlink(op["target"], self.p(op["path"]))
            elif kind == "include":
                self.apply(fx[op["ops"]], fx)
            elif kind == "commit":
                self.B = commit_all(self.R, self.env, op["message"])
            elif kind == "git_rm":
                git(self.R, self.env, "rm", "-q", "--", op["path"])
            elif kind == "map":
                build_map(self.R, self.env, op["tests"])
            else:
                raise AssertionError(f"unknown world op {op!r}")

    def base_id(self, spec):
        if spec is None:
            return None
        if spec == "HEAD":
            return git(self.R, self.env, "rev-parse", "HEAD").stdout.decode().strip()
        assert spec == "B" and self.B, "the case names a base commit its world never made"
        return self.B

    def read_map(self):
        with open(self.p(M_REL), encoding="utf-8") as f:
            return json.load(f)

    def p_bytes(self):
        return self.p_bytes_of(P_REL)

    def p_bytes_of(self, rel):
        full = self.p(rel)
        if not os.path.isfile(full):
            return None
        with open(full, "rb") as f:
            return f.read()

    def folder(self):
        return set(os.listdir(os.path.dirname(self.p(P_REL))))

    def git_show(self, commit, rel):
        q = git(self.R, self.env, "show", f"{commit}:{rel}", check=False)
        return q.stdout if q.returncode == 0 else None

    def earlier(self, base):
        """The three copies of the earlier facts the carry rule (and its mutants) may read, as the test sees them."""
        def parse(b):
            return None if b is None else json.loads(b.decode("utf-8"))
        return {"disk": parse(self.p_bytes()), "head": parse(self.git_show("HEAD", P_REL)),
                "base": parse(self.git_show(base, P_REL)) if base else None}

    def snapshot(self):
        self.p_before = self.p_bytes()
        return self.p_before, self.folder()

    def tg(self, sub, args, hold=None):
        fd = os.open(self.p(hold), os.O_RDONLY) if hold else None
        try:
            try:
                p = subprocess.run([PY, "-I", TG, sub] + args, cwd=self.cwd, env=self.env, stdin=subprocess.DEVNULL,
                                   capture_output=True, timeout=TG_TIMEOUT)
            except subprocess.TimeoutExpired:
                pytest.fail(f"TG {sub} ran past {TG_TIMEOUT} s (a timeout is red, never retried)")
            out = {"exit": p.returncode, "stdout": p.stdout.decode("utf-8", "replace"), "stderr": stderr_text(p),
                   "file": self.p_bytes(), "folder": self.folder()}
            if fd is not None:
                out["held"] = read_held(fd)
        finally:
            if fd is not None:
                os.close(fd)
        return out

    def facts_args(self, j_text, base, with_j=True, slug=SLUG):
        args = ["--root", self.R, "--facts", P_REL, "--slug", slug, "--claims", C_REL, "--map", M_REL]
        if with_j:
            args += ["--facts-json", j_text]
        return args + (["--base", base] if base else [])

    def review_args(self, facts_rel=P_REL):
        return ["--root", self.R, "--facts", facts_rel, "--claims", C_REL, "--map", M_REL]


def red(probs, out):
    return "\n  ".join(probs) + f"\n  [stderr tail] {out.get('stderr', '')[-400:]!r}"


# ---- C-TRUTH-10 ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case", FX10["cases"], ids=case_name)
def test_C_TRUTH_10_facts_writes_derive_canonically_and_echoes_it(g_template, tmp_path, case):
    """@claim C-TRUTH-10 · 10a to 10j, the row the case names. `facts` with a valid J exits 0, writes at P exactly the
    canonical bytes of Derive(J), no other new file in P's folder, and echoes ok, exit 0, phase facts, path P, J's
    models and the file's four lists. Expected objects come from Derive applied here, never from the echo; 10e runs
    10a twice (idempotency); 10g holds a reader open on P across the run (it still reads the old whole file); 10h edits
    the claims doc and a fixture before the run (bound reads the disk); 10i gives a rich J1 and `--slug beta`; 10j gives
    a J whose entries repeat a claim out of sorted order, and the file's and the echo's lists keep J's order and every
    repeat (read as sequences)."""
    fx = FX10
    j = apply_patch(fx[case.get("j", "j0")], case["j_patch"])
    slug = case.get("slug", SLUG)
    w = World(g_template, tmp_path)
    w.apply(case["world"], fx)
    base = w.base_id(case["base"])
    mp = w.read_map()
    # oracle half: Derive on the doc's own 10a values, then the row's stated values
    assert valid_j(fx["j0"]) and valid_j(j), "the fixture's J must be a valid J (claims 0.1)"
    srcs = w.earlier(base)
    assert srcs["base"] is not None and valid_facts(srcs["base"]), "--base HEAD must hold G's valid facts"
    d0 = derive(fx["j0"], SLUG, bound_of(w.R, mp), carry(srcs, fx["j0"], mp, True))
    probs = same({k: d0[k] for k in fx["doc_expected_j0"]}, fx["doc_expected_j0"])
    assert not probs, f"Derive disagrees with the doc's 10a values: {probs}"
    assert valid_j(fx["j1"]), "the rich J1 must be a valid J (claims 0.1)"
    d1 = derive(fx["j1"], fx["doc_expected_j1"]["slug"], bound_of(w.R, mp), carry(srcs, fx["j1"], mp, True))
    probs = same({k: d1[k] for k in fx["doc_expected_j1"]}, fx["doc_expected_j1"])
    assert not probs, f"Derive disagrees with the doc's 10i values: {probs}"
    if case.get("j") == "j1":
        assert slug == fx["doc_expected_j1"]["slug"] != SLUG, "10i writes the slug the doc's row names, not G's"
    expected = derive(j, slug, bound_of(w.R, mp), carry(srcs, j, mp, base is not None))
    assert valid_facts(expected), "Derive(J) must be a valid facts file"
    doc = case["doc_expected"]
    if "equivalents" in doc:
        assert expected["equivalents"] == doc["equivalents"]
    if "independence_ok" in doc:
        assert expected["independence_ok"] is doc["independence_ok"]
    if "bound_fixture_keys" in doc:
        assert sorted(expected["bound"]["fixtures"]) == sorted(doc["bound_fixture_keys"]) == map_known_bad(mp)
    if "bound_tests_new_digest" in doc:
        rel = doc["bound_tests_new_digest"]
        assert expected["bound"]["tests"][rel] == file_digest(w.R, rel) != g_template.digests[rel]
    if doc.get("bound_claims_new_digest"):  # 10h: the claims doc on disk differs from the committed copy
        assert expected["bound"]["claims"] == file_digest(w.R, C_REL) != g_template.digests[C_REL]
        assert w.git_show("HEAD", C_REL) != w.p_bytes_of(C_REL), "10h edits the claims doc after the commit"
    if "bound_fixture_new_digest" in doc:  # 10h: the same for one fixture the map names
        rel = doc["bound_fixture_new_digest"]
        assert expected["bound"]["fixtures"][rel] == file_digest(w.R, rel) != g_template.digests[rel]
        assert w.git_show("HEAD", rel) != w.p_bytes_of(rel), "10h edits the fixture after the commit"
    exp = {"path": P_REL, "models": j["models"], "file_obj": expected, "lists": echo_lists(expected)}
    if "sequences" in doc:  # 10j: the doc's stated lists, in J's order with every repeat
        seq = fx[doc["sequences"]]
        assert valid_j(j) and sorted(seq) == ["contradicts", "invented", "survivors", "toothless"]
        assert {k: expected["recheck"][k] for k in ("contradicts", "invented", "toothless")} == \
            {k: seq[k] for k in ("contradicts", "invented", "toothless")}, "Derive's lists differ from the doc's 10j lists"
        assert expected["equivalents"]["survivors"] == seq["survivors"]
        assert any(len(set(v)) != len(v) for v in seq.values()) and all(v != sorted(v) for v in seq.values()), \
            "10j's lists must hold a repeat and stand out of sorted order, or a sort or a de-duplication passes"
        exp["seq"] = seq
    p_before, folder_before = w.snapshot()
    exp["folder"] = folder_before | {P_NAME}
    if case.get("reader_open"):  # 10g: a reader that opened P before the run keeps the old whole file
        assert p_before is not None and canonical(expected) != p_before, "10g needs an old file that the write changes"
        exp["held_before"] = p_before
    good = good_facts_outcome(exp)
    assert facts_written_problems(good, exp) == [], "the check refuses the output a correct build prints"
    for kb in fx["common_known_bad"] + [k for k in case["known_bad"] if k["kind"] != "second_run_reorder"]:
        if not applies(kb, expected):
            assert kb in fx["common_known_bad"], f"the row's own known-bad must apply: {kb['why']}"
            continue
        assert facts_written_problems(bad_facts_outcome(good, exp, kb, w), exp), f"the check accepts: {kb['why']}"
    for kb in [k for k in case["known_bad"] if k["kind"] == "second_run_reorder"]:
        obj = copy.deepcopy(expected)
        set_path(obj, kb["path"], list(reversed(get_path(obj, kb["path"]))))
        assert facts_written_problems(dict(good, file=canonical(obj)), exp) == [], "a reorder alone is no fault per run"
        assert twice_problems(good["file"], canonical(obj)), f"10e accepts: {kb['why']}"
    # build half
    outs = []
    for n in range(case.get("runs", 1)):
        out = w.tg("facts", w.facts_args(json.dumps(j), base, slug=slug), hold=P_REL if case.get("reader_open") else None)
        probs = facts_written_problems(out, exp)
        assert not probs, f"run {n + 1}: " + red(probs, out)
        outs.append(out)
    if len(outs) == 2:
        assert not twice_problems(outs[0]["file"], outs[1]["file"]), "10e: the second run wrote other bytes"


# ---- C-TRUTH-11 ----------------------------------------------------------------------------------------------------
def j_text_of(bad):
    return bad["raw"] if "raw" in bad else json.dumps(apply_patch(FX11["j_valid"], bad["patch"]))


@pytest.mark.parametrize("p_state", FX11["p_states"])
@pytest.mark.parametrize("bad", FX11["bad_j"], ids=case_name)
def test_C_TRUTH_11_bad_j_is_refused_and_leaves_no_file(g_template, tmp_path, bad, p_state):
    """@claim C-TRUTH-11 · 11a to 11i, the row the case names, on G with P absent and with G's facts at P. Every J
    that is not valid exits 2 `facts_invalid:`; the file at P is byte for byte what it was (absent stays absent);
    no new file in P's folder. Each row asserts the token and the file bytes, so an exit 2 after a write reads red."""
    text = j_text_of(bad)
    try:
        parsed = json.loads(text)
    except ValueError:
        parsed = None
    assert valid_j(FX11["j_valid"]) and not valid_j(parsed), "the case's J must be invalid by claims 0.1 alone"
    w = World(g_template, tmp_path)
    if p_state == "absent":
        w.apply([{"op": "delete", "path": P_REL}], FX11)
    p_before, folder_before = w.snapshot()
    assert (p_before is None) == (p_state == "absent")
    exp = {"token": "facts_invalid:", "file": p_before, "folder": folder_before}
    assert refusal_problems(good_refusal_outcome(exp), exp) == [], "the check refuses a correct refusal"
    for kb in FX11["known_bad_outcomes"]:
        if refused_by_check(kb, exp["token"]):
            assert refusal_problems(bad_refusal_outcome(exp, kb), exp), f"the check accepts: {kb['why']}"
    out = w.tg("facts", w.facts_args(text, None))
    probs = refusal_problems(out, exp)
    assert not probs, red(probs, out)


@pytest.mark.parametrize("p_state", FX11["p_states"])
def test_C_TRUTH_11_missing_facts_json_is_a_usage_refusal(g_template, tmp_path, p_state):
    """@claim C-TRUTH-11 · predicate: no `--facts-json` → exit 2 `usage:`, with P absent and with G's facts at P;
    the file at P stays byte for byte what it was and no new file appears in its folder."""
    w = World(g_template, tmp_path)
    if p_state == "absent":
        w.apply([{"op": "delete", "path": P_REL}], FX11)
    p_before, folder_before = w.snapshot()
    exp = {"token": "usage:", "file": p_before, "folder": folder_before}
    assert refusal_problems(good_refusal_outcome(exp), exp) == []
    for kb in FX11["known_bad_outcomes"]:
        if refused_by_check(kb, exp["token"]):
            assert refusal_problems(bad_refusal_outcome(exp, kb), exp), f"the check accepts: {kb['why']}"
    out = w.tg("facts", w.facts_args(None, None, with_j=False))
    probs = refusal_problems(out, exp)
    assert not probs, red(probs, out)


# 11j: a sweep over every node of a valid J. The sampled rows 11a to 11i reach about a fifth of the clauses of claims
# 0.1 (a build may skip the rest and still pass them), so each key and list element is a slot, and each slot takes, in
# turn, every value its kind does not allow (plus "absent" for a key).
def slot_path(spec):
    """A slot's path: a dotted string (keys without dots) or a list (keys of data, such as a file path)."""
    if isinstance(spec, list):
        return tuple(spec)
    return tuple(int(x) if x.isdigit() else x for x in spec.split(".")) if spec else ()


def slot_nodes(obj, prefix=()):
    """Every node of a JSON value as a path: the root, each object key, each list element."""
    out = [prefix]
    if isinstance(obj, dict):
        for k, v in obj.items():
            out += slot_nodes(v, prefix + (k,))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out += slot_nodes(v, prefix + (i,))
    return out


def with_value(obj, path, value):
    if not path:
        return copy.deepcopy(value)
    out = copy.deepcopy(obj)
    set_path(out, list(path), copy.deepcopy(value))
    return out


def without_key(obj, path):
    out = copy.deepcopy(obj)
    del_path(out, list(path))
    return out


KIND_HOLDS = {
    "obj": lambda v: isinstance(v, dict), "obj_or_null": lambda v: isinstance(v, dict),
    "list": lambda v: isinstance(v, list), "bool": lambda v: type(v) is bool,
    "int": lambda v: type(v) is int, "str": lambda v: isinstance(v, str), "verdict": lambda v: v in VERDICTS,
    "model": model_name_ok, "model_or_null": model_name_ok,
    "hex": lambda v: isinstance(v, str) and HEX64.fullmatch(v) is not None, "schema": lambda v: v == SCHEMA,
}


def slot_table_problems(table, kinds, valid):
    """The table must name every node of the valid object once, with a kind that fits the node's own value; a key of
    the object is required (absent is no null), a list element is not. A row may carry the flag `data_key`: its key
    comes from the data (a file path, a mutant name), so removing it leaves a valid file of other data."""
    paths = [slot_path(row[0]) for rows in table.values() for row in rows]
    nodes = slot_nodes(valid)
    probs = [f"slot {p} listed twice" for p in paths if paths.count(p) > 1]
    probs += [f"no slot for node {p}" for p in nodes if p not in paths]
    probs += [f"slot {p} names no node of the valid object" for p in paths if p not in nodes]
    for rows in table.values():
        for spec, kind, *flags in rows:
            path = slot_path(spec)
            if set(flags) - {"data_key"}:
                probs.append(f"slot {spec!r}: unknown flag {flags!r}")
            if kind not in kinds or kind not in KIND_HOLDS:
                probs.append(f"slot {spec!r}: unknown kind {kind!r}")
            elif path in nodes and not KIND_HOLDS[kind](get_path(valid, list(path))):
                probs.append(f"slot {spec!r}: the valid object's value does not fit kind {kind!r}")
    return probs


def slot_cases(table, kinds, valid):
    """{group: [(name, J text)]}: every slot x every value of its kind, and every key slot absent."""
    out = {}
    for group, rows in table.items():
        cases = []
        for spec, kind, *flags in rows:
            path = slot_path(spec)
            label = spec if isinstance(spec, str) else "/".join(map(str, spec))
            for v in kinds[kind]:
                cases.append((f"{label or 'root'} = {json.dumps(v)}", json.dumps(with_value(valid, path, v))))
            if path and isinstance(path[-1], str) and "data_key" not in flags:
                cases.append((f"{label} absent", json.dumps(without_key(valid, path))))
        out[group] = cases
    return out


def restore(w, p_before, folder_before):
    """Put P and its folder back as a case found them, so one stray write does not fail every case after it."""
    full = w.p(P_REL)
    if w.p_bytes() != p_before:
        if p_before is None:
            os.remove(full)
        else:
            with open(full, "wb") as f:
                f.write(p_before)
    where = os.path.dirname(full)
    for n in set(os.listdir(where)) - folder_before:
        path = os.path.join(where, n)
        shutil.rmtree(path) if os.path.isdir(path) and not os.path.islink(path) else os.remove(path)


@pytest.mark.parametrize("p_state", FX11["p_states"])
@pytest.mark.parametrize("group", list(FX11["slot_groups"]))
def test_C_TRUTH_11_every_slot_of_a_valid_j_refuses_each_bad_value(g_template, tmp_path, group, p_state):
    """@claim C-TRUTH-11 · 11j, the slot group the case names, on G with P absent and with G's facts at P. Every value
    a slot of the valid J must not take (and every key absent) exits 2 `facts_invalid:` with the file at P byte for
    byte what it was and no new file in P's folder. The slots come from the valid J itself, so a node without a slot
    reads red; each value is first refused by the test's own copy of claims 0.1."""
    fx = FX11
    assert valid_j(fx["j_valid"])
    table_probs = slot_table_problems(fx["slot_groups"], fx["bad_by_kind"], fx["j_valid"])
    assert not table_probs, f"the slot table does not cover the valid J: {table_probs}"
    cases = slot_cases(fx["slot_groups"], fx["bad_by_kind"], fx["j_valid"])[group]
    assert cases, "an empty group proves nothing"
    accepted = [name for name, text in cases if valid_j(json.loads(text))]
    assert not accepted, f"the oracle (claims 0.1) accepts {len(accepted)} of the group's values: {accepted[:5]}"
    w = World(g_template, tmp_path)
    if p_state == "absent":
        w.apply([{"op": "delete", "path": P_REL}], fx)
    p_before, folder_before = w.snapshot()
    assert (p_before is None) == (p_state == "absent")
    exp = {"token": "facts_invalid:", "file": p_before, "folder": folder_before}
    assert refusal_problems(good_refusal_outcome(exp), exp) == []
    for kb in fx["known_bad_outcomes"]:
        if refused_by_check(kb, exp["token"]):
            assert refusal_problems(bad_refusal_outcome(exp, kb), exp), f"the check accepts: {kb['why']}"
    wrong = []
    for name, text in cases:
        out = w.tg("facts", w.facts_args(text, None))
        probs = refusal_problems(out, exp)
        if probs:
            wrong.append(f"{name}: {probs[0]}")
            restore(w, p_before, folder_before)
    assert not wrong, f"{len(wrong)} of {len(cases)} bad values not refused (group {group}):\n  " + "\n  ".join(wrong[:10])


# ---- C-TRUTH-12 ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case", FX12["cases"], ids=case_name)
def test_C_TRUTH_12_carry_forward_keeps_every_finding_not_judged_again(g_template, tmp_path, case):
    """@claim C-TRUTH-12 · 12a to 12k and 12n, the row the case names. E = the facts at `git show B:P` with --base B
    (the disk copy ignored), else the file on disk; absent carries nothing. Each earlier contradicts, toothless and
    survivor name is carried unless it fullmatches the map's id_pattern and is no map claim, or J judged it again by
    exact name; carried survivors keep their details (12n: also a survivor carried twice over). Expected lists come
    from that rule applied here, matched first with the doc's row values; each named mutant of the rule must give
    another list (12c kills a fold, 12i a disk read)."""
    fx = FX12
    j = apply_patch(fx["j_base"], case["j_patch"])
    assert valid_j(j), "the case's J must be valid (claims 0.1)"
    w = World(g_template, tmp_path)
    w.apply(case["world"], fx)
    base = w.base_id(case["base"])
    mp = w.read_map()
    for cid in case["doc_expected"].get("map_claims_hold", []):
        assert cid in mp["claims"], f"the rebuilt map must hold {cid}"
    srcs = w.earlier(base)
    picked = srcs["base"] if base else srcs["disk"]
    assert picked is None or valid_facts(picked), "the earlier file the rule reads must be a valid facts file"
    expected = carry(srcs, j, mp, base is not None)
    probs = same(expected, case["doc_expected"]["carried"], "carried")
    assert not probs, f"the carry rule disagrees with the doc's row values: {probs}"
    file_obj = derive(j, SLUG, bound_of(w.R, mp), expected)
    if "equivalents_survivors" in case["doc_expected"]:
        assert file_obj["equivalents"]["survivors"] == case["doc_expected"]["equivalents_survivors"]
    exp = {"carried": expected, "marker": j["independence_ok"]}
    if "equivalents_survivors" in case["doc_expected"]:
        exp["equivalents_survivors"] = case["doc_expected"]["equivalents_survivors"]
    p_before, _folder = w.snapshot()
    planted = json.loads(p_before.decode("utf-8"))
    assert j["independence_ok"] is False and planted["independence_ok"] is True, \
        "the write marker must tell this run's write from the planted earlier file"
    good = {"exit": 0, "stdout": json.dumps({"ok": True, "exit": 0, "phase": "facts", "path": P_REL}),
            "file": canonical(file_obj)}
    assert carried_problems(good, exp) == [], "the check refuses the output a correct build writes"
    left = dict(good, file=p_before)
    assert carried_problems(left, exp), "a writer that leaves the planted file in place passes (fixture echo)"
    assert case["kills"], "every row names the mutants it kills"
    for m in case["kills"]:
        assert m in fx["mutants"], f"unknown mutant {m}"
        wrong = carry(srcs, j, mp, base is not None, mutant=m)
        bad = dict(good, file=canonical(dict(file_obj, carried=wrong)))
        assert carried_problems(bad, exp), f"mutant {m} ({fx['mutants'][m]}) writes the same carried lists"
    out = w.tg("facts", w.facts_args(json.dumps(j), base))
    probs = carried_problems(out, exp)
    assert not probs, red(probs, out)


@pytest.mark.parametrize("case", FX12["refusals"], ids=case_name)
def test_C_TRUTH_12_earlier_file_that_is_no_facts_file_is_refused(g_template, tmp_path, case):
    """@claim C-TRUTH-12 · 12l: an E that exists and is no valid facts file → exit 2 `facts_invalid:`, nothing written
    (claims section 4 question 1). Read on disk without --base, and at B with --base B while the disk copy is valid
    (the predicate's E at `git show B:P`)."""
    w = World(g_template, tmp_path)
    w.apply(case["world"], FX12)
    base = w.base_id(case["base"])
    raw = w.git_show(base, P_REL) if base else w.p_bytes()
    assert raw is not None and not valid_facts(json.loads(raw.decode("utf-8"))), "E must exist and be invalid"
    if base:
        assert valid_facts(json.loads(w.p_bytes().decode("utf-8"))), "the disk copy stays valid, so only B can refuse"
    j = FX12["j_base"]
    p_before, folder_before = w.snapshot()
    exp = {"token": "facts_invalid:", "file": p_before, "folder": folder_before}
    assert refusal_problems(good_refusal_outcome(exp), exp) == []
    for kb in FX11["known_bad_outcomes"]:
        if refused_by_check(kb, exp["token"]):
            assert refusal_problems(bad_refusal_outcome(exp, kb), exp), f"the check accepts: {kb['why']}"
    out = w.tg("facts", w.facts_args(json.dumps(j), base))
    probs = refusal_problems(out, exp)
    assert not probs, red(probs, out)


@pytest.mark.parametrize("case", FX12["base_refusals"], ids=case_name)
def test_C_TRUTH_12_base_that_names_no_commit_is_refused(g_template, tmp_path, case):
    """@claim C-TRUTH-12 · 12m: a `--base` that names no commit is bad input, not an absent earlier file → exit 2 with
    an open token (any `^[a-z][a-z_]*: `), `ok` false, `phase` facts, nothing written. The disk copy holds a valid
    earlier finding, so a build that reads the unknown base as "absent" writes a file that carries nothing (the finding
    lost in silence) and a build that falls back to the disk copy writes one that carries it; both read red."""
    w = World(g_template, tmp_path)
    w.apply(case["world"], FX12)
    base = case["base_raw"]
    q = git(w.R, w.env, "cat-file", "-e", f"{base}^{{commit}}", check=False)
    assert q.returncode != 0, f"the case's --base {base!r} must name no commit in G"
    disk = json.loads(w.p_bytes().decode("utf-8"))
    assert valid_facts(disk) and disk["recheck"]["contradicts"], "the disk copy must hold a finding to carry"
    j = FX12["j_base"]
    assert valid_j(j)
    p_before, folder_before = w.snapshot()
    exp = {"token": None, "file": p_before, "folder": folder_before}
    for error in (None, "facts_invalid: x", "usage: x", "inputs_missing: x"):
        assert refusal_problems(good_refusal_outcome(exp, error), exp) == [], f"the check refuses a correct refusal ({error})"
    for kb in FX11["known_bad_outcomes"]:
        if refused_by_check(kb, None):
            assert refusal_problems(bad_refusal_outcome(exp, kb), exp), f"the check accepts: {kb['why']}"
    out = w.tg("facts", w.facts_args(json.dumps(j), base))
    probs = refusal_problems(out, exp)
    assert not probs, red(probs, out)


# ---- C-TRUTH-13 ----------------------------------------------------------------------------------------------------
def doc_findings(expect):
    return {t: s for t, s in expect.get("findings", {}).items()} if "findings" in expect \
        else {t: {"kind": "present"} for t in expect["has"]}


@pytest.mark.parametrize("case", FX13["cases"], ids=case_name)
def test_C_TRUTH_13_review_gate_part_one_findings(g_template, tmp_path, case):
    """@claim C-TRUTH-13 · 13a to 13h, the row the case names. `review`: P absent or unreadable (a folder, a link to
    nothing or to itself) → exit 1 `facts_missing`; no valid facts file (text that is no UTF-8 JSON included) → exit 1
    `facts_invalid`; `facts_stale` listing the paths that differ from bound, miss from it, left the map, or are gone; with a valid file recheck_contradicts, recheck_toothless, judge_survivors,
    judge_missing and carried_findings each iff its list or null; invented alone never fails and prints as
    `invented`; exit 0 iff no finding; the first six stdout keys ok, exit, phase, models, findings, invented, models
    holding all five names. Each negative changes one byte or key of 13a's clean G."""
    w = World(g_template, tmp_path)
    w.apply(case["world"], FX13)
    mp = w.read_map()
    data = w.p_bytes()
    want = doc_findings(case["expect"])
    exp = {"exit": case["expect"]["exit"], "findings": want, "exact": "findings" in case["expect"]}
    models = None
    if case["file"] == "absent":
        assert data is None and set(want) == {"facts_missing"}
    elif case["file"] == "unparsable":
        try:
            json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            assert set(want) == {"facts_invalid"}
        else:
            raise AssertionError("the case's file must not parse as UTF-8 JSON")
    else:
        obj = json.loads(data.decode("utf-8"))
        if case["file"] == "invalid":
            assert not valid_facts(obj) and set(want) == {"facts_invalid"}
        else:
            assert valid_facts(obj), "the case's file must be a valid facts file"
            assert (stale_paths(obj, w.R, mp) == []) == (case["file"] == "valid_fresh")
            computed = part_one(obj, w.R, mp)
            assert model_findings(obj["models"], obj["equivalents"]) == {}, "13 rows keep the five models apart"
            probs = same(computed, want, "findings")
            assert not probs, f"the part-one rule disagrees with the doc's row values: {probs}"
            models = obj["models"]
            exp.update(order=True, models=models, invented=obj["recheck"]["invented"])
            if "invented" in case["expect"]:
                assert obj["recheck"]["invented"] == case["expect"]["invented"]
    good = good_review_outcome(exp, models)
    assert review_problems(good, exp) == [], "the check refuses the answer a correct build prints"
    for why, bad in bad_review_outcomes(good, exp):
        assert review_problems(bad, exp), f"the check accepts: {why}"
    out = w.tg("review", w.review_args())
    probs = review_problems(out, exp)
    assert not probs, red(probs, out)


def review_at(w, facts_rel):
    """One `review` run with --facts at `facts_rel`: the process result only (safe in a worker thread)."""
    try:
        p = subprocess.run([PY, "-I", TG, "review"] + w.review_args(facts_rel), cwd=w.cwd, env=w.env,
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=TG_TIMEOUT)
    except subprocess.TimeoutExpired:
        return {"exit": -1, "stdout": f"timeout after {TG_TIMEOUT} s", "stderr": ""}
    return {"exit": p.returncode, "stdout": p.stdout.decode("utf-8", "replace"), "stderr": stderr_text(p)}


INVALID_EXP = {"exit": 1, "findings": {"facts_invalid": {"kind": "present"}}, "exact": False}


def invalid_known_bad(models):
    """Answers the sweep's check must refuse: a build that reads the bad file as valid, names another finding, or
    reports facts_invalid with the wrong exit or no answer."""
    def answer(exit_code, tokens):
        exp = {"exit": exit_code, "findings": {t: {"kind": "present"} for t in tokens}, "exact": True}
        return good_review_outcome(exp, models)
    return [("the file read as valid: part one's findings, no facts_invalid", answer(1, ["recheck_toothless"])),
            ("facts_missing in place of facts_invalid", answer(1, ["facts_missing"])),
            ("facts_invalid printed with exit 0", answer(0, ["facts_invalid"])),
            ("exit 0 and no findings", answer(0, [])),
            ("no answer", {"exit": 2, "stdout": ""})]


def invalid_sweep_wrong(w, cases, stop_at=10, workers=4):
    """Run `review` on each (name, facts-file text) at its own file; the names the build did not answer as
    `facts_invalid` with exit 1 (stops once `stop_at` are found: a mutant run need not finish the sweep)."""
    wrong, stop = [], threading.Event()

    def one(i, name, text):
        if stop.is_set():
            return
        rel = f"docs/specs/sweep-{i}.json"
        with open(w.p(rel), "w", encoding="utf-8", newline="") as f:
            f.write(text)
        try:
            out = review_at(w, rel)
        finally:
            os.remove(w.p(rel))
        probs = review_problems(out, INVALID_EXP)
        if probs:
            wrong.append(f"{name}: {probs[0]}")
            if len(wrong) >= stop_at:
                stop.set()

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda a: one(*a), [(i, n, t) for i, (n, t) in enumerate(cases)]))
    return wrong


@pytest.mark.parametrize("group", list(FX13["slot_groups"]))
def test_C_TRUTH_13_every_slot_of_a_valid_facts_file_is_refused_with_each_bad_value(g_template, tmp_path, group):
    """@claim C-TRUTH-13 · 13i, the slot group the case names, on 13h's rich file (every list at two names, `--facts`
    naming a file of its own, the default P holding the valid file). Every value a slot of a valid facts file must not
    take (and every key absent, a data key excepted) exits 1 with `facts_invalid`. The slots come from the valid file
    itself, so a node without a slot reads red; each value is first refused by the test's own copy of claims 0.1; the
    valid file itself is the control (its four findings, no `facts_invalid`)."""
    fx = FX13
    kinds = {**FX11["bad_by_kind"], **fx["bad_by_kind"]}
    w = World(g_template, tmp_path)
    w.apply(fx["rich_world"], fx)
    mp = w.read_map()
    rich = json.loads(w.p_bytes().decode("utf-8"))
    assert valid_facts(rich) and stale_paths(rich, w.R, mp) == [], "the sweep's base file must be valid and fresh"
    table_probs = slot_table_problems(fx["slot_groups"], kinds, rich)
    assert not table_probs, f"the slot table does not cover the valid facts file: {table_probs}"
    cases = slot_cases(fx["slot_groups"], kinds, rich)[group]
    assert cases, "an empty group proves nothing"
    accepted = [name for name, text in cases if valid_facts(json.loads(text))]
    assert not accepted, f"the oracle (claims 0.1) accepts {len(accepted)} of the group's values: {accepted[:5]}"
    assert review_problems(good_review_outcome(
        {"exit": 1, "findings": {"facts_invalid": {"kind": "present"}}, "exact": True}, rich["models"]), INVALID_EXP) == []
    for why, bad in invalid_known_bad(rich["models"]):
        assert review_problems(bad, INVALID_EXP), f"the check accepts: {why}"
    want = part_one(rich, w.R, mp)
    assert set(want) == {"recheck_contradicts", "recheck_toothless", "judge_survivors", "carried_findings"}
    exp = {"exit": 1, "findings": want, "exact": True, "order": True, "models": rich["models"],
           "invented": rich["recheck"]["invented"]}
    control = review_at(w, P_REL)
    probs = review_problems(control, exp)
    assert not probs, "the valid file is no `facts_invalid` control: " + red(probs, control)
    wrong = invalid_sweep_wrong(w, cases)
    assert not wrong, f"{len(wrong)}+ of {len(cases)} bad values not refused as facts_invalid (group {group}):\n  " \
        + "\n  ".join(wrong[:10])


def il_review(w, mp):
    """Claims 0.1, IL(review): spec, claims, map, every map test, every regular file under the fixtures folder
    (recursively, dotfiles included), the facts; sorted by code point, unique."""
    names = {S_REL, C_REL, M_REL, P_REL} | set(map_tests(mp))
    for top, _dirs, files in os.walk(w.p(FIX_REL)):
        for n in files:
            full = os.path.join(top, n)
            if os.path.isfile(full) and not os.path.islink(full):
                names.add(os.path.relpath(full, w.R).replace(os.sep, "/"))
    return sorted(names)


def test_C_TRUTH_13_g_driver_row_report_puts_models_before_findings(g_template, tmp_path):
    """@claim C-TRUTH-13 · 13g: invented [C-ACME-02] only, run through GP in checker mode at stage review: GP exits 0,
    LOG (its own process) shows one new gate row, status pass, whose report holds the key `models` before the key
    `findings`; the new line of .truth/ledger.jsonl carries the same report."""
    fx = FX13["driver_row"]
    w = World(g_template, tmp_path)
    w.apply(fx["world"], FX13)
    mp = w.read_map()
    obj = json.loads(w.p_bytes().decode("utf-8"))
    assert valid_facts(obj) and stale_paths(obj, w.R, mp) == [] and part_one(obj, w.R, mp) == {}
    assert il_review(w, mp) == fx["inputs"], "the row's input list must be IL(review) as claims 0.1 builds it"
    good = json.dumps({"ok": True, "exit": 0, "phase": "review", "models": obj["models"], "findings": {},
                       "invented": ["C-ACME-02"]}) + "\n"
    assert report_order_problems(good) == [] and report_order_problems(good + "\n--- stderr ---\nnote\n") == []
    for kb in fx["known_bad_reports"]:
        assert report_order_problems(kb["text"]), f"the report check accepts: {kb['why']}"
    jsonl = os.path.join(w.R, ".truth", "ledger.jsonl")

    def log_rows():
        p = subprocess.run([PY, "-I", LOG_PY, "--repo", w.R, "log"], cwd=w.cwd, env=w.env, stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=TOOL_TIMEOUT)
        assert p.returncode == 0, f"LOG exit {p.returncode}: {stderr_text(p)[-400:]}"
        return json.loads(p.stdout.decode("utf-8"))["gate"]

    def jsonl_lines():
        if not os.path.isfile(jsonl):
            return []
        with open(jsonl, "rb") as f:
            return [json.loads(x) for x in f.read().splitlines() if x.strip()]

    rows_before, lines_before = log_rows(), jsonl_lines()
    cmd = [PY, "-I", GP, "--repo", w.R, "--slug", SLUG, "--stage", fx["stage"]]
    cmd += [x for n in fx["inputs"] for x in ("--input", n)]
    cmd += ["--timeout", "240", "--", PY, "-I", TG, "review"] + w.review_args()
    try:
        p = subprocess.run(cmd, cwd=w.cwd, env=w.env, stdin=subprocess.DEVNULL, capture_output=True, timeout=TG_TIMEOUT)
    except subprocess.TimeoutExpired:
        pytest.fail(f"GP ran past {TG_TIMEOUT} s (a timeout is red, never retried)")
    rows, lines = log_rows(), jsonl_lines()
    new_rows, new_lines = rows[len(rows_before):], lines[len(lines_before):]
    assert len(new_rows) == 1 and len(new_lines) == 1, \
        f"GP exit {p.returncode}: {len(new_rows)} new rows, {len(new_lines)} new jsonl lines; {stderr_text(p)[-300:]}"
    row, line = new_rows[0], new_lines[0]
    assert row["stage"] == fx["stage"] and line["stage"] == fx["stage"]
    assert line["report"] == row["report"], "the jsonl line and the ledger log disagree on the report"
    probs = report_order_problems(row["report"])
    assert not probs and row["status"] == "pass" and p.returncode == 0, \
        f"GP exit {p.returncode}, row status {row['status']!r}: {probs}; report {row['report'][:300]!r}"


# ---- C-TRUTH-14 ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("case", FX14["cases"], ids=case_name)
def test_C_TRUTH_14_review_gate_part_two_no_reviewer_recheck_or_judge_equals_an_author(g_template, tmp_path, case):
    """@claim C-TRUTH-14 · 14a to 14p, the row the case names. With a valid fresh file, reviewer parts =
    models.review split at `+`: review_equals_claims / review_equals_tests iff a part is fold equal to the claims /
    tests author; recheck_equals_review / recheck_equals_tests iff the re-check is fold equal to a part / the tests
    author; judge_equals_review / judge_equals_tests the same for models.equivalents when set; each finding names
    both models, the reviewer side by the part that matched and never by a part that did not (14n to 14p); fold equality
    with the claims author never fails the re-check or the judge. 14e and 14h prove the allowed cases; each row kills
    the mutants its fixture names."""
    fx = FX14
    patch = [{"op": "set", "path": ["models", k], "value": v} for k, v in sorted(case["models_patch"].items())]
    w = World(g_template, tmp_path)
    w.apply([{"op": "facts", "patch": patch}], fx)
    mp = w.read_map()
    obj = json.loads(w.p_bytes().decode("utf-8"))
    assert valid_facts(obj) and stale_paths(obj, w.R, mp) == [] and part_one(obj, w.R, mp) == {}, \
        "14 rows change only models: the file stays valid and fresh with no part-one finding"
    found = model_findings(obj["models"], obj["equivalents"])
    doc = case["expect"]
    if doc["exact"]:
        assert sorted(found) == sorted(doc["findings"]), f"the fold rule gives {sorted(found)}, the doc {doc['findings']}"
    else:
        assert set(doc["findings"]) <= set(found), f"the fold rule gives {sorted(found)}, the doc {doc['findings']}"
    shown = found if doc["exact"] else {t: found[t] for t in doc["findings"]}
    exp = {"exit": doc["exit"], "exact": doc["exact"],
           "findings": {t: names_spec(t, pairs, obj["models"], doc.get("part_only", False), doc.get("never", {}).get(t, ()))
                        for t, pairs in shown.items()}}
    if "models_printed" in doc:
        exp["models_printed"] = doc["models_printed"]
    good = good_review_outcome(exp, obj["models"])
    assert review_problems(good, exp) == [], "the check refuses the answer a correct build prints"
    for why, bad in bad_review_outcomes(good, exp):
        assert review_problems(bad, exp), f"the check accepts: {why}"
    assert case["kills"] or case.get("name_kills"), "every row names the mutants it kills"
    for m in case.get("name_kills", []):
        # a build that prints the right tokens but names the whole reviewer name (a part that matched nothing with it)
        assert m == "names_review_whole" and doc.get("never"), "a name-only mutant needs the row's `never` names"
        whole = {t: {"kind": "list", "items": sorted({s["groups"][0][0], s["groups"][1][0], obj["models"]["review"].strip()})}
                 for t, s in exp["findings"].items()}
        bad = good_review_outcome({"exit": exp["exit"], "findings": whole}, obj["models"])
        assert review_problems(bad, exp), f"mutant {m} (the finding names the whole reviewer name) is accepted"
    for m in case["kills"]:
        assert m in fx["mutants"], f"unknown mutant {m}"
        wrong = model_findings(obj["models"], obj["equivalents"], mutant=m)
        # the mutant's answer names every model it compared, so only its token set can make the check refuse it
        named = {t: {"kind": "list", "items": sorted({pairs[0][0].strip(), pairs[0][1].strip(),
                                                      obj["models"]["review"].strip()})} for t, pairs in wrong.items()}
        bad = good_review_outcome({"exit": 1 if wrong else 0, "findings": named}, obj["models"])
        assert set(wrong) != set(exp["findings"]) if doc["exact"] else not set(exp["findings"]) <= set(wrong), \
            f"mutant {m} ({fx['mutants'][m]}) gives the row's own findings {sorted(wrong)}"
        assert review_problems(bad, exp), f"mutant {m} ({fx['mutants'][m]}) prints findings the check accepts"
    out = w.tg("review", w.review_args())
    probs = review_problems(out, exp)
    assert not probs, red(probs, out)
