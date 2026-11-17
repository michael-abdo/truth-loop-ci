#!/usr/bin/env python3
"""truth_gate.py: the truth phases' gates, one script, one JSON answer per run (R-TRUTH-01..11).

    truth_gate.py claim   --root R --spec S --claims C [--id-pattern RX] [--input N]...
    truth_gate.py test    --root R --claims C --map M --test-command CMD [--spec S] [--fixtures F]
                          [--id-pattern RX] [--input N]...
    truth_gate.py review  --root R --facts P --claims C --map M [--spec S] [--fixtures F] [--input N]...
    truth_gate.py handoff --root R --handoff H --facts P --map M --claims C --test-command CMD
                          [--spec S] [--fixtures F] [--input N]...
    truth_gate.py inputs  <claim|test|review|handoff> --root R [the flags that phase reads]
    truth_gate.py facts   --root R --facts P --slug S --claims C --map M --facts-json J [--base B]
    truth_gate.py plan    --root R --slug S --spec S --claims C
    truth_gate.py adopt   --root R --branch B [--scripts-dir D]... [--protect P]...
                          [--facts F --facts-sha SHA|none] [--allow-missing]
    truth_gate.py drive   <claim|test|review|handoff> [--resume-only] [--force] [--timeout N] ...

Answer: one JSON object on stdout holding ok (exit == 0), exit (0 pass, 1 findings, 2 refusal) and phase (the
subcommand); the process exit equals the answer's exit. Exit 2 adds `error: "<token>: <detail>"`. Free text goes to
stderr. The checkers write nothing under the root; their scratch folders live under the folder TMPDIR names and
die with the process. The two sibling tools are found from this file's real path.
"""
import ast
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.realpath(__file__))
SKILLS = os.path.dirname(os.path.dirname(HERE))
TOOL_DIRS = [os.path.join(SKILLS, "truth-telling", "scripts"), os.path.join(SKILLS, "execute", "scripts")]
CLAIMS_CHECK = os.path.join(TOOL_DIRS[0], "claims_check.py")
CHECK_HANDOFF = os.path.join(TOOL_DIRS[1], "check_handoff.py")
GATE_PHASE = os.path.join(HERE, "gate_phase.py")
SELF = os.path.join(HERE, os.path.basename(__file__))

PHASES = ("claim", "test", "review", "handoff")
CUT = 50
MARK = "…[+%d]"
SLUG_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
HEX64 = re.compile(r"[0-9a-f]{64}")
VERDICTS = ("SUPPORTED", "INVENTED", "CONTRADICTS")
FACTS_SCHEMA = "truth-review-facts/1"
EIGHT = ("orphan_claims", "orphan_tests", "unknown_ids", "missing_known_bad", "duplicate_ids", "malformed_ids",
         "source_drift", "malformed_pins")
SPEC_FOUR = ("uncovered_requirements", "unknown_covers", "claims_without_covers", "unpinned_spec")
DEFAULT_FIXTURES = "fixtures/known-bad"


class Refuse(Exception):
    """An exit 2 answer: `<token>: <detail>`."""

    def __init__(self, token, detail="", **extra):
        Exception.__init__(self, token, detail)
        self.token, self.detail, self.extra = token, detail, extra


class Answer(Exception):
    """A finished answer (any exit), raised from deep inside a checker."""

    def __init__(self, obj):
        Exception.__init__(self)
        self.obj = obj


def note(text):
    try:
        sys.stderr.write(str(text).rstrip("\n") + "\n")
    except Exception:
        pass


