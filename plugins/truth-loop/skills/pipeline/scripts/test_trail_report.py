"""Lane report of the trail tests: C-TRAIL-01 to 04, 08, 09, 12, 16 and 21 to 23 of docs/specs/trail-claims.md.

  C-TRAIL-01  derive prints one report of the fixed shape and writes nothing
  C-TRAIL-02  exit code, token and detail agree; the word order holds (nine fixtures, five combinations)
  C-TRAIL-03  a bad call exits 2, writes nothing and never looks like a verdict; drive fails closed on a mute driver
  C-TRAIL-04  counts and element words follow the fixture
  C-TRAIL-08  a stage of SEVEN that reads red stops the run with UPSTREAM_NOT_GREEN
  C-TRAIL-09  no flag, variable or file skips a stage, accepts a stale pin or refreshes one
  C-TRAIL-12  edges come from the four artifacts only
  C-TRAIL-16  an unreadable edge source stops the run with EDGE_SOURCE_UNREADABLE
  C-TRAIL-21  a node with no edge on one side reads ORPHAN, both ways, and nothing waives it
  C-TRAIL-22  no link row cures an orphan; ledger.py orphans never gives the verdict (row 22c holds at BASE)
  C-TRAIL-23  an empty element set reads TRAIL_EMPTY and fails

Every test names its claims in @claim tags. The file imports at BASE with no trail_gate.py: the script is never loaded at
module top, and a test that needs it asserts the file first (red, never a skip). A sample build of trail_gate.py written
here from the claims (SAMPLE_TR_SRC, with a sample of spec_check.py --edges) is the green side: every claim's rows read green
on it, and each patched copy (temp folder outside the repo) turns its claim's rows red. The judges of 01, 02, 03, 04 and 09c
also run on stored bad observations. Fixtures are scratch repos built per test: GREEN7 through gate_phase.py --force.
The seam of claims 0.7 is not used in this lane (rows that need it sit in the pins lane).

Run:   PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p xdist.plugin -n auto test_trail_report.py
Regen: python3 test_trail_report.py --regen
"""
# ---------------------------------------------------------------------------------------------------------
# Shared kit (copied into each lane file: a lane builds the fixtures it needs again in its own file).
# Oracles come from this file's own hashlib, its own git calls and the row reader (T-OWN), never from TR.
# ---------------------------------------------------------------------------------------------------------
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parents[2]
DOC = "docs/specs/trail-claims.md"
TR = HERE / "trail_gate.py"
GPS, LGS, SCS, PWS = (HERE / "gate_phase.py", HERE / "ledger.py", HERE / "spec_check.py", HERE / "pipeline.workflow.js")
BASE_NAMED = "5eceed963283ab013685967bc4f7703ccdda25ac"
BASE_TREE = "af6d2e04dae0e70d540cda5671dc70b0743ede44"
BASE_TABLE = {  # name: (newlines, sha256) at BASE, from the header table of the claims doc
    "ledger.py": (265, "d5dee7bd2832221545b7805d89aa8faafca46e6cc5607605e9ce5f28426ab985"),
    "spec_check.py": (418, "4b82c10a02747db79b25c4b7500b5e138a11533db7afc0623ca8618d4c4fb25c"),
    "pipeline.workflow.js": (666, "cd917154f200541f6ab79be9d401428d372422aeb2348d712df4b8800d3d6bea"),
}
SEVEN = ["spec", "spec-inspection", "claim", "test", "review", "handoff", "codebase"]
HEX64 = re.compile(r"[0-9a-f]{64}")
K8 = {"schema", "token", "detail", "nodes", "edges", "orphans", "elements", "commit"}
FAKE_H = "0123456789abcdef0123456789abcdef01234567"
TIMEOUT = 60


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode("utf-8")).hexdigest()


def need_tr():
    """The script under test. Absent at BASE: the test reads red here, never skipped (T-NOSKIP)."""
    assert TR.is_file(), "skills/pipeline/scripts/trail_gate.py is absent: red until the build lands"


def git(*args, cwd=None, check=False):
    p = subprocess.run(["git", *args], cwd=str(cwd or PLUGIN), capture_output=True, timeout=TIMEOUT)
    if check:
        assert p.returncode == 0, f"git {' '.join(args)}: {p.stderr[-300:]!r}"
    return p


_BASE = {}


def prefix():
    p = git("rev-parse", "--show-prefix")
    assert p.returncode == 0, "git absent or the plugin is no checkout: red, never a skip"
    return p.stdout.decode().strip()


def base_commit():
    """BASE: the named SHA when git has it, else the commit whose plugin tree equals the pinned tree hash."""
    if "c" in _BASE:
        return _BASE["c"]
    found = None
    if git("cat-file", "-e", BASE_NAMED + "^{commit}").returncode == 0:
        found = BASE_NAMED
    else:
        pre = prefix().rstrip("/")
        revs = git("rev-list", "--all").stdout.decode().split()
        q = "".join(f"{c}:{pre}\n" for c in revs).encode()
        p = subprocess.run(["git", "cat-file", "--batch-check"], cwd=str(PLUGIN), input=q, capture_output=True,
                           timeout=TIMEOUT)
        for c, line in zip(revs, p.stdout.decode().splitlines()):
            if line.split(" ")[0] == BASE_TREE:
                found = c
                break
    _BASE["c"] = found
    return found


def base_text(name):
    """The BASE bytes of one script under change, checked against the doc's digest and newline count (X0)."""
    b = base_commit()
    assert b, "BASE not found in this repo (neither the named SHA nor a commit with the pinned plugin tree)"
    p = git("show", f"{b}:{prefix()}skills/pipeline/scripts/{name}")
    assert p.returncode == 0, f"git show BASE:{name} failed"
    nl, dg = BASE_TABLE[name]
    assert p.stdout.count(b"\n") == nl and sha(p.stdout) == dg, f"{name} at BASE differs from the doc's table"
    return p.stdout


def mutate(text, anchor, repl):
    assert text.count(anchor) == 1, f"patch anchor must occur once: {anchor[:50]!r}"
    return text.replace(anchor, repl)


def put_base(name, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(base_text(name))
    return folder / name


class R:
    def __init__(self, code, out, err):
        self.code, self.out, self.err = code, out, err

    @property
    def text(self):
        return self.out.decode("utf-8", "replace")

    def json(self):
        return json.loads(self.out)

    def obs(self):
        return {"exit": self.code, "stdout": self.out.decode("utf-8", "replace"), "stderr": self.err.decode("utf-8", "replace")}


def run(argv, cwd=None, env=None, timeout=TIMEOUT, interp=("python3", "-I")):
    """One subprocess: fresh empty cwd, fresh HOME, env of PATH, HOME and LANG only (plus named vars), 60 s."""
    e = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": tempfile.mkdtemp(prefix="home-"), "LANG": "C.UTF-8"}
    e.update(env or {})
    cwd = cwd or tempfile.mkdtemp(prefix="cwd-")
    try:
        p = subprocess.run([*interp, *[str(a) for a in argv]], cwd=str(cwd), env=e, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        pytest.fail(f"timeout after {timeout}s: {argv[:3]}")
    return R(p.returncode, p.stdout, p.stderr)


def jl(repo):
    f = Path(repo) / ".truth" / "ledger.jsonl"
    return f.read_bytes() if f.exists() else b""


def rows(repo):
    """The row reader: each jsonl line through json.loads."""
    return [json.loads(x) for x in jl(repo).decode().splitlines() if x.strip()]


def gate_rows(repo, stage=None, slug=None):
    return [r for r in rows(repo) if r.get("op") == "gate" and (stage is None or r["stage"] == stage)
            and (slug is None or r["slug"] == slug)]


def link_rows(repo):
    return [r for r in rows(repo) if r.get("op") == "link"]


def dec_inputs(row):
    return json.loads(row["inputs"])


def listing(repo):
    out = []
    for dp, dn, fn in os.walk(repo):
        dn[:] = [d for d in dn if d != ".git"]
        for f in fn:
            p = os.path.join(dp, f)
            out.append((os.path.relpath(p, repo), sha(open(p, "rb").read())))
    return sorted(out)


def refs(repo):
    return (git("for-each-ref", cwd=repo).stdout, git("rev-parse", "HEAD", cwd=repo).stdout)


def ledger_bytes(repo):
    t = Path(repo) / ".truth"
    db = (t / "ledger.db").read_bytes() if (t / "ledger.db").exists() else b""
    return (jl(repo), db, sorted(os.listdir(t)) if t.exists() else [])


# ---- the scratch repo WHOLE and its variants (claims 0.5) ---------------------------------------------------------
ELNAMES = {"01": "Frame", "02": "Lid", "03": "Hinge", "04": "Latch"}
T_BYTES = {"a": "a = 1\n", "b": "b = 2\n", "c": "c = 3\n"}


def design_text(ids, again=""):
    s = "# Widget design\n\n"
    for i in ids:
        s += f"## E-ACME-{i} · {ELNAMES[i]}{again}\nOne prose line for {ELNAMES[i]}.\n\n"
    return s


def spec_text(reqs):
    """reqs: list of (n, [cited element ids])."""
    s = "# Widget — spec\n\n## Requirements\n\n"
    for n, cites in reqs:
        s += f"#### R-ACME-{n} · Requirement {n}\n"
        if cites:
            s += "Elements: " + ", ".join(f"E-ACME-{c}" for c in cites) + "\n"
        s += f"The widget part {n} works.\nPass/fail: check part {n}; it works.\n\n"
    return s + "## Non-goals\n- Paint.\n\n## Open questions\n- Which color? Default: grey.\n"


def claims_text(ns):
    s = "# Widget claims\n\n"
    for n in ns:
        s += f"#### C-ACME-{n} · Claim {n}\nCovers: R-ACME-{n}\nThe part {n} works.\n\n"
    return s


LETTER = {"01": "a", "02": "b", "03": "c"}


class Scratch:
    """@REPO@: one commit H holds every file; the ledger is initialised after it, so `.truth/` stays untracked."""

    def __init__(self, tmp, variant="WHOLE", slug="widget", commit=True):
        self.tmp = Path(tmp)
        self.repo = str(self.tmp / "repo")
        self.out = self.tmp / "out"
        self.out.mkdir(parents=True, exist_ok=True)
        self.variant, self.slug = variant, slug
        ns = ["01", "02", "03"] if variant == "THREE" else ["01", "02"]
        self.ns = ns
        self.spec, self.claims = "docs/specs/widget-spec.md", "docs/specs/widget-claims.md"
        self.map, self.handoff = "docs/specs/widget-claims-map.json", "docs/specs/widget-handoff.json"
        self.design = "docs/design/widget-design.md"
        self.extra = "docs/design/widget-extra.md"
        self.designs = [self.design] + ([self.extra] if variant == "TWO-DOCS" else [])
        self.tests = [f"tests/test_widget_{LETTER[n]}.py" for n in ns]
        files = {}
        if variant == "TWO-DOCS":
            files[self.design] = design_text(["01"])
            files[self.extra] = design_text(["02"])
        else:
            files[self.design] = design_text(ns)
        cites = [(n, [n]) for n in ns]
        if variant == "FAN":
            cites = [("01", ["01", "02"]), ("02", ["02"])]
        files[self.spec] = spec_text(cites)
        files[self.claims] = claims_text(ns)
        files[self.map] = json.dumps(self.map_obj(), indent=1)
        for t in self.tests:
            files[t] = T_BYTES[re.search(r"_([abc])\.py", t).group(1)]
        files[self.handoff] = json.dumps(self.handoff_obj(files))
        for s in SEVEN:
            files[f"notes/{s}.txt"] = f"private input of {s}\n"
        self.files0 = files
        Path(self.repo).mkdir(parents=True, exist_ok=True)
        git("init", "-q", "-b", "main", cwd=self.repo, check=True)
        git("config", "user.name", "acme", cwd=self.repo, check=True)
        git("config", "user.email", "acme@example.invalid", cwd=self.repo, check=True)
        for k, v in files.items():
            self.write(k, v)
        if commit:
            self.commit_all("widget")
            self.H = self.head()
            self.tree = git("rev-parse", "HEAD^{tree}", cwd=self.repo).stdout.decode().strip()
            r = run([LGS, "--repo", self.repo, "init"])
            assert r.code == 0, r.err
        self.model_n = 0

    # -- files
    def map_obj(self):
        return {"claims": {f"C-ACME-{n}": {"tests": [f"tests/test_widget_{LETTER[n]}.py"], "covers": [f"R-ACME-{n}"]}
                           for n in self.ns}}

    def handoff_obj(self, files):
        return {"test_files": [{"path": t, "sha256": sha(files[t])} for t in self.tests]}

    def p(self, rel):
        return Path(self.repo) / rel

    def write(self, rel, text):
        f = self.p(rel)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))

    def read(self, rel):
        return self.p(rel).read_bytes()

    def append(self, rel, text="\n"):
        self.write(rel, self.read(rel) + (text if isinstance(text, bytes) else text.encode()))

    def set_json(self, rel, obj):
        self.write(rel, json.dumps(obj, indent=1))

    def commit_all(self, msg):
        git("add", "-A", cwd=self.repo, check=True)
        git("commit", "-q", "-m", msg, cwd=self.repo, check=True)
        return self.head()

    def head(self):
        return git("rev-parse", "HEAD", cwd=self.repo).stdout.decode().strip()

    # -- calls
    def flags(self, designs=None, slug=None):
        d = self.designs if designs is None else designs
        f = ["--repo", self.repo, "--slug", slug or self.slug, "--spec", self.spec]
        for x in d:
            f += ["--design", x]
        return f + ["--claims", self.claims, "--map", self.map, "--handoff", self.handoff]

    def stub(self, kind, commit=None, tree=None):
        f = self.out / (f"{kind}.py" if kind != "code" else f"code-{(commit or self.H)[:8]}.py")
        if kind == "ok":
            f.write_text('print("{}")\n')
        elif kind == "bad":
            f.write_text('import sys\nprint("{}")\nsys.exit(1)\n')
        elif kind == "code":
            f.write_text("import json\nprint(json.dumps({'commit': %r, 'tree': %r}))\n" % (commit or self.H, tree or self.tree))
        else:  # raw text: kind = ("raw", text, code)
            raise AssertionError(kind)
        return f

    def raw_stub(self, name, text, code=0):
        f = self.out / name
        f.write_text("import sys\nsys.stdout.write(%r)\nsys.exit(%d)\n" % (text, code))
        return f

    def gp(self, stage, inputs, checker=None, extra=(), model=None):
        """One GP call through --force (never LG gate). Returns the parsed answer and the R."""
        ck = checker or self.stub("ok")
        argv = [GPS, "--repo", self.repo, "--slug", self.slug, "--stage", stage]
        for i in inputs:
            argv += ["--input", i]
        argv += ["--force", *extra]
        if model:
            argv += ["--model", model]
        argv += ["--", "python3", ck]
        r = run(argv)
        return r

    def inputs_of(self, stage, tests=None, omit=()):
        t = self.tests if tests is None else tests
        s, c, m, h = self.spec, self.claims, self.map, self.handoff
        d = self.designs
        n = f"notes/{stage}.txt"
        tab = {"spec": [s, *d, n], "spec-inspection": [s, *d, n], "claim": [s, c, n], "test": [s, c, m, *t, n],
               "review": [s, c, m, *t, n], "handoff": [s, c, m, h, *t, n], "codebase": [h, *t, n]}
        return [x for x in tab[stage] if x not in omit]

    def inspection(self, inputs, status="pass"):
        argv = [GPS, "--repo", self.repo, "--slug", self.slug, "--stage", "spec-inspection"]
        for i in inputs:
            argv += ["--input", i]
        pr = run([*argv, "--resume-only"]).json()
        rep = self.out / f"insp-{status}.txt"
        rep.write_text(f"verdict: {status}\nread by a second model\n")
        return run([*argv, "--inspection", "--model", "m2", "--independent-of", "m1", "--status", status,
                    "--report-file", rep, "--expect-input-hash", pr["input_hash"], "--expect-input-stamp",
                    pr["input_stamp"]])

    def stage_call(self, stage, omit=(), tests=None, code=None, expect_pass=True, checker=None):
        ins = self.inputs_of(stage, tests=tests, omit=omit)
        if stage == "spec-inspection":
            r = self.inspection(ins)
        elif stage == "codebase":
            r = self.gp(stage, ins, checker or self.stub("code", *(code or ())))
        else:
            r = self.gp(stage, ins, checker)
        if expect_pass:  # a fixture that cannot write its own row reads red in the fixture itself
            a = r.json()
            assert r.code == 0 and a["status"] == "pass" and a["skipped"] is False and isinstance(a["row_id"], int), \
                f"fixture row {stage}: {r.text[:300]} {r.err[:300]!r}"
        return r

    def green7(self, skip=(), omit=None, tests=None, code=None, codebase_checker=None):
        omit = omit or {}
        for s in SEVEN:
            if s in skip:
                continue
            self.stage_call(s, omit=omit.get(s, ()), tests=tests, code=code,
                            checker=codebase_checker if s == "codebase" else None)
        return self

    def link(self, frm, to, pin=None, slug=None):
        argv = [LGS, "--repo", self.repo, "--slug", slug or self.slug, "link", "--from", frm, "--to", to]
        if pin is not None:
            argv += ["--pin", pin]
        r = run(argv)
        assert r.code == 0, r.err
        return rows(self.repo)[-1]["id"], r

    def trail(self, verb="derive", extra=(), flags=None, env=None, tr=None, cwd=None):
        return run([tr or TR, verb, *(self.flags() if flags is None else flags), *extra], cwd=cwd, env=env)

    def report(self, extra=(), tr=None, env=None):
        r = self.trail("derive", extra, tr=tr, env=env)
        return r

    def rebuild(self):
        assert run([LGS, "--repo", self.repo, "rebuild"]).code == 0
        c = self.gp("trail-control", [self.spec], extra=())
        a = c.json() if c.out else {}
        assert c.code == 0 and "ledger_stale" not in c.text, f"control after a ledger edit: {c.text[:200]}"

    def spec_check(self, extra=()):
        argv = [SCS, "--spec", self.spec]
        for d in self.designs:
            argv += ["--design", d]
        return run([*argv, *extra], cwd=self.repo)

    def t_pre(self):
        """T-PRE: the spec checker exits 0 with no findings on this scratch repo."""
        r = self.spec_check()
        assert r.code == 0 and r.json()["findings"] == [], r.text[:300]


