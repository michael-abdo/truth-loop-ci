"""Lane pins of the trail tests: C-TRAIL-17 to C-TRAIL-20 of docs/specs/trail-claims.md (E-TRAIL-04, E-TRAIL-05).

  C-TRAIL-17  a pin holds the sha256 the downstream stage's latest passed row recorded for the upstream file
  C-TRAIL-18  a recorded value that differs from the upstream file now reads PIN_STALE (commit read, working-copy reads)
  C-TRAIL-19  a downstream row that records no input for the upstream file reads PIN_UPSTREAM_MISSING
  C-TRAIL-20  a pin with the prefix `trail/1:` and a bad tail reads PIN_MALFORMED, and the row cures nothing

Every test names its claims in @claim tags. The file imports at BASE with no trail_gate.py; a test that needs it asserts the
file first (red, never a skip). The seam of claims 0.7 (rows 17f, 18b to 18g, 20f) loads the script with importlib, replaces
`upstream_findings` by a function returning [] and calls main(argv) with a derive argv, in process. A sample build of
trail_gate.py (SAMPLE_TR_SRC) is the green side; each mutant of it (temp folder outside the repo) turns its claim red.

Run:   PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p xdist.plugin -n auto test_trail_pins.py
Regen: python3 test_trail_pins.py --regen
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
    return subprocess.run(["python3", "-I", *argv], cwd=cwd, capture_output=True, timeout=60)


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
            if subprocess.run(["git", "show", f"{commit}:{t}"], cwd=repo, capture_output=True).returncode != 0:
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
            g = subprocess.run(["git", "show", f"{commit}:{fi}"], cwd=repo, capture_output=True)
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
# Lane pins: C-TRAIL-17 to C-TRAIL-20 (the pin of an edge: value, stale read, missing input, malformed pin)
# ===========================================================================================================
import contextlib
import importlib.util
import io

LANE = "pins"
D1, D2 = "docs/design/widget-design.md", "docs/design/widget-extra.md"
TRAILPFX = "trail/1:"
FULL_PIN = re.compile(r"trail/1:[0-9a-f]{64}")


def seam_run(tr, sc, extra=()):
    """The seam of claims 0.7: load TR with importlib, replace `upstream_findings` by a function returning [], call
    main(argv) with a derive argv. Stage i only is off. Returns (exit code, parsed report or None, raw stdout)."""
    spec = importlib.util.spec_from_file_location("trail_gate_seam_%d" % os.getpid(), str(tr))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert hasattr(mod, "upstream_findings"), "TR holds no module attribute `upstream_findings` (the seam of 0.7)"
    mod.upstream_findings = lambda *a, **k: []
    buf = io.StringIO()
    code = None
    with contextlib.redirect_stdout(buf):
        try:
            code = mod.main(["derive", *sc.flags(), *extra])
        except SystemExit as e:
            code = e.code
    try:
        return code, json.loads(buf.getvalue()), buf.getvalue()
    except ValueError:
        return code, None, buf.getvalue()


def seam_exact(tr, sc, lit, code, label):
    c, o, raw = seam_run(tr, sc)
    out = []
    if c != code:
        out.append(f"{label}exit {c}, want {code}")
    if o != lit:
        out.append(f"{label}the report differs: got {short(o if o is not None else raw)}; want {short(lit)}")
    return out


def tr_for(target, tmp):
    if target == "real":
        need_tr()
        return TR
    return sample_dir(Path(tmp) / "sample")


def stale(frm, to, pinned, now):
    return {"token": "PIN_STALE", "edge": {"from": frm, "to": to}, "pinned": pinned, "now": now}


def edge_of(n, kind):
    return {"E": ("element:E-ACME-%s" % n, "requirement:R-ACME-%s" % n), "R": ("requirement:R-ACME-%s" % n, "claim:C-ACME-%s" % n),
            "C": ("claim:C-ACME-%s" % n, "test:tests/test_widget_%s.py" % LETTER[n])}[kind]


E2 = {"E-ACME-01": "traced", "E-ACME-02": "traced"}


def recorded(sc, stage, path):
    """The row reader: the sha256 the decoded inputs of the latest passed row of `stage` hold for `path` (None: no entry)."""
    ps = [r for r in gate_rows(sc.repo, stage) if r["status"] == "pass"]
    if not ps:
        return None
    return next((x["sha256"] for x in dec_inputs(max(ps, key=lambda r: r["id"])) if x["path"] == path), None)


# ---- C-TRAIL-17 ------------------------------------------------------------------------------------------------------------------
def expected_pins(sc):
    """The pin of each link line, from the test's own hashlib: {(from, to): pin}."""
    out = {}
    for n in sc.ns:
        d = sc.designs[0] if sc.variant != "TWO-DOCS" else sc.designs[int(n) - 1]
        out[("element", f"E-ACME-{n}", "requirement", f"R-ACME-{n}")] = TRAILPFX + sha(sc.read(d))
        out[("requirement", f"R-ACME-{n}", "claim", f"C-ACME-{n}")] = TRAILPFX + sha(sc.read(sc.spec))
        out[("claim", f"C-ACME-{n}", "test", sc.tests[int(n) - 1])] = TRAILPFX + sha(sc.read(sc.claims))
        out[("test", sc.tests[int(n) - 1], "commit", sc.H)] = TRAILPFX + sha(sc.read(sc.tests[int(n) - 1]))
    return out


