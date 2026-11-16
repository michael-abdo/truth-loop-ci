"""Tests for the truth phases, lane `handoff` (truth-loop v2, build step 7, slice 2).

Claims: docs/specs/truth-phases-claims.md, section 6 lane `handoff`: C-TRUTH-15 and C-TRUTH-16 (the handoff gate of
truth_gate.py, R-TRUTH-08), C-TRUTH-35 (the three tools keep their bytes, the plugin stays agnostic, R-TRUTH-14) and
C-TRUTH-36 (what holds after the retire commit, R-TRUTH-14 and R-TRUTH-09). Each test names its claim in its name and
carries an `@claim` tag in its docstring. The rows sit at fixtures/known-bad/C-TRUTH-<nn>.handoff.json and drive the
parametrized cases; CLAIM_ROWS below is copied from the claim text, never from a fixture, so a dropped or softened
row reads red.

Evidence floor (claims 0.4): every truth_gate.py (TG) and gate_phase.py (GP) run is its own `[sys.executable, "-I",
...]` process with a 300 s timeout (a timeout is red, never retried), launched from an empty folder outside the repo
under test. An answer is TG's whole stdout parsed as one JSON object, and its `exit` must equal the process exit.
Rows are read back from `.truth/ledger.jsonl` and from `ledger.py log`, another process, on a copy. Git state comes
from `git` subprocesses. Expected values come from the claims doc, the spec and the bytes these tests write (R17):
G's ids, digests and paths are known by construction; the pinned claims_check.py and write_handoff.py build G's map
and handoff; the base values of C-TRUTH-36 were read from the base commit when its fixture was written.

Red today (base: truth_gate.py does not exist; GP refuses `--model` in checker mode; the retire commit has not
landed): every TG row reads `no answer`, because `python3 -I <missing>` exits 2 with an empty stdout (so no row trusts
an exit code alone). The halves that hold today are paired with a half that needs the build in the same test: 35a
(the pins) with a TG run, and 35b (the agnostic check and the machine-path scan) with a scan that needs the built
script among the files; 36a's resume-only twins with the checker-mode cases (the third twin, which has no
checker-mode partner, with the retire commit's own mark); 36c
(committed handoffs verify) and 36d (pre-existing tests stay green) with the retire commit's own mark, the `checker
--model` element gone from CLAIM_LIST. 36d runs every pre-existing test file's collection and the at-risk tests the
spec and the claim name; the full suite's "0 failed" is the binding gate's summary line, which the build review
records (the claim's E3). 36e reads the files the retire commit may not touch against digests of their bytes at
base, which the fixture of C-TRUTH-36 holds: the committed gate-phase handoff cannot vouch for them, because the
retire commit rewrites it.

Overrides, for the mutation sweep only: TRUTH_GATE_SCRIPT=<a truth_gate.py inside a copy of the plugin layout> (its
folder holds the other scripts of skills/pipeline/scripts, and ../../truth-telling/scripts and ../../execute/scripts
hold the two sibling tools); GATE_PHASE_SCRIPT as test_gate_phase.py reads it.
"""
import ast
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import test_gate_phase as base  # noqa: E402  the locked module beside this file: its helpers, never its tests by name
import test_gate_phase_r4_cli as r4  # noqa: E402  the r4 lane's own case expansion (prepare, expand, run_line)
from test_gate_phase import plugin_ledger_untouched  # noqa: E402,F401  guard: the plugin's own ledger never changes

PY = sys.executable
PLUGIN = base.PLUGIN
REPO_TOP = os.path.dirname(os.path.dirname(PLUGIN))  # the committed handoffs name paths from here
FIX = base.FIX
TG = os.environ.get("TRUTH_GATE_SCRIPT") or os.path.join(HERE, "truth_gate.py")
TG_DIR = os.path.dirname(os.path.realpath(TG))
CLAIMS_CHECK = os.path.join(PLUGIN, "skills", "truth-telling", "scripts", "claims_check.py")
WRITE_HANDOFF = os.path.join(PLUGIN, "skills", "truth-telling", "scripts", "write_handoff.py")
CHECK_HANDOFF = os.path.join(PLUGIN, "skills", "execute", "scripts", "check_handoff.py")
LEDGER = base.LEDGER
AGNOSTIC = os.path.join(HERE, "agnostic_check.py")
TIMEOUT = 300  # claims 0.4: seconds per process; a timeout is red, never retried
ERROR_RX = re.compile(r"^[a-z][a-z_]*: ")
MARK = "…"  # the cut marker of R-TRUTH-05: `...[+N]` with one ellipsis character


# ---- this lane's fixtures and the claims' own rows ------------------------------------------------------------
def lane_doc(cid):
    with open(os.path.join(FIX, f"{cid}.handoff.json"), encoding="utf-8") as f:
        return json.load(f)


def row_ids(row):
    return row["name"]


# Copied from the claim text (section 1): per row, each sub-case as (exit, finding or error token). A tuple token
# means every one of those findings in ONE run. Every pair needs its own fixture case, and every fixture case must
# match a pair of its row: a fixture that drops a row or softens its verdict reads red in every test that reads it.
CLAIM_ROWS = {
    "C-TRUTH-15": {
        "15a": [(0, None), (0, None)],
        "15b": [(1, "handoff_unlocked"), (1, ("handoff_unlocked", "handoff_changed"))],
        "15c": [(1, "handoff_changed")],
        "15d": [(1, "handoff_changed"), (1, "handoff_changed")],
        "15e": [(2, "check_handoff_failed")] * 4,
        "15f": [(1, "handoff_paths"), (1, "handoff_paths")],
        "15g": [(0, None), (1, "test_command_mismatch"), (0, None), (0, None)],
        "15h": [(1, "authored_by_mismatch"), (1, "authored_by_mismatch"), (1, "authored_by_mismatch"),
                (0, None), (0, None), (0, None)],
        "15i": [(1, ("handoff_paths", "test_command_mismatch", "authored_by_mismatch"))],
        "15j": [(1, "handoff_changed")],
        "15k": [(1, "handoff_changed")],
        "15l": [(1, "handoff_paths")],
        "15m": [(1, "handoff_paths")],
        "15n": [(1, "handoff_changed")],
    },
    "C-TRUTH-16": {
        "16a": [(1, ("handoff_changed", "ids_differ"))],
        "16b": [(1, ("handoff_changed", "ids_differ"))],
        "16c": [(2, "unsupported_runner"), (2, "not_a_repo")],
        "16d": [(1, "collect_failed")],
        "16e": [(1, ("handoff_changed", "ids_differ"))],
        "16f": [(1, ("handoff_changed", "ids_differ"))],
        "16g": [(1, ("handoff_changed", "ids_differ"))],
        "16h": [(1, "ids_differ")],
        "16i": [(1, "no_tests_collected")],
        "16j": [(1, "run_failed")],
        "16k": [(1, "no_tests_collected")],
    },
}


def case_matches(case, pair):
    exit_code, token = pair
    exp = case["expect"]
    if exp["exit"] != exit_code:
        return False
    if exit_code == 0:
        return token is None
    if exit_code == 2:
        return exp.get("error_token") == token
    want = set(token) if isinstance(token, tuple) else {token}
    return want <= set(exp.get("findings", []))


def parses_as_json(text):
    try:
        json.loads(text)
        return True
    except ValueError:
        return False


def assert_fixture_holds_the_claim_rows(cid, rows):
    """The fixture holds every sub-case of the claim's rows (CLAIM_ROWS), each case names a row of the claim and a
    verdict that row allows, and the list expectations the row text names are present."""
    claim = CLAIM_ROWS[cid]
    names = [r["name"] for r in rows]
    assert len(names) == len(set(names)), ("duplicate case names", names)
    for r in rows:
        assert r["row"] in claim, (r["name"], "names no row of", cid)
        assert any(case_matches(r, pair) for pair in claim[r["row"]]), (r["name"], "a verdict its row does not say")
    for row, pairs in claim.items():
        free = [r for r in rows if r["row"] == row]
        for pair in pairs:
            hit = next((r for r in free if case_matches(r, pair)), None)
            assert hit is not None, (cid, row, pair, "no fixture case")
            free.remove(hit)
    by_row = {}
    for r in rows:
        by_row.setdefault(r["row"], []).append(r)
    if cid == "C-TRUTH-15":
        for r in rows:  # every list a row names sits whole; only the version-1 row 15b has no `added`
            if "handoff_changed" in r["expect"]:
                need = {"edited", "missing"} | (set() if r["row"] == "15b" else {"added"})
                assert need <= set(r["expect"]["handoff_changed"]), (r["name"], "the lists its row names", need)
        (c15,) = by_row["15c"]
        assert c15["expect"]["handoff_changed"]["edited"] == ["fixtures/known-bad/C-ACME-01.json"], c15
        both = [r for r in by_row["15b"] if "handoff_changed" in r["expect"]["findings"]]
        assert len(both) == 1 and both[0]["expect"]["handoff_changed"] == {"edited": [TESTS], "missing": []}, (
            "15b: unlocked and changed in one run, the test file named", both)
        order = [next(iter(s)) for s in both[0]["setup"]]  # the edit comes after the rewrite, or the rewrite pins it
        assert order.index("handoff") < order.index("append") and both[0]["setup"][order.index("handoff")] == {
            "handoff": {"fixtures": False}}, ("15b: the version-1 handoff first, the edit after it", order)
        kinds = set()
        for r in by_row["15e"]:
            for st in r["setup"]:
                if st.get("write") == HANDOFF:
                    kinds.add("not json" if not parses_as_json(st["text"]) else "json")
                if "remove" in st and st["remove"] == HANDOFF:
                    kinds.add("no file")
                for k, v in st.get("handoff_json", {}).get("set", {}).items():
                    kinds.add((k, json.dumps(v)))
        assert kinds == {"not json", "no file", ("version", "3"), ("test_files", "[]")}, (
            "15e: a handoff that is no JSON, no file, and two that parse but check_handoff refuses", kinds)
        (c15n,) = by_row["15n"]
        assert c15n["setup"] == [{"handoff_json": {"set": {"claims_map": None}}}], (
            "15n: the locked handoff with its claims_map pin removed", c15n["setup"])
        assert c15n["expect"] == {"exit": 1, "findings": ["handoff_changed"], "exact": True,
                                  "also": ["handoff_paths"]}, c15n["expect"]
        (c15j,) = by_row["15j"]
        assert c15j["expect"]["handoff_changed"] == {"edited": [], "missing": [KB[0]], "added": []}, "15j: missing"
        (c15k,) = by_row["15k"]
        assert c15k["expect"]["handoff_changed"] == {"edited": [MAP], "missing": [], "added": []}, "15k: the map"
        (c15l,) = by_row["15l"]
        assert c15l.get("map") not in (None, MAP), "15l: --map names another file than the handoff's claims_map.path"
        assert any(s.get("remap") for s in by_row["15m"][0]["setup"]), "15m: the map is rebuilt over a second test file"
        pairs = {tuple(r["expect"]["names"]["authored_by_mismatch"]) for r in by_row["15h"] if r["expect"]["exit"] == 1}
        assert pairs == {("model-t", "model-x"), ("model-c", "model-x"), ("model-r", "model-x")}, (
            "15h names both values, for each of the three authors", pairs)
        passes = [r for r in by_row["15h"] if r["expect"]["exit"] == 0]
        facts_side = {k for r in passes for s in r["setup"] for k, v in s.get("facts_models", {}).items()
                      if v != v.strip()}
        handoff_side = {k for r in passes for s in r["setup"] if "handoff" in s
                        for k, v in s["handoff"].get("authored_by", {}).items() if v != v.strip()}
        assert {"tests", "review"} <= facts_side and {"claims", "review"} <= handoff_side, (
            "15h: blanks around the names, on the facts' side and on the handoff's side", facts_side, handoff_side)
        zeros = [r for r in by_row["15g"] if r["expect"]["exit"] == 0]
        commands = [r.get("test_command", CMD) for r in zeros]
        assert any(c != c.lstrip() for c in commands), "15g: blanks before the flag"
        assert any(c != c.rstrip() for c in commands), "15g: blanks after the flag"
        assert any(s["handoff"].get("test_command", "").strip() != s["handoff"].get("test_command", "")
                   for r in zeros for s in r["setup"] if "handoff" in s), "15g: blanks around the handoff's own command"
    if cid == "C-TRUTH-16":
        assert any("tests/test_acme.py::test_C_ACME_01_more" in r["expect"].get("only_in_run", {}).get("set", [])
                   for r in by_row["16a"]), "16a: its id in only_in_run"
        assert any("tests/test_acme.py::test_C_ACME_02_known_bad_reads_red"
                   in r["expect"].get("only_in_handoff", {}).get("set", []) for r in by_row["16b"]), "16b"
        for row, side, count in (("16e", "only_in_run", 60), ("16f", "only_in_run", 50), ("16g", "only_in_run", 51),
                                 ("16h", "only_in_handoff", 60)):
            (r,) = by_row[row]
            assert len(pool_of(r["expect"][side])) == count, (row, side, "holds", count, "ids")


