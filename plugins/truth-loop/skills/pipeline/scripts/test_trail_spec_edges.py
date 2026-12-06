"""Lane spec-edges of the trail tests: C-TRAIL-10 and C-TRAIL-11 of docs/specs/trail-claims.md (E-TRAIL-03).

  C-TRAIL-10  spec_check.py without --edges gives the base text's bytes (holds at BASE; mutants prove the compare can fail)
  C-TRAIL-11  spec_check.py --edges adds `elements` and `cites` and changes nothing else (red at BASE: the flag exits 2)

Every test names its claim in an @claim tag. The file imports at BASE with no trail_gate.py: nothing loads the new
script at module top. The base text of spec_check.py comes out of git (BASE named in the doc, or its twin with the
pinned plugin tree), checked against the doc's sha256 and newline count first. A missing git or node reads red.
The stored known-bad files (fixtures/known-bad-trail/<claim>.spec-edges.json) equal the scenario tables here.

Run:   PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p xdist.plugin -n auto test_trail_spec_edges.py
Regen: python3 test_trail_spec_edges.py --regen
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

# ===========================================================================================================
# Lane spec-edges: C-TRAIL-10 and C-TRAIL-11 (E-TRAIL-03, design question 1; the flag of spec_check.py)
# ===========================================================================================================
LANE = "spec-edges"
D1, D2 = "docs/design/widget-design.md", "docs/design/widget-extra.md"
SPEC = "docs/specs/widget-spec.md"
EMPTY_SPEC = "docs/specs/empty-spec.md"


def edges_spec():
    """EDGES: R-ACME-01 cites E-01, E-04, E-01 again; R-02 cites E-02 and E-99; R-03 cites none (one fenced line)."""
    def blk(n, cite_line, extra=""):
        return (f"#### R-ACME-{n} · Requirement {n}\n{cite_line}The part {n} works.\n{extra}"
                f"Pass/fail: check part {n}; it works.\n\n")
    s = "# Widget — spec\n\n## Requirements\n\n"
    s += blk("01", "Elements: E-ACME-01, E-ACME-04, E-ACME-01\n")
    s += blk("02", "Elements: E-ACME-02, E-ACME-99\n")
    s += blk("03", "", "```\nsample mentions E-ACME-03\n```\n")
    return s + "## Non-goals\n- Paint.\n\n## Open questions\n- Which color? Default: grey.\n"


def design2():
    return "# Widget extra\n\n## E-ACME-02 · Lid again\nprose\n\n## E-ACME-04 · Latch\nprose\n"


def folder_for(tmp, variant):
    """A fixture folder: cwd of every run; paths in argv are relative to it."""
    f = Path(tmp) / f"fx-{variant}"
    (f / "docs/design").mkdir(parents=True)
    (f / "docs/specs").mkdir(parents=True)
    if variant == "EDGES":
        (f / D1).write_text(design_text(["01", "02", "03"]))
        (f / D2).write_text(design2())
        (f / SPEC).write_text(edges_spec())
    else:
        (f / D1).write_text(design_text(["01", "02"]))
        (f / SPEC).write_text(spec_text([("01", ["01"]), ("02", ["02"])]))
    (f / EMPTY_SPEC).write_text("# Empty\n\n## Non-goals\n- x\n\n## Open questions\n- q? Default: none.\n")
    return f


def sc_run(script, folder, argv):
    return run([script, *argv], cwd=folder)


def pairs(text):
    return json.loads(text, object_pairs_hook=list)


# ---- C-TRAIL-10: argv table (13 rows), each row run on SC and on SC0 ---------------------------------------------
def argv_table():
    g = ["--spec", SPEC, "--design", D1]
    return [
        ("green pair", g, "WHOLE"),
        ("findings EDGES", ["--spec", SPEC, "--design", D1, "--design", D2], "EDGES"),
        ("zero requirements", ["--spec", EMPTY_SPEC, "--design", D1], "WHOLE"),
        ("spec names no file", ["--spec", "docs/specs/none.md", "--design", D1], "WHOLE"),
        ("no args", [], "WHOLE"),
        ("--only x", ["--only", "x"], "WHOLE"),
        ("-h", ["-h"], "WHOLE"),
        ("--spec twice", ["--spec", SPEC, "--spec", SPEC, "--design", D1], "WHOLE"),
        ("second --design", [*g, "--design", D1], "WHOLE"),
        ("--spec= form", ["--spec=" + SPEC, "--design", D1], "WHOLE"),
        ("design names no file", ["--spec", SPEC, "--design", "docs/design/none.md"], "WHOLE"),
        ("plus --edge", [*g, "--edge"], "WHOLE"),
        ("plus --edges-x", [*g, "--edges-x"], "WHOLE"),
    ]


def compare_table(script, base, tmp):
    """10a: stdout, stderr and exit code of `script` equal those of `base` on every row. Returns problems."""
    out = []
    table = argv_table()
    if len(table) != 13:
        out.append(f"T-COUNT: the table holds {len(table)} rows, want 13")
    for name, argv, variant in table:
        folder = folder_for(Path(tmp) / name.replace(" ", "_"), variant)
        a = sc_run(script, folder, argv)
        b = sc_run(base, folder, argv)
        for what, x, y in (("stdout", a.out, b.out), ("stderr", a.err, b.err), ("exit", a.code, b.code)):
            if x != y:
                out.append(f"{name}: {what} differs from the base text's")
    return out


def base_outcomes(base, tmp):
    return {name: sc_run(base, folder_for(Path(tmp) / ("o" + name.replace(" ", "_")), v), argv).code
            for name, argv, v in argv_table()}


# the three mutants of 10c: (name, anchor, replacement), each applied to the BASE text of the script
MUT10 = [
    ("M1-elements-key", '"requirement_ids": ids,', '"requirement_ids": ids, "elements": {},'),
    ("M2-usage-char", 'USAGE = "usage: spec_check.py', 'USAGE = "Usage: spec_check.py'),
    ("M3-edge-taken-for-edges", '        if name not in ("--spec", "--design"):',
     '        if name == "--edge":\n            i += 1\n            continue\n        if name not in ("--spec", "--design"):'),
]


# row 10b mutants: patched copies of SC0 that never exit 2, so the table's own outcomes lose a code (T-PRE reads red)
MUT10B = [
    ("M4-no-exit-2", [('        return 2\n    try:\n        result = run', '        return 1\n    try:\n        result = run'),
                      ('return {"ok": False, "exit": 2, "error": error}', 'return {"ok": False, "exit": 1, "error": error}')]),
]


# ---- C-TRAIL-11: the judge of the flagged answer ---------------------------------------------------------------------
def judge_edges(flag, noflag, elements, cites):
    """flag, noflag: observations {exit, stdout, stderr}. Returns problems (empty = the row holds)."""
    out = []
    if flag["exit"] != noflag["exit"]:
        out.append(f"exit {flag['exit']} differs from the no-flag run's {noflag['exit']}")
    if flag["stderr"] != noflag["stderr"]:
        out.append("stderr differs from the no-flag run's")
    if flag["exit"] not in (0, 1):
        return out
    try:
        fp, np_ = pairs(flag["stdout"]), pairs(noflag["stdout"])
    except ValueError:
        return out + ["stdout is no JSON object"]
    fk = [k for k, _ in fp]
    if "elements" not in fk or "cites" not in fk:
        return out + ["a new key is missing (elements, cites)"]
    rest = [(k, v) for k, v in fp if k not in ("elements", "cites")]
    if rest != np_:
        out.append("dropping the two keys leaves another object than the no-flag one (keys, order or values)")
    fd = dict((k, v) for k, v in fp)
    el = dict(fd["elements"])
    ci = dict(fd["cites"])
    if el != elements:
        out.append(f"elements differ: {el}")
    if ci != cites:
        out.append(f"cites differ: {ci}")
    if [k for k, _ in fd["cites"]] != list(cites):
        out.append("cites keys are not in requirement_ids order")
    return out


def obs_of(r):
    return r.obs()


def with_keys(noflag_stdout, elements, cites):
    """The good flagged answer built from the no-flag answer of the base text: the two keys added at the end."""
    d = json.loads(noflag_stdout)
    d["elements"], d["cites"] = elements, cites
    return json.dumps(d) + "\n"


EL_A = {"E-ACME-01": D1, "E-ACME-02": D1, "E-ACME-03": D1, "E-ACME-04": D2}
CI_A = {"R-ACME-01": ["E-ACME-01", "E-ACME-04"], "R-ACME-02": ["E-ACME-02", "E-ACME-99"], "R-ACME-03": []}
EL_C = {"E-ACME-01": D1, "E-ACME-02": D1}
CI_C = {"R-ACME-01": ["E-ACME-01"], "R-ACME-02": ["E-ACME-02"]}


def sc_pair(folder, extra_flag, designs, spec=SPEC):
    base = ["--spec", spec]
    for d in designs:
        base += ["--design", d]
    return base + (["--edges"] if extra_flag else [])


def usage_first_line(base_script, tmp):
    r = sc_run(base_script, folder_for(tmp, "WHOLE"), [])
    return r.err.decode().split("\n")[0]


# ---- the scenario table (source of the stored fixtures) -----------------------------------------------------------------
def bad_edges_observations():
    """B_f of C-TRAIL-11 as data: each is (case row, label, mutation of the good observation)."""
    return [
        ("11a", "no cites key", lambda d: d.pop("cites")),
        ("11a", "undefined id dropped", lambda d: d["cites"].update({"R-ACME-02": ["E-ACME-02"]})),
        ("11a", "duplicate kept", lambda d: d["cites"].update({"R-ACME-01": ["E-ACME-01", "E-ACME-04", "E-ACME-01"]})),
        ("11f", "fenced line read", lambda d: d["cites"].update({"R-ACME-03": ["E-ACME-03"]})),
        ("11i", "absolute path", lambda d: d["elements"].update({"E-ACME-01": "/abs/" + D1})),
        ("11a", "E-02 mapped to D2", lambda d: d["elements"].update({"E-ACME-02": D2})),
        ("11a", "no key for R-03", lambda d: d["cites"].pop("R-ACME-03")),
        ("11a", "elements empty", lambda d: d.update({"elements": {}})),
    ]


CASES = {
    "C-TRAIL-10": {
        "why": "SC without --edges answers the base text's bytes: stdout, stderr, exit on a 13-row argv table",
        "cases": {
            "10a": {"setup": "13 argv rows run on SC and on SC0 (git show BASE), cwd = fixture folder",
                    "expected": "stdout, stderr and exit equal on every row", "bad": [m[0] for m in MUT10]},
            "10b": {"setup": "SC0's own outcomes", "expected": "exit codes 0, 1 and 2 all occur", "bad": [m[0] for m in MUT10B]},
            "10c": {"setup": "three patched copies of SC0 run through 10a", "expected": "each reads red",
                    "bad": [m[0] for m in MUT10]},
        },
        "mutants": [m[0] for m in MUT10],
    },
    "C-TRAIL-11": {
        "why": "--edges adds elements and cites and changes nothing else; bad forms of the flag exit 2",
        "cases": {
            "11a": {"setup": "EDGES with --design D1 --design D2 --edges", "expected": {"elements": EL_A, "cites": CI_A},
                    "bad": [b[1] for b in bad_edges_observations() if b[0] == "11a"]},
            "11b": {"setup": "designs swapped", "expected": {"E-ACME-02": D2}, "bad": ["E-ACME-02 mapped to D1"]},
            "11c": {"setup": "WHOLE pair", "expected": {"elements": EL_C, "cites": CI_C}, "bad": ["elements empty"]},
            "11d": {"setup": "same exit, stderr, findings as the no-flag run", "expected": "equal", "bad": ["exit differs"]},
            "11e": {"setup": "flag first, middle, last", "expected": "three equal stdouts", "bad": ["stdout differs"]},
            "11f": {"setup": "consistency on EDGES", "expected": "R-03 maps to []; E-99 not in elements; E-03 in no cites",
                    "bad": ["fenced line read"]},
            "11g": {"setup": "zero-requirement spec with --edges", "expected": "no-flag bytes, no new key",
                    "bad": ["elements on exit 2"]},
            "11h": {"setup": "four bad forms", "expected": "exit 2, empty stdout, SC0 usage first line",
                    "bad": ["--edges=1 accepted"]},
            "11i": {"setup": "design passed as ./path", "expected": "token kept byte for byte", "bad": ["absolute path"]},
            "11j": {"setup": "cites key order = requirement_ids", "expected": "spec order", "bad": ["keys sorted"]},
        },
        "mutants": [],
    },
}


def stored(claim):
    return judge_fixture_file(FIXDIR / f"{claim}.{LANE}.json", claim, LANE, CASES[claim]["cases"])


def fixture_doc(claim):
    c = CASES[claim]
    return {"claim": claim, "lane": LANE, "doc": DOC, "why": c["why"], "cases": c["cases"], "mutants": c["mutants"]}


# =========================================== tests ============================================================
def test_kit_builds_edges_fixtures(tmp_path):
    """@claim C-TRAIL-11  The fixtures of this lane exist and hold their preconditions (T-PRE): at BASE too."""
    base = put_base("spec_check.py", tmp_path / "base")
    f = folder_for(tmp_path, "EDGES")
    r = sc_run(base, f, ["--spec", SPEC, "--design", D1, "--design", D2])
    assert r.code == 1
    codes = {x["code"] for x in r.json()["findings"]}
    assert {"no_element_cited", "unknown_element", "uncited_element"} <= codes, codes
    g = folder_for(tmp_path, "WHOLE")
    r = sc_run(base, g, ["--spec", SPEC, "--design", D1])
    assert r.code == 0 and r.json()["findings"] == []


def test_c10_flagless_bytes_equal_the_base_text(tmp_path):
    """@claim C-TRAIL-10  10a: SC and SC0 answer alike on the 13-row table (holds at BASE: identity)."""
    sc0 = put_base("spec_check.py", tmp_path / "base")
    assert compare_table(SCS, sc0, tmp_path / "cmp") == []


def test_c10_table_reaches_every_exit_code(tmp_path):
    """@claim C-TRAIL-10  10b: SC0's own outcomes hold exit 0, 1 and 2 before anything is compared (T-PRE)."""
    sc0 = put_base("spec_check.py", tmp_path / "base")
    assert set(base_outcomes(sc0, tmp_path / "o").values()) == {0, 1, 2}