STAGE_OF = {"element": "spec", "requirement": "claim", "claim": "test", "test": "handoff"}


def row_17(tr, tmp):
    probs = []
    sc = fx_ok(tmp, "a")
    pins = {sha(sc.read(p)) for p in (sc.design, sc.spec, sc.claims, sc.tests[0], sc.tests[1])}
    if len(pins) != 5:
        probs.append("17b T-PRE: the five digests are not pairwise different")
    r = sc.trail("drive", tr=tr)
    ls = link_rows(sc.repo)
    want = expected_pins(sc)
    if len(ls) != 8:
        probs.append(f"17a: {len(ls)} link lines, want 8")
    for l in ls:
        key = (l["from_kind"], l["from_id"], l["to_kind"], l["to_id"])
        if l["pin"] != want.get(key):
            probs.append(f"17a {key}: pin {str(l['pin'])[:30]!r}, want {want.get(key, '?')[:30]!r}")
        up = {"element": sc.design, "requirement": sc.spec, "claim": sc.claims, "test": l["from_id"]}[l["from_kind"]]
        if l["pin"] != TRAILPFX + str(recorded(sc, STAGE_OF[l["from_kind"]], up)):
            probs.append(f"17a {key}: the pin differs from the recorded value of the latest passed {STAGE_OF[l['from_kind']]} row")
        if not (isinstance(l["pin"], str) and FULL_PIN.fullmatch(l["pin"])):
            probs.append(f"17e {key}: the pin is not trail/1: + 64 lower-case hex")
    sc = fx_ok(tmp, "c", "TWO-DOCS")  # 17c
    sc.trail("drive", tr=tr)
    ls = {(l["from_id"]): l["pin"] for l in link_rows(sc.repo) if l["from_kind"] == "element"}
    w = expected_pins(sc)
    if len(ls) != 2 or ls["E-ACME-01"] == ls["E-ACME-02"] or ls["E-ACME-01"] != TRAILPFX + sha(sc.read(D1)) \
            or ls["E-ACME-02"] != TRAILPFX + sha(sc.read(D2)):
        probs.append(f"17c: the element pins {ls}")
    sc = mk(tmp, "d")  # 17d
    h = json.loads(sc.read(sc.handoff))
    h["test_files"][0]["sha256"] = "0" * 64
    sc.set_json(sc.handoff, h)
    sc.green7()
    r = sc.trail("drive", tr=tr)
    got = {l["from_id"]: l["pin"] for l in link_rows(sc.repo) if l["from_kind"] == "test"}
    if r.code != 0 or got != {t: TRAILPFX + sha(sc.read(t)) for t in sc.tests}:
        probs.append(f"17d: exit {r.code}, test pins {short(got, 120)}")
    sc = fx_ok(tmp, "f")  # 17f: latest passed, not latest (seam)
    a_digest = sha(sc.read(sc.design))
    sc.append(sc.design, "One more prose line.\n")
    b_digest = sha(sc.read(sc.design))
    r = sc.gp("spec", sc.inputs_of("spec"), sc.stub("bad"))
    last2 = gate_rows(sc.repo, "spec")[-2:]
    if [x["status"] for x in last2] != ["pass", "fail"] or recorded(sc, "spec", sc.design) != a_digest \
            or {x["path"]: x["sha256"] for x in dec_inputs(last2[1])}[sc.design] != b_digest:
        probs.append("17f T-PRE: the row reader does not show pass(A) then fail(B)")
    probs += seam_exact(tr, sc, rep("PIN_STALE", [stale("element:E-ACME-01", "requirement:R-ACME-01", a_digest, b_digest),
                                                  stale("element:E-ACME-02", "requirement:R-ACME-02", a_digest, b_digest)], 9, 8,
                                    {"E-ACME-01": "broken", "E-ACME-02": "broken"}, sc.H), 1, "17f: ")
    return probs


