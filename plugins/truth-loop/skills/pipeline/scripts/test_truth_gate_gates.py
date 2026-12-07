r"""Truth phases, the gates lane (truth-loop v2, build step 7 slice 2; truth-phases spec revision 5).

Claims (docs/specs/truth-phases-claims.md, section 1), one test per row or B_o of the doc:
  C-TRUTH-05  the claim gate: the four spec findings and spec drift decide, nothing else (R-TRUTH-03)
  C-TRUTH-06  test gate part one: eight claims_check findings and a stale map (R-TRUTH-04)
  C-TRUTH-07  the runner rule, the exact pytest calls, measured ids, a report the cap cannot cut (R-TRUTH-05)
  C-TRUTH-08  the scratch copy is the working tree as git sees it, and nothing else (R-TRUTH-05)
  C-TRUTH-09  red per claim, from measured ids that cite it by name or `@claim` tag (R-TRUTH-05)
The words of the doc's section 0 hold here with their meanings (TG, answer, G, G+x, layout copy, pytest shim).

Known-bad fixtures: fixtures/known-bad/C-TRUTH-05.gates.json ... C-TRUTH-09.gates.json, one per claim. Each holds the
claim's rows with their expected values from the doc (`expect`), the known-bad answers (B_f) the row's judge must
refuse (`known_bad`, plus `common_known_bad` for every row), the faults each row kills (`teeth`, described under
`faults`: the mutation sweep after the build plants them in a scratch copy of truth_gate.py), `today`, `red_reason`
and `why`.

Shape of every test (claims 0.4: "every test pairs any half that holds today with a half that needs the build"):
  1. the world: G (claims 0.2) built once per session from the doc's words, copied into a fresh temp folder per
     case, then changed as the row says;
  2. the half that holds today: the oracle confirms the row's expected values (the pinned claims_check run by the
     test; pytest run by the test with the doc's argv in a copy it made; the doc's own words made executable for a
     cross-check only), then the row's judge says YES to a doc-conforming answer and NO to every known-bad answer;
  3. the half that needs the build: TG as its own `python3 -I` process (300 s, never retried), cwd an empty folder,
     HOME, TMPDIR and the git config pointed at fresh folders of the case; the same judge on its answer.
Red today: skills/pipeline/scripts/truth_gate.py does not exist at base b1de320, so step 3 reads no answer (python3
exits 2 with an empty stdout) in every test. Green today: none.

Oracle (R17): the doc, the spec and the bytes the test wrote. Expected findings and maps come from the pinned
claims_check, measured ids from pytest run by the test; never from TG's own output.

Override, for the mutation sweep only: TRUTH_GATE_SCRIPT=<a copy named truth_gate.py at the plugin layout, with
../../truth-telling/scripts/claims_check.py and ../../execute/scripts/check_handoff.py beside it>.
Shared helpers come by import from the locked module test_gate_phase.py (sha256, write_file, stderr_text, and the
suite-wide guard that the plugin's own ledger never changes); what this lane adds lives here.
"""
import ast
import copy
import functools
import json
import os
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

from test_gate_phase import sha256_bytes, sha256_path, stderr_text, write_file  # noqa: E402  the locked module's helpers
from test_gate_phase import plugin_ledger_untouched  # noqa: E402,F401  suite-wide guard: the plugin's ledger never changes

PY = sys.executable
PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TG = os.environ.get("TRUTH_GATE_SCRIPT") or os.path.join(HERE, "truth_gate.py")
CLAIMS_CHECK = os.path.join(PLUGIN, "skills", "truth-telling", "scripts", "claims_check.py")
WRITE_HANDOFF = os.path.join(PLUGIN, "skills", "truth-telling", "scripts", "write_handoff.py")
CHECK_HANDOFF = os.path.join(PLUGIN, "skills", "execute", "scripts", "check_handoff.py")
LEDGER = os.path.join(HERE, "ledger.py")
FIXDIR = os.path.join(PLUGIN, "fixtures", "known-bad")
LANE = "gates"
TG_TIMEOUT = 300  # claims 0.4: one run per case, 300 s; a timeout is red and never retried
TOOL_TIMEOUT = 120

# G's paths and ids (claims 0.2), repo-relative and POSIX-spelled
SPEC = "docs/specs/acme-spec.md"
CLAIMS = "docs/specs/acme-claims.md"
MAP = "docs/specs/acme-claims-map.json"
FACTS = "docs/specs/acme-review-facts.json"
HANDOFF = "docs/specs/acme-handoff.json"
TESTS = "tests/test_acme.py"
FIXTURES = "fixtures/known-bad"
PROBE = "tests/test_probe.py"
CMD = "python3 -m pytest -q tests/test_acme.py"
ID1 = TESTS + "::test_C_ACME_01_known_bad_reads_red"
ID2 = TESTS + "::test_C_ACME_02_known_bad_reads_red"
AUTHORS = '{"claims":"model-c","tests":"model-t","review":"model-r"}'

FOUR = ("uncovered_requirements", "unknown_covers", "claims_without_covers", "unpinned_spec")
EIGHT = ("orphan_claims", "orphan_tests", "unknown_ids", "missing_known_bad", "duplicate_ids", "malformed_ids",
         "source_drift", "malformed_pins")
ERROR_TOKEN = re.compile(r"^[a-z][a-z_]*: ")
TEST_ID = re.compile(r"^\S+::\S")
DOC_ROWS = {  # the rows section 1 of the doc lists per claim (08: the probes 08a..08g and 08i..08k share one run)
    "C-TRUTH-05": {"05a", "05b", "05c", "05d", "05e", "05f", "05g", "05h", "05i", "05j", "05k", "05l", "bo"},
    "C-TRUTH-06": {"06a", "06b", "06c", "06d", "06e", "06f", "06g", "06h", "06i", "06j", "06k", "06l", "06m"},
    "C-TRUTH-07": {"07a", "07b", "07c", "07d", "07e", "07f", "07g", "07h", "07i", "07j", "07k", "07l", "07m", "07n",
                  "07o", "07p", "07q"},
    "C-TRUTH-08": {"08", "08h"},
    "C-TRUTH-09": {"09a", "09b", "09c", "09d", "09e", "09f", "09g"},
}


# ---- small helpers -----------------------------------------------------------------------------------------------
def mkdir(path):
    os.makedirs(path, exist_ok=True)
    return path


def write_bytes(path, data):
    mkdir(os.path.dirname(path))
    with open(path, "wb") as f:
        f.write(data)


def read_text(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def canonical(obj):
    """Canonical bytes (claims 0.1)."""
    return json.dumps(obj, sort_keys=True, indent=2) + "\n"


def base_env(case):
    """What every scratch process of a case sees: PATH with `python3` = the test's interpreter first (so the doc's
    `python3 -m pytest` finds pytest), HOME, the XDG folders and an empty git config of the case, and no PYTHON* or
    PYTEST* variable of the test's own process."""
    bindir = mkdir(os.path.join(case, "bin"))
    for name in ("python3", "python"):
        write_file(os.path.join(bindir, name), "#!/bin/sh\nexec %s \"$@\"\n" % shlex.quote(PY), mode=0o755)
    gcfg = os.path.join(case, "gitconfig")
    if not os.path.exists(gcfg):
        write_file(gcfg, "")
    env = {"PATH": os.pathsep.join([bindir, os.environ.get("PATH", os.defpath)]),
           "HOME": mkdir(os.path.join(case, "home")),
           "XDG_CONFIG_HOME": mkdir(os.path.join(case, "xdg-config")),
           "XDG_CACHE_HOME": mkdir(os.path.join(case, "xdg-cache")),
           "GIT_CONFIG_GLOBAL": gcfg, "GIT_CONFIG_NOSYSTEM": "1"}
    for k in ("LANG", "LC_ALL", "LC_CTYPE", "SYSTEMROOT"):
        if k in os.environ:
            env[k] = os.environ[k]
    return env


def git(cwd, env, *args, check=True):
    p = subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, timeout=TOOL_TIMEOUT)
    if check:
        assert p.returncode == 0, ("git", args, p.returncode, stderr_text(p)[-600:])
    return p


def tool(script, args, env, cwd):
    """A pinned tool (claims_check, write_handoff, check_handoff, ledger.py) as its own `python3 -I` process."""
    return subprocess.run([PY, "-I", script, *args], cwd=cwd, env=env, capture_output=True, timeout=TOOL_TIMEOUT)


def assert_outside_any_repo(folder, env):
    p = git(folder, env, "rev-parse", "--show-toplevel", check=False)
    assert p.returncode != 0, (f"the scratch folder {folder} sits inside the git work tree {p.stdout.decode().strip()}: "
                               "claims 0.2 builds G outside any repo (run pytest with --basetemp outside every repo)")


def tree_snapshot(top):
    """R's snapshot outside `.git/` (path, type, bytes, link target), read by the test itself (E4)."""
    out = []
    for d, dirs, files in os.walk(top):
        rel_d = os.path.relpath(d, top)
        if rel_d == ".":
            dirs[:] = [x for x in dirs if x != ".git"]
        dirs.sort()
        for n in sorted(dirs + files):
            full = os.path.join(d, n)
            rel = os.path.normpath(os.path.join(rel_d, n))
            st = os.lstat(full)
            if stat.S_ISLNK(st.st_mode):
                out.append((rel, "link", os.readlink(full)))
            elif stat.S_ISDIR(st.st_mode):
                out.append((rel, "dir"))
            elif stat.S_ISREG(st.st_mode):
                out.append((rel, "file", sha256_path(full), stat.S_IMODE(st.st_mode)))
            else:
                out.append((rel, "other", st.st_mode))
    return out


# ---- G, the clean repo (claims 0.2), built from the doc's words ---------------------------------------------------
SPEC_TEXT = "# Acme spec\n\n#### R-ACME-01 · a\nThe first requirement.\n\n#### R-ACME-02 · b\nThe second requirement.\n"
TEST_HEAD = '''import json
import os

FIX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fixtures", "known-bad")


def _verdict(cid):
    with open(os.path.join(FIX, cid + ".json"), encoding="utf-8") as f:
        return json.load(f)["verdict"]
'''
VERDICT_FAIL = '{"verdict": "fail"}\n'
VERDICT_PASS = '{"verdict": "pass"}\n'


def red_test(cid, want="pass"):
    """G's test for one claim: asserts that the claim's known-bad fixture holds "verdict": "pass" (it holds fail)."""
    return (f'\n\ndef test_{cid.replace("-", "_")}_known_bad_reads_red():\n    """@claim {cid}"""\n'
            f'    assert _verdict("{cid}") == "{want}"\n')


G_TEST_TEXT = TEST_HEAD + red_test("C-ACME-01") + red_test("C-ACME-02")


def claims_text(spec_digest):
    return (f"# Acme claims\n\n> source: acme-spec.md sha256:{spec_digest}\n\n"
            "#### C-ACME-01 · a\nCovers: R-ACME-01\n\nThe first claim.\n\n"
            "#### C-ACME-02 · b\nCovers: R-ACME-02\n\nThe second claim.\n")


def build_map(R, env, cwd, tests=(TESTS,), pattern=None):
    """The map as claims 0.2 writes it: the pinned claims_check with --map-out (never by hand)."""
    args = ["--root", R, "--claims", os.path.join(R, CLAIMS)]
    for t in sorted(tests):
        args += ["--tests", os.path.join(R, t)]
    args += ["--fixtures", os.path.join(R, FIXTURES)] + (["--id-pattern", pattern] if pattern else [])
    p = tool(CLAIMS_CHECK, args + ["--map-out", os.path.join(R, MAP)], env, cwd)
    assert p.returncode in (0, 1), ("claims_check --map-out", p.returncode, stderr_text(p)[-400:], p.stdout[-400:])
    return p


def g_facts(R):
    """A valid fresh facts file shaped as Derive builds it (claims 0.1, 0.2): models model-c/-t/-r/-k/-j, every list
    and detail empty, independence_ok true, `bound` read from the bytes on disk."""
    def sha(rel):
        return sha256_path(os.path.join(R, rel))
    return {
        "schema": "truth-review-facts/1", "slug": "acme",
        "models": {"claims": "model-c", "tests": "model-t", "review": "model-r", "recheck": "model-k",
                   "equivalents": "model-j"},
        "independence_ok": True,
        "recheck": {"changed": False, "entries": 0, "contradicts": [], "invented": [], "toothless": []},
        "equivalents": {"checked": 0, "survivors": [], "judged": [], "details": {}},
        "bound": {"claims": sha(CLAIMS), "tests": {TESTS: sha(TESTS)},
                  "fixtures": {f"{FIXTURES}/{c}.json": sha(f"{FIXTURES}/{c}.json") for c in ("C-ACME-01", "C-ACME-02")}},
        "carried": {"contradicts": [], "toothless": [], "survivors": [], "details": {}},
    }


def build_g(R, env, cwd):
    mkdir(R)
    git(R, env, "init", "-q")
    git(R, env, "config", "user.name", "acme-tester")
    git(R, env, "config", "user.email", "tester@example.invalid")
    git(R, env, "config", "commit.gpgsign", "false")
    git(R, env, "config", "maintenance.auto", "false")
    git(R, env, "config", "gc.auto", "0")
    write_file(os.path.join(R, SPEC), SPEC_TEXT)
    write_file(os.path.join(R, CLAIMS), claims_text(sha256_path(os.path.join(R, SPEC))))
    write_file(os.path.join(R, TESTS), G_TEST_TEXT)
    for c in ("C-ACME-01", "C-ACME-02"):
        write_file(os.path.join(R, FIXTURES, c + ".json"), VERDICT_FAIL)
    p = build_map(R, env, cwd)
    assert p.returncode == 0, ("G's map must report no finding", p.stdout.decode("utf-8", "replace")[-800:])
    write_file(os.path.join(R, FACTS), canonical(g_facts(R)))
    git(R, env, "add", "-A")
    git(R, env, "commit", "-q", "-m", "acme: spec, claims, tests, fixtures, map, facts")
    head = git(R, env, "rev-parse", "HEAD").stdout.decode().strip()
    args = ["--root", R, "--slug", "acme", "--claims-path", CLAIMS, "--claims-commit", head, "--test-command", CMD,
            "--test-file", TESTS, "--test-id", ID1, "--test-id", ID2, "--failing", ID1, "--failing", ID2,
            "--authored-by", AUTHORS, "--claims-map", MAP, "--fixtures", FIXTURES, "--expect-count", "2",
            "--out", os.path.join(R, HANDOFF)]
    p = tool(WRITE_HANDOFF, args, env, cwd)
    assert p.returncode == 0, ("write_handoff on G", p.returncode, stderr_text(p)[-600:])
    p = tool(LEDGER, ["--repo", R, "init"], env, cwd)
    assert p.returncode == 0, ("ledger.py init on G", p.returncode, stderr_text(p)[-400:])
    git(R, env, "add", "-A", "--", ".", ":(exclude).truth")
    git(R, env, "commit", "-q", "-m", "acme: handoff")


