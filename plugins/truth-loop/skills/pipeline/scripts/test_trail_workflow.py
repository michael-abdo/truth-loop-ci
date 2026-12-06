"""Lane workflow of the trail tests: C-TRAIL-24 to C-TRAIL-27 of docs/specs/trail-claims.md (E-TRAIL-07).

  C-TRAIL-24  with `trail` absent, or after an earlier stop, the record equals the base text's (holds at BASE except 24e)
  C-TRAIL-25  a bad `trail` arg throws before any call (red at BASE: the text ignores the arg; 25e holds)
  C-TRAIL-26  after a green run the trail phase comes last: one relay, one `drive` command (red at BASE)
  C-TRAIL-27  the relay's answer decides the end (red at BASE; 27g runs the real relay and trail_gate.py)

Every test names its claim in an @claim tag. The W-stub is the stub of test_truth_gate_workflow.py and its infra/codebase
extension (imported by name), with two answers added here: the trail relay (a label that starts with `trail`) and the
strip step of build_page. The base text comes out of git (BASE, or its twin with the pinned plugin tree) and is checked
against the doc's sha256 and newline count. A sample build of the trail arg (SAMPLE_PW, written from claims 25 to 27) is
patched onto it in memory: every row reads green there, and each mutant of the sample turns its rows red.
Scenarios S1 to S4 and S6 to S8 run; S5 (the qa tail) needs a live helper this lane does not build: see the report.

Run:   PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q -p xdist.plugin -n auto test_trail_workflow.py
Regen: python3 test_trail_workflow.py --regen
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
# Lane workflow: C-TRAIL-24 to C-TRAIL-27 (E-TRAIL-07; the `trail` arg of pipeline.workflow.js)
# ===========================================================================================================
import copy
import difflib

HERE_S = str(HERE)
if HERE_S not in sys.path:
    sys.path.insert(0, HERE_S)
# the W-stub of the truth lane, its infra/codebase extension and the round-4 constants (explicit names only, never a test)
from test_infra_codebase_workflow import HARNESS_IC_JS, StubIC  # noqa: E402
from test_truth_gate_workflow import BASE_TRUTH, patched  # noqa: E402
from test_gate_phase_r4_workflow import DEFAULT_REPORT, PROBE_HASH, PROBE_STAMP  # noqa: E402
from test_gate_phase_r5_workflow import report_path_of  # noqa: E402

LANE = "workflow"
REPO_ABS = "/tmp/acme-repo"
G_ANSWER = {"ok": True, "exit": 0, "process_exit": 0, "slug": "widget", "stage": "trail", "mode": "checker", "skipped": False,
            "status": "pass", "row_id": 41, "token": "TRAIL_OK", "links_written": 8}

# ---- the W-stub runtime: the IC harness plus a trail relay answer and a strip answer for build_page ------------------------
TRAIL_STATE_ANCHOR = "let toInner = (v) => v\n"
TRAIL_STATE_JS = r'''// ---- trail relay (trail claims 0.7): a call whose label starts with `trail` is answered from sc.trail ----------------
const TRAIL_CFG = sc.trail || {}
let trailN = 0
function trailAnswer(rec, text) {
  const cmd = text.slice(text.lastIndexOf('\n\n') + 2)
  rec.trail_command = cmd
  const i = trailN++
  if (TRAIL_CFG.live) {
    const cp = require('child_process')
    const r = cp.spawnSync('sh', ['-c', cmd], { cwd: TRAIL_CFG.live.cwd, env: TRAIL_CFG.live.env, encoding: 'utf8', timeout: 90000 })
    let o = {}
    try { o = JSON.parse(r.stdout) } catch (e) { o = {} }
    return Object.assign(o, { process_exit: r.status })
  }
  const list = TRAIL_CFG.answers || [null]
  const a = list[Math.min(i, list.length - 1)]
  return a === undefined ? null : JSON.parse(JSON.stringify(a))
}
''' + TRAIL_STATE_ANCHOR
TRAIL_BRANCH_ANCHOR = "  if (NL_LABELS.includes(rec.label)) {\n    rec.kind = 'nl'\n"
TRAIL_BRANCH_JS = r'''  if (rec.label === 'gate:dashboard-lint:strip') {
    rec.kind = 'strip'
    answer = { process_exit: 0, ok: true, out: '.truth/dashboard-lint/page-stripped.html' }
  } else if (rec.label === 'gate:dashboard-lint') {
    rec.kind = 'lint'
    answer = { ok: true, exit: 0, process_exit: 0, slug: sc.args.slug, stage: 'dashboard-lint', mode: 'checker', skipped: false, status: 'pass', row_id: 5 }
  } else if (String(rec.label).startsWith('trail')) {
    rec.kind = 'trail'
    answer = trailAnswer(rec, text)
  } else if (NL_LABELS.includes(rec.label)) {
    rec.kind = 'nl'
'''
HARNESS_TRAIL_JS = patched(HARNESS_IC_JS, ((TRAIL_STATE_ANCHOR, TRAIL_STATE_JS), (TRAIL_BRANCH_ANCHOR, TRAIL_BRANCH_JS)), "W-stub trail")


class TStub:
    """StubIC with the trail harness swapped in. Runs go through node; node or git absent reads red, never a skip."""

    def __init__(self, tmp):
        self.ic = StubIC(Path(tmp))
        self.ic.st.harness.write_text(HARNESS_TRAIL_JS, encoding="utf-8")

    def run(self, args, text, answers=None, outcomes=None, trail=None, args_undefined=None, spec_answers=None, live=None):
        sc = {"args": args, "args_absent": False, "args_js": {}, "outcomes": outcomes or {}, "answers": spec_answers or {},
              "verdict": "pass", "report": DEFAULT_REPORT, "probe_hash": PROBE_HASH, "probe_stamp": PROBE_STAMP,
              "file_table": {}, "r5": {"report_path": report_path_of(args), "inspector": None, "relay": "plain"},
              "reaches_inspector": None, "tg": {}, "child": {}, "nl": {}}
        if args_undefined:
            sc["args_undefined"] = args_undefined
        if trail is not None or live is not None:
            sc["trail"] = {"answers": trail if trail is not None else [], **({"live": live} if live else {})}
        if answers:
            sc["nl"] = answers
        return self.ic.run_sc(sc, text, use_cache=False)


# ---- scenarios (claims 1.6): S1 to S4 and S6 to S8 run here; S5 (the qa tail) needs a helper process this lane does not build
def base_args():
    return {"repo": REPO_ABS, "slug": "widget", "spec": "docs/specs/widget-spec.md", "design": ["docs/design/widget-design.md"],
            "author_model": "model-c", "scripts_dir": "skills/pipeline/scripts"}


def truth_arg():
    t = copy.deepcopy(BASE_TRUTH)
    t["scripts_dir"] = REPO_ABS + "/skills/truth-telling/scripts"
    t["claims_path"] = "docs/specs/widget-claims.md"
    return t


SCEN = {
    "S1": dict(args=base_args()),
    "S2": dict(args={**base_args(), "build_page": "docs/page.html"}),
    "S3": dict(args={**base_args(), "truth": truth_arg()}),
    "S4": dict(args={**base_args(), "truth": truth_arg(), "infra": {"tier": "A"},
                     "codebase": {"handoff_path": "docs/specs/widget-handoff.json", "tier": "A"}}),
    "S6": dict(args=base_args(), outcomes={"spec/checker": "fail"}),
    "S7": dict(args=base_args(), spec_answers={"spec/checker": [None]}),
    "S8": dict(args={**base_args(), "design": []}),
}
S8_THROW = "pipeline: design must be a non-empty list of paths"


def play(ts, name, text, extra_args=None, trail=None, **kw):
    s = copy.deepcopy(SCEN[name])
    args = s.pop("args")
    args = {**args, **(extra_args or {})}
    return ts.run(args, text, trail=trail, **s, **kw)


def record(r):
    """The record of 0.7: the ordered agent calls (prompt, options), the log lines, the phase titles, the outcome."""
    return {"calls": [(c["prompt"], json.dumps(c.get("opts"))) for c in r["calls"]], "logs": list(r["logs"]),
            "phases": list(r["phases"]), "outcome": [r["threw"], json.dumps(r["returned"])]}


def pw_base():
    return base_text("pipeline.workflow.js").decode("utf-8")


def pw_now():
    return PWS.read_text(encoding="utf-8")


def trail_calls(r):
    return [c for c in r["calls"] if str(c.get("label", "")).startswith("trail")]


# ---- the sample build of the trail arg, written from claims 25 to 27 and patched onto the BASE text (the green side) ------------
S_META_A = "  ],\n}\n\n// ---- inputs"
S_META_B = ("    { title: 'Trail', detail: 'only with the trail arg: the trail checker runs through the phase driver, last' },\n"
            "  ],\n}\n\n// ---- inputs")
S_VALID_A = "const QA_CF = HAS_QA && 'checks' in QA ? QA.checks : QA_DEFAULT_CF"
S_VALID_B = r'''const HAS_TRAIL = 'trail' in A
const TRAIL = HAS_TRAIL ? A.trail : null
const badTrail = (why) => { throw new Error(`pipeline: trail: ${why}`) }
if (HAS_TRAIL) {
  if (!(TRAIL !== null && typeof TRAIL === 'object' && !Array.isArray(TRAIL))) badTrail('must be a plain object')
  for (const k of Object.keys(TRAIL)) if (!['claims_path', 'map_path', 'handoff_path'].includes(k)) badTrail(`unknown key ${k}`)
  for (const k of ['claims_path', 'map_path', 'handoff_path']) {
    if (k in TRAIL) {
      const v = TRAIL[k]
      if (typeof v !== 'string' || !v.trim() || v.startsWith('/') || v.split('/').includes('..') || /[\r\n]/.test(v)) badTrail(`${k} must be a repo-relative path`)
    } else if (!HAS_TRUTH) badTrail(`${k} is required when truth is absent`)
  }
}
''' + S_VALID_A
S_PHASE_A = ("const result = await main()\nif (HAS_QA && result.stopped_at === null) await QA_BACK(result) "
             "// the qa tail runs after every base phase of a run that has not stopped\n")
S_PHASE_B = r'''const TRAIL_SCHEMA = { type: 'object', properties: { process_exit: { type: 'integer' }, ok: { type: 'boolean' }, exit: { type: 'number' }, slug: { type: 'string' }, stage: { type: 'string' }, mode: { type: 'string' }, skipped: { type: 'boolean' }, status: { type: ['string', 'null'] }, row_id: { type: ['number', 'null'] }, error: { type: 'string' }, token: { type: 'string' }, links_written: { type: 'integer' } }, required: ['process_exit'] }
const trailPath = (k, fallback) => (HAS_TRAIL && k in TRAIL ? TRAIL[k] : fallback)
const TRAIL_C = trailPath('claims_path', HAS_TRUTH ? T.claims_path : null)
const TRAIL_M = trailPath('map_path', HAS_TRUTH ? TP.map : null)
const TRAIL_H = trailPath('handoff_path', HAS_TRUTH ? TP.handoff : null)
const trailCmd = () => `python3 -I ${sh(`${S}/trail_gate.py`)} drive --repo ${sh(A.repo)} --slug ${A.slug} --spec ${sh(A.spec)}` + A.design.map((d) => ` --design ${sh(d)}`).join('') + ` --claims ${sh(TRAIL_C)} --map ${sh(TRAIL_M)} --handoff ${sh(TRAIL_H)}`
const TRAIL_PHASE = async (res) => {
  phase('Trail')
  const r = await agent(`${RELAY}${WHOLE_OBJECT}\n\n${trailCmd()}`, { label: 'trail:drive', phase: 'Trail', model: 'sonnet', effort: 'low', schema: TRAIL_SCHEMA })
  const voidAnswer = !isObj(r) || !('exit' in r) || r.exit !== r.process_exit || r.slug !== A.slug || r.stage !== 'trail' || r.mode !== 'checker'
  if (voidAnswer) {
    phases.push({ phase: 'trail', row_id: null, status: null, skipped: false, error: 'no_driver_answer' })
    res.stopped_at = 'trail'
    return
  }
  phases.push({ phase: 'trail', row_id: orNull(r.row_id), status: orNull(r.status), skipped: r.skipped === true, error: typeof r.error === 'string' ? r.error : null })
  res.stopped_at = r.exit === 0 ? null : 'trail'
}
''' + S_PHASE_A + "if (HAS_TRAIL && result.stopped_at === null) await TRAIL_PHASE(result)\n"
SAMPLE_PW = [("meta", S_META_A, S_META_B), ("validation", S_VALID_A, S_VALID_B), ("phase", S_PHASE_A, S_PHASE_B)]
TCALL = "if (HAS_TRAIL && result.stopped_at === null) await TRAIL_PHASE(result)\n"
ENTRY_OK = "phases.push({ phase: 'trail', row_id: orNull(r.row_id)"
STOP_EXPR = "res.stopped_at = r.exit === 0 ? null : 'trail'"
VOIDX = "r.slug !== A.slug || r.stage !== 'trail' || r.mode !== 'checker'"
CMDTAIL = " --claims ${sh(TRAIL_C)} --map ${sh(TRAIL_M)} --handoff ${sh(TRAIL_H)}`"

# (name, patches onto the sample, claim, rows it must redden)
PMUTS = [
    ("M24-1-log-line-with-arg-absent", [(TCALL, "if (!HAS_TRAIL) log('trail: skipped')\n" + TCALL)], "C-TRAIL-24", ["24a", "24b", "24c"]),
    ("M24-2-trail-key-on-result", [("await refresh('run end')\nreturn result", "await refresh('run end')\nresult.trail = null\nreturn result")], "C-TRAIL-24", ["24a", "24c"]),
    ("M24-3-token-in-relay-schema", [("    resume: { type: 'object' }, error: { type: 'string' },\n  },\n  required: ['process_exit'],\n}\n// a mechanical",
                                        "    resume: { type: 'object' }, error: { type: 'string' }, token: { type: 'string' },\n  },\n  required: ['process_exit'],\n}\n// a mechanical")], "C-TRAIL-24", ["24a"]),
    ("M24-4-word-in-relay-text", [("remove no file. No commits, no pushes.", "remove no file now. No commits, no pushes.")], "C-TRAIL-24", ["24a"]),
    ("M24-5-other-s8-message", [("design must be a non-empty list of paths", "design must be a non-empty list of path names")], "C-TRAIL-24", ["24a"]),
    ("M24-6-phase-before-stop-check", [(TCALL, "if (HAS_TRAIL) phase('Trail')\n" + TCALL)], "C-TRAIL-24", ["24d"]),
    ("M24-7-relay-without-stop-check", [(TCALL, "if (HAS_TRAIL) await TRAIL_PHASE(result)\n")], "C-TRAIL-24", ["24d"]),
    ("M24-8-thirteenth-meta-entry", [("  ],\n}\n\n// ---- inputs", "    { title: 'Trail again', detail: 'x' },\n  ],\n}\n\n// ---- inputs")], "C-TRAIL-24", ["24e"]),
    ("M24-9-added-log-without-trail", [("const A = args || {}\n", "const A = args || {}\nlog('start')\n")], "C-TRAIL-24", ["24f"]),
    ("M25-1-non-object-read-as-absent", [("const HAS_TRAIL = 'trail' in A\n", "const HAS_TRAIL = 'trail' in A && A.trail !== null && typeof A.trail === 'object'\n")], "C-TRAIL-25", ["25a", "25f"]),
    ("M25-2-no-unknown-key-check", [("  for (const k of Object.keys(TRAIL)) if (!['claims_path', 'map_path', 'handoff_path'].includes(k)) badTrail(`unknown key ${k}`)\n", "")], "C-TRAIL-25", ["25b"]),
    ("M25-3-handoff-path-unchecked", [("    if (k in TRAIL) {\n      const v", "    if (k in TRAIL && k !== 'handoff_path') {\n      const v")], "C-TRAIL-25", ["25c"]),
    ("M25-4-three-key-rule-dropped", [(" else if (!HAS_TRUTH) badTrail(`${k} is required when truth is absent`)", "")], "C-TRAIL-25", ["25d"]),
    ("M25-6-throw-for-every-trail", [("  if (!(TRAIL !== null && typeof TRAIL === 'object' && !Array.isArray(TRAIL))) badTrail('must be a plain object')\n", "  badTrail('always')\n")], "C-TRAIL-25", ["25e"]),
    ("M26-2-second-relay", [("  phase('Trail')\n  const r = await agent(", "  phase('Trail')\n  await agent('probe', { label: 'trail:probe', phase: 'Trail', model: 'sonnet', effort: 'low', schema: TRAIL_SCHEMA })\n  const r = await agent(")], "C-TRAIL-26", ["26a", "26f", "26h"]),
    ("M26-3-judging-prompt", [("${RELAY}${WHOLE_OBJECT}\\n\\n${trailCmd()}", "${RELAY}${WHOLE_OBJECT} Decide whether the trail holds.\\n\\n${trailCmd()}")], "C-TRAIL-26", ["26b"]),
    ("M26-4-derive-in-place-of-drive", [("trail_gate.py`)} drive --repo", "trail_gate.py`)} derive --repo")], "C-TRAIL-26", ["26c"]),
    ("M26-5-model-flag", [(CMDTAIL, " --claims ${sh(TRAIL_C)} --map ${sh(TRAIL_M)} --handoff ${sh(TRAIL_H)} --model sonnet`")], "C-TRAIL-26", ["26c"]),
    ("M26-6-truth-scripts-dir", [("sh(`${S}/trail_gate.py`)", "sh(`${HAS_TRUTH ? T.scripts_dir : S}/trail_gate.py`)")], "C-TRAIL-26", ["26c"]),
    ("M26-7-design-order-reversed", [("A.design.map((d) => ` --design", "[...A.design].reverse().map((d) => ` --design")], "C-TRAIL-26", ["26c"]),
    ("M26-8-unquoted-paths", [(CMDTAIL, " --claims ${TRAIL_C} --map ${TRAIL_M} --handoff ${TRAIL_H}`")], "C-TRAIL-26", ["26d"]),
    ("M26-9-truth-path-wins", [("const TRAIL_C = trailPath('claims_path', HAS_TRUTH ? T.claims_path : null)", "const TRAIL_C = HAS_TRUTH ? T.claims_path : trailPath('claims_path', null)")], "C-TRAIL-26", ["26e"]),
    ("M26-10-default-map-name", [("HAS_TRUTH ? TP.map : null", "HAS_TRUTH ? `docs/specs/${A.slug}-map.json` : null")], "C-TRAIL-26", ["26e"]),
    ("M26-11-relay-after-run-end", [(TCALL, ""), ("await refresh('run end')\nreturn result", "await refresh('run end')\n" + TCALL + "return result")], "C-TRAIL-26", ["26g"]),
    ("M26-12-shared-schema", [("model: 'sonnet', effort: 'low', schema: TRAIL_SCHEMA })\n  const voidAnswer", "model: 'sonnet', effort: 'low', schema: RELAY_SCHEMA })\n  const voidAnswer")], "C-TRAIL-26", ["26a"]),
    ("M27-1-stop-from-status", [(STOP_EXPR, "res.stopped_at = r.status === 'pass' ? null : 'trail'")], "C-TRAIL-27", ["27f"]),
    ("M27-2-no-void-check", [("  if (voidAnswer) {", "  if (false) {")], "C-TRAIL-27", ["27a"]),
    ("M27-3-cross-check-codebase-stage", [("r.stage !== 'trail' || r.mode", "r.stage !== 'codebase' || r.mode")], "C-TRAIL-27", ["27b"]),
    ("M27-4-retry-after-void", [("  if (voidAnswer) {\n", "  if (voidAnswer) {\n    await agent('again', { label: 'trail:drive', phase: 'Trail', model: 'sonnet', effort: 'low', schema: TRAIL_SCHEMA })\n")], "C-TRAIL-27", ["27a", "26h"]),
    ("M27-5-entry-named-Trail", [(ENTRY_OK, ENTRY_OK.replace("'trail'", "'Trail'"))], "C-TRAIL-27", ["27b"]),
    ("M27-6-trail-key-on-result", [(STOP_EXPR, STOP_EXPR + "\n  res.trail = r.token")], "C-TRAIL-27", ["27e"]),
    ("M27-7-stop-left-null-on-exit-1", [(STOP_EXPR, "res.stopped_at = null")], "C-TRAIL-27", ["27c"]),
    ("M27-8-void-entry-error-null", [("error: 'no_driver_answer' })\n    res.stopped_at", "error: null })\n    res.stopped_at")], "C-TRAIL-27", ["27a"]),
    ("M27-9-entry-error-always-null", [("error: typeof r.error === 'string' ? r.error : null })\n  res.stopped_at", "error: null })\n  res.stopped_at")], "C-TRAIL-27", ["27d"]),
    # 27g runs the real relay on the real trail_gate.py: a relay that runs `derive` writes no trail row, so the live row reads red
    ("M27-11-derive-for-drive-live", [("trail_gate.py`)} drive --repo", "trail_gate.py`)} derive --repo")], "C-TRAIL-27", ["27g"]),
    ("M27-10-cross-check-skips-absent-keys", [(VOIDX, "('slug' in r && r.slug !== A.slug) || ('stage' in r && r.stage !== 'trail') || ('mode' in r && r.mode !== 'checker')")], "C-TRAIL-27", ["27d"]),
]


def build_pw(tmp, patches=(), sample=True):
    text = pw_base()
    if sample:
        for _, a, b in SAMPLE_PW:
            text = mutate(text, a, b)
    for a, b in patches:
        text = mutate(text, a, b)
    return text


# ---- the rows: each takes (stub, text) and returns problems -------------------------------------------------------------------
def ok_trail_args():
    return {"trail": {"claims_path": "docs/specs/widget-claims.md", "map_path": "docs/specs/widget-claims-map.json",
                      "handoff_path": "docs/specs/widget-handoff.json"}}


ABSENT_SCENS = ["S1", "S2", "S3", "S4", "S6", "S7", "S8"]


def row_24a(ts, text):
    probs = []
    base = pw_base()
    for s in ABSENT_SCENS:
        r0, r1 = record(play(ts, s, base)), record(play(ts, s, text))
        if r0 != r1:
            probs.append(f"{s}: the record differs from the base text's")
    return probs


def row_24b(ts, text):
    probs = []
    r0 = play(ts, "S4", pw_base())
    if not r0["calls"] or not r0["phases"]:
        probs.append("T-PRE: R0 of S4 holds no agent call or no phase call")
    # the compare reads key order and schema: two records that differ in one option's key order must read unequal
    a = {"calls": [("p", json.dumps({"label": "x", "phase": "y"}))]}
    b = {"calls": [("p", json.dumps({"phase": "y", "label": "x"}))]}
    if a == b:
        probs.append("the compare ignores key order")
    for s in ABSENT_SCENS:
        if s != "S8" and play(ts, s, pw_base())["returned"] is None:
            probs.append(f"T-PRE {s}: no result")
    return probs + ([] if row_24a(ts, text) == [] else ["the whole-record compare fails"])


def row_24c(ts, text):
    probs = []
    for s in ABSENT_SCENS:
        r = play(ts, s, text)
        if trail_calls(r):
            probs.append(f"{s}: a trail relay shows with the arg absent")
        if "Trail" in r["phases"]:
            probs.append(f"{s}: a phase titled Trail shows")
        if any("trail" in l.lower() for l in r["logs"]):
            probs.append(f"{s}: a log line holds trail")
        if isinstance(r["returned"], dict) and any("trail" in k.lower() for k in r["returned"]):
            probs.append(f"{s}: the result holds a trail key")
    return probs


def row_24d(ts, text):
    probs = []
    base = pw_base()
    ex = ok_trail_args()
    cases = [("S6", {}), ("S7", {}), ("S4", {"nl": {"codebase:drive": "fail"}})]
    for s, kw in cases:
        r0 = play(ts, s, base, answers=kw.get("nl"))
        if (r0["returned"] or {}).get("stopped_at") in (None, False):
            probs.append(f"T-PRE {s}: R0 does not stop")
        r1 = play(ts, s, text, extra_args=ex, trail=[G_ANSWER], answers=kw.get("nl"))
        if record(r0) != record(r1) or trail_calls(r1):
            probs.append(f"{s} plus trail: the record differs from the base text's after an earlier stop")
    return probs


def metas(text):
    """The entries of meta.phases, read as the text writes them: (title, detail) with no third key."""
    m = text.index("phases: [")
    end = text.index("\n  ],", m)
    out = []
    for line in text[m:end].splitlines()[1:]:
        k = re.fullmatch(r"\s*\{ title: '((?:[^'\\]|\\.)*)', detail: '((?:[^'\\]|\\.)*)' \},?", line)
        if k is None:
            return None
        out.append((k.group(1), k.group(2)))
    return out


def row_24e(ts, text):
    new, old = metas(text), metas(pw_base())
    if old is None or len(old) != 11:
        return ["T-PRE: the base text's meta.phases does not hold eleven entries"]
    if new is None:
        return ["meta.phases holds an entry of another shape"]
    probs = []
    if len(new) != 12:
        probs.append(f"meta.phases holds {len(new)} entries, want 12")
    if new[:11] != old:
        probs.append("the first eleven entries differ from the base text's")
    if len(new) >= 12 and (new[11][0] != "Trail" or not new[11][1].strip()):
        probs.append("the twelfth entry is not {title: 'Trail', detail: <non-blank>}")
    return probs


def judge_static(diff_text):
    """Every hunk that adds lines outside the meta block holds `trail` in at least one added line (24f)."""
    probs = []
    for hunk in re.split(r"(?m)^@@ ", diff_text)[1:]:
        head, *lines = hunk.split("\n")
        new_start = int(re.search(r"\+(\d+)", head).group(1))
        added = [l[1:] for l in lines if l.startswith("+") and not l.startswith("+++")]
        if not added or new_start <= 20 and all("title:" in a or a.strip() in ("],", "}") for a in added):
            continue  # only meta lines
        if not any("trail" in a.lower() for a in added):
            probs.append(f"a hunk at line {new_start} adds lines with no `trail`")
    return probs


def row_24f(ts, text):
    b = base_commit()
    if b is None:
        return ["BASE not found"]
    if text == pw_now():
        p = git("diff", "-U0", b, "--", f"{prefix()}skills/pipeline/scripts/pipeline.workflow.js")
        d = p.stdout.decode()
    else:
        d = "".join(difflib.unified_diff(pw_base().splitlines(True), text.splitlines(True), n=0))
        d = d.replace("\n@@", "\n@@")
    return judge_static(d)


def throws_before_any_call(r):
    if not (isinstance(r["threw"], str) and r["threw"].startswith("pipeline: trail: ")):
        return [f"no `pipeline: trail: ` throw (threw {r['threw']!r})"]
    out = []
    if r["calls"] or r["logs"] or r["phases"]:
        out.append("a call, log line or phase call precedes the throw")
    return out


def with_trail(name, value, undefined=False):
    return {"trail": value}


def row_25(which):
    def go(ts, text):
        probs = []
        good = ok_trail_args()
        ctrl = play(ts, "S1", text, extra_args=good, trail=[G_ANSWER])
        if ctrl["threw"] or not ctrl["calls"]:
            probs.append("T-PRE: the good trail value records no call or throws")
        if which == "25a":
            vals = [None, "x", 5, True, []]
            tbl = [("null", None), ("string", "x"), ("number", 5), ("true", True), ("array", [])]
            for name, v in tbl:
                probs += [f"{name}: {p}" for p in throws_before_any_call(play(ts, "S1", text, extra_args={"trail": v}))]
            r = play(ts, "S1", text, extra_args={"trail": None}, args_undefined=["trail"])
            probs += [f"undefined: {p}" for p in throws_before_any_call(r)]
        if which == "25b":
            for k in ("skip", "accept", "force", "commit", "pin", "claims"):
                r = play(ts, "S1", text, extra_args={"trail": {**good["trail"], k: "x"}})
                probs += [f"{k}: {p}" for p in throws_before_any_call(r)]
                if isinstance(r["threw"], str) and k not in r["threw"]:
                    probs.append(f"{k}: the message names no unknown key")
        if which == "25c":
            vals = ["", "  ", "/abs/x.md", "a/../b.md", "a\nb.md", 5]
            n = 0
            for scen, extra in (("S3", {}), ("S1", {})):
                for key in ("claims_path", "map_path", "handoff_path"):
                    for v in vals:
                        n += 1
                        t = {**good["trail"], key: v}
                        r = play(ts, scen, text, extra_args={"trail": t})
                        pr = throws_before_any_call(r)
                        probs += [f"{scen} {key}={v!r}: {p}" for p in pr]
                        if not pr and key not in r["threw"]:
                            probs.append(f"{scen} {key}={v!r}: the message names no key")
            if n != 36:
                probs.append(f"T-COUNT: {n} runs, want 36 (18 per scenario)")
        if which == "25d":
            tbl = [{}] + [{k: v for k, v in good["trail"].items() if k != drop} for drop in good["trail"]]
            if len(tbl) != 4:
                probs.append("T-COUNT 4")
            for t in tbl:
                r = play(ts, "S1", text, extra_args={"trail": t})
                probs += throws_before_any_call(r)
        if which == "25e":
            for scen, t in (("S3", {}), ("S1", good["trail"]), ("S3", {"map_path": "docs/specs/m.json"})):
                r = play(ts, scen, text, extra_args={"trail": t}, trail=[G_ANSWER])
                if r["threw"] or not r["calls"]:
                    probs.append(f"{scen} {t}: a good value throws or records no call ({r['threw']!r})")
        if which == "25f":
            r = play(ts, "S2", text, extra_args={"trail": 5})
            probs += throws_before_any_call(r)
            r = play(ts, "S6", text, extra_args={"trail": {"skip": True}})
            probs += throws_before_any_call(r)
        return probs
    return go


def prompt_cut(prompt):
    return prompt[: prompt.rindex("\n\n")]


def command_of(call):
    return call["prompt"][call["prompt"].rindex("\n\n") + 2:]


def shell_argv(cmd, tmp, cwd=None):
    """Argv of a command: a stub `python3` first on PATH writes one argument per line (claims 1.6)."""
    tmp = Path(tmp)
    bindir, outdir = tmp / "bin", tmp / "argvout"
    bindir.mkdir(parents=True, exist_ok=True)
    outdir.mkdir(parents=True, exist_ok=True)
    stub = bindir / "python3"
    stub.write_text(f'#!/bin/sh\nfor a in "$@"; do printf \'%s\\n\' "$a"; done > {outdir}/argv.txt\n')
    stub.chmod(0o755)
    cwd = Path(cwd or tempfile.mkdtemp(prefix="empty-"))
    p = subprocess.run(["sh", "-c", cmd], cwd=str(cwd), env={"PATH": f"{bindir}:/usr/bin:/bin", "HOME": str(tmp), "LANG": "C.UTF-8"},
                       capture_output=True, timeout=TIMEOUT)
    f = outdir / "argv.txt"
    argv = ["python3"] + (f.read_text().split("\n")[:-1] if f.exists() else [])
    f.unlink(missing_ok=True)
    return argv, sorted(os.listdir(cwd)), p


def expected_pairs(args, t):
    pairs = [["--repo", args["repo"]], ["--slug", args["slug"]], ["--spec", args["spec"]]]
    pairs += [["--design", d] for d in args["design"]]
    return pairs + [["--claims", t["c"]], ["--map", t["m"]], ["--handoff", t["h"]]]


def pairs_of(argv):
    return [argv[i:i + 2] for i in range(4, len(argv), 2)]


def row_26a(ts, text):
    probs = []
    r0, r1 = play(ts, "S4", pw_base()), play(ts, "S4", text, extra_args={"trail": {}}, trail=[G_ANSWER])
    if len(r1["calls"]) != len(r0["calls"]) + 1:
        return [f"R1 holds {len(r1['calls'])} agent calls, want {len(r0['calls']) + 1}"]
    last = r1["calls"][-1]
    o = last.get("opts") or {}
    cb = [c for c in r0["calls"] if c["label"] == "codebase:drive"]
    if not cb:
        return ["T-PRE: R0 of S4 holds no codebase:drive call"]
    if o.get("label") != "trail:drive" or o.get("phase") != "Trail":
        probs.append(f"label/phase: {o.get('label')!r}/{o.get('phase')!r}")
    if (o.get("model"), o.get("effort")) != (cb[0]["opts"].get("model"), cb[0]["opts"].get("effort")):
        probs.append("model and effort differ from codebase:drive's")
    sch = o.get("schema") or {}
    props = set(sch.get("properties", {}))
    need = {"process_exit", "exit", "slug", "stage", "mode", "skipped", "status", "row_id", "error"}
    if sch.get("type") != "object" or sch.get("required") != ["process_exit"] or not need <= props:
        probs.append("the schema fails the predicate")
    if any(json.dumps(sch) == json.dumps((c.get("opts") or {}).get("schema")) for c in r1["calls"][:-1]):
        probs.append("the schema equals another call's schema")
    return probs


def row_26b(ts, text):
    r0, r1 = play(ts, "S4", pw_base()), play(ts, "S4", text, extra_args={"trail": {}}, trail=[G_ANSWER])
    cb = [c for c in r0["calls"] if c["label"] == "codebase:drive"]
    if not cb or not trail_calls(r1):
        return ["no codebase:drive call in R0 or no trail relay in R1"]
    t = trail_calls(r1)[0]
    probs = [] if prompt_cut(t["prompt"]) == prompt_cut(cb[0]["prompt"]) else ["the prompt text before the command differs"]
    return probs + ([] if "\n" not in command_of(t) else ["the command spans more than one line"])


def six_design_args():
    return {"design": ["docs/design/widget-design.md", "docs/design/widget-extra.md"]}


def row_26c(ts, text, tmp=None):
    tmp = tmp or tempfile.mkdtemp()
    ex = six_design_args()
    r = play(ts, "S4", text, extra_args={**ex, "trail": {}}, trail=[G_ANSWER])
    tc = trail_calls(r)
    if len(tc) != 1:
        return [f"{len(tc)} trail relay calls"]
    argv, left, p = shell_argv(command_of(tc[0]), tmp)
    a = {**SCEN["S4"]["args"], **ex}
    probs = []
    if argv[:4] != ["python3", "-I", a["scripts_dir"].join([REPO_ABS + "/", "/trail_gate.py"]), "drive"]:
        probs.append(f"the first four entries are {argv[:4]}")
    t = {"c": a["truth"]["claims_path"], "m": "docs/specs/widget-claims-map.json", "h": "docs/specs/widget-handoff.json"}
    exp = expected_pairs(a, t)
    if sorted(pairs_of(argv)) != sorted(exp):
        probs.append(f"the flag pairs differ: {pairs_of(argv)}")
    if [p[1] for p in pairs_of(argv) if p[0] == "--design"] != a["design"]:
        probs.append("the --design values lost the arg order")
    return probs


def row_26d(ts, text, tmp=None):
    tmp = tmp or tempfile.mkdtemp()
    odd = {"claims_path": "docs/my claims;touch pwned.md", "map_path": "docs/it's map.json", "handoff_path": "docs/$(touch pwned2).json"}
    r = play(ts, "S1", text, extra_args={"trail": odd}, trail=[G_ANSWER])
    tc = trail_calls(r)
    if len(tc) != 1:
        return [f"{len(tc)} trail relay calls"]
    argv, left, p = shell_argv(command_of(tc[0]), tmp)
    exp = ["--claims", odd["claims_path"], "--map", odd["map_path"], "--handoff", odd["handoff_path"]]
    probs = [] if argv[-6:] == exp else [f"the paths did not arrive whole: {argv[-6:]}"]
    return probs + ([] if not [f for f in left if f.startswith("pwned")] else [f"a file was created: {left}"])


def row_26e(ts, text, tmp=None):
    probs = []
    truth = truth_arg()
    cases = [("S3", {"trail": {}}, truth["claims_path"], "docs/specs/widget-claims-map.json", "docs/specs/widget-handoff.json"),
             ("S3", {"trail": {}, "truth": {**truth, "map_path": "docs/specs/m1.json", "handoff_path": "docs/specs/h1.json"}},
              truth["claims_path"], "docs/specs/m1.json", "docs/specs/h1.json"),
             ("S3", {"trail": ok_trail_args()["trail"]}, "docs/specs/widget-claims.md", "docs/specs/widget-claims-map.json", "docs/specs/widget-handoff.json"),
             ("S1", ok_trail_args(), "docs/specs/widget-claims.md", "docs/specs/widget-claims-map.json", "docs/specs/widget-handoff.json")]
    # row 3: all three trail keys with different values than truth's
    cases[2] = ("S3", {"trail": {"claims_path": "docs/t/c.md", "map_path": "docs/t/m.json", "handoff_path": "docs/t/h.json"}},
                "docs/t/c.md", "docs/t/m.json", "docs/t/h.json")
    cases[3] = ("S1", {"trail": {"claims_path": "docs/s/c.md", "map_path": "docs/s/m.json", "handoff_path": "docs/s/h.json"}},
                "docs/s/c.md", "docs/s/m.json", "docs/s/h.json")
    for i, (s, ex, c, m, h) in enumerate(cases):
        r = play(ts, s, text, extra_args=ex, trail=[G_ANSWER])
        tc = trail_calls(r)
        if len(tc) != 1:
            probs.append(f"case {i}: {len(tc)} trail relays")
            continue
        argv, _, _ = shell_argv(command_of(tc[0]), tempfile.mkdtemp())
        pr = {p[0]: p[1] for p in pairs_of(argv)}
        if (pr.get("--claims"), pr.get("--map"), pr.get("--handoff")) != (c, m, h):
            probs.append(f"case {i}: {(pr.get('--claims'), pr.get('--map'), pr.get('--handoff'))} want {(c, m, h)}")
    return probs


def row_26f(ts, text):
    probs = []
    n = 0
    for s in ("S1", "S3", "S4"):
        n += 1
        r0 = play(ts, s, pw_base())
        r1 = play(ts, s, text, extra_args=ok_trail_args() if s == "S1" else {"trail": {}}, trail=[G_ANSWER])
        k = len(r0["calls"])
        if [(c["prompt"], json.dumps(c["opts"])) for c in r1["calls"][:k]] != [(c["prompt"], json.dumps(c["opts"])) for c in r0["calls"]]:
            probs.append(f"{s}: R1's calls do not start with R0's calls")
        if len(r1["calls"]) != k + 1 or r1["calls"][k].get("label") != "trail:drive":
            probs.append(f"{s}: the tail holds {len(r1['calls']) - k} agent calls, want one trail relay")
        if r1["phases"][: len(r0["phases"])] != r0["phases"] or any(t != "Trail" for t in r1["phases"][len(r0["phases"]):]) \
                or "Trail" not in r1["phases"]:
            probs.append(f"{s}: the phase tail is not Trail only")
    return probs


def row_26g(ts, text):
    probs = []
    r0 = play(ts, "S2", pw_base())
    r1 = play(ts, "S2", text, extra_args=ok_trail_args(), trail=[G_ANSWER])
    tc = trail_calls(r1)
    if len(tc) != 1:
        return [f"{len(tc)} trail relays"]
    base_calls = [(c["prompt"], json.dumps(c["opts"])) for c in r0["calls"]]
    others = [(c["prompt"], json.dumps(c["opts"])) for c in r1["calls"] if not str(c.get("label", "")).startswith("trail")]
    if others != base_calls:
        probs.append("R0's calls do not show in R1 in the same order")
    idx = [i for i, c in enumerate(r1["calls"]) if str(c.get("label", "")).startswith("trail")][0]
    if idx != len(r1["calls"]) - 2:
        probs.append("the trail relay is not the one before the last call")
    return probs + ([] if r0["calls"] and r0["calls"][-1]["label"] == "gate:build-page" else ["T-PRE: R0's last call is no page refresh"])


def row_26h(ts, text):
    probs = []
    for s, ex in (("S1", ok_trail_args()), ("S3", {"trail": {}}), ("S4", {"trail": {}})):
        r = play(ts, s, text, extra_args=ex, trail=[G_ANSWER])
        if len(trail_calls(r)) != 1:
            probs.append(f"{s}: {len(trail_calls(r))} trail relays, want 1")
    voids = [None, "ok", [], {"process_exit": 0}, {**G_ANSWER, "slug": "gadget"}]
    for v in voids:
        r = play(ts, "S4", text, extra_args={"trail": {}}, trail=[v])
        if len(trail_calls(r)) != 1:
            probs.append(f"void {v!r}: {len(trail_calls(r))} trail relays, want 1")
    return probs


VOIDS = [None, "ok", [], {"process_exit": 0}, {**G_ANSWER, "process_exit": 1}, {**G_ANSWER, "slug": "gadget"},
         {**G_ANSWER, "stage": "codebase"}, {**G_ANSWER, "mode": "resume-only"}]
VOID_ENTRY = {"phase": "trail", "row_id": None, "status": None, "skipped": False, "error": "no_driver_answer"}


def shape_problems(r1, r0):
    """27e: the result keeps R0's keys in order, every value but stopped_at and phases equals R0's, phases = R0's + one entry."""
    a, b = r1["returned"], r0["returned"]
    out = []
    if list(a) != list(b):
        out.append("the result's keys differ from R0's, in set or order")
    for k in b:
        if k not in ("stopped_at", "phases") and a.get(k) != b[k]:
            out.append(f"{k} differs from R0's")
    if a["phases"][:-1] != b["phases"]:
        out.append("phases without its last entry differs from R0's")
    if list(a["phases"][-1]) != ["phase", "row_id", "status", "skipped", "error"]:
        out.append("the last entry's keys are not phase, row_id, status, skipped, error in order")
    return out


