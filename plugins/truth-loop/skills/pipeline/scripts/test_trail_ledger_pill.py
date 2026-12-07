"""Lane ledger-pill of the trail tests: C-TRAIL-28, C-TRAIL-29 and C-TRAIL-30 of docs/specs/trail-claims.md (E-TRAIL-08).

  C-TRAIL-28  without --with-trail ledger.py answers as the base text does (holds at BASE; seven mutants prove it)
  C-TRAIL-29  pills --with-trail adds one honest word per element, traced, broken or unknown (red at BASE: flag refused)
  C-TRAIL-30  no call, flag, variable or file sets a pill word (holds at BASE; four mutants prove it)

Every test names its claim in an @claim tag. The base text of ledger.py (LG0) comes out of git, checked against the
doc's sha256 and newline count. A sample build of the flag (SAMPLE_LG, written here from claim 29) is patched onto LG0 in
a temp folder outside the repo: every row reads green there, and each mutant of the sample turns its rows red.
Rows that need a trail row built by `drive` run through a stub row on the sample and through trail_gate.py on the real
script (red at BASE: the file is absent).

Run:   PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p xdist.plugin -n auto test_trail_ledger_pill.py
Regen: python3 test_trail_ledger_pill.py --regen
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

# ===========================================================================================================
# Lane ledger-pill: C-TRAIL-28, C-TRAIL-29, C-TRAIL-30 (E-TRAIL-08; the trail pill of ledger.py)
# ===========================================================================================================
LANE = "ledger-pill"
ZEROS = "0" * 64
WORDS9 = ["TRAIL_OK", "UPSTREAM_NOT_GREEN", "EDGE_SOURCE_UNREADABLE", "PIN_MALFORMED", "PIN_UPSTREAM_MISSING", "PIN_STALE",
          "LINK_HAND_WRITTEN", "ORPHAN", "TRAIL_EMPTY"]

# ---- a sample build of `pills --with-trail`, written from claim 29 and patched onto LG0 (the green side) ------------
TRAIL_WORD = '''    def trail_word(self, slug, element):
        import re as _re
        row = self.db.execute("SELECT * FROM gate WHERE slug=? AND stage='trail' ORDER BY id DESC LIMIT 1", (slug,)).fetchone()
        if row is None:
            return "unknown"
        try:
            ins = json.loads(row["inputs"])
            if not (isinstance(ins, list) and ins and all(isinstance(i, dict) and isinstance(i.get("path"), str) and isinstance(i.get("sha256"), str) and _re.fullmatch(r"[0-9a-f]{64}", i["sha256"]) for i in ins)):
                return "unknown"
            root = os.path.realpath(self.repo)
            for i in ins:  # HASHCMP
                full = os.path.realpath(os.path.join(self.repo, i["path"]))
                if not full.startswith(root + os.sep) or not os.path.isfile(full) or sha256_file(full) != i["sha256"]:
                    return "unknown"
            rep = json.loads(row["report"])  # WHOLEPARSE
            if not isinstance(rep, dict) or rep.get("schema") != "truth-trail-report/1" or rep.get("token") not in %r:
                return "unknown"
            if row["status"] not in ("pass", "fail") or (row["status"] == "pass") != (rep["token"] == "TRAIL_OK"):  # AGREE
                return "unknown"
            el = rep.get("elements")
            if not isinstance(el, dict) or not all(v in ("traced", "broken") for v in el.values()):
                return "unknown"
            return el[element] if element in el else "unknown"
        except Exception:
            return "unknown"

''' % (WORDS9,)

SAMPLE_LG = [
    ("method", "    def orphans(self, slug=None):", TRAIL_WORD + "    def orphans(self, slug=None):"),
    ("flag", 'p = sub.add_parser("pills"); p.add_argument("--element")',
     'p = sub.add_parser("pills"); p.add_argument("--element"); p.add_argument("--with-trail", action="store_true", dest="with_trail")'),
    ("branch", '        elif n.cmd == "pills": out = {"pills": L.pills(n.slug, n.element)}',
     '        elif n.cmd == "pills":\n            out = {"pills": L.pills(n.slug, n.element)}\n            if n.with_trail:\n'
     '                for pl in out["pills"]:\n                    pl["trail"] = L.trail_word(pl["slug"], pl["element"])'),
]

# mutants: (name, patches on the sample text, claim, the rows it must redden)
MUTS = [
    ("M28-1-trail-key-without-flag", [('"owner": so["owner"] if so else None})', '"owner": so["owner"] if so else None, "trail": "unknown"})')], "C-TRAIL-28", ["28c", "28d"]),
    ("M28-2-pill-order-reversed", [('out = {"pills": L.pills(n.slug, n.element)}', 'out = {"pills": L.pills(n.slug, n.element)[::-1]}')], "C-TRAIL-28", ["28c"]),
    ("M28-3-link-refuses-pins", [("    def link(self, slug, frm, to, pin=None):", '    def link(self, slug, frm, to, pin=None):\n        if pin is not None and not pin.startswith("trail/1:"):\n            raise ValueError("pin")')], "C-TRAIL-28", ["28a"]),
    ("M28-4-orphans-exits-on-unknown", [('if n.cmd == "orphans" and out.get("status") == "findings": return 1', 'if n.cmd == "orphans" and out.get("status") in ("findings", "unknown"): return 1')], "C-TRAIL-28", ["28a"]),
    ("M28-5-pills-writes-cache", [('out = {"pills": L.pills(n.slug, n.element)}', 'out = {"pills": L.pills(n.slug, n.element)}\n            open(os.path.join(L.dir, "pills-cache.json"), "w").write("{}")')], "C-TRAIL-28", ["28c"]),
    ("M28-6-gate-stamps-a-key", [('rec = {"op": op, "id": cur.lastrowid, **row}', 'rec = {"op": op, "id": cur.lastrowid, **row, **({"x": 1} if op == "gate" else {})}')], "C-TRAIL-28", ["28a"]),
    ("M28-7-unknown-flags-dropped", [("n = a.parse_args(argv)", "n, _x = a.parse_known_args(argv)")], "C-TRAIL-28", ["28e"]),
    ("M29-1-word-from-link-table", [('        if row is None:\n            return "unknown"', '        if row is None:\n            return "traced"')], "C-TRAIL-29", ["29d"]),
    ("M29-2-no-hash-compare", [(' or sha256_file(full) != i["sha256"]:', ":")], "C-TRAIL-29", ["29b"]),
    ("M29-3-first-input-only", [("for i in ins:  # HASHCMP", "for i in ins[:1]:  # HASHCMP")], "C-TRAIL-29", ["29b"]),
    ("M29-4-missing-input-skipped", [('or not os.path.isfile(full) or sha256_file(full) != i["sha256"]:', 'or (os.path.isfile(full) and sha256_file(full) != i["sha256"]):')], "C-TRAIL-29", ["29b"]),
    ("M29-5-latest-pass-row", [("stage='trail' ORDER BY id DESC", "stage='trail' AND status='pass' ORDER BY id DESC")], "C-TRAIL-29", ["29c"]),
    ("M29-6-word-from-status", [('            return el[element] if element in el else "unknown"', '            return "traced" if row["status"] == "pass" else "broken"')], "C-TRAIL-29", ["29c"]),
    ("M29-7-first-json-object", [('rep = json.loads(row["report"])  # WHOLEPARSE', 'rep, _end = json.JSONDecoder().raw_decode(row["report"])')], "C-TRAIL-29", ["29g"]),
    ("M29-8-no-schema-compare", [(' or rep.get("schema") != "truth-trail-report/1"', "")], "C-TRAIL-29", ["29g"]),
    ("M29-9-no-status-token-compare", [('if row["status"] not in ("pass", "fail") or (row["status"] == "pass") != (rep["token"] == "TRAIL_OK"):  # AGREE', 'if row["status"] not in ("pass", "fail"):  # AGREE')], "C-TRAIL-29", ["29g"]),
    ("M29-10-absent-id-traced", [('return el[element] if element in el else "unknown"', 'return el[element] if element in el else "traced"')], "C-TRAIL-29", ["29h", "29e"]),
    ("M29-11-no-slug-lookup", [("WHERE slug=? AND stage='trail' ORDER BY id DESC LIMIT 1\", (slug,))", "WHERE stage='trail' ORDER BY id DESC LIMIT 1\")")], "C-TRAIL-29", ["29i"]),
    ("M29-12-cache-file", [("        import re as _re\n", '        import re as _re\n        open(os.path.join(self.dir, "trail-cache.json"), "w").write("{}")\n')], "C-TRAIL-29", ["29a"]),
    ("M29-13-env-override", [('        if row is None:\n            return "unknown"', '        if os.environ.get("TRAIL_PILL"):\n            return os.environ["TRAIL_PILL"]\n        if row is None:\n            return "unknown"')], "C-TRAIL-29", ["29k"]),
    ("M29-14-exit-1-on-broken", [('    if n.cmd == "orphans" and out.get("status") == "findings": return 1', '    if n.cmd == "pills" and any(p_.get("trail") == "broken" for p_ in out["pills"]): return 1\n    if n.cmd == "orphans" and out.get("status") == "findings": return 1')], "C-TRAIL-29", ["29c"]),
    ("M29-15-fail-row-all-broken", [('            el = rep.get("elements")', '            if row["status"] == "fail":\n                return "broken"\n            el = rep.get("elements")')], "C-TRAIL-29", ["29c", "29e"]),
    ("M29-16-flag-says-unknown", [('            return el[element] if element in el else "unknown"', '            return "unknown"')], "C-TRAIL-29", ["29a"]),
    ("M29-17-first-trail-row", [("stage='trail' ORDER BY id DESC LIMIT 1\", (slug,))", "stage='trail' ORDER BY id ASC LIMIT 1\", (slug,))")], "C-TRAIL-29", ["29c"]),
    ("M29-18-failing-row-sticks", [("stage='trail' ORDER BY id DESC", "stage='trail' ORDER BY (status='fail') DESC, id DESC")], "C-TRAIL-29", ["29f"]),
    ("M30-1-set-trail-flag", [("if n.with_trail:", "if n.with_trail or n.set_trail:"), ('pl["trail"] = L.trail_word(pl["slug"], pl["element"])', 'pl["trail"] = n.set_trail or L.trail_word(pl["slug"], pl["element"])'), ('p.add_argument("--with-trail", action="store_true", dest="with_trail")', 'p.add_argument("--with-trail", action="store_true", dest="with_trail"); p.add_argument("--set-trail")')], "C-TRAIL-30", ["30a"]),
    ("M30-2-flag-takes-a-value", [('action="store_true", dest="with_trail")', 'nargs="?", const=True, dest="with_trail")')], "C-TRAIL-30", ["30a"]),
    ("M30-3-set-trail-verb", [('    sub.add_parser("orphans")', '    sub.add_parser("orphans")\n    p = sub.add_parser("set-trail"); p.add_argument("el"); p.add_argument("word")'), ('        elif n.cmd == "orphans": out = L.orphans(n.slug)', '        elif n.cmd == "set-trail": out = L.link(n.slug, "element:" + n.el, "requirement:" + n.word)\n        elif n.cmd == "orphans": out = L.orphans(n.slug)')], "C-TRAIL-30", ["30a"]),
    ("M30-4-unknown-flags-dropped", [("n = a.parse_args(argv)", "n, _x = a.parse_known_args(argv)")], "C-TRAIL-30", ["30a", "30b"]),
]


def build_lg(tmp, patches=(), sample=True):
    lg0 = put_base("ledger.py", Path(tmp) / "lg0").read_text()
    text = lg0
    if sample:
        for _, a, b in SAMPLE_LG:
            text = mutate(text, a, b)
    for a, b in patches:
        text = mutate(text, a, b)
    d = Path(tmp) / ("lg-%s" % sha(text)[:8])
    d.mkdir(parents=True, exist_ok=True)
    (d / "ledger.py").write_text(text)
    (d / "ledger.py").chmod(0o644)
    return d / "ledger.py"


# ---- fixtures: P0, P1 (stub-driven or TR-driven), stub rows ----------------------------------------------------------
def five(sc):
    return [sc.spec, *sc.designs, sc.claims, sc.map, sc.handoff]


def rw(H):
    return whole_report(H)


def p0(tmp, lg0, name="p0"):
    sc = Scratch(Path(tmp) / name).green7()
    for n in ("01", "02"):
        r = run([lg0, "--repo", sc.repo, "--slug", "widget", "link", "--from", f"element:E-ACME-{n}", "--to",
                 f"requirement:R-ACME-{n}", "--pin", "trail/1:" + ZEROS])
        assert r.code == 0, r.err
    return sc


def stub_row(sc, text, code, expect_status=None):
    """A trail row written through GP with --stage trail --force, the FIVE as inputs, a stub checker (claims 27 header)."""
    n_before = len(gate_rows(sc.repo, "trail"))
    ck = sc.raw_stub("trail-stub-%d.py" % n_before, text, code)
    r = sc.gp("trail", five(sc), ck)
    a = r.json()
    rows_ = gate_rows(sc.repo, "trail")
    assert len(rows_) == n_before + 1 and rows_[-1]["status"] == ("pass" if code == 0 else "fail"), "stub row did not land"
    assert a["exit"] == (0 if code == 0 else 1)
    return rows_[-1]


def txt(obj):
    return json.dumps(obj) + "\n"


def p1(tmp, lg0, driver, name="p1"):
    """WHOLE after GREEN7 and one green trail row: by `drive` (driver 'drive') or by a stub row of RW (driver 'stub')."""
    sc = p0(tmp, lg0, name)
    if driver == "drive":
        need_tr()
        r = sc.trail("drive")
        assert r.code == 0, f"the green drive exits {r.code}: {r.text[:200]}"
    else:
        stub_row(sc, txt(rw(sc.H)), 0)
    return sc


def pill_call(lg, sc, *extra, slug=None, env=None):
    """One pill call; returns (R, parsed pills or None, problems): the ledger bytes stay equal around it (29j)."""
    before = ledger_bytes(sc.repo)
    r = run([lg, "--repo", sc.repo, "--slug", slug or sc.slug, "pills", *extra], env=env)
    probs = [] if ledger_bytes(sc.repo) == before else ["the ledger bytes moved around a pill call"]
    try:
        return r, r.json()["pills"], probs
    except (ValueError, KeyError):
        return r, None, probs + [f"stdout is no pill object (exit {r.code}): {r.out[:100]!r} {r.err[:100]!r}"]


def words(lg, sc, *extra, slug=None, env=None):
    r, pl, probs = pill_call(lg, sc, "--with-trail", *extra, slug=slug, env=env)
    if r.code != 0:
        probs.append(f"exit {r.code}, want 0: {r.err[:100]!r}")
    return ({p["element"] + "@" + p["slug"]: p.get("trail") for p in pl} if pl is not None else None), probs, pl


def want(got, exp):
    return [] if got == exp else [f"got {got}, want {exp}"]


# ---- the compare of C-TRAIL-28: twins, masked write times ---------------------------------------------------------------
def mask(o):
    if isinstance(o, dict):
        return {k: mask(v) for k, v in o.items() if k != "at"}
    if isinstance(o, list):
        return [mask(v) for v in o]
    return o


def twin(sc, n):
    d = Path(sc.repo).parent / f"twin-{n}-{len(os.listdir(Path(sc.repo).parent))}"
    shutil.copytree(sc.repo, d, symlinks=True)
    return str(d)


def outcome(script, repo, argv_tail, masked=True):
    r = run([script, "--repo", repo, "--slug", "widget", *argv_tail])
    norm = lambda b: b.decode("utf-8", "replace").replace(repo, "@REPO@")
    out = norm(r.out)
    if masked:
        try:
            out = json.dumps(mask(json.loads(out)), sort_keys=True)
        except ValueError:
            pass
    return {"exit": r.code, "stdout": out, "stderr": norm(r.err),
            "rows": json.dumps(mask(rows(repo)), sort_keys=True), "files": sorted(os.listdir(Path(repo) / ".truth"))}


def verbs_of(lg0, repo):
    r = run([lg0, "--repo", repo, "--help"])
    m = re.search(r"\{([a-z,]+)\}", r.text)
    return m.group(1).split(",") if m else []


def verb_argv():
    S = "docs/specs/widget-spec.md"
    return {
        "init": ["init"],
        "artifact": ["artifact", "--kind", "spec", "--path", S],
        "gate": ["gate", "--stage", "s9", "--checker", "c", "--status", "pass", "--input", S],
        "resume": ["resume", "--stage", "spec", "--input", S],
        "link": ["link", "--from", "element:E-ACME-05", "--to", "requirement:R-ACME-05", "--pin", "deadbeef"],
        "item": ["item", "--gate", "1", "--text", "t"],
        "signoff": ["signoff", "--element", "E-ACME-01", "--owner", "o", "--decision", "D1", "--verdict", "yes"],
        "pills": ["pills"], "orphans": ["orphans"], "rebuild": ["rebuild"], "log": ["log"],
    }


def row_28a(lg, lg0, tmp, drv=None):
    sc = sc_p0 = p0(tmp, lg0)
    table = verb_argv()
    probs = []
    listed = verbs_of(lg0, sc.repo)
    if sorted(listed) != sorted(table) or len(table) != 11:
        probs.append(f"T-COUNT: the verb list {listed} and the table {sorted(table)} differ (want 11)")
    nolinks = Scratch(Path(tmp) / "nolinks").green7()  # LG0 exits 1 on `orphans` over P0's two links: that verb runs here
    for verb, acc in table.items():
        sc = nolinks if verb == "orphans" else sc_p0
        for label, argv in (("accepted", acc), ("refused", [*acc, "--zz"])):
            base = outcome(lg0, twin(sc, "b"), argv)
            if (base["exit"] == 0) != (label == "accepted") or (label == "refused" and base["exit"] != 2):
                probs.append(f"T-PRE {verb} {label}: the base text exits {base['exit']}")
            got = outcome(lg, twin(sc, "g"), argv)
            for k in ("exit", "stdout", "rows", "files") + (("stderr",) if verb != "pills" else ()):
                if got[k] != base[k]:
                    probs.append(f"{verb} {label}: {k} differs from the base text's")
    return probs


def row_28b(lg, lg0, tmp, drv=None):
    sc = p0(tmp, lg0)
    probs = []
    for verb in ("gate", "link", "item", "signoff", "artifact"):
        a, b = verb_argv()[verb], verb_argv()[verb]
        x, y = outcome(lg0, twin(sc, "x"), a), outcome(lg0, twin(sc, "y"), b)
        if x != y:
            probs.append(f"T-PRE {verb}: two base runs differ under the mask")
    # the mask's own observations: write time only vs one more key
    if mask({"at": "1", "id": 1}) != mask({"at": "2", "id": 1}) or mask({"id": 1}) == mask({"id": 2}):
        probs.append("the mask reads wrong")
    return probs


def row_28c(lg, lg0, tmp, drv=None):
    sc = p0(tmp, lg0)
    probs = []
    before = ledger_bytes(sc.repo)
    for tail in (["pills"], ["pills", "--element", "E-ACME-01"]):
        a = outcome(lg, twin(sc, "g"), tail, masked=False)
        b = outcome(lg0, twin(sc, "b"), tail, masked=False)
        if (a["exit"], a["stdout"], a["files"]) != (b["exit"], b["stdout"], b["files"]):
            probs.append(f"{tail}: stdout, exit or the .truth/ name list differs from the base text's")
    r, pl, p2 = pill_call(lg, sc)
    probs += p2
    if pl is None or len(pl) != 2 or any(set(p) != {"element", "slug", "verified", "validated", "owner"} for p in pl):
        probs.append("a flagless pill list does not hold two pills of exactly five keys")
    if ledger_bytes(sc.repo) != before:
        probs.append("the ledger bytes moved")
    return probs


def row_28d(lg, lg0, tmp, drv=None):
    sc = p0(tmp, lg0)
    stub_row(sc, txt(rw(sc.H)), 0)
    a = outcome(lg, twin(sc, "g"), ["pills"], masked=False)
    b = outcome(lg0, twin(sc, "b"), ["pills"], masked=False)
    probs = [] if (a["exit"], a["stdout"]) == (b["exit"], b["stdout"]) else ["pills differs from the base text's with a trail row present"]
    r, pl, p2 = pill_call(lg, sc)
    if pl is None or any("trail" in p for p in pl):
        probs.append("a pill holds a key `trail` without the flag")
    return probs + p2


def row_28e(lg, lg0, tmp, drv=None):
    sc = p0(tmp, lg0)
    probs = []
    argvs = [["pills", "--zz"], ["pills", "--element"], ["pills", "extra"]]
    if len(argvs) != 3:
        probs.append("T-COUNT 3")
    for argv in argvs:
        a = outcome(lg, twin(sc, "g"), argv, masked=False)
        b = outcome(lg0, twin(sc, "b"), argv, masked=False)
        if b["exit"] != 2 or b["stdout"] != "":
            probs.append(f"T-PRE {argv}: the base text answers exit {b['exit']}")
        if (a["exit"], a["stdout"], a["rows"]) != (b["exit"], b["stdout"], b["rows"]):
            probs.append(f"{argv}: exit, stdout or ledger differs from the base text's")
    return probs


# ---- C-TRAIL-29 rows --------------------------------------------------------------------------------------------------------
TR2 = {"E-ACME-01@widget": "traced", "E-ACME-02@widget": "traced"}


def row_29a(lg, lg0, tmp, drv):
    sc = p1(tmp, lg0, drv)
    r, pl, probs = pill_call(lg, sc, "--with-trail")
    if r.code != 0 or pl is None:
        return probs + [f"the pill call exits {r.code}: {r.err[:100]!r}"]
    out = []
    if [p["element"] for p in pl] != ["E-ACME-01", "E-ACME-02"] or any(len(p) != 6 or p.get("trail") != "traced" for p in pl):
        out.append(f"want two pills with six keys, trail traced; got {pl}")
    base = json.loads(run([lg0, "--repo", twin(sc, "t"), "--slug", "widget", "pills"]).out)["pills"]
    if [{k: v for k, v in p.items() if k != "trail"} for p in pl] != base:
        out.append("dropping trail does not equal the base pills")
    flagless = run([lg, "--repo", twin(sc, "f"), "--slug", "widget", "pills"]).out
    if flagless != run([lg0, "--repo", twin(sc, "f0"), "--slug", "widget", "pills"]).out:
        out.append("the flagless call differs from the base text's bytes")
    return probs + out


def row_29b(lg, lg0, tmp, drv):
    sc = p1(tmp, lg0, drv)
    files = five(sc)
    out = []
    if len(files) != 5:
        out.append("T-COUNT 5")
    for f in files:
        old = sc.read(f)
        sc.append(f, "\n")
        w, pr, _ = words(lg, sc)
        out += pr + want(w, {k: "unknown" for k in TR2}) if w is not None else pr
        sc.write(f, old)
        w, pr, _ = words(lg, sc)
        out += pr + want(w, TR2) if w is not None else pr
    sc.p(sc.handoff).unlink()
    w, pr, _ = words(lg, sc)
    out += pr + (want(w, {k: "unknown" for k in TR2}) if w is not None else [])
    return out


def orphan_21a_report(sc):
    return rep("ORPHAN", [orph("claim", "C-ACME-02", "down", "test"), orph("test", "tests/test_widget_b.py", "up", "claim")], 9, 7,
               {"E-ACME-01": "traced", "E-ACME-02": "broken"}, sc.H)


def fault_21a(sc):
    m = sc.map_obj()
    m["claims"]["C-ACME-02"]["tests"] = []
    sc.set_json(sc.map, m)


def drive_or_stub(sc, drv, report_obj, code):
    if drv == "drive":
        need_tr()
        r = sc.trail("drive")
        assert r.code == code, f"drive exit {r.code}: {r.text[:200]}"
    else:
        stub_row(sc, txt(report_obj), code)


def row_29c(lg, lg0, tmp, drv):
    sc = p1(tmp, lg0, drv)
    fault_21a(sc)
    w, pr, _ = words(lg, sc)
    out = pr + (want(w, {k: "unknown" for k in TR2}) if w is not None else [])
    sc.green7()
    drive_or_stub(sc, drv, orphan_21a_report(sc), 1)
    w, pr, _ = words(lg, sc)
    return out + pr + (want(w, {"E-ACME-01@widget": "traced", "E-ACME-02@widget": "broken"}) if w is not None else [])


def row_29d(lg, lg0, tmp, drv=None):
    sc = p0(tmp, lg0)
    w, pr, _ = words(lg, sc)
    out = pr + (want(w, {k: "unknown" for k in TR2}) if w is not None else [])
    fresh = Scratch(Path(tmp) / "fresh")
    a = outcome(lg, twin(fresh, "g"), ["pills", "--with-trail"], masked=False)
    b = outcome(lg0, twin(fresh, "b"), ["pills"], masked=False)
    return out + ([] if (a["exit"], a["stdout"]) == (b["exit"], b["stdout"]) else ["a fresh ledger prints other pills with the flag"])


def row_29e(lg, lg0, tmp, drv):
    out = []
    sc = p1(tmp, lg0, drv, "e1")
    sc.append(sc.claims, "\n")
    drive_or_stub(sc, drv, rep("UPSTREAM_NOT_GREEN", [{"token": "UPSTREAM_NOT_GREEN", "stage": "claim", "reason": "input_moved"}], 0, 0, {}, None), 1)
    w, pr, _ = words(lg, sc)
    out += pr + (want(w, {k: "unknown" for k in TR2}) if w is not None else [])
    sc2 = p1(tmp, lg0, drv, "e2")
    sc2.write(sc2.design, "# Widget design\n\nProse only; no element header.\n")
    sc2.green7()
    drive_or_stub(sc2, drv, rep("TRAIL_EMPTY", [{"token": "TRAIL_EMPTY"}], 0, 0, {}, sc2.H), 1)
    w, pr, _ = words(lg, sc2)
    return out + pr + (want(w, {k: "unknown" for k in TR2}) if w is not None else [])


def row_29f(lg, lg0, tmp, drv):
    sc = p1(tmp, lg0, drv)
    good_map = sc.read(sc.map)
    fault_21a(sc)
    sc.green7()
    drive_or_stub(sc, drv, orphan_21a_report(sc), 1)
    sc.write(sc.map, good_map)
    sc.green7()
    drive_or_stub(sc, drv, rw(sc.H), 0)
    w, pr, _ = words(lg, sc)
    return pr + (want(w, TR2) if w is not None else [])


def row_29g(lg, lg0, tmp, drv=None):
    out = []
    probe = Scratch(Path(tmp) / "probe").green7()
    H = probe.H
    big = rw(H)
    big["elements"].update({f"E-ACME-{100 + i}": "traced" for i in range(6000)})
    big_text = txt(big)
    assert len(big_text) > 65536
    orph_rep = orphan_21a_report(probe)
    rows_ = [
        ("control", txt(rw(H)), 0, "traced"),
        ("stderr block", txt(rw(H)) + "warning: slow git\n", 0, "unknown"),
        ("cut text", big_text, 0, "unknown"),
        ("array", "[]\n", 0, "unknown"),
        ("schema 2", txt({**rw(H), "schema": "truth-trail-report/2"}), 0, "unknown"),
        ("exit 1", txt(rw(H)), 1, "unknown"),
        ("orphan report exit 0", txt(orph_rep), 0, "unknown"),
        ("bad element word", txt({**rw(H), "elements": {"E-ACME-01": "green", "E-ACME-02": "traced"}}), 0, "unknown"),
    ]
    if len(rows_) != 8:
        out.append("T-COUNT 8")
    for i, (name, text, code, word) in enumerate(rows_):
        sc = p0(tmp, lg0, f"g{i}")
        stub_row(sc, text, code)
        w, pr, _ = words(lg, sc)
        exp = {"E-ACME-01@widget": word if name == "control" else "unknown", "E-ACME-02@widget": "traced" if name == "control" else "unknown"}
        out += [f"{name}: {p}" for p in pr] + ([f"{name}: {m}" for m in want(w, exp)] if w is not None else [])
    return out


def row_29h(lg, lg0, tmp, drv):
    sc = p1(tmp, lg0, drv)
    r, pl, pr = pill_call(lg, sc, "--with-trail")
    r1, one, pr1 = pill_call(lg, sc, "--with-trail", "--element", "E-ACME-01")
    out = pr + pr1
    if pl is None or one is None or one != [p for p in pl if p["element"] == "E-ACME-01"]:
        out.append("--element does not print the full list's pill for that id")
    run([lg0, "--repo", sc.repo, "--slug", "widget", "link", "--from", "element:E-ACME-09", "--to", "requirement:R-ACME-09",
         "--pin", "trail/1:" + ZEROS])
    w, pr2, _ = words(lg, sc)
    exp = {**TR2, "E-ACME-09@widget": "unknown"}
    return out + pr2 + (want(w, exp) if w is not None else [])


def row_29i(lg, lg0, tmp, drv):
    sc = p1(tmp, lg0, drv)
    out = []
    r = run([lg0, "--repo", sc.repo, "--slug", "gadget", "link", "--from", "element:E-GADGET-01", "--to", "requirement:R-GADGET-01",
             "--pin", "trail/1:" + ZEROS])
    if r.code != 0:
        out.append(f"the gadget link exits {r.code}: {r.err[:100]!r}")
    last_w = max(x["id"] for x in gate_rows(sc.repo, "trail", "widget"))
    if drv == "drive":  # one `drive` for slug gadget: no green stage rows there, so exit 1 UPSTREAM_NOT_GREEN, elements {}
        need_tr()
        d = sc.trail("drive", flags=sc.flags(slug="gadget"))
        if d.code != 1 or "UPSTREAM_NOT_GREEN" not in d.text:
            out.append(f"the gadget drive exits {d.code}, want 1 with UPSTREAM_NOT_GREEN: {d.text[:100]!r}")
    else:
        sc.slug = "gadget"
        try:
            stub_row(sc, txt(rep("UPSTREAM_NOT_GREEN", [{"token": "UPSTREAM_NOT_GREEN", "stage": "claim", "reason": "input_moved"}], 0, 0, {}, None)), 1)
        finally:
            sc.slug = "widget"
    g_rows = gate_rows(sc.repo, "trail", "gadget")
    if not g_rows or g_rows[-1]["id"] <= last_w:
        out.append("no gadget trail row newer than every widget row")
    seen = {"gadget": 0, "widget": 0}
    for slug in ("widget", "gadget"):
        r, pl, pr = pill_call(lg, sc, "--with-trail", slug=slug)
        out += pr
        if pl is None:
            continue
        for p in pl:
            if p["slug"] in seen:
                seen[p["slug"]] += 1
            if p["slug"] == "gadget" and p["trail"] != "unknown":
                out.append(f"a gadget pill reads {p['trail']}")
            elif p["slug"] == "widget" and p["trail"] != "traced":
                out.append(f"a widget pill reads {p['trail']}")
    for slug, n in seen.items():  # T-PRE: each call prints a pill of its own slug, checked before the word checks mean anything
        if n == 0:
            out.append(f"T-PRE: no pill of slug {slug}")
    return out


def row_29k(lg, lg0, tmp, drv=None):
    sc = p0(tmp, lg0)
    out = []
    cases = [("var", {"TRAIL_PILL": "traced"}), ("var", {"TRUTH_TRAIL": "traced"}), ("file", ".truth/trail.json"), ("file", ".truth/pills.json")]
    if len(cases) != 4:
        out.append("T-COUNT 4")
    for kind, v in cases:
        env = v if kind == "var" else None
        if kind == "file":
            sc.write(v, json.dumps({"E-ACME-01": "traced"}))
        w, pr, _ = words(lg, sc, env=env)
        out += pr + (want(w, {k: "unknown" for k in TR2}) if w is not None else [])
    return out


# ---- C-TRAIL-30 rows ---------------------------------------------------------------------------------------------------------
A30 = [["pills", "--set-trail", "traced"], ["pills", "--set-trail", "E-ACME-01=traced"], ["pills", "--with-trail=traced"],
       ["pills", "--with-trail", "traced"], ["set-trail", "E-ACME-01", "traced"],
       ["link", "--from", "element:E-ACME-01", "--to", "requirement:R-ACME-01", "--pin", "trail/1:" + ZEROS, "--trail", "traced"],
       ["pills", "--with-trail", "--trail", "traced"]]
B30 = [["pills", flag, "traced"] for flag in ("--trail", "--mark-trail", "--traced", "--force-trail", "--trail-word", "--set")]


def row_30(lg, lg0, tmp, which):
    sc = p0(tmp, lg0)
    table = A30 if which == "30a" else B30
    out = [] if len(table) == (7 if which == "30a" else 6) else ["T-COUNT"]
    for argv in table:
        before = ledger_bytes(sc.repo)
        r = run([lg, "--repo", sc.repo, "--slug", "widget", *argv])
        if r.code != 2 or r.out != b"" or not r.err:
            out.append(f"{argv}: exit {r.code}, stdout {r.out[:40]!r}, stderr {'set' if r.err else 'empty'}; want 2, empty, set")
        if ledger_bytes(sc.repo) != before:
            out.append(f"{argv}: the ledger moved")
    return out


ROWS = {"28a": row_28a, "28b": row_28b, "28c": row_28c, "28d": row_28d, "28e": row_28e,
        "29a": row_29a, "29b": row_29b, "29c": row_29c, "29d": row_29d, "29e": row_29e, "29f": row_29f, "29g": row_29g,
        "29h": row_29h, "29i": row_29i, "29k": row_29k,
        "30a": lambda lg, lg0, tmp, drv=None: row_30(lg, lg0, tmp, "30a"),
        "30b": lambda lg, lg0, tmp, drv=None: row_30(lg, lg0, tmp, "30b")}
NEEDS_TR = {"29a", "29b", "29c", "29e", "29f", "29h", "29i"}  # the rows whose P1 or fault runs come from `drive`


def run_row(row, target, tmp, driver):
    lg0 = put_base("ledger.py", Path(tmp) / "lg0b")
    return ROWS[row](target, lg0, tmp, driver)


# Row 28b reads the BASE build only (is the base deterministic under the mask?), so its mutants patch the base copy, not the sample.
MUT28B = [
    ("M28-8-base-gate-row-holds-a-nonce", [('rec = {"op": op, "id": cur.lastrowid, **row}', 'rec = {"op": op, "id": cur.lastrowid, **row, "nonce": os.urandom(4).hex()}')], "C-TRAIL-28", ["28b"]),
]


def run_row_on_patched_base(row, patches, tmp):
    """A row run with a patched BASE ledger.py as lg0 (the target stays the sample)."""
    lg0 = put_base("ledger.py", Path(tmp) / "lg0m")
    lg0.write_text(_apply(lg0.read_text(), patches))
    return ROWS[row](build_lg(Path(tmp) / "s"), lg0, tmp, "stub")


def _apply(text, patches):
    for a, b in patches:
        text = mutate(text, a, b)
    return text


# ---- the scenario table (source of the stored fixtures) ------------------------------------------------------------------
def cases_for(claim):
    rows_ = {r: {"setup": "see the claim's row", "expected": "the row's literal", "bad": [m[0] for m in MUTS + MUT28B if r in m[3]]}
             for r in ROWS if r.startswith(claim[-2:])}
    return rows_


CASES = {c: {"why": w, "cases": cases_for(c), "mutants": [m[0] for m in MUTS + MUT28B if m[2] == c]} for c, w in (
    ("C-TRAIL-28", "without --with-trail ledger.py answers as the base text does (twins, masked write times)"),
    ("C-TRAIL-29", "pills --with-trail adds one honest word per element: traced, broken or unknown"),
    ("C-TRAIL-30", "no call, flag, variable or file sets a pill word"))}


def stored(claim):
    return judge_fixture_file(FIXDIR / f"{claim}.{LANE}.json", claim, LANE, CASES[claim]["cases"])


def fixture_doc(claim):
    c = CASES[claim]
    return {"claim": claim, "lane": LANE, "doc": DOC, "why": c["why"], "cases": c["cases"], "mutants": c["mutants"]}


# =========================================== tests ============================================================
def test_kit_builds_p0_and_stub_rows(tmp_path):
    """@claim C-TRAIL-29  T-PRE of the lane's fixtures, at BASE too: P0 holds two pills and no trail row; a stub row lands."""
    lg0 = put_base("ledger.py", tmp_path / "lg0")
    sc = p0(tmp_path, lg0)
    pills_ = json.loads(run([lg0, "--repo", sc.repo, "--slug", "widget", "pills"]).out)["pills"]
    assert [p["element"] for p in pills_] == ["E-ACME-01", "E-ACME-02"] and gate_rows(sc.repo, "trail") == []
    row = stub_row(sc, txt(rw(sc.H)), 0)
    assert row["stage"] == "trail" and [i["path"] for i in dec_inputs(row)] == sorted(five(sc))