def check_g(R, env, cwd):
    """G is what the doc's words say: the spec findings are empty, the committed handoff verifies, and git sees only
    `.truth/` (a half that holds today for every test of the lane)."""
    empty = mkdir(os.path.join(cwd, "empty-tests"))
    p = tool(CLAIMS_CHECK, ["--root", R, "--claims", os.path.join(R, CLAIMS), "--tests", empty, "--no-fixtures",
                            "--spec", os.path.join(R, SPEC)], env, cwd)
    out = json.loads(p.stdout.decode("utf-8"))
    assert not any(out["findings"][k] for k in FOUR) and not out["findings"]["source_drift"], out["findings"]
    p = tool(CHECK_HANDOFF, ["--root", R, os.path.join(R, HANDOFF)], env, cwd)
    assert p.returncode == 0 and json.loads(p.stdout.decode("utf-8"))["ok"] is True, ("check_handoff on G", p.stdout[-600:])
    st = git(R, env, "status", "--porcelain", "--untracked-files=all").stdout.decode()
    assert st == "?? .truth/.gitignore\n", st


@pytest.fixture(scope="session")
def g_template(tmp_path_factory):
    base = os.path.realpath(str(tmp_path_factory.mktemp("truth-gates-g")))
    env = base_env(base)
    assert_outside_any_repo(base, env)
    R = os.path.join(base, "G")
    build_g(R, env, mkdir(os.path.join(base, "cwd")))
    check_g(R, env, base)
    return R


class World:
    """One case: G copied into a fresh temp folder (realpath, so cwd and paths compare as strings), TMPDIR T for TG
    (fresh, empty), an empty cwd, the case's own env."""

    def __init__(self, tmp_path, template):
        self.case = os.path.realpath(str(tmp_path))
        self.env = base_env(self.case)
        assert_outside_any_repo(self.case, self.env)
        self.R = os.path.join(self.case, "G")
        shutil.copytree(template, self.R, symlinks=True)
        self.T = mkdir(os.path.join(self.case, "T"))
        self.cwd = mkdir(os.path.join(self.case, "cwd"))
        self._n = 0

    def p(self, rel):
        return os.path.join(self.R, *rel.split("/"))

    def fresh(self, stem):
        self._n += 1
        return mkdir(os.path.join(self.case, f"{stem}-{self._n}"))

    def read(self, rel):
        return read_text(self.p(rel))

    def write(self, rel, text):
        write_file(self.p(rel), text)

    def replace_once(self, rel, old, new):
        text = self.read(rel)
        assert text.count(old) == 1, (rel, old, text.count(old))
        self.write(rel, text.replace(old, new))

    def git(self, *args, check=True):
        return git(self.R, self.env, *args, check=check)

    def oracle_env(self):
        env = dict(self.env)
        env["TMPDIR"] = self.fresh("oracle-tmp")
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        return env

    def tg_env(self, first=()):
        env = dict(self.env)
        env["TMPDIR"] = self.T
        env["PATH"] = os.pathsep.join([*first, env["PATH"]])
        return env


@pytest.fixture
def w(tmp_path, g_template):
    return World(tmp_path, g_template)


# ---- TG, the half that needs the build ----------------------------------------------------------------------------
def run_tg(w, argv, script=None, first=(), snapshot=False, status=False):
    """One TG process (claims 0.4: E1 + E3 from a separate process, python3 -I, 300 s)."""
    obs = {}
    if snapshot:
        obs["snap_before"] = tree_snapshot(w.R)
    if status:
        obs["status_before"] = git_status(w)
    p = subprocess.run([PY, "-I", script or TG, *argv], cwd=w.cwd, env=w.tg_env(first), capture_output=True,
                       timeout=TG_TIMEOUT)
    obs.update(exit=p.returncode, stdout=p.stdout, stderr=p.stderr)
    if snapshot:
        obs["snap_after"] = tree_snapshot(w.R)
    if status:
        obs["status_after"] = git_status(w)
    return obs


def git_status(w):
    return w.git("status", "--porcelain", "--untracked-files=all", "--ignored").stdout.decode("utf-8", "replace")


def claim_argv(root, claims=CLAIMS, spec=SPEC, pattern=None):
    return ["claim", "--root", root, "--spec", spec, "--claims", claims] + (["--id-pattern", pattern] if pattern else [])


def tg_test_argv(w, cmd, pattern=None):
    return (["test", "--root", w.R, "--spec", SPEC, "--claims", CLAIMS, "--map", MAP, "--fixtures", FIXTURES,
             "--test-command", cmd] + (["--id-pattern", pattern] if pattern else []))


def handoff_argv(w, cmd):
    return ["handoff", "--root", w.R, "--spec", SPEC, "--claims", CLAIMS, "--map", MAP, "--fixtures", FIXTURES,
            "--facts", FACTS, "--handoff", HANDOFF, "--test-command", cmd]


# ---- the oracle: the pinned claims_check run by the test (claims 0.4, R17) ----------------------------------------
def cc_claim(w, root=None, claims=CLAIMS, spec=SPEC, pattern=None):
    """C-TRUTH-05's command, run by the test: `claims_check.py --root R --claims <abs C> --tests <empty folder>
    --no-fixtures --spec <abs S> [--id-pattern RX]`. Returns (exit, the printed object or None)."""
    root = root or w.R
    args = ["--root", root, "--claims", os.path.join(root, claims), "--tests", w.fresh("empty-tests"), "--no-fixtures",
            "--spec", os.path.join(root, spec)] + (["--id-pattern", pattern] if pattern else [])
    p = tool(CLAIMS_CHECK, args, w.oracle_env(), w.cwd)
    try:
        out = json.loads(p.stdout.decode("utf-8"))
    except ValueError:
        out = None
    return p.returncode, out


def spec_drift_of(out, root, claims, spec):
    """The source_drift entries that, joined to the claims doc's folder, name the spec (C-TRUTH-05)."""
    folder = os.path.dirname(os.path.join(root, claims))
    target = os.path.realpath(os.path.join(root, spec))
    return [e for e in out["findings"]["source_drift"] if os.path.realpath(os.path.join(folder, e["path"])) == target]


def cc_test(w, pattern=None):
    """C-TRUTH-06's command, run by the test: a `--tests <abs file>` per map-named test file in sorted order,
    `--fixtures <abs F>`, `[--id-pattern]`, `--map-out` into a scratch folder, no --spec."""
    with open(w.p(MAP), encoding="utf-8") as f:
        committed = json.load(f)
    names = sorted({t for c in committed["claims"].values() for t in c["tests"]})
    out_map = os.path.join(w.fresh("oracle-map"), "map.json")
    args = ["--root", w.R, "--claims", w.p(CLAIMS)]
    for n in names:
        args += ["--tests", w.p(n)]
    args += ["--fixtures", w.p(FIXTURES)] + (["--id-pattern", pattern] if pattern else []) + ["--map-out", out_map]
    p = tool(CLAIMS_CHECK, args, w.oracle_env(), w.cwd)
    res = {"exit": p.returncode, "stdout": p.stdout.decode("utf-8", "replace")}
    if p.returncode == 2:
        return res
    with open(out_map, encoding="utf-8") as f:
        regenerated = json.load(f)
    res.update(findings=json.loads(p.stdout.decode("utf-8"))["findings"], committed=committed, regenerated=regenerated,
               map_stale=(regenerated != committed))
    return res


def part_one(res):
    return {"oracle": {k: res["findings"][k] for k in EIGHT}, "map_stale": res["map_stale"]}


def claims_check_map_hash(body):
    """claims_check's own `hash` formula, for the hand edit that keeps a map self-consistent (06c)."""
    return sha256_bytes(json.dumps({k: v for k, v in body.items() if k != "hash"}, sort_keys=True).encode())


# ---- the oracle: pytest run by the test with the doc's argv (C-TRUTH-07 (b), (c)) ---------------------------------
def kept_words(cmd):
    """C-TRUTH-07 (a): shell words, comments dropped; words starting --basetemp, every --quiet and -q+ word dropped."""
    return [x for x in shlex.split(cmd, comments=True)
            if not (x.startswith("--basetemp") or x == "--quiet" or re.fullmatch(r"-q+", x))]


def breaking_word(words):
    """The first word that breaks C-TRUTH-07 (a)'s runner rule, or None for a pytest runner (cross-check only).
    Interpreter flags are read as Python reads them (07k to 07m, 07q): a word of letters after one `-`, where `c` ends
    the word and takes the program (the word breaks the rule, whatever letters come before it), `W` or `X` take a
    value (the rest of the word, else the next word), so no later letter of that word is a flag, and `m` takes the
    module (the rest of the word, else the next word): `-m pytest`, `-Bm pytest` and `-mpytest` all run pytest
    (§4 item 11(a)); `-` and `--` are no flags."""
    if words[0] in ("pytest", "py.test"):
        return None
    if not re.fullmatch(r"python(?:3(?:\.[0-9]+)?)?", words[0]):
        return words[0]
    i = 1
    module = None
    while i < len(words) and words[i].startswith("-") and module is None:
        word = words[i]
        if word in ("-", "--"):
            return word
        i += 1
        if word.startswith("--"):
            continue
        for j, letter in enumerate(word[1:], 1):
            if letter == "c":
                return word
            if letter in "WX":
                if j == len(word) - 1:
                    i += 1  # the value is the next word
                break
            if letter == "m":
                if word[j + 1:]:
                    module = word[j + 1:]
                elif i < len(words):
                    module = words[i]
                    i += 1
                else:
                    return "-m"
                break
    if module is None:
        return words[i] if i < len(words) else words[-1]
    return None if module == "pytest" else module


def collected_ids(stdout):
    """C-TRUTH-07 (c): collect's stdout lines matching ^\\S+::\\S, in order, unique."""
    out = []
    for line in stdout.splitlines():
        if TEST_ID.match(line) and line not in out:
            out.append(line)
    return out


def failing_ids(ids, run_stdout):
    """C-TRUTH-07 (c): each collected id f such that a run line starting `FAILED ` or `ERROR ` continues with f alone
    or with `f - ` (the longest such f), in collected order."""
    hit = set()
    for line in run_stdout.splitlines():
        for lead in ("FAILED ", "ERROR "):
            if line.startswith(lead):
                rest = line[len(lead):]
                cands = [f for f in ids if rest == f or rest.startswith(f + " - ")]
                if cands:
                    hit.add(max(cands, key=len))
    return [f for f in ids if f in hit]


def oracle_copy(w):
    """A copy the test makes for its own pytest runs (every file of these worlds is one a correct copy holds); R itself
    is never run in, so the TG half sees R as the row built it."""
    dest = os.path.join(w.fresh("oracle-copy"), "G")
    shutil.copytree(w.R, dest, symlinks=True,
                    ignore=lambda d, names: [n for n in names if d == w.R and n in (".git", ".truth")])
    return dest


def measure(w, cmd, root, first=()):
    """Steps 3 and 4 of R-TRUTH-05 run by the test with the doc's argv in `root`, parsed by C-TRUTH-07 (c); `first`
    folders go first on PATH, as they do for TG."""
    words = kept_words(cmd)
    env = w.oracle_env()
    env["PATH"] = os.pathsep.join([*first, env["PATH"]])
    col = subprocess.run(words + ["--rootdir", root, "--collect-only", "-q", "-p", "no:cacheprovider"], cwd=root,
                         env=env, capture_output=True, timeout=TOOL_TIMEOUT)
    run = subprocess.run(words + ["--rootdir", root, "--tb=no", "-rfE", "-q", "-p", "no:cacheprovider"], cwd=root,
                         env=env, capture_output=True, timeout=TOOL_TIMEOUT)
    ids = collected_ids(col.stdout.decode("utf-8", "replace"))
    run_out = run.stdout.decode("utf-8", "replace")
    return {"collect_exit": col.returncode, "run_exit": run.returncode, "ids": ids, "failing": failing_ids(ids, run_out),
            "run_stdout": run_out}


# ---- C-TRUTH-09's words made executable, to cross-check the fixture's expected findings (never compared with TG) ---
def function_docstrings(path):
    """{name: docstring} of the test functions a file defines, methods as `Class::name` (parsed, never imported)."""
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read())
    out = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out[node.name] = ast.get_docstring(node) or ""
        elif isinstance(node, ast.ClassDef):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    out[node.name + "::" + sub.name] = ast.get_docstring(sub) or ""
    return out


def cites(f, c, root):
    file_part, after = f.split("::", 1)
    rx = "(?<![A-Za-z0-9])" + "[-_]".join(re.escape(p) for p in c.split("-")) + "(?![A-Za-z0-9])"
    if re.search(rx, after, re.I):
        return True
    doc = function_docstrings(os.path.join(root, file_part)).get(re.sub(r"\[.*\]$", "", after), "")
    return re.search("@claim " + re.escape(c) + "(?![A-Za-z0-9])", doc) is not None


def predicate_part_two(ids, failing, map_obj, root):
    claims = sorted(map_obj["claims"])
    red = {c for c in claims
           if any(cites(f, c, root) and f.split("::", 1)[0] in map_obj["claims"][c]["tests"] for f in failing)}
    unattributed = [c for c in claims if not any(cites(f, c, root) for f in ids)]
    no_red = [c for c in claims if c not in red and c not in unattributed]
    mapped = {t for c in claims for t in map_obj["claims"][c]["tests"]}
    unmapped = sorted({f.split("::", 1)[0] for f in ids} - mapped)
    out = {"unattributed_claims": unattributed, "no_red_test": no_red, "unmapped_test_files": unmapped}
    return {k: v for k, v in out.items() if v}


# ---- the judges: one per kind of row, the same code on doc-conforming, known-bad and real answers ----------------
def answer_of(obs, sub):
    raw = obs["stdout"]
    try:
        a = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        a = None
    assert isinstance(a, dict), (f"TG {sub}: no answer (process exit {obs['exit']}, stdout {raw[:300]!r}, "
                                 f"stderr {obs.get('stderr', b'')[-300:]!r})")
    return a


def contract(obs, sub):
    """Claims 0.1: the answer exists; phase = the subcommand; ok = (exit = 0); the process exit = exit in {0, 1, 2};
    exit 2 iff `error` is a token then `: `."""
    a = answer_of(obs, sub)
    for k in ("ok", "exit", "phase"):
        assert k in a, (f"TG {sub}: the answer lacks {k!r}", a)
    e = a["exit"]
    assert type(e) is int and e in (0, 1, 2), (f"TG {sub}: exit", e)
    assert obs["exit"] == e, (f"TG {sub}: the process exit differs from the answer's exit", obs["exit"], e)
    assert a["ok"] is (e == 0), (f"TG {sub}: ok must be (exit = 0)", a["ok"], e)
    assert a["phase"] == sub, (f"TG {sub}: phase", a["phase"])
    err = a.get("error")  # optional unless exit 2
    assert (isinstance(err, str) and ERROR_TOKEN.match(err) is not None) == (e == 2), (f"TG {sub}: exit 2 iff error", e, err)
    return a