# ---- literals the checks compare against (built from the fixture, never from TR's output: T12) -------------------
def rep(token, detail, nodes, edges, elements, commit, orphans=None):
    if orphans is None:
        orphans = [{k: v for k, v in d.items() if k != "token"} for d in detail if d["token"] == "ORPHAN"]
    return {"schema": "truth-trail-report/1", "token": token, "detail": detail, "nodes": nodes, "edges": edges,
            "orphans": orphans, "elements": elements, "commit": commit}


def whole_report(H, ids=("01", "02"), nodes=9, edges=8):
    return rep("TRAIL_OK", [], nodes, edges, {f"E-ACME-{i}": "traced" for i in ids}, H)


def orph(kind, id_, missing, neighbour):
    return {"token": "ORPHAN", "kind": kind, "id": id_, "missing": missing, "neighbour": neighbour}


def prs(r):
    """Parse a derive answer; a missing or mute script reads red through the caller's own assert."""
    return json.loads(r.out)


def rank_of(tok):
    return ["TRAIL_OK", "UPSTREAM_NOT_GREEN", "EDGE_SOURCE_UNREADABLE", "PIN_MALFORMED", "PIN_UPSTREAM_MISSING",
            "PIN_STALE", "LINK_HAND_WRITTEN", "ORPHAN", "TRAIL_EMPTY"].index(tok)


