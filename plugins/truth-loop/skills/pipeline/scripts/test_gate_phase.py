"""Tests for gate_phase.py — the phase driver (truth-loop v2, build step 7, first slice).

Claims: docs/specs/gate-phase-claims.md, C-GATE-01 … C-GATE-26. Each test names its claim in the test name and
carries an `@claim` tag in its docstring; known-bad fixtures sit at fixtures/known-bad/C-GATE-<nn>.json and drive
the parametrized cases below (claims §5 names the verbs they use).

Evidence floor (claims §0.6): every driver run is a separate `[sys.executable, "-I", SCRIPT, …]` subprocess
launched from an empty directory under tmp_path, with HOME and XDG_CACHE_HOME pointed at other empty directories;
every assertion reads the exit code AND the stdout JSON parsed whole AND, for row claims, the jsonl bytes and the
sqlite `gate` table read back by the test itself. Expected hashes, rows, byte counts and TREE(G) come from the
fixture bytes the test wrote (R17); oracle rows and resume answers come from `ledger.py` run as its own
`python3 -I` subprocess. Nothing here imports the driver or ledger.py in-process.

Red today: gate_phase.py and pipeline.workflow.js do not exist yet, so every test that runs or reads them fails on
`os.path.isfile(SCRIPT)` first (the missing-script trap of §0.6: `python3 -I <missing>` also exits 2 with an empty
stdout, so no refusal case trusts the exit code alone). Tests whose docstring says `GREEN-TODAY: ledger.py oracle
only` (or a self-check of a static walk against a sample text) pass today; each sits beside driver cases under the
same claim and never stands alone.

Overrides, for the mutation sweep of claims §2 only: GATE_PHASE_SCRIPT=<path to a mutated copy of the driver> and
GATE_PHASE_WORKFLOW=<path to a mutated copy of the workflow>. The driver copy should keep the name gate_phase.py
(the usage text names it) and its directory must hold `ledger.py` beside it (the driver imports its sibling).
"""
import ast
import hashlib
import json
import os
import pathlib
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import time
import types

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.environ.get("GATE_PHASE_SCRIPT") or os.path.join(HERE, "gate_phase.py")
WORKFLOW = os.environ.get("GATE_PHASE_WORKFLOW") or os.path.join(HERE, "pipeline.workflow.js")
LEDGER = os.path.join(HERE, "ledger.py")
SPEC_CHECK = os.path.join(HERE, "spec_check.py")
PLUGIN = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FIX = os.path.join(PLUGIN, "fixtures", "known-bad")
PLUGIN_LEDGER = os.path.join(PLUGIN, ".truth", "ledger.jsonl")
PY = sys.executable
PYBASE = os.path.basename(PY)
TIMEOUT = 60  # seconds per subprocess; a hang is a red, never a wait

K12 = frozenset({"ok", "exit", "slug", "stage", "skipped", "status", "row_id", "input_hash", "inputs", "checker",
                 "resume", "report_bytes"})