def judge_refusal(a, exp, sub):
    assert a["exit"] == 2, (f"TG {sub}: expected a refusal", a)
    assert a["error"].startswith(exp["prefix"]), (f"TG {sub}: error token", a["error"], exp["prefix"])
    word = exp.get("word")
    if word is not None:  # the doc's rows give the whole error: `unsupported_runner: node`
        assert a["error"] == exp["prefix"] + word, (f"TG {sub}: the first word breaking the rule", a["error"], word)


def judge_claim(obs, exp):
    a = contract(obs, "claim")
    assert a["exit"] == exp["exit"], ("TG claim: exit", a["exit"], exp["exit"], a)
    if exp["exit"] == 2:
        judge_refusal(a, exp, "claim")
        return
    # R-TRUTH-03: stdout holds `findings` at exit 0 as at exit 1, the four keys each as claims_check printed it (all
    # empty at exit 0), plus spec_drift when non-empty, nothing else: a pass that prints no findings is no pass
    assert isinstance(a.get("findings"), dict), (f"TG claim: exit {exp['exit']} needs a findings object", a)
    f = a["findings"]
    want = {k: exp["oracle"][k] for k in FOUR}
    if exp.get("spec_drift"):
        want["spec_drift"] = exp["spec_drift"]
    assert set(f) == set(want), ("TG claim: findings hold the four keys, plus spec_drift when non-empty, nothing else",
                                 sorted(f), sorted(want))
    for k, v in want.items():
        assert f[k] == v, ("TG claim: a finding not as claims_check printed it", k, f[k], v)
    for k, v in exp.get("equals", {}).items():
        assert f[k] == v, ("TG claim: the doc's value", k, f[k], v)
    for k, item in exp.get("has_items", ()):
        assert item in f[k], ("TG claim: the doc names this item", k, item, f[k])


def nonempty(findings):
    return {k: v for k, v in findings.items() if v not in (None, False, "", [], {})}


def judge_test(obs, exp):
    sub = exp.get("sub", "test")
    a = contract(obs, sub)
    if "exit" in exp:
        assert a["exit"] == exp["exit"], (f"TG {sub}: exit", a["exit"], exp["exit"], a.get("findings"), a.get("error"))
    if exp.get("prefix"):
        judge_refusal(a, exp, sub)
        return
    if a["exit"] == 1:
        assert isinstance(a.get("findings"), dict), (f"TG {sub}: exit 1 needs a findings object", a)
    f = a.get("findings", {})  # exit 0 may carry no findings object: none is the same as an empty one
    assert isinstance(f, dict), (f"TG {sub}: findings", f)
    ne = nonempty(f)
    expected_keys = set()
    po = exp.get("part_one")
    if po is not None:
        for k in EIGHT:
            if po["oracle"][k]:
                assert k in ne and ne[k] == po["oracle"][k], (f"TG {sub}: part one, as claims_check prints it", k,
                                                              ne.get(k), po["oracle"][k])
                expected_keys.add(k)
            else:
                assert k not in ne, (f"TG {sub}: part one has no such finding", k, ne[k])
        if po["map_stale"]:
            assert "map_stale" in ne, (f"TG {sub}: the committed map differs from the regenerated one", sorted(ne))
            expected_keys.add("map_stale")
        else:
            assert "map_stale" not in ne, (f"TG {sub}: the committed map equals the regenerated one as parsed JSON", ne)
    for k, v in exp.get("has", {}).items():
        assert k in ne, (f"TG {sub}: missing finding", k, sorted(ne))
        if v is not True:
            assert ne[k] == v, (f"TG {sub}: finding value", k, ne[k], v)
        expected_keys.add(k)
    for k, v in exp.get("equals", {}).items():
        assert ne.get(k) == v, (f"TG {sub}: the doc's value", k, ne.get(k), v)
    for k, item in exp.get("has_items", ()):
        assert k in ne and item in ne[k], (f"TG {sub}: the doc names this item", k, item, ne.get(k))
    if exp.get("only"):
        assert set(ne) == expected_keys, (f"TG {sub}: these are the row's only findings", sorted(ne), sorted(expected_keys))
    if exp.get("probes"):
        assert "failing" in a and isinstance(a["failing"], list), (f"TG {sub}: the failing ids", a)
        bad = [x for x in a["failing"] if isinstance(x, str) and x.startswith(PROBE + "::")]
        assert not bad, (f"TG {sub}: probes that fail in the copy name its faults", bad)
    if "counts" in exp:
        assert a.get("counts") == exp["counts"], (f"TG {sub}: counts", a.get("counts"), exp["counts"])
    if "failing" in exp:
        assert "failing" in a and a["failing"] == exp["failing"], (f"TG {sub}: the failing ids", a.get("failing"),
                                                                   exp["failing"])
    if "collected" in exp:
        holders = [k for k in a if k != "failing" and a[k] == exp["collected"]]
        assert holders, (f"TG {sub}: no key holds the collected ids", exp["collected"][:3], sorted(a))
    if exp.get("order"):
        keys = list(a)
        assert "findings" in a and "counts" in a, (f"TG {sub}: findings and counts", keys)
        for i, k in enumerate(keys):
            v = a[k]
            if isinstance(v, list) and any(isinstance(x, str) and TEST_ID.match(x) for x in v):
                assert keys.index("findings") < i and keys.index("counts") < i, (f"TG {sub}: findings and counts "
                                                                                 "precede every list of test ids", keys)
    if exp.get("shim"):
        judge_shim(obs["shim"], exp["shim"])
    if exp.get("calls"):
        judge_calls(obs.get("calls"), exp["calls"])
    if exp.get("snap"):
        assert obs["snap_before"] == obs["snap_after"], (f"TG {sub}: R's snapshot changed", obs["snap_before"],
                                                         obs["snap_after"])
    if exp.get("status"):
        assert obs["status_before"] == obs["status_after"], (f"TG {sub}: git status changed", obs["status_before"],
                                                             obs["status_after"])


SHIM_TAILS = (["--collect-only", "-q", "-p", "no:cacheprovider"], ["--tb=no", "-rfE", "-q", "-p", "no:cacheprovider"])


def judge_shim(lines, exp):
    """C-TRUTH-07 (b) through the pytest shim's log: two lines, argv exactly the kept words + `--rootdir C` + the
    step's flags, C = the logged cwd != R, the same C for both, PYTHONDONTWRITEBYTECODE `1` on the collect."""
    assert len(lines) == 2, ("pytest runs: exactly a collect and a run", lines)
    roots = []
    words = exp["words"]
    for line, tail in zip(lines, SHIM_TAILS):
        argv = line["argv"]
        n = len(words)
        assert len(argv) == n + 2 + len(tail), ("argv", argv)
        c = argv[n + 1]
        assert argv == words + ["--rootdir", c] + tail, ("argv", argv, words + ["--rootdir", "<C>"] + tail)
        real = os.path.realpath(os.path.join(line["cwd"], c))
        assert real == os.path.realpath(line["cwd"]), ("--rootdir = the cwd", c, line["cwd"])
        assert real != os.path.realpath(exp["R"]), ("the copy root is not R", c)
        roots.append(real)
    assert roots[0] == roots[1], ("one copy for both calls", roots)
    assert lines[0]["PYTHONDONTWRITEBYTECODE"] == "1", ("collect runs with PYTHONDONTWRITEBYTECODE=1", lines[0])


CALL_FLAGS = ("--root", "--claims", "--tests", "--fixtures", "--id-pattern", "--map-out")


def flag_pairs(argv):
    """argv as argparse reads it for this tool: each flag with its one value, `--flag value` or `--flag=value`."""
    pairs, i = [], 0
    while i < len(argv):
        tok = argv[i]
        if tok.startswith("--") and "=" in tok:
            pairs.append(tuple(tok.split("=", 1)))
            i += 1
        else:
            assert i + 1 < len(argv), ("a flag without its value", argv)
            pairs.append((tok, argv[i + 1]))
            i += 2
    return pairs


def judge_calls(calls, exp):
    """C-TRUTH-06 (06m) through the spy claims_check's log: ONE run, whose flags are `--root R`, `--claims <abs C>`, a
    `--tests <abs file>` per map-named test file in sorted order, `--fixtures <abs F>`, `[--id-pattern RX]` and
    `--map-out` into a scratch folder under the temp folder T, and no other flag."""
    assert isinstance(calls, list) and len(calls) == 1, ("claims_check runs: exactly one", calls)
    pairs = flag_pairs(calls[0]["argv"])
    flags = [k for k, _ in pairs]
    assert set(flags) <= set(CALL_FLAGS), ("no flag beyond the doc's list", flags)

    def values(flag):
        return [v for k, v in pairs if k == flag]

    for flag, want in (("--root", exp["R"]), ("--claims", exp["C"]), ("--fixtures", exp["F"])):
        assert values(flag) == [want], (f"claims_check {flag}", values(flag), want)
    want_tests = [os.path.join(exp["R"], *t.split("/")) for t in exp["tests"]]
    assert values("--tests") == want_tests, ("one --tests <abs file> per map-named file, sorted", values("--tests"), want_tests)
    assert values("--id-pattern") == ([exp["pattern"]] if exp.get("pattern") else []), ("--id-pattern", values("--id-pattern"))
    out = values("--map-out")
    assert len(out) == 1 and os.path.isabs(out[0]), ("--map-out <abs scratch>/map.json", out)
    scratch = os.path.realpath(os.path.dirname(out[0]))
    assert scratch.startswith(os.path.realpath(exp["T"]) + os.sep), ("the scratch folder lies under the temp folder", out, exp["T"])


# ---- doc-conforming answers and the known-bad ones (B_f) of the fixtures ------------------------------------------
def good_claim(exp):
    e = exp["exit"]
    a = {"ok": e == 0, "exit": e, "phase": "claim"}
    if e in (0, 1):  # findings at both: the four keys as claims_check printed them (empty at exit 0), spec_drift if any
        a["findings"] = {k: exp["oracle"][k] for k in FOUR}
        if exp.get("spec_drift"):
            a["findings"]["spec_drift"] = exp["spec_drift"]
    if e == 2:
        a["error"] = exp["prefix"] + "a doc-conforming detail"
    return {"exit": e, "answer": a}


def good_test(exp, extras=None):
    """A doc-conforming answer; `sample_exit` stands in where the row leaves the exit open (the judge reads no exit)."""
    sub = exp.get("sub", "test")
    e = exp["exit"] if "exit" in exp else exp["sample_exit"]
    a = {"ok": e == 0, "exit": e, "phase": sub}
    if e == 2:
        a["error"] = exp["prefix"] + (exp.get("word") or "a doc-conforming detail")
    else:
        f = {}
        po = exp.get("part_one")
        if po is not None:
            f.update({k: po["oracle"][k] for k in EIGHT if po["oracle"][k]})
            if po["map_stale"]:
                f["map_stale"] = True
        f.update(exp.get("has", {}))
        for k, item in exp.get("has_items", ()):
            f.setdefault(k, [item])
        a["findings"] = f
        if "counts" in exp:
            a["counts"] = dict(exp["counts"])
        if "collected" in exp:
            a["ids"] = list(exp["collected"])
        if "failing" in exp:
            a["failing"] = list(exp["failing"])
    obs = {"exit": e, "answer": a}
    obs.update(copy.deepcopy(extras or {}))
    return obs


def materialize(obs):
    obs = copy.deepcopy(obs)
    if obs.get("answer") is not None:
        obs["stdout"] = (json.dumps(obs["answer"], ensure_ascii=False, indent=2) + obs.pop("stdout_suffix", "")).encode()
    return obs


def _walk(root, path):
    parts = path.split(".")
    node = root
    for part in parts[:-1]:
        node = node[int(part)] if isinstance(node, list) else node[part]
    return node, (int(parts[-1]) if isinstance(node, list) else parts[-1])


def substituter(values):
    def subst(v):
        if isinstance(v, str):
            if v in values:
                return copy.deepcopy(values[v])
            for key, val in values.items():  # `$R/tests/test_acme.py`: a placeholder that opens a path
                if isinstance(val, str) and v.startswith(key + "/"):
                    return val + v[len(key):]
            return v
        if isinstance(v, list):
            return [subst(x) for x in v]
        if isinstance(v, dict):
            if "$ids" in v:
                start, stop = v["$ids"]
                return [values["$ids"](i) for i in range(start, stop)] + subst(v.get("then", []))
            return {k: subst(x) for k, x in v.items()}
        return v
    return subst


def apply_known_bad(good, kb, subst):
    obs = copy.deepcopy(good)
    if "raw" in kb:
        obs.pop("answer", None)
        obs["exit"] = kb["raw"]["exit"]
        obs["stdout"] = kb["raw"]["stdout"].encode("utf-8")
        return obs
    if "answer" in kb:
        obs["answer"] = subst(copy.deepcopy(kb["answer"]))
        obs["exit"] = obs["answer"]["exit"]
        return materialize(obs)
    for op in kb["patch"]:
        kind = op[0]
        if kind == "as_exit":
            obs["exit"] = obs["answer"]["exit"] = op[1]
            obs["answer"]["ok"] = op[1] == 0
            continue
        if kind == "exit_differs":
            obs["exit"] = (obs["answer"]["exit"] + 1) % 3
            continue
        if kind == "stdout_suffix":
            obs["stdout_suffix"] = op[1]
            continue
        node, key = _walk(obs, op[1])
        if kind == "set":
            node[key] = subst(op[2])
        elif kind == "del":
            del node[key]
        elif kind == "append":
            node[key].append(subst(op[2]))
        elif kind == "flip":
            node[key] = not node[key]
        elif kind == "dup":  # a second copy of a list item, right after the list (06m: a second claims_check run)
            node.append(copy.deepcopy(node[key]))
        elif kind == "first":
            value = node.pop(key)
            rest = dict(node)
            node.clear()
            node[key] = value
            node.update(rest)
        else:
            raise ValueError(f"unknown known-bad op {op!r}")
    return materialize(obs)