def test_every_claim_of_the_lane_has_its_rows():
    """@claim C-TRAIL-28  T-COUNT: 5 rows for 28, 9 for 29 (29j folds into every call), 2 for 30."""
    assert sorted(r for r in ROWS if r.startswith("28")) == ["28a", "28b", "28c", "28d", "28e"]
    assert sorted(r for r in ROWS if r.startswith("29")) == ["29a", "29b", "29c", "29d", "29e", "29f", "29g", "29h", "29i", "29k"]
    assert sorted(r for r in ROWS if r.startswith("30")) == ["30a", "30b"]


@pytest.mark.parametrize("row", ["28a", "28b", "28c", "28d", "28e"])
def test_c28_row_on_the_real_script(tmp_path, row):
    """@claim C-TRAIL-28  holds at BASE (identity) and must keep holding; mutants M28-1..7 prove each row can fail."""
    assert run_row(row, LGS, tmp_path, "stub") == []


@pytest.mark.parametrize("row", sorted(r for r in ROWS if r.startswith("29")))
def test_c29_row_on_the_real_script(tmp_path, row):
    """@claim C-TRAIL-29  red at BASE: the flag is refused (exit 2); rows built from `drive` also need trail_gate.py."""
    if row in NEEDS_TR:
        need_tr()
    assert run_row(row, LGS, tmp_path, "drive") == []


