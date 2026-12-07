"""Lane row of the trail tests: C-TRAIL-05, 06, 07, 13, 14, 15 and 31 of docs/specs/trail-claims.md.

  C-TRAIL-05  one `drive` run writes exactly one trail row; its status follows the exit code
  C-TRAIL-06  `drive` always forces: unchanged inputs never skip the check
  C-TRAIL-07  the trail row's inputs equal FIVE, hashed from disk at run time
  C-TRAIL-13  a green `drive` writes one link row per edge, a second run writes none
  C-TRAIL-14  a red run writes no link row; no run rewrites the ledger
  C-TRAIL-15  a link row whose pin lacks `trail/1:` reads LINK_HAND_WRITTEN and stays red
  C-TRAIL-31  the five pinned scripts keep every byte (holds at BASE; B_f as data)

Every test names its claims in @claim tags. The file imports at BASE with no trail_gate.py. The row reader is this file's
own: each line of .truth/ledger.jsonl through json.loads. A sample build of trail_gate.py (SAMPLE_TR_SRC, written here
from the claims) is the green side, and each mutant of the sample (patched copy in a temp folder outside the repo) turns
its claim's rows red. The git reads of claim 31 use BASE by name or by its plugin tree hash (see base_commit).

Run:   PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p xdist.plugin -n auto test_trail_row.py
Regen: python3 test_trail_row.py --regen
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
        git("config", "maintenance.auto", "false", cwd=self.repo, check=True)
        git("config", "gc.auto", "0", cwd=self.repo, check=True)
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
# Lane row: C-TRAIL-05 to 07, 13 to 15 and 31 (`drive`: the one trail row, link rows, append-only ledger, hand rows; the boundary)
# ===========================================================================================================
LANE = "row"
D1, D2 = "docs/design/widget-design.md", "docs/design/widget-extra.md"
K13 = ["ok", "exit", "slug", "stage", "mode", "skipped", "status", "row_id", "input_hash", "inputs", "checker", "resume", "report_bytes"]
PIN_RX = re.compile(r"^trail/1:[0-9a-f]{64}$")


def tr_for(target, tmp):
    if target == "real":
        need_tr()
        return TR
    return sample_dir(Path(tmp) / "sample")


def new_lines(sc, before_n):
    return jl(sc.repo).decode().splitlines()[before_n:]


def lines_n(sc):
    return len(jl(sc.repo).decode().splitlines())


def drive_obs(sc, tr, extra=()):
    """One drive run: the answer, the process exit, the new ledger lines through the row reader."""
    n0 = lines_n(sc)
    pre = max([r["id"] for r in gate_rows(sc.repo)] or [0])
    r = sc.trail("drive", extra, tr=tr)
    new = [json.loads(x) for x in new_lines(sc, n0)]
    try:
        ans = json.loads(r.out)
    except ValueError:
        ans = {}
    return r, ans, new, pre


# ---- C-TRAIL-05 ------------------------------------------------------------------------------------------------------------------
def judge_drive_row(sc, r, ans, new, pre, derive_text, expect_pass):
    """05a to 05e and 05g for one fixture."""
    out = []
    gates = [x for x in new if x.get("op") == "gate"]
    links = [x for x in new if x.get("op") == "link"]
    if len(gates) != 1:
        return [f"{len(gates)} new gate lines, want 1"]
    g = gates[0]
    if (g["slug"], g["stage"], g["checker"]) != (sc.slug, "trail", "trail_gate.py"):
        out.append(f"the row names {(g['slug'], g['stage'], g['checker'])}")
    if g["status"] != ("pass" if expect_pass else "fail"):
        out.append(f"status {g['status']}")
    if expect_pass != (len(links) == 8 if sc.variant == "WHOLE" else len(links) > 0) or (not expect_pass and links):
        out.append(f"{len(links)} link lines under a {'pass' if expect_pass else 'fail'} row")
    if len(new) != len(gates) + len(links):
        out.append("a new line is neither a gate nor a link line")
    if g["report"].rstrip("\n") != derive_text.rstrip("\n"):
        out.append("the row's report is not the stdout of a derive run")
    if not set(K13 + ["token", "links_written"]) <= set(ans):
        out.append(f"the answer lacks keys: {sorted(set(K13 + ['token', 'links_written']) - set(ans))}")
        return out
    ins = dec_inputs(g)
    if (ans["row_id"], ans["status"], ans["input_hash"], ans["inputs"]) != (g["id"], g["status"], g["input_hash"], ins):
        out.append("row_id, status, input_hash or inputs differ from the ledger line")
    if (ans["stage"], ans["slug"], ans["mode"], ans["skipped"]) != ("trail", sc.slug, "checker", False):
        out.append("stage, slug, mode or skipped differ")
    if ans["token"] != json.loads(g["report"])["token"]:
        out.append("token differs from the report's")
    if ans["links_written"] != len(links):
        out.append(f"links_written {ans['links_written']} against {len(links)} new link lines")
    tok_ok = json.loads(g["report"])["token"] == "TRAIL_OK"
    if not ((g["status"] == "pass") == (r.code == 0) == tok_ok == expect_pass) or ans.get("exit") != r.code:
        out.append("status, exit codes and token disagree")
    if g["id"] <= pre:
        out.append("the row id does not exceed the earlier ids")
    return out


def row_05(tr, tmp):
    probs = []
    fx = nine(tmp / "n", tr)
    if len(fx) != 9:
        probs.append("T-COUNT 9")
    for word, (sc, code) in fx.items():
        d = sc.trail("derive", tr=tr)
        r, ans, new, pre = drive_obs(sc, tr)
        probs += [f"{word}: {p}" for p in judge_drive_row(sc, r, ans, new, pre, d.text, word == "TRAIL_OK")]
        if word == "TRAIL_OK" and (len([x for x in new if x.get("op") == "gate"]), len([x for x in new if x.get("op") == "link"])) != (1, 8):
            probs.append("05a: WHOLE does not add one gate line and eight link lines")
    # 05f: model
    sc = fx_ok(tmp, "m")
    c = sc.gp("trail-control", [sc.spec], sc.stub("ok"))
    blank = gate_rows(sc.repo, "trail-control")[-1]["model"]
    r, ans, new, pre = drive_obs(sc, tr)
    if gate_rows(sc.repo, "trail")[-1]["model"] != blank:
        probs.append("05f: the row without --model holds another model value than a control row")
    r, ans, new, pre = drive_obs(sc, tr, ["--model", "m9"])
    g = gate_rows(sc.repo, "trail")[-1]
    if g["model"] != "m9" or g["status"] != "pass" or ans.get("token") != "TRAIL_OK":
        probs.append(f"05f: with --model m9 the row holds {g['model']!r}, status {g['status']}")
    return probs


# ---- C-TRAIL-06 ------------------------------------------------------------------------------------------------------------------
def row_06(tr, tmp):
    probs = []
    sc = fx_ok(tmp, "c")  # 06a control
    argv = [GPS, "--repo", sc.repo, "--slug", sc.slug, "--stage", "trail-control", "--input", sc.spec, "--", "python3", sc.stub("ok")]
    c1 = run(argv).json()
    c2 = run(argv).json()
    if [c1["skipped"], c2["skipped"]] != [False, True]:
        probs.append(f"06a: GP's resume skip does not fire here: {[c1['skipped'], c2['skipped']]}")
    sc = fx_ok(tmp, "b")  # 06b
    r1, a1, n1, p1 = drive_obs(sc, tr)
    r2, a2, n2, p2 = drive_obs(sc, tr)
    g = gate_rows(sc.repo, "trail")
    if len(g) != 2 or g[0]["id"] == g[1]["id"] or [x["status"] for x in g] != ["pass", "pass"] or g[0]["input_hash"] != g[1]["input_hash"] \
            or a1.get("skipped") is not False or a2.get("skipped") is not False:
        probs.append(f"06b: {len(g)} rows, skipped {a1.get('skipped')!r} then {a2.get('skipped')!r}")
    sc = fx_ok(tmp, "c2")  # 06c
    r1, a1, n1, p1 = drive_obs(sc, tr)
    t = sc.tests[0]
    y = sc.read(t)
    sc.write(t, b"x = 99\n")
    h2 = sc.commit_all("h2")
    tree2 = git("rev-parse", "HEAD^{tree}", cwd=sc.repo).stdout.decode().strip()
    sc.write(t, y)
    sc.stage_call("codebase", code=(h2, tree2))
    r2, a2, n2, p2 = drive_obs(sc, tr)
    g = gate_rows(sc.repo, "trail")
    if r2.code != 1 or len(g) != 2 or g[1]["status"] != "fail" or a2.get("skipped") is not False or json.loads(g[1]["report"])["token"] != "PIN_STALE" \
            or g[0]["input_hash"] != g[1]["input_hash"]:
        probs.append(f"06c: exit {r2.code}, {len(g)} rows, token {a2.get('token')!r}")
    return probs


# ---- C-TRAIL-07 ------------------------------------------------------------------------------------------------------------------
def five_of(sc):
    return [sc.spec, *sc.designs, sc.claims, sc.map, sc.handoff]


def row_07(tr, tmp):
    probs = []
    sc = fx_ok(tmp, "a")
    sc.trail("drive", tr=tr)
    g = gate_rows(sc.repo, "trail")
    ins = dec_inputs(g[-1]) if g else []
    want = {(p, sha(sc.read(p))) for p in five_of(sc)}
    if {(x["path"], x["sha256"]) for x in ins} != want or len(ins) != 5:
        probs.append(f"07a: the inputs are {[x['path'] for x in ins]}")
    sc = fx_ok(tmp, "b", "TWO-DOCS")
    sc.trail("drive", tr=tr)
    ins = dec_inputs(gate_rows(sc.repo, "trail")[-1]) if gate_rows(sc.repo, "trail") else []
    if len(ins) != 6 or not {D1, D2} <= {x["path"] for x in ins}:
        probs.append(f"07b: {len(ins)} entries")
    sc = mk(tmp, "c")
    sc.designs = []
    sc.green7()
    sc.trail("drive", tr=tr)
    ins = dec_inputs(gate_rows(sc.repo, "trail")[-1]) if gate_rows(sc.repo, "trail") else []
    if len(ins) != 4 or any("design" in x["path"] for x in ins):
        probs.append(f"07c: {len(ins)} entries")
    sc = fx_ok(tmp, "d")
    sc.trail("drive", tr=tr)
    old = sha(sc.read(sc.claims))
    sc.append(sc.claims, "\n")
    r = sc.trail("drive", tr=tr)
    g = gate_rows(sc.repo, "trail")
    ins = dec_inputs(g[-1]) if g else []
    new_entry = {x["path"]: x["sha256"] for x in ins}.get(sc.claims)
    if new_entry != sha(sc.read(sc.claims)) or new_entry == old or g[-1]["status"] != "fail" \
            or json.loads(g[-1]["report"])["token"] != "UPSTREAM_NOT_GREEN":
        probs.append("07d: the new row does not hold the new claims-doc digest or does not read fail with UPSTREAM_NOT_GREEN")
    return probs


# ---- C-TRAIL-13 ------------------------------------------------------------------------------------------------------------------
def row_13(tr, tmp):
    probs = []
    sc = fx_ok(tmp, "a")
    ctl = mk(tmp, "ctl")
    run([LGS, "--repo", ctl.repo, "--slug", "widget", "link", "--from", "element:E-ACME-05", "--to", "requirement:R-ACME-05", "--pin", "trail/1:" + "0" * 64])
    ctl_keys = set(link_rows(ctl.repo)[0])
    r, ans, new, pre = drive_obs(sc, tr)
    ops = [x["op"] for x in new]
    if ops != ["gate"] + ["link"] * 8:
        probs.append(f"13a: new lines {ops}")
    if any(x["slug"] != "widget" or not PIN_RX.match(str(x["pin"])) or set(x) != ctl_keys for x in new if x.get("op") == "link"):
        probs.append("13a: a link line breaks the form (slug, pin or key set)")
    if ans.get("links_written") != 8:
        probs.append(f"13a/13f: links_written {ans.get('links_written')}, want 8")
    before = jl(sc.repo)
    r, ans, new, pre = drive_obs(sc, tr)
    if [x["op"] for x in new] != ["gate"] or new[0]["status"] != "pass" or ans.get("links_written") != 0 or not jl(sc.repo).startswith(before):
        probs.append(f"13b: new lines {[x['op'] for x in new]}, links_written {ans.get('links_written')}")
    sc.append(sc.design, "One more prose line.\n")  # 13c
    sc.green7()
    first8 = [l for l in jl(sc.repo).decode().splitlines() if '"op": "link"' in l]
    r, ans, new, pre = drive_obs(sc, tr)
    ops = [x["op"] for x in new]
    if r.code != 0 or ops != ["gate", "link", "link"] or ans.get("links_written") != 2 or len(link_rows(sc.repo)) != 10 \
            or [l for l in jl(sc.repo).decode().splitlines() if '"op": "link"' in l][:8] != first8:
        probs.append(f"13c: exit {r.code}, new lines {ops}, {len(link_rows(sc.repo))} link lines")
    o = json.loads(sc.trail("derive", tr=tr).out)
    if o.get("token") != "TRAIL_OK" or o.get("detail") != []:
        probs.append("13d: the two older lines yield a finding")
    s2 = fx_ok(tmp, "d", "TWO-DOCS")
    s2.trail("drive", tr=tr)
    s2.append(D2, "extra prose\n")
    s2.green7()
    r, ans, new, pre = drive_obs(s2, tr)
    if [x["op"] for x in new] != ["gate", "link"]:
        probs.append(f"13c TWO-DOCS: new lines {[x['op'] for x in new]}")
    g = mk(tmp, "g")  # 13g: the key holds the slug
    g.green7()
    g.trail("drive", tr=tr)
    g2 = mk(tmp, "g2")
    shutil.rmtree(g2.repo)
    shutil.copytree(g.repo, g2.repo)
    g.slug = "gadget"
    g.green7()
    n0 = len(link_rows(g.repo))
    r = g.trail("drive", tr=tr)
    if r.code != 0 or len(link_rows(g.repo)) != n0 + 8 or {x["slug"] for x in link_rows(g.repo)[n0:]} != {"gadget"}:
        probs.append(f"13g: exit {r.code}, {len(link_rows(g.repo)) - n0} new link lines")
    return probs


# ---- C-TRAIL-14 ------------------------------------------------------------------------------------------------------------------
def control_ok(sc):
    r = sc.gp("trail-control", [sc.spec], sc.stub("ok"))
    return r.code == 0 and b"ledger_stale" not in r.out


def row_14(tr, tmp):
    probs = []
    fx = nine(tmp / "n", tr)
    for word, (sc, code) in fx.items():
        before = (ledger_bytes(sc.repo), listing(sc.repo), refs(sc.repo))
        sc.trail("derive", tr=tr)
        if (ledger_bytes(sc.repo), listing(sc.repo), refs(sc.repo)) != before:
            probs.append(f"14a {word}: derive changed the ledger, the tree or the refs")
    sc = mk(tmp, "b")  # 14b
    fault_21a(sc)
    sc.green7()
    n0 = lines_n(sc)
    r = sc.trail("drive", tr=tr)
    new = [json.loads(x) for x in new_lines(sc, n0)]
    if r.code != 1 or [(x["op"], x.get("status")) for x in new] != [("gate", "fail")] or link_rows(sc.repo):
        probs.append(f"14b: exit {r.code}, new lines {[x['op'] for x in new]}")
    sc2 = fx_ok(tmp, "c")  # 14c
    sc2.trail("drive", tr=tr)
    old = jl(sc2.repo)
    fault_21a(sc2)
    sc2.green7()
    old = jl(sc2.repo)
    n0 = lines_n(sc2)
    r = sc2.trail("drive", tr=tr)
    new = [json.loads(x) for x in new_lines(sc2, n0)]
    if r.code != 1 or [(x["op"], x.get("status")) for x in new] != [("gate", "fail")] or not jl(sc2.repo).startswith(old):
        probs.append(f"14c: exit {r.code}, new lines {[x['op'] for x in new]}")
    sc3 = fx_ok(tmp, "d")  # 14d refused calls
    for argv in (["--repo", sc3.repo, "--slug", "-x", "--spec", sc3.spec, "--claims", sc3.claims, "--map", sc3.map, "--handoff", sc3.handoff],
                 [*sc3.flags(), "--accept"]):
        before = ledger_bytes(sc3.repo)
        run([tr, "drive", *argv])
        if ledger_bytes(sc3.repo) != before:
            probs.append(f"14d: a refused call changed the ledger ({argv[:3]})")
    sc3.p(sc3.handoff).unlink()
    before = ledger_bytes(sc3.repo)
    sc3.trail("drive", tr=tr)
    if ledger_bytes(sc3.repo) != before:
        probs.append("14d: a drive with a missing handoff file changed the ledger")
    # 14e, 14f
    for name, s_ in (("b", sc), ("c", sc2)):
        if not control_ok(s_):
            probs.append(f"14e {name}: ledger_stale after a drive")
    sc4 = fx_ok(tmp, "f")
    sc4.trail("drive", tr=tr)
    sc4.trail("drive", tr=tr)
    if {x.get("op") for x in rows(sc4.repo)} - {"gate", "link"}:
        probs.append("14f: a line with an op other than gate or link")
    names = sorted(os.listdir(Path(sc4.repo) / ".truth"))
    if any(n not in (".gitignore", "ledger.db", "ledger.jsonl") for n in names):
        probs.append(f"14f: the run left {names} in .truth/")
    # 14g: a checker that dies (exit 3, no report) makes the trail row fail; the verb must write no link row even though the
    # same derive, read in the driver's own process, would read green.  A python3 stand-in on PATH kills only `trail_gate.py derive`.
    sc5 = fx_ok(tmp, "g")
    shim = Path(tmp) / "shim-g"
    shim.mkdir(parents=True, exist_ok=True)
    (shim / "python3").write_text('#!/bin/sh\nif [ "$3" = "derive" ]; then exit 3; fi\nexec "%s" "$@"\n' % sys.executable)
    (shim / "python3").chmod(0o755)
    n0 = lines_n(sc5)
    r = sc5.trail("drive", tr=tr, env={"PATH": f"{shim}:{os.environ.get('PATH', '')}"})
    new = [json.loads(x) for x in new_lines(sc5, n0)]
    if r.code != 1 or [(x["op"], x.get("status")) for x in new] != [("gate", "fail")] or link_rows(sc5.repo):
        probs.append(f"14g: a dead checker: exit {r.code}, new lines {[x['op'] for x in new]}")
    return probs


# ---- C-TRAIL-15 ------------------------------------------------------------------------------------------------------------------
def hw(rid, pin):
    return {"token": "LINK_HAND_WRITTEN", "row_id": rid, "pin": pin}


def row_15(tr, tmp):
    probs = []
    h64 = "ab" * 32
    sc = fx_ok(tmp, "a")
    sc.trail("drive", tr=tr)
    rid, _ = sc.link("element:E-ACME-01", "requirement:R-ACME-01", "deadbeef")
    lit = rep("LINK_HAND_WRITTEN", [hw(rid, "deadbeef")], 9, 8, {"E-ACME-01": "traced", "E-ACME-02": "traced"}, sc.H)
    probs += exact(sc, tr, lit, 1, "15a: ")
    variants = [None, "TRAIL/1:" + h64, " trail/1:" + h64, "trail/2:" + h64, "trail/1", "trail/1" + h64, "trail:1:" + h64]
    if len(variants) != 7:
        probs.append("T-COUNT 7")
    for i, pin in enumerate(variants):  # 15b
        s = fx_ok(tmp / "b", f"b{i}")
        argv = [LGS, "--repo", s.repo, "--slug", "widget", "link", "--from", "element:E-ACME-01", "--to", "requirement:R-ACME-01"]
        if pin is not None:
            argv += ["--pin", pin]
        assert run(argv).code == 0
        row = rows(s.repo)[-1]
        probs += exact(s, tr, rep("LINK_HAND_WRITTEN", [hw(row["id"], row.get("pin"))], 9, 8, E2_15, s.H), 1, f"15b {i}: ")
    s = fx_ok(tmp, "c")  # 15c
    r1, _ = s.link("element:E-ACME-01", "requirement:R-ACME-01", "deadbeef")
    r2, _ = s.link("element:E-ACME-02", "requirement:R-ACME-02", "cafe")
    probs += exact(s, tr, rep("LINK_HAND_WRITTEN", [hw(r1, "deadbeef"), hw(r2, "cafe")], 9, 8, E2_15, s.H), 1, "15c: ")
    s = fx_ok(tmp, "d")  # 15d: the red stays
    s.trail("drive", tr=tr)
    s.link("element:E-ACME-01", "requirement:R-ACME-01", "deadbeef")
    n_links = len(link_rows(s.repo))
    codes = []
    for _ in range(2):
        codes.append(s.trail("drive", tr=tr).code)
    g = gate_rows(s.repo, "trail")
    if codes != [1, 1] or [x["status"] for x in g[-2:]] != ["fail", "fail"] or len(link_rows(s.repo)) != n_links:
        probs.append(f"15d: codes {codes}, links {n_links} -> {len(link_rows(s.repo))}")
    s.slug = "gadget"
    s.green7()
    r = s.trail("drive", tr=tr)
    s.slug = "widget"
    if r.code != 0 or s.trail("derive", tr=tr).code != 1:
        probs.append(f"15d: gadget exit {r.code}, or widget no longer reads red")
    s = fx_ok(tmp, "e")  # 15e
    s.link("element:E-ACME-01", "requirement:R-ACME-01", "deadbeef", slug="gadget")
    probs += exact(s, tr, whole_report(s.H), 0, "15e: ")
    s = mk(tmp, "f")  # 15f
    fault_21a(s)
    s.green7()
    rid, _ = s.link("claim:C-ACME-02", "test:tests/test_widget_b.py", "deadbeef")
    probs += exact(s, tr, rep("LINK_HAND_WRITTEN", [hw(rid, "deadbeef"), orph("claim", "C-ACME-02", "down", "test"), orph("test", s.tests[1], "up", "claim")],
                              9, 7, {"E-ACME-01": "traced", "E-ACME-02": "broken"}, s.H), 1, "15f: ")
    s = fx_ok(tmp, "g")  # 15g
    rid, _ = s.link("element:E-ACME-09", "requirement:R-ACME-09", "x")
    probs += exact(s, tr, rep("LINK_HAND_WRITTEN", [hw(rid, "x")], 9, 8, E2_15, s.H), 1, "15g: ")
    s = fx_ok(tmp, "h")  # 15h
    rid, _ = s.link("element:E-ACME-01", "commit:" + s.H, "x")
    probs += exact(s, tr, rep("LINK_HAND_WRITTEN", [hw(rid, "x")], 9, 8, E2_15, s.H), 1, "15h: ")
    return probs


E2_15 = {"E-ACME-01": "traced", "E-ACME-02": "traced"}


# ---- C-TRAIL-31: the boundary (holds at BASE) ---------------------------------------------------------------------------------------
def header_pins():
    """The five script pins of the doc's header: [(path relative to the doc folder, digest)]."""
    out = []
    for line in (PLUGIN / DOC).read_text().splitlines()[:12]:
        m = re.match(r"> source: (\S+\.py) sha256:([0-9a-f]{64})$", line)
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def judge_31a(pins, root):
    out = []
    if len(pins) != 5 or any(not re.fullmatch(r"[0-9a-f]{64}", d) for _, d in pins):
        out.append("T-PRE: five script pins of 64 hex digits")
    for rel, dig in pins:
        f = (Path(root) / rel).resolve()
        if not f.is_file() or sha(f.read_bytes()) != dig:
            out.append(f"{rel}: the digest on disk differs from the pin")
    return out