@functools.lru_cache(maxsize=None)
def fixture_of(cid):
    """The claim's known-bad fixture, read and checked: its rows cover the doc's, every row has its expected values,
    its known-bad answers each with a `why`, and teeth among the described faults."""
    with open(os.path.join(FIXDIR, f"{cid}.{LANE}.json"), encoding="utf-8") as f:
        fx = json.load(f)
    assert fx["claim"] == cid and fx["lane"] == LANE and fx["why"] and fx["faults"], (cid, "fixture header")
    names = [c["name"] for c in fx["cases"]]
    assert len(names) == len(set(names)), (cid, "case names repeat", names)
    assert {n.split("-")[0] for n in names} == DOC_ROWS[cid], (cid, "rows", sorted(names), sorted(DOC_ROWS[cid]))
    for kb in fx["common_known_bad"]:
        assert kb["why"] and sum(k in kb for k in ("raw", "answer", "patch")) == 1, (cid, kb)
    for c in fx["cases"]:
        assert c["doc"] and c["why"] and "expect" in c and c["today"] == "RED" and c["red_reason"], (cid, c["name"])
        assert c["teeth"] and set(c["teeth"]) <= set(fx["faults"]), (cid, c["name"], "teeth")
        assert c["known_bad"], (cid, c["name"], "a row needs its own known-bad answers")
        for kb in c["known_bad"]:
            assert kb["name"] and kb["why"] and sum(k in kb for k in ("raw", "answer", "patch")) == 1, (cid, c["name"], kb)
        if "calls" in c["expect"]:  # a row that judges the claims_check call log needs known-bad call logs
            assert any(isinstance(op[1], str) and op[1].startswith("calls") for kb in c["known_bad"]
                       for op in kb.get("patch", ()) if len(op) > 1), (
                cid, c["name"], "no known-bad answer changes the call log")
    every_tooth = {t for c in fx["cases"] for t in c["teeth"]}
    assert every_tooth == set(fx["faults"]), (cid, "faults no row kills", sorted(set(fx["faults"]) - every_tooth))
    return fx


def case_of(cid, name):
    for c in fixture_of(cid)["cases"]:
        if c["name"] == name:
            return c
    raise AssertionError(f"{cid}: the fixture has no row {name!r}")


def prove(cid, name, judge, good, exp, values=None):
    """The half that holds today: the judge says YES to the doc-conforming answer (the row can pass) and NO to every
    known-bad answer of the fixture (B_f: the row can say no)."""
    fx = fixture_of(cid)
    subst = substituter(values or {})
    try:
        judge(materialize(good), exp)
    except AssertionError as e:
        pytest.fail(f"{cid} · {name}: the judge refuses the doc-conforming answer, so the row could never pass: {e}")
    for kb in fx["common_known_bad"] + case_of(cid, name)["known_bad"]:
        bad = apply_known_bad(good, kb, subst)
        try:
            judge(bad, exp)
        except AssertionError:
            continue
        pytest.fail(f"{cid} · {name}: the known-bad answer {kb['name']!r} passes the judge ({kb['why']})")


# =================================================================================================================
# C-TRUTH-05 · the claim gate
# =================================================================================================================
def w05_clean(w):
    return {}


def w05_covers_deleted(w):
    w.replace_once(CLAIMS, "Covers: R-ACME-01\n", "")
    return {}


def w05_subfolder_spec_edited(w):
    text = w.read(CLAIMS).replace("> source: acme-spec.md ", "> source: ../acme-spec.md ")
    os.remove(w.p(CLAIMS))
    w.write("docs/specs/sub/acme-claims.md", text)
    w.write(SPEC, w.read(SPEC) + "Edited after the claims doc pinned it.\n")
    return {"claims": "docs/specs/sub/acme-claims.md"}


def w05_other_findings(w):
    """A drifted pin to ../design.md, a drifted pin to another file named like the spec, a malformed pin and a
    duplicate claim header: findings the claim gate never fails on."""
    w.write("docs/design.md", "the design, edited after its pin\n")
    w.write("docs/other/acme-spec.md", "another file with the spec's name\n")
    pins = (f"> source: ../design.md sha256:{sha256_bytes(b'the design as pinned' + bytes([10]))}\n"
            f"> source: ../other/acme-spec.md sha256:{sha256_bytes(b'as pinned' + bytes([10]))}\n"
            "> source: ../design.md sha256:not-a-digest\n")
    text = w.read(CLAIMS)
    cut = text.index("\n", text.index("> source:")) + 1
    w.write(CLAIMS, text[:cut] + pins + text[cut:] + "\n#### C-ACME-02 · b, defined again\nCovers: R-ACME-02\n\n")
    return {}


def w05_unknown_cover(w):
    w.replace_once(CLAIMS, "Covers: R-ACME-01\n", "Covers: R-ACME-01, R-ACME-9\n")
    return {}


def w05_x_ids(w):
    w.replace_once(CLAIMS, "#### C-ACME-01 · a", "#### X-ACME-01 · a")
    w.replace_once(CLAIMS, "#### C-ACME-02 · b", "#### X-ACME-02 · b")
    return {"pattern": "X-ACME-[0-9]+"}


def w05_x_ids_without(w):
    w05_x_ids(w)
    return {}


def w05_unpinned(w):
    """05i: G's claims doc without its pin line: no well-formed pin resolves to the spec, nothing else changes."""
    text = w.read(CLAIMS)
    start = text.index("> source:")
    w.write(CLAIMS, text[:start] + text[text.index("\n\n", start) + 2:])
    return {}


def w05_uncovered_alone(w):
    """05j: C-ACME-02 covers R-ACME-01 instead of R-ACME-02: the second requirement has no claim, and every claim
    has a Covers line naming a real requirement."""
    w.replace_once(CLAIMS, "Covers: R-ACME-02\n", "Covers: R-ACME-01\n")
    return {}


def w05_without_covers_alone(w):
    """05k: C-ACME-01 covers both requirements, C-ACME-02 has no Covers line: every requirement is covered."""
    w.replace_once(CLAIMS, "Covers: R-ACME-01\n", "Covers: R-ACME-01, R-ACME-02\n")
    w.replace_once(CLAIMS, "Covers: R-ACME-02\n", "")
    return {}


def alone(out, drift, key, value):
    """The row's one non-empty finding among the five (the four keys and spec_drift), with the doc's value."""
    f = out["findings"]
    assert f[key] == value, (key, f[key], value)
    assert not drift and not any(f[k] for k in FOUR if k != key), ("another finding is not empty", f, drift)


def o05_unpinned(out, drift):
    alone(out, drift, "unpinned_spec", [CLAIMS])


def o05_uncovered_alone(out, drift):
    alone(out, drift, "uncovered_requirements", ["R-ACME-02"])


def o05_without_covers_alone(out, drift):
    alone(out, drift, "claims_without_covers", {"C-ACME-02": "no_covers_line"})


def o05_clean(out, drift):
    assert not any(out["findings"][k] for k in FOUR) and not drift, (out["findings"], drift)


def o05_covers_deleted(out, drift):
    f = out["findings"]
    assert f["uncovered_requirements"] == ["R-ACME-01"] and f["claims_without_covers"] == {"C-ACME-01": "no_covers_line"}
    assert not f["unknown_covers"] and not f["unpinned_spec"] and not drift, (f, drift)


def o05_subfolder(out, drift):
    assert not any(out["findings"][k] for k in FOUR), out["findings"]
    assert [e["path"] for e in drift] == ["../acme-spec.md"] and drift[0]["problem"] == "changed", drift
    assert out["findings"]["source_drift"] == drift, ("the pin to the spec is the only drift entry", out["findings"])


def o05_other_findings(out, drift):
    f = out["findings"]
    assert not any(f[k] for k in FOUR) and not drift, (f, drift)
    assert f["duplicate_ids"] == ["C-ACME-02"] and len(f["malformed_pins"]) == 1, f
    assert sorted(e["path"] for e in f["source_drift"]) == ["../design.md", "../other/acme-spec.md"], f["source_drift"]


def o05_unknown_cover(out, drift):
    alone(out, drift, "unknown_covers", {"R-ACME-9": ["C-ACME-01"]})


def o05_x_ids_without(out, drift):
    f = out["findings"]
    assert f["uncovered_requirements"] == ["R-ACME-01", "R-ACME-02"] and out["counts"]["claims"] == 0, f


W05 = {"05a": (w05_clean, o05_clean), "05b": (w05_covers_deleted, o05_covers_deleted),
       "05c": (w05_subfolder_spec_edited, o05_subfolder), "05d": (w05_other_findings, o05_other_findings),
       "05e": (w05_unknown_cover, o05_unknown_cover), "05f": (w05_x_ids, o05_clean),
       "05f-without": (w05_x_ids_without, o05_x_ids_without), "05i": (w05_unpinned, o05_unpinned),
       "05j": (w05_uncovered_alone, o05_uncovered_alone), "05k": (w05_without_covers_alone, o05_without_covers_alone)}


@pytest.mark.parametrize("row", ["05a", "05b", "05c", "05d", "05e", "05f", "05f-without", "05i", "05j", "05k"])
def test_C_TRUTH_05_claim_gate_decides_by_the_four_spec_findings_and_spec_drift(w, row):
    """@claim C-TRUTH-05 · 05a-05f, 05i-05k: exit 0 iff the four spec findings are empty and no source_drift entry, joined
    to the claims doc's folder, names the spec; else exit 1; at both exits `findings` holds the four keys as claims_check
    prints them (run by the test; empty at exit 0) plus spec_drift when non-empty; each of the five findings decides
    alone (05c, 05e, 05i, 05j, 05k); orphans, duplicate ids, malformed pins and other pins' drift never fail it."""
    cid = "C-TRUTH-05"
    case = case_of(cid, row)
    build, oracle_facts = W05[row]
    opts = build(w)
    claims, pattern = opts.get("claims", CLAIMS), opts.get("pattern")
    code, out = cc_claim(w, claims=claims, pattern=pattern)
    assert code in (0, 1) and out is not None, ("the pinned claims_check on the row's world", code)
    drift = spec_drift_of(out, w.R, claims, SPEC)
    oracle_facts(out, drift)
    exit_by_doc = 0 if not any(out["findings"][k] for k in FOUR) and not drift else 1
    assert exit_by_doc == case["expect"]["exit"], (row, "the doc's predicate on the oracle", exit_by_doc, case["expect"])
    exp = dict(case["expect"], oracle=out["findings"], spec_drift=drift)
    prove(cid, row, judge_claim, good_claim(exp), exp)
    judge_claim(run_tg(w, claim_argv(w.R, claims=claims, pattern=pattern)), exp)


def w05_idless(w):
    w.write(SPEC, "# Acme spec\n\nNo requirement header in this spec.\n")


def w05_binary(w):
    write_bytes(w.p(SPEC), b"\x00\x01acme spec\x00" * 64)


@pytest.mark.parametrize("row", ["05g-idless", "05g-binary"])
def test_C_TRUTH_05_g_spec_the_tool_refuses_is_claims_check_failed(w, row):
    """@claim C-TRUTH-05 · 05g: a spec with no requirement id, and a binary spec: claims_check exits 2, so the claim
    gate exits 2 with `claims_check_failed:`, never a pass and never a finding."""
    cid = "C-TRUTH-05"
    exp = case_of(cid, row)["expect"]
    {"05g-idless": w05_idless, "05g-binary": w05_binary}[row](w)
    code, out = cc_claim(w)
    assert code == 2 and out is not None and out["error"].split(":", 1)[0] in ("zero_requirements", "spec_binary"), (code, out)
    prove(cid, row, judge_claim, good_claim(exp), exp)
    judge_claim(run_tg(w, claim_argv(w.R)), exp)


FAKE_TOOLS = {
    "05h-oops-exit0": 'import sys\nsys.stdout.write("oops\\n")\nsys.exit(0)\n',
    "05h-oops-exit1": 'import sys\nsys.stdout.write("oops\\n")\nsys.exit(1)\n',
    "05h-list": 'import sys\nsys.stdout.write("[]\\n")\nsys.exit(0)\n',
    "05h-three-keys": ('import json, sys\nprint(json.dumps({"ok": False, "exit": 1, "findings": {'
                       '"uncovered_requirements": [], "unknown_covers": {}, "claims_without_covers": {}}}))\n'
                       'sys.exit(1)\n'),
}


def layout_copy(w, fake_claims_check):
    """Claims 0.2's layout copy: TG's folder plus the two sibling tools at the plugin layout; claims_check replaced."""
    top = w.fresh("layout")
    scripts = mkdir(os.path.join(top, "skills", "pipeline", "scripts"))
    src = os.path.dirname(os.path.abspath(TG))
    for n in sorted(os.listdir(src)):
        full = os.path.join(src, n)
        if os.path.isfile(full) and not os.path.islink(full) and not n.startswith("test_"):
            shutil.copy2(full, os.path.join(scripts, n))
    write_file(os.path.join(top, "skills", "truth-telling", "scripts", "claims_check.py"), fake_claims_check)
    mkdir(os.path.join(top, "skills", "execute", "scripts"))
    shutil.copy2(CHECK_HANDOFF, os.path.join(top, "skills", "execute", "scripts", "check_handoff.py"))
    return os.path.join(scripts, "truth_gate.py"), os.path.join(top, "skills", "truth-telling", "scripts", "claims_check.py")


# 05l: objects whose `findings` is no object (or is absent): the four keys are missing, so nothing defaults them
FAKE_TOOLS_SHAPE = {
    "05l-empty-object": 'import sys\nsys.stdout.write("{}\\n")\nsys.exit(0)\n',
    "05l-findings-list": ('import json, sys\nprint(json.dumps({"ok": True, "exit": 0, "findings": []}))\n'
                          'sys.exit(0)\n'),
    "05l-findings-string": ('import json, sys\nprint(json.dumps({"ok": True, "exit": 0, "findings": "none"}))\n'
                            'sys.exit(0)\n'),
    "05l-findings-null": ('import json, sys\nprint(json.dumps({"ok": True, "exit": 0, "findings": None}))\n'
                          'sys.exit(0)\n'),
}


@pytest.mark.parametrize("row", sorted(FAKE_TOOLS))
def test_C_TRUTH_05_h_tool_output_that_is_no_findings_object_is_claims_check_failed(w, row):
    """@claim C-TRUTH-05 · 05h: a layout copy whose claims_check prints `oops` (exit 0 or 1), a list, or an object whose
    findings lack one of the four keys: exit 2 `claims_check_failed:`, never read as clean or as findings."""
    fake_claims_check_is_claims_check_failed(w, row, FAKE_TOOLS[row])


@pytest.mark.parametrize("row", sorted(FAKE_TOOLS_SHAPE))
def test_C_TRUTH_05_l_findings_that_is_no_object_is_claims_check_failed(w, row):
    """@claim C-TRUTH-05 · 05l: a layout copy whose claims_check prints `{}` (exit 0), or an object whose `findings` is
    a list, a string or null: exit 2 `claims_check_failed:`, never four empty keys (a clean pass that shows nothing)."""
    fake_claims_check_is_claims_check_failed(w, row, FAKE_TOOLS_SHAPE[row])