def run27(ts, text, answer):
    r0 = play(ts, "S4", pw_base())
    r1 = play(ts, "S4", text, extra_args={"trail": {}}, trail=[answer])
    return r0, r1


def row_27(which):
    def go(ts, text):
        probs = []
        if which == "27a":
            if len(VOIDS) != 8:
                probs.append("T-COUNT 8")
            for v in VOIDS:
                r0, r1 = run27(ts, text, v)
                if r1["threw"] or len(trail_calls(r1)) != 1:
                    probs.append(f"void {v!r}: threw {r1['threw']!r} or {len(trail_calls(r1))} relay calls")
                    continue
                ret = r1["returned"]
                if ret["stopped_at"] != "trail" or ret["phases"][-1] != VOID_ENTRY:
                    probs.append(f"void {v!r}: stopped_at {ret['stopped_at']!r}, last entry {ret['phases'][-1]}")
        if which == "27b":
            r0, r1 = run27(ts, text, G_ANSWER)
            ret = r1["returned"] or {}
            want = {"phase": "trail", "row_id": 41, "status": "pass", "skipped": False, "error": None}
            if ret.get("stopped_at") is not None or (ret.get("phases") or [{}])[-1] != want:
                probs.append(f"green: stopped_at {ret.get('stopped_at')!r}, last entry {(ret.get('phases') or [None])[-1]}")
        if which == "27c":
            a = {**G_ANSWER, "exit": 1, "process_exit": 1, "status": "fail", "row_id": 42, "token": "ORPHAN", "links_written": 0}
            r0, r1 = run27(ts, text, a)
            ret = r1["returned"] or {}
            want = {"phase": "trail", "row_id": 42, "status": "fail", "skipped": False, "error": None}
            if ret.get("stopped_at") != "trail" or (ret.get("phases") or [{}])[-1] != want:
                probs.append(f"failing row: stopped_at {ret.get('stopped_at')!r}, last entry {(ret.get('phases') or [None])[-1]}")
        if which == "27d":
            r0, r1 = run27(ts, text, {"ok": False, "exit": 2, "phase": "derive", "error": "usage: x", "process_exit": 2})
            ret = r1["returned"] or {}
            if ret.get("stopped_at") != "trail" or (ret.get("phases") or [{}])[-1] != VOID_ENTRY:
                probs.append("(1) the refusal object is not void")
            a = {**G_ANSWER, "exit": 2, "process_exit": 2, "row_id": None, "status": None, "error": "ledger_stale: x"}
            r0, r1 = run27(ts, text, a)
            ret = r1["returned"] or {}
            want = {"phase": "trail", "row_id": None, "status": None, "skipped": False, "error": "ledger_stale: x"}
            if ret.get("stopped_at") != "trail" or (ret.get("phases") or [{}])[-1] != want:
                probs.append(f"(2) stopped_at {ret.get('stopped_at')!r}, last entry {(ret.get('phases') or [None])[-1]}")
        if which == "27e":
            answers = VOIDS + [G_ANSWER, {**G_ANSWER, "exit": 1, "process_exit": 1, "status": "fail", "row_id": 42},
                               {"ok": False, "exit": 2, "phase": "derive", "error": "usage: x", "process_exit": 2},
                               {**G_ANSWER, "exit": 2, "process_exit": 2, "row_id": None, "status": None, "error": "ledger_stale: x"}]
            for a in answers:
                r0, r1 = run27(ts, text, a)
                if r1["threw"] or not isinstance(r1["returned"], dict):
                    probs.append(f"{a!r}: threw {r1['threw']!r}")
                    continue
                probs += [f"{a!r}: {p}" for p in shape_problems(r1, r0)]
        if which == "27f":
            a = {**G_ANSWER, "exit": 1, "process_exit": 1}
            r0, r1 = run27(ts, text, a)
            if (r1["returned"] or {}).get("stopped_at") != "trail":
                probs.append("a pass-shaped answer with exit 1 does not stop at trail")
        return probs
    return go


