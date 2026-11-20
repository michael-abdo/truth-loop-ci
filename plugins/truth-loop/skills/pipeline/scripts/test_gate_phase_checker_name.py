"""Gate-flag lane: tests for C-INFRA-01, C-INFRA-02 and C-INFRA-03 (docs/specs/infra-codebase-claims.md).

@claim C-INFRA-01  gate_phase.py without --checker-name answers byte for byte as GP0 (four masks only).
@claim C-INFRA-02  --checker-name N on an infra:<r> checker run names the row and the answer, keeps the checker
                   argv as the tail after the first --, and leaves every other answer key and row field as the
                   GP0 twin run without the flag.
@claim C-INFRA-03  every misuse of --checker-name exits 2 with no stdout, GP0's usage text first, a last stderr
                   line that starts `gate_phase.py: error: ` (naming the flag for rows 03a-03p), ledger bytes
                   unchanged and no checker spawned.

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

Known-bad (R6): fixtures/known-bad/C-INFRA-0N.gate-flag.json. Each `known_bad` test builds a pair that satisfies
the claim from GP0 alone (test-only, so green today and after the build), proves the claim's check reads it clean,
then applies every perturbation the case lists under must_read_red and proves the check reads each one red.
Code mutants (R18): the fixtures' `mutants` (find -> replace on a copy of gate_phase.py, run with
GATE_PHASE_SCRIPT=<copy>; the copy keeps its name and has ledger.py beside it).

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


def load_fixture(claim):
    with open(os.path.join(tgp.FIX, f"{claim}.gate-flag.json"), encoding="utf-8") as f:
        fx = json.load(f)
    assert fx["claim"] == claim and fx["lane"] == "gate-flag", (claim, fx.get("claim"), fx.get("lane"))
    return fx


FX1 = load_fixture("C-INFRA-01")
FX2 = load_fixture("C-INFRA-02")
FX3 = load_fixture("C-INFRA-03")
CASES1 = sorted(FX1["cases"])
CASES2 = sorted(FX2["cases"])
CASES3 = [(cid, "") for cid in sorted(FX3["cases"])] + [
    (cid, form) for cid in sorted(FX3["cases"]) for form in sorted(FX3["cases"][cid].get("forms") or {})]
IDS3 = [cid + ("-" + form if form else "") for cid, form in CASES3]
CASES3_BF = [(cid, form) for cid, form in CASES3 if FX3["cases"][cid].get("today") != "red"]
IDS3_BF = [cid + ("-" + form if form else "") for cid, form in CASES3_BF]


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
    return {"dir": str(d), "gp": str(d / "gate_phase.py"), "usage": base_constant(text, "USAGE"),
            "help": base_constant(text, "HELP")}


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


def check_01(o0, o1):
    """C-INFRA-01 on one corpus row: GP0's run o0 and GP's run o1 on twins give equal exit, stdout, stderr and
    .truth/ledger.jsonl bytes after the masks, and GP's stderr names --checker-name only where GP0's does."""
    p = []
    if o1["exit"] != o0["exit"]:
        p.append(f"exit {o1['exit']} differs from GP0's exit {o0['exit']}")
    for part in ("stdout", "stderr", "jsonl"):
        a, b = mask01(o0[part], o0["repo"]), mask01(o1[part], o1["repo"])
        if a == b:
            continue
        if a is None or b is None:
            p.append(f"{part} differs from GP0 after masks: GP0 {'none' if a is None else len(a)} bytes, "
                     f"GP {'none' if b is None else len(b)} bytes")
        else:
            i, x, y = first_diff(a, b)
            p.append(f"{part} differs from GP0 after masks at byte {i}: GP0 {x!r} / GP {y!r}")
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
    """C-INFRA-03 on one misuse row: exit 2, no stdout, GP0's usage text first on stderr, a last stderr line that
    starts `gate_phase.py: error: ` (and names --checker-name when names_flag), ledger bytes unchanged, no spawn."""
    p = []
    if o["exit"] != 2:
        p.append(f"exit {o['exit']}, want 2")
    if o["stdout"] != b"":
        p.append(f"stdout {o['stdout'][:120]!r}, want empty")
    err = o["stderr"].decode("utf-8", "replace")
    if not err.startswith(usage0):
        p.append(f"stderr does not start with GP0's usage text: {err[:80]!r}")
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
    else:
        raise AssertionError(f"unknown perturbation {pid}")
    assert b != o, f"perturbation {pid} changed nothing"
    return b


# ---------------------------------------------------------------- claims 0.6 T2: the red-today pair

T2_EXPECT = {"exit": 0, "rows": 1, "row": {"checker": "red-canary", "stage": "infra:runner-a", "status": "pass"},
             "spawned": True, "checker_is_r2": True}


def t2_problems(templates, tmp, argv):
    tmpl = templates("yes")
    twin = make_twin(tmpl, os.path.join(tmp, "t1", "repo"))
    o = run_script(GP, fill(argv, twin, tmpl), twin, tmpl, os.path.join(tmp, "run"))
    p = expect_problems("GP", o, T2_EXPECT)
    ans = answer_of(o)
    ch = ans.get("checker") if ans else None
    if not (isinstance(ch, dict) and ch.get("name") == "red-canary"):
        p.append(f"GP: the answer's checker.name {ch.get('name') if isinstance(ch, dict) else ch!r}, "
                 f"want 'red-canary'")
    return p


# ================================================================ C-INFRA-01

def test_C_INFRA_01_oracle_is_the_pinned_base(base0):
    """@claim C-INFRA-01 tautology guard: GP0 comes from git show a142b02 with each digest pinned, never from the
    working tree, and GP0's usage and -h texts never name --checker-name."""
    for name, digest in BASE_DIGESTS.items():
        with open(os.path.join(base0["dir"], name), "rb") as f:
            assert hashlib.sha256(f.read()).hexdigest() == digest, name
    assert os.path.commonpath([base0["dir"], tgp.PLUGIN]) != tgp.PLUGIN, "GP0 sits inside the working tree"
    assert FLAG not in base0["usage"] and FLAG not in base0["help"], "GP0's usage or -h text names --checker-name"
    assert base0["help"].startswith(base0["usage"]), "GP0's -h text no longer starts with its usage text"