def fake_claims_check_is_claims_check_failed(w, row, source):
    cid = "C-TRUTH-05"
    exp = case_of(cid, row)["expect"]
    script, fake = layout_copy(w, source)
    p = tool(fake, ["--root", w.R], w.oracle_env(), w.cwd)
    try:
        printed = json.loads(p.stdout.decode("utf-8"))
    except ValueError:
        printed = None
    usable = isinstance(printed, dict) and isinstance(printed.get("findings"), dict) and set(FOUR) <= set(printed["findings"])
    assert not usable, ("the fake must print no usable findings object", p.stdout)
    prove(cid, row, judge_claim, good_claim(exp), exp)
    judge_claim(run_tg(w, claim_argv(w.R), script=script), exp)


def test_C_TRUTH_05_bo_this_doc_reads_0_and_a_copy_missing_one_covers_line_reads_1(w):
    """@claim C-TRUTH-05 · B_o: the truth-phases claims doc and spec, read-only, pass the claim gate; a scratch copy of
    the two missing C-TRUTH-05's own Covers line fails it, naming that claim."""
    cid = "C-TRUTH-05"
    live_claims, live_spec, pattern = "docs/specs/truth-phases-claims.md", "docs/specs/truth-phases-spec.md", "C-TRUTH-[0-9]+"
    code, out = cc_claim(w, root=PLUGIN, claims=live_claims, spec=live_spec, pattern=pattern)
    assert code in (0, 1) and out is not None, code
    drift = spec_drift_of(out, PLUGIN, live_claims, live_spec)
    o05_clean(out, drift)
    exp_live = dict(case_of(cid, "bo-live")["expect"], oracle=out["findings"], spec_drift=drift)
    prove(cid, "bo-live", judge_claim, good_claim(exp_live), exp_live)

    bo = w.fresh("bo")
    text = read_text(os.path.join(PLUGIN, live_claims))
    start = text.index("#### C-TRUTH-05 ")
    at = text.index("\nCovers:", start) + 1
    text = text[:at] + text[text.index("\n", at) + 1:]
    write_file(os.path.join(bo, live_claims), text)
    shutil.copy2(os.path.join(PLUGIN, live_spec), os.path.join(bo, live_spec))
    code, out = cc_claim(w, root=bo, claims=live_claims, spec=live_spec, pattern=pattern)
    assert code in (0, 1) and out["findings"]["claims_without_covers"].get("C-TRUTH-05") == "no_covers_line", out
    drift = spec_drift_of(out, bo, live_claims, live_spec)
    assert not drift, drift
    exp_scratch = dict(case_of(cid, "bo-scratch")["expect"], oracle=out["findings"], spec_drift=drift)
    prove(cid, "bo-scratch", judge_claim, good_claim(exp_scratch), exp_scratch)

    before = [sha256_path(os.path.join(PLUGIN, p)) for p in (live_claims, live_spec)]
    judge_claim(run_tg(w, claim_argv(PLUGIN, claims=live_claims, spec=live_spec, pattern=pattern)), exp_live)
    assert [sha256_path(os.path.join(PLUGIN, p)) for p in (live_claims, live_spec)] == before, "the live docs changed"
    judge_claim(run_tg(w, claim_argv(bo, claims=live_claims, spec=live_spec, pattern=pattern)), exp_scratch)


# =================================================================================================================
# C-TRUTH-06 · test gate part one
# =================================================================================================================
def load_map(w):
    with open(w.p(MAP), encoding="utf-8") as f:
        return json.load(f)


def save_map(w, body, indent=2):
    w.write(MAP, json.dumps(body, indent=indent, sort_keys=True) + "\n")


def w06_clean(w):
    return {}


def w06_unmapped_file(w):
    w.write("tests/test_extra.py", "def test_extra():\n    pass\n")
    return {}


def x_tests():
    return TEST_HEAD + "".join(
        f'\n\ndef test_X_ACME_0{n}_known_bad_reads_red():\n    """@claim X-ACME-0{n}"""\n'
        f'    assert _verdict("X-ACME-0{n}") == "pass"\n' for n in (1, 2))


def w06_id_pattern(w):
    w.replace_once(CLAIMS, "#### C-ACME-01 · a", "#### X-ACME-01 · a")
    w.replace_once(CLAIMS, "#### C-ACME-02 · b", "#### X-ACME-02 · b")
    w.write(TESTS, x_tests())
    for n in (1, 2):
        os.remove(w.p(f"{FIXTURES}/C-ACME-0{n}.json"))
        w.write(f"{FIXTURES}/X-ACME-0{n}.json", VERDICT_FAIL)
    p = build_map(w.R, w.env, w.cwd, pattern="X-ACME-[0-9]+")
    assert p.returncode == 0, p.stdout.decode()[-600:]
    return {"pattern": "X-ACME-[0-9]+"}


def w06_citation_removed(w):
    w.write(TESTS, TEST_HEAD + red_test("C-ACME-02"))
    return {}


def w06_emptied_hash_kept(w):
    body = load_map(w)
    body["claims"]["C-ACME-02"]["tests"] = []
    save_map(w, body)
    return {"edited": body}


def w06_dup_hash_kept(w):
    body = load_map(w)
    body["claims"]["C-ACME-01"]["tests"] = [TESTS, TESTS]
    save_map(w, body)
    return {"edited": body}


def w06_dup_hash_recomputed(w):
    body = load_map(w)
    body["claims"]["C-ACME-01"]["tests"] = [TESTS, TESTS]
    body["hash"] = claims_check_map_hash(body)
    save_map(w, body)
    return {"edited": body}


def w06_reindented(w):
    before = open(w.p(MAP), "rb").read()
    save_map(w, load_map(w), indent=1)
    assert open(w.p(MAP), "rb").read() != before
    return {}


def w06_known_bad_removed(w):
    os.remove(w.p(FIXTURES + "/C-ACME-02.json"))
    build_map(w.R, w.env, w.cwd)
    return {}


def w06_unknown_fixture(w):
    w.write(FIXTURES + "/C-ACME-07.json", VERDICT_FAIL)
    return {}


def w06_spec_edited(w):
    w.write(SPEC, w.read(SPEC) + "An edit after the claims doc pinned it.\n")
    return {}


def w06_claims_removed(w):
    os.remove(w.p(CLAIMS))
    return {}


EXTRA, BETA, ZETA = "tests/test_extra.py", "tests/test_beta.py", "tests/test_zeta.py"
CMD3 = f"python3 -m pytest -q {TESTS} {BETA} {ZETA}"
PIN_BAD = "> source: acme-notes.md sha256:not-a-real-digest"


def rebuilt(edit):
    """A row's edit, then the map built again as claims 0.2 builds it: the committed map holds what the edit made
    claims_check report, so `map_stale` stays false and only the finding itself can fail the row."""
    def world(w):
        opts = edit(w) or {}
        p = build_map(w.R, w.env, w.cwd, pattern=opts.get("pattern"))
        assert p.returncode == 1, ("the edit makes claims_check report a finding", p.stdout.decode("utf-8", "replace")[-400:])
        return opts
    return world


def w06_orphan_test(w):
    """06i: a test file that cited C-ACME-01 when the map was built and cites nothing now."""
    w.write(EXTRA, TEST_HEAD + red_test("C-ACME-01"))
    build_map(w.R, w.env, w.cwd, tests=(TESTS, EXTRA))
    assert load_map(w)["claims"]["C-ACME-01"]["tests"] == [TESTS, EXTRA], "the map names the extra file"
    w.write(EXTRA, "def test_extra():\n    pass\n")
    return {}


def w06_duplicate_header(w):
    w.write(CLAIMS, w.read(CLAIMS) + "\n#### C-ACME-02 · b again\nCovers: R-ACME-02\n\nA second section for the same id.\n")


def w06_malformed_id(w):
    w.write(TESTS, w.read(TESTS) + "\n# C-ACME-XX was meant to be a claim id\n")


def w06_malformed_pin(w):
    text = w.read(CLAIMS)
    i = text.index("> source:")
    j = text.index("\n", i) + 1
    w.write(CLAIMS, text[:j] + PIN_BAD + "\n" + text[j:])


def w06_three_files(w):
    """06m: two more mapped test files; the union of the per-claim lists in claim order (acme, zeta, beta) is not the
    sorted list (acme, beta, zeta)."""
    w.write(BETA, TEST_HEAD + red_test("C-ACME-02"))
    w.write(ZETA, TEST_HEAD + red_test("C-ACME-01"))
    p = build_map(w.R, w.env, w.cwd, tests=(TESTS, BETA, ZETA))
    assert p.returncode == 0, p.stdout.decode("utf-8", "replace")[-400:]
    claims = load_map(w)["claims"]
    in_claim_order = list(dict.fromkeys(t for c in sorted(claims) for t in claims[c]["tests"]))
    assert in_claim_order == [TESTS, ZETA, BETA] != sorted(in_claim_order), in_claim_order
    return {}


def only06(res, key, stale=False):
    """The row's one finding: `key` non-empty, the other seven of the eight empty, `map_stale` as the row says."""
    f = res["findings"]
    assert f[key] and not any(f[k] for k in EIGHT if k != key), ("the world carries exactly one finding", f)
    assert res["map_stale"] is stale, ("map_stale", res["map_stale"], stale)


def o06(row, res, opts):
    f = res["findings"]
    if row in ("06a", "06d", "06a-unmapped-file", "06a-id-pattern"):
        assert not any(f[k] for k in EIGHT) and not res["map_stale"], (f, res["map_stale"])
    elif row == "06b":
        assert f["orphan_claims"] == ["C-ACME-01"] and res["map_stale"], (f, res["map_stale"])
    elif row.startswith("06c"):
        body = opts["edited"]
        assert not any(f[k] for k in EIGHT) and res["map_stale"], (f, res["map_stale"])
        if row.endswith("hash-kept"):
            assert body["hash"] == res["regenerated"]["hash"] != claims_check_map_hash(body), "a hash compare reads it fresh"
        else:
            assert body["hash"] == claims_check_map_hash(body) != res["regenerated"]["hash"], "the edited map verifies itself"
    elif row == "06e":
        assert f["missing_known_bad"] == ["C-ACME-02"] and not res["map_stale"], (f, res["map_stale"])
    elif row == "06f":
        assert f["unknown_ids"] == {"C-ACME-07": [FIXTURES + "/C-ACME-07.json"]} and res["map_stale"], f
    elif row == "06f-rebuilt":
        assert f["unknown_ids"] == {"C-ACME-07": [FIXTURES + "/C-ACME-07.json"]}, f
        only06(res, "unknown_ids")
    elif row == "06g":
        assert [e["path"] for e in f["source_drift"]] == ["acme-spec.md"] and res["map_stale"], f
    elif row == "06g-rebuilt":
        assert [e["path"] for e in f["source_drift"]] == ["acme-spec.md"], f
        only06(res, "source_drift")
    elif row == "06i":
        assert f["orphan_tests"] == [EXTRA], f
        only06(res, "orphan_tests", stale=True)
    elif row == "06j":
        assert f["duplicate_ids"] == ["C-ACME-02"], f
        only06(res, "duplicate_ids")
    elif row == "06k":
        assert f["malformed_ids"] == {"C-ACME-XX": [TESTS]}, f
        only06(res, "malformed_ids")
    elif row == "06l":
        assert f["malformed_pins"] == [{"claims_file": CLAIMS, "line": 4, "text": PIN_BAD}], f
        only06(res, "malformed_pins")


W06 = {"06a": w06_clean, "06a-unmapped-file": w06_unmapped_file, "06a-id-pattern": w06_id_pattern,
       "06b": w06_citation_removed, "06c-emptied-hash-kept": w06_emptied_hash_kept,
       "06c-dup-hash-kept": w06_dup_hash_kept, "06c-dup-hash-recomputed": w06_dup_hash_recomputed,
       "06d": w06_reindented, "06e": w06_known_bad_removed, "06f": w06_unknown_fixture, "06g": w06_spec_edited,
       "06f-rebuilt": rebuilt(w06_unknown_fixture), "06g-rebuilt": rebuilt(w06_spec_edited), "06i": w06_orphan_test,
       "06j": rebuilt(w06_duplicate_header), "06k": rebuilt(w06_malformed_id), "06l": rebuilt(w06_malformed_pin)}


@pytest.mark.parametrize("row", sorted(W06))
def test_C_TRUTH_06_test_gate_part_one_reports_claims_check_findings_and_a_stale_map(w, row):
    """@claim C-TRUTH-06 · 06a-06g, 06i-06l: each non-empty one of the eight claims_check findings equals what the
    doc's command (run by the test) prints; map_stale iff the regenerated map differs from the committed one as parsed
    JSON; part two still runs (06e: counts and both id lists present); exit 0 iff neither part has a finding; the rows
    that rebuild the map (06f, 06g again, 06j-06l) leave one finding to fail the row, and 06i reads stale with it."""
    cid = "C-TRUTH-06"
    case = case_of(cid, row)
    opts = W06[row](w)
    pattern = opts.get("pattern")
    res = cc_test(w, pattern=pattern)
    assert res["exit"] in (0, 1), ("the pinned claims_check on the row's world", res)
    o06(row, res, opts)
    if row == "06a-unmapped-file":
        p = tool(CLAIMS_CHECK, ["--root", w.R, "--claims", w.p(CLAIMS), "--tests", w.p("tests"), "--fixtures",
                                w.p(FIXTURES)], w.oracle_env(), w.cwd)
        assert json.loads(p.stdout.decode("utf-8"))["findings"]["orphan_tests"] == ["tests/test_extra.py"], \
            "a scan of the tests folder would report the unmapped file: the world is bad for that fault"
    exp = dict(case["expect"], part_one=part_one(res))
    if "counts" in exp:
        m = measure(w, CMD, oracle_copy(w))
        assert m["ids"] == exp["collected"] and m["failing"] == exp["failing"], ("measured by the test", m["ids"], m["failing"])
        assert exp["counts"] == {"collected": len(m["ids"]), "failing": len(m["failing"])}, exp["counts"]
    prove(cid, row, judge_test, good_test(exp), exp)
    judge_test(run_tg(w, tg_test_argv(w, CMD, pattern=pattern)), exp)


def test_C_TRUTH_06_h_claims_doc_missing_is_claims_check_failed(w):
    """@claim C-TRUTH-06 · 06h: G minus the claims doc, no --input: claims_check exits 2, so the test gate exits 2 with
    `claims_check_failed:`."""
    cid = "C-TRUTH-06"
    exp = case_of(cid, "06h")["expect"]
    w06_claims_removed(w)
    res = cc_test(w)
    assert res["exit"] == 2 and "claims file missing" in res["stdout"], res
    prove(cid, "06h", judge_test, good_test(exp), exp)
    judge_test(run_tg(w, tg_test_argv(w, CMD)), exp)


