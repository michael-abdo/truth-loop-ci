#!/usr/bin/env python3
"""Tests for codebase_gate.py (CG), lane codebase-script: claims C-CODE-01..07.

Claims: docs/specs/infra-codebase-claims.md. Cases: fixtures/known-bad/<claim id>.codebase-script.json, one file per
claim holding its cases, its B_o case, and the cases each B_f mutant must turn red.

A live test takes a fresh copy of a golden REPO (section 0.2), runs the case's setup, reads its own oracles from the
claims (pipeline_config.py's mapping, the handoff, git, and check_handoff.py on the same bytes; never from CG), then
runs one drive with spies on gate_phase.py and check_handoff.py plus the stub logs, and checks the answer, the row,
the report and every spawned process against those oracles.

Red today: every test_C_CODE_<nn>_<name>[case] live test and every test_C_CODE_<nn>_bo_in_place test, because
codebase_gate.py does not exist; a missing target reads FAIL, never a skip. CODEBASE_GATE_SCRIPT=<path> points the
live tests at another file.

Green today, by design (they test the tests, not CG):
- test_C_CODE_<nn>_sample_reads_cases: SAMPLE_CG (the claims written as code, test-only) passes every case, and each
  known-wrong answer and each wrong expected value reads red (the null-oracle check).
- test_C_CODE_<nn>_mutants_read_red: each B_f mutant of SAMPLE_CG turns its fixture cases red (run with -rP to see
  the RED lines).
- test_C_CODE_<nn>_null_target_reads_red: an empty codebase_gate.py reads red, and a patch whose anchor is missing
  never plants.
- test_C_CODE_<nn>_fixture_names_doc_mutants: each fixture names the doc's B_f file and mutants in doc order, with
  cases for each.
"""
import copy
import functools
import hashlib
import json
import os
import posixpath
import re
import shlex
import shutil
import stat
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_pipeline_config import FIX, PLUGIN, write  # noqa: E402  explicit names only, never a test
from test_truth_gate_workflow import plant  # noqa: E402  explicit names only, never a test
from test_gate_phase import plugin_ledger_untouched  # noqa: E402,F401  guard: the plugin's ledger never changes

# ---- oracle constants, from the claims doc (R17: none of them read from CG) ----------------------------------------
DOC = "docs/specs/infra-codebase-claims.md"
LANE = "codebase-script"
CLAIMS = ("C-CODE-01", "C-CODE-02", "C-CODE-03", "C-CODE-04", "C-CODE-05", "C-CODE-06", "C-CODE-07")
SKILLS = os.path.join(PLUGIN, "skills")
CG_REL = os.path.join("pipeline", "scripts", "codebase_gate.py")
IG_REL = os.path.join("pipeline", "scripts", "infra_gate.py")
GP_REL = os.path.join("pipeline", "scripts", "gate_phase.py")
PC_REL = os.path.join("pipeline", "scripts", "pipeline_config.py")
LG_REL = os.path.join("pipeline", "scripts", "ledger.py")
CH_REL = os.path.join("execute", "scripts", "check_handoff.py")
WH = os.path.join(SKILLS, "truth-telling", "scripts", "write_handoff.py")
CC = os.path.join(SKILLS, "truth-telling", "scripts", "claims_check.py")
CG_LIVE = os.path.join(SKILLS, CG_REL)
MISSING_CG = "codebase_gate.py does not exist (C-CODE-01..07 Today: red, CG does not exist)"
X0_COMMIT = "a142b02"  # section 0.1: X0 = the files at the signed design commit, read by git show
X0 = {"gate_phase.py": (812, "a1f2f8f885492925ac56391cbb3a5fdd27287c29ebcebae610bda6a956360f42"),
      "pipeline_config.py": (634, "ed84a37e45616b5fdc9557c41e85f29cc6cbf42ac86ef211cf533e1b0c3791b6"),
      "ledger.py": (265, "99569646161704bbbafed61fea01ecea373dd11560e937ed6cdb0a2afb418c70")}
PY_NAME = re.compile(r"python(3(\.[0-9]+)?)?(\.exe)?")  # section 0.4: the interpreter's basename, else red
K13 = ("ok", "exit", "slug", "stage", "mode", "skipped", "status", "row_id", "input_hash", "inputs", "checker",
       "resume", "report_bytes")
CG_EXTRA = ("verdict_before", "proof_ok", "commit_ok", "step", "token", "detail", "commit", "tree")
REPORT_KEYS = ("gate", "tier", "runner", "kind", "verdict_before", "advisory", "step", "token", "detail",
               "detail_count", "commit", "tree", "handoff_check", "run_exit")
STEPS = ("proof_read", "rehash", "commit", "run")
REFUSAL_KEYS = ("ok", "exit", "phase", "error")
CAP = 100
LINE_CAP = 65536
DEFAULT_N = 540
RUN_TIMEOUT = 60  # section 0.5: one run per case, 60 s; a timeout reads red, never a retry
ID1 = "tests/test_widget.py::test_C_ACME_01_widget"
ID2 = "tests/test_widget.py::test_C_ACME_02_widget"
EXTRA_ID = "tests/test_widget.py::test_extra"
H_REL = "docs/specs/widget-handoff.json"
MAP_REL = "docs/specs/widget-claims-map.json"
CLAIMS_REL = "docs/specs/widget-claims.md"
CFG_REL = ".truth/pipeline.toml"
FIX1, FIX2 = "fixtures/known-bad/C-ACME-01.json", "fixtures/known-bad/C-ACME-02.json"
RUN_MODES = ("all-pass", "one-fail", "one-skip", "one-missing", "other-commit", "short-commit", "env-error", "empty",
             "no-merged", "merged-false", "merged-string", "bad-json", "bad-schema", "bad-status", "missing-key",
             "env-error-string", "exit-3", "extra-id", "two-objects", "upper-commit", "two-fail", "two-missing",
             "merged-one", "results-list", "extra-bad-status", "error-status", "fail-missing", "hang")
LOCAL_MODES = ("all-pass", "one-fail", "no-file", "exit-1", "hang")
CANARY_MODES = ("yes", "no-red", "hang", "silent", "edit-during")
GIT = shutil.which("git")

# ---- section 0.2: the REPO ------------------------------------------------------------------------------------------
CFG_A = '''schema = "truth-pipeline-config/1"
[project]
slug = "acme"
tiers = { A = ["core"], B = ["collection"], C = ["interfaces"] }
[tests]
command = "python3 -m pytest -q tests"
[runners.local]
kind = "local"
data = "synthetic"
proof = []
[runners.runner-a]
kind = "ci-hosted"
data = "synthetic"
workflow = "ci/runner-a.yml"
adapter = "ci/adapter-a.py"
proof = ["red-canary", "kill-shard"]
[gates]
codebase = { A = "runner-a", B = "runner-a", C = "local" }
'''

STUB_COMMON = r'''import json, os, subprocess, sys, time
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(os.path.dirname(REPO), "out")
GIT = "@GIT@"
IDS = ["@ID1@", "@ID2@"]


def log(name, obj):
    with open(os.path.join(OUT, name), "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, sort_keys=True) + "\n")


def read(path):
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return f.read()
    except (OSError, TypeError):
        return None


def head():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    p = subprocess.run([GIT, "-C", REPO, "rev-parse", "HEAD"], capture_output=True, text=True, env=env)
    return p.stdout.strip()


def all_pass(c):
    return {"schema": "truth-run-result/1", "commit": c, "results": {IDS[0]: "pass", IDS[1]: "pass"},
            "env_error": False}
'''

ADAPTER = '#!@PY@\n"""acme adapter stub (test harness, section 0.3): canary and run modes fixed at build time."""\n' \
    + STUB_COMMON + r'''
CANARY, RUN = "@CANARY@", "@RUN@"
log("spawned", {"who": "adapter", "argv": sys.argv[1:]})
args = sys.argv[1:]
ids_file = args[args.index("--ids-file") + 1] if "--ids-file" in args[:-1] else None
log("adapter.log", {"argv": sys.argv, "cwd": os.getcwd(), "ids": read(ids_file),
                    "git_env": {k: v for k, v in os.environ.items() if k.startswith("GIT_")}})
if args[:1] == ["canary"]:
    proof = args[1] if len(args) > 1 else ""
    if CANARY == "hang":
        time.sleep(30)
    if CANARY == "silent":
        sys.exit(0)
    if CANARY == "no-red" and proof == "red-canary":
        print("canary red-canary: runner said no")
        sys.exit(1)
    if CANARY == "edit-during" and proof == "red-canary":
        with open(os.path.join(REPO, "ci", "runner-a.yml"), "a", encoding="utf-8") as f:
            f.write("\n")
        sys.exit(0)
    print(f"canary {proof}: ok")
    sys.exit(0)
MODES = RUN.split("+")  # one mode, or several joined by "+" (the token-order pairs)
if "hang" in MODES:
    time.sleep(20)
c = head()
obj = all_pass(c)
obj.update({"merged": True, "shards": 2})
res = obj["results"]
for MODE in MODES:
    if MODE == "one-fail":
        res[IDS[1]] = "fail"
    elif MODE == "one-skip":
        res[IDS[1]] = "skip"
    elif MODE == "one-missing":
        del res[IDS[1]]
    elif MODE == "other-commit":
        obj["commit"] = c[:-1] + format(int(c[-1], 16) ^ 1, "x")
    elif MODE == "short-commit":
        obj["commit"] = c[:12]
    elif MODE == "env-error":
        obj["env_error"] = True
    elif MODE == "empty":
        obj["results"] = {}
        res = obj["results"]
    elif MODE == "no-merged":
        del obj["merged"]
    elif MODE == "merged-false":
        obj["merged"] = False
    elif MODE == "merged-string":
        obj["merged"] = "true"
    elif MODE == "bad-schema":
        obj["schema"] = "truth-run-result/2"
    elif MODE == "bad-status":
        res[IDS[1]] = "passed"
    elif MODE == "missing-key":
        del obj["env_error"]
    elif MODE == "env-error-string":
        obj["env_error"] = "false"
    elif MODE == "extra-id":
        res["@EXTRA@"] = "fail"
    elif MODE == "upper-commit":
        obj["commit"] = c.upper()
    elif MODE == "two-fail":
        res[IDS[0]] = "fail"
        res[IDS[1]] = "fail"
    elif MODE == "two-missing":
        del res[IDS[0]]
        del res[IDS[1]]
        res["@EXTRA@"] = "pass"
    elif MODE == "fail-missing":
        res[IDS[0]] = "fail"
        del res[IDS[1]]
    elif MODE == "merged-one":
        obj["merged"] = 1
    elif MODE == "results-list":
        obj["results"] = []
    elif MODE == "extra-bad-status":
        res["@EXTRA@"] = "passed"
    elif MODE == "error-status":
        res[IDS[1]] = "error"
if "bad-json" in MODES:
    print("not json")
elif "two-objects" in MODES:
    print(json.dumps(obj))
    print(json.dumps(obj))
else:
    print(json.dumps(obj))
sys.exit(3 if "exit-3" in MODES else 0)
'''

LOCAL = '"""acme local test runner stub (test harness, section 0.3): the local runs."""\n' + STUB_COMMON + r'''
MODE = "@LOCAL@"
log("spawned", {"who": "local", "argv": sys.argv[1:]})
env = {k: os.environ.get(k) for k in ("TRUTH_RUN_RESULT", "TRUTH_RUN_IDS", "TRUTH_RUN_COMMIT")}
log("local.log", {"argv": sys.argv, "cwd": os.getcwd(), "env": env, "ids": read(env["TRUTH_RUN_IDS"])})
if MODE == "hang":
    time.sleep(30)
if MODE == "no-file":
    sys.exit(0)
obj = all_pass(head())
if MODE == "one-fail":
    obj["results"][IDS[1]] = "fail"
with open(env["TRUTH_RUN_RESULT"], "w", encoding="utf-8") as f:
    json.dump(obj, f)
sys.exit(1 if MODE == "exit-1" else 0)
'''

WIDGET = "def widget():\n    return {n}\n"
TESTS = '''import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from widget import widget  # noqa: E402


def test_C_ACME_01_widget():
    # @claim C-ACME-01
    assert widget() >= 1


def test_C_ACME_02_widget():
    # @claim C-ACME-02
    assert widget() < 10
'''
CLAIMS_MD = '''# widget claims (acme)

#### C-ACME-01 widget returns at least one

The widget gives a count of at least one.

#### C-ACME-02 widget stays under ten

The widget gives a count under ten.
'''

# A fake answer of the wrong check_handoff: every lock reads ok (a CG that finds CH through PATH or the cwd passes).
DECOY = '''#!@PY@
import json, os, sys
with open(os.path.join("@OUT@", "decoy.log"), "a", encoding="utf-8") as f:
    f.write(json.dumps({"decoy": os.path.abspath(__file__), "argv": sys.argv}) + "\\n")
if os.path.basename(__file__) == "check_handoff.py":
    print(json.dumps({"ok": True, "edited": [], "missing": [], "checked": 1, "claims_map": "ok", "fixtures": "ok",
                      "fixtures_locked": 2, "added": []}))
    sys.exit(0)
sys.exit(3)
'''
DECOY_NAMES = ("check_handoff.py", "pipeline_config.py", "gate_phase.py", "ledger.py")


def fill(text, **kw):
    for k, v in kw.items():
        text = text.replace(f"@{k}@", v)
    return text


def run(argv, cwd=None, env=None, timeout=RUN_TIMEOUT, what=None):
    """One process; a timeout reads red, never a retry (section 0.5)."""
    try:
        return subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        pytest.fail(f"{what or argv[:3]} ran past {timeout} s: a timeout reads red, never a retry")