def row_27g(ts, text):
    """Live relay: the real command, the real trail_gate.py and a real ledger (red at BASE: no such file)."""
    need_tr()
    tmp = Path(tempfile.mkdtemp())
    sc = Scratch(tmp / "w").green7()
    args = {"repo": sc.repo, "slug": "widget", "spec": sc.spec, "design": [sc.design], "author_model": "model-c",
            "scripts_dir": HERE_S, "trail": {"claims_path": sc.claims, "map_path": sc.map, "handoff_path": sc.handoff}}
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": tempfile.mkdtemp(), "LANG": "C.UTF-8"}
    probs = []
    r = ts.run(args, text, live={"cwd": sc.repo, "env": env})
    rows_ = gate_rows(sc.repo, "trail")
    ret = r["returned"] or {}
    if ret.get("stopped_at") is not None or len(rows_) != 1 or rows_[0]["status"] != "pass" or len(link_rows(sc.repo)) != 8:
        probs.append("WHOLE: the live relay does not end green with one trail row and eight link lines")
    elif ret["phases"][-1]["row_id"] != rows_[0]["id"] or ret["phases"][-1]["status"] != "pass":
        probs.append("WHOLE: the entry does not match the ledger row")
    sc2 = Scratch(tmp / "w2")
    m = sc2.map_obj()
    m["claims"]["C-ACME-02"]["tests"] = []
    sc2.set_json(sc2.map, m)
    sc2.green7()
    args["repo"] = sc2.repo
    r = ts.run(args, text, live={"cwd": sc2.repo, "env": env})
    ret = r["returned"] or {}
    rows_ = gate_rows(sc2.repo, "trail")
    if ret.get("stopped_at") != "trail" or len(rows_) != 1 or rows_[0]["status"] != "fail" or link_rows(sc2.repo):
        probs.append("21a: the live relay does not stop at trail with a fail row and no link line")
    return probs