SPY_CLAIMS_CHECK = '''import json
import os
import subprocess
import sys

LOG = %r
REAL = %r
with open(LOG, "a", encoding="utf-8") as f:
    f.write(json.dumps({"argv": sys.argv[1:], "cwd": os.getcwd()}) + "\\n")
p = subprocess.run([sys.executable, REAL] + sys.argv[1:], capture_output=True)
sys.stdout.buffer.write(p.stdout)
sys.stderr.buffer.write(p.stderr)
sys.exit(p.returncode)
'''


def test_C_TRUTH_06_m_one_claims_check_run_with_the_map_named_files_sorted_and_a_map_out_under_t(w):
    """@claim C-TRUTH-06 · 06m: `tests/test_beta.py` and `tests/test_zeta.py` mapped beside `test_acme.py`, a layout
    copy whose claims_check logs its argv and then runs the real one: ONE run, `--root R`, `--claims <abs C>`, a
    `--tests <abs file>` per mapped file in sorted order, `--fixtures <abs F>`, a `--map-out` file under T, no flag
    beyond those, exit 0, `counts` over the three files."""
    cid = "C-TRUTH-06"
    exp = dict(case_of(cid, "06m")["expect"])
    w06_three_files(w)
    log = os.path.join(w.fresh("spy"), "claims-check-calls.jsonl")
    script, fake = layout_copy(w, SPY_CLAIMS_CHECK % (log, CLAIMS_CHECK))
    res = cc_test(w)
    assert res["exit"] == 0 and not res["map_stale"] and not any(res["findings"][k] for k in EIGHT), res
    m = measure(w, CMD3, oracle_copy(w))
    assert m["ids"] == exp["collected"] and m["failing"] == exp["failing"], ("measured by the test", m["ids"], m["failing"])
    assert exp["counts"] == {"collected": len(m["ids"]), "failing": len(m["failing"])}, exp["counts"]
    files = sorted({i.split("::", 1)[0] for i in m["ids"]})
    assert files == exp["calls"]["tests"] == [TESTS, BETA, ZETA], files
    scratch_map = os.path.join(w.T, "tmp-doc-conforming", "map.json")
    argv = ["--root", w.R, "--claims", w.p(CLAIMS)]
    for n in files:
        argv += ["--tests", w.p(n)]
    argv += ["--fixtures", w.p(FIXTURES), "--map-out", scratch_map]
    assert len(argv) == 14, "the known-bad call logs of the fixture address this argv by index"
    exp["calls"] = dict(exp["calls"], R=w.R, C=w.p(CLAIMS), F=w.p(FIXTURES), T=w.T)
    exp["part_one"] = part_one(res)
    values = {"$R": w.R, "$T": w.T, "$C": w.p(CLAIMS), "$F": w.p(FIXTURES), "$M": scratch_map}
    prove(cid, "06m", judge_test, good_test(exp, {"calls": [{"argv": argv, "cwd": w.R}]}), exp, values)
    obs = run_tg(w, tg_test_argv(w, CMD3), script=script)
    obs["calls"] = read_log(log)
    judge_test(obs, exp)


# =================================================================================================================
# C-TRUTH-07 · the runner rule, the exact pytest calls, measured ids, the cut
# =================================================================================================================
@pytest.mark.parametrize("row", ["07a-node", "07a-c-flag", "07a-unittest", "07a-script", "07a-bash", "07a-handoff-node",
                                 "07a-handoff-c-flag", "07a-handoff-unittest", "07a-handoff-script",
                                 "07a-handoff-bash"])
def test_C_TRUTH_07_a_unsupported_runner_names_the_first_word_breaking_the_rule(w, row):
    """@claim C-TRUTH-07 · 07a: `node x.js`, `python3 -c pass`, `python3 -m unittest`, `python3 tests/test_acme.py` and
    `bash -c pytest` each exit 2 `unsupported_runner: <the first word breaking the rule>`, through test and through
    handoff (R-TRUTH-08 runs the same steps: the exit 2 stands, whatever else the handoff holds)."""
    refused_with_the_word(w, row)


def refused_with_the_word(w, row):
    cid = "C-TRUTH-07"
    exp = dict(case_of(cid, row)["expect"])
    assert breaking_word(kept_words(exp["cmd"])) == exp["word"], ("the doc's rule names this word", exp)
    prove(cid, row, judge_test, good_test(exp), exp)
    argv = handoff_argv(w, exp["cmd"]) if exp.get("sub") == "handoff" else tg_test_argv(w, exp["cmd"])
    judge_test(run_tg(w, argv), exp)


K_ROWS = ["07k-cpass", "07k-Bc", "07k-qc"]
M_ROWS = ["07m-dash", "07m-dashdash"]


@pytest.mark.parametrize("row", K_ROWS + [r.replace("-", "-handoff-", 1) for r in K_ROWS])
def test_C_TRUTH_07_k_a_c_inside_a_bundled_flag_word_is_unsupported_runner(w, row):
    """@claim C-TRUTH-07 · 07k: `python3 -cpass -m pytest -q tests/test_acme.py`, `python3 -Bc pass -m pytest …` and
    `python3 -qc pass -m pytest …` each exit 2 `unsupported_runner: <that flag word>` (`-cpass`, `-Bc`, `-qc`): Python
    reads a `-c` inside a bundled word as `-c`, and a `-c` program can print made-up ids and FAILED lines, so a rule
    that refuses the exact word `-c` alone, or a word starting `-c` alone, runs it. Through test and through handoff."""
    refused_with_the_word(w, row)


@pytest.mark.parametrize("row", M_ROWS + [r.replace("-", "-handoff-", 1) for r in M_ROWS])
def test_C_TRUTH_07_m_a_bare_dash_or_double_dash_is_unsupported_runner(w, row):
    """@claim C-TRUTH-07 · 07m: `python3 - -m pytest -q tests/test_acme.py` exits 2 `unsupported_runner: -` and
    `python3 -- -m pytest …` exits 2 `unsupported_runner: --`: neither word is an interpreter flag (a bare `-` reads
    the program from stdin), so the runner rule never passes it on. Through test and through handoff."""
    refused_with_the_word(w, row)


@pytest.mark.parametrize("row", ["07a-python2", "07a-pythonw", "07a-python3-intel64", "07a-python3.11.2",
                                 "07a-handoff-python2", "07a-handoff-pythonw", "07a-handoff-python3-intel64",
                                 "07a-handoff-python3.11.2"])
def test_C_TRUTH_07_a_a_word_that_merely_starts_python_is_no_runner(w, row):
    """@claim C-TRUTH-07 · 07a, the look-alikes: `python2`, `pythonw`, `python3-intel64` and `python3.11.2` (N must be
    digits alone) each followed by `-m pytest -q tests/test_acme.py` exit 2 `unsupported_runner: <that word>`, through
    test and through handoff: the runner words are exactly `pytest`, `py.test`, `python`, `python3` and `python3.N`,
    so a rule that tests the prefix `python` alone runs the word (or crashes) in place of the refusal."""
    cid = "C-TRUTH-07"
    exp = dict(case_of(cid, row)["expect"])
    assert breaking_word(kept_words(exp["cmd"])) == exp["word"] == shlex.split(exp["cmd"])[0], (
        "the doc's rule names the look-alike itself", exp)
    prove(cid, row, judge_test, good_test(exp), exp)
    argv = handoff_argv(w, exp["cmd"]) if exp.get("sub") == "handoff" else tg_test_argv(w, exp["cmd"])
    judge_test(run_tg(w, argv), exp)


def accepted_runners(w):
    """A folder put first on PATH, for TG and for the test's own runs, holding `py.test` and `python3.99`, each running
    the test's interpreter, so every runner form the rule accepts runs on any machine (`python` and `python3` come
    from base_env)."""
    d = w.fresh("runners")
    write_file(os.path.join(d, "py.test"), "#!/bin/sh\nexec %s -m pytest \"$@\"\n" % shlex.quote(PY), mode=0o755)
    write_file(os.path.join(d, "python3.99"), "#!/bin/sh\nexec %s \"$@\"\n" % shlex.quote(PY), mode=0o755)
    return d


@pytest.mark.parametrize("row", ["07a-accepts-py.test", "07a-accepts-python", "07a-accepts-python3.N",
                                 "07a-accepts-flags", "07a-handoff-accepts-py.test", "07a-handoff-accepts-python",
                                 "07a-handoff-accepts-python3.N", "07a-handoff-accepts-flags"])
def test_C_TRUTH_07_a_every_runner_the_rule_accepts_runs(w, row):
    """@claim C-TRUTH-07 · 07a, the accepting side: `py.test`, `python -m pytest`, `python3.N -m pytest` and
    interpreter flags other than -c before `-m pytest` pass the rule, so G reads as in 06a: exit 0, both ids collected
    and failing. A rule narrower than the doc's reads red here. Through handoff the same runs measure G's two ids and
    the handoff holds another command, so `test_command_mismatch` is the row's only finding (no `ids_differ`)."""
    accepted_and_run(w, row)


L_ROWS = ["07l-accepts-Wonce", "07l-accepts-Xtracemalloc", "07l-accepts-W-once", "07l-accepts-X-dev"]


@pytest.mark.parametrize("row", L_ROWS + [r.replace("-", "-handoff-", 1) for r in L_ROWS])
def test_C_TRUTH_07_l_a_value_of_dash_W_or_dash_X_is_no_c_flag(w, row):
    """@claim C-TRUTH-07 · 07l: `python3 -Wonce -m pytest -q tests/test_acme.py`, `-Xtracemalloc`, `-W once` and
    `-X dev` before `-m pytest` pass the rule (a `-W` or `-X` takes a value, the rest of its word or the next word, so
    a `c` inside the value is no `-c`): G reads as in 06a, exit 0, both ids collected and failing. A rule that reads a
    `c` in the value as `-c`, or the value word as the module, refuses a runner the doc names. Through test and
    through handoff (`test_command_mismatch` the only finding)."""
    accepted_and_run(w, row)


Q_ROWS = ["07q-accepts-Bm", "07q-accepts-mpytest"]


@pytest.mark.parametrize("row", Q_ROWS + [r.replace("-", "-handoff-", 1) for r in Q_ROWS])
def test_C_TRUTH_07_q_a_bundled_dash_m_pytest_passes_the_runner_rule(w, row):
    """@claim C-TRUTH-07 · 07q (§4 item 11(a)): `python3 -Bm pytest -q tests/test_acme.py` and
    `python3 -mpytest -q tests/test_acme.py` pass the rule, as `-m pytest` does (Python reads a bundled `m` as `-m`,
    its module the rest of the word or the next word): the test gate goes on to measure, G reads as in 06a, exit 0,
    both ids collected and failing, never `unsupported_runner`. A rule that refuses a flag word holding `m` after its
    first letter reads red here; 07k's `c` bundles stay refused. Through test and through handoff
    (`test_command_mismatch` the only finding)."""
    accepted_and_run(w, row)


def accepted_and_run(w, row):
    cid = "C-TRUTH-07"
    exp = dict(case_of(cid, row)["expect"])
    assert breaking_word(kept_words(exp["cmd"])) is None, ("the doc's rule accepts this runner", exp["cmd"])
    first = (accepted_runners(w),)
    m = measure(w, exp["cmd"], oracle_copy(w), first=first)
    assert m["collect_exit"] == 0 and m["ids"] == [ID1, ID2] == m["failing"] and m["run_exit"] == 1, (
        "the form runs G's two failing tests", m)
    if exp.get("sub") == "handoff":
        assert exp["cmd"].strip() != CMD, ("G's handoff holds another command, so the mismatch is a finding", exp["cmd"])
    prove(cid, row, judge_test, good_test(exp), exp)
    argv = handoff_argv(w, exp["cmd"]) if exp.get("sub") == "handoff" else tg_test_argv(w, exp["cmd"])
    judge_test(run_tg(w, argv, first=first), exp)


SHIM_PY = '''import json
import os
import sys

with open({log!r}, "a", encoding="utf-8") as f:
    f.write(json.dumps({{"argv": sys.argv[1:], "cwd": os.getcwd(),
                        "PYTHONDONTWRITEBYTECODE": os.environ.get("PYTHONDONTWRITEBYTECODE")}}) + "\\n")
os.execv({py!r}, [{py!r}, "-m", "pytest"] + sys.argv[1:])
'''


def pytest_shim(w):
    """Claims 0.2's pytest shim: an executable `pytest` first on PATH that logs {argv, cwd, PYTHONDONTWRITEBYTECODE}
    as one JSON line, then runs the test's sys.executable -m pytest <argv>."""
    d = w.fresh("shim")
    log = os.path.join(d, "pytest-calls.jsonl")
    script = os.path.join(d, "pytest_shim.py")
    write_file(script, SHIM_PY.format(log=log, py=PY))
    write_file(os.path.join(d, "pytest"), "#!/bin/sh\nexec %s %s \"$@\"\n" % (shlex.quote(PY), shlex.quote(script)),
               mode=0o755)
    return d, log


def read_log(log):
    if not os.path.exists(log):
        return []
    with open(log, encoding="utf-8") as f:
        return [json.loads(x) for x in f.read().splitlines() if x.strip()]


@pytest.mark.parametrize("row", ["07b-test", "07b-handoff"])
def test_C_TRUTH_07_b_exact_collect_and_run_calls_in_the_copy(w, row):
    """@claim C-TRUTH-07 · 07b: `pytest -q -qq --quiet --basetemp=/x tests/test_acme.py # note` through the pytest
    shim: two calls, argv exactly the kept words + `--rootdir C` + the step's flags, C = the logged cwd != R,
    PYTHONDONTWRITEBYTECODE `1` on the collect; the same through handoff."""
    cid = "C-TRUTH-07"
    exp = dict(case_of(cid, row)["expect"])
    assert kept_words(exp["cmd"]) == ["pytest"] + exp["words"], kept_words(exp["cmd"])
    shim_dir, log = pytest_shim(w)
    probe_root = oracle_copy(w)
    env = w.oracle_env()
    env["PATH"] = os.pathsep.join([shim_dir, env["PATH"]])
    p = subprocess.run(["pytest", TESTS, "--rootdir", probe_root, "--collect-only", "-q", "-p", "no:cacheprovider"],
                       cwd=probe_root, env=env, capture_output=True, timeout=TOOL_TIMEOUT)
    assert collected_ids(p.stdout.decode("utf-8", "replace")) == [ID1, ID2], ("the shim runs pytest", p.stdout[-400:])
    assert [x["argv"][:2] for x in read_log(log)] == [[TESTS, "--rootdir"]], "the shim logs each call"
    os.remove(log)
    copy_root = os.path.join(w.T, "copy-root")
    exp["shim"] = {"R": w.R, "words": exp["words"]}
    lines = [{"argv": exp["words"] + ["--rootdir", copy_root] + tail, "cwd": copy_root,
              "PYTHONDONTWRITEBYTECODE": "1" if i == 0 else None} for i, tail in enumerate(SHIM_TAILS)]
    prove(cid, row, judge_test, good_test(exp, {"shim": lines}), exp, {"$R": w.R, "$C": copy_root, "$T": w.T})
    argv = handoff_argv(w, exp["cmd"]) if exp.get("sub") == "handoff" else tg_test_argv(w, exp["cmd"])
    obs = run_tg(w, argv, first=(shim_dir,))
    obs["shim"] = read_log(log)
    judge_test(obs, exp)


