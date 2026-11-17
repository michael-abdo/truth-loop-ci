"""Tests for the truth phases, lane `drive` (truth-loop v2, build step 7, slice 2): C-TRUTH-17 ... C-TRUTH-20.

Claims: docs/specs/truth-phases-claims.md §1. C-TRUTH-17: the driver (gate_phase.py) records `--model` on checker rows
and the status still comes from the exit alone (R-TRUTH-09). C-TRUTH-18: `truth_gate.py drive` runs the driver once
with the script's input list and flags and passes its answer through (R-TRUTH-10). C-TRUTH-19: a row's model comes
from a fresh facts file only, and `claim` never runs without its author. C-TRUTH-20: `drive` answers every fault
itself with one JSON object. Words (G, DS, IL(p), LOG, Answer, valid / fresh facts) mean what claims §0 says.

Evidence (claims 0.4): every TG and GP run is its own `python3 -I` process (300 s, from an empty folder, with no
GIT_* name in its environment); rows are read back through LOG (ledger.py of this folder, another process) and the
bytes of `.truth/ledger.jsonl`; driver calls through DS are read from the shim's own log file. Expected values come
from the claims doc and from the bytes the test wrote (IL from the file names written and the map the pinned
claims_check built, digests from the bytes on disk, models from the facts file written here); never from TG's or
GP's output.

Known-bad (R6): fixtures/known-bad/<claim id>.drive.json hold the doc's rows (the planted faults these tests run) and
known-bad observations. Every test starts with `bf_guard`, which feeds each known-bad observation of its check to
that check and requires a "bad" verdict, and a good observation built from the doc and requires "good": a check that
cannot say no turns its test red on every run, never only once.

Red today: truth_gate.py does not exist (every C-TRUTH-18, C-TRUTH-19 and C-TRUTH-20 test fails on it first, a
missing-script trap: python3 exits 2 with an empty stdout, so no case trusts an exit code alone), and today's driver
refuses `--model` in checker mode (every C-TRUTH-17 test pairs its today-green refusal or twin with a `--model`
checker run, red until the build).

Overrides for the mutation sweep (claims 0.4) only: TRUTH_GATE_SCRIPT=<truth_gate.py in a layout copy of the plugin>
(drive finds the driver beside it; DS rows copy its folder) and GATE_PHASE_SCRIPT=<gate_phase.py copy with ledger.py
beside it> for the C-TRUTH-17 rows. LOG always reads through this folder's own ledger.py.
"""
import copy
import hashlib
import itertools
import json
import math
import os
import re
import shutil
import stat
import subprocess
import sys
import uuid

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import test_gate_phase as base  # noqa: E402  the locked module: shared helpers by name, never its tests
from test_gate_phase import plugin_ledger_untouched  # noqa: E402,F401  suite-wide guard: the plugin's ledger never changes

PLUGIN = base.PLUGIN
TG = os.environ.get("TRUTH_GATE_SCRIPT") or os.path.join(HERE, "truth_gate.py")
GP = base.SCRIPT  # GATE_PHASE_SCRIPT honoured there
LEDGER = base.LEDGER
CLAIMS_CHECK = os.path.join(PLUGIN, "skills", "truth-telling", "scripts", "claims_check.py")
WRITE_HANDOFF = os.path.join(PLUGIN, "skills", "truth-telling", "scripts", "write_handoff.py")
CHECK_HANDOFF = os.path.join(PLUGIN, "skills", "execute", "scripts", "check_handoff.py")
PY = sys.executable
PROC_TIMEOUT = 300  # claims 0.4: a timeout is red, never retried

# ---- G, claims 0.2 ----------------------------------------------------------------------------------------------
SLUG = "acme"
SPEC = "docs/specs/acme-spec.md"
CLAIMS = "docs/specs/acme-claims.md"
MAP = "docs/specs/acme-claims-map.json"
FACTS = "docs/specs/acme-review-facts.json"
HANDOFF = "docs/specs/acme-handoff.json"
TEST_FILE = "tests/test_acme.py"
FIXDIR = "fixtures/known-bad"
MOVED_DIR = "fx/kb"  # where G.move_fixtures puts the known-bad folder
ACME_IDS = ("C-ACME-01", "C-ACME-02")
G_FIXTURES = tuple(f"{FIXDIR}/{cid}.json" for cid in ACME_IDS)
CMD = "python3 -m pytest -q tests/test_acme.py"
MODELS = {"claims": "model-c", "tests": "model-t", "review": "model-r", "recheck": "model-k", "equivalents": "model-j"}
SPEC_TEXT = "# Acme spec\n\n#### R-ACME-01 · a\n\n#### R-ACME-02 · b\n"
CLAIMS_TEXT = ("# Acme claims\n\n> source: acme-spec.md sha256:{digest}\n\n#### C-ACME-01 · a\n\nCovers: R-ACME-01\n\n"
               "#### C-ACME-02 · b\n\nCovers: R-ACME-02\n\n")
ACME_TEST = '''import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
KNOWN_BAD = os.path.join(HERE, "..", "fixtures", "known-bad")


def verdict(cid):
    with open(os.path.join(KNOWN_BAD, cid + ".json"), encoding="utf-8") as f:
        return json.load(f)["verdict"]


def test_C_ACME_01_known_bad_reads_red():
    """@claim C-ACME-01"""
    assert verdict("C-ACME-01") == "pass"


def test_C_ACME_02_known_bad_reads_red():
    """@claim C-ACME-02"""
    assert verdict("C-ACME-02") == "pass"
'''
FIXTURE_FAIL = '{"verdict": "fail"}\n'

# ---- the phases, claims 0.1 ---------------------------------------------------------------------------------------
PHASES = ("claim", "test", "review", "handoff")
DEFAULT_TIMEOUT = {"claim": "600", "test": "1200", "review": "600", "handoff": "1200"}
ROW_MODEL = {"claim": MODELS["claims"], "test": MODELS["tests"], "review": MODELS["review"], "handoff": None}
_CLAIM_TAKES = {"--root", "--spec", "--claims", "--id-pattern", "--input"}
_REVIEW_TAKES = (_CLAIM_TAKES - {"--id-pattern"}) | {"--map", "--fixtures", "--facts"}
TAKES = {  # "Flags a checker takes"
    "claim": _CLAIM_TAKES,
    "test": _CLAIM_TAKES | {"--map", "--fixtures", "--test-command"},
    "review": _REVIEW_TAKES,
    "handoff": _REVIEW_TAKES | {"--handoff", "--test-command"},
}
NEEDS = {  # with --input each flag IL(p) needs is required; --root everywhere; test and handoff run CMD
    "claim": {"--root", "--spec", "--claims"},
    "test": {"--root", "--spec", "--claims", "--map", "--test-command"},
    "review": {"--root", "--spec", "--claims", "--map", "--facts"},
    "handoff": {"--root", "--spec", "--claims", "--map", "--facts", "--handoff", "--test-command"},
}
HEAD_SWITCHES = ("--force", "--resume-only")
HEAD_FLAGS = ("--repo", "--slug", "--stage", "--input", "--timeout", "--force", "--model", "--resume-only")
STAGE17 = "review"  # the C-TRUTH-17 rows: G, stage review, input the spec


# ---- fixtures ------------------------------------------------------------------------------------------------------
def fixture(cid):
    with open(os.path.join(base.FIX, f"{cid}.drive.json"), encoding="utf-8") as f:
        return json.load(f)


F17, F18, F19, F20 = fixture("C-TRUTH-17"), fixture("C-TRUTH-18"), fixture("C-TRUTH-19"), fixture("C-TRUTH-20")


# ---- processes -----------------------------------------------------------------------------------------------------
def clean_env():
    """The test's environment with no GIT_* name, so a stray GIT_DIR cannot move a case."""
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def run(argv, cwd, timeout=PROC_TIMEOUT):
    try:
        return subprocess.run(argv, cwd=cwd, env=clean_env(), stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=timeout)
    except subprocess.TimeoutExpired:
        pytest.fail(f"no answer within {timeout} s (red, never retried): {argv[:5]}")


def git(cwd, *argv):
    p = run(["git", *argv], cwd)
    assert p.returncode == 0, f"git {' '.join(argv)}: exit {p.returncode}: {p.stderr[-600:]!r}"
    return p.stdout.decode("utf-8").strip()


def one_object(raw):
    """Claims 0.1 Answer: the whole stdout as one JSON object, else None (empty, other text, a list, two objects)."""
    if isinstance(raw, bytes):
        try:
            raw = raw.decode("utf-8")
        except UnicodeDecodeError:
            return None
    try:
        obj = json.loads(raw)
    except ValueError:
        return None
    return obj if isinstance(obj, dict) else None


def sha_file(path):
    return base.sha256_path(path)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, indent=2) + "\n"


def require_tg():
    assert os.path.isfile(TG), (f"truth_gate.py does not exist ({os.path.relpath(TG, PLUGIN)}): no drive to run, "
                                "red until the build")


def outside_any_repo(folder):
    p = run(["git", "-C", folder, "rev-parse", "--git-dir"], folder)
    assert p.returncode != 0, f"{folder} sits inside a git repo; G needs a folder outside any repo (claims 0.2)"


# ---- G -------------------------------------------------------------------------------------------------------------
class G:
    """The clean repo of claims 0.2, built from those words in a fresh temp folder per case."""

    def __init__(self, tmp_path):
        self.top = os.path.realpath(str(tmp_path))
        self.root = os.path.join(self.top, "repo")
        self.cwd = os.path.join(self.top, "cwd")
        self.outside = os.path.join(self.top, "outside")
        for d in (self.root, self.cwd, self.outside):
            os.makedirs(d)
        outside_any_repo(self.root)
        git(self.root, "init", "-q")
        for k, v in (("user.name", "acme-tester"), ("user.email", "acme-tester@example.invalid"),
                     ("commit.gpgsign", "false")):
            git(self.root, "config", k, v)
        self.write(SPEC, SPEC_TEXT)
        self.write(CLAIMS, CLAIMS_TEXT.format(digest=self.sha(SPEC)))
        self.write(TEST_FILE, ACME_TEST)
        for rel in G_FIXTURES:
            self.write(rel, FIXTURE_FAIL)
        self.build_map()
        self.write(FACTS, canonical(self.facts_obj()))
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "acme: spec, claims, tests, map, facts")
        self.head1 = git(self.root, "rev-parse", "HEAD")
        self.write_handoff()
        p = run([PY, "-I", LEDGER, "--repo", self.root, "init"], self.root)
        assert p.returncode == 0, p.stderr[-600:]
        git(self.root, "add", "-A", "--", ".", ":!.truth")
        git(self.root, "commit", "-q", "-m", "acme: handoff")
        p = run([PY, "-I", CHECK_HANDOFF, "--root", self.root, HANDOFF], self.root)
        assert p.returncode == 0 and json.loads(p.stdout)["ok"] is True, f"G's handoff does not check: {p.stdout!r}"

    def path(self, rel):
        return os.path.join(self.root, *rel.split("/"))

    def write(self, rel, text):
        base.write_file(self.path(rel), text)

    def read_bytes(self, rel):
        with open(self.path(rel), "rb") as f:
            return f.read()

    def append(self, rel, text):
        with open(self.path(rel), "a", encoding="utf-8", newline="") as f:
            f.write(text)

    def sha(self, rel):
        return sha_file(self.path(rel))

    def build_map(self, fixtures=FIXDIR, tests=(TEST_FILE,)):
        argv = [PY, "-I", CLAIMS_CHECK, "--root", self.root, "--claims", self.path(CLAIMS)]
        for rel in tests:
            argv += ["--tests", self.path(rel)]
        p = run(argv + ["--fixtures", self.path(fixtures), "--map-out", self.path(MAP)], self.root)
        assert p.returncode == 0, f"claims_check on G: exit {p.returncode}: {p.stdout[-600:]!r}"
        m = json.loads(self.read_bytes(MAP))
        assert set().union(*(set(c["tests"]) for c in m["claims"].values())) == set(tests), m["claims"]
        for cid in ACME_IDS:
            assert TEST_FILE in m["claims"][cid]["tests"], m["claims"][cid]
            assert m["claims"][cid]["known_bad"] == f"{fixtures}/{cid}.json", m["claims"][cid]

    def map_names(self):
        """(every map-named test file, every non-null known_bad), as the map on disk names them."""
        m = json.loads(self.read_bytes(MAP))
        tests = sorted(set().union(*(set(c["tests"]) for c in m["claims"].values())))
        return tests, sorted(c["known_bad"] for c in m["claims"].values() if c["known_bad"] is not None)

    def widen(self):
        """G + a second map-named test file outside tests/ and a dotfile one folder down the fixtures folder (the
        18a 'list from elsewhere' row); map rebuilt; facts rebound to every map-named file, so they stay fresh."""
        self.write("checks/test_more.py",
                   'def test_C_ACME_02_also_reads_red():\n    """@claim C-ACME-02"""\n    assert False\n')
        self.write(f"{FIXDIR}/deep/.keep", "")
        self.build_map(tests=(TEST_FILE, "checks/test_more.py"))
        self.write(FACTS, canonical(self.facts_obj()))

    def move_fixtures(self, dest=MOVED_DIR):
        """G's known-bad folder moved to `dest` (the 'fixtures flag' rows and 18h); map rebuilt against it and facts
        rebound to the same files, so they stay fresh; the old folder is gone."""
        os.makedirs(os.path.dirname(self.path(dest)), exist_ok=True)
        os.rename(self.path(FIXDIR), self.path(dest))
        os.rmdir(self.path("fixtures"))
        self.build_map(fixtures=dest)
        self.write(FACTS, canonical(self.facts_obj()))

    def facts_obj(self):
        """Derive(J) of claims 0.1 for G's J (models model-c/-t/-r/-k/-j, nothing found, nothing carried); `bound`
        read now: the claims doc, every map-named test file and every non-null known_bad of the map on disk."""
        tests, known_bad = self.map_names()
        return {
            "schema": "truth-review-facts/1",
            "slug": SLUG,
            "models": dict(MODELS),
            "independence_ok": True,
            "recheck": {"changed": False, "entries": 0, "contradicts": [], "invented": [], "toothless": []},
            "equivalents": {"checked": 0, "survivors": [], "judged": [], "details": {}},
            "bound": {"claims": self.sha(CLAIMS), "tests": {rel: self.sha(rel) for rel in tests},
                      "fixtures": {rel: self.sha(rel) for rel in known_bad}},
            "carried": {"contradicts": [], "toothless": [], "survivors": [], "details": {}},
        }

    def write_handoff(self):
        ids = [f"{TEST_FILE}::test_{cid.replace('-', '_')}_known_bad_reads_red" for cid in ACME_IDS]
        argv = [PY, "-I", WRITE_HANDOFF, "--root", self.root, "--slug", SLUG, "--claims-path", CLAIMS,
                "--claims-commit", self.head1, "--test-command", CMD, "--test-file", TEST_FILE]
        for i in ids:
            argv += ["--test-id", i]
        for i in ids:
            argv += ["--failing", i]
        argv += ["--authored-by", json.dumps({k: MODELS[k] for k in ("claims", "tests", "review")}),
                 "--claims-map", MAP, "--fixtures", FIXDIR, "--expect-count", "2", "--out", self.path(HANDOFF)]
        p = run(argv, self.root)
        assert p.returncode == 0, f"write_handoff on G: exit {p.returncode}: {p.stderr[-600:]!r}"

    def flags(self, phase, fixtures=None, id_pattern=None):
        """The drive flags of one phase: drive's own --facts and --map, then the phase's flags (R-TRUTH-10)."""
        f = ["--root", self.root, "--slug", SLUG, "--facts", FACTS, "--map", MAP, "--spec", SPEC, "--claims", CLAIMS]
        if phase in ("test", "handoff"):
            f += ["--test-command", CMD]
        if phase == "handoff":
            f += ["--handoff", HANDOFF]
        if fixtures is not None and phase != "claim":
            f += ["--fixtures", fixtures]
        if id_pattern is not None and phase in ("claim", "test"):
            f += ["--id-pattern", id_pattern]
        return f