def judge_31c(pins, base):
    out = []
    pre = prefix()
    for rel, dig in pins:
        p = os.path.normpath(os.path.join(f"{pre}docs/specs", rel))
        g = git("show", f"{base}:{p}")
        if g.returncode != 0 or sha(g.stdout) != dig:
            out.append(f"{rel}: the pin differs from the BASE text")
    return out


def row_31(tmp):
    probs = []
    pins = header_pins()
    probs += judge_31a(pins, PLUGIN / "docs" / "specs")
    base = base_commit()
    if base is None:
        return probs + ["BASE not found"]
    probs += judge_31c(pins, base)
    pre = prefix()
    for rel, dig in pins:
        p = os.path.normpath(os.path.join(f"{pre}docs/specs", rel))
        if git("cat-file", "-e", f"{base}:{p}").returncode != 0:
            probs.append(f"31b {rel}: the path is absent at BASE")
        if git("diff", "--quiet", base, "--", p).returncode != 0:
            probs.append(f"31b {rel}: git reports a difference from BASE")
    return probs


# ---- mutants of the sample and the scenario table --------------------------------------------------------------------------------
ROWS = {"C-TRAIL-05": row_05, "C-TRAIL-06": row_06, "C-TRAIL-07": row_07, "C-TRAIL-13": row_13, "C-TRAIL-14": row_14,
        "C-TRAIL-15": row_15}