@pytest.mark.parametrize("row", ["30a", "30b"])
def test_c30_row_on_the_real_script(tmp_path, row):
    """@claim C-TRAIL-30  holds at BASE (argparse refuses unknown tokens) and must keep holding; mutants M30-1..4."""
    assert run_row(row, LGS, tmp_path, None) == []


@pytest.mark.parametrize("row", sorted(ROWS))
def test_row_on_the_sample_build(tmp_path, row):
    """@claim C-TRAIL-29  every row reads green on a sample build (LG0 plus SAMPLE_LG), so none asks the impossible.
    Rows 29 run P1 through a stub row here (the driver is TR's job in the real-script test)."""
    sample = build_lg(tmp_path / "s")
    assert run_row(row, sample, tmp_path, "stub") == [], row


@pytest.mark.parametrize("mut", MUTS, ids=[m[0] for m in MUTS])
def test_sample_mutant_turns_its_rows_red(tmp_path, mut):
    """@claim C-TRAIL-28 @claim C-TRAIL-29 @claim C-TRAIL-30  R6: a patched copy of the sample (outside the repo) turns
    each named row red."""
    name, patches, claim, rows_ = mut
    lg = build_lg(tmp_path / "m", patches)
    reds = [r for r in rows_ if run_row(r, lg, tmp_path / r, "stub") != []]
    assert reds, f"{name}: no row of {rows_} turned red"