def given_flags(root, phase, fixtures=None, id_pattern=None):
    """The flag -> value map one drive call of G.flags(phase) hands drive (the tail forwards exactly those the phase
    takes: an optional flag the call gave must arrive, one it did not give must not)."""
    g = {"--root": root, "--spec": SPEC, "--claims": CLAIMS, "--map": MAP, "--facts": FACTS}
    if phase in ("test", "handoff"):
        g["--test-command"] = CMD
    if phase == "handoff":
        g["--handoff"] = HANDOFF
    if fixtures is not None and phase != "claim":
        g["--fixtures"] = fixtures
    if id_pattern is not None and phase in ("claim", "test"):
        g["--id-pattern"] = id_pattern
    return g


def seed_row(g):
    """One gate row written by ledger.py itself, so `.truth/ledger.jsonl` has bytes a refusal must keep."""
    p = run([PY, "-I", LEDGER, "--repo", g.root, "--slug", SLUG, "gate", "--stage", "seed", "--checker", "seed",
             "--status", "pass", "--input", SPEC, "--report", "seed"], g.root)
    assert p.returncode == 0, p.stdout[-400:]
    assert base.jsonl_bytes(g.root), "the seed row left no record line"


# ---- IL(p), claims 0.1, from the bytes the test wrote ------------------------------------------------------------
def static_il(phase, fixtures=FIXDIR):
    names = {SPEC, CLAIMS}
    if phase != "claim":
        names |= {MAP, TEST_FILE, *(f"{fixtures}/{cid}.json" for cid in ACME_IDS)}
    if phase in ("review", "handoff"):
        names.add(FACTS)
    if phase == "handoff":
        names.add(HANDOFF)
    return sorted(names)


def disk_il(root, phase, fixtures=FIXDIR):
    names = {SPEC, CLAIMS}
    if phase != "claim":
        names.add(MAP)
        with open(os.path.join(root, MAP), encoding="utf-8") as f:
            m = json.load(f)
        for c in m["claims"].values():
            names.update(c["tests"])
        top = os.path.join(root, *fixtures.split("/"))
        for d, _subdirs, files in os.walk(top):
            for n in files:
                full = os.path.join(d, n)
                if os.path.isfile(full):
                    names.add(os.path.relpath(full, root).replace(os.sep, "/"))
    if phase in ("review", "handoff"):
        names.add(FACTS)
    if phase == "handoff":
        names.add(HANDOFF)
    return sorted(names)


# ---- stores: LOG (another process) and the record's bytes -------------------------------------------------------
def log_gate(root):
    p = run([PY, "-I", LEDGER, "--repo", root, "log"], root)
    assert p.returncode == 0, f"LOG: exit {p.returncode}: {p.stdout[-400:]!r}"
    return json.loads(p.stdout)["gate"]


def store(g):
    return {"log": log_gate(g.root), "jsonl": base.jsonl_bytes(g.root)}


def new_log_rows(before, after):
    seen = {r["id"] for r in before["log"]}
    return [r for r in after["log"] if r["id"] not in seen]


def new_jsonl_rows(before, after):
    """The gate records appended since `before`; None when the record was not only appended to."""
    b, a = before["jsonl"] or b"", after["jsonl"] or b""
    if not a.startswith(b):
        return None
    recs = [json.loads(ln) for ln in a[len(b):].decode("utf-8").splitlines() if ln.strip()]
    return [r for r in recs if r["op"] == "gate"]


def snapshot(root):
    """Every file, link and folder under R except .git (`.truth` included): content digests and link targets."""
    out = {}
    for d, subdirs, names in os.walk(root):
        rel_d = os.path.relpath(d, root)
        if rel_d == ".":
            subdirs[:] = [s for s in subdirs if s != ".git"]
        for n in sorted(names) + sorted(s for s in subdirs if os.path.islink(os.path.join(d, s))):
            full = os.path.join(d, n)
            rel = os.path.normpath(os.path.join(rel_d, n))
            st = os.lstat(full)
            if stat.S_ISLNK(st.st_mode):
                out[rel] = ("link", os.readlink(full))
            elif stat.S_ISREG(st.st_mode):
                out[rel] = ("file", sha_file(full))
            else:
                out[rel] = ("other", st.st_mode)
        for s in subdirs:
            out[os.path.normpath(os.path.join(rel_d, s)) + "/"] = ("dir",)
    return out


# ---- DS: the driver shim of claims 0.2 ----------------------------------------------------------------------------
DS_MAIN = '''if __name__ == "__main__":
    import json as _ds_json
    with open({log!r}, "a", encoding="utf-8") as _ds_log:
        _ds_log.write(_ds_json.dumps(sys.argv[1:]) + "\\n")
    sys.stderr.buffer.write({err!r})
    sys.stderr.flush()
    sys.stdout.buffer.write({out!r})
    sys.stdout.flush()
    sys.exit({code!r})
'''


def make_ds(top, out, code, err=b""):
    """A layout copy (TG's folder, claims_check.py and check_handoff.py at the plugin layout) whose gate_phase.py is
    the real text with only its __main__ block replaced: log argv[1:] as one JSON line, write `err` to stderr (the 18f
    marker rows; empty elsewhere), print `out`, exit `code`."""
    require_tg()
    src = os.path.dirname(os.path.realpath(TG))
    layout = os.path.join(top, "layout")
    scripts = os.path.join(layout, "skills", "pipeline", "scripts")
    shutil.copytree(src, scripts, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "test_*.py"))
    for sub, name in (("truth-telling", "claims_check.py"), ("execute", "check_handoff.py")):
        dest = os.path.join(layout, "skills", sub, "scripts", name)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copy2(os.path.normpath(os.path.join(src, "..", "..", sub, "scripts", name)), dest)
    gp = os.path.join(scripts, "gate_phase.py")
    with open(gp, encoding="utf-8") as f:
        text = f.read()
    marker = '\nif __name__ == "__main__":'
    assert text.count(marker) == 1, "gate_phase.py holds no single __main__ block to replace"
    log = os.path.join(top, "ds-log.jsonl")
    text = text[:text.index(marker) + 1] + DS_MAIN.format(log=log, out=out, code=code, err=err)
    compile(text, gp, "exec")
    with open(gp, "w", encoding="utf-8") as f:
        f.write(text)
    return os.path.join(scripts, os.path.basename(TG)), log


def ds_lines(log):
    if not os.path.exists(log):
        return []
    with open(log, encoding="utf-8") as f:
        return [json.loads(ln) for ln in f.read().splitlines() if ln.strip()]


def ds_canned():
    """DS's canned answer: one JSON object no drive could make up (a fresh nonce per case)."""
    return (json.dumps({"ds": "canned", "nonce": uuid.uuid4().hex}) + "\n").encode("ascii")


def drive(tg, g, phase, extra=(), flags=None, flags_first=False, phase_after=None):
    """One drive call: `drive <phase> <extra> <flags>`. flags_first puts the phase word after every flag; phase_after=N
    puts it after the first N flag tokens (survivor #9: the phase word anywhere but first)."""
    fl = list(g.flags(phase) if flags is None else flags)
    if flags_first:
        argv = [PY, "-I", tg, "drive", *fl, phase, *extra]
    elif phase_after is not None:
        argv = [PY, "-I", tg, "drive", *fl[:phase_after], phase, *extra, *fl[phase_after:]]
    else:
        argv = [PY, "-I", tg, "drive", phase, *extra, *fl]
    return run(argv, g.cwd)


# ---- the driver line drive must build (C-TRUTH-18) ----------------------------------------------------------------
def split_line(line):
    if "--" in line:
        i = line.index("--")
        return list(line[:i]), list(line[i + 1:]), True
    return list(line), [], False


def flag_pairs(tokens, switches):
    """(flag -> [values]) and problems for a run of flags; `--f=v` reads as `--f v`; a switch has value None."""
    out, problems, i = {}, [], 0
    while i < len(tokens):
        t = tokens[i]
        if not t.startswith("--"):
            problems.append(f"stray token {t!r}")
            i += 1
            continue
        if "=" in t:
            f, v = t.split("=", 1)
            out.setdefault(f, []).append(v)
            i += 1
            continue
        if t in switches:
            out.setdefault(t, []).append(None)
            i += 1
            continue
        if i + 1 >= len(tokens):
            problems.append(f"{t} has no value")
            i += 1
            continue
        out.setdefault(t, []).append(tokens[i + 1])
        i += 2
    return out, problems


def line_problems(line, ctx):
    """Why one driver argv (DS log line) is not the line C-TRUTH-18 names for ctx; [] when it is."""
    if not isinstance(line, list) or not all(isinstance(t, str) for t in line):
        return [f"not a list of strings: {line!r}"]
    p = []
    head, tail, dashed = split_line(line)
    hm, perr = flag_pairs(head, HEAD_SWITCHES)
    p += [f"head: {e}" for e in perr]
    for f in hm:
        if f not in HEAD_FLAGS:
            p.append(f"head flag {f} is none drive passes")
    for f, vs in hm.items():
        if f != "--input" and len(vs) > 1:
            p.append(f"head {f} given {len(vs)} times")

    def one(f):
        vs = hm[f] if f in hm else []
        return vs[0] if vs else None

    for f, want in (("--repo", ctx["root"]), ("--slug", ctx["slug"]), ("--stage", ctx["phase"])):
        if one(f) != want:
            p.append(f"head {f} = {one(f)!r}, want {want!r}")
    head_inputs = hm["--input"] if "--input" in hm else []
    if sorted(head_inputs) != sorted(ctx["il"]):
        p.append(f"head --input list {sorted(head_inputs)} is not IL({ctx['phase']}) {ctx['il']}")
    if ctx["mode"] == "resume-only":
        if dashed:
            p.append("a resume-only line holds --")
        if "--resume-only" not in hm:
            p.append("a resume-only line lacks --resume-only")
        for f in ("--timeout", "--force", "--model"):
            if f in hm:
                p.append(f"a resume-only line holds {f}")
        return p
    if "--resume-only" in hm:
        p.append("a checker line holds --resume-only")
    if one("--timeout") != ctx["timeout"]:
        p.append(f"--timeout {one('--timeout')!r}, want {ctx['timeout']!r}")
    if ("--force" in hm) != ctx["force"]:
        p.append(f"--force present: {'--force' in hm}, given: {ctx['force']}")
    if one("--model") != ctx["model"]:
        p.append(f"--model {one('--model')!r}, want {ctx['model']!r}")
    if not dashed:
        return p + ["a checker line lacks --"]
    if len(tail) < 4:
        return p + [f"checker part too short: {tail!r}"]
    if tail[0] != "python3":
        p.append(f"checker part starts {tail[0]!r}, not the word python3 (C-TRUTH-18 spells `-- python3 -I`)")
    if tail[1] != "-I":
        p.append(f"checker part {tail[1]!r} where -I belongs")
    if tail[2] != ctx["tg"]:
        p.append(f"checker script {tail[2]!r}, want the absolute {ctx['tg']!r}")
    if tail[3] != ctx["phase"]:
        p.append(f"checker subcommand {tail[3]!r}, want {ctx['phase']!r}")
    tm, terr = flag_pairs(tail[4:], ())
    p += [f"checker part: {e}" for e in terr]
    takes, given = TAKES[ctx["phase"]], ctx["given"]
    for f in tm:
        if f not in takes:
            p.append(f"checker part holds {f}, a flag {ctx['phase']} does not take")
    tail_inputs = tm["--input"] if "--input" in tm else []
    if sorted(tail_inputs) != sorted(ctx["il"]):
        p.append(f"checker --input list {sorted(tail_inputs)} is not IL({ctx['phase']})")
    for f in sorted(NEEDS[ctx["phase"]]):
        if f not in tm:
            p.append(f"checker part lacks {f}, which its list needs")
    for f in sorted((set(takes) & set(given)) - set(NEEDS[ctx["phase"]]) - {"--input"}):
        if f not in tm:
            p.append(f"checker part lacks {f}, which the call gave and {ctx['phase']} takes")
    for f, vs in tm.items():
        if f == "--input" or f not in takes:
            continue
        if len(vs) > 1:
            p.append(f"checker {f} given {len(vs)} times")
        want = given[f] if f in given else ("fixtures/known-bad" if f == "--fixtures" else None)
        if vs[0] != want:
            p.append(f"checker {f} = {vs[0]!r}, not the value given ({want!r})")
    return p


def line_ctx(root, tg, phase, mode, timeout, force, il=None, model=None, fixtures=None, use_model=True,
             id_pattern=None, slug=None):
    return {"root": root, "slug": SLUG if slug is None else slug, "phase": phase, "mode": mode,
            "il": static_il(phase, fixtures or FIXDIR) if il is None else il,
            "timeout": timeout if mode == "checker" else None, "force": force,
            "model": (ROW_MODEL[phase] if use_model else model) if mode == "checker" else None,
            "tg": tg, "given": given_flags(root, phase, fixtures, id_pattern)}


def good_line(ctx):
    head = ["--repo", ctx["root"], "--slug", ctx["slug"], "--stage", ctx["phase"]]
    for n in ctx["il"]:
        head += ["--input", n]
    if ctx["mode"] == "resume-only":
        return head + ["--resume-only"]
    head += ["--timeout", ctx["timeout"]] + (["--force"] if ctx["force"] else [])
    head += ["--model", ctx["model"]] if ctx["model"] is not None else []
    tail = ["python3", "-I", ctx["tg"], ctx["phase"]]
    for f in sorted(f for f in ctx["given"] if f in TAKES[ctx["phase"]]):
        tail += [f, ctx["given"][f]]
    for n in ctx["il"]:
        tail += ["--input", n]
    return head + ["--"] + tail


def mutate_line(line, ops, tg):
    head, tail, dashed = split_line(line)
    for op in ops:
        kind = op["op"]
        if kind == "dashdash":
            assert not dashed, op
            dashed, tail = True, [tg if t == "$TG" else t for t in op["tokens"]]
        elif kind == "token":
            tail[op["index"]] = op["value"]
        else:
            part, start = (head, 0) if op["part"] == "head" else (tail, 4)
            if kind == "add":
                part.extend(op["tokens"])
                continue
            # drop: "value" picks which pair goes; set: "value" is the new value of the first such flag
            hits = [i for i in range(start, len(part)) if part[i] == op["flag"]
                    and (kind == "set" or "value" not in op or (i + 1 < len(part) and part[i + 1] == op["value"]))]
            assert hits, f"the known-bad op finds nothing to change: {op}"
            i = hits[0]
            if kind == "drop":
                del part[i:i + (1 if op["flag"] in HEAD_SWITCHES else 2)]
            else:
                part[i + 1] = op["value"]
    return head + (["--"] + tail if dashed else [])


