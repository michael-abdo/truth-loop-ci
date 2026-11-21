"""Gate-flag lane: tests for C-INFRA-01, C-INFRA-02 and C-INFRA-03 (docs/specs/infra-codebase-claims.md).

@claim C-INFRA-01  gate_phase.py without --checker-name answers byte for byte as GP0 (four masks only) and leaves
                   the same file names under .truth/.
@claim C-INFRA-02  --checker-name N on an infra:<r> checker run names the row and the answer, keeps the checker
                   argv as the tail after the first --, and leaves every other answer key and row field as the
                   GP0 twin run without the flag; N and <r> range over every character the name pattern allows.
@claim C-INFRA-03  every misuse of --checker-name exits 2 with no stdout and GP0's usage text first, then exactly
                   one refusal line that starts `gate_phase.py: error: ` (naming the flag for rows 03a-03p); the
                   ledger bytes (jsonl, db, the file names under .truth/) stay unchanged and no checker spawns.

Names (claims 0.1): GP = the gate_phase.py under test (test_gate_phase.SCRIPT, so GATE_PHASE_SCRIPT points it at
a mutated copy); GP0 = `git show a142b02:./gate_phase.py` beside that commit's ledger.py and pipeline_config.py,
each sha256 pinned below. A failed git show or a digest mismatch reads red, never a skip (R17: the oracle never
comes from the working tree). GP0's usage and -h texts come out of that base text through ast, never from a run.

REPO (claims 0.2): steps 1-4 and 7 are built here (files, commit 1, widget returns 2, commit 2). Steps 5, 6 and 8
(claims map, handoff, check_handoff precondition) stay out: gate_phase.py and pipeline_config.py never read the
map or the handoff. Twins are copies of one template repo at equal-length paths (t0/repo, t1/repo), so a byte that
differs between twins comes from the code or from the masked fields. Seeds always run GP0 on both twins.

Stub (claims 0.3): ci/adapter-a.py is the only fake, at the system boundary (the checker). Its first act appends
one line to <out>/spawned (the no-spawn marker); it logs its argv to <out>/adapter.log, refuses any extra
argument with exit 2, and answers `canary <proof>` and `run --commit C --test-command T --ids-file F`.

Known-bad (R6): the three fixtures under fixtures/known-bad/ (C-INFRA-01, -02 and -03, each `<id>.gate-flag.json`).
Each `known_bad` test builds a pair that satisfies the claim from GP0 alone (test-only, so green today and after
the build), proves the claim's check reads it clean, then applies every perturbation the case lists under
must_read_red and proves the check reads each one red. Row 03n has no GP0 refusal that reads clean (GP0 echoes the
raw value), so its clean pair is GP0's own run with the text after the usage rewritten into one refusal line.

Mutation sweep (R18, claims 0.5): SAMPLE = GP0's text plus the edits of SAMPLE_BUILD, a reference build written
from the claims (test-only, never shipped, never the build). Every fixture mutant (`mutants` and `extra_mutants`)
is a find -> replace patch over the SAMPLE. patch_once refuses a find that hits nothing or twice (PatchMiss): that
reads as an error, never as a kill. A patched copy keeps the name gate_phase.py, sits beside GP0's pinned
ledger.py and pipeline_config.py, and runs through the same row functions the real tests use (row01, row02, row03
and the pair and B_o rows). Null-target: a patch that hits nothing reads as an error on every row, and GP0 itself
(no flag at all) reads red on every new-behavior row. Null-oracle: the oracle swapped for the code under test reads
clean on a self-comparison but red through oracle_problems, and a mask that blanks too much reads red through
mask_problems. A subject that dies in a traceback, on a row or on its control run, reads as an error (CRASH), never as
a kill: a run that crashed proves nothing about the claim. The PC read of C-INFRA-02 runs the working tree's
pipeline_config.py, so it stays red until the adapter lane's build exists as well; it has no SAMPLE and no mutant here.

Doc pins: test_doc_pins_hold (CFG_A and the digest rows of the doc equal the code's and git's) and
test_doc_pins_claim_section (each B_f line names its fixture file, every fixture mutant in file order and the row
range of the cases; each Check block names exactly the cases and every form row) tie the claim text to the tests.

Run from the repo root:
  nice -n 19 python3 -m pytest -q plugins/truth-loop/skills/pipeline/scripts/test_gate_phase_checker_name.py \
      -p no:cacheprovider --basetemp=<a fresh temp folder of your own>
"""
from __future__ import annotations

import ast
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_gate_phase as tgp  # noqa: E402  the locked module beside this file: its helpers, never its tests by name
from test_gate_phase import plugin_ledger_untouched  # noqa: E402,F401  suite-wide guard: the plugin ledger stays

HERE = tgp.HERE
TIMEOUT = tgp.TIMEOUT
PY = tgp.PY
GP = tgp.SCRIPT
PC = os.path.join(HERE, "pipeline_config.py")
BASE_COMMIT = "a142b02"
BASE_DIGESTS = {
    "gate_phase.py": "a1f2f8f885492925ac56391cbb3a5fdd27287c29ebcebae610bda6a956360f42",
    "ledger.py": "99569646161704bbbafed61fea01ecea373dd11560e937ed6cdb0a2afb418c70",
    "pipeline_config.py": "ed84a37e45616b5fdc9557c41e85f29cc6cbf42ac86ef211cf533e1b0c3791b6",
}
NAME_RE = re.compile(r"[a-z0-9][a-z0-9._-]*")
FLAG = "--checker-name"
ERR_PREFIX = "gate_phase.py: error: "
MASK = "@MASK@"
ABSENT = "<absent>"
ID1, ID2, ID3 = "C-INFRA-01", "C-INFRA-02", "C-INFRA-03"
PLUGIN = tgp.PLUGIN
DOC = os.path.join(PLUGIN, "docs", "specs", "infra-codebase-claims.md")


def load_fixture(claim):
    with open(os.path.join(tgp.FIX, f"{claim}.gate-flag.json"), encoding="utf-8") as f:
        fx = json.load(f)
    assert fx["claim"] == claim and fx["lane"] == "gate-flag", (claim, fx.get("claim"), fx.get("lane"))
    return fx


FX1 = load_fixture(ID1)
FX2 = load_fixture(ID2)
FX3 = load_fixture(ID3)
CASES1 = sorted(FX1["cases"])
CASES2 = sorted(FX2["cases"])
CASES3 = [(cid, "") for cid in sorted(FX3["cases"])] + [
    (cid, form) for cid in sorted(FX3["cases"]) for form in sorted(FX3["cases"][cid].get("forms") or {})]
IDS3 = [cid + ("-" + form if form else "") for cid, form in CASES3]
ROWS1, ROWS2, ROWS3 = list(CASES1), list(CASES2), list(IDS3)


def mutant_list(fx):
    """Every fixture mutant of a claim in file order: `mutants` (the ones the doc's B_f line names) first."""
    return list(fx["mutants"]) + list(fx.get("extra_mutants") or [])


ALL_MUTANTS = mutant_list(FX1) + mutant_list(FX2) + mutant_list(FX3)
SAMPLE_PATCHES = {m["id"]: m["edits"] for m in ALL_MUTANTS}
PATCH_ROWS = {m["id"]: list(m["rows"]) for m in ALL_MUTANTS}
PATCH_CONTAINS = {m["id"]: m["problem_contains"] for m in ALL_MUTANTS}
PID1, PID2, PID3 = ([m["id"] for m in mutant_list(fx)] for fx in (FX1, FX2, FX3))
ALL_ROWS = ROWS1 + ROWS2 + ROWS3


# ---------------------------------------------------------------- GP0: the pinned base, never the working tree

def base_bytes(name):
    git = shutil.which("git")
    assert git is not None, "git absent from PATH: red, never a skip"
    p = subprocess.run([git, "-C", HERE, "show", f"{BASE_COMMIT}:./{name}"], capture_output=True, timeout=TIMEOUT)
    assert p.returncode == 0, f"git show {BASE_COMMIT}:./{name}: exit {p.returncode} {p.stderr[-300:]!r}"
    digest = hashlib.sha256(p.stdout).hexdigest()
    assert digest == BASE_DIGESTS[name], f"GP0 base {name}: sha256 {digest}, pinned {BASE_DIGESTS[name]}"
    return p.stdout


def base_constant(text, name):
    """A module-level string constant of GP0's text (USAGE, HELP), evaluated from the AST: string and number
    literals, plain f-strings and + over constants defined before it. Never imports or runs the code."""
    env = {}

    def value(node):
        if isinstance(node, ast.Constant) and type(node.value) in (str, int, float):
            return node.value
        if isinstance(node, ast.Name) and node.id in env:
            return env[node.id]
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return value(node.left) + value(node.right)
        if isinstance(node, ast.JoinedStr):
            parts = []
            for part in node.values:
                if isinstance(part, ast.FormattedValue) and part.conversion == -1 and part.format_spec is None:
                    parts.append(format(value(part.value)))
                elif isinstance(part, ast.Constant) and isinstance(part.value, str):
                    parts.append(part.value)
                else:
                    raise ValueError(ast.dump(part)[:120])
            return "".join(parts)
        raise ValueError(ast.dump(node)[:120])

    for st in ast.parse(text).body:
        if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name):
            try:
                env[st.targets[0].id] = value(st.value)
            except ValueError:
                pass
    assert name in env, f"GP0 holds no plain string constant {name}"
    return env[name]


@pytest.fixture(scope="session")
def base0(tmp_path_factory):
    """GP0's folder: gate_phase.py, ledger.py and pipeline_config.py exactly as a142b02 holds them."""
    d = tmp_path_factory.mktemp("gp0")
    for name in BASE_DIGESTS:
        (d / name).write_bytes(base_bytes(name))
    text = (d / "gate_phase.py").read_text(encoding="utf-8")
    return {"dir": str(d), "gp": str(d / "gate_phase.py"), "text": text, "usage": base_constant(text, "USAGE"),
            "help": base_constant(text, "HELP")}