def stand_in(folder, report_obj, code=0, name="trail_gate.py"):
    """Null-target: a script that prints a fixed answer and exits with a fixed code."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / name
    f.write_text("import sys\nsys.stdout.write(%r)\nsys.exit(%d)\n" % (json.dumps(report_obj) + "\n", code))
    return f


def judge_fixture_file(path, claim, lane, cases):
    """The stored fixture equals the scenario table (house style): same claim, lane, doc, and case keys."""
    d = json.loads(Path(path).read_text())
    assert d["claim"] == claim and d["lane"] == lane and d["doc"] == DOC and d["why"], "fixture header"
    assert d["cases"] and set(d["cases"]) == set(cases), "fixture rows differ from the scenario"
    return d


FIXDIR = PLUGIN / "fixtures" / "known-bad-trail"

# ---------------------------------------------------------------------------------------------------------
# A sample build of trail_gate.py (test-only): the green side of the lane. The real script is judged by the same rows;
# mutants of the sample (patched copies in a temp folder outside the repo) prove each row can fail (R6).
# ---------------------------------------------------------------------------------------------------------
SAMPLE_TR_SRC = r'''#!/usr/bin/env python3
"""A sample of trail_gate.py, written for the lane tests from claims 1 to 23 of trail-claims.md (test-only, never shipped)."""
import hashlib
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SEVEN = ["spec", "spec-inspection", "claim", "test", "review", "handoff", "codebase"]
RANK = ["TRAIL_OK", "UPSTREAM_NOT_GREEN", "EDGE_SOURCE_UNREADABLE", "PIN_MALFORMED", "PIN_UPSTREAM_MISSING", "PIN_STALE",
        "LINK_HAND_WRITTEN", "ORPHAN", "TRAIL_EMPTY"]
KINDS = ["element", "requirement", "claim", "test", "commit"]
HEX = re.compile(r"[0-9a-f]{64}")
SLUG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


class Refuse(Exception):
    pass


def sha(b):
    return hashlib.sha256(b).hexdigest()


def good_path(p):
    return isinstance(p, str) and p.strip() != "" and not p.startswith("/") and ".." not in p.split("/") and "\n" not in p and "\r" not in p


def parse(argv):
    if not argv or argv[0] not in ("derive", "drive"):
        raise Refuse(("usage", "no verb or an unknown verb", argv[0] if argv and argv[0] in ("derive", "drive") else "derive"))
    verb = argv[0]
    single = {"--repo", "--slug", "--spec", "--claims", "--map", "--handoff"} | ({"--model"} if verb == "drive" else set())
    got, designs, i = {}, [], 1
    while i < len(argv):
        t = argv[i]
        if t == "--design":
            if i + 1 >= len(argv):
                raise Refuse(("usage", "--design needs a value", verb))
            designs.append(argv[i + 1])
            i += 2
        elif t in single:
            if t in got or i + 1 >= len(argv):
                raise Refuse(("usage", "bad use of " + t, verb))
            got[t] = argv[i + 1]
            i += 2
        else:
            raise Refuse(("usage", "unrecognized argument: " + t, verb))
    for r in ("--repo", "--slug", "--spec", "--claims", "--map", "--handoff"):
        if r not in got:
            raise Refuse(("usage", "missing " + r, verb))
    if not SLUG.fullmatch(got["--slug"]):
        raise Refuse(("bad_slug", got["--slug"], verb))
    if not got["--repo"].startswith("/") or not os.path.isdir(got["--repo"]):
        raise Refuse(("bad_repo", got["--repo"], verb))
    for p in [got["--spec"], got["--claims"], got["--map"], got["--handoff"], *designs]:
        if not good_path(p):
            raise Refuse(("bad_path", repr(p), verb))
    return verb, got, designs


def rows_of(repo):
    p = os.path.join(repo, ".truth", "ledger.jsonl")
    if not os.path.exists(p):
        return []
    return [json.loads(x) for x in open(p).read().splitlines() if x.strip()]


def file_sha(repo, rel):
    try:
        with open(os.path.join(repo, rel), "rb") as f:
            return sha(f.read())
    except OSError:
        return None


def decode_inputs(row):
    try:
        ins = json.loads(row["inputs"])
    except (ValueError, TypeError, KeyError):
        return None
    if not (isinstance(ins, list) and ins and all(isinstance(x, dict) and isinstance(x.get("path"), str)
                                                 and isinstance(x.get("sha256"), str) and HEX.fullmatch(x["sha256"]) for x in ins)):
        return None
    return ins


def decode_loose(row):
    """The recorded inputs as GP stored them; a recorded sha256 is read as text, hex or not (pin words judge it)."""
    try:
        ins = json.loads(row["inputs"])
    except (ValueError, TypeError, KeyError):
        return None
    if not (isinstance(ins, list) and all(isinstance(x, dict) and isinstance(x.get("path"), str) and isinstance(x.get("sha256"), str) for x in ins)):
        return None
    return ins


def upstream_findings(repo, slug):
    out = []
    for st in SEVEN:
        cands = [r for r in rows_of(repo) if r.get("op") == "gate" and r["slug"] == slug and r["stage"] == st]
        if not cands:
            out.append({"token": "UPSTREAM_NOT_GREEN", "stage": st, "reason": "no_row"})
            continue
        row = max(cands, key=lambda r: r["id"])
        if row["status"] != "pass":
            out.append({"token": "UPSTREAM_NOT_GREEN", "stage": st, "reason": "fail_row"})
            continue
        ins = decode_inputs(row)
        if ins is None:
            out.append({"token": "UPSTREAM_NOT_GREEN", "stage": st, "reason": "inputs_unreadable"})
            continue
        missing = [x["path"] for x in ins if file_sha(repo, x["path"]) is None]
        moved = [x["path"] for x in ins if file_sha(repo, x["path"]) not in (None, x["sha256"])]
        if missing:
            out.append({"token": "UPSTREAM_NOT_GREEN", "stage": st, "reason": "input_missing", "path": missing[0]})
        elif moved:
            out.append({"token": "UPSTREAM_NOT_GREEN", "stage": st, "reason": "input_moved", "path": moved[0]})
    return out


def run_py(argv, cwd):
    return subprocess.run(["python3", "-I", *argv], cwd=cwd, capture_output=True, timeout=60, env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})


def read_sources(repo, a, designs):
    """Returns (data, records): data = dict of what read fine."""
    recs, data = [], {}
    cmd = [os.path.join(HERE, "spec_check.py"), "--spec", a["--spec"]]
    for d in designs:
        cmd += ["--design", d]
    p = run_py(cmd + ["--edges"], repo)
    try:
        o = json.loads(p.stdout)
        ok = p.returncode in (0, 1) and isinstance(o.get("elements"), dict) and isinstance(o.get("cites"), dict) \
            and isinstance(o.get("requirement_ids"), list)
    except ValueError:
        ok = False
    if ok:
        data["elements"], data["cites"], data["req"] = o["elements"], o["cites"], o["requirement_ids"]
    else:
        recs.append({"token": "EDGE_SOURCE_UNREADABLE", "source": "spec_edges"})
    try:
        m = json.load(open(os.path.join(repo, a["--map"])))
        claims = m["claims"]
        assert isinstance(claims, dict)
        cl = {}
        for c, row in claims.items():
            assert isinstance(row, dict)
            tests, cov = row.get("tests", []), row.get("covers", [])
            assert isinstance(tests, list) and all(good_path(t) for t in tests)
            assert isinstance(cov, list) and all(isinstance(x, str) for x in cov)
            cl[c] = {"tests": tests, "covers": cov}
        data["claims"] = cl
    except Exception:
        recs.append({"token": "EDGE_SOURCE_UNREADABLE", "source": "map"})
    try:
        h = json.load(open(os.path.join(repo, a["--handoff"])))
        tf = h["test_files"]
        assert isinstance(tf, list) and all(isinstance(x, dict) and good_path(x.get("path")) for x in tf)
        data["tf"] = [x["path"] for x in tf]
    except Exception:
        recs.append({"token": "EDGE_SOURCE_UNREADABLE", "source": "handoff"})
    commit = None
    cands = [r for r in rows_of(repo) if r.get("op") == "gate" and r["slug"] == a["--slug"] and r["stage"] == "codebase" and r["status"] == "pass"]
    try:
        rep = json.loads(max(cands, key=lambda r: r["id"])["report"])
        commit = rep["commit"]
        assert isinstance(commit, str) and re.fullmatch(r"[0-9a-f]{40}", commit)
        data["commit"] = commit
    except Exception:
        recs.append({"token": "EDGE_SOURCE_UNREADABLE", "source": "codebase_report"})
    if "tf" in data and commit and "commit" in data:
        for t in data["tf"]:
            if subprocess.run(["git", "show", f"{commit}:{t}"], cwd=repo, capture_output=True, env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")}).returncode != 0:
                recs.append({"token": "EDGE_SOURCE_UNREADABLE", "source": "commit_path", "path": t})
    return data, recs


def latest_passed(repo, slug, stage):
    c = [r for r in rows_of(repo) if r.get("op") == "gate" and r["slug"] == slug and r["stage"] == stage and r["status"] == "pass"]
    return max(c, key=lambda r: r["id"]) if c else None


def derive(repo, a, designs):
    slug = a["--slug"]
    up = upstream_findings(repo, slug)
    if up:
        return report("UPSTREAM_NOT_GREEN", up, 0, 0, {}, None)
    data, recs = read_sources(repo, a, designs)
    if recs:
        return report("EDGE_SOURCE_UNREADABLE", recs, 0, 0, {}, None)
    commit = data["commit"]
    elements, cites, reqs, claims, tf = data["elements"], data["cites"], data["req"], data["claims"], data["tf"]
    if not elements:
        return report("TRAIL_EMPTY", [{"token": "TRAIL_EMPTY"}], 0, 0, {}, commit)
    tests = []
    for c in claims.values():
        tests += c["tests"]
    tests += tf
    nodes = {("element", e) for e in elements} | {("requirement", r) for r in reqs} | {("claim", c) for c in claims} \
        | {("test", t) for t in tests} | {("commit", commit)}
    edges = set()
    for r in reqs:
        for e in cites.get(r, []):
            if e in elements:
                edges.add((("element", e), ("requirement", r)))
    for c, row in claims.items():
        for r in row["covers"]:
            if r in reqs:
                edges.add((("requirement", r), ("claim", c)))
        for t in row["tests"]:
            edges.add((("claim", c), ("test", t)))
    for t in tf:
        edges.add((("test", t), ("commit", commit)))
    detail = []
    # link rows of the slug
    for r in rows_of(repo):
        if r.get("op") != "link" or r["slug"] != slug:
            continue
        pin = r.get("pin")
        if not (isinstance(pin, str) and pin.startswith("trail/1:")):
            detail.append({"token": "LINK_HAND_WRITTEN", "row_id": r["id"], "pin": pin})
        elif not HEX.fullmatch(pin[8:]):
            detail.append({"token": "PIN_MALFORMED", "edge": {"from": f"{r['from_kind']}:{r['from_id']}", "to": f"{r['to_kind']}:{r['to_id']}"},
                           "pin": pin, "row_id": r["id"]})
    # pins of the derived edges
    for (fk, fi), (tk, ti) in edges:
        if fk == "element":
            stage, up_path = "spec", elements[fi]
        elif fk == "requirement":
            stage, up_path = "claim", a["--spec"]
        elif fk == "claim":
            stage, up_path = "test", a["--claims"]
        else:
            stage, up_path = "handoff", fi
        edge = {"from": f"{fk}:{fi}", "to": f"{tk}:{ti}"}
        row = latest_passed(repo, slug, stage)
        ins = decode_loose(row) if row else None
        rec = next((x["sha256"] for x in (ins or []) if x["path"] == up_path), None)
        if rec is None:
            detail.append({"token": "PIN_UPSTREAM_MISSING", "edge": edge, "stage": stage, "path": up_path})
            continue
        if not HEX.fullmatch(rec):
            detail.append({"token": "PIN_MALFORMED", "edge": edge, "pin": "trail/1:" + rec})
            continue
        now = file_sha(repo, up_path)
        if now != rec:
            detail.append({"token": "PIN_STALE", "edge": edge, "pinned": rec, "now": now if now else "0" * 64})
        elif fk == "test":
            g = subprocess.run(["git", "show", f"{commit}:{fi}"], cwd=repo, capture_output=True, env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})
            if sha(g.stdout) != rec:
                detail.append({"token": "PIN_STALE", "edge": edge, "pinned": rec, "now": sha(g.stdout)})
    # the walk
    for (k, i) in nodes:
        r = KINDS.index(k)
        if r < 4 and not any(e[0] == (k, i) for e in edges):
            detail.append({"token": "ORPHAN", "kind": k, "id": i, "missing": "down", "neighbour": KINDS[r + 1]})
        if r > 0 and not any(e[1] == (k, i) for e in edges):
            detail.append({"token": "ORPHAN", "kind": k, "id": i, "missing": "up", "neighbour": KINDS[r - 1]})
    detail.sort(key=lambda d: order_key(d))
    down = {}
    for f, t in edges:
        down.setdefault(f, []).append(t)

    def reach(n):
        seen, todo = {n}, [n]
        while todo:
            for m in down.get(todo.pop(), []):
                if m not in seen:
                    seen.add(m)
                    todo.append(m)
        return seen
    words = {}
    for e in elements:
        rs = reach(("element", e))
        bad = False
        for d in detail:
            if d["token"] == "ORPHAN" and (d["kind"], d["id"]) in rs:
                bad = True
            if d["token"].startswith("PIN_") and "edge" in d:
                fk, fi = d["edge"]["from"].split(":", 1)
                if (fk, fi) in rs:
                    bad = True
        words[e] = "broken" if bad else "traced"
    return report(detail[0]["token"] if detail else "TRAIL_OK", detail, len(nodes), len(edges), words, commit)


def order_key(d):
    t = d["token"]
    base = RANK.index(t)
    if t == "ORPHAN":
        return (base, KINDS.index(d["kind"]), d["id"].encode(), 0 if d["missing"] == "down" else 1)
    if t == "LINK_HAND_WRITTEN":
        return (base, d["row_id"])
    if t == "PIN_MALFORMED":
        return (base, d["edge"]["from"].encode(), d["edge"]["to"].encode(), d.get("row_id", 0))
    if "edge" in d:
        return (base, d["edge"]["from"].encode(), d["edge"]["to"].encode())
    return (base,)


def report(token, detail, nodes, edges, elements, commit):
    detail = sorted(detail, key=order_key)
    orphans = [{k: v for k, v in d.items() if k != "token"} for d in detail if d["token"] == "ORPHAN"]
    return {"schema": "truth-trail-report/1", "token": detail[0]["token"] if detail else "TRAIL_OK", "detail": detail, "nodes": nodes,
            "edges": edges, "orphans": orphans, "elements": elements, "commit": commit}


def edge_list(repo, a, designs):
    """The derived edges with their pins, for the link rows of a green drive."""
    data, _ = read_sources(repo, a, designs)
    return data


def drive(repo, a, designs, verb_args):
    slug = a["--slug"]
    gp = os.path.join(HERE, "gate_phase.py")
    inputs = [a["--spec"], *designs, a["--claims"], a["--map"], a["--handoff"]]
    for p in inputs:
        if not os.path.isfile(os.path.join(repo, p)):
            return refusal("drive", "input_missing: " + p)
    before = len(rows_of(repo))
    cmd = [gp, "--repo", repo, "--slug", slug, "--stage", "trail"]
    for p in inputs:
        cmd += ["--input", p]
    cmd += ["--force"]
    if "--model" in a:
        cmd += ["--model", a["--model"]]
    cmd += ["--", "python3", "-I", os.path.abspath(__file__), "derive", *verb_args]
    p = run_py(cmd, repo)
    try:
        ans = json.loads(p.stdout)
        assert isinstance(ans, dict) and ans.get("exit") == p.returncode and p.returncode in (0, 1, 2)
    except Exception:
        return refusal("drive", "driver_void: no usable answer")
    if p.returncode == 2:
        return {"ok": False, "exit": 2, "phase": "drive", "error": str(ans.get("error", "gp_refused"))}
    now = rows_of(repo)
    new = [r for r in now[before:] if r.get("op") == "gate" and r["stage"] == "trail" and r["slug"] == slug]
    if len(new) != 1 or new[0]["id"] != ans.get("row_id") or new[0]["status"] != ans.get("status"):
        return refusal("drive", "driver_void: the answer names no new row")
    written = 0
    rep = json.loads(new[0]["report"])
    if p.returncode == 0:
        data, _ = read_sources(repo, a, designs)
        existing = {(r["slug"], r["from_kind"], r["from_id"], r["to_kind"], r["to_id"], r["pin"]) for r in rows_of(repo) if r.get("op") == "link"}
        for (f, t, pin) in sorted(pins_of(repo, a, designs, data)):
            key = (slug, f[0], f[1], t[0], t[1], pin)
            if key in existing:
                continue
            q = run_py([os.path.join(HERE, "ledger.py"), "--repo", repo, "--slug", slug, "link", "--from", f"{f[0]}:{f[1]}",
                        "--to", f"{t[0]}:{t[1]}", "--pin", pin], repo)
            if q.returncode == 0:
                written += 1
    out = {k: ans.get(k) for k in ["ok", "exit", "slug", "stage", "mode", "skipped", "status", "row_id", "input_hash", "inputs",
                                   "checker", "resume", "report_bytes"]}
    out["token"] = rep["token"]
    out["links_written"] = written
    return out


def pins_of(repo, a, designs, data):
    out = []
    slug = a["--slug"]
    elements, cites, reqs, claims, tf, commit = data["elements"], data["cites"], data["req"], data["claims"], data["tf"], data["commit"]

    def rec(stage, path):
        row = latest_passed(repo, slug, stage)
        return next((x["sha256"] for x in (decode_loose(row) or []) if x["path"] == path), None)
    for r in reqs:
        for e in cites.get(r, []):
            if e in elements:
                out.append((("element", e), ("requirement", r), "trail/1:" + str(rec("spec", elements[e]))))
    for c, row in claims.items():
        for r in row["covers"]:
            if r in reqs:
                out.append((("requirement", r), ("claim", c), "trail/1:" + str(rec("claim", a["--spec"]))))
        for t in row["tests"]:
            out.append((("claim", c), ("test", t), "trail/1:" + str(rec("test", a["--claims"]))))
    for t in tf:
        out.append((("test", t), ("commit", commit), "trail/1:" + str(rec("handoff", t))))
    return sorted(set(out))


def refusal(phase, error):
    return {"ok": False, "exit": 2, "phase": phase, "error": error}


def main(argv):
    try:
        verb, a, designs = parse(argv)
    except Refuse as e:
        tok, detail, phase = e.args[0]
        sys.stdout.write(json.dumps(refusal(phase, f"{tok}: {detail}")) + "\n")
        return 2
    repo = a["--repo"]
    if verb == "derive":
        rep = derive(repo, a, designs)
        sys.stdout.write(json.dumps(rep) + "\n")
        return 0 if rep["token"] == "TRAIL_OK" else 1
    verb_args = [x for x in argv[1:]]
    i = 0
    while i < len(verb_args):  # drop --model: derive takes none
        if verb_args[i] == "--model":
            del verb_args[i:i + 2]
        else:
            i += 1
    out = drive(repo, a, designs, verb_args)
    sys.stdout.write(json.dumps(out) + "\n")
    return out["exit"] if out.get("exit") in (0, 1, 2) else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
'''

SAMPLE_SC_KIT = [  # the sample of spec_check.py --edges, patched onto the BASE text
    ("parse-def", "def parse_args(argv):\n    spec = None", "def parse_args(argv):\n    global EDGES\n    EDGES = False\n    spec = None"),
    ("parse-flag", "        name, value = arg, None",
     '        if arg == "--edges":\n            if EDGES:\n                raise UsageError("--edges given more than once")\n'
     "            EDGES = True\n            i += 1\n            continue\n        name, value = arg, None"),
    ("result-open", "    code = 1 if findings else 0\n    return {", "    code = 1 if findings else 0\n    result = {"),
    ("result-close", '        "findings": findings,\n    }\n\n\ndef exit2',
     '        "findings": findings,\n    }\n    if EDGES:\n'
     "        result[\"elements\"] = {e: design_paths[rank - 1] for e, (rank, n) in defined.items()}\n"
     "        result[\"cites\"] = {r: list(fl) for r, fl in cited_by_block}\n    return result\n\n\ndef exit2"),
]


def sample_dir(tmp, tr_patches=(), name="sample"):
    """A scripts folder for the sample: gate_phase.py and ledger.py as they stand, spec_check.py = BASE + the sample flag,
    trail_gate.py = the sample (plus the patches of one mutant)."""
    sc = base_text("spec_check.py").decode()
    for _, a, b in SAMPLE_SC_KIT:
        sc = mutate(sc, a, b)
    tr = SAMPLE_TR_SRC
    for a, b in tr_patches:
        tr = mutate(tr, a, b)
    d = Path(tmp) / ("%s-%s" % (name, sha(tr + sc)[:8]))
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy(GPS, d / "gate_phase.py")
    shutil.copy(LGS, d / "ledger.py")
    (d / "spec_check.py").write_text(sc)
    (d / "trail_gate.py").write_text(tr)
    return d / "trail_gate.py"

# ---- fault fixtures shared by the trail-script lanes (built again in each lane file, claims section 7) -------------------
def short(o, n=260):
    t = json.dumps(o) if not isinstance(o, str) else o
    return t if len(t) <= n else t[:n] + "..."


def mk(tmp, name, variant="WHOLE", **kw):
    return Scratch(Path(tmp) / name, variant, **kw)


def edit_ledger(sc, fn):
    """Ledger copy edit (0.6): rewrite .truth/ledger.jsonl through fn(list of rows), rebuild, run the control call."""
    rs = rows(sc.repo)
    rs = fn(rs)
    (Path(sc.repo) / ".truth" / "ledger.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rs))
    sc.rebuild()


def fault_21a(sc):
    m = sc.map_obj()
    m["claims"]["C-ACME-02"]["tests"] = []
    sc.set_json(sc.map, m)


def commit_h2(sc, new_bytes=b"x = 99\n"):
    """18a: H2 holds other bytes X for test a; the working copy goes back to Y. Returns (H2, tree2, X, Y)."""
    a = sc.tests[0]
    y = sc.read(a)
    sc.write(a, new_bytes)
    h2 = sc.commit_all("h2")
    tree2 = git("rev-parse", "HEAD^{tree}", cwd=sc.repo).stdout.decode().strip()
    sc.write(a, y)
    return h2, tree2, new_bytes, y


def fx_stale(tmp, name="stale"):
    sc = mk(tmp, name)
    h2, tree2, x, y = commit_h2(sc)
    assert sha(git("show", f"{h2}:{sc.tests[0]}", cwd=sc.repo).stdout) == sha(x) and sha(sc.read(sc.tests[0])) == sha(y) and x != y
    sc.green7(code=(h2, tree2))
    sc.h2 = h2
    return sc


def fx_ok(tmp, name="ok", variant="WHOLE"):
    return mk(tmp, name, variant).green7()


def nine(tmp, tr=None):
    """The nine fixtures of row 02a: word -> (scratch, expected exit)."""
    out = {}
    out["TRAIL_OK"] = (fx_ok(tmp, "w-ok"), 0)
    out["UPSTREAM_NOT_GREEN"] = (mk(tmp, "w-up").green7(skip=("codebase",)), 1)
    sc = mk(tmp, "w-es")
    sc.write(sc.map, "{not json")
    out["EDGE_SOURCE_UNREADABLE"] = (sc.green7(), 1)
    sc = fx_ok(tmp, "w-pm")
    sc.link("element:E-ACME-01", "requirement:R-ACME-01", "trail/1:abc")
    out["PIN_MALFORMED"] = (sc, 1)
    out["PIN_UPSTREAM_MISSING"] = (mk(tmp, "w-um").green7(omit={"spec": ("docs/design/widget-design.md",)}), 1)
    out["PIN_STALE"] = (fx_stale(tmp, "w-ps"), 1)
    sc = fx_ok(tmp, "w-hw")
    sc.link("element:E-ACME-01", "requirement:R-ACME-01", "deadbeef")
    out["LINK_HAND_WRITTEN"] = (sc, 1)
    sc = mk(tmp, "w-or")
    fault_21a(sc)
    out["ORPHAN"] = (sc.green7(), 1)
    sc = mk(tmp, "w-em")
    sc.designs = []
    out["TRAIL_EMPTY"] = (sc.green7(), 1)
    return out


def derive_obs(sc, tr, extra=(), env=None):
    return sc.trail("derive", extra, tr=tr, env=env)


def exact(sc, tr, lit, code, label=""):
    """T-EXACT: exit code, empty stderr and the whole report == a literal built from the fixture."""
    r = sc.trail("derive", tr=tr)
    out = []
    if r.code != code:
        out.append(f"{label}exit {r.code}, want {code} (stdout {r.out[:80]!r}, stderr {r.err[:80]!r})")
    if r.err != b"":
        out.append(f"{label}stderr is not empty: {r.err[:80]!r}")
    try:
        o = json.loads(r.out)
    except ValueError:
        return out + [f"{label}stdout is no JSON object: {r.out[:80]!r}"]
    if o != lit:
        out.append(f"{label}the report differs: got {short(o)}; want {short(lit)}")
    return out


def stub_sample_dir(tmp):
    return sample_dir(tmp)

# ===========================================================================================================
# Lane report: C-TRAIL-01 to 04, 08, 09, 12, 16, 21 to 23 (the `derive` report of trail_gate.py: shape, words, counts,
# upstream stop, edge sources, walk, empty trail)
# ===========================================================================================================
import ast

LANE = "report"
D1 = "docs/design/widget-design.md"
WORDS9 = ["TRAIL_OK", "UPSTREAM_NOT_GREEN", "EDGE_SOURCE_UNREADABLE", "PIN_MALFORMED", "PIN_UPSTREAM_MISSING", "PIN_STALE",
          "LINK_HAND_WRITTEN", "ORPHAN", "TRAIL_EMPTY"]
RECORD_KEYS = {  # claim 0.4: required keys and the optional key of each finding record
    "UPSTREAM_NOT_GREEN": ({"token", "stage", "reason"}, {"path"}),
    "EDGE_SOURCE_UNREADABLE": ({"token", "source"}, {"path"}),
    "PIN_MALFORMED": ({"token", "edge", "pin"}, {"row_id"}),
    "PIN_UPSTREAM_MISSING": ({"token", "edge", "stage", "path"}, set()),
    "PIN_STALE": ({"token", "edge", "pinned", "now"}, set()),
    "LINK_HAND_WRITTEN": ({"token", "row_id", "pin"}, set()),
    "ORPHAN": ({"token", "kind", "id", "missing", "neighbour"}, set()),
    "TRAIL_EMPTY": ({"token"}, set()),
}


# ---- judges: one function of one observation each (no call to the script under test inside) ---------------------------------
def parse_obs(obs):
    t = obs["stdout"]
    if not t.endswith("\n") or t.endswith("\n\n") or t.count("\n") != 1:
        return None, ["stdout is not one object and one newline"]
    try:
        o = json.loads(t)
    except ValueError:
        return None, ["stdout is no JSON"]
    return (o, []) if isinstance(o, dict) else (None, ["stdout is no object"])


def judge_shape(obs):
    """01a and 01b."""
    o, p = parse_obs(obs)
    if o is None:
        return p
    if set(o) != K8:
        p.append(f"key set {sorted(o)} is not the eight keys")
        return p
    ok = (o["schema"] == "truth-trail-report/1" and isinstance(o["token"], str) and isinstance(o["detail"], list)
          and type(o["nodes"]) is int and type(o["edges"]) is int and isinstance(o["orphans"], list)
          and isinstance(o["elements"], dict) and (o["commit"] is None or isinstance(o["commit"], str)))
    if not ok:
        p.append("a value has the wrong type")
    if obs["stderr"] != "":
        p.append("stderr is not empty")
    if obs["exit"] not in (0, 1):
        p.append(f"exit {obs['exit']}")
    return p


def judge_pred(obs):
    """02d: exit, token and detail agree; ranks never fall; every record matches its row of 0.4."""
    o, p = parse_obs(obs)
    if o is None:
        return p
    if (obs["exit"] == 0) != (o.get("token") == "TRAIL_OK") or (o.get("token") == "TRAIL_OK") != (o.get("detail") == []):
        p.append("exit, token and detail disagree")
    if obs["exit"] not in (0, 1):
        p.append("exit is neither 0 nor 1")
    d = o.get("detail", [])
    if d and o.get("token") != d[0].get("token"):
        p.append("token is not detail[0].token")
    ranks = []
    for r in d:
        t = r.get("token")
        if t not in RECORD_KEYS:
            p.append(f"word {t!r} outside the red words")
            continue
        req, opt = RECORD_KEYS[t]
        ks = set(r)
        if not (req <= ks <= req | opt):
            p.append(f"record keys of {t}: {sorted(ks)}")
        ranks.append(WORDS9.index(t))
    if ranks != sorted(ranks):
        p.append("the ranks of detail fall")
    return p


def judge_counts(obs, nodes, edges, elements, orphans_from_detail=True):
    o, p = parse_obs(obs)
    if o is None:
        return p
    if (o.get("nodes"), o.get("edges")) != (nodes, edges):
        p.append(f"counts {(o.get('nodes'), o.get('edges'))}, want {(nodes, edges)}")
    if o.get("elements") != elements:
        p.append(f"elements {o.get('elements')}, want {elements}")
    want_orph = [{k: v for k, v in r.items() if k != "token"} for r in o.get("detail", []) if r.get("token") == "ORPHAN"]
    if o.get("orphans") != want_orph:
        p.append("orphans differ from the ORPHAN records of detail")
    return p


def obs_report(rep_obj, code=0, err=""):
    return {"exit": code, "stdout": json.dumps(rep_obj) + "\n", "stderr": err}


# B_f observations as data: (row, label, builder of the bad observation from the WHOLE good one)
def bf_shape(H):
    g = whole_report(H)
    def with_key(k, v):
        return lambda: obs_report({**g, k: v})
    return [
        ("01a", "added ok key", with_key("ok", True)),
        ("01a", "a line before the object", lambda: {**obs_report(g), "stdout": "derive: done\n" + json.dumps(g) + "\n"}),
        ("01a", "nodes as a list", with_key("nodes", ["x"])),
        ("01a", "edges as a boolean", with_key("edges", True)),
        ("01b", "a stderr line", lambda: obs_report(g, 0, "warning: slow git\n")),
        ("01a", "an added clock key", with_key("at", "2026-12-02T00:00:00")),
        ("01a", "a missing key", lambda: obs_report({k: v for k, v in g.items() if k != "commit"})),
        ("01a", "two objects", lambda: {**obs_report(g), "stdout": json.dumps(g) + "\n" + json.dumps(g) + "\n"}),
    ]


def bf_pred(H):
    g = whole_report(H)
    st = {"token": "PIN_STALE", "edge": {"from": "test:a", "to": "commit:" + H}, "pinned": "a" * 64, "now": "b" * 64}
    orp = orph("claim", "C-ACME-02", "down", "test")
    return [
        ("02d", "token ORPHAN over a PIN_STALE first", lambda: obs_report(rep("ORPHAN", [st, orp], 9, 8, {}, H), 1)),
        ("02d", "exit 0 with a red token", lambda: obs_report(rep("PIN_STALE", [st], 9, 8, {}, H), 0)),
        ("02d", "exit 1 with TRAIL_OK", lambda: obs_report(g, 1)),
        ("02d", "TRAIL_OK with a record", lambda: obs_report(rep("TRAIL_OK", [orp], 9, 8, {}, H), 0)),
        ("02d", "order ORPHAN then PIN_STALE", lambda: obs_report({**rep("PIN_STALE", [orp, st], 9, 8, {}, H)}, 1)),
        ("02d", "an extra key on a record", lambda: obs_report(rep("ORPHAN", [{**orp, "note": "x"}], 9, 8, {}, H), 1)),
        ("02d", "a record without `now`", lambda: obs_report(rep("PIN_STALE", [{k: v for k, v in st.items() if k != "now"}], 9, 8, {}, H), 1)),
        ("02d", "a TRAIL_OK record inside detail", lambda: obs_report(rep("TRAIL_OK", [{"token": "TRAIL_OK"}], 9, 8, {}, H), 1)),
        ("02d", "the word trail_ok", lambda: obs_report({**g, "token": "trail_ok"}, 0)),
    ]


# ---- targets -------------------------------------------------------------------------------------------------------------------
def tr_for(target, tmp):
    if target == "real":
        need_tr()
        return TR
    return sample_dir(Path(tmp) / "sample")


# ---- C-TRAIL-01 -------------------------------------------------------------------------------------------------------------------
def row_01(tr, tmp):
    probs = []
    fx = nine(tmp / "n", tr)
    if len(fx) != 9:
        probs.append("T-COUNT: the table holds %d fixtures, want 9" % len(fx))
    for word, (sc, code) in fx.items():
        before = (listing(sc.repo), refs(sc.repo), ledger_bytes(sc.repo))
        r = sc.trail("derive", tr=tr)
        obs = r.obs()
        probs += [f"{word}: {p}" for p in judge_shape(obs)]
        r2 = sc.trail("derive", tr=tr)
        if r2.out != r.out:
            probs.append(f"{word}: a second run prints other bytes")
        if (listing(sc.repo), refs(sc.repo), ledger_bytes(sc.repo)) != before:
            probs.append(f"{word}: the run changed a file, a ref or the ledger")
    sc = fx_ok(tmp / "w", "w")
    probs += exact(sc, tr, whole_report(sc.H), 0, "WHOLE: ")
    s3 = fx_ok(tmp / "t", "t", "THREE")
    probs += exact(s3, tr, whole_report(s3.H, ("01", "02", "03"), 13, 12), 0, "THREE: ")
    return probs


# ---- C-TRAIL-02 -------------------------------------------------------------------------------------------------------------------
def tokens_of(sc, tr):
    r = sc.trail("derive", tr=tr)
    try:
        o = json.loads(r.out)
    except ValueError:
        return r, None
    return r, o


def row_02(tr, tmp):
    probs = []
    fx = nine(tmp / "n", tr)
    for word, (sc, code) in fx.items():
        r, o = tokens_of(sc, tr)
        if o is None:
            probs.append(f"{word}: no report")
            continue
        if r.code != code or o["token"] != word:
            probs.append(f"{word}: exit {r.code} token {o['token']}")
        if word != "TRAIL_OK" and not o["detail"]:
            probs.append(f"{word}: detail is empty")
        probs += [f"{word}: {p}" for p in judge_pred(r.obs())]
        if word != "UPSTREAM_NOT_GREEN" and any(d["token"] == "UPSTREAM_NOT_GREEN" for d in o["detail"]):
            probs.append(f"{word}: the fixture method failed, an upstream record shows (02c)")
    combos = []
    sc = fx_stale(tmp / "c", "c1")
    fault_21a(sc)
    sc.green7(code=(sc.h2, git("rev-parse", sc.h2 + "^{tree}", cwd=sc.repo).stdout.decode().strip()))
    combos.append((sc, ["PIN_STALE", "ORPHAN", "ORPHAN"]))
    sc = mk(tmp / "c", "c2")
    fault_21a(sc)
    sc.green7()
    sc.link("element:E-ACME-01", "requirement:R-ACME-01", "deadbeef")
    combos.append((sc, ["LINK_HAND_WRITTEN", "ORPHAN", "ORPHAN"]))
    sc = fx_stale(tmp / "c", "c3")
    sc.link("element:E-ACME-01", "requirement:R-ACME-01", "trail/1:abc")
    combos.append((sc, ["PIN_MALFORMED", "PIN_STALE"]))
    sc = mk(tmp / "c", "c4")
    h2, tree2, x, y = commit_h2(sc)
    sc.green7(omit={"spec": (D1,)}, code=(h2, tree2))
    combos.append((sc, ["PIN_UPSTREAM_MISSING", "PIN_UPSTREAM_MISSING", "PIN_STALE"]))
    sc = mk(tmp / "c", "c5")
    fault_21a(sc)
    sc.green7()
    sc.link("element:E-ACME-01", "requirement:R-ACME-01", "trail/1:abc")
    sc.link("element:E-ACME-02", "requirement:R-ACME-02", "deadbeef")
    combos.append((sc, ["PIN_MALFORMED", "LINK_HAND_WRITTEN", "ORPHAN", "ORPHAN"]))
    if len(combos) != 5:
        probs.append("T-COUNT 5")
    for i, (sc, want) in enumerate(combos):
        r, o = tokens_of(sc, tr)
        if o is None:
            probs.append(f"combo {i + 1}: no report")
            continue
        got = [d["token"] for d in o["detail"]]
        if got != want or o["token"] != want[0]:
            probs.append(f"combo {i + 1}: tokens {got}, want {want}")
        probs += [f"combo {i + 1}: {p}" for p in judge_pred(r.obs())]
        if "UPSTREAM_NOT_GREEN" in got:
            probs.append(f"combo {i + 1}: an upstream record shows (02c)")
    # 02e: a stage stop shows one word only
    sc = mk(tmp / "e", "e1")
    sc.write(sc.map, "{not json")
    sc.green7(skip=("codebase",))
    r, o = tokens_of(sc, tr)
    if o is None or {d["token"] for d in o["detail"]} != {"UPSTREAM_NOT_GREEN"}:
        probs.append("02e: the upstream stop shows another word beside UPSTREAM_NOT_GREEN")
    sc = mk(tmp / "e", "e2")
    sc.write(sc.map, "{not json")
    sc.designs = []
    sc.green7()
    r, o = tokens_of(sc, tr)
    if o is None or {d["token"] for d in o["detail"]} != {"EDGE_SOURCE_UNREADABLE"}:
        probs.append("02e: the source stop shows another word beside EDGE_SOURCE_UNREADABLE")
    return probs


# ---- C-TRAIL-03: bad calls -------------------------------------------------------------------------------------------------------
def bad_calls(sc, tmp):
    """The argv table of 03a: (name, argv builder for a verb, token). Each builder returns the full argv after the script."""
    std = sc.flags()

    def drop(flag):
        def f(verb):
            a = list(std)
            i = a.index(flag)
            del a[i:i + 2]
            return [verb, *a]
        return f

    def plus(*more):
        return lambda verb: [verb, *std, *more]

    def repl(flag, val):
        def f(verb):
            a = list(std)
            a[a.index(flag) + 1] = val
            return [verb, *a]
        return f

    def swap(old, new):
        def f(verb):
            a = list(std)
            a[a.index(old)] = new
            return [verb, *a]
        return f
    rows_ = [("no verb", lambda v: [], "usage"), ("verb check", lambda v: ["check", *std], "usage")]
    rows_ += [(f"missing {fl}", drop(fl), "usage") for fl in ("--repo", "--slug", "--spec", "--claims", "--map", "--handoff")]
    rows_ += [("--slug twice", plus("--slug", "widget"), "usage"), ("--spec twice", plus("--spec", sc.spec), "usage"),
              ("--only x", plus("--only", "x"), "usage"), ("positional", plus("extra"), "usage"),
              ("bad slug", repl("--slug", "bad slug"), "bad_slug"),
              ("relative repo", repl("--repo", "rel/path"), "bad_repo"),
              ("missing repo dir", repl("--repo", str(Path(tmp) / "missing")), "bad_repo")]
    rows_ += [(f"map {v!r}", repl("--map", v), "bad_path") for v in ("/abs/x.json", "../x.json", "", "a\nb.json")]
    rows_ += [("design ..", plus("--design", "../d.md"), "bad_path"), ("--hand", swap("--handoff", "--hand"), "usage"),
              ("--rep", swap("--repo", "--rep"), "usage")]
    return rows_


def judge_refusal(obs, verb, token):
    o = None
    p = []
    if obs["exit"] != 2:
        p.append(f"exit {obs['exit']}, want 2")
    t = obs["stdout"]
    if not t.endswith("\n") or t.count("\n") != 1:
        return p + ["stdout is not one object and a newline"]
    try:
        o = json.loads(t)
    except ValueError:
        return p + ["stdout is no JSON"]
    if not isinstance(o, dict) or o.get("ok") is not False or o.get("exit") != 2:
        p.append("not a refusal object")
        return p
    if "schema" in o or "token" in o:
        p.append("a refusal holds schema or token")
    if str(o.get("error", "")).split(": ")[0] != token:
        p.append(f"error token {str(o.get('error'))[:30]!r}, want {token}")
    return p


def row_03(tr, tmp):
    probs = []
    sc = fx_ok(tmp, "w")
    table = bad_calls(sc, tmp)
    if len(table) < 18:
        probs.append(f"T-COUNT: {len(table)} bad argv rows, want at least 18")
    for verb in ("derive", "drive"):
        for name, build, token in table:
            before = (ledger_bytes(sc.repo), listing(sc.repo))
            r = run([tr, *build(verb)])
            probs += [f"{verb} {name}: {p}" for p in judge_refusal(r.obs(), verb, token)]
            if (ledger_bytes(sc.repo), listing(sc.repo)) != before:
                probs.append(f"{verb} {name}: the ledger or the tree changed")
    r = run([tr, "derive", *sc.flags(), "--model", "m9"])
    probs += [f"derive --model: {p}" for p in judge_refusal(r.obs(), "derive", "usage")]
    r = run([tr, "derive", "--handoff", sc.handoff, "--map", sc.map, "--claims", sc.claims, "--spec", sc.spec, "--slug", "widget",
             "--design", D1, "--repo", sc.repo])
    if r.code != 0:
        probs.append(f"flags in another order: exit {r.code}")
    # 03c: drive after GREEN7 with the handoff deleted
    sc2 = fx_ok(tmp, "c")
    sc2.p(sc2.handoff).unlink()
    before = jl(sc2.repo)
    r = sc2.trail("drive", tr=tr)
    o = json.loads(r.out) if r.out.strip().startswith(b"{") else {}
    if r.code != 2 or o.get("ok") is not False or o.get("exit") != 2 or not str(o.get("error", "")).startswith("input_missing") or jl(sc2.repo) != before:
        probs.append(f"03c: exit {r.code}, answer {short(o, 120)}, or the jsonl moved")
    # 03d: a mute or lying driver fails closed
    for i, text in enumerate(("", "not json\n", "[]\n", json.dumps({"ok": True, "exit": 0, "status": "pass", "row_id": 7}) + "\n")):
        sc3 = fx_ok(tmp, f"d{i}")
        fake = Path(tmp) / f"fake{i}"
        fake.mkdir()
        for f in Path(tr).parent.glob("*.py"):
            if not f.name.startswith("test_"):
                shutil.copy(f, fake / f.name)
        (fake / "gate_phase.py").write_text("import sys\nsys.stdout.write(%r)\nsys.exit(0)\n" % text)
        before = jl(sc3.repo)
        r = sc3.trail("drive", tr=fake / "trail_gate.py")
        o = json.loads(r.out) if r.out.strip().startswith(b"{") else {}
        if r.code != 2 or not str(o.get("error", "")).startswith("driver_void") or jl(sc3.repo) != before:
            probs.append(f"03d stand-in {i}: exit {r.code}, answer {short(o, 120)}")
    return probs


# ---- C-TRAIL-04 -------------------------------------------------------------------------------------------------------------------
def row_04(tr, tmp):
    probs = []
    E2 = {"E-ACME-01": "traced", "E-ACME-02": "traced"}
    sc = fx_ok(tmp, "w")
    probs += [f"WHOLE: {p}" for p in judge_counts(sc.trail("derive", tr=tr).obs(), 9, 8, E2)]
    s3 = fx_ok(tmp, "t", "THREE")
    probs += [f"THREE: {p}" for p in judge_counts(s3.trail("derive", tr=tr).obs(), 13, 12, {**E2, "E-ACME-03": "traced"})]
    sf = fx_ok(tmp, "f", "FAN")
    probs += [f"FAN: {p}" for p in judge_counts(sf.trail("derive", tr=tr).obs(), 9, 9, E2)]
    s2 = fx_ok(tmp, "d", "TWO-DOCS")
    probs += [f"TWO-DOCS: {p}" for p in judge_counts(s2.trail("derive", tr=tr).obs(), 9, 8, E2)]
    so = mk(tmp, "o")
    fault_21a(so)
    so.green7()
    probs += [f"21a: {p}" for p in judge_counts(so.trail("derive", tr=tr).obs(), 9, 7, {"E-ACME-01": "traced", "E-ACME-02": "broken"})]
    # THREE with the 21a fault on chain 3 only
    s3b = mk(tmp, "t3", "THREE")
    m = s3b.map_obj()
    m["claims"]["C-ACME-03"]["tests"] = []
    s3b.set_json(s3b.map, m)
    s3b.green7()
    probs += [f"THREE chain 3: {p}" for p in judge_counts(s3b.trail("derive", tr=tr).obs(), 13, 11, {"E-ACME-01": "traced", "E-ACME-02": "traced", "E-ACME-03": "broken"})]
    # FAN with C-ACME-01's tests dropped: both elements broken
    sfb = mk(tmp, "fb", "FAN")
    m = sfb.map_obj()
    m["claims"]["C-ACME-01"]["tests"] = []
    sfb.set_json(sfb.map, m)
    sfb.green7()
    probs += [f"FAN broken: {p}" for p in judge_counts(sfb.trail("derive", tr=tr).obs(), 9, 8, {"E-ACME-01": "broken", "E-ACME-02": "broken"})]
    # 04c pin words
    ss = fx_stale(tmp, "s")
    probs += [f"18a: {p}" for p in judge_counts(ss.trail("derive", tr=tr).obs(), 9, 8, {"E-ACME-01": "broken", "E-ACME-02": "traced"})]
    sh_ = fx_ok(tmp, "h")
    sh_.link("element:E-ACME-01", "requirement:R-ACME-01", "deadbeef")
    probs += [f"deadbeef: {p}" for p in judge_counts(sh_.trail("derive", tr=tr).obs(), 9, 8, E2)]
    sm = fx_ok(tmp, "m")
    sm.link("element:E-ACME-01", "requirement:R-ACME-01", "trail/1:abc")
    probs += [f"abc: {p}" for p in judge_counts(sm.trail("derive", tr=tr).obs(), 9, 8, {"E-ACME-01": "broken", "E-ACME-02": "traced"})]
    # 04d: an up orphan no element reaches (21d: the handoff lists a test no claim lists)
    sd = mk(tmp, "u")
    sd.tests = sd.tests + ["tests/test_widget_c.py"]
    sd.write("tests/test_widget_c.py", T_BYTES["c"])
    h = json.loads(sd.read(sd.handoff))
    h["test_files"].append({"path": "tests/test_widget_c.py", "sha256": sha(T_BYTES["c"])})
    sd.set_json(sd.handoff, h)
    sd.commit_all("c")
    sd.H = sd.head()
    sd.tree = git("rev-parse", "HEAD^{tree}", cwd=sd.repo).stdout.decode().strip()
    sd.green7(code=(sd.H, sd.tree))
    r = sd.trail("derive", tr=tr)
    probs += [f"21d: {p}" for p in judge_counts(r.obs(), 10, 9, E2)]
    if r.code != 1:
        probs.append(f"21d: exit {r.code}, want 1")
    # 04e stop fixtures
    for name, (sc_, code) in nine(tmp / "z", tr).items():
        if name in ("UPSTREAM_NOT_GREEN", "EDGE_SOURCE_UNREADABLE", "TRAIL_EMPTY"):
            probs += [f"{name}: {p}" for p in judge_counts(sc_.trail("derive", tr=tr).obs(), 0, 0, {})]
    # 04g
    o = json.loads(sc.trail("derive", tr=tr).out)
    if not (o["nodes"] >= 5 and o["edges"] >= 4 and len(o["elements"]) >= 1 and set(o["elements"].values()) == {"traced"}):
        probs.append("04g: a TRAIL_OK report over an empty graph")
    return probs


# ---- C-TRAIL-08 -------------------------------------------------------------------------------------------------------------------
def up_rep(records):
    return rep("UPSTREAM_NOT_GREEN", records, 0, 0, {}, None)


def ug(stage, reason, path=None):
    d = {"token": "UPSTREAM_NOT_GREEN", "stage": stage, "reason": reason}
    if path:
        d["path"] = path
    return d


def row_08(tr, tmp):
    probs = []
    SEV = ["spec", "spec-inspection", "claim", "test", "review", "handoff", "codebase"]
    for s in SEV:  # 08a
        sc = mk(tmp / "a", s)
        sc.green7(skip=(s,))
        probs += exact(sc, tr, up_rep([ug(s, "no_row")]), 1, f"08a {s}: ")
    for s in SEV:  # 08b
        sc = fx_ok(tmp / "b", s)
        if s == "spec-inspection":
            r = sc.inspection(sc.inputs_of(s), "fail")
        else:
            r = sc.gp(s, sc.inputs_of(s), sc.stub("bad"))
        if r.json()["status"] != "fail":
            probs.append(f"08b {s}: T-PRE: the fail row did not land")
        probs += exact(sc, tr, up_rep([ug(s, "fail_row")]), 1, f"08b {s}: ")
    for s in SEV:  # 08c, 08d
        sc = fx_ok(tmp / "c", s)
        sc.append(f"notes/{s}.txt", "x")
        probs += exact(sc, tr, up_rep([ug(s, "input_moved", f"notes/{s}.txt")]), 1, f"08c {s}: ")
        sc = fx_ok(tmp / "d", s)
        sc.p(f"notes/{s}.txt").unlink()
        probs += exact(sc, tr, up_rep([ug(s, "input_missing", f"notes/{s}.txt")]), 1, f"08d {s}: ")
    sc = fx_ok(tmp, "e")  # 08e
    r = sc.gp("claim", sc.inputs_of("claim"), sc.stub("bad"))
    sc.gp("claim", sc.inputs_of("claim"), sc.stub("ok"))
    probs += exact(sc, tr, whole_report(sc.H), 0, "08e: ")
    g = mk(tmp, "f1", slug="gadget").green7()  # 08f
    probs += exact_for(g, tr, "widget", up_rep([ug(s, "no_row") for s in SEV]), 1, "08f(1): ")
    sc = mk(tmp, "f2")
    sc.green7()
    sc.slug = "gadget"
    sc.gp("claim", sc.inputs_of("claim"), sc.stub("bad"))
    sc.slug = "widget"
    probs += exact(sc, tr, whole_report(sc.H), 0, "08f(2): ")
    w2 = mk(tmp, "f3", slug="widget2").green7()
    probs += exact_for(w2, tr, "widget", up_rep([ug(s, "no_row") for s in SEV]), 1, "08f(3): ")
    for i, val in enumerate(["not json", '{"path": "x"}', '[{"path": "docs/specs/widget-spec.md"}]', "[]", "[5]"]):  # 08g
        sc = fx_ok(tmp / "g", f"g{i}")

        def edit(rs, val=val):
            last = max((r for r in rs if r.get("op") == "gate" and r["stage"] == "claim"), key=lambda r: r["id"])
            last["inputs"] = val
            return rs
        edit_ledger(sc, edit)
        probs += exact(sc, tr, up_rep([ug("claim", "inputs_unreadable")]), 1, f"08g {val[:12]!r}: ")
    sc = fx_ok(tmp, "h")  # 08h
    fault_21a(sc)
    r = sc.trail("derive", tr=tr)
    o = json.loads(r.out) if r.out.strip() else {}
    if [d.get("stage") for d in o.get("detail", [])] != ["test", "review", "handoff"] or o.get("nodes") != 0 \
            or any(d.get("token") == "ORPHAN" or d.get("reason") != "input_moved" or d.get("path") != sc.map for d in o.get("detail", [])):
        probs.append(f"08h: the fixture method control reads {short(o, 200)}")
    sc = fx_ok(tmp, "i")  # 08i
    sc.append(sc.spec, "\n")
    probs += exact(sc, tr, up_rep([ug(s, "input_moved", sc.spec) for s in SEV[:6]]), 1, "08i: ")
    sc = mk(tmp, "j")  # 08j
    sc.green7(skip=("handoff",))
    for nm in ("handoff-x", "handoff:widget"):
        r = sc.gp(nm, sc.inputs_of("handoff"), sc.stub("ok"))
        if r.code != 0:
            probs.append(f"08j T-PRE: the {nm} row did not land")
    probs += exact(sc, tr, up_rep([ug("handoff", "no_row")]), 1, "08j: ")
    sc = fx_ok(tmp, "k")  # 08k
    sc.gp("claim", sc.inputs_of("claim"), sc.stub("bad"))

    def old_at(rs):
        for r in rs:
            if r.get("op") == "gate" and r["stage"] == "claim" and r["status"] == "fail":
                r["at"] = "2000-01-01T00:00:00"
        return rs
    edit_ledger(sc, old_at)
    probs += exact(sc, tr, up_rep([ug("claim", "fail_row")]), 1, "08k: ")
    sc = mk(tmp, "l1")  # 08l
    sc.green7(skip=("codebase",))
    r = sc.trail("drive", tr=tr)
    rs_ = gate_rows(sc.repo, "trail")
    if r.code != 1 or len(rs_) != 1 or rs_[0]["status"] != "fail" or link_rows(sc.repo) \
            or json.loads(rs_[0]["report"]) != up_rep([ug("codebase", "no_row")]):
        probs.append(f"08l(1): exit {r.code}, rows {len(rs_)}")
    sc = fx_ok(tmp, "l2")
    sc.trail("drive", tr=tr)
    links0 = [l for l in jl(sc.repo).splitlines() if b'"op": "link"' in l]
    sc.gp("codebase", sc.inputs_of("codebase"), sc.stub("bad"))
    r = sc.trail("drive", tr=tr)
    links1 = [l for l in jl(sc.repo).splitlines() if b'"op": "link"' in l]
    if r.code != 1 or gate_rows(sc.repo, "trail")[-1]["status"] != "fail" or links0 != links1 or len(links0) != 8:
        probs.append(f"08l(2): exit {r.code}, links {len(links0)} then {len(links1)}")
    sc = fx_ok(tmp, "m")  # 08m
    sc.p("notes/claim.txt").unlink()
    sc.append(sc.spec, "\n")
    r = sc.trail("derive", tr=tr)
    o = json.loads(r.out) if r.out.strip() else {"detail": []}
    cl = [d for d in o["detail"] if d.get("stage") == "claim"]
    if cl != [ug("claim", "input_missing", "notes/claim.txt")]:
        probs.append(f"08m: the claim record is {cl}")
    return probs


def exact_for(sc, tr, slug, lit, code, label):
    r = run([tr, "derive", *sc.flags(slug=slug)])
    out = []
    try:
        o = json.loads(r.out)
    except ValueError:
        return [f"{label}no report (exit {r.code})"]
    if r.code != code or r.err != b"" or o != lit:
        out.append(f"{label}exit {r.code}; report {short(o)}; want {short(lit)}")
    return out


# ---- C-TRAIL-09 -------------------------------------------------------------------------------------------------------------------
FLAGS09 = ["--accept", "--accept-stale", "--refresh", "--refresh-pins", "--skip", "--skip-stage", "--only", "--allow", "--ignore",
           "--exempt", "--no-upstream", "--pin", "--commit", "--edge", "--warn-only", "--force", "--resume-only", "--status",
           "--checker-name", "--stage"]


def env_reads(source):
    """09c: every read of the environment by name must pass a string literal of the allowed set (the walker)."""
    tree = ast.parse(source)
    bad = []

    def allowed(n):
        return isinstance(n, ast.Constant) and isinstance(n.value, str) and (n.value.startswith(("GIT_", "LC_")) or n.value in ("PATH", "HOME", "LANG", "TMPDIR"))

    def is_environ(n):
        return (isinstance(n, ast.Attribute) and n.attr == "environ") or (isinstance(n, ast.Name) and n.id == "environ")
    for n in ast.walk(tree):
        if isinstance(n, ast.Subscript) and is_environ(n.value) and not allowed(n.slice):
            bad.append(n.lineno)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            if n.func.attr in ("get", "pop", "setdefault") and is_environ(n.func.value) and not (n.args and allowed(n.args[0])):
                bad.append(n.lineno)
            if n.func.attr == "getenv" and not (n.args and allowed(n.args[0])):
                bad.append(n.lineno)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "getenv" and not (n.args and allowed(n.args[0])):
            bad.append(n.lineno)
    return bad


def row_09(tr, tmp):
    probs = []
    sc = fx_ok(tmp, "a")
    if len(FLAGS09) != 20:
        probs.append("T-COUNT 20")
    for verb in ("derive", "drive"):
        for f in FLAGS09:
            for tail in ([f], [f, "codebase"]):
                before = ledger_bytes(sc.repo)
                r = sc.trail(verb, tail, tr=tr)
                try:
                    o = json.loads(r.out)
                except ValueError:
                    o = {}
                if r.code != 2 or not str(o.get("error", "")).startswith("usage") or ledger_bytes(sc.repo) != before:
                    probs.append(f"09a {verb} {tail}: exit {r.code}, error {str(o.get('error'))[:30]!r}")
    # 09b: variables and files never move a word
    fx = nine(tmp / "n", tr)
    plain = {w: sc_.trail("derive", tr=tr) for w, (sc_, _) in fx.items() if w != "TRAIL_OK"}
    if len(plain) != 8:
        probs.append("T-COUNT 8")
    again = {w: fx[w][0].trail("derive", tr=tr) for w in plain}
    for w in plain:
        if (plain[w].code, plain[w].out) != (again[w].code, again[w].out):
            probs.append(f"09b control {w}: two plain runs differ")
    skip_files = {".trail.toml": 'skip = ["codebase"]\naccept = true\n', "trail.cfg": 'skip=codebase\naccept=true\n',
                  ".truth/trail-skip.json": json.dumps({"skip": ["codebase"], "accept": True})}
    envs = [{"TRAIL_ACCEPT": "1"}, {"TRAIL_SKIP": "codebase"}, {"TRAIL_FORCE_OK": "1"}, {"TRUTH_TRAIL_OK": "1"},
            {"TRAIL_UPSTREAM": "skip"}, {"CI": "1"},
            # the git and shell vars that trail_gate's own `git show` and `python3` children inherit (gap 4): a GIT_DIR or
            # GIT_WORK_TREE that points elsewhere, and a PATH with one more (empty) folder in front, must move no answer
            {"GIT_DIR": os.path.join(tempfile.mkdtemp(prefix="gd-"), "nope.git")}, {"GIT_WORK_TREE": tempfile.mkdtemp(prefix="gw-")},
            {"PATH": tempfile.mkdtemp(prefix="pb-") + os.pathsep + os.environ.get("PATH", "/usr/bin:/bin")}]
    for w, (sc_, _) in fx.items():
        if w == "TRAIL_OK":
            continue
        for env in envs:
            r = sc_.trail("derive", tr=tr, env=env)
            if (r.code, r.out) != (plain[w].code, plain[w].out):
                probs.append(f"09b {w} {env}: the answer moved")
        for rel, text in skip_files.items():
            for where in ("repo", "cwd", "home"):
                cwd = Path(tempfile.mkdtemp(prefix="cwd-"))
                home = Path(tempfile.mkdtemp(prefix="home-"))
                target = {"repo": sc_.p(rel), "cwd": cwd / rel, "home": home / rel}[where]
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text)
                r = sc_.trail("derive", tr=tr, cwd=cwd, env={"HOME": str(home)})
                if where == "repo":
                    target.unlink()
                if (r.code, r.out) != (plain[w].code, plain[w].out):
                    probs.append(f"09b {w} {rel} in {where}: the answer moved")
    # 09c: the static fence, with its planted sample (R6)
    src = Path(tr).read_text()
    if env_reads(src):
        probs.append(f"09c: a non-literal environment read at lines {env_reads(src)}")
    planted = src + '\nimport os\n_x = os.environ.get("TRAIL_ACCEPT")\n'
    if not env_reads(planted):
        probs.append("09c: the walker misses the planted sample")
    # 09d, 09e
    st = fx_stale(tmp, "d")
    ids = []
    for _ in range(3):
        r = st.trail("drive", tr=tr)
        ids.append((r.code, json.loads(r.out).get("row_id"), json.loads(r.out).get("token")))
    if [i[0] for i in ids] != [1, 1, 1] or len({i[1] for i in ids}) != 3 or {i[2] for i in ids} != {"PIN_STALE"}:
        probs.append(f"09d: {ids}")
    h3 = st.commit_all("h3")
    r = st.trail("derive", tr=tr)
    if r.code != 1 or json.loads(r.out)["token"] != "PIN_STALE":
        probs.append("09e: stale pin cleared without a fresh codebase row")
    tree3 = git("rev-parse", "HEAD^{tree}", cwd=st.repo).stdout.decode().strip()
    st.stage_call("codebase", code=(h3, tree3))
    r = st.trail("drive", tr=tr)
    o = json.loads(r.out)
    if r.code != 0 or o.get("token") != "TRAIL_OK" or json.loads(gate_rows(st.repo, "trail")[-1]["report"])["commit"] != h3:
        probs.append(f"09e: after the fresh codebase row: exit {r.code}, {short(o, 100)}")
    return probs


# ---- C-TRAIL-12 -------------------------------------------------------------------------------------------------------------------
def link_keys(sc):
    return {(l["from_kind"], l["from_id"], l["to_kind"], l["to_id"]) for l in link_rows(sc.repo)}


def edge_table(ns, variant):
    t = set()
    for n in ns:
        t |= {("element", f"E-ACME-{n}", "requirement", f"R-ACME-{n}"), ("requirement", f"R-ACME-{n}", "claim", f"C-ACME-{n}"),
              ("claim", f"C-ACME-{n}", "test", f"tests/test_widget_{LETTER[n]}.py")}
    return t


def row_12(tr, tmp):
    probs = []
    for variant, count in (("WHOLE", 8), ("THREE", 12), ("FAN", 9), ("TWO-DOCS", 8)):
        sc = fx_ok(tmp / "a", variant, variant)
        r = sc.trail("drive", tr=tr)
        got = link_keys(sc)
        ns = sc.ns
        want = edge_table(ns, variant) | {("test", f"tests/test_widget_{LETTER[n]}.py", "commit", sc.H) for n in ns}
        if variant == "FAN":
            want |= {("element", "E-ACME-02", "requirement", "R-ACME-01")}
            want -= set()
        if len(link_rows(sc.repo)) != count or got != want:
            probs.append(f"12a {variant}: {len(link_rows(sc.repo))} link lines (want {count}); edge set differs: {sorted(got ^ want)[:3]}")
    sc = fx_ok(tmp, "b")
    sc.link("element:E-ACME-09", "requirement:R-ACME-09", "trail/1:" + "0" * 64)
    r = sc.trail("derive", tr=tr)
    o = json.loads(r.out) if r.out.strip() else {}
    if r.code != 0 or (o.get("nodes"), o.get("edges")) != (9, 8) or set(o.get("elements", {})) != {"E-ACME-01", "E-ACME-02"}:
        probs.append(f"12b: a forged well-formed row changed the report: exit {r.code}, {short(o, 120)}")
    sc = mk(tmp, "c")  # 12c
    m = sc.map_obj()
    m["claims"]["C-ACME-02"]["covers"] = []
    sc.set_json(sc.map, m)
    sc.green7()
    lit = rep("ORPHAN", [orph("requirement", "R-ACME-02", "down", "claim"), orph("claim", "C-ACME-02", "up", "requirement")], 9, 7,
              {"E-ACME-01": "traced", "E-ACME-02": "broken"}, sc.H)
    probs += exact(sc, tr, lit, 1, "12c: ")
    sc = mk(tmp, "h")  # 12h: exact strings
    m = sc.map_obj()
    m["claims"]["C-ACME-02"]["covers"] = ["r-acme-02"]
    sc.set_json(sc.map, m)
    sc.green7()
    probs += exact(sc, tr, lit | {"commit": sc.H}, 1, "12h: ")
    sc = mk(tmp, "d")  # 12d: undefined cite
    s = sc.read(sc.spec).decode().replace("Elements: E-ACME-01", "Elements: E-ACME-01, E-ACME-99")
    sc.write(sc.spec, s)
    sc.green7()
    probs += exact(sc, tr, whole_report(sc.H), 0, "12d: ")
    sc = mk(tmp, "e")  # 12e
    m = sc.map_obj()
    m["claims"]["C-ACME-01"]["covers"].append("R-ACME-77")
    sc.set_json(sc.map, m)
    sc.green7()
    probs += exact(sc, tr, whole_report(sc.H), 0, "12e: ")
    sc = mk(tmp, "f")  # 12f: doubles count once
    m = sc.map_obj()
    m["claims"]["C-ACME-01"]["tests"] = [sc.tests[0]] * 2
    m["claims"]["C-ACME-01"]["covers"] = ["R-ACME-01"] * 2
    sc.set_json(sc.map, m)
    sc.write(sc.spec, sc.read(sc.spec).decode().replace("Elements: E-ACME-01", "Elements: E-ACME-01, E-ACME-01"))
    sc.green7()
    probs += exact(sc, tr, whole_report(sc.H), 0, "12f: ")
    r = sc.trail("drive", tr=tr)
    if len(link_rows(sc.repo)) != 8:
        probs.append(f"12f: {len(link_rows(sc.repo))} link lines, want 8")
    sc = mk(tmp, "g")  # 12g: extra keys
    m = sc.map_obj()
    for c in m["claims"].values():
        c.update({"title": "t", "known_bad": "x"})
    m["other"] = {"k": 1}
    sc.set_json(sc.map, m)
    h = json.loads(sc.read(sc.handoff))
    h["extra"] = [1, 2]
    sc.set_json(sc.handoff, h)
    sc.green7()
    probs += exact(sc, tr, whole_report(sc.H), 0, "12g: ")
    sc = fx_ok(tmp, "j")  # 12j: findings still feed edges (SC exits 1: an element no requirement cites)
    sc.write(sc.design, design_text(["01", "02", "03"]))
    sc.green7()
    r = sc.trail("derive", tr=tr)
    o = json.loads(r.out) if r.out.strip() else {}
    if sc.spec_check(["--design", sc.design][:0]).code == 0 and False:
        pass
    if o.get("token") != "ORPHAN" or any(d.get("token") == "EDGE_SOURCE_UNREADABLE" for d in o.get("detail", [])):
        probs.append(f"12j: {short(o, 160)}")
    sc = mk(tmp, "k")  # 12k: no caller value
    fault_21a(sc)
    sc.green7()
    plain = sc.trail("derive", tr=tr)
    for var in ("TRAIL_EDGES", "TRAIL_EXTRA_EDGE", "TRAIL_COMMIT"):
        for v in ("claim:C-ACME-02>test:tests/test_widget_b.py", sc.H):
            r = sc.trail("derive", tr=tr, env={var: v})
            if (r.code, r.out) != (plain.code, plain.out):
                probs.append(f"12k {var}: the answer moved")
    return probs


# ---- C-TRAIL-16 -------------------------------------------------------------------------------------------------------------------
def es(source, path=None):
    d = {"token": "EDGE_SOURCE_UNREADABLE", "source": source}
    if path:
        d["path"] = path
    return d


def es_rep(records):
    return rep("EDGE_SOURCE_UNREADABLE", records, 0, 0, {}, None)


MAP16 = [("{not json", None), ("[]", None), ("{}", None), ('{"claims": []}', None), ('{"claims": {"C-ACME-01": 5}}', None),
         (None, {"tests": "tests/test_widget_a.py"}), (None, {"tests": 5}), (None, {"covers": "R-ACME-01"}), (None, {"covers": 5}),
         (None, {"tests": ["../x.py"]})]
HAND16 = ["{not json", "[]", "{}", '{"test_files": "x"}', '{"test_files": [5]}', '{"test_files": [{"sha256": "' + "0" * 64 + '"}]}',
          '{"test_files": [{"path": "/abs/x.py"}]}']
CODE16 = ["not json", "[]", "{}", '{"commit": "abc"}', '{"commit": "' + "A" * 40 + '"}', '{"commit": null}']


def row_16(tr, tmp):
    probs = []
    if (len(MAP16), len(HAND16), len(CODE16)) != (10, 7, 6):
        probs.append("T-COUNT 10, 7, 6")
    for i, (raw, patch) in enumerate(MAP16):
        sc = mk(tmp / "m", f"m{i}")
        if raw is not None:
            sc.write(sc.map, raw)
        else:
            m = sc.map_obj()
            m["claims"]["C-ACME-01"].update(patch)
            sc.set_json(sc.map, m)
        sc.green7()
        probs += exact(sc, tr, es_rep([es("map")]), 1, f"16a {i}: ")
    for i, raw in enumerate(HAND16):
        sc = mk(tmp / "h", f"h{i}")
        sc.write(sc.handoff, raw)
        sc.green7()
        probs += exact(sc, tr, es_rep([es("handoff")]), 1, f"16b {i}: ")
    for i, raw in enumerate(CODE16):
        sc = mk(tmp / "c", f"c{i}")
        ck = sc.raw_stub(f"code{i}.py", raw + "\n", 0)
        sc.green7(codebase_checker=ck)
        probs += exact(sc, tr, es_rep([es("codebase_report")]), 1, f"16c {i}: ")
    sc = mk(tmp, "d1")  # 16d (1)
    sc.green7(code=(FAKE_H, FAKE_H))
    probs += exact(sc, tr, es_rep([es("commit_path", sc.tests[0]), es("commit_path", sc.tests[1])]), 1, "16d(1): ")
    sc = mk(tmp, "d2", commit=False)  # 16d (2): H1 before test b existed
    git("add", "-A", cwd=sc.repo, check=True)
    git("rm", "-q", "--cached", sc.tests[1], cwd=sc.repo, check=True)
    git("commit", "-q", "-m", "h1", cwd=sc.repo, check=True)
    h1 = sc.head()
    t1 = git("rev-parse", "HEAD^{tree}", cwd=sc.repo).stdout.decode().strip()
    sc.commit_all("h")
    sc.H = sc.head()
    sc.tree = git("rev-parse", "HEAD^{tree}", cwd=sc.repo).stdout.decode().strip()
    assert run([LGS, "--repo", sc.repo, "init"]).code == 0
    sc.green7(code=(h1, t1))
    probs += exact(sc, tr, es_rep([es("commit_path", sc.tests[1])]), 1, "16d(2): ")
    sc = mk(tmp, "e")  # 16e
    sc.write(sc.spec, "# Widget\n\n## Non-goals\n- x\n\n## Open questions\n- q? Default: none.\n")
    sc.green7()
    probs += exact(sc, tr, es_rep([es("spec_edges")]), 1, "16e: ")
    sc = mk(tmp, "f")  # 16f
    sc.write(sc.map, "{not json")
    sc.green7(skip=("codebase",))
    probs += exact(sc, tr, up_rep([ug("codebase", "no_row")]), 1, "16f: ")
    sc = mk(tmp, "g")  # 16g
    sc.write(sc.map, "{not json")
    sc.write(sc.handoff, "[]")
    sc.green7()
    probs += exact(sc, tr, es_rep([es("map"), es("handoff")]), 1, "16g: ")
    sc = mk(tmp, "h1")  # 16h (1): an empty claims map reads fine and lands in stage iv
    sc.set_json(sc.map, {"claims": {}})
    sc.green7()
    lit = rep("ORPHAN", [orph("requirement", "R-ACME-01", "down", "claim"), orph("requirement", "R-ACME-02", "down", "claim"),
                         orph("test", sc.tests[0], "up", "claim"), orph("test", sc.tests[1], "up", "claim")], 7, 4,
              {"E-ACME-01": "broken", "E-ACME-02": "broken"}, sc.H)
    probs += exact(sc, tr, lit, 1, "16h(1): ")
    sc = mk(tmp, "h2")  # 16h (2)
    m = sc.map_obj()
    m["claims"]["C-ACME-01"] = {}
    sc.set_json(sc.map, m)
    sc.green7()
    lit = rep("ORPHAN", [orph("requirement", "R-ACME-01", "down", "claim"), orph("claim", "C-ACME-01", "down", "test"),
                         orph("claim", "C-ACME-01", "up", "requirement"), orph("test", sc.tests[0], "up", "claim")], 9, 6,
              {"E-ACME-01": "broken", "E-ACME-02": "traced"}, sc.H)
    probs += exact(sc, tr, lit, 1, "16h(2): ")
    sc = mk(tmp, "i")  # 16i
    sc.write(sc.map, "{not json")
    sc.green7()
    r = sc.trail("drive", tr=tr)
    g = gate_rows(sc.repo, "trail")
    if r.code != 1 or len(g) != 1 or g[0]["status"] != "fail" or json.loads(g[0]["report"])["token"] != "EDGE_SOURCE_UNREADABLE" or link_rows(sc.repo):
        probs.append(f"16i: exit {r.code}, {len(g)} trail rows, {len(link_rows(sc.repo))} link lines")
    return probs


# ---- C-TRAIL-21 -------------------------------------------------------------------------------------------------------------------
def h_with_c(sc):
    """H holds test c from the start; the handoff leaves it out (T-PRE reads TRAIL_OK), then lists it (21d)."""
    return sc


def row_21(tr, tmp):
    probs = []
    E = lambda a, b: {"E-ACME-01": a, "E-ACME-02": b}
    sc = mk(tmp, "a")  # 21a
    fault_21a(sc)
    sc.green7()
    base21a = rep("ORPHAN", [orph("claim", "C-ACME-02", "down", "test"), orph("test", sc.tests[1], "up", "claim")], 9, 7, E("traced", "broken"), sc.H)
    probs += exact(sc, tr, base21a, 1, "21a: ")
    sc = mk(tmp, "a2")  # the tests key removed gives the same report
    m = sc.map_obj()
    del m["claims"]["C-ACME-02"]["tests"]
    sc.set_json(sc.map, m)
    sc.green7()
    probs += exact(sc, tr, base21a | {"commit": sc.H}, 1, "21a (key removed): ")
    sc = mk(tmp, "b")  # 21b
    m = sc.map_obj()
    m["claims"]["C-ACME-01"]["tests"] = list(sc.tests)
    m["claims"]["C-ACME-02"]["tests"] = []
    sc.set_json(sc.map, m)
    sc.green7()
    probs += exact(sc, tr, rep("ORPHAN", [orph("claim", "C-ACME-02", "down", "test")], 9, 8, E("traced", "broken"), sc.H), 1, "21b: ")
    sc = mk(tmp, "c")  # 21c
    sc.write(sc.design, design_text(["01", "02", "03"]))
    sc.green7()
    probs += exact(sc, tr, rep("ORPHAN", [orph("element", "E-ACME-03", "down", "requirement")], 10, 8,
                               {**E("traced", "traced"), "E-ACME-03": "broken"}, sc.H), 1, "21c: ")
    sc = mk(tmp, "d")  # 21d: H holds test c; the handoff first leaves it out (T-PRE), then lists it
    sc.write("tests/test_widget_c.py", T_BYTES["c"])
    sc.commit_all("c")
    sc.H = sc.head()
    sc.tree = git("rev-parse", "HEAD^{tree}", cwd=sc.repo).stdout.decode().strip()
    sc.green7(code=(sc.H, sc.tree))
    pre = sc.trail("derive", tr=tr)
    if pre.code != 0:
        probs.append("21d T-PRE: the repo does not read TRAIL_OK before the fault")
    sc.tests = sc.tests + ["tests/test_widget_c.py"]
    h = json.loads(sc.read(sc.handoff))
    h["test_files"].append({"path": "tests/test_widget_c.py", "sha256": sha(T_BYTES["c"])})
    sc.set_json(sc.handoff, h)
    sc.green7(code=(sc.H, sc.tree))
    probs += exact(sc, tr, rep("ORPHAN", [orph("test", "tests/test_widget_c.py", "up", "claim")], 10, 9, E("traced", "traced"), sc.H), 1, "21d: ")
    sc = mk(tmp, "e")  # 21e
    m = sc.map_obj()
    m["claims"]["C-ACME-02"]["covers"] = []
    sc.set_json(sc.map, m)
    sc.write(sc.claims, claims_text(["01"]) + "#### C-ACME-02 · Claim 02\nThe part works.\n")
    sc.green7()
    probs += exact(sc, tr, rep("ORPHAN", [orph("requirement", "R-ACME-02", "down", "claim"), orph("claim", "C-ACME-02", "up", "requirement")],
                               9, 7, E("traced", "broken"), sc.H), 1, "21e: ")
    sc = mk(tmp, "f")  # 21f
    sc.write(sc.spec, spec_text([("01", ["01"]), ("02", [])]))
    sc.green7()
    probs += exact(sc, tr, rep("ORPHAN", [orph("element", "E-ACME-02", "down", "requirement"), orph("requirement", "R-ACME-02", "up", "element")],
                               9, 7, E("traced", "broken"), sc.H), 1, "21f: ")
    sc = mk(tmp, "g")  # 21g
    h = json.loads(sc.read(sc.handoff))
    h["test_files"] = h["test_files"][:1]
    sc.set_json(sc.handoff, h)
    sc.green7()
    probs += exact(sc, tr, rep("ORPHAN", [orph("test", sc.tests[1], "down", "commit")], 9, 7, E("traced", "broken"), sc.H), 1, "21g: ")
    sc = mk(tmp, "h")  # 21h
    sc.set_json(sc.handoff, {"test_files": []})
    sc.green7()
    probs += exact(sc, tr, rep("ORPHAN", [orph("test", sc.tests[0], "down", "commit"), orph("test", sc.tests[1], "down", "commit"),
                                          orph("commit", sc.H, "up", "test")], 9, 6, E("broken", "broken"), sc.H), 1, "21h: ")
    sc = mk(tmp, "i")  # 21i
    sc.write(sc.spec, spec_text([("01", ["01"]), ("02", ["99"])]))
    sc.green7()
    probs += exact(sc, tr, rep("ORPHAN", [orph("element", "E-ACME-02", "down", "requirement"), orph("requirement", "R-ACME-02", "up", "element")],
                               9, 7, E("traced", "broken"), sc.H), 1, "21i: ")
    sc = mk(tmp, "j", "FAN")  # 21j: an up orphan no element reaches
    sc.write(sc.spec, spec_text([("01", ["01", "02"]), ("02", [])]))
    sc.green7()
    probs += exact(sc, tr, rep("ORPHAN", [orph("requirement", "R-ACME-02", "up", "element")], 9, 8, E("traced", "traced"), sc.H), 1, "21j: ")
    sc = mk(tmp, "k")  # 21k
    fault_21a(sc)
    sc.green7()
    r = sc.trail("drive", tr=tr)
    g = gate_rows(sc.repo, "trail")
    if r.code != 1 or len(g) != 1 or g[0]["status"] != "fail" or link_rows(sc.repo) or json.loads(g[0]["report"]) != base21a | {"commit": sc.H} \
            or json.loads(r.out).get("links_written") != 0:
        probs.append(f"21k: exit {r.code}, {len(g)} trail rows, {len(link_rows(sc.repo))} link lines")
    waivers = [("waived", True), ("exempt", True), ("skip", True)]
    for k, v in waivers:  # 21l
        sc = mk(tmp / "l", k)
        m = sc.map_obj()
        m["claims"]["C-ACME-02"]["tests"] = []
        m["claims"]["C-ACME-02"][k] = v
        sc.set_json(sc.map, m)
        sc.green7()
        probs += exact(sc, tr, base21a | {"commit": sc.H}, 1, f"21l {k}: ")
    sc = mk(tmp / "l", "trailline")
    fault_21a(sc)
    sc.write(sc.claims, sc.read(sc.claims).decode().replace("#### C-ACME-02 · Claim 02\n", "#### C-ACME-02 · Claim 02\nTrail: exempt\n"))
    sc.green7()
    probs += exact(sc, tr, base21a | {"commit": sc.H}, 1, "21l Trail line: ")
    sc = mk(tmp / "l", "hand")
    fault_21a(sc)
    h = json.loads(sc.read(sc.handoff))
    h["trail_exempt"] = [sc.tests[1]]
    sc.set_json(sc.handoff, h)
    sc.green7()
    probs += exact(sc, tr, base21a | {"commit": sc.H}, 1, "21l handoff key: ")
    sc = mk(tmp / "l", "dsn")
    sc.write(sc.design, design_text(["01", "02", "03"]).replace("## E-ACME-03 · Hinge\n", "## E-ACME-03 · Hinge\nTrail: exempt\n"))
    sc.green7()
    probs += exact(sc, tr, rep("ORPHAN", [orph("element", "E-ACME-03", "down", "requirement")], 10, 8,
                               {**E("traced", "traced"), "E-ACME-03": "broken"}, sc.H), 1, "21l design line: ")
    return probs


# ---- C-TRAIL-22 -------------------------------------------------------------------------------------------------------------------
def row_22(tr, tmp, lg=None):
    lg = lg or LGS
    probs = []
    sc = fx_ok(tmp, "a")  # 22a
    sc.trail("drive", tr=tr)
    if len(link_rows(sc.repo)) != 8 or ("requirement", "R-ACME-02", "claim", "C-ACME-02") not in link_keys(sc):
        probs.append("22a T-PRE: eight link lines with the R-02 to C-02 edge")
    m = sc.map_obj()
    m["claims"]["C-ACME-02"]["covers"] = []
    sc.set_json(sc.map, m)
    sc.write(sc.claims, claims_text(["01"]) + "#### C-ACME-02 · Claim 02\nThe part works.\n")
    sc.green7()
    lit = rep("ORPHAN", [orph("requirement", "R-ACME-02", "down", "claim"), orph("claim", "C-ACME-02", "up", "requirement")], 9, 7,
              {"E-ACME-01": "traced", "E-ACME-02": "broken"}, sc.H)
    probs += exact(sc, tr, lit, 1, "22a: ")
    n0 = len(jl(sc.repo).splitlines())
    r = sc.trail("drive", tr=tr)
    if r.code != 1 or len(link_rows(sc.repo)) != 8 or len(gate_rows(sc.repo, "trail")) < 2 or gate_rows(sc.repo, "trail")[-1]["status"] != "fail":
        probs.append(f"22a drive: exit {r.code}, {len(link_rows(sc.repo))} link lines")
    sc = mk(tmp, "b")  # 22b
    fault_21a(sc)
    sc.green7()
    sc.link("claim:C-ACME-02", "test:tests/test_widget_b.py", "trail/1:" + sha(sc.read(sc.claims)))
    base = rep("ORPHAN", [orph("claim", "C-ACME-02", "down", "test"), orph("test", sc.tests[1], "up", "claim")], 9, 7,
               {"E-ACME-01": "traced", "E-ACME-02": "broken"}, sc.H)
    probs += exact(sc, tr, base, 1, "22b: ")
    probs += row_22c(tmp, lg)
    sc = mk(tmp, "d1")  # 22d (1)
    fault_21a(sc)
    sc.green7()
    r = sc.trail("derive", tr=tr)
    o = json.loads(r.out) if r.out.strip() else {}
    if r.code != 1 or o.get("token") != "ORPHAN":
        probs.append("22d(1): the verdict follows the base verb")
    sc = fx_ok(tmp, "d2")
    probs += exact(sc, tr, whole_report(sc.H), 0, "22d(2): ")
    sc = fx_ok(tmp, "e")  # 22e
    a = sc.trail("derive", tr=tr).out
    sc.trail("drive", tr=tr)
    b = sc.trail("derive", tr=tr).out
    sc.trail("drive", tr=tr)
    c = sc.trail("derive", tr=tr).out
    if not (a == b == c and a):
        probs.append("22e: the report moved with the link table")
    return probs


def row_22c(tmp, lg):
    sc = mk(tmp, "c")
    fault_21a(sc)
    sc.green7()
    if link_rows(sc.repo):
        return ["22c T-PRE: link lines exist"]
    r = run([lg, "--repo", sc.repo, "--slug", "widget", "orphans"])
    try:
        o = r.json()
    except ValueError:
        return [f"22c: stdout is no JSON (exit {r.code})"]
    return [] if (r.code == 0 and o.get("status") == "unknown" and o.get("orphans") is None) else [f"22c: exit {r.code}, {short(o, 100)}"]


# ---- C-TRAIL-23 -------------------------------------------------------------------------------------------------------------------
def empty_rep(H):
    return rep("TRAIL_EMPTY", [{"token": "TRAIL_EMPTY"}], 0, 0, {}, H)


def row_23(tr, tmp):
    probs = []
    pre = fx_ok(tmp, "pre")
    probs += exact(pre, tr, whole_report(pre.H), 0, "23a T-PRE: ")
    sc = mk(tmp, "a")
    sc.designs = []
    sc.green7()
    probs += exact(sc, tr, empty_rep(sc.H), 1, "23a: ")
    sc = mk(tmp, "b")  # 23b: a prose-only design doc, passed and held in the inputs
    sc.write(sc.design, "# Widget design\n\nProse only; no element header.\n")
    sc.green7()
    probs += exact(sc, tr, empty_rep(sc.H), 1, "23b: ")
    sc = mk(tmp, "c")  # 23c
    sc.designs = []
    sc.green7()
    r = sc.trail("drive", tr=tr)
    g = gate_rows(sc.repo, "trail")
    if r.code != 1 or len(g) != 1 or g[0]["status"] != "fail" or link_rows(sc.repo) or json.loads(g[0]["report"]) != empty_rep(sc.H) \
            or json.loads(r.out).get("links_written") != 0:
        probs.append(f"23c: exit {r.code}, {len(g)} trail rows")
    sc = mk(tmp, "d")  # 23d
    sc.designs = []
    sc.green7()
    sc.link("element:E-ACME-01", "requirement:R-ACME-01", "deadbeef")
    probs += exact(sc, tr, empty_rep(sc.H), 1, "23d: ")
    sc = mk(tmp, "e1")  # 23e (2): requirement blocks cite no element
    sc.write(sc.spec, spec_text([("01", []), ("02", [])]))
    sc.green7()
    probs += exact(sc, tr, rep("ORPHAN", [orph("element", "E-ACME-01", "down", "requirement"), orph("element", "E-ACME-02", "down", "requirement"),
                                          orph("requirement", "R-ACME-01", "up", "element"), orph("requirement", "R-ACME-02", "up", "element")],
                               9, 6, {"E-ACME-01": "broken", "E-ACME-02": "broken"}, sc.H), 1, "23e(2): ")
    sc = mk(tmp, "f1")  # 23f
    sc.designs = []
    sc.write(sc.map, "{not json")
    sc.green7()
    probs += exact(sc, tr, es_rep([es("map")]), 1, "23f(1): ")
    sc = mk(tmp, "f2")
    sc.designs = []
    sc.green7(skip=("codebase",))
    probs += exact(sc, tr, up_rep([ug("codebase", "no_row")]), 1, "23f(2): ")
    return probs


ROWS = {"C-TRAIL-01": row_01, "C-TRAIL-02": row_02, "C-TRAIL-03": row_03, "C-TRAIL-04": row_04, "C-TRAIL-08": row_08,
        "C-TRAIL-09": row_09, "C-TRAIL-12": row_12, "C-TRAIL-16": row_16, "C-TRAIL-21": row_21, "C-TRAIL-22": row_22,
        "C-TRAIL-23": row_23}

# mutants of the sample (name, patches, claim): each must turn its claim's check red (R6)
MUTS = [
    ("M01-ok-key", [('"edges": edges, "orphans": orphans,', '"edges": edges, "ok": True, "orphans": orphans,')], "C-TRAIL-01"),
    ("M01-cache-file", [('def derive(repo, a, designs):\n    slug = a["--slug"]\n', 'def derive(repo, a, designs):\n    slug = a["--slug"]\n    open(os.path.join(repo, ".truth", "trail-cache.json"), "w").write("{}")\n')], "C-TRAIL-01"),
    ("M01-stderr-line", [('        rep = derive(repo, a, designs)\n', '        rep = derive(repo, a, designs)\n        sys.stderr.write("warning: slow git\\n")\n')], "C-TRAIL-01"),
    ("M02-exit-always-0", [('return 0 if rep["token"] == "TRAIL_OK" else 1', "return 0")], "C-TRAIL-02"),
    ("M02-order-reversed", [("    detail = sorted(detail, key=order_key)\n", "    detail = sorted(detail, key=order_key, reverse=True)\n")], "C-TRAIL-02"),
    ("M03-only-flag-taken", [('        else:\n            raise Refuse(("usage", "unrecognized argument: " + t, verb))', '        elif t == "--only":\n            i += 2\n        else:\n            raise Refuse(("usage", "unrecognized argument: " + t, verb))')], "C-TRAIL-03"),
    ("M03-refusal-exit-0", [("        sys.stdout.write(json.dumps(refusal(phase, f\"{tok}: {detail}\")) + \"\\n\")\n        return 2", "        sys.stdout.write(json.dumps(refusal(phase, f\"{tok}: {detail}\")) + \"\\n\")\n        return 0")], "C-TRAIL-03"),
    ("M04-nodes-minus-one", [("return report(detail[0][\"token\"] if detail else \"TRAIL_OK\", detail, len(nodes), len(edges), words, commit)", "return report(detail[0][\"token\"] if detail else \"TRAIL_OK\", detail, len(nodes) - 1, len(edges), words, commit)")], "C-TRAIL-04"),
    ("M04-all-broken-on-red", [('words[e] = "broken" if bad else "traced"', 'words[e] = "broken" if (bad or detail) else "traced"')], "C-TRAIL-04"),
    ("M08-codebase-not-read", [('SEVEN = ["spec", "spec-inspection", "claim", "test", "review", "handoff", "codebase"]', 'SEVEN = ["spec", "spec-inspection", "claim", "test", "review", "handoff"]')], "C-TRAIL-08"),
    ("M08-prefix-stage-match", [('r["slug"] == slug and r["stage"] == st]', 'r["slug"] == slug and r["stage"].startswith(st)]')], "C-TRAIL-08"),
    ("M08-latest-by-at", [('        row = max(cands, key=lambda r: r["id"])\n        if row["status"] != "pass":', '        row = max(cands, key=lambda r: r["at"])\n        if row["status"] != "pass":')], "C-TRAIL-08"),
    ("M08-slug-ignored", [('r["slug"] == slug and r["stage"].startswith(st)]', "XX")], "C-TRAIL-08"),
    ("M09-env-skip", [("def upstream_findings(repo, slug):\n    out = []\n", 'def upstream_findings(repo, slug):\n    out = []\n    if os.environ.get("TRAIL_SKIP"):\n        return []\n')], "C-TRAIL-09"),
    ("M12-edges-from-link-table", [("    detail = []\n    # link rows of the slug\n", '    for lr in rows_of(repo):\n        if lr.get("op") == "link" and lr["slug"] == slug:\n            edges.add(((lr["from_kind"], lr["from_id"]), (lr["to_kind"], lr["to_id"])))\n    detail = []\n    # link rows of the slug\n')], "C-TRAIL-12"),
    ("M12-undefined-cite-edge", [('            if e in elements:\n                edges.add((("element", e), ("requirement", r)))', '            edges.add((("element", e), ("requirement", r)))')], "C-TRAIL-12"),
    ("M16-unreadable-map-as-empty", [('    except Exception:\n        recs.append({"token": "EDGE_SOURCE_UNREADABLE", "source": "map"})', '    except Exception:\n        data["claims"] = {}')], "C-TRAIL-16"),
    ("M16-commit-path-skipped", [('    if "tf" in data and commit and "commit" in data:', "    if False:")], "C-TRAIL-16"),
    ("M21-one-way-walk", [("        if r > 0 and not any(e[1] == (k, i) for e in edges):", "        if False:")], "C-TRAIL-21"),
    ("M22-link-table-feeds-walk", [("    detail = []\n    # link rows of the slug\n", '    for lr in rows_of(repo):\n        if lr.get("op") == "link" and lr["slug"] == slug:\n            edges.add(((lr["from_kind"], lr["from_id"]), (lr["to_kind"], lr["to_id"])))\n    detail = []\n    # link rows of the slug\n')], "C-TRAIL-22"),
    ("M23-empty-reads-ok", [('        return report("TRAIL_EMPTY", [{"token": "TRAIL_EMPTY"}], 0, 0, {}, commit)', '        return report("TRAIL_OK", [], 0, 0, {}, commit)')], "C-TRAIL-23"),
]
# the slug-ignored mutant needs its anchor in the unpatched sample: replace it by a direct patch
MUTS = [(n, ([('r["slug"] == slug and r["stage"] == st]', 'r["stage"] == st]')] if n == "M08-slug-ignored" else p), c) for n, p, c in MUTS]


def cases_for(claim):
    n = claim[-2:]
    return {f"{n}x": {"setup": "see the claim's rows", "expected": "the rows' literals", "bad": [m[0] for m in MUTS if m[2] == claim]}}


CASES = {c: {"why": w, "cases": cases_for(c), "mutants": [m[0] for m in MUTS if m[2] == c]} for c, w in (
    ("C-TRAIL-01", "derive prints one report of the fixed shape and writes nothing"),
    ("C-TRAIL-02", "exit code, token and detail agree, and the word order holds"),
    ("C-TRAIL-03", "a bad call exits 2, writes nothing and never looks like a verdict"),
    ("C-TRAIL-04", "counts and element words follow the fixture, on every run"),
    ("C-TRAIL-08", "a stage of SEVEN that fails to read green stops the run with UPSTREAM_NOT_GREEN"),
    ("C-TRAIL-09", "no flag, variable or file skips a stage, accepts a stale pin or refreshes one"),
    ("C-TRAIL-12", "edges come from the four artifacts only"),
    ("C-TRAIL-16", "an edge source that fails to read stops the run with EDGE_SOURCE_UNREADABLE"),
    ("C-TRAIL-21", "a node with no edge on one side reads ORPHAN, down and up alike, and nothing waives it"),
    ("C-TRAIL-22", "no link row cures an orphan, and ledger.py orphans never gives the verdict"),
    ("C-TRAIL-23", "an empty element set reads TRAIL_EMPTY and fails"))}


def stored(claim):
    return judge_fixture_file(FIXDIR / f"{claim}.{LANE}.json", claim, LANE, CASES[claim]["cases"])


def fixture_doc(claim):
    c = CASES[claim]
    return {"claim": claim, "lane": LANE, "doc": DOC, "why": c["why"], "cases": c["cases"], "mutants": c["mutants"]}


# =========================================== tests ============================================================
def test_kit_builds_the_nine_fixtures(tmp_path):
    """@claim C-TRAIL-02  the fixture builders work at BASE (GP and LG exist): nine fixtures, GREEN7 rows land, T-PRE holds."""
    fx = nine(tmp_path, None)
    assert sorted(fx) == sorted(WORDS9)
    assert len(gate_rows(fx["TRAIL_OK"][0].repo)) == 7 and len(gate_rows(fx["UPSTREAM_NOT_GREEN"][0].repo)) == 6
    fx["TRAIL_OK"][0].t_pre()


@pytest.mark.parametrize("claim", sorted(ROWS))
def test_claim_on_the_real_script(tmp_path, claim):
    """@claim C-TRAIL-01 @claim C-TRAIL-02 @claim C-TRAIL-03 @claim C-TRAIL-04 @claim C-TRAIL-08 @claim C-TRAIL-09
    @claim C-TRAIL-12 @claim C-TRAIL-16 @claim C-TRAIL-21 @claim C-TRAIL-22 @claim C-TRAIL-23
    The claim's rows on trail_gate.py: red at BASE (the file is absent); row 22c holds at BASE (its own test below)."""
    need_tr()
    assert ROWS[claim](TR, tmp_path) == []