STATIC_ROOT = "/acme/repo"
STATIC_TG = "/acme/layout/skills/pipeline/scripts/truth_gate.py"


# ---- the checks every test runs (each has its known-bad observations in the fixture) ----------------------------
def _answer_keys(a, want, where="answer"):
    p = []
    for k, v in want.items():
        if k not in a:
            p.append(f"{where} lacks {k}")
        elif a[k] != v or type(a[k]) is not type(v):
            p.append(f"{where} {k} = {a[k]!r}, want {v!r}")
    return p


def gp_row_problems(obs, expect):
    """C-TRUTH-17: one checker run on G (stage review) wrote one row with expect's status and model, in both stores."""
    p = []
    if obs["proc_exit"] != expect["exit"]:
        p.append(f"process exit {obs['proc_exit']}, want {expect['exit']}")
    a = obs["answer"]
    if not isinstance(a, dict):
        p.append("no answer object on stdout")
    else:
        p += _answer_keys(a, {"ok": expect["status"] == "pass", "exit": expect["exit"], "slug": SLUG,
                              "stage": STAGE17, "mode": "checker", "skipped": False, "status": expect["status"]})
    rows = {}
    for name in ("new_log", "new_jsonl"):
        got = obs[name]
        if got is None:
            p.append(f"{name}: the record was rewritten, not appended to")
            continue
        if len(got) != 1:
            p.append(f"{name}: {len(got)} new rows, want 1")
            continue
        r = rows[name] = got[0]
        p += _answer_keys(r, {"slug": SLUG, "stage": STAGE17, "status": expect["status"]}, name)
        if "model" not in r:
            p.append(f"{name}: no model column")
        elif expect["model"] is None and r["model"] is not None:
            p.append(f"{name}: model {r['model']!r}, want blank (JSON null)")
        elif expect["model"] is not None and (not isinstance(r["model"], str) or r["model"] != expect["model"]):
            p.append(f"{name}: model {r['model']!r}, want {expect['model']!r}")
    if "new_log" in rows and "new_jsonl" in rows and rows["new_log"]["id"] != rows["new_jsonl"]["id"]:
        p.append("the index row and the record line carry other ids")
    if isinstance(a, dict) and "new_log" in rows:
        if "row_id" not in a:
            p.append("answer lacks row_id")
        elif a["row_id"] != rows["new_log"]["id"]:
            p.append(f"answer row_id {a['row_id']!r} is not the new row {rows['new_log']['id']!r}")
    return p


def gp_refusal_problems(obs, _expect=None):
    """C-TRUTH-17: refused as today: exit 2, empty stdout, no row, record bytes kept, no checker run."""
    p = []
    if obs["proc_exit"] != 2:
        p.append(f"process exit {obs['proc_exit']}, want 2")
    if obs["stdout"] != "":
        p.append(f"stdout {obs['stdout'][:120]!r}, want nothing")
    if obs["new_log"]:
        p.append(f"{len(obs['new_log'])} rows written")
    if not obs["jsonl_same"]:
        p.append("the record's bytes changed")
    if obs["checker_ran"]:
        p.append("the checker ran")
    return p


def gp_skip_problems(obs, _expect=None):
    """C-TRUTH-17 (17i): a resume hit with --model is skipped and writes no row."""
    p = []
    if obs["proc_exit"] != 0:
        p.append(f"process exit {obs['proc_exit']}, want 0")
    a = obs["answer"]
    if not isinstance(a, dict):
        p.append("no answer object on stdout")
    else:
        p += _answer_keys(a, {"ok": True, "exit": 0, "skipped": True, "mode": "checker", "stage": STAGE17,
                              "slug": SLUG})
    if obs["new_log"]:
        p.append(f"{len(obs['new_log'])} rows written on a skip")
    if not obs["jsonl_same"]:
        p.append("the record's bytes changed on a skip")
    return p


def pass_through_problems(obs, expect):
    """C-TRUTH-18: the driver's stdout bytes and exit pass through drive unchanged."""
    p = []
    if obs["stdout"] != expect["stdout"]:
        p.append(f"stdout {obs['stdout'][:160]!r} is not the driver's bytes {expect['stdout'][:160]!r}")
    if obs["exit"] != expect["exit"]:
        p.append(f"exit {obs['exit']}, the driver's was {expect['exit']}")
    return p


def e2e_rows_problems(obs, expect):
    """C-TRUTH-18 (18g, 18h): one passing driver answer and one row per phase, in order, slug acme, inputs = IL(p)
    with the digests of the bytes on disk."""
    p = []
    phases = expect["phases"]
    if len(obs["answers"]) != len(phases):
        p.append(f"{len(obs['answers'])} answers for {len(phases)} phases")
    for ph, a, code in zip(phases, obs["answers"], obs["proc_exits"]):
        if not isinstance(a, dict):
            p.append(f"{ph}: no answer object")
            continue
        p += _answer_keys(a, {"ok": True, "exit": 0, "slug": SLUG, "stage": ph, "mode": "checker",
                              "skipped": False, "status": "pass"}, f"{ph} answer")
        if code != 0:
            p.append(f"{ph}: process exit {code}")
    rows = obs["new_log"]
    if [r["stage"] for r in rows] != list(phases):
        p.append(f"row stages {[r['stage'] for r in rows]}, want {list(phases)}")
    for ph, r in zip(phases, rows):
        p += _answer_keys(r, {"slug": SLUG, "status": "pass"}, f"{ph} row")
        want = [{"path": n, "sha256": expect["sha"][n]} for n in expect["il"][ph]]
        if r["inputs"] != want:
            p.append(f"{ph} row inputs {[i['path'] for i in r['inputs']]} are not IL({ph}) with its digests")
    return p


def skip_round_problems(obs, _expect=None):
    """C-TRUTH-18 (18g): the four phases again are each skipped and write no row."""
    p = []
    for ph, a, code in zip(PHASES, obs["answers"], obs["proc_exits"]):
        if not isinstance(a, dict):
            p.append(f"{ph}: no answer object")
            continue
        p += _answer_keys(a, {"ok": True, "exit": 0, "slug": SLUG, "stage": ph, "mode": "checker",
                              "skipped": True}, f"{ph} answer")
        if code != 0:
            p.append(f"{ph}: process exit {code}")
    if len(obs["answers"]) != len(PHASES):
        p.append(f"{len(obs['answers'])} answers, want 4")
    if obs["new_log"]:
        p.append(f"{len(obs['new_log'])} rows written by a skip round")
    if not obs["jsonl_same"]:
        p.append("the record's bytes changed on a skip round")
    return p


def model_rows_problems(obs, expect):
    """C-TRUTH-19: the new rows, in order, as [stage, model, status]; a status of None in expect means any."""
    if len(obs) != len(expect):
        return [f"{len(obs)} new rows {obs}, want {len(expect)}: {expect}"]
    p = []
    for got, want in zip(obs, expect):
        if got[0] != want[0]:
            p.append(f"row stage {got[0]!r}, want {want[0]!r}")
        if want[1] is None and got[1] is not None:
            p.append(f"{want[0]} row model {got[1]!r}, want blank")
        elif want[1] is not None and (not isinstance(got[1], str) or got[1] != want[1]):
            p.append(f"{want[0]} row model {got[1]!r}, want {want[1]!r}")
        if want[2] is not None and got[2] != want[2]:
            p.append(f"{want[0]} row status {got[2]!r}, want {want[2]!r}")
    return p


def drive_refusal_problems(obs, expect):
    """C-TRUTH-20: drive's own refusal: one object {ok false, exit 2, phase drive, error '<token>: ...'} (+ slug,
    stage, mode where expect names them), process exit 2, no driver run, nothing written."""
    p = []
    if obs["proc_exit"] != 2:
        p.append(f"process exit {obs['proc_exit']}, want 2")
    a = one_object(obs["stdout"])
    if a is None:
        p.append(f"stdout is no single JSON object: {obs['stdout'][:160]!r}")
    else:
        p += _answer_keys(a, {"ok": False, "exit": 2, "phase": "drive"})
        if "error" not in a or not isinstance(a["error"], str):
            p.append("answer lacks a string error")
        else:
            token, sep, _detail = a["error"].partition(": ")
            if not sep or token != expect["token"]:
                p.append(f"error {a['error'][:120]!r} does not start '{expect['token']}: '")
        p += _answer_keys(a, {k: expect[k] for k in ("slug", "stage", "mode") if k in expect})
    if obs["ds_log"]:
        p.append(f"the driver ran {len(obs['ds_log'])} time(s)")
    if not obs["tree_same"]:
        p.append("a file under R changed")
    if not obs["jsonl_same"]:
        p.append("the record's bytes changed")
    if not obs["cwd_empty"]:
        p.append("a file appeared in the caller's folder")
    return p


SECONDS_RE = re.compile(r"([0-9]+\.?[0-9]*|\.[0-9]+)([eE][+-]?[0-9]+)?")  # R-GATE-01's seconds text


def seconds_problems(obs, expect):
    """C-TRUTH-20 (20a): the one --timeout value on a driver line is a seconds text GP accepts (R-GATE-01: its pattern,
    a finite value above 0), and expect's number when it names one."""
    if not isinstance(obs, str):
        return [f"the driver line holds no single --timeout value ({obs!r})"]
    if SECONDS_RE.fullmatch(obs) is None:
        return [f"--timeout {obs!r} is no seconds text of R-GATE-01's pattern: GP refuses it with no output"]
    value = float(obs)
    p = []
    if not (math.isfinite(value) and value > 0):
        p.append(f"--timeout {obs!r} reads as {value}: GP refuses a value that is not finite and above 0")
    if expect["number"] is not None and value != expect["number"]:
        p.append(f"--timeout {obs!r} reads as {value}, want {expect['number']}")
    return p


AUTHOR_REFUSAL = {"token": "claims_author_unknown", "slug": SLUG, "stage": "claim", "mode": "checker"}


def author_refusal_problems(obs, _expect=None):
    """C-TRUTH-19: drive claim refuses with claims_author_unknown, runs no driver, writes no row."""
    p = drive_refusal_problems(dict(obs, ds_log=[], tree_same=True, cwd_empty=True), AUTHOR_REFUSAL)
    if obs["new_log"]:
        p.append(f"{len(obs['new_log'])} rows written")
    if not obs["jsonl_same"] and "the record's bytes changed" not in p:
        p.append("the record's bytes changed")
    return p


def facts_outside_problems(obs, expect):
    """C-TRUTH-19 (19h, section 4 item 11(b)): drive claim or drive test in checker mode on a --facts whose real path
    lies outside the root: drive's own refusal `inputs_outside: <the name as given>` (token, slug, stage, mode as
    drive_refusal_problems reads them), no driver run, nothing written, the record's bytes kept."""
    p = drive_refusal_problems(obs, expect)
    a = one_object(obs["stdout"])
    if a is not None and "error" in a and isinstance(a["error"], str):
        _token, _sep, detail = a["error"].partition(": ")
        if expect["name"] not in detail:
            p.append(f"error {a['error'][:160]!r} does not name the --facts as given ({expect['name']!r})")
    return p


def gp_resume_problems(obs, expect):
    """C-TRUTH-19 (19b-19d): drive <phase> --resume-only hands back the driver's own probe answer on IL(phase), whatever
    the facts file holds (expect: stage, il, sha, digest)."""
    p = []
    if obs["proc_exit"] != 0:
        p.append(f"process exit {obs['proc_exit']}, want 0")
    a = obs["answer"]
    if not isinstance(a, dict):
        return p + ["no answer object on stdout"]
    if "phase" in a:
        p.append(f"the answer carries phase {a['phase']!r}: drive's own object, not the driver's")
    p += _answer_keys(a, {"exit": 0, "slug": SLUG, "stage": expect["stage"], "mode": "resume-only", "skipped": False,
                          "input_hash": expect["digest"]})
    want = [{"path": n, "sha256": expect["sha"][n]} for n in expect["il"]]
    if "inputs" not in a or a["inputs"] != want:
        p.append(f"the probe's inputs are not IL({expect['stage']}) with its digests")
    if obs["new_log"]:
        p.append(f"{len(obs['new_log'])} rows written by a probe")
    if not obs["jsonl_same"]:
        p.append("the record's bytes changed on a probe")
    return p


PRED = {"gp_row": gp_row_problems, "gp_refusal": gp_refusal_problems, "gp_skip": gp_skip_problems,
        "drive_line": line_problems, "pass_through": pass_through_problems, "e2e_rows": e2e_rows_problems,
        "skip_round": skip_round_problems, "model_rows": model_rows_problems,
        "author_refusal": author_refusal_problems, "gp_resume": gp_resume_problems,
        "drive_refusal": drive_refusal_problems, "seconds": seconds_problems,
        "facts_outside": facts_outside_problems}


# ---- known-bad observations: good ones built from the doc, bad ones = good + the fixture's edits ----------------
def apply_edits(obj, edits):
    obj = copy.deepcopy(obj)
    for path, value in edits:
        keys = path.split(".")
        target = obj
        for k in keys[:-1]:
            target = target[int(k)] if isinstance(target, list) else target[k]
        last, delete = keys[-1], isinstance(value, dict) and value == {"$delete": True}
        if isinstance(target, list):
            i = int(last)
            if delete:
                del target[i]
            elif i == len(target):
                target.append(value)
            else:
                target[i] = value
        elif delete:
            del target[last]
        else:
            target[last] = value
    return obj


def _good_gp_row(expect):
    row = {"id": 1, "slug": SLUG, "stage": STAGE17, "status": expect["status"], "model": expect["model"]}
    answer = {"ok": expect["status"] == "pass", "exit": expect["exit"], "slug": SLUG, "stage": STAGE17,
              "mode": "checker", "skipped": False, "status": expect["status"], "row_id": 1}
    return {"proc_exit": expect["exit"], "answer": answer, "new_log": [dict(row)], "new_jsonl": [dict(row, op="gate")]}


_GOOD_REFUSAL = {"proc_exit": 2, "stdout": "", "new_log": [], "jsonl_same": True, "checker_ran": False}
_GOOD_SKIP = {"proc_exit": 0, "answer": {"ok": True, "exit": 0, "skipped": True, "mode": "checker", "stage": STAGE17,
                                          "slug": SLUG}, "new_log": [], "jsonl_same": True}
_STATIC_SHA = {n: hashlib.sha256(n.encode()).hexdigest() for n in static_il("handoff")}


def _good_e2e():
    answers = [{"ok": True, "exit": 0, "slug": SLUG, "stage": ph, "mode": "checker", "skipped": False,
                "status": "pass"} for ph in PHASES]
    rows = [{"id": i + 1, "slug": SLUG, "stage": ph, "status": "pass",
             "inputs": [{"path": n, "sha256": _STATIC_SHA[n]} for n in static_il(ph)]} for i, ph in enumerate(PHASES)]
    return ({"answers": answers, "proc_exits": [0] * 4, "new_log": rows},
            {"phases": PHASES, "il": {ph: static_il(ph) for ph in PHASES}, "sha": _STATIC_SHA})


def _good_skip_round():
    return {"answers": [{"ok": True, "exit": 0, "slug": SLUG, "stage": ph, "mode": "checker", "skipped": True}
                        for ph in PHASES], "proc_exits": [0] * 4, "new_log": [], "jsonl_same": True}