# ---- C-TRAIL-18 ------------------------------------------------------------------------------------------------------------------
def row_18(tr, tmp):
    probs = []
    pre = mk(tmp, "pre").green7()  # 18a T-PRE
    probs += exact(pre, tr, whole_report(pre.H), 0, "18a T-PRE: ")
    sc = mk(tmp, "a")
    h2, tree2, x, y = commit_h2(sc)
    sc.green7(code=(h2, tree2))
    t = sc.tests[0]
    if sha(git("show", f"{h2}:{t}", cwd=sc.repo).stdout) != sha(x) or sha(sc.read(t)) != sha(y) or x == y or recorded(sc, "handoff", t) != sha(y):
        probs.append("18a T-PRE: the hashes of X, Y and the handoff row")
    lit18a = rep("PIN_STALE", [stale("test:" + t, "commit:" + h2, sha(y), sha(x))], 9, 8, {"E-ACME-01": "broken", "E-ACME-02": "traced"}, h2)
    probs += exact(sc, tr, lit18a, 1, "18a: ")
    # 18b: design doc, seam
    sc = fx_ok(tmp, "b")
    a_, = (sha(sc.read(sc.design)),)
    sc.append(sc.design, "More prose.\n")
    b_ = sha(sc.read(sc.design))
    probs += seam_exact(tr, sc, rep("PIN_STALE", [stale("element:E-ACME-01", "requirement:R-ACME-01", a_, b_),
                                                  stale("element:E-ACME-02", "requirement:R-ACME-02", a_, b_)], 9, 8,
                                    {"E-ACME-01": "broken", "E-ACME-02": "broken"}, sc.H), 1, "18b: ")
    sc = fx_ok(tmp, "b2", "TWO-DOCS")
    a_ = sha(sc.read(D2))
    sc.append(D2, "More prose.\n")
    b_ = sha(sc.read(D2))
    probs += seam_exact(tr, sc, rep("PIN_STALE", [stale("element:E-ACME-02", "requirement:R-ACME-02", a_, b_)], 9, 8,
                                    {"E-ACME-01": "traced", "E-ACME-02": "broken"}, sc.H), 1, "18b TWO-DOCS: ")
    # 18c: spec; 18d: claims doc
    sc = fx_ok(tmp, "c")
    a_ = sha(sc.read(sc.spec))
    sc.append(sc.spec, "\n")
    b_ = sha(sc.read(sc.spec))
    probs += seam_exact(tr, sc, rep("PIN_STALE", [stale("requirement:R-ACME-01", "claim:C-ACME-01", a_, b_),
                                                  stale("requirement:R-ACME-02", "claim:C-ACME-02", a_, b_)], 9, 8,
                                    {"E-ACME-01": "broken", "E-ACME-02": "broken"}, sc.H), 1, "18c: ")
    sc = fx_ok(tmp, "d")
    a_ = sha(sc.read(sc.claims))
    sc.append(sc.claims, "\n")
    b_ = sha(sc.read(sc.claims))
    probs += seam_exact(tr, sc, rep("PIN_STALE", [stale("claim:C-ACME-01", "test:" + sc.tests[0], a_, b_),
                                                  stale("claim:C-ACME-02", "test:" + sc.tests[1], a_, b_)], 9, 8,
                                    {"E-ACME-01": "broken", "E-ACME-02": "broken"}, sc.H), 1, "18d: ")
    # 18e: the same edits through the run runtime stop at stage i
    for name, rel in (("design", "design"), ("spec", "spec"), ("claims", "claims")):
        sc = fx_ok(tmp / "e", name)
        sc.append(getattr(sc, rel), "\n")
        r = sc.trail("derive", tr=tr)
        o = json.loads(r.out) if r.out.strip() else {}
        if r.code != 1 or o.get("token") != "UPSTREAM_NOT_GREEN" or any(d.get("token") == "PIN_STALE" for d in o.get("detail", [])):
            probs.append(f"18e {name}: exit {r.code}, token {o.get('token')!r}")
    # 18f: working-copy read of a test file (seam)
    sc = fx_ok(tmp, "f")
    t = sc.tests[1]
    a_ = sha(sc.read(t))
    sc.append(t, "# more\n")
    b_ = sha(sc.read(t))
    probs += seam_exact(tr, sc, rep("PIN_STALE", [stale("test:" + t, "commit:" + sc.H, a_, b_)], 9, 8,
                                    {"E-ACME-01": "traced", "E-ACME-02": "broken"}, sc.H), 1, "18f: ")
    # 18g: recorded Y, commit X, disk Z: one record
    sc = mk(tmp, "g")
    h2, tree2, x, y = commit_h2(sc)
    sc.green7(code=(h2, tree2))
    t = sc.tests[0]
    z = b"z = 7\n"
    sc.write(t, z)
    probs += seam_exact(tr, sc, rep("PIN_STALE", [stale("test:" + t, "commit:" + h2, sha(y), sha(z))], 9, 8,
                                    {"E-ACME-01": "broken", "E-ACME-02": "traced"}, h2), 1, "18g: ")
    # 18h: drive on 18a
    sc = fx_stale(tmp, "h")
    r = sc.trail("drive", tr=tr)
    o = json.loads(r.out) if r.out.strip() else {}
    g = gate_rows(sc.repo, "trail")
    if r.code != 1 or len(g) != 1 or g[0]["status"] != "fail" or json.loads(g[0]["report"])["token"] != "PIN_STALE" \
            or o.get("links_written") != 0 or link_rows(sc.repo):
        probs.append(f"18h: exit {r.code}, {len(g)} trail rows, {len(link_rows(sc.repo))} link lines")
    return probs


