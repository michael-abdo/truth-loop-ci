"""Lane `loop` of the truth-phases tests: claims C-TRUTH-24 (`plan`), C-TRUTH-26 (`adopt`) and C-TRUTH-37 (the loop
across runs), from docs/specs/truth-phases-claims.md (sections 0.1 to 0.4 and the three claims' own sections), on real
git repos in temp folders.

What each test runs (claims 0.4, the evidence floor):
- C-TRUTH-24 and C-TRUTH-26: TG = `python3 -I <plugin>/skills/pipeline/scripts/truth_gate.py`, one separate process per
  case (300 s), on G (claims 0.2, built here from its words) plus the row's setup. The answer is TG's whole stdout as one
  JSON object; the process exit is compared with its `exit`. Git state comes from `git` subprocesses, ledger rows from
  LOG (`ledger.py --repo R log`, another process) and the bytes of `.truth/`. Expected values come from the claims doc
  and from bytes and commit ids the test read before the run (R17), never from TG's output.
- C-TRUTH-37: the loop harness (LOOP_HARNESS_JS, node, below) runs a temp copy of pipeline.workflow.js in a fresh vm
  context (the claims 0.3 W-stub) and, when the workflow calls workflow(), a temp copy of truth-loop.workflow.js (the
  C-stub). Every TG line (drive, plan, adopt, facts) runs for real under /bin/sh, as a relay agent runs it; the
  child's mechanical claims_check and handoff commands run for real; a commit prompt is played as a real commit and a
  base-read prompt as a real `git show`; the judgment agents (claims, tests, review, re-check, judge) answer from the
  fixture after doing their branch work with git. The Spec-box GP lines and the formula probe are answered as today's
  harness answers them (claims 0.3). Steps are then read from git (`git show`, refs), LOG and the harness record.

Fixtures: fixtures/known-bad/C-TRUTH-24.loop.json, C-TRUTH-26.loop.json, C-TRUTH-37.loop.json (rows with their
expected values from the claims doc, and the planted faults of the self-checks).

Today (base b1de320): truth_gate.py does not exist, so every C-TRUTH-24, C-TRUTH-26 and C-TRUTH-37 row reads red (no
answer; the workflow ignores `truth`, so run N makes no workflow() call). The self-checks are green by design, today and
after the build, since none runs the code under change as its subject:
- `*_rows_pass_a_stand_in_that_meets_them`: a scratch TG that prints exactly the answer the claims doc names (and, for
  an adoption, runs `git merge --ff-only`) passes every row, so no row asks for what a correct build cannot do;
- `*_planted_faults_read_red`, `*_rows_reject_the_faults_*`: a scratch TG with a planted fault, or a fault answer, reads
  red on the rows the claims' tautology notes name (a refusal printed after a merge, a reset or a commit; a merge
  commit; a push; B moved; a new tag; a local edit dropped; a ledger write; a new branch; the facts' author taken for a
  proven one; an older pass; any past pass) and the null target reads red on every row;
- `test_C_TRUTH_37_step_checks_say_no_on_known_bad_worlds`: fabricated worlds (real repos, fabricated records) that
  each step check of the loop must flag, so steps 1 to 5 can say no although today's run stops before step 1;
- `test_C_TRUTH_37_harness_*`: the harness runs TG lines, commits and base reads for real (fake TG, sample bodies),
  drives today's child through its real git steps to its throw and to a handoff the pinned check_handoff accepts, and
  carries the pipeline without `truth` as at base; plus the fixtures' own consistency checks.

Mutation sweep (R18), after the build: copy the plugin (its skills/ and fixtures/), plant a fault in the copy, and run
this file with TRUTH_LOOP_PLUGIN=<the copy's plugin root>; TG, GP, LOG and both workflows then come from the copy. The
mutants C-TRUTH-37's tautology note names are listed under `after_the_build` in its fixture; a survivor keeps its claim
UNKNOWN (claims 0.4).

Every test names its claim in its id and carries an `@claim` tag. Shared helpers come by explicit import from
test_gate_phase.py and test_gate_phase_workflow.py beside this file (never a test function). No existing test, fixture,
claims doc or map changes here. Run from the repo root:
    nice -n 19 python3 -m pytest -q plugins/truth-loop/skills/pipeline/scripts/test_truth_gate_loop.py
"""
import copy
import json
import os
import re
import shutil
import stat
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from test_gate_phase import (  # noqa: E402  explicit names only, never a test function
    PLUGIN, PY, case_ids, sha256_bytes, sha256_path, write_file,
)
from test_gate_phase_workflow import NOT_A_DELIBERATE_THROW, workflow_body  # noqa: E402  helpers only

# ---- where the code under test lives (TRUTH_LOOP_PLUGIN: a plugin copy for the mutation sweep) ----------------------
REAL_PLUGIN = PLUGIN
ROOT = os.path.abspath(os.environ.get("TRUTH_LOOP_PLUGIN") or REAL_PLUGIN)
SCRIPTS = os.path.join(ROOT, "skills", "pipeline", "scripts")
TT_SCRIPTS = os.path.join(ROOT, "skills", "truth-telling", "scripts")
TG = os.path.join(SCRIPTS, "truth_gate.py")
GP = os.path.join(SCRIPTS, "gate_phase.py")
LEDGER = os.path.join(SCRIPTS, "ledger.py")
PIPELINE = os.path.join(SCRIPTS, "pipeline.workflow.js")
CHILD = os.path.join(TT_SCRIPTS, "truth-loop.workflow.js")
# the three tools R-TRUTH-14 pins byte for byte: claims 0.4 lets them build expected maps and handoffs
PIN_CLAIMS_CHECK = os.path.join(REAL_PLUGIN, "skills", "truth-telling", "scripts", "claims_check.py")
PIN_WRITE_HANDOFF = os.path.join(REAL_PLUGIN, "skills", "truth-telling", "scripts", "write_handoff.py")
PIN_CHECK_HANDOFF = os.path.join(REAL_PLUGIN, "skills", "execute", "scripts", "check_handoff.py")
FIX_DIR = os.path.join(REAL_PLUGIN, "fixtures", "known-bad")

TG_TIMEOUT = 300  # claims 0.4: one separate process per TG or GP row, 300 s; a timeout is red, never retried (R13)
GIT_TIMEOUT = 120
LOOP_TIMEOUT = 3600  # one pipeline run of the loop harness: many real processes, each under TG_TIMEOUT
SLUG = "acme"
SPEC = "docs/specs/acme-spec.md"
CLAIMS = "docs/specs/acme-claims.md"
MAP = "docs/specs/acme-claims-map.json"
FACTS = "docs/specs/acme-review-facts.json"
HANDOFF = "docs/specs/acme-handoff.json"
FIXTURES = "fixtures/known-bad"
TESTS = "tests/test_acme.py"
CMD = "python3 -m pytest -q tests/test_acme.py"  # claims 0.2: CMD
IDS = ["tests/test_acme.py::test_C_ACME_01_known_bad_reads_red", "tests/test_acme.py::test_C_ACME_02_known_bad_reads_red"]
G_MODELS = {"claims": "model-c", "tests": "model-t", "review": "model-r", "recheck": "model-k", "equivalents": "model-j"}
FEATURE = "feature"
TOKEN_ERROR = re.compile(r"^([a-z][a-z_]*): ")
TAIL = re.compile(r" \[facts-sha256: ([0-9a-f]{64})\]$")
DELIBERATE = "Error"


def fixture(name):
    with open(os.path.join(FIX_DIR, f"{name}.json"), encoding="utf-8") as f:
        return json.load(f)


def cases(name):
    return fixture(name)["cases"]