X_TEST = '''

def test_x():
    pass


def test_x_long():
    assert 1 == 2, "the long one fails"
'''
# 07n..07p: the same ids as 07c and 07h, but the long one ERRORs in its fixture instead of failing (pytest -rfE prints
# `ERROR <id> - RuntimeError: boom`, and a bare `ERROR <id>` when the id leaves no room for the message at width 80)
BOOM_FIXTURE = '''import pytest


@pytest.fixture
def boom():
    raise RuntimeError("boom")
'''
X_ERR_TEST = BOOM_FIXTURE + '''

def test_x():
    pass


def test_x_long(boom):
    pass
'''
LONG_NAME = "test_a_name_long_enough_that_pytest_has_no_room_left_for_the_message"
BARE_ERR_TEST = BOOM_FIXTURE + '''

def %s():
    pass


def %s_b(boom):
    pass
''' % (LONG_NAME, LONG_NAME)
BARE_PASSING = "tests/test_l.py::" + LONG_NAME
BARE_FAILING = BARE_PASSING + "_b"
# the failing id holds ` - `, as 07h does; the parametrized fixture raises for that param only
DASH_ERR_TEST = '''import pytest


@pytest.fixture(params=[pytest.param(1, id="a"), pytest.param(0, id="a] - [b")])
def v(request):
    if not request.param:
        raise RuntimeError("boom")
    return request.param


def test_p(v):
    pass
'''
BROKEN_TEST = "def test_broken(:\n    pass\n"
EMPTY_TEST = "VALUE = 1\n"
INTERRUPT_CONFTEST = "def pytest_runtest_setup(item):\n    raise KeyboardInterrupt\n"
# pytest's own way to set an exit status (`session.exitstatus` in `pytest_sessionfinish`): the collect-only call exits 3
# with every id printed (07i), or the run exits 3 with every FAILED line printed (07j); the other call is untouched
COLLECT_EXIT_CONFTEST = ("def pytest_sessionfinish(session, exitstatus):\n"
                         "    if session.config.getoption(\"collectonly\"):\n        session.exitstatus = 3\n")
RUN_EXIT_CONFTEST = ("def pytest_sessionfinish(session, exitstatus):\n"
                     "    if not session.config.getoption(\"collectonly\"):\n        session.exitstatus = 3\n")
MANY_TEST = '''import pytest


@pytest.mark.parametrize("i", range(120), ids=lambda i: "%03d" % i)
def test_many(i):
    assert False
'''
# two ids that a single FAILED line continues with: `test_p[a]` (passing) and `test_p[a] - [b]` (failing); pytest prints
# `FAILED tests/test_p.py::test_p[a] - [b] - assert 0`
DASH_TEST = '''import pytest


@pytest.mark.parametrize("v", [pytest.param(1, id="a"), pytest.param(0, id="a] - [b")])
def test_p(v):
    assert v
'''
DASH_PASSING = "tests/test_p.py::test_p[a]"
DASH_FAILING = "tests/test_p.py::test_p[a] - [b]"


def many_id(i):
    return "tests/test_many.py::test_many[%03d]" % i


def w07(w, row):
    row = row.split("-")[0]  # `07i-test` and `07i-handoff` build one world
    if row == "07c":
        w.write("tests/test_x.py", X_TEST.lstrip("\n"))
    elif row == "07d":
        w.write("tests/test_broken.py", BROKEN_TEST)
    elif row == "07e":
        w.write("tests/test_empty.py", EMPTY_TEST)
    elif row == "07f":
        w.write("tests/conftest.py", INTERRUPT_CONFTEST)
    elif row == "07g":
        w.write("tests/test_many.py", MANY_TEST)
    elif row == "07h":
        w.write("tests/test_p.py", DASH_TEST)
    elif row == "07n":
        w.write("tests/test_x.py", X_ERR_TEST)
    elif row == "07o":
        w.write("tests/test_l.py", BARE_ERR_TEST)
    elif row == "07p":
        w.write("tests/test_p.py", DASH_ERR_TEST)
    elif row == "07i":
        w.write("tests/conftest.py", COLLECT_EXIT_CONFTEST)
    elif row == "07j":
        w.write("tests/conftest.py", RUN_EXIT_CONFTEST)


def o07(row, m):
    """What pytest itself does on the row's world, measured by the test: the world is the bad world the row names."""
    row = row.split("-")[0]
    if row == "07c":
        assert m["ids"] == ["tests/test_x.py::test_x", "tests/test_x.py::test_x_long"], m["ids"]
        assert m["failing"] == ["tests/test_x.py::test_x_long"], m["failing"]
        assert any(x.startswith("FAILED tests/test_x.py::test_x_long") for x in m["run_stdout"].splitlines()), m["run_stdout"]
    elif row == "07d":
        assert m["collect_exit"] != 0 and m["ids"] == [ID1, ID2], (m["collect_exit"], m["ids"])
    elif row == "07e":
        assert m["ids"] == [] and m["collect_exit"] != 0, m
    elif row == "07f":
        assert m["collect_exit"] == 0 and m["ids"] == [ID1, ID2] and m["run_exit"] not in (0, 1), m
    elif row == "07g":
        assert m["ids"] == [many_id(i) for i in range(120)] == sorted(m["ids"]) and m["failing"] == m["ids"], len(m["ids"])
    elif row == "07h":
        assert m["ids"] == [DASH_PASSING, DASH_FAILING], m["ids"]
        lines = [x for x in m["run_stdout"].splitlines() if x.startswith("FAILED ")]
        assert len(lines) == 1 and lines[0].startswith("FAILED " + DASH_FAILING), lines  # one line, both ids begin it
        assert m["failing"] == [DASH_FAILING], m["failing"]
    elif row == "07n":
        assert m["ids"] == ["tests/test_x.py::test_x", "tests/test_x.py::test_x_long"], m["ids"]
        assert m["failing"] == ["tests/test_x.py::test_x_long"], m["failing"]
        lines = [x for x in m["run_stdout"].splitlines() if x.startswith("ERROR ")]
        assert lines == ["ERROR tests/test_x.py::test_x_long - RuntimeError: boom"], lines  # an ERROR line, no FAILED one
        assert not any(x.startswith("FAILED ") for x in m["run_stdout"].splitlines()), m["run_stdout"]
    elif row == "07o":
        assert m["ids"] == [BARE_PASSING, BARE_FAILING], m["ids"]
        assert m["failing"] == [BARE_FAILING], m["failing"]
        lines = [x for x in m["run_stdout"].splitlines() if x.startswith("ERROR ")]
        assert lines == ["ERROR " + BARE_FAILING], lines  # the bare line: no ` - ` and no message
        assert not any(x.startswith("FAILED ") for x in m["run_stdout"].splitlines()), m["run_stdout"]
    elif row == "07p":
        assert m["ids"] == [DASH_PASSING, DASH_FAILING], m["ids"]
        lines = [x for x in m["run_stdout"].splitlines() if x.startswith("ERROR ")]
        assert len(lines) == 1 and lines[0].startswith("ERROR " + DASH_FAILING), lines  # one line, both ids begin it
        assert not any(x.startswith("FAILED ") for x in m["run_stdout"].splitlines()), m["run_stdout"]
        assert m["failing"] == [DASH_FAILING], m["failing"]
    elif row == "07i":  # the collect exits 3 with both ids printed, the run reports both tests failed and exits 1
        assert m["collect_exit"] == 3 and m["ids"] == [ID1, ID2] == m["failing"] and m["run_exit"] == 1, m
    elif row == "07j":  # the collect is clean, the run reports both tests failed and exits 3
        assert m["collect_exit"] == 0 and m["ids"] == [ID1, ID2] == m["failing"] and m["run_exit"] == 3, m


@pytest.mark.parametrize("row", ["07c", "07d", "07e", "07f", "07g", "07h", "07i-test", "07i-handoff", "07j-test",
                                 "07j-handoff", "07n", "07o", "07p"])
def test_C_TRUTH_07_measured_ids_and_findings_of_the_run(w, row):
    """@claim C-TRUTH-07 · 07c-07j, 07n-07p: failing takes the longest id a FAILED/ERROR line continues with alone or
    with ` - ` (07n: `ERROR …::test_x_long - RuntimeError: boom` fails `test_x_long` and not `test_x`; 07o: a bare
    `ERROR <id>` line, with no ` - ` at all, fails that id; 07p: `ERROR …::test_p[a] - [b] - RuntimeError: boom` fails
    `test_p[a] - [b]` and not its prefix id);
    (07c: `test_x_long` is no `test_x`; 07h: `test_p[a] - [b]` fails, its prefix id `test_p[a]` passes);
    a failed collect is `collect_failed`, zero ids `no_tests_collected` (exit 1), a run exit outside {0, 1}
    `run_failed`; a list of over 50 ids holds its first 50 then `…[+K]`, after findings and counts; 07i and 07j (a
    conftest that sets pytest's own exit status, through test and through handoff): `collect_failed` alone and
    `run_failed` alone each fail the row, with every id still collected and both tests still failing."""
    cid = "C-TRUTH-07"
    exp = dict(case_of(cid, row)["expect"])
    w07(w, row)
    o07(row, measure(w, exp["cmd"], oracle_copy(w)))
    values = {"$ids": many_id}
    if row == "07g":
        cut = [many_id(i) for i in range(50)] + ["…[+70]"]
        exp.update(failing=cut, collected=cut)
    if exp.get("sub") == "handoff":  # the handoff of G holds this very command: no `test_command_mismatch` joins the row
        assert exp["cmd"].strip() == CMD, ("G's handoff holds this test command", exp["cmd"], CMD)
    prove(cid, row, judge_test, good_test(exp), exp, values)
    argv = handoff_argv(w, exp["cmd"]) if exp.get("sub") == "handoff" else tg_test_argv(w, exp["cmd"])
    judge_test(run_tg(w, argv), exp)


# =================================================================================================================
# C-TRUTH-08 · the scratch copy
# =================================================================================================================
PROBE_TEXT = '''import hashlib
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = {R!r}
T = {T!r}


def _sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _names(top):
    for d, dirs, files in os.walk(top):
        for n in dirs + files:
            yield n


def test_probe_08a_no_git_under_the_rootdir():
    """@claim C-ACME-01"""
    assert ".git" not in set(_names(ROOT))


def test_probe_08b_no_truth_folder():
    """@claim C-ACME-01"""
    assert ".truth" not in set(_names(ROOT))


def test_probe_08c_ignored_file_absent():
    """@claim C-ACME-01"""
    assert not os.path.lexists(os.path.join(ROOT, "build", "out.txt"))


def test_probe_08d_untracked_file_present():
    """@claim C-ACME-01"""
    assert _sha(os.path.join(ROOT, "notes", "new.txt")) == {notes!r}


def test_probe_08e_uncommitted_spec_edit_present():
    """@claim C-ACME-01"""
    assert _sha(os.path.join(ROOT, "docs", "specs", "acme-spec.md")) == {spec!r}


def test_probe_08f_link_inside_present():
    """@claim C-ACME-01"""
    assert _sha(os.path.join(ROOT, "docs", "in.md")) == {inside!r}


def test_probe_08f_link_outside_absent():
    """@claim C-ACME-01"""
    assert not os.path.lexists(os.path.join(ROOT, "docs", "out.md"))


def test_probe_08g_rootdir_is_not_r(pytestconfig):
    """@claim C-ACME-01"""
    for d in (str(pytestconfig.rootpath), ROOT):
        assert os.path.realpath(d) != os.path.realpath(R)


def test_probe_08g_rootdir_under_tmpdir(pytestconfig):
    """@claim C-ACME-01"""
    for d in (str(pytestconfig.rootpath), ROOT):
        assert os.path.realpath(d).startswith(os.path.realpath(T) + os.sep)


def test_probe_08i_deleted_tracked_file_absent():
    """@claim C-ACME-01"""
    assert not os.path.lexists(os.path.join(ROOT, "docs", "gone.md"))


def test_probe_08j_tracked_file_under_an_ignored_folder_present():
    """@claim C-ACME-01"""
    assert _sha(os.path.join(ROOT, "build", "keep.txt")) == {keep!r}


def test_probe_08k_names_with_a_space_and_an_accent_present():
    """@claim C-ACME-01"""
    assert _sha(os.path.join(ROOT, *{odd_tracked!r}.split("/"))) == {odd_tracked_sha!r}
    assert _sha(os.path.join(ROOT, *{odd_untracked!r}.split("/"))) == {odd_untracked_sha!r}
'''
PROBES = ["test_probe_08a_no_git_under_the_rootdir", "test_probe_08b_no_truth_folder",
          "test_probe_08c_ignored_file_absent", "test_probe_08d_untracked_file_present",
          "test_probe_08e_uncommitted_spec_edit_present", "test_probe_08f_link_inside_present",
          "test_probe_08f_link_outside_absent", "test_probe_08g_rootdir_is_not_r", "test_probe_08g_rootdir_under_tmpdir",
          "test_probe_08i_deleted_tracked_file_absent", "test_probe_08j_tracked_file_under_an_ignored_folder_present",
          "test_probe_08k_names_with_a_space_and_an_accent_present"]
# 08i-08k: files the copy must treat each in its own way. GONE is tracked and deleted from the working tree (unstaged);
# KEEP is tracked though its folder matches an ignore rule; the two odd names hold a space and a non-ASCII letter.
GONE = "docs/gone.md"
KEEP = "build/keep.txt"
ODD_TRACKED = "docs/caf\u00e9 notes.md"
ODD_UNTRACKED = "notes/na\u00efve idea.txt"
TRACKED_08 = [SPEC, CLAIMS, MAP, FACTS, HANDOFF, TESTS, FIXTURES + "/C-ACME-01.json", FIXTURES + "/C-ACME-02.json",
              KEEP, ODD_TRACKED]
UNTRACKED_08 = [".gitignore", "notes/new.txt", PROBE, "docs/in.md", ODD_UNTRACKED]
CMD_TESTS = "python3 -m pytest -q tests"