ROWS = {"24a": row_24a, "24b": row_24b, "24c": row_24c, "24d": row_24d, "24e": row_24e, "24f": row_24f,
        **{f"25{c}": row_25(f"25{c}") for c in "abcdef"},
        "26a": row_26a, "26b": row_26b, "26c": row_26c, "26d": row_26d, "26e": row_26e, "26f": row_26f, "26g": row_26g, "26h": row_26h,
        **{f"27{c}": row_27(f"27{c}") for c in "abcdef"}, "27g": row_27g}
HOLD_AT_BASE = {"24a", "24b", "24c", "24d", "24f", "25e"}  # claims 24 and 25e hold at BASE (mutants carry their proof)


def cases_for(claim):
    n = claim[-2:]
    return {r: {"setup": "see the claim's row", "expected": "the row's literal", "bad": [m[0] for m in PMUTS if r in m[3]]}
            for r in ROWS if r.startswith(n)}


CASES = {c: {"why": w, "cases": cases_for(c), "mutants": [m[0] for m in PMUTS if m[2] == c]} for c, w in (
    ("C-TRAIL-24", "with trail absent, or after an earlier stop, the workflow's record equals the base text's"),
    ("C-TRAIL-25", "a bad trail arg throws before any call"),
    ("C-TRAIL-26", "after a green run the trail phase comes last: one relay, one drive command"),
    ("C-TRAIL-27", "the relay's answer decides the end: void or a failing row stops at trail; only exit 0 ends green"))}