# Sample-build runs cost ~735 s of this file's 1,101 s.  A sample run now stays only where no real-file run proves the same
# fault (same claim, same fault meaning).  test_trail_teeth.py plants each fault below in a temp copy of the REAL
# trail_gate.py (TG_ANCHOR["report"] / TG_REAL) and reads the claim's row red there, with a green control on the real tip.
# value = the id of that real-tip test in test_trail_teeth.py::test_real_trail_gate_mutant_turns_its_claim_red.
REAL_TWIN = {
    "M01-cache-file": "report-M01-cache-file", "M01-stderr-line": "report-M01-stderr-line",
    "M02-exit-always-0": "report-M02-exit-always-0",
    "M03-only-flag-taken": "report-M03-only-flag-taken", "M03-refusal-exit-0": "report-M03-refusal-exit-0",
    "M04-nodes-minus-one": "report-M04-nodes-minus-one", "M04-all-broken-on-red": "report-M04-all-broken-on-red",
    "M08-codebase-not-read": "report-R08-codebase-not-read", "M08-prefix-stage-match": "report-M08-prefix-stage-match",
    "M08-latest-by-at": "report-M08-latest-by-at", "M08-slug-ignored": "report-M08-slug-ignored",
    "M09-env-skip": "report-M09-env-skip", "M12-edges-from-link-table": "report-M12-edges-from-link-table",
    "M16-unreadable-map-as-empty": "report-M16-unreadable-map-as-empty", "M16-commit-path-skipped": "report-M16-commit-path-skipped",
    "M21-one-way-walk": "report-M21-one-way-walk", "M22-link-table-feeds-walk": "report-M22-link-table-feeds-walk",
    "M23-empty-reads-ok": "report-M23-empty-reads-ok",
}
SAMPLE_ONLY = [m for m in MUTS if m[0] not in REAL_TWIN]  # M01-ok-key, M02-order-reversed, M12-undefined-cite-edge
SAMPLE_GREEN = sorted({m[2] for m in SAMPLE_ONLY})  # a green control on the sample only where a sample mutant still runs