def _good_refusal_obs(expect, detail="planted fault"):
    answer = {"ok": False, "exit": 2, "phase": "drive", "error": f"{expect['token']}: {detail}"}
    answer.update({k: expect[k] for k in ("slug", "stage", "mode") if k in expect})
    return {"proc_exit": 2, "answer": answer, "stdout": None, "ds_log": [], "tree_same": True, "jsonl_same": True,
            "cwd_empty": True, "new_log": []}


def _printed(obs):
    obs = dict(obs)
    if obs["stdout"] is None:
        obs["stdout"] = json.dumps(obs["answer"]) + "\n"
    del obs["answer"]
    return obs


def _resume_expect(phase):
    names = static_il(phase)
    return {"stage": phase, "il": names, "sha": _STATIC_SHA,
            "digest": hashlib.sha256("\n".join(f"{n} {_STATIC_SHA[n]}" for n in names).encode()).hexdigest()}


def _good_gp_resume(phase="claim"):
    expect = _resume_expect(phase)
    answer = {"ok": False, "exit": 0, "slug": SLUG, "stage": phase, "mode": "resume-only", "skipped": False,
              "input_hash": expect["digest"], "inputs": [{"path": n, "sha256": _STATIC_SHA[n]} for n in expect["il"]]}
    return {"proc_exit": 0, "answer": answer, "new_log": [], "jsonl_same": True}


def _line_case_ctx(c):
    return line_ctx(STATIC_ROOT, STATIC_TG, c["phase"], c["mode"],
                    c["timeout"] if "timeout" in c else DEFAULT_TIMEOUT[c["phase"]],
                    c["force"] if "force" in c else False, fixtures=c["fixtures"] if "fixtures" in c else None,
                    id_pattern=c["id_pattern"] if "id_pattern" in c else None,
                    slug=c["slug"] if "slug" in c else None)


def bf_build(predicate, c):
    """(observation, expect) of one fixture case, or of the good observation when c names no edits."""
    edits = c["edits"] if "edits" in c else []
    if predicate == "gp_row":
        return apply_edits(_good_gp_row(c["expect"]), edits), c["expect"]
    if predicate == "gp_refusal":
        return apply_edits(_GOOD_REFUSAL, edits), None
    if predicate == "gp_skip":
        return apply_edits(_GOOD_SKIP, edits), None
    if predicate == "drive_line":
        ctx = _line_case_ctx(c)
        return mutate_line(good_line(ctx), c["mutate"] if "mutate" in c else [], STATIC_TG), ctx
    if predicate == "pass_through":
        observed = c["observed"] if "observed" in c else c["canned"]
        code = c["observed_exit"] if "observed_exit" in c else c["canned_exit"]
        return {"stdout": observed.encode("utf-8"), "exit": code}, {"stdout": c["canned"].encode("utf-8"),
                                                                   "exit": c["canned_exit"]}
    if predicate == "e2e_rows":
        obs, expect = _good_e2e()
        return apply_edits(obs, edits), expect
    if predicate == "skip_round":
        return apply_edits(_good_skip_round(), edits), None
    if predicate == "model_rows":
        return (c["observed"] if "observed" in c else c["expect"]), c["expect"]
    if predicate == "author_refusal":
        return _printed(apply_edits(_good_refusal_obs(AUTHOR_REFUSAL), edits)), None
    if predicate == "gp_resume":
        phase = c["phase"] if "phase" in c else "claim"
        return apply_edits(_good_gp_resume(phase), edits), _resume_expect(phase)
    if predicate == "drive_refusal":
        return _printed(apply_edits(_good_refusal_obs(c["expect"]), edits)), c["expect"]
    if predicate == "facts_outside":
        return _printed(apply_edits(_good_refusal_obs(c["expect"], detail=c["expect"]["name"]), edits)), c["expect"]
    if predicate == "seconds":
        return (c["observed"] if "observed" in c else c["good"]), c["expect"]
    raise AssertionError(predicate)


def bf_guard(fx, predicate):
    """R6, every run: each known-bad observation of this check reads bad, and its good twin (the same case with the
    planted change removed) reads good, so the check can say no and is not constant."""
    cases = [c for c in fx["bad_observations"] if c["predicate"] == predicate]
    assert cases, f"{fx['claim']}: no known-bad observation for the {predicate} check (R6)"
    check = PRED[predicate]
    for c in cases:
        good = {k: v for k, v in c.items() if k not in ("edits", "mutate", "observed", "observed_exit")}
        g_obs, g_expect = bf_build(predicate, good)
        assert check(g_obs, g_expect) == [], f"{fx['claim']} {c['id']}: the {predicate} check calls the good twin bad"
        b_obs, b_expect = bf_build(predicate, c)
        assert check(b_obs, b_expect), (f"{fx['claim']} {c['id']}: the {predicate} check passes a known-bad "
                                        f"observation ({c['why']}), so it cannot say no")


# ---- C-TRUTH-17 · the driver records --model on checker rows -----------------------------------------------------
def gp_run(g, flags, tail, stage=STAGE17):
    argv = [PY, "-I", GP, "--repo", g.root, "--slug", SLUG, "--stage", stage, "--input", SPEC, *flags]
    return run(argv + (["--", *tail] if tail is not None else []), g.cwd)


def gp_row_obs(g, before, p):
    after = store(g)
    return {"proc_exit": p.returncode, "answer": one_object(p.stdout), "new_log": new_log_rows(before, after),
            "new_jsonl": new_jsonl_rows(before, after)}


def gp_refusal_obs(g, before, p, sentinel=None):
    after = store(g)
    return {"proc_exit": p.returncode, "stdout": p.stdout.decode("utf-8", "replace"),
            "new_log": new_log_rows(before, after), "jsonl_same": after["jsonl"] == before["jsonl"],
            "checker_ran": bool(sentinel) and os.path.exists(sentinel)}


def sentinel_checker(g):
    sentinel = os.path.join(g.top, "checker-ran")
    return sentinel, [PY, "-c", f"open({sentinel!r}, 'a').write('x')"]


PASS_CHECKER = [PY, "-c", "pass"]
M1 = {"exit": 0, "status": "pass", "model": "acme-m1"}


def assert_model_twin(g):
    """The twin of a refused line: the same inputs with --model acme-m1 write one row whose model is acme-m1."""
    before = store(g)
    p = gp_run(g, ["--model", "acme-m1"], PASS_CHECKER)
    problems = gp_row_problems(gp_row_obs(g, before, p), M1)
    assert problems == [], (f"twin --model acme-m1 (checker mode) did not write its row: {problems}; "
                            f"stderr {base.stderr_text(p)[-300:]!r}")


def test_C_TRUTH_17_a_b_model_lands_on_its_own_run_only(tmp_path):
    """@claim C-TRUTH-17 · 17a, 17b. --model acme-m1 on a passing checker writes one row with model acme-m1 (spec
    line); the same inputs again with --force and no --model write a new row whose model is blank; both answers carry
    the same keys (the driver's JSON gains no key). Today RED: the driver refuses --model in checker mode."""
    bf_guard(F17, "gp_row")
    g = G(tmp_path)
    s0 = store(g)
    pa = gp_run(g, ["--model", "acme-m1"], PASS_CHECKER)
    oa = gp_row_obs(g, s0, pa)
    assert gp_row_problems(oa, M1) == [], (gp_row_problems(oa, M1), base.stderr_text(pa)[-300:])
    s1 = store(g)
    pb = gp_run(g, ["--force"], PASS_CHECKER)
    ob = gp_row_obs(g, s1, pb)
    blank = {"exit": 0, "status": "pass", "model": None}
    assert gp_row_problems(ob, blank) == [], gp_row_problems(ob, blank)
    assert sorted(oa["answer"]) == sorted(ob["answer"]), "the answer's keys differ with and without --model"


def test_C_TRUTH_17_i_resume_hit_with_model_writes_no_row(tmp_path):
    """@claim C-TRUTH-17 · 17i. 17a, then the same line without --force: a resume hit, skipped, no row, the
    record's bytes kept. Today RED: 17a is refused, so the second run is refused too."""
    bf_guard(F17, "gp_row")
    bf_guard(F17, "gp_skip")
    g = G(tmp_path)
    s0 = store(g)
    pa = gp_run(g, ["--model", "acme-m1"], PASS_CHECKER)
    oa = gp_row_obs(g, s0, pa)
    assert gp_row_problems(oa, M1) == [], (gp_row_problems(oa, M1), base.stderr_text(pa)[-300:])
    s1 = store(g)
    pi = gp_run(g, ["--model", "acme-m1"], PASS_CHECKER)
    s2 = store(g)
    obs = {"proc_exit": pi.returncode, "answer": one_object(pi.stdout), "new_log": new_log_rows(s1, s2),
           "jsonl_same": s2["jsonl"] == s1["jsonl"]}
    assert gp_skip_problems(obs) == [], gp_skip_problems(obs)


@pytest.mark.parametrize("case", F17["model_names"], ids=lambda c: c["id"])
def test_C_TRUTH_17_c_model_is_stripped(tmp_path, case):
    """@claim C-TRUTH-17 · 17c. --model with spaces, tabs or both around the name writes the row with the stripped
    name (acme-m1); spaces inside the name stay (acme  m1 is recorded as it came), and so do its case (Acme-M1) and
    its punctuation (vendor/model-5.1:beta): the strip takes edge whitespace and nothing else. Today RED: refused."""
    bf_guard(F17, "gp_row")
    g = G(tmp_path)
    s0 = store(g)
    p = gp_run(g, ["--model", case["model"]], PASS_CHECKER)
    obs = gp_row_obs(g, s0, p)
    want = {"exit": 0, "status": "pass", "model": case["row"]}
    assert gp_row_problems(obs, want) == [], (case["why"], gp_row_problems(obs, want), base.stderr_text(p)[-300:])


@pytest.mark.parametrize("code", F17["checker_exits"], ids=lambda c: f"17d_exit_{c}")
def test_C_TRUTH_17_d_model_never_turns_a_fail_into_a_pass(tmp_path, code):
    """@claim C-TRUTH-17 · 17d. --model m on a checker that exits 1, 2, 3 or 255: exit 1, status fail, model m (the
    status comes from the exit alone, and R-GATE-03 reads every non-zero code, 2 included, as a fail). Today RED:
    refused."""
    bf_guard(F17, "gp_row")
    g = G(tmp_path)
    s0 = store(g)
    p = gp_run(g, ["--model", "m"], [PY, "-c", f"raise SystemExit({code})"])
    obs = gp_row_obs(g, s0, p)
    want = {"exit": 1, "status": "fail", "model": "m"}
    assert gp_row_problems(obs, want) == [], (code, gp_row_problems(obs, want), base.stderr_text(p)[-300:])


@pytest.mark.parametrize("case", F17["bad_models"], ids=lambda c: c["id"])
def test_C_TRUTH_17_e_bad_model_refused_as_today(tmp_path, case):
    """@claim C-TRUTH-17 · 17e. An empty or blank M (spaces or a tab), an M with a line break inside it (each break
    str.splitlines() splits at: LF, CR, CRLF, VT, FF, FS, GS, RS, NEL, U+2028, U+2029), or --model given twice (two
    values, or one value twice): exit 2, empty stdout, no row, no checker run; its twin (--model acme-m1) writes its
    row. Today RED on the twin; the refusal holds."""
    bf_guard(F17, "gp_refusal")
    bf_guard(F17, "gp_row")
    g = G(tmp_path)
    sentinel, checker = sentinel_checker(g)
    s0 = store(g)
    p = gp_run(g, case["argv"], checker)
    obs = gp_refusal_obs(g, s0, p, sentinel)
    assert gp_refusal_problems(obs) == [], (case["why"], gp_refusal_problems(obs))
    assert_model_twin(g)


def test_C_TRUTH_17_j_every_run_records_its_own_model_with_no_same_model_refusal(tmp_path):
    """@claim C-TRUTH-17 · 17j. Three runs of one stage, each with --force: --model acme-m1, --model acme-m1 again,
    --model acme-m2: three rows holding acme-m1, acme-m1, acme-m2 (the spec says there is no same-model refusal, and
    --force never drops or keeps back the model). Today RED: refused."""
    bf_guard(F17, "gp_row")
    g = G(tmp_path)
    for i, model in enumerate(("acme-m1", "acme-m1", "acme-m2")):
        s0 = store(g)
        p = gp_run(g, ["--force", "--model", model], PASS_CHECKER)
        want = {"exit": 0, "status": "pass", "model": model}
        problems = gp_row_problems(gp_row_obs(g, s0, p), want)
        assert problems == [], (f"run {i + 1} (--force --model {model})", problems, base.stderr_text(p)[-300:])
    assert [r["model"] for r in store(g)["log"] if r["stage"] == STAGE17] == ["acme-m1", "acme-m1", "acme-m2"]


CASES_17F = [(c, beside) for c in F17["other_mode_flags"] for beside in (False, True)]


@pytest.mark.parametrize("case,beside", CASES_17F,
                         ids=[f"{c['id']}-{'beside_model' if b else 'alone'}" for c, b in CASES_17F])
def test_C_TRUTH_17_f_other_mode_flag_refused_in_checker_mode(tmp_path, case, beside):
    """@claim C-TRUTH-17 · 17f. In checker mode --independent-of, --status, --report-file, --expect-input-hash and
    --expect-input-stamp stay refused, alone and beside --model (valid values, so the mode is the only fault); the
    twin (--model acme-m1 alone) writes its row. Today RED on the twin; the refusal holds."""
    bf_guard(F17, "gp_refusal")
    bf_guard(F17, "gp_row")
    g = G(tmp_path)
    report = os.path.join(g.outside, "report.md")
    base.write_file(report, "verdict: pass\nfine\n")
    digest, stamp = base.expect_values(g.root, [SPEC])
    values = {"$REPORT": report, "$HASH": digest, "$STAMP": stamp}
    argv = [values[t] if t in values else t for t in case["argv"]]
    argv = (["--model", "acme-m1"] + argv) if beside else argv
    sentinel, checker = sentinel_checker(g)
    s0 = store(g)
    p = gp_run(g, argv, checker)
    obs = gp_refusal_obs(g, s0, p, sentinel)
    assert gp_refusal_problems(obs) == [], gp_refusal_problems(obs)
    assert_model_twin(g)


def test_C_TRUTH_17_g_resume_only_still_refuses_model(tmp_path):
    """@claim C-TRUTH-17 · 17g. --resume-only --model x: exit 2, empty stdout, no row (spec line); --resume-only
    alone answers the probe; a checker line with --model x writes its row. Today RED on the last half."""
    bf_guard(F17, "gp_refusal")
    bf_guard(F17, "gp_row")
    g = G(tmp_path)
    s0 = store(g)
    p = gp_run(g, ["--resume-only", "--model", "x"], None)
    obs = gp_refusal_obs(g, s0, p)
    assert gp_refusal_problems(obs) == [], gp_refusal_problems(obs)
    pt = gp_run(g, ["--resume-only"], None)
    a = one_object(pt.stdout)
    assert pt.returncode == 0 and a is not None and a["mode"] == "resume-only" and a["exit"] == 0, pt.stdout[:300]
    assert new_log_rows(s0, store(g)) == []
    s1 = store(g)
    pc = gp_run(g, ["--model", "x"], PASS_CHECKER)
    want = {"exit": 0, "status": "pass", "model": "x"}
    oc = gp_row_obs(g, s1, pc)
    assert gp_row_problems(oc, want) == [], (gp_row_problems(oc, want), base.stderr_text(pc)[-300:])