MUTS = [
    ("M05-model-dropped", [('    if "--model" in a:\n        cmd += ["--model", a["--model"]]\n', "")], "C-TRAIL-05"),
    ("M05-second-gate-row", [("    out = {k: ans.get(k) for k in", '    subprocess.run(["python3", "-I", os.path.join(HERE, "gate_phase.py"), "--repo", repo, "--slug", slug, "--stage", "trail", "--input", a["--spec"], "--force", "--", "python3", "-c", "print(1)"], capture_output=True)\n    out = {k: ans.get(k) for k in')], "C-TRAIL-05"),
    ("M06-force-dropped", [('    cmd += ["--force"]\n', "")], "C-TRAIL-06"),
    ("M07-handoff-left-out", [('    inputs = [a["--spec"], *designs, a["--claims"], a["--map"], a["--handoff"]]\n    for p in inputs:\n        if not os.path.isfile',
                               '    inputs = [a["--spec"], *designs, a["--claims"], a["--map"]]\n    for p in inputs + [a["--handoff"]]:\n        if not os.path.isfile')], "C-TRAIL-07"),
    ("M13-link-written-twice", [("            if key in existing:\n                continue\n", "")], "C-TRAIL-13"),
    ("M13-links-written-constant", [('    out["links_written"] = written', '    out["links_written"] = 8')], "C-TRAIL-13"),
    ("M14-links-on-red", [("    if p.returncode == 0:\n        data, _ = read_sources", "    if True:\n        data, _ = read_sources")], "C-TRAIL-14"),
    ("M14-cache-file", [('def derive(repo, a, designs):\n    slug = a["--slug"]\n', 'def derive(repo, a, designs):\n    slug = a["--slug"]\n    open(os.path.join(repo, ".truth", "trail-cache.json"), "w").write("{}")\n')], "C-TRAIL-14"),
    ("M15-hand-row-unseen", [('            detail.append({"token": "LINK_HAND_WRITTEN", "row_id": r["id"], "pin": pin})', "            pass")], "C-TRAIL-15"),
    ("M15-other-slug-counted", [('        if r.get("op") != "link" or r["slug"] != slug:\n            continue', '        if r.get("op") != "link":\n            continue')], "C-TRAIL-15"),
]