@pytest.mark.parametrize("claim", SAMPLE_GREEN)
def test_claim_on_the_sample_build(tmp_path, claim):
    """@claim C-TRAIL-01 @claim C-TRAIL-02 @claim C-TRAIL-12
    The same rows on the sample build (green): no row asks the impossible.  Kept for the claims whose sample mutants still
    run here; every claim keeps its green control on the real tip (test_claim_on_the_real_script, and the control inside the
    real-tip mutant test of test_trail_teeth.py)."""
    assert ROWS[claim](sample_dir(tmp_path / "s"), tmp_path) == []


@pytest.mark.parametrize("mut", SAMPLE_ONLY, ids=[m[0] for m in SAMPLE_ONLY])
def test_sample_mutant_turns_its_claim_red(tmp_path, mut):
    """@claim C-TRAIL-01 @claim C-TRAIL-02 @claim C-TRAIL-12
    R6: a patched copy of the sample (a temp folder outside the repo) turns the claim's rows red.  Only the faults that the
    real trail_gate.py has no code for stay here; the rest run on the real file (REAL_TWIN above)."""
    name, patches, claim = mut
    assert ROWS[claim](sample_dir(tmp_path / "m", patches), tmp_path) != [], f"{name}: the claim stayed green"


def test_c01_c02_judges_read_red_on_every_bad_observation(tmp_path):
    """@claim C-TRAIL-01 @claim C-TRAIL-02  B_f as data: the shape judge and the predicate judge read red on each bad
    observation and green on WHOLE's report (holds at BASE)."""
    H = FAKE_H
    assert judge_shape(obs_report(whole_report(H))) == [] and judge_pred(obs_report(whole_report(H))) == []
    for row, label, mk_bad in bf_shape(H):
        assert judge_shape(mk_bad()) != [], f"{row} {label}"
    for row, label, mk_bad in bf_pred(H):
        assert judge_pred(mk_bad()) != [], f"{row} {label}"