# ---- C-TRAIL-19 ------------------------------------------------------------------------------------------------------------------
def missing(frm, to, stage, path):
    return {"token": "PIN_UPSTREAM_MISSING", "edge": {"from": frm, "to": to}, "stage": stage, "path": path}


def t_pre_missing(sc, stage, path, other_stage):
    out = []
    if recorded(sc, stage, path) is not None:
        out.append(f"T-PRE: the {stage} row records the path")
    if recorded(sc, other_stage, path) is None:
        out.append(f"T-PRE: {other_stage} holds no entry either (a row of another stage must hold it)")
    if any(d.get("token") == "UPSTREAM_NOT_GREEN" for d in (json.loads(sc.trail("derive").out) if False else [])):
        out.append("upstream")
    return out


def row_19(tr, tmp):
    probs = []
    pre = mk(tmp, "pre").green7()
    probs += exact(pre, tr, whole_report(pre.H), 0, "19 T-PRE: ")
    sc = mk(tmp, "a")  # 19a
    sc.green7(omit={"spec": (D1,)})
    probs += [f"19a {p}" for p in t_pre_missing(sc, "spec", D1, "spec-inspection")]
    probs += exact(sc, tr, rep("PIN_UPSTREAM_MISSING", [missing("element:E-ACME-01", "requirement:R-ACME-01", "spec", D1),
                                                         missing("element:E-ACME-02", "requirement:R-ACME-02", "spec", D1)], 9, 8,
                               {"E-ACME-01": "broken", "E-ACME-02": "broken"}, sc.H), 1, "19a: ")
    sc = mk(tmp, "b")  # 19b
    sc.green7(omit={"claim": (sc.spec,)})
    probs += [f"19b {p}" for p in t_pre_missing(sc, "claim", sc.spec, "spec")]
    probs += exact(sc, tr, rep("PIN_UPSTREAM_MISSING", [missing("requirement:R-ACME-01", "claim:C-ACME-01", "claim", sc.spec),
                                                         missing("requirement:R-ACME-02", "claim:C-ACME-02", "claim", sc.spec)], 9, 8,
                               {"E-ACME-01": "broken", "E-ACME-02": "broken"}, sc.H), 1, "19b: ")
    sc = mk(tmp, "c")  # 19c
    sc.green7(omit={"test": (sc.claims,)})
    probs += [f"19c {p}" for p in t_pre_missing(sc, "test", sc.claims, "claim")]
    probs += exact(sc, tr, rep("PIN_UPSTREAM_MISSING", [missing("claim:C-ACME-01", "test:" + sc.tests[0], "test", sc.claims),
                                                         missing("claim:C-ACME-02", "test:" + sc.tests[1], "test", sc.claims)], 9, 8,
                               {"E-ACME-01": "broken", "E-ACME-02": "broken"}, sc.H), 1, "19c: ")
    sc = mk(tmp, "d")  # 19d
    sc.green7(omit={"handoff": (sc.tests[0],)})
    probs += [f"19d {p}" for p in t_pre_missing(sc, "handoff", sc.tests[0], "test")]
    probs += exact(sc, tr, rep("PIN_UPSTREAM_MISSING", [missing("test:" + sc.tests[0], "commit:" + sc.H, "handoff", sc.tests[0])], 9, 8,
                               {"E-ACME-01": "broken", "E-ACME-02": "traced"}, sc.H), 1, "19d: ")
    sc = mk(tmp, "e", "TWO-DOCS")  # 19e
    sc.green7(omit={"spec": (D2,)})
    probs += exact(sc, tr, rep("PIN_UPSTREAM_MISSING", [missing("element:E-ACME-02", "requirement:R-ACME-02", "spec", D2)], 9, 8,
                               {"E-ACME-01": "traced", "E-ACME-02": "broken"}, sc.H), 1, "19e: ")
    sc = mk(tmp, "f")  # 19f: missing beats stale on the same edge
    h2, tree2, x, y = commit_h2(sc)
    sc.green7(omit={"handoff": (sc.tests[0],)}, code=(h2, tree2))
    r = sc.trail("derive", tr=tr)
    o = json.loads(r.out) if r.out.strip() else {"detail": []}
    mine = [d for d in o["detail"] if d.get("edge", {}).get("from") == "test:" + sc.tests[0]]
    if [d["token"] for d in mine] != ["PIN_UPSTREAM_MISSING"]:
        probs.append(f"19f: records for the edge: {[d['token'] for d in mine]}")
    sc = mk(tmp, "g")  # 19g
    sc.green7(omit={"spec": (D1,)})
    r = sc.trail("drive", tr=tr)
    g = gate_rows(sc.repo, "trail")
    o = json.loads(r.out) if r.out.strip() else {}
    if r.code != 1 or len(g) != 1 or g[0]["status"] != "fail" or json.loads(g[0]["report"])["token"] != "PIN_UPSTREAM_MISSING" \
            or o.get("links_written") != 0 or link_rows(sc.repo):
        probs.append(f"19g: exit {r.code}, {len(g)} trail rows, {len(link_rows(sc.repo))} link lines")
    return probs