def test_C_TRUTH_17_h_inspection_still_needs_model(tmp_path):
    """@claim C-TRUTH-17 · 17h. --inspection without --model is refused (every other inspection flag valid, stage
    review-inspection); the same line with --model writes its inspection row (inspection mode unchanged); a checker
    line with --model writes its row. Today RED on the last half."""
    bf_guard(F17, "gp_refusal")
    bf_guard(F17, "gp_row")
    g = G(tmp_path)
    report = os.path.join(g.outside, "report.md")
    base.write_file(report, "verdict: pass\nfine\n")
    digest, stamp = base.expect_values(g.root, [SPEC])
    insp = ["--inspection", "--independent-of", "model-z", "--status", "pass", "--report-file", report,
            "--expect-input-hash", digest, "--expect-input-stamp", stamp]
    s0 = store(g)
    p = gp_run(g, insp, None, stage="review-inspection")
    obs = gp_refusal_obs(g, s0, p)
    assert gp_refusal_problems(obs) == [], gp_refusal_problems(obs)
    pt = gp_run(g, insp + ["--model", "model-y"], None, stage="review-inspection")
    a = one_object(pt.stdout)
    rows = new_log_rows(s0, store(g))
    assert pt.returncode == 0 and a is not None and a["exit"] == 0, (pt.stdout[:300], base.stderr_text(pt)[-300:])
    assert [(r["stage"], r["checker"], r["status"], r["model"]) for r in rows] == [
        ("review-inspection", "inspection", "pass", "model-y")], rows
    assert_model_twin(g)


# ---- C-TRUTH-18 · drive runs the driver with the script's list and flags -----------------------------------------
@pytest.mark.parametrize("row", F18["ds_rows"], ids=lambda r: r["id"])
def test_C_TRUTH_18_a_to_e_one_driver_run_with_the_script_list(tmp_path, row):
    """@claim C-TRUTH-18 · 18a-18e. On DS over G: one driver run whose argv is --repo R --slug acme --stage p, an
    --input per name of IL(p), in checker mode --timeout (given, else 1200 test/handoff, 600 claim/review), --force iff
    given, --model per C-TRUTH-19 (fresh facts: claim model-c, test model-t, review model-r, handoff none), then
    -- python3 -I <abs truth_gate.py> p with every flag the call gave and p takes (--fixtures and --id-pattern
    included, each with its value) and none p does not take, and the same --input list; resume-only: --resume-only, no
    --timeout, --force, --model or --. DS's bytes and exit pass through; R is untouched and drive's own working
    folder stays empty. The wider-list rows add a map-named test file outside tests/ and a nested fixture dotfile, so a
    list from elsewhere misses a name; the fixtures-flag rows move the known-bad folder and give --fixtures, so a list
    or a tail from the default folder misses every fixture. Today RED: truth_gate.py does not exist."""
    bf_guard(F18, "drive_line")
    bf_guard(F18, "pass_through")
    g = G(tmp_path)
    canned = ds_canned()
    tg, log = make_ds(g.top, canned, 0)
    phase, mode = row["phase"], row["mode"]
    setup = row["setup"] if "setup" in row else None
    fixtures = row["fixtures"] if "fixtures" in row else None
    id_pattern = row["id_pattern"] if "id_pattern" in row else None
    if setup == "wider_list":
        assert phase != "claim", "IL(claim) never grows"
        g.widen()
    elif setup == "moved_fixtures":
        assert fixtures == MOVED_DIR, row
        g.move_fixtures()
    else:
        assert setup is None, row
    il = disk_il(g.root, phase, fixtures=fixtures or FIXDIR)
    extra_names = sorted(set(il) - set(static_il(phase, fixtures or FIXDIR)))
    assert extra_names == (["checks/test_more.py", f"{FIXDIR}/deep/.keep"] if setup == "wider_list" else []), (
        "IL differs from the names the test wrote", extra_names)
    assert set(static_il(phase, fixtures or FIXDIR)) <= set(il)
    before = snapshot(g.root)
    p = drive(tg, g, phase, row["extra"], flags=g.flags(phase, fixtures=fixtures, id_pattern=id_pattern))
    lines = ds_lines(log)
    assert len(lines) == 1, f"drive ran the driver {len(lines)} times (stdout {p.stdout[:300]!r})"
    ctx = line_ctx(g.root, tg, phase, mode, row["timeout"], row["force"], il=il, fixtures=fixtures,
                   id_pattern=id_pattern)
    assert line_problems(lines[0], ctx) == [], line_problems(lines[0], ctx)
    obs = {"stdout": p.stdout, "exit": p.returncode}
    assert pass_through_problems(obs, {"stdout": canned, "exit": 0}) == [], pass_through_problems(
        obs, {"stdout": canned, "exit": 0})
    assert snapshot(g.root) == before, "drive changed a file under R"
    assert os.listdir(g.cwd) == [], f"drive wrote into its working folder: {os.listdir(g.cwd)}"


@pytest.mark.parametrize("row", F18["marker_rows"], ids=lambda r: r["id"])
def test_C_TRUTH_18_f_driver_answer_passes_through_byte_for_byte(tmp_path, row):
    """@claim C-TRUTH-18 · 18f. DS printing a marker object (some with a note on its stderr, one with a non-ASCII text
    and a CRLF end) with exit 0, 1 or 2: drive prints exactly those stdout bytes and exits with that code, whichever
    phase and mode; nothing under R or in its working folder changes (kills a rewrapped, re-encoded or stderr-merged
    answer and a folded exit). The driver's stderr is the spec's silence: not asserted. Today RED: truth_gate.py does
    not exist."""
    bf_guard(F18, "pass_through")
    g = G(tmp_path)
    canned = row["stdout"].encode("utf-8")
    err = row["stderr"].encode("utf-8") if "stderr" in row else b""
    tg, log = make_ds(g.top, canned, row["exit"], err)
    before = snapshot(g.root)
    p = drive(tg, g, row["phase"], row["extra"])
    assert len(ds_lines(log)) == 1, f"drive ran the driver {len(ds_lines(log))} times"
    obs, want = {"stdout": p.stdout, "exit": p.returncode}, {"stdout": canned, "exit": row["exit"]}
    assert pass_through_problems(obs, want) == [], pass_through_problems(obs, want)
    assert snapshot(g.root) == before, "drive changed a file under R"
    assert os.listdir(g.cwd) == [], f"drive wrote into its working folder: {os.listdir(g.cwd)}"


def _e2e_rows(rows):
    return [dict(r, inputs=json.loads(r["inputs"])) for r in rows]


def test_C_TRUTH_18_g_real_driver_end_to_end_then_every_phase_skipped(tmp_path):
    """@claim C-TRUTH-18 · 18g. The real driver: drive claim, test, review, handoff on G each exit 0 with rows claim,
    test, review, handoff of slug acme whose inputs are IL(p) with the digests on disk; the four again are each
    skipped and write no row. The end-to-end positive control. Today RED: truth_gate.py does not exist."""
    bf_guard(F18, "e2e_rows")
    bf_guard(F18, "skip_round")
    g = G(tmp_path)
    require_tg()
    expect = {"phases": PHASES, "il": {ph: disk_il(g.root, ph) for ph in PHASES},
              "sha": {n: g.sha(n) for n in disk_il(g.root, "handoff")}}  # read before the run (claims 0.4)
    assert expect["il"] == {ph: static_il(ph) for ph in PHASES}, "G's IL differs from the names the test wrote"
    s0 = store(g)
    runs = [drive(TG, g, ph) for ph in PHASES]
    s1 = store(g)
    obs = {"answers": [one_object(p.stdout) for p in runs], "proc_exits": [p.returncode for p in runs],
           "new_log": _e2e_rows(new_log_rows(s0, s1))}
    assert e2e_rows_problems(obs, expect) == [], (e2e_rows_problems(obs, expect),
                                                  [p.stdout[:300] for p in runs])
    again = [drive(TG, g, ph) for ph in PHASES]
    s2 = store(g)
    obs2 = {"answers": [one_object(p.stdout) for p in again], "proc_exits": [p.returncode for p in again],
            "new_log": new_log_rows(s1, s2), "jsonl_same": s2["jsonl"] == s1["jsonl"]}
    assert skip_round_problems(obs2) == [], skip_round_problems(obs2)
    assert os.listdir(g.cwd) == [], f"drive wrote into its working folder: {os.listdir(g.cwd)}"


def test_C_TRUTH_18_h_fixtures_folder_flag_reaches_the_checker(tmp_path):
    """@claim C-TRUTH-18 · 18h. G's fixtures moved to fx/kb (map rebuilt, facts rebound, move uncommitted): drive test
    --fixtures fx/kb exits 0 with one test row whose inputs are IL(test) under fx/kb. Today RED: truth_gate.py does
    not exist."""
    bf_guard(F18, "e2e_rows")
    g = G(tmp_path)
    g.move_fixtures()
    require_tg()
    il = disk_il(g.root, "test", fixtures=MOVED_DIR)
    assert [n for n in il if n.startswith(f"{MOVED_DIR}/")] == [f"{MOVED_DIR}/C-ACME-01.json",
                                                                 f"{MOVED_DIR}/C-ACME-02.json"], il
    expect = {"phases": ("test",), "il": {"test": il}, "sha": {n: g.sha(n) for n in il}}  # read before the run
    s0 = store(g)
    p = drive(TG, g, "test", flags=g.flags("test", fixtures=MOVED_DIR))
    s1 = store(g)
    obs = {"answers": [one_object(p.stdout)], "proc_exits": [p.returncode], "new_log": _e2e_rows(new_log_rows(s0, s1))}
    assert e2e_rows_problems(obs, expect) == [], (e2e_rows_problems(obs, expect), p.stdout[:300])


@pytest.mark.parametrize("row", F18["stray_rows"], ids=lambda r: r["id"])
def test_C_TRUTH_18_i_a_flag_the_phase_does_not_take_never_reaches_its_checker(tmp_path, row):
    """@claim C-TRUTH-18 · 18i. G's flags for a phase plus one flag drive knows and that phase's checker does not take
    (--id-pattern on review or handoff, --test-command on claim or review, --handoff on claim, test or review,
    --fixtures on claim; one probe each on claim and review). The spec forwards to the checker only the flags its
    requirement and list name and lets no driver usage refusal reach a relay, so two outcomes pass: drive answers the
    flag itself (one object, error 'usage: ...', exit 2, no driver run, nothing written), or it runs the driver once
    with exactly the line C-TRUTH-18 names (IL(p) unchanged by the stray flag, no stray flag in the checker part) and
    passes the bytes through. A line that carries the flag on to the checker, or grows the list with its value, is the
    one outcome both readings refuse. Today RED: truth_gate.py does not exist."""
    bf_guard(F18, "drive_line")
    bf_guard(F20, "drive_refusal")
    g = G(tmp_path)
    seed_row(g)
    canned = ds_canned()
    tg, log = make_ds(g.top, canned, 0)
    phase, mode = row["phase"], row["mode"]
    il = disk_il(g.root, phase)
    tree0, jsonl0 = snapshot(g.root), base.jsonl_bytes(g.root)
    p = drive(tg, g, phase, ["--resume-only"] if mode == "resume-only" else [],
              flags=g.flags(phase) + [row["flag"], row["value"]])
    lines = ds_lines(log)
    assert len(lines) <= 1, f"drive ran the driver {len(lines)} times (stdout {p.stdout[:300]!r})"
    if lines:
        ctx = line_ctx(g.root, tg, phase, mode, DEFAULT_TIMEOUT[phase], False, il=il)
        assert line_problems(lines[0], ctx) == [], (row["why"], line_problems(lines[0], ctx))
        obs = {"stdout": p.stdout, "exit": p.returncode}
        assert pass_through_problems(obs, {"stdout": canned, "exit": 0}) == [], pass_through_problems(
            obs, {"stdout": canned, "exit": 0})
        assert snapshot(g.root) == tree0, "drive changed a file under R"
        assert base.jsonl_bytes(g.root) == jsonl0, "the record's bytes changed"
        assert os.listdir(g.cwd) == [], f"drive wrote into its working folder: {os.listdir(g.cwd)}"
    else:
        obs = {"proc_exit": p.returncode, "stdout": p.stdout.decode("utf-8", "replace"), "ds_log": [],
               "tree_same": snapshot(g.root) == tree0, "jsonl_same": base.jsonl_bytes(g.root) == jsonl0,
               "cwd_empty": os.listdir(g.cwd) == []}
        assert drive_refusal_problems(obs, {"token": "usage"}) == [], (row["why"],
                                                                       drive_refusal_problems(obs, {"token": "usage"}))


# ---- shared by C-TRUTH-19 and C-TRUTH-20: plant one fault in G ----------------------------------------------------
def apply_setup(g, setup):
    """Plant one fault in G; returns the function that takes it out again."""
    if setup is None:
        return lambda: None
    rel = setup["path"]
    full = g.path(rel)
    original = g.read_bytes(rel)

    def restore():
        if os.path.lexists(full):
            os.remove(full)
        with open(full, "wb") as f:
            f.write(original)

    op = setup["op"]
    if op == "remove":
        os.remove(full)
    elif op == "write":
        g.write(rel, setup["text"])
    elif op == "append":
        g.append(rel, setup["text"])
    elif op == "link_outside":
        moved = os.path.join(g.outside, os.path.basename(rel))
        shutil.move(full, moved)
        os.symlink(moved, full)
    else:
        raise AssertionError(op)
    return restore


# ---- C-TRUTH-19 · a row's model comes from a fresh facts file only ------------------------------------------------
def triples(rows):
    return [[r["stage"], r["model"], r["status"]] for r in rows]


def drive_rows(g, phases, extra=()):
    """Run drive per phase on the real driver; (processes, new LOG rows, new record rows)."""
    s0 = store(g)
    procs = [drive(TG, g, ph, extra) for ph in phases]
    s1 = store(g)
    for ph, p in zip(phases, procs):  # claims 0.1: every TG row compares the process exit with the answer's exit
        a = one_object(p.stdout)
        assert a is not None and "exit" in a and a["exit"] == p.returncode, (ph, p.returncode, p.stdout[:300])
    return procs, new_log_rows(s0, s1), new_jsonl_rows(s0, s1)


def assert_models(log_rows, jsonl_rows, want):
    assert model_rows_problems(triples(log_rows), want) == [], model_rows_problems(triples(log_rows), want)
    assert jsonl_rows is not None, "the record was rewritten, not appended to"
    assert model_rows_problems(triples(jsonl_rows), want) == [], "the record lines disagree with LOG"


def author_refusal_obs(g, before, p):
    after = store(g)
    return {"proc_exit": p.returncode, "stdout": p.stdout.decode("utf-8", "replace"),
            "new_log": new_log_rows(before, after), "jsonl_same": after["jsonl"] == before["jsonl"]}


def resume_obs(g, before, p):
    after = store(g)
    return {"proc_exit": p.returncode, "answer": one_object(p.stdout), "new_log": new_log_rows(before, after),
            "jsonl_same": after["jsonl"] == before["jsonl"]}