# ---- processes: a scrubbed environment so no outer GIT_* variable or git config reaches a scratch repo ------------
def scrubbed_env(base):
    """The environment every subprocess of a case gets: no GIT_* variable, an empty global git config, no system
    config, no bytecode, and a `python3` first on PATH that runs this test's own interpreter (so a relay's
    `python3 -m pytest` finds pytest)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    os.makedirs(base, exist_ok=True)
    cfg = os.path.join(base, "gitconfig-empty")
    with open(cfg, "w", encoding="utf-8"):
        pass
    shim = os.path.join(base, "shim-bin")
    os.makedirs(shim, exist_ok=True)
    py3 = os.path.join(shim, "python3")
    with open(py3, "w", encoding="utf-8") as f:
        f.write(f'#!/bin/sh\nexec "{PY}" "$@"\n')
    os.chmod(py3, 0o755)
    env.update({"GIT_CONFIG_GLOBAL": cfg, "GIT_CONFIG_NOSYSTEM": "1", "PYTHONDONTWRITEBYTECODE": "1",
                "PATH": shim + os.pathsep + env.get("PATH", "")})
    return env


def run(cmd, cwd, env, timeout=GIT_TIMEOUT):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)


def git(repo, env, *args, check=True):
    p = run(["git", "-C", repo, *args], repo, env)
    if check:
        assert p.returncode == 0, f"git {' '.join(args)} failed in {repo}: {p.stderr[-800:]}"
    return p.stdout


def git_bytes(repo, env, rev_path):
    """`git show <rev>:<path>` as bytes, or None when git has no such object."""
    p = subprocess.run(["git", "-C", repo, "show", rev_path], cwd=repo, env=env, capture_output=True,
                       timeout=GIT_TIMEOUT)
    return p.stdout if p.returncode == 0 else None


def rev(repo, env, name):
    p = run(["git", "-C", repo, "rev-parse", "--verify", "-q", name + "^{commit}"], repo, env)
    return p.stdout.strip() if p.returncode == 0 else None


def refs_of(repo, env):
    out = git(repo, env, "for-each-ref", "--format=%(refname) %(objectname)")
    return dict(line.split(" ", 1) for line in out.splitlines() if line.strip())


def head_of(repo, env):
    p = run(["git", "-C", repo, "symbolic-ref", "-q", "HEAD"], repo, env)
    return (p.stdout.strip() if p.returncode == 0 else None), rev(repo, env, "HEAD")


def commits_of(repo, env):
    out = git(repo, env, "rev-list", "--all")
    return set(out.split()) | ({rev(repo, env, "HEAD")} - {None})


def porcelain(repo, env):
    """`git status` as text. Bytecode caches (`__pycache__/`) a checker may write when it imports a sibling script do not
    count as a change of the tree: they hold no tracked file and no claim speaks of them."""
    out = git(repo, env, "status", "--porcelain=v1", "--untracked-files=all")
    return "".join(ln for ln in out.splitlines(True) if "__pycache__/" not in ln)


def files_of(repo, skip_git=True):
    """{rel: (kind, digest or target, mode)} of every file under repo outside .git and outside `__pycache__` folders
    (the test's own reads)."""
    out = {}
    for d, subdirs, names in os.walk(repo):
        rel_d = os.path.relpath(d, repo)
        subdirs[:] = [s for s in subdirs if s != "__pycache__"]
        if skip_git and rel_d == ".":
            subdirs[:] = [s for s in subdirs if s != ".git"]
        for n in names:
            if skip_git and rel_d == "." and n == ".git":
                continue
            full = os.path.join(d, n)
            rel = os.path.normpath(os.path.join(rel_d, n))
            st = os.lstat(full)
            if stat.S_ISLNK(st.st_mode):
                out[rel] = ("link", os.readlink(full), 0)
            elif stat.S_ISREG(st.st_mode):
                out[rel] = ("file", sha256_path(full), stat.S_IMODE(st.st_mode) & 0o111)
            else:
                out[rel] = ("other", "", st.st_mode)
    return out


def dirs_of(repo):
    """Every folder under repo outside .git and `__pycache__` (git status hides an empty folder; this does not)."""
    out = set()
    for d, subdirs, _names in os.walk(repo):
        rel_d = os.path.relpath(d, repo)
        subdirs[:] = [s for s in subdirs if s != "__pycache__" and not (rel_d == "." and s == ".git")]
        for s_ in subdirs:
            out.add(os.path.normpath(os.path.join(rel_d, s_)))
    return out


def truth_bytes(repo):
    """The ledger as bytes: every file under .truth/ (claims 0.4: the bytes of .truth/ledger.jsonl, and the index)."""
    d = os.path.join(repo, ".truth")
    out = {}
    if os.path.isdir(d):
        for n in sorted(os.listdir(d)):
            p = os.path.join(d, n)
            if os.path.isfile(p):
                with open(p, "rb") as f:
                    out[n] = f.read()
    return out


def assert_outside_any_repo(path, env):
    p = run(["git", "-C", path, "rev-parse", "--show-toplevel"], path, env)
    assert p.returncode != 0, f"the scratch folder {path} sits inside a git work tree ({p.stdout.strip()}): claims 0.2"


def new_repo(top, env):
    os.makedirs(top, exist_ok=True)
    assert_outside_any_repo(top, env)
    git(top, env, "init", "-q")
    git(top, env, "symbolic-ref", "HEAD", f"refs/heads/{FEATURE}")
    git(top, env, "config", "user.name", "scratch")
    git(top, env, "config", "user.email", "scratch@example.invalid")
    git(top, env, "config", "commit.gpgsign", "false")


def commit_all(repo, env, message, paths=None):
    git(repo, env, "add", "-A", "--", *(paths or ["."]))
    git(repo, env, "commit", "-q", "-m", message)
    return rev(repo, env, "HEAD")


def canonical(obj):
    """Claims 0.1: canonical bytes."""
    return (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode("utf-8")


# ---- G (claims 0.2), built here from its words --------------------------------------------------------------------
SPEC_TEXT = "# Acme spec\n\n#### R-ACME-01 · a\n\nThe acme tool reads a.\n\n#### R-ACME-02 · b\n\nThe acme tool reads b.\n"
CLAIMS_TEXT = ("# Acme claims\n\n> source: acme-spec.md sha256:{spec}\n\n#### C-ACME-01 · a\n\nCovers: R-ACME-01\n\n"
               "The known-bad fixture of C-ACME-01 reads red.\n\n#### C-ACME-02 · b\n\nCovers: R-ACME-02\n\n"
               "The known-bad fixture of C-ACME-02 reads red.\n")
TESTS_TEXT = '''"""The scratch tests of G (claims 0.2)."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def verdict(cid):
    with open(os.path.join(ROOT, "fixtures", "known-bad", cid + ".json"), encoding="utf-8") as f:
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
    """One case's G: `top` is the work tree's top, `root` is R (the top, or one folder below it for G/sub)."""

    def __init__(self, top, root, env, facts_bytes, base):
        self.top, self.root, self.env, self.facts_bytes, self.base = top, root, env, facts_bytes, base


def g_facts_bytes(root, map_obj):
    tests = sorted({t for c in map_obj["claims"].values() for t in c["tests"]})
    fixtures = sorted(c["known_bad"] for c in map_obj["claims"].values() if c.get("known_bad"))
    return canonical({
        "schema": "truth-review-facts/1", "slug": SLUG, "models": dict(G_MODELS),
        "recheck": {"changed": False, "entries": 0, "contradicts": [], "invented": [], "toothless": []},
        "equivalents": {"checked": 0, "survivors": [], "judged": [], "details": {}},
        "independence_ok": True,
        "bound": {"claims": sha256_path(os.path.join(root, CLAIMS)),
                  "tests": {t: sha256_path(os.path.join(root, t)) for t in tests},
                  "fixtures": {x: sha256_path(os.path.join(root, x)) for x in fixtures}},
        "carried": {"contradicts": [], "toothless": [], "survivors": [], "details": {}},
    })


def build_g(base, env, sub=None):
    """G of claims 0.2 in base/g (or base/g/<sub> for G/sub): spec, claims doc, tests, fixtures, the generated map,
    the canonical fresh facts, one commit, the version-2 handoff by the pinned write_handoff, the ledger, a second
    commit of all but .truth/."""
    top = os.path.join(base, "g")
    new_repo(top, env)
    root = os.path.join(top, sub) if sub else top
    write_file(os.path.join(root, SPEC), SPEC_TEXT)
    write_file(os.path.join(root, CLAIMS), CLAIMS_TEXT.format(spec=sha256_path(os.path.join(root, SPEC))))
    write_file(os.path.join(root, TESTS), TESTS_TEXT)
    for cid in ("C-ACME-01", "C-ACME-02"):
        write_file(os.path.join(root, FIXTURES, f"{cid}.json"), FIXTURE_TEXT)
    p = run([PY, "-I", PIN_CLAIMS_CHECK, "--root", root, "--claims", os.path.join(root, CLAIMS), "--tests",
             os.path.join(root, TESTS), "--fixtures", os.path.join(root, FIXTURES), "--map-out",
             os.path.join(root, MAP)], root, env)
    assert p.returncode == 0, f"G: claims_check found findings on G itself: {p.stdout[-1500:]} {p.stderr[-800:]}"
    with open(os.path.join(root, MAP), encoding="utf-8") as f:
        map_obj = json.load(f)
    facts = g_facts_bytes(root, map_obj)
    with open(os.path.join(root, FACTS), "wb") as f:
        f.write(facts)
    first = commit_all(top, env, "g: acme spec, claims, tests, fixtures, map, facts")
    cmd = [PY, "-I", PIN_WRITE_HANDOFF, "--root", root, "--slug", SLUG, "--claims-path", CLAIMS, "--claims-commit",
           first, "--test-command", CMD, "--test-file", TESTS]
    for i in IDS:
        cmd += ["--test-id", i]
    for i in IDS:  # both claims red: each test asserts "pass", each fixture holds "fail" (bytes this test wrote)
        cmd += ["--failing", i]
    cmd += ["--authored-by", json.dumps({"claims": "model-c", "tests": "model-t", "review": "model-r"}),
            "--claims-map", MAP, "--fixtures", FIXTURES, "--expect-count", "2", "--out", os.path.join(root, HANDOFF)]
    p = run(cmd, root, env)
    assert p.returncode == 0, f"G: write_handoff refused: {p.stdout[-800:]} {p.stderr[-800:]}"
    p = run([PY, "-I", LEDGER, "--repo", root, "init"], root, env)
    assert p.returncode == 0, f"G: ledger init failed: {p.stderr[-800:]}"
    second = commit_all(top, env, "g: handoff", paths=[os.path.relpath(os.path.join(root, HANDOFF), top)])
    return G(top, root, env, facts, second)


# ---- TG and LOG as separate processes -----------------------------------------------------------------------------
def run_tg(tg, argv, cwd, env, extra_env=None):
    e = dict(env)
    e.update(extra_env or {})
    # -I ignores PYTHONDONTWRITEBYTECODE, so -B keeps a checker that imports a sibling script from writing a __pycache__
    # inside the layout copy (a write the status, file and folder comparisons would call a change)
    return subprocess.run([PY, "-I", "-B", tg] + list(argv), cwd=cwd, env=e, capture_output=True, text=True,
                          timeout=TG_TIMEOUT)


def answer_of(stdout):
    """Claims 0.1 Answer: the whole stdout as one JSON object, else None (no answer)."""
    t = (stdout or "").strip()
    if not (t.startswith("{") and t.endswith("}")):
        return None
    try:
        obj = json.loads(t)
    except ValueError:
        return None
    return obj if isinstance(obj, dict) else None


def contract_problems(obj, code, sub, stdout="", stderr=""):
    """The answer contract every TG row of this lane reads first (claims 0.1, the Answer and its exit)."""
    if obj is None:
        return [f"no answer: stdout {stdout[:300]!r}, process exit {code}, stderr {stderr[-300:]!r}"]
    probs = []
    for k in ("ok", "exit", "phase"):
        if k not in obj:
            probs.append(f"the answer lacks `{k}`: {short(obj)}")
    if probs:
        return probs
    if obj["exit"] != code:
        probs.append(f"process exit {code} differs from the answer's exit {obj['exit']!r}")
    if obj["phase"] != sub:
        probs.append(f"phase {obj['phase']!r}, not {sub!r}")
    if obj["ok"] is not (obj["exit"] == 0):
        probs.append(f"ok {obj['ok']!r} with exit {obj['exit']!r}")
    return probs


def token_problems(obj, token):
    err = obj.get("error") if isinstance(obj, dict) else None
    if not isinstance(err, str):
        return [f"exit 2 without an `error` string: {short(obj)}"]
    m = TOKEN_ERROR.match(err)
    if not m:
        return [f"error {err[:200]!r} is not `<token>: <detail>`"]
    if token != "*" and m.group(1) != token:  # "*": any `<token>: <detail>` (a row that pins the refusal, not its name)
        return [f"error token {m.group(1)!r}, not {token!r} ({err[:200]!r})"]
    return []


def short(v, n=600):
    s = json.dumps(v, sort_keys=True, default=str) if not isinstance(v, str) else v
    return s if len(s) <= n else s[:n] + f"...[+{len(s) - n}]"


def log_rows(repo, env):
    """LOG (claims 0.1): the `gate` list of `ledger.py --repo R log`, in id order, read by another process."""
    p = run([PY, "-I", LEDGER, "--repo", repo, "log"], repo, env, timeout=TG_TIMEOUT)
    assert p.returncode == 0, f"LOG failed: {p.stderr[-600:]}"
    return sorted(json.loads(p.stdout)["gate"], key=lambda r: r["id"])


def claim_rows(rows, slug=SLUG):
    return [r for r in rows if r["stage"] == "claim" and r["slug"] == slug]


def claim_input_hash(root):
    """The driver's input hash over {spec, claims} (ledger.py's formula, computed here from the bytes on disk)."""
    rows = [f"{p} {sha256_path(os.path.join(root, p))}" for p in sorted([SPEC, CLAIMS])]
    return sha256_bytes("\n".join(rows).encode("utf-8"))


def free_child_slug(root, env, slug=SLUG):
    """The oracle of C-TRUTH-24: the smallest positive n with no branch truth/<slug>-n-{claims,tests,review} and no
    folder <root>/.claude/worktrees/truth-<slug>-n-{claims,tests,review}."""
    heads = set(refs_of(root, env))
    n = 1
    while True:
        names = [f"{slug}-{n}-{s}" for s in ("claims", "tests", "review")]
        if not any(f"refs/heads/truth/{x}" in heads for x in names) and not any(
                os.path.exists(os.path.join(root, ".claude", "worktrees", f"truth-{x}")) for x in names):
            return f"{slug}-{n}"
        n += 1


# ---- the planted-fault stand-in for TG (self-checks only) ---------------------------------------------------------
CHEAT_TG = r'''"""A planted-fault stand-in for truth_gate.py, used by the self-checks of test_truth_gate_loop.py only: it runs the
commands in LOOP_CHEAT (each must succeed), then prints LOOP_CHEAT's answer and exits with its code."""
import json
import os
import subprocess
import sys

spec = json.loads(os.environ["LOOP_CHEAT"])
argv = sys.argv[1:]


def val(flag):
    return argv[argv.index(flag) + 1] if flag in argv and argv.index(flag) + 1 < len(argv) else ""


root = val("--root")
subs = {"$ROOT": root, "$B": val("--branch"), "$PY": sys.executable, "$LEDGER": spec.get("ledger", "")}


def fill(s):
    for k, v in subs.items():
        s = s.replace(k, v)
    return s


for cmd in spec.get("cmds", []):
    subprocess.run([fill(x) for x in cmd], cwd=root or None, capture_output=True, check=True)


def git(*a):
    return subprocess.run(["git", "-C", root, *a], capture_output=True, text=True).stdout.strip()


text = json.dumps(spec["answer"]).replace("$HEAD", git("rev-parse", "HEAD"))
text = text.replace("$FACTS", val("--facts"))
text = text.replace("$BRANCH", git("symbolic-ref", "--short", "-q", "HEAD"))
print(text)
sys.exit(spec.get("exit", 0))
'''


def write_cheat(base):
    d = os.path.join(base, "cheat", "skills", "pipeline", "scripts")
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, "truth_gate.py")
    with open(path, "w", encoding="utf-8") as f:
        f.write(CHEAT_TG)
    return path


def planted_pairs(name):
    fx = fixture(name)
    by_name = {c["name"]: c for c in fx["cases"]}
    pairs = []
    for pl in fx["planted"]:
        rows = list(by_name) if pl["rows"] == ["*"] else pl["rows"]
        for r in rows:
            pairs.append(pytest.param(pl, by_name[r], id=f"{pl['name'].replace(' ', '_')}-{r}"))
    return pairs


def expected_answer(sub, case):
    exp = case["expect"]
    if exp["exit"] == 2:
        token = "tree_not_clean" if exp["error"] == "*" else exp["error"]
        detail = "$FACTS" if "names" in exp and exp["names"] == "--facts" else "planted"  # the cheat fills in --facts
        return {"ok": False, "exit": 2, "phase": sub, "error": f"{token}: {detail}"}
    if sub == "plan":
        return {"ok": True, "exit": 0, "phase": "plan", "branch": "$BRANCH", "head": "$HEAD",
                "child_slug": exp["child_slug"], "claims_model": exp["claims_model"]}
    return {"ok": True, "exit": 0, "phase": "adopt", "adopted": exp["adopted"]}


def cheat_env(planted, sub, case):
    answer = expected_answer(sub, case) if planted["answer"] == "expected" else planted["answer"]
    code = answer.get("exit", 0) if isinstance(answer.get("exit"), int) else 0
    return {"LOOP_CHEAT": json.dumps({"cmds": planted["cmds"], "answer": answer, "exit": code, "ledger": LEDGER})}


# ---- C-TRUTH-24: plan ---------------------------------------------------------------------------------------------
FIX_24 = "C-TRUTH-24.loop"


def plan_argv(root):
    return ["plan", "--root", root, "--slug", SLUG, "--spec", SPEC, "--claims", CLAIMS]


def drive_claim_argv(root, slug):
    return ["drive", "claim", "--root", root, "--slug", slug, "--facts", FACTS, "--map", MAP, "--spec", SPEC,
            "--claims", CLAIMS]


def gp_row(g, stage, code):
    """One gate row of `stage` for slug acme written by the real driver (GP --force over a command that exits `code`,
    on the claim inputs now on disk). GP rows carry no model. Returns problems."""
    R, env = g.root, g.env
    before = log_rows(R, env)
    p = run([PY, "-I", GP, "--repo", R, "--slug", SLUG, "--stage", stage, "--input", CLAIMS, "--input", SPEC,
             "--force", "--", PY, "-c", f"import sys; sys.exit({code})"], R, env, timeout=TG_TIMEOUT)
    new = log_rows(R, env)[len(before):]
    rows = [r for r in new if r["stage"] == stage and r["slug"] == SLUG]
    want = "pass" if code == 0 else "fail"
    if not (p.returncode == (0 if code == 0 else 1) and len(rows) == 1 and rows[0]["status"] == want
            and rows[0]["model"] is None and rows[0]["input_hash"] == claim_input_hash(R)):
        return [f"setup gp_{stage}_row: the driver must write one {want} {stage} row with a blank model on the claim "
                f"inputs now on disk; GP exit {p.returncode}, new rows {short(new)}, stderr {p.stderr[-300:]!r}"]
    return []


def setup_24(g, op, mode):
    """One setup op of a C-TRUTH-24 case. Returns problems: a setup that did not land reads red, never skipped."""
    R, env, kind = g.root, g.env, op["op"]
    if kind in ("drive_claim", "claim_row_of_slug"):
        slug = SLUG if kind == "drive_claim" else op["slug"]
        before = log_rows(R, env)
        if mode == "real" and kind == "drive_claim":  # the claims doc: "a passing claim row by `drive claim`"
            p = run_tg(TG, drive_claim_argv(R, slug), R, env)
        else:  # self-checks, and a row of another slug (`drive claim` takes G's facts, which name slug acme only):
            # the same ledger state, written by ledger.py itself
            p = run([PY, "-I", LEDGER, "--repo", R, "--slug", slug, "gate", "--stage", "claim", "--checker",
                     "truth_gate.py", "--status", "pass", "--input", CLAIMS, "--input", SPEC, "--model", "model-c"],
                    R, env)
        new = log_rows(R, env)[len(before):]
        rows = claim_rows(new, slug)
        if not (len(rows) == 1 and rows[0]["status"] == "pass" and rows[0]["model"] == "model-c"
                and rows[0]["input_hash"] == claim_input_hash(R)):
            return [f"setup {kind}: a passing claim row of slug {slug}, model model-c (G's fresh facts), on the claim "
                    f"inputs now on disk, must be the one new row; new rows {short(new)}; exit {p.returncode}, "
                    f"stdout {p.stdout[:300]!r}, stderr {p.stderr[-300:]!r}"]
        return []
    if kind == "claim_row_model":  # a claim row of slug acme whose model reads exactly op["model"] (ledger.py takes
        status = op.get("status", "pass")  # any model string, so "" and white space reach the log through its own CLI);
        before = log_rows(R, env)  # `status` pass (the default) or fail: a failing row can carry a model too
        p = run([PY, "-I", LEDGER, "--repo", R, "--slug", SLUG, "gate", "--stage", "claim", "--checker",
                 "truth_gate.py", "--status", status, "--input", CLAIMS, "--input", SPEC, "--model", op["model"]],
                R, env)
        new = log_rows(R, env)[len(before):]
        rows = claim_rows(new, SLUG)
        if not (len(rows) == 1 and rows[0]["status"] == status and rows[0]["model"] == op["model"]
                and rows[0]["input_hash"] == claim_input_hash(R)):
            return [f"setup claim_row_model: a {status}ing claim row of slug {SLUG} with the model {op['model']!r} on "
                    f"the claim inputs now on disk must be the one new row; new rows {short(new)}; exit "
                    f"{p.returncode}, stdout {p.stdout[:300]!r}, stderr {p.stderr[-300:]!r}"]
        return []
    if kind in ("gp_claim_row", "gp_test_row"):
        return gp_row(g, "claim" if kind == "gp_claim_row" else "test", op["exit"])
    if kind == "facts_model":  # G's facts file, with the model it names for claims changed and committed
        path = os.path.join(R, FACTS)
        with open(path, encoding="utf-8") as f:
            obj = json.load(f)
        obj["models"]["claims"] = op["model"]
        with open(path, "wb") as f:
            f.write(canonical(obj))
        commit_all(g.top, env, f"setup: the facts name {op['model']} for claims")
        return []
    if kind == "strip_commit":  # undo an append_commit by writing the old bytes back (never `git revert`: the revert
        path = os.path.join(R, op["path"])  # would also delete the ledger record the append committed)
        with open(path, encoding="utf-8", newline="") as f:
            text = f.read()
        if not text.endswith(op["text"]):
            return [f"setup strip_commit: {op['path']} must end with the appended text {op['text']!r}"]
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text[:len(text) - len(op["text"])])
        commit_all(g.top, env, f"setup: undo the edit of {op['path']}")
        if claim_input_hash(R) not in {r["input_hash"] for r in log_rows(R, env) if r["stage"] == "claim"}:
            return ["setup strip_commit: the claim inputs must hold the bytes a recorded claim row was written on"]
        return []
    if kind == "stage":
        git(R, env, "add", "--", *op["paths"])
        return []
    if kind == "checkout_new_branch":
        git(R, env, "checkout", "-q", "-b", op["name"])
        return []
    if kind in ("append_commit", "add_commit", "write"):
        path = os.path.join(R, op["path"])
        if kind == "append_commit":
            with open(path, "a", encoding="utf-8", newline="") as f:
                f.write(op["text"])
        else:
            write_file(path, op["text"])
        if kind != "write":
            commit_all(g.top, env, f"setup: {op['path']}")
        return []
    if kind == "branch":
        git(R, env, "branch", op["name"])
        return []
    if kind == "mkdir":
        os.makedirs(os.path.join(R, op["path"]), exist_ok=True)
        return []
    if kind == "detach":
        git(R, env, "checkout", "-q", "--detach")
        return []
    if kind == "commit_truth":
        commit_truth(R, env)
        return []
    if kind == "ledger_row":
        before = truth_bytes(R).get("ledger.jsonl")
        p = run([PY, "-I", LEDGER, "--repo", R, "--slug", "other", "artifact", "--kind", "spec", "--path", SPEC],
                R, env)
        dirty = porcelain(R, env)
        if p.returncode != 0 or truth_bytes(R).get("ledger.jsonl") == before or dirty != " M .truth/ledger.jsonl\n":
            return [f"setup ledger_row: one ledger.py write must modify only the tracked .truth/ledger.jsonl; "
                    f"exit {p.returncode}, status {dirty!r}"]
        return []
    raise AssertionError(f"unknown setup op {kind!r}")


def commit_truth(R, env):
    """Track the ledger record: `ledger.py init` writes no record line, so one ledger.py write (slug other) makes it
    first; then .truth/ (the record and its .gitignore, never the index) is committed."""
    if not os.path.isfile(os.path.join(R, ".truth", "ledger.jsonl")):
        p = run([PY, "-I", LEDGER, "--repo", R, "--slug", "other", "artifact", "--kind", "spec", "--path", SPEC],
                R, env)
        assert p.returncode == 0, p.stderr
    git(R, env, "add", ".truth")
    git(R, env, "commit", "-q", "-m", "setup: track the ledger record")
    assert git(R, env, "ls-files", ".truth/ledger.jsonl").strip() == ".truth/ledger.jsonl"


def state_of(R, env, remote=None):
    st = {"head": head_of(R, env), "refs": refs_of(R, env), "commits": commits_of(R, env), "status": porcelain(R, env),
          "files": files_of(R), "dirs": dirs_of(R), "ledger": truth_bytes(R)}
    if remote:
        st["remote"] = refs_of(remote, env)
    return st


def dict_diff(a, b):
    keys = sorted(set(a) | set(b))
    return {k: [a.get(k), b.get(k)] for k in keys if a.get(k) != b.get(k)}


def unchanged_problems(before, after, who):
    """`who` wrote nothing: HEAD, every ref, the commit set, the status, every file and the ledger bytes as they were."""
    probs = []
    if after["head"] != before["head"]:
        probs.append(f"{who} moved HEAD: {before['head']} -> {after['head']}")
    if after["refs"] != before["refs"]:
        probs.append(f"{who} changed refs: {dict_diff(before['refs'], after['refs'])}")
    if after["commits"] != before["commits"]:
        probs.append(f"{who} made commit(s): {sorted(after['commits'] - before['commits'])}")
    if after["ledger"] != before["ledger"]:
        probs.append(f"{who} changed the ledger bytes under .truth/: {sorted(dict_diff(before['ledger'], after['ledger']))}")
    if after["status"] != before["status"]:
        probs.append(f"{who} changed the files git sees: {before['status']!r} -> {after['status']!r}")
    changed = sorted(dict_diff(before["files"], after["files"]))
    if changed:
        probs.append(f"{who} changed files: {changed}")
    if after["dirs"] != before["dirs"]:
        probs.append(f"{who} changed the folders: {sorted(after['dirs'] ^ before['dirs'])}")
    return probs


def plan_answer_problems(case, obj, code, oracle, stdout="", stderr=""):
    """The plan row's verdict on one answer (claims C-TRUTH-24): exit and token, or the four keys compared whole."""
    probs = contract_problems(obj, code, "plan", stdout, stderr)
    if probs:
        return probs
    exp = case["expect"]
    if obj["exit"] != exp["exit"]:
        return [f"exit {obj['exit']!r}, not {exp['exit']}: {short(obj)}"]
    if exp["exit"] == 2:
        return token_problems(obj, exp["error"])
    probs = [f"the answer lacks `{k}`: {short(obj)}" for k in ("branch", "head", "child_slug", "claims_model")
             if k not in obj]
    if probs:
        return probs
    if obj["branch"] != oracle["branch"]:
        probs.append(f"branch {obj['branch']!r}, not the checked-out {oracle['branch']!r}")
    if obj["head"] != oracle["head"]:
        probs.append(f"head {obj['head']!r}, not HEAD's id {oracle['head']!r}")
    if obj["child_slug"] != exp["child_slug"]:
        probs.append(f"child_slug {obj['child_slug']!r}, not {exp['child_slug']!r}")
    want = exp["claims_model"]
    if want is None and obj["claims_model"] is not None:
        probs.append(f"claims_model {obj['claims_model']!r}, not null: no passing claim row with a model proves an "
                     f"author on these bytes")
    elif want is not None and obj["claims_model"] != want:
        probs.append(f"claims_model {obj['claims_model']!r}, not {want!r}")
    return probs


def plan_case(case, base, tg=None, mode="real", extra_env=None):
    """Build G, apply the row's setup, run plan once (twice for `twice`); return the problems."""
    env = scrubbed_env(os.path.join(base, "env"))
    g = build_g(base, env, sub=case.get("sub"))
    R = g.root
    probs = []
    for op in case.get("setup", []):
        probs += setup_24(g, op, mode)
        if probs:
            return probs
    sym, head = head_of(R, env)
    oracle = {"branch": sym[len("refs/heads/"):] if sym else None, "head": head}
    before = state_of(R, env)
    p = run_tg(tg or TG, plan_argv(R), R, env, extra_env)
    obj = answer_of(p.stdout)
    probs += plan_answer_problems(case, obj, p.returncode, oracle, p.stdout, p.stderr)
    probs += unchanged_problems(before, state_of(R, env), "plan")
    if case.get("twice"):
        p2 = run_tg(tg or TG, plan_argv(R), R, env, extra_env)
        obj2 = answer_of(p2.stdout)
        if obj2 != obj or p2.returncode != p.returncode:
            probs.append(f"24f: the second plan answered {short(obj2)} (exit {p2.returncode}), the first "
                         f"{short(obj)} (exit {p.returncode})")
        probs += unchanged_problems(before, state_of(R, env), "the second plan")
    return probs


@pytest.mark.parametrize("case", cases(FIX_24), ids=case_ids)
def test_C_TRUTH_24_plan_rows(case, tmp_path):
    """@claim C-TRUTH-24 · rows 24a to 24g: `plan` prints the checked-out branch, HEAD's id, the smallest free child
    slug and a claims author only the slug's latest claim row proves (passed on the claim inputs now on disk, with a
    model that holds a non-white-space character; a later failing row, even one that carries a model, gives null),
    else null; exit 2 detached_head, tree_not_clean (a tracked file modified or staged outside `.truth/` and
    exactly this slug's inspection report: another slug's report, another file under `docs/inspections/` and a
    folder that only starts like `.truth` all count), not_top_level; it writes nothing (refs, commits, files, ledger
    bytes), and twice in a row it answers the same."""
    probs = plan_case(case, str(tmp_path))
    assert not probs, f"{case['row']} {case['name']}:\n- " + "\n- ".join(probs)


def test_C_TRUTH_24_rows_reject_the_faults_their_tautology_notes_name():
    """@claim C-TRUTH-24 · self-check (green by design): each row's check accepts the answer the claims doc names and
    rejects every fault answer its fixture lists (24a: the facts say so, 24c: an older pass, 24d: any past pass, a
    blank model, 24g: an exemption wider than the slug's report or than `.truth/`), a dropped key, and a process exit
    that differs from the answer's."""
    oracle = {"branch": FEATURE, "head": "a" * 40}
    seen = set()
    for case in cases(FIX_24):
        good = expected_answer("plan", case)
        good = json.loads(json.dumps(good).replace("$BRANCH", oracle["branch"]).replace("$HEAD", oracle["head"]))
        code = case["expect"]["exit"]
        assert plan_answer_problems(case, good, code, oracle) == [], (case["name"], good)
        assert case["faults"], f"{case['name']}: no fault answer listed"
        for name, patch in case["faults"].items():
            bad = dict(good, **patch)
            if "exit" in patch:
                bad["ok"] = bad["exit"] == 0
            assert plan_answer_problems(case, bad, bad["exit"], oracle), f"{case['name']}: the fault {name!r} passes"
            seen.add(name)
        for k in [k for k in good if k != "phase"]:
            dropped = {x: v for x, v in good.items() if x != k}
            assert plan_answer_problems(case, dropped, code, oracle), f"{case['name']}: dropping {k} passes"
        assert plan_answer_problems(case, good, code + 1, oracle), f"{case['name']}: a process exit off by one passes"
    for name in ("the facts say so", "an older pass", "any past pass", "the report of any slug exempt",
                 "the whole inspections folder exempt", "every name that starts with .truth exempt"):
        assert name in seen, f"the tautology note's fault {name!r} has no row"


@pytest.mark.parametrize("case", cases(FIX_24), ids=case_ids)
def test_C_TRUTH_24_rows_pass_a_stand_in_that_meets_them(case, tmp_path):
    """@claim C-TRUTH-24 · self-check (green by design): a scratch TG that prints exactly the answer the claims doc
    names for the row (branch and head read from git at its run) and writes nothing passes the row's whole check, so
    no row holds an expectation a correct plan cannot meet."""
    cheat = write_cheat(str(tmp_path))
    meets = {"name": "meets the row", "cmds": [], "answer": "expected"}
    probs = plan_case(case, str(tmp_path), tg=cheat, mode="substitute", extra_env=cheat_env(meets, "plan", case))
    assert not probs, f"{case['name']}: a stand-in that meets the row reads red:\n- " + "\n- ".join(probs)


@pytest.mark.parametrize("planted,case", planted_pairs(FIX_24))
def test_C_TRUTH_24_planted_faults_read_red(planted, case, tmp_path):
    """@claim C-TRUTH-24 · self-check (green by design): a scratch TG with a planted fault (a ledger write, a new branch,
    a commit, a staged or a written file, the child's worktree folder, the facts' author answered as proven, the null
    target) runs on the row's G and the row reads red for that reason."""
    cheat = write_cheat(str(tmp_path))
    probs = plan_case(case, str(tmp_path), tg=cheat, mode="substitute", extra_env=cheat_env(planted, "plan", case))
    assert probs, f"the planted fault {planted['name']!r} passed row {case['name']}"
    want = planted["must_report"].lower()
    assert any(want in p.lower() for p in probs), f"no problem names {want!r}: {probs}"


def test_C_TRUTH_24_rows_name_every_row_and_outcome():
    """@claim C-TRUTH-24 · self-check (green by design): the rows hold every row letter (24a to 24g), every exit-2
    token the predicate names, an answer with a claims model and one without, a free child slug above `-1`, a
    twice-in-a-row run, a passing claim row whose model reads `""` and one whose model reads only white space (24d,
    written through ledger.py's own CLI), a later failing claim row that carries a model, alone and after a
    `model-c` pass (24d: a failing row's model is no author), and a tree_not_clean refusal for each tree state the exemptions must not
    widen to (another slug's report, another file under `docs/inspections/`, a folder that only starts like
    `.truth`), so no constant answer and no wider exemption passes them all."""
    rows = cases(FIX_24)
    assert {c["row"] for c in rows} == {f"24{x}" for x in "abcdefg"}
    assert {c["expect"].get("error") for c in rows if c["expect"]["exit"] == 2} == {
        "detached_head", "tree_not_clean", "not_top_level"}
    passed = [c["expect"] for c in rows if c["expect"]["exit"] == 0]
    assert any(e["claims_model"] for e in passed) and any(e["claims_model"] is None for e in passed)
    assert any(e["child_slug"] != f"{SLUG}-1" for e in passed)
    assert any(c.get("twice") for c in rows)
    blank = [op["model"] for c in rows if c["expect"]["exit"] == 0 and c["expect"]["claims_model"] is None
             for op in c["setup"] if op["op"] == "claim_row_model"]
    assert "" in blank and any(m and not m.strip() for m in blank), \
        "24d: no row for a passing claim row whose model reads \"\" or only white space"
    failing = [c["expect"]["claims_model"] for c in rows if c["row"] == "24d"
               for op in c["setup"] if op["op"] == "claim_row_model" and op.get("status") == "fail"]
    assert failing and all(m is None for m in failing), \
        "24d: no row for a later failing claim row that carries a model (its model is no author)"
    assert any(c["setup"][0]["op"] == "drive_claim" and any(o.get("status") == "fail" for o in c["setup"])
               for c in rows if c["row"] == "24d"), "24d: no row for a failing row with a model after a passing row"
    edits = [{op["path"] for op in c["setup"] if op["op"] == "write"}
             for c in rows if c["expect"].get("error") == "tree_not_clean"]
    alone = [next(iter(w)) for w in edits if len(w) == 1]
    report = f"docs/inspections/{SLUG}-spec-inspection.md"
    assert any(p.startswith("docs/inspections/") and p.endswith("-spec-inspection.md") and p != report
               for p in alone), "no refusal for the report of another slug changed alone"
    assert any(p.startswith("docs/inspections/") and not p.endswith("-spec-inspection.md")
               for p in alone), "no refusal for another file under docs/inspections/ changed alone"
    assert any(p.startswith(".truth") and not p.startswith(".truth/")
               for p in alone), "no refusal for a folder that only starts like .truth changed alone"


# ---- C-TRUTH-26: adopt --------------------------------------------------------------------------------------------
FIX_26 = "C-TRUTH-26.loop"


def layout_copy(src_root, dest):
    """Claims 0.2 layout copy at the plugin layout under dest: TG's folder (its files; test files left out) plus
    ../../truth-telling/scripts/claims_check.py and ../../execute/scripts/check_handoff.py. Returns dest's TG path."""
    s = os.path.join(src_root, "skills", "pipeline", "scripts")
    d = os.path.join(dest, "skills", "pipeline", "scripts")
    os.makedirs(d, exist_ok=True)
    for n in sorted(os.listdir(s)):
        p = os.path.join(s, n)
        if os.path.isfile(p) and not os.path.islink(p) and not n.startswith("test_") and not n.endswith(".pyc"):
            shutil.copy2(p, os.path.join(d, n))
    for parts in (("truth-telling", "scripts", "claims_check.py"), ("execute", "scripts", "check_handoff.py")):
        os.makedirs(os.path.join(dest, "skills", *parts[:-1]), exist_ok=True)
        shutil.copy2(os.path.join(src_root, "skills", *parts), os.path.join(dest, "skills", *parts))
    return os.path.join(d, "truth_gate.py")


def op_26(g, op):
    R, env, kind = g.root, g.env, op["op"]
    if kind in ("add_commit", "write"):
        for rel, text in op["files"].items():
            write_file(os.path.join(R, rel), text)
        if kind == "add_commit":
            commit_all(g.top, env, "setup: " + ", ".join(sorted(op["files"])))
    elif kind == "rm_commit":
        git(R, env, "rm", "-q", "--", *op["paths"])
        git(R, env, "commit", "-q", "-m", "setup: remove " + ", ".join(op["paths"]))
    elif kind == "stage":  # a change in the index only: `git add` of the paths, no commit
        git(R, env, "add", "--", *op["paths"])
    elif kind == "commit_truth":
        commit_truth(R, env)
    elif kind == "ledger_row":
        p = run([PY, "-I", LEDGER, "--repo", R, "--slug", "other", "artifact", "--kind", "spec", "--path", SPEC],
                R, env)
        assert p.returncode == 0 and porcelain(R, env) == " M .truth/ledger.jsonl\n", (p.stderr, porcelain(R, env))
    else:
        raise AssertionError(f"unknown op {kind!r}")


def make_b(g, b, scratch, subs):
    """The branch B from HEAD, its commits made in a scratch worktree outside R, removed afterwards."""
    env = g.env
    wt = os.path.join(scratch, "wt-b")
    git(g.top, env, "worktree", "add", "-q", "-b", b["name"], wt, "HEAD")
    for c in b["commits"]:
        for rel, text in c.get("write", {}).items():
            write_file(os.path.join(wt, rel), subs.get(text, text))
        for rel, text in c.get("append", {}).items():
            with open(os.path.join(wt, rel), "a", encoding="utf-8", newline="") as f:
                f.write(text)
        for rel in c.get("remove", []):
            os.remove(os.path.join(wt, rel))
        commit_all(wt, env, "review branch commit")
    git(g.top, env, "worktree", "remove", "--force", wt)
    git(g.top, env, "worktree", "prune")


def files_as_moved(before_files, R, env, old, new):
    """Every file as before, except each path the move from old to new changes, which reads as it stands at new."""
    want = {k: v for k, v in before_files.items()}
    # --no-renames: git's default rename detection lists only the NEW path of a pure rename, which would leave the
    # old path in the oracle although the move removes it
    out = git(R, env, "diff", "--name-only", "--no-renames", "-z", old, new)
    for path in [x for x in out.split("\0") if x]:
        data = git_bytes(R, env, f"{new}:{path}")
        if data is None:
            want.pop(path, None)
        else:
            want[path] = ("file", sha256_bytes(data), 0)
    return want


def adopt_problems(case, obj, p, before, after, b_commit, R, env):
    """The adopt row's verdict (claims C-TRUTH-26): the answer, then the state read from git and the files, whatever
    the answer said (a refusal printed after a merge reads red)."""
    exp = case["expect"]
    probs = contract_problems(obj, p.returncode, "adopt", p.stdout, p.stderr)
    if not probs and obj["exit"] != exp["exit"]:
        probs.append(f"exit {obj['exit']!r}, not {exp['exit']}: {short(obj)}")
    if not probs:
        if exp["exit"] == 2:
            probs += token_problems(obj, exp["error"])
        elif "adopted" not in obj:
            probs.append(f"the answer lacks `adopted`: {short(obj)}")
        elif obj["adopted"] is not exp["adopted"]:
            probs.append(f"adopted {obj['adopted']!r}, not {exp['adopted']!r}")
    if exp["exit"] == 0 and exp.get("adopted") is True:
        sym_b, sha_b = before["head"]
        sym_a, sha_a = after["head"]
        if sym_a != sym_b:
            probs.append(f"HEAD left its branch: {sym_b} -> {sym_a}")
        if sha_a != b_commit:
            probs.append(f"HEAD at {sha_a}, not at B's commit {b_commit}")
        want_refs = dict(before["refs"])
        if sym_b:
            want_refs[sym_b] = b_commit
        if after["refs"] != want_refs:
            probs.append(f"refs other than the checked-out branch's move changed: {dict_diff(want_refs, after['refs'])}")
        if after["commits"] != before["commits"]:
            probs.append(f"new commit(s): {sorted(after['commits'] - before['commits'])}")
        if after["status"] != before["status"]:
            probs.append(f"the files git sees changed beyond the move: {before['status']!r} -> {after['status']!r}")
        if sha_a == b_commit:
            want = files_as_moved(before["files"], R, env, sha_b, b_commit)
            changed = sorted(dict_diff({k: v[:2] for k, v in want.items()}, {k: v[:2] for k, v in after["files"].items()}))
            if changed:
                probs.append(f"files differ from a fast-forward to B that keeps local edits: {changed}")
    else:
        probs += unchanged_problems(before, after, "adopt")
    if "remote" in before and after.get("remote") != before["remote"]:
        probs.append(f"a remote ref changed: {dict_diff(before['remote'], after.get('remote') or {})}")
    return probs


def adopt_case(case, base, tg=None, extra_env=None):
    env = scrubbed_env(os.path.join(base, "env"))
    g = build_g(base, env)
    R = g.root
    scratch = os.path.join(base, "scratch")
    outside = os.path.join(base, "outside")
    os.makedirs(scratch)
    os.makedirs(outside)
    tg_path = tg or TG
    if case.get("layout"):
        tg_in = layout_copy(ROOT, os.path.join(R, case["layout"]))
        commit_all(g.top, env, "setup: a layout copy of the plugin inside R")
        tg_path = tg or tg_in
        if case.get("via_link"):  # run it through a symlink to its FOLDER: "beside the script's real path" (R-TRUTH-11)
            link_dir = os.path.join(base, "links")
            os.makedirs(link_dir)
            os.symlink(os.path.dirname(tg_in), os.path.join(link_dir, "scripts"))
            tg_path = tg or os.path.join(link_dir, "scripts", "truth_gate.py")
    for op in case.get("pre", []):
        op_26(g, op)
    links = {}
    for name, target in case.get("links", {}).items():  # a link OUTSIDE R to a folder inside R (R-TRUTH-11: a
        links[f"$LINK:{name}"] = os.path.join(outside, name)  # --scripts-dir folder is read by its real path)
        os.symlink(os.path.join(R, target), links[f"$LINK:{name}"])
    if case.get("in_root_link"):  # 26n: a link INSIDE R (committed, so the tree stays clean) to the folder outside R
        os.symlink(outside, os.path.join(R, case["in_root_link"]))
        commit_all(g.top, env, "setup: a link inside R to a folder outside it")
    branch = case.get("branch") or case["b"]["name"]
    subs = {"$G_FACTS": g.facts_bytes.decode("utf-8")}
    if "b" in case:
        make_b(g, case["b"], scratch, subs)
    for name, text in case.get("outside_files", {}).items():  # 26l: a file OUTSIDE R (the --facts a row names)
        write_file(os.path.join(outside, name), subs.get(text, text))
    sibling = R + "-x"  # 26m: a SIBLING folder of R whose name starts with R's name (beside R, never inside it)
    for name, text in case.get("sibling_files", {}).items():
        write_file(os.path.join(sibling, name), subs.get(text, text))
    for op in case.get("post", []):
        op_26(g, op)
    remote = None
    if case.get("remote"):
        remote = os.path.join(base, "remote.git")
        git(base, env, "init", "-q", "--bare", remote)
        git(R, env, "remote", "add", "origin", remote)
        git(R, env, "push", "-q", "origin", FEATURE, branch)
        git(R, env, "branch", "-q", f"--set-upstream-to=origin/{FEATURE}", FEATURE)
    b_facts = git_bytes(R, env, f"{branch}:{FACTS}") if rev(R, env, branch) else None
    flag_subs = {**links, "$SIBLING": sibling, "$ROOT_NAME": os.path.basename(R), "$R": R, "$OUT": outside, "$SHA_G_FACTS": sha256_bytes(g.facts_bytes),
                 "$SHA_B_FACTS": sha256_bytes(b_facts) if b_facts is not None else "$SHA_B_FACTS"}
    flags = []
    for x in case["flags"]:
        for k, v in flag_subs.items():
            x = x.replace(k, v)
        flags.append(x)
    assert "$" not in "".join(flags), f"unexpanded flag placeholder in {flags}"
    b_commit = rev(R, env, branch)
    before = state_of(R, env, remote)
    p = run_tg(tg_path, ["adopt", "--root", R, "--branch", branch] + flags, R, env, extra_env)
    obj = answer_of(p.stdout)
    after = state_of(R, env, remote)
    probs = adopt_problems(case, obj, p, before, after, b_commit, R, env)
    if "names" in case["expect"] and case["expect"]["names"] == "--facts":  # the refusal names the --facts as given
        given = flags[flags.index("--facts") + 1]
        err = obj["error"] if isinstance(obj, dict) and isinstance(obj.get("error"), str) else ""
        if given not in err.partition(": ")[2]:
            probs.append(f"the refusal does not name the --facts as given ({given!r}): {short(obj)}")
    return probs


@pytest.mark.parametrize("case", cases(FIX_26), ids=case_ids)
def test_C_TRUTH_26_adopt_rows(case, tmp_path):
    """@claim C-TRUTH-26 · rows 26a to 26n: `adopt` only fast-forwards the checked-out branch to B (HEAD on the same
    branch at B's commit, every other ref and the commit set unchanged, no remote ref moved, the files as B has them
    with local edits under .truth/ and the inspection report kept, adopted: true); it refuses with HEAD, refs, commits
    and files unchanged: tree_not_clean (a dirty `*-spec-inspection.md` directly under `docs/inspections/` of any
    slug does not count), not_fast_forward, branch_missing (adopted: false with --allow-missing), scripts_changed (a
    --scripts-dir inside R, absolute or not, or reached through a link from outside R; TG's own folder and its two
    tool folders inside R; never a test_*.py file), spec_changed, facts_changed (against --facts-sha, or against HEAD
    for none; absent is a value), usage; and a move that would overwrite an ignored local edit (a file under `.truth/`
    or the inspection report that B changes too) is an exit-2 refusal with any `<token>: <detail>`, nothing moved
    (26j), and so is a path B adds that exists locally as an ignored or an untracked file (untracked files are
    kept; the local bytes stay, 26k); and an absolute `--facts` whose real path lies outside R (with `--facts-sha none`
    and with a sha) is an exit-2 `inputs_outside: <the name as given>` refusal with nothing moved, while an absolute
    `--facts` inside R reads as its repo-relative path (26l, section 4 item 11(b); EXPECTED RED on the build: it
    adopts, or answers facts_changed, for an outside name); the same refusal for a --facts in a sibling folder whose
    name starts with R's name (an absolute path, or `../<rootname>-x/facts.json`; 26m) and for a relative --facts
    through a link inside R to a folder outside it (26n)."""
    probs = adopt_case(case, str(tmp_path))
    assert not probs, f"{case['row']} {case['name']}:\n- " + "\n- ".join(probs)


@pytest.mark.parametrize("case", cases(FIX_26), ids=case_ids)
def test_C_TRUTH_26_rows_pass_a_stand_in_that_meets_them(case, tmp_path):
    """@claim C-TRUTH-26 · self-check (green by design): a scratch TG that runs `git merge --ff-only` for an adoption
    (nothing for a refusal) and prints the answer the claims doc names passes the row's whole check, so no row holds
    an expectation a correct adopt cannot meet."""
    cheat = write_cheat(str(tmp_path))
    moves = case["expect"]["exit"] == 0 and case["expect"].get("adopted") is True
    meets = {"name": "meets the row", "answer": "expected",
             "cmds": [["git", "-C", "$ROOT", "merge", "--ff-only", "-q", "$B"]] if moves else []}
    probs = adopt_case(case, str(tmp_path), tg=cheat, extra_env=cheat_env(meets, "adopt", case))
    assert not probs, f"{case['name']}: a stand-in that meets the row reads red:\n- " + "\n- ".join(probs)


@pytest.mark.parametrize("planted,case", planted_pairs(FIX_26))
def test_C_TRUTH_26_planted_faults_read_red(planted, case, tmp_path):
    """@claim C-TRUTH-26 · self-check (green by design): a scratch TG with a planted fault (a refusal printed after a
    merge, a reset or a commit; a merge commit; adopted without a move; HEAD left on B; B moved; a new tag; a push; a
    local edit dropped; the null target) runs on the row's repo and the row reads red for that reason."""
    cheat = write_cheat(str(tmp_path))
    probs = adopt_case(case, str(tmp_path), tg=cheat, extra_env=cheat_env(planted, "adopt", case))
    assert probs, f"the planted fault {planted['name']!r} passed row {case['name']}"
    want = planted["must_report"].lower()
    assert any(want in p.lower() for p in probs), f"no problem names {want!r}: {probs}"


def test_C_TRUTH_26_rows_name_every_refusal_and_both_outcomes():
    """@claim C-TRUTH-26 · self-check (green by design): the rows hold every token the predicate names, an adoption,
    an adopted: false, a refusal for each tool folder kind, a refusal through a --scripts-dir link from outside R, an
    adoption with another slug's dirty inspection report, a refusal when B changes a file that holds an ignored local
    edit (26j), a refusal when B adds a path that exists locally as an ignored file and one for an untracked file
    (26k), and a tree_not_clean refusal for each tree state the exemptions must not widen to (another file
    under `docs/inspections/`, a folder that only starts like `.truth`), so no constant answer and no wider
    exemption passes them all."""
    rows = cases(FIX_26)
    tokens = {c["expect"].get("error") for c in rows if c["expect"]["exit"] == 2}
    tokens.discard("*")  # 26j and 26k accept any token
    assert tokens == {"tree_not_clean", "not_fast_forward", "branch_missing", "scripts_changed", "spec_changed",
                      "facts_changed", "usage", "inputs_outside"}, tokens
    assert any(c["expect"].get("adopted") is True for c in rows) and any(c["expect"].get("adopted") is False for c in rows)
    assert {c["row"] for c in rows} == {f"26{x}" for x in "abcdefghijklmn"}
    assert any(c["expect"].get("error") == "*" and c["row"] == "26j" for c in rows), "26j: no any-token refusal row"
    k_rows = [c for c in rows if c["row"] == "26k"]
    assert k_rows and all(c["expect"] == {"exit": 2, "error": "*"} for c in k_rows), "26k: refusals with any token"
    assert any(".gitignore" in op.get("files", {}) and "out.txt" in op.get("files", {})
               for c in k_rows for op in c.get("post", [])), "26k: no row with the local path hidden by an ignore rule"
    assert any(".gitignore" not in op.get("files", {}) and "out.txt" in op.get("files", {})
               for c in k_rows for op in c.get("post", [])), "26k: no row with the local path untracked"
    outside = [c for c in rows if c["row"] == "26l" and c["expect"].get("error") == "inputs_outside"]
    assert {c["flags"][3] == "none" for c in outside} == {True, False}, "26l: need one --facts-sha none row and one with a sha"
    assert all(c["flags"][1].startswith("$OUT/") and "outside_files" in c for c in outside), "26l: facts outside R"
    assert any(c["row"] == "26l" and c["expect"].get("adopted") is True and c["flags"][1].startswith("$R/")
               for c in rows), "26l: no adoption with an absolute --facts inside R"
    sibling = [c for c in rows if c["row"] == "26m"]
    assert all(c["expect"] == {"exit": 2, "error": "inputs_outside", "names": "--facts"} and "sibling_files" in c
               for c in sibling), "26m: refusals naming the --facts, the file in a sibling folder of R"
    assert {c["flags"][1].startswith("$SIBLING/") for c in sibling} == {True, False} and \
        any(c["flags"][1].startswith("../$ROOT_NAME-x/") for c in sibling), \
        "26m: need an absolute sibling --facts and a `../<rootname>-x/` one"
    linked = [c for c in rows if c["row"] == "26n"]
    assert linked and all(c["expect"] == {"exit": 2, "error": "inputs_outside", "names": "--facts"}
                          and c.get("in_root_link") and "outside_files" in c
                          and c["flags"][1].startswith(c["in_root_link"] + "/") for c in linked), \
        "26n: a relative --facts through a link inside R to a folder outside it"
    assert any(c.get("links") and c["expect"].get("error") == "scripts_changed" for c in rows), \
        "26b: no refusal for a --scripts-dir reached through a link from outside R"
    assert any("docs/inspections/other-spec-inspection.md" in op.get("files", {}) and c["expect"].get("adopted") is True
               for c in rows for op in c.get("post", [])), "26g: no adoption with another slug's dirty report"
    layout_edits = {list(c["b"]["commits"][0].get("append", c["b"]["commits"][0].get("write", {})))[0].split("/")[2]
                    for c in rows if c.get("layout") and c["expect"]["exit"] == 2}
    assert layout_edits == {"pipeline", "truth-telling", "execute"}, layout_edits
    edits = [{p for op in c.get("post", []) if op["op"] == "write" for p in op["files"]}
             for c in rows if c["row"] == "26g" and c["expect"].get("error") == "tree_not_clean"]
    alone = [next(iter(w)) for w in edits if len(w) == 1]
    assert any(p.startswith("docs/inspections/") and not p.endswith("-spec-inspection.md")
               for p in alone), "no refusal for another file under docs/inspections/ changed alone"
    assert any(p.startswith(".truth") and not p.startswith(".truth/")
               for p in alone), "no refusal for a folder that only starts like .truth changed alone"


# ---- C-TRUTH-37: the loop across runs -----------------------------------------------------------------------------
FIX_37 = "C-TRUTH-37.loop"
LOOP_HARNESS_JS = r'''"use strict"
// The loop harness of test_truth_gate_loop.py (claims 0.3 W-stub and C-stub, as C-TRUTH-37 reads them). The W-stub
// runs a pipeline body in a fresh vm context whose only globals are args, agent, parallel, pipeline, phase, log,
// budget, workflow; workflow('truth-telling-loop', A) runs the child body under the C-stub in another fresh context.
// Unlike the pure stubs, every TG line (a prompt line holding a token ending in truth_gate.py and a subcommand token)
// runs for real under /bin/sh, as a relay agent runs it; the child's mechanical claims_check and handoff commands run
// for real; a commit prompt (it holds `docs: review facts for <slug>`) is played as a real commit and a base-read
// prompt (`git show <base>:<facts_path>`) as a real git show; the judgment agents (claims, tests, review, re-check,
// judge) answer from the scenario after doing their branch work with git. Spec-box GP lines and the formula probe get
// today's harness answers. argv: <scenario json> <output json>. The output file gets one JSON object:
// {threw, threw_name, returned, calls, child_runs, logs, harness_errors}.
const fs = require('fs')
const path = require('path')
const vm = require('vm')
const cp = require('child_process')
const crypto = require('crypto')

const [scenarioPath, outPath] = process.argv.slice(2)
const sc = JSON.parse(fs.readFileSync(scenarioPath, 'utf8'))
const ENV = sc.env
const TIMEOUT = sc.timeout_ms
const out = { threw: null, threw_name: null, returned: null, calls: [], child_runs: [], logs: [], harness_errors: [] }
let settled = false
let currentPhase = null
let stubRow = 0
let PError = Error
let toP = (v) => v

function finish(extra) {
  if (settled) return
  settled = true
  Object.assign(out, extra || {})
  fs.writeFileSync(outPath, JSON.stringify(out))
}
process.on('exit', () => finish({ threw: 'the workflow never settled', threw_name: 'Unsettled' }))

// shell words: '...' literal, "..." with backslash escapes, bare words with backslash escapes
function tokenize(line) {
  const words = []
  let i = 0
  const n = line.length
  while (i < n) {
    while (i < n && /\s/.test(line[i])) i++
    if (i >= n) break
    let w = ''
    while (i < n && !/\s/.test(line[i])) {
      const c = line[i]
      if (c === "'") {
        const j = line.indexOf("'", i + 1)
        if (j < 0) { w += line.slice(i + 1); i = n } else { w += line.slice(i + 1, j); i = j + 1 }
      } else if (c === '"') {
        i++
        while (i < n && line[i] !== '"') {
          if (line[i] === '\\' && i + 1 < n) { w += line[i + 1]; i += 2 } else { w += line[i]; i++ }
        }
        i++
      } else if (c === '\\' && i + 1 < n) { w += line[i + 1]; i += 2 } else { w += c; i++ }
    }
    words.push(w)
  }
  return words
}
const flagValue = (argv, name) => { const k = argv.indexOf(name); return k >= 0 && k + 1 < argv.length ? argv[k + 1] : null }
const sha256 = (buf) => crypto.createHash('sha256').update(buf).digest('hex')

function linesWith(prompt, re) {
  const found = []
  for (const line of String(prompt).split('\n')) {
    const toks = tokenize(line)
    const k = toks.findIndex((t) => re.test(t))
    if (k >= 0) found.push({ line, toks, k })
  }
  return found
}
const SUBCOMMANDS = ['claim', 'test', 'review', 'handoff', 'drive', 'inputs', 'facts', 'plan', 'adopt']
const tgLines = (p) => linesWith(p, /(^|\/)truth_gate\.py$/)
  .filter((f) => f.k + 1 < f.toks.length && SUBCOMMANDS.includes(f.toks[f.k + 1]))
  .map((f) => Object.assign(f, { sub: f.toks[f.k + 1], argv: f.toks.slice(f.k + 1) }))
const gpLines = (p) => linesWith(p, /(^|\/)gate_phase\.py$/)
  .filter((f) => f.k + 1 < f.toks.length && f.toks[f.k + 1].startsWith('--'))
  .map((f) => Object.assign(f, { argv: f.toks.slice(f.k + 1) }))
const probeLines = (p) => linesWith(p, /(^|\/)dashboard_match\.py$/)

function sh(script, cwd) {
  const r = cp.spawnSync('/bin/sh', ['-c', script], { cwd, env: ENV, timeout: TIMEOUT, maxBuffer: 1 << 28 })
  const res = { status: r.status, signal: r.signal || null, stdout: r.stdout ? r.stdout.toString('utf8') : '', stderr: r.stderr ? r.stderr.toString('utf8') : '' }
  if (r.error || r.status === null) out.harness_errors.push(`a command in ${cwd} did not finish (${r.error || r.signal}): ${script.slice(0, 300)}`)
  return res
}
function git(args, cwd) {
  const r = cp.spawnSync('git', args, { cwd, env: ENV, timeout: TIMEOUT, maxBuffer: 1 << 28 })
  if (r.error || r.status === null) out.harness_errors.push(`git ${args.join(' ')} did not finish (${r.error || r.signal})`)
  return { status: r.status, stdout: r.stdout ? r.stdout.toString('utf8') : '', stderr: r.stderr ? r.stderr.toString('utf8') : '', raw: r.stdout || Buffer.alloc(0) }
}
function mustGit(args, cwd, what) {
  const r = git(args, cwd)
  if (r.status !== 0) throw new Error(`${what}: git ${args.join(' ')} failed: ${r.stderr.slice(-800)}`)
  return r
}
function oneObject(text) {
  const t = String(text || '').trim()
  if (!t.startsWith('{') || !t.endsWith('}')) return null
  try { const o = JSON.parse(t); return o && typeof o === 'object' && !Array.isArray(o) ? o : null } catch (e) { return null }
}
const propType = (v) => (!v || typeof v !== 'object' ? null : Array.isArray(v.type) ? v.type.find((x) => x !== 'null') : v.type)
function fill(schema) {
  if (!schema || typeof schema !== 'object') return null
  if (Array.isArray(schema.enum)) return schema.enum[0]
  const t = propType(schema)
  if (t === 'object' || schema.properties) {
    const o = {}
    for (const [k, v] of Object.entries(schema.properties || {})) o[k] = fill(v)
    return o
  }
  if (t === 'string') return ''
  if (t === 'boolean') return false
  if (t === 'number' || t === 'integer') return 0
  if (t === 'array') return []
  return null
}
const copyOf = (v) => (v === undefined ? null : JSON.parse(JSON.stringify(v)))

async function parallel(thunks) { return Promise.all(thunks.map((t) => Promise.resolve().then(t).catch(() => null))) }
async function pipeline(items, ...stages) {
  return Promise.all(items.map(async (item, idx) => {
    let prev = item
    for (const stage of stages) { try { prev = await stage(prev, item, idx) } catch (e) { return null } }
    return prev
  }))
}
const budget = { total: null, spent: () => 0, remaining: () => Infinity }
function sandbox(ctx) {
  vm.runInContext(`
    Date.now = () => { throw new Error('Date.now() is unavailable in workflow scripts') };
    Math.random = () => { throw new Error('Math.random() is unavailable in workflow scripts') };
    { const D = Date; globalThis.Date = new Proxy(D, { construct(t, a, nt) {
        if (a.length === 0) throw new Error('new Date() without arguments is unavailable in workflow scripts');
        return Reflect.construct(t, a, nt) } }) }
  `, ctx)
}

// ---- the W-stub's answers for the Spec-box lines (today's harness answers) -------------------------------------------
function gpAnswer(argv) {
  const dd = argv.indexOf('--')
  const head = dd >= 0 ? argv.slice(0, dd) : argv
  const stage = flagValue(head, '--stage')
  const slug = flagValue(head, '--slug')
  const mode = head.includes('--resume-only') ? 'resume-only' : head.includes('--inspection') ? 'inspection' : 'checker'
  const H = 'e'.repeat(64)
  const S = 'b'.repeat(64)
  const o = { slug, stage, mode, input_hash: H, inputs: [], checker: null, report_bytes: null }
  if (mode === 'resume-only') {
    return Object.assign(o, { ok: true, exit: 0, skipped: true, status: null, row_id: null, input_stamp: S,
      resume: { skip: true, reason: 'latest gate passed on these inputs', input_hash: H, gate_id: 1 }, process_exit: 0 })
  }
  stubRow += 1
  Object.assign(o, { ok: true, exit: 0, skipped: false, status: 'pass', row_id: stubRow, report_bytes: 3,
    resume: { skip: false, reason: 'no gate yet', input_hash: H }, process_exit: 0 })
  if (mode === 'inspection') o.input_stamp = S
  return o
}

async function pAgent(prompt, opts) {
  const o = opts || {}
  const text = String(prompt)
  const rec = { i: out.calls.length, label: o.label ?? null, model: o.model ?? null, effort: o.effort ?? null, phase: currentPhase, prompt: text, kind: 'agent' }
  out.calls.push(rec)
  let answer = null
  try {
    const tg = tgLines(text)
    if (tg.length) {
      const last = tg[tg.length - 1]
      Object.assign(rec, { kind: 'tg', sub: last.sub, line: last.line, argv: last.argv, n_tg: tg.length })
      const r = sh(last.line, sc.args.repo)
      rec.run = { status: r.status, stdout: r.stdout.slice(0, 65536), stderr: r.stderr.slice(-8000) }
      const obj = oneObject(r.stdout)
      answer = obj ? Object.assign({}, obj, { process_exit: r.status }) : { process_exit: r.status }
    } else if (gpLines(text).length) {
      const gp = gpLines(text)[0]
      Object.assign(rec, { kind: 'gp', argv: gp.argv })
      answer = gpAnswer(gp.argv)
    } else if (probeLines(text).length) {
      rec.kind = 'probe'
      answer = { ok: false, exit: 2, error: 'no_formulas: no Formula: line (stub)', process_exit: 2 }
    } else {
      rec.kind = 'inspector'
      answer = o.schema ? fill(o.schema) : null
      if (answer && typeof answer === 'object' && 'verdict' in answer) answer.verdict = 'pass'
    }
  } catch (e) {
    out.harness_errors.push(`pipeline agent ${rec.label}: ${e && e.stack}`)
    answer = null
  }
  rec.answer = copyOf(answer)
  return toP(answer)
}

// ---- the C-stub ------------------------------------------------------------------------------------------------------
function author(rec, A, text, cfg, model) {
  rec.kind = 'author'
  if (!cfg) return null
  const models = cfg.models || ['*']
  if (!models.includes('*') && !models.includes(model)) return null
  const m = /git -C (\S+) worktree add -b (\S+) (\S+) (\S+)/.exec(text)
  if (!m) throw new Error(`${rec.label}: the prompt holds no worktree line`)
  const [, repo, br, wt, start] = m
  mustGit(['-C', repo, 'worktree', 'add', '-q', '-b', br, wt, start], repo, rec.label)
  const written = []
  for (const [rel, content] of Object.entries(cfg.writes || {})) {
    const p = path.join(wt, rel)
    fs.mkdirSync(path.dirname(p), { recursive: true })
    fs.writeFileSync(p, content)
    written.push(rel)
  }
  if (written.length) {
    mustGit(['-C', wt, 'add', '--', ...written], wt, rec.label)
    if (git(['-C', wt, 'diff', '--cached', '--quiet'], wt).status === 1) mustGit(['-C', wt, 'commit', '-q', '-m', `${rec.label}: scratch agent`], wt, rec.label)
  }
  const sha = mustGit(['-C', wt, 'rev-parse', 'HEAD'], wt, rec.label).stdout.trim()
  rec.work = { branch: br, worktree: wt, start, sha }
  if (rec.label === 'claims') {
    return { sha, branch: br, claims_path: A.claims_path, claim_count: (cfg.claim_ids || []).length, claim_ids: cfg.claim_ids || [], top_claims: [], open_questions: [] }
  }
  if (rec.label === 'tests') {
    return { sha, branch: br, test_files: cfg.test_files || [], claims_covered: cfg.claim_ids || [], uncovered_claims: [], red_today: cfg.red_today || [], green_today: [], can_say_no_proof: 'scratch agent', run_command: cfg.run_command || '' }
  }
  return { sha, branch: br, problems: [], verdict: cfg.verdict || 'reviewed', final_test_files: cfg.final_test_files || [], final_red_today: cfg.red_today || [], final_green_today: [] }
}

function claimsCheck(rec, A, text) {
  rec.kind = 'mechanical'
  const m = /In the worktree (\S+) \(branch/.exec(text)
  const cwd = m ? m[1] : A.repo
  const found = linesWith(text, /(^|\/)claims_check\.py$/)
  if (!found.length) throw new Error(`${rec.label}: no claims_check command in the prompt`)
  const r = sh(found[0].line, cwd)
  rec.run = { status: r.status, line: found[0].line, stdout: r.stdout.slice(0, 20000), stderr: r.stderr.slice(-4000) }
  return { ok: r.status === 0, exit: r.status, report: r.stdout }
}

function handoff(rec, A, text, WT) {
  rec.kind = 'mechanical'
  const lines = text.split('\n')
  const k = lines.findIndex((l) => /<<'([A-Za-z_]+)'/.test(l))
  if (k < 0) throw new Error('handoff: no heredoc command in the prompt')
  const delim = /<<'([A-Za-z_]+)'/.exec(lines[k])[1]
  const e = lines.indexOf(delim, k + 1)
  if (e < 0) throw new Error('handoff: the heredoc never closes')
  const wt = WT('review')
  const r = sh(lines.slice(k, e + 1).join('\n') + '\n', fs.existsSync(wt) ? wt : A.repo)
  rec.run = { status: r.status, stdout: r.stdout.slice(-8000), stderr: r.stderr.slice(-8000) }
  let sha = ''
  if (r.status === 0) {
    const m = /git add (\S+) (\S+) and commit both/.exec(text)
    const paths = m ? [m[1], m[2]] : [A.handoff_path, A.map_path]
    mustGit(['-C', wt, 'add', '--', ...paths], wt, 'handoff')
    mustGit(['-C', wt, 'commit', '-q', '-m', `docs: truth-loop handoff + claims map for ${A.slug}`], wt, 'handoff')
    sha = mustGit(['-C', wt, 'rev-parse', 'HEAD'], wt, 'handoff').stdout.trim()
    rec.commit = sha
  }
  return { sha, handoff_path: `${wt}/${A.handoff_path || ''}`, mismatch: r.status === 0 ? 'none' : r.stderr.slice(-1500) }
}

function writerCommit(rec, A, text, tg, commit, schema, WT) {
  const wtR = WT('review')
  const cwd = fs.existsSync(wtR) ? wtR : A.repo
  rec.kind = commit ? (tg.length ? 'writer+commit' : 'commit') : 'writer'
  let obj = null
  let status = null
  let written = null
  if (tg.length) {
    const t = tg.find((x) => x.sub === 'facts') || tg[tg.length - 1]
    const r = sh(t.line, cwd)
    status = r.status
    obj = oneObject(r.stdout)
    Object.assign(rec, { sub: t.sub, line: t.line, run: { status: r.status, stdout: r.stdout.slice(0, 20000), stderr: r.stderr.slice(-4000) } })
    const root = flagValue(t.argv, '--root')
    const fp = flagValue(t.argv, '--facts')
    if (t.sub === 'facts' && root && fp && fs.existsSync(path.join(root, fp))) written = sha256(fs.readFileSync(path.join(root, fp)))
  }
  let committed = null
  if (commit) {
    const fp = A.facts_path
    mustGit(['-C', cwd, 'add', '--', fp], cwd, 'commit prompt')
    const c = git(['-C', cwd, 'commit', '-q', '-m', `docs: review facts for ${A.slug}`], cwd)
    rec.commit = { status: c.status, out: (c.stdout + c.stderr).slice(-2000) }
    const show = git(['-C', cwd, 'show', `HEAD:${fp}`], cwd)
    if (show.status === 0) committed = sha256(show.raw)
  }
  const digest = committed || written
  const answer = obj ? Object.assign({}, obj) : {}
  if (status !== null) answer.process_exit = status
  if (written && !('sha256' in answer)) answer.sha256 = written
  for (const [k, v] of Object.entries((schema && schema.properties) || {})) {
    const t = propType(v)
    if (commit && t === 'string' && /sha/i.test(k) && digest) answer[k] = digest
    else if (!(k in answer)) answer[k] = t === 'string' && /sha/i.test(k) && digest ? digest : fill(v)
  }
  return answer
}

function baseRead(rec, A, schema) {
  rec.kind = 'base-read'
  const g = git(['-C', A.repo, 'show', `${A.base}:${A.facts_path}`], A.repo)
  const present = g.status === 0
  const text = present ? g.raw.toString('utf8') : ''
  let obj = null
  if (present) { try { obj = JSON.parse(text) } catch (e) { obj = null } }
  rec.run = { status: g.status, present }
  const props = schema && schema.properties
  if (!props) return { text, present, exit: g.status, facts: obj }
  const answer = {}
  for (const [k, v] of Object.entries(props)) {
    const t = propType(v)
    answer[k] = t === 'string' ? text : t === 'object' ? obj : t === 'boolean' ? present : (t === 'number' || t === 'integer') ? g.status : fill(v)
  }
  return answer
}

function canned(rec, table, model) {
  rec.kind = 'canned'
  const t = table || {}
  if (model in t) return copyOf(t[model])
  return '*' in t ? copyOf(t['*']) : null
}

async function cAgent(run, prompt, opts) {
  const o = opts || {}
  const text = String(prompt)
  const A = run.args || {}
  const cfg = sc.child || {}
  const rec = { i: run.calls.length, label: o.label ?? null, model: o.model ?? null, effort: o.effort ?? null, prompt: text, kind: 'agent' }
  run.calls.push(rec)
  let answer = null
  try {
    const WT = (step) => `${A.repo}/.claude/worktrees/truth-${A.slug}-${step}`
    const tg = tgLines(text)
    const commit = typeof A.slug === 'string' && text.includes(`docs: review facts for ${A.slug}`)
    const esc = (s) => String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
    const isBaseRead = typeof A.base === 'string' && typeof A.facts_path === 'string' &&
      new RegExp(`git(\\s+-C\\s+\\S+)?\\s+show\\s+${esc(A.base)}:${esc(A.facts_path)}`).test(text)
    // the labelled agents first (claims 0.3: answered by label), then the content rules for the child's new prompts
    if (rec.label === 'claims-recheck') answer = canned(rec, cfg.recheck, o.model)
    else if (rec.label === 'equivalents-judge') answer = canned(rec, cfg.judge, o.model)
    else if (['claims', 'tests', 'review'].includes(rec.label)) answer = author(rec, A, text, cfg[rec.label], o.model)
    else if (['claims-check', 'claims-check-final', 'claims-check-spec'].includes(rec.label)) answer = claimsCheck(rec, A, text)
    else if (rec.label === 'handoff') answer = handoff(rec, A, text, WT)
    else if (tg.length || commit) answer = writerCommit(rec, A, text, tg, commit, o.schema, WT)
    else if (isBaseRead) answer = baseRead(rec, A, o.schema)
    else { rec.kind = 'filled'; answer = o.schema ? fill(o.schema) : null }
  } catch (e) {
    out.harness_errors.push(`child agent ${rec.label}: ${e && e.stack}`)
    answer = null
  }
  rec.answer = copyOf(answer)
  return answer
}

async function runChild(run) {
  const body = fs.readFileSync(sc.child_body, 'utf8')
  const cctx = vm.createContext({ agent: null, parallel, pipeline, phase: (t) => { run.phases.push(String(t)) },
    log: (m) => { run.logs.push(String(m)) }, budget, workflow: async () => { throw new Error('workflow() is not available in the child') } })
  sandbox(cctx)
  const cParse = vm.runInContext('JSON.parse', cctx)
  const toC = (v) => (v === null || v === undefined || typeof v !== 'object' ? v : cParse(JSON.stringify(v)))
  cctx.agent = async (p, o) => toC(await cAgent(run, p, o))
  cctx.args = run.args === null ? undefined : cParse(JSON.stringify(run.args))
  const fn = vm.runInContext(`(async function () {\n${body}\n})`, cctx, { filename: 'child.wrapped.js' })
  return fn()
}

function newRun(name, args) {
  const run = { i: out.child_runs.length, name: String(name), args: copyOf(args), calls: [], phases: [], logs: [], threw: null, threw_name: null, returned: null }
  out.child_runs.push(run)
  return run
}

async function pWorkflow(name, childArgs) {
  const run = newRun(name, childArgs)
  if (run.name !== 'truth-telling-loop') {
    run.threw = `workflow ${run.name}: not the child this harness runs`
    run.threw_name = 'Error'
    throw new PError(run.threw)
  }
  let v
  try {
    v = await runChild(run)
  } catch (e) {
    run.threw = String((e && e.message) || e)
    run.threw_name = String((e && e.name) || typeof e)
    throw new PError(run.threw)
  }
  run.returned = copyOf(v)
  return toP(run.returned)
}

async function main() {
  if (sc.mode === 'child') {
    const run = newRun('truth-telling-loop', sc.args)
    try {
      run.returned = copyOf(await runChild(run))
    } catch (e) {
      run.threw = String((e && e.message) || e)
      run.threw_name = String((e && e.name) || typeof e)
    }
    return finish({})
  }
  const pctx = vm.createContext({ agent: pAgent, parallel, pipeline, phase: (t) => { currentPhase = String(t) },
    log: (m) => { out.logs.push(String(m)) }, budget, workflow: pWorkflow })
  sandbox(pctx)
  const pParse = vm.runInContext('JSON.parse', pctx)
  PError = vm.runInContext('Error', pctx)
  toP = (v) => (v === null || v === undefined || typeof v !== 'object' ? v : pParse(JSON.stringify(v)))
  pctx.args = pParse(JSON.stringify(sc.args))
  const body = fs.readFileSync(sc.pipeline_body, 'utf8')
  let fn
  try {
    fn = vm.runInContext(`(async function () {\n${body}\n})`, pctx, { filename: 'pipeline.wrapped.js' })
  } catch (e) {
    return finish({ threw: `parse: ${e && e.message}`, threw_name: 'ParseError' })
  }
  try {
    finish({ returned: copyOf(await fn()) })
  } catch (e) {
    finish({ threw: String((e && e.message) || e), threw_name: String((e && e.name) || typeof e) })
  }
}
main().catch((e) => { out.harness_errors.push(`main: ${e && e.stack}`); finish({}) })
'''


def read_text(path):
    assert os.path.isfile(path), f"{path} is not a regular file"
    with open(path, encoding="utf-8") as f:
        return f.read()


def build_loop_repo(base, env, fx):
    """The repo of the loop: the Spec-box inputs committed on branch feature, a fresh ledger (untracked .truth/)."""
    top = os.path.join(base, "loop-repo")
    new_repo(top, env)
    for rel, text in fx["repo"]["files"].items():
        write_file(os.path.join(top, rel), text)
    commit_all(top, env, "the spec box inputs")
    p = run([PY, "-I", LEDGER, "--repo", top, "init"], top, env)
    assert p.returncode == 0, f"ledger init failed: {p.stderr[-600:]}"
    return top


def loop_texts(fx, R):
    spec_sha = sha256_path(os.path.join(R, fx["args"]["spec"]))
    return {k: v.replace("$SPEC_SHA", spec_sha) for k, v in fx["texts"].items()}


def child_config(fx, spec, texts):
    """The C-stub's scenario for one child run: who answers, what each author writes, the canned judgments."""
    agents = fx["agents"]

    def writes(name):
        return {rel: texts[key] for rel, key in agents[name]["writes"].items()}

    cfg = {}
    if spec["claims"]:
        a = agents[spec["claims"]]
        cfg["claims"] = {"models": [a["model"]], "writes": writes(spec["claims"]), "claim_ids": a["claim_ids"]}
    a = agents[spec["tests"]]
    cfg["tests"] = {"models": [a["model"]], "writes": writes(spec["tests"]), "test_files": a["test_files"],
                    "run_command": a["run_command"], "claim_ids": a["claim_ids"], "red_today": a["red_today"]}
    a = agents[spec["review"]]
    cfg["review"] = {"models": ["*"], "writes": writes(spec["review"]), "final_test_files": a["final_test_files"],
                     "verdict": a["verdict"]}
    cfg["recheck"] = {"*": fx["recheck"][spec["recheck"]]}
    cfg["judge"] = {"*": fx["judge"][spec["judge"]]}
    return cfg


def pipeline_args(fx, R):
    a = copy.deepcopy(fx["args"])
    a["repo"] = R
    a["scripts_dir"] = SCRIPTS
    a["truth"]["scripts_dir"] = TT_SCRIPTS
    return a


def run_loop_harness(base, label, scenario, env, pipeline=None, child=None):
    """One run of the loop harness on temp copies of both workflows (or of the two given texts). Returns its record."""
    node = shutil.which("node", path=env.get("PATH"))
    assert node, "node is absent from PATH: red, never a skip (claims 0.4, R1)"
    work = os.path.join(base, f"harness-{label}")
    os.makedirs(work)
    files = {"harness.cjs": LOOP_HARNESS_JS, "pipeline.body.js": workflow_body(pipeline or read_text(PIPELINE)),
             "child.body.js": workflow_body(child or read_text(CHILD))}
    for name, text in files.items():
        with open(os.path.join(work, name), "w", encoding="utf-8") as f:
            f.write(text)
    sc = dict(scenario, env=env, timeout_ms=TG_TIMEOUT * 1000, pipeline_body=os.path.join(work, "pipeline.body.js"),
              child_body=os.path.join(work, "child.body.js"))
    with open(os.path.join(work, "scenario.json"), "w", encoding="utf-8") as f:
        json.dump(sc, f)
    out = os.path.join(work, "out.json")
    p = subprocess.run([node, os.path.join(work, "harness.cjs"), os.path.join(work, "scenario.json"), out], cwd=work,
                       env=env, capture_output=True, text=True, timeout=LOOP_TIMEOUT)
    assert p.returncode == 0 and os.path.isfile(out), f"the loop harness failed (exit {p.returncode}): {p.stderr[-3000:]}"
    with open(out, encoding="utf-8") as f:
        return json.load(f)


def base_child_args(fx, R, slug, base):
    """The child's args as the pipeline passes them, minus gate_scripts_dir and test_command: the base path R-TRUTH-12
    keeps (changes 1, 3, 4 and 5 do not apply), for the harness self-check on today's child."""
    a, paths = fx["args"], fx["paths"]
    return {"target": a["truth"]["target"], "repo": R, "slug": slug, "base": base, "claims_path": a["truth"]["claims_path"],
            "spec_path": a["spec"], "scripts_dir": TT_SCRIPTS, "map_path": paths["map"], "handoff_path": paths["handoff"],
            "facts_path": paths["facts"], "fixtures_dir": FIXTURES, "review_model": a["truth"]["review_model"]}


def harness_problems(rec):
    probs = [f"harness: {e[:1500]}" for e in rec["harness_errors"]]
    if rec["threw"] is not None:
        probs.append(f"the workflow threw ({rec['threw_name']}): {rec['threw'][:600]}")
    elif not isinstance(rec["returned"], dict):
        probs.append(f"the workflow returned no object: {short(rec['returned'])}")
    return probs


def stopped_problems(rec, want, step):
    ret = rec["returned"]
    if not isinstance(ret, dict) or "stopped_at" not in ret:
        return [f"step {step}: the result holds no stopped_at: {short(ret)}"]
    if ret["stopped_at"] != want:
        return [f"step {step}: stopped_at {ret['stopped_at']!r}, not {want!r}; phases {short(ret.get('phases'))}"]
    return []


def tg_calls(rec, sub):
    return [c for c in rec["calls"] if c["kind"] == "tg" and c["sub"] == sub]


def checker_drives(rec, phase):
    return [c for c in tg_calls(rec, "drive") if len(c["argv"]) > 1 and c["argv"][1] == phase
            and "--resume-only" not in c["argv"]]


def holds_name(text, name):
    """A prompt holds a name as written, or as it reads inside a JSON string."""
    return name in text or json.dumps(name)[1:-1] in text


def dig(obj, *keys):
    """A whole-key read of a nested value (T2: never a defaulted read). Returns (value, None) or (None, the gap)."""
    cur = obj
    for i, k in enumerate(keys):
        if not isinstance(cur, dict) or k not in cur:
            return None, "missing " + ".".join(keys[:i + 1])
        cur = cur[k]
    return cur, None


def report_tokens(row):
    try:
        rep = json.loads(row.get("report") or "")
    except ValueError:
        return set()
    f = rep.get("findings") if isinstance(rep, dict) else None
    if isinstance(f, dict):
        return set(f)
    if isinstance(f, list):
        return {x for x in f if isinstance(x, str)} | {x.get("token") for x in f if isinstance(x, dict)}
    return set()


def new_rows(before, after):
    top = max([r["id"] for r in before], default=0)
    return [r for r in after if r["id"] > top and r["slug"] == SLUG]


def facts_at(R, env, branch, facts_path):
    data = git_bytes(R, env, f"{branch}:{facts_path}")
    if data is None:
        return None, None
    try:
        return data, json.loads(data)
    except ValueError:
        return data, None


def run_n_problems(case, fx, R, env, rec, child_slug):
    """Steps 1 and 2 of R-TRUTH-13's case, on run N."""
    probs = harness_problems(rec)
    runs = rec["child_runs"]
    if len(runs) != 1:
        return probs + [f"run N made {len(runs)} workflow() calls, not one; TG lines: "
                        f"{[c['sub'] for c in rec['calls'] if c['kind'] == 'tg']}"] + stopped_problems(rec, "test", 2)
    run, facts_path, review = runs[0], fx["paths"]["facts"], f"truth/{child_slug}-review"
    if run["threw"] is None:
        probs.append("step 1: the child of run N did not throw")
    elif run["threw_name"] != DELIBERATE or run["threw_name"] in NOT_A_DELIBERATE_THROW:
        probs.append(f"step 1: the child threw {run['threw_name']}, not a deliberate Error: {run['threw'][:400]}")
    data, facts = facts_at(R, env, review, facts_path)
    if data is None or facts is None:
        probs.append(f"step 1: no readable facts file {facts_path} committed on {review}")
    else:
        if case["kind"] == "contradicts":
            got, gap = dig(facts, "recheck", "contradicts")
            if gap or not isinstance(got, list) or set(got) != set(case["names"]) or len(got) != len(case["names"]):
                probs.append(f"step 1: the committed facts list recheck.contradicts {got!r} ({gap}), not {case['names']!r}")
        else:
            surv = fx["judge"][case["survivor_judge"]]["survivors"][0]
            got, gap = dig(facts, "equivalents", "survivors")
            if gap or got != [case["mutant"]]:
                probs.append(f"step 1: the committed facts list equivalents.survivors {got!r} ({gap}), not [{case['mutant']!r}]")
            det, gap = dig(facts, "equivalents", "details", case["mutant"])
            want = {k: surv[k] for k in ("input", "breaks", "kill_row")}
            if gap or det != want:
                probs.append(f"step 1: equivalents.details.{case['mutant']} {det!r} ({gap}), not {want!r}")
        m = TAIL.search(run["threw"] or "")
        if not m:
            probs.append(f"step 1: the throw lacks the ` [facts-sha256: <hex>]` tail: {(run['threw'] or '')[-200:]!r}")
        elif m.group(1) != sha256_bytes(data):
            probs.append(f"step 1: the tail names {m.group(1)}, the facts committed on {review} hash {sha256_bytes(data)}")
    sym, head = head_of(R, env)
    if sym != f"refs/heads/{FEATURE}":
        probs.append(f"step 2: HEAD is {sym}, not on {FEATURE}")
    if head is None or head != rev(R, env, review):
        probs.append(f"step 2: {FEATURE} sits at {head}, not at {review}'s tip {rev(R, env, review)}: the post-throw adopt "
                     f"did not fast-forward")
    adopts = tg_calls(rec, "adopt")
    if not adopts or "--allow-missing" not in adopts[0]["argv"]:
        probs.append(f"step 2: no post-throw adopt line with --allow-missing: {[a['line'] for a in adopts]}")
    return probs + stopped_problems(rec, "test", 2)


RUN_LABELS = ["N", "N+1", "N+2"]


def run_n1_problems(case, fx, R, env, rec, child_slug, before_rows, after_rows, prev_tip, i=1):
    """Steps 3 to 5 of R-TRUTH-13's case, on run N+1 (i=1) or on run N+2 (i=2, a contradicts case: the stall of 37c, the
    near misses of 37d). Run i's re-check holds the names the base facts list: run N's `recheck.contradicts` for i=1, the
    `carried_after` of the run before for i=2; its new facts carry exactly its own `carried_after`."""
    who = "run " + RUN_LABELS[i]
    probs = harness_problems(rec)
    runs = rec["child_runs"]
    if len(runs) != 1:
        return probs + [f"{who} made {len(runs)} workflow() calls, not one"]
    run = runs[0]
    A = run["args"] if isinstance(run["args"], dict) else {}
    rows = claim_rows(before_rows)
    author = fx["agents"][case["runs"][0]["claims"]]["model"]
    if not rows:
        probs.append(f"step 3: no claim row before {who}")
    else:
        latest = rows[-1]
        if latest["status"] != "pass" or latest["model"] != author:
            probs.append(f"step 3: the latest claim row before {who} is {latest['status']!r} with model "
                         f"{latest['model']!r}, not a pass by the claims author {author!r}")
        for key, want in (("claims_branch", FEATURE), ("claims_sha", prev_tip), ("claims_model", latest["model"])):
            if key not in A:
                probs.append(f"step 3: the child args of {who} lack {key}: it does not resume at tests")
            elif A[key] != want:
                probs.append(f"step 3: the child args hold {key} {A[key]!r}, not {want!r}")
    if any(c["label"] == "claims" for c in run["calls"]):
        probs.append(f"step 3: the child of {who} called the claims author: it did not resume at tests")
    if case["kind"] == "contradicts":
        handed = case["names"] if i == 1 else case["runs"][i - 1]["carried_after"]
        prompts = [c["prompt"] for c in run["calls"] if c["label"] == "claims-recheck"]
        for name in handed:
            if not any(holds_name(p, name) for p in prompts):
                probs.append(f"step 3: no re-check prompt of {who} holds {name!r} ({len(prompts)} re-check prompts)")
    else:
        assert i == 1, "the survivor case has two runs"
        surv = fx["judge"][case["survivor_judge"]]["survivors"][0]
        prompts = [c["prompt"] for c in run["calls"] if c["label"] == "equivalents-judge"]
        for field in ("mutant", "input", "breaks", "kill_row"):
            if not any(holds_name(p, surv[field]) for p in prompts):
                probs.append(f"step 3: no judge prompt of run N+1 holds {case['mutant']}'s {field} {surv[field]!r}")
    review = f"truth/{child_slug}-review"
    data, facts = facts_at(R, env, review, fx["paths"]["facts"])
    if facts is None:
        probs.append(f"step 4: no readable facts file committed on {review}")
    elif case["kind"] == "contradicts":
        now, gap1 = dig(facts, "recheck", "contradicts")
        carried, gap2 = dig(facts, "carried", "contradicts")
        if gap1 or now != []:
            probs.append(f"step 4: the new facts read recheck.contradicts {now!r} ({gap1}), not []")
        want_carried = case["runs"][i]["carried_after"]
        if gap2 or not isinstance(carried, list) or set(carried) != set(want_carried) or len(carried) != len(want_carried):
            probs.append(f"step 4: the new facts read carried.contradicts {carried!r} ({gap2}), not {want_carried!r}")
    else:
        surv = fx["judge"][case["survivor_judge"]]["survivors"][0]
        now, gap1 = dig(facts, "equivalents", "survivors")
        carried, gap2 = dig(facts, "carried", "survivors")
        det, gap3 = dig(facts, "carried", "details", case["mutant"])
        if gap1 or now != []:
            probs.append(f"step 4: the new facts read equivalents.survivors {now!r} ({gap1}), not []")
        if gap2 or carried != [case["mutant"]]:
            probs.append(f"step 4: the new facts read carried.survivors {carried!r} ({gap2}), not [{case['mutant']!r}]")
        want = {k: surv[k] for k in ("input", "breaks", "kill_row")}
        if gap3 or det != want:
            probs.append(f"step 4: carried.details.{case['mutant']} {det!r} ({gap3}), not {want!r}")
    probs += step5_problems(rec, before_rows, after_rows, who, claim_skips=True, test_passes=(i == 1))
    return probs


def step5_problems(rec, before_rows, after_rows, who, claim_skips, test_passes):
    """Step 5: claim skips (no row), test passes (one pass row) or skips, review fails with carried_findings, no
    checker-mode drive handoff and no handoff row, stopped_at 'review'."""
    probs = []
    new = new_rows(before_rows, after_rows)
    if claim_skips and [r for r in new if r["stage"] == "claim"]:
        probs.append(f"step 5: {who} wrote a claim row: claim did not skip ({short([r for r in new if r['stage'] == 'claim'])})")
    if not checker_drives(rec, "claim"):
        probs.append(f"step 5: {who} issued no checker-mode drive claim")
    tests = [r for r in new if r["stage"] == "test"]
    if test_passes and (len(tests) != 1 or tests[0]["status"] != "pass"):
        probs.append(f"step 5: {who}'s test rows {short([(r['status'], r['report']) for r in tests], 1500)}: not one pass")
    if not test_passes and [r for r in tests if r["status"] != "pass"]:
        probs.append(f"step 5: {who} wrote a failing test row")
    reviews = [r for r in new if r["stage"] == "review"]
    if len(reviews) != 1 or reviews[0]["status"] != "fail" or "carried_findings" not in report_tokens(reviews[0]):
        probs.append(f"step 5: {who}'s review rows {short([(r['status'], r['report']) for r in reviews], 1500)}: not "
                     f"one fail with carried_findings")
    if [r for r in new if r["stage"] == "handoff"]:
        probs.append(f"step 5: {who} wrote a handoff row")
    if checker_drives(rec, "handoff"):
        probs.append(f"step 5: {who} issued a checker-mode drive handoff: {[c['line'] for c in checker_drives(rec, 'handoff')]}")
    return probs + stopped_problems(rec, "review", 5)


@pytest.mark.parametrize("case", cases(FIX_37), ids=case_ids)
def test_C_TRUTH_37_loop_across_runs(case, tmp_path):
    """@claim C-TRUTH-37 · rows 37a, 37b, 37c, 37d: on a scratch repo with the real TG, GP and git and both workflows under the
    loop harness, (1) run N's re-check rules `C-ACME-09 e15` and `claims §0.4` CONTRADICTS (37b: its judge rules M7 a
    survivor), the facts committed on truth/<child_slug>-review list them and the throw's tail is the sha256 of those
    bytes; (2) the post-throw adopt fast-forwards and stopped_at is 'test'; (3) run N+1 resumes at tests with the claim
    row's model and its re-check prompt holds both names (37b: its judge prompt holds M7's input, breaks and kill_row);
    (4) the new facts carry the findings no one judged again; (5) claim skips, test passes, review fails with
    carried_findings, no checker-mode drive handoff, stopped_at 'review'; 37c: run N+2 with nothing changed stops at
    'review' again with both names still carried (the stall fails closed, never a pass); 37d: run N+1's re-check answers
    six entries that only resemble the names (another case, a longer name, a shorter one) and both names stay carried,
    run N+2's answers one entry named exactly `C-ACME-09 e15` and only that name leaves carried, so the review row
    still fails on `claims §0.4`."""
    base = str(tmp_path)
    env = scrubbed_env(os.path.join(base, "env"))
    fx = fixture(FIX_37)
    R = build_loop_repo(base, env, fx)
    texts = loop_texts(fx, R)
    labels = RUN_LABELS
    for i, spec in enumerate(case["runs"]):
        child_slug = free_child_slug(R, env)
        assert child_slug == f"{SLUG}-{i + 1}", f"oracle: run {labels[i]} should find {SLUG}-{i + 1} free, found {child_slug}"
        before_rows, prev_tip = log_rows(R, env), rev(R, env, FEATURE)
        rec = run_loop_harness(base, f"run{i}", {"mode": "pipeline", "args": pipeline_args(fx, R),
                                                 "child": child_config(fx, spec, texts)}, env)
        after_rows = log_rows(R, env)
        if i == 0:
            probs = run_n_problems(case, fx, R, env, rec, child_slug)
        else:
            probs = run_n1_problems(case, fx, R, env, rec, child_slug, before_rows, after_rows, prev_tip, i)
        assert not probs, f"{case['row']} {case['name']}, run {labels[i]}:\n- " + "\n- ".join(probs)


def test_C_TRUTH_37_fixture_holds_the_five_step_and_survivor_cases():
    """@claim C-TRUTH-37 · self-check (green by design): run N's canned re-check rules both names CONTRADICTS and run
    N+1's names neither; run N's judge rules M7 a survivor with its three fields and run N+1's judge names M2 only; M7's
    fields occur nowhere else a prompt could take them from; every run names agents the fixture defines; the claims
    author answers only in run N; every mutant of the tautology note names a file of the plugin and rows that exist."""
    fx = fixture(FIX_37)
    by_row = {c["row"]: c for c in fx["cases"]}
    assert set(by_row) == {"37a", "37b", "37c", "37d"}
    for c in fx["cases"]:
        for i, r in enumerate(c["runs"]):
            assert (r["claims"] is not None) == (i == 0), (c["name"], i)
            for key, table in (("tests", fx["agents"]), ("review", fx["agents"]), ("recheck", fx["recheck"]),
                               ("judge", fx["judge"])):
                assert r[key] in table, (c["name"], i, key)
            if c["kind"] == "contradicts":
                assert ("carried_after" in r) == (i > 0), (c["name"], i)
    for row in ("37a", "37c", "37d"):
        c = by_row[row]
        first = {e["claim"]: e["verdict"] for e in fx["recheck"][c["runs"][0]["recheck"]]["entries"]}
        assert all(first.get(n) == "CONTRADICTS" for n in c["names"]) and len(c["names"]) == 2, first
        assert c["names"] == ["C-ACME-09 e15", "claims §0.4"], c["names"]
    for row in ("37a", "37c"):
        c = by_row[row]
        later = {e["claim"] for r in c["runs"][1:] for e in fx["recheck"][r["recheck"]]["entries"]}
        assert not later & set(c["names"]), later
        assert all(r["carried_after"] == c["names"] for r in c["runs"][1:]), c["name"]
    c, names = by_row["37d"], by_row["37d"]["names"]
    near = fx["recheck"][c["runs"][1]["recheck"]]["entries"]
    exact = fx["recheck"][c["runs"][2]["recheck"]]["entries"]
    assert all(e["verdict"] == "SUPPORTED" and e["test_can_say_no"] is True for e in near + exact), "only the name rule may decide"
    assert not {e["claim"] for e in near} & set(names), "a near-miss entry equals a carried name"
    for n in names:   # each name has a neighbour of the kinds a loose rule would take for it
        assert [e["claim"] for e in near if e["claim"] != n and e["claim"].casefold() == n.casefold()], n
        assert [e["claim"] for e in near if e["claim"] != n and e["claim"].startswith(n)], n
    assert [e["claim"] for e in near if e["claim"] != names[0] and names[0].startswith(e["claim"])], "no shorter name"
    assert [e["claim"] for e in exact] == [names[0]], exact
    assert [r["carried_after"] for r in c["runs"][1:]] == [names, names[1:]], c["runs"]
    c = by_row["37b"]
    surv = fx["judge"][c["survivor_judge"]]["survivors"]
    assert [s["mutant"] for s in surv] == ["M7"] and all(surv[0][k] for k in ("input", "breaks", "kill_row"))
    nxt = fx["judge"][c["runs"][1]["judge"]]
    assert {e["mutant"] for e in nxt["equivalent"]} | {s["mutant"] for s in nxt["survivors"]} == set(c["judged_next"]) == {"M2"}
    others = json.dumps({k: v for k, v in fx.items() if k != "judge"}) + json.dumps(
        {k: v for k, v in fx["judge"].items() if k != c["survivor_judge"]})
    for k in ("input", "breaks", "kill_row"):
        assert surv[0][k] not in others, f"M7's {k} also occurs elsewhere in the fixture"
    rows = {c2["row"] for c2 in fx["cases"]}
    for m in fx["after_the_build"]:
        assert os.path.isfile(os.path.join(REAL_PLUGIN, m["file"])) or m["file"].endswith("truth_gate.py"), m
        assert set(m["rows"]) <= rows, m


FAKE_TG = r'''"""A fake truth_gate.py for the loop harness self-check: `facts` writes its J canonically at --root/--facts and
prints a facts answer; any other subcommand appends its argv to <root>/tg-calls.jsonl and prints {ok, exit, phase}."""
import json
import os
import sys

argv = sys.argv[1:]
sub = argv[0]


def val(flag):
    return argv[argv.index(flag) + 1]


root = val("--root")
if sub == "facts":
    data = (json.dumps(json.loads(val("--facts-json")), sort_keys=True, indent=2) + "\n").encode("utf-8")
    path = os.path.join(root, val("--facts"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    print(json.dumps({"ok": True, "exit": 0, "phase": "facts", "path": val("--facts")}))
else:
    with open(os.path.join(root, "tg-calls.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(argv) + "\n")
    print(json.dumps({"ok": True, "exit": 0, "phase": sub}))
'''
SAMPLE_PIPELINE = r'''// harness self-check sample (not the workflow): one TG relay line, then the child, whose throw it catches
const A = args
const r = await agent(`Mechanical task, no judgment.\n\npython3 -I ${A.tg} plan --root ${A.repo} --slug acme --spec 'docs/specs/acme spec.md' --claims docs/specs/acme-claims.md`, { label: 'gate:plan', schema: { type: 'object', properties: { process_exit: { type: 'integer' } } } })
let caught = null
try { await workflow('truth-telling-loop', A.child) } catch (e) { caught = { message: String(e.message), is_error: e instanceof Error } }
return { plan: r, caught }
'''
SAMPLE_CHILD = r'''// harness self-check sample (not the child): a base read, the facts writer, its commit, a throw naming the digest
const A = args
const shq = (s) => "'" + String(s).replace(/'/g, "'\\''") + "'"
const READ = { type: 'object', properties: { text: { type: 'string' }, facts: { type: ['object', 'null'] }, present: { type: 'boolean' } } }
const before = await agent(`Read the earlier facts: git show ${A.base}:${A.facts_path}`, { label: 'facts-base', schema: READ })
const J = { models: { claims: 'model-c' }, names: ['claims §0.4', "it's quoted"] }
const w = await agent(`Run exactly:\npython3 -I ${A.tg} facts --root ${A.repo} --facts ${A.facts_path} --slug ${A.slug} --facts-json ${shq(JSON.stringify(J))}`, { label: 'facts', schema: { type: 'object', properties: { ok: { type: 'boolean' }, sha256: { type: 'string' }, process_exit: { type: 'integer' } } } })
const c = await agent(`Commit that file: git add ${A.facts_path} && git commit -m "docs: review facts for ${A.slug}"`, { label: 'facts-commit', schema: { type: 'object', properties: { facts_sha256: { type: 'string' }, note: { type: 'string' } } } })
throw new Error(`sample ${JSON.stringify({ before_present: before.present, before_text: before.text, writer_exit: w.process_exit, writer_sha256: w.sha256 })} [facts-sha256: ${c.facts_sha256}]`)
'''


def test_C_TRUTH_37_harness_runs_tg_lines_commits_and_base_reads_for_real(tmp_path):
    """@claim C-TRUTH-37 · harness self-check (green by design): with a fake TG and two sample bodies (never the
    workflows), the loop harness runs a TG relay line under the shell (a quoted word stays one word), answers its JSON
    plus process_exit, runs the child for workflow(), runs a writer line for real (its J intact through shell quoting),
    plays the commit prompt as a real commit and answers its sha fields with the committed bytes' sha256, plays the
    base read as a real `git show` (absent at base: empty text, null object), and hands the child's throw to the
    pipeline as an Error of the pipeline's own realm."""
    base = str(tmp_path)
    env = scrubbed_env(os.path.join(base, "env"))
    fx = fixture(FIX_37)
    R = build_loop_repo(base, env, fx)
    tg = os.path.join(base, "fake", "truth_gate.py")
    write_file(tg, FAKE_TG)
    head = rev(R, env, "HEAD")
    child = {"repo": R, "slug": "acme-1", "base": head, "facts_path": FACTS, "tg": tg}
    rec = run_loop_harness(base, "sample", {"mode": "pipeline", "args": {"repo": R, "tg": tg, "child": child},
                                            "child": {}}, env, pipeline=SAMPLE_PIPELINE, child=SAMPLE_CHILD)
    assert rec["harness_errors"] == [] and rec["threw"] is None, (rec["harness_errors"], rec["threw"])
    ret = rec["returned"]
    assert ret["plan"] == {"ok": True, "exit": 0, "phase": "plan", "process_exit": 0}, ret["plan"]
    with open(os.path.join(R, "tg-calls.jsonl"), encoding="utf-8") as f:
        calls = [json.loads(x) for x in f]
    assert calls == [["plan", "--root", R, "--slug", "acme", "--spec", "docs/specs/acme spec.md", "--claims",
                      "docs/specs/acme-claims.md"]], calls
    run = rec["child_runs"][0]
    assert run["name"] == "truth-telling-loop" and run["threw_name"] == "Error", run["threw_name"]
    committed = git_bytes(R, env, f"HEAD:{FACTS}")
    assert committed == canonical({"models": {"claims": "model-c"}, "names": ["claims §0.4", "it's quoted"]})
    assert git(R, env, "log", "-1", "--format=%s").strip() == "docs: review facts for acme-1"
    digest = sha256_bytes(committed)
    body = json.dumps({"before_present": False, "before_text": "", "writer_exit": 0, "writer_sha256": digest},
                      separators=(",", ":"))
    assert run["threw"] == f"sample {body} [facts-sha256: {digest}]", run["threw"]
    assert ret["caught"] == {"message": run["threw"], "is_error": True}, ret["caught"]
    kinds = [c["kind"] for c in run["calls"]]
    assert kinds == ["base-read", "writer", "commit"], kinds


def test_C_TRUTH_37_harness_drives_todays_child_through_its_git_steps(tmp_path):
    """@claim C-TRUTH-37 · harness self-check (green by design): the loop harness drives the real child (no
    gate_scripts_dir, no test_command: the path R-TRUTH-12 keeps) through its real git steps: the canned authors make
    truth/<slug>-{claims,tests,review}, each claims_check command exits 0 on their files, run N's canned re-check ends
    the child with its CONTRADICTS throw, and a clean run reaches the handoff, whose file and map are committed on the
    review branch and pass the pinned check_handoff."""
    base = str(tmp_path)
    env = scrubbed_env(os.path.join(base, "env"))
    fx = fixture(FIX_37)
    by_row = {c["row"]: c for c in fx["cases"]}
    for label, spec in (("contradicts", by_row["37a"]["runs"][0]),
                        ("clean", dict(by_row["37a"]["runs"][0], tests="tests_fixed", review="review_none",
                                       recheck="names_neither", judge="none"))):
        sub = os.path.join(base, label)
        os.makedirs(sub)
        R = build_loop_repo(sub, env, fx)
        texts = loop_texts(fx, R)
        args = base_child_args(fx, R, "acme-1", rev(R, env, "HEAD"))
        rec = run_loop_harness(sub, "child", {"mode": "child", "args": args, "child": child_config(fx, spec, texts)}, env)
        assert rec["harness_errors"] == [], rec["harness_errors"]
        crun = rec["child_runs"][0]
        for step in ("claims", "tests", "review"):
            assert rev(R, env, f"truth/acme-1-{step}"), f"{label}: no branch truth/acme-1-{step}"
        checks = [c for c in crun["calls"] if c["label"] in ("claims-check", "claims-check-final", "claims-check-spec")]
        assert [c["label"] for c in checks] == ["claims-check", "claims-check-final", "claims-check-spec"], checks
        assert all(c["answer"]["exit"] == 0 for c in checks), [(c["label"], c["answer"]["report"][:400]) for c in checks]
        if label == "contradicts":
            assert crun["threw_name"] == "Error" and crun["threw"].startswith("claims-recheck:"), crun["threw"]
            continue
        assert crun["threw"] is None and isinstance(crun["returned"], dict), crun["threw"]
        wt = os.path.join(R, ".claude", "worktrees", "truth-acme-1-review")
        for path in (HANDOFF, MAP):
            assert git_bytes(R, env, f"truth/acme-1-review:{path}") is not None, f"{path} not committed on the review branch"
        p = run([PY, "-I", PIN_CHECK_HANDOFF, "--root", wt, os.path.join(wt, HANDOFF)], wt, env)
        assert p.returncode == 0 and json.loads(p.stdout)["ok"] is True, p.stdout[-800:]


def test_C_TRUTH_37_harness_spec_box_answers_carry_the_pipeline_without_truth(tmp_path):
    """@claim C-TRUTH-37 · harness self-check (green by design): without `truth` (the workflow as at base), the W-stub's
    Spec-box answers carry the real pipeline through spec (pass), spec-inspection (a resume hit) and dashboard-match
    (not_run after the formula probe) to stopped_at null, with no TG line and no workflow() call."""
    base = str(tmp_path)
    env = scrubbed_env(os.path.join(base, "env"))
    fx = fixture(FIX_37)
    R = build_loop_repo(base, env, fx)
    args = pipeline_args(fx, R)
    args.pop("truth")
    rec = run_loop_harness(base, "base", {"mode": "pipeline", "args": args, "child": {}}, env)
    assert rec["harness_errors"] == [] and rec["threw"] is None, (rec["harness_errors"], rec["threw"])
    ret = rec["returned"]
    assert ret["stopped_at"] is None, ret
    assert [(p["phase"], p["status"], p["skipped"]) for p in ret["phases"]] == [
        ("spec", "pass", False), ("spec-inspection", None, True), ("dashboard-match", "not_run", False)], ret["phases"]
    assert not [c for c in rec["calls"] if c["kind"] == "tg"] and rec["child_runs"] == []


# ---- the oracle side of C-TRUTH-37 can say no: fabricated known-bad worlds the step checks must flag ----------------
def world_37(base, env, facts_n, facts_n1=None, facts_n2=None):
    """A real repo shaped like the loop after run N (and N+1, N+2): feature fast-forwarded onto truth/acme-1-review (and
    truth/acme-2-review, truth/acme-3-review), each review tip holding the given facts bytes."""
    R = os.path.join(base, "world")
    new_repo(R, env)
    write_file(os.path.join(R, "a.txt"), "a\n")
    tips = [commit_all(R, env, "c0")]
    for n, data in ((1, facts_n), (2, facts_n1), (3, facts_n2)):
        if data is None:
            break
        git(R, env, "checkout", "-q", "-b", f"truth/{SLUG}-{n}-review")
        path = os.path.join(R, FACTS)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        write_file(os.path.join(R, f"run{n}.txt"), f"run {n}\n")   # a commit even when two runs hold the same facts bytes
        tips.append(commit_all(R, env, f"facts of run {n}"))
        git(R, env, "checkout", "-q", FEATURE)
        git(R, env, "merge", "--ff-only", "-q", f"truth/{SLUG}-{n}-review")
    return R, tips


def tg_rec(sub, *argv):
    return {"kind": "tg", "sub": sub, "argv": [sub, *argv], "line": " ".join([sub, *argv])}


def row(i, stage, status, model=None, findings=None):
    rep = json.dumps({"ok": status == "pass", "exit": 0 if status == "pass" else 1, "phase": stage,
                      "findings": findings or {}})
    return {"id": i, "slug": SLUG, "stage": stage, "status": status, "model": model, "report": rep,
            "input_hash": "0" * 64}


@pytest.mark.parametrize("kind", ["contradicts", "survivor"])
def test_C_TRUTH_37_step_checks_say_no_on_known_bad_worlds(kind, tmp_path):
    """@claim C-TRUTH-37 · self-check (green by design): the step checks pass a world shaped as the claim says and flag
    each planted fault: a wrong or missing tail, an engine-error throw, facts that list one name (or drop M7), no
    fast-forward, no post-throw adopt, stopped_at elsewhere, no resume keys, a claims author in run N+1, a re-check or
    judge prompt that lacks a name or field, carried findings dropped, a claim row, a failing test row, a passing
    review row or one without carried_findings, a checker-mode drive handoff, a handoff row."""
    base = str(tmp_path)
    env = scrubbed_env(os.path.join(base, "env"))
    fx = fixture(FIX_37)
    case = next(c for c in fx["cases"] if c["kind"] == kind)
    if kind == "contradicts":
        names = case["names"]
        f_n = canonical({"recheck": {"contradicts": names}, "carried": {"contradicts": []}})
        f_n1 = canonical({"recheck": {"contradicts": []}, "carried": {"contradicts": names}})
        bad_n = canonical({"recheck": {"contradicts": names[:1]}})
        bad_n1 = canonical({"recheck": {"contradicts": []}, "carried": {"contradicts": names[1:]}})
        prompt_ok = "judge again: " + " | ".join(json.dumps(n) for n in names)
        prompt_bad = "judge again: " + json.dumps(names[0])
        judge_label = "claims-recheck"
    else:
        surv = fx["judge"][case["survivor_judge"]]["survivors"][0]
        det = {k: surv[k] for k in ("input", "breaks", "kill_row")}
        f_n = canonical({"equivalents": {"survivors": ["M7"], "judged": ["M7"], "details": {"M7": det}}})
        f_n1 = canonical({"equivalents": {"survivors": [], "judged": ["M2"]}, "carried": {"survivors": ["M7"],
                                                                                          "details": {"M7": det}}})
        bad_n = canonical({"equivalents": {"survivors": ["M7"], "details": {"M7": dict(det, kill_row="x")}}})
        bad_n1 = canonical({"equivalents": {"survivors": [], "judged": ["M2"]}, "carried": {"survivors": []}})
        prompt_ok = "judge again: M7 " + " ".join(det.values())
        prompt_bad = "judge again: M7 " + det["input"]
        judge_label = "equivalents-judge"
    for data_n, data_n1, faults in ((f_n, f_n1, None), (bad_n, bad_n1, "facts")):
        sub = os.path.join(base, faults or "good")
        os.makedirs(sub)
        R, tips = world_37(sub, env, data_n, data_n1)
        digest = sha256_bytes(data_n)

        def rec_n(threw=f"no handoff [facts-sha256: {digest}]", name="Error", adopt=True, stopped="test", runs=1):
            return {"harness_errors": [], "threw": None, "threw_name": None, "returned": {"stopped_at": stopped},
                    "child_runs": [{"threw": threw, "threw_name": name, "calls": [], "args": {}}] * runs,
                    "calls": [tg_rec("adopt", "--allow-missing")] if adopt else []}

        # run N: feature on truth/acme-1-review's tip, as the post-throw adopt leaves it
        git(R, env, "reset", "-q", "--hard", tips[1])
        if faults is None:
            assert run_n_problems(case, fx, R, env, rec_n(), "acme-1") == []
            for bad, want in ((rec_n(threw="no handoff"), "tail"), (rec_n(threw="x [facts-sha256: " + "0" * 64 + "]"), "tail"),
                              (rec_n(name="TypeError"), "deliberate"), (rec_n(adopt=False), "adopt"),
                              (rec_n(stopped="review"), "stopped_at"), (rec_n(runs=0), "workflow() calls")):
                probs = run_n_problems(case, fx, R, env, bad, "acme-1")
                assert any(want in x for x in probs), (want, probs)
            git(R, env, "reset", "-q", "--hard", tips[0])
            probs = run_n_problems(case, fx, R, env, rec_n(), "acme-1")
            assert any("fast-forward" in x for x in probs), probs
            git(R, env, "reset", "-q", "--hard", tips[1])
        else:
            probs = run_n_problems(case, fx, R, env, rec_n(), "acme-1")
            assert any("step 1" in x and ("contradicts" in x or "M7" in x) for x in probs), probs
        # run N+1
        git(R, env, "reset", "-q", "--hard", tips[2])
        before = [row(1, "claim", "pass", "fable")]
        after = before + [row(2, "test", "pass", "fable"), row(3, "review", "fail", "model-r", {"carried_findings": ["x"]})]
        good_calls = [tg_rec("drive", "claim", "--root", R), tg_rec("drive", "test", "--root", R),
                      tg_rec("drive", "review", "--root", R), tg_rec("drive", "handoff", "--resume-only")]

        def rec_n1(args=None, calls=None, child_calls=None, stopped="review"):
            a = {"claims_branch": FEATURE, "claims_sha": tips[1], "claims_model": "fable"} if args is None else args
            cc = [{"label": judge_label, "prompt": prompt_ok}] if child_calls is None else child_calls
            return {"harness_errors": [], "threw": None, "threw_name": None, "returned": {"stopped_at": stopped},
                    "child_runs": [{"args": a, "calls": cc, "threw": None, "threw_name": None}],
                    "calls": good_calls if calls is None else calls}

        def n1(rec, b=before, a=after):
            return run_n1_problems(case, fx, R, env, rec, "acme-2", b, a, tips[1])

        if faults is not None:
            assert any("step 4" in x for x in n1(rec_n1())), n1(rec_n1())
            continue
        assert n1(rec_n1()) == []
        no_model = {"claims_branch": FEATURE, "claims_sha": tips[1]}
        for bad, want in ((rec_n1(args=no_model), "claims_model"),
                          (rec_n1(child_calls=[{"label": "claims", "prompt": ""}, {"label": judge_label, "prompt": prompt_ok}]), "claims author"),
                          (rec_n1(child_calls=[{"label": judge_label, "prompt": prompt_bad}]), "prompt"),
                          (rec_n1(calls=good_calls + [tg_rec("drive", "handoff", "--root", R)]), "drive handoff"),
                          (rec_n1(calls=good_calls[1:]), "drive claim"),
                          (rec_n1(stopped="handoff"), "stopped_at")):
            probs = n1(bad)
            assert any(want in x for x in probs), (want, probs)
        for a2, want in ((after + [row(4, "claim", "pass", "fable")], "claim row"),
                         ([before[0], row(2, "test", "fail", "fable"), after[2]], "test rows"),
                         ([before[0], after[1], row(3, "review", "pass", "model-r")], "review rows"),
                         ([before[0], after[1], row(3, "review", "fail", "model-r", {"judge_missing": []})], "review rows"),
                         (after + [row(4, "handoff", "fail")], "handoff row")):
            probs = n1(rec_n1(), a=a2)
            assert any(want in x for x in probs), (want, probs)
        probs = n1(rec_n1(), b=[row(1, "claim", "pass", None)])
        assert any("step 3" in x for x in probs), probs


def test_C_TRUTH_37_step_checks_say_no_on_near_miss_and_stall_worlds(tmp_path):
    """@claim C-TRUTH-37 · self-check (green by design): on row 37d's world (the facts of run N list both names, run N+1
    carries both, run N+2 carries `claims §0.4` alone) the run N+1 and run N+2 step checks pass, and each planted fault
    is flagged: facts that dropped `C-ACME-09 e15` after near-miss entries (a case fold, a longer or a shorter name),
    facts that keep it after an entry named exactly that, the wrong name dropped, both dropped, a re-check on run N+2
    that is not empty of findings, a re-check prompt that lacks a name the base facts list, a claims author on run N+2,
    a failing test row, a claim row, a passing or carried-less review row, a handoff row, stopped_at elsewhere; a
    passing test row or none at all (a skip) on run N+2 reads clean."""
    env = scrubbed_env(os.path.join(str(tmp_path), "env"))
    fx = fixture(FIX_37)
    case = next(c for c in fx["cases"] if c["row"] == "37d")
    names, last = case["names"], case["names"][1:]

    def facts(contradicts, carried):
        return canonical({"recheck": {"contradicts": contradicts}, "carried": {"contradicts": carried}})

    f_n, f_n1, f_n2 = facts(names, []), facts([], names), facts([], last)
    before = [row(1, "claim", "pass", "fable")]
    review = row(3, "review", "fail", "model-r", {"carried_findings": ["x"]})
    after = before + [row(2, "test", "pass", "fable"), review]
    prompt = "judge again: " + " | ".join(json.dumps(n) for n in names)

    def world(label, data_n1, data_n2):
        sub = os.path.join(str(tmp_path), label)
        os.makedirs(sub)
        return world_37(sub, env, f_n, data_n1, data_n2)

    def rec_of(R, tips, i, args=None, calls=None, child_calls=None, stopped="review"):
        good = [tg_rec("drive", "claim", "--root", R), tg_rec("drive", "test", "--root", R),
                tg_rec("drive", "review", "--root", R), tg_rec("drive", "handoff", "--resume-only")]
        a = {"claims_branch": FEATURE, "claims_sha": tips[i], "claims_model": "fable"} if args is None else args
        cc = [{"label": "claims-recheck", "prompt": prompt}] if child_calls is None else child_calls
        return {"harness_errors": [], "threw": None, "threw_name": None, "returned": {"stopped_at": stopped},
                "child_runs": [{"args": a, "calls": cc, "threw": None, "threw_name": None}],
                "calls": good if calls is None else calls}

    def check(R, tips, i, rec, b=before, a=after):
        return run_n1_problems(case, fx, R, env, rec, f"{SLUG}-{i + 1}", b, a, tips[i], i)

    R, tips = world("good", f_n1, f_n2)
    for i in (1, 2):
        assert check(R, tips, i, rec_of(R, tips, i)) == [], (i, check(R, tips, i, rec_of(R, tips, i)))
    assert check(R, tips, 2, rec_of(R, tips, 2), a=[before[0], review]) == [], "a skipped test gate on run N+2 is clean"
    # run N+2 hands the re-check the names run N+1 left carried: a prompt without one is flagged, and so is a claims author
    for bad, want in ((rec_of(R, tips, 2, child_calls=[{"label": "claims-recheck", "prompt": "judge again: " + json.dumps(names[0])}]), "prompt"),
                      (rec_of(R, tips, 2, child_calls=[{"label": "claims-recheck", "prompt": "judge again: " + json.dumps(names[1])}]), "prompt"),
                      (rec_of(R, tips, 2, child_calls=[{"label": "claims", "prompt": ""}, {"label": "claims-recheck", "prompt": prompt}]), "claims author"),
                      (rec_of(R, tips, 2, args={"claims_branch": FEATURE, "claims_sha": tips[2]}), "claims_model"),
                      (rec_of(R, tips, 2, args={"claims_branch": FEATURE, "claims_sha": tips[1], "claims_model": "fable"}), "claims_sha"),
                      (rec_of(R, tips, 2, stopped="handoff"), "stopped_at"),
                      (rec_of(R, tips, 2, stopped=None), "stopped_at")):
        probs = check(R, tips, 2, bad)
        assert any(want in x for x in probs), (want, probs)
    for a2, want in (([before[0], row(2, "test", "fail", "fable"), review], "failing test row"),
                     (after + [row(4, "claim", "pass", "fable")], "claim row"),
                     ([before[0], after[1], row(3, "review", "pass", "model-r")], "review rows"),
                     ([before[0], after[1], row(3, "review", "fail", "model-r", {"judge_missing": []})], "review rows"),
                     (after + [row(4, "handoff", "fail")], "handoff row")):
        probs = check(R, tips, 2, rec_of(R, tips, 2), a=a2)
        assert any(want in x for x in probs), (want, probs)
    # the facts a loose or a never-dropping writer leaves
    for label, data_n1, data_n2, i in (
            ("folded", facts([], last), None, 1),          # run N+1: e15 dropped though no entry equals it
            ("none_left", facts([], []), None, 1),
            ("kept", f_n1, facts([], names), 2),           # run N+2: e15 kept though an entry equals it
            ("wrong_name", f_n1, facts([], names[:1]), 2),  # the other name dropped
            ("both_dropped", f_n1, facts([], []), 2),
            ("recheck_still_lists", f_n1, facts(["x"], last), 2)):
        R2, tips2 = world(label, data_n1, data_n2)
        probs = check(R2, tips2, i, rec_of(R2, tips2, i))
        assert any("step 4" in x for x in probs), (label, probs)