# ---- C-TRAIL-20 ------------------------------------------------------------------------------------------------------------------
def malformed(frm, to, pin, row_id=None):
    d = {"token": "PIN_MALFORMED", "edge": {"from": frm, "to": to}, "pin": pin}
    if row_id is not None:
        d["row_id"] = row_id
    return d


HEXA = "0123456789abcdef" * 4
TAILS20 = [HEXA[:63] + "A", HEXA[:63], HEXA + "0", HEXA[:63] + "g", "", HEXA + " ", HEXA + "\n"]


def row_20(tr, tmp):
    probs = []
    sc = fx_ok(tmp, "a")  # 20a
    probs += exact(sc, tr, whole_report(sc.H), 0, "20a T-PRE: ")
    rid, _ = sc.link("element:E-ACME-01", "requirement:R-ACME-01", "trail/1:abc")
    probs += exact(sc, tr, rep("PIN_MALFORMED", [malformed("element:E-ACME-01", "requirement:R-ACME-01", "trail/1:abc", rid)], 9, 8,
                               {"E-ACME-01": "broken", "E-ACME-02": "traced"}, sc.H), 1, "20a: ")
    if len(TAILS20) != 7:
        probs.append("T-COUNT 7")
    for i, tail in enumerate(TAILS20):  # 20b
        sc = fx_ok(tmp / "b", f"b{i}")
        pin = TRAILPFX + tail
        rid, _ = sc.link("element:E-ACME-01", "requirement:R-ACME-01", pin)
        if rows(sc.repo)[-1]["pin"] != pin:
            probs.append(f"20b {i} T-PRE: the row reader shows another pin")
        probs += exact(sc, tr, rep("PIN_MALFORMED", [malformed("element:E-ACME-01", "requirement:R-ACME-01", pin, rid)], 9, 8,
                                   {"E-ACME-01": "broken", "E-ACME-02": "traced"}, sc.H), 1, f"20b {i}: ")
    sc = fx_ok(tmp, "c")  # 20c
    rid, _ = sc.link("element:E-ACME-09", "requirement:R-ACME-09", "trail/1:abc")
    probs += exact(sc, tr, rep("PIN_MALFORMED", [malformed("element:E-ACME-09", "requirement:R-ACME-09", "trail/1:abc", rid)], 9, 8, E2, sc.H), 1, "20c: ")
    sc = fx_ok(tmp, "d")  # 20d
    rid, _ = sc.link("requirement:R-ACME-02", "claim:C-ACME-02", "trail/1:abc")
    probs += exact(sc, tr, rep("PIN_MALFORMED", [malformed("requirement:R-ACME-02", "claim:C-ACME-02", "trail/1:abc", rid)], 9, 8,
                               {"E-ACME-01": "traced", "E-ACME-02": "broken"}, sc.H), 1, "20d: ")
    sc = fx_ok(tmp, "e")  # 20e: the red stays
    sc.trail("drive", tr=tr)
    if len(link_rows(sc.repo)) != 8:
        probs.append("20e T-PRE: eight good link lines")
    rid, _ = sc.link("element:E-ACME-01", "requirement:R-ACME-01", "trail/1:abc")
    n_links = len(link_rows(sc.repo))
    toks = []
    for _ in range(2):
        r = sc.trail("drive", tr=tr)
        toks.append((r.code, json.loads(r.out).get("token") if r.out.strip().startswith(b"{") else None))
    g = gate_rows(sc.repo, "trail")
    if toks != [(1, "PIN_MALFORMED")] * 2 or [x["status"] for x in g[-2:]] != ["fail", "fail"] or len(link_rows(sc.repo)) != n_links:
        probs.append(f"20e: {toks}, links {n_links} -> {len(link_rows(sc.repo))}")
    sc = fx_ok(tmp, "f")  # 20f: the recorded value, seam
    def edit(rs):
        last = max((r for r in rs if r.get("op") == "gate" and r["stage"] == "spec"), key=lambda r: r["id"])
        ins = json.loads(last["inputs"])
        for x in ins:
            if x["path"] == D1:
                x["sha256"] = "abc"
        last["inputs"] = json.dumps(ins)
        return rs
    edit_ledger(sc, edit)
    probs += seam_exact(tr, sc, rep("PIN_MALFORMED", [malformed("element:E-ACME-01", "requirement:R-ACME-01", "trail/1:abc"),
                                                      malformed("element:E-ACME-02", "requirement:R-ACME-02", "trail/1:abc")], 9, 8,
                                    {"E-ACME-01": "broken", "E-ACME-02": "broken"}, sc.H), 1, "20f: ")
    sc = fx_ok(tmp, "g")  # 20g
    rid1, _ = sc.link("element:E-ACME-02", "requirement:R-ACME-02", "deadbeef")
    rid2, _ = sc.link("element:E-ACME-01", "requirement:R-ACME-01", "trail/1:abc")
    probs += exact(sc, tr, rep("PIN_MALFORMED", [malformed("element:E-ACME-01", "requirement:R-ACME-01", "trail/1:abc", rid2),
                                                 {"token": "LINK_HAND_WRITTEN", "row_id": rid1, "pin": "deadbeef"}], 9, 8,
                               {"E-ACME-01": "broken", "E-ACME-02": "traced"}, sc.H) , 1, "20g: ")
    sc = fx_ok(tmp, "h")  # 20h
    sc.link("element:E-ACME-01", "requirement:R-ACME-01", "trail/1:abc", slug="gadget")
    probs += exact(sc, tr, whole_report(sc.H), 0, "20h: ")
    return probs