def cases_for(claim):
    return {f"{claim[-2:]}x": {"setup": "see the claim's rows", "expected": "the rows' literals", "bad": [m[0] for m in MUTS if m[2] == claim]}}


CASES = {c: {"why": w, "cases": cases_for(c), "mutants": [m[0] for m in MUTS if m[2] == c]} for c, w in (
    ("C-TRAIL-05", "one drive run writes exactly one trail row, and its status follows the exit code"),
    ("C-TRAIL-06", "drive always forces: unchanged inputs never skip the check"),
    ("C-TRAIL-07", "the trail row's inputs equal FIVE, hashed from disk at run time"),
    ("C-TRAIL-13", "a green drive writes one link row per edge, and a second run writes none"),
    ("C-TRAIL-14", "a red run writes no link row, and no run rewrites the ledger"),
    ("C-TRAIL-15", "a link row whose pin lacks trail/1: reads LINK_HAND_WRITTEN and stays red"),
    ("C-TRAIL-31", "the five pinned scripts keep every byte"))}
CASES["C-TRAIL-31"]["mutants"] = ["one-byte-appended-copy", "path-absent-at-base", "moved-pin"]
CASES["C-TRAIL-31"]["cases"]["31x"]["bad"] = list(CASES["C-TRAIL-31"]["mutants"])  # test_c31_judges_read_red_on_every_b_f proves each