def test_C_INFRA_01_masks_blank_only_the_four_fields():
    """@claim C-INFRA-01 masks: the row field at, checker.seconds, input_stamp and the twin's repo path, nothing
    else. Pairs that differ only there compare equal; pairs that differ anywhere else stay different."""
    r0, r1 = "/x/t0/repo", "/x/t1/repo"
    same = [
        (b'{"at": "2026-01-01T00:00:00", "id": 1}\n', b'{"at": "2026-01-01T00:00:09", "id": 1}\n'),
        (b'{"checker": {"exit": 0, "seconds": 0.01}}', b'{"checker": {"exit": 0, "seconds": 12.5}}'),
        (b'{"input_stamp": "aa", "ok": true}', b'{"input_stamp": "bb", "ok": true}'),
        (b'"report": "/x/t0/repo/ci/adapter-a.py"', b'"report": "/x/t1/repo/ci/adapter-a.py"'),
    ]
    for a, b in same:
        assert mask01(a, r0) == mask01(b, r1), (a, b)
    differ = [
        (b'{"at": "2026-01-01T00:00:00", "id": 1}', b'{"at": "2026-01-01T00:00:00", "id": 2}'),
        (b'{"at": "yesterday"}', b'{"at": "today"}'),
        (b'{"exit": 0, "seconds": 1}', b'{"exit": 1, "seconds": 1}'),
        (b'{"input_hash": "aa"}', b'{"input_hash": "bb"}'),
        (b'{"status": "pass"}', b'{"status": "fail"}'),
        (b'{"report": "seconds: 1"}', b'{"report": "seconds: 2"}'),
        (b'"x": "/x/t0/repo2"', b'"x": "/x/t1/repo3"'),
    ]
    for a, b in differ:
        assert mask01(a, r0) != mask01(b, r1), (a, b)


