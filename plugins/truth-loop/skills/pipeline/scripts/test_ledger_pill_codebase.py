"""C-CODE-08: `pills` reads stage `codebase` (docs/specs/infra-codebase-claims.md, section 1.6).

@claim C-CODE-08

Predicate under test: for each element e that pills(slug, element) lists, verified = the gate row
with the highest id among rows with slug = es and stage exactly `codebase` exists and has status
exactly `pass`. element, slug, validated and owner keep the base rule, and the CLI
`ledger.py --repo R [--slug S] pills [--element ID]` keeps printing one object {"pills": [...]}.
The design's byte rule keeps every output byte for byte today's, so the mirror compares the bytes
printed (key order and CLI formatting included), not only the parsed values.

Evidence (claims 0.5): E3 = a fresh run of the real ledger.py in a fresh temp repo per row; E1 = this
file's own read of stdout; E4 = the .truth/ledger.jsonl lines read back after the writes. Expected
values stay hand-written per row (EXPECTED below); the code under test never computes them.

Oracle (R17): LG0 = ledger.py at a142b02, taken with `git show` and checked against the digest the
claims doc pins, run on W' (each gate stage `codebase` written as `ship`, each `ship` as `ship-old`).
The build cannot edit it. A failed `git show` or a digest mismatch reads red, never a skip.

Each row has two tests. test_C_CODE_08_row reads the ledger under test only:
  [target]        the ledger under test on W: the hand-written entry (keys and key order), E4, and the
                  mirror against LG0 on W' (parsed values, then the printed bytes of the API run and of the CLI)
test_C_CODE_08_row_checks_can_say_no proves the checker apart from the target (green today on every row),
reading three ways that must all hold:
  [sample]        the test-only sample (LG0 plus SAMPLE_PATCHES) must hold the same row
  [must-read-red] each wrong answer the fixture lists for the row must read red against the
                  sample's answer, through every key it changes
  [mutant <m>]    every mutant that names the row (the B_f's four, then the test-only ones),
                  planted on the sample, must read red the way the fixture says

Mutation proof (claims 0.5): SAMPLE_PATCHES, the B_f mutants (fixture key `mutants`) plus test-only
ones (`test_only_mutants`), a null-target run (test_C_CODE_08_null_target_patch_errors) and a
null-oracle run (test_C_CODE_08_mirror_with_itself_reads_red: LG mirrored with itself reads red at 08a).

B_o (test_C_CODE_08_live_repo_codebase_pass_turns_pill): T7 then T8 in a live scratch REPO built by
the section 0.2 recipe; red today because infra_gate.py and codebase_gate.py do not exist yet.
Its machinery test (test_C_CODE_08_live_repo_check_reads_green_and_red_with_stub_gates) runs the same
live case with stub gates that write their rows through the base ledger: green for the sample, red for
the base ledger, a pill left at `ship` and a fail-open pill. So the B_o can say yes and no before the build.

Override for the mutation sweep of a built ledger (claims 0.4): LEDGER_PILL_TARGET=<path to a copy>.
Run: python3 -m pytest -q plugins/truth-loop/skills/pipeline/scripts/test_ledger_pill_codebase.py
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from test_ledger import fixture  # noqa: E402  (shared helper, imported by name)

CLAIM = "C-CODE-08"
LANE = "ledger-pill"
PY = sys.executable
TIMEOUT = 60
BASE_COMMIT = "a142b02"
# Hand-copied from the claims doc (0.1, base digests); line count = number of LF bytes.
BASE_FILES = {
    "gate_phase.py": (812, "a1f2f8f885492925ac56391cbb3a5fdd27287c29ebcebae610bda6a956360f42"),
    "pipeline_config.py": (634, "ed84a37e45616b5fdc9557c41e85f29cc6cbf42ac86ef211cf533e1b0c3791b6"),
    "ledger.py": (265, "99569646161704bbbafed61fea01ecea373dd11560e937ed6cdb0a2afb418c70"),
}
# The test-only sample: the smallest change that makes the claim hold, applied to LG0's text.
SAMPLE_PATCHES = [
    ("stage='ship' ORDER BY id DESC LIMIT 1", "stage='codebase' ORDER BY id DESC LIMIT 1"),
]
TARGET = os.path.abspath(os.environ.get("LEDGER_PILL_TARGET") or os.path.join(HERE, "ledger.py"))
IG = os.path.join(HERE, "infra_gate.py")
CG = os.path.join(HERE, "codebase_gate.py")
PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CLAIMS_CHECK = os.path.join(PLUGIN, "skills", "truth-telling", "scripts", "claims_check.py")
WRITE_HANDOFF = os.path.join(PLUGIN, "skills", "truth-telling", "scripts", "write_handoff.py")
CHECK_HANDOFF = os.path.join(PLUGIN, "skills", "execute", "scripts", "check_handoff.py")
INTERPRETER_RE = re.compile(r"python(3(\.[0-9]+)?)?(\.exe)?")
ANY_CLAIM_ID = re.compile(r"\bC-[A-Za-z0-9]+-[A-Za-z0-9]+\b")

MIRROR = {"codebase": "ship", "ship": "ship-old"}
ROW_NAMES = ["08a", "08b", "08c", "08d", "08e", "08f", "08g", "08h", "08i", "08j", "08k", "08l", "08m", "08n", "08o", "08p",
             "08q", "08r", "08s", "08t", "08u"]
TODAY_RED = {"08a", "08c", "08d", "08g", "08h", "08k", "08l", "08n", "08s", "08u"}
KEYS = ["element", "slug", "verified", "validated", "owner"]
# Hand-written from the claim's check table: (verified, validated, owner) for E-1 under slug s.
EXPECTED = {
    "08a": (True, False, None),
    "08b": (False, False, None),
    "08c": (True, False, None),
    "08d": (False, False, None),
    "08e": (False, False, None),
    "08f": (False, False, None),
    "08g": (True, True, "acme-owner"),
    "08h": (True, False, None),
    "08i": (False, False, None),
    "08j": (False, False, None),
    "08k": (True, False, None),
    "08l": (False, False, None),
    "08m": (False, False, None),
    "08n": (True, False, "acme-other"),
    "08o": (False, False, None),
    "08p": (False, False, None),
    "08q": (False, False, None),
    "08r": (False, False, None),
    "08s": (True, True, "acme-owner"),
    "08t": (False, False, None),
    "08u": (True, False, None),
}
CP = ("gate", "s", "codebase", "pass")
CF = ("gate", "s", "codebase", "fail")
WRITES = {
    "08a": [CP],
    "08b": [CP, CF],
    "08c": [CF, CP],
    "08d": [("gate", "s", "ship", "pass")],
    "08e": [("gate", "t", "codebase", "pass")],
    "08f": [],
    "08g": [CP, ("signoff", "s", "E-1", "acme-owner", "D-1", "yes")],
    "08h": [CP],
    "08i": [("gate", "s", "Codebase", "pass")],
    "08j": [("gate", "s", "infra:runner-a", "pass")],
    # a codebase pass, then a fail, a fail and a fail at three other stages: nothing demotes it
    "08k": [CP, ("gate", "s", "ship", "fail"), ("gate", "s", "infra:runner-a", "fail"), ("gate", "s", "Codebase", "fail")],
    # a codebase fail, then a pass at three other stages: nothing rescues it
    "08l": [CF, ("gate", "s", "ship", "pass"), ("gate", "s", "infra:runner-a", "pass"), ("gate", "s", "Codebase", "pass")],
    # stages that only contain the word: a prefix, a suffix and a qualified name
    "08m": [("gate", "s", "codebase-old", "pass"), ("gate", "s", "precodebase", "pass"), ("gate", "s", "codebase:A", "pass")],
    # two signoffs: the latest one (a no, by acme-other) answers validated and owner
    "08n": [CP, ("signoff", "s", "E-1", "acme-owner", "D-1", "yes"), ("signoff", "s", "E-1", "acme-other", "D-2", "no")],
    # a codebase pass, then a ledger line edited by hand to status PASS and replayed by `rebuild`
    "08o": [CP, ("gate-edited", "s", "codebase", "PASS")],
    # a codebase pass whose ledger line a hand edit stamps with a far-future `at` (replayed by `rebuild`),
    # then a codebase fail: the highest id answers, whatever the stamps say
    "08p": [("gate-at", "s", "codebase", "pass", "2999-12-31T23:59:59"), CF],
    # a codebase pass, then a codebase line edited by hand to status `passed` (a word that only starts with
    # pass) and replayed by `rebuild`: the status compares exactly, so the highest id no longer passes
    "08q": [CP, ("gate-edited", "s", "codebase", "passed")],
    # the same with status `pass ` (a trailing space): no trimming either
    "08r": [CP, ("gate-edited", "s", "codebase", "pass ")],
    # a codebase pass under s plus a signoff written under another slug t: validated and owner follow the
    # latest signoff of the element whatever its slug (LG0's rule)
    "08s": [CP, ("signoff", "t", "E-1", "acme-owner", "D-1", "yes")],
    # E-1 linked under s (the row's first link), then again under t; the codebase pass sits under t only:
    # the element keeps its first link's slug s, so the pass under t feeds nothing
    "08t": [("link", "t", "element:E-1", "claim:C-2"), ("gate", "t", "codebase", "pass")],
    # a codebase pass under s, read for E-9, an element with no link: es falls back to the slug argument s
    "08u": [CP],
}
ELEMENT = {"08u": "E-9"}
CLI_READS = {"08h": [["--repo", "@REPO@", "--slug", "s", "pills"], ["--repo", "@REPO@", "pills", "--element", "E-1"]]}
READS = [{"slug": "s", "element": None}, {"slug": None, "element": None},
         {"slug": None, "element": "E-1"}, {"slug": "s", "element": "E-1"}]
READS_FOR = {"08u": [{"slug": "s", "element": "E-9"}]}  # a row that reads other than READS (the default)
LINK = {"slug": "s", "from": "element:E-1", "to": "requirement:R-1"}
CHECKER = "acme-check"
B_F_MUTANTS = ["read-left-at-ship", "any-stage-read", "slug-filter-dropped", "stage-compared-without-case"]

# The live REPO (claims 0.2); ids built from parts so this file cites only its own claim id.
ACME1 = "C-" + "ACME-" + "01"
ACME2 = "C-" + "ACME-" + "02"
ACME_PATTERN = "C-" + "ACME-[0-9]+"
TEST_IDS = ["tests/test_widget.py::test_C_ACME_01_widget", "tests/test_widget.py::test_C_ACME_02_widget"]
HANDOFF_CMD = "python3 tools/run-tests.py"
CLAIMS_MD = "docs/specs/widget-claims.md"
MAP = "docs/specs/widget-claims-map.json"
HANDOFF = "docs/specs/widget-handoff.json"
LIVE_MODES = {"canary": "yes", "run": "all-pass", "local": "all-pass"}
LIVE_BEFORE = {"pills": [{"element": "E-1", "slug": "widget", "verified": False, "validated": False, "owner": None}]}
LIVE_AFTER = {"pills": [{"element": "E-1", "slug": "widget", "verified": True, "validated": False, "owner": None}]}
CFG_A = """schema = "truth-pipeline-config/1"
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
"""
WIDGET_SRC = "def widget():\n    return {n}\n"
WIDGET_TEST = (
    "import os\nimport sys\n\n"
    "sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), \"..\", \"src\"))\n"
    "from widget import widget  # noqa: E402\n\n\n"
    "def test_C_ACME_01_widget():\n"
    "    # @claim " + ACME1 + "\n"
    "    assert widget() >= 1\n\n\n"
    "def test_C_ACME_02_widget():\n"
    "    # @claim " + ACME2 + "\n"
    "    assert widget() < 10\n"
)
CLAIMS_TEXT = ("# widget claims\n\n#### " + ACME1 + " · widget() is at least 1\n\n"
               "#### " + ACME2 + " · widget() stays under 10\n")
# The stub adapter of claims 0.3: first act = one line on the no-spawn marker; one log line per call.
ADAPTER = r'''#!@PY@
with open(@SPAWNED@, "a") as _f:
    _f.write("adapter\n")
import json
import os
import sys
OUT = @OUT@
MODE_CANARY = "@CANARY@"
MODE_RUN = "@RUN@"
argv = sys.argv[1:]
ids = []
if "--ids-file" in argv and argv.index("--ids-file") + 1 < len(argv):
    try:
        with open(argv[argv.index("--ids-file") + 1], encoding="utf-8") as f:
            ids = [line.rstrip("\n") for line in f if line.strip()]
    except OSError:
        ids = None
with open(os.path.join(OUT, "adapter.log"), "a") as f:
    f.write(json.dumps({"argv": sys.argv, "cwd": os.getcwd(), "ids": ids,
                        "git_env": {k: v for k, v in os.environ.items() if k.startswith("GIT_")}}) + "\n")
if len(argv) == 2 and argv[0] == "canary" and MODE_CANARY == "yes":
    print("canary %s: ok" % argv[1])
    sys.exit(0)
if argv[:1] == ["run"] and MODE_RUN == "all-pass" and ids:
    with open(os.path.join(OUT, "head"), encoding="utf-8") as f:
        head = f.read().strip()
    print(json.dumps({"schema": "truth-run-result/1", "commit": head, "results": {i: "pass" for i in ids},
                      "env_error": False, "merged": True, "shards": 2}))
    sys.exit(0)
sys.exit(9)
'''
# The local stub of claims 0.3 (tools/run-tests.py); tier A never runs it, the recipe still ships it.
LOCAL = r'''#!@PY@
with open(@SPAWNED@, "a") as _f:
    _f.write("local\n")
import json
import os
import sys
OUT = @OUT@
MODE = "@LOCAL@"
result = os.environ.get("TRUTH_RUN_RESULT")
commit = os.environ.get("TRUTH_RUN_COMMIT")
try:
    with open(os.environ.get("TRUTH_RUN_IDS") or "", encoding="utf-8") as f:
        ids = [line.rstrip("\n") for line in f if line.strip()]
except OSError:
    ids = None
with open(os.path.join(OUT, "local.log"), "a") as f:
    f.write(json.dumps({"argv": sys.argv, "cwd": os.getcwd(), "ids": ids, "commit": commit}) + "\n")
if MODE == "all-pass" and result and ids:
    with open(os.path.join(OUT, "head"), encoding="utf-8") as f:
        head = f.read().strip()
    with open(result, "w", encoding="utf-8") as f:
        json.dump({"schema": "truth-run-result/1", "commit": head, "results": {i: "pass" for i in ids},
                   "env_error": False, "shards": 2}, f)
    sys.exit(0)
sys.exit(9)
'''
# Runs one row through the real Ledger API: the link, then each write, then the four pills reads.
DRIVER = r'''import importlib.util
import json
import os
import sys
sys.dont_write_bytecode = True
target, repo, job_path = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, os.path.dirname(os.path.abspath(target)))
spec = importlib.util.spec_from_file_location("ledger", target)
m = importlib.util.module_from_spec(spec)
sys.modules["ledger"] = m
spec.loader.exec_module(m)
with open(job_path, encoding="utf-8") as f:
    job = json.load(f)
L = m.Ledger(repo)


def hand_edit_last_gate(stage, field, value):
    with open(L.jsonl, encoding="utf-8") as f:
        lines = f.read().splitlines()
    rec = json.loads(lines[-1])
    if rec.get("op") != "gate" or rec.get("stage") != stage:
        raise SystemExit("the last ledger line is not the gate row just written: " + repr(rec))
    rec[field] = value
    lines[-1] = json.dumps(rec, sort_keys=True)
    with open(L.jsonl, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    L.rebuild()


L.link(job["link"]["slug"], job["link"]["from"], job["link"]["to"])
for w in job["writes"]:
    if w[0] == "gate":
        L.gate(w[1], w[2], job["checker"], w[3], [])
    elif w[0] == "gate-edited":
        # the API writes a fail row (it refuses other statuses); a hand edit then sets the status on the
        # jsonl line, and `rebuild` replays it (the ledger's own, documented way to take a line in)
        L.gate(w[1], w[2], job["checker"], "fail", [])
        hand_edit_last_gate(w[2], "status", w[3])
    elif w[0] == "gate-at":
        # the API stamps `at` with the clock; a hand edit then moves the stamp on the jsonl line and `rebuild`
        # replays it, so a row carries a far-future stamp and no test waits for a clock tick
        L.gate(w[1], w[2], job["checker"], w[3], [])
        hand_edit_last_gate(w[2], "at", w[4])
    elif w[0] == "signoff":
        L.signoff(w[1], w[2], w[3], w[4], w[5])
    elif w[0] == "link":
        L.link(w[1], w[2], w[3])
    else:
        raise SystemExit("unknown write: " + repr(w))
sys.stdout.write(json.dumps({"reads": [L.pills(r["slug"], r["element"]) for r in job["reads"]]}))
'''

try:
    FX = fixture(CLAIM + "." + LANE)
    FX_PROBLEM = None
except (OSError, ValueError) as e:
    FX = {"cases": {}, "mutants": {}, "test_only_mutants": {}}
    FX_PROBLEM = f"known-bad fixture {CLAIM}.{LANE}.json unreadable: {e} (red, never a skip)"
FX_PATH = os.path.join(PLUGIN, "fixtures", "known-bad", CLAIM + "." + LANE + ".json")


# ---- helpers ---------------------------------------------------------------------------------

def reads_for(name):
    return READS_FOR.get(name, READS)


def entry(name):
    v, va, o = EXPECTED[name]
    return {"element": ELEMENT.get(name, "E-1"), "slug": "s", "verified": v, "validated": va, "owner": o}


def wrong_answers(name):
    """The answers that must read red for a row: verified flipped; for 08f, 08g and 08n also validated
    and owner moved off LG0's signoff rule."""
    e = entry(name)
    out = [dict(e, verified=not e["verified"])]
    if name == "08f":
        out += [dict(e, validated=True), dict(e, owner="acme-owner")]
    if name in ("08g", "08s"):
        out += [dict(e, validated=False), dict(e, owner=None)]
    if name == "08u":
        out += [dict(e, slug=None)]
    if name == "08n":
        out += [dict(e, validated=True), dict(e, owner="acme-owner")]
    return out