def resume_expect(g, phase):
    names = disk_il(g.root, phase)
    digest, _rows = base.oracle_inputs(g.root, names)
    return {"stage": phase, "il": names, "sha": {n: g.sha(n) for n in names}, "digest": digest}


def assert_probes_answered(g, phases):
    """Resume-only never refuses on facts (R-TRUTH-10): each phase's probe answers with the driver's own object on
    IL(phase) and writes nothing. A probe reads `skipped: false` only while no passing row sits on the same inputs, so
    a test runs these BEFORE any row (claims 0.4)."""
    for ph in phases:
        expect = resume_expect(g, ph)  # read before the run
        s0 = store(g)
        pr = drive(TG, g, ph, ["--resume-only"])
        obs = resume_obs(g, s0, pr)
        assert gp_resume_problems(obs, expect) == [], (ph, gp_resume_problems(obs, expect), pr.stdout[:300])


def assert_claim_refused(g):
    """drive claim in checker mode: claims_author_unknown, no driver run, no row, the record's bytes kept."""
    s0 = store(g)
    assert s0["jsonl"], "no record bytes to keep (seed_row first)"
    p = drive(TG, g, "claim")
    obs = author_refusal_obs(g, s0, p)
    assert author_refusal_problems(obs) == [], (author_refusal_problems(obs), p.stdout[:300])


def assert_blank_test_and_review_rows(g, finding=None):
    """drive test and drive review on G now: both rows name no model, and the review row fails (its checker finds the
    facts file wanting; `finding`, when given, appears in its report)."""
    procs, rows, recs = drive_rows(g, ("test", "review"))
    assert_models(rows, recs, [["test", None, None], ["review", None, "fail"]])
    assert procs[1].returncode == 1, procs[1].stdout[:300]
    if finding is not None:
        assert finding in rows[1]["report"], rows[1]["report"][:400]


def test_C_TRUTH_19_a_rows_name_claims_tests_and_review_authors(tmp_path):
    """@claim C-TRUTH-19 · 19a. The real driver on G: rows claim model-c, test model-t, review model-r, handoff
    blank, each passing. Today RED: truth_gate.py does not exist."""
    bf_guard(F19, "model_rows")
    g = G(tmp_path)
    require_tg()
    procs, rows, recs = drive_rows(g, PHASES)
    assert [p.returncode for p in procs] == [0, 0, 0, 0], [p.stdout[:200] for p in procs]
    assert_models(rows, recs, [["claim", "model-c", "pass"], ["test", "model-t", "pass"],
                               ["review", "model-r", "pass"], ["handoff", None, "pass"]])


@pytest.mark.parametrize("case", F19["stale_edits"], ids=lambda c: c["id"])
def test_C_TRUTH_19_b_a_file_edited_after_the_facts(tmp_path, case):
    """@claim C-TRUTH-19 · 19b. G + one file the facts are bound to edited after them (a map-named test file, the
    claims doc, a known_bad fixture, a second map-named test file outside tests/): every phase's resume-only probe
    still answers (they run first, before any row); drive claim names model-c, or is refused claims_author_unknown
    when the claims doc itself changed; the test row is blank; the review row is blank and fails on facts_stale.
    Today RED: truth_gate.py does not exist."""
    for predicate in ("model_rows", "author_refusal", "gp_resume"):
        bf_guard(F19, predicate)
    g = G(tmp_path)
    if "widen" in case:
        g.widen()
    seed_row(g)
    apply_setup(g, case["setup"])
    require_tg()
    assert_probes_answered(g, PHASES)
    if case["claim"] == "refused":
        assert_claim_refused(g)
    else:
        _procs, rows, recs = drive_rows(g, ("claim",))
        assert_models(rows, recs, [["claim", "model-c", "pass"]])
    assert_blank_test_and_review_rows(g, "facts_stale")


def test_C_TRUTH_19_c_no_facts_file(tmp_path):
    """@claim C-TRUTH-19 · 19c. G minus the facts file: drive claim --resume-only and drive test --resume-only still
    answer (first, before any row; the review and handoff lists name the facts file, so they are 20's missing-input
    rows); the test row is blank; drive claim refuses claims_author_unknown with no row and the record's bytes kept.
    Today RED: truth_gate.py does not exist."""
    for predicate in ("model_rows", "author_refusal", "gp_resume"):
        bf_guard(F19, predicate)
    g = G(tmp_path)
    seed_row(g)
    os.remove(g.path(FACTS))
    require_tg()
    assert_probes_answered(g, ("claim", "test"))
    _procs, rows, recs = drive_rows(g, ("test",))
    assert_models(rows, recs, [["test", None, None]])  # the claim names the model only
    assert_claim_refused(g)


@pytest.mark.parametrize("case", F19["invalid_facts"], ids=lambda c: c["id"])
def test_C_TRUTH_19_d_invalid_facts_refuse_claim_and_blank_the_rows(tmp_path, case):
    """@claim C-TRUTH-19 · 19d. An invalid facts file (bound.claims still the claims doc's digest): every phase's
    resume-only probe still answers (first); drive claim refuses claims_author_unknown (no row); the test row and the
    review row name no model, and the review row fails. Today RED: truth_gate.py does not exist."""
    for predicate in ("model_rows", "author_refusal", "gp_resume"):
        bf_guard(F19, predicate)
    g = G(tmp_path)
    seed_row(g)
    if "text" in case:
        g.write(FACTS, case["text"])
    else:
        bad = apply_edits(g.facts_obj(), case["edits"])
        if "bound" in bad:
            assert bad["bound"]["claims"] == g.sha(CLAIMS), "the B_f must keep bound.claims (validity alone refuses)"
        g.write(FACTS, canonical(bad))
    require_tg()
    assert_probes_answered(g, PHASES)
    assert_claim_refused(g)
    assert_blank_test_and_review_rows(g)


def test_C_TRUTH_19_e_claims_doc_edited_after_the_facts(tmp_path):
    """@claim C-TRUTH-19 · 19e. The claims doc edited after the facts: drive claim refuses claims_author_unknown and
    writes no row (spec line); the doc's bytes put back, drive claim writes its row with model-c; the doc edited
    again (not committed) and the facts bound to the new bytes, drive claim writes a second row with model-c: the
    test is the bytes on disk, nothing sticks. Today RED: truth_gate.py does not exist."""
    bf_guard(F19, "author_refusal")
    bf_guard(F19, "model_rows")
    g = G(tmp_path)
    seed_row(g)
    original = g.read_bytes(CLAIMS)
    g.append(CLAIMS, "\nEdited after the facts.\n")
    require_tg()
    assert_claim_refused(g)
    with open(g.path(CLAIMS), "wb") as f:
        f.write(original)
    _procs, rows, recs = drive_rows(g, ("claim",))
    assert_models(rows, recs, [["claim", "model-c", "pass"]])
    g.append(CLAIMS, "\nEdited again, and the facts rebound to these bytes.\n")
    g.write(FACTS, canonical(g.facts_obj()))
    _procs, rows, recs = drive_rows(g, ("claim",))
    assert_models(rows, recs, [["claim", "model-c", "pass"]])


@pytest.mark.parametrize("case", F19["map_faults"], ids=lambda c: c["id"])
def test_C_TRUTH_19_f_drive_claim_never_reads_the_map(tmp_path, case):
    """@claim C-TRUTH-19 · 19f. The map deleted (or no map object at all): drive claim exits 0 with a claim row
    naming model-c. Today RED: truth_gate.py does not exist."""
    bf_guard(F19, "model_rows")
    g = G(tmp_path)
    if case["text"] is None:
        os.remove(g.path(MAP))
    else:
        g.write(MAP, case["text"])
    require_tg()
    procs, rows, recs = drive_rows(g, ("claim",))
    a = one_object(procs[0].stdout)
    assert procs[0].returncode == 0 and a is not None and a["exit"] == 0, procs[0].stdout[:300]
    assert_models(rows, recs, [["claim", "model-c", "pass"]])


NAME_CASES = [  # 19g: (id, models the valid fresh file names, the model each of claim/test/review rows reads)
    ("padded_names", {"claims": " model-c ", "tests": "  model-t", "review": "model-r  "},
     ("model-c", "model-t", "model-r")),
    ("two_lane_review", {"review": "model-r+model-x"}, ("model-c", "model-t", "model-r+model-x")),
]


@pytest.mark.parametrize("case", NAME_CASES, ids=lambda c: c[0])
def test_C_TRUTH_19_g_a_valid_model_name_lands_as_the_file_names_it(tmp_path, case):
    """@claim C-TRUTH-19 · 19g. A valid, fresh facts file naming ' model-c ', '  model-t' and 'model-r  ' (padded: the
    rows read the trimmed names, no phase refused), or a two-lane review 'model-r+model-x' (the review row names the
    whole of it). Today RED: truth_gate.py does not exist."""
    bf_guard(F19, "model_rows")
    _id, names, want = case
    g = G(tmp_path)
    facts = g.facts_obj()
    facts["models"].update(names)
    g.write(FACTS, canonical(facts))
    require_tg()
    procs, rows, recs = drive_rows(g, ("claim", "test", "review"))
    assert [p.returncode for p in procs] == [0, 0, 0], [p.stdout[:200] for p in procs]
    assert_models(rows, recs, [["claim", want[0], "pass"], ["test", want[1], "pass"], ["review", want[2], "pass"]])


# ---- C-TRUTH-19 · section 4 item 11 (b) and (d): the owner's picks ---------------------------------------------------
LINK_DIR = "linked"  # the in-root folder the `link` shape points outside


def facts_outside_name(g, shape):
    """G's facts file (valid and fresh: byte for byte the file G holds) copied outside R; the --facts name as given:
    `absolute` is the absolute path of the copy, `link` a relative name through an in-root folder that links to the
    folder holding the copy (a name that looks inside R and whose real path lies outside it)."""
    shutil.copyfile(g.path(FACTS), os.path.join(g.outside, "facts.json"))
    if shape == "absolute":
        return os.path.join(g.outside, "facts.json")
    assert shape == "link", shape
    os.symlink(g.outside, g.path(LINK_DIR))
    return f"{LINK_DIR}/facts.json"


def facts_flags(g, phase, name):
    """G's drive flags for `phase`, with --facts set to `name`."""
    return edit_flags(g.flags(phase), {"--facts": name}, [])


@pytest.mark.parametrize("phase", ("claim", "test"))
@pytest.mark.parametrize("case", F19["facts_outside"], ids=lambda c: c["id"])
def test_C_TRUTH_19_h_facts_outside_the_root_is_refused_inputs_outside(tmp_path, case, phase):
    """@claim C-TRUTH-19 · 19h. §4 item 11(b). Checker-mode drive claim and drive test with a --facts whose real path
    lies outside the root, in two shapes (an absolute path outside it; a relative name through an in-root folder that
    links outside): exit 2, one object {ok false, exit 2, phase drive, slug, stage, mode checker, error
    'inputs_outside: <the name as given>'}, the driver never runs (DS log empty), nothing written under R, the
    record's bytes (`.truth/ledger.jsonl`) kept. EXPECTED RED on the build: the build reads the outside facts and
    runs the driver. Today RED: truth_gate.py does not exist."""
    bf_guard(F19, "facts_outside")
    g = G(tmp_path)
    seed_row(g)
    canned = ds_canned()
    tg, log = make_ds(g.top, canned, 0)
    name = facts_outside_name(g, case["shape"])
    flags = facts_flags(g, phase, name)
    tree0, jsonl0 = snapshot(g.root), base.jsonl_bytes(g.root)
    p, ds = run_value(g, tg, log, phase, (), flags=flags)
    obs = refusal_obs(g, p, ds, tree0, jsonl0)
    expect = {"token": "inputs_outside", "slug": SLUG, "stage": phase, "mode": "checker", "name": name}
    found = facts_outside_problems(obs, expect)
    assert found == [], (case["why"], found, f"answer {obs['stdout'][:200]!r}, driver runs {len(ds)}")


def facts_sibling_name(g, shape):
    """G's facts file (valid and fresh) copied into a SIBLING folder of R whose name starts with R's name
    (`<R>-x`, beside the test's own root): its real path lies outside R although the path text starts with R's path.
    The --facts name as given: `sibling_absolute` the absolute path of the copy, `sibling_dotdot` the relative name
    `../<rootname>-x/facts.json`, which the gate reads against R."""
    sib = g.root + "-x"
    os.makedirs(sib)
    shutil.copyfile(g.path(FACTS), os.path.join(sib, "facts.json"))
    real_sib, real_root = os.path.realpath(sib), os.path.realpath(g.root)
    assert real_sib.startswith(real_root) and not real_sib.startswith(real_root + os.sep), (real_sib, real_root)
    if shape == "sibling_absolute":
        return os.path.join(sib, "facts.json")
    assert shape == "sibling_dotdot", shape
    return f"../{os.path.basename(g.root)}-x/facts.json"


@pytest.mark.parametrize("phase", ("claim", "test"))
@pytest.mark.parametrize("case", F19["facts_sibling"], ids=lambda c: c["id"])
def test_C_TRUTH_19_k_facts_in_a_sibling_folder_sharing_the_roots_name_prefix_is_refused(tmp_path, case, phase):
    """@claim C-TRUTH-19 · 19k. §4 item 11(b). Checker-mode drive claim and drive test with a --facts in a SIBLING
    folder of the root whose name starts with the root's name (`<R>-x/facts.json`, once as an absolute path and once as
    `../<rootname>-x/facts.json`): its real path lies outside the root, so exit 2, one object {ok false, exit 2, phase
    drive, slug, stage, mode checker, error 'inputs_outside: <the name as given>'}, the driver never runs (DS log
    empty), nothing written under R, the record's bytes kept. Kills a path-prefix test that drops the separator
    (`startswith(root)` for `startswith(root + os.sep)`)."""
    bf_guard(F19, "facts_outside")
    g = G(tmp_path)
    seed_row(g)
    canned = ds_canned()
    tg, log = make_ds(g.top, canned, 0)
    name = facts_sibling_name(g, case["shape"])
    flags = facts_flags(g, phase, name)
    tree0, jsonl0 = snapshot(g.root), base.jsonl_bytes(g.root)
    p, ds = run_value(g, tg, log, phase, (), flags=flags)
    obs = refusal_obs(g, p, ds, tree0, jsonl0)
    expect = {"token": "inputs_outside", "slug": SLUG, "stage": phase, "mode": "checker", "name": name}
    found = facts_outside_problems(obs, expect)
    assert found == [], (case["why"], found, f"answer {obs['stdout'][:200]!r}, driver runs {len(ds)}")


@pytest.mark.parametrize("phase", ("claim", "test"))
@pytest.mark.parametrize("case", F19["facts_outside"], ids=lambda c: c["id"])
def test_C_TRUTH_19_i_resume_only_never_refuses_on_facts_outside_the_root(tmp_path, case, phase):
    """@claim C-TRUTH-19 · 19i. §4 item 11(b) twin. The same outside --facts under --resume-only (drive claim, drive
    test): resume-only never refuses on facts, so drive reaches the driver once (a resume-only line for the phase)
    and passes the driver's bytes and exit through, as before the pick. Today RED: truth_gate.py does not exist."""
    g = G(tmp_path)
    seed_row(g)
    canned = ds_canned()
    tg, log = make_ds(g.top, canned, 0)
    name = facts_outside_name(g, case["shape"])
    tree0 = snapshot(g.root)
    p, lines = run_value(g, tg, log, phase, ["--resume-only"], flags=facts_flags(g, phase, name))
    assert len(lines) == 1, f"{len(lines)} driver runs (stdout {p.stdout[:300]!r})"
    head, _tail, dashed = split_line(lines[0])
    hm, _ = flag_pairs(head, HEAD_SWITCHES)
    assert hm["--stage"] == [phase] and "--resume-only" in hm and not dashed, lines[0]
    assert pass_through_problems({"stdout": p.stdout, "exit": p.returncode}, {"stdout": canned, "exit": 0}) == []
    assert snapshot(g.root) == tree0, "a file under R changed"