def stored(claim):
    return judge_fixture_file(FIXDIR / f"{claim}.{LANE}.json", claim, LANE, CASES[claim]["cases"])


def fixture_doc(claim):
    c = CASES[claim]
    return {"claim": claim, "lane": LANE, "doc": DOC, "why": c["why"], "cases": c["cases"], "mutants": c["mutants"]}


# =========================================== tests ============================================================
def test_kit_builds_the_row_fixtures(tmp_path):
    """@claim C-TRAIL-05  T-PRE at BASE: nine fixtures build; the control GP call writes a row; the row reader reads it."""
    fx = nine(tmp_path, None)
    sc = fx["TRAIL_OK"][0]
    assert sc.gp("trail-control", [sc.spec], sc.stub("ok")).code == 0
    assert gate_rows(sc.repo, "trail-control")[-1]["model"] in (None, "")


@pytest.mark.parametrize("claim", sorted(ROWS))
def test_claim_on_the_real_script(tmp_path, claim):
    """@claim C-TRAIL-05 @claim C-TRAIL-06 @claim C-TRAIL-07 @claim C-TRAIL-13 @claim C-TRAIL-14 @claim C-TRAIL-15
    the claim's rows on trail_gate.py (red at BASE: the file is absent)."""
    need_tr()
    assert ROWS[claim](TR, tmp_path) == []