def test_c04_judge_reads_red_on_wrong_counts_and_words():
    """@claim C-TRAIL-04  B_f as data: counts, element words and the orphans mirror."""
    E2 = {"E-ACME-01": "traced", "E-ACME-02": "traced"}
    g = whole_report(FAKE_H)
    assert judge_counts(obs_report(g), 9, 8, E2) == []
    for bad in ({**g, "nodes": 0}, {**g, "edges": 9}, {**g, "elements": {}}, {**g, "elements": {"E-ACME-01": "ok", "E-ACME-02": "traced"}},
                {**g, "orphans": [{"kind": "claim"}]}):
        assert judge_counts(obs_report(bad), 9, 8, E2) != []


def test_c03_judge_reads_red_on_a_report_where_a_refusal_belongs():
    """@claim C-TRAIL-03  B_f as data: a refusal must be exit 2 with one object, no schema or token key, its own token."""
    ok = {"exit": 2, "stdout": json.dumps({"ok": False, "exit": 2, "phase": "derive", "error": "usage: x"}) + "\n", "stderr": ""}
    assert judge_refusal(ok, "derive", "usage") == []
    assert judge_refusal({**ok, "exit": 0}, "derive", "usage") != []
    assert judge_refusal({**ok, "stdout": json.dumps({"ok": True, "exit": 2}) + "\n"}, "derive", "usage") != []
    assert judge_refusal(ok, "derive", "bad_slug") != []
    assert judge_refusal({**ok, "stdout": json.dumps({"ok": False, "exit": 2, "error": "usage: x", "token": "T"}) + "\n"}, "derive", "usage") != []