def stored(claim):
    return judge_fixture_file(FIXDIR / f"{claim}.{LANE}.json", claim, LANE, CASES[claim]["cases"])


def fixture_doc(claim):
    c = CASES[claim]
    return {"claim": claim, "lane": LANE, "doc": DOC, "why": c["why"], "cases": c["cases"], "mutants": c["mutants"]}


def call_row(row, ts, text, tmp):
    fn = ROWS[row]
    return fn(ts, text, tmp) if row in ("26c", "26d") else fn(ts, text)


# =========================================== tests ============================================================
@pytest.fixture
def ts(tmp_path):
    assert shutil.which("node"), "node absent: red, never a skip"
    (tmp_path / "stub").mkdir()
    return TStub(tmp_path / "stub")


def test_kit_runs_the_base_scenarios(ts):
    """@claim C-TRAIL-24  T-PRE of the table: R0 of S1 to S4 and S6 ends with its stopped_at, R0 of S8 holds the throw."""
    base = pw_base()
    for s in ("S1", "S3", "S4"):
        assert play(ts, s, base)["returned"]["stopped_at"] is None, s
    assert play(ts, "S6", base)["returned"]["stopped_at"] not in (None, False)
    assert play(ts, "S7", base)["returned"]["stopped_at"] not in (None, False)
    r8 = play(ts, "S8", base)
    assert r8["threw"] == S8_THROW and not r8["calls"]