def mutant_list():
    """The B_f's mutants first, then the test-only ones; each a dict with its name and source."""
    return ([dict(m, name=k, source="B_f") for k, m in FX.get("mutants", {}).items()]
            + [dict(m, name=k, source="test-only") for k, m in FX.get("test_only_mutants", {}).items()])


def same(a, b):
    """Whole values: True never equals 1, None never equals a missing key."""
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def one_object(raw):
    try:
        obj = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
    except (UnicodeDecodeError, ValueError):
        return None
    return obj if isinstance(obj, dict) else None


def write(path, text, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    if mode is not None:
        os.chmod(path, mode)


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def clean_env(top=None, path_first=None):
    drop = ("XDG_CONFIG_HOME", "PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "LEDGER_PILL_TARGET")
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("GIT_") and not k.startswith("TRUTH_") and k not in drop}
    if top:
        env["HOME"] = os.path.join(top, "home")
        env["TMPDIR"] = os.path.join(top, "tmp")
    if path_first:
        env["PATH"] = path_first + os.pathsep + env.get("PATH", "")
    return env


class Fault:
    """A run that gave no exit code: a timeout or a missing tool. It reads red, never a retry or skip."""

    def __init__(self, why):
        self.returncode = None
        self.stdout = b""
        self.stderr = why.encode("utf-8")


def run(argv, cwd, env, timeout=TIMEOUT):
    try:
        return subprocess.run(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return Fault(f"no answer within {timeout} s (red, never retried)")
    except OSError as e:
        return Fault(f"tool missing or not runnable: {e} (red, never a skip)")


def err(p):
    return p.stderr.decode("utf-8", "replace")[-800:]


def said(p):
    return f"exit {p.returncode}; stdout {p.stdout.decode('utf-8', 'replace')[-600:]!r}; stderr {err(p)!r}"


def patched(text, patches, what):
    for old, new in patches:
        n = text.count(old)
        assert n == 1, f"{what}: anchor {old!r} occurs {n} times, want exactly 1 (a patch that hits nothing is an error)"
        text = text.replace(old, new)
    return text


def plant(text, mutant):
    return patched(text, [(p["replace"], p["with"]) for p in mutant["plant"]], "mutant " + mutant["name"])


def mirrored(writes):
    """W': each gate stage `codebase` written as `ship` and each `ship` as `ship-old` (exact, one pass)."""
    out = []
    for w in writes:
        w = list(w)
        if w[0] in ("gate", "gate-edited", "gate-at") and w[2] in MIRROR:
            w[2] = MIRROR[w[2]]
        out.append(w)
    return out


def outside_any_repo(folder, env):
    p = run(["git", "-C", folder, "rev-parse", "--git-dir"], folder, env)
    return isinstance(p.returncode, int) and p.returncode != 0


def case_named(name):
    c = FX.get("cases", {}).get(name)
    assert isinstance(c, dict), f"the known-bad fixture holds no case keyed {name}"
    return c


def where_read(name, r):
    return f"{name} pills(slug={r['slug']!r}, element={r['element']!r})"


# ---- the base text X0 and the test-only copies -------------------------------------------------

@pytest.fixture(scope="session")
def x0(tmp_path_factory):
    """GP0, PC0 and LG0 from `git show a142b02`, digest-checked, in one fresh folder. Never raises."""
    base = str(tmp_path_factory.mktemp("code08"))
    d = os.path.join(base, "x0")
    for sub in ("x0", "home", "tmp"):
        os.makedirs(os.path.join(base, sub))
    problems = []
    if shutil.which("git") is None:
        problems.append("git missing (red, never a skip)")
    else:
        for name, (lines, digest) in BASE_FILES.items():
            p = run(["git", "-C", HERE, "show", f"{BASE_COMMIT}:./{name}"], HERE, clean_env(base))
            if p.returncode != 0:
                problems.append(f"git show {BASE_COMMIT}:./{name} failed: {said(p)}")
                continue
            got = (p.stdout.count(b"\n"), hashlib.sha256(p.stdout).hexdigest())
            if got != (lines, digest):
                problems.append(f"{name} at {BASE_COMMIT}: lines/sha256 {got}, the claims doc pins {(lines, digest)}")
                continue
            with open(os.path.join(d, name), "wb") as f:
                f.write(p.stdout)
    return {"problems": problems, "dir": d, "ledger": os.path.join(d, "ledger.py"), "base": base}


_COPIES = {}


def copy_with(x0, key, text):
    """A fresh folder holding GP0, PC0 and `text` as ledger.py; the text must compile."""
    if key not in _COPIES:
        compile(text, key, "exec")
        d = tempfile.mkdtemp(prefix=re.sub(r"[^a-z0-9]+", "-", key) + "-", dir=x0["base"])
        for n in BASE_FILES:
            if n != "ledger.py":
                shutil.copy(os.path.join(x0["dir"], n), os.path.join(d, n))
        write(os.path.join(d, "ledger.py"), text)
        _COPIES[key] = os.path.join(d, "ledger.py")
    return _COPIES[key]


def sample_text(x0):
    return patched(read_text(x0["ledger"]), SAMPLE_PATCHES, "sample")


def sample_file(x0):
    return copy_with(x0, "sample", sample_text(x0))


def mutant_file(x0, mutant):
    return copy_with(x0, "mutant " + mutant["name"], plant(sample_text(x0), mutant))


# ---- one observation: a fresh repo, the real API, the jsonl read back, the CLI ----------------

def observe(lg_path, writes, cli, where, reads=READS):
    top = tempfile.mkdtemp(prefix="pill-", dir=where)
    repo, cwd = os.path.join(top, "repo"), os.path.join(top, "cwd")
    for sub in ("repo", "cwd", "home", "tmp"):
        os.makedirs(os.path.join(top, sub))
    env = clean_env(top)
    driver, job = os.path.join(top, "driver.py"), os.path.join(top, "job.json")
    write(driver, DRIVER)
    write(job, json.dumps({"link": LINK, "checker": CHECKER, "writes": [list(w) for w in writes], "reads": reads}))
    res = {"problems": [], "reads": None, "raw": b"", "jsonl": None, "cli": []}
    p = run([PY, "-I", driver, lg_path, repo, job], cwd, env)
    obj = one_object(p.stdout)
    if p.returncode != 0 or obj is None or not isinstance(obj.get("reads"), list):
        res["problems"].append(f"the API run did not answer: {said(p)}")
        return res
    res["reads"], res["raw"] = obj["reads"], p.stdout
    path = os.path.join(repo, ".truth", "ledger.jsonl")
    if not os.path.isfile(path):
        res["problems"].append("E4: no .truth/ledger.jsonl after the writes")
        return res
    lines = []
    for raw in read_text(path).splitlines():
        try:
            lines.append(json.loads(raw))
        except ValueError:
            res["problems"].append(f"E4: a ledger line is not JSON: {raw[:160]!r}")
    res["jsonl"] = lines
    for argv in cli:
        q = run([PY, "-I", lg_path, *[repo if a == "@REPO@" else a for a in argv]], cwd, env)
        res["cli"].append({"argv": argv, "exit": q.returncode, "obj": one_object(q.stdout), "raw": q.stdout, "said": said(q)})
    return res


def e4_problems(name, lines, writes):
    if len(lines) != 1 + len(writes):
        return [f"{name} E4: the ledger holds {len(lines)} lines, want {1 + len(writes)} (the link plus each write)"]
    wants = [("link line", {"op": "link", "slug": "s", "from_kind": "element", "from_id": "E-1",
                            "to_kind": "requirement", "to_id": "R-1"})]
    for w in writes:
        if w[0] in ("gate", "gate-edited", "gate-at"):
            want = {"op": "gate", "slug": w[1], "stage": w[2], "checker": CHECKER, "status": w[3], "inputs": "[]"}
            if w[0] == "gate-at":
                want["at"] = w[4]
            wants.append(("gate line", want))
        elif w[0] == "link":
            fk, fid = w[2].split(":", 1)
            tk, tid = w[3].split(":", 1)
            wants.append(("link line", {"op": "link", "slug": w[1], "from_kind": fk, "from_id": fid,
                                        "to_kind": tk, "to_id": tid}))
        else:
            wants.append(("signoff line", {"op": "signoff", "slug": w[1], "element_id": w[2], "owner": w[3],
                                           "decision_id": w[4], "verdict": w[5]}))
    probs, last_gate = [], 0
    for i, ((what, want), rec) in enumerate(zip(wants, lines), start=1):
        for k, v in want.items():
            if k not in rec or not same(rec[k], v):
                probs.append(f"{name} E4: {what} {i} {k} = {rec.get(k, '<absent>')!r}, want {v!r}")
        if what == "gate line":
            gid = rec.get("id")
            if type(gid) is not int or gid <= last_gate:
                probs.append(f"{name} E4: gate line {i} id {gid!r} does not rise past {last_gate}")
            else:
                last_gate = gid
    return probs


def judge(obs, name, expect, oracle, writes, cli):
    """Every way the observation breaks the row: hand-written entry (keys, key order), E4, the mirror
    (parsed values and printed bytes), CLI shape."""
    RDS = reads_for(name)
    if obs["problems"]:
        return [f"{name}: {p}" for p in obs["problems"]]
    probs = []
    reads = obs["reads"]
    if len(reads) != len(RDS):
        return [f"{name}: {len(reads)} reads came back, want {len(RDS)}"]
    for r, got in zip(RDS, reads):
        at = where_read(name, r)
        if not (isinstance(got, list) and len(got) == 1 and isinstance(got[0], dict)):
            probs.append(f"{at}: shape {got!r}, want a list of one entry for E-1")
            continue
        g = got[0]
        if sorted(g) != sorted(expect):
            probs.append(f"{at}: keys {sorted(g)}, want {sorted(expect)}")
        elif list(g) != KEYS:
            probs.append(f"{at}: key order {list(g)}, want {KEYS}")
        for k in KEYS:
            if k not in g or not same(g[k], expect[k]):
                probs.append(f"{at}: key {k} got {g.get(k, '<absent>')!r}, want {expect[k]!r}")
    probs += e4_problems(name, obs["jsonl"], writes)
    if oracle is not None:
        if oracle["problems"]:
            probs += [f"{name} mirror: LG0 on W' did not answer: {p}" for p in oracle["problems"]]
        else:
            if len(oracle["reads"]) != len(RDS):
                probs.append(f"{name} mirror: LG0 on W' answered {len(oracle['reads'])} reads, want {len(RDS)}")
            for r, got, want in zip(RDS, reads, oracle["reads"]):
                if not same(got, want):
                    probs.append(f"{where_read(name, r)} mirror: got {got!r}, LG0 on W' gives {want!r}")
            if obs["raw"] != oracle["raw"]:
                probs.append(f"{name} mirror bytes: the API run printed {obs['raw']!r}, LG0 on W' printed {oracle['raw']!r}")
            if len(oracle["cli"]) != len(cli):
                probs.append(f"{name} CLI mirror: LG0 on W' ran {len(oracle['cli'])} CLI runs, want {len(cli)}")
    if len(obs["cli"]) != len(cli):
        probs.append(f"{name} CLI: {len(obs['cli'])} CLI runs, want {len(cli)}")
    for i, c in enumerate(obs["cli"]):
        shown = " ".join(c["argv"])
        if c["exit"] != 0:
            probs.append(f"{name} CLI `ledger.py {shown}`: {c['said']}, want exit 0")
        if not same(c["obj"], {"pills": [expect]}):
            probs.append(f"{name} CLI `ledger.py {shown}`: printed {c['obj']!r}, want one object {{'pills': [{expect!r}]}}")
        if oracle is not None and not oracle["problems"] and i < len(oracle["cli"]):
            o = oracle["cli"][i]
            if c["exit"] != o["exit"] or not same(c["obj"], o["obj"]):
                probs.append(f"{name} CLI mirror `ledger.py {shown}`: exit {c['exit']} {c['obj']!r}, "
                             f"LG0 on W' gives exit {o['exit']} {o['obj']!r}")
            if c["raw"] != o["raw"]:
                probs.append(f"{name} CLI mirror bytes `ledger.py {shown}`: printed {c['raw']!r}, LG0 on W' printed {o['raw']!r}")
    return probs


@pytest.fixture(scope="session")
def oracle_obs(x0):
    """LG0 (git show plus digest) on W' per row; computed once per row."""
    cache = {}

    def get(name):
        if name not in cache:
            if x0["problems"]:
                cache[name] = {"problems": ["LG0 unavailable: " + "; ".join(x0["problems"])],
                               "reads": None, "raw": b"", "jsonl": None, "cli": []}
            else:
                cache[name] = observe(x0["ledger"], mirrored(WRITES[name]), CLI_READS.get(name, []), x0["base"],
                                     reads_for(name))
        return cache[name]
    return get


# ---- the rows ----------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ROW_NAMES)
def test_C_CODE_08_row(name, x0, oracle_obs):
    """@claim C-CODE-08: row 08a to 08u of the check table, E3 + E1 + E4, plus the mirror against LG0 on W'
    (parsed values, then printed bytes). This test reads the ledger under test only; its checker is
    proven separately by test_C_CODE_08_row_checks_can_say_no, which stays green whatever the target does.

    08a/08c: the latest codebase pass for es turns verified true; 08b: a later codebase fail turns it
    false; 08d: a ship pass feeds nothing; 08e: another slug's codebase pass feeds nothing; 08f: no
    rows, every derived key keeps LG0's empty answer; 08g: validated and owner keep LG0's signoff
    rule; 08h: the CLI prints one object {"pills": [...]}; 08i/08j: Codebase and infra:runner-a feed
    nothing (the stage compares exactly); 08k: fails at other stages demote nothing; 08l: passes at
    other stages rescue nothing; 08m: codebase-old, precodebase and codebase:A feed nothing (exact, not
    prefix or suffix); 08n: the latest of two signoffs answers validated and owner; 08o: a hand-edited
    status PASS is not `pass`; 08p: the highest id answers, not the latest `at` stamp; 08q/08r: a hand-edited
    status `passed` or `pass ` is not `pass` (no prefix match, no trim); 08s: a signoff under another slug
    still answers validated and owner; 08t: an element linked twice keeps its first link's slug; 08u: an
    unlinked element keeps the slug argument."""
    assert FX_PROBLEM is None, FX_PROBLEM
    assert not x0["problems"], x0["problems"]
    expect, writes, cli = entry(name), WRITES[name], CLI_READS.get(name, [])
    problems = ["[target] " + p for p in judge(observe(TARGET, writes, cli, x0["base"], reads_for(name)), name, expect,
                                                oracle_obs(name), writes, cli)]
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize("name", ROW_NAMES)
def test_C_CODE_08_row_checks_can_say_no(name, x0, oracle_obs):
    """@claim C-CODE-08: the row's checker can say NO (R6, R18), apart from the target. It reads three
    ways, all of which must hold: [sample] the test-only sample (LG0 plus SAMPLE_PATCHES) holds the row
    and matches the oracle; [must-read-red] each wrong answer the fixture lists reads red against the
    sample's answer, through every key it changes; [mutant m] each mutant that names the row, planted on
    the sample, reads red the way the fixture says. Green today for every row, red or not for the target.
    Rows 08a to 08u as in test_C_CODE_08_row."""
    assert FX_PROBLEM is None, FX_PROBLEM
    assert not x0["problems"], x0["problems"]
    case = case_named(name)
    expect, writes, cli = entry(name), WRITES[name], CLI_READS.get(name, [])
    problems = []
    if case.get("writes") != [list(w) for w in writes] or case.get("expect") != expect or case.get("reads") != READS_FOR.get(name):
        problems.append(f"[fixture] row {name} differs from the hand-written writes or entry")
    oracle = oracle_obs(name)

    sobs = observe(sample_file(x0), writes, cli, x0["base"], reads_for(name))
    problems += ["[sample] the test-only sample must hold: " + p for p in judge(sobs, name, expect, oracle, writes, cli)]

    if case.get("must_read_red") != wrong_answers(name):
        problems.append(f"[fixture] row {name}: must_read_red differs from the hand-written wrong answers")
    for w in wrong_answers(name):
        changed = [k for k in KEYS if not same(w[k], expect[k])]
        wp = judge(sobs, name, w, None, writes, cli)
        for k in changed:
            if not any(f"key {k} " in p for p in wp):
                problems.append(f"[must-read-red] the wrong answer {w!r} read no 'key {k}' problem against the sample")

    named = [m for m in mutant_list() if name in m.get("rows", [])]
    if not named:
        problems.append(f"[mutants] no mutant in the known-bad fixture names row {name}")
    for m in named:
        mp = judge(observe(mutant_file(x0, m), writes, cli, x0["base"], reads_for(name)), name, expect, oracle, writes, cli)
        if not any(m["problem_contains"] in p for p in mp):
            problems.append(f"[mutant {m['name']}] did not read red on {name} the way the B_f says "
                            f"(want a problem containing {m['problem_contains']!r}); got {mp}")
    assert not problems, "\n".join(problems)


def test_C_CODE_08_base_reads_red_where_today_says(x0, oracle_obs):
    """@claim C-CODE-08: calibration. LG0 itself on W reads red on exactly the rows the claim marks red
    today (08a, 08c, 08d, 08g, 08h, 08k, 08l, 08n, 08s, 08u), each through `key verified`, and holds the
    other eleven (08b, 08e, 08f, 08i, 08j, 08m, 08o, 08p, 08q, 08r, 08t)."""
    assert FX_PROBLEM is None, FX_PROBLEM
    assert not x0["problems"], x0["problems"]
    red = {}
    for name in ROW_NAMES:
        cli = CLI_READS.get(name, [])
        p = judge(observe(x0["ledger"], WRITES[name], cli, x0["base"], reads_for(name)), name, entry(name), oracle_obs(name),
                  WRITES[name], cli)
        if p:
            red[name] = p
    fx_red = {n for n, c in FX["cases"].items() if c.get("today") == "red"}
    assert set(red) == TODAY_RED == fx_red, f"LG0 reads red on {sorted(red)}; the claim says {sorted(TODAY_RED)}; " \
                                            f"the fixture says {sorted(fx_red)}"
    for name, p in red.items():
        assert any("key verified" in x for x in p), f"{name} reads red at base but not through key verified: {p}"


def test_C_CODE_08_mirror_with_itself_reads_red(x0):
    """@claim C-CODE-08: null-oracle run. With the oracle swapped for the code under test (LG on W'
    instead of LG0 on W'), the mirror must read red at 08a, for the sample and for the target."""
    assert FX_PROBLEM is None, FX_PROBLEM
    assert not x0["problems"], x0["problems"]
    w = WRITES["08a"]
    for label, path in (("sample", sample_file(x0)), ("target", TARGET)):
        on_w = observe(path, w, [], x0["base"])
        self_oracle = observe(path, mirrored(w), [], x0["base"])
        assert not on_w["problems"] and not self_oracle["problems"], (on_w["problems"], self_oracle["problems"])
        p = judge(on_w, "08a", entry("08a"), self_oracle, w, [])
        p_mirror = [x for x in p if " mirror" in x]
        assert p_mirror, f"{label}: a mirror of the ledger with itself read green at 08a: {p}"


def test_C_CODE_08_judge_reads_red_on_a_changed_or_short_oracle(x0, oracle_obs):
    """@claim C-CODE-08: the checker can say NO (R6, R1). Against the sample's own observation of 08h,
    the true oracle reads green; an oracle that printed other bytes, answered fewer reads or ran fewer
    CLI calls reads red, each through its own message. No check hides behind a zip or an index guard."""
    assert FX_PROBLEM is None, FX_PROBLEM
    assert not x0["problems"], x0["problems"]
    name, cli = "08h", CLI_READS["08h"]
    writes = WRITES[name]
    obs = observe(sample_file(x0), writes, cli, x0["base"])
    good = oracle_obs(name)
    assert not obs["problems"] and not good["problems"], (obs["problems"], good["problems"])
    assert len(good["reads"]) == len(READS) and len(good["cli"]) == len(cli) == 2
    assert not judge(obs, name, entry(name), good, writes, cli), "the sample must read green against the true oracle"
    doctored = [
        ("the API bytes differ by one byte", dict(good, raw=good["raw"] + b" "), "mirror bytes: the API run printed"),
        ("the oracle answered 3 reads", dict(good, reads=good["reads"][:3]), "LG0 on W' answered 3 reads"),
        ("the oracle ran 1 CLI call", dict(good, cli=good["cli"][:1]), "CLI mirror: LG0 on W' ran 1 CLI runs"),
        ("the CLI bytes differ by one byte", dict(good, cli=[dict(c, raw=c["raw"] + b" ") for c in good["cli"]]),
         "CLI mirror bytes"),
    ]
    for label, oracle, needle in doctored:
        probs = judge(obs, name, entry(name), oracle, writes, cli)
        assert any(needle in p for p in probs), f"{label}: judge did not read red with {needle!r}; got {probs}"


def test_C_CODE_08_null_target_patch_errors(x0):
    """@claim C-CODE-08: null-target run. A patch whose anchor hits nothing (or hits twice) is an
    error, never a silent no-op; every SAMPLE_PATCHES and mutant anchor hits exactly once."""
    assert FX_PROBLEM is None, FX_PROBLEM
    assert not x0["problems"], x0["problems"]
    base = read_text(x0["ledger"])
    with pytest.raises(AssertionError):
        patched(base, [("an anchor found nowhere in the ledger", "x")], "null target")
    with pytest.raises(AssertionError):
        patched(base, [("ORDER BY id DESC LIMIT 1", "x")], "ambiguous target")
    for old, _new in SAMPLE_PATCHES:
        assert base.count(old) == 1, f"sample anchor {old!r} occurs {base.count(old)} times in LG0"
    sample = sample_text(x0)
    assert sample != base
    assert FX["mutants"] and FX["test_only_mutants"], "the known-bad fixture lists no mutants"
    for m in mutant_list():
        for p in m["plant"]:
            assert sample.count(p["replace"]) == 1, f"mutant {m['name']}: anchor {p['replace']!r} " \
                                                    f"occurs {sample.count(p['replace'])} times in the sample"
        assert plant(sample, m) != sample, f"mutant {m['name']} changes nothing"
        mutant_file(x0, m)  # compiles
        with pytest.raises(AssertionError):
            plant("no anchors here\n", m)


def test_C_CODE_08_base_text_digest(x0):
    """@claim C-CODE-08: the oracle's integrity. X0 = `git show a142b02` with the digests and line
    counts the claims doc pins; the fixture names the same base."""
    assert FX_PROBLEM is None, FX_PROBLEM
    assert not x0["problems"], x0["problems"]
    for name, (lines, digest) in BASE_FILES.items():
        with open(os.path.join(x0["dir"], name), "rb") as f:
            data = f.read()
        assert (data.count(b"\n"), hashlib.sha256(data).hexdigest()) == (lines, digest), name
    assert FX["base"]["commit"] == BASE_COMMIT
    assert FX["base"]["files"] == {k: {"lines": v[0], "sha256": v[1]} for k, v in BASE_FILES.items()}


def test_C_CODE_08_fixture_shape():
    """@claim C-CODE-08: the B_f pinned. The known-bad fixture holds rows 08a to 08u with the
    hand-written writes, reads, entries, must-read-red entries and today marks; the B_f's four mutants;
    invented names only; no other claim id."""
    assert FX_PROBLEM is None, FX_PROBLEM
    raw = read_text(FX_PATH)
    fx = json.loads(raw)
    problems = []

    def need(cond, msg):
        if not cond:
            problems.append(msg)

    need(fx.get("claim") == CLAIM and fx.get("lane") == LANE, "claim or lane differs")
    need(fx.get("doc") == "docs/specs/infra-codebase-claims.md", "doc path differs")
    need(isinstance(fx.get("why"), str) and fx["why"].strip(), "why is blank")
    cases = fx.get("cases")
    need(isinstance(cases, dict) and list(cases) == ROW_NAMES, "cases are not keyed by the row ids 08a..08u, in order")
    for n, c in (cases.items() if isinstance(cases, dict) else []):
        if n not in EXPECTED or not isinstance(c, dict):
            problems.append(f"case {n!r}: not a row the claim names")
            continue
        need(c.get("writes") == [list(w) for w in WRITES[n]], f"{n}: writes differ")
        need(c.get("expect") == entry(n), f"{n}: expected entry differs")
        need(c.get("must_read_red") == wrong_answers(n), f"{n}: must_read_red differs from the hand-written wrong answers")
        need(c.get("today") == ("red" if n in TODAY_RED else "holds"), f"{n}: today mark differs")
        need(isinstance(c.get("setup"), str) and c["setup"].strip(), f"{n}: setup is blank")
        need(c.get("cli") == CLI_READS.get(n), f"{n}: cli reads differ")
        need(c.get("reads") == READS_FOR.get(n), f"{n}: reads differ from the hand-written ones")
    bf, extra = fx.get("mutants"), fx.get("test_only_mutants")
    need(isinstance(bf, dict) and list(bf) == B_F_MUTANTS, "mutants are not exactly the B_f's four, in its order")
    need(isinstance(extra, dict) and extra and not set(extra) & set(bf or {}), "test_only_mutants missing or overlapping")
    every = (list(bf.items()) if isinstance(bf, dict) else []) + (list(extra.items()) if isinstance(extra, dict) else [])
    for k, m in every:
        need(isinstance(m.get("why"), str) and m["why"].strip(), f"{k}: why is blank")
        need(m.get("rows") and set(m["rows"]) <= set(ROW_NAMES), f"{k}: rows {m.get('rows')!r}")
        need(m.get("plant") and all(set(p) == {"replace", "with"} for p in m["plant"]), f"{k}: plant shape")
        need(isinstance(m.get("problem_contains"), str) and m["problem_contains"], f"{k}: problem_contains")
    need(set().union(*[set(m.get("rows", [])) for _, m in every]) == set(ROW_NAMES), "a row has no mutant")
    need(fx.get("reads") == READS, "reads differ")
    need(fx.get("mirror") == MIRROR, "mirror differs")
    need(fx.get("link") == LINK, "link differs")
    need(fx.get("checker") == CHECKER, "checker differs")
    live = fx.get("live", {})
    need(live.get("slug") == "widget" and live.get("tier") == "A", "live slug or tier differs")
    need(live.get("modes") == LIVE_MODES, "live modes differ")
    need(live.get("link") == {"from": "element:E-1", "to": "requirement:R-1"}, "live link differs")
    need(live.get("before") == LIVE_BEFORE and live.get("after") == LIVE_AFTER, "live before/after differ")

    def strings(v):
        if isinstance(v, str):
            yield v
        elif isinstance(v, dict):
            for x in v.values():
                yield from strings(x)
        elif isinstance(v, list):
            for x in v:
                yield from strings(x)
    need(not [s for s in strings(fx) if s.startswith("/")], "a fixture string is an absolute path")
    need(os.path.expanduser("~") not in raw, "the fixture holds this machine's home path")
    need(set(ANY_CLAIM_ID.findall(raw)) == {CLAIM}, f"claim ids in the fixture: {sorted(set(ANY_CLAIM_ID.findall(raw)))}")
    own = read_text(os.path.abspath(__file__))
    need(set(ANY_CLAIM_ID.findall(own)) == {CLAIM}, f"claim ids in this test file: {sorted(set(ANY_CLAIM_ID.findall(own)))}")
    assert not problems, "\n".join(problems)


# ---- B_o: T7 then T8 in a live REPO --------------------------------------------------------------

def fill(template, out):
    return (template.replace("@PY@", PY)
            .replace("@SPAWNED@", json.dumps(os.path.join(out, "spawned")))
            .replace("@OUT@", json.dumps(out))
            .replace("@CANARY@", LIVE_MODES["canary"])
            .replace("@RUN@", LIVE_MODES["run"])
            .replace("@LOCAL@", LIVE_MODES["local"]))


def gate_rows(repo):
    path = os.path.join(repo, ".truth", "ledger.jsonl")
    assert os.path.isfile(path), "no .truth/ledger.jsonl in the live REPO"
    rows = []
    for raw in read_text(path).splitlines():
        rec = json.loads(raw)
        if rec.get("op") == "gate":
            rows.append(rec)
    return rows


def live_case(top, ig, cg, target, lg0):
    """The claims 0.2 REPO, IG (T6), the E-1 link, CG (T7), then pills (T8). Asserts each step."""
    repo, out, cwd, shim = (os.path.join(top, d) for d in ("repo", "out", "cwd", "shim"))
    for d in ("repo", "out", "home", "tmp", "cwd", "shim"):
        os.makedirs(os.path.join(top, d))
    write(os.path.join(shim, "python3"), '#!/bin/sh\nexec "' + PY + '" "$@"\n', 0o755)
    env = clean_env(top, path_first=shim)
    genv = dict(env, GIT_CONFIG_NOSYSTEM="1")
    assert outside_any_repo(repo, genv), "the scratch REPO sits inside a git repo (or git is missing)"

    def git(*args):
        p = run(["git", *args], repo, genv)
        assert p.returncode == 0, f"git {' '.join(args)}: {said(p)}"
        return p.stdout.decode("utf-8", "replace").strip()

    git("init", "-q", "-b", "main")
    git("config", "user.name", "acme")
    git("config", "user.email", "acme@example.invalid")
    git("config", "commit.gpgsign", "false")
    files = {
        ".truth/pipeline.toml": CFG_A,
        "ci/runner-a.yml": "name: runner-a\n",
        "src/widget.py": WIDGET_SRC.format(n=1),
        "tests/test_widget.py": WIDGET_TEST,
        "tools/run-tests.py": fill(LOCAL, out),
        "fixtures/known-bad/" + ACME1 + ".json": json.dumps({"claim": ACME1}) + "\n",
        "fixtures/known-bad/" + ACME2 + ".json": json.dumps({"claim": ACME2}) + "\n",
        CLAIMS_MD: CLAIMS_TEXT,
    }
    for rel, text in files.items():
        write(os.path.join(repo, rel), text)
    write(os.path.join(repo, "ci", "adapter-a.py"), fill(ADAPTER, out), 0o755)
    git("add", "-A")
    git("commit", "-q", "-m", "acme: widget claims and tests")
    c1 = git("rev-parse", "HEAD")

    p = run([PY, "-I", CLAIMS_CHECK, "--root", repo, "--claims", os.path.join(repo, CLAIMS_MD),
             "--tests", os.path.join(repo, "tests", "test_widget.py"), "--fixtures", os.path.join(repo, "fixtures", "known-bad"),
             "--id-pattern", ACME_PATTERN, "--map-out", os.path.join(repo, MAP)], repo, env)
    assert p.returncode == 0, f"precondition: claims_check on the REPO: {said(p)}"
    with open(os.path.join(repo, MAP), encoding="utf-8") as f:
        cmap = json.load(f)
    for cid in (ACME1, ACME2):
        got = cmap.get("claims", {}).get(cid) or {}
        assert got.get("tests") == ["tests/test_widget.py"] and got.get("known_bad") == "fixtures/known-bad/" + cid + ".json", \
            f"precondition: the claims map entry for {cid} reads {got!r}"
    p = run([PY, "-I", WRITE_HANDOFF, "--root", repo, "--slug", "widget", "--claims-path", CLAIMS_MD,
             "--claims-commit", c1, "--test-command", HANDOFF_CMD, "--test-file", "tests/test_widget.py",
             "--test-id", TEST_IDS[0], "--test-id", TEST_IDS[1],
             "--authored-by", json.dumps({"claims": "acme-claims", "tests": "acme-tests", "review": "acme-review"}),
             "--claims-map", MAP, "--fixtures", "fixtures/known-bad", "--expect-count", "2",
             "--out", os.path.join(repo, HANDOFF)], repo, env)
    assert p.returncode == 0, f"precondition: write_handoff on the REPO: {said(p)}"
    write(os.path.join(repo, "src", "widget.py"), WIDGET_SRC.format(n=2))
    git("add", MAP, HANDOFF, "src/widget.py")
    git("commit", "-q", "-m", "acme: claims map, handoff, widget 2")
    head = git("rev-parse", "HEAD")
    assert re.fullmatch(r"[0-9a-f]{40}", head), f"HEAD {head!r}"
    assert git("status", "--porcelain") == "", "the REPO tree is not clean after commit 2"
    write(os.path.join(out, "head"), head + "\n")
    p = run([PY, "-I", CHECK_HANDOFF, "--root", repo, HANDOFF], repo, env)
    obj = one_object(p.stdout) or {}
    assert p.returncode == 0 and obj.get("ok") is True and obj.get("claims_map") == "ok" and obj.get("fixtures") == "ok", \
        f"precondition: check_handoff on the REPO: {said(p)}"
    assert INTERPRETER_RE.fullmatch(os.path.basename(PY)), f"interpreter {os.path.basename(PY)!r} fails INTERPRETER_RE"

    missing = [os.path.basename(x) for x in (ig, cg) if not os.path.isfile(x)]
    assert not missing, f"no such file: {', '.join(missing)} (T6, T7: the build adds them)"

    p = run([PY, "-I", ig, "drive", "--repo", repo, "--tier", "A"], cwd, env)
    assert p.returncode == 0, f"T6: infra_gate.py drive --tier A: {said(p)}, want exit 0"
    infra = [r for r in gate_rows(repo) if r.get("stage") == "infra:runner-a"]
    assert len(infra) == 2, f"T6: {len(infra)} infra:runner-a rows after IG, want 2"

    p = run([PY, "-I", target, "--repo", repo, "--slug", "widget", "link", "--from", "element:E-1",
             "--to", "requirement:R-1"], cwd, env)
    assert p.returncode == 0, f"ledger.py link E-1 under widget: {said(p)}"
    p = run([PY, "-I", target, "--repo", repo, "--slug", "widget", "pills"], cwd, env)
    assert p.returncode == 0 and same(one_object(p.stdout), LIVE_BEFORE), \
        f"before CG, `ledger.py --repo REPO --slug widget pills`: {said(p)}, want {LIVE_BEFORE}"

    p = run([PY, "-I", cg, "drive", "--repo", repo, "--slug", "widget", "--handoff", HANDOFF, "--tier", "A"], cwd, env)
    assert p.returncode == 0, f"T7: codebase_gate.py drive --tier A: {said(p)}, want exit 0"
    cb = [r for r in gate_rows(repo) if r.get("stage") == "codebase"]
    want_row = {"slug": "widget", "stage": "codebase", "status": "pass", "checker": "codebase_gate.py", "model": None}
    assert len(cb) == 1 and same({k: cb[0][k] for k in want_row if k in cb[0]}, want_row), \
        f"T7 (E4): codebase rows after CG {cb!r}, want one row {want_row}"

    p = run([PY, "-I", target, "--repo", repo, "--slug", "widget", "pills"], cwd, env)
    assert p.returncode == 0 and same(one_object(p.stdout), LIVE_AFTER), \
        f"T8: after CG's pass row, `ledger.py --repo REPO --slug widget pills`: {said(p)}, want {LIVE_AFTER}"
    p = run([PY, "-I", lg0, "--repo", repo, "--slug", "widget", "pills"], cwd, env)
    assert p.returncode == 0 and same(one_object(p.stdout), LIVE_BEFORE), \
        f"calibration: LG0 on the same REPO must still read verified false: {said(p)}"


def test_C_CODE_08_live_repo_codebase_pass_turns_pill(x0):
    """@claim C-CODE-08 (B_o): T7 then T8 in a live REPO. After CG's pass row for slug widget, with
    E-1 linked under widget, `ledger.py --repo REPO --slug widget pills` reads verified true; before
    CG it reads false, and LG0 on the same REPO still reads false (the base rule says no)."""
    assert FX_PROBLEM is None, FX_PROBLEM
    assert not x0["problems"], x0["problems"]
    top = os.path.realpath(tempfile.mkdtemp(prefix="acme-live-"))
    try:
        live_case(top, IG, CG, TARGET, x0["ledger"])
    finally:
        shutil.rmtree(top, ignore_errors=True)


# The stand-ins for IG (T6) and CG (T7) that the B_o machinery check uses. They write the rows the real
# scripts will write, through the base ledger's API; they never stand in for the pill.
STUB_IG = '''import argparse
import sys

sys.path.insert(0, @LG0DIR@)
import ledger

ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
d = sub.add_parser("drive")
d.add_argument("--repo", required=True)
d.add_argument("--tier", required=True)
a = ap.parse_args()
L = ledger.Ledger(a.repo)
for _ in range(2):
    L.gate("acme", "infra:runner-a", "infra_gate.py", "pass", [])
'''
STUB_CG = '''import argparse
import sys

sys.path.insert(0, @LG0DIR@)
import ledger

ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
d = sub.add_parser("drive")
d.add_argument("--repo", required=True)
d.add_argument("--slug", required=True)
d.add_argument("--handoff", required=True)
d.add_argument("--tier", required=True)
a = ap.parse_args()
ledger.Ledger(a.repo).gate(a.slug, "codebase", "codebase_gate.py", "pass", [])
'''


def test_C_CODE_08_live_repo_check_reads_green_and_red_with_stub_gates(x0):
    """@claim C-CODE-08 (B_o machinery): the live-REPO check can say yes and no before the build lands.
    With stub IG and CG that write their rows through the base ledger's API, the live case reads green
    for the sample, and red for the base ledger and for a pill left at `ship` (at T8) and for a
    fail-open pill (before CG). So the real B_o can turn green once the build lands, and it reads red
    for the faults that reach this level. The stubs stand in for IG and CG only, never for the pill."""
    assert FX_PROBLEM is None, FX_PROBLEM
    assert not x0["problems"], x0["problems"]
    top = os.path.realpath(tempfile.mkdtemp(prefix="acme-stubs-"))
    try:
        stubs = {}
        for name, text in (("infra_gate.py", STUB_IG), ("codebase_gate.py", STUB_CG)):
            stubs[name] = os.path.join(top, name)
            write(stubs[name], text.replace("@LG0DIR@", json.dumps(x0["dir"])))
        by_name = {m["name"]: m for m in mutant_list()}
        runs = [
            ("the sample", sample_file(x0), None),
            ("the base ledger", x0["ledger"], "T8: after CG's pass row"),
            ("read-left-at-ship", mutant_file(x0, by_name["read-left-at-ship"]), "T8: after CG's pass row"),
            ("fail-open-no-row", mutant_file(x0, by_name["fail-open-no-row"]), "before CG, "),
        ]
        problems = []
        for label, path, want in runs:
            live = os.path.realpath(tempfile.mkdtemp(prefix="acme-live-", dir=top))
            err = None
            try:
                live_case(live, stubs["infra_gate.py"], stubs["codebase_gate.py"], path, x0["ledger"])
            except AssertionError as e:
                err = str(e)
            if want is None and err is not None:
                problems.append(f"{label}: the live case should read green with stub gates, got {err[:300]!r}")
            elif want is not None and (err is None or want not in err):
                problems.append(f"{label}: the live case should read red with {want!r}, got {err and err[:300]!r}")
        assert not problems, "\n".join(problems)
    finally:
        shutil.rmtree(top, ignore_errors=True)