def oracle_problems(base):
    """R17 on one oracle folder: GP0 is the git-show copy with each digest pinned, the script a run uses is that
    folder's gate_phase.py, the folder sits outside the working tree, and GP0's usage and -h texts never name the
    flag. An oracle swapped for the code under test (or for any patched copy) fails here. Prefix ORACLE:."""
    p = []
    for name, digest in BASE_DIGESTS.items():
        got = hashlib.sha256(read_or_none(os.path.join(base["dir"], name)) or b"").hexdigest()
        if got != digest:
            p.append(f"ORACLE: {name} in the oracle folder has sha256 {got[:16]}, pinned {digest[:16]}")
    if hashlib.sha256(base["text"].encode("utf-8")).hexdigest() != BASE_DIGESTS["gate_phase.py"]:
        p.append("ORACLE: the oracle text (usage and -h come from it) is not GP0's gate_phase.py")
    if os.path.realpath(base["gp"]) != os.path.realpath(os.path.join(base["dir"], "gate_phase.py")):
        p.append(f"ORACLE: the oracle script {base['gp']} is not gate_phase.py of the oracle folder")
    plugin = os.path.realpath(PLUGIN)
    if os.path.commonpath([os.path.realpath(base["dir"]), plugin]) == plugin:
        p.append("ORACLE: the oracle folder sits inside the working tree")
    if FLAG in base["usage"] or FLAG in base["help"]:
        p.append("ORACLE: the oracle's usage or -h text names --checker-name")
    if not base["help"].startswith(base["usage"]):
        p.append("ORACLE: the oracle's -h text no longer starts with its usage text")
    return p


# ---------------------------------------------------------------- the claims doc: the pins the tests read from it

DIGEST_RE = re.compile(r"^\| `([a-z_.]+\.(?:py|js))` \| ([0-9]+) \| `([0-9a-f]{64})` \|$", re.M)
CFG_A_HEAD = "CFG_A:\n\n```toml\n"


def doc_text():
    with open(DOC, encoding="utf-8") as f:
        return f.read()


def digest_table(text):
    return {m.group(1): (int(m.group(2)), m.group(3)) for m in DIGEST_RE.finditer(text)}


def digest_problem(name, data, table):
    """None when the bytes match the doc's digest row for that file, else the reason they do not."""
    if name not in table:
        return f"{name}: no row in the doc's digest table"
    lines, sha = table[name]
    got = (data.count(b"\n"), hashlib.sha256(data).hexdigest())
    if got != (lines, sha):
        return f"{name}: {got[0]} lines sha256 {got[1]}, the doc pins {lines} lines sha256 {sha}"
    return None


def claim_section(text, cid):
    head = f"\n#### {cid} "
    start = text.index(head)
    end = text.find("\n#### ", start + len(head))
    return text[start:end if end != -1 else len(text)]


def bf_line(section):
    lines = [ln for ln in section.splitlines() if ln.startswith("**B_f.**")]
    assert len(lines) == 1, f"one B_f line per claim, got {len(lines)}"
    return lines[0]


def bf_names(section):
    line = bf_line(section)
    for lead in ("mutants: ", "mutant: "):
        if lead in line:
            tail = line.split(lead, 1)[1].replace("`", "")
            assert tail.endswith("."), tail
            return tail[:-1].split("; ")
    raise AssertionError(f"no mutant list in {line!r}")


def bf_file(section):
    m = re.match(r"\*\*B_f\.\*\* `([^`]+)`", bf_line(section))
    assert m, bf_line(section)
    return m.group(1)


def doc_cfg_a(text):
    start = text.index(CFG_A_HEAD) + len(CFG_A_HEAD)
    return text[start:text.index("```", start)]


# ---------------------------------------------------------------- REPO (claims 0.2) and the stub (claims 0.3)

CFG_A = (
    'schema = "truth-pipeline-config/1"\n'
    "[project]\n"
    'slug = "acme"\n'
    'tiers = { A = ["core"], B = ["collection"], C = ["interfaces"] }\n'
    "[tests]\n"
    'command = "python3 -m pytest -q tests"\n'
    "[runners.local]\n"
    'kind = "local"\n'
    'data = "synthetic"\n'
    "proof = []\n"
    "[runners.runner-a]\n"
    'kind = "ci-hosted"\n'
    'data = "synthetic"\n'
    'workflow = "ci/runner-a.yml"\n'
    'adapter = "ci/adapter-a.py"\n'
    'proof = ["red-canary", "kill-shard"]\n'
    "[gates]\n"
    'codebase = { A = "runner-a", B = "runner-a", C = "local" }\n'
)

TEST_WIDGET = '''import os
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

RUN_TESTS = '''"""The local test stub of claims 0.2: one all-pass result object."""
import json
import sys

print(json.dumps({"schema": "truth-run-result/1", "results": {}, "env_error": False}))
sys.exit(0)
'''

WIDGET_CLAIMS = (
    "# acme widget claims\n\n"
    "#### C-ACME-01 the widget answers at least 1\n\n"
    "widget() >= 1.\n\n"
    "#### C-ACME-02 the widget answers less than 10\n\n"
    "widget() < 10.\n"
)

STUB = r'''#!@PY@
"""The adapter stub of claims 0.3 (test text only)."""
import json
import os
import sys
import time

OUT = @OUT@
CANARY = @CANARY@
RUN = @RUN@

with open(os.path.join(OUT, "spawned"), "a") as f:
    f.write("1\n")
args = sys.argv[1:]
ids = None
if args[:1] == ["run"] and "--ids-file" in args[:-1]:
    try:
        with open(args[args.index("--ids-file") + 1], encoding="utf-8") as f:
            ids = [ln for ln in f.read().split("\n") if ln]
    except OSError:
        ids = None
with open(os.path.join(OUT, "adapter.log"), "a") as f:
    f.write(json.dumps({"argv": args, "cwd": os.getcwd(), "ids": ids,
                        "git_env": sorted(k for k in os.environ if k.startswith("GIT_"))}) + "\n")


def refuse(extra):
    sys.stderr.write("adapter-a.py: error: unrecognized arguments: " + " ".join(extra) + "\n")
    sys.exit(2)


if args[:1] == ["canary"]:
    if len(args) != 2:
        refuse(args[2:])
    proof = args[1]
    if CANARY == "yes":
        print(f"canary {proof}: ok")
        sys.exit(0)
    if CANARY == "no-red":
        print("canary red-canary: runner said no")
        sys.exit(1)
    if CANARY == "hang":
        time.sleep(30)
        sys.exit(0)
    if CANARY == "edit-during":
        with open(os.path.join("ci", "runner-a.yml"), "a") as f:
            f.write("# edited\n")
        print(f"canary {proof}: ok")
        sys.exit(0)
    sys.exit(0)
if args[:1] == ["run"]:
    if len(args) != 7 or args[1] != "--commit" or args[3] != "--test-command" or args[5] != "--ids-file":
        refuse(args[1:])
    print(json.dumps({"schema": "truth-run-result/1", "commit": args[2], "results": {i: "pass" for i in ids or []},
                      "env_error": False, "merged": True, "shards": 2}, separators=(",", ":")))
    sys.exit(3 if RUN == "exit-3" else 0)