ROWS = {"C-TRAIL-17": row_17, "C-TRAIL-18": row_18, "C-TRAIL-19": row_19, "C-TRAIL-20": row_20}
MUTS = [
    ("M17-pin-from-handoff-digest", [('out.append((("test", t), ("commit", commit), "trail/1:" + str(rec("handoff", t))))',
                                      'out.append((("test", t), ("commit", commit), "trail/1:" + str(next(x["sha256"] for x in json.load(open(os.path.join(repo, a["--handoff"])))["test_files"] if x["path"] == t))))')], "C-TRAIL-17"),
    ("M17-one-pin-for-all", [('"trail/1:" + str(rec("claim", a["--spec"]))', '"trail/1:" + str(rec("spec", elements[next(iter(elements))]))')], "C-TRAIL-17"),
    ("M17-no-prefix", [('out.append((("claim", c), ("test", t), "trail/1:" + str(rec("test", a["--claims"]))))', 'out.append((("claim", c), ("test", t), str(rec("test", a["--claims"]))))')], "C-TRAIL-17"),
    ("M17-latest-row-not-latest-passed", [('c = [r for r in rows_of(repo) if r.get("op") == "gate" and r["slug"] == slug and r["stage"] == stage and r["status"] == "pass"]', 'c = [r for r in rows_of(repo) if r.get("op") == "gate" and r["slug"] == slug and r["stage"] == stage]')], "C-TRAIL-17"),
    ("M18-no-commit-read", [('        elif fk == "test":\n            g = subprocess.run', '        elif False:\n            g = subprocess.run')], "C-TRAIL-18"),
    ("M18-no-working-copy-read", [("        if now != rec:\n", "        if False:\n")], "C-TRAIL-18"),
    ("M19-gap-filled-from-another-stage", [('        if rec is None:\n            detail.append({"token": "PIN_UPSTREAM_MISSING"',
                                            '        if rec is None:\n            alt = latest_passed(repo, slug, "spec-inspection" if stage == "spec" else "review")\n            rec = next((x["sha256"] for x in (decode_loose(alt) or []) if x["path"] == up_path), None) if alt else None\n        if rec is None:\n            detail.append({"token": "PIN_UPSTREAM_MISSING"')], "C-TRAIL-19"),
    ("M20-dollar-match", [("        elif not HEX.fullmatch(pin[8:]):", '        elif not re.match(r"[0-9a-f]{64}$", pin[8:]):')], "C-TRAIL-20"),
    ("M20-hand-word-for-prefixed", [('        if not (isinstance(pin, str) and pin.startswith("trail/1:")):', '        if not (isinstance(pin, str) and pin.startswith("trail/1:") and HEX.fullmatch(pin[8:])):')], "C-TRAIL-20"),
    ("M20-link-row-counted-as-edge", [("    detail = []\n    # link rows of the slug\n", '    for lr in rows_of(repo):\n        if lr.get("op") == "link" and lr["slug"] == slug:\n            edges.add(((lr["from_kind"], lr["from_id"]), (lr["to_kind"], lr["to_id"])))\n    detail = []\n    # link rows of the slug\n')], "C-TRAIL-20"),
]