def test_C_TRUTH_19_i_an_absolute_facts_inside_the_root_still_names_its_authors(tmp_path):
    """@claim C-TRUTH-19 · 19i. §4 item 11(b) twin. An absolute --facts INSIDE the root reads as its repo-relative path
    (as before the pick): the real driver, checker mode: drive claim writes a row naming model-c and drive test a row
    naming model-t, each passing. Today RED: truth_gate.py does not exist."""
    bf_guard(F19, "model_rows")
    g = G(tmp_path)
    require_tg()
    name = g.path(FACTS)
    assert os.path.isabs(name) and os.path.realpath(name).startswith(g.root + os.sep), name
    s0 = store(g)
    procs = [drive(TG, g, ph, (), flags=facts_flags(g, ph, name)) for ph in ("claim", "test")]
    s1 = store(g)
    assert [p.returncode for p in procs] == [0, 0], [p.stdout[:300] for p in procs]
    assert_models(new_log_rows(s0, s1), new_jsonl_rows(s0, s1), [["claim", "model-c", "pass"],
                                                                 ["test", "model-t", "pass"]])


def test_C_TRUTH_19_j_a_test_file_the_map_gained_makes_the_facts_stale(tmp_path):
    """@claim C-TRUTH-19 · 19j. §4 item 11(d). Facts that bind every file correctly, then the map gains a new test
    file (named in the map, present on disk, absent from `bound.tests`): every resume-only probe still answers (first);
    drive claim still writes its row naming model-c (it never reads the map); drive test writes a row naming no model
    (the facts are stale: section 0.1 'fresh' asks every map-named test file in `bound.tests`). Today RED:
    truth_gate.py does not exist."""
    for predicate in ("model_rows", "gp_resume"):
        bf_guard(F19, predicate)
    g = G(tmp_path)
    seed_row(g)
    more = "checks/test_more.py"
    bound0 = json.loads(g.read_bytes(FACTS))["bound"]["tests"]
    g.write(more, 'def test_C_ACME_02_also_reads_red():\n    """@claim C-ACME-02"""\n    assert False\n')
    g.build_map(tests=(TEST_FILE, more))  # the facts stay as they were: bound to the old list only
    assert more in g.map_names()[0] and os.path.isfile(g.path(more)), g.map_names()
    assert more not in bound0 and json.loads(g.read_bytes(FACTS))["bound"]["tests"] == bound0
    require_tg()
    assert_probes_answered(g, ("claim", "test"))
    _procs, rows, recs = drive_rows(g, ("claim",))
    assert_models(rows, recs, [["claim", "model-c", "pass"]])
    _procs, rows, recs = drive_rows(g, ("test",))
    assert_models(rows, recs, [["test", None, None]])


# ---- C-TRUTH-20 · drive answers every fault itself with one object ------------------------------------------------
def edit_flags(flags, set_values, drop, dangle=None):
    """G's flags with some values set, some flags (each with its value) dropped, and `dangle` (when given) added last
    with no value."""
    out = list(flags)
    for f, v in set_values.items():
        out[out.index(f) + 1] = v
    for f in drop:
        i = out.index(f)
        del out[i:i + 2]
    if dangle is not None:
        out.append(dangle)
    return out


def run_value(g, tg, log, phase, extra=(), flags=None, flags_first=False, phase_after=None):
    """One drive run: (the process, the driver lines DS logged for this run alone)."""
    n0 = len(ds_lines(log))
    p = drive(tg, g, phase, extra, flags=flags, flags_first=flags_first, phase_after=phase_after)
    return p, ds_lines(log)[n0:]


def refusal_obs(g, p, ds, tree0, jsonl0):
    return {"proc_exit": p.returncode, "stdout": p.stdout.decode("utf-8", "replace"), "ds_log": ds,
            "tree_same": snapshot(g.root) == tree0, "jsonl_same": base.jsonl_bytes(g.root) == jsonl0,
            "cwd_empty": os.listdir(g.cwd) == []}


def handed_on_problems(g, p, ds, canned, ctx, tree0):
    """Why a drive run that must reach the driver did not do it right: exactly one DS line that is the line C-TRUTH-18
    names for ctx, DS's bytes and exit passed through, nothing written under R or in drive's folder; [] when it did."""
    if len(ds) != 1:
        return [f"{len(ds)} driver runs (stdout {p.stdout[:160]!r})"]
    found = line_problems(ds[0], ctx)
    found += pass_through_problems({"stdout": p.stdout, "exit": p.returncode}, {"stdout": canned, "exit": 0})
    if snapshot(g.root) != tree0:
        found.append("a file under R changed")
    if os.listdir(g.cwd) != []:
        found.append("a file appeared in the caller's folder")
    return found


def forwarded_timeout(line):
    """The one --timeout value the head of a driver line carries; None when it carries none or several."""
    head, _tail, _dashed = split_line(line)
    hm, _problems = flag_pairs(head, HEAD_SWITCHES)
    vs = hm["--timeout"] if "--timeout" in hm else []
    return vs[0] if len(vs) == 1 else None


def assert_twin(g, tg, log, canned, twin):
    """The fault taken out (twin: phase, extra, mode): drive reaches the driver once and passes its answer through."""
    pt, lines = run_value(g, tg, log, twin["phase"], twin["extra"])
    assert len(lines) == 1, f"the twin (fault taken out) reached the driver {len(lines)} times: {pt.stdout[:300]!r}"
    head, _tail, dashed = split_line(lines[0])
    hm, _ = flag_pairs(head, HEAD_SWITCHES)
    assert hm["--stage"] == [twin["phase"]] and dashed == (twin["mode"] == "checker"), lines[0]
    assert ("--resume-only" in hm) == (twin["mode"] == "resume-only"), lines[0]
    assert pass_through_problems({"stdout": pt.stdout, "exit": pt.returncode}, {"stdout": canned, "exit": 0}) == []


def refusal_case(tmp_path, row):
    bf_guard(F20, "drive_refusal")
    g = G(tmp_path)
    seed_row(g)
    canned = ds_canned()
    tg, log = make_ds(g.top, canned, 0)
    restore = apply_setup(g, row["setup"])
    phase = row["phase"]
    fs = row["flagset"] if "flagset" in row else {"phase": phase if phase in PHASES else "test"}
    flags = edit_flags(g.flags(fs["phase"], fixtures=fs["fixtures"] if "fixtures" in fs else None,
                               id_pattern=fs["id_pattern"] if "id_pattern" in fs else None),
                       row["set"] if "set" in row else {}, row["drop"] if "drop" in row else [],
                       row["dangle"] if "dangle" in row else None)
    tree0, jsonl0 = snapshot(g.root), base.jsonl_bytes(g.root)
    p, ds = run_value(g, tg, log, phase, row["extra"], flags=flags,
                      flags_first=row["flags_first"] if "flags_first" in row else False,
                      phase_after=row["phase_after"] if "phase_after" in row else None)
    obs = refusal_obs(g, p, ds, tree0, jsonl0)
    assert drive_refusal_problems(obs, row["expect"]) == [], (row["why"], drive_refusal_problems(obs, row["expect"]))
    restore()
    assert_twin(g, tg, log, canned, row["twin"])


USAGE_ROWS = [r for r in F20["rows"] if r["expect"]["token"] == "usage"]
INPUT_ROWS = [r for r in F20["rows"] if r["expect"]["token"] != "usage"]


@pytest.mark.parametrize("row", USAGE_ROWS, ids=lambda r: r["id"])
def test_C_TRUTH_20_a_to_d_bad_value_is_one_usage_object_and_no_driver_run(tmp_path, row):
    """@claim C-TRUTH-20 · 20a-20d. --timeout 0 (spec line), -5, 1.5, abc; --slug -bad, 'a b'; --resume-only --force in
    either order; drive frob and drive inputs (no phase); an unknown flag; --slug with no value; no --root, --slug,
    --spec, --claims or --map: one object {ok false, exit 2, phase drive, error 'usage: ...'}, exit 2, the DS log
    empty, nothing written; the twin reaches the driver once. Fourth-judge survivors #4 and #5 (20d): each helper word
    (inputs, facts, plan, adopt) carrying each phase's whole flag set (claim with --id-pattern, test with
    --test-command, test with --fixtures and --id-pattern, review with --fixtures, handoff with --test-command and
    --handoff, handoff with --fixtures) and each near-miss of each phase word (upper case, one leading blank, one
    trailing blank, cut by its last letter, plus an s) carrying that phase's own flags, and the word drive (before
    test, and with the claim flags), never runs as claim, test, review or handoff: the same one usage object, no
    driver run, nothing written. Fifth-judge survivors #8, #9 and #10 (20d, section 4 item 10(d)): per phase, with its
    own flags, fourteen more spellings of the phase word (title case, last letter upper, a leading tab, a trailing line
    end, two blanks each side, a colon, an underscore or a dash after it, its first letter, a short cut, -ing, -ed, the
    empty word) and the words run, all, check, gate and truth_gate; the phase word anywhere but first (after every flag,
    after the first flag pair, as `--phase <word>`, after `--timeout 30`, after a helper word, after the word drive);
    and the word drive with each of the six whole flag sets (claim with --id-pattern, test, test with --fixtures and
    --id-pattern, review, handoff, handoff with --fixtures): the same one usage object, no driver run, nothing
    written, and the twin (the true phase word) green. A row's key flags_first puts the phase word after every flag;
    phase_after=N puts it after the first N flag tokens. Today RED: truth_gate.py does not exist."""
    refusal_case(tmp_path, row)


@pytest.mark.parametrize("row", INPUT_ROWS, ids=lambda r: r["id"])
def test_C_TRUTH_20_e_to_g_input_fault_is_one_drive_object_with_slug_stage_mode(tmp_path, row):
    """@claim C-TRUTH-20 · 20e-20g. A listed file absent (the test file under --resume-only (spec line) and in a
    checker run, the spec on claim, the claims doc on test, the facts file on review, the handoff file on handoff); a
    map that is no JSON, `[]`, {"claims": []}, or one naming ../x/test_a.py, /abs/test_a.py or the tests folder (and
    `[]` under --resume-only); the test file or the spec linked outside R; the claims doc edited: one object {ok false,
    exit 2, phase drive, slug, stage, mode, error '<token>: ...'}, exit 2, the DS log empty, the record's bytes kept,
    nothing written; the twin reaches the driver once. Today RED: truth_gate.py does not exist."""
    refusal_case(tmp_path, row)


# ---- C-TRUTH-20 · 20d, the generated near-miss sweep (owner pick, claims section 4 item 10(d)) -------------------------
SWEEP_BLANKS = (" ", "  ", "\t", "\n", "\r", "\x0c", "\xa0")  # one leading and one trailing of each (no NUL: argv cannot hold one)
SWEEP_PUNCT = tuple(".,:;-_!?/\\+=@#")  # before and after
SWEEP_SUFFIXES = ("s", "es", "ing", "ed", "er")
SWEEP_NOT_PHASES = ("inputs", "facts", "plan", "adopt", "drive", "run", "all", "check", "gate", "truth_gate")
SWEEP_CYRILLIC = {"a": "а", "c": "с", "d": "ԁ", "e": "е", "h": "һ", "i": "і", "j": "ј",
                  "o": "о", "p": "р", "s": "ѕ", "x": "х", "y": "у"}  # Latin letter -> Cyrillic look-alike
SWEEP_FLAGSET = {  # each phase's own FULL flag set: every flag it takes (so no other phase word accepts the same set)
    "claim": {"phase": "claim", "id_pattern": "C-TRUTH-[0-9]+"},
    "test": {"phase": "test", "fixtures": FIXDIR, "id_pattern": "C-TRUTH-[0-9]+"},
    "review": {"phase": "review", "fixtures": FIXDIR},
    "handoff": {"phase": "handoff", "fixtures": FIXDIR},
}


def sweep_words(phase):
    """The generated near-miss words of one phase word, sorted and unique, never the exact word itself: every other case
    combination of its letters; one leading and one trailing blank of each kind in SWEEP_BLANKS; each SWEEP_PUNCT
    character before and after; every proper prefix and proper suffix of length >= 1; each single-letter deletion,
    doubled letter and swap of two neighbours; the endings s, es, ing, ed, er; the other three phase words and the
    words of SWEEP_NOT_PHASES; the empty word; a Cyrillic look-alike for the first letter that has one; the fullwidth
    form of the whole word."""
    w = phase
    out = {"".join(c) for c in itertools.product(*[(ch, ch.upper()) for ch in w])}
    for b in SWEEP_BLANKS:
        out.update((b + w, w + b))
    for c in SWEEP_PUNCT:
        out.update((c + w, w + c))
    for i in range(1, len(w)):
        out.update((w[:i], w[i:]))
    for i in range(len(w)):
        out.add(w[:i] + w[i + 1:])
        out.add(w[:i + 1] + w[i:])
    for i in range(len(w) - 1):
        out.add(w[:i] + w[i + 1] + w[i] + w[i + 2:])
    out.update(w + s for s in SWEEP_SUFFIXES)
    out.update(p for p in PHASES if p != w)
    out.update(SWEEP_NOT_PHASES)
    out.add("")
    first = next(ch for ch in w if ch in SWEEP_CYRILLIC)
    out.add(w.replace(first, SWEEP_CYRILLIC[first], 1))
    out.add("".join(chr(ord(ch) + 0xFEE0) for ch in w))  # fullwidth forms
    out.discard(w)
    return sorted(out)