@pytest.mark.parametrize("name,anchor,repl", MUT10, ids=[m[0] for m in MUT10])
def test_c10_mutant_turns_the_compare_red(tmp_path, name, anchor, repl):
    """@claim C-TRAIL-10  10c: a patched copy of SC0 (in a temp folder outside the repo) turns 10a red."""
    sc0 = put_base("spec_check.py", tmp_path / "base")
    mdir = tmp_path / "mut"
    mdir.mkdir()
    (mdir / "spec_check.py").write_text(mutate(sc0.read_text(), anchor, repl))
    assert compare_table(mdir / "spec_check.py", sc0, tmp_path / "cmp") != [], f"{name}: the compare stayed green"


@pytest.mark.parametrize("name,patches", MUT10B, ids=[m[0] for m in MUT10B])
def test_c10b_reads_red_on_a_base_that_never_exits_2(tmp_path, name, patches):
    """@claim C-TRAIL-10  10b gets its teeth: a patched copy of SC0 that never exits 2 makes the outcome set lose a code."""
    sc0 = put_base("spec_check.py", tmp_path / "base")
    text = sc0.read_text()
    for a, b in patches:
        text = mutate(text, a, b)
    mdir = tmp_path / "mut"
    mdir.mkdir()
    (mdir / "spec_check.py").write_text(text)
    assert set(base_outcomes(mdir / "spec_check.py", tmp_path / "o").values()) != {0, 1, 2}, f"{name}: 10b stayed green"