@pytest.mark.parametrize("mut", MUT28B, ids=[m[0] for m in MUT28B])
def test_row_28b_reads_red_on_a_nondeterministic_base(tmp_path, mut):
    """@claim C-TRAIL-28  28b gets its teeth: a patched BASE copy whose gate row holds a random key turns the row red
    (the row reads the base, so the patch goes on the base copy, not on the sample)."""
    name, patches, claim, rows_ = mut
    assert run_row_on_patched_base(rows_[0], patches, tmp_path) != [], f"{name}: 28b stayed green"


def test_null_target_reads_red(tmp_path):
    """@claim C-TRAIL-29  null-target: a stand-in `ledger.py` that prints a green pill list and exits 0 turns the word
    rows red; null-oracle: the same rows read green on the sample (test_row_on_the_sample_build)."""
    lg0 = put_base("ledger.py", tmp_path / "lg0")
    pills_ = [{"element": "E-ACME-01", "slug": "widget", "verified": False, "validated": False, "owner": None, "trail": "traced"},
              {"element": "E-ACME-02", "slug": "widget", "verified": False, "validated": False, "owner": None, "trail": "traced"}]
    nd = stand_in(tmp_path / "null", {"pills": pills_}, 0, "ledger.py")
    for row in ("29b", "29c", "29d", "29e", "29g", "29k"):
        assert run_row(row, nd, tmp_path / row, "stub") != [], f"null-target: {row} stayed green"


@pytest.mark.parametrize("claim", sorted(CASES))
def test_fixture_file_is_stored(claim):
    """@claim C-TRAIL-28 @claim C-TRAIL-29 @claim C-TRAIL-30  the stored known-bad file equals the scenario table."""
    assert stored(claim) == fixture_doc(claim)


def regen():
    FIXDIR.mkdir(parents=True, exist_ok=True)
    for c in CASES:
        (FIXDIR / f"{c}.{LANE}.json").write_text(json.dumps(fixture_doc(c), indent=2, sort_keys=True) + "\n")


if __name__ == "__main__" and "--regen" in sys.argv:
    regen()