def cases_for(claim):
    return {f"{claim[-2:]}x": {"setup": "see the claim's rows", "expected": "the rows' literals", "bad": [m[0] for m in MUTS if m[2] == claim]}}


CASES = {c: {"why": w, "cases": cases_for(c), "mutants": [m[0] for m in MUTS if m[2] == c]} for c, w in (
    ("C-TRAIL-17", "a pin holds the sha256 that the downstream stage's latest passed row recorded for the upstream file"),
    ("C-TRAIL-18", "a recorded value that differs from the upstream file now reads PIN_STALE, never pass"),
    ("C-TRAIL-19", "a downstream row that records no input for the upstream file reads PIN_UPSTREAM_MISSING"),
    ("C-TRAIL-20", "a pin with the prefix trail/1: and a bad tail reads PIN_MALFORMED, and the row cures nothing"))}


def stored(claim):
    return judge_fixture_file(FIXDIR / f"{claim}.{LANE}.json", claim, LANE, CASES[claim]["cases"])


def fixture_doc(claim):
    c = CASES[claim]
    return {"claim": claim, "lane": LANE, "doc": DOC, "why": c["why"], "cases": c["cases"], "mutants": c["mutants"]}


# =========================================== tests ============================================================
def test_kit_builds_the_pin_fixtures(tmp_path):
    """@claim C-TRAIL-18  T-PRE of the fixtures at BASE: the commit fixture of 18a holds X in H2, Y on disk, Y in the row."""
    sc = mk(tmp_path, "a")
    h2, tree2, x, y = commit_h2(sc)
    sc.green7(code=(h2, tree2))
    t = sc.tests[0]
    assert sha(git("show", f"{h2}:{t}", cwd=sc.repo).stdout) == sha(x) != sha(y) == sha(sc.read(t)) == recorded(sc, "handoff", t)
    sc2 = mk(tmp_path, "b")
    sc2.green7(omit={"spec": (D1,)})
    assert recorded(sc2, "spec", D1) is None and recorded(sc2, "spec-inspection", D1) is not None