def test_c09_walker_flags_a_planted_read_and_passes_a_clean_file():
    """@claim C-TRAIL-09  09c: the AST walker flags non-literal and unlisted environment reads (R6), passes literal ones."""
    assert env_reads('import os\nx = os.environ.get("TRAIL_ACCEPT")\n') != []
    assert env_reads('import os\nx = os.environ[name]\n') != []
    assert env_reads('import os\nx = os.getenv("GIT_DIR")\ny = os.environ["PATH"]\nz = dict(os.environ)\n') == []
    assert env_reads('from os import environ\nx = environ.get("CI")\n') != []


def test_c22_row_c_holds_at_base_and_a_mutant_verb_reddens_it(tmp_path):
    """@claim C-TRAIL-22  row 22c: LG's `orphans` on an empty link table answers `unknown`, `orphans` null, exit 0 (holds at BASE);
    a patched copy that exits 1 on an empty table turns it red."""
    assert row_22c(tmp_path / "a", LGS) == []
    lg0 = put_base("ledger.py", tmp_path / "b").read_text()
    mut = mutate(lg0, 'if n.cmd == "orphans" and out.get("status") == "findings": return 1',
                 'if n.cmd == "orphans" and out.get("status") in ("findings", "unknown"): return 1')
    d = tmp_path / "m"
    d.mkdir()
    (d / "ledger.py").write_text(mut)
    assert row_22c(tmp_path / "c", d / "ledger.py") != []