# ---- small helpers --------------------------------------------------------------------------------------------------
def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_path(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_env(extra=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    if extra:
        env.update(extra)
    return env


def run(argv, cwd=None, env=None, check_tool=None):
    """One child process; (returncode, stdout bytes, stderr bytes)."""
    try:
        p = subprocess.run(argv, cwd=cwd, env=env if env is not None else clean_env(), stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as e:
        raise Refuse("tool_missing", f"{check_tool or argv[0]}: {e.strerror or e}")
    return p.returncode, p.stdout, p.stderr


def git(root, *argv, check=False):
    rc, out, err = run(["git", "-C", root] + list(argv))
    if check and rc != 0:
        raise Refuse("git_failed", f"git {' '.join(argv[:2])}: {err.decode('utf-8', 'replace').strip()[:200]}")
    return rc, out, err


def posix(name):
    return os.path.normpath(name).replace(os.sep, "/")


def in_root(root, name):
    """A path as git names it: relative to the root; an absolute one inside the root loses its prefix."""
    if os.path.isabs(name):
        r = os.path.realpath(root)
        p = os.path.realpath(name)
        if p.startswith(r + os.sep):
            return posix(os.path.relpath(p, r))
    return posix(name)


def real_in(root, full):
    r = os.path.realpath(root)
    p = os.path.realpath(full)
    return p == r or p.startswith(r + os.sep)


def is_utf8_json_object(data):
    try:
        text = data.decode("utf-8")
        obj = json.loads(text)
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None
    return obj if isinstance(obj, dict) else None


def cut_list(items):
    items = list(items)
    if len(items) <= CUT:
        return items
    return items[:CUT] + [MARK % (len(items) - CUT)]


def single_line(s):
    return "".join(s.splitlines()) == s


def model_ok(s):
    return isinstance(s, str) and single_line(s) and s.strip() != ""


def scratch(prefix):
    return tempfile.mkdtemp(prefix=prefix)


class Scratch:
    """Folders made under TMPDIR, removed on exit."""

    def __init__(self):
        self.paths = []

    def mk(self, prefix):
        p = os.path.realpath(scratch(prefix))
        self.paths.append(p)
        return p

    def close(self):
        for p in self.paths:
            shutil.rmtree(p, ignore_errors=True)
        self.paths = []


# ---- the argument table -----------------------------------------------------------------------------------------------
# kind: "one" a value once, "many" a value each time, "switch" no value
CLAIM_FLAGS = {"root": "one", "spec": "one", "claims": "one", "id-pattern": "one", "input": "many"}
TEST_FLAGS = dict(CLAIM_FLAGS, map="one", fixtures="one", **{"test-command": "one"})
REVIEW_FLAGS = {k: v for k, v in dict(CLAIM_FLAGS, map="one", fixtures="one", facts="one").items()
                if k != "id-pattern"}
HANDOFF_FLAGS = dict(REVIEW_FLAGS, handoff="one", **{"test-command": "one"})
INPUTS_FLAGS = {"claim": ("root", "spec", "claims"), "test": ("root", "spec", "claims", "map", "fixtures"),
                "review": ("root", "spec", "claims", "map", "fixtures", "facts"),
                "handoff": ("root", "spec", "claims", "map", "fixtures", "facts", "handoff")}
FACTS_FLAGS = {"root": "one", "facts": "one", "slug": "one", "claims": "one", "map": "one",
               "facts-json": "one", "base": "one"}
PLAN_FLAGS = {"root": "one", "slug": "one", "spec": "one", "claims": "one"}
ADOPT_FLAGS = {"root": "one", "branch": "one", "scripts-dir": "many", "protect": "many", "facts": "one",
               "facts-sha": "one", "allow-missing": "switch"}
REQUIRED = {
    "claim": ("root", "spec", "claims"),
    "test": ("root", "claims", "map", "test-command"),
    "review": ("root", "facts", "claims", "map"),
    "handoff": ("root", "handoff", "facts", "map", "claims", "test-command"),
    "inputs": ("root",),
    "facts": ("root", "facts", "slug", "claims", "map", "facts-json"),
    "plan": ("root", "slug", "spec", "claims"),
    "adopt": ("root", "branch"),
}
# the flags IL(p) needs: with --input each is required
IL_NEEDS = {"claim": ("spec", "claims"), "test": ("spec", "claims", "map"),
            "review": ("spec", "claims", "map", "facts"), "handoff": ("spec", "claims", "map", "facts", "handoff")}


def parse_flags(argv, table, phase):
    """{name: value | [values] | True}; usage on anything the table does not allow."""
    out = {}
    i = 0
    while i < len(argv):
        tok = argv[i]
        if not tok.startswith("--") or len(tok) < 3:
            raise Refuse("usage", f"unexpected word {tok!r}")
        name = tok[2:]
        kind = table.get(name)
        if kind is None:
            raise Refuse("usage", f"{phase} does not take --{name}")
        if kind == "switch":
            if name in out:
                raise Refuse("usage", f"--{name} given twice")
            out[name] = True
            i += 1
            continue
        if i + 1 >= len(argv):
            raise Refuse("usage", f"--{name} needs a value")
        val = argv[i + 1]
        if val.startswith("--") and val[2:] in table:
            raise Refuse("usage", f"--{name} needs a value")
        if kind == "many":
            out.setdefault(name, []).append(val)
        else:
            if name in out:
                raise Refuse("usage", f"--{name} given twice")
            out[name] = val
        i += 2
    return out


def need_flags(a, names, phase):
    for n in names:
        if n not in a:
            raise Refuse("usage", f"{phase} needs --{n}")


def check_root(a):
    root = a["root"]
    if not os.path.isabs(root) or not os.path.isdir(root):
        raise Refuse("usage", f"--root must be an absolute existing folder: {root}")
    return root


# ---- IL(p): the input list --------------------------------------------------------------------------------------------
def read_map(root, name, strict_files=True):
    """(map object, [map-named test files]) with C-TRUTH-02's refusals."""
    mp = os.path.join(root, name)
    if not os.path.isfile(mp):
        raise Refuse("inputs_missing", name)
    if not real_in(root, mp):
        raise Refuse("inputs_outside", name)
    try:
        with open(mp, "rb") as f:
            obj = is_utf8_json_object(f.read())
    except OSError:
        raise Refuse("inputs_missing", name)
    if obj is None or not isinstance(obj.get("claims"), dict):
        raise Refuse("map_invalid", f"{name} is no JSON object holding a claims object")
    tests = set()
    for cid, row in obj["claims"].items():
        if not isinstance(row, dict) or not isinstance(row.get("tests"), list):
            raise Refuse("map_invalid", f"{name}: claim {cid} has no tests list")
        for t in row["tests"]:
            if not isinstance(t, str) or t == "":
                raise Refuse("map_invalid", f"{name}: a tests entry of {cid} is no path")
            parts = t.replace("\\", "/").split("/")
            if os.path.isabs(t) or ".." in parts:
                raise Refuse("map_invalid", f"{name}: {t} lies outside the root")
            full = os.path.join(root, t)
            if os.path.lexists(full) and os.path.exists(full) and not os.path.isfile(full):
                raise Refuse("map_invalid", f"{name}: {t} is no regular file")
            tests.add(posix(t))
    return obj, sorted(tests)


def map_known_bad(mp_obj):
    out = set()
    for row in mp_obj["claims"].values():
        kb = row.get("known_bad")
        if isinstance(kb, str) and kb:
            out.add(posix(kb))
    return sorted(out)


def fixture_files(root, fixtures):
    base = os.path.join(root, fixtures)
    out = []
    if not os.path.isdir(base):
        return out
    for d, dirs, files in os.walk(base):
        dirs.sort()
        for fn in sorted(files):
            full = os.path.join(d, fn)
            if os.path.isfile(full):
                out.append(posix(os.path.relpath(full, root)))
    return out


def il(phase, root, a, strict=True):
    """IL(phase), sorted by code point, unique; refusals as C-TRUTH-02."""
    names = []

    def named(flag):
        n = a.get(flag)
        if n is not None:
            names.append(posix(n))

    named("spec")
    named("claims")
    if phase in ("test", "review", "handoff"):
        named("map")
        mp = a.get("map")
        if mp is not None:
            _, tests = read_map(root, posix(mp))
            names.extend(tests)
        names.extend(fixture_files(root, a.get("fixtures", DEFAULT_FIXTURES)))
    if phase in ("review", "handoff"):
        named("facts")
    if phase == "handoff":
        named("handoff")
    seen = []
    for n in sorted(set(names)):
        full = os.path.join(root, n)
        if not os.path.isfile(full):
            raise Refuse("inputs_missing", n)
        if not real_in(root, full):
            raise Refuse("inputs_outside", n)
        seen.append(n)
    return seen


def expand_and_compare(phase, root, a):
    """A checker given --input: re-expand IL(p) first, then refuse a different set."""
    names = a.get("input")
    if names is None:
        return
    for flag in IL_NEEDS[phase]:
        if flag not in a:
            raise Refuse("usage", f"--input needs --{flag}")
    mine = il(phase, root, a)
    given = {posix(n) for n in names}
    diff = sorted(given.symmetric_difference(mine))
    if diff:
        raise Refuse("inputs_differ", diff[0])


# ---- git: the scratch copy ----------------------------------------------------------------------------------------------
def is_git_tree(root):
    rc, out, _ = git(root, "rev-parse", "--is-inside-work-tree")
    return rc == 0 and out.strip() == b"true"


def make_copy(root, dest):
    """The working tree as git sees it: tracked files (working-tree bytes), untracked non-ignored files; no .git,
    .truth, ignored, or tracked-but-deleted file; a link only when it resolves inside R."""
    rc, out, err = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    if rc != 0:
        raise Refuse("git_failed", "git ls-files: " + err.decode("utf-8", "replace").strip()[:200])
    names = sorted({n for n in out.split(b"\0") if n})
    realroot = os.path.realpath(root)
    for raw in names:
        rel = os.fsdecode(raw)
        first = rel.split("/", 1)[0]
        if first in (".git", ".truth"):
            continue
        src = os.path.join(root, rel)
        if not os.path.lexists(src):
            continue
        try:
            if os.path.islink(src):
                target = os.path.realpath(src)
                if not (target == realroot or target.startswith(realroot + os.sep)):
                    continue
                if not os.path.isfile(target):
                    continue
                trel = os.path.relpath(target, realroot).replace(os.sep, "/")
                if trel.split("/", 1)[0] in (".git", ".truth"):
                    continue
                src = target
            elif not os.path.isfile(src):
                continue
            dst = os.path.join(dest, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)
            shutil.copymode(src, dst)
        except OSError:
            continue


# ---- claims_check ---------------------------------------------------------------------------------------------------
def tool_path(path, name):
    if not os.path.isfile(path):
        raise Refuse("tool_missing", name)
    return path


def run_claims_check(args, cwd):
    path = tool_path(CLAIMS_CHECK, "claims_check.py")
    rc, out, err = run([sys.executable, "-I", path] + args, cwd=cwd, check_tool="claims_check.py")
    if err.strip():
        note(err.decode("utf-8", "replace")[-400:])
    obj = None
    try:
        obj = json.loads(out.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        obj = None
    if rc not in (0, 1) or not isinstance(obj, dict):
        raise Refuse("claims_check_failed", f"exit {rc}; "
                     + (str(obj.get("error"))[:200] if isinstance(obj, dict) and obj.get("error")
                        else "no usable JSON"))
    return obj


# ---- claim ------------------------------------------------------------------------------------------------------------
def abs_in(root, name):
    return os.path.join(root, name)


def do_claim(a):
    root = a["root"]
    expand_and_compare("claim", root, a)
    sc = Scratch()
    try:
        empty = sc.mk("tg-claim-")
        args = ["--root", root, "--claims", abs_in(root, a["claims"]), "--tests", empty, "--no-fixtures",
                "--spec", abs_in(root, a["spec"])]
        if "id-pattern" in a:
            args += ["--id-pattern", a["id-pattern"]]
        rep = run_claims_check(args, root)
    finally:
        sc.close()
    f = rep.get("findings")
    if not isinstance(f, dict) or any(k not in f for k in SPEC_FOUR):
        raise Refuse("claims_check_failed", "the report's findings lack one of the four spec keys")
    findings = {k: f[k] for k in SPEC_FOUR}
    drift = f.get("source_drift")
    spec_real = os.path.realpath(abs_in(root, a["spec"]))
    claims_dir = os.path.dirname(abs_in(root, a["claims"]))
    hits = []
    if isinstance(drift, list):
        for e in drift:
            p = e.get("path") if isinstance(e, dict) else None
            if isinstance(p, str):
                full = p if os.path.isabs(p) else os.path.join(claims_dir, p)
                if os.path.realpath(full) == spec_real:
                    hits.append(e)
    if hits:
        findings["spec_drift"] = hits
    bad = any(findings[k] for k in findings)
    ex = 1 if bad else 0
    return {"ok": ex == 0, "exit": ex, "phase": "claim", "findings": findings}


# ---- the runner rule and the measurement ---------------------------------------------------------------------------
PY_WORD = re.compile(r"^python(3(\.[0-9]+)?)?$")


def runner_words(cmd):
    """The kept words of a test command, or Refuse unsupported_runner."""
    try:
        words = shlex.split(cmd, comments=True)
    except ValueError as e:
        raise Refuse("unsupported_runner", f"unparsable command: {e}")
    kept = [w for w in words if not w.startswith("--basetemp") and w != "--quiet" and not re.fullmatch(r"-q+", w)]
    if not kept:
        raise Refuse("unsupported_runner", "empty command")
    first = kept[0]
    if first in ("pytest", "py.test"):
        return kept
    if PY_WORD.match(first) and not first.startswith("python2"):
        i = 1
        module = None
        while i < len(kept) and kept[i].startswith("-"):
            word = kept[i]
            if word == "-" or word == "--":
                raise Refuse("unsupported_runner", word)
            i += 1
            if word.startswith("--"):
                continue
            # read the bundle as the interpreter's option parser does
            for j, letter in enumerate(word[1:], 1):
                if letter == "c":
                    raise Refuse("unsupported_runner", word)
                if letter in "WX":
                    if j == len(word) - 1:
                        i += 1
                    break
                if letter == "m":
                    rest = word[j + 1:]
                    if rest:
                        module = rest
                    elif i < len(kept):
                        module = kept[i]
                        i += 1
                    else:
                        module = "-m"
                    break
            if module is not None:
                break
        if module == "pytest":
            return kept
        if module is not None:
            raise Refuse("unsupported_runner", module)
        raise Refuse("unsupported_runner", kept[i] if i < len(kept) else kept[-1])
    raise Refuse("unsupported_runner", first)


def failing_ids(ids, run_out):
    lines = run_out.splitlines()
    hit = set()
    for line in lines:
        for prefix in ("FAILED ", "ERROR "):
            if line.startswith(prefix):
                rest = line[len(prefix):]
                best = None
                for f in ids:
                    if rest == f or rest.startswith(f + " - "):
                        if best is None or len(f) > len(best):
                            best = f
                if best is not None:
                    hit.add(best)
    return [f for f in ids if f in hit]


def measure(copy, words):
    """Collect, then run, in the copy; both always run."""
    env = clean_env({"PYTHONDONTWRITEBYTECODE": "1"})
    c_rc, c_out, c_err = run(words + ["--rootdir", copy, "--collect-only", "-q", "-p", "no:cacheprovider"],
                             cwd=copy, env=env, check_tool=words[0])
    r_rc, r_out, r_err = run(words + ["--rootdir", copy, "--tb=no", "-rfE", "-q", "-p", "no:cacheprovider"],
                             cwd=copy, env=env, check_tool=words[0])
    ids = []
    seen = set()
    for line in c_out.decode("utf-8", "replace").splitlines():
        if re.match(r"^\S+::\S", line) and line not in seen:
            seen.add(line)
            ids.append(line)
    failing = failing_ids(ids, r_out.decode("utf-8", "replace"))
    findings = {}
    if c_rc != 0:
        findings["collect_failed"] = True
    if not ids:
        findings["no_tests_collected"] = True
    if r_rc not in (0, 1):
        findings["run_failed"] = True
    return {"collect_exit": c_rc, "run_exit": r_rc, "ids": ids, "failing": failing, "findings": findings,
            "stderr": (c_err + r_err)[-300:]}


def cites(fid, claim, copy_root):
    after = fid.split("::", 1)[1] if "::" in fid else ""
    pat = r"(?<![A-Za-z0-9])" + "[-_]".join(re.escape(p) for p in claim.split("-")) + r"(?![A-Za-z0-9])"
    if re.search(pat, after, re.I):
        return True
    tag = re.compile(r"@claim\s+" + re.escape(claim) + r"(?![A-Za-z0-9])")
    return any(tag.search(doc) for doc in docstring_claims(fid, copy_root))


_DOC_CACHE = {}


def docstring_claims(fid, copy_root):
    """The docstrings of the function the id names (methods too, parameters stripped)."""
    path, _, rest = fid.partition("::")
    func = rest.split("::")[-1]
    func = func.split("[", 1)[0]
    key = (copy_root, path)
    if key not in _DOC_CACHE:
        funcs = {}
        try:
            with open(os.path.join(copy_root, path), "rb") as f:
                tree = ast.parse(f.read())
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    doc = ast.get_docstring(node, clean=False) or ""
                    funcs.setdefault(node.name, []).append(doc)
        except (OSError, SyntaxError, ValueError):
            funcs = {}
        _DOC_CACHE[key] = funcs
    return list(_DOC_CACHE[key].get(func, []))


# ---- test -------------------------------------------------------------------------------------------------------------
def do_test(a, handoff_hook=None):
    root = a["root"]
    expand_and_compare("test", root, a)
    mp_name = posix(a["map"])
    mp_obj, tests = read_map(root, mp_name)
    for t in tests:
        full = os.path.join(root, t)
        if not os.path.isfile(full):
            raise Refuse("inputs_missing", t)
        if not real_in(root, full):
            raise Refuse("inputs_outside", t)
    words = runner_words(a["test-command"])
    if not is_git_tree(root):
        raise Refuse("not_a_repo", root)
    sc = Scratch()
    try:
        findings = part_one(a, root, mp_name, mp_obj, tests, sc)
        copy = sc.mk("truth-gate-")
        make_copy(root, copy)
        m = measure(copy, words)
        findings.update(m["findings"])
        findings.update(per_claim(mp_obj, m, copy))
    finally:
        sc.close()
    ex = 1 if findings else 0
    out = {"ok": ex == 0, "exit": ex, "phase": "test", "findings": findings}
    out["counts"] = {"collected": len(m["ids"]), "failing": len(m["failing"])}
    out["ids"] = cut_list(m["ids"])
    out["failing"] = cut_list(m["failing"])
    return out


def part_one(a, root, mp_name, mp_obj, tests, sc):
    out_dir = sc.mk("tg-map-")
    map_out = os.path.join(out_dir, "map.json")
    args = ["--root", root, "--claims", abs_in(root, a["claims"])]
    for t in tests:
        args += ["--tests", abs_in(root, t)]
    args += ["--fixtures", abs_in(root, a.get("fixtures", DEFAULT_FIXTURES))]
    if "id-pattern" in a:
        args += ["--id-pattern", a["id-pattern"]]
    args += ["--map-out", map_out]
    rep = run_claims_check(args, root)
    f = rep.get("findings")
    if not isinstance(f, dict):
        raise Refuse("claims_check_failed", "the report has no findings object")
    findings = {k: f[k] for k in EIGHT if k in f and f[k] not in (None, [], {}, "", False)}
    try:
        with open(map_out, "rb") as fh:
            fresh = json.loads(fh.read().decode("utf-8"))
        with open(abs_in(root, mp_name), "rb") as fh:
            committed = json.loads(fh.read().decode("utf-8"))
        if fresh != committed:
            findings["map_stale"] = True
    except (OSError, ValueError):
        findings["map_stale"] = True
    return findings


def per_claim(mp_obj, m, copy):
    claims = mp_obj["claims"]
    ids = m["ids"]
    failing = m["failing"]
    mapped_files = set()
    for row in claims.values():
        mapped_files.update(posix(t) for t in row.get("tests", []))
    unattributed, no_red = [], []
    for c in sorted(claims):
        if not any(cites(f, c, copy) for f in ids):
            unattributed.append(c)
            continue
        tfiles = {posix(t) for t in claims[c].get("tests", [])}
        red = any(cites(f, c, copy) and posix(f.split("::", 1)[0]) in tfiles for f in failing)
        if not red:
            no_red.append(c)
    unmapped = sorted({posix(f.split("::", 1)[0]) for f in ids} - mapped_files)
    out = {}
    if unattributed:
        out["unattributed_claims"] = unattributed
    if no_red:
        out["no_red_test"] = no_red
    if unmapped:
        out["unmapped_test_files"] = unmapped
    return out


# ---- facts file: validity, derive, write ------------------------------------------------------------------------------
MODEL_KEYS = ("claims", "tests", "review", "recheck", "equivalents")


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def valid_models(m, equivalents_null):
    if not isinstance(m, dict) or any(k not in m for k in MODEL_KEYS):
        return False
    for k in MODEL_KEYS[:4]:
        if not model_ok(m[k]):
            return False
    e = m["equivalents"]
    if e is None:
        return equivalents_null
    return (not equivalents_null) and model_ok(e)


def str_list(v):
    return isinstance(v, list) and all(isinstance(x, str) for x in v)


def valid_details(d):
    if not isinstance(d, dict):
        return False
    for k, v in d.items():
        if not isinstance(v, dict):
            return False
        for kk in ("input", "breaks", "kill_row"):
            if not isinstance(v.get(kk), str):
                return False
    return True


def valid_facts(o):
    """The facts file as Derive builds it (§0.1): the reason it is not, or None."""
    if not isinstance(o, dict):
        return "no JSON object"
    keys = ("schema", "slug", "models", "independence_ok", "recheck", "equivalents", "bound", "carried")
    for k in keys:
        if k not in o:
            return f"key {k} absent"
    if o["schema"] != FACTS_SCHEMA:
        return "schema"
    if not isinstance(o["slug"], str):
        return "slug"
    if not isinstance(o["independence_ok"], bool):
        return "independence_ok"
    eq = o["equivalents"]
    if not valid_models(o["models"], eq is None):
        return "models"
    r = o["recheck"]
    if not isinstance(r, dict) or not isinstance(r.get("changed"), bool) or not is_int(r.get("entries")):
        return "recheck"
    for k in ("contradicts", "invented", "toothless"):
        if not str_list(r.get(k)):
            return f"recheck.{k}"
    if eq is not None:
        if not isinstance(eq, dict) or not is_int(eq.get("checked")):
            return "equivalents"
        for k in ("survivors", "judged"):
            if not str_list(eq.get(k)):
                return f"equivalents.{k}"
        if not valid_details(eq.get("details")):
            return "equivalents.details"
        if not set(eq["survivors"]) <= set(eq["judged"]):
            return "a survivor is not judged"
    b = o["bound"]
    if not isinstance(b, dict):
        return "bound"
    if not (isinstance(b.get("claims"), str) and HEX64.fullmatch(b["claims"])):
        return "bound.claims"
    for k in ("tests", "fixtures"):
        d = b.get(k)
        if not isinstance(d, dict) or not all(isinstance(v, str) and HEX64.fullmatch(v) for v in d.values()):
            return f"bound.{k}"
    c = o["carried"]
    if not isinstance(c, dict):
        return "carried"
    for k in ("contradicts", "toothless", "survivors"):
        if not str_list(c.get(k)):
            return f"carried.{k}"
    if not valid_details(c.get("details")):
        return "carried.details"
    return None


def valid_j(j):
    """The reason J is not valid, or None."""
    if not isinstance(j, dict):
        return "J is no object"
    for k in ("models", "independence_ok", "recheck", "equivalents"):
        if k not in j:
            return f"key {k} absent"
    if not isinstance(j["independence_ok"], bool):
        return "independence_ok is no bool"
    eq = j["equivalents"]
    if not valid_models(j["models"], eq is None):
        return "models"
    r = j["recheck"]
    if not isinstance(r, dict) or "changed" not in r or "entries" not in r:
        return "recheck"
    if not isinstance(r["changed"], bool):
        return "recheck.changed is no bool"
    if not isinstance(r["entries"], list):
        return "recheck.entries is no list"
    for e in r["entries"]:
        if not isinstance(e, dict) or not isinstance(e.get("claim"), str) or e.get("verdict") not in VERDICTS \
                or not isinstance(e.get("test_can_say_no"), bool):
            return "a recheck entry"
    if eq is not None:
        if not isinstance(eq, dict) or "checked" not in eq or not is_int(eq.get("checked")):
            return "equivalents.checked"
        sv, ev = eq.get("survivors"), eq.get("equivalent")
        if not isinstance(sv, list) or not isinstance(ev, list):
            return "equivalents lists"
        for s in sv:
            if not isinstance(s, dict) or any(not isinstance(s.get(k), str) for k in
                                              ("mutant", "input", "breaks", "kill_row")):
                return "a survivor"
        for s in ev:
            if not isinstance(s, dict) or not isinstance(s.get("mutant"), str):
                return "an equivalent entry"
    return None


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode("utf-8")


def uniq_keep(seq):
    seen, out = set(), []
    for x in seq:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def do_facts(a):
    root = a["root"]
    try:
        j = json.loads(a["facts-json"])
    except (ValueError, RecursionError):
        raise Refuse("facts_invalid", "J is no JSON")
    why = valid_j(j)
    if why:
        raise Refuse("facts_invalid", why)
    claims_name = posix(a["claims"])
    claims_full = os.path.join(root, claims_name)
    mp_obj, tests = read_map(root, posix(a["map"]))
    kbs = map_known_bad(mp_obj)
    try:
        bound = {"claims": sha256_path(claims_full),
                 "tests": {t: sha256_path(os.path.join(root, t)) for t in tests},
                 "fixtures": {k: sha256_path(os.path.join(root, k)) for k in kbs}}
    except OSError as e:
        raise Refuse("inputs_missing", getattr(e, "filename", "") and posix(os.path.relpath(e.filename, root)) or "bound file")
    r = j["recheck"]
    entries = r["entries"]
    contradicts = [e["claim"] for e in entries if e["verdict"] == "CONTRADICTS"]
    invented = [e["claim"] for e in entries if e["verdict"] == "INVENTED"]
    toothless = [e["claim"] for e in entries if e["test_can_say_no"] is False]
    eq = j["equivalents"]
    if eq is None:
        equivalents = None
        judged_now = set()
        surv_names = []
    else:
        surv_names = [s["mutant"] for s in eq["survivors"]]
        judged_names = surv_names + [s["mutant"] for s in eq["equivalent"]]
        equivalents = {"checked": eq["checked"], "survivors": surv_names, "judged": judged_names,
                       "details": {s["mutant"]: {"input": s["input"], "breaks": s["breaks"],
                                                 "kill_row": s["kill_row"]} for s in eq["survivors"]}}
        judged_now = set(judged_names)
    carried = carry_forward(a, root, mp_obj, set(e["claim"] for e in entries), judged_now)
    obj = {"schema": FACTS_SCHEMA, "slug": a["slug"], "models": j["models"], "independence_ok": j["independence_ok"],
           "recheck": {"changed": r["changed"], "entries": len(entries), "contradicts": contradicts,
                       "invented": invented, "toothless": toothless},
           "equivalents": equivalents, "bound": bound, "carried": carried}
    data = canonical(obj)
    path = os.path.join(root, a["facts"])
    folder = os.path.dirname(path)
    if not os.path.isdir(folder):
        raise Refuse("usage", f"the folder of --facts does not exist: {posix(os.path.relpath(folder, root))}")
    fd, tmp = tempfile.mkstemp(prefix=".tg-facts-", dir=folder)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        try:
            mode = stat.S_IMODE(os.stat(path).st_mode)
        except OSError:
            mode = 0o644
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return {"ok": True, "exit": 0, "phase": "facts", "path": a["facts"], "models": j["models"],
            "contradicts": contradicts, "invented": invented, "toothless": toothless, "survivors": surv_names,
            "sha256": sha256_bytes(data)}


def carry_forward(a, root, mp_obj, judged_claims, judged_mutants):
    base = a.get("base")
    facts_rel = posix(a["facts"])
    data = None
    if base is not None:
        rc, _, _ = git(root, "rev-parse", "--verify", "--quiet", base + "^{commit}")
        if rc != 0:
            raise Refuse("base_unknown", f"--base {base} names no commit")
        rc, out, err = git(root, "cat-file", "-e", f"{base}:{facts_rel}")
        if rc == 0:
            rc, out, err = git(root, "show", f"{base}:{facts_rel}")
            if rc != 0:
                raise Refuse("git_failed", "git show failed")
            data = out
    else:
        full = os.path.join(root, a["facts"])
        if os.path.isfile(full):
            try:
                with open(full, "rb") as fh:
                    data = fh.read()
            except OSError:
                data = None
    empty = {"contradicts": [], "toothless": [], "survivors": [], "details": {}}
    if data is None:
        return empty
    e = is_utf8_json_object(data)
    if e is None or valid_facts(e):
        raise Refuse("facts_invalid", "the earlier facts file is no valid facts file")
    pat = None
    idp = mp_obj.get("id_pattern")
    if isinstance(idp, str):
        try:
            pat = re.compile(idp)
        except re.error:
            pat = None
    mclaims = mp_obj["claims"]

    def gone(name):
        return pat is not None and pat.fullmatch(name) is not None and name not in mclaims

    def merged(first, second):
        return uniq_keep(list(first) + list(second))

    er, ec = e["recheck"], e["carried"]
    contradicts = [n for n in merged(er["contradicts"], ec["contradicts"]) if not gone(n) and n not in judged_claims]
    toothless = [n for n in merged(er["toothless"], ec["toothless"]) if not gone(n) and n not in judged_claims]
    eqs = e["equivalents"]
    surv_src = (eqs["survivors"] if eqs is not None else [])
    survivors = [n for n in merged(surv_src, ec["survivors"]) if not gone(n) and n not in judged_mutants]
    details = {}
    for n in survivors:
        if eqs is not None and n in eqs["details"]:
            details[n] = eqs["details"][n]
        elif n in ec["details"]:
            details[n] = ec["details"][n]
    return {"contradicts": contradicts, "toothless": toothless, "survivors": survivors, "details": details}


# ---- review -------------------------------------------------------------------------------------------------------------
def fold_eq(x, y):
    x, y = x.strip().lower(), y.strip().lower()
    return x in y or y in x


def read_facts(root, name):
    """(object, None) | (None, 'facts_missing') | (None, 'facts_invalid')."""
    full = os.path.join(root, name)
    if not os.path.isfile(full):
        return None, "facts_missing"
    try:
        with open(full, "rb") as fh:
            data = fh.read()
    except OSError:
        return None, "facts_missing"
    obj = is_utf8_json_object(data)
    if obj is None or valid_facts(obj):
        return None, "facts_invalid"
    return obj, None


def stale_paths(root, facts, claims_name, mp_obj):
    stale = []
    cfull = os.path.join(root, claims_name)
    b = facts["bound"]
    if not os.path.isfile(cfull) or sha256_path(cfull) != b["claims"]:
        stale.append(claims_name)
    tests = set()
    for row in mp_obj["claims"].values():
        tests.update(posix(t) for t in row.get("tests", []))
    kbs = set(map_known_bad(mp_obj))
    for kind, named in (("tests", tests), ("fixtures", kbs)):
        bound = b[kind]
        for p in sorted(named | set(bound)):
            full = os.path.join(root, p)
            if p not in named or p not in bound:
                stale.append(p)
            elif not os.path.isfile(full) or sha256_path(full) != bound[p]:
                stale.append(p)
    return sorted(set(stale))


def do_review(a):
    root = a["root"]
    expand_and_compare("review", root, a)
    mp_obj, _ = read_map(root, posix(a["map"]))
    facts, why = read_facts(root, a["facts"])
    if why:
        return {"ok": False, "exit": 1, "phase": "review", "findings": {why: True}}
    models = facts["models"]
    findings = {}
    stale = stale_paths(root, facts, posix(a["claims"]), mp_obj)
    if stale:
        findings["facts_stale"] = stale
    r = facts["recheck"]
    if r["contradicts"]:
        findings["recheck_contradicts"] = list(r["contradicts"])
    if r["toothless"]:
        findings["recheck_toothless"] = list(r["toothless"])
    eq = facts["equivalents"]
    if eq is None:
        findings["judge_missing"] = True
    elif eq["survivors"]:
        findings["judge_survivors"] = list(eq["survivors"])
    c = facts["carried"]
    if c["contradicts"] or c["toothless"] or c["survivors"]:
        findings["carried_findings"] = {"contradicts": list(c["contradicts"]), "toothless": list(c["toothless"]),
                                        "survivors": list(c["survivors"])}
    parts = models["review"].split("+")
    mc, mt, mk = models["claims"], models["tests"], models["recheck"]
    me = models["equivalents"]
    for p in parts:
        if fold_eq(p, mc):
            findings.setdefault("review_equals_claims", []).append({"review": p, "claims": mc})
        if fold_eq(p, mt):
            findings.setdefault("review_equals_tests", []).append({"review": p, "tests": mt})
    for p in parts:
        if fold_eq(mk, p):
            findings.setdefault("recheck_equals_review", []).append({"recheck": mk, "review": p})
    if fold_eq(mk, mt):
        findings["recheck_equals_tests"] = {"recheck": mk, "tests": mt}
    if me is not None:
        for p in parts:
            if fold_eq(me, p):
                findings.setdefault("judge_equals_review", []).append({"equivalents": me, "review": p})
        if fold_eq(me, mt):
            findings["judge_equals_tests"] = {"equivalents": me, "tests": mt}
    ex = 1 if findings else 0
    return {"ok": ex == 0, "exit": ex, "phase": "review", "models": dict(models), "findings": findings,
            "invented": list(r["invented"])}


# ---- handoff ------------------------------------------------------------------------------------------------------------
def do_handoff(a):
    root = a["root"]
    expand_and_compare("handoff", root, a)
    mp_name = posix(a["map"])
    mp_obj, tests = read_map(root, mp_name)
    words = runner_words(a["test-command"])
    if not is_git_tree(root):
        raise Refuse("not_a_repo", root)
    path = tool_path(CHECK_HANDOFF, "check_handoff.py")
    hfull = os.path.join(root, a["handoff"])
    rc, out, err = run([sys.executable, "-I", path, "--root", root, hfull], cwd=root, check_tool="check_handoff.py")
    if err.strip():
        note(err.decode("utf-8", "replace")[-400:])
    chk = None
    try:
        chk = json.loads(out.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        chk = None
    if rc not in (0, 1) or not isinstance(chk, dict):
        raise Refuse("check_handoff_failed", f"exit {rc}; "
                     + (str(chk.get("error"))[:200] if isinstance(chk, dict) and chk.get("error")
                        else "no usable JSON"))
    ho = None
    try:
        with open(hfull, "rb") as fh:
            ho = is_utf8_json_object(fh.read())
    except OSError:
        ho = None
    if ho is None:
        raise Refuse("check_handoff_failed", "the handoff file is no JSON object")
    findings = {}
    fx = chk.get("fixtures")
    if fx == "unlocked" or ho.get("version") != 2:
        findings["handoff_unlocked"] = True
    changed_bad = (chk.get("ok") is not True or chk.get("claims_map") != "ok" or fx != "ok")
    if fx != "unlocked" and ho.get("version") == 2 and changed_bad or (fx == "unlocked" or ho.get("version") != 2) and (
            chk.get("edited") or chk.get("missing") or chk.get("added")):
        hc = {"edited": list(chk.get("edited") or []), "missing": list(chk.get("missing") or [])}
        if "added" in chk:
            hc["added"] = list(chk.get("added") or [])
        findings["handoff_changed"] = hc
    elif changed_bad and not findings.get("handoff_unlocked"):
        findings["handoff_changed"] = {"edited": list(chk.get("edited") or []), "missing": list(chk.get("missing") or [])}
    # paths
    cm = ho.get("claims_map")
    cm_path = cm.get("path") if isinstance(cm, dict) else None
    tf = ho.get("test_files")
    tf_paths = set()
    if isinstance(tf, list):
        for t in tf:
            p = t.get("path") if isinstance(t, dict) else t
            if isinstance(p, str):
                tf_paths.add(posix(p))
    paths_bad = {}
    if not isinstance(ho.get("claims_path"), str) or posix(ho["claims_path"]) != posix(a["claims"]):
        paths_bad["claims_path"] = {"handoff": ho.get("claims_path"), "gate": a["claims"]}
    if not isinstance(cm_path, str) or posix(cm_path) != mp_name:
        paths_bad["claims_map"] = {"handoff": cm_path, "gate": a["map"]}
    if tf_paths != set(tests):
        paths_bad["test_files"] = {"only_in_handoff": sorted(tf_paths - set(tests)),
                                   "only_in_map": sorted(set(tests) - tf_paths)}
    if paths_bad:
        findings["handoff_paths"] = paths_bad
    hcmd = ho.get("test_command")
    if not isinstance(hcmd, str) or hcmd.strip() != a["test-command"].strip():
        findings["test_command_mismatch"] = {"handoff": hcmd, "gate": a["test-command"]}
    # authors vs the facts' models
    facts, why = read_facts(root, a["facts"])
    if facts is not None:
        ab = ho.get("authored_by")
        mism = {}
        for role in ("claims", "tests", "review"):
            hv = ab.get(role) if isinstance(ab, dict) else None
            fv = facts["models"][role]
            if not isinstance(hv, str) or hv.strip() != fv.strip():
                mism[role] = {"handoff": hv, "facts": fv}
        if mism:
            findings["authored_by_mismatch"] = mism
    else:
        findings[why] = True
    sc = Scratch()
    try:
        copy = sc.mk("truth-gate-")
        make_copy(root, copy)
        m = measure(copy, words)
    finally:
        sc.close()
    findings.update(m["findings"])
    h_ids = ho.get("test_ids")
    h_ids = [x for x in h_ids if isinstance(x, str)] if isinstance(h_ids, list) else []
    base = ho.get("baseline")
    h_fail = base.get("failing") if isinstance(base, dict) else []
    h_fail = [x for x in h_fail if isinstance(x, str)] if isinstance(h_fail, list) else []
    if set(h_ids) != set(m["ids"]) or set(h_fail) != set(m["failing"]):
        only_h = [x for x in uniq_keep(h_ids + h_fail) if x not in set(m["ids"]) and x not in set(m["failing"])]
        only_h = uniq_keep([x for x in h_ids if x not in set(m["ids"])]
                           + [x for x in h_fail if x not in set(m["failing"])])
        only_r = uniq_keep([x for x in m["ids"] if x not in set(h_ids)]
                           + [x for x in m["failing"] if x not in set(h_fail)])
        findings["ids_differ"] = {"only_in_handoff": cut_list(only_h), "only_in_run": cut_list(only_r)}
    ex = 1 if findings else 0
    return {"ok": ex == 0, "exit": ex, "phase": "handoff", "findings": findings,
            "counts": {"collected": len(m["ids"]), "failing": len(m["failing"])}}


# ---- inputs -----------------------------------------------------------------------------------------------------------
def do_inputs(argv):
    if not argv or argv[0] not in PHASES:
        raise Refuse("usage", "inputs needs one of claim, test, review, handoff")
    p = argv[0]
    table = {k: "one" for k in INPUTS_FLAGS[p]}
    a = parse_flags(argv[1:], table, "inputs " + p)
    need_flags(a, REQUIRED["inputs"] + IL_NEEDS[p], "inputs " + p)
    root = check_root(a)
    names = il(p, root, a)
    return {"ok": True, "exit": 0, "phase": "inputs", "for": p, "inputs": names}


# ---- plan -------------------------------------------------------------------------------------------------------------
def tracked_dirty(root, exempt):
    """Tracked files modified (staged or not) outside .truth/ and the exempt report names."""
    rc, out, err = git(root, "status", "--porcelain=v1", "-z", "--untracked-files=no")
    if rc != 0:
        raise Refuse("not_a_repo", root)
    parts = out.split(b"\0")
    dirty = []
    i = 0
    while i < len(parts):
        ent = parts[i]
        i += 1
        if len(ent) < 4:
            continue
        xy, path = ent[:2], os.fsdecode(ent[3:])
        if xy[0:1] in (b"R", b"C") or xy[1:2] in (b"R", b"C"):
            i += 1  # the old name follows
        if path.startswith(".truth/") or exempt(path):
            continue
        dirty.append(path)
    return dirty


def do_plan(a):
    root = check_root(a)
    slug = a["slug"]
    if not SLUG_RE.fullmatch(slug):
        raise Refuse("usage", "--slug is no valid slug")
    if not is_git_tree(root):
        raise Refuse("not_a_repo", root)
    rc, out, _ = git(root, "rev-parse", "--show-toplevel")
    if rc != 0 or os.path.realpath(out.decode("utf-8", "replace").strip()) != os.path.realpath(root):
        raise Refuse("not_top_level", root)
    rc, out, _ = git(root, "symbolic-ref", "-q", "HEAD")
    if rc != 0:
        raise Refuse("detached_head", "HEAD points at no branch")
    ref = out.decode("utf-8", "replace").strip()
    branch = ref[len("refs/heads/"):] if ref.startswith("refs/heads/") else ref
    report = f"docs/inspections/{slug}-spec-inspection.md"
    if tracked_dirty(root, lambda p: p == report):
        raise Refuse("tree_not_clean", "a tracked file has changes")
    rc, out, _ = git(root, "rev-parse", "HEAD")
    if rc != 0:
        raise Refuse("detached_head", "no commit")
    head = out.decode().strip()
    n = 1
    while True:
        cand = f"{slug}-{n}"
        taken = False
        for kind in ("claims", "tests", "review"):
            rc, _, _ = git(root, "show-ref", "--verify", "--quiet", f"refs/heads/truth/{cand}-{kind}")
            if rc == 0 or os.path.lexists(os.path.join(root, ".claude", "worktrees", f"truth-{cand}-{kind}")):
                taken = True
        if not taken:
            break
        n += 1
    return {"ok": True, "exit": 0, "phase": "plan", "branch": branch, "head": head, "child_slug": f"{slug}-{n}",
            "claims_model": claims_model(root, slug, a["spec"], a["claims"])}


def claims_model(root, slug, spec, claims):
    path = os.path.join(root, ".truth", "ledger.jsonl")
    best = None
    try:
        with open(path, "rb") as fh:
            lines = fh.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return None
    for line in lines:
        try:
            rec = json.loads(line)
        except ValueError:
            continue
        if not isinstance(rec, dict) or rec.get("op") != "gate" or rec.get("stage") != "claim" \
                or rec.get("slug") != slug or not isinstance(rec.get("id"), int):
            continue
        if best is None or rec["id"] > best["id"]:
            best = rec
    if best is None or best.get("status") != "pass":
        return None
    model = best.get("model")
    if not isinstance(model, str) or model.strip() == "":
        return None
    try:
        rows = json.loads(best.get("inputs") or "[]")
        got = {posix(r["path"]): r["sha256"] for r in rows}
    except (ValueError, KeyError, TypeError):
        return None
    if set(got) != {posix(spec), posix(claims)}:
        return None
    for p, sha in got.items():
        full = os.path.join(root, p)
        if not os.path.isfile(full) or sha256_path(full) != sha:
            return None
    return model


# ---- adopt ------------------------------------------------------------------------------------------------------------
def do_adopt(a):
    root = check_root(a)
    if ("facts" in a) != ("facts-sha" in a):
        raise Refuse("usage", "--facts and --facts-sha come as a pair")
    if "facts-sha" in a and a["facts-sha"].strip() == "":
        raise Refuse("usage", "--facts-sha is blank")
    if "facts" in a and not real_in(root, os.path.join(root, a["facts"])):
        raise Refuse("inputs_outside", a["facts"])
    if not is_git_tree(root):
        raise Refuse("not_a_repo", root)
    branch = a["branch"]
    rc, out, _ = git(root, "symbolic-ref", "-q", "HEAD")
    if rc != 0:
        raise Refuse("detached_head", "HEAD points at no branch")

    def exempt(p):
        return p.startswith("docs/inspections/") and "/" not in p[len("docs/inspections/"):] \
            and p.endswith("-spec-inspection.md")

    if tracked_dirty(root, exempt):
        raise Refuse("tree_not_clean", "a tracked file has changes")
    rc, out, _ = git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}^{{commit}}")
    if rc != 0:
        if a.get("allow-missing"):
            return {"ok": True, "exit": 0, "phase": "adopt", "adopted": False}
        raise Refuse("branch_missing", branch)
    tip = out.decode().strip()
    rc, _, _ = git(root, "merge-base", "--is-ancestor", "HEAD", tip)
    if rc != 0:
        raise Refuse("not_fast_forward", branch)
    rc, out, err = git(root, "diff", "--name-only", "--no-renames", "-z", "HEAD", tip)
    if rc != 0:
        raise Refuse("git_failed", "git diff failed")
    changed = [os.fsdecode(n) for n in out.split(b"\0") if n]
    realroot = os.path.realpath(root)
    prot_dirs = []
    for d in a.get("scripts-dir", []):
        full = os.path.realpath(os.path.join(root, d))
        if full == realroot or full.startswith(realroot + os.sep):
            prot_dirs.append(full)
    for d in [HERE] + TOOL_DIRS:
        full = os.path.realpath(d)
        if full.startswith(realroot + os.sep):
            prot_dirs.append(full)
    for p in changed:
        parent = os.path.realpath(os.path.join(root, os.path.dirname(p)))
        name = os.path.basename(p)
        if re.fullmatch(r"test_.*\.py", name):
            continue
        for d in prot_dirs:
            if parent == d or parent.startswith(d + os.sep):
                raise Refuse("scripts_changed", p)
    protect = {in_root(root, p) for p in a.get("protect", [])}
    for p in changed:
        if posix(p) in protect:
            raise Refuse("spec_changed", p)
    if "facts" in a:
        f = in_root(root, a["facts"])
        want = a["facts-sha"].strip()
        at_b = blob_sha(root, tip, f)
        if want == "none":
            ref = blob_sha(root, "HEAD", f)
        else:
            ref = want
        if at_b != ref:
            raise Refuse("facts_changed", f)
    # a path B changes that exists locally as an untracked or ignored file: never moved over
    for p in changed:
        full = os.path.join(root, p)
        if os.path.lexists(full):
            rc, _, _ = git(root, "ls-files", "--error-unmatch", "--", p)
            if rc != 0:
                rc2, _, _ = git(root, "cat-file", "-e", f"{tip}:{p}")
                if rc2 == 0:
                    raise Refuse("local_file_in_the_way", p)
    rc, out, err = git(root, "merge", "--ff-only", "--quiet", tip)
    if rc != 0:
        raise Refuse("merge_refused", err.decode("utf-8", "replace").strip().splitlines()[0][:200]
                     if err.strip() else "git merge refused")
    return {"ok": True, "exit": 0, "phase": "adopt", "adopted": True}


def blob_sha(root, rev, path):
    rc, _, _ = git(root, "cat-file", "-e", f"{rev}:{path}")
    if rc != 0:
        return None
    rc, out, _ = git(root, "show", f"{rev}:{path}")
    return sha256_bytes(out) if rc == 0 else None


# ---- drive ------------------------------------------------------------------------------------------------------------
DRIVE_OWN = {"root": "one", "slug": "one", "facts": "one", "map": "one", "timeout": "one", "force": "switch",
             "resume-only": "switch"}
CHECKER_TABLE = {"claim": CLAIM_FLAGS, "test": TEST_FLAGS, "review": REVIEW_FLAGS, "handoff": HANDOFF_FLAGS}


def drive_refuse(msg, **extra):
    obj = {"ok": False, "exit": 2, "phase": "drive", "error": "usage: " + msg}
    obj.update(extra)
    return obj


def do_drive(argv):
    if not argv or argv[0] not in PHASES:
        raise Answer(drive_refuse("drive needs one of claim, test, review, handoff first"))
    p = argv[0]
    table = {k: v for k, v in CHECKER_TABLE[p].items() if k != "input"}
    table.update(DRIVE_OWN)
    try:
        a = parse_flags(argv[1:], table, "drive " + p)
        need = ["root", "slug", "facts"] + (["map"] if p != "claim" else [])
        need_flags(a, need, "drive " + p)
        if "claims" not in a:
            raise Refuse("usage", f"drive {p} needs --claims")
        if "spec" not in a:
            raise Refuse("usage", f"drive {p} needs --spec")
        if p in ("test", "handoff") and "test-command" not in a:
            raise Refuse("usage", f"drive {p} needs --test-command")
        if p == "handoff" and "handoff" not in a:
            raise Refuse("usage", "drive handoff needs --handoff")
        if a.get("resume-only") and a.get("force"):
            raise Refuse("usage", "--resume-only and --force exclude each other")
        if not SLUG_RE.fullmatch(a["slug"]):
            raise Refuse("usage", "--slug is no valid slug")
        if "timeout" in a and not re.fullmatch(r"[1-9][0-9]*", a["timeout"]):
            raise Refuse("usage", "--timeout is no positive integer")
        if "timeout" in a and not math.isfinite(float(a["timeout"])):
            raise Refuse("usage", "--timeout is too large to read as seconds")
        root = check_root(a)
    except Refuse as e:
        raise Answer(drive_refuse(e.detail or e.token))
    mode = "resume-only" if a.get("resume-only") else "checker"
    try:
        names = il(p, root, dict(a, **({} if p != "claim" else {})))
        model = None
        if mode == "checker":
            facts = None
            full = os.path.join(root, a["facts"])
            if not real_in(root, full):
                raise Refuse("inputs_outside", a["facts"])
            if os.path.isfile(full):
                try:
                    with open(full, "rb") as fh:
                        o = is_utf8_json_object(fh.read())
                except OSError:
                    o = None
                if o is not None and not valid_facts(o):
                    facts = o
            fresh_claims = facts is not None and os.path.isfile(os.path.join(root, a["claims"])) \
                and facts["bound"]["claims"] == sha256_path(os.path.join(root, a["claims"]))
            if p == "claim":
                if not fresh_claims:
                    raise Refuse("claims_author_unknown", "no valid facts bound to this claims doc")
                model = facts["models"]["claims"].strip()
            elif p in ("test", "review") and facts is not None:
                mp_obj, _ = read_map(root, posix(a["map"]))
                if not stale_paths(root, facts, posix(a["claims"]), mp_obj):
                    model = facts["models"]["tests" if p == "test" else "review"].strip()
    except Refuse as e:
        raise Answer(drive_refuse_after(e, a, p, mode))
    cmd = [sys.executable, "-I", GATE_PHASE, "--repo", root, "--slug", a["slug"], "--stage", p]
    for n in names:
        cmd += ["--input", n]
    if mode == "resume-only":
        cmd += ["--resume-only"]
    else:
        cmd += ["--timeout", a.get("timeout", "1200" if p in ("test", "handoff") else "600")]
        if a.get("force"):
            cmd += ["--force"]
        if model is not None:
            cmd += ["--model", model]
        cmd += ["--", "python3", "-I", SELF, p]
        for k, v in a.items():
            if k in CHECKER_TABLE[p] and k not in ("input",) and k != "root":
                cmd += ["--" + k, v]
        cmd += ["--root", root]
        for n in names:
            cmd += ["--input", n]
    p_ = subprocess.run(cmd, cwd=root, env=clean_env(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE)
    if p_.stderr:
        try:
            sys.stderr.buffer.write(p_.stderr)
        except Exception:
            pass
    sys.stdout.buffer.write(p_.stdout)
    sys.stdout.buffer.flush()
    raise SystemExit(p_.returncode)


def drive_refuse_after(e, a, p, mode):
    obj = {"ok": False, "exit": 2, "phase": "drive", "error": f"{e.token}: {e.detail}", "slug": a.get("slug"),
           "stage": p, "mode": mode}
    return obj


# ---- the one subcommand table -------------------------------------------------------------------------------------------
def make_checker(phase, table, fn):
    def call(argv):
        a = parse_flags(argv, table, phase)
        need_flags(a, REQUIRED[phase], phase)
        check_root(a)
        if "input" in a:
            for flag in IL_NEEDS[phase]:
                if flag not in a:
                    raise Refuse("usage", f"--input needs --{flag}")
        return fn(a)
    return call


def make_simple(phase, table, fn):
    def call(argv):
        a = parse_flags(argv, table, phase)
        need_flags(a, REQUIRED[phase], phase)
        check_root(a)
        return fn(a)
    return call


SUBCOMMANDS = {
    "claim": make_checker("claim", CLAIM_FLAGS, do_claim),
    "test": make_checker("test", TEST_FLAGS, do_test),
    "review": make_checker("review", REVIEW_FLAGS, do_review),
    "handoff": make_checker("handoff", HANDOFF_FLAGS, do_handoff),
    "inputs": do_inputs,
    "facts": make_simple("facts", FACTS_FLAGS, do_facts),
    "plan": make_simple("plan", PLAN_FLAGS, do_plan),
    "adopt": make_simple("adopt", ADOPT_FLAGS, do_adopt),
    "drive": do_drive,
}


def emit(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()
    return obj["exit"]


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    sub = argv[0] if argv else ""
    try:
        fn = SUBCOMMANDS.get(sub)
        if fn is None:
            raise Refuse("usage", "no subcommand" if not argv else f"unknown subcommand {sub!r}")
        obj = fn(argv[1:])
        return emit(obj)
    except Answer as e:
        return emit(e.obj)
    except Refuse as e:
        note(f"{e.token}: {e.detail}")
        obj = {"ok": False, "exit": 2, "phase": sub if sub in SUBCOMMANDS else sub or "truth_gate",
               "error": f"{e.token}: {e.detail}"}
        return emit(obj)
    except SystemExit:
        raise
    except Exception as e:  # never a traceback
        note(f"internal_error: {type(e).__name__}: {e}")
        return emit({"ok": False, "exit": 2, "phase": sub or "truth_gate",
                     "error": f"internal_error: {type(e).__name__}: {e}"})


if __name__ == "__main__":
    sys.exit(main())