@pytest.mark.parametrize("claim", sorted(ROWS))
def test_claim_on_the_real_script(tmp_path, claim):
    """@claim C-TRAIL-17 @claim C-TRAIL-18 @claim C-TRAIL-19 @claim C-TRAIL-20  the claim's rows on trail_gate.py
    (red at BASE: the file is absent)."""
    need_tr()
    assert ROWS[claim](TR, tmp_path) == []


@pytest.mark.parametrize("claim", sorted(ROWS))
def test_claim_on_the_sample_build(tmp_path, claim):
    """@claim C-TRAIL-17 @claim C-TRAIL-18 @claim C-TRAIL-19 @claim C-TRAIL-20  the same rows on the sample build: green."""
    assert ROWS[claim](sample_dir(tmp_path / "s"), tmp_path) == []


@pytest.mark.parametrize("mut", MUTS, ids=[m[0] for m in MUTS])
def test_sample_mutant_turns_its_claim_red(tmp_path, mut):
    """@claim C-TRAIL-17 @claim C-TRAIL-18 @claim C-TRAIL-19 @claim C-TRAIL-20  R6: a patched copy of the sample (outside
    the repo) turns the claim's rows red."""
    name, patches, claim = mut
    assert ROWS[claim](sample_dir(tmp_path / "m", patches), tmp_path) != [], f"{name}: the claim stayed green"



def reads_red(fn, *a):
    """The check reads red on a stand-in: it returns problems, or it cannot even find the rows the stand-in never wrote."""
    try:
        return fn(*a) != []
    except (IndexError, KeyError, TypeError, ValueError, AttributeError, AssertionError, SystemExit):
        return True


def test_null_target_reads_red(tmp_path):
    """@claim C-TRAIL-18 @claim C-TRAIL-19  null-target: a stand-in that prints WHOLE's green report and exits 0 turns the
    fault rows red; null-oracle: with the fault removed (WHOLE) the same check reads green on it."""
    sc = fx_ok(tmp_path, "w")
    nd = stand_in(tmp_path / "null", whole_report(sc.H), 0)
    assert exact(sc, nd, whole_report(sc.H), 0) == []
    for claim in ("C-TRAIL-19", "C-TRAIL-20"):
        assert reads_red(ROWS[claim], nd, tmp_path / claim), f"null-target: {claim} stayed green"


def test_the_seam_switches_off_stage_i_only(tmp_path):
    """@claim C-TRAIL-18  the seam: with `upstream_findings` replaced a moved design doc reads PIN_STALE; without it the
    same edit reads UPSTREAM_NOT_GREEN (row 18e). On the sample build, so it holds at BASE."""
    tr = sample_dir(tmp_path / "s")
    sc = fx_ok(tmp_path, "a")
    sc.append(sc.design, "x\n")
    c, o, raw = seam_run(tr, sc)
    assert c == 1 and o["token"] == "PIN_STALE"
    assert json.loads(sc.trail("derive", tr=tr).out)["token"] == "UPSTREAM_NOT_GREEN"


@pytest.mark.parametrize("claim", sorted(CASES))
def test_fixture_file_is_stored(claim):
    """@claim C-TRAIL-17 @claim C-TRAIL-18 @claim C-TRAIL-19 @claim C-TRAIL-20  the stored file equals the scenario table."""
    assert stored(claim) == fixture_doc(claim)


def regen():
    FIXDIR.mkdir(parents=True, exist_ok=True)
    for c in CASES:
        (FIXDIR / f"{c}.{LANE}.json").write_text(json.dumps(fixture_doc(c), indent=2, sort_keys=True) + "\n")


if __name__ == "__main__" and "--regen" in sys.argv:
    regen()