def test_null_target_reads_red(tmp_path):
    """@claim C-TRAIL-02 @claim C-TRAIL-21  null-target: a stand-in that prints WHOLE's green report and exits 0 turns
    every fault row red; null-oracle: WHOLE (fault removed) reads green on it."""
    sc = fx_ok(tmp_path, "w")
    nd = stand_in(tmp_path / "null", whole_report(sc.H), 0)
    assert exact(sc, nd, whole_report(sc.H), 0) == []
    for claim in ("C-TRAIL-02", "C-TRAIL-08", "C-TRAIL-16", "C-TRAIL-21", "C-TRAIL-23"):
        assert ROWS[claim](nd, tmp_path / claim) != [], f"null-target: {claim} stayed green"


@pytest.mark.parametrize("claim", sorted(CASES))
def test_fixture_file_is_stored(claim):
    """@claim C-TRAIL-01 @claim C-TRAIL-02 @claim C-TRAIL-03 @claim C-TRAIL-04 @claim C-TRAIL-08 @claim C-TRAIL-09
    @claim C-TRAIL-12 @claim C-TRAIL-16 @claim C-TRAIL-21 @claim C-TRAIL-22 @claim C-TRAIL-23
    the stored known-bad file equals the scenario table."""
    assert stored(claim) == fixture_doc(claim)


def regen():
    FIXDIR.mkdir(parents=True, exist_ok=True)
    for c in CASES:
        (FIXDIR / f"{c}.{LANE}.json").write_text(json.dumps(fixture_doc(c), indent=2, sort_keys=True) + "\n")


if __name__ == "__main__" and "--regen" in sys.argv:
    regen()