@pytest.mark.parametrize("cid", CASES1)
def test_C_INFRA_01_no_flag_answers_as_base(cid, base0, templates, tmp_path):
    """@claim C-INFRA-01 on corpus row <cid> (no --checker-name before the first --): GP and GP0, each on its own
    twin REPO, give equal exit, stdout, stderr and .truth/ledger.jsonl bytes after the four masks, and GP's usage
    and -h text stay GP0's. Both runs also meet the row's expectations, so a broken setup never passes."""
    case = FX1["cases"][cid]
    assert not names_flag_in_head(case["argv"]), f"{cid} lies outside C-INFRA-01's domain"
    o0, o1 = twin_runs(case, base0, (base0["gp"], case["argv"]), (GP, case["argv"]), templates, str(tmp_path))
    problems = (expect_problems("GP0", o0, case["expect"], base0) + expect_problems("GP", o1, case["expect"], base0)
                + check_01(o0, o1))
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
    """@claim C-INFRA-02 on row <cid>: GP with --checker-name red-canary on an infra:runner-a checker run writes the
    row with checker red-canary, answers checker.name red-canary, hands the checker exactly the tail after the
    first -- (and records it as checker.argv); every other answer key and row field equals the GP0 twin run of
    the same argv without the flag, after the C-INFRA-01 masks plus checker.name and the row's checker."""
    case = FX2["cases"][cid]
    name = FX2["name"]
    argv1 = case["argv"]
    argv0 = drop_once(argv1, case["flag"])
    head = head_of(argv1)
    stage = head[head.index("--stage") + 1]
    assert re.fullmatch("infra:" + NAME_RE.pattern, stage) and NAME_RE.fullmatch(name), (stage, name)
    o0, o1 = twin_runs(case, base0, (base0["gp"], argv0), (GP, argv1), templates, str(tmp_path))
    problems = (expect_problems("GP0 twin", o0, case["expect"], base0)
                + expect_problems("GP", o1, case["expect"], base0, row_checker=name)
                + check_02(o0, o1, tail_of(o1["argv"]), name))
    assert not problems, f"C-INFRA-02 {cid}: " + " | ".join(problems)


def test_C_INFRA_02_pc_reads_the_named_proof_pass(templates, tmp_path):
    """@claim C-INFRA-02 after 02a: PC (the built pipeline_config.py) on REPO reads proof red-canary of runner-a as
    pass at current_hash, and current_hash is the 0.1 digest of ci/adapter-a.py and ci/runner-a.yml on disk."""
    pr = FX2["pc_read"]
    case = FX2["cases"][pr["after"]]
    tmpl = templates(case["setup"]["template"])
    tmp = str(tmp_path)
    twin = make_twin(tmpl, os.path.join(tmp, "t1", "repo"))
    o = run_script(GP, fill(case["argv"], twin, tmpl), twin, tmpl, os.path.join(tmp, "run"))
    pc = run_script(PC, ["--repo", twin], twin, tmpl, os.path.join(tmp, "pc"))
    rep = answer_of(pc) or {}
    runner = (rep.get("runners") or {}).get(pr["runner"]) or {}
    proof = (runner.get("proofs") or {}).get(pr["proof"]) or {}
    want = tgp.oracle_inputs(twin, ["ci/adapter-a.py", "ci/runner-a.yml"])[0]
    problems = []
    if proof.get("verdict") != pr["verdict"]:
        problems.append(f"PC reads proof {pr['proof']} as {proof.get('verdict')!r}, want {pr['verdict']!r}")
    if runner.get("current_hash") != want:
        problems.append(f"PC's current_hash {runner.get('current_hash')!r}, want the 0.1 digest {want!r}")
    if proof.get("input_hash") != runner.get("current_hash"):
        problems.append(f"the proof's input_hash {proof.get('input_hash')!r} is not current_hash")
    assert not problems, (f"C-INFRA-02 PC read after {pr['after']} (GP exit {o['exit']}, "
                          f"{last_line(o['stderr'])!r}; PC exit {pc['exit']}, {pc['stderr'][-200:]!r}): "
                          + " | ".join(problems))


@pytest.mark.parametrize("cid", CASES2)
def test_C_INFRA_02_known_bad_reads_red(cid, base0, templates, tmp_path):
    """@claim C-INFRA-02 B_f on row <cid>: a correct flagged observation, made test-only from a GP0 twin run
    without the flag, reads clean against the other GP0 twin; every must_read_red perturbation reads red."""
    case = FX2["cases"][cid]
    name = FX2["name"]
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

def argv3(case, form):
    src = case["forms"][form] if form else case
    return src["argv"], src["misuse"]