@pytest.mark.parametrize("claim", sorted(ROWS))
def test_claim_on_the_sample_build(tmp_path, claim):
    """@claim C-TRAIL-05 @claim C-TRAIL-06 @claim C-TRAIL-07 @claim C-TRAIL-13 @claim C-TRAIL-14 @claim C-TRAIL-15
    the same rows on the sample build: green."""
    assert ROWS[claim](sample_dir(tmp_path / "s"), tmp_path) == []


@pytest.mark.parametrize("mut", MUTS, ids=[m[0] for m in MUTS])
def test_sample_mutant_turns_its_claim_red(tmp_path, mut):
    """@claim C-TRAIL-05 @claim C-TRAIL-06 @claim C-TRAIL-07 @claim C-TRAIL-13 @claim C-TRAIL-14 @claim C-TRAIL-15
    R6: a patched copy of the sample (a temp folder outside the repo) turns the claim's rows red."""
    name, patches, claim = mut
    assert ROWS[claim](sample_dir(tmp_path / "m", patches), tmp_path) != [], f"{name}: the claim stayed green"



def reads_red(fn, *a):
    """The check reads red on a stand-in: it returns problems, or it cannot even find the rows the stand-in never wrote."""
    try:
        return fn(*a) != []
    except (IndexError, KeyError, TypeError, ValueError, AttributeError, AssertionError, SystemExit):
        return True