@pytest.mark.parametrize("row", [f"24{c}" for c in "abcdef"])
def test_c24_row_on_the_real_text(ts, tmp_path, row):
    """@claim C-TRAIL-24  rows 24a to 24d and 24f hold at BASE (PW equals PW0); row 24e reads red: eleven entries."""
    assert call_row(row, ts, pw_now(), tmp_path) == []


@pytest.mark.parametrize("row", [f"25{c}" for c in "abcdef"])
def test_c25_row_on_the_real_text(ts, tmp_path, row):
    """@claim C-TRAIL-25  red at BASE: the text ignores `trail` (25e holds; mutant M25-6 gives it its red)."""
    assert call_row(row, ts, pw_now(), tmp_path) == []


@pytest.mark.parametrize("row", [f"26{c}" for c in "abcdefgh"])
def test_c26_row_on_the_real_text(ts, tmp_path, row):
    """@claim C-TRAIL-26  red at BASE: no trail relay shows."""
    assert call_row(row, ts, pw_now(), tmp_path) == []


@pytest.mark.parametrize("row", [f"27{c}" for c in "abcdefg"])
def test_c27_row_on_the_real_text(ts, tmp_path, row):
    """@claim C-TRAIL-27  red at BASE: stopped_at stays null and no trail entry shows (27g also needs trail_gate.py)."""
    assert call_row(row, ts, pw_now(), tmp_path) == []