@pytest.mark.parametrize("cid,form", CASES3, ids=IDS3)
def test_C_INFRA_03_misuse_refuses_and_writes_nothing(cid, form, base0, templates, tmp_path):
    """@claim C-INFRA-03 on misuse row <cid>: exit 2, nothing on stdout, GP0's usage text as the start of stderr, a
    last stderr line that starts `gate_phase.py: error: ` and (03a-03p) names --checker-name, ledger bytes
    unchanged, no-spawn marker absent. Control: the same argv without the misuse tokens, on its own twin,
    exits control_exit, so the refusal comes from the misuse alone."""
    case = FX3["cases"][cid]
    argv, misuse = argv3(case, form)
    tmpl = templates(case["setup"]["template"])
    tmp = str(tmp_path)
    twin = make_twin(tmpl, os.path.join(tmp, "t0", "repo"))
    o = run_script(GP, fill(argv, twin, tmpl), twin, tmpl, os.path.join(tmp, "run"))
    problems = check_03(o, base0["usage"], names_flag=cid <= "03p")
    ctl_twin = make_twin(tmpl, os.path.join(tmp, "t1", "repo"))
    ctl = run_script(GP, fill(drop_once(argv, misuse), ctl_twin, tmpl), ctl_twin, tmpl, os.path.join(tmp, "ctl"))
    if ctl["exit"] != case["control_exit"]:
        problems.append(f"control (argv without {misuse}) exit {ctl['exit']}, want {case['control_exit']}: "
                        f"{last_line(ctl['stderr'])!r}")
    assert not problems, f"C-INFRA-03 {cid}{'-' + form if form else ''}: " + " | ".join(problems)


def test_C_INFRA_03_red_today_pair_T2(templates, tmp_path):
    """@claim C-INFRA-03 red-today pair (claims 0.6 T2): exit 2 alone holds at base, so this pair proves the lane
    can tell base from build: the flag on infra:runner-a is no misuse and writes one row with checker
    red-canary. Red today."""
    p = t2_problems(templates, str(tmp_path), FX3["pair"]["argv"])
    assert not p, "C-INFRA-03 pair T2: " + " | ".join(p)


def test_C_INFRA_03_b_o_flag_on_spec_stage(base0, templates, tmp_path):
    """@claim C-INFRA-03 B_o: a live GP run with the flag on stage spec (after a spec run, with --force) exits 2
    with the refusal shape and leaves the ledger bytes as they were."""
    bo = FX3["b_o"]
    tmpl = templates("yes")
    tmp = str(tmp_path)
    twin = make_twin(tmpl, os.path.join(tmp, "t0", "repo"))
    seed = run_script(base0["gp"], fill(bo["seed"], twin, tmpl), twin, tmpl, os.path.join(tmp, "seed"))
    assert seed["exit"] == 0, f"seed run (GP0): exit {seed['exit']} {seed['stderr'][-300:]!r}"
    o = run_script(GP, fill(bo["argv"], twin, tmpl), twin, tmpl, os.path.join(tmp, "run"))
    problems = check_03(o, base0["usage"], names_flag=True)
    assert not problems, "C-INFRA-03 B_o: " + " | ".join(problems)


@pytest.mark.parametrize("cid,form", CASES3_BF, ids=IDS3_BF)
def test_C_INFRA_03_known_bad_reads_red(cid, form, base0, templates, tmp_path):
    """@claim C-INFRA-03 B_f on row <cid>: GP0's refusal of the misuse reads clean; every must_read_red
    perturbation reads red. Row 03n stays out: GP0 itself fails it (its test reads red today)."""
    case = FX3["cases"][cid]
    argv, _ = argv3(case, form)
    tmpl = templates(case["setup"]["template"])
    tmp = str(tmp_path)
    twin = make_twin(tmpl, os.path.join(tmp, "t0", "repo"))
    o = run_script(base0["gp"], fill(argv, twin, tmpl), twin, tmpl, os.path.join(tmp, "run"))
    names = cid <= "03p"
    clean = check_03(o, base0["usage"], names)
    assert not clean, f"C-INFRA-03 {cid}: GP0's refusal should read clean: {clean}"
    for pid in case["must_read_red"]:
        assert pid in FX3["perturbations"], pid
        assert check_03(perturb(o, pid), base0["usage"], names), (
            f"C-INFRA-03 {cid}: {pid} ({FX3['perturbations'][pid]}) read clean")