CHECKER_KEYS = frozenset({"argv", "exit", "stdout_bytes", "stderr_bytes", "seconds"})
# Revision 2 (claims Q18 retire): K12 and CHECKER_KEYS stay the round-1 sets the lane files build on; every
# whole-object key-set check below reads K13 (R-GATE-05: the twelve + `mode`) and, for a checker object,
# CHECKER_KEYS_R2 (R-GATE-04: + `name`).
K13 = K12 | {"mode"}
CHECKER_KEYS_R2 = CHECKER_KEYS | {"name"}
MODES = ("checker", "inspection", "resume-only")
PY_INTERPRETER = re.compile(r"python(?:3(?:\.[0-9]+)?)?(?:\.exe)?")  # R-GATE-11 / Q17: exact, case-sensitive
ROW_KEYS = frozenset({"op", "id", "slug", "stage", "checker", "status", "input_hash", "inputs", "report", "model", "at"})
SQLITE_COLS = ["id", "slug", "stage", "checker", "status", "input_hash", "inputs", "report", "model", "at"]
TOKEN = re.compile(r"^[a-z_]+$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
SPEC_TEXT = "# Acme spec\n\nbody\n"
DESIGN_TEXT = "# Acme design\n"
DEFAULT_INPUTS = ["docs/acme-spec.md", "docs/acme-design.md"]
DEFAULT_FLAGS = ["--stage", "spec", "--input", "docs/acme-spec.md", "--input", "docs/acme-design.md"]
OK = [PY, "-c", "print('{\"ok\": true}')"]
BAD1 = [PY, "-c", "import sys; print('{}'); sys.exit(1)"]
# re-pinned by the round-5 retire commit (claims 0.8 round-5 carry rule, R-GATE-07 K-7): a stating report, the locked
# text `fine\n` behind the line `verdict: pass` and one newline
INSPECTION_PASS = {"model": "opus", "independent_of": "fable", "status": "pass", "report_text": "verdict: pass\nfine\n"}
SENTINEL_TOP = {"hit", "late"}  # the two sentinel files a stub may create under G; TREE(G) leaves them out
PLACEHOLDER = re.compile(r"\$(REALREPO|REPO|PYBASE|PY|SENTINEL|LATE|OUTSIDE)")


# ---- fixtures ------------------------------------------------------------------------------------------
def fixture(cid):
    with open(os.path.join(FIX, f"{cid}.json"), encoding="utf-8") as f:
        return json.load(f)


def cases(cid):
    return fixture(cid)["cases"]


def live_cases(cid):
    """The cases revision 2 keeps here: a case marked `superseded` names the lane test that carries it (claims Q18)."""
    return [c for c in cases(cid) if "superseded" not in c]


def case_ids(c):
    return c["name"]


# ---- oracle arithmetic (claims 0.1 / 0.5), computed here from bytes, never read from a script -----------------
def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_path(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def rel_inputs(repo, inputs):
    """Claims 0.1: each --input value as the rel path the driver must derive (relative joins to R, absolute stays)."""
    root = os.path.abspath(repo)
    out = []
    for p in inputs:
        full = p if os.path.isabs(p) else os.path.join(root, p)
        out.append(os.path.relpath(full, root))
    return out


def oracle_inputs(repo, inputs):
    """The 0.1 digest and rows from the bytes on disk (ledger.py's formula, computed here). (None, None) when an
    input is not a regular file."""
    root = os.path.abspath(repo)
    rows = []
    for rel in sorted(set(rel_inputs(repo, inputs))):
        if rel == "." or rel.startswith(".."):
            return None, None
        full = os.path.join(root, rel)
        if not os.path.isfile(full):
            return None, None
        rows.append({"path": rel, "sha256": sha256_path(full)})
    digest = sha256_bytes("\n".join(f"{r['path']} {r['sha256']}" for r in rows).encode("utf-8"))
    return digest, rows


HASH0 = "0" * 64  # claims 0.7: sixty-four `0` characters


def stamp_of(repo, names):
    """STAMP(R, names) of claims 0.7: sha256 hex of, per name in order, the decimal st_ctime_ns of the name itself
    (os.lstat) and of the file it reaches (os.stat), each followed by a newline."""
    root = os.path.abspath(repo)
    text = ""
    for n in names:
        full = os.path.join(root, n)
        text += f"{os.lstat(full).st_ctime_ns}\n{os.stat(full).st_ctime_ns}\n"
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def expect_values(repo, inputs):
    """The two values an inspection line carries under R-GATE-01 (j) (revision 7): the 0.1 digest and STAMP of the
    inputs as they sit on disk when the line is built, computed here; HASH0 for both when an input is no readable
    regular file (tokens 1 and 2 stop such a run before the values are compared)."""
    try:
        digest, rows = oracle_inputs(repo, inputs)
    except OSError:
        return HASH0, HASH0
    if digest is None:
        return HASH0, HASH0
    return digest, stamp_of(repo, [r["path"] for r in rows])


def flag_inputs(flags):
    return [flags[i + 1] for i, f in enumerate(flags[:-1]) if f == "--input"]


def flag_value(flags, name):
    for i, f in enumerate(flags[:-1]):
        if f == name:
            return flags[i + 1]
    return None


def tree(repo):
    """TREE(G) of claims 0.5: {rel: (sha256, mode)} for regular files, symlinks as ("link", target), plus the sorted
    directory list; .truth/ and the two sentinel files are left out."""
    files, dirs = {}, []
    for d, subdirs, names in os.walk(repo):
        rel_d = os.path.relpath(d, repo)
        if rel_d == ".":
            subdirs[:] = [x for x in subdirs if x != ".truth"]
            names = [n for n in names if n not in SENTINEL_TOP and n != ".truth"]
        subdirs.sort()
        for s in subdirs:
            dirs.append(os.path.normpath(os.path.join(rel_d, s)))
        for n in names:
            full = os.path.join(d, n)
            rel = os.path.normpath(os.path.join(rel_d, n))
            st = os.lstat(full)
            if stat.S_ISLNK(st.st_mode):
                files[rel] = ("link", os.readlink(full))
            elif stat.S_ISREG(st.st_mode):
                files[rel] = (sha256_path(full), stat.S_IMODE(st.st_mode))
            else:
                files[rel] = ("other", st.st_mode)
    return files, sorted(dirs)


def input_mtimes(repo):
    docs = os.path.join(repo, "docs")
    out = {}
    if os.path.isdir(docs):
        for n in sorted(os.listdir(docs)):
            full = os.path.join(docs, n)
            if os.path.isfile(full) and not os.path.islink(full):
                out[n] = os.stat(full).st_mtime_ns
    return out


# ---- the two ledger stores, read by the test itself (E2) ------------------------------------------------------
def jsonl_path(repo):
    return os.path.join(repo, ".truth", "ledger.jsonl")


def db_path(repo):
    return os.path.join(repo, ".truth", "ledger.db")


def jsonl_bytes(repo):
    p = jsonl_path(repo)
    if not os.path.isfile(p):
        return None
    with open(p, "rb") as f:
        return f.read()


def jsonl_lines(repo):
    b = jsonl_bytes(repo)
    return [] if not b else b.decode("utf-8", "replace").splitlines(keepends=True)


def gate_records(repo):
    """(raw line, parsed record) for every jsonl line whose op is gate; non-JSON lines are skipped."""
    out = []
    for ln in jsonl_lines(repo):
        try:
            rec = json.loads(ln)
        except ValueError:
            continue
        if isinstance(rec, dict) and rec.get("op") == "gate":
            out.append((ln, rec))
    return out


def sqlite_gate_rows(repo):
    """Every gate row of the sqlite index, read-only, ordered by id; None when no db can be opened."""
    p = db_path(repo)
    if not os.path.isfile(p):
        return None
    try:
        con = sqlite3.connect(f"{pathlib.Path(p).as_uri()}?mode=ro", uri=True)
        try:
            cur = con.execute("SELECT " + ", ".join(SQLITE_COLS) + " FROM gate ORDER BY id")
            return [dict(zip(SQLITE_COLS, r)) for r in cur.fetchall()]
        finally:
            con.close()
    except sqlite3.Error:
        return None


def sqlite_gate_count(repo):
    rows = sqlite_gate_rows(repo)
    return None if rows is None else len(rows)


def strip_row(rec):
    return {k: v for k, v in rec.items() if k not in ("id", "at", "op")}


def stderr_text(p):
    return p.stderr.decode("utf-8", "replace")


# ---- ledger.py as the oracle: always its own `python3 -I` subprocess -----------------------------------------
def ledger_cli(repo, args, slug="acme", cwd=None):
    cmd = [PY, "-I", LEDGER, "--repo", repo] + (["--slug", slug] if slug else []) + list(args)
    return subprocess.run(cmd, cwd=cwd or repo, capture_output=True, timeout=TIMEOUT)


def ledger_json(repo, args, slug="acme", ok=(0,)):
    p = ledger_cli(repo, args, slug=slug)
    assert p.returncode in ok, (args, p.returncode, stderr_text(p)[-400:])
    return json.loads(p.stdout.decode("utf-8"))


def ledger_gate_row(repo, stage, status, checker, inputs, report, model=None, slug="acme"):
    """One `ledger.py gate` row (exit 0 for pass, 1 for fail). Returns the printed row."""
    args = ["gate", "--stage", stage, "--checker", checker, "--status", status]
    for p in inputs:
        args += ["--input", p]
    args += ["--report", report]
    if model is not None:
        args += ["--model", model]
    return ledger_json(repo, args, slug=slug, ok=(0,) if status == "pass" else (1,))


def ledger_resume(repo, stage, inputs, slug="acme"):
    args = ["resume", "--stage", stage]
    for p in inputs:
        args += ["--input", p]
    return ledger_json(repo, args, slug=slug)


def write_file(path, text, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    if mode is not None:
        os.chmod(path, int(mode, 8) if isinstance(mode, str) else mode)


def make_repo(path):
    write_file(os.path.join(path, "docs", "acme-spec.md"), SPEC_TEXT)
    write_file(os.path.join(path, "docs", "acme-design.md"), DESIGN_TEXT)
    return path


def mkdir(path):
    os.makedirs(path, exist_ok=True)
    return path


class Site:
    """One test's world under tmp_path: the repo G (claims 0.5) and the empty directories the driver must leave
    alone (launch cwd, an unrelated cwd, HOME, XDG_CACHE_HOME), plus a holder for inspection report files and
    for the resume-oracle copies of G."""

    def __init__(self, base):
        self.base = str(base)
        self.repo = make_repo(os.path.join(self.base, "repo"))
        self.cwd = mkdir(os.path.join(self.base, "cwd"))
        self.elsewhere = mkdir(os.path.join(self.base, "elsewhere"))
        self.home = mkdir(os.path.join(self.base, "home"))
        self.xdg = mkdir(os.path.join(self.base, "xdg"))
        self.insp = mkdir(os.path.join(self.base, "insp"))
        self.oracle_dir = mkdir(os.path.join(self.base, "oracle"))
        self.sentinel = os.path.join(self.repo, "hit")
        self.late = os.path.join(self.repo, "late")
        self.vars = {"REALREPO": os.path.realpath(self.repo), "REPO": self.repo, "PYBASE": PYBASE, "PY": PY,
                     "SENTINEL": self.sentinel, "LATE": self.late, "OUTSIDE": self.base}
        self._n = 0

    # -- paths and placeholders --
    def path(self, rel):
        return os.path.join(self.repo, rel)

    def expand(self, v):
        if isinstance(v, str):
            return PLACEHOLDER.sub(lambda m: self.vars[m.group(1)], v)
        if isinstance(v, list):
            return [self.expand(x) for x in v]
        if isinstance(v, dict):
            return {k: self.expand(x) for k, x in v.items()}
        return v

    # -- fixture setup verbs (claims §5) --
    def apply_setup(self, step):
        if "write" in step:
            write_file(self.path(step["write"]), step["text"], step.get("mode", "0644"))
        elif "mkdir" in step:
            os.makedirs(self.path(step["mkdir"]), exist_ok=True)
        elif "touch" in step:
            p = self.path(step["touch"])
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "ab").close()
        elif "chmod" in step:
            os.chmod(self.path(step["chmod"]), int(step["mode"], 8))
        elif "ledger_gate" in step:
            g = step["ledger_gate"]
            ledger_gate_row(self.repo, g["stage"], g["status"], g.get("checker", "x"), g["inputs"],
                            g.get("report", "{}"), g.get("model"), slug=g.get("slug", "acme"))
        elif "ledger_item" in step:
            it = step["ledger_item"]
            ledger_json(self.repo, ["item", "--gate", str(it["gate"]), "--text", it["text"]])
        elif "append_bytes" in step:
            with open(self.path(step["append_bytes"]), "ab") as f:
                f.write(step["text"].encode("utf-8"))
        elif "symlink" in step:
            p = self.path(step["symlink"])
            os.makedirs(os.path.dirname(p), exist_ok=True)
            os.symlink(step["target"], p)
        elif "write_outside" in step:
            write_file(os.path.join(self.base, step["write_outside"]), step["text"])
        elif "append_fake_gate_line" in step:
            fake = step["append_fake_gate_line"]
            digest, rows = oracle_inputs(self.repo, DEFAULT_INPUTS)
            rec = {"op": "gate", "id": fake["id"], "slug": "acme", "stage": "spec", "checker": "x",
                   "status": fake["status"], "input_hash": digest, "inputs": json.dumps(rows), "report": "{}",
                   "model": None, "at": "2000-01-01T00:00:00"}
            with open(jsonl_path(self.repo), "ab") as f:
                f.write((json.dumps(rec, sort_keys=True) + "\n").encode("utf-8"))
        else:
            raise AssertionError(f"unknown setup verb: {step}")

    # -- the driver command line --
    # Retire commit (round 5), claims round-4 row `inspection_flags`: an inspection line holds the six flags of
    # R-GATE-01 (j) (revision 7), so driver_cmd adds `--expect-input-hash` and `--expect-input-stamp` behind the four
    # flags below, with the values of the inputs on disk when the line is built (expect_values). A site that hands in
    # a PROBE's values itself (the round-4 CarrySite) sets INSPECT_EXPECT to False.
    INSPECT_EXPECT = True

    def inspection_flags(self, insp):
        out = ["--inspection"]
        if insp.get("model") is not None:
            out += ["--model", insp["model"]]
        if insp.get("independent_of") is not None:
            out += ["--independent-of", insp["independent_of"]]
        out += ["--status", insp["status"]]
        if not insp.get("omit_report_file"):
            if insp.get("report_missing"):
                path = os.path.join(self.insp, "never-written.txt")
            else:
                self._n += 1
                path = os.path.join(self.insp, f"report{self._n}.txt")
                write_file(path, insp.get("report_text") or "")
            out += ["--report-file", path]
        return out

    def driver_cmd(self, flags, checker=None, inspection=None, slug="acme", omit=(), no_dashdash=False, repo=None,
                   script=None):
        cmd = [PY, "-I", script or SCRIPT]
        if "--repo" not in omit:
            cmd += ["--repo", repo or self.repo]
        if "--slug" not in omit:
            cmd += ["--slug", slug]
        cmd += list(flags)
        if inspection is not None:
            cmd += self.inspection_flags(inspection)
            if self.INSPECT_EXPECT:
                h, s = expect_values(repo or self.repo, flag_inputs(flags))
                cmd += ["--expect-input-hash", h, "--expect-input-stamp", s]
        if checker is not None:
            if not no_dashdash:
                cmd.append("--")
            cmd += list(checker)
        return cmd

    def run_driver(self, cmd, cwd=None, env=None, env_mode="default", script=None):
        """E1 + E3 source: the driver as its own `python3 -I` process. Asserts the script exists first (the
        missing-script trap of claims 0.6)."""
        target = script or SCRIPT
        assert os.path.isfile(target), f"driver missing at {target}: gate_phase.py is not built yet (red by design)"
        path = os.environ.get("PATH", "/usr/bin:/bin")
        if env_mode == "full":
            e = dict(os.environ)
            e["XDG_CACHE_HOME"] = self.xdg
        elif env_mode == "reduced":
            e = {"PATH": path}
        else:
            e = {"PATH": path, "XDG_CACHE_HOME": self.xdg}
        e["HOME"] = self.home
        e.update(env or {})
        t0 = time.monotonic()
        p = subprocess.run(cmd, cwd=cwd or self.cwd, env=e, capture_output=True, timeout=TIMEOUT)
        return p, time.monotonic() - t0

    def run(self, flags=None, checker=None, inspection=None, slug="acme", cwd=None, env=None, repo=None, **kw):
        """Build + run one driver command; returns (proc, wall, tail)."""
        flags = list(DEFAULT_FLAGS if flags is None else flags)
        cmd = self.driver_cmd(flags, checker=checker, inspection=inspection, slug=slug, repo=repo)
        p, wall = self.run_driver(cmd, cwd=cwd, env=env, **kw)
        return p, wall, (list(checker) if checker is not None else None)

    # -- the independent resume oracle: ledger.py on a copy of G taken at this moment --
    def resume_oracle(self, slug, stage, inputs, repo=None):
        repo = repo or self.repo
        self._n += 1
        copy = os.path.join(self.oracle_dir, f"g{self._n}")
        shutil.copytree(repo, copy, symlinks=True)
        args = ["resume", "--stage", stage]
        for r in rel_inputs(repo, inputs):
            args += ["--input", r]
        p = ledger_cli(copy, args, slug=slug)
        if p.returncode != 0:
            return None
        try:
            return json.loads(p.stdout.decode("utf-8"))
        except ValueError:
            return None

    # -- snapshots of everything the driver must leave alone --
    def listings(self):
        return {name: sorted(os.listdir(d)) for name, d in (("cwd", self.cwd), ("elsewhere", self.elsewhere),
                                                              ("home", self.home), ("xdg", self.xdg),
                                                              ("base", self.base))}

    def snapshot(self, repo=None):
        repo = repo or self.repo
        return {"tree": tree(repo), "mtimes": input_mtimes(repo), "jsonl": jsonl_bytes(repo),
                "gates": len(gate_records(repo)), "count": sqlite_gate_count(repo),
                "truth": os.path.lexists(os.path.join(repo, ".truth")), "lists": self.listings()}

    def assert_untouched(self, before, repo=None):
        """TREE(G), the input mtimes and every empty directory unchanged (C-GATE-19 universal check)."""
        after = self.snapshot(repo)
        assert after["tree"] == before["tree"], (before["tree"], after["tree"])
        assert after["mtimes"] == before["mtimes"], (before["mtimes"], after["mtimes"])
        assert after["lists"] == before["lists"], (before["lists"], after["lists"])
        return after


def site_for(tmp_path):
    return Site(tmp_path)


# ---- suite-wide invariant: the plugin's own ledger never changes (C-GATE-22) ----------------------------------
def _plugin_ledger_sha():
    return sha256_path(PLUGIN_LEDGER) if os.path.isfile(PLUGIN_LEDGER) else None


@pytest.fixture(scope="session", autouse=True)
def plugin_ledger_untouched():
    before = _plugin_ledger_sha()
    yield
    after = _plugin_ledger_sha()
    assert after == before, f"the plugin's own ledger changed during the suite: {before} -> {after}"


@pytest.fixture
def site(tmp_path):
    return Site(tmp_path)


# ---- parsing the driver's stdout (0.3) --------------------------------------------------------------------
def parse_one_object(stdout_bytes):
    text = stdout_bytes.decode("utf-8", "replace")
    stripped = text.strip()
    assert stripped.startswith("{") and stripped.endswith("}"), f"stdout is not one JSON object: {text[:300]!r}"
    assert text.count("\n") <= 1 and text.endswith(("}", "}\n")), f"stdout holds more than one line: {text[:300]!r}"
    obj = json.loads(stripped)
    assert isinstance(obj, dict), f"stdout object is a {type(obj).__name__}"
    return obj


def assert_k12(obj, with_error):
    expected = K12 | ({"error"} if with_error else set())
    assert set(obj) == expected, (sorted(set(obj) - expected), sorted(expected - set(obj)))
    assert obj["ok"] is (obj["skipped"] is True or obj["status"] == "pass"), obj
    assert not (obj["status"] == "fail" and obj["ok"]), obj
    assert not ("error" in obj and obj["ok"]), obj
    assert obj["status"] in ("pass", "fail", None), obj["status"]
    assert isinstance(obj["skipped"], bool) and isinstance(obj["ok"], bool) and isinstance(obj["exit"], int), obj
    assert isinstance(obj["inputs"], list), obj["inputs"]
    for r in obj["inputs"]:
        assert set(r) == {"path", "sha256"} and HEX64.match(r["sha256"]), r
    assert [r["path"] for r in obj["inputs"]] == sorted({r["path"] for r in obj["inputs"]}), obj["inputs"]
    assert obj["input_hash"] is None or HEX64.match(obj["input_hash"]), obj["input_hash"]
    assert obj["resume"] is None or isinstance(obj["resume"], dict), obj["resume"]
    assert obj["row_id"] is None or (isinstance(obj["row_id"], int) and not isinstance(obj["row_id"], bool)), obj
    assert obj["report_bytes"] is None or isinstance(obj["report_bytes"], int), obj
    if with_error:
        assert isinstance(obj["error"], str) and ": " in obj["error"], obj["error"]
        assert TOKEN.match(obj["error"].split(":", 1)[0]), obj["error"]
        assert obj["exit"] == 2 and obj["ok"] is False and obj["status"] is None and obj["row_id"] is None, obj


def assert_checker_shape(ch, tail, wall):
    assert isinstance(ch, dict) and set(ch) == CHECKER_KEYS, ch
    assert ch["argv"] == tail, (ch["argv"], tail)
    assert ch["exit"] is None or (isinstance(ch["exit"], int) and not isinstance(ch["exit"], bool)), ch
    assert isinstance(ch["stdout_bytes"], int) and ch["stdout_bytes"] >= 0, ch
    assert isinstance(ch["stderr_bytes"], int) and ch["stderr_bytes"] >= 0, ch
    assert isinstance(ch["seconds"], float), ch
    assert 0 <= ch["seconds"] <= wall, (ch["seconds"], wall)
    assert round(ch["seconds"], 3) == ch["seconds"], ch["seconds"]


# The round-1 value rules, bound here: a lane that swaps assert_k12 / assert_checker_shape for one test (monkeypatch)
# never changes what the revision-2 helpers below run.
_K12_VALUE_RULES = assert_k12
_CHECKER_SHAPE_RULES = assert_checker_shape


def object_mode(flags, inspection):
    """The mode a driver command line selects (R-GATE-01): inspection, resume-only, or checker."""
    if inspection is not None:
        return "inspection"
    return "resume-only" if "--resume-only" in flags else "checker"


STAMP_MODES = ("inspection", "resume-only")  # claims 0.7 KS: `input_stamp` in these two modes, error objects included


def input_stamp_problems(obj, mode):
    """Claims 0.7 KS and the stamp oracle's shape: in a STAMP_MODES object `input_stamp` is null exactly when
    `input_hash` is, and 64 lower-case hex digits otherwise (its value belongs to C-GATE-30's own tests)."""
    if mode not in STAMP_MODES or "input_stamp" not in obj:
        return []
    s, h = obj["input_stamp"], obj.get("input_hash")
    if (s is None) is not (h is None) or not (s is None or (isinstance(s, str) and HEX64.match(s))):
        return [f"input_stamp: {s!r} beside input_hash {h!r} (null exactly when input_hash is, else hex)"]
    return []


def assert_k13(obj, with_error, mode, with_pin=False):
    """R-GATE-05 (revision 2, claims 0.3 and the §5 helper): exactly K13, plus `error` on an error object only and
    `pin` only under --pin-input; `mode` = the mode the command line selected; `error` on exit 2 only, exit 1 for a
    fail row, 0 otherwise; then the round-1 value rules of the other twelve keys (assert_k12 on the object minus
    `mode` and `pin`). Re-pinned by the round-5 retire commit (claims round-4 row `assert_k13`): a resume-only or
    inspection object carries KS, K13 + `input_stamp` (R-GATE-05, revision 7; claims 0.7)."""
    assert mode in MODES, mode
    expected = K13 | ({"error"} if with_error else set()) | ({"pin"} if with_pin else set())
    expected |= {"input_stamp"} if mode in STAMP_MODES else set()
    assert input_stamp_problems(obj, mode) == [], input_stamp_problems(obj, mode)
    assert set(obj) == expected, (sorted(set(obj) - expected), sorted(expected - set(obj)))
    assert obj["mode"] == mode, (obj["mode"], mode)
    want_exit = 2 if with_error else (1 if obj["status"] == "fail" else 0)
    assert obj["exit"] == want_exit, (obj["exit"], want_exit, obj)
    _K12_VALUE_RULES({k: v for k, v in obj.items() if k not in ("mode", "pin", "input_stamp")}, with_error)


def r2_checker_name(tail):
    """R-GATE-11 (revision 2) from the spec text, never from the driver: basename(argv[0]); when that basename is a
    Python interpreter, the basename of the first later element without a leading `-`, the interpreter itself when
    none is left or when a `-c` program comes first (claims Q17)."""
    name = os.path.basename(tail[0])
    if not PY_INTERPRETER.fullmatch(name):
        return name
    for element in tail[1:]:
        if element == "-c":
            return name
        if not element.startswith("-"):
            return os.path.basename(element)
    return name


def assert_checker_shape_r2(ch, tail, wall):
    """R-GATE-04 (revision 2): exactly CHECKER_KEYS_R2, `name` = the R-GATE-11 name of the tail, then the round-1
    rules of the other five keys (assert_checker_shape on the object minus `name`)."""
    assert isinstance(ch, dict) and set(ch) == CHECKER_KEYS_R2, ch
    assert ch["name"] == r2_checker_name(tail), (ch["name"], r2_checker_name(tail))
    _CHECKER_SHAPE_RULES({k: v for k, v in ch.items() if k != "name"}, tail, wall)


def report_from_template(t):
    """C-GATE-07: S + T + E built from the byte counts the fixture chose."""
    s = "a" * t["a"]
    if t.get("truncated") is not None:
        s += f"…[truncated {t['truncated']} bytes]"
    if t.get("e") is not None:
        s += "\n--- stderr ---\n" + "e" * t["e"]
    return s


def latest_pair(repo):
    """(latest jsonl gate record, latest sqlite gate row); both read by the test (E2)."""
    recs = gate_records(repo)
    rows = sqlite_gate_rows(repo)
    return (recs[-1][1] if recs else None), (rows[-1] if rows else None)


def assert_stores_agree(repo):
    """count(db) == count(jsonl gate lines) and the latest pair equal. An absent ledger.db or gate table counts as
    zero rows (claims 0.2): a run refused before ledger.py opened the store leaves none, and that agrees with an
    absent or empty jsonl."""
    recs = gate_records(repo)
    rows = sqlite_gate_rows(repo)
    assert rows is not None or not recs, "sqlite gate table missing while jsonl lines exist"
    rows = rows or []
    assert len(recs) == len(rows), (len(recs), len(rows))
    if recs:
        rec = recs[-1][1]
        assert {k: rec[k] for k in SQLITE_COLS} == rows[-1], (rec, rows[-1])


def case_stage(flags):
    return flag_value(flags, "--stage")


class Outcome:
    def __init__(self, proc, wall, obj, tail, before, after):
        self.proc, self.wall, self.obj, self.tail, self.before, self.after = proc, wall, obj, tail, before, after


def run_setup_and_pre_runs(site, case):
    for step in case.get("setup", []):
        site.apply_setup(step)
    for pre in case.get("pre_runs", []):
        flags = pre.get("flags") or [f for f in case["flags"] if f != "--force"]
        cmd = site.driver_cmd(flags, checker=pre.get("checker"), inspection=pre.get("inspection"))
        p, _ = site.run_driver(cmd)
        assert p.returncode in (0, 1), ("pre-run did not land", p.returncode, stderr_text(p)[-400:])
        parse_one_object(p.stdout)


def take_copy(site, repo=None):
    """A copy of G taken at this moment (claims 0.5): the ground for every ledger.py oracle, so the test itself
    never writes into G between its two snapshots."""
    repo = repo or site.repo
    site._n += 1
    copy = os.path.join(site.oracle_dir, f"g{site._n}")
    shutil.copytree(repo, copy, symlinks=True)
    return copy


def resume_on(copy, slug, stage, inputs, repo):
    """`ledger.py resume` on a copy of G; None when ledger.py itself cannot answer (an input that is no file, a
    broken .truth)."""
    args = ["resume", "--stage", stage]
    for r in rel_inputs(repo, inputs):
        args += ["--input", r]
    p = ledger_cli(copy, args, slug=slug)
    if p.returncode != 0:
        return None
    try:
        return json.loads(p.stdout.decode("utf-8"))
    except ValueError:
        return None


def oracle_before_run(site, case):
    """Taken after setup and pre-runs and before the driver runs: a copy of G and ledger.py's resume answer on
    it. The driver's `resume` object must equal that answer (claims 0.3) and a skip must agree with it."""
    if case["expect"].get("stdout_empty"):
        return {"copy": None, "resume": None}
    flags = case["flags"]
    stage, inputs = case_stage(flags), flag_inputs(flags)
    copy = take_copy(site)
    resume = resume_on(copy, "acme", stage, inputs, site.repo) if stage and inputs else None
    return {"copy": copy, "resume": resume}


def expects_error(exp):
    return ("error_prefix" in exp) or bool(exp.get("k12_error"))


def run_fixture_case(site, case, before_run=None):
    """Apply a fixture case to a fresh Site and return (Outcome, expanded case, before_run result); on a refusal
    the Outcome's obj is None."""
    case = site.expand(case)
    if case.get("skip_if_root") and os.geteuid() == 0:
        pytest.skip("running as root: a 0444 file stays writable")
    run_setup_and_pre_runs(site, case)
    pre = before_run(site, case) if before_run else None
    before = site.snapshot()
    cmd = site.driver_cmd(case["flags"], checker=case["checker"], inspection=case["inspection"],
                          omit=case.get("omit", ()), no_dashdash=case.get("no_dashdash", False))
    cwd = site.elsewhere if case.get("cwd") == "elsewhere" else site.cwd
    proc, wall = site.run_driver(cmd, cwd=cwd, env=case.get("env") or {})
    after = site.snapshot()
    tail = list(case["checker"]) if case["checker"] is not None else None
    obj = None if case["expect"].get("stdout_empty") else parse_one_object(proc.stdout)
    return Outcome(proc, wall, obj, tail, before, after), case, pre


def check_refusal(site, out, case):
    """0.2 usage refusal + the missing-script trap of 0.6."""
    exp = case["expect"]
    p = out.proc
    err = stderr_text(p)
    assert os.path.isfile(SCRIPT)
    assert p.returncode == 2 == exp["exit"], (p.returncode, err[-400:])
    assert p.stdout == b"", p.stdout[:200]
    assert "usage" in err.lower() and "gate_phase.py" in err, err[-600:]
    assert exp.get("stderr_contains", "usage").lower() in err.lower(), err[-600:]
    for s in exp.get("help_contains", []):
        assert s in err, (s, err[-600:])
    assert not os.path.exists(site.sentinel)
    if exp.get("truth_dir") is False:
        assert not os.path.isdir(site.path(".truth"))
        if not out.before["truth"]:
            assert not os.path.lexists(site.path(".truth")), "a usage refusal created .truth/"
    assert out.after["jsonl"] == out.before["jsonl"]
    assert out.after["count"] == out.before["count"]
    assert out.after["gates"] - out.before["gates"] == exp["rows_added"] == 0
    site.assert_untouched(out.before)
    assert os.listdir(site.cwd) == [] and os.listdir(site.home) == []
    if exp.get("tree_equal"):
        assert out.after["tree"] == out.before["tree"] and out.after["mtimes"] == out.before["mtimes"]
    if exp.get("cwd_home_empty"):
        assert os.listdir(site.cwd) == [] and os.listdir(site.home) == [] and os.listdir(site.xdg) == []


def check_outcome(site, out, case, oracle_resume=None):
    """Every non-refusal expectation of a fixture case, plus the universal checks of 0.3 and C-GATE-19."""
    exp, obj, p = case["expect"], out.obj, out.proc
    flags = case["flags"]
    stage = case_stage(flags)
    inputs = flag_inputs(flags)
    insp = case["inspection"]
    with_error = expects_error(exp)
    assert_k13(obj, with_error, object_mode(flags, insp), with_pin="--pin-input" in flags)
    assert obj["exit"] == p.returncode == exp["exit"], (obj["exit"], p.returncode, exp["exit"], stderr_text(p)[-400:])
    assert obj["ok"] is exp["ok"], obj
    assert obj["status"] == exp["status"] and (exp["status"] is not None or obj["status"] is None), obj
    assert obj["skipped"] is exp["skipped"], obj
    assert obj["slug"] == "acme" and obj["stage"] == stage, obj
    if exp.get("no_error_key"):
        assert "error" not in obj
    if with_error:
        assert obj["error"].startswith(exp["error_prefix"]), (obj["error"], exp["error_prefix"])
        if obj["error"].startswith("input_missing"):
            assert obj["input_hash"] is None and obj["inputs"] == [], obj
    # -- inputs and hash: the oracle from the bytes the test wrote (0.1) --
    digest, rows = oracle_inputs(site.repo, inputs)
    if digest is not None and not with_error:
        assert obj["input_hash"] == digest, (obj["input_hash"], digest)
        assert obj["inputs"] == rows, (obj["inputs"], rows)
    if exp.get("inputs_oracle"):
        assert obj["inputs"] == rows and obj["input_hash"] == digest
    if "inputs_len" in exp:
        assert len(obj["inputs"]) == exp["inputs_len"]
    # -- resume: the driver's answer must be ledger.py's answer on the pre-run copy of G (0.3); an inspection never
    # consults resume, so its object carries resume null (R-GATE-02, claims 0.3) --
    if insp is not None:
        assert obj["resume"] is None, obj["resume"]
    elif oracle_resume is not None and not with_error:
        assert obj["resume"] == oracle_resume, (obj["resume"], oracle_resume)
    if exp["skipped"]:
        assert oracle_resume is not None and obj["resume"] == oracle_resume, (obj["resume"], oracle_resume)
        assert obj["resume"]["skip"] is True
    elif not with_error and insp is None:
        assert isinstance(obj["resume"], dict) and "skip" in obj["resume"] and "reason" in obj["resume"], obj["resume"]
        if "--force" not in flags:
            assert obj["resume"]["skip"] is False, obj["resume"]
    if exp.get("resume_oracle"):
        assert obj["resume"] == oracle_resume, (obj["resume"], oracle_resume)
    if "resume_reason" in exp:
        assert obj["resume"]["reason"] == exp["resume_reason"], obj["resume"]
    if "resume_reason_prefix" in exp:
        assert obj["resume"]["reason"].startswith(exp["resume_reason_prefix"]), obj["resume"]
    if "resume_changed" in exp:
        assert obj["resume"]["changed"] == exp["resume_changed"], obj["resume"]
    if "resume_gate_id" in exp:
        assert obj["resume"]["gate_id"] == exp["resume_gate_id"], obj["resume"]
    if "resume_skip" in exp:
        assert obj["resume"]["skip"] is exp["resume_skip"], obj["resume"]
    # -- the checker object --
    if exp.get("checker_null"):
        assert obj["checker"] is None, obj["checker"]
    if obj["checker"] is not None:
        assert out.tail is not None and insp is None and not obj["skipped"] and not with_error, obj
        assert_checker_shape_r2(obj["checker"], out.tail, out.wall)
    elif out.tail is not None and insp is None and not obj["skipped"] and not with_error:
        raise AssertionError(f"checker row without a checker object: {obj}")
    if exp.get("checker_argv"):
        assert obj["checker"]["argv"] == out.tail
    if "checker_exit" in exp:
        assert obj["checker"]["exit"] == exp["checker_exit"] and (exp["checker_exit"] is not None
                                                                  or obj["checker"]["exit"] is None), obj["checker"]
    if "stdout_bytes" in exp:
        assert obj["checker"]["stdout_bytes"] == exp["stdout_bytes"], obj["checker"]
    if "stderr_bytes" in exp:
        assert obj["checker"]["stderr_bytes"] == exp["stderr_bytes"], obj["checker"]
    if "seconds_min" in exp:
        assert obj["checker"]["seconds"] >= exp["seconds_min"], obj["checker"]
    if exp.get("seconds_le_wall"):
        assert obj["checker"]["seconds"] <= out.wall, (obj["checker"], out.wall)
    if "max_wall" in exp:
        assert out.wall < exp["max_wall"], (out.wall, exp["max_wall"])
    # -- the two stores (E2) --
    added_jsonl = out.after["gates"] - out.before["gates"]
    added_db = (out.after["count"] or 0) - (out.before["count"] or 0)
    assert added_jsonl == exp["rows_added"], (added_jsonl, exp["rows_added"])
    assert added_db == exp["rows_added"], (added_db, exp["rows_added"])
    if exp.get("stores_agree", True):
        assert_stores_agree(site.repo)
    else:
        rec, row = latest_pair(site.repo)
        assert rec is not None and row is not None and {k: rec[k] for k in SQLITE_COLS} == row, (rec, row)
    if "jsonl_gate_lines" in exp:
        assert out.after["gates"] == exp["jsonl_gate_lines"], out.after["gates"]
    if "sqlite_rows" in exp:
        assert out.after["count"] == exp["sqlite_rows"], out.after["count"]
    if "store_counts" in exp:
        assert out.after["gates"] == out.after["count"] == exp["store_counts"], (out.after["gates"], out.after["count"])
    if exp.get("ledger_bytes_unchanged") or exp["rows_added"] == 0:
        assert out.after["jsonl"] == out.before["jsonl"], "ledger bytes changed without a row"
        # an absent db/table counts as zero rows (claims 0.2, Q3: opening a Ledger may create an empty one)
        assert (out.after["count"] or 0) == (out.before["count"] or 0), (out.before["count"], out.after["count"])
    if exp.get("jsonl_absent"):
        assert not os.path.exists(jsonl_path(site.repo))
    if "row_id" in exp:
        assert obj["row_id"] == exp["row_id"] and (exp["row_id"] is not None or obj["row_id"] is None), obj
    if exp.get("row_id_int"):
        assert isinstance(obj["row_id"], int) and not isinstance(obj["row_id"], bool), obj
    if "report_bytes" in exp:
        assert obj["report_bytes"] == exp["report_bytes"] and (exp["report_bytes"] is not None
                                                               or obj["report_bytes"] is None), obj
    if "report_bytes_lt" in exp:
        assert obj["report_bytes"] < exp["report_bytes_lt"], obj
    if exp["rows_added"] == 1:
        rec, row = latest_pair(site.repo)
        assert rec is not None and set(rec) == ROW_KEYS, rec
        assert obj["row_id"] == rec["id"] == row["id"], (obj["row_id"], rec["id"], row["id"])
        assert rec["slug"] == "acme" and rec["stage"] == stage and rec["status"] == obj["status"] == exp["status"], rec
        assert rec["input_hash"] == obj["input_hash"] == digest, (rec["input_hash"], obj["input_hash"], digest)
        assert json.loads(rec["inputs"]) == obj["inputs"] == rows, rec["inputs"]
        assert isinstance(rec["report"], str), rec
        assert obj["report_bytes"] == len(rec["report"].encode("utf-8")), (obj["report_bytes"], rec["report"][:80])
        expected_checker = exp.get("row_checker") or ("inspection" if insp is not None else r2_checker_name(out.tail))
        assert rec["checker"] == expected_checker, (rec["checker"], expected_checker)
        if obj["checker"] is not None:
            assert obj["checker"]["name"] == rec["checker"], (obj["checker"]["name"], rec["checker"])  # R-GATE-11
        expected_model = exp.get("row_model") if "row_model" in exp else (insp["model"].strip() if insp else None)
        assert rec["model"] == expected_model, (rec["model"], expected_model)
        if insp is not None and insp.get("report_text") is not None:
            assert rec["report"] == "independent_of: " + insp["independent_of"].strip() + "\n" + insp["report_text"], rec
        if "report_equals" in exp:
            assert rec["report"] == exp["report_equals"], (rec["report"][:200], exp["report_equals"][:200])
        if "report_json_equals" in exp:
            assert json.loads(rec["report"]) == exp["report_json_equals"], rec["report"]
        if "report_prefix" in exp:
            assert rec["report"].startswith(exp["report_prefix"]), rec["report"][:200]
        if "report_contains" in exp:
            assert exp["report_contains"] in rec["report"], rec["report"][:300]
        if "report_template" in exp:
            want = report_from_template(exp["report_template"])
            assert rec["report"] == want, (len(rec["report"]), len(want), rec["report"][-120:], want[-120:])
        if exp.get("raw_line_sorted"):
            raw = gate_records(site.repo)[-1][0]
            assert raw == json.dumps(json.loads(raw), sort_keys=True) + "\n", raw[:200]
    # -- side effects --
    if "sentinel" in exp:
        assert os.path.exists(site.sentinel) is exp["sentinel"], f"sentinel present={os.path.exists(site.sentinel)}"
    if "sentinel_lines" in exp:
        with open(site.sentinel, "rb") as f:
            assert f.read().count(b"\n") == exp["sentinel_lines"]
    if "truth_dir" in exp:
        assert os.path.isdir(site.path(".truth")) is exp["truth_dir"]
    if "late_sentinel_after" in exp:
        time.sleep(exp["late_sentinel_after"])
        assert not os.path.exists(site.late), "the killed checker's late sentinel appeared: the child outlived the timeout"
    site.assert_untouched(out.before)
    assert os.listdir(site.cwd) == [] and os.listdir(site.home) == [] and os.listdir(site.xdg) == []
    if exp.get("tree_equal"):
        # C-GATE-19: TREE(G) and the input mtimes byte-for-byte equal across the run (the universal check, named)
        assert out.after["tree"] == out.before["tree"] and out.after["mtimes"] == out.before["mtimes"]
    if exp.get("cwd_home_empty"):
        assert os.listdir(site.cwd) == [] and os.listdir(site.home) == [] and os.listdir(site.xdg) == []
    # the fixture key keeps its round-1 name; revision 2 reads K13 (R-GATE-05), and the round-5 retire commit reads KS
    # (claims 0.7: K13 + `input_stamp` on a resume-only or inspection object, revision 7)
    ks_extra = {"input_stamp"} if object_mode(flags, insp) in STAMP_MODES else set()
    if exp.get("k12"):
        assert set(obj) == K13 | ks_extra
    if exp.get("k12_error"):
        assert set(obj) == K13 | {"error"} | ks_extra
    return obj


def run_and_check(site, case):
    """The whole fixture-case protocol: setup, pre-runs, oracle copy of G, run, assertions. Returns the stdout
    object (None on a refusal)."""
    out, case, pre = run_fixture_case(site, case, before_run=oracle_before_run)
    exp = case["expect"]
    if exp.get("stdout_empty"):
        check_refusal(site, out, case)
        return None
    obj = check_outcome(site, out, case, oracle_resume=pre["resume"])
    flags = case["flags"]
    stage, rels = case_stage(flags), rel_inputs(site.repo, flag_inputs(flags))
    if "row_equals_ledger_gate" in exp:
        # C-GATE-14 (a)/(b): ledger.py gate on the pre-run copy, fed the driver's own report text
        want = exp["row_equals_ledger_gate"]
        ledger_gate_row(pre["copy"], stage, want["status"], want["checker"], rels, want["report"])
        rec_d, rec_o = gate_records(site.repo)[-1][1], gate_records(pre["copy"])[-1][1]
        assert strip_row(rec_d) == strip_row(rec_o), (rec_d, rec_o)
        assert rec_d["id"] == rec_o["id"], (rec_d["id"], rec_o["id"])
        row_d, row_o = sqlite_gate_rows(site.repo)[-1], sqlite_gate_rows(pre["copy"])[-1]
        assert {k: v for k, v in row_d.items() if k != "at"} == {k: v for k, v in row_o.items() if k != "at"}, (row_d, row_o)
    if exp.get("ledger_resume_skip"):
        # C-GATE-14 (d): ledger.py resume on a copy taken after the driver's pass row
        r = ledger_resume(take_copy(site), stage, rels)
        assert r["skip"] is True and r["reason"] == "latest gate passed on these inputs", r
    return obj


def core(obj):
    """A stdout object minus the fields allowed to drift between two equal runs (C-GATE-20, C-GATE-24)."""
    o = {k: v for k, v in obj.items() if k not in ("row_id", "resume")}
    if isinstance(o.get("checker"), dict):
        o["checker"] = {k: v for k, v in o["checker"].items() if k != "seconds"}
    return o


def drive(site, flags=None, checker=None, inspection=None, slug="acme", cwd=None, env=None, repo=None,
          env_mode="default"):
    """One hand-written driver run with the universal checks: one JSON object on stdout, exit code echoed in it,
    TREE(G), input mtimes and the empty directories untouched. Returns the Outcome."""
    before = site.snapshot(repo)
    p, wall, tail = site.run(flags, checker=checker, inspection=inspection, slug=slug, cwd=cwd, env=env, repo=repo,
                             env_mode=env_mode)
    obj = parse_one_object(p.stdout)
    after = site.assert_untouched(before, repo)
    assert_k13(obj, "error" in obj, object_mode(flags or [], inspection), with_pin="--pin-input" in (flags or []))
    assert obj["exit"] == p.returncode, (obj["exit"], p.returncode, stderr_text(p)[-400:])
    return Outcome(p, wall, obj, tail, before, after)


def rows_added(out):
    return out.after["gates"] - out.before["gates"], (out.after["count"] or 0) - (out.before["count"] or 0)


def expect_row(site, out, status, exit_code, row_id=None, repo=None, slug="acme"):
    """The run landed exactly one row in both stores with this status; returns the jsonl record."""
    repo = repo or site.repo
    assert out.proc.returncode == exit_code == out.obj["exit"], (out.proc.returncode, exit_code,
                                                                 stderr_text(out.proc)[-400:])
    assert out.obj["status"] == status and out.obj["skipped"] is False and "error" not in out.obj, out.obj
    assert out.obj["ok"] is (status == "pass"), out.obj
    assert rows_added(out) == (1, 1), rows_added(out)
    assert_stores_agree(repo)
    rec = gate_records(repo)[-1][1]
    assert set(rec) == ROW_KEYS and rec["id"] == out.obj["row_id"] and rec["status"] == status, (rec, out.obj)
    assert rec["slug"] == slug == out.obj["slug"], (rec["slug"], out.obj["slug"])
    assert rec["input_hash"] == out.obj["input_hash"] and json.loads(rec["inputs"]) == out.obj["inputs"], rec
    assert out.obj["report_bytes"] == len(rec["report"].encode("utf-8")), (out.obj["report_bytes"], rec["report"][:80])
    if row_id is not None:
        assert rec["id"] == row_id, (rec["id"], row_id)
    assert out.after["jsonl"].startswith(out.before["jsonl"] or b""), "old ledger bytes rewritten"
    return rec


def expect_skip(site, out):
    """The run skipped: ok, status None, no row anywhere, ledger bytes identical."""
    assert out.proc.returncode == 0 == out.obj["exit"], (out.proc.returncode, stderr_text(out.proc)[-400:])
    assert out.obj["skipped"] is True and out.obj["ok"] is True and out.obj["status"] is None, out.obj
    assert out.obj["row_id"] is None and out.obj["checker"] is None and out.obj["report_bytes"] is None, out.obj
    assert out.obj["resume"]["skip"] is True, out.obj["resume"]
    assert rows_added(out) == (0, 0), rows_added(out)
    assert out.after["jsonl"] == out.before["jsonl"], "ledger bytes changed on a skip"


# ---- static walks (C-GATE-08, C-GATE-15 (c), C-GATE-25, C-GATE-26) --------------------------------------------
def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = dotted(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    return None


BANNED_CALLS = {"os.system", "os.popen", "subprocess.call", "subprocess.check_call", "subprocess.check_output",
                "subprocess.getoutput", "subprocess.getstatusoutput", "eval", "exec", "compile", "__import__",
                "importlib.import_module", "runpy.run_path", "runpy.run_module", "pty.spawn",
                "asyncio.create_subprocess_shell", "asyncio.create_subprocess_exec"}
BANNED_PREFIXES = ("os.exec", "os.spawn", "os.posix_spawn")
BANNED_SUFFIXES = (".exec_module", ".load_module")
SANDBOX_CALLS = ("subprocess.run", "subprocess.Popen")
# The walk judges a call by its dotted name, so whatever rebinds a guarded call hides it from the walk: an
# `import m as x` alias, a `from m import <guarded name>`, a reference outside a call (`r = subprocess.run`,
# functools.partial(subprocess.run, …)), getattr()/vars() on the module, `m.__dict__`, `sys.modules[…]`,
# globals()/locals() (claims §2 row 34). Each of those is a problem in itself.
GUARDED_MODULES = {"subprocess", "os", "importlib", "runpy", "pty", "builtins", "asyncio", "sys"}
GUARDED_NAMES = {"run", "Popen", "call", "check_call", "check_output", "getoutput", "getstatusoutput", "system",
                 "popen", "import_module", "run_path", "run_module", "spawn", "eval", "exec", "compile",
                 "__import__", "spec_from_file_location", "module_from_spec", "SourceFileLoader", "exec_module",
                 "load_module", "create_subprocess_shell", "create_subprocess_exec", "modules", "*"}
GUARDED_NAME_PREFIXES = ("exec", "spawn", "posix_spawn")
GUARDED_BARE = {"eval", "exec", "compile", "__import__"}


def kw(call, name):
    for k in call.keywords:
        if k.arg == name:
            return k
    return None


def is_const(node, value):
    return isinstance(node, ast.Constant) and node.value is value


def plain_ref(node):
    """A name, an attribute chain on a name, or a subscript of one: a value the driver holds, not one it builds."""
    if isinstance(node, ast.Name):
        return True
    if isinstance(node, (ast.Attribute, ast.Subscript)):
        return plain_ref(node.value)
    return False


def argv_shape_ok(node):
    """R-GATE-04 runs the checker argv as given: the one positional is that value (a plain reference, or list()/
    tuple() of one), never a list built in place such as ["/bin/sh", "-c"] + argv."""
    if plain_ref(node):
        return True
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("list", "tuple")
            and len(node.args) == 1 and not node.keywords and plain_ref(node.args[0]))


def sandbox_problems(call, name):
    """What keeps one subprocess.run / Popen call from the R-GATE-04 shape `run(argv, cwd=…, shell=False,
    capture_output=True, timeout=…)`: one plain positional (Popen's 9th positional is `shell`), no ** splat that
    could carry shell=True, `shell` absent or the constant False, no `executable=` (it swaps the program)."""
    out = []
    if any(isinstance(a, ast.Starred) for a in call.args):
        out.append("with a * positional splat")
    elif len(call.args) != 1:
        out.append(f"with {len(call.args)} positional arguments (only the argv may be positional)")
    elif not argv_shape_ok(call.args[0]):
        out.append("with argv built in place (only a name, attribute or subscript, or list()/tuple() of one)")
    if any(k.arg is None for k in call.keywords):
        out.append("with a ** keyword splat")
    shell = kw(call, "shell")
    if shell is not None and not is_const(shell.value, False):
        out.append("with shell= not the constant False")
    if kw(call, "executable") is not None:
        out.append("with executable=")
    if name == "subprocess.run":
        if kw(call, "cwd") is None:
            out.append("without cwd=")
        cap = kw(call, "capture_output")
        if cap is None or not is_const(cap.value, True):
            out.append("without capture_output=True")
        t = kw(call, "timeout")
        if t is None:
            out.append("without timeout=")
        elif is_const(t.value, None):
            out.append("with timeout=None")
    return out


def callee_ids(tree_):
    return {id(n.func) for n in ast.walk(tree_) if isinstance(n, ast.Call)}


def rebinding_problems(tree_, modules, names, prefixes, attr_refs, bare_refs):
    """The alias rules both walks share (see GUARDED_MODULES). `modules` are top-level module names, `names` the
    guarded names a from-import or a constant getattr() may not fetch, `attr_refs(dotted)` says whether an
    attribute may not appear outside a call, `bare_refs` the bare names that may not appear outside a call."""
    problems = []
    callees = callee_ids(tree_)
    prefixes = tuple(prefixes) or ("\0",)
    for node in ast.walk(tree_):
        line = getattr(node, "lineno", "?")
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname and alias.asname != alias.name and alias.name.split(".")[0] in modules:
                    problems.append(f"line {line}: import {alias.name} as {alias.asname} "
                                    "(an alias hides calls from the walk)")
        elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] in modules:
            for alias in node.names:
                if alias.name in names or alias.name.startswith(prefixes):
                    problems.append(f"line {line}: from {node.module} import {alias.name} (rebinds a guarded call)")
        elif isinstance(node, ast.Attribute):
            name = dotted(node)
            if name and id(node) not in callees and attr_refs(name):
                problems.append(f"line {line}: {name} used outside a call (an alias hides the call from the walk)")
            if node.attr == "__dict__" and isinstance(node.value, ast.Name) and node.value.id in modules:
                problems.append(f"line {line}: {node.value.id}.__dict__ (a dynamic lookup hides a call from the walk)")
            if name == "sys.modules":
                problems.append(f"line {line}: sys.modules (a dynamic lookup hides a call from the walk)")
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            if node.id in bare_refs and id(node) not in callees:
                problems.append(f"line {line}: {node.id} used outside a call (an alias hides the call from the walk)")
            if node.id == "__builtins__":
                problems.append(f"line {line}: __builtins__ (a dynamic lookup hides a call from the walk)")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            fn, args = node.func.id, node.args
            if fn in ("globals", "locals") or (fn == "vars" and not args):
                problems.append(f"line {line}: {fn}() (a dynamic lookup hides a call from the walk)")
            elif fn in ("getattr", "vars") and args and isinstance(args[0], ast.Name) and args[0].id in modules:
                problems.append(f"line {line}: {fn}() on module {args[0].id} "
                                "(a dynamic lookup hides a call from the walk)")
            elif (fn == "getattr" and len(args) >= 2 and isinstance(args[1], ast.Constant)
                  and isinstance(args[1].value, str)
                  and (args[1].value in names or args[1].value.startswith(prefixes))):
                problems.append(f"line {line}: getattr(…, {args[1].value!r}) "
                                "(a dynamic lookup hides a call from the walk)")
    return problems


def _guarded_attr(name):
    return (name in SANDBOX_CALLS or (name in BANNED_CALLS and "." in name) or name.startswith(BANNED_PREFIXES)
            or name.endswith(BANNED_SUFFIXES))


def walk_driver(text):
    """C-GATE-08's walk over the driver's source text; returns the list of problems (empty = passes)."""
    problems = []
    try:
        tree_ = ast.parse(text)
    except SyntaxError as e:
        return [f"syntax error: {e}"]
    good_run, sites = False, 0
    for node in ast.walk(tree_):
        if isinstance(node, ast.Call):
            name = dotted(node.func)
            line = getattr(node, "lineno", "?")
            if name in SANDBOX_CALLS:
                sites += 1
                found = sandbox_problems(node, name)
                problems += [f"line {line}: {name} {p}" for p in found]
                good_run = good_run or (name == "subprocess.run" and not found)
            elif name in BANNED_CALLS or (name and name.startswith(BANNED_PREFIXES)):
                problems.append(f"line {line}: banned call {name}")
            elif name and name.endswith(BANNED_SUFFIXES):
                problems.append(f"line {line}: banned call {name}")
        elif isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top != "ledger" and top not in sys.stdlib_module_names:
                    problems.append(f"line {node.lineno}: non-stdlib import {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            top = (node.module or "").split(".")[0]
            if node.level or (top != "ledger" and top not in sys.stdlib_module_names):
                problems.append(f"line {node.lineno}: non-stdlib import from {node.module!r} (level {node.level})")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            for lit in ("ledger.jsonl", "ledger.db"):
                if lit in node.value:
                    problems.append(f"line {node.lineno}: string literal {lit!r}")
    problems += rebinding_problems(tree_, GUARDED_MODULES, GUARDED_NAMES, GUARDED_NAME_PREFIXES, _guarded_attr,
                                   GUARDED_BARE)
    if sites > 1:
        problems.append(f"{sites} subprocess call sites (the driver runs one checker)")
    if not good_run:
        problems.append("no subprocess.run call with cwd=, capture_output=True and timeout=")
    return problems


# C-GATE-15 (c): the driver writes no file itself (R-GATE-08: the two ledger files change through ledger.py only),
# so no open for writing anywhere, no file-system writer, no sqlite3 opener, no SQL write, and none of them rebound.
# Directory makers stay allowed (claims Q3: ledger.py creates .truth/ on open; a mkdir writes no file).
STORE_MODULES = {"sqlite3", "io", "codecs", "shutil", "tempfile", "os", "builtins", "pathlib"}
WRITE_METHODS = {"write_text", "write_bytes", "touch", "unlink", "rename", "rmdir", "symlink_to", "hardlink_to",
                 "chmod", "lchmod"}
SQL_METHODS = {"execute", "executemany", "executescript", "commit"}
STORE_NAMES = {"connect", "Connection", "open", "fdopen", "FileIO", "copy", "copy2", "copyfile", "copytree", "move",
               "rmtree", "remove", "unlink", "rename", "renames", "replace", "truncate", "symlink", "link", "chmod",
               "chown", "utime", "mkstemp", "mkdtemp", "NamedTemporaryFile", "TemporaryFile", "SpooledTemporaryFile",
               "TemporaryDirectory", "*"} | WRITE_METHODS | SQL_METHODS
MODULE_OPENERS = {"io.open", "io.FileIO", "builtins.open", "codecs.open", "os.fdopen", "gzip.open", "bz2.open",
                  "lzma.open", "tarfile.open"}
FS_WRITERS = {"os.open", "os.remove", "os.unlink", "os.rename", "os.renames", "os.replace", "os.truncate",
              "os.symlink", "os.link", "os.chmod", "os.chown", "os.lchown", "os.utime", "os.mkfifo", "os.mknod",
              "shutil.copy", "shutil.copy2", "shutil.copyfile", "shutil.copytree", "shutil.copymode",
              "shutil.copystat", "shutil.move", "shutil.rmtree", "shutil.chown", "shutil.make_archive",
              "shutil.unpack_archive", "tempfile.mkstemp", "tempfile.mkdtemp", "tempfile.NamedTemporaryFile",
              "tempfile.TemporaryFile", "tempfile.SpooledTemporaryFile", "tempfile.TemporaryDirectory"}
SQL_WRITE = re.compile(r"\b(?:INSERT\s+(?:OR\s+\w+\s+)?INTO|REPLACE\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|"
                       r"(?:CREATE|DROP|ALTER)\s+(?:TABLE|INDEX|VIEW|TRIGGER))\b", re.I)


def is_sqlite_opener(name):
    return bool(name) and name.split(".")[0] == "sqlite3" and name.rsplit(".", 1)[-1] in ("connect", "Connection")


def open_mode_node(call):
    """(is an open call, the mode node or None). Builtin open and the module openers take the mode second; a
    method such as pathlib.Path(...).open takes it first. os.open is a file-system writer, judged elsewhere."""
    f = call.func
    name = dotted(f)
    if (isinstance(f, ast.Name) and f.id == "open") or name in MODULE_OPENERS:
        pos = 1
    elif isinstance(f, ast.Attribute) and f.attr == "open" and not (
            isinstance(f.value, ast.Name) and f.value.id in sys.stdlib_module_names):
        pos = 0
    else:
        return False, None
    k = kw(call, "mode")
    return True, call.args[pos] if len(call.args) > pos else (k.value if k is not None else None)


def opens_for_writing(call):
    """True when the call opens a file in a mode that may write: a constant holding w, a, x or +, or a mode the
    text does not fix (a variable is never trusted). No mode = "r"."""
    is_open, mode = open_mode_node(call)
    if not is_open or mode is None:
        return False
    if not (isinstance(mode, ast.Constant) and isinstance(mode.value, str)):
        return True
    return any(c in mode.value for c in "wax+")


def _store_attr(name):
    last = name.rsplit(".", 1)[-1]
    return (is_sqlite_opener(name) or name in MODULE_OPENERS or name in FS_WRITERS
            or ("." in name and (last in WRITE_METHODS or last in SQL_METHODS)))


def walk_driver_extended(text):
    """C-GATE-15 (c): the C-GATE-08 walk plus the store-writer rules."""
    problems = walk_driver(text)
    try:
        tree_ = ast.parse(text)
    except SyntaxError:
        return problems
    for node in ast.walk(tree_):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and SQL_WRITE.search(node.value):
            problems.append(f"line {node.lineno}: SQL write statement in a string literal")
        if not isinstance(node, ast.Call):
            continue
        name = dotted(node.func)
        line = node.lineno
        method = node.func.attr if isinstance(node.func, ast.Attribute) else None
        if is_sqlite_opener(name):
            problems.append(f"line {line}: {name} call")
        elif name in FS_WRITERS:
            problems.append(f"line {line}: file-system writer {name}")
        elif method in WRITE_METHODS:
            problems.append(f"line {line}: file-system writer .{method}()")
        elif method in SQL_METHODS:
            sql = node.args[0] if node.args else None
            if method in ("executescript", "commit") or not (
                    isinstance(sql, ast.Constant) and isinstance(sql.value, str)) or SQL_WRITE.search(sql.value):
                problems.append(f"line {line}: store write call .{method}()")
        if open_mode_node(node)[0]:
            for sub in ast.walk(node):
                if isinstance(sub, ast.Constant) and isinstance(sub.value, str) and sub.value.endswith(".jsonl"):
                    problems.append(f"line {line}: open() on a .jsonl path")
                    break
            if opens_for_writing(node):
                problems.append(f"line {line}: file opened for writing ({name or 'open'})")
    problems += rebinding_problems(tree_, STORE_MODULES, STORE_NAMES, (), _store_attr, {"open"})
    return problems


def mutate_text(text, m):
    """The fixture mutation forms of claims §5: replace (every occurrence), re (re.subn; `repeat` reapplies it
    until nothing matches), append, prepend. Each must change the text."""
    if "replace" in m:
        assert m["replace"] in text, f"mutation anchor missing: {m['replace']!r}"
        return text.replace(m["replace"], m["with"])
    if "re" in m:
        new, n = re.subn(m["re"], m["with"], text)
        assert n > 0, f"mutation regex matched nothing: {m['re']!r}"
        if m.get("repeat"):
            for _ in range(100):
                new, n = re.subn(m["re"], m["with"], new)
                if n == 0:
                    break
            else:
                raise AssertionError(f"repeated mutation never settles: {m['re']!r}")
        return new
    if "append" in m:
        return text + m["append"]
    if "prepend" in m:
        return m["prepend"] + text
    raise AssertionError(f"unknown mutation: {m}")


def assert_named_problem(case, problems):
    """A mutant must fail for the rule it plants, never for an accident such as a syntax error (a vacuous kill):
    `expect.problem_contains` names a substring one problem must hold."""
    want = case["expect"].get("problem_contains")
    assert want, f"case {case['name']} names no expect.problem_contains"
    assert any(want in p for p in problems), f"mutant {case['name']}: no problem holds {want!r}: {problems}"


def read_text(path):
    assert os.path.isfile(path), f"{path} is not a regular file (red by design until the build step lands)"
    with open(path, encoding="utf-8") as f:
        return f.read()


WF_SUBSTRINGS = ["gate_phase.py", "--stage spec", "--stage spec-inspection", "--inspection", "--independent-of",
                 "--stage dashboard-match", "spec_check.py", "dashboard_match.py", "--input", " -- "]
WF_ARGS = ["repo", "slug", "spec", "design", "inspector_model", "author_model", "max_age_hours", "scripts_dir"]
WF_FIELDS = ["row_id", "status", "skipped"]
OK_TEST = re.compile(r"\.ok\s*(?:===|!==|==|!=)|!\s*(?:[A-Za-z_$][\w$]*\.)*ok\b|\bok\s*(?:===|!==|==|!=)\s*(?:true|false)")
WF_STAGES = ("spec", "spec-inspection", "dashboard-match")
# claims C-GATE-25: an invocation line of a stage = a non-comment line holding gate_phase.py and the whole token
# `--stage <stage>`; a full one also holds every companion of that stage. Each stage needs a full invocation line,
# and the first full lines come in phase order, so a token that only a comment, a description or another line
# carries proves nothing (claims §2 row 36).
WF_COMPANIONS = {"spec": (" -- ", "spec_check.py"),
                 "spec-inspection": ("--inspection", "--model", "--independent-of", "--status", "--report-file"),
                 "dashboard-match": (" -- ", "dashboard_match.py")}
COMMENT_LINE = re.compile(r"^\s*(?://|/\*|\*)")


def has_token(line, token):
    """A spaced token (" -- ") matches as a substring; a bare one only as a whole token."""
    if token != token.strip():
        return token in line
    return re.search(r"(?<![\w.-])" + re.escape(token) + r"(?![\w.-])", line) is not None


def invocation_lines(text, stage):
    """(line number, line) for every non-comment line holding gate_phase.py and the whole token --stage <stage>."""
    tok = re.compile(re.escape(f"--stage {stage}") + r"(?![\w-])")
    return [(i, ln) for i, ln in enumerate(text.splitlines(), 1)
            if not COMMENT_LINE.match(ln) and "gate_phase.py" in ln and tok.search(ln)]


def workflow_text_problems(text):
    """C-GATE-25's structural rules over the workflow text (the wrapped node --check runs apart)."""
    problems = [f"missing substring {s!r}" for s in WF_SUBSTRINGS if s not in text]
    first_full = {}
    for stage in WF_STAGES:
        needs = WF_COMPANIONS[stage]
        lines = invocation_lines(text, stage)
        full = [i for i, ln in lines if all(has_token(ln, n) for n in needs)]
        if not lines:
            problems.append(f"no gate_phase.py line runs --stage {stage}")
        elif not full:
            for i, ln in lines:
                missing = [n for n in needs if not has_token(ln, n)]
                problems.append(f"--stage {stage} line {i} lacks {missing}: {ln.strip()[:100]!r}")
        else:
            first_full[stage] = full[0]
    if len(first_full) == len(WF_STAGES):
        a, b, c = (first_full[s] for s in WF_STAGES)
        if not a < b < c:
            problems.append(f"phase order wrong: first full invocation lines spec@{a} spec-inspection@{b} "
                            f"dashboard-match@{c}")
    problems += [f"missing arg name {a!r}" for a in WF_ARGS if not re.search(rf"\b{a}\b", text)]
    # R-GATE-09 (revision 2): a missing required arg throws before any agent runs; a failed phase ends the run by
    # returning stopped_at, never by a throw, which test_gate_phase_workflow.py's rule 6 holds (claims Q18 retire)
    if not re.search(r"\bthrow\b", text):
        problems.append("no throw: a missing required arg has no stop")
    if not OK_TEST.search(text):
        problems.append("no test on ok")
    problems += [f"missing field {f!r}" for f in WF_FIELDS if f not in text]
    return problems


LEDGER_WRITE = re.compile(r"ledger\.py[^\n]*\b(gate|artifact|link|item|signoff)\b")
LEDGER_READS = ("resume", "log", "orphans", "pills", "rebuild")


def workflow_ledger_problems(text):
    """C-GATE-26: the workflow writes no ledger row except through the driver."""
    problems = []
    for m in LEDGER_WRITE.finditer(text):
        problems.append(f"ledger.py write verb: {m.group(0)[:80]!r}")
    for lit in ("ledger.jsonl", "ledger.db"):
        if lit in text:
            problems.append(f"literal {lit!r}")
    if "sqlite" in text.lower():
        problems.append("sqlite named")
    for i, line in enumerate(text.splitlines(), 1):
        if ".truth/" in line and re.search(r"writeFile|appendFile|openSync", line):
            problems.append(f"line {i}: .truth/ with a write verb")
        if "--stage " in line and "gate_phase.py" not in line:
            problems.append(f"line {i}: --stage without gate_phase.py")
        if "ledger.py" in line and not any(re.search(rf"\b{r}\b", line) for r in LEDGER_READS):
            problems.append(f"line {i}: ledger.py without a read verb")
    return problems


# Plain `node --check x.js` cannot judge a Workflow-tool script: such a file mixes `export const meta` with
# top-level `await` and `return`, node's module detection gives up, and the check exits 0 even on a stray `}`
# (claims §2 row 37). So the check parses the text the way the runtime runs it: shebang dropped, `export` dropped
# before a declaration, the body wrapped in an async function, written as .cjs under tmp_path, then `node --check`.
EXPORT_DECL = re.compile(r"^export\s+(?=(?:const|let|var|function|async|class)\b)", re.M)


def node_check_text(text, tmp_dir, name="workflow"):
    """The wrapped `node --check`: True (parses), False (syntax error), None (node absent from PATH)."""
    node = shutil.which("node")
    if node is None:
        return None
    if text.startswith("#!"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
    path = os.path.join(str(tmp_dir), f"{name}.wrapped.cjs")
    with open(path, "w", encoding="utf-8") as f:
        f.write("(async function () {\n" + EXPORT_DECL.sub("", text) + "\n})\n")
    p = subprocess.run([node, "--check", path], capture_output=True, timeout=TIMEOUT)
    return p.returncode == 0


# ---- sample texts for the self-checks of the static walks (green today, never alone under a claim) -------------
SAMPLE_DRIVER = '''"""sample driver text for the walk self-check (not the driver)"""
import json
import os
import subprocess
import sys

import ledger


def run_checker(argv, repo, timeout):
    return subprocess.run(argv, cwd=repo, capture_output=True, timeout=timeout)


def main():
    print(json.dumps({"ok": True}))


if __name__ == "__main__":
    main()
'''

SAMPLE_WORKFLOW = '''// sample workflow text for the self-check (not the workflow): three Spec-box phases through gate_phase.py
const { execFileSync } = require("child_process");

function phase(cmd) {
  const out = execFileSync("sh", ["-c", cmd], { encoding: "utf8" });
  const result = JSON.parse(out);
  if (!result.ok) {
    throw new Error("phase failed: " + result.status);
  }
  return { row_id: result.row_id, status: result.status, skipped: result.skipped };
}

module.exports = function pipeline({ repo, slug, spec, design, inspector_model, author_model, max_age_hours, scripts_dir }) {
  if (!repo || !slug || !spec || !design) throw new Error("pipeline: missing arg");
  const py = "python3 -I";
  const r1 = phase(`${py} ${scripts_dir}/gate_phase.py --repo ${repo} --slug ${slug} --stage spec --input ${spec} --input ${design} -- ${py} ${scripts_dir}/spec_check.py --spec ${spec} --design ${design}`);
  const r2 = phase(`${py} ${scripts_dir}/gate_phase.py --repo ${repo} --slug ${slug} --stage spec-inspection --input ${spec} --input ${design} --inspection --model ${inspector_model} --independent-of ${author_model} --status pass --report-file ${repo}/.truth/inspection.txt`);
  const r3 = phase(`${py} ${scripts_dir}/gate_phase.py --repo ${repo} --slug ${slug} --stage dashboard-match --input ${spec} --input ${design} -- ${py} ${scripts_dir}/dashboard_match.py --spec ${spec} --max-age ${max_age_hours}`);
  return [r1, r2, r3];
};
'''

# The same rules in Workflow-tool module syntax (export const meta, top-level await and return), the form the real
# workflow takes; plain `node --check` cannot judge this form (claims §2 row 37), the wrapped check can.
SAMPLE_WORKFLOW_ESM = '''// sample workflow text for the self-check (not the workflow): module syntax, three phases through the driver
export const meta = {
  name: 'sample',
  description: 'three Spec-box phases, each one driver run',
  phases: [{ title: 'Spec' }, { title: 'Spec inspection' }, { title: 'Dashboard match' }],
}

const A = args || {}
for (const k of ['repo', 'slug', 'spec', 'design']) if (!A[k]) throw new Error(`sample: missing arg ${k}`)
const S = A.scripts_dir
const INSPECTOR = A.inspector_model
const AUTHOR = A.author_model
const MAX_AGE = A.max_age_hours
const SCHEMA = { type: 'object', required: ['ok', 'row_id', 'status', 'skipped'] }
const results = []
const stop = (name, r) => {
  if (!r || r.ok !== true) throw new Error(`sample stopped at ${name}`)
  results.push({ phase: name, row_id: r.row_id, status: r.status, skipped: r.skipped })
}

phase('Spec')
stop('spec', await agent(`python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec --input ${A.spec} -- python3 -I ${S}/spec_check.py --spec ${A.spec}`, { schema: SCHEMA }))
phase('Spec inspection')
stop('spec-inspection', await agent(`python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage spec-inspection --input ${A.spec} --inspection --model ${INSPECTOR} --independent-of ${AUTHOR} --status pass --report-file ${A.repo}/inspection.txt`, { schema: SCHEMA }))
phase('Dashboard match')
stop('dashboard-match', await agent(`python3 -I ${S}/gate_phase.py --repo ${A.repo} --slug ${A.slug} --stage dashboard-match --input ${A.spec} -- python3 -I ${S}/dashboard_match.py --spec ${A.spec} --max-age ${MAX_AGE}`, { schema: SCHEMA }))

return results
'''


# ===============================================================================================================
# Tests: C-GATE-01 … C-GATE-13. Fixture-driven cases go through run_and_check (claims §5); hand-written cases
# use drive/expect_row/expect_skip. Every driver run is a `python3 -I` subprocess (claims 0.6).
# ===============================================================================================================
@pytest.mark.parametrize("case", cases("C-GATE-01"), ids=case_ids)
def test_C_GATE_01_refused_command_line_runs_nothing_records_nothing(site, case):
    """@claim C-GATE-01 — every member of the refusal set: stderr names the usage, stdout is 0 bytes, exit 2, the
    SENTINEL checker never starts, TREE(G) and the absent .truth/ stay as they were; the known-good rows prove the
    parser accepts the valid shape (a parser that refuses everything reads red there)."""
    run_and_check(site, case)


@pytest.mark.parametrize("case", cases("C-GATE-02"), ids=case_ids)
def test_C_GATE_02_inputs_hashed_as_ledger_hashes_them(site, case):
    """@claim C-GATE-02 — `inputs` and `input_hash` equal the 0.1 oracle the test computes from the bytes it wrote;
    relative + absolute spellings collapse to one row; flag order changes nothing; a missing or directory input is an
    `input_missing` error object with no checker run and no row."""
    run_and_check(site, case)


def test_C_GATE_02_c_hash_follows_the_bytes_not_a_cache(site):
    """@claim C-GATE-02 (c) — one byte appended to the spec after a pass row landed: the second run's input_hash
    equals the oracle over the NEW bytes, never the old, and resume says `inputs changed` for that one path."""
    two = fixture("C-GATE-02")["two_run_cases"]["c_hash_follows_bytes"]
    old_digest, old_rows = oracle_inputs(site.repo, DEFAULT_INPUTS)
    first = drive(site, DEFAULT_FLAGS, checker=OK)
    rec1 = expect_row(site, first, "pass", 0, row_id=1)
    assert first.obj["input_hash"] == old_digest == rec1["input_hash"] and first.obj["inputs"] == old_rows
    with open(site.path(two["append_to"]), "ab") as f:
        f.write(two["text"].encode("utf-8"))
    new_digest, new_rows = oracle_inputs(site.repo, DEFAULT_INPUTS)
    assert new_digest != old_digest and new_rows != old_rows
    second = drive(site, DEFAULT_FLAGS, checker=OK)
    rec2 = expect_row(site, second, "pass", 0, row_id=2)
    assert second.obj["input_hash"] == new_digest == rec2["input_hash"], (second.obj["input_hash"], new_digest)
    assert second.obj["inputs"] == new_rows == json.loads(rec2["inputs"])
    assert second.obj["resume"]["skip"] is False and second.obj["resume"]["reason"] == "inputs changed", second.obj
    assert second.obj["resume"]["changed"] == [two["append_to"]] and second.obj["resume"]["gate_id"] == 1


def test_C_GATE_02_d_same_bytes_under_another_name_differ(site):
    """@claim C-GATE-02 (d) — the same bytes copied to another file name: the digest differs (the path is part of
    each row), so a later run on the original name resumes as `inputs changed`, never as a skip."""
    two = fixture("C-GATE-02")["two_run_cases"]["d_same_bytes_other_name"]
    src, dst = two["copy"]
    shutil.copyfile(site.path(src), site.path(dst))
    d_src, rows_src = oracle_inputs(site.repo, [src])
    d_dst, rows_dst = oracle_inputs(site.repo, [dst])
    assert rows_src[0]["sha256"] == rows_dst[0]["sha256"] and d_src != d_dst
    out = drive(site, ["--stage", "spec", "--input", dst], checker=OK)
    rec = expect_row(site, out, "pass", 0, row_id=1)
    assert out.obj["input_hash"] == d_dst == rec["input_hash"] and out.obj["inputs"] == rows_dst, out.obj
    assert out.obj["input_hash"] != d_src
    out2 = drive(site, ["--stage", "spec", "--input", src], checker=OK)
    rec2 = expect_row(site, out2, "pass", 0, row_id=2)
    assert out2.obj["input_hash"] == d_src == rec2["input_hash"] and out2.obj["inputs"] == rows_src
    assert out2.obj["resume"]["reason"] == "inputs changed" and out2.obj["resume"]["changed"] == [src], out2.obj


@pytest.mark.parametrize("case", cases("C-GATE-03"), ids=case_ids)
def test_C_GATE_03_checker_argv_runs_as_given_no_shell(site, case):
    """@claim C-GATE-03 — ECHOARGV sees the tail byte for byte (`$HOME`, `*`, `;`, `two words`, `--force` kept),
    CWD sees realpath(G) from an unrelated launch cwd, NOISE never reaches the driver's stdout, and a `--force`
    after `--` belongs to the checker (a CANNOT START row, resume unforced)."""
    run_and_check(site, case)


@pytest.mark.parametrize("case", cases("C-GATE-04"), ids=case_ids)
def test_C_GATE_04_resume_first_passed_gate_skips_without_a_row(site, case):
    """@claim C-GATE-04 — a latest pass on these bytes (written by ledger.py gate or by the driver) skips: the
    checker never starts, the resume object equals ledger.py's own answer on a copy of G, no row, bytes equal; an
    open item, a changed byte or another stage's pass does not skip."""
    run_and_check(site, case)


@pytest.mark.parametrize("case", cases("C-GATE-05"), ids=case_ids)
def test_C_GATE_05_resume_says_run_or_force_says_run(site, case):
    """@claim C-GATE-05 — no gate yet / latest failed / inputs changed / --force: the checker runs once (one
    sentinel line) and exactly one row lands in both stores; --force reports resume truthfully (skip true) while
    skipped stays false and status still follows the exit code."""
    run_and_check(site, case)


@pytest.mark.parametrize("case", cases("C-GATE-06"), ids=case_ids)
def test_C_GATE_06_status_from_the_exit_code_only(site, case):
    """@claim C-GATE-06 — LIAR (exit 1, stdout says ok) is a fail; GRUMP (exit 0, stdout says fail) is a pass; KILL9 is
    fail with driver exit 1; env hints and --force change nothing. Round 3 retired the cases where the driver passed
    the checker's exit 2/3/127 through (revision 2, R-GATE-05: a fail row exits 1); their revision-2 forms run in
    test_gate_phase_resume_status.py."""
    run_and_check(site, case)


def _spec_check(repo, spec_rel, design_rel):
    cmd = [PY, "-I", SPEC_CHECK, "--spec", spec_rel, "--design", design_rel]
    return cmd, subprocess.run(cmd, cwd=repo, capture_output=True, timeout=TIMEOUT)


def test_C_GATE_06_i_spec_check_verdicts_on_the_tmp_specs(tmp_path):
    """@claim C-GATE-06 (i) — GREEN-TODAY: spec_check.py oracle only (it sits beside the driver integration case,
    whose revision-2 form runs in test_gate_phase_resume_status.py). The tmp spec the integration case uses is
    rejected by the real spec_check.py (exit 1, finding no_element_cited) and the fixed spec passes (exit 0), so the
    driver case measures the driver, not the texts."""
    integ = fixture("C-GATE-06")["integration"]
    repo = make_repo(str(tmp_path / "repo"))
    write_file(os.path.join(repo, "docs", "spec.md"), integ["bad_spec"])
    write_file(os.path.join(repo, "docs", "design.md"), integ["design"])
    _, bad = _spec_check(repo, "docs/spec.md", "docs/design.md")
    assert bad.returncode == 1, (bad.returncode, stderr_text(bad)[-300:])
    verdict = json.loads(bad.stdout.decode("utf-8"))
    assert verdict["ok"] is False and verdict["exit"] == 1
    assert "no_element_cited" in bad.stdout.decode("utf-8")
    write_file(os.path.join(repo, "docs", "spec.md"), integ["good_spec"])
    _, good = _spec_check(repo, "docs/spec.md", "docs/design.md")
    assert good.returncode == 0, (good.returncode, stderr_text(good)[-300:])
    assert json.loads(good.stdout.decode("utf-8"))["ok"] is True


@pytest.mark.parametrize("case", cases("C-GATE-07"), ids=case_ids)
def test_C_GATE_07_report_is_stdout_verbatim_capped_and_annotated(site, case):
    """@claim C-GATE-07 — report == S + T + E built by the test from the byte counts it chose: the 65 536-byte cap,
    the exact `…[truncated N bytes]` note, the 4 096-byte stderr tail behind `--- stderr ---`, an empty report
    stored as "" with report_bytes 0, invalid UTF-8 replaced, OK's newline kept."""
    run_and_check(site, case)


STORE_LITERAL_PROBLEM = re.compile(r"^line \d+: string literal '(?:ledger\.jsonl|ledger\.db)'$")  # rule (d)


@pytest.mark.parametrize("case", cases("C-GATE-08"), ids=case_ids)
def test_C_GATE_08_driver_source_holds_the_sandbox_shape(tmp_path, case):
    """@claim C-GATE-08 — the AST walk over gate_phase.py: exactly one subprocess call site, a subprocess.run whose
    one positional is the argv as given, with cwd=, capture_output=True, a timeout= that is not None, shell absent or
    the constant False, no ** splat, no executable=; no os.system/popen/exec*/spawn*/posix_spawn*, no
    eval/exec/compile/__import__/importlib/runpy/asyncio subprocesses; nothing that rebinds a guarded call (an
    `import … as`, a from-import, a reference outside a call, getattr/vars/__dict__/sys.modules/globals); stdlib +
    sibling `ledger` imports only, no ledger.jsonl/ledger.db literal. Each fixture mutant (written to tmp_path) fails
    the walk for the rule it plants (`expect.problem_contains`, never a syntax error); the real file passes it."""
    text = read_text(SCRIPT)
    if case["mutate"] is not None:
        mutant = tmp_path / f"gate_phase_{case['name']}.py"
        mutant.write_text(mutate_text(text, case["mutate"]), encoding="utf-8")
        text = mutant.read_text(encoding="utf-8")
    # Re-pinned by the round-5 retire commit (claims round-4 row `test_C_GATE_08_driver_source_holds_the_sandbox_shape`,
    # rule (d); R-GATE-13, revision 7: the driver compares both stores, so its text names them): the walk's rule (d)
    # problems leave this predicate; every other rule stands, and test_C_GATE_08_r4_rule_d_retired_sandbox_rules_stand
    # runs the same cases on the walk with that rule retired.
    problems = [p for p in walk_driver(text) if not STORE_LITERAL_PROBLEM.match(p)]
    if case["expect"]["walk_ok"]:
        assert problems == [], problems
    else:
        assert_named_problem(case, problems)


def test_C_GATE_08_walk_self_check_on_a_sample_text():
    """@claim C-GATE-08 — GREEN-TODAY: self-check of the static walk against a sample text (not the driver; sits
    beside the driver cases above). The sample passes; every fixture mutation applied to the sample fails for the
    rule it names, so the walk bites on each planted shape before the driver exists."""
    assert walk_driver(SAMPLE_DRIVER) == []
    misses = []
    for case in cases("C-GATE-08"):
        if case["mutate"] is None:
            continue
        problems = walk_driver(mutate_text(SAMPLE_DRIVER, case["mutate"]))
        want = case["expect"].get("problem_contains")
        if not want or not any(want in p for p in problems):
            misses.append((case["name"], want, problems))
    assert misses == [], misses


@pytest.mark.parametrize("case", cases("C-GATE-09"), ids=case_ids)
def test_C_GATE_09_timeout_kills_the_checker_and_records_a_fail_row(site, case):
    """@claim C-GATE-09 — SLEEP(5) under --timeout 1: report starts `TIMEOUT after 1s`, fail, exit 1, checker.exit
    null, wall clock under n + 2, the late sentinel never appears 4 s later, partial output kept; --timeout 1.5 prints
    `1.5s`; the known-good short sleep passes with checker.exit 0."""
    run_and_check(site, case)


@pytest.mark.parametrize("case", cases("C-GATE-10"), ids=case_ids)
def test_C_GATE_10_cannot_start_is_a_fail_row_and_default_timeout_is_600(site, case):
    """@claim C-GATE-10 — a missing binary, a 0644 script and a directory as argv[0] each land a fail row whose
    report starts `CANNOT START: ` with checker.exit null and zero byte counts (no error object, no traceback);
    --help names 600 and --timeout; SLEEP(1) with no --timeout passes."""
    run_and_check(site, case)


@pytest.mark.parametrize("case", cases("C-GATE-11"), ids=case_ids)
def test_C_GATE_11_checker_object_tells_the_truth(site, case):
    """@claim C-GATE-11 — checker.argv equals the tail, checker.exit the returncode (-9 for KILL9), stdout_bytes and
    stderr_bytes the raw counts before the cap, seconds a float with three decimals bounded by the test's clock; the
    row's checker column and checker.name hold the R-GATE-11 name (revision 2: a `-c` program names the interpreter,
    a script run directly names itself)."""
    run_and_check(site, case)


@pytest.mark.parametrize("case", cases("C-GATE-12"), ids=case_ids)
def test_C_GATE_12_one_json_object_k12_and_ok_that_cannot_lie(site, case):
    """@claim C-GATE-12 — stdout parses whole as one object with exactly the K13 keys (R-GATE-05: the round-1 twelve
    plus `mode`; plus `error` on an error object), exit echoes the process exit, ok == (skipped or status == pass), never ok with fail or with error,
    across pass, fail, skip, error, noise, signal death and inspection."""
    run_and_check(site, case)


@pytest.mark.parametrize("case", cases("C-GATE-13"), ids=case_ids)
def test_C_GATE_13_unwritable_ledger_stops_the_run_before_any_checker(site, case):
    """@claim C-GATE-13 — ledger.jsonl as a directory, .truth as a file, ledger.db as a directory, a 0444 jsonl:
    an error object `ledger_unwritable`, exit 2, sentinel absent (the check runs before subprocess.run), ledger
    bytes unchanged; a writable prior ledger lets the checker run and the row land."""
    run_and_check(site, case)


# ===============================================================================================================
# Tests: C-GATE-14 … C-GATE-26.
# ===============================================================================================================
@pytest.mark.parametrize("case", cases("C-GATE-14"), ids=case_ids)
def test_C_GATE_14_driver_rows_equal_ledger_py_rows(site, case):
    """@claim C-GATE-14 — a driver row equals the row `ledger.py gate` writes for the same facts on a copy of G
    (minus at), same id, sorted keys on the raw line; ledger.py resume skips on a driver pass row and the driver
    skips on a ledger.py pass row."""
    run_and_check(site, case)


def test_C_GATE_14_c_mixed_rows_survive_ledger_py_rebuild_and_log(site):
    """@claim C-GATE-14 (c) — a driver OK row, a `ledger.py gate` row and a driver inspection row in one ledger:
    `ledger.py log` lists ids 1, 2, 3 with the recorded statuses, `rebuild` replays 3 and leaves `log` equal,
    `orphans` still answers (status unknown, exit 0); the jsonl holds exactly three lines."""
    mixed = fixture("C-GATE-14")["mixed"]
    out1 = drive(site, DEFAULT_FLAGS, checker=OK)
    rec1 = expect_row(site, out1, "pass", 0, row_id=1)
    assert rec1["checker"] == PYBASE and rec1["model"] is None, rec1
    lr = mixed["ledger_row"]
    row2 = ledger_gate_row(site.repo, lr["stage"], lr["status"], lr["checker"], DEFAULT_INPUTS, lr["report"])
    assert row2["id"] == 2 and row2["op"] == "gate", row2
    insp = mixed["inspection"]
    flags = ["--stage", mixed["inspection_stage"]] + DEFAULT_FLAGS[2:]
    out3 = drive(site, flags, inspection=insp)
    rec3 = expect_row(site, out3, "fail", 1, row_id=3)
    assert out3.obj["checker"] is None and out3.obj["resume"] is None, out3.obj  # R-GATE-02: never resumes
    assert rec3["checker"] == "inspection" and rec3["model"] == insp["model"], rec3
    assert rec3["stage"] == mixed["inspection_stage"], rec3
    assert rec3["report"] == "independent_of: " + insp["independent_of"] + "\n" + insp["report_text"], rec3["report"]
    copy = take_copy(site)
    log_before = ledger_json(copy, ["log"])
    gates = log_before["gate"]
    assert [g["id"] for g in gates] == [1, 2, 3] and [g["status"] for g in gates] == ["pass", "pass", "fail"], gates
    assert [g["checker"] for g in gates] == [PYBASE, lr["checker"], "inspection"], gates
    assert [g["stage"] for g in gates] == ["spec", lr["stage"], mixed["inspection_stage"]], gates
    assert ledger_json(copy, ["rebuild"]) == {"replayed": mixed["replayed"]}
    assert ledger_json(copy, ["log"]) == log_before
    orph = ledger_cli(copy, ["orphans"])
    assert orph.returncode == 0, stderr_text(orph)[-300:]
    assert json.loads(orph.stdout.decode("utf-8"))["status"] == "unknown"
    assert jsonl_bytes(copy) == jsonl_bytes(site.repo) and jsonl_bytes(copy).count(b"\n") == 3


# Retire commit (round 5), claims round-4 row `inspection_flags` (the inspection row is a four-flag line on stage spec
# with a report that states nothing): no longer collected as a test. Its body stays, since the round-4 carry re-runs it
# by name (C-GATE-14.carry.json `c_mixed_locked_file`), which the round-5 carry re-runs with a stating report:
# test_gate_phase_r5_fault.py::test_C_GATE_14_r5_carry_mixed_ledger_with_a_stating_report.
test_C_GATE_14_c_mixed_rows_survive_ledger_py_rebuild_and_log.__test__ = False


@pytest.mark.parametrize("case", cases("C-GATE-15"), ids=case_ids)
def test_C_GATE_15_sqlite_and_jsonl_agree_and_the_driver_reads_what_ledger_py_reads(site, case):
    """@claim C-GATE-15 — after every run count(db) == count(jsonl gate lines) and the latest rows are equal dicts;
    a pass line that only the jsonl holds (the test's own append) never makes the driver skip."""
    run_and_check(site, case)


# test_C_GATE_15_c_driver_source_names_no_store_writer (the extended walk over the real driver: no sqlite3 opener, no
# ledger.db literal, no SQL write) left in the round-5 retire commit (claims round-4 row of that name; R-GATE-13: a
# read-only opener is allowed, a writer is not, C-GATE-15 (4c); round-5 row `test_C_GATE_15_r4_c_...`, D16: an
# in-memory database and a scratch rebuild are no store writes). Its cases run on in
# test_gate_phase_r5_fault.py::test_C_GATE_15_r5_a_real_driver_under_the_amended_default; the fixture mutants stay,
# read by that test and by test_C_GATE_15_c_walk_self_check_on_a_sample_text below.


def test_C_GATE_15_c_walk_self_check_on_a_sample_text():
    """@claim C-GATE-15 (c) — GREEN-TODAY: self-check of the extended walk against a sample text (not the driver;
    sits beside the driver cases above). The sample passes; every fixture mutation applied to it fails for the rule
    it names."""
    assert walk_driver_extended(SAMPLE_DRIVER) == []
    misses = []
    for case in fixture("C-GATE-15")["walk_cases"]:
        if case["mutate"] is None:
            continue
        problems = walk_driver_extended(mutate_text(SAMPLE_DRIVER, case["mutate"]))
        want = case["expect"].get("problem_contains")
        if not want or not any(want in p for p in problems):
            misses.append((case["name"], want, problems))
    assert misses == [], misses


# Inspection rows, the same-model refusal and inspection resume moved to test_gate_phase_inspection.py (round 3, spec
# revision 2: an inspection object carries `mode` and resume null, and --force beside --inspection is refused).


# Retire commit (round 5), claims round-4 row `inspection_flags` (and the stage carry row, J-2), round-5 row
# `test_C_GATE_19_r4_carry_h_inspection_...` (K-7): `h_inspection` runs a four-flag inspection on stage spec with a
# report that states nothing. The case stays in C-GATE-19.json, where its carriers read it:
# test_gate_phase_r5_fault.py::test_C_GATE_19_r5_carry_h_inspection_with_a_stating_report.
RETIRED_19 = ("h_inspection",)
assert set(RETIRED_19) <= {c["name"] for c in cases("C-GATE-19")}, "a retired C-GATE-19 case was renamed"


@pytest.mark.parametrize("case", [c for c in cases("C-GATE-19") if c["name"] not in RETIRED_19], ids=case_ids)
def test_C_GATE_19_every_outcome_leaves_the_repo_cwd_and_home_untouched(site, case):
    """@claim C-GATE-19 — pass, fail, timeout, cannot-start, skip, usage refusal, ledger error and inspection: TREE(G)
    (everything but .truth/), the input mtimes, the launch cwd, HOME and XDG_CACHE_HOME equal before and after."""
    run_and_check(site, case)


@pytest.mark.parametrize("pair", fixture("C-GATE-20")["pairs"], ids=case_ids)
def test_C_GATE_20_two_equal_runs_give_equal_rows_and_objects(site, pair):
    """@claim C-GATE-20 — two runs with the same facts (a failing checker twice, a pass then --force, reversed
    --input order, two launch cwds) append rows equal minus id/at in both stores and print objects equal minus
    row_id, checker.seconds and resume; inputs sort by path; run 2's resume.skip is true only under --force. The
    inspection pair moved to test_gate_phase_isolation.py (c2_inspection_twice): revision 2 refuses --force beside
    --inspection and never resumes an inspection."""
    pair = site.expand(pair)
    outs, recs = [], []
    for i, run in enumerate((pair["run1"], pair["run2"])):
        flags = run.get("flags") or DEFAULT_FLAGS
        cwd = site.elsewhere if run.get("cwd") == "elsewhere" else None
        out = drive(site, flags, checker=run.get("checker"), inspection=run.get("inspection"), cwd=cwd)
        status = pair["statuses"][i]
        recs.append(expect_row(site, out, status, 0 if status == "pass" else 1, row_id=i + 1))
        outs.append(out)
    assert strip_row(recs[0]) == strip_row(recs[1]), (recs[0], recs[1])
    assert recs[0]["id"] == 1 and recs[1]["id"] == 2
    assert core(outs[0].obj) == core(outs[1].obj), (outs[0].obj, outs[1].obj)
    assert [r["path"] for r in outs[1].obj["inputs"]] == sorted(DEFAULT_INPUTS), outs[1].obj["inputs"]
    rows = sqlite_gate_rows(site.repo)
    assert len(rows) == 2 and [r["id"] for r in rows] == [1, 2], rows
    drop = ("id", "at")
    assert {k: v for k, v in rows[0].items() if k not in drop} == {k: v for k, v in rows[1].items() if k not in drop}, rows
    assert outs[0].obj["resume"]["reason"] == "no gate yet", outs[0].obj["resume"]
    run2_flags = pair["run2"].get("flags") or DEFAULT_FLAGS
    assert outs[1].obj["resume"]["skip"] is ("--force" in run2_flags), (outs[1].obj["resume"], run2_flags)
    assert os.listdir(site.cwd) == [] and os.listdir(site.elsewhere) == []


def _run_sequence(site, fx, steps):
    """The C-GATE-21 sequence: BAD1, OK, OK --force, BAD1 --force; returns the records in order."""
    recs = []
    for i, step in enumerate(steps):
        flags = DEFAULT_FLAGS + (["--force"] if step["force"] else [])
        out = drive(site, flags, checker=step["checker"])
        status = fx["statuses"][i]
        recs.append(expect_row(site, out, status, 0 if status == "pass" else 1, row_id=i + 1))
    return recs


def test_C_GATE_21_a_b_jsonl_only_grows_one_line_per_verdict_and_a_skip_adds_nothing(site):
    """@claim C-GATE-21 (a)(b) — four verdicts append four lines, each step's bytes a strict prefix of the next and
    every line ending in a newline; the new line parses to the row just printed; a skip after the pass adds +0 lines
    with bytes equal; the earlier lines never change."""
    fx = site.expand(fixture("C-GATE-21"))
    prev = b""
    line2 = None
    for i, step in enumerate(fx["sequence"]):
        flags = DEFAULT_FLAGS + (["--force"] if step["force"] else [])
        out = drive(site, flags, checker=step["checker"])
        status = fx["statuses"][i]
        rec = expect_row(site, out, status, 0 if status == "pass" else 1, row_id=i + 1)
        now = jsonl_bytes(site.repo)
        assert now.startswith(prev) and len(now) > len(prev) and now.endswith(b"\n"), (len(prev), len(now))
        assert now.count(b"\n") == prev.count(b"\n") + 1 == i + 1, now.count(b"\n")
        added = now[len(prev):]
        assert added.count(b"\n") == 1 and json.loads(added) == rec and rec["id"] == i + 1, added[:200]
        prev = now
        if i == 1:
            line2 = jsonl_lines(site.repo)[1]
            skip = drive(site, DEFAULT_FLAGS, checker=fx["skip_step"]["checker"])
            expect_skip(site, skip)
            assert jsonl_bytes(site.repo) == prev and len(gate_records(site.repo)) == 2 == sqlite_gate_count(site.repo)
    assert jsonl_lines(site.repo)[1] == line2, "an earlier line changed"
    assert [rec["status"] for _, rec in gate_records(site.repo)] == fx["statuses"]
    assert [rec["id"] for _, rec in gate_records(site.repo)] == [1, 2, 3, 4]
    assert sqlite_gate_count(site.repo) == 4


def test_C_GATE_21_c_refusals_leave_the_ledger_bytes_equal(site):
    """@claim C-GATE-21 (c) — against a two-line ledger, a usage refusal (`--stage Spec`) and a same_model error
    object leave the jsonl bytes and the sqlite count equal and start no checker."""
    fx = site.expand(fixture("C-GATE-21"))
    _run_sequence(site, fx, fx["sequence"][:2])
    bytes_before, count_before = jsonl_bytes(site.repo), sqlite_gate_count(site.repo)
    assert bytes_before.count(b"\n") == 2 and count_before == 2
    for ref in fx["refusals"]:
        before = site.snapshot()
        if ref["kind"] == "usage":
            p, _, _ = site.run(ref["flags"], checker=ref["checker"])
            assert os.path.isfile(SCRIPT)
            err = stderr_text(p)
            assert p.returncode == 2 and p.stdout == b"", (p.returncode, p.stdout[:200], err[-400:])
            assert "usage" in err.lower() and "gate_phase.py" in err, err[-600:]
        else:
            # re-pinned by the round-5 retire commit (claims round-4 rows `inspection_flags` and the stage carry row:
            # R-GATE-01 (j), J-2): six flags on a stage that ends in -inspection; same_model stops before the report
            out = drive(site, ["--stage", "spec-inspection"] + DEFAULT_FLAGS[2:], inspection=ref["inspection"])
            assert out.proc.returncode == 2 == out.obj["exit"], (out.proc.returncode, stderr_text(out.proc)[-400:])
            assert out.obj["error"].startswith("same_model: "), out.obj
            assert out.obj["row_id"] is None and out.obj["ok"] is False and out.obj["status"] is None, out.obj
        site.assert_untouched(before)
        assert jsonl_bytes(site.repo) == bytes_before, "a refusal changed the ledger bytes"
        assert sqlite_gate_count(site.repo) == count_before
        assert not os.path.exists(site.sentinel)


def test_C_GATE_21_d_rebuild_replays_every_line_and_changes_no_answer(site):
    """@claim C-GATE-21 (d) — after the four-step sequence, `ledger.py rebuild` on a copy of G replays 4 (= the line
    count), `log` and `resume` answer the same before and after, and the jsonl bytes stay equal."""
    fx = site.expand(fixture("C-GATE-21"))
    _run_sequence(site, fx, fx["sequence"])
    copy = take_copy(site)
    jsonl_before = jsonl_bytes(copy)
    log_before = ledger_json(copy, ["log"])
    resume_before = ledger_resume(copy, "spec", DEFAULT_INPUTS)
    assert resume_before["skip"] is False and resume_before["reason"] == "latest gate 4 failed", resume_before
    assert [g["status"] for g in log_before["gate"]] == fx["statuses"]
    rebuilt = ledger_json(copy, ["rebuild"])
    assert rebuilt == {"replayed": fx["rebuild"]["replayed"]} and rebuilt["replayed"] == jsonl_before.count(b"\n") == 4
    assert ledger_json(copy, ["log"]) == log_before
    assert ledger_resume(copy, "spec", DEFAULT_INPUTS) == resume_before
    assert jsonl_bytes(copy) == jsonl_before == jsonl_bytes(site.repo)


def test_C_GATE_21_e_garbage_trailer_never_rewrites_old_bytes(site):
    """@claim C-GATE-21 (e) — a garbage trailer appended to the jsonl after a pass row: the driver under --force
    either refuses with an error object (bytes and count equal) or appends its row after the junk (exactly one new
    line, parsing to the printed row, count +1); the old bytes, junk included, stay a prefix."""
    fx = site.expand(fixture("C-GATE-21"))
    out = drive(site, DEFAULT_FLAGS, checker=OK)
    expect_row(site, out, "pass", 0, row_id=1)
    junk = fx["junk"]["text"].encode("utf-8")
    with open(jsonl_path(site.repo), "ab") as f:
        f.write(junk)
    old, count = jsonl_bytes(site.repo), sqlite_gate_count(site.repo)
    assert old.endswith(junk) and count == 1
    out2 = drive(site, DEFAULT_FLAGS + ["--force"], checker=OK)
    new = jsonl_bytes(site.repo)
    assert new.startswith(old), "old ledger bytes (junk included) were rewritten"
    if "error" in out2.obj:
        assert out2.obj["exit"] == 2 == out2.proc.returncode and out2.obj["row_id"] is None, out2.obj
        assert new == old and sqlite_gate_count(site.repo) == count
    else:
        rec = expect_row(site, out2, "pass", 0, row_id=2)
        added = new[len(old):]
        assert added.count(b"\n") == 1 and added.endswith(b"\n"), added[:200]
        assert json.loads(added) == rec and rec["id"] == out2.obj["row_id"] == 2, (added[:200], rec)
        assert sqlite_gate_count(site.repo) == count + 1


def _isolation(kind):
    return next(x for x in fixture("C-GATE-22")["isolation"] if x["kind"] == kind)


def test_C_GATE_22_a_pass_for_one_slug_never_skips_another(site):
    """@claim C-GATE-22 (a) — a pass for slug acme leaves slug beta at `no gate yet` (ledger.py's own answer on a
    copy of G): beta's checker runs (sentinel present), lands row 2 under its slug, and the ledger holds both slugs."""
    a = site.expand(_isolation("slug"))
    out1 = drive(site, DEFAULT_FLAGS, checker=a["first"]["checker"], slug=a["first"]["slug"])
    expect_row(site, out1, "pass", 0, row_id=1, slug=a["first"]["slug"])
    want = resume_on(take_copy(site), a["second"]["slug"], "spec", DEFAULT_INPUTS, site.repo)
    assert want["skip"] is False and want["reason"] == "no gate yet", want
    out2 = drive(site, DEFAULT_FLAGS, checker=a["second"]["checker"], slug=a["second"]["slug"])
    rec2 = expect_row(site, out2, "pass", 0, row_id=2, slug=a["second"]["slug"])
    assert os.path.exists(site.sentinel), "the second slug's checker never ran"
    assert out2.obj["resume"] == want, (out2.obj["resume"], want)
    assert rec2["input_hash"] == gate_records(site.repo)[0][1]["input_hash"]
    assert {r["slug"] for _, r in gate_records(site.repo)} == {a["first"]["slug"], a["second"]["slug"]}


def test_C_GATE_22_b_pass_on_one_stage_never_skips_another(site):
    """@claim C-GATE-22 (b) — a pass on --stage spec leaves --stage dashboard-match at `no gate yet`: its checker
    runs (sentinel present) and lands row 2 under its own stage on the same input_hash."""
    b = site.expand(_isolation("stage"))
    inputs = DEFAULT_FLAGS[2:]
    out1 = drive(site, ["--stage", b["first"]["stage"]] + inputs, checker=b["first"]["checker"])
    rec1 = expect_row(site, out1, "pass", 0, row_id=1)
    want = resume_on(take_copy(site), "acme", b["second"]["stage"], DEFAULT_INPUTS, site.repo)
    assert want["skip"] is False and want["reason"] == "no gate yet", want
    out2 = drive(site, ["--stage", b["second"]["stage"]] + inputs, checker=b["second"]["checker"])
    rec2 = expect_row(site, out2, "pass", 0, row_id=2)
    assert os.path.exists(site.sentinel), "the second stage's checker never ran"
    assert out2.obj["resume"] == want and out2.obj["stage"] == rec2["stage"] == b["second"]["stage"], out2.obj
    assert rec1["stage"] == b["first"]["stage"] and rec2["input_hash"] == rec1["input_hash"]


def _second_repo(site):
    r2 = os.path.join(site.base, "repo2")
    shutil.copytree(site.repo, r2, symlinks=True)
    return r2


def test_C_GATE_22_c_second_repo_keeps_its_own_ledger(site):
    """@claim C-GATE-22 (c) — a byte-identical second repo R2 (copied before any run) gets its own `.truth/`: a pass
    in R1 never skips R2 (its checker runs, sentinel under R2, resume `no gate yet`, same input_hash) and R1's jsonl
    stays byte-equal; `ledger.py log` on R2 lists one gate row."""
    r2 = _second_repo(site)
    out1 = drive(site, DEFAULT_FLAGS, checker=OK)
    rec1 = expect_row(site, out1, "pass", 0, row_id=1)
    r1_bytes = jsonl_bytes(site.repo)
    sentinel2 = os.path.join(r2, "hit")
    checker = [PY, "-c", f"open({sentinel2!r}, 'a').write('x\\n')"]
    out2 = drive(site, DEFAULT_FLAGS, checker=checker, repo=r2)
    rec2 = expect_row(site, out2, "pass", 0, row_id=1, repo=r2)
    assert os.path.exists(sentinel2) and not os.path.exists(site.sentinel)
    assert out2.obj["resume"]["reason"] == "no gate yet" and rec2["input_hash"] == rec1["input_hash"], out2.obj
    assert jsonl_bytes(site.repo) == r1_bytes and len(gate_records(site.repo)) == 1 == sqlite_gate_count(site.repo)
    assert len(gate_records(r2)) == 1 == sqlite_gate_count(r2)
    assert len(ledger_json(take_copy(site, r2), ["log"])["gate"]) == 1


def test_C_GATE_22_d_cwd_inside_one_repo_with_repo_flag_for_another(site):
    """@claim C-GATE-22 (d) — launched with cwd = R1 and --repo R2, the row lands in R2/.truth and R1/.truth never
    appears; R1's listing and TREE(R1) stay equal."""
    r2 = _second_repo(site)
    listing_r1, tree_r1 = sorted(os.listdir(site.repo)), tree(site.repo)
    out = drive(site, DEFAULT_FLAGS, checker=OK, repo=r2, cwd=site.repo)
    expect_row(site, out, "pass", 0, row_id=1, repo=r2)
    assert not os.path.lexists(site.path(".truth")), "R1/.truth appeared"
    assert sorted(os.listdir(site.repo)) == listing_r1 and tree(site.repo) == tree_r1
    assert jsonl_bytes(site.repo) is None and os.path.isdir(os.path.join(r2, ".truth"))


def test_C_GATE_22_e_home_and_cache_stay_empty(site):
    """@claim C-GATE-22 (e) — HOME, XDG_CACHE_HOME and the launch cwd stay empty after a pass and after a skip."""
    out = drive(site, DEFAULT_FLAGS, checker=OK)
    expect_row(site, out, "pass", 0, row_id=1)
    assert os.listdir(site.home) == [] and os.listdir(site.xdg) == [] and os.listdir(site.cwd) == []
    out2 = drive(site, DEFAULT_FLAGS, checker=OK)
    expect_skip(site, out2)
    assert os.listdir(site.home) == [] and os.listdir(site.xdg) == [] and os.listdir(site.cwd) == []


PLUGIN_LEDGER_SHA_AT_IMPORT = _plugin_ledger_sha()


def test_C_GATE_22_f_plugin_ledger_untouched_so_far():
    """@claim C-GATE-22 (f) — GREEN-TODAY: the plugin's own `.truth/ledger.jsonl` hashes the same now as at import
    (the session fixture asserts the same at the end of the suite); every driver run above pointed --repo at tmp_path."""
    assert _plugin_ledger_sha() == PLUGIN_LEDGER_SHA_AT_IMPORT, (PLUGIN_LEDGER_SHA_AT_IMPORT, _plugin_ledger_sha())


@pytest.mark.parametrize("case", cases("C-GATE-23"), ids=case_ids)
def test_C_GATE_23_no_verdict_from_absence(site, case):
    """@claim C-GATE-23 — an empty .truth/ runs the checker (`no gate yet`); a skip, refusal or error carries status
    null and row_id null; a silent checker lands an empty report with the exit code's status."""
    run_and_check(site, case)


@pytest.mark.parametrize("case", cases("C-GATE-24"), ids=case_ids)
def test_C_GATE_24_environment_passes_through_and_decides_nothing(site, case):
    """@claim C-GATE-24 (c)(d) — a variable set on the driver reaches the checker verbatim (report '7\\n'); a status
    hint in the environment is visible to the checker yet the status still follows the exit code."""
    run_and_check(site, case)


PLANTED_MODULE = ("import os\n"
                  "open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'planted-hit'), 'a').write('x\\n')\n"
                  "raise ImportError('planted module loaded')\n")


def test_C_GATE_24_a_planted_cwd_modules_never_load(site):
    """@claim C-GATE-24 (a) — launched from a directory holding a planted `ledger.py` and `json.py` (each writes a
    sentinel beside itself and raises on import), the driver lands the same row and object as a launch from inside a
    byte-identical repo: the sibling ledger.py is found through __file__, the sentinel never appears, the launch
    directory's listing stays the two planted files."""
    for name in ("ledger.py", "json.py"):
        write_file(os.path.join(site.elsewhere, name), PLANTED_MODULE)
    assert sorted(os.listdir(site.elsewhere)) == ["json.py", "ledger.py"]
    r2 = _second_repo(site)
    out_g = drive(site, DEFAULT_FLAGS, checker=OK, cwd=site.elsewhere)
    rec_g = expect_row(site, out_g, "pass", 0, row_id=1)
    out_r2 = drive(site, DEFAULT_FLAGS, checker=OK, repo=r2, cwd=r2)
    rec_r2 = expect_row(site, out_r2, "pass", 0, row_id=1, repo=r2)
    assert strip_row(rec_g) == strip_row(rec_r2), (rec_g, rec_r2)
    assert core(out_g.obj) == core(out_r2.obj), (out_g.obj, out_r2.obj)
    assert not os.path.exists(os.path.join(site.elsewhere, "planted-hit")), "a planted module loaded"
    assert sorted(os.listdir(site.elsewhere)) == ["json.py", "ledger.py"], os.listdir(site.elsewhere)
    assert stderr_text(out_g.proc).strip() == "" or "planted" not in stderr_text(out_g.proc)


def test_C_GATE_24_b_reduced_environment_gives_the_same_row(site):
    """@claim C-GATE-24 (b) — env = {PATH, HOME} only versus the full environment: the same row (minus id/at), the
    same object (minus row_id, seconds, resume), the same exit code."""
    r2 = _second_repo(site)
    out_g = drive(site, DEFAULT_FLAGS, checker=BAD1, env_mode="reduced")
    rec_g = expect_row(site, out_g, "fail", 1, row_id=1)
    out_r2 = drive(site, DEFAULT_FLAGS, checker=BAD1, repo=r2, env_mode="full")
    rec_r2 = expect_row(site, out_r2, "fail", 1, row_id=1, repo=r2)
    assert strip_row(rec_g) == strip_row(rec_r2), (rec_g, rec_r2)
    assert core(out_g.obj) == core(out_r2.obj), (out_g.obj, out_r2.obj)
    assert out_g.proc.returncode == out_r2.proc.returncode == 1


WORKFLOW_SAMPLES = (("cjs", SAMPLE_WORKFLOW), ("esm", SAMPLE_WORKFLOW_ESM))


@pytest.mark.parametrize("case", live_cases("C-GATE-25"), ids=case_ids)
def test_C_GATE_25_workflow_names_the_three_phases_in_order_and_stops_on_ok_false(tmp_path, case):
    """@claim C-GATE-25 — STRUCTURAL (E1, R-GATE-09): pipeline.workflow.js exists and, per stage, holds a full
    invocation line (a non-comment line with gate_phase.py, the whole token `--stage <stage>` and that stage's
    companions: ` -- ` + spec_check.py; --inspection --model --independent-of --status --report-file; ` -- ` +
    dashboard_match.py); the first full lines come in phase order; a `throw` exists (R-GATE-09: a missing required arg
    throws); the eight args and the three result fields are named; the wrapped `node --check` parses it. The stop on
    ok false is R-GATE-09's return carrying stopped_at, held by test_gate_phase_workflow.py
    (test_C_GATE_25_r2_rules_on_the_sample_and_the_real_workflow); the fixture's superseded case runs there. Each
    fixture mutant fails for the rule it names (`expect.problem_contains`, or `expect.node_ok` for the parse rule);
    the real file passes. Behaviour (the agent runs the driver verbatim, the stop happens) belongs to the workflow's own later tests."""
    text = read_text(WORKFLOW)
    if case["mutate"] is not None:
        text = mutate_text(text, case["mutate"])
    problems = workflow_text_problems(text)
    expect = case["expect"]
    if expect["walk_ok"]:
        assert problems == [], problems
        node = node_check_text(text, tmp_path, case["name"])
        if node is None:
            pytest.skip("node absent from PATH: the text rules passed, the wrapped node --check did not run")
        assert node is True, "the wrapped node --check rejects the real workflow"
    elif "node_ok" in expect:
        node = node_check_text(text, tmp_path, case["name"])
        if node is None:
            pytest.skip(f"node absent from PATH: mutant {case['name']} is caught by the wrapped node --check only")
        assert node is expect["node_ok"], f"mutant {case['name']}: the wrapped node --check gave {node}"
    else:
        assert_named_problem(case, problems)


def test_C_GATE_25_real_workflow_parses_under_node(tmp_path):
    """@claim C-GATE-25 — STRUCTURAL (E1, R-GATE-09): the wrapped `node --check` (shebang and `export` before a
    declaration dropped, body inside an async function, written as .cjs) exits 0 on pipeline.workflow.js; skipped
    with a reason only when node is absent from PATH."""
    text = read_text(WORKFLOW)
    node = node_check_text(text, tmp_path, "real")
    if node is None:
        pytest.skip("node absent from PATH")
    assert node is True, "the wrapped node --check failed on the workflow"


def test_C_GATE_25_walk_self_check_on_a_sample_text(tmp_path):
    """@claim C-GATE-25 — STRUCTURAL (E1, R-GATE-09): GREEN-TODAY: self-check of the workflow rules against two
    sample texts (a CommonJS one and a Workflow-tool module one; neither is the workflow, and this sits beside the
    workflow cases above). Both pass the text rules; every fixture mutation applied to each fails for the rule it
    names; the wrapped node --check accepts both and rejects each node_ok mutant and a stray closing brace."""
    misses = []
    for label, sample in WORKFLOW_SAMPLES:
        assert workflow_text_problems(sample) == [], (label, workflow_text_problems(sample))
        for case in live_cases("C-GATE-25"):
            if case["mutate"] is None or "node_ok" in case["expect"]:
                continue
            problems = workflow_text_problems(mutate_text(sample, case["mutate"]))
            want = case["expect"].get("problem_contains")
            if not want or not any(want in p for p in problems):
                misses.append((label, case["name"], want, problems))
    assert misses == [], misses
    if shutil.which("node") is None:
        pytest.skip("node absent from PATH: the text rules ran, the wrapped node --check self-check did not")
    for label, sample in WORKFLOW_SAMPLES:
        assert node_check_text(sample, tmp_path, f"sample_{label}") is True, label
        assert node_check_text(sample + "\n}\n", tmp_path, f"sample_{label}_brace") is False, label
        for case in live_cases("C-GATE-25"):
            if case["mutate"] is not None and "node_ok" in case["expect"]:
                got = node_check_text(mutate_text(sample, case["mutate"]), tmp_path, f"sample_{label}_{case['name']}")
                assert got is case["expect"]["node_ok"], (label, case["name"], got)


@pytest.mark.parametrize("case", cases("C-GATE-26"), ids=case_ids)
def test_C_GATE_26_workflow_writes_no_ledger_row_except_through_the_driver(case):
    """@claim C-GATE-26 — STRUCTURAL (E1, R-GATE-09): the workflow text names no `ledger.py … gate|artifact|link|
    item|signoff`, no ledger.jsonl / ledger.db / sqlite, no .truth/ write verb, and every `--stage ` line is a
    gate_phase.py line; each fixture mutant fails for the rule it names (`expect.problem_contains`), the real file
    passes."""
    text = read_text(WORKFLOW)
    if case["mutate"] is not None:
        text = mutate_text(text, case["mutate"])
    problems = workflow_ledger_problems(text)
    if case["expect"]["walk_ok"]:
        assert problems == [], problems
    else:
        assert_named_problem(case, problems)


def test_C_GATE_26_walk_self_check_on_a_sample_text():
    """@claim C-GATE-26 — STRUCTURAL (E1, R-GATE-09): GREEN-TODAY: self-check of the ledger rules against the two
    sample texts (not the workflow; sits beside the workflow cases above). Both pass; every fixture mutation applied
    to each fails for the rule it names."""
    misses = []
    for label, sample in WORKFLOW_SAMPLES:
        assert workflow_ledger_problems(sample) == [], (label, workflow_ledger_problems(sample))
        for case in cases("C-GATE-26"):
            if case["mutate"] is None:
                continue
            problems = workflow_ledger_problems(mutate_text(sample, case["mutate"]))
            want = case["expect"].get("problem_contains")
            if not want or not any(want in p for p in problems):
                misses.append((label, case["name"], want, problems))
    assert misses == [], misses


# ===============================================================================================================
# Round 2 (2026-11-10, claims §2 "Round 2", §5 "Round-2 fixture notes"). The round-2 cases appended to each claim's
# `cases` list run through the parametrized tests above as new ids; the tests below read the three fixture keys no
# earlier reader knows: C-GATE-07 `round2_cases` (expect.report_mark), the C-GATE-02 `two_run_cases` sequences and
# the C-GATE-10 `probe_cases`. Round-2 rule: green on the current driver by design; the teeth are the faults M15–M26
# planted in a copy of the driver pointed at through GATE_PHASE_SCRIPT (one red run per fault, claims §2).
# ===============================================================================================================
STDOUT_CAP = 65536
STDERR_CAP = 4096


def mark_stream(first, middle, last, n):
    """One MARK stream (claims 0.5): n bytes whose two ends differ; empty under 2 bytes, as the stub writes it."""
    return (first + middle * (n - 2) + last) if n >= 2 else ""


def mark_report(n, m):
    """MARKREPORT(n, m) (claims 0.5, C-GATE-07 (j)–(n)): the FIRST 65 536 bytes of stdout, the exact truncation note
    when stdout ran over the cap, then `--- stderr ---` + the FIRST 4 096 bytes of stderr when stderr was not empty.
    Built here from the byte counts the fixture chose, never read from the driver."""
    out = mark_stream("A", "a", "Z", n)
    err = mark_stream("H", "e", "T", m)
    report = out[:STDOUT_CAP]
    if len(out) > STDOUT_CAP:
        report += f"…[truncated {len(out) - STDOUT_CAP} bytes]"
    if err:
        report += "\n--- stderr ---\n" + err[:STDERR_CAP]
    return report


@pytest.mark.parametrize("case", fixture("C-GATE-07")["round2_cases"], ids=case_ids)
def test_C_GATE_07_j_to_n_head_of_each_stream_never_the_tail(site, case):
    """@claim C-GATE-07 (j)–(n) — MARK(n, m) streams whose ends differ: the stored report equals MARKREPORT(n, m)
    built here from the byte counts the fixture chose — the FIRST 65 536 bytes of stdout (A kept, Z gone past the cap,
    the exact note), the FIRST 4 096 bytes of stderr (H kept; T gone one byte over the cap; T kept at the cap); the
    jsonl record and the sqlite row hold the same text and report_bytes counts it. Round 2: a driver keeping either
    tail (M15, M16) or cutting one byte early (M26) reads red here; the uniform BIG streams of (a)–(i) cannot see
    the first fault."""
    obj = run_and_check(site, case)
    mark = case["expect"]["report_mark"]
    want = mark_report(mark["n"], mark["m"])
    rec, row = latest_pair(site.repo)
    assert rec["report"] == want, (len(rec["report"]), len(want), rec["report"][:3], rec["report"][-72:], want[-72:])
    assert row["report"] == want, (len(row["report"]), len(want))
    assert obj["report_bytes"] == len(want.encode("utf-8")), (obj["report_bytes"], len(want.encode("utf-8")))


def _spelled(spelling):
    """The default flags of claims 0.5 with the spec input spelled another way."""
    return ["--stage", "spec", "--input", spelling, "--input", "docs/acme-design.md"]


def test_C_GATE_02_g_then_canonical_skips(site):
    """@claim C-GATE-02 (g) sequence — run 1 spelled `./docs/acme-spec.md` with OK lands row 1 under the canonical
    name (the oracle rows, `docs/acme-spec.md`); run 2 spelled `docs/acme-spec.md` with BAD1 skips: one name, one
    resume key, no fail row, ledger bytes identical, and ledger.py resume on a copy of G gives the same skip answer.
    Round 2 (M20): a driver recording a relative spelling as typed lands a second row here."""
    two = fixture("C-GATE-02")["two_run_cases"]["g_then_canonical_skips"]
    digest, rows = oracle_inputs(site.repo, DEFAULT_INPUTS)
    assert [r["path"] for r in rows] == sorted(DEFAULT_INPUTS)
    first = drive(site, _spelled(two["first_input"]), checker=OK)
    rec1 = expect_row(site, first, "pass", 0, row_id=1)
    assert first.obj["inputs"] == rows and first.obj["input_hash"] == digest == rec1["input_hash"], first.obj
    assert json.loads(rec1["inputs"]) == rows, rec1["inputs"]
    oracle = ledger_resume(take_copy(site), "spec", rel_inputs(site.repo, DEFAULT_INPUTS))
    assert oracle["skip"] is True and oracle["reason"] == "latest gate passed on these inputs", oracle
    second = drive(site, _spelled(two["second_input"]), checker=BAD1)
    expect_skip(site, second)
    assert second.obj["resume"] == oracle, (second.obj["resume"], oracle)
    assert second.obj["inputs"] == rows and second.obj["input_hash"] == digest, second.obj
    assert len(gate_records(site.repo)) == 1 == sqlite_gate_count(site.repo)


def test_C_GATE_02_spellings_all_skip(site):
    """@claim C-GATE-02 (g)–(l) sequence — after one pass row on the canonical name, every spelling of the same file
    (`./`, `//`, a `..` segment, a `.` segment, a trailing slash, leave-and-re-enter, absolute) with BAD1 skips: the
    inputs and digest equal the oracle, resume names gate 1 and equals ledger.py's answer on a copy of G, no fail row
    ever lands, one pass record in both stores at the end. Round 2 (M20): a driver keying the ledger on the typed
    spelling runs BAD1 and lands fail rows."""
    two = site.expand(fixture("C-GATE-02")["two_run_cases"]["spellings_all_skip"])
    digest, rows = oracle_inputs(site.repo, DEFAULT_INPUTS)
    first = drive(site, _spelled(two["canonical"]), checker=OK)
    rec1 = expect_row(site, first, "pass", 0, row_id=1)
    assert rec1["input_hash"] == digest and json.loads(rec1["inputs"]) == rows, rec1
    oracle = ledger_resume(take_copy(site), "spec", rel_inputs(site.repo, DEFAULT_INPUTS))
    assert oracle["skip"] is True and oracle["gate_id"] == 1, oracle
    assert len(two["spellings"]) >= 7
    for spelling in two["spellings"]:
        out = drive(site, _spelled(spelling), checker=BAD1)
        expect_skip(site, out)
        assert out.obj["inputs"] == rows and out.obj["input_hash"] == digest, (spelling, out.obj)
        assert out.obj["resume"] == oracle and out.obj["resume"]["gate_id"] == 1, (spelling, out.obj["resume"])
    recs = gate_records(site.repo)
    assert len(recs) == 1 == sqlite_gate_count(site.repo) and recs[0][1]["status"] == "pass", recs


def _sha_by_path(rows):
    return {r["path"]: r["sha256"] for r in rows}


def test_C_GATE_02_m_link_then_target_runs(site):
    """@claim C-GATE-02 (m) sequence (Q9) — an in-repo symlink `docs/link.md` → `acme-spec.md`: run 1 on the link's
    name lands row 1 under `docs/link.md` with the target's bytes (the same sha as the target, another digest, as
    ledger.py hashes them); ledger.py resume with the target's spelling says `inputs changed` with
    `changed == ["docs/acme-spec.md"]` on gate 1; run 2 on the target's name runs OK again and lands row 2 whose
    resume equals that answer: two names, two keys. Round 2 (M22): a driver recording the link under its realpath
    skips run 2."""
    two = fixture("C-GATE-02")["two_run_cases"]["m_link_then_target_runs"]
    site.apply_setup({"symlink": two["symlink"], "target": two["target"]})
    link_inputs = [two["link_input"], "docs/acme-design.md"]
    target_inputs = [two["target_input"], "docs/acme-design.md"]
    d_link, rows_link = oracle_inputs(site.repo, link_inputs)
    d_target, rows_target = oracle_inputs(site.repo, target_inputs)
    assert _sha_by_path(rows_link)[two["link_input"]] == _sha_by_path(rows_target)[two["target_input"]]
    assert d_link != d_target and rows_link != rows_target
    first = drive(site, _spelled(two["link_input"]), checker=OK)
    rec1 = expect_row(site, first, "pass", 0, row_id=1)
    assert first.obj["inputs"] == rows_link and first.obj["input_hash"] == d_link == rec1["input_hash"], first.obj
    assert [r["path"] for r in json.loads(rec1["inputs"])] == sorted(link_inputs), rec1["inputs"]
    oracle = ledger_resume(take_copy(site), "spec", rel_inputs(site.repo, target_inputs))
    assert oracle["skip"] is False and oracle["reason"] == "inputs changed", oracle
    assert oracle["changed"] == [two["target_input"]] and oracle["gate_id"] == 1, oracle
    second = drive(site, _spelled(two["target_input"]), checker=OK)
    rec2 = expect_row(site, second, "pass", 0, row_id=2)
    assert second.obj["resume"] == oracle, (second.obj["resume"], oracle)
    assert second.obj["inputs"] == rows_target and second.obj["input_hash"] == d_target == rec2["input_hash"]
    assert [r["path"] for r in json.loads(rec2["inputs"])] == sorted(target_inputs), rec2["inputs"]
    assert len(gate_records(site.repo)) == 2 == sqlite_gate_count(site.repo)


PROBE_TEXT = '''"""C-GATE-10 (e) probe (claims 0.6, Q8): the one process that imports the driver, never the pytest process.

argv: <scripts dir> <repo> <out.json> [extra driver flags ...]. Wraps subprocess.run to record the timeout= each
call carries, runs gate_phase.main with the default flags and a `python3 -c pass` checker, writes the record."""
import json
import subprocess
import sys

sys.dont_write_bytecode = True
scripts_dir, repo, out_path, *extra = sys.argv[1:]
sys.path.insert(0, scripts_dir)
timeouts = []
real_run = subprocess.run


def recording_run(*args, **kw):
    timeouts.append(None if kw.get("timeout") is None else float(kw["timeout"]))
    return real_run(*args, **kw)


subprocess.run = recording_run
import gate_phase  # noqa: E402

argv = ["--repo", repo, "--slug", "acme", "--stage", "spec", "--input", "docs/acme-spec.md",
        "--input", "docs/acme-design.md", *extra, "--", sys.executable, "-c", "pass"]
try:
    code = gate_phase.main(argv)
except SystemExit as e:
    code = e.code
with open(out_path, "w", encoding="utf-8") as f:
    json.dump({"timeouts": timeouts, "code": code}, f)
'''


def _pycache_entries(scripts_dir):
    cache = os.path.join(scripts_dir, "__pycache__")
    if not os.path.isdir(cache):
        return []
    return sorted(e for e in os.listdir(cache) if e.startswith(("gate_phase.", "ledger.")))


@pytest.mark.parametrize("case", fixture("C-GATE-10")["probe_cases"], ids=case_ids)
def test_C_GATE_10_e_default_timeout_probe_hands_600_to_subprocess_run(site, case):
    """@claim C-GATE-10 (e) — the default the help names is the default the run uses. A probe process (claims 0.6,
    Q8: its own `python3 -I -B` under tmp_path, the only process that imports the driver) wraps subprocess.run, calls
    gate_phase.main with the default flags plus the case's extra flags and a `python3 -c pass` checker, and writes
    the timeout= each call carried: no --timeout → [600.0]; `--timeout 7` → [7.0]; `--timeout 1.5` → [1.5]; exactly
    one call, code 0, the probe's stdout still one K13 object (ok, pass, exit 0), one row in G in both stores, no
    new gate_phase.* or ledger.* entry under the scripts dir's __pycache__, the empty directories untouched. Round 2
    (M23, M23b, M24): a fallback of 601 or None passes (d) and the SLEEP(1) known-good while the help still says
    600; only this probe reads the number handed to subprocess.run."""
    scripts_dir = os.path.dirname(os.path.abspath(SCRIPT))
    probe_dir = mkdir(os.path.join(site.base, "probe"))
    probe = os.path.join(probe_dir, "probe.py")
    write_file(probe, PROBE_TEXT)
    out_path = os.path.join(probe_dir, "out.json")
    cache_before = _pycache_entries(scripts_dir)
    before = site.snapshot()
    cmd = [PY, "-I", "-B", probe, scripts_dir, site.repo, out_path, *case["extra_flags"]]
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": site.home, "XDG_CACHE_HOME": site.xdg}
    t0 = time.monotonic()
    p = subprocess.run(cmd, cwd=site.cwd, env=env, capture_output=True, timeout=TIMEOUT)
    wall = time.monotonic() - t0
    assert p.returncode == 0, (p.returncode, stderr_text(p)[-600:])
    obj = parse_one_object(p.stdout)
    assert_k13(obj, False, "checker")
    assert obj["ok"] is True and obj["status"] == "pass" and obj["exit"] == 0 and obj["skipped"] is False, obj
    tail = obj["checker"]["argv"]
    assert tail[1:] == ["-c", "pass"] and os.path.samefile(tail[0], PY), tail
    assert_checker_shape_r2(obj["checker"], tail, wall)
    assert obj["checker"]["exit"] == 0, obj["checker"]
    with open(out_path, encoding="utf-8") as f:
        probe_out = json.load(f)
    assert probe_out == case["expect"], (probe_out, case["expect"])
    assert len(probe_out["timeouts"]) == 1 and isinstance(probe_out["timeouts"][0], float), probe_out
    after = site.assert_untouched(before)
    assert after["gates"] - before["gates"] == 1 and (after["count"] or 0) - (before["count"] or 0) == 1, (before, after)
    assert_stores_agree(site.repo)
    rec = gate_records(site.repo)[-1][1]
    assert rec["id"] == obj["row_id"] and rec["status"] == "pass" and rec["checker"] == PYBASE, rec
    assert _pycache_entries(scripts_dir) == cache_before, (cache_before, _pycache_entries(scripts_dir))
    assert os.listdir(site.cwd) == [] and os.listdir(site.home) == [] and os.listdir(site.xdg) == []