def test_c10_null_target_reads_red(tmp_path):
    """@claim C-TRAIL-10  null-target: a stand-in that prints one green answer and exits 0 turns 10a red."""
    sc0 = put_base("spec_check.py", tmp_path / "base")
    nd = stand_in(tmp_path / "null", {"ok": True}, 0, "spec_check.py")
    assert compare_table(nd, sc0, tmp_path / "cmp") != []


def test_c10_fixture_file_is_stored_and_runs(tmp_path):
    """@claim C-TRAIL-10  the stored known-bad file equals the scenario; every named mutant has its patch."""
    d = stored("C-TRAIL-10")
    assert d == fixture_doc("C-TRAIL-10")
    assert set(d["mutants"]) == {m[0] for m in MUT10}


# ---- the C-TRAIL-11 rows as functions of the script under test: each returns its problem list --------------------------
SAMPLE_SC = [  # a sample build of the flag, written here from the claim, patched onto SC0 (the green side of the lane)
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
MUT11 = [  # (name, row it must redden, anchor in the sample text, replacement)
    ("S1-last-definer", "11b", "design_paths[rank - 1] for e, (rank, n) in defined.items()}",
     "design_paths[-1] for e, (rank, n) in defined.items()}"),
    ("S2-undefined-dropped", "11a", "{r: list(fl) for r, fl in cited_by_block}",
     "{r: [e for e in fl if e in defined] for r, fl in cited_by_block}"),
    ("S3-cites-sorted", "11j", "{r: list(fl) for r, fl in cited_by_block}", "{r: list(fl) for r, fl in sorted(cited_by_block)}"),
    ("S4-absolute-path", "11i", "design_paths[rank - 1] for e, (rank, n) in defined.items()}",
     "os.path.abspath(design_paths[rank - 1]) for e, (rank, n) in defined.items()}"),
    ("S5-edges-eq-form", "11h", '        if name not in ("--spec", "--design"):',
     '        if name == "--edges":\n            EDGES = True\n            i += 1\n            continue\n        if name not in ("--spec", "--design"):'),
]

# the stored file names the MUT11 mutants beside each row's observed faults (the teeth test reads them back)
for _row, _case in CASES["C-TRAIL-11"]["cases"].items():
    _case["bad"] = _case["bad"] + [m[0] for m in MUT11 if m[1] == _row]
CASES["C-TRAIL-11"]["mutants"] = [m[0] for m in MUT11]


def sample_sc(tmp, patches=()):
    sc0 = put_base("spec_check.py", Path(tmp) / "sc0")
    text = sc0.read_text()
    for _, a, b in SAMPLE_SC:
        text = mutate(text, a, b)
    for a, b in patches:
        text = mutate(text, a, b)
    d = Path(tmp) / ("sample-%s" % sha(text)[:8])
    d.mkdir(parents=True, exist_ok=True)
    (d / "spec_check.py").write_text(text)
    return d / "spec_check.py"


def row_11a(sc, tmp):
    f = folder_for(Path(tmp) / "a", "EDGES")
    flag = sc_run(sc, f, sc_pair(f, True, [D1, D2])).obs()
    if flag["exit"] != 1:
        return [f"--edges: exit {flag['exit']} (stderr {flag['stderr'][:80]!r}), want 1"]
    noflag = sc_run(sc, f, sc_pair(f, False, [D1, D2])).obs()
    return judge_edges(flag, noflag, EL_A, CI_A)


def row_11b(sc, tmp):
    f = folder_for(Path(tmp) / "b", "EDGES")
    flag = sc_run(sc, f, sc_pair(f, True, [D2, D1])).obs()
    if flag["exit"] != 1:
        return [f"--edges: exit {flag['exit']}, want 1"]
    noflag = sc_run(sc, f, sc_pair(f, False, [D2, D1])).obs()
    return judge_edges(flag, noflag, {**EL_A, "E-ACME-02": D2}, CI_A)


def row_11c(sc, tmp):
    f = folder_for(Path(tmp) / "c", "WHOLE")
    flag = sc_run(sc, f, sc_pair(f, True, [D1])).obs()
    if flag["exit"] != 0:
        return [f"--edges: exit {flag['exit']}, want 0"]
    noflag = sc_run(sc, f, sc_pair(f, False, [D1])).obs()
    return judge_edges(flag, noflag, EL_C, CI_C)


def row_11e(sc, tmp):
    f = folder_for(Path(tmp) / "e", "WHOLE")
    argvs = [["--edges", "--spec", SPEC, "--design", D1], ["--spec", SPEC, "--edges", "--design", D1],
             ["--spec", SPEC, "--design", D1, "--edges"]]
    outs = [sc_run(sc, f, a) for a in argvs]
    if any(o.code != 0 for o in outs):
        return [f"exit codes {[o.code for o in outs]}, want 0 each"]
    return [] if len({o.out for o in outs}) == 1 else ["the stdout differs with the flag's position"]


def row_11f(sc, tmp):
    f = folder_for(Path(tmp) / "f", "EDGES")
    flag = sc_run(sc, f, sc_pair(f, True, [D1, D2]))
    if flag.code != 1:
        return [f"--edges: exit {flag.code}, want 1"]
    d = flag.json()
    codes = {x["code"] for x in d["findings"]}
    out = [] if {"no_element_cited", "unknown_element", "uncited_element"} <= codes else ["T-PRE: the finding codes"]
    if d["cites"].get("R-ACME-03") != []:
        out.append("R-ACME-03 does not map to []")
    if "E-ACME-99" in d["elements"] or "E-ACME-99" not in sum(d["cites"].values(), []):
        out.append("E-ACME-99 must sit in cites and outside elements")
    if "E-ACME-03" not in d["elements"] or any("E-ACME-03" in v for v in d["cites"].values()):
        out.append("E-ACME-03 must sit in elements and in no cites list")
    return out


def row_11g(sc, tmp):
    f = folder_for(Path(tmp) / "g", "WHOLE")
    a = sc_run(sc, f, ["--spec", EMPTY_SPEC, "--design", D1, "--edges"])
    b = sc_run(sc, f, ["--spec", EMPTY_SPEC, "--design", D1])
    if b.code != 2:
        return ["T-PRE: the zero-requirement spec exits 2 without the flag"]
    out = [] if (a.code, a.out, a.err) == (b.code, b.out, b.err) else \
        [f"flagged run: exit {a.code}, stderr {a.err[:80]!r}; want the no-flag bytes"]
    return out + (["a new key shows on exit 2"] if b"elements" in a.out or b"cites" in a.out else [])


BAD_FORMS = [["--edges", "--edges"], ["--edges=1"], ["--edges="], ["--edges", "x"]]


def judge_bad_form(obs, first_usage):
    out = []
    if obs["exit"] != 2:
        out.append(f"exit {obs['exit']}, want 2")
    if obs["stdout"] != "":
        out.append("stdout is not empty")
    if obs["stderr"].split("\n")[0] != first_usage:
        out.append("stderr's first line is not SC0's usage line")
    return out


def row_11h(sc, tmp):
    sc0 = put_base("spec_check.py", Path(tmp) / "base")
    first = usage_first_line(sc0, Path(tmp) / "u")
    f = folder_for(Path(tmp) / "h", "WHOLE")
    out = []
    for form in BAD_FORMS:
        o = sc_run(sc, f, ["--spec", SPEC, "--design", D1, *form]).obs()
        out += [f"{form}: {p}" for p in judge_bad_form(o, first)]
    return out


def row_11i(sc, tmp):
    f = folder_for(Path(tmp) / "i", "WHOLE")
    tok = "./" + D1
    r = sc_run(sc, f, ["--spec", SPEC, "--design", tok, "--edges"])
    if r.code != 0:
        return [f"--edges: exit {r.code}, want 0"]
    return [] if set(r.json()["elements"].values()) == {tok} else ["the path was rewritten"]


def row_11j(sc, tmp):
    f = folder_for(Path(tmp) / "j", "EDGES")
    r = sc_run(sc, f, sc_pair(f, True, [D1, D2]))
    if r.code != 1:
        return [f"--edges: exit {r.code}, want 1"]
    out = [] if list(r.json()["cites"]) == r.json()["requirement_ids"] else ["cites keys are not in spec order"]
    (f / SPEC).write_text(spec_text([("02", ["02"]), ("01", ["01"])]))
    (f / D1).write_text(design_text(["01", "02"]))
    r = sc_run(sc, f, sc_pair(f, True, [D1]))
    if r.code != 0:
        return out + [f"reordered spec: exit {r.code}"]
    return out + ([] if list(r.json()["cites"]) == ["R-ACME-02", "R-ACME-01"] else ["reordered spec: key order"])


ROWS11 = {"11a": row_11a, "11b": row_11b, "11c": row_11c, "11e": row_11e, "11f": row_11f, "11g": row_11g,
          "11h": row_11h, "11i": row_11i, "11j": row_11j}


@pytest.mark.parametrize("row", sorted(ROWS11))
def test_c11_row_on_the_real_script(tmp_path, row):
    """@claim C-TRAIL-11  one row of the claim on spec_check.py itself (red at BASE: the flag is refused, exit 2;
    row 11h holds at BASE by refusal alone and carries the sample mutant S5 and the judge test as its proof)."""
    assert ROWS11[row](SCS, tmp_path) == []


@pytest.mark.parametrize("row", sorted(ROWS11))
def test_c11_row_on_the_sample_build(tmp_path, row):
    """@claim C-TRAIL-11  the row on a sample build of the flag (SC0 plus SAMPLE_SC): green, so no row asks the impossible."""
    assert ROWS11[row](sample_sc(tmp_path), tmp_path) == []


@pytest.mark.parametrize("name,row,a,b", MUT11, ids=[m[0] for m in MUT11])
def test_c11_sample_mutant_turns_its_row_red(tmp_path, name, row, a, b):
    """@claim C-TRAIL-11  R6: a patched copy of the sample (temp folder outside the repo) turns its row red."""
    sc = sample_sc(tmp_path, [(a, b)])
    assert ROWS11[row](sc, tmp_path) != [], f"{name}: {row} stayed green"


def test_c11_null_target_reads_red_and_null_oracle_green(tmp_path):
    """@claim C-TRAIL-11  null-target: a stand-in printing WHOLE's green answer with exit 0 turns every fault row red."""
    sc0 = put_base("spec_check.py", tmp_path / "b0")
    f = folder_for(tmp_path / "pre", "WHOLE")
    n = sc_run(sc0, f, sc_pair(f, False, [D1]))
    nd = stand_in(tmp_path / "null", json.loads(with_keys(n.text, EL_C, CI_C)), 0, "spec_check.py")
    for row in ("11a", "11b", "11f", "11g", "11h", "11j"):  # 11e: a constant stand-in is position-blind by nature
        assert ROWS11[row](nd, tmp_path / row) != [], f"null-target: {row} stayed green"
    # null-oracle: the same rows with the fault removed read green on the sample build (test above) and the judge
    # reads green on B_o (test_c11_judge_reads_green_on_b_o_and_red_on_every_b_f)


def good_obs_for(tmp, which):
    """A known-good flagged observation, built from the no-flag run of SC0 plus the two literal keys (B_o)."""
    sc0 = put_base("spec_check.py", Path(tmp) / "base")
    if which == "EDGES":
        f = folder_for(Path(tmp) / "g1", "EDGES")
        n = sc_run(sc0, f, sc_pair(f, False, [D1, D2]))
        return {"exit": n.code, "stdout": with_keys(n.text, EL_A, CI_A), "stderr": n.obs()["stderr"]}, n.obs()
    f = folder_for(Path(tmp) / "g2", "WHOLE")
    n = sc_run(sc0, f, sc_pair(f, False, [D1]))
    return {"exit": n.code, "stdout": with_keys(n.text, EL_C, CI_C), "stderr": n.obs()["stderr"]}, n.obs()


def test_c11_judge_reads_green_on_b_o_and_red_on_every_b_f(tmp_path):
    """@claim C-TRAIL-11  the judge: B_o reads green, each B_f observation reads red (R6; holds at BASE)."""
    good, noflag = good_obs_for(tmp_path, "EDGES")
    assert judge_edges(good, noflag, EL_A, CI_A) == []
    bads = [b for b in bad_edges_observations() if b[0] in ("11a", "11f", "11i")]
    assert len(bads) == 8
    for row, label, fn in bads:
        d = json.loads(good["stdout"])
        fn(d)
        bad = dict(good, stdout=json.dumps(d) + "\n")
        assert judge_edges(bad, noflag, EL_A, CI_A) != [], f"{label}: the judge stayed green"
    g2, n2 = good_obs_for(tmp_path, "WHOLE")
    assert judge_edges(g2, n2, EL_C, CI_C) == []
    d = json.loads(g2["stdout"])
    d["elements"] = {}
    assert judge_edges(dict(g2, stdout=json.dumps(d) + "\n"), n2, EL_C, CI_C) != []
    assert judge_edges(dict(good, exit=0), noflag, EL_A, CI_A) != [], "exit 0 where the no-flag run exits 1"
    assert judge_edges(dict(good, stderr="warn\n"), noflag, EL_A, CI_A) != []


def test_c11_fixture_file_is_stored(tmp_path):
    """@claim C-TRAIL-11  the stored known-bad file equals the scenario table."""
    assert stored("C-TRAIL-11") == fixture_doc("C-TRAIL-11")


def regen():
    FIXDIR.mkdir(parents=True, exist_ok=True)
    for c in CASES:
        (FIXDIR / f"{c}.{LANE}.json").write_text(json.dumps(fixture_doc(c), indent=2, sort_keys=True) + "\n")


if __name__ == "__main__" and "--regen" in sys.argv:
    regen()