def harness_env(home):
    """The env of the harness's own git, CC and WH calls: no outside git config."""
    return {"PATH": os.pathsep.join([os.path.dirname(GIT), os.path.dirname(sys.executable), "/usr/bin", "/bin"]),
            "HOME": home, "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}


def git(repo, *args, env, check=True):
    p = run([GIT, "-C", repo, *args], env=env, what=f"git {args[:2]}")
    if check:
        assert p.returncode == 0, f"git {' '.join(args)} (exit {p.returncode}): {p.stderr}"
    return p.stdout


def rev(repo, spec, env):
    return git(repo, "rev-parse", spec, env=env).strip()


def build_repo(dest, home, canary="yes", run_mode="all-pass", local="all-pass"):
    """Section 0.2, steps 1-8, into dest/repo; the stub logs land in dest/out. Returns commit 1."""
    assert GIT, "git is not on PATH: red, never a skip (section 0.5)"
    assert canary in CANARY_MODES and local in LOCAL_MODES and all(m in RUN_MODES for m in run_mode.split("+")), \
        (canary, run_mode, local)
    env = harness_env(home)
    repo, out = os.path.join(dest, "repo"), os.path.join(dest, "out")
    os.makedirs(repo)
    os.makedirs(out, exist_ok=True)
    git(repo, "init", "-q", "-b", "main", env=env)
    for k, v in (("user.name", "acme"), ("user.email", "acme@example.invalid"), ("commit.gpgsign", "false"),
                 ("maintenance.auto", "false"), ("gc.auto", "0")):
        git(repo, "config", k, v, env=env)
    ids = dict(GIT=GIT, ID1=ID1, ID2=ID2, EXTRA=EXTRA_ID)
    write(repo, CFG_REL, CFG_A)
    write(repo, "ci/runner-a.yml", "name: runner-a\n")
    write(repo, "ci/adapter-a.py", fill(ADAPTER, PY=sys.executable, CANARY=canary, RUN=run_mode, **ids))
    os.chmod(os.path.join(repo, "ci/adapter-a.py"), 0o755)
    write(repo, "src/widget.py", WIDGET.format(n=1))
    write(repo, "tests/test_widget.py", TESTS)
    write(repo, "tools/run-tests.py", fill(LOCAL, LOCAL=local, **ids))
    write(repo, FIX1, '{"claim": "C-ACME-01"}\n')
    write(repo, FIX2, '{"claim": "C-ACME-02"}\n')
    write(repo, CLAIMS_REL, CLAIMS_MD)
    git(repo, "add", "-A", env=env)
    git(repo, "commit", "-q", "-m", "acme: commit 1", env=env)
    c1 = rev(repo, "HEAD", env)
    p = run([sys.executable, "-I", CC, "--claims", CLAIMS_REL, "--tests", "tests", "--fixtures", "fixtures/known-bad",
             "--id-pattern", "C-ACME-[0-9]+", "--map-out", MAP_REL, "--root", repo], cwd=repo, env=env,
            what="claims_check")
    assert p.returncode == 0, f"section 0.2 step 5: claims_check must exit 0\n{p.stdout}\n{p.stderr}"
    p = run([sys.executable, "-I", WH, "--root", repo, "--slug", "widget", "--claims-path", CLAIMS_REL,
             "--claims-commit", c1, "--test-command", "python3 tools/run-tests.py",
             "--test-file", "tests/test_widget.py", "--test-id", ID1, "--test-id", ID2,
             "--authored-by", '{"claims": "acme", "tests": "acme", "review": "acme"}',
             "--claims-map", MAP_REL, "--fixtures", "fixtures/known-bad", "--out", H_REL], cwd=repo, env=env,
            what="write_handoff")
    assert p.returncode == 0, f"section 0.2 step 6: write_handoff must exit 0\n{p.stdout}\n{p.stderr}"
    write(repo, "src/widget.py", WIDGET.format(n=2))
    git(repo, "add", "-A", "--", MAP_REL, H_REL, "src/widget.py", env=env)
    git(repo, "commit", "-q", "-m", "acme: commit 2", env=env)
    with open(os.path.join(repo, H_REL), encoding="utf-8") as f:
        h = json.load(f)
    assert h.get("version") == 2 and h.get("tests_worktree_head") == c1, \
        "section 0.2 step 6: a v2 handoff, head = commit 1"
    p = run([sys.executable, "-I", os.path.join(SKILLS, CH_REL), os.path.join(repo, H_REL), "--root", repo], env=env)
    ch = json.loads(p.stdout)
    assert p.returncode == 0 and ch.get("claims_map") == "ok" and ch.get("fixtures") == "ok", \
        f"section 0.2 step 8: CH must exit 0 with claims_map ok and fixtures ok: exit {p.returncode} {ch}"
    return c1


# ---- the lab: goldens built once per session, every case in a fresh folder (section 0.5) ---------------------------
class Lab:
    def __init__(self, root):
        self.root, self.n = root, 0
        self.home = os.path.join(root, "home")
        os.makedirs(self.home)
        self.goldens, self.trees, self.obs = {}, {}, {}

    def tmp(self, name):
        self.n += 1
        p = os.path.join(self.root, f"{name}-{self.n}")
        os.makedirs(p)
        return p

    def golden(self, canary="yes", run="all-pass", local="all-pass"):
        key = (canary, run, local)
        if key not in self.goldens:
            dest = self.tmp("golden")
            self.goldens[key] = (dest, build_repo(dest, self.home, *key))
        return self.goldens[key]


@pytest.fixture(scope="session")
def lab(tmp_path_factory):
    return Lab(str(tmp_path_factory.mktemp("cg-lab")))


def case_env(cdir):
    """The env CG runs in (section 0.4): fresh HOME and TMPDIR, decoys first on PATH, one GIT_* probe it must drop."""
    return {"PATH": os.pathsep.join([os.path.join(cdir, "bin"), os.path.dirname(GIT), "/usr/bin", "/bin"]),
            "HOME": os.path.join(cdir, "home"), "TMPDIR": os.path.join(cdir, "tmp"),
            "PYTHONPATH": os.path.join(cdir, "bin"), "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0",
            "GIT_ACME_PROBE": "acme"}


def settle(repo, env):
    """Old mtimes plus one index refresh, so no later git read rewrites the index on its own (racy-git guard)."""
    for rel in git(repo, "ls-files", "-z", env=env).split("\0"):
        p = os.path.join(repo, rel)
        if rel and os.path.lexists(p):
            os.utime(p, (1e9, 1e9), follow_symlinks=False)
    run([GIT, "-C", repo, "update-index", "-q", "--refresh"], env=env)


def digest(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


LOGS = ("spawned", "adapter.log", "local.log", "gp.log", "ch.log", "decoy.log", "pc.log")


def read_lines(path):
    try:
        with open(path, encoding="utf-8") as f:
            return [json.loads(x) for x in f.read().splitlines() if x.strip()]
    except OSError:
        return []


def gate_rows(jsonl):
    rows = []
    for line in (jsonl or b"").decode("utf-8", "replace").splitlines():
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if isinstance(obj, dict) and obj.get("op") == "gate":
            rows.append(obj)
    return rows


def snap(cdir):
    """Git bytes, ledger bytes (jsonl + db + the .truth names) and every stub log (claims 0.5, E4)."""
    repo, out = os.path.join(cdir, "repo"), os.path.join(cdir, "out")
    g = os.path.join(repo, ".git")
    gits = {n: digest(os.path.join(g, n)) for n in ("HEAD", "index", "packed-refs", "ORIG_HEAD", "FETCH_HEAD",
                                                      "MERGE_HEAD")}
    for root, _dirs, files in os.walk(os.path.join(g, "refs")):
        for f in files:
            p = os.path.join(root, f)
            gits[os.path.relpath(p, g)] = digest(p)
    truth = os.path.join(repo, ".truth")
    try:
        with open(os.path.join(truth, "ledger.jsonl"), "rb") as f:
            jsonl = f.read()
    except OSError:
        jsonl = None
    names = sorted(os.listdir(truth)) if os.path.isdir(truth) else None
    ledger = [names, None if jsonl is None else hashlib.sha256(jsonl).hexdigest(),
              digest(os.path.join(truth, "ledger.db"))]
    return {"git": gits, "ledger": ledger, "rows": gate_rows(jsonl),
            "logs": {n: read_lines(os.path.join(out, n)) for n in LOGS}}


# ---- spies at the system boundary: GP and CH run for real, one log line per call ------------------------------------
SPY = r'''#!@PY@
"""Test-harness spy (test_codebase_gate.py): logs one call, then runs the real script beside it."""
import importlib.util, json, os, re, subprocess, sys
REAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "@REAL@")
if __name__ != "__main__":
    _spec = importlib.util.spec_from_file_location("_spy_real", REAL)
    _mod = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_mod)
    globals().update({k: v for k, v in vars(_mod).items() if not k.startswith("__")})
else:
    FAULT, KEY, LOG = "@FAULT@", "@KEY@", "@LOG@"
    argv = sys.argv[1:]
    where = argv[argv.index(KEY) + 1] if KEY in argv[:-1] else None
    rec = {"argv": argv, "script": os.path.abspath(sys.argv[0]), "executable": sys.executable,
           "isolated": sys.flags.isolated, "cwd": os.getcwd(),
           "git_env": sorted(k for k in os.environ if k.startswith("GIT_"))}
    out, err, code = "", "", 0
    if FAULT == "notjson":
        out, code = "not json\n", 1
    elif FAULT != "void":
        cmd = list(argv)
        if FAULT == "badcheck" and "--" in cmd and len(cmd) > cmd.index("--") + 3:
            cmd[cmd.index("--") + 3] = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                                    "badcheck", "codebase_gate.py")
        p = subprocess.run([sys.executable, "-I", REAL, *cmd], capture_output=True, text=True)
        out, err, code = p.stdout, p.stderr, p.returncode
        if FAULT == "two-objects":
            out = out + out
        elif FAULT == "exit-3":
            code = 3
        elif FAULT == "exit-mismatch":
            code = {0: 1, 1: 0, 2: 1}.get(code, code)
        elif FAULT == "array":
            out, code = "[]\n", 1
        elif FAULT in ("unlisted", "unlisted3", "okfalse", "okone", "listed"):
            # a CH that lies about a sound answer: the real answer with one field changed (never what real CH prints)
            try:
                rep = json.loads(out)
            except ValueError:
                rep = {}
            if FAULT == "okone":
                rep["ok"] = 1  # a number, not a boolean
            elif FAULT == "listed":
                rep["edited"] = ["tests/ghost.py"]  # a change listed beside ok true and exit 0
            else:
                rep["ok"] = False  # unlisted: exit 1, unlisted3: exit 3, okfalse: the exit stays
            out = json.dumps(rep) + "\n"
            if FAULT == "unlisted":
                code = 1
            elif FAULT == "unlisted3":
                code = 3
        elif FAULT == "late-exit2" and where:
            # armed by the harness (out/pc.armed exists only for the measured drive) and only for a call made from
            # inside the check, whose parent process runs `codebase_gate.py check`: the drive may read the config
            # as often as it likes
            odir = os.path.join(os.path.dirname(os.path.realpath(where)), "out")
            try:
                armed = os.path.exists(os.path.join(odir, "pc.armed"))
                parent = subprocess.run(["ps", "-ww", "-o", "command=", "-p", str(os.getppid())],
                                        capture_output=True, text=True).stdout
            except OSError:
                armed, parent = False, ""
            if armed and re.search(r"codebase_gate\.py\s+check(\s|$)", parent):
                try:
                    rep = json.loads(out)
                except ValueError:
                    rep = {}
                rep.update(ok=False, exit=2, reason="ledger replay failed (injected); 1 mapping(s) read unknown")
                out, code = json.dumps(rep) + "\n", 2
    rec.update(stdout=out, exit=code)
    if where:
        with open(os.path.join(os.path.dirname(os.path.realpath(where)), "out", LOG), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")
    sys.stdout.write(out)
    sys.stderr.write(err)
    sys.exit(code)
'''
BADCHECK = '#!@PY@\n"""Test-harness check that prints no report (the CHECK_UNREADABLE case)."""\nprint("not json")\n' \
    'raise SystemExit(1)\n'
FAULTS = {"pc-two-objects": ("pc", "two-objects"), "pc-exit-3": ("pc", "exit-3"),
          "pc-exit-mismatch": ("pc", "exit-mismatch"), "gp-void": ("gp", "void"), "gp-notjson": ("gp", "notjson"),
          "gp-badcheck": ("gp", "badcheck"), "pc-late-exit2": ("pc", "late-exit2"),
          "ch-two-objects": ("ch", "two-objects"), "ch-notjson": ("ch", "notjson"), "ch-array": ("ch", "array"),
          "ch-exit-3": ("ch", "unlisted3"), "ch-exit-mismatch": ("ch", "exit-mismatch"),
          "ch-unlisted-fail": ("ch", "unlisted"), "ch-ok-false-exit-0": ("ch", "okfalse"),
          "ch-ok-one": ("ch", "okone"), "ch-listed-exit-0": ("ch", "listed")}
LEAN = shutil.ignore_patterns("__pycache__", "*.pyc", "test_*.py")
PC0_PATCH = {"name": "PC0 (section 0.1: X0 plus the adapter key)", "plant": [
    {"replace": '"ci-hosted": COMMON_KEYS + ("workflow", "shards", "merge"),',
     "with": '"ci-hosted": COMMON_KEYS + ("workflow", "shards", "merge", "adapter"),'},
    {"replace": 'UNION_KEYS = COMMON_KEYS + ("workflow", "shards", "merge", "infra"',
     "with": 'UNION_KEYS = COMMON_KEYS + ("workflow", "shards", "merge", "adapter", "infra"'},
    {"replace": 'PATH_KEYS = ("workflow", "shards", "merge", "infra"',
     "with": 'PATH_KEYS = ("workflow", "shards", "merge", "adapter", "infra"'},
    {"replace": 'keys = ["workflow", "shards", "merge", "infra"]',
     "with": 'keys = ["workflow", "shards", "merge", "adapter", "infra"]'},
    {"replace": "keys = keys[:3]", "with": "keys = keys[:4]"}]}


@functools.lru_cache(maxsize=None)
def x0_text(name):
    """Section 0.1: one X0 file by git show at the design commit; a failed show or a digest mismatch reads red."""
    assert GIT, "git is not on PATH: red, never a skip (section 0.5)"
    p = subprocess.run([GIT, "-C", PLUGIN, "show", f"{X0_COMMIT}:./skills/pipeline/scripts/{name}"],
                       capture_output=True, timeout=RUN_TIMEOUT)
    assert p.returncode == 0, f"X0: git show {X0_COMMIT}:{name} failed (exit {p.returncode}): red"
    lines, want = X0[name]
    assert hashlib.sha256(p.stdout).hexdigest() == want, f"X0: {name} digest mismatch: red"
    text = p.stdout.decode("utf-8")
    assert len(text.splitlines()) == lines, f"X0: {name} holds {len(text.splitlines())} lines, not {lines}"
    return text


def put(path, text, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    if mode:
        os.chmod(path, mode)


def spy_install(tree, rel, key, log, fault=""):
    p = os.path.join(tree, rel)
    real = os.path.basename(p)[:-3] + "_real.py"
    os.replace(p, os.path.join(os.path.dirname(p), real))
    put(p, fill(SPY, PY=sys.executable, REAL=real, FAULT=fault, KEY=key, LOG=log), 0o755)


def live_cg_text():
    """The real CG's text (CODEBASE_GATE_SCRIPT=<path> points the live tests at another file); missing = red."""
    path = os.environ.get("CODEBASE_GATE_SCRIPT") or CG_LIVE
    if not os.path.isfile(path):
        pytest.fail(f"{MISSING_CG}: {os.path.basename(path)} is not a file. A missing target reads FAIL, never skip")
    with open(path, encoding="utf-8") as f:
        return f.read()


def make_tree(lab, base, fault=None, cg_text=None):
    """base live = a lean copy of the plugin's skills tree with the real CG; base sample = the same lean copy
    (section 0.4: mutation tests copy the whole tree) with X0 GP, PC0 and X0 LG put over it and SAMPLE_CG (or a
    mutant) as CG. Spies at the boundary log every GP and CH call (and PC's, for a pc fault)."""
    live = live_cg_text() if base == "live" else None
    t = lab.tmp(f"tree-{base}")
    shutil.copytree(SKILLS, t, dirs_exist_ok=True, ignore=LEAN)
    if base == "live":
        put(os.path.join(t, CG_REL), live, 0o755)
    else:
        put(os.path.join(t, GP_REL), x0_text("gate_phase.py"))
        put(os.path.join(t, PC_REL), plant(x0_text("pipeline_config.py"), PC0_PATCH))
        put(os.path.join(t, LG_REL), x0_text("ledger.py"))
        put(os.path.join(t, CG_REL), SAMPLE_CG if cg_text is None else cg_text, 0o755)
    who, mode = FAULTS.get(fault, (None, ""))
    spy_install(t, GP_REL, "--repo", "gp.log", mode if who == "gp" else "")
    spy_install(t, CH_REL, "--root", "ch.log", mode if who == "ch" else "")
    if who == "pc":
        spy_install(t, PC_REL, "--repo", "pc.log", mode)
    if fault == "gp-badcheck":
        put(os.path.join(t, "pipeline", "badcheck", "codebase_gate.py"), fill(BADCHECK, PY=sys.executable), 0o755)
    return t


def tree_of(lab, base, fault=None):
    key = (base, fault)
    if key not in lab.trees:
        lab.trees[key] = make_tree(lab, base, fault)
    return lab.trees[key]


def real_of(tree, rel):
    """The real script behind a spy (oracles read the real file, never the spy)."""
    p = os.path.join(tree, rel)
    q = p[:-3] + "_real.py"
    return q if os.path.exists(q) else p


# ---- section 0.5, test-only samples: SAMPLE_CG = the claims written as code, the target of the mutation proof ------
SAMPLE_CG = r'''#!/usr/bin/env python3
"""Test-only sample of codebase_gate.py (claims section 0.5, test-only samples): C-CODE-01..07 written as code so the
mutation proof has a target. It lives only inside test_codebase_gate.py and never ships."""
import json
import os
import posixpath
import re
import shlex
import stat
import subprocess
import sys
import tempfile
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
PC = os.path.join(HERE, "pipeline_config.py")
GP = os.path.join(HERE, "gate_phase.py")
CH = os.path.normpath(os.path.join(HERE, "..", "..", "execute", "scripts", "check_handoff.py"))
SLUG_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
HEX40 = re.compile(r"[0-9a-f]{40}")
DIGITS = re.compile(r"[0-9]+")
TIERS = ("A", "B", "C")
CAP = 100
BYTE_CAP = 65536
DEFAULT_N = 540
DEFAULT_CFG = ".truth/pipeline.toml"
SINGLE = ("--repo", "--slug", "--handoff", "--tier", "--config", "--timeout")
REPEAT = ("--code-path", "--owned")
REQUIRED = ("--repo", "--slug", "--handoff", "--tier")
RUN_SCHEMA = "truth-run-result/1"
STATUSES = ("pass", "fail", "skip", "error")
RESULT_KEYS = ("schema", "commit", "results", "env_error")
REPORT_KEYS = ("gate", "tier", "runner", "kind", "verdict_before", "advisory", "step", "token", "detail",
               "detail_count", "commit", "tree", "handoff_check", "run_exit")


def child_env(extra=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(extra or {})
    return env


def norm(p):
    return posixpath.normpath(p)


def under(p, q):
    return q == "." or p == q or p.startswith(q + "/")


def one_object(text):
    if not isinstance(text, str):
        return None
    s = text.strip()
    try:
        obj, end = json.JSONDecoder().raw_decode(s)
    except ValueError:
        return None
    return obj if isinstance(obj, dict) and end == len(s) else None


def refuse(token, detail, phase="drive"):
    print(json.dumps({"ok": False, "exit": 2, "phase": phase, "error": f"{token}: {detail}"}))
    sys.exit(2)


def git(repo, *args):
    try:
        p = subprocess.run(["git", "--no-optional-locks", "-C", repo, *args], capture_output=True, env=child_env(),
                           timeout=120)
    except (OSError, subprocess.SubprocessError):
        return 1, b""
    return p.returncode, p.stdout


def regular(repo, rel):
    try:
        return stat.S_ISREG(os.lstat(os.path.join(repo, rel)).st_mode)
    except (OSError, ValueError):
        return False


def tracked_files(repo):
    rc, out = git(repo, "ls-files", "-z")
    if rc != 0:
        return None
    return sorted({x for x in out.decode("utf-8", "surrogateescape").split("\0") if x})


def code_files(repo, tracked, code_paths, owned):
    cps = [norm(cp) for cp in code_paths]
    return sorted(p for p in tracked if (not cps or any(under(p, cp) for cp in cps))
                  and not any(under(p, o) for o in owned) and regular(repo, p))


def rel_ok(p):
    return (isinstance(p, str) and p.strip() != "" and not p.startswith("/") and ".." not in p.split("/")
            and "\r" not in p and "\n" not in p)


def parse(argv, sub):
    a = {"code_path": [], "owned": [], "resume_only": False}
    seen = set()
    i = 0
    while i < len(argv):
        f = argv[i]
        if f == "--resume-only" and sub == "drive":
            if a["resume_only"]:
                return None, "--resume-only given twice"
            a["resume_only"] = True
            i += 1
            continue
        if f not in SINGLE and f not in REPEAT:
            return None, f"unknown argument {f!r}"
        if i + 1 >= len(argv):
            return None, f"{f} needs a value"
        key = f[2:].replace("-", "_")
        if f in REPEAT:
            a[key].append(argv[i + 1])
        elif f in seen:
            return None, f"{f} given twice"
        else:
            a[key] = argv[i + 1]
        seen.add(f)
        i += 2
    for f in REQUIRED:
        if f not in seen:
            return None, f"{f} is required"
    if not SLUG_RE.fullmatch(a["slug"]):
        return None, f"--slug {a['slug']!r} does not match [A-Za-z0-9][A-Za-z0-9._-]*"
    if a["tier"] not in TIERS:
        return None, f"--tier {a['tier']!r} is not A, B or C"
    if "--timeout" in seen:
        if not DIGITS.fullmatch(a["timeout"]) or int(a["timeout"]) < 1:
            return None, f"--timeout {a['timeout']!r} must be digits, at least 1"
        a["timeout"] = int(a["timeout"])
    elif sub == "check":
        return None, "--timeout is required"
    else:
        a["timeout"] = DEFAULT_N
    a.setdefault("config", DEFAULT_CFG)
    for f, vals in (("--handoff", [a["handoff"]]), ("--config", [a["config"]]), ("--code-path", a["code_path"]),
                    ("--owned", a["owned"])):
        for v in vals:
            if not rel_ok(v):
                return None, f"{f} {v!r}: blank, absolute, a .. segment or a line break"
    if not os.path.isdir(a["repo"]):
        return None, f"--repo {a['repo']!r} is not an existing folder"
    return a, None


def map_ok(cm):
    return isinstance(cm, dict) and isinstance(cm.get("path"), str)


def fixtures_ok(fx):
    """Malformed = not an object holding a string dir and a non-empty files list of objects with a string path.
    A bad id_pattern or claim_ids does not refuse: CH exits 2 on it and the re-hash gives HANDOFF_CHECK_FAILED."""
    return (isinstance(fx, dict) and isinstance(fx.get("dir"), str) and isinstance(fx.get("files"), list)
            and fx["files"] != [] and all(isinstance(e, dict) and isinstance(e.get("path"), str) for e in fx["files"]))


def handoff_paths(h):
    paths = [e["path"] for e in h["test_files"]]
    fx = h.get("fixtures")
    if isinstance(fx, dict):
        paths += [fx["dir"]] + [e["path"] for e in fx["files"]]
    if map_ok(h.get("claims_map")):
        paths.append(h.get("claims_map")["path"])
    if isinstance(h.get("claims_path"), str):
        paths.append(h["claims_path"])
    return paths


def load_handoff(repo, rel):
    if not regular(repo, rel):
        return None, f"{rel} names no regular file"
    try:
        with open(os.path.join(repo, rel), encoding="utf-8") as f:
            h = one_object(f.read())
    except (OSError, UnicodeDecodeError):
        h = None
    if h is None:
        return None, f"{rel} does not hold one JSON object"
    ids = h.get("test_ids")
    if not (isinstance(ids, list) and ids and all(isinstance(i, str) and i for i in ids)):
        return None, "test_ids is not a non-empty list of non-empty strings"
    tc = h.get("test_command")
    if not (isinstance(tc, str) and tc.strip() and "\n" not in tc and "\r" not in tc):
        return None, "test_command is blank or holds a line break"
    tf = h.get("test_files")
    if not (isinstance(tf, list) and tf and all(isinstance(e, dict) and isinstance(e.get("path"), str) for e in tf)):
        return None, "test_files is not a non-empty list of objects with a string path"
    if "fixtures" in h and not fixtures_ok(h["fixtures"]):
        return None, "fixtures is present but malformed"
    if "claims_map" in h and h["claims_map"] is not None and not map_ok(h["claims_map"]):
        return None, "claims_map is not null and not an object with a string path"
    for p in handoff_paths(h):
        if p.startswith("/") or ".." in p.split("/"):
            return None, f"handoff path {p!r} is absolute or holds a .. segment"
    return h, None


def owned_set(a, h):
    owned = {".truth", norm(a["handoff"])}
    if map_ok(h.get("claims_map")):
        owned.add(norm(h["claims_map"]["path"]))
    return owned | {norm(o) for o in a["owned"]}


def pc_report(repo, cfg_abs):
    """(exit, report, None), or (None, None, why) when PC's answer cannot be trusted."""
    try:
        p = subprocess.run([sys.executable, "-I", PC, "--repo", repo, "--config", cfg_abs], capture_output=True,
                           text=True, env=child_env(), cwd=repo, timeout=300)
    except (OSError, subprocess.SubprocessError) as e:
        return None, None, f"pipeline_config.py gave no answer ({type(e).__name__})"
    rep = one_object(p.stdout)
    if rep is None:
        return None, None, "pipeline_config.py printed not exactly one JSON object"
    if p.returncode not in (0, 1, 2) or rep.get("exit") != p.returncode:
        return None, None, f"pipeline_config.py exit {p.returncode}, report exit {rep.get('exit')!r}"
    reason = rep.get("reason")
    if p.returncode == 2 and not (isinstance(reason, str) and reason.startswith(("no ledger: ", "zero gates: "))):
        return None, None, str(reason)
    return p.returncode, rep, None


def dirty_paths(repo, code_paths, owned):
    rc, out = git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    if rc != 0:
        return None
    fields = out.decode("utf-8", "surrogateescape").split("\0")
    paths, i = [], 0
    while i < len(fields):
        entry = fields[i]
        i += 1
        if len(entry) < 4:
            continue
        paths.append(entry[3:])
        if "R" in entry[:2] or "C" in entry[:2]:
            if i < len(fields) and fields[i]:
                paths.append(fields[i])
            i += 1
    cps = [norm(cp) for cp in code_paths]
    return sorted({p for p in paths if (not cps or any(under(p, cp) for cp in cps))
                   and not any(under(p, o) for o in owned)})


def descended(repo, head):
    if not head:
        return False
    rc, _ = git(repo, "merge-base", "--is-ancestor", head, "HEAD")
    return rc == 0


def find_row(repo, rid):
    try:
        with open(os.path.join(repo, ".truth", "ledger.jsonl"), encoding="utf-8") as f:
            lines = f.read().splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    for line in lines:
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if isinstance(obj, dict) and obj.get("op") == "gate" and obj.get("id") == rid:
            return obj
    return None


# ---- drive: the refusals in claim order, the pre-read, then one GP call -----------------------------------------
def usage_step(c):
    a, why = parse(c["argv"], "drive")
    if a is None:
        return "usage", why
    c["a"], c["repo"] = a, os.path.abspath(a["repo"])
    c["cfg"], c["h_rel"] = norm(a["config"]), norm(a["handoff"])
    return None


def config_step(c):
    if not os.path.isfile(os.path.join(c["repo"], c["cfg"])):
        return "no_config", f"{c['cfg']} is not a file"
    return None


def pc_step(c):
    rc, rep, why = pc_report(c["repo"], os.path.join(c["repo"], c["cfg"]))
    if why is not None:
        return "config_check_failed", why
    c["rc"], c["rep"] = rc, rep
    return None


def mapping_step(c):
    reason, tier = c["rep"].get("reason"), c["a"]["tier"]
    if c["rc"] == 2 and isinstance(reason, str) and reason.startswith("zero gates: "):
        return "no_gate_mapping", reason
    gate = (c["rep"].get("gates") or {}).get("codebase")
    if not isinstance(gate, dict):
        return "no_gate_mapping", "the config maps no gate codebase"
    m = gate.get(tier)
    if not isinstance(m, dict):
        return "no_gate_mapping", f"gate codebase has no entry for tier {tier}"
    if m.get("runner") is None:
        return "no_gate_mapping", f"gate codebase maps tier {tier} to no runner"
    c["mapping"] = m
    return None


def handoff_step(c):
    h, why = load_handoff(c["repo"], c["h_rel"])
    if h is None:
        return "no_handoff", why
    c["h"] = h
    return None


def head_step(c):
    hd = c["h"].get("tests_worktree_head")
    if not (isinstance(hd, str) and HEX40.fullmatch(hd)):
        return "head_unknown", f"tests_worktree_head {hd!r} is not 40 lowercase hex"
    c["head"] = hd
    return None


def code_path_step(c):
    tracked = tracked_files(c["repo"])
    if tracked is None:
        return "code_path_empty", "git ls-files failed"
    c["tracked"], c["owned"] = tracked, owned_set(c["a"], c["h"])
    for cp in c["a"]["code_path"]:
        if not code_files(c["repo"], tracked, [cp], c["owned"]):
            return "code_path_empty", f"--code-path {cp} holds no tracked regular file outside the owned set"
    if not code_files(c["repo"], tracked, [], c["owned"]):
        return "code_path_empty", "the tracked tree holds no regular file outside the owned set"
    return None


def drive(argv):
    c = {"argv": argv}
    for fn in (usage_step, config_step, pc_step, mapping_step, handoff_step, head_step, code_path_step):
        bad = fn(c)
        if bad:
            refuse(*bad)
    a, repo, h = c["a"], c["repo"], c["h"]
    v = c["mapping"].get("verdict")
    proof_ok = v == "pass" or (v == "advisory" and a["tier"] == "C")
    dirty = dirty_paths(repo, a["code_path"], c["owned"])
    commit_ok = dirty == [] and descended(repo, c["head"])
    force = not (proof_ok and commit_ok)
    runner = c["mapping"]["runner"]
    runner_files = ((c["rep"].get("runners") or {}).get(runner) or {}).get("files") or []
    inputs = {c["h_rel"], c["cfg"]} | {e["path"] for e in h["test_files"]}
    if map_ok(h.get("claims_map")):
        inputs.add(h["claims_map"]["path"])
    if isinstance(h.get("fixtures"), dict):
        inputs |= {e["path"] for e in h["fixtures"]["files"]}
    inputs |= set(runner_files)
    inputs |= set(code_files(repo, c["tracked"], a["code_path"], c["owned"]))
    inputs = sorted(p for p in {norm(p) for p in inputs if isinstance(p, str)} if regular(repo, p))
    n = a["timeout"]
    cmd = [sys.executable, "-I", GP, "--repo", repo, "--slug", a["slug"], "--stage", "codebase"]
    if a["resume_only"]:
        cmd.append("--resume-only")
    else:
        cmd += (["--force"] if force else []) + ["--timeout", str(n + 60)]
    for p in inputs:
        cmd += ["--input", p]
    if not a["resume_only"]:
        cmd += ["--", sys.executable, "-I", os.path.abspath(__file__), "check", "--repo", repo, "--slug", a["slug"],
                "--handoff", c["h_rel"], "--tier", a["tier"], "--config", c["cfg"]]
        for cp in a["code_path"]:
            cmd += ["--code-path", cp]
        for o in a["owned"]:
            cmd += ["--owned", o]
        cmd += ["--timeout", str(n)]
    try:
        p = subprocess.run(cmd, cwd=repo, env=child_env(), capture_output=True, text=True, timeout=n + 180)
    except (OSError, subprocess.SubprocessError) as e:
        refuse("driver_void", f"gate_phase.py gave no answer ({type(e).__name__})")
    ans = one_object(p.stdout)
    if ans is None:
        refuse("driver_void", "gate_phase.py printed no JSON object")
    ans.pop("phase", None)
    extra = {"verdict_before": v, "proof_ok": proof_ok, "commit_ok": commit_ok, "step": None, "token": None,
             "detail": None, "commit": None, "tree": None}
    rid = ans.get("row_id")
    if isinstance(rid, int) and not isinstance(rid, bool):
        row = find_row(repo, rid)
        if row is not None:
            rep = one_object(row.get("report"))
            if rep is None:
                extra["token"] = "CHECK_UNREADABLE"
            else:
                for k in ("step", "token", "detail", "commit", "tree"):
                    extra[k] = rep.get(k)
    ans.update(extra)
    print(json.dumps(ans))
    sys.exit(p.returncode)


# ---- check: four steps in order, one report line ----------------------------------------------------------------
def proof_read(c):
    a, tier = c["a"], c["a"]["tier"]
    cfg_abs = os.path.join(c["repo"], norm(a["config"]))
    rc, rep, why = pc_report(c["repo"], cfg_abs)
    if why is not None:
        return "PROOF_UNREAD", []
    try:
        with open(cfg_abs, "rb") as f:
            c["cfg"] = tomllib.load(f)
    except (OSError, ValueError):
        return "PROOF_UNREAD", []
    m = ((rep.get("gates") or {}).get("codebase") or {}).get(tier)
    if not isinstance(m, dict):
        return "PROOF_UNREAD", []
    runner, v = m.get("runner"), m.get("verdict")
    c["runner"], c["verdict"] = runner, v
    if isinstance(runner, str):
        c["kind"] = ((rep.get("runners") or {}).get(runner) or {}).get("kind")
        c["runner_conf"] = (c["cfg"].get("runners") or {}).get(runner) or {}
    reason = rep.get("reason")
    if rc == 2 and (tier != "C" or not (isinstance(reason, str) and reason.startswith("no ledger: "))):
        return "PROOF_UNREAD", []
    codes = sorted(str(x) for x in m.get("findings") or [])
    if v == "pass":
        return None
    if v == "advisory" and tier == "C":
        return None
    if v == "advisory":
        return "ADVISORY_RUNNER", codes
    if v == "fail" and codes:
        return codes[0], codes
    return "PROOF_UNREAD", []


def rehash(c):
    h_abs = os.path.join(c["repo"], norm(c["a"]["handoff"]))
    try:
        p = subprocess.run([sys.executable, "-I", CH, h_abs, "--root", c["repo"]], capture_output=True, text=True,
                           env=child_env(), cwd=c["repo"], timeout=300)
    except (OSError, subprocess.SubprocessError) as e:
        return "HANDOFF_CHECK_FAILED", [f"check_handoff.py gave no answer ({type(e).__name__})"]
    ans = one_object(p.stdout)
    c["handoff_check"] = ans
    if ans is None:
        return "HANDOFF_CHECK_FAILED", ["check_handoff.py printed not exactly one JSON object"]
    if p.returncode not in (0, 1):
        return "HANDOFF_CHECK_FAILED", [f"check_handoff.py exit {p.returncode}"]
    if not isinstance(ans.get("ok"), bool) or ans["ok"] is not (p.returncode == 0):
        return "HANDOFF_CHECK_FAILED", ["check_handoff.py ok does not match its exit"]
    union = set()
    for k in ("edited", "missing", "added"):
        if isinstance(ans.get(k), list):
            union |= {str(x) for x in ans[k]}
    if union:
        return "HANDOFF_CHECK_FAILED", sorted(union)
    if ans.get("claims_map") != "ok":
        return "CLAIMS_MAP_NOT_OK", []
    if ans.get("fixtures") != "ok":
        return "FIXTURES_NOT_LOCKED", []
    if p.returncode == 1:
        return "HANDOFF_CHECK_FAILED", []
    return None


def commit_step(c):
    dirty = dirty_paths(c["repo"], c["a"]["code_path"], c["owned"])
    if dirty is None:
        return "tree_dirty", ["git status failed"]
    if dirty:
        return "tree_dirty", dirty
    head = c["h"].get("tests_worktree_head")
    if not descended(c["repo"], head):
        return "not_descended", [str(head)]
    return None


def judge_result(c, text):
    obj = one_object(text)
    if obj is None:
        return "RESULT_UNREADABLE", ["the result is not exactly one JSON object"]
    for k in RESULT_KEYS:
        if k not in obj:
            return "RESULT_UNREADABLE", [f"the result has no {k} key"]
    if obj["schema"] != RUN_SCHEMA:
        return "RESULT_UNREADABLE", [f"the result schema reads {obj['schema']!r}"]
    if not isinstance(obj["env_error"], bool):
        return "RESULT_UNREADABLE", ["env_error is not a boolean"]
    res = obj["results"]
    if not isinstance(res, dict):
        return "RESULT_UNREADABLE", ["results is not an object"]
    odd = sorted(k for k, s in res.items() if s not in STATUSES)
    if odd:
        return "RESULT_UNREADABLE", [f"a status outside pass, fail, skip, error for {odd[0]}"]
    if obj["commit"] != c["commit"]:
        return "RUN_OF_OTHER_COMMIT", [str(obj["commit"])]
    if obj["env_error"]:
        return "ENV_ERROR", []
    if not res:
        return "EMPTY_RESULT", []
    ids = c["h"]["test_ids"]
    missing = sorted(i for i in ids if i not in res)
    if missing:
        return "ID_MISSING", missing
    red = sorted(i for i in ids if res[i] != "pass")
    if red:
        return "ID_NOT_GREEN", red
    if c["kind"] == "ci-hosted" and obj.get("merged") is not True:
        return "UNMERGED_SHARD_RESULT", []
    return None


def run_step(c):
    if not c["h"]:
        return "RESULT_UNREADABLE", ["the handoff did not load in the check"]
    repo, n = c["repo"], c["a"]["timeout"]
    cmd = c["h"]["test_command"]
    fd, ids_path = tempfile.mkstemp(prefix="cg-ids-", suffix=".txt")
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        f.write("".join(i + "\n" for i in c["h"]["test_ids"]))
    result_path = None
    try:
        adapter = c["runner_conf"].get("adapter")
        if isinstance(adapter, str) and adapter:
            argv = [os.path.join(repo, adapter), "run", "--commit", c["commit"], "--test-command", cmd,
                    "--ids-file", ids_path]
            try:
                p = subprocess.run(argv, cwd=repo, env=child_env(), capture_output=True, text=True, timeout=n)
            except subprocess.TimeoutExpired:
                return "RESULT_UNREADABLE", [f"the adapter ran past {n} s"]
            except (OSError, subprocess.SubprocessError) as e:
                return "RESULT_UNREADABLE", [f"the adapter did not start ({type(e).__name__})"]
            if p.returncode != 0:
                return "RESULT_UNREADABLE", [f"the adapter exited {p.returncode}"]
            text = p.stdout
        else:
            fd, result_path = tempfile.mkstemp(prefix="cg-result-", suffix=".json")
            os.close(fd)
            os.unlink(result_path)
            env = child_env({"TRUTH_RUN_RESULT": result_path, "TRUTH_RUN_IDS": ids_path,
                             "TRUTH_RUN_COMMIT": c["commit"] or ""})
            try:
                p = subprocess.run(shlex.split(cmd), cwd=repo, env=env, capture_output=True, text=True, timeout=n)
            except subprocess.TimeoutExpired:
                return "RESULT_UNREADABLE", [f"the test command ran past {n} s"]
            except (OSError, ValueError, subprocess.SubprocessError) as e:
                return "RESULT_UNREADABLE", [f"the test command did not start ({type(e).__name__})"]
            c["run_exit"] = p.returncode
            if p.returncode != 0:
                return "RESULT_UNREADABLE", [f"the test command exited {p.returncode}"]
            try:
                with open(result_path, encoding="utf-8") as f:
                    text = f.read()
            except (OSError, UnicodeDecodeError):
                return "RESULT_UNREADABLE", ["the test command wrote no result file"]
        return judge_result(c, text)
    finally:
        for q in (ids_path, result_path):
            if q and os.path.lexists(q):
                os.unlink(q)


def check(argv):
    a, why = parse(argv, "check")
    if a is None:
        refuse("usage", why, phase="check")
    repo = os.path.abspath(a["repo"])
    rc1, out1 = git(repo, "rev-parse", "--verify", "HEAD")
    rc2, out2 = git(repo, "rev-parse", "--verify", "HEAD^{tree}")
    c = {"a": a, "repo": repo, "commit": out1.decode().strip() if rc1 == 0 else None,
         "tree": out2.decode().strip() if rc2 == 0 else None, "handoff_check": None, "run_exit": None,
         "runner": None, "kind": None, "verdict": None, "cfg": {}, "runner_conf": {}}
    h, _ = load_handoff(repo, norm(a["handoff"]))
    c["h"] = h or {}
    c["owned"] = owned_set(a, c["h"])
    rep = dict.fromkeys(REPORT_KEYS)
    rep["detail"] = []
    steps = (("proof_read", proof_read), ("rehash", rehash), ("commit", commit_step), ("run", run_step))
    for name, fn in steps:
        bad = fn(c)
        if bad:
            rep["step"], rep["token"], rep["detail"] = name, bad[0], sorted(str(d) for d in bad[1])
            break
    rep["detail_count"] = len(rep["detail"])
    rep["detail"] = rep["detail"][:CAP]
    hc = c["handoff_check"]
    if isinstance(hc, dict):
        hc = {k: (sorted(v, key=str)[:CAP] if isinstance(v, list) else v) for k, v in hc.items()}
    rep.update(gate="codebase", tier=a["tier"], runner=c["runner"], kind=c["kind"], verdict_before=c["verdict"],
               advisory=c["verdict"] == "advisory", commit=c["commit"], tree=c["tree"], handoff_check=hc,
               run_exit=c["run_exit"])
    line = json.dumps({k: rep[k] for k in REPORT_KEYS})
    cut = CAP
    while len(line.encode("utf-8")) + 1 >= BYTE_CAP and cut > 0:  # one shared cut, lowered until the line fits
        cut -= 1
        rep["detail"] = rep["detail"][:cut]
        if isinstance(hc, dict):
            rep["handoff_check"] = {k: (v[:cut] if isinstance(v, list) else v) for k, v in hc.items()}
        line = json.dumps({k: rep[k] for k in REPORT_KEYS})
    print(line)
    sys.exit(0 if rep["step"] is None else 1)


def main(argv):
    if argv[:1] == ["drive"]:
        drive(argv[1:])
    elif argv[:1] == ["check"]:
        check(argv[1:])
    else:
        refuse("usage", "the first word must be drive or check")


if __name__ == "__main__":
    main(sys.argv[1:])
'''

# The B_f mutants (section 0.5: SAMPLE_PATCHES), one per name the claims' B_f lines give, applied to SAMPLE_CG.
# Each anchor occurs exactly once in SAMPLE_CG (plant asserts it); the fixtures name the cases that must turn red.
SAMPLE_PATCHES = {m["name"]: m for m in (
    {"name": 'head null read as "any head"', "claim": "C-CODE-01", "plant": [
        {"replace": "    if not (isinstance(hd, str) and HEX40.fullmatch(hd)):",
         "with": "    if hd is not None and not (isinstance(hd, str) and HEX40.fullmatch(hd)):"},
        {"replace": "    if not head:\n        return False", "with": "    if not head:\n        return True"}]},
    {"name": "the token order swapped", "claim": "C-CODE-01", "plant": [
        {"replace": "mapping_step, handoff_step", "with": "handoff_step, mapping_step"}]},
    {"name": "`claims_map: null` refused", "claim": "C-CODE-01", "plant": [
        {"replace": 'h["claims_map"] is not None and ', "with": ""}]},
    {"name": 'the slug matched as a prefix', "claim": 'C-CODE-01', "plant": [
        {"replace": 'SLUG_RE.fullmatch(a["slug"])',
         "with": 'SLUG_RE.match(a["slug"])'}]},
    {"name": 'the slug anchored with a dollar sign', "claim": 'C-CODE-01', "plant": [
        {"replace": 'SLUG_RE.fullmatch(a["slug"])',
         "with": 're.match(r"[A-Za-z0-9][A-Za-z0-9._-]*$", a["slug"])'}]},
    {"name": 'the tier folded to upper case', "claim": 'C-CODE-01', "plant": [
        {"replace": 'if a["tier"] not in TIERS:',
         "with": 'if a["tier"].upper() not in TIERS:'}]},
    {"name": 'the timeout read as a loose integer', "claim": 'C-CODE-01', "plant": [
        {"replace": 'if not DIGITS.fullmatch(a["timeout"]) or int(a["timeout"]) < 1:',
         "with": 'if not re.fullmatch(r"\\s*[+-]?[0-9_]+\\s*", a["timeout"]) or int(a["timeout"]) < 1:'}]},
    {"name": 'the timeout checked with isdigit', "claim": 'C-CODE-01', "plant": [
        {"replace": 'if not DIGITS.fullmatch(a["timeout"]) or int(a["timeout"]) < 1:',
         "with": 'if not a["timeout"].isdigit() or int(a["timeout"]) < 1:'}]},
    {"name": 'the timeout anchored with a dollar sign', "claim": 'C-CODE-01', "plant": [
        {"replace": 'if not DIGITS.fullmatch(a["timeout"]) or int(a["timeout"]) < 1:',
         "with": 'if not re.match(r"[0-9]+$", a["timeout"]) or int(a["timeout"]) < 1:'}]},
    {"name": 'a leading zero in the timeout refused', "claim": 'C-CODE-01', "plant": [
        {"replace": 'if not DIGITS.fullmatch(a["timeout"]) or int(a["timeout"]) < 1:',
         "with": 'if not re.fullmatch(r"[1-9][0-9]*", a["timeout"]):'}]},
    {"name": 'the repo folder left unchecked', "claim": 'C-CODE-01', "plant": [
        {"replace": ('    if not os.path.isdir(a["repo"]):\n'
                    '        return None, f"--repo {a[\'repo\']!r} is not an existing folder"\n'),
         "with": ''}]},
    {"name": 'a carriage return allowed in a flag path', "claim": 'C-CODE-01', "plant": [
        {"replace": ' and "\\r" not in p and "\\n" not in p)',
         "with": ' and "\\n" not in p)'}]},
    {"name": 'the blank and line-break checks kept for --handoff only', "claim": 'C-CODE-01', "plant": [
        {"replace": ('            if not rel_ok(v):\n'),
         "with": ('            if not (rel_ok(v) if f == "--handoff" else (isinstance(v, str) and not v.startswith("/") and ".." not in v.split("/"))):\n')}]},
    {"name": 'the .. check kept for --handoff only', "claim": 'C-CODE-01', "plant": [
        {"replace": ('            if not rel_ok(v):\n'),
         "with": ('            if not (rel_ok(v) if f == "--handoff" else (v.strip() != "" and not v.startswith("/") and "\\r" not in v and "\\n" not in v)):\n')}]},
    {"name": 'the absolute check kept for --handoff only', "claim": 'C-CODE-01', "plant": [
        {"replace": ('            if not rel_ok(v):\n'),
         "with": ('            if not (rel_ok(v) if f == "--handoff" else (v.strip() != "" and ".." not in v.split("/") and "\\r" not in v and "\\n" not in v)):\n')}]},
    {"name": 'a .. inside a name refused in a flag path', "claim": 'C-CODE-01', "plant": [
        {"replace": 'and ".." not in p.split("/")',
         "with": 'and ".." not in p'}]},
    {"name": 'a .. inside a name refused in a handoff path', "claim": 'C-CODE-01', "plant": [
        {"replace": 'if p.startswith("/") or ".." in p.split("/"):',
         "with": 'if p.startswith("/") or ".." in p:'}]},
    {"name": 'a folder accepted as the config', "claim": 'C-CODE-01', "plant": [
        {"replace": 'os.path.isfile(os.path.join(c["repo"], c["cfg"]))',
         "with": 'os.path.exists(os.path.join(c["repo"], c["cfg"]))'}]},
    {"name": 'only the first JSON object of the handoff read', "claim": 'C-CODE-01', "plant": [
        {"replace": ('            h = one_object(f.read())\n'),
         "with": ('            _t = f.read().strip()\n'
                 '            try:\n'
                 '                h, _e = json.JSONDecoder().raw_decode(_t)\n'
                 '            except ValueError:\n'
                 '                h = None\n'
                 '            if not isinstance(h, dict):\n'
                 '                h = None\n')}]},
    {"name": 'a number allowed among the test ids', "claim": 'C-CODE-01', "plant": [
        {"replace": 'all(isinstance(i, str) and i for i in ids)',
         "with": 'all(i for i in ids)'}]},
    {"name": 'a carriage return allowed in test_command', "claim": 'C-CODE-01', "plant": [
        {"replace": '"\\n" not in tc and "\\r" not in tc',
         "with": '"\\n" not in tc'}]},
    {"name": 'fixtures read by truthiness', "claim": 'C-CODE-01', "plant": [
        {"replace": 'if "fixtures" in h and not fixtures_ok(h["fixtures"]):',
         "with": 'if h.get("fixtures") and not fixtures_ok(h["fixtures"]):'}]},
    {"name": 'absent fixtures refused as no_handoff', "claim": 'C-CODE-01', "plant": [
        {"replace": 'if "fixtures" in h and not fixtures_ok(h["fixtures"]):',
         "with": 'if not fixtures_ok(h.get("fixtures")):'}]},
    {"name": 'an empty fixtures file list accepted', "claim": 'C-CODE-01', "plant": [
        {"replace": ' and fx["files"] != []',
         "with": ''}]},
    {"name": 'fixtures checked as an object only', "claim": 'C-CODE-01', "plant": [
        {"replace": ('    return (isinstance(fx, dict) and isinstance(fx.get("dir"), str) and isinstance(fx.get("files"), list)\n'
                    '            and fx["files"] != [] and all(isinstance(e, dict) and isinstance(e.get("path"), str) for e in fx["files"]))\n'),
         "with": ('    return isinstance(fx, dict)\n')}]},
    {"name": 'claims_map read by truthiness', "claim": 'C-CODE-01', "plant": [
        {"replace": 'if "claims_map" in h and h["claims_map"] is not None and not map_ok(h["claims_map"]):',
         "with": 'if h.get("claims_map") and not map_ok(h["claims_map"]):'}]},
    {"name": 'the claims_map path left unchecked', "claim": 'C-CODE-01', "plant": [
        {"replace": ('    if map_ok(h.get("claims_map")):\n'
                    '        paths.append(h.get("claims_map")["path"])\n'),
         "with": ''}]},
    {"name": 'the fixtures dir left unchecked', "claim": 'C-CODE-01', "plant": [
        {"replace": 'paths += [fx["dir"]] + [e["path"] for e in fx["files"]]',
         "with": 'paths += [e["path"] for e in fx["files"]]'}]},
    {"name": 'claims_path left unchecked', "claim": 'C-CODE-01', "plant": [
        {"replace": ('    if isinstance(h.get("claims_path"), str):\n'
                    '        paths.append(h["claims_path"])\n'),
         "with": ''}]},
    {"name": 'id_pattern and claim_ids checked before the re-hash', "claim": 'C-CODE-01', "plant": [
        {"replace": ' and fx["files"] != []',
         "with": ' and fx["files"] != [] and isinstance(fx.get("id_pattern"), str) and isinstance(fx.get("claim_ids"), list) and fx["claim_ids"] != []'}]},
    {"name": 'an id_pattern that does not compile refused as no_handoff', "claim": 'C-CODE-01', "plant": [
        {"replace": ('def fixtures_ok(fx):\n'),
         "with": ('def _compiles(p):\n'
                 '    try:\n'
                 '        re.compile(p)\n'
                 '        return True\n'
                 '    except (re.error, TypeError):\n'
                 '        return False\n'
                 '\n'
                 '\n'
                 'def fixtures_ok(fx):\n')},
        {"replace": ' and fx["files"] != []',
         "with": ' and fx["files"] != [] and _compiles(fx.get("id_pattern"))'}]},
    {"name": 'any letter accepted in the head', "claim": 'C-CODE-01', "plant": [
        {"replace": 'HEX40 = re.compile(r"[0-9a-f]{40}")',
         "with": 'HEX40 = re.compile(r"[0-9a-z]{40}")'}]},
    {"name": 'the head anchored with a dollar sign', "claim": 'C-CODE-01', "plant": [
        {"replace": 'HEX40 = re.compile(r"[0-9a-f]{40}")',
         "with": ('class _H:\n'
                 '    def fullmatch(self, s):\n'
                 '        return re.match(r"[0-9a-f]{40}$", s)\n'
                 '\n'
                 '\n'
                 'HEX40 = _H()')}]},
    {"name": 'a code path read as one pool', "claim": 'C-CODE-01', "plant": [
        {"replace": ('    for cp in c["a"]["code_path"]:\n'
                    '        if not code_files(c["repo"], tracked, [cp], c["owned"]):\n'
                    '            return "code_path_empty", f"--code-path {cp} holds no tracked regular file outside the owned set"\n'),
         "with": ('    if c["a"]["code_path"] and not code_files(c["repo"], tracked, c["a"]["code_path"], c["owned"]):\n'
                 '        return "code_path_empty", "none"\n')}]},
    {"name": 'only the first --code-path checked', "claim": 'C-CODE-01', "plant": [
        {"replace": ('    for cp in c["a"]["code_path"]:\n'),
         "with": ('    for cp in c["a"]["code_path"][:1]:\n')}]},
    {"name": 'only the last --code-path checked', "claim": 'C-CODE-01', "plant": [
        {"replace": ('    for cp in c["a"]["code_path"]:\n'),
         "with": ('    for cp in c["a"]["code_path"][-1:]:\n')}]},
    {"name": "the commit step before the re-hash", "claim": "C-CODE-02", "plant": [
        {"replace": '("rehash", rehash), ("commit", commit_step)',
         "with": '("commit", commit_step), ("rehash", rehash)'}]},
    {"name": "the cap dropped", "claim": "C-CODE-02", "plant": [
        {"replace": '    rep["detail"] = rep["detail"][:CAP]', "with": '    rep["detail"] = rep["detail"]'}]},
    {"name": 'the check exits 2 on a failed step', "claim": 'C-CODE-02', "plant": [
        {"replace": 'sys.exit(0 if rep["step"] is None else 1)',
         "with": 'sys.exit(0 if rep["step"] is None else 2)'}]},
    {"name": 'the byte cap dropped', "claim": 'C-CODE-02', "plant": [
        {"replace": ('BYTE_CAP = 65536\n'),
         "with": ('BYTE_CAP = 10 ** 9\n')}]},
    {"name": 'only the detail cut to fit the byte cap', "claim": 'C-CODE-02', "plant": [
        {"replace": ('            rep["handoff_check"] = {k: (v[:cut] if isinstance(v, list) else v) for k, v in hc.items()}\n'),
         "with": ('            pass\n')}]},
    {"name": 'the line cut to a margin under the byte cap', "claim": 'C-CODE-02', "plant": [
        {"replace": 'while len(line.encode("utf-8")) + 1 >= BYTE_CAP and cut > 0:',
         "with": 'while len(line.encode("utf-8")) + 1 >= BYTE_CAP - 4096 and cut > 0:'}]},
    {"name": 'detail_count taken after the byte-cap trim', "claim": 'C-CODE-02', "plant": [
        {"replace": ('        rep["detail"] = rep["detail"][:cut]\n'),
         "with": ('        rep["detail"] = rep["detail"][:cut]\n'
                 '        rep["detail_count"] = len(rep["detail"])\n')}]},
    {"name": 'the detail cut only for the re-hash step', "claim": 'C-CODE-02', "plant": [
        {"replace": ('    rep["detail"] = rep["detail"][:CAP]\n'),
         "with": ('    rep["detail"] = rep["detail"][:CAP] if rep["step"] == "rehash" else rep["detail"]\n')}]},
    {"name": 'the detail left uncut for the commit step', "claim": 'C-CODE-02', "plant": [
        {"replace": ('    rep["detail"] = rep["detail"][:CAP]\n'),
         "with": ('    rep["detail"] = rep["detail"][:CAP] if rep["step"] != "commit" else rep["detail"]\n')}]},
    {"name": 'the detail left uncut for the run step', "claim": 'C-CODE-02', "plant": [
        {"replace": ('    rep["detail"] = rep["detail"][:CAP]\n'),
         "with": ('    rep["detail"] = rep["detail"][:CAP] if rep["step"] != "run" else rep["detail"]\n')}]},
    {"name": 'commit and tree left null on a failed proof read', "claim": 'C-CODE-02', "plant": [
        {"replace": 'advisory=c["verdict"] == "advisory", commit=c["commit"], tree=c["tree"], handoff_check=hc,',
         "with": ('advisory=c["verdict"] == "advisory", commit=None if rep["step"] == "proof_read" else c["commit"],\n'
                 '               tree=None if rep["step"] == "proof_read" else c["tree"], handoff_check=hc,')}]},
    {"name": 'the cut fixed at the count that fits one width', "claim": 'C-CODE-02', "plant": [
        {"replace": ('    while len(line.encode("utf-8")) + 1 >= BYTE_CAP and cut > 0:  # one shared cut, lowered until the line fits\n'
                    '        cut -= 1\n'),
         "with": ('    if len(line.encode("utf-8")) + 1 >= BYTE_CAP:\n'
                 '        cut = 77\n')}]},
    {"name": "resume read before the proof", "claim": "C-CODE-03", "plant": [
        {"replace": "    force = not (proof_ok and commit_ok)", "with": "    force = not commit_ok"}]},
    {"name": "`unknown` read as pass", "claim": "C-CODE-03", "plant": [
        {"replace": '    if v == "pass":', "with": '    if v in ("pass", "unknown"):'}]},
    {"name": "advisory read as pass on tier B", "claim": "C-CODE-03", "plant": [
        {"replace": '    if v == "advisory" and tier == "C":', "with": '    if v == "advisory":'}]},
    {"name": 'the token taken from the last sorted code', "claim": 'C-CODE-03', "plant": [
        {"replace": 'return codes[0], codes',
         "with": 'return codes[-1], codes'}]},
    {"name": 'the detail cut to the first code', "claim": 'C-CODE-03', "plant": [
        {"replace": 'return codes[0], codes',
         "with": 'return codes[0], codes[:1]'}]},
    {"name": 'the token taken from a fixed list of codes', "claim": 'C-CODE-03', "plant": [
        {"replace": ('    if v == "fail" and codes:\n'
                    '        return codes[0], codes\n'),
         "with": ('    known = [x for x in codes if x in ("PROOF_STALE", "PROOF_FAILED", "UNKNOWN_RUNNER")]\n'
                 '    if v == "fail" and known:\n'
                 '        return known[0], codes\n')}]},
    {"name": 'tier C read as proven whatever the verdict', "claim": 'C-CODE-03', "plant": [
        {"replace": ('    codes = sorted(str(x) for x in m.get("findings") or [])\n'
                    '    if v == "pass":\n'
                    '        return None\n'),
         "with": ('    codes = sorted(str(x) for x in m.get("findings") or [])\n'
                 '    if v == "pass" or tier == "C":\n'
                 '        return None\n')}]},
    {"name": '`fail` read as proven on tier B', "claim": 'C-CODE-03', "plant": [
        {"replace": ('    codes = sorted(str(x) for x in m.get("findings") or [])\n'
                    '    if v == "pass":\n'
                    '        return None\n'),
         "with": ('    codes = sorted(str(x) for x in m.get("findings") or [])\n'
                 '    if v == "pass" or (v == "fail" and tier == "B"):\n'
                 '        return None\n')}]},
    {"name": 'an exit 2 inside the check read by its body on tier B', "claim": 'C-CODE-03', "plant": [
        {"replace": ('def pc_report(repo, cfg_abs):\n'),
         "with": ('def pc_report(repo, cfg_abs, strict=True):\n')},
        {"replace": ('    if p.returncode == 2 and not (isinstance(reason, str) and reason.startswith(("no ledger: ", "zero gates: "))):\n'),
         "with": ('    if strict and p.returncode == 2 and not (isinstance(reason, str) and reason.startswith(("no ledger: ", "zero gates: "))):\n')},
        {"replace": ('    rc, rep, why = pc_report(c["repo"], cfg_abs)\n'),
         "with": ('    rc, rep, why = pc_report(c["repo"], cfg_abs, strict=False)\n')},
        {"replace": ('    if rc == 2 and (tier != "C" or not (isinstance(reason, str) and reason.startswith("no ledger: "))):\n'),
         "with": ('    if rc == 2 and tier == "A":\n')}]},
    {"name": 'an exit 2 inside the check read by its body on tier C', "claim": 'C-CODE-03', "plant": [
        {"replace": ('def pc_report(repo, cfg_abs):\n'),
         "with": ('def pc_report(repo, cfg_abs, strict=True):\n')},
        {"replace": ('    if p.returncode == 2 and not (isinstance(reason, str) and reason.startswith(("no ledger: ", "zero gates: "))):\n'),
         "with": ('    if strict and p.returncode == 2 and not (isinstance(reason, str) and reason.startswith(("no ledger: ", "zero gates: "))):\n')},
        {"replace": ('    rc, rep, why = pc_report(c["repo"], cfg_abs)\n'),
         "with": ('    rc, rep, why = pc_report(c["repo"], cfg_abs, strict=False)\n')},
        {"replace": ('    if rc == 2 and (tier != "C" or not (isinstance(reason, str) and reason.startswith("no ledger: "))):\n'),
         "with": ('    if rc == 2 and tier != "C":\n')}]},
    {"name": 'any exit 2 inside the check read by its body', "claim": 'C-CODE-03', "plant": [
        {"replace": ('def pc_report(repo, cfg_abs):\n'),
         "with": ('def pc_report(repo, cfg_abs, strict=True):\n')},
        {"replace": ('    if p.returncode == 2 and not (isinstance(reason, str) and reason.startswith(("no ledger: ", "zero gates: "))):\n'),
         "with": ('    if strict and p.returncode == 2 and not (isinstance(reason, str) and reason.startswith(("no ledger: ", "zero gates: "))):\n')},
        {"replace": ('    rc, rep, why = pc_report(c["repo"], cfg_abs)\n'),
         "with": ('    rc, rep, why = pc_report(c["repo"], cfg_abs, strict=False)\n')},
        {"replace": ('    reason = rep.get("reason")\n'
                    '    if rc == 2 and (tier != "C" or not (isinstance(reason, str) and reason.startswith("no ledger: "))):\n'
                    '        return "PROOF_UNREAD", []\n'),
         "with": ''}]},
    {"name": '`fixtures: "unlocked"` accepted', "claim": "C-CODE-04", "plant": [
        {"replace": '    if ans.get("fixtures") != "ok":',
         "with": '    if ans.get("fixtures") not in ("ok", "unlocked"):'}]},
    {"name": "`added` ignored", "claim": "C-CODE-04", "plant": [
        {"replace": '("edited", "missing", "added")', "with": '("edited", "missing")'}]},
    {"name": "CH found through PATH", "claim": "C-CODE-04", "plant": [
        {"replace": 'CH = os.path.normpath(os.path.join(HERE, "..", "..", "execute", "scripts", "check_handoff.py"))',
         "with": 'CH = __import__("shutil").which("check_handoff.py") or "check_handoff.py"'}]},
    {"name": '`edited` ignored', "claim": 'C-CODE-04', "plant": [
        {"replace": '("edited", "missing", "added")',
         "with": '("missing", "added")'}]},
    {"name": '`missing` ignored', "claim": 'C-CODE-04', "plant": [
        {"replace": '("edited", "missing", "added")',
         "with": '("edited", "added")'}]},
    {"name": 'the union read from the first non-empty list only', "claim": 'C-CODE-04', "plant": [
        {"replace": ('            union |= {str(x) for x in ans[k]}\n'),
         "with": ('            union |= {str(x) for x in ans[k]}\n'
                 '            if union:\n'
                 '                break\n')}]},
    {"name": "the detail left in CH's order", "claim": 'C-CODE-04', "plant": [
        {"replace": ('    union = set()\n'),
         "with": ('    union = []\n')},
        {"replace": ('            union |= {str(x) for x in ans[k]}\n'),
         "with": ('            union += [str(x) for x in ans[k]]\n')},
        {"replace": ('        return "HANDOFF_CHECK_FAILED", sorted(union)\n'),
         "with": ('        return "HANDOFF_CHECK_FAILED", union\n')},
        {"replace": 'rep["step"], rep["token"], rep["detail"] = name, bad[0], sorted(str(d) for d in bad[1])',
         "with": 'rep["step"], rep["token"], rep["detail"] = name, bad[0], [str(d) for d in bad[1]]'}]},
    {"name": 'the claims map token checked before the lists', "claim": 'C-CODE-04', "plant": [
        {"replace": ('    union = set()\n'
                    '    for k in ("edited", "missing", "added"):\n'
                    '        if isinstance(ans.get(k), list):\n'
                    '            union |= {str(x) for x in ans[k]}\n'
                    '    if union:\n'
                    '        return "HANDOFF_CHECK_FAILED", sorted(union)\n'
                    '    if ans.get("claims_map") != "ok":\n'
                    '        return "CLAIMS_MAP_NOT_OK", []\n'),
         "with": ('    if ans.get("claims_map") != "ok":\n'
                 '        return "CLAIMS_MAP_NOT_OK", []\n'
                 '    union = set()\n'
                 '    for k in ("edited", "missing", "added"):\n'
                 '        if isinstance(ans.get(k), list):\n'
                 '            union |= {str(x) for x in ans[k]}\n'
                 '    if union:\n'
                 '        return "HANDOFF_CHECK_FAILED", sorted(union)\n')}]},
    {"name": 'the fixtures token checked before the lists', "claim": 'C-CODE-04', "plant": [
        {"replace": ('    union = set()\n'
                    '    for k in ("edited", "missing", "added"):\n'
                    '        if isinstance(ans.get(k), list):\n'
                    '            union |= {str(x) for x in ans[k]}\n'
                    '    if union:\n'
                    '        return "HANDOFF_CHECK_FAILED", sorted(union)\n'
                    '    if ans.get("claims_map") != "ok":\n'
                    '        return "CLAIMS_MAP_NOT_OK", []\n'
                    '    if ans.get("fixtures") != "ok":\n'
                    '        return "FIXTURES_NOT_LOCKED", []\n'),
         "with": ('    if ans.get("fixtures") != "ok":\n'
                 '        return "FIXTURES_NOT_LOCKED", []\n'
                 '    union = set()\n'
                 '    for k in ("edited", "missing", "added"):\n'
                 '        if isinstance(ans.get(k), list):\n'
                 '            union |= {str(x) for x in ans[k]}\n'
                 '    if union:\n'
                 '        return "HANDOFF_CHECK_FAILED", sorted(union)\n'
                 '    if ans.get("claims_map") != "ok":\n'
                 '        return "CLAIMS_MAP_NOT_OK", []\n')}]},
    {"name": 'the fixtures token checked before the claims map token', "claim": 'C-CODE-04', "plant": [
        {"replace": ('    if ans.get("claims_map") != "ok":\n'
                    '        return "CLAIMS_MAP_NOT_OK", []\n'
                    '    if ans.get("fixtures") != "ok":\n'
                    '        return "FIXTURES_NOT_LOCKED", []\n'),
         "with": ('    if ans.get("fixtures") != "ok":\n'
                 '        return "FIXTURES_NOT_LOCKED", []\n'
                 '    if ans.get("claims_map") != "ok":\n'
                 '        return "CLAIMS_MAP_NOT_OK", []\n')}]},
    {"name": 'the exit-1 token checked before the two locks', "claim": 'C-CODE-04', "plant": [
        {"replace": ('    if ans.get("claims_map") != "ok":\n'
                    '        return "CLAIMS_MAP_NOT_OK", []\n'
                    '    if ans.get("fixtures") != "ok":\n'
                    '        return "FIXTURES_NOT_LOCKED", []\n'
                    '    if p.returncode == 1:\n'
                    '        return "HANDOFF_CHECK_FAILED", []\n'
                    '    return None\n'),
         "with": ('    if p.returncode == 1:\n'
                 '        return "HANDOFF_CHECK_FAILED", []\n'
                 '    if ans.get("claims_map") != "ok":\n'
                 '        return "CLAIMS_MAP_NOT_OK", []\n'
                 '    if ans.get("fixtures") != "ok":\n'
                 '        return "FIXTURES_NOT_LOCKED", []\n'
                 '    return None\n')}]},
    {"name": 'claims_map not ok passes', "claim": 'C-CODE-04', "plant": [
        {"replace": ('    if ans.get("claims_map") != "ok":\n'
                    '        return "CLAIMS_MAP_NOT_OK", []\n'),
         "with": ''}]},
    {"name": 'CH run without `-I`', "claim": 'C-CODE-04', "plant": [
        {"replace": 'p = subprocess.run([sys.executable, "-I", CH, h_abs, "--root", c["repo"]]',
         "with": 'p = subprocess.run([sys.executable, CH, h_abs, "--root", c["repo"]]'}]},
    {"name": 'CH given a relative handoff path', "claim": 'C-CODE-04', "plant": [
        {"replace": 'p = subprocess.run([sys.executable, "-I", CH, h_abs, "--root", c["repo"]]',
         "with": 'p = subprocess.run([sys.executable, "-I", CH, norm(c["a"]["handoff"]), "--root", c["repo"]]'}]},
    {"name": 'handoff_check left null', "claim": 'C-CODE-04', "plant": [
        {"replace": ('    c["handoff_check"] = ans\n'),
         "with": ''}]},
    {"name": "handoff_check lists left in CH's order", "claim": 'C-CODE-04', "plant": [
        {"replace": 'sorted(v, key=str)[:CAP] if isinstance(v, list)',
         "with": 'v[:CAP] if isinstance(v, list)'}]},
    {"name": 'handoff_check `added` not cut', "claim": 'C-CODE-04', "plant": [
        {"replace": 'sorted(v, key=str)[:CAP] if isinstance(v, list) else v',
         "with": 'sorted(v, key=str)[:CAP] if isinstance(v, list) and k != "added" else v'}]},
    {"name": 'CH exit 2 read as a plain answer', "claim": 'C-CODE-04', "plant": [
        {"replace": 'if p.returncode not in (0, 1):',
         "with": 'if p.returncode not in (0, 1, 2):'}]},
    {"name": 'a CH exit outside 0 and 1 accepted', "claim": 'C-CODE-04', "plant": [
        {"replace": ('    if p.returncode not in (0, 1):\n'
                    '        return "HANDOFF_CHECK_FAILED", [f"check_handoff.py exit {p.returncode}"]\n'),
         "with": ''}]},
    {"name": "CH's stdout read by its first JSON object", "claim": 'C-CODE-04', "plant": [
        {"replace": ('    ans = one_object(p.stdout)\n'
                    '    c["handoff_check"] = ans\n'),
         "with": ('    try:\n'
                 '        ans = json.JSONDecoder().raw_decode(p.stdout.strip())[0]\n'
                 '    except ValueError:\n'
                 '        ans = None\n'
                 '    ans = ans if isinstance(ans, dict) else None\n'
                 '    c["handoff_check"] = ans\n')}]},
    {"name": 'handoff_check holding any JSON value CH printed', "claim": 'C-CODE-04', "plant": [
        {"replace": ('    ans = one_object(p.stdout)\n'
                    '    c["handoff_check"] = ans\n'),
         "with": ('    ans = one_object(p.stdout)\n'
                 '    try:\n'
                 '        c["handoff_check"] = json.loads(p.stdout)\n'
                 '    except ValueError:\n'
                 '        c["handoff_check"] = None\n')}]},
    {"name": 'an unreadable CH answer given an empty detail', "claim": 'C-CODE-04', "plant": [
        {"replace": ('        return "HANDOFF_CHECK_FAILED", ["check_handoff.py printed not exactly one JSON object"]\n'),
         "with": ('        return "HANDOFF_CHECK_FAILED", []\n')}]},
    {"name": 'ok and the exit code not compared', "claim": 'C-CODE-04', "plant": [
        {"replace": 'if not isinstance(ans.get("ok"), bool) or ans["ok"] is not (p.returncode == 0):',
         "with": 'if not isinstance(ans.get("ok"), bool):'}]},
    {"name": 'ok compared by equality, a number 1 read as true', "claim": 'C-CODE-04', "plant": [
        {"replace": ('    if not isinstance(ans.get("ok"), bool) or ans["ok"] is not (p.returncode == 0):\n'),
         "with": ('    if ans.get("ok") != (p.returncode == 0):\n')}]},
    {"name": 'an exit 1 with nothing listed read as a pass', "claim": 'C-CODE-04', "plant": [
        {"replace": ('    if p.returncode == 1:\n'
                    '        return "HANDOFF_CHECK_FAILED", []\n'
                    '    return None\n'
                    '\n'
                    '\n'
                    'def commit_step'),
         "with": ('    return None\n'
                 '\n'
                 '\n'
                 'def commit_step')}]},
    {"name": 'the lists read only after an exit 1', "claim": 'C-CODE-04', "plant": [
        {"replace": ('    if union:\n'),
         "with": ('    if union and p.returncode == 1:\n')}]},
    {"name": 'the re-hash left out on tiers A and B', "claim": 'C-CODE-04', "plant": [
        {"replace": '("rehash", rehash)',
         "with": '("rehash", rehash if a["tier"] == "C" else (lambda _c: None))'}]},
    {"name": 'the test run reached after a re-hash failure', "claim": 'C-CODE-04', "plant": [
        {"replace": ('sorted(str(d) for d in bad[1])\n'
                    '            break\n'),
         "with": ('sorted(str(d) for d in bad[1])\n'
                 '            if name != "rehash":\n'
                 '                break\n')}]},
    {"name": "untracked files ignored", "claim": "C-CODE-05", "plant": [
        {"replace": '"--untracked-files=all"', "with": '"--untracked-files=no"'}]},
    {"name": "`--is-ancestor` arguments swapped", "claim": "C-CODE-05", "plant": [
        {"replace": 'head, "HEAD"', "with": '"HEAD", head'}]},
    {"name": "the pre-read after resume", "claim": "C-CODE-05", "plant": [
        {"replace": "    force = not (proof_ok and commit_ok)", "with": "    force = not proof_ok"}]},
    {"name": 'an owned path matched as a string prefix', "claim": 'C-CODE-05', "plant": [
        {"replace": ('    return sorted({p for p in paths if (not cps or any(under(p, cp) for cp in cps))\n'
                    '                   and not any(under(p, o) for o in owned)})'),
         "with": ('    return sorted({p for p in paths if (not cps or any(under(p, cp) for cp in cps))\n'
                 '                   and not any(p.startswith(o) for o in owned)})')}]},
    {"name": 'a code path matched as a string prefix', "claim": 'C-CODE-05', "plant": [
        {"replace": ('    return sorted({p for p in paths if (not cps or any(under(p, cp) for cp in cps))\n'
                    '                   and not any(under(p, o) for o in owned)})'),
         "with": ('    return sorted({p for p in paths if (not cps or any(p.startswith(cp) for cp in cps))\n'
                 '                   and not any(under(p, o) for o in owned)})')}]},
    {"name": 'a path equal to an owned path not read as owned', "claim": 'C-CODE-05', "plant": [
        {"replace": ('    return sorted({p for p in paths if (not cps or any(under(p, cp) for cp in cps))\n'
                    '                   and not any(under(p, o) for o in owned)})'),
         "with": ('    return sorted({p for p in paths if (not cps or any(under(p, cp) for cp in cps))\n'
                 '                   and not any(p.startswith(o + "/") for o in owned)})')}]},
    {"name": '`.truth` left out of the owned set', "claim": 'C-CODE-05', "plant": [
        {"replace": ('    owned = {".truth", norm(a["handoff"])}\n'),
         "with": ('    owned = {norm(a["handoff"])}\n')}]},
    {"name": 'the handoff left out of the owned set', "claim": 'C-CODE-05', "plant": [
        {"replace": ('    owned = {".truth", norm(a["handoff"])}\n'),
         "with": ('    owned = {".truth"}\n')}]},
    {"name": 'the claims map left out of the owned set', "claim": 'C-CODE-05', "plant": [
        {"replace": ('        owned.add(norm(h["claims_map"]["path"]))\n'),
         "with": ('        pass\n')}]},
    {"name": 'the --owned values left out of the owned set', "claim": 'C-CODE-05', "plant": [
        {"replace": ('    return owned | {norm(o) for o in a["owned"]}\n'),
         "with": ('    return owned\n')}]},
    {"name": 'only the first --code-path used', "claim": 'C-CODE-05', "plant": [
        {"replace": ('    cps = [norm(cp) for cp in code_paths]\n'
                    '    return sorted({p for p in paths'),
         "with": ('    cps = [norm(cp) for cp in code_paths[:1]]\n'
                 '    return sorted({p for p in paths')}]},
    {"name": 'only the last --code-path used', "claim": 'C-CODE-05', "plant": [
        {"replace": ('    cps = [norm(cp) for cp in code_paths]\n'
                    '    return sorted({p for p in paths'),
         "with": ('    cps = [norm(cp) for cp in code_paths[-1:]]\n'
                 '    return sorted({p for p in paths')}]},
    {"name": 'untracked files listed one directory deep', "claim": 'C-CODE-05', "plant": [
        {"replace": '"--untracked-files=all"',
         "with": '"--untracked-files=normal"'}]},
    {"name": 'only untracked files counted', "claim": 'C-CODE-05', "plant": [
        {"replace": ('        paths.append(entry[3:])\n'),
         "with": ('        if entry[:2] == "??":\n'
                 '            paths.append(entry[3:])\n')}]},
    {"name": 'deleted files not counted', "claim": 'C-CODE-05', "plant": [
        {"replace": ('        paths.append(entry[3:])\n'),
         "with": ('        if "D" not in entry[:2]:\n'
                 '            paths.append(entry[3:])\n')}]},
    {"name": 'staged-only entries not counted', "claim": 'C-CODE-05', "plant": [
        {"replace": ('        paths.append(entry[3:])\n'),
         "with": ('        if entry[1] != " ":\n'
                 '            paths.append(entry[3:])\n')}]},
    {"name": 'the status read as lines, without -z', "claim": 'C-CODE-05', "plant": [
        {"replace": '"--porcelain=v1", "-z", "--untracked-files=all"',
         "with": '"--porcelain=v1", "--untracked-files=all"'},
        {"replace": ('    fields = out.decode("utf-8", "surrogateescape").split("\\0")\n'),
         "with": ('    fields = out.decode("utf-8", "surrogateescape").splitlines()\n')}]},
    {"name": 'a rename counted as a pair', "claim": 'C-CODE-05', "plant": [
        {"replace": ('    paths, i = [], 0\n'),
         "with": ('    paths, i, pair = [], 0, {}\n')},
        {"replace": ('                paths.append(fields[i])\n'),
         "with": ('                paths.append(fields[i])\n'
                 '                pair[fields[i]], pair[entry[3:]] = entry[3:], fields[i]\n')},
        {"replace": ('    return sorted({p for p in paths if (not cps or any(under(p, cp) for cp in cps))\n'
                    '                   and not any(under(p, o) for o in owned)})'),
         "with": ('    return sorted({p for p in paths if (not cps or any(under(q, cp) for cp in cps for q in (p, pair.get(p, p))))\n'
                 '                   and not any(under(p, o) for o in owned)})')}]},
    {"name": 'the descent checked before the tree', "claim": 'C-CODE-05', "plant": [
        {"replace": ('    if dirty:\n'
                    '        return "tree_dirty", dirty\n'
                    '    head = c["h"].get("tests_worktree_head")\n'
                    '    if not descended(c["repo"], head):\n'
                    '        return "not_descended", [str(head)]\n'
                    '    return None\n'),
         "with": ('    head = c["h"].get("tests_worktree_head")\n'
                 '    if not descended(c["repo"], head):\n'
                 '        return "not_descended", [str(head)]\n'
                 '    if dirty:\n'
                 '        return "tree_dirty", dirty\n'
                 '    return None\n')}]},
    {"name": 'a head equal to HEAD read as not descended', "claim": 'C-CODE-05', "plant": [
        {"replace": ('    rc, _ = git(repo, "merge-base", "--is-ancestor", head, "HEAD")\n'
                    '    return rc == 0\n'),
         "with": ('    rc, _ = git(repo, "merge-base", "--is-ancestor", head, "HEAD")\n'
                 '    rc2, out2 = git(repo, "rev-parse", "--verify", "HEAD")\n'
                 '    return rc == 0 and out2.decode().strip() != head\n')}]},
    {"name": 'the force flag leaving out the descent', "claim": 'C-CODE-05', "plant": [
        {"replace": ('    force = not (proof_ok and commit_ok)\n'),
         "with": ('    force = not (proof_ok and dirty == [])\n')}]},
    {"name": 'a failing git status read as clean in the check', "claim": 'C-CODE-05', "plant": [
        {"replace": ('    if dirty is None:\n'
                    '        return "tree_dirty", ["git status failed"]\n'),
         "with": ''}]},
    {"name": 'a failing git status read as clean in the pre-read', "claim": 'C-CODE-05', "plant": [
        {"replace": ('    commit_ok = dirty == [] and descended(repo, c["head"])\n'),
         "with": ('    commit_ok = not dirty and descended(repo, c["head"])\n')}]},
    {"name": 'the tree staged with git add -A', "claim": 'C-CODE-05', "plant": [
        {"replace": ('def commit_step(c):\n'),
         "with": ('def commit_step(c):\n'
                 '    git(c["repo"], "add", "-A")\n')}]},
    {"name": 'an empty commit made on a pass', "claim": 'C-CODE-05', "plant": [
        {"replace": ('        return "not_descended", [str(head)]\n'
                    '    return None\n'),
         "with": ('        return "not_descended", [str(head)]\n'
                 '    git(c["repo"], "-c", "user.name=m", "-c", "user.email=m@m", "commit", "-q", "--allow-empty", "-m", "x")\n'
                 '    return None\n')}]},
    {"name": "HEAD reset to the tests' head", "claim": 'C-CODE-05', "plant": [
        {"replace": ('        return "not_descended", [str(head)]\n'),
         "with": ('        git(c["repo"], "reset", "-q", "--hard", str(head))\n'
                 '        return "not_descended", [str(head)]\n')}]},
    {"name": "the tests' head checked out", "claim": 'C-CODE-05', "plant": [
        {"replace": ('        return "not_descended", [str(head)]\n'),
         "with": ('        git(c["repo"], "checkout", "-q", str(head))\n'
                 '        return "not_descended", [str(head)]\n')}]},
    {"name": "the tests' head merged in", "claim": 'C-CODE-05', "plant": [
        {"replace": ('        return "not_descended", [str(head)]\n'),
         "with": ('        git(c["repo"], "-c", "user.name=m", "-c", "user.email=m@m", "merge", "-q", "-s", "ours", "--allow-unrelated-histories", "-m", "x", str(head))\n'
                 '        return "not_descended", [str(head)]\n')}]},
    {"name": 'HEAD pushed to origin', "claim": 'C-CODE-05', "plant": [
        {"replace": ('        return "not_descended", [str(head)]\n'
                    '    return None\n'),
         "with": ('        return "not_descended", [str(head)]\n'
                 '    git(c["repo"], "push", "-q", "origin", "HEAD")\n'
                 '    return None\n')}]},
    {"name": 'ignored files counted', "claim": 'C-CODE-05', "plant": [
        {"replace": '"--untracked-files=all"',
         "with": '"--untracked-files=all", "--ignored"'}]},
    {"name": 'the old path of a rename left out', "claim": 'C-CODE-05', "plant": [
        {"replace": ('        if "R" in entry[:2] or "C" in entry[:2]:\n'
                    '            if i < len(fields) and fields[i]:\n'
                    '                paths.append(fields[i])\n'
                    '            i += 1\n'),
         "with": ('        if "R" in entry[:2] or "C" in entry[:2]:\n'
                 '            i += 1\n')}]},
    {"name": 'a path outside the code paths counted', "claim": 'C-CODE-05', "plant": [
        {"replace": ('    return sorted({p for p in paths if (not cps or any(under(p, cp) for cp in cps))\n'
                    '                   and not any(under(p, o) for o in owned)})'),
         "with": '    return sorted({p for p in paths if not any(under(p, o) for o in owned)})'}]},
    {"name": 'owned paths counted', "claim": 'C-CODE-05', "plant": [
        {"replace": ('    return sorted({p for p in paths if (not cps or any(under(p, cp) for cp in cps))\n'
                    '                   and not any(under(p, o) for o in owned)})'),
         "with": '    return sorted({p for p in paths if (not cps or any(under(p, cp) for cp in cps))})'}]},
    {"name": 'the head left out of the detail', "claim": 'C-CODE-05', "plant": [
        {"replace": 'return "not_descended", [str(head)]',
         "with": 'return "not_descended", []'}]},
    {"name": 'the pre-read leaving out the descent', "claim": 'C-CODE-05', "plant": [
        {"replace": 'commit_ok = dirty == [] and descended(repo, c["head"])',
         "with": 'commit_ok = dirty == []'}]},
    {"name": 'the pre-read leaving out the tree', "claim": 'C-CODE-05', "plant": [
        {"replace": 'commit_ok = dirty == [] and descended(repo, c["head"])',
         "with": 'commit_ok = descended(repo, c["head"])'}]},
    {"name": 'the pre-read counting owned paths', "claim": 'C-CODE-05', "plant": [
        {"replace": ('dirty = dirty_paths(repo, a["code_path"], c["owned"])\n'
                    '    commit_ok'),
         "with": ('dirty = dirty_paths(repo, a["code_path"], set())\n'
                 '    commit_ok')}]},
    {"name": 'the pre-read ignoring the code paths', "claim": 'C-CODE-05', "plant": [
        {"replace": ('dirty = dirty_paths(repo, a["code_path"], c["owned"])\n'
                    '    commit_ok'),
         "with": ('dirty = dirty_paths(repo, [], c["owned"])\n'
                 '    commit_ok')}]},
    {"name": 'git run without --no-optional-locks', "claim": 'C-CODE-05', "plant": [
        {"replace": '["git", "--no-optional-locks", "-C", repo, *args]',
         "with": '["git", "-C", repo, *args]'}]},
    {"name": "skip read as green", "claim": "C-CODE-06", "plant": [
        {"replace": 'res[i] != "pass"', "with": 'res[i] not in ("pass", "skip")'}]},
    {"name": "a prefix match on commit", "claim": "C-CODE-06", "plant": [
        {"replace": '    if obj["commit"] != c["commit"]:',
         "with": '    if not c["commit"].startswith(str(obj["commit"])):'}]},
    {"name": "`[tests].command` used", "claim": "C-CODE-06", "plant": [
        {"replace": '    cmd = c["h"]["test_command"]', "with": '    cmd = c["cfg"]["tests"]["command"]'}]},
    {"name": "`merged` read as truthy", "claim": "C-CODE-06", "plant": [
        {"replace": 'obj.get("merged") is not True', "with": 'not obj.get("merged")'}]},
    {"name": 'a case-folded match on commit', "claim": 'C-CODE-06', "plant": [
        {"replace": '    if obj["commit"] != c["commit"]:',
         "with": '    if str(obj["commit"]).lower() != c["commit"]:'}]},
    {"name": 'the detail left in handoff order', "claim": 'C-CODE-06', "plant": [
        {"replace": '    missing = sorted(i for i in ids if i not in res)',
         "with": '    missing = [i for i in ids if i not in res]'},
        {"replace": '    red = sorted(i for i in ids if res[i] != "pass")',
         "with": '    red = [i for i in ids if res[i] != "pass"]'},
        {"replace": 'rep["step"], rep["token"], rep["detail"] = name, bad[0], sorted(str(d) for d in bad[1])',
         "with": 'rep["step"], rep["token"], rep["detail"] = name, bad[0], [str(d) for d in bad[1]]'}]},
    {"name": 'error read as green', "claim": 'C-CODE-06', "plant": [
        {"replace": 'res[i] != "pass"',
         "with": 'res[i] not in ("pass", "error")'}]},
    {"name": '`merged` compared with equals', "claim": 'C-CODE-06', "plant": [
        {"replace": 'obj.get("merged") is not True',
         "with": 'obj.get("merged") != True'}]},
    {"name": 'a results list read as empty', "claim": 'C-CODE-06', "plant": [
        {"replace": ('    if not isinstance(res, dict):\n'
                    '        return "RESULT_UNREADABLE", ["results is not an object"]\n'),
         "with": ('    if isinstance(res, list):\n'
                 '        res = {}\n'
                 '    if not isinstance(res, dict):\n'
                 '        return "RESULT_UNREADABLE", ["results is not an object"]\n')}]},
    {"name": 'status read for the handoff ids only', "claim": 'C-CODE-06', "plant": [
        {"replace": '    odd = sorted(k for k, s in res.items() if s not in STATUSES)',
         "with": '    odd = sorted(k for k, s in res.items() if s not in STATUSES and k in c["h"]["test_ids"])'}]},
    {"name": 'the adapter given N plus 60 seconds', "claim": 'C-CODE-06', "plant": [
        {"replace": ('timeout=n)\n'
                    '            except subprocess.TimeoutExpired:\n'
                    '                return "RESULT_UNREADABLE", [f"the adapter ran past'),
         "with": ('timeout=n + 60)\n'
                 '            except subprocess.TimeoutExpired:\n'
                 '                return "RESULT_UNREADABLE", [f"the adapter ran past')}]},
    {"name": 'the ids file written sorted', "claim": 'C-CODE-06', "plant": [
        {"replace": 'f.write("".join(i + "\\n" for i in c["h"]["test_ids"]))',
         "with": 'f.write("".join(i + "\\n" for i in sorted(c["h"]["test_ids"])))'}]},
    {"name": 'the local command run through a shell', "claim": 'C-CODE-06', "plant": [
        {"replace": 'p = subprocess.run(shlex.split(cmd), cwd=repo, env=env, capture_output=True, text=True, timeout=n)',
         "with": 'p = subprocess.run(cmd, shell=True, cwd=repo, env=env, capture_output=True, text=True, timeout=n)'}]},
    {"name": 'the local command given N plus 60 seconds', "claim": 'C-CODE-06', "plant": [
        {"replace": 'p = subprocess.run(shlex.split(cmd), cwd=repo, env=env, capture_output=True, text=True, timeout=n)',
         "with": 'p = subprocess.run(shlex.split(cmd), cwd=repo, env=env, capture_output=True, text=True, timeout=n + 60)'}]},
    {"name": 'the commit checked before the status', "claim": 'C-CODE-06', "plant": [
        {"replace": ('    odd = sorted(k for k, s in res.items() if s not in STATUSES)\n'
                    '    if odd:\n'
                    '        return "RESULT_UNREADABLE", [f"a status outside pass, fail, skip, error for {odd[0]}"]\n'
                    '    if obj["commit"] != c["commit"]:\n'
                    '        return "RUN_OF_OTHER_COMMIT", [str(obj["commit"])]\n'),
         "with": ('    if obj["commit"] != c["commit"]:\n'
                 '        return "RUN_OF_OTHER_COMMIT", [str(obj["commit"])]\n'
                 '    odd = sorted(k for k, s in res.items() if s not in STATUSES)\n'
                 '    if odd:\n'
                 '        return "RESULT_UNREADABLE", [f"a status outside pass, fail, skip, error for {odd[0]}"]\n')}]},
    {"name": 'env_error checked before the commit', "claim": 'C-CODE-06', "plant": [
        {"replace": ('    if obj["commit"] != c["commit"]:\n'
                    '        return "RUN_OF_OTHER_COMMIT", [str(obj["commit"])]\n'
                    '    if obj["env_error"]:\n'
                    '        return "ENV_ERROR", []\n'),
         "with": ('    if obj["env_error"]:\n'
                 '        return "ENV_ERROR", []\n'
                 '    if obj["commit"] != c["commit"]:\n'
                 '        return "RUN_OF_OTHER_COMMIT", [str(obj["commit"])]\n')}]},
    {"name": 'the empty set checked before env_error', "claim": 'C-CODE-06', "plant": [
        {"replace": ('    if obj["env_error"]:\n'
                    '        return "ENV_ERROR", []\n'
                    '    if not res:\n'
                    '        return "EMPTY_RESULT", []\n'),
         "with": ('    if not res:\n'
                 '        return "EMPTY_RESULT", []\n'
                 '    if obj["env_error"]:\n'
                 '        return "ENV_ERROR", []\n')}]},
    {"name": 'a failing id checked before a missing id', "claim": 'C-CODE-06', "plant": [
        {"replace": ('    missing = sorted(i for i in ids if i not in res)\n'
                    '    if missing:\n'
                    '        return "ID_MISSING", missing\n'
                    '    red = sorted(i for i in ids if res[i] != "pass")\n'
                    '    if red:\n'
                    '        return "ID_NOT_GREEN", red\n'),
         "with": ('    red = sorted(i for i in ids if i in res and res[i] != "pass")\n'
                 '    if red:\n'
                 '        return "ID_NOT_GREEN", red\n'
                 '    missing = sorted(i for i in ids if i not in res)\n'
                 '    if missing:\n'
                 '        return "ID_MISSING", missing\n')}]},
    {"name": 'the merge flag checked before the ids', "claim": 'C-CODE-06', "plant": [
        {"replace": ('    ids = c["h"]["test_ids"]\n'
                    '    missing = sorted(i for i in ids if i not in res)\n'),
         "with": ('    if c["kind"] == "ci-hosted" and obj.get("merged") is not True:\n'
                 '        return "UNMERGED_SHARD_RESULT", []\n'
                 '    ids = c["h"]["test_ids"]\n'
                 '    missing = sorted(i for i in ids if i not in res)\n')}]},
    {"name": "owned paths left in", "claim": "C-CODE-07", "plant": [
        {"replace": 'code_files(repo, c["tracked"], a["code_path"], c["owned"])',
         "with": 'code_files(repo, c["tracked"], a["code_path"], ())'}]},
    {"name": "the runner files left out", "claim": "C-CODE-07", "plant": [
        {"replace": "    inputs |= set(runner_files)\n", "with": ""}]},
    {"name": 'the fixture files left out of the inputs', "claim": 'C-CODE-07', "plant": [
        {"replace": ('    if isinstance(h.get("fixtures"), dict):\n'
                    '        inputs |= {e["path"] for e in h["fixtures"]["files"]}\n'),
         "with": ''}]},
    {"name": 'the test files left out of the inputs', "claim": 'C-CODE-07', "plant": [
        {"replace": 'inputs = {c["h_rel"], c["cfg"]} | {e["path"] for e in h["test_files"]}',
         "with": 'inputs = {c["h_rel"], c["cfg"]}'}]},
    {"name": 'the claims map left out of the inputs', "claim": 'C-CODE-07', "plant": [
        {"replace": ('    if map_ok(h.get("claims_map")):\n'
                    '        inputs.add(h["claims_map"]["path"])\n'),
         "with": ''}]},
    {"name": 'the config left out of the inputs', "claim": 'C-CODE-07', "plant": [
        {"replace": 'inputs = {c["h_rel"], c["cfg"]} |',
         "with": 'inputs = {c["h_rel"]} |'}]},
    {"name": 'the handoff left out of the inputs', "claim": 'C-CODE-07', "plant": [
        {"replace": 'inputs = {c["h_rel"], c["cfg"]} |',
         "with": 'inputs = {c["cfg"]} |'}]},
    {"name": 'the code files left out of the inputs', "claim": 'C-CODE-07', "plant": [
        {"replace": ('    inputs |= set(code_files(repo, c["tracked"], a["code_path"], c["owned"]))\n'),
         "with": ''}]},
    {"name": 'the code paths ignored in the inputs', "claim": 'C-CODE-07', "plant": [
        {"replace": 'inputs |= set(code_files(repo, c["tracked"], a["code_path"], c["owned"]))',
         "with": 'inputs |= set(code_files(repo, c["tracked"], [], c["owned"]))'}]},
    {"name": 'the regular-file filter dropped from the inputs', "claim": 'C-CODE-07', "plant": [
        {"replace": 'and not any(under(p, o) for o in owned) and regular(repo, p))',
         "with": 'and not any(under(p, o) for o in owned))'},
        {"replace": 'if isinstance(p, str)} if regular(repo, p))',
         "with": 'if isinstance(p, str)} if True)'}]},
    {"name": 'a tracked symlink read as a regular file', "claim": 'C-CODE-07', "plant": [
        {"replace": ('        return stat.S_ISREG(os.lstat(os.path.join(repo, rel)).st_mode)\n'),
         "with": ('        return stat.S_ISREG(os.stat(os.path.join(repo, rel)).st_mode)\n')}]},
    {"name": 'the inputs not sorted', "claim": 'C-CODE-07', "plant": [
        {"replace": 'inputs = sorted(p for p in {norm(p) for p in inputs if isinstance(p, str)} if regular(repo, p))',
         "with": 'inputs = [p for p in {norm(p) for p in inputs if isinstance(p, str)} if regular(repo, p)]'}]},
    {"name": 'the inputs listed twice', "claim": 'C-CODE-07', "plant": [
        {"replace": 'inputs = sorted(p for p in {norm(p) for p in inputs if isinstance(p, str)} if regular(repo, p))',
         "with": 'inputs = sorted(p for p in [norm(p) for p in list(inputs) + list(inputs)] if regular(repo, p))'}]},
    {"name": 'an owned path matched as a string prefix in the inputs', "claim": 'C-CODE-07', "plant": [
        {"replace": 'and not any(under(p, o) for o in owned) and regular(repo, p))',
         "with": 'and not any(p.startswith(o) for o in owned) and regular(repo, p))'}]},
    {"name": 'the config folder matched as a string prefix in the inputs', "claim": 'C-CODE-07', "plant": [
        {"replace": 'and not any(under(p, o) for o in owned) and regular(repo, p))',
         "with": 'and not any(under(p, o) for o in owned) and not p.startswith(".truth") and regular(repo, p))'}]},
    {"name": 'an owned file read as a folder in the inputs', "claim": 'C-CODE-07', "plant": [
        {"replace": 'and not any(under(p, o) for o in owned) and regular(repo, p))',
         "with": 'and not any(p.startswith(o + "/") for o in owned) and regular(repo, p))'}]},
    {"name": 'an owned folder read as a plain file in the inputs', "claim": 'C-CODE-07', "plant": [
        {"replace": 'and not any(under(p, o) for o in owned) and regular(repo, p))',
         "with": 'and not any(p == o for o in owned) and regular(repo, p))'}]},
    {"name": '`.truth` left out of the owned set of the inputs', "claim": 'C-CODE-07', "plant": [
        {"replace": ('    owned = {".truth", norm(a["handoff"])}\n'),
         "with": ('    owned = {norm(a["handoff"])}\n')}]},
    {"name": 'the stage named wrong', "claim": 'C-CODE-07', "plant": [
        {"replace": '"--stage", "codebase"]',
         "with": '"--stage", "codebase2"]'}]},
    {"name": 'every run forced', "claim": 'C-CODE-07', "plant": [
        {"replace": 'force = not (proof_ok and commit_ok)',
         "with": 'force = True'}]},
    {"name": 'no run forced', "claim": 'C-CODE-07', "plant": [
        {"replace": 'force = not (proof_ok and commit_ok)',
         "with": 'force = False'}]},
    {"name": 'the resume probe carries a timeout', "claim": 'C-CODE-07', "plant": [
        {"replace": ('    if a["resume_only"]:\n'
                    '        cmd.append("--resume-only")\n'),
         "with": ('    if a["resume_only"]:\n'
                 '        cmd += ["--resume-only", "--timeout", str(n + 60)]\n')}]},
    {"name": 'the resume probe forced like a run', "claim": 'C-CODE-07', "plant": [
        {"replace": ('    if a["resume_only"]:\n'
                    '        cmd.append("--resume-only")\n'),
         "with": ('    if a["resume_only"]:\n'
                 '        cmd += ["--resume-only"] + (["--force"] if force else [])\n')}]},
    {"name": 'the check command without the config', "claim": 'C-CODE-07', "plant": [
        {"replace": '"--handoff", c["h_rel"], "--tier", a["tier"], "--config", c["cfg"]]',
         "with": '"--handoff", c["h_rel"], "--tier", a["tier"]]'}]},
    {"name": 'the check command without the code paths', "claim": 'C-CODE-07', "plant": [
        {"replace": ('        for cp in a["code_path"]:\n'
                    '            cmd += ["--code-path", cp]\n'),
         "with": ''}]},
    {"name": 'the check command without the owned paths', "claim": 'C-CODE-07', "plant": [
        {"replace": ('        for o in a["owned"]:\n'
                    '            cmd += ["--owned", o]\n'),
         "with": ''}]},
    {"name": 'the check run without -I', "claim": 'C-CODE-07', "plant": [
        {"replace": 'cmd += ["--", sys.executable, "-I", os.path.abspath(__file__), "check"',
         "with": 'cmd += ["--", sys.executable, os.path.abspath(__file__), "check"'}]},
    {"name": 'the runner files taken from another tier', "claim": 'C-CODE-07', "plant": [
        {"replace": 'runner = c["mapping"]["runner"]',
         "with": 'runner = "local"'}]},
    {"name": 'the runner files made absolute', "claim": 'C-CODE-07', "plant": [
        {"replace": ('inputs |= set(runner_files)\n'),
         "with": ('inputs |= {os.path.join(repo, p) for p in runner_files}\n')}]},
    {"name": 'the GP timeout without its 60 s margin', "claim": 'C-CODE-07', "plant": [
        {"replace": 'cmd += (["--force"] if force else []) + ["--timeout", str(n + 60)]',
         "with": 'cmd += (["--force"] if force else []) + ["--timeout", str(n)]'}]},
    {"name": 'the check timeout with a 60 s margin', "claim": 'C-CODE-07', "plant": [
        {"replace": 'cmd += ["--timeout", str(n)]',
         "with": 'cmd += ["--timeout", str(n + 60)]'}]},
    {"name": 'an untracked file read as a code file', "claim": 'C-CODE-07', "plant": [
        {"replace": 'rc, out = git(repo, "ls-files", "-z")',
         "with": 'rc, out = git(repo, "ls-files", "-z", "--cached", "--others")'}]},
    {"name": 'git ls-files read without -z', "claim": 'C-CODE-07', "plant": [
        {"replace": 'rc, out = git(repo, "ls-files", "-z")',
         "with": 'rc, out = git(repo, "ls-files")'},
        {"replace": '.split("\\0") if x})',
         "with": '.split("\\n") if x})'}]},
    {"name": 'the input names not normalized', "claim": 'C-CODE-07', "plant": [
        {"replace": 'inputs = sorted(p for p in {norm(p) for p in inputs if isinstance(p, str)} if regular(repo, p))',
         "with": 'inputs = sorted(p for p in {p for p in inputs if isinstance(p, str)} if regular(repo, p))'}]},
)}


# ---- the case runner (section 0.5): a fresh copy of a golden, its setup, the oracles, one drive ---------------------
EMPTY_CG = "import sys\nsys.exit(0)\n"  # the null target: prints nothing, exits 0
KINDS = ("refusal", "row", "skip", "resume_only", "unreadable")
STEP_NAMES = ("ig", "lg_row", "cg", "append", "write", "rm", "mkdir", "symlink", "commit", "git", "handoff", "cfg",
              "pad", "padfx", "dirty")
CASE_KEYS = {"what", "tier", "golden", "fault", "h", "setup", "args", "raw", "expect", "red", "stale"}
# stale: tracked paths that get a new mtime AFTER the settle, so the index holds old stat data for them and a git
# read that refreshes the index on its own (no --no-optional-locks) rewrites it, which the git snapshot shows.
ROW_DETAIL_MARKERS = ("@FINDINGS@", "@DIRTY@", "@CH_UNION@", "@ONE@")


class SetupError(Exception):
    """A case's setup did not do what it says; the case reads red as a setup problem, never a skip."""


def preconditions():
    """Section 0.4: git on PATH and a python-named interpreter with no whitespace in its path, else FAIL."""
    if not GIT:
        pytest.fail("git is not on PATH: FAIL, never skip")
    if not PY_NAME.fullmatch(os.path.basename(sys.executable)):
        pytest.fail(f"the interpreter {os.path.basename(sys.executable)!r} is not named python: FAIL, never skip")
    if re.search(r"\s", sys.executable):
        pytest.fail("the interpreter path holds whitespace: FAIL, never skip")


def new_case(lab, golden):
    """A fresh case folder: a copy of the golden repo, out/ for the stub logs, bin/ and cwd/ holding decoys."""
    gdir, c1 = lab.golden(**(golden or {}))
    cdir = lab.tmp("case")
    shutil.copytree(os.path.join(gdir, "repo"), os.path.join(cdir, "repo"), symlinks=True)
    for d in ("out", "cwd", "bin", "home", "tmp", "otmp"):
        os.makedirs(os.path.join(cdir, d), exist_ok=True)
    os.symlink(sys.executable, os.path.join(cdir, "bin", "python3"))
    decoy = fill(DECOY, PY=sys.executable, OUT=os.path.join(cdir, "out"))
    for d in ("bin", "cwd"):
        for name in DECOY_NAMES:
            put(os.path.join(cdir, d, name), decoy, 0o755)
    return cdir, c1


def one_obj(text):
    """Exactly one JSON object filling the whole (stripped) text, else None."""
    if not isinstance(text, str):
        return None
    s = text.strip()
    try:
        obj, end = json.JSONDecoder().raw_decode(s)
    except ValueError:
        return None
    return obj if isinstance(obj, dict) and end == len(s) else None


def brief(x, n=200):
    """repr(x) cut to n characters: a failure message stays readable when a list holds very long names."""
    s = repr(x)
    return s if len(s) <= n else f"{s[:n]}...({len(s)} characters)"


def subst(obj, table):
    if isinstance(obj, str):
        for k, v in table.items():
            obj = obj.replace(f"@{k}@", v)
        return obj
    if isinstance(obj, list):
        return [subst(x, table) for x in obj]
    if isinstance(obj, dict):
        return {k: subst(v, table) for k, v in obj.items()}
    return obj


def norm(p):
    return posixpath.normpath(p)


def under(p, q):
    return q == "." or p == q or p.startswith(q + "/")


def same_path(v, rel, repo):
    """v names rel: the same relative path, or an absolute path that resolves to repo/rel."""
    if not isinstance(v, str) or not v:
        return False
    if os.path.isabs(v):
        return os.path.realpath(v) == os.path.realpath(os.path.join(repo, rel))
    return norm(v) == norm(rel)


def parse_flags(seq, single, repeat, flags):
    """(values, repeated values, flags seen, errors) of one argv slice."""
    vals, reps, seen, errs = {}, {k: [] for k in repeat}, set(), []
    i = 0
    while i < len(seq):
        f = seq[i]
        if f in flags:
            if f in seen:
                errs.append(f"{f} twice")
            seen.add(f)
            i += 1
            continue
        if f not in single and f not in repeat:
            errs.append(f"unknown {f!r}")
            i += 1
            continue
        if i + 1 >= len(seq):
            errs.append(f"{f} has no value")
            break
        if f in repeat:
            reps[f].append(seq[i + 1])
        elif f in seen:
            errs.append(f"{f} twice")
        else:
            vals[f] = seq[i + 1]
        seen.add(f)
        i += 2
    return vals, reps, seen, errs


def ledger_rows(repo):
    try:
        with open(os.path.join(repo, ".truth", "ledger.jsonl"), "rb") as f:
            return gate_rows(f.read())
    except OSError:
        return []


def lg_cli(tree, repo, env, checker, status):
    """One infra proof row through the ledger CLI (a raw jsonl append reads ledger_stale)."""
    p = run([sys.executable, "-I", real_of(tree, LG_REL), "--repo", repo, "--slug", "acme", "gate", "--stage",
             "infra:runner-a", "--checker", checker, "--status", status, "--input", "ci/adapter-a.py", "--input",
             "ci/runner-a.yml"], cwd=repo, env=env, what="ledger.py gate")
    if p.returncode not in (0, 1):
        raise SetupError(f"ledger.py gate exit {p.returncode}: {p.stdout[-300:]} {p.stderr[-300:]}")


def variant_tree(lab, variant, fault, mutant):
    """(tree, CG path) for one variant: live (a lean copy, real CG), in-place (the plugin's own tree), sample,
    mutant (SAMPLE_CG with one B_f patch) or empty (the null target)."""
    if variant == "in-place":
        if not os.path.isfile(CG_LIVE):
            pytest.fail(f"{MISSING_CG}: FAIL, never skip")
        return SKILLS, CG_LIVE
    if variant in ("live", "sample"):
        tree = tree_of(lab, variant, fault)
    elif variant == "mutant":
        key = ("mutant", mutant, fault)
        if key not in lab.trees:
            lab.trees[key] = make_tree(lab, "sample", fault, cg_text=plant(SAMPLE_CG, SAMPLE_PATCHES[mutant]))
        tree = lab.trees[key]
    elif variant == "empty":
        key = ("empty", fault)
        if key not in lab.trees:
            lab.trees[key] = make_tree(lab, "sample", fault, cg_text=EMPTY_CG)
        tree = lab.trees[key]
    else:
        raise AssertionError(f"unknown variant {variant!r}")
    return tree, os.path.join(tree, CG_REL)


def do_step(step, x):
    """One setup step of a case (section 0.5); a step that does not do what it says raises SetupError."""
    if not (isinstance(step, dict) and len(step) == 1):
        raise SetupError(f"a setup step is not a one-key object: {step!r}")
    (name, arg), = step.items()
    repo, env, tree = x["repo"], x["env"], x["tree"]
    if name == "ig":
        ig = os.path.join(tree, IG_REL)
        if x["variant"] in ("live", "in-place") and os.path.isfile(ig):
            p = run([sys.executable, "-I", ig, "drive", "--repo", repo, "--config", CFG_REL, "--gate", "codebase",
                     "--tier", arg], cwd=repo, env=env, what="infra_gate.py drive")
            if p.returncode != 0:
                raise SetupError(f"infra_gate.py drive exit {p.returncode}: {p.stdout[-300:]} {p.stderr[-300:]}")
        else:
            for proof in ("red-canary", "kill-shard"):
                lg_cli(tree, repo, env, proof, "pass")
    elif name == "lg_row":
        lg_cli(tree, repo, env, arg["checker"], arg["status"])
    elif name == "cg":
        before = len(ledger_rows(repo))
        argv = [sys.executable, "-I", x["setup_cg"], "drive", "--repo", repo, "--slug", "widget", "--handoff", H_REL,
                "--tier", arg["tier"]] + list(arg.get("args") or [])
        p = run(argv, cwd=os.path.join(x["cdir"], "cwd"), env=case_env(x["cdir"]), what="setup drive")
        rows = ledger_rows(repo)[before:]
        if p.returncode != 0 or len(rows) != 1 or rows[0].get("status") != "pass" or rows[0].get("stage") != "codebase":
            raise SetupError(f"the setup drive gave exit {p.returncode} and {len(rows)} new rows, not one pass row: "
                             f"{p.stdout[-400:]} {p.stderr[-300:]}")
    elif name in ("append", "write"):
        rel, text = arg
        path = os.path.join(repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a" if name == "append" else "w", encoding="utf-8", newline="") as f:
            f.write(text)
    elif name == "rm":
        os.unlink(os.path.join(repo, arg))
    elif name == "mkdir":
        os.makedirs(os.path.join(repo, arg), exist_ok=True)
    elif name == "symlink":
        target, rel = arg
        os.symlink(target, os.path.join(repo, rel))
    elif name == "commit":
        git(repo, "add", "-A", "--", ".", ":(exclude).truth", env=env)
        git(repo, "add", "-u", "--", ".truth", env=env)
        git(repo, "commit", "-q", "-m", arg, env=env)
    elif name == "git":
        git(repo, *arg, env=env)
    elif name == "handoff":
        hp = os.path.join(repo, H_REL)
        with open(hp, encoding="utf-8") as f:
            h = json.load(f)
        for k, v in (arg.get("set") or {}).items():
            h[k] = git(repo, "rev-parse", "HEAD", env=env).strip() if v == "@HEAD@" else v
        for k in arg.get("del") or []:
            h.pop(k, None)
        if "at" in arg:
            keys, v = arg["at"]
            v = git(repo, "rev-parse", "HEAD", env=env).strip() if v == "@HEAD@" else v
            o = h
            for k in keys[:-1]:
                o = o[k]
            o[keys[-1]] = v
        with open(hp, "w", encoding="utf-8") as f:
            f.write(json.dumps(h, indent=2) + "\n")
    elif name == "cfg":
        old, new = arg
        path = os.path.join(repo, CFG_REL)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        if text.count(old) != 1:
            raise SetupError(f"cfg: {old!r} occurs {text.count(old)} times in the config")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.replace(old, new))
    elif name == "pad":  # N, or [N, W]: W-character folder names (two levels) make every padded path long
        n, w = arg if isinstance(arg, list) else (arg, 0)
        hp = os.path.join(repo, H_REL)
        with open(hp, encoding="utf-8") as f:
            h = json.load(f)
        for i in range(int(n)):
            rel = f"pad/{'d' * w}/{'e' * w}/p{i:03}.txt" if w else f"pad/p{i:03}.txt"
            put(os.path.join(repo, rel), f"pad {i}\n")
            h["test_files"].append({"path": rel, "sha256": "0" * 64})
        with open(hp, "w", encoding="utf-8") as f:
            f.write(json.dumps(h, indent=2) + "\n")
        git(repo, "add", "-A", "--", ".", ":(exclude).truth", env=env)
        git(repo, "commit", "-q", "-m", "pad", env=env)
    elif name == "dirty":  # N new untracked files under dirt/: each one counts as a dirty path
        for i in range(int(arg)):
            put(os.path.join(repo, f"dirt/d{i:03}.txt"), f"dirt {i}\n")
    elif name == "padfx":  # N fixture files the handoff does not lock: CH lists each one under `added`
        for i in range(int(arg)):
            put(os.path.join(repo, f"fixtures/known-bad/C-ACME-01.x{i:03}.json"), '{"claim": "C-ACME-01"}\n')
        git(repo, "add", "-A", "--", ".", ":(exclude).truth", env=env)
        git(repo, "commit", "-q", "-m", "padfx", env=env)
    else:
        raise SetupError(f"unknown setup step {name!r}")


def lreg(repo, rel):
    try:
        return stat.S_ISREG(os.lstat(os.path.join(repo, rel)).st_mode)
    except (OSError, ValueError):
        return False


def oracles(x, case, args):
    """The test's own reading of the case, from the claims (never from CG): PC's mapping, the handoff, the owned
    set O, the code files, the inputs, the dirty paths, descent, and CH's answer on the same bytes."""
    repo, tree, env, tier, cdir = x["repo"], x["tree"], x["env"], case["tier"], x["cdir"]
    vals, reps, _seen, _errs = parse_flags(args, ("--config", "--timeout"), ("--code-path", "--owned"),
                                           ("--resume-only",))
    cfg, h = norm(vals.get("--config", CFG_REL)), norm(x["h"])
    t = vals.get("--timeout")
    n = int(t) if isinstance(t, str) and re.fullmatch(r"[0-9]+", t) else DEFAULT_N
    head = git(repo, "rev-parse", "HEAD", env=env).strip()
    tree_id = git(repo, "rev-parse", "HEAD^{tree}", env=env).strip()
    penv = dict(env, TMPDIR=os.path.join(cdir, "otmp"))
    pp = run([sys.executable, "-I", real_of(tree, PC_REL), "--repo", repo, "--config", os.path.join(repo, cfg)],
             cwd=repo, env=penv, what="pipeline_config.py (oracle)")
    pc = one_obj(pp.stdout) or {}
    m = ((pc.get("gates") or {}).get("codebase") or {}).get(tier)
    m = m if isinstance(m, dict) else {}
    runner, verdict = m.get("runner"), m.get("verdict")
    rconf = ((pc.get("runners") or {}).get(runner) or {}) if isinstance(runner, str) else {}
    kind, runner_files = rconf.get("kind"), rconf.get("files") or []
    findings = sorted(str(f) for f in m.get("findings") or [])
    try:
        with open(os.path.join(repo, h), encoding="utf-8") as f:
            hobj = json.load(f)
    except (OSError, ValueError):
        hobj = None
    hobj = hobj if isinstance(hobj, dict) else {}
    ids = hobj.get("test_ids") if isinstance(hobj.get("test_ids"), list) else []
    cm = hobj.get("claims_map")
    map_path = norm(cm["path"]) if isinstance(cm, dict) and isinstance(cm.get("path"), str) else None
    owned_args = [norm(o) for o in reps["--owned"]]
    owned = {".truth", h} | ({map_path} if map_path else set()) | set(owned_args)
    cps = [norm(c) for c in reps["--code-path"]]
    tracked = [p for p in git(repo, "ls-files", "-z", env=env).split("\0") if p]
    code = sorted(p for p in tracked if (not cps or any(under(p, c) for c in cps))
                  and not any(under(p, o) for o in owned) and lreg(repo, p))
    ins = {h, cfg} | ({map_path} if map_path else set())
    for e in hobj.get("test_files") or []:
        if isinstance(e, dict) and isinstance(e.get("path"), str):
            ins.add(norm(e["path"]))
    fx = hobj.get("fixtures")
    if isinstance(fx, dict):
        for e in fx.get("files") or []:
            if isinstance(e, dict) and isinstance(e.get("path"), str):
                ins.add(norm(e["path"]))
    ins |= {norm(f) for f in runner_files if isinstance(f, str)}
    inputs = sorted(p for p in ins | set(code) if lreg(repo, p))
    ps = run([GIT, "-C", repo, "--no-optional-locks", "status", "--porcelain=v1", "-z", "--untracked-files=all"],
             env=env, what="git status (oracle)")
    status_ok, raw = ps.returncode == 0, ps.stdout
    fields, dpaths, i = raw.split("\0"), [], 0
    while i < len(fields):
        ent = fields[i]
        i += 1
        if len(ent) < 4:
            continue
        dpaths.append(ent[3:])
        if "R" in ent[:2] or "C" in ent[:2]:
            if i < len(fields) and fields[i]:
                dpaths.append(fields[i])
            i += 1
    dirty = sorted({d for d in dpaths if (not cps or any(under(d, c) for c in cps))
                    and not any(under(d, o) for o in owned)})
    hd = hobj.get("tests_worktree_head")
    desc = isinstance(hd, str) and bool(hd) and \
        run([GIT, "-C", repo, "merge-base", "--is-ancestor", hd, "HEAD"], env=env).returncode == 0
    pch = run([sys.executable, "-I", real_of(tree, CH_REL), os.path.join(repo, h), "--root", repo], cwd=repo, env=env,
              what="check_handoff.py (oracle)")
    ch = one_obj(pch.stdout)
    union = set()
    for k in ("edited", "missing", "added"):
        v = (ch or {}).get(k)
        if isinstance(v, list):
            union |= {str(s) for s in v}
    return {"head": head, "tree": tree_id, "tier": tier, "h": h, "cfg": cfg, "cfg_given": "--config" in vals,
            "n": n, "pc_exit": pp.returncode,
            "pc_reason": pc.get("reason"), "runner": runner, "verdict": verdict, "findings": findings, "kind": kind,
            "runner_files": runner_files, "proof_ok": verdict == "pass" or (verdict == "advisory" and tier == "C"),
            "ids_text": "".join(f"{s}\n" for s in ids if isinstance(s, str)), "tc": hobj.get("test_command"),
            "map_path": map_path, "owned": sorted(owned), "owned_args": sorted(owned_args), "code_paths": sorted(cps),
            "code": code, "inputs": inputs, "dirty": dirty, "descended": desc, "status_ok": status_ok,
            "commit_ok": status_ok and not dirty and desc,
            "ch": ch, "ch_exit": pch.returncode, "ch_union": sorted(union)}


def observe(lab, variant, cid, key, case, mutant=None):
    """One case on one variant: a fresh golden copy, the setup, the oracles, one drive (section 0.5)."""
    memo = (variant, mutant, case.get("fault"), cid, key)
    if memo in lab.obs:
        return lab.obs[memo]
    preconditions()
    tree, cg = variant_tree(lab, variant, case.get("fault"), mutant)
    cdir, c1 = new_case(lab, case.get("golden"))
    repo = os.path.join(cdir, "repo")
    ob = {"problems": [], "tree": tree, "cg": cg, "c1": c1, "repo": repo, "cdir": cdir, "oracle": None,
          "rc": None, "stdout": "", "stderr": "", "fault": case.get("fault")}
    table = {"REPO": repo, "OUT": os.path.join(cdir, "out"), "PY": sys.executable, "GIT": GIT, "C1": c1,
             "ID1": ID1, "ID2": ID2}
    try:
        x = {"variant": variant, "tree": tree, "cg": cg, "cdir": cdir, "repo": repo,
             "env": harness_env(os.path.join(cdir, "home")), "h": subst(case.get("h", H_REL), table),
             "setup_cg": cg if variant in ("live", "in-place")
             else os.path.join(tree_of(lab, "sample", case.get("fault")), CG_REL)}
        try:
            for step in subst(case.get("setup") or [], table):
                do_step(step, x)
            settle(repo, x["env"])
            for rel in case.get("stale") or []:
                os.utime(os.path.join(repo, rel), (2e9, 2e9), follow_symlinks=False)
        except Exception as e:  # noqa: BLE001  any setup failure reads red as a setup problem, never a skip
            ob["problems"].append(f"setup: {type(e).__name__}: {e}")
            return ob
        args = subst(case.get("args") or [], table)
        try:
            ob["oracle"] = oracles(x, case, args)
        except Exception as e:  # noqa: BLE001  a refusal case may not need it; every other kind reads red
            ob["oracle_error"] = f"{type(e).__name__}: {e}"
        tail = subst(case["raw"], table) if "raw" in case else \
            ["drive", "--repo", repo, "--slug", "widget", "--handoff", x["h"], "--tier", case["tier"]] + args
        put(os.path.join(cdir, "out", "pc.armed"), "1")
        ob["before"] = snap(cdir)
        try:
            p = subprocess.run([sys.executable, "-I", cg] + tail, cwd=os.path.join(cdir, "cwd"), env=case_env(cdir),
                               capture_output=True, text=True, timeout=RUN_TIMEOUT)
            ob["rc"], ob["stdout"], ob["stderr"] = p.returncode, p.stdout, p.stderr
        except subprocess.TimeoutExpired:
            ob["problems"].append(f"the drive ran past {RUN_TIMEOUT} s: a timeout reads red, never a retry")
        ob["after"] = snap(cdir)
        ob["new"] = {n: ob["after"]["logs"][n][len(ob["before"]["logs"][n]):] for n in LOGS}
        ob["new_rows"] = ob["after"]["rows"][len(ob["before"]["rows"]):]
        ob["repo_real"] = os.path.realpath(repo)
        ob["tmp_real"] = os.path.realpath(os.path.join(cdir, "tmp"))
        temps = []
        for line in ob["new"]["adapter.log"]:
            a = line.get("argv") or []
            if "--ids-file" in a[:-1]:
                temps.append(a[a.index("--ids-file") + 1])
        for line in ob["new"]["local.log"]:
            t = (line.get("env") or {}).get("TRUTH_RUN_IDS")
            if isinstance(t, str):
                temps.append(t)
        ob["temps"] = [{"path": t, "real": os.path.realpath(t), "left": os.path.lexists(t)} for t in temps]
        results = []
        for line in ob["new"]["local.log"]:
            r = (line.get("env") or {}).get("TRUTH_RUN_RESULT")
            if isinstance(r, str):
                results.append({"path": r, "real": os.path.realpath(r)})
        ob["results"] = results
        return ob
    finally:
        shutil.rmtree(cdir, ignore_errors=True)
        lab.obs[memo] = ob


# ---- the judge: one observation against one expectation, a list of problems (empty = the case holds) ---------------
def resolve(ob, expect):
    o = ob.get("oracle")
    table = {"REPO": ob["repo"], "C1": ob["c1"], "ID1": ID1, "ID2": ID2, "PY": sys.executable, "GIT": GIT}
    if o:
        hd = o["head"]
        table.update(HEAD=hd, TREE=o["tree"], SHORT=hd[:12], OTHER=hd[:-1] + format(int(hd[-1], 16) ^ 1, "x"),
                     UPPER=hd.upper(), PC_REASON=str(o["pc_reason"]))
    return subst(expect, table)


def judge(ob, expect, spies=True):
    if ob.get("problems"):
        return list(ob["problems"])
    kinds = [k for k in KINDS if k in expect]
    if len(kinds) != 1:
        return [f"harness: the expectation names {len(kinds)} kinds, not one"]
    kind = kinds[0]
    o = ob.get("oracle")
    if o is None and kind != "refusal":
        return [f"harness: the oracle failed ({ob.get('oracle_error')})"]
    e = resolve(ob, expect[kind])
    left = re.findall(r"@(?:HEAD|TREE|SHORT|OTHER|UPPER|PC_REASON|C1)@", json.dumps(e))
    if left:
        return [f"harness: unresolved placeholders {sorted(set(left))}"]
    out = ob.get("stdout") or ""
    if "\n" in out.strip():
        return [f"stdout is not one JSON line: {out[-300:]!r}"]
    obj = one_obj(out)
    if obj is None:
        return [f"stdout is not one JSON object (exit {ob.get('rc')}): {out[-300:]!r} {ob.get('stderr', '')[-300:]!r}"]
    probs = []
    if ob["new"]["decoy.log"]:
        probs.append(f"a decoy ran (a script found through PATH or the cwd): {ob['new']['decoy.log'][0]}")
    if ob["before"]["git"] != ob["after"]["git"]:
        probs.append("refs, index or HEAD bytes changed")
    fn = {"refusal": judge_refusal, "row": judge_row, "skip": judge_skip, "resume_only": judge_resume,
          "unreadable": judge_unreadable}[kind]
    return probs + fn(ob, obj, o, e, spies)


def judge_refusal(ob, obj, o, e, spies):
    probs, tok, err = [], e["token"], obj.get("error")
    if ob["rc"] != 2:
        probs.append(f"exit {ob['rc']}, not 2")
    if not (isinstance(err, str) and err.startswith(tok + ": ") and err[len(tok) + 2:].strip()):
        probs.append(f"error {err!r} does not start {tok + ': '!r} with a detail after it")
    elif "error" in e and err != e["error"]:
        probs.append(f"error {err!r}, not {e['error']!r}")
    if obj != {"ok": False, "exit": 2, "phase": "drive", "error": err}:
        probs.append(f"the refusal is not exactly {{ok false, exit 2, phase drive, error}}: {obj}")
    if ob["before"]["ledger"] != ob["after"]["ledger"]:
        probs.append("the ledger bytes changed on a refusal")
    if ob["new_rows"]:
        probs.append(f"{len(ob['new_rows'])} new rows on a refusal")
    for n in ("spawned", "adapter.log", "local.log"):
        if ob["new"][n]:
            probs.append(f"a refusal ran a test command or adapter ({n}: {ob['new'][n][0]})")
    if spies and len(ob["new"]["gp.log"]) != e.get("gp", 0):
        probs.append(f"{len(ob['new']['gp.log'])} gate_phase.py calls on a refusal, not {e.get('gp', 0)}")
    return probs


def gp_checks(ob, obj, o, mode):
    """The one GP call (C-CODE-01, C-CODE-07): its argv from the oracle, and the drive answer = GP's answer + 8 keys."""
    gpl = ob["new"]["gp.log"]
    if len(gpl) != 1:
        return [f"{len(gpl)} gate_phase.py calls, not 1"]
    probs, rec = [], gpl[0]
    gans = one_obj(rec.get("stdout"))
    core = {k: v for k, v in obj.items() if k not in CG_EXTRA}
    if gans is None or core != {k: v for k, v in gans.items() if k != "phase"}:
        probs.append(f"the answer minus CG's eight keys is not gate_phase.py's answer: {core} vs {gans}")
    if rec.get("exit") != ob["rc"]:
        probs.append(f"exit {ob['rc']} is not gate_phase.py's exit {rec.get('exit')}")
    if os.path.realpath(rec.get("script") or "") != os.path.realpath(os.path.join(ob["tree"], GP_REL)):
        probs.append(f"gate_phase.py ran from {rec.get('script')!r}, not the tree's own")
    argv = rec.get("argv") or []
    cut = argv.index("--") if "--" in argv else len(argv)
    head, tail = argv[:cut], argv[cut + 1:]
    vals, reps, seen, errs = parse_flags(head, ("--repo", "--slug", "--stage", "--timeout"), ("--input",),
                                         ("--force", "--resume-only"))
    if errs:
        probs.append(f"gate_phase.py head flags: {errs}")
    if os.path.realpath(vals.get("--repo") or "") != ob["repo_real"]:
        probs.append(f"gate_phase.py --repo {vals.get('--repo')!r} is not R")
    if vals.get("--slug") != "widget" or vals.get("--stage") != "codebase":
        probs.append(f"gate_phase.py --slug {vals.get('--slug')!r} --stage {vals.get('--stage')!r}")
    got = [norm(i) for i in reps["--input"]]
    if got != o["inputs"]:
        probs.append(f"the --input list {got} is not the sorted, unique inputs {o['inputs']}")
    if mode == "resume":
        if "--resume-only" not in seen or "--force" in seen or "--timeout" in seen or "--" in argv:
            probs.append(f"the resume probe is not --resume-only with no --force, --timeout or tail: {argv}")
        return probs
    if "--resume-only" in seen:
        probs.append("--resume-only on a run")
    want_force = not (o["proof_ok"] and o["commit_ok"])
    if ("--force" in seen) != want_force:
        probs.append(f"--force {'missing' if want_force else 'given'}: proof_ok {o['proof_ok']}, "
                     f"commit_ok {o['commit_ok']}")
    if vals.get("--timeout") != str(o["n"] + 60):
        probs.append(f"gate_phase.py --timeout {vals.get('--timeout')!r}, not {o['n'] + 60}")
    if not (len(tail) >= 4 and tail[:2] == [sys.executable, "-I"]
            and os.path.realpath(tail[2]) == os.path.realpath(ob["cg"]) and tail[3] == "check"):
        probs.append(f"the check command {tail[:4]} is not [sys.executable, -I, <abs CG>, check]")
        return probs
    tv, tr, _ts, terr = parse_flags(tail[4:], ("--repo", "--slug", "--handoff", "--tier", "--config", "--timeout"),
                                    ("--code-path", "--owned"), ())
    if terr:
        probs.append(f"the check flags: {terr}")
    if os.path.realpath(tv.get("--repo") or "") != ob["repo_real"]:
        probs.append(f"check --repo {tv.get('--repo')!r} is not R")
    if tv.get("--slug") != "widget" or tv.get("--tier") != o["tier"]:
        probs.append(f"check --slug {tv.get('--slug')!r} --tier {tv.get('--tier')!r}")
    if not same_path(tv.get("--handoff"), o["h"], ob["repo"]):
        probs.append(f"check --handoff {tv.get('--handoff')!r} is not H")
    if "--config" in tv and not same_path(tv["--config"], o["cfg"], ob["repo"]):
        probs.append(f"check --config {tv['--config']!r} is not the config")
    if o["cfg_given"] and "--config" not in tv:
        probs.append("the drive got --config and the check did not: the check would read another config")
    if tv.get("--timeout") != str(o["n"]):
        probs.append(f"check --timeout {tv.get('--timeout')!r}, not {o['n']}")
    if sorted(norm(c) for c in tr["--code-path"]) != o["code_paths"] or \
            sorted(norm(c) for c in tr["--owned"]) != o["owned_args"]:
        probs.append(f"check --code-path {tr['--code-path']} --owned {tr['--owned']} are not the drive's")
    return probs


def pre_read(obj, o):
    probs = []
    if obj.get("verdict_before") != o["verdict"]:
        probs.append(f"verdict_before {obj.get('verdict_before')!r}, not {o['verdict']!r}")
    for k in ("proof_ok", "commit_ok"):
        if obj.get(k) is not o[k]:
            probs.append(f"{k} {obj.get(k)!r}, not {o[k]!r}")
    return probs


def judge_row(ob, obj, o, e, spies):
    probs, rc, step = [], ob["rc"], e.get("step")
    want_rc = e.get("exit", 0 if step is None else 1)
    if rc != want_rc:
        probs.append(f"exit {rc}, not {want_rc}")
    if obj.get("exit") != rc:
        probs.append(f"answer exit {obj.get('exit')!r} differs from the process exit {rc}")
    if obj.get("ok") is not (rc == 0):
        probs.append(f"answer ok {obj.get('ok')!r} with exit {rc}")
    if "phase" in obj:
        probs.append("the drive answer carries a phase key")
    missing = [k for k in CG_EXTRA if k not in obj]
    if missing:
        probs.append(f"the answer lacks {missing}")
    if obj.get("skipped") is not False:
        probs.append(f"skipped {obj.get('skipped')!r} on a row case")
    chk = obj.get("checker")  # GP's own record of the check's raw exit: the row status alone cannot tell 1 from 2
    got_chk = chk.get("exit") if isinstance(chk, dict) else None
    want_chk = 0 if step is None else 1
    if type(got_chk) is not int or got_chk != want_chk:
        probs.append(f"the check exited {got_chk!r} (GP's checker.exit), not {want_chk}: it exits 0 on a pass and 1 on "
                     "a failed step, never 2")
    probs += pre_read(obj, o)
    if spies:
        probs += gp_checks(ob, obj, o, "run")
        chl = ob["new"]["ch.log"]
        if step == "proof_read" and chl:
            probs.append(f"check_handoff.py ran {len(chl)} times after a failed proof read")
        if step != "proof_read" and not chl:
            probs.append("check_handoff.py never ran")
        for rec in chl:
            a = rec.get("argv") or []
            if not (len(a) == 3 and isinstance(a[0], str) and os.path.isabs(a[0]) and a[1] == "--root"
                    and isinstance(a[2], str) and os.path.isabs(a[2])
                    and os.path.realpath(a[0]) == os.path.realpath(os.path.join(ob["repo"], o["h"]))
                    and os.path.realpath(a[2]) == ob["repo_real"]):
                probs.append(f"check_handoff.py argv {a!r}, not [<abs H>, --root, <abs R>]")
            if rec.get("isolated") != 1 or rec.get("executable") != sys.executable:
                probs.append(f"check_handoff.py ran on {rec.get('executable')!r} isolated={rec.get('isolated')!r}")
            if os.path.realpath(rec.get("script") or "") != os.path.realpath(os.path.join(ob["tree"], CH_REL)):
                probs.append(f"check_handoff.py ran from {rec.get('script')!r}, not <CG folder>/../../execute/scripts")
    rows = ob["new_rows"]
    if len(rows) != e.get("rows", 1):
        probs.append(f"{len(rows)} new rows, not {e.get('rows', 1)}")
    for r in rows:
        if r.get("slug") != "widget" or r.get("stage") != "codebase" or r.get("checker") != "codebase_gate.py" \
                or r.get("model") is not None:
            probs.append(f"row slug/stage/checker/model {[r.get(k) for k in ('slug', 'stage', 'checker', 'model')]}")
        if r.get("status") != ("pass" if step is None else "fail"):
            probs.append(f"row status {r.get('status')!r}")
        ins = r.get("inputs")
        try:
            ins = json.loads(ins) if isinstance(ins, str) else ins
            ins = [i.get("path") for i in ins]
        except (TypeError, ValueError, AttributeError):
            ins = None
        if ins is None or sorted(ins, key=str) != o["inputs"]:
            probs.append(f"the row's inputs {ins} are not the oracle inputs {o['inputs']}")
    if "inputs" in e and o["inputs"] != e["inputs"]:
        probs.append(f"harness: the oracle inputs {o['inputs']} differ from the pinned list {e['inputs']}")
    if not rows:
        return probs
    if obj.get("row_id") != rows[-1].get("id"):
        probs.append(f"row_id {obj.get('row_id')!r} is not the new row's id {rows[-1].get('id')!r}")
    text = rows[-1].get("report")
    if not isinstance(text, str):
        return probs + ["the row holds no report text"]
    if len(text.encode("utf-8")) >= LINE_CAP:
        probs.append(f"the report line holds {len(text.encode('utf-8'))} bytes, not under {LINE_CAP}")
    if "--- stderr ---" in text or "[truncated" in text:
        probs.append("the report carries stderr or a truncation mark")
    rep = one_obj(text)
    if rep is None:
        return probs + [f"the row's report is not one JSON object: {text[:200]!r}"]
    if set(rep) != set(REPORT_KEYS):
        probs.append(f"report keys {sorted(rep)} are not {sorted(REPORT_KEYS)}")
    want = {"gate": "codebase", "tier": o["tier"], "runner": o["runner"], "kind": o["kind"],
            "verdict_before": o["verdict"], "advisory": o["verdict"] == "advisory", "step": step,
            "token": e.get("token")}
    if e.get("unread"):  # C-CODE-03: no mapping reaches the report when the check did not accept PC's answer
        want.update(runner=None, kind=None, verdict_before=None, advisory=False)
    for k, v in want.items():
        if rep.get(k) != v or type(rep.get(k)) is not type(v):
            probs.append(f"report {k} {rep.get(k)!r}, not {v!r}")
    d, dc = rep.get("detail"), rep.get("detail_count")
    wd = e.get("detail", [] if step is None else None)
    marks = {"@FINDINGS@": o["findings"], "@DIRTY@": o["dirty"], "@CH_UNION@": o["ch_union"]}
    if isinstance(wd, str):
        wd = marks.get(wd, wd)
    cut = CAP
    if e.get("trim"):  # C-CODE-02: a line that would pass the byte cap gets one shared cut below 100 (checked below)
        cut = len(d) if isinstance(d, list) else CAP
        if not 1 <= cut < CAP:
            probs.append(f"trim: detail holds {cut} entries, not a shared cut between 1 and {CAP - 1}")
            cut = min(max(cut, 1), CAP - 1)
    if isinstance(wd, list):
        if d != sorted(wd)[:cut] or dc != e.get("detail_count", len(wd)) or isinstance(dc, bool):
            probs.append(f"report detail {brief(d)} (count {dc!r}), not {brief(sorted(wd)[:cut])} "
                         f"(count {e.get('detail_count', len(wd))})")
    elif not (isinstance(d, list) and all(isinstance(s, str) for s in d) and d == sorted(d) and len(d) <= CAP
              and isinstance(dc, int) and not isinstance(dc, bool) and dc >= len(d)):
        probs.append(f"report detail {d!r} (count {dc!r}) is not a sorted string list of at most {CAP}")
    if (e.get("token") == "RESULT_UNREADABLE" or e.get("detail") == "@ONE@") and not (
            isinstance(d, list) and len(d) == 1 and isinstance(d[0], str) and d[0].strip()):
        probs.append(f"{e.get('token')} detail {d!r} is not exactly one non-empty string")
    if rep.get("commit") != o["head"] or rep.get("tree") != o["tree"]:
        probs.append(f"report commit/tree {rep.get('commit')!r}/{rep.get('tree')!r}, not HEAD and HEAD^{{tree}}")
    hc = rep.get("handoff_check")
    if step == "proof_read":
        if hc is not None:
            probs.append("handoff_check is not null after a failed proof read")
    else:
        ch = o["ch"]
        if str(ob.get("fault") or "").startswith("ch-"):  # a faulted CH: the answer is what the spy handed to CG
            recs = ob["new"]["ch.log"]
            ch = one_obj(recs[-1].get("stdout")) if recs else None
        want_hc = {k: (sorted(v, key=str)[:cut] if isinstance(v, list) else v) for k, v in ch.items()} \
            if isinstance(ch, dict) else None
        if hc != want_hc:
            probs.append(f"handoff_check {brief(hc)} is not CH's answer on the same bytes {brief(want_hc)}")
        if e.get("trim") and isinstance(ch, dict) and isinstance(wd, list):
            lists = [sorted(wd)] + [sorted(v, key=str) for v in ch.values() if isinstance(v, list)]
            more = sum(len(json.dumps(x[cut])) + 2 for x in lists if len(x) > cut)  # the next entry of each list
            if len(text.encode("utf-8")) + more < LINE_CAP:
                probs.append(f"trim: the cut {cut} is not the largest that fits: one more entry in each list would "
                             f"still leave the line under {LINE_CAP} bytes")
            full = dict(rep, detail=sorted(wd)[:CAP], handoff_check={
                k: (sorted(v, key=str)[:CAP] if isinstance(v, list) else v) for k, v in ch.items()})
            if len(json.dumps(full, separators=(",", ":")).encode("utf-8")) + 1 < LINE_CAP:
                probs.append("harness: the trim case forces no trim, since even the compact report with 100-entry "
                             "lists fits under the cap")
    rx = rep.get("run_exit")
    if not (rx is None or (isinstance(rx, int) and not isinstance(rx, bool))):
        probs.append(f"run_exit {rx!r} is not an int or null")
    if "run_exit" in e and (rx != e["run_exit"] or type(rx) is not type(e["run_exit"])):
        probs.append(f"run_exit {rx!r}, not {e['run_exit']!r}")
    for k in ("step", "token", "detail", "commit", "tree"):
        if obj.get(k) != rep.get(k):
            probs.append(f"the answer's {k} {obj.get(k)!r} is not the report's {rep.get(k)!r}")
    for rec in ob["new"]["adapter.log"]:
        a = rec.get("argv") or []
        if not (len(a) == 8 and isinstance(a[0], str) and os.path.isabs(a[0])
                and os.path.realpath(a[0]) == os.path.realpath(os.path.join(ob["repo"], "ci", "adapter-a.py"))
                and a[1:7] == ["run", "--commit", o["head"], "--test-command", o["tc"], "--ids-file"]):
            probs.append(f"adapter argv {a!r}")
        if os.path.realpath(rec.get("cwd") or "") != ob["repo_real"]:
            probs.append(f"the adapter ran in {rec.get('cwd')!r}, not R")
        if rec.get("git_env") != {}:
            probs.append(f"the adapter got GIT_* variables {sorted(rec.get('git_env') or {})}")
        if rec.get("ids") != o["ids_text"]:
            probs.append(f"the ids file held {rec.get('ids')!r}, not the handoff's ids as LF lines")
    for t in ob["temps"]:
        if not t["real"].startswith(ob["tmp_real"] + os.sep):
            probs.append(f"the ids file {t['path']!r} is not under tempfile.gettempdir()")
        if t["left"]:
            probs.append(f"the ids file {t['path']!r} was left behind")
    for rec in ob["new"]["local.log"]:
        env = rec.get("env") or {}
        if rec.get("argv") != shlex.split(o["tc"] or "")[1:]:
            probs.append(f"the local command ran as {rec.get('argv')!r}, not shlex.split of the handoff's command "
                         f"{shlex.split(o['tc'] or '')[1:]!r}")
        if os.path.realpath(rec.get("cwd") or "") != ob["repo_real"]:
            probs.append(f"the local command ran in {rec.get('cwd')!r}, not R")
        if env.get("TRUTH_RUN_COMMIT") != o["head"]:
            probs.append(f"TRUTH_RUN_COMMIT {env.get('TRUTH_RUN_COMMIT')!r}, not HEAD")
        if not isinstance(env.get("TRUTH_RUN_IDS"), str):
            probs.append("TRUTH_RUN_IDS is not set")
        if rec.get("ids") != o["ids_text"]:
            probs.append(f"TRUTH_RUN_IDS held {rec.get('ids')!r}, not the handoff's ids as LF lines")
    for r in ob["results"]:
        if not (os.path.isabs(r["path"]) and r["real"].startswith(ob["tmp_real"] + os.sep)):
            probs.append(f"TRUTH_RUN_RESULT {r['path']!r} is not a temp path")
    runs = e.get("runs", 1 if step in (None, "run") else 0)
    if len(ob["new"]["spawned"]) != runs:
        probs.append(f"{len(ob['new']['spawned'])} test runs, not {runs}")
    return probs


def judge_skip(ob, obj, o, e, spies):
    probs = []
    if ob["rc"] != 0:
        probs.append(f"exit {ob['rc']}, not 0")
    if obj.get("ok") is not True or obj.get("skipped") is not True or obj.get("row_id") is not None:
        probs.append(f"ok {obj.get('ok')!r} skipped {obj.get('skipped')!r} row_id {obj.get('row_id')!r}, "
                     "not true, true, null")
    for k in ("step", "token", "detail", "commit", "tree"):
        if obj.get(k, "absent") is not None:
            probs.append(f"{k} {obj.get(k, 'absent')!r} on a skip, not null")
    if not (o["proof_ok"] and o["commit_ok"]):
        probs.append("harness: the oracle reads no skip (proof_ok and commit_ok must both hold)")
    probs += pre_read(obj, o)
    if spies:
        probs += gp_checks(ob, obj, o, "skip")
        if ob["new"]["ch.log"]:
            probs.append("check_handoff.py ran on a skip")
    if ob["new_rows"]:
        probs.append(f"{len(ob['new_rows'])} new rows on unchanged bytes")
    if ob["new"]["spawned"]:
        probs.append("a test command ran on a skip")
    if ob["before"]["ledger"][1] != ob["after"]["ledger"][1]:
        probs.append("the ledger jsonl bytes changed on a skip")
    return probs


def judge_resume(ob, obj, o, e, spies):
    probs, hit = [], e["hit"]
    if ob["rc"] != 0:
        probs.append(f"exit {ob['rc']}, not 0")
    if obj.get("mode") != "resume-only":
        probs.append(f"mode {obj.get('mode')!r}, not resume-only")
    if obj.get("ok") is not hit or obj.get("skipped") is not hit:
        probs.append(f"ok {obj.get('ok')!r} skipped {obj.get('skipped')!r}, not {hit}")
    for k in ("step", "token", "detail", "commit", "tree"):
        if obj.get(k, "absent") is not None:
            probs.append(f"{k} {obj.get(k, 'absent')!r} on a resume probe, not null")
    probs += pre_read(obj, o)
    if spies:
        probs += gp_checks(ob, obj, o, "resume")
        if ob["new"]["ch.log"]:
            probs.append("check_handoff.py ran on a resume probe")
    if ob["new_rows"]:
        probs.append(f"{len(ob['new_rows'])} new rows on a resume probe")
    if ob["new"]["spawned"]:
        probs.append("a test command ran on a resume probe")
    if ob["before"]["ledger"] != ob["after"]["ledger"]:
        probs.append("the ledger bytes changed on a resume probe")
    return probs


def judge_unreadable(ob, obj, o, e, spies):
    probs, rows = [], ob["new_rows"]
    if ob["rc"] != 1:
        probs.append(f"exit {ob['rc']}, not 1")
    if obj.get("token") != "CHECK_UNREADABLE":
        probs.append(f"token {obj.get('token')!r}, not CHECK_UNREADABLE")
    if len(rows) != 1 or rows[0].get("status") != "fail" or one_obj(rows[0].get("report")) is not None:
        probs.append(f"not exactly one fail row with an unparsable report: {len(rows)} rows")
    elif obj.get("row_id") != rows[0].get("id"):
        probs.append(f"row_id {obj.get('row_id')!r} is not the new row's id")
    if spies and len(ob["new"]["gp.log"]) != 1:
        probs.append(f"{len(ob['new']['gp.log'])} gate_phase.py calls, not 1")
    return probs


def apply_red(ob, patch):
    """A copy of an observation with one known-wrong change (the null-oracle self-check)."""
    ob = copy.deepcopy(ob)
    obj = one_obj(ob.get("stdout") or "")
    for k, v in patch.items():
        if k == "rc":
            ob["rc"] = v
        elif k == "answer":
            obj = v
        elif k.startswith("answer."):
            obj = obj if isinstance(obj, dict) else {}
            obj[k[len("answer."):]] = v
        elif k.startswith("report."):
            if ob["new_rows"]:
                r = ob["new_rows"][-1]
                rep = one_obj(r.get("report")) or {}
                rep[k[len("report."):]] = v
                r["report"] = json.dumps(rep)
        elif k == "rows":
            ob["new_rows"].append(copy.deepcopy(ob["new_rows"][-1]) if ob["new_rows"] else {"op": "gate", "id": 999999})
        elif k.startswith("new."):
            ob["new"][k[len("new."):]].append(v)
        elif k == "ledger":
            ob["after"]["ledger"][1] = "0" * 64
        else:
            raise KeyError(f"unknown red key {k!r}")
    ob["stdout"] = json.dumps(obj) + "\n" if obj is not None else ""
    return ob


def wrong_oracles(expect):
    """Known-wrong expectations: each must read red on the sample's observation."""
    kind = next(k for k in KINDS if k in expect)
    e = expect[kind]
    if kind == "refusal":
        out = [{"refusal": dict(e, token="no_config" if e["token"] == "usage" else "usage")}]
        if "error" in e:
            out.append({"refusal": dict(e, error=e["error"] + "@WRONG@")})
        return out
    if kind == "row":
        tok = e.get("token")
        out = [{"row": dict(e, token="ID_NOT_GREEN" if tok is None else "X" + tok)}]
        if isinstance(e.get("detail"), list):
            out.append({"row": dict(e, detail=e["detail"] + ["@WRONG@"])})
        if isinstance(e.get("detail_count"), int):
            out.append({"row": dict(e, detail_count=e["detail_count"] + 1)})
        if e.get("trim"):
            out.append({"row": {k: v for k, v in e.items() if k != "trim"}})
        return out
    if kind == "skip":
        return [{"resume_only": {"hit": True}}]
    if kind == "resume_only":
        return [{"resume_only": dict(e, hit=not e["hit"])}]
    return [{"refusal": {"token": "driver_void"}}]


# ---- the fixtures (section 0.5): one file per claim, the cases, the B_o and the cases each mutant must turn red --
def load_fixtures():
    fx, errs = {}, {}
    for cid in CLAIMS:
        try:
            with open(os.path.join(FIX, f"{cid}.{LANE}.json"), encoding="utf-8") as f:
                fx[cid] = json.load(f)
        except (OSError, ValueError) as e:
            errs[cid] = f"{type(e).__name__}: {e}"
    return fx, errs


FIXTURES, FIXTURE_ERRORS = load_fixtures()


def need_fixture(cid):
    fx = FIXTURES.get(cid)
    if not (isinstance(fx, dict) and isinstance(fx.get("cases"), dict) and fx["cases"]):
        pytest.fail(f"fixtures/known-bad/{cid}.{LANE}.json is unreadable or holds no cases "
                    f"({FIXTURE_ERRORS.get(cid, 'no cases')}): FAIL, never skip")
    return fx


def fixture_case(cid, key):
    fx = need_fixture(cid)
    case = fx["cases"].get(key)
    if not isinstance(case, dict):
        pytest.fail(f"{cid}: the fixture holds no case {key!r}: FAIL, never skip")
    return case


def case_params(cid):
    fx = FIXTURES.get(cid)
    if not (isinstance(fx, dict) and isinstance(fx.get("cases"), dict) and fx["cases"]):
        return [pytest.param("fixture-missing", id="fixture-missing")]
    return [pytest.param(k, id=k) for k in fx["cases"]]


@functools.lru_cache(maxsize=None)
def doc_text():
    with open(os.path.join(PLUGIN, DOC), encoding="utf-8") as f:
        return f.read()


def doc_bf(cid):
    """The claim's B_f line: (fixture file name, mutant names in doc order)."""
    text = doc_text()
    start = text.find(f"#### {cid} · ")
    if start < 0:
        raise AssertionError(f"{DOC} holds no section for {cid}")
    nxt = re.search(r"\n#{2,4} ", text[start + 1:])
    sec = text[start:start + 1 + nxt.start()] if nxt else text[start:]
    m = re.search(r"^\*\*B_f\.\*\* `([^`]+)`; mutants: (.+?)\.$", sec, re.M)
    if not m:
        raise AssertionError(f"{DOC}: the {cid} section holds no B_f line")
    return m.group(1), m.group(2).split("; ")


def mutant_params(cid):
    try:
        _name, names = doc_bf(cid)
    except (OSError, AssertionError) as e:
        return [pytest.param(f"doc-unreadable: {e}", id="doc-unreadable")]
    return [pytest.param(n, id=re.sub(r"[^A-Za-z0-9]+", "-", n).strip("-")) for n in names]


def case_shape(c):
    if not isinstance(c, dict):
        return ["the case is not an object"]
    probs = []
    extra = set(c) - CASE_KEYS
    if extra:
        probs.append(f"unknown keys {sorted(extra)}")
    if not (isinstance(c.get("what"), str) and c["what"].strip()):
        probs.append("no what")
    if c.get("tier") not in ("A", "B", "C"):
        probs.append(f"tier {c.get('tier')!r}")
    ex = c.get("expect")
    if not (isinstance(ex, dict) and len(ex) == 1 and next(iter(ex)) in KINDS and isinstance(next(iter(ex.values())),
                                                                                             dict)):
        probs.append(f"expect {ex!r} does not name exactly one kind")
    red = c.get("red")
    if not (isinstance(red, list) and red and all(isinstance(r, dict) and r for r in red)):
        probs.append("red is not a non-empty list of non-empty objects")
    for s in c.get("setup") or []:
        if not (isinstance(s, dict) and len(s) == 1 and next(iter(s)) in STEP_NAMES):
            probs.append(f"setup step {s!r}")
    if c.get("fault") is not None and c["fault"] not in FAULTS:
        probs.append(f"fault {c['fault']!r}")
    if "stale" in c and not (isinstance(c["stale"], list) and c["stale"]
                             and all(isinstance(p, str) and p for p in c["stale"])):
        probs.append("stale is not a non-empty list of paths")
    if "args" in c and "raw" in c:
        probs.append("both args and raw")
    return probs


# ---- what each kind of test does with one case ----------------------------------------------------------------------
def live_case(lab, cid, key):
    case = fixture_case(cid, key)
    probs = judge(observe(lab, "live", cid, key, case), case["expect"])
    assert not probs, f"{cid} {key} ({case['what']}): " + "; ".join(probs)


def bo_in_place(lab, cid):
    fx = need_fixture(cid)
    key = fx.get("bo")
    case = fixture_case(cid, key)
    probs = judge(observe(lab, "in-place", cid, key, case), case["expect"], spies=False)
    assert not probs, f"{cid} B_o {key} ({case['what']}), in place: " + "; ".join(probs)


def sample_reads(lab, cid, key):
    case = fixture_case(cid, key)
    ob = observe(lab, "sample", cid, key, case)
    probs = judge(ob, case["expect"])
    assert not probs, f"SELF-CHECK sample, {cid} {key} ({case['what']}): " + "; ".join(probs)
    for red in case["red"]:
        if not judge(apply_red(ob, red), case["expect"]):
            pytest.fail(f"SELF-CHECK null-oracle, {cid} {key}: the red answer {red} still passes")
    for wrong in wrong_oracles(case["expect"]):
        if not judge(ob, wrong):
            pytest.fail(f"SELF-CHECK null-oracle, {cid} {key}: a wrong expected value still passes ({wrong})")


def mutants_red(lab, cid, name):
    fx = need_fixture(cid)
    if name not in SAMPLE_PATCHES:
        pytest.fail(f"{cid}: no SAMPLE_PATCHES entry for the B_f mutant {name!r}: FAIL, never skip")
    keys = (fx.get("mutants") or {}).get(name)
    if not keys:
        pytest.fail(f"{cid}: the fixture names no case for the mutant {name!r}: FAIL, never skip")
    for key in keys:
        case = fixture_case(cid, key)
        got = judge(observe(lab, "mutant", cid, key, case, mutant=name), case["expect"])
        real = [p for p in got if not p.startswith(("setup:", "harness:"))]
        if not real:
            pytest.fail(f"SELF-CHECK mutant {name} survives row {key}: {got or 'every check passes'}")
        print(f"mutant {name!r} on {key}: RED: {real[0]}")


def null_target(lab, cid):
    fx = need_fixture(cid)
    with pytest.raises(AssertionError):
        plant(SAMPLE_CG, {"name": "null-target", "plant": [{"replace": "@NO-SUCH-ANCHOR@", "with": ""}]})
    cases, bo = fx["cases"], fx["bo"]

    def shape(c):
        kind = next(iter(c["expect"]))
        return kind, c["expect"][kind].get("step")

    picks = [bo] + [k for k, c in cases.items() if shape(c) != shape(cases[bo])][:1]
    for key in picks:
        case = fixture_case(cid, key)
        got = judge(observe(lab, "empty", cid, key, case), case["expect"])
        real = [p for p in got if not p.startswith(("setup:", "harness:"))]
        assert real, f"SELF-CHECK null target, {cid} {key}: an empty codebase_gate.py still passes"
        print(f"null target on {key}: RED: {real[0]}")


def fixture_names(cid):
    fx = need_fixture(cid)
    fname, names = doc_bf(cid)
    probs = []
    if fname != f"{cid}.{LANE}.json":
        probs.append(f"the B_f line names {fname!r}, not {cid}.{LANE}.json")
    if fx.get("claim") != cid or fx.get("lane") != LANE or fx.get("doc") != DOC:
        probs.append(f"claim/lane/doc {fx.get('claim')!r}/{fx.get('lane')!r}/{fx.get('doc')!r}")
    patch_names = [n for n, m in SAMPLE_PATCHES.items() if m["claim"] == cid]
    if list(fx.get("mutants") or {}) != names:
        probs.append(f"the fixture's mutants {list(fx.get('mutants') or {})} are not the B_f names {names}")
    if patch_names != names:
        probs.append(f"SAMPLE_PATCHES for {cid} {patch_names} are not the B_f names {names}")
    for n, m in SAMPLE_PATCHES.items():
        if m["claim"] not in CLAIMS:
            probs.append(f"the patch {n!r} names the claim {m['claim']!r}, outside this lane")
    for n in patch_names:
        try:
            plant(SAMPLE_CG, SAMPLE_PATCHES[n])
        except AssertionError as e:
            probs.append(str(e))
    cases = fx["cases"]
    for n, keys in (fx.get("mutants") or {}).items():
        if not keys or any(k not in cases for k in keys):
            probs.append(f"the mutant {n!r} names cases {keys} outside the fixture")
    if fx.get("bo") not in cases:
        probs.append(f"the B_o case {fx.get('bo')!r} is not a case")
    if not (isinstance(fx.get("why"), str) and fx["why"].strip()):
        probs.append("no why")
    for k, c in cases.items():
        probs += [f"{k}: {p}" for p in case_shape(c)]
    assert not probs, f"{cid} fixture: " + "; ".join(probs)


# ---- C-CODE-01 · CG's CLI and its refusal order ---------------------------------------------------------------
@pytest.mark.parametrize("key", case_params("C-CODE-01"))
def test_C_CODE_01_cli_refusal_order(lab, key):
    """@claim C-CODE-01 — live: each refusal is the exact four-key object in token order, with no GP call."""
    # @claim C-CODE-01
    live_case(lab, "C-CODE-01", key)


@pytest.mark.parametrize("key", case_params("C-CODE-01"))
def test_C_CODE_01_sample_reads_cases(lab, key):
    """@claim C-CODE-01 — self-check: the sample passes each case, and every red answer and wrong oracle reads red."""
    # @claim C-CODE-01
    sample_reads(lab, "C-CODE-01", key)


def test_C_CODE_01_bo_in_place(lab):
    """@claim C-CODE-01 — B_o in place: --handoff missing.json on a live REPO: exit 2, no_handoff, same ledger."""
    # @claim C-CODE-01
    bo_in_place(lab, "C-CODE-01")


@pytest.mark.parametrize("name", mutant_params("C-CODE-01"))
def test_C_CODE_01_mutants_read_red(lab, name):
    """@claim C-CODE-01 — each B_f mutant of the sample turns its fixture cases red."""
    # @claim C-CODE-01
    mutants_red(lab, "C-CODE-01", name)


def test_C_CODE_01_null_target_reads_red(lab):
    """@claim C-CODE-01 — an empty codebase_gate.py reads red, and a missing anchor never plants."""
    # @claim C-CODE-01
    null_target(lab, "C-CODE-01")


def test_C_CODE_01_fixture_names_doc_mutants():
    """@claim C-CODE-01 — the fixture names the doc's B_f file and mutants, in doc order, with cases for each."""
    # @claim C-CODE-01
    fixture_names("C-CODE-01")


# ---- C-CODE-02 · The steps run in a fixed order, and the report says which one failed --------------------------------
@pytest.mark.parametrize("key", case_params("C-CODE-02"))
def test_C_CODE_02_step_order_report(lab, key):
    """@claim C-CODE-02 — live: the first failing step names the row, and the report keys, cap and size hold."""
    # @claim C-CODE-02
    live_case(lab, "C-CODE-02", key)


@pytest.mark.parametrize("key", case_params("C-CODE-02"))
def test_C_CODE_02_sample_reads_cases(lab, key):
    """@claim C-CODE-02 — self-check: the sample passes each case, and every red answer and wrong oracle reads red."""
    # @claim C-CODE-02
    sample_reads(lab, "C-CODE-02", key)


def test_C_CODE_02_bo_in_place(lab):
    """@claim C-CODE-02 — B_o in place: a clean tier-A run on a live REPO gives one pass row with REPORT_KEYS."""
    # @claim C-CODE-02
    bo_in_place(lab, "C-CODE-02")


@pytest.mark.parametrize("name", mutant_params("C-CODE-02"))
def test_C_CODE_02_mutants_read_red(lab, name):
    """@claim C-CODE-02 — each B_f mutant of the sample turns its fixture cases red."""
    # @claim C-CODE-02
    mutants_red(lab, "C-CODE-02", name)


def test_C_CODE_02_null_target_reads_red(lab):
    """@claim C-CODE-02 — an empty codebase_gate.py reads red, and a missing anchor never plants."""
    # @claim C-CODE-02
    null_target(lab, "C-CODE-02")


def test_C_CODE_02_fixture_names_doc_mutants():
    """@claim C-CODE-02 — the fixture names the doc's B_f file and mutants, in doc order, with cases for each."""
    # @claim C-CODE-02
    fixture_names("C-CODE-02")


# ---- C-CODE-03 · The proof read comes first, before resume, and a stale proof makes the green red -------------------
@pytest.mark.parametrize("key", case_params("C-CODE-03"))
def test_C_CODE_03_proof_read_first(lab, key):
    """@claim C-CODE-03 — live: the verdict read decides the token before resume, and a failing read forces a run."""
    # @claim C-CODE-03
    live_case(lab, "C-CODE-03", key)


@pytest.mark.parametrize("key", case_params("C-CODE-03"))
def test_C_CODE_03_sample_reads_cases(lab, key):
    """@claim C-CODE-03 — self-check: the sample passes each case, and every red answer and wrong oracle reads red."""
    # @claim C-CODE-03
    sample_reads(lab, "C-CODE-03", key)


def test_C_CODE_03_bo_in_place(lab):
    """@claim C-CODE-03 — B_o in place: a runner-file edit after a pass gives PROOF_STALE and no test run."""
    # @claim C-CODE-03
    bo_in_place(lab, "C-CODE-03")


@pytest.mark.parametrize("name", mutant_params("C-CODE-03"))
def test_C_CODE_03_mutants_read_red(lab, name):
    """@claim C-CODE-03 — each B_f mutant of the sample turns its fixture cases red."""
    # @claim C-CODE-03
    mutants_red(lab, "C-CODE-03", name)


def test_C_CODE_03_null_target_reads_red(lab):
    """@claim C-CODE-03 — an empty codebase_gate.py reads red, and a missing anchor never plants."""
    # @claim C-CODE-03
    null_target(lab, "C-CODE-03")


def test_C_CODE_03_fixture_names_doc_mutants():
    """@claim C-CODE-03 — the fixture names the doc's B_f file and mutants, in doc order, with cases for each."""
    # @claim C-CODE-03
    fixture_names("C-CODE-03")


# ---- C-CODE-04 · The re-hash: CH on the merged bytes, before any test runs -------------------------------------------
@pytest.mark.parametrize("key", case_params("C-CODE-04"))
def test_C_CODE_04_rehash(lab, key):
    """@claim C-CODE-04 — live: CH runs isolated by path on the merged bytes, and its answer picks the token."""
    # @claim C-CODE-04
    live_case(lab, "C-CODE-04", key)


@pytest.mark.parametrize("key", case_params("C-CODE-04"))
def test_C_CODE_04_sample_reads_cases(lab, key):
    """@claim C-CODE-04 — self-check: the sample passes each case, and every red answer and wrong oracle reads red."""
    # @claim C-CODE-04
    sample_reads(lab, "C-CODE-04", key)


def test_C_CODE_04_bo_in_place(lab):
    """@claim C-CODE-04 — B_o in place: an edited fixture gives HANDOFF_CHECK_FAILED with that path, no test run."""
    # @claim C-CODE-04
    bo_in_place(lab, "C-CODE-04")


@pytest.mark.parametrize("name", mutant_params("C-CODE-04"))
def test_C_CODE_04_mutants_read_red(lab, name):
    """@claim C-CODE-04 — each B_f mutant of the sample turns its fixture cases red."""
    # @claim C-CODE-04
    mutants_red(lab, "C-CODE-04", name)


def test_C_CODE_04_null_target_reads_red(lab):
    """@claim C-CODE-04 — an empty codebase_gate.py reads red, and a missing anchor never plants."""
    # @claim C-CODE-04
    null_target(lab, "C-CODE-04")


def test_C_CODE_04_fixture_names_doc_mutants():
    """@claim C-CODE-04 — the fixture names the doc's B_f file and mutants, in doc order, with cases for each."""
    # @claim C-CODE-04
    fixture_names("C-CODE-04")


# ---- C-CODE-05 · The commit under gate: clean, descended from the tests, never merged by the phase -----------------
@pytest.mark.parametrize("key", case_params("C-CODE-05"))
def test_C_CODE_05_commit_under_gate(lab, key):
    """@claim C-CODE-05 — live: tree_dirty and not_descended follow the doc, and refs, index and HEAD stay equal."""
    # @claim C-CODE-05
    live_case(lab, "C-CODE-05", key)


@pytest.mark.parametrize("key", case_params("C-CODE-05"))
def test_C_CODE_05_sample_reads_cases(lab, key):
    """@claim C-CODE-05 — self-check: the sample passes each case, and every red answer and wrong oracle reads red."""
    # @claim C-CODE-05
    sample_reads(lab, "C-CODE-05", key)


def test_C_CODE_05_bo_in_place(lab):
    """@claim C-CODE-05 — B_o in place: a clean tier-A run reads commit HEAD and tree HEAD^{tree}, git bytes equal."""
    # @claim C-CODE-05
    bo_in_place(lab, "C-CODE-05")


@pytest.mark.parametrize("name", mutant_params("C-CODE-05"))
def test_C_CODE_05_mutants_read_red(lab, name):
    """@claim C-CODE-05 — each B_f mutant of the sample turns its fixture cases red."""
    # @claim C-CODE-05
    mutants_red(lab, "C-CODE-05", name)


def test_C_CODE_05_null_target_reads_red(lab):
    """@claim C-CODE-05 — an empty codebase_gate.py reads red, and a missing anchor never plants."""
    # @claim C-CODE-05
    null_target(lab, "C-CODE-05")


def test_C_CODE_05_fixture_names_doc_mutants():
    """@claim C-CODE-05 — the fixture names the doc's B_f file and mutants, in doc order, with cases for each."""
    # @claim C-CODE-05
    fixture_names("C-CODE-05")


# ---- C-CODE-06 · Every handoff test id reads green, by script, on the gated commit ---------------------------------
@pytest.mark.parametrize("key", case_params("C-CODE-06"))
def test_C_CODE_06_ids_green_on_commit(lab, key):
    """@claim C-CODE-06 — live: the adapter or the handoff's command runs once; the result tokens follow the doc."""
    # @claim C-CODE-06
    live_case(lab, "C-CODE-06", key)


@pytest.mark.parametrize("key", case_params("C-CODE-06"))
def test_C_CODE_06_sample_reads_cases(lab, key):
    """@claim C-CODE-06 — self-check: the sample passes each case, and every red answer and wrong oracle reads red."""
    # @claim C-CODE-06
    sample_reads(lab, "C-CODE-06", key)


def test_C_CODE_06_bo_in_place(lab):
    """@claim C-CODE-06 — B_o in place: one failing id gives ID_NOT_GREEN with that id, one run, one fail row."""
    # @claim C-CODE-06
    bo_in_place(lab, "C-CODE-06")


@pytest.mark.parametrize("name", mutant_params("C-CODE-06"))
def test_C_CODE_06_mutants_read_red(lab, name):
    """@claim C-CODE-06 — each B_f mutant of the sample turns its fixture cases red."""
    # @claim C-CODE-06
    mutants_red(lab, "C-CODE-06", name)


def test_C_CODE_06_null_target_reads_red(lab):
    """@claim C-CODE-06 — an empty codebase_gate.py reads red, and a missing anchor never plants."""
    # @claim C-CODE-06
    null_target(lab, "C-CODE-06")


def test_C_CODE_06_fixture_names_doc_mutants():
    """@claim C-CODE-06 — the fixture names the doc's B_f file and mutants, in doc order, with cases for each."""
    # @claim C-CODE-06
    fixture_names("C-CODE-06")


# ---- C-CODE-07 · The row's inputs, one row per change, and resume ---------------------------------------------------
@pytest.mark.parametrize("key", case_params("C-CODE-07"))
def test_C_CODE_07_inputs_one_row_resume(lab, key):
    """@claim C-CODE-07 — live: GP gets the sorted, unique inputs; one row per change; a skip on unchanged bytes."""
    # @claim C-CODE-07
    live_case(lab, "C-CODE-07", key)


@pytest.mark.parametrize("key", case_params("C-CODE-07"))
def test_C_CODE_07_sample_reads_cases(lab, key):
    """@claim C-CODE-07 — self-check: the sample passes each case, and every red answer and wrong oracle reads red."""
    # @claim C-CODE-07
    sample_reads(lab, "C-CODE-07", key)


def test_C_CODE_07_bo_in_place(lab):
    """@claim C-CODE-07 — B_o in place: a second drive on unchanged bytes skips and writes no second row."""
    # @claim C-CODE-07
    bo_in_place(lab, "C-CODE-07")


@pytest.mark.parametrize("name", mutant_params("C-CODE-07"))
def test_C_CODE_07_mutants_read_red(lab, name):
    """@claim C-CODE-07 — each B_f mutant of the sample turns its fixture cases red."""
    # @claim C-CODE-07
    mutants_red(lab, "C-CODE-07", name)


def test_C_CODE_07_null_target_reads_red(lab):
    """@claim C-CODE-07 — an empty codebase_gate.py reads red, and a missing anchor never plants."""
    # @claim C-CODE-07
    null_target(lab, "C-CODE-07")


def test_C_CODE_07_fixture_names_doc_mutants():
    """@claim C-CODE-07 — the fixture names the doc's B_f file and mutants, in doc order, with cases for each."""
    # @claim C-CODE-07
    fixture_names("C-CODE-07")