@pytest.mark.parametrize("phase", PHASES)
def test_C_TRUTH_20_d_sweep_near_miss_phase_words(tmp_path, phase):
    """@claim C-TRUTH-20 · 20d. The generated sweep (claims section 4 item 10(d), the owner's pick of 2026-11-16), beside
    the sampled 20d rows. One G and one DS per phase; sweep_words(phase) builds the list in code, sorted, from the exact
    phase word: every other case combination of its letters, a blank of seven kinds (space, two spaces, tab, line feed,
    carriage return, form feed, no-break space) before and after, a punctuation mark of fourteen kinds before and after,
    every proper prefix and suffix, each single-letter deletion, doubled letter and neighbour swap, the endings s, es,
    ing, ed and er, the other three phase words and the words inputs, facts, plan, adopt, drive, run, all, check, gate
    and truth_gate, the empty word, a Cyrillic look-alike for one letter and the fullwidth form of the whole word. Each
    word is run as `drive <word> <the phase's own full flag set>` and must answer one usage object {ok false, exit 2,
    phase drive, error 'usage: ...'}, process exit 2, the DS log empty, nothing written; every failing word is
    collected and the test fails listing them all. The twin, the exact phase word with the same flag set, reaches the
    driver once and passes DS's bytes through. Today RED: truth_gate.py does not exist."""
    bf_guard(F20, "drive_refusal")
    bf_guard(F20, "drive_line")
    bf_guard(F20, "pass_through")
    words = sweep_words(phase)
    assert len(words) == len(set(words)) and phase not in words and all("\x00" not in x for x in words), "bad list"
    assert sum(1 for x in words if x.lower() == phase) == 2 ** len(phase) - 1, "the list lacks a case combination"
    fs = SWEEP_FLAGSET[phase]
    fixtures = fs["fixtures"] if "fixtures" in fs else None
    id_pattern = fs["id_pattern"] if "id_pattern" in fs else None
    g = G(tmp_path)
    seed_row(g)
    canned = ds_canned()
    tg, log = make_ds(g.top, canned, 0)
    flags = g.flags(fs["phase"], fixtures=fixtures, id_pattern=id_pattern)
    wrong = []
    for word in words:
        tree0, jsonl0 = snapshot(g.root), base.jsonl_bytes(g.root)
        p, ds = run_value(g, tg, log, word, flags=flags)
        found = drive_refusal_problems(refusal_obs(g, p, ds, tree0, jsonl0), {"token": "usage"})
        if found:
            wrong.append(f"{word!r}: {found[0][:140]}")
    tree0 = snapshot(g.root)
    pt, lines = run_value(g, tg, log, phase, flags=flags)
    ctx = line_ctx(g.root, tg, phase, "checker", DEFAULT_TIMEOUT[phase], False,
                   il=disk_il(g.root, phase, fixtures=FIXDIR), fixtures=fixtures, id_pattern=id_pattern)
    twin = handed_on_problems(g, pt, lines, canned, ctx, tree0)
    assert wrong == [] and twin == [], (f"{len(wrong)} of {len(words)} near-miss words of {phase!r} were not one usage "
                                        f"object with no driver run:\n" + "\n".join(wrong) + f"\ntwin: {twin}")


def test_C_TRUTH_20_a_b_a_value_no_reading_accepts_is_one_usage_object_and_no_driver_run(tmp_path):
    """@claim C-TRUTH-20 · 20a-20b. One G and one DS, one run per entry of the fixture's bad_values: --timeout empty,
    inf, nan, 00, 5s, 0.0 (and 0 on claim, review, handoff); --slug with a trailing line end (R-GATE-01 D9), .acme,
    _acme, a/b, a non-ASCII letter, empty, - (and -bad on review and handoff, and on every phase under
    --resume-only): each prints one object {ok false, exit 2, phase drive, error 'usage: ...'}, exits 2, runs no
    driver and writes nothing (kills a prefix match, a $ anchor, an isalnum, Unicode or float reader, a check one phase
    or one mode skips); the plain twin after them reaches the driver once. Today RED: truth_gate.py does not exist."""
    bf_guard(F20, "drive_refusal")
    g = G(tmp_path)
    seed_row(g)
    canned = ds_canned()
    tg, log = make_ds(g.top, canned, 0)
    wrong = []
    for v in F20["bad_values"]:
        for phase in v["phases"] if "phases" in v else ["test"]:
            extra = (v["extra"] if "extra" in v else []) + ([v["flag"], v["value"]] if v["flag"] == "--timeout" else [])
            flags = edit_flags(g.flags(phase), {"--slug": v["value"]} if v["flag"] == "--slug" else {}, [])
            tree0, jsonl0 = snapshot(g.root), base.jsonl_bytes(g.root)
            p, ds = run_value(g, tg, log, phase, extra, flags=flags)
            found = drive_refusal_problems(refusal_obs(g, p, ds, tree0, jsonl0), {"token": "usage"})
            if found:
                wrong.append((v["id"], phase, v["value"], v["why"], found))
    assert wrong == [], wrong
    assert_twin(g, tg, log, canned, {"phase": "test", "extra": [], "mode": "checker"})


def test_C_TRUTH_20_b_a_slug_the_pattern_accepts_reaches_the_driver_as_given(tmp_path):
    """@claim C-TRUTH-20 · 20b. One G and one DS; for each of good_slugs (a, A, 0, 9lives, a.b, a-b, a_b, Acme.2-x_y)
    the facts file rewritten with that slug, then `drive test --slug <it>`: one driver run whose --slug is that text and
    whose line is the one C-TRUTH-18 names, DS's bytes and exit passed through, nothing written (a refusal too narrow,
    or a slug cut, lowered or replaced, reads red: the refusals of 20b must not turn away a name R-GATE-01 takes).
    Today RED: truth_gate.py does not exist."""
    bf_guard(F20, "drive_line")
    bf_guard(F20, "pass_through")
    g = G(tmp_path)
    canned = ds_canned()
    tg, log = make_ds(g.top, canned, 0)
    il = disk_il(g.root, "test")
    wrong = []
    for slug in F20["good_slugs"]:
        g.write(FACTS, canonical(dict(g.facts_obj(), slug=slug)))
        tree0 = snapshot(g.root)
        p, ds = run_value(g, tg, log, "test", flags=edit_flags(g.flags("test"), {"--slug": slug}, []))
        ctx = line_ctx(g.root, tg, "test", "checker", DEFAULT_TIMEOUT["test"], False, il=il, slug=slug)
        found = handed_on_problems(g, p, ds, canned, ctx, tree0)
        if found:
            wrong.append((slug, found))
    assert wrong == [], wrong


def test_C_TRUTH_20_a_a_timeout_the_pattern_accepts_reaches_the_driver_as_given(tmp_path):
    """@claim C-TRUTH-20 · 20a. One G and one DS; for each of good_timeouts (1, 5, 600, 1200, 99999) `drive test
    --timeout <it>`: one driver run whose --timeout is that text and whose line is the one C-TRUTH-18 names, DS's
    bytes and exit passed through, nothing written (a refusal that turns away 1 or a long wait, or a value replaced by
    the default, reads red). Today RED: truth_gate.py does not exist."""
    bf_guard(F20, "drive_line")
    bf_guard(F20, "pass_through")
    g = G(tmp_path)
    canned = ds_canned()
    tg, log = make_ds(g.top, canned, 0)
    il = disk_il(g.root, "test")
    wrong = []
    for t in F20["good_timeouts"]:
        tree0 = snapshot(g.root)
        p, ds = run_value(g, tg, log, "test", ["--timeout", t])
        found = handed_on_problems(g, p, ds, canned, line_ctx(g.root, tg, "test", "checker", t, False, il=il), tree0)
        if found:
            wrong.append((t, found))
    assert wrong == [], wrong


def test_C_TRUTH_20_a_c_a_timeout_a_lenient_reader_could_take_is_refused_or_handed_on_as_seconds(tmp_path):
    """@claim C-TRUTH-20 · 20a. One G and one DS; each of ambiguous_timeouts (+5, ' 5', '5 ', 5 and a line end, 5.0,
    1e2, 007, 5_0, an Arabic and a full-width digit, 0x10, 1e999, a 401-digit and a 5001-digit integer) is text a
    lenient reader (int(), float()) takes for a positive integer, though GP's pattern does not: drive either refuses it
    as usage (one object, exit 2, no driver run) or hands the driver exactly one --timeout that is a finite seconds
    text above 0 (and the number the text names when the fixture gives one), the rest of the line as C-TRUTH-18 names
    it. The one outcome both readings reject is a copy GP would refuse with no output (+5, 1e999, ...) or a crash.
    Today RED: truth_gate.py does not exist."""
    for predicate in ("drive_refusal", "seconds", "drive_line", "pass_through"):
        bf_guard(F20, predicate)
    g = G(tmp_path)
    seed_row(g)
    canned = ds_canned()
    tg, log = make_ds(g.top, canned, 0)
    il = disk_il(g.root, "test")
    wrong = []
    for c in F20["ambiguous_timeouts"]:
        value = c["value"] + "0" * (c["zeros"] if "zeros" in c else 0)
        tree0, jsonl0 = snapshot(g.root), base.jsonl_bytes(g.root)
        p, ds = run_value(g, tg, log, "test", ["--timeout", value])
        refused = drive_refusal_problems(refusal_obs(g, p, ds, tree0, jsonl0), {"token": "usage"})
        if not refused:
            continue  # one reading: a usage object, no driver run, nothing written
        if len(ds) != 1:
            wrong.append((c["id"], c["why"], "neither a usage object nor one driver run", refused))
            continue
        forwarded = forwarded_timeout(ds[0])
        found = seconds_problems(forwarded, c)
        if forwarded is not None:
            ctx = line_ctx(g.root, tg, "test", "checker", forwarded, False, il=il)
            found += handed_on_problems(g, p, ds, canned, ctx, tree0)
        if found:
            wrong.append((c["id"], c["why"], found))
    assert wrong == [], wrong


def test_C_TRUTH_20_d_a_dangling_optional_flag_is_usage_or_dropped_never_a_crash_or_a_bare_flag(tmp_path):
    """@claim C-TRUTH-20 · 20d. One G and one DS; for each of dangling_optional (--timeout on claim, test, review and
    handoff; --fixtures on test, review and handoff; --id-pattern on claim and test) the flag given last with no
    value: drive either refuses it as usage (one object, exit 2, no driver run, nothing written) or drops the flag and
    hands the driver the line C-TRUTH-18 names for a call without it (the phase's default timeout, no --fixtures or
    --id-pattern given), DS's bytes and exit passed through. R-TRUTH-01 leaves a flag without its value open, so both
    readings pass; the two outcomes neither reading accepts read red: a crash that prints no object (an empty stdout
    reaches the relay) and the bare flag handed on (GP refuses it with no output). Today RED: truth_gate.py does not
    exist."""
    for predicate in ("drive_refusal", "drive_line", "pass_through"):
        bf_guard(F20, predicate)
    g = G(tmp_path)
    seed_row(g)
    canned = ds_canned()
    tg, log = make_ds(g.top, canned, 0)
    wrong = []
    for row in F20["dangling_optional"]:
        phase = row["phase"]
        flags = edit_flags(g.flags(phase), {}, [], row["flag"])
        tree0, jsonl0 = snapshot(g.root), base.jsonl_bytes(g.root)
        p, ds = run_value(g, tg, log, phase, flags=flags)
        refused = drive_refusal_problems(refusal_obs(g, p, ds, tree0, jsonl0), {"token": "usage"})
        if not refused:
            continue  # one reading: a usage object, no driver run, nothing written
        ctx = line_ctx(g.root, tg, phase, "checker", DEFAULT_TIMEOUT[phase], False, il=disk_il(g.root, phase))
        found = handed_on_problems(g, p, ds, canned, ctx, tree0)
        if found:
            wrong.append((row["id"], row["why"], "neither a usage refusal nor the flag dropped", refused, found))
    assert wrong == [], wrong


# ---- second-judge kill rows: the two readings the claims had left open are pinned to usage ------------------------
@pytest.mark.parametrize("row", F20["dangling_optional"], ids=lambda r: r["id"])
def test_C_TRUTH_20_h_an_optional_flag_with_no_value_is_one_usage_object_and_no_driver_run(tmp_path, row):
    """@claim C-TRUTH-20 · 20h. The one reading C-TRUTH-20 pins for a dangling optional flag (as 01j pins it on a
    direct checker): --timeout (on each phase), --fixtures (test, review, handoff) or --id-pattern (claim, test) given
    last with no value is one object {ok false, exit 2, phase drive, error 'usage: ...'}, process exit 2, the DS log
    empty, nothing written, never the flag dropped and the default folder, pattern or timeout run behind the
    operator's slip. The twin (the same call without the flag) reaches the driver once. Today RED: truth_gate.py does
    not exist."""
    bf_guard(F20, "drive_refusal")
    g = G(tmp_path)
    seed_row(g)
    canned = ds_canned()
    tg, log = make_ds(g.top, canned, 0)
    phase = row["phase"]
    flags = edit_flags(g.flags(phase), {}, [], row["flag"])
    tree0, jsonl0 = snapshot(g.root), base.jsonl_bytes(g.root)
    p, ds = run_value(g, tg, log, phase, flags=flags)
    obs = refusal_obs(g, p, ds, tree0, jsonl0)
    assert drive_refusal_problems(obs, {"token": "usage"}) == [], (row["why"], drive_refusal_problems(obs, {"token": "usage"}))
    assert_twin(g, tg, log, canned, {"phase": phase, "extra": [], "mode": "checker"})


@pytest.mark.parametrize("row", F18["stray_rows"], ids=lambda r: r["id"])
def test_C_TRUTH_18_j_a_flag_the_phase_does_not_take_is_one_usage_object_and_no_driver_run(tmp_path, row):
    """@claim C-TRUTH-18 · 18j. The one reading C-TRUTH-18 pins for 18i's ten rows: G's flags for a phase plus one flag
    drive knows and that phase's checker does not take (--id-pattern on review or handoff, --test-command on claim or
    review, --handoff on claim, test or review, --fixtures on claim; checker mode and a --resume-only probe) is one
    object {ok false, exit 2, phase drive, error 'usage: ...'}, process exit 2, the DS log empty, nothing written,
    never the flag silently dropped from a run. The twin (the same call without the flag) reaches the driver once.
    Today RED: truth_gate.py does not exist."""
    bf_guard(F20, "drive_refusal")
    g = G(tmp_path)
    seed_row(g)
    canned = ds_canned()
    tg, log = make_ds(g.top, canned, 0)
    phase, mode = row["phase"], row["mode"]
    extra = ["--resume-only"] if mode == "resume-only" else []
    tree0, jsonl0 = snapshot(g.root), base.jsonl_bytes(g.root)
    p, ds = run_value(g, tg, log, phase, extra, flags=g.flags(phase) + [row["flag"], row["value"]])
    obs = refusal_obs(g, p, ds, tree0, jsonl0)
    assert drive_refusal_problems(obs, {"token": "usage"}) == [], (row["why"], drive_refusal_problems(obs, {"token": "usage"}))
    assert_twin(g, tg, log, canned, {"phase": phase, "extra": extra, "mode": mode})


# ---- third-round kill row: the checker part's first word ----------------------------------------------------------
def test_C_TRUTH_18_k_the_checker_part_starts_with_the_word_python3_never_an_interpreter_path(tmp_path):
    """@claim C-TRUTH-18 · 18k. The checker part of 18a's driver line is `-- python3 -I <abs path of truth_gate.py> p`
    as C-TRUTH-18 and R-TRUTH-10 spell it: on DS over G, `drive test` in checker mode logs one line whose first token
    after `--` equals `python3` exactly, then `-I` and the abs path of truth_gate.py (kills a build that puts its own
    interpreter's path, `sys.executable`, there: the spec's own spelling names the word, so a path is another line). Today RED:
    truth_gate.py does not exist."""
    bf_guard(F18, "drive_line")
    g = G(tmp_path)
    seed_row(g)
    tg, log = make_ds(g.top, ds_canned(), 0)
    p, ds = run_value(g, tg, log, "test", [])
    assert len(ds) == 1, f"drive ran the driver {len(ds)} times (stdout {p.stdout[:300]!r})"
    _head, tail, dashed = split_line(ds[0])
    assert dashed and len(tail) >= 3, ds[0]
    assert tail[0] == "python3", f"the checker part starts {tail[0]!r}, not the word python3"
    assert tail[1] == "-I" and tail[2] == tg, tail[:3]