ROWS_15 = lane_doc("C-TRUTH-15")["rows"]
ROWS_16 = lane_doc("C-TRUTH-16")["rows"]
DOC_35 = lane_doc("C-TRUTH-35")
DOC_36 = lane_doc("C-TRUTH-36")


# ---- small helpers --------------------------------------------------------------------------------------------
def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def mk(path):
    os.makedirs(path, exist_ok=True)
    return path


def text_of(p):
    return p.decode("utf-8", "replace") if isinstance(p, bytes) else p


def canonical(obj):
    """Claims 0.1 canonical bytes."""
    return (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode("utf-8")


def strings_in(v):
    """Every string inside a JSON value, dict keys included."""
    if isinstance(v, str):
        return [v]
    if isinstance(v, dict):
        return [s for k, x in v.items() for s in [k] + strings_in(x)]
    if isinstance(v, list):
        return [s for x in v for s in strings_in(x)]
    return []


def empty(v):
    return v is None or v is False or (isinstance(v, (str, list, dict)) and len(v) == 0)


# ---- G, the clean repo of claims 0.2, built here from its words -------------------------------------------------
SPEC = "docs/specs/acme-spec.md"
CLAIMS = "docs/specs/acme-claims.md"
MAP = "docs/specs/acme-claims-map.json"
FACTS = "docs/specs/acme-review-facts.json"
HANDOFF = "docs/specs/acme-handoff.json"
TESTS = "tests/test_acme.py"
FIXDIR = "fixtures/known-bad"
KB = ("fixtures/known-bad/C-ACME-01.json", "fixtures/known-bad/C-ACME-02.json")
CMD = "python3 -m pytest -q tests/test_acme.py"
IDS = ["tests/test_acme.py::test_C_ACME_01_known_bad_reads_red",
       "tests/test_acme.py::test_C_ACME_02_known_bad_reads_red"]
AUTHORED = {"claims": "model-c", "tests": "model-t", "review": "model-r"}
MODELS = {"claims": "model-c", "tests": "model-t", "review": "model-r", "recheck": "model-k", "equivalents": "model-j"}
SPEC_TEXT = ("# Acme spec\n\n#### R-ACME-01 · a\nThe first requirement.\n\n"
             "#### R-ACME-02 · b\nThe second requirement.\n")
CLAIMS_TEXT = ("# Acme claims\n\n> source: acme-spec.md sha256:{digest}\n\n"
               "#### C-ACME-01 · a\nCovers: R-ACME-01\n\nThe first claim.\n\n"
               "#### C-ACME-02 · b\nCovers: R-ACME-02\n\nThe second claim.\n")
TEST_TEXT = '''import json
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


class G:
    """One case's world: G (claims 0.2) under `<base>/g`, plus an empty launch folder, a home, a fresh TMPDIR per
    run and a bin folder whose `python3` is this interpreter (the one that runs pytest)."""

    def __init__(self, base_dir):
        self.base = mk(str(base_dir))
        self.root = os.path.join(self.base, "g")
        self.cwd = mk(os.path.join(self.base, "cwd"))
        self.home = mk(os.path.join(self.base, "home"))
        self.bin = mk(os.path.join(self.base, "bin"))
        self.hooks = mk(os.path.join(self.base, "no-hooks"))
        os.symlink(PY, os.path.join(self.bin, "python3"))
        self._n = 0
        self.build()

    # -- processes --
    def env(self):
        return {"PATH": self.bin + os.pathsep + os.environ.get("PATH", "/usr/bin:/bin"), "HOME": self.home,
                "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}

    def git(self, *args, cwd=None, ok=True):
        p = subprocess.run(["git"] + list(args), cwd=cwd or self.root, env=self.env(), capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=TIMEOUT)
        if ok:
            assert p.returncode == 0, ("git", args, text_of(p.stderr)[-400:])
        return p

    def run(self, argv, cwd=None):
        p = subprocess.run(argv, cwd=cwd or self.cwd, env=self.env(), capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=TIMEOUT)
        return p

    # -- files --
    def path(self, rel):
        return os.path.join(self.root, rel)

    def write(self, rel, data):
        full = self.path(rel)
        mk(os.path.dirname(full))
        with open(full, "wb") as f:
            f.write(data.encode("utf-8") if isinstance(data, str) else data)
        return sha_bytes(data.encode("utf-8") if isinstance(data, str) else data)

    def read(self, rel):
        with open(self.path(rel), "rb") as f:
            return f.read()

    def sha(self, rel):
        return sha_bytes(self.read(rel))

    def commit(self, message):
        self.git("add", "-A", "--", ".", ":(exclude).truth")
        self.git("commit", "-q", "-m", message)

    # -- the parts of G --
    def facts_obj(self, models=None):
        return {"schema": "truth-review-facts/1", "slug": "acme", "models": dict(models or MODELS),
                "independence_ok": True,
                "recheck": {"changed": False, "entries": 0, "contradicts": [], "invented": [], "toothless": []},
                "equivalents": {"checked": 0, "survivors": [], "judged": [], "details": {}},
                "bound": {"claims": self.sha(CLAIMS), "tests": {TESTS: self.sha(TESTS)},
                          "fixtures": {k: self.sha(k) for k in KB}},
                "carried": {"contradicts": [], "toothless": [], "survivors": [], "details": {}}}

    def write_handoff(self, claims_path=CLAIMS, extra_test_files=(), fixtures=True, test_command=CMD, ghost_ids=0,
                      authored_by=None):
        """The handoff of G, as write_handoff writes it: `ghost_ids` more ids (passing, in no test file) go into
        test_ids; `test_command` and `authored_by` default to G's own."""
        ids = IDS + [f"{TESTS}::test_ghost[{n}]" for n in range(ghost_ids)]
        argv = [PY, "-I", WRITE_HANDOFF, "--root", self.root, "--slug", "acme", "--claims-path", claims_path,
                "--claims-commit", self.head, "--test-command", test_command, "--test-file", TESTS]
        for t in extra_test_files:
            argv += ["--test-file", t]
        for i in ids:
            argv += ["--test-id", i]
        for i in IDS:
            argv += ["--failing", i]
        argv += ["--authored-by", json.dumps(authored_by or AUTHORED), "--claims-map", MAP]
        if fixtures:
            argv += ["--fixtures", FIXDIR]
        argv += ["--expect-count", str(len(ids)), "--out", self.path(HANDOFF)]
        p = self.run(argv)
        assert p.returncode == 0, ("write_handoff refused G's handoff", text_of(p.stderr)[-400:])

    def make_map(self, tests):
        """The claims map of G, written by the pinned claims_check over `tests` (a test file or folder)."""
        p = self.run([PY, "-I", CLAIMS_CHECK, "--root", self.root, "--claims", self.path(CLAIMS), "--tests", tests,
                      "--fixtures", self.path(FIXDIR), "--map-out", self.path(MAP)])
        assert p.returncode == 0, ("claims_check on G", text_of(p.stdout)[-600:])

    def build(self):
        above = subprocess.run(["git", "-C", self.base, "rev-parse", "--is-inside-work-tree"], env=self.env(),
                               capture_output=True, stdin=subprocess.DEVNULL, timeout=TIMEOUT)
        assert above.returncode != 0, "claims 0.2: G must sit in a temp folder outside any repo"
        mk(self.root)
        self.git("init", "-q")
        self.git("config", "user.name", "Acme Tester")
        self.git("config", "user.email", "tester@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.hooksPath", self.hooks)
        spec_digest = self.write(SPEC, SPEC_TEXT)
        self.write(CLAIMS, CLAIMS_TEXT.format(digest=spec_digest))
        self.write(TESTS, TEST_TEXT)
        for k in KB:
            self.write(k, FIXTURE_TEXT)
        self.make_map(self.path(TESTS))
        self.write(FACTS, canonical(self.facts_obj()))
        self.commit("acme: spec, claims, tests, fixtures, map and facts")
        self.head = text_of(self.git("rev-parse", "HEAD").stdout).strip()
        self.write_handoff()
        p = self.run([PY, "-I", LEDGER, "--repo", self.root, "init"])
        assert p.returncode == 0, ("ledger.py init", text_of(p.stdout)[-300:])
        self.commit("acme: handoff")

    # -- the change x of a row (claims 0.2 "G+x") --
    def apply(self, step):
        if "replace" in step:
            data = self.read(step["replace"]).decode("utf-8")
            assert data.count(step["old"]) == 1, (step, data)
            self.write(step["replace"], data.replace(step["old"], step["new"]))
        elif "append" in step:
            self.write(step["append"], self.read(step["append"]).decode("utf-8") + step["text"])
        elif "write" in step:
            self.write(step["write"], step["text"])
        elif "copy" in step:
            self.write(step["to"], self.read(step["copy"]))
        elif "remove" in step:
            full = self.path(step["remove"])
            if os.path.isdir(full) and not os.path.islink(full):
                shutil.rmtree(full)
            else:
                os.remove(full)
        elif "commit" in step:
            self.commit(step["commit"])
        elif "handoff" in step:
            h = step["handoff"]
            self.write_handoff(claims_path=h.get("claims_path", CLAIMS), extra_test_files=h.get("extra_test_files", ()),
                               fixtures=h.get("fixtures", True), test_command=h.get("test_command", CMD),
                               ghost_ids=h.get("ghost_ids", 0), authored_by=h.get("authored_by"))
        elif "handoff_json" in step:  # the handoff edited by hand: {set: {key: value}, delete: [key]}, same layout
            doc = json.loads(self.read(HANDOFF).decode("utf-8"))
            doc.update(step["handoff_json"].get("set", {}))
            for k in step["handoff_json"].get("delete", ()):
                del doc[k]
            self.write(HANDOFF, json.dumps(doc, indent=2) + "\n")
        elif "remap" in step:  # the map again, over every test file under tests/
            self.make_map(self.path("tests"))
        elif "facts_models" in step:
            models = dict(MODELS)
            models.update(step["facts_models"])
            self.write(FACTS, canonical(self.facts_obj(models)))
        else:
            raise AssertionError(f"unknown setup verb: {step}")

    # -- IL(handoff) of claims 0.1, from the bytes this test wrote --
    def input_list(self):
        with open(self.path(MAP), encoding="utf-8") as f:
            m = json.load(f)
        names = {SPEC, CLAIMS, MAP, FACTS, HANDOFF}
        for c in m["claims"].values():
            names.update(c["tests"])
        for d, _dirs, files in os.walk(self.path(FIXDIR)):
            for n in files:
                full = os.path.join(d, n)
                if os.path.isfile(full) and not os.path.islink(full):
                    names.add(os.path.relpath(full, self.root).replace(os.sep, "/"))
        return sorted(names)

    # -- TG --
    def handoff_argv(self, test_command=CMD, with_input=False, map_path=MAP):
        argv = ["handoff", "--root", self.root, "--handoff", HANDOFF, "--facts", FACTS, "--map", map_path,
                "--claims", CLAIMS, "--test-command", test_command]
        if with_input:
            argv += ["--spec", SPEC]
            for n in self.input_list():
                argv += ["--input", n]
        return argv

    def tg(self, argv, script=None):
        """E1 + E3 source: TG as its own `python3 -I` process from an empty folder, a fresh TMPDIR per run."""
        self._n += 1
        env = self.env()
        env["TMPDIR"] = mk(os.path.join(self.base, f"tmp{self._n}"))
        return subprocess.run([PY, "-I", script or TG] + list(argv), cwd=self.cwd, env=env, capture_output=True,
                              stdin=subprocess.DEVNULL, timeout=TIMEOUT)


def answer(proc, phase, script=None):
    """Claims 0.1 and R-TRUTH-01's contract for one TG run: the whole stdout is one JSON object with ok, exit and phase;
    exit = the process exit, in {0, 1, 2}; ok = (exit == 0); exit 2 exactly when `error` reads `<token>: `."""
    out, err = text_of(proc.stdout), text_of(proc.stderr)
    try:
        obj = json.loads(out)
    except ValueError:
        obj = None
    built = os.path.isfile(script or TG)
    assert isinstance(obj, dict), ("no answer: the whole stdout is not one JSON object", "exit", proc.returncode,
                                   "truth_gate.py " + ("present" if built else "missing (not built yet)"),
                                   out[:300], err[-300:])
    for k in ("ok", "exit", "phase"):
        assert k in obj, ("the answer lacks", k, obj)
    assert obj["phase"] == phase, (obj["phase"], phase)
    assert type(obj["exit"]) is int and obj["exit"] in (0, 1, 2), obj["exit"]
    assert obj["exit"] == proc.returncode, ("answer exit", obj["exit"], "process exit", proc.returncode)
    assert obj["ok"] is (obj["exit"] == 0), obj
    has_error = isinstance(obj.get("error"), str) and bool(ERROR_RX.match(obj["error"]))
    assert has_error is (obj["exit"] == 2), ("exit 2 <=> error `<token>: detail`", obj)
    return obj


def finding_set(obj):
    f = obj["findings"]
    assert isinstance(f, dict), ("findings is no object", f)
    return {k for k, v in f.items() if not empty(v)}


def id_lists(obj):
    """(only_in_handoff, only_in_run) of an `ids_differ` finding: held in the finding itself, or beside `findings`
    in the answer (the claim fixes the lists, not where they sit); never a default."""
    v = obj["findings"]["ids_differ"]
    if isinstance(v, dict) and "only_in_handoff" in v and "only_in_run" in v:
        a, b = v["only_in_handoff"], v["only_in_run"]
    else:
        assert "only_in_handoff" in obj and "only_in_run" in obj, ("ids_differ without its two lists", obj)
        a, b = obj["only_in_handoff"], obj["only_in_run"]
    assert isinstance(a, list) and isinstance(b, list), (a, b)
    assert all(isinstance(x, str) for x in a + b), (a, b)
    return a, b


CUT = 50  # R-TRUTH-05 (d): a list of ids holds its first 50, then one marker for the rest


def pool_of(want):
    """The ids a list expectation draws from: `pool` as written, or `pool_range` = [format, count]."""
    if "pool_range" in want:
        fmt, n = want["pool_range"]
        return [fmt.format(i) for i in range(n)]
    return list(want["pool"])


def check_list(got, want, label):
    """One id list of `ids_differ`: each id once; `set` = this set; `pool` or `pool_range` = every id of the pool when
    it holds at most 50, else exactly its first 50 (in collection order or in sorted order: the spec fixes neither,
    and a nondeterministic order fails both) and the marker `…[+K]` for the K cut."""
    assert len(got) == len(set(got)), (label, "an id listed twice", got[:5])
    if "set" in want:
        assert set(got) == set(want["set"]), (label, got, want["set"])
    if "pool" in want or "pool_range" in want:
        pool = pool_of(want)
        if len(pool) > CUT:
            assert len(got) == CUT + 1, (label, "items", len(got), got[-3:])
            assert got[-1] == f"{MARK}[+{len(pool) - CUT}]", (label, "marker", got[-1])
            assert got[:CUT] in (pool[:CUT], sorted(pool)[:CUT]), (label, "the first ids", got[:5])
        else:
            assert sorted(got) == sorted(pool), (label, "at most 50 ids: all of them, no marker", len(got), got[-2:])


def check_answer(obj, exp, label):
    """One row's required result (any other result is the violation)."""
    assert obj["exit"] == exp["exit"], (label, "exit", obj["exit"], "want", exp["exit"], obj)
    if exp["exit"] == 2:
        token = obj["error"].split(": ", 1)[0]
        if exp.get("error_token") is not None:
            assert token == exp["error_token"], (label, obj["error"])
        return
    if exp["exit"] == 0:
        if "findings" in obj:  # optional on a pass; when present it holds no finding (an empty object or list)
            f = obj["findings"]
            assert isinstance(f, (dict, list)) and not [v for v in (f.values() if isinstance(f, dict) else f)
                                                        if not empty(v)], (label, "exit 0 only with no finding", obj)
        return
    assert "findings" in obj, (label, "exit 1 without findings", obj)
    got, want = finding_set(obj), set(exp["findings"])
    assert want <= got, (label, "missing findings", sorted(want - got), obj["findings"])
    if exp.get("exact"):  # `also`: findings the row allows beside the ones it names
        other = got - want - set(exp.get("also", ()))
        assert not other, (label, "other findings", sorted(other), obj["findings"])
    if "handoff_changed" in exp:
        hc = obj["findings"]["handoff_changed"]
        assert isinstance(hc, dict), (label, "handoff_changed holds no edited/missing/added", hc)
        for k, names in exp["handoff_changed"].items():  # each list the row names (a version-1 check has no `added`)
            assert k in hc and isinstance(hc[k], list), (label, "handoff_changed lacks", k, hc)
            assert sorted(hc[k]) == sorted(names), (label, k, hc[k])
    for token, names in exp.get("names", {}).items():
        held = set(strings_in(obj["findings"][token]))
        for n in names:
            assert n in held, (label, token, "does not name", n, obj["findings"][token])
    if "only_in_run" in exp or "only_in_handoff" in exp:
        a, b = id_lists(obj)
        if "only_in_handoff" in exp:
            check_list(a, exp["only_in_handoff"], label + " only_in_handoff")
        if "only_in_run" in exp:
            check_list(b, exp["only_in_run"], label + " only_in_run")


def run_row(row, tmp_path):
    g = G(tmp_path / "case")
    for step in row["setup"]:
        g.apply(step)
    proc = g.tg(g.handoff_argv(test_command=row.get("test_command", CMD), with_input=row.get("with_input", False),
                               map_path=row.get("map", MAP)))
    obj = answer(proc, "handoff")
    check_answer(obj, row["expect"], row["name"])
    return g, obj


# ===============================================================================================================
# C-TRUTH-15 · Handoff gate: version 2, untouched locks, the gate's paths, command and authors
# ===============================================================================================================
@pytest.mark.parametrize("row", ROWS_15, ids=row_ids)
def test_C_TRUTH_15_handoff_gate_row(row, tmp_path):
    """@claim C-TRUTH-15 · rows 15a to 15n (B_f: fixtures/known-bad/C-TRUTH-15.handoff.json). `handoff --root R
    --handoff H --facts P --map M --claims C --test-command CMD [--input ...]` on G with the row's change: G, its
    input-list form and the blank/strip twins exit 0 with no finding; a version-1 handoff is handoff_unlocked, and
    with a locked file edited as well also handoff_changed; an edited, removed or added locked file (test file,
    fixture, claims map) or a handoff whose claims_map pin is gone is handoff_changed (the lists check_handoff gave
    in edited, missing and added); a handoff check_handoff refuses (no JSON, no file, version 3, no test files) is
    exit 2 check_handoff_failed; claims_path, --map or the test-file set (either direction) off the gate's flags is
    handoff_paths; another command is test_command_mismatch; an author off the facts' models is
    authored_by_mismatch naming both; 15i collects all three in one run. Each answer is the whole stdout as one
    JSON object whose exit is the process exit, holding exactly the findings its row names (15n allows
    handoff_paths beside handoff_changed). The fixture must hold the claim's whole row list first (CLAIM_ROWS).
    today: RED (truth_gate.py is missing: no answer)."""
    assert_fixture_holds_the_claim_rows("C-TRUTH-15", ROWS_15)
    run_row(row, tmp_path)


# ===============================================================================================================
# C-TRUTH-16 · Handoff gate: the ids are measured again, fresh, and only compared
# ===============================================================================================================
@pytest.mark.parametrize("row", ROWS_16, ids=row_ids)
def test_C_TRUTH_16_handoff_ids_measured_again(row, tmp_path):
    """@claim C-TRUTH-16 · rows 16a to 16k (B_f: fixtures/known-bad/C-TRUTH-16.handoff.json). The handoff gate
    measures collected and failing ids again in a fresh scratch copy with --test-command and compares them with
    test_ids and baseline.failing: a new failing id is ids_differ with it only in the run, a fixture made passing (the
    handoff unchanged) is ids_differ with its id only in the handoff, each beside handoff_changed when the change is
    a committed one; `node x` and a root without .git are exit 2 unsupported_runner and not_a_repo; a syntax error is
    the finding collect_failed; 60, 50 and 51 more ids and 60 ghost ids in the handoff pin the cut of each list at 50
    ids and the marker for the K cut; a command that selects no test is no_tests_collected; a run that exits 3 is
    run_failed; 16k a committed pytest.ini with `addopts = -q` hides every id from the collect (exit 0) and the
    handoff lists none: no_tests_collected alone, exit 1, so the finding decides the exit by itself.
    today: RED (truth_gate.py is missing: no answer)."""
    assert_fixture_holds_the_claim_rows("C-TRUTH-16", ROWS_16)
    run_row(row, tmp_path)


# ===============================================================================================================
# C-TRUTH-35 · The three tools keep their bytes; the plugin stays agnostic
# ===============================================================================================================
PIN_RX = re.compile(r"^> source: (\S+) sha256:([0-9a-f]{64})\s*$")


def pin_lines(doc_path):
    """[(pinned path, digest)] of the claims doc's `> source:` lines, in order (R17: the pins sit in that doc)."""
    with open(doc_path, encoding="utf-8") as f:
        return [(m.group(1), m.group(2)) for m in (PIN_RX.match(line.rstrip("\n")) for line in f) if m]


def header_pins(doc_path):
    """{basename: (pinned path, digest)} of those lines."""
    pins = {}
    for path, digest in pin_lines(doc_path):
        pins.setdefault(os.path.basename(path), (path, digest))
    return pins


def pinned_tree(dest):
    """B_f for 35a: a scratch copy of the claims doc and of every file it pins, at their layout under `dest` (the
    copies may change; the real tools never do). Returns the copy of the doc."""
    src_doc = os.path.join(PLUGIN, DOC_35["pin_doc"])
    doc_copy = os.path.join(dest, DOC_35["pin_doc"])
    mk(os.path.dirname(doc_copy))
    shutil.copy2(src_doc, doc_copy)
    for rel, _digest in pin_lines(src_doc):
        src_file = os.path.normpath(os.path.join(os.path.dirname(src_doc), rel))
        dst_file = os.path.normpath(os.path.join(os.path.dirname(doc_copy), rel))
        assert os.path.commonpath([dest, dst_file]) == dest, ("a pin that leaves the plugin tree", rel)
        mk(os.path.dirname(dst_file))
        shutil.copy2(src_file, dst_file)
    return doc_copy


def retag_pin(doc_path, name, digest):
    """The circular edit: rewrite the digest of `name`'s `> source:` line in a claims doc copy."""
    with open(doc_path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    hit = 0
    for n, line in enumerate(lines):
        m = PIN_RX.match(line)
        if m and os.path.basename(m.group(1)) == name:
            lines[n] = line.replace(m.group(2), digest)
            hit += 1
    assert hit == 1, ("one pin line per tool", name, hit)
    with open(doc_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def digest_state(doc, root):
    """(names off the pins of the claims doc `doc`, names off the digests the locked fixture holds) for the three
    tools as they sit under `root`: the two oracles of 35a that need no process."""
    pins = header_pins(doc)
    off_pins, off_fixture = set(), set()
    for tool in DOC_35["tools"]:
        name = os.path.basename(tool)
        have = base.sha256_path(os.path.join(root, tool))
        if have != pins[name][1]:
            off_pins.add(name)
        if have != DOC_35["digests"][name]:
            off_fixture.add(name)
    return off_pins, off_fixture


def drift_state(doc, root, scratch):
    """{tool name: problem} of the `source_drift` entries claims_check reports over the claims doc `doc` (root `root`,
    an empty tests folder `scratch`) that name one of the three tools: the third oracle of 35a."""
    names = {os.path.basename(t) for t in DOC_35["tools"]}
    empty_tests = mk(scratch)
    p = subprocess.run([PY, "-I", CLAIMS_CHECK, "--root", root, "--claims", doc, "--tests", empty_tests,
                        "--no-fixtures", "--id-pattern", "C-TRUTH-[0-9]+"], cwd=empty_tests, capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=TIMEOUT)
    assert p.returncode in (0, 1), ("claims_check over the claims doc", p.returncode, text_of(p.stdout)[-400:])
    drift = json.loads(text_of(p.stdout))["findings"]["source_drift"]
    return {os.path.basename(d["path"]): d["problem"] for d in drift if os.path.basename(d["path"]) in names}


def layout_copy(dest):
    """Claims 0.2 layout copy: TG's folder plus ../../truth-telling/scripts/claims_check.py and
    ../../execute/scripts/check_handoff.py, at the plugin layout under `dest`. Returns the copy's truth_gate.py."""
    scripts = mk(os.path.join(dest, "skills", "pipeline", "scripts"))
    for n in sorted(os.listdir(TG_DIR)):
        full = os.path.join(TG_DIR, n)
        if os.path.isfile(full) and not os.path.islink(full):
            shutil.copy2(full, os.path.join(scripts, n))
    for parts in (("truth-telling", "scripts", "claims_check.py"), ("execute", "scripts", "check_handoff.py")):
        dst = os.path.join(dest, "skills", *parts)
        mk(os.path.dirname(dst))
        shutil.copy2(os.path.normpath(os.path.join(TG_DIR, "..", "..", *parts)), dst)
    return os.path.join(scripts, "truth_gate.py")


def sub_argv(g, sub):
    if sub == "claim":
        return ["claim", "--root", g.root, "--spec", SPEC, "--claims", CLAIMS]
    return g.handoff_argv()


def garbage_tool_pair(tmp_path, case):
    """35c: in one layout copy, the checker `case` names exits 0 on G beside the real tool, then exit 2 beside a tool
    that prints garbage (the token the case names, when it names one)."""
    g = G(tmp_path / "g35")
    script = layout_copy(os.path.join(str(tmp_path), "layout"))
    real = answer(g.tg(sub_argv(g, case["sub"]), script=script), case["sub"], script=script)
    assert real["exit"] == 0, (case["name"], "beside the real tool G must pass", real)
    tool = os.path.join(str(tmp_path), "layout", case["tool"])
    with open(tool, "w", encoding="utf-8") as f:
        f.write(case["text"])
    bad = answer(g.tg(sub_argv(g, case["sub"]), script=script), case["sub"], script=script)
    assert bad["exit"] == 2, (case["name"], "a garbage tool beside the gate must be exit 2", bad)
    if case["error_token"] is not None:
        assert bad["error"].split(": ", 1)[0] == case["error_token"], (case["name"], bad["error"])


def machine_path_rx():
    """R-TRUTH-14's absolute machine path as claim 35 reads it: a slash, one of the fixture's roots (fragments, so no
    file of the tree holds a path itself) and a slash, with no word character, dot, tilde or hyphen before the first."""
    roots = "|".join(re.escape(r) for r in DOC_35["machine_paths"]["roots"])
    return re.compile(r"(?<![A-Za-z0-9_.~-])/(?:" + roots + r")/")


def machine_path_scan(root):
    """([(file, line)] holding an absolute machine path, [every file scanned]) over the text files under `root`, by a
    walker of this test's own that keeps the agnostic check's rules (skips .git, __pycache__, node_modules, symlinks and
    files with a NUL in the first 8192 bytes), so the scan never leans on the tool it sits beside."""
    rx = machine_path_rx()
    hits, scanned = [], []
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in (".git", "__pycache__", "node_modules"))
        for fn in sorted(files):
            p = os.path.join(d, fn)
            if os.path.islink(p) or not os.path.isfile(p):
                continue
            with open(p, "rb") as f:
                raw = f.read()
            if b"\0" in raw[:8192]:
                continue
            rel = os.path.relpath(p, root).replace(os.sep, "/")
            scanned.append(rel)
            hits += [(rel, n) for n, line in enumerate(raw.decode("utf-8", "replace").split("\n"), 1)
                     if rx.search(line)]
    return hits, scanned


def machine_path_selfcheck(scratch):
    """B_f of the machine-path scan: in a scratch tree, a file per root holding a path of that root is a hit (line 1);
    the fixture's lookalikes, and a path inside a __pycache__ folder, a binary file or a symlink, are not."""
    cfg = DOC_35["machine_paths"]
    tree = mk(os.path.join(scratch, "tree"))
    bad = {f"bad{n}.txt": "cd /" + r + "/someone/work\n" for n, r in enumerate(cfg["roots"])}
    for name, text in bad.items():
        with open(os.path.join(tree, name), "w", encoding="utf-8") as f:
            f.write(text)
    with open(os.path.join(tree, "lookalikes.txt"), "w", encoding="utf-8") as f:
        f.write("".join(c.replace("{r}", r) + "\n" for c in cfg["controls"] for r in cfg["roots"]))
    with open(os.path.join(mk(os.path.join(tree, "__pycache__")), "cached.txt"), "w", encoding="utf-8") as f:
        f.write(bad["bad0.txt"])
    with open(os.path.join(tree, "binary.dat"), "wb") as f:
        f.write(b"\0" + bad["bad0.txt"].encode("utf-8"))
    os.symlink(os.path.join(tree, "bad0.txt"), os.path.join(tree, "link.txt"))
    hits, scanned = machine_path_scan(tree)
    assert sorted(hits) == sorted((name, 1) for name in bad), ("B_f: one hit per root, none in a lookalike", hits)
    assert sorted(scanned) == sorted(list(bad) + ["lookalikes.txt"]), ("the scan's own skip rules", scanned)


def test_C_TRUTH_35_a_three_tools_hash_to_the_pins_and_claim_reads_the_tool_beside_it(tmp_path):
    """@claim C-TRUTH-35 · 35a, paired with 35c. claims_check.py, write_handoff.py and check_handoff.py hash to the
    claims doc's own header pins (computed here), to the digests this claim's fixture holds (a second oracle: a tool
    edited together with its pin still reads red), and claims_check over that doc reports no source_drift naming
    them. B_f: in a scratch copy of the doc and its pinned files, one byte added to a tool reads changed by all three
    oracles (claims_check names exactly that tool, problem `changed`), and the same byte with the pin rewritten to
    match is caught by the fixture's digest alone. Then the claim checker in a layout copy exits 0 beside the real
    claims_check and exit 2 claims_check_failed beside one that prints `oops` (35c). today: RED (the pins hold, so
    35a alone is green; the 35c half needs truth_gate.py)."""
    doc = os.path.join(PLUGIN, DOC_35["pin_doc"])
    pins = header_pins(doc)
    for tool in DOC_35["tools"]:
        name = os.path.basename(tool)
        assert name in pins, ("the claims doc pins no", name)
        rel, digest = pins[name]
        full = os.path.normpath(os.path.join(os.path.dirname(doc), rel))
        assert full == os.path.normpath(os.path.join(PLUGIN, tool)), ("the pin names another file", rel)
        assert DOC_35["digests"][name] == digest, ("the fixture's digest differs from the doc's pin", tool)
    assert digest_state(doc, PLUGIN) == (set(), set()), ("a tool changed since the claims doc pinned it",
                                                         digest_state(doc, PLUGIN))
    real = drift_state(doc, PLUGIN, str(tmp_path / "tests-real"))
    assert not real, ("source_drift names a tool this slice must keep byte for byte", real)
    for tool in DOC_35["tools"]:
        name = os.path.basename(tool)
        dest = os.path.normpath(str(tmp_path / ("bf-" + name)))
        doc_copy = pinned_tree(dest)
        copy = os.path.join(dest, tool)
        with open(copy, "ab") as f:
            f.write(DOC_35["one_byte"].encode("utf-8"))
        assert digest_state(doc_copy, dest) == ({name}, {name}), ("B_f: a copy with one byte added must read changed",
                                                                  name)
        assert drift_state(doc_copy, dest, str(tmp_path / ("tests-" + name))) == {name: "changed"}, (
            "B_f: claims_check must name exactly the changed tool", name)
        retag_pin(doc_copy, name, base.sha256_path(copy))
        assert digest_state(doc_copy, dest) == (set(), {name}), (
            "a tool edited together with its pin: only the fixture's digest says NO", name)
    (claim_case,) = [c for c in DOC_35["garbage_tools"] if c["sub"] == "claim"]
    garbage_tool_pair(tmp_path, claim_case)


def test_C_TRUTH_35_b_agnostic_check_exits_0_and_scans_the_built_script(tmp_path):
    """@claim C-TRUTH-35 · 35b. From the plugin root, `python3 -I skills/pipeline/scripts/agnostic_check.py --root .
    --deny ~/.config/truth-loop/agnostic-deny.txt` exits 0 with no hit (a missing deny list exits 2 and reads red,
    never a skip); and the built truth_gate.py is one of the text files it scans: a probe deny list outside the tree
    naming `import` hits it. And no text file under the plugin root holds an absolute machine path (R-TRUTH-14; the
    scan has its own B_f, a scratch tree with a path per root) with truth_gate.py among the files scanned.
    today: RED (both scans are clean; truth_gate.py is not there to scan)."""
    deny = os.path.expanduser(DOC_35["deny_list"])
    p = subprocess.run([PY, "-I", AGNOSTIC, "--root", ".", "--deny", deny], cwd=PLUGIN, capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=TIMEOUT)
    rep = json.loads(text_of(p.stdout)) if text_of(p.stdout).strip().startswith("{") else None
    # a failure shows the file and line of a hit and the error text, never the owner's entry or the line's text; the
    # assert names one plain bool, so pytest's own "where" lines cannot print the process (and its stdout) either
    clean = p.returncode == 0 and rep is not None and rep["ok"] is True and rep["hits"] == []
    shown = text_of(p.stdout)[-300:] if rep is None else {
        "error": rep.get("error"), "hits": [(h.get("file"), h.get("line")) for h in rep.get("hits", [])][:10]}
    assert clean, ("the agnostic check must exit 0 (exit 2 = no deny list, nothing checked)", p.returncode, shown)
    probe = os.path.join(str(tmp_path), "probe-deny.txt")
    with open(probe, "w", encoding="utf-8") as f:
        f.write(DOC_35["probe"]["entry"] + "\n")
    q = subprocess.run([PY, "-I", AGNOSTIC, "--root", ".", "--deny", probe], cwd=PLUGIN, capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=TIMEOUT)
    hits = json.loads(text_of(q.stdout))["hits"]
    files = {h["file"].replace(os.sep, "/") for h in hits}
    assert DOC_35["probe"]["built_file"] in files, ("the built script is not among the scanned text files",
                                                    DOC_35["probe"]["built_file"], q.returncode)
    machine_path_selfcheck(str(tmp_path / "machine-path"))
    path_hits, scanned = machine_path_scan(PLUGIN)
    assert DOC_35["probe"]["built_file"] in scanned, ("the built script is not among the files scanned for paths",
                                                      DOC_35["probe"]["built_file"])
    assert not path_hits, ("an absolute machine path in the plugin tree (R-TRUTH-14; file, line)", path_hits[:10])


@pytest.mark.parametrize("case", DOC_35["garbage_tools"], ids=row_ids)
def test_C_TRUTH_35_c_a_garbage_tool_beside_the_gate_is_exit_2(case, tmp_path):
    """@claim C-TRUTH-35 · 35c. The checkers run the tools beside their own real path and parse what they print: in
    a layout copy, the checker exits 0 on G beside the real tool, and exit 2 once that tool prints `oops` (claim:
    claims_check_failed; handoff: a tool that printed no usable JSON, R-TRUTH-01). today: RED (truth_gate.py is
    missing from the layout copy: no answer)."""
    garbage_tool_pair(tmp_path, case)


# ===============================================================================================================
# C-TRUTH-36 · After the retire commit: locked `--model` cases write rows, committed handoffs verify
# ===============================================================================================================
SAFE_BUILTINS = {"set": set, "frozenset": frozenset, "tuple": tuple, "list": list, "dict": dict, "sorted": sorted,
                 "range": range, "len": len, "str": str}


def module_assigns(tree):
    out = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            out[node.targets[0].id] = node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            out[node.target.id] = node.value
    return out


def ast_value(node, assigns, path, seen=()):
    """The value of one expression of a module, read by `ast`: the module-level names it uses are evaluated the same
    way first; nothing is imported and only a few pure builtins are reachable."""
    names = {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    scope = {}
    for name in sorted(names):
        if name in assigns and name not in seen:
            try:  # a comprehension variable may share a module-level name it never reads; skip what cannot evaluate
                scope[name] = ast_value(assigns[name], assigns, path, seen + (name,))
            except Exception:  # noqa: BLE001  the final eval below names any value it truly needs
                pass
    code = compile(ast.Expression(body=node), path, "eval")
    return eval(code, {"__builtins__": SAFE_BUILTINS, **scope})  # noqa: S307  a sibling test file's own literal


def claim_list_entry(path, key):
    """CLAIM_LIST[key] of a test module, read by ast."""
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read(), filename=path)
    assigns = module_assigns(tree)
    node = assigns.get("CLAIM_LIST")
    assert isinstance(node, ast.Dict), (path, "holds no CLAIM_LIST dict")
    for k, v in zip(node.keys, node.values):
        if k is None:
            continue
        try:
            kv = ast.literal_eval(k)
        except ValueError:
            continue
        if kv == key:
            val = ast_value(v, assigns, path)
            assert isinstance(val, (set, frozenset, list, tuple)), (key, type(val))
            return set(val)
    raise AssertionError(f"CLAIM_LIST of {path} holds no entry {key!r}")


def assert_retired():
    """The retire commit's own mark (R-TRUTH-14): the `checker --model` element left the ("4i", "usage") entry of
    CLAIM_LIST in the r4 test, read by ast."""
    cl = DOC_36["claim_list"]
    entry = claim_list_entry(os.path.join(PLUGIN, cl["file"]), tuple(cl["entry"]))
    assert cl["absent"] not in entry, ("the retire commit has not landed: CLAIM_LIST still lists", cl["absent"])
    return entry


def locked_case(spec_entry, case_id):
    with open(os.path.join(PLUGIN, spec_entry["file"]), encoding="utf-8") as f:
        doc = json.load(f)
    hits = [c for c in doc[spec_entry["list"]] if c.get(spec_entry["key"]) == case_id]
    assert len(hits) == 1, (spec_entry["file"], case_id, "exists once", len(hits))
    return hits[0]


def model_value(words):
    """The value after `--model` among the driver words (before the first `--`), or None."""
    words = words[:words.index("--")] if "--" in words else list(words)
    if words.count("--model") != 1:
        return None
    i = words.index("--model")
    return words[i + 1] if i + 1 < len(words) else None


def run_locked(site, case, expander):
    """One locked case run against GP exactly as its own test expands it. Returns (proc, the --model value)."""
    if expander == "r4_cli":
        values = r4.prepare(site, case)
        argv = r4.expand(case["argv"], values)
        return r4.run_line(site, argv), model_value(argv)
    assert expander == "refuse_input", expander
    case = site.expand(case)
    base.run_setup_and_pre_runs(site, case)
    cmd = site.driver_cmd(case["flags"], checker=case["checker"], inspection=case["inspection"],
                          omit=case.get("omit", ()), no_dashdash=case.get("no_dashdash", False))
    cwd = site.elsewhere if case.get("cwd") == "elsewhere" else site.cwd
    proc, _wall = site.run_driver(cmd, cwd=cwd, env=case.get("env") or {})
    return proc, model_value(case["flags"])


def log_rows(site):
    """E4: the gate rows of `ledger.py log`, another process, run on a copy of G taken now (LOG creates .truth/)."""
    copy = base.take_copy(site)
    return base.ledger_json(copy, ["log"], slug=None)["gate"]


def assert_twin_refuses(spec_entry, case_id, tmp_path, label):
    """A locked resume-only line that passes `--model` stays a refusal (R-TRUTH-14): exit 2, an empty stdout, no
    jsonl line and no row in `ledger.py log` (another process, on a copy)."""
    twin = locked_case(spec_entry, case_id)
    site = base.Site(tmp_path / label)
    before = base.jsonl_bytes(site.repo)
    proc, value = run_locked(site, twin, spec_entry["expander"])
    assert value is not None, (case_id, "passes no --model")
    assert proc.returncode == 2 and proc.stdout == b"", (case_id, "the resume-only line must stay a refusal",
                                                         proc.returncode, proc.stdout[:200])
    assert base.jsonl_bytes(site.repo) == before and base.gate_records(site.repo) == [], (case_id, "wrote a row")
    assert log_rows(site) == [], (case_id, "wrote a row")


@pytest.mark.parametrize("spec_entry", DOC_36["checker_cases"], ids=lambda c: c["id"])
def test_C_TRUTH_36_a_locked_model_case_writes_a_row_and_its_resume_only_twin_still_refuses(spec_entry, tmp_path):
    """@claim C-TRUTH-36 · 36a. Against the built GP, the argv of the locked checker-mode case (4i_checker_with_model
    of fixtures/known-bad/C-GATE-01.cli.json; s_checker_mode_with_model of
    fixtures/known-bad/C-GATE-01.refuse-input.json),
    expanded as its own test expands it, exits 0 or 1 and leaves one new row whose model is the value it passes (the
    jsonl record and `ledger.py log` in another process); its resume-only twin (4i_resume_only_with_model,
    r5_resume_only_with_model) still exits 2 with an empty stdout and no row. today: RED (GP refuses --model in checker
    mode with a usage refusal; the twin half holds)."""
    assert_twin_refuses(spec_entry, spec_entry["partner"], tmp_path, "twin")

    case = locked_case(spec_entry, spec_entry["id"])
    site = base.Site(tmp_path / "checker")
    n_before = len(base.gate_records(site.repo))
    proc, value = run_locked(site, case, spec_entry["expander"])
    assert value is not None and value.strip(), (spec_entry["id"], "the locked case passes no --model before --")
    assert proc.returncode in (0, 1), (spec_entry["id"], "checker mode with --model must run and record",
                                       proc.returncode, proc.stdout[:200], text_of(proc.stderr)[-300:])
    recs = base.gate_records(site.repo)
    assert len(recs) == n_before + 1, ("one new jsonl gate line", n_before, len(recs))
    assert recs[-1][1]["model"] == value.strip(), ("the row's model", recs[-1][1]["model"], value)
    rows = log_rows(site)
    assert len(rows) == len(recs) and rows[-1]["model"] == value.strip(), ("ledger.py log", rows[-1:], value)


@pytest.mark.parametrize("spec_entry", DOC_36["extra_twins"], ids=lambda c: c["id"])
def test_C_TRUTH_36_a_the_third_locked_resume_only_model_line_still_refuses(spec_entry, tmp_path):
    """@claim C-TRUTH-36 · 36a, third twin. C-GATE-27's `i4_model_refused` (fixtures/known-bad/
    C-GATE-27.resume-only.json: `--resume-only --model opus`), expanded as its own test expands it, still exits 2 with
    an empty stdout and no row: R-TRUTH-14 keeps it a refusal beside the two it names. It has no checker-mode partner
    to be paired with, so it is paired with the retire commit's own mark (CLAIM_LIST lost `checker --model`).
    today: RED (the refusal holds; the retire commit has not landed)."""
    assert_twin_refuses(spec_entry, spec_entry["id"], tmp_path, "third")
    assert_retired()


SEARCH_REFUSED_BESIDE = ("--independent-of", "--status", "--report-file", "--expect-input-hash", "--expect-input-stamp")


def command_lines(case):
    """(driver words, checker mode) per command line a JSON case holds: `argv` (words after the first `--` are the
    checker's) and `flags` (plus `--inspection` when an inspection object is given, plus `--` and the checker when a
    checker is given and `no_dashdash` is not set), as the locked harnesses build them."""
    out = []
    argv = case.get("argv")
    if isinstance(argv, list) and all(isinstance(w, str) for w in argv):
        out.append((argv[:argv.index("--")], True) if "--" in argv else (list(argv), False))
    flags = case.get("flags")
    if isinstance(flags, list) and all(isinstance(w, str) for w in flags):
        words = list(flags) + (["--inspection"] if case.get("inspection") is not None else [])
        checker = case.get("checker")
        out.append((words, isinstance(checker, list) and bool(checker) and not case.get("no_dashdash")))
    return out


def expects_usage_refusal(expect):
    return expect == "usage" or (isinstance(expect, dict) and expect.get("exit") == 2
                                 and expect.get("stdout_empty") is True)


def refuses_checker_model(case):
    """A case that expects a usage refusal for `--model` in checker mode (R-TRUTH-14's class): a checker line with
    `--model M` before the `--`, neither --inspection nor --resume-only, and nothing else R-TRUTH-09 still refuses
    there: M given once, non-empty after strip, single-line, and none of the five flags checker mode keeps refusing.
    Lines refused for those other faults (the driver's own `--model` refusal rows among them) are not this class."""
    if not expects_usage_refusal(case.get("expect")):
        return False
    for words, checker in command_lines(case):
        if not checker or "--inspection" in words or "--resume-only" in words:
            continue
        if any(f in words for f in SEARCH_REFUSED_BESIDE):
            continue
        m = model_value(words)
        if m is not None and m.strip() and "".join(m.splitlines()) == m and not m.startswith("--"):
            return True
    return False


def walk_dicts(v):
    if isinstance(v, dict):
        yield v
        for x in v.values():
            yield from walk_dicts(x)
    elif isinstance(v, list):
        for x in v:
            yield from walk_dicts(x)


def search_fixture_tree(root):
    """Every JSON case under `root` (recursively; a file that is no JSON holds no case) that refuses_checker_model."""
    found = []
    for d, dirs, files in os.walk(root):
        dirs.sort()
        for n in sorted(files):
            if not n.endswith(".json"):
                continue
            full = os.path.join(d, n)
            try:
                with open(full, encoding="utf-8") as f:
                    doc = json.load(f)
            except (ValueError, UnicodeDecodeError):
                continue
            for c in walk_dicts(doc):
                if refuses_checker_model(c):
                    found.append((os.path.relpath(full, PLUGIN), c.get("id") or c.get("name")))
    return found


_LINE = ["--repo", "$REPO", "--slug", "acme", "--stage", "spec", "--input", "docs/acme-spec.md"]
_TAIL = ["--", "$PY", "-c", "pass"]
SEARCH_SAMPLES = [  # the search's own known-bad cases (True) and its controls (False): it must say NO, and only then
    ({"id": "kb_argv", "argv": _LINE + ["--model", "x"] + _TAIL, "expect": "usage"}, True),
    ({"name": "kb_flags", "flags": ["--stage", "spec", "--model", "a"], "checker": ["$PY", "-c", "pass"],
      "inspection": None, "expect": {"exit": 2, "stdout_empty": True}}, True),
    ({"id": "kb_blanks_around", "argv": _LINE + ["--model", "  x  "] + _TAIL, "expect": "usage"}, True),
    ({"id": "ok_records", "argv": _LINE + ["--model", "x"] + _TAIL, "expect": "object"}, False),
    ({"id": "resume_only", "argv": _LINE + ["--resume-only", "--model", "x"], "expect": "usage"}, False),
    ({"id": "inspection", "argv": _LINE + ["--inspection", "--model", "x", "--status", "pass"], "expect": "usage"},
     False),
    ({"id": "abbreviation_no_dashdash", "argv": _LINE + ["--inspect", "--model", "opus"], "expect": "usage"}, False),
    ({"id": "empty_model", "argv": _LINE + ["--model", ""] + _TAIL, "expect": "usage"}, False),
    ({"id": "line_break", "argv": _LINE + ["--model", "a\nb"] + _TAIL, "expect": "usage"}, False),
    ({"id": "twice", "argv": _LINE + ["--model", "a", "--model", "b"] + _TAIL, "expect": "usage"}, False),
    ({"id": "status_beside", "argv": _LINE + ["--model", "a", "--status", "pass"] + _TAIL, "expect": "usage"}, False),
    ({"id": "model_after_dashdash", "argv": _LINE + _TAIL + ["--model", "x"], "expect": "usage"}, False),
    ({"name": "flags_inspection", "flags": ["--stage", "spec", "--model", "a"], "checker": ["$PY", "-c", "pass"],
      "inspection": {"model": "opus"}, "expect": {"exit": 2, "stdout_empty": True}}, False),
    ({"name": "flags_no_checker", "flags": ["--stage", "spec", "--model", "a"], "checker": None,
      "inspection": None, "expect": {"exit": 2, "stdout_empty": True}}, False),
]


def case_words(spec_entry, case):
    """The driver words a locked case passes: `argv` for the r4 harness, `flags` for the refuse-input harness."""
    return case["argv"] if spec_entry["expander"] == "r4_cli" else case["flags"]


def case_pins_model(spec_entry, case):
    """The model a re-pinned case asserts the new row will hold, or None when it asserts none. The r4 harness checks
    `record["model"]` only when that key is there, so a lazy r4 re-pin passes the locked test without it; the
    refuse-input harness expects no model when `row_model` is absent, so a lazy re-pin there fails the locked test
    anyway. What a case asserts is read here, from the case, for both."""
    if spec_entry["expander"] == "r4_cli":
        rec = case.get("record")
        return rec.get("model") if case.get("expect") == "object" and isinstance(rec, dict) else None
    exp = case.get("expect")
    if isinstance(exp, dict) and exp.get("exit") in (0, 1) and exp.get("rows_added") == 1:
        return exp.get("row_model")
    return None


PIN_SAMPLES = [  # the pin check's own cases: a re-pin that asserts a model (that model) and the lazy ones (None)
    ("r4_cli", {"argv": ["--model", "x", "--", "$PY"], "expect": "object", "record": {"slug": "s", "model": "x"}}, "x"),
    ("r4_cli", {"argv": ["--model", "x", "--", "$PY"], "expect": "object",
                "record": {"slug": "s", "stage": "spec"}}, None),
    ("r4_cli", {"argv": ["--model", "x", "--", "$PY"], "expect": "usage"}, None),
    ("r4_cli", {"argv": ["--model", "x", "--", "$PY"], "expect": "object", "record": {"model": "y"}}, "y"),
    ("refuse_input", {"flags": ["--model", "a"], "expect": {"exit": 0, "rows_added": 1, "row_model": "a"}}, "a"),
    ("refuse_input", {"flags": ["--model", "a"], "expect": {"exit": 0, "rows_added": 1}}, None),
    ("refuse_input", {"flags": ["--model", "a"], "expect": {"exit": 2, "rows_added": 0, "row_model": "a"}}, None),
]


def test_C_TRUTH_36_b_no_locked_case_expects_a_checker_model_refusal():
    """@claim C-TRUTH-36 · 36b. No JSON case under fixtures/ (every file, recursively) with `--model` before `--` and
    neither --inspection nor --resume-only expects a usage refusal for it; all five named ids exist (the two re-pinned
    cases, their two resume-only twins and C-GATE-27's `i4_model_refused`: the existence check catches a re-pin that
    deletes a case); each of the two re-pinned cases passes a non-empty --model and asserts that the new row's model
    reads that value (r4: expect "object" with record.model, which the locked r4 harness reads only when the key is
    there; refuse-input: exit 0 or 1, one row added, row_model);
    CLAIM_LIST[("4i", "usage")] of test_gate_phase_r4_cli.py, read by ast, lacks `checker --model`. The search and the
    pin check first say NO on their own known-bad samples and leave their controls alone (a line refused for another
    fault, such as an empty, repeated or multi-line value or a flag checker mode still refuses, is not this class).
    today: RED (the search finds the two refusal cases; CLAIM_LIST still lists it)."""
    for sample, flagged in SEARCH_SAMPLES:
        assert refuses_checker_model(sample) is flagged, ("the search's self-check", sample.get("id") or sample["name"])
    for expander, sample, pinned in PIN_SAMPLES:
        assert case_pins_model({"expander": expander}, sample) == pinned, (
            "the pin check's self-check", expander, sample)
    for spec_entry in DOC_36["checker_cases"]:
        locked_case(spec_entry, spec_entry["id"])
        locked_case(spec_entry, spec_entry["partner"])
    for spec_entry in DOC_36["extra_twins"]:
        locked_case(spec_entry, spec_entry["id"])
    found = search_fixture_tree(os.path.join(PLUGIN, "fixtures"))
    assert found == [], ("locked cases still expect a usage refusal for --model in checker mode", found)
    for spec_entry in DOC_36["checker_cases"]:
        case = locked_case(spec_entry, spec_entry["id"])
        value = model_value(case_words(spec_entry, case))
        assert value is not None and value.strip(), (spec_entry["id"], "the re-pinned case passes no --model")
        assert case_pins_model(spec_entry, case) == value.strip(), (
            spec_entry["id"], "the re-pinned case must assert that the row's model reads", value.strip())
    assert_retired()


def run_check_handoff(path, cwd):
    p = subprocess.run([PY, "-I", CHECK_HANDOFF, "--root", REPO_TOP, path], cwd=cwd, capture_output=True,
                       stdin=subprocess.DEVNULL, timeout=TIMEOUT)
    try:
        out = json.loads(text_of(p.stdout))
    except ValueError:
        out = None
    return p.returncode, out


def collected_ids(files, cwd):
    """The ids `pytest --collect-only -q` lists for `files`, in order, from `cwd` (the ids a handoff names are
    relative to the repo top). Returns (exit code, ids, the process)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    p = subprocess.run([PY, "-I", "-B", "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"] + list(files),
                       cwd=cwd, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=TIMEOUT)
    return p.returncode, [ln for ln in p.stdout.splitlines() if "::" in ln and not ln.startswith(" ")], p


def test_C_TRUTH_36_c_committed_handoffs_verify_over_the_retired_bytes(tmp_path):
    """@claim C-TRUTH-36 · 36c (B_o: the committed handoffs). docs/specs/gate-phase-handoff.json is version 1 with slug
    gate-phase-r5 and base's 22 test-file paths, test command and map path; `check_handoff.py --root <repo top>` on it
    exits 0 with checked 22, "fixtures": "unlocked" and claims_map "ok"; its test_ids are exactly the ids a fresh
    collection of its 22 files lists (the same set, no id twice: a rewrite that drops an id unlocks that test, and one
    that invents an id locks nothing); every other docs/specs/*-handoff.json exits 0.
    Paired with the retire commit: CLAIM_LIST lost `checker --model`, so the r4 test file's bytes moved, and the
    handoff that verifies locks the new bytes, not base's. today: RED (the handoffs verify; the retire commit has not
    landed, and the handoff still locks base's r4 bytes)."""
    gp = DOC_36["gate_phase_handoff"]
    path = os.path.join(PLUGIN, gp["path"])
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    assert "version" in doc and doc["version"] == gp["version"] == 1 and "fixtures" not in doc, (
        "a version-1 handoff, as write_handoff writes it without --fixtures", doc.get("version"))
    assert doc["slug"] == gp["slug"], doc["slug"]
    assert sorted(e["path"] for e in doc["test_files"]) == sorted(gp["test_files"]), "base's 22 test-file paths"
    assert len(doc["test_files"]) == gp["checked"] == 22, len(doc["test_files"])
    assert doc["test_command"] == gp["test_command"], "base's test command"
    assert doc["claims_map"]["path"] == gp["claims_map_path"], doc["claims_map"]["path"]
    cwd = mk(os.path.join(str(tmp_path), "cwd"))
    code, out = run_check_handoff(path, cwd)
    assert code == 0 and out is not None, (gp["path"], code, out)
    assert out["ok"] is True and out["checked"] == 22, out
    assert out["fixtures"] == "unlocked" and out["claims_map"] == "ok", out
    others = sorted(p for p in glob.glob(os.path.join(PLUGIN, DOC_36["handoffs_glob"])) if os.path.abspath(p) != path)
    assert others, "no other committed handoff found"
    for other in others:
        code, out = run_check_handoff(other, cwd)
        assert code == 0 and out is not None and out["ok"] is True, (os.path.relpath(other, PLUGIN), code, out)
    code, ids, proc = collected_ids([e["path"] for e in doc["test_files"]], REPO_TOP)
    assert code == 0 and ids, ("the handoff's test files no longer collect", code, proc.stdout[-600:],
                               proc.stderr[-300:])
    held = doc["test_ids"]
    assert len(ids) == len(set(ids)) and len(held) == len(set(held)), "an id twice"
    assert set(ids) == set(held), ("the handoff's test_ids differ from a fresh collection",
                                   "only in the handoff", sorted(set(held) - set(ids))[:5],
                                   "only in the collection", sorted(set(ids) - set(held))[:5])
    assert_retired()
    (r4_entry,) = [e for e in doc["test_files"] if e["path"] == gp["r4_file"]]
    assert r4_entry["sha256"] != gp["r4_base_sha256"], (
        "the committed handoff still locks base's r4 bytes: the retire commit did not rewrite it")


def summary(out):
    """Counts of a pytest -q summary line: passed, failed, errors, skipped, xfailed, xpassed, deselected."""
    lines = [ln for ln in out.strip().splitlines() if ln.strip()]
    last = lines[-1] if lines else ""
    counts = {}
    for n, word in re.findall(r"(\d+) (passed|failed|errors?|skipped|xfailed|xpassed|deselected)", last):
        counts["errors" if word.startswith("error") else word] = int(n)
    return last, counts


def nested_pytest(args, tmp_path, label):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTEST_")}
    cmd = [PY, "-I", "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--basetemp",
           os.path.join(str(tmp_path), "bt-" + label)] + list(args)
    return subprocess.run(cmd, cwd=PLUGIN, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                          timeout=TIMEOUT)


def test_C_TRUTH_36_d_pre_existing_tests_collect_and_the_named_ones_pass(tmp_path):
    """@claim C-TRUTH-36 · 36d. After the retire commit (CLAIM_LIST lost `checker --model`), every test file that
    existed at base still exists and collects with no error, and the pre-existing tests the spec and the claim name
    pass when run: the five locked --model cases (both re-pinned cases record their model; the three resume-only
    twins still refuse), the [gate-phase] case of C-HFX-07's committed-handoff test and C-HFX-11's handoff literal: each
    selection passes at least the count it names, with no failure, error, skip, xfail or xpass. The rest of the full
    suite's "0 failed, 0 errors" is the binding gate's summary line at the build tip (the claim's E3). today: RED (the
    retire commit has not landed; the named tests pass on base, so this test runs them first)."""
    files = DOC_36["pre_existing_tests"]
    missing = [f for f in files if not os.path.isfile(os.path.join(PLUGIN, f))]
    assert not missing, ("pre-existing test files gone", missing)
    p = nested_pytest(["--collect-only"] + files, tmp_path, "collect")
    last, counts = summary(p.stdout)
    assert p.returncode == 0 and "error" not in last.lower(), ("pre-existing tests no longer collect", p.returncode,
                                                               p.stdout[-1500:], p.stderr[-600:])
    for sel in DOC_36["at_risk"]:
        p = nested_pytest(sel["args"], tmp_path, sel["name"])
        last, counts = summary(p.stdout)
        bad = {k: counts.get(k, 0) for k in ("failed", "errors", "skipped", "xfailed", "xpassed")}
        assert p.returncode == 0 and counts.get("passed", 0) >= sel["min_passed"] and not any(bad.values()), (
            sel["name"], p.returncode, last, p.stdout[-1500:], p.stderr[-600:])
    assert_retired()


BD = DOC_36["base_digests"]


def fixture_digest(rels):
    """One digest over the `<path> <sha256>` lines of `rels` (plugin-relative), sorted by path."""
    h = hashlib.sha256()
    for rel in sorted(rels):
        h.update(f"{rel} {base.sha256_path(os.path.join(PLUGIN, rel))}\n".encode("utf-8"))
    return h.hexdigest()


def doc_without_case(doc, spec_entry):
    """A fixture document with the one re-pinned case left out of its list; every other key stays whole."""
    whole = dict(doc)
    whole[spec_entry["list"]] = [c for c in doc[spec_entry["list"]] if c.get(spec_entry["key"]) != spec_entry["id"]]
    return whole


def module_without(path, name):
    """The text of a module without its top-level `name = ...` statement (found by ast, cut by its lines)."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    hits = [n for n in ast.parse(text, filename=path).body
            if (isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                and n.targets[0].id == name)
            or (isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and n.target.id == name)]
    assert len(hits) == 1, (path, "holds one top-level", name, len(hits))
    lines = text.split("\n")
    return "\n".join(lines[:hits[0].lineno - 1] + lines[hits[0].end_lineno:])


def words_at(words, seq, start=0):
    """Where the word sequence `seq` starts in `words`, or None unless it reads exactly once from `start` on."""
    hits = [i for i in range(start, len(words) - len(seq) + 1) if words[i:i + len(seq)] == seq]
    return hits[0] if len(hits) == 1 else None


def claims_text_problems(text, spec):
    """What differs from base's claims doc outside the two items (s) and (4i) of C-GATE-01, as sentences: another
    paragraph changed, a paragraph added or cut, or a word outside the two items changed. Each item reaches from its
    label to the next label; the six words before an item and the six from the next label on must stay, once each."""
    paras = text.split("\n\n")
    if len(paras) != spec["paragraphs"]:
        return [f"{len(paras)} paragraphs, base held {spec['paragraphs']}"]
    problems = []
    others = "\n\n".join(p for i, p in enumerate(paras) if i != spec["zone"])
    if sha_bytes(others.encode("utf-8")) != spec["outside_sha256"]:
        problems.append("a paragraph other than the one holding the (s) and (4i) items changed")
    words = paras[spec["zone"]].split()
    kept, pos = [], 0
    for e in spec["edits"]:
        start = words_at(words, e["before"], pos)
        end = None if start is None else words_at(words, e["after"], start + len(e["before"]))
        if start is None or end is None:
            problems.append(f"the words around item {e['label']} (up to {e['next']}) must stay, once each: "
                            + " ".join(e["before"]) + " ... " + " ".join(e["after"]))
            return problems
        kept += words[pos:start + len(e["before"])]
        pos = end
    kept += words[pos:]
    if sha_bytes(" ".join(kept).encode("utf-8")) != spec["remainder_sha256"]:
        problems.append("a word outside the (s) and (4i) items changed")
    return problems


def claims_text_samples(text, spec):
    """From the claims doc as it stands: edits `claims_text_problems` must say NO to (True) and edits it must allow
    (False), so that the oracle of 36e proves it can fail."""
    paras = text.split("\n\n")
    words = paras[spec["zone"]].split()
    first, second = spec["edits"]
    a = words_at(words, first["before"]) + len(first["before"])  # the first item's body starts here
    b = words_at(words, first["after"], a)  # and ends here, at the next label
    c0 = words_at(words, second["before"], b)  # the words that must stay before the second item start here
    c = c0 + len(second["before"])  # and its body starts here
    m = min(b + len(first["after"]), c0)  # a spot between the two items, past the words that must stay

    def with_zone(new_words):
        out = list(paras)
        out[spec["zone"]] = " ".join(new_words)
        return "\n\n".join(out)

    def with_para(n, new_text):
        out = list(paras)
        out[n] = new_text
        return "\n\n".join(out)

    return [
        ("a word added inside item " + first["label"], with_zone(words[:a] + ["added"] + words[a:]), False),
        ("item " + first["label"] + " emptied", with_zone(words[:a] + words[b:]), False),
        ("a word added inside item " + second["label"], with_zone(words[:c] + ["added"] + words[c:]), False),
        ("a word added before the items", with_zone(["added"] + words), True),
        ("a word added after the items", with_zone(words + ["added"]), True),
        ("a word added between the items", with_zone(words[:m] + ["added"] + words[m:]), True),
        ("the label that closes item " + first["label"] + " removed", with_zone(words[:b] + words[b + 1:]), True),
        ("the paragraph split by a blank line", with_zone(words[:c] + ["\n\n"] + words[c:]), True),
        ("another paragraph changed", with_para(0, paras[0] + " added"), True),
        ("a paragraph removed", "\n\n".join(p for i, p in enumerate(paras) if i != 0), True),
    ]


def test_C_TRUTH_36_e_the_retire_commit_edits_only_what_the_spec_names():
    """@claim C-TRUTH-36 · 36e. Measured against the digests of base's files that this claim's fixture holds (the
    committed handoff cannot vouch for them: the retire commit rewrites it). Byte for byte base's: the other 21
    gate-phase test files; the 99 other C-GATE-* fixture files (the third twin's file among them); the r4 test file
    outside its CLAIM_LIST statement; each re-pinned fixture file but for its one re-pinned case (every other case
    and key); the claims doc but for the (s) and (4i) items of C-GATE-01 (its other paragraphs, and the words around
    those two items). Changed: CLAIM_LIST[("4i", "usage")] is base's entry without `checker --model` and nothing
    else; the claims doc holds neither refusal text; the claims map's recorded source digest is the digest of the doc
    as it stands (the map was regenerated after the text edit). The claims-text oracle first says NO to seven edits
    of the doc as it stands (a word added before, between or after the items, the label that closes an item cut, the
    paragraph split, another paragraph changed or removed) and yes to the three that stay inside the items. today:
    RED (the halves that read base's bytes hold; the retire commit has not landed)."""
    cl = DOC_36["claim_list"]
    edited = sorted(rel for rel, want in BD["test_files"].items()
                    if not os.path.isfile(os.path.join(PLUGIN, rel))
                    or base.sha256_path(os.path.join(PLUGIN, rel)) != want)
    assert not edited, ("locked gate-phase test files changed since base", edited)
    r4_path = os.path.join(PLUGIN, BD["r4_file"]["path"])
    r4_rest = sha_bytes(module_without(r4_path, BD["r4_file"]["statement"]).encode("utf-8"))
    assert r4_rest == BD["r4_file"]["rest_sha256"], "the r4 test file changed outside its CLAIM_LIST statement"
    two = {e["file"] for e in DOC_36["checker_cases"]}
    others = sorted(os.path.relpath(p, PLUGIN) for p in glob.glob(os.path.join(PLUGIN, BD["fixture_files"]["glob"]))
                    if os.path.relpath(p, PLUGIN) not in two)
    assert len(others) == BD["fixture_files"]["count"], (
        "the C-GATE-* fixture files differ in number from base's", len(others), BD["fixture_files"]["count"])
    assert fixture_digest(others) == BD["fixture_files"]["digest"], "another C-GATE-* fixture file changed since base"
    for spec_entry in DOC_36["checker_cases"]:
        with open(os.path.join(PLUGIN, spec_entry["file"]), encoding="utf-8") as f:
            rest = doc_without_case(json.load(f), spec_entry)
        want = BD["re_pinned"][spec_entry["id"]]
        assert len(rest[spec_entry["list"]]) == want["cases_kept"], (
            spec_entry["file"], "a case other than", spec_entry["id"], "was added or removed")
        got = sha_bytes(json.dumps(rest, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8"))
        assert got == want["rest_sha256"], (spec_entry["file"], "changed beyond the re-pinned case", spec_entry["id"])
    cd = BD["claims_doc"]
    with open(os.path.join(REPO_TOP, cd["path"]), "rb") as f:
        raw = f.read()
    text = raw.decode("utf-8")
    assert claims_text_problems(text, cd) == [], claims_text_problems(text, cd)
    for label, sample, flagged in claims_text_samples(text, cd):
        assert bool(claims_text_problems(sample, cd)) is flagged, ("the claims-text oracle's self-check", label)
    entry = assert_retired()
    assert entry == set(cl["base_entry"]) - {cl["absent"]}, (
        "CLAIM_LIST's usage entry differs from base's beyond the one element", sorted(entry ^ set(cl["base_entry"])))
    flat = " ".join(text.split())
    assert not [e["stale"] for e in cd["edits"] if e["stale"] in flat], "the claims doc still holds a refusal text"
    assert sha_bytes(raw) != cd["base_sha256"], "the claims doc did not change"
    with open(os.path.join(REPO_TOP, DOC_36["gate_phase_handoff"]["claims_map_path"]), encoding="utf-8") as f:
        sources = json.load(f)["sources"]
    held = [s for s in sources if s.get("path") == cd["path"]]
    assert len(held) == 1 and held[0]["sha256"] == sha_bytes(raw), (
        "the claims map holds another digest of the claims doc than its bytes: regenerate it after the text edit")