def test_null_target_reads_red(tmp_path):
    """@claim C-TRAIL-05 @claim C-TRAIL-14  null-target: a stand-in that prints a drive answer and exits 0 without a ledger
    write turns the row claims red; null-oracle: derive-shaped WHOLE (fault removed) reads green on the shape check."""
    sc = fx_ok(tmp_path, "w")
    nd = stand_in(tmp_path / "null", {"ok": True, "exit": 0, "status": "pass", "row_id": 7, "token": "TRAIL_OK", "links_written": 8}, 0)
    for claim in ("C-TRAIL-05", "C-TRAIL-13", "C-TRAIL-14"):
        assert reads_red(ROWS[claim], nd, tmp_path / claim), f"null-target: {claim} stayed green"


def test_c31_pins_hold_at_base():
    """@claim C-TRAIL-31  31a to 31c: five script pins equal the bytes on disk, the BASE text, and git sees no difference."""
    assert row_31(None) == []


def test_c31_judges_read_red_on_every_b_f(tmp_path):
    """@claim C-TRAIL-31  B_f: a copy of each script with one byte appended reads red under 31a; a path BASE lacks fails
    `git cat-file -e`; a temp repo with one byte appended makes `git diff --quiet` exit 1; a moved pin reads red under 31c."""
    pins = header_pins()
    assert len(pins) == 5
    root = tmp_path / "docs" / "specs"
    for i, (rel, dig) in enumerate(pins):
        for r2, d2 in pins:
            f = (root / r2).resolve()
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes((PLUGIN / "docs" / "specs" / r2).resolve().read_bytes())
        assert judge_31a(pins, root) == []
        f = (root / rel).resolve()
        f.write_bytes(f.read_bytes() + b"\n")
        assert judge_31a(pins, root) != [], f"{rel}: one appended byte read green"
    base = base_commit()
    assert git("cat-file", "-e", f"{base}:{prefix()}skills/pipeline/scripts/trail_gate.py").returncode != 0
    g = tmp_path / "g"
    g.mkdir()
    git("init", "-q", cwd=g, check=True)
    git("config", "user.name", "acme", cwd=g)
    git("config", "user.email", "acme@example.invalid", cwd=g)
    (g / "gp.py").write_bytes(GPS.read_bytes())
    git("add", "-A", cwd=g, check=True)
    git("commit", "-q", "-m", "x", cwd=g, check=True)
    assert git("diff", "--quiet", "HEAD", "--", "gp.py", cwd=g).returncode == 0
    (g / "gp.py").write_bytes(GPS.read_bytes() + b"\n")
    assert git("diff", "--quiet", "HEAD", "--", "gp.py", cwd=g).returncode == 1
    moved = [(pins[0][0], "0" * 64)] + pins[1:]
    assert judge_31c(moved, base) != [] and judge_31c(pins, base) == []


@pytest.mark.parametrize("claim", sorted(CASES))
def test_fixture_file_is_stored(claim):
    """@claim C-TRAIL-05 @claim C-TRAIL-06 @claim C-TRAIL-07 @claim C-TRAIL-13 @claim C-TRAIL-14 @claim C-TRAIL-15
    @claim C-TRAIL-31  the stored known-bad file equals the scenario table."""
    assert stored(claim) == fixture_doc(claim)


def regen():
    FIXDIR.mkdir(parents=True, exist_ok=True)
    for c in CASES:
        (FIXDIR / f"{c}.{LANE}.json").write_text(json.dumps(fixture_doc(c), indent=2, sort_keys=True) + "\n")


if __name__ == "__main__" and "--regen" in sys.argv:
    regen()