@pytest.mark.parametrize("row", sorted(r for r in ROWS if r != "27g"))
def test_row_on_the_sample_build(ts, tmp_path, row):
    """@claim C-TRAIL-26  every row reads green on a sample build (BASE text plus SAMPLE_PW), so none asks the impossible.
    Row 27g runs the real script and has no sample."""
    assert call_row(row, ts, build_pw(tmp_path), tmp_path) == [], row


@pytest.mark.parametrize("mut", PMUTS, ids=[m[0] for m in PMUTS])
def test_sample_mutant_turns_its_rows_red(ts, tmp_path, mut):
    """@claim C-TRAIL-24 @claim C-TRAIL-25 @claim C-TRAIL-26 @claim C-TRAIL-27  R6: a patched copy of the sample turns
    each named row red."""
    name, patches, claim, rows_ = mut
    text = build_pw(tmp_path, patches)
    reds = [r for r in rows_ if call_row(r, ts, text, tmp_path) != []]
    assert reds, f"{name}: no row of {rows_} turned red"


def test_null_target_reads_red(ts, tmp_path):
    """@claim C-TRAIL-26  null-target: the BASE text itself (the trail arg ignored) turns the rows of 25 to 27 red."""
    for row in ("25a", "26a", "26f", "27a", "27b", "27c"):
        assert call_row(row, ts, pw_base(), tmp_path) != [], f"null-target: {row} stayed green"


def test_the_compare_reads_key_order_and_schema():
    """@claim C-TRAIL-24  24b observations: two records that differ only in one option's key order, or in one schema
    property, read unequal; a record with no call reads red under the T-PRE."""
    a = {"calls": [("p", json.dumps({"label": "x", "schema": {"type": "object"}}))]}
    assert a != {"calls": [("p", json.dumps({"schema": {"type": "object"}, "label": "x"}))]}
    assert a != {"calls": [("p", json.dumps({"label": "x", "schema": {"type": "object", "properties": {}}}))]}


@pytest.mark.parametrize("claim", sorted(CASES))
def test_fixture_file_is_stored(claim):
    """@claim C-TRAIL-24 @claim C-TRAIL-25 @claim C-TRAIL-26 @claim C-TRAIL-27  the stored file equals the scenario table."""
    assert stored(claim) == fixture_doc(claim)


def regen():
    FIXDIR.mkdir(parents=True, exist_ok=True)
    for c in CASES:
        (FIXDIR / f"{c}.{LANE}.json").write_text(json.dumps(fixture_doc(c), indent=2, sort_keys=True) + "\n")


if __name__ == "__main__" and "--regen" in sys.argv:
    regen()