def build_08(R, T, case, env, committed):
    """G + tests/test_probe.py (map rebuilt, each probe citing C-ACME-01 by docstring) + the row's changes: three tracked
    files committed first (docs/gone.md, build/keep.txt, a name with a space and an accent), then the ignored
    build/out.txt, the untracked notes/new.txt and notes/naïve idea.txt, an uncommitted spec edit, docs/gone.md deleted
    from the working tree, docs/in.md (a link inside R) and docs/out.md (a link outside R)."""
    edited = SPEC_TEXT + "An uncommitted edit of the spec.\n"
    notes = "a note git has never seen\n"
    keep = "tracked, though its folder is ignored\n"
    odd_tracked = "a tracked name with a space and an accent\n"
    odd_untracked = "an untracked name with a space and an accent\n"
    outside = os.path.join(case, "outside", "out-target.md")
    write_file(outside, "a file outside R\n")
    for rel, text in ((GONE, "tracked, then deleted from the working tree\n"), (KEEP, keep), (ODD_TRACKED, odd_tracked)):
        write_file(os.path.join(R, rel), text)
    git(R, env, "add", "-f", GONE, KEEP, ODD_TRACKED)
    git(R, env, "commit", "-q", "-m", "acme: tracked files the copy treats each its own way")
    write_file(os.path.join(R, PROBE), PROBE_TEXT.format(
        R=R, T=T, notes=sha256_bytes(notes.encode()), spec=sha256_bytes(edited.encode()),
        inside=sha256_path(os.path.join(R, CLAIMS)), keep=sha256_bytes(keep.encode()),
        odd_tracked=ODD_TRACKED, odd_tracked_sha=sha256_bytes(odd_tracked.encode()),
        odd_untracked=ODD_UNTRACKED, odd_untracked_sha=sha256_bytes(odd_untracked.encode())))
    build_map(R, env, case, tests=(TESTS, PROBE))
    if committed:
        git(R, env, "add", PROBE, MAP)
        git(R, env, "commit", "-q", "-m", "acme: probes")
    write_file(os.path.join(R, SPEC), edited)
    write_file(os.path.join(R, "notes", "new.txt"), notes)
    write_file(os.path.join(R, ODD_UNTRACKED), odd_untracked)
    write_file(os.path.join(R, ".gitignore"), "build/\n")
    write_file(os.path.join(R, "build", "out.txt"), "ignored output\n")
    os.remove(os.path.join(R, GONE))
    os.symlink("specs/acme-claims.md", os.path.join(R, "docs", "in.md"))
    os.symlink(outside, os.path.join(R, "docs", "out.md"))
    tracked = TRACKED_08 + ([PROBE] if committed else [])
    untracked = [x for x in UNTRACKED_08 if committed is False or x != PROBE]

    def ls(*args):  # -z: git quotes a name with a non-ASCII letter otherwise
        out = git(R, env, "ls-files", "-z", *args).stdout.decode("utf-8")
        return sorted(x for x in out.split("\0") if x)
    assert ls() == sorted(tracked + [GONE]), ls()
    assert ls("--others", "--exclude-standard") == sorted(untracked + [".truth/.gitignore", "docs/out.md"]), ls("--others", "--exclude-standard")
    assert ls("--others", "--ignored", "--exclude-standard") == [".truth/ledger.db", "build/out.txt"], "git ignores these two"
    assert ls("--modified") == sorted([SPEC, GONE] + ([] if committed else [MAP])), ls("--modified")
    assert ls("--deleted") == [GONE], ls("--deleted")
    assert git(R, env, "check-ignore", "--no-index", "-q", KEEP, check=False).returncode == 0, "KEEP matches an ignore rule"
    return tracked, untracked


def make_copy(R, dest, entries, head_env=None):
    for rel in entries:
        src, dst = os.path.join(R, rel), os.path.join(dest, rel)
        mkdir(os.path.dirname(dst))
        if head_env is not None:
            write_bytes(dst, git(R, head_env, "show", "HEAD:" + rel).stdout)
        elif os.path.islink(src):
            os.symlink(os.readlink(src), dst)
        elif os.path.isdir(src):
            shutil.copytree(src, dst, symlinks=True)
        else:
            shutil.copy2(src, dst)
    return dest


def probes_failing(env, root):
    run = subprocess.run(["python3", "-m", "pytest", PROBE, "--rootdir", root, "--tb=no", "-rfE", "-q", "-p",
                          "no:cacheprovider"], cwd=root, env=env, capture_output=True, timeout=TOOL_TIMEOUT)
    ids = [PROBE + "::" + n for n in PROBES]
    return sorted(f.split("::", 1)[1] for f in failing_ids(ids, run.stdout.decode("utf-8", "replace")))


def probe_self_check(w, template, fx_case):
    """Each probe passes in a correct copy (the doc's file list, written out by hand) and fails under its fault."""
    case = w.fresh("probe-self-check")
    R, T = os.path.join(case, "G"), mkdir(os.path.join(case, "T"))
    shutil.copytree(template, R, symlinks=True)
    env = base_env(case)
    tracked, untracked = build_08(R, T, case, env, committed=False)
    run_env = dict(env, PYTHONDONTWRITEBYTECODE="1", TMPDIR=mkdir(os.path.join(case, "tmp")))
    good = make_copy(R, os.path.join(T, "good"), tracked + untracked)
    assert probes_failing(run_env, good) == [], "every probe passes in a correct copy"
    m = measure(w, CMD_TESTS, good)
    assert m["ids"] == [ID1, ID2] + [PROBE + "::" + n for n in PROBES] and m["failing"] == [ID1, ID2], m
    head = make_copy(R, os.path.join(T, "head"), tracked + [GONE], head_env=env)
    make_copy(R, head, [PROBE])  # the instrument itself, so the probes can name what HEAD lacks
    gone = make_copy(R, os.path.join(T, "gone"), tracked + untracked)
    make_copy(R, gone, [GONE], head_env=env)  # the deleted file put back from HEAD
    faulty = {
        "in_R": R,
        "tracked_only": make_copy(R, os.path.join(T, "tracked"), tracked + [PROBE]),
        "head_bytes": head,
        "with_truth": make_copy(R, os.path.join(T, "truth"), tracked + untracked + [".truth/.gitignore"]),
        "with_ignored": make_copy(R, os.path.join(T, "ignored"), tracked + untracked + ["build/out.txt"]),
        "with_git": make_copy(R, os.path.join(T, "git"), tracked + untracked + [".git"]),
        "outside_link": make_copy(R, os.path.join(T, "outlink"), tracked + untracked + ["docs/out.md"]),
        "outside_tmpdir": make_copy(R, os.path.join(case, "elsewhere"), tracked + untracked),
        "gone_restored": gone,
    }
    for name, left_out in (("keep_dropped", KEEP), ("odd_tracked_dropped", ODD_TRACKED),
                           ("odd_untracked_dropped", ODD_UNTRACKED)):
        faulty[name] = make_copy(R, os.path.join(T, name), [x for x in tracked + untracked if x != left_out])
    assert sorted(faulty) == sorted(fx_case["expect"]["faulty_copies"]), sorted(faulty)
    for name, root in faulty.items():
        assert probes_failing(run_env, root) == sorted(fx_case["expect"]["faulty_copies"][name]), name


@pytest.mark.parametrize("row", ["08-uncommitted", "08-committed"])
def test_C_TRUTH_08_probes_find_the_working_tree_as_git_sees_it_and_nothing_else(w, g_template, row):
    """@claim C-TRUTH-08 · 08a-08g, 08i-08k: in the copy test makes, no .git, no .truth, no ignored file; the untracked
    file and the uncommitted spec edit present with R's bytes; a link inside R present, one outside R absent; the
    rootdir is not R and lies under TMPDIR; a tracked file deleted from the working tree absent, a tracked file under
    an ignored folder present, names with a space and a non-ASCII letter present. Required: no probe in `failing`;
    R's snapshot unchanged."""
    cid = "C-TRUTH-08"
    case = case_of(cid, row)
    exp = dict(case["expect"])
    build_08(w.R, w.T, w.case, w.env, committed=row.endswith("-committed"))
    if row == "08-uncommitted":
        probe_self_check(w, g_template, case)
    probe_ids = [PROBE + "::" + n for n in PROBES]
    assert exp["probes"] == PROBES and exp["counts"] == {"collected": 2 + len(PROBES), "failing": 2}, exp
    exp["collected"] = [ID1, ID2] + probe_ids
    prove(cid, row, judge_test, good_test(exp, {"snap_before": ["s"], "snap_after": ["s"]}), exp,
          {"$PROBE_ID": probe_ids[1]})
    judge_test(run_tg(w, tg_test_argv(w, CMD_TESTS), snapshot=True), exp)


@pytest.mark.parametrize("row", ["08h-test", "08h-handoff"])
def test_C_TRUTH_08_h_root_that_is_no_git_work_tree_is_not_a_repo(w, row):
    """@claim C-TRUTH-08 · 08h: R without .git: exit 2 `not_a_repo`, through test and handoff."""
    cid = "C-TRUTH-08"
    exp = dict(case_of(cid, row)["expect"])
    shutil.rmtree(w.p(".git"))
    assert w.git("rev-parse", "--is-inside-work-tree", check=False).returncode != 0, "R is no git work tree"
    prove(cid, row, judge_test, good_test(exp), exp)
    argv = handoff_argv(w, CMD) if exp.get("sub") == "handoff" else tg_test_argv(w, CMD)
    judge_test(run_tg(w, argv), exp)


# =================================================================================================================
# C-TRUTH-09 · red per claim
# =================================================================================================================
T09A = TEST_HEAD + red_test("C-ACME-01") + '''

def test_C_ACME_02_holds():
    """@claim C-ACME-02"""
    assert _verdict("C-ACME-02") == "fail"
'''
T09B = TEST_HEAD + '''
# C-ACME-1 is cited only here, in this comment: no test id names it


def test_C_ACME_10_red():
    """@claim C-ACME-10"""
    assert _verdict("C-ACME-10") == "pass"
'''
T09C = "import pytest\n" + TEST_HEAD + '''

def test_c_acme_01_lower():
    assert _verdict("C-ACME-01") == "pass"


@pytest.mark.parametrize("cid", ["C-ACME-02"])
def test_p(cid):
    assert _verdict(cid) == "pass"
'''
T09D = {
    "09d-function": TEST_HEAD + red_test("C-ACME-01") + '''

def test_alpha():
    """@claim C-ACME-02"""
    assert _verdict("C-ACME-02") == "pass"
''',
    "09d-method": TEST_HEAD + '''

class TestAlpha:
    def test_beta(self):
        """@claim C-ACME-02"""
        assert _verdict("C-ACME-02") == "pass"
''' + red_test("C-ACME-01"),
    "09d-param": "import pytest\n" + TEST_HEAD + red_test("C-ACME-01") + '''

@pytest.mark.parametrize("n", [1])
def test_gamma(n):
    """@claim C-ACME-02"""
    assert _verdict("C-ACME-02") == "pass"
''',
    "09d-suffix": TEST_HEAD + red_test("C-ACME-01") + '''

def test_alpha():
    """@claim C-ACME-021"""
    assert _verdict("C-ACME-02") == "pass"
''',
}
T09E_OTHER = "def test_C_ACME_02_x():\n    assert False\n"
T09G_EXTRA = "def test_x():\n    assert True\n"


def w09(w, row):
    pattern, cmd = None, CMD
    if row == "09a":
        w.write(TESTS, T09A)
    elif row == "09b":
        pattern = "C-ACME-[0-9]+"
        text = w.read(CLAIMS)
        text = text.replace("#### C-ACME-01 · a", "#### C-ACME-1 · one").replace("#### C-ACME-02 · b", "#### C-ACME-10 · ten")
        w.write(CLAIMS, text)
        for c in ("C-ACME-01", "C-ACME-02"):
            os.remove(w.p(f"{FIXTURES}/{c}.json"))
        for c in ("C-ACME-1", "C-ACME-10"):
            w.write(f"{FIXTURES}/{c}.json", VERDICT_FAIL)
        w.write(TESTS, T09B)
        p = build_map(w.R, w.env, w.cwd, pattern=pattern)
        assert p.returncode == 0, p.stdout.decode()[-600:]
    elif row == "09c":
        w.write(TESTS, T09C)
    elif row in T09D:
        w.write(TESTS, T09D[row])
    elif row == "09e":
        w.write(TESTS, TEST_HEAD + red_test("C-ACME-01") + red_test("C-ACME-02", want="fail"))
        w.write("tests/test_other.py", T09E_OTHER)
        cmd = CMD_TESTS
    elif row == "09f":
        w.write(FIXTURES + "/C-ACME-01.json", VERDICT_PASS)
    elif row == "09g":
        w.write("tests/test_extra.py", T09G_EXTRA)
        cmd = CMD_TESTS
    return pattern, cmd


@pytest.mark.parametrize("row", ["09a", "09b", "09c", "09d-function", "09d-method", "09d-param", "09d-suffix", "09e",
                                 "09f", "09g"])
def test_C_TRUTH_09_red_per_claim_from_measured_ids_that_cite_it(w, row):
    """@claim C-TRUTH-09 · 09a-09g: red(c) iff a failing measured id cites c (by name, any case, `-` or `_`, whole id;
    or by an `@claim c` docstring tag, methods and parameters included) and its file is one of c's mapped tests;
    unattributed_claims, no_red_test and unmapped_test_files as the doc defines them; no id from the handoff."""
    cid = "C-TRUTH-09"
    case = case_of(cid, row)
    pattern, cmd = w09(w, row)
    res = cc_test(w, pattern=pattern)
    assert res["exit"] in (0, 1), res
    exp = dict(case["expect"], part_one=part_one(res))
    if exp.get("only"):
        assert not any(res["findings"][k] for k in EIGHT) and not res["map_stale"], ("part one is clean here", res["findings"])
    root = oracle_copy(w)
    m = measure(w, cmd, root)
    assert m["ids"] == exp["collected"] and m["failing"] == exp["failing"], ("measured by the test", m["ids"], m["failing"])
    assert exp["counts"] == {"collected": len(m["ids"]), "failing": len(m["failing"])}, exp["counts"]
    predicted = predicate_part_two(m["ids"], m["failing"], load_map(w), root)
    assert predicted == exp.get("has", {}), ("the doc's predicate on the measured ids", row, predicted, exp.get("has"))
    if row == "09a":
        handoff = json.loads(w.read(HANDOFF))
        assert ID2 in handoff["baseline"]["failing"] and ID2 not in m["ids"], "G's handoff still lists the old failing set"
    prove(cid, row, judge_test, good_test(exp, {"snap_before": ["s"], "snap_after": ["s"], "status_before": "s",
                                                "status_after": "s"}), exp)
    judge_test(run_tg(w, tg_test_argv(w, cmd, pattern=pattern), snapshot=exp.get("snap", False),
                      status=exp.get("status", False)), exp)