refuse(args)
'''

TEMPLATE_MODES = {"yes": ("yes", "all-pass"), "exit-3": ("yes", "exit-3"), "hang": ("hang", "all-pass")}


def put(path, text, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    if mode is not None:
        os.chmod(path, mode)


def git_run(home, *args):
    git = shutil.which("git")
    assert git is not None, "git absent from PATH: red, never a skip"
    env = {"PATH": os.environ.get("PATH", ""), "HOME": home, "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}
    p = subprocess.run([git, *args], capture_output=True, timeout=TIMEOUT, env=env)
    assert p.returncode == 0, f"git {' '.join(args)}: exit {p.returncode} {p.stderr[-300:]!r}"
    return p.stdout.decode("utf-8").strip()


def build_template(root, mode):
    """One template (claims 0.2 steps 1-4 and 7): REPO, its out folder, its ids file and a report file."""
    canary, run = TEMPLATE_MODES[mode]
    repo, out, home = (os.path.join(root, x) for x in ("repo", "out", "home"))
    os.makedirs(out)
    os.makedirs(home)
    ids, report = os.path.join(root, "ids.txt"), os.path.join(root, "report.txt")
    put(ids, "tests/test_widget.py::test_C_ACME_01_widget\ntests/test_widget.py::test_C_ACME_02_widget\n")
    put(report, "verdict: pass\nthe widget reads fine\n")
    git_run(home, "init", "-q", "-b", "main", repo)
    for key, val in (("user.name", "acme"), ("user.email", "acme@example.invalid"), ("commit.gpgsign", "false")):
        git_run(home, "-C", repo, "config", key, val)
    files = {
        ".truth/pipeline.toml": CFG_A,
        "ci/runner-a.yml": "name: runner-a\n",
        "src/widget.py": "def widget():\n    return 1\n",
        "tests/test_widget.py": TEST_WIDGET,
        "tools/run-tests.py": RUN_TESTS,
        "fixtures/known-bad/C-ACME-01.json": '{"claim": "C-ACME-01"}\n',
        "fixtures/known-bad/C-ACME-02.json": '{"claim": "C-ACME-02"}\n',
        "docs/specs/widget-claims.md": WIDGET_CLAIMS,
    }
    for rel, text in files.items():
        put(os.path.join(repo, rel), text)
    stub = (STUB.replace("@PY@", PY).replace("@OUT@", repr(out)).replace("@CANARY@", repr(canary))
            .replace("@RUN@", repr(run)))
    put(os.path.join(repo, "ci", "adapter-a.py"), stub, 0o755)
    git_run(home, "-C", repo, "add", "-A")
    git_run(home, "-C", repo, "commit", "-q", "-m", "acme: widget 1")
    put(os.path.join(repo, "src", "widget.py"), "def widget():\n    return 2\n")
    git_run(home, "-C", repo, "commit", "-q", "-am", "acme: widget 2")
    return {"repo": repo, "out": out, "home": home, "ids": ids, "report": report}


@pytest.fixture(scope="session")
def templates(tmp_path_factory):
    made = {}

    def get(mode):
        if mode not in made:
            made[mode] = build_template(str(tmp_path_factory.mktemp(f"tmpl-{mode}")), mode)
        return made[mode]
    return get


def make_twin(tmpl, dest, chmod=None):
    shutil.copytree(tmpl["repo"], dest, symlinks=True)
    for rel, mode in (chmod or {}).items():
        os.chmod(os.path.join(dest, rel), int(mode, 8))
    return os.path.realpath(dest)


def head_of(argv):
    return list(argv[:argv.index("--")]) if "--" in argv else list(argv)


def tail_of(argv):
    return list(argv[argv.index("--") + 1:]) if "--" in argv else []


def inputs_of(argv):
    head = head_of(argv)
    return [head[i + 1] for i in range(len(head) - 1) if head[i] == "--input"]


def names_flag_in_head(argv):
    return any(t == FLAG or t.startswith(FLAG + "=") for t in head_of(argv))


def drop_once(argv, toks):
    head = head_of(argv)
    for i in range(len(head) - len(toks) + 1):
        if head[i:i + len(toks)] == list(toks):
            return list(argv[:i]) + list(argv[i + len(toks):])
    raise AssertionError(f"{toks} not found before the first -- of {argv}")


def fill(argv, twin, tmpl):
    """Exact whole-token replace of the fixture placeholders; @H@/@S@ are computed right before the run."""
    vals = {"@REPO@": twin, "@ADAPTER@": os.path.join(twin, "ci", "adapter-a.py"), "@IDS@": tmpl["ids"],
            "@REPORT@": tmpl["report"]}
    if "@C@" in argv:
        vals["@C@"] = git_run(tmpl["home"], "-C", twin, "rev-parse", "HEAD")
    if "@H@" in argv or "@S@" in argv:
        vals["@H@"], vals["@S@"] = tgp.expect_values(twin, inputs_of(argv))
    out = [vals.get(t, t) for t in argv]
    left = [t for t in out if re.fullmatch(r"@[A-Z]+@", t)]
    assert not left, f"placeholders left unfilled: {left}"
    return out


def read_or_none(path):
    try:
        with open(path, "rb") as f:
            return f.read()
    except FileNotFoundError:
        return None


def ledger_state(repo):
    """The ledger bytes of claims 0.1: .truth/ledger.jsonl, .truth/ledger.db and the sorted names of .truth/."""
    truth = os.path.join(repo, ".truth")
    return {"jsonl": read_or_none(tgp.jsonl_path(repo)), "db": read_or_none(tgp.db_path(repo)),
            "names": sorted(os.listdir(truth)) if os.path.isdir(truth) else None}


def lines_of(path):
    b = read_or_none(path)
    return [] if b is None else b.decode("utf-8", "replace").splitlines()


def run_script(script, argv, twin, tmpl, work):
    """One run (claims 0.4): python3 -I, a fresh cwd, HOME and TMPDIR; one try within 60 s, never a retry."""
    dirs = {x: os.path.join(work, x) for x in ("cwd", "home", "tmp")}
    for d in dirs.values():
        os.makedirs(d)
    env = {"PATH": os.environ.get("PATH", ""), "HOME": dirs["home"], "TMPDIR": dirs["tmp"],
           "XDG_CACHE_HOME": os.path.join(dirs["home"], ".cache")}
    spawned, log = os.path.join(tmpl["out"], "spawned"), os.path.join(tmpl["out"], "adapter.log")
    n_spawned, n_log = len(lines_of(spawned)), len(lines_of(log))
    before = ledger_state(twin)
    p = subprocess.run([PY, "-I", script, *argv], cwd=dirs["cwd"], env=env, capture_output=True, timeout=TIMEOUT)
    after = ledger_state(twin)
    return {"exit": p.returncode, "stdout": p.stdout, "stderr": p.stderr, "jsonl": after["jsonl"],
            "after": {"db": after["db"], "names": after["names"]}, "before": before,
            "spawned": len(lines_of(spawned)) - n_spawned,
            "adapter_argv": [json.loads(ln)["argv"] for ln in lines_of(log)[n_log:]],
            "repo": twin, "argv": argv}


def twin_runs(case, base0, side0, side1, templates, tmp):
    """Two twins of the case's template; each is seeded by GP0 when the case asks, then runs its side once."""
    st = case["setup"]
    tmpl = templates(st["template"])
    obs = []
    for i, (script, argv) in enumerate((side0, side1)):
        twin = make_twin(tmpl, os.path.join(tmp, f"t{i}", "repo"), st.get("chmod"))
        if st.get("seed"):
            seed = run_script(base0["gp"], fill(st["seed"], twin, tmpl), twin, tmpl, os.path.join(tmp, f"seed{i}"))
            assert seed["exit"] == 0, f"seed run (GP0) on twin {i}: exit {seed['exit']} {seed['stderr'][-300:]!r}"
        obs.append(run_script(script, fill(argv, twin, tmpl), twin, tmpl, os.path.join(tmp, f"run{i}")))
    return obs


# ---------------------------------------------------------------- reading an observation

def gate_rows(data):
    out = []
    for ln in (data or b"").decode("utf-8", "replace").split("\n"):
        try:
            rec = json.loads(ln)
        except ValueError:
            continue
        if isinstance(rec, dict) and rec.get("op") == "gate":
            out.append(rec)
    return out


def new_rows(o):
    return gate_rows(o["jsonl"])[len(gate_rows(o["before"]["jsonl"])):]


def answer_of(o):
    try:
        obj = json.loads(o["stdout"].decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None
    return obj if isinstance(obj, dict) else None


def last_line(stderr_bytes):
    """The last stderr line: the text must end with a newline, and the line is the one before that newline."""
    text = stderr_bytes.decode("utf-8", "replace")
    if not text.endswith("\n"):
        return None
    return text[:-1].split("\n")[-1]


def expect_problems(who, o, exp, base=None, row_checker=None):
    """The fixture row's own expectations: a setup that breaks both sides alike never reads as equal-and-clean."""
    p = []
    if o["exit"] != exp["exit"]:
        p.append(f"{who}: exit {o['exit']}, want {exp['exit']} ({last_line(o['stderr'])!r})")
    rows = new_rows(o)
    if "rows" in exp and len(rows) != exp["rows"]:
        p.append(f"{who}: {len(rows)} new row(s), want {exp['rows']}")
    want_row = dict(exp.get("row") or {})
    if row_checker is not None and "checker" in want_row:
        want_row["checker"] = row_checker
    row = rows[-1] if rows else {}
    for k, v in want_row.items():
        if row.get(k, ABSENT) != v:
            p.append(f"{who}: row {k} {row.get(k, ABSENT)!r}, want {v!r}")
    if "report_starts" in exp:
        rep = row.get("report")
        if not (isinstance(rep, str) and rep.startswith(exp["report_starts"])):
            p.append(f"{who}: row report {str(rep)[:80]!r} does not start {exp['report_starts']!r}")
    if "answer" in exp or "checker" in exp or exp.get("checker_is_r2"):
        ans = answer_of(o)
        if ans is None:
            p.append(f"{who}: stdout is no JSON object: {o['stdout'][:200]!r}")
        else:
            for k, v in (exp.get("answer") or {}).items():
                if ans.get(k, ABSENT) != v:
                    p.append(f"{who}: answer {k} {ans.get(k, ABSENT)!r}, want {v!r}")
            ch = ans.get("checker")
            if "checker" in exp and exp["checker"] is None and ch is not None:
                p.append(f"{who}: answer checker {ch!r}, want null")
            for k, v in (exp.get("checker") or {}).items():
                got = ch.get(k, ABSENT) if isinstance(ch, dict) else ABSENT
                if got != v:
                    p.append(f"{who}: answer checker.{k} {got!r}, want {v!r}")
            if exp.get("checker_is_r2") and not (isinstance(ch, dict) and set(ch) == set(tgp.CHECKER_KEYS_R2)):
                p.append(f"{who}: answer checker keys {sorted(ch) if isinstance(ch, dict) else ch!r}, "
                         f"want {sorted(tgp.CHECKER_KEYS_R2)}")
    if exp.get("stdout_empty") and o["stdout"] != b"":
        p.append(f"{who}: stdout {o['stdout'][:120]!r}, want empty")
    if "last_line" in exp and last_line(o["stderr"]) != exp["last_line"]:
        p.append(f"{who}: last stderr line {last_line(o['stderr'])!r}, want {exp['last_line']!r}")
    if exp.get("err_is_help") and o["stderr"].decode("utf-8", "replace") != base["help"]:
        p.append(f"{who}: stderr is not GP0's -h text: {o['stderr'][:120]!r}")
    if "spawned" in exp and (o["spawned"] > 0) != exp["spawned"]:
        p.append(f"{who}: spawned {o['spawned'] > 0}, want {exp['spawned']}")
    if "adapter_argv" in exp:
        got = o["adapter_argv"][-1] if o["adapter_argv"] else None
        if got != exp["adapter_argv"]:
            p.append(f"{who}: the checker got argv {got!r}, want {exp['adapter_argv']!r}")
    return p


# ---------------------------------------------------------------- the claims' checks (pure: they return problems)

AT_RE = re.compile(rb'"at": "\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}"')
SECONDS_RE = re.compile(rb'"seconds": -?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?')
STAMP_RE = re.compile(rb'"input_stamp": "[^"\\]*"')
AT_TEXT = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")


def repo_forms(repo):
    return sorted({os.path.realpath(repo), os.path.abspath(repo)}, key=len, reverse=True)


def mask01(data, repo):
    """C-INFRA-01's masks on one stream: the twin's repo path -> @REPO@, the row field at, checker.seconds and
    input_stamp. Each regex names its field, so no other byte is blanked."""
    if data is None:
        return None
    for form in repo_forms(repo):
        data = data.replace(form.encode("utf-8"), b"@REPO@")
    data = AT_RE.sub(b'"at": "@AT@"', data)
    data = SECONDS_RE.sub(b'"seconds": "@SECONDS@"', data)
    return STAMP_RE.sub(b'"input_stamp": "@STAMP@"', data)


def first_diff(a, b):
    i = next((n for n, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return i, a[max(0, i - 40):i + 40], b[max(0, i - 40):i + 40]


def check_01(o0, o1, mask=mask01):
    """C-INFRA-01 on one corpus row: GP0's run o0 and GP's run o1 on twins give equal exit, stdout, stderr and
    .truth/ledger.jsonl bytes after the masks and leave the same file names under .truth/ (names are never masked),
    and GP's stderr names --checker-name only where GP0's does."""
    p = []
    if o1["exit"] != o0["exit"]:
        p.append(f"exit {o1['exit']} differs from GP0's exit {o0['exit']}")
    for part in ("stdout", "stderr", "jsonl"):
        a, b = mask(o0[part], o0["repo"]), mask(o1[part], o1["repo"])
        if a == b:
            continue
        if a is None or b is None:
            p.append(f"{part} differs from GP0 after masks: GP0 {'none' if a is None else len(a)} bytes, "
                     f"GP {'none' if b is None else len(b)} bytes")
        else:
            i, x, y = first_diff(a, b)
            p.append(f"{part} differs from GP0 after masks at byte {i}: GP0 {x!r} / GP {y!r}")
    if o1["after"]["names"] != o0["after"]["names"]:
        p.append(f".truth/ names differ from GP0's: GP0 {o0['after']['names']}, GP {o1['after']['names']}")
    if FLAG.encode() in o1["stderr"] and FLAG.encode() not in o0["stderr"]:
        p.append("GP's stderr names --checker-name: its usage or -h text is no longer GP0's")
    return p


def mask_value(v, repo):
    if isinstance(v, str):
        for form in repo_forms(repo):
            v = v.replace(form, "@REPO@")
        return v
    if isinstance(v, list):
        return [mask_value(x, repo) for x in v]
    if isinstance(v, dict):
        out = {}
        for k, x in v.items():
            if (k == "at" and isinstance(x, str) and AT_TEXT.fullmatch(x)) or (k == "input_stamp" and isinstance(x, str)):
                out[k] = MASK
            else:
                out[k] = mask_value(x, repo)
        return out
    return v


def mask_answer02(ans, repo):
    """C-INFRA-01's masks plus checker.name; a key that is missing stays missing."""
    m = mask_value(ans, repo)
    if isinstance(m.get("checker"), dict):
        m["checker"] = {k: (MASK if k in ("seconds", "name") else v) for k, v in m["checker"].items()}
    return m


def mask_row02(row, repo):
    """C-INFRA-01's masks plus the row's checker; a field that is missing stays missing."""
    return {k: (MASK if k == "checker" else v) for k, v in mask_value(row, repo).items()}


def check_02(o0, o1, tail, name):
    """C-INFRA-02 on one row: o1 = GP with --checker-name name on an infra:<r> checker run, o0 = GP0's twin run of
    the same argv without the flag, tail = GP's argv after its first --."""
    p = []
    if o1["exit"] != o0["exit"]:
        p.append(f"exit {o1['exit']} differs from the GP0 twin's exit {o0['exit']}")
    r0, r1 = new_rows(o0), new_rows(o1)
    if len(r1) != len(r0):
        p.append(f"{len(r1)} new row(s) where the GP0 twin wrote {len(r0)}")
    for x, y in zip(r0, r1):
        if y.get("checker") != name:
            p.append(f"row checker {y.get('checker')!r}, not {name!r}")
        mx, my = mask_row02(x, o0["repo"]), mask_row02(y, o1["repo"])
        for k in sorted(set(mx) | set(my)):
            if mx.get(k, ABSENT) != my.get(k, ABSENT):
                p.append(f"row field {k}: {my.get(k, ABSENT)!r} where the GP0 twin wrote {mx.get(k, ABSENT)!r}")
    a0, a1 = answer_of(o0), answer_of(o1)
    if a0 is None or a1 is None:
        p.append(f"stdout is no JSON object (GP0 twin {o0['stdout'][:80]!r}, GP {o1['stdout'][:80]!r}, "
                 f"GP's last stderr line {last_line(o1['stderr'])!r})")
    else:
        c1 = a1.get("checker")
        if isinstance(c1, dict):
            if c1.get("name") != name:
                p.append(f"the answer's checker.name {c1.get('name')!r}, not {name!r}")
            if c1.get("argv") != tail:
                p.append(f"checker.argv {c1.get('argv')!r} is not the tail {tail!r}")
        m0, m1 = mask_answer02(a0, o0["repo"]), mask_answer02(a1, o1["repo"])
        for k in sorted(set(m0) | set(m1)):
            if m0.get(k, ABSENT) != m1.get(k, ABSENT):
                p.append(f"answer key {k}: {m1.get(k, ABSENT)!r} where the GP0 twin answered {m0.get(k, ABSENT)!r}")
    for got in o1["adapter_argv"]:
        if got != tail[1:]:
            p.append(f"the checker got argv {got!r}, not the tail {tail[1:]!r}")
    if (o1["spawned"] > 0) != (o0["spawned"] > 0):
        p.append(f"spawned {o1['spawned'] > 0} where the GP0 twin spawned {o0['spawned'] > 0}")
    return p


def check_03(o, usage0, names_flag):
    """C-INFRA-03 on one misuse row: exit 2, no stdout, GP0's usage text first on stderr, then exactly one line that
    starts `gate_phase.py: error: ` (and names --checker-name when names_flag), ledger bytes unchanged (jsonl, db
    and the file names under .truth/), no spawn."""
    p = []
    if o["exit"] != 2:
        p.append(f"exit {o['exit']}, want 2")
    if o["stdout"] != b"":
        p.append(f"stdout {o['stdout'][:120]!r}, want empty")
    err = o["stderr"].decode("utf-8", "replace")
    if not err.startswith(usage0):
        p.append(f"stderr does not start with GP0's usage text: {err[:80]!r}")
    else:
        rest = err[len(usage0):]
        if not (rest.endswith("\n") and rest.count("\n") == 1):
            p.append(f"the text after the usage is not exactly one line ({rest.count(chr(10))} line break(s)): "
                     f"{rest[:120]!r}")
    line = last_line(o["stderr"])
    if line is None or not line.startswith(ERR_PREFIX):
        p.append(f"the last stderr line {line!r} does not start {ERR_PREFIX!r}")
    if names_flag and (line is None or FLAG not in line):
        p.append(f"the last stderr line {line!r} does not name --checker-name")
    b = o["before"]
    if (o["jsonl"], o["after"]["db"], o["after"]["names"]) != (b["jsonl"], b["db"], b["names"]):
        p.append(f"ledger bytes changed (.truth/ names {b['names']} -> {o['after']['names']})")
    if o["spawned"]:
        p.append(f"the checker was spawned ({o['spawned']} no-spawn marker line(s) written)")
    return p


# ---------------------------------------------------------------- known-bad perturbations (test-only)

def edit_rows(data, fn):
    out, i = [], 0
    for ln in (data or b"").decode("utf-8").split("\n"):
        try:
            rec = json.loads(ln)
        except ValueError:
            out.append(ln)
            continue
        if isinstance(rec, dict) and rec.get("op") == "gate":
            fn(rec, i)
            i += 1
            ln = json.dumps(rec, sort_keys=True)
        out.append(ln)
    return "\n".join(out).encode("utf-8")


def edit_last_row(data, change):
    n = len(gate_rows(data))
    assert n > 0, "no gate row to perturb"
    return edit_rows(data, lambda rec, i: change(rec) if i == n - 1 else None)


def with_name(o, name):
    """Test-only: what a correct GP gives with --checker-name name, made from GP0's run without the flag: the new
    rows' checker and the answer's checker.name set to name, nothing else."""
    b = copy.deepcopy(o)
    n_before = len(gate_rows(b["before"]["jsonl"]))
    if b["jsonl"] is not None:
        b["jsonl"] = edit_rows(b["jsonl"], lambda rec, i: rec.update(checker=name) if i >= n_before else None)
    ans = answer_of(b)
    if ans is not None and isinstance(ans.get("checker"), dict):
        ans["checker"]["name"] = name
        b["stdout"] = (json.dumps(ans) + "\n").encode("utf-8")
    return b


def perturb(o, pid):
    b = copy.deepcopy(o)
    if pid == "exit+1":
        b["exit"] += 1
    elif pid == "stdout-byte":
        b["stdout"] += b"x"
    elif pid == "stderr-byte":
        b["stderr"] += b"x"
    elif pid == "jsonl-byte":
        b["jsonl"] = (b["jsonl"] or b"") + b"x"
    elif pid == "stderr-flag":
        b["stderr"] += b"  --checker-name N\n"
    elif pid in ("answer-key", "answer-name-argv0", "argv-tail-cut"):
        ans = answer_of(b)
        assert ans is not None, f"perturbation {pid} needs a JSON answer"
        if pid == "answer-key":
            ans["checker_name"] = None
        elif pid == "answer-name-argv0":
            ans["checker"]["name"] = "adapter-a.py"
        else:
            ans["checker"]["argv"] = ans["checker"]["argv"][:-1]
        b["stdout"] = (json.dumps(ans) + "\n").encode("utf-8")
    elif pid == "row-checker":
        b["jsonl"] = edit_last_row(b["jsonl"], lambda r: r.update(checker="red-canary"))
    elif pid == "row-checker-argv0":
        b["jsonl"] = edit_last_row(b["jsonl"], lambda r: r.update(checker="adapter-a.py"))
    elif pid == "row-stage-infra":
        b["jsonl"] = edit_last_row(b["jsonl"], lambda r: r.update(stage="infra"))
    elif pid == "report-prefix":
        b["jsonl"] = edit_last_row(b["jsonl"], lambda r: r.update(report="x" + (r.get("report") or "")))
    elif pid == "row-added":
        rows = gate_rows(b["jsonl"])
        extra = dict(rows[-1]) if rows else {"op": "gate", "id": 0, "slug": "acme", "stage": "spec",
                                             "checker": "x", "status": "pass"}
        extra["id"] = int(extra.get("id") or 0) + 1
        b["jsonl"] = (b["jsonl"] or b"") + (json.dumps(extra, sort_keys=True) + "\n").encode("utf-8")
    elif pid == "spawned":
        b["spawned"] += 1
    elif pid in ("last-line-no-flag", "last-line-no-prefix"):
        text = b["stderr"].decode("utf-8", "replace")
        assert text.endswith("\n"), f"perturbation {pid} needs stderr that ends with a newline"
        head, sep, last = text[:-1].rpartition("\n")
        if pid == "last-line-no-flag":
            last = last.replace(FLAG, "--x")
        else:
            last = last[len(ERR_PREFIX):] if last.startswith(ERR_PREFIX) else "x" + last
        b["stderr"] = (head + sep + last + "\n").encode("utf-8")
    elif pid == "usage-missing":
        b["stderr"] = b["stderr"][1:]
    elif pid == "db-created":
        b["after"]["db"] = (b["after"]["db"] or b"") + b"x"
    elif pid == "names-added":
        b["after"]["names"] = sorted((b["after"]["names"] or []) + ["x.tmp"])
    else:
        raise AssertionError(f"unknown perturbation {pid}")
    assert b != o, f"perturbation {pid} changed nothing"
    return b


def one_line_refusal(o, usage0, value):
    """Test-only: a refusal whose value holds a line break, as a GP writes it. GP0's argparse echoes the raw value, so
    its refusal spans two lines; this is GP0's own run with that one value written escaped, so the text after the
    usage reads as one line. Never a run of GP."""
    b = copy.deepcopy(o)
    err = b["stderr"].decode("utf-8")
    assert err.startswith(usage0), "stderr does not start with GP0's usage text"
    rest = err[len(usage0):]
    assert rest.count(value) == 1, f"{value!r} occurs {rest.count(value)} times after the usage"
    b["stderr"] = (usage0 + rest.replace(value, repr(value)[1:-1])).encode("utf-8")
    assert b["stderr"] != o["stderr"]
    return b


# ---------------------------------------------------------------- claims 0.6: the red-today pair, B_o and the PC read

T2_EXPECT = {"exit": 0, "rows": 1, "row": {"checker": "red-canary", "stage": "infra:runner-a", "status": "pass"},
             "spawned": True, "checker_is_r2": True}


def crash_problems(o):
    """A Python traceback on stderr: the run died inside the code with no refusal or answer of its own. In the sweep
    such a run reads as an error, never as a kill. Prefix CRASH."""
    if b"Traceback (most recent call last)" in o["stderr"]:
        return [f"CRASH: the run ended in a traceback: {last_line(o['stderr'])!r}"]
    return []


def t2_problems(templates, tmp, argv, script=GP):
    """The flag on infra:runner-a under `script` (GP unless a sweep says otherwise): one row, checker red-canary."""
    tmpl = templates("yes")
    twin = make_twin(tmpl, os.path.join(tmp, "t1", "repo"))
    o = run_script(script, fill(argv, twin, tmpl), twin, tmpl, os.path.join(tmp, "run"))
    p = expect_problems("GP", o, T2_EXPECT) + crash_problems(o)
    ans = answer_of(o)
    ch = ans.get("checker") if ans else None
    if not (isinstance(ch, dict) and ch.get("name") == "red-canary"):
        p.append(f"GP: the answer's checker.name {ch.get('name') if isinstance(ch, dict) else ch!r}, "
                 f"want 'red-canary'")
    return p


def argv3(case, form):
    src = case["forms"][form] if form else case
    return src["argv"], src["misuse"]


def b_o03_problems(base, templates, tmp, script=GP):
    """C-INFRA-03 B_o: GP0 seeds a spec-stage row, then `script` gets the flag on stage spec (with --force)."""
    bo = FX3["b_o"]
    tmpl = templates("yes")
    twin = make_twin(tmpl, os.path.join(tmp, "t0", "repo"))
    seed = run_script(base["gp"], fill(bo["seed"], twin, tmpl), twin, tmpl, os.path.join(tmp, "seed"))
    assert seed["exit"] == 0, f"seed run (GP0): exit {seed['exit']} {seed['stderr'][-300:]!r}"
    o = run_script(script, fill(bo["argv"], twin, tmpl), twin, tmpl, os.path.join(tmp, "run"))
    return oracle_problems(base) + crash_problems(o) + check_03(o, base["usage"], names_flag=True)


def pc_read_problems(rep, pr, want):
    """A PC report read for the proof the fixture's pc_read names: verdict pass at the 0.1 digest `want`."""
    runner = (rep.get("runners") or {}).get(pr["runner"]) or {}
    proof = (runner.get("proofs") or {}).get(pr["proof"]) or {}
    p = []
    if proof.get("verdict") != pr["verdict"]:
        p.append(f"PC reads proof {pr['proof']} as {proof.get('verdict')!r}, want {pr['verdict']!r}")
    if runner.get("current_hash") != want:
        p.append(f"PC's current_hash {runner.get('current_hash')!r}, want the 0.1 digest {want!r}")
    if proof.get("input_hash") != runner.get("current_hash"):
        p.append(f"the proof's input_hash {proof.get('input_hash')!r} is not current_hash")
    return p


def pc_problems(script, templates, tmp):
    """After the pc_read row ran under `script`: PC (the built pipeline_config.py) on that twin reads the named proof."""
    pr = FX2["pc_read"]
    case = FX2["cases"][pr["after"]]
    tmpl = templates(case["setup"]["template"])
    twin = make_twin(tmpl, os.path.join(tmp, "t1", "repo"))
    o = run_script(script, fill(case["argv"], twin, tmpl), twin, tmpl, os.path.join(tmp, "run"))
    pc = run_script(PC, ["--repo", twin], twin, tmpl, os.path.join(tmp, "pc"))
    want = tgp.oracle_inputs(twin, ["ci/adapter-a.py", "ci/runner-a.yml"])[0]
    p = crash_problems(o) + pc_read_problems(answer_of(pc) or {}, pr, want)
    if p:
        p.append(f"(GP exit {o['exit']}, {last_line(o['stderr'])!r}; PC exit {pc['exit']}, {pc['stderr'][-200:]!r})")
    return p


# ---------------------------------------------------------------- one corpus row against one subject script

def flag_name(flag):
    """The name a 02 row's flag tokens carry: [--checker-name, N], or the single token --checker-name=N."""
    if len(flag) == 2 and flag[0] == FLAG:
        return flag[1]
    if len(flag) == 1 and flag[0].startswith(FLAG + "="):
        return flag[0][len(FLAG) + 1:]
    raise AssertionError(f"not a --checker-name flag: {flag}")


def row01(cid, script, base, templates, tmp, mask=mask01):
    """C-INFRA-01 on one corpus row: GP0 (the oracle `base`) and `script` on twins; [] when the row reads clean."""
    case = FX1["cases"][cid]
    assert not names_flag_in_head(case["argv"]), f"{cid} lies outside C-INFRA-01's domain"
    o0, o1 = twin_runs(case, base, (base["gp"], case["argv"]), (script, case["argv"]), templates, tmp)
    return (oracle_problems(base) + expect_problems("GP0", o0, case["expect"], base)
            + expect_problems("GP", o1, case["expect"], base) + crash_problems(o1) + check_01(o0, o1, mask))


def row02(cid, script, base, templates, tmp):
    """C-INFRA-02 on one corpus row: the GP0 twin runs the argv without the flag, `script` runs it with the flag."""
    case = FX2["cases"][cid]
    name = flag_name(case["flag"])
    argv1 = case["argv"]
    argv0 = drop_once(argv1, case["flag"])
    head = head_of(argv1)
    stage = head[head.index("--stage") + 1]
    assert re.fullmatch("infra:" + NAME_RE.pattern, stage) and NAME_RE.fullmatch(name), (stage, name)
    o0, o1 = twin_runs(case, base, (base["gp"], argv0), (script, argv1), templates, tmp)
    return (oracle_problems(base) + expect_problems("GP0 twin", o0, case["expect"], base)
            + expect_problems("GP", o1, case["expect"], base, row_checker=name) + crash_problems(o1)
            + check_02(o0, o1, tail_of(o1["argv"]), name))


def row03(rid, script, base, templates, tmp):
    """C-INFRA-03 on one misuse row (03a, or a form row such as 03g-mid) under `script`. Control: the same argv
    without the misuse tokens, on its own twin, exits control_exit, so the refusal comes from the misuse alone."""
    cid, _, form = rid.partition("-")
    case = FX3["cases"][cid]
    argv, misuse = argv3(case, form)
    tmpl = templates(case["setup"]["template"])
    twin = make_twin(tmpl, os.path.join(tmp, "t0", "repo"))
    o = run_script(script, fill(argv, twin, tmpl), twin, tmpl, os.path.join(tmp, "run"))
    problems = oracle_problems(base) + crash_problems(o) + check_03(o, base["usage"], case["names_flag"])
    ctl_twin = make_twin(tmpl, os.path.join(tmp, "t1", "repo"))
    ctl = run_script(script, fill(drop_once(argv, misuse), ctl_twin, tmpl), ctl_twin, tmpl, os.path.join(tmp, "ctl"))
    problems += crash_problems(ctl)
    if ctl["exit"] != case["control_exit"]:
        problems.append(f"control (argv without {misuse}) exit {ctl['exit']}, want {case['control_exit']}: "
                        f"{last_line(ctl['stderr'])!r}")
    return problems


def run_row(rid, script, base, templates, tmp, mask=mask01):
    if rid.startswith("01"):
        return row01(rid, script, base, templates, tmp, mask)
    if rid.startswith("02"):
        return row02(rid, script, base, templates, tmp)
    if rid.startswith("03"):
        return row03(rid, script, base, templates, tmp)
    raise AssertionError(f"no such corpus row: {rid}")


def today_of(rid):
    """The fixture's `today` for a row (a form row takes its case's): holds | red."""
    cid = rid.partition("-")[0]
    return {"01": FX1, "02": FX2, "03": FX3}[cid[:2]]["cases"][cid]["today"]


TODAY_VERDICT = {"holds": "green", "red": "red"}


# ---------------------------------------------------------------- the masks of C-INFRA-01, as pairs

MASK_REPO0, MASK_REPO1 = "/x/t0/repo", "/x/t1/repo"
MASK_SAME = [
    (b'{"at": "2026-01-01T00:00:00", "id": 1}\n', b'{"at": "2026-01-01T00:00:09", "id": 1}\n'),
    (b'{"checker": {"exit": 0, "seconds": 0.01}}', b'{"checker": {"exit": 0, "seconds": 12.5}}'),
    (b'{"checker": {"exit": 0, "seconds": 1e-05}}', b'{"checker": {"exit": 0, "seconds": 3}}'),
    (b'{"input_stamp": "aa", "ok": true}', b'{"input_stamp": "bb", "ok": true}'),
    (b'"report": "/x/t0/repo/ci/adapter-a.py"', b'"report": "/x/t1/repo/ci/adapter-a.py"'),
]
MASK_DIFFER = [
    (b'{"at": "2026-01-01T00:00:00", "id": 1}', b'{"at": "2026-01-01T00:00:00", "id": 2}'),
    (b'{"at": "yesterday"}', b'{"at": "today"}'),
    (b'{"exit": 0, "seconds": 1}', b'{"exit": 1, "seconds": 1}'),
    (b'{"input_hash": "aa"}', b'{"input_hash": "bb"}'),
    (b'{"status": "pass"}', b'{"status": "fail"}'),
    (b'{"report": "seconds: 1"}', b'{"report": "seconds: 2"}'),
    (b'"x": "/x/t0/repo2"', b'"x": "/x/t1/repo3"'),
]


def mask_problems(fn):
    """A mask function against the pairs: pairs that differ only in the four masked fields must compare equal after
    it, pairs that differ anywhere else must stay different. [] = the mask blanks exactly the four fields."""
    p = []
    for a, b in MASK_SAME:
        if fn(a, MASK_REPO0) != fn(b, MASK_REPO1):
            p.append(f"a masked difference stays visible: {a!r} / {b!r}")
    for a, b in MASK_DIFFER:
        if fn(a, MASK_REPO0) == fn(b, MASK_REPO1):
            p.append(f"an unmasked difference vanished: {a!r} / {b!r}")
    return p


# ---------------------------------------------------------------- the mutation sweep (R18, claims 0.5)

class PatchMiss(Exception):
    """A find that hits nothing or more than once: the patch never applied, so the run reads as an error, not a kill."""


def patch_once(text, find, replace):
    n = text.count(find)
    if n != 1:
        raise PatchMiss(f"the find occurs {n} times, want once: {find[:70]!r}")
    return text.replace(find, replace)


SAMPLE_BUILD = [
    # the flag is a plain option taken once: a repeated flag is refused like every other repeated option
    (
        '    p.add_argument("--expect-input-stamp", dest="expect_stamp", type=hex_digest, action=Once)\n'
        '    return p\n',
        '    p.add_argument("--expect-input-stamp", dest="expect_stamp", type=hex_digest, action=Once)\n'
        '    p.add_argument("--checker-name", dest="checker_name_flag", action=Once)\n'
        '    return p\n',
    ),
    # after the parse: the flag belongs to a checker run on an infra:<runner> stage and its value fits the name pattern
    (
        '    a.pin_inputs = a.pin_inputs or []\n'
        '    return a, tail',
        '    if a.checker_name_flag is not None:\n'
        '        if a.mode != "checker":\n'
        '            refuse("--checker-name belongs to a checker run on an infra: stage")\n'
        '        if not re.fullmatch(r"infra:[a-z0-9][a-z0-9._-]*", a.stage):\n'
        '            refuse(f"--checker-name needs a stage infra:<runner>: {a.stage!r}")\n'
        '        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]*", a.checker_name_flag):\n'
        '            refuse(f"bad --checker-name: {a.checker_name_flag!r}")\n'
        '    a.pin_inputs = a.pin_inputs or []\n'
        '    return a, tail',
    ),
    # a checker run names its row after the flag when the flag is there, else after the checker's argv[0] as GP0 does
    (
        '        name = checker_name(tail)\n',
        '        name = a.checker_name_flag if a.checker_name_flag is not None else checker_name(tail)\n',
    ),
]

def build_sample(text):
    """SAMPLE: GP0's text plus the SAMPLE_BUILD edits, in order."""
    for find, replace in SAMPLE_BUILD:
        text = patch_once(text, find, replace)
    return text


def build_subject(base, edits, dest):
    """A runnable copy of SAMPLE with `edits` ({find, replace} pairs, in order) applied, written as dest/gate_phase.py
    beside GP0's pinned ledger.py and pipeline_config.py. PatchMiss when a find hits nothing or twice, SyntaxError
    when the patched text no longer compiles."""
    text = build_sample(base["text"])
    for e in edits:
        text = patch_once(text, e["find"], e["replace"])
    compile(text, "gate_phase.py", "exec")
    os.makedirs(dest, exist_ok=True)
    for name in ("ledger.py", "pipeline_config.py"):
        shutil.copyfile(os.path.join(base["dir"], name), os.path.join(dest, name))
    path = os.path.join(dest, "gate_phase.py")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


@pytest.fixture(scope="session")
def subjects(tmp_path_factory, base0):
    """Runnable subject scripts by patch id (None = the plain SAMPLE), each built once. A PatchMiss goes up to the
    caller and is never cached."""
    made = {}

    def get(pid=None):
        if pid not in made:
            made[pid] = build_subject(base0, SAMPLE_PATCHES[pid] if pid is not None else [],
                                      str(tmp_path_factory.mktemp("subject")))
        return made[pid]
    return get


ERRORS = (AssertionError, OSError, ValueError, SyntaxError, subprocess.SubprocessError, PatchMiss)


def row_verdict(rid, script, base, templates, tmp, mask=mask01):
    """("green" | "red" | "error", problems) for one row on one subject script. An error is a run that did not
    happen as designed (a patch that missed, text that does not compile, a timeout, a traceback, a faulty oracle):
    never a kill."""
    try:
        problems = run_row(rid, script, base, templates, tmp, mask)
    except ERRORS as e:
        return "error", [f"{type(e).__name__}: {str(e)[:200]}"]
    if any(x.startswith(("CRASH", "ORACLE")) for x in problems):
        return "error", problems
    return ("red" if problems else "green"), problems


def survivors(rids, subject, base, templates, tmp, mask=mask01):
    """(rows still green, rows that errored, {row: problems} of rows that read red) of one subject. `subject` is a
    script path, or a callable that returns one (a build failure then reads as an error on every row)."""
    green, errors, red = [], [], {}
    for rid in rids:
        try:
            script = subject() if callable(subject) else subject
        except ERRORS:
            errors.append(rid)
            continue
        verdict, problems = row_verdict(rid, script, base, templates, os.path.join(tmp, rid), mask)
        if verdict == "green":
            green.append(rid)
        elif verdict == "error":
            errors.append(rid)
        else:
            red[rid] = problems
    return green, errors, red


def kill_problems(pid, subject, base, templates, tmp, mask=mask01):
    """What a mutant leaves of the sweep: a named row that stayed green or errored, or one that read red without the
    phrase the fixture gives for it. [] = every named row read red for the named reason."""
    green, errors, red = survivors(PATCH_ROWS[pid], subject, base, templates, tmp, mask)
    p = []
    if errors:
        p.append(f"{pid}: rows {errors} errored (an error is never a kill)")
    if green:
        p.append(f"{pid}: rows {green} stayed green, the mutant survived")
    want = PATCH_CONTAINS[pid]
    for rid, probs in red.items():
        if not any(want in x for x in probs):
            p.append(f"{pid}: row {rid} read red without {want!r}: {probs[:2]}")
    return p


# ================================================================ the claims doc and the lab repo

def test_C_INFRA_01_lab_repo_is_the_doc_repo(templates):
    """@claim C-INFRA-01 the REPO every row builds on is the doc's REPO of claims 0.2 (steps 1-4 and 7): CFG_A at
    .truth/pipeline.toml, the adapter executable with the stub's first line, no ledger yet, a clean tree, two
    commits (widget returns 1, then 2)."""
    tmpl = templates("yes")
    repo, home = tmpl["repo"], tmpl["home"]
    with open(os.path.join(repo, ".truth", "pipeline.toml"), encoding="utf-8") as f:
        assert f.read() == CFG_A
    adapter = os.path.join(repo, "ci", "adapter-a.py")
    assert os.access(adapter, os.X_OK)
    with open(adapter, encoding="utf-8") as f:
        assert f.readline() == f"#!{PY}\n"
    for name in ("ledger.jsonl", "ledger.db"):
        assert not os.path.exists(os.path.join(repo, ".truth", name)), f"the template already holds {name}"
    assert git_run(home, "-C", repo, "status", "--porcelain") == ""
    assert git_run(home, "-C", repo, "rev-list", "--count", "HEAD") == "2"
    assert git_run(home, "-C", repo, "show", "HEAD~1:src/widget.py") == "def widget():\n    return 1"
    with open(os.path.join(repo, "src", "widget.py"), encoding="utf-8") as f:
        assert f.read() == "def widget():\n    return 2\n"


def test_doc_pins_hold():
    """@claim C-INFRA-01 @claim C-INFRA-02 @claim C-INFRA-03 the pins the tests copy from the doc: CFG_A equals the
    doc's block, and the doc's digest rows (line count and sha256) equal GP0's three files as git shows them."""
    text = doc_text()
    assert doc_cfg_a(text) == CFG_A
    table = digest_table(text)
    for name in BASE_DIGESTS:
        problem = digest_problem(name, base_bytes(name), table)
        assert problem is None, problem
        assert table[name][1] == BASE_DIGESTS[name], name


CLAIM_FX = [(ID1, FX1), (ID2, FX2), (ID3, FX3)]


@pytest.mark.parametrize("cid,fx", CLAIM_FX, ids=[c for c, _ in CLAIM_FX])
def test_doc_pins_claim_section(cid, fx):
    """@claim C-INFRA-01 @claim C-INFRA-02 @claim C-INFRA-03 the claim's own section and its fixture agree: the B_f
    line names the fixture file, every mutant of the fixture in file order and the row range of the cases; the Check
    block names exactly the cases, and every form row (03g-mid and the like) by its id."""
    sec = claim_section(doc_text(), cid)
    assert bf_file(sec) == f"{cid}.gate-flag.json"
    assert bf_names(sec) == [m["name"] for m in mutant_list(fx)]
    m = re.search(r"rows ([0-9]{2}[a-z])–([0-9]{2}[a-z])", bf_line(sec))
    assert m, bf_line(sec)
    lo, hi = m.group(1), m.group(2)
    keys = sorted(fx["cases"])
    assert keys == [lo[:2] + chr(c) for c in range(ord(lo[2]), ord(hi[2]) + 1)], (keys, lo, hi)
    check = sec[sec.index("**Check.**"):sec.index("**B_f.**")]
    assert sorted(set(re.findall(r"\b(0[123][a-z])\b", check))) == keys
    for case_id, case in fx["cases"].items():
        for form in (case.get("forms") or {}):
            assert f"{case_id}-{form}" in check, f"the Check block never names row {case_id}-{form}"


def test_the_corpus_is_not_empty():
    """@claim C-INFRA-01 @claim C-INFRA-02 @claim C-INFRA-03 a parametrized test over an empty list would run
    nothing and read green; each corpus and each mutant list holds rows."""
    assert len(ROWS1) >= 12 and len(ROWS2) >= 10 and len(ROWS3) >= 17
    assert PID1 and PID2 and PID3
    assert len(PID1) + len(PID2) + len(PID3) == len(ALL_MUTANTS) == len(SAMPLE_PATCHES)


# ================================================================ C-INFRA-01

def test_C_INFRA_01_oracle_is_the_pinned_base(base0):
    """@claim C-INFRA-01 tautology guard: GP0 comes from git show a142b02 with each digest pinned, never from the
    working tree; the oracle folder sits outside the working tree; GP0's usage and -h texts never name the flag."""
    assert oracle_problems(base0) == []


def test_C_INFRA_01_oracle_guard_reads_red_on_a_swapped_oracle(base0, tmp_path):
    """@claim C-INFRA-01 the guard above can say no: each way to taint or swap the oracle reads red."""
    folder = tmp_path / "copy"
    shutil.copytree(base0["dir"], folder)
    (folder / "ledger.py").write_bytes((folder / "ledger.py").read_bytes() + b"\n")
    swaps = {
        "a pinned file changed": (dict(base0, dir=str(folder), gp=str(folder / "gate_phase.py")), "ledger.py"),
        "the oracle text is not GP0's": (dict(base0, text=base0["text"] + "\n"), "is not GP0's"),
        "the script is not the folder's": (dict(base0, gp=GP), "is not gate_phase.py of the oracle folder"),
        "the folder sits in the working tree": (dict(base0, dir=HERE), "inside the working tree"),
        "usage names the flag": (dict(base0, usage=base0["usage"] + FLAG), "names --checker-name"),
        "help no longer starts with usage": (dict(base0, help="x" + base0["help"]), "no longer starts"),
    }
    for what, (base, phrase) in swaps.items():
        probs = oracle_problems(base)
        assert any(phrase in x for x in probs), f"{what}: the guard read {probs}"
        assert all(x.startswith("ORACLE") for x in probs), probs


def test_C_INFRA_01_masks_blank_only_the_four_fields():
    """@claim C-INFRA-01 masks: the row field at, checker.seconds, input_stamp and the twin's repo path, nothing
    else. Pairs that differ only there compare equal; pairs that differ anywhere else stay different."""
    assert mask_problems(mask01) == []


def test_C_INFRA_01_masks_null_masks_read_red():
    """@claim C-INFRA-01 null masks: a mask that blanks a whole stream (a vacuous claim), one that blanks a field the
    claim names as unmasked, and one that blanks nothing each read red through the same pairs."""
    blank = mask_problems(lambda d, r: b"")
    assert blank and all("vanished" in x for x in blank), blank
    none = mask_problems(lambda d, r: d)
    assert none and all("stays visible" in x for x in none), none
    over = {
        "exit": lambda d, r: re.sub(rb'"exit": \d+', b'"exit": 0', mask01(d, r)),
        "input_hash": lambda d, r: re.sub(rb'"input_hash": "[^"]*"', b'"input_hash": ""', mask01(d, r)),
        "status": lambda d, r: re.sub(rb'"status": "[^"]*"', b'"status": ""', mask01(d, r)),
    }
    for what, fn in over.items():
        probs = mask_problems(fn)
        assert probs and all("vanished" in x for x in probs), f"a mask that blanks {what}: {probs}"


@pytest.mark.parametrize("cid", CASES1)
def test_C_INFRA_01_no_flag_answers_as_base(cid, base0, templates, tmp_path):
    """@claim C-INFRA-01 on corpus row <cid> (no --checker-name before the first --): GP and GP0, each on its own
    twin REPO, give equal exit, stdout, stderr and .truth/ledger.jsonl bytes after the four masks and leave the same
    file names under .truth/; GP's usage and -h text stay GP0's. Both runs also meet the row's expectations, so a
    broken setup never passes."""
    problems = row01(cid, GP, base0, templates, str(tmp_path))
    assert not problems, f"C-INFRA-01 {cid}: " + " | ".join(problems)


def test_C_INFRA_01_red_today_pair_T2(templates, tmp_path):
    """@claim C-INFRA-01 red-today pair (claims 0.6 T2): C-INFRA-01 holds at base, so this pair proves the lane
    can tell base from build: the flag on infra:runner-a writes one row with checker red-canary. Red today."""
    p = t2_problems(templates, str(tmp_path), FX1["pair"]["argv"])
    assert not p, "C-INFRA-01 pair T2: " + " | ".join(p)


@pytest.mark.parametrize("cid", CASES1)
def test_C_INFRA_01_known_bad_reads_red(cid, base0, templates, tmp_path):
    """@claim C-INFRA-01 B_f on row <cid>: GP0 against GP0 on twins reads clean; every perturbation the fixture
    lists under must_read_red reads red."""
    case = FX1["cases"][cid]
    assert case["must_read_red"], f"{cid} lists no perturbation"
    o0, o1 = twin_runs(case, base0, (base0["gp"], case["argv"]), (base0["gp"], case["argv"]), templates,
                       str(tmp_path))
    clean = check_01(o0, o1) + expect_problems("GP0", o1, case["expect"], base0)
    assert not clean, f"C-INFRA-01 {cid}: GP0 against GP0 should read clean: {clean}"
    for pid in case["must_read_red"]:
        assert pid in FX1["perturbations"], pid
        assert check_01(o0, perturb(o1, pid)), f"C-INFRA-01 {cid}: {pid} ({FX1['perturbations'][pid]}) read clean"


# ================================================================ C-INFRA-02

@pytest.mark.parametrize("cid", CASES2)
def test_C_INFRA_02_flag_names_row_and_answer(cid, base0, templates, tmp_path):
    """@claim C-INFRA-02 on row <cid>: GP with --checker-name <the row's name> on an infra:<runner> checker run
    writes the row with that checker, answers checker.name the same, hands the checker exactly the tail after the
    first -- (and records it as checker.argv); every other answer key and row field equals the GP0 twin run of the
    same argv without the flag, after the C-INFRA-01 masks plus checker.name and the row's checker."""
    problems = row02(cid, GP, base0, templates, str(tmp_path))
    assert not problems, f"C-INFRA-02 {cid}: " + " | ".join(problems)


def test_C_INFRA_02_pc_reads_the_named_proof_pass(templates, tmp_path):
    """@claim C-INFRA-02 after 02a: PC (the built pipeline_config.py) on REPO reads proof red-canary of runner-a as
    pass at current_hash, and current_hash is the 0.1 digest of ci/adapter-a.py and ci/runner-a.yml on disk."""
    p = pc_problems(GP, templates, str(tmp_path))
    assert not p, f"C-INFRA-02 PC read after {FX2['pc_read']['after']}: " + " | ".join(p)


@pytest.mark.parametrize("cid", CASES2)
def test_C_INFRA_02_known_bad_reads_red(cid, base0, templates, tmp_path):
    """@claim C-INFRA-02 B_f on row <cid>: a correct flagged observation, made test-only from a GP0 twin run
    without the flag, reads clean against the other GP0 twin; every must_read_red perturbation reads red."""
    case = FX2["cases"][cid]
    assert case["must_read_red"], f"{cid} lists no perturbation"
    name = flag_name(case["flag"])
    argv0 = drop_once(case["argv"], case["flag"])
    o0, ob = twin_runs(case, base0, (base0["gp"], argv0), (base0["gp"], argv0), templates, str(tmp_path))
    good, tail = with_name(ob, name), tail_of(ob["argv"])
    clean = check_02(o0, good, tail, name) + expect_problems("GP0 twin", o0, case["expect"], base0)
    assert not clean, f"C-INFRA-02 {cid}: the made-up correct observation should read clean: {clean}"
    for pid in case["must_read_red"]:
        assert pid in FX2["perturbations"], pid
        assert check_02(o0, perturb(good, pid), tail, name), (
            f"C-INFRA-02 {cid}: {pid} ({FX2['perturbations'][pid]}) read clean")


# ================================================================ C-INFRA-03

@pytest.mark.parametrize("rid", ROWS3)
def test_C_INFRA_03_misuse_refuses_and_writes_nothing(rid, base0, templates, tmp_path):
    """@claim C-INFRA-03 on misuse row <rid>: exit 2, nothing on stdout, GP0's usage text first on stderr, then
    exactly one line that starts `gate_phase.py: error: ` (and names --checker-name in rows 03a-03p), ledger bytes
    (jsonl, db, the file names under .truth/) unchanged, no-spawn marker absent. Control: the same argv without the
    misuse tokens, on its own twin, exits control_exit, so the refusal comes from the misuse alone."""
    problems = row03(rid, GP, base0, templates, str(tmp_path))
    assert not problems, f"C-INFRA-03 {rid}: " + " | ".join(problems)


def test_C_INFRA_03_red_today_pair_T2(templates, tmp_path):
    """@claim C-INFRA-03 red-today pair (claims 0.6 T2): the refusal rows hold at base for want of the flag, so this
    pair proves the lane can tell base from build: the flag on infra:runner-a is no misuse and writes one row with
    checker red-canary. Red today."""
    p = t2_problems(templates, str(tmp_path), FX3["pair"]["argv"])
    assert not p, "C-INFRA-03 pair T2: " + " | ".join(p)


def test_C_INFRA_03_b_o_flag_on_spec_stage(base0, templates, tmp_path):
    """@claim C-INFRA-03 B_o: a live GP run with the flag on stage spec (after a spec run, with --force) exits 2
    with the refusal shape and leaves the ledger bytes as they were."""
    p = b_o03_problems(base0, templates, str(tmp_path))
    assert not p, "C-INFRA-03 B_o: " + " | ".join(p)


@pytest.mark.parametrize("rid", ROWS3)
def test_C_INFRA_03_known_bad_reads_red(rid, base0, templates, tmp_path):
    """@claim C-INFRA-03 B_f on row <rid>: a refusal that satisfies the claim reads clean (GP0's own refusal, or
    for a value with a line break GP0's run with that value written escaped, so the text after the usage reads as
    one line); every must_read_red perturbation reads red."""
    cid, _, form = rid.partition("-")
    case = FX3["cases"][cid]
    assert case["must_read_red"], f"{cid} lists no perturbation"
    argv, misuse = argv3(case, form)
    tmpl = templates(case["setup"]["template"])
    tmp = str(tmp_path)
    twin = make_twin(tmpl, os.path.join(tmp, "t0", "repo"))
    o = run_script(base0["gp"], fill(argv, twin, tmpl), twin, tmpl, os.path.join(tmp, "run"))
    if case.get("clean") == "one-line-refusal":
        assert check_03(o, base0["usage"], case["names_flag"]), f"{rid}: GP0's own refusal reads clean, no rewrite needed"
        o = one_line_refusal(o, base0["usage"], misuse[-1])
    names = case["names_flag"]
    clean = check_03(o, base0["usage"], names) + expect_problems("GP0", o, case["expect"], base0)
    assert not clean, f"C-INFRA-03 {rid}: the clean refusal should read clean: {clean}"
    for pid in case["must_read_red"]:
        assert pid in FX3["perturbations"], pid
        assert check_03(perturb(o, pid), base0["usage"], names), (
            f"C-INFRA-03 {rid}: {pid} ({FX3['perturbations'][pid]}) read clean")


# ================================================================ the mutation sweep (R18, claims 0.5)

@pytest.fixture(scope="session")
def sample_oracle(base0, subjects):
    """The null oracle: the SAMPLE swapped in where GP0 belongs (folder, script, text, and the usage and -h texts
    read from that text)."""
    path = subjects()
    with open(path, encoding="utf-8") as f:
        text = f.read()
    return dict(base0, dir=os.path.dirname(path), gp=path, text=text, usage=base_constant(text, "USAGE"),
                help=base_constant(text, "HELP"))


def test_sample_patches_each_name_rows():
    """@claim C-INFRA-01 @claim C-INFRA-02 @claim C-INFRA-03 the patch table: every mutant is one patch with its own
    id, edits that change something, a row list inside its own claim's corpus and a phrase the red reading must
    carry; every corpus row is named by at least one mutant."""
    ids = [m["id"] for m in ALL_MUTANTS]
    assert ids and len(ids) == len(set(ids))
    assert set(PATCH_ROWS) == set(SAMPLE_PATCHES) == set(PATCH_CONTAINS) == set(ids)
    for m in ALL_MUTANTS:
        pid = m["id"]
        assert m["edits"] and all(isinstance(e["find"], str) and e["find"] != e["replace"] for e in m["edits"]), pid
        assert m["rows"], f"{pid} names no row"
        assert len(set(m["rows"])) == len(m["rows"]), f"{pid} names a row twice"
        assert all(r in ALL_ROWS for r in m["rows"]), (pid, [r for r in m["rows"] if r not in ALL_ROWS])
        assert all(r.startswith(pid[1:3]) for r in m["rows"]), f"{pid} names a row of another claim"
        assert m["problem_contains"], pid
    assert {r for m in ALL_MUTANTS for r in m["rows"]} == set(ALL_ROWS), "a corpus row no mutant names"


def test_sweep_finds_hit_once(base0):
    """@claim C-INFRA-01 @claim C-INFRA-02 @claim C-INFRA-03 null-target, the build side: every SAMPLE_BUILD find
    occurs once in GP0's text, every mutant find occurs once in the text it patches (the SAMPLE, with that mutant's
    earlier edits applied), and every patched text still compiles."""
    text = base0["text"]
    for find, _ in SAMPLE_BUILD:
        assert text.count(find) == 1, f"a SAMPLE_BUILD find occurs {text.count(find)} times: {find[:60]!r}"
    sample = build_sample(text)
    compile(sample, "gate_phase.py", "exec")
    for m in ALL_MUTANTS:
        t = sample
        for e in m["edits"]:
            assert t.count(e["find"]) == 1, f"{m['id']}: a find occurs {t.count(e['find'])} times: {e['find'][:60]!r}"
            t = t.replace(e["find"], e["replace"])
        compile(t, "gate_phase.py", "exec")


def test_patch_once_reads_a_miss_as_an_error(base0):
    """@claim C-INFRA-01 @claim C-INFRA-02 @claim C-INFRA-03 null-target, the patch side: a find that hits nothing
    or hits twice raises PatchMiss (never a silent no-op), for every find of the build and of every mutant."""
    sample = build_sample(base0["text"])
    finds = [(base0["text"], f, r) for f, r in SAMPLE_BUILD]
    finds += [(sample, e["find"], e["replace"]) for m in ALL_MUTANTS for e in m["edits"][:1]]
    for text, find, replace in finds:
        assert patch_once(text, find, replace) != text
        with pytest.raises(PatchMiss):
            patch_once(text.replace(find, "\0"), find, replace)
        with pytest.raises(PatchMiss):
            patch_once(text + find, find, replace)


@pytest.mark.parametrize("cid", CASES1)
def test_C_INFRA_01_sample_reads_green(cid, base0, templates, subjects, tmp_path):
    """@claim C-INFRA-01 the SAMPLE (a reference build, test-only) reads clean on corpus row <cid>: the sweep below
    starts from a subject the claim accepts."""
    verdict, problems = row_verdict(cid, subjects(), base0, templates, str(tmp_path))
    assert verdict == "green", f"C-INFRA-01 {cid}: the SAMPLE reads {verdict}: {problems}"


def test_C_INFRA_01_sample_writes_the_t2_row(base0, templates, subjects, tmp_path):
    """@claim C-INFRA-01 the SAMPLE passes the red-today pair: the flag on infra:runner-a writes checker red-canary."""
    p = t2_problems(templates, str(tmp_path), FX1["pair"]["argv"], script=subjects())
    assert not p, "C-INFRA-01 pair T2 on the SAMPLE: " + " | ".join(p)


@pytest.mark.parametrize("cid", CASES2)
def test_C_INFRA_02_sample_reads_green(cid, base0, templates, subjects, tmp_path):
    """@claim C-INFRA-02 the SAMPLE reads clean on row <cid>."""
    verdict, problems = row_verdict(cid, subjects(), base0, templates, str(tmp_path))
    assert verdict == "green", f"C-INFRA-02 {cid}: the SAMPLE reads {verdict}: {problems}"


@pytest.mark.parametrize("rid", ROWS3)
def test_C_INFRA_03_sample_reads_green(rid, base0, templates, subjects, tmp_path):
    """@claim C-INFRA-03 the SAMPLE reads clean on misuse row <rid>."""
    verdict, problems = row_verdict(rid, subjects(), base0, templates, str(tmp_path))
    assert verdict == "green", f"C-INFRA-03 {rid}: the SAMPLE reads {verdict}: {problems}"


def test_C_INFRA_03_sample_b_o(base0, templates, subjects, tmp_path):
    """@claim C-INFRA-03 the SAMPLE passes B_o: the flag on stage spec refuses and writes nothing."""
    p = b_o03_problems(base0, templates, str(tmp_path), script=subjects())
    assert not p, "C-INFRA-03 B_o on the SAMPLE: " + " | ".join(p)


@pytest.mark.parametrize("pid", PID1)
def test_C_INFRA_01_sample_patch_turns_rows_red(pid, base0, templates, subjects, tmp_path):
    """@claim C-INFRA-01 mutant <pid>: the SAMPLE with the patch reads red on every row the mutant names, each time
    with the phrase the fixture gives; a row that stays green or errors fails the sweep."""
    p = kill_problems(pid, lambda: subjects(pid), base0, templates, str(tmp_path))
    assert not p, " | ".join(p)


@pytest.mark.parametrize("pid", PID2)
def test_C_INFRA_02_sample_patch_turns_rows_red(pid, base0, templates, subjects, tmp_path):
    """@claim C-INFRA-02 mutant <pid>: the SAMPLE with the patch reads red on every row the mutant names."""
    p = kill_problems(pid, lambda: subjects(pid), base0, templates, str(tmp_path))
    assert not p, " | ".join(p)


@pytest.mark.parametrize("pid", PID3)
def test_C_INFRA_03_sample_patch_turns_rows_red(pid, base0, templates, subjects, tmp_path):
    """@claim C-INFRA-03 mutant <pid>: the SAMPLE with the patch reads red on every row the mutant names."""
    p = kill_problems(pid, lambda: subjects(pid), base0, templates, str(tmp_path))
    assert not p, " | ".join(p)


NULL_FIND = "# a line that no build of gate_phase.py holds\n"


def test_null_target_reads_as_an_error_on_every_row(base0, templates, tmp_path):
    """@claim C-INFRA-01 @claim C-INFRA-02 @claim C-INFRA-03 null-target: a patch that hits nothing cannot be built,
    so every row of every claim reads as an error (never green, never a kill)."""
    for k, rows in enumerate((ROWS1, ROWS2, ROWS3)):
        dest = str(tmp_path / f"nt{k}")

        def subject(dest=dest):
            return build_subject(base0, [{"find": NULL_FIND, "replace": "x\n"}], dest)
        green, errors, red = survivors(rows, subject, base0, templates, str(tmp_path / f"run{k}"))
        assert (green, red) == ([], {}) and errors == rows, (rows[0], green, errors, list(red))
        assert not os.path.exists(os.path.join(dest, "gate_phase.py")), "a subject got written for a missed patch"


CRASH_FIND = "    a.pin_inputs = a.pin_inputs or []\n    return a, tail"


def test_crash_in_the_subject_reads_as_an_error(base0, templates, subjects, tmp_path):
    """@claim C-INFRA-01 @claim C-INFRA-02 @claim C-INFRA-03 a subject that dies in a traceback reads as an error on
    every row it runs, never as a kill: a run that crashed proves nothing about the claim."""
    crash = build_subject(base0, [{"find": CRASH_FIND, "replace": '    raise RuntimeError("planted crash")\n'
                                   + CRASH_FIND}], str(tmp_path / "crash"))
    for rid in ("01a", "02a", "03a"):
        verdict, problems = row_verdict(rid, crash, base0, templates, str(tmp_path / rid))
        assert verdict == "error" and any(x.startswith("CRASH") for x in problems), (rid, verdict, problems)


def test_null_subject_reads_as_today(base0, templates, tmp_path):
    """@claim C-INFRA-01 @claim C-INFRA-02 @claim C-INFRA-03 null subject: GP0 itself (no flag at all) as the code
    under test reads green on every row the claims say holds today and red on every new-behavior row (02a-02j, 03n),
    on both red-today pairs and on the PC read, and green on the C-INFRA-03 B_o."""
    got, want = {}, {}
    for rid in ALL_ROWS:
        got[rid] = row_verdict(rid, base0["gp"], base0, templates, str(tmp_path / rid))[0]
        want[rid] = TODAY_VERDICT[today_of(rid)]
    assert got == want, {r: (got[r], want[r]) for r in ALL_ROWS if got[r] != want[r]}
    for fx in (FX1, FX3):
        assert t2_problems(templates, str(tmp_path / "t2" / fx["claim"]), fx["pair"]["argv"], script=base0["gp"]), (
            f"{fx['claim']}: GP0 passes the red-today pair")
    assert pc_problems(base0["gp"], templates, str(tmp_path / "pc")), "GP0 passes the PC read"
    assert b_o03_problems(base0, templates, str(tmp_path / "bo"), script=base0["gp"]) == []


def test_null_oracle_reads_red(base0, sample_oracle, templates, subjects, tmp_path):
    """@claim C-INFRA-01 @claim C-INFRA-02 @claim C-INFRA-03 null-oracle: the SAMPLE swapped in where GP0 belongs. A
    self-comparison of two SAMPLE runs reads clean, so the oracle guard is what turns it red: the guard names the
    digest and the text, and each row tried (01a and 01k, 02a, 03a and 03n: one per claim and the two rows that
    read the usage text and the escaped refusal) reads red with ORACLE problems only."""
    case = FX1["cases"]["01a"]
    o0, o1 = twin_runs(case, sample_oracle, (sample_oracle["gp"], case["argv"]), (sample_oracle["gp"], case["argv"]),
                       templates, str(tmp_path / "self"))
    assert check_01(o0, o1) == [], "a SAMPLE against the SAMPLE reads clean (so the guard has to catch it)"
    guard = oracle_problems(sample_oracle)
    assert any("gate_phase.py in the oracle folder" in x for x in guard) and any("is not GP0's" in x for x in guard)
    for rid in ("01a", "01k", "02a", "03a", "03n"):
        problems = run_row(rid, subjects(), sample_oracle, templates, str(tmp_path / rid))
        assert problems and all(x.startswith("ORACLE") for x in problems), (rid, problems)
